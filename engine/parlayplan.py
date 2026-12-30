"""HOW MANY PARLAYS A GAME AND A DAY POST, AND WHICH ONES STAY OFF (28 December 2026).

The owner, 28 December: "The parlays have been struggling ... we've collected enough data to where we can start
learning from our own mistakes and figure out what works, what doesn't ... we want to make sure everything is being
done correctly and we're not putting out too many picks or parlays every day".

Read on every parlay the reports and SGPX posted and settled, 16 November to 27 December 2026: 6,693 of them on 42 days,
159 a day and up to 446. At the legs' own book prices multiplied (what the same legs pay as a straight parlay) they
lost 432 units (6,674 graded, the three grading faults found that day put right), where the Record's own number, at the
price each card says to take, was +695. Each study was chosen on
the days to 8 December and judged on the days after, by one reader, and again by a second who tried to break it. What
held up is a rule here. Units below are at the legs' prices, one unit a ticket.

ALL OF THEM TOGETHER, by the second reader, put through this site's own chooser: 2,222 tickets, 53 a day, at +197 units
where the 6,674 posted lost 432 (+124 to 8 December, +73 after). A book's own same-game price is lower than the legs
multiplied; with 10% off a two-leg ticket and 15% off a three-leg one these about break even (-3 units) where the posted
ones lost 1,035. The Record's own number, at the price each card says to take, goes down with the count (+711 to about
+500). The owner said yes on an earlier count of the same rules: 56 a day, +213, about +568.

EVERY RULE IS A SWITCH, and a rule that changes which tickets post is on only once the owner has said yes to it
(``RULES``: its default is the owner's word, with the day). Any of them can be put back without a deploy, by its own
name: ``sudo ./deploy/setenv.sh QB_LIKELIEST_LEGS off``.

A ticket already posted never changes (engine/gameparlays.hold_posted): a rule speaks for what is built after it.

Standard library only.
"""
from __future__ import annotations

import datetime as dt
import os

#: What a game posts where no rule says otherwise: three of each, every league (the owner, 19 and 20 November 2026).
FULL = {"threes": 3, "twos": 3, "scorers": 3}

#: ONE SCORER PAIR A GAME, NOT THREE. A game's first pair (its strongest scorers) hit about what its price needed: 472
#: of them at -17.1 units, hockey +4.7, the NFL +10.4, college -32.2. Its second and third are built from what is
#: left: 871 at -251.3 units, down in both halves (-127.8 to 8 December, -123.5 after), and more than half of all the
#: parlays lost. A pair picked at random in the first one's place does worse 97 times in 100.
#: FEWER TWO- AND THREE-LEG PARLAYS. A game's second and third ticket win no more often than its first: the order they
#: are chosen in sorts nothing (first a game: 765 two-leg tickets at -13.7 units, all three 2,111 at -96.1), so they
#: add risk on the same few legs and nothing else. Hockey's second and third three-leg ones looked like the exception
#: (+52.9 units at the legs' prices) until a same-game price was counted: with 15% off a three-leg ticket they were
#: -36 to 8 December and +1 after, so hockey posts one too.
FEWER = {"threes": {"": 1}, "twos": {"": 1}}

#: THE OWNER'S WORD, 28 December 2026, asked each rule by number with what it did on the record: "Yes to everything if
#: it makes shit better". Each was read again on the record before it went on.
YES = True
#: AND THREE OF EACH AGAIN, the same evening, on a report posted with one of each: "there should always be 3 2leg td
#: parlays and 3 3leg td parlays and 3 3leg player prop parlays and 3 2leg player prop parlays in the game reports
#: like we talked about". So the rules that posted fewer of a report's own parlays are off: one pair, one of each size,
#: and none of college's touchdown parlays in the bowls. What they measured stands above and below, for the next time
#: it is asked. The rules that choose WHICH legs a parlay rides stay on.
THREE_OF_EACH = False

RULES = {
    # key: (the switch, on unless it says otherwise, what it does)
    "one_pair": ("QB_ONE_PAIR", THREE_OF_EACH, "one scorer pair a game"),
    "fewer": ("QB_FEWER_PARLAYS", THREE_OF_EACH, "one two-leg and one three-leg parlay a game"),
    #: THE DAY-LONG TOUCHDOWN SGPX. Scorers from windows hours apart: 119 tickets at -62.6 units, 18 won, down in both
    #: leagues that make them (the NFL -32.7 of 55, college -29.9 of 64) and in both halves. A window's own touchdown
    #: tickets are left as they are (142 at +9.9).
    "no_day_td": ("QB_NO_DAY_TD", YES, "no touchdown parlay across a whole day's windows"),
    #: COLLEGE TOUCHDOWN PARLAYS IN THE BOWLS. From the end of the regular season players sit out bowls and roles
    #: change hands: since 12 December 95 college touchdown tickets, 10 won, -56.9 units. The whole season's 435 lost
    #: 111, which is all of what college's parlays lost.
    "no_bowl_td": ("QB_NO_BOWL_TD", THREE_OF_EACH, "no college touchdown parlay in the bowls and playoff"),
    #: A LEG OUR OWN BOARD ARGUES WITH. The Edge list had the other side of the same bet that day, or the leg is one
    #: of the matchup shelf's own picks at that number (engine/matchpicks: they are journaled on paper, and lose). 409
    #: two- and three-leg tickets carried one: -108 units. Read by a second reader with its own code: +35 units to 8
    #: December and +36 after, inside the rest of these rules and after a same-game price cut.
    #: EACH PARLAY FROM ITS GAME'S LIKELIEST LEGS (engine/gameparlays.likeliest_first carries what it did on the
    #: record): the report's card gives its seats by more than chance, and the parlays took them in that order.
    "likeliest": ("QB_LIKELIEST_LEGS", YES, "each parlay built from its game's likeliest legs"),
    "no_argued": ("QB_NO_ARGUED_LEGS", YES, "no leg our own Edge pick bets against, or off the matchup shelf"),
    #: EACH LEAGUE'S LINKS AS ITS OWN RECORD MEASURED THEM (engine/gameparlays.fit_link_weight, 29 December 2026): a
    #: passer's yards and his receiver's catches do hit together, and a parlay's chance counts none of it. Played
    #: forward day by day on 777 games' parlays rebuilt under today's rules, it changes 135 of 3,457 two- and three-leg
    #: ones: +203.3 units to +208.9 at the legs' prices (+106.8 to +101.5 to 8 December, +96.6 to +107.4 after; the
    #: change is +5.6, its error 17). A second rebuild, from posted legs alone, changes 82 of 4,213 and gives up 14.8
    #: (error 11). No money in it either way, a slightly truer chance: off until the owner says so.
    "league_links": ("QB_LEAGUE_LINKS", False, "each league's links between legs count as its own record measured them"),
    #: A CEILING ON THE DAY'S SGPX PARLAYS (engine/sgpx.later_tickets, 29 December 2026). As games start, new ones from
    #: the later games take their place, up to three of a kind at a time and with no end to it: one NBA Saturday posted
    #: 18 of a kind. The tenth of a kind and on, 32 parlays on 26 and 27 December, won 8 (25.0% where their prices
    #: needed 40.5%), -13.1 units; the fourth to the ninth, 83 parlays, +4.7. Two days: too few to be sure of.
    "late_cap": ("QB_SGPX_LATE_CAP", False, "at most nine SGPX parlays of a kind a day"),
    #: A CATCH WANTS NO PARTICULAR SCORE (engine/gameparlays.script_need, 29 December 2026). The chooser's rule of thumb
    #: says a receiver needs his side behind, "teams throw when behind", so two sides' receivers pull against each other
    #: and a back's yards go with his own receivers' unders. Ten NFL seasons say otherwise: receivers of a side beaten by
    #: 15 or more pass their usual yards in 31% of games, 40% in all (engine/scriptodds). Football's two- and three-leg
    #: parlays from 16 November to 27 December 2026 rebuilt without it: 36 of 162 games change, 114 parlays go (34 won,
    #: 29.8% where their prices needed 38.5%, -30.3 units at the legs' prices) and 115 come in their place (43 won, 37.4%
    #: of 38.1%, -1.3); all 761 from +9.5 units to +38.5, the change +29.0 with an error of 18, and up in both halves.
    #: Their legs land as often either way (61.5% and 62.1%), so some of that is luck: off until the owner says so.
    "catch_any": ("QB_CATCH_ANY_SCRIPT", False, "a catch is not taken to need his side behind"),
    #: ONE GOAL-SCORER PAIR A HOCKEY GAME (29 December 2026). "Three of each" was said of touchdown parlays, and football
    #: keeps its three whatever this says. Every hockey pair settled from 16 November to 28 December 2026, 282 games: the
    #: first on the card, nearly always the likeliest, won 44 (15.6% where the legs' prices needed 15.3%), +3.7 units; the
    #: second and third, 543 of them, won 51 (9.4% of 13.0%), -169.3 units, and lost in each fortnight (-73.7, -24.3,
    #: -71.2). At the price each card says to take, +86.4 and -49.5. Twenty-two other ways of choosing the second and
    #: third did no better, so what was left is how many. Shown that and asked "Want me to post just one goal-scorer
    #: parlay per hockey game from now on?", the owner, the same evening: "Yes too all".
    "one_goal_pair": ("QB_ONE_GOAL_PAIR", YES, "one goal-scorer pair a hockey game"),
    #: THE SAME PARLAY ONCE (engine/gameparlays.likeliest_first, 29 December 2026). A man's bet at two numbers is one bet
    #: to the lists, and two tickets a number apart were both chosen; the game's own ticket then stood in for each, so a
    #: card could show one parlay twice, word for word. The real games of 16 November to 28 December built again from the
    #: record's own picks: 7 lists of 183 college games (1 basketball, 6 football), none in 656 NBA, NFL and NHL games.
    #: On, each has a different parlay in the second place and no game has fewer. The owner's word of 28 December asks for
    #: it: "there should always be 3", and one parlay shown twice is not two.
    "same_once": ("QB_SAME_PARLAY_ONCE", YES, "a game never shows the same parlay twice"),
}


def on(key: str) -> bool:
    """Is a rule in force: its switch where the box sets one, else the owner's word (``RULES``)."""
    env, default, _words = RULES[key]
    word = os.environ.get(env, "").strip().lower()
    if word in ("on", "1", "yes", "true"):
        return True
    if word in ("off", "0", "no", "false"):
        return False
    return default


def in_force() -> list:
    """The rules in force, in words, for the build's log and the board's counts."""
    return [words for key, (_env, _default, words) in RULES.items() if on(key)]


def places(kind: str, sport: str = "") -> int:
    """How many of a kind ("threes", "twos", "scorers") a game of this league posts, and fills up to."""
    if kind == "scorers":
        hockey = str(sport or "").lower() == "nhl"
        return 1 if on("one_pair") or (hockey and on("one_goal_pair")) else FULL[kind]
    if kind in FEWER and on("fewer"):
        by = FEWER[kind]
        return by.get(str(sport or "").lower(), by[""])
    return FULL.get(kind, 0)


def in_the_bowls(date) -> bool:
    """Is a college football game a bowl or a playoff game, by its day: from 10 December (the conference title games
    are the first Saturday of December) to the end of January."""
    try:
        d = dt.date.fromisoformat(str(date or "")[:10])
    except ValueError:
        return False
    return (d.month == 12 and d.day >= 10) or d.month == 1


def scorers_off(sport: str, date) -> bool:
    """Does a game post no scorer parlay at all, by the day it is played (``no_bowl_td``)?"""
    return str(sport or "").lower() == "cfb" and on("no_bowl_td") and in_the_bowls(date)


#: Said where a college bowl's touchdown parlays would be.
BOWL_NOTE = ("No touchdown parlays in the bowls: players sit these games out and roles change hands, and this "
             "season's have hit 10 of 95 since the regular season ended")


def day_kinds(kinds, sport: str = "") -> tuple:
    """The kinds of SGPX a whole day posts (engine/sgpx.KINDS), the touchdown ones left out by ``no_day_td``. Hockey's
    goal scorers are not touchdowns: no hockey day has made one that settled, so nothing is said of them."""
    if on("no_day_td") and str(sport or "").lower() in ("nfl", "cfb"):
        return tuple(k for k in kinds if not str(k).startswith("tds"))
    return tuple(kinds)
