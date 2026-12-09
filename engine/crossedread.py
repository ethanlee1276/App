"""H23 (docs/AUDIT_2026-12_PLAN.md, registered 9 December 2026): picks posted against their own projection.

The heartbeat began counting each board's contradictions after every build on 9 December (engine/contradictions,
launch._board_counts), and its first night read college basketball's board at 12 picks whose own projection sits on
the other side of their line, the PROJECTION finding: an over whose projection is under its line, an under whose
projection is over it. A reader sees the site's own number argue with its pick. Whether those picks also do worse is
a question for the journal, which keeps every pick's projection, side and line: this is the read.

A pick is CROSSED as engine/contradictions reads it: an over with a projection under its line, or an under with one
over its line, except an under at a small count's line (SKEW_LINE or less) whose projection is within SKEW_GAP of it
(a small count's mean sits above its median, so that under is still the likelier side). An anytime touchdown has no
projection worth the name and is left out.

THE TEST, as registered: settled picks from REGISTERED on, every league and category pooled, read once the crossed
picks hold FORWARD_N decided rows. It passes when the crossed picks' hit rate less the price's break-even (+BE) is
below the rest's with the difference's 95% interval clear of zero. Then the boards stop posting a crossed pick, in
shadow first; the owner's call. History is printed beside it, by league and category, as description only: it is
where the question came from, not evidence for the answer.

Read-only (every query is a SELECT); `python3 homecheck.py crossed` prints it on the box. Standard library only.
"""
from __future__ import annotations

import math

#: The day H23 was written down: rows for this day on are the forward test.
REGISTERED = "2026-12-09"
#: Decided crossed picks, every league pooled, before the forward test reads.
FORWARD_N = 300
#: engine/contradictions' small-count exception, the same numbers.
SKEW_LINE, SKEW_GAP = 4.5, 0.5
#: Markets with no projection worth the name.
NO_PROJECTION = ("anytime_td", "first_td", "first_basket", "anytime_goal")
CROSSED, ALONG = "crossed", "along"


def crossed(side, line, projection, market=None) -> bool | None:
    """True for a pick its own projection argues against, False for one it backs, None when it cannot be read."""
    if market in NO_PROJECTION:
        return None
    try:
        ln, pj = float(line), float(projection)
    except (TypeError, ValueError):
        return None
    if ln != ln or pj != pj:
        return None
    s = str(side or "").strip().lower()
    if s == "over":
        return pj < ln
    if s == "under":
        return pj > ln and not (ln <= SKEW_LINE and pj - ln <= SKEW_GAP)
    return None


def rows(conn) -> list:
    """Every settled pick with a projection, side and line, as a dict: the scoreboard's columns plus ``category``,
    ``day``, ``projection`` and ``crossed``."""
    from .ledger import day_expr
    cols = {r[1] for r in conn.execute("PRAGMA table_info(bets)")}
    want = ["sport", "category", "status", "odds", "hit_prob", "pnl_units", "stake_units", "side", "line",
            "projection", "closing_line", "fair_consensus", "closing_fair", "market"]
    sel = ", ".join(c if c in cols else f"NULL AS {c}" for c in want)
    cur = conn.execute(f"SELECT {sel}, {day_expr()} AS day FROM bets "
                       "WHERE status IN ('won','lost','push') AND projection IS NOT NULL AND line IS NOT NULL")
    names = [d[0] for d in cur.description]
    out = []
    for row in cur.fetchall():
        r = dict(zip(names, tuple(row)))
        c = crossed(r.get("side"), r.get("line"), r.get("projection"), r.get("market"))
        if c is None:
            continue
        r["crossed"] = CROSSED if c else ALONG
        out.append(r)
    return out


def sides(rs: list) -> dict:
    """``{"crossed", "along"}``, each a ``scoreboard.summarize``."""
    from .scoreboard import summarize
    return {k: summarize([r for r in rs if r.get("crossed") == k]) for k in (CROSSED, ALONG)}


def difference(a: dict, b: dict) -> tuple:
    """``(a's +BE less b's, its 95% interval)``, or ``(None, None)`` when either has none."""
    if a.get("wap_be") is None or b.get("wap_be") is None:
        return None, None
    return a["wap_be"] - b["wap_be"], math.hypot(a.get("wap_be_ci") or 0.0, b.get("wap_be_ci") or 0.0)


def verdict(rs: list) -> tuple:
    """``(state, words)`` for the forward rows: ``"waiting"``, ``"pass"`` or ``"fail"``."""
    fwd = [r for r in rs if str(r.get("day") or "") >= REGISTERED]
    n = sum(1 for r in fwd if r.get("crossed") == CROSSED and r.get("status") in ("won", "lost"))
    if n < FORWARD_N:
        return "waiting", f"waiting: {n:,} of {FORWARD_N:,} decided crossed picks from {REGISTERED}"
    s = sides(fwd)
    d, ci = difference(s[CROSSED], s[ALONG])
    if d is None or not d + ci < 0:
        return "fail", (f"fail on {n:,}: crossed less along, +BE {_pts(d, ci)}, not clear below zero; the boards "
                        "keep posting them")
    return "pass", (f"pass on {n:,}: crossed less along, +BE {_pts(d, ci)}; the boards stop posting a crossed pick "
                    "in shadow first, the owner's call")


def _pts(x, ci=None) -> str:
    if x is None:
        return "—"
    s = f"{100.0 * x:+.1f}"
    return f"{s} ±{100.0 * ci:.1f}" if ci is not None else s


def _block(head: str, rs: list) -> list:
    from .scoreboard import bets_line
    s = sides(rs)
    out = [head, "  " + bets_line("crossed (the projection argues with the pick)", s[CROSSED]),
           "  " + bets_line("along (the projection backs it)", s[ALONG])]
    d, ci = difference(s[CROSSED], s[ALONG])
    if d is not None:
        out.append(f"  crossed less along, +BE: {_pts(d, ci)}")
    return out


def report(conn) -> list:
    rs = rows(conn)
    _state, words = verdict(rs)
    out = [f"CROSSED (H23, registered {REGISTERED}): the settled picks whose own projection sits on the other side of "
           "their line, against the rest. +BE: hit rate less the price's break-even; WAP: less the market's fair. "
           "±: 95%.",
           f"  THE TEST (forward rows, every league and category pooled): {words}"]
    fwd = [r for r in rs if str(r.get("day") or "") >= REGISTERED]
    if fwd:
        out += _block(f"== forward, from {REGISTERED} · every league", fwd)
    hist = [r for r in rs if str(r.get("day") or "") < REGISTERED]
    if hist:
        out += _block(f"== history, to the day before {REGISTERED} · every league (description, not the test)", hist)
        for key in ("sport", "category"):
            for v in sorted({str(r.get(key) or "").lower() for r in hist if r.get(key)}):
                mine = sides([r for r in hist if str(r.get(key) or "").lower() == v])
                c, a = mine[CROSSED], mine[ALONG]
                if not c.get("n"):
                    continue
                d, ci = difference(c, a)
                out.append(f"  {key} {v}: crossed n{c['n']} +BE {_pts(c.get('wap_be'))} {c.get('units', 0):+.2f}u / "
                           f"along n{a.get('n', 0)} +BE {_pts(a.get('wap_be'))} {a.get('units', 0):+.2f}u "
                           f"(diff {_pts(d, ci)})")
    if len(out) == 2:
        out.append("  no settled picks with a projection")
    return out
