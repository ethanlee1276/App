"""The MLB Sim Game's inputs (engine/simdiamond) off the board and the history.

Every number the site keeps on a baseball game, read the way the game plays it:

  * the board's games (web/data/mlb_recommendations.json): the moneyline, the run line and the total, the park (its
    home-run, run and strikeout factors and its walls), tonight's weather (warmth, the wind out or in, a roof), the
    plate umpire's strikeout tilt, each bullpen's rank and workload, the probable starters and their hands;
  * the board's rows: each hitter's lineup slot, position and projections (hits, total bases, home runs) and each
    starter's (strikeouts, outs), so the game played is pulled to the board's own numbers;
  * the plate appearances (mlb_pa, the league's play-by-play): each hitter's results by the pitcher's hand and each
    pitcher's by the hitter's side, shrunk toward the league's own (measured off the same table) by how many he has;
    each hitter's balls in play where they landed (the hit tracker's coordinates, distance, trajectory, launch speed
    and angle); each pitcher's pitches a batter and, for a starter, his pitches a start;
  * the pitches (mlb_pitches): each pitcher's mix, each type's share and speed;
  * his runs and steals (mlb_bat_games): his tries a game and how often he is safe;
  * each team's bullpen: the arms that have pitched for it lately in relief, the closer (the most ninth innings with
    a lead of three or fewer) and the set-up man (the eighth) first.

Standard library only.
"""

from __future__ import annotations

import math

from . import simdiamond as D
from . import simgameboard as SB

#: The seasons of plate appearances a player's rates are read over (the newest and the one before).
SEASONS = 2
#: Each result's prior in plate appearances: a hitter's own count of it moves his rate from the league's as his
#: plate appearances grow past this (strikeouts and walks settle fast, singles and triples slowly).
BAT_PRIOR = (60.0, 120.0, 300.0, 400.0, 600.0, 1000.0, 300.0, 300.0, 300.0, 400.0, 400.0)
PIT_PRIOR = (70.0, 150.0, 400.0, 800.0, 1000.0, 2000.0, 500.0, 500.0, 500.0, 600.0, 600.0)
#: A hand's own results against his whole line: how many plate appearances against it before they speak.
HAND_PRIOR = 250.0
#: The league's platoon edge on getting on base where a hand has too few (engine/mlb/platoon's norms).
PLATOON_ADV, PLATOON_DIS = 1.04, 0.97
#: Batted balls kept a hitter a result for the page.
SPRAY_KEEP = 12
#: The newest starts a starter's pitch count is read over, and relief appearances a team's bullpen is read over.
STARTS = 10
PEN_GAMES = 21
PEN_SIZE = 7
#: Bullpen rank (1 best) to a multiplier on the other side's getting on base, and the workload's (engine/mlb/bullpen).
PEN_RANK_SPREAD = 0.08
OUT_STATUSES = ("out", "injured list", "il", "10-day il", "15-day il", "60-day il", "suspended", "doubtful")


def _f(x, d=None):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return d
    return v if math.isfinite(v) else d


def _norm(name) -> str:
    return SB._norm(name)


# ---- a plate appearance's result, from the play-by-play ----------------------------------------------------------
_K = {"strikeout", "strikeout_double_play", "strikeout_triple_play"}
_BB = {"walk", "intent_walk"}
_HITS = {"single": D.S1, "double": D.S2, "triple": D.S3, "home_run": D.HR}
_TRAJ = {"ground_ball": D.GO, "bunt_grounder": D.GO, "fly_ball": D.FO, "line_drive": D.LO, "popup": D.PO,
         "bunt_popup": D.PO, "bunt_line_drive": D.LO}
_GROUND_EVENTS = {"grounded_into_double_play", "force_out", "fielders_choice", "fielders_choice_out", "double_play",
                  "sac_bunt", "sac_bunt_double_play", "triple_play"}
_FLY_EVENTS = {"sac_fly", "sac_fly_double_play"}


def category(event_type, trajectory) -> int | None:
    """One plate appearance's result as the game plays it: a strikeout, a walk (an intentional one too), a hit by a
    pitch, a hit by its bases, else a ball in play by its trajectory (a misplay too: the game draws its own errors);
    None for what is not one (a catcher's interference)."""
    et = str(event_type or "")
    if et in _K:
        return D.K
    if et in _BB:
        return D.BB
    if et == "hit_by_pitch":
        return D.HBP
    if et in _HITS:
        return _HITS[et]
    if et in ("catcher_interf", ""):
        return None
    t = _TRAJ.get(str(trajectory or ""))
    if t is not None:
        return t
    if et in _GROUND_EVENTS:
        return D.GO
    if et in _FLY_EVENTS:
        return D.FO
    return D.FO if et == "field_out" else D.GO


def league_rates(conn, season: int | None = None) -> list:
    """The league's plate appearance off mlb_pa: each result's share over ``season`` (the newest when None), the
    engine's own (simdiamond.LEAGUE_PA) when the table holds too few."""
    try:
        if season is None:
            row = conn.execute("SELECT MAX(season) FROM mlb_pa").fetchone()
            season = row[0] if row else None
        if season is None:
            return list(D.LEAGUE_PA)
        counts = [0] * D.NC
        for et, traj, n in conn.execute("SELECT event_type, trajectory, COUNT(*) FROM mlb_pa WHERE season=? "
                                        "GROUP BY event_type, trajectory", (int(season),)):
            c = category(et, traj)
            if c is not None:
                counts[c] += int(n)
    except Exception:                                         # noqa: BLE001 — no table: the engine's own
        return list(D.LEAGUE_PA)
    tot = sum(counts)
    if tot < 20_000:
        return list(D.LEAGUE_PA)
    return [c / tot for c in counts]


def _shrunk(counts, n, toward, prior) -> list:
    out = [(counts[c] + prior[c] * toward[c]) / (n + prior[c]) for c in range(D.NC)]
    t = sum(out)
    return [x / t for x in out]


def _hand_rates(counts_by_hand, league, prior, adv_of) -> tuple:
    """(vs left, vs right): the whole line shrunk toward the league's, then each hand's own shrunk toward the whole
    line with the league's platoon edge on getting on base (``adv_of(hand)``: the edge facing that hand)."""
    tot = [counts_by_hand["L"][c] + counts_by_hand["R"][c] for c in range(D.NC)]
    n = sum(tot)
    whole = _shrunk(tot, n, league, prior)
    out = []
    for hand in ("L", "R"):
        k = adv_of(hand)
        base = list(whole)
        for c in D.REACH:
            base[c] *= k
        t = sum(base)
        base = [x / t for x in base]
        ch = counts_by_hand[hand]
        nh = sum(ch)
        out.append([(ch[c] + HAND_PRIOR * base[c]) / (nh + HAND_PRIOR) for c in range(D.NC)])
        t = sum(out[-1])
        out[-1] = [x / t for x in out[-1]]
    return out[0], out[1], n


def _seasons(conn) -> tuple:
    row = conn.execute("SELECT MAX(season) FROM mlb_pa").fetchone()
    latest = int(row[0]) if row and row[0] is not None else None
    if latest is None:
        return ()
    return tuple(range(latest - SEASONS + 1, latest + 1))


def _spelled(conn, col: str, names, seasons) -> list:
    """The table's own spellings of ``names`` (the board's and the play-by-play's can differ by an accent or a
    suffix): every distinct ``col`` of ``seasons`` whose shared key is one asked for."""
    want = {_norm(n) for n in names if n}
    if not want:
        return []
    # the names as asked first, off the name's own index (the board and the play-by-play are both the league's feed,
    # so nearly every one is spelled the same); a season's every name is read only for the ones still missing
    asked = sorted({str(n) for n in names if n})
    marks = ",".join("?" * len(asked))
    got = [n for (n,) in conn.execute(f"SELECT DISTINCT {col} FROM mlb_pa WHERE {col} IN ({marks})", tuple(asked))]
    missing = want - {_norm(n) for n in got}
    if not missing:
        return got
    qs = ",".join("?" * len(seasons))
    return got + [n for (n,) in conn.execute(f"SELECT DISTINCT {col} FROM mlb_pa WHERE season IN ({qs})",
                                             tuple(seasons)) if n and _norm(n) in missing and n not in got]


def hitter_data(conn, names, seasons, league) -> dict:
    """``{norm name: {"vsL", "vsR", "pa", "bats", "id", "spray": {result: [[x, y, feet, trajectory, ev, la]]}}}`` off
    mlb_pa, for each hitter named."""
    if not seasons:
        return {}
    spelled = _spelled(conn, "batter", names, seasons)
    if not spelled:
        return {}
    qs, qn = ",".join("?" * len(seasons)), ",".join("?" * len(spelled))
    rows: dict = {}
    for (name, bid, side, hand, et, traj, x, y, dist, ev, la) in conn.execute(
            f"SELECT batter, batter_id, bat_side, pitch_hand, event_type, trajectory, coord_x, coord_y, distance, "
            f"launch_speed, launch_angle FROM mlb_pa WHERE batter IN ({qn}) AND season IN ({qs}) "
            f"ORDER BY date DESC, at_bat DESC", tuple(spelled) + tuple(seasons)):
        k = _norm(name)
        d = rows.setdefault(k, {"by": {"L": [0] * D.NC, "R": [0] * D.NC}, "sides": {}, "id": bid, "spray": {}})
        c = category(et, traj)
        if c is None:
            continue
        h = "L" if str(hand or "R").upper().startswith("L") else "R"
        d["by"][h][c] += 1
        s = str(side or "")[:1].upper()
        if s:
            d["sides"][s] = d["sides"].get(s, 0) + 1
        if c >= D.S1 and x is not None and y is not None:
            lst = d["spray"].setdefault(D.CAT_NAMES[c], [])
            if len(lst) < SPRAY_KEEP:
                lst.append([round(float(x), 1), round(float(y), 1), round(float(dist)) if dist is not None else None,
                            str(traj or ""), round(float(ev), 1) if ev is not None else None,
                            round(float(la)) if la is not None else None])
    out = {}
    for k, d in rows.items():
        sides = d["sides"]
        bats = "S" if sides.get("L", 0) >= 20 and sides.get("R", 0) >= 20 else max(sides, key=sides.get) if sides \
            else "R"

        def adv(hand, bats=bats):
            if bats == "S":
                return PLATOON_ADV
            return PLATOON_ADV if hand != bats else PLATOON_DIS
        vl, vr, n = _hand_rates(d["by"], league, BAT_PRIOR, adv)
        out[k] = {"vsL": vl, "vsR": vr, "pa": n, "bats": bats, "id": d["id"], "spray": d["spray"]}
    return out


def pitcher_data(conn, names, seasons, league) -> dict:
    """``{norm name: {"vsL", "vsR", "bf", "throws", "id", "ppa", "limit", "starts"}}`` off mlb_pa: each pitcher's
    results allowed by the hitter's side, his pitches a batter, and a starter's pitches a start over his newest."""
    if not seasons:
        return {}
    spelled = _spelled(conn, "pitcher", names, seasons)
    if not spelled:
        return {}
    qs, qn = ",".join("?" * len(seasons)), ",".join("?" * len(spelled))
    rows: dict = {}
    for (name, pid, side, hand, et, traj, np_, gpk, inning) in conn.execute(
            f"SELECT pitcher, pitcher_id, bat_side, pitch_hand, event_type, trajectory, pitches, game_pk, inning "
            f"FROM mlb_pa WHERE pitcher IN ({qn}) AND season IN ({qs}) ORDER BY date DESC",
            tuple(spelled) + tuple(seasons)):
        k = _norm(name)
        d = rows.setdefault(k, {"by": {"L": [0] * D.NC, "R": [0] * D.NC}, "id": pid, "hands": {}, "np": 0,
                                "npa": 0, "games": {}})
        c = category(et, traj)
        if c is not None:
            s = "L" if str(side or "R").upper().startswith("L") else "R"
            d["by"][s][c] += 1
        h = str(hand or "")[:1].upper()
        if h:
            d["hands"][h] = d["hands"].get(h, 0) + 1
        if np_:
            d["np"] += int(np_)
            d["npa"] += 1
        g = d["games"].setdefault(gpk, [0, 99, 0])
        g[0] += int(np_ or 0)
        g[1] = min(g[1], int(inning or 99))
        g[2] += 1
    out = {}
    for k, d in rows.items():
        hands = d["hands"]
        throws = max(hands, key=hands.get) if hands else "R"

        def adv(side, throws=throws):
            return PLATOON_ADV if side != throws else PLATOON_DIS
        # a pitcher's own line is what he allows: the hitter's edge on his side is the same edge
        vl, vr, n = _hand_rates(d["by"], league, PIT_PRIOR, adv)
        starts = [g[0] for g in d["games"].values() if g[1] == 1 and g[2] >= 9][:STARTS]
        out[k] = {"vsL": vl, "vsR": vr, "bf": n, "throws": throws, "id": d["id"],
                  "ppa": round(d["np"] / d["npa"], 3) if d["npa"] >= 30 else None,
                  "limit": round(sum(starts) / len(starts), 1) if len(starts) >= 3 else None, "starts": len(starts)}
    return out


def pitch_mix(conn, pitcher_ids, seasons) -> dict:
    """``{pitcher id: [[type, share, speed], ...]}`` off mlb_pitches (his newest seasons), his six most thrown."""
    ids = [int(i) for i in pitcher_ids if i]
    if not ids or not seasons:
        return {}
    out: dict = {}
    qs, qi = ",".join("?" * len(seasons)), ",".join("?" * len(ids))
    try:
        rows = conn.execute(f"SELECT pitcher_id, pitch_type, COUNT(*), AVG(speed) FROM mlb_pitches WHERE season IN "
                            f"({qs}) AND pitcher_id IN ({qi}) AND pitch_type != '' GROUP BY pitcher_id, pitch_type",
                            tuple(seasons) + tuple(ids)).fetchall()
    except Exception:                                         # noqa: BLE001
        return {}
    by: dict = {}
    for pid, typ, n, mph in rows:
        by.setdefault(pid, []).append((str(typ), int(n), float(mph or 0.0)))
    for pid, xs in by.items():
        tot = sum(n for _t, n, _m in xs) or 1
        xs.sort(key=lambda t: -t[1])
        out[pid] = [[t, round(n / tot, 3), round(m, 1)] for t, n, m in xs[:6]]
    return out


def steals(conn, batter_ids, seasons) -> dict:
    """``{batter id: (tries a chance, safe)}`` off mlb_bat_games: his steals and times caught a game (a game's
    chances on first with second open about one), safe shrunk toward the league's."""
    ids = [int(i) for i in batter_ids if i]
    if not ids or not seasons:
        return {}
    qs, qi = ",".join("?" * len(seasons)), ",".join("?" * len(ids))
    try:
        rows = conn.execute(f"SELECT batter_id, COUNT(*), SUM(sb), SUM(cs) FROM mlb_bat_games WHERE season IN ({qs}) "
                            f"AND batter_id IN ({qi}) GROUP BY batter_id", tuple(seasons) + tuple(ids)).fetchall()
    except Exception:                                         # noqa: BLE001
        return {}
    out = {}
    for bid, games, sb, cs in rows:
        games, sb, cs = int(games or 0), int(sb or 0), int(cs or 0)
        if games < 10:
            continue
        tries = (sb + cs + 3.0 * D.SB_TRY) / (games + 3.0)
        safe = (sb + 10.0 * D.SB_SAFE) / (sb + cs + 10.0)
        out[bid] = (round(min(0.6, tries), 4), round(safe, 4))
    return out


def bullpens(conn, teams, date: str, starters: set, days: int = 30) -> dict:
    """``{team: [arm, ...]}``: each team's relief arms over its newest PEN_GAMES games before ``date`` (read once
    for every team, over the newest ``days`` days), the closer (the most ninth innings and later) and the set-up man
    (the eighth) ahead of the rest, the rest by appearances. A game's first arm is its starter."""
    import datetime as _dt
    teams = set(teams)
    try:
        since = (_dt.date.fromisoformat(str(date)[:10]) - _dt.timedelta(days=days)).isoformat()
        # the season's own index first (the table has none on the day): the window's one or two seasons
        years = sorted({int(since[:4]), int(str(date)[:4])})
        rows = conn.execute(f"SELECT game_pk, date, opponent, at_bat, pitcher, inning FROM mlb_pa WHERE season IN "
                            f"({','.join('?' * len(years))}) AND date>=? AND date<? ORDER BY game_pk, at_bat",
                            (*years, since, str(date)[:10])).fetchall()
    except Exception:                                         # noqa: BLE001
        return {}
    by_team: dict = {}
    for gpk, gdate, team, _ab, pitcher, inning in rows:
        if team not in teams:
            continue
        g = by_team.setdefault(team, {}).setdefault(gpk, {"date": gdate, "arms": []})
        g["arms"].append((pitcher, int(inning or 0)))
    out = {}
    for team, games in by_team.items():
        newest = sorted(games.values(), key=lambda g: g["date"], reverse=True)[:PEN_GAMES]
        seen: dict = {}
        late: dict = {}
        for g in newest:
            arms = g["arms"]
            starter = arms[0][0] if arms else None
            for pitcher, inning in arms:
                if pitcher == starter or _norm(pitcher) in starters:
                    continue
                seen.setdefault(pitcher, set()).add(id(g))
                if inning >= 8:
                    late.setdefault(pitcher, {8: set(), 9: set()})[min(9, inning)].add(id(g))
        arms = sorted(seen, key=lambda p: -len(seen[p]))
        if not arms:
            continue
        closer = max(arms, key=lambda p: (len(late.get(p, {}).get(9, ())), len(seen[p])))
        rest = [p for p in arms if p != closer]
        setup = max(rest, key=lambda p: (len(late.get(p, {}).get(8, ())), len(seen[p]))) if rest else None
        out[team] = ([closer] + ([setup] if setup else []) + [p for p in rest if p != setup])[:PEN_SIZE]
    return out


# ---- the board ----------------------------------------------------------------------------------------------------
def market(g: dict) -> dict:
    p = D._vig_free(g.get("home_ml"), g.get("away_ml")) if g.get("home_ml") and g.get("away_ml") else None
    return {"p_home": None if p is None else round(p, 4), "p_over": None}


def board_games(board: dict) -> list:
    """The priced games: ``[{home, away, total, run_line, home_ml, away_ml, date, kickoff, state, market, park,
    weather, ump_k, pitchers, pen}]``, soonest first. A game whose total no book posted is not one."""
    out = []
    for g in (board or {}).get("games") or []:
        if not isinstance(g, dict) or not g.get("home") or not g.get("away"):
            continue
        total = _f(g.get("total"))
        if total is None or total <= 0 or g.get("total_posted") is False:
            continue
        state = str(((g.get("live") or {}).get("state")) or "pre").lower()
        if state in ("scheduled", "pregame", "upcoming", "preview"):
            state = "pre"
        fx = g.get("factors") or {}
        park = dict(g.get("park") or {})
        park.update({"hr": _f(fx.get("hr"), 1.0), "run": _f(fx.get("run"), 1.0), "k": _f(fx.get("k"), 1.0),
                     "roof": g.get("roof") or park.get("roof"), "surface": g.get("surface") or park.get("surface")})
        spread = _f(g.get("spread"))
        rl = spread if spread not in (None, 0.0) and g.get("spread_posted") is not False else None
        if rl is None:
            p = D._vig_free(g.get("home_ml"), g.get("away_ml")) if g.get("home_ml") and g.get("away_ml") else None
            rl = -1.5 if p is None or p >= 0.5 else 1.5
        pitchers = g.get("pitchers") or {}
        out.append({"home": g["home"], "away": g["away"], "total": total, "run_line": rl,
                    "home_ml": g.get("home_ml"), "away_ml": g.get("away_ml"),
                    "date": str(g.get("date") or ""), "kickoff": str(g.get("kickoff") or ""), "state": state,
                    "market": market(g), "park": park, "weather": dict(g.get("weather") or {}),
                    "ump_k": _f(g.get("ump_k_factor")), "pitchers": pitchers,
                    "pen_rank": dict(g.get("bullpen_rank") or {}), "pen_fatigue": dict(g.get("bullpen_fatigue") or {}),
                    "game_number": g.get("game_number") or 1})
    out.sort(key=lambda g: (g["date"], g["kickoff"]))
    return out


#: The board's markets a hitter's and a starter's projections are read off.
HIT_PROJ = ("hits", "total_bases", "home_runs")
PIT_PROJ = ("strikeouts", "outs")


def projections(board: dict) -> dict:
    """``{team: {"hitters": {name: {"slot", "pos", "proj": {market: projection}}}, "pitchers": {name: {market:
    projection}}}}`` off the board's rows (a hitter's lineup slot and position, each market's projection once)."""
    out: dict = {}
    for key in ("recommendations", "most_likely"):
        for r in (board or {}).get(key) or []:
            if not isinstance(r, dict) or not r.get("player") or not r.get("team"):
                continue
            t = out.setdefault(r["team"], {"hitters": {}, "pitchers": {}})
            m = str(r.get("market") or "")
            # the number a prop row's posted chance implies (simgameboard.posted); a Most Likely row's own raw_prob
            # is its display number, not the engine's claim, so it keeps its projection
            v = SB.posted(r) if key == "recommendations" else _f(r.get("projection"))
            if m in PIT_PROJ:
                if v is not None:
                    t["pitchers"].setdefault(r["player"], {}).setdefault(m, v)
                continue
            h = t["hitters"].setdefault(r["player"], {"slot": None, "pos": "", "proj": {}})
            slot = r.get("lineup_slot")
            if slot and not h["slot"]:
                try:
                    h["slot"] = int(slot)
                except (TypeError, ValueError):
                    pass
            if r.get("position") and not h["pos"]:
                h["pos"] = str(r["position"])
            if m in HIT_PROJ and v is not None:
                h["proj"].setdefault(m, v)
    return out


def out_players(board: dict, injuries: dict | None) -> set:
    """The players on the injured list tonight (the board's own list) and the injury report's out."""
    out = {_norm(n) for n in (board or {}).get("injured_list") or [] if n}
    for r in ((injuries or {}).get("mlb") or {}).get("players") or [] if isinstance(injuries, dict) else []:
        status = str(r.get("status") or "").lower()
        if any(status == s or status.startswith(s + " ") for s in OUT_STATUSES):
            out.add(_norm(r.get("player")))
    return out


def _lineup(code: str, proj: dict, out: set) -> list:
    """The team's order off the board's lineup slots: [(name, slot, pos, proj)], one a slot, an injured man left out."""
    hitters = (proj.get(code) or {}).get("hitters") or {}
    by_slot: dict = {}
    for name, h in hitters.items():
        if _norm(name) in out or not h.get("slot") or not 1 <= int(h["slot"]) <= 9:
            continue
        by_slot.setdefault(int(h["slot"]), (name, h))
    return [(by_slot[s][0], s, by_slot[s][1].get("pos") or "", by_slot[s][1].get("proj") or {})
            for s in sorted(by_slot)]


def regulars(conn, code: str, date: str, need: int, have: set, seasons) -> list:
    """The team's hitters with the most plate appearances over its newest games before ``date``, for slots the
    board's rows leave open: [name]."""
    if not seasons:
        return []
    try:
        rows = conn.execute("SELECT batter, COUNT(*) AS n FROM mlb_pa WHERE team=? AND date<? AND season=? "
                            "GROUP BY batter ORDER BY n DESC LIMIT 20", (code, date, max(seasons))).fetchall()
    except Exception:                                         # noqa: BLE001
        return []
    out = []
    for name, _n in rows:
        if _norm(name) in have:
            continue
        out.append(name)
        if len(out) >= need:
            break
    return out


def read(conn, games: list, board: dict, injuries: dict | None) -> dict:
    """Everything the slate's games are played from, read once: the league's plate appearance, each hitter's and
    pitcher's own, the pitchers' mixes, the steals, each team's bullpen. ``{"league", "proj", "out", "hit", "pit",
    "mix", "sb", "pens", "lineups"}``."""
    seasons = _seasons(conn)
    league = league_rates(conn, max(seasons) if seasons else None)
    proj = projections(board)
    out = out_players(board, injuries)
    lineups, names_h, names_p = {}, set(), set()
    starters = set()
    for g in games:
        for side in ("home", "away"):
            nm = ((g.get("pitchers") or {}).get(side) or {}).get("name")
            if nm:
                starters.add(_norm(nm))
                names_p.add(nm)
    for g in games:
        for code in (g["away"], g["home"]):
            if code in lineups:
                continue
            order = _lineup(code, proj, out)
            if len(order) < 9:
                have = {_norm(x[0]) for x in order} | out
                taken = {x[1] for x in order}
                fill = regulars(conn, code, g.get("date") or "9999", 9 - len(order), have, seasons)
                free = [s for s in range(1, 10) if s not in taken]
                order += [(nm, free[i], "", {}) for i, nm in enumerate(fill) if i < len(free)]
                order.sort(key=lambda x: x[1])
            lineups[code] = order
            names_h.update(x[0] for x in order)
    day = min((g.get("date") or "9999") for g in games) if games else "9999"
    pens = bullpens(conn, lineups, day, starters)
    for arms in pens.values():
        names_p.update(arms)
    hit = hitter_data(conn, names_h, seasons, league)
    pit = pitcher_data(conn, names_p, seasons, league)
    mix = pitch_mix(conn, [p.get("id") for p in pit.values()], seasons)
    sb = steals(conn, [h.get("id") for h in hit.values()], seasons)
    return {"league": league, "proj": proj, "out": out, "hit": hit, "pit": pit, "mix": mix, "sb": sb, "pens": pens,
            "lineups": lineups}


def _pitcher(name: str, data: dict, role: str, proj: dict | None = None, hand: str | None = None) -> dict:
    d = data["pit"].get(_norm(name)) or {}
    out = {"name": name, "throws": (hand or d.get("throws") or "R")[:1].upper(), "role": role,
           "vsL": d.get("vsL"), "vsR": d.get("vsR"), "ppa": d.get("ppa"), "bf": d.get("bf", 0)}
    if role == "SP":
        out["limit"] = d.get("limit") or 88.0
    mx = data["mix"].get(d.get("id"))
    if mx:
        out["mix"] = mx
    if proj:
        out["proj"] = {k: v for k, v in proj.items() if k in PIT_PROJ}
    return out


def team_inputs(code: str, game: dict, side: str, data: dict) -> dict | None:
    """One team's side of the game: its nine (the board's order, its projections), its starter (the board's
    probable) and its bullpen, the bullpen's rank and workload as a multiplier on the other side's getting on base."""
    order = data["lineups"].get(code) or []
    if len(order) < 9:
        return None
    st_name = ((game.get("pitchers") or {}).get(side) or {}).get("name")
    if not st_name:
        return None
    st_hand = ((game.get("pitchers") or {}).get(side) or {}).get("throws")
    pproj = ((data["proj"].get(code) or {}).get("pitchers") or {}).get(st_name)
    lineup = []
    for name, slot, pos, pj in order[:9]:
        d = data["hit"].get(_norm(name)) or {}
        tries, safe = data["sb"].get(d.get("id"), (None, None))
        lineup.append({"name": name, "spot": slot, "pos": pos, "bats": d.get("bats") or "R", "vsL": d.get("vsL"),
                       "vsR": d.get("vsR"), "pa": d.get("pa", 0), "sb_try": tries, "sb_safe": safe,
                       "spray": d.get("spray") or {}, "proj": {k: v for k, v in (pj or {}).items() if k in HIT_PROJ}})
    pen = [_pitcher(nm, data, "RP") for nm in data["pens"].get(code) or [] if _norm(nm) != _norm(st_name)]
    rank = _f((game.get("pen_rank") or {}).get(code))
    fat = _f((game.get("pen_fatigue") or {}).get(code))
    mult = 1.0
    if rank is not None:
        mult *= 1.0 + PEN_RANK_SPREAD * (rank - 15.5) / 14.5
    if fat is not None:
        mult *= 1.0 + min(0.06, max(0.0, fat) * 0.006)
    return {"lineup": lineup, "starter": _pitcher(st_name, data, "SP", pproj, st_hand), "pen": pen,
            "pen_mult": round(mult, 4)}


def game_inputs(game: dict, data: dict) -> dict | None:
    """The engine's inputs for one game (engine/simdiamond.Match), or None where a side has no nine or no starter."""
    teams = {}
    for code, side in ((game["away"], "away"), (game["home"], "home")):
        t = team_inputs(code, game, side, data)
        if t is None:
            return None
        teams[code] = t
    return {"league": "mlb", "home": game["home"], "away": game["away"], "date": game.get("date"),
            "total": game["total"], "run_line": game["run_line"], "home_ml": game.get("home_ml"),
            "away_ml": game.get("away_ml"), "market": game.get("market") or {}, "park": game.get("park") or {},
            "weather": game.get("weather") or {}, "ump_k": game.get("ump_k"), "league_pa": data["league"],
            "teams": teams}


def short_sides(game: dict, data: dict) -> list:
    """The side (or sides) the game cannot be played without: no nine on file, or no probable starter."""
    out = []
    for code, side in ((game["away"], "away"), (game["home"], "home")):
        if len(data["lineups"].get(code) or []) < 9 or not ((game.get("pitchers") or {}).get(side) or {}).get("name"):
            out.append(code)
    return out


#: The market's win chance to this step: a smaller move is not a new game.
MARKET_STEP = 0.025


def inputs_key(inputs: dict, version: int, trials: int) -> str:
    """Everything a game is played from, to the precision that changes what is shown: the market to MARKET_STEP,
    the total to the half run, each rate to its stored places (the spray drawn for the page only, left out)."""
    core = dict(inputs)
    mk = dict(core.get("market") or {})
    core["market"] = {k: (None if v is None else round(round(float(v) / MARKET_STEP) * MARKET_STEP, 4))
                      for k, v in mk.items()}
    core.pop("home_ml", None)
    core.pop("away_ml", None)
    teams = {}
    for code, t in (core.get("teams") or {}).items():
        t = dict(t)
        t["lineup"] = [{k: v for k, v in h.items() if k != "spray"} for h in t.get("lineup") or []]
        teams[code] = t
    core["teams"] = teams
    return SB.inputs_key(core, version, trials)


def game_props(board: dict, game: dict) -> list:
    return SB.game_props(board, game)


def game_parlays(board: dict, game: dict) -> list:
    return SB.game_parlays(board, game)

