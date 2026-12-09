"""H20 (docs/AUDIT_2026-12_PLAN.md, registered 9 December 2026): a pick whose game's likeliest script is a losing one
for it lands further below our chance than the rest, so it is the weak pick the brief names.

The brief's section 9.1: "How this loses ... doubles as a filter: a pick whose losing path is the game's most likely
script is a weak pick." From 9 December every Sim Game marks each of the board's picks on its game
(engine/losepaths): `against_likeliest`, whether the pick loses more often than its own average in the script the
games played came up in most. The graded sims keep the mark beside the pick's result, our chance and its price
(engine/simrecord.grade_game).

THE TEST, registered before any mark was graded: every league's graded sim picks with the mark, pooled, forward
(only games graded from 9 December carry it). Each side's landed less what we said (our chance), and the marked side's
less the unmarked side's with its 95% interval; the price's own chance beside them where the pick kept its odds.
It holds when the marked picks land below the unmarked ones by an interval clear of zero at MIN_MARKED marked picks;
then the filter runs in shadow first (a marked pick drops a tier on the one board, read beside it), and the switch is
the owner's call. Under MIN_MARKED it says "not proven yet". Read-only; `python3 homecheck.py losepaths` on the box,
over the kept sims. Standard library only.
"""
from __future__ import annotations

import math

REGISTERED = "2026-12-09"
MIN_MARKED = 300
LEAGUES = ("nfl", "cfb", "nba", "cbb", "wnba", "nhl")
Z95 = 1.96


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if v != v else v


def _implied(odds) -> float | None:
    o = _num(odds)
    if not o:
        return None
    return 100.0 / (o + 100.0) if o > 0 else -o / (100.0 - o)


def picks(rows: list) -> list:
    """The graded picks that carry the mark and a won or lost result: ``{marked, won, ours, price}``."""
    out = []
    for r in rows or []:
        for p in r.get("props") or []:
            mark = p.get("against_likeliest")
            res = _num(p.get("result"))
            ours = _num(p.get("hit_prob"))
            if mark is None or res not in (0.0, 1.0) or ours is None:
                continue
            out.append({"marked": bool(mark), "won": res, "ours": ours, "price": _implied(p.get("odds"))})
    return out


def side(ps: list) -> dict:
    n = len(ps)
    if not n:
        return {"n": 0}
    gaps = [p["won"] - p["ours"] for p in ps]
    mean = sum(gaps) / n
    var = sum((g - mean) ** 2 for g in gaps) / (n - 1) if n > 1 else 0.0
    priced = [p for p in ps if p["price"] is not None]
    return {"n": n, "won": sum(p["won"] for p in ps) / n, "ours": sum(p["ours"] for p in ps) / n, "gap": mean,
            "var": var, "price": sum(p["price"] for p in priced) / len(priced) if priced else None,
            "priced": len(priced)}


def judge(ps: list) -> dict:
    m = side([p for p in ps if p["marked"]])
    u = side([p for p in ps if not p["marked"]])
    out = {"marked": m, "unmarked": u}
    if m["n"] > 1 and u["n"] > 1:
        d = m["gap"] - u["gap"]
        se = math.sqrt(m["var"] / m["n"] + u["var"] / u["n"])
        out["diff"] = d
        out["ci"] = (d - Z95 * se, d + Z95 * se)
    return out


def verdict(j: dict) -> str:
    n = j["marked"]["n"]
    if n < MIN_MARKED:
        return f"not proven yet: {n} marked picks graded, under {MIN_MARKED}"
    ci = j.get("ci")
    if ci and ci[1] < 0:
        return ("holds: a pick whose game's likeliest script loses it lands further below our chance than the rest; "
                "run the filter in shadow first (a marked pick a tier down on the one board), the switch the owner's")
    return "no: the marked picks land no further below our chance than the rest; the mark stays a note on the page"


def _pct(x) -> str:
    return "n/a" if x is None else f"{100.0 * x:.1f}%"


def report(where, leagues=LEAGUES) -> list:
    from . import simrecord
    out = [f"LOSE PATHS (H20, registered {REGISTERED}): every league's graded sim picks marked as losing more often "
           "than their own average in their game's likeliest script, against the rest: what landed less what we said. "
           "Nothing on the site changes."]
    pooled = []
    for lg in leagues:
        try:
            ps = picks(simrecord.rows(where, lg))
        except Exception as exc:                             # noqa: BLE001
            out.append(f"  {lg}: not read ({type(exc).__name__}: {exc})")
            continue
        pooled += ps
        if ps:
            j = judge(ps)
            out.append(f"  {lg}: marked {j['marked']['n']}, the rest {j['unmarked']['n']} (description only)")
    if not pooled:
        return out + ["  no graded sim pick carries the mark yet (games graded from 9 December do)",
                      f"  THE TEST: not proven yet: 0 marked picks graded, under {MIN_MARKED}"]
    j = judge(pooled)
    for name in ("marked", "unmarked"):
        s = j[name]
        if s["n"]:
            out.append(f"  {name}: n {s['n']:,} · landed {_pct(s['won'])} · we said {_pct(s['ours'])} · the price "
                       f"{_pct(s['price'])} ({s['priced']:,} priced) · landed less said {100.0 * s['gap']:+.1f} pts")
    if "diff" in j:
        out.append(f"  marked less the rest: {100.0 * j['diff']:+.1f} pts ({100.0 * j['ci'][0]:+.1f} to "
                   f"{100.0 * j['ci'][1]:+.1f})")
    out.append(f"  THE TEST: {verdict(j)}")
    return out
