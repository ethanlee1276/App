"""What is behind the paywall, and why it cannot be walked around.

Ethan, 2026-08-16: *"now we need to introduce the paywall for the site."*
Picks paid, the record free, $20 a month.

THE BYPASS THIS EXISTS TO PREVENT
---------------------------------
Caddy serves `web/data/*.json` straight off disk — that is the whole
reason the site is fast, and it means the app never sees those requests.
A paywall enforced in JavaScript would therefore be decorative: the first
thing anybody who wanted the picks for free would try is

    curl https://qellysbook.com/data/recommendations.json

…and they would have the entire board. Hiding a `<div>` does not hide a
file.

So the rule here is stronger than a check. **The file on the public path
IS the free version.** The build writes the redacted copy to `web/data/`
and the full copy to `data/built/`, which is outside the web root and
which Caddy has no route to. A curl against the public path returns
exactly what a signed-out visitor sees, because the paid fields were
never written there. The bypass cannot exist, rather than being guarded
against — there is no code path that leaks, because there is no copy to
leak.

Subscribers get the full board from `/api/board/<name>`, which is served
by the app, where the session cookie and the `subscriptions` row are
both in reach.

WHY FIELDS AND NOT FILES
------------------------
The obvious design — paid files, free files — does not survive contact
with the data. `recommendations.json` carries the free schedule (`games`,
`playoff_picture`, `fatigue`) in the same object as the paid picks
(`recommendations`, `game_bets`, `long_shots`, `market_scan`). Gating the
file would take tonight's slate down with the picks, and splitting every
build's output into two files would be a rewrite of eight pipelines.
Stripping keys is the smaller and more honest change.

WHAT A LOCKED BOARD SAYS
------------------------
`redact()` leaves a `locked` block behind: the name of each withheld
field and HOW MANY rows were in it. A visitor is told "14 picks behind
the subscription", not shown an empty page that looks like a slate with
nothing on it. This site's whole argument is that it does not misrepresent
its own output, and "no picks tonight" when there are fourteen would be
exactly that — with the added cost that an empty board is a worse
advertisement than a locked one.

THE RECORD IS NEVER REDACTED. It is the evidence the subscription is
sold on, and a proof nobody can read persuades nobody.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .served import served

ROOT = Path(__file__).resolve().parents[1]

#: The served tree. `server.py` reads QB_WEB_DIR the same way and for the
#: same reason, and this follows it so the private half cannot be left
#: behind pointing at a different checkout.
#:
#: NOTHING IN PRODUCTION SETS IT — it is how the three server tests stand
#: a real server up on a temp copy of web/ — so with it unset this is
#: ROOT/web and the line below is exactly the constant it replaces.
_WEB = Path(os.environ.get("QB_WEB_DIR", "").strip() or (ROOT / "web"))

#: Where the FULL boards live: outside web/, so Caddy cannot route to them
#: even by accident. `web/data/` holds the redacted copies.
#:
#: A SIBLING OF THE SERVED TREE, not a fixed path under this checkout.
#: `seal` used to write here while READING a directory it was handed, so
#: a server told to serve a temp tree wrote that tree's private copies
#: into the developer's own `data/built/` — and `full_board` then read
#: them back out of it. The two ends cancelled, which is why it went
#: unnoticed, and they stop cancelling the moment a file is already
#: there: `seal` declines to overwrite an existing full copy, so
#: whichever fixture landed first stayed, and every later reader got it.
#: Found on this checkout, where `board_source("web/data/recommendations
#: .json")` returned a three-pick fixture from tests/test_paywall_bypass
#: instead of a board — the exact substitution `board_source` exists to
#: prevent, listed in its own docstring.
FULL_DIR = _WEB.parent / "data" / "built"

#: Fields that ARE the product. Present in the sport boards, stripped for
#: anyone without a live subscription.
#:
#: `market_scan` is here and it is worth saying why, because it looks like
#: raw market data rather than a pick: it is the arbitrage and middling
#: scan, which is a derived opinion about which prices are wrong. That is
#: the product under a different name.
PAID_KEYS = (
    "recommendations",
    "game_bets",
    "long_shots",
    "longshot_watch",
    # THE TOUCHDOWN SCENARIOS (engine/tdscenarios): our chance, our
    # reasons, ranked — the paid product under another name.
    "td_scenarios",
    # …AND THE SAME PROPS TWICE OVER, if an unsure quarterback plays and if
    # he sits (engine/qbscenario): our chance on each, the member's report's
    # own section. A new view of the board under a new key, once more.
    "qb_scenarios",
    # HOW LIKELY A CLUB ALREADY IN IS TO REST ITS FIRST MEN, and who plays instead (engine/lastgame): our chance and
    # our numbers, for the member's report.
    "last_game",
    "matchup_picks",
    # THE ONE MOST LIKELY BOARD (engine/likelyboard): every pick, tiered.
    "likely_board",
    # THE MAIN BOARD, which is the product under its own name — who we
    # think will actually hit. Ranked by likelihood rather than edge, and
    # every bit as much the thing somebody is paying for.
    "most_likely",
    # THE PUBLIC BETTING PERCENTAGES (engine/splits, 2026-10-24): licensed
    # from SharpAPI, so never handed to a reader who has not paid.
    "betting_splits",
    # …AND THE LIKELY LEGS ITS PRICE CAP KEEPS OFF (engine/likely.
    # PAST_CAP_HEAVIEST, 2026-10-22): a new view of the paid board is a new
    # key, as the next comment says three times over.
    "likely_past_cap",
    # THE SAME BOARD UNDER A SECOND NAME, and it leaked. `board_shelves`
    # groups the likelihood rows by market for the page's layout, which
    # means it carries a COPY of every row `most_likely` holds — player,
    # market, price and probability. Stripping one and not the other
    # emptied the board a reader sees and handed the identical rows back
    # in the next key down.
    #
    # This is the third time this file has been taught the same lesson
    # (predmarkets, then UFC's `picks`/`pass_list`), and the comment
    # below already names it: key-stripping only protects boards whose
    # keys were anticipated. A new view of a paid board is a new key.
    "board_shelves",
    # THE PICK OF THE DAY IS NOT HERE ANY MORE (Ethan, 2026-10-30: "make
    # the picks of the day free. just the pick of the day. not the best bet
    # or anything like that"). It was, as "the single most valuable row the
    # site publishes on a given day"; it is now the one pick a reader
    # without a plan is given, and `free_potd` below is its public copy —
    # the pick on a day it names one, and never the card's members' half:
    # the board's best bet on a day it sits out (`board_best`), the lean
    # it declined, or the live tracker (`live_potd`, still listed).
    "market_scan",
    "correlation",
    "parlays",
    # THE PARLAY ZONE'S SECOND POOL, added the day the screen learned to
    # run over Most Likely as well (2026-09-06). `parlays` above and
    # `most_likely` twenty lines up are both paid; a screen over one,
    # published under a key nobody added here, would hand a paid board's
    # rows back for free in ticket form.
    #
    # THE FOURTH TIME THIS FILE HAS BEEN TAUGHT IT — predmarkets, UFC's
    # picks/pass_list, board_shelves, now this. The lesson each time is
    # the same one the comment above already states: a new VIEW of a paid
    # board is a new KEY, and key-stripping only protects the keys
    # somebody remembered.
    "likely_parlays",
    # THE TWO-LEG PARLAYS (engine/twoleg, the Parlays page, 2026-10-31): both
    # pools' tickets, legs and all — a paid board's rows in parlay form.
    "two_leg",
    # THE HOLD'S MEMORY (engine/likely.HOLD_GRACE_MIN, 2026-09-24).
    # `likely_turnover.held_out` names the picks that left the board in
    # the last hour, with their numbers — a paid board's rows under a key
    # nobody would have remembered. The fifth time.
    "likely_turnover",
    # THE MATCHUP SCAN'S READS (engine/gamescan): each player's read and
    # the props it points at, with the model's probability. The rest of
    # the scan rides on the game, which is free; this is the half that
    # says who we think shines, so it is its own paid key — the strip
    # does not descend into the rows of `games`.
    "scan_reads",
    # THE GAME PLAN (engine/gameplan): the plays that fit, the plays to
    # avoid and where we disagree with the market, each with our chance —
    # the scan's reads and the board's rows under a seventh name. A new
    # view of a paid board is a new key.
    "game_plans",
    # EVERY QUOTED SCORER with our chance (engine/pipeline `td_field`) —
    # the whole touchdown watch list under another name.
    "td_field",
    # FIRST TOUCHDOWN (engine/firsttd, 2026-10-31): every quoted player's
    # chance by our numbers and the Long Shots picks taken from it — the
    # long-shot board under a new name, so a new paid key.
    "first_td",
    # FIRST BASKET (engine/firstbasket, 2026-10-31): the NBA's Long Shots
    # board, in first_td's shape — a paid key for the same reason.
    "first_basket",
    # GOAL SCORERS (engine/nhl/scorers, 2026-12-07): hockey's Long Shots
    # board in the same shape — every priced skater's chance by our numbers
    # (`rows`), the unpriced ones' (`ours`) and the picks. Its `picks` alone
    # were stripped by name; the rest are the same paid numbers in a list.
    "goal_scorers",
    # DOUBLE-DOUBLES AND TRIPLE-DOUBLES (engine/nbadoubles, 2026-12-07): the
    # NBA's second Long Shots board in the same shape — every priced player's
    # chance (`rows`, `by_game`), the unpriced ones' (`ours`) and the picks.
    "doubles",
    # THE GAME REPORT (engine/gamereport, 2026-10-19): every NFL game
    # written out, its "who's guarding who" verdicts and its players to
    # watch built from the scan's reads — `scan_reads` under an eighth
    # name. No prop picks are in it; the reads are the paid half all the
    # same. Remembered in the edit that made it, the only time it is cheap.
    #
    # ALL OF IT, NOT JUST ITS PICKS (Ethan, 2026-11-20: "free accounts DO NOT
    # get the parlays and picks in the game report ... Ok I take that back I
    # don't want the game reports to be free"). A free version with the
    # picks taken out was considered and turned down: the whole report is a
    # member's, its words, its reads and its call as much as its picks and
    # parlays. tests/test_the_game_report_is_a_members.py holds every door.
    "game_reports",
    # WHAT HAPPENED TO EACH PICK (engine/gameresults, 2026-11-16): the
    # journal's verdict on every graded pick, which names the picks.
    "pick_results",
    # EVERY BET THE GAME REPORTS POST (engine/reportbets, 2026-11-16): the
    # reports' picks in one list, with prices and our chance, for the Report
    # Picks page — the picks under another name, so a paid key.
    "report_bets",
    # A STARTED GAME'S PICKS, KEPT FROM BEFORE ITS START (engine/reportkeep,
    # 2026-11-16): the rows its page drew, with our chance and the price.
    "kept_picks",
    # EVERY UFC FIGHT, WRITTEN OUT (engine/ufc/report, 2026-11-16): the
    # card's picks, chances and grades in words, so as paid as `picks`.
    "fight_reports",
    # EACH GAME'S PARLAYS (engine/gameparlays, 2026-11-14): two or three
    # three-leg tickets and three scorer pairs a game, every leg a paid pick with our
    # chance — the boards under a ninth name, so a paid key.
    "game_parlays",
    # THE SGPX PARLAYS (engine/sgpx, step ACI): the same legs across games, so as paid as `game_parlays`.
    "sgpx",
    "edge_board",
    "futures",
    # UFC NAMES ITS PICKS DIFFERENTLY, AND THAT WAS A LIVE HOLE. Found
    # 2026-08-22 with QB_PAYWALL=1 on the box: engine/ufc/model.py returns
    # its board under `picks`, `pass_list` and `near_misses`, none of
    # which any entry above matched — so `curl /data/ufc.json` returned
    # every fighter, price and stake to anyone who asked.
    #
    # This is the failure PAID_FILES was added to catch for predmarkets
    # ("key-stripping only protects boards whose keys were anticipated"),
    # and UFC slipped through the same gap from the other side: it is not
    # wholly paid — the card, the weigh-ins and the fight order are free
    # facts — so only its pick keys can go.
    "picks",
    "pass_list",
    "near_misses",
    # MLB'S OWN NAMES FOR THE SAME TWO THINGS, found by looking for the
    # UFC hole's siblings. `near_miss` rows carry player, side, line,
    # odds, book, edge, hit_prob and grade — that is a pick with a
    # sentence about why it was not taken, which is still the product.
    # `priced_out` is worse: it is filtered straight out of
    # `recommendations`, so its rows ARE recommendation rows.
    "near_miss",
    "priced_out",
    # …and the basketball slate's every gate miss (engine/nba/pipeline, step AJN), which the build journals and takes
    # out of the board before it is written; named here too so a future merge cannot publish it.
    "near_miss_rows",
    # TONIGHT'S OPEN POSITIONS. Every row carries player, market, side,
    # line, the price we took and the stake — which is tonight's card
    # with "already placed" written on it, and worth exactly as much to
    # somebody who has not paid.
    #
    # It costs a free visitor nothing: renderLivePicks only runs inside
    # the main board render, and the main board is behind the wall
    # already, so the only reader losing these is a `curl` of the public
    # file. The Record page — settled picks, graded, in the past — is
    # untouched and stays free, because that is the evidence, not the
    # product.
    "live_picks",
    # THE PICK OF THE DAY WHILE ITS GAME RUNS, shipped 2026-09-16 under a
    # key of its own (`livepicks.POTD_TRACKER_CATEGORIES` says why it is
    # not folded into `live_picks`). It carries the player, market, side,
    # line and the price we took — `pick_of_the_day` with a score and our
    # live chance beside it. The pick went free on 2026-10-30; following it
    # play by play with that chance stayed a member's.
    #
    # THE FIFTH TIME THIS FILE HAS BEEN TAUGHT THE SAME LESSON —
    # predmarkets, UFC's picks/pass_list, board_shelves, likely_parlays,
    # now this. A NEW VIEW OF A PAID BOARD IS A NEW KEY, and key-
    # stripping only ever protects the keys somebody remembered. This one
    # was remembered in the same edit that created it, which is the only
    # time it is cheap.
    "live_potd",
    # THE GAME REPORTS' OWN PICKS WHILE THEIR GAMES RUN (step AAS, 21
    # November 2026; livepicks.REPORT_TRACKER_CATEGORIES): every report
    # pick with its player, line, price and the number so far. The reports
    # are a member's (Ethan, 2026-11-20: "I don't want the game reports to
    # be free"), and so is following their picks. Remembered in the edit
    # that made it, as the Pick of the Day's was.
    "live_report",
    # THE OVER/UNDER PAGE'S PICKS WHILE THEIR GAMES RUN (8 December 2026; livepicks.OVERUNDER_TRACKER_CATEGORIES):
    # the page is a member's, so following its picks is too. Remembered in the edit that made it.
    "live_overunder",
)

#: PAID KEYS THAT BELONG TO ONE BOARD ONLY.
#:
#: `PAID_KEYS` above is applied to every mixed board, which is right for
#: `recommendations` and wrong for `coins`: the sport boards all speak
#: roughly the same vocabulary, and a global entry for an ordinary English
#: word would strip it off any future board that happened to use the name
#: for something harmless. So a board whose product has a board-specific
#: name declares it here instead.
#:
#: ADDED 2026-08-22, answering Ethan on their own audit output: *"remeber we
#: talked about there not being a free plan and only the 3 day trial with
#: full access. so why is it should free for all of that"*. The paywall
#: page sells "The full fantasy suite — draft kit, mock draft, lineups,
#: trades" and "the meme-coin scanner" as things you pay for, and both
#: boards were in FREE_FILES, published whole. That is not a free plan by
#: policy — it is two advertised features given away by omission, which is
#: worse, because nobody decided it.
#:
#: WHAT IS *NOT* HERE IS THE POINT. Neither board is wholly paid, because
#: most of what is in them is fact rather than opinion:
#:
#:   fantasy.json   free: `usage` (snap counts, target share, air yards —
#:                  ingested stats), `rates`, `schedule`, `camp`,
#:                  `trending` (Sleeper's own adds/drops), `season`.
#:                  paid: `draft_kit` and `ranks` (our board), `buy_sell`
#:                  (buy-low/sell-high — an opinion about a player's
#:                  price), `scripts` (game scripts, sold by name on the
#:                  paywall page).
#:
#:   memecoins.json free: `n`, `gated`, `risk_gate`, `notes`, `status` —
#:                  the counts, which make the locked state say "42
#:                  scored, 18 behind the risk gate" instead of nothing.
#:                  paid: `coins` (every coin with our momentum score,
#:                  risk score and exit signals) and the `rocket`/`exits`
#:                  lists, which are the scan's two answers.
#: FANTASY IS FREE (Ethan, 2026-10-25, choosing among the free tier's
#: options: "Free — they see lineup scores and start/sit help, never a line,
#: an edge or a pick"). The draft kit, our ranks and buy/sell are fantasy
#: opinions, not bets, and open with the room; the game scripts stay paid —
#: they are sold by name on the plans page and read straight into bets.
PAID_KEYS_BY_FILE = {
    "fantasy.json": ("scripts",),
    "memecoins.json": ("coins", "rocket", "exits"),
    # THE TWO RACES (engine/cfprace, engine/nbacup; Ethan, 2026-10-29): the
    # standings and the field if it started today are facts read off the
    # poll and the scoreboard, and free; every number our model put on them
    # — the chances, each game left at our price, the games that swing it —
    # is the model's output, as the futures boards are.
    # …and, from selection day, our line on each playoff game (2026-11-03).
    "cfp_race.json": ("chances", "remaining", "swing", "bracket_lines"),
    # …and our line on each knockout game still to play (2026-11-03).
    "nba_cup.json": ("chances", "remaining", "swing", "bracket_lines"),
    # The NFL's playoff race (engine/nflrace, 2026-11-03): the standings and
    # the seeds if it ended today are facts off the results, free; the
    # chances, the games left at our price and the swing games are ours.
    # …and, in the playoffs, our line on each game still to play (2026-12-29).
    "nfl_race.json": ("chances", "remaining", "swing", "bracket_lines"),
    # The NCAA tournament race (engine/ncaarace, 2026-11-14): the
    # conference races, the field if the season ended today and the bubble
    # are free, as every race's "if it ended today" is; the chances, each
    # school's games at our price, its chance at the automatic bid, the
    # swing games and our line on each tournament game are the model's.
    "ncaa_race.json": ("chances", "remaining", "swing", "bracket_lines", "bids"),
    # The NBA's and the NHL's playoff races (engine/seasonrace, 2026-11-17):
    # the field if it ended today and the standings are free; the chances
    # are the season simulation's, members' as on the Futures page.
    "nba_race.json": ("chances",),
    "nhl_race.json": ("chances",),
    # THE OVER/UNDER PAGE (engine/overunder, 2026-12-07): our call on every
    # player line still to play and the picks it pulled are as much the
    # product as its picks (`picks`, already paid everywhere).
    "over_under.json": ("lines", "pulled"),
    # THE CRYPTO PAGE (crypto_build.py, 2026-12-15): the market list, the charts, the headlines and the read's own
    # record are facts anyone can look up, free; the direction read on each coin is ours, members' as the radar's is.
    "crypto.json": ("reads",),
}


def paid_keys_for(name: str = "") -> tuple:
    """Every key that must be stripped from this board.

    Takes a bare file name; anything else gets the global tuple, which is
    the safe direction — a caller that has lost the name over-gates
    rather than under-gates.
    """
    return PAID_KEYS + PAID_KEYS_BY_FILE.get(Path(str(name or "")).name, ())


#: Files that are paid in their entirety — no free half to preserve.
PAID_FILES = (
    "futures_cfb.json", "futures_mlb.json", "futures_nba.json",
    "futures_nfl.json", "backtest.json", "kalshi.json",
    # College basketball's title futures (engine/ncaarace, 2026-11-14).
    "futures_cbb.json",
    # Hockey's, built by futures_build since 2026-10-03 and never listed:
    # `redact` stripped only the generic paid keys, which `teams` is not,
    # so every club's playoff and Cup chances sat on the public path — the
    # one league's season simulation that was free (found 2026-11-17).
    "futures_nhl.json",
    # `day_top_pick.json` was here, paid whole, while the per-league card
    # was paid. It is the same object promoted to the top level, so it went
    # free with the card on 2026-10-30 — see MIXED_FILES and `free_top_pick`.
    # The live feed: every entry names a pick — an edge appearing IS a
    # recommendation — so the whole file is the model's output.
    "feed.json",
    # The sweat page: every row is a journaled pick with a live model
    # number on it.
    "sweat.json",
    # predmarkets.json is the SAME BOARD as kalshi.json under pm_build's
    # default --out, and it was nearly missed. Its picks live in `rows`,
    # which no entry in PAID_KEYS matches, so a board named this way would
    # have been published whole — the silent direction of the failure.
    # Named files are the safety net for exactly this: key-stripping only
    # protects boards whose keys were anticipated.
    "predmarkets.json",
    # ZENO'S BETS — every prop and parlay he has riding or has settled,
    # bet by bet (engine/zeno.PAID_BOARD). Ethan, 2026-09-26: "you only
    # get access to the bets if you paid to get access for the website."
    # His TOTALS stay free in record.json: they are the proof, these are
    # the product.
    "zeno.json",
    # THE CRYPTO PAGE'S MEMBERS' HALF (crypto_build.py, 16 December 2026): every coin's read, the outlook's
    # chances and ranges, and the day's report — the model's output, loaded when a member opens a coin.
    "cryptoreads.json",
)

#: PAID FIELDS ON THE ROWS OF A FREE LIST, by file: {file: (list key, fields)}.
#: `_strip` deliberately does not descend into lists (its docstring says why),
#: so a board whose rows are half free and half paid names them here.
#:
#: THIS WEEK IN FANTASY POINTS (engine/fantasyweek), free since 2026-10-25
#: with the Fantasy room: a player's points, his chance to play, the
#: matchup, his role change and his injury line are a fantasy answer. His
#: stat line (`proj`, `volume`) is the prop board's own median on every
#: market and his touchdown chance is the anytime-TD price's number — read
#: beside a book's line, either is a pick — and the script and the model's
#: reads are the paid analysis. Those stay behind the plan.
ROW_PAID_KEYS_BY_FILE = {
    # THE DRIVE SIMULATION ON EACH NFL GAME (engine/drivesim, `games[].sim`):
    # the model's own replay of the game, its win share, cover and over. The
    # game report quotes it ("our simulation of the game, drive by drive,
    # 4,000 times: the Lions 58%") and the game page's replay panel draws it,
    # which a free account never sees (detail.js, the walled page); it rode
    # every public game row all the same until the game reports were made a
    # member's, all of it (Ethan, 2026-11-20: "I don't want the game reports
    # to be free"). The rest of the row is the game's facts, and stays.
    #
    # AND HOW OFTEN EACH KIND OF GAME HAPPENS THERE, with what the picks share (`kinds`, engine/scriptodds.stamp): the
    # simulation's own numbers and a sentence that names our picks.
    "recommendations.json": ("games", ("sim", "kinds")),
    # ...AND EVERY OTHER LEAGUE'S, the same Sim Games numbers its report quotes (engine/simgameboard
    # .attach_report_sims, 7 December 2026): the play-by-play sims' win, cover and over, a member's like the rest.
    "cfb.json": ("games", ("sim", "kinds")),
    "nba.json": ("games", ("sim", "kinds")),
    "wnba.json": ("games", ("sim", "kinds")),
    "cbb.json": ("games", ("sim", "kinds")),
    "nhl.json": ("games", ("sim", "kinds")),
    "mlb_recommendations.json": ("games", ("sim", "kinds")),
    # A team defense's expected sacks, takeaways and touchdowns (`dst`,
    # engine/dstproj) are its stat line: paid like a player's `proj`.
    "fantasy_week.json": ("players", ("proj", "volume", "td_prob", "td_quoted", "td_reasons",
                                      "read", "script", "reasons", "dst")),
    # Tonight's NBA, WNBA and NHL fantasy points (engine/fantasy_daily): the
    # points free, the stat line under them (the board's own medians) paid.
    "fantasy_nba.json": ("players", ("proj",)),
    "fantasy_wnba.json": ("players", ("proj",)),
    "fantasy_nhl.json": ("players", ("proj",)),
    "fantasy_cbb.json": ("players", ("proj",)),
}

#: …and the ones that must NEVER be touched, named rather than inferred.
#:
#: THE TEST FOR THIS LIST IS "IS IT A FACT OR IS IT AN OPINION", not "is
#: it nice to have". Everything here is either something that happened
#: (a score, an injury designation, a roster move, a standing, a fixture
#: list) or something already graded and published as evidence. None of
#: it is the model's output, so none of it is what the subscription
#: sells, and gating it would only make the site useless to somebody
#: deciding whether to start the trial.
#:
#: `record.json` and `memerecord.json` are here for a stronger reason
#: than that: they ARE the pitch. "Every pick graded in public, wins and
#: losses" is the only claim this site makes that a stranger can check,
#: and the paywall page's own proof block reads from record.json. A proof
#: nobody can read persuades nobody.
#:
#: WHAT WAS REMOVED FROM THIS LIST, 2026-08-22. Ethan, reading a
#: `--paywall-audit` run: *"remeber we talked about there not being a
#: free plan and only the 3 day trial with full access. so why is it
#: should free for all of that"*. He was right about two of them —
#: `fantasy.json` and `memecoins.json` were published whole while the
#: paywall page sold "The full fantasy suite" and "the meme-coin
#: scanner" as things you pay for. Both are now MIXED_FILES: the facts
#: inside them (usage, rosters, schedule, the graded record) stay free
#: and the model's output inside them is stripped. See PAID_KEYS_BY_FILE.
FREE_FILES = (
    "record.json", "memerecord.json", "injuries.json",
    # The crypto page's search index (crypto_build.refresh_index, 16 December 2026): each of the top ~2,500 coins'
    # name, symbol, logo, rank, price, market cap and moves — CoinGecko's market data, nothing of the model's.
    "crypto_index.json",
    # record.json without the sections only the Record page reads
    # (ledger.RECORD_PAGE_ONLY): a strict subset of a free file, written
    # beside it for the first screen (the speed pass, 2026-10-09).
    "record_head.json",
    # The forecast chain's outside witness (engine/witness): anchors,
    # per-day counts, and the picks of days whose games are over — the
    # same picks the Record page already shows settled. Free by nature:
    # a proof nobody can read proves nothing.
    "witness.json", "community.json",
    # League headlines — titles and links out to their publishers, no
    # model output in the file at all (engine/sources/news.py). Facts
    # and furniture, free like the injuries beside them.
    "news.json",
    # Each game's watch between its report's builds (engine/reportwatch,
    # 2026-11-17): injury designations that moved and the headlines about
    # the two clubs. Made of the two free files above, and nothing else.
    "report_watch.json",
    # Which of ESPN's feeds showed each NFL game's inactives first (engine/inactiveswatch, step ACH): counts and
    # times, no names and no model output.
    "inactives_watch.json",
    # Where the conferences (and the NBA) publish their availability reports, mapped from the box
    # (engine/cfbavailprobe, decision 20): the public pages' own tables and words, no model output.
    "cfb_availability_probe.json",
    # What the box's reader of the conferences' availability reports saw on its last read (engine/cfbavailread,
    # decision 20): each conference's answer, its size and a few of the schools' public filings, no model output.
    "cfb_availability_read.json",
    # The refresher's liveness stamp: when the last cycle finished and
    # how long cycles take on this box. Every visitor's stale bar reads
    # it, signed in or not, so gating it would break the one line on the
    # page that tells a reader whether the numbers are current.
    "heartbeat.json",
    "ufc_live.json",
    # nfl_preseason.json LEFT this list 2026-08-25 with the rest of the
    # preseason surface (Ethan: "get rid of the pre season section for
    # nfl"). Nothing builds it now; maintenance's RETIRED_BOARDS removes
    # the stale copy from web/data. Deregistered rather than kept "just
    # in case": an unknown board is treated as gated, which is the safe
    # direction if a stray copy ever reappears.
    # The fast MLB scoreboard (live_build.py). Free for the same reason it
    # is fast: it is scores and game state only, no prices — a public fact
    # the gate has no reason to redact, and the one file that must NEVER
    # wait on entitlement checks or the model. Registered here AFTER the
    # first deploy failed on it: the builder shipped without this line, the
    # dev container never runs the fast loop so the suite stayed green, and
    # the droplet — where the loop had already written the file — refused
    # the deploy. A registry is only as good as the discipline of adding to
    # it in the same commit as the thing it registers.
    "live_mlb.json",
    # THE FOUR THE MLB LINE ABOVE WARNED ABOUT, and its warning came true
    # word for word: livescore_build.py shipped on 2026-09-04 without
    # these, the dev container never runs the fast loop so the suite
    # stayed green, and the droplet — where the loop had already written
    # all four — refused the deploy with "built but unregistered". Free
    # for the same reason as live_mlb.json: scores and game state only,
    # nothing priced (tests/test_live_scoreboards.py asserts that rather
    # than taking this sentence on trust). The same file now asserts
    # every league the builder writes is registered HERE, so the next
    # league added cannot repeat this without the sandbox suite saying so.
    "live_nfl.json", "live_cfb.json", "live_nba.json", "live_wnba.json", "live_nhl.json",
    "live_cbb.json",
    "rosters_cfb.json", "rosters_mlb.json", "rosters_nba.json",
    "rosters_nfl.json", "rosters_ufc.json", "rosters_wnba.json", "rosters_cbb.json",
    "rosters_nhl.json", "nhl_lines.json",
    "standings_cfb.json", "standings_mlb.json", "standings_nba.json",
    "standings_nfl.json", "standings_wnba.json", "standings_nhl.json", "standings_cbb.json",
    # The book report card (engine/booksharp.payload, written by the
    # daily chores). Facts about BOOKS — early-price error vs the close,
    # who moves first — with no pick, no line and no model probability
    # in it. Shareable content is the point (roadmap #7), and a report
    # nobody can read shares nothing.
    "bookreport.json",
    # The streak game's slate. Free BY DESIGN, not by omission — it is
    # the acquisition feature, the thing a stranger plays before the
    # trial. It can be free because it contains no model output at all:
    # engine/streak.py publishes player, market, line, lock time and the
    # graded result, selects by price balance rather than edge, and
    # never writes a side, a projection or an EV. A question is a fact.
    "streak.json",
)


#: EVERY board the pipelines can produce, whether or not this machine has
#: built one. The classification test used to read `web/data/*.json` — so it
#: only ever checked the boards the DEV container happened to have, and
#: passed while the live server carried two it had never seen
#: (nfl_preseason.json and predmarkets.json). Found by deploy.sh on the
#: droplet: the second time this session a check was only as good as the
#: data underneath it.
#:
#: Listed by hand on purpose. Adding a board to a pipeline and not to this
#: tuple should be a failing test, not a silent default.
KNOWN_BOARDS = (
    "witness.json", "community.json",
    "recommendations.json", "mlb_recommendations.json", "nba.json",
    "wnba.json", "cfb.json", "ufc.json", "nhl.json", "cbb.json",
    "futures_cfb.json", "futures_mlb.json", "futures_nba.json",
    "futures_nfl.json", "futures_cbb.json", "futures_nhl.json", "backtest.json", "kalshi.json",
    "predmarkets.json",
    "record.json", "record_head.json", "injuries.json", "news.json", "fantasy.json",
    "memecoins.json", "crypto.json", "report_watch.json", "inactives_watch.json", "cfb_availability_probe.json",
    "cfb_availability_read.json",
    # The crypto page's members' reads and reports (PAID_FILES), and its search index of the top ~2,500 coins
    # (FREE_FILES: names, prices and market caps, CoinGecko's own market data).
    "cryptoreads.json", "crypto_index.json",
    # The races, written by cfb_build, nba_build and nfl_build
    # (engine/cfprace, engine/nbacup, engine/nflrace), and the NCAA
    # tournament's by nba_build for college (engine/ncaarace). Mixed: see
    # MIXED_FILES. The NBA's and the NHL's playoff races by futures_build
    # (engine/seasonrace), off the season simulation's own run.
    "cfp_race.json", "nba_cup.json", "nfl_race.json", "ncaa_race.json",
    "nba_race.json", "nhl_race.json",
    # Zeno's bets, written beside record.json by ledger.export_json and on
    # every owner post (engine/zeno.publish_tickets). Paid whole.
    "zeno.json",
    # The week's fantasy projections, written beside the NFL board by
    # nfl_build (engine/fantasyweek). Free points, paid workings
    # (ROW_PAID_KEYS_BY_FILE) since the Fantasy room went free, 2026-10-25.
    "fantasy_week.json",
    # Tonight's basketball and hockey fantasy points, beside their boards
    # (engine/fantasy_daily, 2026-10-27). Free points, paid stat lines.
    "fantasy_nba.json", "fantasy_wnba.json", "fantasy_nhl.json", "fantasy_cbb.json",
    # memes_build.py has written this since the meme ledger shipped and
    # nothing here had ever heard of it — the third time a pipeline grew
    # a board without telling the gate. Unregistered meant `is_free` said
    # no, so it went down the MIXED path, matched none of PAID_KEYS and
    # was published whole anyway. Right answer, reached by accident.
    "memerecord.json", "heartbeat.json", "feed.json", "sweat.json",
    "streak.json", "bookreport.json", "ufc_live.json", "live_mlb.json",
    "live_nfl.json", "live_cfb.json", "live_nba.json", "live_wnba.json", "live_nhl.json",
    "live_cbb.json",
    "rosters_cfb.json", "rosters_mlb.json", "rosters_nba.json",
    "rosters_nfl.json", "rosters_ufc.json", "rosters_wnba.json", "rosters_cbb.json",
    "rosters_nhl.json", "nhl_lines.json",
    "standings_cfb.json", "standings_mlb.json", "standings_nba.json",
    "standings_nfl.json", "standings_wnba.json", "standings_nhl.json", "standings_cbb.json",
    # The day's one pick across every league, and since 2026-10-30 every
    # league's card beside it, written by the refresh cycle rather than by
    # a build (launch._write_day_top_pick). Mixed: see MIXED_FILES.
    "day_top_pick.json",
    # The Simplified View's feed (engine/simplefeed, 7 December 2026), written
    # by the refresh cycle beside the day's top pick. Mixed: see MIXED_FILES.
    "simple_feed.json",
    # The Over/Under page (engine/overunder, 7 December 2026), written right
    # after the feed off the same boards. Mixed: see MIXED_FILES.
    "over_under.json",
)

#: Boards that are neither wholly free nor wholly paid: a free schedule and
#: paid picks in one object, handled by stripping keys rather than by name.
MIXED_FILES = (
    "recommendations.json", "mlb_recommendations.json", "nba.json",
    "wnba.json", "cfb.json", "ufc.json", "nhl.json", "cbb.json",
    # Not sports boards, same shape of problem: a feed's facts and the
    # model's read of them in one object. Their paid keys are named in
    # PAID_KEYS_BY_FILE rather than in PAID_KEYS, because `coins` and
    # `ranks` are ordinary words and a global entry would strip them off
    # any future board that happened to use the name.
    "fantasy.json", "memecoins.json", "crypto.json",
    # The College Football Playoff race, the NBA Cup, the NFL's race, the
    # NCAA tournament's and the NBA's and the NHL's playoff races: free
    # standings, a paid model half (PAID_KEYS_BY_FILE).
    "cfp_race.json", "nba_cup.json", "nfl_race.json", "ncaa_race.json",
    "nba_race.json", "nhl_race.json",
    # The day's top pick and every league's Pick of the Day: free picks,
    # members' leans and best bets (`free_top_pick`).
    "day_top_pick.json",
    # The Simplified View's feed: each league's counts, next game and next
    # post free; its `parlays` and `picks` are paid keys everywhere (PAID_KEYS).
    "simple_feed.json",
    # The Over/Under page: each league's counts free; its `picks` (PAID_KEYS)
    # and its every line's call and pulled picks (PAID_KEYS_BY_FILE) members'.
    "over_under.json",
    # Each row's points are free and its workings paid, per row rather than
    # per key: ROW_PAID_KEYS_BY_FILE.
    "fantasy_week.json", "fantasy_nba.json", "fantasy_wnba.json", "fantasy_nhl.json",
    "fantasy_cbb.json",
)

#: The switch. OFF by default, and that default is the whole reason this
#: can be built while the site is live and free.
#:
#: Wired in one step, the paywall would go dark the moment it deployed —
#: for everybody, Ethan included, because there is no Paddle account yet
#: and therefore no account that CAN be entitled. A flag means the code
#: ships, is tested, sits inert, and is switched on later on a chosen day
#: with the processor live. Off, `publish()` writes the full board to both
#: paths and nothing about the site changes.
ENV_ENABLED = "QB_PAYWALL"

#: Accounts that are entitled without paying. Comma-separated emails.
#:
#: NOT A BACK DOOR — the alternative to it is worse. Without this the only
#: route to an entitled account is a completed Paddle checkout, which
#: means Ethan cannot see their own board, cannot comp a tester, and cannot
#: honour a refund without issuing one through the processor and waiting.
#: It reads from the environment rather than the database so that it
#: cannot be granted by anything reachable from the web.
ENV_COMP = "QB_COMP_EMAILS"


#: THE SERVICE'S OWN ANSWER, for a process that cannot read the settings
#: (2026-11-17). The flag lives in /etc/qellys/env, which systemd hands
#: the service and which no other user can read. So a build run by hand as
#: the service's user — `sudo -u qellys python3 futures_build.py cbb
#: --odds`, a RUN_NEXT command — saw no flag, took the paywall for off and
#: wrote the full board onto the public path Caddy serves, where it stayed
#: until the next restart's seal. The service writes the flag it was
#: started with here at boot (`record_state`, from server.seal_on_boot).
STATE_FILE = FULL_DIR.parent / ".paywall_state"


def enabled() -> bool:
    raw = os.environ.get(ENV_ENABLED)
    if raw is None:
        return _service_said()
    return raw.strip().lower() in ("1", "true", "yes")


def _service_said() -> bool:
    """An unset flag is off — except in a process that cannot read the
    box's settings file, where unset means "not told". There the service's
    recorded answer stands, and with no record it fails CLOSED: a board
    sealed by mistake is put right by the service's next build of it, and
    a board leaked by mistake is already in a stranger's cache."""
    try:
        from .secrets import system_env_hidden
        hidden = system_env_hidden()
    except Exception:                                         # noqa: BLE001
        hidden = False
    if not hidden:
        return False
    try:
        return STATE_FILE.read_text(encoding="utf-8").strip() != "off"
    except OSError:
        return True


def record_state() -> bool:
    """The service, at boot: write the flag it was started with where a
    hand-run tool can read it, and pin it in this process's own
    environment so the service itself never has to ask the file. Returns
    the flag. Never raises — a note that cannot be written is the old
    behaviour, not an outage."""
    on = os.environ.get(ENV_ENABLED, "").strip().lower() in ("1", "true", "yes")
    os.environ[ENV_ENABLED] = "1" if on else "0"
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
        tmp.write_text("on" if on else "off", encoding="utf-8")
        os.replace(tmp, STATE_FILE)
    except OSError:
        pass
    return on


#: THE ACCOUNT WALL (Ethan, 2026-10-25, with the Live tab open on their phone:
#: "people need an account to use the site ... look at the Real app and how
#: they make u create an account on the first screen"). Signed out, the page
#: opens on the sign-up, as Real's does; the plans, the Record and the
#: legal pages stay readable without one (app.js ACCOUNT_OPEN).
#:
#: A DOOR, NOT A LOCK, and nothing is redacted for it: the scores behind it
#: are public facts and the picks are sealed by this module on disk either
#: way. So the switch lives here only to be one line on the box —
#: `QB_ACCOUNT_WALL=0` takes it down, `1` puts it up even with the paywall
#: off; unset, it stands wherever the paywall does.
ENV_ACCOUNT_WALL = "QB_ACCOUNT_WALL"


def account_wall() -> bool:
    v = os.environ.get(ENV_ACCOUNT_WALL, "").strip().lower()
    if v in ("0", "false", "no", "off"):
        return False
    return v in ("1", "true", "yes", "on") or enabled()


def comped(email: str) -> bool:
    """True for an address on the comp list. Case- and space-insensitive,
    because the list is typed by hand into a file and `Ethan@…` and
    `ethan@…` are the same mailbox."""
    who = str(email or "").strip().lower()
    if not who:
        return False
    listed = {e.strip().lower()
              for e in os.environ.get(ENV_COMP, "").split(",") if e.strip()}
    return who in listed


#: DIRECTORIES whose every JSON file is free. One so far: `pbp/`, one
#: play-by-play file per live game, named by league and event id
#: (livescore_build.write_pbp, live_build). The names cannot be listed
#: in FREE_FILES — a new game is a new name every night — and the
#: contents are what live_*.json already publishes free, in full:
#: scores and plays, nothing priced. tests/test_pbp_files.py asserts
#: that the files carry no paid key rather than taking this on trust.
FREE_DIRS = ("pbp",
             # Each coin's daily candles and seven-day line (crypto_build.py): market data, no read in them.
             "crypto",
             # The proof page's picks, one file a day, only of days whose games are over (engine/witness.export):
             # the days' half of the free witness.json, until 30 December 2026 inside it.
             "witness")


def is_free(name: str) -> bool:
    """True for a board that is published whole. Named files only — an
    unknown board is treated as gated, because the failure directions are
    not symmetric: wrongly gating a free board is a visible annoyance, and
    wrongly publishing a paid one gives the product away silently.

    A file inside one of FREE_DIRS is free by its directory: those are
    per-game files whose names are not knowable in advance."""
    p = Path(str(name))
    if p.name in FREE_FILES:
        return True
    return p.suffix == ".json" and p.parent.name in FREE_DIRS


def is_wholly_paid(name: str) -> bool:
    return Path(str(name)).name in PAID_FILES


def _size(value) -> int:
    """How many rows were withheld. Dicts and lists both appear here."""
    if isinstance(value, (list, tuple)):
        return len(value)
    if isinstance(value, dict):
        return len(value)
    return 1 if value not in (None, "", 0, False) else 0


#: THE PICK OF THE DAY'S MEMBERS' HALF. Ethan, 2026-10-30: "make the picks
#: of the day free. just the pick of the day. not the best bet or anything
#: like that." So a card's public copy keeps the call, the pick on a day it
#: names one, its numbers and its reasons — and loses the board's best bet
#: on a day the pick sits out (`potd.board_best`, with its count), which is
#: the board, not the pick.
POTD_MEMBERS_ONLY = ("board_best", "board_staked")

#: What a reader without a plan is told on a day the card declined a lean.
#: The lean's own reason can name it — a fight card's veto names the
#: fighter the card's model picks — so the public copy says the fact alone.
LEAN_WHY = "nothing on the board cleared the bar today"


def _is_lean(pick) -> bool:
    return isinstance(pick, dict) and bool(str(pick.get("below_bar") or "").strip())


def free_potd(card, locked: dict | None = None, where: str = "pick_of_the_day") -> dict:
    """A Pick of the Day card as everyone may see it.

    THE PICK, ON A DAY IT IS ONE. A card that says BET keeps its pick and
    every number the card prints about it. A card that declined keeps the
    call and why — but never the lean it declined (`below_bar`): the page
    refuses to draw a lean for anyone (`renderPickOfTheDay`), and a lean in
    the public file would be a row of the board under the pick's name.

    The board's best bet goes on every card, and is counted in `locked` the
    way every stripped board is, so the page can say members have one."""
    if not isinstance(card, dict):
        return {}
    out = dict(card)
    if out.get("board_best") and locked is not None:
        locked[f"{where}.board_best"] = max(1, int(out.get("board_staked") or 1))
    for k in POTD_MEMBERS_ONLY:
        out.pop(k, None)
    if _is_lean(out.get("pick")):
        out["pick"] = None
        # The pick's teams go with it (`potd.team_marks`): a lean's two
        # schools are the lean, in another key.
        out.pop("marks", None)
        out["verdict"] = {**(out.get("verdict") if isinstance(out.get("verdict"), dict) else {}),
                          "call": "no bet", "stake": 0.0, "why": LEAN_WHY}
    return out


def free_top_pick(top: dict, locked: dict | None = None) -> dict:
    """`day_top_pick.json` as everyone may see it: the day's top pick when
    it is a bet, the leagues' picks it beat, and every league's card
    (`leagues`) through `free_potd`. A lean that won the comparison on a day
    no league cleared goes, as it does from each league's card."""
    if not isinstance(top, dict):
        return {}
    out = dict(top)
    if _is_lean(out.get("pick")):
        out["pick"] = None
        out["sport"] = ""
        out["verdict"] = {"call": "no bet", "stake": 0.0, "why": LEAN_WHY}
        out["note"] = "No top pick today: nothing cleared the bar in any league"
    out["runners_up"] = [p for p in (out.get("runners_up") or [])
                         if isinstance(p, dict) and not _is_lean(p)]
    if isinstance(out.get("leagues"), dict):
        out["leagues"] = {s: free_potd(c, locked, f"leagues.{s}")
                          for s, c in out["leagues"].items()}
    return out


def redact(payload: dict, name: str = "") -> dict:
    """The public copy of a board: same shape, picks removed, honest about it.

    Returns a NEW dict — the caller keeps the full one to write elsewhere,
    and a function that mutated its argument would silently poison the
    copy that goes to subscribers.
    """
    if not isinstance(payload, dict):
        return {}
    if name and is_free(name):
        return dict(payload)

    if name and is_wholly_paid(name):
        # Nothing to keep. The shape is still returned so the page can
        # render its locked state rather than fail to parse.
        kept = {k: payload[k] for k in
                ("generated_at", "date", "sport", "built_at") if k in payload}
        kept["locked"] = {"whole_board": _size(payload)}
        kept["locked_reason"] = "subscription"
        return kept

    locked: dict = {}
    out = _strip(payload, paid_keys_for(name), locked)
    if Path(str(name or "")).name == "day_top_pick.json":
        out = free_top_pick(out, locked)
    rows = ROW_PAID_KEYS_BY_FILE.get(Path(str(name or "")).name)
    if rows and isinstance(out.get(rows[0]), list):
        cut = [{k: v for k, v in r.items() if k not in rows[1]} if isinstance(r, dict) else r
               for r in out[rows[0]]]
        n = sum(1 for a, b in zip(out[rows[0]], cut) if isinstance(a, dict) and len(a) != len(b))
        out[rows[0]] = cut
        if n:
            locked[f"{rows[0]}[].fields"] = n
    if locked:
        # A board already sealed keeps the counts it carries. When a new key becomes a paid one, the first restart
        # seals it over a sealed file, and a free reader's page forgot there were picks to unlock until the next build.
        was = payload.get("locked")
        out["locked"] = {**(was if isinstance(was, dict) else {}), **locked}
        out["locked_reason"] = "subscription"
    return out


def _strip(node: dict, paid, locked: dict, path: str = "") -> dict:
    """One level of the board, paid keys emptied — then the same again
    for every dict inside it.

    AT EVERY DEPTH, NOT JUST THE TOP, and that is the repair. This walk
    used to be a single `for key, value in payload.items()` loop, so a
    paid board tucked inside a non-paid container was not a paid key as
    far as it was concerned — it was a value of a free one, copied
    across whole.

    Measured 2026-09-03 on the college board: `cfb_build` publishes
    `out["cfb"] = {"near_misses": …, "pass_list": …}`, and both of those
    names ARE in PAID_KEYS. Stripped at the top, shipped in full one
    level down — twenty refused game markets with the price, the edge,
    the book and the model's number on each, sitting in the public
    `web/data/cfb.json` that every phone polls. The same keys at the top
    of the same file were correctly emptied, which is what made it
    invisible: the board looked locked.

    This is the fourth time this module has been taught the same lesson
    (predmarkets, UFC's `picks`/`pass_list`, `board_shelves`, now a
    nested container), and the comment above PAID_KEYS has named the
    cause each time — "key-stripping only protects boards whose keys
    were anticipated". Anticipating a KEY is still required; anticipating
    WHERE IN THE TREE it sits no longer is.

    DICTS ONLY, deliberately. Recursing into lists would descend into the
    rows of free keys — `games`, `team_recent`, `player_stats` — and
    empty any field that happened to share a name with a paid board,
    which is over-reach dressed as safety. A paid board is a named
    container, and named containers are dicts.

    Nested strips are reported in `locked` under a dotted path
    ("cfb.pass_list") so the honest count of what is behind the paywall
    stays honest. Top-level keys keep their bare names, which is what
    every reader of that map already expects — and every one of them
    only tests it for truthiness.
    """
    out: dict = {}
    for key, value in node.items():
        where = f"{path}.{key}" if path else key
        # A COUNT IS NOT A PICK (18 November 2026). UFC's `counts` holds
        # `"picks": 3`, the number the free tile prints; emptied to {} at this
        # depth it printed "[object Object]" to every visitor. A whole number
        # under a paid name passes; every container and every other value is
        # emptied as before.
        if key in paid and not isinstance(value, int):
            n = _size(value)
            if n:
                locked[where] = n
            # An empty list stays an empty list rather than becoming
            # locked: "0 picks tonight" is true and is not a paywall.
            out[key] = [] if isinstance(value, (list, tuple)) else {}
        elif key == "pick_of_the_day" and isinstance(value, dict):
            # Free, minus its members' half — at any depth, like the rest.
            out[key] = _strip(free_potd(value, locked, where), paid, locked, where)
        elif isinstance(value, dict) and not _is_disclosure(key, path):
            out[key] = _strip(value, paid, locked, where)
        else:
            out[key] = value
    return out


def _is_disclosure(key: str, path: str) -> bool:
    """The `locked` block at the top of a sealed board.

    NOT BOARD CONTENT — bookkeeping ABOUT the board, `{"game_bets": 2}`,
    whose keys are deliberately the paid key names. `seal()` promises it
    is "safe at any time, safe twice", so a sealed board goes back
    through here; walking into this block would read those names as paid
    keys and empty a disclosure that is the whole point of the file, then
    re-report it as `locked.game_bets`.

    `_paid_rows` learned the same thing the hard way and its docstring
    records the hour it cost on 2026-08-20 — counted from the paid keys
    themselves and never from `locked`, "so a correctly sealed file reads
    as still leaking". Recursion is a new way to walk into it, so the
    rule is written down here rather than left implicit in a loop that
    happened not to descend.
    """
    return not path and key == "locked"


def priced_rows(payload: dict, name: str = "") -> int:
    """Paid rows in this payload that carry a REAL book price.

    Not a row count. A quiet slate legitimately publishes few picks and a
    finished one publishes none, so counting rows would refuse ordinary
    days. What cannot be ordinary is a board that still has material on it
    and has priced NONE of it, replacing one that priced plenty.
    """
    n = 0
    for key in paid_keys_for(name):
        for r in payload.get(key) or []:
            if not isinstance(r, dict):
                continue
            if r.get("has_market") is True or str(r.get("book") or "").strip():
                n += 1
    return n


def _odds_attempt_failed(payload: dict) -> bool:
    """Does this board's OWN status say it could not get its odds?

    THE DISTINCTION THE GUARD TURNS ON, and it is the whole reason the
    guard is safe. There are two ways to publish a board with no prices
    on it and they are not the same event:

      * the books have not posted, or every cached price is past the show
        ceiling and was honestly refused (see MAX_GAME_PRICE_SHOW_AGE).
        That board is TRUE, it must be publishable, and refusing it would
        leave stale prices on the page looking fresh — the failure #202
        exists to prevent.
      * the build could not reach its odds at all. That board is not a
        finding about the market, it is a report about our own plumbing,
        and it must never overwrite a board that knew the prices.

    A board records which of those happened in `odds_status`, so the
    question is asked of the payload rather than guessed from its shape.
    """
    st = payload.get("odds_status")
    if not isinstance(st, dict) or not st.get("checked"):
        return False
    if str(st.get("error") or "").strip():
        return True
    return not st.get("matched") and not st.get("events")


def would_downgrade(payload: dict, full_path, name: str = "") -> bool:
    """Would publishing this replace a priced board with an unpriced one?

    Ethan, 2026-09-09, two hours before the season opener, after a build
    I told them to run could not see the box's API key: a board carrying
    173 matched props and 21 priced games was republished with 286 props,
    none priced, and no game prices at all. The build said "Wrote
    web/data/recommendations.json" and meant it.

    Since the prop flicker of 2026-09-01 `launch.refresh_nfl` has carried
    the rule in as many words —
    "NEVER DOWNGRADE A BOARD THAT HAS PROPS" — and it did not help,
    because a build run directly goes around the launcher. A rule that
    only holds on one path is a rule that holds until somebody takes
    another path, and that somebody was me.

    So it moves here, to the one door every board goes through. Three
    conditions, all read off the payloads themselves:

      * the board being replaced HAD priced rows;
      * the board replacing it has NONE, while still carrying material;
      * and its own `odds_status` says the odds attempt FAILED.

    The third is what keeps an honest empty board publishable. See
    `_odds_attempt_failed`.
    """
    full = Path(full_path)
    if not full.is_file():
        return False                     # nothing to protect yet
    # THE NEW BOARD FIRST (2026-11-08). Two of the three conditions are the
    # new board's own, and on every ordinary build one of them clears it —
    # it has prices, or its odds attempt did not fail — so the board it
    # replaces (the NFL's private copy is 18 MB of indented JSON) was read
    # and parsed on every publish only to be thrown away. Read it only when
    # the new board could be a downgrade. A check that raises here is asked
    # again in the old order below, so nothing it decides moves.
    try:
        if priced_rows(payload, name) or not _odds_attempt_failed(payload):
            return False
    except Exception:                                         # noqa: BLE001
        pass
    try:
        old = json.loads(full.read_text())
    except Exception:                                         # noqa: BLE001
        return False                     # unreadable is not evidence
    if not isinstance(old, dict):
        return False
    if priced_rows(payload, name):
        return False                     # the new board has prices
    if not priced_rows(old, name):
        return False                     # the old one had none either
    if not _odds_attempt_failed(payload):
        return False                     # an honest unpriced board
    return True


def publish(payload: dict, public_path, name: str = "") -> tuple[str, str]:
    """Write both copies. Returns (public_path, full_path).

    THE ORDER MATTERS. The full copy is written first, to a directory the
    web server cannot reach; the redacted copy goes to the public path
    last. Written the other way round, a crash between the two writes
    leaves the FULL board sitting on the public path — the exact failure
    this module exists to prevent, arriving through the back door.
    """
    public = Path(public_path)
    label = name or public.name
    # WHERE A PUBLISH'S SECONDS GO (2026-11-09). The NFL build's publish ran
    # 22.4 of its write stage's 24 seconds at 02:11 on 9 November, against
    # half a second for the same steps on a ten-megabyte board here, with
    # nothing to say which step. Each is timed and, inside a build (the
    # stage clock started), printed as a part of "publish <file>", which the
    # loop puts on the heartbeat; outside one nothing prints.
    took: dict = {}
    _t = time.monotonic()

    def _step(part: str) -> None:
        nonlocal _t
        now = time.monotonic()
        took[part] = took.get(part, 0.0) + (now - _t)
        _t = now
    # AN UNDERSCORE KEY IS THE BUILD'S OWN WORKING STATE, NEVER THE BOARD
    # (the site audit, 2026-09-24). `potd.POOL_KEY` ("_potd_pool") carries
    # every row the display caps cut, for the selector, and each build pops
    # it — except the demo generator, whose board went out with the pool
    # in it. Dropped here, once, for every build that exists or will.
    if isinstance(payload, dict) and any(str(k).startswith("_") for k in payload):
        payload = {k: v for k, v in payload.items() if not str(k).startswith("_")}
    # BET IT (engine/betlinks, 2026-10-06): each pick row's bet-slip link
    # at the book it names, stamped here so every sports board gets it
    # from one place. Inside the paid rows, so `redact` strips it with them.
    from . import betlinks
    _step("prepare")
    betlinks.LAST.clear()
    betlinks.stamp(payload, label)
    _step("bet links")
    # NO STAKE ON A TRACKED PICK (engine/stakeplan.stamp_tracked): an Edge
    # pick past the price cap or in a benched market says so on its card,
    # from one place for every board. Never costs a publish.
    try:
        from . import stakeplan
        sport = betlinks.FILE_SPORT.get(public.name) or (payload.get("sport") if isinstance(payload, dict) else "")
        if sport:
            # …and the side a pick takes sizes its stake (stakeplan.SIDE_TILT, step AJI), before the stamp reads it.
            stakeplan.tilt_stakes(payload, sport)
            # …and an NBA Most Likely pick on an alternate line says it rides on paper (stakeplan.ALT_PAPER, step AJJ).
            stakeplan.stamp_alt_paper(payload, sport)
            stakeplan.stamp_tracked(payload, sport)
    except Exception:                                        # noqa: BLE001
        pass
    # WHAT EACH KIND OF GAME DOES TO EACH PICK (engine/scriptodds.stamp), for the Most Likely page, a game's page and a
    # pick's own page. Never costs a publish.
    try:
        from . import scriptodds
        scriptodds.stamp(payload, betlinks.FILE_SPORT.get(public.name) or (payload.get("sport") if isinstance(payload, dict) else ""))
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the kinds of game not stamped on {label}: {type(exc).__name__}: {exc}")
    _step("prepare")
    # The bet-slip links' seconds, apart: reading the banked odds files and
    # matching the board's rows to them (7.1 of the NFL publish's 11.1
    # seconds at 03:20 on 9 November, 8.4 of college's, 6.5 of the NBA's).
    _links = took.pop("bet links", 0.0)
    took["bet link files"] = min(_links, float(betlinks.LAST.get("load_s") or 0.0))
    took["bet link rows"] = _links - took["bet link files"]
    # …and the files' own split, listing the folder against reading them (25 November 2026). Parts are
    # seconds; how many files and how big stay in betlinks.LAST.
    if betlinks.LAST.get("files") is not None:
        took["bet link scan"] = float(betlinks.LAST.get("scan_s") or 0.0)
        took["bet link read"] = float(betlinks.LAST.get("read_s") or 0.0)
    # WHAT HAPPENED TO EACH PICK (engine/gameresults, 2026-11-16): the
    # journal's verdicts for this board's finished games, so a finished
    # game's page can mark every pick, leg and read. Never costs a publish.
    try:
        from . import gameresults
        gameresults.stamp(payload, label)
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ pick results not stamped on {label}: {type(exc).__name__}: {exc}")
    _step("pick results")
    # A FACE ON EVERY PICK AND LEG (engine/boardfaces.fill_all, 9 December 2026): the one board's picks, the
    # game's own parlays, the SGPX tickets and the reports each draw the photo they are handed, and a pick copied
    # off a row with none drew initials wherever it went. One pass for every board, from here. Never costs a publish.
    try:
        from . import boardfaces
        sport = betlinks.FILE_SPORT.get(public.name) or (payload.get("sport") if isinstance(payload, dict) else "")
        if sport and isinstance(payload, dict):
            boardfaces.fill_all(payload, str(sport))
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ faces not filled on {label}: {type(exc).__name__}: {exc}")
    _step("faces")
    built = _full_dir_for(public)
    built.mkdir(parents=True, exist_ok=True)
    full = built / label
    # THE DOWNGRADE GUARD. See `would_downgrade`: a build that could not
    # reach its odds must not overwrite a board that knew the prices.
    # Loud rather than silent — a refusal nobody sees is the same failure
    # in a quieter coat, and this prints into the same build output as
    # the "Odds API unavailable" warning that precedes it.
    refused = would_downgrade(payload, full, label)
    _step("downgrade check")
    if refused:
        _publish_parts(label, took)
        print(f"\n⛔  REFUSED to publish {label}: this build has no priced "
              f"rows and its own odds_status says the pull failed, while "
              f"the board it would replace has "
              f"{priced_rows(json.loads(full.read_text()), label)} priced "
              f"row(s).\n    The existing board is KEPT. Fix the odds "
              f"access and build again; nothing was overwritten.")
        return (str(public), str(full))
    # Atomic on both copies (tmp + replace, same directory so the rename
    # cannot cross filesystems). The public file is what every phone polls
    # on a 15-30s clock while the refresher rewrites it every cycle — an
    # in-place write hands a poll that lands mid-write a truncated board,
    # which renders as a JSON error until the next cycle. The same lesson
    # the meme board's 20s loop and _save_profile already carry; the slow
    # loop was the one writer left telling itself it was too slow to race.
    # THE BROWSER'S COPY, MADE ONCE (2026-11-08): the sidecar below and the
    # public copy are the same `served` tree, and it was built twice.
    srv = served(payload)
    _step("served copy")
    for path, doc in ((full, payload),
                      (public, None)):
        if path is public:
            public.parent.mkdir(parents=True, exist_ok=True)
            # Paywall off: the public copy IS the full board, exactly as
            # it was before any of this existed. The full copy is still
            # written, so switching the flag on needs no rebuild — the
            # subscriber path is already populated and correct.
            # WHAT A BROWSER GETS (the site audit, 2026-09-24, M-3):
            # no alternate ladders, shelves by reference, no indentation.
            # The full copy above keeps all of it for the droplet's tools.
            doc = srv
            doc = redact(doc, label) if enabled() else doc
        # ONE TEMP FILE PER PROCESS (2026-12-04): two builds of one board
        # shared "nba.json.tmp", and the second's rename found it gone
        # (FileNotFoundError at the swap, NBA and college basketball).
        tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        with open(tmp, "w") as fh:
            # BOTH COPIES BY THE FAST ENCODER (2026-11-09). The private copy
            # kept its indented, pure-Python `json.dump` when the public one
            # moved over: 2.5 of the NFL publish's 11.1 seconds at 03:20 on 9
            # November, and 7.7 seconds a sweep across the boards. Every
            # reader of it parses JSON (gate.board_source, full_board_file),
            # none reads it by line, and compact it is a third smaller.
            fh.write(_compact(doc))
        os.replace(tmp, path)
        _step("private copy" if path is full else "public copy")
        if path is full:
            # THE MEMBERS' BYTES, MADE HERE (the 2026-09-26 outage). The
            # server used to build them itself: parse the 18MB private
            # copy, trim it, serialise it — per board, per rebuild, several
            # at once — and that is what walked it past its memory cap
            # every ten minutes. The build already holds the board, so it
            # writes the served copy beside the full one, after it, and
            # `server.board_bytes` reads it when it is at least as new.
            _write_served_sidecar(full, payload, srv)
            _step("sidecar")
            _write_picks_sidecar(full, payload)
    _publish_parts(label, took)
    return (str(public), str(full))


def _publish_parts(label: str, took: dict) -> None:
    """Each step's seconds as a part of "publish <file>", printed only inside
    a build (engine/stageclock.part). Never raises."""
    try:
        from . import stageclock
        for part, secs in took.items():
            stageclock.part(f"publish {label}", part, secs)
    except Exception:                                        # noqa: BLE001
        pass


def _compact(doc) -> str:
    """``doc`` as compact JSON, the bytes ``json.dump(doc, fh,
    separators=(",", ":"))`` writes.

    THE FAST ENCODER (2026-11-08). `json.dump` to a file always takes the
    standard library's pure-Python encoder; only `json.dumps` without an
    indent takes the C one, and their bytes are the same. Timed on an
    11.4 MB board: 1.19 s against 0.32 s. The NFL build's write stage, which
    writes the public copy, the served copy and the light board's two
    through here, took 14 to 17 seconds on 8 November."""
    return json.dumps(doc, separators=(",", ":"))


def served_sidecar(full_path) -> Path:
    """Where a private board's ready-to-serve bytes live. Not a `.json`
    name, so `full_board_file` can never hand it out by URL."""
    p = Path(full_path)
    return p.with_name(p.name + ".served")


def picks_sidecar(full_path) -> Path:
    """Where a private board's count of tonight's picks lives (step AGS). Not a `.json` name either."""
    p = Path(full_path)
    return p.with_name(p.name + ".picks")


def _write_picks_sidecar(full: Path, payload) -> None:
    """``{"picks", "date"}`` beside the private copy, written after it.

    TONIGHT'S COUNT WITHOUT THE BOARD (step AGS, 25 November 2026; Ethan: "Ok keep going and work more on these
    issues as they are not fixed"). The sign-up screen's first look counts each league's picks for tonight, and read
    every league's whole private board to do it (up to 18 MB each): 1.84 s of its rebuild on the live site, in the
    one process every page waits on, every rebuild a board had changed since. The build already holds the board, so
    it writes the count beside it; a reader takes it when it is at least as new as the board, and reads the board
    itself otherwise. Never costs a publish."""
    try:
        from .pushalerts import _picks
        side = picks_sidecar(full)
        tmp = side.with_name(f"{side.name}.{os.getpid()}.tmp")
        doc = payload if isinstance(payload, dict) else {}
        with open(tmp, "w") as fh:
            fh.write(json.dumps({"picks": _picks(doc), "date": str(doc.get("date") or "")}))
        os.replace(tmp, side)
    except Exception:                                        # noqa: BLE001 — the reader reads the board instead
        pass


def _write_served_sidecar(full: Path, payload, srv=None) -> None:
    """The members' ready-to-serve bytes beside the private copy. ``srv``
    is `served(payload)` when the caller already made it."""
    try:
        side = served_sidecar(full)
        tmp = side.with_name(f"{side.name}.{os.getpid()}.tmp")
        text = _compact(served(payload) if srv is None else srv)
        with open(tmp, "w") as fh:
            fh.write(text)
        os.replace(tmp, side)
    except (OSError, TypeError, ValueError):
        pass                      # the server falls back to building them


def _paid_rows(payload: dict, name: str) -> int:
    """How many PAID rows this payload actually still exposes.

    Counted from the paid keys themselves, NOT from the `locked` block.
    That distinction cost an hour on 2026-08-20: `locked` is a disclosure
    ("3 picks were withheld") and `redact` copies it through like any
    other key, so re-redacting an already-sealed board hands back the old
    counts and a correctly sealed file reads as still leaking.
    """
    if is_free(name):
        return 0
    if is_wholly_paid(name):
        # Sealed copies keep only the stamps plus the locked block.
        return 0 if payload.get("locked_reason") else _size(payload)
    return _count_paid(payload, paid_keys_for(name)) + _row_fields(payload, name)


def _row_fields(payload: dict, name: str) -> int:
    """Rows still carrying a paid FIELD (ROW_PAID_KEYS_BY_FILE): the second cut
    `redact` makes, counted the way it makes it.

    THE SAME LESSON AS `_count_paid`, ONE LEVEL DOWN (20 November 2026). The
    count matched the key strip and not the row cut, so a public file written
    before a field was named paid kept that field through a deploy: the startup
    seal saw nothing to do, and the server served the file as it stood. Found
    with the drive simulation on every public NFL game row, the morning the
    game reports were made a member's, all of it."""
    rows = ROW_PAID_KEYS_BY_FILE.get(Path(str(name or "")).name)
    if not rows or not isinstance(payload.get(rows[0]), list):
        return 0
    return sum(1 for r in payload[rows[0]] if isinstance(r, dict) and any(k in r for k in rows[1]))


def _count_paid(node: dict, paid, path: str = "") -> int:
    """Paid rows at every depth — the same tree `_strip` walks.

    IT HAS TO MATCH THE STRIPPER OR IT IS WORSE THAN NOTHING. This is the
    detector behind `unsealed()`, whose docstring says "with the paywall
    on this must be empty. If it is not, the product is public and nobody
    has noticed." It counted the top level only, so the nested college
    pass list `_strip` now catches was invisible to it too: the board
    leaked twenty priced rows and this said zero.

    That is the same shape as the board lint reading the stripped public
    copy and reporting it clean (2026-09-03) — a tool whose whole job is
    to say something is wrong, answering about a different thing.
    """
    n = 0
    for key, value in node.items():
        # A COUNT IS NOT A PICK HERE EITHER (23 December 2026). The stripper
        # leaves "picks": 4 where the free tile prints it, and this counted it
        # as a row, so every restart found the NBA's and college basketball's
        # sealed boards "unsealed" and took them off the site, for members
        # too, until their next build.
        if key in paid and not isinstance(value, int):
            n += _rows(value)
        elif key == "pick_of_the_day" and isinstance(value, dict):
            # The card is free; its members' half is what `free_potd` takes.
            n += _potd_members_half(value)
            n += _count_paid(value, paid, f"{path}.{key}" if path else key)
        elif isinstance(value, dict) and not _is_disclosure(key, path):
            n += _count_paid(value, paid, f"{path}.{key}" if path else key)
    if not path and "runners_up" in node and isinstance(node.get("leagues"), dict):
        # `day_top_pick.json`'s shape: its own pick, the picks it beat, and
        # every league's card — the same three things `free_top_pick` cuts.
        n += int(_is_lean(node.get("pick")))
        n += sum(1 for p in node.get("runners_up") or [] if _is_lean(p))
        n += sum(_potd_members_half(c) for c in node["leagues"].values() if isinstance(c, dict))
    return n


def _potd_members_half(card: dict) -> int:
    """Rows of a Pick of the Day card a reader without a plan must not get:
    the board's best bet, and a lean in the pick's place."""
    return int(bool(card.get("board_best"))) + int(_is_lean(card.get("pick")))


def _rows(value) -> int:
    """Rows a paid value actually exposes: a container of containers counts
    what is inside them. `_size` counts keys, so an empty scan — `stale`,
    `arbs`, `middles`, `low_holds`, `longshots`, every one an empty list —
    read as five paid rows on the public path when it held none."""
    if isinstance(value, dict) and value and all(
            isinstance(v, (list, tuple, dict)) for v in value.values()):
        return sum(_rows(v) for v in value.values())
    return _size(value)


def seal(web_data=None, verbose=True) -> dict:
    """Strip the paid rows out of every board ALREADY on the public path.

    THE HOLE THIS CLOSES, found 2026-08-20 by running the real server with
    QB_PAYWALL=1 and curling the picks file: it returned all 293
    recommendations. Redaction happens inside `publish()`, so turning the
    flag on does not touch one file already written — it only changes what
    the NEXT build writes. Between the flag going on and every board being
    rebuilt, the paid product sits on the public path, and any board whose
    build fails keeps its full copy there indefinitely.

    On the droplet a restart runs `refresh_all()` and most boards do get
    rewritten, which is why this was invisible: the site mostly seals
    itself by accident. "Mostly" and "by accident" are not a paywall.

    IT STRIPS, IT DOES NOT REPUBLISH. An earlier cut of this preferred the
    private copy in data/built/ as the source, which is wrong twice over:
    it changes WHICH board is public (a stale private copy would go live),
    and `publish()` writes its input to data/built/ as the full copy — so
    handing it an already-stripped board destroys the subscribers' data in
    the name of protecting it. This reads the public file, keeps a full
    copy if none exists yet, and writes the stripped version back. Safe at
    any time, safe twice, and it can only ever remove rows.
    """
    root = Path(web_data) if web_data else (ROOT / "web" / "data")
    out = {"sealed": [], "skipped": [], "free": [], "already": []}
    if not enabled():
        out["off"] = True
        return out
    for path in sorted(root.glob("*.json")):
        name = path.name
        if is_free(name):
            out["free"].append(name)
            # And no private copy left behind to be served in its place
            # — see `full_board_file`. A free file's only copy is the
            # public one, so a stale one under data/built is removed.
            try:
                ghost = _full_dir_for(path) / name
                if ghost.is_file():
                    ghost.unlink()
                    out.setdefault("purged", []).append(name)
            except OSError:
                pass
            continue
        try:
            payload = json.loads(path.read_text())
        except (OSError, ValueError):
            out["skipped"].append(name)
            continue
        if not isinstance(payload, dict):
            out["skipped"].append(name)
            continue
        exposed = _paid_rows(payload, name)
        if not exposed:
            out["already"].append(name)
            continue
        # Keep the full copy the subscriber endpoint reads, but never
        # overwrite one that is already there — it may be fresher than
        # this public file, and it is the only surviving full board.
        # ROOT-RELATIVE, the same way `publish` and `board_source`
        # resolve it, so a seal against a tree that is not this checkout
        # keeps that tree's private copies beside it.
        built = _full_dir_for(path)
        built.mkdir(parents=True, exist_ok=True)
        full_path = built / name
        if not full_path.is_file():
            tmp = full_path.with_suffix(full_path.suffix + ".tmp")
            tmp.write_text(json.dumps(payload))
            os.replace(tmp, full_path)
        stripped = redact(payload, name)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(stripped))
        os.replace(tmp, path)
        out["sealed"].append({"board": name, "withheld": exposed})
        if verbose:
            print(f"  sealed {name} — {exposed} paid row(s) removed")
    return out


def unsealed(web_data=None) -> list:
    """Boards on the public path that STILL carry paid rows.

    With the paywall on this must be empty. If it is not, the product is
    public and nobody has noticed.
    """
    root = Path(web_data) if web_data else (ROOT / "web" / "data")
    bad = []
    for path in sorted(root.glob("*.json")):
        name = path.name
        if is_free(name):
            continue
        try:
            payload = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(payload, dict):
            continue
        n = _paid_rows(payload, name)
        if n:
            bad.append({"board": name, "rows": n})
    return bad


#: Fields that only ever appear on a row carrying OUR OPINION of a
#: market. A stake is the obvious one; the model's own probability and
#: its disagreement with the price are the same product with the bet
#: size left off.
#:
#: THE FIRST CUT OF THIS LOOKED ONLY FOR A STAKE, and it missed
#: `near_miss` — ten props a night with player, side, line, book price,
#: edge and hit probability, and no stake because we did not bet them.
#: A reader does not need our stake to use our number.
_PRODUCT_FIELDS = ("stake_units", "stake_fraction", "units", "stake",
                   "edge", "hit_prob", "ev")


def _looks_staked(value, deep: bool = True) -> bool:
    """Is this a list of rows carrying our opinion of a market?

    ONE LIST DEEPER TOO (23 December 2026): the if-he-sits versions are a
    list of teams, each holding its own list of priced props, and this
    looked at the teams only. A chance both ways (`plays` and `sits`) is
    our number whatever it is called."""
    if not isinstance(value, list) or not value:
        return False
    for row in value[:8]:
        if not isinstance(row, dict):
            continue
        if any(f in row for f in _PRODUCT_FIELDS) or ("plays" in row and "sits" in row):
            return True
        if deep and any(_looks_staked(v, deep=False) for v in row.values()):
            return True
    return False


def leaks(payload: dict, name: str) -> list:
    """Keys on this board that carry staked rows and are NOT gated.

    THE HOLE THIS EXISTS TO FIND, live on 2026-08-22 with the paywall on:
    engine/ufc/model.py returns its board under `picks`, and no entry in
    PAID_KEYS matched, so `curl /data/ufc.json` handed every fighter,
    price and stake to anybody. Key-stripping only protects boards whose
    keys somebody anticipated, and the next board will name its rows
    something else again.

    So this asks a question that does not depend on the name: does this
    list contain rows with a STAKE on them? If it does and the key is not
    paid, that is the paid product on the public path.

    Returns [] for a wholly-paid or free file — the first keeps nothing
    and the second is a deliberate decision, not an oversight.
    """
    if not isinstance(payload, dict) or is_free(name) or is_wholly_paid(name):
        return []
    paid = paid_keys_for(name)
    free = FREE_ROWS_BY_FILE.get(Path(str(name or "")).name, ())
    return sorted(k for k, v in payload.items()
                  if k not in paid and k not in free and _looks_staked(v))


#: Lists of picks a board publishes free ON PURPOSE, so `leaks` does not
#: read them as the next UFC: the leagues' Picks of the Day the day's top
#: pick beat (Ethan, 2026-10-30 — the pick is free; `free_top_pick` keeps
#: only the ones that are bets).
FREE_ROWS_BY_FILE = {"day_top_pick.json": ("runners_up",)}


def full_board_file(name: str) -> "Path | None":
    """The file a board name refers to, or None if it refers to no file.

    THE WHOLE SECURITY CHECK, in one place, because there are now two
    callers: `full_board` below and the byte cache in server.py. `name`
    arrives from a URL, and a path that can climb out of FULL_DIR turns
    an entitlement check into an arbitrary file read — so a second copy
    of this is a second place for that to be got wrong.
    """
    label = str(name or "")
    if not label.endswith(".json") or Path(label).name != label:
        return None
    if label.startswith("."):
        return None
    # A FREE FILE HAS NO PRIVATE COPY. Ethan, 2026-09-14, the Record
    # page signed in: "Updated 2026-09-10T20:54:17" four days later,
    # with the NFL haircut row missing and a week-old brief, while the
    # same page on a different connection was current. `export_json`
    # writes web/data/record.json and only that — record.json is free
    # and goes through no gate — but /api/board resolved every name
    # through here to data/built/<name>, and a private copy of a free
    # file, once it exists (an old seal, a fixture), is never rewritten
    # by anything. So a signed-in reader got the frozen copy and a
    # signed-out one got the live file. Free names resolve to nothing
    # here; the server and `board_source` then read the public file,
    # which is the only copy that is ever written.
    if is_free(label):
        return None
    path = FULL_DIR / label
    try:
        # Resolve and re-check: a symlink inside FULL_DIR would otherwise
        # still point wherever it liked.
        if path.resolve().parent != FULL_DIR.resolve():
            return None
    except OSError:
        return None
    return path


def _full_dir_for(public_path) -> "Path":
    """Where THIS board's private copy belongs, given its public path.

    ROOT-RELATIVE, not global, and used by both the writer and the
    reader so the two cannot drift. `arbitrate_slate` takes a root
    precisely so it can run against a tree that is not this checkout,
    and the first cut of `board_source` jumped straight to FULL_DIR — so
    a caller working in a temp tree read THIS machine's real boards
    instead of its own, which is how that function's own test failed.

    In production the answer is identical: ROOT/web/data resolves to
    ROOT/data/built, which is FULL_DIR. Anything not shaped like
    `<root>/web/data/` falls back to FULL_DIR, because there is no tree
    to be relative to.
    """
    parent = Path(public_path).parent
    parts = parent.parts
    if len(parts) >= 2 and parts[-2:] == ("web", "data"):
        return Path(*parts[:-2]) / "data" / "built"
    # THE FALLBACK USED TO BE FULL_DIR FOR ANY OTHER SHAPE, and that is
    # how the live Lab page got overwritten by the test suite. The
    # 2026-09-03 fix reshaped the paywall fixtures to `<tmp>/web/data/`
    # and left the fallback in place; `tests/test_lab.py` still handed
    # `run_if_due` a flat `<tmp>/backtest.json`, so every run of the
    # suite published a four-game seeded page — NFL "skipped", MLB "no
    # ingested game logs deep enough", every game-line market "no
    # harvested closing lines stored" — into THIS checkout's
    # data/built/backtest.json, which is the copy `/api/board` serves a
    # subscriber. On the droplet that page was stamped 2026-09-10
    # 10:45:52 and stood for four days over a database holding four NFL
    # seasons and seventeen thousand MLB closes; Ethan read it as "we
    # aren't using our data". A tree that is not this checkout's keeps
    # its private copy BESIDE its public one, in a `built/` sibling,
    # where nothing on this box serves or reads it. Only a path inside
    # this checkout's own web tree still resolves to FULL_DIR — a board
    # nested one level under web/data is still this site's board.
    try:
        inside = parent.resolve().is_relative_to(_WEB.resolve())
    except (OSError, ValueError):                        # noqa: BLE001
        inside = False
    if inside:
        return FULL_DIR
    return parent / "built"


def board_source(public_path) -> "Path":
    """The file to READ a board from, given where its public copy lives.

    THE MISTAKE THIS EXISTS TO STOP MAKING, three times over. Every
    internal tool that wants a board's picks was opening `web/data/` —
    which, with the paywall on, is the copy with the picks taken out.
    Not one of them raised: they all read an empty list and reported
    honestly on nothing.

      engine/parlays.arbitrate_slate  §10.2 caps the operation at one
                                      parlay per slate across all sports.
                                      `parlays` is a paid key, so every
                                      board looked parlay-less and the cap
                                      was silently not enforced at all.
      parlaycheck.py                  printed "every published ticket is
                                      internally consistent" having found
                                      no tickets to check.
      launch.py --odds-doctor         counted priced games off the public
                                      copy and reported 0 of 15.

    There are ten now; tests/test_tools_read_the_full_board.py keeps the
    full list, because the count is the argument. The most recent pair
    (2026-09-15) are the Pick of the Day's own report and the writer of
    the day's top pick — `most_likely` and `pick_of_the_day` are paid
    keys as much as `recommendations` is.

    The private copy is the truth; the public one is a derived artifact.
    Falls back to the public path when there is no private copy — a board
    built before data/built/ existed, or a machine with the paywall off
    that has never called publish().
    """
    public = Path(public_path)
    if full_board_file(public.name) is None:
        return public                        # not a name we will resolve
    full = _full_dir_for(public) / public.name
    return full if full.is_file() else public


def full_board(name: str) -> dict | None:
    """The subscriber's copy, read from outside the web root."""
    path = full_board_file(name)
    if path is None:
        return None
    try:
        with open(path) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None
