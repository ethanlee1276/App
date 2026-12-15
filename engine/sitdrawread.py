"""THE NBA'S SIT DRAW, READ ON ITS OWN GRADED GAMES BEFORE ANYTHING CHANGES (15 December 2026).

The owner, 15 December: "keep working on sims and game reports and data sources ... and all of that". The NBA's sims
gave 13.3 minutes a side to men who then sat (the record's ``unplayed``, 60 sides read 14 December), its bench men who
played landed 3.0 minutes over what the sims gave them (``roles`` bench, the median miss) and its starters 0.7 under.
College had that leak and its sit draw fixed it (engine/simcourtboard SIT_LEAGUES, college's LEAGUE_VERSION 8): a man
the board does not price is given his minutes times his share of the club's games, and the engine draws whether he
plays. The NBA was left out on 8 December, its board pricing the rotation, its injury report naming most of who sits
and its record inside its ranges. The newer record says the leak is there, so before the NBA draws anything this read
replays the rule on the NBA's own graded games, with what each game was really played from:

  * each graded game's kept inputs (engine/simrecord.save_pregame): the minutes the board priced, every other man's
    own, and so exactly who was priced and who was left out as ruled out;
  * each unpriced man's share of his club's games as engine/simcourtboard.player_rates reads it that morning (his
    newest GAMES with the club, the club's newest PLAYS_GAMES since his first, weighted 0.85 a game back);
  * the box score's minutes, off the history database (a side with overtime is left out, as college's replay did).

Per side the engine shares its 240 minutes out as simcourt.Match._fill_minutes does: the board's minutes to the men it
prices, the rest over the others by their minutes, and under the draw by their minutes times their share; a man drawn
in plays his minutes over that share. It prints, now and under the draw: the minutes the share-out gave men who then
sat; how far the unpriced men who played landed from their minutes on a night they play (median and mean); the priced
men's miss beside them, which the draw does not touch; and, by share, how often the unpriced men really played.

THE BAR, WRITTEN BEFORE THE FIRST READ: the draw is for the NBA when the minutes to men who sat fall by a third or
more and the unpriced men's median miss moves nearer nought without its mean passing nought by more than it was
under before. Read-only (every query a SELECT, the record's files read, nothing written).
"""

from __future__ import annotations

import gzip
import json
import statistics
from pathlib import Path

from .simcourtboard import GAMES, PLAYS_GAMES

SIDE_MINUTES = {"nba": 240.0, "wnba": 200.0, "cbb": 200.0}
#: A side whose box-score minutes come to more than this played overtime: left out (the engine's 240 are regulation).
OT_SLACK = 2.0
#: The bar, fixed before the first read (above).
SAT_CUT = 1.0 / 3.0
#: The share bands the read says, for how often a man at that share really played.
BANDS = ((0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 0.95), (0.95, 1.01))


def _key(name) -> str:
    from .simrecord import name_key
    return name_key(name)


def logs(conn, league: str = "nba", since: str = "") -> tuple:
    """(club_days {team: set of days}, played {(name_key, team): set of days}, minutes {(day, team): {name_key:
    minutes}}) off the box scores' minutes rows from ``since`` on."""
    club_days: dict = {}
    played: dict = {}
    minutes: dict = {}
    for player, team, day, v in conn.execute(
            "SELECT player, team, period, value FROM player_game_logs WHERE sport=? AND market='min' AND period>=?",
            (league, str(since or ""))):
        try:
            m = float(v or 0.0)
        except (TypeError, ValueError):
            continue
        if m <= 0 or not team or not day:
            continue
        d, t, k = str(day)[:10], str(team), _key(player)
        club_days.setdefault(t, set()).add(d)
        played.setdefault((k, t), set()).add(d)
        minutes.setdefault((d, t), {})[k] = round(m, 2)
    return club_days, played, minutes


def share(name: str, team: str, day: str, club_days: dict, played: dict) -> float:
    """A man's share of his club's games the morning of ``day``, as player_rates reads it: his newest GAMES games with
    the club, and of the club's newest PLAYS_GAMES since the oldest of them the ones he played, weighted 0.85 a game
    back. 1.0 for a man with no game on file (nothing says he sits)."""
    mine = sorted((d for d in played.get((_key(name), team), ()) if d < day), reverse=True)[:GAMES]
    if not mine:
        return 1.0
    span = [d for d in sorted((d for d in club_days.get(team, ()) if d < day), reverse=True) if d >= mine[-1]]
    span = span[:PLAYS_GAMES]
    if not span:
        return 1.0
    on = set(mine)
    w = [0.85 ** i for i in range(len(span))]
    return sum(wi for wi, d in zip(w, span) if d in on) / sum(w)


def _box(minutes: dict, day: str, team: str) -> dict | None:
    """The side's box-score minutes for the game of ``day`` (a day either side, as the record's own reader looks)."""
    import datetime as dt
    try:
        d0 = dt.date.fromisoformat(day)
    except ValueError:
        return None
    for k in (0, -1, 1):
        got = minutes.get((str(d0 + dt.timedelta(days=k)), team))
        if got:
            return got
    return None


def side(team_in: dict, box: dict, shares: dict, total: float = 240.0) -> dict | None:
    """One side replayed: {"sat_now", "sat_draw", "sat_priced", "free_now": [miss...], "free_draw": [miss...],
    "priced": [miss...], "bands": [(share, played)]}, misses being the box's minutes less the share-out's on a night
    he plays. None for a side with no unpriced man or no minutes to share."""
    players = (team_in or {}).get("players") or {}
    proj = (team_in or {}).get("proj") or {}
    fixed = {n: float(proj[n]["min"]) for n in players if isinstance(proj.get(n), dict) and proj[n].get("min")}
    free = {}
    for n, p in players.items():
        if n in fixed:
            continue
        try:
            m = float((p or {}).get("min") or 0.0)
        except (TypeError, ValueError):
            m = 0.0
        if m > 0:
            free[n] = m
    room = max(0.0, total - sum(fixed.values()))
    if not free or room <= 0:
        return None
    k_now = room / sum(free.values())
    t_draw = {n: free[n] * shares.get(n, 1.0) for n in free}
    k_draw = room / sum(t_draw.values()) if sum(t_draw.values()) > 0 else 0.0
    out = {"sat_now": 0.0, "sat_draw": 0.0, "sat_priced": 0.0, "free_now": [], "free_draw": [], "priced": [],
           "bands": []}
    keys = {n: _key(n) for n in players}
    for n, m in free.items():
        got = box.get(keys[n])
        out["bands"].append((shares.get(n, 1.0), got is not None))
        if got is None:
            out["sat_now"] += m * k_now
            out["sat_draw"] += t_draw[n] * k_draw
        else:
            out["free_now"].append(got - m * k_now)
            out["free_draw"].append(got - m * k_draw)
    for n, m in fixed.items():
        got = box.get(keys[n])
        if got is None:
            out["sat_priced"] += m
        else:
            out["priced"].append(got - m)
    return out


def docs(where, league: str = "nba") -> list:
    """Every kept game record of the league with its inputs: [(day, away, home, inputs)], oldest first."""
    d = Path(where) / "sim_record" / league
    out = []
    for p in sorted(d.glob("*.json.gz")) if d.exists() else ():
        try:
            with gzip.open(p, "rt", encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError, EOFError):
            continue
        sim, inputs = (doc or {}).get("sim") or {}, (doc or {}).get("inputs")
        if not isinstance(inputs, dict) or not inputs.get("teams"):
            continue
        day = str(sim.get("date") or "")[:10]
        if day:
            out.append((day, str(sim.get("away") or ""), str(sim.get("home") or ""), inputs))
    return out


def read(conn, where, league: str = "nba") -> dict:
    """The replay's numbers over every graded game on file (see the module's words)."""
    games = docs(where, league)
    res = {"games": 0, "sides": 0, "no_box": 0, "overtime": 0, "no_free": 0, "sat_now": 0.0, "sat_draw": 0.0,
           "sat_priced": 0.0, "free_now": [], "free_draw": [], "priced": [], "bands": []}
    if not games:
        return res
    import datetime as dt
    since = str(dt.date.fromisoformat(games[0][0]) - dt.timedelta(days=150))
    club_days, played, minutes = logs(conn, league, since)
    total = SIDE_MINUTES.get(league, 240.0)
    for day, _away, _home, inputs in games:
        took = False
        for code, team_in in (inputs.get("teams") or {}).items():
            box = _box(minutes, day, code)
            if not box:
                res["no_box"] += 1
                continue
            if sum(box.values()) > total + OT_SLACK:
                res["overtime"] += 1
                continue
            players = (team_in or {}).get("players") or {}
            shares = {n: share(n, code, day, club_days, played) for n in players}
            got = side(team_in, box, shares, total)
            if got is None:
                res["no_free"] += 1
                continue
            took = True
            res["sides"] += 1
            for k in ("sat_now", "sat_draw", "sat_priced"):
                res[k] += got[k]
            for k in ("free_now", "free_draw", "priced", "bands"):
                res[k] += got[k]
        res["games"] += 1 if took else 0
    return res


def _mid(xs):
    return statistics.median(xs) if xs else None


def _avg(xs):
    return sum(xs) / len(xs) if xs else None


def verdict(res: dict) -> str:
    """The bar, as written before the first read."""
    if not res.get("sides"):
        return "no graded game to read"
    s = max(1, res["sides"])
    now, draw = res["sat_now"] / s, res["sat_draw"] / s
    m0, m1 = _mid(res["free_now"]), _mid(res["free_draw"])
    a0, a1 = _avg(res["free_now"]), _avg(res["free_draw"])
    if None in (m0, m1, a0, a1):
        return "too little to read"
    cut = now > 0 and (now - draw) / now >= SAT_CUT
    nearer = abs(m1) < abs(m0)
    overshoot = (a1 < 0 <= a0 and abs(a1) > abs(a0)) or (a0 < 0 and a1 < a0)
    if cut and nearer and not overshoot:
        return "FOR the draw: the NBA joins SIT_LEAGUES under the basketball engine's next LEAGUE_VERSION"
    why = [w for w, bad in (("the minutes to men who sat do not fall by a third", not cut),
                             ("the unpriced men's median miss moves no nearer nought", not nearer),
                             ("their mean passes nought further than before", overshoot)) if bad]
    return "AGAINST the draw: " + "; ".join(why)


def report(conn, where, league: str = "nba") -> list:
    """The read as lines to print. Never raises."""
    try:
        res = read(conn, where, league)
    except Exception as exc:                                  # noqa: BLE001
        return [f"  the replay could not be read ({type(exc).__name__}: {exc})"]
    s = res["sides"]
    out = [f"  {res['games']} graded games read, {s} sides (left out: {res['no_box']} with no box score yet, "
           f"{res['overtime']} with overtime, {res['no_free']} with no unpriced man)"]
    if not s:
        return out + ["  " + verdict(res)]

    def mm(xs):
        m, a = _mid(xs), _avg(xs)
        return "n 0" if m is None else f"n {len(xs)}, median {m:+.2f}, mean {a:+.2f}"
    out += [f"  minutes a side the share-out gave men who then sat: now {res['sat_now'] / s:.1f}, under the draw "
            f"{res['sat_draw'] / s:.1f} (men the board priced who sat: {res['sat_priced'] / s:.1f} a side, untouched)",
            f"  unpriced men who played, the box's minutes less the share-out's on a night he plays: now "
            f"{mm(res['free_now'])}; under the draw {mm(res['free_draw'])}",
            f"  priced men who played, the box's minutes less the board's (the draw leaves them): {mm(res['priced'])}",
            "  by share of the club's games, how often an unpriced man really played:"]
    for lo, hi in BANDS:
        inb = [p for sh, p in res["bands"] if lo <= sh < hi]
        if inb:
            out.append(f"    {lo:.0%}-{min(hi, 1.0):.0%}: {sum(inb)} of {len(inb)} ({sum(inb) / len(inb):.0%})")
    out.append("  " + verdict(res))
    return out
