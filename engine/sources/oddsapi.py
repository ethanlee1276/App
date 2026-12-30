"""The Odds API adapter — real sportsbook player-prop lines.

Fetches NFL player props (passing/rushing/receiving yards, receptions) across
books from https://the-odds-api.com and attaches them to a Slate's props,
replacing the nflverse recent-form proxy lines with real numbers so the model
prices its projections against actual books.

Requires an API key (free tier available). Set ``ODDS_API_KEY`` in the
environment or pass ``api_key=...``. Player props are event-scoped on The Odds
API, so pulling a full slate costs one request per game per market group; the
responses are cached briefly under ``data/cache/`` to conserve quota.

The Odds API host may be blocked by restrictive egress policies (as in some
managed sandboxes); run this where outbound access to api.the-odds-api.com is
allowed.
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .fetch import CACHE_DIR, USER_AGENT
from ..secrets import load_local_secrets
# Safe at module load in this direction only: `bookvig` reaches back for
# `BOOK_TITLES` from INSIDE its functions, deliberately, so the cycle
# never closes while either module is still being defined.
from .. import bookvig, wholefile
from ..models import (
    SportsbookLine, PASS_YDS, PASS_TD, PASS_ATT, PASS_INT, PASS_CMP, RUSH_ATT, RUSH_YDS, REC_YDS, RECEPTIONS,
    PASS_RUSH_YDS, RUSH_REC_YDS, KICK_PTS, FG_MADE, TACKLES_AST,
)

ODDS_BASE = "https://api.the-odds-api.com/v4"
SPORT = "americanfootball_nfl"

# The Odds API market key  <->  engine market constant (NFL).
ODDS_TO_MARKET = {
    "player_pass_yds": PASS_YDS,
    "player_rush_yds": RUSH_YDS,
    "player_reception_yds": REC_YDS,
    "player_receptions": RECEPTIONS,
}

#: THE NFL BUYS ONE MORE, and this is the only market either football
#: league prices that the other does not.
#:
#: Ethan, 2026-09-10: "we also don't display that as a pick in the edge
#: bets or most likely bets". `player_pass_tds` was never requested, so
#: no book price for a quarterback's touchdowns has ever entered this
#: system — see engine/passtd.py for the model and the measurement.
#:
#: COLLEGE IS DELIBERATELY OUT, and the reason is measured rather than
#: chosen. Run 2026-09-10 against this box's own 4,474 college
#: quarterback-games (619 passers, 2022-2025), the same projection sorts
#: a college passer who throws two or more from one who does not at
#: 0.5925 — BELOW `likely.MIN_RANK_AUC`. Re-measured on 2026-09-10 with
#: a COLLEGE anchor rather than the NFL's (the first run shrank college
#: passers toward 1.211 when their own mean is 1.862) it is 0.5556 for
#: 2+ and 0.5422 for 3+, still under the floor, and the naive career
#: rate matches both. The one-or-more question is unscoreable for a DATA
#: reason set out in `engine.passtd`: the college feed wrote no row for a
#: passer who threw and did not score, so the sample has no negatives in
#: it. So the market would be bought, and then have nothing honest to
#: say. The NFL's own figure is 0.687 on held-out 2025.
#:
#: The two leagues still SHARE the four above by reference, which is
#: what `tests/test_cfb_feed` is protecting: the divergence is one
#: named key with a measurement behind it, not two lists drifting.
#: NOT IN THE REQUEST, since 2026-09-10 17:5x — see the incident note
#: below. The map still exists because the market is modelled, priced and
#: shelved; what is rolled back is ASKING THE BOOK FOR IT.
NFL_ODDS_TO_MARKET = dict(ODDS_TO_MARKET)

#: THE INCIDENT. `player_pass_tds` was added to this map at 16:36 UTC and
#: deployed at ~16:41. Ethan, 17:58: "all the edge bets and most likely
#: bets for nfl disappeared" — inside the last thirty minutes, which is
#: the first board rebuild after that deploy.
#:
#: EVERY MARKET GOES IN ONE REQUEST. `fetch_event_odds` joins this map's
#: keys into a single `markets=` parameter per event, so a key the API
#: will not serve does not cost us that market — it costs us the whole
#: event, every market on it, for every NFL game. Both boards are built
#: from those props, which is why both emptied at once and why CFB, which
#: was deliberately never given this key, kept working.
#:
#: NOT PROVEN AGAINST THE API — this box has no route to it, and the
#: mechanism above is the reading that fits the timing, the blast radius
#: and the one league spared. It is rolled back rather than debugged live
#: because the configuration it replaced is known to work.
#:
#: TO PUT IT BACK: verify the key against the API's own market list for
#: `americanfootball_nfl` FIRST, and then make the request tolerate one
#: bad key rather than trusting the next one — a single unusable market
#: silently taking down every prop on the board is the defect worth
#: fixing here, and it will outlive this market.
PASS_TD_ODDS_KEY = "player_pass_tds"
#: BACK ON THE REQUEST, 2026-09-15, behind the guard the incident note
#: asked for. Ethan: "I didn't see any passing touchdown props." They
#: could not exist: no book price for the market had ever entered the
#: system. `fetch_event_odds` now drops a market the API rejects and
#: retries the event without it — once per process, remembered in
#: `REJECTED_MARKETS` — so a key the API will not serve costs one
#: refused call, never the board. The key itself is still not proven
#: against the API from here (this box has no route to it); that is
#: exactly the case the guard exists for.
NFL_ODDS_TO_MARKET[PASS_TD_ODDS_KEY] = PASS_TD
#: Markets asked for on the strength of the API's documentation rather
#: than a call that returned them. On the first rejection of a request
#: that names no key, these are what gets dropped.
#: THE VOLUME MARKETS, 2026-09-27 (Ethan: "some other stuff that the ai
#: recommends"): a quarterback's attempts and completions, a back's
#: carries — measured before bought (engine/models PASS_ATT). Three more
#: credits per event (oddsbudget.EVENT_CREDITS). A quarterback's rushing
#: yards cost nothing new: `player_rush_yds` was already on the request
#: and the slate simply built him no prop for it. Unproven against the
#: API from here, like passing touchdowns were, and behind the same
#: drop-and-retry guard.
VOLUME_ODDS_KEYS = {"player_pass_attempts": PASS_ATT, "player_pass_completions": PASS_CMP,
                    "player_rush_attempts": RUSH_ATT}
NFL_ODDS_TO_MARKET.update(VOLUME_ODDS_KEYS)
#: INTERCEPTIONS THROWN, 2026-10-05 (Ethan: "implement picks for QB
#: interceptions"). The API documents `player_pass_interceptions` for
#: both football leagues. Bought on the strength of that documentation
#: and the model in engine/passint (his rate per attempt × projected
#: attempts × the defence's takeaway rate, the shape that measured
#: 0.611 on college), one more credit an event, behind the same
#: drop-and-retry guard as every key added since the incident below.
PASS_INT_ODDS_KEY = "player_pass_interceptions"
NFL_ODDS_TO_MARKET[PASS_INT_ODDS_KEY] = PASS_INT
#: FIVE MORE, 2026-10-10 (Ethan: "Yes add all of them"), measured before
#: bought (engine/models PASS_RUSH_YDS…, marketfit.py held-out 2025): a
#: quarterback's passing + rushing (+ receiving) yards, a back's rushing +
#: receiving yards, a kicker's points and field goals, a defender's tackles
#: + assists. Five more credits an event (oddsbudget.EVENT_CREDITS), the
#: NFL's alone — college's map is copied from the base one, not this —
#: and behind the same drop-and-retry guard: the spellings are the API's
#: documented keys, unproven against it from here.
NEW_PROP_ODDS_KEYS = {"player_pass_rush_reception_yds": PASS_RUSH_YDS,
                      "player_rush_reception_yds": RUSH_REC_YDS,
                      "player_kicking_points": KICK_PTS,
                      "player_field_goals": FG_MADE,
                      "player_tackles_assists": TACKLES_AST}
NFL_ODDS_TO_MARKET.update(NEW_PROP_ODDS_KEYS)
UNPROVEN_MARKETS = frozenset({PASS_TD_ODDS_KEY, PASS_INT_ODDS_KEY, *VOLUME_ODDS_KEYS, *NEW_PROP_ODDS_KEYS})
#: COLLEGE BUYS THE VOLUME MARKETS TOO (2026-10-05). The four stat
#: markets are still the NFL's by reference (`ODDS_TO_MARKET`); the three
#: volume keys ride on the same guard the NFL's do — unproven against
#: the API from here, dropped and retried if it refuses them. Passing
#: touchdowns stay off college for the measured reason above;
#: interceptions join college the same day as the NFL, since the shape
#: the model prices was measured on college's own play files first.
CFB_ODDS_TO_MARKET = dict(ODDS_TO_MARKET)
CFB_ODDS_TO_MARKET.update(VOLUME_ODDS_KEYS)
CFB_ODDS_TO_MARKET[PASS_INT_ODDS_KEY] = PASS_INT
#: Keys the API refused this process: dropped from every later request.
REJECTED_MARKETS: set = set()

#: MODELLED, GRADEABLE, NOT ON THE LIVE REQUEST. Two different questions
#: wear the same table and this split is what separates them: "what does
#: this market's name translate to" is not "what do we ask the book for
#: tonight". `pass_td` is priced, ranked and shelved, so the harvest has
#: to be able to SPELL it — `test_oddsapi` requires every market the
#: board can bet to resolve to a real key, and it is right to, because a
#: market that cannot be translated settles with no closing line and no
#: way to ever know whether it beat a price.
#:
#: Buying it is still refused, and by a gate that does not depend on
#: anybody remembering this: `oddshistory.parse_map` reads the REQUEST
#: map, so `unreadable_markets` reports this key as one the parser would
#: throw away and `_harvest_fix` declines to spend on it.
MODELLED_NOT_REQUESTED: dict = {}          # nothing, since the key went back on

MARKET_TO_ODDS = {v: k for k, v in NFL_ODDS_TO_MARKET.items()}

#: THE ALTERNATE LADDERS, same four stats. A main line is hung where the
#: book thinks the coin is fair, so a calibrated probability at it sits
#: near 50% by construction and the Most Likely board — which asks for
#: 55% and a price no heavier than -250 — had nothing to show at main
#: lines (2026-09-07: 303 rows, 215 under the floor, none shown). The
#: rungs are where a 60-70% event is actually for sale. Each key is one
#: more market on every event call, billed per market per region like
#: the rest, and `CREDITS_PER_EVENT` in engine/oddsbudget carries the
#: new total. They map to the SAME engine market so a rung is priced by
#: the same projection as the main line; they are parsed apart and land
#: on `Prop.alt_lines`, never `Prop.lines`.
ALT_ODDS_TO_MARKET = {
    "player_pass_yds_alternate": PASS_YDS,
    "player_rush_yds_alternate": RUSH_YDS,
    "player_reception_yds_alternate": REC_YDS,
    "player_receptions_alternate": RECEPTIONS,
}
#: THREE MORE LADDERS, THE NFL'S ALONE, 2026-10-12 (Ethan, asked whether to
#: buy them: "yes"). The Bills @ Rams reports' cards were alternate lines
#: on completions, attempts and rush + rec yards, and we bought ladders for
#: yards and catches only, so those numbers could be neither ranked nor
#: checked. All three markets are already measured to rank (likely
#: RANK_AUC: attempts 0.707, completions 0.696, rush + rec 0.629), so a
#: rung reaches the Most Likely board the way every other ladder's does.
#: Three more credits an NFL event (oddsbudget.EVENT_CREDITS). College
#: keeps the shared four: a college Saturday is sixty games. The spellings
#: are the API's documented keys, unproven against it from here, so they
#: ride the drop-and-retry guard with the newest keys.
NFL_ALT_ODDS_KEYS = {"player_pass_attempts_alternate": PASS_ATT,
                     "player_pass_completions_alternate": PASS_CMP,
                     "player_rush_reception_yds_alternate": RUSH_REC_YDS,
                     # …and a back's carries (29 December 2026): the likeliest leg of the owner's own winning research
                     # ("18+ carries"; he had 25) was a number we did not buy. WATCHED (`WATCHED_LADDERS`).
                     "player_rush_attempts_alternate": RUSH_ATT}
#: LADDERS BOUGHT TO BE READ, NOT PICKED FROM: no pick takes its number from one (`likely.rungs`) and no card lists its
#: bigger lines. The safer version of a parlay shows them (engine/saferlines, which posts nothing) and the shadow book
#: keeps one a back a week (engine/shadowbook CARRY_CATEGORY), so their record can say whether a pick ever should.
WATCHED_LADDERS = frozenset({RUSH_ATT})
NFL_ALT_ODDS_TO_MARKET = {**ALT_ODDS_TO_MARKET, **NFL_ALT_ODDS_KEYS}
UNPROVEN_MARKETS = UNPROVEN_MARKETS | frozenset(NFL_ALT_ODDS_KEYS) | frozenset({"player_1st_td"})
#: The keys an unnamed refusal is presumed to be about: the newest on the
#: request (see `fetch_event_odds`).
NEWEST_ODDS_KEYS = frozenset(NEW_PROP_ODDS_KEYS) | frozenset(NFL_ALT_ODDS_KEYS)

# "Does this player score at all" markets. These are Yes/No with no line, so
# they need their own parser — the over/under one above requires a point and
# deliberately skips them.
SCORER_ODDS_TO_MARKET = {
    "player_anytime_td": "anytime_td",
}

#: WHO SCORES FIRST (Ethan, 2026-10-31: "I only want our long shot picks to
#: be stuff like first basket score for NBA or first touchdown score for
#: NFL"). A Yes market like the anytime one, parsed by the same parser
#: under its own name so no anytime reader ever sees it, and published on
#: its own key (`OddsMatch.first_td`) because no slate prop carries it:
#: engine/firsttd prices it against our own chance. One more market an
#: NFL event (oddsbudget.EVENT_CREDITS). College keeps the anytime map.
FIRST_TD_ODDS_TO_MARKET = {"player_1st_td": "first_td"}
#: FIRST BASKET, the NBA's Long Shots market (engine/firstbasket, 2026-10-31;
#: Ethan: "I only want our long shot picks to be stuff like first basket score
#: for NBA"). A Yes/No scorer market like the touchdown's, kept on its own
#: key (`OddsMatch.first_basket`); one more credit on every NBA event pulled,
#: and behind the drop-and-retry guard (UNPROVEN_MARKETS) until a pull has
#: returned it.
FIRST_BASKET_ODDS_TO_MARKET = {"player_first_basket": "first_basket"}
#: DOUBLE-DOUBLES AND TRIPLE-DOUBLES, the NBA's second Long Shots market (engine/nbadoubles, 2026-12-07; Ethan: "we
#: can implement long shots for NBA by doing if we think anyone that game will get a triple double or double double.
#: Obv we won't use picks that's -400 or -100, but like +300 and up"). Yes/No markets parsed by the scorer parser
#: like the first basket's and kept on their own key (`OddsMatch.doubles`), because no slate prop carries them:
#: engine/nbadoubles prices each against our own chance. Two more credits on every NBA event pulled
#: (oddsbudget.EVENT_CREDITS), behind the drop-and-retry guard (UNPROVEN_MARKETS) until a pull has returned them.
DOUBLES_ODDS_TO_MARKET = {"player_double_double": "double_double", "player_triple_double": "triple_double"}
DOUBLES_MARKETS = frozenset(DOUBLES_ODDS_TO_MARKET.values())
#: LATE MARKETS ARE BOUGHT NEAR TIP ONLY (a league's ``late`` map in SPORT_CONFIG): asked of a game's pulls inside
#: its last LATE_HOURS before it starts, and of no earlier one. The books post double-doubles and triple-doubles on
#: game day and the injury report settles near tip, so the last pulls are the ones that find a price worth reading;
#: and two credits on every pull of every NBA game would have cut college basketball's December to 88% of its plan
#: (oddsbudget.EVENT_CREDITS, engine/oddsplan: measured at 22 a game) where about one pull a game moves no league's
#: funding at all.
LATE_HOURS = 6.0
NFL_SCORER_ODDS_TO_MARKET = {**SCORER_ODDS_TO_MARKET, **FIRST_TD_ODDS_TO_MARKET}

# MLB market keys (engine.mlb.models markets). Kept as strings to avoid an
# import cycle with the MLB package.
MLB_ODDS_TO_MARKET = {
    "batter_total_bases": "total_bases",
    "batter_hits": "hits",
    "batter_home_runs": "home_runs",
    "pitcher_strikeouts": "strikeouts",
    "pitcher_outs": "outs",
}

#: BASEBALL'S LADDERS, 2026-09-15. Ethan: "MLB most likely bets are only
#: showing hits and total bases. There is no money lines or pitchers
#: props or game totals or anything like that ... we need to scan ALL
#: props available." A hit or a total base has a 0.5 line the model
#: clears at 60-70%; a strikeout line is hung at the pitcher's median,
#: so the main number sits near 50% and the Most Likely floor (55%)
#: refuses it every night. The football boards solved exactly this on
#: 2026-09-07 with the alternate ladders (`ALT_ODDS_TO_MARKET`): the same
#: stat at a lower number, priced heavier, where "most likely" is for
#: sale. Baseball never bought them. These three are the ladders the
#: books hang for the three markets the board can already rank; home
#: runs stay off (the over is a longshot at every rung, and the under a
#: heavier price than the board shows). Each key is UNPROVEN until the
#: API serves it — the drop-and-retry guard in `fetch_event_odds` is what
#: makes asking safe.
MLB_ALT_ODDS_TO_MARKET = {
    "batter_hits_alternate": "hits",
    "batter_total_bases_alternate": "total_bases",
    "pitcher_strikeouts_alternate": "strikeouts",
}

#: BASKETBALL'S LADDERS, the same day, from the scan Ethan asked for
#: after the baseball fix ("scan every sport and make sure this is not
#: an issue"). Every hoops line is hung at the player's median — points,
#: rebounds, assists, threes, PRA alike — so the main number sits near
#: 50% on all five markets and the Most Likely board's floor refuses the
#: whole slate; strikeouts had one such market, hoops has nothing but.
#: Same remedy, same guard: unproven keys, dropped and retried if the
#: API refuses one.
HOOPS_ALT_ODDS_TO_MARKET = {
    "player_points_alternate": "pts",
    "player_rebounds_alternate": "reb",
    "player_assists_alternate": "ast",
    "player_threes_alternate": "fg3m",
    "player_points_rebounds_assists_alternate": "pra",
}
UNPROVEN_MARKETS = (UNPROVEN_MARKETS | frozenset(MLB_ALT_ODDS_TO_MARKET)
                    | frozenset(HOOPS_ALT_ODDS_TO_MARKET))

#: HOCKEY, 2026-10-03. Ethan: "every single feature we have for NFL and
#: college football and MLB for NHL as well." The Odds API's NHL player
#: markets, mapped to the stat names `engine/sources/nhldata` stores, so
#: a quote lands on the same key a box score settles. Goals and blocked
#: shots are documented but thinly hung; the drop-and-retry guard makes
#: asking for them safe.
NHL_ODDS_TO_MARKET = {
    "player_points": "points",
    "player_assists": "assists",
    "player_shots_on_goal": "sog",
    "player_blocked_shots": "blocks",
    "player_goals": "goals",
    "player_total_saves": "saves",
}
#: "Does he score" — Yes/No like the anytime touchdown, parsed by the
#: scorer parser and landed as a 0.5 line.
NHL_SCORER_ODDS_TO_MARKET = {"player_goal_scorer_anytime": "anytime_goal"}
#: The ladders: a shots or points line is hung near the median, so the
#: Most Likely floor needs the lower rungs, as every other sport did.
NHL_ALT_ODDS_TO_MARKET = {
    "player_points_alternate": "points",
    "player_assists_alternate": "assists",
    "player_shots_on_goal_alternate": "sog",
    "player_blocked_shots_alternate": "blocks",
    "player_total_saves_alternate": "saves",
}
UNPROVEN_MARKETS = (UNPROVEN_MARKETS | frozenset({"player_goals", "player_blocked_shots"})
                    | frozenset(NHL_ALT_ODDS_TO_MARKET))
NHL_TEAM_ABBR = {
    "Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF",
    "Calgary Flames": "CGY", "Carolina Hurricanes": "CAR", "Chicago Blackhawks": "CHI",
    "Colorado Avalanche": "COL", "Columbus Blue Jackets": "CBJ", "Dallas Stars": "DAL",
    "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM", "Florida Panthers": "FLA",
    "Los Angeles Kings": "LAK", "Minnesota Wild": "MIN", "Montreal Canadiens": "MTL",
    "Montréal Canadiens": "MTL", "Nashville Predators": "NSH", "New Jersey Devils": "NJD",
    "New York Islanders": "NYI", "New York Rangers": "NYR", "Ottawa Senators": "OTT",
    "Philadelphia Flyers": "PHI", "Pittsburgh Penguins": "PIT", "San Jose Sharks": "SJS",
    "Seattle Kraken": "SEA", "St Louis Blues": "STL", "St. Louis Blues": "STL",
    "Tampa Bay Lightning": "TBL", "Toronto Maple Leafs": "TOR", "Utah Hockey Club": "UTA",
    "Utah Mammoth": "UTA", "Vancouver Canucks": "VAN", "Vegas Golden Knights": "VGK",
    "Washington Capitals": "WSH", "Winnipeg Jets": "WPG",
}

# Default books to shop. Keys are The Odds API's. Pinnacle rides along as
# the SHARP REFERENCE — its de-vigged price is the best free estimate of a
# bet's true probability, which is what the sharp-anchor strategy prices
# soft books against; it is never quoted as a ticket (SHARP_BOOKS below).
#
#: TEN BOOKS, BECAUSE TEN IS ONE REGION'S PRICE. The API bills every call
#: per MARKET per region, and when a call names its books (`bookmakers`)
#: every ten of them count as one region — the rule client libraries copy
#: from The Odds API's guide (BOOKS_PER_REGION). Seventeen were asked for
#: from 2026-09-15 on the belief that a book list only FILTERS a response
#: already paid for; on 2026-10-30 the API reported ~99,400 credits used in
#: October against ~55,000 in our ledger, about the two regions seventeen
#: books make. Ethan, 2026-11-02: "cut the books to 10. obv keep the main
#: books everyone uses the draft kings and fanduel and thescore bet and mgm".
#:
#: KEPT: the eight sportsbooks most US bettors use (DraftKings, FanDuel,
#: BetMGM, Caesars, Fanatics, theScore Bet, Hard Rock, BetRivers), Fliff
#: (since 2026-11-03, below) and Pinnacle. Nine books still clear
#: `odds.MIN_CONSENSUS_BOOKS` (3) on nearly every market a de-vigged
#: consensus needs.
#: DROPPED: Bally Bet, betPARX and Wind Creek (small, rarely the best
#: price, rarely hang props), and the exchanges Novig and ProphetX,
#: whose ladders the board already set aside as not the market's number
#: (`odds.is_exchange`). The page still knows all of them by name
#: (BOOK_TITLES, and app.js's BOOKS for Tail and Make it yours), so old
#: tickets and picks that name one still read right.
#:
#: THESCORE BET ANSWERS AS `espnbet`. ESPN BET became theScore Bet (PENN
#: ended the ESPN deal; the rebrand completed December 2025), and the API's
#: key for the renamed book couldn't be confirmed from its docs, so both
#: plausible keys were asked for from 2 November. The runbook's step JL
#: counted the cached payloads on the box on 3 November: theScore Bet
#: priced under `espnbet` and `thescorebet` never answered once. Its slot
#: went to Fliff (Ethan, 2026-11-03: "fliff"). BOOK_TITLES keeps both of
#: theScore's names, so an old ticket that says either still reads right,
#: and tools/book_keys.py still says which key answers if that ever changes.
#:
#: A LONGER LIST DOUBLES EVERY CALL, for every sport, and in a diff it
#: looks like adding a word. tests/test_ten_books_cost_one_region.py holds
#: the list at BOOKS_PER_REGION, and `_classify` counts the groups, so the
#: ledger's estimate says so if the list ever grows again.
BOOKS_PER_REGION = 10
DEFAULT_BOOKS = [
    "draftkings", "fanduel", "betmgm", "williamhill_us",  # Caesars = William Hill US
    "fanatics", "hardrockbet", "betrivers",
    "espnbet",                                            # theScore Bet (its live key)
    "fliff",                                              # thescorebet's slot, 2026-11-03
    "pinnacle",
]
# Pretty names for the UI / explanations.
BOOK_TITLES = {
    "draftkings": "DraftKings", "fanduel": "FanDuel", "betmgm": "BetMGM",
    "williamhill_us": "Caesars", "fanatics": "Fanatics",
    "espnbet": "theScore Bet", "thescorebet": "theScore Bet",
    "thescore": "theScore Bet",
    "hardrockbet": "Hard Rock", "betrivers": "BetRivers",
    "ballybet": "Bally Bet", "betparx": "betPARX", "fliff": "Fliff",
    "windcreek": "Wind Creek", "novig": "Novig", "prophetx": "ProphetX",
    "pinnacle": "Pinnacle",
}
# Books a user can actually bet at (Pinnacle doesn't take US action); the
# sharp reference must never be quoted as the price to take.
#
# STILL ONE BOOK, ON PURPOSE, 2026-09-15. The obvious move when the MLB
# board showed no sharp witness was to name more books sharp — Circa and
# BookMaker are the usual two — and `engine/booksharp` exists precisely
# to stop that: "received wisdom about which book is sharp is the single
# most repeated claim in this industry and the least often checked." It
# measures sharpness from our own tape (lead time, and accuracy against
# the close) and NOTHING here is promoted until it has. Adding a name to
# this set is a pricing claim; adding one to DEFAULT_BOOKS above is not,
# which is why the free half was taken and this half was not.
#
# The membership test also carries a SECOND meaning — "not a ticket the
# reader can take" — and the offshore reduced-juice books (LowVig,
# BetOnline, Bovada) would qualify on that axis while failing the first.
# Wiring them in needs a third category, reference-but-not-sharp, and
# that is a product decision about which books Ethan wants quoted rather
# than a measurement.
SHARP_BOOKS = {"pinnacle"}

#: The oldest a cached payload may be and still price a GAME market.
#:
#: THE BUG THIS ENDS. `_request` with `cache_only` "serves the cached copy
#: at ANY age and never touches the network" — deliberately, because the
#: last paid pull's real prices beat proxies on a cycle the budget
#: declines. What nobody bounded is how old "any" gets. Ethan, 2026-09-08,
#: with their sportsbook beside our page: MIN -125 there, MIN ML -220 on our
#: Most Likely board, and the same story on a second game. Every book he
#: can bet is in `DEFAULT_BOOKS` and `parse_event_h2h` keeps the BEST
#: price per side across them, so a live payload could not have produced
#: -220 while DraftKings showed -125. The payload was old, and no field
#: anywhere carried its age.
#:
#: WHAT STALENESS COSTS, MEASURED. This box holds 5,241 college games with
#: both an OPENING and a CLOSING moneyline from one book — an opening
#: price being the extreme case of a stale one. De-vigged and compared:
#:
#:     median move 0.020 · 90th 0.066 · 99th 0.136
#:     the open and the close named a DIFFERENT favourite  3.19%
#:     moved more than ten points of win probability        3.5%
#:
#: So one game in thirty published from a stale pull shows the wrong side
#: as "most likely". On a sixteen-game Sunday that is half a game every
#: week, and Ethan's answer to that is not negotiable: "that can make us
#: give fake and false picks that can hurt us."
#:
#: SIX HOURS IS A POLICY, NOT A MEASUREMENT, and it is written here rather
#: than buried so it can be argued with. The cheap whole-slate game-lines
#: pull costs three credits (`apply_board_lines_to_slate`), so a board
#: that cannot refresh its game markets inside six hours has a budget
#: fault, and a budget fault should surface as a MISSING price — which the
#: census already knows how to say, "no real book price" — rather than as
#: a wrong one. Override on the box with QB_MAX_GAME_PRICE_AGE (seconds)
#: rather than a deploy.
def _max_game_price_age() -> float:
    import os as _os
    try:
        return float(_os.environ.get("QB_MAX_GAME_PRICE_AGE") or 6 * 3600)
    except (TypeError, ValueError):
        return 6 * 3600.0


MAX_GAME_PRICE_AGE = 6 * 3600.0


#: The same ceiling for PLAYER markets, as its own knob.
#:
#: The first cut of this (2026-09-08, earlier the same day) gated the
#: game markets and deliberately left props dated-but-served, on the
#: argument that gating them the day before the opener would empty the
#: board on a declined cycle. Ethan's answer, repeated word for word:
#: "this could be our issue with not showing picks and shit bc we are
#: pulling the wrong lines. Also that can make us give fake and false
#: picks that can hurt us." A pick is a prop. A prop priced off a
#: payload from days ago is the false pick they mean, and an empty shelf
#: is the honest state of a board with no current price. So props answer
#: to a ceiling too — the same six hours by default, but a SEPARATE knob
#: (QB_MAX_PROP_PRICE_AGE), because the two are bought differently: game
#: lines refresh for three credits a slate, props for twelve a game, and
#: a box that can afford one cadence and not the other should be able to
#: say so without a deploy.
def _max_prop_price_age() -> float:
    import os as _os
    try:
        return float(_os.environ.get("QB_MAX_PROP_PRICE_AGE") or 6 * 3600)
    except (TypeError, ValueError):
        return 6 * 3600.0


MAX_PROP_PRICE_AGE = 6 * 3600.0


#: HOW OLD IS TOO OLD TO SHOW AT ALL — as against too old to BET, above.
#:
#: The ceilings above shipped 2026-09-08 as a single hard refusal at six
#: hours: past it, a game's markets and an event's player markets were
#: dropped outright. Hours later, the opener a day away:
#:
#:     "We have barely any moneylines show and barley and touchdowns
#:      shown. We need to fix that immediately."
#:
#: That is this refusal doing exactly what it was written to do, on a box
#: whose odds pull had not run inside six hours. A declined budget cycle,
#: spent credits or the pacer's own gap and EVERY game line and EVERY
#: touchdown quote disappears at once.
#:
#: THE ERROR WAS CONFLATING TWO QUESTIONS. A price from this morning is
#: not a WRONG price — it is a real quote that may have moved, and the
#: card already carries its age (`price_age_s`, drawn as a chip). "Too
#: old to stake" and "too old to put on the page" are different bars, and
#: collapsing them turned a labelling problem into an empty board, which
#: is its own way of being useless.
#:
#: So there are two now. Inside MAX_*_PRICE_AGE a row is FRESH and may be
#: recommended. Between that and this, the row SHOWS, carries its age,
#: and is marked `price_stale` so nothing downstream can present it as a
#: current recommendation. Past this, the number is too old to mean
#: anything about tonight and is dropped as before.
#:
#: Forty-eight hours because a line two days old is still recognisably
#: this week's market — Week 1 prices are hung on the Monday — while a
#: number older than that is describing a different injury report.
#: QB_MAX_GAME_PRICE_SHOW_AGE / QB_MAX_PROP_PRICE_SHOW_AGE override.
def _max_game_price_show_age() -> float:
    import os as _os
    try:
        return float(_os.environ.get("QB_MAX_GAME_PRICE_SHOW_AGE") or 48 * 3600)
    except (TypeError, ValueError):
        return 48 * 3600.0


def _max_prop_price_show_age() -> float:
    import os as _os
    try:
        return float(_os.environ.get("QB_MAX_PROP_PRICE_SHOW_AGE") or 48 * 3600)
    except (TypeError, ValueError):
        return 48 * 3600.0


MAX_GAME_PRICE_SHOW_AGE = 48 * 3600.0
MAX_PROP_PRICE_SHOW_AGE = 48 * 3600.0

# The Odds API uses full team names; nflverse uses abbreviations.
TEAM_ABBR = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
    "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
    "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
    "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX",
    "Kansas City Chiefs": "KC", "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC",
    "Los Angeles Rams": "LA", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
    "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
    "San Francisco 49ers": "SF", "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB",
    "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}

# The Odds API uses full team names; the MLB engine uses abbreviations.
MLB_TEAM_ABBR = {
    "Arizona Diamondbacks": "ARI", "Atlanta Braves": "ATL", "Baltimore Orioles": "BAL",
    "Boston Red Sox": "BOS", "Chicago Cubs": "CHC", "Chicago White Sox": "CWS",
    "Cincinnati Reds": "CIN", "Cleveland Guardians": "CLE", "Colorado Rockies": "COL",
    "Detroit Tigers": "DET", "Houston Astros": "HOU", "Kansas City Royals": "KC",
    "Los Angeles Angels": "LAA", "Los Angeles Dodgers": "LAD", "Miami Marlins": "MIA",
    "Milwaukee Brewers": "MIL", "Minnesota Twins": "MIN", "New York Mets": "NYM",
    "New York Yankees": "NYY", "Oakland Athletics": "OAK", "Athletics": "OAK",
    "Philadelphia Phillies": "PHI", "Pittsburgh Pirates": "PIT", "San Diego Padres": "SD",
    "San Francisco Giants": "SF", "Seattle Mariners": "SEA", "St. Louis Cardinals": "STL",
    "Tampa Bay Rays": "TBR", "Texas Rangers": "TEX", "Toronto Blue Jays": "TOR",
    "Washington Nationals": "WSH",
}

# Hoops market keys (engine.nba stat names) and team-name map.
WNBA_ODDS_TO_MARKET = {
    "player_points": "pts",
    "player_rebounds": "reb",
    "player_assists": "ast",
    "player_threes": "fg3m",
    # PRA is the WNBA spec's headline tier-1 market — it aggregates away
    # single-category noise, which is exactly what you want from a 44-game
    # season where one cold shooting night distorts a season average.
    # (Each market IS a credit on every event pulled — see SPORT_CONFIG's
    # billing note and `oddsbudget.EVENT_CREDITS`.)
    "player_points_rebounds_assists": "pra",
}
#: THE NBA'S, the same five and the three two-stat combos (Ethan's call,
#: 2026-10-13, runbook H: "Also add both from my calls, the CFB and nba
#: things" — answering "NBA points + rebounds, points + assists,
#: rebounds + assists?"). Three more credits on every NBA event pulled;
#: the WNBA's request is unchanged. Main lines only: their alternate
#: ladders were not part of the call.
NBA_ODDS_TO_MARKET = {**WNBA_ODDS_TO_MARKET,
                      "player_points_rebounds": "pts_reb",
                      "player_points_assists": "pts_ast",
                      "player_rebounds_assists": "reb_ast"}
#: STEALS, BLOCKS AND TURNOVERS (Ethan, 2026-10-14: "Do 1-7 and the ones
#: we download but don't use" — the box scores have carried them since
#: 2026-10-13 and no board priced them; `hoops.COUNTS`). Three more
#: credits on every NBA event pulled; the WNBA's request is unchanged.
#: Main lines only, like the combos. New keys, so they ride behind the
#: drop-and-retry guard and go first if an unnamed refusal comes back.
HOOPS_COUNT_ODDS_TO_MARKET = {"player_steals": "stl", "player_blocks": "blk",
                              "player_turnovers": "tov"}
NBA_ODDS_TO_MARKET = {**NBA_ODDS_TO_MARKET, **HOOPS_COUNT_ODDS_TO_MARKET}
UNPROVEN_MARKETS = UNPROVEN_MARKETS | frozenset(HOOPS_COUNT_ODDS_TO_MARKET)
NEWEST_ODDS_KEYS = NEWEST_ODDS_KEYS | frozenset(HOOPS_COUNT_ODDS_TO_MARKET)
UNPROVEN_MARKETS = UNPROVEN_MARKETS | frozenset(FIRST_BASKET_ODDS_TO_MARKET)
NEWEST_ODDS_KEYS = NEWEST_ODDS_KEYS | frozenset(FIRST_BASKET_ODDS_TO_MARKET)
UNPROVEN_MARKETS = UNPROVEN_MARKETS | frozenset(DOUBLES_ODDS_TO_MARKET)
NEWEST_ODDS_KEYS = NEWEST_ODDS_KEYS | frozenset(DOUBLES_ODDS_TO_MARKET)
#: THE NBA'S MARKETS ON TRIAL (14 December 2026, engine/hoops.TRIAL; the owner: "Add new markets like I've told u
#: before ... Just make sure we are still selecting winning bets"). Field goals made, free throws made and steals +
#: blocks, over/under, asked on a game's pulls inside its last six hours only (LATE_HOURS), as the doubles are:
#: about one pull a game where every pull would have been five or six, and the odds feed bills a market only where a
#: book posted it. The board prices them and keeps them off every pick until each one's own record at real prices
#: passes (engine/livebar.on_trial); a market whose test fails is not asked for again (`late_props`). The keys are
#: the feed's documented ones, unproven against it from here, so they ride behind the drop-and-retry guard, and an
#: unnamed refusal of an NBA request drops them before anything else: never the doubles' or first basket's. A refusal
#: is remembered under the league (`_trial_key`): "player_field_goals" is the NFL kickers' field goals too.
HOOPS_TRIAL_ODDS_TO_MARKET = {"player_field_goals": "fgm", "player_frees_made": "ftm",
                              "player_blocks_steals": "stl_blk"}
TRIAL_ODDS_KEYS = frozenset(HOOPS_TRIAL_ODDS_TO_MARKET)
UNPROVEN_MARKETS = UNPROVEN_MARKETS | TRIAL_ODDS_KEYS
NBA_TEAM_ABBR = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI",
    "Cleveland Cavaliers": "CLE", "Dallas Mavericks": "DAL",
    "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GSW", "Houston Rockets": "HOU",
    "Indiana Pacers": "IND", "LA Clippers": "LAC",
    "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL",
    "Memphis Grizzlies": "MEM", "Miami Heat": "MIA",
    "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NOP", "New York Knicks": "NYK",
    "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL",
    "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC",
    "San Antonio Spurs": "SAS", "Toronto Raptors": "TOR",
    "Utah Jazz": "UTA", "Washington Wizards": "WAS",
}

# Per-sport wiring: The Odds API sport key, market map, and team-name map.
WNBA_TEAM_ABBR = {
    "Atlanta Dream": "ATL", "Chicago Sky": "CHI", "Connecticut Sun": "CON",
    "Dallas Wings": "DAL", "Golden State Valkyries": "GSV",
    "Indiana Fever": "IND", "Las Vegas Aces": "LVA", "Los Angeles Sparks": "LAS",
    "Minnesota Lynx": "MIN", "New York Liberty": "NYL",
    "Phoenix Mercury": "PHX", "Portland Fire": "POR",
    "Seattle Storm": "SEA", "Toronto Tempo": "TOR",
    "Washington Mystics": "WAS",
}

SPORT_CONFIG = {
    # "scorers" are the Yes/No markets (anytime TD) requested alongside the
    # over/under props. BILLING: each entry is one more market on every
    # event call — the API bills per market per region — so adding one
    # raises an NFL event pull from 7 to 8 credits. Priced in on purpose:
    # the TD board cannot exist without the quote (see _long_shots).
    # …and NFL_ODDS_TO_MARKET, which is the shared four PLUS the
    # quarterback's touchdown market. College is measured out of it —
    # see the note on that constant.
    "nfl": {"sport_key": "americanfootball_nfl",
            "markets": NFL_ODDS_TO_MARKET, "teams": TEAM_ABBR,
            "scorers": NFL_SCORER_ODDS_TO_MARKET,
            # The shared four ladders and the NFL's own three (see
            # NFL_ALT_ODDS_KEYS); college's entry keeps the four.
            "alternates": NFL_ALT_ODDS_TO_MARKET},
    "mlb": {"sport_key": "baseball_mlb",
            "markets": MLB_ODDS_TO_MARKET, "teams": MLB_TEAM_ABBR,
            # The three ladders — see MLB_ALT_ODDS_TO_MARKET.
            "alternates": MLB_ALT_ODDS_TO_MARKET},
    "nba": {"sport_key": "basketball_nba",
            "markets": NBA_ODDS_TO_MARKET, "teams": NBA_TEAM_ABBR,
            # The first-basket market, the NBA's Long Shots (engine/firstbasket).
            "scorers": FIRST_BASKET_ODDS_TO_MARKET,
            # The double-double and triple-double (engine/nbadoubles), near tip
            # only (LATE_HOURS).
            "late": DOUBLES_ODDS_TO_MARKET,
            # The markets on trial, over/under, near tip only (HOOPS_TRIAL_ODDS_TO_MARKET).
            "late_props": HOOPS_TRIAL_ODDS_TO_MARKET,
            "alternates": HOOPS_ALT_ODDS_TO_MARKET},
    # Same markets and the same book keys; only the league and the team
    # names differ. The WNBA expanded twice in two years, so this map is
    # the 2026 field.
    "wnba": {"sport_key": "basketball_wnba",
             "markets": WNBA_ODDS_TO_MARKET, "teams": WNBA_TEAM_ABBR,
             "alternates": HOOPS_ALT_ODDS_TO_MARKET},
    # MMA events are one bout each; "teams" are fighter names, so the map is
    # identity (ufc_build reads the h2h payload directly).
    "ufc": {"sport_key": "mma_mixed_martial_arts", "markets": {}, "teams": {}},
    # COLLEGE FOOTBALL PRICES THE SAME FOUR PLAYER MARKETS THE NFL DOES,
    # under the same Odds API keys, because it is the same sport. It was
    # "full-game markets only" here until 2026-09-03 — which is not a bug
    # anyone introduced, it is a layer nobody had built: no college
    # yardage projection existed to price a quote against, so buying one
    # would have been paying for a number with nothing to compare it to.
    # `engine/cfb/props.py` and `engine/rankfit`'s college walk closed
    # that, and this is the feed catching up.
    #
    # BILLING, WHICH IS THE WHOLE REASON THIS IS NOT SIMPLY THE NFL'S
    # ENTRY: the meter charges per market per region on every event call,
    # and a college Saturday is sixty games where an NFL Sunday is
    # sixteen. Listing the markets here does NOT authorise a slate-wide
    # pull — nothing in this module walks a whole board of events for
    # player props; `cfb_build.attach_player_quotes` picks the games and
    # `oddsbudget.affordable_events` sets how many it may pick.
    #
    # The team map stays EMPTY on purpose. It is built at run time from
    # the ESPN feed instead — 134 schools is the kind of table that rots
    # the moment a conference reshuffles — and `apply_odds_to_slate`
    # prefers a slate's own team names over this table for exactly that
    # reason (see the WNBA note below). cfb_build passes the map it
    # derived into the parsers.
    "cfb": {"sport_key": "americanfootball_ncaaf",
            "markets": CFB_ODDS_TO_MARKET, "teams": {},
            "scorers": SCORER_ODDS_TO_MARKET,
            "alternates": ALT_ODDS_TO_MARKET},
    # MEN'S COLLEGE BASKETBALL (2026-11-13): the WNBA's request — the same
    # five player markets and their ladders — under the NCAA's key. The team
    # map stays EMPTY, as college football's does: 365 schools are joined at
    # run time from the slate's own names (`_slate_resolver`, the college
    # resolver `cfbdata.resolve_team`), never from a hand-written table.
    # BILLING: a college night is 60 to 150 games and this lists markets,
    # it does not authorise a slate-wide pull — `nba_build` hands the pull
    # only the games `oddsbudget.affordable_events` pays for.
    "cbb": {"sport_key": "basketball_ncaab",
            "markets": WNBA_ODDS_TO_MARKET, "teams": {},
            "alternates": HOOPS_ALT_ODDS_TO_MARKET},
    # Hockey (2026-10-03): the same three kinds — stat props, the Yes/No
    # scorer, the ladders. Player props bill per market per event, so an
    # NHL event is 12 markets; `oddsbudget` sets how many events.
    "nhl": {"sport_key": "icehockey_nhl",
            "markets": NHL_ODDS_TO_MARKET, "teams": NHL_TEAM_ABBR,
            "scorers": NHL_SCORER_ODDS_TO_MARKET,
            "alternates": NHL_ALT_ODDS_TO_MARKET},
}


# --- futures ----------------------------------------------------------------
#
# Futures live under their OWN sport keys, not as a market on the league's
# board — "who wins the World Series" is a different endpoint from "tonight's
# Mets game". One market, one region, so `_classify` bills each of these at
# ONE credit per call. Five sports pulled once a week is five credits a week,
# about twenty-two a month, against a 20,000-credit plan. Hockey (2026-10-03)
# rides the same weekly pull, last in line like every other NHL spend.
#
# That cheapness is the entire reason this is safe to automate, and it is
# also fragile: adding a second market or a second region to this call
# doubles it, and adding a per-event loop would multiply it by thirty. There
# is a test asserting the request stays one market and one region.
FUTURES_KEYS = {
    "nfl": "americanfootball_nfl_super_bowl_winner",
    "mlb": "baseball_mlb_world_series_winner",
    "nba": "basketball_nba_championship_winner",
    "cfb": "americanfootball_ncaaf_championship_winner",
    "nhl": "icehockey_nhl_championship_winner",
    # Men's college basketball's national title (2026-11-14): the same one
    # market and one region, one credit a pull, read beside the NCAA
    # tournament race's own title chances (engine/ncaarace.futures_from_race).
    "cbb": "basketball_ncaab_championship_winner",
}

#: A week. Futures are the slowest market a book runs — a division number
#: posted in March can sit untouched through a July injury — so pulling one
#: more often buys nothing and spends every time. The cache TTL IS the
#: cadence: within a week the call never reaches the wire.
FUTURES_TTL = 7 * 86400


class OddsAPIError(RuntimeError):
    pass


def _classify(url: str, cache_name: str) -> tuple[str, str, int, str]:
    """(kind, sport, credits, detail) for one paid call.

    Credits are the API's own billing rule — per market, per region, every
    ten books named counting as a region — read off the request that was
    actually sent, rather than an assumption about what a build usually asks
    for. Historical calls carry a large multiplier that
    only the-odds-api's meter knows exactly; the constant is the measured
    figure from harvest_odds.py's own note.
    """
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    markets = len([m for m in (q.get("markets") or [""])[0].split(",") if m])
    regions = len([r for r in (q.get("regions") or ["us"])[0].split(",") if r])
    # A call that names its books is billed for them instead: every
    # BOOKS_PER_REGION books count as one region (the note at DEFAULT_BOOKS).
    books = len([b for b in (q.get("bookmakers") or [""])[0].split(",") if b])
    if books:
        regions = -(-books // BOOKS_PER_REGION)
    per = max(1, markets) * max(1, regions)
    hist = "/historical/" in url
    if "events" in cache_name and "event_" not in cache_name:
        kind, cost = ("hist_events" if hist else "live_events"), (10 if hist else 1)
    elif cache_name.startswith(f"odds_{SLIP_LANE}_"):
        kind, cost = "slip_event", per
    elif "board" in cache_name:
        kind, cost = ("hist_board" if hist else "live_board"), per * (5 if hist else 1)
    else:
        kind, cost = ("hist_event" if hist else "live_event"), per * (5 if hist else 1)
    sport = ""
    for token in cache_name.replace(".json", "").split("_"):
        if token in ("nfl", "mlb", "nba", "wnba", "cfb", "ufc", "nhl", "cbb"):
            sport = token
            break
    return kind, sport, cost, cache_name


def _count(value) -> int | None:
    """A quota header as a whole number of credits, or None ("?", absent)."""
    try:
        n = int(float(str(value).strip()))
    except (TypeError, ValueError):
        return None
    return n if n >= 0 else None


def _url_key(url: str) -> str:
    """The apiKey this URL is carrying, so a result can be attributed to the
    key that paid for it."""
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    return (q.get("apiKey") or [""])[0]


def _with_key(url: str, key: str) -> str:
    """The same request, billed to a different key."""
    parts = urllib.parse.urlparse(url)
    q = urllib.parse.parse_qs(parts.query)
    q["apiKey"] = [key]
    return urllib.parse.urlunparse(
        parts._replace(query=urllib.parse.urlencode(q, doseq=True)))


def _next_key(after: str) -> str | None:
    """The next key on the ring with credits left, or None if that was the
    last one."""
    ring = api_keys()
    try:
        from ..oddsbudget import key_is_spent
    except Exception:
        return None
    try:
        start = ring.index(after) + 1
    except ValueError:
        start = 0
    for k in ring[start:]:
        if not key_is_spent(k):
            return k
    return None


def api_keys(explicit: str | None = None) -> list[str]:
    """Every key we can pay with, in the order to try them.

    A plan is a fixed monthly allowance, and running two of them is the
    cheapest way to double it — so the key is a RING rather than a single
    value. Accepted forms, all optional beyond the first::

        ODDS_API_KEY=aaa                 # the primary
        ODDS_API_KEY_2=bbb               # ...and as many numbered spares
        ODDS_API_KEY_3=ccc               #    as you like
        ODDS_API_KEYS=aaa,bbb,ccc        # or the whole ring on one line

    Order is the order given: the primary first, then 2, 3, and so on. An
    explicit key passed in code wins outright, because a caller asking for a
    specific key means it.
    """
    load_local_secrets()
    if explicit:
        return [explicit]
    ring: list[str] = []
    primary = os.environ.get("ODDS_API_KEY")
    if primary:
        ring.append(primary.strip())
    for extra in (os.environ.get("ODDS_API_KEYS") or "").split(","):
        if extra.strip():
            ring.append(extra.strip())
    i = 2
    while True:
        nxt = os.environ.get(f"ODDS_API_KEY_{i}")
        if not nxt:
            break
        ring.append(nxt.strip())
        i += 1
    seen, ordered = set(), []
    for k in ring:                       # first mention wins, no duplicates
        if k not in seen:
            seen.add(k)
            ordered.append(k)
    return ordered


def get_api_key(explicit: str | None = None) -> str:
    """The key to spend next: the SMALLEST live balance on the ring.

    Ethan, 2026-08-14, holding one 5,284-credit key and one 100,000-credit
    key: "use up the small key first."

    That was already happening, but only by accident — the ring is ordered
    by environment variable (``ODDS_API_KEY``, then ``_2``, ``_3``) and the
    small key happened to be the primary. Swap the two values and the
    behaviour silently inverts, draining the big plan while a nearly-empty
    one sits untouched. A preference nobody stated is a preference nobody
    can rely on, so it is a rule now.

    WHY SMALLEST-FIRST IS THE RIGHT POLICY. Plans refill on their own
    monthly cycles and a part-used small plan is the perishable one: credits
    left on it at the reset are gone. Draining it first converts the whole
    ring into "the big plan, plus whatever the small ones still had".

    A key we have never called is NOT spent — unknown is not zero — but it
    is also not known to be small, so it sorts after every measured key and
    behind ring order. That costs one cycle at most: `record_quota` writes a
    balance for every key the moment it is used, so a fresh ring follows
    environment order once and is sorted by real balances thereafter.

    If every key is known to be empty this still returns the first, so the
    caller gets the API's own "out of credits" answer rather than a guess
    from a state file that may be a month stale.
    """
    ring = api_keys(explicit)
    if not ring:
        # THE BOX'S KEY IS THERE, AND THIS USER CANNOT SEE IT (2026-11-14:
        # Ethan's `sudo -u qellys python3 futures_build.py cbb --odds` was
        # told to go and get a key). The service has /etc/qellys/env from
        # systemd; it is root's, mode 600, so a command run as the service's
        # user at a prompt reads none of it. Say that, and how to pass it.
        try:
            from ..secrets import system_env_hidden
            hidden = system_env_hidden()
        except Exception:                                   # noqa: BLE001
            hidden = False
        if hidden:
            raise OddsAPIError(
                "No Odds API key readable here: the box's key is in "
                "/etc/qellys/env, which only root can read, so a command run "
                "as the service's user does not see it. Pass it in front of "
                "the command: sudo -u qellys env $(sudo grep -E "
                "'^ODDS_API_KEY' /etc/qellys/env | xargs) python3 ..."
            )
        raise OddsAPIError(
            "No Odds API key. Set ODDS_API_KEY in the environment or in "
            "secrets.local (ODDS_API_KEY_2, _3 … add spares) — get a free "
            "key at https://the-odds-api.com."
        )
    try:
        from ..oddsbudget import key_is_spent, key_state
        live = [k for k in ring if not key_is_spent(k)]
        if not live:
            return ring[0]

        def _rank(item):
            i, k = item
            rem = key_state(k).get("remaining")
            # float("inf") for an unmeasured key: it goes last among live
            # keys, and ring position breaks every tie.
            return (float("inf") if rem is None else float(rem), i)

        return min(((i, k) for i, k in enumerate(live)), key=_rank)[1]
    except Exception:                    # budgeting must never block a fetch
        pass
    return ring[0]


def _key_for(explicit: str | None, cache_only: bool) -> str:
    """The key to spend next — or nothing at all, when nothing will be spent.

    THE ACCIDENT THIS EXISTS TO STOP, 2026-09-09, two hours before the
    season opener. A build run by hand could not see the box's key, and
    every fetch here resolved the key BEFORE it honoured `cache_only`. So
    a cache-only pass — which touches no network, spends no credit and
    only reads files already on disk — refused to read them, the build
    fell back to proxy lines, and a good NFL board with 173 matched props
    was republished with 286 props, none priced, and no game prices at
    all. It was reported as a warning ("Odds API unavailable — keeping
    proxy lines") on a run that had in fact just thrown the real prices
    away.

    A missing key means "you cannot BUY more odds". It has never meant
    "you may not read the odds you already bought", and any path where
    those two are the same sentence turns a lost environment variable —
    a hand-run build, a cron that drops its env, a container that starts
    before its secrets mount — into a wiped board.

    So the demand for a key moves to the moment of spending. `cache_only`
    gets an empty string, which builds a well-formed URL that `_request`
    never sends; if such a call does fall through to the wire it comes
    back unauthorised, raises `OddsAPIError`, and every caller here
    already handles that as "nothing cached".
    """
    try:
        return get_api_key(explicit)
    except OddsAPIError:
        if cache_only:
            return ""
        raise


# --- name matching ----------------------------------------------------------
_SUFFIX = re.compile(r"\b(jr|sr|ii|iii|iv|v)\b", re.I)


#: ONE ANSWER PER NAME (9 November). The answer depends on the string
#: alone, and the same few thousand names come through here over and over:
#: the settle pass's read of the snapshot file asked it of every wanted
#: row three times over, 2.8 µs a call, on a game night's million rows,
#: and every board joins its feeds on it. Each name is worked out once and
#: kept (a bounded number: a few MB at most).
@functools.lru_cache(maxsize=1 << 15)
def normalize_name(name: str) -> str:
    """Loose key for matching player names across sources (drops punctuation,
    suffixes, casing and accents so 'Amon-Ra St. Brown' == 'amon ra st brown'
    and 'Ronald Acuña Jr.' == 'ronald acuna').

    Accent folding matters more than it looks: the MLB feed spells names with
    diacritics and odds feeds often don't, so without it every Acuña, Ramírez
    and Suárez silently fails to join — real lines that were paid for simply
    never match their game logs.
    """
    import unicodedata
    s = unicodedata.normalize("NFKD", name)
    s = "".join(c for c in s if not unicodedata.combining(c))
    # BOTH APOSTROPHES. U+2019 (the typographic one) survives NFKD, so a
    # feed that writes "A\u2019ja Wilson" never joined a feed that writes
    # "A'ja Wilson" — the straight one was stripped and the curly one was
    # not, leaving "aja wilson" against "a\u2019ja wilson". That is why 100
    # of 105 stored WNBA photos still drew initials on 2026-08-10: the
    # ingest was fine and the JOIN was not. Same failure was waiting for
    # every O'Neale, D'Angelo and Ja'Marr on the other boards.
    s = s.lower().replace("-", " ").replace(".", " ")
    s = s.replace("'", "").replace("\u2019", "").replace("\u02bc", "")
    s = _SUFFIX.sub("", s)
    return re.sub(r"\s+", " ", s).strip()


# --- HTTP (captures quota headers) -----------------------------------------
@dataclass
class Quota:
    remaining: str = "?"
    used: str = "?"
    #: What THIS call cost by the API's own meter (`x-requests-last`).
    last: str = "?"
    #: The ask FAILED and what came back is the last copy kept, as old as its file. Whoever dates a price by "I have
    #: just bought it" asks this first (30 December 2026: a timed-out pull of a three-day-old copy priced college
    #: football's board as zero seconds old, and went into the live line's history as the price of that minute).
    stale: bool = False


def _a_quote(row, quotable) -> bool:
    """Is this row of a market one a price can be read from: a price a book could post, a line (where it has one) that
    is a number, names that are words?"""
    if not isinstance(row, dict) or not quotable(row.get("price")):
        return False
    if not all(row.get(k) is None or isinstance(row.get(k), str) for k in ("name", "description")):
        return False
    try:
        return row.get("point") is None or abs(float(row["point"])) < 1e6
    except (TypeError, ValueError):
        return False


def _readable(data):
    """A payload with every row that is no price left out, whichever call it answers.

    ONE ODD ROW WAS THE BOARD'S (30 December 2026, made to happen with a made-up feed). A price of 1, 0 or 1.91 (a
    market shut in another odds format) read as +1, "beat" the -110 beside it and was the best price on the game's
    card: the props' own shop refuses such a number (odds.is_quotable), the game lines never asked. A price in words,
    a line that is no number or an empty list stopped the build, and every free build after it until the next pull."""
    from ..odds import is_quotable
    inside = data.get("data") if isinstance(data, dict) and "data" in data else data
    if isinstance(inside, list):
        inside[:] = [ev for ev in inside if isinstance(ev, dict)]
    for ev in inside if isinstance(inside, list) else [inside]:
        if not isinstance(ev, dict) or "bookmakers" not in ev:
            continue
        ev["bookmakers"] = [b for b in (ev["bookmakers"] or []) if isinstance(b, dict)]
        for bm in ev["bookmakers"]:
            bm["markets"] = [m for m in (bm.get("markets") or []) if isinstance(m, dict)]
            for m in bm["markets"]:
                m["outcomes"] = [o for o in (m.get("outcomes") or []) if _a_quote(o, is_quotable)]
    return data


def _read_cached_json(path):
    """Parse a cache file, or None when missing/empty/corrupt — a broken
    cache is a MISS, not a raw JSONDecodeError thrown past every caller
    that only guards OddsAPIError."""
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def _not_prices(data, url: str, old=None) -> bool:
    """True for an answer that is not what ``url`` asks for, or that would wipe what the last one held.

    A 200 IS NOT ALWAYS PRICES (30 December 2026, made to happen with a made-up feed): an empty page, a page of HTML,
    half a page, or an error in place of a game's prices was written over the last good copy BEFORE it was read, and
    the reader then died of it (a JSONDecodeError, which no build catches), on that build and on every free one after
    it. One game is a dictionary with its list of books, a league is a list, the past comes under "data". And an EMPTY
    list never replaces one that still holds a game to come: a feed that has lost its games is not a night without any."""
    where = url.split("?")[0]
    if "/historical/" in where:
        return not isinstance(data, dict) or "data" not in data
    if "/events/" in where:
        return not isinstance(data, dict) or not isinstance(data.get("bookmakers"), list)
    if not isinstance(data, list):
        return data is None or where.endswith(("/odds", "/events"))
    return (not data and isinstance(old, list)
            and any(isinstance(e, dict) and starts_after(e, time.time()) for e in old))


def _keep(path, body: str) -> bool:
    """Write a fresh answer BESIDE the last good one, then swap it in, as `fetch.fetch_text` does: a full disk or a
    restart in the middle of the write leaves the last good prices whole. False when it could not be kept."""
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(body)
        os.replace(tmp, path)
        return True
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        return False


#: Written while the paid feed fails us, gone with its next answer: {"since", "at", "asks", "why"}. The owner hears of it
#: through engine/ownerdesk.feeds (30 December 2026: nothing on the box said that the feed had stopped).
DOWN_FILE = "paid_feed_down.json"            # not "odds_...": those files are read as prices


def _feed_failed(why: str) -> None:
    """Note an ask the feed itself failed: since when, the newest one, how many running, and why, without the key."""
    now, p = time.time(), CACHE_DIR / DOWN_FILE
    was = _read_cached_json(p) if p.exists() else None
    was = was if isinstance(was, dict) and isinstance(was.get("since"), (int, float)) else {}
    note = {"since": was.get("since", now), "at": now, "asks": int(was.get("asks") or 0) + 1,
            "why": re.sub(r"apiKey=[^&\s]+", "apiKey=…", why)[:200]}
    try:
        wholefile.put(p, json.dumps(note))
    except OSError as exc:
        print(f"  ⚠️  the odds feed's trouble could not be noted ({exc})")


def _last_copy(path, url: str, why: str) -> tuple | None:
    """The last good copy as the answer to an ask that failed, marked `Quota.stale` and said in the build's log; None
    when there is none to stand in."""
    _feed_failed(why)
    data = _read_cached_json(path) if path.exists() else None
    if data is None or _not_prices(data, url):
        return None
    print(f"  ⚠️  the odds feed failed ({why[:110]}): {path.name} answers with its last copy, "
          f"{(_path_age(path) or 0.0) / 60:.0f} min old")
    return _readable(data), Quota(stale=True)


def _request(url: str, cache_name: str, ttl: int = 300,
             timeout: int = 30, cache_only: bool = False) -> tuple[object, Quota]:
    """GET JSON with a short cache. Returns (parsed_json, quota).

    ``cache_only`` serves the cached copy at ANY age and never touches the
    network — the zero-cost path that lets every refresh cycle keep the last
    paid pull's real prices instead of overwriting them with proxies. Raises
    when nothing is cached yet.

    The API key is only ever in the URL, never in the cache filename.
    """
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / cache_name
    if cache_only:
        cached = _read_cached_json(path) if path.exists() else None
        if cached is not None and not _not_prices(cached, url):
            return _readable(cached), Quota()
        raise OddsAPIError(f"no cached odds yet for {cache_name}")
    if path.exists() and 0 <= time.time() - path.stat().st_mtime < ttl:         # 0 <= : see fetch.fetch_text
        fresh = _read_cached_json(path)
        if fresh is not None and not _not_prices(fresh, url):
            return _readable(fresh), Quota()

    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            quota = Quota(
                remaining=resp.headers.get("x-requests-remaining", "?"),
                used=resp.headers.get("x-requests-used", "?"),
                last=resp.headers.get("x-requests-last", "?"),
            )
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        why = f"Odds API HTTP {exc.code}: {detail}"
        if exc.code in (401, 403):
            why = f"Odds API auth/quota error {exc.code}: {detail}"
            # A spent quota comes back as a 401 with no remaining-header, so
            # record it explicitly — otherwise the budgeter keeps believing the
            # assumed balance and retries a call that cannot succeed.
            if "OUT_OF_USAGE_CREDITS" in detail or "quota has been reached" in detail:
                spent = _url_key(url)
                try:
                    from ..oddsbudget import mark_key_spent
                    mark_key_spent(spent)
                except Exception:
                    pass
                # A ring exists so that one empty plan is not the end of the
                # night. Swap in the next key with credits and retry the same
                # request — the call cost nothing, because it was refused.
                nxt = _next_key(spent)
                if nxt:
                    return _request(_with_key(url, nxt), cache_name, ttl=ttl,
                                    timeout=timeout, cache_only=cache_only)
                why = (
                    "Every Odds API key is out of credits. Real book lines are "
                    "unavailable until a plan resets; scores, projections and "
                    "the rest of the app keep working. Add another key as "
                    "ODDS_API_KEY_2 in secrets.local, or see the-odds-api.com "
                    "for your reset date."
                )
        # THE FEED'S TROUBLE IS NOT AN EMPTY BOARD (30 December 2026). No answer at all fell back on the last copy;
        # a refusal (busy, down, out of credits) raised past it, so one failed ask took every price off college
        # football's board and the newest lines off the others with a good copy minutes old on the disk. An answer
        # about the REQUEST (a game that is gone, a market it does not know) is the caller's to handle, as before.
        kept = (_last_copy(path, url, why)
                if exc.code in (401, 403, 429) or exc.code >= 500 else None)
        if kept is not None:
            return kept
        raise OddsAPIError(why) from exc
    except Exception as exc:
        kept = _last_copy(path, url, str(exc) or type(exc).__name__)     # offline: the last copy, with its age
        if kept is not None:
            return kept
        raise OddsAPIError(f"Odds API request failed: {exc}") from exc

    # READ BEFORE IT IS KEPT (`_not_prices`): anything but prices is an ask that failed, answered like one.
    last = _read_cached_json(path) if path.exists() else None
    try:
        data = json.loads(body)
    except ValueError:
        data = None
    if _not_prices(data, url, last):
        why = f"Odds API answered with something that is not prices, it starts {body.strip()[:60]!r}"
        kept = _last_copy(path, url, why)
        if kept is not None:
            return kept
        raise OddsAPIError(why)
    if "includeLinks=true" in url:
        # BET IT (engine/betlinks): the bet-slip links go to their own small
        # sidecar and the paid cache keeps the body without them.
        from .. import betlinks
        body = betlinks.bank(body, cache_name, cache_dir=CACHE_DIR)
    if (CACHE_DIR / DOWN_FILE).exists():
        (CACHE_DIR / DOWN_FILE).unlink(missing_ok=True)      # it answers again
    if _keep(path, body):
        _name_pull(cache_name)
    # Record what the API says is left so the budgeter schedules against the
    # real account rather than an assumption.
    #
    # …AND WHAT IT CHARGED FOR THIS CALL. The ledger priced every call with
    # `_classify`'s formula, and on 2026-10-30 the month did not add up: the
    # API reported ~99,400 credits used since the 1st against ~55,000 in
    # the ledger. The API states each call's cost in `x-requests-last`; the
    # ledger now books that, and keeps the formula's figure beside it
    # (`est`) so the gap can be read (`oddsbudget.billing_check`).
    try:
        from ..oddsbudget import record_quota, log_spend
        record_quota(quota.remaining, quota.used, key=_url_key(url))
        kind, sport, est, detail = _classify(url, cache_name)
        billed = _count(quota.last)
        log_spend(kind, sport, est if billed is None else billed, detail,
                  est=est, billed=billed is not None, used=_count(quota.used))
    except Exception:      # budgeting must never break a fetch
        pass
    return _readable(json.loads(body)), quota


# --- endpoints --------------------------------------------------------------
def list_events(api_key: str | None = None, ttl: int = 300,
                sport: str = "nfl", cache_only: bool = False) -> list[dict]:
    """Upcoming events for a sport. FREE — event lists do not count against
    the credit quota, which is what makes the fallback below affordable.

    AN EMPTY CACHED LIST IS A MISS, NOT AN ANSWER, and that distinction is
    the whole bug this fixes. `cache_only` serves a cached copy at ANY age
    and only raises when the file is absent — so an empty list is returned
    happily forever. For a sport with a continuous season that is harmless;
    for UFC it is fatal:

      * between cards — most of any week — this endpoint legitimately
        returns [], and that [] gets cached;
      * every later read is `cache_only`, gets the stale [], and never goes
        to the wire, because [] is not an exception;
      * `ufc_dossiers.card_fighters` therefore finds no fighters, the
        auto-drafter returns early, and no dossier is ever written;
      * when a card finally is priced, every bout hits "no dossier, no bet".

    Measured: a thirty-day-old empty file was served without complaint.
    Two cards in a row produced no bets and no data, which is exactly what
    that chain does. It is the same knot `refresh_ufc` untied for the BUILD
    — a thing that can only be read from a cache nothing seeds — left tied
    on the event list.

    So: entries in the cache are trusted; an empty one goes to the wire. A
    caller asking for cache_only is asking not to SPEND, and this costs
    nothing.
    """
    key = _key_for(api_key, cache_only)
    sport_key = SPORT_CONFIG[sport]["sport_key"]
    url = f"{ODDS_BASE}/sports/{sport_key}/events?{urllib.parse.urlencode({'apiKey': key})}"
    if cache_only:
        try:
            data, _ = _request(url, f"odds_events_{sport}.json", ttl=ttl,
                               cache_only=True)
            if data:
                return data
        except OddsAPIError:
            pass                      # nothing cached — same as an empty one
        try:
            data, _ = _request(url, f"odds_events_{sport}.json", ttl=ttl)
            return data
        except OddsAPIError:
            return []                 # offline: an empty card, as before
    try:
        data, _ = _request(url, f"odds_events_{sport}.json", ttl=ttl,
                           cache_only=False)
    except OddsAPIError:
        # A list this old still names the night's games; without it no price already paid for finds its game.
        try:
            data, _ = _request(url, f"odds_events_{sport}.json", ttl=ttl, cache_only=True)
        except OddsAPIError:
            data = None
        if data is None:
            raise
    return data


def _ask_for_links(params: dict) -> None:
    """The books' own bet-slip links on the same call (engine/betlinks).
    Billed per market per region like everything else, so asking is free;
    QB_BET_LINKS=0 stops it."""
    from .. import betlinks
    if betlinks.enabled():
        params["includeLinks"] = "true"


def fetch_sport_odds(sport: str, api_key: str | None = None,
                     markets: list[str] | None = None,
                     books: list[str] | None = None,
                     ttl: int = 600, cache_only: bool = False,
                     cache_tag: str = "") -> tuple[list, Quota]:
    """Every game's full-game lines in ONE request.

    The event-scoped endpoint above costs a request per game, which is the
    right trade for player props (they only exist per event). Full-game
    markets don't: this endpoint returns h2h/spreads/totals for the whole
    board for the price of one call per market. On a 60-game college
    Saturday that is the difference between three credits and sixty, and
    the budget pacer would simply never authorise sixty.

    ``cache_tag`` separates callers asking for DIFFERENT market sets. The
    cache is keyed by sport alone, so a one-market live pull and a
    three-market board pull would otherwise overwrite each other: the
    board would read back a payload with no spreads or totals in it and
    conclude the books had stopped posting them. Callers narrowing the
    market list must pass a tag.
    """
    key = _key_for(api_key, cache_only)
    cfg = SPORT_CONFIG[sport]
    params = {
        "apiKey": key,
        "regions": "us",
        "markets": ",".join(markets or ["h2h", "spreads", "totals"]),
        "oddsFormat": "american",
        "bookmakers": ",".join(books or DEFAULT_BOOKS),
    }
    _ask_for_links(params)
    url = (f"{ODDS_BASE}/sports/{cfg['sport_key']}/odds"
           f"?{urllib.parse.urlencode(params)}")
    name = f"odds_board_{sport}{('_' + cache_tag) if cache_tag else ''}.json"
    data, quota = _request(url, name, ttl=ttl, cache_only=cache_only)
    return (data if isinstance(data, list) else []), quota


def fetch_outrights(sport: str, api_key: str | None = None,
                    ttl: int = FUTURES_TTL, cache_only: bool = False
                    ) -> tuple[list, Quota]:
    """One league's championship futures, in one request.

    Deliberately narrow: a single market and a single region, which is what
    keeps this at one credit. The bookmaker list is NOT pinned — futures are
    posted by fewer books than game lines, and asking for a fixed five can
    come back empty while three others are pricing it.
    """
    key = _key_for(api_key, cache_only)
    sport_key = FUTURES_KEYS.get(sport)
    if not sport_key:
        return [], Quota()
    params = {"apiKey": key, "regions": "us", "markets": "outrights",
              "oddsFormat": "american"}
    url = f"{ODDS_BASE}/sports/{sport_key}/odds?{urllib.parse.urlencode(params)}"
    data, quota = _request(url, f"odds_board_futures_{sport}.json", ttl=ttl,
                           cache_only=cache_only)
    return (data if isinstance(data, list) else []), quota


def parse_outrights(payload: list, teams: dict | None = None) -> dict:
    """``{team: {"odds", "book", "implied"}}`` — the best price per team.

    Books name a futures runner in full ("Los Angeles Dodgers"), so the
    league's name map converts it to the abbreviation the rest of the
    system uses. A runner we cannot map is DROPPED rather than guessed at:
    a mis-mapped futures price is attached to the wrong team's projection,
    which is worse than showing no price at all.
    """
    teams = teams or {}
    best: dict[str, dict] = {}
    for event in payload or []:
        for bk in event.get("bookmakers", []) or []:
            for mkt in bk.get("markets", []) or []:
                if mkt.get("key") != "outrights":
                    continue
                for o in mkt.get("outcomes", []) or []:
                    name = o.get("name") or ""
                    abbr = teams.get(name) or _futures_abbr(name, teams)
                    price = o.get("price")
                    if not abbr or price is None:
                        continue
                    price = int(price)
                    cur = best.get(abbr)
                    # Best price for the bettor: the longest number.
                    if cur is None or _dec(price) > _dec(cur["odds"]):
                        best[abbr] = {"odds": price,
                                      "book": bk.get("title") or bk.get("key", ""),
                                      "implied": round(1.0 / _dec(price), 4)}
    return best


def _dec(american: int) -> float:
    a = int(american)
    return 1.0 + (a / 100.0 if a > 0 else 100.0 / abs(a))


def _futures_abbr(name: str, teams: dict) -> str:
    """Last-resort match on a normalised team name.

    College football has no static map at all and the pro leagues rename
    the odd franchise, so an exact-key lookup alone would silently drop
    runners. Still exact once normalised — nothing fuzzy, because a futures
    price on the wrong team is worse than no price.
    """
    def key(s: str) -> str:
        return "".join(c for c in (s or "").lower() if c.isalnum())
    want = key(name)
    for full, abbr in teams.items():
        if key(full) == want:
            return abbr
    return ""


def _trial_key(sport: str, key: str) -> str:
    """How a refused market on trial is remembered (`REJECTED_MARKETS`): under its league, since a key can name a
    different market in another (the NBA's field goals made and the NFL kickers' field goals share one)."""
    return f"{sport}:{key}"


def fetch_event_odds(event_id: str, api_key: str | None = None,
                     markets: list[str] | None = None,
                     books: list[str] | None = None,
                     ttl: int = 300, sport: str = "nfl",
                     cache_only: bool = False, lane: str = "") -> tuple[dict, Quota]:
    key = _key_for(api_key, cache_only)
    cfg = SPORT_CONFIG[sport]
    asked = list(markets or cfg["markets"])
    # A key this process has already seen refused is not asked for again. A market on trial is remembered under its
    # league (`_trial_key`): the NBA's field-goals key is the NFL kickers' too, and one league's refusal must never
    # cost the other its market.
    trial = set(cfg.get("late_props") or {})
    markets = [m for m in asked
               if (_trial_key(sport, m) if m in trial else m) not in REJECTED_MARKETS] or asked
    books = books or DEFAULT_BOOKS
    params = {
        "apiKey": key,
        "regions": "us",
        "markets": ",".join(markets),
        "oddsFormat": "american",
        "bookmakers": ",".join(books),
    }
    _ask_for_links(params)
    url = (f"{ODDS_BASE}/sports/{cfg['sport_key']}/events/{event_id}/odds"
           f"?{urllib.parse.urlencode(params)}")
    # THE CACHE NAME CARRIES WHAT THE REQUEST ASKED FOR, and it did not.
    # Two failures shared one filename:
    #
    #   * A NARROWED MARKET LIST cached under the same key as a full one
    #     serves the narrow payload back to the full request for the rest
    #     of the TTL — a board reading it concludes the books stopped
    #     posting the markets it never asked for. `fetch_sport_odds` has
    #     guarded this with `cache_tag` since the live pull and the board
    #     pull started disagreeing, and `oddshistory` with an md5; this
    #     endpoint never did, because until college football pulled TWO
    #     different market sets per event no caller made two different
    #     requests for the same event.
    #
    #   * THE SPORT WAS MISSING, so `_classify`'s attribution loop — it
    #     scans the cache name for a league token — found none and
    #     journalled every event-scoped call ever made under sport "".
    #     Every credit spent on player props, in any league, unattributed.
    #
    # A stable digest rather than the market list itself: the list is
    # long, the filename is not, and the request is what has to be
    # distinguished rather than described.
    try:
        return _request(url, event_cache_name(event_id, markets, books, sport, lane),
                        ttl=ttl, cache_only=cache_only)
    except OddsAPIError as exc:
        # ONE BAD KEY COSTS ONE CALL, NEVER THE EVENT. Every market goes
        # in one `markets=` parameter, so a key the API will not serve
        # used to fail the whole event — every market, every game — and
        # on 2026-09-10 that emptied both NFL boards inside a rebuild.
        # The keys the error names are dropped; an error that names none
        # drops the unproven ones; the drop is remembered for the rest
        # of the process so the next event never asks again.
        if cache_only or len(markets) < 2:
            raise
        text = str(exc)
        bad = [m for m in markets if m in text]
        if not bad and ("422" in text or "INVALID_MARKET" in text.upper()
                        or "market" in text.lower()):
            # NEWEST FIRST (2026-10-10). Passing touchdowns, the volume
            # markets and interceptions have been served since September;
            # an unnamed refusal the day five new keys went on is about the
            # new keys, so they go first, and the older ones only if the
            # request still fails without them. The NFL's three new ladders
            # (2026-10-12) join that group rather than going first on their
            # own: one refused call, not one per generation of keys.
            bad = ([m for m in markets if m in trial]
                   or [m for m in markets if m in NEWEST_ODDS_KEYS]
                   or [m for m in markets if m in UNPROVEN_MARKETS])
        if not bad or len(bad) >= len(markets):
            raise
        REJECTED_MARKETS.update(_trial_key(sport, m) if m in trial else m for m in bad)
        kept = [m for m in markets if m not in bad]
        return fetch_event_odds(event_id, api_key, markets=kept, books=books,
                                ttl=ttl, sport=sport, cache_only=cache_only, lane=lane)


#: The parlay checker's own pulls (engine/slipodds, 2026-10-14): a slip's
#: markets on one game, cached apart from the board's and journalled as
#: their own kind ("slip_event"), so their daily cap can be counted.
SLIP_LANE = "slip"


def event_cache_name(event_id: str, markets: list[str] | None = None,
                     books: list[str] | None = None,
                     sport: str = "nfl", lane: str = "") -> str:
    """The cache filename one event-odds request writes and reads.

    ONE DEFINITION, because a second reader now needs it.
    `event_cache_age` below answers "how old is the payload this call
    would serve", and it can only answer honestly by naming the same
    file `fetch_event_odds` names. Re-deriving the digest at the call
    site would work until the day one of the two changed.
    """
    markets = markets or list(SPORT_CONFIG[sport]["markets"])
    books = books or DEFAULT_BOOKS
    spec = ",".join(sorted(markets)) + "|" + ",".join(sorted(books))
    tag = hashlib.md5(spec.encode()).hexdigest()[:8]
    head = f"odds_{lane}_event" if lane else "odds_event"
    return f"{head}_{sport}_{event_id}_{tag}.json"


#: THE EVENT PULLS' NAMES, IN A FOLDER OF THEIR OWN (29 December 2026). data/cache holds every odds file ever bought
#: and every other page ever fetched, so finding one league's event pulls there lists all of it: the college
#: basketball board spent 33 seconds on it on the morning of 28 December to say what the books had posted for a few
#: games. The bet links had the same trouble (engine/betlinks, 14 December). `_request` leaves an empty file of the
#: same name in data/cache/pulls/ after each event pull it writes, and a reader lists those (`event_pulls`). The pulls
#: are kept for good (they are paid for), so their names are too.
EVENT_PULL = "odds_event_"
PULLS_DIR = "pulls"
#: Left once the pulls bought before the folder was there have their names in it.
PULLS_NAMED = ".named"


def _name_pull(cache_name: str) -> None:
    """Leave an event pull's name where `event_pulls` looks. Where it cannot be left, the word that every pull has its
    name goes too, so the next reader lists the whole cache again rather than miss the pull. Never raises."""
    if not cache_name.startswith(EVENT_PULL):
        return
    folder = CACHE_DIR / PULLS_DIR
    try:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / cache_name).touch()
    except OSError:
        try:
            (folder / PULLS_NAMED).unlink()
        except OSError:
            pass


def _name_every_pull(root) -> bool:
    """List the whole cache once and leave a name, dated as the pull is, for every event pull in it. True when all of
    them have one. Safe beside a pull landing at the same time: a name already there is the newer one, and stays."""
    folder = root / PULLS_DIR
    try:
        folder.mkdir(exist_ok=True)
        with os.scandir(root) as it:
            for e in it:
                if not (e.name.startswith(EVENT_PULL) and e.name.endswith(".json")):
                    continue
                try:
                    when = e.stat()
                    os.close(os.open(folder / e.name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644))
                except (FileExistsError, FileNotFoundError):
                    continue
                os.utime(folder / e.name, ns=(when.st_atime_ns, when.st_mtime_ns))
        (folder / PULLS_NAMED).touch()
        return True
    except OSError:
        return False


def event_pulls(sport: str, since: float | None = None, cache_dir=None, event_id: str = "") -> list:
    """The paths of a league's cached event pulls (``event_id``: that event's), off their names' own folder; with
    ``since`` (epoch seconds), those named at or after it (a pull is never newer than its name). The whole cache is
    listed on the first call on a box, and on every call only where the names cannot be kept. A folder given by hand
    is listed as it stands: only `_request` leaves names, and it writes to the fetch cache alone."""
    root = Path(cache_dir) if cache_dir else CACHE_DIR
    folder = root / PULLS_DIR
    head = f"{EVENT_PULL}{sport}_" + (f"{event_id}_" if event_id else "")
    out = []
    try:
        named = not cache_dir and (((folder / PULLS_NAMED).exists() and os.access(folder, os.W_OK))
                                   or _name_every_pull(root))
        with os.scandir(folder if named else root) as it:
            for e in it:
                if not (e.name.startswith(head) and e.name.endswith(".json")):
                    continue
                try:
                    if since is None or e.stat().st_mtime >= since:
                        out.append(root / e.name)
                except OSError:                              # gone between the listing and the look
                    continue
    except OSError:
        pass
    return out


def newest_event_cache(event_id: str, sport: str = "nfl"):
    """The newest cached payload for this event under ANY market list, as
    ``(path, payload)``, or ``(None, None)``.

    THE DEPLOY-DAY MISS, GENERALISED. The cache file is named by the
    market list (`event_cache_name`), so the first cached rebuild after
    the request changes finds nothing under the new name while the last
    paid pull's payload sits beside it. The 09-07 fallback tried one
    other name — the list without the ladders — which covered the day
    the ladders shipped and nothing else. On 2026-09-14 the NFL request
    gained `player_pass_tds`, both names changed at once, every NFL
    event missed its cache, every prop fell to a proxy, and the Monday
    board showed one moneyline. Ethan: "we are now only showing a money
    line for the Chiefs game tonight ... there's no rushing props or
    passing props receiving props or anything like that."

    A payload bought with a different market list is still real prices
    for the markets it carries. Serve the newest one; the markets it
    lacks stay unpriced until the next paid pull, and the file's own
    age dates it (see `apply_odds_to_slate`).

    FOUND BY NAME (29 December 2026, `event_pulls`). A cached rebuild asks this for every game on its slate it never
    bought, and each ask listed the whole paid cache to say there was nothing: on a night with most of the games
    unbought, once a game, every build.
    """
    best = None
    for path in event_pulls(sport, event_id=event_id):
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if best is None or mtime > best[0]:
            best = (mtime, path)
    if best is None:
        return None, None
    payload = _readable(_read_cached_json(best[1]))
    return (best[1], payload) if isinstance(payload, dict) else (None, None)


def sport_cache_age(sport: str = "nfl", cache_tag: str = "",
                    now: float | None = None) -> float | None:
    """Seconds since the whole-slate odds payload was written, or None.

    The board-level twin of `event_cache_age`: `fetch_sport_odds` writes
    one file for the entire slate, so one age dates every game price that
    pull attached.
    """
    path = CACHE_DIR / f"odds_board_{sport}{('_' + cache_tag) if cache_tag else ''}.json"
    try:
        return max(0.0, (now if now is not None else time.time())
                   - path.stat().st_mtime)
    except OSError:
        return None


def price_is_current(age: float | None, now_max: float | None = None) -> bool:
    """May a payload this old price a GAME market? See MAX_GAME_PRICE_AGE.

    An age of None is a payload that was just fetched (nothing cached to
    date), which is current by construction — the caller has the bytes in
    hand.
    """
    if age is None:
        return True
    return float(age) <= (now_max if now_max is not None else _max_game_price_age())


def price_is_showable(age: float | None, now_max: float | None = None) -> bool:
    """May a payload this old go on the page AT ALL?

    The wider of the two ceilings — see MAX_GAME_PRICE_SHOW_AGE. A row
    between this and `price_is_current` shows with its age on it and is
    marked `price_stale`; past this it is dropped.
    """
    if age is None:
        return True
    return float(age) <= (now_max if now_max is not None
                          else _max_game_price_show_age())


def _path_age(path, now: float | None = None) -> float | None:
    """Seconds since ``path`` was written, or None when it cannot be read."""
    try:
        return max(0.0, (now if now is not None else time.time())
                   - path.stat().st_mtime)
    except (OSError, AttributeError):
        return None


def player_price_stamp(game) -> dict:
    """``{"price_age_s", "priced_from"}`` of a PLAYER's price in this game.

    His price comes off the event's own payload (``props_age_s``). The game's stamp is that one's only until the
    whole-slate pull brings newer game lines, and that pull is three credits and far more frequent: until 30 December
    2026 an NFL prop bought nine hours ago said "priced 12m ago", the game lines' age, and the leagues that make their
    rows away from the slate said nothing, which `potd._price_is_stale` reads as just bought."""
    age = getattr(game, "props_age_s", None)
    if age is not None:
        return {"price_age_s": age, "priced_from": "event"}
    return {"price_age_s": getattr(game, "price_age_s", None), "priced_from": getattr(game, "priced_from", "") or ""}


def game_price_stamp(game) -> dict:
    """``{"price_age_s", "price_stale"}`` of the GAME's own lines, for its card on the board.

    Only the NFL's carried it. On lines 30 hours old no hoops, hockey, college or baseball game said so: its page never
    warned the reader, and engine/lineopen, told nothing, took them for the last line before the game, which the
    journal keeps as the close (30 December 2026)."""
    return {"price_age_s": getattr(game, "price_age_s", None), "price_stale": bool(getattr(game, "price_stale", False))}


def stamp_player_rows(rows, games) -> int:
    """Every priced row of ``rows`` takes its game's `player_price_stamp`, by its club; how many did."""
    by_club = {t: g for g in games or [] for t in (g.home, g.away) if t}
    n = 0
    for r in rows or []:
        game = by_club.get(r.get("team"))
        if game is not None and r.get("has_market") is not False:
            r.update(player_price_stamp(game))
            n += 1
    return n


def event_cache_age(event_id: str, markets: list[str] | None = None,
                    books: list[str] | None = None, sport: str = "nfl",
                    now: float | None = None) -> float | None:
    """Seconds since this event's cached payload was written, or None.

    `_request` with ``cache_only`` "serves the cached copy at ANY age and
    never touches the network", which is the whole point of the free tier
    — the last paid pull's real prices beat proxies. What it costs is the
    ability to tell a price that is WRONG from a price that is OLD, and
    Ethan has now hit that twice:

      2026-09-03  "The lines on the most likely best bet page ... are
                  completely wrong so we are giving bad bets."  The
                  arithmetic checked out end to end; the board simply
                  could not say the prices were three hours behind.
      2026-09-04  "Cam Edward's ... has a -300 line too score a touchdown
                  but on our site we are showing -155."

    The board-level `priced_at` stamp dates the last PULL. It does not
    date the quote beside a row: college buys player markets for at most
    `cfb_build.PLAYER_EVENT_CAP` games a cycle, ordered by attention
    tier, and every other game keeps whatever the last pull that reached
    it left on disk. This is how old that actually is.

    None when nothing is cached — an unpriceable game and a stale one are
    different facts and must not share an answer.
    """
    path = CACHE_DIR / event_cache_name(event_id, markets, books, sport)
    try:
        return max(0.0, (now if now is not None else time.time())
                   - path.stat().st_mtime)
    except OSError:
        return None


# --- parsing (pure; unit-tested without network) ----------------------------
def parse_event_lines(event_json: dict,
                      market_map: dict | None = None) -> dict[tuple[str, str], list[SportsbookLine]]:
    """Turn one event's odds payload into {(norm_player, market): [lines]}.

    Only the OVER outcome carries the odds we bet; we pair it with the matching
    UNDER price (same book, line) so the de-vig has both sides. ``market_map``
    selects the sport's Odds-API market keys (defaults to NFL).

    Reference-only books are left out: nobody here can bet them, so their
    lines must never be shopped as "the price to take". Their pair is read
    out separately by :func:`parse_event_sharp_lines`."""
    return _parse_lines(event_json, market_map, sharp=False)


def parse_event_sharp_lines(event_json: dict,
                            market_map: dict | None = None) -> dict[tuple[str, str], list[SportsbookLine]]:
    """The SHARP book's prop pairs, ``{(norm_player, market): [lines]}``.

    The same shape as :func:`parse_event_lines` and the same pairing,
    from the books that one skips. A sharp two-sided quote at a line is
    the anchor `betting.evaluate_prop` prices a soft book's number
    against — one book disagreeing with a sharper one, no model in it —
    exactly what `oddsapi` attaches to a `Game` as ``sharp_*`` for the
    game markets and what the football boards stake there. Empty when
    the sharp book quoted no props in the event, which is the common case
    outside the main markets: nothing changes, the model card prices."""
    return _parse_lines(event_json, market_map, sharp=True)


def _parse_lines(event_json: dict, market_map: dict | None,
                 sharp: bool) -> dict[tuple[str, str], list[SportsbookLine]]:
    market_map = market_map or ODDS_TO_MARKET
    out: dict[tuple[str, str], list[SportsbookLine]] = {}
    for bm in event_json.get("bookmakers", []):
        book_key = bm.get("key", "")
        if (book_key in SHARP_BOOKS) != sharp:
            continue
        book = BOOK_TITLES.get(book_key, book_key)
        for mkt in bm.get("markets", []):
            market = market_map.get(mkt.get("key", ""))
            if not market:
                continue
            stamp = str(mkt.get("last_update") or bm.get("last_update") or "")
            # Index outcomes by (player, point) to pair Over/Under prices.
            overs: dict[tuple[str, float], int] = {}
            unders: dict[tuple[str, float], int] = {}
            for o in mkt.get("outcomes", []):
                player = o.get("description", "")
                point = o.get("point")
                price = o.get("price")
                if player is None or point is None or price is None:
                    continue
                side = (o.get("name") or "").lower()
                if side == "over":
                    overs[(player, float(point))] = int(price)
                elif side == "under":
                    unders[(player, float(point))] = int(price)
            for (player, point), over_price in overs.items():
                # NO fabricated opposite side: many prop markets (home runs
                # especially) are quoted Over-only, and inventing an under at
                # -110 manufactured huge fake edges on bets nobody can place.
                # 0 = "not offered".
                under_price = unders.get((player, point), 0)
                key = (normalize_name(player), market)
                out.setdefault(key, []).append(SportsbookLine(
                    book=book, line=float(point),
                    over_odds=over_price, under_odds=under_price, updated=stamp,
                ))
    return out


def parse_event_players(event_json: dict,
                        market_map: dict | None = None) -> dict[tuple[str, str], str]:
    """Every player the books have priced in this event:
    ``{(norm_player, market): display_name}``.

    The book's posted menu is the market's own statement of who is expected
    to play tonight — the roster source that never waits for an official
    lineup card."""
    market_map = market_map or ODDS_TO_MARKET
    out: dict[tuple[str, str], str] = {}
    for bm in event_json.get("bookmakers", []):
        if bm.get("key", "") in SHARP_BOOKS:
            continue
        for mkt in bm.get("markets", []):
            market = market_map.get(mkt.get("key", ""))
            if not market:
                continue
            for o in mkt.get("outcomes", []):
                player = o.get("description")
                if player:
                    out.setdefault((normalize_name(player), market), player)
    return out


def parse_event_h2h(event_json: dict, team_map: dict) -> dict[str, int]:
    """Extract the best moneyline (American odds) per team from an event payload.

    The ``h2h`` market rides in the same event-odds response as the player
    props, so this costs no extra request. For each team we keep the most
    bettor-friendly price across books (higher American odds = better payout,
    which is monotonic across the sign boundary)."""
    best: dict[str, int] = {}
    # one walk with the book that names it (`_h2h_quotes`), a main book's wherever one quotes the game
    for abbr, price, _title in _h2h_quotes(event_json, team_map):
        if abbr not in best or price > best[abbr]:
            best[abbr] = price
    return best


def _h2h_quotes(event_json: dict, team_map: dict) -> list:
    """The moneyline's bettable quotes, ``[(team abbr, price, book title)]`` in payload order: the sharp reference
    skipped (nobody here can bet it), and FanDuel's and DraftKings' alone wherever either quotes the game
    (odds.MAIN_BOOKS, 8 December 2026). The one walk `parse_event_h2h` and `best_h2h_books` both read, so the price
    and the name beside it never come from two different shops."""
    out = []
    for bm in event_json.get("bookmakers", []):
        key = bm.get("key", "")
        if key in SHARP_BOOKS:
            continue                    # reference-only, not a bettable price
        title = BOOK_TITLES.get(key, key)
        for mkt in bm.get("markets", []):
            if mkt.get("key") != "h2h":
                continue
            for o in mkt.get("outcomes", []):
                abbr = team_map.get(o.get("name", ""))
                price = o.get("price")
                if not abbr or price is None:
                    continue
                out.append((abbr, int(price), title))
    from ..odds import is_main_book, main_books_on
    if main_books_on() and any(is_main_book(q[2]) for q in out):
        out = [q for q in out if is_main_book(q[2])]
    return out


def consensus_h2h_fair(event_json: dict, team_map: dict) -> dict[str, float]:
    """``{team abbr: de-vigged fair}`` from REAL two-sided pairs.

    THE PAIR WE PUBLISH IS NOT A PAIR ANY BOOK POSTS. `parse_event_h2h`
    keeps the best price per SIDE across the field, which is the right
    number to bet — you can take each side at its own book — and the
    wrong number to de-vig, because the two halves come from different
    books and the hold between them is not any book's hold.

    MEASURED on this box's 11,366 college games with two or more books
    quoting both sides (median eleven books a game):

        hold on one book's own pair        3.64%
        hold on the shopped pair           0.67%
        shopped pair is an ARBITRAGE       24.4% of games
        de-vigged P differs from a real book's by
          more than 1 point                28.4% of games
          more than 2 points                7.9%

    A quarter of the time the "market implied" number on the card was
    de-vigged from a pair that sums to less than one — a fiction, and
    the number the football boards RANK moneylines on
    (`likely.GAME_RANK_MARKET`). Worse, that figure (0.722) was measured
    against the SCHEDULE's single consensus pair, so production was
    ranking on a different quantity than the one measured.

    So: de-vig each book's own pair, take the median per side, and
    renormalise. The median rather than the mean because one stale book
    should move a consensus by nothing. `{}` when no single book quoted
    both sides, and the caller then keeps what it had.

    WHAT THIS IS NOT: steadier. On a two-book field the median is their
    mean and on a three-book field it snaps to the middle one, so adding
    a book can move it several points — measured at three, against a
    tenth of one for the shopped number on the same pair. The case for
    it is not variance, it is BIAS: every book added can only thin the
    shopped pair (it is a max per side), so that error grows with the
    size of the payload rather than describing the game, while this one
    is sampling noise on real quotes. A number the board ranks on can
    survive noise; it cannot survive a bias that moves with how many
    books the pull happened to return.

    THE SHARP BOOK IS LEFT OUT, and not because its number is worse — it
    is better. It has its own path (`gamebets.price_moneyline_sharp`)
    where the soft price is priced AGAINST it, and folding it into the
    consensus would make the anchor and the thing it anchors share a
    number.
    """
    import statistics
    from ..odds import devig_two_way
    per: dict[str, list[float]] = {}
    for bm in event_json.get("bookmakers", []):
        if bm.get("key", "") in SHARP_BOOKS:
            continue
        for mkt in bm.get("markets", []):
            if mkt.get("key") != "h2h":
                continue
            priced: dict[str, int] = {}
            for o in mkt.get("outcomes", []):
                abbr = team_map.get(o.get("name", ""))
                price = o.get("price")
                if abbr and price is not None:
                    priced[abbr] = int(price)
            if len(priced) != 2:
                continue           # one-sided: nothing to de-vig against
            (a, oa_), (b, ob) = sorted(priced.items())
            try:
                fa, fb = devig_two_way(oa_, ob)
            except (TypeError, ValueError, ZeroDivisionError):
                continue
            per.setdefault(a, []).append(float(fa))
            per.setdefault(b, []).append(float(fb))
    # Empty or complete, never half: the loop above only records a book
    # that mapped EXACTLY two sides, so a partial market cannot reach
    # here. Written as the emptiness test it actually is rather than a
    # count that looks like it is guarding a third state.
    if not per:
        return {}
    med = {t: statistics.median(v) for t, v in per.items()}
    total = sum(med.values())
    if total <= 0:
        return {}
    return {t: v / total for t, v in med.items()}


def best_h2h_books(event_json: dict, team_map: dict) -> dict[str, str]:
    """``{team abbr: book title}`` — WHO is offering the price we show.

    `parse_event_h2h` keeps the best price per side across the books we
    request, which is the right number to publish and, until now, a
    number with no name on it. The card said "best", so a reader holding
    their phone could not check our -125 against the book that is actually
    posting it. Ethan, 2026-09-08: "I don't want you too stop working
    until we display the right lines and prices the books show."

    Same rule as the price it names, or the name would be a lie: the
    sharp reference is skipped (nobody here can bet it), ties go to the
    first book seen, and a team with no quote gets no entry.
    """
    best: dict[str, tuple[int, str]] = {}
    for abbr, price, title in _h2h_quotes(event_json, team_map):
        if abbr not in best or price > best[abbr][0]:
            best[abbr] = (price, title)
    return {abbr: title for abbr, (_p, title) in best.items()}


def parse_event_h2h_by_book(event_json: dict, team_map: dict) -> dict[str, dict[str, int]]:
    """Moneylines per book: ``{book_title: {team_abbr: american_odds}}``.

    Unlike :func:`parse_event_h2h` this keeps EVERY book — including the
    sharp reference — because the sharp-anchor strategy needs the sharp
    book's two-sided price to de-vig, and the soft books' prices to shop."""
    out: dict[str, dict[str, int]] = {}
    for bm in event_json.get("bookmakers", []):
        book = BOOK_TITLES.get(bm.get("key", ""), bm.get("key", ""))
        for mkt in bm.get("markets", []):
            if mkt.get("key") != "h2h":
                continue
            for o in mkt.get("outcomes", []):
                abbr = team_map.get(o.get("name", ""))
                price = o.get("price")
                if abbr and price is not None:
                    out.setdefault(book, {})[abbr] = int(price)
    return out


def parse_event_scorers(event_json: dict,
                        market_map: dict | None = None) -> dict[tuple[str, str], list[dict]]:
    """Parse Yes/No "to score" markets (anytime touchdown) from an event.

    Returns ``{(normalised_player, market): [{book, yes_odds, no_odds}]}``.
    The No side is usually quoted too, which lets the caller de-vig properly
    instead of assuming a hold.
    """
    market_map = market_map or SCORER_ODDS_TO_MARKET
    out: dict[tuple[str, str], list[dict]] = {}
    for bm in event_json.get("bookmakers", []):
        book = BOOK_TITLES.get(bm.get("key", ""), bm.get("key", ""))
        for mkt in bm.get("markets", []):
            market = market_map.get(mkt.get("key", ""))
            if not market:
                continue
            yes: dict[str, int] = {}
            no: dict[str, int] = {}
            for o in mkt.get("outcomes", []):
                player = o.get("description") or o.get("participant") or ""
                price = o.get("price")
                if not player or price is None:
                    continue
                side = (o.get("name") or "").strip().lower()
                if side in ("yes", "over", player.strip().lower()):
                    yes[player] = int(price)
                elif side == "no":
                    no[player] = int(price)
            for player, y in yes.items():
                out.setdefault((normalize_name(player), market), []).append(
                    # The display name rides along: the college build keys
                    # its quotes by the normalised name and needs the real
                    # one back to journal and settle a stale flag.
                    {"book": book, "yes_odds": y, "no_odds": no.get(player),
                     "player": player})
    return out


def best_scorer_price(quotes: list[dict]) -> dict | None:
    """Most bettor-friendly quote across books (highest Yes payout).

    A CORRUPT PRICE IS NOT SHOPPED, and this `max` is exactly the shape
    that selects for one. American odds cannot fall strictly between -100
    and +100, and a number inside that gap is by construction better than
    any real price on its side of even money — so a -97 beats the -105 it
    is a corruption of, wins the board, and books the smaller implied
    probability it carries as edge the model never found.

    `engine.odds.best_over_line` was taught this on 2026-08-30 and this
    function was missed, which left the whole scorer-prop path — every
    anytime-touchdown quote in BOTH football leagues — shopping
    unguarded. If nothing survives the filter there is no real market
    here, and the caller's existing `is None` branch is the right answer.

    A PRICE NOBODY HERE CAN TAKE IS NOT SHOPPED EITHER. `parse_event_
    scorers` — alone among the price parsers in this module — does not
    drop the sharp reference, because `devig.board_fair` wants it: the
    fair is the MEDIAN de-vigged price across books, and a sharp book
    belongs in that median. It does not belong in this `max`. A sharp
    book runs a thinner margin, so on a favourite its price is by
    construction the highest American number on the board and wins the
    shop outright — and then the card prints, and `likely.HEAVIEST_PRICE`
    measures, a number at a book that does not take US action.

    Falls back to the full field when nothing bettable survives, the
    same doctrine as the dead-zone filter: a market where every quote is
    unusable still returns the price to display, and the caller decides
    what to do with it. Returning None there would drop the player, and
    a dropped player reads as a market nobody quoted.
    """
    from ..odds import (OUTLIER_GAP, american_to_prob, field_outliers,
                        is_quotable, is_sharp_book)
    clean = [q for q in (quotes or []) if is_quotable(q.get("yes_odds"))]
    if not clean:
        return None
    bettable = [q for q in clean if not is_sharp_book(q.get("book"))]
    # and a main book's price wherever one quotes him (odds.MAIN_BOOKS, 8 December 2026)
    from ..odds import main_first
    bettable = main_first(bettable, book=lambda q: q.get("book"))
    field = bettable or clean
    # AND A PRICE OFF THE FIELD IS NOT SHOPPED — the third refusal with
    # the same shape, and the one Ethan's report was actually about
    # (odds.OUTLIER_GAP: Hard Rock -155 under three books at -260 to
    # -280). The refused quotes ride along on the winner as `refused`,
    # with the gap in points, so the card can say which book was left
    # out and why rather than silently printing a different number.
    flags = field_outliers([q["yes_odds"] for q in field])
    kept = [q for q, bad in zip(field, flags) if not bad]
    refused = []
    for q, bad in zip(field, flags):
        if not bad:
            continue
        others = sorted(american_to_prob(int(x["yes_odds"])) for x in field if x is not q)
        m = len(others)
        med = others[m // 2] if m % 2 else (others[m // 2 - 1] + others[m // 2]) / 2.0
        refused.append({"book": q.get("book", ""), "yes_odds": int(q["yes_odds"]),
                        "gap_pts": round(100.0 * (med - american_to_prob(int(q["yes_odds"]))), 1)})
    pool = kept or field
    best = max(pool, key=lambda q: q["yes_odds"])
    # AN EXCHANGE'S PRICE ONLY WHEN A SPORTSBOOK IS CLOSE — the rule the
    # prop shop has kept since 2026-09-26 (odds.prefer_sportsbook; Ethan:
    # "if the Novig prices are almost the same as the sports book prices,
    # then it does not matter"), which the scorer shop never got: McCaffrey
    # "Anytime TD · Novig -223" on the board the same evening.
    from ..odds import EXCHANGE_NEAR_PROB, is_exchange
    if is_exchange(best.get("book") or ""):
        books = [q for q in pool if not is_exchange(q.get("book") or "")]
        if books:
            book = max(books, key=lambda q: q["yes_odds"])
            gap = american_to_prob(int(book["yes_odds"])) - american_to_prob(int(best["yes_odds"]))
            if gap > EXCHANGE_NEAR_PROB:
                best = book
    if refused:
        best = {**best, "refused": refused}
    return best


def _modal_line(points: list[float]):
    """Most common line across books (the market consensus number)."""
    if not points:
        return None
    counts: dict[float, int] = {}
    for p in points:
        counts[p] = counts.get(p, 0) + 1
    return max(counts, key=lambda k: (counts[k], k))


def _total_quotes(event_json: dict, only_books: set | None = None):
    """The game total's quotes as ``(overs, unders)``, each
    ``[(point, price, book title)]`` in payload order.

    One walk, two readers: :func:`parse_event_totals` takes the numbers
    and :func:`best_total_books` takes the name beside them. Written as
    one function on purpose — a second walk written to name the book
    could pick a different book than the walk that picked the price, and
    a card that shows the right number under the wrong book's name is
    the exact failure this work exists to end.
    """
    overs: list[tuple] = []
    unders: list[tuple] = []
    for bm in event_json.get("bookmakers", []):
        bk = bm.get("key", "")
        if (bk in SHARP_BOOKS) if only_books is None else (bk not in only_books):
            continue
        title = BOOK_TITLES.get(bk, bk)
        for mkt in bm.get("markets", []):
            if mkt.get("key") != "totals":
                continue
            for o in mkt.get("outcomes", []):
                name = (o.get("name") or "").lower()
                pt, pr = o.get("point"), o.get("price")
                if pt is None or pr is None:
                    continue
                (overs if name == "over" else unders).append(
                    (float(pt), int(pr), title))
    if only_books is None:
        overs, unders = _main_quotes(overs, unders)
    return overs, unders


def _main_quotes(a: list, b: list) -> tuple:
    """Two sides' ``[(point, price, book title)]`` cut to FanDuel's and DraftKings' wherever either posted the
    market (odds.MAIN_BOOKS, 8 December 2026: the price and the number to take are a main book's), else as they
    came. One cut for both sides, so a total's over and under, or a spread's two teams, come from the same books."""
    from ..odds import is_main_book, main_books_on
    if not main_books_on() or not any(is_main_book(q[2]) for q in a + b):
        return a, b
    return [q for q in a if is_main_book(q[2])], [q for q in b if is_main_book(q[2])]


def _spread_quotes(event_json: dict, team_map: dict, home: str, away: str,
                   only_books: set | None = None):
    """The spread's quotes as ``(home_pts, away_pts)``, each
    ``[(point, price, book title)]`` in payload order. Shared by
    :func:`parse_event_spreads` and :func:`best_spread_books` for the
    reason given on :func:`_total_quotes`."""
    home_pts: list[tuple] = []
    away_pts: list[tuple] = []
    for bm in event_json.get("bookmakers", []):
        bk = bm.get("key", "")
        if (bk in SHARP_BOOKS) if only_books is None else (bk not in only_books):
            continue
        title = BOOK_TITLES.get(bk, bk)
        for mkt in bm.get("markets", []):
            if mkt.get("key") != "spreads":
                continue
            for o in mkt.get("outcomes", []):
                abbr = team_map.get(o.get("name", ""))
                pt, pr = o.get("point"), o.get("price")
                if not abbr or pt is None or pr is None:
                    continue
                if abbr == home:
                    home_pts.append((float(pt), int(pr), title))
                elif abbr == away:
                    away_pts.append((float(pt), int(pr), title))
    if only_books is None:
        home_pts, away_pts = _main_quotes(home_pts, away_pts)
    return home_pts, away_pts


def _best_book(quotes) -> str:
    """Which book posts the best price among ``(price, title)`` pairs.

    Same rule as the number it names, or the name would be a lie:
    strictly greater wins, so ties go to the first book the payload
    listed, exactly as ``max`` picks the first maximal price. An empty
    list — a side no book posted at the published line — gets NO name,
    because the price shown there is the parsers' -110 fallback and no
    book is offering it.
    """
    best: int | None = None
    title = ""
    for price, name in quotes:
        if best is None or price > best:
            best, title = price, name
    return title


def best_total_books(event_json: dict) -> dict[str, str]:
    """``{"over"/"under": book title}`` — WHO is posting the total we show.

    The moneyline learned to say this first (`best_h2h_books`); the
    spread and the total kept publishing a shopped price with no name on
    it, which is the same defect one market over. Ethan, 2026-09-08: "I
    don't want you too stop working until we display the right lines and
    prices the books show."

    Read off the SAME quotes `parse_event_totals` prices from, at the
    same published line, so the name and the number cannot come apart. A
    side with no quote at that line is absent rather than guessed.
    """
    overs, unders = _total_quotes(event_json)
    line = _modal_line([p for p, _pr, _bk in overs])
    if line is None:
        return {}
    out = {}
    over = _best_book([(pr, bk) for p, pr, bk in overs if p == line])
    under = _best_book([(pr, bk) for p, pr, bk in unders if p == line])
    if over:
        out["over"] = over
    if under:
        out["under"] = under
    return out


def best_spread_books(event_json: dict, team_map: dict,
                      home: str, away: str) -> dict[str, str]:
    """``{team abbr: book title}`` — WHO is posting the spread we show.

    The away side is looked up at ``-line``, the same mirror
    `parse_event_spreads` prices it at: a book quoting the home team
    -3.5 quotes the away team +3.5, and a book that has moved off the
    consensus number posts neither, so it names nothing here either.
    """
    home_pts, away_pts = _spread_quotes(event_json, team_map, home, away)
    line = _modal_line([p for p, _pr, _bk in home_pts])
    if line is None:
        return {}
    out = {}
    h = _best_book([(pr, bk) for p, pr, bk in home_pts if p == line])
    a = _best_book([(pr, bk) for p, pr, bk in away_pts if p == -line])
    if h:
        out[home] = h
    if a:
        out[away] = a
    return out


def parse_event_totals(event_json: dict, only_books: set | None = None):
    """Return ``(line, best_over_odds, best_under_odds)`` for the game total,
    or ``None``. Uses the consensus line and the best price on each side.

    Sharp reference books are excluded from the bettable aggregate;
    ``only_books`` (API keys) restricts to those books instead — that's how
    the sharp book's own pair is read out as the fair-value anchor."""
    overs, unders = _total_quotes(event_json, only_books)
    line = _modal_line([p for p, _pr, _bk in overs])
    if line is None:
        return None
    over_odds = max((pr for p, pr, _bk in overs if p == line), default=-110)
    under_odds = max((pr for p, pr, _bk in unders if p == line), default=-110)
    return line, over_odds, under_odds


def parse_event_spreads(event_json: dict, team_map: dict, home: str, away: str,
                        only_books: set | None = None):
    """Return ``(home_spread, home_odds, away_odds)`` for the spread / run line,
    or ``None``. The home team's point is the stored spread. Sharp books are
    excluded unless ``only_books`` selects them explicitly."""
    home_pts, away_pts = _spread_quotes(event_json, team_map, home, away, only_books)
    line = _modal_line([p for p, _pr, _bk in home_pts])
    if line is None:
        return None
    home_odds = max((pr for p, pr, _bk in home_pts if p == line), default=-110)
    away_odds = max((pr for p, pr, _bk in away_pts if p == -line), default=-110)
    return line, home_odds, away_odds


# --- slate integration ------------------------------------------------------
@dataclass
class OddsAttachResult:
    matched: int = 0
    #: Props whose only price came from a game they are not in — a man
    #: filed under his old team while the book prices him for his new
    #: one. Refused rather than attached: a price from the wrong game is
    #: a bet on a number nobody offers for the card shown. See the
    #: attach loop, and `nflverse.roster_teams` for the filing itself.
    wrong_game: int = 0
    unmatched: list[str] = field(default_factory=list)
    # Scorer (Yes/No) props that got a real book quote — anytime TD.
    # Counted apart from `matched`, and their misses stay OUT of
    # `unmatched`: books quote touchdowns for a dozen skill players a
    # game, not a roster, so an unquoted TD prop is the ordinary case
    # and listing hundreds of them would bury the yardage diagnostics
    # this list exists for.
    scorers_matched: int = 0
    #: First-touchdown quotes (FIRST_TD_ODDS_TO_MARKET), every player the
    #: books quoted: {normalised name: {"player", "home", "away",
    #: "quotes": [{book, yes_odds, ...}]}} — read by engine/firsttd.
    first_td: dict = field(default_factory=dict)
    #: First-basket quotes (FIRST_BASKET_ODDS_TO_MARKET), the NBA's Long
    #: Shots, in the same shape as `first_td`.
    first_basket: dict = field(default_factory=dict)
    #: Double-double and triple-double quotes (DOUBLES_ODDS_TO_MARKET), the NBA's
    #: second Long Shots market: {"<normalised name>|<market>": {"player", "market",
    #: "home", "away", "quotes": [{book, yes_odds, no_odds, ...}]}} — read by
    #: engine/nbadoubles.
    doubles: dict = field(default_factory=dict)
    quota: Quota = field(default_factory=Quota)
    events_used: int = 0
    asks_failed: int = 0         # games asked for and not answered: read from their last pull instead
    moneylines: int = 0          # games that got real h2h prices attached
    from_cache: bool = False     # prices reused from the last paid pull
    #: Games whose GAME markets were REFUSED for age — past
    #: MAX_GAME_PRICE_SHOW_AGE, so nothing off that payload reaches the
    #: page — and the oldest age refused.
    stale_game_prices: int = 0
    stale_price_age_s: float = 0.0
    #: Games priced from a payload between MAX_GAME_PRICE_AGE and
    #: MAX_GAME_PRICE_SHOW_AGE: SHOWN, marked `price_stale`, and never
    #: recommended. Counted apart from the refusals because a build note
    #: that adds the two together says "kept NO price" about games whose
    #: price is on the board — see `Game.price_stale`.
    shown_stale_game_prices: int = 0
    shown_stale_price_age_s: float = 0.0
    #: Events whose PLAYER markets were refused for age
    #: (MAX_PROP_PRICE_AGE) — no line, ladder, menu entry or scorer quote
    #: was indexed off them — and the oldest such payload.
    stale_prop_events: int = 0
    stale_prop_age_s: float = 0.0
    #: Players the books priced in the previous pull and dropped in this
    #: one, before kickoff (engine/pricedplayers), "Name (AWY@HOM)".
    pulled_players: list = field(default_factory=list)
    # Players the books have priced who matched NO slate prop — the book's
    # menu knows who's playing before the official lineup does. Each entry:
    # {player, market, home, away, lines}.
    book_only: list = field(default_factory=list)
    # NEAR-misses: a slate prop and a book line for what is almost certainly
    # the same player, whose normalized keys still didn't match. Every one of
    # these is a price we PAID for and then ignored, and it hides inside the
    # "no real book price" bucket looking like a market the book never
    # offered. Loud on purpose. Each entry: {prop, book, market}.
    name_misses: list = field(default_factory=list)
    # How many of those were RECOVERED by the loose first-initial+surname
    # fallback. Counted separately from `matched` so a rise here is
    # visible: it means the exact name map is drifting, and the fallback
    # is a safety net rather than a licence to stop maintaining it.
    loose_matched: int = 0
    # Loose candidates refused because nothing proved the price came from
    # the prop's own game (2026-11-06: one man's quotes on another's card).
    loose_refused: int = 0
    # Events the book HAS and we could not place on our slate. Every one of
    # these is a whole game's worth of prices we never looked at, and its
    # props are indistinguishable downstream from props the book never
    # priced. Each entry: {reason, home, away, …}.
    dropped_events: list = field(default_factory=list)
    # Events for a DIFFERENT day. list_events has no date filter, so a
    # four-game slate is matched against every upcoming fixture. Counted,
    # never reported as a fault — they are supposed to miss.
    other_day_events: int = 0
    # TONIGHT'S GAMES OFF THE PROPS BOARD (college, 2026-11-14). College
    # prices players for the few games it buys (nba_build.college_board_
    # games) and hands the whole night's pairs as `slate.night_pairs`; an
    # event for one of the others is the cap working, not a wiring fault,
    # and was read as "54 event(s) DROPPED" on Saturday's noon board.
    off_board_events: int = 0
    #: Events refused because they are the OTHER meeting of the same two
    #: teams — see `same_meeting`. Counted rather than swallowed: a
    #: rematch quietly relabelled onto this week's game is the wrong
    #: price wearing the right team's name, which is the hardest kind of
    #: wrong number to notice.
    #: GAME PRICES CARRIED WITH NO BOOK NAMED, per market — the number
    #: task #207 was held open to get. The likelihood board already
    #: refuses an unattributable football game price outright (that is
    #: what took MIN ML -220 off the page); the EDGE board does not, and
    #: the reason it does not is that nobody knew how many
    #: recommendations the same rule would withdraw. Applying it blind
    #: the night before Week 1 was one unverified swing too many.
    #:
    #: So: counted, never enforced. `--ml-doctor` prints `odds_status`
    #: whole, so one paste says whether the rule costs nothing (attribute
    #: everything, close the gap) or costs a shelf (it does not, and the
    #: hold was right). Tonight's moneyline evidence is 16 of 16 games
    #: named on BOTH sides, across seven books — spread and total have
    #: never been counted at all, which is exactly the hole this fills.
    unattributed_ml: int = 0
    unattributed_spread: int = 0
    #: WHAT EACH BOOK CHARGES on the two-way game market, measured on
    #: this very payload: ``{book title: [overround, ...]}``, one entry
    #: per game the book quoted both sides of. `engine/bookvig` reads it.
    #:
    #: FREE, and that is the point. The loop that fills it is the loop
    #: already walking every book to find the sharp pair — seventeen books
    #: parsed, one kept. Seven of those seventeen were added on 2026-09-15
    #: on the argument that books are a filter on a response already paid
    #: for, which makes a book key that does NOT resolve on the live API
    #: free in exactly the same way and worth nothing. From the board the
    #: two cases look identical. This is what tells them apart.
    book_vig: dict = field(default_factory=dict)
    unattributed_total: int = 0
    reversed_events: int = 0
    #: Games left alone because the price already on them is YOUNGER than
    #: this payload. A refresh that makes a number older is not a
    #: refresh, and the count says how often this pass had nothing to
    #: add rather than leaving that as silence.
    older_than_attached: int = 0
    # Events that DID place on the slate but had no cached payload, in
    # cache_only mode. Without this a cached rebuild looks identical whether
    # the join improved or not: the events match, then vanish one line later
    # because nobody ever paid for them.
    cache_misses: int = 0
    # Props that received an alternate ladder (`Prop.alt_lines`), and
    # cached rebuilds that were served the last paid pull's BASE-market
    # payload because no payload with the ladder existed yet — the
    # deploy-day case, see the fallback in `apply_odds_to_slate`.
    alt_matched: int = 0
    alt_fallback: int = 0
    # Cached rebuilds served the newest payload on disk for the event
    # because no file existed under today's name OR the base name — the
    # request changed in some other way (a market joined it). See
    # `newest_event_cache`.
    name_fallback: int = 0
    # Events a PAID pull read from the cache rather than bought, because
    # they start after tonight's slate (`apply_odds_to_slate`'s ``until``).
    read_not_bought: int = 0


def starts_after(ev: dict, until: float | None) -> bool:
    """Does this event start after ``until`` (an epoch)? False when either
    is unknown: an event that cannot be dated is priced as it always was."""
    if until is None:
        return False
    import datetime as _dt
    try:
        t = _dt.datetime.fromisoformat(
            str(ev.get("commence_time") or "").replace("Z", "+00:00"))
    except ValueError:
        return False
    return t.tzinfo is not None and t.timestamp() > until


def starts_within(ev: dict, hours: float, now: float | None = None) -> bool:
    """Does this event start within ``hours`` from ``now`` (an epoch, the clock by default), or has it started? False
    when its start cannot be read: a late market is never bought for a game that cannot be dated."""
    import datetime as _dt
    import time as _time
    try:
        t = _dt.datetime.fromisoformat(str(ev.get("commence_time") or "").replace("Z", "+00:00"))
    except ValueError:
        return False
    if t.tzinfo is None:
        return False
    return t.timestamp() - (_time.time() if now is None else now) <= hours * 3600.0


def _slate_resolver(slate, cfg: dict):
    """``name -> code`` for one slate's games: the slate's own full names
    first (the feed-to-feed join, below), the league's static table second,
    and, for a slate that carries one (college basketball's, built from the
    scoreboard's names, nicknames and short names), the college resolver
    last — "Miami (OH) RedHawks" against ESPN's "Miami (OH)", without a
    hand-written alias table (`cfbdata.resolve_team`)."""
    slate_names: dict[str, str] = {}
    for g in slate.games:
        for nm, ab in ((getattr(g, "home_name", ""), g.home),
                       (getattr(g, "away_name", ""), g.away)):
            if nm and ab:
                slate_names[_team_key(nm)] = ab
    lookup = getattr(slate, "team_lookup", None) or {}

    def _abbr(name: str) -> str | None:
        hit = slate_names.get(_team_key(name)) or cfg["teams"].get(name)
        if hit or not lookup:
            return hit
        from .cfbdata import resolve_team
        return resolve_team(name, lookup) or None
    return _abbr


def _team_key(name: str) -> str:
    """A team name reduced to what two feeds can be expected to agree on.

    Case, punctuation and spacing only. Deliberately NOT clever: dropping
    the city or matching on the nickname alone would collide the moment a
    league has a Los Angeles Sparks and a Los Angeles Lakers, and a join
    that is wrong is worse than one that misses.
    """
    return "".join(c for c in (name or "").lower() if c.isalnum())


def _name_key_loose(name: str) -> str:
    """First initial + last name — the shape that survives the disagreements
    normalize_name can't fix: nicknames ("Mike"/"Michael"), dropped middle
    names, and feeds that shorten to "J. Chourio"."""
    parts = normalize_name(name).split()
    if not parts:
        return ""
    return f"{parts[0][:1]} {parts[-1]}"


def _name_near_misses(slate, menu: dict, matched_keys: set,
                      recovered: set | None = None) -> list[dict]:
    """Slate props and book lines that are almost certainly the same player
    but whose exact keys didn't join.

    This is the difference between "the book never offered this market"
    (fine, expected — we project more players than books post) and "we paid
    for this price and threw it away" (a bug). Only the second kind belongs
    in anyone's attention.

    TWO THINGS THIS NO LONGER CLAIMS.

    `recovered` is the props the loose fallback already joined. Reporting
    those as misses is reporting a bug that has been fixed, every cycle,
    for as long as the two names disagree.

    And a loose key with SEVERAL book candidates is not a near miss at
    all. Measured 2026-08-22: this told Ethan that "Enrique Hernández" and
    "Elieser Hernández" were "almost certainly the same player" and that
    the fix was the name map. They are two different major leaguers. Doing
    what it said would have attached one man's prices to the other's
    projections — a bet at a number nobody offered, arrived at by
    following the tool's own advice."""
    by_loose: dict[str, list] = {}
    for (nkey, market), info in menu.items():
        if (nkey, market) in matched_keys:
            continue
        by_loose.setdefault(f"{_name_key_loose(info['player'])}|{market}", []).append(info["player"])
    out: list[dict] = []
    seen = recovered or set()
    for p in slate.props:
        if (normalize_name(p.player), p.market) in menu:
            continue                       # matched exactly — nothing to see
        if (normalize_name(p.player), p.market) in seen:
            continue                       # the loose fallback already got it
        cands = by_loose.get(f"{_name_key_loose(p.player)}|{p.market}")
        if not cands or len(set(cands)) != 1:
            # None: the book never priced this player. Several: a shared
            # first initial and surname, which is evidence of nothing.
            continue
        out.append({"prop": p.player, "book": cands[0], "market": p.market})
    return out


def _is_active(game, window_hours: float) -> bool:
    """Is this game live, or starting soon enough that its price still matters?"""
    live = getattr(game, "live", None)
    if live is not None and getattr(live, "state", "") == "live":
        return True
    if live is not None and getattr(live, "state", "") == "final":
        return False
    kickoff = (getattr(game, "kickoff", "") or "")
    if not kickoff:
        return True          # unknown start time — assume it still matters
    try:
        import datetime as _dt
        stamp = kickoff.replace("Z", "+00:00")
        start = _dt.datetime.fromisoformat(stamp)
        now = _dt.datetime.now(start.tzinfo) if start.tzinfo else _dt.datetime.now()
        hours = (start - now).total_seconds() / 3600.0
        return hours <= window_hours
    except (ValueError, TypeError):
        return True


def _field(game, name: str) -> str:
    """One field off a slate game, whether it is an object or a dict.

    The NFL slate carries `engine.models.Game` objects and the college
    one carries plain dicts (`cfbdata.parse_scoreboard`). Both paths need
    the same three rules below, and a rule that only reads attributes is
    a rule college silently does not get — which is exactly how the two
    football leagues ended up with the same bug and only one fix.
    """
    if isinstance(game, dict):
        return str(game.get(name) or "")
    return str(getattr(game, name, "") or "")


def slate_days(games) -> set[str]:
    """The calendar days this slate covers, a day either side.

    Both odds paths match against a list the endpoint returns with NO date
    filter — every upcoming fixture for the sport — so a four-game slate is
    matched against tomorrow's and Thursday's games too. Those are not on
    our slate and are not supposed to be.

    A day either side because kickoffs are UTC and a 7pm Eastern tip is
    already tomorrow there.

    AND IT READ `kickoff`, WHICH FOOTBALL DOES NOT DATE. An NFL game's
    kickoff is a bare Eastern clock — "20:20" — with the date two keys
    away in `date`, exactly as `ledger._kickoff_map` had to discover for
    the capture-lag stamp. Sliced to ten characters that is five, so
    every football game was skipped, `slate_days` came back EMPTY, and
    `other_day` answers False for everything when it is: the filter was
    inert on both football paths for the whole season.

    That is what let a season-long payload put Week 12's prices on a
    Week 1 card. See `same_meeting` for the other half of it.
    """
    import datetime as _dt
    out: set[str] = set()
    for g in games:
        k = _field(g, "kickoff")[:10]
        if len(k) != 10:
            # THE DATE, when the clock does not carry one.
            k = _field(g, "date")[:10]
        if len(k) != 10:
            continue
        try:
            d = _dt.date.fromisoformat(k)
        except ValueError:
            continue
        out |= {(d + _dt.timedelta(days=n)).isoformat() for n in (-1, 0, 1)}
    return out


def other_day(ev, slate_days: set[str]) -> bool:
    """Is this event for a day our slate does not cover?

    ONE DEFINITION, TWO CALLERS. Reporting another day's game as a drop
    turns a correct result into three alarming lines, which is how a
    diagnostic stops being read — and a second copy of that rule is a
    second place for it to be got wrong. The board-lines path started life
    with its own inline copy and this is that copy, pulled up.
    """
    c = str(ev.get("commence_time") or "")[:10]
    return bool(slate_days) and len(c) == 10 and c not in slate_days


def _eastern_day(stamp: str) -> str:
    """An ISO instant's calendar day in US Eastern, or "" when unreadable."""
    import datetime as _dt
    from zoneinfo import ZoneInfo
    s = str(stamp or "").strip()
    if len(s) < 16:
        return ""
    try:
        t = _dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return ""
    if t.tzinfo is None:
        t = t.replace(tzinfo=_dt.timezone.utc)
    return t.astimezone(ZoneInfo("America/New_York")).date().isoformat()


def unmapped_other_day(slate, ev, days) -> bool:
    """An event whose names did not map, on another day than this slate's,
    for a slate whose names are TONIGHT'S (`slate.team_lookup`): not a stale
    team table, another day's schools.

    College basketball's names come off tonight's scoreboard
    (nba_build.college_lookup), so a school that plays tomorrow and not
    tonight is in no lookup, and the name check below ran first: Saturday
    14 November's college board read "40 event(s) DROPPED — see the odds
    diagnosis" all evening, Sunday's games, on a night its own lines
    reached 28 of its 36 games still to play. The pro leagues' names come
    from a fixed table, where an unmapped name is a stale table on any
    day, and they are asked as before."""
    if not getattr(slate, "team_lookup", None):
        return False
    try:
        return bool(other_day(ev, days) or off_slate_day(ev, slate.games))
    except Exception:                                      # noqa: BLE001
        return False


def off_slate_day(ev, games) -> bool:
    """Is this event on a day none of the slate's games is on, in Eastern?

    THE WINDOW ABOVE IS A DAY WIDE ON PURPOSE AND THAT IS WHY THIS EXISTS
    (2026-10-25, the NBA bug scan: "8 priced event(s) could not be placed
    on the slate", night after night). `slate_days` pads a day either side
    because a 10:30pm Eastern tip is already tomorrow in UTC — so on a
    Saturday slate every one of SUNDAY's games falls inside the window, is
    not one of our pairs, and was reported as a wiring drop. It is
    tomorrow's game, which is not a fault.

    Asked only of an event that is NOT one of the slate's pairs, so it can
    never turn a real game away: it decides whether a missing pair is
    another day's fixture (counted with the other days) or a genuine
    mismatch between our abbreviations and the table's (still a drop). The
    slate's day is each game's own `date` — the league's local day, the
    NBA CDN's gameDateEst — and the kickoff read in Eastern where a game
    carries no date.
    """
    days: set[str] = set()
    for g in games or []:
        d = _field(g, "date")[:10]
        if len(d) != 10:
            d = _eastern_day(_field(g, "kickoff"))
        if len(d) == 10:
            days.add(d)
    c = _eastern_day(str((ev or {}).get("commence_time") or ""))
    return bool(days) and bool(c) and c not in days


def _instant(stamp) -> float | None:
    """An ISO start time as epoch seconds; None when it is a bare clock ("20:20", football's), empty or unreadable."""
    import datetime as _dt
    try:
        t = _dt.datetime.fromisoformat(str(stamp or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return t.timestamp() if t.tzinfo is not None else None


#: Two starts of the same two clubs this far apart are two games: a night game and the next day's first pitch are 14
#: hours apart at the least, a day's two games seven at the most, and a rain delay moves a start by an hour or three.
OTHER_GAME_S = 12 * 3600


def another_days_game(ev, game) -> bool:
    """Is this event the same two clubs' game of ANOTHER DAY than ``game``, in the same park?

    A series puts the same pair on the feed's list two and three days running, home side unchanged, so neither
    `slate_days` (a day wide either side), nor the pair, nor `same_meeting` told them apart: the later game's
    moneyline, spread and total were written over tonight's, and one man's quotes for both days stood on one row
    (30 December 2026, made to happen with a made-up feed; every baseball series, and basketball's and hockey's two
    in a row). Asked with both start times in hand, and only a different Eastern day counts: a tip still "to be
    announced" is filed at midnight of its own day."""
    a, b = _instant((ev or {}).get("commence_time")), _instant(_field(game, "kickoff"))
    return a is not None and b is not None and abs(a - b) >= OTHER_GAME_S and off_slate_day(ev, [game])


def same_meeting(ev_home: str, ev_away: str, game) -> bool:
    """Is this event the same MEETING of these two teams as `game`?

    THE BUG THIS EXISTS FOR, found on 2026-09-09 with Week 1 hours away.
    Both odds paths look a game up by `frozenset((home, away))`, which is
    orientation-blind on purpose — it does not care which side of the
    pair the endpoint calls home. In a league where two teams meet ONCE
    that is harmless. The NFL plays its division rivals twice, home and
    away, and the endpoint returns every fixture of the season in one
    payload, so the September game and the November rematch are both in
    the file and both match the same slate game.

    The second one wins, and because home and away are reversed in a
    rematch the prices land on the opposite teams. On the board Ethan was
    reading:

        GB @ MIN   board MIN -220 / GB +200   ← the Nov 15 MIN @ GB game
        WAS @ PHI  board PHI +121 / WAS -125  ← the Nov 1 PHI @ WAS game
        DAL @ NYG  board NYG -218 / DAL +180  ← the Jan 3 NYG @ DAL game
        SF  @ LA   board LA  +120 / SF  -130  ← the Dec 13 LA @ SF game

    Every one of those is an exact price from the rematch, wearing the
    wrong team's name. Three of the four show the WRONG TEAM FAVOURED,
    which is Ethan's report of 2026-09-03 word for word: "none of these
    teams are favored to win on any sports book."

    THE ASSIGNMENT IS WHAT MAKES IT SILENT. Neither path asks whether the
    event it matched is the game it wants; the board path builds its
    team map positionally (`{event home: slate home}`) and the event path
    assigns `game.home_ml = mls[home]` off the EVENT's home. So a wrong
    match does not read as missing data or a mismatch — it reads as a
    perfectly ordinary price on the wrong team.

    So the orientation is checked rather than assumed, and an event that
    is the other meeting is refused. `slate_days` above is the other
    half: with football's dates restored, most rematches never get this
    far. This is the bar that holds when they do — and it is the one that
    holds for a baseball series, where three games run in the SAME
    orientation on three consecutive days and only the date separates
    them.
    """
    return (bool(ev_home) and bool(ev_away)
            and ev_home == _field(game, "home")
            and ev_away == _field(game, "away"))


@dataclass
class BoardLinesResult:
    """What one board-level game-lines pull attached, and what it missed."""
    games_priced: int = 0        # games that got at least one market
    moneylines: int = 0
    totals: int = 0
    spreads: int = 0
    events_seen: int = 0         # events the endpoint returned
    #: Games whose price was REFUSED for age — see
    #: MAX_GAME_PRICE_SHOW_AGE — and how old the oldest of them was. A
    #: board that prices nothing because its pull is a day behind must
    #: say that, not read as a quiet slate.
    stale_game_prices: int = 0
    stale_price_age_s: float = 0.0
    #: Games priced past MAX_GAME_PRICE_AGE but inside the show ceiling:
    #: on the board, marked, unrecommended. Kept apart from the refusals
    #: so no note can call a shown price a dropped one.
    shown_stale_game_prices: int = 0
    shown_stale_price_age_s: float = 0.0
    quota: Quota = field(default_factory=Quota)
    from_cache: bool = False
    # Same two failure modes apply_odds_to_slate names separately, for the
    # same reason: an unmapped NAME is a stale team table, and a mapped pair
    # that is not on our slate is a wiring bug. A board that quietly prices
    # 9 of 16 games looks exactly like a light week.
    dropped_events: list = field(default_factory=list)
    other_day_events: int = 0
    #: Events refused because they are the OTHER meeting of the same two
    #: teams — see `same_meeting`. Counted rather than swallowed: a
    #: rematch quietly relabelled onto this week's game is the wrong
    #: price wearing the right team's name, which is the hardest kind of
    #: wrong number to notice.
    #: GAME PRICES CARRIED WITH NO BOOK NAMED, per market — the number
    #: task #207 was held open to get. The likelihood board already
    #: refuses an unattributable football game price outright (that is
    #: what took MIN ML -220 off the page); the EDGE board does not, and
    #: the reason it does not is that nobody knew how many
    #: recommendations the same rule would withdraw. Applying it blind
    #: the night before Week 1 was one unverified swing too many.
    #:
    #: So: counted, never enforced. `--ml-doctor` prints `odds_status`
    #: whole, so one paste says whether the rule costs nothing (attribute
    #: everything, close the gap) or costs a shelf (it does not, and the
    #: hold was right). Tonight's moneyline evidence is 16 of 16 games
    #: named on BOTH sides, across seven books — spread and total have
    #: never been counted at all, which is exactly the hole this fills.
    unattributed_ml: int = 0
    unattributed_spread: int = 0
    #: WHAT EACH BOOK CHARGES on the two-way game market, measured on
    #: this very payload: ``{book title: [overround, ...]}``, one entry
    #: per game the book quoted both sides of. `engine/bookvig` reads it.
    #:
    #: FREE, and that is the point. The loop that fills it is the loop
    #: already walking every book to find the sharp pair — seventeen books
    #: parsed, one kept. Seven of those seventeen were added on 2026-09-15
    #: on the argument that books are a filter on a response already paid
    #: for, which makes a book key that does NOT resolve on the live API
    #: free in exactly the same way and worth nothing. From the board the
    #: two cases look identical. This is what tells them apart.
    book_vig: dict = field(default_factory=dict)
    unattributed_total: int = 0
    reversed_events: int = 0
    #: Games left alone because the price already on them is YOUNGER than
    #: this payload. A refresh that makes a number older is not a
    #: refresh, and the count says how often this pass had nothing to
    #: add rather than leaving that as silence.
    older_than_attached: int = 0


def apply_board_lines_to_slate(slate, api_key: str | None = None,
                               books: list[str] | None = None,
                               ttl: int = 300, sport: str = "nfl",
                               cache_only: bool = False) -> BoardLinesResult:
    """Refresh the GAME markets for a whole slate in ONE request.

    THE PRICE OF A MONEYLINE. `apply_odds_to_slate` above gets h2h, spreads
    and totals for free, in the sense that they ride along inside the
    event-scoped payload it is already buying for player props. But that
    payload is billed per market per region — CREDITS_PER_EVENT is 8 — and
    it is billed PER EVENT. So when the pacer declines the prop pull, as
    the daily cap now regularly makes it, there is no cheaper tier: the
    board keeps the last paid prices and the moneylines on the page age
    with the cycle. Ethan, 2026-09-03, looking at a board eight minutes old
    carrying prices fifty-five minutes old: "Getting the wrong numbers can
    fuck our picks bad."

    Refreshing one moneyline through that door costs 8 x every game on the
    slate — 136 credits for a sixteen-game Sunday, measured. This
    endpoint returns the same three markets for the ENTIRE board for three
    (three markets, one region, `_classify` bills markets x regions), which
    is the difference between a refresh the pacer will authorise several
    times a day and one it authorises never.

    WHAT IT DELIBERATELY DOES NOT DO is touch props. Player markets only
    exist per event, so nothing here can refresh them; a caller wanting
    fresh props still has to pay for the event pull. That split is the
    whole point, and it is why the two pulls stamp two different clocks
    upstream — a board whose lines are four minutes old and whose props are
    two hours old must not report one number for both.

    `cache_tag` is passed because it must be: `fetch_sport_odds` keys its
    cache by sport alone, and livelines already pulls a one-market h2h
    payload under that key. Without a tag the two would overwrite each
    other and this would read back a payload with no spreads or totals in
    it, and conclude the books had stopped posting them.
    """
    key = _key_for(api_key, cache_only)
    cfg = SPORT_CONFIG[sport]
    result = BoardLinesResult()
    result.from_cache = cache_only

    pair_games: dict[frozenset, list] = {}
    for g in slate.games:
        pair_games.setdefault(frozenset((g.home, g.away)), []).append(g)

    # THE SLATE'S OWN NAMES BEAT THE STATIC TABLE, for the reason spelled
    # out at length in apply_odds_to_slate: a hand-written {full name:
    # abbreviation} table has to agree with whatever the schedule feed
    # calls the same teams, and for the WNBA it did not — all five games
    # dropped. Same join here, so the two paths cannot disagree about who
    # is playing.
    _abbr = _slate_resolver(slate, cfg)

    days = slate_days(slate.games)

    try:
        events, quota = fetch_sport_odds(
            sport, api_key=key, markets=["h2h", "spreads", "totals"],
            books=books, ttl=ttl, cache_only=cache_only,
            cache_tag="lines")
    except OddsAPIError:
        if cache_only:
            return result          # never paid for; nothing on disk
        raise
    result.quota = quota
    result.from_cache = cache_only or bool(getattr(quota, "stale", False))
    result.events_seen = len(events)
    # ONE FILE, ONE AGE. `fetch_sport_odds` writes the whole slate's
    # payload to a single cache file, so this dates every price below.
    board_age = sport_cache_age(sport, "lines")

    for ev in events:
        home = _abbr(ev.get("home_team", ""))
        away = _abbr(ev.get("away_team", ""))
        if (not home or not away) and unmapped_other_day(slate, ev, days):
            result.other_day_events += 1            # another day's schools (`unmapped_other_day`)
            continue
        if not home or not away:
            result.dropped_events.append(
                {"reason": "team name not in the map",
                 "home": ev.get("home_team", ""), "away": ev.get("away_team", ""),
                 "unmapped": [n for n, m in ((ev.get("home_team", ""), home),
                                             (ev.get("away_team", ""), away))
                              if not m]})
            continue
        # ANOTHER DAY'S GAME IS NOT THIS SLATE'S, whether or not we
        # happen to carry the pair. This check used to sit inside the
        # `not legs` branch, so it only ever ran for pairs we did NOT
        # have — which is precisely backwards: a pair we DO have is
        # exactly the one a later fixture can be mistaken for. Paired
        # with `slate_days` reading football's date, this is what stops
        # a season-long payload pricing Week 1 off Week 12.
        if other_day(ev, days):
            result.other_day_events += 1
            continue
        pair = frozenset((home, away))
        legs = pair_games.get(pair) or []
        if not legs and off_slate_day(ev, slate.games):
            result.other_day_events += 1            # tomorrow's game, inside the padded window
            continue
        if not legs:
            # Reaching here means the pair is not on the slate AND the
            # kickoff is on a day the slate covers, which is a wiring bug
            # rather than another day's fixture — the day case returned
            # above.
            result.dropped_events.append(
                {"reason": "mapped, but that pair is not on our slate",
                 "home": ev.get("home_team", ""),
                 "away": ev.get("away_team", ""),
                 "mapped_to": [away, home]})
            continue
        # A pair can hold two games (a doubleheader); the event's start time
        # picks the leg, exactly as the prop path does. Football has none,
        # but this function is sport-agnostic and a silently merged
        # doubleheader is a wrong price rather than a missing one.
        game = _leg_by_commence(legs, ev.get("commence_time") or "")
        if game is None:
            continue
        if another_days_game(ev, game):
            result.other_day_events += 1            # tomorrow's game of the series
            continue
        # THE OTHER MEETING IS A DIFFERENT GAME. See `same_meeting`: the
        # pair lookup is orientation-blind, so a rematch matches too, and
        # the map built below is positional — it would relabel the
        # rematch's prices onto this game's teams without a murmur.
        if not same_meeting(home, away, game):
            result.reversed_events += 1
            continue
        # A FRESHER PRICE IS NEVER REPLACED BY AN OLDER ONE.
        #
        # This pass runs AFTER the event pull, so without this it would
        # overwrite whatever that attached — and on a cycle where the
        # event payload is minutes old and this file is hours old, the
        # cheap refresh would be a downgrade wearing the word "refresh".
        # The reverse is the case it exists for: an event payload
        # eighteen hours old beside a whole-slate pull twelve minutes
        # old, which is what the board carried on the night of the
        # season opener.
        _cur = getattr(game, "price_age_s", None)
        if (_cur is not None and board_age is not None
                and float(_cur) < float(board_age)):
            result.older_than_attached += 1
            continue

        # The parsers key on the exact strings THIS payload uses, so the map
        # comes off the event rather than out of a table (cfb_build reached
        # the same conclusion about 134 schools that rot on reshuffle).
        team_map = {ev.get("home_team", ""): home, ev.get("away_team", ""): away}
        # The whole-slate payload is one file, so one age dates every
        # price in it (see MAX_GAME_PRICE_AGE).
        # PAST THE SHOW CEILING the number is dropped exactly as before.
        # Between the two, it is attached and MARKED, because a board with
        # a dated price on a labelled card beats a board with nothing on
        # it (see MAX_GAME_PRICE_SHOW_AGE).
        if not price_is_showable(board_age):
            result.stale_game_prices += 1
            result.stale_price_age_s = float(board_age or 0.0)
            continue
        game.price_age_s = board_age
        game.priced_from = "board"
        game.price_stale = not price_is_current(board_age)
        if game.price_stale:
            result.shown_stale_game_prices += 1
            result.shown_stale_price_age_s = max(
                result.shown_stale_price_age_s or 0.0, float(board_age or 0.0))
        touched = False
        mls = parse_event_h2h(ev, team_map)
        if mls.get(home) is not None and mls.get(away) is not None:
            game.home_ml = mls[home]
            game.away_ml = mls[away]
            # WHO IS OFFERING IT — see `best_h2h_books`.
            _bk = best_h2h_books(ev, team_map)
            game.home_ml_book = _bk.get(home, "")
            game.away_ml_book = _bk.get(away, "")
            # COUNTED, NOT ENFORCED — see `unattributed_ml`.
            if not (game.home_ml_book and game.away_ml_book):
                result.unattributed_ml += 1
            # …AND WHAT THE MARKET IMPLIES, off real two-sided pairs
            # rather than the shopped one (see `consensus_h2h_fair`).
            _fair = consensus_h2h_fair(ev, team_map)
            game.home_ml_fair = float(_fair.get(home) or 0.0)
            result.moneylines += 1
            touched = True
        for bk, prices in parse_event_h2h_by_book(ev, team_map).items():
            if bk == BOOK_TITLES.get("pinnacle") and home in prices and away in prices:
                game.sharp_home_ml = prices[home]
                game.sharp_away_ml = prices[away]
            # …AND WHAT EVERY BOOK CHARGED FOR IT, off the same parse.
            # Measurement only: nothing downstream prices off this, and
            # `engine/bookvig` says at length why it does not (the de-vig
            # assumption is worth 0.70 points at a sharp book's margin
            # inside this band — a fifth of `potd.MIN_EV`, which is not a
            # reason to move a book up a tier).
        bookvig.Census(result.book_vig).add_event(ev, team_map)
        tot = parse_event_totals(ev)
        if tot:
            game.total, game.total_over_odds, game.total_under_odds = tot
            game.total_measured = True         # a book posted it
            # …AND WHO POSTED IT (see `best_total_books`).
            _tb = best_total_books(ev)
            game.total_over_book = _tb.get("over", "")
            game.total_under_book = _tb.get("under", "")
            if not (game.total_over_book and game.total_under_book):
                result.unattributed_total += 1
            result.totals += 1
            touched = True
        sp = parse_event_spreads(ev, team_map, home, away)
        if sp:
            game.spread, game.spread_home_odds, game.spread_away_odds = sp
            game.spread_measured = True        # a book posted it
            _sb = best_spread_books(ev, team_map, home, away)
            game.home_spread_book = _sb.get(home, "")
            game.away_spread_book = _sb.get(away, "")
            if not (game.home_spread_book and game.away_spread_book):
                result.unattributed_spread += 1
            result.spreads += 1
            touched = True
        stot = parse_event_totals(ev, only_books=SHARP_BOOKS)
        if stot:
            game.sharp_total, game.sharp_total_over_odds, \
                game.sharp_total_under_odds = stot
        ssp = parse_event_spreads(ev, team_map, home, away,
                                  only_books=SHARP_BOOKS)
        if ssp:
            game.sharp_spread, game.sharp_spread_home_odds, \
                game.sharp_spread_away_odds = ssp
        if touched:
            result.games_priced += 1

    return result


def _leg_by_commence(legs: list, commence: str):
    """Which leg of a doubleheader an event belongs to, by start time."""
    if len(legs) <= 1:
        return legs[0] if legs else None
    import datetime as _dt

    def _dist(g):
        try:
            a = commence.replace("Z", "+00:00")
            b = (g.kickoff or "").replace("Z", "+00:00")
            return abs((_dt.datetime.fromisoformat(a)
                        - _dt.datetime.fromisoformat(b)).total_seconds())
        except Exception:                                    # noqa: BLE001
            return float("inf")
    return min(legs, key=_dist)


def _own_game_proven(prop, pair) -> bool:
    """Is this price PROVEN to come from the prop's own game? The loose
    fallback's test (2026-11-06), stricter than `_wrong_game`: an unknown
    pair or a prop with no team proves nothing, so it is no."""
    team = str(getattr(prop, "team", "") or "")
    if not team or not pair:
        return False
    home, away = pair
    return bool(home or away) and team in (home, away)


def _wrong_game(prop, pair) -> bool:
    """Is this price from a game the prop's team is not in?

    False when the pair is unknown (nothing to check against) or the
    prop names no team (an MLB slate built from the book's own menu).
    """
    team = str(getattr(prop, "team", "") or "")
    if not team or not pair:
        return False
    home, away = pair
    if not home and not away:
        return False
    return team not in (home, away)


def _late_props(sport: str, cfg: dict) -> dict:
    """The league's over/under markets asked near tip only (``late_props``): its markets on trial
    (engine/livebar.TRIAL), less any whose test has failed (`livebar.failed`), which the pull stops buying."""
    got = dict(cfg.get("late_props") or {})
    if not got:
        return {}
    try:
        from ..livebar import failed
    except Exception:                                                # noqa: BLE001
        return got
    return {k: m for k, m in got.items() if not failed(sport, m)}


#: This many games in one pull whose ask failed, and the rest are read from their last pull without asking: a feed
#: that is down answers each ask after thirty seconds, and a build is killed at six hundred.
ASKS_FAILED_MAX = 3


def apply_odds_to_slate(slate, api_key: str | None = None,
                        books: list[str] | None = None,
                        ttl: int = 300, sport: str = "nfl",
                        only_active: bool = False,
                        active_window_hours: float = 6.0,
                        cache_only: bool = False,
                        until: float | None = None) -> OddsAttachResult:
    """Replace each prop's proxy line with real book lines where available.

    Matches Odds API events to slate games by team abbreviation, then props by
    normalized player name + market. Works for ``sport`` "nfl" or "mlb"; during
    a live game the event-odds endpoint returns current (in-play) prices, so the
    same call yields live lines. Props with no market found keep their proxy
    line and are reported in ``unmatched``. ``ttl`` is short (30s) for live use.

    ``until`` (an epoch: the end of tonight's slate, `oddsbudget.
    tonight_ends`) makes a paid pull buy only the games that start before
    it; a later game is read from the cache like a declined cycle reads
    it, for nothing. The tonight rule for a board that holds the week
    (Ethan, 2026-10-30: "pulling credits just for those sports"): the
    NFL's Thursday pulls priced every game of the week at 25 credits each,
    and a Sunday price bought on Thursday is past the age ceiling
    (MAX_PROP_PRICE_AGE) long before anyone can bet it.
    """
    key = _key_for(api_key, cache_only)
    cfg = SPORT_CONFIG[sport]
    result = OddsAttachResult()
    result.from_cache = cache_only
    bought = 0                         # games the feed answered for
    failure = None                     # the first game's error, for a pull that read nothing at all

    # Which team pairs are in this slate?
    slate_pairs = {frozenset((g.home, g.away)) for g in slate.games}
    # …and tonight's whole slate, where it is bigger (`off_board_events`).
    night_pairs = {frozenset(p) for p in (getattr(slate, "night_pairs", None) or ())}

    events = [ev for ev in list_events(key, ttl=ttl, sport=sport, cache_only=cache_only) if ev.get("id")]
    # A pair can hold TWO games (MLB doubleheader) — keep them all, matched
    # to events by first-pitch time below. Collapsing to one game merged
    # both legs' prices under one line, silently.
    pair_games: dict[frozenset, list] = {}
    for g in slate.games:
        pair_games.setdefault(frozenset((g.home, g.away)), []).append(g)
    games_by_pair = {k: v[0] for k, v in pair_games.items()}
    # Which leg of each doubleheader the slate's PROPS belong to (props are
    # built for one leg only — the next to be played).
    prop_leg: dict[frozenset, int] = {}
    for p in getattr(slate, "props", []):
        gn = getattr(p, "game_number", 0)
        if gn:
            prop_leg[frozenset((p.team, p.opponent))] = gn

    def _leg_for_event(pair, commence: str):
        legs = pair_games.get(pair) or []
        if len(legs) <= 1:
            return legs[0] if legs else None
        # Two legs: the event's commence time picks the right one.
        def _dist(g):
            try:
                a = commence.replace("Z", "+00:00")
                b = (g.kickoff or "").replace("Z", "+00:00")
                import datetime as _dt
                return abs((_dt.datetime.fromisoformat(a)
                            - _dt.datetime.fromisoformat(b)).total_seconds())
            except Exception:
                return float("inf")
        return min(legs, key=_dist)

    # Only re-price games whose number can actually still move for us: in-play
    # and about-to-start games. A game tomorrow doesn't need a fresh quote every
    # cycle, and skipping it multiplies how often the ones that matter can be
    # refreshed within the same request budget.
    if only_active:
        active = {frozenset((g.home, g.away)) for g in slate.games
                  if _is_active(g, active_window_hours)}
        if active:
            games_by_pair = {k: v for k, v in games_by_pair.items() if k in active}
            pair_games = {k: v for k, v in pair_games.items() if k in active}
            slate_pairs = slate_pairs & active
    # Player-prop markets plus the three game markets in one request per event.
    scorer_map = cfg.get("scorers") or {}
    alt_map = cfg.get("alternates") or {}
    # LATE MARKETS (LATE_HOURS): added to an event's own request near its tip only, and read off any payload that
    # carries them (a near-tip pull's payload served again by a cached rebuild).
    late_map = cfg.get("late") or {}
    read_map = {**scorer_map, **late_map}
    # THE OVER/UNDER MARKETS ASKED NEAR TIP ONLY (`late_props`: the NBA's markets on trial), read with the player
    # markets off any payload that carries them; one whose test has failed (engine/livebar.failed) is not asked.
    late_props = _late_props(sport, cfg)
    prop_map = {**cfg["markets"], **late_props}
    late_keys = list(late_map) + list(late_props)
    markets = (list(cfg["markets"]) + list(scorer_map) + list(alt_map)
               + ["h2h", "totals", "spreads"])
    # The request as it was before the ladders — the payload a cached
    # rebuild can still find on the day the ladders first ship.
    base_markets = [m for m in markets if m not in alt_map]
    # Build a combined line index for the events that belong to this slate.
    index: dict[tuple[str, str], list[SportsbookLine]] = {}
    sharp_index: dict[tuple[str, str], list[SportsbookLine]] = {}
    alt_index: dict[tuple[str, str], list[SportsbookLine]] = {}
    alt_sharp_index: dict[tuple[str, str], list[SportsbookLine]] = {}
    menu: dict[tuple[str, str], dict] = {}
    # Which game priced each over/under asked near tip only (`late_props`), for the own-game check below.
    late_menu: dict[tuple[str, str], dict] = {}
    # Yes/No scorer quotes, indexed the same way — parsed by their own
    # parser because the over/under one requires a point and these have
    # none (see SCORER_ODDS_TO_MARKET).
    scorer_index: dict[tuple[str, str], list[dict]] = {}
    scorer_pairs: dict = {}
    # THE SLATE'S OWN NAMES BEAT THE STATIC TABLE.
    #
    # SPORT_CONFIG carries a hand-written {full name: abbreviation} map per
    # league, and it has to agree with whatever the schedule feed calls the
    # same teams. For the WNBA it did not: the table used league-style codes
    # (LVA, NYL, GSV) and the ESPN schedule uses ESPN's own, so every event
    # mapped to a pair that was not on our slate and all five games were
    # dropped. 761 props reported as unpriced, on a night the book had
    # priced every game.
    #
    # A table maintained by hand against a feed that renames and expands is
    # the wrong shape for this. cfb_build already reached that conclusion —
    # "134 schools is the kind of table that rots the moment a conference
    # reshuffles" — and builds its map from the feed instead. This does the
    # same wherever the schedule carries team names: the join runs feed-name
    # to feed-abbreviation, so the two halves cannot disagree.
    _abbr = _slate_resolver(slate, cfg)

    # WHICH DAYS THIS SLATE COVERS — `slate_days` / `other_day` above,
    # shared with the board-lines path so the rule has one definition.
    days = slate_days(slate.games)

    # WHO EACH PULL PRICED (engine/pricedplayers): a player the previous
    # pull priced and this one does not, before kickoff, was pulled by the
    # books — Zay Flowers, 2026-09-26, off every book while the report
    # still read Questionable.
    from engine.pricedplayers import Tracker as _PricedTracker
    _priced = _PricedTracker()

    def _mark_pulled(ev: dict, game, gone: list, home: str, away: str) -> None:
        """Hang ``gone`` on the game — only when the memory's latest pull
        came before kickoff."""
        if not gone or game is None:
            return
        _kick = str(ev.get("commence_time") or "").replace("Z", "+00:00")
        try:
            import datetime as _dtm
            _kick_ts = _dtm.datetime.fromisoformat(_kick).timestamp() if _kick else None
        except ValueError:
            _kick_ts = None
        _cur = _priced.data.get(ev.get("id") or "") or {}
        if _kick_ts is None or float(_cur.get("latest_at") or 0) < _kick_ts:
            game.pulled_players = sorted(set(getattr(game, "pulled_players", None) or []) | set(gone))
            result.pulled_players.extend(f"{p} ({away}@{home})" for p in gone)

    for ev in events:
        home = _abbr(ev.get("home_team", ""))
        away = _abbr(ev.get("away_team", ""))
        # An event we cannot place on the slate is dropped here, and it used
        # to be dropped in silence — three different failures sharing one
        # `continue`, none of them counted. Downstream all anyone saw was a
        # low events_used, and every prop in those games landed in the "no
        # real book price" bucket looking exactly like a market the book
        # never offered. Measured on a WNBA board: 1 event matched out of 4
        # games, 761 props reported as unpriced, and nothing anywhere said
        # the other three games had simply failed to map.
        #
        # The two causes need opposite fixes, so they are named separately.
        # An unmapped NAME is a stale team table — the league renamed or
        # expanded and SPORT_CONFIG never heard. A mapped pair that is not
        # on the slate means our own abbreviations and the table's disagree,
        # which is a wiring bug, not a data one.
        if (not home or not away) and unmapped_other_day(slate, ev, days):
            result.other_day_events += 1            # another day's schools (`unmapped_other_day`)
            continue
        if not home or not away:
            result.dropped_events.append(
                {"reason": "team name not in the map",
                 "home": ev.get("home_team", ""), "away": ev.get("away_team", ""),
                 "unmapped": [n for n, m in ((ev.get("home_team", ""), home),
                                             (ev.get("away_team", ""), away))
                              if not m]})
            continue
        # ANOTHER DAY'S GAME IS NOT THIS SLATE'S — asked of every event,
        # not only of pairs we do not carry. See the same change on the
        # board-lines path and `slate_days` for why it was inert.
        if other_day(ev, days):
            result.other_day_events += 1
            continue
        if frozenset((home, away)) not in slate_pairs and off_slate_day(ev, slate.games):
            result.other_day_events += 1            # tomorrow's game, inside the padded window
            continue
        if frozenset((home, away)) not in slate_pairs:
            # Tonight's game, just not one the props board buys
            # (`off_board_events`): counted, never a fault.
            if frozenset((home, away)) in night_pairs:
                result.off_board_events += 1
                continue
            # A later date's game is not a fault and never reaches here —
            # it returned above. What is left is a pair that should be on
            # THIS slate and is not, which is a wiring bug between our
            # abbreviations and the table's.
            result.dropped_events.append(
                {"reason": "mapped, but that pair is not on our slate",
                 "home": ev.get("home_team", ""),
                 "away": ev.get("away_team", ""),
                 "mapped_to": [away, home]})
            continue
        # TOMORROW'S GAME OF A SERIES, before it is bought (`another_days_game`).
        if another_days_game(ev, _leg_for_event(frozenset((home, away)), ev.get("commence_time") or "")):
            result.other_day_events += 1
            continue
        # WHICH FILE TO DATE. The age below is read off the cache file
        # named by the market list actually served; the deploy-day
        # fallback serves the BASE-market file, and dating the ladder's
        # name instead answers None — "nothing cached", current by
        # construction — for a payload that may be days old. That is the
        # any-age hole opened back up in one corner.
        ev_markets = markets + (late_keys if late_keys and starts_within(ev, LATE_HOURS) else [])
        _age_markets = ev_markets
        _age_path = None
        # TONIGHT'S GAMES ARE BOUGHT; A LATER ONE IS READ (``until``).
        later = starts_after(ev, until)
        ev_cache = cache_only or later or result.asks_failed >= ASKS_FAILED_MAX
        try:
            payload, quota = fetch_event_odds(ev["id"], key, markets=ev_markets,
                                              books=books, ttl=ttl, sport=sport,
                                              cache_only=ev_cache)
            if not ev_cache:
                if getattr(quota, "stale", False):     # asked for, not answered: the last copy, with its age
                    ev_cache = True
                    result.asks_failed += 1
                else:
                    bought += 1
        except OddsAPIError as exc:
            # ONE GAME'S FAILED ASK IS ONE GAME'S (`ASKS_FAILED_MAX`): it is read from its last pull below, like a
            # game nobody bought, and the rest of the night is still asked for.
            payload = None
            if not ev_cache:
                failure = failure or exc
                result.asks_failed += 1
                print(f"  ⚠️  {ev.get('away_team', '')} @ {ev.get('home_team', '')} could not be priced again "
                      f"({str(exc)[:110]}); its last prices stand in where it has any")
                try:
                    payload, quota = fetch_event_odds(ev["id"], key, markets=ev_markets, books=books,
                                                      ttl=ttl, sport=sport, cache_only=True)
                except OddsAPIError:
                    payload = None
                ev_cache = True
            # THE DEPLOY-DAY MISS. The cache file is named by the market
            # list, so the first cached rebuild after the ladders ship
            # finds no payload under the new name while the last paid
            # pull's base-market payload sits beside it. Serving that
            # keeps every main line and game price on the board until the
            # next paid pull buys the ladders; the alternative was a board
            # of proxies for a cycle, which is the "no real book price"
            # census on a day nothing was wrong.
            if payload is None and alt_map:
                try:
                    payload, quota = fetch_event_odds(
                        ev["id"], key, markets=base_markets, books=books,
                        ttl=ttl, sport=sport, cache_only=True)
                    result.alt_fallback += 1
                    _age_markets = base_markets
                except OddsAPIError:
                    payload = None
            if payload is None:
                # ANY name, newest first — the request changed in a way
                # the base name does not cover (2026-09-14: a market
                # joined the list). See `newest_event_cache`.
                _age_path, payload = newest_event_cache(ev["id"], sport)
                if payload is not None:
                    result.name_fallback += 1
                    quota = Quota()
            if payload is None:
                # Never paid for, so there is nothing on disk. Counted: a
                # cached rebuild otherwise looks identical whether the
                # event join improved or not, because the newly-matched
                # events match and then disappear on this line.
                result.cache_misses += 1
                continue
        if cache_only or not ev_cache:
            result.quota = quota          # a later game's cached quota is not this pull's
        elif later:
            result.read_not_bought += 1
        result.events_used += 1
        pair = frozenset((home, away))
        game = _leg_for_event(pair, ev.get("commence_time") or "")
        # THE OTHER MEETING IS A DIFFERENT GAME — and on this path it
        # would carry the wrong week's PROPS as well as the wrong game
        # prices, so the whole event goes rather than just its lines.
        if game is not None and not same_meeting(home, away, game):
            result.reversed_events += 1
            continue
        # Prop lines only index when this event IS the leg the slate's props
        # were built for — a doubleheader's other leg has different lineups
        # and different prices, and mixing them corrupts every quote.
        wanted = prop_leg.get(pair, 0)
        props_ok = (not wanted or game is None
                    or getattr(game, "game_number", 1) == wanted)
        _prop_leg = props_ok
        # HOW OLD THIS PAYLOAD IS, read once and asked twice: of the
        # player markets against MAX_PROP_PRICE_AGE, of the game markets
        # against MAX_GAME_PRICE_AGE. A cached payload is served at any
        # age (`_request`); these two questions are where "any" ends.
        # Dated by the file actually served: a payload found under another
        # name is as old as THAT file, never "nothing cached" under today's.
        _age = (_path_age(_age_path) if _age_path is not None
                else event_cache_age(ev["id"], _age_markets, books, sport))
        if props_ok and not price_is_showable(_age, _max_prop_price_show_age()):
            # NOTHING off this payload reaches a prop: not a main line,
            # not a rung, not a scorer quote, not a menu entry. A prop
            # with no book line is proxy-priced and never a pick, which
            # is the honest state of a board with no current price.
            result.stale_prop_events += 1
            result.stale_prop_age_s = max(result.stale_prop_age_s or 0.0,
                                          float(_age or 0.0))
            props_ok = False
        if props_ok:
            if game is not None:
                game.props_age_s = _age                      # the players' own, see `player_price_stamp`
            for k, lines in parse_event_lines(payload, prop_map).items():
                index.setdefault(k, []).extend(lines)
            # The sharp book's own pairs, kept apart from the shopped
            # field — see `parse_event_sharp_lines`.
            for k, lines in parse_event_sharp_lines(payload, prop_map).items():
                sharp_index.setdefault(k, []).extend(lines)
            # A market asked near tip only (`late_props`) lands on its game the way a main line does (`menu`); the
            # menu's census and the pulled-players memory below still read the player markets alone.
            if late_props:
                for k, disp in parse_event_players(payload, late_props).items():
                    late_menu.setdefault(k, {"player": disp, "home": home, "away": away})
            # THE LADDERS, parsed with their own map so a rung never lands
            # in the shopped field. Absent from a payload bought before
            # they shipped, or from a book that hangs none: empty, and
            # the board is exactly what it was.
            if alt_map:
                for k, lines in parse_event_lines(payload, alt_map).items():
                    alt_index.setdefault(k, []).extend(lines)
                for k, lines in parse_event_sharp_lines(payload, alt_map).items():
                    alt_sharp_index.setdefault(k, []).extend(lines)
            for k, disp in parse_event_players(payload, cfg["markets"]).items():
                menu.setdefault(k, {"player": disp, "home": home, "away": away})
            if read_map:
                for k, quotes in parse_event_scorers(payload, read_map).items():
                    scorer_index.setdefault(k, []).extend(quotes)
                    # Which game the quote belongs to — the check below
                    # needs it, and a scorer quote carries no teams.
                    scorer_pairs.setdefault(k, (home, away))
                    if k[1] in ("first_td", "first_basket") and quotes:
                        keep = result.first_td if k[1] == "first_td" else result.first_basket
                        ft = keep.setdefault(k[0], {
                            "player": quotes[0].get("player") or k[0], "home": home, "away": away,
                            "quotes": []})
                        ft["quotes"].extend(quotes)
                    elif k[1] in DOUBLES_MARKETS and quotes:
                        dd = result.doubles.setdefault(f"{k[0]}|{k[1]}", {
                            "player": quotes[0].get("player") or k[0], "market": k[1],
                            "home": home, "away": away, "quotes": []})
                        dd["quotes"].extend(quotes)
            # This payload's whole player menu, stat props and scorers both,
            # into the pull memory; who the books have since dropped, before
            # kickoff, goes on the game.
            try:
                _who = set(parse_event_players(payload, cfg["markets"]).values())
                if scorer_map:
                    _who |= set(parse_event_players(payload, scorer_map).values())
                _gone = _priced.see(ev.get("id") or "", sorted(_who), _age)
                _mark_pulled(ev, game, _gone, home, away)
                if game is not None and _age is not None:       # who has a price, and as of when (engine/hoopsdown)
                    import time as _tm
                    game.priced_players, game.priced_at = sorted(_who), _tm.time() - float(_age)
            except Exception:                                # noqa: BLE001
                pass
        elif _prop_leg:
            # TOO OLD TO PRICE FROM IS NOT A RETURN. A payload past the
            # show ceiling prices nobody, and it brings nobody back either:
            # who the books took down is still the memory's answer from the
            # pulls that were fresh (asked with no age, so nothing is
            # recorded). Without it a stale build carried no pulled players,
            # and the report's change log read every one as "props are back
            # up" — then "took his props down" again on the next fresh pull.
            try:
                _mark_pulled(ev, game, _priced.see(ev.get("id") or "", [], None), home, away)
            except Exception:                                # noqa: BLE001
                pass
        # Attach real game-market prices to the matching game (each leg gets
        # its own moneyline/total/spread).
        #
        # …ONLY IF THE PAYLOAD IS YOUNG ENOUGH TO BE A PRICE. See
        # MAX_GAME_PRICE_AGE: this path serves a cached payload at any
        # age on a declined cycle, and a game market read off a stale one
        # is the wrong number rather than an old one. The player markets
        # were asked the same question above, against their own ceiling.
        if game is not None and not price_is_showable(_age):
            result.stale_game_prices += 1
            result.stale_price_age_s = max(result.stale_price_age_s or 0.0,
                                           float(_age or 0.0))
            game = None
        if game is not None:
            game.price_age_s = _age
            game.priced_from = "event"
            game.price_stale = not price_is_current(_age)
            if game.price_stale:
                result.shown_stale_game_prices += 1
                result.shown_stale_price_age_s = max(
                    result.shown_stale_price_age_s or 0.0, float(_age or 0.0))
            mls = parse_event_h2h(payload, cfg["teams"])
            if home in mls and away in mls:
                game.home_ml = mls[home]
                game.away_ml = mls[away]
                _bk = best_h2h_books(payload, cfg["teams"])
                game.home_ml_book = _bk.get(home, "")
                game.away_ml_book = _bk.get(away, "")
                # COUNTED, NOT ENFORCED — see `unattributed_ml`.
                if not (game.home_ml_book and game.away_ml_book):
                    result.unattributed_ml += 1
                _fair = consensus_h2h_fair(payload, cfg["teams"])
                game.home_ml_fair = float(_fair.get(home) or 0.0)
                result.moneylines += 1
            # The sharp book's own pair rides along as the fair-value anchor.
            for bk, prices in parse_event_h2h_by_book(payload, cfg["teams"]).items():
                if bk == BOOK_TITLES.get("pinnacle") and home in prices and away in prices:
                    game.sharp_home_ml = prices[home]
                    game.sharp_away_ml = prices[away]
            # …AND WHAT EVERY BOOK CHARGED FOR IT, off the same parse.
            # Measurement only: nothing downstream prices off this, and
            # `engine/bookvig` says at length why it does not (the de-vig
            # assumption is worth 0.70 points at a sharp book's margin
            # across this band — about a third of `potd.MIN_EV`, which is
            # not a reason to move a book up a tier).
            #
            # ONCE PER EVENT, NOT ONCE PER BOOK. This sat one level in,
            # inside the `for bk, prices` loop above, so every event was
            # added to the census once for each bookmaker quoting it —
            # fifteen-odd times on a well-covered game. `add_event` walks
            # the whole payload itself, so the counts in `book_margins.py`
            # were inflated by however many books happened to answer, and
            # inflated by a DIFFERENT factor per sport and per slate. The
            # ORDER of the margins survived it (every book was
            # over-counted by the same factor within an event) which is
            # why the report still read plausibly. The event-level path
            # above has always had this outside its loop; this is the
            # copy that drifted.
            bookvig.Census(result.book_vig).add_event(payload, cfg["teams"])
            tot = parse_event_totals(payload)
            if tot:
                game.total, game.total_over_odds, game.total_under_odds = tot
                game.total_measured = True     # a book posted it
                _tb = best_total_books(payload)
                game.total_over_book = _tb.get("over", "")
                game.total_under_book = _tb.get("under", "")
                if not (game.total_over_book and game.total_under_book):
                    result.unattributed_total += 1
            sp = parse_event_spreads(payload, cfg["teams"], home, away)
            if sp:
                game.spread, game.spread_home_odds, game.spread_away_odds = sp
                game.spread_measured = True    # a book posted it
                _sb = best_spread_books(payload, cfg["teams"], home, away)
                game.home_spread_book = _sb.get(home, "")
                game.away_spread_book = _sb.get(away, "")
                if not (game.home_spread_book and game.away_spread_book):
                    result.unattributed_spread += 1
            stot = parse_event_totals(payload, only_books=SHARP_BOOKS)
            if stot:
                game.sharp_total, game.sharp_total_over_odds, \
                    game.sharp_total_under_odds = stot
            ssp = parse_event_spreads(payload, cfg["teams"], home, away,
                                      only_books=SHARP_BOOKS)
            if ssp:
                game.sharp_spread, game.sharp_spread_home_odds, \
                    game.sharp_spread_away_odds = ssp

    if failure is not None and not result.events_used:
        raise failure                                  # nothing bought and nothing kept: the caller says why
    result.from_cache = cache_only or bool(result.asks_failed and not bought)

    # THE LOOSE FALLBACK. `_name_key_loose` already knew "Jim Jarvis" and
    # "James Jarvis" were one player — it was used only to REPORT the miss,
    # under a comment calling it "we paid for this price and threw it
    # away", which is exactly what then happened. Measured live on
    # 2026-08-22: three MLB prices bought and discarded on one slate.
    #
    # ONLY WHEN IT IS UNAMBIGUOUS. A first initial and a surname is a weak
    # key — two "J Rodriguez" on one slate is an ordinary Tuesday — so the
    # fallback fires only when exactly ONE book entry carries that loose
    # key for that market. Attaching the wrong player's price is a worse
    # outcome than attaching none: a missing price shows as no bet, and a
    # wrong price shows as a bet at a number nobody offered.
    loose: dict[str, list] = {}
    loose_hits: set = set()
    for (nkey, market), info in menu.items():
        k = f"{_name_key_loose(info['player'])}|{market}"
        loose.setdefault(k, []).append((nkey, market))
    # ONE ON EACH SIDE, AND HIS OWN GAME PROVEN (2026-11-06). A unique book
    # entry was not enough: in Week 1 A.J. Brown played the Wednesday opener,
    # and on the Sunday his quotes were long gone from the menu while Amon-Ra
    # St. Brown's were the only "a brown" on it, so A.J. Brown's prop took
    # them. The snapshot file kept them under both names and Ethan's first
    # close-line repair read St. Brown's 62.0 as A.J. Brown's close (his own
    # had been 64.5). Both men were on the slate, so the key was never one
    # man's; and a price is taken this way only from a game the prop's team
    # is proven to be in (`_own_game_proven`), never from one it cannot place.
    slate_loose: dict[str, set] = {}
    for _p in slate.props:
        slate_loose.setdefault(f"{_name_key_loose(_p.player)}|{_p.market}", set()).add(
            normalize_name(_p.player))

    scorer_markets = set(scorer_map.values())
    late_prop_markets = set((cfg.get("late_props") or {}).values())
    for prop in slate.props:
        if prop.market in scorer_markets:
            # Yes/No quotes become lines at 0.5 — "over half a touchdown"
            # IS "scores at least one", and downstream (the long-shot
            # candidate builder, the line index, the journal) all speak
            # SportsbookLine. A prop no book quoted keeps its empty list
            # and is NOT reported unmatched — books price a dozen skill
            # players a game, not a roster, and absence is the norm here.
            quotes = scorer_index.get((normalize_name(prop.player),
                                       prop.market)) or []
            if quotes and _wrong_game(prop, scorer_pairs.get(
                    (normalize_name(prop.player), prop.market))):
                result.wrong_game += 1
                quotes = []
            if quotes:
                prop.lines = [SportsbookLine(
                    book=q["book"], line=0.5, over_odds=int(q["yes_odds"]),
                    under_odds=(int(q["no_odds"])
                                if q.get("no_odds") is not None else None))
                    for q in quotes]
                result.scorers_matched += 1
            continue
        hit_key = (normalize_name(prop.player), prop.market)
        lines = index.get(hit_key)
        if not lines:
            lk = f"{_name_key_loose(prop.player)}|{prop.market}"
            cands = loose.get(lk)
            if cands and len(cands) == 1 and len(slate_loose.get(lk, ())) == 1:
                lines = index.get(cands[0])
                _info = menu.get(cands[0]) or late_menu.get(cands[0]) or {}
                if lines and not _own_game_proven(prop, (_info.get("home"), _info.get("away"))):
                    result.loose_refused += 1
                    lines = None
                if lines:
                    hit_key = cands[0]
                    result.loose_matched += 1
                    loose_hits.add((normalize_name(prop.player), prop.market))
        # THE PRICE MUST COME FROM THE PROP'S OWN GAME. The index is keyed
        # by name and market across every event on the pull, which is
        # right for a man who is where the slate says he is and wrong
        # for one who has moved: Isiah Pacheco filed under the Chiefs
        # (Ethan, 2026-09-15) took the Lions' game's price and priced a
        # card for a game they were not playing in. `menu` remembers which
        # event priced each key; a pair that does not contain the
        # prop's team is refused, counted, and the prop stays proxy.
        if lines:
            info = menu.get(hit_key) or late_menu.get(hit_key) or {}
            if _wrong_game(prop, (info.get("home"), info.get("away"))
                           if info else None):
                result.wrong_game += 1
                lines = None
        if lines:
            prop.lines = lines
            result.matched += 1
            prop.sharp_lines = list(sharp_index.get(
                (normalize_name(prop.player), prop.market)) or [])
        elif prop.market not in late_prop_markets:
            # A market asked near tip only has no price through the day by design, never a name miss.
            result.unmatched.append(f"{prop.player} ({prop.market})")
        # The ladder rides whether or not a main line matched: a rung is
        # a real price with its own probability, and the Most Likely
        # board can stand on one where the Edge board has no main line
        # to shop. Under the EXACT key only — the loose first-initial
        # fallback above is a safety net for a main line, and a wrong
        # player's ladder is worse than none.
        nk = (normalize_name(prop.player), prop.market)
        prop.alt_lines = list(alt_index.get(nk) or [])
        prop.alt_sharp_lines = list(alt_sharp_index.get(nk) or [])
        if prop.alt_lines:
            result.alt_matched += 1

    # The reverse gap: book-priced players with NO slate prop to land on
    # (not in a posted or projected lineup). Surface them so the caller can
    # build props straight from the book's menu — the lines exist, they're
    # real, and dropping them was leaving the board behind the books.
    matched_keys = {(normalize_name(p.player), p.market) for p in slate.props}
    for k, info in menu.items():
        if k in matched_keys:
            continue
        result.book_only.append({"player": info["player"], "market": k[1],
                                 "home": info["home"], "away": info["away"],
                                 "lines": index.get(k, [])})
    result.name_misses = _name_near_misses(slate, menu, matched_keys,
                                           recovered=loose_hits)

    # Append a timestamped snapshot so repeated runs build a line-movement
    # history (engine.linemoves reads it; proxy lines are skipped).
    if result.matched and not result.from_cache:
        # Cached prices are re-reads of an already-recorded snapshot; only a
        # paid pull carries new line-movement information.
        from ..linemoves import record_snapshots
        # The slate comes along so each row carries its game's start time:
        # this same call returns IN-PLAY prices for games already running
        # (see this function's docstring), and an in-play price must never
        # be mistaken for a closing line.
        # An NFL kickoff is nflverse's bare Eastern clock ("20:15"); named
        # here so the stamp exists — without it no NFL snapshot was ever
        # cut as in-play, and in-game lines became "closes" (2026-09-29).
        record_snapshots(slate.props, slate=slate,
                         clock_tz="America/New_York" if sport == "nfl" else None)

    _priced.save()
    return result
