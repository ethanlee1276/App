# b_see: "How you see it", then "Who we need now" (30 December 2026)

Started 00:46Z. Tree: S/b_see, branch local/b-see, from 78ae3f40. Done by 03:45Z; nothing new after 03:00Z.
app.js and detail.js are another agent's tonight (S/new/a_night/LOG.md): not touched here.

## Log
- 00:46 read COMMON5, BUILD_NEW, JUDGED.
- 00:50 to 01:00 THE HONEST LINE, TAKEN AGAIN (own.py, own.txt). m3.py repeats: two-leg, 540 games with 3+ two-leg parlays (not 620:
  that is every game it read), 773 right calls: fits best 45.9, any 42.3, fits least 38.9; wrong 42.4 / 42.4 / 40.9.
  MINE: five leagues, 824 games, 5,456 parlays, hockey shootouts kept (m3 dropped 48 close games), ridge ratings for the line, leg
  chances solved from the posted chance, errors by nights drawn again. Two-leg, 700 games: call right (1,009) on top 45.6, last 39.7,
  any 42.8; wrong (2,491) 42.7 / 41.1 / 42.2. SO THE JUDGE'S LINE REPEATS, BUT IT LEAVES OUT that the first of OUR OWN ORDER, no tap,
  landed 45.8 on the right calls and 44.7 on the wrong ones: the tap's order is no better than ours (-0.2 +-1.3 right, -2.1 +-1.1
  wrong). Three-leg: on top 33.7 against ours 32.0 (+1.7 +-1.0) right, 29.8 against 31.0 wrong.
  WHAT HOLDS WELL is the second number on the card ("63% if you are right"): two-leg parlays a call moved up 10 or more, call right:
  posted 44.7, said 59.8, landed 63.1 (198); call wrong: posted 44.9, landed 41.7 (789). Down 10 or more, right: posted 45.1, said
  30.0, landed 37.6 (226).
- 00:53 THE SENTENCE (own3.py, own3.txt), every league and every size, up 5 points or more (the same 5 that draw the buttons):
  824 games, 5,456 parlays, 42 nights. Call right: 1,212 times (1,149 parlays, 344 games): posted 29.7, said 39.5, landed 43.4 (+-2.3).
  Call wrong: 4,102 times: posted 30.3, said 40.9, landed 28.5 (+-1.1). Both halves: right 40.6 and 47.5, wrong 28.7 and 28.2.
  My 10+ line for NFL NBA NHL (442: 35.2, said 49.6, landed 55.7) agrees with the judge's right.py (404: 35.6, 51.0, 55.0).
  A reader with no view (each kind called as often as it happens): first of the list after the tap 43.6 two-leg and 30.9 three-leg,
  first of OURS 44.9 and 31.4. So the page says the first thing and does not say "the one that fits best lands more than the one
  that fits least" alone: it would hide that our own order did as well.
- 01:44 (a new pair of hands: the one before was stopped at 01:24 by the usage limit) read COMMON5, BUILD_NEW, JUDGED 3, this log, the diff. Item 2 is 6f7ace88. Item 3 lies uncommitted: report.js, report.css, tests/test_who_we_need_now_counts_live_parlays.py. Server on 8953 started again.
- 01:45 to 02:00 ITEM 3 READ AND MENDED. Changed from what lay there: the sentence says "35 of our parlays are still alive, 17 have landed, 163 have lost.
  10 of their games are being played." (the plan's "10 games being played" is not true on a college night: more are played than hold a parlay of ours);
  void and pushed parlays by their own names; both folds stand from the first minute ("Already in: none yet"), so the first pick in pushes nothing down 44 px;
  the clock of a row is put in by itself; fewer rows moved; only changed rows' numbers looked at; the timer only where the place is real (a node test hung on it).
  MEASURED (n6.py, 215 parlays in play, 101 bets needed, processor slowed 4x, n=24): six rows 15.9 ms a new answer (worst 37); all 199 rows open 220 ms before,
  148 ms after (worst 275); the panel under it, there before: 104 to 120 ms (worst 623). Opening the tab: the list shifts nothing (n9.py, real clock).
  Further down the page nothing moves under the eye (n5.py: 0.0 to 0.3 px while the list goes 906 -> 482 -> 906), with and without the browser's own anchoring.
- 02:10 ITEM 3 COMMITTED (git log -1). Found on the way: a fold of the list could not be shut again (app.js puts remembered folds back in the next frame, before it hears of the tap): the tap is now written where the site keeps folds. n10.py: 160 answers in a random order, every row reads as if drawn from nothing. controls3.py node|browser: 16 broken versions, all fail. n6.py again: six rows 24.8 ms (worst 48.1), all 199 open 116.1 (worst 194.2), panel 90.8 (worst 531.9), machine load 6. NEXT: related tests again on the commit (t_all2.txt), browser halves (t_brow2.txt), pictures in pics/, dropped connection, clean up.
- 02:14 commits 705ef841 (item 3) and 82f326a6 (test_the_live_tab_folds_its_headings_as_it_draws looks at the panel again under the list; its browser half failed because the panel was below the screen). t_all2.txt: 136 related files, 0 failed, on 705ef841. t_brow2.txt and t_brow3.txt: browser halves one after another. NEXT: n13.py a|b|c (connection lost, the tap on Show all, the first game of the night), last pictures, clean up.
- 02:30 DONE. On the branch after 78ae3f40: 6f7ace88 (item 2), 705ef841 (item 3), 82f326a6 (a test looks at the panel again), 6d4e522b (a lost connection is said without moving anything).
  Checks on 6d4e522b: t_all3.txt 136 related files 0 failed; my test 9 of 9 with its 2 browser halves; browser halves of 21 more files on the code with item 3, one after another, all pass, the fold test after its correction (t_brow2, 3; t_brow1 was item 2).
  Together with local/join-fast (a14a50ba) in a throwaway copy: no conflict, 11 test files pass. n14.py: league changed, tab left and come back to, visitor (lock card only), Simple, 720 answers (no part added to the page, 2.85 ms each at full speed).
  n13.py: Show all tapped on a processor slowed 4x 155 to 356 ms (51 rows), Missed opened first time 486 ms (77 rows). First game of the night: at the top of the tab on a phone nothing in view moves (the list comes at 893 px, under the screen).
  LEFT for others: app.js reportLiveAsk sets no next turn after a lost answer (it comes back with the next change of the scoreboard); item 2's line of measured numbers is typed in, as the plan asked; baseball's doubleheaders share one label in the live answer.
  Pictures: pics/. The page server is stopped, no browser is open, the tree is clean.
- 02:44 LAST LOOK. t_brow4.txt, on 6d4e522b: 8 browser files, 7 pass, test_an_outage_never_reads_as_a_quiet_night fails. Not mine and not the site: the test taps Retry before the page change (a view transition) has
  happened, so the tap lands on the team page's Retry (outwhy.py shows view 'team' at the tap). On the code before my work it failed 2 of 5 runs, on 6d4e522b 5 of 7. The main chat has mended it already on local/join-fast
  (it waits for view-weather), so I did not touch it. My branch joined with local/join-fast a14a50ba in a throwaway copy: no conflict, that test passes 3 of 3 (machine load up to 13), 7 other browser files pass.
  Bets on a game itself in the list (n15.py: a side, a total, a moneyline, of leagues not in view): right mark, right words, no error. Nothing to change.
