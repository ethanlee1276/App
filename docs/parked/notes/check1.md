# check1: the independent check of "Safer version" and "How each pick holds up"
(29 December 2026; worktree S/w_chk, branch claude/check-safer-and-kinds, base 555e2a76)

## Running notes
- 15:35 own numbers so far (scripts in work/): NFL steps reproduced from nflverse (my slope on the table .96, with the spread known 1.03: no double counting);
  NBA steps reproduced with real closing lines (public OddsData.sqlite 2022-23..2025-26). NFL shares: 21.9/22.7 low/high exact. The plain curve says 38.5% of NFL games
  are 1-7 points, 48.6% are (only used where the Sim Games have not played it). NBA curve says the favourite's 15+ rout 27.7%, was 24.7% (4,448 games); 10-12.5 pt favourites 39.8 v 32.5.
  Season log loss, mine: NFL 10,521 .6547->.6323; NBA 15,848 .6717->.6614 (posted only 8,383 .6601->.6498); NHL 9,279 .6445->.6079; CBB 824 .6826->.6763.
  The site's counts (7,183 / 12,442 / 8,295) include bets we priced and never posted (loose, held): "our own picks" is too strong.
  "every DOG over does worse" in script D is false for interceptions (68% v 49%), tackles (46 v 42) and backs' catches (same).
- 15:50 safer replay, my own ladder (work/safer.py): landed 50-52 in 100 where ours landed 35-36 (site: 51 and 36, confirmed). Money: depends on the price we ASSUME for
  the easier numbers (none on file past -250): with a 3% cut posted -5.0..-6.2%, safer -6.9..-8.5%; with 4.5% -4.2..-5.2 v -7.8..-9.6; with 7% -12.9..-14.3. "About the
  same money" leaves out that both LOST and that the prices were worked out. Note to be reworded.
- (times above are off; it is 15:25 UTC now) Averages: 143,792 pick combinations (every league, role, bet, side, club, 5..95%) come back to the pick's own chance within 1e-14;
  20,000 random parlays the same (42 touch the .99 cap). Nothing out of order.
- Parlay rows on our own graded parlays (work/parlay_kinds.py; 3,416 parlays): the outcome moves with the row's move: slope 1.19 (se .21) by margin, .99 (se .20) by scoring (1 = just right).
  By league log loss as said -> both: NFL 406 .6447->.6173; NBA 1,492 .6280->.6229; NHL 1,309 .6679->.6361; CBB 209 .5979->.5844. CFB not done (no player box here).
- College football kinds (2026 from week 6, 531 games, my ratings): totals 28.1/25.2 at 10 off (code 27/27: fine); 1-7 point games 38.4% where the plain curve says 29.5%.
- 15:57 COMMITS so far (branch claude/check-safer-and-kinds, base 555e2a76, nothing pushed): 9b596220 9e076668 69f75022 94a0f461 c37981e4 4fc7ca99 d0310e0e 4628e93a 27b103b1
  3d738e3b eaedd3ed 98bad884 f3a0e3c7 f7237cb0 (tests) 90009a31 ("What hurts it most of the games likely here") 1416e21d (caveat "a close game suits this ticket best" gone once
  measured) 79e3408a (football's margins in their own shape). Each: its test fails on the code before it.
- Off means off: both switches off, five leagues' made-up boards: report, parlays and Ask byte for byte as before the parts (work/off.py). Five new empty journal columns; one empty line
  a card in the page's HTML. The football "Four scripts" sentences are NOT behind the switch.
- Football's plain curve: ratios (rout, 8-14, 1-7) 1 / .88 / 1.47 (work/ratios3.py): NFL 2021-26 1.6432 -> 1.6158 fitted on 2015-20; college 2025+26 1.5716 -> 1.5527 unfitted.
  With a college spread of 15.3 (branch claude/college-deeper) the same ratios say 40.9/40.2 in 100 where 37.0/38.4 were close; my 1,093 games at 15.3 give 1 / .74 / 1.23. NBA: no
  such three hold up (fit 2023-24, 1.6557 -> 1.6570 after). NBA favourites of 10-12.5: 15+ said 39.8, was 32.5 of 567.
- Time (work/timing.py, four processors shared): 77 college games, 2,310 props: both parts 0.80 s of a 13.2 s build, 0.69 s of 7.3 s on the next sweep; NBA 15 games 0.17 s, hockey 16 games 0.11 s,
  70 college basketball games 0.88 s. The parlays on the board: 1,808 KB with, 1,543 KB without (gz 99 v 64 KB for a 77-game Saturday).
- Browser halves: all 25 page test files with one passed on the final page code (15:47-15:51). Pictures looked at: 390, 669, 951, 1440, dark and light, before and after; the Parlays page 390 and 1440.
- HAZARD in my own tool: changing a file and putting it back within one second leaves Python a compiled copy of the changed one (same size, same second). Closed (PYTHONDONTWRITEBYTECODE) and
  every careless change run again; the first printed college number (43.3) came from it and was wrong (40.4).
- Live site: 2 GETs in this session (public board, no simulation in it).
- 16:08 FINAL: 19 commits, 555e2a76..cfa125fa, worktree clean, nothing pushed. 310 test files that name a changed file: all pass on 4f66b336 (cfa125fa after it changes one line of one test);
  the two page tests' browser halves again on the last commit: pass. 80 careless changes, 78 caught; the other two change nothing that can happen (J6: a scorer pair has no safer version;
  P2: no prop we post is at a whole number).
- College parlays by kind (work/cfb_parlays.py): 304 of ours in 84 games, landed 38.2%, said 33.3%; log loss .6663 -> .6478 (95% by whole games -.0034 to +.0397); slope margin 1.78 (.59), scoring .77 (.51).
  With the college builder's own numbers (their branch) .6484.
- Merges tried (git merge-tree, my scratch copies): no clash with the live tip, college-deeper, nhl-deeper, most-likely-deeper. kinds-on-pages clashes in gamereport.sec_kinds: take their side, then
  `patch -p1 < after_kinds_on_pages.patch` (keeps commits 9e076668 69f75022 4628e93a 98bad884, which their copy of the old sentences would lose; and four lines of their test that the football shares
  move); both sides' tests pass on it. mlb-ready clashes on one line of KIND_FROM: keep both. If both go in, the baseball line belongs in scriptodds.FROM.
- My layout script once wrote six files of other branches into my own worktree through a folder link (16:02); each compared with its branch's copy, put back or removed at once; nothing committed. The script now refuses.
- Data files deleted (they can be fetched again: nflverse, sportsdataverse, a public closing-line table for the NBA). Scripts kept in work/.
