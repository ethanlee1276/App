# LOG of the Fantasy audit (key: a_fant)

- 30 Dec 00:33Z started. Worktree S/a_fant, branch local/a-fantasy, base 295b53d6. Everything committed by about 03:00Z goes live this morning.
- Order: week 17 first, then week 18, then what the pages say after the season, then the season's accuracy line, then the words.

## Found so far (29 Dec 19:29 ET build, live file), nothing fixed yet
- PASS: Out/IR men on file count 0; Questionable at 64.56%; no Out man in waiver/streamer/buy-sell lists; week 17 has no last-game discount.
- F1 QBs: ATL (D. Jones), PHI (McKee), PIT (Allar/W. Howard) have NO quarterback on the week file; NYJ shows G. Smith Questionable, Klubnik (27 throws wk16) missing. MIA/NYG/NE/NO second men are right (Willis IR, McCarthy Out, Dart IR, Maye Out, Shough Out).
- F2 two kickers for WAS and ATL.
- F3 waivers.vacancies and next_up empty with RBs out at TB, CHI, NE.
- F4 streamers list stars (Gibbs, CMC, JSN, Nabers); Questionable unmarked; "+55%" is points.
- F5 trades after the deadline on ESPN + Yahoo desks and to-do; Trade targets room says nothing.
- F6 league already over still told what to do (read from code).
- F7 after the season words (read from code).
- Accuracy: 1 graded week, 278 player-weeks, 72.1% vs 70.9%; miss 4.684 vs 4.740.

## Committed
- f039357c quarterbacks (3 clubs had none). 4bfed56c waivers + injuries "who gets the work" (pos/position). d666c230 one kicker a club (4 of 32 wrong). Then trades/season's end (fantasy_todo + fantasy.js).
- Next: week 18 measurement (starters' snaps and points by what the club plays for), then after-season states, accuracy by position, words.
- 119bc72c week 18: rested starters count 0, second men 0.36, box on the page, Monday of week 17 rule; 3900f60a was the trades one

## 01:45Z (30 Dec) second agent takes over after the usage limit
- The seventh (playoffs and after) lay uncommitted; its new test ran green as it lay (6). Now: read it, look at the pages, controls, commit; then F4 checked against 4bfed56c, then what is left of "Found so far".
- 0634b3de playoffs by their rounds, only the two top seeds "on a bye", "the fantasy season is over"; then the words after the Super Bowl (two commits). 7 + 5 controls fail as they should (page controls need tests/test_fantasy_opens_on_the_week.py copied into the mirror too: it is a link otherwise and reads the real page).
- Next: F4 against 4bfed56c, then lineupalerts for a league that is over (status "complete"), then stop.
- 6995a694 no lineup alert for a Sleeper league that is "complete" (what was left of F6).
- 31f55471 Game scripts for a reader without a plan: "16 game scripts are for members" (it said there were no games).
- F4 CHECKED on the live rows (study/trywaivers.py): no star in the good spots, Perine and Thomas marked Questionable: 4bfed56c did it. The accuracy line is on the page (fold "How these numbers are built"), graded live.
- Week 17 view: view/rest17.py (live files + this branch's rules), pictures view/shots/w17_*_390.png. Found there: 10% beside 11% (Python rounds a half to even): mended, all 1,001 shares.
- 26330fb7 is that rounding. 17ff4b9a week 18's rest note goes by the BOARD's week (args.week), not the standings': 119bc72c's Monday rule would have dropped it for all of week 18 with one week 17 score missing; reports and pick-card notes read it too. 132 test files that name the shared code pass.
- m12: the waiver lists carry their rules (missed, taken); nothing about them is typed on the page.
- DONE 02:10Z. F1 to F7 all mended. Not built: whole-playoffs total, accuracy by position on the page, the five newcomer phrases.
- 1252fb13 the waiver lists' own rules; fe6a1367 no promise of next season's draft order in August. 41 neighbouring files pass after each. Branch clean at fe6a1367, 14 commits after 295b53d6. Finished 02:12Z.
