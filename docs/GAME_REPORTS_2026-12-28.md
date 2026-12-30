# The game reports, their parlays and SGPX: what the record says, 28 December 2026

The owner, 28 December: the NBA, the parlays and the likely picks have been struggling; learn from what we have
collected, find new tools, and make sure we are not putting out too many picks or parlays a day. And: the picks should
know what each team is still playing for.

Eight studies read every ticket since 16 November (6,674 parlays) and every settled pick, a ninth re-tested what they
found with its own code. The owner said yes to nine changes "if it makes shit better". This page is what was measured,
what was built, and what was tried and thrown away. `docs/GAME_REPORTS_2026-12-16.md` is the page before it.

**How to read the numbers.** Units are at the books' own prices for each leg, one unit a ticket. "After a same-game cut"
takes 10% off a two-leg and 15% off a three-leg ticket, about what a book pays less for legs from one game. Halves are
16 November to 8 December and 9 to 27 December: a rule had to hold in both, and in a shuffled test, to be kept.

## What was wrong

1. **Volume.** 159 parlays a day, made from the same few legs. The order inside a game sorted nothing: the first two-leg
   ticket did no better than the third, so the extra ones only added cost.
2. **Second and third touchdown and goal-scorer pairs.** The first of a game: 472 tickets, −17.1u. The second and third:
   871 tickets, −251.3u.
3. **NBA filler legs.** Our NBA chance is mostly the price itself, so it could not tell a good price from a bad one. Legs
   a plain read of the box scores did not back: 1,430, −134.7u, losing in both halves. Legs it backed: 1,131, +20.3u.
4. **Legs our own board argued with.** 409 tickets held a leg whose other side was on our Edge list, or one that only came
   off the matchup shelf: −108u.
5. **The likeliest pair was seldom posted.** Three three-leg tickets were built first and used up the likeliest legs.
6. **The Record's number flatters.** It counts parlays at our own target price. At the books' prices the same tickets are
   −432.4u, not +711u.

Two grading bugs were real as well: a man who did not play was graded on his last game (now void), and an SGPX leg could be
read as void though he played. 46 tickets change result, about +17u together; the past corrects itself.

## What is on now

Each has its own switch; `off` puts the old rule back. Posted tickets never change, so each starts with games not yet posted.

| Rule | Switch | Measured |
|---|---|---|
| One touchdown or goal-scorer pair a game, not three | `QB_ONE_PAIR` | second and third pairs −251.3u of 871 |
| One two-leg and one three-leg ticket a game, not three of each | `QB_FEWER_PARLAYS` | with the row above: −432.4u → +6.1u |
| No touchdown SGPX across a whole day | `QB_NO_DAY_TD` | 119 tickets, 18 won, −62.6u |
| No college touchdown tickets in the bowls | `QB_NO_BOWL_TD` | since 12 December 95 tickets, 10 won, −56.9u |
| No leg our Edge list bets against, none only from the matchup shelf | `QB_NO_ARGUED_LEGS` | 409 tickets, −108u |
| Tickets built from the game's likeliest legs | `QB_LIKELIEST_LEGS` | where another pair was posted, the likeliest one won 46 to 54%, the posted one 40 to 45% |
| Hockey's Most Likely list needs a fair price (0.99 of even) | `QB_LIKELY_VALUE_FLOOR` | kept 2,198 +44.4u, refused 3,106 −93.1u |
| An NBA leg needs the box scores behind it at its price | `QB_NBA_SECOND_LOOK` | see 3 above |
| NFL last week: no overs on the first men of a team already in | `QB_FINAL_WEEK` | see below |
| Hockey: one goal-scorer pair a game, not three (from 30 December) | `QB_ONE_GOAL_PAIR` | since 16 November the first on the card 282, +3.7u; the second and third 543, 51 won (9.4% where 13.0% was needed), −169.3u, down in each of three fortnights |
| A game never shows the same parlay twice (from 30 December) | `QB_SAME_PARLAY_ONCE` | 7 lists of 183 college games since 16 November showed one parlay twice, word for word, none of 656 NBA, NFL and NHL games; each has a different second one now and no game has fewer |

**Changed the same evening (29 December, 00:50 UTC).** The owner wants three of each on every report: "there should always be
3 2leg td parlays and 3 3leg td parlays and 3 3leg player prop parlays and 3 2leg player prop parlays in the game reports". So
`QB_ONE_PAIR`, `QB_FEWER_PARLAYS` and `QB_NO_BOWL_TD` are off again, in every league; the other rows stay on. The numbers
below are for every rule on, so they no longer describe what posts.

**And hockey's goal scorers (29 December, 23:45 UTC).** That message named touchdown parlays; hockey's goal-scorer pairs were
asked about apart: "Want me to post just one goal-scorer parlay per hockey game from now on?" The owner: "Yes too all". So a
hockey game posts its likeliest pair and no second or third. Football keeps its three.

A game still short of three takes one last step (`QB_ALWAYS_THREE`): its other props at 50% or better, then a leg on a third of
its parlays, then a longer ticket. On Sunday 27 December 7 of the NFL's 15 games had posted fewer than three three-leg parlays.
The journal marks these tickets ("last"), so their record can be read apart.

**All of it together, on the tickets already graded, chosen by the site's own code:**

| | tickets | a day | won / needed | units | after a same-game cut |
|---|---|---|---|---|---|
| as posted | 6,674 | 159 | 32.2% / 33.8% | −432.4 | −1,035.1 |
| with the rules | 2,222 | 53 | 39.1% / 36.0% | +197.1 | −3.2 |

So the honest summary is "from a clear loss to about even", not "a winner". Most of the gain is posting less and leaving the
worst legs out; choosing the likeliest legs is the smaller part. The last ten days would still have been down (−24u instead
of −300u). Report picks go from about 120 a day to about 45, because a report's picks are its parlays' legs.

The Record page counts at our own target price, so its parlay total would have been lower with these rules (about +500u, not
+711u) even though the result at the books is better.

### The NBA second look (`engine/nba/secondlook.py`)

Last season's and this season's box scores, walked in order, give each man's minutes and rates, who is out tonight, the
other team's defence, and the drift of the league through a season. It ends in two numbers for each stat: a fitted one and
a plain one. It never sees a price. A leg rides only if at least one of the two says its price is fair. A build takes about
five seconds the first time and a tenth of a second after that.

The same check on two lists nobody has asked to change yet: NBA Most Likely, 2,484 picks neither number backs −105.3u, 3,651
that at least one backs +128.8u; NBA Over/Under, neither −58.8u, either −42.2u.

### What a team is still playing for (`engine/stakes.py`)

Eleven seasons, 2015 to 2025, box scores and snap counts.

- **Last week, team certain of the playoffs:** overs on its quarterback, first back, first receiver and first tight end hit
  11.9 points less often than usual (−12.0 in 2015–20, −11.7 in 2021–25). Refused everywhere. Their unders stay.
- **It is not only the obvious resters.** Even the teams least likely to sit anyone lost 8.4 points.
- **The second receiver and second back lose nothing** (+10.0 on the second receiver's catches), so they are not refused.
- **Touchdowns** fall to 0.65 of usual only where the team's seed cannot change, or its coach has said they sit.
- **The week before, nothing:** +1.7 points (3.0).
- **Teams already out play as usual:** last week +1.2 (2.1). The bad two weeks were not teams giving up; they were our own
  one-sided book of overs in low-scoring weeks. No rule against them.
- A team is called "in" only when the points alone prove it (97 of the 110 teams in those seasons, none wrongly) or the
  playoff page has proved it with the tiebreakers.

### The touchdown parlays and the game's total (29 December)

The owner: "the touchdown game report parlays should be based on the game total and shit like that and other data too like we
talked about". They were, but on the wrong slope: a team's touchdowns were scaled straight with the points the lines expect of
it. On 5,244 regular-season team-games, 2017 to week 16 of 2026, they rise faster, with the points to the power 1.34:

| Points expected | 14.8 | 17.2 | 19.2 | 21.2 | 23.1 | 25.1 | 27.1 | 29.8 |
|---|---|---|---|---|---|---|---|---|
| Touchdowns scored | 1.33 | 1.67 | 1.88 | 2.12 | 2.40 | 2.70 | 3.09 | 3.32 |
| What we said | 1.57 | 1.83 | 2.04 | 2.25 | 2.46 | 2.66 | 2.88 | 3.16 |

Our own picks this season said the same: on teams at 26 or more, 231 picks scored 52% where we said 45%; on teams at 18 up to
22, 79 scored 32% where we said 43%. So `engine/touchdowns.expected_team_tds` follows the measured power now
(`QB_TD_CURVE=off` puts the straight line back), and every NFL touchdown chance, the lists and the parlays move with it.
The league's level stays where it was.

- **Two scorers together** (29,000 pairs, 2016 to 2026). From opposite teams they are as good as unrelated at any total, so no
  bonus. Two from one team get in each other's way a little, so their pair is priced a little lower.
- **The report says it.** Above a game's touchdown parlays: the over/under, the points and touchdowns expected of each side, and
  how often two and three likely scorers have landed together at a total like it. Two: 13 in 100 under 44.5, 18 to 47, 20 above.
  Three: 4, 6 and 7.
- **Tried and not built.** Putting scorers from high-scoring teams first, choosing by the spread or by the kind of game: on 2,025
  games from 2019 to 2026 none beat taking the likeliest scorers once each man's chance is right (at 20 points or more first:
  sixteen fewer two-leg wins, eight more three-leg ones; both inside the noise).
- Three-leg touchdown parlays still need a total of 44.5, and every report still posts three of each where the game allows.

## Tried and thrown away

Do not build these again without new evidence.

- NFL quarterback stacked with his own receiver: the link is real (r about +.2 in 2015–2026), the money was flat after 8 December.
- Never two catchers without their quarterback: too small beside the other rules.
- College basketball's two-leg ticket from its two likeliest legs: worse in both halves, so its two is chosen as before.
- SGPX, one ticket of each kind: it cost money.
- Hockey keeping three three-leg tickets: better at the legs' prices, worse or level after a same-game cut.
- No NBA three-leg tickets: too small to remove a kind of bet.
- A cap on picks a day, a cap on how often a leg is used, a floor on our own expected return: volume only, no selection.
- Hockey's "Red" price rule: the sign turned between the halves.
- Hockey power-play minutes as a way to choose picks: gone after 8 December. It may still help a projection.
- The nightly leg correction's raises: right in one half, wrong in the other.
- NFL rows that said 75% or more: already fixed by the cap of 21 November.

## Left to do

In rough order of what it is worth. 6 and 7 are done; the rest are not live.

1. **The link between two legs of one game never learns.** While its weight is zero nothing counts towards lifting it
   (`gameparlays.fit_link_weight`, `parlayledger.calibration`).
2. **A held NFL market lets itself out** before it has earned it (`engine/losspatterns.main_only_check`). Receptions overs
   while held: 141, won 34.8% where 46.0% was needed.
3. **"Good process" on an alternate line** compares our price with the main line's close (`ledger.process_grade`).
4. **SGPX tickets added late in the day** have no ceiling (`sgpx.later_tickets`).
5. **College assists and rebounds** should move with the expected margin: about .059 and .035 per ten points.
6. **Coaches' words.** Done later the same day (`espninjuries.lean`): "will rest", "to be rested" and "only play a
   series or two" are read; "won't rest" and "could rest" are not taken as news.
7. **An announced rest in week 18** stopped counting once Saturday's first final came in, because `restwatch` moved on to
   the next week with it. Done later the same day: the week is the one still being played.
8. **College football's own touchdown legs** lost all season (435 tickets, −111u). Decide before next season.
9. **NBA Most Likely** with the same box-score check: ask the owner.

## 29 December: what the next day added

The owner brought the research another tool had written for the Giants at the Lions: seven plain bets, six of which landed,
where our own report lost all three picks and all five player-prop parlays. "Use this example as a way to learn and build and
grow and do better for our game reports." And: every sport, not only the NFL. Eight builders worked one area each, someone who
had not built it checked each one, and one more person checked the two biggest parts again. Every new rule that would change which
picks post is built and off, except the NBA's wider parlays and the NFL's last-week rule, which the owner had already said yes to.

### What the research did that we did not

- **Lower lines.** Its bets sat well under what we expected of a man; ours sat at the line nearest -250, the owner's own limit.
  That one difference explains most of it. Its reasons (a favorite runs, a weak defense against his position, eight of his last
  ten) are true and already in the price: over ten NFL seasons none of them beat the books' line.
- **One danger, spread.** Four of our legs made five parlays and all four wanted a high-scoring game. It ended 17 to 10.
- One of our touchdown parlays did win that night, and one of its seven bets (four catches for Nabers) lost by the league's own
  box score: three catches.

### What went live for it

- **How each pick holds up** (`engine/scriptodds.py`): each bet and parlay against each kind of game, from box scores: NFL 2015
  on, NBA 2022 on, college football 2021 on, hockey, college basketball, baseball 2015 to 2023. It was tested on picks already
  graded, and the outcome moved about as far as the table says (on 3,416 of our own parlays 1.19 by margin and .99 by scoring,
  where 1 is just right). NFL: a favorite's back beats his usual rushing yards in 61% of games won by 15 or more, 42% in all.
- **A safer version under a parlay** (`engine/saferlines.py`): the same men at easier numbers, or a steadier bet on one of them.
  It is shown, never posted, and the journal keeps it apart with the price it had.
- **The words.** A big NFL favorite's backs run for about 6% more than usual and a big underdog's about 5% less, but nobody gains
  through the air because his team is a big underdog. In college it is 9% more and 13% less. The old sentence said the underdog
  throws, so its receivers gain; that part was wrong and is gone. A college game is called high-scoring from 56 points, not 47.

- **Checked and left alone: the NFL's big favorites.** A second reading of the grid found that players on a favorite of 9.5 or
  more points seemed to do something else when their team lost by 1 to 7. Over ten seasons (44,480 player-games) that happened to
  36 such teams; their backs beat the usual number 48% of the time where other losing teams' did 42 to 47, their receivers 47%
  where others' did 52 to 54. That is inside what 36 games can say, so the grid keeps one set of numbers for every spread.

**The safer version is not a better bet yet.** On parlays already graded it lands about 48 to 52 in 100 where ours landed 34 to 36.
The books' prices for the easier numbers were not kept, so they had to be worked out, and at those prices both kinds lost:

| | our parlays | the safer version |
|---|---|---|
| NFL | -10.2% | -18.9% |
| NBA | -10.3% | -2.9% |
| Hockey | +11.9% | -22.3% |
| College football | -0.5% | -8.0% |
| College basketball (few) | -2.6% | +4.8% |

From 29 December the journal keeps the real price. Read it in two to four weeks before asking whether any league should post them.
What it does do is leave fewer games with nothing: on 793 games, no parlay won in 24.6%; with the safer versions in place, 20.1%.
Spreading the same legs further apart barely moves that number (23.8% to 21.8% at best), so it was not built.

### The NBA's parlays from more kinds of bet (`engine/nba/wider.py`, on)

The owner: "it seems like we're only cycling through like the same 3 picks for NBA". Of 100 legs, 87 were an over on rebounds or
assists. Since 16 November, FanDuel and DraftKings prices only: on, 1,362 parlays, 33.3% won where 31.1% was needed, +106.5 units;
off, 1,012, 31.1% where 29.9% was needed, +27.8. At any book the two are level (+79.4 and +83.8). So: more kinds for about the
same money, 5.8 a game where 3.7 were posted. Not "makes more". The first graded weeks decide; `QB_NBA_WIDER=off` ends it.

### Built and off, each with its numbers

| Switch | What it would do | What it would have done |
|---|---|---|
| `QB_NBA_LOOK_LIKELY` | NBA Most Likely asks the box scores | drops 2,790 of 7,055 picks (-60 to -98u), keeps 4,265 (+18 to +55u); 109 a day become 63. Kept picks since 1 December: -12.0u |
| `QB_NHL_LOOK` | the same check on hockey's report picks | drops 521 of 1,511, -27.8u; but on 183 December games all six parlays in 152, not 177. Not yet |
| `QB_NHL_LIKELY_LOOK` | hockey's price rule keeps a pick the box scores back | 1,426 more picks, 66.9% where 66.8% was needed: a longer list, no more money |
| `QB_NHL_LONG_PRICE` | no hockey long shots at +400 or longer | 101 picks, 6 scored, -51.2u at one unit each |
| `QB_NFL_LIKELY_PRICE` | NFL Most Likely leaves out props needing under 60% | since week 11 only 25 picks and 1.4u. Leave off |
| `QB_NFL_LOOK` | the NFL's own box-score check | no pattern on the parlays' legs. Leave off |
| `QB_CFB_TD_PRICE` | college touchdowns at a poor price stay off Most Likely | drops 477 of 607, -38.7u; empties most of the list. Weak |
| `QB_CBB_LOOK` | college basketball's box-score check | 65 legs refused, +0.6u. Ask again at 500 |
| `QB_CBB_AVAIL` | the conferences' injury reports | nothing to replay; start with "look", which reads and changes nothing |
| `QB_MLB_MIXED_BATS` | baseball parlays may mix hitters' overs and unders | 358 three-leg +5.6u, 257 two-leg +27.3u: fills the card, not an edge |
| `QB_PLAYOFF_BACKS` | a playoff team's second back is read lower | under his usual rushing yards in 62% of 252 games, 2015 to 2025 |
| `QB_REST_NEWS` | a headline alone counts as the coach saying he rests | nothing to replay |
| `QB_LEAGUE_LINKS` | each league learns how its legs land together | +5.6u on 3,457 parlays, error 17. No |
| `QB_SGPX_LATE_CAP` | nine SGPX of a kind a day at most | 32 parlays, 8 won, -13.1u, all from two days |
| `QB_CATCH_ANY_SCRIPT` | a catch no longer needs his side behind when a football game's parlays are chosen | 36 of 162 games change: 114 parlays that won 34 (-30.3u) go for 115 that won 43 (-1.3u). +29.0u, its error 18 |

### Found on the way

- **Short prices on a stepped-down line are where the money goes**: -4.2% on 8,308 picks since 20 October, against -0.5% on 6,581 short
  prices on the main line. In the NBA the box-score check already removes it.
- **"Beat the close" was mostly wrong on those picks**: our easier line was compared with the main line's close. Fixed, so the Record's
  closing-line numbers change.
- **College touchdowns:** the 943 we posted said 42.1%, hit 45.6% and needed 50.7%, -85.9u. The chances were honest; the prices were
  too short. This replaces "decide before next season" (item 8 above) with a reason: the price, not the forecast.
- **College backs:** once form and defense are counted the spread still adds .65% of rushing yards a point, up to ten points (five of
  five seasons held out). In the NFL it adds nothing (+.07%, error .13). Written into docs/NEXT.md; not built.
- **A bowl's missing price is the news:** 28 of 31 healthy leaders no sportsbook had a price on did not play. An ordinary bowl loses
  23.1% of first men, a late-season week 12.1%, a playoff game 7.1%. (Corrected 29 December, evening: the fair count is about 24
  of 27, because a bet on a man who does not play is voided and leaves no price in our file. The report now says "about nine in
  ten", which both are.)
- **Hockey goalies:** 11 of the 14 we called confirmed on 28 December were only listed as probable. When the first
  goalie started the night before, the other one plays 81% of the time.
- **College basketball's injury list is empty**: all 826 settled college picks were made without knowing who was out.
- **Our umpire number is four to ten times too strong** in baseball, and the picks it made still won (+23.3u on 376). Left alone.

### Tried and flat (do not build again without new evidence)

Thirteen ways of making a game's three parlays differ; 26 NFL, 15 college and 15 hockey ways of choosing scorer pairs, and seven more
in hockey; a second NBA model for the order; the same man night after night; about forty inputs for NBA minutes; hockey goalie saves,
third game in four nights, holiday break and trip length; conference play and first-year men in college basketball; baseball's
box-score check; choosing the Pick of the Day by price instead of by chance (292 league-days, four ways, none stands out).

### Left to do after this

1. Read the safer version's real prices in mid-January. The Record's three- and two-leg cards say how they did beside the same
   parlays as posted (`parlayledger.safer_record`).
2. The three Most Likely switches and hockey's long shots: ask the owner one at a time.
3. `gameparlays.script_need` still says a receiver wants his side behind, and it chooses between parlays. The switch is built and off
   (`QB_CATCH_ANY_SCRIPT`): over 162 football games since 16 November 36 would have had other parlays, +38.5u against +9.5u at the
   legs' own prices, better in 95 of 100 reshuffles, part of it luck. It waits for the owner's word.
4. A bowl quarterback can be called the confirmed starter because he started the last game, in the same report that says he may sit.
5. The hockey matchup card still shows last night's goalie while the report names the other man.
