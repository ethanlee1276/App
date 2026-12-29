"""The Sim Game learns from its record (engine/simrecord): each league's players' ranges fitted to where the real
lines fell, and applied to the next games' simulations.

Ethan, 2026-12-01: "we need to add in a record for the simulated games and record all that dtat too too see what we
get right and wrong and make sure our sims are learning too get better and more accurate".

WHAT IS LEARNED. A simulation owns the width of every player's range and nothing else about him: its middle is the
board's projection (each player the board prices is pulled to it) and the game's middle is the market's (every game
is anchored to its moneyline and total), but how far a player's 10,000 lines spread about their middle is the
engine's own play. The record keeps, for every graded player, his simulated 10th, 50th and 90th percentile beside his
real line. Eight real lines in ten should land between the 10th and the 90th. Where more land outside, the ranges are
too narrow; where more land inside, too wide. A league's width for a stat is the stretch that would have put eight
in ten inside (`raw_width`, read on each game's own range as its engine played it, before any stretch it was given),
pulled toward no change by how few lines it is read from (`SHRINK`), held within `BOUNDS` and taken in `STEP`s, so a
handful of games moves nothing, and a new step plays every game of the league again once (the build keys a game's
simulation on the widths it is played with: simgame_build).

HOW IT IS APPLIED (`widen`). After the 10,000 games are played and the typical game and its kin are picked and
replayed, each player's lines of a learned stat are stretched, or drawn in, about their own median: v -> median +
width x (v - median), rounded, never below zero. His median does not move, nor any game's score; his range, the
props and parlays counted on him, and the record's next grade read the stretched lines. The games shown are still
games the engine played.

THE GAME'S OWN WIDTH (where the finals' margins and totals fell in the sims' spread of them) is read the same way and
reported, never applied: a game's middle and its chances are anchored to the market, and a stretch would move what
is anchored.

Pure functions, the fit's file aside (`load`, `save`: beside the league's pass counts, engine/simgameboard).
"""

from __future__ import annotations

import json
import math
from statistics import NormalDist

#: The stats each league's ranges are learned on: the record's band stats (engine/simrecord.BAND_STATS), the volumes,
#: yards, points and minutes whose 10th-90th range is wider than a single number.
STATS = {"football": ("pass_att", "pass_cmp", "pass_yds", "rush_att", "rush_yds", "targets", "receptions", "rec_yds"),
         "hockey": ("sog", "blocks", "saves", "shots_against", "toi"),
         "basketball": ("min", "pts", "reb", "ast"),
         "baseball": ("total_bases", "pa", "outs", "strikeouts_pitched")}
FAMILY = {"nfl": "football", "cfb": "football", "nhl": "hockey", "nba": "basketball", "cbb": "basketball",
          "wnba": "basketball", "mlb": "baseball"}
#: A stat moves only once this many graded lines say so; its width is pulled toward 1 as if SHRINK more lines said
#: no change (a game's players share its pace and its score, so its lines are not each a fresh look).
MIN_N = 150
SHRINK = 400.0
#: The width a stat may take, and the steps it moves in.
BOUNDS = (0.85, 1.25)
STEP = 0.025
#: A STAT NO PRICE READS GOES AS FAR AS ITS RECORD ASKS (8 December 2026). The bounds above keep a priced stat's
#: range from running off on a bad week: every prop, parlay and count read on it moves with it. Hockey's ice time is
#: priced by no book and read by no pick, parlay or count; its range is only shown (the box score's typical lines)
#: and graded. Its record had 1,332 real lines on the heartbeat with 26% under the range and 28% over it at the
#: 1.25 cap (eight in ten inside is right, one in ten each way): the sims' ice time moves too little from game to
#: game (a line's share of the bench is the board's every night; a coach's line changes, a man's own penalties and
#: a night on the power play are not in it). Such a stat takes SHOWN_BOUNDS instead.
SHOWN_ONLY = frozenset({"toi"})
SHOWN_BOUNDS = (0.85, 2.5)
#: The game's own width: games before it is reported, and the same pull toward no change.
GAME_MIN_N = 40
GAME_SHRINK = 150.0
#: STARTERS AND THE BENCH, READ APART (8 December 2026). College basketball's graded lines ran over their ranges far
#: more than under them (minutes 15.8% over and 1.6% under on 246 lines, points 11.8% and 3.3%): a lean, not a width.
#: Whether the starters' minutes or the bench's run low says where to look (the board's minutes, or the engine's
#: rotation), so a basketball league's fit reads each stat's misses for the men the sims gave half the game or more
#: (`starter`) and the rest (`bench`), with the middle of each group's misses (`lean`: the median of the real line
#: less the sims' median). Reported, never applied. A game's minutes by league:
GAME_MINUTES = {"nba": 48.0, "wnba": 40.0, "cbb": 40.0}

#: The 90th percentile of the standard normal: a range's half-width in its own units.
Z90 = 1.2815515655446004
_N = NormalDist()


def family(league) -> str | None:
    return FAMILY.get(str(league or "").lower())


def stats_for(league) -> tuple:
    return STATS.get(family(league) or "", ())


def _q(xs: list, p: float) -> float:
    """The ``p`` quantile of a sorted list (linear between neighbours)."""
    if not xs:
        return 0.0
    k = (len(xs) - 1) * p
    lo = int(math.floor(k))
    hi = min(len(xs) - 1, lo + 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def z_of(p10, p50, p90, actual, applied: float = 1.0) -> float | None:
    """Where a real line fell in its simulated range, in the range's own half-widths times Z90 (a normal's z where the
    range is the normal's 10th-90th): read on the range as the engine played it, before the stretch ``applied`` to
    it. None where the range is a single number, or is one on the side the line fell."""
    try:
        p10, p50, p90, v = float(p10), float(p50), float(p90), float(actual)
        w = float(applied or 1.0)
    except (TypeError, ValueError):
        return None
    if w <= 0 or p90 - p10 <= 0:
        # a range that is one number (a reserve's no targets) says nothing of its width: a line on it is no read
        return None
    if v == p50:
        return 0.0
    half = (p90 - p50) / w if v > p50 else (p50 - p10) / w
    if half <= 0:
        return None
    return (v - p50) / half * Z90


def raw_width(zs: list) -> float | None:
    """The stretch that puts eight lines in ten inside the range: the 80th percentile of |z| over Z90."""
    a = sorted(abs(z) for z in zs if z is not None)
    if not a:
        return None
    return _q(a, 0.8) / Z90


def shrunk(raw: float | None, n: int, k: float = SHRINK, min_n: int = MIN_N, bounds: tuple = BOUNDS) -> float:
    """``raw`` pulled toward 1 as if ``k`` more lines said no change, inside ``bounds`` (BOUNDS unless a stat no price
    reads: SHOWN_BOUNDS), to the nearest STEP; 1 below ``min_n`` lines."""
    if raw is None or n < min_n:
        return 1.0
    w = 1.0 + (raw - 1.0) * n / (n + k)
    w = min(bounds[1], max(bounds[0], w))
    return round(round(w / STEP) * STEP, 4)


def bounds_of(stat) -> tuple:
    """The width a stat may take: SHOWN_BOUNDS for a stat no price reads, BOUNDS for every other."""
    return SHOWN_BOUNDS if stat in SHOWN_ONLY else BOUNDS


def fit_league(rows: list, league: str, version=None) -> dict:
    """The league's learned widths off its graded rows (engine/simrecord), only the rows its current engine
    ``version`` played (an older engine's ranges were another engine's): ``{"league", "version", "games", "stats":
    {stat: {"n", "inside", "below", "above", "raw", "width"}}, "game": {"margin"|"total": {"n", "inside", "raw",
    "width"}}}``. ``inside``: the share of real lines inside the range as it was shown (after any stretch), ``below``
    and ``above`` the shares under its 10th and over its 90th; ``raw`` the stretch the
    lines asked for, ``width`` the one applied from here."""
    use = [r for r in rows or [] if version is None or r.get("version") == version]
    # a stat the league's box scores do not carry (every graded line a zero: college football's targets) learns no
    # range (engine/simrecord.uncarried, 15 December 2026)
    from .simrecord import uncarried
    skip = uncarried([p for r in use for p in r.get("players") or []])
    want = tuple(s for s in stats_for(league) if s not in skip)
    zs: dict = {s: [] for s in want}
    # each stat's real lines against the range as shown: [inside, of, below the 10th, above the 90th]
    shown_in: dict = {s: [0, 0, 0, 0] for s in want}
    for r in use:
        applied = r.get("fit") or {}
        for p in r.get("players") or []:
            st = p.get("stat")
            if st not in zs or p.get("p10") is None or p.get("p90") is None:
                continue
            if p.get("pos") == "G" and float(p.get("p50") or 0.0) <= 0.0:
                # a goalie the sims did not start (his median game is one he sat): a reliever's range, graded before
                # the record left him out (engine/simrecord GOALIE_STARTS_MIN)
                continue
            z = z_of(p.get("p10"), p.get("p50"), p.get("p90"), p.get("actual"), applied.get(st, 1.0))
            if z is None:
                continue
            zs[st].append(z)
            shown_in[st][1] += 1
            v = float(p["actual"])
            if v < float(p["p10"]):
                shown_in[st][2] += 1
            elif v > float(p["p90"]):
                shown_in[st][3] += 1
            else:
                shown_in[st][0] += 1
    stats = {}
    for st in want:
        n = len(zs[st])
        if not n:
            continue
        raw = raw_width(zs[st])
        of = max(1, shown_in[st][1])
        stats[st] = {"n": n, "inside": round(shown_in[st][0] / of, 4),
                     # the misses' sides (one in ten each way is right): a range short on one side only shows here
                     "below": round(shown_in[st][2] / of, 4), "above": round(shown_in[st][3] / of, 4),
                     "raw": None if raw is None else round(raw, 4), "width": shrunk(raw, n, bounds=bounds_of(st))}
    roles = _roles(use, league, want)
    game = {}
    for k in ("margin", "total"):
        pits = [float(r["pit"][k]) for r in use if (r.get("pit") or {}).get(k) is not None]
        if not pits:
            continue
        g = [_N.inv_cdf(min(0.995, max(0.005, p))) for p in pits]
        raw = raw_width(g)
        game[k] = {"n": len(pits), "inside": round(sum(1 for p in pits if 0.1 <= p <= 0.9) / len(pits), 4),
                   "raw": None if raw is None else round(raw, 4),
                   "width": shrunk(raw, len(pits), GAME_SHRINK, GAME_MIN_N)}
    out = {"league": league, "version": version, "games": len(use), "stats": stats, "game": game}
    if roles:
        out["roles"] = roles
    gone = _unplayed(use)
    if gone:
        out["unplayed"] = gone
    return out


def _unplayed(rows: list) -> list:
    """``[team-games, men, minutes]``: a basketball side's men the sims gave minutes who did not play and those
    minutes, a team-game on average, over the rows that carry them (simrecord.unplayed_minutes); [] elsewhere. A
    fourth where the rows have it: the minutes a right sim gives such men, over the team-games that say so."""
    n = men = mins = 0.0
    right: list = []
    for r in rows:
        for v in (r.get("unplayed") or {}).values():
            try:
                men, mins, n = men + int(v[0]), mins + float(v[1]), n + 1
                right += [float(x) for x in v[2:3]]
            except (TypeError, ValueError, IndexError):
                continue
    if not n:
        return []
    return [int(n), round(men / n, 2), round(mins / n, 2)] + ([round(sum(right) / len(right), 2)] if right else [])


def _roles(rows: list, league, want) -> dict:
    """``{stat: {"starter"|"bench": [lines, under the range, over it, lean]}}`` for a basketball league's rows that
    carry the minutes the sims gave the man (simrecord.grade_players' target_min); {} elsewhere."""
    full = GAME_MINUTES.get(str(league or "").lower())
    if not full:
        return {}
    acc: dict = {}
    for r in rows:
        for p in r.get("players") or []:
            st, tm = p.get("stat"), p.get("target_min")
            if st not in want or tm is None or p.get("p10") is None or p.get("p90") is None or p.get("p50") is None:
                continue
            try:
                role = "starter" if float(tm) >= full / 2 else "bench"
                v, lo, hi, mid = float(p["actual"]), float(p["p10"]), float(p["p90"]), float(p["p50"])
            except (TypeError, ValueError):
                continue
            a = acc.setdefault(st, {}).setdefault(role, [0, 0, 0, []])
            a[0] += 1
            a[1] += v < lo
            a[2] += v > hi
            a[3].append(v - mid)
    out: dict = {}
    for st, by in acc.items():
        out[st] = {role: [n, round(below / n, 4), round(above / n, 4), round(_q(sorted(d), 0.5), 2)]
                   for role, (n, below, above, d) in by.items() if n}
    return out


def widths(fit: dict | None) -> dict:
    """The stretches a fit applies: ``{stat: width}`` for each learned stat not at 1 (the game's own are reported
    only)."""
    out = {}
    for st, row in ((fit or {}).get("stats") or {}).items():
        try:
            w = float((row or {}).get("width") or 1.0)
        except (TypeError, ValueError):
            continue
        if abs(w - 1.0) > 1e-9:
            out[st] = w
    return out


def key(ws: dict | None) -> str:
    """The widths a game is played with, for the build's key: '' when none."""
    return ",".join(f"{k}={ws[k]:g}" for k in sorted(ws or {}))


def widen(lines: dict, stat_names, ws: dict | None) -> int:
    """Stretch each player's lines of every stat in ``ws`` about their own median, in place: ``lines`` is an engine's
    Runs.lines ({(player, stat index): array}), ``stat_names`` its STAT_NAMES. Returns the arrays stretched."""
    if not ws:
        return 0
    by_index = {i: ws[n] for i, n in enumerate(stat_names) if n in ws}
    done = 0
    for (_p, s), arr in lines.items():
        w = by_index.get(s)
        if w is None or not len(arr):
            continue
        m = _q(sorted(arr), 0.5)
        for i in range(len(arr)):
            v = int(round(m + w * (arr[i] - m)))
            arr[i] = 0 if v < 0 else 32767 if v > 32767 else v
        done += 1
    return done


def public(fit: dict | None) -> dict:
    """What the Sim Games page says the sims learned: per stat its lines, the share inside the range shown, and the
    width from here; the game's margin and total as read."""
    fit = fit or {}
    return {"games": fit.get("games", 0), "min_n": MIN_N,
            "stats": {s: {k: r.get(k) for k in ("n", "inside", "below", "above", "width")}
                      for s, r in (fit.get("stats") or {}).items()},
            "game": {k: {x: r.get(x) for x in ("n", "inside", "raw")} for k, r in (fit.get("game") or {}).items()}}


def note(fit: dict | None) -> dict:
    """What the heartbeat says the sims learned (simgame_build.note_pass, simgameboard.STATE_KEYS): the graded games
    and lines the fit read, and each stat whose width moved off 1. Numbers only; {} before the first fit."""
    if not fit:
        return {}
    stats = fit.get("stats") or {}
    return {"games": fit.get("games", 0), "lines": sum(int((r or {}).get("n") or 0) for r in stats.values()),
            "widths": widths(fit),
            # each stat with lines in: [lines, the share under the range, the share over it] (one in ten each way is
            # right), so a range short on one side shows on the heartbeat before its width moves
            "tails": {st: [int(r.get("n") or 0), r.get("below"), r.get("above")] for st, r in stats.items()
                      if r and r.get("n") and r.get("below") is not None},
            # basketball's starters and bench apart: [lines, under, over, the median miss] (`_roles`)
            **({"roles": fit["roles"]} if fit.get("roles") else {}),
            # and the minutes the sims gave men who sat: [team-games, men, minutes] a side, and the minutes a right
            # sim gives such men (`_unplayed`)
            **({"unplayed": fit["unplayed"]} if fit.get("unplayed") else {})}


# ---- the fit's file ------------------------------------------------------------------------------------------------

#: Where the fits are kept: beside the leagues' pass counts unless set (the tests' own folder).
DIR = None


def path(league: str):
    from pathlib import Path
    if DIR:
        return Path(DIR) / f"simfit_{league}.json"
    from . import simgameboard as SB
    return SB.state_path(league).with_name(f"simfit_{league}.json")


def load(league: str) -> dict:
    """The league's last fit, {} before the first (or if unreadable: no stretch). Never raises."""
    try:
        doc = json.loads(path(league).read_text())
        return doc if isinstance(doc, dict) else {}
    except (OSError, ValueError):
        return {}


def save(league: str, fit: dict) -> bool:
    try:
        p = path(league)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(fit, sort_keys=True))
        tmp.replace(p)
        return True
    except OSError:
        return False
