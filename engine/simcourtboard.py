"""The NBA Sim Game's inputs (engine/simcourt), read off the NBA board and the history database.

Ethan, 2026-12-01: "make sure we are using all of our data and shit like that for simulated games too ... Wveeey
single data we use must be used for this too". What an NBA game is played from, and where each number comes from:

  * each player's game (player_game_logs, his newest GAMES games for the club): his minutes, and his shots, threes,
    free throws, turnovers, assists, offensive and defensive rebounds, steals and blocks a minute; whether he started;
  * each player's shots (nba_shots, the league's play-by-play): his tries and makes in each zone (at the rim, the rest
    of the paint, mid-range, the corner three, above the break), his newest SPOTS tries as the spots he shoots from,
    and when in the game they come — each minute of the forty-eight's share of his shots, times his minutes, is his
    share of the floor at that minute (a starter's first seven minutes and his rest; a reserve's late first quarter),
    the pattern the simulation lays his minutes over;
  * the minutes he plays tonight: the board's projection where it prices him (engine/nba/minutes: rest, blowout risk,
    role, the minutes an absence opens), his own recent minutes where it does not, each side's shared out to 240;
  * who is out (the board's tape and the injury report);
  * each side's pace, ball security, offensive glass and shooting against the other's defence (the board's tape,
    engine/nba/teams), and a back-to-back;
  * the board's own projections for every player it prices (points, rebounds, assists, threes, steals, blocks and
    turnovers), which the calibration pulls each player to;
  * the market: the vig-free moneyline (the books' own, the board's crowd read), the prediction markets' over and the
    home side's spread where they quote tonight's numbers.

Every rate is shrunk toward his position's league rate (engine/simcourt.POS_RATE) by a fixed number of minutes, every
zone toward his position's mix, so a call-up with three games reads near an average player at his spot and a regular
reads as himself.
"""

from __future__ import annotations

import math
import re

from . import simgameboard as SB

#: The NBA board's markets the projections are read from (the board's own names).
PROJ_MARKETS = ("pts", "reb", "ast", "fg3m", "stl", "blk", "tov")
#: A player's newest games his rates read, and his newest tries kept as his spots.
GAMES = 20
SPOTS = 60
#: The share of the floor at a minute is read from the shots a player took in it: three minutes either side count
#: (a minute's own few shots say little), and nothing above this.
CURVE_SMOOTH = 1
CURVE_CAP = 0.98
OUT_STATUSES = ("out", "doubtful", "suspended", "inactive", "not with team", "g league", "injured reserve")
_MINUTES = re.compile(r"Projected\s+([\d.]+)\s+min")
ZONE_INDEX = {"ra": 0, "paint": 1, "mid": 2, "corner3": 3, "above3": 4}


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
    and the home side's cover (the prediction markets', only where they quote the board's own numbers)."""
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
        tape = ((g.get("nba_tape") or {}).get("sides") or {}) if isinstance(g.get("nba_tape"), dict) else {}
        out.append({"home": g["home"], "away": g["away"], "spread": _f(g.get("spread"), -2.5), "total": total,
                    "home_ml": g.get("home_ml"), "away_ml": g.get("away_ml"),
                    "date": str(g.get("date") or ""), "kickoff": str(g.get("kickoff") or ""), "state": state,
                    "market": market(g), "tape": tape})
    out.sort(key=lambda g: (g["date"], g["kickoff"]))
    return out


def projections(board: dict) -> dict:
    """``{team: {player: {market: projection, "min": minutes}}}`` off the NBA board's prop rows: each market the
    simulation keeps, and his projected minutes (the row's first reason says them: "Projected 34.2 min × ...")."""
    out: dict = {}
    for r in (board or {}).get("recommendations") or []:
        if not isinstance(r, dict):
            continue
        if str(r.get("injury_status") or "").strip().lower() in ("out", "doubtful"):
            continue
        row = None
        if r.get("market") in PROJ_MARKETS:
            v = _f(r.get("projection"))
            if v is not None and v >= 0:
                row = out.setdefault(r.get("team"), {}).setdefault(r.get("player"), {})
                row.setdefault(r["market"], v)
        mins = _f(r.get("proj_minutes"))
        if mins is None:
            m = _MINUTES.search(str((r.get("reasons") or [""])[0]))
            mins = _f(m.group(1)) if m else None
        if mins is not None and 0 < mins <= 48:
            if row is None:
                row = out.setdefault(r.get("team"), {}).setdefault(r.get("player"), {})
            row.setdefault("min", mins)
    return out


def out_players(game: dict, injuries: dict | None) -> set:
    """The game's players who will not play: the tape's injuries and the injury report's (normalised names)."""
    out = set(SB.out_players(injuries, "nba"))
    for side in (game.get("tape") or {}).values():
        for r in (side or {}).get("injuries") or []:
            status = str((r or {}).get("status") or "").strip().lower()
            if any(status == s or status.startswith(s + " ") for s in OUT_STATUSES):
                out.add(_norm(r.get("player")))
    return out


# ---- the history database ------------------------------------------------------------------------------------------

def player_games(conn, teams, seasons) -> dict:
    """``{player: {"team", "games": [{date, game_id, starter, min, pts, ...}, newest first]}}`` for every player whose
    newest game was for one of ``teams`` (his games for that club only, newest GAMES). Read by club (the logs' team
    index); a man whose newest game anywhere is for another club has been traded away and is left out."""
    if not teams:
        return {}
    teams = list(teams)
    q = (f"SELECT player, team, period, game_id, position, market, value FROM player_game_logs WHERE sport='nba' "
         f"AND team IN ({','.join('?' * len(teams))}) AND season IN ({','.join('?' * len(seasons))})")
    games: dict = {}
    for player, team, day, gid, pos, mk, v in conn.execute(q, teams + list(seasons)):
        g = games.setdefault(player, {}).setdefault((str(day), str(gid)), {"date": str(day), "game_id": str(gid),
                                                                          "team": team, "starter": pos == "S"})
        g[mk] = _f(v, 0.0)
    newest = {}
    names = list(games)
    for k in range(0, len(names), 400):
        chunk = names[k:k + 400]
        q = (f"SELECT player, MAX(period) FROM player_game_logs WHERE sport='nba' AND player IN "
             f"({','.join('?' * len(chunk))}) AND season IN ({','.join('?' * len(seasons))}) GROUP BY player")
        for player, day in conn.execute(q, chunk + list(seasons)):
            newest[player] = str(day or "")
    out = {}
    for player, by in games.items():
        rows = sorted(by.values(), key=lambda g: g["date"], reverse=True)
        if not rows or newest.get(player, rows[0]["date"]) > rows[0]["date"]:
            continue
        team = rows[0]["team"]
        mine = [g for g in rows if g["team"] == team and (g.get("min") or 0.0) > 0][:GAMES]
        if mine:
            out[player] = {"team": team, "games": mine}
    return out


def shot_rows(conn, teams, seasons) -> list:
    """The clubs' field-goal tries of ``seasons`` (newest first)."""
    if not teams:
        return []
    try:
        q = (f"SELECT game_id, date, player, team, period, clock, kind, made, x, y, zone FROM nba_shots WHERE "
             f"team IN ({','.join('?' * len(teams))}) AND season IN ({','.join('?' * len(seasons))}) "
             f"AND kind IN ('2pt', '3pt') ORDER BY date DESC")
        cols = ("game_id", "date", "player", "team", "period", "clock", "kind", "made", "x", "y", "zone")
        return [dict(zip(cols, r)) for r in conn.execute(q, list(teams) + list(seasons))]
    except Exception:                                           # noqa: BLE001 — no shots table: the logs alone
        return []


def _clock_left(c) -> float | None:
    s = str(c or "").strip()
    m = re.fullmatch(r"(\d+):(\d{1,2})(?:\.\d+)?", s)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    m = re.fullmatch(r"PT(?:(\d+)M)?(?:([\d.]+)S)?", s)
    if m:
        return int(m.group(1) or 0) * 60 + float(m.group(2) or 0.0)
    return _f(s)


def minute_of(period, clock) -> int | None:
    """The game minute (0-47; 48 any overtime) a play at ``clock`` left in ``period`` came in."""
    p = int(_f(period, 0) or 0)
    left = _clock_left(clock)
    if p <= 0 or left is None:
        return None
    if p > 4:
        return 48
    return max(0, min(47, (p - 1) * 12 + int((720.0 - min(720.0, left)) // 60.0)))


def curve_of(minutes_at: list, n_games: int, avg_min: float) -> list | None:
    """A player's share of the floor at each of the forty-eight minutes off when his shots came: a minute's share of
    his shots times his minutes a game (a player shooting evenly while on the floor), smoothed over the minutes
    either side and held under CURVE_CAP; None with no shots."""
    n = sum(minutes_at[:48])
    if n <= 0 or avg_min <= 0:
        return None
    raw = [avg_min * c / n for c in minutes_at[:48]]
    out = []
    for m in range(48):
        lo, hi = max(0, m - CURVE_SMOOTH), min(47, m + CURVE_SMOOTH)
        out.append(round(min(CURVE_CAP, sum(raw[lo:hi + 1]) / (hi - lo + 1)), 4))
    return out


def player_rates(conn, teams, seasons, games_by_player=None, shots=None) -> dict:
    """``{team: {name: rates}}`` for ``teams``: every player whose newest game was for the club. ``games_by_player``
    and ``shots`` may be handed in (tests, a slate read once)."""
    if games_by_player is None:
        games_by_player = player_games(conn, teams, seasons)
    if shots is None:
        shots = shot_rows(conn, teams, seasons)
    by_shooter: dict = {}
    for r in shots:
        if r.get("player"):
            by_shooter.setdefault((r["player"], r.get("team")), []).append(r)
    out: dict = {t: {} for t in teams}
    for name, p in (games_by_player or {}).items():
        team = p.get("team")
        if team not in out:
            continue
        games = p.get("games") or []
        if not games:
            continue
        mins = sum(float(g.get("min") or 0.0) for g in games)
        if mins <= 0:
            continue
        tot = {k: sum(float(g.get(k) or 0.0) for g in games)
               for k in ("pts", "fga", "fta", "ftm", "fg3a", "tov", "ast", "oreb", "reb", "stl", "blk")}
        # his minutes: the newest ten, the newest weighted most (the minutes engine's own recency, roughly)
        w = [0.85 ** i for i in range(min(10, len(games)))]
        recent = sum(wi * float(g.get("min") or 0.0) for wi, g in zip(w, games)) / sum(w)
        row = {"games": len(games), "minutes": round(mins, 1), "min": round(recent, 2),
               "starter": sum(1 for g in games[:5] if g.get("starter")) >= 3,
               "fga": round(tot["fga"] / mins, 4), "fta": round(tot["fta"] / mins, 4),
               "fg3a": round(tot["fg3a"] / mins, 4), "tov": round(tot["tov"] / mins, 4),
               "ast": round(tot["ast"] / mins, 4), "oreb": round(tot["oreb"] / mins, 4),
               "dreb": round(max(0.0, tot["reb"] - tot["oreb"]) / mins, 4), "stl": round(tot["stl"] / mins, 4),
               "blk": round(tot["blk"] / mins, 4), "ftm": tot["ftm"], "ftas": tot["fta"]}
        # his position as his numbers read it (the board's rows carry none): the glass and the blocks, the passing
        reb_m, blk_m, ast_m = (tot["reb"]) / mins, tot["blk"] / mins, tot["ast"] / mins
        row["pos"] = "C" if reb_m >= 0.27 and blk_m >= 0.028 else "G" if ast_m >= 0.15 or (
            reb_m < 0.15 and tot["fg3a"] / mins >= 0.15) else "F"
        # his shots: the zones, the spots, and when in the game they came
        day0 = games[-1].get("date") or ""
        mine = [r for r in by_shooter.get((name, team), []) if str(r.get("date") or "") >= day0]
        zt, zm = [0] * 5, [0] * 5
        at = [0] * 49
        spots = []
        played = {str(r.get("game_id")) for r in mine}
        for r in mine:
            z = ZONE_INDEX.get(str(r.get("zone") or ""))
            if z is None:
                continue
            zt[z] += 1
            zm[z] += 1 if r.get("made") else 0
            m = minute_of(r.get("period"), r.get("clock"))
            if m is not None:
                at[m] += 1
            if len(spots) < SPOTS and _f(r.get("x")) is not None and _f(r.get("y")) is not None:
                spots.append([round(_f(r["x"]), 1), round(_f(r["y"]), 1), z, 1 if r.get("made") else 0])
        if sum(zt):
            row["zones"], row["zmade"] = zt, zm
            row["spots"] = spots
            avg_min = mins / max(1, len(games))
            if played:
                # the minutes of the games his shots are from (a game with no shot of his still counts)
                avg_min = sum(float(g.get("min") or 0.0) for g in games if str(g.get("game_id")) in played) \
                    / len(played)
            cv = curve_of(at, len(played), avg_min)
            if cv:
                row["curve"], row["curve_n"] = cv, sum(at[:48])
        out[team][name] = row
    return out


# ---- one game's inputs ---------------------------------------------------------------------------------------------

def team_inputs(code: str, game: dict, rates: dict, proj: dict, out: set) -> dict:
    """The engine's team: its players who are not out (each with his rates, his position and his minutes tonight),
    its tape (pace, ball security, the glass, the defence) and the board's projections for its players."""
    r = rates.get(code) or {}
    tape = (game.get("tape") or {}).get(code) or {}
    myproj = (proj or {}).get(code) or {}
    players = {}
    for name, row in r.items():
        if _norm(name) in out:
            continue
        p = dict(row)
        mk = myproj.get(name) or {}
        if mk.get("min") is not None:
            p["min"] = float(mk["min"])
        if (p.get("min") or 0.0) < 1.0 and not mk:
            continue
        players[name] = p
    proj_out = {n: {k: v for k, v in mk.items() if k in PROJ_MARKETS or k == "min"}
                for n, mk in myproj.items() if n in players}
    rest = str(tape.get("rest") or "").lower()
    return {"players": players, "pace": _f(tape.get("pace")), "efg": _f(tape.get("efg")),
            "opp_efg": _f(tape.get("opp_efg")), "tov_pct": _f(tape.get("tov_pct")),
            "opp_tov_pct": _f(tape.get("opp_tov_pct")), "oreb_pct": _f(tape.get("oreb_pct")),
            "b2b": rest in ("b2b", "0day", "back-to-back", "0 days"), "proj": proj_out}


def league_pace(board: dict) -> float | None:
    """The slate's clubs' pace, averaged: the league's level the pace is read against."""
    xs = []
    for g in (board or {}).get("games") or []:
        for v in (((g or {}).get("nba_tape") or {}).get("sides") or {}).values():
            x = _f((v or {}).get("pace"))
            if x:
                xs.append(x)
    return round(sum(xs) / len(xs), 3) if len(xs) >= 4 else None


def game_inputs(game: dict, board: dict, rates: dict, proj: dict, out: set) -> dict | None:
    """Everything engine/simcourt plays one game from, or None when either club has fewer than eight players on
    file."""
    teams = {}
    for code in (game["away"], game["home"]):
        t = team_inputs(code, game, rates, proj, out)
        if len(t["players"]) < 8:
            return None
        teams[code] = t
    return {"league": "nba", "home": game["home"], "away": game["away"], "date": game.get("date"),
            "spread": game.get("spread"), "total": game.get("total"), "home_ml": game.get("home_ml"),
            "away_ml": game.get("away_ml"), "market": game.get("market") or {}, "league_pace": league_pace(board),
            "teams": teams}


#: The market's chances to the step a game is played again for (the prediction markets' prices move a cent at a time
#: all day, and a cent moves nothing the page shows).
MARKET_STEP = 0.025


def inputs_key(inputs: dict, version: int, trials: int) -> str:
    """Everything a game is played from, to the precision that changes what is shown: the market to MARKET_STEP, the
    line to the half point, each rate to its stored places."""
    core = dict(inputs)
    mk = dict(core.get("market") or {})
    core["market"] = {k: (None if v is None else round(round(float(v) / MARKET_STEP) * MARKET_STEP, 4))
                      for k, v in mk.items()}
    core.pop("home_ml", None)
    core.pop("away_ml", None)
    return SB.inputs_key(core, version, trials)


def game_props(board: dict, game: dict) -> list:
    return SB.game_props(board, game)


def game_parlays(board: dict, game: dict) -> list:
    return SB.game_parlays(board, game)
