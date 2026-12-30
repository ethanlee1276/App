#!/usr/bin/env python3
"""Build the college football slate: ratings → prices → the attention dial.

    python3 cfb_build.py 2026-09-05 --cached-odds --out web/data/cfb.json

Schedule, conferences, rankings and results come from ESPN's keyless
college-football feed; prices from The Odds API in ONE bulk request for the
whole board (a 60-game Saturday priced event-by-event would cost sixty
credits and the pacer would never authorise it).

The projection layer is deliberately the shared one — ``engine.teamrates``
for opponent-adjusted strength, ``engine.gamebets`` for turning a rating
gap into a price. What is college-specific is everything downstream:
``engine.cfb`` decides how much of the resulting edge to believe based on
how hard the market was looking at that game, and refuses to grade a play
whose quarterback nobody has confirmed.

Two honesty rails run through this file. The variance constants are FITTED
from ingested results when there are enough of them and flagged as priors
when there aren't — an unfitted board is journaled and graded, never
staked. And a game with no quarterback confirmation publishes as a
conditional, with its number and its edge, rather than as a bet.
"""

from __future__ import annotations

import argparse
import datetime
import json
import sqlite3
from pathlib import Path

from engine import gamebets, teamrates
from engine.staking import to_units
from engine.cfb import context as cfbcontext
from engine.cfb import ratings as cfbratings
from engine.cfb import status as cfbstatus
from engine.cfb.model import LOW, MARQUEE, STANDARD, attention_tier
from engine.cfb.pipeline import run_cfb_slate, store_key as _store_key
from engine.db import connect, upsert_games
from engine.odds import expected_value
from engine.sources import cfbdata
from engine.sources.fetch import DataUnavailable
from engine import gate

# How far back each build re-reads results. A season fills the table one
# rolling window at a time; --backfill does a whole span in one go.
RESULT_WINDOW_DAYS = 14
#: How far past an empty date the build hunts for the next slate. Six
#: covers the longest quiet stretch a football season has (Sunday to
#: Friday); seven would start answering "what is on NEXT Saturday" on a
#: Saturday morning before the feed fills, which is a different question.
LOOKAHEAD_DAYS = 6
# Either side of the slate, for the letdown / lookahead / short-week reads.
NEIGHBOUR_DAYS = 8


def _iso(d: datetime.date) -> str:
    return d.isoformat()


def _cfb_allowed_now(conn, season: int, date) -> dict:
    """What each college defence gives up to each position before ``date`` (engine/cfb/defense.ratings, kept until
    its rows change): {} when it cannot be read — a report and a read stand without it (step AHO)."""
    try:
        from engine.cfb.defense import ratings as _defense_ratings
        return _defense_ratings(conn, int(season), before=str(date)[:10]) or {}
    except Exception:                                         # noqa: BLE001
        return {}


def ingest_results(conn, games: list[dict]) -> int:
    rows = cfbdata.game_rows(games)
    return upsert_games(conn, rows) if rows else 0


def _under_way(ev: dict, game: dict, now: float | None = None) -> bool:
    """Has this game started? Its own state first, then the event's start."""
    import datetime as _dtm
    import time as _time
    if str(game.get("state") or "").lower() in ("live", "final", "in", "post"):
        return True
    t = str(ev.get("commence_time") or game.get("kickoff") or "")
    try:
        start = _dtm.datetime.fromisoformat(t.replace("Z", "+00:00"))
    except ValueError:
        return False
    if start.tzinfo is None:
        return False
    return start.timestamp() <= (_time.time() if now is None else now)


def lines_at_kickoff(gds: list, now: float | None = None, conn=None) -> int:
    """Each started game's last spread and total before kickoff, off the
    line tape every build writes (engine/lineledger), onto the board's game.
    `attach_odds` leaves a started game unpriced; this gives it back the
    pregame line it had, or nothing when the board never priced it before
    kickoff. Returns games restored. Never raises."""
    import datetime as _dtm
    try:
        from engine import lineledger as _ll
        todo = {}
        for gd in gds or []:
            if not isinstance(gd, dict) or not gd.get("home") or not gd.get("away"):
                continue
            if not _under_way({}, gd, now):
                continue
            try:
                kick = _dtm.datetime.fromisoformat(str(gd.get("kickoff") or "").replace("Z", "+00:00"))
            except ValueError:
                continue
            if kick.tzinfo is None:
                continue
            cut = kick.astimezone(_dtm.timezone.utc).strftime("%Y-%m-%dT%H:%M:00Z")
            todo[f"{str(gd.get('date') or '')[:10]}-{gd['away']}@{gd['home']}"] = (gd, cut)
        if not todo:
            return 0
        own = conn is None
        if own:
            from engine import db as _db
            conn = _db.connect()
        try:
            tape = _ll.pregame_tape(conn, "cfb", set(todo), max(c for _g, c in todo.values()))
        finally:
            if own:
                conn.close()
        n = 0
        for eid, (gd, cut) in todo.items():
            sp = tot = None
            for taken, market, player, line, _over in tape.get(eid, ()):
                if taken >= cut or line is None:
                    continue
                if market == "spread" and player == gd["home"]:
                    sp = float(line)
                elif market == "total" and player == _ll.TOTAL_KEY:
                    tot = float(line)
            gd["spread"], gd["total"] = sp, tot
            n += int(sp is not None or tot is not None)
        return n
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  pregame lines for started games not read ({exc})")
        return 0


def attach_odds(games: list[dict], lookup: dict, cache_only: bool,
                api_key: str | None = None,
                now: float | None = None) -> tuple[dict, str]:
    """``{game_id: {...market prices...}}`` plus a human note.

    One request covers the entire board. Events whose team names can't be
    resolved are counted rather than silently dropped — an unmatched school
    is a bug in the name map, and a board that quietly prices 40 of 60
    games looks exactly like a light Saturday.

    ``now`` (epoch seconds, default the clock) is when a game counts as
    started (`_under_way`); a test dates its fixture by it.
    """
    from engine.sources import oddsapi
    from engine import bookvig

    margins = bookvig.Census()
    by_pair = {frozenset((g["home"], g["away"])): g for g in games}
    # WHICH DAYS THIS SLATE COVERS. One request returns the WHOLE SEASON,
    # so without this a Saturday board can be priced off a fixture months
    # away — see `oddsapi.slate_days` and the note on the two refusals in
    # the loop below.
    days = oddsapi.slate_days(games)
    other_day = reversed_events = under_way = 0
    try:
        events, _quota = oddsapi.fetch_sport_odds(
            "cfb", api_key=api_key, cache_only=cache_only)
    except oddsapi.OddsAPIError as exc:
        return {}, f"odds unavailable: {exc}"

    # THE SAME AGE CEILING THE NFL PATH ANSWERS TO. `fetch_sport_odds`
    # with cache_only serves the last payload at ANY age, so on a cycle
    # the budget declines this loop would price a Saturday board off a
    # pull from Tuesday and nothing would say so. See
    # oddsapi.MAX_GAME_PRICE_AGE for what that costs, measured.
    board_age = oddsapi.sport_cache_age("cfb")
    # TWO CEILINGS, NOT ONE. This returned {} — a blank college board —
    # for any pull older than six hours, which on a box whose budget
    # declined a cycle is every Saturday morning. Past the SHOW ceiling
    # the refusal stands; between the two the board is priced and every
    # entry carries `price_stale`, so the cards say the number is dated
    # rather than the page saying nothing at all. See
    # oddsapi.MAX_GAME_PRICE_SHOW_AGE.
    if not oddsapi.price_is_showable(board_age):
        hrs = (board_age or 0.0) / 3600.0
        return {}, (f"odds refused as stale: the last pull is {hrs:.1f}h old, "
                    f"past the {oddsapi._max_game_price_show_age() / 3600:.0f}h "
                    f"ceiling — no price beats a wrong price")
    board_stale = not oddsapi.price_is_current(board_age)

    priced: dict[str, dict] = {}
    unmatched: list[str] = []
    # Every name this board resolves is written down (engine/cfbteams):
    # the harvest needs the book's spelling → our abbreviation, and this
    # loop is the only place in the system where both halves exist.
    learned: dict[str, str] = {}
    for ev in events:
        home_raw = ev.get("home_team", "")
        away_raw = ev.get("away_team", "")
        home = cfbdata.resolve_team(home_raw, lookup)
        away = cfbdata.resolve_team(away_raw, lookup)
        if not home or not away:
            unmatched.append(f"{away_raw} @ {home_raw}")
            continue
        # ANOTHER WEEK'S FIXTURE IS NOT THIS SLATE'S GAME.
        #
        # The NFL had this bug and college was never even asked the
        # question: there was no date check here at all. One request
        # covers the entire season, `by_pair` is keyed on a FROZENSET, and
        # the two rules below are what stop a December fixture pricing a
        # September card. College plays most opponents once, so the
        # collision is rarer than the NFL's home-and-away — but a
        # conference title game is a rematch of a regular-season meeting
        # and a bowl can be too, and when it happens nothing here would
        # have said so.
        if oddsapi.other_day(ev, days):
            other_day += 1
            continue
        game = by_pair.get(frozenset((home, away)))
        if not game:
            continue
        # …AND THE OTHER MEETING IS A DIFFERENT GAME. `entry["moneyline"]`
        # below is written as (this EVENT's home price, its away price)
        # and read downstream as the SLATE game's home and away, so a
        # reversed fixture does not read as a mismatch. It reads as an
        # ordinary price on the wrong team, which is exactly what the NFL
        # board did on the night of the season opener.
        if not oddsapi.same_meeting(home, away, game):
            reversed_events += 1
            continue
        # A GAME UNDER WAY IS PRICED IN PLAY (the picks audit, 2026-11-14:
        # "SMU +42.5 at home" and "RUTG expected to score about 0, +31.5,
        # total 31.5" on a board built while those games were being
        # played). The one request quotes a started game in play, and that
        # number was written as the game's line: the reads, the report and
        # the scorer chances all read it as the pregame line. A started
        # game keeps the last line it had before kickoff instead
        # (`lines_at_kickoff`); the live numbers are the live block's.
        if _under_way(ev, game, now):
            under_way += 1
            continue
        # The parsers key on the exact strings this feed uses, so build the
        # map from the event itself rather than guessing at spellings.
        team_map = {home_raw: home, away_raw: away}
        learned.update(team_map)
        # WHAT EVERY BOOK CHARGED for this game, off the payload already
        # in hand. Free, and for college it is the only route there: the
        # NFL and MLB get this out of `oddsapi.apply_odds_to_slate`, which
        # this build does not use. See `engine/bookvig`.
        margins.add_event(ev, team_map)
        entry: dict = {}
        mls = oddsapi.parse_event_h2h(ev, team_map)
        if mls.get(home) and mls.get(away):
            entry["moneyline"] = (mls[home], mls[away])
            # Who is offering each side, for a card a reader can check
            # against his own phone (oddsapi.best_h2h_books)…
            entry["ml_books"] = oddsapi.best_h2h_books(ev, team_map)
            # …and what the market implies, de-vigged from real two-sided
            # pairs rather than the shopped one (consensus_h2h_fair).
            _cf = oddsapi.consensus_h2h_fair(ev, team_map)
            if _cf.get(home) is not None:
                entry["ml_fair_home"] = float(_cf[home])
        sp = oddsapi.parse_event_spreads(ev, team_map, home, away)
        if sp:
            entry["spread"] = sp
            # …and who is posting EACH SIDE of it, keyed by team, because
            # the two sides' best prices sit at different books far more
            # often than not (oddsapi.best_spread_books).
            entry["spread_books"] = oddsapi.best_spread_books(
                ev, team_map, home, away)
        tot = oddsapi.parse_event_totals(ev)
        if tot:
            entry["total"] = tot
            entry["total_books"] = oddsapi.best_total_books(ev)
        if entry:
            sharp = _sharp_for(ev, team_map, home, away)
            if sharp:
                entry["sharp"] = sharp
            # The event's own id rides along so the TD-quote pull below
            # can ask for player markets without a second events call.
            entry["event_id"] = ev.get("id", "")
            # …and how old the payload these prices came off was, so the
            # card can date its own number rather than borrowing the
            # board's clock (engine.models.Game.price_age_s).
            entry["price_age_s"] = board_age
            # …and whether that age is past the freshness bar, so the
            # card can say "dated" rather than the board saying nothing.
            entry["price_stale"] = board_stale
            priced[game["game_id"]] = entry

    if learned:
        try:
            from engine import cfbteams
            n_new = cfbteams.remember(learned)
            if n_new:
                print(f"  CFB team map: learned {n_new} new school name(s) "
                      f"— closing-line harvests can now join them to bets.")
        except Exception:                                    # noqa: BLE001
            pass                     # telemetry never breaks a board

    # NAMED BEFORE THE NOTE, not folded into it: the census is a block of
    # lines and `note` is a single ' · '-joined sentence the caller prints
    # on one row. Forcing one into the other would cost the alignment that
    # makes a book's margin readable against its neighbours.
    print(bookvig.report(margins, "cfb", wanted=oddsapi.DEFAULT_BOOKS))

    note = f"{len(priced)} of {len(games)} games priced from 1 request"
    if unmatched:
        note += f" · {len(unmatched)} unmatched ({', '.join(unmatched[:3])}…)"
    # THE TWO REFUSALS, COUNTED. A board that quietly prices 40 of 60
    # games looks exactly like a light Saturday — this function's own
    # docstring says so about unmatched names, and the same is true of a
    # fixture refused for being another week's. Silence is what let the
    # NFL carry a December price on a September card for six days.
    if other_day:
        note += f" · {other_day} fixture(s) for another week"
    if reversed_events:
        note += f" · {reversed_events} the other meeting of the same pair"
    if under_way:
        note += f" · {under_way} under way, kept at their pregame line"
    if cache_only:
        note += " (cached)"
    return priced, note


#: The player markets ONE college event call buys. The meter bills per
#: market per region, so asking for all five in one request costs exactly
#: what five separate requests would — and saves four round trips, four
#: cache entries and any chance of the five disagreeing about a game.
#:
#: Anytime TD feeds the long-shot board (engine/cfb/tds); the other four
#: are the prop board's, and they are the same Odds API keys the NFL
#: buys because it is the same sport.
PLAYER_MARKETS = ["player_anytime_td",
                  # FIRST TOUCHDOWN (2026-10-31): college's Long Shots, priced
                  # by engine/firsttd off our own usage — one more credit a
                  # game, behind the drop-and-retry guard (UNPROVEN_MARKETS).
                  "player_1st_td",
                  "player_pass_yds",
                  "player_rush_yds", "player_reception_yds",
                  "player_receptions",
                  # THE VOLUME MARKETS (2026-10-05): a quarterback's
                  # attempts and completions, a back's carries — the
                  # keys the NFL pull has bought since 2026-09-27, three
                  # more credits a game, behind the same drop-and-retry
                  # guard (oddsapi.UNPROVEN_MARKETS).
                  "player_pass_attempts", "player_pass_completions",
                  "player_rush_attempts",
                  # INTERCEPTIONS THROWN (2026-10-05, engine/passint):
                  # one more credit a game, the same guard.
                  "player_pass_interceptions",
                  # THE ALTERNATE LADDERS (2026-09-07), the same four
                  # keys the NFL pull buys and for the same reason: at a
                  # main line the Most Likely board has nothing it can
                  # call likely. Four more credits a game, inside the
                  # same PLAYER_EVENT_CAP.
                  "player_pass_yds_alternate", "player_rush_yds_alternate",
                  "player_reception_yds_alternate",
                  "player_receptions_alternate"]
#: The request as it was until first touchdown joined (2026-10-31). None of
#: the earlier spellings below had it, so each is built from this one.
PLAYER_MARKETS_PRIOR_FIRST_TD = [m for m in PLAYER_MARKETS if m != "player_1st_td"]
#: The request as it was before the ladders — what a cached rebuild can
#: still find on the day they first ship (see the fallback below).
PLAYER_MARKETS_BASE = [m for m in PLAYER_MARKETS_PRIOR_FIRST_TD if not m.endswith("_alternate")]
#: The request as it was before the volume markets (2026-09-07 to
#: 2026-10-05): the last paid pull on deploy day is cached under THIS
#: list's name, so a cache-only rebuild that morning reads it rather
#: than finding "nothing on disk" twice.
PLAYER_MARKETS_PRIOR = [m for m in PLAYER_MARKETS_PRIOR_FIRST_TD
                        if m not in ("player_pass_attempts", "player_pass_completions",
                                     "player_rush_attempts", "player_pass_interceptions")]
#: …and the request as it was for the hours between the volume markets
#: and interceptions (both 2026-10-05), for the same deploy-day read.
PLAYER_MARKETS_PRIOR_VOLUME = [m for m in PLAYER_MARKETS_PRIOR_FIRST_TD if m != "player_pass_interceptions"]
#: Every earlier spelling of the request, newest first: what a
#: cache-only rebuild tries after today's name finds nothing.
PLAYER_MARKETS_FALLBACKS = [PLAYER_MARKETS_PRIOR_FIRST_TD, PLAYER_MARKETS_PRIOR_VOLUME,
                            PLAYER_MARKETS_BASE, PLAYER_MARKETS_PRIOR]

#: What one game costs, by the API's own rule — one credit per market per
#: region, and every request this file makes is one region.
CREDITS_PER_EVENT = len(PLAYER_MARKETS)

#: How old a payload has to be before the board says so out loud. Under
#: half an hour is the ordinary working state — `fetch_event_odds` runs a
#: 1800s TTL, so a quote that age was current at the last cycle that could
#: afford it and saying "0.4 hours old" on every board would be noise that
#: teaches a reader to skip the line. Past it, the number is the answer to
#: a question the reader is actually asking.
STALE_QUOTE_S = 1800

#: The most games a player pull will EVER touch, before the budget gets a
#: say. Player markets are event-scoped where the whole game board above
#: is three credits flat, so an uncapped Saturday would be sixty games ×
#: five markets = three hundred credits a cycle. This is the "worth it"
#: ceiling — the games most worth a card — and `oddsbudget.
#: affordable_events` is the "can we" one; the pull takes the lower.
PLAYER_EVENT_CAP = 12

#: Only games kicking off inside this window get a player pull. A quote
#: for Thursday bought on Monday is four days of line movement we would
#: be pricing against.
PLAYER_WINDOW_HOURS = 36

#: Attention tier, as a sort key. WRITTEN DOWN BECAUSE THE OBVIOUS
#: VERSION IS WRONG: the tiers are the strings "marquee", "standard" and
#: "low", and sorting a game board by that string ascending puts LOW
#: first — l < m < s. The cap has therefore been spending its twelve
#: credits on the Tuesday MAC games and skipping the ranked Saturday
#: ones, which is the exact opposite of what the cap was written to do
#: ("chosen by attention tier then kickoff") and is invisible from the
#: outside: the board fills up either way.
_TIER_ORDER = {MARQUEE: 0, STANDARD: 1, LOW: 2}


def player_event_cap(kicks: list, now_ts: float) -> int:
    """How many games of player props ONE pull may buy right now.

    ``kicks`` are the kickoff epochs of the games inside the player
    window. The launcher asks this same function before it authorises a
    full pull (launch._cfb_player_events_affordable): the droplet, on
    2026-09-25, logged "authorised pull bought 3 credit(s)" every cycle
    because the launcher said yes to the whole pull and this cap said
    zero games, so every cycle bought the lines and asked again.
    """
    cap = PLAYER_EVENT_CAP
    try:
        from engine.oddsbudget import affordable_events, prime_window
        # ONE PULL, NOT FOUR THIN ONES. `affordable_events` divides
        # the day's slice by the pacer's four touchpoints, which is
        # right for a sport that plays every evening and wrong for
        # one that plays on Saturday: college's measured allowance
        # is about 26 credits a day, so a quarter of it buys ONE
        # game of player props at five credits each, four times,
        # three of them hours before anybody could use them.
        #
        # Inside the pre-kickoff window the whole day's college
        # slice goes on one pull instead — five games at once rather
        # than one game four times, for the same money. Outside it
        # the default split stands, so an early cycle cannot spend
        # the afternoon's board.
        hot = prime_window(list(kicks), now_ts)
        cap = min(cap, affordable_events(
            CREDITS_PER_EVENT, pulls_per_day=1 if hot else None))
    except Exception:                                        # noqa: BLE001
        pass                           # a pacing hiccup never costs a board
    return max(0, int(cap))


#: A GAME PRICED THIS RECENTLY GIVES ITS PLACE IN A PULL TO ONE STILL WAITING (step AEN, 24 November 2026). Ethan's
#: decisions that day: A, "yes more" college games priced, and B, "we always want every sport posting props and bets
#: and game reports at all times for every games so we learn and dial in and calibrate". A pull buys at most twelve
#: games (`player_event_cap`), the ranked and power-conference ones first, and it bought the same twelve at every pull
#: of the day until they kicked off, so on a sixty-game Saturday the games below them were priced only once the top
#: ones had started, if at all. Now a game whose last price is younger than this, with its kickoff further off than
#: this, is read from the cache for nothing and its place goes to the next game waiting; in its last REPRICE_AFTER_S
#: before kickoff a game is bought every pull, as before. A price is then at most this plus one pull's gap old when
#: it is bought again, inside the six hours it stays bettable (oddsapi.MAX_PROP_PRICE_AGE). The pull spends what it
#: did: `cap` games at most. TWO AND A HALF HOURS, chosen on a simulated sixty-game Saturday of four waves at twelve
#: games a pull (tests/test_a_saturday_prices_more_college_games.py), over three pull schedules: the pacer's own
#: (7 AM, noon, 3 and 6 PM and a readiness pull three hours before each wave), one every two hours, and an uneven
#: one. Games priced at least once went from 29 or 30 of 60 to 39-56 at 2.5 hours (2 hours: 29-45, no gain at all
#: with pulls two hours apart; 3 hours: 35-45), the games priced within two hours of their kickoff never fell below
#: the old rule's count, and no price was over six hours old at kickoff under any of them. A simulation of the
#: schedule, not a measured Saturday: the heartbeat's college note says what each real pull bought and held.
REPRICE_AFTER_S = int(2.5 * 3600)


def pull_plan(cands: list, ages: dict, cap: int, now, until: float | None = None,
              cache_only: bool = False) -> tuple[set, int, int]:
    """(the event ids this pull buys, how many games gave their place, how many games wanted a buy).

    ``cands`` are `attach_player_quotes`' candidates in its order (tonight's first, then attention tier, then
    kickoff); ``ages`` each event's cached payload age in seconds, None for nothing on disk. A game gives its place
    when its price is younger than REPRICE_AFTER_S and its kickoff more than REPRICE_AFTER_S off. A game after
    tonight's slate (``until``) is never bought, and a cached build buys nothing."""
    held, want = 0, []
    for _tier, _pri, ko, _i, event_id in cands:
        if until is not None and ko.timestamp() > until:
            continue
        age = ages.get(event_id)
        if age is not None and age < REPRICE_AFTER_S and (ko - now).total_seconds() > REPRICE_AFTER_S:
            held += 1
            continue
        want.append(event_id)
    return (set() if cache_only else set(want[:max(0, int(cap))])), held, len(want)


def attach_player_quotes(games: list[dict], priced: dict, cache_only: bool,
                         api_key: str | None = None,
                         now=None, cap: int | None = None,
                         sharp: dict | None = None,
                         alt: dict | None = None,
                         alt_sharp: dict | None = None,
                         until: float | None = None,
                         first_td: dict | None = None
                         ) -> tuple[dict, dict, str]:
    """Player quotes for the board's best games — one call per game.

    ``first_td`` is an out-parameter like ``sharp``: when a dict is passed
    it is filled with the first-touchdown market's quotes, kept apart from
    the anytime market the scorer board reads, in the shape
    `engine.firsttd.board` takes — ``{key: {"player", "home", "away",
    "quotes"}}``.

    ``until`` (an epoch: the end of tonight's slate, `oddsbudget.
    tonight_ends`) puts tonight's games first in the queue and buys only
    those; a game after it is read from the cache, for nothing — the
    launcher's tonight rule (Ethan, 2026-10-30: "pulling credits just for
    those sports"). Friday's pulls bought Saturday's marquee games a day
    early, past the age ceiling before a ball was snapped.

    ``sharp`` is an out-parameter (the `census` idiom): when a dict is
    passed it is filled with the sharp book's own prop pairs, in
    `oddsapi.parse_event_sharp_lines`' shape, from the same payloads
    the shopped ``lines`` come from — kept apart from them because the
    sharp book is the number to price against and never a price to
    take. `engine.cfb.props.attach_lines` puts them on `Prop.sharp_lines`
    and the shared evaluator prices sharp first, exactly as it does for
    the NFL (tests/test_prop_sharp_anchor.py).

    Returns ``(scorers, lines, note)``:

      * ``scorers`` — ``{game_index: {norm_name: [quotes]}}`` keyed by
        each game's INDEX in ``games``, which is what
        `engine.cfb.tds.build_cfb_td_longshots` reads;
      * ``lines`` — ``{(norm_name, market): [SportsbookLine]}`` for the
        yardage/reception props, which is what `engine.cfb.props.
        attach_lines` reads;
      * ``note`` — what was pulled, what it cost, and what was left out,
        for the board to say out loud.

    ``cap`` is the number of games this pull may buy; None asks the
    budget pacer. Games are ordered by attention tier, then by whether
    the game board has a spread and a total on them, then by kickoff. A
    game priced in the last REPRICE_AFTER_S and further than that from
    its kickoff gives its place to the next one waiting, and every game
    not bought is read from the cache (`pull_plan`, step AEN).

    THE SPREAD/TOTAL CHECK IS A PREFERENCE HERE AND USED TO BE A FILTER.
    It was the touchdown model's requirement — no implied total, no
    script, no scorer price — and it was applied to the whole pull
    because the whole pull was touchdowns. A yardage prop needs neither,
    so a game whose full-game markets nobody posted is now merely LAST
    in the queue rather than struck from it.
    """
    import datetime as _dt

    from engine.sources import oddsapi

    t = now or _dt.datetime.now(tz=_dt.timezone.utc)
    cands = []
    for i, g in enumerate(games):
        entry = priced.get(g["game_id"]) or {}
        if not entry.get("event_id"):
            continue
        kick = str(g.get("kickoff") or "").replace("Z", "+00:00")
        try:
            ko = _dt.datetime.fromisoformat(kick)
        except ValueError:
            continue
        if ko.tzinfo is None or ko <= t \
                or ko > t + _dt.timedelta(hours=PLAYER_WINDOW_HOURS):
            continue
        priceable = "spread" in entry and "total" in entry
        cands.append((_TIER_ORDER.get(attention_tier(g), 9),
                      0 if priceable else 1, ko, i, entry["event_id"]))
    # Tonight's games first (``until``), so a capped pull spends its cap on
    # them; a cached build reads every game's last paid price (`pull_plan`).
    cands.sort(key=lambda c: (until is not None and c[2].timestamp() > until,
                              c[0], c[1], c[2]))
    from engine.pricedplayers import Tracker as _PricedTracker
    _priced = _PricedTracker()

    if cap is None:
        cap = player_event_cap([k.timestamp() for _t, _p, k, _i, _e in cands],
                               t.timestamp())
    cap = max(0, int(cap))
    # WHICH GAMES THIS PULL BUYS, AND WHICH IT READS FOR NOTHING (step AEN, `pull_plan`): a game priced in the last
    # REPRICE_AFTER_S, still more than that from its kickoff, gives its place to the next game waiting, and every
    # game not bought is read from the cache, so a cached build shows every game's last paid price.
    # BEFORE ANY CALL, because a paid pull rewrites the file and the age we want is the age of what this build is
    # about to READ.
    ages = {c[4]: oddsapi.event_cache_age(c[4], PLAYER_MARKETS, sport="cfb") for c in cands}
    buying, held_n, wanting = pull_plan(cands, ages, cap, t, until=until, cache_only=cache_only)

    scorers: dict = {}
    lines: dict = {}
    pulled = 0
    bought = 0                         # games this pull asked the API for
    oldest = None                      # seconds; the stalest payload used
    stale = 0                          # payloads refused: past the SHOW ceiling
    stale_oldest = 0.0
    shown_stale = 0                    # payloads kept but past the FRESH bar
    shown_stale_oldest = 0.0
    read_later = 0                     # after tonight's slate: read, not bought
    live_ok = True                     # a live failure ends the spend, not the build
    for _tier, _pri, _ko, i, event_id in cands:
        age = ages.get(event_id)
        later = until is not None and _ko.timestamp() > until
        this_cache = cache_only or not (live_ok and event_id in buying)
        read_later += int(later and not cache_only)
        try:
            payload, _quota = oddsapi.fetch_event_odds(
                event_id, api_key, markets=PLAYER_MARKETS,
                sport="cfb", ttl=1800, cache_only=this_cache)
            if not this_cache and getattr(_quota, "stale", False):
                live_ok, this_cache = False, True      # the feed never answered: the last copy, as old as its file
        except oddsapi.OddsAPIError:
            payload = None
            if not this_cache:
                # A LIVE FAILURE ENDS THE SPEND, NOT THE BUILD: this game and every one after it are read from the
                # cache, today's name first (it ended the loop, until step AEN, when no game after the cap was
                # read at all).
                live_ok, this_cache = False, True
                try:
                    payload, _quota = oddsapi.fetch_event_odds(
                        event_id, api_key, markets=PLAYER_MARKETS,
                        sport="cfb", ttl=1800, cache_only=True)
                except oddsapi.OddsAPIError:
                    payload = None
            # THE DEPLOY-DAY MISS: no payload under today's name yet,
            # but the last paid pull's payload is on disk under the name
            # the request had then. Every earlier spelling is tried,
            # newest first (PLAYER_MARKETS_FALLBACKS). Same fallback as
            # `oddsapi.apply_odds_to_slate`.
            if payload is None:
                for _markets in PLAYER_MARKETS_FALLBACKS:
                    try:
                        payload, _quota = oddsapi.fetch_event_odds(
                            event_id, api_key, markets=_markets,
                            sport="cfb", ttl=1800, cache_only=True)
                        break
                    except oddsapi.OddsAPIError:
                        continue
            if payload is None:
                continue               # never paid for — nothing on disk
        bought += int(not this_cache)  # the API answered this game's call
        # A LIVE PULL IS ZERO SECONDS OLD whatever was on disk before it.
        # `_request` only serves the cache under `cache_only` or inside
        # the 30-minute TTL, and both of those are what `age` measures.
        if not this_cache and (age is None or age >= 1800):
            age = 0.0
        # THE CEILING (oddsapi.MAX_PROP_PRICE_AGE). This loop reported a
        # stale payload's age and used it anyway; a scorer quote from
        # Tuesday's pull priced as Saturday's pick is the false pick
        # Ethan means, and a game with no quote is the honest state.
        if not oddsapi.price_is_showable(age, oddsapi._max_prop_price_show_age()):
            stale += 1
            stale_oldest = max(stale_oldest, float(age or 0.0))
            continue
        # Inside the show ceiling but past the freshness bar: KEPT, and
        # counted on its own line. Counting it with the refusals would
        # have the note say "kept NO player quotes" about games whose
        # quotes are on the board — the board would be calling itself a
        # liar in its own footer.
        if not oddsapi.price_is_current(age, oddsapi._max_prop_price_age()):
            shown_stale += 1
            shown_stale_oldest = max(shown_stale_oldest, float(age or 0.0))
        if age is not None:
            oldest = age if oldest is None else max(oldest, age)
        games[i]["props_age_s"] = age                        # on every player's row (oddsapi.player_price_stamp)
        pulled += 1
        quotes: dict = {}
        for (norm, _mkt), qs in oddsapi.parse_event_scorers(payload).items():
            quotes.setdefault(norm, []).extend(qs)
        if quotes:
            scorers[i] = quotes
        if first_td is not None:
            # Keyed by the game too: two "Michael Smith"s on one Saturday
            # are two players.
            for (norm, _mkt), qs in oddsapi.parse_event_scorers(
                    payload, oddsapi.FIRST_TD_ODDS_TO_MARKET).items():
                if qs:
                    ft = first_td.setdefault(f"{norm}|{i}", {
                        "player": qs[0].get("player") or norm,
                        "home": games[i]["home"], "away": games[i]["away"], "quotes": []})
                    ft["quotes"].extend(qs)
        # WHO THIS PULL PRICED, and who every book has since taken down
        # before kickoff (engine/pricedplayers) — the NFL's Zay Flowers rule
        # ("i dont see zay flowers on any sports book"), for college: the
        # game carries him as pulled, the scan gives him no read, and no
        # matchup pick or scenario is built on him.
        try:
            _cfg = oddsapi.SPORT_CONFIG["cfb"]
            _who = set(oddsapi.parse_event_players(payload, _cfg["markets"]).values())
            if _cfg.get("scorers"):
                _who |= set(oddsapi.parse_event_players(payload, _cfg["scorers"]).values())
            # …and with the men only a ladder or the first-touchdown list names: who a bowl's reads go by (cfb/bowls).
            games[i]["priced_men"] = sorted(_who.union(*(
                oddsapi.parse_event_players(payload, m).values()
                for m in (_cfg.get("alternates"), oddsapi.FIRST_TD_ODDS_TO_MARKET) if m)))
            _gone = _priced.see(event_id, sorted(_who), age)
            if _gone:
                games[i]["pulled_players"] = sorted(set(games[i].get("pulled_players") or []) | set(_gone))
        except Exception as _pexc:                           # noqa: BLE001
            print(f"  ⚠️  pulled-player check skipped for one game: {_pexc}")
        for key, got in oddsapi.parse_event_lines(
                payload, oddsapi.SPORT_CONFIG["cfb"]["markets"]).items():
            lines.setdefault(key, []).extend(got)
        if sharp is not None:
            for key, got in oddsapi.parse_event_sharp_lines(
                    payload, oddsapi.SPORT_CONFIG["cfb"]["markets"]).items():
                sharp.setdefault(key, []).extend(got)
        # The ladders, parsed with their own map — see `Prop.alt_lines`.
        _alt_map = oddsapi.SPORT_CONFIG["cfb"].get("alternates") or {}
        if alt is not None:
            for key, got in oddsapi.parse_event_lines(payload, _alt_map).items():
                alt.setdefault(key, []).extend(got)
        if alt_sharp is not None:
            for key, got in oddsapi.parse_event_sharp_lines(payload, _alt_map).items():
                alt_sharp.setdefault(key, []).extend(got)

    _priced.save()
    note = (f"player quotes: {pulled} of {len(cands)} eligible game(s) "
            f"priced, {bought} bought at {CREDITS_PER_EVENT} credit(s) each"
            + (" (cached)" if cache_only else "")
            + (f" · {held_n} priced in the last {REPRICE_AFTER_S / 3600:g}h read from the cache, "
               f"their places given to games waiting" if held_n and not cache_only else "")
            + (f" · {read_later} after tonight's slate left to the cache, "
               f"not bought" if read_later else ""))
    # HOW OLD THE PRICES ARE, not merely that they came from the cache.
    # `oddsapi._request` under `cache_only` "serves the cached copy at ANY
    # age", which is the right trade — the last paid pull's real prices
    # beat proxies — and the cost is that "(cached)" covers a payload
    # read four minutes ago and one read four days ago with the same
    # word. Ethan, 2026-09-04: "I'm noticing lines for CFB that's wrong.
    # Like for example, Cam Edward's ... has a -300 line too score a
    # touchdown but on our site we are showing -155." A price that cannot
    # be dated cannot be told apart from a wrong one, and this board's
    # `priced_at` dates the last PULL rather than the quote beside a row.
    if oldest is not None and oldest >= STALE_QUOTE_S:
        hrs = oldest / 3600.0
        note += (f" · oldest quote on this board is "
                 + (f"{hrs / 24.0:.1f} day(s)" if hrs >= 24 else f"{hrs:.1f} hour(s)")
                 + " old — college buys player markets per event, so a game "
                   "outside the cap keeps the last pull that reached it")
    unpriced = len(cands) - pulled - stale
    if unpriced > 0:
        # SAID ON THE BOARD, NOT ONLY IN THE LOG. A college Saturday the
        # budget can only half-buy looks exactly like a college Saturday
        # the books did not price, and the difference is the whole
        # question a reader is asking. The games with no price at all:
        # never bought, or nothing usable on disk (step AEN: every game
        # not bought is read from the cache, so the cap alone no longer
        # says how many).
        note += (f" · {unpriced} left unpriced — "
                 + (f"the pull is capped at {cap} game(s) by attention tier "
                    f"({'budget pacing' if cap < PLAYER_EVENT_CAP else 'board policy'})"
                    if wanting > cap else "no paid pull has reached them yet"))
    if shown_stale:
        # SHOWN, AND SAID SO. Between the freshness bar and the show
        # ceiling the last paid pull's real price is the best number
        # anyone has; refusing it left the board with barely any
        # touchdowns on it. The card carries the same warning.
        note += (f" · {shown_stale} game(s) priced from a pull "
                 f"{shown_stale_oldest / 3600:.1f}h old, past the "
                 f"{oddsapi._max_prop_price_age() / 3600:.0f}h freshness bar "
                 f"(QB_MAX_PROP_PRICE_AGE) — shown and marked, not recommended")
    if stale:
        note += (f" · {stale} game(s) kept NO player quotes: the cached payload "
                 f"is {stale_oldest / 3600:.1f}h old, past the "
                 f"{oddsapi._max_prop_price_show_age() / 3600:.0f}h ceiling "
                 f"(QB_MAX_PROP_PRICE_SHOW_AGE) — no price beats a wrong price")
    return scorers, lines, note, oldest


def _book_for_side(market: str, team: str, side: str, lines: dict,
                   home: str, away: str) -> str:
    """The book posting the side THIS card took.

    What stood here was `_books_for`, which looked each market up on one
    fixed side — the home spread, the Over, the home moneyline — and
    handed that one name to every card in the market. Its own docstring
    had the reason it was wrong: "naming the wrong book is worse than
    naming none — it sends you to a window that isn't quoting that
    price." An Under card printed the Over's book, and an away spread the
    home side's, which is that failure exactly. The side-keyed resolvers
    in `oddsapi` answer per side for both leagues off one collector, so
    the name cannot come apart from the number.

    Empty when nobody is posting the taken side at the published line —
    the parsers publish -110 there and no book is offering it.
    """
    team = (team or "").strip()
    side = (side or "").strip().lower()
    if market in ("moneyline", "spread", "side"):
        key = "ml_books" if market == "moneyline" else "spread_books"
        return ((lines.get(key) or {}).get(home if team == home else away, ""))
    if market == "total":
        return ((lines.get("total_books") or {})
                .get("over" if side == "over" else "under", ""))
    # A team total is derived from the game total and the spread rather
    # than read off a menu, so no book quotes it and none is named.
    return ""


def _sharp_for(ev: dict, team_map: dict, home: str, away: str) -> dict:
    """The sharp reference book's own two-sided prices, per market.

    `_books_for` and the aggregate parsers skip `SHARP_BOOKS` on
    purpose — the sharp book is the number to price AGAINST, not a
    window to send anyone to. This reads its pair out separately, the
    way `oddsapi` attaches `sharp_*` to an NFL `Game`, so
    `sharp_game_bets` can price a soft book's number against it. Empty
    when the sharp book was not in the payload, and the board is then
    exactly what it was.

    Keyed like `entry` itself: ``moneyline`` → (home, away),
    ``spread`` → (home_spread, home_odds, away_odds), ``total`` →
    (line, over_odds, under_odds).
    """
    from engine.sources.oddsapi import (BOOK_TITLES, SHARP_BOOKS,
                                        parse_event_h2h_by_book,
                                        parse_event_spreads, parse_event_totals)
    out: dict = {}
    by_book = parse_event_h2h_by_book(ev, team_map)
    for key in sorted(SHARP_BOOKS):
        prices = by_book.get(BOOK_TITLES.get(key, key)) or {}
        if prices.get(home) and prices.get(away):
            out["moneyline"] = (prices[home], prices[away])
            break
    sp = parse_event_spreads(ev, team_map, home, away, only_books=SHARP_BOOKS)
    if sp:
        out["spread"] = sp
    tot = parse_event_totals(ev, only_books=SHARP_BOOKS)
    if tot:
        out["total"] = tot
    return out


def attach_talent(conn, ratings: dict, year: int, lookup: dict) -> dict:
    """Blend the recruiting-based preseason prior into the team ratings.

    Everything here is key-gated behind CollegeFootballData, and the whole
    block degrades to "no prior" rather than to a guess — which costs
    accuracy in September and nothing at all by November, the exact shape
    of the thing a preseason prior is for.
    """
    from engine.cfb import talent as T
    from engine.sources import cfbd
    from engine.sources.fetch import DataUnavailable

    # WHERE THE SEASON IS, before anything is fetched: the median games
    # played across the rated teams, and the weight the prior's schedule
    # would give it there. The page reads these to decide whether a
    # missing prior is still worth a warning — by November it is not.
    import statistics as _stats
    _games = [int(r.games) for r in ratings.values()] if ratings else []
    _games_med = int(_stats.median_low(_games)) if _games else 0
    report: dict = {"ratings": ratings, "available": False,
                    "note": "", "fit": {}, "teams_with_prior": 0,
                    "games_median": _games_med,
                    "weight_now": T.prior_weight(_games_med),
                    "weighted_teams": 0}
    try:
        raw_talent = cfbd.fetch_talent(year)
    except DataUnavailable as exc:
        report["note"] = str(exc)
        return report

    # CFBD speaks school names ("Ohio State"); our ratings are keyed by the
    # ESPN abbreviations the schedule uses.
    def _abbr(school: str) -> str:
        return cfbdata.resolve_team(school, lookup)

    talent = {a: v for a, v in
              ((_abbr(s), v) for s, v in raw_talent.items()) if a}
    try:
        blue = {a: v for a, v in
                ((_abbr(s), v) for s, v in cfbd.blue_chip_ratio(year).items()) if a}
    except DataUnavailable:
        blue = {}
    try:
        returning = {a: v for a, v in
                     ((_abbr(s), v) for s, v in cfbd.fetch_returning(year).items()) if a}
    except DataUnavailable:
        returning = {}
    # The portal. A recruiting composite describes the roster a team
    # signed, not the one it has after a dozen starters transfer out — and
    # in the modern sport that gap is the single biggest reason a
    # preseason prior is wrong about a team.
    try:
        portal = {a: v for a, v in
                  ((_abbr(s), v) for s, v in cfbd.fetch_portal(year).items()) if a}
    except DataUnavailable:
        portal = {}

    # Fit the talent→points slope against our own completed seasons before
    # trusting it. Prior seasons are pulled from cache when present.
    by_year: dict = {}
    for y in range(year - 1, year - 5, -1):
        try:
            rows = cfbd.fetch_talent(y)
        except DataUnavailable:
            continue
        by_year[y] = {a: v for a, v in
                      ((_abbr(s), v) for s, v in rows.items()) if a}
    fit = T.fit_points_per_sd(T.team_seasons_from_db(conn, by_year)) \
        if by_year else T.PRIOR_FIT

    prior = T.talent_prior(talent, fit, blue)
    #: WHAT THE PRIOR WAS BUILT FROM, because it is about to have two
    #: possible answers and the card must not conflate them.
    source = "composite"
    if not prior and blue:
        # THE HIGH-SCHOOL DATA WE ALREADY PAY FOR, USED INSTEAD OF
        # NOTHING. `talent_prior`'s note is right that blue-chip ratio
        # must not ADD to the composite — same star ratings, counted
        # twice. It says nothing about the case where the composite is
        # absent, and there the ratio is not a second view of a fact we
        # have, it is the only view. CFBD /talent returned no rows for
        # 2026 while /recruiting/players returned 229 teams, so the board
        # sat with no prior for three weeks next to data that could
        # carry one.
        #
        # FITTED ON ITS OWN SCALE, NEVER ON THE COMPOSITE'S. 2.451 points
        # per SD was measured against composite z-scores; blue-chip ratio
        # is a different variable and reusing that slope would be
        # applying a number fitted on one population to another. The fit
        # below runs on blue-chip z against the same realised margins,
        # and if it does not converge the prior stays off rather than
        # borrowing a slope that does not describe it.
        bc_by_year: dict = {}
        for y in range(year - 1, year - 5, -1):
            try:
                rows = cfbd.blue_chip_ratio(y)
            except DataUnavailable:
                continue
            got = {a: v.get("ratio") for a, v in
                   ((_abbr(s), v) for s, v in rows.items()) if a}
            if got:
                bc_by_year[y] = {k: v for k, v in got.items() if v is not None}
        bc_fit = (T.fit_points_per_sd(T.team_seasons_from_db(conn, bc_by_year))
                  if bc_by_year else None)
        if bc_fit is not None and bc_fit.fitted:
            ratios = {a: v.get("ratio") for a, v in blue.items()
                      if v.get("ratio") is not None}
            prior = T.talent_prior(ratios, bc_fit)
            fit, source = bc_fit, "blue_chip"
    blended, blend_report = T.apply_prior(ratings, prior, returning, portal)
    # Each sub-layer is reported separately. "The talent layer is on" and
    # "all four of its inputs arrived" are different facts, and a page that
    # cannot tell them apart will show a September prior built on
    # recruiting alone as though it also knew who transferred.
    layers = {"talent": len(talent), "blue_chip": len(blue),
              "returning": len(returning), "portal": len(portal)}
    missing = [k for k, v in layers.items() if not v]
    # AVAILABLE MEANS A PRIOR IS IN FORCE, not that the fetch did not
    # raise. Reported 2026-08-30 from the live board: a green tick and a
    # green border over the words "Preseason talent prior — 0 team(s)"
    # and "Not loaded: talent", three weeks running. `fetch_talent`
    # returned 200 with an empty array, which is not an exception, so
    # this said True and the page drew a success.
    #
    # An empty successful response and a full one are the same shape at
    # every layer between the API and the card. The only place the
    # difference exists is the row count, so that is what decides.
    in_force = bool(blend_report["teams"])
    # THE READING, not the schedule: what the prior carries this week,
    # measured over the teams that have one (engine/cfb/talent.py,
    # `current_weight`). The card printed "~25% of a Week-1 projection"
    # in week three; this is the number it prints now.
    if in_force:
        report.update(T.current_weight(ratings, prior, returning))
    report.update(
        ratings=blended if in_force else ratings, available=in_force,
        teams_with_prior=blend_report["teams"],
        # WHICH OF THE TWO SOURCES CARRIED IT, since they are not the
        # same claim and the weaker one must say so.
        prior_source=source,
        # WHICH LAYERS ANSWERED WITH NOTHING, as against which ones
        # failed. `_get` returns [] for a 200-with-no-rows and raises for
        # everything else, so a layer at zero here fetched cleanly and
        # had no data — a different problem with a different fix, and the
        # payload could not tell them apart.
        empty_layers=[k for k, v in {"talent": len(talent),
                                     "blue_chip": len(blue),
                                     "returning": len(returning),
                                     "portal": len(portal)}.items() if not v],
        portal_teams=blend_report.get("portal_teams", 0),
        blue_chip_teams=len(blue), returning_teams=len(returning),
        layers=layers, missing_layers=missing,
        fit={"points_per_sd": fit.points_per_sd, "fitted": fit.fitted,
             "samples": fit.samples, "r": fit.r, "note": fit.note},
        note=((f"Preseason prior from recruiting applied to "
               f"{blend_report['teams']} team(s); portal adjusted "
               f"{blend_report.get('portal_teams', 0)}. {fit.note}")
              + (" Built from the BLUE-CHIP RATIO, not the recruiting "
                 "composite, which returned no rows — the same "
                 "high-school ratings seen a coarser way, on a slope "
                 "fitted to that variable rather than borrowed."
                 if source == "blue_chip" else "")
              if in_force else
              (f"No prior is in force, so the board is running on results "
               f"only. The recruiting composite (CFBD /talent) returned "
               f"no rows for {year}."
               + (f" The blue-chip fallback had {len(blue)} team(s) of "
                  f"high-school data but its own slope would not fit, so "
                  f"nothing was applied rather than a borrowed one."
                  if blue else
                  " No high-school recruiting data arrived either."))
              + (f" NOT loaded: {', '.join(missing)}." if missing else "")))
    return report


def build_plays(games: list[dict], priced: dict, ratings: dict,
                fit, prev: dict, nxt: dict,
                census: dict | None = None,
                skip: set | None = None) -> list[dict]:
    """Every game with a price → the plays the CFB pipeline will judge.

    ``skip`` is the set of ``(game_id, market)`` pairs — market in this
    module's vocabulary, so "side" for the spread — that
    `sharp_game_bets` already priced from the sharp book's pair. A
    market is priced once: the sharp card where the sharp book quoted
    it, the model card everywhere else. Two cards for one market would
    put two rows for one game on the likelihood board, which is exactly
    what its lint flags as a repeat.

    ``census`` counts the games this REFUSES TO PRICE AT ALL, by reason.
    Both refusals below are correct and both were silent, which is the
    problem: they happen BEFORE `evaluate_play`, so a game dropped here
    never reaches a gate, never lands in the pass list, and never appears
    in `gate_census`. The build log then prints "11 game(s), 9 priced →
    0 play(s)" — the same sentence it prints when every market WAS priced
    and every gate refused it. Opposite diagnoses, one sentence, and no
    way to tell them apart from the board.

    THE ONE THAT ACTUALLY BITES IS THE SECOND, and it bites hardest in
    the first weeks of a season. `teamrates.compute_team_ratings` is
    called with `exclude_prefix="espn:"`, which leaves out every game
    whose visitor has no FBS abbreviation — the FCS buy games, correctly,
    because a 70-0 result was owning the host's rating for a fortnight.
    The consequence nobody wrote down is that the FCS side then appears
    in no ratings map at all, so the guard below drops the WHOLE GAME,
    priced and all. In week one or two, when buy games are most of the
    card, that can be the majority of a slate leaving without a word.

    Reproduced: five priced games, three of them FBS-vs-FCS → six markets
    built, three games gone, nothing anywhere saying so.
    """
    def _skip(why: str) -> None:
        if census is not None:
            census[why] = census.get(why, 0) + 1

    plays: list[dict] = []
    taken = skip or set()
    for g in games:
        lines = priced.get(g["game_id"])
        if not lines:
            _skip("with no book lines")
            continue
        hr, ar = ratings.get(g["home"]), ratings.get(g["away"])
        if not hr or not ar:
            # no rating = no opinion, not a guess. A `TeamRating` is a
            # plain dataclass and always truthy, so this only ever means
            # the team is ABSENT from the map — almost always a non-FBS
            # side excluded from the ratings by `exclude_prefix`.
            # Phrased to read after a count ("2 with a side that has
            # no team rating"), which is how every census in this repo
            # is rendered.
            _skip("with neither side rated" if not hr and not ar else
                  "with a side that has no team rating "
                  "(usually a non-FBS visitor)")
            continue

        tier = attention_tier(g)
        tags = cfbcontext.situational_tags(g, prev, nxt)
        neutral = g.get("neutral_site")
        proj_margin = (hr.net - ar.net) + (0.0 if neutral else fit.home_field)
        proj_total = gamebets.project_total("cfb", hr.off, hr.def_,
                                            ar.off, ar.def_)
        common = {
            "game": g,
            "information_certainty": cfbstatus.certainty(g),
            "information_certainty_confirmed": cfbstatus.certainty(
                g, assume_confirmed=True),
            "attention_fit": cfbcontext.attention_fit(tier),
            "situational_fit": cfbcontext.situational_fit(tags),
            "matchup_fit": cfbcontext.matchup_fit(hr.games, ar.games),
            "situational_tags": tags,
            # HOW OLD THE PRICE BEHIND THIS PLAY IS, and whether that age
            # is past the freshness bar. `_card` reads both off the play;
            # neither was ever put on one, so every college card dated
            # itself None. The board carries them per entry (attach_odds).
            "price_age_s": lines.get("price_age_s"),
            "price_stale": bool(lines.get("price_stale")),
        }
        context = [f"Ratings: {g['home']} {hr.net:+.1f}, {g['away']} "
                   f"{ar.net:+.1f} net points/game over "
                   f"{min(hr.games, ar.games)} graded games"]
        if neutral:
            context.append("Neutral site — no home field applied")
        for t in tags:
            context.append(f"Situational: {t.replace('_', ' ')}")

        if "spread" in lines and (g["game_id"], "side") not in taken:
            home_spread, home_odds, away_odds = lines["spread"]
            card = gamebets.price_spread("cfb", g["home"], g["away"],
                                         proj_margin, home_spread,
                                         home_odds, away_odds, context)
            picked_home = card["team"] == g["home"]
            _sb = lines.get("spread_books") or {}
            plays.append({**common, "market": "side",
                          "selection": card["pick_label"],
                          "line": card["line"], "odds": card["odds"],
                          "opposing_odds": away_odds if picked_home else home_odds,
                          "p_model": card["win_prob"],
                          "book": _book_for_side("spread", card["team"], "",
                                                 lines, g["home"], g["away"]),
                          "home_book": _sb.get(g["home"], ""),
                          "away_book": _sb.get(g["away"], ""),
                          "environment_fit": cfbcontext.environment_fit(g, "side"),
                          "shared": card})

        if "total" in lines and (g["game_id"], "total") not in taken:
            market_total, over_odds, under_odds = lines["total"]
            card = gamebets.price_total("cfb", g["home"], g["away"],
                                        proj_total, market_total,
                                        over_odds, under_odds, context=context)
            over = card["side"] == "Over"
            _tb = lines.get("total_books") or {}
            plays.append({**common, "market": "total",
                          "selection": card["pick_label"],
                          "line": card["line"], "odds": card["odds"],
                          "opposing_odds": under_odds if over else over_odds,
                          "p_model": card["win_prob"],
                          "book": _book_for_side("total", "", card["side"],
                                                 lines, g["home"], g["away"]),
                          "over_book": _tb.get("over", ""),
                          "under_book": _tb.get("under", ""),
                          "environment_fit": cfbcontext.environment_fit(g, "total"),
                          "shared": card})

        if "moneyline" in lines and (g["game_id"], "moneyline") not in taken:
            home_ml, away_ml = lines["moneyline"]
            wp_home = cfbratings.win_prob(proj_margin, fit)
            rec = gamebets.price_moneyline(g["home"], g["away"], wp_home,
                                           home_ml, away_ml, context,
                                           sport="cfb",
                                           fair_home=lines.get("ml_fair_home"))
            card = gamebets.moneyline_to_dict(rec)
            _mlb = lines.get("ml_books") or {}
            plays.append({**common, "market": "moneyline",
                          "selection": card["pick_label"],
                          "line": 0.0, "odds": card["odds"],
                          "opposing_odds": away_ml if rec.pick_is_home else home_ml,
                          "p_model": card["win_prob"],
                          "book": _book_for_side("moneyline", card["team"], "",
                                                 lines, g["home"], g["away"]),
                          "home_book": _mlb.get(g["home"], ""),
                          "away_book": _mlb.get(g["away"], ""),
                          "environment_fit": cfbcontext.environment_fit(g, "moneyline"),
                          "shared": card})
    return plays


def td_scan_rows(games: list[dict], quotes_by_game: dict, teams: dict | None = None) -> list[dict]:
    """College's touchdown quotes in the shape the stale scan reads —
    `pipeline.td_scan_rows` for a board that buys its player markets
    per event. ``quotes_by_game`` is `attach_player_quotes`' scorers:
    ``{game_index: {norm_name: [{book, yes_odds, no_odds, player}]}}``.
    One row per player, every book's Yes/No as a line at 0.5, the real
    name from the quote so the flag can journal and settle.

    ``teams`` is ``{normalized name: team}`` off the board's own props, and
    a row carries its man's team when it is one of this game's two. It
    went out with none, and the settler read a team off the man's earlier
    stat rows by name: three college touchdown flags (AJ Jones, Braxton
    Woodson, Trey Hedden) were pinned on a namesake's school and sat open,
    that school's game two days off (box run, 2026-10-17)."""
    from engine.models import ANYTIME_TD
    out: list[dict] = []
    for gi, players in (quotes_by_game or {}).items():
        try:
            g = games[int(gi)]
        except (IndexError, TypeError, ValueError):
            continue
        live = (g.get("live") or {}).get("state") == "live"
        for _norm, quotes in (players or {}).items():
            lines = [{"book": q.get("book", ""), "line": 0.5,
                      "over_odds": int(q["yes_odds"]),
                      "under_odds": int(q["no_odds"] or 0)}
                     for q in quotes if q.get("yes_odds")]
            name = next((q.get("player") for q in quotes if q.get("player")), None)
            if not lines or not name:
                continue
            team = (teams or {}).get(_norm) or ""
            if team not in (g.get("home"), g.get("away")):
                team = ""
            out.append({"player": name, "team": team, "market": ANYTIME_TD,
                        "market_label": "Anytime TD", "has_market": True,
                        "live": live, "warnings": (["Game already started"] if live else []),
                        "game_date": g.get("date", "") or "", "all_lines": lines})
    return out


def _finish_sharp(card: dict, g: dict, lines: dict) -> dict:
    """What `to_game_bet` stamps on a model card, stamped on a sharp one.

    The verdict pipeline never sees a sharp card — there is no model
    opinion in it to haircut, no tier bar for an edge that is one book
    disagreeing with a sharper one — so the fields every consumer reads
    off a college game bet are written here: the dates and the in-play
    flags `likely.from_game_bet` and the journal refuse on, the book
    the price came from, and `recommended`, which is the NFL's rule
    (`pipeline._finish_bet`): a grade that is not a Pass and a stake
    that is not zero, on a game that has not started.

    THE GROUP OF FIVE RULE STANDS. Ethan, 2026-09-02: a game in which
    neither side is in a conference this board bets is "priced, shown
    with its number and its edge, never a play" — that was a decision
    about whether money follows, and a sharp card is money following.
    The card keeps its EV and says why it is not a play; lifting the
    rule for sharp cards is a one-constant change to make with the
    sharp-anchor replay's college numbers in hand, not before.
    """
    from engine.cfb.model import (BET_GROUP_OF_FIVE, NOT_A_POWER_GAME,
                                  is_group_of_five)
    live = (g.get("live") or {}).get("state") == "live"
    started = (g.get("live") or {}).get("state") in ("live", "final")
    card["game_id"] = g.get("game_id", "")
    card["home"], card["away"] = g["home"], g["away"]
    card["matchup"] = f"{g['away']} @ {g['home']}"
    card["date"] = g.get("date", "")
    card["kickoff"] = g.get("kickoff", "")
    card["live"], card["started"] = live, started
    card["attention_tier"] = attention_tier(g)
    card["conditional"] = False
    card["conditions_pending"] = []
    card["situational_tags"] = []
    card["book"] = _book_for_side(card["market"], card.get("team", ""),
                                  card.get("side", ""), lines,
                                  g["home"], g["away"])
    # The age of the price this card was built on, and whether it is past
    # the freshness bar — same two fields the model cards carry, so a
    # sharp card cannot be the one row on the page with no date on it.
    card["price_age_s"] = lines.get("price_age_s")
    card["price_stale"] = bool(lines.get("price_stale"))
    if card["price_stale"]:
        card.setdefault("warnings", []).append(
            "Price is older than our freshness bar — shown with its age, "
            "not recommended until a fresh pull confirms it")
    card["sharp_anchored"] = True
    if not BET_GROUP_OF_FIVE and is_group_of_five(g):
        card["grade"] = "Pass"
        card["stake_units"] = 0.0
        card["reasons"].append("NOT A PLAY — " + NOT_A_POWER_GAME)
    if started:
        card.setdefault("warnings", []).append(
            "Game already started — a pre-game price cannot be taken in play")
    # AND THE BOOK, which this gate never asked for either (#207). A
    # sharp card is priced at the SOFT book being beaten, so the name
    # should be there — and `_book_for_side` above returns "" when it is
    # not, which is exactly the case worth refusing.
    _no_book = not gamebets.price_is_attributable(card)
    card["recommended"] = (card["grade"] not in ("Pass", "Lean")
                           and float(card.get("stake_units") or 0) > 0
                           and not card["price_stale"]
                           and not _no_book
                           and not started)
    if _no_book:
        card.setdefault("warnings", []).append(
            gamebets.UNATTRIBUTED_PRICE_WARNING)
    return card


def sharp_game_bets(games: list[dict], priced: dict, ratings: dict,
                    fit) -> list[dict]:
    """Game cards priced from the sharp book's disagreement with a soft
    book — the NFL's `_game_bets` sharp path, for college.

    For every game whose entry carries a ``sharp`` pair (`_sharp_for`),
    each market the sharp book quoted is priced by the shared sharp
    pricers: the sharp pair de-vigs to a fair, and a soft price paying
    more than fair is the pick, inside the same EV bands the NFL and
    MLB boards use (`gamebets.SHARP_MIN_EV` .. `SHARP_SUSPECT_EV`
    stakes, up to `SHARP_MAX_EV` shows). Totals and spreads anchor only
    when the sharp book quotes the SAME line: a fair at 52.5 says
    nothing about a bet at 53. A market the pricer declines — no side
    clears the floor, or the gap is past the ceiling — is left to the
    model card, which `build_plays` builds and the policy demotes.

    The model's own number rides along as context on the moneyline
    when both sides are rated, the way it does on the NFL card, and is
    not otherwise consulted.
    """
    from engine.gamebets import (price_moneyline_sharp, price_spread_sharp,
                                 price_total_sharp, moneyline_to_dict)
    out: list[dict] = []
    for g in games:
        lines = priced.get(g["game_id"]) or {}
        sharp = lines.get("sharp") or {}
        if not sharp:
            continue
        hr, ar = ratings.get(g["home"]), ratings.get(g["away"])
        ctx: list[str] = []
        wp_home = None
        if hr and ar:
            neutral = g.get("neutral_site")
            margin = (hr.net - ar.net) + (0.0 if neutral else fit.home_field)
            wp_home = cfbratings.win_prob(margin, fit)
            ctx.append(f"Ratings: {g['home']} {hr.net:+.1f}, {g['away']} "
                       f"{ar.net:+.1f} net points/game over "
                       f"{min(hr.games, ar.games)} graded games")
        if "moneyline" in sharp and "moneyline" in lines:
            sh, sa = sharp["moneyline"]
            home_ml, away_ml = lines["moneyline"]
            rec = price_moneyline_sharp(g["home"], g["away"], sh, sa,
                                        home_ml, away_ml,
                                        win_prob_home=wp_home, context=ctx)
            if rec is not None:
                out.append(_finish_sharp(moneyline_to_dict(rec), g, lines))
        if "total" in sharp and "total" in lines:
            s_line, s_over, s_under = sharp["total"]
            line, over_odds, under_odds = lines["total"]
            if s_line == line and s_over and s_under and over_odds and under_odds:
                card = price_total_sharp(g["home"], g["away"], line,
                                         over_odds, under_odds, s_over, s_under,
                                         units="points", context=ctx)
                if card is not None:
                    out.append(_finish_sharp(card, g, lines))
        if "spread" in sharp and "spread" in lines:
            s_spread, s_home, s_away = sharp["spread"]
            home_spread, home_odds, away_odds = lines["spread"]
            if s_spread == home_spread and s_home and s_away and home_odds and away_odds:
                card = price_spread_sharp(g["home"], g["away"], home_spread,
                                          home_odds, away_odds, s_home, s_away,
                                          context=ctx)
                if card is not None:
                    out.append(_finish_sharp(card, g, lines))
    return out


#: `build_plays`' word for each sharp card's market — the one place the
#: two vocabularies meet, and it reads the mapping the pipeline owns.
def _taken_by_sharp(cards: list[dict]) -> set:
    from engine.cfb.pipeline import STORE_MARKET
    back = {v: k for k, v in STORE_MARKET.items()}
    return {(c["game_id"], back.get(c["market"], c["market"])) for c in cards}


# A card's market names are the SHARED vocabulary, not the CFB
# pipeline's — "side" becomes "spread" because that is what the ledger,
# the journal fit, the loss-pattern miner and every renderer call it.
# That mapping lived here as `BET_TYPES`, a second copy of a dict the
# pipeline also needed and did not have; see `pipeline.STORE_MARKET` for
# what its absence cost the calibration and closure gates. One of them
# had to be the source, and it is the one the gates read.


def to_game_bet(card: dict, play: dict, game: dict) -> dict:
    """A CFB verdict in the shape every other board's game bets use.

    The shared renderer already knows how to draw a spread, a total and a
    moneyline; what it does not know is attention tier or conditionals, so
    those ride along as extra keys and as reasons — nothing about the
    existing NFL/MLB rendering has to change.

    A REFUSED CARD COMES THROUGH HERE TOO, and `recommended` is what says
    so. `engine.cfb.model` promises a Group of Five game is "priced,
    shown with its number and its edge, never a play"; that promise is
    kept by turning the pass into a card like any other and flagging it,
    not by dropping it. So the flag is read off the verdict — a play is
    recommended, a hold and a pass are not — where it used to be `not
    conditional`, which called every pass a recommendation the moment
    one was allowed onto the board.
    """
    shared = dict(play.get("shared") or {})
    conditional = card["kind"] == "hold"
    refused = card["kind"] == "pass"
    stake_fraction = card.get("stake_fraction") or 0.0
    reasons = list(shared.get("reasons") or [])
    from engine.cfb.model import HAIRCUT
    held_back = HAIRCUT.get(card["attention_tier"], 0.5)
    reasons.append(
        f"Attention tier: {card['attention_tier']} — {held_back:.0%} of the raw "
        f"edge held back as model error, leaving {card['edge']:+.1%} against a "
        f"{card['required_edge']:.1%} bar")
    reasons.append(f"Volatility {card['volatility']} · grade {card['grade']}/100")
    if conditional:
        reasons.append("CONDITIONAL — " + card["why"])
    elif refused:
        # WHY IT IS NOT A PLAY, on the card rather than only in a census
        # bucket. `evaluate_play` writes one sentence per refusal — the
        # Group of Five rule, the tier's edge bar, the grade floor — and
        # until now that sentence died with the pass list. It is the only
        # thing on a refused card a reader actually wants.
        reasons.append("NOT A PLAY — " + str(card.get("why") or "refused"))

    return {
        **shared,
        "bet_type": _store_key(card["market"]),
        "market": _store_key(card["market"]),
        "market_label": card["market_label"],
        "home": game["home"], "away": game["away"],
        "matchup": f"{game['away']} @ {game['home']}",
        "date": game.get("date", ""), "kickoff": game.get("kickoff", ""),
        # The game's own spread, for the coherence check every game card
        # answers to — see likely.SPREAD_COHERENCE. The college feed's
        # number is the HOME spread, the same convention the NFL's is.
        "game_spread": game.get("spread"),
        # How old the payload behind this card's prices was, in seconds.
        "price_age_s": (play.get("price_age_s")
                        if play.get("price_age_s") is not None else None),
        "price_stale": bool(play.get("price_stale")),
        "priced_from": "board",
        # Whose price this is, on BOTH sides. `_book_for_side` names the
        # book behind the side the card took; the likelihood board flips
        # a card to the favourite, so it needs the other side's book too
        # — off the same shared resolvers the NFL path uses
        # (`oddsapi.best_h2h_books`, `best_spread_books`,
        # `best_total_books`), so one rule names both leagues.
        "home_book": play.get("home_book", ""),
        "away_book": play.get("away_book", ""),
        "over_book": play.get("over_book", ""),
        "under_book": play.get("under_book", ""),
        # IN PLAY, SAID ON THE CARD. Both other sports stamp this in
        # their `_finish_bet` and college never did, so every consumer
        # that refuses a live game — `likely.from_game_bet` most
        # recently, since a pre-game model cannot price a game already
        # being played — was reading a key that was simply absent here
        # and admitting the row.
        "live": (game.get("live") or {}).get("state") == "live",
        # …AND STARTED, which is live OR final. The key above answers
        # "is it being played"; a game that has FINISHED answers False to
        # it and is just as unpriceable by a pre-game model. See
        # `rules.game_has_started`, whose own words are "once a pre-game
        # projection is stale". Every sport stamped `live` and none
        # stamped this, so `likely.from_game_bet` admitted settled games.
        "started": (game.get("live") or {}).get("state") in ("live", "final"),
        "win_prob": card["p_model"], "fair_prob": card["p_market"],
        "edge": card["edge"], "odds": card["odds"],
        # THE BAR THIS EDGE WAS MEASURED AGAINST, as a number rather than
        # only as English inside a reason string. CFB's bar moves by
        # attention tier (2.5% / 3% / 4%), so "which of these came
        # closest" cannot be answered by sorting on edge alone — and that
        # question is the whole of §11's near-miss list, which the page
        # has never been able to compute for itself.
        "required_edge": card.get("required_edge"),
        "ev_per_unit": round(expected_value(card["p_model"], card["odds"]), 4),
        "confidence": round(card["grade"] / 10.0, 1),
        # A conditional is NOT sized. The number it would be sized at rides
        # alongside so the page can say what confirming the starter is
        # worth, but stake_units — the field the journal and every stake
        # chip read — stays zero until it is a bet.
        "stake_units": to_units(stake_fraction, card["odds"]),
        "stake_if_confirmed_units": to_units(
            card.get("stake_if_confirmed") or 0.0, card["odds"]),
        # …and the same shape for a board held back by an unmeasured
        # variance rather than an unconfirmed starter. The card can say
        # what the measurement is worth without pretending it is a bet.
        "stake_if_measured_units": to_units(
            card.get("stake_if_measured") or 0.0, card["odds"]),
        "on_probation": bool(card.get("on_probation")),
        "grade": "Conditional" if conditional else card["grade_label"],
        "cfb_grade": card["grade"],
        "attention_tier": card["attention_tier"],
        "volatility": card["volatility"],
        "conditional": conditional,
        "conditions_pending": card.get("conditions_pending", []),
        "situational_tags": card.get("situational_tags", []),
        "book": play.get("book", ""),
        "recommended": card["kind"] == "play",
        "reasons": reasons,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("date", nargs="?",
                    default=datetime.date.today().isoformat())
    ap.add_argument("--odds", action="store_true",
                    help="buy fresh odds for this slate (spends API credits)")
    ap.add_argument("--cached-odds", action="store_true",
                    help="use the odds already on disk — no purchase")
    ap.add_argument("--lines-odds", action="store_true",
                    help="Buy the GAME markets only — one request for the "
                         "whole board, three credits — and read player "
                         "quotes from cache. The middle tier between a full "
                         "pull nobody can afford and no pull at all.")
    ap.add_argument("--out", default="web/data/cfb.json")
    ap.add_argument("--price-until", type=float, default=None, metavar="EPOCH",
                    help="tonight's games first, and a paid pull buys only "
                         "the games starting before this epoch (the end of "
                         "tonight's slate) — the launcher's tonight rule")
    ap.add_argument("--backfill", metavar="START:END",
                    help="ingest completed games across a date span, then exit")
    args = ap.parse_args()
    # ONE LINE PER STAGE as the build goes (engine/stageclock): the loop
    # kills a build at 600 seconds, and every college build of 2026-10-17
    # was killed with nothing in its log to say where the time went.
    from engine import stageclock as _clock
    _clock.start()
    # …AND THE PARTS OF ITS FIRST STAGE (engine/stageclock.lap): "history +
    # team ratings" ran 38-40 seconds of every Sunday build on 8 November —
    # three feeds, the results store, and three rating computations, which
    # one number could not tell apart.
    import time as _ptime
    _t = _ptime.monotonic()

    # THE SEASON, NOT THE CALENDAR YEAR (29 December 2026). The playoff's last three rounds are played in January, and a
    # build that asked for "2027" then found no games of that season: every scorer read as a man on last season's role
    # with nothing behind him this year, his own two seasons were no longer weighed together, his opponent's defence was
    # blank, and the talent, returning and transfer layers were next year's. (The team ratings and the quarterbacks fall
    # back a season by themselves and came out the same.) A season is labelled by the year it starts, as every table here.
    from engine.seasons import season_of as _season_named
    season = _season_named("cfb", args.date)

    conn = connect()
    if args.backfill:
        start, _, end = args.backfill.partition(":")
        got = cfbdata.load_results(start, end or start)
        n = ingest_results(conn, got)
        print(f"CFB backfill {start}–{end or start}: {n} finished game(s) stored.")
        return

    day = datetime.date.fromisoformat(args.date)
    out: dict = {
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "date": args.date, "sport": "cfb", "generated_from": "live-cfb",
        "games": [], "recommendations": [], "game_bets": [],
        "long_shots": [], "longshot_watch": [], "most_likely": [],
        "market_scan": {"stale": [], "arbs": [], "middles": [], "low_holds": [],
                        "longshots": []},
        "counts": {"props_analyzed": 0, "recommended": 0},
        # THE BOARD'S OWN FURNITURE, ON EVERY PATH. These lived inside
        # `if args.odds or args.cached_odds:` with the touchdown pull,
        # so a cycle that did not spend on odds — most of them, and
        # every early return — published a likelihood board with NO
        # trust line: no "picked on how likely it is", no "recorded, not
        # staked". That is precisely the confusion engine/boards was
        # written to end, and I had called it fixed for college.
        #
        # Neither depends on a price. `guide()` is a static description
        # of what each board IS, and `shelves()` groups whatever rows
        # exist — none, here, until the odds block fills them and
        # replaces this.
        "board_guide": _boards_guide(),
        "board_shelves": [],
    }

    # Team identity ships in the payload — 134 schools is exactly the list
    # that goes stale in a checked-in file.
    try:
        teams = cfbdata.parse_teams(cfbdata.fetch_teams())
    except DataUnavailable:
        teams = {}
    out["teams"] = teams
    lookup = cfbdata.team_lookup(teams)

    # THE ID MAP, WRITTEN DOWN AND APPLIED. History comes off the
    # sportsdataverse mirror keyed by ESPN's numeric team id; where that
    # backfill ran without this feed it keyed every school ``espn:61``,
    # and four seasons of measured player usage sat next to a board that
    # keys the same school ``UGA`` and therefore could not see any of it.
    # This build has both halves. Persist them so later backfills key
    # correctly from the start, then repair what already landed.
    if teams:
        try:
            from engine import cfbteams as _cfbteams, ingest as _cfbingest
            from engine import db as _cfbdb
            # A school that lost its abbreviation to another (cfbdata.
            # parse_teams: "OSU" is Ohio State's, Newark is "espn:3161")
            # keeps its id key; only a real abbreviation re-keys history.
            ids = {str(meta.get("id") or ""): abbr
                   for abbr, meta in teams.items()
                   if meta.get("id") and not abbr.startswith("espn:")}
            _cfbteams.remember_ids(ids)
            # At most hourly, or at once when the map has grown
            # (ingest.remap_cfb_team_keys_paced); {} when it rested.
            fixed = _cfbingest.remap_cfb_team_keys_paced(_cfbdb.connect(), ids) or {
                "teams": 0, "unmapped": []}
            if fixed["teams"]:
                print(f"  CFB history: re-keyed {fixed['teams']} school(s) "
                      f"from ESPN ids to abbreviations — "
                      f"{fixed['games']:,} game row(s) and "
                      f"{fixed['player_logs']:,} player row(s) now join "
                      f"the board.")
            if fixed["unmapped"]:
                print(f"  CFB history: {len(fixed['unmapped'])} team id(s) "
                      f"not in the teams feed, still keyed by id "
                      f"(e.g. {', '.join(fixed['unmapped'][:3])})")
        except Exception as exc:                             # noqa: BLE001
            print(f"  CFB history re-key skipped: {exc}")
    _t = _clock.lap("history + team ratings", "teams + re-key", _t)

    try:
        confs = cfbdata.fetch_conferences()
        board = cfbdata.fetch_scoreboard(args.date)
        games = cfbdata.parse_scoreboard(board, confs)
        # WHAT THE FEED LISTED, BESIDE WHAT WE KEPT.
        #
        # `parse_scoreboard` drops any event whose two competitors do not
        # both carry an abbreviation, and it drops them silently. So an
        # empty `games` has two completely different causes: ESPN listed
        # nothing, or ESPN listed sixty games and every one was discarded
        # in that loop. Those need opposite fixes and the board recorded
        # neither, which is why 2026-08-29 — college football's opening
        # Saturday, when the page showed nothing — cannot be explained
        # from anything we still have.
        #
        # One integer, taken before the filter runs, settles it.
        listed = len(board.get("events") or [])
        if not listed:
            # LOOK AHEAD, THE WAY THE NFL BOARD ALWAYS HAS. Football is
            # not a daily sport: the NFL board builds a WEEK, so on the
            # Monday before Week 1 it shows sixteen games with Thursday
            # kickoffs — while this board, keyed to a single date,
            # showed "no games today" every Sunday-through-Thursday of
            # a running season. Asked on 2026-08-31, with Saturday's
            # full slate five days out and lines already posted: "NFL
            # is showing games and it doesn't even start for another
            # week, and yet CFB has started and isn't showing any."
            #
            # So an honestly blank date (listed == 0 — a parse failure
            # is a different problem and must keep saying so) advances
            # to the NEXT day the feed lists games, and the whole
            # pipeline — odds, touchdown pull, venues, journal — runs
            # on that slate. `args.date` moves WITH it so picks journal
            # under the date their games are actually played and settle
            # against the right results; `out["date"]` keeps the build
            # date, and `upcoming` says what the reader is looking at.
            # A day that cannot be fetched is skipped, not fatal: the
            # fallback is today's truthful empty board, never a claim.
            for ahead in range(1, LOOKAHEAD_DAYS + 1):
                nd = (day + datetime.timedelta(days=ahead)).isoformat()
                try:
                    nboard = cfbdata.fetch_scoreboard(nd)
                except DataUnavailable:
                    continue
                ngames = cfbdata.parse_scoreboard(nboard, confs)
                if not ngames:
                    continue
                board, games, listed = (nboard, ngames,
                                        len(nboard.get("events") or []))
                out["upcoming"] = {"date": nd, "days_ahead": ahead}
                args.date = nd
                print(f"CFB: nothing on {out['date']} — building the "
                      f"next slate, {nd} ({len(ngames)} game(s)).")
                break
    except DataUnavailable as exc:
        # KEEP THE LAST GOOD BOARD. This used to publish `out` — an empty
        # payload carrying the error as its note — which meant one 403 or
        # one timeout from ESPN replaced a full Saturday board with a
        # blank page, and left it blank until a later cycle happened to
        # succeed. A stale board is worse than a fresh one and far better
        # than no board; the masthead's stale bar already tells a reader
        # how old what they are looking at is.
        #
        # It is also the pattern the rest of the codebase already uses —
        # pm_build's "keeping last board" on the same exception — so CFB
        # was the outlier, not the precedent.
        #
        # Nothing is written at all in that case, deliberately: rewriting
        # the file would refresh `generated_at` and hide the very
        # staleness the reader needs to see, and republishing a public
        # copy through the gate would overwrite the unredacted full board
        # with the redacted one.
        if _has_board(args.out):
            print(f"CFB {args.date}: schedule unreachable — {exc}\n"
                  f"  Keeping the last board rather than publishing an "
                  f"empty one.")
            return
        out.update(status="unreachable", note=str(exc))
        _write(out, args.out)
        print(f"CFB {args.date}: schedule unreachable — {exc}\n"
              f"  No previous board to keep, so an empty one was published "
              f"with the reason on it.")
        return

    # Results keep the ratings honest; the surrounding boards give the
    # letdown / lookahead reads. Both are keyless and cached for a day.
    _t = _clock.lap("history + team ratings", "schedule", _t)
    history = cfbdata.load_range(_iso(day - datetime.timedelta(days=RESULT_WINDOW_DAYS)),
                                 _iso(day - datetime.timedelta(days=1)))
    _t = _clock.lap("history + team ratings", "results window", _t)
    # A LOCKED HISTORY TABLE COSTS THE REFRESH, NOT THE BOARD (2026-11-03).
    # These re-store results earlier builds and the settle pass already
    # stored — idempotent upserts — and on 3 November a writer elsewhere
    # holding the history file past every retry took the whole college
    # board down with them, build after build, from 07:56. Named, so a day
    # it happens reads differently from a quiet one; ended, so the build's
    # later writes start from a fresh transaction (an open one that has
    # read the file fails a write at once). Only a lock is excused.
    try:
        ingest_results(conn, [g for g in history if g["completed"]])
        ingest_results(conn, [g for g in games if g["completed"]])
    except sqlite3.OperationalError as exc:
        if not str(exc).startswith("database is locked"):
            raise
        conn.rollback()
        print(f"  ⚠️  CFB results not stored this build ({exc}) — the board "
              f"builds on the history already stored.")
    # …and each finished game's close, from the lines this build has been
    # recording all season (engine/lineledger.closes_into_games): the
    # published closes stop at last season, so 2026 read zero.
    _t = _clock.lap("history + team ratings", "store results", _t)
    try:
        from engine import lineledger as _ll
        _ll.closes_into_games(conn, "cfb", [g for g in history + games if g["completed"]])
    except Exception as exc:                                  # noqa: BLE001
        print(f"  cfb closes from the tape: skipped — {type(exc).__name__}: {exc}")
    _t = _clock.lap("history + team ratings", "closes from the tape", _t)
    upcoming = cfbdata.load_range(_iso(day + datetime.timedelta(days=1)),
                                  _iso(day + datetime.timedelta(days=NEIGHBOUR_DAYS)))
    prev, nxt = cfbcontext.neighbours(history, upcoming)
    _t = _clock.lap("history + team ratings", "upcoming + neighbours", _t)

    # THIS season, carried by LAST season until it can stand up — the same
    # `ratings_for_season` rule the NFL and MLB builds run, which this build
    # alone bypassed (CFB readiness audit, 2026-09-02). It read "this
    # season only" on the reasoning that six ingested seasons would rate a
    # team on players who have graduated, and that the recruiting prior
    # fills the gap. Two things were wrong with that in practice: the prior
    # is key-gated and worth 23% of the rating after one game, so 77% of a
    # Week-2 number was one result shrunk to a ninth of itself — every
    # team sat within a few points of zero, the model called LSU a 6-point
    # favourite the market had at 36.5, and the credibility guard refused
    # most of the slate; and §5's own preseason prior is "last year's
    # efficiency × returning production × talent", so last season IS part
    # of the spec. Replayed leak-free on 2023–2025 against closes: the
    # early-season (weeks 1–4) model-vs-close spread RMSE fell from 11.97
    # to 11.06 points and the early ROI at the close from −6.9% (638 bets)
    # to −3.1% (1,163) — still a losing number, stated as such; the pool
    # only lasts until the season averages four games a team, then this
    # season stands alone. The VARIANCE fit underneath uses every season it
    # can get: how far games land from a projection is a property of the
    # sport, not of one roster.
    #
    # And FCS results are OUT of an FBS team's rating once the teams feed
    # has said who is FBS: a non-FBS visitor carries an `espn:{id}` key
    # because it has no abbreviation, and a 70–0 buy game counted at full
    # weight was that team's whole rating for a fortnight. On a box where
    # the teams feed never answered every key is that fallback key, so the
    # exclusion is only asked for when the map actually loaded.
    _fallback = "espn:" if teams else None
    ratings, seasons_used = teamrates.ratings_for_season(
        conn, "cfb", season, shrink=8.0, exclude_prefix=_fallback)
    _t = _clock.lap("history + team ratings", "this season's ratings", _t)
    # …AND A SECOND MAP, FOR THE VARIANCE ONLY. `fit_from_history`
    # measures residuals around whatever ratings it is handed, and can
    # only use a game where BOTH teams are in the map — so passing the
    # current-season map meant that in week 1, with two teams rated, the
    # fit found no residuals at all, borrowed all three spreads from the
    # prior, and reported fitted=False. That flag is what
    # `engine.probation` reads: the whole college board would have sat
    # unstaked through the opening weeks with 3,132 measured games in the
    # table. The comment above always said the variance fit "uses every
    # season it can get"; until this map existed it did not.
    #
    # The two maps are not interchangeable. The board projects with the
    # current season because rosters turn over; the variance is a
    # property of the sport and wants every game there is.
    all_seasons = teamrates.compute_team_ratings(conn, "cfb", shrink=8.0,
                                                 exclude_prefix=_fallback)
    _t = _clock.lap("history + team ratings", "every season's ratings", _t)
    fit = cfbratings.fit_from_history(conn, all_seasons or ratings)
    _clock.lap("history + team ratings", "rating fit", _t)
    _clock.mark("history + team ratings")
    # …and this stage's parts (engine/stageclock.lap): 12 seconds at 07:51 on
    # 9 November across two rating solves, the fit, talent, the QB read, the
    # weather and the lines.
    _t = _ptime.monotonic()
    # OPPONENT-ADJUSTED, since 2026-09-02 (Ethan, on the audit's third Ask:
    # "whatever u think"). §5 calls opponent adjustment "everything" in a
    # sport where a Sun Belt schedule and an SEC schedule are not
    # comparable numbers, and the plain rating above averages a team's
    # own margins as if they were. `teamrates.compute_adjusted_ratings`
    # solves offense and defence jointly with the opponent taken out, at
    # the same shrink, with the home field the fit above just solved.
    # Replayed leak-free on 2023–2025 against closes, same gates, same
    # dates: model-vs-close spread RMSE 8.23 → 7.62 points (weeks 1–4:
    # 11.06 → 9.86), ROI at the close −4.1% → −2.7% on ~1,300 bets, max
    # drawdown 81u → 66u. Not a profitable model — a less wrong one; the
    # plain map is kept for the first variance pass because the home
    # field has to be solved before the adjustment can use it, and the
    # variance is then re-fitted around the projection actually priced.
    ratings, seasons_used = teamrates.adjusted_ratings_for_season(
        conn, "cfb", season, shrink=8.0, exclude_prefix=_fallback,
        home_field=fit.home_field)
    _t = _clock.lap("opponent-adjusted ratings + game lines", "this season adjusted", _t)
    all_seasons_adj = teamrates.compute_adjusted_ratings(
        conn, "cfb", shrink=8.0, exclude_prefix=_fallback,
        home_field=fit.home_field)
    _t = _clock.lap("opponent-adjusted ratings + game lines", "every season adjusted", _t)
    fit = cfbratings.fit_from_history(conn, all_seasons_adj or all_seasons
                                      or ratings)
    cfbratings.install(fit)
    _t = _clock.lap("opponent-adjusted ratings + game lines", "rating fit", _t)

    # §5/§6 — the preseason prior, built from high-school recruiting. In
    # September a team's own results are two games against opponents nobody
    # has measured either; without this the model quietly asserts that an
    # unproven Alabama and an unproven Kent State are both average.
    talent_report = attach_talent(conn, ratings, season, lookup)
    ratings = talent_report.pop("ratings")
    out["talent"] = talent_report
    _t = _clock.lap("opponent-adjusted ratings + game lines", "talent", _t)

    store = cfbstatus.load_store()
    games = [cfbstatus.annotate_game(g, store) for g in games]
    # THE LIKELY STARTER, READ OFF THE DATA, where nobody confirmed one by
    # hand (engine/cfb/qbchange.read_game): the passing logs and ESPN's
    # injury board. Shown on the card; the conditional hold is unchanged.
    try:
        from engine.cfb import qbchange as _cqb_read
        from engine.sources.injuries import load_cfb_injuries as _early_inj
        try:
            _inj_for_read = _early_inj(games, lookup)
        except Exception:                                    # noqa: BLE001
            _inj_for_read = []
        _qb_logs = _cqb_read.passers(conn, season, {t for g in games for t in (g.get("home"), g.get("away"))})
        games = [_cqb_read.read_game(g, _qb_logs, _inj_for_read) for g in games]
        # …and where the read is firm, it confirms the side (Ethan's yes,
        # 2026-09-26): the game's bets are graded, not conditional.
        games = [_cqb_read.apply_read(g) for g in games]
        print(f"  QB read: {sum(1 for g in games if g.get('qb_read'))} of {len(games)} game(s) "
              f"named from the logs and the injury report; "
              f"{sum(1 for g in games if g.get('qb_confirmed'))} confirmed")
    except Exception as _qrx:                                 # noqa: BLE001
        print(f"  ⚠️  QB read skipped: {_qrx}")

    _t = _clock.lap("opponent-adjusted ratings + game lines", "status + QB read", _t)
    # Kickoff weather, joined on the VENUE ESPN names (so neutral sites
    # read the right sky) with CFBD's coordinates and Open-Meteo's hourly
    # board. Degrades to nothing without the CFBD key or with either feed
    # down — a game that cannot be answered keeps weather_checked False
    # and the card keeps saying "weather not pulled".
    try:
        from engine.cfb import wx as _wx
        n_wx = _wx.attach(games, _wx.venue_index(_wx.fetch_venues()))
        outdoor = sum(1 for g in games if not g.get("indoor"))
        print(f"Weather: {n_wx} of {len(games)} game(s) stamped "
              f"({outdoor} outdoor)")
        # AND WRITTEN DOWN. Drawing it on a card is not keeping it: the
        # games table held 3,133 college games and no weather at all,
        # so the one question college totals have shown a slope on could
        # not be asked. Free — the forecast is in memory.
        try:
            n_stored = upsert_games(conn, cfbdata.weather_rows(games))
            if n_stored:
                print(f"  Weather stored: {n_stored} game row(s) — the "
                      f"forecast the total was priced under.")
        except Exception as _exc:                        # noqa: BLE001
            print(f"  ⚠️  Weather not stored: {_exc}")
    except Exception as exc:                              # noqa: BLE001
        print(f"Weather: skipped — {type(exc).__name__}: {exc}")
    _t = _clock.lap("opponent-adjusted ratings + game lines", "weather", _t)

    out["games"] = [{"home": g["home"], "away": g["away"],
                     "date": g.get("date") or args.date,
                     "kickoff": g.get("kickoff", ""),
                     "label": g.get("label", ""),
                     "home_conference": g.get("home_conference", ""),
                     "away_conference": g.get("away_conference", ""),
                     "home_rank": g.get("home_rank"),
                     "away_rank": g.get("away_rank"),
                     "attention_tier": attention_tier(g),
                     "qb_confirmed": g.get("qb_confirmed", False),
                     "qb_read": g.get("qb_read") or {},
                     "venue": g.get("venue", ""), "indoor": g.get("indoor", False),
                     # What the Weather page and the game card read; the
                     # park_name key is the shape every other league uses.
                     "weather": g.get("weather"),
                     "weather_checked": g.get("weather_checked", False),
                     "park_name": g.get("venue", ""),
                     "state": g.get("state", "scheduled"),
                     # The shape every other league's payload speaks. The
                     # Live tab keeps a game with live.state == "live" and
                     # reads its score off the same dict — CFB carried only
                     # the top-level state, so a Saturday in progress never
                     # appeared there at all. The scoreboard parser had the
                     # score and the clock the whole time.
                     "live": {"state": g.get("state", "scheduled"),
                              "home_score": g.get("home_score"),
                              "away_score": g.get("away_score"),
                              "period": g.get("detail", "")}}
                    for g in games]
    out["ratings"] = {"fitted": fit.fitted, "games": fit.games,
                      "seasons_used": seasons_used,
                      "fcs_excluded": bool(_fallback),
                      "method": "opponent-adjusted",
                      "margin_sd": fit.margin_sd, "total_sd": fit.total_sd,
                      "home_field": fit.home_field,
                      "scoring_baseline": fit.scoring_baseline,
                      "note": fit.note}
    # The offseason value. Overwritten from the slate result below, once
    # there is one — see the note there.
    out["probation"] = fit.probation
    out["tuning"] = {"calibrated": fit.fitted, "inherited_from": "",
                     "note": fit.note}
    out["qb"] = cfbstatus.summary(games)
    # Published, not merely printed: a log line is gone by the time
    # anyone asks, and the question this answers is always asked later.
    out["feed"] = {"listed": listed, "kept": len(games)}
    # How the slate was gathered: ESPN's FBS answer, and what each
    # conference's own board added to it when that answer was cut
    # (cfbdata.whole_slate; 7 November: 25 of a full Saturday).
    if isinstance(board, dict) and board.get("_asked"):
        out["feed"]["asked"] = board["_asked"]
    if listed and not games:
        print(f"CFB {args.date}: the feed listed {listed} game(s) and the "
              f"parser kept none of them — this is a PARSE failure, not an "
              f"empty schedule.")

    if not games:
        # "OFFSEASON" WAS AN INTERPRETATION ASSERTED AS A FACT, and on
        # 2026-08-30 it was the wrong one: the board read `status:
        # "offseason"` with a note saying the engine "goes live with the
        # schedule", the day AFTER the college season opened.
        #
        # An empty fetch has more than one cause. There may genuinely be
        # no FBS games on this date — a Tuesday in June, or a Sunday in
        # September. The date may fall inside a running season on a quiet
        # day. Or the feed may have answered with nothing. Only the first
        # is the offseason, and the difference is exactly what a reader
        # seeing an empty board needs.
        #
        # The build can tell them apart from data it already pays for:
        # every successful build fetches RESULT_WINDOW_DAYS of history,
        # so those days are in the same 24-hour cache this reads.
        if listed:
            # The schedule was not empty; we discarded all of it. Saying
            # "no games today" here would be the board reporting the
            # league's state when what failed was our own parser.
            out.update(status="feed unreadable",
                       note=f"The schedule feed listed {listed} game(s) for "
                            f"this date and none could be read — every one "
                            f"was missing a team the parser could identify. "
                            f"This is a fault on our side, not an empty "
                            f"slate, and it is being looked at.")
            _write(out, args.out)
            print(f"CFB {args.date}: {listed} listed, 0 readable. "
                  f"Wrote {args.out}")
            return
        recent = _recent_games(day, lookup)
        if recent is None:
            # We could not look. Neither "offseason" nor "quiet day" is
            # a claim we have earned.
            out.update(status="schedule unknown",
                       note="No games came back for this date, and the "
                            "ten-day lookback that would say whether the "
                            "season is running could not be fetched "
                            "either. This is not a claim that there is no "
                            "football — it is that we cannot currently "
                            "tell, and would rather say so.")
            _write(out, args.out)
            print(f"CFB {args.date}: 0 games and no lookback — schedule "
                  f"unknown. Wrote {args.out}")
            return
        if recent:
            last = max(g.get("date", "")[:10] for g in recent)
            out.update(status="no games today",
                       note=f"No FBS games on this date, but the season is "
                            f"running — {len(recent)} game{'' if len(recent) == 1 else 's'} in the last "
                            f"{NEARBY_DAYS} days, most recently {last}. This "
                            f"is a quiet date, not the offseason.")
            _write(out, args.out)
            print(f"CFB {args.date}: no games today (season running, last "
                  f"{last}). Wrote {args.out}")
            # THE RACE ON A QUIET DAY TOO (2026-11-03): selection Sunday
            # has no game, and a title game that ends after midnight leaves
            # the next day empty — the bracket must still take both in.
            # The ratings are this build's own, made above.
            try:
                from engine import cfprace as _race
                print(f"  {_race.publish(ratings, fit, day, teams=teams, out_path=str(Path(args.out).with_name('cfp_race.json')))}")
            except Exception as _rx:                          # noqa: BLE001
                print(f"  ⚠️  playoff race skipped: {type(_rx).__name__}: {_rx}")
            return
        out.update(status="offseason",
                   note="No FBS games on this date, and none in the last "
                        f"{NEARBY_DAYS} days either. The engine (attention "
                        "tiers, the two refusals, the 0–100 grade and the "
                        "slate caps) is built and tested — it goes live with "
                        "the schedule.")
        _write(out, args.out)
        print(f"CFB {args.date}: no games, none nearby. Wrote {args.out}")
        return

    priced, odds_note = ({}, "no odds requested — engine ran with no "
                             "bettable prices")
    if args.odds or args.cached_odds or args.lines_odds:
        # TWO PULLS, TWO PRICES, AND THEY USED TO SHARE ONE PERMISSION.
        #
        # This one is the cheap half: full-game markets for the ENTIRE
        # board in a single request, three credits however many games are
        # on it. The player-quote pull below is the dear half — one call
        # per game, five markets each, sixty credits for a twelve-game
        # queue — and `CFB_ODDS_COST` authorises the SUM of the two.
        #
        # So a budget that could not carry the player pull did not buy the
        # game lines either, and college published a board with no
        # moneyline, no spread, no total, and therefore no game bets and
        # nothing on Best Bets. Ethan, 2026-09-03: "we still do not show
        # any cfb props or best bets or anything and there is games
        # today." The two halves are separately authorised now, and
        # --lines-odds is the launcher saying it could afford this one.
        priced, odds_note = attach_odds(
            games, lookup,
            cache_only=args.cached_odds and not (args.odds or args.lines_odds))
    for gd, g in zip(out["games"], games):
        lines = priced.get(g["game_id"]) or {}
        gd["spread"] = (lines.get("spread") or [None])[0]
        gd["total"] = (lines.get("total") or [None])[0]
        # THE MONEYLINES TOO (step ADU, 2026-11-24), as the NFL's, the NBA's and hockey's boards carry them. Read here
        # and priced into the game bets, they never reached the game: every college game page's market grid read
        # "ML — / —", and engine/lineopen keeps a game's opening and closing lines only when both sides are priced, so
        # college football had no line moves, no "moved against the money" note and no close for its game bets.
        _ml = lines.get("moneyline") or (None, None)
        gd["home_ml"], gd["away_ml"] = (_ml[0] or None), (_ml[1] or None)
        gd["price_age_s"], gd["price_stale"] = lines.get("price_age_s"), bool(lines.get("price_stale"))
    # A STARTED GAME'S PREGAME LINE, back off the tape (`lines_at_kickoff`).
    _kept = lines_at_kickoff(out["games"])
    if _kept:
        print(f"  {_kept} game(s) under way kept at their last pregame line")
    _clock.lap("opponent-adjusted ratings + game lines", "games + lines", _t)

    _clock.mark("opponent-adjusted ratings + game lines")
    # KEEP THE LINES THIS BOARD ALREADY PAID FOR. Free — the prices are in
    # memory — and it is the closing number the spread/total/moneyline
    # model is graded on later. NFL and MLB have done this on every build
    # (engine/lineledger); CFB never did, so its game bets settled with no
    # close and no CLV. The teams here are OUR abbreviations already
    # (resolve_team ran in attach_odds), so these rows join to the journal
    # without the harvest's name map being involved at all.
    if priced:
        try:
            from engine import lineledger, db as _lhdb
            _rows = []
            for g in games:
                e = priced.get(g["game_id"]) or {}
                if not e:
                    continue
                row = {"home": g["home"], "away": g["away"],
                       "date": str(g.get("date") or args.date)[:10]}
                if e.get("spread"):
                    row["spread"], row["spread_home_odds"], \
                        row["spread_away_odds"] = e["spread"]
                if e.get("total"):
                    row["total"], row["total_over_odds"], \
                        row["total_under_odds"] = e["total"]
                if e.get("moneyline"):
                    row["home_ml"], row["away_ml"] = e["moneyline"]
                # The sharp book's own pair, parsed by `_sharp_for` on the
                # same payload and until now used only to price a soft
                # number against. Storing it is what lets the college tape
                # be read back as two series (engine/lineledger.SHARP_BOOK).
                sh = e.get("sharp") or {}
                if sh.get("spread"):
                    row["sharp_spread"], row["sharp_spread_home_odds"], \
                        row["sharp_spread_away_odds"] = sh["spread"]
                if sh.get("total"):
                    row["sharp_total"], row["sharp_total_over_odds"], \
                        row["sharp_total_under_odds"] = sh["total"]
                if sh.get("moneyline"):
                    row["sharp_home_ml"], row["sharp_away_ml"] = sh["moneyline"]
                _rows.append(row)
            _lc = _lhdb.connect()
            # The shared note, not a per-sport sentence: CFB was the only
            # build that printed anything here, and it still could not say
            # whether the SHARP pair had landed — which is the only number
            # the anchor measurement needs (engine/lineledger.record_note).
            print(lineledger.record_note(_lc, "cfb", _rows))
            _lc.close()
        except Exception as _exc:                            # noqa: BLE001
            print(f"  ⚠️  CFB line ledger skipped: {_exc}")

    # Live win-probability track — the wiring every other league carries
    # ("we should be showing that for ALL live games"). CFB waited on one
    # thing: the other builds hand `pull_and_record` a hand-written
    # {feed name -> abbr} table, and 134 schools is exactly the list that
    # goes stale in a checked-in file. So the feed's names resolve through
    # the same runtime lookup the odds attach already trusts. The pull is
    # behind the paid-odds flag AND a live game (the budget discipline
    # test_live_line_chart pins for MLB); the attach is unconditional —
    # the history is on disk and drawing it is free.
    try:
        from engine import livelines as _ll

        class _FeedNames:
            """dict-shaped adapter: livelines calls .get(feed_name)."""

            def __init__(self, lk):
                self._lk = lk

            def get(self, name, default=None):
                return cfbdata.resolve_team(name or "", self._lk) or default

        _live_games = [gd for gd in out["games"]
                       if (gd.get("live") or {}).get("state") == "live"]
        if _live_games and args.odds:
            _n, _note = _ll.pull_and_record("cfb", _FeedNames(lookup))
            if _n:
                print(f"  Live line: {_note}")
        _midnight = datetime.datetime.now().replace(
            hour=0, minute=0, second=0, microsecond=0).timestamp()
        _tracked = _ll.attach(out["games"], "cfb", since=_midnight)
        if _tracked:
            print(f"  Live line: charting {_tracked} game(s)")
    except Exception as _exc:                                 # noqa: BLE001
        print(f"  ⚠️  live line tracking unavailable: {_exc}")

    # WHY A PRICED GAME PRODUCED NO MARKET, counted. `build_plays`
    # refuses before the model runs — no lines, or a side with no team
    # rating — and both refusals were invisible: the game never reaches
    # a gate, so it never lands in the pass list or `gate_census`, and
    # the log line reads the same as a slate the model priced and turned
    # down. Opposite diagnoses, one sentence.
    game_census: dict = {}
    # SHARP FIRST, MODEL SECOND — see `engine.cfb.pipeline.
    # CFB_MODEL_GAME_RECOMMENDATIONS` for the measurement. Where the
    # sharp book quoted a market, its disagreement with the soft book is
    # the card; the model prices everything else, as information.
    sharp_bets = sharp_game_bets(games, priced, ratings, fit)
    plays = build_plays(games, priced, ratings, fit, prev, nxt,
                        census=game_census, skip=_taken_by_sharp(sharp_bets))
    # Published as its own key rather than folded into `gate_census`,
    # which counts what the MODEL refused. These are games the model was
    # never asked about, and merging the two would let a slate with no
    # ratings read as a slate with no edges.
    out["game_census"] = game_census
    by_id = {g["game_id"]: g for g in games}
    result = run_cfb_slate(plays, meta={
        "games": len(games), "priced": len(priced), "odds": odds_note,
        "ratings": out["ratings"], "qb": out["qb"]})
    # PROBATION IS NOW A FACT ABOUT THE STAKES, not a banner beside them.
    # `run_cfb_slate` zeroes every size when the variance is a prior, so
    # this key and the board finally agree with each other — it is read
    # off the slate result rather than off `fit` precisely so the two can
    # never drift apart again.
    out["probation"] = bool(result.get("probation", fit.probation))
    # THE MEASUREMENT, ON THE BOARD RATHER THAN ONLY ON THE CARDS. With
    # college football's spread and moneyline shrinks measured at zero
    # there are Saturdays with NO game bets at all, and a note that only
    # rides on a card has nothing to ride on. Without this the page falls
    # through to "waiting on real sportsbook prices", which is false when
    # the prices are there and the model simply turned the card down.
    try:
        from engine.gamecal import board_notes
        out["line_calibration"] = board_notes("cfb")
    except Exception:                                        # noqa: BLE001
        out["line_calibration"] = {}
    out["probation_reasons"] = result.get("probation_reasons") or []
    out["advisories"] = result.get("advisories") or []

    # Match each verdict back to the play that produced it, so the shared
    # card keeps the pricing reasons the model actually used.
    play_by_key = {(p["market"], p["game"]["game_id"], p["selection"]): p
                   for p in plays}

    def _shared(card):
        p = play_by_key.get((card["market"], card["game_id"], card["selection"]))
        g = by_id.get(card["game_id"])
        return to_game_bet(card, p or {}, g) if p and g else None

    bets = [b for b in (_shared(c) for c in result["plays"]) if b]
    conditionals = [b for b in (_shared(c) for c in result["holds"]) if b]
    # AND THE REFUSALS, which is what `game_bets` has meant everywhere
    # else in this codebase since the day it was written. `_game_bets` in
    # engine/pipeline (NFL) and engine/mlb/pipeline both append EVERY
    # priced market and let `recommended` be a field on the row —
    # nfl_build's own log line prints "64 bet(s) → 13 recommended". The
    # front end agrees: `passesGameBet` in web/js/app.js filters
    # `grade !== "Pass"` at render time, which is only meaningful if Pass
    # rows are expected to be in the payload. College was the one
    # producer that shipped the survivors instead, and three things broke
    # because of it:
    #
    #   * `engine.cfb.model` says a Group of Five game is "priced, SHOWN
    #     with its number and its edge, never a play". The decision
    #     (Ethan, 2026-09-02) was about whether the money follows; the
    #     gate is the first return in `evaluate_play`, so shipping only
    #     survivors turned a rule about MONEY into a rule about
    #     VISIBILITY and the games vanished off every surface.
    #   * `likely.from_game_bet` reads this key and nothing else, so
    #     college moneylines — the best-ranked game market in the system
    #     at 0.752 AUC — could never reach the Most Likely board on a
    #     slate where the edge board published nothing. A ranking board
    #     was being emptied by an EDGE verdict, which is not what it
    #     ranks on. Reproduced on a synthetic nine-game Group of Five
    #     card built through this same chain: 0 game rows before, 20
    #     after, the moneylines ranked and the rest labelled leans.
    #   * `pricedButQuiet()` in web/js/app.js opens with
    #     `const priced = (d.game_bets || []).length; if (!priced)
    #     return null;`, so the one branch written to say "the card is
    #     priced and the model turned it all down" was dead on exactly
    #     the board it exists for, and the page fell through to "waiting
    #     on real sportsbook prices" — false on a night with 9 of 11
    #     games priced. It asks `filter(passesGameBet).length` next,
    #     which is the question it actually wants and which still works.
    #
    # Unstaked and unrecommended by construction: a pass never carried a
    # `stake_fraction`, and `to_game_bet` now reads `recommended` off the
    # verdict rather than off `not conditional`.
    refused = [b for b in (_shared(c) for c in result["pass_list"]) if b]
    # THE POLICY, APPLIED. Every card above was priced from the ratings
    # alone; under `CFB_MODEL_GAME_RECOMMENDATIONS` they are shown and
    # never staked. The verdict's grade stays on `cfb_grade`.
    from engine.cfb.pipeline import (CFB_MODEL_GAME_RECOMMENDATIONS,
                                     demote_model_card)
    if not CFB_MODEL_GAME_RECOMMENDATIONS:
        for _card in bets + conditionals + refused:
            demote_model_card(_card)
    # Conditionals ride on the same board, flagged and unstaked, because a
    # separate page for them is a page nobody opens.
    out["game_bets"] = sharp_bets + bets + conditionals + refused
    # THE CHART EVERY ONE OF THOSE BETS OPENS ONTO. Same gap the NFL's
    # games-only fallback had (fixed 2026-08-26, Ethan: "on nfl im not
    # able to click on the game props and it show me the bar graph"):
    # a game bet's history is its team's last results, and without
    # `team_recent` in the payload every CFB spread and total opened a
    # page whose centrepiece said "No recent results for this team yet".
    #
    # TWO SEASONS, deliberately. `recent_games` defaults to the season
    # the date falls in, which is right in November and wrong on the
    # opening Saturday — week one would chart nothing at all. The NFL's
    # board effectively spans seasons already (its periods are week
    # numbers, so the date filter never bites), and a reader looking at
    # the same kind of card in two leagues should not get last season's
    # form in one and an empty panel in the other. Empty until the
    # results are ingested either way: `cfb_build.py --backfill` is what
    # fills the prior season.
    try:
        from engine.db import connect as _tl_connect
        from engine.seasons import season_of as _season_of
        # ALIASED AWAY FROM `_recent_games`, which is a MODULE-LEVEL
        # function this same `main()` calls 175 lines above. Python binds
        # a name for the WHOLE function body wherever it is assigned, and
        # an `import ... as` is an assignment — so this line made every
        # earlier reference an unbound local and `main()` died with
        # `UnboundLocalError: cannot access local variable
        # '_recent_games'` on every cycle it reached the no-games branch.
        #
        # That is why the college board was frozen: not a feed, not a
        # timeout, not the offseason logic. The build crashed before it
        # could write, so the file kept its last good payload and the
        # status word on it aged into a fossil.
        from engine.teamlogs import recent_games as _tl_recent_games
        _season = _season_of("cfb", args.date)
        _tlc = _tl_connect()
        out["team_recent"] = _tl_recent_games(
            _tlc, "cfb",
            {t for g in out["games"] for t in (g.get("home"), g.get("away")) if t},
            before=args.date, seasons=[_season - 1, _season])
        _tlc.close()
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  team logs skipped: {exc}")
    # THE ROWS ARE GONE FROM HERE, and what is left is the arithmetic.
    #
    # `pass_list` was a 20-row copy of the refusals and `near_misses` the
    # top three of them, published since before either could be drawn:
    # nothing in web/js/app.js has ever read `d.cfb` at all. They were
    # duplication with no reader, and duplication of the one thing this
    # payload has to be careful with — `gate.PAID_KEYS` names both, and
    # both shipped through the paywall in full because `redact` only
    # walked the top level. Fixing the stripper was the urgent half;
    # deleting the second copy is the half that stops it happening again.
    #
    # Nothing is lost. Every refusal now rides in `game_bets` with its
    # price, its edge, the bar it missed and the gate's own sentence
    # (`to_game_bet`), which is a superset of what was trimmed to 20
    # here — and the page computes the near-miss list from those rows
    # (`nearestMisses`), so §11's "closest misses" is finally drawn
    # rather than merely published.
    #
    # The counts stay. They are cheap, they carry no priced row, and
    # `counts` is what tells a reader whether a market was refused or
    # never built at all — the one question this board could not answer
    # about itself on 2026-09-03.
    out["cfb"] = {
        "no_qualifying": result["no_qualifying"],
        "exposure": result["exposure"],
        "counts": result["counts"],
        "by_tier": result["by_tier"],
    }

    _clock.mark("game bets")
    # THE PLAYER BOARD (Ethan, twice on 2026-09-02: "make sure everything
    # I'm telling you to do for NFL is also being implemented for college
    # football because I'm still not seeing any props for college
    # football"). College had four seasons of ingested player production
    # and no way to turn it into a prop, so `recommendations` was a
    # literal `[]` from the top of this function to the journal at the
    # bottom — the Best Bets page, the every-market box and the Most
    # Likely shelves all read that key and all had nothing to read.
    #
    # THROUGH THE SAME EVALUATION THE NFL USES, not a college copy of it.
    # `pipeline.price_props` is the shared step; `engine.cfb.props` only
    # supplies the slate. That is what stops the two boards drifting into
    # different arithmetic about the same kind of bet, and it is why the
    # front end needs no college branch to render these rows.
    #
    # WITHOUT ODDS THEY ARE ANALYSIS, NOT BETS. Every prop carries a
    # proxy line until a book price replaces it, and `evaluate_prop`
    # refuses to call a proxy-priced row a market at all (`has_market`),
    # which the ledger's own skip rule and the likelihood board's gate
    # both check. So this runs on every cycle — it costs nothing but the
    # database — and produces a board that says how many players it
    # looked at rather than a page that says college has no players.
    prop_census: dict = {}
    # ONE PULL FOR BOTH PLAYER BOARDS. Anytime TD (the long-shot board)
    # and the four yardage markets (this one) come back in a single
    # event call per game — the meter bills per market, so two requests
    # for the same event cost exactly what one asking for both costs,
    # and one request cannot disagree with itself about a game.
    td_quotes: dict = {}
    prop_lines: dict = {}
    sharp_prop_lines: dict = {}          # the sharp book's pairs, apart
    alt_prop_lines: dict = {}            # the alternate ladders, apart
    alt_sharp_prop_lines: dict = {}      # …and the sharp book's rungs
    quotes_note = ("no odds pulled on this cycle — player prices are "
                   "metered per event, so they arrive on the cycles that "
                   "can afford them rather than every minute")
    quotes_age = None
    first_td_quotes: dict = {}           # the first-touchdown market, apart
    if args.odds or args.cached_odds or args.lines_odds:
        try:
            # NOT bought by --lines-odds. Player markets are event-scoped
            # and cost five credits a game; the cheap tier exists because
            # it does not buy them. Cached quotes still attach — the last
            # paid pull's prices are better than none.
            td_quotes, prop_lines, quotes_note, quotes_age = \
                attach_player_quotes(games, priced, cache_only=not args.odds,
                                     sharp=sharp_prop_lines,
                                     alt=alt_prop_lines,
                                     alt_sharp=alt_sharp_prop_lines,
                                     until=args.price_until,
                                     first_td=first_td_quotes)
            print(f"  {quotes_note}")
            # Who the books pulled rides on the board's own game rows, where
            # the scan and the matchup picks read it.
            _pulled_n = 0
            for _g, _gd in zip(games, out["games"]):
                if _g.get("pulled_players"):
                    _gd["pulled_players"] = list(_g["pulled_players"])
                    _pulled_n += len(_g["pulled_players"])
            if _pulled_n:
                print(f"  Pulled by every book before kickoff: {_pulled_n} player(s)")
        except Exception as _qexc:                           # noqa: BLE001
            quotes_note = f"player quotes unavailable: {_qexc}"
            print(f"  ⚠️  {quotes_note}")

    _clock.mark("player slate + quotes")
    # …AND THE PARTS OF THE PRICING STAGE (engine/stageclock.lap): "injuries
    # + lineup + prop pricing" ran 40 of the 110 seconds of the build at 07:51
    # on 9 November with nothing on the heartbeat to say which of its six
    # steps took them.
    _t = _ptime.monotonic()
    # WHO IS HURT, from ESPN's college injury board — the feed the Injuries
    # page already draws, which this build never read (Ethan, 2026-09-26:
    # college "locked in" like the NFL). It reaches the same places the
    # NFL's does: the rules engine's health check holds a listed player's
    # props, his scorer rows carry the status the Most Likely board holds
    # on, and the matchup scan gives a ruled-out player no read and says
    # what his absence opens. A feed that fails is a line, never a board.
    _cfb_inj: list = []
    _cfb_status: dict = {}
    try:
        from engine.sources.injuries import load_cfb_injuries, status_by_player
        _avail_note: dict = {}
        _cfb_inj = load_cfb_injuries(out.get("games") or [], lookup, note=_avail_note)
        _cfb_status = status_by_player(_cfb_inj)
        print(f"  Injuries: {len(_cfb_inj)} designation(s) on tonight's schools "
              f"({sum(1 for i in _cfb_inj if i.status in ('OUT', 'IR', 'DOUBTFUL'))} out or doubtful)")
        # THE SCHOOLS' OWN FILINGS (decision 20, step ADB): what each conference availability report changed.
        if _avail_note.get("schools"):
            print(f"  Availability reports: {_avail_note['schools']} school(s) filed — "
                  f"{_avail_note['added']} added, {_avail_note['changed']} changed, "
                  f"{len(_avail_note['cleared'])} cleared to play, {_avail_note['dropped']} stale tag(s) dropped"
                  + ("" if _avail_note.get("espn_read") else " (ESPN's board unread)"))
        out["availability_reports"] = {k: _avail_note.get(k) for k in ("schools", "added", "changed", "dropped")} | {
            "cleared": [{"team": t, "player": n, "was": w} for t, n, w in _avail_note.get("cleared") or []]}
        # WHOSE GAME-DAY REPORT IS IN (step ADF): a game between two schools that file posts its picks and parlays
        # once both schools' game-day reports are in (engine/gameparlays.post_due), as an NFL game waits for its
        # inactives; a school that files nothing owes nothing, and its game posts as before.
        from engine.gameparlays import AVAILABILITY_DUE_KEY as _adk, AVAILABILITY_IN_KEY as _aik
        out[_adk] = list(_avail_note.get("due") or [])
        out[_aik] = list(_avail_note.get("final") or [])
        if out[_aik]:
            print(f"  Game-day availability reports in for: {', '.join(out[_aik])}")
    except Exception as _iexc:                               # noqa: BLE001
        print(f"  ⚠️  college injuries unavailable: {_iexc}")
    _t = _clock.lap("injuries + lineup + prop pricing", "injuries", _t)

    try:
        from engine.cfb import props as _cfbprops
        from engine.pipeline import price_props as _price_props
        from engine.seasons import season_of as _prop_season_of
        _prop_games = [{**g, "spread": gd.get("spread"),
                        "total": gd.get("total"), "live": gd.get("live")}
                       for g, gd in zip(games, out["games"])]
        _prop_slate = _cfbprops.build_slate(
            conn, _prop_games, args.date,
            _prop_season_of("cfb", args.date), census=prop_census)
        _t = _clock.lap("injuries + lineup + prop pricing", "slate", _t)
        # The book's number replaces the proxy wherever this pull bought
        # one. A prop with no line keeps its proxy, is analysed and
        # shown, and is never staked or journaled — `evaluate_prop`
        # reads the book name and refuses to call it a market.
        _matched, _total = _cfbprops.attach_lines(_prop_slate, prop_lines,
                                                  sharp=sharp_prop_lines,
                                                  alt=alt_prop_lines,
                                                  alt_sharp=alt_sharp_prop_lines,
                                                  record=bool(args.odds))
        prop_census["priced"] = _matched
        _t = _clock.lap("injuries + lineup + prop pricing", "book lines", _t)
        # EVERY BOOK'S NUMBER for the men with an open pick and the men on
        # an injury report, kept when it changes (engine/proptape): the line
        # chart with every book on it reads it back (engine/linebooks).
        from engine.proptape import note_for as _tape_note
        print(_tape_note("cfb", _prop_slate))
        for _pg in getattr(_prop_slate, "games", None) or []:
            _pg.injuries = [i for i in _cfb_inj if i.team in (_pg.home, _pg.away)]
        _t = _clock.lap("injuries + lineup + prop pricing", "prop tape", _t)
        # WHO PLAYS AROUND HIM, FOR COLLEGE (engine/cfb/lineup; Ethan,
        # 2026-10-10: "do the teammate-out and new QB stuff for college").
        # The depth order off college's logs, who is out (ESPN's board and
        # every book's pulled players), and the QB change from the passers
        # the books priced — on each game BEFORE pricing, so the
        # projection's lineup step applies college's own measured
        # multipliers (x1.00 until a fit saves them).
        _cfb_qb_ch = None
        _cfb_lineups = None
        try:
            from engine.cfb import lineup as _clu
            _lu = _clu.attach(conn, _prop_slate, games, _cfb_inj,
                              _prop_season_of("cfb", args.date), args.date)
            _cfb_qb_ch = _lu["qb_changes"]
            _cfb_lineups = _lu.get("lineups")
            print(f"  Lineup: {_lu['orders']} depth order(s), {_lu['outs']} ranked teammate(s) out, "
                  f"{len(_cfb_qb_ch)} QB change(s)"
                  + ("" if _clu.measured() else " — college not measured yet, nothing applied"))
            # WHO STEPS UP, FOR COLLEGE'S REPORTS (engine/stepup.for_cfb_team, step AEK): the season read the step
            # just made (kept, so this is the same read), on the board's working key, which is never published.
            from engine.stepup import CFB_GAMES_KEY as _su_key
            _su_teams = {t for _sg in getattr(_prop_slate, "games", None) or [] for t in (_sg.home, _sg.away)}
            if _su_teams:
                _su_players, _su_days = _clu.season_games(conn, _prop_season_of("cfb", args.date), _su_teams)
                out[_su_key] = {"players": _su_players, "team_days": _su_days}
                # WHO SITS OUT A BOWL (engine/cfb/bowls): the season's leaders no sportsbook has a price on. Said in the
                # report; no number moves.
                from engine.cfb import bowls as _bowls
                out[_bowls.KEY] = _bowls.reads(games, _su_players, _su_days,
                                               [g.get("priced_men") or [] for g in games], _cfb_inj)
                for _bt, _br in out[_bowls.KEY].items():
                    if _br["unpriced"]:
                        print(f"  Bowl: {_bt} has no price on " + ", ".join(r["player"] for r in _br["unpriced"]))
        except Exception as _lux:                            # noqa: BLE001
            print(f"  ⚠️  college lineup step skipped: {_lux}")
        _t = _clock.lap("injuries + lineup + prop pricing", "lineup", _t)
        out["recommendations"] = _price_props(_prop_slate, sport="cfb")
        _clock.lap("injuries + lineup + prop pricing", "pricing", _t)
        # IF THE STARTER PLAYS, AND IF HE SITS (engine/qbscenario, step ABS), college's own way: its usual
        # quarterback questionable or a game-time decision, his team priced both ways.
        try:
            from engine import qbscenario as _qs
            from engine.cfb import lineup as _clu2, qbchange as _cq2
            _pass = (_lu or {}).get("passers") or {} if "_lu" in locals() else {}
            _pq = (_lu or {}).get("priced_qbs") or {} if "_lu" in locals() else {}
            out["qb_scenarios"] = _qs.build(
                _prop_slate, _qs.cfb_starters(_pass), _cfb_inj,
                lambda inj: _cq2.changes(_pass, inj, _pq),
                lambda sub: _price_props(sub, sport="cfb"), sport="cfb") if _pass else []
            if out["qb_scenarios"]:
                from engine.sources.cfbdata import resolve_team as _rt
                _qs.attach_news(out["qb_scenarios"], "cfb", team_key=lambda name: _rt(name, lookup))
                print("  If-he-sits versions: " + "; ".join(f"{s['team']} {s['headline']}" for s in out["qb_scenarios"]))
        except Exception as _qsx:                            # noqa: BLE001
            print(f"  ⚠️  college's if-he-sits versions not built: {_qsx}")
        _clock.mark("injuries + lineup + prop pricing")
        # The inventions (engine/ideas): readings of this slate, written
        # to a private file the pick and game pages ask for.
        from engine import ideas as _ideas
        _ideas.attach("cfb", _prop_slate.props, out.get("games"), out, out=args.out)
        _clock.mark("ideas readings")
        # The readings whose held-out bar holds, on the Edge picks (engine/ideagate).
        try:
            from engine import ideagate as _gate
            _refused = _gate.edge(out, "cfb")
            if _refused:
                print(f"  Proven readings refused {_refused} Edge pick(s)")
        except Exception as _gexc:                                # noqa: BLE001
            print(f"  ⚠️  idea gates on Edge skipped: {_gexc}")
        if prop_census.get("candidates"):
            print(f"  Player props: {prop_census['props']} market(s) across "
                  f"{prop_census['candidates']} placed player(s), "
                  f"{_matched} with a real book line "
                  f"({prop_census['transfers']} found under a former school, "
                  f"{prop_census.get('gone', 0)} gone since last season, "
                  f"{prop_census['thin_history']} with too little history, "
                  f"{prop_census['below_volume']} below the volume floor; "
                  f"usage from {prop_census.get('usage_season')})")
            # The faces, and the two numbers that tell a dead feed from a
            # dead join. Printed only when props were built, because on a
            # board with no players it is noise.
            _faces = prop_census.get("headshots")
            if _faces is not None:
                print(f"  Headshots: {_faces} of {prop_census['props']} "
                      f"prop(s) carry one, from a roster pool of "
                      f"{prop_census.get('headshot_pool', 0)}")
        else:
            print("  Player props: no college player logs joined tonight's "
                  "teams — run `python3 ingest.py cfb --seasons 2022-2026`.")
    except Exception as _pexc:                               # noqa: BLE001
        # ON THE BOARD, NOT ONLY IN A LOG LINE NOBODY IS TAILING.
        #
        # This block fills the census and THEN prices, in that order, so a
        # raise in `price_props` leaves a census reporting hundreds of
        # markets and a `recommendations` list still holding the empty one
        # it was initialised with. From outside that is indistinguishable
        # from an honest "no edge anywhere tonight" — and it is not the
        # same fact at all. Measured on the droplet, 2026-09-03: 612
        # markets built, 70 carrying a real book line, and a Best Bets
        # page with nothing on it. Ethan: "there isnt even any best bets,
        # we should have best bets for cfb."
        #
        # The traceback's last frame rides along because "which line"
        # is the whole question and the message alone rarely answers it.
        import traceback as _tb
        _frames = _tb.extract_tb(_pexc.__traceback__)
        _where = ""
        if _frames:
            _f = _frames[-1]
            _where = f" at {Path(_f.filename).name}:{_f.lineno} in {_f.name}()"
        prop_census["error"] = f"{type(_pexc).__name__}: {_pexc}{_where}"
        print(f"  ⚠️  player props unavailable: {prop_census['error']}")
        _tb.print_exc()
    prop_census["quotes_note"] = quotes_note
    out["prop_census"] = prop_census
    # WHAT THE PULL COVERED, ON THE BOARD RATHER THAN IN THE LOG. The
    # shape NFL and MLB publish and the page already renders
    # (`oddsClockHTML`); college published none, so a Saturday the budget
    # could only half-buy read exactly like a Saturday the books had not
    # priced. Those are different facts and a reader is asking which.
    out["odds_status"] = {"at": out["generated_at"], "note": quotes_note,
                          "games_quoted": len(td_quotes),
                          "props_priced": prop_census.get("priced", 0)}
    # TWO CLOCKS, BECAUSE THERE ARE TWO PULLS — the same shape NFL
    # publishes as `lines_priced_at` and for the same reason, one level
    # down. `priced_at` (stamped further below from the budget state)
    # dates the last time college SPENT. This dates the stalest payload
    # any row on this board was actually built from, which is older
    # whenever the game fell outside the per-cycle cap.
    if quotes_age is not None:
        import time as _time
        out["odds_status"]["player_priced_at"] = round(_time.time() - quotes_age)

    # EVERY INGESTED MARKET FOR TONIGHT'S PLAYERS, the same key the NFL
    # and MLB boards publish for the Players page's market chips. Empty
    # on a box with no history database, which is a fresh clone.
    try:
        from engine import statlogs as _statlogs
        out["player_stats"] = _statlogs.for_board(
            out.get("recommendations") or [], "cfb")
    except Exception:                                        # noqa: BLE001
        out["player_stats"] = {}

    # THE TWO NUMBERS THE TILE NEEDS, named the way every other board
    # names them. `props_built` is how many the model projected from
    # history; `props_analyzed` is how many of those a book has actually
    # priced. The gap between them IS the diagnosis, and the page prints
    # it as one — "of 214 built from history — the rest have no book
    # price yet" — which is the honest answer to "why am I not seeing
    # any props for college football" on a cycle that has not bought
    # player odds. (The same shape `nba_build` publishes.)
    _built = list(out.get("recommendations") or [])
    out["counts"] = {"props_built": len(_built),
                     "props_analyzed": sum(1 for r in _built
                                           if r.get("has_market")),
                     # THE PROPS THIS BOARD RECOMMENDS, which is what
                     # every other sport puts under this key
                     # (`pipeline.run_slate` counts recommended PROPS).
                     # College had the game-bet count here, so the one
                     # number named the same thing on five boards meant
                     # something different on the sixth — and it read low
                     # the moment college gained props to recommend.
                     "recommended": sum(1 for r in _built
                                        if r.get("recommended")),
                     # The game bets keep their own name rather than
                     # borrowing that one. `published` from the college
                     # slate result says the same thing; this is the key
                     # the payload already spoke.
                     "game_bets": len(bets),
                     "conditional": len(conditionals),
                     # The GAME markets this board priced, which is what
                     # `props_analyzed` used to hold and what the CFB
                     # page's second tile used to relabel itself to
                     # show. Both numbers are real and they are
                     # different numbers; naming them separately is what
                     # lets the page stop special-casing college to tell
                     # them apart.
                     "markets_priced": len(plays),
                     # …AND HOW MANY GAMES THE ODDS FEED PRICED, which is
                     # a different number and the one that separates the
                     # two ways this board comes out empty. `build_plays`
                     # refuses before the model runs when a game has no
                     # lines or no ratings, so "9 priced, 0 markets" and
                     # "9 priced, 27 markets all refused" are opposite
                     # diagnoses — upstream data against a model verdict
                     # — and the log line prints the same sentence for
                     # both. Only this pair can tell them apart, and on
                     # 2026-09-03 neither was on the board.
                     "games_priced": len(priced),
                     **result["counts"]}

    _clock.mark("player board")
    # …AND THIS STAGE'S PARTS (engine/stageclock.lap): 18 seconds at 07:51 on
    # 9 November, eight steps, one number.
    _t = _ptime.monotonic()
    # THE LONG-SHOT BOARD (Ethan, 2026-08-25: "fix the odds range for
    # long shot picks for nfl and CFB"). Anytime-TD quotes for the best
    # games on the card, priced by engine/cfb/tds — implied totals, each
    # player's share of team volume, the script, the opponent's scoring
    # generosity and our own kickoff forecast. Only with odds in play:
    # a scorer market has no proxy price worth modelling against.
    if args.odds or args.cached_odds or args.lines_odds:
        try:
            # --lines-odds bought no scorer quotes, but the LAST paid pull's
            # are on disk and `attach_player_quotes` read them back. A board
            # that has them and does not draw them is the same silence this
            # tier exists to break.
            from engine.cfb import tds as _tds
            quotes, td_note = td_quotes, quotes_note
            rows, census, watch = _tds.build_cfb_td_longshots(
                conn, out["games"], quotes, season,
                qb_changes=_cfb_qb_ch, lineups=_cfb_lineups)
            # Each scorer carries his listing, as the NFL's do — the board
            # holds a listed player and the scenarios leave him out.
            from engine.sources.oddsapi import normalize_name as _nn
            for _r in list(rows or []) + list(watch or []):
                if isinstance(_r, dict) and not _r.get("injury_status"):
                    _st = _cfb_status.get((_r.get("team"), _nn(_r.get("player") or "")))
                    if _st:
                        _r["injury_status"] = _st
            _t = _clock.lap("long shots + Most Likely board", "touchdown board", _t)
            # A STARTING QUARTERBACK OUT, BENCHED OR BACK (engine/cfb/
            # qbchange): read off the college passing logs, ESPN's injury
            # board and the passer the books priced this week, and put on
            # every row of that team. Priced where college's own fit
            # adopted the case (the projection for props, the touchdown
            # board's lineup_step for scorers — those rows already carry
            # the card with what was applied, and stamp leaves them be);
            # shown, with the reason, everywhere else.
            try:
                from engine.cfb import qbchange as _cqb
                _teams = {t for g in out.get("games") or [] for t in (g.get("home"), g.get("away"))}
                _priced_qbs: dict = {}
                for _p in out.get("recommendations") or []:
                    if _p.get("market") == "pass_yds" and _p.get("has_market") and _p.get("player") \
                            and _p.get("player") not in _priced_qbs.setdefault(_p.get("team"), []):
                        _priced_qbs[_p.get("team")].append(_p["player"])
                # The change read before pricing (engine/cfb/lineup.attach),
                # tiered and priced; the old read only when that step failed.
                _qb_ch = (_cfb_qb_ch if _cfb_qb_ch is not None
                          else _cqb.changes(_cqb.passers(conn, season, _teams), _cfb_inj, _priced_qbs))
                _cqb.stamp(list(out.get("recommendations") or []) + list(rows or []) + list(watch or []), _qb_ch)
                # …and on the game cards, as the NFL's (pipeline: qb_cards).
                for _gd in out.get("games") or []:
                    _cards = [_cqb.card(_qb_ch[t]) for t in (_gd.get("home"), _gd.get("away")) if t in _qb_ch]
                    if _cards:
                        _gd["qb_cards"] = _cards
                if _qb_ch:
                    print(f"  QB changes: " + "; ".join(_cqb.card(c)["headline"] for c in _qb_ch.values()))
            except Exception as _qbx:                         # noqa: BLE001
                print(f"  ⚠️  college QB check skipped: {_qbx}")
            _t = _clock.lap("long shots + Most Likely board", "QB changes", _t)
            out["long_shots"] = rows
            # FIRST TOUCHDOWN IS COLLEGE'S LONG SHOTS (Ethan, 2026-10-31: "I
            # only want our long shot picks to be stuff like first basket
            # score for NBA or first touchdown score for NFL ... I guess only
            # college football, NFL, and NBA would have that right now").
            # engine/firsttd on college's own fit (tools/cfb_first_td_study.py):
            # each team's chance from the line, each player's share of his
            # team's carries, targets and touchdowns — never the book's
            # shortest price. The anytime scorers above still feed the
            # likelihood board and the scenarios; the Long Shots shelf, and
            # what it journals, is first-touchdown picks alone.
            try:
                from engine import firsttd as _ftd
                _ft_games = []
                for _g in games:
                    _sp = (priced.get(_g["game_id"]) or {}).get("spread")
                    _ft_games.append({"home": _g["home"], "away": _g["away"],
                                      "date": _g.get("date") or args.date,
                                      "kickoff": _g.get("kickoff", ""),
                                      "spread": _sp[0] if isinstance(_sp, (list, tuple)) and _sp else None})
                _ft = _ftd.board(first_td_quotes, _ft_games, sport="cfb", date=args.date,
                                 why=quotes_note)
                out["first_td"] = _ft
                out["long_shots"] = _ft["picks"]
                print(_ftd.report(_ft))
                # Their faces (engine/boardfaces), as the NFL's.
                from engine import boardfaces as _bfaces
                print(f"  First-TD faces: {_bfaces.fill(out, 'cfb', conn)} row(s) given a photo")
            except Exception as _ftx:                         # noqa: BLE001
                out["long_shots"] = []
                print(f"  ⚠️  first touchdown skipped: {_ftx}")
            _t = _clock.lap("long shots + Most Likely board", "first touchdown", _t)
            # The most-likely-scorers list — shown, never journaled. The
            # page's shelf is the top of the ranked menu; the board below
            # is offered the whole thing and applies its own bar first
            # (engine.cfb.tds.CFB_WATCH_LIMIT).
            out["longshot_watch"] = watch[:_tds.CFB_WATCH_LIMIT]
            # EVERY QUOTED SCORER, SLIM, as the NFL's (engine/pipeline
            # td_field_rows): each game's touchdown pairs read the whole
            # field, not the page's shelf (engine/gameparlays, 2026-11-14).
            try:
                from engine.pipeline import td_field_rows as _td_field_rows
                out["td_field"] = _td_field_rows(watch)
            except Exception:                                 # noqa: BLE001
                out["td_field"] = []
            # THE MAIN BOARD, ranked by likelihood rather than edge. The
            # college board prices touchdowns and nothing else, so this
            # is that one market ordered honestly — but it belongs on the
            # same page as the NFL's for the same reason, and a sport
            # that publishes an empty one would read as broken rather
            # than as narrow.
            # THE MATCHUP SCAN FIRST (engine/gamescan.attach_cfb): each FBS
            # game's units ranked from CFBD's advanced season table, the
            # mismatches, and a read on every player with a prop — before
            # the board since 2026-09-25, so a player it says could shine
            # gets his over there (likely.READ_SEATS; Ethan: "how do we
            # show ... breakout candidates but then don't have any most
            # likely bets for them?"). The read picks the side, never the
            # number; a failure is a line in the log, never a lost board.
            _cfb_leans: dict = {}
            _cfb_lean_report: dict = {}
            try:
                from engine import gamescan as _scan
                from engine.seasons import season_of as _scan_season_of
                try:
                    _cfb_use = _scan.cfb_usage(conn, _scan_season_of("cfb", args.date))
                except Exception:                            # noqa: BLE001
                    _cfb_use = {}
                # WHAT EACH DEFENCE GIVES UP TO EACH POSITION (engine/cfb/defense, kept until its rows change), said
                # on every read and in the report (step AHO; Ethan: "you're not going into specifics").
                _cfb_allowed = _cfb_allowed_now(conn, _scan_season_of("cfb", args.date), args.date)
                _scanned = _scan.attach_cfb(
                    out, _scan_season_of("cfb", args.date),
                    lambda school: cfbdata.resolve_team(school, lookup),
                    usage=_cfb_use, watch=watch, injuries=_cfb_inj, allowed=_cfb_allowed)
                _cfb_leans = _scan.leans_from_reads(out.get("scan_reads") or {})
                print(f"  Matchup scan: {_scanned} of {len(out.get('games') or [])} game(s), "
                      f"{len(_cfb_leans)} lean(s) for Most Likely.")
            except Exception as _sexc:                        # noqa: BLE001
                print(f"  ⚠️  matchup scan skipped: {_sexc}")
            # THE TAPE WHERE THAT SCAN HAS NONE (engine/cfb/scan, 2026-11-24; Ethan: "We want all the live pages to
            # match each other"). Every other league's game page opens its facts on a Matchup scan; on 24 November
            # no college game carried CFBD's. Each game it leaves bare gets the tale of the tape from our own box
            # scores — points, passing and rushing for and against, ranked among the FBS — drawn as the other
            # leagues' tapes are. It moves no number.
            try:
                from engine.cfb import scan as _cfbtape
                from engine.seasons import season_of as _tape_season_of
                _tape_prof = _cfbtape.profiles(conn, _tape_season_of("cfb", args.date), before=args.date)
                _taped = 0
                for _gd in out.get("games") or []:
                    if (_gd.get("scan") or {}).get("units") or not _gd.get("home") or not _gd.get("away"):
                        continue
                    _tp = _cfbtape.tape(_gd["home"], _gd["away"], _tape_prof, _gd)
                    if _tp:
                        _gd["cfb_tape"] = _tp
                        _taped += 1
                print(f"  Matchup tape: {_taped} game(s) from our own box scores "
                      f"({_tape_prof.get('n', 0)} FBS teams ranked).")
            except Exception as _tx:                          # noqa: BLE001
                print(f"  ⚠️  matchup tape skipped: {_tx}")
            # TEAM SHAPES, AS THE NFL'S GAME PAGE DRAWS THEM (engine/teamshape; step ADQ's radar): games between FBS
            # schools only, ranked among the FBS (engine/cfb/defense.fbs_teams), this season blended with last.
            try:
                from engine import teamshape as _tshape
                from engine.cfb.defense import fbs_teams as _shape_fbs
                from engine.seasons import season_of as _shape_season_of
                _shape_season = _shape_season_of("cfb", args.date)
                _shapes = _tshape.blended_shapes(conn, "cfb", _shape_season, members=_shape_fbs(conn, _shape_season))
                if _shapes:
                    out["team_shapes"] = _shapes
                    out["team_shapes_season"] = _shape_season
                    print(f"  Team shapes: {len(_shapes)} FBS team(s), {_shape_season} blended with {_shape_season - 1}.")
            except Exception as _shx:                         # noqa: BLE001
                print(f"  ⚠️  team shapes skipped: {_shx}")
            _t = _clock.lap("long shots + Most Likely board", "matchup scan", _t)
            from engine.likely import build as _likely
            from engine import boards as _boards
            # THE CENSUS TRAVELS WITH THE BOARD. College's whole
            # likelihood board is watch rows, so when it comes up short
            # the reason is a refusal count and nothing else — and until
            # `likely.admissible` existed there were no refusals to
            # count, because the bar was only applied on the prop path
            # college does not use.
            _ml_census: dict = {}
            _ml_kinds: dict = {}
            # THE GAME CARDS RIDE ALONG (Ethan, 2026-09-02: "we have no
            # money lines or spreads or totals"). `out["game_bets"]` is
            # already built above; `likely.from_game_bet` keeps the
            # markets college has been measured on — the moneyline ranks
            # at 0.752 over 2,729 replayed games; spreads and totals ride
            # as labelled leans — and refuses the conditionals, which are
            # holds and not picks.
            # THE PROP ROWS RIDE ALONG NOW. `likely.from_prop` gates
            # each one on `rankable(market, "cfb")` — college's own
            # measured AUC from `engine.rankfit`, never the NFL's
            # constants — and on `has_market`, so a proxy-priced row
            # cannot reach a shelf either. Passing them is therefore
            # safe before the measurement exists: the board shows what
            # it can defend and nothing else.
            # HOW MANY PLAYER ROWS COLLEGE SHOWS. `likely.LIMIT` is 40
            # across every player market a sport can rank; college can
            # rank exactly one — `anytime_td` at 0.675, every yardage
            # market unmeasured — so the board's player half IS the
            # scorer shelf, and its size is that shelf's own number
            # (CFB_WATCH_LIMIT, 20: the slate ratio, deliberately short
            # of 40 because at 0.675 the fortieth row is a much softer
            # claim than the third). The day a college prop market is
            # measured this stops being true, and the cap goes back to
            # the board's own — read, not assumed, so nobody has to
            # remember.
            from engine.cfb.props import MARKETS as _pm
            from engine.likely import LIMIT as _K_LIMIT, rankable as _rankable
            _unmeasured = [m for m in _pm if not _rankable(m, "cfb")]
            _player_limit = (_tds.CFB_WATCH_LIMIT
                             if len(_unmeasured) == len(_pm) else _K_LIMIT)
            # The rows the display caps drop go to the Pick of the Day
            # and nowhere else — popped by `potd.attach`.
            from engine import potd as _potd_keys
            out[_potd_keys.POOL_KEY] = _ml_cut = []
            # THE BOARD THIS BUILD REPLACES, for the hold
            # (likely.HOLD_MARGIN).
            from engine.likely import previous_board as _likely_prev
            _ml_turn: dict = {}
            # THE LIKELY LEGS THE −250 CAP KEEPS OFF, listed beside the
            # board and never picks (likely.past_cap_rows) — every sport's,
            # as the NFL's (Ethan, 2026-10-24: "put past cap on every sport").
            _ml_past_cap: list = []
            out["most_likely"] = _likely(out.get("recommendations") or [],
                                         rows, watch, sport="cfb",
                                         limit=_player_limit,
                                         census=_ml_census,
                                         game_bets=out.get("game_bets") or [],
                                         census_by_kind=_ml_kinds,
                                         cut=_ml_cut,
                                         # the BUILD date, which
                                         # `out["date"]` keeps while
                                         # `args.date` moves to the slate
                                         previous=_likely_prev(args.out, out.get("date")),
                                         turnover=_ml_turn,
                                         leans=_cfb_leans,
                                         lean_report=_cfb_lean_report,
                                         past_cap=_ml_past_cap)
            out["likely_past_cap"] = _ml_past_cap
            if out.get("scan_reads"):
                _scan.stamp_picks(out["scan_reads"], _cfb_lean_report, board=out["most_likely"])
            out["likely_turnover"] = _ml_turn
            _t = _clock.lap("long shots + Most Likely board", "most likely", _t)
            # THE NFL'S MATCHUP SHELVES, FOR COLLEGE (Ethan, 2026-09-26: "all
            # that work we have done for the past couple days has also been
            # done for college football"): the touchdown scenarios and every
            # game's matchup picks, from the same scan and the whole scorer
            # list — each journaled on paper below, and pooled into the one
            # Most Likely board.
            try:
                from engine.tdscenarios import build as _td_scen
                out["td_scenarios"] = _td_scen({"games": out.get("games") or [],
                                                "scan_reads": out.get("scan_reads") or {},
                                                "most_likely": out["most_likely"]})
            except Exception as _tsx:                        # noqa: BLE001
                print(f"  ⚠️  touchdown scenarios skipped: {_tsx}")
                out["td_scenarios"] = []
            try:
                from engine.matchpicks import build as _mp_build
                out["matchup_picks"] = _mp_build(out.get("games") or [], out.get("scan_reads") or {},
                                                 watch, out.get("recommendations") or [])
            except Exception as _mpx:                        # noqa: BLE001
                print(f"  ⚠️  matchup picks skipped: {_mpx}")
                out["matchup_picks"] = []
            print(f"  Touchdown scenarios: {len(out['td_scenarios'])} · matchup picks: "
                  f"{sum(len(m.get('td') or []) + len(m.get('props') or []) for m in out['matchup_picks'])} "
                  f"across {len(out['matchup_picks'])} game(s)")
            _t = _clock.lap("long shots + Most Likely board", "scenarios + matchup picks", _t)
            # AND WHY THE PROP HALF IS EMPTY, WHEN IT IS. College's
            # yardage markets have a model and, until the box holding
            # the logs walks them, no measurement — so `from_prop`
            # refuses every one of them before the census sees a row and
            # the shelf is silently absent. Silence is the wrong answer
            # here: "we have not measured this yet" and "nobody hit the
            # bar tonight" look identical on a page and are completely
            # different facts. The same sentence MLB and NBA publish,
            # counted per market so the funnel adds up.
            try:
                if _unmeasured and out.get("recommendations"):
                    _ml_census["no market measured to rank yet"] = \
                        _ml_census.get("no market measured to rank yet", 0) \
                        + len(_unmeasured)
                    _pr = _ml_kinds.setdefault("prop", {}).setdefault("refused", {})
                    _pr["no market measured to rank yet"] = \
                        _pr.get("no market measured to rank yet", 0) + len(_unmeasured)
            except Exception:                                # noqa: BLE001
                pass
            out["likely_census"] = _ml_census
            # The same refusals per kind of row — scorer, prop, game —
            # with offered / kept / shown, so an empty shelf says which
            # bar (or which empty feed) emptied it. See likely.build.
            out["likely_census_by_kind"] = _ml_kinds
            # THE SAME FURNITURE THE NFL BOARD CARRIES, and college had
            # none of it. `boardGuide` and the shelves both read the
            # payload, so a sport that omits them draws a likelihood
            # board with no trust line — no "picked on how likely it is",
            # no "recorded, not staked" — which is precisely the
            # confusion engine/boards was written to end. The college
            # board prices touchdowns and nothing else, so `shelves`
            # returns the one shelf with rows on it and drops the rest.
            out["board_guide"] = _boards.guide("cfb")
            out["board_shelves"] = _boards.shelves("cfb", out["most_likely"])
            # THE ONE MOST LIKELY BOARD, as the NFL's (engine/likelyboard):
            # the same checks, tiers and cards on the college page.
            from engine import likelyboard as _lb, likelyrules as _lrules
            _lrules.remember(out, "cfb", args.out, out.get("date"))
            print(f"  {_lb.attach(out, 'cfb')}")
            # THE GAME PLAN, as the NFL's (engine/gameplan; nfl_build).
            from engine import gameplan as _gplan
            print(f"  {_gplan.attach(out, 'cfb')}")
            try:
                _lb.warn_avoids(out)
            except Exception as _wexc:                    # noqa: BLE001
                print(f"  ⚠️  plays-to-avoid warnings skipped: {_wexc}")
            _t = _clock.lap("long shots + Most Likely board", "board + game plan", _t)
            # WHY THE BOARD IS THE SIZE IT IS, published rather than
            # printed. An empty touchdown board has several causes — no
            # game qualified for a pull, the pull returned nothing, every
            # quoted player was missing usage, everyone sat outside the
            # odds window — and a census that only reaches stdout is a
            # census nobody has when they need it, which is the morning
            # the board comes up empty. engine/devigcheck reads this.
            out["td_census"] = dict(census, quotes_note=td_note,
                                    games_quoted=len(quotes or {}))
            # The WHOLE quoted TD field, journaled so this market's
            # one-sided hold can be measured rather than assumed at 6%
            # (engine/holdwatch). Books do not offer "no touchdown", so
            # there is no pair to de-vig; settling every quote against
            # who actually scored is the only honest route to the
            # number. Names are the pull's normalized form and settle
            # normalizes the stat rows to match.
            try:
                from engine import holdwatch as _hw
                _flat: dict = {}
                for _q in (quotes or {}).values():
                    for _name, _qs in _q.items():
                        _flat.setdefault(_name, []).extend(_qs)
                _hqn = _hw.record_quotes(conn, _flat, sport="cfb",
                                         season=season, period=args.date,
                                         market="anytime_td")
                if _hqn:
                    print(f"  Quote journal: {_hqn} TD quote(s) recorded "
                          f"for the hold measurement.")
            except Exception as _hexc:                       # noqa: BLE001
                print(f"  ⚠️  quote journal skipped: {_hexc}")
            _t = _clock.lap("long shots + Most Likely board", "quote journal", _t)
            if census["quoted_players"]:
                print(f"  TD board: {len(rows)} pick(s) + {len(watch)} "
                      f"most-likely from {census['quoted_players']} quoted "
                      f"player(s) ({census['no_usage']} without usage logs, "
                      f"{census.get('transfers', 0)} found under a former "
                      f"school, {census['outside_window']} outside the odds "
                      f"window; roles from {census['usage_season']})")
        except Exception as _exc:                             # noqa: BLE001
            print(f"  ⚠️  TD long shots unavailable: {_exc}")
    else:
        # NO PULL THIS CYCLE, SAID OUT LOUD. Without this the board goes
        # out with games on it and no player props and nothing anywhere
        # explaining which of the several possible reasons it was —
        # which is what "it's not showing any player props" looks like
        # from a phone. Most cycles do not spend on odds: the budget is
        # rationed per slate, and scorer prices are pulled per event.
        #
        # An honest empty census, not a fabricated one. Every count is
        # zero because nothing was asked, and the note says so.
        out["td_census"] = {
            "quoted_players": 0, "no_usage": 0, "outside_window": 0,
            # One sentence, written once, wherever it is said. It used
            # to be typed here a second time and the two copies were
            # already drifting — this one still said "touchdown prices"
            # after the same call started buying yardage as well.
            "quotes_note": quotes_note,
            "games_quoted": 0,
        }
    _clock.mark("long shots + Most Likely board")
    # THE MATCHUP SCAN runs before the Most Likely board, above. That board
    # is built only with odds in play, so a build without them (or one
    # whose board step failed first) scans here, as it always did.
    if not any(g.get("scan") for g in out.get("games") or []):
        try:
            from engine import gamescan as _scan
            from engine.seasons import season_of as _scan_season_of
            _scanned = _scan.attach_cfb(
                out, _scan_season_of("cfb", args.date),
                lambda school: cfbdata.resolve_team(school, lookup))
            print(f"  Matchup scan: {_scanned} of {len(out.get('games') or [])} game(s).")
        except Exception as _sexc:                            # noqa: BLE001
            print(f"  ⚠️  matchup scan skipped: {_sexc}")
    out["status"] = "slate"
    out["no_qualifying"] = result["no_qualifying"]
    # The funnel under the count (engine/census). CFB's board is game
    # bets, whose rejections carry a written `why` rather than a checks
    # list, so it buckets those sentences — same renderer, same page.
    # Without it a quiet Saturday said "no qualifying plays" and offered
    # a reader nothing to check, which is the difference between an
    # empty board and a broken one.
    try:
        from engine.census import census_from_reasons
        out["gate_census"] = census_from_reasons(
            result.get("plays") or [], result.get("pass_list") or [],
            held=result.get("holds") or [])
    except Exception:                                        # noqa: BLE001
        pass

    # THE STALE-LINE SCAN, WHICH COLLEGE NEVER RAN. `market_scan` at the
    # top of this function is an empty literal so the key is on every
    # path; the NFL and MLB builds fill theirs from the priced board and
    # journal the stale flags to the shadow book — the best-measured
    # signal in this repository (a book a point under the field's
    # consensus beat the close 64.8% of the time on 30k quotes), sampled
    # at a flat 0.1u so the ledger's per-sport verdict can say whether
    # taking the price pays. College's literal meant no college flag was
    # ever shown, journaled or judged. The rows are the same shape —
    # `price_props` is the shared step and writes `all_lines` on every
    # prop — so the scan is the shared one.
    try:
        from engine.pipeline import market_scan as _market_scan
        from engine.sources.oddsapi import normalize_name as _nn
        _teams = {_nn(r.get("player") or ""): r.get("team")
                  for r in (out.get("recommendations") or []) + (out.get("long_shots") or [])
                  if isinstance(r, dict) and r.get("team")}
        out["market_scan"] = _market_scan(out.get("recommendations") or [],
                                          out.get("long_shots") or [],
                                          extra=td_scan_rows(games, td_quotes, teams=_teams))
    except Exception as exc:                                 # noqa: BLE001
        out["market_scan_error"] = str(exc)
        print(f"  ⚠️  market scan skipped: {exc}")

    # §9/§10 — the same correlation flags and bankroll caps the NFL build
    # runs, for the same reason: college plays its whole slate on one
    # Saturday, so an uncapped board asks for the bankroll in a day. Runs
    # before the journal so a capped stake is what gets recorded.
    try:
        from engine.correlation import flag_correlations, apply_exposure_caps
        out["correlations"] = flag_correlations(out.get("recommendations") or [])
        _cap_notes = apply_exposure_caps(out.get("recommendations") or [], bets)
        if _cap_notes:
            out.setdefault("cap_notes", []).extend(_cap_notes)
            for _n in _cap_notes:
                print(f"  {_n}")
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  exposure caps skipped: {exc}")
    _clock.mark("stale-line scan + exposure caps")

    try:
        from engine import ledger
        lconn = ledger.connect()
        n = ledger.log_recommendations(lconn, {
            "sport": "cfb", "date": args.date, "games": out.get("games") or [],
            # NO LONGER A LITERAL EMPTY LIST. `journal_skip_reason`
            # still refuses everything without a real book price, so on
            # a cycle that did not buy player odds this journals exactly
            # what it journalled before — the game bets — and starts
            # recording props the moment there is a price behind them.
            "recommendations": out.get("recommendations") or [],
            "game_bets": bets})
        # TD long shots journal to their own measured bucket, exactly as
        # MLB's home runs do — the board is only honest if the record
        # grades it. They settle against the `anytime_td` rows the box
        # ingest now derives (engine/sources/cfbdata.parse_summary).
        ls_n = ledger.log_longshots(
            lconn, {"sport": "cfb", "date": args.date, "games": out.get("games") or [],
                    "long_shots": out.get("long_shots") or []})
        # The props this board priced and did not post, on paper (ledger.log_prop_near_misses, step AJN).
        _nm_n = ledger.log_prop_near_misses(
            lconn, {"sport": "cfb", "date": args.date, "games": out.get("games") or [],
                    "recommendations": out.get("recommendations") or []})
        if _nm_n:
            print(f"  Looser-gates book: {_nm_n} near-miss prop(s) journaled on paper.")
        # The likelihood board to its own bucket, same as the NFL's — see
        # `ledger.log_most_likely`. College ranks at 0.675 AUC on who
        # scores against the NFL's 0.721, so it needs the settled record
        # at least as much.
        ml_n = ledger.log_most_likely(
            lconn, {"sport": "cfb", "date": args.date, "games": out.get("games") or [],
                    "most_likely": out.get("most_likely") or []})
        # The scenarios and the matchup picks, each in its own paper bucket,
        # as the NFL's (nfl_build).
        _sc_n = ledger.log_most_likely(
            lconn, {"sport": "cfb", "date": args.date, "games": out.get("games") or [],
                    "most_likely": out.get("td_scenarios") or []},
            category="td_scenario", grade_label="Scenario")
        if _sc_n:
            print(f"Touchdown scenarios: {_sc_n} row(s) journaled on paper.")
        from engine.matchpicks import journal_rows as _mp_rows
        for _kind, _cat in (("td", "matchup_td"), ("prop", "matchup_prop")):
            _mp_n = ledger.log_most_likely(
                lconn, {"sport": "cfb", "date": args.date, "games": out.get("games") or [],
                        "most_likely": _mp_rows(out.get("matchup_picks"), _kind)},
                depth=None, category=_cat, grade_label="Matchup")
            if _mp_n:
                print(f"Matchup picks ({_kind}): {_mp_n} row(s) journaled on paper.")
        # The bold rows, on paper (engine/boldcheck; nfl_build), the held-back ones too (step AEE).
        from engine.likelyboard import bold_rows as _lb_bold_rows
        _bold_n = ledger.log_most_likely(
            lconn, {"sport": "cfb", "date": args.date, "games": out.get("games") or [],
                    "most_likely": _lb_bold_rows(out)},
            depth=None, category="bold", grade_label="Bold")
        if _bold_n:
            print(f"Bolder than the books: {_bold_n} row(s) journaled on paper.")
        # Where we disagree with the market, on paper (engine/gameplan; nfl_build).
        from engine.gameplan import journal_rows as _gap_rows
        _gap_n = ledger.log_most_likely(
            lconn, {"sport": "cfb", "date": args.date, "games": out.get("games") or [],
                    "most_likely": _gap_rows(out.get("game_plans"))},
            depth=None, category="plan_gap", grade_label="Gap")
        if _gap_n:
            print(f"Market gaps: {_gap_n} row(s) journaled on paper.")
        # The one board, per tier, on paper (engine/likelyboard).
        from engine import likelyboard as _lb
        _lb_n = _lb.journal(lconn, out, "cfb", args.date)
        if _lb_n:
            print(f"Most Likely board: {_lb_n} row(s) journaled on paper.")
        # THE AUDIT'S SHADOW BOOK (engine/shadowbook): the gap log and the Likely Pick of the Day, in their own
        # file beside the journal, so nothing shown, staked or fitted reads them.
        from engine import shadowbook as _shadow
        _sh_said = _shadow.say(_shadow.journal(out, "cfb", args.date))
        if _sh_said:
            print(_sh_said)
        # NOT THE PICK OF THE DAY: it is not on the board yet. It is
        # journaled after `potd.attach` and `_write` — see the call under
        # `_write(out, args.out)` below and `ledger.journal_potd`.
        # The stale-line flags to the shadow book, as the NFL's and
        # MLB's go — flat 0.1u, category 'stale', settled from the same
        # college game logs as the props. This is the sample
        # the ledger's per-sport verdict reads for college.
        st_n = ledger.log_stale_flags(
            lconn, {"sport": "cfb", "date": args.date, "games": out.get("games") or [],
                    "market_scan": out.get("market_scan") or {}})
        _clock.mark("journal writes")
        settled = ledger.settle_and_export(lconn, conn, sport="cfb",
                                           logged=n + ls_n + ml_n + st_n)
        if n or ls_n or ml_n or st_n or settled:
            print(f"Journal: {n} CFB bet(s) + {ls_n} long shot(s) + "
                  f"{ml_n} likely row(s) + {st_n} stale flag(s) logged, "
                  f"{settled} settled.")
    except Exception as exc:
        print(f"⚠️  CFB journal skipped: {exc}")

    _clock.mark("settle + record (or left to the settle lane)")
    # …AND THE NEXT STAGE'S PARTS (engine/stageclock.lap): "pick of the day +
    # crowd + parlays" ran 22 seconds at 07:51 on 9 November, eight steps
    # (the last two inside `_write`, which every exit of this build goes
    # out through).
    _t = _ptime.monotonic()
    # THE OPEN-BET TRACKER. Every board but MLB's lacked one, so this
    # league's Live tab read "No open bets on today's card" whatever the
    # journal held — and the tab's two panels (edge bets, Most Likely bets)
    # were empty here by construction. Same assembly as mlb_build's block,
    # behind one call (engine/livepicks.attach_tracker); a failure lands in
    # the JSON as `live_picks_error`, where the page can see it.
    from engine.livepicks import attach_tracker as _attach_tracker
    _tn = _attach_tracker(out, "cfb")
    _t = _clock.lap("pick of the day + crowd + parlays", "tracker", _t)
    # THE PICK OF THE DAY, over the likelihood board this build just
    # assembled (engine/potd). One hook, every sport, so the bar cannot
    # drift between leagues; a failure lands in the JSON.
    from engine import potd as _potd
    # THE EXCHANGE'S FAIR BEFORE THE SELECTOR READS THE ROW. Order is
    # load-bearing: `potd.attach` picks off these rows, so a board
    # priced after the pick was chosen would carry exchange numbers
    # and a pick made without them — which looks like nothing wrong.
    from engine import exchangefair as _xf
    print(_xf.attach_to_board(out, "cfb"))
    _t = _clock.lap("pick of the day + crowd + parlays", "exchange fair", _t)
    # EVERY VENUE'S PRICE ON EVERY GAME, and the pregame record of them
    # that `engine/crowdfit` measures (engine/crowd). Never raises.
    from engine import crowd as _crowd
    print(_crowd.attach_to_board(out, "cfb"))
    _t = _clock.lap("pick of the day + crowd + parlays", "crowd", _t)
    # THE OPENING LINES, kept and compared (engine/lineopen) — after the crowd
    # hook, whose money split the against-the-money note reads.
    from engine import lineopen as _lo
    print(_lo.attach_to_board(out, "cfb"))
    _t = _clock.lap("pick of the day + crowd + parlays", "openers", _t)
    # THE GAME REPORT, as the NFL's (engine/gamereport; Ethan, 2026-10-20:
    # "I want you too do all of it besides D" — the college report among
    # it). Last of the game hooks, for the same reason as the NFL's: its
    # market section reads the crowd and the opener. What the feed knows
    # of a game and the board leaves off — a neutral site, a conference
    # game — rides in beside it.
    # EACH GAME'S PARLAYS BEFORE ITS REPORT (engine/gameparlays): college's
    # report is written before the parlay hook further down, and it says
    # the game's three-leg tickets and touchdown pairs. The hook builds
    # them again over the same board; the answer is the same.
    try:
        from engine import gameparlays as _gpar
        _gpar.attach(out, "cfb")
    except Exception as _gpexc:                               # noqa: BLE001
        print(f"  ⚠️  game parlays skipped: {_gpexc}")
    # ONE SIMULATOR ON EVERY PAGE (engine/simgameboard.attach_report_sims, 7 December 2026): what the report says of
    # our simulation is the Sim Games' own, the games a member watches; a game they have not played says nothing of one.
    try:
        from engine.simgameboard import attach_report_sims as _report_sims
        _sh, _sg = _report_sims(out.get("games"), "cfb")
        print(f"  Sim Games numbers: {_sh} game(s) quote the Sim Games" + (f", {_sg} wait for theirs" if _sg else ""))
    except Exception as _rsx:                                 # noqa: BLE001
        print(f"  ⚠️  Sim Games numbers skipped: {_rsx}")
    try:
        from engine import gamereport as _greport
        from engine.seasons import season_of as _gr_season_of
        _gr_meta = {f"{_g.get('away')}@{_g.get('home')}": {
            "neutral_site": bool(_g.get("neutral_site")),
            "conference_game": bool(_g.get("conference_game")), "week": _g.get("week")}
            for _g in games if isinstance(_g, dict)}
        _gr_line = _greport.attach(out, season=_gr_season_of('cfb', args.date), sport='cfb',
                                   meta=_gr_meta, out=args.out,
                                   allowed=_cfb_allowed_now(conn, _gr_season_of('cfb', args.date), args.date))
        print(f"  {_gr_line}")
    except Exception as _grexc:                               # noqa: BLE001
        print(f"  ⚠️  game reports skipped: {_grexc}")
    _t = _clock.lap("pick of the day + crowd + parlays", "game reports", _t)
    _pn = _potd.attach(out, "cfb")
    _clock.lap("pick of the day + crowd + parlays", "pick of the day", _t)
    if _pn:
        print(_pn)
    if _tn:
        print(f"Open-bet tracker: {_tn}")
    # THE LOCK IS APPLIED INSIDE `_write`, not here — see the block above
    # `gate.publish` in that function. A first pass at 2026-09-16 added a
    # second call at this line, having grepped the call sites and not the
    # writer; two calls to `relock_potd` is two places for the rule to
    # live and one of them to drift.
    _write(out, args.out)
    # AND THE PICK OF THE DAY, to its own book — HERE, once it exists.
    # The journal block above runs before `potd.attach`, and journaling
    # the card there recorded nothing on every build from 2026-09-15 to
    # 2026-10-14 while the page showed college picks. `_write` has
    # re-pointed the card at today's lock; `ledger.journal_potd` refuses
    # a below-bar lean, a second pick in a day and a game under way.
    from engine import ledger as _ledger
    _jn = _ledger.journal_potd(out.get("pick_of_the_day") or {})
    if _jn:
        print(_jn)
    # THE PLAYOFF RACE (engine/cfprace; Ethan, 2026-10-29: "do all 3"), off
    # the very ratings and fit this board priced with. Its own file and its
    # own failure line: a race that cannot be run never costs the board.
    try:
        from engine import cfprace as _race
        print(f"  {_race.publish(ratings, fit, day, teams=teams, out_path=str(Path(args.out).with_name('cfp_race.json')))}")
    except Exception as _rx:                                  # noqa: BLE001
        print(f"  ⚠️  playoff race skipped: {type(_rx).__name__}: {_rx}")
    conn.close()
    _sharp_picks = sum(1 for b in sharp_bets if b.get("recommended"))
    print(f"CFB {args.date}: {len(games)} game(s), {len(priced)} priced → "
          f"{len(sharp_bets)} sharp-anchored card(s), {_sharp_picks} of them "
          f"picks; {len(plays)} model market(s) → {len(bets)} model play(s) "
          f"shown as information, {len(conditionals)} conditional(s). "
          f"Wrote {args.out}")
    # THE MISSING MIDDLE NUMBER, and the reason it is missing. Between
    # "priced" and "play(s)" sits `build_plays`, which can refuse a
    # priced game outright; without the market count the same sentence
    # described a slate nothing was built from and a slate every gate
    # turned down.
    if game_census:
        print("  Not priced by the model: "
              + "; ".join(f"{v} {k}" for k, v in sorted(game_census.items())))
    if not fit.fitted:
        print("  ⚠️  Variance is a prior, not a fit — this board is journaled "
              "and graded, not staked.")
    if result["no_qualifying"]:
        print("  No qualifying plays at current numbers — the expected output "
              "on most Saturdays, not a failure.")


#: How far back to look before calling an empty date the offseason.
#: Ten days spans a bye week and the gap either side of it, and every one
#: of those days is already in the scoreboard cache on any date the
#: 14-day results window has been fetched for.
NEARBY_DAYS = 10


def _boards_guide() -> list:
    """`engine.boards.guide()`, imported at call time and never aliased
    into `main()` — a local `from ... import` there binds the name for
    that whole function, which is how the college board spent a day
    dying on an UnboundLocalError."""
    from engine import boards as _boards
    return _boards.guide("cfb")


def _recent_games(day, lookup):
    """FBS games in the ten days before `day`, or None if we could not look.

    TRI-STATE, AND THE THIRD STATE IS THE POINT. This returned a bare
    list, and its own docstring rationalised the gap: "a fetch that fails
    is skipped by `load_range` itself, which means the honest failure
    mode here is 'found nothing' — and that lands on the offseason
    branch, which is where an unknown belonged." That is not honest. "We
    could not look" and "we looked and the league is dormant" are
    different facts, and publishing OFFSEASON off the first one asserts
    something about college football on the strength of our own failure.

    Ethan, 2026-08-31: "why does it say offseason if cfb started
    yesterday." Because zero games today plus zero found in the lookback
    reads as a dormant league, and the lookback can come back empty for
    reasons that have nothing to do with the league:

      * every day's fetch failed — the case this now separates.
      * the fetch worked and `parse_scoreboard` discarded the games. On
        opening weekend the lookback window is mostly FBS-vs-FCS, and
        that filter dropped every one of them until the `_team_key`
        fallback landed. The same parser serves this window and the
        slate, so the Saturday that showed one game had a lookback that
        found close to none — and the board called that the offseason.

    Fetching per day rather than through `load_range` because that helper
    swallows a failed day silently, which is the distinction being drawn.
    """
    start = day - datetime.timedelta(days=NEARBY_DAYS)
    got, looked = [], 0
    for n in range(NEARBY_DAYS):
        d = start + datetime.timedelta(days=n)
        try:
            payload = cfbdata.fetch_scoreboard(_iso(d))
        except Exception:                              # noqa: BLE001
            continue
        looked += 1
        try:
            got += cfbdata.parse_scoreboard(payload, lookup)
        except Exception:                              # noqa: BLE001
            continue
    # Not one day answered. We know nothing about the last ten days, and
    # saying "offseason" would be inventing the one thing we lack.
    return got if looked else None


def _has_board(path: str) -> bool:
    """Is there already a published board here with games on it?

    "The file exists" is not the question — a previous run that also
    failed leaves a zero-game payload behind, and keeping THAT is keeping
    nothing. Games are the test because they are what the page draws
    before any pricing happens.
    """
    try:
        with open(path, encoding="utf-8") as fh:
            return bool((json.load(fh) or {}).get("games"))
    except (OSError, ValueError):
        return False

def _write(out: dict, path: str) -> None:
    # §14: screen the board for parlays last, over the plays that already
    # cleared the singles gates. CFB carries the highest bar in the system —
    # 8 points for three legs, one ticket per Saturday, and December closed
    # entirely (§6.4) — all of which lives in engine/parlays.py.
    # The outside view: what similar past spots actually did, counted off
    # CFB's own logs. Evidence only, never a price input.
    import time as _wtime
    from engine import stageclock as _clock
    _t = _wtime.monotonic()
    from engine.pipeline import _attach_comps
    out["comps"] = _attach_comps(out.get("recommendations") or [], "cfb")
    _t = _clock.lap("pick of the day + crowd + parlays", "comps", _t)
    from engine.parlays import attach
    attach(out, "cfb")
    _clock.lap("pick of the day + crowd + parlays", "parlays", _t)
    _clock.mark("pick of the day + crowd + parlays")
    # WHEN THESE PRICES WERE PULLED, which this board has never said.
    #
    # Ethan, 2026-09-03: "The lines on the most likely best bet page ...
    # are completely wrong so we are giving bad bets. A lot of the money
    # lines and shit are wrong." The moneyline arithmetic checks out end
    # to end — the card's side, its price and the flip to the likely
    # side all agree with the book. What the board could not say is how
    # OLD the price beside a pick is, and on a board that had not
    # rebuilt for three hours every one of them was three hours stale.
    # A price that cannot be dated cannot be told apart from a wrong one.
    #
    # MLB has stamped this since the pacing telemetry went in and the
    # page already renders it (`oddsClockHTML`, "last pulled 3:32 PM
    # yesterday"); college published no `odds_status` at all, so the
    # clock had nothing to draw. Same field, same source, same units.
    #
    # HERE RATHER THAN AT THE ODDS BLOCK, because this function is the
    # one door every board goes out of — six call sites, several of them
    # early returns — and the furniture that lived inside `if args.odds`
    # is exactly what went missing from every cycle that did not spend.
    try:
        from engine import oddsbudget
        _st = oddsbudget.load()
        out.setdefault("odds_status", {})["priced_at"] = (
            _st.sport_ts("cfb") or _st.last_refresh_ts or None)
    except Exception:                                     # noqa: BLE001
        pass                       # never cost the board a freshness note
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    from engine import ledger as _led
    # THE DAY'S CLAIM OUTRANKS TONIGHT'S BOARD. `potd.build` above
    # chose from the rows on the board just now; if this sport already
    # locked a Pick of the Day today, that one is the day's pick and
    # this puts it back. Read-only, never fatal, and a no-op until a
    # lock exists — see `ledger.relock_potd` and `potd.relock`.
    #
    # IT RUNS BEFORE PUBLISH BECAUSE THE FILE IS THE CARD. The journal
    # is opened further down, long after the board has been written,
    # so a swap made there would never reach the page — which is how
    # the MLB card spent 2026-09-15 showing a below-bar lean while the
    # record held a pick made that morning.
    out["pick_of_the_day"] = _led.relock_potd(
        out.get("pick_of_the_day") or {}, out.get("most_likely") or [])
    # HOW CURRENT THE STATS THE MODEL READ ARE (engine/freshness), on the
    # board for the page's banner and the build's self-check.
    from engine import freshness as _fresh
    _fresh.stamp_board(out, "cfb")
    gate.publish(out, p)
    # The light copy the Home page draws first (engine/lightboard),
    # published the same way so the paywall strips the same keys.
    try:
        from engine import lightboard
        _, _lfull = gate.publish(lightboard.light(out, "cfb"), lightboard.light_path(p))
        print(lightboard.report(gate.board_source(p), _lfull))
    except Exception as _lexc:                                # noqa: BLE001
        print(f"⚠️  Light board skipped: {_lexc}")


if __name__ == "__main__":
    try:
        main()
    finally:
        # The journals the inventions' readings left running (engine/ideas
        # BACKGROUND_JOURNALS) end with the build, and say their seconds.
        from engine import ideas as _ideas_end
        _ideas_end.finish_journals()
