"""The prior-season carry — giving weeks 1-3 a baseline without faking one.

THE HOLE THIS FILLS
-------------------
``player_game_logs`` keeps only ``0 < wk < upto_week`` — one season, no
cross-season carry anywhere — and ``build_slate`` skips any player with
fewer than three logs. Week 1 has zero prior weeks, week 2 has one, week 3
has two. Measured on the cached 2025 season:

    week 1: 0 props   week 2: 0 props   week 3: 0 props   week 4: 235 props

So the NFL prop board switched itself off for the first three weeks of
every season, which for 2026 is Sep 9 to Oct 1. The game-level board was
never affected — ``build_games`` needs only the schedule.

WHAT WAS MEASURED BEFORE ANY OF THIS WAS WRITTEN
------------------------------------------------
Fitted on 2024 → 2025 weeks 1-3, REG only: given a player's last season,
how well does it predict his first three games of the next one, and what
shrink toward the positional mean minimises the error?

The answer, sweeping ``k`` in ``w = n/(n+k)`` and scoring MAE:

    market       best k     MAE k=0    MAE k=2    MAE k=inf
    pass_yds        2        50.53      50.18       54.46
    rush_yds        0        16.64      16.64       26.82
    rec_yds         2        14.96      14.88       20.76
    receptions      2         1.10       1.09        1.64

Two things come out of that, and the first one corrected the plan:

* **A carried season should be used at close to face value.** The shrink
  that helps is tiny — at 17 games ``k=2`` pulls only 11% toward the
  positional mean, and the gain is under 1%. Shrinking all the way to the
  positional mean (``k=inf``) costs 39% on receiving yards. The original
  design assumed a stale season needed heavy regression; measured, that
  would have made the projection materially worse.

* **The shrink is nearly cosmetic and is kept for the thin cases.** Its
  real work is at low ``n``, where ``n/(n+2)`` pulls harder on its own.

``PRIOR_GAMES`` is therefore 2.0 and ``MIN_PRIOR_GAMES`` is 6, at which
floor k=2 was fractionally the best of the sweep (14.27 vs 14.33 at k=0).

THE RESET GATE, AND WHY IT WARNS RATHER THAN DELETES
-----------------------------------------------------
§5's reset rule says a trade or a coordinator change resets the sample and
the stale games should be discarded. ``engine/reset.py`` implements that
for MID-SEASON changes, where discarding leaves you the games since.

The offseason case is not the same shape, and the difference matters: an
offseason trade leaves NOTHING to project from, so "discard" means the
player drops off the board entirely — the exact failure this module
exists to fix. That is a real cost, so it needed evidence, and the
evidence does not support paying it:

* Raw MAE said movers were BETTER than stayers for receivers (12.00 vs
  14.96), which is only the level confound — movers averaged 30.1 yards
  against 36.8, and MAE is not scale-free.
* Level-matched on relative error, inside baseline-median halves, the
  comparison is inconsistent in both directions: rec_yds -46% / -0%,
  receptions -6% / +20%, rush_yds -12% / +11%, pass_yds +88% / -43%. The
  cells suggesting movers are worse are n=6, n=6 and n=18, and each is
  contradicted by a cell of similar or greater size going the other way.
* Fitting the shrink separately for movers returns the SAME k=2. If a
  changed team really made last season stale, movers would want more
  shrink than stayers. They do not.

So an offseason reset is **detected and reported, not applied**. The
player keeps his carried baseline and the card says he changed teams or
his coach did, which tells the reader the true thing without deleting 23%
of the receiver board (42 of 182) on a hypothesis this data refuses to
support.

``DISCARD_ON_RESET`` exists so that decision can be revisited rather than
rediscovered. Flipping it to True is justified when there is a per-market
sample of movers large enough to separate them from stayers on relative
error at matched baseline level — roughly 60+ movers in one market, which
is three or four seasons of accumulation, not one.

WHAT IS AND IS NOT DETECTABLE ACROSS AN OFFSEASON
--------------------------------------------------
* **Team change** — the current roster's team against the player's last
  team in the prior season's logs. Clean and complete.
* **Head-coach change** — from the schedule feed, which carries a coach on
  every row for both seasons. A PROXY for "coordinator change", the same
  under-detecting proxy ``reset.py`` already documents.
* **Role change** — NOT detectable. It needs snap share, and the current
  season has no snaps until it has games. Under-detection, never false
  detection, exactly as in ``reset.py``.

Rookies DID need a case, and it was the one that went unseen. A player
with no carry — a rookie, or anyone with fewer than ``MIN_PRIOR_GAMES``
last season (a torn ACL in week 4) — was dropped until his third game.
See THIN SAMPLES below.

THIN SAMPLES (Ethan, 2026-09-23: "some players are not showing up for nfl
like we are missing players")
--------------------------------------------------------------------------
The 2026 week 3 board had no Malik Nabers (four 2025 games, then the knee)
and no Malachi Fields, Carnell Tate, Jeremiyah Love, KC Concepcion — 23
players among their teams' top three by volume, every one of them with
real games this season, each off the board because he had one or two of
them and no carry.

Measured on 2023-2025, weeks 2-3, every such player in
``top_players_for_week`` (``thin_for``): his next game against his own
one or two, pulled toward the positional mean by ``n/(n+k)``:

    market       n     k=0 own          k=1               carried players
    pass_yds     34    rel .29  ×1.16   rel .24  ×1.13    rel .23
    rec_yds     233    rel .68  ×1.07   rel .67  ×1.06    rel .61
    receptions  233    rel .66  ×1.01   rel .63  ×1.02    rel .53
    rush_yds     97    rel .76  ×1.23   rel .77  ×1.00    rel .58-.63

(rel = mean absolute error over the mean; ×y/p = actual over projected.)
k=1 is as good or better everywhere and takes the rookie backs' 23% under-
projection out, so ``THIN_PRIOR_GAMES`` is 1.0. They predict a little
worse than a carried season and nowhere near worse enough to hide them,
so they are BUILT, the card says what the number stands on, and — like an
offseason mover — they are not STAKED on the edge board while that is all
there is (``STAKE_ON_THIN``).

EARLY SEASON ONLY (``THIN_UPTO_WEEK``). From week 4 a player still under
three games but ranked top-three by volume is almost always a fringe man
(6.3 receiving yards a game, n 115), whom the pull toward the positional
mean over-projects by 60%; the real starters who missed a game are 4-15
a market, too few to measure. Week 4 on stands as it was.

RE-MEASURED ON FOUR SEASONS the same night (2022-2025, 2021 fetched as
2022's prior), because the question was "should a starter back from a
missed game stay on the board past week 3":

    weeks 2-3, k=1     pass .22  rec yds .68  catches .63  rush .78 ×0.98
    week 4+, a real role (per-game volume at a starter's level):
                  n    own games       k=1          pooled with last season
    rec_yds      22    1.07 ×0.82    0.99 ×0.88    1.07 ×0.80
    receptions   22    0.97 ×0.64    0.90 ×0.70    0.95 ×0.63
    rush_yds     13    0.48 ×0.83    0.50 ×0.92    0.55 ×0.77
    pass_yds      5    0.30 ×0.84    0.24 ×0.87    0.38 ×0.84

The early rule holds with a fourth season in it. The late case does not
earn a rule: a receiver back with one or two games misses by his whole
average and produces 12-36% LESS than those games say, under every
construction tried — building him would put a confident, inflated number
on the Most Likely board. He waits for his third game, as before.

Standard library only. Reads the same cached nflverse feeds as the rest.
"""

from __future__ import annotations

from .models import GameLog

#: The k in ``w = n/(n+k)`` — how hard a carried season is pulled toward
#: the positional mean. Fitted on 2024 → 2025 weeks 1-3; see the module
#: docstring for the sweep this came from.
PRIOR_GAMES = 2.0

#: Fewest prior-season games that count as a season worth carrying. Below
#: this the player is left off rather than projected from a cameo.
MIN_PRIOR_GAMES = 6

#: Detected offseason resets warn on the card. They do not delete the
#: sample — the measurement behind that decision is in the docstring, as is
#: the evidence that would justify flipping this.
DISCARD_ON_RESET = False

#: …but they are not STAKED either. A mover keeps his baseline and stays on
#: the board; he just cannot become a recommended bet while that baseline is
#: the only thing we have.
#:
#: This is deliberately NOT a claim that movers are worse — the fit says the
#: opposite, or rather says it cannot tell, which is the point. n is 9 to 42
#: per market, and a 20% degradation would be invisible at that size. So the
#: measurement licenses keeping them on the board (there is no evidence they
#: are bad) and does not license staking them (there is no evidence they are
#: fine). Those are different questions and the honest answer differs.
#:
#: The asymmetry decides it: a bet not taken costs nothing, a bet taken on a
#: baseline describing a job the player no longer holds costs money. Weeks
#: 1-3 are also where the model is least checkable — nflguard needs 25
#: settled bets before it can say anything at all — so this is the stretch
#: where caution is cheapest.
STAKE_ON_RESET = False

#: The k in ``n/(n+k)`` for a thin sample — one or two games this season
#: and no carry. Fitted on 2023-2025 weeks 2-3; see THIN SAMPLES above.
THIN_PRIOR_GAMES = 1.0
#: The latest board week the thin rule builds for (weeks 2 and 3).
THIN_UPTO_WEEK = 3
#: Games that stand behind the positional anchor, for compute_form's
#: "a prior measured over almost nothing is not a prior" check: it is the
#: mean of qualified players' season means, each over MIN_PRIOR_GAMES or
#: more, so at least a season.
THIN_ANCHOR_GAMES = 17
#: Shown, not staked — the same answer, for the same reason, as a mover.
STAKE_ON_THIN = False

#: LAST SEASON, FROM WEEK 4 ON (2026-10-12). Ethan's four reports on
#: Bills @ Rams all leaned on last season ("2025: 6+ catches in 13 of 16
#: games", "1,533 yards, about 90 a game"); the model stopped reading it
#: the moment a player had three games this season, and its widest
#: misses against the market that night were exactly where the two
#: seasons disagree — Kyren Williams 5.8 catches projected off a 6- and a
#: 10-catch game (2.1 a game in 2025, the market's line 3.5), Keon
#: Coleman 62 receiving yards (34 a game in 2025, line 36.5).
#:
#: So from week 4 a player's form is pulled toward his own last-season
#: per-game number — compute_form's existing shrink, w = n/(n+k), with
#: last season's games behind the anchor (MIN_PRIOR_GAMES or more, the
#: carry's floor; a quarterback's real games only, as player_game_logs
#: reads his season). MEASURED (`python3 seasonpriorfit.py`, 2022-2025,
#: every player-game from week 4 with three games this season, through
#: compute_form's own prior path): k fitted on three seasons, squared
#: error on the fourth, each season in turn. THE BAR, set before the run:
#: a market ships only if the held-out error falls in every season.
#:
#:     rec_yds     k 6     +7.8%  +6.5%  +5.1%  +5.6%
#:     receptions  k 4     +4.9%  +5.3%  +4.6%  +4.2%
#:     rush_yds    k 2     +3.4%  +2.2%  +2.7%  +2.9%
#:     rush_att    k 1.5   +2.2%  +2.1%  +2.1%  +1.2%
#:     pass_yds    k 10    +9.4%  +7.0% +11.0%  +1.2%
#:     pass_att    k 10   +12.2%  +6.3%  +9.6%  +4.5%
#:     pass_cmp    k 8     +9.5%  +5.6%  +9.5%  +4.0%
#:     rush_rec_yds k 2    +2.5%  +1.3%  +2.4%  +3.1%
#:     pass_rush_yds —     +8.9%  +7.8%  +9.9%  -1.6%   fails (2025)
#:
#: Every market but a quarterback's passing + rushing yards passes; k is
#: the one fitted on all four seasons. (A first
#: run that let a backup's relief appearances into his "last season"
#: failed the passing markets in 2024 — a starter pulled toward a mop-up
#: man's numbers. Read as the board reads a quarterback, they pass.) At
#: week 5 a receiver's yards are 40% this season and 60% last; by week 12
#: it is 65/35. Markets not in the table — passing + rushing yards,
#: kicking, tackles, interceptions — keep the season-only form.
SEASON_PRIOR_GAMES = {"rec_yds": 6.0, "receptions": 4.0, "rush_yds": 2.0, "rush_att": 1.5,
                      "pass_yds": 10.0, "pass_att": 10.0, "pass_cmp": 8.0, "rush_rec_yds": 2.0}
#: ...and only for a player at least this involved THIS season (his form
#: without the anchor), the population the measurement scored. A man whose
#: role has shrunk — 3 receiving yards a game after a 50-yard season — was
#: never in it, and pulling him back to last season's job is a guess the
#: bar never saw (Jauan Jennings, 3.1 -> 27.2 on the first local build).
#: ...and only at the positions it was measured on, where seasonpriorfit
#: scored only some (its MARKETS): a market not named here was measured
#: on every position that carries it. A quarterback's carries went on the
#: board 2026-10-14 (sources/nflverse, marketfit's round three) with the
#: anchor measured on backs alone, so his read this season's real games
#: only until the anchor is measured on quarterbacks.
SEASON_PRIOR_POSITIONS = {"rush_att": ("RB",)}


def prior_measured(market: str, position: str) -> bool:
    """Was the season anchor for this market measured at this position?"""
    allowed = SEASON_PRIOR_POSITIONS.get(market)
    return allowed is None or str(position or "").upper() in allowed


SEASON_PRIOR_FLOOR = {"rec_yds": 15.0, "receptions": 1.5, "rush_yds": 15.0, "rush_att": 5.0,
                      "pass_yds": 120.0, "pass_att": 18.0, "pass_cmp": 12.0, "rush_rec_yds": 30.0}

#: …AND IN THE USAGE BRIDGE, for these markets (measured 2026-10-12,
#: `python3 bridgefit.py`). The bridge — recent opportunities × this
#: season's efficiency, engine/projection.USAGE_PRIOR_GAMES — reads this
#: season only, so at four games it supplied half the base with no last
#: season in it, and the measured pull above reached the board about
#: half as hard as measured. The candidate added no number: the bridge's
#: estimate pulled toward last season by the same n/(n+k), under the
#: same condition (the form was shrunk). Squared error cut, each season:
#:
#:                 2022   2023   2024   2025 |  2017   2018   2019   2020   2021
#:   receptions   +1.32  +1.16  +0.71  +0.82 | +0.33  +0.30  +1.15  +0.66  +1.00
#:   rec_yds      +1.84  +1.40  +0.42  +0.79 | +0.77  +0.59  +1.06  +1.60  +0.50
#:   rush_yds     +1.29  +0.27  +0.57  +0.35 | +0.92  +1.28  +1.02  +0.19  +0.53
#:   pass_yds     +2.53  +0.68  +2.35  −0.62 | +0.26  −0.87  +3.31  +0.34  +2.61
#:
#: The bar, set before the run: every season 2022-2025 improves and at
#: most one of 2017-2021 is worse. Passing yards fails 2025 and keeps its
#: bridge as it was.
BRIDGE_SEASON_MARKETS = frozenset({"receptions", "rec_yds", "rush_yds"})

#: Kinds of offseason reset, reusing reset.py's vocabulary so a reader sees
#: one set of labels across both rules.
TRADE = "team change"
COACH = "coach change"


def shrink_weight(n: int, prior_games: float = PRIOR_GAMES) -> float:
    """``n/(n+k)`` — the weight the player's own carried mean keeps.

    1.0 would be face value, 0.0 the positional mean alone. At the fitted
    k=2 a full 17-game season keeps 0.89 of itself.
    """
    if n <= 0:
        return 0.0
    return n / (n + prior_games)


def positional_means(rows: list[dict], market: str) -> dict[str, float]:
    """Mean value per position for one market — the anchor of the shrink.

    Built from the SAME season being carried, so it describes the league
    the player was actually in rather than an average from somewhere else.

    The construction is the mean of QUALIFIED PLAYERS' SEASON MEANS, not
    the mean of every player-game row, and the two are not the same
    number. Averaging rows lets every backup who threw four passes in
    garbage time vote: measured on 2025, that pulled the QB anchor to
    184.1 against 196.7 for the players who actually held a job — 38 of
    the 81 quarterbacks in the feed cleared ``MIN_PRIOR_GAMES``.

    It matters because ``PRIOR_GAMES`` was FITTED against this
    construction. Shipping the row-mean instead would leave the constant
    calibrated for an anchor the code no longer computes, which is a
    silent kind of wrong — the shrink would still look fitted and would
    be pulling somewhere else.
    """
    from .sources.nflverse import _s, _regular_season, board_position, stat_value

    per_player: dict[tuple, list[float]] = {}
    for r in _regular_season(rows):
        pos = board_position(r)
        name = _s(r, "player_display_name", "player_name", "full_name")
        if not pos or not name:
            continue
        per_player.setdefault((pos, name), []).append(stat_value(r, market))

    buckets: dict[str, list[float]] = {}
    for (pos, _name), vals in per_player.items():
        if len(vals) < MIN_PRIOR_GAMES:
            continue
        buckets.setdefault(pos, []).append(sum(vals) / len(vals))
    return {p: sum(v) / len(v) for p, v in buckets.items() if v}


def positional_means_all(rows: list[dict], markets) -> dict[str, dict[str, float]]:
    """``{market: positional_means(rows, market)}`` for every market, in
    one walk of the season's rows.

    FOURTEEN WALKS OF ONE SEASON (10 November). The NFL build's slate stage
    took 14 to 19 seconds a build on 9 November; on a copy of the same
    files here, 2.2 of its 5.1 seconds were this mean, worked out once per
    market: last season's whole regular season filtered, and each row's
    position and name read, fourteen times over, for a season that does
    not change. Each row is read once now, its value taken in every
    market. Each market's players are met in the same order and their
    numbers summed in the same order, so every mean is the float
    `positional_means` gives."""
    from .sources.nflverse import _s, _regular_season, board_position, stat_value

    markets = list(markets)
    per_player: dict[tuple, list[list[float]]] = {}
    for r in _regular_season(rows):
        pos = board_position(r)
        name = _s(r, "player_display_name", "player_name", "full_name")
        if not pos or not name:
            continue
        lists = per_player.get((pos, name))
        if lists is None:
            lists = per_player[(pos, name)] = [[] for _ in markets]
        for i, market in enumerate(markets):
            lists[i].append(stat_value(r, market))

    out: dict[str, dict[str, float]] = {}
    for i, market in enumerate(markets):
        buckets: dict[str, list[float]] = {}
        for (pos, _name), lists in per_player.items():
            vals = lists[i]
            if len(vals) < MIN_PRIOR_GAMES:
                continue
            buckets.setdefault(pos, []).append(sum(vals) / len(vals))
        out[market] = {p: sum(v) / len(v) for p, v in buckets.items() if v}
    return out


def carried_logs(rows: list[dict], player: str, market: str) -> list[GameLog]:
    """One player's prior-season games, tagged ``prior=True``.

    Most recent first, like ``player_game_logs``, but the weeks belong to
    the PREVIOUS season — which is why every one of them carries the flag.
    Anything comparing these weeks against a current-season week without
    checking ``prior`` is reading last September as though it were this
    one.
    """
    from .sources.nflverse import _f, _s, _regular_season, quarterbacked, stat_value

    out = []
    for r in _regular_season(rows):
        name = _s(r, "player_display_name", "player_name", "full_name")
        if name != player:
            continue
        wk = int(_f(r, "week", default=0))
        if wk <= 0:
            continue
        if not quarterbacked(r, market):
            continue            # a relief appearance is not a start (nflverse.QB_START_ATTEMPTS)
        out.append(GameLog(week=wk, opponent=_s(r, "opponent_team", "opponent"),
                           value=stat_value(r, market), home=True, prior=True))
    out.sort(key=lambda g: g.week, reverse=True)
    return out


def last_teams(rows: list[dict]) -> dict[str, str]:
    """``{player: the team he finished the prior season with}``.

    The last week wins, so a player traded mid-way through the prior season
    is compared from where he ended up rather than where he started.
    """
    from .sources.nflverse import _f, _s, _regular_season

    seen: dict[str, tuple[int, str]] = {}
    for r in _regular_season(rows):
        name = _s(r, "player_display_name", "player_name", "full_name")
        team = _s(r, "recent_team", "team")
        if not name or not team:
            continue
        wk = int(_f(r, "week", default=0))
        if name not in seen or wk >= seen[name][0]:
            seen[name] = (wk, team)
    return {p: t for p, (_w, t) in seen.items()}


def head_coaches(schedules: list[dict], season: int) -> dict[str, str]:
    """``{team: head coach}`` for a season, taking the LAST week's coach.

    The last week rather than the first because a team that changed coach
    mid-season carries the new one into the offseason, and that is the
    comparison an offseason change is asking about.
    """
    from .sources.nflverse import _s

    seen: dict[str, tuple[int, str]] = {}
    for r in schedules:
        if _s(r, "season") != str(season) or _s(r, "game_type", default="REG") != "REG":
            continue
        try:
            wk = int(_s(r, "week", default="0") or 0)
        except (TypeError, ValueError):
            continue
        for side in ("home", "away"):
            team, coach = _s(r, f"{side}_team"), _s(r, f"{side}_coach")
            if not team or not coach:
                continue
            if team not in seen or wk >= seen[team][0]:
                seen[team] = (wk, coach)
    return {t: c for t, (_w, c) in seen.items()}


def offseason_coach_changes(schedules: list[dict], season: int) -> dict[str, tuple]:
    """``{team: (old_coach, new_coach)}`` between ``season-1`` and ``season``.

    A team missing from either season is not a change — it is a gap in the
    feed, and reporting it as a reset would be a false detection.
    """
    was = head_coaches(schedules, season - 1)
    now = head_coaches(schedules, season)
    return {t: (was[t], now[t]) for t in now
            if t in was and was[t] != now[t]}


def build_index(prior_rows: list[dict], roster: dict[str, dict],
                schedules: list[dict], season: int) -> dict:
    """Everything the carry needs, resolved once for the whole slate."""
    return {
        "last_teams": last_teams(prior_rows),
        "roster": roster,
        "coach_changes": offseason_coach_changes(schedules, season),
        "season": season,
    }


def reset_for(index: dict, player: str) -> tuple | None:
    """``(kind, detail)`` if this player's prior season describes a
    different job now, else None.

    Team change beats coach change: a player who moved to a team that also
    changed coach has moved, and saying so is more use than naming the
    coach of a building he has never worked in.
    """
    was = (index.get("last_teams") or {}).get(player)
    entry = (index.get("roster") or {}).get(player) or {}
    now = entry.get("team") or ""
    if was and now and was != now:
        return (TRADE, f"joined {now} from {was}")
    changes = index.get("coach_changes") or {}
    if now and now in changes:
        old, new = changes[now]
        return (COACH, f"{now} changed head coach ({old} → {new})")
    return None


def carry_for(index: dict, prior_rows: list[dict], player: str, market: str,
              pos_means: dict[str, float]) -> dict | None:
    """The carried sample for one player and market, or None.

    Returns the logs, the weight the shrink leaves on his own mean, the
    anchor it is shrunk toward, and any reset that was detected. The
    CALLER applies the shrink to the projection rather than to the log
    values: shrinking each value toward a constant would shrink the
    variance too, and a carried season should not come out looking more
    certain than a played one.
    """
    logs = carried_logs(prior_rows, player, market)
    if len(logs) < MIN_PRIOR_GAMES:
        return None
    hit = reset_for(index, player)
    if hit and DISCARD_ON_RESET:
        return None
    entry = (index.get("roster") or {}).get(player) or {}
    pos = (entry.get("position") or "").upper()
    anchor = pos_means.get(pos)
    own = sum(g.value for g in logs) / len(logs)
    return {
        "logs": logs,
        "games": len(logs),
        "weight": shrink_weight(len(logs)),
        "own_mean": own,
        "anchor": anchor,
        "position": pos,
        "team": entry.get("team") or "",
        "reset": hit,
        "season": index.get("season", 0) - 1,
    }


def thin_for(logs: list, prior_rows: list[dict], player: str, market: str,
             position: str, pos_means: dict[str, float], upto_week: int) -> dict | None:
    """The early-season build for a player with one or two games and no
    carry, or None. ``baseline`` is his own mean pulled toward the
    positional mean by n/(n+THIN_PRIOR_GAMES); ``anchor`` is what
    compute_form shrinks the projection toward, the same way."""
    n = len(logs)
    if n < 1 or upto_week > THIN_UPTO_WEEK:
        return None
    own = sum(g.value for g in logs) / n
    anchor = pos_means.get(position)
    w = n / (n + THIN_PRIOR_GAMES) if anchor else 1.0
    return {
        "games": n,
        "prior_games": len(carried_logs(prior_rows, player, market)) if prior_rows else 0,
        "weight": w,
        "own_mean": own,
        "anchor": anchor,
        "baseline": w * own + (1.0 - w) * (anchor or own),
        "position": position,
    }


def shrunk_mean(carry: dict) -> float:
    """The carried baseline after the fitted pull toward the positional mean."""
    anchor = carry.get("anchor")
    own = carry.get("own_mean", 0.0)
    if anchor is None:
        return own
    w = carry.get("weight", 1.0)
    return w * own + (1.0 - w) * anchor


def his_key(player: str, club: str = "") -> str:
    """Where a man's entry goes in a report keyed by name: his name, or
    "Name (CLUB)" when ``club`` is given because two men share the name
    (sources/nflverse.shared_names). Whoever looks up the bare name then
    finds neither man, never the wrong one."""
    return f"{player} ({club})" if club else player


def entry_for(bucket: dict, player: str, team: str) -> dict | None:
    """His entry in such a report, never the other man's."""
    return bucket.get(his_key(player, team)) or bucket.get(player)


def decorate(recommendations: list[dict], report: dict) -> int:
    """Say on the card that this number came from last season, and why.

    A carried projection that looks identical to a played one is the whole
    risk of this feature. Every recommendation built on carried games says
    so, and a detected reset says that too.
    """
    carried = report.get("carried") or {}
    n = 0
    for r in recommendations:
        entry = entry_for(carried, r.get("player"), r.get("team"))
        # ONCE PER ROW: nfl_build stamps the board before the Most Likely
        # check reads it (engine/boldcheck needs the team change) and again
        # after, for the rows built later.
        if not entry or r.get("carried"):
            continue
        season, games = entry.get("season"), entry.get("games")
        note = (f"Carried from {season}: no {season + 1} games yet, so this "
                f"projects from {games} game(s) last season, pulled "
                f"{(1 - entry.get('weight', 1.0)):.0%} toward the positional "
                f"mean")
        r.setdefault("warnings", []).append(note)
        r["carried"] = {k: entry.get(k) for k in
                        ("season", "games", "weight", "position")}
        hit = entry.get("reset")
        if hit:
            kind, detail = hit
            r["warnings"].append(
                f"Offseason {kind}: {detail}. Last season's games are still "
                f"in the average — there is nothing else yet — so treat this "
                f"as describing the old job, not the current one")
            r["carried"]["reset"] = {"kind": kind, "detail": detail}
            if not STAKE_ON_RESET and r.get("recommended"):
                # Shown, not staked. See STAKE_ON_RESET for why those are
                # different answers to different questions.
                r["recommended"] = False
                r["carried"]["held_back"] = True
                r["warnings"].append(
                    "Not staked while that is the only sample there is. It "
                    "stays on the board so the number is visible, but a bet "
                    "wants evidence about the job the player holds now")
        n += 1
    thin = report.get("thin") or {}
    for r in recommendations:
        entry = entry_for(thin, r.get("player"), r.get("team"))
        if not entry:
            continue
        games, pg = entry.get("games", 0), entry.get("prior_games", 0)
        why = ("none last season" if not pg
               else f"{pg} last season, too few to carry")
        pull = 1.0 - entry.get("weight", 1.0)
        r.setdefault("warnings", []).append(
            f"Only {games} game{'' if games == 1 else 's'} this season ({why}): projected from "
            + (f"{'it' if games == 1 else 'them'}, pulled {pull:.0%} toward the typical "
               f"{entry.get('position') or 'player'}" if pull > 0 else f"{'it' if games == 1 else 'them'}"))
        r["thin"] = {k: entry.get(k) for k in ("games", "prior_games", "weight", "position")}
        if not STAKE_ON_THIN and r.get("recommended"):
            r["recommended"] = False
            r["thin"]["held_back"] = True
            r["warnings"].append("Not staked on so few games. It stays on the board so the number "
                                 "is visible")
        n += 1
    return n
