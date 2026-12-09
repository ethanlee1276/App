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

THE SECOND HALF (registered 10 December 2026, before any pick was read against a window). The first half's read of 9
December (RUN_NEXT 00w) showed a window in the NBA alone: the teammates' lines moved a median 18 to 115 minutes after
we saw an OUT or DOUBTFUL filing, the market first on about a third; the NFL's yardage lines had moved hours before we
saw the news. So, in WINDOW_LEAGUES: each teammate line that moved after we saw the filing opens a window at our first
sight and closes it at the first moved quote. A settled pick on that teammate's market, posted (its journal stamp, the
first posting of the same player, market, side and day) inside the window was taken at the price before the move; one
posted after the first move, within WINDOW_HOURS of the filing, at the price after it. THE TEST: picks from
PICKS_REGISTERED on, read once PICKS_N inside the window are decided. It passes when the inside picks' hit rate less
the price's break-even (+BE) beats the after picks' with the difference's 95% interval clear of zero. Then a teammate's
pick would be posted as soon as the filing is seen, in shadow first; the owner's call. History before PICKS_REGISTERED
is printed beside it as description, with the inside picks split by whether their side went with the line's move (an
over on a line that rose, an under on one that fell).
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
#: The second half's day, and its leagues: where the first half's read showed a window (00w, 9 December 2026).
PICKS_REGISTERED = "2026-12-10"
WINDOW_LEAGUES = ("nba",)
#: Decided forward picks inside a window before the second half's test reads.
PICKS_N = 150
INSIDE, AFTER = "inside", "after"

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


def walk(conn, sport: str | None = None, since: str | None = None) -> list:
    """Each filing with its teammates' classified lines: ``[(filing, found his log, [(teammate, market, result)])]``,
    one pass for both halves."""
    out: list = []
    mates_cache: dict = {}
    for f in filings(conn, sport, since):
        sp = f["sport"]
        day = _day(f["seen"])
        team = conn.execute(TEAM_SQL, (sp, f["player"], day)).fetchone()
        if team is None:
            out.append((f, False, []))
            continue
        key = (sp, team["team"], team["season"])
        if key not in mates_cache:
            mates_cache[key] = list(dict.fromkeys(m["player"] for m in conn.execute(MATES_SQL, key)))
        seen = _parse(f["seen"])
        lo = (seen - _dt.timedelta(hours=WINDOW_HOURS, days=1)).strftime("%Y-%m-%d")
        hi = (seen + _dt.timedelta(hours=WINDOW_HOURS, days=1)).strftime("%Y-%m-%d")
        lines = []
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
                    lines.append((mate, market, got))
        out.append((f, True, lines))
    return out


def measure(conn, sport: str | None = None, since: str | None = None, walked: list | None = None) -> dict:
    """``{sport: {"filings", "with_team", "with_quotes", "markets": {market: [classify results]}}}``."""
    out: dict = {}
    for f, found, lines in (walk(conn, sport, since) if walked is None else walked):
        s = out.setdefault(f["sport"], {"filings": 0, "with_team": 0, "with_quotes": 0, "markets": {}})
        s["filings"] += 1
        if not found:
            continue
        s["with_team"] += 1
        for _mate, market, got in lines:
            s["markets"].setdefault(market, []).append(got)
        s["with_quotes"] += bool(lines)
    return out


def windows(walked: list, leagues=WINDOW_LEAGUES) -> list:
    """Each teammate line in ``leagues`` that moved after we saw the filing: ``{sport, player (the books' spelling),
    market, opened (our first sight), closed (the first moved quote), move}``. A line the market moved first, or
    never moved, opens none."""
    out = []
    for f, _found, lines in walked:
        if f["sport"] not in leagues:
            continue
        opened = _parse(f["seen"])
        for mate, market, got in lines:
            lead = got.get("lead_minutes")
            if not got.get("moved") or lead is None or lead < 0 or opened is None:
                continue
            out.append({"sport": f["sport"], "player": _norm(mate), "market": market, "opened": opened,
                        "closed": opened + _dt.timedelta(minutes=float(lead)), "move": float(got.get("move") or 0.0)})
    return out


def picks(journal, leagues=WINDOW_LEAGUES) -> list:
    """The settled prop picks in ``leagues``, each player, market, side and day once at its first posting, with the
    scoreboard's columns, ``posted`` (its stamp) and ``day``."""
    from .ledger import day_expr
    cols = {r[1] for r in journal.execute("PRAGMA table_info(bets)")}
    want = ["sport", "category", "status", "odds", "hit_prob", "pnl_units", "stake_units", "side", "line",
            "closing_line", "fair_consensus", "closing_fair", "market", "player", "ts"]
    sel = ", ".join(c if c in cols else f"NULL AS {c}" for c in want)
    marks = ",".join("?" * len(leagues))
    cur = journal.execute(f"SELECT {sel}, {day_expr()} AS day FROM bets WHERE status IN ('won','lost','push') "
                          f"AND sport IN ({marks}) AND player IS NOT NULL AND market IS NOT NULL", tuple(leagues))
    names = [d[0] for d in cur.description]
    first: dict = {}
    for row in cur.fetchall():
        r = dict(zip(names, tuple(row)))
        r["posted"] = _parse(r.get("ts"))
        if r["posted"] is None:
            continue
        key = (r["sport"], _norm(r["player"]), r["market"], str(r.get("side") or "").lower(), str(r.get("day") or ""))
        if key not in first or r["posted"] < first[key]["posted"]:
            first[key] = r
    return list(first.values())


def place(ps: list, ws: list) -> list:
    """Each pick a window reaches, marked ``where`` (INSIDE: posted from our sight to the first move; AFTER: posted at
    or after the move, within WINDOW_HOURS of the filing) and ``with_move`` (its side went the line's way). A pick
    inside any window is inside; one posted before every window's filing is left out."""
    by: dict = {}
    for w in ws:
        by.setdefault((w["sport"], w["player"], w["market"]), []).append(w)
    out = []
    for p in ps:
        mine = by.get((p["sport"], _norm(p["player"]), p["market"]))
        if not mine:
            continue
        t = p["posted"]
        reach = [w for w in mine if w["opened"] <= t <= w["opened"] + _dt.timedelta(hours=WINDOW_HOURS)]
        inside = [w for w in reach if t < w["closed"]]
        if inside:
            w, where = inside[0], INSIDE
        elif reach:
            w, where = reach[0], AFTER
        else:
            continue
        side = str(p.get("side") or "").lower()
        out.append(dict(p, where=where, with_move=(side == "over") == (w["move"] > 0)))
    return out


def _pts(x, ci=None) -> str:
    if x is None:
        return "—"
    return f"{100.0 * x:+.1f}" + (f" ±{100.0 * ci:.1f}" if ci is not None else "")


def _difference(a: dict, b: dict) -> tuple:
    """``(a's +BE less b's, its 95% interval)``, or ``(None, None)``."""
    import math
    if a.get("wap_be") is None or b.get("wap_be") is None:
        return None, None
    return a["wap_be"] - b["wap_be"], math.hypot(a.get("wap_be_ci") or 0.0, b.get("wap_be_ci") or 0.0)


def window_verdict(placed: list) -> tuple:
    """``(state, words)`` for the forward picks: ``"waiting"``, ``"pass"`` or ``"fail"``."""
    from .scoreboard import summarize
    fwd = [p for p in placed if str(p.get("day") or "") >= PICKS_REGISTERED]
    inside = [p for p in fwd if p["where"] == INSIDE]
    n = sum(1 for p in inside if p.get("status") in ("won", "lost"))
    if n < PICKS_N:
        return "waiting", f"waiting: {n:,} of {PICKS_N:,} decided picks inside a window from {PICKS_REGISTERED}"
    d, ci = _difference(summarize(inside), summarize([p for p in fwd if p["where"] == AFTER]))
    if d is None or not d - ci > 0:
        return "fail", f"fail on {n:,}: inside less after, +BE {_pts(d, ci)}, not clear above zero; nothing changes"
    return "pass", (f"pass on {n:,}: inside less after, +BE {_pts(d, ci)}; a teammate's pick posted on sight of the "
                    "filing, in shadow first, the owner's call")


def _window_block(head: str, placed: list) -> list:
    from .scoreboard import bets_line, summarize
    inside = [p for p in placed if p["where"] == INSIDE]
    after = [p for p in placed if p["where"] == AFTER]
    s_in, s_after = summarize(inside), summarize(after)
    out = [head, "  " + bets_line("inside the window (posted before the line moved)", s_in),
           "    " + bets_line("with the move", summarize([p for p in inside if p["with_move"]])),
           "    " + bets_line("against it", summarize([p for p in inside if not p["with_move"]])),
           "  " + bets_line("after the move", s_after)]
    d, ci = _difference(s_in, s_after)
    if d is not None:
        out.append(f"  inside less after, +BE: {_pts(d, ci)}")
    return out


def window_report(walked: list, journal) -> list:
    """The second half: picks inside each window against those after it, the test's state, history beside it."""
    ws = windows(walked)
    placed = place(picks(journal), ws)
    _state, words = window_verdict(placed)
    out = [f"NEWS WINDOW (H16's second half, registered {PICKS_REGISTERED}): a teammate's pick posted after we saw an "
           "OUT or DOUBTFUL filing and before his line first moved, against one posted after the move, in "
           f"{', '.join(x.upper() for x in WINDOW_LEAGUES)}. +BE: hit rate less the price's break-even; WAP: less the "
           "market's fair. ±: 95%.",
           f"  THE TEST (forward picks, inside against after): {words}",
           f"  {len(ws):,} windows (a line that moved after we saw the news); {len(placed):,} settled picks inside "
           "or after one"]
    fwd = [p for p in placed if str(p.get("day") or "") >= PICKS_REGISTERED]
    hist = [p for p in placed if str(p.get("day") or "") < PICKS_REGISTERED]
    if fwd:
        out += _window_block(f"== forward, from {PICKS_REGISTERED}", fwd)
    if hist:
        out += _window_block(f"== history, before {PICKS_REGISTERED} (description, not the test)", hist)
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


def report(conn, sport: str | None = None, since: str | None = None, journal=None) -> list:
    """The first half on the results database; with ``journal`` (the bet journal), the second half after it."""
    walked = walk(conn, sport, since)
    got = measure(conn, walked=walked)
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
    if journal is not None:
        out += window_report(walked, journal)
    return out
