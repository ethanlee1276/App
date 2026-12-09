"""Section 10's referee candidate (docs/DATA_CANDIDATES_2026-12.md, 9 December 2026): does a basketball crew's past
predict a game's total against the market's, on games its estimate never saw?

The candidate: "An NBA crew's foul rate moves free throws and the pace enough to price", tested on "held-out log-loss on
free-throw-heavy props and totals with the crew's measured rate", needing tonight's assignments (a new fetch). Before
any fetch is worth asking for, the question refcheck.py answered for the NFL (no, on 7,340 games: the closing number
has whatever a crew does) is asked of basketball on what the results database already keeps: each final's crew
(engine/officials, from the summaries the ingest downloads, since October 2026 and backfilled from the cache) and the
market's closing total (engine/gamemarket: the last price the build tape took before the tip).

CORRECTED 10 DECEMBER 2026, before any verdict. As first shipped the read took the total off the game row, which a
basketball row never holds (the ingest stores none; only college football's rows have the tape's closes copied in,
engine/lineledger.closes_into_games): the 00w paste read 0 games in all three leagues. It reads the tape now, and a
league short of games says how many have a crew and how many a close, so a missing crew and a missing close are told
apart.

THE TEST, as registered before any run, walk-forward by construction, a day at a time (a game never sees a result from
its own day):
  * the league's recent level: the mean miss (final points less the market's total) of the last WINDOW games;
  * each official's lean: their mean excess over that level in their earlier games, shrunk toward zero by K games;
  * a crew's lean: the SUM of its officials' (each one's excess estimates their own share of a game's points);
  * on the later half of the games: the squared miss with the crew's lean against the league's level alone, and the
    correlation of the crew's lean with the miss WITHIN each day (crew against crew on the same night, so a drift
    in the whole league, an early season of overs, is never credited to a crew), with a 95% interval held across
    the four K's (Bonferroni, z 2.50).
A crew earns a pre-game fetch only where, at some K, the error falls below the level's alone and the interval is clear
of zero; otherwise the market has it already, as in the NFL, and nothing is fetched. K runs from 50 to 400 because a
basketball total misses by about 18 points: an official worth 1 to 2.5 points needs that many games to show.

Nothing a reader sees changes. Read-only (every query is a SELECT); `python3 homecheck.py crews` prints it on the box,
on the results database. Standard library only.
"""
from __future__ import annotations

import math

REGISTERED = "2026-12-09"
SHRINKS = (50, 100, 200, 400)
LEAGUES = ("nba", "wnba", "cbb")
MIN_GAMES = 200
WINDOW = 300
#: Two-sided 95% held across the four K's (0.05 / 4 each).
Z = 2.50
#: A listed official who is not on the floor.
OFF_FLOOR = ("alternate", "replay", "standby", "observer")


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if v != v else v


def games(conn, sport: str, counts: dict | None = None) -> list:
    """Played games with a crew and a closing total, in date order: ``{day, crew: [names], miss}``. ``counts``, when
    given, is filled with how many played games have a crew and how many a close."""
    from .gamemarket import market
    have = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "game_officials" not in have or "games" not in have:
        return []
    crews: dict = {}
    for gid, name, role in conn.execute(
            "SELECT game_id, name, role FROM game_officials WHERE sport=? ORDER BY rowid", (sport,)):
        if any(w in str(role or "").lower() for w in OFF_FLOOR):
            continue
        crews.setdefault(str(gid), []).append(str(name))
    if not crews:
        return []
    cols = {r[1] for r in conn.execute("PRAGMA table_info(games)")}
    date = "date" if "date" in cols else "NULL AS date"
    close = market(conn, sport)
    out = []
    n_crew = n_close = 0
    cur = conn.execute(f"SELECT game_id, period, {date}, home, away, home_score, away_score, spread, total FROM games "
                       "WHERE sport=? AND home_score IS NOT NULL AND away_score IS NOT NULL", (sport,))
    names = [d[0] for d in cur.description]
    for t in cur.fetchall():
        r = dict(zip(names, t))
        crew = crews.get(str(r["game_id"]))
        hs, as_ = _num(r["home_score"]), _num(r["away_score"])
        tot = close(r)[1]
        n_crew += bool(crew)
        n_close += tot is not None
        if not crew or None in (hs, as_, tot):
            continue
        out.append({"day": str(r.get("date") or r.get("period") or "")[:10], "crew": crew, "miss": hs + as_ - tot})
    if counts is not None:
        counts.update(crew=n_crew, close=n_close)
    out.sort(key=lambda g: g["day"])
    return out


def walk(gs: list, k: float, window: int = WINDOW) -> list:
    """Each game's ``(day, level, lean, miss)``, from the days before it only."""
    s: dict = {}
    n: dict = {}
    recent: list = []
    out = []
    i = 0
    while i < len(gs):
        j = i
        while j < len(gs) and gs[j]["day"] == gs[i]["day"]:
            j += 1
        tail = recent[-window:]
        level = sum(tail) / len(tail) if tail else 0.0
        for g in gs[i:j]:
            out.append((g["day"], level, sum(s.get(o, 0.0) / (n.get(o, 0) + k) for o in g["crew"]), g["miss"]))
        for g in gs[i:j]:
            for o in g["crew"]:
                s[o] = s.get(o, 0.0) + g["miss"] - level
                n[o] = n.get(o, 0) + 1
            recent.append(g["miss"])
        i = j
    return out


def within_day(rows: list) -> tuple:
    """The correlation of a crew's lean with the miss, each against its own day's mean: ``(r, (lo, hi), n)``."""
    days: dict = {}
    for day, _, lean, miss in rows:
        days.setdefault(day, []).append((lean, miss))
    xs, ys, df = [], [], 0
    for pairs in days.values():
        if len(pairs) < 2:
            continue
        ml = sum(p for p, _ in pairs) / len(pairs)
        mm = sum(y for _, y in pairs) / len(pairs)
        xs += [p - ml for p, _ in pairs]
        ys += [y - mm for _, y in pairs]
        df += len(pairs) - 1
    sxx = sum(x * x for x in xs)
    syy = sum(y * y for y in ys)
    if df < 4 or not sxx or not syy:
        return None, None, df
    r = sum(x * y for x, y in zip(xs, ys)) / math.sqrt(sxx * syy)
    r = max(min(r, 0.999999), -0.999999)
    z = 0.5 * math.log((1 + r) / (1 - r))
    se = 1 / math.sqrt(df - 3)
    return r, (math.tanh(z - Z * se), math.tanh(z + Z * se)), df


def judge(gs: list, k: float) -> dict:
    """On the later half: squared miss with the crew, with the league's level alone, and with the market's own number."""
    later = walk(gs, k)[len(gs) // 2:]
    if not later:
        return {"n": 0, "k": k}
    m = len(later)
    crew = sum((y - lv - ln) ** 2 for _, lv, ln, y in later) / m
    level = sum((y - lv) ** 2 for _, lv, _, y in later) / m
    zero = sum(y ** 2 for _, _, _, y in later) / m
    r, ci, df = within_day(later)
    return {"n": m, "k": k, "crew": crew, "level": level, "zero": zero, "r": r, "ci": ci, "df": df}


def verdict(js: list) -> str:
    for j in js:
        if j.get("n") and j["crew"] < j["level"] and j.get("ci") and j["ci"][0] > 0:
            return (f"a crew's past predicts the total's miss at K {j['k']}: the pre-game assignments are worth a "
                    "fetch (terms first, docs/DATA_SOURCES.md)")
    return "no: the market's total has whatever a crew does, as in the NFL; nothing is fetched"


def report(conn, leagues=LEAGUES) -> list:
    out = [f"CREWS (section 10's referee candidate, registered {REGISTERED}): each official's past excess over the "
           f"league's recent level (the last {WINDOW} games' miss on the total), from the days before this one only, "
           "shrunk by K games, summed over the crew; judged on the later half of the games against the level alone, "
           "and crew against crew within each day. Nothing on the site changes."]
    for sport in leagues:
        counts: dict = {}
        try:
            gs = games(conn, sport, counts)
        except Exception as exc:                             # noqa: BLE001
            out.append(f"  {sport}: not read ({type(exc).__name__}: {exc})")
            continue
        if len(gs) < MIN_GAMES:
            out.append(f"  {sport}: {len(gs):,} games with a crew and a closing total, under {MIN_GAMES:,}: too few to "
                       f"read (played games with a crew {counts.get('crew', 0):,}, with a close "
                       f"{counts.get('close', 0):,})")
            continue
        js = [judge(gs, k) for k in SHRINKS]
        for j in js:
            r = "n/a" if j.get("r") is None else f"{j['r']:+.3f} ({j['ci'][0]:+.3f} to {j['ci'][1]:+.3f})"
            out.append(f"  {sport} K {j['k']}: n {j['n']:,} · squared miss with the crew {j['crew']:.1f} against the "
                       f"level's {j['level']:.1f} (the market's own {j['zero']:.1f}) · within a day {r}")
        out.append(f"  {sport} THE TEST: {verdict(js)}")
    return out
