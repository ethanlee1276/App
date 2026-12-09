"""H13's first half (docs/AUDIT_2026-12_PLAN.md, registered 9 December 2026): the Sim Game's own chance at a pick's
line, read off the pre-game sim kept for its game, against ours.

Method 3 of docs/METHODS_2026-12.md: P(over) = the sum over scripts of P(over | script) × P(script), the scripts from
the sims. A Sim Game plays the game ten thousand times, each with a script of its own (a blowout, a close game, a
shootout), so the share of its games in which a player clears his line IS that sum: the script-conditional chance.
The board's projection prices one script, the expected one. The pre-game file (engine/simrecord.save_pregame) keeps
each player's p10, p50 and p90 per stat (``lines``); the chance at the pick's line is read off those three by straight
lines between them (`sim_chance`), coarse in the tails beyond p10 and p90, and said so. The signals read
(engine/simsignature, H5) asks only which side of the line the sim's median falls; this asks how far.

THE TEST, as registered: per league and group, the weight on our chance against the sim's (0 to 1 in twentieths)
with the lowest log-loss on the settled picks before REGISTERED, and the better single source of the two, both chosen
on those rows; from REGISTERED on nothing is refitted. A group is read at FORWARD_N decided forward picks: it passes
when the stack's mean log-loss is below the better single source's, the paired difference's 95% interval clear of
zero. The hypothesis is the script-moved group (SCRIPT_MARKETS: football's rushing, receiving and passing volume;
basketball's counting stats, which ride a starter's minutes; hockey's shots, points and saves); every other market is
the control, printed the same way. The market's fair at pick time and the close are printed beside, the bars nothing
here has to clear yet. History's later half, judged with a weight fitted on its earlier half, is description only.

Nothing a reader sees changes: no pick, no chance, no tier. Read-only (every query is a SELECT; the sims are read,
never written); `python3 homecheck.py scripts` prints it on the box. Standard library only.
"""
from __future__ import annotations

import math

from .blendread import GRID, Z95, _clip, loss, side_fair

#: The day H13's first half was written down: picks for this day on are the forward test.
REGISTERED = "2026-12-09"
#: Decided forward picks a group needs before its verdict.
FORWARD_N = 300
#: History picks a group needs before a weight is fitted for it.
MIN_FIT = 100
#: The markets a game's script moves, by league: the hypothesis's group. Every other market is the control.
FOOTBALL = frozenset({"rush_yds", "rec_yds", "receptions", "rush_rec_yds", "pass_yds", "pass_att", "pass_cmp",
                      "pass_rush_yds", "rush_att"})
HOOPS = frozenset({"pts", "reb", "ast", "pra", "pts_reb", "pts_ast", "reb_ast", "fg3m"})
SCRIPT_MARKETS = {"nfl": FOOTBALL, "cfb": FOOTBALL, "nba": HOOPS, "wnba": HOOPS, "cbb": HOOPS,
                  "nhl": frozenset({"sog", "points", "assists", "saves"})}
#: A sim's chance is kept off the ends: three quantiles say nothing past the tails.
SIM_LO, SIM_HI = 0.02, 0.98


def group(sport: str, market: str) -> str:
    """"script" for a market the game's script moves in its league (SCRIPT_MARKETS), "other" for the control."""
    return "script" if str(market or "") in SCRIPT_MARKETS.get(str(sport or "").lower(), ()) else "other"


def _num(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if v != v else v


def sim_cdf(q: dict, x: float) -> float | None:
    """The sim's share of games at or under ``x``, read off its p10, p50 and p90 by straight lines between them
    (F(p10) = .10, F(p50) = .50, F(p90) = .90), carried past the ends at the nearest segment's slope and kept inside
    SIM_LO..SIM_HI. A range with no width (p10 = p90: the same number nearly every game) is a step there. None where a
    quantile is missing or out of order."""
    a, b, c = (_num((q or {}).get(k)) for k in ("p10", "p50", "p90"))
    if a is None or b is None or c is None or not a <= b <= c:
        return None
    if c == a:                                               # a point: under it, almost never; over it, almost always
        return SIM_LO if x < a else SIM_HI if x > a else 0.5
    if x < a:
        s = 0.4 / (b - a) if b > a else 0.8 / (c - a)
        f = 0.10 - (a - x) * s
    elif x <= b:
        f = 0.10 + 0.40 * (x - a) / (b - a) if b > a else 0.30
    elif x <= c:
        f = 0.50 + 0.40 * (x - b) / (c - b) if c > b else 0.70
    else:
        s = 0.4 / (c - b) if c > b else 0.8 / (c - a)
        f = 0.90 + (x - c) * s
    return min(max(f, SIM_LO), SIM_HI)


def sim_chance(q: dict, line, side) -> float | None:
    """The sim's chance of the pick's side at its line: the share over it for an over, at or under it for an under."""
    ln = _num(line)
    if ln is None:
        return None
    f = sim_cdf(q, ln)
    if f is None:
        return None
    return min(max(1.0 - f if str(side or "").upper() == "OVER" else f, SIM_LO), SIM_HI)


def rows(conn, sims) -> list:
    """Every decided over/under prop pick of the signals read's products (simsignature.CATEGORIES) whose game's sim is
    kept with the player's range: ``{key, sport, market, day, won, ours, sim, fair, close}``, ``key`` (league, group)."""
    from .ledger import day_expr
    from .simsignature import CATEGORIES, SPORTS, sim_lines
    cols = {r[1] for r in conn.execute("PRAGMA table_info(bets)")}
    want = ["sport", "status", "side", "line", "hit_prob", "fair_consensus", "closing_fair", "market", "player", "team"]
    sel = ", ".join(c if c in cols else f"NULL AS {c}" for c in want)
    cur = conn.execute(f"SELECT {sel}, {day_expr()} AS day FROM bets WHERE status IN ('won','lost') "
                       f"AND category IN ({','.join('?' * len(CATEGORIES))}) AND upper(side) IN ('OVER','UNDER')",
                       CATEGORIES)
    names = [d[0] for d in cur.description]
    out = []
    for row in cur.fetchall():
        r = dict(zip(names, tuple(row)))
        sport = str(r.get("sport") or "").lower()
        ours = _clip(r.get("hit_prob"))
        if sport not in SPORTS or ours is None:
            continue
        day = str(r.get("day") or "")[:10]
        sim = sims.find(sport, day, r.get("team"))
        q = sim_lines(sim, r.get("player"), str(r.get("market") or "")) if sim else None
        p = sim_chance(q, r.get("line"), r.get("side")) if q else None
        if p is None:
            continue
        market = str(r.get("market") or "")
        out.append({"key": (sport, group(sport, market)), "sport": sport, "market": market, "day": day,
                    "won": r.get("status") == "won", "ours": ours, "sim": p,
                    "fair": side_fair(r.get("fair_consensus"), r.get("side")), "close": _clip(r.get("closing_fair"))})
    return out


def stack(r: dict, w: float) -> float:
    return w * r["ours"] + (1.0 - w) * r["sim"]


def mean_loss(rs: list, chance) -> float | None:
    return sum(loss(chance(r), r["won"]) for r in rs) / len(rs) if rs else None


def fit(rs: list) -> tuple:
    """``(weight on our chance, the better single source: "ours" or "sim")``, both chosen on ``rs``."""
    best_w = min(GRID, key=lambda w: (mean_loss(rs, lambda r: stack(r, w)), abs(w - 0.5)))
    single = "ours" if mean_loss(rs, lambda r: r["ours"]) <= mean_loss(rs, lambda r: r["sim"]) else "sim"
    return best_w, single


def judge(rs: list, w: float, single: str) -> dict:
    """Mean log-loss on ``rs`` of ours, the sim's, the stack at ``w``, the fair's and the close (each on the rows that
    have it), and the stack less the better single source as a paired mean with its 95% interval."""
    if not rs:
        return {"n": 0}
    diffs = [loss(stack(r, w), r["won"]) - loss(r[single], r["won"]) for r in rs]
    n = len(diffs)
    d = sum(diffs) / n
    sd = math.sqrt(sum((x - d) ** 2 for x in diffs) / (n - 1)) if n > 1 else 0.0
    faired = [r for r in rs if r.get("fair") is not None]
    closed = [r for r in rs if r.get("close") is not None]
    return {"n": n, "ours": mean_loss(rs, lambda r: r["ours"]), "sim": mean_loss(rs, lambda r: r["sim"]),
            "stack": mean_loss(rs, lambda r: stack(r, w)), "diff": d, "ci": Z95 * sd / math.sqrt(n) if n > 1 else None,
            "fair": mean_loss(faired, lambda r: r["fair"]), "n_fair": len(faired),
            "close": mean_loss(closed, lambda r: r["close"]), "n_close": len(closed)}


def verdict(j: dict) -> tuple:
    """``(state, words)`` for a group's forward picks: ``"waiting"``, ``"pass"`` or ``"fail"``."""
    n = j.get("n") or 0
    if n < FORWARD_N:
        return "waiting", f"waiting ({n:,} of {FORWARD_N:,})"
    if j["ci"] is not None and j["diff"] + j["ci"] < 0:
        return "pass", f"pass ({n:,}): adopting the weight is the owner's call, shadow first"
    return "fail", f"fail ({n:,}): the stack is not clear of the better single source"


def _ll(x) -> str:
    return "—" if x is None else f"{x:.4f}"


def _line(j: dict, w: float, single: str) -> str:
    if not j.get("n"):
        return "no picks"
    ci = j.get("ci")
    diff = f"{j['diff']:+.4f}" + (f" ±{ci:.4f}" if ci is not None else "")
    beside = "".join(f" · {k} {_ll(j[k])} (n {j['n_' + k]:,})" for k in ("fair", "close") if j.get("n_" + k))
    return (f"n {j['n']:,}: ours {_ll(j['ours'])} · sim {_ll(j['sim'])} · stack {_ll(j['stack'])} "
            f"(w {w:.2f}; less {single} {diff}){beside}")


def _by(rs: list, key) -> dict:
    out: dict = {}
    for r in rs:
        out.setdefault(key(r), []).append(r)
    return out


def report(conn, where=None) -> list:
    from .simsignature import Sims
    every = rows(conn, Sims(where))
    hist = [r for r in every if r["day"] < REGISTERED]
    fwd = [r for r in every if r["day"] >= REGISTERED]
    out = [f"SCRIPTS (H13's first half, registered {REGISTERED}): the Sim Game's own chance at each pick's line (its "
           "share of games over or under it, every script in, read off the kept p10/p50/p90) against ours, stacked "
           f"per league and group (w on ours, 1 - w on the sim's), fitted on settled picks before {REGISTERED} and "
           "judged on the picks since. The script-moved markets are the hypothesis, the rest the control. Mean "
           "log-loss per pick, lower is better; ±: 95%. Nothing on the site changes.",
           f"  {len(every):,} decided over/under picks with their game's sim and the player's range kept "
           f"({len(hist):,} before {REGISTERED}, {len(fwd):,} since)."]
    hb, fb = _by(hist, lambda r: r["key"]), _by(fwd, lambda r: r["key"])
    states: dict = {"pass": 0, "fail": 0, "waiting": 0}
    lines = []
    for key in sorted(hb, key=lambda k: (k[1] != "script", -len(hb[k]), k)):
        if len(hb[key]) < MIN_FIT:
            continue
        w, single = fit(hb[key])
        state, words = verdict(judge(fb.get(key, []), w, single))
        if key[1] == "script":
            states[state] += 1
        lines.append(f"  {key[0]} {key[1]}: w {w:.2f}, better single {single} · forward {words}")
        lines.append("    history: " + _line(judge(hb[key], w, single), w, single))
        if fb.get(key):
            lines.append("    forward: " + _line(judge(fb[key], w, single), w, single))
    out.append(f"  THE TEST (each league's script-moved group at {FORWARD_N:,} decided forward picks, the stack below "
               f"the better single source with its interval clear of zero): {states['pass']} passed, "
               f"{states['fail']} failed, {states['waiting']} waiting")
    if lines:
        out.append(f"== by league and group (a weight needs {MIN_FIT:,} history picks)")
        out += lines
    # Each market's history beside its group's weight: where the sim's chance helps and where it hurts.
    detail = []
    for (sport, market), part in sorted(_by(hist, lambda r: (r["sport"], r["market"])).items(),
                                        key=lambda kv: (-len(kv[1]), kv[0])):
        if len(part) < 30 or len(hb.get((sport, group(sport, market)), [])) < MIN_FIT:
            continue
        w, single = fit(hb[(sport, group(sport, market))])
        detail.append(f"  {sport} {market} ({group(sport, market)}): " + _line(judge(part, w, single), w, single))
    if detail:
        out.append("== by market, history, at its group's weight (description)")
        out += detail[:40]
    if hist:
        hist.sort(key=lambda r: r["day"])
        cut = hist[len(hist) // 2]["day"]
        eb = _by([r for r in hist if r["day"] < cut], lambda r: r["key"])
        lb = _by([r for r in hist if r["day"] >= cut], lambda r: r["key"])
        desc = []
        for key in sorted(lb, key=lambda k: (k[1] != "script", -len(lb[k]), k)):
            if len(eb.get(key, [])) < MIN_FIT or len(lb[key]) < 30:
                continue
            w, single = fit(eb[key])
            desc.append(f"  {key[0]} {key[1]}: " + _line(judge(lb[key], w, single), w, single))
        if desc:
            out.append(f"== history's later half, {cut} to the day before {REGISTERED}, its weight fitted on the "
                       "earlier half (description, not the test)")
            out += desc
    if not every:
        out.append("  no decided over/under pick has its game's sim kept with the player's range")
    return out
