"""How far a basketball game's final lands from its closing lines: the spread the Sim Games' scores answer to.

The sim audit's 2f (docs/SIM_DATA_AUDIT.md, 3 December 2026): the NBA sims' margins spread 12.6 points with thin
tails (kurtosis 2.87, 0.27% past three sds) and the two sides run together +0.39-0.41 against the league's +0.25.
RUBBER, the pull of a lead on the leader's shooting, is what holds the margin there, and how much of it to keep
turns on one number the box alone can give: how far a final lands from its own closing spread, which the market's
close already knows everything the sims read and more. At 12.5 the sims' spread stands and their tails want
another mechanism; at 13.5 or more the lighter rubber matches every number the audit lists. The same for the total
(the whistle and the pace of 2g wait on it), and for college basketball and the WNBA, which shared RUBBER. Read on
7 December (the NBA's 229 games, college's 360): college's pace and lighter pull and the NBA's 14-point cap were set
by it (engine/simcourt PACE_SD, CBB_RUBBER, RUBBER_CAPS); the NBA's total waits on more games.

Each game's close is its last price taken before the tip (engine/hoopscal.pregame_closes' rule: the sharp book's
where it quoted, the shopped field's otherwise), the total's the same from the tape's total rows. Measured at most
once a day a league (`current`), kept in the models' folder, and said on the heartbeat beside the league's sim pass
(simgame_build: ``closes``). Counts only, never a pick.

Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import json
import math
import os

LEAGUES = ("nba", "cbb", "wnba")
STORE = "simclose.json"
#: A final this far or more from its close, in points (the margin's), is counted apart: the audit's "31 or more"
#: games are the margins', these the misses'.
FAR = 20.0

_TOTAL_SQL = ("SELECT event_id, home, away, line, MAX(taken_at) FROM odds_history{hint} "
              "WHERE sport=? AND market='total' AND book=? AND player=? AND line IS NOT NULL "
              "AND commence_time IS NOT NULL AND taken_at < commence_time GROUP BY event_id")


def _path() -> str:
    from . import modelstate
    return modelstate.path(STORE)


def load() -> dict:
    try:
        with open(_path()) as fh:
            got = json.load(fh)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(doc: dict) -> None:
    p = _path()
    try:
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        tmp = f"{p}.{os.getpid()}.tmp"
        with open(tmp, "w") as fh:
            json.dump(doc, fh, indent=1)
        os.replace(tmp, p)
    except OSError:
        pass


def total_closes(conn, sport: str) -> dict:
    """``{(date, home, away): the closing total}``, the sharp book's where it quoted, else the shopped field's."""
    import sqlite3
    from .lineledger import BEST_BOOK, SHARP_BOOK, TOTAL_KEY
    out: dict = {}
    for book in (BEST_BOOK, SHARP_BOOK):                  # the sharp book second: its numbers stand where it has them
        try:
            rows = conn.execute(_TOTAL_SQL.format(hint=" INDEXED BY idx_odds_hist_lookup"),
                                (sport, book, TOTAL_KEY)).fetchall()
        except sqlite3.OperationalError as exc:
            if "no such index" not in str(exc):
                raise
            rows = conn.execute(_TOTAL_SQL.format(hint=""), (sport, book, TOTAL_KEY)).fetchall()
        for event_id, home, away, line, _taken in rows:
            out[(str(event_id or "")[:10], home, away)] = float(line)
    return out


def spread_of(errors: list) -> dict | None:
    """``{"n", "mean", "sd", "kurt", "past3", "far"}`` of a list of misses (final less close), or None under 30:
    the kurtosis is the fourth moment over the squared second (a normal curve's 3), ``past3`` the share more than
    three sds from the mean (a normal curve's 0.27%), ``far`` the share FAR points or more off."""
    n = len(errors)
    if n < 30:
        return None
    mean = sum(errors) / n
    m2 = sum((e - mean) ** 2 for e in errors) / n
    if m2 <= 0:
        return None
    m4 = sum((e - mean) ** 4 for e in errors) / n
    sd = math.sqrt(m2 * n / (n - 1))
    return {"n": n, "mean": round(mean, 2), "sd": round(sd, 2), "kurt": round(m4 / (m2 * m2), 2),
            "past3": round(sum(1 for e in errors if abs(e - mean) > 3 * sd) / n, 4),
            "far": round(sum(1 for e in errors if abs(e) >= FAR) / n, 4)}


def measure(conn, sport: str) -> dict:
    """``{"margin": spread_of(final margin less the close's), "total": spread_of(final total less the close's),
    "seasons": [...], "newest": {"season", "margin", "total"}}`` for one league, off every played game the tape has
    a close for."""
    from .hoopscal import _season_of, _table_games, pregame_closes
    spreads = pregame_closes(conn, sport)
    totals = total_closes(conn, sport)
    keys = set(spreads) | set(totals)
    seasons = sorted({_season_of(sport, d) for d, _h, _a in keys})
    by_season: dict = {}
    for season in seasons:
        margin, total = [], []
        for g in _table_games(conn, sport, season):
            hs, as_ = g.get("home_score"), g.get("away_score")
            if hs is None or as_ is None:
                continue
            key = (str(g.get("date") or "")[:10], g.get("home"), g.get("away"))
            s = (spreads.get(key) or {}).get("spread")
            if s is not None:
                # the spread is the home side's number: the home margin the market implies is its negation
                margin.append((float(hs) - float(as_)) + float(s))
            t = totals.get(key)
            if t is not None:
                total.append((float(hs) + float(as_)) - float(t))
        by_season[season] = (margin, total)
    all_m = [e for m, _t in by_season.values() for e in m]
    all_t = [e for _m, t in by_season.values() for e in t]
    out = {"margin": spread_of(all_m), "total": spread_of(all_t), "seasons": seasons}
    if seasons:
        m, t = by_season[seasons[-1]]
        out["newest"] = {"season": seasons[-1], "margin": spread_of(m), "total": spread_of(t)}
    return out


def current(conn, sport: str, today: _dt.date | None = None) -> dict:
    """The league's measurement, made at most once a day (kept with its day); {} for a league not measured here.
    Never raises: a misread is {} and the pass goes on."""
    if sport not in LEAGUES:
        return {}
    day = (today or _dt.date.today()).isoformat()
    kept = load()
    mine = kept.get(sport) or {}
    if mine.get("day") == day:
        return mine
    try:
        got = measure(conn, sport)
    except Exception:                                       # noqa: BLE001
        return mine
    kept[sport] = dict(got, day=day)
    _save(kept)
    return kept[sport]


def public(doc: dict) -> dict | None:
    """The heartbeat's copy (counts and spreads only): ``{"margin": {...}, "total": {...}, "newest": {...}}``."""
    if not doc or not (doc.get("margin") or doc.get("total")):
        return None
    return {k: doc.get(k) for k in ("margin", "total", "newest", "day") if doc.get(k) is not None}
