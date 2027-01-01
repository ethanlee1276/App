"""SGPX: our best picks from different games in one ticket (step ACI, 22 November 2026).

Ethan, 22 November: "I also want to start doing same game parlay X's, as in like we take the top touchdown score for
one game and the top touchdown score for the other game, or like the best picks we have ... Like we could have done
Derrick Henry and Jahmyr Gibbs and St. Brown combined for a parlay today ... We need to do those for player props
and for touchdown props. Like we take the absolute best picks we have for the day and combine them together."

A book's SGPX ticket is several games' same-game parlays in one bet: Gibbs and St. Brown from the Lions' game and
Henry from the Ravens'. Ours:

  * BY KICKOFF SLOT. An NFL game's picks post once both clubs' inactives are in (engine/gameparlays.post_due), so a
    ticket across games can post only once every game on it has. Games that kick off within SLOT_SPAN_MIN of the
    first of them share a slot (a Sunday's 1 PM games; its 4:05 and 4:25 games), and a slot's tickets post once
    every game in it has posted, before the first of them starts. A slot of one game (a Thursday, Sunday or Monday
    night) has none.
  * FROM THE LEGS THE GAMES POSTED, at the chances they posted them: the player-prop tickets from each game's
    posted three-leg and two-leg parlays (its report's own picks, engine/gameparlays.from_report), the touchdown
    tickets from the scorers of its posted touchdown pairs (the ones its research made a case for). The games'
    reports chose the legs; this only combines them, the likeliest first.
  * PRICED AS A BOOK PRICES ONE. Legs from different games are unrelated, so their chances multiply; two legs from
    one game are one same-game piece, their chance and link read as that game's own parlays read them
    (gameparlays.ticket), and a pair that conflicts there makes no ticket here. At most MAX_PER_GAME legs a game,
    at least MIN_GAMES games a ticket. The price to take it at is our fair price and gameparlays.TAKE_EDGE, as
    every parlay's; a book's same-game cut is taken off the same-game pieces only.
  * PER_KIND OF EACH, POSTED ONCE. The likeliest tickets of SIZE legs, each leg on at most MAX_USES of them and no
    two sharing more than MAX_SHARED legs. Once posted, a slot's tickets are kept as posted (``path_for``, beside
    the private board) and never change; the Record grades them at the price each card says to take it at
    (engine/parlayledger.log_sgpx).

THE DAY'S TICKETS TOO (step ACM; Ethan, 22 November: "yes do day-wide SGPX too"). A day of two kickoff windows or
more (a Sunday: its 1 PM games, its 4:05 and 4:25 ones, its night game; Thanksgiving's three) also gets PER_KIND
tickets of each kind whose legs span two windows or more, posted once with the day's first window (every game in
it posted, before its first kickoff) and kept as posted. A later game has not posted by then, so its legs are the
ones it would post as built at that moment (gameparlays.HELD_KEY): picked before its inactives were out, and each
such ticket says so. They are journaled under their own kinds (DAY_SOURCES), so the record says whether those
early legs cost anything.

ONE BOOK FIRST (step ACM). An SGPX is one bet at one sportsbook, so among the tickets a window or a day could post
those one book prices at every leg's number rank first (gameparlays.book_ranker, as each game's own parlays rank),
and the card says the book and its prices (gameparlays.one_book).

TWO-LEG TICKETS TOO (step AIP, 27 November; Ethan, on the Best Parlays page's three-leg SGPX day parlays: "sgx
parlays should also have 2 leg versions as well"). Each window and day posts PER_KIND two-leg tickets of each kind
beside its three-leg ones ("props2", "tds2": SIZES), two legs from two games, chosen and kept the same way, and
journaled under their own sources, so the record says how each size does.

COLLEGE FOOTBALL TOO (step ACO, 22 November). Ethan wants every league run the way the NFL runs, and a college
Saturday is the NFL's Sunday many times over: a noon window, a 3:30 one, a night one, a late one. College's games
post their picks 90 minutes before kickoff with no inactives to wait for (gameparlays.INACTIVES_SPORTS is the
NFL's alone; since step ADF a game between two reporting schools waits for their game-day availability reports),
so a college slot posts once every game in it has posted, and a later game's legs on
a day ticket are the ones it would post as built at that moment: picked before that game posted its own, and each
such ticket and leg says so in those words (EARLY_WORDS). The tickets, their journal kinds, the Record, the Live
tab and Report Picks are the NFL's, unchanged.

A WINDOW POSTS BEFORE ITS FIRST KICKOFF (step AIU, 28 November 2026). A college window takes every game kicking off
within SLOT_SPAN_MIN of its first, and a game between two schools that file waits for their game-day availability
reports, at the latest until engine/gameparlays.POST_DEADLINE_MIN before its own kickoff. On rivalry Saturday the
noon window held LSU at Arkansas, kicking off 45 minutes after it, which could wait until five minutes before the noon
games started: a build after noon would have left the window, and the day's tickets that post with it, never posted.
It posted at 11:30 ET only because the SEC's reports came in early. So from LAST_CALL_MIN before its first kickoff a
window posts from the games that have posted, MIN_GAMES of them or more, and names the ones not in it
(``left_out``); their own picks post as usual. The day's tickets post then too, a first-window game still waiting
read as a later game is: its legs as built, and said so.

EVERY LEAGUE (8 December 2026; Ethan: "Also add sgpx parlays too all other sports"). Every league whose games post
their own parlays (engine/gameparlays.SPORTS: the NBA, college basketball, the WNBA, the NHL and MLB beside the two
football leagues) gets its windows' tickets and its day's, read off each game's posted parlays the same way. A
league's scorer tickets are its scorer pairs' (gameparlays.SCORER_MARKETS: hockey's goal scorers, named so on every
card, SCORER_WORDS); a league with none (basketball's books post no scorer) makes player-prop tickets only. Its games
post their parlays POST_LEAD_DEFAULT before tip with no inactives to wait for, so a day ticket's later legs say they
were picked before that game posted its own (EARLY_DEFAULT). No two legs a book will not take on one ticket share one,
across games too (parlays.books_refuse: a steals under and a blocks under).

EVERY WINDOW BEFORE THE FIRST TIP (16 December 2026; the owner: "nba games sgpx are not posting due too there being
games at 7,7:30,8,8:30 so it's creating a weird gap for sgpx too be posted to fix that so sgpx can be ready before
the 7pm games start"). That night's NBA slate tipped at 7:00 (five games), 7:30 (two), 8:00 (four), 8:30 and 9:30:
a 7 PM window of seven games that posted at 6:00, when its 7:30 games posted, and an 8 PM window of five that could
not post until its 8:30 game did, at 7:00, as the first games tipped. Worse, the windows were drawn from the games
still to start, so once the 7 PM games tipped they were drawn again: a new 7:30 window took the 7:30 and 8 PM games
and posted their legs a second time, after the first tip, and so did the day's tickets. Now:

  * THE WINDOWS STAY AS DRAWN. A game the board's game parlays dropped at its start still holds its place
    (``_tipped``), so a window whose first game has started is started, never drawn again.
  * IN EARLY_WINDOW_SPORTS A LATER WINDOW POSTS WITH THE DAY'S FIRST ONE: once every game of the day's first window
    has posted, or at its last call, each later window of that day posts too, its games still to post read as the
    day's tickets read them (gameparlays.HELD_KEY, the legs as built then), each such leg and ticket saying it was
    picked before that game posted its own. So the night's SGPX are all up before its first tip. They are journaled
    under the windows' own kinds, as before. Off without a deploy: ``sudo ./deploy/setenv.sh QB_SGPX_EARLY off``.

A TICKET LEAVES THE PARLAY PAGES AT ITS FIRST START (24 December 2026; the owner: "one issue is SGPX parlays where the
game is started or completed, those parlays are still showing as able too bet on the parlay pages so they need to be
removed when the games start"). A posted entry stays on the board through its games so the Live tab can follow it
(15 December, the end of `attach`), and the picking pages drew every posted entry, a Bet it button and all, hours
after no book would take it. Now each ticket says when the first of its games starts (``starts_at``, read again off the
board each build, so a moved start moves it), and one already past it is ``begun``. The Parlays page, Report Picks and a
game's report leave a ticket out from that moment by the reader's own clock, so it goes at the listed start, a late tip
or not, and not at the next build (web/js/bestparlays.js, reportpicks.js, report.js); the Live tab and the Record keep
it.

AND NEW ONES FROM THE LATER GAMES TAKE THEIR PLACE (24 December 2026; the owner: "new parlays can replace them if there
is later games in the day that can be parlayed with other later games in the day", then "fill with other game report
parlays and picks just how we select the other parlays and picks, I don't want too just force random parlays", and
"figure out the timing for all of those bc obv some games picks will be posted while others won't be since it won't be
close enough too game time"). Until then a day's tickets posted once, with its first window, and once those games
started nothing took their place, however many games were left. Now, once a window of the day has started, the day's
tickets are topped back up to PER_KIND a kind still to be bet (`later_tickets`), numbered on from the day's others:

  * THE SAME PICKS, CHOSEN THE SAME WAY. The legs of the games' own posted parlays, the likeliest MAX_POOL with places
    kept for each window's, through `ticket` and `choose` with the same caps (REUSE_SPORTS' own below). A leg rides at most MAX_USES of the day's
    tickets of a kind all day, the ones under way counted too, whatever number it has moved to: counted over the open
    ones alone, one leg was on 7 of a kind on a replayed Christmas. Stricter on what may be a leg: none its report did
    not pick, there only to fill its game out (gameparlays "filler"; such legs hit 62% where the reports' picks hit 75%,
    step WH), none under gameparlays.LEG_FLOOR, none of a player ruled out since, none at a number the books have moved
    off, and never the other side of a leg on a ticket still open. Where no ticket can be made of the rest, none is.
  * ACROSS WINDOWS, as the day's always are, or within a window already under way (its 7:30 games once its 7:00 games
    tip). A window still to start has its own tickets.
  * TIMED BY WHEN THE GAMES POST. The games that have posted their picks come first. A later game still to post is
    waited for where its picks, or any other game's, will be up with LATER_ROOM_MIN left to bet the ticket (a build may
    be BUILD_GAP_MIN away): a college Saturday's 3:30 games wait for the 4:00 one's. One that posts too late for that
    (Sunday night's beside a 4:05 kickoff) gives its leg as built now, beside at least one that has posted, and the
    ticket says so. On the record to 24 December the day's three-leg tickets, which carry such legs, hit 277 of 396
    legs and the windows' 498 of 724. While everything left waits, the page says for which games and about when
    (``next_note``), and only where two windows' games will still be there to combine.
  * WITH TIME TO BET THEM. A ticket whose first start is LATER_ROOM_MIN away or more goes ahead of one with less, and
    none posts within LATER_LEAD_MIN of a start.
  * ONE SET A WINDOW STARTED: no more than PER_KIND of a kind are open at once or go up between one window's start and
    the next (and as many again from games that could not wait for the next window's picks).

Replayed at every build phase 10, 13 and 15 minutes apart on 14 kinds of day (24 December 2026): 5 or 6 new tickets on a
three-window day, 12 on an NBA night of 7:00 to 9:30 tips, 16 on a Christmas five, 18 on a college football Saturday, 51
on a 40-game college basketball Saturday that goes on nine hours; none without a set, and no time said that was not
kept.

NOTHING BEFORE A REPORT (25 December 2026; the owner, on a Christmas of three windows: "I know once 12 hit the parlays for
the green bay game was out so the sgpx with the bills game was made but I also saw sgpx parlays made for the bills and
the rams games which doesn't make sense bc neither of those game reports we written so there wasn't a reason for those
too be made yet"). `later_tickets` never made a ticket whose every leg was from a game still to post; the day's first
tickets and an early window's did. No ticket does now (``unwritten``): one game of it at least has posted its report and
its picks. So a later window of EARLY_WINDOW_SPORTS posts once one of its own games has, not whole with the day's first;
the day's tickets, each with a leg from a game that has posted, are what is up before the first tip.

A ticket once posted never changes, as before. They are journaled with the day's (DAY_SOURCES), each marked ``later``.
Off without a deploy: ``sudo ./deploy/setenv.sh QB_SGPX_LATER off``.

All of it off without a deploy: ``sudo ./deploy/setenv.sh QB_SGPX off``.
"""

from __future__ import annotations

import datetime as dt
import itertools
import json
import os
from pathlib import Path

from .parlayplan import day_kinds, on as rule_on

SPORTS = ("nfl", "cfb", "nba", "cbb", "wnba", "nhl", "mlb")
#: A league's scorer on its scorer tickets' cards (gameparlays.SCORER_MARKETS): touchdowns in football, goals in hockey.
SCORER_WORDS = {"nfl": "touchdown", "cfb": "touchdown", "nhl": "goal scorer"}
KEY = "sgpx"
ENV = "QB_SGPX"
#: The leagues whose later windows post with the day's first one (16 December 2026, the owner's word for the NBA).
EARLY_WINDOW_SPORTS = ("nba",)
EARLY_ENV = "QB_SGPX_EARLY"
#: New day tickets from the games still to start, once the day's first have (`later_tickets`, 24 December 2026).
LATER_ENV = "QB_SGPX_LATER"
#: The most tickets of a kind a day posts in all, its own and the later ones together, while engine/parlayplan's
#: ``late_cap`` is on (29 December 2026).
LATER_DAY_MAX = 9
#: A ticket posts no nearer its first game's start than this: BUILD_GAP_MIN, so a game half an hour after the one that
#: started always gets its chance (at 20, five of twenty build phases missed it, replayed).
LATER_LEAD_MIN = 15
#: The most time between two builds of a board: a game's picks, or a chance to post, nearer than this may be missed.
BUILD_GAP_MIN = 15
#: A new ticket with this long or more before its first start goes ahead of one with less, and a game's picks are
#: waited for only where that much time to bet is left once they are up.
LATER_ROOM_MIN = 30
SLOT_SPAN_MIN = 45
#: Minutes before a window's first kickoff from which it posts from the games that have posted (step AIU).
LAST_CALL_MIN = 20
SIZE = 3
PER_KIND = 3
MAX_PER_GAME = 2
MIN_GAMES = 2
MAX_USES = 2
MAX_SHARED = 1
#: A LATER TICKET MAY TAKE A LEG THE STARTED ONES USED UP (31 December 2026). The owner, at 7:32 PM on an NBA night of 8 and
#: 9 PM games still to play: "there is no new parlays being created for the later games in the day so fix that". The
#: day's first tickets, and each set after, took the later games' best legs, MAX_USES each, and a ticket nobody can bet
#: any more went on counting: that night played through with three picks a game posted one new three-leg ticket at 6:32
#: PM where three fit, and with one or two picks a game none. In these leagues a leg is on at most MAX_USES of the
#: tickets still open, and LATER_USES of a kind all day (uncounted, one was on 7 on a replayed Christmas).
REUSE_SPORTS = ("nba", "nfl", "cfb")
REUSE_ENV = "QB_SGPX_REUSE"
LATER_USES = 4
#: EVERY GAME LEFT IS ON ONE TO BET (31 December 2026). The owner: "fix it too where we always have parlays and sgpx parlays for
#: all games ... we need to have bets out. And obv we don't wanna force bets". In REUSE_SPORTS a game that has posted its
#: picks and is on no SGPX ticket still to be bet, with another game left beside it, gets a two-leg one: its likeliest
#: leg that fits and another game's, its report's own picks first, else any leg of the parlays it posted. None is made
#: of anything a game did not post, at a number the books have left, or of a player ruled out.
COVER_ENV = "QB_SGPX_EVERY_GAME"
COVER_KIND, COVER_MARK, COVER_LEGS = "props2", " game", 3
#: The likeliest legs of each kind a slot's tickets are made from.
MAX_POOL = 14
#: The kinds, in the order a report says them: three-leg and two-leg player props, then touchdown scorers (step
#: AIP); each kind's legs come from its pool (``legs_of``) and SIZES of them make a ticket.
KINDS = ("props", "props2", "tds", "tds2")
POOLS = {"props": "props", "props2": "props", "tds": "tds", "tds2": "tds"}
SIZES = {"props": SIZE, "props2": 2, "tds": SIZE, "tds2": 2}
#: Each kind's journal source (engine/parlayledger.log_sgpx) and its card's name.
SOURCES = {"props": "sgpx_props", "tds": "sgpx_td", "props2": "sgpx2_props", "tds2": "sgpx2_td"}
#: The day's tickets (step ACM), each kind under its own source and name.
DAY_SOURCES = {"props": "sgpx_day_props", "tds": "sgpx_day_td", "props2": "sgpx_day2_props", "tds2": "sgpx_day2_td"}
TITLES = {"props": "SGPX parlay", "tds": "SGPX touchdown parlay",
          "props2": "SGPX two-leg parlay", "tds2": "SGPX two-leg touchdown parlay"}
DAY_TITLES = {"props": "SGPX day parlay", "tds": "SGPX day touchdown parlay",
              "props2": "SGPX day two-leg parlay", "tds2": "SGPX day two-leg touchdown parlay"}
#: A window's or a day's opening line names its games up to this many, and counts them past it (step ACO).
LEAD_GAMES = 6
#: A day ticket's legs span this many kickoff windows or more.
DAY_MIN_WINDOWS = 2
HEADS = {"props": "Player props from different games", "tds": "Touchdown scorers from different games",
         "props2": "Two-leg player props from different games", "tds2": "Two touchdown scorers from different games"}
KEEP_DAYS = 14
#: A day ticket's leg from a game that had not posted yet, in words (step ACO): an NFL game posts after both clubs'
#: inactives, a college game 90 minutes before kickoff with none to wait for.
EARLY_WORDS = {"nfl": "picked before its inactives"}
EARLY_DEFAULT = "picked before its game posted"
NOTE = ("Each SGPX ticket joins our strongest picks from different games in this kickoff window, the legs each "
        "game's own report posted. Legs from different games are counted as unrelated; two legs from one game are "
        "counted the way that game's own parlays count them. Tracked and graded on the record at the price each "
        "card says to take it at, staked at nothing.")


def scorer_word(sport: str) -> str:
    """A league's scorer as its cards name it (SCORER_WORDS): "touchdown", "goal scorer"."""
    return SCORER_WORDS.get(str(sport or "").lower(), "touchdown")


def title_of(kind: str, day: bool = False, sport: str = "nfl") -> str:
    """A kind's card name in a league (TITLES, DAY_TITLES): "SGPX goal scorer parlay" in hockey."""
    return (DAY_TITLES if day else TITLES).get(kind, "SGPX parlay").replace("touchdown", scorer_word(sport))


#: A league's scorers in its headings (HEADS says football's "touchdown scorers").
SCORER_HEADS = {"nhl": "goal scorers"}


def head_of(kind: str, sport: str = "nfl") -> str:
    """A kind's heading in a league (HEADS): "Goal scorers from different games" in hockey."""
    w = SCORER_HEADS.get(str(sport or "").lower(), "touchdown scorers")
    return HEADS[kind].replace("Touchdown scorers", w[0].upper() + w[1:]).replace("touchdown scorers", w)


def early_words(sport: str) -> str:
    """How a day ticket's early leg says why it is early (EARLY_WORDS)."""
    return EARLY_WORDS.get(str(sport or "").lower(), EARLY_DEFAULT)


def _waits_for_inactives(sport: str) -> bool:
    """Does this league's game post after its inactives (gameparlays.INACTIVES_SPORTS)? College's games wait for
    their schools' game-day availability reports where both file (step ADF), and not every game does, so its
    tickets keep saying a later game's legs were picked before that game posted its own."""
    from .gameparlays import INACTIVES_SPORTS
    return str(sport or "").lower() in INACTIVES_SPORTS


def on() -> bool:
    return str(os.environ.get(ENV, "on")).strip().lower() not in ("off", "0", "false", "no")


def early_windows(sport: str) -> bool:
    """Do this league's later windows post with the day's first one (EARLY_WINDOW_SPORTS, QB_SGPX_EARLY)?"""
    return (str(sport or "").lower() in EARLY_WINDOW_SPORTS
            and str(os.environ.get(EARLY_ENV, "on")).strip().lower() not in ("off", "0", "false", "no"))


def later_on() -> bool:
    """Do new day tickets post from the later games once the day's first have started (QB_SGPX_LATER)?"""
    return str(os.environ.get(LATER_ENV, "on")).strip().lower() not in ("off", "0", "false", "no")


def reuses(sport: str) -> bool:
    """May this league's later tickets take a leg that started ones used up (REUSE_SPORTS, QB_SGPX_REUSE)?"""
    return (str(sport or "").lower() in REUSE_SPORTS
            and str(os.environ.get(REUSE_ENV, "on")).strip().lower() not in ("off", "0", "false", "no"))


def covers(sport: str) -> bool:
    """Does every game left get a ticket still to be bet in this league (COVER_KIND, QB_SGPX_EVERY_GAME)?"""
    return reuses(sport) and str(os.environ.get(COVER_ENV, "on")).strip().lower() not in ("off", "0", "false", "no")


def _early_caveat(sport: str, early: list) -> str:
    """What a ticket with a leg from a game still to post says (a day ticket's, and an early window's)."""
    later = (f"{'that game starts' if len(early) == 1 else 'those games start'} later in the day, "
             f"and a leg on a player who sits is void")
    named = ", ".join(_said(g) for g in early)
    return (f"Picked before the inactives of {named}: {later}" if _waits_for_inactives(sport) else
            f"Picked before {named} posted {'its' if len(early) == 1 else 'their'} own picks: {later}")


def _tipped(result: dict, games: list, now) -> list:
    """The board's games under way or over that its game parlays dropped at their start (gameparlays.attach): each
    as a bare entry, so the windows are drawn from the day's whole slate and stay as drawn once a game tips."""
    from .gameparlays import game_start
    have = {_label(x) for x in games}
    out = []
    for g in result.get("games") or []:
        if not isinstance(g, dict) or not g.get("home") or not g.get("away") or _label(g) in have:
            continue
        start = game_start(g)
        if start is not None and start <= now:
            have.add(_label(g))
            out.append({"away": g["away"], "home": g["home"], "kickoff": g.get("kickoff"), "date": g.get("date"),
                        "tipped": True})
    return out


def path_for(sport: str, where) -> Path:
    return Path(where) / f"sgpx_{sport}.json"


def _label(x: dict) -> str:
    return f"{x.get('away')}@{x.get('home')}"


def _said(game: str) -> str:
    """A game as a sentence says it, the way each leg names its game: "AUB at ALA" (step ACS)."""
    return str(game or "").replace("@", " at ")


def legs_of(x: dict, kind: str, sport: str = "nfl", game: str | None = None) -> list[dict]:
    """One game's posted legs of ``kind`` ("props": its three-leg and two-leg parlays' player props; "tds": its
    touchdown pairs' scorers), each once, each with its game (``sgpx_game``: ``game``, else the entry's own)."""
    from .gameparlays import GAME_LINE_MARKETS, SCORER_MARKETS, _leg_id, record_off_leg
    scorer = set(SCORER_MARKETS.get(sport, ()))
    from .gameparlays import is_td3
    lists = ("threes", "twos") if kind == "props" else ("scorers",)
    seen, out = set(), []
    for k in lists:
        for t in x.get(k) or []:
            if kind == "tds" and is_td3(t):
                continue                      # the pairs' scorers alone, as ever (27 December 2026)
            for leg in (t.get("legs") or []) if isinstance(t, dict) else []:
                if not isinstance(leg, dict) or leg.get("p") is None or not leg.get("player"):
                    continue
                market = str(leg.get("market") or "")
                if kind == "props" and (leg.get("_game_leg") or market in GAME_LINE_MARKETS or market in scorer):
                    continue
                if kind == "tds" and market not in scorer:
                    continue
                if record_off_leg(sport, leg):
                    # A leg the record keeps off every ticket (gameparlays.RECORD_OFF_LEGS and RECORD_OFF_BANDS:
                    # hockey's shots on goal we put at 70% or more since 15 December) rides no SGPX either, though
                    # a game's ticket posted before the rule carries it, as posted.
                    continue
                i = _leg_id(leg)
                if i in seen:
                    continue
                seen.add(i)
                out.append(dict(leg, sgpx_game=game or _label(x)))
    return out


def slots(games: list) -> list[dict]:
    """The board's games by kickoff slot: [{"key", "label", "start", "games"}], earliest first. A game joins the
    slot of the first game before it that kicks off no more than SLOT_SPAN_MIN earlier."""
    from .gameparlays import _et_clock, game_start
    timed = sorted(((s, x) for x in games if isinstance(x, dict) and (s := game_start(x)) is not None),
                   key=lambda p: p[0])
    out: list = []
    for start, x in timed:
        if out and (start - out[-1]["start"]).total_seconds() <= SLOT_SPAN_MIN * 60:
            out[-1]["games"].append(x)
        else:
            out.append({"start": start, "games": [x]})
    for s in out:
        s["key"] = s["start"].strftime("%Y-%m-%dT%H:%MZ")
        s["label"] = _et_clock(s["start"])
    return out


#: Where ``memo`` holds the players' reads (gameparlays.leans_by_key), beside the pairs' links.
READS = "reads"


def _against(leg: dict, leans: dict) -> str:
    """What a ticket says of a leg that goes against its player's read, as its game's own ticket says it (gameparlays.
    read_against_words; "" for a leg that agrees). An SGPX ticket said nothing until 29 December 2026: a game's posted
    leg does not carry the mark (gameparlays.LEG_KEYS), so it is read off the board's reads (``leans``) here."""
    from .gameparlays import read_against, read_against_words
    mark = leg.get("read_against") or read_against(leg, leans)
    said = read_against_words(dict(leg, read_against=mark)) if mark else ""
    return said.replace("against this report's", "against our report's")


def ticket(sport: str, legs: list[dict], by_game: dict, memo: dict | None = None) -> dict | None:
    """One SGPX ticket of ``legs`` (each with its ``sgpx_game``), or None: fewer than MIN_GAMES games, more than
    MAX_PER_GAME legs of one game, or a same-game pair that conflicts (gameparlays.ticket). ``by_game``: each
    game's board entry by "AWAY@HOME", for the same-game pieces' links; ``memo``: those links, and the reads (READS)."""
    from . import parlays as P
    from .gameparlays import TAKE_EDGE, _dec, _price_words
    from .gameparlays import ticket as same_game
    from .twoleg import american
    pieces: dict = {}
    for leg in legs:
        pieces.setdefault(leg.get("sgpx_game") or "", []).append(leg)
    if len(pieces) < MIN_GAMES or max(len(v) for v in pieces.values()) > MAX_PER_GAME:
        return None
    # A PAIR NO BOOK TAKES ON ONE TICKET, from one game or two (parlays.books_refuse: a steals under beside a blocks
    # under). The same-game pieces ask it too (gameparlays.ticket); legs from different games were asked nothing.
    if any(P.books_refuse(a, b) for a, b in itertools.combinations(legs, 2)):
        return None
    joint, links, best = 1.0, [], 1.0
    for game, piece in pieces.items():
        if len(piece) == 1:
            joint *= float(piece[0]["p"])
        else:
            t = same_game(sport, piece, by_game.get(game), memo)
            if not t:
                return None
            joint *= float(t["joint"])
            links += list(t.get("links") or [])
        decs = [_dec(leg.get("odds")) for leg in piece]
        if best is None or not all(decs):
            best = None
            continue
        made = 1.0
        for d in decs:
            made *= d
        # A book's same-game cut, at its kindest, on a same-game piece only (parlays.BEST_CASE_SGP_TAX).
        best *= made * (1.0 - P.BEST_CASE_SGP_TAX.get(len(piece), 0.12)) if len(piece) > 1 else made
    if joint <= 0:
        return None
    indep = 1.0
    for leg in legs:
        indep *= float(leg["p"])
    decs = [_dec(leg.get("odds")) for leg in legs]
    naive = None
    if all(decs):
        naive = 1.0
        for d in decs:
            naive *= d
    fair = 1.0 / joint
    take = fair * (1.0 + TAKE_EDGE)
    caveats = []
    for leg in legs:
        st = str(leg.get("injury_status") or leg.get("own_status") or "").upper()
        if st in ("QUESTIONABLE", "GTD", "DAY-TO-DAY"):
            caveats.append(f"{leg.get('player')} is listed questionable — confirm they play before you bet it")
    caveats += [w for w in (_against(leg, (memo or {}).get(READS) or {}) for leg in legs) if w]
    held = [leg for leg in legs if leg.get("p_own") is not None]
    if held:
        caveats.append("Each leg counts at the lower of our chance and the book's: " + "; ".join(
            f"{leg.get('player')} {round(100 * float(leg['p']))}% (ours {round(100 * float(leg['p_own']))}%)"
            for leg in held))
    playable = None
    if best is not None:
        playable = best >= take
        if not playable:
            caveats.append(f"At best a book pays about {_price_words(best)} for these legs once it takes its "
                           f"same-game cut, short of the {_price_words(take)} this needs — pass, or play the legs "
                           f"as singles, unless your book pays {_price_words(take)} or better")
    return {"legs": legs, "games": sorted(pieces), "joint": round(joint, 4), "independent": round(indep, 4),
            "fair": american(fair), "fair_words": _price_words(fair),
            "take": american(take), "take_words": _price_words(take),
            "naive": american(naive) if naive else None, "naive_words": _price_words(naive) if naive else "",
            "naive_dec": round(naive, 4) if naive else None, "take_dec": round(take, 4),
            "ev_at_naive": round(joint * naive - 1.0, 4) if naive else None,
            "links": links, "caveats": caveats, "playable": playable, "staked": False, "stake_units": 0.0}


def _bet(leg: dict) -> tuple:
    """A leg as a bet, whatever number it is at: its player, market and side. A line the books move is the same bet."""
    from .gameparlays import _leg_id
    return _leg_id(leg)[:3]


def _uses(tickets, key=None) -> dict:
    """{leg: how many of ``tickets`` it is on}, a leg read by ``key`` (gameparlays._leg_id)."""
    from .gameparlays import _leg_id
    out: dict = {}
    for t in tickets:
        for i in {(key or _leg_id)(leg) for leg in t.get("legs") or []}:
            out[i] = out.get(i, 0) + 1
    return out


def _uses_today(mine: list, open_: list, sport: str) -> dict:
    """What a later ticket counts a leg's uses as, MAX_USES the most: those on the day's tickets of its kind; in
    REUSE_SPORTS those on the ones still open, and it is used up once LATER_USES of the day's have had it."""
    day = _uses(mine, _bet)
    if not reuses(sport):
        return day
    now = _uses(open_, _bet)
    return {i: max(now.get(i, 0), n - (LATER_USES - MAX_USES)) for i, n in day.items()}


def choose(tickets: list[dict], n: int = PER_KIND, rank=None, beside=(), counted=None, key=None) -> list[dict]:
    """The likeliest ``n``, each leg on at most MAX_USES of them and no two sharing more than MAX_SHARED legs;
    ``rank`` (gameparlays.book_ranker) puts the tickets one book prices whole first. Chosen beside tickets already up
    (`later_tickets`), the new ones share no more than that with any of ``beside`` either, and a leg's uses start
    from ``counted`` ({leg: its uses}); ``key`` says which legs are one (gameparlays._leg_id, else `_bet`)."""
    from .gameparlays import _leg_id
    key, br = key or _leg_id, rank or (lambda t: 0)
    chosen, ids, uses = [], [{key(leg) for leg in t.get("legs") or []} for t in beside], dict(counted or {})
    for t in sorted(tickets, key=lambda t: (br(t), -float(t["joint"]), -(t.get("ev_at_naive") or -9.0),
                                            [str(_leg_id(leg)) for leg in t["legs"]])):
        mine = {key(leg) for leg in t["legs"]}
        if any(uses.get(i, 0) >= MAX_USES for i in mine) or any(len(mine & o) > MAX_SHARED for o in ids):
            continue
        chosen.append(t)
        ids.append(mine)
        for i in mine:
            uses[i] = uses.get(i, 0) + 1
        if len(chosen) >= n:
            break
    return chosen


def _books(result: dict, sport: str | None = None):
    """(index, carried, rank) for the one-book check (gameparlays.quote_index, carried_picks, book_ranker, which
    reads FanDuel's and DraftKings' marks for the league); (None, None, None) when the board has no quotes."""
    try:
        from .gameparlays import book_ranker, carried_picks, quote_index
        index, carried = quote_index(result), carried_picks(result)
        return index, carried, book_ranker(index, carried, sport)
    except Exception:                                        # noqa: BLE001 — no quotes, no rank: our chance alone
        return None, None, None


def _now_off_under_way(tickets: list, board: dict | None) -> int:
    """A kept slot shown through its games (step ACM keeps it on the board until they end): a leg whose game the
    board says is under way says no price now (gameparlays.leg_under_way), since a book's price then is an in-game
    one, never the price to take a posted pre-game pick at; its own price stands. Only legs priced now are read,
    each a copy `_price_books` made, so the kept file is never written. Returns the legs cleared; never raises."""
    from .gameparlays import NOW_KEYS, leg_under_way
    n = 0
    for t in tickets or []:
        for leg in (t.get("legs") or []) if isinstance(t, dict) else []:
            if isinstance(leg, dict) and any(k in leg for k in NOW_KEYS) and leg_under_way(leg, board):
                for k in NOW_KEYS:
                    leg.pop(k, None)
                n += 1
    return n


def _price_books(tickets: list, books, sport: str | None = None) -> None:
    """Each chosen ticket's one book (gameparlays.one_book), where the quotes say, and FanDuel's and DraftKings' word
    on it (gameparlays.main_books, for the league: a pair one of them will not take is said with no quotes at all)."""
    index, carried, _rank = books or (None, None, None)
    from .gameparlays import main_books, one_book, price_ticket
    for t in tickets:
        # Each leg at the book's price now (gameparlays.price_ticket, 16 December 2026), on a copy of the leg: a kept
        # ticket's legs are the kept file's, which keep the prices they went up at.
        if isinstance(t, dict) and isinstance(t.get("legs"), list):
            t["legs"] = [dict(leg) if isinstance(leg, dict) else leg for leg in t["legs"]]
            price_ticket(t, index, carried)
        try:
            mains = main_books(t["legs"], index, carried, sport)
        except Exception:                                    # noqa: BLE001
            mains = {}
        if mains:
            t["mains"] = mains
        if not index:
            continue
        try:
            ob = one_book(t["legs"], index, carried)
        except Exception:                                    # noqa: BLE001
            ob = None
        if ob:
            t["one_book"] = ob


def unwritten(legs) -> bool:
    """Is every leg from a game still to post its report (the module's NOTHING BEFORE A REPORT)?"""
    return all(leg.get("sgpx_early") for leg in legs)


def build_slot(sport: str, s: dict, board_games: list, memo: dict | None = None, books=None,
               held: dict | None = None) -> dict:
    """A slot's tickets of each kind (KINDS), from its games' posted legs. With ``held`` (gameparlays.HELD_KEY: an
    early window, EARLY_WINDOW_SPORTS), a game still to post gives its legs as built, each marked ``sgpx_early``,
    and a ticket holding one says so, as a day ticket does."""
    by_game = {_label(g): g for g in board_games or [] if isinstance(g, dict)}
    memo = {} if memo is None else memo
    rank = (books or (None, None, None))[2]
    out = {"key": s["key"], "label": s["label"], "games": [_label(x) for x in s["games"]]}
    for kind in KINDS:
        pool = []
        for x in s["games"]:
            if _posted(x) or held is None:
                pool.extend(legs_of(x, POOLS[kind], sport))
                continue
            for leg in legs_of(held.get(_label(x)) or {}, POOLS[kind], sport, game=_label(x)):
                leg["sgpx_early"], leg["sgpx_early_words"] = True, early_words(sport)
                pool.append(leg)
        # Places kept for the games that have posted: every ticket needs one of them (``unwritten``).
        pool = _fair_share(pool, lambda leg: bool(leg.get("sgpx_early")))
        made = [t for c in itertools.combinations(pool, SIZES[kind])
                if not unwritten(c) and (t := ticket(sport, list(c), by_game, memo))]
        for t in made:
            early = sorted({leg["sgpx_game"] for leg in t["legs"] if leg.get("sgpx_early")})
            if early:
                t["caveats"].insert(0, _early_caveat(sport, early))
        out[kind] = choose(made, rank=rank)
        _price_books(out[kind], books, sport)
    return out


def _et_day(start) -> str:
    from zoneinfo import ZoneInfo
    return start.astimezone(ZoneInfo("America/New_York")).date().isoformat()


def _day_name(start) -> str:
    from zoneinfo import ZoneInfo
    return start.astimezone(ZoneInfo("America/New_York")).strftime("%A")


def days(ss: list) -> list:
    """The slots by Eastern day: [{"key": "day:YYYY-MM-DD", "label", "slots", "games", "start"}], a day only where
    it has DAY_MIN_WINDOWS slots or more."""
    by: dict = {}
    for s in ss:
        by.setdefault(_et_day(s["start"]), []).append(s)
    out = []
    for day, mine in sorted(by.items()):
        if len(mine) < DAY_MIN_WINDOWS:
            continue
        first = mine[0]["start"]
        out.append({"key": f"day:{day}", "label": _day_name(first),
                    "slots": mine, "games": [x for s in mine for x in s["games"]], "start": first})
    return out


def build_day(sport: str, d: dict, result: dict, memo: dict | None = None, books=None) -> dict:
    """A day's tickets of each kind: legs across DAY_MIN_WINDOWS windows or more, the first window's posted legs
    and each later game's as built (gameparlays.HELD_KEY) or as posted; a later game's legs are marked
    ``sgpx_early`` and the ticket says it."""
    from .gameparlays import HELD_KEY
    by_game = {_label(g): g for g in result.get("games") or [] if isinstance(g, dict)}
    held = result.get(HELD_KEY) if isinstance(result.get(HELD_KEY), dict) else {}
    window = {_label(x): i for i, s in enumerate(d["slots"]) for x in s["games"]}
    memo = {} if memo is None else memo
    rank = (books or (None, None, None))[2]
    out = {"key": d["key"], "label": d["label"], "games": [_label(x) for x in d["games"]], "day": True,
           # Whether a later game's legs were picked before its inactives (the NFL) or before it posted (step ACO).
           **({} if _waits_for_inactives(sport) else {"inactives": False})}
    for kind in KINDS:
        if kind not in day_kinds(KINDS, sport):
            out[kind] = []                                   # off the day's tickets (engine/parlayplan no_day_td)
            continue
        pool = []
        for x in d["games"]:
            game = _label(x)
            src = x if _posted(x) else (held.get(game) or {})
            for leg in legs_of(src, POOLS[kind], sport, game=game):
                # A game still to post: a later window's, or at the last call one of the first window's (step AIU).
                if window.get(game, 0) > 0 or not _posted(x):
                    leg["sgpx_early"] = not _posted(x)
                    if leg["sgpx_early"]:
                        leg["sgpx_early_words"] = early_words(sport)
                pool.append(leg)
        # Places kept for the games that have posted: every ticket needs one of them (``unwritten``).
        pool = _fair_share(pool, lambda leg: bool(leg.get("sgpx_early")))
        made = []
        for c in itertools.combinations(pool, SIZES[kind]):
            if len({window.get(leg["sgpx_game"], 0) for leg in c}) < DAY_MIN_WINDOWS or unwritten(c):
                continue
            t = ticket(sport, list(c), by_game, memo)
            if t:
                early = sorted({leg["sgpx_game"] for leg in t["legs"] if leg.get("sgpx_early")})
                if early:
                    t["caveats"].insert(0, _early_caveat(sport, early))
                made.append(t)
        out[kind] = choose(made, rank=rank)
        _price_books(out[kind], books, sport)
    return out


def _prop(leg: dict) -> tuple:
    """(the prop a leg is on: its player's name and market, whether it takes the high side)."""
    from .sliplive import _key
    return ((_key(leg.get("player")), leg.get("market")), str(leg.get("side") or "").upper() in ("OVER", "YES"))


def _ruled_out(result: dict) -> set:
    """The players listed as out or doubtful, by name: on the board's own rows (gameparlays._OUT) and on what each game
    holds, read as its report reads it (engine/availability.statuses). A build drops a man's rows once he is ruled out
    (hockey's at once, basketball's as the books take his props down), so the rows alone miss him."""
    from types import SimpleNamespace
    from .availability import DOUBTFUL, OUT, statuses
    from .gameparlays import _OUT
    from .sliplive import _key
    gone = {_key(r.get("player")) for k in ("recommendations", "most_likely") for r in result.get(k) or []
            if isinstance(r, dict) and str(r.get("injury_status") or "").strip().upper() in _OUT}
    for g in result.get("games") or []:
        if isinstance(g, dict):
            listed = statuses(SimpleNamespace(g=g, scan=g.get("scan"), result=result))
            gone |= {_key(name) for name, word in listed.items() if word in (OUT, DOUBTFUL)}
    return gone


def _moved_off(leg: dict, index: dict, listed: bool = False) -> bool:
    """Can a posted leg not be bet as written now: the books quote its prop on its side and none at its number, or none
    quotes it at all though they do its game's others (``listed``: a player taken down). Where they quote none of the
    game's the pull may not have it, and nothing is said."""
    from .gameparlays import _side_quotes, book_prices
    return not book_prices(leg, index) if _side_quotes(leg, index) else listed


def _fair_share(legs: list, group) -> list:
    """The likeliest MAX_POOL of ``legs``, each ``group`` of them keeping places enough to make a ticket: cut by
    chance alone, one 4:05 game's legs lost every place to a night slate's, and a ticket needs one of them."""
    legs = sorted(legs, key=lambda leg: -float(leg["p"]))
    by: dict = {}
    for i, leg in enumerate(legs):
        by.setdefault(group(leg), []).append(i)
    seats = min(SIZE, MAX_POOL // max(1, len(by)))
    keep = [i for mine in by.values() for i in mine[:seats]][:MAX_POOL]
    keep += [i for i in range(len(legs)) if i not in set(keep)][:MAX_POOL - len(keep)]
    return [legs[i] for i in sorted(keep)]


def later_tickets(sport: str, mine: list, day: dict, others: list, result: dict, starts: dict, now,
                  memo: dict | None = None, books=None) -> tuple[dict, str]:
    """({kind: new day tickets}, why none yet): the day's tickets topped back up to PER_KIND a kind still to be bet,
    from the games of ``mine`` (the day's windows, earliest first) still to start (the module's last note). ``day``:
    the day's tickets as `attach` holds them, by kind; ``others``: its windows'. The second is when they post, while
    they wait for games that have not posted their picks; "" otherwise. A game the board lists twice (a doubleheader)
    gives none: its legs do not say which of the two they are for."""
    from .gameparlays import HELD_KEY, LEG_FLOOR, _side_quotes, game_start
    lead, gap, room = (dt.timedelta(minutes=m) for m in (LATER_LEAD_MIN, BUILD_GAP_MIN, LATER_ROOM_MIN))
    held = result.get(HELD_KEY) if isinstance(result.get(HELD_KEY), dict) else {}
    by_game = {_label(g): g for g in result.get("games") or [] if isinstance(g, dict)}
    memo = {} if memo is None else memo
    index, _carried, rank = books or (None, None, None)
    gone = _ruled_out(result)

    def legs_in(x, kind: str) -> list:
        """The legs a game's own picks hold: as posted, or as built where it has yet to post."""
        return legs_of(x if _posted(x) else held.get(_label(x)) or {}, POOLS[kind], sport, game=_label(x))

    def gives(x) -> bool:
        """Has it picks, or can it have? A game no book has priced a prop in (college basketball lists every game, and
        prices a few) has none, so nothing waits for it and nothing is promised from it."""
        return any(legs_in(x, kind) for kind in KINDS) or not (_posted(x) or x.get("no_props"))
    ahead, window, start, posts = [], {}, {}, {}
    for i, s in enumerate(mine):
        for x in s["games"]:
            game, at = _label(x), game_start(x)
            if (x.get("tipped") or x.get("kept") or at is None or at < now + lead
                    or len(starts.get(game) or []) != 1 or starts[game][0] < now + lead or not gives(x)):
                continue
            ahead.append(x)
            # When it starts, and when it posts its picks: None once it has.
            window[game], start[game] = i, min(at, starts[game][0])
            posts[game] = None if _posted(x) else _when(x.get("post_at")) or now
    under_way = {i for i, s in enumerate(mine) if _started(s, now)}
    # When the next window's games will all have posted; None once they have.
    nxt = next((s for i, s in enumerate(mine) if i not in under_way and i in window.values()), None)
    due = [max(_when(x.get("post_at")) or now, now) for x in (nxt or {}).get("games") or []
           if not _posted(x) and gives(x)]
    ready = max(due, default=None)
    # The window they go up after, so each start brings one set at most, and a set from games that will not wait for
    # the next window's picks leaves that window's its own.
    after = (mine[max(under_way)]["key"] if under_way else "") + (" own" if ready else "")

    def spans(legs) -> bool:
        ws = {window[leg["sgpx_game"]] for leg in legs}
        return len(ws) >= DAY_MIN_WINDOWS or ws <= under_way

    def waits(legs) -> bool:
        """Has it a leg from a game still to post, and will any game's own picks be up with time left to bet it?"""
        by = min(start[leg["sgpx_game"]] for leg in legs) - room - gap
        return any(leg.get("sgpx_early") for leg in legs) and any(
            at is not None and max(at, now) <= by for at in posts.values())

    def pool_of(kind: str, early: bool, up: list, used: dict, posted_any: bool = False) -> list:
        """The legs a ticket may take, each game's own picks as it posted them, or as built where it has yet to:
        none its report did not pick or under the chance a report builds a leg to, none of a player since ruled out,
        none the books have taken down or moved off its number, and never the other side of a leg on a ticket ``up`` or
        likelier here. ``posted_any``: every leg of each game's posted parlays, uncut (`cover`)."""
        legs, least = [], LEG_FLOOR if POOLS[kind] == "props" else 0.0
        for x in ahead:
            at = posts[_label(x)]
            if at is not None and (not early or at <= now):
                continue
            mine_now = legs_in(x, kind)
            listed = bool(index) and at is None and any(_side_quotes(leg, index) for leg in mine_now)
            for leg in mine_now:
                if (not posted_any and (leg.get("filler") or float(leg["p"]) < least) or used.get(_bet(leg), 0) >= MAX_USES
                        or _prop(leg)[0][0] in gone or (at is None and index and _moved_off(leg, index, listed))):
                    continue
                if at is not None:
                    leg["sgpx_early"], leg["sgpx_early_words"] = True, early_words(sport)
                legs.append(leg)
        sides, kept = {_prop(leg) for t in up for leg in t.get("legs") or []}, []
        for leg in sorted(legs, key=lambda leg: -float(leg["p"])):
            prop, high = _prop(leg)
            if (prop, not high) not in sides:
                sides.add((prop, high))
                kept.append(leg)
        return kept if posted_any else _fair_share(kept, lambda leg: (window[leg["sgpx_game"]], bool(leg.get("sgpx_early"))))

    def cover(new: dict) -> list:
        """A two-leg ticket for each game that has posted its picks and is on none still to be bet (COVER_ENV)."""
        mine_ = list(day.get(COVER_KIND) or []) + list(new.get(COVER_KIND) or [])
        up = [t for k in KINDS for t in list(day.get(k) or []) + list(new.get(k) or []) + [t for e in others for t in e.get(k) or []]
              if not _is_begun(t, starts, now)]
        # A window still to start has tickets of its own to post first.
        own = {i for i, s in enumerate(mine) if i in under_way or any(e.get("key") == s["key"] for e in others)}
        got: list = []
        for x in sorted(ahead, key=lambda x: (start[_label(x)], _label(x))):
            game = _label(x)
            if posts[game] is not None or any(leg.get("sgpx_game") == game for t in up + got for leg in t.get("legs") or []):
                continue
            used = _uses_today(mine_ + got, [t for t in mine_ if not _is_begun(t, starts, now)] + got, sport)
            legs = pool_of(COVER_KIND, True, up + got, used, posted_any=True)
            best: dict = {}
            for leg in sorted(legs, key=lambda leg: (bool(leg.get("filler")) or float(leg["p"]) < LEG_FLOOR, -float(leg["p"]))):
                if len(best.setdefault(leg["sgpx_game"], [])) < COVER_LEGS:
                    best[leg["sgpx_game"]].append(leg)
            made = []
            for c in ((a, b) for a in best.get(game) or [] for g, bs in best.items() if g != game for b in bs):
                ws = {window[leg["sgpx_game"]] for leg in c}
                if (len(ws) < DAY_MIN_WINDOWS and not ws <= own) or waits(c):
                    continue
                t = ticket(sport, list(c), by_game, memo)
                if t:
                    late = sorted({leg["sgpx_game"] for leg in t["legs"] if leg.get("sgpx_early")})
                    if late:
                        t["caveats"].insert(0, _early_caveat(sport, late))
                    made.append((sum(1 for leg in c if leg.get("filler") or float(leg["p"]) < LEG_FLOOR), bool(late), t))
            for weak, late in sorted({(w, e) for w, e, _ in made}):
                pick = choose([t for w, e, t in made if (w, e) == (weak, late)], 1, rank=rank, beside=up + got, counted=used, key=_bet)
                if pick:
                    got += pick
                    break
        _price_books(got, books, sport)
        for t in got:
            t["later"], t["posted_at"] = after + COVER_MARK, now.strftime("%Y-%m-%dT%H:%M:%SZ")
        return got

    out: dict = {}
    full: dict = {}                                          # has each kind posted all a day may (LATER_DAY_MAX)?
    for kind in day_kinds(KINDS, sport):
        mine_ = list(day.get(kind) or [])
        open_ = [t for t in mine_ if not _is_begun(t, starts, now)]
        beside = open_ + [t for e in others for t in e.get(kind) or [] if not _is_begun(t, starts, now)]
        got: list = []
        used = _uses_today(mine_, open_, sport)
        need = PER_KIND - max(sum(1 for t in open_ if not str(t.get("later") or "").endswith(COVER_MARK)), sum(1 for t in mine_ if t.get("later") == after))
        if rule_on("late_cap"):
            need = min(need, LATER_DAY_MAX - len(mine_))
        # The games that have posted their picks first, then beside one that has not; and each of those first with
        # time to bet it, then with less.
        for near, early in ((False, False), (False, True), (True, False), (True, True)):
            if len(got) >= need:
                break
            pool = pool_of(kind, early, beside + got, used)
            made = []
            for c in itertools.combinations(pool, SIZES[kind]):
                n_early = sum(1 for leg in c if leg.get("sgpx_early"))
                if (bool(n_early) != early or n_early == len(c) or not spans(c) or waits(c)
                        or (min(start[leg["sgpx_game"]] for leg in c) < now + room) != near):
                    continue
                t = ticket(sport, list(c), by_game, memo)
                if t:
                    games = sorted({leg["sgpx_game"] for leg in t["legs"] if leg.get("sgpx_early")})
                    if games:
                        t["caveats"].insert(0, _early_caveat(sport, games))
                    made.append(t)
            got += choose(made, need - len(got), rank=rank, beside=beside + got, counted=used, key=_bet)
            used = _uses_today(mine_ + got, open_ + got, sport)
        if got:
            _price_books(got, books, sport)
            for t in got:
                t["later"], t["posted_at"] = after, now.strftime("%Y-%m-%dT%H:%M:%SZ")
            out[kind] = got
        if mine_ or got:
            full[kind] = rule_on("late_cap") and len(mine_ + got) >= LATER_DAY_MAX
    if covers(sport):
        got = cover(out)
        if got:
            out[COVER_KIND] = list(out.get(COVER_KIND) or []) + got
    # What the page says until then: only of a wait with tickets at the end of it.
    if ready is not None and not (full and all(full.values())) and len({window[g] for g in window if start[g] - lead >= ready}) >= DAY_MIN_WINDOWS:
        return out, _next_note(_day_name(nxt["start"]), nxt, ready)
    return out, ""


def _next_note(label: str, nxt: dict, at) -> str:
    """When a day's next tickets post (`later_tickets`): once the window ``nxt``'s games have posted theirs, ``at``."""
    from .gameparlays import _et_clock
    when = _et_clock(at)
    return (f"New SGPX day parlays from {label}'s later games post once the games starting at {nxt['label']} have "
            f"posted their own picks" + (f", about {when}" if when else ""))


def _on_slate(e: dict, board_games: list) -> bool:
    """Is a kept entry this board's own: one of its games on the board's list (started or not) in its own window, or
    on its own Eastern day for the day's tickets? A window two clubs played another day is not. Never raises."""
    try:
        from .gameparlays import game_start
        labels = set(e.get("games") or [])
        key = str(e.get("key") or "")
        mine = [s for g in board_games if _label(g) in labels and (s := game_start(g)) is not None]
        if key.startswith("day:"):
            return any(_et_day(s) == key[4:] for s in mine)
        start = dt.datetime.strptime(key, "%Y-%m-%dT%H:%MZ").replace(tzinfo=dt.timezone.utc)
        return any(start <= s <= start + dt.timedelta(minutes=SLOT_SPAN_MIN) for s in mine)
    except (TypeError, ValueError, AttributeError):
        return False


def _when(iso):
    """An ISO time as an aware UTC datetime; None when it cannot be read."""
    try:
        t = dt.datetime.fromisoformat(str(iso or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def _starts(result: dict, games: list, now) -> dict:
    """{"AWAY@HOME": [its start]}: each game of the board (its own list, else its game parlays), two for a
    doubleheader. A game the board says is under way or over before its listed time started now at the latest."""
    from .gameparlays import game_start, game_started
    board = [g for g in result.get("games") or [] if isinstance(g, dict) and g.get("home") and g.get("away")]
    have = {_label(g) for g in board}
    naive = now.astimezone(dt.timezone.utc).replace(tzinfo=None)
    out: dict = {}
    for g in board + [x for x in games if _label(x) not in have]:
        start = game_start(g)
        if (start is None or start > now) and game_started(g, naive):
            start = now
        if start is not None:
            out.setdefault(_label(g), []).append(start)
    return out


def first_start(t: dict, starts: dict, now, key: str = "starts_at", pick=min):
    """When the first of a ticket's games starts (`_starts`), or None when no game of it says. A game the board
    lists once is read off it; one it lists twice (a doubleheader) or no longer lists is the time the ticket went up
    with (``starts_at``), or at its posting the next of the two still to come. `last_start` asks for the last."""
    was = _when(t.get(key))
    out, sure = [], True
    for game in {str(leg.get("sgpx_game") or "") for leg in t.get("legs") or [] if isinstance(leg, dict)}:
        mine = starts.get(game) or []
        if len(mine) == 1:
            out.append(mine[0])
            continue
        sure = False
        if was is None and mine:
            out.append(min([s for s in mine if s > now] or mine))
    if not sure and was is not None:
        out.append(was)
    return pick(out) if out else None


def last_start(t: dict, starts: dict, now):
    """When the last of a ticket's games starts: from then on it is only the Live tab's (``leaves_at``)."""
    return first_start(t, starts, now, "leaves_at", max)


def _is_begun(t: dict, starts: dict, now) -> bool:
    """Has the first of a ticket's games started?"""
    first = first_start(t, starts, now)
    return first is not None and first <= now


def _say_starts(entries: list, starts: dict, now) -> int:
    """Each ticket's ``starts_at`` (`first_start`), and ``begun`` once it is past: a ticket no book takes any more as
    it was posted, so no page offers the bet. And its ``leaves_at`` (`last_start`), ``over`` once that is past: every
    game of it has started, so the parlay pages leave it out and the Live tab keeps it (the owner, 27 December 2026:
    "a 1 p.m. pick parlayed with a 4 p.m. game ... can still stay"). Returns the tickets begun."""
    n = 0
    for e in entries:
        for t in (t for k in KINDS for t in e.get(k) or [] if isinstance(t, dict)):
            first = first_start(t, starts, now)
            last = last_start(t, starts, now)
            t.pop("begun", None)
            t.pop("over", None)
            if first is None or last is None:
                continue
            t["leaves_at"] = last.strftime("%Y-%m-%dT%H:%M:%SZ")
            if last <= now:
                t["over"] = True
            t["starts_at"] = first.strftime("%Y-%m-%dT%H:%M:%SZ")
            if first <= now:
                t["begun"] = True
                n += 1
    return n


def _posted(x: dict) -> bool:
    """A game that posted its picks: no post time still ahead of it (gameparlays.hold_until_post)."""
    return not x.get("post_at")


def _started(s: dict, now) -> bool:
    return now >= s["start"] or any(x.get("kept") for x in s["games"])


def _last_call(s: dict, now) -> bool:
    """Within LAST_CALL_MIN of the window's first kickoff (step AIU): it posts from the games that have posted."""
    return now >= s["start"] - dt.timedelta(minutes=LAST_CALL_MIN)


def read_kept(path) -> dict:
    """The slots posted so far, by slot key; {} when none or the file cannot be read."""
    try:
        kept = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    return kept.get("slots") or {} if isinstance(kept, dict) else {}


def write_kept(path, kept: dict, now) -> None:
    """The posted slots, those older than KEEP_DAYS dropped. Never raises."""
    cut = (now - dt.timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
    p = Path(path)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"slots": {k: v for k, v in kept.items()
                                             if (k[4:14] if k.startswith("day:") else k[:10]) >= cut}}),
                       encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass


def attach(result: dict, sport: str, out=None, now=None) -> str:
    """``result["sgpx"]``: {"sport", "slots": [...], "note"} for each kickoff slot of the board's game parlays
    (engine/gameparlays) of MIN_GAMES games or more still to start: its posted tickets, kept as posted; or, before
    every game in it has posted, when they post (``post_note``). ``out`` is the board's public path: the posted
    slots are kept beside its private copy, and with no ``out`` nothing is kept. A line for the build log; never
    raises."""
    sp = str(sport or "").lower()
    if sp not in SPORTS or not on():
        result.pop(KEY, None)
        return ""
    try:
        gp = result.get("game_parlays") if isinstance(result.get("game_parlays"), dict) else {}
        games = [x for x in gp.get("games") or [] if isinstance(x, dict) and x.get("home") and x.get("away")]
        now = now or dt.datetime.now(dt.timezone.utc)
        path = None
        if out:
            from .gate import _full_dir_for
            path = path_for(sp, _full_dir_for(out))
        kept = read_kept(path) if path else {}
        from .gameparlays import leans_by_key
        memo: dict = {READS: leans_by_key(result)}
        books = _books(result, sp)
        entries, made = [], 0
        # The windows from the day's whole slate, a game under way holding its place (16 December 2026, `_tipped`).
        ss = slots(games + _tipped(result, games, now))
        from .gameparlays import HELD_KEY
        held = result.get(HELD_KEY) if isinstance(result.get(HELD_KEY), dict) else {}
        # Each Eastern day's first window, for a later window that posts with it (EARLY_WINDOW_SPORTS).
        first_of: dict = {}
        for s in ss:
            first_of.setdefault(_et_day(s["start"]), s)

        def as_now(e: dict) -> dict:
            # A KEPT SLOT, SAID AS NOW (8 December 2026): its tickets as posted, each one's book line and FanDuel's
            # and DraftKings' word priced on this build (`_price_books`), as each game's own tickets are
            # (gameparlays.label_tickets). A ticket posted before a book was known to refuse two of its legs stops
            # naming that book on the next build. The kept file keeps the tickets as they went up.
            e = dict(e, posted=True)
            for k in KINDS:
                if e.get(k):
                    e[k] = [dict(t) for t in e[k] if isinstance(t, dict)]
                    if books and books[0]:
                        for t in e[k]:
                            t.pop("one_book", None)
                    _price_books(e[k], books, sp)
                    # …and a leg whose game is under way says no price now (16 December 2026).
                    _now_off_under_way(e[k], result)
            return e
        # THE DAY'S TICKETS (step ACM), first: they post with the day's first window.
        for d in days(ss):
            if d["key"] in kept:
                entries.append(as_now(kept[d["key"]]))
                continue
            first = d["slots"][0]
            if _started(first, now):
                continue
            if not all(_posted(x) for x in first["games"]) and not _last_call(first, now):
                entries.append({"key": d["key"], "label": d["label"], "games": [_label(x) for x in d["games"]],
                                "day": True,
                                "post_note": (f"{d['label']}'s SGPX day parlays post once the games kicking off at "
                                              f"{first['label']} have posted their own picks, before the first of "
                                              f"them starts")})
                continue
            e = build_day(sp, d, result, memo, books)
            if any(e.get(k) for k in KINDS):
                e["posted_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
                kept[d["key"]] = e
                made += 1
            entries.append(dict(e, posted=True))
        for s in ss:
            if s["key"] in kept:
                entries.append(as_now(kept[s["key"]]))
                continue
            if len(s["games"]) < MIN_GAMES or _started(s, now):
                continue
            ready = [x for x in s["games"] if _posted(x)]
            left = [_label(x) for x in s["games"] if not _posted(x)]
            if left and _last_call(s, now) and len(ready) >= MIN_GAMES:
                e = build_slot(sp, dict(s, games=ready), result.get("games") or [], memo, books)
                e["left_out"] = left
                if any(e.get(k) for k in KINDS):
                    e["posted_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
                    kept[s["key"]] = e
                    made += 1
                entries.append(dict(e, posted=True))
                continue
            first = first_of.get(_et_day(s["start"]))
            first_up = first is not None and (all(_posted(x) for x in first["games"]) or _last_call(first, now))
            if left and ready and early_windows(sp) and first is not s and first_up:
                # A LATER WINDOW POSTS WITH THE DAY'S FIRST (16 December 2026), once one of its games has (25 December):
                # its games still to post as built.
                e = build_slot(sp, s, result.get("games") or [], memo, books, held=held)
                e["early"] = left
                if any(e.get(k) for k in KINDS):
                    e["posted_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
                    kept[s["key"]] = e
                    made += 1
                entries.append(dict(e, posted=True))
                continue
            if left and early_windows(sp) and first is not None and first is not s:
                entries.append({"key": s["key"], "label": s["label"], "games": [_label(x) for x in s["games"]],
                                "post_note": ("These SGPX parlays post " + ("" if first_up else
                                              f"with the {first['label']} window's or after, ")
                                              + "once one of these games has posted its own report and picks; a game "
                                                "still to post then gives its legs as built, and its tickets say so")})
                continue
            if left:
                entries.append({"key": s["key"], "label": s["label"], "games": [_label(x) for x in s["games"]],
                                "post_note": (f"These SGPX parlays post once all {len(s['games'])} games kicking "
                                              f"off at {s['label']} have posted their own picks, "
                                              + ("after their inactives, " if _waits_for_inactives(sp) else "")
                                              + "and before the first of them starts")})
                continue
            e = build_slot(sp, s, result.get("games") or [], memo, books)
            if any(e.get(k) for k in KINDS):
                e["posted_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
                kept[s["key"]] = e
                made += 1
            entries.append(dict(e, posted=True))
        # A POSTED WINDOW STAYS ON THE BOARD THROUGH ITS GAMES (15 December 2026). The windows above are the board's
        # game parlays', and a game leaves those at its start (gameparlays.attach; a started game's entry comes back
        # with the kept reports, after this step), so a window posted before its tip left the board when its games
        # started, and the day's tickets once fewer than two windows were left to come. The Live tab follows the
        # board's SGPX (reportlive.sgpx_tickets) and the owner's screenshot of it, 14 December at 9:06 PM ET, read
        # "No NBA SGPX parlays posted on today's card": the NBA's had posted (a window's and the day's, both on the
        # 8:45 PM heartbeat) and were gone by 9:19. Every kept entry of this board's own slate is shown as posted.
        shown = {e.get("key") for e in entries}
        board_games = [g for g in result.get("games") or [] if isinstance(g, dict)]
        for k in sorted(kept):
            if k not in shown and _on_slate(kept[k], board_games):
                entries.append(as_now(kept[k]))
        starts = _starts(result, games, now)
        # NEW DAY TICKETS FROM THE LATER GAMES, once the day's first have started (24 December 2026, `later_tickets`).
        later = 0
        by_day: dict = {}
        for s in ss if later_on() else []:
            by_day.setdefault(_et_day(s["start"]), []).append(s)
        for d, mine in sorted(by_day.items()):
            if not _started(mine[0], now):
                continue
            key = f"day:{d}"
            base = kept.get(key) or {"key": key, "label": _day_name(mine[0]["start"]), "games": [], "day": True,
                                     **({} if _waits_for_inactives(sp) else {"inactives": False})}
            others = [e for e in entries if not e.get("day") and e.get("posted_at")]
            new, note = later_tickets(sp, mine, base, others, result, starts, now, memo, books)
            still = [_label(x) for s in mine for x in s["games"] if not x.get("tipped") and not x.get("kept")]
            if new:
                _say_starts([new], starts, now)
                base = dict(base, **{k: list(base.get(k) or []) + (new.get(k) or []) for k in KINDS},
                            games=list(dict.fromkeys(list(base["games"]) + still)), posted_at=base.get("posted_at")
                            or now.strftime("%Y-%m-%dT%H:%M:%SZ"))
                kept[key] = base
                later += sum(len(v) for v in new.values())
                made += 1
            e = as_now(base) if base.get("posted_at") else dict(base, games=still)
            if note and all(_is_begun(t, starts, now) for k in KINDS for t in e.get(k) or []):
                e["next_note" if e.get("posted_at") else "post_note"] = note
            if e.get("posted_at") or e.get("post_note"):
                entries = [x for x in entries if x.get("key") != key] + [e]
        # The day's tickets first, then each window by its start, as they post.
        entries.sort(key=lambda e: (0 if e.get("day") else 1, str(e.get("key") or "")))
        # When each ticket's first game starts, before the posted ones are kept with it (24 December 2026).
        begun = _say_starts(entries, starts, now)
        if made and path:
            write_kept(path, kept, now)
        # Each slot as a report draws it (`section`), for the Report Picks page's SGPX tab, in its league's words
        # (the pages name a scorer ticket by ``scorer``).
        for e in entries:
            e["sport"], e["scorer"] = sp, scorer_word(sp)
            sec = section([e])
            if sec:
                e["blocks"] = sec["blocks"]
        result[KEY] = {"sport": sp, "slots": entries, "note": NOTE, "early_words": early_words(sp)}
        n = {k: sum(len(e.get(k) or []) for e in entries) for k in KINDS}
        return (f"SGPX parlays: {n['props']} three-leg and {n['props2']} two-leg player-prop, {n['tds']} three-leg "
                f"and {n['tds2']} two-leg {scorer_word(sp)} ticket(s) across "
                f"{sum(1 for e in entries if e.get('posted') and not e.get('day'))} kickoff slot(s)"
                + (" and the day" if any(e.get("posted") and e.get("day") for e in entries) else "")
                + (f", {made} posted now" if made else "")
                + (f", {later} of them new from the later games" if later else "")
                + (f", {begun} with a game under way (no bet offered)" if begun else "")
                + (f", {sum(1 for e in entries if e.get('post_note'))} waiting" if any(e.get('post_note')
                                                                                      for e in entries) else ""))
    except Exception as exc:                                 # noqa: BLE001
        result[KEY] = {"sport": sp, "slots": [], "note": f"the SGPX parlays did not build: {exc}"}
        return f"⚠️  SGPX parlays skipped ({type(exc).__name__}: {exc})"
    finally:
        # The held games' legs are this build's working state (gameparlays.HELD_KEY), never the board's.
        from .gameparlays import HELD_KEY
        result.pop(HELD_KEY, None)


def card(t: dict, n: int, kind: str, day: bool = False, sport: str = "nfl") -> dict:
    """One SGPX ticket as a report and the Report Picks page draw it, the way a game's own parlay card reads
    (gameparlays.card): its name (a day ticket's, ``day``), its chance and prices, the one book that has every
    leg, and each leg in words with its game."""
    from .gameparlays import _odds_words, pick_words
    joint = float(t.get("joint") or 0)
    price = f"{joint:.0%} by our numbers · fair {t.get('fair_words')} · take it at {t.get('take_words')} or better"
    if t.get("naive_words"):
        price += f" · the legs' own prices multiplied pay {t['naive_words']}"
    legs = [{"pick": pick_words(leg), "game": leg.get("sgpx_game") or "", "player": leg.get("player"),
             **({"early": leg.get("sgpx_early_words") or EARLY_WORDS["nfl"]} if leg.get("sgpx_early") else {}),
             "team": leg.get("team"),
             "price": " ".join(x for x in (_odds_words(leg.get("odds")), leg.get("book") or "") if x),
             "chance": round(float(leg.get("p") or 0), 4), "why": list(leg.get("why") or []),
             **({"headshot": leg["headshot"]} if leg.get("headshot") else {})}
            for leg in t.get("legs") or []]
    ob = t.get("one_book") or {}
    return {"title": f"{title_of(kind, day, sport)} {n}", "price_line": price,
            "legs": legs,
            **({"one_book": ob["words"]} if ob.get("words") else {}), **({"one_book_gone": True} if ob.get("gone") else {}),
            **({"mains": t["mains"]} if t.get("mains") else {}),
            **{k: t[k] for k in ("starts_at", "leaves_at") if t.get(k)},
            "games": list(t.get("games") or []), "links": list(t.get("links") or []),
            "caveats": list(t.get("caveats") or []), "joint": joint, "fair": t.get("fair"),
            "take": t.get("take"), "take_dec": t.get("take_dec"), "bet_legs": list(t.get("legs") or [])}


def for_game(result: dict, game: str) -> list:
    """Every entry of ``result["sgpx"]`` a game ("AWAY@HOME") is in: its day's, then its window's."""
    sg = result.get(KEY) if isinstance(result.get(KEY), dict) else {}
    return [e for e in sg.get("slots") or [] if isinstance(e, dict) and game in (e.get("games") or [])]


def _entry_blocks(entry: dict) -> list:
    """One entry's blocks: when it posts, or its tickets of each kind under a line that says whose they are, a ticket
    whose games have all started left out (``over``)."""
    day = bool(entry.get("day"))
    sport = str(entry.get("sport") or "nfl")
    if entry.get("post_note"):
        return [{"type": "p", "text": entry["post_note"] + "."}]
    blocks = []
    left = [t for kind in KINDS for t in entry.get(kind) or [] if not t.get("over")]
    for kind in KINDS:
        # The ones still to bet first, each under the number it went up with.
        cards = [card(t, i, kind, day, sport) for i, t in sorted(
            enumerate(entry.get(kind) or [], 1), key=lambda x: bool(x[1].get("begun"))) if not t.get("over")]
        if cards:
            blocks += [{"type": "h", "text": (f"{entry.get('label')}'s games: " if day else "") + head_of(kind, sport)},
                       {"type": "parlays", "kind": "sgpx", "items": cards}]
    if not blocks:
        return [{"type": "p", "text": entry["next_note"] + "."}] if entry.get("next_note") else []
    # The games by name while they fit on a line; a college Saturday's dozens by their count (step ACO).
    gs = list(entry.get("games") or [])
    others = ", ".join(_said(g) for g in gs) if len(gs) <= LEAD_GAMES else f"{len(gs)} games"
    lead = (f"Our strongest picks across {entry.get('label')}'s kickoff windows ({others}), combined; posted "
            f"with the first of them, so a later game's legs were "
            + ("picked before its inactives were out." if entry.get("inactives", True)
               else "picked before that game posted its own.")
            if day else f"Our strongest picks from the games kicking off at {entry.get('label')} ({others}), "
                        f"combined across games.")
    # The day's tickets posted since its first games started, from the ones still to start (24 December 2026).
    if day and all(t.get("later") for t in [t for t in left if not t.get("begun")] or left):
        lead = (f"Our strongest picks from {entry.get('label')}'s games still to start, combined; posted as the "
                f"earlier games began, from the picks each game's own report had posted. A leg picked before its "
                f"game posted says so.")
    elif day and any(t.get("later") for t in left):
        lead += " The higher-numbered ones went up later, from the games still to start as the first ones began."
    # A game still waiting on its reports at the last call is not in the window's tickets (step AIU).
    out = list(entry.get("left_out") or [])
    if out and not day:
        named = ", ".join(_said(g) for g in out)
        lead += (f" {named} had not posted {'its' if len(out) == 1 else 'their'} own picks by "
                 f"{LAST_CALL_MIN} minutes before the first kickoff, so {'it is' if len(out) == 1 else 'they are'} "
                 f"not in these.")
    # Every one left has a game under way: when the next set posts, after them.
    nxt = [{"type": "p", "text": entry["next_note"] + "."}] if entry.get("next_note") else []
    return [{"type": "p", "text": lead}] + blocks + nxt


def section(entries) -> dict | None:
    """A game report's "SGPX parlays" section: each entry it is in (`for_game`), the day's first, each with its
    posted tickets or when they post. None for a game in none."""
    if isinstance(entries, dict):
        entries = [entries]
    blocks = []
    for e in entries or []:
        if isinstance(e, dict):
            blocks += _entry_blocks(e)
    if not blocks:
        return None
    if any(b.get("type") == "parlays" for b in blocks):
        blocks.append({"type": "note", "text": NOTE})
    return {"key": KEY, "title": "SGPX parlays", "blocks": blocks}
