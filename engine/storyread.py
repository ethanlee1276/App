"""H21 (docs/AUDIT_2026-12_PLAN.md, registered 9 December 2026): tickets whose legs all win in the sim's likeliest
game script come in more often than the tickets the site builds the current way, on the same games.

The audit's section 5.7: "Build tickets whose legs all win in the sim's most likely game script ('Lions lead early,
Gibbs closes it out'). Grade them against tickets built the current way." From 9 December every football,
basketball and hockey sim builds a two-leg and a three-leg one-story ticket from its game's priced props
(engine/losepaths.story), kept with the pre-game sim, never on the page, and graded beside the game's posted tickets
(engine/simrecord.grade_game).

THE TEST, registered before any was graded: every league pooled, forward, by length. Each kind's hit rate, and the
story tickets' less the posted tickets' of the same length on the games that have both, with its 95% interval; each
beside the sims' own share for it (the story ticket's `joint`, a posted ticket's `hit`). Units cannot be read: the
story tickets carry no price. It holds for a length at MIN_STORY graded story tickets when the difference's interval
is clear of zero above it; then one-story tickets are built on the Best Parlays page in shadow first, the owner's
call. Under MIN_STORY it says "not proven yet". Read-only; `python3 homecheck.py stories` on the box, over the kept
sims. Standard library only.
"""
from __future__ import annotations

import math

REGISTERED = "2026-12-09"
MIN_STORY = 150
LEAGUES = ("nfl", "cfb", "nba", "cbb", "wnba", "nhl")
Z95 = 1.96


def tickets(rows: list) -> dict:
    """``{n: {"story": [(result, sims)], "posted": [(result, sims)]}}`` over the games that graded a story ticket."""
    out: dict = {}
    for r in rows or []:
        story = [t for t in r.get("story") or [] if t.get("result") in (0.0, 1.0)]
        if not story:
            continue
        for t in story:
            out.setdefault(t.get("n"), {"story": [], "posted": []})["story"].append((t["result"], t.get("joint")))
        for t in r.get("parlays") or []:
            if t.get("result") in (0.0, 1.0) and t.get("n") in out:
                out[t["n"]]["posted"].append((t["result"], t.get("hit")))
    return out


def _rate(xs: list) -> float | None:
    return sum(r for r, _ in xs) / len(xs) if xs else None


def _sims(xs: list) -> float | None:
    vals = [s for _, s in xs if isinstance(s, (int, float))]
    return sum(vals) / len(vals) if vals else None


def judge(kind: dict) -> dict:
    s, p = kind["story"], kind["posted"]
    out = {"story": len(s), "posted": len(p), "story_hit": _rate(s), "posted_hit": _rate(p),
           "story_sims": _sims(s), "posted_sims": _sims(p)}
    if s and p:
        a, b = out["story_hit"], out["posted_hit"]
        se = math.sqrt(a * (1 - a) / len(s) + b * (1 - b) / len(p))
        d = a - b
        out["diff"], out["ci"] = d, (d - Z95 * se, d + Z95 * se)
    return out


def verdict(j: dict) -> str:
    if j["story"] < MIN_STORY:
        return f"not proven yet: {j['story']} story tickets graded, under {MIN_STORY}"
    if j.get("ci") and j["ci"][0] > 0:
        return ("holds: the one-story tickets came in more often than the posted tickets of their length on the same "
                "games; build them on Best Parlays in shadow first, the owner's call")
    return "no: the one-story tickets came in no more often than the posted ones; the current way stays"


def _pct(x) -> str:
    return "n/a" if x is None else f"{100.0 * x:.1f}%"


def report(where, leagues=LEAGUES) -> list:
    from . import simrecord
    out = [f"STORIES (H21, registered {REGISTERED}): the sims' one-story tickets (legs that all win in the game's "
           "likeliest script) against the posted tickets of their length on the same games, every league pooled. "
           "Units cannot be read: the story tickets carry no price. Nothing on the site changes."]
    pooled: dict = {}
    for lg in leagues:
        try:
            got = tickets(simrecord.rows(where, lg))
        except Exception as exc:                             # noqa: BLE001
            out.append(f"  {lg}: not read ({type(exc).__name__}: {exc})")
            continue
        for n, kinds in got.items():
            slot = pooled.setdefault(n, {"story": [], "posted": []})
            slot["story"] += kinds["story"]
            slot["posted"] += kinds["posted"]
            out.append(f"  {lg} {n} legs: {len(kinds['story'])} story, {len(kinds['posted'])} posted (description only)")
    if not pooled:
        return out + ["  no story ticket graded yet (games graded from 9 December carry them)",
                      f"  THE TEST: not proven yet: 0 story tickets graded, under {MIN_STORY}"]
    for n in sorted(pooled, key=lambda x: (x is None, x)):
        j = judge(pooled[n])
        ci = f" ({100 * j['ci'][0]:+.1f} to {100 * j['ci'][1]:+.1f})" if j.get("ci") else ""
        diff = f" · story less posted {100 * j['diff']:+.1f} pts{ci}" if "diff" in j else ""
        out.append(f"  {n} legs: story {j['story']:,} hit {_pct(j['story_hit'])} (the sims said "
                   f"{_pct(j['story_sims'])}) · posted {j['posted']:,} hit {_pct(j['posted_hit'])} (the sims said "
                   f"{_pct(j['posted_sims'])}){diff}")
        out.append(f"  {n} legs THE TEST: {verdict(j)}")
    return out
