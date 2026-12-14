"""What each basketball defence gives up, per game, in the prop stats.

The NFL has had its defence-versus-position read since 2026-09-23 (engine/
defensevs), college and MLB theirs since; basketball had one number — a
team's points allowed per game — and nothing under a pick said whom the
player was facing. This is the basketball read the data supports:

    for every defence, per GAME, the points, rebounds, assists and threes
    its opponents' players put up against it, against the league's
    average, walk-forward (only games before the one being priced), and
    shrunk toward average by how many games it rests on:

        factor = 1 + (raw - 1) * games / (games + SHRINK_GAMES)

WHY NOT BY POSITION. The logs carry a starter flag, not a position: the
league's box score names a position for the five starters only and
nothing for the bench, so "what PHX gives up to centres" cannot be built
from what we ingest without guessing a position for most of the rows.
What a defence allows in each STAT is measurable today, and it is most of
what a position split would say — a leaky rebounding defence shows up in
rebounds allowed whoever grabs them.

HOW MUCH MOVES A NUMBER. How much of a defence's factor reaches ONE
player is a measured number in every league (defensevs.TRANSFER); here
`python3 hoopsdvpfit.py` measured it on the box's logs (2026-09-27, the
same walk-forward shape as `defensefit.py`), and `projection_mult` reads
it into each projection — see TRANSFER.

Per game, not per possession: we do not ingest possessions, so a fast
team's defence reads a little worse than it is. Said on the card.
"""
from __future__ import annotations

#: The stats every basketball prop board prices, and their words.
MARKETS = {"pts": "points", "reb": "rebounds", "ast": "assists", "fg3m": "threes",
           # Steals, blocks and turnovers (2026-10-14, `hoops.COUNTS`). What a
           # defence concedes in each is what its OPPONENTS record against it:
           # a steal is a ball it gave up, a block one of its shots sent back,
           # a turnover one its defence forced. Read into the NBA's
           # projection since 2026-10-14 (TRANSFER); the WNBA's only shown.
           "stl": "steals", "blk": "blocks", "tov": "turnovers"}

#: How the card says those three: "BOS give up 8.1 steals a game", never
#: "allow 8.1 steals". ``(verb phrase, the card's stat words)``.
SAID = {"stl": ("give up {pg} steals", "steals given up"),
        "blk": ("have {pg} shots blocked", "shots blocked"),
        "tov": ("force {pg} turnovers", "turnovers forced")}


def said(market: str, pg: float) -> str:
    """"allow 112.4 points", or the three's own words."""
    words = SAID.get(market)
    return words[0].format(pg=f"{pg:.1f}") if words else f"allow {pg:.1f} {MARKETS[market]}"

#: Games of evidence worth as much as the league's average (the shrink).
SHRINK_GAMES = 8

#: A defence needs this many games before it is ranked at all.
MIN_GAMES = 3

#: Fewer games than this this season and the card reads last season's.
SEASON_MIN_GAMES = 5

#: THE THREES A DEFENCE ALLOWS, READ FROM THE TRIES (step AJR, 30 November 2026). The threes a defence concedes are
#: the threes its opponents tried and the ones that happened to fall, and the falling is mostly the shooters' luck:
#: the same reason a player's own threes are rebuilt from his attempts (engine/nba/shooting). Measured on four NBA
#: seasons of ESPN's box scores (sportsdataverse, 2022-2026), against a player's recency base, each season held out,
#: at the board's full transfer: the defence's three-point TRIES allowed a game against the league's beat its
#: threes MADE allowed in four seasons and tied the fifth (squared error removed 0.35% against 0.19% in 2022, 0.16%
#: against 0.05% in 2023, 0.32% both in 2024, 0.31% against 0.23% in 2025, 0.29% against 0.18% this season). The
#: NBA's threes factor reads the tries; the card says both. Other leagues, and a season whose logs do not carry the
#: tries, read the makes as before. Off without a deploy: ``sudo ./deploy/setenv.sh NBA_THREES_FROM_TRIES off``.
#:
#: COLLEGE BASKETBALL TOO (step AJT, 30 November 2026). Five seasons of college box scores (2022-2026), the same
#: walk-forward read, each season held out: the tries at the whole lean beat today's makes at 0.89 in every season
#: (0.82% to 1.07% of the squared error against 0.76% to 1.01%). The WNBA's were mixed (better in three seasons,
#: worse in two), so its threes read the makes. One switch for both leagues.
TRIES_LEAGUES = ("nba", "cbb")
TRIES_ENV = "NBA_THREES_FROM_TRIES"
#: How much of the tries' factor reaches one player: the whole lean in both leagues (college's fit runs past 1.0 and
#: is capped, as every transfer is). A threes factor read from the makes keeps the league's TRANSFER.
TRIES_TRANSFER = {"nba": 1.0, "cbb": 1.0}
#: The share of the defence-games with threes made that must carry the tries before the read takes them.
TRIES_MIN_SHARE = 0.8
#: Columns summed beside the rated markets, read by one market's rating (the threes' tries).
ALSO = ("fg3a",)


def tries_on(sport: str) -> bool:
    """Does this league's threes factor read the tries a defence allows (`TRIES_LEAGUES`, the switch)?"""
    import os
    if str(sport or "").lower() not in TRIES_LEAGUES:
        return False
    return os.environ.get(TRIES_ENV, "on").strip().lower() not in ("off", "0", "no", "false")

#: How much of a defence's factor reaches one player's projection, per
#: league and market — MEASURED on the box, 2026-09-27 (hoopsdvpfit.py,
#: walk-forward, the slope of a player's result over his own baseline on
#: the defence's shrunk factor):
#:
#:     NBA 2024-25   points +1.52 ± 0.15   rebounds +1.44 ± 0.15
#:                   assists +1.13 ± 0.12  threes +1.13 ± 0.16
#:     WNBA 2021-26  points +0.79 ± 0.23   rebounds +0.78 ± 0.16
#:                   assists +1.28 ± 0.27  threes +0.89 ± 0.23
#:     NBA 2024-25   steals +1.40 ± 0.15   blocks +0.96 ± 0.15
#:     (2026-10-14)  turnovers +1.28 ± 0.14
#:
#: The three counts were measured once last season's box scores were read
#: again with them (runbook AG) and read in on Ethan's word the same night:
#: "yes count the defence for those three". The WNBA's logs hold them only
#: from 2026-10-13, so its three stay shown, not read, until measured.
#:
#: Every one clears two standard errors. Capped at 1.0 — the whole lean,
#: never more: a slope over 1 is the shrink doing its job (the factor is
#: pulled toward average, so the part that survives reads larger), and
#: reading more than a defence's whole lean into one player is a claim
#: the fit cannot make.
TRANSFER = {
    "nba": {"pts": 1.0, "reb": 1.0, "ast": 1.0, "fg3m": 1.0,
            "stl": 1.0, "blk": 0.96, "tov": 1.0},
    # The WNBA's points at the whole lean (step AJT, 30 November 2026):
    # five seasons of its box scores (2022-2026), walked a date at a time as
    # `ratings` reads and each season held out, fit the points' share past
    # 1.0 (capped), and the whole lean beat 0.79 in every season (0.24% to
    # 1.65% of the squared error against 0.23% to 1.41%). Its rebounds,
    # assists and threes fit where they stand.
    "wnba": {"pts": 1.0, "reb": 0.78, "ast": 1.0, "fg3m": 0.89},
    # Men's college basketball (2026-11-13) inherited the WNBA's damped
    # transfer until its own seasons were walked. Walked (step AJT, 30
    # November 2026): five seasons of college box scores (2022-2026), each
    # held out, fit points at 0.92-0.95 and rebounds at 0.98-1.02, and both
    # beat the inherited 0.79 and 0.78 in every season (points 0.60% to
    # 0.83% of the squared error against 0.60% to 0.81%; rebounds 0.79% to
    # 1.03% against 0.75% to 0.98%). Assists fit 1.0, as they stood; the
    # threes read the tries (TRIES_TRANSFER) and keep 0.89 on the makes.
    "cbb": {"pts": 0.93, "reb": 1.0, "ast": 1.0, "fg3m": 0.89},
}

#: THE COMBOS READ TONIGHT'S DEFENCE THROUGH THEIR PARTS (step AJT, 30 November 2026). Points + rebounds + assists
#: and the two-stat combos had no Matchup step at all: each part's defence was measured to reach a player, the sum's
#: never was. Read here as each part's own multiplier (its factor at its league's TRANSFER), weighted by the
#: player's own recent mix of the parts, so a rebounder's combo leans on the rebounds a defence allows. Measured on
#: five seasons of ESPN's box scores (sportsdataverse, 2022-2026), walked a date at a time as `ratings` reads, each
#: season held out, against a player's recency base: closer in every season, every combo and every league — the
#: NBA's points + rebounds + assists by 0.31% to 0.85% of the squared error and its two-stat combos by 0.23% to
#: 0.90%, college's points + rebounds + assists by 0.95% to 1.41%, the WNBA's by 0.22% to 1.36%. Off without a
#: deploy: ``sudo ./deploy/setenv.sh HOOPS_COMBO_DEFENCE off``.
COMBO_PARTS = {"pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"),
               "reb_ast": ("reb", "ast")}
COMBO_ENV = "HOOPS_COMBO_DEFENCE"
#: His mix of the parts: his newest twenty games at the recency weights the measurement read.
MIX_WEIGHTS = (0.60,) * 5 + (0.25,) * 5 + (0.15,) * 10


def combo_on() -> bool:
    """The combos read tonight's defence through their parts (step AJT) unless the switch says off."""
    import os
    return os.environ.get(COMBO_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def part_mix(hist: dict | None, market: str) -> dict | None:
    """``{part: his recency-weighted mean}`` over his newest twenty games for a combo market, from the history's
    per-stat lists (newest first, `nba_build.player_history`). None for a single stat, or a history without them."""
    parts = COMBO_PARTS.get(str(market or ""))
    if not parts or not isinstance(hist, dict):
        return None
    out = {}
    for part in parts:
        vals = [float(v) for v in (hist.get(part) or [])[:len(MIX_WEIGHTS)]]
        if not vals:
            return None
        w = MIX_WEIGHTS[:len(vals)]
        out[part] = sum(a * b for a, b in zip(w, vals)) / sum(w)
    return out


def reads(sport: str, market: str) -> bool:
    """Does tonight's defence reach this league's projection in this market: a measured transfer, or a combo whose
    parts all carry one (with the combo switch on)? The projection's chain shows a Matchup step only then."""
    lg = TRANSFER.get(str(sport or "").lower()) or {}
    if lg.get(market):
        return True
    parts = COMBO_PARTS.get(str(market or ""))
    return bool(parts) and combo_on() and all(lg.get(p) for p in parts)


#: THE DEFENCES BEHIND HIS BASE (step AJU, 30 November 2026). Tonight's defence is read against the league, but a
#: player's recent numbers were earned against defences too, and a college schedule is lopsided: a November base is
#: full of soft ones. His base is read back to an average schedule: tonight's multiplier over the minutes-weighted
#: mean of the multipliers his last twenty games' defences carry today (games this season; last season's and an
#: unrated opponent's read 1). Five college seasons of box scores (2022-2026), each held out, in the board's own form
#: (his per-minute rate times the minutes base): closer in every season in points (0.04% to 0.11% of the squared
#: error), rebounds (0.08% to 0.12%), assists (0.13% to 0.30%) and threes (0.08% to 0.24%). The NBA's balanced
#: schedule left its points and rebounds a hair worse in one season each, so college only. Off without a deploy:
#: ``sudo ./deploy/setenv.sh CBB_BASE_SCHEDULE off``.
SCHEDULE_LEAGUES = ("cbb",)
SCHEDULE_ENV = "CBB_BASE_SCHEDULE"
SCHEDULE_GAMES = 20


def schedule_on(sport: str) -> bool:
    """Does this league read its players' bases back to an average schedule (`SCHEDULE_LEAGUES`, the switch)?"""
    import os
    if str(sport or "").lower() not in SCHEDULE_LEAGUES:
        return False
    return os.environ.get(SCHEDULE_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def rated(rating: dict, opponent: str, market: str) -> bool:
    """Does tonight's defence carry a rating in this market (every part of a combo)?"""
    got = (rating or {}).get(opponent) or {}
    parts = COMBO_PARTS.get(str(market or ""), (market,))
    return all((got.get(p) or {}).get("factor") is not None for p in parts)


def base_schedule(sport: str, rating: dict, market: str, opps, minutes, dates, season: int,
                  mix: dict | None = None) -> float | None:
    """The minutes-weighted mean multiplier (`projection_mult` at today's ratings) of the defences behind his newest
    `SCHEDULE_GAMES` games: the schedule his base was earned against. A game from another season, or against an
    unrated defence, reads 1. None when the league does not read it or there is nothing to read.
    ``opps``/``minutes``/``dates``: the history's lists, newest first (`nba_build.player_history`)."""
    if not schedule_on(sport) or not opps or not minutes or not dates:
        return None
    from .seasons import season_of
    # WEIGHED AS HIS RATE IS (step AKF): where the rate leans to his newest games (engine/nba/recency, step AKD), the
    # schedule behind it leans the same way: closer in every college season for points, rebounds and assists.
    from .nba import recency as _recency
    rows = list(zip(opps, minutes, dates))[:SCHEDULE_GAMES]
    wts = _recency.weights([m for _o, m, _d in rows], _recency.half_life(sport, market))
    num = den = 0.0
    for (opp, mins, day), w in zip(rows, wts):
        try:
            mins = float(mins or 0.0)
        except (TypeError, ValueError):
            continue
        if mins <= 0:
            continue
        mult = 1.0
        if opp and day and season_of(sport, str(day)[:10]) == season:
            mult, _ = projection_mult(sport, rating, opp, market, mix=mix)
        num += w * mins * mult
        den += w * mins
    return num / den if den > 0 else None


def schedule_note(sched: float, games: int) -> str:
    """How the card says the base's schedule: "His last 12 games came against defenses 6% softer than average ..."."""
    word = "softer" if sched > 1 else "tougher"
    return (f"His last {games} games came against defenses {abs(sched - 1) * 100:.0f}% {word} than average in this "
            f"stat — {(1 / sched - 1) * 100:+.0f}% on the projection (measured: a college base read back to an "
            f"average schedule)")


def _combo_mult(sport: str, rating: dict, opponent: str, market: str, mix: dict | None) -> tuple[float, str]:
    """A combo's multiplier: each part's ``1 + TRANSFER * (factor - 1)`` weighted by his own mix of the parts."""
    parts = COMBO_PARTS[market]
    lg = TRANSFER.get(str(sport or "").lower()) or {}
    rated = (rating or {}).get(opponent) or {}
    if (not combo_on() or not mix
            or any(not lg.get(p) or (rated.get(p) or {}).get("factor") is None for p in parts)):
        return 1.0, ""
    weight = {p: max(0.0, float(mix.get(p) or 0.0)) for p in parts}
    total = sum(weight.values())
    if total <= 0:
        return 1.0, ""
    each = {p: 1.0 + lg[p] * (float(rated[p]["factor"]) - 1.0) for p in parts}
    mult = round(sum(weight[p] * each[p] for p in parts) / total, 4)
    if abs(mult - 1.0) < 0.005:
        return 1.0, ""
    said_parts = ", ".join(f"{MARKETS[p]} {(each[p] - 1) * 100:+.0f}%" for p in parts)
    return mult, (f"Matchup: {opponent} — {said_parts}, weighted by this player's own mix — "
                  f"{(mult - 1) * 100:+.0f}% on the projection (measured: a combo reads each part's defense)")


def projection_mult(sport: str, rating: dict, opponent: str, market: str,
                    mix: dict | None = None) -> tuple[float, str]:
    """``(multiplier, note)`` for one player's projection against tonight's
    defence: ``1 + TRANSFER * (factor - 1)``. (1.0, "") with no rating,
    no measured transfer, or a market the defences are not rated in. A
    combo reads its parts, weighted by ``mix`` (`part_mix`, step AJT)."""
    if market in COMBO_PARTS:
        return _combo_mult(sport, rating, opponent, market, mix)
    t = (TRANSFER.get(str(sport or "").lower()) or {}).get(market) or 0.0
    r = ((rating or {}).get(opponent) or {}).get(market)
    if not t or not r or r.get("factor") is None:
        return 1.0, ""
    if r.get("tries_pg") is not None:
        t = TRIES_TRANSFER.get(str(sport or "").lower(), t)
    mult = round(1.0 + t * (float(r["factor"]) - 1.0), 4)
    if abs(mult - 1.0) < 0.005:
        return 1.0, ""
    if r.get("tries_pg") is not None:
        return mult, (f"Matchup: {opponent} let teams try {r['tries_pg']:.1f} threes a game "
                      f"({_ord(r['tries_rank'])}-most of {r['of']}) — {(mult - 1) * 100:+.0f}% on the projection "
                      f"(measured: the threes a defense lets teams try say more than the ones that fell)")
    return mult, (f"Matchup: {opponent} {said(market, r['pg'])} a game "
                  f"({_ord(r['rank'])}-most of {r['of']}) — {(mult - 1) * 100:+.0f}% on the projection "
                  f"(measured: {'the whole' if t >= 1 else f'{t:.0%} of the'} defense's lean reaches one player)")


def allowed_by_game(rows) -> dict:
    """``{(defence, date): {market: total}}`` — each game's totals conceded.
    ``rows`` are ``(period, team, opponent, market, value)`` log rows; the
    OPPONENT is the defence the player's stat was scored against."""
    per: dict = {}
    for period, _team, opp, market, value in rows:
        if (market not in MARKETS and market not in ALSO) or not opp or value is None:
            continue
        slot = per.setdefault((str(opp), str(period)[:10]), {})
        slot[market] = slot.get(market, 0.0) + float(value)
    return per


def ratings(rows, before: str | None = None, shrink: float = SHRINK_GAMES, threes_from_tries: bool = False) -> dict:
    """``{defence: {market: {pg, league, rank, of, games, factor}}}``.

    ``rank`` 1 is the defence that allows the MOST (the softest spot for
    an over), ``of`` how many defences were ranked. Walk-forward: with
    ``before`` set, only games strictly before that date count. With
    ``threes_from_tries`` the threes' factor reads the tries a defence
    allows (`_threes_from_tries`, step AJR)."""
    use = [r for r in rows if before is None or str(r[0])[:10] < before]
    per = allowed_by_game(use)
    by_def: dict = {}
    for (d, _day), got in per.items():
        for m, v in got.items():
            by_def.setdefault(d, {}).setdefault(m, []).append(v)
    out: dict = {}
    for m in MARKETS:
        pool = [v for dm in by_def.values() for v in dm.get(m, [])]
        if not pool:
            continue
        league = sum(pool) / len(pool)
        teams = {d: dm[m] for d, dm in by_def.items() if len(dm.get(m, [])) >= MIN_GAMES}
        ranked = sorted(teams, key=lambda d: (-sum(teams[d]) / len(teams[d]), d))
        for i, d in enumerate(ranked):
            vs = teams[d]
            n, pg = len(vs), sum(vs) / len(vs)
            raw = pg / league if league else 1.0
            out.setdefault(d, {})[m] = {
                "pg": round(pg, 1), "league": round(league, 1), "rank": i + 1,
                "of": len(ranked), "games": n,
                "factor": round(1.0 + (raw - 1.0) * n / (n + shrink), 4)}
    if threes_from_tries:
        _threes_from_tries(per, out, shrink)
    return out


def _threes_from_tries(per: dict, out: dict, shrink: float) -> None:
    """Each defence's threes factor from the three-point tries it allows a game against the league's, shrunk as
    every factor is; the threes it allowed to fall stay beside them (``pg``, ``rank``) for the card. Untouched
    where fewer than `TRIES_MIN_SHARE` of the defence-games carry the tries (step AJR)."""
    pairs: dict = {}
    made_games = 0
    for (d, _day), got in per.items():
        if "fg3m" not in got:
            continue
        made_games += 1
        if "fg3a" in got:
            pairs.setdefault(d, []).append((got["fg3m"], got["fg3a"]))
    if not made_games or sum(len(v) for v in pairs.values()) < TRIES_MIN_SHARE * made_games:
        return
    pool = [p for v in pairs.values() for p in v]
    league_made = sum(m for m, _ in pool) / len(pool)
    league_tries = sum(a for _, a in pool) / len(pool)
    if league_tries <= 0:
        return
    teams = {d: v for d, v in pairs.items() if len(v) >= MIN_GAMES}
    by_tries = sorted(teams, key=lambda d: (-sum(a for _, a in teams[d]) / len(teams[d]), d))
    by_made = sorted(teams, key=lambda d: (-sum(m for m, _ in teams[d]) / len(teams[d]), d))
    made_rank = {d: i + 1 for i, d in enumerate(by_made)}
    for i, d in enumerate(by_tries):
        v = teams[d]
        n = len(v)
        made, tries = sum(m for m, _ in v) / n, sum(a for _, a in v) / n
        raw = tries / league_tries
        out.setdefault(d, {})["fg3m"] = {
            "pg": round(made, 1), "league": round(league_made, 1), "rank": made_rank[d], "of": len(teams),
            "games": n, "factor": round(1.0 + (raw - 1.0) * n / (n + shrink), 4),
            "tries_pg": round(tries, 1), "league_tries": round(league_tries, 1), "tries_rank": i + 1}


def load(conn, sport: str, season: int) -> list:
    return [tuple(r) for r in conn.execute(
        "SELECT period, team, opponent, market, value FROM player_game_logs "
        "WHERE sport=? AND season=?", (sport, season)).fetchall()]


def load_rated(conn, sport: str, season: int) -> list:
    """`load`, only the markets `ratings` reads (MARKETS and ALSO): the other six of a basketball box score's
    fourteen (minutes, the field goals, the free throws, the offensive glass) were read and thrown away. The
    market is kept off the index (``+market``) so the read stays the season's range of the key in the key's
    order; on the market index it walked every season's rows (14 December 2026, measured: 2.6 s against 2.0)."""
    want = tuple(MARKETS) + tuple(m for m in ALSO if m not in MARKETS)
    return [tuple(r) for r in conn.execute(
        "SELECT period, team, opponent, market, value FROM player_game_logs WHERE sport=? AND season=? "
        f"AND +market IN ({','.join('?' * len(want))})", (sport, season, *want)).fetchall()]


def load_with_players(conn, sport: str, seasons) -> list:
    """The log rows with the player's name as a sixth column — what
    `measure` needs to keep one baseline per player."""
    qs = ",".join("?" * len(seasons))
    return [tuple(r) for r in conn.execute(
        "SELECT period, team, opponent, market, value, player FROM player_game_logs "
        f"WHERE sport=? AND season IN ({qs})", (sport, *seasons)).fetchall()]


def board_ratings(conn, sport: str, date: str) -> tuple[dict, bool]:
    """``(ratings, last_season)`` for a board built on ``date``: this
    season's, walk-forward, or last season's whole when this one has too
    few games yet (opening night, the preseason)."""
    from .seasons import season_of
    season = season_of(sport, date)
    tries = tries_on(sport)

    def _compute():
        now = ratings(load_rated(conn, sport, season), before=date, threes_from_tries=tries)
        games = max((c["games"] for d in now.values() for c in d.values()), default=0)
        if games >= SEASON_MIN_GAMES:
            return now, False
        return ratings(load_rated(conn, sport, season - 1), threes_from_tries=tries), True
    # KEPT UNTIL THE ROWS CHANGE (14 December 2026). Every build read the whole season's box scores again for
    # this: "matchup ratings" was 41.4 of the college build's seconds at 4:36 PM ET on 14 December (with the
    # faced read below; the arena read beside them was kept, 0.18 s), 4.4 of the NBA's. The same rows, the same
    # day and the same switch give the same ratings, so a build between two box-score pulls reads the stored
    # copy (engine/logcache; on the heartbeat under logcache, "dvp_board").
    from . import logcache
    got = logcache.memo(conn, "dvp_board", sport, (season - 1, season), _compute, code=__file__,
                        extra={"before": str(date), "tries": bool(tries)})
    return got[0], got[1]


#: THE POINTS A DEFENCE ALLOWED, READ AGAINST THE OFFENSES IT FACED (step AKY, 1 December 2026). A college defence's
#: points allowed a game carry its schedule: one that met three low-major offenses in November reads stingier than it
#: is. Each game's points allowed is read over that offense's own scoring level a game so far this season (shrunk
#: toward the league's by OFFENSE_SHRINK games), and a defence's faced read is the mean of those against the league's,
#: shrunk as every factor is. Tonight's matchup multiplier for a college points prop is then the geometric middle
#: (FACED_WEIGHT) of the raw read's (its base's schedule read back as before) and the faced read's. Five college
#: seasons of box scores (2022-2026), each held out, with home court (step AJV) and the points arena read (engine/nba/
#: arena, step AKY, k = 164) on both sides: closer in every season at the practice line and a book-like line, every
#: priced player-game and the 20+ minute regulars alike, on the board's curve today and after the count switch (Brier
#: 0.005% to 0.014%), the squared error 0.004% to 0.037% closer; a quarter and three quarters of it held too, the
#: whole of it lost 2022's regulars' squared error by 0.001%, and with the arena read at k = 82 or without it half
#: held as well. Rebounds, assists and PRA lost a season each, so they read as before. Off without a deploy:
#: ``sudo ./deploy/setenv.sh CBB_DEFENSE_FACED off``.
#:
#: THE THREE-POINT TRIES A DEFENCE ALLOWED, READ AGAINST THE OFFENSES IT FACED (step ALF, 1 December 2026). College
#: offenses differ far more in how often they shoot threes than in how well, so a defence's tries allowed (the threes
#: read since AJR/AJT) carry its schedule too: one that met three volume-shooting offenses reads as if it hands out
#: threes. Each game's tries allowed is read over that offense's own tries a game so far (FACED_SOURCE: the log rows
#: read are the tries), the same walk and shrink as the points. Five college seasons of box scores (2022-2026), each
#: held out, with home court on both sides: closer in every season at the practice line and a book-like line, every
#: priced player-game and the 20+ minute regulars, on the board's curve today and after the count switch, and in the
#: squared error, at a quarter, a half, three quarters and all of the faced read, more with each. Three quarters
#: ships (Brier 0.010% to 0.028% closer, squared error 0.027% to 0.056%). The NBA's tries read the same way lost one
#: check of fifty by 0.0001% and gained under 0.003%, so it reads as before. Off without a deploy, the points staying:
#: ``sudo ./deploy/setenv.sh CBB_THREES_FACED off``.
FACED_MARKETS = {"cbb": ("pts", "fg3m")}
FACED_ENV = "CBB_DEFENSE_FACED"
#: A market's own switch beside FACED_ENV (both must be on).
FACED_MARKET_ENVS = {"fg3m": "CBB_THREES_FACED"}
#: The log market a faced read walks, where it is not the market itself: the threes read from the tries allowed.
FACED_SOURCE = {"fg3m": "fg3a"}
#: How much of the faced read reaches tonight's multiplier (a geometric weight: 0.5 is the middle of the two).
FACED_WEIGHT = 0.5
#: A market's own weight, where it is not FACED_WEIGHT.
FACED_WEIGHTS = {"fg3m": 0.75}
#: An offense's own level a game so far this season, shrunk toward the league's by this many games.
OFFENSE_SHRINK = 8.0


def faced_on(sport: str, market: str | None = None) -> bool:
    """Does this league read the defences against the offenses they faced (`FACED_MARKETS`, the switch); with
    ``market``, in that market (and its own switch, `FACED_MARKET_ENVS`)?"""
    import os
    markets = FACED_MARKETS.get(str(sport or "").lower()) or ()
    if not markets or (market is not None and market not in markets):
        return False
    off = ("off", "0", "no", "false")
    if os.environ.get(FACED_ENV, "on").strip().lower() in off:
        return False
    own = FACED_MARKET_ENVS.get(market) if market is not None else None
    return not own or os.environ.get(own, "on").strip().lower() not in off


def faced_weight(market: str | None) -> float:
    """How much of the faced read reaches this market's multiplier (`FACED_WEIGHTS`, else `FACED_WEIGHT`)."""
    return float(FACED_WEIGHTS.get(str(market or ""), FACED_WEIGHT))


def faced_words(market: str | None) -> str:
    """The faced weight said in words, for the card's note."""
    w = faced_weight(market)
    return {0.5: "halfway", 0.75: "three quarters of the way", 1.0: "all the way"}.get(w, f"{w:.0%} of the way")


def ratings_faced(rows, markets=("pts",), before: str | None = None, shrink: float = SHRINK_GAMES) -> dict:
    """``{defence: {market: {pg, league, rank, of, games, factor}}}`` read against the offenses faced: walked a date
    at a time, each game's total allowed over that offense's own level a game before the date (shrunk toward the
    league's by OFFENSE_SHRINK games); a defence's read is the mean of those (``pg``) over the league's mean of them,
    shrunk by ``games / (games + shrink)``. ``rows`` are ``(period, team, opponent, market, value)`` log rows of one
    season; the TEAM is the offense, the OPPONENT the defence."""
    games: dict = {}
    for period, team, opp, market, value in rows:
        day = str(period)[:10]
        if market not in markets or not team or not opp or value is None or (before is not None and day >= before):
            continue
        slot = games.setdefault((day, str(team), str(opp)), {})
        slot[market] = slot.get(market, 0.0) + float(value)
    by_day: dict = {}
    for (day, off, dfn), got in games.items():
        by_day.setdefault(day, []).append((off, dfn, got))
    off_tot: dict = {}
    lg = {m: [0.0, 0] for m in markets}
    acc: dict = {}
    for day in sorted(by_day):
        todays = sorted(by_day[day], key=lambda x: (x[0], x[1]))
        for off, dfn, got in todays:
            for m, v in got.items():
                if not lg[m][1]:
                    continue
                league = lg[m][0] / lg[m][1]
                t, n = off_tot.get(off, {}).get(m, (0.0, 0))
                level = (t + OFFENSE_SHRINK * league) / (n + OFFENSE_SHRINK)
                if level > 0:
                    a = acc.setdefault(dfn, {}).setdefault(m, [0.0, 0])
                    a[0] += v / level
                    a[1] += 1
        for off, _dfn, got in todays:
            for m, v in got.items():
                o = off_tot.setdefault(off, {}).setdefault(m, [0.0, 0])
                o[0] += v
                o[1] += 1
                lg[m][0] += v
                lg[m][1] += 1
    out: dict = {}
    for m in markets:
        tot = sum(a[m][0] for a in acc.values() if m in a)
        cnt = sum(a[m][1] for a in acc.values() if m in a)
        if not cnt or tot <= 0:
            continue
        league = tot / cnt
        teams = {d: a[m] for d, a in acc.items() if m in a and a[m][1] >= MIN_GAMES}
        ranked = sorted(teams, key=lambda d: (-teams[d][0] / teams[d][1], d))
        for i, d in enumerate(ranked):
            t, n = teams[d]
            raw = (t / n) / league
            out.setdefault(d, {})[m] = {"pg": round(t / n, 4), "league": round(league, 4), "rank": i + 1,
                                        "of": len(ranked), "games": n,
                                        "factor": round(1.0 + (raw - 1.0) * n / (n + shrink), 4)}
    return out


def board_faced(conn, sport: str, date: str, last_season: bool) -> dict:
    """The faced read for a board built on ``date``: this season's before the date, or last season's whole when the
    raw read is last season's (`board_ratings`). Empty where the league does not read it."""
    from .seasons import season_of
    markets = FACED_MARKETS.get(str(sport or "").lower()) or ()
    if not markets or not faced_on(sport):
        return {}
    season = season_of(sport, date) - (1 if last_season else 0)
    source = tuple(dict.fromkeys(FACED_SOURCE.get(m, m) for m in markets))
    before = None if last_season else date

    def _compute():
        # The season's range of the key, the market kept off the index (``+market``): on the market index the
        # read walked every season's rows of the two markets (14 December 2026, measured: 0.68 s against 0.45).
        rows = [tuple(r) for r in conn.execute(
            "SELECT period, team, opponent, market, value FROM player_game_logs WHERE sport=? AND season=? "
            f"AND +market IN ({','.join('?' * len(source))})", (sport, season, *source)).fetchall()]
        return _faced_keyed(ratings_faced(rows, source, before=before), markets)
    # Kept until the rows change, as `board_ratings` (on the heartbeat under logcache, "dvp_faced").
    from . import logcache
    return logcache.memo(conn, "dvp_faced", sport, (season,), _compute, code=__file__,
                         extra={"before": None if before is None else str(before), "markets": list(markets)})


def _faced_keyed(out: dict, markets) -> dict:
    """The faced read keyed by the market it prices: a read walked on another log market (`FACED_SOURCE`) moves to
    its market, the threes carrying the tries' fields so `projection_mult` reads them at the tries' transfer."""
    for m in markets:
        src = FACED_SOURCE.get(m, m)
        if src == m:
            continue
        for d in out.values():
            got = d.pop(src, None)
            if got is None:
                continue
            if m == "fg3m":
                got = dict(got, tries_pg=got["pg"], league_tries=got["league"], tries_rank=got["rank"])
            d[m] = got
    return out


def faced_mult(sport: str, rating: dict, opponent: str, market: str, hist: dict | None, season,
               last_season: bool) -> float | None:
    """Tonight's matchup multiplier off the faced read (`ratings_faced`), the base's schedule read back off it as the
    raw read's is: None where the faced read does not rate tonight's defence (the raw read stands alone)."""
    if not faced_on(sport, market) or not rated(rating, opponent, market):
        return None
    mult, _ = projection_mult(sport, rating, opponent, market)
    if not last_season and isinstance(hist, dict):
        sched = base_schedule(sport, rating, market, hist.get("opps"), hist.get("minutes"), hist.get("dates"), season)
        if sched and abs(sched - 1.0) >= 0.005:
            mult = mult / sched
    return mult


def blend_faced(raw_mult: float, faced: float | None, market: str | None = None) -> float:
    """The raw read's multiplier and the faced read's, met at the market's faced weight (geometrically)."""
    if faced is None or raw_mult <= 0 or faced <= 0:
        return raw_mult
    w = faced_weight(market)
    return round(raw_mult ** (1.0 - w) * faced ** w, 4)


def matchup_card(team: str, rating: dict, market: str, last_season: bool = False,
                 sport: str = "nba") -> dict | None:
    """What goes under a basketball pick: the defence, what it allows in
    this stat a game, where that ranks — and whether the model reads it:
    only where `TRANSFER` holds a measured share for this league."""
    r = ((rating or {}).get(team) or {}).get(market)
    if not r or market not in MARKETS:
        return None
    words = (SAID.get(market) or ("", f"{MARKETS[market]} allowed"))[1]
    when = "last season" if last_season else f"over {r['games']} game{'s' if r['games'] != 1 else ''}"
    read = bool((TRANSFER.get(str(sport or "").lower()) or {}).get(market))
    if market == "fg3m" and r.get("tries_pg") is not None:
        # The tries the model reads first, the threes that fell beside them (step AJR).
        card = {"opponent": team, "stat": "three-point tries allowed", "per_game": r["tries_pg"],
                "league": r["league_tries"], "rank": r["tries_rank"], "of": r["of"], "games": r["games"],
                "also": {"stat": "threes made allowed", "per_game": r["pg"], "rank": r["rank"], "of": r["of"]},
                "text": (f"{team} let teams try {r['tries_pg']:.1f} threes a game ({r['pg']:.1f} made), the "
                         f"{_ord(r['tries_rank'])}-most of {r['of']} (league {r['league_tries']:.1f} tries), {when}"),
                "note": ("Read into the projection from the tries: the threes a defense lets teams try say more "
                         "about tonight than the ones that happened to fall (measured on four NBA seasons). Per "
                         "game, not per possession." if read else
                         "Shown for you. How much of this reaches one player is not measured yet "
                         "(hoopsdvpfit.py), so the model leaves it out. Per game, not per possession.")}
        if last_season:
            card["last_season"] = True
        return card
    card = {"opponent": team, "stat": words, "per_game": r["pg"], "league": r["league"],
            "rank": r["rank"], "of": r["of"], "games": r["games"],
            "text": (f"{team} {said(market, r['pg'])} a game, the "
                     f"{_ord(r['rank'])}-most of {r['of']} (league {r['league']:.1f}), {when}"),
            "note": ("Read into the projection — measured on our basketball logs, the defense's lean "
                     "reaches one player (hoopsdvp.TRANSFER). Per game, not per possession." if read else
                     "Shown for you. How much of this reaches one player is not measured yet "
                     "(hoopsdvpfit.py), so the model leaves it out. Per game, not per possession.")}
    if last_season:
        card["last_season"] = True
    return card


def _ord(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def attach(rows, rating: dict, last_season: bool = False, sport: str = "nba") -> int:
    """Hang ``matchup_card`` on every pick row whose opponent and stat have a
    rating. Returns how many carry one. Never raises on a strange row."""
    n = 0
    for r in rows or []:
        if not isinstance(r, dict) or r.get("matchup_card"):
            continue
        card = matchup_card(str(r.get("opponent") or ""), rating, str(r.get("market") or ""),
                            last_season, sport)
        if card:
            r["matchup_card"] = card
            n += 1
    return n


# --- measuring it: does the defence's rating reach one player? ---------------
#: A player's own baseline: his mean over this many prior games, with at
#: least BASE_MIN of them.
BASE_GAMES = 10
BASE_MIN = 5
#: A market's transfer is worth reading only past this many player-games,
#: and only if it clears two standard errors.
FIT_MIN_ROWS = 400
FIT_MIN_Z = 2.0


def measure(rows, shrink: float = SHRINK_GAMES) -> dict:
    """``{market: {rows, slope, se, verdict}}`` — how much of a defence's
    factor shows up in one player's line, walk-forward.

    For every player-game, with only EARLIER games known: the player's
    baseline (his last BASE_GAMES in that stat) and the defence's shrunk
    factor. The slope of ``value / baseline - 1`` on ``factor - 1`` is the
    TRANSFER: 1 means the defence's whole lean reaches him, 0 that it is
    noise for one player. Games are replayed a DATE at a time, so a game
    never sees its own day's totals."""
    rows = sorted((r for r in rows if r[3] in MARKETS and r[4] is not None and r[2]),
                  key=lambda r: str(r[0])[:10])
    days: dict = {}
    for r in rows:
        days.setdefault(str(r[0])[:10], []).append(r)
    cum: dict = {}          # (defence, market) -> [total conceded, games]
    lg: dict = {}           # market -> [total conceded, defence-games]
    hist: dict = {}         # (player-team key, market) -> [values]
    pts: dict = {m: [] for m in MARKETS}
    for day in sorted(days):
        today = days[day]
        # 1) price today's rows with what was known before today; the
        #    player is the 6th column (`load_with_players`), the team a
        #    stand-in only for the unit tests' five-column rows
        for r in today:
            player = r[5] if len(r) > 5 else r[1]
            m, v, opp = r[3], float(r[4]), str(r[2])
            prior = hist.get((player, m), [])
            c, L = cum.get((opp, m)), lg.get(m)
            if len(prior) >= BASE_MIN and c and L and c[1] >= MIN_GAMES and L[1]:
                base = sum(prior[-BASE_GAMES:]) / len(prior[-BASE_GAMES:])
                league = L[0] / L[1]
                if base > 0 and league > 0:
                    raw = (c[0] / c[1]) / league
                    f = 1.0 + (raw - 1.0) * c[1] / (c[1] + shrink)
                    pts[m].append((f - 1.0, v / base - 1.0))
        # 2) then learn today's games
        conceded: dict = {}
        for r in today:
            player = r[5] if len(r) > 5 else r[1]
            m, v, opp = r[3], float(r[4]), str(r[2])
            hist.setdefault((player, m), []).append(v)
            conceded[(opp, m)] = conceded.get((opp, m), 0.0) + v
        for (opp, m), tot in conceded.items():
            c = cum.setdefault((opp, m), [0.0, 0])
            c[0] += tot
            c[1] += 1
            L = lg.setdefault(m, [0.0, 0])
            L[0] += tot
            L[1] += 1
    out = {}
    for m, xy in pts.items():
        n = len(xy)
        if n < 3:
            out[m] = {"rows": n, "slope": None, "se": None, "verdict": f"not enough games yet ({n} of {FIT_MIN_ROWS})"}
            continue
        mx = sum(x for x, _ in xy) / n
        my = sum(y for _, y in xy) / n
        sxx = sum((x - mx) ** 2 for x, _ in xy)
        if sxx <= 0:
            out[m] = {"rows": n, "slope": None, "se": None, "verdict": "no spread in the defenses yet"}
            continue
        b = sum((x - mx) * (y - my) for x, y in xy) / sxx
        resid = sum((y - my - b * (x - mx)) ** 2 for x, y in xy) / max(1, n - 2)
        se = (resid / sxx) ** 0.5
        if n < FIT_MIN_ROWS:
            verdict = f"not enough games yet ({n} of {FIT_MIN_ROWS})"
        elif se and abs(b / se) >= FIT_MIN_Z and b > 0:
            verdict = f"the defense reaches the player: about {min(b, 1.0):.2f} of its lean"
        else:
            verdict = "noise for one player — leave it out of the projection"
        out[m] = {"rows": n, "slope": round(b, 4), "se": round(se, 4), "verdict": verdict}
    return out
