"""The NHL Sim Game's inputs (engine/simrink), read off the hockey board and the history database.

Ethan, 2026-12-01: "make sure we are using all of our data and shit like that for simulated games too ... Wveeey
single data we use must be used for this too". What a hockey game is played from, and where each number comes from:

  * each skater's game (player_game_logs, his newest GAMES games, the hockey model's own read: engine/nhl/model
    .player_games): his ice time, and his goals, assists, shots on goal, blocks, hits and penalty minutes a sixty;
  * each skater's shots (nhl_shots, the league's play-by-play): his attempts a sixty with the blocked and missed
    ones counted, how often his are blocked and miss the net, his own newest SHOTS unblocked attempts as the places
    he shoots from (x and y, the shot type, a rebound or a rush), each worth what the fitted expected-goals model
    says at even strength and on the power play (engine/nhl/xg), and his finishing (his goals against his expected
    goals, shrunk hard);
  * who is on the power play (engine/nhl/xg.power_play over the club's newest twenty games: the top five by
    power-play points and attempts are the first unit, the next five the second) and each one's power-play attempts
    and assists;
  * the lines and pairs (the board's `lines`, off the shift charts: engine/nhl/lines), the dressed twelve forwards
    and six defencemen being those, with anyone out replaced by the next skater by ice time;
  * the goalies (the board's tape: the starter, confirmed or probable, his save rate and goals saved above expected;
    the likely backup);
  * each club's shots on goal for and against, its back-to-back, its injuries (the tape), and its penalties (its
    skaters' penalty minutes);
  * the board's own projections for every skater it prices (shots on goal, goals, assists, points, blocks) and for
    the starter (saves), which the calibration pulls each player to;
  * the market: the vig-free moneyline (the books' own, the board's crowd read), the prediction markets' over and
    puck line where they quote tonight's numbers.

Everything is shrunk toward its position's league rate by a fixed number of minutes or attempts (the constants), so a
call-up with three games reads near an average skater at his position and a veteran reads as himself.
"""

from __future__ import annotations

import hashlib
import json
import math
import re

from . import simgameboard as SB

#: The hockey board's markets the projections are read from (engine/nhl/model SKATER_MARKETS, GOALIE_MARKETS).
PROJ_MARKETS = ("sog", "points", "goals", "assists", "blocks", "saves", "anytime_goal")
#: A skater's newest games his rates read, and his newest attempts his shots are drawn from.
GAMES = 20
SHOTS = 60
#: The league's rates a sixty at each position (all situations), and the minutes (attempts) each is shrunk by.
LEAGUE60 = {"F": {"att": 13.0, "a": 1.15, "blk": 1.1, "hit": 3.3, "pim": 1.2},
            "D": {"att": 10.5, "a": 0.9, "blk": 3.3, "hit": 3.1, "pim": 1.1}}
PRIOR_MIN = {"att": 150.0, "a": 300.0, "blk": 200.0, "hit": 200.0, "pim": 400.0}
#: Unblocked attempts a skater's power-play shooting and assists are shrunk toward his unit's by.
PP_PRIOR = 6.0
#: The share of a skater's attempts that reach the net when his shots are not on file (to read attempts off shots).
ON_NET = 0.53
#: Penalty minutes a penalty event costs, on average (minors, the odd double minor, fights): a club's minutes over
#: this are its events.
PIM_EVENT = 2.45
OUT_STATUSES = ("out", "injured reserve", "ir", "ltir", "long-term injured reserve", "suspended", "doubtful")
#: The club's newest games a skater's absence is counted in (``missed``).
MISSED_CAP = 10


def _norm(name) -> str:
    return SB._norm(name)


def _f(x, d=None):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return d
    return v if math.isfinite(v) else d


# ---- the board ---------------------------------------------------------------------------------------------------

def _vig_free(home_ml, away_ml):
    def imp(ml):
        ml = float(ml)
        return 100.0 / (ml + 100.0) if ml > 0 else -ml / (-ml + 100.0)
    try:
        h, a = imp(home_ml), imp(away_ml)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return h / (h + a) if h + a > 0 else None


def market(g: dict) -> dict:
    """The market's chances for one game: the home side's win (the books' vig-free, else the moneyline's), the over
    and the home side's puck line (the prediction markets', only where they quote the board's own numbers)."""
    crowd = g.get("crowd") if isinstance(g.get("crowd"), dict) else {}
    p_home = _f(crowd.get("books"))
    if p_home is None or not 0.02 < p_home < 0.98:
        p_home = _vig_free(g.get("home_ml"), g.get("away_ml"))
    over = cover = None
    if _f(crowd.get("total_line")) is not None and _f(crowd.get("total_line")) == _f(g.get("total")):
        xs = [_f(crowd.get(k)) for k in ("poly_over", "kalshi_over") if _f(crowd.get(k)) is not None]
        xs = [x for x in xs if 0.05 < x < 0.95]
        over = sum(xs) / len(xs) if xs else None
    if _f(crowd.get("spread_home_line")) is not None and _f(crowd.get("spread_home_line")) == _f(g.get("spread")):
        xs = [_f(crowd.get(k)) for k in ("poly_home_cover", "kalshi_home_cover") if _f(crowd.get(k)) is not None]
        xs = [x for x in xs if 0.05 < x < 0.95]
        cover = sum(xs) / len(xs) if xs else None
    return {"p_home": None if p_home is None else round(p_home, 4), "p_over": None if over is None else round(over, 4),
            "p_cover": None if cover is None else round(cover, 4)}


def board_games(board: dict) -> list:
    """The priced games: ``[{home, away, spread, total, date, kickoff, state, market, tape}]``, soonest first."""
    out = []
    for g in (board or {}).get("games") or []:
        if not isinstance(g, dict) or not g.get("home") or not g.get("away"):
            continue
        total = _f(g.get("total"))
        if total is None or total <= 0:
            continue
        state = str(((g.get("live") or {}).get("state")) or "pre").lower()
        if state in ("scheduled", "pregame", "upcoming"):
            state = "pre"
        tape = ((g.get("nhl_tape") or {}).get("sides") or {}) if isinstance(g.get("nhl_tape"), dict) else {}
        out.append({"home": g["home"], "away": g["away"], "spread": _f(g.get("spread"), -1.5), "total": total,
                    "home_ml": g.get("home_ml"), "away_ml": g.get("away_ml"),
                    "date": str(g.get("date") or ""), "kickoff": str(g.get("kickoff") or ""), "state": state,
                    "market": market(g), "tape": tape})
    out.sort(key=lambda g: (g["date"], g["kickoff"]))
    return out


def projections(board: dict) -> dict:
    """``{team: {player: {market: projection}}}`` off the hockey board's prop rows, and each skater's projected
    minutes (``toi``). An anytime-goal row's projection is his goals' (when no goals row says it, whichever comes
    first)."""
    out: dict = {}
    for r in (board or {}).get("recommendations") or []:
        if not isinstance(r, dict) or r.get("market") not in PROJ_MARKETS:
            continue
        v = SB.posted(r)              # the number the posted chance implies (simgameboard.SIM_POSTED)
        if v is None or v < 0:
            continue
        if str(r.get("injury_status") or "").strip().lower() in ("out", "doubtful"):
            continue
        row = out.setdefault(r.get("team"), {}).setdefault(r.get("player"), {})
        if r["market"] == "goals":
            # his goals' own row; an anytime goal's (it rides his goals: engine/nhl/model) only where there is none
            row["goals"] = v
        else:
            row.setdefault("goals" if r["market"] == "anytime_goal" else r["market"], v)
        mins = _f(r.get("proj_minutes"))
        if mins and r["market"] != "saves":
            row.setdefault("toi", mins)
    return out


def out_players(game: dict, injuries: dict | None, two: dict | None = None) -> set:
    """The game's players who will not play: the tape's injuries and the injury report's (normalised names; a name two
    clubs carry, ``two``, at its own club: simgameboard.out_players)."""
    out = set(SB.out_players(injuries, "nhl", two))
    for side in (game.get("tape") or {}).values():
        for r in (side or {}).get("injuries") or []:
            # every league's out words (simgameboard.OUT_WORDS: long-term injured reserve too), the tape's as the
            # injury report's
            if SB._status_in((r or {}).get("status"), SB.OUT_WORDS + OUT_STATUSES):
                out.add(_norm(r.get("player")))
    return out


# ---- the history database ------------------------------------------------------------------------------------------

def shot_rows(conn, teams, seasons) -> list:
    """The clubs' attempts of ``seasons`` (newest first), as engine/nhl/xg reads them."""
    if not teams:
        return []
    try:
        q = (f"SELECT game_id, date, team, opponent, shooter, kind, x, y, dist, angle, shot_type, rebound, rush, "
             f"strength, empty_net, is_goal, assist1, assist2 FROM nhl_shots WHERE team IN "
             f"({','.join('?' * len(teams))}) AND season IN ({','.join('?' * len(seasons))}) ORDER BY date DESC")
        cols = ("game_id", "date", "team", "opponent", "shooter", "kind", "x", "y", "dist", "angle", "shot_type",
                "rebound", "rush", "strength", "empty_net", "is_goal", "assist1", "assist2")
        return [dict(zip(cols, r)) for r in conn.execute(q, list(teams) + list(seasons))]
    except Exception:                                           # noqa: BLE001 — no shots table: the logs alone
        return []


def xg_fn(model):
    """(even strength, power play) expected goals for a template shot off the fitted model; None without one."""
    if not model:
        return None
    from .nhl import xg as X

    def fn(shot):
        base = {"kind": "sog", "dist": shot.get("dist"), "angle": shot.get("angle"), "shot_type": shot.get("shot_type"),
                "rebound": shot.get("rebound"), "rush": shot.get("rush"), "empty_net": 0}
        return X.xg(model, dict(base, strength="EV")), X.xg(model, dict(base, strength="PP"))
    return fn


def _orient(r: dict) -> tuple:
    """A row's spot with the shooter attacking the right-hand net (x = +89): the stored x and y as they are when its
    distance to that net is the stored distance, turned about centre ice when it is the other net's."""
    x, y, d = _f(r.get("x"), 0.0), _f(r.get("y"), 0.0), _f(r.get("dist"))
    if d is None:
        return (x, y) if x >= 0 else (-x, -y)
    right = abs(math.hypot(89.0 - x, y) - d)
    left = abs(math.hypot(-89.0 - x, y) - d)
    return (x, y) if right <= left else (-x, -y)


def _grp(pos) -> str:
    return "D" if str(pos or "").upper().startswith("D") else "F"


def player_rates(conn, teams, seasons, model=None, games_by_player=None, shots=None) -> dict:
    """``{team: {"skaters": {name: rates}, "goalies": {name: {...}}, "pim": events a game}}`` for ``teams``: every
    player whose newest game was for the club. ``games_by_player`` and ``shots`` may be handed in (tests, a slate
    read once)."""
    if games_by_player is None:
        from .nhl import model as M
        games_by_player = M.player_games(conn, set(teams), seasons)
    if shots is None:
        shots = shot_rows(conn, teams, seasons)
    fn = xg_fn(model)
    from .nhl import xg as X
    by_shooter: dict = {}
    for r in shots:
        if r.get("shooter"):
            by_shooter.setdefault(r["shooter"], []).append(r)
    pp = X.power_play(shots) if shots else {}
    out: dict = {t: {"skaters": {}, "goalies": {}, "pim": None, "pp": {}} for t in teams}
    team_pim: dict = {}
    # THE CLUB'S NEWEST GAMES (2026-12-02, as basketball's reader): ``missed``, the club's games since a skater's
    # newest of its newest MISSED_CAP, each game counted for the club it was played for (a traded man's old club's
    # games are not his new club's); _dressed fills no hole with a man who has missed simgameboard.ABSENT_GAMES
    team_days: dict = {}
    for p in (games_by_player or {}).values():
        if p.get("team") in out:
            team_days.setdefault(p["team"], set()).update(
                str(g.get("date") or "") for g in p.get("games") or [] if g.get("team", p["team"]) == p["team"])
    newest = {t: sorted(d, reverse=True)[:MISSED_CAP] for t, d in team_days.items()}
    for name, p in (games_by_player or {}).items():
        team = p.get("team")
        if team not in out:
            continue
        games = [g for g in (p.get("games") or [])][:GAMES]
        if not games:
            continue
        pos = str(p.get("position") or "")
        if pos.upper().startswith("G"):
            starts = [g for g in games if g.get("started") or (g.get("toi") or 0) > 30]
            sa = sum(float(g.get("shots_against") or 0) for g in starts)
            sv = sum(float(g.get("saves") or 0) for g in starts)
            out[team]["goalies"][name] = {"sv": round(sv / sa, 4) if sa > 0 else None, "games": len(starts),
                                          "starts": sum(1 for g in games if g.get("started"))}
            continue
        grp = _grp(pos)
        lg = LEAGUE60[grp]
        mins = sum(float(g.get("toi") or 0) for g in games)
        # his ice time: the newest ten games, the newest weighted most
        w = [0.85 ** i for i in range(min(10, len(games)))]
        toi = sum(wi * float(g.get("toi") or 0) for wi, g in zip(w, games)) / sum(w) if w else 0.0
        tot = {k: sum(float(g.get(k) or 0) for g in games)
               for k in ("goals", "assists", "sog", "blocks", "hits", "pim")}
        team_pim.setdefault(team, []).append((tot["pim"], len(games)))

        def per60(k, n):
            return (n + PRIOR_MIN[k] * lg[k] / 60.0) / (mins + PRIOR_MIN[k]) * 60.0
        day0 = games[-1].get("date") or ""
        mine = [r for r in by_shooter.get(name, []) if r.get("team") == team and str(r.get("date") or "") >= day0]
        att = len(mine)
        blk = sum(1 for r in mine if r.get("kind") == "block")
        unb = [r for r in mine if r.get("kind") in ("goal", "sog", "miss")]
        miss = sum(1 for r in unb if r.get("kind") == "miss")
        if att >= 5:
            att60 = per60("att", att)
        else:
            # no play-by-play of his: his shots on goal over the share of attempts that reach the net
            att60 = per60("att", tot["sog"] / ON_NET)
        prior_b = 0.23 if grp == "F" else 0.38
        row = {"pos": pos[:1].upper() or "C", "toi": round(toi, 2), "games": len(games),
               "att60": round(att60, 3), "a60": round(per60("a", tot["assists"]), 3),
               "blk60": round(per60("blk", tot["blocks"]), 3), "hit60": round(per60("hit", tot["hits"]), 3),
               "pim60": round(per60("pim", tot["pim"]), 3),
               "blk_own": round((blk + 60.0 * prior_b) / (att + 60.0), 4),
               "miss": round((miss + 80.0 * 0.29) / (len(unb) + 80.0), 4),
               "missed": sum(1 for d in newest.get(team, []) if d > str(games[0].get("date") or ""))}
        # his finishing: goals against his chances' expected goals (unblocked, an open net left out), shrunk hard
        if fn is not None and unb:
            ixg = sum(fn({"dist": r.get("dist"), "angle": r.get("angle"), "shot_type": r.get("shot_type"),
                          "rebound": r.get("rebound"), "rush": r.get("rush")})[1 if r.get("strength") == "PP" else 0]
                      for r in unb if not r.get("empty_net"))
            goals = sum(1 for r in unb if r.get("is_goal") and not r.get("empty_net"))
            row["fin"] = round((goals + 12.0) / (ixg + 12.0), 4)
        # the shootout: his finishing on shots on goal (league 10%), shrunk by thirty shots, square-rooted
        row["so"] = round(((tot["goals"] + 3.0) / (tot["sog"] + 30.0) / 0.10) ** 0.5, 3)
        # the places he shoots from: his newest unblocked attempts (an open net left out)
        tm = []
        for r in unb:
            if r.get("empty_net") or len(tm) >= SHOTS:
                continue
            x, y = _orient(r)
            if x < 25.0:
                continue
            tm.append([round(x, 1), round(y, 1), str(r.get("shot_type") or "wrist"), bool(r.get("rebound")),
                       bool(r.get("rush"))])
        if tm:
            row["shots"] = tm
        out[team]["skaters"][name] = row
    # each club's power-play units and its shooters' and passers' share on them
    for team in teams:
        t = pp.get(team) or {}
        units = {1: [], 2: []}
        ranked = sorted((t.get("players") or {}).items(), key=lambda kv: -(kv[1]["pp_points"] + kv[1]["pp_iff"] / 5))
        for n, pl in ranked:
            if pl.get("unit") in units and n in out[team]["skaters"]:
                units[pl["unit"]].append(n)
        out[team]["pp"] = {"units": [units[1][:5], units[2][:5]],
                           "players": {n: {"pp_iff": pl.get("pp_iff", 0), "pp_assists": pl.get("pp_assists", 0)}
                                       for n, pl in (t.get("players") or {}).items()}, "games": t.get("games") or 0}
        rows = team_pim.get(team) or []
        if rows:
            # a club's penalty minutes a game: its skaters' minutes over its games (the busiest skater's count)
            games = max(n for _p, n in rows) or 1
            out[team]["pim"] = round(sum(p for p, _n in rows) / games / PIM_EVENT, 3)
    return out


# ---- one game's inputs ---------------------------------------------------------------------------------------------

def _dressed(rates: dict, lines: dict, out: set) -> tuple:
    """The dressed twelve forwards and six defencemen: the board's lines and pairs less anyone out, each hole filled
    by the next skater by ice time; returns (skater names, forward lines, defence pairs)."""
    sk = rates.get("skaters") or {}
    # NOT IN THE CLUB'S NEWEST GAMES (2026-12-02, as basketball's reader): a skater who has missed
    # simgameboard.ABSENT_GAMES of them (hurt, scratched, sent down, listed or not) fills no hole the board's lines
    # leave; one the lines name plays
    named = set()
    for grp in ("forwards", "defence"):
        for ln in (lines or {}).get(grp) or []:
            named.update((ln.get("players") if isinstance(ln, dict) else ln) or [])
    alive = {n for n in sk if _norm(n) not in out and ((sk[n].get("missed") or 0) < SB.ABSENT_GAMES or n in named)}
    fwd_pool = sorted((n for n in alive if _grp(sk[n]["pos"]) == "F"), key=lambda n: -sk[n]["toi"])
    d_pool = sorted((n for n in alive if _grp(sk[n]["pos"]) == "D"), key=lambda n: -sk[n]["toi"])
    used: set = set()

    def grab(names, pool, size):
        got = [n for n in (names or []) if n in alive and n not in used][:size]
        for n in pool:
            if len(got) >= size:
                break
            if n not in used and n not in got:
                got.append(n)
        used.update(got)
        return got
    F, D = [], []
    # the pairs first; a line a forward short takes the spare defenceman, as a club dressing seven does
    for k in range(3):
        src = (lines.get("defence") or [])
        names = src[k] if k < len(src) else []
        names = names.get("players") if isinstance(names, dict) else names
        D.append(grab(names, d_pool, 2))
    for k in range(4):
        src = (lines.get("forwards") or [])
        names = src[k] if k < len(src) else []
        names = names.get("players") if isinstance(names, dict) else names
        got = grab(names, fwd_pool, 3)
        if len(got) < 3:
            got += grab([], d_pool, 3 - len(got))
        F.append(got)
    return sorted(used), F, D


def team_inputs(code: str, game: dict, board: dict, rates: dict, proj: dict, out: set, league_sog=None) -> dict:
    """The engine's team: its dressed skaters with their rates, its goalies, lines, pairs and power-play units, its
    shots for and against, its penalties and back-to-back, and the board's projections for its players."""
    r, out = rates.get(code) or {"skaters": {}, "goalies": {}, "pp": {}}, SB.out_at(out, code)
    tape = (game.get("tape") or {}).get(code) or {}
    lines = ((board or {}).get("lines") or {}).get(code) or {}
    names, F, D = _dressed(r, lines, out)
    sk = {}
    ppl = (r.get("pp") or {}).get("players") or {}
    pp_games = max(1, int((r.get("pp") or {}).get("games") or 1))
    myproj = (proj or {}).get(code) or {}
    for n in names:
        row = dict(r["skaters"][n])
        p = ppl.get(n) or {}
        # his power-play attempts and assists a game against his even-strength ones: who shoots and who sets up
        # when the unit is out (his unit's minutes are the same for the five on it)
        row["pp_att60"] = round(row["att60"] * 0.6 + (float(p.get("pp_iff") or 0) / pp_games) * 30.0, 3)
        row["pp_a60"] = round(row["a60"] * 1.2 + (float(p.get("pp_assists") or 0) / pp_games) * 30.0, 3)
        mins = _f((myproj.get(n) or {}).get("toi"))
        if mins and mins > 3:
            row["toi"] = round(0.5 * row["toi"] + 0.5 * mins, 2)
        sk[n] = row
    goalies = {}
    starter = tape.get("starter")
    for name, g in (r.get("goalies") or {}).items():
        if _norm(name) in out and name != starter:
            continue
        goalies[name] = dict(g)
    if starter:
        g = goalies.setdefault(starter, {})
        if tape.get("starter_gsax") is not None:
            g["gsax"] = tape.get("starter_gsax")
            g["games"] = tape.get("starter_gsax_games") or g.get("games") or 20
        if tape.get("starter_sv"):
            g["sv"] = tape.get("starter_sv")
    backup = tape.get("likely_backup")
    if not backup or backup == starter or backup not in goalies:
        rest = sorted((n for n in goalies if n != starter), key=lambda n: -(goalies[n].get("starts") or 0))
        backup = rest[0] if rest else None
    if backup and tape.get("likely_backup_rate") and backup in goalies:
        goalies[backup].setdefault("sv", tape.get("likely_backup_rate"))
    units = [[n for n in u if n in sk] for u in ((r.get("pp") or {}).get("units") or [])]
    proj_out = {n: {k: v for k, v in mk.items() if k in PROJ_MARKETS or k == "toi"}
                for n, mk in myproj.items() if n in sk or n == starter}
    return {"skaters": sk, "goalies": goalies, "starter": starter, "backup": backup,
            "lines": {"forwards": F, "defence": D}, "pp_units": [u for u in units if len(u) >= 3],
            "sog_for": _f(tape.get("sog_for")), "sog_against": _f(tape.get("sog_against")),
            "pen": r.get("pim"), "b2b": bool(tape.get("b2b")), "proj": proj_out,
            "starter_sure": bool(tape.get("starter_sure"))}


def league_sog(board: dict) -> float | None:
    """The slate's clubs' shots on goal for, averaged: the league's level the targets are read against."""
    xs = []
    for g in (board or {}).get("games") or []:
        for v in (((g or {}).get("nhl_tape") or {}).get("sides") or {}).values():
            x = _f((v or {}).get("sog_for"))
            if x:
                xs.append(x)
    return round(sum(xs) / len(xs), 3) if len(xs) >= 4 else None


def game_inputs(game: dict, board: dict, rates: dict, proj: dict, out: set, rmap: dict | None = None) -> dict | None:
    """Everything engine/simrink plays one game from, or None when either club has no skaters on file. ``rmap``
    (engine/rinkfit.sim_defence: each club's defence map, only once the box's held-out reading holds) hands each club
    its own, which the engine plays on its opponents' shooters."""
    teams = {}
    lg = league_sog(board)
    for code in (game["away"], game["home"]):
        t = team_inputs(code, game, board, rates, proj, out, lg)
        if len(t["skaters"]) < 10:
            return None
        if rmap and rmap.get(code):
            t["rmap"] = rmap[code]
        teams[code] = t
    return {"league": "nhl", "home": game["home"], "away": game["away"], "date": game.get("date"),
            "spread": game.get("spread"), "total": game.get("total"), "home_ml": game.get("home_ml"),
            "away_ml": game.get("away_ml"), "market": game.get("market") or {}, "league_sog": lg,
            "playoff": bool(game.get("playoff")), "teams": teams}


#: The market's chances to the step a game is played again for: two and a half points (the prediction markets' prices
#: move a cent at a time all day, and a cent moves nothing the page shows).
MARKET_STEP = 0.025


def inputs_key(inputs: dict, version: int, trials: int) -> str:
    """Everything a game is played from, to the precision that changes what is shown: the market to MARKET_STEP,
    the line to the half goal, each rate to two places."""
    core = dict(inputs)
    mk = dict(core.get("market") or {})
    core["market"] = {k: (None if v is None else round(round(float(v) / MARKET_STEP) * MARKET_STEP, 4))
                      for k, v in mk.items()}
    core.pop("home_ml", None)
    core.pop("away_ml", None)
    return SB.inputs_key(core, version, trials)


#: OUR GOAL SCORERS ARE COUNTED TOO (7 December 2026; engine/nhl/scorers, the NHL's Long Shots). The board's
#: scorer picks on a game ride beside its Most Likely and Edge picks, each as his anytime goal at the price it was
#: picked at, so a game's 10,000 games say how often each scored against our chance and the price's.
SCORER_KIND = "scorer"


def game_props(board: dict, game: dict) -> list:
    """The board's picks on one game (simgameboard.game_props: every Most Likely row and staked Edge pick), then our
    goal-scorer picks on it (the board's `goal_scorers` picks, else its `long_shots`), once each."""
    out = SB.game_props(board, game)
    teams = {game.get("home"), game.get("away")}
    seen = {(p.get("player"), p.get("market"), str(p.get("side") or "").lower()) for p in out}
    picks = ((board or {}).get("goal_scorers") or {}).get("picks") or (board or {}).get("long_shots") or []
    for r in picks if isinstance(picks, list) else []:
        if not isinstance(r, dict) or r.get("team") not in teams or not r.get("player"):
            continue
        key = (r.get("player"), "anytime_goal", "over")
        if key in seen:
            continue
        seen.add(key)
        out.append({"player": r.get("player"), "team": r.get("team"), "market": "anytime_goal", "side": "OVER",
                    "line": 0.5, "hit_prob": r.get("prob"), "odds": r.get("odds"), "kind": SCORER_KIND})
    return out


def game_parlays(board: dict, game: dict) -> list:
    return SB.game_parlays(board, game)
