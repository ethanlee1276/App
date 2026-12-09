"""H16's first half (docs/AUDIT_2026-12_PLAN.md, registered 9 December 2026; method 6 of docs/METHODS_2026-12.md): the
news-to-market lag clock, for the teammates.

engine/injurylag times a player's OWN line against his filing. When a starter is ruled out the money is in his
teammates' lines (their minutes, shots, carries and targets go up), and nothing timed those. This does, per league and
market: for each OUT or DOUBTFUL filing we saw (`injury_events.first_seen`, our own stamp), the filed player's team
and season from his own latest game log, his teammates from that team's logs that season, and each teammate's quotes
for each market in `odds_history` around the filing (one book a market, the one quoted most there), classified as
engine/injurylag classifies a player's own line: moved by half a point or more or not, and the minutes from our first
sight of the news to the first quote that moved (negative when the market had moved before we saw it).

THE READ, as registered (H16): the median minutes from the news to the teammates' first move, per league and market,
and how often the market moved first. Its second half, WAP on teammates' picks posted inside that window against
those after it, is built once this says there is a window. Nothing a reader sees changes. Read-only (every query is a
SELECT, on the indexes the history database already keeps); `python3 homecheck.py newslag` prints it on the box.
Standard library only.
"""
from __future__ import annotations

import datetime as _dt

from .injurylag import WINDOW_HOURS, _norm, _parse, classify

#: The day H16 was written down.
REGISTERED = "2026-12-09"
#: The designations that reprice a teammate: a man who will not play, or almost surely will not.
STATUSES = ("out", "doubtful")
#: Classified teammate markets a league and market needs before its median is printed.
MIN_N = 20

#: The filed player's own latest log: his team and season at the time of the news.
TEAM_SQL = ("SELECT team, season FROM player_game_logs WHERE sport=? AND player=? AND period<=? "
            "ORDER BY season DESC, period DESC LIMIT 1")
#: His team's men that season, on the team index (sport, team, season, period). No DISTINCT: asked for one, the
#: planner walks the league in player order instead; the names are made unique in Python.
MATES_SQL = "SELECT player FROM player_game_logs WHERE sport=? AND team=? AND season=?"
#: One teammate's quotes around the news (the index on sport, player, taken_at); date-only bounds, one day wider than
#: the window each way, for the reason engine/injurylag gives: a `T` and a space do not compare as times.
QUOTE_SQL = ("SELECT taken_at, market, book, line FROM odds_history "
             "WHERE sport=? AND player=? AND taken_at BETWEEN ? AND ? AND line IS NOT NULL")


def _day(ts) -> str:
    d = _parse(ts)
    return d.strftime("%Y-%m-%d") if d else ""


def filings(conn, sport: str | None = None, since: str | None = None) -> list:
    """The OUT and DOUBTFUL filings with a stamp of ours: ``{sport, player, status, seen}``."""
    q = "SELECT sport, player, status, first_seen, posted_at FROM injury_events WHERE 1=1"
    args: list = []
    if sport:
        q += " AND sport=?"; args.append(sport)
    if since:
        q += " AND COALESCE(first_seen, posted_at) >= ?"; args.append(since)
    out = []
    for r in conn.execute(q, args).fetchall():
        st = str(r["status"] or "").strip().lower()
        seen = r["first_seen"] or r["posted_at"]
        if not any(s in st for s in STATUSES) or _parse(seen) is None:
            continue
        out.append({"sport": r["sport"], "player": r["player"], "status": st, "seen": seen})
    return out


def best_book(rows: list) -> list:
    """One book's quotes for one market, the book quoted most around the news: ``[(taken_at, line)]``."""
    by: dict = {}
    for taken, book, line in rows:
        by.setdefault(book or "", []).append((taken, line))
    if not by:
        return []
    return by[max(sorted(by), key=lambda b: len(by[b]))]


def measure(conn, sport: str | None = None, since: str | None = None) -> dict:
    """``{sport: {"filings", "with_team", "with_quotes", "markets": {market: [classify results]}}}``."""
    out: dict = {}
    mates_cache: dict = {}
    for f in filings(conn, sport, since):
        sp = f["sport"]
        s = out.setdefault(sp, {"filings": 0, "with_team": 0, "with_quotes": 0, "markets": {}})
        s["filings"] += 1
        day = _day(f["seen"])
        team = conn.execute(TEAM_SQL, (sp, f["player"], day)).fetchone()
        if team is None:
            continue
        s["with_team"] += 1
        key = (sp, team["team"], team["season"])
        if key not in mates_cache:
            mates_cache[key] = list(dict.fromkeys(m["player"] for m in conn.execute(MATES_SQL, key)))
        seen = _parse(f["seen"])
        lo = (seen - _dt.timedelta(hours=WINDOW_HOURS, days=1)).strftime("%Y-%m-%d")
        hi = (seen + _dt.timedelta(hours=WINDOW_HOURS, days=1)).strftime("%Y-%m-%d")
        quoted = False
        for mate in mates_cache[key]:
            if mate == f["player"]:
                continue
            rows = conn.execute(QUOTE_SQL, (sp, _norm(mate), lo, hi)).fetchall()
            by_market: dict = {}
            for q in rows:
                by_market.setdefault(q["market"], []).append((q["taken_at"], q["book"], q["line"]))
            for market, qs in by_market.items():
                got = classify(f["seen"], best_book(qs))
                if got is not None:
                    quoted = True
                    s["markets"].setdefault(market, []).append(got)
        s["with_quotes"] += quoted
    return out


def _median(xs: list) -> float | None:
    xs = sorted(xs)
    if not xs:
        return None
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2.0


def summarize(results: list) -> dict:
    """A league and market's classified teammate lines: how many, how many moved, the median minutes to the first
    move (on the moves), and how many moved before we saw the news."""
    moves = [r for r in results if r.get("moved")]
    leads = [r["lead_minutes"] for r in moves if r.get("lead_minutes") is not None]
    return {"n": len(results), "moved": len(moves), "median_lead": _median(leads),
            "market_first": sum(1 for x in leads if x < 0), "after": [x for x in leads if x >= 0]}


def report(conn, sport: str | None = None, since: str | None = None) -> list:
    got = measure(conn, sport, since)
    out = [f"NEWS LAG (H16's first half, registered {REGISTERED}): after an OUT or DOUBTFUL filing we saw, how long "
           "until each teammate's line moved half a point (one book a market), per league and market. Minutes from "
           "our first sight of the news to the first moved quote; negative: the market moved first. Nothing on the "
           "site changes."]
    if not got:
        return out + ["  no OUT or DOUBTFUL filing with a stamp of ours"]
    for sp in sorted(got):
        s = got[sp]
        out.append(f"== {sp}: {s['filings']:,} filings · {s['with_team']:,} with the man's own log · "
                   f"{s['with_quotes']:,} with a teammate quoted either side")
        rows = []
        for market, results in s["markets"].items():
            m = summarize(results)
            if m["n"] < MIN_N:
                continue
            words = f"  {market}: {m['n']:,} teammate lines · moved {m['moved']:,} ({m['moved'] / m['n']:.0%})"
            if m["median_lead"] is not None:
                words += f" · median {m['median_lead']:+.0f} min · the market first on {m['market_first']:,}"
            if m["after"]:
                words += f" · after we saw it, half inside {_median(m['after']):.0f} min"
            rows.append((m["n"], words))
        out += [w for _n, w in sorted(rows, key=lambda x: -x[0])]
        if not rows:
            out.append(f"  no market with {MIN_N} classified teammate lines yet")
    return out
