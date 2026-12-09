"""H19 (docs/AUDIT_2026-12_PLAN.md, registered 9 December 2026): the Long Shots' picks claim more than they land, so
one haircut per sport and market, fitted on the picks before each one, prices them better, and the picks that still
clear the bar after it do better than the ones it would drop.

What the public record said on 9 December: the NBA's first-basket picks said 11.2% on average and landed 5.7% over
261 (15 won), the price saying 8.6% (-8.50u at a tenth of a unit each); MLB's home runs said 19.8% and landed 14.7%
over 395 (-5.07u); the NFL's first touchdowns are up (+3.66u). The first-basket model was measured calibrated over
EVERY candidate (engine/firstbasket, docs/NBA_LAB.md), and its picks are the candidates our chance puts furthest above
the price: selecting on our number less the market's selects for our errors, the trap engine/selectionfit names and
fits for the main board's picks, which the Long Shots never pass through (its categories are "main" and "paper"). The
double-doubles (engine/nbadoubles, 7 December) pull toward the market's chance already.

THE TEST, registered before any run, on the journal's settled Long Shots (category "longshot"), per sport and
market, in the order they were journaled:
  * claimed (our chance), landed, and the price's chance (its odds, margin in), landed against claimed in standard
    errors;
  * walk-forward from the BURN-th pick: each pick's haircut is selectionfit's one log-odds shift fitted (by Brier, on
    its grid) on the picks of the days before its own only; the scored picks' log loss and Brier with it and without;
  * the scored picks whose haircut chance still clears the bar (MIN_EV at their own price), their units against the
    dropped ones', as description: on a few hundred long shots the units are mostly noise, so they judge nothing.
It holds for a market when the haircut lowers the scored picks' log loss by Z standard errors or more, pick by pick
(paired); with fewer than MIN_HITS wins among the scored picks it says "not proven yet". Only a hold moves a pick: the
haircut would then run in the Long Shots' pricing, shadowed first, and the kept count says how many picks a night
would be left. Read-only (every query is a SELECT);
`python3 homecheck.py longshots` prints it on the box, on the bet journal. Standard library only.
"""
from __future__ import annotations

import math

from .selectionfit import shift_prob

REGISTERED = "2026-12-09"
BURN = 60
MIN_N = 60
MIN_HITS = 10
#: The paired log-loss improvement a hold needs, in standard errors.
Z = 2.0
#: The Long Shots' own bar (engine/firsttd and engine/nbadoubles MIN_EV): our chance 10% above the price's return.
MIN_EV = 0.10
#: selectionfit's grid, searched coarse then fine: -1.20 to +1.20 in log-odds.
SPAN = 1.20


def _decimal(odds: int) -> float:
    o = float(odds)
    return 1.0 + o / 100.0 if o > 0 else 1.0 + 100.0 / abs(o)


def rows(conn) -> list:
    """The settled Long Shots in journal order: ``{sport, market, day, p, odds, won, units, stake}``."""
    have = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "bets" not in have:
        return []
    out = []
    for sport, market, day, p, odds, status, pnl, stake in conn.execute(
            "SELECT sport, market, COALESCE(game_day, date), hit_prob, odds, status, pnl_units, stake_units FROM bets "
            "WHERE category='longshot' AND status IN ('won','lost') AND hit_prob IS NOT NULL AND odds IS NOT NULL "
            "ORDER BY ts, rowid"):
        try:
            p, odds = float(p), int(odds)
        except (TypeError, ValueError):
            continue
        if not 0.0 < p < 1.0 or not odds:
            continue
        out.append({"sport": str(sport or "").lower(), "market": str(market or ""), "day": str(day or ""), "p": p,
                    "odds": odds, "won": status == "won", "units": float(pnl or 0.0), "stake": float(stake or 0.0)})
    return out


def _brier(pairs: list, s: float) -> float:
    return sum((shift_prob(p, s) - o) ** 2 for p, o in pairs) / len(pairs)


def fit(pairs: list) -> float:
    """The Brier-best log-odds shift on selectionfit's grid (-1.20 to +1.20 by 0.01), searched coarse then fine."""
    if not pairs:
        return 0.0
    coarse = min((round(-SPAN + 0.1 * i, 2) for i in range(25)), key=lambda s: _brier(pairs, s))
    fine = [round(coarse + 0.01 * i, 2) for i in range(-10, 11) if abs(coarse + 0.01 * i) <= SPAN + 1e-9]
    return min(fine, key=lambda s: _brier(pairs, s))


def walk(rs: list) -> list:
    """Each pick's haircut from the picks of the days before its own: ``[(row, shift or None)]``, None before BURN."""
    out, seen, fitted = [], [], {}
    for r in rs:
        before = [(x["p"], 1.0 if x["won"] else 0.0) for x in seen if x["day"] < r["day"]]
        if len(before) < BURN:
            out.append((r, None))
        else:
            key = (r["day"], len(before))
            if key not in fitted:
                fitted[key] = fit(before)
            out.append((r, fitted[key]))
        seen.append(r)
    return out


def _ll(p: float, won: bool) -> float:
    p = min(max(p, 1e-6), 1.0 - 1e-6)
    return -math.log(p if won else 1.0 - p)


def judge(rs: list) -> dict:
    n = len(rs)
    wins = sum(r["won"] for r in rs)
    said = sum(r["p"] for r in rs)
    var = sum(r["p"] * (1.0 - r["p"]) for r in rs)
    out = {"n": n, "won": wins, "said": said / n, "landed": wins / n,
           "price": sum(1.0 / _decimal(r["odds"]) for r in rs) / n, "units": sum(r["units"] for r in rs),
           "z": (wins - said) / math.sqrt(var) if var else 0.0}
    scored = [(r, s) for r, s in walk(rs) if s is not None]
    out["scored"] = len(scored)
    if not scored:
        return out
    hits = sum(r["won"] for r, _ in scored)
    gain = [_ll(r["p"], r["won"]) - _ll(shift_prob(r["p"], s), r["won"]) for r, s in scored]
    mg = sum(gain) / len(gain)
    sd = math.sqrt(sum((g - mg) ** 2 for g in gain) / (len(gain) - 1)) if len(gain) > 1 else 0.0
    clears = [shift_prob(r["p"], s) * _decimal(r["odds"]) - 1.0 >= MIN_EV for r, s in scored]
    kept = [x for x, c in zip(scored, clears) if c]
    gone = [x for x, c in zip(scored, clears) if not c]
    roi = lambda xs: (sum(r["units"] for r, _ in xs) / sum(r["stake"] for r, _ in xs)  # noqa: E731
                      if xs and sum(r["stake"] for r, _ in xs) else None)
    out.update({
        "hits": hits, "shift": scored[-1][1], "z_gain": mg / (sd / math.sqrt(len(gain))) if sd else 0.0,
        "ll_raw": sum(_ll(r["p"], r["won"]) for r, _ in scored) / len(scored),
        "ll_cut": sum(_ll(shift_prob(r["p"], s), r["won"]) for r, s in scored) / len(scored),
        "brier_raw": sum((r["p"] - r["won"]) ** 2 for r, _ in scored) / len(scored),
        "brier_cut": sum((shift_prob(r["p"], s) - r["won"]) ** 2 for r, s in scored) / len(scored),
        "kept": len(kept), "kept_units": sum(r["units"] for r, _ in kept), "kept_roi": roi(kept),
        "all_units": sum(r["units"] for r, _ in scored), "all_roi": roi(scored),
        "gone_units": sum(r["units"] for r, _ in gone)})
    return out


def verdict(j: dict) -> str:
    if not j.get("scored"):
        return f"not proven yet: under {BURN} picks before any could be scored"
    if j["hits"] < MIN_HITS:
        return f"not proven yet: {j['hits']} won among the {j['scored']} scored picks, under {MIN_HITS}"
    if j["ll_cut"] < j["ll_raw"] and j["z_gain"] >= Z:
        return (f"holds: our claim is too high, and the haircut fitted on the nights before prices these picks better "
                f"({j['z_gain']:.1f} se); run it in the Long Shots' pricing, shadowed first, {j['kept']} of "
                f"{j['scored']} scored picks still clearing the bar")
    return f"no: the haircut does not price these picks better beyond noise ({j['z_gain']:+.1f} se)"


def _pct(x) -> str:
    return "n/a" if x is None else f"{100.0 * x:.1f}%"


def report(conn) -> list:
    out = [f"LONG SHOTS (H19, registered {REGISTERED}): each sport's and market's settled Long Shots, what we said "
           "against what landed and the price, then one haircut per pick fitted on the days before it only (from pick "
           f"{BURN + 1}), and the picks still clearing the bar after it against all. Nothing on the site changes."]
    groups: dict = {}
    for r in rows(conn):
        groups.setdefault((r["sport"], r["market"]), []).append(r)
    if not groups:
        return out + ["  no settled Long Shots in the journal"]
    for (sport, market), rs in sorted(groups.items(), key=lambda kv: sum(r["units"] for r in kv[1])):
        j = judge(rs)
        out.append(f"  {sport} {market}: n {j['n']:,} · won {j['won']:,} · we said {_pct(j['said'])} · landed "
                   f"{_pct(j['landed'])} · the price {_pct(j['price'])} · landed against said {j['z']:+.1f} se · "
                   f"{j['units']:+.2f}u")
        if len(rs) < MIN_N:
            out.append(f"  {sport} {market}: under {MIN_N} settled, not read further")
            continue
        if j.get("scored"):
            out.append(f"  {sport} {market} walk-forward: scored {j['scored']:,}, {j['hits']} won · log loss "
                       f"{j['ll_raw']:.4f} -> {j['ll_cut']:.4f} ({j['z_gain']:+.1f} se, pick by pick) · Brier "
                       f"{j['brier_raw']:.4f} -> {j['brier_cut']:.4f} · the haircut now {j['shift']:+.2f} in log-odds")
            out.append(f"  {sport} {market} description, judging nothing (units on long shots this few are mostly "
                       f"noise): still clearing the bar after the haircut {j['kept']} picks {j['kept_units']:+.2f}u "
                       f"(ROI {_pct(j['kept_roi'])}); dropped {j['scored'] - j['kept']} {j['gone_units']:+.2f}u; all "
                       f"{j['all_units']:+.2f}u ({_pct(j['all_roi'])})")
        out.append(f"  {sport} {market} THE TEST: {verdict(j)}")
    return out
