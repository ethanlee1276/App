"""Section 10's altitude candidate (docs/DATA_CANDIDATES_2026-12.md, 9 December 2026): do visitors at Denver and Utah
score less than the market's spread and total say, beyond rest?

The candidate as written: "Denver's and Utah's altitude lowers visitors' second-half efficiency in the NBA beyond
rest", tested by "held-out second-half total error at the two arenas, 2021 to 2026", needing nothing new. The results
database keeps each game's final but no quarter scores (engine/sources/espnhoops reads the periods for the NBA Cup's
tiebreaker and keeps only regulation's sum), so this is the full-game half of the test:

    a visitor's miss = its points − the market's implied points (the total less the home side's implied margin,
    halved; the spread is the home side's number, as engine/simclose reads it),

at Denver and Utah against every other arena, each split by whether the visitor played the night before (a
back-to-back, read off the league's own schedule in the table), so "beyond rest" is read, not assumed. THE TEST, as
registered: the effect measured on the league's earlier seasons must hold, in sign and outside its 95% interval, on
the later ones (each half by season, the later half judged). If the market already prices the altitude, the misses
sit at zero and nothing is built. The second half (the halves' own scores) needs the quarter scores kept, a change to
the ingest, built only if this half shows an effect.

CORRECTED 10 DECEMBER 2026, before any verdict. The read took the spread and total off the game row, and a basketball
row keeps neither (spread 0.0, a placeholder; total NULL): the 00w paste read "no nba game with a spread and a total".
The market is now engine/gamemarket's, the build tape's last price before the tip, which covers the seasons the
builds ran and none before, so "2021 to 2026" is not on file: the earlier half is whatever seasons the tape holds,
and with one season the read says the held-out half waits for another.

Nothing a reader sees changes. Read-only (every query is a SELECT); `python3 homecheck.py altitude` prints it on the
box, on the results database. Standard library only.
"""
from __future__ import annotations

import datetime as dt
import math

REGISTERED = "2026-12-09"
#: The altitude arenas, by the codes the table may hold for them (ESPN's "UTAH", the odds feed's "UTA").
ALTITUDE = {"DEN": "Denver", "UTA": "Utah", "UTAH": "Utah"}
#: Seasons read, counting back from the newest the league has.
SEASONS_BACK = 6
MIN_N = 40
Z95 = 1.96


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if v != v else v


def _day(r: dict):
    for k in ("date", "period"):
        s = str(r.get(k) or "")[:10]
        try:
            return dt.date.fromisoformat(s)
        except ValueError:
            continue
    return None


def games(conn, sport: str = "nba") -> list:
    """The league's played games with a spread and a total, in date order: ``{season, day, home, away, miss_away,
    miss_total, b2b_away}`` (the visitor's points less the market's implied, the total less the market's, whether
    the visitor played the day before). The spread and total are engine/gamemarket's, never the row's."""
    from .gamemarket import market
    row = conn.execute("SELECT MAX(season) FROM games WHERE sport=?", (sport,)).fetchone()
    if not row or row[0] is None:
        return []
    cols = {r[1] for r in conn.execute("PRAGMA table_info(games)")}
    date = "date" if "date" in cols else "NULL AS date"
    cur = conn.execute(f"SELECT season, period, {date}, home, away, home_score, away_score, spread, total FROM games "
                       "WHERE sport=? AND season>=? AND home_score IS NOT NULL AND away_score IS NOT NULL",
                       (sport, int(row[0]) - SEASONS_BACK + 1))
    names = [d[0] for d in cur.description]
    rows = [dict(zip(names, t)) for t in cur.fetchall()]
    played: dict = {}
    for r in rows:
        d = _day(r)
        r["day"] = d
        if d:
            for team in (r.get("home"), r.get("away")):
                played.setdefault(str(team or "").upper(), set()).add(d)
    close = market(conn, sport)
    out = []
    for r in rows:
        hs, as_ = _num(r.get("home_score")), _num(r.get("away_score"))
        sp, tot = close(r)
        if None in (hs, as_, sp, tot) or not tot or r["day"] is None:
            continue
        margin = -sp                                         # the home side's implied margin
        away = str(r.get("away") or "").upper()
        out.append({"season": int(r["season"]), "day": r["day"], "home": str(r.get("home") or "").upper(),
                    "away": away, "miss_away": as_ - (tot - margin) / 2.0, "miss_total": (hs + as_) - tot,
                    "b2b_away": (r["day"] - dt.timedelta(days=1)) in played.get(away, set())})
    out.sort(key=lambda g: (g["day"], g["home"]))
    return out


def _mean_ci(xs: list) -> tuple:
    n = len(xs)
    if not n:
        return None, None, 0
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    return m, (Z95 * sd / math.sqrt(n) if n > 1 else None), n


def split(gs: list) -> dict:
    """``{cell: (mean visitor miss, ±95%, n)}`` for the altitude arenas and the rest, all and by the visitor's rest,
    and each arena's total miss."""
    alt = [g for g in gs if g["home"] in ALTITUDE]
    rest = [g for g in gs if g["home"] not in ALTITUDE]
    out = {"altitude": _mean_ci([g["miss_away"] for g in alt]), "elsewhere": _mean_ci([g["miss_away"] for g in rest]),
           "altitude rested": _mean_ci([g["miss_away"] for g in alt if not g["b2b_away"]]),
           "elsewhere rested": _mean_ci([g["miss_away"] for g in rest if not g["b2b_away"]]),
           "altitude b2b": _mean_ci([g["miss_away"] for g in alt if g["b2b_away"]]),
           "elsewhere b2b": _mean_ci([g["miss_away"] for g in rest if g["b2b_away"]]),
           "altitude total": _mean_ci([g["miss_total"] for g in alt])}
    for code, name in ALTITUDE.items():
        part = [g["miss_away"] for g in alt if g["home"] == code]
        if part:
            out[name] = _mean_ci(part)
    return out


def effect(gs: list) -> tuple:
    """The rested visitor's miss at altitude less elsewhere: (difference, ±95%, n at altitude)."""
    a = [g["miss_away"] for g in gs if g["home"] in ALTITUDE and not g["b2b_away"]]
    b = [g["miss_away"] for g in gs if g["home"] not in ALTITUDE and not g["b2b_away"]]
    ma, ca, na = _mean_ci(a)
    mb, cb, _ = _mean_ci(b)
    if ma is None or mb is None or ca is None or cb is None:
        return None, None, na
    return ma - mb, math.sqrt(ca ** 2 + cb ** 2), na


def verdict(early: tuple, later: tuple) -> str:
    e, ec, en = early
    l, lc, ln = later
    if e is None or l is None or en < MIN_N or ln < MIN_N:
        return "too few games to read"
    clear = lambda d, c: d is not None and c is not None and abs(d) > c       # noqa: E731
    if clear(e, ec) and clear(l, lc) and (e > 0) == (l > 0):
        return ("holds: visitors at altitude miss the market's number the same way in the later seasons; "
                "the halves' read (quarter scores kept) is next, the owner's call")
    if not clear(e, ec):
        return "no effect in the earlier seasons: the market prices the altitude; nothing to build"
    return "does not hold in the later seasons: nothing to build"


def _cell(x: tuple) -> str:
    m, c, n = x
    if m is None:
        return "—"
    return f"{m:+.2f}" + (f" ±{c:.2f}" if c is not None else "") + f" (n {n:,})"


def report(conn, sport: str = "nba") -> list:
    gs = games(conn, sport)
    out = [f"ALTITUDE (section 10's candidate, registered {REGISTERED}): the visitor's points less the market's implied "
           "(from the spread and the total) at Denver and Utah against every other arena, by the visitor's rest, the "
           f"league's last {SEASONS_BACK} seasons. Points; negative: the visitor scored less than the market said. "
           "±: 95%. The table keeps no quarter scores, so this is the full-game half. Nothing on the site changes."]
    if not gs:
        from .gamemarket import source
        out.append(f"  no {sport} game with a closing spread and total (the market is {source(sport)})")
        return out
    for k, v in split(gs).items():
        out.append(f"  {k}: {_cell(v)}")
    seasons = sorted({g["season"] for g in gs})
    cut = seasons[len(seasons) // 2] if len(seasons) > 1 else None
    if cut is None:
        out.append("  one season only: the held-out half waits for another")
        return out
    early = effect([g for g in gs if g["season"] < cut])
    later = effect([g for g in gs if g["season"] >= cut])
    out.append(f"  rested visitors, altitude less elsewhere: seasons before {cut} {_cell(early)}; from {cut} "
               f"{_cell(later)}")
    out.append(f"  THE TEST: {verdict(early, later)}")
    return out
