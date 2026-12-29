"""End-to-end pipeline.

Given a slate, run every prop through projection -> betting model -> rules ->
explanation, and return ranked recommendations as plain dicts ready to be
serialised to JSON for the web UI or an API response.
"""

from __future__ import annotations

import os
from pathlib import Path

from .data_loader import load_slate, Slate
from .models import (MARKET_LABELS, live_to_dict, PASS_YDS, REC_YDS,
                     RECEPTIONS, ANYTIME_TD)
from . import statlogs
from .projection import build_projection
from .betting import evaluate_prop
from .rules import apply_rules, RuleConfig, game_has_started
from .explain import headline, summary, bullet_reasons
from .stadiums import stadium_to_dict
from .gamebets import (
    price_is_attributable as _price_is_attributable,
    UNATTRIBUTED_PRICE_WARNING as _UNATTRIBUTED_PRICE_WARNING,
    nfl_win_prob, price_moneyline, moneyline_to_dict,
    project_total, project_team_points, game_margin,
    price_total, price_team_total, price_spread,
    price_moneyline_sharp, price_total_sharp, price_spread_sharp,
)


def _half(x: float) -> float:
    """Round to the nearest half-point (how books post totals)."""
    return round(x * 2) / 2


def _avg(vals: list[float]):
    return round(sum(vals) / len(vals), 1) if vals else None


def _injury_status(decision) -> str:
    """The designation the rules engine found, or "" — read from the
    decision's own `health` check so this cannot disagree with the hold."""
    for c in getattr(decision, "checks", None) or []:
        if c.get("key") == "health":
            v = str(c.get("value") or "")
            return "" if v == "not listed" else v
    return ""


def _rec_to_dict(rec, prop, decision, proj, sport: str = "nfl") -> dict:
    vals = [g.value for g in prop.logs]
    return {
        "player": rec.player,
        "team": rec.team,
        "opponent": rec.opponent,
        "market": rec.market,
        "market_label": MARKET_LABELS.get(rec.market, rec.market),
        "position": prop.position,
        "usage_role": prop.usage_role,
        "headshot": prop.headshot,
        # THE DESIGNATION, ON THE ROW. `apply_rules` turns a Questionable /
        # Doubtful / Out listing into `recommended=False` plus a warning —
        # which took the player off the edge board and off nothing else.
        # The likelihood board and the touchdown watch read this same
        # row, never looked at `recommended`, and had no field to look
        # at: a player ruled out on Friday could sit at the top of "who
        # is most likely to hit" on Sunday with a live price beside him.
        # (Ethan, 2026-09-02: "some of them seem weird ... especially the
        # most likely bets.")
        "injury_status": _injury_status(decision),
        "side": rec.side,
        "book": rec.book,
        "line": rec.line,
        "odds": rec.odds,
        "projection": rec.projection,
        "proj_low": rec.proj_low,
        "proj_high": rec.proj_high,
        # The projection's own spread, so a ladder rung on a market with
        # no fitted mixture (passing yards) can be priced by the same
        # normal model that priced the main line — see likely._best_rung.
        "proj_std": round(float(getattr(proj, "std", 0.0) or 0.0), 3),
        "hit_prob": rec.hit_prob,
        # The claim BEFORE the shrink toward the market — what the fitter
        # learns on, never the shrunk number (see engine/backtest.py's
        # pairs comment). Not the model's uncorrected claim: live, the
        # calibration temperature has already been applied by the time
        # pick_side sees it, which is why the journal stores the
        # correction beside this number (engine/ledger.py) so
        # calibrate.undo_temperature can strip it back off.
        "raw_prob": rec.raw_prob,
        # The field's fair at pick time, beside the book we shopped
        # to. Evidence only; nothing prices from it yet.
        "fair_consensus": rec.fair_consensus,
        "consensus_books": rec.consensus_books,
        # The record's refusal, when it was the only gate this pick failed:
        # journaled on paper, never posted (betting.Recommendation).
        "record_hold": getattr(rec, "record_hold", None),
        # Priced from the sharp book's pair at this line — see
        # `betting.sharp_anchor_for`. `sharp_quoted` says whether the
        # sharp book quoted the prop at all, which is the droplet's
        # question about the odds payload, apart from whether it
        # disagreed with anyone.
        "sharp_anchored": rec.sharp_anchored,
        "sharp_fair": rec.sharp_fair,
        "sharp_quoted": bool(getattr(prop, "sharp_lines", None)),
        "fair_prob": rec.fair_prob,
        "edge": rec.edge,
        # The margin over the PRICE, and the rule that set the stake —
        # the two numbers that make a board of stakes readable.
        "net_edge": rec.net_edge,
        "stake_basis": rec.stake_basis,
        "ev_per_unit": rec.ev_per_unit,
        "confidence": rec.confidence,
        "stake_units": rec.stake_units,
        "grade": rec.grade, "has_market": rec.has_market,
        # §10/§8 — the unified 0–100 grade, market tier and volatility.
        "quality": rec.quality, "tier": rec.tier, "volatility": rec.volatility,
        "recent_values": vals[:12],
        "trend": rec.trend,
        "trend_delta": round(proj.form.trend_delta, 1),
        "recommended": decision.recommend,
        "warnings": decision.warnings,
        # HOW THIS NUMBER WAS BUILT, and what it had to clear. Both were
        # computed on every pick this site has ever made and both were
        # thrown away at the end of the function that computed them —
        # which left the card able to state a projection and unable to
        # show its arithmetic. See engine/chain.py.
        "chain": proj.chain,
        # WHAT THE DEFENCE GIVES UP TO HIM, and what the model did with it
        # (engine/defensevs.py, Ethan 2026-09-23) — drawn under the pick.
        "matchup_card": getattr(getattr(proj, "matchup", None), "card", None),
        "qb_card": getattr(getattr(proj, "injury", None), "qb_card", None),
        "mate_card": getattr(getattr(proj, "injury", None), "mate_card", None),
        "checks": decision.checks,
        "headline": headline(rec),
        "summary": summary(rec),
        "reasons": bullet_reasons(rec),
        "all_lines": [
            {"book": ln.book, "line": ln.line, "over_odds": ln.over_odds, "under_odds": ln.under_odds,
             **({"at": ln.updated} if getattr(ln, "updated", "") else {})}
            for ln in prop.lines
        ],
        # THE ALTERNATE LADDER, every rung with its own price, and the
        # sharp book's rungs beside it. The Most Likely board picks its
        # rung from here (`likely.from_prop`); nothing on the Edge board
        # reads it.
        "alt_lines": [
            {"book": ln.book, "line": ln.line, "over_odds": ln.over_odds, "under_odds": ln.under_odds}
            for ln in (getattr(prop, "alt_lines", None) or [])
        ],
        "alt_sharp_lines": [
            {"book": ln.book, "line": ln.line, "over_odds": ln.over_odds, "under_odds": ln.under_odds}
            for ln in (getattr(prop, "alt_sharp_lines", None) or [])
        ],
        # Per-player history for the Players & Trending pages.
        "logs": [
            {**_log_wind(prop, g, sport),
             "week": g.week, "opponent": g.opponent,
             "value": g.value, "home": g.home,
             **({"snaps": round(float(g.snaps), 2)} if getattr(g, "snaps", None) is not None else {}),
             **({"partial": True} if getattr(g, "partial", False) else {}),
             # A game carried in from last season says which (step AFH): its
             # week is that season's, and "Wk 9" twice on one chart was two years.
             **({"season": nfl_season_of(_SLATE_DATE.get("date")) - 1}
                if sport == "nfl" and getattr(g, "prior", False) else {})}
            for g in prop.logs
        ],
        "form": {
            "last1": _avg(vals[:1]),
            "last3": _avg(vals[:3]),
            "last5": _avg(vals[:5]),
            "last10": _avg(vals[:10]),
            # THIS SEASON'S GAMES (step AFI, 2026-11-25): a game carried in
            # from last season (`prior`) is in the windows, never in Season.
            "season": _avg([g.value for g in prop.logs if not getattr(g, "prior", False)]),
            "career": prop.career_avg,
            "vs_opponent": prop.vs_opponent_avg,
        },
    }


# The slate's own date, set once per build. A game log carries a week
# number but not a year, so the season has to come from the board it is
# being rendered for.
_SLATE_DATE: dict[str, str] = {}


def nfl_season_of(date_str: str | None) -> int:
    """The SEASON a date belongs to, which is not its calendar year.

    An NFL season spans the new year: week 18 of the 2025 season is played
    in January 2026, and the playoffs run to February. Keying on the
    calendar year sent every January game looking in a season the database
    had not started yet — the first version of the conditions column came
    back empty for exactly this reason, on a slate dated 2026-01-04 whose
    games are all stored under 2025.

    March is the cut: the league year opens in mid-March, so anything before
    it still belongs to the season that started the previous autumn.
    """
    import datetime as _dt
    if date_str:
        try:
            d = _dt.date.fromisoformat(str(date_str)[:10])
        except ValueError:
            d = _dt.date.today()
    else:
        d = _dt.date.today()
    return d.year - 1 if d.month < 3 else d.year


def _wind_index(season: int | None = None) -> dict[str, float]:
    """Per-game wind for one NFL season, loaded once.

    Cached on the function because a slate builds a few hundred prop rows and
    each one walks a dozen logs — that is thousands of lookups against the
    same ~190-row table. Returns {} when there is no history database, which
    is the normal state of a fresh clone, and the conditions column is then
    omitted rather than rendered blank.
    """
    season = season or nfl_season_of(None)
    cache = _wind_index.__dict__.setdefault("_cache", {})
    if season in cache:
        return cache[season]
    try:
        from .db import connect, nfl_game_winds
        with connect() as conn:
            cache[season] = nfl_game_winds(conn, season)
    except Exception:
        # A missing or unreadable database must never take a slate down; a
        # board with no wind column is a board, a board that fails to build
        # is nothing.
        cache[season] = {}
    return cache[season]


def _log_wind(prop, log, sport: str = "nfl") -> dict:
    """Wind for one past game, or {} if it is not known.

    The player feed does not say which side was home — nflverse weekly rows
    carry no home flag, and GameLog defaults it to True — so rather than
    trust that, try BOTH orderings of the matchup. Only one of "A@B" and
    "B@A" is a real game, so the ambiguity resolves itself and the column
    stops depending on a field that is not actually populated.

    NFL ONLY, and the guard is not hypothetical. `nfl_game_winds` keys a
    game "AWAY@HOME" on abbreviations, and college football shares
    several of them with the NFL — Miami, Cincinnati, Houston, Buffalo.
    A college log whose matchup happens to spell an NFL game would
    otherwise be stamped with that Sunday's wind and journaled as a
    measured condition of a Saturday.
    """
    if sport != "nfl":
        return {}
    team = (getattr(prop, "team", "") or "").upper()
    opp = (getattr(log, "opponent", "") or "").upper()
    if not team or not opp:
        return {}
    idx = _wind_index(nfl_season_of(getattr(log, "date", None)
                                    or _SLATE_DATE.get("date")))
    for gid in (f"{opp}@{team}", f"{team}@{opp}"):
        if gid in idx:
            return {"wind": round(idx[gid])}
    return {}


def _opportunity_shares(slate) -> dict:
    """Each player's share of his team's skill-position workload.

    Derived from the volume markets already on the slate (rush yards for backs,
    receptions/receiving yards for pass catchers) — a usable stand-in for the
    touch/target share the touchdown model wants, since play-by-play isn't
    ingested.
    """
    from .models import RUSH_YDS, REC_YDS, RECEPTIONS

    def _mean(prop):
        vals = [g.value for g in prop.logs]
        return sum(vals) / len(vals) if vals else 0.0

    volume: dict[tuple[str, str], float] = {}
    for prop in slate.props:
        if prop.market not in (RUSH_YDS, REC_YDS, RECEPTIONS):
            continue
        # Receptions and receiving yards describe the same role; keep the larger
        # signal rather than double-counting a pass catcher.
        key = (prop.team, prop.player)
        volume[key] = max(volume.get(key, 0.0), _mean(prop))

    team_totals: dict[str, float] = {}
    for (team, _player), v in volume.items():
        team_totals[team] = team_totals.get(team, 0.0) + v
    return {key: (v / team_totals[key[0]] if team_totals.get(key[0]) else 0.0)
            for key, v in volume.items()}


def _partner_inputs(slate, cache: dict) -> dict:
    """What `_partner_back` reads, built once a slate: each player's volume props, volume and team total (as
    `_opportunity_shares` reads them) and each team's names on the slate."""
    if "vol" not in cache:
        from .models import REC_YDS, RECEPTIONS, RUSH_YDS
        from .tdpartner import volume
        props: dict = {}
        playing: dict = {}
        for p in slate.props:
            playing.setdefault(p.team, set()).add(p.player)
            if p.market in (RUSH_YDS, REC_YDS, RECEPTIONS):
                props.setdefault((p.team, p.player), []).append(p)
        vol = {k: volume(v) for k, v in props.items()}
        tot: dict = {}
        for (team, _player), v in vol.items():
            tot[team] = tot.get(team, 0.0) + v
        cache.update(vol=vol, tot=tot, props=props, playing=playing)
    return cache


def _partner_back(slate, prop, game, share, red_zone, cache: dict) -> tuple:
    """(share, red zone, the prop the chance reads, the partner) for a back whose backfield partner plays tonight
    after missing some of the back's recent games (engine/tdpartner, step AIE): the three inputs over the games both
    played. The inputs as given, and two Nones, otherwise."""
    from .tdpartner import chance_prop, find, stepped_up, up_words, volume, words
    try:
        c = _partner_inputs(slate, cache)
        info = find(prop, game, c["playing"].get(prop.team, set()))
    except Exception:                                        # noqa: BLE001
        info = None
    if not info:
        # THE BACK AHEAD OUT A WHILE (step AIG): the share and the red-zone carries take the carries lift the
        # teammate step measured for this spot; the touchdown history stays as it is.
        try:
            up = stepped_up(prop, game)
        except Exception:                                    # noqa: BLE001
            up = None
        if not up:
            return share, red_zone, None, None
        lifted = red_zone.carries_lifted(up["lift"]) if getattr(red_zone, "rz_touch_share", None) is not None \
            and getattr(red_zone, "measured", False) else red_zone
        return min(1.0, share * up["lift"]), lifted, None, {**up, "reason": up_words(up, prop.player)}
    key = (prop.team, prop.player)
    v, tot = c["vol"].get(key), c["tot"].get(prop.team)
    if v is not None and tot:
        v_on = volume(c["props"].get(key) or [], info["shared"])
        rest = tot - v + v_on
        share = v_on / rest if rest > 0 else share
    rz = red_zone.over(info["shared"]) if getattr(red_zone, "by_week", None) else None
    return share, rz or red_zone, chance_prop(prop, info["shared"]), {**info, "reason": words(info, prop.player)}


def _game_key(game):
    """One game, keyed the way both teams agree on."""
    if game is None:
        return None
    return tuple(sorted((getattr(game, "home", ""), getattr(game, "away", ""))))


def _td_board_fairs(candidates: list, slate, census: dict | None = None) -> dict:
    """``{(game key, player): FairQuote}`` from the scorer board.

    Measured PER BOOK, not off each player's best price. The board takes
    the best price across books for every player, and summing those sums
    a line no book offers — best price is the lowest implied probability,
    so the sum comes in low and the hold with it. On a two-book slate
    that erased 13% of the real margin, and it compounds with every book
    added. Under-stating the hold makes the book look fairer than it is
    and inflates every edge, which is the exact error this whole path
    exists to remove.

    So one book's complete board sets the margin AND supplies the price
    that gets de-vigged, while the pick is still graded against the best
    price anyone offers. That is also what makes an outlier detectable:
    fair comes from the consensus, edge comes from one book being out of
    line with it.
    """
    from .devig import board_fair, expected_distinct_scorers, MIN_PRICED
    from .odds import american_to_prob
    from .touchdowns import expected_team_tds, team_implied_total

    games, by_game = {}, {}
    for c in candidates:
        g = c.get("game")
        k = _game_key(g)
        if k is None:
            continue
        games[k] = g
        prop = c.get("prop")
        for line in getattr(prop, "lines", None) or []:
            odds = getattr(line, "over_odds", None)
            book = (getattr(line, "book", "") or "").lower()
            if not odds or not book:
                continue
            by_game.setdefault(k, {}).setdefault(book, {})[
                prop.player] = american_to_prob(int(odds))

    from .devig import hold_multiplier, reference_book

    note = census if census is not None else {}
    note.setdefault("games", 0)
    note.setdefault("measured", 0)
    note.setdefault("no_line", 0)
    note.setdefault("unmeasurable", 0)
    note.setdefault("boards", [])

    out: dict = {}
    for k, books in by_game.items():
        note["games"] += 1
        g = games.get(k)
        # MEASURED, NOT MERELY NON-ZERO. This read `not g.total`, and
        # `Game.total` defaults to 44.0 — truthy — so this branch could
        # never fire and the census bucket it feeds always read zero.
        # Every game without a posted total was priced here off an
        # implied 22.0 points a side, which is what `team_implied_total`
        # returns from the 44.0/0.0 defaults, and the touchdown board
        # could not tell that from a real 44.
        if g is None or not getattr(g, "total_is_posted", False):
            note["no_line"] += 1
            continue
        try:
            a = expected_team_tds(team_implied_total(g, g.home))
            b = expected_team_tds(team_implied_total(g, g.away))
        except Exception:                                     # noqa: BLE001
            note["no_line"] += 1
            continue
        scorers = expected_distinct_scorers(a, b)
        got = board_fair(books, scorers)
        if not got:
            # WHY, not just that it failed. "Every row fell back" is not
            # a diagnosis — a game with four quoted players and a game
            # whose prices sum below its own line are different problems
            # with different fixes, and without this the reader is left
            # guessing which.
            ref = reference_book(books)
            prices = list((books.get(ref) or {}).values())
            note["unmeasurable"] += 1
            note["boards"].append({
                "game": "/".join(str(x) for x in k), "book": ref,
                "listed": len(prices), "sum": round(sum(prices), 3),
                "scorers": round(scorers, 2),
                "why": ("thin" if len(prices) < MIN_PRICED
                        else "no margin" if hold_multiplier(prices, scorers)
                        is None else "unsolved")})
            continue
        note["measured"] += 1
        for player, quote in got.items():
            out[(k, player)] = quote
    return out


#: What each scorer carries into `td_field` (the game plan's "Who scores").
_TD_FIELD_KEYS = ("player", "team", "opponent", "position", "headshot", "model_prob", "odds", "book",
                  "implied_total", "rz_chances", "goal_line", "goal_line_text", "injury_status",
                  "market", "market_label", "side", "line",
                  # WHY HIM (engine/gameparlays, 2026-11-14): the touchdown
                  # model's own reasons — his goal-line work, his red-zone
                  # share, the defence, the weather — which each game's
                  # touchdown pairs say on their cards.
                  "reasons", "home", "away", "game_date", "kickoff")


#: The touchdown model's footnotes about its own mechanics, left off the
#: field's reasons (engine/gameparlays shows the rest on its cards).
_TD_FOOTNOTES = ("Running back:", "Team total:", "Quarterback:", "Depth receiver:")


def td_field_rows(rows) -> list[dict]:
    """Every quoted scorer, slim (`td_field`): the keys above, his reasons
    capped at five and without the model's footnotes. College's build
    writes its own field through here too."""
    out = []
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        x = {k: r.get(k) for k in _TD_FIELD_KEYS}
        x["reasons"] = [str(t) for t in (r.get("reasons") or [])
                        if t and not str(t).startswith(_TD_FOOTNOTES)][:5]
        out.append(x)
    return out


def _long_shots(slate, usage: dict | None = None,
                census: dict | None = None) -> tuple[list[dict], list[dict]]:
    """Anytime-touchdown board: ``(value picks, most-likely watchlist)``.

    The picks apply the odds window and the edge bar; the watchlist ranks
    every quoted scorer by model probability with NO window — the -260
    bell cow the script loves shows up there with his price and EV shown
    honestly, never journaled (see touchdowns.td_watchlist for Ethan's
    ask and why the value bar itself did not move). The watchlist is the
    WHOLE ranked menu; the Long Shots page takes its five off the top
    where the payload is assembled, and the likelihood board is offered
    all of it.

    ``usage`` optionally carries MEASURED roles from ingested logs
    (engine.nflusage): per-player red-zone usage, snap shares, and each
    player's share of his offence's expected fantasy points. That last
    one measured AUC 0.696 on held-out seasons against 0.576 for
    red-zone carries, which the docs had called the best predictor the
    model could not see; it was the second best. Without any of it the
    model infers from volume, exactly as before."""
    from .models import ANYTIME_TD
    from .touchdowns import build_td_longshots, td_watchlist
    from .fantasy import _short_key
    from .odds import bettable_lines, prefer_sportsbook

    from .nflusage import from_maps, usage_keys
    usage = usage or {}
    rz_map = usage.get("red_zone") or {}
    snap_map = usage.get("snap") or {}
    xfp_map = usage.get("xfp") or {}
    # Follows a player who changed teams in the offseason back to the
    # team the maps were built from — see nflusage.season_teams. On the
    # Week 1 board that was two of six touchdown cards.
    team_of = usage.get("team_of") or {}
    shares = _opportunity_shares(slate)
    partner_cache: dict = {}
    candidates = []
    for prop in slate.props:
        if prop.market != ANYTIME_TD or not prop.lines:
            continue
        # NOT `max(prop.lines, ...)`. `parse_event_scorers` indexes every
        # book in the payload including the sharp one, and on a longshot
        # the sharp book's thin margin makes it the LONGEST price on the
        # board — so a bare max named a book the reader cannot bet at.
        # See `odds.bettable_lines` for the whole shape of it.
        # An exchange's price only when a sportsbook is within a hair of it
        # (odds.prefer_sportsbook — Ethan, 2026-09-26).
        best = prefer_sportsbook(bettable_lines(prop.lines))
        if best is None:
            continue
        keys = usage_keys(prop.player, prop.team, team_of)
        # THE BACKFIELD PARTNER BACK (engine/tdpartner, step AIE): a back's inputs over the games both played.
        rz_seen = from_maps(rz_map, keys)
        share, rz, chance, partner = _partner_back(slate, prop, slate.game_for(prop),
                                                   shares.get((prop.team, prop.player), 0.15),
                                                   rz_seen, partner_cache)
        candidates.append({
            "prop": prop, "game": slate.game_for(prop),
            "opponent": slate.team(prop.opponent),
            "opportunity_share": share,
            "odds": best.over_odds, "book": best.book,
            "under_odds": best.under_odds,
            "red_zone": rz,
            # Its counts as they happened, for the words (touchdowns.td_probability ``shown_red_zone``).
            **({"chance_prop": chance, "partner_back": partner, "red_zone_shown": rz_seen} if partner else {}),
            "snap_share": from_maps(snap_map, keys),
            # His slice of the offence's expected points — the strongest
            # touchdown signal we record, and one engine/touchdowns could
            # not see until now (engine.nflusage.xfp_roles).
            "xfp": from_maps(xfp_map, keys),
        })
    # THE HOLD, MEASURED OFF THIS BOARD instead of assumed at 6%.
    # longshots.ONE_SIDED_HOLD says of itself that "real hold on a
    # longshot prop is usually wider than 6%, which means this
    # understates the book's true margin and the edge on these picks is
    # the optimistic bound of a range". Anytime-touchdown markets run
    # 22-35% overround. Every input needed to measure it is already here:
    # the board holds every quoted scorer in a game and the schedule
    # holds that game's total and spread (engine.devig.board_hold).
    #
    # Correcting it is protective, not permissive. `build_pick` shrinks
    # the model toward the market, so a wider hold pulls the model DOWN
    # and cuts EV — on the Week 1 board a +300 pick went from +0.132 to
    # +0.045 per unit at a 30% hold.
    #
    # The margin is shared out by the POWER method, not evenly: books
    # load more vig onto longshots than onto short prices, and splitting
    # it evenly over-corrects the bell-cow while flattering the dart. On
    # a 22-player board those two treatments disagree by a tenth of the
    # price at each end (engine/devig's module note has the table).
    fairs = _td_board_fairs(candidates, slate, census)
    for c in candidates:
        c["hold"] = fairs.get((_game_key(c.get("game")),
                               getattr(c.get("prop"), "player", None)))
    picks = [p.to_dict() for p in build_td_longshots(candidates, census=census)]
    # The most-likely list dedupes against the picks but is NOT a
    # top-up: MLB trims its watch to fill a three-row board, and that
    # exact semantics would hide the near-lock precisely on the weeks
    # the value board is full — the shape of the complaint that built
    # this. Football always shows its most likely scorers.
    have = {p.get("player") for p in picks}
    # EVERY QUOTED SCORER, RANKED — not the page's five. `td_watchlist`
    # defaults to TD_WATCH_LIMIT because the Long Shots page shows five
    # most-likely scorers under its value picks, and this function fed
    # that same five to the likelihood board, which seats up to
    # `likely.PER_MARKET` (eight) touchdown rows ABOVE a 55% floor. Five
    # offered, one of them chalk past the price cap, and the floor
    # taking its share left a Sunday board with two or three scorers
    # while the sixth and seventh bell cows at -200 — over the floor,
    # under the cap — were never handed in. Ethan, 2026-09-08: "we have
    # player props just barely any money lines or touchdown." The board
    # is offered the whole ranked list and applies its own cuts; the
    # page's five is sliced where the page's key is published
    # (`run_slate`).
    watch = [w for w in td_watchlist(candidates, limit=0)
             if w.get("player") not in have]
    return picks, watch


from . import boards as _boards                          # noqa: E402


def td_chances(slate, usage: dict | None = None) -> dict:
    """Every skill player's chance to score, quoted or not:
    ``{(team, player): {"prob", "raw", "reasons", "quoted"}}``.

    THE FANTASY WEEK'S TOUCHDOWNS (engine/fantasyweek, 2026-10-22). The
    long-shot pipeline above prices only the scorers a book quotes, and a
    fantasy roster holds plenty nobody hangs a price on: a backup back, a
    tight end two. Every one of them already has an anytime-touchdown prop
    on the slate (sources/nflverse.build_slate builds one per skill player),
    so this runs the same model over all of them, with the inputs the
    touchdown watch hands it (touchdowns.td_watchlist): his share of the
    workload, his red-zone work and his slice of the offence's expected
    points.

    CALIBRATED THE SAME WAY. `calibrate.calibrated` is the curve the
    touchdown board applies (temperature or isotonic, whichever won its
    bake-off). Where a book quotes him, the number is also pulled toward
    the book's de-vigged price by the same shrink the board's own rows use
    (`longshots.calibrated_prob`), so a fantasy card and the touchdown
    watch never disagree about the same man."""
    from .models import ANYTIME_TD
    from .touchdowns import td_probability
    from .calibrate import calibrated
    from .longshots import calibrated_prob
    from .odds import bettable_lines, prefer_sportsbook
    from .nflusage import from_maps, usage_keys
    from .statmath import clamp
    usage = usage or {}
    rz_map = usage.get("red_zone") or {}
    xfp_map = usage.get("xfp") or {}
    team_of = usage.get("team_of") or {}
    shares = _opportunity_shares(slate)
    partner_cache: dict = {}
    out: dict = {}
    for prop in slate.props:
        if prop.market != ANYTIME_TD:
            continue
        key = (prop.team, prop.player)
        if key in out:
            continue
        try:
            keys = usage_keys(prop.player, prop.team, team_of)
            # The same backfield-partner read the touchdown watch takes (engine/tdpartner, step AIE).
            rz_seen = from_maps(rz_map, keys)
            share, rz, chance, partner = _partner_back(slate, prop, slate.game_for(prop), shares.get(key, 0.15),
                                                       rz_seen, partner_cache)
            raw, info = td_probability(chance or prop, slate.game_for(prop), slate.team(prop.opponent),
                                       share, rz, from_maps(xfp_map, keys), shown_red_zone=rz_seen)
            if partner:
                info["reasons"] = [partner["reason"], *(info.get("reasons") or [])]
        except Exception:                                    # noqa: BLE001
            continue
        prob = clamp(calibrated("nfl", ANYTIME_TD, raw), 1e-4, 0.999)
        best = prefer_sportsbook(bettable_lines(prop.lines or []))
        quoted = False
        if best is not None and best.over_odds:
            try:
                prob, _implied = calibrated_prob("nfl", ANYTIME_TD, raw, int(best.over_odds),
                                                 best.under_odds)
                quoted = True
            except Exception:                                # noqa: BLE001
                pass
        out[key] = {"prob": round(float(prob), 4), "raw": round(float(raw), 4),
                    "reasons": list((info or {}).get("reasons") or [])[:4],
                    "quoted": quoted}
    return out


def _playoff_picture(slate) -> dict:
    """Who is in, who is out and whose stars may sit (engine/restwatch), off our own finals: an empty picture where
    they cannot be read."""
    try:
        from . import restwatch
        from .db import connect
        conn = connect()
        try:
            out = [i.player for g in slate.games for i in g.injuries
                   if str(i.status or "").upper() in ("OUT", "DOUBTFUL", "IR")]
            pic = restwatch.picture(conn, out_men=out)
            # A REST READ OFF THE HEADLINES (engine/restnews), treated as one in the hand-kept file: off until the owner
            # has said so (QB_REST_NEWS=on), because it takes that club's picks off.
            from . import restnews
            if pic.get("final_week") and restnews.on():
                hurt = {str(i.player).lower() for g in slate.games for i in g.injuries if i.status}
                told = restnews.said(restnews.headlines(), {c: [n for n in f["names"] if n.lower() not in hurt]
                                                            for c, f in pic["final_week"].items()})
                rests = [{"team": c, "week": pic["week"], "note": h["title"]} for c, h in told.items() if h["word"] == "rest"]
                if rests:
                    pic = restwatch.picture(conn, out_men=out, told=rests)
            return pic
        finally:
            conn.close()
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  the playoff picture not read ({type(exc).__name__}: {exc})")
        return {"teams": {}, "active": False, "note": "", "unread": type(exc).__name__}


def _likely_board(results: list, td_picks: list, td_watch: list,
                  census: dict | None = None, game_bets=None,
                  census_by_kind: dict | None = None,
                  cut: list | None = None, previous=None,
                  turnover: dict | None = None, leans: dict | None = None,
                  lean_report: dict | None = None, past_cap: list | None = None) -> list:
    """The likelihood board — see `engine.likely` for why it exists.

    `game_bets` are the cards `_game_bets` priced for the edge board; the
    likelihood board ranks the ones whose market has been measured to
    rank (today: the moneyline) beside the player rows.

    `cut` is filled with the rows the board's display caps dropped — see
    `likely.build`. They are for `potd.attach` and are never published.
    `previous` is last build's board for the hold, `turnover` what
    changed against it (`likely.HOLD_MARGIN`); `past_cap` the likely legs
    the price cap keeps off (`likely.past_cap_rows`), never picks."""
    from .likely import build
    try:
        return build(results, td_picks, td_watch, sport="nfl",
                     census=census, game_bets=game_bets,
                     census_by_kind=census_by_kind, cut=cut,
                     previous=previous, turnover=turnover,
                     leans=leans, lean_report=lean_report, past_cap=past_cap)
    except Exception:                                         # noqa: BLE001
        # A second board must never cost the first one. This is an
        # additional view of rows that are already published; if it
        # cannot be assembled the page renders empty rather than the
        # slate failing to build at all.
        return []


#: What the Best Bets board sorts its third term on.
#:
#: "prob" — the model's own probability that the pick lands.
#: "edge"  — claimed probability minus the market's fair price.
#:
#: WHY THIS MOVED, and what the measurement actually said. `stakecheck
#: --info` put the claimed edge's AUC at 0.471 over 931 settled bets:
#: BELOW a coin flip. The model's probability scored 0.589 and the
#: market's implied probability scored 0.589 — identical to three
#: decimals. So the board's third sort term was the one number in the row
#: carrying no information about what wins.
#:
#: AND THE HONEST CAVEAT, because ordering by probability is not the
#: upgrade it sounds like. `stakecheck --select` measured the same pool
#: under all three orderings and found prob and market agree on 94% of
#: the top quarter. Sorting by probability IS very nearly sorting by
#: price: it shortens the average price rather than adding information,
#: and the P&L consequence follows from that alone. Ethan chose it with
#: that stated (2026-09-06), and it is switchable so the claim can be
#: re-measured rather than argued about.
BOARD_ORDER = os.environ.get("QB_BOARD_ORDER", "prob").strip().lower()


def order_key(r: dict, order: str | None = None) -> tuple:
    """The board's sort key for one row, highest first.

    ONE FUNCTION, FOUR CALLERS — both pipelines, props and game bets —
    because this tuple was hand-copied into four files and changing the
    third term in three of them is how the NFL board and the MLB board
    quietly start disagreeing about what "best" means.

    PROPS AND GAME BETS DO NOT SHARE A PROBABILITY FIELD. A prop card
    carries `hit_prob`; a moneyline, spread or total carries `win_prob`
    (engine/gamebets.py). A sort reading only `hit_prob` would hand every
    game bet a 0.0 and sink the entire Game Lines section to the bottom
    of the board — not an error anyone would see, just the picks quietly
    reordered wrongly. Both keys are read here for that reason.

    `confidence` stays ahead of the ranking term (Ethan's call): only the
    third element moves, so the coarse tiering is untouched and any
    change in the board is attributable to the key rather than to two
    things at once.
    """
    # `order` is a PARAMETER and not just the module constant so that the
    # other arm is reachable without reloading this module. It is not a
    # convenience: reloading `engine.pipeline` rebinds `order_key` to a new
    # function object while `engine.mlb.pipeline` keeps the old one, which
    # silently breaks the guarantee that both boards sort by one rule —
    # and a test written the reload way created exactly that.
    if order is None:
        order = BOARD_ORDER
    prob = r.get("hit_prob")
    if prob is None:
        prob = r.get("win_prob")
    third = float(prob or 0.0) if order == "prob" else float(
        r.get("edge") or 0.0)
    return (bool(r.get("recommended")), float(r.get("confidence") or 0.0),
            third)


def _finish_bet(d: dict, g, config: RuleConfig) -> dict:
    started = game_has_started(g)
    # No Leans (docs §10): a lean is a bet that failed the filter published
    # anyway. Lean-graded game bets still render, but never as picks.
    # A STALE PRICE IS SHOWN, NEVER RECOMMENDED. The two ceilings in
    # `oddsapi` split "too old to bet" from "too old to show": between
    # them the card goes on the page with its age on it, and this is
    # where the second half of that promise is kept. Reading the flag off
    # the game rather than the row because `_finish_bet` is the one place
    # every game card passes through.
    _stale_price = bool(getattr(g, "price_stale", False))
    # The book is NOT on the card yet at this point — `attach_books`
    # runs further down — so the unattributed-price rule (#207) is
    # applied there rather than here, where it would read every card as
    # unattributed.
    d["recommended"] = (d["grade"] not in ("Pass", "Lean")
                        and d["confidence"] >= config.min_confidence
                        and d["edge"] >= config.min_edge
                        and d["odds"] >= config.max_juice
                        and not _stale_price
                        and not (config.block_live_games and started))
    if _stale_price:
        d.setdefault("warnings", []).append(
            "Price is older than our freshness bar — shown with its age, "
            "not recommended until a fresh pull confirms it")
    if started:
        d.setdefault("warnings", []).append(
            "Game already started — pre-game model cannot price an in-play market")
    d["live"] = bool(g.live and g.live.state == "live")
    # …AND WHETHER IT HAS STARTED AT ALL, which is the wider fact and the
    # one a downstream reader actually needs. `game_has_started` is True
    # for live OR final — "once a pre-game projection is stale and the
    # book is pricing something our model isn't modelling" — and until
    # now that fact died here, used for `recommended` and a warning and
    # never written onto the card. `likely.from_game_bet` refuses `live`
    # and so admitted every FINISHED game: a settled result, ranked on a
    # board called Most Likely To Hit.
    d["started"] = started
    d["date"] = g.date
    d["kickoff"] = g.kickoff
    # THE GAME'S OWN SPREAD, ON EVERY CARD IT PRICES. A moneyline card
    # carries the h2h pair and nothing else, so nothing downstream could
    # ask the one question that catches a broken price: does this
    # moneyline agree with the same game's spread about who wins
    # (`likely.SPREAD_COHERENCE`)? The number is the HOME spread and is
    # None when no book posted one — an unposted line is not a zero.
    d["game_spread"] = g.spread if g.spread_is_posted else None
    # …AND HOW OLD THE PRICE IS. The board's `priced_at` dates the last
    # PULL; this dates the payload THIS game's markets were actually read
    # from, which on a cached cycle are hours apart (see
    # engine.models.Game.price_age_s and oddsapi.MAX_GAME_PRICE_AGE).
    d["price_age_s"] = getattr(g, "price_age_s", None)
    d["priced_from"] = getattr(g, "priced_from", "") or ""
    # …AND WHETHER THAT AGE IS PAST THE FRESHNESS BAR. The row still
    # SHOWS — an empty board is its own failure (Ethan, 2026-09-08: "We
    # have barely any moneylines show and barley and touchdowns shown")
    # — but a price that may have moved cannot be handed to a reader as a
    # current recommendation, so `recommended` is withdrawn below.
    d["price_stale"] = bool(getattr(g, "price_stale", False))
    # …AND WHOSE PRICE IT IS. Both sides ride along, because the
    # likelihood board flips a card to the favourite and the book has to
    # flip with the price (`likely.from_game_bet`).
    # …AND WHOSE PRICE IT IS. Moved to `gamebets.attach_books` on
    # 2026-09-09 so baseball gets the same names off the same rule: this
    # block was football-only, and MLB's own `_finish_bet` had no
    # equivalent, so every baseball game card published a price with no
    # shop beside it.
    from .gamebets import attach_books as _attach_books
    _attach_books(d, g)
    # A TEAM TOTAL GETS NO BOOK, and that is the honest answer rather
    # than a gap. Nothing here quotes one: the number is derived from
    # the game total and the spread, so there is no book posting it and
    # no name to print. See `price_team_total`.
    #
    # THE EDGE BOARD NOW GATES ON A MISSING NAME (#207, 2026-09-16), and
    # the hold that stood here has the measurement it was waiting for.
    #
    # What it said: applying the Most Likely board's rule here "would
    # ALSO withdraw the recommendation from every NFL game bet on a build
    # where the books happen to be missing — and whether that is the
    # droplet's state tonight is exactly what cannot be checked from
    # here. One unverified swing the night before Week 1 is enough."
    #
    # It has now been checked. Ethan ran the FILLER census on production:
    # 80 NFL game rows, 32 of them naming no book — and all 32 were team
    # totals, which by construction have no book to name. Every one of
    # the other 48 named one. So the rule costs the live board nothing,
    # and what it refuses is the shape that produced MIN ML -220 beside a
    # market at -125.
    #
    # APPLIED HERE, BELOW `attach_books`, because that is where the name
    # arrives. A first draft put it up with the other bars and read every
    # card as unattributed, which would have emptied the board — the
    # exact swing the hold was written to prevent.
    if not _price_is_attributable(d):
        d["recommended"] = False
        d.setdefault("warnings", []).append(_UNATTRIBUTED_PRICE_WARNING)
    # Schedule fatigue, for the side the bet is actually about. A short week
    # or a body clock three hours out is a spread's business at least as
    # much as a prop's, so a game bet that journals NULL leaves the miner
    # half-blind on the market where rest is most often the story.
    #
    # ONLY WHEN THERE IS ONE SUBJECT. `team` is the side the bet is on for
    # moneylines, spreads and team totals, and is empty string for a GAME
    # total — which is about both teams and belongs to neither. Filling
    # that in with the home side's rest would put two different meanings in
    # one column, and a dimension that means different things in different
    # rows is worse than one that is absent: the miner would convict on a
    # pocket that does not exist.
    d["rest_days"] = d["body_clock"] = None
    subject = (d.get("team") or "").strip()
    if subject:
        try:
            from .fatigue import state_for as _fatigue_state
            _st = _fatigue_state(g, subject) or {}
            d["rest_days"] = _st.get("rest_days")
            d["body_clock"] = _st.get("body_clock")
        except Exception:                                     # noqa: BLE001
            pass
    # §6's coverage tell: how much ZONE the defence this player faces
    # plays, from participation data for games already played.
    #
    # A PROJECTION, and it has to be. Tonight's coverage is a fact about a
    # game that has not happened; what lands on the row is what that
    # defence HAS been doing, which is knowable when the bet is placed.
    # Journaling the actual would be journaling the future — the same
    # mistake `tto_proj` exists to avoid.
    #
    # NULL when unmeasured, and unmeasured is the normal case early: Week
    # 1 has no season-to-date behind it, and a season's file is only
    # published as the weeks are played. `coverage_band` returns None for
    # NULL rather than "balanced", so an unmeasured pick never pools with
    # a genuinely balanced defence.
    d["opp_zone_rate"] = _opp_zone_rate(g, d)
    # THE LOSS MINER'S CLOSURES, on the game cards too (`gamebets.
    # loss_veto`): asked last, once the rest and the body clock are on the
    # card, with what the journal will write for this bet.
    from .gamebets import apply_loss_veto as _apply_loss_veto
    return _apply_loss_veto("nfl", d, g)


#: (season, opponent) → zone rate. A season's participation file is ~49 MB
#: and every prop on the slate asks the same question about the same dozen
#: defences, so the file is read once per season per build and every
#: defence's answer kept from that one read.
_ZONE_CACHE: dict = {}


def _season_of(g) -> int | None:
    """The nflverse SEASON a game belongs to, from its date.

    `Game` has no `season` field — it carries `date`, `week`, `home` and
    `away` — and the first cut of `_opp_zone_rate` read
    `getattr(g, "season", None)`. That returns None on every game ever
    built, so the whole coverage dimension was silently inert: journaled
    as NULL, banded as None, mined as nothing. Exactly the failure
    `engine/datause.py` exists to catch, and exactly the one it cannot —
    that auditor checks whether a symbol is MENTIONED, not whether it ever
    produces a value.

    A season runs September to February, so January and February belong to
    the PREVIOUS season's year, which is how nflverse keys its files. A
    naive `date[:4]` would ask for a 2027 participation file during the
    2026 playoffs and get a 404 that reads as "no data".
    """
    d = str(getattr(g, "date", "") or "")
    try:
        year, month = int(d[:4]), int(d[5:7])
    except (TypeError, ValueError):
        return None
    return year if month >= 3 else year - 1


def _opp_zone_rate(g, d):
    """The opposing defence's zone rate, or None when we cannot say.

    Degrades to None on every failure path on purpose. A missing feed, a
    season not yet published, a team code the file does not carry — all of
    them mean "not measured", and none of them should take down a board
    build over a dimension that prices nothing.
    """
    opp = (d.get("opponent") or "").strip().upper()
    season = _season_of(g)
    if not opp or not season:
        return None
    key = (season, opp)
    if key in _ZONE_CACHE:
        return _ZONE_CACHE[key]
    if (season, None) in _ZONE_CACHE:            # read already; not a team in it
        _ZONE_CACHE[key] = None
        return None
    rate = None
    try:
        from .sources.nflpart import coverage_by_defence, load_participation
        # EVERY DEFENCE FROM ONE READ (2026-11-05): the file was read again
        # for each new opponent, 32 reads of ~49 MB a season per build.
        for team, c in coverage_by_defence(load_participation(int(season))).items():
            # The floor is not decoration. A defence with 40 labelled snaps
            # has played about a game and a half, and its zone rate is a
            # statement about two afternoons.
            _ZONE_CACHE[(season, team)] = c["zone_rate"] if c["n_labelled"] >= 200 else None
        _ZONE_CACHE[(season, None)] = None
        rate = _ZONE_CACHE.get(key)
    except Exception:                                         # noqa: BLE001
        rate = None
    _ZONE_CACHE[key] = rate
    return rate


#: The NFL game-market policy, and the measurement behind it. The model's
#: disagreement with the close was tested every way the database allows
#: on 2026-09-07 — a better curve, opponent adjustment, a fitted home
#: field, then EPA, the starting quarterback, wind, a bye, the division,
#: form (engine/nflinfo.py, docs/NFL_MONEYLINE_ARITHMETIC.md) — and
#: carries nothing: the shipped rating's moneyline slope against the
#: close is −0.06 ± 0.14 and every calibration shrink floors to zero. So
#: a game card priced from the model alone is market information, shown
#: and never recommended, exactly the policy baseball adopted when its
#: model-alone moneylines measured −12.4%. What IS recommendable is a
#: price disagreement — the sharp book's de-vigged number against the
#: soft book's — which involves no model opinion at all.
NFL_MODEL_GAME_RECOMMENDATIONS = False
_NFL_NO_ANCHOR = ("No sharp-anchor value at current prices, and the model's "
                  "own number has never beaten the NFL close — info only")


def _info_only(d: dict, why: str) -> dict:
    """Demote a game-bet card to market information: shown, never recommended."""
    d["recommended"] = False
    d["grade"] = "Pass"
    d["stake_units"] = 0.0
    d.setdefault("warnings", []).append(why)
    return d


def _game_bets(games, config: RuleConfig) -> list[dict]:
    """Price moneyline, total and spread for every game with team ratings.

    SHARP FIRST, MODEL SECOND, AS BASEBALL DOES. When Pinnacle quoted the
    market (`engine.sources.oddsapi` attaches its two-sided price as
    `sharp_*` on the game), the card prices the soft book's number
    against that de-vigged fair — a disagreement between books, which is
    the one NFL game-market edge with a defensible basis. When it did
    not, the model card is built as before and demoted to information;
    see `NFL_MODEL_GAME_RECOMMENDATIONS`. Team totals have no sharp
    reference and are always informational.

    Totals and spreads anchor only when the sharp book quotes the SAME
    line: fair probabilities at 44.5 say nothing about a bet at 45.
    """
    out = []
    for g in games:
        has_rating = any((g.home_rating, g.away_rating,
                          g.home_off, g.home_def, g.away_off, g.away_def))
        if g.home_ml and g.away_ml:
            _neutral = bool(getattr(g, "neutral_site", False))
            wp_home = nfl_win_prob(g.home_rating, g.away_rating, neutral=_neutral)
            ctx = [f"Power rating: {g.home} {g.home_rating:+.1f} vs {g.away} "
                   f"{g.away_rating:+.1f} net pts/game "
                   + ("(neutral site, no home field)" if _neutral else "(incl. home field)")]
            sharp_rec = None
            if g.sharp_home_ml and g.sharp_away_ml:
                sharp_rec = price_moneyline_sharp(
                    g.home, g.away, g.sharp_home_ml, g.sharp_away_ml,
                    g.home_ml, g.away_ml, win_prob_home=wp_home, context=ctx)
            if sharp_rec is not None:
                # `sharp_anchored` used to be added here. It is set by
                # `price_moneyline_sharp` itself now — the MLB pipeline
                # never grew this line and lost every sharp witness in
                # the league for it (tests/test_sharp_anchor_is_stamped).
                out.append(_finish_bet(moneyline_to_dict(sharp_rec),
                                       g, config))
            else:
                ml = _finish_bet(moneyline_to_dict(
                    price_moneyline(g.home, g.away, wp_home, g.home_ml, g.away_ml,
                                    ctx, sport="nfl",
                                    fair_home=(getattr(g, "home_ml_fair", 0.0) or None))),
                    g, config)
                if not NFL_MODEL_GAME_RECOMMENDATIONS:
                    _info_only(ml, _NFL_NO_ANCHOR)
                out.append(ml)
        # A PRICE IS REQUIRED, the way the moneyline above has always
        # required one. `g.total_over_odds` is 0 when no book posted the
        # total, and pricing it anyway meant comparing a projection to
        # `Game.total`'s fabricated 44.0 at a fabricated -110 — with
        # nothing on the row to say either number was invented.
        priced_total = bool(g.total_over_odds and g.total_under_odds)
        if has_rating and priced_total:
            pt = project_total("nfl", g.home_off, g.home_def, g.away_off, g.away_def)
            tctx = [f"Scoring form: {g.home} off {g.home_off:+.1f} / def {g.home_def:+.1f}, "
                    f"{g.away} off {g.away_off:+.1f} / def {g.away_def:+.1f} (pts/game vs avg)"]
            sharp_tot = None
            if (g.sharp_total and g.sharp_total == g.total
                    and g.sharp_total_over_odds and g.sharp_total_under_odds):
                sharp_tot = price_total_sharp(
                    g.home, g.away, g.total, g.total_over_odds, g.total_under_odds,
                    g.sharp_total_over_odds, g.sharp_total_under_odds,
                    units="points", context=tctx)
            if sharp_tot is not None:
                # Stamped by `_sharpify` — see the moneyline above.
                out.append(_finish_bet(sharp_tot, g, config))
            else:
                total = price_total("nfl", g.home, g.away, pt, g.total,
                                    g.total_over_odds, g.total_under_odds, "points", tctx)
                total = _finish_bet(total, g, config)
                if not NFL_MODEL_GAME_RECOMMENDATIONS:
                    _info_only(total, _NFL_NO_ANCHOR)
                out.append(total)
            # Team totals — each team's own points, line split from total ± spread.
            # THE SAME PRICE GATE, because the line itself is derived from
            # the total and the spread: without a posted total there is no
            # number to split.
            #
            # AND THE SPREAD HAS TO BE POSTED TOO, which this did not
            # check. The split is `(total -+ spread) / 2`, so an unposted
            # spread means `Game.spread`'s 0.0 default and both teams get
            # exactly half the total — a symmetric line on a game where
            # one side may be a touchdown favourite, published as a bet.
            # The old gate read the TOTAL's two prices only; its own
            # comment says "the total and the spread" and it tested one.
            if g.spread_is_posted:
                ph = project_team_points("nfl", g.home_off, g.away_def)
                pa = project_team_points("nfl", g.away_off, g.home_def)
                hl, al = _half((g.total - g.spread) / 2), _half((g.total + g.spread) / 2)
                for card in (price_team_total("nfl", g.home, g.home, g.away, ph, hl,
                                              units="points"),
                             price_team_total("nfl", g.away, g.home, g.away, pa, al,
                                              units="points")):
                    card = _finish_bet(card, g, config)
                    if not NFL_MODEL_GAME_RECOMMENDATIONS:
                        _info_only(card, _NFL_NO_ANCHOR)   # no sharp reference exists
                    out.append(card)
        if has_rating:
            # MEASURED, not truthy: `g.spread` of 0.0 is a pick'em, which
            # is an ordinary NFL line and was being skipped here along
            # with the games that have no spread at all.
            if g.spread_is_posted and g.spread_home_odds and g.spread_away_odds:
                margin = game_margin("nfl", g.home_rating, g.away_rating,
                                     neutral=bool(getattr(g, "neutral_site", False)))
                sctx = [f"Projected margin {margin:+.1f} pts (home)"
                        + (" (neutral site, no home field)" if getattr(g, "neutral_site", False) else "")]
                sharp_sp = None
                if (g.sharp_spread and g.sharp_spread == g.spread
                        and g.sharp_spread_home_odds and g.sharp_spread_away_odds):
                    sharp_sp = price_spread_sharp(
                        g.home, g.away, g.spread, g.spread_home_odds, g.spread_away_odds,
                        g.sharp_spread_home_odds, g.sharp_spread_away_odds, context=sctx)
                if sharp_sp is not None:
                    # Stamped by `_sharpify` — see the moneyline above.
                    out.append(_finish_bet(sharp_sp, g, config))
                else:
                    spread = price_spread("nfl", g.home, g.away, margin, g.spread,
                                          g.spread_home_odds, g.spread_away_odds, sctx)
                    spread = _finish_bet(spread, g, config)
                    if not NFL_MODEL_GAME_RECOMMENDATIONS:
                        _info_only(spread, _NFL_NO_ANCHOR)
                    out.append(spread)
    out.sort(key=order_key, reverse=True)
    # A STARTING QUARTERBACK OUT (engine/qbchange): every card of that game
    # says so. The book's price already carries it (engine/nflinfo: the
    # close prices a QB change fully); our own rating is built from games
    # the starter played, and the card must not let that pass unsaid.
    from .qbchange import game_note as _qb_note, card as _qb_card
    from . import olhealth as _olh
    by_pair = {frozenset((g.home, g.away)): g for g in games}
    for d in out:
        g = by_pair.get(frozenset((d.get("home"), d.get("away"))))
        chs = getattr(g, "qb_changes", None) or {}
        if chs:
            d["warnings"] = list(d.get("warnings") or []) + [_qb_note(ch) for ch in chs.values()]
            d["qb_cards"] = [_qb_card(ch) for ch in chs.values()]
    # A STARTING LINE SHORT TWO OR MORE OF ITS FIVE (engine/olhealth, step AJC): every card of the game says so,
    # and the Most Likely board reads it off the card; with the hold on, a game line backing the short team is
    # information, never a pick.
    _olh.mark_cards(out, games, _info_only)
    return out


def price_props(slate: Slate, config: RuleConfig | None = None,
                model=None, allow_synthetic_line: bool = False,
                nfl_usage: dict | None = None, team_context: dict | None = None,
                team_notes: dict | None = None, sport: str = "nfl",
                ripples: dict | None = None) -> list[dict]:
    """Every prop on a slate, evaluated and serialised — the shared step.

    THIS IS THE SEAM COLLEGE FOOTBALL ARRIVED THROUGH (2026-09-03). It
    was the body of `run_slate`, which is otherwise NFL furniture: it
    builds game bets, the long-shot board and a `board_guide` college
    already builds its own copies of. Lifting the prop loop out lets
    `cfb_build` price college players through the SAME evaluation
    instead of a parallel one — which is the only way the two boards can
    be prevented from disagreeing about the same arithmetic, and the
    reason `_rec_to_dict` is called here rather than in either caller.

    ``sport`` keys every self-tuning store, exactly as it does in
    `betting.evaluate_prop` — where it was once hardcoded "nfl" and was
    "a silent cross-sport leak the day either stopped being true". It
    stopped being true here.

    ``allow_synthetic_line`` is for the backtest harness, which prices
    against a naive baseline line on purpose (see engine.betting.temper_edge).
    ``nfl_usage`` carries measured red-zone/snap/volume roles
    (engine.nflusage); the volume map feeds each prop's usage bridge.
    ``team_notes`` maps team → a one-line QB-dependency warning
    (engine.sources.depthcharts.qb_dependency), stamped on that team's
    pass-catcher props — a warning the human weighs, never a gate."""
    config = config or RuleConfig()
    # Set before the prop rows are built: _log_wind needs the season, a game
    # log carries a week but not a year, and January belongs to last season.
    _SLATE_DATE["date"] = str(getattr(slate, "date", "") or "")

    from .fantasy import _short_key
    vol_map = (nfl_usage or {}).get("volume") or {}

    results = []
    for prop in slate.props:
        # Scorer props belong to the long-shot pipeline below. The yardage
        # path would run a normal distribution over touchdown counts and
        # publish the nonsense as a recommendation — Poisson-shaped
        # markets get the Poisson model (engine/touchdowns.py) or nothing.
        if prop.market == ANYTIME_TD:
            continue
        game = slate.game_for(prop)
        opponent = slate.team(prop.opponent)
        u = None
        if vol_map:
            from .nflusage import from_maps as _from_maps, usage_keys as _keys
            role = _from_maps(vol_map, _keys(prop.player, prop.team,
                                             (nfl_usage or {}).get("team_of")))
            u = (role or {}).get(prop.market)
        proj = build_projection(prop, game, opponent, model=model,
                                context=team_context, usage=u, sport=sport)
        rec = evaluate_prop(prop, proj, allow_synthetic_line=allow_synthetic_line,
                            game=game, sport=sport)
        decision = apply_rules(rec, prop, game, config)
        d = _rec_to_dict(rec, prop, decision, proj, sport)
        # HOW OLD THE PRICE ON THIS ROW IS. The book line a prop was
        # evaluated against came off the same event payload as its game's
        # markets, so the game's stamp dates it (engine.models.Game
        # .price_age_s). A proxy-priced row carries None: there is no
        # book price on it to date.
        _pg = slate.game_for(prop)
        d["price_age_s"] = (getattr(_pg, "price_age_s", None)
                            if rec.has_market else None)
        d["priced_from"] = (getattr(_pg, "priced_from", "") or "") if rec.has_market else ""
        if team_notes and prop.market in (PASS_YDS, REC_YDS, RECEPTIONS):
            note = team_notes.get(prop.team)
            if note:
                d["warnings"] = list(d["warnings"] or []) + [note]
        # A TEAMMATE AT HIS POSITION RULED OUT, and what the stats
        # measured about him when that teammate sat (engine.redistribute
        # .ripples_for_props). Display only: the projection above has not
        # moved for it, and the card says the number or says it could
        # not be measured. Attached here, on the row every board copies
        # from, so the Most Likely card carries it too.
        d["ripples"] = list((ripples or {}).get((prop.player, prop.market)) or [])
        d["live"] = bool(game.live and game.live.state == "live")
        # …AND THE WIDER FACT, as `_finish_bet` writes on a game card:
        # live OR final, by the overlay or by the game's own clock.
        # `likely.from_prop` refuses on it and the journal refuses on
        # it; a prop that carried only `live` was admitted to the Most
        # Likely board after the whistle.
        d["started"] = game_has_started(game)
        d["game_date"] = game.date
        d["game_kickoff"] = game.kickoff
        # THE GAME SCRIPT, said the way every other page says it (Ethan,
        # 2026-09-02: the Fantasy page called Lions–Saints a favourite-runs
        # game while the prop board recommended Goff's passing over, and
        # nothing on the card said the projection had already taken the
        # script out). One description, from engine/gamescript, with what
        # the projection actually did about it for THIS market.
        from .gamescript import for_prop as _script_for_prop
        d["game_script"] = _script_for_prop(game, prop.team, prop.market,
                                            prop.position, sport)
        # The environment dimension, football flavor: wind is MAGNITUDE
        # here (no center field to blow out of — speed is what leans on
        # the passing and kicking game) plus the dome flag. Journaled so
        # the miner can slice "howling wind" pass-yards overs the same
        # way it slices baseball's wind-out homers; the sport key keeps
        # the two vocabularies from ever pooling.
        w = game.weather
        d["roofed"] = bool(w.dome)
        # UNMEASURED IS NULL, not a number. A prop journaled with
        # wind_out=6.0 on a board where nobody pulled a forecast puts
        # every outdoor game in the "calm (<8mph)" band, so the miner
        # would convict or exonerate a slice on a constant.
        d["wind_out"] = (None if w.dome or not getattr(w, "measured", False)
                         else round(float(w.wind_mph or 0), 1))
        # The schedule-fatigue dimension: days of rest, and how far the
        # visitor's body clock is from kickoff.
        #
        # THESE WERE COMPUTED AND THROWN AWAY. `betting.py` already derives
        # both to feed the loss-pattern veto (it has done since the fatigue
        # work shipped) but never put them on the record, so
        # `ledger.log_recommendations`' `r.get("rest_days")` wrote NULL on
        # every pick ever journaled. The doctor reports it plainly —
        # "always-NULL: rest_days, body_clock" — which is two of nine
        # mineable dimensions permanently empty.
        #
        # That made the fatigue rung a closed loop with no input: the miner
        # could REFUSE a pick on a short-week pattern, but could never
        # CONVICT one, because no settled bet carried the dimension to
        # learn from. It was applying rules it had no way to discover.
        #
        # Derived here rather than passed down from `betting.py` so the
        # value lands on the record whatever the veto does with it — a
        # dimension that only gets journaled when a gate happens to fire is
        # a biased sample of exactly the thing being measured.
        try:
            from .fatigue import state_for as _fatigue_state
            _st = _fatigue_state(game, prop.team) or {}
            d["rest_days"] = _st.get("rest_days")
            d["body_clock"] = _st.get("body_clock")
        except Exception:                                     # noqa: BLE001
            # A fatigue hiccup must never cost the pick itself; the
            # dimension going missing is recoverable, a lost board is not.
            d["rest_days"] = d["body_clock"] = None
        results.append(d)

    # Rank: recommended bets first, then by confidence, then by edge.
    results.sort(key=order_key, reverse=True)
    return results


def run_slate(slate: Slate | str | Path, config: RuleConfig | None = None,
              model=None, allow_synthetic_line: bool = False,
              nfl_usage: dict | None = None, team_context: dict | None = None,
              team_notes: dict | None = None,
              ripples: dict | None = None,
              likely_previous: list | None = None,
              before_likely=None) -> dict:
    """The NFL board: `price_props` plus the furniture around it — game
    bets, the long-shot board, the likelihood board and the shelves they
    sit on. Sports that build their own furniture (college football)
    call `price_props` directly and keep theirs.

    `likely_previous` is the Most Likely board this build replaces
    (`likely.previous_board`), so a pick holds its number and its seat
    between refreshes (`likely.HOLD_MARGIN`).

    `before_likely(partial)` runs after the props, game cards and long
    shots are priced and BEFORE the Most Likely board is built — the
    matchup scan (nfl_build), so a player it says could shine gets his
    over on the board (`likely.READ_SEATS`). It is handed the board so
    far ({"games", "recommendations", "long_shots", "longshot_watch"}),
    may hang keys on it (they are published), and returns the leans."""
    # ITS PARTS ON THE STAGE CLOCK (engine/stageclock.lap): the NFL build's
    # pricing stage ran 37 seconds at 07:57 on 8 November and 112 at 08:09,
    # and one number could not say which of the jobs below took it. Silent
    # outside a build (the backtest and the Lab price thousands of slates
    # here); nothing below changes order or result for it.
    import time as _time
    from . import stageclock as _clock
    _t = _time.monotonic()
    if not isinstance(slate, Slate):
        slate = load_slate(slate)
    config = config or RuleConfig()
    from . import playoffbacks as _pbacks
    _second = _pbacks.stamp(slate)                  # the playoffs' second backs, before they are priced
    results = price_props(slate, config, model=model,
                          allow_synthetic_line=allow_synthetic_line,
                          nfl_usage=nfl_usage, team_context=team_context,
                          team_notes=team_notes, sport="nfl",
                          ripples=ripples)
    # THE PLAYOFF PICTURE BEFORE ANYTHING IS CHOSEN (28 December 2026; it was read once the boards were built): in the
    # last week the first men of a club already in the playoffs take no over (engine/stakes).
    from . import stakes as _stakes
    pic = _playoff_picture(slate)
    _final = pic.get("final_week") or {}
    _stakes.hold(results, _final)
    _t = _clock.lap("run_slate", "price props", _t)

    game_bets = _game_bets(slate.games, config)
    _t = _clock.lap("run_slate", "game bets", _t)

    # §9/§10 — correlation flags, incoherent-pair rejection, exposure caps.
    # Runs AFTER ranking and BEFORE counts, so a rejected pick never counts
    # as recommended and capped stakes are what the page (and journal) see.
    from .census import census as _census, bar_notes as _bar_notes
    from .correlation import flag_correlations, apply_exposure_caps
    corr = flag_correlations(results)
    corr["cap_notes"] = apply_exposure_caps(results, game_bets)
    _t = _clock.lap("run_slate", "correlations + exposure caps", _t)

    recommended = [r for r in results if r["recommended"]]
    td_census: dict = {}
    from .touchdowns import TD_WATCH_LIMIT as _TD_WATCH_LIMIT
    ls, ls_watch = _long_shots(slate, nfl_usage, td_census)
    ls, ls_watch = _stakes.clear(ls, _final), _stakes.clear(ls_watch, _final)
    _t = _clock.lap("run_slate", "long shots + touchdown menu", _t)
    # Built once and read twice — the board itself and the shelves it is
    # laid out on. Calling the builder again for the shelves would let
    # the two disagree about the same slate, which is the failure
    # `_likely_board`'s own header warns about one level up.
    _likely_census: dict = {}
    _likely_kinds: dict = {}
    # The rows the display caps drop. They travel on the board under
    # `potd.POOL_KEY` for `potd.attach` to select over, and that call
    # pops the key, so they never reach the published payload.
    from . import potd as _potd
    _likely_cut: list = []
    _likely_turnover: dict = {}
    # THE MATCHUP SCAN FIRST, when the caller has one (see the docstring).
    _games = [_game_to_dict(g, results) for g in slate.games]
    _partial = {"date": slate.date, "games": _games, "recommendations": results,
                "long_shots": ls, "longshot_watch": ls_watch}
    _leans: dict = {}
    if before_likely is not None:
        try:
            _leans = before_likely(_partial) or {}
        except Exception as _exc:                             # noqa: BLE001
            print(f"  ⚠️  before the Most Likely board: {_exc}")
    _t = _clock.lap("run_slate", "matchup scan", _t)
    _lean_report: dict = {}
    _past_cap: list = []
    _likely = _likely_board(results, ls, ls_watch, census=_likely_census,
                            game_bets=game_bets, census_by_kind=_likely_kinds,
                            cut=_likely_cut, previous=likely_previous,
                            turnover=_likely_turnover, leans=_leans,
                            lean_report=_lean_report, past_cap=_past_cap)
    if _partial.get("scan_reads"):
        from .gamescan import stamp_picks
        stamp_picks(_partial["scan_reads"], _lean_report, board=_likely)
    _t = _clock.lap("run_slate", "most likely board", _t)
    # TOUCHDOWN SCENARIOS (engine/tdscenarios): a scorer built from the
    # matchup, the usage and the red zone, ranked by our chance — the
    # shelf under the touchdown shelf, journaled on paper by nfl_build.
    from .tdscenarios import build as _td_scenarios
    try:
        _scenarios = _td_scenarios({"games": _games, "scan_reads": _partial.get("scan_reads") or {},
                                    "most_likely": _likely})
    except Exception as _exc:                                 # noqa: BLE001
        print(f"  ⚠️  touchdown scenarios skipped: {_exc}")
        _scenarios = []
    _scenarios = _stakes.clear(_scenarios, _final)
    _t = _clock.lap("run_slate", "touchdown scenarios", _t)
    # MATCHUP PICKS (engine/matchpicks): every game broken down offence
    # against defence into its touchdowns and its yards-and-catches bets —
    # quarterbacks included, no edge bar, no slate cap — journaled on paper
    # by nfl_build. Ethan, 2026-09-26.
    try:
        from .matchpicks import build as _match_picks
        _matchups = _match_picks(_games, _partial.get("scan_reads") or {}, ls_watch, results)
        for _m in _matchups if _final else ():                # (the last week's rule, on this shelf too)
            _m["td"], _m["props"] = _stakes.clear(_m.get("td"), _final), _stakes.clear(_m.get("props"), _final)
        _stakes.reads(_partial.get("scan_reads"), _final)     # (…and the same pick on the read's own card)
    except Exception as _exc:                                 # noqa: BLE001
        print(f"  ⚠️  matchup picks skipped: {_exc}")
        _matchups = []
    _t = _clock.lap("run_slate", "matchup picks", _t)
    out = {
        "date": slate.date,
        "generated_from": "sample-slate",
        "model": "learned" if model is not None else "rules",
        "counts": {
            "props_analyzed": len(results),
            "recommended": len(recommended),
        },
        # The funnel under the count (engine/census). Scorer props belong
        # to the Long Shots board and never reach this loop, so nothing
        # is excluded here — every row counted is a row this board tried
        # to recommend.
        "gate_census": _census(results, sport="nfl"),
        # …AND WHETHER THE BAR THE FUNNEL BLAMES CAN BE CLEARED AT ALL.
        # "edge under the minimum" reads as "the model looked and liked
        # nothing", which is one of two very different facts: the
        # selection haircut is applied to `edge` before the tier bar, so
        # a large enough haircut makes the bar unreachable and a shut
        # market renders exactly like a quiet night. Empty on every
        # normal board; see engine/census.bar_notes.
        "bar_status": _bar_notes("nfl", results),
        "config": {
            "min_confidence": config.min_confidence,
            "min_edge": config.min_edge,
        },
        "games": _games,
        "recommendations": results,
        # Every ingested market for tonight's players, not just the one
        # each prop priced — the Players page's market chips
        # (engine/statlogs.py; empty on machines without the history DB).
        "player_stats": statlogs.for_board(results, "nfl"),
        "game_bets": game_bets,
        "long_shots": ls,
        # The page's five most-likely scorers, off the top of the ranked
        # menu `_long_shots` returns whole. The likelihood board above
        # was handed the whole menu; this key is the Long Shots page's
        # shelf and keeps its size (touchdowns.TD_WATCH_LIMIT).
        "longshot_watch": ls_watch[:_TD_WATCH_LIMIT],
        # EVERY QUOTED SCORER, SLIM (engine/gameplan's "Who scores"): the
        # other model's six-candidate table per game needs the whole field,
        # not the page's five. Paid (gate.PAID_KEYS "td_field").
        "td_field": td_field_rows(ls_watch),
        # THE OTHER BOARD, and the one the measurements actually support.
        # `long_shots` ranks by edge, which the model is demonstrably bad
        # at (claimed-edge AUC 0.468 on the site's own settle pass);
        # `most_likely` ranks by probability, which it is demonstrably
        # good at (0.721 for scorers, 0.69-0.77 for clearing a line).
        # Built from the SAME evaluated rows, so the two pages can never
        # disagree about the same player.
        "most_likely": _likely,
        # PAST THE CAP (engine/likely.PAST_CAP_HEAVIEST, Ethan's choice
        # 2026-10-22): the likely legs the -250 cap keeps off, shown and
        # labelled, never picks. Its own key, so nothing that journals,
        # stakes or ranks `most_likely` ever reads one.
        "likely_past_cap": _past_cap,
        # The rows the display caps dropped, for `potd.attach` to select
        # over. It POPS this key, so it never reaches the published
        # payload — see `potd.POOL_KEY`.
        _potd.POOL_KEY: _likely_cut,
        # WHAT EACH BOARD IS, travelling with the boards themselves.
        # Ethan, 2026-08-30: "we need to be more clear on what bets are
        # what and what bets to use and trust and whats being recorded
        # and not." The page used to carry those claims as typed prose,
        # including two AUC figures that are really `likely.RANK_AUC` and
        # would have rotted at the next refit. See engine/boards.
        "board_guide": _boards.guide(),
        # HOW THE LIKELIHOOD BOARD IS LAID OUT — shelves by the kind of
        # bet someone came to place, not one flat list of every market
        # mixed together. See engine/boards.shelves for why they are NOT
        # ordered by measured AUC.
        # "nfl", matching `gate_census` above: this pipeline is the
        # football one (nfl_build, the backtest, generate.py). Baseball
        # assembles its payload in engine/mlb.
        "board_shelves": _boards.shelves("nfl", _likely),
        # WHY THE BOARD IS THE SIZE IT IS. Same reason `td_census` below
        # exists: a board that comes up short has several causes and a
        # count that only reaches stdout is one nobody has.
        "likely_census": _likely_census,
        "td_scenarios": _scenarios,
        "matchup_picks": _matchups,
        # …AND WHERE EACH KIND OF ROW DIED. The flat census above is one
        # line per reason across the scorer, prop and game makers; this
        # is the same refusals per kind with what was offered, kept and
        # shown, so "barely any moneylines" reads as an empty feed, the
        # floor, or the cap rather than a guess (likely.build).
        "likely_census_by_kind": _likely_kinds,
        # What changed against last build's board, and why (likely._turnover).
        "likely_turnover": _likely_turnover,
        # WHY THE BOARD IS THE SIZE IT IS, published rather than printed.
        # The first live run showed 11 touchdown rows with none measured,
        # and nothing in the artefact said whether that was thin menus,
        # missing game lines, or a wiring fault. cfb_build already
        # publishes its equivalent; engine/devigcheck reads both.
        "td_census": td_census,
        "market_scan": _market_scan(results, ls, extra=td_scan_rows(slate)),
        "correlation": corr,
    }
    # The payload's own reads (the census, the player stats, the shelves and
    # the market scan run inside it, as they always have).
    _t = _clock.lap("run_slate", "census + player stats + shelves + market scan", _t)
    # End-of-year incentive money: a hand-curated table of contract
    # thresholds, measured against our own ingested season logs. It ships
    # the tracker to the board and appends the angle to matching prop
    # cards — a reason the human weighs, never a probability. Its own
    # guard: a missing history DB (CI, fresh clone) costs the section,
    # never the slate.
    try:
        from . import incentives
        from .db import connect as _hist_connect
        _hc = _hist_connect()
        try:
            inc = incentives.report(_hc)
            # …and the automatic half: every player chasing a round number
            # down the stretch (engine/spots' milestones), from our own logs.
            inc["milestones"] = incentives.milestones(_hc)
        finally:
            _hc.close()
        incentives.decorate(results, inc.get("entries") or [])
        out["incentives"] = inc
    except Exception:                              # noqa: BLE001
        out["incentives"] = {"entries": [], "milestones": [], "note": ""}
    _t = _clock.lap("run_slate", "incentives + milestones", _t)
    # The playoff picture — the incentive tracker's mirror. Clinched
    # teams may rest in their last game, and an ANNOUNCED rest flips
    # matching props to Pass before the journal or the parlay screen can
    # touch them. Computed statuses only ever warn; the certainty rules
    # are tiebreaker-free by construction (engine/restwatch.py).
    from . import restwatch
    restwatch.decorate(results, pic)
    if _second:
        pic = {**(pic or {}), "second_backs": _second}
    out["playoff_picture"] = pic
    _t = _clock.lap("run_slate", "playoff picture", _t)
    # Schedule fatigue: short weeks, byes and the body clock. §7's open
    # item — the data was always in the schedule feed and nothing read
    # it. Evidence and a journaled dimension, never a price (see
    # engine/fatigue.py for why that order is deliberate).
    from . import fatigue as _fatigue
    out["fatigue"] = _fatigue.decorate(results, slate.games)
    _t = _clock.lap("run_slate", "fatigue", _t)
    # The outside view: what similar past spots actually did, counted off
    # the ingested logs with no distribution assumed. Evidence and a
    # divergence warning only — never a price input (see engine/comps.py).
    out["comps"] = _attach_comps(results, "nfl")
    _t = _clock.lap("run_slate", "comps", _t)
    # §14: the parlay screen runs last, over the board that just cleared the
    # singles gates — never over candidates it invented for itself.
    from .parlays import attach
    # WHAT THE HOOK HUNG ON THE BOARD (the matchup scan's reads), published
    # with it — the scan used to be attached after this function returned.
    for _k, _v in _partial.items():
        if _k not in ("date", "games", "recommendations", "long_shots", "longshot_watch"):
            out.setdefault(_k, _v)
    out = attach(out, "nfl")
    _clock.lap("run_slate", "parlay screen", _t)
    return out


def _attach_comps(results: list[dict], sport: str) -> dict:
    """Decorate a board with historical comps. Own connection, own guard:
    a missing history DB (CI, a fresh clone) costs the section, never the
    slate — the same contract the incentive and rest blocks keep."""
    try:
        from . import comps
        from .db import connect as _hist_connect
        conn = _hist_connect()
        try:
            return comps.decorate(results, conn, sport)
        finally:
            conn.close()
    except Exception:                              # noqa: BLE001
        return {"matched": 0, "diverged": 0, "markets": []}


def td_scan_rows(slate) -> list[dict]:
    """The slate's touchdown quotes in the shape `marketscan.stale_quotes`
    reads — one row per player with every book's Yes/No pair as a line
    at 0.5.

    THE ONE PROP MARKET THE FOOTBALL EDGE BOARDS STAKE WAS THE ONE THE
    STALE SCAN NEVER SAW. `price_props` skips anytime_td (the long-shot
    board prices it), so no touchdown row ever reached `stale_quotes`,
    and the long-shot rows carry only the shopped best price — one book,
    which is nothing to compare. The per-book quotes were on
    `prop.lines` the whole time, exactly where `apply_odds_to_slate`
    put them. A flag journals as OVER 0.5, category 'stale', and settles
    from the `anytime_td` game-log rows.
    """
    from .models import ANYTIME_TD
    out = []
    for prop in getattr(slate, "props", []) or []:
        if getattr(prop, "market", "") != ANYTIME_TD or not getattr(prop, "lines", None):
            continue
        lines = [{"book": ln.book, "line": 0.5, "over_odds": ln.over_odds,
                  "under_odds": (ln.under_odds or 0)}
                 for ln in prop.lines if ln.over_odds and (ln.book or "").lower() != "proxy"]
        if not lines:
            continue
        game = None
        try:
            game = slate.game_for(prop)
        except Exception:                                    # noqa: BLE001
            pass
        live = getattr(getattr(game, "live", None), "state", "") == "live"
        out.append({
            "player": prop.player, "team": prop.team, "market": ANYTIME_TD,
            "market_label": MARKET_LABELS.get(ANYTIME_TD, "Anytime TD"),
            "has_market": True, "live": live,
            "warnings": (["Game already started"] if live else []),
            "game_date": getattr(game, "date", "") or "",
            "all_lines": lines,
        })
    return out


def _market_scan(results: list[dict], long_shots: list[dict] | None = None,
                 extra: list[dict] | None = None) -> dict:
    """Cross-book arbitrage / middle / low-hold / stale-line scan.

    THE SAME SCAN FOR EVERY FOOTBALL BOARD. `run_slate` calls this for
    the NFL; `cfb_build` calls the public name below for college, whose
    prop rows come through `price_props` and so carry the same
    `all_lines` — the college build had shipped an empty `market_scan`
    literal since the day it was written, which is why the stale-line
    shadow book had no college rows and the per-sport verdict on it
    could never say anything about college.
    """
    from .marketscan import scan_recommendations, stale_quotes, longshot_warnings
    out = scan_recommendations(results)
    # `extra` — the touchdown quotes (`td_scan_rows`), which are not in
    # `results` — joins the STALE scan only, after the arb scan above
    # has run on the field alone: an arb or a middle needs an over AND
    # an under, and a Yes/No market has one price.
    results = list(results) + list(extra or [])
    out["stale"] = stale_quotes(results)
    # Avoidance rule, measured not assumed — see longshot_warnings. The
    # anytime-TD board feeds in alongside the main props: it is exactly
    # the plus-money population the rule was measured on.
    quotes = list(results)
    seen = set()          # a pick can also sit on the watchlist — one row each
    for r in long_shots or []:
        key = (r.get("player"), r.get("odds"))
        if key in seen:
            continue
        seen.add(key)
        quotes.append({**r, "market_label": r.get("market_label", "Anytime TD"),
                       "line": r.get("line", 0.5)})
    out["longshots"] = longshot_warnings(quotes)
    return out


#: The scan under its public name — see `_market_scan`.
market_scan = _market_scan


#: The weather mark lights when a priced market moves at least this much.
MATERIAL_WEATHER = 0.03


def _conditions(g, results: list[dict] | None) -> dict:
    """Did this venue's conditions actually MOVE a number tonight?

    The redesign spec (§5.1) makes this the rule that separates a venue mark
    from clip-art: *"A venue mark never renders without encoding something.
    Amber stroke = that condition is material to tonight's plays. Never
    applied decoratively."* §5.3 says the flag is "computed upstream by the
    model — true when the condition actually moved the number for at least
    one play at that venue."

    So it is computed here, from the model, rather than guessed from a
    threshold. The prototype used `wind >= 8mph or altitude >= 3000ft or any
    roof`, which is a different claim: it says the condition is BIG, not that
    it did anything. A 10mph wind at a venue whose only priced market is
    rushing yards moves nothing, and the mark should be dim.

    The test is: some market with a priced prop at this game has a weather
    multiplier that is not 1.0. `evaluate_weather` already returns exactly
    those multipliers, so this reads the model's own answer instead of
    re-deriving one that could drift from it.
    """
    from .weather import evaluate_weather

    eff = evaluate_weather(g.weather)
    # A cut under 3% is the ordinary outdoor day since a forecast takes its
    # range's measured cut (a 0-7 mph forecast is worth −0.4% to −2.2% —
    # engine/weather.WIND_FORECAST); lit for it, the mark would light on
    # every open-air game and say nothing.
    moved = {m for m, mult in eff.multipliers.items() if abs(mult - 1.0) >= MATERIAL_WEATHER}
    # Markets actually on the board for this game. A condition that only
    # touches markets nobody priced tonight did not move a number tonight.
    priced = {r.get("market") for r in (results or [])
              if r.get("team") in (g.home, g.away)
              or r.get("opponent") in (g.home, g.away)}
    hit = sorted(moved & priced) if priced else sorted(moved)
    # A roof is material on its own terms: the ABSENCE of weather is
    # information, and evaluate_weather returns early with flat multipliers
    # for a dome precisely because nothing else applies.
    roofed = bool(g.weather.dome) or (g.roof or "").lower() in ("dome", "closed")
    return {
        "material": bool(hit) or roofed,
        "markets_moved": hit,
        "roofed": roofed,
        # The model's own sentences, so the mark and the card cannot disagree.
        "why": list(eff.reasons),
    }


def venue_to_dict(g) -> dict:
    """The building the game is played in: the home team's, or — at a
    neutral site abroad (engine/nflwx.venue_coords knows the international
    venues) — the real one, named from the schedule, with what the trip
    means. Mexico City's altitude is a fact about the ball, so it is said."""
    from .nflwx import abroad, host_of, venue_coords
    venue = str(getattr(g, "venue", "") or "")
    if getattr(g, "neutral_site", False) and venue and not abroad(getattr(g, "date", "")):
        # THE SUPER BOWL'S OWN STADIUM, not the listed home team's: a San Francisco "home" game at SoFi read
        # "Levi's Stadium, outdoors" with Levi's seats and year.
        host = host_of(venue)
        if host:
            return dict(stadium_to_dict(host), name=venue)
        return {"team": g.home, "name": venue, "roof": str(getattr(g, "roof", "") or ""),
                "surface": str(getattr(g, "surface", "") or ""), "altitude_ft": 0, "capacity": None, "opened": None,
                "plays": "A neutral site: neither team is at home."}
    if not (getattr(g, "neutral_site", False) and venue and venue_coords(venue)):
        return stadium_to_dict(g.home)
    high = any(w in venue.lower() for w in ("azteca", "banorte"))
    return {"team": g.home, "name": venue, "roof": str(getattr(g, "roof", "") or "outdoors"),
            "surface": str(getattr(g, "surface", "") or "grass"),
            "altitude_ft": 7349 if high else 0, "capacity": None, "opened": None,
            "abroad": True,
            "plays": ("Played abroad: a neutral site neither team calls home, after an overseas "
                      "flight and a time change — the weather here is this city's, not the home team's.")}


def _game_to_dict(g, results: list[dict] | None = None) -> dict:
    """Per-game context for the dashboard's stadium + weather visuals."""
    w = g.weather
    fav = g.home if g.spread < 0 else g.away
    return {
        "home": g.home,
        "away": g.away,
        "date": g.date,
        "kickoff": g.kickoff,
        "spread": g.spread,
        "favorite": fav,
        "total": g.total,
        "roof": g.roof,
        "surface": g.surface,
        # Real book moneylines when an odds pull attached them (0 = not
        # offered) — the MLB payload has always shipped these, and the
        # Kalshi divergence read joins on them venue-vs-venue.
        "home_ml": g.home_ml, "away_ml": g.away_ml,
        # Past the freshness bar (oddsapi.MAX_GAME_PRICE_AGE) the prices are
        # shown but dated; engine/lineopen keeps a dated price out of the
        # game's last pregame line, which the ledger banks as its close.
        "price_stale": bool(getattr(g, "price_stale", False)),
        # Venue reference for the game page. Unlike MLB parks this is
        # context, not an input — see engine/stadiums.py for why. A game
        # ABROAD is not at the home team's building (Ethan, 2026-10-10:
        # "for like the stadium ... we need to be making sure ... whatever
        # location they're playing is that is out of the country"): the
        # card names the real venue, and the flag rides for the scout.
        "stadium": venue_to_dict(g),
        "neutral_site": bool(getattr(g, "neutral_site", False)),
        "venue": str(getattr(g, "venue", "") or ""),
        "live": live_to_dict(g.live),
        "weather": {
            "dome": w.dome,
            "temp_f": w.temp_f,
            "wind_mph": w.wind_mph,
            "wind_dir": w.wind_dir,
            "rain": w.rain,
            "snow": w.snow,
            # Whether anyone actually measured this, or it is the mild-day
            # prior the model needs a number for. The card and the journal
            # both read it; see engine/models.Weather.
            "measured": bool(getattr(w, "measured", False)),
            "precip_chance": float(getattr(w, "precip_chance", 0.0) or 0.0),
            # A forecast takes its range's measured cut, not the band's
            # (engine/weather.WIND_FORECAST); the checks read this.
            "forecast": bool(getattr(w, "forecast", False)),
            # A retractable roof read as closed (engine/nflwx.retractable_unset).
            "retractable": bool(getattr(w, "retractable", False)),
            # MET Norway's forecast for a game abroad, credited on the page
            # (engine/sources/metno); absent for every other reading.
            **({"source": w.source} if getattr(w, "source", "") else {}),
            # How hard (15 December 2026): the game's hardest hour of rain and strongest gust, where read.
            **({"precip_in": w.precip_in} if getattr(w, "precip_in", None) is not None else {}),
            **({"gust_mph": w.gust_mph} if getattr(w, "gust_mph", None) is not None else {}),
        },
        # §5.1's encoding contract, computed rather than assumed.
        "conditions": _conditions(g, results),
    }
