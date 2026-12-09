"""H14's first half (docs/AUDIT_2026-12_PLAN.md, registered 9 December 2026): our chance blended with the market's
fair, one weight per league and market.

The audit's section 4 found the same thing in every league: the one board's picks priced above our own chance lose
(docs/MODEL_AUDIT_<SPORT>.md, H8). Where our chance and the market's part, the market is right more often than the
board says. Method 4 of docs/METHODS_2026-12.md stacks every source the journal keeps on a pick; its first half,
and the cheapest, is this: our chance (``hit_prob``) pulled toward the field's de-vigged fair at pick time
(``fair_consensus``, the over's, turned for an under as ledger._bet_clv_matched turns it) by a weight fitted per market.

THE TEST, as registered: for each league and market, the weight on our chance (0 to 1 in twentieths) is the one with
the lowest log-loss on its settled one-board rows before REGISTERED; the better single source (ours, or the fair's)
is chosen on those same rows. From REGISTERED on nothing is refitted. A market is read once it holds FORWARD_N
decided rows from REGISTERED: it passes when the blend's mean log-loss there is below the better single source's,
the paired difference's 95% interval clear of zero. The close (``closing_fair``, our side's de-vigged close) is
printed beside them as the market's own last word, the bar nothing here has to clear yet. History's later half,
judged with a weight fitted on its earlier half, is printed as description only.

Nothing a reader sees changes: no pick, no chance, no tier. Adopting a weight in a market is the owner's call after
its forward read, shadow first. Read-only (every query is a SELECT); `python3 homecheck.py blend` prints it on the box.
Standard library only.
"""
from __future__ import annotations

import math

#: The day H14's first half was written down: rows for this day on are the forward test.
REGISTERED = "2026-12-09"
#: Decided forward rows a market needs before its verdict.
FORWARD_N = 300
#: History rows a market needs before a weight is fitted for it.
MIN_FIT = 100
#: The weights on our chance tried, 0 (the market's fair alone) to 1 (ours alone).
GRID = tuple(i / 20 for i in range(21))
#: Chances are kept off 0 and 1 before a log is taken.
LO, HI = 0.01, 0.99
Z95 = 1.96


def _clip(p) -> float | None:
    try:
        x = float(p)
    except (TypeError, ValueError):
        return None
    if x != x:
        return None
    return min(max(x, LO), HI)


def loss(p: float, won: bool) -> float:
    """One pick's log-loss: −ln of the chance given to what happened."""
    p = min(max(float(p), LO), HI)
    return -math.log(p if won else 1.0 - p)


def side_fair(fair_over, side) -> float | None:
    """The field's fair chance of the pick's own side: the over's as journaled, turned for an under."""
    f = _clip(fair_over)
    if f is None:
        return None
    return _clip(1.0 - f) if str(side or "OVER").upper() == "UNDER" else f


def rows(conn, sport: str | None = None) -> list:
    """Every decided one-board row with both chances: ``{key, day, won, ours, fair, close}``."""
    from .ledger import day_expr
    cols = {r[1] for r in conn.execute("PRAGMA table_info(bets)")}
    want = ["sport", "market", "side", "status", "hit_prob", "fair_consensus", "closing_fair"]
    sel = ", ".join(c if c in cols else f"NULL AS {c}" for c in want)
    q = (f"SELECT {sel}, {day_expr()} AS day FROM bets WHERE status IN ('won','lost') AND category='board'")
    args: list = []
    if sport:
        q += " AND lower(sport)=?"
        args.append(sport)
    cur = conn.execute(q, args)
    names = [d[0] for d in cur.description]
    out = []
    for row in cur.fetchall():
        r = dict(zip(names, tuple(row)))
        ours, fair = _clip(r.get("hit_prob")), side_fair(r.get("fair_consensus"), r.get("side"))
        if ours is None or fair is None:
            continue
        out.append({"key": (str(r.get("sport") or "").lower(), str(r.get("market") or "")),
                    "day": str(r.get("day") or ""), "won": r.get("status") == "won", "ours": ours, "fair": fair,
                    "close": _clip(r.get("closing_fair"))})
    return out


def blend(r: dict, w: float) -> float:
    return w * r["ours"] + (1.0 - w) * r["fair"]


def mean_loss(rs: list, chance) -> float | None:
    return sum(loss(chance(r), r["won"]) for r in rs) / len(rs) if rs else None


def fit(rs: list) -> tuple:
    """``(weight on our chance, the better single source: "ours" or "fair")``, both chosen on ``rs``."""
    best_w = min(GRID, key=lambda w: (mean_loss(rs, lambda r: blend(r, w)), abs(w - 0.5)))
    single = "ours" if mean_loss(rs, lambda r: r["ours"]) <= mean_loss(rs, lambda r: r["fair"]) else "fair"
    return best_w, single


def judge(rs: list, w: float, single: str) -> dict:
    """Mean log-loss on ``rs`` of ours, the fair's, the blend at ``w`` and the close (on the rows with one), and the
    blend less the better single source as a paired mean with its 95% interval."""
    if not rs:
        return {"n": 0}
    diffs = [loss(blend(r, w), r["won"]) - loss(r[single], r["won"]) for r in rs]
    n = len(diffs)
    d = sum(diffs) / n
    sd = math.sqrt(sum((x - d) ** 2 for x in diffs) / (n - 1)) if n > 1 else 0.0
    closed = [r for r in rs if r.get("close") is not None]
    return {"n": n, "ours": mean_loss(rs, lambda r: r["ours"]), "fair": mean_loss(rs, lambda r: r["fair"]),
            "blend": mean_loss(rs, lambda r: blend(r, w)), "diff": d, "ci": Z95 * sd / math.sqrt(n) if n > 1 else None,
            "close": mean_loss(closed, lambda r: r["close"]), "n_close": len(closed)}


def verdict(j: dict) -> tuple:
    """``(state, words)`` for a market's forward rows: ``"waiting"``, ``"pass"`` or ``"fail"``."""
    n = j.get("n") or 0
    if n < FORWARD_N:
        return "waiting", f"waiting ({n:,} of {FORWARD_N:,})"
    if j["ci"] is not None and j["diff"] + j["ci"] < 0:
        return "pass", f"pass ({n:,}): the weight is the owner's call, shadow first"
    return "fail", f"fail ({n:,}): the blend is not clear of the better single source"


def by_market(rs: list) -> dict:
    out: dict = {}
    for r in rs:
        out.setdefault(r["key"], []).append(r)
    return out


def _ll(x) -> str:
    return "—" if x is None else f"{x:.4f}"


def _line(j: dict, w: float, single: str) -> str:
    if not j.get("n"):
        return "no rows"
    ci = j.get("ci")
    diff = f"{j['diff']:+.4f}" + (f" ±{ci:.4f}" if ci is not None else "")
    close = f" · close {_ll(j['close'])} (n {j['n_close']:,})" if j.get("n_close") else ""
    return (f"n {j['n']:,}: ours {_ll(j['ours'])} · fair {_ll(j['fair'])} · blend {_ll(j['blend'])} "
            f"(w {w:.2f}; less {single} {diff}){close}")


def report(conn) -> list:
    every = rows(conn)
    hist = [r for r in every if r["day"] < REGISTERED]
    fwd = [r for r in every if r["day"] >= REGISTERED]
    out = [f"BLEND (H14's first half, registered {REGISTERED}): our chance blended with the market's fair at pick "
           "time, one weight per league and market (w on ours, 1 - w on the fair's), fitted on the one board's "
           f"settled rows before {REGISTERED} and judged on the rows since. Mean log-loss per pick, lower is "
           "better; ±: 95%. Nothing on the site changes."]
    hb, fb = by_market(hist), by_market(fwd)
    states: dict = {"pass": 0, "fail": 0, "waiting": 0}
    lines = []
    for key in sorted(hb, key=lambda k: (-len(hb[k]), k)):
        if len(hb[key]) < MIN_FIT:
            continue
        w, single = fit(hb[key])
        state, words = verdict(judge(fb.get(key, []), w, single))
        states[state] += 1
        lines.append(f"  {key[0]} {key[1]}: w {w:.2f}, better single {single} · forward {words}")
        lines.append("    history: " + _line(judge(hb[key], w, single), w, single))
        if fb.get(key):
            lines.append("    forward: " + _line(judge(fb[key], w, single), w, single))
    out.append(f"  THE TEST (per market at {FORWARD_N:,} decided forward rows, the blend below the better single "
               f"source with its interval clear of zero): {states['pass']} passed, {states['fail']} failed, "
               f"{states['waiting']} waiting")
    if lines:
        out.append(f"== by league and market (a weight needs {MIN_FIT:,} history rows)")
        out += lines
    # History's later half, judged with a weight fitted on its earlier half: description, not the test.
    if hist:
        hist.sort(key=lambda r: r["day"])
        cut = hist[len(hist) // 2]["day"]
        early, later = [r for r in hist if r["day"] < cut], [r for r in hist if r["day"] >= cut]
        eb, lb = by_market(early), by_market(later)
        desc = []
        for key in sorted(lb, key=lambda k: (-len(lb[k]), k)):
            if len(eb.get(key, [])) < MIN_FIT or len(lb[key]) < 30:
                continue
            w, single = fit(eb[key])
            desc.append(f"  {key[0]} {key[1]}: " + _line(judge(lb[key], w, single), w, single))
        if desc:
            out.append(f"== history's later half, {cut} to the day before {REGISTERED}, its weight fitted on the "
                       "earlier half (description, not the test)")
            out += desc
    if len(out) == 2 and not lines:
        out.append("  no settled one-board row carries both chances")
    return out
