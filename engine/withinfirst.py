"""H8 (docs/AUDIT_2026-12_PLAN.md, registered 9 December 2026): the one board's picks priced above our own chance,
moved one tier down.

Every league's Most Likely book says the same thing on the public record (docs/MODEL_AUDIT_<SPORT>.md, section 4.2):
the picks whose price needs a bigger chance than ours lose, the rest break even or win. That split is the whole
record, read after the fact, so it is where the idea came from, not evidence for it. This is the read that tests it.

The one board journals every row it shows (category ``board``) with its tier as the grade (ledger.BOARD_TIERS), its
price and the chance it showed, so the change can be read without touching the board: each tier as it is, then
re-tiered with every pick whose price needs more than our chance one tier down. "Needs more" is the Record's own rule
(engine/ledger likely_report ``by_price``; engine/likelyboard.mark_price, step AIW): the price's break-even against
the chance journaled, both in whole points. Worth a look has nowhere lower to go, so its above picks stay. Nothing
leaves the list: step AIW's "3, C" keeps every pick, and changing the tiers is the owner's call.

THE TEST, as registered: rows for days from REGISTERED on, every league pooled, read once Top pick and Strong hold
FORWARD_N decided rows together. It passes when the re-tiered Top pick's WAP against the price's break-even (+BE) is
above the current Top pick's, and inside Top pick and inside Strong the within picks' +BE is above the above picks'
with the difference's 95% interval clear of zero. History's later half is printed beside it as description only.

Read-only (every query is a SELECT); `python3 homecheck.py withinfirst` prints it on the box. Standard library only.
"""
from __future__ import annotations

import math

#: The day H8 was written down: rows for this day on are the forward test.
REGISTERED = "2026-12-09"
#: Decided Top pick and Strong rows, pooled, before the forward test reads.
FORWARD_N = 1000
#: The one board's tiers, best first, as the journal grades them (ledger.BOARD_TIERS).
TIERS = ("Top pick", "Strong", "Worth a look")
#: One tier down; the last stays where it is.
DOWN = {"Top pick": "Strong", "Strong": "Worth a look", "Worth a look": "Worth a look"}
ABOVE, WITHIN = "above", "within"
Z95 = 1.96


def _points(x: float) -> int:
    """Whole points, half up, as SQLite's ROUND gives them for the Record's split."""
    return int(math.floor(x * 100.0 + 0.5))


def priced(odds, prob) -> str | None:
    """``"above"`` when the price's break-even (its American odds, the margin in them) is more whole points than our
    chance; ``"within"`` otherwise; None without both."""
    from .scoreboard import implied
    needs = implied(odds)
    try:
        p = float(prob)
    except (TypeError, ValueError):
        return None
    if needs is None or p != p:
        return None
    return ABOVE if _points(needs) > _points(p) else WITHIN


def retier(grade, side) -> str:
    """The tier a row would have had with every above pick one tier down."""
    return DOWN.get(grade, grade) if side == ABOVE else grade


def board_rows(conn, sport: str | None = None) -> list:
    """Every settled one-board row as a dict: the scoreboard's columns plus ``grade``, ``day`` and ``priced``."""
    from .ledger import day_expr
    cols = {r[1] for r in conn.execute("PRAGMA table_info(bets)")}
    want = ["sport", "status", "odds", "hit_prob", "pnl_units", "stake_units", "side", "line", "closing_line",
            "fair_consensus", "closing_fair", "market", "grade"]
    sel = ", ".join(c if c in cols else f"NULL AS {c}" for c in want)
    q = (f"SELECT {sel}, {day_expr()} AS day FROM bets "
         "WHERE status IN ('won','lost','push') AND category='board'")
    args: list = []
    if sport:
        q += " AND lower(sport)=?"
        args.append(sport)
    cur = conn.execute(q, args)
    names = [d[0] for d in cur.description]
    out = []
    for row in cur.fetchall():
        r = dict(zip(names, tuple(row)))
        r["priced"] = priced(r.get("odds"), r.get("hit_prob"))
        out.append(r)
    return out


def split_history(rows: list) -> tuple:
    """``(earlier, later, first day of the later half)`` of the rows before REGISTERED, cut at the median row's day."""
    hist = sorted((r for r in rows if str(r.get("day") or "") < REGISTERED), key=lambda r: str(r.get("day") or ""))
    if not hist:
        return [], [], None
    cut = str(hist[len(hist) // 2].get("day") or "")
    return ([r for r in hist if str(r.get("day") or "") < cut], [r for r in hist if str(r.get("day") or "") >= cut],
            cut)


def tiers(rows: list) -> dict:
    """``{tier: {"as_is", "re_tiered", "within", "above"}}``, each a ``scoreboard.summarize``."""
    from .scoreboard import summarize
    out = {}
    for t in TIERS:
        here = [r for r in rows if r.get("grade") == t]
        out[t] = {"as_is": summarize(here),
                  "re_tiered": summarize([r for r in rows if retier(r.get("grade"), r.get("priced")) == t]),
                  "within": summarize([r for r in here if r.get("priced") == WITHIN]),
                  "above": summarize([r for r in here if r.get("priced") == ABOVE])}
    return out


def difference(a: dict, b: dict) -> tuple:
    """``(a's +BE less b's, its 95% interval)``, or ``(None, None)`` when either has none."""
    if a.get("wap_be") is None or b.get("wap_be") is None:
        return None, None
    return a["wap_be"] - b["wap_be"], math.hypot(a.get("wap_be_ci") or 0.0, b.get("wap_be_ci") or 0.0)


def verdict(rows: list) -> tuple:
    """``(state, words)`` for the forward rows: ``"waiting"``, ``"pass"`` or ``"fail"``."""
    fwd = [r for r in rows if str(r.get("day") or "") >= REGISTERED]
    n = sum(1 for r in fwd if r.get("grade") in ("Top pick", "Strong") and r.get("status") in ("won", "lost"))
    if n < FORWARD_N:
        return "waiting", f"waiting: {n:,} of {FORWARD_N:,} decided Top pick and Strong rows from {REGISTERED}"
    t = tiers(fwd)
    why = []
    top, top_re = t["Top pick"]["as_is"], t["Top pick"]["re_tiered"]
    if top_re.get("wap_be") is None or top.get("wap_be") is None or not top_re["wap_be"] > top["wap_be"]:
        why.append("the re-tiered Top pick's +BE is not above the current one's")
    for name in ("Top pick", "Strong"):
        d, ci = difference(t[name]["within"], t[name]["above"])
        if d is None or not d - ci > 0:
            why.append(f"{name}: within less above is not clear of zero")
    if why:
        return "fail", "fail: " + "; ".join(why)
    return "pass", f"pass on {n:,} rows: the change is the owner's call (it revises step AIW's \"3, C\")"


def _pts(x, ci=None) -> str:
    if x is None:
        return "—"
    s = f"{100.0 * x:+.1f}"
    return f"{s} ±{100.0 * ci:.1f}" if ci is not None else s


def _block(head: str, rows: list) -> list:
    from .scoreboard import bets_line
    t = tiers(rows)
    out = [head]
    for name in TIERS:
        part = t[name]
        if not part["as_is"].get("n") and not part["re_tiered"].get("n"):
            continue
        out.append("  " + bets_line(f"{name}, as it is", part["as_is"]))
        out.append("  " + bets_line(f"{name}, re-tiered", part["re_tiered"]))
        for side in (WITHIN, ABOVE):
            if part[side].get("n"):
                out.append("    " + bets_line(f"{side}", part[side]))
        d, ci = difference(part["within"], part["above"])
        if d is not None:
            out.append(f"    within less above, +BE: {_pts(d, ci)}")
    return out


def report(conn) -> list:
    rows = board_rows(conn)
    _state, words = verdict(rows)
    out = [f"WITHIN FIRST (H8, registered {REGISTERED}): the one board's tiers as they are, and with every pick priced "
           "above our chance one tier down. +BE: hit rate less the price's break-even; WAP: less the market's fair. "
           "±: 95%.",
           f"  THE TEST (forward rows, every league pooled): {words}"]
    fwd = [r for r in rows if str(r.get("day") or "") >= REGISTERED]
    if fwd:
        out += _block(f"== forward, from {REGISTERED} · every league", fwd)
    _early, later, cut = split_history(rows)
    if later:
        out += _block(f"== history's later half, {cut} to the day before {REGISTERED} · every league (description, "
                      "not the test)", later)
        for sport in sorted({str(r.get("sport") or "").lower() for r in later if r.get("sport")}):
            mine = tiers([r for r in later if str(r.get("sport") or "").lower() == sport])
            line = []
            for name in ("Top pick", "Strong"):
                part = mine[name]
                d, ci = difference(part["within"], part["above"])
                if part["as_is"].get("n"):
                    line.append(f"{name} n{part['as_is']['n']} within {part['within'].get('n', 0)} "
                                f"{_pts(part['within'].get('wap_be'))} / above {part['above'].get('n', 0)} "
                                f"{_pts(part['above'].get('wap_be'))} (diff {_pts(d, ci)})")
            if line:
                out.append(f"  {sport}: " + " · ".join(line))
    if len(out) == 2:
        out.append("  no settled one-board rows")
    return out
