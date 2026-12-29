"""Each game's parlays: its two strongest picks together, two or three 3-leg parlays and three
2-leg touchdown parlays (2026-11-14; the two-leg tickets and the tickets' own bar, 2026-11-18;
two three-leg tickets on every game at least, 2026-11-19, THREELEG1).

Ethan, 2026-11-14, of the research reports they write for themselves ("Nabers 5+
receptions (max -250) + Skattebo 12+ rush attempts (max -200) + Daniels 25+
rush yds (max -250). Modeled joint hit rate is ~32-33% with mildly positive
correlation, so the fair price is ≈ +205. Bet only at +210 or better"):
"we need to make 3-leg or 2-leg same game parlays. Like, we do the parlay
things, but we throw like 8 legs in it and it's unrealistic ... We need to
be making 2-leg touchdown parlays for each games as well ... making sure no
legs have conflicts and backups". Then: "for each game, when it comes to
every sport, I want you to make 4 3-leg parlays ... do the same shit that
the report's doing. I want to make 4 3-leg parlays and 3 2-leg touchdown
parlays for each game."

WHAT HIS REPORTS DO, AND SO WHAT THIS DOES, game by game:

THE LEGS ARE THE REPORT'S OWN PICKS (GPLEGS1, 2026-11-17; `from_report`).
A game's three-leg tickets are rebuilt inside its report from the picks the
report shows and no other leg (Ethan: "how are we hitting so many picks
without winning any parlays, but we're still using those picks?"), each leg
the board's own number for that pick: the board's priced picks (the game's
Most Likely picks, its Edge picks, and every other prop it priced at a named
book: engine/twoleg's legs and `priced_legs`, each a real price, none
started, none held) narrowed to the report's, at LEG_FLOOR or better
(their reports' bar: "they sit under the 65% hit-rate floor, so they don't
qualify for the parlay"; ours is a little lower, and every leg shows its
own chance). Never a past-the-cap row (Ethan, 09-01: "not a parlay leg"),
never a man the board already dropped for an injury, and never a tackle,
sack or kicking prop (Ethan, 2026-11-14: "i dont wanna use tackle picks or
anything like that. and not kicker points either" — parlays.NO_PARLAY_MARKETS,
refused where every leg is made, twoleg._leg).

NO CONFLICTS. Every pair of legs passes the clash taxonomy
(engine/parlays.relate): no player twice, no quarterback against his own
receiver, no quarterback and a back of one team (they want opposite
scripts), no two teammates on one stat's pie (two unders share a ticket
otherwise: they want the same quiet game, PARLAYWIN1). And no leg that
needs points beside one that needs a quiet game (`script_need`, the
board's own game-script view, js/app.js
scriptNeed): a quarterback's yards and a touchdown want points. Two legs
that want opposite leads (a back's carries want his team ahead, a
receiver's catches want it chasing) share a ticket the way his own reports
pair them, priced as unrelated and said (OPPOSED_SCRIPT_RHO).
One exception their reports make and the doctrine does not: two teammates'
catches may share a ticket (the doctrine's "possession pie") at their
measured correlation, and the ticket says both need the same passing game.

THE CHANCE. All three legs hit, by the Gaussian copula the parlay screen
uses (parlays.joint_three) with each pair's correlation; beside it the
chance as if the legs were independent.

THE PRICE. A book prices a same-game parlay with its own correlation, which
no feed we buy carries, so a ticket says three things: our fair price
(1 / our chance), the legs' prices multiplied (what independent legs would
pay — a book pays less), and the least a book must pay for the ticket to
be worth it at our chance (TAKE_EDGE over fair: "bet only at +210 or
better").

THREE A GAME, THREE IDEAS. The likeliest first; each next one shares at most
MAX_SHARED leg with every ticket before it.

A BAR EVERY TICKET CLEARS (GPWIN1, 2026-11-18; `tickets_of`). Three picks
have to all hit: at the 68% the NBA's report picks hit, three together come in
about three times in ten, and a night's picks at 4 of 5 still lose every
ticket holding the one miss. A three-leg ticket is posted ahead of the fill
only when our own chance for it clears THREE_FLOOR. GPWIN1 also led each game
with its two strongest picks as a two-leg ticket (source `game_two`); Ethan
asked for three three-leg parlays and three scorer pairs a game and no others
on 20 November (ZR), and the two-leg tickets were retired (`retired`) — then,
the same day, brought back for basketball alone, three a game in its pairs'
place (ZT, TWO_SPORTS), its books posting no anytime scorer.

BOTH SIDES OF THE GAME (2026-11-16). A ticket whose legs are all one club's
is taken only when it is clearly the stronger read than the best two-club
ticket that could take its place, and no more than ONE_SIDED_MAX of a
game's tickets are one club's while a two-club ticket is there. A game whose
other club has nothing good enough posts what it has, and every one-club
ticket says why it is one club's (`choose`).

BACKUPS AND CAVEATS. Each leg names the next-best leg that fits the other
two ("if Skattebo sits, Likely 4+ catches"); a ticket says what script it
needs and how likely the lines make it, and flags a leg listed
questionable.

THE TOUCHDOWN PAIRS. Two scorers from one game, from every quoted scorer
the touchdown model priced (`td_field`, engine/pipeline; college's own),
each at SCORER_FLOOR or better: one from each side (a shootout lifts both) or
two from one side (they share its touchdowns, priced at the measured
negative link). In football the scorers are chosen and the pairs ranked on
our research (`research`: the matchup, his usage, the breakout and
good-matchup reads, the game script), never on the prices alone (Ethan,
2026-11-14). Hockey's analog is two goal scorers; basketball has no
scorer market, and its games say so.

TRACKED, NEVER STAKED. The record (engine/twoleg's study): same-game pairs
lost 9.5% over 213 while two-game pairs made 11.1%; the books' same-game
cut has cost more than the link between two of our picks has paid. So every
ticket here is journaled and graded (engine/parlayledger, sources
`game_three` and `game_td`) with a stake of nothing until its own record
clears the parlay probation, and the card says so.

Standard library only. Never raises out of ``attach``.
"""
from __future__ import annotations

import datetime as dt
import itertools
import os
import re

from .mlb import unrelated as _mlb_mixed
from .nba import wider as _nba_wider

#: The leagues this runs for: every board with player props.
SPORTS = ("nfl", "cfb", "nba", "cbb", "wnba", "nhl", "mlb")
#: THREE THREE-LEG PLAYER-PROP PARLAYS AND THREE TWO-LEG SCORER PARLAYS A GAME
#: (ZR, 2026-11-20). Ethan: "i want 3 3 leg player prop parlays and 3 2 leg td
#: prop parlays", and "We should be making the 3 best parlays possible with the
#: data we have including the game report with the best possible props we
#: have". A game posts three of each wherever its props can make them: the
#: report's own picks first, then its game's best props (`tickets_of`, the
#: scorer pairs' fill in `build_game`), each leg the report did not pick named
#: on its card. Beside them every game posts three two-leg player-prop
#: tickets (TWO_SPORTS: basketball since ZT, every league since 20 November).
THREE_PER_GAME = 3
THREE_MIN = 3
SCORER_PER_GAME = 3
#: THREE TWO-LEG PLAYER-PROP PARLAYS A GAME, EVERY LEAGUE (2026-11-20). Every
#: league's games posted them from 18 November (GPWIN1); ZR stopped them on
#: the 20th for three three-leg tickets and three scorer pairs, and ZT brought
#: basketball's back the same day (Ethan: "do 2-leg nba parlays"), its books
#: posting no anytime scorer. That evening, on what they did there:
#: "we should be doing two-leg player prop parlays for our game reports,
#: because I was looking at NBA and I see the two-leg NBA parlays win a lot
#: ... NBA game reports, college football game reports, NFL game reports, all
#: other game reports, and dial those in as well, just as you're doing for the
#: three-leg ones. So we want 3 two-leg parlays for each game report as well."
#: Started sets on the record that day: the NBA's two-leg tickets 12 of 16
#: against its three-leg 6 of 27, hockey's two-leg 14 of 20 before ZR stopped
#: them. Their own instructions say the same (v3.1 §1: "2-leg parlays by
#: default"). Built like the three-leg ones (`tickets_of` ``size=2``): the
#: report's own picks first, the same fill, the posted ones kept. Football and
#: hockey keep their scorer pairs beside them.
TWO_SPORTS = SPORTS
TWO_PER_GAME = 3
TWO_MIN = 3
#: Two picks at 63%, as THREE_FLOOR is three of them.
TWO_FLOOR = 0.40
#: The longer two-leg ticket's floor when it fills: two legs at 55%.
TWO_LONG_FLOOR = 0.30


def retired(kind: str, sport: str) -> bool:
    """A kind of ticket a league no longer builds (engine/parlayledger leaves
    it off the league's record; the journal keeps every one): the two-leg
    player-prop tickets outside TWO_SPORTS. That was every league but
    basketball for a day (ZR); since they came back everywhere it is none, and
    the tickets football and hockey posted before ZR count on their record
    again."""
    return kind == "two" and str(sport or "").lower() not in TWO_SPORTS
#: The least chance a three-leg ticket must have by our own numbers to be
#: posted ahead of the fill: three picks at 63%. Under it a ticket is one we
#: expect to lose three times in four. It was 30% while a ticket's chance
#: carried the legs' link (`link_weight`, PARLAYWIN1): the same legs, said
#: without it.
THREE_FLOOR = 0.25
#: The least chance a 3-leg ticket's leg may have.
LEG_FLOOR = 0.60
#: The least chance a leg may have when it fills a game up to THREE_MIN, under
#: LEG_FLOOR (THREELEG2, 2026-11-19): the first builds after THREELEG1 left
#: games short (the NHL's twelve made 22 tickets, the NBA's four made 3),
#: because a game with three or four props at 60% has no two tickets that fit.
#: A leg under LEG_FLOOR rides only a filling ticket, and its card names it;
#: since PARLAYWIN1 it is one of the report's own picks (`from_report`).
FILL_LEG_FLOOR = 0.50
#: EVERY PICK THE REPORT SHOWS RIDES ITS PARLAYS (RPCOVER1, 7 December 2026; Ethan, of a hockey game: "we offer 6
#: picks or whatever in the game report ... but then we only use like 3 of them in the game report parlays so that
#: doesn't make much sense"). A report's picks made its tickets only from LEG_FLOOR up, so a card of six whose
#: last three were priced at 50-60% posted three two-leg tickets of its first three picks (A+B, A+C, B+C) and filled
#: the rest from props it never showed. Its picks from REPORT_LEG_FLOOR are its legs (the NBA's and NHL's Most Likely
#: picks priced at 45-60% hit 63% and 61% on the record: PARLAYWIN1), each ticket still to its own bar (THREE_FLOOR,
#: TWO_FLOOR), and the tickets are chosen to spread over them (`_choose` ``cover``): while one of the report's picks
#: rides no ticket, the likeliest fitting ticket that puts it on comes first. Off with QB_REPORT_COVER=off.
REPORT_COVER = __import__("os").environ.get("QB_REPORT_COVER", "on").strip().lower() not in ("off", "0", "no", "false")
REPORT_LEG_FLOOR = FILL_LEG_FLOOR if REPORT_COVER else LEG_FLOOR
#: THE FILL'S ONE PROP FROM OUTSIDE THE REPORT (PARLAYWIN1, 2026-11-19). A prop
#: the report did not pick may fill a game's tickets at this chance or better,
#: and no ticket carries more than FILL_OUTSIDE_MAX of them: the tickets that
#: lost on the record carried two or three (16 November's NBA: "PP-", "-P-",
#: "--P"), and with none the NFL's Thursday game and college football's made
#: no three-leg ticket at all, their picks making no three that fit.
FILL_OTHER_FLOOR = 0.55
FILL_OUTSIDE_MAX = 1
#: The least chance by our numbers a ticket may have when it fills a game up to
#: THREE_MIN (`tickets_of`): a longer ticket, said so on its card, one we
#: expect to hit about one time in seven. Step YP lowered it to 12.5% (three
#: legs at FILL_LEG_FLOOR) for the NHL's two short games and college
#: basketball's one; the heartbeat then said what stopped them (conflicts: no
#: three of their props fit together at any chance), so the lower floor only
#: let longer tickets in, and it is 15% again (PARLAYWIN1).
LONG_FLOOR = 0.15
#: LONG_FLOOR as the notes say it ("15%").
LONG_WORDS = f"{LONG_FLOOR * 100:g}%"
#: The least chance a scorer leg may have, by league.
SCORER_FLOOR = {"nfl": 0.25, "cfb": 0.30, "nhl": 0.25}
#: THREE SCORER PAIRS A GAME (ZR, 2026-11-20; Ethan: "3 2 leg td prop
#: parlays"). A game whose research makes fewer than SCORER_PER_GAME pairs
#: fills them with its next scorers (`stand_ins`): in football a scorer with a
#: red-zone role and a weaker research case, then one under SCORER_FLOOR down
#: to this; in hockey one under SCORER_FLOOR down to this. A pair takes as few
#: of them as it can, and each is named on its card. Never a player the
#: matchup read says to avoid, or a football scorer with no red-zone role.
SCORER_FILL_FLOOR = {"nfl": 0.20, "cfb": 0.22, "nhl": 0.18}
#: How many legs of a game are tried (the likeliest), and scorers.
MAX_POOL, MAX_SCORERS = 14, 8
#: A ticket's least price is this much over our fair price: the edge a
#: ticket must leave at the book's price to be worth taking.
TAKE_EDGE = 0.05
#: Each next ticket of a game shares at most this many legs with every
#: ticket before it — and when that leaves fewer than a game's three, a
#: second pass lets a ticket differ from the others by one leg.
MAX_SHARED = 1
#: No leg rides on more than this many of a game's tickets.
MAX_USES = 2
#: ALWAYS THREE OF EACH (the owner, the evening of 28 December 2026: "there should always be 3 2leg td parlays and 3
#: 3leg td parlays and 3 3leg player prop parlays and 3 2leg player prop parlays in the game reports"). On Sunday the
#: 27th, 7 of the NFL's 15 games posted fewer than three three-leg parlays: 5 whose legs made no other one with each on
#: MAX_USES at most, 2 with fewer than three legs. So a game still short after every other fill takes a last step
#: (`tickets_of`): its other priced props from FILL_LEG_FLOOR, then a leg on a third of its parlays (LAST_USES; one
#: more in the NBA's cap too), then a longer ticket (LAST_FLOOR: every leg at FILL_LEG_FLOOR). Each such leg is named
#: on its card, and the ticket is journaled apart (``fill`` "last"), so the record says how they do. Never a leg a
#: rule keeps off every parlay (`legs_for`): a game with too few of the rest still posts fewer, and says why.
#: Off without a deploy: ``sudo ./deploy/setenv.sh QB_ALWAYS_THREE off``.
LAST_USES = 3
LAST_FLOOR = {3: 0.12, 2: 0.24}
LAST_POOL = 18
ALWAYS_ENV = "QB_ALWAYS_THREE"


def always_three_on() -> bool:
    """Whether a game still short takes the last step to three of each (QB_ALWAYS_THREE=off turns it off)."""
    return os.environ.get(ALWAYS_ENV, "on").strip().lower() not in ("off", "0", "no", "false")
#: ONE NBA LEG, AT MOST TWO OF A GAME'S PARLAYS (step ABG, 22 November 2026; Ethan's answer to
#: decision 18: "Yes limit it"). MAX_USES holds a leg to two tickets of each list, so one NBA leg could
#: ride four of a game's six parlays, two three-leg and two two-leg. On the NBA's tickets graded at their
#: start (17 to 21 November), 8 legs rode four tickets each; 4 of those 8 lost and took 16 tickets with
#: them, and 53 of the 64 tickets lost had a losing leg on another ticket too. A cap leaves how often a
#: ticket hits as it was and stops one miss sinking most of a game's parlays: in GAME_CAP_SPORTS a leg
#: (its player, market and side) rides at most GAME_CAP_USES of the game's three-leg and two-leg tickets
#: together. The three-leg tickets are chosen first, as before, and the two-leg ones around them
#: (`tickets_of` ``prior_uses``); a posted game's gaps are filled to the same cap (`hold_posted`), and
#: what it posted stands. Off without a deploy: ``sudo ./deploy/setenv.sh QB_GAME_LEG_CAP off``.
GAME_CAP_SPORTS = ("nba",)
GAME_CAP_USES = 2
GAME_CAP_ENV = "QB_GAME_LEG_CAP"
#: The lists the cap counts across, in the order they are chosen.
GAME_CAP_LISTS = ("threes", "twos")
#: PAST THE CAP, ONLY FOR A PLACE NOTHING ELSE FILLS (29 December 2026; "there should always be 3"). A game's three
#: three-leg tickets take nine rides, and with five or six legs to its name the cap's last step (three of the six) can
#: leave no room for its third two-leg one: 10 of 281 NBA games since 16 November, chosen without engine/nba/wider. So
#: after every other step a leg rides four of the six, then five, then as many as it takes: the fewest that fill the
#: place. The report says above its parlays which leg is on the most of them and what its miss costs.
PAST_CAP = (1, 2, 3)


def game_cap_on(sport) -> bool:
    """Whether a league's legs are capped across a game's lists (GAME_CAP_SPORTS; QB_GAME_LEG_CAP=off)."""
    if os.environ.get(GAME_CAP_ENV, "on").strip().lower() in ("off", "0", "no", "false"):
        return False
    return str(sport or "").lower() in GAME_CAP_SPORTS


def _cap_key(l: dict) -> tuple:
    """A leg as the cap counts it: its player, market and side (a line the books move is the same leg)."""
    return (str(l.get("player") or ""), str(l.get("market") or ""), str(l.get("side") or "").upper())


def game_uses(*lists) -> dict:
    """How many of the given tickets each leg rides (`_cap_key`)."""
    out: dict = {}
    for ts in lists:
        for t in ts or []:
            if not isinstance(t, dict):
                continue
            for k in {_cap_key(l) for l in t.get("legs") or [] if isinstance(l, dict)}:
                out[k] = out.get(k, 0) + 1
    return out
#: BOTH SIDES OF THE GAME (Ethan, 2026-11-16, of the 49ers' game: "a lot of
#: these parlays we are making are very one sided as in a lot of picks for
#: both td and player props are for one team only and we need too fix that.
#: I understand if all the data points too one side so that's fine but we
#: just need to make sure"). Ranked on the chance alone, a game's likeliest
#: legs are usually one club's busiest players, and "built to win together"
#: (`choose`) keeps the next tickets on the same script, so a game's four
#: tickets could all be one club's when the other's were a point or two
#: behind. A one-club ticket is now taken only when it is SIDE_EDGE likelier
#: than the best two-club ticket that fits in its place (a scorer pair ranked
#: on its research: SIDE_RESEARCH more research points), and at most
#: ONE_SIDED_MAX of a game's tickets are one club's while a two-club ticket
#: fits. When none fits, the other club has nothing good enough here, and
#: the game posts what it has; each one-club ticket says which it was.
SIDE_EDGE = 0.04
SIDE_RESEARCH = 3
ONE_SIDED_MAX = 1
#: THE BAR, SET BY THE RECORD (Ethan, 2026-11-16, asked whether 4 points and 3
#: research points was the right bar: "idk whatever is best"). What is best is
#: what the record shows, so the record sets it: `fit_side_bar`, after each
#: settle pass (engine/maintenance), splits every settled game parlay into
#: one-club and two-club tickets by its legs' teams and compares how each hit
#: against the chance it was posted at. One-club tickets hitting below their
#: posted chance more than two-club ones do need a bigger edge to be taken;
#: hitting above it, a smaller one. The comparison is shrunk toward "no
#: difference" by SIDE_PRIOR_N tickets, it waits for SIDE_MIN_N of each kind
#: to settle (until then the bar is SIDE_EDGE and SIDE_RESEARCH), and the bar
#: never leaves SIDE_EDGE_RANGE / SIDE_RESEARCH_RANGE. ONE_SIDED_MAX stays.
SIDE_MIN_N = 30
SIDE_PRIOR_N = 60
SIDE_EDGE_RANGE = (0.02, 0.10)
SIDE_RESEARCH_RANGE = (2, 6)
SIDE_BAR_FILE = "side_bar.json"

#: THE LINK BETWEEN A TICKET'S LEGS, AS THE RECORD MEASURED IT (PARLAYWIN1,
#: 2026-11-19; Ethan: "if the three-leg parlays aren't working and aren't
#: making money, then we're not making good selections ... make those better").
#: A pair of legs we read as moving together (`pair_link`: one passing game
#: feeds both, a fast game lifts both) raised the ticket's chance. The record
#: of every ticket graded (parlayledger.calibration, 19 November) says they do
#: not: the 1,321 tickets priced with a positive link hit 382, against 443 the
#: link said and 407 the legs alone said, so the link took our number further
#: from the truth (z -3.7 with it, -1.5 without). A ticket's chance counts a
#: positive link at this weight: 0 until the record shows the legs we link hit
#: together more often than unrelated legs would (`fit_link_weight`, nightly).
#: A link that pulls the legs apart (opposite scripts) is always counted.
LINK_FILE = "gameparlays_link.json"
LINK_WEIGHT_DEFAULT = 0.0
#: EACH LEAGUE'S OWN, READ OFF THE PAIRS OF LEGS (29 December 2026, `fit_link_weight`). The graded parlays of 16
#: November to 27 December, how much of the link we say each league's pairs showed: the NFL .42 of it (576 pairs, error
#: .20; a passer's yards beside his receiver's catches, .50 on 94), college football .74 (528, .54), hockey .35 (3,213,
#: .27), the NBA none (-.27 on 2,870, .28), college basketball none (-1.39 on 258, .91). Only the NFL's was there in both
#: halves (.40, .44; hockey .66 and -.03, college 1.16 and -.29), and goal or touchdown pairs showed none (hockey -.11 on
#: 804, college .02 on 159). A league's weight is what its pairs showed less one error, once LINK_MIN_PAIRS have settled.
#: On links that are nothing that still lifts one 16-18 times in 100, by .02 to .05 on average.
LINK_MIN_PAIRS = 100
#: TWO TEAMMATES ON ONE TICKET, priced at the same-game floor for catches
#: and at none for touchdowns. The doctrine's possession-pie number
#: (parlays.MEASURED, −0.56) is a PARTIAL correlation: two receivers with
#: the team's passing yards held fixed. That is the right number for "which
#: of the two gets the yards" and the wrong one for "do both clear their
#: lines", which rides on the passing game too (raw, the same pairs move
#: +0.70 together). So the ticket is priced on the floor every same-game pair
#: of overs carries, and says both need the same passing game. Two scorers
#: of one team share its touchdowns and rise with them: priced as unrelated.
SAME_TEAM_CATCH_RHO = 0.10
SAME_TEAM_SCORER_RHO = 0.0
#: TWO TOUCHDOWN SCORERS OF ONE NFL TEAM get in each other's way, measured (29 December 2026): on 11,922 pairs of teammates
#: from 2016 to 2026, once each man's own chance follows his team's expected points, both scored less often than two
#: unrelated men would (-.065, se .018): one team's touchdowns are few, and each goes to one man. Two scorers of opposite
#: teams were as good as unrelated (+.014, se .017, on 16,352 pairs) at every game total, so the shared pace every
#: same-game pair of overs carries is not counted for them: the total is already in each man's own chance.
SCORER_RHO = {"nfl": {"same": -0.06, "both": 0.0}}
#: TWO LEGS THAT WANT OPPOSITE LEADS, priced instead of refused (2026-11-14).
#: A back's carries want his team ahead and a receiver's catches want it
#: chasing, so the first cut never put them on one ticket — and so refused
#: the ticket in Ethan's own report this docstring opens with: Nabers 5+
#: receptions with Skattebo 12+ rush attempts (two Giants) and Daniels 25+
#: rushing, "~32-33% with mildly positive correlation ... bet only at +210
#: or better". The rule left the NFL's first board under it with 13
#: three-leg tickets across 13 games, where they asked for four a game. The
#: script pulls the pair apart about as much as the shared pace ties it
#: together (the measured run-game script, +0.36 between a back's carries
#: and his team's lead, against the +0.10 every same-game pair of overs
#: carries), so it is priced as unrelated, never as linked, and the ticket
#: says the scripts pull apart. Not measured as a pair. A leg that needs
#: points beside one that needs a quiet game is still refused.
OPPOSED_SCRIPT_RHO = 0.0
#: A close game, for a ticket whose legs want opposite leads: within one
#: score either way.
CLOSE_GAME = {"nfl": 7.0, "cfb": 7.0}
#: The scoring markets, by league: what a "touchdown parlay" is in each.
SCORER_MARKETS = {"nfl": ("anytime_td",), "cfb": ("anytime_td",), "nhl": ("anytime_goal", "goals")}
#: The journal's books (engine/parlayledger `source`).
#: ("scorers3": a game's three-leg touchdown parlays, TD3 below, which sit after the pairs in the entry's ``scorers``.)
SOURCES = {"three": "game_three", "two": "game_two", "scorers": "game_td", "scorers3": "game_td3"}
#: THREE-LEG TOUCHDOWN PARLAYS, ONLY IN A HIGH-SCORING GAME (27 December 2026). The owner: "we should have 3-leg
#: touchdown parlays posting for the game reports as long as the over-under makes sense ... 56.5 ... would have made
#: sense, but a game that has over-under of like 38.5 doesn't ... figure out what the median is". The NFL's median total
#: is 44.5 (2021-2025 and 2026 to week 17), and it is where they turn. On 2,023 regular-season games, 2019 to 2026, each
#: game's likeliest three scorers under the pairs' rules, every chance from the games before it (nflverse), all scored:
#:     total under 44.5   4.0% (859 games)      44.5 or more   8.0% (1,164)      53.5 or more   13.8% (94)
#: College's is the median of its own stored closing totals (`td3_median`); its hit rate by total is not measured.
#: Off without a deploy: ``sudo ./deploy/setenv.sh QB_TD3 off``.
TD3_TOTAL = {"nfl": 44.5}
TD3_SPORTS = ("nfl", "cfb")
TD3_PER_GAME = 3
TD3_ENV = "QB_TD3"
#: Games a league's median is read from at least; the newest two seasons.
TD3_MEDIAN_GAMES = 300
_TD3_MEDIAN: dict = {}
#: What a league's scorer pair is called on its cards.
SCORER_WORDS = {"nfl": "touchdown", "cfb": "touchdown", "nhl": "goal scorer"}
#: Markets whose rows say their side "Yes" for an over.
_YES = ("YES", "Y")


def td3_median(sport: str, path=None) -> float | None:
    """The median closing total of a league's newest two stored seasons, read once a day; None with too few games."""
    import sqlite3
    from .db import DEFAULT_DB
    where = str(path or DEFAULT_DB)
    key = (sport, where, dt.date.today())
    if key not in _TD3_MEDIAN:
        got = None
        try:
            conn = sqlite3.connect(f"file:{where}?mode=ro", uri=True, timeout=5)
            try:
                rows = [float(r[0]) for r in conn.execute(
                    "SELECT total FROM games WHERE sport=? AND total>0 AND season>="
                    "(SELECT max(season)-1 FROM games WHERE sport=? AND total>0) ORDER BY total", (sport, sport))]
            finally:
                conn.close()
            if len(rows) >= TD3_MEDIAN_GAMES:
                got = rows[len(rows) // 2]
        except sqlite3.Error as exc:
            print(f"  ⚠️ {sport}'s median total not read ({exc}); no three-leg touchdown parlays until it is")
            return None
        _TD3_MEDIAN[key] = got
    return _TD3_MEDIAN[key]


def td3_bar(sport: str) -> float | None:
    """The total a game needs for three-leg touchdown parlays; None where a league has none (or QB_TD3=off)."""
    if sport not in TD3_SPORTS or os.environ.get(TD3_ENV, "on").strip().lower() in ("off", "0", "no", "false"):
        return None
    return TD3_TOTAL.get(sport) or td3_median(sport)


def td3_fits(sport: str, game: dict | None) -> bool:
    """Whether this game's total is high enough for them. A game with no total posts none."""
    try:
        total = float((game or {}).get("total"))
    except (TypeError, ValueError):
        return False
    bar = td3_bar(sport)
    return bar is not None and total >= bar


#: WHAT THE GAME'S TOTAL SAYS ABOVE ITS TOUCHDOWN PARLAYS (29 December 2026). The owner: "the touchdown game report parlays
#: should be based on the game total and ... other data too like we talked about". Each man's chance is (touchdowns.
#: expected_team_tds); this says it where the parlays are: the points and touchdowns the lines expect of each side, and how
#: often scorers have landed together at a total like it. (a total from, two scorers, three scorers) in 100: each game's
#: likeliest scorers paired three ways, on 2,025 regular-season games from 2019 to week 16 of 2026, each man's chance
#: made from the seasons before. Two: 13.2 under 44.5 (842 games), 18.0 to 47 (521), 20.1 above (662). Three: 3.5, 5.5,
#: 6.9. College has no such count here, so it says the points and touchdowns alone.
TD_LAND = {"nfl": ((47.5, 20, 7), (44.5, 18, 6), (0.0, 13, 4))}


def _side_tds(sport: str, points: float) -> float:
    """The touchdowns a side the lines put at ``points`` scores, by the league's own touchdown model."""
    if sport == "nfl":
        from .touchdowns import expected_team_tds
        return expected_team_tds(points)
    from .cfb.tds import CFB_TD_PER_POINT
    return max(0.0, points) * CFB_TD_PER_POINT


def td_outlook(sport: str, game: dict | None) -> dict | None:
    """{"total", "teams": [{"team", "points", "tds"} away then home], "text"} for a football game with a posted total and
    spread, else None; the NFL's also says how often scorers land together there ("land", "land_text")."""
    total, spread = _f((game or {}).get("total")), _f((game or {}).get("spread"))
    home, away = (game or {}).get("home"), (game or {}).get("away")
    if sport not in RESEARCH_SPORTS or not total or total <= 0 or spread is None or not (home and away):
        return None
    sides = []
    for code, points in ((away, (total + spread) / 2.0), (home, (total - spread) / 2.0)):
        points = max(0.0, points)
        sides.append({"team": code, "points": round(points, 1), "tds": round(_side_tds(sport, points), 1)})
    a, h = sides
    text = (f"Over/under {total:g}: the lines expect about {a['points']:g} points from {a['team']} ({a['tds']:g} "
            f"touchdowns) and {h['points']:g} from {h['team']} ({h['tds']:g}).")
    out = {"total": total, "teams": sides, "text": text}
    for low, two, three in TD_LAND.get(sport, ()):
        if total >= low:
            where = f"a total of {low:g} or more" if low else f"a total under {TD_LAND[sport][-2][0]:g}"
            more = f", three of them {three} in 100" if td3_fits(sport, game) else ""
            out["land"] = {"two": two, "three": three if more else None}
            out["land_text"] = (f"In NFL games with {where}, two of the likeliest scorers both got in about {two} "
                                f"times in 100{more} (2019 to 2026).")
            out["text"] += " " + out["land_text"]
            break
    return out


def is_td3(t) -> bool:
    """A three-leg one among a game's scorer tickets."""
    return isinstance(t, dict) and len(t.get("legs") or []) == 3


def scorer_split(tickets) -> tuple[list, list]:
    """A game's ``scorers`` as (pairs, three-leg parlays)."""
    ts = [t for t in tickets or [] if isinstance(t, dict)]
    return [t for t in ts if not is_td3(t)], [t for t in ts if is_td3(t)]


# --- the legs ---------------------------------------------------------------------------
def _norm_side(leg: dict) -> dict:
    """A scorer's "Yes" read as the over the taxonomy expects."""
    if str(leg.get("side") or "").strip().upper() in _YES:
        leg = dict(leg, side="Over")
    return leg


#: Statuses that keep a man off every ticket.
_OUT = ("OUT", "DOUBTFUL", "IR", "SUSPENDED")


def priced_legs(board: dict, sport: str, now=None) -> list[dict]:
    """Every prop the board priced at a named book as a leg, at our own
    chance for its side, inside the Most Likely board's price cap.

    WHY (2026-11-14). The legs were the board's posted picks alone, Most
    Likely and Edge, and the first NFL board built that way, and again with
    the opposite-script pairs allowed (OPPOSED_SCRIPT_RHO), counted 13 and
    then 14 three-leg tickets across 13 games, where Ethan asked for four a
    game: about six posted picks a game clear LEG_FLOOR, and few trios of
    six pass the clash rules. Every other prop on the board carries our
    chance at a real price too (its prop card shows it), and his own
    tickets are built from exactly those: "Nabers 5+ receptions (max -250)
    + Skattebo 12+ rush attempts (max -200)". The Most Likely cap still
    holds (likely.HEAVIEST_PRICE, -250: past it a leg is "not a parlay
    leg", Ethan 09-01), as do the floor, a real book, the injury report and
    a game still to play."""
    from . import twoleg as T
    from .likely import HEAVIEST_PRICE
    from .stakeplan import priced_out
    out = []
    for r in board.get("recommendations") or []:
        if not isinstance(r, dict) or r.get("has_market") is False or r.get("_game_leg"):
            continue
        if str(r.get("book") or "").strip().lower() in ("", "proxy"):
            continue
        if str(r.get("injury_status") or "").strip().upper() in _OUT:
            continue
        try:
            if int(float(r.get("odds"))) < HEAVIEST_PRICE:
                continue                                # past the cap: never a parlay leg
        except (TypeError, ValueError):
            continue
        if priced_out("edge", r.get("odds")):
            continue                                    # the Edge book's long-price limit, as edge_legs
        if not credible_row(r):
            continue                                    # the Edge path's own refusal (`credible_row`)
        leg = T._leg(r, r.get("hit_prob"), "priced")
        if leg and not T._started(leg, now):
            out.append(leg)
    return out


def credible_row(r: dict) -> bool:
    """Would the Edge path stand behind this priced row's number?

    WHY FOOTBALL'S LEGS SAID 68% AND HIT 50% (Ethan, 2026-11-16: "go look
    into why footballs stated chances run 10 to 30 points too high"). On the
    record, 16 Nov: NFL legs hit 49.9% of the time against the 68.4% we
    stated (receptions 34% against 71%), college's 56.2% against 71.2%
    (passing yards 31% against 76%). Yet the Most Likely picks those legs are
    meant to be, in the same 60-75% band, hit what they said (NFL 65.7%
    stated, 65.9% hit, 1,259 picks).

    The difference was this source. Every priced prop joined the leg pool on
    14 November, at its tempered chance, `hit_prob`, which the Edge path pulls
    halfway to the book's fair price (betting.temper_edge). For a main line
    near even money to show 60%, the raw model must say 70% or more against a
    book at about 52%: twenty points apart, where the Edge path's own rule
    (MAX_CREDIBLE_EDGE, ten points) calls the number "a data error, not
    alpha" and refuses the pick. The board kept the row, at its 60-75%, and
    the parlays took it as a leg. Our number beat the line on fewer than half
    of football's props (receptions 47%, college passing yards 42%), so a
    leg twenty points off the market was our error nearly every time.

    The same test the Edge path applies, on the row it applied it to: no
    refusal among its reasons (betting.REFUSAL_REASONS), and the raw read
    within MAX_CREDIBLE_EDGE of the fair price where the row carries both."""
    from .betting import MAX_CREDIBLE_EDGE, REFUSAL_REASONS
    for reason in r.get("reasons") or []:
        if any(str(reason).startswith(x[:40]) for x in REFUSAL_REASONS):
            return False
    raw, fair = r.get("raw_prob"), r.get("fair_prob")
    if raw in (None, "", 0, 0.0) or fair in (None, ""):
        return True
    try:
        return abs(float(raw) - float(fair)) <= MAX_CREDIBLE_EDGE
    except (TypeError, ValueError):
        return False


#: THE BOOK HAS TO AGREE (step AAM, 21 November 2026; Ethan: "dial in the 3-leg
#: parlays ... look at all the data, figure out what we can use to our advantage").
#: In football and the NBA a player-prop leg's chance is the LOWER of ours and the
#: book's own fair chance (`book_capped`), so a leg clears its floor only when the
#: market rates it that likely too, and a ticket's chance is never built on a number
#: the market does not stand behind.
#:
#: WHY, ON THE RECORD (every settled Most Likely pick the public day records hold,
#: read 21 November: the NFL 2,639 from 10 September, the NBA 3,240 from 20
#: October, hockey 2,871 from 6 October, college football from 27 August). Our
#: number ranks a game's legs well in the NBA and hockey, but where it sits far
#: above the market it is our error, not an edge: the NFL's legs we rated 60% or
#: better at prices of -100 to -130 hit 40% (78 legs, where we said 75%), and at
#: -130 to -160 51% (65, where we said 67%); from -160 and shorter they hit close to
#: what we said. Held out by time (the first 70% of days, then the newest 30%), the legs
#: at the 60% floor once both agree:
#:     NFL   62.9% → 66.4% early, 62.0% → 62.9% late; the legs it drops hit 49% and 50%
#:     NBA   66.8% → 69.3% early, 66.3% → 67.1% late; the legs it drops hit 57% and 59%
#:     CFB   61.2% → 65.2% early, 58.6% → 60.6% late; the legs it drops hit 56% and 55%
#: and ranked by the lower number each day's top fifth of NFL legs hit 65.8%
#: against 60.0%. Hockey is left alone: the legs it would drop hit 65% early and
#: 60% late, and its tickets beat their numbers (22 of 43 three-leg tickets where
#: we said 38%). Switch: QB_BOOK_AGREES=off.
BOOK_AGREE_SPORTS = ("nfl", "cfb", "nba")
#: An American price's implied chance with an average two-way hold taken out, for a
#: leg that carries no fair chance of its own (the Most Likely board's own DEVIG).
BOOK_DEVIG = 1.045


def book_agrees_on() -> bool:
    """The rule's switch (QB_BOOK_AGREES=off turns it off)."""
    return os.environ.get("QB_BOOK_AGREES", "on").strip().lower() not in ("off", "0", "no", "false")


def book_tied(sport) -> bool:
    """True where a leg counts at no more than the book's own chance (`book_capped`)."""
    return str(sport or "").lower() in BOOK_AGREE_SPORTS and book_agrees_on()


def book_fair(leg: dict) -> float | None:
    """The book's own fair chance for a leg: its de-vigged chance at its own line
    (``fair_line``, twoleg._fair_line_of) where the leg carries that, else its
    ``fair``; else its price's implied chance with BOOK_DEVIG taken out; None
    when it has none of them. Never raises.

    ITS OWN LINE'S (step AAT, 21 November 2026). A Most Likely pick on a ladder
    rung carries its MAIN line's fair chance as ``fair``, so until this step a
    -250 rung was held to the main line's -110, about 50%: the NFL's board that
    afternoon kept 3 of its reports' 48 picks as legs (19 that morning) and
    posted 5 two-leg and 1 three-leg ticket (34 and 26), and the report cards
    read those picks as far over the book (gamereport._card_doubted). The rule
    was measured on each pick's own price."""
    key = "fair_line" if "fair_line" in leg else "fair"
    try:
        f = float(leg.get(key)) if leg.get(key) not in (None, "") else None
    except (TypeError, ValueError):
        f = None
    if f is not None and 0.0 < f < 1.0:
        return f
    try:
        o = float(leg.get("odds"))
    except (TypeError, ValueError):
        return None
    q = -o / (-o + 100.0) if o <= -100 else 100.0 / (o + 100.0) if o >= 100 else None
    return q / BOOK_DEVIG if q else None


def book_capped(leg: dict, sport: str) -> dict:
    """The leg at the lower of our chance and the book's (BOOK_AGREE_SPORTS): when
    ours is higher the leg's ``p`` is the book's, ours kept as ``p_own``. The leg
    itself otherwise, off the rule's leagues, with the switch off, or when no book
    chance can be read. Never raises."""
    try:
        if str(sport or "").lower() not in BOOK_AGREE_SPORTS or not book_agrees_on():
            return leg
        fair = book_fair(leg)
        p = float(leg.get("p"))
        if fair is None or p <= fair:
            return leg
        # The journal keeps our own number as `p_raw` (parlayledger), so what the record
        # learns (engine/legfit) is learned on ours, never on the book's.
        return {**leg, "p": round(fair, 4), "p_own": round(p, 4),
                **({"p_raw": round(p, 4)} if leg.get("p_raw") is None else {})}
    except (TypeError, ValueError, AttributeError):
        return leg


#: ONE PLAY SETTLES THEM (step AAM). An NBA prop a single play decides is no
#: parlay leg, where one miss loses the ticket: over 1.5 (or 0.5) rebounds, over
#: 0.5 threes, under 0.5 blocks. Their price says 66-68%, ours about the same, and
#: on the record they hit 62% (337 legs rated 60% or better: 65% in the first
#: 60% of days, 58% since) while every other leg we rated as high hit 68% (66%
#: early, 70% since); on the game parlays' own record the NBA's blocks legs hit 10
#: of 20 where we said 72%. Kept as single picks on the board; off every ticket.
#: (market, side, the line at or under which it is one play). Switch:
#: QB_ONE_PLAY_LEGS=off.
ONE_PLAY_LEGS = {"nba": (("reb", "OVER", 1.5), ("fg3m", "OVER", 0.5), ("blk", "UNDER", 0.5))}


def one_play_leg(sport: str, leg: dict) -> bool:
    """True for a leg ONE_PLAY_LEGS keeps off the tickets. Never raises."""
    try:
        if os.environ.get("QB_ONE_PLAY_LEGS", "on").strip().lower() in ("off", "0", "no", "false"):
            return False
        side = str(leg.get("side") or "").upper()
        side = "OVER" if side in ("OVER",) + _YES else "UNDER" if side in ("UNDER", "NO", "N") else side
        line = float(leg.get("line"))
        return any(str(leg.get("market") or "") == m and side == s and line <= cap + 1e-9
                   for m, s, cap in ONE_PLAY_LEGS.get(str(sport or "").lower(), ()))
    except (TypeError, ValueError, AttributeError):
        return False


#: THE RECORD KEEPS IT OFF THE TICKETS, AND BEHIND ON A REPORT'S CARD (14 December 2026; the owner, of the NBA's game
#: reports and parlays: "we do a lot of under assists and under rebounds that are not hitting"). Of every NBA report
#: pick since 15 November, the rebounds-plus-assists unders went 15-26 (37%, -1.51u on 41 picks: the worst market and
#: side the reports post, where their other picks hit 66%); as game parlay legs that market hit 14 of 30 where we said
#: 55%; and on the whole Most Likely book its unders hit 56.5% where we said 57.5% (649, -1.3%). So in the NBA an under
#: on rebounds plus assists rides no ticket (`off_parlays`) and goes behind every other bet on a report's card
#: (gamereport._card_doubted). An assists under alone is kept: those hit 64.7% where we said 59.9% (320, +5.7%), the
#: best side of any NBA market on the book. (market, side). Switch: QB_RECORD_OFF_LEGS=off.
#: …AND AN NBA UNDER ON STEALS (15 December 2026; the owner: "the nba game reports are losing a lot of parlays due too
#: under steal picks. We need to remove those"). On the public record (read 15 December) the steals legs of every NBA
#: ticket kind hit 266 of 411 (64.7%) where we said about 66%, 109 of 173 (63.0%) on the three-leg tickets: the
#: weakest of the frequent NBA legs, where rebounds hit 66.5% and assists 71.1%. As report picks the steals unders went
#: 144-75 (-0.78u), and on the Most Likely book 379-175 (+2.08u at 0.1u a pick): the single stays on the board.
#: …AND THE OTHER WEAK LEGS (15 December 2026; shown the legs that hit furthest under what we said, the owner: "Yes to
#: the weak legs"). Read by ticket kind on the public record (15 December, 03:00Z): the three- and two-leg tickets,
#: made of the reports' own picks (SGPX only combines the legs they posted), hit against what we said, and each side's
#: report picks (the tickets are made of them, so their sides are the legs' sides):
#:   the NFL's passing touchdowns 19 of 37 (51.4%, said 62.0%): unders 7-5 and overs 4-3 as report picks, both off;
#:   college football's rushing yards 48 of 82 (58.5%, said 64.0%; 35 of 60 on SGPX, said 64.9%): the overs (38-20) off;
#:     the rushing unders (11-5, +0.76u on Most Likely) stay;
#:   the NBA's blocks 61 of 98 (62.2%, said 65.5%): unders 47-26 (-0.33u) off, the overs (31-11 on Most Likely, +2.21u)
#:     staying; its threes 58 of 94 (61.7%, said 63.5%): overs 31-18 (-0.24u) off; the unders, 27-18 (-0.32u) as report
#:     picks and 240-131 (+3.07u) on Most Likely, the side that wins on the book as the blocks overs do, stay (the owner
#:     asked for threes on the reports, 14 December, and was told the unders win);
#:   hockey's goals 148 of 214 (69.2%, said 71.0%), every one an under (report picks 67-33, -0.41u), off.
#: NOT OFF, though put to the owner as weak: hockey's shots on goal hit 385 of 594 (64.8%, said 65.7%) on these tickets,
#: and college passing yards 36 of 57 (63.2%, said 64.1%): what we said. The numbers put to the owner (397 of 632, 62.8%,
#: and 58 of 98, 59.2%) took every ticket kind together, and the misses were the SGPX tickets' (shots 12 of 38, passing
#: yards 22 of 41; a leg there can sit on several tickets, so those counts hold fewer legs than they show): watched,
#: not acted on. Hockey's goals were put as 174 of 297 (58.6%, said 61.2%), the goal-scorer tickets' goal overs (26 of
#: 83) mixed in; the unders alone are above, and their gap (1.8 points) is the threes' the owner was shown.
#: Each goes behind the player's other picks on a report's card as well, so a pick that can ride takes his seat.
RECORD_OFF_LEGS = {"nba": (("reb_ast", "UNDER"), ("stl", "UNDER"), ("blk", "UNDER"), ("fg3m", "OVER")),
                   "nhl": (("goals", "UNDER"),),
                   "nfl": (("pass_td", "OVER"), ("pass_td", "UNDER")),
                   "cfb": (("rush_yds", "OVER"),)}

#: …AND A MARKET'S LIKELIEST LEGS WHERE WE RUN HOT THERE (15 December 2026; the owner: "we wanna make sure the game
#: reports and parlays and sgpx are elite and winning and returning positive roi"). The box's own loss-pattern finder
#: (the public record's loss_patterns, 15 December 04:50 ET, over 88,573 graded rows): hockey's shots on goal we put
#: at 70% or more, 435 of them (the board's and Most Likely's singles, the tickets' legs, the reports' picks: 38% of
#: them legs and report picks), hit 61.1% where we said 71.9% (z -5.0). They sit at -235 to -250, where a bet needs
#: about 70% to break even. Taken whole, hockey's shots hit what we say (the Most Likely book's 821 of 1,298, 63.3%
#: where we said 63.2%; the three- and two-leg tickets' shots legs 396 of 613, 64.6% where we said 65.7%, those at
#: 70%+ among them), so the ones under 70% hit better than we say, and those stay. SGPX takes
#: the games' posted legs likeliest first (engine/sgpx), so its hockey tickets took these first: their shots legs
#: graded 13 of 48 since 8 December where we said about 70%, and hockey's SGPX legs as a whole (each once a kind) 146
#: of 229 (63.8%) where we said 70.5% and the books' fair price 66%; hockey's SGPX stood -6.59u over 107 tickets while
#: its three-leg tickets made +102.95u. A leg at or above a market's mark here rides no ticket (three-leg, two-leg or
#: SGPX) and goes behind on a report's card, as RECORD_OFF_LEGS's; the single stays on the board. Not the football
#: markets the finder names at 70%+ (receptions and the yardages, said 76-80%, hit 51-62%): those are the board's
#: singles, 0-15% of them legs, and football's SGPX legs at those chances hit (the NFL's two-leg SGPX passing yards
#: 12 of 12). {league: ((market, lowest chance), ...)}, either side. Switch: QB_RECORD_OFF_LEGS=off, with the rest.
RECORD_OFF_BANDS = {"nhl": (("sog", 0.70),)}


def _leg_chance(leg: dict):
    """A leg's chance as we said it: a ticket leg's ``p``, a board row's ``model_prob``; None where neither reads."""
    for k in ("p", "model_prob"):
        try:
            v = leg.get(k)
            if v is not None:
                return float(v)
        except (TypeError, ValueError):
            continue
    return None


def record_off_leg(sport: str, leg: dict) -> bool:
    """True for a leg RECORD_OFF_LEGS keeps off the tickets, or one at or above its market's mark in
    RECORD_OFF_BANDS. Never raises."""
    try:
        if os.environ.get("QB_RECORD_OFF_LEGS", "on").strip().lower() in ("off", "0", "no", "false"):
            return False
        sp = str(sport or "").lower()
        side = str(leg.get("side") or "").upper()
        side = "OVER" if side in ("OVER",) + _YES else "UNDER" if side in ("UNDER", "NO", "N") else side
        market = str(leg.get("market") or "").lower()
        if (market, side) in RECORD_OFF_LEGS.get(sp, ()):
            return True
        bands = [lo for m, lo in RECORD_OFF_BANDS.get(sp, ()) if m == market]
        if not bands:
            return False
        p = _leg_chance(leg)
        return p is not None and p >= min(bands) - 1e-9
    except (TypeError, ValueError, AttributeError):
        return False


def stake_plan() -> dict:
    """The stake plan the record's last export stored (ledger.stake_plan), {} when there is none. Never raises.

    A BENCH LIFTS WHEN THE RECORD SAYS SO, AND THE TICKETS HAVE TO HEAR IT (14 December 2026). A benched market
    (stakeplan.MARKET_BENCH) is staked again by itself once MARKET_RELEASE_N of its picks graded since make money,
    and the stored plan is the only place that says so: `stakeplan.market_benched` read without it keeps every
    bench for good. The tickets read it without one, so the NBA's points, released on 10 December (61 graded since,
    +10.8% at flat stakes, as the record's stake plan says), stayed off every ticket, and so off every NBA report's
    picks, which have been the tickets' legs since 3 December. The owner, of the NBA's reports: "I'm kind of
    wondering why we haven't been doing over points for certain players". Read once a build, beside the bench."""
    try:
        from . import ledger as L
        got = L.stake_plan()
        return got if isinstance(got, dict) else {}
    except Exception:                                        # noqa: BLE001
        return {}


#: A QUARTERBACK'S PASS-ATTEMPT OVER RIDES NO TICKET (step AAQ, 21 November 2026; Ethan:
#: "dial in the 3-leg parlays ... look at all the data"). On the record of every settled
#: Most Likely pick, an NFL quarterback's pass-attempt over that we and the book both
#: rated 60% or better hit 44% in the first 60% of days (9) and 50% since (32), where we
#: said 64%: 20 of 41 at prices that needed 69%, while every other NFL leg as high hit 68%
#: early and 65% since (1,038). The book cap (step AAM) cannot catch it: the book rated it
#: as high as we did. Its sister market, completions, hit 55% of 56 and was benched on
#: 18 November (stakeplan.MARKET_BENCH). College's pass-attempt overs went the same way
#: (13 of 26 as picks, where its others hit 58%). Kept as single picks on the board; off
#: every ticket, and behind the other bets on a report's card (gamereport._card_doubted).
#: Switch: QB_VOLUME_LEGS=off.
QB_VOLUME_LEGS = {"nfl": ("pass_att",), "cfb": ("pass_att",)}


def qb_volume_leg(sport: str, leg: dict) -> bool:
    """True for a quarterback's pass-attempt over (QB_VOLUME_LEGS). Never raises."""
    try:
        if os.environ.get("QB_VOLUME_LEGS", "on").strip().lower() in ("off", "0", "no", "false"):
            return False
        side = str(leg.get("side") or "").strip().upper()
        return side in ("OVER",) + _YES and \
            str(leg.get("market") or "").lower() in QB_VOLUME_LEGS.get(str(sport or "").lower(), ())
    except AttributeError:
        return False


#: WHICH COPY OF A LEG SPEAKS for it when two sources price the same bet:
#: the Most Likely board's (its 60-75% claims hit what they said on the
#: record), then the Edge picks', then any other priced prop's. The higher
#: number used to win, and the higher of two estimates of one bet is the
#: one more likely to be wrong upward.
SOURCE_RANK = {"likely": 0, "edge": 1, "priced": 2}


def _speaks_first(leg: dict, held: dict) -> bool:
    a, b = SOURCE_RANK.get(leg.get("pool"), 9), SOURCE_RANK.get(held.get("pool"), 9)
    return a < b or (a == b and float(leg["p"]) > float(held["p"]))


def pool_legs(board: dict, sport: str, now=None) -> list[dict]:
    """The Most Likely rows the board's seat caps dropped, as legs.

    WHY (2026-11-14). With every priced prop's posted number in the pool
    (`priced_legs`) the NFL board counted 28 three-leg tickets across 13
    games: a posted number is mostly a main line at about -110, where our
    tempered chance rarely reaches LEG_FLOOR. Ethan's legs are a prop's
    likeliest number on its alternate ladder ("Nabers 5+ receptions (max
    -250)"), which is exactly what the Most Likely board computes for every
    prop it ranks (likely.rungs, held to its floor, its -250 cap and its
    credibility bar) and then seats eight a market. The rest ride on the
    board for the Pick of the Day (`potd.POOL_KEY`) until `potd.attach`
    takes them; read here, they cost nothing more to price."""
    from . import twoleg as T
    from .potd import POOL_KEY
    out = []
    for r in board.get(POOL_KEY) or []:
        if not isinstance(r, dict) or r.get("bettable") is False or r.get("_game_leg"):
            continue
        if str(r.get("injury_status") or "").strip().upper() in _OUT:
            continue
        leg = T._leg(r, r.get("model_prob"), "likely")
        if leg and not T._started(leg, now):
            out.append(leg)
    return out


def game_started(g: dict, now=None) -> bool:
    """A game of the board's own list under way or over: its live block (or
    flag) says so, or its own kickoff by the clock (rules.clock_says_started)."""
    from .rules import clock_says_started
    g = g if isinstance(g, dict) else {}
    live = g.get("live")
    state = str(live.get("state") or "") if isinstance(live, dict) else ("live" if live is True else "")
    if state in ("live", "final") or g.get("final") is True or g.get("started") is True:
        return True
    return clock_says_started(g.get("date") or "", g.get("kickoff") or g.get("commence_time") or "", now=now)


def still_to_play(legs: list, board: dict, now=None) -> list:
    """THE BOARD'S OWN GAMES SAY WHICH LEGS ARE STILL TO PLAY (GPWIN2,
    2026-11-18). Each source drops a leg by the kickoff on its row
    (engine/twoleg `_started`), and a row with no kickoff never starts:
    hockey's rows carried none, so a started game's tickets were built again
    from its pre-game legs and journaled as versions (Tuesday's 7 pm games
    have two-leg tickets the board only began making at 8:17 pm Eastern).
    The board's games list carries every game's kickoff and live state, as
    the singles journal reads it (engine/ledger._kickoff_map), so a leg of a
    game it says has started is no leg, whatever its row says."""
    games = [g for g in (board or {}).get("games") or [] if isinstance(g, dict)]
    if not games:
        return list(legs or [])
    out = []
    for leg in legs or []:
        # A doubleheader is two games of one pair: the leg stands while either
        # is still to play, and its own row's kickoff tells game one's apart.
        mine = _games_of(leg, games)
        if mine and all(game_started(g, now) for g in mine):
            continue
        out.append(leg)
    return out


#: KEPT OFF PARLAYS (their instructions v3.1 §1 and §8, 2026-11-20; "used
#: alongside ... should not be replacing anything"). Football: "backup running
#: backs' yardage, QB rushing overs that depend on scrambles, QB rush-attempt
#: unders", and "a new starting quarterback with too few attempts to rate: no
#: pass-catcher legs on that team". The pick itself stays on the board and on
#: the report's card; it is only no leg of a ticket.
#:   * A quarterback's rushing over "that depend[s] on scrambles": one whose
#:     scrambles are at least half his carries, by this season's charting (the
#:     scan's ``charting.scrambles``, engine/sources/ftn) against his carries a
#:     game (`_scrambler`). A quarterback the charting has no count for is left
#:     alone, as is one whose runs are mostly called: their own ticket of 12
#:     November carried Jayden Daniels 25+ rushing yards.
#:   * A backup back: a running back behind the team's lead carrier (the
#:     scan's carry share, `_lead_carry`) with under BACKUP_CARRIES carries a
#:     game. v3.1's touchdown module names "a back with 8-13 carries" as a role
#:     of its own, so the line is theirs. The first cut called every back who
#:     was not the lead a backup, and on its first live board (20 November)
#:     college's six games went from 12 three-leg tickets to 8: a committee
#:     back with 45% of the carries is no backup. A back the scan has no usage
#:     for is left alone, since nothing says which he is.
OFF_PARLAY_SPORTS = ("nfl", "cfb")
#: TOUCHDOWN TICKETS STAY APART FROM STAT PARLAYS (step AAH, 2026-11-21). Their
#: v3.1, section 1: "TD parlays stay separate from stat parlays"; section 11:
#: "TD MODULE (separate from stat parlays, 2 legs maximum)". In football a
#: touchdown scorer rides the touchdown pairs (`scorer_legs`) and no three-leg
#: or two-leg stat ticket. Until this step a Most Likely touchdown pick was a
#: leg like any other: 28 of the NFL's 165 stat-ticket legs on 20 November,
#: which the heartbeat's own count of legs with no book at their number turned
#: up (launch._board_counts ``one_book_gaps``: a scorer leg has no line).
#: Hockey's goal scorers are left as they were (its tickets are not v3.1's, and
#: its record is good); the heartbeat counts them (``scorer_legs_on_props``).
SCORERS_APART = OFF_PARLAY_SPORTS
#: A GAME LINE IS NO PLAYER PROP, in any league. A Most Likely moneyline row
#: became a leg with nothing to say what it was (twoleg._leg reads
#: ``_game_leg``, which only an Edge game bet carries) and rode a player-prop
#: ticket: 4 of those 165 legs. The markets are the Most Likely board's own
#: (likely.GAME_MARKETS).
GAME_LINE_MARKETS = ("moneyline", "spread", "total", "team_total")
BACKUP_CARRIES = 8.0
_RUSH_ATT = ("rush_att", "carries", "rush_attempts")
_BACK_YARDS = ("rush_yds", "rec_yds", "rush_rec_yds")
#: Scrambles as a share of a quarterback's carries from which his rushing over
#: "depends on scrambles": most of them.
SCRAMBLE_SHARE = 0.5
OFF_PARLAY_WORDS = {"qb_rush_over": "a quarterback's rushing over that leans on scrambles",
                    "qb_rush_att_under": "a quarterback's rush-attempt under",
                    "backup_back": "a backup running back's yardage",
                    "new_qb": "a pass catcher behind a new starting quarterback with too few passes to rate",
                    "one_play": "a prop one play settles (over 1.5 rebounds, over 0.5 threes, under 0.5 blocks)",
                    "qb_volume_over": "a quarterback's pass-attempt over",
                    "record_off": "a leg the record keeps off the tickets (an NBA under on rebounds plus assists, or on steals or blocks; NBA threes overs; hockey goals unders, and hockey shots on goal we put at 70% or more; NFL passing touchdowns; college rushing yards overs)"}


def _lead_carry(reads: dict | None) -> dict:
    """{team: the biggest carry share among its running backs' reads}."""
    out: dict = {}
    for (_who, team), x in (reads or {}).items():
        if str(x.get("pos") or x.get("position") or "").upper() not in ("RB", "FB"):
            continue
        share = _f((x.get("usage") or {}).get("carry_share"))
        if share is not None and share > out.get(team, 0.0):
            out[team] = share
    return out


def scramble_rates(board: dict) -> dict:
    """{team: [(the charting's name for him, scrambles a game), ...]} off
    every game's charting."""
    out: dict = {}
    for g in (board or {}).get("games") or []:
        rows = (((g or {}).get("scan") or {}).get("charting") or {}).get("scrambles") if isinstance(g, dict) else None
        for team, men in (rows or {}).items():
            for x in men or []:
                n = _f((x or {}).get("scrambles"))
                if n is not None and (x or {}).get("name"):
                    out.setdefault(team, []).append((str(x["name"]), n / max(1, int(_f(x.get("weeks")) or 1))))
    return out


def _scrambler(leg: dict, read: dict, scrambles: dict | None) -> bool:
    """True when the charting says most of this quarterback's carries are
    scrambles (SCRAMBLE_SHARE). The charting names a man "J.Daniels"
    (angles._same_man reads it against the full name)."""
    from .angles import _same_man
    cpg = _f((read.get("usage") or {}).get("carries_pg"))
    if not scrambles or not cpg:
        return False
    spg = next((v for name, v in scrambles.get(leg.get("team") or "", ())
                if _same_man(str(leg.get("player") or ""), name)), None)
    return spg is not None and spg / cpg >= SCRAMBLE_SHARE


def off_parlays(sport: str, leg: dict, reads: dict | None = None, lead: dict | None = None,
                scrambles: dict | None = None) -> str:
    """Why this leg is kept off every ticket (an OFF_PARLAY_WORDS key), or ""."""
    if not isinstance(leg, dict):
        return ""
    # An NBA prop one play settles (ONE_PLAY_LEGS, step AAM).
    if one_play_leg(sport, leg):
        return "one_play"
    # A market and side the record keeps off (RECORD_OFF_LEGS, 14 December 2026).
    if record_off_leg(sport, leg):
        return "record_off"
    if sport not in OFF_PARLAY_SPORTS:
        return ""
    # A quarterback's pass-attempt over (QB_VOLUME_LEGS, step AAQ).
    if qb_volume_leg(sport, leg):
        return "qb_volume_over"
    read = (reads or {}).get((_key(leg.get("player")), leg.get("team") or "")) or {}
    pos = str(leg.get("position") or read.get("pos") or read.get("position") or "").upper()
    mkt = str(leg.get("market") or "")
    over = str(leg.get("side") or "").upper() in ("OVER",) + _YES
    if pos == "QB" and mkt in _RUSH:
        if over:
            return "qb_rush_over" if _scrambler(leg, read, scrambles) else ""
        if mkt in _RUSH_ATT:
            return "qb_rush_att_under"
    if leg.get("_qb_unrated") and mkt in _CATCH and pos != "QB":
        return "new_qb"
    if pos in ("RB", "FB") and mkt in _BACK_YARDS:
        u = read.get("usage") or {}
        mine, cpg = _f(u.get("carry_share")), _f(u.get("carries_pg"))
        top = (lead if lead is not None else _lead_carry(reads)).get(leg.get("team") or "")
        if mine is not None and top is not None and mine < top - 1e-9 and cpg is not None and cpg < BACKUP_CARRIES:
            return "backup_back"
    return ""


def argued_legs(board: dict) -> dict:
    """The bets our own board argues with, for `argued_leg` (engine/parlayplan ``no_argued``): ``against``, the other
    side of each Edge pick it recommends (who, market, side), and ``shelf``, each matchup pick at its own number
    (who, market, side, line). {} while the rule is off. Never raises: a list it cannot read argues with nothing, and
    that is printed."""
    from .parlayplan import on
    if not on("no_argued"):
        return {}
    out: dict = {"against": set(), "shelf": set()}
    try:
        other = {"OVER": "UNDER", "UNDER": "OVER"}
        for r in (board or {}).get("recommendations") or []:
            if isinstance(r, dict) and r.get("recommended") and r.get("has_market") is not False:
                who, market, side, _line = _pick_key(r)
                if who and side in other:
                    out["against"].add((who, market, other[side]))
        for g in (board or {}).get("matchup_picks") or []:
            for r in (g.get("props") or []) if isinstance(g, dict) else []:
                if isinstance(r, dict) and _pick_key(r)[0]:
                    out["shelf"].add(_pick_key(r))
    except (TypeError, ValueError, AttributeError) as exc:
        print(f"  ⚠️ the bets our own board argues with not read ({type(exc).__name__}: {exc})")
    return out


def argued_leg(leg: dict, argued: dict) -> str:
    """Why our own board argues with this leg (`argued_legs`): "edge" when it recommends the other side of the bet,
    "shelf" when it is a matchup pick at that number, else ""."""
    k = _pick_key(leg)
    if k[:3] in (argued.get("against") or ()):
        return "edge"
    return "shelf" if k in (argued.get("shelf") or ()) else ""


#: A FORWARD TEST'S PASS OUTRANKS THE STAKES BENCH FOR A LEG (15 December 2026; the owner, 14 December: "add more
#: markets ... if we know they're going to win, like how our other shit is winning ... the game report parlays, the
#: same game parlays ... that's where all the profit is coming from"). The bench (stakeplan.MARKET_BENCH) keeps a
#: market off every ticket on its Edge singles' record: the NBA's points since 18 November (63-71, -10.2u, every side
#: as one). The NBA's points-family unders stand a forward test of their own from 15 December (engine/livebar SIDED
#: "nba:points_unders": the rank bar's refusals at their prices, 150 decided, a pass only with its interval clear of
#: break-even), and a pass admits them to the Most Likely board and from there to the reports. Under the bench alone
#: a passed points under would still have ridden no ticket: its report pick posted, its leg dropped here. So a leg
#: whose market, or whose side of it, its own forward test has passed (livebar `admitted`, `admitted_sides`) is a leg
#: again; every other benched leg stays off, and the Edge stakes read the bench as before. With livebar's switch off
#: nothing is admitted, so nothing changes. Switch: QB_FORWARD_OVER_BENCH=off.
#: CORRECTED THE SAME NIGHT: the NBA's points bench is not in force. The record lifted it on 10 December (61 Edge
#: picks graded since, +10.8% at flat stakes), and since 14 December the legs read that lift (`stake_plan`,
#: 5a8b513c), so NBA points legs, both sides, already ride. This rule matters only where a bench is in force when a
#: forward test passes: today none of the four benched markets has one, and it is kept for the next that does.
FORWARD_OVER_BENCH_ENV = "QB_FORWARD_OVER_BENCH"
#: Why a forward test's verdict could not be read for the legs, in this process; None when it was.
FORWARD_ERROR: str | None = None


def forward_admitted(sport: str, leg: dict) -> bool:
    """True when a forward test has passed this leg's market or its side (engine/livebar `admitted`,
    `admitted_sides`), so the stakes bench no longer keeps it off a ticket (FORWARD_OVER_BENCH_ENV). Never raises: a
    verdict it cannot read is no pass (the bench holds, as on a day no test has passed), so the failure is SAID,
    printed once a process and kept in FORWARD_ERROR."""
    global FORWARD_ERROR
    try:
        if os.environ.get(FORWARD_OVER_BENCH_ENV, "on").strip().lower() in ("off", "0", "no", "false"):
            return False
        from . import livebar
        market = str((leg or {}).get("market") or "").lower()
        raw = str((leg or {}).get("side") or "").strip().upper()
        side = "OVER" if raw in ("OVER", "O") + _YES else "UNDER" if raw in ("UNDER", "U", "NO", "N") else raw
        return bool(market) and (livebar.admitted(sport, market) or side in livebar.admitted_sides(sport, market))
    except Exception as exc:                                 # noqa: BLE001
        why = f"{type(exc).__name__}: {exc}"
        if FORWARD_ERROR != why:
            print(f"  ⚠️ a forward test's verdict could not be read for the parlay legs ({why}); the bench holds")
        FORWARD_ERROR = why
        return False


#: THE NBA'S POINTS OVERS RIDE THE TICKETS WHILE THEY ARE WINNING (15 December 2026). The owner, asked whether the
#: NBA reports' points overs should ride the parlays and SGPX: "Yes if they are winning". They have ridden since 14
#: December (5a8b513c: the legs read the bench as the record left it, and the record lifted the NBA's points on 10
#: December, 61 Edge picks graded since at +10.8% at flat stakes), and a lift is for good: stakeplan's replay never
#: benches a market twice. So the condition is read here, every build, on the reports' own picks
#: (engine/reportbets.CATEGORY): a market and side in WINNING_LEGS is a leg while its last WINNING_LAST settled report
#: picks hit at least as often as the league's other report picks over the same days, less WINNING_SLACK. Behind
#: that it rides no ticket until it catches up, and the report still shows it as a single. Under WINNING_MIN settled
#: the record is too short to judge and the bench's word stands. On 14 December the NBA reports' points overs were
#: 45-24 (65.2%) and the league's report picks 793-414 (65.7%). A record that cannot be read leaves the leg as the
#: bench leaves it, and says so once (WINNING_ERROR). Switch: QB_WINNING_LEGS=off.
WINNING_LEGS = {"nba": (("pts", "OVER"),)}
WINNING_LAST = 60
WINNING_MIN = 30
WINNING_SLACK = 0.05
WINNING_ENV = "QB_WINNING_LEGS"
#: The record is read again after this many seconds (a build reads it once; a long-lived process does not keep it).
WINNING_TTL_S = 600
#: Why the reports' record could not be read for the legs, in this process; None when it was.
WINNING_ERROR: str | None = None
_WINNING: dict = {"at": 0.0, "path": None, "book": {}}
_SIDE_WORDS = {"OVER": ("OVER", "O", "YES", "Y"), "UNDER": ("UNDER", "U", "NO", "N")}


def winning_on() -> bool:
    return os.environ.get(WINNING_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def _winning_cells(conn) -> dict:
    """Each WINNING_LEGS cell's report record off one ledger connection (see `winning_book`)."""
    from .reportbets import CATEGORY
    out: dict = {}
    for sport, cells in WINNING_LEGS.items():
        for market, side in cells:
            words = _SIDE_WORDS.get(side, (side,))
            marks = ",".join("?" * len(words))
            rows = conn.execute(
                f"SELECT date, status FROM bets WHERE sport=? AND category=? AND LOWER(market)=? "
                f"AND UPPER(COALESCE(side, '')) IN ({marks}) AND status IN ('won', 'lost') "
                f"ORDER BY date DESC, id DESC LIMIT ?", (sport, CATEGORY, market, *words, WINNING_LAST)).fetchall()
            n, won = len(rows), sum(1 for r in rows if r[1] == "won")
            cell = {"n": n, "won": won, "rate": round(won / n, 4) if n else None,
                    "others_n": 0, "others_won": 0, "others": None, "rides": True}
            if n:
                start = min(str(r[0] or "") for r in rows)
                got = dict(conn.execute(
                    f"SELECT status, COUNT(*) FROM bets WHERE sport=? AND category=? AND status IN ('won', 'lost') "
                    f"AND date >= ? AND NOT (LOWER(market)=? AND UPPER(COALESCE(side, '')) IN ({marks})) "
                    f"GROUP BY status", (sport, CATEGORY, start, market, *words)).fetchall())
                on, ow = int(got.get("won", 0)) + int(got.get("lost", 0)), int(got.get("won", 0))
                cell.update(others_n=on, others_won=ow, others=round(ow / on, 4) if on else None, since=start)
                if n >= WINNING_MIN and on:
                    cell["rides"] = won / n >= ow / on - WINNING_SLACK - 1e-9
            out[(sport, market, side)] = cell
    return out


def winning_book(conn=None) -> dict:
    """{(sport, market, SIDE): {"n", "won", "rate", "others_n", "others_won", "others", "since", "rides"}} for each
    WINNING_LEGS cell, from the ledger's settled report picks; read again after WINNING_TTL_S. {} with the switch off
    or no ledger on file (every cell rides as the bench leaves it). A ledger that cannot be read gives {} too, so the
    failure is SAID: printed once a process and kept in WINNING_ERROR. Never raises."""
    global WINNING_ERROR
    if not winning_on():
        return {}
    if conn is not None:
        try:
            return _winning_cells(conn)
        except Exception as exc:                             # noqa: BLE001
            WINNING_ERROR = f"{type(exc).__name__}: {exc}"
            return {}
    try:
        import sqlite3
        import time as _time
        from pathlib import Path as _Path
        from . import ledger as L
        path = _Path(L.DEFAULT_DB)
        now = _time.time()
        if _WINNING["path"] == str(path) and now - float(_WINNING["at"]) < WINNING_TTL_S:
            return _WINNING["book"]
        book: dict = {}
        if path.exists():
            ro = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
            try:
                book = _winning_cells(ro)
            finally:
                ro.close()
        _WINNING.update(at=now, path=str(path), book=book)
        WINNING_ERROR = None
        return book
    except Exception as exc:                                 # noqa: BLE001
        why = f"{type(exc).__name__}: {exc}"
        if WINNING_ERROR != why:
            print(f"  ⚠️ the reports' record could not be read for the winning legs ({why}); each rides as the bench "
                  "leaves it")
        WINNING_ERROR = why
        return {}


#: A PASSING OR RECEIVING OVER IN HARSH WEATHER RIDES NO TICKET (15 December 2026; the owner: "we recommend passing
#: yards or something when it's a super rainy game"). In snow, or in rain that is likely and cold (40°F or colder),
#: windy (15 mph or more) or heavy (engine/weather.harsh), a passer's or a pass catcher's over (weather.HARSH_MARKETS)
#: lands in a bad tail the weather's average cut does not price: on the 2016-2026 regular seasons a team's passing
#: finished under 70% of what the weather layer expected in 24.3% of such rain games and 31.0% of snow games, against
#: 14.7% of roofed and calm dry ones (engine/weather's HARSH note). Such a leg rides no game parlay, so no SGPX either,
#: and the report card seats the player's other pick ahead of it (engine/gamereport `_card_rows`); its single keeps its
#: number. Unders and the running game ride as before. Football only, the weather layer's leagues.
#: Switch: QB_WEATHER_LEGS=off.
WEATHER_LEGS_SPORTS = ("nfl", "cfb")
WEATHER_LEGS_ENV = "QB_WEATHER_LEGS"


def weather_on() -> bool:
    import os as _os
    return _os.environ.get(WEATHER_LEGS_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def weather_by_game(board: dict) -> dict:
    """{frozenset of the two clubs: the game's weather} off the board's games, for `weather_leg`. Never raises."""
    out: dict = {}
    try:
        for g in (board or {}).get("games") or []:
            if isinstance(g, dict) and isinstance(g.get("weather"), dict):
                pair = frozenset(x for x in (g.get("home"), g.get("away")) if x)
                if len(pair) == 2:
                    out[pair] = g["weather"]
    except (TypeError, AttributeError):
        return {}
    return out


WEATHER_ERROR: str | None = None


def harsh_over(sport: str, leg: dict, weather) -> str | None:
    """Why ``leg`` is a passing or receiving over in harsh weather (engine/weather.harsh), in words, or None: another
    league, side or market, a fair or indoor game, or the switch off. Never raises: a weather it cannot read keeps
    nothing off (every leg rides as on a fair day), so the failure is SAID, printed once a process and kept in
    WEATHER_ERROR."""
    global WEATHER_ERROR
    try:
        from .weather import HARSH_MARKETS, harsh
        if str(sport or "").lower() not in WEATHER_LEGS_SPORTS or not weather_on() or not isinstance(leg, dict):
            return None
        if str(leg.get("market") or "").lower() not in HARSH_MARKETS:
            return None
        if not str(leg.get("side") or "").strip().upper().startswith("O"):
            return None
        return harsh(weather)
    except Exception as exc:                                 # noqa: BLE001
        why = f"{type(exc).__name__}: {exc}"
        if WEATHER_ERROR != why:
            print(f"  ⚠️ a game's weather could not be read for the parlay legs ({why}); every leg rides as on a "
                  "fair day")
        WEATHER_ERROR = why
        return None


def weather_leg(sport: str, leg: dict, by_game: dict | None) -> str | None:
    """`harsh_over` for a leg of the board, its game's weather found by its two clubs (`weather_by_game`)."""
    if not by_game or not isinstance(leg, dict):
        return None
    pair = frozenset(x for x in (leg.get("home"), leg.get("away")) if x)
    if len(pair) != 2:
        pair = frozenset(x for x in (leg.get("team"), leg.get("opponent")) if x)
    return harsh_over(sport, leg, by_game.get(pair)) if len(pair) == 2 else None


def winning_rides(sport: str, leg: dict, book: dict | None) -> bool:
    """False only for a leg in a WINNING_LEGS cell whose report record says it has fallen behind
    (`winning_book`); True for every other leg, and for every leg when the record is not on hand. Never raises."""
    try:
        cells = WINNING_LEGS.get(str(sport or "").lower())
        if not cells or not book:
            return True
        market = str((leg or {}).get("market") or "").lower()
        raw = str((leg or {}).get("side") or "").strip().upper()
        side = next((k for k, words in _SIDE_WORDS.items() if raw in words), raw)
        cell = book.get((str(sport).lower(), market, side))
        return True if not isinstance(cell, dict) else bool(cell.get("rides", True))
    except (TypeError, ValueError, AttributeError):
        return True


def second_look(board: dict, sport: str) -> dict | None:
    """Tonight's second look at this league's bets, as its build made it (engine/secondlooks; the NBA's is engine/nba/
    secondlook), or None: a league without one, the look off, or none made. It refuses nothing where it is None."""
    from . import secondlooks
    return secondlooks.tonight(board, sport)


def look_refuses(look: dict, bet: dict) -> bool:
    """A bet none of the look's numbers backs at its price (engine/secondlooks)."""
    from . import secondlooks
    return secondlooks.refuses(look, bet)


def legs_for(board: dict, sport: str, now=None, floor: float = LEG_FLOOR) -> list[dict]:
    """The board's priced picks as legs — Most Likely, Edge, the Most Likely
    rows its seat caps dropped (`pool_legs`) and every other prop it priced
    at a named book whose number the Edge path stands behind (`priced_legs`,
    `credible_row`), one copy of a pick kept, the most trusted source's
    (`SOURCE_RANK`) — at ``floor`` or better (LEG_FLOOR; FILL_LEG_FLOOR for
    the legs a game's fill may take), of a game still to play
    (`still_to_play`)."""
    from . import legfit
    from . import twoleg as T
    from .stakeplan import market_benched
    # The bench as the record left it (`stake_plan`): read once, for every leg below.
    plan = stake_plan()
    # …and the reports' own record of the markets that ride while they win (WINNING_LEGS): read once, every leg below.
    winning = winning_book() if str(sport or "").lower() in WINNING_LEGS else {}
    # …and each game's weather, for the passing and receiving overs harsh weather keeps off (`weather_leg`).
    wx = weather_by_game(board) if str(sport or "").lower() in WEATHER_LEGS_SPORTS else {}
    got: dict = {}
    # THE LEAGUE'S LEARNED CORRECTION (engine/legfit, 2026-11-16; Ethan:
    # "yes"): each leg's chance pulled toward the book's by the share its
    # league's record supports, before the floor, so a leg that only cleared
    # it on an overstated number is no leg. 0 until the record has spoken.
    # FOOTCAL2 (2026-11-17; Ethan: "recalibrate football too"): and moved by
    # the shift its legs built the current way have earned, where the books
    # agreed with an overstated number and the pull alone could not move it.
    w, shift = legfit.w_for(sport, "three"), legfit.shift_for(sport, "three")
    reads = reads_by_player(board) if sport in OFF_PARLAY_SPORTS else {}
    lead, scrambles = _lead_carry(reads), scramble_rates(board) if sport in OFF_PARLAY_SPORTS else {}
    # Each read's lean, so a leg against its player's read says so on its ticket (step AIA, `read_against`).
    leans = leans_by_key(board)
    # The legs our own board argues with (`argued_legs`): read once a build, {} while the rule is off.
    argued = argued_legs(board)
    # …and the league's second look, None where it has none (`second_look`).
    look = second_look(board, sport)
    # …and the NFL's last week: the clubs already in, and their first men (engine/stakes, 28 December 2026).
    from . import stakes
    final = stakes.of_board(board) if str(sport or "").lower() == "nfl" else {}
    for get in (T.likely_legs, T.edge_legs, pool_legs, priced_legs):
        try:
            rows = get(board, sport, now)
        except Exception:                                    # noqa: BLE001
            rows = []
        for leg in rows:
            if leg:
                # Its market's own shift rides on top (legfit._market_fits, GPWIN1).
                leg = legfit.apply(leg, sport, "three", w, shift)
                # …and in football and the NBA no higher than the book's own chance (step AAM).
                leg = book_capped(leg, sport)
            # Player props only: a game line's leg journals and grades on
            # another path, and their reports' tickets are props.
            if not leg or leg.get("_game_leg") or float(leg.get("p") or 0) < floor:
                continue
            leg = _norm_side(leg)
            market = str(leg.get("market") or "").lower()
            # A game line is no player prop (GAME_LINE_MARKETS), and in football a
            # touchdown scorer rides the touchdown pairs alone (SCORERS_APART).
            if market in GAME_LINE_MARKETS or (sport in SCORERS_APART and market in _TD):
                continue
            # A MARKET BENCHED FOR LOSING MONEY IS NO PARLAY LEG (PARLAYWIN1;
            # stakeplan.MARKET_BENCH: the NFL's quarterback completions and the
            # NBA's points, benched 18 November at 44-53 and 63-71): a bet the
            # record will not stake is no leg to stake a ticket on. Once the
            # record stakes it again, it is a leg again (`stake_plan`).
            # …UNLESS ITS OWN FORWARD TEST HAS SINCE PASSED IT (`forward_admitted`, 15 December 2026).
            if market_benched(sport, leg.get("market"), plan) and not forward_admitted(sport, leg):
                continue
            # …AND ONE THAT RIDES WHILE IT WINS RIDES NO TICKET ONCE ITS REPORTS FALL BEHIND (`winning_rides`).
            if not winning_rides(sport, leg, winning):
                continue
            # …NOR A PASSING OR RECEIVING OVER IN HARSH WEATHER (`weather_leg`, 15 December 2026).
            if weather_leg(sport, leg, wx):
                continue
            # KEPT OFF PARLAYS BY THEIR RULES (`off_parlays`, v3.1).
            if off_parlays(sport, leg, reads, lead, scrambles) \
                    and not (look and _nba_wider.rides(sport, leg, look)):       # NBA WIDER HOOK 1 of 2 (engine/nba/wider)
                continue
            # …NOR ONE OUR OWN BOARD ARGUES WITH (`argued_leg`, 28 December 2026).
            if argued and argued_leg(leg, argued):
                continue
            # …NOR A BET THE BOX SCORES DO NOT BACK AT ITS PRICE (engine/secondlooks; the NBA's since 28 December 2026).
            if look and look_refuses(look, leg):
                continue
            # …NOR AN OVER ON A FIRST MAN OF A CLUB ALREADY IN, IN ITS LAST GAME (engine/stakes).
            if final and stakes.no_over(final, leg):
                continue
            k = (leg.get("player"), leg.get("market"), str(leg.get("side") or "").upper(), leg.get("line"))
            if k not in got or _speaks_first(leg, got[k]):
                against = read_against(leg, leans)
                if against:
                    leg = dict(leg, read_against=against)
                got[k] = leg
    # …each carried pick whose number no book lists now marked, for `tickets_of` (step AAE).
    return mark_unlisted(still_to_play(list(got.values()), board, now), board)


def scorer_legs(board: dict, sport: str, now=None, floor: float | None = None) -> list[dict]:
    """Every priced scorer of the slate as a leg: the touchdown model's
    whole field (`td_field`), college's, or hockey's goal props — each at
    ``floor`` or better (the league's SCORER_FLOOR unless given), still to play."""
    from . import twoleg as T
    markets = SCORER_MARKETS.get(sport) or ()
    if not markets:
        return []
    floor = SCORER_FLOOR.get(sport, 0.25) if floor is None else float(floor)
    from . import legfit
    w, shift = legfit.w_for(sport, "scorers"), legfit.shift_for(sport, "scorers")   # as legs_for's
    from . import stakes
    final = stakes.of_board(board) if str(sport or "").lower() == "nfl" else {}
    seen, out = set(), []
    rows = list(board.get("td_field") or []) + list(board.get("longshot_watch") or []) \
        + [r for r in board.get("most_likely") or [] if r.get("market") in markets] \
        + [r for r in board.get("recommendations") or [] if r.get("market") in markets]
    for r in rows:
        if not isinstance(r, dict) or r.get("market") not in markets:
            continue
        if str(r.get("injury_status") or "").upper() in ("OUT", "DOUBTFUL", "IR"):
            continue
        p = r.get("model_prob") if r.get("model_prob") is not None else r.get("hit_prob")
        leg = T._leg(dict(r, side=r.get("side") or "Over", line=r.get("line") if r.get("line") is not None else 0.5),
                     p, "scorer")
        if leg:
            leg = legfit.apply(leg, sport, "scorers", w, shift)
        if not leg or leg["p"] < floor:
            continue
        leg = _norm_side(leg)
        if str(leg.get("side") or "").upper().startswith("U"):
            continue
        if final and stakes.no_over(final, leg):             # his place is settled, or his coach has said he sits
            continue
        if not leg.get("game_date"):
            leg["game_date"] = r.get("game_date") or board.get("date") or ""
        k = (leg["player"], leg["market"])
        if k in seen or T._started(leg, now):
            continue
        seen.add(k)
        out.append(leg)
    return still_to_play(out, board, now)


# --- the touchdown pairs' research ------------------------------------------------------------
#: TOUCHDOWN PAIRS FROM OUR RESEARCH, NOT THE PRICES (2026-11-14). Ethan:
#: "make sure we are making the TD parlays based off reaseerach we do and the
#: breakout canidates and game scripts and all of that and not just based off
#: the player lines". The pairs were the game's likeliest priced scorers,
#: paired by their joint chance — the touchdown model's number, which leans
#: on the points the lines expect and the share the player already has, so
#: the pairs read like the shortest prices on the board. Now each football
#: scorer is first read on the research the site already writes (the case
#: their own words make: "where the lions do bad and bills do good ... figure
#: out ... could have breakout games and get tds"):
#:
#:   the matchup   engine/matchpicks.td_matchup, the one the matchup picks and
#:                 the one Most Likely board's scorer check read: his team's
#:                 expected points, the defence at his position (the run
#:                 defence for a back or a quarterback), his expected
#:                 red-zone chances and red-zone trips both ways, 0–8;
#:   his usage     his share of the targets or the carries, 0–2 (the
#:                 touchdown scenarios' bars, engine/tdscenarios);
#:   the read      the matchup scan's verdict on him — a breakout candidate
#:                 +2, a good matchup +1, a tough one −1, and a player the
#:                 scan says to avoid is never a leg;
#:   the script    the spread: a back on a side favoured by SCRIPT_FAVORITE
#:                 or more +1 (a leading team runs, at the goal line too),
#:                 on a side that trails by SCRIPT_BIG_DOG or more −1; a
#:                 receiver or tight end in a shootout by the total +1.
#:
#: A scorer is a leg only with a red-zone role (RED_ZONE_CHANCES' "ok" bar —
#: Zay Flowers on the scenario shelf: "it says 0.0 redzone chances expected
#: yet we display this pick") and RESEARCH_MIN of the 13 points; scorers and
#: pairs are ranked on the research first and our chance second. The chance
#: a pair shows is still the model's and the copula's, unmoved: the record
#: has not shown a soft defence adding to a receiver's touchdown chance past
#: the game total (engine/tdmatchfit), so the research CHOOSES the pairs and
#: the journal (`game_td`) says how they do. Hockey's goal-scorer pairs have
#: no scan read and are ranked on the chance as before.
RESEARCH_SPORTS = ("nfl", "cfb")
RESEARCH_MIN = 4
RESEARCH_MAX = 13
READ_POINTS = {"breakout": 2, "good": 1, "neutral": 0, "tough": -1}
SCRIPT_FAVORITE = 3.0
SCRIPT_BIG_DOG = 7.0
#: The reasons a researched scorer leg shows: the case (the read, the
#: defence, the script), then his own (`why_lines`), then the rest.
RESEARCH_WHY = 5


def _f(v):
    try:
        return None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None


def _margin(team: str, game: dict | None):
    """The points the lines expect ``team`` to win by (negative: lose by),
    off the game's home spread."""
    sp = _f((game or {}).get("spread"))
    if sp is None or not team:
        return None
    if team == (game or {}).get("home"):
        return -sp
    if team == (game or {}).get("away"):
        return sp
    return None


def research(leg: dict, read: dict | None, game: dict | None, sport: str) -> dict | None:
    """{"score", "points", "head", "tail", "red_zone"} — our research case
    for one football scorer, out of RESEARCH_MAX, with its lines (``head``
    the case, ``tail`` the rest) — or None when there is none: no matchup
    read on him, a read that says to avoid him, or a position the readings
    do not cover."""
    from .matchpicks import td_matchup
    from .tdscenarios import TARGET_SHARE, CARRY_SHARE, _pts
    if not read or read.get("read") == "avoid":
        return None
    pos = str(read.get("pos") or read.get("position") or leg.get("position") or "").upper()
    if pos not in ("QB", "RB", "FB", "WR", "TE"):
        return None
    td = read.get("td") or {}
    team = leg.get("team") or read.get("team") or ""
    opp = leg.get("opponent") or read.get("opp") or ""
    scan = (game or {}).get("scan") or {}
    units, rz = scan.get("units") or {}, scan.get("redzone") or {}
    u = read.get("usage") or {}
    row = {"position": pos, "team": team, "opponent": opp,
           "implied_total": td.get("implied_total") if td.get("implied_total") is not None
           else leg.get("implied_total"),
           "rz_chances": td.get("rz_chances") if td.get("rz_chances") is not None else leg.get("rz_chances")}
    m = td_matchup(row, units.get(opp), rz.get(team), rz.get(opp), int(scan.get("n_teams") or 32), u)
    pts = dict(m["points"])
    lines = []
    label = str(read.get("label") or "").strip()
    rp = READ_POINTS.get(str(read.get("read") or ""), 0)
    # A TOUGH DRAW FOR YARDS IS NOT ONE FOR TOUCHDOWNS when he is his team's
    # go-to scorer (engine/readlogic, rule 3: "Tough for yards — still the
    # go-to scorer").
    if rp < 0 and ((read.get("scoring") or {}).get("go_to")):
        rp = 0
    if label and rp > 0:
        lines.append(label)
    if pos in ("WR", "TE"):
        pts["usage"] = _pts(_f(u.get("tgt_share")), TARGET_SHARE)
    elif pos in ("RB", "FB"):
        pts["usage"] = _pts(_f(u.get("carry_share")), CARRY_SHARE)
    else:
        pts["usage"] = 0                           # a quarterback's share is not his touchdown case
    pts["read"] = rp
    # THE SCRIPT, off the spread and the total.
    script, why = 0, ""
    margin = _margin(team, game)
    total = _f((game or {}).get("total"))
    if pos in ("RB", "FB") and margin is not None:
        if margin >= SCRIPT_FAVORITE:
            script, why = 1, (f"{team} favored by {margin:g} — a leading team runs the ball, at the goal "
                              f"line too")
        elif margin <= -SCRIPT_BIG_DOG:
            script, why = -1, f"{team} underdogs by {abs(margin):g} — a trailing team runs less"
    elif pos in ("WR", "TE") and total is not None and total >= HIGH_TOTAL.get(sport, 47.0):
        script, why = 1, f"a {total:g}-point total — a shootout, and both sides throw to score"
    pts["script"] = script
    score = sum(pts.values())
    # THE LINES, the case first: the read, the defence and the script — what
    # the touchdown model's own reasons never say — then the rest of the
    # matchup (his red-zone chances, his share, the points the lines expect,
    # the trips), which the leg's own reasons may already carry.
    mine = list(m.get("lines") or [])
    lines += [x for x in mine if "defense ranks" in x]
    if why:
        lines.append(why)
    tail = [x for x in mine if "red-zone chances" in x]
    tail += [x for x in mine if x not in lines and x not in tail]
    return {"score": int(score), "points": pts, "head": lines, "tail": tail,
            "red_zone": pts.get("red_zone", 0)}


def research_scorers(scorers: list[dict], board: dict, games: list, sport: str,
                     census: dict | None = None) -> tuple[list, int]:
    """The scorers our research makes a case for, each with its ``research``
    stamped and its research lines first in ``why`` — and how many priced
    scorers it read. Hockey (no scan read) passes through unread.
    ``census`` is filled with why each one turned away was (the picks audit
    prints it: engine/pickaudit)."""
    if sport not in RESEARCH_SPORTS:
        return scorers, len(scorers)
    reads = reads_by_player(board)
    out = []

    def no(why):
        if census is not None:
            census[why] = census.get(why, 0) + 1
    for leg in scorers:
        read = reads.get((_key(leg.get("player")), leg.get("team") or ""))
        # A scorer's row often carries no position; the read does, and the
        # pass-catcher rule on a pair reads it (`pair_link`).
        if read and not leg.get("position") and (read.get("pos") or read.get("position")):
            leg["position"] = str(read.get("pos") or read.get("position")).upper()
        r = research(leg, read, _game_of(leg, games), sport)
        if not r:
            no("no matchup read on the player" if not read else "the read says avoid" if read.get("read") == "avoid"
               else "a position the readings do not cover")
            continue
        if not r["red_zone"]:
            no("no red-zone role (under 0.9 expected red-zone chances)")
            continue
        if r["score"] < RESEARCH_MIN:
            no(f"under {RESEARCH_MIN} of the {RESEARCH_MAX} research points")
            continue
        leg["research"] = r["score"]
        leg["research_of"] = RESEARCH_MAX
        leg["research_points"] = r["points"]
        old = [str(x) for x in leg.get("why") or []]
        # His red-zone work said once: the model's own line ("Red-zone touch
        # share ~38% (3.1 expected chances)") or the matchup's.
        has_rz = any(x.startswith(("Red-zone", "Goal-line")) for x in old)
        why: list = []
        for x in r["head"] + old + [t for t in r["tail"] if not (has_rz and "red-zone chances" in t)]:
            if x and x not in why:
                why.append(x)
        leg["why"] = why[:RESEARCH_WHY]
        out.append(leg)
    return out, len(scorers)


def _by_research(t: dict) -> tuple:
    """A scorer pair's rank: its research, then our chance it hits."""
    return (-sum(int(l.get("research") or 0) for l in t["legs"]), -t["joint"],
            -(t.get("ev_at_naive") or -9))


#: TWO SCORERS AT OUR TOUCHDOWN RULE FIRST (step AAP, 21 November 2026; Ethan: "dial in ...
#: the 2-leg touchdown picks"). In football a pair whose two scorers are both at TD_RULE_PAIR
#: (40%) or better ranks ahead of one that is not, and a game's scorers are tried in that
#: order before their research; the research still orders each side. The rule was the card's
#: words only (`rule_note`). On the record of every settled Most Likely touchdown pick, a
#: college scorer at 40% or better scored 51% of the time in the first 60% of days and 53%
#: since (279), one under it 41% and 36% (211): two at the rule land together about 27% of
#: the time, two under it about 15%. The NFL's: 46% and 58% at the rule (192), 44% and 36%
#: under it (151), never worse. College's touchdown pairs went 1 of 16 from 17 November, the
#: four with a stand-in scorer 0 of 4. A shorter-priced scorer pays less: this lifts how often
#: a pair lands, not its price. Switch: QB_TD_RULE_FIRST=off.
def td_rule_first_on() -> bool:
    return os.environ.get("QB_TD_RULE_FIRST", "on").strip().lower() not in ("off", "0", "no", "false")


def _rule_miss(t: dict) -> int:
    """0 when every scorer of a pair is at our touchdown rule (TD_RULE_PAIR), else 1."""
    legs = t.get("legs") or []
    return 0 if legs and all(float(l.get("p") or 0) >= TD_RULE_PAIR for l in legs) else 1


def scorer_rank(researched: bool):
    """A scorer pair's rank: the fewest stand-in scorers first (`stand_ins`),
    then (football, step AAP) both scorers at our touchdown rule, then its
    research (football) or our chance (hockey)."""
    if researched:
        if td_rule_first_on():
            return lambda t: (int(t.get("stand_ins") or 0), _rule_miss(t)) + _by_research(t)
        return lambda t: (int(t.get("stand_ins") or 0),) + _by_research(t)
    return lambda t: (int(t.get("stand_ins") or 0), -t["joint"], -(t.get("ev_at_naive") or -9))


def stand_ins(priced: list[dict], chosen: list[dict], board: dict, games: list, sport: str) -> list[dict]:
    """The scorers a game's pairs may fill with (SCORER_FILL_FLOOR), each with
    why on its leg (``stand_in``): in football a priced scorer the research
    turned away only for its points ("weaker"), or one under SCORER_FLOOR with
    a red-zone role and a research case ("longer"); in hockey one under
    SCORER_FLOOR ("longer"). ``chosen`` are the scorers the research took."""
    floor = SCORER_FLOOR.get(sport, 0.25)
    took = {_leg_id(l) for l in chosen}
    reads = reads_by_player(board) if sport in RESEARCH_SPORTS else {}
    out = []
    for leg in priced:
        if _leg_id(leg) in took:
            continue
        short = float(leg.get("p") or 0) < floor
        if sport in RESEARCH_SPORTS:
            read = reads.get((_key(leg.get("player")), leg.get("team") or ""))
            r = research(leg, read, _game_of(leg, games), sport)
            if not r or not r["red_zone"]:
                continue
            if not short and r["score"] >= RESEARCH_MIN:
                continue                               # the research's own: a scorer it took
            leg["research"], leg["research_of"], leg["research_points"] = r["score"], RESEARCH_MAX, r["points"]
            why: list = []
            for x in r["head"] + [str(y) for y in leg.get("why") or []] + r["tail"]:
                if x and x not in why:
                    why.append(x)
            leg["why"] = why[:RESEARCH_WHY]
        elif not short:
            continue
        leg["stand_in"] = "longer" if short else "weaker"
        out.append(leg)
    return out


def _stand_in_caveat(leg: dict, sport: str) -> str:
    """What a pair says of a scorer it filled with (`stand_ins`)."""
    n = places("scorers", sport)
    words = f"{n} {SCORER_WORDS.get(sport, 'scorer')} {'pair' if n == 1 else 'pairs'}"
    if leg.get("stand_in") == "weaker":
        return (f"{leg.get('player')} has a weaker research case ({int(leg.get('research') or 0)} of "
                f"{RESEARCH_MAX} points, under the {RESEARCH_MIN} a pair is built from): added so the game has {words}")
    return (f"{leg.get('player')} is a longer shot ({float(leg.get('p') or 0):.0%}, under the "
            f"{SCORER_FLOOR.get(sport, 0.25):.0%} a pair is built from): added so the game has {words}")


# --- why each leg: the read, the model's own reasons ------------------------------------------
#: The touchdown model's footnotes about its own mechanics — true, and
#: nothing a reader weighs a leg on (engine/touchdowns.td_probability).
_FOOTNOTES = ("Running back:", "Team total:", "Quarterback:", "Depth receiver:", "Share of team TDs from",
              "Scout: ", "Usage is ", "Last season: ",
              # The projection's arithmetic (engine/projection), not a reason
              # a reader weighs (Ethan's screenshot, 2026-11-15).
              "Usage bridge:")
#: The reasons a leg shows.
WHY_N = 3


def _key(name) -> str:
    return " ".join(str(name or "").lower().replace(".", "").split())


#: A LEG AGAINST ITS PLAYER'S READ SAYS SO (step AIA, 26 November 2026). Bears at Lions: the report called Amon-Ra
#: St. Brown a good spot and named St. Brown for a big day, and a three-leg ticket took the catches under 7.5. Both
#: were ours: a read never moves a number (the scan measured no lift over the model, engine/likely's LEAN), and the
#: Most Likely card already said "matchup read leans the other way" (likelyboard.matchup_warning; Ethan, 6 October,
#: "keep 3 with the warning"). The ticket said nothing, so the report read as arguing with itself. A leg kept against
#: its player's read says so on the ticket, with our number.
READ_AGAINST_WORDS = {"breakout": "breakout candidate", "good": "good matchup", "tough": "tough matchup",
                      "avoid": "avoid"}


def leans_by_key(board: dict) -> dict:
    """{(player key, team, market): {"side", "read", "label"}}: each read's lean (engine/gamescan.leans_from_reads,
    a mixed read leans nowhere), by the name key the legs are matched on."""
    from .gamescan import leans_from_reads
    try:
        leans = leans_from_reads((board or {}).get("scan_reads") or {})
    except Exception:                                        # noqa: BLE001
        return {}
    return {(_key(p), t, m): v for (p, t, m), v in leans.items()}


def read_against(leg: dict, leans: dict) -> dict | None:
    """{"read", "label", "side"} when the report's read on this leg's player leans the leg's market the other way;
    None when it agrees, leans another market, or there is no read."""
    side = str((leg or {}).get("side") or "").strip().lower()
    if side not in ("over", "under"):
        return None
    lean = (leans or {}).get((_key(leg.get("player")), leg.get("team") or "", str(leg.get("market") or "")))
    if not lean or lean.get("side") == side:
        return None
    return {"read": lean.get("read"), "label": str(lean.get("label") or ""), "side": lean.get("side")}


def read_against_words(leg: dict, own: bool = False) -> str:
    """The ticket's line for a leg against its player's read: "Amon-Ra St. Brown under 7.5 receptions goes against
    this report's good spot for St. Brown: our number is 6.4 receptions, under the line even so." Our projection
    when the leg carries one, else our chance. ``own``: the pick's own card says it ("This pick goes against ...").
    '' for a leg that agrees."""
    ra = (leg or {}).get("read_against")
    if not isinstance(ra, dict):
        return ""
    from .gamereport import _last_name
    who = str(leg.get("player") or "")
    last = _last_name(who) or who
    read = str(ra.get("read") or "")
    label = (ra.get("label") or READ_AGAINST_WORDS.get(read, "read")).strip().lower()
    what = "This pick" if own else pick_words(leg)
    head = (f"{what} goes against this report's call to avoid {last}" if read == "avoid"
            else f"{what} goes against this report's {label} for {last}")
    side = str(leg.get("side") or "").strip().lower()
    proj, line = _f(leg.get("projection")), _f(leg.get("line"))
    unit = str(leg.get("market_label") or str(leg.get("market") or "").replace("_", " ")).lower()
    if proj is not None and line is not None and ((side == "under" and proj < line) or (side == "over" and proj > line)):
        return f"{head}: our number is {proj:.1f} {unit}, {side} the line even so"
    return f"{head}: our numbers make the {side} the likelier side even so ({float(leg.get('p') or 0):.0%})"


def reads_by_player(board: dict) -> dict:
    """{(player key, team): read} from every game's scan reads."""
    out: dict = {}
    for game in ((board or {}).get("scan_reads") or {}).values():
        for x in (game or {}).get("players") or []:
            if isinstance(x, dict) and x.get("player"):
                out[(_key(x["player"]), x.get("team") or "")] = x
    return out


def rows_by_pick(board: dict) -> dict:
    """{(player key, market, SIDE, line): the board row} — Most Likely,
    Edge and every scorer — so a leg can say the reasons its own row says."""
    out: dict = {}
    for k in ("most_likely", "recommendations", "td_field", "longshot_watch"):
        for r in (board or {}).get(k) or []:
            if not isinstance(r, dict) or not r.get("player"):
                continue
            side = str(r.get("side") or "Over").strip().upper()
            side = "OVER" if side in _YES else side
            line = r.get("line") if r.get("line") is not None else 0.5
            out.setdefault((_key(r["player"]), r.get("market"), side, line), r)
    return out


def why_lines(leg: dict, row: dict | None, read: dict | None, n: int = WHY_N) -> list[str]:
    """Why this leg, best first: for a scorer, his red-zone and goal-line
    work, what the defence gives up to his position, the weather and the
    points his team is expected to score (Ethan's touchdown reads: "the
    Commanders ... one of the worst in the league against guarding tight
    ends ... a rainy game and they were probably going to run more ...
    he's a good red zone usage"); for any other leg, the matchup read's
    reasons on the leg's side, then the model's own."""
    up = not str(leg.get("side") or "").strip().upper().startswith(("U", "NO"))
    from .refusals import is_refusal
    # A gate's refusal of the Edge pick is no reason for the leg (engine/refusals).
    reasons = [str(x) for x in (row or {}).get("reasons") or [] if x
               and not any(str(x).startswith(f) for f in _FOOTNOTES) and not is_refusal(x)]
    said: list = []
    scorer = leg.get("market") in ("anytime_td", "anytime_goal", "goals")
    if scorer:
        said += [x for x in reasons if x.startswith(("Goal-line work", "Red-zone"))]
        if read:
            tds = [str(x) for x in (read.get("notes") or []) + (read.get("pro") or []) if "touchdowns to" in str(x)]
            # What the defence gives up in touchdowns to his position, at any rank, with the number (step AHO).
            said += tds or ([str(read["position_td"])] if read.get("position_td") else [])
            said += [str(x) for x in read.get("pro") or [] if "rain" in str(x).lower() or "snow" in str(x).lower()]
        said += [x for x in reasons if not x.startswith(("Goal-line work", "Red-zone", "Team implied"))]
        said += [x for x in reasons if x.startswith("Team implied")]
    else:
        if read:
            from .nba.legwords import own                    # a basketball bet's reasons are about its own stat
            said += [str(x) for x in own(leg.get("market"), read.get("pro") if up else read.get("con"))]
        said += reasons
    out, seen = [], set()
    for x in said:
        k = x.strip().lower()
        if k and k not in seen:
            seen.add(k)
            out.append(x.strip())
        if len(out) >= n:
            break
    return out


def enrich(legs: list[dict], board: dict) -> list[dict]:
    """Each leg with its reasons (``why``) and its listing, off the board's
    own rows and reads."""
    rows, reads = rows_by_pick(board), reads_by_player(board)
    for leg in legs:
        side = str(leg.get("side") or "").strip().upper()
        row = rows.get((_key(leg.get("player")), leg.get("market"), "OVER" if side in _YES else side,
                        leg.get("line") if leg.get("line") is not None else 0.5))
        read = reads.get((_key(leg.get("player")), leg.get("team") or ""))
        leg["why"] = why_lines(leg, row, read)
        st = (row or {}).get("injury_status") or (read or {}).get("own_status") or ""
        if st:
            leg["injury_status"] = str(st).upper()
        # The player's face, where the board has one: a ticket's card draws it beside the leg (js/report.js).
        face = (row or {}).get("headshot") or (read or {}).get("headshot") or ""
        if face:
            leg["headshot"] = str(face)
    return legs


def _games_of(leg: dict, games: list) -> list:
    """Every game of the leg's pair (two on a doubleheader)."""
    pair = {leg.get("home"), leg.get("away")} - {"", None} or {leg.get("team"), leg.get("opponent")} - {"", None}
    return [g for g in games or [] if isinstance(g, dict) and {g.get("home"), g.get("away")} == pair]


def _game_of(leg: dict, games: list) -> dict | None:
    mine = _games_of(leg, games)
    return mine[0] if mine else None


# --- the game script (what a leg leans on; the pages show engine/scriptodds' measured numbers) ---------
_RUSH = ("rush_yds", "rush_att", "carries", "rush_attempts", "rush_rec_yds")
_CATCH = ("receptions", "rec_yds", "targets")
_PASS = ("pass_yds", "pass_att", "pass_cmp", "completions", "pass_td", "pass_tds", "pass_rush_yds")
_TD = ("anytime_td", "first_td", "anytime_scorer")
_K = ("strikeouts", "pitcher_strikeouts")
_OUTS = ("outs", "pitching_outs")
_BAT = ("hits", "total_bases", "home_runs", "runs", "rbi", "rbis", "hits_runs_rbis", "singles", "doubles")
_HOOP = ("pts", "points", "reb", "rebounds", "ast", "assists", "fg3m", "threes", "pra",
         "pts_reb_ast", "pts_reb", "pts_ast", "reb_ast")


def script_need(leg: dict, game: dict | None) -> dict:
    """What a leg needs from the game: ``margin`` +1 the home side ahead,
    −1 the away side; ``points`` +1 a high-scoring game, −1 a low one; 0
    no lean — and why, in words. It was the page's own rule of thumb
    (js/app.js scriptNeed) in Python; the page's went on 29 December 2026
    for the measured numbers (engine/scriptodds), and one line of it is
    known to be wrong: a catch does not want his side behind (receivers of
    a side beaten by 15 or more pass their usual in 31% of games, 40% in
    all). It stands here because `choose` picks tickets by it, and a
    change to which tickets post is the owner's to say: the rule without it
    is built and off (engine/parlayplan "catch_any", with what it would have
    done). One reading of ours: a
    quarterback's rushing yards lean nowhere — he scrambles when his team
    trails and when he is blitzed (Ethan's reports: "Daniels' rushing holds
    in A, B and C")."""
    out = {"margin": 0, "points": 0, "why_margin": "", "why_points": ""}
    if not game:
        return out
    mkt = str(leg.get("market") or "").lower()
    up = not str(leg.get("side") or "").strip().upper().startswith(("U", "NO"))
    team = leg.get("team") or ""
    t = 1 if team == game.get("home") else -1 if team == game.get("away") else 0
    s = 1 if up else -1

    def put(axis, d, why):
        if d:
            out[axis] = 1 if d > 0 else -1
            out["why_" + axis] = why
    if leg.get("_game_leg"):
        if mkt in ("moneyline", "spread", "run_line", "puck_line", "ml"):
            put("margin", t, f"{team} winning")
        elif "total" in mkt and "team_total" not in mkt:
            put("points", s, "points on the board" if up else "a low-scoring game")
        return out
    if mkt in _RUSH and str(leg.get("position") or "").upper() == "QB":
        return out
    if mkt in _RUSH:
        put("margin", s * t, f"{team} ahead — leading teams run" if up else f"{team} not ahead")
    elif mkt in _CATCH:
        from .parlayplan import on
        if not on("catch_any"):
            put("margin", -s * t, f"{team} chasing or trading scores — teams throw when behind" if up
                else f"{team} ahead — a leading team throws less late")
    elif mkt in _PASS:
        put("points", s, "points — a quarterback's yards rise with the team's score" if up
            else "a low-scoring game for the team")
    elif mkt in _TD:
        put("points", s, "points — a touchdown is points" if up else "a low-scoring game")
    elif mkt in _K:
        put("points", -s, "a quiet night for the other lineup" if up else "the other lineup hitting")
    elif mkt in _OUTS:
        put("margin", s * t, f"{team} ahead — a winning starter stays in" if up else f"{team} behind")
    elif mkt in _BAT:
        put("points", s, "runs — bats move with the scoring" if up else "a low-scoring game")
    elif mkt in _HOOP:
        put("points", s, "a fast, high-scoring game" if up else "a slow, low-scoring game")
    return out


def _phi(z: float) -> float:
    import math
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


#: The spread of outcomes the board's script view reads (engine/gamebets).
SCRIPT_SD = 13.5
#: A high-scoring football game, by league (the page's GS_HIGH_TOTAL and college's).
HIGH_TOTAL = {"nfl": 47.0, "cfb": 56.0}


#: Two legs that want opposite leads, in the caveat's words (`pair_link`, `pulled_apart`).
PULL_APART = "the scripts pull apart, so a close game suits this ticket best"


def pulled_apart(legs: list, needs: list) -> str:
    """One caveat for a ticket whose legs want opposite leads: who needs which, the need said once for the legs
    that share it ("Tucker Kraft needs GB chasing or trading scores, and Amon-Ra St. Brown and Sam LaPorta need DET
    chasing or trading scores: the scripts pull apart, ...")."""
    order, by = [], {}
    for l, n in zip(legs, needs):
        if not n.get("margin"):
            continue
        need = str(n.get("why_margin") or "").split(" — ")[0]
        if need not in by:
            order.append(need)
        by.setdefault(need, []).append(str(l.get("player") or ""))
    parts = [f"{_join_names(by[k])} {'needs' if len(by[k]) == 1 else 'need'} {k}" for k in order]
    return f"{', and '.join(parts)}: {PULL_APART}"


def _join_names(names: list) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def script_words(needs: list[dict], game: dict | None, sport: str) -> tuple[str, float | None]:
    """(the script a ticket's legs share in words, how likely the lines
    make it — football only, else None)."""
    if not game:
        return "", None
    leads = {n["margin"] for n in needs if n["margin"]}
    mixed = len(leads) > 1                 # two legs want opposite leads (OPPOSED_SCRIPT_RHO)
    m = 0 if mixed else next(iter(leads), 0)
    p = next((n["points"] for n in needs if n["points"]), 0)
    home, away = game.get("home") or "", game.get("away") or ""
    bits = []
    if mixed:
        bits.append("a close game — its legs want opposite leads")
    elif m:
        bits.append(f"{home if m > 0 else away} ahead")
    if p:
        bits.append("a high-scoring game" if p > 0 else "a low-scoring game")
    said = " and ".join(bits) if bits else "any script — none of the legs leans on how the game goes"
    chance = None
    try:
        spread, total = float(game.get("spread")), float(game.get("total"))
    except (TypeError, ValueError):
        spread = total = None
    if sport in HIGH_TOTAL and spread is not None and total is not None and (m or p or mixed):
        mean = -spread                                      # the home margin the line expects
        c_m = (_phi(mean / SCRIPT_SD) if m > 0 else 1.0 - _phi(mean / SCRIPT_SD)) if m else 1.0
        if mixed:
            close = CLOSE_GAME.get(sport, 7.0)
            c_m = _phi((close - mean) / SCRIPT_SD) - _phi((-close - mean) / SCRIPT_SD)
        hi = 1.0 - _phi((HIGH_TOTAL[sport] - total) / SCRIPT_SD)
        c_p = (hi if p > 0 else 1.0 - hi) if p else 1.0
        chance = round(c_m * c_p, 3)
    return said, chance


# --- one ticket -------------------------------------------------------------------------------
def _dec(odds) -> float | None:
    from .twoleg import _dec as d
    return d(odds)


def pair_link(sport: str, a: dict, b: dict, game: dict | None) -> tuple:
    """(fits, correlation, why, caveat) for two legs of one ticket."""
    from . import parlays as P
    from .twoleg import plain
    if (a.get("player") or "_a") == (b.get("player") or "_b"):
        return False, 0.0, "the same player twice — if that player sits, both legs die", ""
    try:
        rel = P.relate(sport, a, b)
    except Exception:                                        # noqa: BLE001
        return False, 0.0, "the pair could not be read", ""
    caveat = ""
    rho = float(rel.rho)
    why = plain(rel.mechanism)
    if rel.verdict in ("kill", "duplicate"):
        # The two exceptions below are for two teammates' OVERS; two teammates
        # under on one pie stay apart (parlays.relate_prior, PARLAYWIN1).
        same_team = ((a.get("team") or "_a") == (b.get("team") or "_b")
                     and P._side_up(a) and P._side_up(b))
        fam = {P._family(a), P._family(b)}
        if rel.clash == 3 and same_team and fam == {"catch"}:
            caveat = (f"{a.get('player')} and {b.get('player')} both need {a.get('team')}'s passing game — "
                      f"one big day can take the other's catches")
            rho, why = SAME_TEAM_CATCH_RHO, "one passing game feeds both"
        elif rel.clash == 3 and same_team and fam <= {"td", "nhlgoal"}:
            # NEVER TWO PASS CATCHERS FROM ONE TEAM (their instructions v3.1 §11,
            # 2026-11-20, of touchdown parlays): they split the same passing
            # touchdowns. A back beside a catcher, or two backs, still fit.
            if sport in OFF_PARLAY_SPORTS and {str(a.get("position") or "").upper(),
                                               str(b.get("position") or "").upper()} <= {"WR", "TE"}:
                return False, rho, (f"{a.get('player')} and {b.get('player')} both catch {a.get('team')}'s passes — "
                                    f"our rule keeps two pass catchers from one team off a touchdown ticket"), ""
            caveat = (f"{a.get('player')} and {b.get('player')} share {a.get('team')}'s scoring — "
                      f"both need {a.get('team')} to score more than once")
            rho, why = SCORER_RHO.get(sport, {}).get("same", SAME_TEAM_SCORER_RHO), ""
        else:
            return False, rho, why, ""
    elif sport in SCORER_RHO and P._family(a) == P._family(b) == "td" and P._side_up(a) and P._side_up(b) \
            and (a.get("team") or "_a") != (b.get("team") or "_b"):
        rho, why = SCORER_RHO[sport]["both"], ""
    na, nb = script_need(a, game), script_need(b, game)
    if na["margin"] * nb["margin"] < 0:
        opposed = (f"{a.get('player')} needs {na['why_margin']}; {b.get('player')} needs "
                   f"{nb['why_margin']} — {PULL_APART}")
        caveat = "; ".join(x for x in (caveat, opposed) if x)
        rho, why = min(rho, OPPOSED_SCRIPT_RHO), "opposite scripts — priced as unrelated, not linked"
    if na["points"] * nb["points"] < 0:
        return False, rel.rho, (f"{a.get('player')} needs {na['why_points']}; {b.get('player')} needs "
                                f"{nb['why_points']}"), ""
    return True, max(-0.9, min(0.9, rho)), why, caveat


#: The scorer markets in a reader's words.
_SCORE_WORDS = {"anytime_td": "to score a touchdown", "anytime_goal": "to score a goal", "goals": "to score a goal"}
_SCORE_UNITS = {"anytime_td": "touchdowns", "anytime_goal": "goals", "goals": "goals"}


def score_words(mkt: str, side, line=None) -> str:
    """A scorer leg's words BY ITS SIDE AND LINE (7 December 2026; Ethan's Islanders–Avalanche screenshot: the report
    said "Bo Horvat to score a goal −230 FanDuel 75%", where the books had him to score at +170: the leg was his under
    0.5 goals, the books' "no", and every scorer leg was said as a yes). A no or an under is "not to score a goal"; a
    line past one ("over 1.5 goals") says its number, "to score 2+ goals" or "under 1.5 goals"."""
    down = str(side or "").strip().lower() in ("under", "no")
    try:
        ln = float(line) if line not in (None, "") else None
    except (TypeError, ValueError):
        ln = None
    if ln is not None and ln > 0.5:
        unit = _SCORE_UNITS.get(mkt, "goals")
        return f"under {ln:g} {unit}" if down else f"to score {int(ln) + 1}+ {unit}"
    return f"not {_SCORE_WORDS[mkt]}" if down else _SCORE_WORDS[mkt]


def pick_words(leg: dict) -> str:
    """"Malik Nabers over 4.5 receptions", "Cam Skattebo to score a
    touchdown", "Bo Horvat not to score a goal", "Giants −2.5" — a leg as
    the card says it."""
    mkt = str(leg.get("market") or "")
    who = str(leg.get("player") or "")
    if mkt in _SCORE_WORDS:
        return f"{who} {score_words(mkt, leg.get('side'), leg.get('line'))}"
    if leg.get("_game_leg"):
        return who
    side = str(leg.get("side") or "").strip().lower()
    line = leg.get("line")
    try:
        line_w = f"{float(line):g}" if line is not None else ""
    except (TypeError, ValueError):
        line_w = str(line)
    label = str(leg.get("market_label") or mkt.replace("_", " ")).lower()
    return " ".join(x for x in (who, side, line_w, label) if x)


def _odds_words(odds) -> str:
    try:
        o = int(float(odds))
    except (TypeError, ValueError):
        return ""
    return f"+{o}" if o > 0 else str(o)


def _price_words(dec: float) -> str:
    from .twoleg import american
    a = american(dec)
    return f"+{a}" if a > 0 else str(a)


def ticket(sport: str, legs: list[dict], game: dict | None, memo: dict | None = None) -> dict | None:
    """One parlay of two or three legs, or None when any pair conflicts.
    ``memo`` keeps each pair's link for the game (a pair is asked about in
    every trio it sits in)."""
    from . import parlays as P
    from .twoleg import american
    rhos, whys, caveats = {}, [], []
    opposed = False
    weight = link_weight(sport)
    for (i, a), (j, b) in itertools.combinations(enumerate(legs), 2):
        mk = (_leg_id(a), _leg_id(b))
        if memo is not None and mk in memo:
            fits, rho, why, cav = memo[mk]
        else:
            fits, rho, why, cav = pair_link(sport, a, b, game)
            if memo is not None:
                memo[mk] = (fits, rho, why, cav)
        if not fits:
            return None
        if rho > 0:
            rho *= weight                                   # the record's word on a positive link (LINK_FILE)
        rhos[(i, j)] = rho
        # THE SCRIPTS PULLING APART, SAID ONCE A TICKET (step AHY, 26 November 2026): each opposed pair said it
        # again ("Tucker Kraft needs GB chasing ...; Amon-Ra St. Brown needs DET chasing ... — the scripts pull
        # apart" for one pair, then for the next), under a "What it needs: a close game" that had said it already.
        # The pair's own caveat before it stays; the ticket says who needs which lead once, below.
        if cav and PULL_APART in cav:
            opposed = True
            at = cav.find(f"{a.get('player')} needs ")
            cav = cav[:at].rstrip("; ") if at >= 0 else ""
        if cav:
            caveats.append(cav)
        if why and abs(rho) >= 0.10:
            whys.append(f"{a.get('player')} and {b.get('player')}: {why}")
    ps = [float(l["p"]) for l in legs]
    indep = 1.0
    for p in ps:
        indep *= p
    if len(legs) == 2:
        joint = P.joint_two(ps[0], ps[1], rhos[(0, 1)])
    else:
        joint = P.joint_three(tuple(ps), (rhos[(0, 1)], rhos[(0, 2)], rhos[(1, 2)]))
    if not joint or joint <= 0:
        return None
    decs = [_dec(l.get("odds")) for l in legs]
    naive = None
    if all(decs):
        naive = 1.0
        for d in decs:
            naive *= d
    fair = 1.0 / joint
    take = fair * (1.0 + TAKE_EDGE)
    needs = [script_need(l, game) for l in legs]
    said, chance = script_words(needs, game, sport)
    if opposed:
        caveats.insert(0, pulled_apart(legs, needs))
    # Which way the whole ticket needs the game to go (`choose`: the tickets
    # a game posts are built to win together).
    lean_m = sum(n["margin"] for n in needs)
    lean_p = sum(n["points"] for n in needs)
    for l in legs:
        st = str(l.get("injury_status") or l.get("own_status") or "").upper()
        if st in ("QUESTIONABLE", "GTD", "DAY-TO-DAY"):
            caveats.append(f"{l.get('player')} is listed questionable — confirm they play before you bet it")
    # A leg against its player's read on the report, said with our number (step AIA, `read_against_words`).
    caveats += [w for w in (read_against_words(l) for l in legs) if w]
    # HELD TO THE BOOK'S CHANCE (step AAM, `book_capped`): each such leg said once, with ours beside it.
    held = [l for l in legs if l.get("p_own") is not None and l.get("p") is not None]
    if held:
        caveats.append("Each leg counts at the lower of our chance and the book's: " + "; ".join(
            f"{l.get('player')} {round(100 * float(l['p']))}% (ours {round(100 * float(l['p_own']))}%)"
            for l in held))
    # CAN A BOOK PAY IT? The most generous same-game price a book plausibly
    # quotes is the legs' product less the doctrine's best-case cut
    # (parlays.BEST_CASE_SGP_TAX); a ticket that needs more than that is
    # read for its read, not bet — their reports' "below that, there is no
    # edge, so pass or play singles".
    playable = None
    if naive:
        best = naive * (1.0 - P.BEST_CASE_SGP_TAX.get(len(legs), 0.12))
        playable = best >= take
        if not playable:
            caveats.append(f"The legs' own prices multiplied pay {_price_words(naive)}, short of the "
                           f"{_price_words(take)} this needs once a book takes its same-game cut — pass, or "
                           f"play the legs as singles, unless your book pays {_price_words(take)} or better")
    return {"legs": legs, "joint": round(joint, 4), "independent": round(indep, 4),
            "fair": american(fair), "fair_words": _price_words(fair),
            "take": american(take), "take_words": _price_words(take),
            "naive": american(naive) if naive else None,
            "naive_words": _price_words(naive) if naive else "",
            "naive_dec": round(naive, 4) if naive else None, "take_dec": round(take, 4),
            "ev_at_naive": round(joint * naive - 1.0, 4) if naive else None,
            "script": said, "script_chance": chance, "links": whys, "caveats": caveats,
            "need_margin": (lean_m > 0) - (lean_m < 0), "need_points": (lean_p > 0) - (lean_p < 0),
            "playable": playable, "staked": False, "stake_units": 0.0}


def _leg_id(l: dict) -> tuple:
    return (l.get("player"), l.get("market"), str(l.get("side") or "").upper(), l.get("line"))


#: What a published leg keeps: the card's words, the journal's keys, and a
#: scorer's research (`research`).
LEG_KEYS = ("player", "team", "opponent", "home", "away", "position", "market", "market_label", "side",
            "line", "odds", "book", "p", "why", "injury_status", "game_date", "research", "research_of",
            "research_points", "headshot",
            # Where the leg came from (SOURCE_RANK) and the book's chance for it:
            # the journal keeps both (parlayledger.log_game_parlays) so the
            # record can say which source's legs hit what they said.
            "pool", "fair",
            # Our own chance before the league's learned correction and the
            # share it was pulled by (engine/legfit), journaled so the
            # correction is learned on our number, never on itself.
            "p_raw", "fit_w", "fit_shift",
            # Our chance where the book's, lower, is the leg's (`book_capped`, step AAM).
            "p_own",
            # A leg that is neither the report's pick nor the Most Likely board's (`tickets_of`), or a stand-in scorer:
            # it fills out its own game's tickets, and no SGPX ticket posted later in the day takes it (engine/sgpx
            # `later_tickets`, 24 December 2026).
            "filler",
            # The book's chance at the leg's OWN line (twoleg._fair_line_of, step AAT): the one
            # `book_capped` holds it to, journaled beside `fair` (parlayledger, step AAU).
            "fair_line")


def slim(leg: dict) -> dict:
    """A leg as the board publishes it (LEG_KEYS)."""
    return {k: leg.get(k) for k in LEG_KEYS if leg.get(k) not in (None, "", [])}


def pulls_apart(t: dict, chosen: list) -> bool:
    """Whether ``t`` needs the game to go the other way from a ticket
    already chosen — one side ahead against the other, or points against a
    low score (`script_need`, summed over its legs)."""
    m, p = t.get("need_margin") or 0, t.get("need_points") or 0
    for c in chosen:
        cm, cp = c.get("need_margin") or 0, c.get("need_points") or 0
        if (m and cm and m != cm) or (p and cp and p != cp):
            return True
    return False


#: Said on a ticket the game could only fill by letting it pull against the
#: others.
APART_NOTE = ("This ticket needs the game to go a different way from the other tickets here, so it wins "
              "in a different game from them")


def _clubs(t: dict) -> set:
    """The clubs a ticket's legs belong to."""
    return {l.get("team") for l in t.get("legs") or [] if l.get("team")}


def one_club(t: dict) -> bool:
    """Whether every leg of a ticket is one club's."""
    return len(_clubs(t)) == 1 and len(t.get("legs") or []) >= 2


def _research_of(t: dict) -> int:
    return sum(int(l.get("research") or 0) for l in t.get("legs") or [])


def side_reason(t: dict, alt: dict | None, researched: bool = False) -> str:
    """Why a one-club ticket is posted (`choose`): the other club had no
    ticket that fitted, or this one is clearly the stronger read."""
    club = next(iter(_clubs(t)), "")
    # "Both legs here are NYG's", "Every leg here is NYG's": a two-leg ticket read "Both legs here is".
    every = "Both legs here are" if len(t.get("legs") or []) == 2 else "Every leg here is"
    if alt is None:
        return (f"{every} {club}'s: no ticket with the other side's picks fits this game "
                f"(none clears {LEG_FLOOR:.0%} and the rules with these)")
    if researched:
        return (f"{every} {club}'s: its research case is {_research_of(t) - _research_of(alt)} points "
                f"stronger than the best pair with a scorer from each side")
    return (f"{every} {club}'s: {(float(t['joint']) - float(alt['joint'])) * 100:.0f} points likelier "
            f"than the best ticket with both sides")


def side_record(conn) -> dict:
    """{kind: {"one"|"two": {"n", "won", "expected"}}} over every settled game
    parlay (engine/parlayledger: sources game_three and game_td, won or lost),
    a ticket one-club when its legs carry one team. ``expected`` is the sum
    of the chances the tickets were posted at."""
    rows = conn.execute(
        "SELECT p.id, p.source, p.status, p.modeled_joint, l.team FROM parlays p "
        "JOIN parlay_legs l ON l.parlay_id = p.id WHERE p.source IN (?, ?) AND p.status IN ('won', 'lost')",
        (SOURCES["three"], SOURCES["scorers"])).fetchall()
    tickets: dict = {}
    for pid, src, status, joint, team in rows:
        t = tickets.setdefault(pid, {"src": src, "won": status == "won", "joint": joint, "teams": set()})
        if team:
            t["teams"].add(str(team))
    out: dict = {}
    for t in tickets.values():
        if t["joint"] is None or not t["teams"]:
            continue
        kind = "three" if t["src"] == SOURCES["three"] else "scorers"
        g = out.setdefault(kind, {}).setdefault("one" if len(t["teams"]) == 1 else "two",
                                                 {"n": 0, "won": 0, "expected": 0.0})
        g["n"] += 1
        g["won"] += int(t["won"])
        g["expected"] = round(g["expected"] + float(t["joint"]), 4)
    return out


def fit_side_bar(conn, write: bool = True) -> dict:
    """The one-club bar the record supports (see SIDE_MIN_N): {"three":
    {"bar", "fitted", "why", ...}, "scorers": {...}, "record": side_record}.
    Written to the models directory (SIDE_BAR_FILE) for `side_bar`."""
    import datetime as _dt
    rec = side_record(conn)
    out: dict = {"fitted_at": _dt.datetime.now().isoformat(timespec="seconds"), "record": rec}
    for kind, base, (lo, hi) in (("three", SIDE_EDGE, SIDE_EDGE_RANGE), ("scorers", SIDE_RESEARCH, SIDE_RESEARCH_RANGE)):
        one, two = (rec.get(kind) or {}).get("one") or {}, (rec.get(kind) or {}).get("two") or {}
        n1, n2 = int(one.get("n") or 0), int(two.get("n") or 0)
        e1, e2 = float(one.get("expected") or 0), float(two.get("expected") or 0)
        if n1 < SIDE_MIN_N or n2 < SIDE_MIN_N or e1 <= 0 or e2 <= 0 or not two.get("won"):
            out[kind] = {"bar": base, "fitted": False,
                         "why": f"waiting on the record: {n1} one-club and {n2} two-club ticket(s) settled, "
                                f"{SIDE_MIN_N} of each needed"}
            continue
        q = (one["won"] / e1) / (two["won"] / e2)
        qs = 1.0 + (q - 1.0) * n1 / (n1 + SIDE_PRIOR_N)
        if kind == "three":
            bar = round(min(max(SIDE_EDGE + (e1 / n1) * (1.0 - qs), lo), hi), 3)
        else:
            bar = int(min(max(SIDE_RESEARCH + round((1.0 - qs) * 10), lo), hi))
        out[kind] = {"bar": bar, "fitted": True, "q": round(q, 3), "q_shrunk": round(qs, 3),
                     "why": f"one-club tickets hit {one['won'] / e1:.0%} of their posted chance over {n1}, "
                            f"two-club {two['won'] / e2:.0%} over {n2}"}
    if write:
        import json as _json
        import os as _os
        from . import modelstate
        p = modelstate.path(SIDE_BAR_FILE)
        _os.makedirs(_os.path.dirname(p) or ".", exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            _json.dump(out, f, indent=1, sort_keys=True)
        _os.replace(tmp, p)
    return out


def link_pairs(conn) -> list:
    """Every pair of legs our links say move together, once each, from every graded game parlay: [(sport, game, what
    the link adds to both hitting, the two legs' misses from their own chances multiplied, the spread of that if they
    were unrelated)]. Read off the legs themselves (parlay_legs), so it does not matter whether the ticket's chance
    counted the link when it was posted; a pair on three tickets is one pair."""
    from . import parlays as P
    from . import parlayledger as PL
    PL.ensure_schema(conn)
    kinds = tuple(dict.fromkeys(SOURCES.values()))
    rows = conn.execute(
        "SELECT p.id, p.sport, p.date, p.grade, l.player, l.team, l.market, l.side, l.line, l.p_final, l.status "
        "FROM parlays p JOIN parlay_legs l ON l.parlay_id = p.id "
        f"WHERE p.source IN ({','.join('?' * len(kinds))}) AND p.status IN ('won', 'lost') "
        "AND l.status IN ('won', 'lost') AND l.p_final > 0 AND l.p_final < 1 ORDER BY p.id, l.leg_no", kinds).fetchall()
    tickets: dict = {}
    for pid, sport, date, grade, player, team, market, side, line, p, status in rows:
        # THE GAME'S TWO CLUBS, off its own name ("AWAY@HOME"): a leg journals its player's club alone, and without them
        # two men on opposite sides read as men of two games, with no link (parlays.game_key). Seven linked pairs in ten.
        away, _at, home = str(grade or "").partition("@")
        tickets.setdefault(pid, []).append({
            "sport": str(sport or "").lower(), "game": (str(sport or "").lower(), str(date), str(grade)),
            "player": player, "team": team, "home": home, "away": away, "market": market, "side": side, "line": line,
            "p": float(p), "won": status == "won"})
    seen, out = set(), []
    for legs in tickets.values():
        for a, b in itertools.combinations(legs, 2):
            key = (a["game"], frozenset((x["player"], x["market"], x["side"]) for x in (a, b)))
            if key in seen:
                continue
            seen.add(key)
            fits, rho, _why, _cav = pair_link(a["sport"], a, b, None)
            if not fits or rho <= 0:
                continue
            pa, pb = a["p"], b["p"]
            out.append((a["sport"], a["game"], P.joint_two(pa, pb, rho) - pa * pb,
                        (a["won"] - pa) * (b["won"] - pb), pa * (1 - pa) * pb * (1 - pb)))
    return out


def link_measured(pairs: list) -> dict:
    """{"n", "measured", "se", "weight", "fitted", "why"}: the share of our links the graded pairs showed (1 is all of
    it, 0 is legs that have nothing to do with each other), its error by game, and the weight that earns: the share
    less one error, held to 0..1, nothing under LINK_MIN_PAIRS pairs."""
    n, info = len(pairs), sum(lift * lift / v for _s, _g, lift, _y, v in pairs)
    if n < LINK_MIN_PAIRS or info <= 0:
        return {"n": n, "weight": LINK_WEIGHT_DEFAULT, "fitted": False,
                "why": f"waiting on the record: {n} linked pair(s) of legs settled, {LINK_MIN_PAIRS} needed"}
    share = sum(lift * y / v for _s, _g, lift, y, v in pairs) / info
    off: dict = {}
    for _s, game, lift, y, v in pairs:
        off[game] = off.get(game, 0.0) + lift * (y - share * lift) / v
    se = sum(x * x for x in off.values()) ** 0.5 / info
    w = min(max(share - se, 0.0), 1.0)
    return {"n": n, "measured": round(share, 3), "se": round(se, 3), "weight": round(w, 3), "fitted": True,
            "why": f"{n} linked pairs of legs showed {share:.0%} of the link we say, give or take {se:.0%}"}


def fit_link_weight(conn, write: bool = True) -> dict:
    """The weight a positive link between two legs carries in each league's tickets, as the record supports it
    (LINK_FILE): {"weight": the default, "leagues": {sport: `link_measured`}}. Written to the models directory for
    `link_weight`, which counts a league's own only while engine/parlayplan's ``league_links`` is on.

    IT COULD NEVER LEARN BEFORE (29 December 2026): it read the tickets whose posted chance counted a link, and with
    the weight at 0 no ticket's did, so the last one it saw was built on 19 November. It reads the pairs of legs now
    (`link_pairs`). And one number stood for every league, when football's links are real and basketball's are not."""
    import datetime as _dt
    pairs = link_pairs(conn)
    out = {"fitted_at": _dt.datetime.now().isoformat(timespec="seconds"), "weight": LINK_WEIGHT_DEFAULT,
           "n": len(pairs), "leagues": {s: link_measured([x for x in pairs if x[0] == s])
                                        for s in sorted({x[0] for x in pairs})}}
    if write:
        import json as _json
        import os as _os
        from . import modelstate
        path = modelstate.path(LINK_FILE)
        _os.makedirs(_os.path.dirname(path) or ".", exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            _json.dump(out, f, indent=1, sort_keys=True)
        _os.replace(tmp, path)
    return out


_LINK: dict = {}
#: Why the link's fit on file could not be read, in this process; None when it
#: was read or there is none yet. The build log says it beside the weight.
LINK_ERROR: str | None = None


def link_weight(sport: str = "") -> float:
    """The weight in force (`fit_link_weight`): the one on file, else
    LINK_WEIGHT_DEFAULT; read once per change of the file. A league's own
    (``sport``) counts only while engine/parlayplan's ``league_links`` is on.
    No file is the ordinary state before the first fit, and quiet; a file
    that cannot be read gives the default too, so it is SAID: printed once a
    process and kept in LINK_ERROR, which the build log shows."""
    global LINK_ERROR
    try:
        import json as _json
        import os as _os
        from . import modelstate
        path = modelstate.path(LINK_FILE)
        try:
            key = (path, _os.stat(path).st_mtime_ns)
        except FileNotFoundError:
            LINK_ERROR = None
            _LINK.clear()
            return LINK_WEIGHT_DEFAULT
        if _LINK.get("key") != key:
            with open(path, encoding="utf-8") as f:
                _LINK.update(key=key, data=_json.load(f))
        data = _LINK.get("data") or {}
        w = float(data.get("weight", LINK_WEIGHT_DEFAULT))
        own = (data.get("leagues") or {}).get(str(sport or "").lower())
        if own:
            from . import parlayplan
            if parlayplan.on("league_links"):
                w = float(own.get("weight", w))
        LINK_ERROR = None
        return min(max(w, 0.0), 1.0)
    except Exception as exc:                                 # noqa: BLE001
        why = f"{type(exc).__name__}: {exc}"
        if LINK_ERROR != why:
            print(f"  ⚠️ the parlay legs' link weight could not be read ({why}); {LINK_WEIGHT_DEFAULT} is in force")
        LINK_ERROR = why
        return LINK_WEIGHT_DEFAULT


def link_weights() -> dict:
    """{league: the weight its own record earned}, as last fitted, whether or not they are in force."""
    link_weight()
    return {s: x.get("weight", LINK_WEIGHT_DEFAULT) for s, x in ((_LINK.get("data") or {}).get("leagues") or {}).items()}


_SIDE_BAR: dict = {}
#: Why the fit on file could not be read, in this process; None when it was
#: read or there is none yet. The build log says it beside the bar (`summary`).
SIDE_BAR_ERROR: str | None = None


def _leg_fit_census(sport: str) -> dict:
    try:
        from . import legfit
        return legfit.census(sport)
    except Exception as exc:                                 # noqa: BLE001
        return {"error": f"{type(exc).__name__}: {exc}"}


def side_bar() -> tuple:
    """(edge, research points, fitted) in force: the record's fit
    (`fit_side_bar`) where one is on file, else SIDE_EDGE and SIDE_RESEARCH;
    always inside the ranges. Read once per change of the file. No file is
    the ordinary state before the first fit, and quiet; a file that cannot be
    read gives the defaults too, so it is SAID: printed once a process and
    kept in SIDE_BAR_ERROR, which the build log shows."""
    global SIDE_BAR_ERROR
    try:
        import json as _json
        import os as _os
        from . import modelstate
        p = modelstate.path(SIDE_BAR_FILE)
        try:
            key = (p, _os.stat(p).st_mtime_ns)
        except FileNotFoundError:
            SIDE_BAR_ERROR = None
            return SIDE_EDGE, SIDE_RESEARCH, False
        if _SIDE_BAR.get("key") != key:
            with open(p, encoding="utf-8") as f:
                _SIDE_BAR.update(key=key, data=_json.load(f))
        d = _SIDE_BAR["data"]
        three, pairs = d.get("three") or {}, d.get("scorers") or {}
        e = min(max(float(three["bar"]), SIDE_EDGE_RANGE[0]), SIDE_EDGE_RANGE[1]) if three.get("fitted") else SIDE_EDGE
        r = (int(min(max(int(pairs["bar"]), SIDE_RESEARCH_RANGE[0]), SIDE_RESEARCH_RANGE[1]))
             if pairs.get("fitted") else SIDE_RESEARCH)
        SIDE_BAR_ERROR = None
        return e, r, bool(three.get("fitted") or pairs.get("fitted"))
    except Exception as exc:                                 # noqa: BLE001
        why = f"{type(exc).__name__}: {exc}"
        if SIDE_BAR_ERROR != why:
            print(f"  ⚠️ the one-club bar's fit could not be read ({why}); the defaults are in force")
        SIDE_BAR_ERROR = why
        return SIDE_EDGE, SIDE_RESEARCH, False


def choose(tickets: list[dict], n: int, rank=None, researched: bool = False,
           shared: tuple = (MAX_SHARED, None), keep=None, prior: dict | None = None,
           cover: set | None = None, most: int = MAX_USES, over: int = 0) -> list[dict]:
    """``n`` of ``tickets`` (`_choose`), and with ``keep`` the tickets the game
    posted last build first, in their order (`ident`). ``most``: how many of
    them a leg may ride (LAST_USES on a short game's last step). ``over``: how
    many more than that of all the game's tickets, where they are capped (PAST_CAP).

    A POSTED TICKET STAYS UNTIL A LEG BREAKS (ZQ, 2026-11-20). Ethan, on rows
    reading "Parlays 0 of 28" and "1 of 42": "why do we have 30 parlays being
    made per game?? There should only be 3 parlays made per game". Every build
    chose a game's tickets afresh, so a line moving a point reordered them and
    the board posted another set: one NFL game posted 19 versions of its
    three-leg tickets between Thursday and Sunday. A ticket posted last build
    is posted again while it is still one this build would make (each leg
    still a leg here, at a real book and its floor, the ticket clearing its own
    and fitting the others: in ``tickets``), at the books' current numbers;
    only the places it leaves are chosen afresh. A one-club ticket stays while
    it is still the likelier read at all (it was posted clearly the likelier,
    SIDE_EDGE). Never fewer tickets than a fresh choice makes, nor more that
    pull against the others (APART_NOTE: the tickets are built to win
    together first)."""
    got = _choose(tickets, n, rank, researched, shared, prior=prior, cover=cover, most=most, over=over)
    if keep:
        mine = _choose(tickets, n, rank, researched, shared, keep, prior=prior, cover=cover, most=most, over=over)
        apart = lambda ts: sum(APART_NOTE in (t.get("caveats") or []) for t in ts)   # noqa: E731
        if len(mine) >= len(got) and apart(mine) <= apart(got):
            return mine
    return got


def choose_all(tickets: list[dict], n: int, keep=None, **kw) -> list[dict]:
    """`choose`, and where a place is still empty, once more with a leg on one more of them (ALWAYS THREE), what it
    had chosen first."""
    got = choose(tickets, n, keep=keep, **kw)
    if len(got) < n and always_three_on():
        wide = choose(tickets, n, keep=list(keep or []) + [ident(t) for t in got], most=LAST_USES, **kw)
        if len(wide) > len(got):
            return wide
    return got


def ident(t: dict) -> tuple:
    """A ticket's identity from one build to the next: each leg's player,
    market and side, the line left out. A line the books move is the same bet
    at the book's new number; a different player, market or side is another."""
    return tuple(sorted((str(l.get("player") or ""), str(l.get("market") or ""),
                         str(l.get("side") or "").upper()) for l in t.get("legs") or [] if isinstance(l, dict)))


def _choose(tickets: list[dict], n: int, rank=None, researched: bool = False,
            shared: tuple = (MAX_SHARED, None), keep=(), prior: dict | None = None,
            cover: set | None = None, most: int = MAX_USES, over: int = 0) -> list[dict]:
    """The likeliest first (or by ``rank``, a sort key — the scorer pairs'
    research, `_by_research`); each next one shares at most MAX_SHARED legs
    with every ticket already chosen, and no leg rides on more than
    MAX_USES of them. A second pass, when the first leaves fewer than
    ``n``, lets a ticket share all but one leg. ``shared`` is those passes:
    (0,) for tickets that may share no leg at all.

    BUILT TO WIN TOGETHER (Ethan's NFL Bet checking chats, 2026-10-25: "can
    both of these tickets hit in both situations? … We want to make sure both
    tickets win"; 2026-11-08: "I don't want to build them to where if one
    parlay wins, the other parlay can't win"). No ticket that pulls the game
    the other way from one already chosen (`pulls_apart`) — until the game
    has no other way to fill its tickets, and then the ticket says so.

    BOTH SIDES (SIDE_EDGE): a ticket all of one club's is taken only when no
    two-club ticket fits in its place, or it is clearly the stronger read
    than the best one that does and fewer than ONE_SIDED_MAX one-club
    tickets are chosen; it says which (`side_reason`). ``researched``: the
    tickets are scorer pairs ranked on their research, and the stronger read
    is SIDE_RESEARCH more research points. ``keep``: the identities posted
    last build (`choose`), tried first in their order. ``prior``: how many of
    the game's other tickets each leg rides already (`game_uses`, step ABG),
    so none rides more than GAME_CAP_USES of them all. ``cover``: the
    report's picks (`_leg_id`s) the tickets are spread across (RPCOVER1): while
    one of them rides no chosen ticket, the likeliest fitting ticket that puts
    one on is taken ahead of a likelier one that only rides the same picks
    again."""
    ranked = sorted(tickets, key=rank or (lambda t: (-t["joint"], -(t.get("ev_at_naive") or -9))))
    held: set = set()
    if keep:
        where = {}
        for i, k in enumerate(keep):
            where.setdefault(tuple(tuple(x) for x in k), i)
        first: dict = {}
        for t in ranked:
            i = where.get(ident(t))
            if i is not None and i not in first:
                first[i] = t
        held = {id(t) for t in first.values()}
        ranked = [first[i] for i in sorted(first)] + [t for t in ranked if id(t) not in held]
    edge, rbar, _fitted = side_bar()

    def clearly(t: dict, alt: dict) -> bool:
        if researched:
            return _research_of(t) - _research_of(alt) >= rbar
        return float(t["joint"]) - float(alt["joint"]) >= edge - 1e-9

    def still_ahead(t: dict, alt: dict) -> bool:
        # A posted one-club ticket: kept while it is the likelier read at all.
        if id(t) not in held:
            return False
        if researched:
            return _research_of(t) > _research_of(alt)
        return float(t["joint"]) > float(alt["joint"])

    def pick(together: bool) -> tuple:
        out: list = []
        uses: dict = {}
        capped: dict = dict(prior or {})
        why: dict = {}

        def fits(t: dict, limit) -> bool:
            ids = {_leg_id(l) for l in t["legs"]}
            lim = limit if limit is not None else len(ids) - 1
            if any(len(ids & {_leg_id(l) for l in c["legs"]}) > lim for c in out):
                return False
            if any(uses.get(i, 0) >= most for i in ids):
                return False
            # …nor more than GAME_CAP_USES of the game's tickets in every list (step ABG; one more where ``most`` is, and
            # ``over`` more for a place nothing else fills).
            if prior is not None and any(capped.get(_cap_key(l), 0) >= GAME_CAP_USES + most - MAX_USES + over
                                         for l in t["legs"]):
                return False
            return not (together and pulls_apart(t, out))
        # The posted tickets first, under the loosest pass they could have been
        # posted in (the last of ``shared``), so a new ticket that fits a
        # stricter pass never takes a place one of them still holds.
        stages = ([(shared[-1], True)] if held else []) + [(lim, False) for lim in shared]

        def take(t: dict) -> None:
            out.append(t)
            for i in {_leg_id(l) for l in t["legs"]}:
                uses[i] = uses.get(i, 0) + 1
            for k in {_cap_key(l) for l in t["legs"]}:
                capped[k] = capped.get(k, 0) + 1

        def allowed(t: dict, lim) -> bool:
            # A one-club ticket only where no two-club one fits in its place, or it is clearly the stronger read.
            if not one_club(t):
                return True
            alt = next((m for m in ranked if m not in out and not one_club(m) and fits(m, lim)), None)
            if alt is not None and (sum(map(one_club, out)) >= ONE_SIDED_MAX
                                    or not (clearly(t, alt) or still_ahead(t, alt))):
                return False
            why[id(t)] = side_reason(t, alt, researched)
            return True
        for lim, only_held in stages:
            if cover and not only_held:
                # SPREAD OVER THE REPORT'S PICKS (RPCOVER1): the likeliest fitting ticket that puts one of the
                # report's picks on no ticket yet first, the likeliest fitting one when none does.
                while len(out) < n:
                    rides = {_leg_id(l) for c in out for l in c["legs"]}
                    fresh = lambda t: bool({_leg_id(l) for l in t["legs"]} & (cover - rides))  # noqa: E731
                    cands = [t for t in ranked if t not in out and fits(t, lim)]
                    order = [t for t in cands if fresh(t)] + [t for t in cands if not fresh(t)]
                    t = next((t for t in order if allowed(t, lim)), None)
                    if t is None:
                        break
                    take(t)
                if len(out) >= n:
                    return out, why
                continue
            for t in ranked:
                if len(out) >= n:
                    return out, why
                if only_held and id(t) not in held:
                    continue
                if t in out or not fits(t, lim):
                    continue
                if not allowed(t, lim):
                    continue
                take(t)
        return out, why
    together, why_t = pick(True)
    loose, why_l = pick(False) if len(together) < n else (together, why_t)
    side = lambda t, why: (dict(t, caveats=list(t.get("caveats") or []) + [why[id(t)]], one_club=True)  # noqa: E731
                           if id(t) in why else t)
    if len(together) >= len(loose):
        return [side(t, why_t) for t in together]
    # The game cannot fill its tickets so they all win together: the old
    # choice, and each ticket that pulls against an earlier one says so.
    out: list = []
    for t in loose:
        c = side(t, why_l)
        out.append(dict(c, caveats=list(c.get("caveats") or []) + [APART_NOTE]) if pulls_apart(t, out) else c)
    return out


#: What the injury report may say of a man who takes another's place on a ticket (`backups`).
STAND_IN_OK = ("", "ACTIVE", "AVAILABLE", "PROBABLE", "HEALTHY")


def stands_beside(sport: str, leg: dict, rest: list[dict], game: dict | None) -> bool:
    """Whether a leg fits beside each of ``rest`` with nothing said against it: no pair a ticket refuses, and no two that
    do best with opposite results (off the measured numbers where the league has them, engine/scriptodds.apart_words, as
    the ticket's own card reads it; else by the game script each needs)."""
    from . import scriptodds as K
    sh = K.shares(sport, game) if K.on() and game else None
    for r in rest:
        ok, _rho, _why, caveat = pair_link(sport, leg, r, game)
        if not ok or (K.apart_words(sport, [leg, r], sh) if sh else PULL_APART in str(caveat)):
            return False
    return True


def backups(sport: str, t: dict, pool: list[dict], game: dict | None) -> list[dict]:
    """For each leg, the likeliest leg off the ticket that fits the other
    legs in its place: {"for", "leg"}.

    ANOTHER MAN, WHO CAN PLAY AND WANTS THE SAME GAME (29 December 2026). A backup is read when a man is ruled out, and
    the likeliest leg left could be another bet on that very man, one listed as questionable himself, or a back who does
    best with the other side ahead. The man himself never is; one with neither of the others against him comes first;
    with none, the likeliest that fits, as before."""
    from .gameresults import norm
    out = []
    ids = {_leg_id(l) for l in t["legs"]}
    man = lambda l: norm(str(l.get("player") or ""))                                                 # noqa: E731
    likeliest = [c for c in sorted(pool, key=lambda l: -float(l["p"])) if _leg_id(c) not in ids]
    for i, leg in enumerate(t["legs"]):
        rest = [l for j, l in enumerate(t["legs"]) if j != i]
        best = None
        for cand in likeliest:
            if man(cand) == man(leg) or not all(pair_link(sport, cand, r, game)[0] for r in rest):
                continue
            best = best or cand
            if str(cand.get("injury_status") or "").strip().upper() in STAND_IN_OK and stands_beside(sport, cand, rest, game):
                best = cand
                break
        if best is not None:
            out.append({"for": leg.get("player"), "leg": best})
    return out


# --- a ticket's class, and the one book that prices it (v3.1 sections 10 and 1) ----------------
#: SAFE / BALANCED / POP (step AAB, 2026-11-20; Ethan: yes). Their own
#: instructions class each two-leg ticket (NFL Prop Bot v3.1, section 10):
#: "SAFE: 2 legs, each 64%+ and Green, joint 40%+ after correlation ...
#: BALANCED: 2 legs, each 60%+, at least one Green, joint 36%+ ... POP: ...
#: joint 25%+." The site says the same on each player-prop ticket, by the same
#: bars, whatever its size: a three-leg ticket is seldom better than a Pop,
#: which is what three legs are (their honest targets: "2-leg parlays 37-45%,
#: 3-leg 25-30%"). Under Pop's bar a ticket is a long shot and says so.
#:
#: "Green" is the leg's price grade (engine/pricegrade), read only where the
#: league grades its prices (the NBA and hockey). Football's numbers are tied
#: to their prices, so no football leg can sit over its price and the Green
#: half of each bar has nothing to read there: football's classes stand on the
#: chances alone. A touchdown or goal-scorer pair is not classed (v3.1 keeps
#: touchdown tickets apart; a pair says its own rule, `card`).
#:
#: A label: no ticket is built, kept or dropped by it, and the record says how
#: each class has done (parlayledger ``by_class``, from the legs it journaled).
#:
#: THE NBA'S TOO, SINCE ITS LEGS COUNT AT THE BOOK'S CHANCE (step AAR, 21 November
#: 2026). Step AAM put the NBA's legs at the lower of our chance and the book's
#: fair one, which sits under the price's own break-even by the book's cut:
#: almost no NBA leg could grade Green after it, so almost no NBA ticket could
#: be Safe or Balanced, nor an NBA two-leg ticket a Top parlay on Best Parlays.
#: Its classes now stand on the chances alone, as football's do (`book_tied`).
#: Before AAM the NBA's two-leg Safe tickets, every leg Green on our own number,
#: went 3 of 18 where we said 51%, its Balanced 11 of 14 (said 48%): Green on our
#: number marked legs we rated over the book, the ones AAM found overrated. The
#: pick's own price grade (pricegrade.stamp) is untouched. Hockey's legs are not
#: capped, and its classes still read the grade.
CLASS_SAFE_LEG, CLASS_BALANCED_LEG = 0.64, 0.60
CLASS_SAFE_JOINT, CLASS_BALANCED_JOINT, CLASS_POP_JOINT = 0.40, 0.36, 0.25
CLASSES = ("safe", "balanced", "pop", "long")
CLASS_WORDS = {"safe": "Safe", "balanced": "Balanced", "pop": "Pop", "long": "Long shot"}
#: The lists a game's classed tickets sit in (its player-prop tickets).
CLASS_LISTS = ("threes", "twos")


def ticket_class(sport: str, t: dict) -> dict:
    """``{"class", "label", "why"}`` for a player-prop ticket: Safe, Balanced, Pop or a long shot by
    v3.1's bars (CLASS_*), with the reason it is not the class above. ``t`` needs its legs' chances
    (``p``), its joint chance and, where the league grades prices, its legs' prices."""
    from . import pricegrade
    legs = [l for l in (t or {}).get("legs") or [] if isinstance(l, dict)]
    ps = [float(l.get("p") or 0.0) for l in legs]
    joint = float((t or {}).get("joint") or 0.0)
    # Where a leg counts at the lower of our chance and the book's (`book_capped`, step AAM) it can
    # never sit over its price, as in football: the classes stand on the chances alone (step AAR).
    graded = pricegrade.on(sport) and not book_tied(sport)
    green = [pricegrade.grade_of(l.get("p"), l.get("odds")) == "green" for l in legs] if graded else []
    low = min(ps) if ps else 0.0

    def short(leg_bar, joint_bar, greens_ok, greens_words):
        # Why a ticket is not of a class: each bar it misses, in the order the class states them.
        out = []
        if low < leg_bar:
            out.append(f"a leg under {leg_bar:.0%}")
        if joint < joint_bar:
            out.append(f"under {joint_bar:.0%} together")
        if graded and not greens_ok:
            out.append(greens_words)
        return out
    not_safe = short(CLASS_SAFE_LEG, CLASS_SAFE_JOINT, all(green), "not every leg at a Green price")
    not_bal = short(CLASS_BALANCED_LEG, CLASS_BALANCED_JOINT, any(green), "no leg at a Green price")
    if not legs:
        return {}
    if not not_safe:
        cls = "safe"
        why = (f"every leg {CLASS_SAFE_LEG:.0%} or better" + (" at a Green price" if graded else "")
               + f", {joint:.0%} together")
    elif not not_bal:
        cls = "balanced"
        why = (f"every leg {CLASS_BALANCED_LEG:.0%} or better" + (", one at a Green price" if graded else "")
               + f", {joint:.0%} together. Not Safe: {_and(not_safe)}")
    elif joint >= CLASS_POP_JOINT:
        cls = "pop"
        why = f"{joint:.0%} together. Not Balanced: {_and(not_bal)}"
    else:
        cls = "long"
        why = f"{joint:.0%} together, under the {CLASS_POP_JOINT:.0%} a Pop ticket needs"
    return {"class": cls, "label": CLASS_WORDS[cls], "why": f"{CLASS_WORDS[cls]}: {why}"}


#: ONE BOOK THAT PRICES EVERY LEG (v3.1 section 1: "Every leg of a ticket must
#: be on one book"). A same-game parlay is placed at one book, and a ticket's
#: legs each show the best price across the books, so a ticket says which one
#: book has every leg at its number (the one that pays most on them), or that
#: none in our pull does. Read off every book's quote on the board's prop rows
#: and on its pick rows, which carry their own (engine/sliplive.quote_index's
#: shape); never a sharp book's, which nobody here can bet (odds.is_sharp_book).
#: "None does" is said only of a ticket whose every leg has its books' quotes
#: on file.
#:
#: A PICK CARRIED AT ITS POSTED NUMBER (step AAE, 2026-11-21). A Most Likely
#: pick stays up at the number, price and book it was posted at while the
#: books move (engine/likely `lock`: "The number, the price and the book stay
#: as posted"), and a leg made from it carries those. So:
#:
#:   * a carried pick's own book and price is the one it went up at, never a
#:     quote today (step AAD counted every leg's own book as a quote);
#:   * a ticket with a leg no book lists now says so in the line's place: it
#:     cannot be placed as written, which leg, and the nearest number a book
#:     has (`one_book` ``gone``), as the pick's own card does
#:     (web/js/app.js likelyNowHTML);
#:   * a ticket not posted before takes no such leg, nor does a backup
#:     (`tickets_of`); one already posted stays, as `choose` keeps it.
#:
#: A leg priced on this build still counts its own book and price: its row is
#: this build's, so that quote is today's whatever else is on file.
#:
#: WHAT THE COUNTS SAID. The first board to count the legs (20 November, the
#: heartbeat's ``one_book_legs``) had 35 of the NFL's 165 with their prop on
#: file and no book at their number. AAE took those for carried picks; its own
#: count (``unlisted``) read 0 on the live board with the same 35 unquoted. One
#: cause was then found and fixed (step AAF): the quote index kept one quote a
#: book and number, a ladder's rung replacing the main line, and a ladder is
#: mostly the over alone, so an under's price was lost
#: (engine/sliplive.quote_index): 3 of the 35. The heartbeat was then made to
#: count each such leg's kind (`leg_gap`, step AAG), and the 32 left were 28
#: anytime-touchdown legs, which carry no line, and 4 moneylines: legs no stat
#: ticket should hold (SCORERS_APART, GAME_LINE_MARKETS, step AAH).
_QUOTES: dict = {}
#: The board's lists whose rows carry every book's quotes (`all_lines`, `alt_lines`); the matchup
#: picks' rows sit a game deep (engine/matchpicks: ``{"game", "td": [...], "props": [...]}``).
QUOTE_LISTS = ("recommendations", "most_likely", "matchup_picks")
#: Where a leg's books stand (`leg_quoted`), in the heartbeat's order.
LEG_QUOTES = ("quoted", "unlisted", "no_quote", "no_row")


def _board_reads(board: dict) -> dict:
    """The board's quotes and its carried picks, read once a board (and again when its lists change).
    Never raises: a list it cannot read is left empty, and the carried picks' failure is kept under
    ``error`` for `mark_unlisted` to say."""
    if not isinstance(board, dict):
        return {"index": {}, "carried": {}}
    lb = board.get("likely_board")
    lists = [board.get(k) if isinstance(board.get(k), list) else [] for k in QUOTE_LISTS]
    lists.append(lb.get("rows") if isinstance(lb, dict) and isinstance(lb.get("rows"), list) else [])
    # Read again when a list is another list, grows, or has a row swapped for another (the rows' own
    # identities, summed: a build replaces a posted pick's row in place, engine/likely `lock`).
    key = (id(board),) + tuple((id(x) if x else 0, len(x), sum(map(id, x))) for x in lists)
    if _QUOTES.get("key") != key:
        rows = [r for x in lists for r in x if isinstance(r, dict)]
        # (The matchup picks are listed a game at a time: its touchdown rows and its prop rows.)
        rows += [r for g in lists[QUOTE_LISTS.index("matchup_picks")] if isinstance(g, dict)
                 for k in ("td", "props") for r in g.get(k) or [] if isinstance(r, dict)]
        idx: dict = {}
        if rows:
            from . import sliplive
            try:
                idx = sliplive.quote_index({"recommendations": rows})
            except Exception:                                # noqa: BLE001
                idx = {}
        carried: dict = {}
        error = None
        try:
            for r in rows:
                if r.get("locked") and r.get("player") and (r.get("kind") or "prop") == "prop":
                    carried.setdefault(_pick_key(r), r)
        except Exception as exc:                             # noqa: BLE001
            carried, error = {}, f"{type(exc).__name__}: {exc}"
        # The props the build's own prop rows quote (`leg_gap`: a pick row carries no book's list).
        props: set = set()
        try:
            from .sliplive import _key as name_key
            props = {(name_key(r.get("player")), r.get("market")) for r in lists[0] if isinstance(r, dict)
                     and (r.get("all_lines") or r.get("alt_lines"))}
        except Exception:                                    # noqa: BLE001
            props = set()
        _QUOTES.clear()
        _QUOTES.update(key=key, board=board, index=idx, carried=carried, error=error, props=props)
    return _QUOTES


def quote_index(board: dict) -> dict:
    """Every book's number on every prop the board priced: off its prop rows and its pick rows
    (QUOTE_LISTS, the one board's rows), in sliplive.quote_index's shape."""
    return _board_reads(board)["index"]


def carried_picks(board: dict) -> dict:
    """``{pick key: row}``: the Most Likely picks posted on an earlier build and carried at the number
    they went up at (engine/likely `lock`, a row's ``locked``)."""
    return _board_reads(board)["carried"]


def leg_quoted(leg: dict, index: dict, carried: dict | None = None) -> str:
    """Where a leg's books stand (LEG_QUOTES): "quoted" (a book quotes its number on its side now),
    "unlisted" (a pick carried at its posted number, which no book lists now), "no_quote" (its prop is
    on file, no book at this number and side) or "no_row" (its prop is not on file)."""
    from .sliplive import _key as name_key
    if (name_key((leg or {}).get("player")), (leg or {}).get("market")) not in (index or {}):
        return "no_row"
    if book_prices(leg, index):
        return "quoted"
    return "unlisted" if carried and _pick_key(leg) in carried else "no_quote"


#: WHY A LEG WITH ITS PROP ON FILE HAS NO BOOK AT ITS NUMBER (`leg_gap`), counted
#: on the heartbeat so the cause is read, not guessed. Step AAE guessed picks
#: carried at a posted number (its count read 0) and step AAF found an under's
#: price lost to its book's ladder (3 of the NFL's 35 legs); 32 were left.
LEG_GAPS = ("no_prop_row", "no_lines", "sharp_only", "other_side", "other_numbers", "side_unpriced", "error")


def leg_gap(leg: dict, board: dict) -> dict | None:
    """For a leg `leg_quoted` reads "no_quote": ``{"why", "near"}``. ``why`` (LEG_GAPS): the build's
    own prop rows hold no quote list for its prop ("no_prop_row": only a pick row carries it); its
    prop's rows list no price at all ("no_lines"); its number and side are priced by a sharp book
    alone ("sharp_only"); its number is priced on the other side only ("other_side"); its side is
    priced at other numbers only ("other_numbers", with ``near`` how far the nearest is); or no book a
    reader can bet prices its side anywhere ("side_unpriced"). None for a leg a book quotes. Never
    raises: a leg it cannot read is counted as "error", which no leg with a book reads as."""
    try:
        from .sliplive import _key as name_key
        reads = _board_reads(board)
        index = reads["index"]
        key = (name_key((leg or {}).get("player")), (leg or {}).get("market"))
        if key not in index or book_prices(leg, index):
            return None
        line = float(_leg_line(leg))
        if key not in (reads.get("props") or ()):
            return {"why": "no_prop_row"}
        quotes = index[key].get("quotes") or []
        if not quotes:
            return {"why": "no_lines"}
        over = str(leg.get("side") or "").upper() in ("OVER", "YES")
        here = [q for q in quotes if abs(float(q[0]) - line) < 1e-6]
        if any((q[2] if over else q[3]) for q in here):
            return {"why": "sharp_only"}                     # (a bettable book's would have been a quote)
        if here:
            return {"why": "other_side"}
        side = _side_quotes(leg, index)
        if not side:
            return {"why": "side_unpriced"}
        return {"why": "other_numbers", "near": round(min(abs(q[0] - line) for q in side), 2)}
    except Exception:                                        # noqa: BLE001
        return {"why": "error"}


def _side_quotes(leg: dict, index: dict) -> list:
    """Every bettable book's quote on this leg's prop and side: ``[(line, book, American price)]``."""
    from .odds import is_sharp_book
    from .sliplive import _key as name_key
    e = (index or {}).get((name_key((leg or {}).get("player")), (leg or {}).get("market")))
    over = str((leg or {}).get("side") or "").upper() in ("OVER", "YES")
    out = []
    for q_line, book, o, u in (e or {}).get("quotes") or []:
        price = o if over else u
        if price and book and str(book).lower() != "proxy" and not is_sharp_book(str(book)):
            out.append((float(q_line), str(book), int(price)))
    return out


def _leg_line(leg: dict):
    """A leg's number as the books file it: its line, or 0.5 for a scorer, who carries none (an anytime
    touchdown or goal is "over 0.5", as engine/sliplive files it). None where there is none."""
    line = (leg or {}).get("line")
    if line in (None, "") and str((leg or {}).get("market") or "") in _SCORE_WORDS:
        return 0.5
    try:
        return float(line)
    except (TypeError, ValueError):
        return None


def book_prices(leg: dict, index: dict) -> dict:
    """``{book key: (book, American price)}``: each book a reader can bet quoting this leg's own
    number on its side."""
    line = _leg_line(leg)
    if line is None:
        return {}
    out: dict = {}
    for q_line, book, price in _side_quotes(leg, index):
        if abs(q_line - line) < 1e-6:
            k = book.lower()
            if k not in out or _dec(price) > _dec(out[k][1]):
                out[k] = (book, price)
    return out


def _gone_words(gone: list, index: dict) -> str:
    """A ticket's line when a leg's number is on no book now: that it cannot be placed as written,
    which leg, and the nearest number a book has for it."""
    said = []
    for l in gone:
        words = pick_words(l)
        line = _leg_line(l)
        near = (min(_side_quotes(l, index), key=lambda q: (abs(q[0] - line), -(_dec(q[2]) or 0)), default=None)
                if line is not None else None)
        if near:
            words += f" (the nearest number a book has is {near[0]:g}, {near[1]} {_odds_words(near[2])})"
        said.append(words)
    return (f"Can't be placed as written now: no book in our latest pull lists {_and_or(said)}. "
            f"{'It was' if len(gone) == 1 else 'They were'} listed when the pick{'' if len(gone) == 1 else 's'} went up")


def _and_or(words: list) -> str:
    words = [w for w in words if w]
    return " or ".join(words) if len(words) < 3 else ", ".join(words[:-1]) + f" or {words[-1]}"


def one_book(legs: list, index: dict, carried: dict | None = None) -> dict | None:
    """The book that has every leg at its number, the one paying most on them: ``{"book", "odds",
    "books", "words"}``; ``{"none": True, "words"}`` where no one book does; ``{"gone": True, "legs",
    "words"}`` where a leg is a carried pick whose number no book lists now (``carried``:
    `carried_picks`); None where a leg has no book quote on file (nothing to say)."""
    legs, per, gone, whole = _quotes_of(legs, index, carried)
    if len(per) < 2:
        return None
    if gone:
        return {"gone": True, "legs": len(gone), "words": _gone_words(gone, index)}
    if not all(per):
        return None
    common = set(per[0]).intersection(*per[1:])
    # TWO LEGS A BOOK WILL NOT TAKE TOGETHER (parlays.refused_books; 8 December 2026, Ethan: DraftKings would not take
    # an over on assists beside an under on steals, FanDuel did). Such a book is never the one named: another with
    # every leg is, and the line says why not that one; where it was the only one, no book is named.
    from .parlays import book_key, refused_books
    refused = refused_books(legs)
    barred = {k for k in common if book_key(k) in refused}
    if barred:
        common -= barred
        names = sorted({per[0][k][0] for k in barred})
        not_words = f"{' or '.join(names)} won't take {refused[book_key(next(iter(sorted(barred))))]} on one ticket"
        if not common:
            return {"none": True, "refused": True,
                    "words": f"{not_words}, and no other book in our pull has every leg at these numbers"}
    if not common:
        if not whole:
            return None                                      # a leg's other books are unknown: nothing to say
        n = len(per)
        most = max({k for p in per for k in p}, key=lambda k: (sum(k in p for p in per), k))
        got = sum(most in p for p in per)
        name = next(p[most][0] for p in per if most in p)
        return {"none": True,
                "words": ("No one book in our pull has both legs at these numbers" if n == 2 else
                          f"No one book in our pull has every leg at these numbers; {name} has {got} of the {n}")}

    def pays(k):
        d = 1.0
        for p in per:
            d *= _dec(p[k][1]) or 1.0
        return d
    # FANDUEL OR DRAFTKINGS FIRST (odds.MAIN_BOOKS, 8 December 2026; Ethan: "the main books everyone uses is FanDuel
    # and draft kings"): among the books with every leg, a main book is the one named, the one paying more of the two
    # where both are; another book only where neither has the ticket whole.
    from .odds import is_main_book, main_books_on
    first = main_books_on()
    best = max(common, key=lambda k: (first and is_main_book(k), pays(k), k))
    odds = [p[best][1] for p in per]
    name = per[0][best][0]
    # SAID AS NOW (25 November 2026). A posted ticket's legs show the prices they went up at, and this line the
    # book's latest ones: Ethan's Best Parlays card read "Anthony Davis under 1.5 steals -246 FanDuel" over "One
    # book has every leg: FanDuel (-260, -198)", two prices from one book for one leg and nothing saying which was
    # which. The leg keeps its posted price (the Record's); this line says it is the book's price now.
    return {"book": name, "odds": odds, "books": len(common),
            "words": f"One book has every leg now: {name} ({', '.join(_odds_words(o) for o in odds)})"
                     + (f". Not {not_words.replace(' won', ': it won', 1)}" if barred else "")}


def _quotes_of(legs: list, index: dict, carried: dict | None = None) -> tuple:
    """``(legs, per, gone, whole)`` for `one_book` and `main_books`: the dict legs; each one's ``{book key: (book,
    price)}`` at its own number (`book_prices`, with its own book and price where it was priced on this build); the
    carried picks whose number no book lists now; and whether every leg's books were on file before its own price."""
    legs = [l for l in legs or [] if isinstance(l, dict)]
    per = [book_prices(l, index) for l in legs]
    held = [bool(carried) and _pick_key(l) in carried for l in legs]
    # (A pick posted at a real book's price: a proxy price was never a book's listing.)
    gone = [l for l, p, h in zip(legs, per, held)
            if h and not p and str(l.get("book") or "").strip().lower() not in ("", "proxy")]
    whole = all(per)                                         # every leg's books are on file
    if gone:
        return legs, per, gone, whole
    # A leg priced on this build: its own book and price is a quote at its number whatever else is
    # on file. A carried pick's is the price it went up at, so only today's quotes speak for it.
    from .odds import is_sharp_book
    for l, p, h in zip(legs, per, held):
        book, dec = str(l.get("book") or ""), _dec(l.get("odds"))
        if h or not book or book.lower() == "proxy" or is_sharp_book(book) or not dec:
            continue
        if book.lower() not in p or dec > (_dec(p[book.lower()][1]) or 0):
            p[book.lower()] = (book, int(float(l.get("odds"))))
    return legs, per, gone, whole


#: FANDUEL AND DRAFTKINGS, EACH SAID ON EVERY TICKET (8 December 2026; Ethan: "we should kind of put in the corner of
#: that bet if that's something that can or cannot be bet on FanDuel or can or cannot be bet on DraftKings ... so
#: users know before they try to put the bet in and then get disappointed").
MAIN_NAMES = {"fanduel": "FanDuel", "draftkings": "DraftKings"}

#: WRONG BOTH WAYS, AND WHY (9 December 2026; Ethan, of the NBA's parlays and SGPX: "still is not working on FanDuel
#: or DraftKings, even though you're saying they are ... But they will work, but you say they won't be working").
#: The marks read one thing, whether our latest pull had the book at each leg's exact number, and both errors came
#: out of that:
#:   * ✗ ON TICKETS THE BOOK TAKES. FanDuel's Your Way sets a leg's number itself (YOUR_WAY); a book's own number on
#:     an under above ours, or on an over below it, wins every time ours does, so the book takes the leg there
#:     (`_kinder`); and a rung of a ladder our pull doesn't buy (steals, blocks, the two-stat combos:
#:     `ladder_markets`) is one we can't see, not one the book lacks ("?", not ✗).
#:   * ✓ ON TICKETS IT REFUSES. A pair every book refuses was asked by the builders only, never by the marks; and the
#:     NBA's memo of 16 October 2026 made every book refuse two unders on one player in a parlay
#:     (parlays.SAME_PLAYER_UNDERS). None of our builders pairs one player twice (parlays.relate, `pair_link`); a
#:     reader's builder can, and the marks say so wherever a ticket is checked.
#: Still unknown: each book's list of the pairs its same-game builder refuses. None publishes one; REFUSED_PAIRS
#: holds the ones seen, each with the books that refused it.
#:
#: FANDUEL'S YOUR WAY (9 December 2026; Ethan: "u can parlay some of the picks together with the 'your way' feature
#: on FanDuel so maybe note that on the parlays that can be used with that feature"). Your Way sets a player prop's
#: number on a slider, in the NBA and the NFL and before the game, and its bets parlay with each other (a parlay, an
#: SGP or an SGP+) on a slip of their own: a ticket is built all in Your Way or not in it. Since the NBA's memo a
#: bettor may not set their own number on an NBA under, so there it takes overs only; an NFL leg either side. Its
#: markets here are the plain over/unders FanDuel hangs for those leagues' players. Steals and blocks are left out
#: until one is seen on it: FanDuel's own pages name points, rebounds, assists and threes. It needs the player's
#: prop on FanDuel's board at some number (a player FanDuel doesn't list, Your Way doesn't either).
YOUR_WAY = {
    "nba": (frozenset({"pts", "reb", "ast", "fg3m", "pra", "pts_reb", "pts_ast", "reb_ast"}), frozenset({"over"})),
    "nfl": (frozenset({"pass_yds", "rush_yds", "rec_yds", "receptions", "pass_att", "pass_cmp", "rush_rec_yds",
                       "pass_rush_yds"}), frozenset({"over", "under"})),
}
YOUR_WAY_BOOK = "fanduel"
_LADDERS: dict = {}


def _side_word(leg: dict) -> str:
    """"over" or "under": the side a leg wins on (a scorer's "yes" is an over, as the books file it)."""
    return "over" if str((leg or {}).get("side") or "").strip().upper() in ("OVER", "O", "YES", "Y") else "under"


def your_way(legs: list, sport: str | None) -> bool:
    """Every leg a market and a side FanDuel's Your Way sets for this league (YOUR_WAY), each with its number."""
    markets, sides = YOUR_WAY.get(str(sport or "").strip().lower(), (frozenset(), frozenset()))
    legs = [l for l in legs or [] if isinstance(l, dict)]
    return bool(legs) and all(str(l.get("market") or "") in markets and _side_word(l) in sides
                              and _leg_line(l) is not None for l in legs)


def ladder_markets(sport: str | None) -> frozenset:
    """The markets whose ladders our pull buys for a league (sources.oddsapi SPORT_CONFIG ``alternates``): a rung
    missing from one of them is missing from the book; any other market's rungs are never seen. Empty for a league
    it can't read, which reads every missing over rung as not seen."""
    key = str(sport or "").strip().lower()
    if key not in _LADDERS:
        try:
            from .sources.oddsapi import SPORT_CONFIG
            _LADDERS[key] = frozenset((SPORT_CONFIG.get(key) or {}).get("alternates", {}).values())
        except Exception:                                    # noqa: BLE001
            _LADDERS[key] = frozenset()
    return _LADDERS[key]


def _leg_standing(leg: dict, index: dict | None, carried: dict | None) -> dict:
    """One leg at each book a reader can bet, by `parlays.book_key`: ``exact`` {key: (book, price)} quoting its
    number on its side (and its own book and price where it was priced on this build, as `_quotes_of`); ``kinder``
    {key: (line, book, price)}, the nearest number on its side that wins whenever its own does (an under's above
    it, an over's below); ``sides`` {key: [line]}, every number the book hangs on its side; ``any`` the books
    quoting its prop at all; ``gone`` a carried pick whose number no book lists now."""
    if not index:                                            # no quotes on file: nothing said either way
        return {"exact": {}, "kinder": {}, "sides": {}, "any": set(), "gone": False}
    from .odds import is_sharp_book
    from .parlays import book_key
    exact: dict = {}
    for _k, (book, price) in book_prices(leg, index).items():
        k = book_key(book)
        if k not in exact or (_dec(price) or 0) > (_dec(exact[k][1]) or 0):
            exact[k] = (book, price)
    held = bool(carried) and _pick_key(leg) in carried
    own = str(leg.get("book") or "").strip()
    gone = held and not exact and own.lower() not in ("", "proxy")
    dec = _dec(leg.get("odds"))
    if not held and own and own.lower() != "proxy" and not is_sharp_book(own) and dec:
        k = book_key(own)
        if k not in exact or dec > (_dec(exact[k][1]) or 0):
            exact[k] = (own, int(float(leg.get("odds"))))
    line, over = _leg_line(leg), _side_word(leg) == "over"
    kinder: dict = {}
    sides: dict = {}
    anyq: set = set()
    if index and line is not None:
        for q_line, book, price in _side_quotes(leg, index):
            k = book_key(book)
            sides.setdefault(k, []).append(q_line)
            if (q_line < line - 1e-6) if over else (q_line > line + 1e-6):
                was = kinder.get(k)
                if not was or abs(q_line - line) < abs(was[0] - line) - 1e-9 or (
                        abs(q_line - line) < abs(was[0] - line) + 1e-9 and (_dec(price) or 0) > (_dec(was[2]) or 0)):
                    kinder[k] = (q_line, book, price)
        from .odds import is_sharp_book as sharp
        from .sliplive import _key as name_key
        e = index.get((name_key(leg.get("player")), leg.get("market"))) or {}
        anyq = {book_key(q[1]) for q in e.get("quotes") or []
                if q[1] and str(q[1]).lower() != "proxy" and not sharp(str(q[1]))}
    return {"exact": exact, "kinder": kinder, "sides": sides, "any": anyq | set(exact), "gone": gone}


def _at_book(st: dict, key: str, leg: dict, sport: str | None) -> str:
    """Where one leg stands at one book: "exact" (its number), "kinder" (a number that wins whenever its own does),
    "unseen" (an over the book hangs only higher, on a market whose ladder our pull doesn't buy: a rung may be
    there), "unknown" (no book's quote on file for it at all), "other" (the book hangs its side only at harder
    numbers, or only the other side) or "none" (the book quotes nothing on its prop while another book does)."""
    if key in st["exact"]:
        return "exact"
    if key in st["kinder"]:
        return "kinder"
    if key in st["sides"]:
        if _side_word(leg) == "over" and str(leg.get("market") or "") not in ladder_markets(sport):
            return "unseen"
        return "other"
    if key in st["any"]:
        return "other"
    if not st["any"]:
        return "unknown"
    return "none"


def _not_words(name: str, key: str, leg: dict, st: dict, at: str, sport: str | None) -> str:
    """Why a book won't take one leg (`_at_book` "other" or "none")."""
    if at == "none":
        label = str(leg.get("market_label") or str(leg.get("market") or "").replace("_", " ")).lower()
        words = f"{name} didn't list {leg.get('player')}'s {label} in our latest pull"
    else:
        near = sorted(st["sides"].get(key) or [], key=lambda q: abs(q - float(_leg_line(leg))))
        words = (f"{name} doesn't list {pick_words(leg)}" + (f": its number is {near[0]:g}" if near else
                                                                f": it hangs the {'under' if _side_word(leg) == 'over' else 'over'} only"))
    if (key == YOUR_WAY_BOOK and _side_word(leg) == "under" and str(sport or "").lower() == "nba"
            and str(leg.get("market") or "") in YOUR_WAY["nba"][0]):
        words += "; Your Way can't set an NBA under"
    return words


def _kinder_words(legs: list, sts: list, key: str) -> str:
    """The legs a book takes at a kinder number of its own: "Stephon Castle under 2.5 steals (ours 1.5)"."""
    said = []
    for leg, st in zip(legs, sts):
        if key not in st["exact"] and key in st["kinder"]:
            q_line = st["kinder"][key][0]
            said.append(pick_words(dict(leg, line=q_line)) + f" (ours {float(_leg_line(leg)):g})")
    tail = "a number that wins whenever ours does" if len(said) == 1 else "numbers that win whenever ours do"
    return f"{_and(said)}, {tail}"


def main_books(legs: list, index: dict | None, carried: dict | None = None, sport: str | None = None,
               cache: dict | None = None) -> dict:
    """FanDuel's and DraftKings' word on a ticket, ``{key: {"ok": True | False | None, "how", "why"}}``.

    True where the book takes every leg: at its number (``how`` "menu"), in FanDuel's Your Way (``how``
    "yourway": `your_way`, every leg a market and side it sets and the player on FanDuel's board), or with a leg or
    more at a kinder number of the book's own (``how`` "kinder", ``at`` the words). False where it refuses two of the
    legs together (``refused``: parlays.refusals, every book's rows and its own), a leg's number left every book
    (a carried pick), or a leg it hangs only at harder numbers, on the other side or not at all. None where a leg
    can't be read: no quote on file, or an over on a ladder our pull doesn't buy. Empty for a ticket of fewer than
    two legs. ``sport`` is the league (Your Way and the ladders are a league's); ``cache`` keeps each leg's reading
    across a build's tickets (`book_ranker`)."""
    from .parlays import every_book_refusal, refused_books
    legs = [l for l in legs or [] if isinstance(l, dict)]
    if len(legs) < 2:
        return {}
    everyone = every_book_refusal(legs)
    refused = refused_books(legs)
    sts = []
    for l in legs:
        k = (_leg_id(l), str(l.get("book") or ""), str(l.get("odds") or ""))
        st = cache.get(k) if cache is not None else None
        if st is None:
            try:
                st = _leg_standing(l, index, carried)
            except Exception:                                # noqa: BLE001 — unread quotes: not checked
                st = {"exact": {}, "kinder": {}, "sides": {}, "any": set(), "gone": False}
            if cache is not None:
                cache[k] = st
        sts.append(st)
    gone = [l for l, st in zip(legs, sts) if st["gone"]]
    yw = your_way(legs, sport) and all(YOUR_WAY_BOOK in st["any"] for st in sts)
    out: dict = {}
    for key, name in MAIN_NAMES.items():
        if everyone:
            out[key] = {"ok": False, "refused": True, "why": f"No book takes {everyone} on one ticket"}
            continue
        if key in refused:
            out[key] = {"ok": False, "refused": True, "why": f"{name} won't take {refused[key]} on one ticket"}
            continue
        if gone:
            out[key] = {"ok": False, "why": f"No book lists {pick_words(gone[0])} at its number now"}
            continue
        at = [_at_book(st, key, l, sport) for st, l in zip(sts, legs)]
        if all(a == "exact" for a in at):
            out[key] = {"ok": True, "how": "menu", "why": f"{name} lists every leg at its number"}
        elif key == YOUR_WAY_BOOK and yw:
            out[key] = {"ok": True, "how": "yourway",
                        "why": f"Build it in {name}'s Your Way: it sets each leg's number, on its own slip"}
        elif all(a in ("exact", "kinder") for a in at):
            words = _kinder_words(legs, sts, key)
            out[key] = {"ok": True, "how": "kinder", "at": words, "why": f"{name} takes every leg: {words}"}
        elif any(a in ("other", "none") for a in at):
            # An under first: it is the leg no slider sets (YOUR_WAY), so it is the one that keeps the ticket off.
            i = min((i for i, a in enumerate(at) if a in ("other", "none")),
                    key=lambda i: (_side_word(legs[i]) != "under", i))
            out[key] = {"ok": False, "why": _not_words(name, key, legs[i], sts[i], at[i], sport)}
        elif any(a == "unseen" for a in at):
            leg = legs[at.index("unseen")]
            out[key] = {"ok": None, "why": f"{name} hangs {leg.get('player')}'s line higher, and its ladder on it "
                                           f"isn't in our pull"}
        else:
            out[key] = {"ok": None, "why": f"{name}'s price on every leg isn't in our latest pull"}
    return out


#: A PARLAY ONE BOOK PRICES WHOLE IS CHOSEN FIRST (Ethan, 21 November, "3. Yes"
#: to preferring one). A same-game parlay is placed at one sportsbook, so a
#: ticket no single book has at every leg's number cannot be bet as written,
#: however likely it is. Among the tickets a game could post, those a book has
#: whole rank ahead (`book_rank` 0), then those whose books are not all on file
#: (1: nothing to say either way), then those no one book has (2); our chance
#: orders each. The report's own picks still come first in a fill, and a posted
#: ticket stays until a leg breaks (`choose`). `QB_ONE_BOOK_FIRST=off` turns it off.
#:
#: FANDUEL OR DRAFTKINGS, AS THE MARKS SAY (9 December 2026; Ethan: "90% of our users use either FanDuel or
#: DraftKings so make sure you remember that when making the parlays"). Rank 0 is a ticket FanDuel or DraftKings
#: takes by `main_books`, the marks on its card: at every leg's number, in Your Way, or at a kinder number. Before,
#: it was one book at every leg's exact number, so a ticket of overs FanDuel's Your Way builds ranked with the ones
#: nobody takes, and the tickets that rose were the ones mixing legs the menus happened to hang. Our chance still
#: orders each rank, and no leg is dropped for it: a ticket of NBA overs and one of unders both stay.
def one_book_first() -> bool:
    import os
    return os.environ.get("QB_ONE_BOOK_FIRST", "").strip().lower() != "off"


def book_ranker(index: dict | None, carried: dict | None = None, sport: str | None = None):
    """``rank(ticket) -> 0 | 1 | 2`` by `main_books`: 0 where FanDuel or DraftKings takes it, 1 where neither is
    known (a leg's quotes not on file), 2 where both won't; memoized by the ticket's legs. None when the board has
    no quotes or the rule is off (every ticket the same). A ticket only a book other than FanDuel or DraftKings has
    whole ranks with the ones no one takes (odds.MAIN_BOOKS, 8 December 2026): it cannot be placed where the
    readers bet."""
    if not index or not one_book_first():
        return None
    memo: dict = {}
    legs_read: dict = {}

    def rank(t: dict) -> int:
        k = tuple(sorted(_leg_id(l) for l in t.get("legs") or []))
        if k not in memo:
            try:
                m = main_books(t.get("legs") or [], index, carried, sport, cache=legs_read)
            except Exception:                                # noqa: BLE001
                m = {}
            oks = [v.get("ok") for v in m.values()]
            memo[k] = 0 if True in oks else 1 if (None in oks or not m) else 2
        return memo[k]
    return rank


#: Why a board's carried picks could not be read, in this process; None when
#: they were. The build's counts carry it (`build` ``unlisted_error``).
UNLISTED_ERROR: str | None = None


def mark_unlisted(legs: list, board: dict) -> list:
    """Each leg that is a carried pick whose number no book lists now, marked (``_unlisted``: working
    state, never published), so a ticket not posted before takes none (`tickets_of`). Never raises. A
    board it cannot read marks nothing, which is also the quiet day with no pick carried, so the
    failure is SAID: printed once a process and kept in UNLISTED_ERROR, which the build's counts show."""
    global UNLISTED_ERROR
    try:
        reads = _board_reads(board)
        if reads.get("error"):
            raise RuntimeError(reads["error"])
        index, carried = reads["index"], reads["carried"]
        for l in legs or []:
            if isinstance(l, dict):
                if carried and leg_quoted(l, index, carried) == "unlisted":
                    l["_unlisted"] = True
                else:
                    l.pop("_unlisted", None)
        UNLISTED_ERROR = None
    except Exception as exc:                                 # noqa: BLE001
        why = f"{type(exc).__name__}: {exc}"
        if UNLISTED_ERROR != why:
            print(f"  ⚠️ the parlays could not read which picks' numbers a book still lists ({why}); none is marked")
        UNLISTED_ERROR = why
    return legs


#: A POSTED LEG AT THE BOOK'S PRICE NOW (16 December 2026). The owner, with the Parlays page beside a book's screen:
#: "We state 1 line the books offer the other so we need to be showing the updated book prices. We will take the
#: picks at the price we get them then never remove the picks and just update the prices for the user." A posted
#: ticket is held as it posted (`hold_posted`), each leg at the price it went up at, while the books move: the
#: owner's Spurs at Cavaliers ticket read Harden −230 FanDuel, Castle −218 DraftKings and Mitchell −250 DraftKings
#: above "One book has every leg now: FanDuel (−230, −220, −270)". Now every leg of a game's tickets also carries the
#: best price a book in the latest pull lists at its own number and side (`price_now`), which the pages show as its
#: price, with the one it went up at beside it. The leg's own ``odds`` and ``book`` are never touched: they are what
#: the record journals (`journal_rows`), and a ticket is graded at the price it said to take it at.
NOW_LISTS = ("threes", "twos", "scorers")
#: What `price_legs` writes on a leg, each build afresh: the price now and its book, whether a book lists the leg's
#: number now, and the nearest number one does where none does ((line, book, price)).
NOW_KEYS = ("now_odds", "now_book", "now_listed", "now_near")


def price_now(leg: dict, index: dict, carried: dict | None = None) -> dict | None:
    """A leg (or a card's pick: who, the market, the side, the line) at the book's price now: ``{"odds", "book"}``,
    the best price a book in the latest pull lists at its number on its side, FanDuel's or DraftKings' where either
    does (as `one_book` names a book), else another a reader can bet, its own book on a tie; ``{"gone": True,
    "near": (line, book, price) | None}`` where its prop is on file and no book lists its number on its side while
    one prices the side at another number (the number moved), or where it is a carried pick whose number no book
    lists (`leg_quoted` "unlisted", as `one_book` says); None where the pull cannot say (no quotes, a game leg, a
    prop not on file, a side no book prices). Never raises."""
    try:
        from .sliplive import _key as name_key
        if not index or not isinstance(leg, dict) or (name_key(leg.get("player")), leg.get("market")) not in index:
            return None
        got = book_prices(leg, index)
        if got:
            from .odds import is_main_book, main_books_on
            first, own = main_books_on(), str(leg.get("book") or "").strip().lower()
            k = max(got, key=lambda b: (first and is_main_book(b), _dec(got[b][1]) or 0.0, b == own, b))
            return {"odds": int(got[k][1]), "book": got[k][0]}
        side = _side_quotes(leg, index)
        if not side and not (carried and _pick_key(leg) in carried):
            return None
        line = _leg_line(leg)
        near = (min(side, key=lambda q: (abs(q[0] - line), -(_dec(q[2]) or 0.0))) if side and line is not None
                else None)
        return {"gone": True, "near": near}
    except Exception:                                        # noqa: BLE001
        return None


def leg_under_way(leg: dict, board: dict | None = None, now=None) -> bool:
    """Is this leg's game under way or over: by the board's own games (`still_to_play`, which reads their live
    state and kickoffs) where a board is given, else by the leg's own flags and kickoff (ledger.in_play_reason,
    through the week after it)? A book's price then is an in-game one (a posted leg read -1165 on a book's screen
    while its game was on), never the price to take a posted pre-game pick at. ``now``: a clock for tests (naive UTC,
    as losspatterns.minutes_until reads one; an aware one is turned to that). Never raises: False on a fault."""
    try:
        if now is not None and getattr(now, "tzinfo", None) is not None:
            import datetime as _dt
            now = now.astimezone(_dt.timezone.utc).replace(tzinfo=None)
        if board is not None and not still_to_play([leg], board, now=now):
            return True
        from .ledger import in_play_reason
        return bool(in_play_reason(leg, now=now, strict=True))
    except Exception:                                        # noqa: BLE001
        return False


def price_ticket(t: dict, index: dict | None = None, carried: dict | None = None, board: dict | None = None,
                 now=None) -> int:
    """Each leg of one ticket at the book's price now (`price_now`): ``now_odds`` and ``now_book`` with
    ``now_listed``, or ``now_listed`` False with the nearest number a book lists (``now_near``); nothing where the
    pull cannot say, or once the leg's game is under way (`leg_under_way`; ``board``, the board whose games say
    so, and ``now``, a clock for tests). Written afresh each build, so no price from an earlier pull is said as
    today's; a leg's own price is never touched. Returns the legs priced now; never raises."""
    n = 0
    for leg in (t.get("legs") or []) if isinstance(t, dict) else []:
        if not isinstance(leg, dict):
            continue
        for k in NOW_KEYS:
            leg.pop(k, None)
        now_price = price_now(leg, index, carried) if index and not leg_under_way(leg, board, now) else None
        if not now_price:
            continue
        if now_price.get("gone"):
            leg["now_listed"] = False
            if now_price.get("near"):
                leg["now_near"] = list(now_price["near"])
            continue
        leg.update(now_odds=now_price["odds"], now_book=now_price["book"], now_listed=True)
        n += 1
    return n


def price_legs(x: dict, index: dict | None = None, carried: dict | None = None) -> int:
    """Every leg of a game's tickets (NOW_LISTS) at the book's price now (`price_ticket`). Returns the legs priced
    now; never raises."""
    return sum(price_ticket(t, index, carried) for key in NOW_LISTS for t in (x or {}).get(key) or [])


def now_words(leg: dict, odds_words=None) -> dict:
    """A leg's price now as a card says it (`price_legs`): ``{"now": "-235 FanDuel"}`` where a book lists its
    number, ``{"now_gone": ...}`` where none in the latest pull does, with the nearest number one does; {} where
    nothing is said. ``odds_words`` writes a price (this module's `_odds_words` unless given)."""
    if not isinstance(leg, dict):
        return {}
    w = odds_words or _odds_words
    if leg.get("now_listed") is True and leg.get("now_odds") is not None:
        return {"now": " ".join(x for x in (w(leg["now_odds"]), str(leg.get("now_book") or "")) if x)}
    if leg.get("now_listed") is False:
        line = _leg_line(leg)
        said = (f"No book in our latest pull lists {line:g} now" if line is not None and str(leg.get("market") or "")
                not in _SCORE_WORDS else "No book in our latest pull lists it now")
        near = leg.get("now_near")
        if isinstance(near, (list, tuple)) and len(near) == 3:
            try:
                said += f" (the nearest number a book has is {float(near[0]):g}, {near[1]} {w(near[2])})"
            except (TypeError, ValueError):
                pass
        return {"now_gone": said}
    return {}


def label_tickets(x: dict, sport: str, index: dict | None = None, carried: dict | None = None,
                  board: dict | None = None) -> dict:
    """A game's player-prop tickets, each with its class (`ticket_class`) and the one book that prices
    it, or the leg no book lists now (`one_book`; ``carried``: `carried_picks`), and each leg at the book's
    price now (`price_legs`). ``board``: the board they are on, whose lines and reads say what each kind of game does
    to them (engine/scriptodds). Never raises: a ticket it cannot label is left as it was built."""
    price_legs(x, index, carried)
    for key in CLASS_LISTS:
        for t in (x or {}).get(key) or []:
            if not isinstance(t, dict):
                continue
            try:
                c = ticket_class(sport, t)
                if c:
                    t["class"], t["class_why"] = c["class"], c["why"]
                ob = one_book(t.get("legs") or [], index, carried) if index else None
                mains = main_books(t.get("legs") or [], index, carried, sport)
            except Exception:                                # noqa: BLE001
                continue
            if ob:
                t["one_book"] = ob
            else:
                t.pop("one_book", None)
            if mains:
                t["mains"] = mains
            else:
                t.pop("mains", None)
    # …and the same men at easier numbers, beside it (engine/saferlines, 29 December 2026): shown, never posted.
    from . import saferlines, scriptodds
    saferlines.attach(x, index)
    # …and what a blowout, a close game, a low-scoring and a high-scoring one each do to it: shown, never chosen by.
    if board is not None:
        scriptodds.attach(x, sport, board)
    return x


# --- the best parlays, ranked ----------------------------------------------------------------------
#: THE BEST PARLAYS, BEST TO WORST (Ethan, 21 November 2026: "Add a feature where
#: it takes the best two leg and three leg parlays for each sport and ranks them
#: like how we rank the most likely picks for the best parlays to the worst
#: parlays to pick. I want that on a separate page and I want player prop
#: parlays and touchdown parlays to have their own separate sections").
#:
#: Every ticket a league's game reports posted, ranked across its games, a
#: list a kind: the two-leg player-prop tickets, the three-leg ones, and the
#: scorer pairs (football's touchdown pairs, hockey's goal scorers). Ranked the
#: way the Most Likely board ranks a pick (engine/likelyboard `tier_of`): a set
#: of checks, each for, against or unable to say, and a tier from how they
#: agree, then our chance inside the tier. Top: every check agrees. Strong: one
#: is against. Worth a look: the rest. A ticket's checks:
#:   class     its class by v3.1's bars (`ticket_class`): a two-leg ticket Safe
#:             or Balanced, a three-leg one Pop or better (25%+ together, what
#:             three legs are by v3.1's own targets); not a long shot;
#:   book      one sportsbook has every leg at its number (`one_book`), so it
#:             can be placed as written; unknown says nothing;
#:   own       every leg is the game report's own pick, none a fill;
#:   price     a book's same-game price can plausibly pay what it needs
#:             (`ticket` ``playable``);
#:   together  it wins with the game's other tickets (no APART_NOTE).
#: A scorer pair's: each scorer at our touchdown rule (TD_RULE_PAIR, football;
#: hockey's pair at its own floor, SCORER_FLOOR), no stand-in scorer, and
#: together; inside a tier, football's pairs by their research (`_research_of`),
#: then our chance, as each game chooses them (`scorer_rank`).
#: A ticket with a leg no book lists now (`one_book` ``gone``) cannot be placed
#: as written and is left off, counted; so is a started game's kept entry.
RANK_TIERS = (("top", "Top parlays", "Every check agrees."),
              ("strong", "Strong", "All but one check agrees."),
              ("look", "Worth a look", "Two checks or more are against it."))
RANK_KINDS = ("twos", "threes", "scorers")
RANK_AGAINST = {"class": "a long shot by the classes (under 25% together)",
                "class2": "not Safe or Balanced (every leg 60%+ and 36%+ together)",
                "book": "no one book has every leg at its number",
                "own": "a leg is one of the game's other props, not a report pick",
                "price": "a book's same-game price likely pays less than it needs",
                "together": "it needs the game to go another way from this game's other tickets",
                "rule": "a scorer is under our touchdown rule (40%)",
                "floor": "under the pair's bar together",
                "stand_in": "a stand-in scorer fills a place"}


#: H9'S CLASS CHECK, IN SHADOW (9 December 2026; the owner's yes to every decision that day). The page's Top tier
#: over-claimed on the whole record (docs/PARLAY_AUDIT_2026-12.md 5.5: its two-leg tickets hit 50 of 131, 38%, where
#: we said 48%, while Strong's hit 50% against 45% said), and its two-leg class check asks for the likeliest legs:
#: Safe or Balanced, every leg 60% or more, the heaviest-priced legs, where our chance runs most often over the book's.
#: The alternative registered now, before any game it is read on: a two-leg ticket's class check asks what a
#: three-leg one's does, only that it is not a long shot (Pop or better, 25%+ together). Every ticket is tiered both
#: ways as its game starts (engine/parlayledger, ``tier`` and ``tier_h9``), and the page switches to it only when H9's
#: forward test holds and the shadow's Top beats the page's (engine/ticketaudit `switch`). Until then: `loose` False.
def h9_loose() -> bool:
    """True once H9's switch has passed (engine/ticketaudit.adopted): two-leg tickets class by Pop or better. Never
    raises: a kept verdict it cannot read keeps the page's check."""
    try:
        from . import ticketaudit
        return ticketaudit.adopted()
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ H9's class check not read ({type(exc).__name__}: {exc}); the page's own check stands")
        return False


def rank_checks(t: dict, kind: str, sport: str, loose: bool = False) -> dict:
    """One ticket's checks for the ranking (RANK_TIERS): {check: True | False | None}. ``loose``: H9's class check
    (`h9_loose`), a two-leg ticket classed as a three-leg one is, Pop or better."""
    caveats = t.get("caveats") or []
    together = APART_NOTE not in caveats
    if kind == "scorers":
        legs = t.get("legs") or []
        if sport in TD_RULE_SPORTS:
            rule = bool(legs) and all(float(l.get("p") or 0) >= TD_RULE_PAIR for l in legs)
            return {"rule": rule, "stand_in": not t.get("stand_ins"), "together": together}
        return {"floor": float(t.get("joint") or 0) >= SCORER_FLOOR.get(sport, LONG_FLOOR),
                "stand_in": not t.get("stand_ins"), "together": together}
    cls = t.get("class")
    ob = t.get("one_book") or {}
    # WHERE A LEG COUNTS AT NO MORE THAN THE BOOK'S OWN CHANCE THE PRICE CHECK CANNOT PASS (step ABA, 21
    # November 2026), and says nothing. `playable` asks whether a book's same-game price, the legs' own
    # prices multiplied less its cut, pays the take: our fair price and 5%. Held to the book's chance
    # (`book_tied`: step AAM), our fair price is the book's own less its hold, so no ticket passes but by a
    # strong link between its legs, and on the day's heartbeat no NFL, college or NBA player-prop parlay
    # made Top parlays (hockey's 13 did): one check every ticket fails ranks nothing and empties the top
    # tier. The same side effect step AAR mended for the classes. The ticket's own caveat still says it.
    price = None if t.get("playable") is None or book_tied(sport) else bool(t.get("playable"))
    strict = kind == "twos" and not loose
    out = {("class2" if strict else "class"): (cls in ("safe", "balanced") if strict
                                               else cls in ("safe", "balanced", "pop")) if cls else None,
           "book": True if ob.get("book") else False if ob.get("none") else None,
           "own": not t.get("filled"),
           "price": price,
           "together": together}
    return out


def rank_tier(checks: dict) -> str:
    """Top: no check against. Strong: one against. Worth a look: two or more."""
    against = sum(1 for v in checks.values() if v is False)
    return "top" if not against else "strong" if against == 1 else "look"


#: The ranking's last failure in this process (`rank_parlays`), None while it works.
RANK_ERROR: str | None = None


def rank_parlays(gp: dict, sport: str) -> dict:
    """``{kind: [entry]}`` for RANK_KINDS, each list best to worst, and what was left off. An entry is
    ``{"game", "gi", "i", "tier", "against", "joint", "rank"}``: the game ("AWAY@HOME"), its entry's place
    among the games (``gi``: a doubleheader's two games share their clubs), the ticket's place in that
    game's list, its tier, the checks against it (RANK_AGAINST's keys), our chance, and its place in the
    list. Never raises: a board it cannot read ranks nothing, and says so (``error``, printed once
    a process and kept in RANK_ERROR), since empty lists are also the quiet day with no parlays."""
    global RANK_ERROR
    out: dict = {k: [] for k in RANK_KINDS}
    out["left_off"] = {"gone": 0, "started": 0}
    try:
        sp = str(sport or (gp or {}).get("sport") or "").lower()
        order = {t: i for i, (t, _w, _x) in enumerate(RANK_TIERS)}
        loose = h9_loose()
        for kind in RANK_KINDS:
            rows = []
            for gi, x in enumerate((gp or {}).get("games") or []):
                if not isinstance(x, dict) or not x.get("away") or not x.get("home"):
                    continue
                for i, t in enumerate(x.get(kind) or []):
                    if not isinstance(t, dict) or not t.get("legs"):
                        continue
                    if x.get("kept"):
                        out["left_off"]["started"] += 1
                        continue
                    if (t.get("one_book") or {}).get("gone"):
                        out["left_off"]["gone"] += 1
                        continue
                    checks = rank_checks(t, kind, sp, loose)
                    tier = rank_tier(checks)
                    research = _research_of(t) if kind == "scorers" and sp in RESEARCH_SPORTS else 0
                    # Three scorers' research adds up past a pair's: the three-leg ones rank after them in a tier.
                    key = (order[tier], int(kind == "scorers" and is_td3(t)), -research, -float(t.get("joint") or 0), -float(t.get("ev_at_naive") or -9))
                    rows.append((key, {"game": f"{x['away']}@{x['home']}", "gi": gi, "i": i, "tier": tier,
                                       "against": [k for k, v in checks.items() if v is False],
                                       "joint": round(float(t.get("joint") or 0), 4)}))
            rows.sort(key=lambda r: r[0])
            for n, (_k, e) in enumerate(rows, 1):
                e["rank"] = n
                out[kind].append(e)
        # Games whose parlays post later (`hold_until_post`): how many, and when the next one posts.
        waits = sorted(str(x.get("post_at")) for x in (gp or {}).get("games") or []
                       if isinstance(x, dict) and x.get("post_at") and not x.get("kept"))
        if waits:
            out["left_off"]["waiting"] = len(waits)
            out["next_post"] = waits[0]
            out["post_lead"] = post_lead(sp)
        RANK_ERROR = None
    except Exception as exc:                                 # noqa: BLE001
        why = f"{type(exc).__name__}: {exc}"
        if RANK_ERROR != why:
            print(f"  ⚠️ the best parlays were not ranked ({why}); the page says so")
        RANK_ERROR = why
        out = {k: [] for k in RANK_KINDS}
        out["left_off"] = {"gone": 0, "started": 0}
        out["error"] = why
    return out


def attach_ranked(board: dict, sport: str) -> None:
    """The board's ranked parlays (`rank_parlays`) on its `game_parlays` (a paid key, as the tickets are).
    Never raises."""
    gp = (board or {}).get("game_parlays")
    if isinstance(gp, dict):
        gp["ranked"] = rank_parlays(gp, sport)


# --- one game ---------------------------------------------------------------------------------
def pairs_lead(n: int, want: int, sport: str) -> str:
    """How many of a game's scorer pairs were made, as its note opens: "1 of 3". Where a game posts one and has none it
    is said in words (28 December 2026: "0 of 1: 0 of the 0 priced scorers" is a count of nothing)."""
    if n or want > 1:
        return f"{n} of {want}"
    return "No touchdown pair" if sport in ("nfl", "cfb") else "No goal-scorer pair"


def numbered(tickets) -> list:
    """[(its number, ticket)] of one kind, as `card` titles them: 1, 2, 3 — and none ("") for the only one there is
    (28 December 2026, when a game went to one of each: "Three-leg parlay 1" promises a second)."""
    many = list(tickets or [])
    return [(i if len(many) > 1 else "", t) for i, t in enumerate(many, 1)]


def card(t: dict, n, kind: str, sport: str = "") -> dict:
    """One ticket as the report and the Parlays page draw it: a title, the
    price line, each leg in words with its price and why, the script it
    needs, how the legs link, the backups and the caveats. ``n`` is its
    number among its kind, "" where it is the only one (`numbered`)."""
    joint = float(t.get("joint") or 0)
    # ONE NAME FOR A TICKET EVERYWHERE (step ACG): "Three-leg parlay" on the report, the Live tab, Report
    # Picks and the Record alike, beside "Two-leg parlay" and "Touchdown pair", numbered where there are more.
    head = (f"Three-leg parlay {n}" if kind == "three" else f"Two-leg parlay {n}" if kind == "two"
            else f"Three-leg {SCORER_WORDS.get(sport, 'scorer')} parlay {n}" if is_td3(t)
            else f"{SCORER_WORDS.get(sport, 'Scorer').capitalize()} pair {n}").strip()
    # The legs-unrelated chance only where it differs from ours (a link counted,
    # `link_weight`): said beside an equal number it is the same number twice.
    indep = float(t.get("independent") or 0)
    price = (f"{joint:.0%} by our numbers"
             + (f" ({indep:.0%} if the legs were unrelated)" if f"{indep:.0%}" != f"{joint:.0%}" else "")
             + f" · fair {t.get('fair_words')} · take it at {t.get('take_words')} or better")
    # Said once: a ticket no book is likely to pay enough for says so among its caveats, with both prices (`ticket`).
    if t.get("naive_words") and not any("own prices multiplied pay" in str(c) for c in t.get("caveats") or []):
        price += f" · the legs' own prices multiplied pay {t['naive_words']}, and a book's same-game price pays less"
    from . import saferlines, scriptodds
    from .gameresults import bet_of
    legs = [{"pick": pick_words(l), "player": l.get("player"), "team": l.get("team"),
             # The leg itself, graded on a finished game's page (engine/gameresults).
             **({"bet": bet_of(l)} if bet_of(l) else {}),
             "price": " ".join(x for x in (_odds_words(l.get("odds")), l.get("book") or "") if x),
             # …and the book's price now, or that no book lists its number now (`price_legs`): the page shows it as
             # the leg's price, the one above beside it.
             **now_words(l),
             "chance": round(float(l.get("p") or 0), 4), "why": list(l.get("why") or []),
             **({"headshot": l["headshot"]} if l.get("headshot") else {}),
             # A scorer's research case, out of RESEARCH_MAX (`research_scorers`).
             **({"research": int(l["research"]), "research_of": int(l.get("research_of") or RESEARCH_MAX)}
                if l.get("research") is not None else {})}
            for l in t.get("legs") or []]
    # The kind of game that hurts it most, and its best one (engine/scriptodds), measured; the older line, off the rule
    # of thumb its legs were chosen with, only where that was not.
    script = scriptodds.needs_words(t)
    backs = [f"If {b['for']} is out or that number moves: {pick_words(b['leg'])} "
             f"({_odds_words(b['leg'].get('odds'))}, {float(b['leg'].get('p') or 0):.0%})"
             for b in t.get("backups") or []]
    out = {"title": head, "price_line": price, "legs": legs, "script": script,
           "links": list(t.get("links") or []), "backups": backs, "caveats": list(t.get("caveats") or []),
           "joint": joint, "fair": t.get("fair"), "take": t.get("take"),
           # Safe, Balanced, Pop or a long shot, and the one book that has every leg (`label_tickets`).
           **({"cls": t["class"], "cls_label": CLASS_WORDS[t["class"]], "cls_why": t.get("class_why") or ""}
              if t.get("class") in CLASS_WORDS else {}),
           **({"one_book": t["one_book"]["words"]} if (t.get("one_book") or {}).get("words") else {}),
           # …or that a leg's number is on no book now (`one_book` ``gone``): the card marks it.
           **({"one_book_gone": True} if (t.get("one_book") or {}).get("gone") else {}),
           # …and FanDuel's and DraftKings' word on it, in the card's corner (`main_books`).
           **({"mains": t["mains"]} if t.get("mains") else {}),
           # …and its safer version: the same men at easier numbers (engine/saferlines).
           **saferlines.words(t),
           # …and its chance in each kind of game, for the report's grid (gamereport.sec_kinds).
           **({"kinds": list(t["kinds"]["p"]), "kinds_fav": t["kinds"].get("fav")} if (t.get("kinds") or {}).get("p") else {})}
    # THE TOUCHDOWN RULE ON A PAIR (decision 1 under RUN_NEXT 00f, Ethan's
    # NFL Bet checking method: an anytime touchdown at 45%, or 40% with a
    # red-zone role). The floor stays where it is; a pair whose two scorers
    # are both 40% or better says so, and one that isn't says that too.
    if kind not in ("three", "two") and legs and sport in TD_RULE_SPORTS:
        low = [l for l in legs if float(l.get("chance") or 0) < TD_RULE_PAIR]
        out["td_rule"] = not low
        out["rule_note"] = (f"{'All three' if len(legs) == 3 else 'Both'} scorers are {TD_RULE_PAIR:.0%} or better — our touchdown rule" if not low else
                            f"Below our touchdown rule ({TD_RULE_PAIR:.0%} a scorer): "
                            + ", ".join(f"{l.get('player')} {float(l.get('chance') or 0):.0%}" for l in low))
    return out


#: The touchdown rule's fallback (likelyboard.TD_RULE_FALLBACK): each scorer
#: on a pair at 40% or better. Football, where the rule was written.
TD_RULE_PAIR = 0.40
TD_RULE_SPORTS = ("nfl", "cfb")


def game_label(game: dict) -> str:
    return f"{game.get('away')}@{game.get('home')}"


def places(kind: str, sport: str = "") -> int:
    """How many of a kind ("threes", "twos", "scorers") a game of this league posts, and fills up to: three of each
    (THREE_PER_GAME, TWO_PER_GAME, SCORER_PER_GAME), or fewer where the record says so (engine/parlayplan)."""
    from .parlayplan import places as _places
    return _places(kind, sport)


def _size_spec(size: int, sport: str = "", full: bool = False) -> dict:
    """A ticket size's bars: the chance it is built to (``floor``), the longer
    ticket's when it fills (``long``), how many a game posts and fills up to
    (`places`; ``full``: every place, for `likeliest_first`), the entry's list
    (``key``), how much its tickets may share (`choose`), and its words.
    Two-leg tickets share no leg on the first pass (GPWIN1's rule)."""
    if size == 2:
        n = TWO_PER_GAME if full else places("twos", sport)
        return {"floor": TWO_FLOOR, "long": TWO_LONG_FLOOR, "n": n, "min": n, "key": "twos",
                "shared": (0, None), "count": "two", "kind": "two-leg"}
    n = THREE_PER_GAME if full else places("threes", sport)
    return {"floor": THREE_FLOOR, "long": LONG_FLOOR, "n": n, "min": n, "key": "threes",
            "shared": (MAX_SHARED, None), "count": "three", "kind": "three-leg"}


def _parlays_word(n: int, kind: str) -> str:
    """"3 three-leg parlays", "a three-leg parlay": how a filled ticket's card says how many its game posts."""
    return f"a {kind} parlay" if n == 1 else f"{n} {kind} parlays"


def tickets_of(sport: str, game: dict, legs: list[dict], memo: dict | None = None,
               extra: list[dict] | None = None, picks: set | None = None, posted: dict | None = None,
               size: int = 3, books=None, prior_uses: dict | None = None, full: bool = False,
               last: list[dict] | None = None) -> dict:
    """A game's three-leg tickets (``threes``) from ``legs``, each with its
    backups from the same legs; those that clear THREE_FLOOR first. Beside them
    what the notes count: the legs tried (``pool``), the trios without a
    conflict (``threes_fit``) and how many of those clear the bar
    (``threes_clear``). ``size`` 2 makes basketball's two-leg tickets
    (``twos``, TWO_SPORTS) the same way, to their own bars (`_size_spec`).

    EVERY GAME ITS THREE (THREELEG1, 2026-11-19, and ZR, 2026-11-20; Ethan: "i
    want 3 3 leg player prop parlays", "the 3 best parlays possible with the
    data we have including the game report with the best possible props we
    have"). When fewer than THREE_MIN clear THREE_FLOOR from ``legs``, the game
    fills up to it from ``legs`` and then ``extra`` (a report's game's other
    priced props, not its picks: `from_report`), the fewest such legs first:
    one prop the report did not pick beside two of its picks, down to
    LONG_FLOOR; then the Most Likely board's picks for the game in the picks'
    places, on a ticket that clears THREE_FLOOR (`board_pick`); and last the
    game's best props, any of them, down to LONG_FLOOR. Each filled ticket says
    so on its card (`_fill_caveats`); ``wider`` counts the legs the fill could
    try and ``filled`` the tickets it made. ``extra`` may hold legs down to
    FILL_LEG_FLOOR (THREELEG2), and ``picks`` the report's picks among
    ``legs`` and ``extra`` (by `_leg_id`), when a pick under LEG_FLOOR rides in
    ``extra``: the fill takes the picks first and names every other leg.
    ``posted``: the game's tickets as the last build posted them ({kind:
    [identity]}, `posted_for`), each posted again while it is still one of
    these (`choose`). ``books``: `book_ranker`, so a ticket one book prices
    whole is chosen ahead of one no book does. ``prior_uses``: how many of the
    game's tickets already chosen each leg rides (`game_uses`), where the league
    caps a leg across them (GAME_CAP_SPORTS, step ABG). ``full``: every place
    a game has, whatever `places` says, for `likeliest_first` to choose from.
    ``last``: the game's other props under the fill's floor, for a game still
    short after every fill (ALWAYS THREE, LAST_USES)."""
    spec = _size_spec(size, sport, full)
    br = books or (lambda t: 0)
    floor, long_floor, n_min, shared = spec["floor"], spec["long"], spec["min"], spec["shared"]
    pool = sorted(legs, key=lambda l: -float(l["p"]))[:MAX_POOL]
    memo = {} if memo is None else memo
    keep = (posted or {}).get(spec["key"])
    # A PICK WHOSE NUMBER NO BOOK LISTS NOW RIDES ONLY ON A TICKET ALREADY POSTED
    # (step AAE, 2026-11-21; `mark_unlisted`). A Most Likely pick stays up at the
    # number it was posted at while the books move (engine/likely `lock`), and a
    # ticket made today from one whose number is gone is a ticket nobody can
    # place. A posted ticket stays, as `choose` keeps it, and says which leg
    # (`one_book`).
    kept = {tuple(tuple(x) for x in k) for k in keep or []}
    placeable = lambda t: ident(t) in kept or not any(l.get("_unlisted") for l in t["legs"])   # noqa: E731
    threes = [t for t in (ticket(sport, list(c), game, memo) for c in itertools.combinations(pool, size))
              if t and placeable(t)]
    strong3 = [t for t in threes if float(t["joint"]) >= floor]
    first = lambda t: (br(t), -float(t["joint"]), -(t.get("ev_at_naive") or -9))   # noqa: E731
    in_pool = {_leg_id(l) for l in pool}
    # A REPORT'S TICKETS SPREAD OVER ITS PICKS (RPCOVER1, `_choose` ``cover``): its picks among the legs.
    cover = (set(picks) & in_pool) if picks is not None and REPORT_COVER else None
    chosen = choose(strong3, spec["n"], rank=first, keep=keep, shared=shared, prior=prior_uses, cover=cover)
    own = set(picks) if picks is not None else in_pool
    # THE REPORT'S OWN PICKS FIRST INTO THE FILL'S POOL (PARLAYWIN1, 2026-11-19).
    # Every ticket takes two of them (FILL_OUTSIDE_MAX), and sorted by chance
    # alone a game's other props at 60% and better took the MAX_POOL places
    # ahead of its picks at 50-60% (a hockey game prices a hundred props, the
    # NFL's Sunday games forty once bought), leaving it nothing to build from.
    # …then the Most Likely board's picks for the game (`board_pick`), then its other props.
    more = sorted((l for l in extra or [] if _leg_id(l) not in in_pool),
                  key=lambda l: (_leg_id(l) not in own, not board_pick(l), -float(l["p"])))
    wider = pool + more[:max(0, MAX_POOL - len(pool))]
    filled = board_filled = props_filled = 0
    fill_fit = fill_clear = None
    past: set = set()                                                        # the tickets only PAST_CAP made room for
    if len(chosen) < n_min:
        outside = lambda t: sum(_leg_id(l) not in own for l in t["legs"])            # noqa: E731
        every = [t for t in (ticket(sport, list(c), game, memo) for c in itertools.combinations(wider, size))
                 if t and placeable(t)]
        # No more than FILL_OUTSIDE_MAX legs the report did not pick on a ticket.
        trios = [t for t in every if outside(t) <= FILL_OUTSIDE_MAX]
        cands = [t for t in trios if float(t["joint"]) >= long_floor]
        # What a game short of its three says it had (the heartbeat's reasons
        # and its note's `_uses_words`): every trio of its legs without a
        # conflict, whoever's legs (the last level tries them all, ZR), and
        # those at LONG_FLOOR.
        fill_fit = len(every)
        fill_clear = sum(1 for t in every if float(t["joint"]) >= long_floor)
        rank = lambda t: (outside(t), br(t), -float(t["joint"]), -(t.get("ev_at_naive") or -9))  # noqa: E731
        got = choose(cands, n_min, rank=rank, keep=keep, shared=shared, prior=prior_uses)
        # Each wider level adds to what the one before it made, never in its
        # place: a ticket of the report's picks stays while the places it leaves
        # are filled (behind the game's posted tickets, `choose`).
        held = lambda made: list(keep or []) + [ident(t) for t in made]             # noqa: E731
        stands = lambda l: _leg_id(l) in own or board_pick(l)                       # noqa: E731
        if len(got) < n_min:
            # THE MOST LIKELY BOARD'S PICKS STAND IN (BOARDFILL1, 2026-11-19;
            # Ethan, the day Sunday's props were bought on the Thursday: "I want
            # parlays ... for the games this weekend on Sunday"). Five of the
            # eleven Sunday games made no ticket: their reports carried 15 player
            # picks and 5 of them legs (the rest scorers, tackles and the like,
            # never a leg), and a ticket takes two of the report's. The game's
            # Most Likely picks its card had no room for are the board's own
            # numbers, which hit what they claim (the NFL's 62.2% said, 61.7%
            # hit, 2,036 picks): at LEG_FLOOR or better they may take the report's
            # picks' places, on a ticket that clears THREE_FLOOR, each one named.
            board3 = [t for t in every if outside(t) > FILL_OUTSIDE_MAX and all(stands(l) for l in t["legs"])
                      and float(t["joint"]) >= floor]
            wide = choose(cands + board3, n_min, rank=rank, keep=held(got), shared=shared, prior=prior_uses) if board3 else got
            if len(wide) > len(got):
                got = wide
        if len(got) < n_min:
            # THE GAME'S BEST PROPS, LAST (ZR, 2026-11-20: "the 3 best parlays
            # possible ... with the best possible props we have"). A game whose
            # report and Most Likely picks still make fewer than three takes
            # any of its props the fill could try, the report's picks first and
            # the fewest of the others, down to LONG_FLOOR; each leg named.
            rest = [t for t in every if outside(t) > FILL_OUTSIDE_MAX and float(t["joint"]) >= long_floor]
            wide = choose(cands + rest, n_min, rank=rank, keep=held(got), shared=shared, prior=prior_uses) if rest else got
            if len(wide) > len(got):
                got = wide
        late: set = set()
        if len(got) < n_min and always_three_on():
            # ALWAYS THREE (LAST_USES): the game's props under the fill's floor, then a leg on a third of its tickets,
            # then a longer ticket, then past the league's cap on a leg (PAST_CAP); each step only for the places the one
            # before it left.
            had, seen = {ident(t) for t in got}, {_leg_id(l) for l in wider}
            deep = (wider + sorted((l for l in last or [] if _leg_id(l) not in seen),
                                   key=lambda l: -float(l["p"])))[:LAST_POOL]
            every = [t for t in (ticket(sport, list(c), game, memo) for c in itertools.combinations(deep, size))
                     if t and placeable(t)]
            steps = [(MAX_USES, long_floor, 0), (LAST_USES, long_floor, 0), (LAST_USES, LAST_FLOOR[size], 0)]
            if prior_uses is not None:
                steps += [(LAST_USES, low, over) for over in PAST_CAP for low in (long_floor, LAST_FLOOR[size])]
            for most, low, over in steps:
                wide = choose([t for t in every if float(t["joint"]) >= low], n_min, rank=rank, keep=held(got),
                              shared=shared, prior=prior_uses, most=most, over=over)
                if len(wide) > len(got):
                    past |= ({ident(t) for t in wide} - {ident(t) for t in got}) if over else set()
                    got = wide
                if len(got) >= n_min:
                    break
            late = {ident(t) for t in got} - had
        mixed: set = set()
        if len(got) < n_min and _mlb_mixed.on(sport):         # BASEBALL HOOK 1 of 2 (engine/mlb/unrelated, off by default)
            seen_ = {_leg_id(l) for l in wider}
            deep_ = (wider + sorted((l for l in last or [] if _leg_id(l) not in seen_), key=lambda l: -float(l["p"])))[:LAST_POOL]
            free = _mlb_mixed.memo(deep_, game, memo)
            more_ = [_mlb_mixed.say(t, game) for t in (ticket(sport, list(c), game, free)
                                                       for c in itertools.combinations(deep_, size)) if t and placeable(t)]
            for t in sorted((t for t in more_ if float(t["joint"]) >= long_floor), key=rank):
                if len(got) < n_min and _fits_beside(got, t, LAST_USES):
                    got = got + [t]
                    mixed.add(ident(t))
        if len(got) > len(chosen):
            chosen = got
            for t in chosen:
                said = _fill_caveats(t, own, size, sport)
                if ident(t) in late:
                    said += _third_ride(t, chosen, spec["kind"])
                if ident(t) in mixed:
                    said = [_mlb_mixed.said(t)] + said
                if said or ident(t) in late:
                    t["caveats"] = list(t.get("caveats") or []) + said
                    # A last-step ticket of the report's own picks has no leg from beyond them, and is not said to
                    # (the Parlays page's chip and its tier read ``filled``; 29 December 2026).
                    if outside(t) or ident(t) not in late:
                        t["filled"] = True
                        filled += 1
                    # How it was made up (FILL_KINDS), journaled with it, so the
                    # record says how each kind of filled ticket does apart.
                    if outside(t) > FILL_OUTSIDE_MAX:
                        if all(stands(l) for l in t["legs"]):
                            board_filled += 1
                            t["fill"] = "board"
                        else:
                            props_filled += 1
                            t["fill"] = "props"
                    elif outside(t):
                        t["fill"] = "one"
                    if ident(t) in late:
                        t["fill"] = "last"
                    if ident(t) in mixed:                      # BASEBALL HOOK 2 of 2 (engine/mlb/unrelated)
                        t["fill"] = "mixed"
    for t in chosen:
        # A backup is a leg to take in another's place: one a book lists now.
        t["backups"] = [{"for": b["for"], "leg": slim(b["leg"])}
                        for b in backups(sport, t, [l for l in wider if not l.get("_unlisted")], game)]
        t["legs"] = [dict(slim(l), **({} if _leg_id(l) in own or board_pick(l) else {"filler": True}))
                     for l in t["legs"]]
    return {spec["key"]: chosen, "pool": len(pool), "threes_fit": len(threes), "threes_clear": len(strong3),
            "size": size, "sport": sport, "wider": len(wider), "filled": filled,
            # Tickets the Most Likely board's picks stood in on (`board_pick`), and
            # tickets the game's other props made up (ZR).
            "board_filled": board_filled, "props_filled": props_filled,
            "fill_fit": fill_fit, "fill_clear": fill_clear,
            # The report's own picks among the legs a ticket could take (a ticket takes two at least).
            "wider_own": sum(1 for l in wider if _leg_id(l) in own),
            # Chosen around the game's other tickets, a leg on GAME_CAP_USES of them all (step ABG).
            "game_capped": prior_uses is not None,
            # The tickets (`ident`) with a leg past that cap, for a place nothing else filled (PAST_CAP).
            "past_cap": past}


#: HOW A FILLED TICKET WAS MADE UP (ZR, 2026-11-20), journaled with it
#: (engine/parlayledger ``fill``) so the record says how each kind does apart:
#: one prop the report did not pick beside two of its picks ("one"), the Most
#: Likely board's picks standing in ("board"), the game's best props, last
#: ("props"), a short game's last step ("last", LAST_USES), and a scorer pair with a stand-in scorer ("stand_in"). A ticket
#: of the report's own picks carries none, unless it rides a pick from a deeper card's fifth or sixth seat
#: ("deep", `mark_deep`).
FILL_KINDS = ("one", "board", "props", "last", "stand_in", "deep", "mixed")

#: A TICKET ON A DEEPER CARD'S PICK, READ APART (15 December 2026). Every game's card ranks six picks since
#: 15 December, where a featured game's alone did (engine/gamereport.card_deep_on), so a game's tickets take more of
#: the report's own picks and fill less. Read first on the public record (to 15 December, since 20 November): the
#: three- and two-leg tickets made of the report's own picks alone hit what we said for them (365 of 931 where we
#: said 366), and those with a leg the report did not pick beat it (one other prop, the Most Likely board's picks,
#: the game's best props: 603 of 1,635 where we said 535), +6.5% against +18.7% a ticket. Part of that is legs the
#: record has since taken off every ticket (RECORD_OFF_LEGS); the rest is what the deeper cards will say. A ticket
#: of the report's own picks that rides a pick only a fifth or sixth seat gave it says so (`fill` "deep",
#: journaled), so the record reads those tickets beside the ones the first four seats make, from the first night.
DEEP_FILL = "deep"


def mark_deep(tickets, deep) -> int:
    """Mark each ticket of the report's own picks (no `fill`) that rides a leg in ``deep`` (`_pick_key`s of the
    card's seats past its first four, engine/gamereport._parlays_from_picks) with ``fill`` DEEP_FILL; how many.
    Nothing else on a ticket changes. Never raises."""
    if not deep:
        return 0
    n = 0
    for t in tickets or []:
        try:
            if isinstance(t, dict) and not t.get("fill") and any(
                    isinstance(l, dict) and _pick_key(l) in deep for l in t.get("legs") or []):
                t["fill"] = DEEP_FILL
                n += 1
        except Exception:                                    # noqa: BLE001
            continue
    return n


def likeliest_first(sport: str, game: dict, made3: dict, made2: dict | None, legs: list, own: set,
                    posted: dict | None = None, books=None) -> None:
    """A GAME'S PARLAYS FROM ITS LIKELIEST LEGS (28 December 2026; engine/parlayplan ``likeliest``). ``made3`` and
    ``made2`` are the game's full sets (`tickets_of` ``full``); every leg on them is one the game may ride, and its
    parlays are the likeliest tickets those legs make, `places` of each size, in place. Where a ticket takes one
    club's legs alone it is still clearly the likelier (`_choose`, SIDE_EDGE), and what one book prices whole still
    comes first (``books``).

    Tested with this function's own rules on every game settled from 16 November to 27 December: the first two-leg
    ticket hit 53.4% to 8 December and 49.5% after where its price needed 46, +90 units, against +28 for the one
    posted first; the first three-leg one +50 against +36. A game's second-choice legs come from the report's card,
    whose seats are not in order of chance.

    College basketball's two-leg one stays as it was chosen (its likeliest pair did worse in both halves).
    ``legs``: the game's legs in full, by `_leg_id`; ``own``: the report's picks among them.

    NEVER FEWER THAN THE GAME HAD (the owner, the evening of 28 December: "there should always be 3"): where the
    likeliest leave a place empty, the game's own next ticket takes it. And where a league caps a leg across a game's
    lists (`game_cap_on`), its two-leg tickets are chosen around its three-leg ones, as `tickets_of` chooses them."""
    from .parlayplan import on
    full = {_leg_id(l): l for l in legs or []}
    pool: dict = {}
    for made, key in ((made3, "threes"), (made2, "twos")):
        for t in (made or {}).get(key) or []:
            for l in t.get("legs") or []:
                if _leg_id(l) in full:
                    pool.setdefault(_leg_id(l), full[_leg_id(l)])
    best = sorted(pool.values(), key=lambda l: -float(l["p"]))[:MAX_POOL]
    memo: dict = {}
    br = books or (lambda t: 0)
    for made, size in ((made3, 3), (made2, 2)):
        if not made:
            continue
        spec = _size_spec(size, sport)
        got = list(made.get(spec["key"]) or [])
        if size == 3 or sport not in LIKELIEST_TWO_OFF:
            cands = [t for t in (ticket(sport, list(c), game, memo) for c in itertools.combinations(best, size))
                     if t and float(t["joint"]) >= spec["long"] and not any(l.get("_unlisted") for l in t["legs"])]
            prior = _uses_before(posted, made3["threes"]) if size == 2 and game_cap_on(sport) else None
            rank = lambda t: (br(t), -float(t["joint"]), -(t.get("ev_at_naive") or -9))   # noqa: E731
            if on("same_once"):                                # of two tickets that differ by a number alone, the better
                cands = list({ident(t): t for t in sorted(cands, key=rank, reverse=True)}.values())
            new = choose(cands, spec["n"], rank=rank,
                         keep=(posted or {}).get(spec["key"]), shared=spec["shared"], prior=prior)
            if new:
                was = {ident(t): t for t in got}
                full_up, mine = min(len(got), spec["n"]), [was.get(ident(t)) or _finish(sport, game, t, own, best, size)
                                                           for t in new]
                for t in got:
                    if len(mine) < full_up and ident(t) not in {ident(o) for o in mine} and _fits_beside(mine, t) \
                            and _under_cap(mine, t, prior):
                        mine.append(t)
                got = mine if len(mine) >= full_up else got
        made[spec["key"]] = got[:spec["n"]]
        kinds = [t.get("fill") for t in made[spec["key"]]]
        made.update(filled=sum(bool(t.get("filled")) for t in made[spec["key"]]),
                    board_filled=kinds.count("board"), props_filled=kinds.count("props"))


#: Where a game's two-leg ticket stays as it was chosen (`likeliest_first`).
LIKELIEST_TWO_OFF = ("cbb",)


def _under_cap(chosen: list, t: dict, prior: dict | None) -> bool:
    """May ``t`` join ``chosen`` where a league caps a leg across a game's lists: every leg of it on fewer than
    GAME_CAP_USES of them and of ``prior`` (the game's other tickets). True where there is no cap (None)."""
    if prior is None:
        return True
    uses = game_uses(chosen)
    return all(uses.get(_cap_key(l), 0) + prior.get(_cap_key(l), 0) < GAME_CAP_USES for l in t.get("legs") or [])


def _finish(sport: str, game: dict, t: dict, own: set, legs: list, size: int) -> dict:
    """A ticket `likeliest_first` made, as `tickets_of` leaves one: what it says of a leg the report did not pick, how
    it was made up (``fill``), its backups, and its legs in the board's words."""
    outside = [l for l in t["legs"] if _leg_id(l) not in own]
    said = _fill_caveats(t, own, size, sport)
    if said:
        t = dict(t, caveats=list(t.get("caveats") or []) + said, filled=True)
        if len(outside) > FILL_OUTSIDE_MAX:
            t["fill"] = "board" if all(_leg_id(l) in own or board_pick(l) for l in t["legs"]) else "props"
        elif outside:
            t["fill"] = "one"
    t["backups"] = [{"for": b["for"], "leg": slim(b["leg"])} for b in backups(sport, t, legs, game)]
    t["legs"] = [dict(slim(l), **({} if _leg_id(l) in own or board_pick(l) else {"filler": True})) for l in t["legs"]]
    return t


def _third_ride(t: dict, chosen: list, kind: str) -> list[str]:
    """What a short game's last ticket says of a leg that rides more than MAX_USES of its parlays (LAST_USES)."""
    many = [l for l in t.get("legs") or [] if sum(_leg_id(l) in {_leg_id(o) for o in c["legs"]} for c in chosen) > MAX_USES]
    if not many:
        return []
    return [f"{_and([str(l.get('player') or '') for l in many])} {'rides' if len(many) == 1 else 'ride'} three of this "
            f"game's {kind} parlays: it had too few legs that fit to give each another"]


def board_pick(leg: dict) -> bool:
    """A leg that is the Most Likely board's own pick (a seat of the board's or
    one its seat caps dropped: pool "likely") at LEG_FLOOR or better: the legs
    that may stand in for a report's picks (`tickets_of`, BOARDFILL1)."""
    try:
        return leg.get("pool") == "likely" and float(leg.get("p") or 0) >= LEG_FLOOR
    except (TypeError, ValueError):
        return False


def _fill_caveats(t: dict, own: set, size: int = 3, sport: str = "") -> list[str]:
    """What a ticket filling its game up to THREE_MIN (a two-leg one's
    TWO_MIN) says on its card: the legs that are not the report's picks (the
    Most Likely board's picks for the game, and any other prop), and that it
    is a longer ticket when it is under its floor. Nothing for a ticket of the
    picks that clears it."""
    spec = _size_spec(size, sport)
    kind = spec["kind"]
    has = _parlays_word(spec["min"], kind)
    out = []
    outside = [l for l in t["legs"] if _leg_id(l) not in own]
    likely = [l for l in outside if board_pick(l)]
    board = [l for l in outside if not board_pick(l)]
    if likely:
        named = _and([f"{pick_words(l)} ({float(l.get('p') or 0):.0%})" for l in likely])
        out.append(f"{named} {'is not one of' if len(likely) == 1 else 'are not'} this report's picks: "
                   f"{'a Most Likely pick' if len(likely) == 1 else 'Most Likely picks'} for this game the "
                   f"report's card did not list, added so the game has {has}")
    if board:
        named = _and([f"{pick_words(l)} ({float(l.get('p') or 0):.0%})" for l in board])
        out.append(f"{named} {'is not one of' if len(board) == 1 else 'are not'} this report's picks: "
                   f"{'a prop' if len(board) == 1 else 'props'} the board priced, added so the game has {has}")
    low = [l for l in t["legs"] if float(l.get("p") or 0) < LEG_FLOOR]
    if low:
        named = _and([f"{pick_words(l)} ({float(l.get('p') or 0):.0%})" for l in low])
        out.append(f"{named} {'is' if len(low) == 1 else 'are'} under the {LEG_FLOOR:.0%} a leg is built to: "
                   f"this game had too few props that high to make {has}")
    joint = float(t.get("joint") or 0)
    if joint < spec["floor"]:
        out.append(f"A longer ticket: {joint * 100:.1f}% by our numbers, under the {spec['floor']:.0%} a {kind} "
                   f"parlay is built to — this game had no stronger one"
                   + (f" to make up its {spec['min']}" if spec["min"] > 1 else ""))
    return out


def _uses_words(made: dict) -> str:
    """What else stops a game short when more of its trios (pairs) reach the
    longer ticket's floor than it made: a leg rides on MAX_USES tickets at
    most (`choose`), LAST_USES where the last step to three is on, which goes
    past a league's cap on a leg too (PAST_CAP)."""
    n = len(made.get(_size_spec(int(made.get("size") or 3), str(made.get("sport") or ""))["key"]) or [])
    where = (f"{LAST_USES} tickets" if always_three_on() else f"{GAME_CAP_USES} of the game's parlays"
             if made.get("game_capped") else f"{MAX_USES} tickets")
    return f", with no leg on more than {where}" if n and int(made.get("fill_clear") or 0) > n else ""


def _and(words: list) -> str:
    """"A", "A and B", "A, B and C"."""
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + f" and {words[-1]}" if words else ""


def _threes_note(made: dict, whose: str = "this game's priced props") -> str:
    """Why a game has fewer than THREE_MIN three-leg tickets (TWO_MIN two-leg
    ones, ``made`` from `tickets_of` ``size=2``): too few legs, or none of the
    ones it has fit together and reach the longer ticket's floor."""
    size = int(made.get("size") or 3)
    spec = _size_spec(size, str(made.get("sport") or ""))
    n, wider = len(made[spec["key"]]), made.get("wider", made["pool"])
    head = f"{n} of {spec['min']}: "
    if wider < size:
        return (head + f"a {spec['kind']} parlay takes {spec['count']} legs at {LEG_FLOOR:.0%} or better, and "
                f"{whose} {'make' if wider != 1 else 'makes'} {wider}")
    return (head + f"the {wider} legs at {LEG_FLOOR:.0%} or better in {whose} make no "
            f"{'other ' if n else ''}{spec['kind']} ticket without a conflict that reaches "
            f"{spec['long'] * 100:g}% by our numbers{_uses_words(made)}")


def build_game(sport: str, game: dict, legs: list[dict], scorers: list[dict],
               priced: int | None = None, pairs_out: dict | None = None, spare: list | None = None,
               books=None) -> dict:
    """A game's three three-leg tickets and three scorer pairs (basketball's
    three two-leg tickets in their place, TWO_SPORTS), and why there are fewer
    when there are. ``priced`` is how many priced scorers the game
    had before the research read them (`research_scorers`); ``spare`` its
    scorers that only fill (`stand_ins`). ``pairs_out`` is given every scorer
    pair the game could post, under its label, so the report stage can choose
    them again with the posted ones first (`report_only`)."""
    memo: dict = {}
    made = tickets_of(sport, game, legs, memo, books=books)
    chosen, n_threes, n_pool = made["threes"], made["threes_fit"], made["pool"]
    out = {"game": game_label(game), "home": game.get("home"), "away": game.get("away"),
           "date": game.get("date") or "", "kickoff": game.get("kickoff") or "",
           "threes": chosen, "legs_read": n_pool, "threes_considered": n_threes}
    if len(chosen) < places("threes", sport):
        out["threes_note"] = _threes_note(made)
    if sport in TWO_SPORTS:
        # THREE TWO-LEG TICKETS (TWO_SPORTS: every league), player props built
        # as the three-leg ones are.
        made2 = tickets_of(sport, game, legs, memo, size=2, books=books,
                           prior_uses=game_uses(chosen) if game_cap_on(sport) else None)
        out["twos"] = made2["twos"]
        if len(out["twos"]) < places("twos", sport):
            out["twos_note"] = _threes_note(made2)
    from .parlayplan import BOWL_NOTE, scorers_off
    if sport in SCORER_MARKETS and scorers_off(sport, game.get("date")):
        # No scorer ticket in this game at all (engine/parlayplan ``no_bowl_td``), said on its report.
        out["scorers"], out["scorers_note"] = [], BOWL_NOTE
    elif sport in SCORER_MARKETS:
        n_want = places("scorers", sport)
        researched = sport in RESEARCH_SPORTS
        rank = scorer_rank(researched)
        # THE RESEARCH FIRST (RESEARCH_SPORTS): the strongest cases are the
        # scorers tried, and the pairs are ranked on them; our chance breaks
        # ties. Hockey ranks on the chance.
        # Football's scorers at our touchdown rule are tried first (step AAP, `scorer_rank`).
        rule = td_rule_first_on()
        by_leg = (lambda l: (int(rule and float(l["p"]) < TD_RULE_PAIR), -int(l.get("research") or 0),
                             -float(l["p"]))) if researched \
            else (lambda l: (-float(l["p"]),))
        sc = sorted(scorers, key=by_leg)[:MAX_SCORERS]

        def pairs_of(legs_: list, fill: set, size: int = 2) -> list:
            # Every pair of ``legs_`` that fits, its research summed; one with a
            # scorer from ``fill`` counts and names it (`stand_ins`).
            out_ = []
            for c in itertools.combinations(legs_, size):
                t = ticket(sport, list(c), game, memo)
                if not t:
                    continue
                if researched:
                    t["research"] = sum(int(l.get("research") or 0) for l in t["legs"])
                n = sum(_leg_id(l) in fill for l in t["legs"])
                if n:
                    t["stand_ins"] = n
                    t["fill"] = "stand_in"                  # journaled: the record says how they did apart
                    t["caveats"] = list(t.get("caveats") or []) + [_stand_in_caveat(l, sport) for l in t["legs"]
                                                                   if _leg_id(l) in fill]
                out_.append(t)
            return out_
        pairs = pairs_of(sc, set())
        got = choose(pairs, n_want, rank=rank, researched=researched)
        if len(got) < n_want and spare:
            # THREE A GAME (ZR): its next scorers fill, the fewest on a pair, each named (`stand_ins`).
            extra = sorted(spare, key=lambda l: (l.get("stand_in") != "weaker",) + by_leg(l))[:MAX_SCORERS]
            pairs = pairs_of(sc + extra, {_leg_id(l) for l in extra})
            # The researched pairs stay and the fill only adds to them (as the
            # three-leg fill does, `held`): chosen afresh, a stand-in at a
            # shorter price took a researched scorer's place once two pass
            # catchers from one team stopped sharing a pair (`pair_link`).
            wide = choose(pairs, n_want, rank=rank, researched=researched,
                          keep=[ident(t) for t in got])
            if len(wide) > len(got):
                got = wide
        if len(got) < n_want:
            got = choose_all(pairs, n_want, rank=rank, researched=researched, keep=[ident(t) for t in got])
        trios = []
        if td3_fits(sport, game):
            # Three scorers in a high-scoring game (TD3_TOTAL): the likeliest first, as it was measured; its next
            # scorers fill as they do for the pairs, each named.
            trios = pairs_of(sc, set(), 3)
            likeliest = lambda t: (int(t.get("stand_ins") or 0), -float(t["joint"]))                 # noqa: E731
            got3 = choose(trios, TD3_PER_GAME, rank=likeliest)
            if len(got3) < TD3_PER_GAME and spare:
                extra = sorted(spare, key=lambda l: (l.get("stand_in") != "weaker",) + by_leg(l))[:MAX_SCORERS]
                trios = pairs_of(sc + extra, {_leg_id(l) for l in extra}, 3)
                wide = choose(trios, TD3_PER_GAME, rank=likeliest, keep=[ident(t) for t in got3])
                got3 = wide if len(wide) > len(got3) else got3
            if len(got3) < TD3_PER_GAME:
                got3 = choose_all(trios, TD3_PER_GAME, rank=likeliest, keep=[ident(t) for t in got3])
        if pairs_out is not None:
            pairs_out[game_label(game)] = pairs
        first = {_leg_id(l) for l in sc}
        out["scorers"] = [dict(t, legs=[dict(slim(l), **({} if _leg_id(l) in first else {"filler": True}))
                                        for l in t["legs"]]) for t in got + (got3 if trios else [])]
        n_pairs = len(got)
        outlook = td_outlook(sport, game)             # said only where touchdown parlays are posted (`_recount`)
        if outlook:
            out["td_outlook"] = outlook
        out["scorers_read"] = len(sc)
        if researched:
            out["scorers_priced"] = len(sc) if priced is None else int(priced)
        if n_pairs < n_want:
            floor = f"{SCORER_FLOOR.get(sport, 0.25):.0%}"
            fill_floor = f"{SCORER_FILL_FLOOR.get(sport, SCORER_FLOOR.get(sport, 0.25)):.0%}"
            # Said as a reader counts, never "scorer(s)" (step AIC): "touchdown scorers", "goal scorers".
            word = {"touchdown": "touchdown scorer"}.get(SCORER_WORDS.get(sport, "scorer"),
                                                         SCORER_WORDS.get(sport, "scorer"))
            lead = pairs_lead(n_pairs, n_want, sport)
            if researched:
                n_priced = out["scorers_priced"]
                more = (f" and {len(spare)} more with a red-zone role down to {fill_floor} could fill" if spare else "")
                out["scorers_note"] = f"{lead}: " + (
                    f"no scorer in this game is at {floor} or better{',' + more if more else ''}" if not n_priced else
                    f"{len(sc)} of the {n_priced} priced "
                    f"{'scorer' if n_priced == 1 else 'scorers'} in this game at {floor} or better "
                    f"{'carries' if len(sc) == 1 else 'carry'} a research case — a red-zone role "
                    f"and {RESEARCH_MIN} or more of the {RESEARCH_MAX} research points (the team's expected "
                    f"points, the defense faced, usage and red-zone work, the matchup read and the "
                    f"game script){' —' + more if more else ''}")
            else:
                out["scorers_note"] = (f"{lead}: {len(sc)} priced "
                                       f"{word if len(sc) == 1 else word + 's'} in this game at "
                                       f"{floor} or better, and {len(spare or [])} more down to {fill_floor}")
    else:
        out["scorers"] = []
        if sport not in TWO_SPORTS:                          # (no league now: each has its two-leg tickets)
            out["scorers_note"] = "No scorer pairs in this league: its books post no anytime scorer we price"
    return out


# --- a game still to play with no priced prop (THREELEG3) ------------------------------------
# EVERY GAME ITS ENTRY (THREELEG3, 2026-11-19; Ethan the same day: "I want those
# for every single game"). The NFL's Thursday board held thirteen games and posted
# parlays on three: a game had an entry only when a leg at LEG_FLOOR or a priced
# scorer fell in it, and the books' player props are bought for tonight's games
# and, in the two weekly leagues, the next day's (engine/oddsbudget
# DAY_BEFORE_LEAGUES), so Sunday's ten had nothing to build from and their
# reports dropped the parlays section without a word. A game whose props all sat
# under LEG_FLOOR had no entry either, so the fill down to FILL_LEG_FLOOR never
# reached it. Every game still to play has its entry now; one with no priced
# prop says when its props are bought (`props_note`), and its report says so in
# one line.
#: Why a game still to play has no priced prop (`props_note`).
PROPS_WAIT, PROPS_NONE = "props_not_bought", "no_props_priced"
#: How far ahead the buying schedule speaks for (`props_note`): a board holds
#: the coming week, and a game further out says only that nothing is priced.
PROPS_WAIT_MAX_DAYS = 10


#: A GAME WHOSE PROPS ARE BOUGHT, BY COUNT (EARLYPROPS1, 2026-11-19). The NFL's
#: far pull bought Sunday's props on the Thursday, about 36 a game, and the
#: games still read "bought from three days before it ... once the books post
#: them", ten of them, because a game inside its buying days that was short of
#: its tickets kept the calendar's word whatever was on file (step YQ's stray prop
#: or two). From this many priced props a game's are bought: short of its three,
#: it says the real reason (`_report_note`).
PROPS_BOUGHT_MIN = 10


def _priced_counts(board: dict, games: list) -> dict:
    """Each game's (`game_label`) player props a book has priced, counted once
    each: a row of the board's at a real book, the proxy line's aside."""
    seen: dict = {}
    for key in ("recommendations", "most_likely"):
        for r in board.get(key) or []:
            if not isinstance(r, dict) or r.get("has_market") is False or r.get("_game_leg"):
                continue
            if str(r.get("book") or "").strip().lower() in ("", "proxy"):
                continue
            g = _game_of(r, games)
            if g:
                seen.setdefault(game_label(g), set()).add(
                    (r.get("player"), r.get("market"), str(r.get("side") or "").upper(), r.get("line")))
    return {k: len(v) for k, v in seen.items()}


def _slate_today(now=None) -> str:
    """Today's slate (ISO date, Eastern, rolled at 5 AM: engine/slateday). A
    naive ``now`` is UTC, as the builders' clock reads it
    (losspatterns.minutes_until)."""
    from .slateday import baseball_day
    if isinstance(now, (int, float)) and not isinstance(now, bool):
        from .oddsbudget import slate_day
        return slate_day(float(now))
    if isinstance(now, dt.datetime):
        from zoneinfo import ZoneInfo
        aware = now if now.tzinfo is not None else now.replace(tzinfo=dt.timezone.utc)
        return baseball_day(aware.astimezone(ZoneInfo("America/New_York")))
    return baseball_day()


#: When a league's props are first bought, in words (engine/oddsbudget.buy_ahead_days).
_LEAD_WORDS = {0: "on its game day", 1: "the day before it", 2: "from two days before it",
               3: "from three days before it"}


def props_note(sport: str, game: dict, now=None) -> tuple[str, str]:
    """Why a game still to play has no priced prop, and when it will: (reason,
    words). The NFL buys a game's props from three days before it (EARLYPROPS1:
    Sunday's from Thursday), college football the day before it, the rest on
    its day (engine/oddsbudget.buy_ahead_days). Further out, it says the day
    they are first bought; inside the NFL's far days the books may not have
    posted them yet; the day before, and on the day, no book has priced one."""
    from .oddsbudget import buy_ahead_days
    lead = buy_ahead_days(sport)
    try:
        day = dt.date.fromisoformat(str(game.get("date") or "")[:10])
        ahead = (day - dt.date.fromisoformat(_slate_today(now))).days
    except ValueError:
        day, ahead = None, 0
    words = _LEAD_WORDS.get(lead, f"from {lead} days before it")
    if day is not None and lead + 1 <= ahead <= PROPS_WAIT_MAX_DAYS:
        when = day - dt.timedelta(days=lead)
        return PROPS_WAIT, (f"the books' player props for this game are bought {words}, on {when.strftime('%A')}, "
                            f"and its parlays are built from them then")
    if day is not None and 2 <= ahead <= lead:
        return PROPS_WAIT, (f"the books' player props for this game are bought {words}, and its parlays are "
                            f"built from them once the books post them")
    return PROPS_NONE, ("no book has priced a player prop in this game yet, and its parlays are built from "
                        "them once one does")


def _wait_note(n: int, words: str, sport: str = "") -> str:
    """A game short of its three-leg tickets while its props are still to be bought: how
    many it has, and when the rest come (`props_note`)."""
    return f"{n} of {places('threes', sport)}: {words}" if n else words


def build(board: dict, sport: str, now=None) -> dict:
    """{"sport", "date", "games": [...], "counts"} for every game on the
    board still to play."""
    sp = str(sport or "").lower()
    games = [g for g in board.get("games") or [] if isinstance(g, dict) and g.get("home") and g.get("away")]
    legs = enrich(legs_for(board, sp, now), board)
    # Every priced scorer down to the fill's floor (SCORER_FILL_FLOOR): those at
    # SCORER_FLOOR are the research's to read, the rest only fill (`stand_ins`).
    floor = SCORER_FLOOR.get(sp, 0.25)
    every_scorer = enrich(scorer_legs(board, sp, now, floor=min(floor, SCORER_FILL_FLOOR.get(sp, floor))), board)
    priced = [l for l in every_scorer if float(l.get("p") or 0) >= floor]
    # THE RESEARCH READS EVERY PRICED SCORER (`research_scorers`): the ones it
    # makes a case for are the touchdown pairs' legs.
    census: dict = {}
    scorers, _ = research_scorers(priced, board, games, sp, census)
    spare = stand_ins(every_scorer, scorers, board, games, sp) if sp in SCORER_MARKETS else []
    by_game: dict = {}

    def slot(g):
        return by_game.setdefault(game_label(g), {"g": g, "legs": [], "scorers": [], "spare": [], "priced": 0})
    for leg in legs:
        g = _game_of(leg, games)
        if g:
            slot(g)["legs"].append(leg)
    for leg in priced:
        g = _game_of(leg, games)
        if g:
            slot(g)["priced"] += 1
    for leg in scorers:
        g = _game_of(leg, games)
        if g:
            slot(g)["scorers"].append(leg)
    for leg in spare:
        g = _game_of(leg, games)
        if g:
            slot(g)["spare"].append(leg)
    out_games = []
    priced_n = _priced_counts(board, games)
    scorer_pairs: dict = {}
    index, carried = quote_index(board), carried_picks(board)
    books = book_ranker(index, carried, sp)
    for g in games:
        x = by_game.get(game_label(g))
        if not x:
            # Every game still to play has its entry (THREELEG3): its report's
            # picks and the game's props under LEG_FLOOR fill it (`from_report`).
            if game_started(g, now):
                continue
            x = slot(g)
        e = build_game(sp, x["g"], x["legs"], x["scorers"], priced=x["priced"], pairs_out=scorer_pairs,
                       spare=x["spare"], books=books)
        why, words = props_note(sp, g, now)
        n_priced = priced_n.get(game_label(g), 0)
        if not (x["legs"] or x["priced"]) and not n_priced:
            # No prop priced at all: when they come, said once (`props_note`).
            e.update(no_props=why, props_note=words, threes_note=words)
            e.pop("scorers_note", None)
            e.pop("twos_note", None)
        elif why == PROPS_WAIT and len(e["threes"]) < places("threes", sp) and n_priced < PROPS_BOUGHT_MIN:
            # A prop or two on file, the game's own not bought yet (19 November:
            # nine of the NFL's Sunday games read "too few props" on a Thursday).
            # A game whose props are bought (PROPS_BOUGHT_MIN) is short for a
            # reason of its own, and its report says it (`from_report`).
            e.update(no_props=why, props_note=words, threes_note=_wait_note(len(e["threes"]), words, sp))
        out_games.append(e)
    # Every scorer pair each game could post, for the report stage (`report_only`): working state.
    if scorer_pairs:
        board[SCORER_PAIRS_KEY] = scorer_pairs
    else:
        board.pop(SCORER_PAIRS_KEY, None)
    # Each player-prop ticket's class, and the one book that prices it (`label_tickets`).
    for e in out_games:
        if not e.get("kept"):
            label_tickets(e, sp, index, carried, board)
    return {"sport": sp, "date": board.get("date") or "", "games": out_games,
            "take_edge": TAKE_EDGE, "leg_floor": LEG_FLOOR, "three_floor": THREE_FLOOR,
            # How many of each a game of this league posts (`places`), for the pages' words.
            "per_game": {k: places(k, sp) for k in LOCK_KINDS if k != "scorers" or sp in SCORER_MARKETS},
            **({"two_floor": TWO_FLOOR} if sp in TWO_SPORTS else {}),
            "counts": {"games": len(out_games), "threes": sum(len(x["threes"]) for x in out_games),
                       # Games with no prop priced yet (`props_note`), each kind.
                       "no_props": {k: n for k in (PROPS_WAIT, PROPS_NONE)
                                    if (n := sum(1 for x in out_games if x.get("no_props") == k))},
                       "paper_threes": sum(len(x.get("paper_threes") or []) for x in out_games),
                       "scorers": sum(len(x["scorers"]) for x in out_games),
                       # The two-leg tickets (TWO_SPORTS).
                       **({"twos": sum(len(x.get("twos") or []) for x in out_games),
                           "filled_twos": sum(1 for x in out_games for t in x.get("twos") or [] if t.get("filled"))}
                          if sp in TWO_SPORTS else {}),
                       # Tickets that filled a game up to THREE_MIN (`tickets_of`), and
                       # scorer pairs up to SCORER_PER_GAME (`stand_ins`).
                       "filled_threes": sum(1 for x in out_games for t in x["threes"] if t.get("filled")),
                       "filled_scorers": sum(1 for x in out_games for t in x["scorers"] if t.get("stand_ins")),
                       # One-club tickets (`choose`), each saying why it is one.
                       "one_club_threes": sum(one_club(t) for x in out_games for t in x["threes"]),
                       "one_club_scorers": sum(one_club(t) for x in out_games for t in x["scorers"]),
                       # The one-club bar in force (`side_bar`): the record's, or the defaults.
                       "side_bar": dict(zip(("edge", "research", "fitted"), side_bar()),
                                         **({"error": SIDE_BAR_ERROR} if SIDE_BAR_ERROR else {})),
                       # The weight a positive link between legs carries (`link_weight`).
                       "link_weight": dict({"weight": link_weight(sp)}, **({"error": LINK_ERROR} if LINK_ERROR else {})),
                       # The legs' learned correction in force (engine/legfit), each kind.
                       "leg_fit": _leg_fit_census(sp),
                       # The carried picks could not be read (`mark_unlisted`): none was kept off a new ticket.
                       **({"unlisted_error": UNLISTED_ERROR} if UNLISTED_ERROR else {})},
            # WHY A PRICED SCORER WAS NO LEG (`research_scorers`), football only.
            **({"research_census": dict(sorted(census.items(), key=lambda kv: -kv[1])),
                "scorers_priced": len(priced), "scorers_researched": len(scorers)}
               if sp in RESEARCH_SPORTS else {}),
            "note": ("Every ticket here is tracked and graded on the record, staked at nothing: same-game "
                     "parlays have lost money on our record so far, because a book's same-game price "
                     "takes more than the link between our picks has paid. Take one only at its price "
                     "or better.")}


def attach(board: dict, sport: str) -> dict:
    """Hang each game's parlays on the board as `game_parlays` (a paid
    key, engine/gate.PAID_KEYS). Never raises.

    ONCE, WHILE THE POOL IS THERE. College football builds them before its
    report and again from the parlay hook after `potd.attach` has taken the
    Most Likely pool (`pool_legs`); the second pass would build from fewer
    legs and replace the first. A build made with the pool stands."""
    from .potd import POOL_KEY
    if str(sport or "").lower() not in SPORTS:
        return board
    have = board.get("game_parlays")
    if isinstance(have, dict) and have.get("pooled") and POOL_KEY not in board:
        return board
    # THE REPORTS' TICKETS STAND (GPLEGS1): once a board's reports have built
    # its three-leg tickets from their own picks (`report_only` marks it), a
    # later pass of this hook (college's, after its report) builds nothing.
    if isinstance(have, dict) and have.get("from_reports"):
        return board
    try:
        board["game_parlays"] = build(board, sport)
        if POOL_KEY in board:
            board["game_parlays"]["pooled"] = True
    except Exception as exc:                                 # noqa: BLE001
        board["game_parlays"] = {"sport": sport, "games": [], "note": f"the game parlays did not build: {exc}"}
    attach_ranked(board, sport)
    return board


def for_game(board: dict, home: str, away: str) -> dict | None:
    """One game's parlays off a built board, or None."""
    for x in ((board or {}).get("game_parlays") or {}).get("games") or []:
        if x.get("home") == home and x.get("away") == away:
            return x
    return None


# --- the report's own picks are the legs ------------------------------------------------------
# THE PARLAYS ARE MADE OF THE REPORT'S PICKS (GPLEGS1; Ethan, 2026-11-17, two
# screenshots of How our reports did, Monday's NBA: picks 4 of 5 and parlays 0
# of 3, picks 6 of 7 and parlays 1 of 6: "how are we hitting so many picks
# without winning any parlays, but we're still using those picks? That doesn't
# make any sense, so fix that").
#
# They were not using those picks. A game's tickets were built before its
# report, from every prop the board priced at 60% or better (`legs_for`), and
# on the record more than half their legs were no pick of the report's: 50 of
# Monday's 90 NBA legs, all 495 of the NFL's week. The report's own picks hit
# 41 of 62 that night (75% as legs), the others 62%; Rockets at Heat's four
# picks on its tickets all hit, and each ticket lost on a leg the report never
# picked (Bam Adebayo over 0.5 threes twice). Built from the picks alone, that
# night's tickets would have hit 7 of 25 where they hit 4 of 30.
#
# So a game's three-leg tickets are built inside its report, once the report's
# picks are known (engine/gamereport.finish), from those picks and no other
# leg: the same leg (its chance with the league's learned correction, the 60%
# floor, the -250 cap, the injury report, the clash rules, the two sides),
# only now the report's picks first. A report whose picks make fewer than two
# tickets fills them from the game's other priced props (THREELEG1), each saying
# so, and a game no report rebuilt posts none (`report_only`). The scorer pairs are the touchdown
# research's own and are built with the board; `report_only` only puts the ones a game posted last
# build first (ZQ, below).
#: What a game's entry says its three-leg legs are (`from_report`).
LEGS_FROM_REPORT = "report"
#: Why a game no report rebuilt posts no three-leg ticket (`report_only`).
NO_REPORT_NOTE = "the parlays use only a game report's own picks, and this game's report did not build"
#: The legs of the board this process last read (`_board_legs`): read once a build, not once a game.
_BOARD_LEGS: dict = {}


# --- a posted ticket stays until a leg breaks (ZQ) ----------------------------------------------
# Ethan, 2026-11-20, on How our reports did rows reading "Parlays 0 of 28" and
# "1 of 42": "why do we have 30 parlays being made per game?? There should only
# be 3 parlays made per game". Each build chose a game's tickets afresh, and a
# line moving a point reordered them: the board posted another set, the journal
# kept every one, and a reader who bet Thursday's tickets found others on
# Saturday. The tickets a game posted last build are tried first (`choose`
# ``keep``) and posted again while each is still one this build would make;
# only a place one leaves is filled afresh. The report stage reads them from
# the file engine/reportkeep writes at the end of every report stage (each game
# still to play, as the board posted it), before any report is written.
#: Where the report stage puts each game's tickets as the last build posted
#: them (`posted_from`): an underscore key, the build's own working state, which
#: engine/gate.publish never writes.
POSTED_KEY = "_gp_posted"
#: Every scorer pair each game could post this build (`build`), for
#: `report_only` to choose again with the posted ones first: working state too.
SCORER_PAIRS_KEY = "_gp_scorer_pairs"
#: The kinds a game posts and the lists its entry holds each in (a size on
#: paper keeps its own list).
POSTED_LISTS = {"threes": ("threes", "paper_threes"), "twos": ("twos",), "scorers": ("scorers",)}


def posted_from(kept_file) -> dict:
    """{game key (reportlog.game_key): {kind: [identity, ...]}}: each game still
    to play as the last build posted its tickets, in order, read from the file
    engine/reportkeep keeps. {} with no file; never raises."""
    try:
        from .reportlog import read
        games = read(kept_file).get("games")
    except Exception:                                        # noqa: BLE001
        return {}
    out: dict = {}
    for k, rec in (games.items() if isinstance(games, dict) else ()):
        gp = rec.get("parlays") if isinstance(rec, dict) else None
        if not isinstance(gp, dict):
            continue
        out[k] = {kind: [ident(t) for name in lists for t in gp.get(name) or []
                         if isinstance(t, dict) and len(t.get("legs") or []) >= 2]
                  for kind, lists in POSTED_LISTS.items()}
        # …and each ticket whole, as it was posted, for the lock (`hold_posted`, step ABB).
        out[k][POSTED_TICKETS] = {kind: [t for t in gp.get(kind) or []
                                         if isinstance(t, dict) and len(t.get("legs") or []) >= 2]
                                  for kind in LOCK_KINDS}
        if gp.get("posted_at"):
            out[k]["posted_at"] = gp["posted_at"]
    return out


def posted_for(board: dict, game: dict) -> dict:
    """The game's tickets as the last build posted them ({kind: [identity]}),
    when the report stage has read them (POSTED_KEY); {} otherwise."""
    from .reportlog import game_key
    posted = (board or {}).get(POSTED_KEY)
    return (posted.get(game_key(game or {})) or {}) if isinstance(posted, dict) else {}


# --- a posted ticket never changes (ABB) ---------------------------------------------------------
#: A POSTED PARLAY STAYS AS IT WAS POSTED (step ABB, 21 November 2026). Ethan, the evening of the 21st,
#: on the 76ers at Bucks report: "the pics are different from earlier that I put in ... You can't keep
#: changing shit ... I put in a bet that is no longer being recorded or shown in the game reports".
#: Since ZQ (20 November) a ticket posted last build was posted again only while it was still one this
#: build would make: a leg the newest read no longer backed, a pick that left the report's card, or a
#: rule changed in the day (three went in on the 21st) and the ticket was replaced, and a line the books
#: moved was posted at the new number. Now a game's tickets, once posted, are posted again every build
#: exactly as they were (their legs, lines, prices and chances as posted), until the game starts; this
#: build's choice only fills a place the game never filled, and never with a ticket that would ride a
#: leg on more than MAX_USES of them or share more than all but one leg with one. Every league. The
#: ticket's book and class are read again each build (`label_tickets`), so a leg no book lists any more
#: still says so. Off without a deploy: ``sudo ./deploy/setenv.sh QB_PARLAY_LOCK off``.
POSTED_TICKETS = "_tickets"
LOCK_KINDS = ("threes", "twos", "scorers")
LOCK_ENV = "QB_PARLAY_LOCK"
#: Each kind's places a game where no rule posts fewer (`places`).
LOCK_PLACES = {"threes": THREE_PER_GAME, "twos": TWO_PER_GAME, "scorers": SCORER_PER_GAME}


def already_posted(mine) -> bool:
    """Whether the last build posted any of the game's tickets (the lock's own record, `posted_from`). A game
    that posted is never held back again (step ACF): its start moving later (a kickoff the scoreboard corrects)
    takes nothing it posted off the board."""
    full = mine.get(POSTED_TICKETS) if isinstance(mine, dict) else None
    return isinstance(full, dict) and any(full.get(k) for k in LOCK_KINDS)


def lock_on() -> bool:
    """The lock's switch (QB_PARLAY_LOCK=off turns it off)."""
    return os.environ.get(LOCK_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def _fits_beside(chosen: list, t: dict, most: int = MAX_USES) -> bool:
    """Whether ``t`` may join ``chosen``: no leg on more than ``most`` tickets, and no more than all but
    one of its legs shared with any one of them (`_choose`'s second pass)."""
    key = lambda l: (str(l.get("player") or ""), str(l.get("market") or ""), str(l.get("side") or "").upper())  # noqa: E731
    legs = {key(l) for l in t.get("legs") or [] if isinstance(l, dict)}
    if len(legs) < 2:
        return False
    for leg in legs:
        if sum(1 for c in chosen for l in c.get("legs") or [] if isinstance(l, dict) and key(l) == leg) >= most:
            return False
    return all(len({key(l) for l in c.get("legs") or [] if isinstance(l, dict)} & legs) <= len(legs) - 1
               for c in chosen)


def hold_posted(x: dict, mine: dict, sport: str = "") -> int:
    """THE LOCK on one game's entry: each kind's tickets as the game posted them, in their order, then
    this build's choice only in a place never filled (`_fits_beside`). Returns the tickets held. A game
    with nothing posted, or the lock off, is left as built. Never raises.

    Where a league caps a leg across a game's lists (`game_cap_on`, step ABG), a place is filled, and a
    list the game never posted is kept, only with tickets whose legs ride fewer than GAME_CAP_USES of the
    game's tickets so far, the posted ones counted first (a posted ticket itself always stands)."""
    if not lock_on() or not isinstance(x, dict) or not isinstance(mine, dict):
        return 0
    full = mine.get(POSTED_TICKETS)
    # A GAME WITH NOTHING POSTED YET HAS NOTHING TO HOLD (29 December 2026). The kept file has a record of every game
    # that waited, its lists empty, and on a game's first posting this read them as lists it "never posted": every ticket
    # past the cap was thrown out again, though the chooser had taken it for a place nothing else filled. 83 of the 261
    # NBA games since 16 November that make three three-leg parlays posted short of a two-leg one that way, 29 of a
    # three-leg one; that evening's first three games had three, two and one two-leg ones. Where the owner said "there
    # should always be 3".
    if not isinstance(full, dict) or not already_posted(mine):
        return 0
    held = 0
    try:
        import copy as _copy
        capped = game_cap_on(sport)
        posted_of = lambda k: [t for t in full.get(k) or [] if isinstance(t, dict) and len(t.get("legs") or []) >= 2]  # noqa: E731
        counts = game_uses(*(posted_of(k) for k in GAME_CAP_LISTS)) if capped else {}

        def admit(kind: str, t: dict, most: int = MAX_USES, over: int = 0) -> bool:
            # Under the cap (step ABG): every leg on fewer than GAME_CAP_USES of the game's tickets so far (``most``,
            # ``over``: as `choose` takes them).
            if not capped or kind not in GAME_CAP_LISTS:
                return True
            keys = {_cap_key(l) for l in t.get("legs") or [] if isinstance(l, dict)}
            if any(counts.get(k, 0) >= GAME_CAP_USES + most - MAX_USES + over for k in keys):
                return False
            for k in keys:
                counts[k] = counts.get(k, 0) + 1
            return True
        # A place still empty takes a ticket whose leg rides one more of them (ALWAYS THREE, LAST_USES), then one past
        # the cap (PAST_CAP).
        steps = (((MAX_USES, 0), (LAST_USES, 0)) + tuple((LAST_USES, o) for o in PAST_CAP if capped)) \
            if always_three_on() else ((MAX_USES, 0),)
        for kind in LOCK_KINDS:
            was = posted_of(kind)
            if not was:
                if capped and kind in GAME_CAP_LISTS and x.get(kind):
                    # A list the game never posted, built fresh beside the posted ones: under the cap too, in the same steps.
                    fresh, take = [t for t in x.get(kind) or [] if isinstance(t, dict)], set()
                    for most, over in steps:
                        for i, t in enumerate(fresh):
                            if i not in take and len(take) < places(kind, sport) and admit(kind, t, most, over):
                                take.add(i)
                    x[kind] = [t for i, t in enumerate(fresh) if i in take]
                continue
            out = [_copy.deepcopy(t) for t in was]
            ids = {ident(t) for t in out}
            # A game's three-leg touchdown parlays have places of their own beside its pairs (TD3_PER_GAME).
            full_up = lambda three: (sum(is_td3(o) for o in out) >= TD3_PER_GAME if three else      # noqa: E731
                                     sum(kind != "scorers" or not is_td3(o) for o in out)
                                     >= (places(kind, sport) or len(was)))
            for most, over in steps:
                for t in x.get(kind) or []:
                    if full_up(kind == "scorers" and is_td3(t)):
                        continue
                    if isinstance(t, dict) and ident(t) not in ids and _fits_beside(
                            out if kind != "scorers" else [o for o in out if is_td3(o) == is_td3(t)], t, most) \
                            and admit(kind, t, most, over):
                        out.append(t)
                        ids.add(ident(t))
            x[kind] = sorted(out, key=is_td3) if kind == "scorers" else out
            held += len(was)
            # A game whose places are full says nothing about being short.
            if full_up(False):
                x.pop(f"{kind}_note", None)
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ a game's posted parlays not held ({type(exc).__name__}: {exc})")
    return held


# --- a game's parlays post once, late, when the news is in (ABD) -------------------------------
#: THE PARLAYS POST LATE, THEN NEVER CHANGE (step ABD, 21 November 2026). Ethan, the same evening: "Clearly
#: the parlays posted the latest are doing the best ... I just want whatever parlays are on the record page
#: doing good. We are reporting we are doing good on all the game reports yet I'm not doing good when I put
#: the pick in." On the public record of every finished game since 16 November, the set each report carried
#: at the start (the latest) against the versions it posted earlier and replaced:
#:     three-leg   latest 41 of 113 (36%)   earlier 89 of 343 (26%)   (NBA 23% and 15%, CFB 58% and 30%)
#:     two-leg     latest 47 of 88 (53%)    earlier 45 of 90 (50%)
#:     pairs       latest 14 of 79 (18%)    earlier 4 of 55 (7%)
#: and their legs about ten points apart (NBA 67% and 57%, college 83% and 66%): the latest set knew the
#: day's injury news, lineups and line moves. The record counted the latest; a member who bet in the
#: morning bet an earlier one. Now a game's parlays stay off the board until POST_LEAD before its start
#: (the NFL's just after its inactives, 90 minutes out), are built then from the newest numbers, post once,
#: and never change after (`hold_posted`); the report says when they post. So what a member bets is the
#: latest set and the one the Record counts. A start that cannot be read posts as built, as before.
#: Off without a deploy: ``sudo ./deploy/setenv.sh QB_PARLAY_POST_LATE off``.
POST_LEAD_MIN = {"nfl": 75}
POST_LEAD_DEFAULT = 90
#: THE NFL'S POST WAITS FOR ITS INACTIVES (step ACB, 22 November 2026). The lists come out 90 minutes before
#: kickoff and ESPN's board files them a club at a time: on the Sunday, a club's first inactive 1 to 14 minutes
#: after 11:30 AM ET, its last up to 21 minutes after, Carolina's none by noon; and the board we read is up to ten
#: minutes old. A post at 75 minutes saw few clubs' lists. So an NFL game posts at its POST_LEAD only once both
#: clubs' lists are on the board (``INACTIVES_IN_KEY``, written by the NFL build), else the first build after they
#: are, else at POST_DEADLINE_MIN before its start. A board that does not say (another league, or a build that
#: could not read ESPN's board) posts at its POST_LEAD as before.
#: COLLEGE'S POST WAITS FOR ITS GAME-DAY AVAILABILITY REPORTS (step ADF, decision 20). The four conferences' schools
#: post a last report on game day, the Big Ten's and the ACC's two hours before kickoff, the SEC's and the Big 12's
#: 90 minutes before, which is when college's games post. So a college game between two schools that file
#: (``AVAILABILITY_DUE_KEY``, written by the college build from the schools' own filings) posts at its POST_LEAD
#: only once both schools' game-day reports are in (``AVAILABILITY_IN_KEY``), else the first build after they
#: are, else at POST_DEADLINE_MIN; a game whose schools file nothing posts at its POST_LEAD as before.
POST_WAIT_SPORTS = ("nfl", "cfb")
#: The leagues whose wait is for inactives (the SGPX tickets' words).
INACTIVES_SPORTS = ("nfl",)
POST_DEADLINE_MIN = 50
INACTIVES_IN_KEY = "inactives_in"
AVAILABILITY_IN_KEY = "availability_in"
AVAILABILITY_DUE_KEY = "availability_due"
#: Each waiting league's list of whose word is in, and, where only some teams owe it, the list of those that do.
READY_KEYS = {"nfl": INACTIVES_IN_KEY, "cfb": AVAILABILITY_IN_KEY}
DUE_KEYS = {"cfb": AVAILABILITY_DUE_KEY}
#: What each waiting league waits for, in the reader's words.
WAIT_WORDS = {"nfl": "both teams' inactives are in",
              "cfb": "both schools' game-day availability reports are in"}


def inactives_ready(board, g, sport) -> bool | None:
    """True when both of the game's teams' word is in (the NFL: both clubs' inactives on ESPN's board; college:
    both schools' game-day availability reports), False when the board says it is not yet, None when it does not
    say or the game owes no wait (post as before)."""
    sp = str(sport or "").lower()
    if sp not in POST_WAIT_SPORTS or not isinstance(board, dict) or not isinstance(g, dict):
        return None
    ins = board.get(READY_KEYS[sp])
    if not isinstance(ins, list):
        return None
    teams = {g.get("home"), g.get("away")}
    if sp in DUE_KEYS:
        due = board.get(DUE_KEYS[sp])
        teams &= set(due) if isinstance(due, list) else set()
        if not teams:
            return None
    return teams <= set(ins)


def wait_words(sport: str) -> str:
    return WAIT_WORDS.get(str(sport or "").lower(), WAIT_WORDS["nfl"])


def post_due(start, sport: str, now, ready=None) -> tuple:
    """(due, post_at, waiting): whether a game starting at ``start`` posts now, the time it posts (its POST_LEAD,
    or, waiting on its inactives, its POST_DEADLINE_MIN), and whether it is waiting on them."""
    lead = post_lead(sport)
    at = start - dt.timedelta(minutes=lead)
    deadline = start - dt.timedelta(minutes=POST_DEADLINE_MIN)
    wait = str(sport or "").lower() in POST_WAIT_SPORTS and ready is False
    if now >= at and (not wait or now >= deadline):
        return True, at, False
    return False, (deadline if wait and now >= at else at), bool(wait and now >= at)
POST_LATE_ENV = "QB_PARLAY_POST_LATE"
#: Every list a game's tickets sit in.
POST_LISTS = ("threes", "twos", "scorers", "paper_threes", "paper_twos")


def post_late_on() -> bool:
    """The post time's switch (QB_PARLAY_POST_LATE=off posts each game's parlays as they are built)."""
    return os.environ.get(POST_LATE_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def game_start(x: dict):
    """A game's start as an aware UTC datetime, from its ``kickoff`` (an ISO time, or the NFL board's bare
    Eastern "20:15" beside its ``date``); None when it cannot be read."""
    k = str((x or {}).get("kickoff") or "").strip()
    if not k:
        return None
    try:
        if "T" in k:
            t = dt.datetime.fromisoformat(k.replace("Z", "+00:00"))
            return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc)
        m = re.match(r"^(\d{1,2}):(\d{2})$", k)
        day = dt.date.fromisoformat(str((x or {}).get("date") or "")[:10])
        if not m:
            return None
        from zoneinfo import ZoneInfo
        local = dt.datetime(day.year, day.month, day.day, int(m.group(1)), int(m.group(2)),
                            tzinfo=ZoneInfo("America/New_York"))
        return local.astimezone(dt.timezone.utc)
    except (TypeError, ValueError, KeyError):
        return None


def post_lead(sport: str) -> int:
    """Minutes before its start a game's parlays post (POST_LEAD_MIN)."""
    return int(POST_LEAD_MIN.get(str(sport or "").lower(), POST_LEAD_DEFAULT))


def _et_clock(t) -> str:
    try:
        from zoneinfo import ZoneInfo
        e = t.astimezone(ZoneInfo("America/New_York"))
    except Exception:                                        # noqa: BLE001
        return ""
    return f"{e.strftime('%a')} {(e.hour % 12) or 12}:{e.minute:02d} {'PM' if e.hour >= 12 else 'AM'} ET"


#: THE HELD GAMES' LEGS, SET ASIDE FOR THE DAY'S SGPX (engine/sgpx, step ACM): {"AWAY@HOME": {list: tickets}}
#: as each held game built them, before its lists are emptied. A day ticket posts with the day's first kickoff
#: window, before a later game posts its own, so it reads these. Working state: an underscore key, which the
#: gate never publishes (gate.publish).
HELD_KEY = "_sgpx_held"


def hold_until_post(x: dict, sport: str, now=None, ready=None, stash: dict | None = None) -> str | None:
    """A game still more than its POST_LEAD from its start posts no parlay yet: every list emptied, and when
    they post said (``post_at``, ``post_note``). Returns ``post_at`` when held, None when it posts. Never
    raises: a game whose start cannot be read posts as built. ``stash`` (the board's HELD_KEY) keeps the lists
    of a game it holds, as built, the first time they are there."""
    if not post_late_on() or not isinstance(x, dict) or x.get("kept") or x.get("posted_before"):
        return None
    start = game_start(x)
    if start is None:
        return None
    now = now or dt.datetime.now(dt.timezone.utc)
    lead = post_lead(sport)
    due, at, waiting = post_due(start, sport, now, ready)
    if due:
        x.pop("post_at", None)
        x.pop("post_note", None)
        return None
    if stash is not None and not stash.get(game_label(x)):
        built = {k: list(x[k]) for k in POST_LISTS if x.get(k)}
        if built:
            stash[game_label(x)] = built
    for k in POST_LISTS:
        if x.get(k):
            x[k] = []
    x["post_at"] = at.strftime("%Y-%m-%dT%H:%M:%SZ")
    words = _et_clock(at)
    if waiting:
        # Both clubs' inactives not yet on the board (step ACB), or both schools' game-day reports (step ADF).
        x["post_note"] = (f"This game's parlays post once {wait_words(sport)}, "
                          f"{('at ' + words) if words else 'before it starts'} at the latest, built then from the "
                          f"newest injury news, lineups and lines; once posted they never change, and they are the "
                          f"ones the Record counts")
    else:
        x["post_note"] = (f"This game's parlays post {('at ' + words) if words else 'before it starts'}, about "
                          f"{lead} minutes before the start, built then from the newest injury news, lineups and "
                          f"lines; once posted they never change, and they are the ones the Record counts")
    x["threes_note"] = x["post_note"]
    for k in ("twos_note", "scorers_note", "posted_kept", "posted_replaced"):
        x.pop(k, None)
    return x["post_at"]


def _turnover(x: dict, mine: dict) -> tuple[int, int]:
    """(posted again, replaced): how many of the tickets the game posted last
    build it posts again now, by identity, and how many it no longer posts."""
    kept = gone = 0
    for kind, lists in POSTED_LISTS.items():
        now = {ident(t) for name in lists for t in x.get(name) or [] if isinstance(t, dict)}
        for k in mine.get(kind) or []:
            if tuple(tuple(v) for v in k) in now:
                kept += 1
            else:
                gone += 1
    return kept, gone


def _pick_key(b: dict) -> tuple:
    """A pick or a leg as one bet: who, the market, the side, the line."""
    from .gameresults import norm
    side = str((b or {}).get("side") or "").upper()
    side = {"YES": "OVER", "Y": "OVER", "NO": "UNDER", "N": "UNDER"}.get(side, side)
    line = (b or {}).get("line")
    try:
        line = None if line in (None, "") else round(float(line), 2)
    except (TypeError, ValueError):
        line = None
    return (norm(str((b or {}).get("player") or "")), str((b or {}).get("market") or "").lower(), side, line)


def _player_pick(b) -> bool:
    """A report's pick on a player's line (engine/reportbets.bets_of): not a game bet, which a report's
    item flags ``game: True`` and its listed row ``kind: "game"``. A row lifted onto the board carries its
    game's label under ``game`` ("WAS@NYG", reportbets.attach): a label is no flag, and read as one it
    dropped every pick of the report."""
    return (isinstance(b, dict) and bool(b.get("market")) and b.get("game") is not True
            and b.get("kind") != "game")


def _board_legs(board: dict, sport: str, now=None, floor: float = FILL_LEG_FLOOR) -> list[dict]:
    """Every leg the board offers down to ``floor`` (FILL_LEG_FLOOR: `legs_for`,
    `enrich`), read once a build and shared by its reports: the same rows, so
    the same legs. A report's tickets that clear THREE_FLOOR take the ones at
    LEG_FLOOR. At floor 0 (`_picks_priced`, the heartbeat's count of a short
    game's picks) every priced leg at its corrected chance."""
    recs = board.get("recommendations")
    key = (id(board), id(recs), len(recs or []), sport, floor)
    got = _BOARD_LEGS.get(floor)
    if not got or got.get("key") != key:
        legs = legs_for(board, sport, now, floor=floor)
        got = _BOARD_LEGS[floor] = {"key": key, "legs": enrich(legs, board) if floor else legs}
    return got["legs"]


def _picks_priced(board: dict, sport: str, game: dict, want: set, now=None) -> int:
    """How many of a report's picks (`_pick_key`s) the board prices as legs at
    any chance, before the fill's floor: the heartbeat's word on a game short
    of picks (PARLAYWIN1), priced but under 50% once corrected (engine/legfit),
    or not priced at all. Never raises."""
    try:
        return len(want & {_pick_key(l) for l in _board_legs(board, sport, now, floor=0.0)
                           if _game_of(l, [game])})
    except Exception:                                        # noqa: BLE001
        return 0


#: What became of a report's player pick as a parlay leg (`_picks_census`).
PICK_FATES = ("read", "td_apart", "strong", "fill", "low", "unlisted", "no_parlay", "benched", "not_winning", "weather",
              "our_rule",
              "other_line",
              "matchup_only",
              "scorer_only",
              "refused_out", "refused_unreliable", "refused_book", "refused_price", "refused_edge", "refused",
              PROPS_WAIT, "absent")


def _refused_why(rows: list) -> str:
    """Why no leg source will use the rows that hold a pick, as a fate: the
    player is ruled out (``refused_out``), a real book prices it but our
    calibration does not trust our number for its market
    (``refused_unreliable``: the Most Likely board's "not bettable",
    calibrate.is_reliable, a read on who hits rather than a bet), no real book
    prices it (``refused_book``: a proxy, no market, no price), its price is
    past the cap or the long-price limit (``refused_price``:
    likely.HEAVIEST_PRICE, stakeplan.priced_out), or its number is one the
    Edge path refuses (``refused_edge``: `credible_row`); ``refused`` for
    anything else.

    NOT BETTABLE IS NOT "NO BOOK" (20 November 2026): the NFL's 19 picks
    counted refused_book were all Most Likely rows a real book prices on
    markets whose calibration ran off its range (`_book_gap` said so).

    A ROW WITH A REAL PRICE SPEAKS FIRST (20 November 2026). A pick is held by
    every list that carries it (Most Likely, the pool, the priced props), and
    the first cut said "no real book" when any one of those rows was a
    projection with no market or the proxy stand-in, ahead of the reason its
    priced row was turned down: the NFL's census read 16 of 42 picks
    refused_book. "No real book" now means none of its rows has a real price;
    a ruled-out player is said first whatever the rows."""
    from .likely import HEAVIEST_PRICE
    from .stakeplan import priced_out
    why, priced = set(), False
    for r in rows or []:
        if str(r.get("injury_status") or "").strip().upper() in _OUT:
            why.add("out")
            continue
        try:
            odds = int(float(r.get("odds")))
        except (TypeError, ValueError):
            odds = None
        if (odds is None or r.get("has_market") is False
                or str(r.get("book") or "").strip().lower() in ("", "proxy")):
            continue                                     # says nothing of a priced row's reason
        priced = True
        if r.get("bettable") is False:
            why.add("unreliable")
        elif odds < HEAVIEST_PRICE or priced_out("edge", odds):
            why.add("price")
        elif not credible_row(r):
            why.add("edge")
    if rows and not priced:
        why.add("book")
    return next((f"refused_{w}" for w in ("out", "unreliable", "book", "price", "edge") if w in why), "refused")


def _book_gap(row: dict) -> str:
    """What a row lacks for a real price (`_refused_why`'s ``refused_book``),
    first by this order: the proxy stand-in, no book, no market behind the
    number, a book that cannot be bet, no price."""
    book = str(row.get("book") or "").strip().lower()
    if book == "proxy":
        return "proxy"
    if not book:
        return "no_book"
    if row.get("has_market") is False:
        return "no_market"
    if row.get("bettable") is False:
        return "not_bettable"
    try:
        int(float(row.get("odds")))
    except (TypeError, ValueError):
        return "no_odds"
    return "other"


def _picks_census(board: dict, sport: str, game: dict, picks: list, now=None,
                  book_why: dict | None = None, each: dict | None = None) -> dict:
    """What became of each of a report's player picks as a parlay leg, as counts
    (PICKLEGS1, 2026-11-19: three Sunday games' reports carried 12 picks and the
    board priced 3 of them as legs, and nothing said what the other nine were).
    No pick rides here; the heartbeat adds a league's up (launch._board_counts):

      read          a read, not a bet (gamereport.READ_ONLY: a market we can
                    rank but not price), which no ticket takes (ZT);
      td_apart      in football, a touchdown scorer: it rides the touchdown
                    pairs and no stat ticket (SCORERS_APART, step AAH);
      strong        a leg at LEG_FLOOR or better, what a ticket is made of;
      fill          a leg the fill may take (FILL_LEG_FLOOR up to LEG_FLOOR);
      low           priced as a leg, under FILL_LEG_FLOOR once corrected (legfit);
      unlisted      a leg at a number no book lists now (a pick carried at its
                    posted number, `mark_unlisted`): only a ticket already
                    posted keeps it (step AAE);
      no_parlay     a market no parlay carries (tackles, sacks, kicking);
      benched       a market benched from stakes (stakeplan.MARKET_BENCH);
      not_winning   a market that rides while it wins whose reports have fallen
                    behind (WINNING_LEGS, `winning_rides`);
      weather       a passing or receiving over in harsh weather (`harsh_over`);
      our_rule      a pick their rules keep off parlays (`off_parlays`, v3.1: a
                    quarterback's scramble-dependent rushing over or his
                    rush-attempt under, a backup back's yardage, a pass
                    catcher behind an unrated new quarterback; since
                    step AAQ a quarterback's pass-attempt over);
      argued        our own Edge pick bets against it, or it is one of the
                    matchup shelf's (`argued_legs`);
      not_backed    an NBA bet the box scores do not back at its price
                    (engine/nba/secondlook);
      last_week     an over on a first-choice player of a club already in the
                    playoffs, in its last game (engine/stakes);
      other_line    the board's legs carry the player's market and side at
                    another number only;
      matchup_only  a matchup pick's own row and no leg source's
                    (board["matchup_picks"]);
      scorer_only   a scorer the touchdown field prices and no leg source does;
      refused…      a row a leg source holds and will not use, by why
                    (`_refused_why`): ruled out, a market our calibration
                    does not trust, no real book, past the price cap, a
                    number the Edge path refuses, or anything else;
      props_not_bought  no real book because the game's props are not bought
                    yet (fewer than PROPS_BOUGHT_MIN priced, the builder's own
                    rule): Monday night's on a Friday, which says nothing of
                    the pick (20 November 2026: the NFL read 19 of 47 picks
                    "no real book" with Monday's game still to buy);
      absent        on none of the board's lists by this number.

    ``book_why``, when given, counts each ``refused_book`` pick by the list
    that held it and what its row lacked (`_book_gap`), "recommendations:
    no_market" and the like: the NFL read 19 of 47 picks refused_book with
    its games' props bought (20 November 2026), and the count said no more.

    ``each``, when given, takes every pick's own answer beside the counts (`_pick_key`: ``fate``, its leg's corrected
    chance ``p`` where it is one, and ``how``, what the rule that kept it off read): what the report says of the bets
    its parlays left off (engine/leftoff).

    {} when the report has no player pick. Never raises."""
    try:
        from .parlays import parlay_market
        from .potd import POOL_KEY
        from .stakeplan import market_benched
        plan = stake_plan()
        winning = winning_book() if str(sport or "").lower() in WINNING_LEGS else {}
        want = {_pick_key(b) for b in picks or [] if _player_pick(b)}
        want.discard(("", "", "", None))
        reads = {_pick_key(b) for b in picks or [] if _player_pick(b) and b.get("read_only")}
        if not want:
            return {}
        legs, off = {}, set()
        for l in _board_legs(board, sport, now, floor=0.0):
            if _game_of(l, [game]):
                k = _pick_key(l)
                legs[k] = max(float(l.get("p") or 0), legs.get(k, 0.0))
                if l.get("_unlisted"):
                    off.add(k)
        loose = {k[:3] for k in legs}

        def keys(rows):
            return {_pick_key(r) for r in rows or [] if isinstance(r, dict)}
        held: dict = {}
        first_list: dict = {}
        for lst in ("most_likely", POOL_KEY, "recommendations"):
            for r in board.get(lst) or []:
                if isinstance(r, dict) and _pick_key(r) in want:
                    held.setdefault(_pick_key(r), []).append(r)
                    first_list.setdefault(_pick_key(r), (lst, r))
        matchup = set()
        for g in board.get("matchup_picks") or []:
            if isinstance(g, dict):
                matchup |= keys(g.get("td")) | keys(g.get("props"))
        field = {k[:2] for k in keys(board.get("td_field")) | keys(board.get("longshot_watch"))}
        unbought = _priced_counts(board, [game]).get(game_label(game), 0) < PROPS_BOUGHT_MIN
        # The picks their rules keep off parlays (`off_parlays`), read off the
        # rows that hold them (a pick row carries its position and its
        # quarterback card; the leg lists never made it a leg).
        scan = reads_by_player(board)
        lead, scrambles = _lead_carry(scan), scramble_rates(board)
        ruled: dict = {}
        for k, rows in held.items():
            for r in rows:
                rule = off_parlays(sport, dict(r, **({"_qb_unrated": True}
                                                     if (r.get("qb_card") or {}).get("unrated") else {})),
                                   scan, lead, scrambles)
                if rule:
                    ruled.setdefault(k, rule)
        # …and the ones our own board argues with, or the league's second look does not back, off the same rows.
        argued, look = argued_legs(board), second_look(board, sport)
        hushed = {k: why for k, rows in held.items() if argued
                  for why in [next((w for w in (argued_leg(r, argued) for r in rows) if w), "")] if why}
        unbacked = {k for k, rows in held.items() if look and all(look_refuses(look, r) for r in rows)}
        from . import stakes
        final = stakes.of_board(board) if sport == "nfl" else {}
        resting = {k for k, rows in held.items() if final and any(stakes.no_over(final, r) for r in rows)}
        out: dict = {}
        for k in want:
            how = None
            if k in reads:
                fate = "read"
            elif sport in SCORERS_APART and k[1] in _TD:
                fate = "td_apart"
            elif k in legs:
                fate = ("unlisted" if k in off else "strong" if legs[k] >= LEG_FLOOR
                        else "fill" if legs[k] >= FILL_LEG_FLOOR else "low")
            elif not parlay_market(k[1]):
                fate = "no_parlay"
            elif (bench := market_benched(sport, k[1], plan)):
                fate, how = "benched", bench
            elif not winning_rides(sport, {"market": k[1], "side": k[2]}, winning):
                fate = "not_winning"
            elif (harsh := harsh_over(sport, {"market": k[1], "side": k[2]}, (game or {}).get("weather"))):
                fate, how = "weather", harsh
            elif k in ruled:
                fate, how = "our_rule", ruled[k]
            elif k in hushed:
                fate, how = "argued", hushed[k]
            elif k in unbacked:
                fate = "not_backed"
            elif k in resting:
                fate = "last_week"
            elif k[:3] in loose:
                fate = "other_line"
            elif k in held:
                fate = _refused_why(held[k])
                if fate == "refused_book" and unbought:
                    fate = PROPS_WAIT
                if fate == "refused_book" and book_why is not None:
                    lst, row = first_list[k]
                    label = f"{'pool' if lst == POOL_KEY else lst}:{_book_gap(row)}"
                    book_why[label] = book_why.get(label, 0) + 1
            elif k in matchup:
                fate = "matchup_only"
            elif k[:2] in field:
                fate = "scorer_only"
            else:
                fate = "absent"
            out[fate] = out.get(fate, 0) + 1
            if each is not None:
                each[k] = {"fate": fate, "p": legs.get(k), "how": how}
        return out
    except Exception:                                        # noqa: BLE001
        return {}


def _report_note(n_ok: int, n_picks: int, made: dict) -> str:
    """Why a game's report made fewer than THREE_MIN three-leg tickets (TWO_MIN
    two-leg ones, ``made`` from `tickets_of` ``size=2``), after "No three-leg
    parlay:" when it made none: its own picks (``n_ok`` of ``n_picks`` clearing
    REPORT_LEG_FLOOR) and every other prop of the game's the fill could try
    (`tickets_of`) were too few, or none of them fit together."""
    size = int(made.get("size") or 3)
    spec = _size_spec(size, str(made.get("sport") or ""))
    n, wider = len(made[spec["key"]]), int(made.get("wider", n_ok))
    more = max(0, wider - n_ok)
    head = f"{n} of {spec['min']}: " if n else ""
    picks = "it has no pick on a player's line" if not n_picks else \
        (f"{n_ok} of its {n_picks} pick{'' if n_picks == 1 else 's'} {'is' if 1 in (n_ok, n_picks) else 'are'} "
         f"at {REPORT_LEG_FLOOR:.0%} or better")
    # What else the fill could add: the report's own picks under its legs' floor (when that is over the fill's), and
    # the board's other props (RPCOVER1: a report's picks from the fill's floor are its legs).
    adds = ([f"the report's other picks at {FILL_LEG_FLOOR:.0%} or better"] if REPORT_LEG_FLOOR > FILL_LEG_FLOOR
            else []) + [f"the board's other props at {FILL_OTHER_FLOOR:.0%} or better"]
    whose = (f"this report's picks ({picks})"
             + (f" and the {more} more the game could add ({', '.join(adds)})" if more else ""))
    if wider < size:
        got = f"only {wider} leg{'' if wider == 1 else 's'}" if wider else "none"
        return head + f"a {spec['kind']} parlay takes {spec['count']} legs, and {whose} make {got}"
    return (head + f"{whose} make no {'other ' if n else ''}{spec['kind']} ticket without a conflict "
            f"that reaches {spec['long'] * 100:g}% by our numbers{_uses_words(made)}")


def _unbacked_note(fates: dict) -> str:
    """What a short game's note adds when the league's second look (engine/secondlooks) kept picks of its report off:
    how many, and why. "" when it kept none."""
    n = int((fates or {}).get("not_backed") or 0)
    return "" if not n else (f"; {n} more pick{'' if n == 1 else 's'} of this game {'is' if n == 1 else 'are'} kept off "
                             f"parlays, because the box scores do not back {'it' if n == 1 else 'them'} at the price")


def from_report(board: dict, sport: str, game: dict, picks: list, now=None, deep=None) -> dict | None:
    """Rebuild one game's three-leg tickets on the board from its report's own
    picks (``picks``: engine/reportbets.bets_of, what the report shows), in
    place, and return the game's entry; None where the board has none. A
    started game's kept entry (engine/reportkeep) is left as it was.

    THE REPORT'S PICKS FIRST, THREE TICKETS A GAME (THREELEG1, 2026-11-19;
    ZR, 2026-11-20). The tickets are the report's picks (GPLEGS1); where they
    make fewer than THREE_MIN, the game's other priced props fill the rest
    (`tickets_of` ``extra``), each such ticket naming the legs the report did
    not pick: one other prop a ticket beside two of the report's picks; where
    the report has too few picks a parlay can use, the Most Likely board's
    picks for the game in their place (`board_pick`, BOARDFILL1); and last the
    game's best props, around whatever picks it has. ``deep``: the `_pick_key`s of the picks only a deeper card's
    fifth or sixth seat gave the report; a ticket of the report's picks riding one says so (`mark_deep`)."""
    sp = str(sport or "").lower()
    if sp not in SPORTS or not isinstance(board.get("game_parlays"), dict):
        return None
    x = for_game(board, (game or {}).get("home"), (game or {}).get("away"))
    if x is None or x.get("kept"):
        return x
    want = {_pick_key(b) for b in picks or [] if _player_pick(b)}
    want.discard(("", "", "", None))
    # The game's priced props down to FILL_LEG_FLOOR (THREELEG2): its picks at
    # REPORT_LEG_FLOOR make the tickets that clear THREE_FLOOR; the rest only fill.
    mine = [l for l in _board_legs(board, sp, now) if _game_of(l, [game])]
    legs = [l for l in mine if _pick_key(l) in want and float(l.get("p") or 0) >= REPORT_LEG_FLOOR]
    picked = {_leg_id(l) for l in mine if _pick_key(l) in want}
    strong = {_leg_id(l) for l in legs}
    # THE FILL TAKES THE REPORT'S OWN PICKS FIRST, AND ANOTHER PROP ONLY AT
    # FILL_OTHER_FLOOR, ONE A TICKET AT MOST (PARLAYWIN1, 2026-11-19). A pick
    # under LEG_FLOOR is still the report's (the NBA's and NHL's Most Likely
    # picks priced at 45-60% hit 63% and 61% on the record, above what we said);
    # a prop the report never picked hit 62% as a leg against 75% for its picks
    # (step WH), so it rides only beside two of the report's (`tickets_of`).
    extra = [l for l in mine if _leg_id(l) not in strong
             and (_leg_id(l) in picked or float(l.get("p") or 0) >= FILL_OTHER_FLOOR)]
    # …and what is under that floor only for a game still short after every fill (ALWAYS THREE, LAST_USES).
    seen = strong | {_leg_id(l) for l in extra}
    last = [l for l in mine if _leg_id(l) not in seen]
    # The tickets it posted last build first, each while it is still one of these (ZQ, `choose`).
    books = book_ranker(quote_index(board), carried_picks(board), sp)
    from .parlayplan import on
    wide, kept = on("likeliest"), posted_for(board, game)
    made = tickets_of(sp, game, legs, extra=extra, picks=picked, posted=kept, books=books, full=wide,
                      last=last)
    # THE TWO-LEG TICKETS (TWO_SPORTS): from the same picks and props, to their own bars, the posted ones first.
    made2 = tickets_of(sp, game, legs, extra=extra, picks=picked, posted=kept, size=2, books=books, full=wide, last=last,
                       prior_uses=_cap_prior(board, game, sp, made["threes"])) if sp in TWO_SPORTS else None
    if wide:
        likeliest_first(sp, game, made, made2, legs + extra + last, picked, kept, books)
    if _nba_wider.on(sp):                                                         # NBA WIDER HOOK 2 of 2 (engine/nba/wider)
        _nba_wider.choose_wider(board, sp, game, made, made2, mine, kept, books)
    chosen, n_threes, n_pool = made["threes"], made["threes_fit"], made["pool"]
    mark_deep(chosen, deep)
    x["threes"] = chosen
    x.pop("paper_threes", None)
    x.pop("threes_paper", None)
    x.update(legs_read=n_pool, threes_considered=n_threes, legs_from=LEGS_FROM_REPORT, report_picks=len(want),
             legs_wider=int(made.get("wider") or 0),
             # The report's own picks among them: a ticket takes two at least (the heartbeat's "few_picks").
             legs_own=int(made.get("wider_own") or 0))
    want_threes = places("threes", sp)
    if len(chosen) < want_threes and int(made.get("wider_own") or 0) < 2:
        # …and how many of its picks the board prices at any chance (`_picks_priced`).
        x["picks_priced"] = _picks_priced(board, sp, game, want, now)
    else:
        x.pop("picks_priced", None)
    # What became of each of its picks as a leg, as counts (`_picks_census`),
    # and of those no real book prices, which list held each and what it lacked.
    book_why: dict = {}
    fates = _picks_census(board, sp, game, picks, now, book_why=book_why)
    if fates:
        x["pick_fates"] = fates
    else:
        x.pop("pick_fates", None)
    if book_why:
        x["pick_book_why"] = book_why
    else:
        x.pop("pick_book_why", None)
    # What a game short of its three had to fill from (`tickets_of`): counts, no leg.
    for k in ("fill_fit", "fill_clear"):
        if made.get(k) is None:
            x.pop(k, None)
        else:
            x[k] = int(made[k])
    x.pop("rebuild_error", None)
    if made["filled"]:
        x["threes_filled"] = made["filled"]
    else:
        x.pop("threes_filled", None)
    for key, k in (("threes_board_filled", "board_filled"), ("threes_props_filled", "props_filled")):
        if made.get(k):
            x[key] = int(made[k])
        else:
            x.pop(key, None)
    # A game with no prop priced yet keeps the build's word on when they come
    # (THREELEG3, `props_note`), as does one short of its three while its props
    # are still to be bought; a prop priced since, and the game is read again.
    waiting = bool(x.get("no_props")) and (not made.get("wider") or (
        x["no_props"] == PROPS_WAIT and len(chosen) < want_threes))
    if not waiting:
        x.pop("no_props", None)
        x.pop("props_note", None)
    if waiting:
        x["threes_note"] = _wait_note(len(chosen), x.get("props_note") or "", sp)
    elif len(chosen) < want_threes:
        x["threes_note"] = _report_note(n_pool, len(want), made) + _unbacked_note(fates)
        if props_note(sp, game, now)[0] == PROPS_WAIT:
            # Its props bought days ahead (EARLYPROPS1): the books post more as it nears.
            x["threes_note"] += ("; the books post more of this game's props as it nears, and its parlays "
                                 "are read again as they do")
    else:
        x.pop("threes_note", None)
    if sp in TWO_SPORTS:
        # …a game waiting on its props says so once, under its three-leg tickets.
        mark_deep(made2["twos"], deep)
        x["twos"] = made2["twos"]
        if made2["filled"]:
            x["twos_filled"] = made2["filled"]
        else:
            x.pop("twos_filled", None)
        if waiting or len(x["twos"]) >= places("twos", sp):
            x.pop("twos_note", None)
        else:
            # (Said once: under the three-leg note where there is one.)
            x["twos_note"] = _report_note(n_pool, len(want), made2) + ("" if x.get("threes_note") else _unbacked_note(fates))
    # Each ticket's class, and the one book that prices it (`label_tickets`).
    label_tickets(x, sp, quote_index(board), carried_picks(board), board)
    return x


def _cap_prior(board: dict, game: dict, sport: str, threes: list) -> dict | None:
    """What a game's two-leg tickets are chosen around where its league caps a leg across the game's
    lists (step ABG): the three-leg tickets it posted, which the lock holds (`hold_posted`), or else this
    build's. None where the league has no cap."""
    return _uses_before(posted_for(board, game), threes) if game_cap_on(sport) else None


def _uses_before(posted: dict | None, threes: list) -> dict:
    """How many of a game's three-leg tickets each leg rides: the ones it posted where the lock holds them, or else
    ``threes``, this build's."""
    held = (((posted or {}).get(POSTED_TICKETS) or {}).get("threes") or []) if lock_on() else []
    held = [t for t in held if isinstance(t, dict) and len(t.get("legs") or []) >= 2]
    return game_uses(held or threes)


def report_only(board: dict) -> int:
    """After a board's reports: a game no report rebuilt (`from_report`) posts
    no three-leg ticket, since its legs would be no report's picks, and every
    count is read again. A started game's kept entry stands. Returns the games
    cleared.

    And each game's scorer pairs are chosen again with the ones it posted last
    build first (ZQ, `choose`), from every pair it could post this build
    (SCORER_PAIRS_KEY); each game the last build posted for says how many of
    those it posts again and how many it replaced (``posted_kept``,
    ``posted_replaced``: counts for the heartbeat)."""
    gp = (board or {}).get("game_parlays")
    if not isinstance(gp, dict):
        return 0
    n = 0
    posted = board.get(POSTED_KEY) if isinstance(board.get(POSTED_KEY), dict) else {}
    pairs = board.pop(SCORER_PAIRS_KEY, None) or {}
    researched = str(gp.get("sport") or "").lower() in RESEARCH_SPORTS
    twos = str(gp.get("sport") or "").lower() in TWO_SPORTS
    for x in gp.get("games") or []:
        if not isinstance(x, dict) or x.get("kept"):
            continue
        if x.get("legs_from") != LEGS_FROM_REPORT:
            if x.get("threes") or x.get("twos"):
                n += 1
            x["threes"] = []
            x["legs_from"] = LEGS_FROM_REPORT
            x["threes_note"] = NO_REPORT_NOTE
            if twos:
                # Basketball's two-leg tickets are the report's too (ZT): said once, above.
                x["twos"] = []
                x.pop("twos_note", None)
        mine = posted.get(f"{x.get('away')}@{x.get('home')}|{str(x.get('date') or '')[:10]}")
        if already_posted(mine):
            # Posted already: the post time (`post_late`, next) never holds it back again (step ACF).
            x["posted_before"] = True
            if mine.get("posted_at"):
                x["posted_at"] = mine["posted_at"]
        if not isinstance(mine, dict):
            x.pop("posted_kept", None)
            x.pop("posted_replaced", None)
            continue
        _rechoose_scorers(x, mine, pairs.get(game_label(x)), researched, str(gp.get("sport") or "").lower())
        # THE LOCK (step ABB): what the game posted stays exactly as posted; this build only fills a gap.
        if hold_posted(x, mine, sport=str(gp.get("sport") or "").lower()):
            x["legs_from"] = LEGS_FROM_REPORT
            label_tickets(x, str(gp.get("sport") or "").lower(), quote_index(board), carried_picks(board), board)
        x["posted_kept"], x["posted_replaced"] = _turnover(x, mine)
    board.pop(POSTED_KEY, None)
    gp["from_reports"] = True
    # The best parlays ranked again, on the tickets the reports posted (RANK_TIERS).
    _recount(board)
    return n


def _rechoose_scorers(x: dict, mine: dict, cands, researched: bool, sport: str = "") -> None:
    """A game's scorer pairs chosen again with the ones it posted last build first (ZQ, `choose`), from
    every pair it could post this build (``cands``). Never fewer than the build chose; a game short of its
    three says how many it has."""
    if not (mine.get("scorers") and cands):
        return
    trios = scorer_split(x.get("scorers"))[1]            # the three-leg ones are chosen as built
    n_want = places("scorers", sport)
    # A stand-in stays marked as the leg its research did not pick (LEG_KEYS "filler"), as the build marks it.
    x["scorers"] = [dict(t, legs=[dict(slim(l), **({"filler": True} if l.get("stand_in") else {})) for l in t["legs"]])
                    for t in choose_all(cands, n_want, rank=scorer_rank(researched),
                                        researched=researched, keep=mine["scorers"])]
    note = str(x.get("scorers_note") or "")
    if len(x["scorers"]) >= n_want:
        x.pop("scorers_note", None)
    elif re.match(r"\d+ of \d+: ", note):
        x["scorers_note"] = f"{pairs_lead(len(x['scorers']), n_want, sport)}: {note.split(': ', 1)[1]}"
    x["scorers"] += trios


#: A GAME'S REPORT SAYS EXACTLY WHAT THE BOARD POSTS (step ABH, 22 November 2026). Ethan, the Sunday
#: morning: "I see parlays posted now on the game reports for nfl but those shouldn't be there by what u
#: said." Each report writes its parlays section, its card's parlay line and its short version
#: (gamereport.finish) right after its picks rebuild the game's tickets (`from_report`), and the lock
#: (`hold_posted`, step ABB) and the post time (`hold_until_post`, step ABD) ran only after every report
#: was written (`report_only`, `post_late`): the board held Sunday's NFL tickets until 75 minutes before
#: each kickoff while every NFL report printed a fresh set, and once a game had posted, its report printed
#: each build's fresh set, not the locked one Report Picks and Best Parlays showed. `as_posted` does to a
#: game's entry what those two do, the moment its report rebuilds it, so the report writes what the board
#: posts; `report_only` and `post_late` still run after, and find nothing more to do.


def as_posted(board: dict, sport: str, x: dict, now=None) -> None:
    """One game's tickets as the board will post them, set the moment its report rebuilds them (step
    ABH): its scorer pairs chosen again with the posted ones first, the lock (`hold_posted`) and the post
    time (`hold_until_post`). A started game's kept entry is left as it is. Never raises."""
    try:
        if not isinstance(board, dict) or not isinstance(x, dict) or x.get("kept"):
            return
        sp = str(sport or "").lower()
        posted = board.get(POSTED_KEY) if isinstance(board.get(POSTED_KEY), dict) else {}
        mine = posted.get(f"{x.get('away')}@{x.get('home')}|{str(x.get('date') or '')[:10]}")
        if already_posted(mine):
            x["posted_before"] = True
        if isinstance(mine, dict):
            pairs = board.get(SCORER_PAIRS_KEY) if isinstance(board.get(SCORER_PAIRS_KEY), dict) else {}
            _rechoose_scorers(x, mine, pairs.get(game_label(x)), sp in RESEARCH_SPORTS, sp)
            if hold_posted(x, mine, sport=sp):
                label_tickets(x, sp, quote_index(board), carried_picks(board), board)
        hold_until_post(x, sp, now, ready=inactives_ready(board, x, sp), stash=board.setdefault(HELD_KEY, {}))
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ a game's parlays not set as posted before its report ({type(exc).__name__}: {exc})")


def _recount(board: dict) -> None:
    """The board's ranking and its game parlays' counts, read again off what each game posts."""
    gp = (board or {}).get("game_parlays")
    if not isinstance(gp, dict):
        return
    twos = str(gp.get("sport") or "").lower() in TWO_SPORTS
    for x in gp.get("games") or []:
        if isinstance(x, dict) and not x.get("scorers"):
            x.pop("td_outlook", None)
    attach_ranked(board, str(gp.get("sport") or ""))
    c = gp.get("counts")
    if isinstance(c, dict):
        live = [x for x in gp.get("games") or [] if isinstance(x, dict)]
        c["threes"] = sum(len(x.get("threes") or []) for x in live)
        c["paper_threes"] = sum(len(x.get("paper_threes") or []) for x in live)
        if twos:
            c["twos"] = sum(len(x.get("twos") or []) for x in live)
            c["filled_twos"] = sum(1 for x in live for t in x.get("twos") or [] if t.get("filled"))
        c["one_club_threes"] = sum(one_club(t) for x in live for t in x.get("threes") or [])
        c["scorers"] = sum(len(x.get("scorers") or []) for x in live)
        c["filled_scorers"] = sum(1 for x in live for t in x.get("scorers") or [] if t.get("stand_ins"))
        c["one_club_scorers"] = sum(one_club(t) for x in live for t in x.get("scorers") or [])
        c["from_report"] = sum(x.get("legs_from") == LEGS_FROM_REPORT for x in live)
        c["waiting"] = sum(1 for x in live if x.get("post_at") and not x.get("kept"))


def _stamp_posted(gp: dict, now) -> None:
    """WHEN EACH GAME'S PARLAYS WENT UP (25 December 2026; the owner: "add on the parlay page what time the parlay was
    posted and if it's new or older"): the build that first posts them, carried on by `report_only`. A game that had
    posted before this was kept says no time rather than this build's."""
    for x in gp.get("games") or []:
        if (isinstance(x, dict) and not x.get("kept") and not x.get("post_at") and not x.get("posted_before")
                and any(x.get(k) for k in LOCK_KINDS)):
            x.setdefault("posted_at", now.strftime("%Y-%m-%dT%H:%M:%SZ"))


def post_late(board: dict, now=None) -> int:
    """THE POST TIME on a built board's game parlays (step ABD, `hold_until_post`), after the reports and
    before engine/reportkeep keeps what each game posted: every game still more than its lead from its start
    posts nothing yet. Returns the games held. Never raises."""
    gp = (board or {}).get("game_parlays")
    if not isinstance(gp, dict):
        return 0
    try:
        sp = str(gp.get("sport") or "").lower()
        now = now or dt.datetime.now(dt.timezone.utc)
        held = sum(1 for x in gp.get("games") or [] if isinstance(x, dict)
                   and hold_until_post(x, sp, now, ready=inactives_ready(board, x, sp),
                                       stash=board.setdefault(HELD_KEY, {})))
        _stamp_posted(gp, now)
        _recount(board)
        return held
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the parlays' post time not read ({type(exc).__name__}: {exc}); each game posts as built")
        return 0


def summary(gp: dict) -> str:
    """The build log's line."""
    c = (gp or {}).get("counts") or {}
    # Each kind the league builds: its three-leg tickets, its two-leg ones, and its scorer pairs where its
    # books post a scorer.
    kinds = [f"{c.get('threes', 0)} three-leg"] + ([f"{c['twos']} two-leg"] if "twos" in c else []) \
        + ([f"{c.get('scorers', 0)} scorer pair(s)"] if str((gp or {}).get("sport") or "").lower() in SCORER_MARKETS
           or "twos" not in c else [])
    return (f"  Game parlays: {_and(kinds)} "
            f"across {c.get('games', 0)} game(s); one club's alone: {c.get('one_club_threes', 0)} three-leg, "
            f"{c.get('one_club_scorers', 0)} pair(s)" + _bar_words(c.get("side_bar")))


def _bar_words(sb) -> str:
    """The one-club bar in force, for the build log (`side_bar`)."""
    if not isinstance(sb, dict) or sb.get("edge") is None:
        return ""
    if sb.get("error"):
        why = f"the defaults: its fit could not be read ({sb['error']})"
    else:
        why = "set by the record" if sb.get("fitted") else f"the defaults until {SIDE_MIN_N} of each settle"
    return (f"; one-club bar {float(sb['edge']) * 100:.0f} points, {int(sb.get('research') or 0)} research "
            f"points ({why})")


def journal_rows(gp: dict) -> list[dict]:
    """Every leg of every posted ticket, for the paper bucket the tickets
    grade from (engine/parlayledger, `parlay_leg`)."""
    seen, out = set(), []
    for x in (gp or {}).get("games") or []:
        # A started game's tickets, kept after its start (engine/reportkeep):
        # their legs were journaled before it, or not at all.
        if isinstance(x, dict) and x.get("kept"):
            continue
        # Tickets on paper too (`paper_threes`): graded like every other; and
        # basketball's two-leg tickets (ZT).
        for t in ((x.get("threes") or []) + (x.get("paper_threes") or []) + (x.get("twos") or [])
                  + (x.get("scorers") or [])):
            for l in t.get("legs") or []:
                k = _leg_id(l)
                if k in seen or l.get("_game_leg"):
                    continue
                seen.add(k)
                out.append({"player": l.get("player"), "team": l.get("team"), "opponent": l.get("opponent"),
                            "market": l.get("market"), "side": l.get("side"), "line": l.get("line"),
                            "odds": l.get("odds"), "book": l.get("book"), "model_prob": l.get("p"),
                            "game_date": l.get("game_date"), "home": l.get("home"), "away": l.get("away"),
                            "position": l.get("position") or ""})
    return out
