"""The WNBA script's context layer — pace, the layoff, and the star tax.

Three multipliers/rules the hoops chain priced at nothing:

§1.2 PACE. "Every counting prop scales close to linearly with
possessions" — a top-pace vs bottom-pace matchup swings volume lines
~10% before a word about the players. We hold no possession feed, but
the market total already prices pace times efficiency, so the factor is
built from tonight's total against the league norm and DAMPED BY HALF —
the total's excess is part pace (which scales volume) and part expected
efficiency (which mostly doesn't), and claiming the whole gap for
volume would double-count the half that isn't opportunity.

§6 THE LAYOFF. The 2026 season pauses Aug 31–Sep 16 for the World Cup
and resumes into an eight-day seeding sprint. The rule is written on
the GAP, not the calendar: any first game after a 10+ day team layoff
gets a shooting-efficiency haircut and a caveat, because both
populations dip in game one — World Cup players on tournament legs and
jet lag, stay-home players on 17 days of cold shooting. A date-keyed
rule would rot next season; a gap-keyed one prices every future break,
all-star pause, and postponement cluster for free.

§7 THE STAR TAX. WNBA prop handle concentrates on a few marquee names,
nearly all on overs, and books shade for it as a standing feature. The
rule set: marquee OVERS clear an extra point of required edge; marquee
UNDERS carry a structural subsidy worth saying out loud. Marquee is
gauged by the projection itself (a 20-point projection in a 40-minute
league IS the marquee tier), not by a name list that rots at every
trade. WNBA only — the tune flag decides, because the NBA's deeper
handle doesn't concentrate this way.

Standard library only.
"""

from __future__ import annotations

#: League-average game totals, the denominator of the environment
#: factor. Directional norms (WNBA totals run ~150-175 per the script;
#: NBA ~215-235), not fitted constants — the factor is damped and
#: clamped tightly enough that ±3 points of norm error moves a
#: projection by well under 1%.
LEAGUE_TOTAL = {"wnba": 162.0, "nba": 225.0,
                # College: 149.4 a game between two Division I schools in
                # 2025-26 (5,752 games of ESPN's scoreboards), the fallback
                # until the league's own stored finals give the norm.
                "cbb": 149.0}

#: Half the total's excess is credited to volume (see module docstring),
#: and the whole factor is clamped — a 20-point outlier total is a
#: blowout expectation, not a 12% volume promise.
ENV_DAMP = 0.5
ENV_CLAMP = 0.06

#: A team gap this long makes the next game a "first game back".
LAYOFF_DAYS = 10
#: The first-game-back haircut: threes are the noisiest shooting stat
#: and dip hardest; rebounds/assists ride minutes and legs, not stroke,
#: and keep their number.
#: POINTS KEEP THEIRS TOO (step AKH, 30 November 2026). The spec took 2% off points (1.5% off the combos holding
#: them) after a 10-day break; measured on five college seasons of box scores (about 2% of player-games follow one,
#: most of them December's exams) and the WNBA's two seasons with a long break (2024, 2026), his points a minute ran
#: no lower after one (0.4% to 1.1% higher), and the cut read worse in every one of those seasons. The NBA's schedule
#: never has a gap this long. Threes were mixed (the cut helped two college seasons and one WNBA season, and hurt
#: the rest), so their cut stays until a measure settles it. Off without a deploy: ``sudo ./deploy/setenv.sh
#: LAYOFF_POINTS_CUT on`` puts the points cut back.
LAYOFF_EFF = {"fg3m": 0.95}
LAYOFF_EFF_SPEC_POINTS = {"pts": 0.98, "pra": 0.985, "pts_reb": 0.985, "pts_ast": 0.985}
LAYOFF_POINTS_ENV = "LAYOFF_POINTS_CUT"

#: §7 — the marquee gauge and the extra point of required edge.
MARQUEE_PROJ_PTS = 20.0
STAR_TAX_EDGE = 0.01


def env_factor(game_total, league: str = "wnba", norm=None) -> tuple[float, str | None]:
    """``(volume multiplier, reason line or None)`` from tonight's total.

    ``norm``: the league's own recent average total (`nba_build.total_norm`,
    2026-10-29), which the build reads off the finals it holds. The factor
    multiplies a projection whose history already played at the league's
    level, so it has to average one there: measured against a norm under the
    league's real scoring, every night reads as a fast one. LEAGUE_TOTAL is
    the fallback where too few finals are stored."""
    try:
        total = float(game_total or 0.0)
    except (TypeError, ValueError):
        return 1.0, None
    try:
        norm = float(norm) if norm else None
    except (TypeError, ValueError):
        norm = None
    norm = norm or LEAGUE_TOTAL.get((league or "").lower())
    if not norm or total <= 0:
        return 1.0, None
    raw = (total / norm - 1.0) * ENV_DAMP
    mult = 1.0 + max(-ENV_CLAMP, min(ENV_CLAMP, raw))
    if abs(mult - 1.0) < 0.02:
        return mult, None
    word = "fast, high-scoring" if mult > 1 else "slow, low-scoring"
    return mult, (f"Total of {total:g} vs a ~{norm:g} league norm — a "
                  f"{word} environment ({(mult - 1) * 100:+.0f}% volume)")


#: THE GAME TOTAL AGAINST HIS OWN GAMES (step ALB, 1 December 2026). The step above reads tonight's total against
#: the LEAGUE's average. But a player's rate and minutes are read off his own recent games, which already played at
#: his club's pace: a fast club's man took the lift every night and a slow club's the cut. College totals run from
#: about 120 to 170, so it mattered there. On five college seasons (2022-2026), each held out with every live read on
#: both sides (tonight's total stood in by each club's points scored and allowed, walked forward a day at a time),
#: reading tonight's total against the minutes-weighted totals of the games his rate reads instead: points read
#: closer in every season at the practice line and a book-like line, all and 20+ minute players, on today's curve
#: and the count curve, and in the squared error (Brier 0.03% to 0.12%, squared error 0.16% to 0.42%), at any
#: strength from 0.25 to 0.5 of the total's excess (0.375 here); assists the same from 0.375 to 0.75 (0.5 here;
#: Brier 0.01% to 0.11%, squared error 0.12% to 0.38%); points + rebounds + assists at every strength tried, 0.25 to
#: 0.625 (0.375 here, as its points; Brier 0.06% to 0.19%, squared error 0.33% to 0.60%). Rebounds (their practice
#: line lost a season or three at every strength) and threes keep the league's step, as do the combos not measured;
#: so does the NBA, whose clubs' paces differ less (its step held against every change). Capped at 10%. A player with
#: fewer than three of his recent games' totals on file reads no total step in these markets. Off without a deploy:
#: ``sudo ./deploy/setenv.sh CBB_TOTAL_OWN_GAMES off``.
ENV_OWN = {"cbb": {"pts": 0.375, "ast": 0.5, "pra": 0.375}}
ENV_OWN_CAP = 0.10
ENV_OWN_ENV = "CBB_TOTAL_OWN_GAMES"
#: His rate reads his twenty; so does the total they played at.
ENV_OWN_GAMES = 20


def env_own_on() -> bool:
    """Tonight's total read against his own games' (step ALB) unless the switch says off."""
    import os
    return os.environ.get(ENV_OWN_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def own_total(totals, minutes) -> float | None:
    """The minutes-weighted total of the games his rate reads: ``totals`` aligned with ``minutes``, newest first,
    his twenty; None with fewer than three on file."""
    pairs = []
    for t, m in list(zip(totals or [], minutes or []))[:ENV_OWN_GAMES]:
        try:
            t, m = float(t), float(m)
        except (TypeError, ValueError):
            continue
        if t > 0 and m > 0:
            pairs.append((t, m))
    if len(pairs) < 3:
        return None
    return sum(t * m for t, m in pairs) / sum(m for _t, m in pairs)


def env_own_factor(game_total, totals, minutes, league: str, stat: str):
    """``(multiplier, note or None)`` for a market that reads tonight's total against his own games' (step ALB), or
    None where the league's step (`env_factor`) applies: another league or market, or the switch off."""
    damp = (ENV_OWN.get(str(league or "").lower()) or {}).get(stat)
    if damp is None or not env_own_on():
        return None
    try:
        total = float(game_total or 0.0)
    except (TypeError, ValueError):
        total = 0.0
    base = own_total(totals, minutes)
    if total <= 0 or not base:
        return 1.0, None
    mult = round(1.0 + max(-ENV_OWN_CAP, min(ENV_OWN_CAP, (total / base - 1.0) * damp)), 4)
    if abs(mult - 1.0) < 0.005:
        return mult, None
    word = "faster" if mult > 1 else "slower"
    return mult, (f"Total of {total:g} against {base:.0f} in the games his numbers come from — a {word} game "
                  f"than his usual ({(mult - 1) * 100:+.0f}% on the projection; measured)")


#: HOME COURT (step AJV, 30 November 2026). The projection read a player's recent games as if they were all played on
#: neutral floors. On five seasons of ESPN's box scores (2022-2026), each held out, in the board's own form (his
#: per-minute rate times the minutes base) times ``1 + lift * (home tonight - his rate's home share)``: college
#: players' points, rebounds, assists and threes all run higher at home, closer in every season (points 0.14% to
#: 0.23% of the squared error, rebounds 0.13% to 0.19%, threes 0.02% to 0.11%, and assists 0.72% to 0.89%: home
#: scorers credit them freely, about 13% more at home than away), and points + rebounds + assists by 0.33% to
#: 0.44%; in the NBA only the assists held in every season (0.02% to 0.10%, about 2.6% more at home). The NBA's
#: points, rebounds and threes, and the WNBA's every stat, were mixed. A college game at a neutral site reads as
#: neither. A combo reads its parts' lifts by his own mix, where every part carries one. Off without a deploy:
#: ``sudo ./deploy/setenv.sh HOOPS_HOME_COURT off``.
HOME_LIFT = {"cbb": {"pts": 0.047, "reb": 0.049, "ast": 0.129, "fg3m": 0.043},
             "nba": {"ast": 0.026}}
HOME_ENV = "HOOPS_HOME_COURT"
#: His rate's games: the newest twenty, weighted by the minutes he played in each.
HOME_GAMES = 20
#: The parts a combo is read from (engine/hoopsdvp.COMBO_PARTS, the same four).
_COMBO_PARTS = {"pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"),
                "reb_ast": ("reb", "ast")}


def home_on() -> bool:
    """Home court read into the projection (step AJV) unless the switch says off."""
    import os
    return os.environ.get(HOME_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def home_lift(league: str, stat: str, mix: dict | None = None) -> float:
    """The measured lift for this league and stat; a combo's is its parts' by his mix (0 unless every part has one)."""
    lifts = HOME_LIFT.get(str(league or "").lower()) or {}
    if stat in lifts:
        return lifts[stat]
    parts = _COMBO_PARTS.get(str(stat or ""))
    if not parts or not mix or any(p not in lifts for p in parts):
        return 0.0
    total = sum(max(0.0, float(mix.get(p) or 0.0)) for p in parts)
    if total <= 0:
        return 0.0
    return sum(max(0.0, float(mix.get(p) or 0.0)) * lifts[p] for p in parts) / total


def home_factor(league: str, stat: str, tonight, homes, minutes, mix: dict | None = None) -> tuple[float, str | None]:
    """``(multiplier, note or None)``: ``1 + lift * (tonight - share)``. ``tonight`` is 1 at home, 0 away and 0.5 at
    a neutral site (None: unknown, no read); ``share`` his rate's home share, minutes-weighted over his newest
    `HOME_GAMES` games (``homes``/``minutes`` newest first, `nba_build.player_history`)."""
    if tonight is None or not home_on():
        return 1.0, None
    lift = home_lift(league, stat, mix)
    if not lift:
        return 1.0, None
    num = den = 0.0
    for h, m in list(zip(homes or [], minutes or []))[:HOME_GAMES]:
        try:
            m = float(m or 0.0)
        except (TypeError, ValueError):
            continue
        if m > 0:
            num += m * (1.0 if h in (1, True, "1") else 0.0)
            den += m
    if den <= 0:
        return 1.0, None
    share = num / den
    mult = round(1.0 + lift * (float(tonight) - share), 4)
    if abs(mult - 1.0) < 0.005:
        return 1.0, None
    where = "at home" if tonight == 1 else ("on the road" if tonight == 0 else "at a neutral site")
    return mult, (f"Playing {where} tonight, against a recent run {share:.0%} at home — "
                  f"{(mult - 1) * 100:+.0f}% on the projection (measured: players' numbers run higher at home)")


#: A SITTING REGULAR'S POINTS (step AJY, 30 November 2026). When a regular is ruled out, the board already gives his
#: minutes to the rest of the rotation (engine/nba/vacancy); the shots he takes went nowhere. On five seasons of box
#: scores (2022-2026), each held out, with each man's minutes as he played them (so only the per-minute part is
#: read): a teammate's points ran ``1 + lift * vacated`` past his recent rate, ``vacated`` the ruled-out regulars'
#: share of the club's points over its last ten games (a regular: 20+ minutes in three of its last five, and still on
#: the roster). Closer in every season in the NBA (0.08% to 0.91% of the squared error over every game, 0.17% to
#: 1.76% in the games with a regular out) and in college (0.02% to 0.13%; 0.12% to 0.89%), and the combos that hold
#: points with them, the points part by his mix. Assists, rebounds and threes did not move; the WNBA's points were
#: worse one season. Off without a deploy: ``sudo ./deploy/setenv.sh HOOPS_SITTING_REGULAR off``.
USAGE_LIFT = {"nba": 0.235, "cbb": 0.26}
USAGE_ENV = "HOOPS_SITTING_REGULAR"
#: A regular: this many minutes in at least USAGE_REGULAR_OF of the club's last USAGE_REGULAR_GAMES games.
USAGE_REGULAR_MIN = 20.0
USAGE_REGULAR_OF = 3
USAGE_REGULAR_GAMES = 5
#: His share is of the club's points over its last this many games.
USAGE_SHARE_GAMES = 10
#: The markets that hold points: points alone, and the combos by their points part.
_POINTS_COMBOS = {"pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast")}


#: A SITTING REGULAR, AND THE REST'S STEALS AND BLOCKS (step AKC, 30 November 2026). The same share AJY reads (the
#: ruled-out regulars' share of the club's points over its last ten games) moves steals and blocks the other way: on
#: five NBA seasons of box scores, each held out, with minutes as played, a teammate's steals a minute ran
#: ``1 - 0.25 * vacated`` of his recent rate and his blocks ``1 - 0.32 * vacated`` (fitted -0.24 to -0.26 and -0.31 to
#: -0.34 in every fold). Closer in every season: steals 0.04% to 0.19% of the error over every game (0.10% to 0.38% in
#: the games with a regular out), blocks 0.04% to 0.31% (0.09% to 0.62%). Likely because the men who play carry more
#: of the offense and a side missing a regular trails more. Turnovers moved too little to read, and only the NBA
#: board prices these counts. Off without a deploy: ``sudo ./deploy/setenv.sh NBA_SITTING_STEALS_BLOCKS off``.
DEFENCE_LIFT = {"nba": {"stl": -0.25, "blk": -0.32}}
DEFENCE_ENV = "NBA_SITTING_STEALS_BLOCKS"


def usage_on() -> bool:
    """A sitting regular's points read into his teammates' (step AJY) unless the switch says off."""
    import os
    return os.environ.get(USAGE_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def defence_on() -> bool:
    """A sitting regular's steals-and-blocks read into his teammates' (step AKC) unless the switch says off."""
    import os
    return os.environ.get(DEFENCE_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def vacated_share(team: str, out: list, hist: dict, days: list, stat: str = "pts") -> tuple[float, list]:
    """``(share, names)``: the ruled-out regulars' share of the club's ``stat`` (points, or assists for step AKB) over
    its last `USAGE_SHARE_GAMES` games. ``out`` the club's ruled-out names (nba_build.absences), ``hist`` the board's
    histories (``by_week`` per man), ``days`` the club's game dates newest first (nba_build.club_days)."""
    if not out or not days:
        return 0.0, []
    last5, last10 = list(days[:USAGE_REGULAR_GAMES]), list(days[:USAGE_SHARE_GAMES])
    team_total = 0.0
    for h in hist.values():
        if h.get("team") != team:
            continue
        weeks = h.get("by_week") or {}
        team_total += sum(float((weeks.get(d) or {}).get(stat) or 0.0) for d in last10)
    if team_total <= 0:
        return 0.0, []
    share, names = 0.0, []
    for name in out:
        weeks = (hist.get(name) or {}).get("by_week") or {}
        big = sum(1 for d in last5 if float((weeks.get(d) or {}).get("min") or 0.0) >= USAGE_REGULAR_MIN)
        if big < USAGE_REGULAR_OF:
            continue
        mine = sum(float((weeks.get(d) or {}).get(stat) or 0.0) for d in last10)
        if mine > 0:
            share += mine / team_total
            names.append(name)
    return min(share, 0.6), names


def usage_factor(league: str, stat: str, vacated: float, names: list | None = None,
                 mix: dict | None = None) -> tuple[float, str | None]:
    """``(multiplier, note or None)``: points ``1 + lift * vacated``; a combo holding points moves by its points part
    (his mix); the NBA's steals and blocks ``1 + DEFENCE_LIFT * vacated`` (a drop, step AKC); every other market 1.0."""
    lg = str(league or "").lower()
    if not vacated or vacated <= 0:
        return 1.0, None
    d_lift = (DEFENCE_LIFT.get(lg) or {}).get(stat)
    if d_lift is not None:
        if not defence_on():
            return 1.0, None
        mult = round(1.0 + d_lift * vacated, 4)
        if abs(mult - 1.0) < 0.005:
            return 1.0, None
        who = ", ".join((names or [])[:3]) or "A regular"
        what = {"stl": "steal", "blk": "block"}.get(stat, "record")
        return mult, (f"{who} out tonight ({vacated:.0%} of the team's points over its last {USAGE_SHARE_GAMES}) — "
                      f"{(mult - 1) * 100:+.0f}% on the projection (measured: the rest {what} less a minute when a "
                      f"regular sits)")
    lift = USAGE_LIFT.get(lg)
    if not lift or not usage_on():
        return 1.0, None
    if stat == "pts":
        part = 1.0
    elif stat in _POINTS_COMBOS and mix:
        total = sum(max(0.0, float(mix.get(p) or 0.0)) for p in _POINTS_COMBOS[stat])
        part = max(0.0, float(mix.get("pts") or 0.0)) / total if total > 0 else 0.0
    else:
        return 1.0, None
    mult = round(1.0 + lift * vacated * part, 4)
    if abs(mult - 1.0) < 0.005:
        return 1.0, None
    who = ", ".join((names or [])[:3]) or "A regular"
    return mult, (f"{who} out tonight ({vacated:.0%} of the team's points over its last {USAGE_SHARE_GAMES}) — "
                  f"{(mult - 1) * 100:+.0f}% on the projection (measured: the rest score more a minute when a regular "
                  f"sits)")


#: A SITTING REGULAR'S ASSISTS (step AKB, 30 November 2026). The points step (AJY) hands a ruled-out regular's share of
#: the club's points to the men who play; the passes he makes went nowhere. On five NBA seasons of box scores
#: (2022-2026), each held out, with minutes as played: a teammate's assists ran ``1 + lift * vacated`` past his recent
#: rate, ``vacated`` the ruled-out regulars' share of the club's ASSISTS over its last ten games (lift 0.18 to 0.20 in
#: every fold). Closer in every season for assists (0.06% to 0.48% of the error over every game, 0.13% to 0.96% in the
#: games with a regular out) and for rebounds + assists by its assists part (0.03% to 0.15%). Points + assists and the
#: three-stat combo were a hair worse in 2024 with it, the WNBA's assists were worse, and college's in 2022, so those
#: read as before. Rebounds and threes did not move with the share of rebounds or threes left.
#: Off without a deploy: ``sudo ./deploy/setenv.sh NBA_SITTING_ASSISTS off``.
ASSIST_LIFT = {"nba": 0.19}
ASSIST_ENV = "NBA_SITTING_ASSISTS"
#: The markets that read it: assists alone, and rebounds + assists by its assists part.
ASSIST_MARKETS = {"ast": ("ast",), "reb_ast": ("reb", "ast")}


def assist_on() -> bool:
    """A sitting regular's assists read into his teammates' (step AKB) unless the switch says off."""
    import os
    return os.environ.get(ASSIST_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def assist_reads(league: str, stat: str) -> bool:
    """True where step AKB reads this league's market (the build reads the club's assists only then)."""
    return str(league or "").lower() in ASSIST_LIFT and stat in ASSIST_MARKETS and assist_on()


def assist_factor(league: str, stat: str, vacated: float, names: list | None = None,
                  mix: dict | None = None) -> tuple[float, str | None]:
    """``(multiplier, note or None)``: assists ``1 + lift * vacated`` (``vacated`` from ``vacated_share(...,
    stat="ast")``); rebounds + assists by its assists part (his mix); every other market 1.0."""
    lift = ASSIST_LIFT.get(str(league or "").lower())
    if not lift or not vacated or vacated <= 0 or stat not in ASSIST_MARKETS or not assist_on():
        return 1.0, None
    if stat == "ast":
        part = 1.0
    elif mix:
        total = sum(max(0.0, float(mix.get(p) or 0.0)) for p in ASSIST_MARKETS[stat])
        part = max(0.0, float(mix.get("ast") or 0.0)) / total if total > 0 else 0.0
    else:
        return 1.0, None
    mult = round(1.0 + lift * vacated * part, 4)
    if abs(mult - 1.0) < 0.005:
        return 1.0, None
    who = ", ".join((names or [])[:3]) or "A regular"
    return mult, (f"{who} out tonight ({vacated:.0%} of the team's assists over its last {USAGE_SHARE_GAMES}) — "
                  f"{(mult - 1) * 100:+.0f}% on the projection (measured: the rest pass for more a minute when a "
                  f"regular sits)")

def layoff_days(dates, game_date: str) -> int | None:
    """Days between the team's most recent logged game and tonight."""
    import datetime as _dt
    try:
        last = max(d for d in (dates or []) if d and d < game_date)
        a = _dt.date.fromisoformat(str(last)[:10])
        b = _dt.date.fromisoformat(str(game_date)[:10])
        return (b - a).days
    except (ValueError, TypeError):
        return None


def layoff_adjustment(days: int | None, stat: str) -> tuple[float, str | None]:
    """``(efficiency multiplier, caveat or None)`` for a first game back."""
    if not days or days < LAYOFF_DAYS:
        return 1.0, None
    import os
    table = dict(LAYOFF_EFF)
    if os.environ.get(LAYOFF_POINTS_ENV, "off").strip().lower() in ("on", "1", "yes", "true"):
        table.update(LAYOFF_EFF_SPEC_POINTS)
    mult = table.get(stat, 1.0)
    if mult == 1.0:
        return 1.0, (f"First game after a {days}-day layoff — measured: points, rebounds and assists read no "
                     f"lower after a long break")
    return mult, (f"First game after a {days}-day layoff — shooting "
                  f"efficiency dips before legs return, for the rested "
                  f"and the tournament-worn alike")


#: A SEASON'S FIRST GAMES (step ALG, 1 December 2026). In a man's first ten games of a season his twenty lean on last
#: season's, and the board's number ran high. On the NBA's walk, priced through the board as it stands (five seasons
#: of ESPN's box scores, the minutes decay and every other live read on both sides; the files' first season, with no
#: season behind it, left out), his points came in about 9% under it in his first five games of a season and 2% under
#: in the next five, his assists 9% and 1%, against level from his tenth game on. Points and assists times the factor
#: for how many of this season's games he has played before tonight, fitted on the other seasons, closer in every
#: held-out season (2023-2026) at the practice line and a book-like line, all and 20+ minute players, on today's
#: curve and the count curve, and in the squared error: assists at every size from an eighth to all of it, points
#: from an eighth to three quarters (all of it lost 2026's squared error among 20+ minute players). Each market reads
#: a size inside its passing range: points half of it (Brier 0.05% to 0.12% closer, squared error 0.07% to 0.17%,
#: the early games' own 0.9% to 1.4%), assists three quarters (0.03% to 0.17%, 0.10% to 0.34%, 0.9% to 2.1%).
#: On days the board reads a man's minutes base from this season's games alone (engine/nba/window, its other mode),
#: his games 3 to 9 already come down with it, so the factor stays off them (pipeline.project). Scored that way in
#: that mode, points and assists read closer in every season at every size (points at half: Brier 0.05% to 0.11%,
#: squared error 0.08% to 0.18%; assists at three quarters: 0.05% to 0.16%, 0.16% to 0.36%). Rebounds lost a season
#: at every size and threes passed only at an eighth and a quarter, so they keep their number; so do the combos (not
#: measured), college and the WNBA. His games are every club's he played minutes in, counted from the stored box.
#: Off without a deploy: ``sudo ./deploy/setenv.sh NBA_EARLY_SEASON off``.
#: Fitted on every scored season (2023-2026), each band shrunk n/(n+1500) toward the rest of the season.
EARLY_SEASON = {"nba": {"pts": (0.914, 0.981), "ast": (0.908, 0.990)}}
#: How far each market goes toward its fitted factor.
EARLY_WEIGHT = {"pts": 0.5, "ast": 0.75}
EARLY_ENV = "NBA_EARLY_SEASON"
#: His games this season before tonight: under five, then under ten.
EARLY_BANDS = (5, 10)


def early_on() -> bool:
    """A season's first games read their measured factor (step ALG) unless the switch says off."""
    import os
    return os.environ.get(EARLY_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def season_games(conn, league: str, date: str) -> dict | None:
    """``{player: games he played minutes in this season before date}``, every club's, from the stored box (step
    ALG); None where the league reads no early-season factor, the switch is off, or the box cannot be read.

    THIS SEASON'S ROWS ALONE, AND ONCE (29 December 2026). The index files a market's rows by day, not by season, so
    a count that named only the season looked up every season's minutes to keep this one's, on every build: the lap it
    is in took 13.7 and 6.5 seconds of the NBA's on the box, 0.1 of college's, which does not count them. It starts at
    the season's first day now (`window.first_day`), and is kept until a game of the season is added or the day
    turns (engine/logcache)."""
    sport = str(league or "").lower()
    if sport not in EARLY_SEASON or not early_on():
        return None
    from .. import logcache, seasons
    from . import window
    try:
        day = str(date)[:10]
        season = seasons.season_of(sport, day)
        return logcache.memo(conn, "hoops_season_games", sport, (season,), lambda: {r[0]: int(r[1]) for r in conn.execute(
            "SELECT player, COUNT(DISTINCT period) FROM player_game_logs WHERE sport=? AND market='min' AND season=? "
            "AND period >= ? AND period < ? AND value > 0 GROUP BY player",
            (sport, season, window.first_day(sport, season), day))},
            code=(__file__, window.__file__, seasons.__file__), extra=[day])
    except Exception:                                     # noqa: BLE001 — no box, no factor
        return None


def early_factor(league: str, stat: str, games) -> tuple[float, str | None]:
    """``(multiplier, note or None)`` for a man ``games`` games into his season (step ALG): his band's measured
    factor, as far as the market's EARLY_WEIGHT. 1.0 where the league or market was not measured, from his tenth game
    on, with no count, or with the switch off."""
    tab = (EARLY_SEASON.get(str(league or "").lower()) or {}).get(stat)
    if not tab or games is None or not early_on():
        return 1.0, None
    try:
        n = int(games)
    except (TypeError, ValueError):
        return 1.0, None
    for band, upto in enumerate(EARLY_BANDS):
        if 0 <= n < upto:
            mult = round(tab[band] ** EARLY_WEIGHT[stat], 4)
            game = "His first game of the season" if n == 0 else f"Game {n + 1} of his season"
            return mult, (f"{game} — a man's first games of a season run under a number that still leans on last "
                          f"season's ({(mult - 1) * 100:+.0f}% on the projection; measured)")
    return 1.0, None


def star_tax(stat: str, side: str, proj: float,
             tune_key: str = "wnba") -> tuple[float, str | None]:
    """``(extra required edge, reason or None)`` — §7's rule set."""
    if (tune_key or "").lower() != "wnba" or stat not in ("pts", "pra"):
        return 0.0, None
    marquee = proj >= (MARQUEE_PROJ_PTS if stat == "pts"
                       else MARQUEE_PROJ_PTS * 1.3)
    if not marquee:
        return 0.0, None
    if side == "OVER":
        return STAR_TAX_EDGE, ("Star tax — marquee overs carry the "
                               "public's shade, so this one must clear an "
                               "extra point of edge")
    return 0.0, ("Star tax works FOR this bet — marquee unders carry a "
                 "structural subsidy from the public's over money")
