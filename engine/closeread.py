"""H15's first half (docs/AUDIT_2026-12_PLAN.md, registered 9 December 2026): which picks will the market move toward
before the close, read off what we knew when we posted them.

Method 5 of docs/METHODS_2026-12.md, a close-movement model: predict which way a line moves before the close, take the
side the market is moving toward, and time posts where CLV says to. Its first half is the prediction: one penalised
logistic model per league of "the price moved our way by the close" (the journal's price CLV above zero,
ledger._bet_price_clv: the closing price on our side shorter than the one we took) on what each pick knew at posting:

    our chance less the market's fair (the gap), the market's fair (logit), how long before the start it was posted
    (log hours, ``lead_min``), the side, and the posted price less the fair (how much of the vig we paid).

THE TEST, as registered: per league, fitted on the settled picks with a close before REGISTERED, judged on those
since. It passes at FORWARD_N forward picks with a close when its AUC's 95% interval clears one half AND the third of
picks it rates likeliest to move our way beat the close on average, that mean's interval clear of zero. Each third's
wins above price (hit less the fair at posting) print beside: a move toward us is worth something only if the picks
it marks also win. History's later half, judged with a model fitted on its earlier half, is description only. The
"when to post" half (bettiming, a post held for the predicted move) is the second half, built only if this one passes.

Nothing a reader sees changes. Read-only (every query is a SELECT); `python3 homecheck.py closes` prints it on the
box. Standard library only.
"""
from __future__ import annotations

import math

from .blendread import Z95, _clip, side_fair
from .residread import _implied, _logit, fit as _fit, _scaled

REGISTERED = "2026-12-09"
FORWARD_N = 300
MIN_FIT = 300
NAMES = ("intercept", "gap", "fair", "lead", "over", "vig paid")


def features(r: dict) -> list | None:
    """One pick's features in NAMES order; None without our chance or the market's fair."""
    ours = _clip(r.get("hit_prob"))
    side = str(r.get("side") or "").upper()
    fair = side_fair(r.get("fair_consensus"), side)
    if ours is None or fair is None:
        return None
    price = _implied(r.get("odds"))
    try:
        lead = math.log1p(max(float(r.get("lead_min")), 0.0) / 60.0)
    except (TypeError, ValueError):
        lead = 0.0
    return [1.0, ours - fair, _logit(fair), lead, 1.0 if side == "OVER" else 0.0,
            (price - fair) if price is not None else 0.0]


def rows(conn) -> list:
    """Every settled over/under pick of the signals read's products with a close: ``{sport, day, moved, clv, won,
    fair, x}`` (``won`` None for a push)."""
    from .ledger import _bet_price_clv, day_expr
    from .simsignature import CATEGORIES, SPORTS
    cols = {r[1] for r in conn.execute("PRAGMA table_info(bets)")}
    want = ["sport", "status", "side", "line", "odds", "hit_prob", "fair_consensus", "closing_line", "closing_odds",
            "lead_min", "market"]
    sel = ", ".join(c if c in cols else f"NULL AS {c}" for c in want)
    cur = conn.execute(f"SELECT {sel}, {day_expr()} AS day FROM bets WHERE status IN ('won','lost','push') "
                       f"AND category IN ({','.join('?' * len(CATEGORIES))}) AND upper(side) IN ('OVER','UNDER')",
                       CATEGORIES)
    names = [d[0] for d in cur.description]
    out = []
    for row in cur.fetchall():
        r = dict(zip(names, tuple(row)))
        sport = str(r.get("sport") or "").lower()
        x = features(r)
        if sport not in SPORTS or x is None:
            continue
        try:
            clv = _bet_price_clv(r)
        except Exception:                                    # noqa: BLE001 — a row it can't price
            clv = None
        if clv is None:
            continue
        out.append({"sport": sport, "day": str(r.get("day") or "")[:10], "moved": clv > 0, "clv": float(clv),
                    "won": None if r.get("status") == "push" else r.get("status") == "won",
                    "fair": side_fair(r.get("fair_consensus"), r.get("side")), "x": x})
    return out


def fit(rs: list) -> dict:
    return _fit(rs, monotone=(), keep=1, start=[0.0] * len(NAMES), label="moved")


def chance(model: dict, x: list) -> float:
    z = _scaled(x, model["scale"])
    eta = sum(bj * zj for bj, zj in zip(model["b"], z))
    return 1.0 / (1.0 + math.exp(-max(min(eta, 30.0), -30.0)))


def auc(scored: list) -> tuple:
    """(AUC, its 95% half-width by Hanley and McNeil) of ``[(score, moved)]``; (None, None) with one class only."""
    pos = sorted(s for s, y in scored if y)
    neg = sorted(s for s, y in scored if not y)
    n1, n0 = len(pos), len(neg)
    if not n1 or not n0:
        return None, None
    # Mann-Whitney with ties: each positive's rank among the negatives.
    import bisect
    u = sum(bisect.bisect_left(neg, s) + 0.5 * (bisect.bisect_right(neg, s) - bisect.bisect_left(neg, s)) for s in pos)
    a = u / (n1 * n0)
    q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
    var = (a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n0 - 1) * (q2 - a * a)) / (n1 * n0)
    return a, Z95 * math.sqrt(max(var, 0.0))


def _mean_ci(xs: list) -> tuple:
    n = len(xs)
    if not n:
        return None, None
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    return m, (Z95 * sd / math.sqrt(n) if n > 1 else None)


def judge(rs: list, model: dict) -> dict:
    """The AUC of the model's chance of a move our way, and each third (by that chance) of ``rs``: its mean CLV in
    points and its wins above price (hit less the fair at posting, decided picks with a fair)."""
    if not rs:
        return {"n": 0}
    scored = sorted(((chance(model, r["x"]), r) for r in rs), key=lambda t: t[0])
    a, ci = auc([(p, r["moved"]) for p, r in scored])
    n = len(scored)
    thirds = []
    for i, name in enumerate(("unlikeliest", "middle", "likeliest")):
        part = [r for _p, r in scored[i * n // 3:(i + 1) * n // 3]]
        clv_m, clv_ci = _mean_ci([100.0 * r["clv"] for r in part])
        dec = [r for r in part if r["won"] is not None and r["fair"] is not None]
        wap = (sum((1.0 if r["won"] else 0.0) - r["fair"] for r in dec) / len(dec)) if dec else None
        thirds.append({"name": name, "n": len(part), "clv": clv_m, "clv_ci": clv_ci, "wap": wap, "n_wap": len(dec)})
    return {"n": n, "auc": a, "auc_ci": ci, "moved": sum(r["moved"] for r in rs) / n, "thirds": thirds}


def verdict(j: dict) -> tuple:
    n = j.get("n") or 0
    if n < FORWARD_N:
        return "waiting", f"waiting ({n:,} of {FORWARD_N:,})"
    top = j["thirds"][-1]
    if (j["auc"] is not None and j["auc_ci"] is not None and j["auc"] - j["auc_ci"] > 0.5
            and top["clv"] is not None and top["clv_ci"] is not None and top["clv"] - top["clv_ci"] > 0):
        return "pass", f"pass ({n:,}): the timing half is next, the owner's call, shadow first"
    return "fail", f"fail ({n:,})"


def _line(j: dict) -> str:
    if not j.get("n"):
        return "no picks"
    a = "—" if j["auc"] is None else f"{j['auc']:.3f}" + (f" ±{j['auc_ci']:.3f}" if j["auc_ci"] is not None else "")
    parts = []
    for t in j["thirds"]:
        clv = "—" if t["clv"] is None else f"{t['clv']:+.2f}pt" + (f" ±{t['clv_ci']:.2f}" if t["clv_ci"] is not None else "")
        wap = "—" if t["wap"] is None else f"{100.0 * t['wap']:+.1f}%"
        parts.append(f"{t['name']} CLV {clv}, WAP {wap} (n {t['n']:,})")
    return f"n {j['n']:,}, moved our way {j['moved']:.0%}, AUC {a} · " + "; ".join(parts)


def report(conn) -> list:
    every = rows(conn)
    out = [f"CLOSES (H15's first half, registered {REGISTERED}): a model per league of which picks the price moves "
           "toward by the close (price CLV above zero), from what each pick knew when posted (our gap to the fair, the "
           "fair, the hours to the start, the side, the vig paid); fitted on settled picks with a close before "
           f"{REGISTERED}, judged on those since. AUC: one half is a coin. Each third by the model's chance: mean CLV "
           "in points and WAP (hit less the fair at posting). ±: 95%. Nothing on the site changes."]
    states = {"pass": 0, "fail": 0, "waiting": 0}
    by: dict = {}
    for r in every:
        by.setdefault(r["sport"], []).append(r)
    lines = []
    for sport in sorted(by, key=lambda s: -len(by[s])):
        hist = sorted((r for r in by[sport] if r["day"] < REGISTERED), key=lambda r: r["day"])
        fwd = [r for r in by[sport] if r["day"] >= REGISTERED]
        if len(hist) < MIN_FIT:
            continue
        model = fit(hist)
        state, words = verdict(judge(fwd, model))
        states[state] += 1
        lines.append(f"  {sport}: forward {words}")
        lines.append(f"    coefficients (n {model['n']:,}): "
                     + ", ".join(f"{k} {b:+.3f}" for k, b in zip(NAMES, model["b"])))
        cut = hist[len(hist) // 2]["day"]
        early, later = [r for r in hist if r["day"] < cut], [r for r in hist if r["day"] >= cut]
        if len(early) >= MIN_FIT and later:
            lines.append(f"    history's later half (from {cut}, fitted on the earlier): " + _line(judge(later, fit(early))))
        if fwd:
            lines.append("    forward: " + _line(judge(fwd, model)))
    out.append(f"  THE TEST (per league at {FORWARD_N:,} forward picks with a close: AUC clear of a half and the "
               f"likeliest third beating the close): {states['pass']} passed, {states['fail']} failed, "
               f"{states['waiting']} waiting")
    out += lines
    if not lines:
        out.append(f"  no league has {MIN_FIT:,} settled picks with a close and both chances")
    return out
