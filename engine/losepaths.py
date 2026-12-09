"""How this loses (docs/IDEAS.md idea 1; the audit's section 9.1, 9 December 2026): the game scripts each pick loses
in, read off the games a sim already played.

The brief: "Show the sim's two likeliest losing paths and how often each happens ('loses if Seattle leads by 14+ at
half, about 1 in 5 sims')." A script is a game's shape from its own scores: who leads at the half (after the first
period in hockey) and by how much, and whether the final goes over or under the market's total.

WHICH PATHS. Ranked by the losses each script costs the pick beyond its own average, share x (its loss rate in the
script less its loss rate overall), not by the plain count of losses: the plain count put the game's commonest script
first for nearly every pick (the first run, 9 December: 27.5% of the test game's games were one script, and four
picks of four named it), which says only that the commonest thing happens most. Each path says how often its script
happens (about 1 in N games) and how often the pick loses in it. Counted off the same games as the pick's own share
(each engine's `prop_shares`), so nothing is priced and no simulated number moves.

The filter the brief names ("a pick whose losing path is the game's most likely script is a weak pick") is a
hypothesis of its own: each pick carries `against_likeliest`, whether it loses more often than its average in the
game's likeliest script, so the kept sims can measure it (docs/AUDIT_2026-12_PLAN.md H20); nothing reads it to choose
a pick until that measurement holds.

Standard library only.
"""
from __future__ import annotations

#: A script is named only when it comes up in at least this share of the games played.
MIN_SHARE = 0.03
#: Paths shown a pick.
PATHS = 2


def _line(total) -> float | None:
    try:
        t = float(total)
    except (TypeError, ValueError):
        return None
    return t if t > 0 else None


def label(away, home, mid, codes, big: int, when: str, total=None) -> dict | None:
    """Each game's script: ``{"of": bytearray (a script's index a game), "words": [its words by index], "count":
    [its games]}``. ``away``/``home`` the finals, ``mid`` (away's, home's) at the half or the period ``when`` names;
    ``codes`` (away, home); ``big`` the lead called big; ``total`` the market's (the games' own median when none)."""
    n = len(home)
    if not n or not mid or len(mid[0]) != n or len(mid[1]) != n:
        return None
    a_code, h_code = codes
    line = _line(total)
    if line is None:
        tots = sorted(away[i] + home[i] for i in range(n))
        line = tots[n // 2] + 0.5
    up = "1" if big == 2 else f"up to {big - 1}"
    lead = [f"{a_code} lead by {big}+ {when}", f"{a_code} lead by {up} {when}", f"level {when}",
            f"{h_code} lead by {up} {when}", f"{h_code} lead by {big}+ {when}"]
    shown = f"{line:g}"
    words = [f"{w}, total {'over' if t else 'under'} {shown}" for w in lead for t in (0, 1)]
    of = bytearray(n)
    count = [0] * len(words)
    for i in range(n):
        m = mid[1][i] - mid[0][i]
        b = 0 if m <= -big else 1 if m < 0 else 2 if m == 0 else 3 if m < big else 4
        k = b * 2 + (1 if away[i] + home[i] > line else 0)
        of[i] = k
        count[k] += 1
    return {"of": of, "words": words, "count": count}


def likeliest(scripts: dict | None) -> dict | None:
    """The game's likeliest script: ``{"how", "share"}``."""
    if not scripts:
        return None
    n = sum(scripts["count"])
    k = max(range(len(scripts["count"])), key=lambda j: scripts["count"][j])
    return {"how": scripts["words"][k], "share": round(scripts["count"][k] / n, 4)} if n else None


def paths(outcome, scripts: dict | None) -> dict:
    """A pick's losing paths from its verdict a game (1 came in, 0 missed, 2 pushed): ``{"loses": [{"how", "share",
    "rate"}], "against_likeliest": bool}``; ``share`` how often the script comes up, ``rate`` how often the pick loses
    in it. The scripts costing it the most losses beyond its average first, each at least MIN_SHARE of the games and
    losing more often than the pick does overall; empty where there is no script or no loss."""
    if not scripts or outcome is None or len(outcome) != len(scripts["of"]):
        return {}
    n = len(outcome)
    k_n = len(scripts["words"])
    lost = [0] * k_n
    of = scripts["of"]
    for i in range(n):
        if outcome[i] == 0:
            lost[of[i]] += 1
    total_lost = sum(lost)
    if not total_lost:
        return {}
    base = total_lost / n
    count = scripts["count"]
    cut = []
    for k in range(k_n):
        if count[k] < MIN_SHARE * n:
            continue
        rate = lost[k] / count[k]
        if rate > base:
            cut.append((count[k] / n * (rate - base), k, rate))
    cut.sort(reverse=True)
    top = max(range(k_n), key=lambda j: count[j])
    out = {"against_likeliest": bool(count[top]) and lost[top] / count[top] > base}
    if cut:
        out["loses"] = [{"how": scripts["words"][k], "share": round(count[k] / n, 4), "rate": round(rate, 4)}
                        for _, k, rate in cut[:PATHS]]
    return out


# ---- one-story tickets (the audit's section 5.7, 9 December 2026) ----------------------------------------------------
#: "Build tickets whose legs all win in the sim's most likely game script ('Lions lead early, Gibbs closes it out').
#: Grade them against tickets built the current way." Built from the game's priced props (both sides where a book
#: prices both), each leg's own chance across every game played between STORY_FLOOR and STORY_CEIL (no sure thing,
#: no long shot), one leg a player; the legs that come in most often in the likeliest script are joined into the two-
#: and three-leg tickets that come in together there most often. Kept in the sim and graded beside its posted tickets
#: (engine/simrecord); never shown, never priced (docs/AUDIT_2026-12_PLAN.md H21).
STORY_FLOOR = 0.50
STORY_CEIL = 0.85
STORY_TOP = (10, 8)
#: Markets read as yes or no: a book prices the yes alone, so no "under" leg is built from them.
YES_ONLY = ("anytime_td", "anytime_goal", "double_double", "triple_double", "first_td", "first_basket")
_FLIP = bytes([1, 0, 2] + list(range(3, 256)))


def story(outcomes_of, scripts: dict | None, legs) -> dict:
    """The game's one-story tickets: ``{"how", "share", "tickets": [{"n", "legs", "joint", "in_script", "apart"}]}``,
    or {} when there is no script or too few legs. ``outcomes_of(leg)`` is the engine's verdict a game for a leg with
    its side (1 in, 0 missed, 2 pushed), None where the game does not play it."""
    if not scripts or not legs:
        return {}
    of = scripts["of"]
    n = len(of)
    top = max(range(len(scripts["count"])), key=lambda j: scripts["count"][j])
    idx = [i for i in range(n) if of[i] == top]
    if not idx or not n:
        return {}
    cands = []
    for leg in legs:
        if not isinstance(leg, dict):
            continue
        over = outcomes_of(dict(leg, side="over"))
        if over is None or len(over) != n:
            continue
        sides = [("over", over)]
        if str(leg.get("market") or "") not in YES_ONLY:
            sides.append(("under", bytearray(over.translate(_FLIP))))
        for side, out in sides:
            won = out.count(1) / n
            if not STORY_FLOOR <= won <= STORY_CEIL:
                continue
            cands.append((sum(1 for i in idx if out[i] == 1) / len(idx), won, dict(leg, side=side), out))
    cands.sort(key=lambda c: (-c[0], -c[1]))
    tickets = []
    for size, keep in zip((2, 3), STORY_TOP):
        pool, seen = [], set()
        for c in cands:
            if c[2].get("player") in seen:
                continue
            seen.add(c[2].get("player"))
            pool.append(c)
            if len(pool) >= keep:
                break
        if len(pool) < size:
            continue
        best = None
        for combo in _combos(len(pool), size):
            outs = [pool[j][3] for j in combo]
            together = sum(1 for i in idx if all(o[i] == 1 for o in outs))
            if best is None or together > best[0]:
                best = (together, combo)
        together, combo = best
        outs = [pool[j][3] for j in combo]
        won = void = 0
        for i in range(n):
            got = [o[i] for o in outs]
            if 0 in got:
                continue
            if 1 in got:
                won += 1
            else:
                void += 1
        apart = 1.0
        for j in combo:
            apart *= pool[j][1]
        tickets.append({"n": size,
                        "legs": [{k: pool[j][2].get(k) for k in ("player", "team", "market", "side", "line")}
                                 for j in combo],
                        "joint": round(won / n, 4), "in_script": round(together / len(idx), 4),
                        "apart": round(apart, 4)})
    if not tickets:
        return {}
    return {"how": scripts["words"][top], "share": round(len(idx) / n, 4), "tickets": tickets}


def _combos(m: int, k: int):
    """Every k of m in order, as index tuples (itertools.combinations, spelled out to keep this module's imports none)."""
    if k == 2:
        return [(a, b) for a in range(m) for b in range(a + 1, m)]
    return [(a, b, c) for a in range(m) for b in range(a + 1, m) for c in range(b + 1, m)]
