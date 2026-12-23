# The NFL, college football and NHL game reports: what their picks did, and what changes

Fantasy & CFB chat, 16 December 2026. The owner asked this chat to make the NFL, college football and hockey game
reports better: "if you want to bet just one certain game, it feels like they do bad compared to ... the same game
parlays, X's ... focus more on making those reports better ... find better data sources if you have to, or better ways
of using our tools, or making and inventing new tools".

Every number below comes from the public record, downloaded on 16 December 2026 at 14:12Z: `/api/record/receipts.csv`
(every settled pick of every book), `/data/record.json` and `/api/report_record?league=nfl|cfb|nhl`. A pick counts at
one flat stake ("a bet" below), its ROI with one standard error (se). A slice under 30 picks is an anecdote.

## 1. The report's picks, bet alone

| League | Window | Picks | Won-lost | A bet | Our chance under the price's break-even |
|---|---|---|---|---|---|
| NFL | 12 Nov - 14 Dec | 329 | 213-116 | +0.1% (se 4.1) | 294 of 329 |
| College football | 17 Nov - 15 Dec | 529 | 305-224 | -5.8% (se 3.6) | 472 of 529 |
| NHL | 16 Nov - 15 Dec | 1,146 | 773-373 | -0.0% (se 2.1) | 721 of 1,146 (at or under) |

Why they cannot win much: since 3 December, at the owner's request, a game's picks are exactly its parlays' legs
(gamereport.PICKS_ARE_LEGS). A parlay needs its likeliest legs, so the picks are mostly alternate lines priced -180 to
-250 (the NFL's mean price -178, hockey's median -220). At those prices a single needs 61-68% to break even, and our
own chance said less than that on 89% of the NFL's and college's picks and 63% of hockey's. The card ranks picks by
tier, the matchup and our chance; nothing on it compares our chance with the price (gamereport._card_rows;
CARD_PRICE_GATE -250 is its only price rule).

The record's line CLV for these picks (NFL +5.8, college +8.4, NHL +0.33 line points) mostly measures the alternate
line against the main closing line, not the market moving our way: every NFL passing-yards pick sat 7 to 44 yards
under the main line, and no NHL pick ever "lost" to the close. The process grade that reads that CLV
(ledger.process_grade) rates every ladder rung "good" for the same reason. That is the Record's to fix, and is left to
the Reports & crypto chat.

## 2. The parlays

The Record grades each game ticket at our take price, our own fair price plus 5% (gameparlays.TAKE_EDGE), and that
price sat above the legs' book prices multiplied on almost every ticket (NFL 286 of 291 three- and two-leg tickets,
college 504 of 518, NHL 459 of 607 three-leg). At the legs' own prices:

| League | Kind | Tickets | At our take price | At the legs' prices | After a book's smallest same-game cut |
|---|---|---|---|---|---|
| NFL | three + two legs | 291 | +58.0u (+19.9%) | -8.5u (-2.9%) | -30.2u (-10.4%) |
| NFL | scorer pairs | 160 | +33.2u | +18.1u (+11.3%) | +11.0u (+6.9%) |
| College | all game tickets | 518 | +89.9u (+17.4%) | -68.9u (-13.3%) | -95.1u (-18.4%) |
| NHL | three legs | 607 | +130.4u (+21.5%) | +80.3u (+13.2%) | -1.3u (-0.2%) |
| NHL | scorer pairs | 593 | +68.0u | -93.9u (-15.8%) | -113.9u |

No feed we read carries a real same-game price, so the true payout sits somewhere in that band. The Reports & crypto
chat is putting the record at the books' prices (engine/parlayledger.at_book, switched off on its branch); the tickets
themselves are unchanged here.

## 3. What does win: the Edge book's picks

The Edge book ('main') posts props priced near even money, taken because our number beats the line:

| League | Picks | Won-lost | A bet | In the reports' weeks | Unders | Overs |
|---|---|---|---|---|---|---|
| NFL | 801 (season) | 419-382 | +4.8% (se 3.6) | 242: +11.5% | 470: +6.9% | 331: +1.9% |
| College football | 301 | 171-130 | +8.7% (se 5.5) | 191: +12.1% | 174: +19.4% | 127: -5.9% |
| NBA, for comparison | 585 | 297-288 | +5.7% (se 4.3) | | 346: +10.3% | 239: -1.0% |

(MLB's Edge book lost, 984 picks at -5.2%, so this is no law of nature; hockey has no Edge book on the record, its
Edge picks go on paper, ledger.PAPER_SPORTS.) The reports carried 7 of the NFL's Edge picks and 14 of college's. Each
NFL pick's game was read off the season's box scores (data/history.db, all 801 matched): the season's 193 games had 1
to 12 Edge picks each. Kept to the two with the most edge (our chance less the price's break-even) a game: 364 picks,
191-173, +6.8% a bet (se 5.4); in the reports' weeks 135, 74-61, +11.9%. College football averaged 1.3 a game.

### The value picks (engine/valuepick, built 16 December, switched off)

Each NFL and college football report names its game's Edge picks as its value picks, under its picks and apart from
them: the recommendations the journal files in the Edge book itself (`valuepick.book_of` applies the journal's own
rules: the stake rule, the price cap, a benched market, the shared-side bench, the record's hold), at most two a game,
the most edge first, never on a player the card seats. They are never a parlay's leg (the card the tickets are built
from never carries one), and the record files them in the report book under their own label, "Value pick", so the
Record shows them beside the legs. It changes which bets post, so it waits for the owner's yes: `QB_VALUE_PICK=on`.
Tests: tests/test_a_report_names_its_games_value_picks.py.

Added 16 December, evening: the owner said yes ("Turn on the value picks as long as the game reports don't change and
the roi or rate the picks hit goes down"), and they are on, with one change from the above: a value pick is no report
bet, so the record does not file it with the report's picks. It is not on Report Picks, not in the report book and in
no count of a report's picks, whose record is as it was; it stays an Edge pick, in the Edge book. A whole NFL report
built with them on and with them off has the same picks, bets, parlays and tickets; the card gains the value block,
and the page its words (tests/test_a_report_names_its_games_value_picks.py). A review before they went on found a
value pick could go against the report's read on the same player; none does now (ONE VERDICT A PLAYER: a breakout
candidate gets no under). Off: `sudo ./deploy/setenv.sh QB_VALUE_PICK off`, then `sudo systemctl restart qellys`.

## 4. Hockey: the Red-priced picks

Hockey's picks carry a price grade (engine/pricegrade): Red where the price's break-even sits more than 2 points over
our chance. Red picks lost in every sample there is:

| Sample | Red | Green and Yellow |
|---|---|---|
| The report's picks, 16 Nov - 15 Dec | 380, -4.6% (se 3.7) | 766, +2.3% |
| One copy of each pick across the report, parlay-leg, Most Likely, board, near-miss and over/under books | 2,857, -3.6% (se 1.6): October -3.4%, November -1.0%, December -6.5% | Green 3,280, -0.3%; Yellow 1,787, -1.6% |
| pricegrade's own read to 20 November | 744, -2.6% | |
| The parlay-leg book (every ticket's legs as singles, goal scorers among them) | 1,073, -1.4% (se 3.3) | Green 699, -0.5%; Yellow 642, -3.8% |

The Red picks' loss sits at -181 to -250 (report: 308, -7.0%). The parlay-leg book shows no clean split (its Yellow
legs did worse than its Red), so the case is the singles', not yet the tickets'. Since the picks are the parlays'
legs, keeping Red legs off the hockey tickets changes the tickets too; it is the next change to build switched off and
replay before asking the owner.

Added 16 December, 17:30Z: what the Red legs did to the tickets needs the journal, which lists each ticket's legs;
engine/redlegs reads it on the box (docs/RUN_NEXT.md, 01h), and its answer decides whether the change is built. The
same read splits every league's tickets by their legs priced past -180, the college band of section 5.

Added 16 December, 18:10Z: a review of that read before it ran found its Red split graded each leg on the journal's
final chance, which in football and the NBA is held to the book's own (gameparlays.book_capped, so nearly every leg
would have read Red) and in every league carries the record's learned correction (engine/legfit). It now grades our
own chance, as the cards do (the journal's `p_raw`), splits by Red in hockey and the NBA only (football's numbers are
tied to the books' prices), and dates the NFL's week-labelled tickets by their day.

## 5. College football: the price band

Props priced -181 to -250 lost in every college book all season (board 670, -8.2% se 2.7; Most Likely 494, -7.0%;
parlay legs 226, -8.5%; the report 192, -13.2%), and touchdown scorers at -180 to +100 lost on the report (90,
-16.6%), as did the board's at -130 to +100 (173, -13.9%). Since 3 December the college picks are the parlays' legs
and carry no touchdowns, but 84% and 71% of the picks in the two December weeks were priced shorter than -180. Only
the bowls and the playoff remain this season, so any rule here is measured on few games; it waits for the hockey
change.

## 6. Data the reports lack (measured on the fact checks)

- College football: the simulation's pick is graded on 2 of 151 games and the injury report on 8 of 151 (NFL 72 of
  72 each). The box reads the conferences' availability reports (engine/cfbavailread, laid over ESPN's college
  injuries by engine/sources/cfbavail); why so few college games get graded is not found yet.
- Found since (16 December, 17:30Z): the Sim Game began playing college football on 2 December
  (engine/simgameboard.LEAGUES), so most of the 151 games came before it; the conference championship games of 4 and
  5 December carried no sim on their reports (why is not found yet), and the first graded were Army-Navy (12
  December) and Kennesaw State at Tulsa (15 December). The 8 graded injury reports are all Power 4 games from 28
  November on, one player each, after the box began reading the conferences' availability reports (23 November).
  Both should fill in over the bowls.
- NHL: the injury report was right on 1,447 of 1,630 players and missed 155 regulars; the winner call is right 61.6%
  (133 of 216) and is never bet.
- The receipts carry no game, no closing price and no de-vigged fair price, so a pick's game, its price CLV and the
  book's margin on it cannot be measured from the public record. The Edge replay above maps each NFL pick to its
  game through the box scores; college's cannot be mapped offline.

## 7. What was tried and did not hold

- Keeping only picks whose chance beats the price: NFL +10.1% on 35, but the same rule lost in other books (board
  -6.0% on 773, parlay legs -21.9% on 122); college reversed after its first week (+10.4% on 26, then -16.6% on 30);
  our college chances forecast no better than the price (Brier 0.2393 against the de-vigged price's 0.2391).
- Dropping a league's losing markets: the NFL's November losers won in December (receptions overs went from -12.6%
  to +11.0% across every book), so the rule cost 0.48u out of sample.

## 8. The price now (added 16 December, evening)

The owner, with the Parlays page beside a book's screen: "We state 1 line the books offer the other so we need to be
showing the updated book prices. We will take the picks at the price we get them then never remove the picks and just
update the prices for the user." A posted pick or parlay leg keeps the price it posted at, which the record grades. Each
build it also carries the best price a book in the latest pull lists at its own number and side (FanDuel's or
DraftKings' first, else another book a reader can bet, never a sharp book), and the game report and the Parlays page
show that price first, with the posted one beside it. Where no book lists its number any more, the page says so and
names the nearest number a book has. Once its game is under way it shows the posted price only: a book's price then is
an in-game one. Code: gameparlays.price_now and price_legs, sgpx._now_off_under_way, gamereport.price_card_now, and the
pages (web/js/report.js, web/js/bestparlays.js). Tests: tests/test_a_posted_legs_price_is_the_books_price_now.py,
tests/test_a_posted_picks_price_is_the_books_price_now.py and
tests/test_a_posted_pick_shows_the_books_price_now_on_the_page.py.

## 9. The value picks' pause (added 16 December, night; switched off)

The owner, asked whether the value picks should go off by themselves if they start losing: "Yes". Two things already
take them away: a value pick must be one the journal files in the Edge book itself, so the stake rule's stop (the
season's Edge book, 100 graded at z -2.0, engine/stakeplan EDGE_STOP) and a benched market both remove them. The new
pause is quicker: a league's value picks stand down while its Edge book's last 100 graded props lose at a flat-stake
z of -1.5 or under, and come back once those last 100 climb above it (engine/valuepick.paused). Replayed on the public
record (/api/record/receipts.csv, every Edge book prop before each slate day):

| League | Edge props | Flat | Days paused | Picks it would have hidden | They went |
|---|---|---|---|---|---|
| NFL | 801 | +4.8% | 0 | 0 | |
| College football | 301 | +8.7% | 0 | 0 | |
| NBA | 585 | +5.7% | 0 | 0 | |
| MLB | 942 | -4.8% | 9 | 144 | -14.1% (-20.2u flat) |

So on this season's record it would have changed nothing in football and spared a losing book like MLB's its worst
stretches. A looser bar, z -1.0, fires on noise: it would have hidden an NFL week whose 35 picks went +17.0%. Built
switched off; on: `sudo ./deploy/setenv.sh QB_VALUE_PAUSE on`, then `sudo systemctl restart qellys`. Tests:
tests/test_value_picks_stand_down_while_the_edge_book_loses.py.

Added 17 December, 00:35Z: the owner said yes to turning the pause on ("Yes"), so it is on by default from the push
that carries this line. Off: `sudo ./deploy/setenv.sh QB_VALUE_PAUSE off`, then `sudo systemctl restart qellys`.

## Read 01h came back (22 December 2026): the losing singles are not what the tickets lose on

The owner ran `python3 -m engine.redlegs` on the box. Two- and three-leg tickets together, at the legs' own prices
multiplied, a ticket, with one standard error (tickets of one game share legs, so the true error is wider):

| tickets | none of the legs | one | two or more |
|---|---|---|---|
| hockey, by Red-priced legs | +7.4% (586, 5.7) | +4.4% (542, 6.0) | +9.3% (312, 8.6) |
| NBA, by Red-priced legs | -32.9% (127, 11.4) | -2.6% (312, 7.8) | -7.3% (835, 4.9) |

| tickets, by legs priced past -180 | none or one | two or more |
|---|---|---|
| hockey | +4.0% (217, 9.7) | +7.2% (1,223, 4.1) |
| NFL | -15.6% (108, 12.9) | -3.8% (253, 8.6) |
| college football | +24.4% (115, 14.6) | -7.5% (170, 10.3) |

- **Red legs stay on hockey's tickets.** Tickets with none and tickets with two or more pay the same.
- **College's heavy legs are not taken off.** The gap is 32 points at 1.8 standard errors, one of several splits read,
  and from November: December's tickets with two or more of them are up (+6.6u on 43). Read it again next season.
- **The price matters more than either.** At the take price, at the legs' prices multiplied, a ticket: hockey +14.9%
  and +6.7% (1,440), NBA +9.5% and -8.7% (1,274), NFL +14.4% and -7.3% (361), college +27.6% and +5.4% (285). After a
  book's same-game cut, even the smallest, all four leagues' tickets together lose. The Record page says all three.
- **Hockey's Edge picks: none yet.** The filter (engine/nhl/edgehunter) has passed no bet all season, so there is no
  paper record to make value picks from. The hockey bets the board priced and did not post, on paper: 2,284 at -3.6%
  (2.1), so loosening the filter as it stands is not supported.
- **Hockey's singles, by our own chance against the price** (public receipts to 21 December): report picks where our
  chance covers the price 472 at +4.5% (3.2), where it does not 909 at -1.3% (2.3).

## The report picks since they became the parlays' legs (23 December 2026)

A report's picks have been its parlays' legs since 3 December (commit cead8ad7). Every figure above for "the report's
picks" pools them with the picks of other kinds before that. Split there (public record to 22 December, one flat stake
a pick, one standard error; the NFL from week 13, the others from 4 December):

| | before | since | break-even since |
|---|---|---|---|
| NFL | 113-78, -6.3% (5.7) | 142-60, +5.2% (4.8) | 66.8%, won 70.3% |
| College football | 281-209, -5.6% (3.8) | 49-25, +0.9% (8.4) | 66.6%, won 66.2% |
| NHL | 408-205, -0.9% (2.9) | 591-266, +1.7% (2.3) | 68.0%, won 69.0% |
| NBA | 527-277, -1.6% (2.5) | 646-360, -4.3% (2.3) | 66.9%, won 64.2% |

- **Football's and hockey's report picks are ahead since the change**, each within about one standard error of even, so
  it is encouraging and not proven. The NFL by week: +4.6%, +12.9%, -3.1%.
- **The Edge props since the same day:** NFL 121-122, +2.1% (6.6); college 36-22, +18.6% (12.3). Season: NFL 483-451,
  +3.7% (3.3); college 185-139, +9.3% (5.3).
- **Built and dropped the same day: a line on the football cards telling a one-pick bettor to start with the value
  picks.** It compared the Edge book with the pooled report book, and since 3 December the NFL's own picks have done
  better than its Edge props. A review found it before it went anywhere. Read any report figure from the change on.
- **No split of college's picks is a rule:** the worst, receiving yards overs (38 at -23.0%, 11.9), is what the worst of
  some thirty splits looks like by chance.
- **The college sims' passer fix, first real games:** 6 passers in 2 games, 16.5 simulated throws each against 16.1
  real (13.2 against 25.1 over the 47 before).

## Why the NBA's report picks slipped (23 December 2026)

Public record to 22 December, 15 November on, one flat stake a pick, one standard error. Split at 4 December, when a
report's picks became its parlays' legs. An independent recount of the first draft of this section corrected it.

| | picks | won | needed | our chance | return | our chance expected |
|---|---|---|---|---|---|---|
| before | 804 | 65.5% | 66.5% | 62.9% | -1.6% (2.5) | -5.3% |
| since | 1,006 | 64.2% | 66.9% | 63.9% | -4.3% (2.3) | -4.5% |

- **The slide itself is not shown.** The drop is 2.7 points; resampling whole days puts it between -9.6 and +5.5.
- **The picks hit what we say, at prices that need more.** Since the change they won 64.2% where we said 63.9%, and the
  prices needed 66.9%. By our own number they were always due to lose about 4.5%; before the change they ran ahead of it.
  A report seats its likeliest picks, and nothing in it asks whether the price pays for the chance. The other leagues'
  picks have beaten what our chance expected since the change (NFL -0.4% against -4.6%, college +0.9% against -5.8%,
  hockey +1.7% against -2.5%); the NBA's have not.
- **Rebound overs carry the loss, and that is not proven either.** They took 36 of the 43 units lost since: 466 at -7.8%
  (3.3), won 62.7%, needed 67.7%; the other picks 540 at -1.2% (3.1). Before the change they were the better half (188
  at +2.1%), and their own drop runs from -19.6 to +0.8. Every rebounds over priced -150 or shorter, each bet once:
  -3.0% before (942; +0.1% without the one week of 16 November) and -7.4% since (633).
- **How they came to be 55% of the picks:** 23% before, 38% from 4 to 14 December (the picks had become legs), 55% from
  15 December (the steals and blocks unders and the threes overs came off). The return did not move with the second
  step: -4.4% from 4 to 14 December, -4.2% after it.
- **What would take their seats is not shown to be better.** Players on no report whom we rated 60% or better: +5.7% (219)
  before, -9.7% (146) since. Each day's board seated again by chance, without rebound overs: +0.2% against -1.3% before,
  -2.6% against -3.0% since, on 500 picks where there were 816.
- **Seating by price instead of chance is no rule yet:** with a floor of 55% it gave +0.1% and -0.2%, with 57% -4.8% and
  -1.4%, with 60% -2.1% and -3.2%.
- **Tickets, the set standing at game start:** three-leg +13.0% at our take price and -8.0% at the legs' own prices
  multiplied (660), two-leg +6.1% and -9.3% (632). Every graded version of a three-leg ticket: -4.9% at our take price.

A switch that kept rebound overs off the tickets was built and dropped the same day: it would have taken about half the
NBA's report picks away for a gain the record does not show.

**The test, set before the results:** count the NBA reports' rebound overs from 23 December. At 250 settled, if they
return under -3% and at least 5 points a bet less than the other NBA report picks over the same days, put taking them
off the tickets to the owner. If not, leave them alone.
