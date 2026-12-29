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

**Changed the same evening (29 December, 00:50 UTC).** The owner wants three of each on every report: "there should always be
3 2leg td parlays and 3 3leg td parlays and 3 3leg player prop parlays and 3 2leg player prop parlays in the game reports". So
`QB_ONE_PAIR`, `QB_FEWER_PARLAYS` and `QB_NO_BOWL_TD` are off again, in every league; the other rows stay on. The numbers
below are for every rule on, so they no longer describe what posts.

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
