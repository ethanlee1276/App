"""H12's first half (docs/AUDIT_2026-12_PLAN.md, registered 9 December 2026): a small learner on what our chance
misses, fitted on the earlier picks and judged on the later.

Method 2 of docs/METHODS_2026-12.md: a residual learner on top of each projection, regularised, monotone where the
direction is known, gated on held-out log-loss, shipped as coefficients. This is its first half: one penalised
logistic regression per league, on the settled picks' own journaled reads,

    logit P(win) = b0 + b1·logit(ours) + b2·logit(the market's fair) + b3·the projection's distance past the line
                   + b4·logit(the posted price's) + b5·over + b6·no fair + b7·no projection,

with b1 and b2 held at zero or above (a higher chance from either source never lowers the learner's). The features
are each pick's journaled ``hit_prob``, ``fair_consensus`` (turned for an under), ``projection`` against ``line``
(signed toward the pick's side, in the line's own scale: (projection − line) / sqrt(line + 1)), and ``odds``; nothing
the journal doesn't keep. Each feature but the first two is standardised on the fit rows; the penalty is PENALTY.

THE TEST, as registered: per league, fitted on the settled picks before REGISTERED and judged on those since; it
passes at FORWARD_N decided forward picks when its mean log-loss is below our chance's, the paired difference's 95%
interval clear of zero, AND the picks it would keep (its chance above the price's break-even) win no fewer units
than ours keep. History's later half, judged with the coefficients fitted on its earlier half, is description only.
The coefficients print with it: they say what our chance misses (b1 below 1, our chance too confident; b2 above 0,
the market carries what we don't; b3, the projection's distance carrying more than our chance gave it).

Nothing a reader sees changes. Read-only (every query is a SELECT); `python3 homecheck.py residual` prints it on the
box. Standard library only.
"""
from __future__ import annotations

import math

from .blendread import Z95, _clip, loss, side_fair

REGISTERED = "2026-12-09"
FORWARD_N = 300
MIN_FIT = 300
#: The ridge penalty on every coefficient but the intercept, per fit row (scaled by n).
PENALTY = 1.0
#: The journal's products read: the signals read's (engine/simsignature.CATEGORIES).
NAMES = ("intercept", "ours", "fair", "past the line", "price", "over", "no fair", "no projection")
#: Coefficients held at zero or above: a higher chance from our model or the market's never lowers the learner's.
MONOTONE = (1, 2)


def _logit(p: float) -> float:
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def _implied(odds) -> float | None:
    try:
        o = float(odds)
    except (TypeError, ValueError):
        return None
    if not o or abs(o) < 100:
        return None
    return (-o) / (-o + 100.0) if o < 0 else 100.0 / (o + 100.0)


def features(r: dict) -> list | None:
    """One pick's raw features in NAMES order (the intercept's 1 first); None without our chance."""
    ours = _clip(r.get("hit_prob"))
    if ours is None:
        return None
    side = str(r.get("side") or "").upper()
    fair = side_fair(r.get("fair_consensus"), side)
    price = _implied(r.get("odds"))
    try:
        proj, line = float(r.get("projection")), float(r.get("line"))
        past = (proj - line) * (1 if side == "OVER" else -1) / math.sqrt(abs(line) + 1.0)
    except (TypeError, ValueError):
        past = None
    return [1.0, _logit(ours), _logit(fair) if fair is not None else _logit(ours), past if past is not None else 0.0,
            _logit(price) if price is not None else _logit(ours), 1.0 if side == "OVER" else 0.0,
            0.0 if fair is not None else 1.0, 0.0 if past is not None else 1.0]


def rows(conn) -> list:
    """Every decided over/under pick of the signals read's products with our chance: ``{sport, day, won, ours, x,
    odds, pnl, stake}``."""
    from .ledger import day_expr
    from .simsignature import CATEGORIES, SPORTS
    cols = {r[1] for r in conn.execute("PRAGMA table_info(bets)")}
    want = ["sport", "status", "side", "line", "odds", "hit_prob", "fair_consensus", "projection", "pnl_units",
            "stake_units"]
    sel = ", ".join(c if c in cols else f"NULL AS {c}" for c in want)
    cur = conn.execute(f"SELECT {sel}, {day_expr()} AS day FROM bets WHERE status IN ('won','lost') "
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
        out.append({"sport": sport, "day": str(r.get("day") or "")[:10], "won": r.get("status") == "won",
                    "ours": _clip(r.get("hit_prob")), "x": x, "odds": r.get("odds")})
    return out


def _solve(a: list, b: list) -> list:
    """Gaussian elimination with partial pivoting: the x with a·x = b."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda i: abs(m[i][c]))
        m[c], m[p] = m[p], m[c]
        if abs(m[c][c]) < 1e-12:
            continue
        for i in range(n):
            if i != c and m[i][c]:
                f = m[i][c] / m[c][c]
                for j in range(c, n + 1):
                    m[i][j] -= f * m[c][j]
    return [m[i][n] / m[i][i] if abs(m[i][i]) > 1e-12 else 0.0 for i in range(n)]


def scaler(xs: list, keep: int = 3) -> list:
    """Each column's (mean, sd) on the fit rows; the first ``keep`` (here the intercept and the two chances) untouched."""
    d = len(xs[0])
    out = []
    for j in range(d):
        if j < keep:
            out.append((0.0, 1.0))
            continue
        col = [x[j] for x in xs]
        mu = sum(col) / len(col)
        sd = math.sqrt(sum((v - mu) ** 2 for v in col) / len(col)) or 1.0
        out.append((mu, sd))
    return out


def _scaled(x: list, sc: list) -> list:
    return [(v - mu) / sd for v, (mu, sd) in zip(x, sc)]


def fit(rs: list, penalty: float = PENALTY, iters: int = 25, monotone: tuple = MONOTONE, keep: int = 3,
        start: list | None = None, label: str = "won") -> dict:
    """Penalised logistic regression by Newton's method, the ``monotone`` coefficients (MONOTONE) held at zero or
    above (a negative one is fixed at zero and the rest refitted); the first ``keep`` columns are not standardised.
    ``label`` is each row's outcome key. ``{"b": [...], "scale": [...], "n"}``. engine/closeread fits its own with it."""
    xs = [r["x"] for r in rs]
    sc = scaler(xs, keep)
    zs = [_scaled(x, sc) for x in xs]
    ys = [1.0 if r[label] else 0.0 for r in rs]
    d, n = len(zs[0]), len(zs)
    fixed: set = set()
    if start is not None:
        b = list(start)
    else:
        b = [0.0] * d
        b[1] = 1.0                                           # start at our chance as it is
    for _round in range(len(monotone) + 1):
        for _ in range(iters):
            g = [0.0] * d
            h = [[0.0] * d for _ in range(d)]
            for z, y in zip(zs, ys):
                eta = sum(bj * zj for bj, zj in zip(b, z))
                p = 1.0 / (1.0 + math.exp(-max(min(eta, 30.0), -30.0)))
                w = p * (1 - p)
                for i in range(d):
                    g[i] += (p - y) * z[i]
                    zi = z[i] * w
                    for j in range(i, d):
                        h[i][j] += zi * z[j]
            for i in range(d):
                for j in range(i):
                    h[i][j] = h[j][i]
                if i:
                    g[i] += penalty * b[i]
                    h[i][i] += penalty
            for i in fixed:                                  # a held coefficient: its row says stay at zero
                h[i] = [0.0] * d
                h[i][i] = 1.0
                g[i] = b[i]
                for j in range(d):
                    if j != i:
                        h[j][i] = 0.0
            step = _solve(h, g)
            b = [bj - sj for bj, sj in zip(b, step)]
            if max(abs(s) for s in step) < 1e-7:
                break
        neg = [i for i in monotone if i not in fixed and b[i] < 0]
        if not neg:
            break
        for i in neg:
            fixed.add(i)
            b[i] = 0.0
    return {"b": b, "scale": sc, "n": n}


def chance(model: dict, x: list) -> float:
    z = _scaled(x, model["scale"])
    eta = sum(bj * zj for bj, zj in zip(model["b"], z))
    return 1.0 / (1.0 + math.exp(-max(min(eta, 30.0), -30.0)))


def _units(rs: list, p_of) -> tuple:
    """(picks kept, units won at a unit each) where the chance clears the posted price's break-even."""
    kept = won = 0
    for r in rs:
        be = _implied(r.get("odds"))
        if be is None or p_of(r) <= be:
            continue
        kept += 1
        o = float(r["odds"])
        won += (100.0 / -o if o < 0 else o / 100.0) if r["won"] else -1.0
    return kept, won


def judge(rs: list, model: dict) -> dict:
    if not rs:
        return {"n": 0}
    diffs = [loss(chance(model, r["x"]), r["won"]) - loss(r["ours"], r["won"]) for r in rs]
    n = len(diffs)
    d = sum(diffs) / n
    sd = math.sqrt(sum((x - d) ** 2 for x in diffs) / (n - 1)) if n > 1 else 0.0
    return {"n": n, "ours": sum(loss(r["ours"], r["won"]) for r in rs) / n,
            "learner": sum(loss(chance(model, r["x"]), r["won"]) for r in rs) / n,
            "diff": d, "ci": Z95 * sd / math.sqrt(n) if n > 1 else None,
            "units_ours": _units(rs, lambda r: r["ours"]), "units_learner": _units(rs, lambda r: chance(model, r["x"]))}


def verdict(j: dict) -> tuple:
    n = j.get("n") or 0
    if n < FORWARD_N:
        return "waiting", f"waiting ({n:,} of {FORWARD_N:,})"
    if j["ci"] is not None and j["diff"] + j["ci"] < 0 and j["units_learner"][1] >= j["units_ours"][1]:
        return "pass", f"pass ({n:,}): shipping its coefficients is the owner's call, shadow first"
    return "fail", f"fail ({n:,})"


def _line(j: dict) -> str:
    if not j.get("n"):
        return "no picks"
    ci = j.get("ci")
    (ko, uo), (kl, ul) = j["units_ours"], j["units_learner"]
    return (f"n {j['n']:,}: ours {j['ours']:.4f} · learner {j['learner']:.4f} (less ours {j['diff']:+.4f}"
            + (f" ±{ci:.4f}" if ci is not None else "") + f") · above break-even: ours {ko:,} picks {uo:+.1f}u, "
            f"learner {kl:,} picks {ul:+.1f}u")


def _coefs(model: dict) -> str:
    return ", ".join(f"{name} {b:+.3f}" for name, b in zip(NAMES, model["b"]))


def report(conn) -> list:
    every = rows(conn)
    out = [f"RESIDUAL (H12's first half, registered {REGISTERED}): a penalised logistic learner per league on what our "
           "chance misses (our chance, the market's fair, the projection's distance past the line, the posted price, "
           f"the side), the two chances held to weights of zero or above; fitted on settled picks before {REGISTERED}, "
           "judged on those since. Mean log-loss per pick, lower is better; ±: 95%. Units: the picks each chance puts "
           "above the posted price's break-even, a unit each. Nothing on the site changes."]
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
        lines.append(f"    coefficients (n {model['n']:,}): {_coefs(model)}")
        cut = hist[len(hist) // 2]["day"]
        early, later = [r for r in hist if r["day"] < cut], [r for r in hist if r["day"] >= cut]
        if len(early) >= MIN_FIT and later:
            lines.append(f"    history's later half (from {cut}, fitted on the earlier): " + _line(judge(later, fit(early))))
        if fwd:
            lines.append("    forward: " + _line(judge(fwd, model)))
    out.append(f"  THE TEST (per league at {FORWARD_N:,} decided forward picks: log-loss below ours with its interval "
               f"clear of zero, and no fewer units above break-even): {states['pass']} passed, {states['fail']} "
               f"failed, {states['waiting']} waiting")
    out += lines
    if not lines:
        out.append(f"  no league has {MIN_FIT:,} settled picks with our chance")
    return out
