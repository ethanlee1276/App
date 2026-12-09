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


def label(away, home, mid, codes, big: int, when: str, total=None, unit: str = "points") -> dict | None:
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
    small = "by 1" if big == 2 else f"by 1 to {big - 1}"
    lead = [f"{a_code} lead by {big} or more {when}", f"{a_code} lead {small} {when}", f"it is level {when}",
            f"{h_code} lead {small} {when}", f"{h_code} lead by {big} or more {when}"]
    shown = f"{line:g}"
    words = [f"{w} and the game goes {'over' if t else 'under'} {shown} {unit}" for w in lead for t in (0, 1)]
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
