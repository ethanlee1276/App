"""The NBA Sim Game's inputs (engine/simcourt), read off the NBA board and the history database; and college
basketball's (``league="cbb"``, 2026-12-02), read the same way off the college board: its schools' logs (sport 'cbb'),
its shots (cbb_shots: the same frame and zones, college's own court), its two twenty-minute halves; and the WNBA's
(``league="wnba"``, 2026-12-02) off its board (web/data/wnba.json, the NBA's build by the WNBA's league): its clubs'
logs (sport 'wnba'), its four ten-minute quarters. The WNBA keeps no shot table: each player's zones are her
position's mix with her own share of threes off her box scores, her twos and threes made as often as her box scores
say (``box_fg``), and when in the game she plays is the WNBA's starter's or reserve's pattern.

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

#: Each league's game: (regulation minutes, periods). The tape's pace is a pace per 48 in every league
#: (engine/nba/teams), so a forty-minute game's possessions are that times 40/48.
GAME = {"nba": (48, 4), "cbb": (40, 2), "wnba": (40, 4)}
#: Each league's shot table (engine/nba/shots.TABLES); the WNBA keeps none.
SHOT_TABLE = {"nba": "nba_shots", "cbb": "cbb_shots"}
#: The numbers a player's position is read from, a minute: (a big's rebounds and blocks, a guard's assists, a guard's
#: threes with few rebounds). College's off the NBA's by its rates (engine/simcourt.NCAA_RATE: assists 0.59 of the
#: NBA's a minute, blocks 0.81, threes about 0.72); the WNBA's by its own (engine/simcourt.WNBA_RATE: rebounds about
#: 0.93 of the NBA's a minute, blocks 0.94, assists 0.92, threes about 0.75).
POS_READ = {"nba": (0.27, 0.028, 0.15, 0.15, 0.15), "cbb": (0.25, 0.023, 0.09, 0.15, 0.11),
            "wnba": (0.25, 0.026, 0.14, 0.14, 0.11)}


def _game(league) -> tuple:
    return GAME.get(str(league or "nba"), GAME["nba"])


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
#: The club's newest games each man's absence is counted in (``missed``), and what the kept rates are read by: a slate's
#: rates kept from before ``missed`` was counted are read again (simgame_build.rates_stamp). 5: two men with one name
#: (`player_games`, 29 December 2026).
MISSED_CAP = 10
RATES_VERSION = 5
#: WHO SITS TONIGHT (8 December 2026). A man's minutes are the mean of the games he PLAYED (`player_rates`), and a
#: side's 200 (240) are shared out over every man listed; so a reserve who plays 3 minutes in four games of ten is given
#: 3 every night, and the men who play give up what he never plays. College's sim record ran its graded men over their
#: ranges (minutes 15.8% over and 1.6% under on 246 lines). Replayed on 3,751 real 2025-26 college team-games (each club
#: as the rule reads it that morning, overtime left out): the share-out gave 15.4 minutes a team-game to men who then
#: sat, and the starters played 2.5 minutes more than they were given (2.8 at the median), the bench 0.2. Where a league
#: is here, a man the board does not price is given his minutes times his share of the club's games (`plays`: its
#: newest PLAYS_GAMES since his first, the newest weighted most), and the engine draws once a game whether he plays
#: (engine/simcourt PLAYS): 11.7 minutes to men who sat, the starters 1.4 short, the bench's median miss 0.0 against
#: the sims' own median. The share says who plays: men at 10-20% played 22% of the nights, at 90-100% 96%. The NBA's
#: record is inside its ranges (3.7% under, 6.2% over on 81 lines) and its board prices the rotation, whose minutes
#: are the board's: it stays as it was, to the bit.
SIT_LEAGUES = frozenset({"cbb"})
PLAYS_GAMES = 10
#: The minutes on file a man the board does not price needs before his own rates a minute are his line (team_inputs).
OWN_MIN = 60.0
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
    simulation keeps (the number its posted chance implies, simgameboard.posted), and his projected minutes (the
    row's first reason says them: "Projected 34.2 min × ...")."""
    out: dict = {}
    for r in (board or {}).get("recommendations") or []:
        if not isinstance(r, dict):
            continue
        if str(r.get("injury_status") or "").strip().lower() in ("out", "doubtful"):
            continue
        row = None
        if r.get("market") in PROJ_MARKETS:
            v = SB.posted(r)          # the number the posted chance implies (simgameboard.SIM_POSTED)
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


def out_players(game: dict, injuries: dict | None, league: str = "nba", two: dict | None = None) -> set:
    """The game's players who will not play: the tape's injuries and the injury report's (normalised names; a name two
    clubs carry, ``two``, at its own club: simgameboard.out_players)."""
    out = set(SB.out_players(injuries, league, two))
    for side in (game.get("tape") or {}).values():
        for r in (side or {}).get("injuries") or []:
            # every league's out words (simgameboard.OUT_WORDS), the tape's as the injury report's
            if SB._status_in((r or {}).get("status"), SB.OUT_WORDS + OUT_STATUSES):
                out.add(_norm(r.get("player")))
    return out


# ---- the history database ------------------------------------------------------------------------------------------

def player_games(conn, teams, seasons, league: str = "nba") -> dict:
    """``{player: {"team", "games": [{date, game_id, starter, min, pts, ...}, newest first]}}`` for every player whose
    newest game was for one of ``teams`` (his games for that club only, newest GAMES). Read by club (the logs' team
    index); a man whose newest game anywhere is for another club has been traded away (or, in college, has
    transferred) and is left out.

    TWO MEN WITH ONE NAME (29 December 2026, college's). The logs name a man and carry no number for him, so the
    second student with a name looked like the first one transferred, and whoever had played less recently was left
    out of his own school's sims: 23 men with four games or more on 28 December, Auburn's Caleb Williams among them
    for Georgetown's. A college player plays for one school a season, so a name in two schools' games of one season
    is two men (ESPN's own ids: 116 of 117 such pairs in 2026-27), each read at his own school; where two are in
    ``teams`` the rest ride under the first's ``others``, ``[{"team", "games"}]``. A pro does change clubs within a
    season (the NBA's 1,611 such pairs since 2022-23 are each one man), and the pros' are read as before."""
    if not teams:
        return {}
    teams = list(teams)
    sport = league if league in ("cbb", "wnba") else "nba"
    q = (f"SELECT player, team, period, game_id, position, market, value FROM player_game_logs WHERE sport=? "
         f"AND team IN ({','.join('?' * len(teams))}) AND season IN ({','.join('?' * len(seasons))})")
    games: dict = {}
    for player, team, day, gid, pos, mk, v in conn.execute(q, [sport] + teams + list(seasons)):
        g = games.setdefault(player, {}).setdefault((str(day), str(gid)), {"date": str(day), "game_id": str(gid),
                                                                          "team": team, "starter": pos == "S"})
        g[mk] = _f(v, 0.0)
    newest = {}
    names = list(games)
    for k in range(0, len(names), 400):
        chunk = names[k:k + 400]
        q = (f"SELECT player, MAX(period) FROM player_game_logs WHERE sport=? AND player IN "
             f"({','.join('?' * len(chunk))}) AND season IN ({','.join('?' * len(seasons))}) GROUP BY player")
        for player, day in conn.execute(q, [sport] + chunk + list(seasons)):
            newest[player] = str(day or "")
    out, shared = {}, {}
    for player, by in games.items():
        rows = sorted(by.values(), key=lambda g: g["date"], reverse=True)
        if sport == "cbb" and (newest.get(player, "") > rows[0]["date"] or len({g["team"] for g in rows}) > 1):
            shared[player] = rows                       # more than one school has the name: read apart below
            continue
        if not rows or newest.get(player, rows[0]["date"]) > rows[0]["date"]:
            continue
        team = rows[0]["team"]
        mine = [g for g in rows if g["team"] == team and (g.get("min") or 0.0) > 0][:GAMES]
        if mine:
            out[player] = {"team": team, "games": mine}
    schools = _schools(conn, sorted(shared), seasons) if shared else {}
    for player, rows in shared.items():
        men = []
        for team in dict.fromkeys(g["team"] for g in rows):
            mine = [g for g in rows if g["team"] == team and (g.get("min") or 0.0) > 0][:GAMES]
            if mine and not _transferred(schools.get(player) or {}, team):
                men.append({"team": team, "games": mine})
        if men:
            out[player] = dict(men[0], others=men[1:]) if len(men) > 1 else men[0]
    return out


def _schools(conn, names, seasons) -> dict:
    """``{player: {school: (the seasons he played there, his last day there)}}``, college's, any school (his minutes'
    rows alone: one a game)."""
    out: dict = {}
    for k in range(0, len(names), 400):
        chunk = names[k:k + 400]
        q = (f"SELECT player, team, season, MAX(period) FROM player_game_logs WHERE sport='cbb' AND market='min' "
             f"AND player IN ({','.join('?' * len(chunk))}) AND season IN ({','.join('?' * len(seasons))}) "
             f"GROUP BY player, team, season")
        for player, team, season, day in conn.execute(q, chunk + list(seasons)):
            at = out.setdefault(player, {})
            years, last = at.get(team) or (frozenset(), "")
            at[team] = (years | {season}, max(last, str(day or "")))
    return out


def _transferred(at: dict, team: str) -> bool:
    """Whether the man of the name who played for ``team`` plays for another school now (``at``, `_schools`): one with
    the name's later games and none in a season he played here (in one season, two schools' games are two men's)."""
    years, last = at.get(team) or (frozenset(), "")
    return any(day > last and not (seen & years) for school, (seen, day) in at.items() if school != team)


def shot_rows(conn, teams, seasons, league: str = "nba") -> list:
    """The clubs' field-goal tries of ``seasons`` (newest first), off the league's own table; none for a league that
    keeps no table (the WNBA's)."""
    table = SHOT_TABLE.get(str(league or "nba"))
    if not teams or not table:
        return []
    try:
        q = (f"SELECT game_id, date, player, team, period, clock, kind, made, x, y, zone FROM "
             f"{table} WHERE "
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


def minute_of(period, clock, league: str = "nba") -> int | None:
    """The game minute (0-47; 48 any overtime) a play at ``clock`` left in ``period`` came in; college's 0-39 (40
    any overtime) through its two twenty-minute halves, the WNBA's through its four ten-minute quarters."""
    minutes, periods = _game(league)
    per_min = minutes // periods
    per_len = per_min * 60.0
    p = int(_f(period, 0) or 0)
    left = _clock_left(clock)
    if p <= 0 or left is None:
        return None
    if p > periods:
        return minutes
    return max(0, min(minutes - 1, (p - 1) * per_min + int((per_len - min(per_len, left)) // 60.0)))


def curve_of(minutes_at: list, n_games: int, avg_min: float, minutes: int = 48) -> list | None:
    """A player's share of the floor at each of the game's minutes (forty-eight; college's forty) off when his shots
    came: a minute's share of his shots times his minutes a game (a player shooting evenly while on the floor),
    smoothed over the minutes either side and held under CURVE_CAP; None with no shots."""
    n = sum(minutes_at[:minutes])
    if n <= 0 or avg_min <= 0:
        return None
    raw = [avg_min * c / n for c in minutes_at[:minutes]]
    out = []
    for m in range(minutes):
        lo, hi = max(0, m - CURVE_SMOOTH), min(minutes - 1, m + CURVE_SMOOTH)
        out.append(round(min(CURVE_CAP, sum(raw[lo:hi + 1]) / (hi - lo + 1)), 4))
    return out


def player_rates(conn, teams, seasons, games_by_player=None, shots=None, league: str = "nba") -> dict:
    """``{team: {name: rates}}`` for ``teams``: every player whose newest game was for the club. ``games_by_player``
    and ``shots`` may be handed in (tests, a slate read once)."""
    if games_by_player is None:
        games_by_player = player_games(conn, teams, seasons, league)
    # each man under his name, two who share one apart (`player_games`' ``others``)
    men = [(name, q) for name, p in (games_by_player or {}).items() for q in [p, *(p.get("others") or [])]]
    if shots is None:
        shots = shot_rows(conn, teams, seasons, league)
    nmin = _game(league)[0]
    big_reb, big_blk, g_ast, g_reb, g_three = POS_READ.get(league, POS_READ["nba"])
    by_shooter: dict = {}
    for r in shots:
        if r.get("player"):
            by_shooter.setdefault((r["player"], r.get("team")), []).append(r)
    out: dict = {t: {} for t in teams}
    # THE CLUB'S NEWEST GAMES (2026-12-02; Ethan: "you are still using players in the simulation that are injured ...
    # make sure we never run into that issue again for any sport"): each man's games are the ones he played, so a man
    # out three weeks with nothing on the injury report still read his old minutes. ``missed``: the club's games since
    # his newest, of its newest MISSED_CAP (team_inputs leaves him out from simgameboard.ABSENT_GAMES, as the NFL's
    # reader does, unless the board prices him tonight)
    team_days: dict = {}
    for _name, p in men:
        if p.get("team") in out:
            team_days.setdefault(p["team"], set()).update(str(g.get("date") or "") for g in p.get("games") or [])
    newest = {t: sorted(d, reverse=True)[:MISSED_CAP] for t, d in team_days.items()}
    for name, p in men:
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
               for k in ("pts", "fga", "fta", "ftm", "fg3a", "fg3m", "tov", "ast", "oreb", "reb", "stl", "blk")}
        # his minutes: the newest ten, the newest weighted most (the minutes engine's own recency, roughly)
        w = [0.85 ** i for i in range(min(10, len(games)))]
        recent = sum(wi * float(g.get("min") or 0.0) for wi, g in zip(w, games)) / sum(w)
        # his share of the club's games since his first here (the newest PLAYS_GAMES, weighted as his minutes are)
        on = {str(g.get("date") or "") for g in games}
        span = [d for d in sorted(team_days.get(team) or (), reverse=True)
                if d >= str(games[-1].get("date") or "")][:PLAYS_GAMES]
        wp = [0.85 ** i for i in range(len(span))]
        plays = sum(wi for wi, d in zip(wp, span) if d in on) / sum(wp) if span else 1.0
        row = {"games": len(games), "minutes": round(mins, 1), "min": round(recent, 2), "plays": round(plays, 3),
               "starter": sum(1 for g in games[:5] if g.get("starter")) >= 3,
               "fga": round(tot["fga"] / mins, 4), "fta": round(tot["fta"] / mins, 4),
               "fg3a": round(tot["fg3a"] / mins, 4), "tov": round(tot["tov"] / mins, 4),
               "ast": round(tot["ast"] / mins, 4), "oreb": round(tot["oreb"] / mins, 4),
               "dreb": round(max(0.0, tot["reb"] - tot["oreb"]) / mins, 4), "stl": round(tot["stl"] / mins, 4),
               "blk": round(tot["blk"] / mins, 4), "ftm": tot["ftm"], "ftas": tot["fta"],
               "pts": round(tot["pts"] / mins, 4), "fg3m": round(tot["fg3m"] / mins, 4),
               "missed": sum(1 for d in newest.get(team, []) if d > str(games[0].get("date") or ""))}
        if not SHOT_TABLE.get(str(league or "nba")):
            # NO SHOT FILE (the WNBA's): her twos and threes made and tried off the games whose box scores carry them,
            # [twos made, twos tried, threes made, threes tried] (engine/simcourt reads her zones' makes from them)
            fg = [g for g in games if "fga" in g and "fgm" in g]
            f3 = [g for g in fg if "fg3a" in g and "fg3m" in g]
            if f3:
                m3, a3 = (sum(float(g.get(k) or 0.0) for g in f3) for k in ("fg3m", "fg3a"))
                m2 = sum(float(g["fgm"]) - float(g.get("fg3m") or 0.0) for g in f3)
                a2 = sum(float(g["fga"]) - float(g.get("fg3a") or 0.0) for g in f3)
                row["box_fg"] = [round(max(0.0, m2), 1), round(max(0.0, a2), 1), round(m3, 1), round(a3, 1)]
        # his position as his numbers read it (the board's rows carry none): the glass and the blocks, the passing
        reb_m, blk_m, ast_m = (tot["reb"]) / mins, tot["blk"] / mins, tot["ast"] / mins
        row["pos"] = "C" if reb_m >= big_reb and blk_m >= big_blk else "G" if ast_m >= g_ast or (
            reb_m < g_reb and tot["fg3a"] / mins >= g_three) else "F"
        # his shots: the zones, the spots, and when in the game they came
        day0 = games[-1].get("date") or ""
        mine = [r for r in by_shooter.get((name, team), []) if str(r.get("date") or "") >= day0]
        zt, zm = [0] * 5, [0] * 5
        at = [0] * (nmin + 1)
        spots = []
        played = {str(r.get("game_id")) for r in mine}
        for r in mine:
            z = ZONE_INDEX.get(str(r.get("zone") or ""))
            if z is None:
                continue
            zt[z] += 1
            zm[z] += 1 if r.get("made") else 0
            m = minute_of(r.get("period"), r.get("clock"), league)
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
            cv = curve_of(at, len(played), avg_min, nmin)
            if cv:
                row["curve"], row["curve_n"] = cv, sum(at[:nmin])
        out[team][name] = row
    return out


# ---- one game's inputs ---------------------------------------------------------------------------------------------

def _pace(v, league: str = "nba"):
    """The tape's pace (a pace per 48) as possessions in the league's game; the NBA's as it is."""
    x = _f(v)
    minutes = _game(league)[0]
    return x if x is None or minutes == 48 else x * minutes / 48.0


def team_inputs(code: str, game: dict, rates: dict, proj: dict, out: set, league: str = "nba") -> dict:
    """The engine's team: its players who are not out (each with his rates, his position and his minutes tonight),
    its tape (pace, ball security, the glass, the defence) and the board's projections for its players."""
    r = rates.get(code) or {}
    tape = (game.get("tape") or {}).get(code) or {}
    myproj, out = (proj or {}).get(code) or {}, SB.out_at(out, code)
    players = {}
    for name, row in r.items():
        if _norm(name) in out:
            continue
        p = dict(row)
        mk = myproj.get(name) or {}
        # not in the club's newest games and not priced tonight: hurt, away or cut, listed or not (``missed``)
        if (p.get("missed") or 0) >= SB.ABSENT_GAMES and not mk:
            continue
        if mk.get("min") is not None:
            p["min"] = float(mk["min"])
        if (p.get("min") or 0.0) < 1.0 and not mk:
            continue
        # who sits tonight (SIT_LEAGUES): his minutes times his share of the club's games, and the engine's draw; a
        # man the board prices tonight plays
        pl = p.pop("plays", None)
        if league in SIT_LEAGUES and not mk and pl is not None and float(pl) < 1.0:
            p["plays"] = round(max(0.05, float(pl)), 3)
            p["min"] = round(float(p.get("min") or 0.0) * p["plays"], 2)
        players[name] = p
    proj_out = {n: {k: v for k, v in mk.items() if k in PROJ_MARKETS or k == "min"}
                for n, mk in myproj.items() if n in players}
    # A MAN THE BOARD DOES NOT PRICE (2026-12-02; Ethan: the NBA's sims "isn't even bettable bc it's so wonky"): his own
    # points, rebounds, assists and threes a minute, which engine/simcourt turns into his line at his minutes tonight
    # and pulls him to, as it pulls a priced man to the board's. Left to the engine's own share-out a rotation came out
    # flat. Replayed on six real 2025-26 nights (969 player-games, each club as of that morning, the men who did not
    # play left out), the sims had men averaging 20 a game 3.1 points under what they scored and reserves under six
    # 0.9 over; pulled, every band within 0.6, the points missed by 4.91 (from 4.99) and the assists by 1.40 (from
    # 1.48). Shrinking his rates toward the club's (150 and 400 minutes) put the stars back under and missed by more.
    for n, p in players.items():
        if n in proj_out or float(p.get("minutes") or 0.0) < OWN_MIN:
            continue
        per = {"pts": p.get("pts"), "reb": (p.get("oreb") or 0.0) + (p.get("dreb") or 0.0), "ast": p.get("ast"),
               "fg3m": p.get("fg3m")}
        per = {k: round(float(v), 4) for k, v in per.items() if v is not None}
        if per:
            proj_out[n] = {"_per_min": per}
    rest = str(tape.get("rest") or "").lower()
    return {"players": players, "pace": _pace(tape.get("pace"), league), "efg": _f(tape.get("efg")),
            "opp_efg": _f(tape.get("opp_efg")), "tov_pct": _f(tape.get("tov_pct")),
            "opp_tov_pct": _f(tape.get("opp_tov_pct")), "oreb_pct": _f(tape.get("oreb_pct")),
            "b2b": rest in ("b2b", "0day", "back-to-back", "0 days"), "proj": proj_out}


def league_pace(board: dict, league: str = "nba") -> float | None:
    """The slate's clubs' pace, averaged: the league's level the pace is read against."""
    xs = []
    for g in (board or {}).get("games") or []:
        for v in (((g or {}).get("nba_tape") or {}).get("sides") or {}).values():
            x = _pace((v or {}).get("pace"), league)
            if x:
                xs.append(x)
    return round(sum(xs) / len(xs), 3) if len(xs) >= 4 else None


def game_inputs(game: dict, board: dict, rates: dict, proj: dict, out: set, league: str = "nba",
                dzone: dict | None = None) -> dict | None:
    """Everything engine/simcourt plays one game from, or None when either club has fewer than eight players on
    file (a college game against a school with no box scores on file). ``dzone``: each club's defence by zone
    (engine/courtfit.sim_defence, only where its held-out measurement holds), kept on the club as "dzone"."""
    teams = {}
    for code in (game["away"], game["home"]):
        t = team_inputs(code, game, rates, proj, out, league)
        if len(t["players"]) < 8:
            return None
        if (dzone or {}).get(code):
            t["dzone"] = dzone[code]
        teams[code] = t
    return {"league": league, "home": game["home"], "away": game["away"], "date": game.get("date"),
            "spread": game.get("spread"), "total": game.get("total"), "home_ml": game.get("home_ml"),
            "away_ml": game.get("away_ml"), "market": game.get("market") or {},
            "league_pace": league_pace(board, league), "teams": teams}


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


#: OUR DOUBLE-DOUBLES ARE COUNTED TOO (8 December 2026; engine/nbadoubles, the NBA's second Long Shots market). The
#: board's double-double and triple-double picks on a game ride beside its Most Likely and Edge picks, at the price
#: each was picked at, so the game's 10,000 games say how often each got there against our chance and the price's
#: (simcourt.COUNTED), as the hockey sims count our goal scorers (simrinkboard.SCORER_KIND).
DOUBLES_KIND = "longshot"
DOUBLES_MARKETS = ("double_double", "triple_double")


def game_props(board: dict, game: dict) -> list:
    """The board's picks on one game (simgameboard.game_props), then our double-double and triple-double picks on it
    (the board's `doubles` picks), once each."""
    out = SB.game_props(board, game)
    teams = {game.get("home"), game.get("away")}
    seen = {(p.get("player"), p.get("market"), str(p.get("side") or "").lower()) for p in out}
    for r in ((board or {}).get("doubles") or {}).get("picks") or []:
        if not isinstance(r, dict) or r.get("team") not in teams or not r.get("player") \
                or r.get("market") not in DOUBLES_MARKETS:
            continue
        key = (r["player"], r["market"], "over")
        if key in seen:
            continue
        seen.add(key)
        out.append({"player": r["player"], "team": r["team"], "market": r["market"], "side": "OVER", "line": 0.5,
                    "hit_prob": r.get("prob"), "odds": r.get("odds"), "kind": DOUBLES_KIND})
    return out


def game_parlays(board: dict, game: dict) -> list:
    return SB.game_parlays(board, game)
