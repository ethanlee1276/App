# The December 2026 audit: the hand-off file

The brief is `docs/QELLYS_FULL_AUDIT_PROMPT.md` (8 December 2026): every model in every sport, more winning picks,
measured as **wins above price (WAP)**, plus a visual audit, a code and speed audit, and new features. This file is
what a later session picks up from: what was in flight, what is finished, the order the rest runs in, and every
hypothesis with its pre-registered bar and its result. A failed idea stays written down as failed.

The owner is Zeno in anything a reader sees. Nothing in this file is reader copy.

---

## Where each session stopped

**Session 1 (8 December 2026, evening).** Section 0 read and in-flight work closed (below). Section 1's scoreboard
built and tested (`homecheck.py scoreboard`, engine/scoreboard.py; docs/RUN_NEXT.md 00v, step 1106): waiting on its
paste. Next: the three shadow logs, each pre-registered below before it logs a row.

**Session 1, night.** Section 1 built and pushed: the scoreboard, the shadow book (S1 Likely POTD, S2 gap log), the
desk's ticket prices (S3), the gap test, the census split, the ranks check, `mapcheck --summary`. Section 2 under
way: the sweep instrument (rendercheck.py --sweep), its fixture board, the pinned every-phone test and the nightly
WebKit job; fixes for the signed-out desktop bar, the page's floor (layout shift) and a thumb's reach on a touch
screen; docs/VISUAL_AUDIT_2026-12.md. Interrupted (rightly) by three reports from the owner, fixed and pushed the same
night (below, "Found along the way"). Next: finish section 2's write-up and commits, then section 3
(docs/SPEED_2026-12.md), then section 4 sport by sport.

**Session 1, late night to 9 December (about 01:30Z).** Sections 2 to 11 written and built; every read waits on the box.
Section 4: an audit per sport (docs/MODEL_AUDIT_<SPORT>.md, eight leagues), each with its fix list, the first fix
the same everywhere: Most Likely picks priced above our own chance lose in every league, so H8 re-tiers them
(`homecheck.py withinfirst`, engine/withinfirst). Section 5: docs/PARLAY_AUDIT_2026-12.md, `homecheck.py tickets`
(engine/ticketaudit: H9 the Top tier over-claims, H10 the lock holds), and an uploaded slip now prices its posted
ticket (engine/slipquote, `price_basis` 'slip'). Section 6: docs/POTD_AUDIT_2026-12.md (37-39, −6.64u; the NHL named
one on 1 of 26 slates). Section 7: docs/SIMS_REPORTS_AUDIT_2026-12.md, `homecheck.py signals` (engine/simsignature:
H5, H6), and the self-check now reads the report picks, their parlays, the SGPX and the sim against each pick
(engine/contradictions). Section 8: docs/METHODS_2026-12.md, H11 to H18 registered. Section 9: docs/IDEAS.md scored.
Section 10: docs/DATA_CANDIDATES_2026-12.md. Section 11: the Record says the parlay and SGPX units are at our take
price (01b344e4), as do the main record's total, the masthead's promise and the report calendar (2845fac6: the
masthead had said "every pick journaled at its real book price" over a total holding them), and every product page leads with its own line in the Record's words, from the Record's own
numbers, saying "Losing over this sample." where it is and naming what is up at real prices (499018af,
engine/ledger.product_lines, js/prodline.js). The owner's Live page report was built first (c522864d, gate 1258).
Then, the same night: method 4's first half as a read (`homecheck.py blend`, H14, 988c014e), method 6's first half
(`homecheck.py newslag`, H16, e9f7d776), the alt rung logged in shadow (S4, H17), idea 12 built (Ask cuts the record by rest, side, price and book,
f57340fc), and the NFL teammate tables refitted on the box scores re-fetched 8 December (fourteen cells, none by
more than .008, inside their errors; a card's percent now read off the multiplier printed beside it, 00849371).
That refit is the one change to a number a pick uses; every other pick-side change is registered (H8 to H18) and
waits on its forward read. Next: the box's paste of RUN_NEXT 00v and 00w (now seven reads: withinfirst, tickets,
signals, blend, newslag beside the four of 00v); then the fix lists in the order those numbers give, H8 first.

**Session 1, 9 December (about 02:00Z to 03:10Z).** Three reports from the owner came first, each fixed and pushed (gate
1264, 349469c3, 03:01Z): the plans, sign-up and Features pages name every product (Over/Under, Sim Games, the reports
and Best Parlays, SGPX, the long shots, every bet live; 2a721b57), and the FanDuel and DraftKings marks on the NBA
parlays and SGPX were wrong both ways, root cause found and fixed (the row "(9 Dec) The NBA parlays and SGPX marks"
below; 9445ffcd, 349469c3): FanDuel's Your Way, a book's kinder number, the NBA's same-player-unders rule, ladders the
pull doesn't buy, and the rank reading the same marks so no NBA prop is dropped. The audit then picked up where it
stopped: all eight methods' first halves are built as read-only box reads, each pre-registered (H11 `shrink`, H12
`residual`, H13 `scripts`, H15 `closes`, H18 `ratings` this session, beside H14 `blend`, H16 `newslag` and H17's S4);
section 9's next ideas built (4 the safer line on Edge picks, 11 the week's note atop What's new, 10 a member's edge
map; 6 found already built), and the refusal log the parlay row asked for (a9ac207f). Those ride gate 1265. Next: the
box's paste of RUN_NEXT 00v and 00w, now twelve read-only commands; every measured claim waits on it, and the fix
lists go in the order its numbers give, H8 first.

**Session 1, 9 December (about 03:10Z to 03:50Z).** Gate 1265 pushed a9ac207f (03:18Z). Section 9: idea 7 (a followed
ticket's leg slipping away pushes once, saying why; a7e75748) and idea 13 (the owner's social kit on the desk: a
league's Pick of the Day, a win from the latest night and the week book by book as 4:5 posts, a 9:16 reel cover that
never shows a pick, branded Qellys Book, signed Zeno, @Zenos_props; 023b54a9). The Bet it sheet now says why FanDuel or
DraftKings won't take a ticket (5d0fc81e), and the heartbeat counts each book's marks per board (b0a7109f). Section 10:
the two candidates that need nothing new are built as read-only box reads, each registered before any run: `altitude`
(869e9eac; NBA visitors at Denver and Utah against the market's number, by the visitor's rest, the earlier seasons
judged on the later) and `crews` (6bfa3e5f; a basketball official's past excess over the league's recent miss on
the total, summed over the crew, walk-forward a night at a time, judged crew against crew within each night). The rest
of section 10 needs a fetch or terms read first (FTN's licence, CFBD's terms, the prediction markets' prop lists, the
NBA's assignment page), so nothing more is built there. Section 9's remaining ideas wait on reads (1 and 5 on H5 and
H6, 8 on H15) or score below 1 (2, 3). Leading with the numbers that went the wrong way found one the 8 December
scorecards had left out: the Long Shots, whose NBA first-basket picks said 11.2% and landed 5.7% over 261 (-8.51u);
H19 registered and its read built (`longshots`, engine/longshotread), the NBA's fix list item 5. Next: the box's
paste of RUN_NEXT 00v and 00w, now fifteen read-only commands; every measured claim waits on it, and the fix lists go
in the order its numbers give, H8 first.

**Session 1, 9 December (about 03:50Z to 06:00Z, the owner asleep: "keep working on the audit").** Gates 1268 to 1271
pushed and live: bcd8c28c (04:06Z), 8de7fc4c (04:28Z), e1affb9d (04:58Z; gate 1270 was stopped by a container restart
before it pushed and its commits rode 1271). Shipped in them: H19's read (`longshots`) and every sport's Long Shots line
on its scorecard; idea 1, every Sim Game saying how each of its picks loses (engine/losepaths; H20 `losepaths` reads
whether a pick whose likeliest script loses it is weak); section 5.7's one-story tickets in shadow (H21, `stories`);
H3 run here for the NFL (tackles plus assists held on a negative binomial in all ten judged seasons; receptions nine of
ten, so not by its bar) and S5 pricing both shapes in shadow; section 7's report top line (each report opens on how its
kinds of read have done) and the heartbeat's contradiction counts; S6, every Most Likely pick kept with its four reads
for H6 as the brief wrote it. Then, in gate 1272: section 2's last automated checks in the sweep for good (emoji, markup
and missing-value leaks in text and `::before`; faint icons and pictures under 1.5:1, the light theme's asset errors;
the keyboard walk, no sign of focus, focus on something unseen, traps; drift between pages), each proven on a planted
page beside its negative control, and their first full sweep (sweep H, 740 pages, docs/VISUAL_AUDIT_2026-12.md: no
high finding, no faint mark in either theme, no trap; fixed from it the "Season" label at 320, the Record's range
buttons' face and four places a missing number could print "NaN%" or "undefined"; three findings were the instrument
and were corrected in it; the keyboard walk runs in Chromium only, so the nightly WebKit job cannot read Safari's Tab
setting as a trap); the UFC page's record line with its swing, and every product line under
100 settled saying how far one standard error moves its units (MODEL_AUDIT_UFC fix 3); section 3's silent-failure sweep
run again (73 quiet swallows, most telemetry; the kept-sim save now says when it fails, and the bug scan reads the sim
build's log and lists fit stores not refitted in 35 days), the two season tables pinned against each other; the NFL
audit's referee row corrected to "measured and refused". Measured and not shipped: a boot-time home deck to cut the NHL
board's desktop layout shift (0.078 before and after on a throttled CPU; the 0.35 to 0.48 readings appear only with
three browsers loading the box at once), reverted. MLB's per-rule switches (its fix 6) stay the off-season job. The
night's report for the owner is docs/AUDIT_2026-12_REPORT.md. H22 registered (college basketball's and hockey's SGPX
land far under their claim) and H23 with its read (`crossed`: whether the picks posted against their own projection
win less above their price). Gate 1272 stopped on a typography test that pinned the signed percent's old text (the test now reads it, 88dd8c0a), so its commits ride gate 1273 with the Live tab's fold (04ad1243: a redraw folds its long headings before it is painted, the tab's shift 0.09 to 0.11 on a phone before and 0.002 at most after), and in gate 1274 the NHL dashboard's 1,100 px jump on a busy machine, reproduced under the gate's own load and traced: the home deck had been deferred with the Edge page's block since 1 November (56c97847; 0.33 to 0.35 before, 0.004 after). The signed-out shift left is the paywall hiding the top bar: the owner's decision. Then 200%, the brief's last unmeasured shape, in the sweep for good (40c2944f: page zoom on three desktops, text zoom with `--text 2`, foot cuts): page zoom holds on every page; its keyboard walk found the open More sheet letting the keys into the page under it (fixed, 6447a074) and misread a date field and a swatch (corrected, 8f569012); text zoom alone pushes the desktop top bar past the screen and pans the sign-up wall 16 px (both written up, the owner's). Next: the box's paste of RUN_NEXT 00v and 00w (now nineteen read-only commands, the
boards' own contradictions among them); every measured claim waits on it, and the fix lists go in the order its numbers give,
H8 first.

The taste pass on a phone (9 December, from 07:45Z; gates 1277 and 1278): a full-page read of a game at 390 found
"+NaN% EV" on its Edge picks, which the leak check had passed by (it wanted a space before a value that never
arrived, not a sign: widened, 00aaf28c) and the pill now signs its own number (147647ed). A Sim Game held sideways,
played locally off the engine's own test fixture into the sweep's data: its court was never seen whole on the page
and its Full screen did not hold (the court is drawn again at every play; Chromium's full screen left 0.12 s after
the press; an iPhone has none for a page's element). The court and the rink now fill the window and hold through
every redraw (d6b877a7, its test's control showing the old way lose full screen at the poll). A game page on a 390
phone reaches its jump row 1.6 screens down and its Edge picks 3.9: queued for the owner (DESIGN_QUEUE), since the
money panel above it is the owner's and the change is one of hierarchy.
Then the brief's landscape keyboard (gate 1279): every form field focused with an iPhone's keyboard taking the foot
of a phone on its side stands in view; the pass found Bet it and a player's peek letting the keys walk the page under
them (the More sheet's fault again), and all three sheets now hold the keys through one helper (f163171a, e6441c49);
a player's game log, his charts and the level-up card use it too (b81d5a28, 1fd956be). The first visit's tour, the
one left, holds them too (9b13a359).
After 10:00Z (gates 1280 and 1281): the settle pass grades only when something it reads has moved (26ed37ce; 203 of
220 sampled passes had graded nothing, 26 to 75 s each), hockey's ice-time width read on new games (77.5% of lines
inside the range, 246889dc), the cache sweep (nothing to fix, b1e57541), and the speed doc's second open item built:
the football board leaves every priced player's logs out, half its bytes, and his page asks for his own (d68251b5).
The Record's file by tab stays open, measured: a large change to the page every reader checks, not one for unattended
hours. The settle wait read live (68.0 s for its first pass, then 0.5 and 2.0 s), and two of an idle pass's other
costs follow it: a fight pick asked about from its card's day (308954c5) and the week's re-settle with the grade
(9c467a64); the parlays and the first scorers left, each with its reason in the speed doc. All live at 12:04Z
(8a750a34): the NFL board 354 KB where it was 1.47 MB, the re-settle 0.0 s on idle passes. The nightly code-health
run pushed b3e25f5d to the same branch at 12:05Z; gate 1284 refused to push over it, and it was merged (e7cf356f) and
gated again (1285). Two writers share this branch while the nightly runs: a gate's ancestry check is what keeps them
from overwriting each other.
After 12:40Z, the two checks scheduled for later today, run early on the live site (gates 1286 and 1287). The books:
of the picks settled on 8 December, 64 of 93 NBA and 55 of 90 NHL named FanDuel or DraftKings, against 35% and 46% the
two days before. 8 December was the rule's first day (live 15:54Z), and the journal keeps a pick as first posted
(ledger.log_most_likely: one pick, one row), so the morning's postings kept their books. The public list carries no
posting time, so 9 December, the first day posted wholly under the rule, is the proof: read on 10 December at 13:40Z.
The Sim Games' records: every league with games carries its final-score line on the heartbeat (the NFL [14, 0, 1, 6],
college football [9, 0, 1, 4], the NHL [51, 2, 24, 43], college basketball [194, 1, 2, 85]) except the NBA, whose pass
on its night off noted "no board" and returned before grading anything; it now grades like the "no games" pass
(9d58a179, with its test and control). College basketball's sit draw read at 18 games of the 40 registered: written
into docs/SIM_DATA_AUDIT.md 2, nothing moved on it, re-read on 11 December. The live check: nothing bad; four to watch
(the box's load and disk, which are the owner's; ESPN's other address, handled; a restart's first build).
The whole audit, section by section with every commit: docs/AUDIT_2026-12_CHANGES.md.

---

## 0. What was in flight, and where it stopped

Every item reached a clean stop: no VERSION half-bumped, nothing ungraded.

| Item | State |
|---|---|
| NFL Sim Games | VERSION 31 (first down by the field, the uncharted throw inside the 5, the calls' start, each back's projected carries) live 21:17Z with 393271fe; VERSION 32 (third down sacked, caught and thrown to the sticks as the league's) live 21:43Z with f0ce7ce6. Open, measured and written in docs/SIM_DATA_AUDIT.md 2c: a third-down catch from 6-12 out scores 42% (the league's 52%), first-half field goals tried 0.82 a side (0.75); the half's last long kick left (about 0.03 points a side). |
| College basketball's next sim version | Waits on version 8's read at 40 games (scheduled check, 9 December 14:20Z), then the free throws' level and the whistle together in one replay (SIM_DATA_AUDIT 2g). Not started, so nothing is half-built. |
| Hockey sims | Ice-time width learned 2.15; its tails read on games graded from now (same check). |
| SGPX in every sport | Live (41db32ba and after; NBA and NHL boards carry `sgpx`). |
| The main books | FanDuel and DraftKings on every board since 8 December (RUN_NEXT); the gap the 8 December check-in found (hockey's goal scorers shopped and picked at any book; the first-scorer pick took the field's fallback) fixed in 7ba99278 with tests/test_every_long_shot_board_takes_fanduel_or_draftkings.py. The first night's settled NBA and NHL picks are read on 9 December 13:40Z. |
| The Record page | One number, a table of its four parts and six tabs, live (5c1b1b27, e354ffb8). |
| Double-doubles and goal scorers | Counted on the heartbeat (`boards.nba.doubles`, `boards.nhl.goal_scorers`; 393271fe): the first night read 41 players priced and 4 picks (NBA), 364 and 7 (NHL). |

## 0b. What the reading said (the parts that steer this audit)

* **STRATEGY.md.** The market is the prior (`temper_edge` shrinks the model half way to the de-vigged price and caps
  a credible edge at 10%); CLV is the early scoreboard; volume before efficiency; every exciting small sample has
  vanished at 3-6 times the data. Killed with cause, not to be re-run: confidence-gated picks (grades do not rank),
  a 45% last-two-games weight, public-money feeds, coordinator and coverage engines (paid data), live betting.
* **README.md.** A prop's hit chance is a normal curve, `P(X > L) = 1 - Φ((L - μ)/σ)` (betting.py). That is the
  shape section 4.4 tests against count fits. The stake is a price ladder (engine/staking.py); Kelly only vetoes.
* **engine/likely.py.** The model ranks well and prices badly: who scores a touchdown AUC 0.721 (22,099 NFL player
  weeks), who clears the line 0.76 rushing, 0.77 receptions, 0.73 receiving, 0.69 passing; where the market is wrong,
  AUC 0.468 (noise). `likely.admissible`: a chance of 30% or more, a real price no heavier than -250, within 10
  points of the book's de-vigged figure, and a market only once its AUC is measured.
* **docs/SELECTION_CORRECTION.md.** engine/selectionfit applies one downward log-odds shift per sport (a level
  error of about 12 points on the selected population), only when a chronological 70/30 hold-out improves both the
  gap and the Brier score.
* **docs/PICK_OF_THE_DAY.md.** The pick is a game-market disagreement with a sharp book, ranked on its witness
  before its edge, inside a band whose payout floor is 0.70 units (-142). Still open in its own words: never replayed
  over a real sample; no game-market alternate ladder.
* **docs/PARLAY_MODEL.md.** Three legs at most, two preferred; independent legs are strictly better as singles
  (0.3); a parlay is justified only by correlation the book underprices, a true cross-game product, a promotion, or
  account camouflage. engine/legfit already pulls each league's legs toward the book's fair chance (the NFL's 3-leg
  legs hit 13 points under the chance given them, college's 6).
* **docs/LIKELY_GAME_LINES.md.** Unders are allowed on the same bar (an AUC is symmetric under the complement).
* **docs/IDEAS.md.** A feature earns a place only if its numbers come from data held or legitimately fetched.
  Measured and refused, not to be re-run: NFL referees against the closing total and spread (7,340 games, held-out
  correlation -0.02 and -0.01); team volume from the line (0.5-1.5% better, already in the script step).
* **docs/DATA_SOURCES.md.** ESPN, the NHL's and NBA's CDNs are unofficial; stats.nba.com tracking refused (403,
  terms non-commercial), parked; BALLDONTLIE client built, off until a key and a latency verdict.
* **The labs (NBA, NHL, CBB, WNBA).** Each lists "measured, and not built" sections: read before proposing any rule
  in that sport.
* **docs/DESIGN_QUEUE.md.** One item per commit; measure the before on the same instrument (serve `git show HEAD`
  on a second port); sweep every sport; check `::before` content, not only text nodes.

## 0c. What this build environment can and cannot read

The audit's numbers live on the box (`data/history.db` about 10.7 GB, the full journal). This environment holds a
573 KB history.db, a 73 KB ledger.db, the NFL's play-by-play 2017-2026 (nflverse, `data/cache/pbp_*.csv`), FTN's
2026 charting, NGS and PFR files, and the NFL player stats. From the live site it may read only, paced and with its
own agent: `/data/heartbeat.json`, `/data/record.json`, `/api/record/bets`, `/data/nba.json`, `/data/nhl.json`,
`/data/recommendations.json` and `/data/live_*.json`. So:

* **Box numbers come from a box command.** Every measurement on the journal, the parlay tables or the basketball and
  hockey history ships as a read-only `homecheck.py` subcommand with its test, listed in docs/RUN_NEXT.md with what
  to paste back.
* **A first read can come from the public settled list.** `/api/record/bets` pages the headline books' settled
  rows (POOLED_BOOKS: the staked picks, Most Likely and the one board's picks; 20,666 rows on 8 December) with our
  chance (`hit_prob`), the price, the close and CLV, but not the de-vigged price (`fair_consensus`). A read off it
  states that its "price said" is the posted price de-vigged at an assumed margin, and it is a first look, never
  the measurement of record.
* **The NFL player stats here were fetched again on 8 December.** nflverse's corrections to 2022-2025 move the
  measured teammate-step multipliers (engine/matefit, `teammates.EFFECT`) by 0.006 at most, so
  tests/test_every_input_reaches_the_most_likely_number.py fails here on the third decimal (the gate, without the
  files, skips it). Left as shipped: section 4's NFL audit refits it with the rest, held out.

## 1-11. The order

Section 1 first because shadow tests need games to pile up (and because nothing is tuned before the scoreboard is
read). Then in the brief's order, with one exception: a truth fix the brief names (parlay units labelled "graded at
our take price") ships as soon as it is built, because the page states it today as if it were money.

1. Scoreboard (`homecheck.py scoreboard`) and its RUN_NEXT entry; the three shadow logs (Likely POTD, gap buckets,
   SGP quotes), each pre-registered below before it logs a row.
2. Visual audit (device descriptors, WebKit, themes, member and signed-out, reduced motion, PWA, 200% zoom):
   docs/VISUAL_AUDIT_2026-12.md, permanent browser tests for the worst classes.
3. Code health and speed: docs/SPEED_2026-12.md.
4. Model audit, one docs/MODEL_AUDIT_<SPORT>.md each, ranked fix list; the gap test (4.6) and the unmeasured
   markets (4.7) first, as the brief ranks them.
5. Parlays and SGPX: real quotes, fewer and shorter, joint calibration, leg killers.
6. Pick of the Day: the Likely POTD in shadow, backtested on the whole Most Likely history first.
7. Sim Games and game reports: SIM_DATA_AUDIT to the end, the Smith-Njigba signature, confluence, report kinds.
8. Methods, each aimed at one of the brief's six thin places, pre-registered and in shadow.
9. New features, scored in docs/IDEAS.md by value per unit of work.
10. Data candidates, each with its terms and one held-out test.
11. Each product's page leads with its own line in the Record's language.

## Hypotheses: pre-registered, then measured

Each row is written before its data is read. The bar is the brief's unless it says otherwise: a held-out read by
date, WAP with a 95% interval by price band, units at real prices, and no product's units falling.

| ID | Hypothesis | Instrument | Bar to adopt | State |
|---|---|---|---|---|
| H1 | Modest positive gaps (our chance above the price's by 0-10 points) on markets with a measured AUC of 0.70 or more win above price | Most Likely and staked journal by gap bucket, market and AUC, selection-corrected (4.6); the gap log (S2) going forward | Positive WAP held out in the +0 to +5 or +5 to +10 bucket, interval clear of zero | History: `homecheck.py gaptest` (engine/gaptest), waits on the paste; forward: logging (S2) **Read 9 December night (00v's gap test), history only: nothing passes.** H1's own cell (0 to +10 on markets at AUC 0.70 or more) holds 3 picks in all. The NHL's 0 to +10 at AUC 0.60-0.70: WAP +12.4 ±10.4 on 83, positive in both halves (+12.0 ±14.4, +12.8 ±15.0), the lead to watch; the NBA's -5 to 0 (our chance under the fair): WAP -27.6 ±20.0 on 24. Forward (S2): 567 settled; the NHL's passed-over 0 to +5 rows +BE -8.4 ±5.2 on 313 (the board was right to pass them). The test waits on the NBA's buckets at 400. |
| H2 | A Likely POTD (top Most Likely pick inside -200..+120, most signals agreeing) wins above price where the current POTD does not | Backtest on the whole Most Likely history, then shadow beside the POTD (6) | Positive WAP and no fewer units than the current POTD over the pre-registered sample (S1) | Logging (S1); replay waits on the paste. **Replay read 9 December night:** the rule beats the Pick of the Day on the same days in six of seven leagues by +BE (NBA +9.5 ±13.8 on 46 against -13.4 ±20.7 on 22; NHL +8.9 ±13.2 against -36.4 ±43.0; CFB +3.5 ±12.6 against -10.4 ±24.2; NFL +4.3 ±15.1 against +3.4 ±27.9; CBB +19.4 ±24.7 against -3.1 ±39.7; WNBA +8.2 ±23.0 against -49.3 ±69.3), MLB the exception (+0.7 ±15.0 against +10.2 ±29.4). No interval clear and most replayed rows carry no fair, so it is description; S1 decides at 120 settled (3 now). |
| H3 | Count shapes (negative binomial, zero-inflated) beat the normal curve at half-point lines in low-count markets | Held-out log-loss at the real lines (4.4). For the NFL, built and run 9 December: `homecheck.py shapes` (engine/shapeheld), nflverse's weekly stats, each player's game after his third, the board's normal against a negative binomial of the same mean and spread (fitted on the seasons before), at the three half-point lines around his projection | Lower held-out log loss with the interval clear of zero in every judged season, per market | **Run here 9 December on 2016 to 2026 (ten judged seasons). Tackles plus assists: HOLDS, the count better in all ten (+4.8 to +11.0 thousandths of log loss a line, every interval clear). Receptions: better in all ten but clear in nine (2024 +3.0, interval -0.2 to +6.2), so not by the bar written before the run. Carries: mixed (two of ten clear). Pass attempts and completions: the normal's (the count worse in 2017 and 2024, clear). Next: tackles plus assists priced on the count in shadow first (S5, the board's own mean and width, its calibration refit beside it); the switch is the owner's.** The NBA's and the NHL's are the box's (EXP-008, EXP-009) S5, forward: 199 open, 0 settled (00v). |
| H4 | Markets refused for "no measured ranking yet" rank as well as the measured ones | Each market's AUC backfilled from history (4.7) | AUC measured; a market joins only through the existing bar | Census split (1d063f19); `homecheck.py ranks` waits on the paste |
| H5 | The Smith-Njigba signature (the sim's median across the line from the price's side, the matchup agreeing) wins above price | Every past pick with the signature (7): `homecheck.py signals` (engine/simsignature), the market's side from its de-vigged fair at pick time; the journal keeps no matchup read per pick, so the sim-against-market part alone | Positive WAP held out | Read built 9 December; waits on the box's paste (RUN_NEXT 00w) **Read 9 December night: no.** The signature (the sim's side, the market's other) on 22 picks: WAP +4.1 ±20.8, against +3.9 ±4.2 for the 517 others with both reads. Only 3,466 of 36,572 settled props have their game's sim kept (from about 8 November), so it reads on forward; nothing is built on it. |
| H6 | More independent reads agreeing means more wins above price | WAP by confluence count (7): `homecheck.py signals`, three reads the journal keeps for every pick (the projection, the sim's median, the market's fair); the line's move, a sharp book and the prediction markets are not journaled per pick | WAP rises with the count, held out | Read built 9 December; waits on the paste. From 9 December S6 keeps each Most Likely pick with four more reads (the projection, the price, the matchup, the script) for the brief's own version, read forward in `homecheck.py shadow`. **Read 9 December night: no confluence signal.** Three of three reads agreeing: WAP +3.1 ±4.4 (462); two of three +9.4 ±12.8 (58); one of three +21.1 ±39.8 (6). More agreement is not more WAP here. S6 (the brief's four reads) reads at 2,000 (88 open). |
| H7 | Two-leg tickets and SGPX from the day's strongest legs beat three-leg single-game tickets on hits and real-price units | Parlay tables by kind (5): the scoreboard's parlay lines (`homecheck.py scoreboard`) by kind, with the quoted tickets' units kept apart from the take-price ones (S3) | Better on both, at real or estimated prices | Instrumented: on hits the record already answers (two-leg 41% to 47% against three-leg 25% to 35%, docs/PARLAY_AUDIT_2026-12.md 5.3, and Report Picks says each kind's hits); the units half waits on real prices, read once a kind has 30 quoted tickets at a book (S3) |
| H8 | On the one board, the picks priced above our own chance (step AIW's "Priced above our number") win less above price than the rest of their tier, so moving each one tier down makes Top pick and Strong win more above price; the list itself does not change | `homecheck.py withinfirst` (engine/withinfirst): settled board rows by league, tier and price side; each tier as it is and re-tiered, WAP against the market's fair and against the price's break-even, units (section 4) | Forward rows (days from 9 December 2026), all leagues pooled, until Top pick and Strong hold 1,000 settled rows together: the re-tiered Top pick's +BE WAP above the current one's, and inside each of those two tiers the within picks' +BE WAP above the above picks' with the difference's 95% interval clear of zero. History's later half is read beside it as description. The change is the owner's call (it revises step AIW's "3, C") | Registered 9 December 2026, before the read was built. Generated from the public record's by_price split over the whole record, which is in-sample, so that split is not evidence for it The owner said yes on 9 December: the switch is built (8dea3c22) and turns itself on the day the test passes; `homecheck.py withinfirst` says its state. **00w read 9 December night:** forward 0 of 1,000. History's later half (description) leans H8's way in every tier, none clear: within less above, +BE, Top +1.0 ±4.9, Strong +3.1 ±3.7, Worth a look +3.5 ±3.6; Strong re-tiered +0.7 ±2.0 against -1.8 ±1.6 as it is. |
| H9 | The Best Parlays page's Top tier over-claims: its tickets hit below the chance we gave them, while Strong's hit at or above theirs (the class check asks for the likeliest legs, the heaviest-priced) | `homecheck.py tickets` (engine/ticketaudit): the tickets kept at the start by the tier they wore, by kind and league (docs/PARLAY_AUDIT_2026-12.md, 5.5) | Forward (games from 9 December 2026), every league and kind pooled, at 150 decided Top tickets: Top's hit less said below zero with its 95% interval clear of it, and Strong's above Top's. Then the class check is the owner's to change, shadow first | Registered 9 December 2026 before the read was built. Generated from the public record (50 of 131 Top two-leg tickets against 48% said), in-sample The owner said yes on 9 December: the alternative class check (a two-leg ticket Pop or better, as a three-leg one) is journaled beside every ticket's tier from that day (`tier_h9`, 4420f8fc), and the page switches to it only when H9 holds and the shadow's Top beats the page's; `homecheck.py tickets` says its state. **00w read 9 December night: miscounted, fixed.** Its 67 of 150 forward Top tickets included the NFL's whole season: an NFL ticket is dated by its week ("2026-W14"), which sorts after every December date as text. a9547601 dates each ticket by its calendar day (parlayledger.ticket_day); the count restarts with 00z. |
| H10 | The lock (step ABB, 21 November: a posted ticket is posted again exactly as posted until its start) keeps what was posted: the versions replaced before their start, which lost before the lock, stay rare | `homecheck.py tickets`: kept against replaced by league and kind, before and since the lock, and by hours before the game's last kept version | Forward, at 300 decided tickets: replaced versions under 5% of them | Registered 9 December 2026; reframed the same night once the lock was found (a first draft tested the replaced versions' loss, which is the pre-lock weeks' and already fixed). Generated from the public record (the NBA's replaced three-leg versions 17.0% against about 29.5% said, 323), in-sample. **00w read 9 December night: "fails: 187 of 868" withdrawn, the same artifact.** All 187 are NFL week-labelled tickets (70 two-leg, 106 three-leg, 11 scorers), read as after the lock; every other league reads 0 of 2,111 replaced since the lock (the read counts from 22 November). Corrected (a9547601); 00z reads it again. |
| H11 | Empirical-Bayes shrinkage toward position, role and team priors, at each stat's stabilisation point, prices better (method 1) | Per market, held-out by season on the box's box scores, at the real lines | Lower held-out log-loss at the real lines in every judged season | Registered 9 December 2026 (docs/METHODS_2026-12.md). Its first half built 9 December (early morning): `homecheck.py shrink` (engine/shrinkread), each stat's stabilisation point K fitted on earlier seasons and the next game's squared miss shrunk toward the position's mean against the player's own, walk-forward, by games played; waits on the paste (RUN_NEXT 00w). The second half, at the real lines, is built only where K helps in every judged season. **First half read 9 December night: holds for 89 markets** (shrunk better than the player's own mean in every judged season, most in games 1-3), **4 not** (the NFL's snap share, the WNBA's minutes, the NHL's starts, MLB's outs). The second half, at the real lines, is next for the 89. |
| H12 | A residual learner on each projection prices better (method 2) | The journal's settled picks with their features; the earlier half fits, the later judges | Lower held-out log-loss and WAP not lower, by market | Registered 9 December 2026 (docs/METHODS_2026-12.md). Its first half built 9 December (early morning): `homecheck.py residual` (engine/residread), one penalised logistic learner per league on the journaled reads (ours, the fair, the projection past the line, the price, the side; ours and the fair held at zero or above), fitted before 9 Dec and judged after at 300 picks a league: log-loss below ours, interval clear, units above break-even no fewer; waits on the paste (RUN_NEXT 00w). Per market, and features the journal doesn't keep (minutes, usage), are the second half. **00w read 9 December night:** waiting (NFL 11 of 300, the rest 0). History's later half, description: lower log-loss than ours in the NBA (-0.0027 ±0.0026), NFL (-0.0141 ±0.0068) and MLB (-0.0041 ±0.0027), but fewer units above break-even in the NBA (+25.7u against +78.6u) and NFL (-33.2u against -13.1u); worse in the NHL and CFB. |
| H13 | Script-conditional chances from the sims price the script-moved markets better (method 3) | The kept pre-game sims (engine/simrecord) beside the settled picks | Lower held-out log-loss on rushing, receiving and minutes markets | Registered 9 December 2026 (docs/METHODS_2026-12.md). Its first half built 9 December (early morning): `homecheck.py scripts` (engine/scriptread), the sim's own chance at each pick's line read off its kept p10/p50/p90 (every script in), stacked with ours per league and group (script-moved markets against the control), fitted before 9 Dec and judged after at 300 decided picks a group; waits on the paste (RUN_NEXT 00w). The kept sims hold three quantiles, not the scripts themselves: P(over given script) by script needs the sims to keep it, the second half. **00w read 9 December night:** waiting (0 of 300 in all five groups). History: the stack's weight sits on ours in every league but college basketball's (w 0.40), and no stack beats the better single source by more than 0.008 of log-loss. |
| H14 | A per-market stack of the projection, the sim, the market's fair and the prediction markets beats the best single source (method 4) | The settled picks with each source journaled | Lower held-out log-loss against the close, per market | Registered 9 December 2026 (docs/METHODS_2026-12.md). Its first half built the same night: `homecheck.py blend` (engine/blendread), our chance and the market's fair at pick time, one weight per league and market fitted on the one board's rows before 9 December (twentieths, 100 rows at least), the better single source chosen there too; a market passes at 300 decided rows from 9 December when the blend's mean log-loss is below that source's with the paired 95% interval clear of zero; the close printed beside it. Waits on the paste (RUN_NEXT 00w) **00w read 9 December night:** waiting (0 of 300 in all eight markets). History: the weight is 1.00 on ours in six of eight markets; the NHL's assists and the NBA's rebounds lean to the fair (w 0.25), each within 0.0002 of it. |
| H15 | A close-movement model's side has positive CLV, and posting at its time wins above price (method 5) | linemoves' snapshots, booksharp's leads, betclv | Positive CLV held out and higher WAP at the predicted time | Registered 9 December 2026 (docs/METHODS_2026-12.md). Its first half built 9 December (early morning): `homecheck.py closes` (engine/closeread), a penalised logistic model per league of the price moving our way by the close from what each pick knew when posted (gap, fair, hours to start, side, vig paid), fitted before 9 Dec and judged after at 300 picks with a close: AUC clear of a half and the likeliest third's CLV clear of zero, each third's WAP beside; waits on the paste (RUN_NEXT 00w). The timing half (bettiming) only if it passes; snapshots' own moves and booksharp's leads are not journaled per pick. **00w read 9 December night:** waiting (0 of 300). History's later half, description: the NBA's model ranks the moves (AUC 0.612 ±0.043) and its likeliest third beats the close by +1.61 points ±0.38 at WAP +5.6%; the NHL's ranks better (0.709 ±0.047), its likeliest third +2.81 ±0.43 at WAP -0.4%: a price moving our way did not mean wins. |
| H16 | Teammates' props adjust to injury news later than the player's own; picks inside the window win above price (method 6) | injurylag's table and odds_history, per market and league | A measured window and higher WAP inside it, held out | Registered 9 December 2026 (docs/METHODS_2026-12.md). Its first half built the same night: `homecheck.py newslag` (engine/newslag), the teammates' lines timed against each OUT or DOUBTFUL filing (the man's team from his own log, his teammates from the team's logs that season, one book a market), the median minutes to the first move and how often the market moved first. The WAP half is built once it shows a window. Waits on the paste (RUN_NEXT 00w) **First half read 9 December night: a window in the NBA, none in the NFL.** The NBA's teammates' lines moved a median +18 to +115 minutes after we saw an OUT or DOUBTFUL (points +24, PRA +18, threes +21; the market first on about a third); the NHL's within minutes (+4 to +15); the NFL's yardage lines had moved hours before we saw the filing (receiving yards -471 minutes), so that window is the market's. **Its second half registered and built 10 December 2026, before any pick was read against a window:** in the NBA, each teammate line that moved after we saw the filing opens a window at our first sight and closes it at the first moved quote; a settled pick on that market, counted once at its first posting, is inside if posted in the window, after if posted at or after the move within a day of the filing. The test: picks from 10 December on, read at 150 decided inside a window; it passes when the inside picks' +BE beats the after picks' with the difference's 95% interval clear of zero, and then a teammate's pick is posted on sight of the filing, in shadow first, the owner's call. History before 10 December prints beside it as description, split by whether the pick's side went the line's way. `homecheck.py newslag` prints both halves (00z). |
| H17 | The alt rungs where our curve parts from the market's win above price (method 7) | altcurve's ladders beside the settled bigger lines | Positive WAP on those rungs, held out | Registered 9 December 2026 (docs/METHODS_2026-12.md). The journal never kept the rungs, so it logs from this push: S4 in the shadow book (below), read in `homecheck.py shadow` at 300 settled. 00v: 0 of 300 settled, 26 open. |
| H18 | Opponent-adjusted team ratings with recency beat the market's implied margins and totals (method 8) | Each sport's ratings (teamdex, cbbratings, nhl/xg) against the closes | Lower held-out margin and total error than the market's residual | Registered 9 December 2026 (docs/METHODS_2026-12.md). Its first half built 9 December (early morning): `homecheck.py ratings` (engine/rateread), one online opponent-adjusted rating (margin) and pace (total) per team, recency by the update rate K, every league; the market's number plus w × (ours − the market's), K and w fitted on earlier seasons, against the market's alone on the judged season (paired absolute error, 95%); waits on the paste (RUN_NEXT 00w). The league's own richer ratings (EPA, four factors, xG) against the same bar are the second half. **00w read 9 December night: withdrawn and corrected before any verdict.** Its "17 of 36 clear" were every basketball, hockey and baseball row, rated against the game row's spread, which those ingests store as 0.0 (a placeholder, not a pick'em). Football's rows, which carry a published close: the market wins every season (NFL and CFB, margin and total, w near zero, none clear). Corrected in 201a9ddc: the market is engine/gamemarket's (the build tape's closes for every league but football; a total only for hockey and baseball), and w walks forward through a season with no close before it; 00z reads it again. |
| H19 | The Long Shots' picks claim more than they land (the NBA's first basket said 11.2%, landed 5.7% over 261), so one log-odds haircut per sport and market, fitted on the nights before each pick, prices them better | The journal's settled Long Shots (category "longshot") in journal order, walk-forward from the 61st pick: `homecheck.py longshots` (engine/longshotread) | The haircut lowers the scored picks' log loss by 2 standard errors or more, pick by pick; fewer than 10 wins scored is "not proven yet". The kept and dropped picks' units are description only (a few hundred long shots' units are mostly noise) | Registered 9 December 2026, before any run; found leading with the numbers that went the wrong way (the 8 December NBA scorecard had left the Long Shots out). Only a hold puts the haircut in the Long Shots' pricing, shadowed first. **Read 9 December night: no.** The NBA's first basket: 265 settled, 6.0% landed against 11.1% said and the price's 8.6% (-7.85u), and the haircut prices them no better (-0.0 se, pick by pick). MLB home runs: 15.2% against 20.1% said (521); the haircut +1.0 se, not beyond noise. College and NFL first touchdowns: under 10 won, not proven. The Long Shots' pricing stays; whether to keep posting the NBA's first basket is the owner's call (REPORT section 0). |
| H20 | A pick whose game's likeliest script is a losing one for it (it loses more often than its own average there) lands further below our chance than the rest: the brief's "a pick whose losing path is the game's most likely script is a weak pick" (9.1) | Every Sim Game marks each of the board's picks on its game (engine/losepaths, `against_likeliest`, from 9 December); the graded sims keep the mark, its result, our chance and its price: `homecheck.py losepaths` (engine/losepathread) | Every league pooled, forward, at 300 marked picks graded: the marked picks' landed-less-said below the rest's with the 95% interval clear of zero. Then the filter runs in shadow (a marked pick a tier down on the one board), the switch the owner's | Registered 9 December 2026, before any mark was graded; the losing paths themselves ship as a note on the Sim Game page (idea 1), which prices nothing. 00v: no marked pick graded yet (0 of 300). |
| H21 | Tickets whose legs all win in the sim's likeliest game script come in more often than the tickets built the current way, on the same games (5.7, one-story tickets) | Every football, basketball and hockey sim builds a two-leg and a three-leg one-story ticket from its game's priced props (engine/losepaths.story: the legs that come in most often in the likeliest script, one a player, each leg's own chance 50% to 85%), kept with the pre-game sim, never on the page, graded beside the posted tickets: `homecheck.py stories` (engine/storyread) | Every league pooled, forward, by length, at 150 graded story tickets: their hit rate above the posted tickets' of the same length on the same games, the difference's 95% interval clear of zero. Units cannot be read (no price on a story ticket); the sims' own share beside each. Then built on Best Parlays in shadow first, the owner's call | Registered 9 December 2026, before any was graded. 00v: no story ticket graded yet (0 of 150). |
| H22 | The SGPX tickets in college basketball and hockey claim more than they land (CBB 2 of 17 against 31.0% claimed, NHL 4 of 16 against 41.6%), where the football SGPX land above their claim (CFB 31.5% against 24.6% on 200, NFL 39.5% against 28.7% on 81): the basketball and hockey SGPX joint credits its legs more than they earn | `homecheck.py scoreboard` (00v): each SGPX kind's hits, its legs' hits against what we said, what independent legs would have hit and the joint we claimed, by league, from 9 December | College basketball and hockey pooled, forward, at 60 decided SGPX tickets: hit less claimed below zero with its 95% interval clear of it. Then their SGPX joint is taken as independent legs (no correlation credit) in shadow first, and the legs' own claims are checked against their hits before any leg changes; the owner's call | Registered 9 December 2026 (05:19Z), found leading with the numbers that went the wrong way; generated from the public record's 33 tickets, in-sample, so not evidence for itself. 00v, the whole record (in-sample, description): CBB SGPX props 6 tickets, 16.7% against 22.0% claimed; NHL 7, 14.3% against 35.7%. The forward count reads at 60. |
| H23 | Picks posted against their own projection (an over whose projection is under its line, an under whose projection is over it: the boards' PROJECTION contradiction, college basketball's board at 12 on the heartbeat's first night) win less above their price than the rest | `homecheck.py crossed` (engine/crossedread): every settled pick with a projection, side and line in the journal, crossed as engine/contradictions reads it (an under at a small count's line within half a point spared), against the rest | Forward (days from 9 December 2026), every league and category pooled, at 300 decided crossed picks: their hit rate less the price's break-even below the rest's, the difference's 95% interval clear of zero. Then the boards stop posting a crossed pick, in shadow first; the owner's call. History by league and category is description | Registered 9 December 2026 (05:23Z), before the read was built; generated from the heartbeat's first contradiction count, not from any result. **00v read 9 December night:** waiting (2 of 300). History, description: crossed picks +BE -3.6 ±2.8 (1,145) against -0.9 ±0.5 for the rest (43,009), the difference -2.8 ±2.9: H23's direction, not clear. |
| H24 | College basketball's points rows that the Most Likely board refuses only for its market's rank (the walk's figure under 0.60: a trailing-average line, no context) win above their price | The shadow book's gap log (S2): category gap, cbb, pts, evidence "unranked", decided, games from 10 December 2026, our chance at the board's floor (likely.MIN_PROB) and the price no heavier than its cap (likely.HEAVIEST_PRICE); `homecheck.py livebar` (engine/livebar) | At 150 decided rows: hit rate less the mean break-even of their prices, its 95% interval clear of zero. A pass admits college points to the Most Likely board from the next build (likely.rankable), read on the shadow book's own grade and kept, never read again; a fail leaves the bar. QB_LIVE_BAR=off admits nothing | Registered 9 December 2026 (about 17:45Z), before any gap-log row was read; written from the owner's report that college gets no picks, the noon board's census (all 28 points props refused for the rank) and the looser-gates book's college points (44-17 at the books' prices; the NBA's points near misses 122-125 on overs), which is why it reads forward only. The heartbeat, 9 December 19:56Z: waiting, 0 of 150 decided rows (forward from 10 December). |
| H25 | College football's recruiting prior moves early-season ratings toward the results (section 10's candidate, the owner's yes): in weeks 1 to 4 the margin projected with it misses the final by less than without it | The results database's college games, 2022 to 2025, each season's first four weeks by the calendar (from its first game, a week 0 read with week one, through the Monday after the fourth Saturday; week one's Saturday the first with at least half as many games as the season's busiest), a game held twice read once; before each date the production ratings rebuilt from the games before it (gamerank.measure_cfb's leak-free table), the home field and the talent slope each fitted on the seasons before the one judged; CollegeFootballData's composite, blue-chip ratio, returning production and portal as attach_talent fetches them; `homecheck.py talent` (engine/talentheld) | Each arm against "without" (the ratings alone): "as built" (talent.apply_prior on the pooled rating, whose games include last season's, so its weight sits at the 5% floor) and "as specified" (talent.py's own schedule by this season's games, a quarter at none). An arm earns its place when its mean absolute error less without's is below zero with the 95% interval (clustered by date) clear of zero, pooled over the four seasons, and no season is worse with its own interval clear. The build changes (as specified in place of as built, or the prior off) only on the owner's word, next September | Registered 9 December 2026 (about 19:00Z), before any of its data was read; written while reading the build for the candidate, which found the as-built weight at its floor from week one. The weeks' definition corrected about 19:20Z, still before any read: it was ESPN's stored week numbers, and the seasons judged came off the mirror (engine/sources/cfbfastr), whose rows keep none. Not in the 00w paste; in 00z. |

## Shadow logs, pre-registered (section 1.2)

Written here before either log wrote a row. Both live in their own file beside the journal (`data/shadow.db`,
engine/shadowbook), graded by the journal's own settle pass every three hours, read with `homecheck.py shadow`.
Nothing on the site reads them, and nothing staked or fitted does: the calibration fit and the conformal intervals
read every settled journal row whatever its category, which is why these are not journal categories.

**S1. The Likely Pick of the Day** (category `potd_likely`; H2).
* Rule: each league's first row on the one board, in the board's own order (tier, then the matchup's strength,
  then our chance, so the most checks agreeing come first), priced -200..+120 at FanDuel or DraftKings, before its
  game, for a game on the day it is chosen, on a day the league names a pick. One a league a day, the first build
  that finds one (the Pick of the Day's own lock). One unit at its price.
* First: the same rule replayed on the journal's Most Likely history (`homecheck.py shadow`, the replay), read
  before any forward row is.
* Sample: the first 120 settled shadow picks, all leagues pooled; per league read as description only.
* Bar for recommending the switch (the call is Ethan's): pooled WAP above zero, and the shadow's units no fewer than
  the Pick of the Day's on the same league-days; both printed with their intervals. The band is tuned only after
  that, held out by date (the earlier half chooses, the later half judges).

**S2. The gap log** (category `gap`; H1, and H4's forward rows).
* Rule: every player prop a build offers the Most Likely board at a FanDuel or DraftKings price, our chance of its
  side 50% or more and within ten points of the market's fair chance for that side (the field's de-vigged price;
  the bet book's own where the card had no field, marked), before its game, once a prop a day at its first sighting.
  Each row keeps our chance, the gap, its bucket, the market's measured AUC then, and what the board did with it
  (shown, passed over, unranked).
* Sample: until the NBA's four buckets each hold 400 settled rows; other leagues are read as they fill.
* Test (H1): WAP in the 0 to +5 and +5 to +10 buckets on markets with AUC 0.70 or more. The earlier half of the
  dates picks which bucket and market group to test; the later half judges it, interval clear of zero. The shown
  and passed-over rows in the same bucket say what the board's own selection adds.
* Nothing ranks differently until the test passes, and then only in shadow first.

**S3. Real ticket prices** (section 5). The owner records a book's price on a posted ticket from the desk's Ticket
prices card (the newest open tickets with no price, each with its legs; POST /api/owner/quote, which writes
`parlayledger.record_quote` and reopens a ticket graded at our own price). The scoreboard keeps a quoted ticket's
units apart from one graded at our take price. The by-book tax table is read once a book has 30 quoted tickets.
Harvesting prices from uploaded slips is section 5's.

**S4. The alt rung** (category `altrung`; H17, method 7; registered 9 December 2026, before it wrote a row).
* Rule: for each prop pick on the Most Likely board with bigger lines (likely.bigger_lines: the rungs further
  out on the pick's side at a main book, each priced by our curve and carrying the rung's own de-vigged
  chance), the one rung where our chance stands furthest above the rung's own, when that is above zero, before
  its game, once a prop a day at its first sighting. Each row keeps the rung's line, price and book, our
  chance (`hit_prob`), the gap (`edge`), the rung's fair (`fair_consensus`, the over's) and the pick's own
  line (`evidence`). One unit at its price.
* Sample: 300 settled rungs, every league pooled; per league read as description only.
* Test (H17): WAP on the rungs above zero with its 95% interval clear of it, and the rungs' WAP above their
  picks' on the same props. The earlier half of the dates chooses a gap floor; the later half judges it.
* Nothing on the board changes: the safer-line and bigger-line views stay as they are until it passes.

**S5. The count shape** (category `shape`; H3's live half; registered 9 December 2026, before it wrote a row).
* Rule: every prop an NFL build prices (its `recommendations`) in tackles plus assists or receptions with a
  projection, a width (`proj_std`) and a half-point line, before its game, once a prop a day at its first
  sighting. Each row keeps three chances for its own side: the board's own (`hit_prob`, calibrated), the normal's
  raw one at the board's mean and width (`edge`) and a negative binomial's raw one at the same mean and width
  (`confidence`, engine/shapeheld).
* Sample: 1,000 settled tackles plus assists rows; receptions read beside them as description.
* Test: the count's log loss below the normal's, the paired 95% interval clear of zero (`homecheck.py shadow`).
  Then the market's calibration is refitted on the count and the board switches; the owner's call.

**S6. The reads** (category `reads`; H6 as the brief wrote it, docs/SIMS_REPORTS_AUDIT_2026-12.md fix #2;
registered 9 December 2026, before it wrote a row).
* Rule: every Most Likely pick (the list and the one board), once a prop a day at its first sighting, before its
  game, with its reads for its own side, each +1 its way, -1 against, 0 even: the projection against the line,
  the price's own chance (past 2 points from even), what the defence allows per game against the league (past
  3%), and the game script's tilt on the market's projection (past half a percent). `hit_prob` our chance,
  `confidence` the price's own chance, `edge` how many reads lean its way, `evidence` every read.
* Sample: 2,000 settled, every league pooled.
* Test: hit less the price for the picks with three or more reads their way above the picks with one or none,
  the difference's 95% interval clear of zero (`homecheck.py shadow`). Then the count joins Most Likely's tiers in
  shadow first, the owner's call. The sim's median is read beside it from the kept sims (H5); the line's move
  and the prediction markets are not on a Most Likely row and stay out.

## Found along the way: the owner's reports, and what is still open

Each report is fixed the night it comes in where it can be, and listed here either way, so nothing waits in a chat.

| Reported (8 Dec) | What was done | Still open |
|---|---|---|
| DraftKings won't take an assists over beside a steals under on one ticket (Derrick White over assists, Stephon Castle under steals); FanDuel took the same two | engine/parlays.REFUSED_PAIRS: the pair is DraftKings' alone, inside one game. No ticket is killed for it; the one-book line never names DraftKings for it (FanDuel where it has every leg, "Not DraftKings: it won't take ..."), kept SGPX slots are priced as now each build, Bet it never offers DraftKings for it, and the Sim Games builder says so (539ae7d8) | Does DraftKings refuse it across two games in one SGPx? Assumed not (each game's SGP is its own) until a ticket says otherwise |
| Every ticket should say whether FanDuel and DraftKings take it, before a reader tries | gameparlays.main_books (as of 8 Dec; read again 9 Dec, the row below): ✓ every leg listed at its number, ✗ a pair the book refuses or a leg it lists at another number or not at all, ? not checked; in each card's corner on Best Parlays, the game report's parlays and the Simple view (539ae7d8, 8ab44b75) | ✓ means the book lists every leg at its number, not that its same-game builder will combine them: the books publish no list of the pairs they refuse. Each new refusal goes into REFUSED_PAIRS with the books that refuse it. A desk button to log "this book refused this ticket" (so refusals are collected, not remembered) is not built |
| Steals under beside blocks under "can't be parlayed" (earlier the same day) | Every book, any games (3c7f3482, kept as REFUSED_PAIRS' first row) | Which book refused it? If only one, the row narrows to it, and FanDuel or DraftKings tickets come back |
| Show the SGPX tickets in the Simple view, first | engine/simplefeed.sgpx; each league's best SGPX ticket leads the feed, then its best parlay, then its best pick; an SGPX chip (8ab44b75) | The record's parlay and SGPX units are graded at our own take price (fair + 5%), not a book's: their ROI is high by construction (section 5, S3 measures real prices). Their hit rates are real |
| (9 Dec) The NBA parlays and SGPX marks are wrong both ways: tickets marked ✓ that FanDuel or DraftKings won't take, and tickets marked ✗ that they will; FanDuel's Your Way builds some of them; 90% of readers bet at FanDuel or DraftKings; keep the NBA props ("dont ruin the record"), overs with overs and unders with unders if that is the way | ROOT CAUSE: the marks read one thing, whether our pull had the book at each leg's exact number. ✗ where it works: FanDuel's Your Way sets an over's number itself (NBA and NFL, its own slip; NBA unders can't be set since the league's memo of 16 October 2026), a book's own number that wins whenever ours does is a leg it takes, and a rung of a ladder our pull doesn't buy (steals, blocks, the combos) was read as missing. ✓ where it doesn't: a pair every book refuses was asked by the builders only, never by the marks, and the NBA's memo bars two unders on one player in any parlay at every book. FIX (gameparlays.main_books, YOUR_WAY, ladder_markets; parlays.SAME_PLAYER_UNDERS, every_book_refusal): ✓ menu / ✓ Your Way / ✓ at the book's kinder number (said under the legs) / ✗ with the leg and why / ? unread; the rank that puts a ticket first is the same marks (FanDuel or DraftKings takes it), so a ticket of NBA overs Your Way builds rises with the ones the menus hang, and no leg or market is dropped. FanDuel's mark wears "Your Way" on every card (Best Parlays, the reports, Simple) and the Bet it sheet says how | Your Way's markets are FanDuel's plain NBA/NFL over-unders less steals and blocks (its pages name points, rebounds, assists, threes): widen YOUR_WAY when one is seen there. Each book's list of the pairs its builder refuses is still unpublished: REFUSED_PAIRS keeps the ones typed, and since 9 December the desk's Ticket prices card has "FanDuel refused" and "DraftKings refused" on every open ticket (engine/bookrefusals): a two-leg ticket's pair is screened at that book from the next build, a longer one is kept naming none. A ✓ is the book's menu at our last pull, four a day for the NBA |
| (9 Dec) The SGPX parlays are not on the Live page; the Live page in this order: game report bets, SGPX, Most Likely, Over/Under, long shots, Edge last; SGPX in parlay format; every bet the site gives out on the Live page | engine/reportlive follows report games and SGPX tickets from their posting (upcoming, live, final); js/report.js liveSgpx draws the SGPX tickets in their own panel leg by leg as a report's are; app.js puts the panels in that order (the Pick of the Day's frame still leads) with the long shots apart from Edge; the folds get a thumb's height (c522864d, pushed with gate 1258 as 0c8da0d0) | The Live tab's shift as the report read lands on a cold open (CLS 0.15 to 0.37 on phones): fixed 9 December (04ad1243; a redraw folds its headings before paint), docs/VISUAL_AUDIT_2026-12.md fixed row 4. Products not on the Live tab, checked: none that is posted as a bet (the Likely Pick of the Day is shadow only; the market scan's flags are not picks) |
| Other sports: anything like the refused pair? | Every builder (game parlays, SGPX, two-leg, the Sim Games builder) reads the one table, in every league; the slip check reads its every-book rows | No refusal reported outside basketball. None is known; none is invented |

## Measured and refused before this audit (do not re-run)

Confidence-gated picks; a 45% last-two-games weight; public-money feeds; coordinator and coverage engines; live
betting (STRATEGY.md). NFL referees against the close; team volume from the line (IDEAS.md). stats.nba.com tracking
(refused by the league; terms). The labs' "measured, and not built" sections, sport by sport. The NBA's shooter's
night by volume (SIM_DATA_AUDIT 2j). The NFL half's last long kick (SIM_DATA_AUDIT 2c, 8 December).
