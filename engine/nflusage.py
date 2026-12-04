"""Measured NFL roles from ingested logs — red-zone usage and snap shares.

The anytime-touchdown model has always carried a confession: true red-zone
usage lives in play-by-play this project ingests but never read, so the
model inferred it from overall volume and flagged every pick with "the
biggest source of error here". This module ends that. It reads the
per-week red-zone rows the play-by-play ingest already stores (rz_tgt /
rz_car / i5_car) and the snap-share rows the weekly ingest now stores,
and hands the pipeline per-player measured roles:

* :func:`red_zone_usage` — expected red-zone chances per game and the
  player's share of his TEAM's red-zone touches, ``measured=True``;
* :func:`snap_shares` — average offensive snap share, the cleanest
  "is he actually on the field" signal volume stats can't provide.

Join key: play-by-play abbreviates names ("P.Mahomes") while slates carry
full names, so both maps key on the fantasy layer's ``(initial, lastname,
team)`` short key — team included, which is what keeps A.J. Brown and
Amon-Ra St. Brown apart (the collision that once sent Amon-Ra to New
England in the offseason layer).

Standard library only; reads the history DB the ingests already fill.
"""

from __future__ import annotations

import os

from .fantasy import _short_key
from .touchdowns import RedZoneUsage

# Recent-role windows, in distinct weeks with data. Roles change with
# injuries and game plans; a season-long average smears September's back
# over December's.
RZ_WEEKS = 6
SNAP_WEEKS = 5

# --- the usage bridge's volume roles ----------------------------------------
# Each yardage/catch market's OPPORTUNITY stat. Volume is stickier than
# production week to week — coordinators hand out targets and carries on
# purpose, while yards bounce — so the bridge estimates a player as
# "recent volume × season-long per-opportunity efficiency" and lets the
# projection blend that against observed outcomes by sample size.
OPP_BY_MARKET = {
    "receptions": "targets",
    "rec_yds": "targets",
    "rush_yds": "carries",
    "pass_yds": "pass_att",
}
VOL_WEEKS = 4
#: The opportunities whose share the role detector reads (engine/rolechange).
ROLE_SHARES = ("targets", "carries")
#: The bridge's games weighted by age instead of the last VOL_WEEKS flat:
#: opportunity -> half-life in games; absent = flat. MEASURED 2026-10-17 by
#: rolewindowfit.py (half-life chosen on 2017-2021, the board's whole base
#: rebuilt and judged on 2022-2025, every season had to improve):
#:
#:     targets  H=8   receptions +0.57 +0.11 +0.18 +0.26 %   rec_yds +0.53 +0.17 +0.15 +0.25 %
#:     carries  H=2   rush_yds   +1.09 +0.20 +0.25 +0.02 %
#:     pass_att H=8   pass_yds   +1.35 +0.48 −0.54 +1.52 %   (2024 worse: stays flat)
#:
#: Small, because the bridge is only part of the base. On the opportunities
#: alone the cut is near 2.5% (targets 2.55 → 2.48 a game). Targets want a
#: LONG memory (eight games back still counts half), carries a short one,
#: which is the backfield job that changes hands. Splitting volume into his
#: share of the team's measured nothing over the raw counts.
ROLE_HALF_LIFE = {"targets": 8.0, "carries": 2.0}
# Efficiency needs a real denominator: below these season totals a per-
# opportunity rate is one screen pass wearing a trend costume, and the
# player simply has no volume role rather than a junk one.
MIN_EFF_OPPS = {"targets": 12, "carries": 20, "pass_att": 60}

#: HIS YARDS A TARGET AND A CARRY, PULLED TOWARD HIS POSITION'S (step AKS, 1 December 2026). The bridge's efficiency
#: was his own yards this season over his targets or carries, raw: three games in, one long catch makes a receiver
#: an 11-yards-a-target man in the part of the base the bridge supplies. On five NFL seasons (2022-2026), every
#: player-game from week 4 walked the way the live slate builds it (his games this season, last season's anchor,
#: the bridge as of that week), pulling his yards a target and a carry toward his position's rate (last season and
#: this season's earlier weeks) by 20 targets or carries read the board's line closer in every season, on every
#: priced game and on regulars, and at a book-like line too, with the squared error closer in every season
#: (receiving yards 0.35% to 1.35%, rushing yards 0.40% to 0.69%). His catches a target and a passer's yards an
#: attempt did not hold (regulars' catches and the passers' yards read worse in some seasons) and stay his own.
#: NFL_BRIDGE_EFF_PRIOR=off reads every efficiency raw again.
EFF_PRIOR_OPPS = {"rec_yds": 20.0, "rush_yds": 20.0}
#: A position's rate is read only once its players had this many targets (carries) in the weeks it reads.
EFF_PRIOR_MIN = 300.0
EFF_PRIOR_ENV = "NFL_BRIDGE_EFF_PRIOR"


def eff_prior_on() -> bool:
    """Is the bridge's yards a target (a carry) pulled toward his position's? On unless NFL_BRIDGE_EFF_PRIOR is off."""
    return os.environ.get(EFF_PRIOR_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def _has_position(conn) -> bool:
    """Does this history's log table carry a position? The schema's always has; a table a caller made by hand
    may not, and its players then read their own rate as before."""
    try:
        return any(r[1] == "position" for r in conn.execute("PRAGMA table_info(player_game_logs)"))
    except Exception:                                         # noqa: BLE001
        return False


def peer_rates(conn, season: int, upto_week: int | None = None) -> dict:
    """``{(market, position): (rate, opportunities)}`` for the markets in EFF_PRIOR_OPPS: every player's yards over
    his targets (carries) at his position, last season whole and this season's weeks before ``upto_week`` (all of
    them when None), counting the weeks a player had both -- the rate a player's own is pulled toward."""
    if not _has_position(conn):
        return {}
    mk = tuple(EFF_PRIOR_OPPS)
    markets = mk + tuple(sorted({OPP_BY_MARKET[m] for m in mk}))
    sql = ("SELECT season, player, team, period, market, value, position FROM player_game_logs "
           "WHERE sport='nfl' AND season IN (?, ?) AND market IN (%s)" % ",".join("?" * len(markets)))
    per: dict = {}
    pos_of: dict = {}
    for r in conn.execute(sql, [int(season) - 1, int(season), *markets]):
        try:
            week = int(r["period"])
        except (TypeError, ValueError):
            continue
        if int(r["season"]) == int(season) and upto_week is not None and week >= int(upto_week):
            continue
        key = (int(r["season"]), r["player"], r["team"], week)
        per.setdefault(key, {})[r["market"]] = float(r["value"] or 0)
        if r["market"] in EFF_PRIOR_OPPS and r["position"]:
            pos_of[(key, r["market"])] = str(r["position"]).upper()
    tot: dict = {}
    for key, vals in per.items():
        for m in mk:
            o = OPP_BY_MARKET[m]
            pos = pos_of.get((key, m))
            if pos and m in vals and vals.get(o, 0.0) > 0:
                t = tot.setdefault((m, pos), [0.0, 0.0])
                t[0] += vals[m]
                t[1] += vals[o]
    return {k: (v[0] / v[1], v[1]) for k, v in tot.items() if v[1] > 0}


def latest_season(conn, market: str) -> int | None:
    row = conn.execute(
        "SELECT MAX(season) FROM player_game_logs WHERE sport='nfl' "
        "AND market=?", (market,)).fetchone()
    return int(row[0]) if row and row[0] is not None else None


def red_zone_usage(conn, season: int | None = None) -> dict:
    """``{(initial, lastname, team): RedZoneUsage(measured=True)}``.

    Per player: per-game averages over his most recent ``RZ_WEEKS`` weeks
    with red-zone rows. ``rz_touch_share`` is his average red-zone touches
    over his team's average in the same weeks — the number the TD model
    calls the single best predictor it couldn't see.
    """
    season = season or latest_season(conn, "rz_tgt")
    if season is None:
        return {}
    per_player: dict = {}
    team_weeks: dict = {}
    for r in conn.execute(
            "SELECT player, team, period, market, value FROM player_game_logs "
            "WHERE sport='nfl' AND season=? AND market IN "
            "('rz_tgt', 'rz_car', 'i5_car', 'i10_tgt')", (season,)):
        wk = per_player.setdefault((r["player"], r["team"]), {}) \
                       .setdefault(r["period"], {})
        wk[r["market"]] = float(r["value"] or 0)
        if r["market"] in ("rz_tgt", "rz_car"):
            tw = team_weeks.setdefault(r["team"], {})
            tw[r["period"]] = tw.get(r["period"], 0.0) + float(r["value"] or 0)

    # WHAT HIS TEAM WAS EXPECTED TO SCORE in the games these touches come
    # from, off the schedule's own closing numbers — so the touchdown model
    # can scale them to this week's offence (RedZoneUsage
    # .expected_this_week; a quarterback lost for the season, 2026-09-26).
    implied_by: dict = {}
    try:
        from .tdbacktest import implied_total as _implied
        for g in conn.execute(
                "SELECT period, home, away, spread, total FROM games "
                "WHERE sport='nfl' AND season=? AND total IS NOT NULL AND spread IS NOT NULL",
                (season,)):
            for team, home in ((g["home"], True), (g["away"], False)):
                v = _implied(g["total"], g["spread"], home)
                if v is not None:
                    implied_by[(team, g["period"])] = v
    except Exception:                                        # noqa: BLE001
        implied_by = {}

    out: dict = {}
    for (player, team), weeks in per_player.items():
        recent = sorted(weeks, reverse=True)[:RZ_WEEKS]
        if not recent:
            continue
        n = len(recent)
        tgt = sum(weeks[w].get("rz_tgt", 0.0) for w in recent) / n
        i5 = sum(weeks[w].get("i5_car", 0.0) for w in recent) / n
        # Inside-the-10 targets (play-by-play `i10_tgt`, 2026-09-27): shown
        # on the card as goal-line work, 0 on an older ingest.
        i10 = sum(weeks[w].get("i10_tgt", 0.0) for w in recent) / n
        # rz_car (all inside-20 carries) is a newer market — older ingests
        # only have the inside-5 slice, which is still a floor, not zero.
        car = sum(max(weeks[w].get("rz_car", 0.0), weeks[w].get("i5_car", 0.0))
                  for w in recent) / n
        team_avg = [team_weeks.get(team, {}).get(w, 0.0) for w in recent]
        team_touches = sum(team_avg) / n if n else 0.0
        share = (tgt + car) / team_touches if team_touches > 0 else 0.0
        then = [implied_by[(team, w)] for w in recent if (team, w) in implied_by]
        # HIS SEASON BESIDE HIS LAST GAMES (Ethan, 2026-11-15, on the red
        # zone's counts: "add season total beside"): every game this season
        # he touched the ball for this team, the same four counts.
        every = list(weeks)
        season_counts = {
            "games": len(every),
            "rz_car": int(round(sum(max(weeks[w].get("rz_car", 0.0), weeks[w].get("i5_car", 0.0))
                                    for w in every))),
            "i5_car": int(round(sum(weeks[w].get("i5_car", 0.0) for w in every))),
            "rz_tgt": int(round(sum(weeks[w].get("rz_tgt", 0.0) for w in every))),
            "i10_tgt": int(round(sum(weeks[w].get("i10_tgt", 0.0) for w in every)))}
        # GAME BY GAME, so the measure can be taken again over some of these
        # games (RedZoneUsage.over): a back's games with his backfield
        # partner there (engine/tdpartner, step AIE).
        by_week = {}
        for w in every:
            try:
                wk_no = int(str(w))
            except ValueError:
                continue
            m = weeks[w]
            by_week[wk_no] = {"rz_car": max(m.get("rz_car", 0.0), m.get("i5_car", 0.0)),
                              "i5_car": m.get("i5_car", 0.0), "rz_tgt": m.get("rz_tgt", 0.0),
                              "i10_tgt": m.get("i10_tgt", 0.0),
                              "team": team_weeks.get(team, {}).get(w, 0.0),
                              "implied": implied_by.get((team, w))}
        out[_short_key(player, team)] = RedZoneUsage(
            season_counts=season_counts, by_week=by_week,
            carries_inside_5=round(i5, 2),
            carries_inside_10=round(car, 2),
            targets_inside_10=round(tgt, 2),
            rz_touch_share=round(min(share, 1.0), 3),
            measured=True,
            team_implied=round(sum(then) / len(then), 2) if then else None,
            games=n,
            targets_goal_line=round(i10, 2),
        )
    return out


#: Targets with air yards a receiver needs before his depth mix is kept.
DEPTH_MIN_TGTS = 10


def depth_mix(conn, season: int | None = None, upto_week: int | None = None) -> dict:
    """``{(initial, lastname, team): {"short", "mid", "deep", "targets"}}``
    — the share of his targets in each air-yard zone this season, from
    the play-by-play rows `tgt_short` / `tgt_mid` / `tgt_deep`
    (engine/sources/nflpbp, 2026-10-08). ``upto_week`` keeps only weeks
    strictly before it, for the replay. Players under DEPTH_MIN_TGTS
    targets get no mix — an absent fact, not a noisy one."""
    from .fantasy import _short_key
    from .sources.nflpbp import DEPTH_MARKETS
    season = season or latest_season(conn, "tgt_short")
    if season is None:
        return {}
    by_market = {mk: z for z, mk in DEPTH_MARKETS.items()}
    counts: dict = {}
    q = ("SELECT player, team, period, market, value FROM player_game_logs "
         "WHERE sport='nfl' AND season=? AND market IN ('tgt_short', 'tgt_mid', 'tgt_deep')")
    for r in conn.execute(q, (season,)):
        try:
            wk = int(str(r["period"]))
        except ValueError:
            continue
        if upto_week is not None and wk >= upto_week:
            continue
        c = counts.setdefault((r["player"], r["team"]), {"short": 0.0, "mid": 0.0, "deep": 0.0})
        c[by_market[r["market"]]] += float(r["value"] or 0)
    out: dict = {}
    for (player, team), c in counts.items():
        n = c["short"] + c["mid"] + c["deep"]
        if n < DEPTH_MIN_TGTS:
            continue
        out[_short_key(player, team)] = {z: round(c[z] / n, 3) for z in ("short", "mid", "deep")}
        out[_short_key(player, team)]["targets"] = int(n)
    return out


#: Throws without a hit a passer needs before his split is said.
POCKET_MIN_ATT = 50


def pocket_split(conn, season: int | None = None, upto_week: int | None = None) -> dict:
    """``{(initial, lastname, team): {"clean_pct", "hit_pct", "clean_att",
    "hit_att", "league_clean_pct", "league_hit_pct"}}`` — each passer's
    completion rate on throws when he was not hit and when he was, this
    season, from the play-by-play rows `att_clean` / `cmp_clean` /
    `att_hit` / `cmp_hit` (engine/sources/nflpbp.POCKET_MARKETS). The
    league's two rates ride on every entry for the card's comparison.
    Under POCKET_MIN_ATT clean throws, nothing."""
    from .fantasy import _short_key
    season = season or latest_season(conn, "att_clean")
    if season is None:
        return {}
    acc: dict = {}
    q = ("SELECT player, team, period, market, value FROM player_game_logs "
         "WHERE sport='nfl' AND season=? AND market IN ('att_clean', 'cmp_clean', 'att_hit', 'cmp_hit')")
    for r in conn.execute(q, (season,)):
        try:
            wk = int(str(r["period"]))
        except ValueError:
            continue
        if upto_week is not None and wk >= upto_week:
            continue
        c = acc.setdefault((r["player"], r["team"]), {"att_clean": 0.0, "cmp_clean": 0.0,
                                                      "att_hit": 0.0, "cmp_hit": 0.0})
        c[r["market"]] += float(r["value"] or 0)
    tot = {k: sum(c[k] for c in acc.values()) for k in ("att_clean", "cmp_clean", "att_hit", "cmp_hit")}
    league_clean = round(tot["cmp_clean"] / tot["att_clean"], 3) if tot["att_clean"] else None
    league_hit = round(tot["cmp_hit"] / tot["att_hit"], 3) if tot["att_hit"] else None
    out: dict = {}
    for (player, team), c in acc.items():
        if c["att_clean"] < POCKET_MIN_ATT:
            continue
        out[_short_key(player, team)] = {
            "clean_pct": round(c["cmp_clean"] / c["att_clean"], 3),
            "hit_pct": round(c["cmp_hit"] / c["att_hit"], 3) if c["att_hit"] >= 10 else None,
            "clean_att": int(c["att_clean"]), "hit_att": int(c["att_hit"]),
            "league_clean_pct": league_clean, "league_hit_pct": league_hit}
    return out


def snap_shares(conn, season: int | None = None) -> dict:
    """``{(initial, lastname, team): avg offensive snap share (0-1)}`` over
    each player's most recent ``SNAP_WEEKS`` weeks."""
    season = season or latest_season(conn, "snap_pct")
    if season is None:
        return {}
    per_player: dict = {}
    for r in conn.execute(
            "SELECT player, team, period, value FROM player_game_logs "
            "WHERE sport='nfl' AND season=? AND market='snap_pct'", (season,)):
        per_player.setdefault((r["player"], r["team"]), {})[r["period"]] = \
            float(r["value"] or 0)
    out: dict = {}
    for (player, team), weeks in per_player.items():
        recent = sorted(weeks, reverse=True)[:SNAP_WEEKS]
        if recent:
            share = sum(weeks[w] for w in recent) / len(recent)
            # THE ROLE AS IT STANDS once the changepoint detector beat the
            # four-week average on snap share held out (engine/rolechange,
            # HOLDS on the box 2026-10-17, t 2.56, both seasons ahead).
            fc = _role_forecast("snap_pct", [weeks[w] for w in sorted(weeks)])
            out[_short_key(player, team)] = round(fc if fc is not None else share, 3)
    return out


def _role_forecast(market: str, shares: list) -> float | None:
    """The detected share (engine/ideagate), None when it has not held."""
    try:
        from .ideagate import role_forecast
        return role_forecast(market, shares)
    except Exception:                                         # noqa: BLE001
        return None


def ewma_opps(opps: list, half_life: float | None) -> float:
    """Opportunities a game from his games oldest first: the flat mean of
    the last VOL_WEEKS when ``half_life`` is None, otherwise every game, the
    one ``a`` games back weighted 0.5 ** (a / half_life)."""
    if not opps:
        return 0.0
    if not half_life:
        recent = opps[-VOL_WEEKS:]
        return sum(recent) / len(recent)
    num = den = 0.0
    for age, x in enumerate(reversed(opps)):
        w = 0.5 ** (age / half_life)
        num += w * x
        den += w
    return num / den


def _role_ratio(opp: str, shares: list) -> float:
    """The detected role over his four-week share (engine/ideagate), 1.0
    when the detector has not held or cannot be read."""
    try:
        from .ideagate import role_ratio
        return role_ratio(opp, shares)
    except Exception:                                         # noqa: BLE001
        return 1.0


def volume_roles(conn, season: int | None = None,
                 upto_week: int | None = None) -> dict:
    """``{(initial, lastname, team): {market: role}}`` where each role is
    ``{"opp_per_game", "eff", "opp_market", "n_weeks"}``.

    The usage bridge's data: per outcome market, the player's average
    opportunities over the most recent ``VOL_WEEKS`` weeks (the role held
    NOW) times season-long per-opportunity efficiency (the stable rate) is
    a second baseline the projection can weigh against thin or stale
    outcome logs. Players under ``MIN_EFF_OPPS`` season opportunities get
    no role at all — an absent bridge, not a noisy one.

    ``upto_week`` keeps only weeks STRICTLY BEFORE it, which is what makes
    this measurable at all.

    WHY IT HAD TO EXIST. Live, this reads a database holding only games
    that have been played, so "the whole season" and "everything so far"
    are the same set and the distinction never came up. A backtest replays
    week 7 with all 22 weeks on disk, so the same call would hand the
    model its own answers. `engine/backtest.py` avoided that the only way
    it could — by passing no usage at all — and the result was that every
    calibration fitted through the walk, and every AUC measured from it,
    described a model the live board does not run: at four games of log
    the bridge supplies half the projection's base (`USAGE_PRIOR_GAMES`).
    Fitting on one model and applying to another is the same mistake as
    fitting against a proxy line, one level further up.
    """
    if season is None:
        found = [latest_season(conn, m) for m in sorted(set(OPP_BY_MARKET.values()))]
        found = [s for s in found if s is not None]
        season = max(found) if found else None
    if season is None:
        return {}
    markets = tuple(OPP_BY_MARKET) + tuple(sorted(set(OPP_BY_MARKET.values())))
    pulls = eff_prior_on() and _has_position(conn)
    sql = ("SELECT player, team, period, market, value%s FROM player_game_logs "
           "WHERE sport='nfl' AND season=? AND market IN (%s)"
           % (", position" if pulls else "", ",".join("?" * len(markets))))
    args: list = [season, *markets]
    if upto_week is not None:
        # CAST, because `period` is a zero-padded string ('001'..'022') and
        # a string comparison puts '010' below '7'. The one place that
        # silently returns the wrong weeks rather than none.
        sql += " AND CAST(period AS INTEGER) < ?"
        args.append(int(upto_week))
    per: dict = {}
    # His position, off the newest row of a market whose rate is pulled toward his position's (step AKS).
    position: dict = {}
    for r in conn.execute(sql, args):
        per.setdefault((r["player"], r["team"]), {}) \
           .setdefault(r["period"], {})[r["market"]] = float(r["value"] or 0)
        if pulls and r["market"] in EFF_PRIOR_OPPS and r["position"]:
            mine = position.get((r["player"], r["team"]))
            if mine is None or str(r["period"]) >= mine[0]:
                position[(r["player"], r["team"])] = (str(r["period"]), str(r["position"]).upper())
    peers = peer_rates(conn, season, upto_week) if pulls else {}

    # HIS TEAM'S TOTALS each week, for the share series the role detector
    # reads (engine/rolechange.series_from: his targets or carries over his
    # team's that week — the definition it was measured on).
    tot: dict = {}
    for (player, team), weeks in per.items():
        for w, vals in weeks.items():
            for opp in ROLE_SHARES:
                if opp in vals:
                    tot[(team, w, opp)] = tot.get((team, w, opp), 0.0) + vals[opp]

    out: dict = {}
    for (player, team), weeks in per.items():
        roles: dict = {}
        for market, opp in OPP_BY_MARKET.items():
            with_opp = [w for w in weeks if opp in weeks[w]]
            if len(with_opp) < 2:
                continue
            recent = sorted(with_opp, reverse=True)[:VOL_WEEKS]
            opp_pg = sum(weeks[w][opp] for w in recent) / len(recent)
            # THE ROLE HE HOLDS NOW, not four flat weeks: once the
            # changepoint detector beat the four-week share held out
            # (engine/rolechange, verdict on the box), the volume follows
            # it — a back who took the job two weeks ago is not averaged
            # with the two weeks before. 1.0 until then (engine/ideagate).
            ratio = 1.0
            if opp in ROLE_SHARES:
                shares = [weeks[w][opp] / tot[(team, w, opp)] for w in sorted(with_opp)
                          if tot.get((team, w, opp))]
                ratio = _role_ratio(opp, shares)
                opp_pg *= ratio
            # EVERY GAME BY ITS AGE where that measured better than four
            # flat (ROLE_HALF_LIFE). The detector's role, when it has held,
            # stays in charge: the two are answers to the same question.
            if ratio == 1.0 and ROLE_HALF_LIFE.get(opp):
                opp_pg = ewma_opps([weeks[w][opp] for w in sorted(with_opp)], ROLE_HALF_LIFE[opp])
            paired = [w for w in with_opp if market in weeks[w]]
            tot_opp = sum(weeks[w][opp] for w in paired)
            if tot_opp < MIN_EFF_OPPS[opp]:
                continue
            tot_val = sum(weeks[w][market] for w in paired)
            eff = tot_val / tot_opp
            pulled = None
            k = EFF_PRIOR_OPPS.get(market)
            pos = (position.get((player, team)) or ("", ""))[1]
            peer = peers.get((market, pos)) if k else None
            if peer and peer[1] >= EFF_PRIOR_MIN:
                # HIS POSITION'S RATE BY k OPPORTUNITIES (EFF_PRIOR_OPPS, step AKS).
                pulled = {"eff_raw": round(eff, 3), "eff_prior": round(peer[0], 3), "eff_pos": pos,
                          "eff_prior_opps": k}
                eff = (tot_val + k * peer[0]) / (tot_opp + k)
            roles[market] = {"opp_per_game": round(opp_pg, 2),
                            "eff": round(eff, 3),
                            "opp_market": opp,
                            "n_weeks": len(with_opp)}
            if pulled:
                roles[market].update(pulled)
            if ratio != 1.0:
                roles[market]["role_ratio"] = round(ratio, 3)
        if roles:
            out[_short_key(player, team)] = roles
    return out


def xfp_roles(conn, season: int | None = None,
              upto_week: int | None = None) -> dict:
    """``{short_key: {"xfp_pg", "xfp_share", "n_weeks"}}``.

    Expected fantasy points per game, and — the useful half — that
    player's SHARE of his team's total, which is a direct reading of how
    much of an offence's scoring opportunity belongs to him.

    Measured on held-out seasons it orders a touchdown better than
    anything else in the database, including the player's own touchdown
    rate (AUC 0.696 against 0.672) and well ahead of red-zone carries
    (0.576). It has been ingested for five seasons and read only by the
    fantasy waiver board; `engine.touchdowns` never saw it.

    The share, not the level, because the level says a workhorse on a bad
    offence and a complementary back on a great one are the same player,
    and for scoring they are not.
    """
    if season is None:
        season = latest_season(conn, "xfp")
    if season is None:
        return {}
    sql = ("SELECT player, team, period, value FROM player_game_logs "
           "WHERE sport='nfl' AND season=? AND market='xfp'")
    args: list = [season]
    if upto_week is not None:
        # CAST for the reason volume_roles gives: `period` is zero-padded
        # TEXT and an uncast comparison silently matches every row.
        sql += " AND CAST(period AS INTEGER) < ?"
        args.append(int(upto_week))
    per: dict = {}
    team_week: dict = {}
    for r in conn.execute(sql, args):
        val = float(r["value"] or 0.0)
        key = _short_key(r["player"], r["team"])
        per.setdefault(key, {})[r["period"]] = val
        tk = (r["team"], r["period"])
        team_week[tk] = team_week.get(tk, 0.0) + val

    out: dict = {}
    for key, weeks in per.items():
        if len(weeks) < 2:
            continue
        recent = sorted(weeks, reverse=True)[:VOL_WEEKS]
        pg = sum(weeks[w] for w in recent) / len(recent)
        shares = []
        for w in recent:
            total = team_week.get((key[2], w)) or 0.0
            if total > 0:
                shares.append(weeks[w] / total)
        if not shares:
            continue
        out[key] = {"xfp_pg": round(pg, 3),
                    "xfp_share": round(sum(shares) / len(shares), 4),
                    "n_weeks": len(weeks)}
    return out


#: Box-score markets that prove a player actually touched the ball, and
#: the play-by-play aggregates that should therefore exist for him.
_BOX_MARKETS = ("carries", "targets", "rush_yds", "rec_yds", "receptions")
_PBP_MARKETS = ("xfp", "rz_car", "rz_tgt", "i5_car")


def season_teams(conn, season: int | None = None,
                 upto_week: int | None = None) -> dict:
    """``{folded full name: [teams]}`` for the season the maps come from.

    THE OFFSEASON MOVE. Every usage map is keyed by (initial, surname,
    team), and the team is not decoration — 2025 logged two ('d','moore')
    and two ('m','evans'). But a card built in the next season carries the
    player's NEW team, so DJ Moore's 2025 role sits under CHI while his
    card says BUF and the lookup misses. Measured on the Week 1 board,
    that was two of six touchdown cards.

    Full names resolve what initials cannot: "DJ Moore" is uniquely CHI
    in 2025, "Mike Evans" uniquely TB. So this maps the full name back to
    the team (or teams, for a mid-season trade) the logs know him by, and
    `usage_keys` walks them.
    """
    from .fantasy import _fold
    if season is None:
        season = latest_season(conn, "targets")
    if season is None:
        return {}
    sql = ("SELECT DISTINCT player, team FROM player_game_logs "
           "WHERE sport='nfl' AND season=? AND market IN "
           "('targets','carries','pass_att')")
    args: list = [season]
    if upto_week is not None:
        sql += " AND CAST(period AS INTEGER) < ?"
        args.append(int(upto_week))
    out: dict = {}
    for r in conn.execute(sql, args):
        if r["team"]:
            out.setdefault(_fold(r["player"]), []).append(r["team"])
    return out


def usage_keys(player: str, team: str, team_of: dict | None = None) -> list:
    """Keys to try for this player, his own card's team first.

    A list rather than one key, because following a player back to last
    season's team is a guess that must not silently outrank the direct
    match — and because a mid-season trade leaves him on two.
    """
    from .fantasy import _fold, _short_key
    keys = [_short_key(player, team)]
    for t in (team_of or {}).get(_fold(player), ()):
        k = _short_key(player, t)
        if k not in keys:
            keys.append(k)
    return keys


def from_maps(m: dict, keys: list):
    """First hit across the candidate keys, or None."""
    for k in keys:
        if k in m:
            return m[k]
    return None


def join_audit(conn, season: int | None = None, min_touches: float = 20.0) -> list:
    """`_join_audit`, kept between builds while the NFL logs are unchanged
    (it reads nothing else), like the maps below (`build_usage_maps`):
    0.8 seconds of every NFL build at 03:56 on 10 November."""
    from . import logcache
    return logcache.memo(conn, "nfl_join_audit", "nfl", None,
                         lambda: _join_audit(conn, season, min_touches),
                         code=_kept_code(), extra={"season": season, "min": min_touches})


def _join_audit(conn, season: int | None = None, min_touches: float = 20.0) -> list:
    """Players with real production whose play-by-play rows never join.

    THE CHECK THAT SHOULD HAVE EXISTED FIRST. `player_game_logs` holds
    two feeds under one schema — the weekly box score writing "Chris
    Godwin Jr." and the play-by-play writing "C.Godwin" — joined only by
    `fantasy._short_key`. When that key is wrong the rows do not
    disappear and nothing errors; the player simply has no measured
    usage, and every model that asks about him gets a confident answer
    built on nothing. It took a touchdown card missing an explanation to
    notice, and by then it had been true for 32 players a season.

    So: anyone with at least `min_touches` carries plus targets whose key
    finds no play-by-play row. Zero-production special-teamers are
    excluded by that floor rather than by name, because they genuinely
    have no play-by-play and reporting them would bury the real misses.

    Returns ``[(player, team, touches)]``, worst first. Empty is the
    healthy answer.
    """
    if season is None:
        season = latest_season(conn, "carries")
    if season is None:
        return []
    box: dict = {}
    for r in conn.execute(
            "SELECT player, team, SUM(value) v FROM player_game_logs "
            "WHERE sport='nfl' AND season=? AND market IN ('carries','targets') "
            "GROUP BY player, team", (season,)):
        box[_short_key(r["player"], r["team"])] = (
            r["player"], r["team"], float(r["v"] or 0.0))
    pbp = {_short_key(r["player"], r["team"]) for r in conn.execute(
        "SELECT DISTINCT player, team FROM player_game_logs WHERE sport='nfl' "
        "AND season=? AND market IN (%s)" % ",".join("?" * len(_PBP_MARKETS)),
        (season, *_PBP_MARKETS))}
    out = [v for k, v in box.items()
           if k not in pbp and v[2] >= min_touches]
    return sorted(out, key=lambda r: -r[2])


def build_usage_maps(conn, season: int | None = None,
                     upto_week: int | None = None) -> dict:
    """All three maps in one call — what nfl_build hands the pipeline. Empty
    maps (nothing ingested yet) leave the model exactly as it was.

    ``season``/``upto_week`` are for the replay, which must see only what
    had happened. Live callers pass neither and get today's database,
    which is already only what has happened.

    KEPT UNTIL WHAT THEY READ CHANGES (2026-11-10). The NFL build read the
    maps afresh every build: 1.9 seconds at 03:56 on 10 November, 7 to 9 on
    a cold disk, from rows that change when a week's results are ingested.
    A live call (neither argument) is kept by engine/logcache against every
    NFL season's log generations, the NFL games' lines (`_kept_inputs`:
    the red-zone map's implied totals read them) and the role detector's
    saved verdict (the snap and volume maps ask it), and the code below
    (`_kept_code`). The replay's calls, each as of its own week, are read
    as they always were, and so is any history file but the production one.
    """
    extra = _kept_inputs(conn) if season is None and upto_week is None else None
    if extra is None:
        return _usage_maps(conn, season, upto_week)
    from . import logcache
    return logcache.memo(conn, "nfl_usage_maps", "nfl", None,
                         lambda: _usage_maps(conn, None, None),
                         code=_kept_code(), extra=extra)


def _kept_code() -> tuple:
    """The source files the maps and the audit are worked out by."""
    from . import fantasy, ideagate, rolechange, tdbacktest, touchdowns
    from .sources import nflpbp
    return (__file__, fantasy.__file__, touchdowns.__file__, tdbacktest.__file__,
            ideagate.__file__, rolechange.__file__, nflpbp.__file__)


def _kept_inputs(conn) -> dict | None:
    """What the live maps read besides the NFL logs, for their kept copy's
    key: a digest of every NFL game's spread and total (`red_zone_usage`'s
    implied totals; the daily schedule pull and the closes fill them, not
    the builds) and the size and time of the role detector's saved verdict
    (engine/ideagate.role_verdict, refitted weekly). None for any history
    file but the production one, or when either cannot be read: the maps
    are then read from the table, as before."""
    from . import logcache
    if not logcache.enabled_for(conn):
        return None
    import hashlib
    import os
    from . import modelstate
    from .rolechange import STORE
    digest = hashlib.sha1()
    try:
        for row in conn.execute(
                "SELECT season, period, game_id, home, away, spread, total FROM games "
                "WHERE sport='nfl' AND spread IS NOT NULL AND total IS NOT NULL "
                "ORDER BY season, period, game_id"):
            digest.update(repr(tuple(row)).encode())
    except Exception:                                        # noqa: BLE001
        return None
    try:
        st = os.stat(modelstate.path(STORE))
        role = [st.st_size, st.st_mtime_ns]
    except OSError:
        role = None
    # The bridge's pull toward a position's rate is a switch (step AKS): a kept copy made on one side of it is not
    # the other's.
    return {"lines": digest.hexdigest(), "role": role, "eff_prior": eff_prior_on()}


def _usage_maps(conn, season: int | None, upto_week: int | None) -> dict:
    """`build_usage_maps`, read from the table."""
    return {"red_zone": red_zone_usage(conn), "snap": snap_shares(conn),
            "volume": volume_roles(conn, season, upto_week),
            "xfp": xfp_roles(conn, season, upto_week),
            "depth": depth_mix(conn, season, upto_week),
            "pocket": pocket_split(conn, season, upto_week),
            # Not a map of roles — the index that lets a player who
            # changed teams in the offseason still find his own.
            "team_of": season_teams(conn, season, upto_week)}
