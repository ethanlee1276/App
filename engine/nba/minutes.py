"""The minutes engine — build this first, every time.

~70% of prop outcome variance traces back to minutes played, so minutes
are modeled explicitly before any stat projection:

    ProjMIN = (BaseMIN × M_blowout × M_rest × M_role (+ vacancy)), capped, × M_back

* BaseMIN weights the current role only (`LeagueTuning.recency_weights`;
  the NBA's measured 2026-11-04: last 5 games ×0.60, games 6-10 ×0.25,
  games 11-20 ×0.15).
* M_blowout is ASYMMETRIC: the favorite's starters lose more minutes than
  the dog's, because trailing teams keep starters in chasing the game —
  the underdog takes ~60% of the haircut (measured 0.58-0.70). The NBA's
  tables, M_rest and M_role are measured on two full seasons (see
  `hoops.NBA`); the module constants below are the written spec's, kept
  for the record.
* Vacancy minutes are capped: nobody projects more than +8 over their
  recent high. Coaches are more conservative than models. A REGULAR'S
  RETURN rides the same slot, signed negative (his teammates give some
  back), and a role that just jumped moves the base itself (`role_jump`).
* M_back is HIS OWN RETURN (`back_multiplier`): his first game back after
  missed games, and his second after two or more — measured 2026-11-04.
* Every prop gets a Minutes Confidence Grade (A-D) that gates the stake:
  A full, B 0.75×, C 0.5×, D = no bet.

Blowout probability comes from the spread with margin ~ Normal(spread,
11.5) — a 12-point favorite blows the doors off ~30% of the time, and any
prop in a game with P(blowout) > 25% drops one full grade.
"""

from __future__ import annotations

import math

from ..hoops import NBA, LeagueTuning

BLOWOUT_STARTER = ((4.5, 1.00), (7.5, 0.98), (10.5, 0.95),
                   (13.5, 0.91), (float("inf"), 0.86))
BLOWOUT_BENCH = ((4.5, 1.00), (7.5, 1.02), (10.5, 1.06),
                 (13.5, 1.12), (float("inf"), 1.20))
DOG_HAIRCUT_SHARE = 0.6            # the dog takes ~60% of the starter haircut

REST_MULT = {"2plus": 1.01, "1day": 1.00, "b2b_home": 0.96,
             "b2b_road": 0.93, "b2b_road_30plus": 0.88,
             "3in4": 0.94, "4in6_road": 0.92}

VACANCY_CAP_OVER_HIGH = 8.0
MARGIN_SD = 11.5
BLOWOUT_MARGIN = 18.0
BLOWOUT_GRADE_DROP = 0.25          # P(blowout) above this drops one grade

GRADE_STAKE = {"A": 1.0, "B": 0.75, "C": 0.5, "D": 0.0}

#: HOW FAR A CLUB'S SPREADS RUN ABOUT ITS RESULTS, in points (2026-10-29;
#: see `context_norms`). Home and away alone swing a line about six points,
#: and the opponent moves it more; a starting value, not a fit.
SPREAD_SD = 6.0


#: THE MINUTES BASE AS A SMOOTH DECAY (step AKG, 30 November 2026). The base read his twenty games in three nested
#: windows (the last five's mean x0.60, games 6-10's x0.25, 11-20's x0.15): last night counted no more than the game
#: five back. On five seasons of box scores in each league, each held out, through the board's own base (an old early
#: exit left out, the NBA's role-jump rule after it), each game weighing ``0.5 ** (i / half-life)`` read tonight's
#: minutes closer in every season, and every stat through them: NBA (half-life 4) minutes 1.28% to 1.40% of the
#: squared error, points 0.20% to 0.40%, rebounds 0.20% to 0.28%, assists 0.13% to 0.29%, threes 0.07% to 0.14%; WNBA
#: (3) minutes 3.1% to 5.5%; college (3) minutes 2.7% to 5.3%, points 0.19% to 1.18%. Each league reads the
#: half-life its own seasons chose with every stat better (3 left the NBA's threes a hair worse in two seasons). The
#: blowout and rest norms read his games on the same weights.
#: Off without a deploy: ``sudo ./deploy/setenv.sh HOOPS_MINUTES_DECAY off``.
DECAY_ENV = "HOOPS_MINUTES_DECAY"


def base_half_life(tune: LeagueTuning = NBA) -> float:
    """The league's minutes-base half-life in games (step AKG), or 0.0 for the nested windows (unmeasured, or the
    switch off)."""
    import os
    hl = float(getattr(tune, "base_half_life", 0.0) or 0.0)
    if hl <= 0 or os.environ.get(DECAY_ENV, "on").strip().lower() in ("off", "0", "no", "false"):
        return 0.0
    return hl


def _recency(values: list, tune: LeagueTuning = NBA) -> float | None:
    """The weighted mean of a series aligned with his games, newest first: each game ``0.5 ** (i / half-life)``
    where the league has one (step AKG), else the nested windows, last 5, games 6-10, games 11-20, at
    `recency_weights`."""
    vals = list(values)[:20]
    hl = base_half_life(tune)
    if hl:
        ws = [0.5 ** (i / hl) for i in range(len(vals))]
        den = sum(ws)
        return (sum(w * float(v) for w, v in zip(ws, vals)) / den) if den else None
    w5, w10, w20 = (tune.recency_weights + (0.0, 0.0, 0.0))[:3]
    num = den = 0.0
    for chunk, w in ((vals[:5], w5), (vals[5:10], w10), (vals[10:20], w20)):
        if chunk and w:
            num += w * (sum(chunk) / len(chunk))
            den += w
    return num / den if den else None


def base_minutes(recent_minutes: list[float],
                 tune: LeagueTuning = NBA) -> float | None:
    """Weighted current-role minutes, most recent first. The caller feeds
    `role_minutes` — his minutes with an OLD early exit left out (below).

    The windows are NESTED — last 5, then games 6-10, then the rest. A spec
    that says "last 5 at 40% and last 10 at 30%" is describing overlapping
    windows, and weighting them literally would count the five most recent
    games twice, at 70%, which is not what anybody means by it.
    """
    if len(recent_minutes) < 3:
        return None
    mean = _recency(recent_minutes, tune)
    return round(mean, 2) if mean is not None else None


#: A GAME HE LEFT EARLY — under half of his usual minutes, for a player
#: whose usual is at least this. This docstring promised since the file
#: was written that "early-exit/blowout games" were excluded, and nothing
#: excluded them. MEASURED 2026-09-23 (engine/exitfit.py, 2022-2025 WNBA
#: and NBA box scores, the minutes base as built) before any was:
#:
#:     the next game's minutes     share ABOVE the base   mean miss
#:     WNBA  only older exits (n 2334)  kept .562  left out .494   +0.62 / -0.43
#:     NBA   only older exits (n 15646) kept .553  left out .493   +0.67 / -0.30
#:     WNBA  an exit in the last five  kept .456  left out .338   -1.09 / -3.52
#:     NBA   an exit in the last five  kept .491  left out .360   -0.23 / -3.07
#:
#: every season the same way. A RECENT early exit is information — he is
#: still limited — and stays, with every older one beside it; older exits,
#: when the last five are clean, only drag the base down and go.
EXIT_ROLE_MINUTES = 15.0


def role_minutes(minutes: list[float]) -> tuple[list[float], list[int]]:
    """``(minutes his role is read from, indexes left out)``, newest first."""
    from ..exitfit import keep_rule
    mins = [float(m) for m in (minutes or [])]
    keep = keep_rule(mins, EXIT_ROLE_MINUTES, "old")
    return [mins[i] for i in keep], [i for i in range(len(mins)) if i not in keep]


def blowout_mult(spread: float, is_starter: bool, is_favorite: bool,
                 tune: LeagueTuning = NBA) -> float:
    """Spread-driven minutes multiplier, asymmetric by side."""
    size = abs(spread)
    table = tune.blowout_starter if is_starter else tune.blowout_bench
    for cap, mult in table:
        if size <= cap:
            full = mult
            break
    if is_favorite:
        return full
    return round(1.0 + (full - 1.0) * tune.dog_haircut_share, 4)


def blowout_prob(spread: float, sd: float | None = None,
                 tune: LeagueTuning = NBA) -> float:
    """P(final margin ≥ blowout) with margin ~ Normal(|spread|, sd)."""
    sd = tune.margin_sd if sd is None else sd
    z = (tune.blowout_margin - abs(spread)) / sd
    return round(1.0 - 0.5 * (1.0 + math.erf(z / math.sqrt(2))), 4)


#: A BIG FAVOURITE'S ASSISTS AND THREES (step ALA, 1 December 2026). College borrows the WNBA's blowout curves: a
#: favourite's starters lose up to 5% of their minutes when the spread is big, the underdog 0.6 of that, each against
#: what his base's own games carried (`context_norms`). College minutes do fall that way, and further: on five seasons
#: of box scores (2022-2026), with each club's expected margin walked forward from its own results as the spread, a
#: favourite's starters kept 0.99 of their minutes at 7.5 points, 0.96 at 17.5, 0.88 at 26.5 and 0.80 past that. But
#: their assists and threes did not fall with the minutes. With every live read on both sides and each season held
#: out, both read closer without the cut in every season: at the practice line and a book-like line, for all players
#: and for 20+ minute ones, on today's curve and the count curve, and in the squared error (assists 0.04% to 0.14%,
#: threes 0.005% to 0.09%). Any size from a quarter of the cut the other way to three quarters of it held too.
#: Points and rebounds keep the cut (without it their squared error read worse every season), and the NBA's own
#: curve held against every change. Likely because a big favourite's starters pile up assists and threes before the
#: bench comes in. The minutes keep the cut; these two markets read his minutes without it (and without the norm his
#: base's games carried). Off without a deploy: ``sudo ./deploy/setenv.sh CBB_BLOWOUT_SKIP off``.
BLOWOUT_SKIP = {"cbb": ("ast", "fg3m")}
BLOWOUT_SKIP_ENV = "CBB_BLOWOUT_SKIP"


def blowout_skip(league: str, stat: str) -> bool:
    """Does this league's ``stat`` read his minutes without tonight's blowout cut (step ALA), the switch on?"""
    import os
    if stat not in (BLOWOUT_SKIP.get(str(league or "").lower()) or ()):
        return False
    return os.environ.get(BLOWOUT_SKIP_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def expected_blowout(margin_mean: float, is_starter: bool,
                     tune: LeagueTuning = NBA) -> float:
    """The blowout multiplier his club's games carried on average: their
    spreads ~ Normal(``margin_mean``, SPREAD_SD), each taken through
    `blowout_mult`, a favourite when the spread is his club's way."""
    n = 41
    total = weight = 0.0
    for i in range(n):
        z = -4.0 + 8.0 * i / (n - 1)
        w = math.exp(-0.5 * z * z)
        s = margin_mean + z * SPREAD_SD
        total += w * blowout_mult(s, is_starter, s > 0, tune)
        weight += w
    return total / weight


def context_norms(margins, rests, kept, is_starter: bool,
                  tune: LeagueTuning = NBA) -> tuple[float, float]:
    """``(blowout norm, rest norm)``: the minutes multipliers the games his
    base is read from carried, on the base's own weights.

    THE BASE ALREADY HOLDS THEM (Ethan, 2026-10-29: "almost ever nba most
    likely bet is an under bet so that seems wrong"). His minutes base is a
    weighted average of his recent games, and those games had their own
    spreads and their own back-to-backs; tonight's haircut was then laid on
    top of an average that had taken it already, and only ever downward:
    every blowout step is 1.00 or less, every rest step but one too. A good
    club's starters, favoured most nights, read about 7% light; an even
    club's about 2%; and on a board ranked by our chance at a number near
    −250, a few percent off the mean is the four points that seat the under
    every time. Divided by what his own games carried, the haircut keeps
    its shape (a bigger spread than usual still costs minutes, a rested
    night still adds) and averages one, so the projection averages his
    base — the level the replay the board is calibrated on reads it at.

    ``margins`` and ``rests`` are aligned with his minutes, newest first: his
    club's final margin in each game (positive when it won), and that
    game's rest category (`nba_build.schedule_density`'s names). ``kept`` is
    the indexes `role_minutes` kept. Either norm is 1.0 when fewer than
    three of the kept games carry its context (a replay, an old database),
    which is exactly the multiplier the board used before.
    """
    margins, rests = list(margins or []), list(rests or [])
    known_m = [float(margins[i]) for i in kept if i < len(margins) and margins[i] is not None]
    known_r = [tune.rest_mult.get(rests[i], 1.0) for i in kept if i < len(rests) and rests[i]]
    b_norm = r_norm = 1.0
    if len(known_m) >= 3:
        b_norm = expected_blowout(_recency(known_m, tune), is_starter, tune)
    if len(known_r) >= 3:
        r_norm = _recency(known_r, tune) or 1.0
    return round(b_norm, 4), round(r_norm, 4)


#: THE ROTATION'S NEWS (2026-11-04, `hoops.NBA`, docs/NBA_LAB.md "The
#: scout"): a returning REGULAR is one of this many minutes a game over his
#: last ten for the club, back from missing this many of its games in a row
#: or more. The same definitions the measurement used.
RETURN_REGULAR_MIN = 24.0
RETURN_MISSED = 2


def rotation_on() -> bool:
    """The three rules' switch: ``QB_NBA_ROTATION`` decides when the box sets
    it; else the box's own seasons do (nbarules.py, run by the weekly
    refit: engine/nba/switches); with no verdict on file, on."""
    from .switches import is_on
    return is_on("rotation")


def role_jump(base: float | None, minutes, tune: LeagueTuning = NBA) -> float | None:
    """His base after a role that just JUMPED: when his newest three games'
    minutes run ``tune.role_jump_ratio`` x or more the seven before them,
    the base moves ``tune.role_jump_weight`` of the way to the newest three.

    Measured on two full seasons (`hoops.NBA`): after a jump like that the
    new minutes mostly hold, and a base still two-fifths made of the old
    role read him low — the unders it made hit 4% less often than they
    said. A role that just DROPPED did not pass the same test (it hurt one
    season) and moves nothing. ``minutes`` newest first, every game he
    played; the base as `base_minutes` read it."""
    ratio = float(getattr(tune, "role_jump_ratio", 0.0) or 0.0)
    weight = float(getattr(tune, "role_jump_weight", 0.0) or 0.0)
    mins = [float(m or 0.0) for m in (minutes or [])]
    if base is None or ratio <= 0 or weight <= 0 or len(mins) < 6 or not rotation_on():
        return base
    newest = sum(mins[:3]) / 3
    before = mins[3:10]
    prior = sum(before) / len(before)
    if prior <= 0 or newest < ratio * prior:
        return base
    return round(base + weight * (newest - base), 2)


def back_multiplier(missed=None, second_back: bool = False,
                    tune: LeagueTuning = NBA) -> float:
    """Tonight's minutes multiplier for HIS RETURN: his first game back
    after missing ``missed`` of his club's games in a row, by the
    ``tune.back_mult`` table, or his second game back after missing two or
    more (``second_back``). 1.0 for a man who played the club's last game
    and is past his second, or a league with no table.

    Measured (`hoops.NBA`): in his first game back he plays about 1 minute
    under his old role after one missed game, 2 after two to four, 3.5-6
    after five or more — a minutes restriction, every season."""
    if not rotation_on():
        return 1.0
    try:
        n = int(missed or 0)
    except (TypeError, ValueError):
        n = 0
    if n > 0:
        for most, mult in getattr(tune, "back_mult", ()) or ():
            if n <= most:
                return float(mult)
        return 1.0
    if second_back:
        return float(getattr(tune, "second_back_mult", 1.0) or 1.0)
    return 1.0


def project_minutes(base: float, spread: float, is_starter: bool,
                    is_favorite: bool, rest: str = "1day",
                    vacancy_minutes: float = 0.0,
                    recent_high: float | None = None,
                    tune: LeagueTuning = NBA,
                    blowout_norm: float = 1.0, rest_norm: float = 1.0,
                    missed_games=None, second_back: bool = False) -> float:
    """Tonight's minutes: the base, tonight's blowout and rest multipliers
    each divided by what the base's own games carried (`context_norms`),
    and any vacancy minutes (a teammate's absence adds them; a regular's
    return, signed negative, takes them back) — then, for his own return,
    `back_multiplier`."""
    # His role's own measured correction (`hoops.LeagueTuning.role_minutes_mult`):
    # a bench player's recent minutes overstate his next game's (NBA x0.98).
    role = (tune.role_minutes_mult or {}).get("starter" if is_starter else "bench", 1.0)
    proj = base * blowout_mult(spread, is_starter, is_favorite, tune) / (blowout_norm or 1.0) \
        * tune.rest_mult.get(rest, 1.0) / (rest_norm or 1.0) * role + vacancy_minutes
    if recent_high is not None:
        proj = min(proj, recent_high + tune.vacancy_cap_over_high)
    # Nobody plays more minutes than the game has. Obvious, and the reason
    # it matters: the NBA cap applied to a 40-minute game would have let a
    # projection sail past regulation without anything objecting.
    proj = min(proj, float(tune.game_minutes))
    # His own return, after the caps (as measured): a multiplier of 1.0 or
    # less, so it can never lift him past them.
    proj *= back_multiplier(missed_games, second_back, tune)
    return round(max(proj, 0.0), 1)


def minutes_grade(is_starter: bool, spread: float, sample_games: int,
                  restriction: bool = False,
                  role_uncertain: bool = False,
                  tune: LeagueTuning = NBA) -> str:
    """A-D confidence grade. D means no bet, full stop."""
    if restriction:
        return "D"
    if not is_starter and sample_games < 10:
        return "D"
    grade = "A" if (is_starter and sample_games >= 3) else "B"
    if role_uncertain:
        grade = "C" if grade == "B" else "B"
    if blowout_prob(spread, tune=tune) > tune.blowout_grade_drop:
        grade = {"A": "B", "B": "C", "C": "D"}.get(grade, "D")
    return grade
