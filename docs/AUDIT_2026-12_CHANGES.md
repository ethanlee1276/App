# The December 2026 audit: what is done, what is open, and every change

The brief is docs/QELLYS_FULL_AUDIT_PROMPT.md. Its numbers (what went the wrong way, wins above the price and units by
product and sport) are in docs/AUDIT_2026-12_REPORT.md. Every hypothesis with the bar it was registered against
is in docs/AUDIT_2026-12_PLAN.md, and every box command is in docs/RUN_NEXT.md. This file answers three questions: what is
finished, what is still open, and what changed, commit by commit.

**The size of it.** From 8 December 22:02Z (c7e75f97) to 9 December about 13:10Z there were 156 commits from this
audit, plus the nightly code-health run's one, merged. Together they changed 244 files: 21,267 lines added and 574
removed. That includes 60 new test files and 52 existing ones changed, 24 new engine modules (every read among them
is read-only), and 19 new docs, this one among them. Every commit went through the full gate before it was pushed,
with stdlib tests only (Python 3.9). The last full gate passed 21,557 tests in the main suite and about 1,600 in
the browser.

**What did not change.** No rule that chooses a pick changed. Every change that would is registered as a hypothesis
(H1 to H23) or a shadow log (S1 to S6), each with its bar written before any data. None of them may move a pick
until its own read clears that bar, and those reads run on the box (RUN_NEXT 00v and 00w). Three smaller things did
touch what posts, and each is in its commit. Two came from the owner's reports and decide which book a ticket names:
DraftKings is never named for an assists over beside a steals under, and a pair a book refused at the desk is
screened at that book. The third is one refit on re-fetched box scores: the NFL's teammate effects, 14 cells, none
moved by more than 0.008, each inside its standard error (00849371). So the units moved between the report's two
reads because of the games, not because of this audit. Nothing in history was rewritten. Secrets, billing and the
paywall were not touched.

## 1. Where each section stands

| Section | Done | Still open |
|---|---|---|
| 0. Read, finish in flight | Every doc and docstring read. The NFL sims' versions 31 and 32 and the FanDuel/DraftKings rule's gap fix went live. The brief and the plan are in the repo. | Nothing. |
| 1. The clocks | The scoreboard (`homecheck.py scoreboard`), live 8 Dec 22:46Z. The shadow book's six logs: S1 Likely Pick of the Day, S2 gap log, S3 a book's real ticket price on the desk, S4 alt rung, S5 count shape, S6 every Most Likely pick's reads. The heartbeat counts them and the live check warns when one stops grading. | The scoreboard's first read is the box paste (00v). Each shadow log needs settled rows before it says anything. S3 needs the owner to record a book's price on posted tickets. |
| 2. Visual audit | A sweep of every page at the brief's shapes: phones, a phone on its side, a tablet, a desktop, 200%, both themes, signed in and out, plus a nightly WebKit job. It now also checks for leaks, faint marks, keyboard traps and drift between pages. Fixed: the Live tab's and the NHL dashboard's layout shifts, "+NaN% EV", the "Season" label at 320, the Record's buttons' face, thumb targets, the signed-out desktop bar, the Sim Game's full screen, and every sheet and the first visit's tour holding the keys. | The owner said yes to all of them (9 December). Done that afternoon: the signed-out shift (b701d37d), the sign-up wall at 200% (a8da5ecd) and the five taste items (DESIGN_QUEUE, each ticked with its numbers). Left: the desktop top bar at 200% text, which waits on a WebKit check this session cannot run. |
| 3. Code health and speed | docs/SPEED_2026-12.md. Each API route's p50 and p95 on the heartbeat. Silent failures swept again. Fit ages added to the bug scan. Season tables pinned. Caches swept. The settle pass waits when nothing moved (26 to 75 s every five minutes before, 0.5 to 2 s live). Re-settle went from 5 to 14 s to 0.0 s, and the fight lookup now starts from its card's day. The football board dropped from 1.47 MB to 354 KB (133 to 67 KB gzipped). | Measured and left: the settle pass's parlays phase (9 to 16 s; it needs a journal signature), the first-scorer phase (ESPN), the Record's file split by tab (a large change to the page every reader checks), and the void over 10 season-old open MLB picks (the owner's call). |
| 4. Model audit | A docs/MODEL_AUDIT file for each of eight leagues, each ending in a ranked fix list. The gap test, the census split, the ranks check and `mapcheck --summary`. H8 (`withinfirst`) and H19 (Long Shots). The NFL's count shapes run here: tackles plus assists are better on a negative binomial in all ten held-out seasons. The UFC's record line, the NFL referee row and the NFL teammate effects are corrected. Hockey's shots-from-attempts is adopted by its own bar. | Every fix that moves a pick waits on its box read. H8 now switches itself on when its test passes (8dea3c22). MLB's rules each have a switch now (1fa60f37); which earn their place is the box's read (`mlbrules`). |
| 5. Parlays and SGPX | docs/PARLAY_AUDIT_2026-12.md. H9 and H10 read. The lock is described truly. An uploaded slip prices its posted ticket. The take price is named wherever parlay units show. FanDuel and DraftKings marks are fixed both ways, and the heartbeat counts them. A book's refusal is logged and its pair screened. Bet it says why a book won't take a ticket. One-story tickets run in shadow (H21). H22 is registered. | Real prices (S3, read at 30 quoted tickets a kind at a book), H7's units half, and the reads for H9 and H22. H9's new class check runs in shadow and switches the page when its test passes (4420f8fc). |
| 6. Pick of the Day | docs/POTD_AUDIT_2026-12.md (37-39, −6.64u). The Likely Pick of the Day is in shadow beside it (S1: 2 won, 1 lost so far). | The owner said yes (9 December): it switches when S1's test passes at 120 settled picks (3 so far). |
| 7. Sim Games and reports | docs/SIMS_REPORTS_AUDIT_2026-12.md. H5 and H6 read. The self-check reads the report picks, their parlays, the SGPX and the sim. Every report opens on how its kinds of read have done. The heartbeat counts each board's contradictions. Every Sim Game says how each pick loses (H20). Hockey's ice-time width is read on new games (77.5% inside the range, 54% before). A night with no board still grades last night's sims. | Measured and left: the NFL sims' 6-12 third-down touchdown gap (about 0.04 a team-game) and first-half field goals (0.82 against 0.75). College basketball's sit draw gets its read at 40 games (18 now, re-read 11 Dec). Hockey's line matchups are not adopted (re-read weekly). |
| 8. Methods | docs/METHODS_2026-12.md: H11 to H18 registered. All eight first halves are built as read-only box reads: shrinkage, residual, scripts, blend, closes, newslag, ratings, and the alt rung's shadow log. | Every read waits on 00w. A second half is built only where its first half shows something. |
| 9. New things | Ideas scored by value per unit of work. Built: Ask the record, the safer line, what the models learned this week, your edge map, a slipping leg's alert, the owner's social kit, and how a pick loses. Ideas 6 and 9 turned out to be built already. | Idea 2, the What-if Sim: the owner said yes to the box's idle lane (NBA first); its first number, the line a sitting regular moves, is a box read (`homecheck.py sits`, 9cc45302), and the games themselves are built once it reads. Idea 5 waits on H6, idea 8 on H15, and idea 3 is unscored. |
| 10. Data | docs/DATA_CANDIDATES_2026-12.md, each candidate with its terms. The two that need nothing new are built as reads: `altitude` and `crews`. | The reads wait on 00w. The owner said yes to all four (9 December): FTN's charting is read already (since 28 September; its test again in 00x); college football's talent and recruiting run in the college build on the key we hold, and their held-out read is written (`talent`, 00w, H25); the NBA's referees wait on `crews`; the prediction markets' props wait on a listing read. |
| 11. Truth on the site | Each product page leads with its own line in the Record's words. Parlay and SGPX units say "at our take price" everywhere. A line under 100 settled says how far one standard error swings it. The UFC page leads with its record line. | Nothing built is open. The Record split by tab is in section 3. |
| Reporting back | docs/AUDIT_2026-12_REPORT.md, docs/AUDIT_2026-12_PLAN.md and docs/RUN_NEXT.md were kept current all night, and this file was added. | The box paste. |

## 2. What still needs doing

As of 9 December 19:00Z, after the owner's decisions (every one a yes), the afternoon's requests and the evening's
report that college basketball gets no picks (section 3's last two lists).

1. **The single next item: the box paste.** docs/RUN_NEXT.md 00v (4 commands), 00w (23), 00x (1, FTN's charting
   again with this season held out) and 00y (1, why the ten old MLB picks are open). Each is one read-only line that takes seconds to a minute. The owner's desk
   shows them with a Copy button under "Commands waiting for you". Every measured claim in the plan reads from them.
2. **Built, and switching on by itself when its test passes:** H8 (the one board's picks priced above our number sit
   a tier down, at 1,000 settled Top pick and Strong rows from 9 December) and H9 (Best Parlays' two-leg Top tier
   classed by Pop or better, once H9 holds at 150 decided Top tickets and the shadow's Top beats the page's). Each
   verdict is kept by the settle pass and shows on the heartbeat's learn verdicts ("H8 tiers", "H9 class").
3. **Approved, waiting on their tests, the switch written the day each passes:** S1, the Likely Pick of the Day (3 of
   120 settled on 9 December, 2 won; it would make the Pick of the Day a player prop from the one board, so its card,
   lock and page change with it), and S5, tackles plus assists on the count's shape (0 of 1,000 settled; the refit
   runs on the box).
   *Added 16 December 2026:* S1 is the Pick of the Day in every league but the fight card from that evening, at the
   owner's word, ahead of its test (engine/likelypotd, `potd.build_likely`, the cards' "our chance" line, the
   journal's own grade "Likely Pick of the Day"). The test still reads, as description; `homecheck.py shadow` prints
   it.
4. **Approved, not built today:** the prediction markets' player props (a listing read, Kalshi's developer agreement
   read whole first); the NBA's referee crews (after `crews` in 00w says yes); idea 2's What-if Sim on the box's idle
   lane (NBA first), whose first number is now a box read (`homecheck.py sits`, 00w step 1130: what the close does
   to a team the first night one of its top three sits), since the sims play each side to its line and the NFL's
   if-he-sits game moves its line by the quarterback study's measured 3 points; MLB's rules behind a switch each, now
   built (1fa60f37: every rule on unless named in QB_MLB_RULES_OFF, and `homecheck.py mlbrules`, 00w step 1131, replays
   2026's second half with each one switched off alone); collegefootballdata's
   talent and recruiting already run in the college build on the key we hold (cfb_build.attach_talent; the heartbeat
   shows its step), and the registered read (weeks 1 to 4 margin error, 2022 to 2025, with and without) is written
   now (973731a4: `homecheck.py talent`, 00w step 1132, H25). Reading the build for it found the prior as built at its
   5% floor from week one (a September rating is pooled with last season's games, which its weight counts); the read
   measures that blend, the one talent.py specifies (a quarter at the start) and none. Any change is the owner's, next
   September.
5. **The desktop top bar at 200% text alone** (the owner: only after a WebKit check). The fix puts layout containment
   on the sticky bar every page wears. This session's browser is Chromium alone, and the nightly WebKit job checks only
   what is already live, so the check has to come first, on a branch that is not live or on the owner's own Safari.
6. **The owner's, after the paste:** voiding the 10 season-old open MLB picks once `homecheck.py grading` (RUN_NEXT 00y) says why they are open.
7. **Waiting on games:** S1 at 120 settled; H8 at 1,000; H9 at 150 decided Top tickets; S5 at 1,000; H22 at 60
   decided tickets a league; H20 at 300 graded; college basketball's sims at 40 games on version 8; hockey's line
   matchups (weekly); the NBA's sim total at 500 games.
8. **Two checks scheduled in this session:** 10 December 13:40Z checks that every pick settled on 9 December names
   FanDuel or DraftKings. 11 December 14:20Z covers college basketball's 40-game read and a no-board night's grading.
9. **College basketball (the owner, 9 December: "not getting any most likely picks or game report picks or
   parlays").** Measured on the live board, nothing broken: every pick there comes from a player prop with a price on
   both sides, and the paid pull prices 8 games (the month's plan). At 7 AM the books had player props on 4 of the 7
   games it bought and 15 props priced both ways: 3 Most Likely picks. At noon, 5 of 7 and 55: 12 Most Likely and 5
   Edge. Of those 55, all 28 points props were turned down for their market's rank (the walk's figure, under 0.60: a
   trailing-average line with no context), 12 under the likelihood floor and 7 not at FanDuel or DraftKings. The
   parlays and SGPX post 90 minutes before each tip, by design. Built: H24 (5bc470e6) puts college points on Most
   Likely by itself once their own forward record at the books' prices beats the break-even, at 150 decided rows from
   10 December (`homecheck.py livebar`); the board now counts each bought game's props quoted on both sides and on one,
   by book, and names the games the pull dropped (57b8a5bb). Its first read (12:46 ET): the one-sided quotes are the
   books', not our pairing's. Fliff quotes college props over only (31 to 37 a game), Caesars both ways (7 to 12) and
   over only (14 to 17); FanDuel quotes 7 to 12 a game, every one both ways; DraftKings had none. So under the
   FanDuel-or-DraftKings rule FanDuel's few are the supply. And four of the night's games dropped on school names the
   books spell otherwise (UMKC, Fort Wayne, Tenn-Martin, Cal Baptist: ESPN's Kansas City, Purdue Fort Wayne, UT Martin,
   California Baptist), losing their lines and, for one, its props: they resolve now, and an alias can no longer peel
   a name into another school's (a55e2397; live 18:22Z, and the 1:25 PM ET board drops none: its games with lines
   went from 31 to 35, and the props board's eighth game matches its event, to be priced at the 6 PM pull). H24's
   state rides the heartbeat's shadow line ("waiting: N of 150 decided rows"). Read again at 1:25 PM ET: the board
   carried 12 Most Likely picks (8 rebounds, 4 assists), 12 game parlays, 4 SGPX and 54 game reports, and the record
   holds 148 graded college Most Likely picks (96-52) and 169 report picks (107-62), every day since 23 November
   with picks (8 December: 14 Most Likely, 21 report picks, 20 parlays, 17 SGPX). What a reader can see as "none":
   the morning board (3 Most Likely picks at 7 AM), and most of the night's game reports, since only the 8 bought
   games can carry a prop pick and the sims measured no edge on college spreads or totals. Those pages said "No
   prop prices for this game yet" and "Books usually post them on game day", a promise that never came true for
   them; a college game still to tip and not bought now says it has no prop picks tonight and why (11a88d3d). And a
   reader without the subscription met the same words on every league's bought games, beside props that were
   priced and only locked; those now say the props are part of the subscription (8429a3ef). A game whose props
   arrive after its post time still gets its parlays (a place never posted is filled by the next build before the
   tip), so the 6 PM pull costs no tickets, only freshness. Left, each the owner's call: more college games a pull
   (8 now; the plan says ten would be 91% funded in December), and an earlier evening pull for college (the 6 PM pull
   lands after a 7 PM tip's tickets post at 5:30, which are then built on the noon prices).
10. **Fixed the same afternoon:** the Edge page's desktop layout shift under a throttled load (0.26, two loads in
   three, with the new chart and the old alike): its placeholders stood in the grid while its picks land in the box
   above it; 0.0008 to 0.0012 after (99c948fd). **Measured and left, each with its reason in its doc:** the NFL sims' third-down gap and first-half field goals (SIM_DATA_AUDIT); the settle pass's parlays and
   first-scorer phases, and the Record by tab (SPEED); a desktop NHL deck at boot (tried, measured no different,
   reverted: VISUAL_AUDIT).

## 3. Every change, by section

Each line is one commit: its hash, its time (UTC) and its own first line. The commit's body says what was measured,
what changed and which test holds it.

### Section 0: read, and finish what was in flight (1)

* `c7e75f97` 8 Dec 22:02Z: The December audit's brief is in the repo, and its hand-off file says where the audit stands

### Section 1: the clocks (the scoreboard and the shadow book) (7)

* `10576307` 8 Dec 22:12Z: The audit's scoreboard reads every product's wins above price, by league, window and band
* `c7ce7340` 8 Dec 22:28Z: The audit's shadow book: a gap log and a Likely Pick of the Day, pre-registered, in their own file
* `ea7089e0` 8 Dec 22:33Z: The desk records a book's price on a posted ticket: the newest open tickets, their legs, a price field
* `68cf8a7f` 8 Dec 22:34Z: The scoreboard's windows start on the Eastern day all year, not on a four-hour offset
* `ef5901e7` 8 Dec 23:03Z: The heartbeat counts the shadow book: each log's rows by status, and when it last graded
* `70aa8788` 8 Dec 23:58Z: The live check reads the shadow book's heartbeat line: open picks with no grading in 12 hours is a warning
* `a09d6b26` 9 Dec 00:16Z: The live check's shadow reader names its unused loop slot as one (_cat)

### Section 2: the visual audit (40)

* `9cf7250d` 9 Dec 00:01Z: A thumb's target on a touch screen: 44 px rows where a row can grow, an invisible reach where it cannot
* `5f2cfd1d` 9 Dec 00:01Z: Signed out on a desktop, the top bar fits: Ask goes to its mark while "Get picks" shows, 1280 to 1599 px
* `4f948714` 9 Dec 00:01Z: The page holds a screen before its data lands at every width, not only on phones
* `89078e37` 9 Dec 00:08Z: The Simplified view is decided before the first paint: a desktop no longer draws the sidebar and then drops it
* `702621ca` 9 Dec 00:22Z: The visual audit's sweep: every page at the brief's shapes, both themes, signed in and out, pinned and run in WebKit
* `0c8da0d0` 9 Dec 00:53Z: rendercheck serves the Live tab's report read from its data folder
* `d3560749` 9 Dec 01:28Z: The plans button on a members' page takes a thumb on a touch screen
* `23e476c0` 9 Dec 04:37Z: The sweep reads leaks and faint marks: an emoji, markup or a missing value printed on a page, and an icon or picture lost in its ground
* `f6817890` 9 Dec 04:37Z: A number that never arrived prints as a word: 'no price' on an Edge row, a dash on a long shot's opportunity tile
* `069b7fbd` 9 Dec 04:41Z: The sweep walks every desktop page with the Tab key: a control with no sign of focus, focus on something unseen, and a trap
* `e038affd` 9 Dec 04:44Z: The sweep sets the pages side by side: one class of control, heading or surface drawn two ways, and a page off its shape's margin
* `bccc310c` 9 Dec 05:08Z: The keyboard walk runs in Chromium only, so the nightly WebKit job does not read Safari's Tab setting as a trap
* `fcb29e8a` 9 Dec 05:14Z: The new sweep checks read the site's own rules: the sport logos are illustration, a field the page focuses is no missing ring
* `60044f7d` 9 Dec 05:14Z: Every signed percent and a player card's projection print a dash when the number is missing, never NaN or undefined
* `7afc6653` 9 Dec 05:15Z: The player page's form tiles fit 'Season' on a 320 phone: the label shrinks with its row, only below its own size
* `fca3ebd4` 9 Dec 05:16Z: The drift check compares margins by shape and by who is looking, so the sign-up wall sets no member's usual margin
* `5c9804d0` 9 Dec 05:16Z: The Record's range buttons draw in the site's face, not the browser's default
* `88dd8c0a` 9 Dec 05:34Z: The true-minus test reads signedPct's real-number path and its dash for a missing one
* `04ad1243` 9 Dec 05:41Z: The Live tab's panels are folded as they are drawn, so nothing under them jumps when a read lands
* `ec69f6ae` 9 Dec 05:42Z: The Live tab's shift goes in the fixed list, and the report says gate 1272 stopped and its commits ride 1273
* `56c97847` 9 Dec 05:50Z: The home lays its deck with the rest of the home, so the NHL dashboard no longer jumps 1,100 px as it loads
* `2e631bc5` 9 Dec 05:54Z: The NHL dashboard's jump goes in the fixed list, and the signed-out shift is named the owner's decision
* `40c2944f` 9 Dec 06:14Z: The sweep reads every page at 200%: a desktop zoomed whole, and with only its text twice the size
* `d07ec02d` 9 Dec 06:15Z: DESIGN_QUEUE: one size for a section's title, as the sweep's drift check found it drawn two ways
* `3a34ce6a` 9 Dec 06:15Z: DESIGN_QUEUE: one size for the share button, as the sweep's drift check found it drawn two ways
* `8f569012` 9 Dec 06:30Z: The keyboard walk reads a date field and a colour swatch as a reader meets them
* `6447a074` 9 Dec 06:34Z: The open More sheet holds the keys and a screen reader; the page under it is out of reach
* `f9929841` 9 Dec 06:36Z: 200% goes in the visual audit: page zoom holds, the More sheet's keys fixed, text zoom's two findings the owner's
* `00aaf28c` 9 Dec 07:45Z: The leak check sees a value that never arrived after a sign: "+NaN% EV" was passed by on every sweep
* `147647ed` 9 Dec 07:45Z: The EV pill signs its own number: a held prop reads "−2.3% EV", a missing one a dash, never "+-" or "+NaN"
* `d6b877a7` 9 Dec 08:09Z: The arena's full screen fills the window and holds: on a Sim Game it left 0.12 s after the press, on an iPhone it never came
* `9d1e5565` 9 Dec 08:09Z: The taste pass on a phone, written up: the EV pill and the leak check that missed it, the Sim Game's full view, the game page's jump row
* `f163171a` 9 Dec 08:16Z: The open Bet it sheet holds the keys: Tab walked on through the board under its scrim and never reached a book
* `e6441c49` 9 Dec 08:21Z: A player's peek holds the keys too, and the three sheets share one helper: Tab no longer walks the page under any of them
* `12e77fe8` 9 Dec 08:21Z: The landscape keyboard, measured and written up: every form field stands above it; the sheets' keys fixed with it
* `b81d5a28` 9 Dec 08:33Z: A player's game log and his charts hold the keys and hand them back: Tab walked past them into the page, and closing left the keys nowhere
* `1fd956be` 9 Dec 08:33Z: The level-up card holds the keys and hands them back: Tab walked past Share into the page, and both ways out left the keys nowhere
* `6eeaa484` 9 Dec 08:33Z: Every sheet but the first visit's tour holds the keys now, written up: the log, the charts and the level-up card join
* `9b13a359` 9 Dec 10:16Z: The first visit's tour holds the keys: Tab stays in the tour and the page under it is out of reach, as in every sheet
* `643c5f9b` 9 Dec 10:19Z: The visual audit's last open keyboard row is fixed: the first visit's tour holds the keys like every sheet

### Section 3: code health and speed (17)

* `8300befe` 9 Dec 00:15Z: Each API route's answers are timed and their p50 and p95 ride the heartbeat; a slow route is a warning
* `30c47178` 9 Dec 00:22Z: docs/SPEED_2026-12.md: the audit's speed and code health, measured before and after
* `7c7965eb` 9 Dec 00:37Z: The gate's board-writer check knows rendercheck is a measuring tool
* `2b9f9226` 9 Dec 04:56Z: The bug scan lists every fit store nobody has refitted in 35 days, with its age
* `532b6f78` 9 Dec 04:59Z: A pregame sim the box cannot keep says so in the build's log, and the bug scan reads the sim build's log
* `f988ecdc` 9 Dec 05:01Z: Every day a league plays, its postseason included, is held inside the window its games are stored in
* `d56141d7` 9 Dec 05:01Z: Speed and code health: the silent-failure sweep run again, fit ages in the bug scan, season states checked and pinned
* `26ed37ce` 9 Dec 10:11Z: A settle pass with nothing new to read waits: 203 of 220 sampled passes graded nothing and spent 26 to 75 s on it
* `d382e56c` 9 Dec 10:12Z: The speed doc's settle item is built, measured, and its CLS table's member home row carries its fix
* `b1e57541` 9 Dec 10:12Z: Caches without a TTL, swept: the fetchers carry theirs, the direct readers read what cannot go stale; nothing to fix
* `d68251b5` 9 Dec 10:40Z: The football board stops carrying every priced player's logs: half its bytes, and his page asks for his own
* `d589f590` 9 Dec 10:41Z: The speed doc's second open item is built and the report carries gates 1280 and 1281
* `4764c339` 9 Dec 11:01Z: The form tiles' history card test answers his logs from the logs endpoint, as the box does since d68251b5
* `308954c5` 9 Dec 11:09Z: A fight pick is asked about from its card's day: the settle pass stops looking up next Saturday every five minutes
* `9c467a64` 9 Dec 11:15Z: The week's re-settle waits with the grade: 11.1 s of a settle pass that graded nothing
* `8a750a34` 9 Dec 11:17Z: The settle wait read live, and two of an idle pass's other costs follow it: the speed doc, the report, the plan
* `6185d829` 9 Dec 11:39Z: The cold-open test holds the board's requests: the page stays before its board, as the test means

### Section 4: the model audit, every sport (14)

* `d4ff65fb` 8 Dec 22:53Z: The gap test on the Most Likely history: by our chance less the market's fair, held out by date
* `1d063f19` 8 Dec 22:54Z: The Most Likely census tells a market never measured from one measured under the bar
* `641fc2a0` 8 Dec 22:58Z: The ranks check: each market's measured ranking AUC beside tonight's Most Likely funnel for it
* `711d53c9` 8 Dec 23:02Z: mapcheck --summary: each model doc's implementation map by state, and every rule not built
* `9072f08c` 9 Dec 00:31Z: Audit section 4: a model audit for every sport, each ending in a ranked fix list
* `8a91b51d` 9 Dec 00:37Z: H8, registered then read: the one board re-tiered with every pick priced above our chance a tier down
* `00849371` 9 Dec 01:44Z: NFL teammate effects refitted on the re-fetched box scores; a card's percent matches its multiplier
* `93bfdaaa` 9 Dec 03:44Z: H19: the Long Shots' claim read against what landed, with a haircut fitted on the nights before
* `4fb771ec` 9 Dec 03:45Z: Every sport's scorecard carries its Long Shots line, each pointing at H19
* `bea3dc35` 9 Dec 04:08Z: H3 for the NFL's counts: tackles plus assists price better on a negative binomial in ten held-out seasons
* `58f6a849` 9 Dec 04:10Z: S5: the NFL's tackles and receptions are priced on both shapes in shadow before any switch
* `e3494926` 9 Dec 04:44Z: The NFL audit's referee row says what was measured: refused against the close on 7,340 games, not 'untested'
* `1ddd3d78` 9 Dec 05:22Z: H23: the picks posted against their own projection, read against the rest before anything changes
* `351d1d51` 9 Dec 06:53Z: Hockey's two Wednesday reads, each against its bar: shots from every attempt adopted, line matchups not yet

### Section 5: parlays and SGPX (10)

* `49407e50` 9 Dec 00:58Z: Audit section 5: the parlays and SGPX, read off the record by kind, version, tier and leg
* `98cb7f52` 9 Dec 00:58Z: H9 and H10, registered then read: the report tickets by Best Parlays tier and by version
* `1d55f130` 9 Dec 00:59Z: Best Parlays says a game's tickets can change until it starts, and which ones the Record counts
* `0eb5d13c` 9 Dec 01:01Z: An uploaded slip with exactly a posted ticket's legs prices that ticket at the book's printed number
* `6dfd5243` 9 Dec 01:12Z: Correction: a posted ticket stays as posted since the lock of 21 November; the page, the audit and H10 say so
* `a9ac207f` 9 Dec 03:01Z: A book's refusal pressed on the desk is kept, and its pair screened from then on
* `b0a7109f` 9 Dec 03:03Z: The heartbeat counts FanDuel's and DraftKings' marks on each board's tickets
* `5d0fc81e` 9 Dec 03:06Z: The Bet it sheet says why FanDuel or DraftKings won't take a ticket
* `80c061d9` 9 Dec 04:04Z: Section 5.7: every sim builds one-story tickets in shadow, graded beside the posted ones
* `76d60325` 9 Dec 05:18Z: H22 registered: college basketball's and hockey's SGPX tickets land far under their claim, read forward before anything moves

### Section 6: the Pick of the Day (2)

* `87995ef4` 9 Dec 00:37Z: The Likely Pick of the Day's shadow log judges a game's start at the moment it chose
* `30672bb2` 9 Dec 01:02Z: Audit section 6: the Pick of the Day's record, the shadow that may replace it, and a pick every day

### Section 7: Sim Games and game reports (12)

* `8d7b730e` 9 Dec 01:05Z: H5 and H6 read: the Smith-Njigba signature and confluence, off the journal's picks and each game's kept sim
* `1ceffc77` 9 Dec 01:08Z: The board's self-check reads the game reports' picks, their parlays, the SGPX tickets and each game's sim
* `7fb6c04f` 9 Dec 01:08Z: Audit section 7: the Sim Games and reports, where each sport's sims stand and what this audit built for them
* `da787f2d` 9 Dec 03:56Z: Idea 1: every Sim Game says how each pick loses, counted off the games it played
* `8de7fc4c` 9 Dec 03:58Z: How a pick loses folds under the pick, in fewer words
* `ebc26a49` 9 Dec 04:13Z: Every game report opens on how its kinds of read have done this season
* `0663abb3` 9 Dec 04:15Z: The heartbeat counts each board's contradictions after every build
* `e1affb9d` 9 Dec 04:19Z: S6: every Most Likely pick is kept with its reads, for the confluence test as the brief wrote it
* `023508b9` 9 Dec 05:20Z: The boards against themselves go in 00w: the picks the heartbeat counts as contradicting their board's own numbers
* `246889dc` 9 Dec 09:56Z: Hockey's ice time, read on the games played since its width: 77.5% of real lines inside the range, where 54% were
* `838e9527` 9 Dec 10:46Z: The NFL sims' 6-12 third-down shortfall, read again: third down's alone, and a throw's depth never knows the down
* `9d58a179` 9 Dec 12:57Z: A night with no board still grades last night's sims: the NBA's line kept its record

### Section 8: methods to try (10)

* `1aa96bc6` 9 Dec 01:09Z: Audit section 8: eight methods, each aimed at where the books are thin, checked against the engine and registered
* `988c014e` 9 Dec 01:41Z: H14's first half: our chance blended with the market's fair, read per market
* `e9f7d776` 9 Dec 01:52Z: H16's first half: the teammates' lines timed against injury news
* `120cefeb` 9 Dec 01:56Z: S4: the alt rung kept in the shadow book, so H17 can be read
* `1503585d` 9 Dec 02:14Z: The alt rung's test keeps its own fixtures instead of importing another test
* `77e35e01` 9 Dec 02:44Z: H13's first half: the Sim Game's own chance at each pick's line, read against ours
* `e2231e1f` 9 Dec 02:46Z: H11's first half: each stat's stabilisation point, judged on seasons the fit never saw
* `d46e5581` 9 Dec 02:48Z: H12's first half: a small learner per league on what our chance misses
* `716b2550` 9 Dec 02:50Z: H15's first half: which picks the price moves toward by the close
* `8aef48bc` 9 Dec 02:52Z: H18's first half: opponent-adjusted team ratings against the market's spread and total

### Section 9: new things built (8)

* `eb06a795` 9 Dec 01:14Z: Audit section 9: the brief's thirteen ideas scored by value per unit of work, against what the site already has
* `f57340fc` 9 Dec 01:48Z: Ask the record: the settled picks cut by rest, side, price and book
* `c6af1980` 9 Dec 02:55Z: Idea 4: an Edge pick shows its safer line, off the Most Likely board
* `41f5c5a6` 9 Dec 02:56Z: Idea 11: What's new opens with what the models learned this week
* `424fbc12` 9 Dec 02:57Z: IDEAS: idea 6 (hedge and cash-out helper) was already built on followed slips
* `1bc272ac` 9 Dec 02:58Z: Idea 10: a member's edge map, from every tail and fade they settled
* `a7e75748` 9 Dec 03:05Z: Idea 7: a followed ticket's leg slipping away pushes once, saying why
* `023b54a9` 9 Dec 03:33Z: Idea 13: the owner's social kit, Instagram posts and reel covers in Night Form

### Section 10: data we could add (5)

* `48c95b55` 9 Dec 01:14Z: Audit section 10: the data candidates, each with what we already read, its terms, one hypothesis and its test
* `869e9eac` 9 Dec 03:15Z: Section 10's altitude candidate: NBA visitors at Denver and Utah against the market
* `6bfa3e5f` 9 Dec 03:22Z: Section 10's referee candidate: a basketball crew's past against the market's total
* `ced09f29` 9 Dec 03:33Z: The altitude read's unread count is a discarded slot
* `bcd8c28c` 9 Dec 03:36Z: Section 10: each remaining candidate's terms, as searched, beside its row

### Section 11: the truth on the site (4)

* `01b344e4` 9 Dec 01:13Z: The Record says its parlay and SGPX units are at our take price, not a book's quote
* `499018af` 9 Dec 01:28Z: Each product page leads with its own line in the Record's language
* `2845fac6` 9 Dec 01:34Z: The main record says its parlays and SGPX are at our take price
* `32fd43a4` 9 Dec 04:47Z: The UFC page leads with its record line, and every line under 100 settled says how far one standard error moves its units

### The owner's reports, fixed the night they came in (6)

* `539ae7d8` 8 Dec 23:40Z: DraftKings is never named for an assists over beside a steals under, and every ticket says FanDuel's and DraftKings' word
* `8ab44b75` 8 Dec 23:43Z: The Simplified view leads with the SGPX tickets, and every parlay card says FanDuel's and DraftKings' word
* `c522864d` 9 Dec 00:53Z: The Live tab carries every bet the site gives out, in the owner's order, the SGPX parlays leg by leg
* `2a721b57` 9 Dec 02:20Z: Plans, sign-up and Features name every product: Over/Under, Sim Games, reports, SGPX, long shots, live
* `9445ffcd` 9 Dec 02:39Z: FanDuel and DraftKings marks say what each book takes: Your Way, kinder numbers, one player's unders
* `349469c3` 9 Dec 02:44Z: Your Way on FanDuel's mark is set off by a dot, not a drawn line

### Reporting back: the report, the plan and the box's list (20)

* `8ed6a08e` 9 Dec 00:22Z: The audit's hand-off file lists the owner's reports from tonight and what each still leaves open
* `490189c0` 9 Dec 00:54Z: The audit's lists carry tonight's Live tab report and the shift it still has on a cold open
* `6e8a3274` 9 Dec 01:30Z: Audit hand-off: where session 1 stopped, and nothing new to run on the box
* `2cf418f2` 9 Dec 01:35Z: Audit plan: the take-price label reaches the main record's total
* `260ffedc` 9 Dec 01:52Z: Audit hand-off: the night's later builds, and 00w's two new reads
* `16b077d3` 9 Dec 01:56Z: RUN_NEXT: the shadow book's fourth log is read by the command already waiting
* `49fbef51` 9 Dec 03:02Z: Audit hand-off: where this session stopped, and five more reads in RUN_NEXT 00w
* `ccbdcc31` 9 Dec 03:34Z: Audit hand-off: section 10's two reads, ideas 7 and 13, and 00w at fourteen commands
* `deaf69ec` 9 Dec 05:17Z: The night's report and hand-off: the numbers that went the wrong way first, what shipped, what waits on the box and the owner
* `b22cd338` 9 Dec 05:24Z: The report carries every box command in one block, and 00w's count is the true one: nineteen
* `b3b23532` 9 Dec 05:25Z: The report's measure is named for what it is: +BE, hit less the price's break-even, beside what WAP would add
* `1b6465df` 9 Dec 05:26Z: The hand-off notes carry the real clock: H22 at 05:19Z, H23 at 05:23Z, 00w counted at 05:24Z
* `982f3971` 9 Dec 06:16Z: The report's taste decision names the four DESIGN_QUEUE items, and its box paragraph is wrapped as the rest
* `a65bc158` 9 Dec 06:43Z: The report says what is pushed and why it waits: gates 1273 to 1275, live once the box's weekly jobs let it restart
* `84059f4b` 9 Dec 08:22Z: The report reads the Record again at 3:17 AM ET: the late games moved hockey's SGPX and Most Likely, nothing else
* `759e2434` 9 Dec 10:43Z: RUN_NEXT's pick-up note for the morning: nothing new to run; what is new on the site
* `ef3ca6c7` 9 Dec 10:48Z: The report's units table read again at 05:41 ET: one more night, the NHL's game parlays −10.00u on 10 the most
* `a56a071c` 9 Dec 12:41Z: Read live at 12:04Z: the NFL board at 354 KB where it was 1.47 MB, and the re-settle 0.0 s on idle passes
* `555796ac` 9 Dec 13:02Z: The afternoon's two checks read early: 8 December's books, every league's sim record, college's sit draw at 18 games
* This file's own commit, with the report's pointer to it and its after-12:40Z block

### The afternoon: the owner's requests and decisions (25)

The owner's requests (screenshots, 9 December): "everything need to match", no old chart left where the new one
lives; the missing photos on the one board, the parlays and SGPX; drop "our 6 likeliest" from the Sim Games record;
the morning alert to carry the night's game parlays and SGPX; FTN's charting approved. Then every one of the eleven
decisions, yes ("I say yes to everything if you think everything improves the site").

* `a8da5ecd` 9 Dec 13:51Z: The sign-up wall holds at 200% text: no sideways pan, the Member column in reach, the away dock out of the keys
* `fa552bd6` 9 Dec 13:56Z: The Streak's styles load with the Streak: 4.6 KB off every first visit
* `ae8e15ba` 9 Dec 14:09Z: The pick a tap opened draws the markets' chart, with a line the reader moves
* `b701d37d` 9 Dec 14:12Z: The sign-up wall is decided before the first paint: a signed-out desktop no longer jumps 64 px
* `536c8957` 9 Dec 14:22Z: Every pick and leg on every board wears its player's photo: the one board, the game's parlays, SGPX, the reports
* `d9c1d101` 9 Dec 14:23Z: The heartbeat counts each board's bets on a player and how many still draw initials
* `aec2f9b7` 9 Dec 14:25Z: A kept Over/Under pick counts the reads it lists, on its own side: no more "6 of 5 reads on the over"
* `2aaf9b10` 9 Dec 14:36Z: Last night's alert and email carry the night's game parlays and SGPX, each its record and its units
* `bd003ea7` 9 Dec 14:40Z: Two tests follow this morning's changes: the pick page draws the new chart, and the wall's class sits on the root
* `66892d4d` 9 Dec 14:40Z: The wind's streamlines are classed stream-0 to stream-3: a one-letter class claimed every class starting with s
* `9c5ce0de` 9 Dec 14:40Z: The Sim Games record counts our final and each sim game, never "our 6 likeliest" scores
* `ad982ffa` 9 Dec 14:52Z: The play-by-play's numbers live with the game page, and the chat's room key with the chat: 209 B off the first visit
* `c4681a4d` 9 Dec 14:58Z: Every prop card on the boards draws the new chart with its line to move: the old "LAST 10 GAMES vs PROP LINE" is gone
* `c0c25ece` 9 Dec 14:58Z: The kept Over/Under pick's test imports the page's fixtures on first use, not at module scope
* `f2a9805a` 9 Dec 15:00Z: FTN's charting is credited as FTN Data via nflverse wherever the site quotes it
* `fd31a7f7` 9 Dec 15:02Z: FTN's charting, approved: its test runs again on the box with this season held out (RUN_NEXT 00x)
* `8dea3c22` 9 Dec 15:07Z: H8 switches itself on when its test passes: the board's picks priced above our number then sit one tier down
* `4420f8fc` 9 Dec 15:18Z: H9's class check runs in shadow: every ticket is tiered both ways as its game starts, and the page switches only when its test passes
* `4f426081` 9 Dec 15:25Z: A section's title is one size on every page: the home deck's head, which the board lives in, wears the house's 13.5 px at 700
* `46c96372` 9 Dec 15:26Z: The share button is one size wherever it sits: a player's page draws the site's button, as a game's does
* `87a6807f` 9 Dec 15:34Z: The phone top bar gives every control a thumb's box: under 381 px a fresh stamp gives way, and no icon's reach is clipped
* `bd9e1342` 9 Dec 15:35Z: Four of today's tests print the footer the runner counts, so run_tests.py scores their tests and not zero
* `4bc5cc78` 9 Dec 15:43Z: A phone on its side reaches the picks: a short screen wears the board's phone layout and the art stands aside
* `4be435c6` 9 Dec 15:46Z: A game page on a phone opens on its jump row: the markets' two panels come after it, in a card of their own
* `99c948fd` 9 Dec 16:07Z: The Edge page's placeholders stand where its picks land: a throttled desktop load no longer jumps 0.26

### The evening: college basketball, the What-if Sim, MLB's switches and the talent read (11)

The owner, 9 December: "NCAA college basketball is not getting any most likely picks or game report picks or parlays
or any of that, so go fix that as well." Measured first (section 2, item 9), then:

* `57b8a5bb` 9 Dec 17:15Z: Each bought game's prop menu counts its props quoted on both sides and on one, and the board names the events the pull dropped
* `5bc470e6` 9 Dec 17:23Z: H24: college basketball's points join Most Likely when their own forward record beats the price
* `9cc45302` 9 Dec 17:26Z: The What-if Sim's first number: what the close does to a basketball team when one of its top three sits
* `1fa60f37` 9 Dec 17:32Z: Each MLB rule behind its own switch, and the read that says which earn their place on 2026's second half
* `a55e2397` 9 Dec 17:52Z: Four college basketball schools resolve by the books' names, and an alias never peels into a school's own name
* `fe5d4ff9` 9 Dec 17:53Z: The FanDuel and DraftKings test runs baseball's book rule instead of reading it off the source
* `2f42f90a` 9 Dec 18:33Z: H24's state rides the heartbeat's shadow line, and the shadow book's test keeps its own models folder
* `973731a4` 9 Dec 18:48Z: H25: college football's recruiting prior, read held out on 2022-2025's first four weeks
* `11a88d3d` 9 Dec 18:55Z: A college game whose props the pull does not buy says so, not "books usually post them"
* `b187ef4c` 9 Dec 18:59Z: H25 reads a season's first four weeks by the calendar: the backfilled seasons keep no week number
* `8429a3ef` 9 Dec 19:06Z: A locked board's Edge picks say they are part of the subscription, not that no prices exist

### The night: the 00v to 00y paste, read and fixed (11)

The owner pasted every read in 00v to 00y. Each was read against its bar (the report's section 0). Four were measuring
the wrong thing, one crash had reached a phone, and the bug scan and the grading check named the rest:

* `a9547601` 9 Dec 22:48Z: An NFL ticket filed under its week sits on its calendar day in H9, H10 and the scoreboard ("2026-W14" sorted after every December date as text: H10's "fails: 187 of 868" was all NFL)
* `d6c05a11` 9 Dec 22:57Z: The Live tab draws before its board arrives instead of throwing on a missing board (the bug scan's one crash, Safari on an iPhone)
* `201a9ddc` 9 Dec 22:58Z: The ratings and altitude reads judge against the market's close, never a row's placeholder (engine/gamemarket; H18's "17 of 36 clear" withdrawn)
* `09cb3184` 9 Dec 22:59Z: The crews read judges against the tape's closing total and says whether a crew or a close is missing
* `a0d3578d` 9 Dec 23:00Z: A hockey or baseball team page shows no line and no record against the spread
* `b6fa0aff` 9 Dec 23:05Z: A stuck prop the settler holds is named as held, with the game holding it, never "gradeable now" (the 116 MLB picks)
* `b1a3afd8` 9 Dec 23:07Z: The three files the box writes beside the databases are ignored, as the self-update asked
* `0a0486ee` 9 Dec 23:07Z: A basketball injury board that answers with nobody on it is read, not "unreadable"

Then the paste's own consequences: its verdicts written into the report (section 0), the register, the changes log
and RUN_NEXT 00z, and H16's second half, built because its first half showed a window in the NBA:

* `b4067650` 9 Dec 23:13Z: The 00v to 00y paste, read against every bar: the report's section 0, the register, the changes log and 00z
* `cad33c9c` 9 Dec 23:18Z: H16's second half: the NBA's teammate picks posted inside the news window, against those after the move
* `0d62d275` 9 Dec 23:18Z: H16's second half registered in the plan, the methods, the report and the home docs; 00z runs newslag too

### Not this session: the nightly code-health run, merged (1)

* `b3e25f5d` 9 Dec 12:05Z: An empty board says which kind of empty it is, so the check stops guessing; a browser sweep with no browser is red

### Not this session: the nightly code-health run of 10 December (1)

The suite (21,675 tests), the browser checks (1,638) and the import sweep were green; the live check found one bad
thing nothing had been reading, and one of its five warnings was the check's own fault:

* 10 Dec: The deep refit's run is read by its last word, and a page says which leagues it weighed — two checks that
  were wrong in opposite directions. The refit of 10 December ended after 25 minutes of its 50 with no exit code,
  not cut off, its last line a piece *starting*: it was stopped inside `nfl_props` and every check stayed quiet
  while the round's own line blamed a budget the run never spent (one processor at load 4.5, every weekly child
  first in line for the OOM killer). And the Over/Under page dropped a league with a full slate but no quoted line,
  so "no cbb, nhl board in it" was said of two boards that were built, fresh and carrying 19 and 11 games — the
  same morning the page's empty tab could not say when those lines land, because the sentence reads the league row
  that was never written. Both pages now name every league they were handed (`weighed`), so the warning means what
  it says: a board that never reached the page.

**Lighthouse, 10 December: the first screen shifts, and the commit is known.** Median of three on the mobile preset:
performance 75 (baseline 81, within slack), largest paint 5.2 s, blocked 187 ms, **layout shift 0.105 against a
baseline of 0.0** — the one number past its bar, and past it on three runs in a row. It is `b701d37d` (9 December,
"The sign-up wall is decided before the first paint"), working as written: `boot.js` puts `walled on-wall` on
`<html>` from the first paint, the wall hides the top bar, and on a device the server then does *not* wall the bar
arrives late and moves the page 64 px. Measured three ways — a fresh profile shifts (0.078, and 1.000 under load),
a device carrying `qb_welcome_v1` or `qb_nowall` never does. That commit traded a 64 px jump on every signed-out
visit for one on a device's first visit, which is the better trade and is why the baseline is not being rewritten.
What it also means is that Lighthouse, which always runs on a fresh profile, will call the first screen SLOWER every
night until the wall reserves the bar's height instead of hiding it — the owner's call, since it changes the
landing page.

### 10 to 14 December: the owner's sign-in report and two scheduled checks (4)

The owner, 10 December: a new account "doesn't have you logged in", and signing out took effect only after backing
out of the page. Both were the page, not the server: the top bar's account chip was drawn once at boot, and signing
out redrew two pages and left the rest showing the member.

* `033fbda1` 10 Dec 22:33Z: Signing in shows in the top bar at once; signing out is immediate and says so (every way out reloads onto the account screen with "You’ve been signed out"; browser test with a control)
* `9bd30d06` 10 Dec 22:52Z: The sign-out sentences use the site's typographic apostrophe (live 23:45:52Z with gate 1306)
* `5dfb4c33` 14 Dec: College sims' bench lean read at 156 games on version 8: the grading's floor, not the men who sat; nothing changed (SIM_DATA_AUDIT 2)
* `fcde13ac` 14 Dec: A count switch that waits says why, and the heartbeat shows what held it — the count curves (step AKN) were measured on 1 December and both leagues' switches were still off two weeks later, with nothing public to say which of the refit's waits held them

The promo code the owner reported the same night is not code: the site answered "not valid" to a signed-in account,
so the code is not set on the box as the running service reads it (or is malformed, used up, or added without a
restart). It is set in the box's environment file; a read-only check was handed over, and no code name is written
in this repository.

### 14 December: the open iPhone Duo on its side (6)

The owner, three screenshots from their open iPhone Duo on its side in the App Store app (1000 x 703, the strip
beside the clock 80px on the right), the NBA board on the left and a live Spurs-Celtics game beside it: "fix how
glitch this view is". Measured at that size before any change: the list pane was wider than itself on every list
(406, 598 and 420px of content in 399), the top bar's last buttons, the score bar and the game's pane ran under the
strip, the game chat was a 360px bar over the plays, the game's row of tabs went half under the score bar, and the
card for the NBA Cup final (Hinkle Fieldhouse, Indianapolis) said "Boston".

* `31572e6e`: The open Duo on its side holds its two panes: the list pane wears a phone's blocks and never moves sideways (367px of content in 367 on all eight lists), the page stops at the strip, the chat beside a list is a button, and the score bar's watchers draw their lines from the pane (browser test with a control)
* `77185caa`: The pane's rules that name a block by id sit beside the phone's own, ahead of the sheet's tokens-only end; the comments name the owner as the owner
* `a1eb0a59`: The first visit back under its 384 KB budget (it had gone 485 B over): the Sleeper league's fetch and panels moved to js/fantasy.js, the only file that calls them (393,701 -> 391,442 B)
* `d90f6938`: A neutral floor is named on its game card: the scoreboard's arena is kept, an NBA board's neutral game carries it, and the card reads "Hinkle Fieldhouse · Indianapolis" (or "Neutral site"), every other game its home side's town (4 tests, all 4 fail before)
* `2bfe860a`: test_roster_calendar reads the Sleeper panel where it lives now (gate 1309 caught it)
* `1086955f`: Beside a list the game chat's button sits at the empty end of the league row, over nothing: at the foot of the game's pane it still covered two thirds of the court's Full screen button

The count switches, read on the heartbeat once `fcde13ac` was live (14 December 14:09Z): the NBA's league refit last
finished on 11 December but its count markets' calibration is still the one fitted on 17 October (all eleven off the
narrower curve), college's finished on 10 December with its calibration from 29 November (four markets); the
calibrate step has not written either league since. The 14 December deep refit spent its 45 minutes on `nba_spread`
(set aside as too long), and the round of 9 December still owes nfl, cfb, nba, cbb and nfl_props; the reason each
switch waits is recorded on the heartbeat by the next refit that reaches the league. Nothing was set on the box.

### 14 December: the NBA's game report picks and parlays, read against the record (4)

The owner: the NFL's reports, parlays and SGPX did very well over the weekend; the NBA's reports and parlays carry
too many unders on assists and rebounds that miss, and too few overs on points and rebounds. Read on the public
record (record.json, 14 December):

* The NBA report picks since 15 November: 1,207 settled, 793-414 (65.7%, said 63.2%), -1.98u. Overs 494-232
  (+0.33u), unders 299-182 (-2.31u). The worst market and side: rebounds-plus-assists unders, 15-26 (-1.51u).
  Assists unders went 34-13 (+0.69u).
* The whole NBA Most Likely book (4,953): assists unders hit 64.7% where we said 59.9% (+5.7%) and overs 66.9%
  where we said 61.6%; rebound unders 56.7% where we said 59.0% (-2.8%), rebound overs 66.5% where we said 62.7%
  (-1.7% at their prices); rebounds-plus-assists overs +9.9%, blocks overs +21% (42).
* The game parlays (+72.1u three-leg, +56.5u two-leg since mid-November): assists legs hit 71.2% where we said 63.5%,
  rebounds 66.5% where 63.3%, steals 64.5% where 66.0%, rebounds-plus-assists 46.7% where 55.0%. On the 48 newest
  tickets the record lists (most of them 12 and 13 December) the unders' legs went 26-38 (steals unders 22-30) and the
  overs' 42-13; over every ticket of 10 to 13 December (/api/record/day, book=report) the unders' legs hit 58%
  (131-93; steals 96-55) and the overs' 64% (230-128). The NBA's report calendar read -27.2u on 12 December and
  -10.9u on 13 December.
* Points: every NBA points prop is refused by the Most Likely board ("this market ranks under the bar": the box's
  weekly held-out ranking of our points chances falls under the 0.60 the board asks), and the points market has been
  benched from the parlays since 18 November (63-71). Points overs the reports did post went 45-24 (-0.34u).
* Read again on every settled report pick of 27 November to 13 December (/api/record/day, book=report, 17 days):
  * Assists unders went 19-7 (73%, priced at 63%); in the last week alone 6-7, where we said 60%. Blocks unders went
    3-7 in the last week (four starting centers' 1.5s lost on 12 December alone), 26-14 over the 17 days.
  * The unders that lose to their prices: steals at 1.5, the most posted under (116, hit 62.9% where the price asked
    68.3%), rebounds plus assists (7-10) and threes (4-5). Rebound overs, the most posted pick (207), hit 69.1% at
    68.0%; assists overs 69.6% at 67.7%.
  * No NBA report has posted a points pick since 2 December. On 3 December a report's picks became its tickets' legs
    (the owner: "make the 'picks' in the game report just all the props we use for the 2 and 3 leg parlays"), and
    points were benched from the legs. The record's stake plan released the NBA's points on 10 December (61 graded
    since, +10.8% at flat stakes; a bench lifts by itself once 60 graded since make money), but the tickets read the
    bench without the stored plan, so for them it never lifted: the live board's pick census counted 4 of 40 report
    picks "benched" on 14 December. The 30 points overs posted from 27 November to 2 December hit 63.3% where their
    prices asked 68.2%, so the leg learner (`97b6d4c3`) is the check on them once they ride.

* `e7694637`: An NBA under on rebounds plus assists rides no ticket (three-leg, two-leg or SGPX) and goes behind
  every other bet on a report's card; the board keeps it as a single (switch QB_RECORD_OFF_LEGS=off)
* `97b6d4c3`: Parlay legs learn each market's overs and unders apart (engine/legfit "market|SIDE" cells, learned on
  the box after each settle pass, held out on the newest legs): the record's over-claimed unders are pulled down and
  its under-claimed overs up, so the tickets lean on the legs that hit (switch QB_LEG_SIDES=off)
* `5a8b513c`: A bench the record has lifted puts its market back on the tickets: the legs and the heartbeat's pick
  census read the stored stake plan once a build (gameparlays.stake_plan), so the NBA's points ride again, and with
  them a report's points picks; the NFL's quarterback completions, still benched, do not
* `9e4c0c6e`: The board's best bet (the card on a day the Pick of the Day sits out) hears the same lifted bench

### 14 December: the sims against real players, the checks that read the picks, and the parlays by game (6)

The owner: the NFL's reports, parlays and SGPX did very well; the NBA's should too; "multiple Lions sim games" gave
Jared Goff "like 6 rush attempts with like 30 rushing yards" though "he's not running like that"; "the nightly checks
aren't doing much and the weekly checks aren't doing much"; and "the game parlays are kind of in a bunch of different
spots and it's kind of hard to find them".

* The NFL sims, measured on a Lions-like side played locally (a passer of 2.0 carries a game at 1.8 yards): with his
  backs projected in full he carried 2.3 to 2.6 times a game, six or more in 4% to 7% of games. When the board
  projects fewer carries for the backs than the side runs (12.5 and 6.5), the calibration handed the room they left
  to every man it does not price, the passer's designed runs among them, with no ceiling: his share went from 0.021
  to 0.101 and he carried 4.67 times a game, six or more in 35% of games; a slot receiver's carries went up five
  times; the lead back fell under his projection.
* The Sim Games record graded every man's range by stat alone, so a passer's carries were read with every back's
  (the NFL's carries: 8.8% under the range and 9.5% over it, about right, on 147 lines on 14 December). The
  heartbeat's learned roles already showed the NBA's bench players playing about 3 minutes more than the sims'
  middle (some of it the box score's: only a man who played is graded), and nothing read the middles at all.
* The scheduled checks: the nightly ran the tests, the browser checks, Lighthouse and the heartbeat's jobs, and
  never read whether a pick, a parlay or a sim was any good; the weekly sweep of 13 December never started (the
  account's usage limit). Run by hand on 14 December's public record, the new record check names exactly what was
  found by hand that day, and the NFL's anytime touchdowns on Most Likely (75.7% where we said 60.1%, 70 picks).
* The gate's player-page browser test failed in the full run twice and passed alone: two races in the test (a draw
  read the instant two asks were seen; a load event held by the files the test holds).

* `b112a4c2`: NFL sims, VERSION 33: the runs the projected backs leave go to the backs; a passer's designed runs are
  his own and an unpriced back takes at most twice his own share. The same Lions game: 2.44 carries a game, six or
  more in 4.7%, and the lead back over his projection. College keeps its fill until its own passers are measured
* `28a7bacc`: The Sim Games record reads each stat's lean by position and names the men the sims run off their own
  games over three or more graded ones; the heartbeat carries the counts (`off`), the live check warns on them
* `1147e172`: engine/recordcheck: a released bench still counted benched, report markets and parlay legs far under
  what they should hit, and Most Likely sides whose chance is too high or too low, from the public record
* `646e990f`: The player page's browser test holds under the gate's load (twelve of twelve with three at once)
* `bd761fdd`: Best Parlays has a "By game" tab, second: every game's tickets under its game in the order the games
  start, three-leg, two-leg and the scorer pairs, best first, with the ranked tabs' own cards and Bet it buttons
* The nightly and the weekly scheduled tasks now run the record check, read the sims' counts, lead their reports
  with what costs money or wins, and say "the owner"

### 14 December: why the NBA's picks are rebounds, assists and steals, and a door for the points unders (4)

The owner: "I don't want too just remove the rebounds and assist legs if they are still doing good, it just seems like
every game report and all parlays and all picks is either just rebounds or assists or steals so we need too figure out
why we are not offering other picks too not just take those picks off the game reports".

* Nothing was taken off but one market and side: the rebounds-plus-assists under (15-26 on the reports, `e7694637`),
  which the board keeps as a single. Rebounds legs and assists legs ride as before, and the leg learner (`97b6d4c3`)
  moves each side by its own record.
* Why the mix, on the NBA board of 14 December (its Most Likely census, nba.json):
  * Every points, points-rebounds-assists, points-rebounds and points-assists prop is refused for the rank alone,
    416 of the 881 offered, and the refusal comes before a ladder is priced, so their alternate lines (115 points
    props and all 103 PRA props carried one) are never looked at. The 50 shown were rebounds 19, assists 10, threes
    10, rebounds-plus-assists 8 and blocks 3.
  * A ticket leg has to be 60% likely at the lower of our chance and the book's own (`book_capped`, since
    21 November: the legs the market did not rate that likely hit 57% and 59%). A points or PRA main line is hung at
    the player's median, near even at the book on both sides, so it is never a full leg. Steals, blocks, a big man's
    assists and a guard's rebounds are counts hung at a half (0.5, 1.5), where one side is priced -160 to -250: those
    are the legs the tickets are made of, and a report's picks are its tickets' legs (since 3 December).
  * Points were benched from the legs on 18 November; the record lifted the bench on 10 December and the tickets did
    not hear it until `5a8b513c` (pushed with gate 1313).
  * Threes reach the board thin, and it is ours, not the books': the afternoon board's own menu count (`43f40b68`)
    had 114 players' threes quoted on both sides and 15 offered to Most Likely, where every other market kept most of
    its quotes (points 119 of 136, rebounds 126 of 133). All 187 of that board's skips were "model and market
    disagree" (past 12 points apart, an input is wrong): at least 72 of them threes by the counts (the 1,134 two-sided
    quotes less the 1,107 analyzed or skipped leaves 27 lost before the clamp). The NBA's threes are priced on
    a count curve as wide as the league's fitted game-to-game spread (1.07 of a man's average), measured on 1 December
    to read far worse around our own number, which already knows his minutes, than half that width; the narrower
    curve is built and waits on the deep refit to fit the NBA's calibration on it (the heartbeat: the count switch
    off, every NBA market's calibration still fitted on 17 October). The refit's round of 9 December still owes the
    NBA: on 14 December's run the NFL's player memory took the time and nothing finished. The box's one CPU is the
    owner's call.
* What the record says of the picks the board is not offering (the looser-gates book: main lines the board priced and
  did not post, graded at the books' prices, as record.json read on 14 December). The NBA's overs went 675-683
  (-2.6%, 1,358) and its unders 333-271 (+8.0%, 604). Points overs 175-180 (-4.5%), PRA overs 103-96 (-0.0%),
  points-rebounds overs 116-122 (-7.2%), points-assists overs 93-100 (-7.9%); the same four's unders 92-52 together
  (+15.7% to +28.8%). Threes 37-26 (+11.8%), blocks unders 24-21 (+12.2%), assists unders 45-38 (+12.8%), rebounds
  overs 69-69 (+2.1%). So an over on points is the one pick the record says not to add as the model stands, and an
  under on points the one it says may pay.

* `5f8b0f56`: H24's second registration: the four points markets' unders, read as ONE forward test on the gap log
  from 15 December (150 decided rows, the interval clear of their prices). A pass admits the unders alone, main line
  or rung, to Most Likely and from there to the tickets and reports where a leg clears its floor; the overs stay under
  the bar. Nothing changes until a pass; `homecheck.py livebar` reads where it stands
* `43f40b68`: The board's prop menu counts, market by market, the players the books quoted on both sides and on one
  side only, so where the threes stop reads from the public board after the next NBA build (counts, never a number
  or a price)
* `ba7458c3`: The record check holds a report side already answered at the count it had then (the rebounds-plus-
  assists unders, 15-26 when they came off every ticket) as a note, and reads the picks graded since on their own:
  run live after the push it exits clean, with three warnings (the NBA's Most Likely assists and rebounds overs, and
  the NFL's anytime touchdowns, hit more often than we said) and the note
* `11671a9e`: The basketball boards publish their skipped props by market (`skips_by_market`): each market's
  skips, how many the model and market gap killed, and which way the model leans there, so the threes' cost reads
  build by build until the count switch is on

### 14 December: threes back on the NBA board, a market at a time (1)

The owner: "we also don't have player 3 points made on the game report either so fix that and figure out why bets
and shit r missing and add them and make sure they are winning good pick. The game reports need to have the best
picks possible and look at ALL markets".

* Threes were never more than one to four a day on the NBA's reports (the public day records, 28 November to 13
  December), and on 14 December's board the books quoted 114 players' threes on both sides where 15 reached Most
  Likely. Where threes did reach a pick they held up: Most Likely's threes hit 63.8% (overs, 406) and 64.7%
  (unders, 371) where we said 62.0% and 61.7%; the reports' went 58-36 (-0.6u at their prices); as ticket legs
  34 of 58 (three-leg) and 24 of 36 (two-leg).
* Every market the books post on the NBA reaches the board's door: points, rebounds, assists, threes, steals,
  blocks and the four combos (turnovers are bought and not posted). What stops each: threes the wide count curve
  (this entry); points and its combos the rank bar and the ticket's leg floor (H24's sided test, `5f8b0f56`); the
  rest flow.

* `238931e1`: A new piece of the deep refit round fits each NBA count market's calibration on the narrow count
  curve in its own child, threes first, keeping what it fitted when a run ends part-way; the first market fitted
  throws the count switch, and the board prices each market on the narrow curve only where its own calibration
  carries the stamp. It joins the round under way ahead of the NBA's own fitters, so the box's next run (and the
  round's catch-up run, the round being five days old) starts with threes
* Read again on the board of 14 December, 13:03 ET, once `11671a9e` was live: the clamp skipped 186 props, 97 of them
  threes (of the 114 quoted both ways), and on those threes our over was 22 points above the market's on average
  (`over_gap` +0.222); next were points-plus-rebounds 24, points-plus-assists 15, points 14 and PRA 13, the rest 7
  or fewer. The curve's width alone cannot put the over that high: a wider curve lowers the over below a player's
  mean. What the board applies to threes is a correction fitted on 17 October, on a projection it no longer makes:
  threes read shot volume from 4 November (`1b63d45a`) and lean to the newest games from 30 November (`85f30b05`).
  The NBA's calibration step has written none of its eleven markets since then (above). The new piece refits all
  eleven, threes first, on today's projection and the narrow curve. `calibrate.py` fits each market's
  alternate-rung key (`<market>@ladder`) beside it, with the same stamp. If threes still sit more than 12 points
  from the market after the refit, the clamp keeps them off, and the threes projection is the next thing to read.
* The same clamp cost NBA alternate rungs their number. The likely census counts these under "no number to price
  the rung": `rung_probs` leaves out a rung the clamp kills, and an NBA row has nothing else to price it. On the
  12:37 ET board that was 298 rebounds rungs, 57 assists and 32 threes, where 101, 67 and 11 were priced. The
  15 December check-in reads both counts again after the refit.

### 14 December: the checks read what the threes and the sims showed (2)

* `181d6bce`: The live check warns when a league in season has gone three weeks without its calibration being
  refitted. It reads each league's newest and oldest fit day, which `deepfit.temperature_ages` puts on the
  heartbeat's weekly deep refit. It counts calibrate.py's own entries only: not the journal fitter's, the book
  fitter's or the alternate rungs' keys. The bug scan's fit ages could not see the NBA's 17 October calibration: they
  read each store's file date, and this store is shared, rewritten every week by college's fit and the NFL's.
  The nightly check's instructions read it too (4 tests, all fail before).
* `370e4f50`: The sims' count of men run off their own games says how many in all and in which stat. The record
  names twelve at most (`OFF_KEEP`), and the heartbeat's first reading had hockey and college basketball at exactly
  twelve, so it could not say how many more there were, or where. The record now keeps the full count and each
  stat's split (`low`: the sims' line under the real one; `high`: over it). The heartbeat carries both as numbers,
  never a name, and the live check names the stats with the most men (4 tests, all fail before).
* `f4ceed53`: A count market's calibration child now gets a fitter's whole 45 minutes, not 20. The walk was timed
  per market here on a synthetic NBA history: 1.6 to 2.6 seconds a market for 9,000 player-games, linear in
  player-games, threes and points the heaviest. The same history with three times as many games a player took 28.7
  seconds, against 24.3. The real history is seven to fifteen times larger, so the whole fit runs about an hour on
  the box, which explains the October calibration: the one child outran its 45 minutes and was set aside.
  Run on a history with zero-minute games, centres who never make a three and three-game careers, the one-market
  fit stamped all eleven markets and their alternate-rung keys, with no error. So a market that cannot finish is
  the risk, not a market that fails. Twenty minutes was a margin of about three, and a market set aside waits a
  week, so threes, first in tonight's run, may take the run (2 tests, both fail before).
* `98342021`: Gate 1322 failed on `test_against_a_real_file_a_held_lock_no_longer_fails_the_waiting_write`: all
  three of the waiting write's tries met "database is locked". The holder had let go on a 0.3 s timer in another
  thread, inside the tries' 0.6 s, and with eight test files running at once that thread woke late. The waiter's
  own connection now lets the holder go the moment its first try has waited out SQLite's timeout and failed. The
  write still survives a lock held past one timeout, the retry still saves it, and the test asserts exactly one
  failed try. The old test could not be made to fail here: 24 of 24 runs passed, eight at a time beside two CPU
  hogs. The gate's traceback is the evidence.
* `5ae53e68`: The heartbeat names which positions' stats the sims lean off. College football's first reading was
  "9 position stats lean off the real ones", and only the members' record said which. Each leaning position stat
  now goes up as its lines and its simulated and real averages, never a name. The live check names the three that
  lean furthest, as "QB rush_att: sims 6, real 2.5 over 24 lines" would read for a passer the sims run too often
  (3 tests, the first two fail before).

### 14 December: the owner's answer on NFL raises

The owner: "Yes turn on NFL raises".

* `1e261078`: The record may raise an NFL Most Likely chance toward its price. The NFL's anytime-touchdown picks went
  53-17 (75.7%) where we said 60.1%, +17% at their prices, over 70 picks and two weeks. A correction that could
  only lower an NFL chance could never show that. The NFL now joins the NBA and hockey (21 November): its picks may
  rise toward the price, never above it, and its agreement correction runs. Each is saved only when its held-out
  bar passes on the NFL's own record. The board learner refits a league at most every three hours, and only once
  it has newly graded picks, so the first NFL fit that may raise comes after Monday night's game is graded, and the
  board shows it from the next NFL build. College football stays lowering only. The tests that used the NFL as the
  league held to lowering now use college football (3 new tests, all fail before).

### 14 December, evening: two reads every board paid for

* `7a960c15`: The bet-slip links get a folder of their own. The links banked from each odds pull sat beside the paid
  odds files in `data/cache`, so every board's publish listed that whole folder to find them. On the 4:28 PM ET
  heartbeat that listing was 21.2 of the NFL board's 21.4 seconds of reading links, all 17.5 of college football's
  (its slowest part) and 5.7 of the NBA's; reading the files themselves took 0.2. And the pruner listed the folder
  again after every odds pull that banked links. They live in `data/cache/betlinks/` now. The first pull to bank
  links after the deploy moves the old ones across once, keeping their age so they still leave at three days, and
  leaves a mark. Until then a read looks in both places, so no pick loses its link for a cycle. A file banked into
  the new folder meanwhile is never overwritten by an older one moving in. Here, beside 200,000 other files: the read
  went from 210 ms to 1.0 ms and the prune from 105 ms to 0.9 ms (4 tests; three fail before on where a pull banks
  and what a read lists, the fourth on the new move).
* `18458e96`: The basketball defence reads are kept until their rows change. "Matchup ratings" was 41.4 of the
  college build's seconds at 4:36 PM ET and 4.4 of the NBA's. Every build read the whole season's box scores again
  for tonight's defence ratings and, in college, for the points and threes allowed against the offenses faced. The
  arena read in the same step was already kept (0.18 s, by the heartbeat's own notes). Both reads now go through the
  same store as the others. The same rows, the same day and the same threes switch give the same read, so a build
  between two box-score pulls loads the stored copy. On the heartbeat they show under `logcache` as `dvp_board` and
  `dvp_faced`. When the rows have moved, the read is smaller: the ratings read only the eight markets they rate,
  not all fourteen, and both reads stay on the season's own range of the table's key. On a full synthetic college
  season here: ratings 2.0 s to 1.3 s, faced 0.68 s to 0.45 s, the same numbers out (3 tests; two fail before on
  nothing being kept, the third on the new loader).
* Measured, not changed: when a season's rows move, the box pays about 70 µs a row to read them again. Here it is
  about 1 µs. College's `hoops_values` read took 49.2 s at 3:32 PM ET for one season. The box's disk is the cost
  left, not the reads' shape: they already walk one season at a time.

### 14 December, night: the parlays get a name and a tab, and the first-basket picks stop

* `49a31d2c`: "Best Parlays" is "Parlays" everywhere a reader sees it: the menu, the page's title, the phone's More
  sheet, the plans and sign-up lists, and the Record's line by parlay tier. The page's key stays `bestparlays`, so
  every old link still opens it.
* `a4c2414e`: On a phone the parlays have a tab of their own on the bottom bar, which now reads Picks, Parlays, Live,
  Record and Ask. Home left the bar to make room: the logo at the top of every page still takes you home, and the
  More sheet lists it as Dashboard, ahead of the picks. The parlays left the More sheet, as the Record did when it got
  its tab. At 390 px the five tabs are 76 px each, with nothing past the edge. Every page a link opens still has a
  way back (the browser test now goes home through the menu's Dashboard, as the old Home tab did).
* `76707a8b`: What's new says so, in one line.
* `66021ad7`: The NBA's first-basket picks stop. They landed 16 of 265 (6.0%) where their prices needed 8.6%. The
  board still works out who scores first, with the best price, and the game reports keep that table, as information:
  its "Our call" column leaves and its note says why. Nothing first-basket is posted as a Long Shot, journaled, or
  called a pick. The switch is `QB_NBA_FIRST_BASKET_PICKS`, off unless set on (3 tests; all three fail before).
* `ad4b45f0`: Two older tests still pinned the More sheet's old order. They follow the parlays to the bar.

### 14 December, night: three new NBA markets, on trial before they reach a pick

The owner: "Add new markets like I've told u before ... Just make sure we are still selecting winning bets. The whole
point of our game reports is to give our winning bets and parlays".

* `2a7055f3`: Field goals made, free throws made and steals + blocks join the NBA board, on trial. The box scores
  have stored the first two since 20 October and the parts of the third since 13 October; nothing priced them.
  * The odds pull asks for them only on a game's pulls inside its last six hours, as the double-doubles ride: about
    one pull a game, and the feed bills a market only where a book posted it. The NBA's price a game stays at twenty
    against a measured 19.6. The keys are the feed's documented ones, unproven from here, so they sit behind the
    drop-and-retry guard, and a refusal that names nothing drops them before the doubles or the first basket. A
    refusal is remembered under the league: the feed's field-goals key is the NFL kickers' too, and a test caught the
    first version of this change dropping the kickers' market from an NFL request.
  * Each is priced as an exact count on the high-hold bar, from starting spreads near the Poisson floor. A missing box
    row is never a zero, and steals + blocks counts only games with both parts on file.
  * Kept off everything a reader sees until it has earned it. The build takes their props off the board's list
    before anything reads it: the slate (its picks, near misses, census and counts), Most Likely, the game reports,
    the parlays and the tickets. It prices them in a pass of their own, and the Edge gate refuses them too ("on
    trial"). Nothing the page counts moves: they are not "built" or "without a price" through the day. The shadow
    book's gap log journals them, unranked, at FanDuel's or DraftKings' price, and settles them off his box score
    (steals + blocks from both parts).
  * Each one is its own forward test, registered tonight for games from 15 December on, on H24's rows and bar: 150
    decided rows at the board's floor and under its price cap, the hit rate past their prices' break-even with the 95%
    interval clear of zero. Three tests, so about one time in fourteen one of three markets that only break even
    would pass. A pass admits that market only once the parlay families and clash rules, the over/under page and the
    live tracker know it (`livebar.WIRED`, empty tonight). A fail keeps it off, and the pull stops buying it.
  * 10 tests, all failing before. Nine older pins followed the lines they named (the slate's market list, the late
    pull's line, the sharp lines' map, the shadow book's call, the registered tests, the built count, the refused
    keys' memory).
* `13a8754c`: One more older pin, on the built count, followed the markets on trial. The validation gate caught it.
* `da823054`: Later the same night, the three were wired into every table a market reaches, so a pass goes straight
  to the board. `livebar.WIRED` names all three from tonight, where the bullet above has it empty.
  * The parlays know each one's family and tier. The low counts stay off compounding tickets. A steals + blocks under
    is refused beside a steals, blocks or steals + blocks under, as the steals and blocks unders are.
  * Most Likely shelves field goals and free throws with points, and steals + blocks with the low counts.
  * The over/under page counts free throws as a part of points, so field goals made sit inside points as threes do.
    All 8,464 pairs and sides of the older markets relate as before.
  * The live tracker, the slip reader and grader, the report's words and the looser-gates book know all three.
  * 6 tests, all failing on the unwired code.

### 15 December, early: the parlays' missing markets — receiving yards, and points unders once they pass

The owner: "the point of today ... was just to continue working on game report bets, figure out why we were missing
some markets, and add those markets. Not remove any markets, not remove any bets ... the game report parlays, the same
game parlays, like the same game X parlays. Those is where all the profit is coming from".

Why the NFL's tickets carried no yards. Every NFL ticket (three-leg, two-leg, scorers, SGPX) is built from its game
report's picks, and SGPX from the games' posted tickets. None of the 914 graded NFL legs was receiving or rushing
yards. No rule refused them: a test board's rushing-yards and receiving-yards legs made tickets. The card seats one
pick a player, best chance first, and a receptions ladder's last rung inside the -250 gate sits nearer the gate than a
yards ladder's, so a pass catcher's catches took his seat. The NFL's reports picked receptions 124 times and
receiving yards 6. Christian Watson on 14 December: 3.5 catches at -250, our 61.7%, over 59.5 yards at -204, our
60.3%.

What the record says of the two, read from the public record on 14 December:

| Book | Receiving yards | Receptions |
|---|---|---|
| Most Likely overs | 342 of 509, 67.2% (we said 65.8%) | 264 of 410, 64.4% (we said 65.6%) |
| Loose shadow | 67-40, +18% | 38-42, +4% |
| Stale shadow | +3% | +6% |

Rushing yards lose in every book: Most Likely -7%, loose -13%, stale -6%.

* `4f404cb6`: On an NFL report card a player's seat goes to the pick our record backs.
  * Among his prop picks of the tier and matchup backing his first one has, the one whose chance stands highest once
    moved toward what its kind hits on our record takes his seat, in his first one's place. The record is the row's
    own `record_seen`, the one board's record check. The move is shrunk by n / (n + 100) and never more than 5
    points.
  * Nothing is added to or taken off the board, and no market is ruled in or out. The record chooses which of a
    player's picks sits, so receiving yards gain seats only where the record backs them.
  * Switch: `QB_RECORD_SEAT=off`.
  * `python3 homecheck.py seats` prints each market's record cell and every seat moved on the built board. The first
    paste after the deploy says how many seats it moves.
  * 9 tests, 7 failing before. Two older pins followed the card's kept list and the new failure path's name
    (`f04979de` names the seat read's).
* `12bc04c1`: A forward test's pass puts a benched market's side back on the tickets.
  * The stakes bench keeps the NBA's points off every ticket on its Edge singles (63-71, -10.2u, every side as one).
  * The points-family unders' forward test, registered 14 December, admits them to Most Likely and the reports when
    it passes. Under the bench alone a passed points under would still have ridden no ticket.
  * Now a leg whose market or side its own forward test has passed is a leg again. Every other benched leg stays off,
    and the Edge stakes read the bench as before.
  * Switch: `QB_FORWARD_OVER_BENCH=off`.
  * 6 tests, 4 failing before.
* Later the same night, a correction to the `12bc04c1` bullet above. The stakes bench does not keep the NBA's points
  off the tickets. The record lifted it on 10 December: 61 Edge picks graded since, +10.8% at flat stakes. The legs
  have read that lift since `5a8b513c` (14 December), so NBA points legs, both sides, already ride. `12bc04c1`'s rule
  matters only where a bench is in force when a forward test passes; none of today's four benched markets has one
  (`6c1667f4` says so in the code and its test).
* `5b676399`: The NBA's points overs ride the tickets while they are winning. The owner, asked whether the reports'
  points overs should ride the parlays and SGPX: "Yes if they are winning".
  * They already ride (above), and a lift is for good: the stakes replay never benches a market twice.
  * The condition is now read every build on the reports' own picks. A points over is a leg while its last 60
    settled report picks hit at least as often as the league's other report picks over the same days, less five
    points.
  * Behind that it rides no ticket until it catches up. The report still shows it as a single, and the heartbeat's
    census says `not_winning`.
  * Under 30 settled, the bench's word stands.
  * On 14 December: 45-24 (65.2%), against the league's report picks at 793-414 (65.7%).
  * The ledger is read read-only. No ledger, one that will not read, or `QB_WINNING_LEGS=off` leaves every leg as the
    bench leaves it, and says so.
  * 7 tests, all failing before.

### 15 December, early: the sims, read where they run off, and a ruled-out man's replay first

The owner, 15 December: "Keep working on sims and game reports and data sources and data finding and tools and
insider info". The public heartbeat named where each league's sims run off their real games; tonight's work reads
each one before anything in an engine moves, and fixes what the reading itself had wrong.

* `a0eddc3e`: The NBA's sit draw, replayed on its own graded games before anything is built (homecheck `nbasits`,
  RUN_NEXT 01b).
  * The NBA's sims gave 13.3 minutes a side to men who then sat, and left its bench men who played 3.0 minutes
    short. College's sit draw fixed that leak there.
  * The read replays college's rule on every graded NBA game the box keeps, with what each was played from, and says
    FOR or AGAINST by a bar written before it runs. Nothing in the NBA's sims changes until it says FOR.
  * Read-only. 5 tests (new module).
* `faac93c7`: A stat the game's box score never carries is not a zero.
  * College football's box scores carry no targets. Every college receiver graded "0 targets", and the heartbeat's
    college check read "RB targets: sims 1.08, real 0 over 52 lines; TE targets: sims 1.64, real 0 over 28 lines; WR
    targets: sims 3.39, real 0 over 71 lines". Those zeros also fed the learned ranges.
  * A stat no line in the game's box carries is now left out of the grading. A man without a stat others in his game
    carry still grades a zero, as before.
  * Lines graded before (every one a zero, the sims putting the stat at one or more a line, 20 lines or more) leave
    the record's bands, its leans by position, its men off, the Sim Games page and the learned ranges. A stat the sims
    keep near zero too (a power-play goal) is never read that way.
  * Two older fixtures carried fewer stats than any real box score; each now carries what its league's box does.
  * 6 tests, 5 failing before (the sixth holds what must not change).
* `7d7d5987`: Two names the sit-draw read unpacked and never read, which the codebase sweep fails on, marked
  discarded. Found before the validation gate on `faac93c7` finished; that gate was stopped and run again.
* `31842166`: Who the football sims seat to throw, read against who threw (homecheck `qbseats`, RUN_NEXT 01c).
  * College's record reads its passers at about half their real throws: 12.39 attempts a line simulated against
    23.61 real over 23 lines, and completions, yards and carries the same way.
  * The engine plays a seated starter at his side's own volume (the college fixture's 30 attempts a game came back
    28.1 and 28.6), so the gap is the seat the inputs gave or the volume they handed in.
  * The read lists every graded game, a side at a time: the seated starter and second passer, the volume handed in,
    the board's projection, and each man who threw with the sims' number beside his and the seat he had. College
    first, the NFL beside it as the control. Bowl games start this week; the college passers wait on this.
  * Read-only. 4 tests (new module).
* `330350d9`: A sim played again for a man ruled out goes first, in its pass and in the lane.
  * The heartbeat's live check read "The nba sims still play a man ruled out (outs 2, left 2, kept 0)" on the 14
    December evening slate. On the one-processor box a pass plays about one game in its budget, and the two replays
    waited behind sooner games.
  * Such a replay now goes before every other game of its tier, and a league whose last pass left one goes first in
    the lane, after only a stale league.
  * 2 tests, both failing before.
* Read, not built: NHL SGPX shots legs. The public record's NHL SGPX kinds (since 8 December) graded their shots
  legs 12 of 38 against about 70% said, where the same market on the three- and two-leg tickets hits 65% against 66%.
  The SGPX legs are the games' own posted legs, the likeliest first, mostly shots over 1.5, and one losing leg counts
  once a kind it rides. NHL SGPX stands +5.4u across its kinds. Watched, not changed.

### 15 December, early: the weather in the picks — how hard it rains, and what it keeps off

The owner, 15 December: "it doesn't really seem like weather is being looked into when selecting game report picks
and parlays for nfl and other sports where weather affects. We have had a lot of games recently where we recommend
passing yards or something when it's a super rainy game so maybe we need too use a better and more in depth way of
finding weather and seeing how hard it's actually raining or wind".

Measured first, on nflverse's play-by-play for the 2016-2026 regular seasons: 5,692 team-games, each team's passing
yards against what its own form and the weather layer expected, the game's weather read off the schedule and the game
book's kickoff sky.

* The layer's average cuts hold up: rain games came in at ×1.003 of what it expected (284 team-games) and wind at
  ×1.013. Against plain form, passing in rain ran ×0.872 (lower in all 11 seasons), in 18 mph or more of dry wind
  ×0.900, in snow ×0.795 (42).
* The bad games do not. A team's passing finished under 70% of what the layer expected in 24.3% of rain games at 15
  mph or more or at 40°F or colder (70 team-games) and 31.0% of snow games (42), against 14.7% in roofed and calm dry
  games (4,554); under 60% in 14.3% of the harsh rain games against 7.2%. Mild rain ran 15.9%, near a fair day's.
* So a passing or receiving over in harsh weather is a coin with a much worse tail, which a parlay leg cannot afford,
  while the single's average number is about right. That is what was built.
* The game book's words for how hard it rained ("steady rain" and the like) are too rare to read (4 games), so the
  forecast's rain amount is what the guard reads ahead.

The commits:

* `7929517a`, `af449934`, `f4d0bbc3`: the QB seats read (RUN_NEXT 01c), finished.
  * Each college side's last eight logged games before the sim, as the board's profile reads them (the side's
    attempts and carries, and every man who threw), so a volume handed in short shows where it went.
  * Every passer in each logged game, not only the leader, so a starter split across two spellings shows as two men.
  * A side whose box has no passing line yet stays out of the box's average instead of counting as zero.
* `2a647266`: the reading says how hard it rains and gusts, and is fresher near kickoff.
  * The kickoff reading carried only the chance of rain and the sustained wind, from a forecast up to three hours old
    when a pick posted. Open-Meteo is now asked for the rain amount and the gusts; the NWS's grid data gives the same
    (its six-hour amounts spread evenly over their hours).
  * The reading keeps the game's hardest hour of rain and strongest gust over its first three hours. Within six hours
    of kickoff the forecast is read again after 45 minutes.
  * The NFL's weather and every board's game carry both, and the game report says the gusts (when they run 5 mph or
    more over the wind) and how hard it rains, in the NWS's words (light, moderate, heavy).
  * 6 tests, all failing before.
* `0b3f95f6`: harsh weather keeps passing and receiving overs off the parlays.
  * Harsh is snow likely, or rain likely (60% or the forecast's rain flag) with 15 mph or more of wind, at 40°F or
    colder, or at 0.30 in. an hour or more (the NWS's heavy rain).
  * In such a game a passer's or pass catcher's over (passing yards, completions, passing touchdowns, receiving
    yards, receptions) rides no game parlay, so no SGPX; the parlay census names it "weather"; the report card seats
    the player's other pick ahead of it. Its single keeps its number.
  * The report's weather section says why, with the measured tail. NFL and college. Switch: QB_WEATHER_LEGS=off. A
    weather it cannot read keeps nothing off, and says so once.
  * 6 tests, all failing before.
* `066b7dd4`: a passer's snow is his receivers'.
  * A quarterback's 22 snow starts were too few for the weather fit to measure alone, so his yards and completions
    took no cut in snow while his pass catchers took ×0.834 and ×0.805: the same throws, cut on one side of the ball.
  * His cut is now theirs at their share of a team's receiving (wide receivers and tight ends: 85.9% of the yards and
    79.0% of the catches, nflverse 2023-2024): ×0.857 yards, ×0.845 completions, at the snow's chance. Milder than
    whole teams ran (×0.795). Derived, not fitted, so the fit's comparison leaves it out.
  * 2 tests, failing before; the sims' snow pin updated.
* `a026a8b9`: our NFL picks read by the weather each game was played in (homecheck `wetpicks`, RUN_NEXT 01d).
  * Every graded NFL report pick and every leg of a game's parlays and SGPX tickets, put in the weather its game was
    played in (roof, fair, windy, rain, harsh rain, snow) off the schedule and the game book's kickoff sky in the
    play-by-play the box already keeps. Passing and receiving overs apart from their unders and the rest, with what
    we said; the tickets that carried such an over through rain or snow against the rest; the wet games we had picks
    in. It will not judge on fewer than 20 wet overs.
  * 2026's play-by-play names 21 games played in rain through week 14, 5 of them harsh (Kansas City at Buffalo,
    33°F and 19 mph; New Orleans at Cincinnati, 21 mph; Cincinnati at Cleveland, 20 mph; Denver at Pittsburgh, 37°F;
    Houston at Jacksonville, 16 mph).
  * Read-only, nothing fetched: the 72 MB season file reads in under a second. 6 tests (new module).
* College's played weather is not kept anywhere on the box, so college gets the guard and not the look back.

### 15 December, early: the owner's Live tab screenshot — SGPX gone mid-game, a raw market key, a half line

The owner sent a screenshot of the Live tab, 14 December at 9:06 PM ET, eight NBA games under way, with no words.
It showed three things wrong.

* `9f60c013`: a posted SGPX window stays on the board through its games.
  * The panel read "No NBA SGPX parlays posted on today's card". They had posted: the saved heartbeats read the NBA's
    window and day tickets at 8:45 PM ET (3 three-leg and 3 two-leg each) and none at 9:19; hockey's day tickets from
    1:12 PM to 8:49 PM, then none. The 9 December evening read showed the same drop.
  * A game leaves the board's game parlays at its start and comes back with the kept reports after the SGPX step,
    and the windows were read off that list. So a window left the board, the Live tab and the Simple view when its
    games started, and the day's tickets once fewer than two windows were left to come.
  * Every kept window and day of the board's own slate (one of its games on the board's list, in that window or on
    that day) is now shown as posted, started or not. A window the same clubs played on another day is not.
  * The record was never short: each SGPX ticket is journaled when it posts, once.
  * 3 tests; two fail on the old code (only the late window was left), the third holds what must not change.
* `d9ccaaff`: every market the journal keeps reads in words on the Live tab.
  * The card read "Alex Sarr OVER 0.5 fg3m". A started game's row has lost its board object, so its label came from
    the live feed's own table, which knew "threes" but not the NBA journal's `fg3m`, nor `pts`, `reb`, `ast`, nor
    hockey's `sog`, `goals`, `saves`, `blocks`.
  * It now falls back to the site's one vocabulary (engine/markets) before the key. Labels that already read in words
    read as before.
  * 3 tests; two fail on the old code.
* `d2ff3270`: a folded note shows its two lines and no half of a third.
  * Under the "11 games followed" note's two folded lines, the top of its third line showed. A clamped box clips at
    its padding edge, and the Live tab's notes carry 12px of bottom padding inline: measured in Chromium, the fold was
    48.25px tall for 18.1px lines.
  * A folded note now has no bottom padding; the "more" control under it keeps the gap.
  * 2 tests, one in the browser leg; both fail on the old CSS.

### 15 December, early: steals unders off the NBA tickets, and the record's seat in the NBA and college football

The owner, 15 December: "the nba game reports are losing a lot of parlays due too under steal picks. We need to remove
those. We also haven't had receiving yards in the game reports at all so I'm wondering why on that and we should add
those if it makes money and see what other markets all other sports are missing and if they make money then add them
to the game report bets and parlays".

Read first, on the public record (exported 14 December, 9:46 PM ET), each league's markets on the Most Likely book, the
report picks, the Over/Under page and every ticket kind's legs:

* NBA steals: the legs hit 266 of 411 (64.7%) where we said about 66%, 109 of 173 (63.0%) on the three-leg tickets,
  the weakest of the frequent NBA legs (rebounds 66.5%, assists 71.1%). The unders as report picks 144-75 (-0.78u); on
  the Most Likely book 379-175 (+2.08u at 0.1u a pick).
* Receiving yards: in the NFL the Most Likely list's receiving-yards overs hit 67.2% of 509, its receptions overs 64.4%
  of 410, and not one leg on any NFL ticket was receiving yards. The reason is the card's seat (one pick a player, by
  our chance), which `4f404cb6` gives to the pick our record backs from this morning's push. College football has the
  same shape: receiving-yards overs 123-65 (+0.28u) and 4 legs, receptions overs 121-76 (-2.30u) and 335 legs.
* Other leagues' winning markets the cards keep out: the NBA's rebounds-plus-assists overs 98-56 (+3.82u) on 9 report
  cards, its blocks overs 31-11 (+2.21u), its threes unders 240-131 (+3.07u). Hockey and college basketball show none
  (hockey's points overs win on the board, 374-194, and lose on the reports, 78-46).

The commits:

* `35c50014`: an NBA under on steals rides no ticket (three-leg, two-leg or SGPX) and goes behind on a report's card,
  beside the rebounds-plus-assists under (gameparlays.RECORD_OFF_LEGS). The single stays on the board. Switch:
  QB_RECORD_OFF_LEGS=off. 4 tests, all failing before.
* `0d7e2154`: the record-backed seat (a player's seat goes to his pick whose chance, moved toward what its kind hits on
  our record, stands highest) holds in the NBA and college football as well as the NFL. Hockey and college basketball
  keep chance alone until their own read says more. Switch: QB_RECORD_SEAT=off. 4 tests, three failing before.
* Read, not changed (the owner asked for markets added, none removed, but steals): the legs that hit furthest under
  what we said are hockey's shots on goal (397 of 632, 62.8% vs 66.0%) and goals unders (174 of 297, 58.6% vs 61.2%),
  the NFL's passing touchdowns (26 of 48, 54.2% vs 62.9%), college football's rushing yards (83 of 142, 58.5% vs
  64.4%) and passing yards (58 of 98, 59.2% vs 64.6%), and the NBA's blocks (64 of 101, 63.4% vs 65.5%) and threes
  (58 of 94, 61.7% vs 63.5%). Put to the owner.

### 15 December, early: the weak legs off the tickets

The owner's answer to the legs put to them at the end of the section above: "Yes to the weak legs".

Before building, the legs were read again by ticket kind, and two of the numbers put to the owner were wrong in kind.
Each had taken a market's legs over every ticket kind together. On the three- and two-leg tickets (the reports' own
picks, which SGPX only combines; hockey's made +102.35u and +38.29u to 14 December), hockey's shots on goal hit 385 of
594 (64.8%) where we said 65.7%, and college passing yards 36 of 57 (63.2%) where we said 64.1%: what we said. Their
misses were the SGPX tickets' (shots 12 of 38, passing yards 22 of 41, where one leg on several tickets counts once a
ticket). Hockey's goals had the goal-scorer tickets' goal overs (26 of 83) mixed in; the unders alone hit 148 of 214
(69.2%, said 71.0%). Shots on goal are a fifth of hockey's stat-ticket legs, so both shots and passing yards ride
(`68da4fcb`); the first commit tonight (`6c6fcf7d`) had taken them off, and neither was pushed. The goals unders' gap
(1.8 points) is the threes' the owner was shown, and they come off.

What comes off, in gameparlays.RECORD_OFF_LEGS (`6c6fcf7d`, `68da4fcb`): it rides no ticket (three-leg, two-leg, and so
no SGPX), goes behind the player's other picks on a report's card so a pick that can ride takes his seat, and stays a
single on the board. The legs carry no side on the record, so each side was read from the report picks the tickets are
made of, and the Most Likely list:

| League | Market | Three- and two-leg legs hit (we said) | Off | Kept |
|---|---|---|---|---|
| NFL | passing touchdowns | 19 of 37, 51.4% (62.0%) | overs (4-3), unders (7-5) | — |
| CFB | rushing yards | 48 of 82, 58.5% (64.0%) | overs (38-20) | unders (11-5, +0.76u on Most Likely) |
| NBA | blocks | 61 of 98, 62.2% (65.5%) | unders (47-26, -0.33u) | overs (31-11, +2.21u on Most Likely) |
| NBA | threes | 58 of 94, 61.7% (63.5%) | overs (31-18, -0.24u) | unders (240-131, +3.07u on Most Likely) |
| NHL | goals | 148 of 214, 69.2% (71.0%) | unders (67-33, -0.41u) | — |
| NHL | shots on goal | 385 of 594, 64.8% (65.7%) | — | both sides |
| CFB | passing yards | 36 of 57, 63.2% (64.1%) | — | both sides |

The threes unders lost a little as report picks (27-18, -0.32u) and stay all the same: they are the side that wins on
the book, as the blocks overs are, the owner asked for threes on the reports (14 December), and the message that put
these legs to the owner said the threes unders win. Switch: QB_RECORD_OFF_LEGS=off puts every one back. 4 tests in
tests/test_the_weak_legs_ride_no_ticket.py, failing on the code before any of this and on `6c6fcf7d`; three older
tests that used these markets as filler legs now use ones that still ride. The nightly record check (engine/recordcheck)
flags none of these sides on the record of 15 December, 03:00Z, so it holds no count for them.

These gaps are small against their counts: in its own spreads the widest is the NFL's passing touchdowns (10.6 points
on 37 legs, 1.3 spreads), then college rushing yards (5.5 points on 82, 1.0); the NBA's blocks and threes and hockey's
goals unders sit under one spread. The change follows the owner's word, and the record will say whether the tickets do
better without them. Watched, not changed: hockey's and college's SGPX legs above (task #470).

### 15 December, morning: the box's weather path pinned, and the Record's tuned markets in words

The owner, after the weak legs: "Ok keep going" (hockey's shots on goal stay on the tickets).

* `bd9e193d`: a test runs the NFL's weather path as the box runs it (the National Weather Service since 6 November,
  QB_WEATHER_SOURCE=nws), the NWS's replies stubbed, into the harsh-weather guard: snow showers at 27°F read "snow
  likely", cold rain at 36°F with an 18 mph wind is harsh, a mild night is not, and a dome reads no forecast. The
  guard had been tested on Open-Meteo's shape only. Week 15 opens Thursday 17 December in a dome (San Francisco at
  the Chargers); its first outdoor night games are Saturday's, Seattle at Philadelphia and Chicago at Buffalo.
* `d715d2d3`: the Record's self-tuning rows printed the journal's key ("pts", "fg3m", "kalshi_ml", a ladder's "ast ·
  alternate lines"); they name the market in the engine's words now, a ladder's keeping "alternate lines". And
  engine/markets names the four markets the record carried without a word: the NBA's double-double long shots and
  the prediction desk's Kalshi game-winner and weather books.
* `274c6252`: six more Record rows printed the key: the looser-gates and stale-line books' recent bets ("UNDER 8.5
  tackles_ast", "kick_pts"), the regrade log, the self-tuning dials ("pass_yds") and players ("fg3m"), and the Pick of
  the Day's claims ("spread"). Each names it in the engine's words now, and a test scans record.js for any row that
  prints a market raw. The Polymarket desk's row keeps Polymarket's own question.
* Read, not changed:
  * The NFL's games off the usual days (25 November, a Wednesday; Black Friday) posted 3 and 6 parlays where a
    Thursday or Monday night posts 9. Not the weekday: those nights are featured (the owner's three: Lions games,
    Thursday nights, Monday nights, 19 November), and a featured report's deeper card gives its parlays more legs.
    Featuring Saturday's and Christmas's games was weighed and not put to the owner: on the featured record
    (/api/report_record, 15 December) Thursday nights' three- and two-leg tickets went 3-18 (-10.61u) over five
    games and Monday nights' 6-19 (-6.64u), while Lions games' went 13-6 (+23.76u); all featured tickets together
    34-68, +28.51u, the rest of the NFL's 110-228, +63.85u.
  * The game parlays' "every version" losses (the NBA's three-leg versions replaced before their start, 55 of 323,
    -134u; the NFL's 82 of 400, -119u) are the weeks before the lock of 21 November: H10 found none replaced since
    outside the NFL's week-dated tickets, fixed 9 December (a9547601).
  * The NBA's Top tier on Parlays went 10-40 (-22.47u) to 14 December, where Strong made +101.54u: H9's shadow has
    journaled the other class check beside every ticket since 9 December, and the page switches at 150 forward Top
    tickets if H9 holds.
  * Hockey's SGPX shots legs (12 of 38) grade as the same leg does on a three-leg ticket where the record's recent
    tickets show one on both (Brayden Point's shots over 1.5, 13 December: 2 on each), and a leg on several SGPX
    tickets counts once a ticket. Most Likely's shots picks are calibrated (813 of 1,278, 63.6%, said 63.2%).
    Watched (task #470).

### 15 December, morning: every game's card as deep as a featured game's, in every league

The owner: "I feel like every NFL game should get the feature treatment because we're just kind of limiting all the
other games and not limiting the Lions game and Thursday nights and Monday nights. I feel like we should go hard on
Sundays too on all games ... every other sport should also get the featured treatment where they all get a deeper
research, like you're saying, and bigger reports ... The game reports are the biggest thing with the same game parlays
and the same game parlay X's ... make sure those are elite."

What the featured treatment was, read off the code: the research every report reads (its sims, matchups, injuries,
weather, angles) was already the same for every game. A featured game (the owner's three since 19 November: Lions
games, Thursday nights, Monday nights) had the deeper card, six picks against four (gamereport.CARD_MAX_FEATURED), so
its report covered more of the game and its parlays had more of the report's own picks to be built from, and the
badge at its top with a record of its own.

* `1bcc9762`: every game in every league ranks the six-pick card (gamereport.card_deep_on): every NFL Sunday game,
  college football, the NBA, hockey and college basketball. The two deeper seats go to bets the record trusts only. A
  doubted pick (the record's weak legs, a quarterback's pass-attempt over, a pick far above the book's chance), a
  harsh-weather passing or receiving over, or a read can still take one of the first four seats where a game has too
  few bets, as before, never a deeper one. Featured cards had filled their deeper seats with those too, and are held
  to the same now. Featured games keep their badge and their own record. Switch: QB_CARD_DEEP=off (featured games
  alone, as before). The new test (tests/test_every_game_gets_the_featured_card.py) fails on the code before; eight
  older tests that pinned the four-pick card, or a featured card's doubted pick shown last, now read the deep card.
* Read first, on the NFL's featured record (/api/report_record, 15 December): the deeper cards did no worse than the
  standard ones. Their picks hit 55 of 85 (64.7%) against the rest's 155 of 238 (65.1%), and their tickets went 34-68
  at +28.51u (+28% a ticket) against 110-228 at +63.85u (+19%). The weak spot was the three-leg tickets on Thursday
  and Monday nights, 3-21 over ten games, while the Lions' went 4-3 (+11.00u). The next week's record says what the
  deeper cards do on every game.
* Read next, before the deploy, on the public record's game parlays by how each ticket was made up (by_fill, since
  20 November, every league): the three- and two-leg tickets made of the report's own picks alone hit what we said
  for them, 365 of 931 where we said 366 (+60.33u, +6.5% a ticket), and those with a leg the report did not pick beat
  it, 603 of 1,635 where we said 535 (+305.73u, +18.7% a ticket; one other prop beside the report's picks, the Most
  Likely board's picks standing in, the game's best props). The difference is about two standard errors, read after
  the fact. A deeper card gives a game's tickets more of the report's own picks to take, so fewer of them fill. Part
  of the gap is legs the record has since taken off every ticket (the NBA's steals and rebounds-plus-assists unders,
  NFL passing touchdowns, college rushing-yards overs, all in this deploy). Hockey's, the biggest sample, shows no
  gap (three-leg own picks +0.14u a ticket, one other prop +0.17u). On the NFL's featured games the three-leg tickets
  went 7-24 (−0.70u) and the two-leg 15-19 (+7.21u), against the rest's 33-66 (+37.52u) and 54-65 (+19.33u), most of
  that gap on Thursday and Monday nights.
* `443d44b1`: so the record answers it directly, a ticket of the report's own picks that rides a pick only a fifth
  or sixth seat gave the report says so (gameparlays.mark_deep, `fill` "deep", journaled with the ticket;
  gamereport.deep_seat_keys: the card's seats past the first four, a pick the report also shows as a read, a
  breakout or a fade left out). No leg, caveat or ticket changes, and nothing on a ticket's card says it. The
  Record's "By how they were made up" line reads them as "with a fifth or sixth pick" beside the report's own picks,
  and the public record's game_parlay_record.<league>.three/two.by_fill.deep carries them. Read after a week, league
  by league: if the deep tickets hit under the first four's by more than noise, the switch is QB_CARD_DEEP=off. The
  new test (tests/test_a_deeper_cards_tickets_read_apart.py) fails on the code before; the pinned fill kinds in
  tests/test_every_game_posts_three_and_three.py now include "deep".
* Later the same morning, the owner: "we don't need to have the featured badge so every single sport and every single
  game for the game reports is getting the featured treatment. Since the featured treatment, quote unquote, is just
  going to be the normal treatment for all game reports." So the first bullet's "featured games keep their badge" no
  longer holds: `dfa42f9e` takes it off every report's top, every game card ("Featured") and every Report Picks row,
  and no board row is marked featured (an older build's mark is taken off; engine/featured.badge and its styles go).
  The Lions games', Thursday and Monday nights' own record stays where it was (Report Picks' block and its chip, Ask),
  and engine/featured.tags still names those games for it and for the QB_CARD_DEEP=off fallback. The rewritten test
  (tests/test_the_featured_games_keep_their_own_record.py, no game wears the badge) fails on the code before; three
  more tests that pinned the badge's code now read it gone.

### 15 December, mid-morning: hockey's likeliest shots off the tickets, SGPX included

The owner: "we wanna make sure the game reports and parlays and sgpx are elite and winning and returning positive roi".
Read first, the public record's game parlays by league and kind (08:01 ET export): every league's three-leg, two-leg
and scorer tickets are in profit (hockey +102.95u, +35.93u, +83.32u; the NBA +52.49u, +49.23u; the NFL +32.82u,
+25.22u, +33.16u; college football +21.83u, +16.03u, +37.96u; college basketball +8.74u, +17.60u), and so are the
NFL's SGPX (+54.45u over 125) and college football's (+102.56u over 200). Basketball's and hockey's SGPX were not:
the NBA's -7.44u over 108 tickets, hockey's -6.59u over 107, both a little under what we said for them (37 won where
about 40 were expected at our chances; 40 where about 45), the prices they were taken at turning that into a loss.

* Hockey's SGPX tickets lost on their shots legs: 13 of 48 across its four kinds where we said about 70%, every one
  a shots over 1.5 at -235 to -250, while the same market on the three- and two-leg tickets hit 396 of 613 (64.6%,
  said 65.7%). SGPX takes the games' posted legs likeliest first (engine/sgpx.build_slot: the 14 likeliest, then the
  likeliest tickets), so it took the top of our shots numbers first. The box's own loss-pattern finder (the record's
  loss_patterns, 15 December, 88,573 graded rows) shows that top end on its own: hockey's shots we put at 70% or more,
  435 of them (the board's singles, Most Likely's, the tickets' legs and the reports' picks), hit 61.1% where we said
  71.9% (z -5.0). Taken whole, hockey's shots hit what we say (Most Likely 821 of 1,298, 63.3%, said 63.2%), so the
  ones under 70% hit better than we say.
* `7bde06a6`: gameparlays.RECORD_OFF_BANDS keeps a hockey shots leg we put at 70% or more, either side, off every
  ticket (three-leg, two-leg, SGPX) and behind on a report's card, as the weak legs are (census fate `record_off`);
  the single stays on the board. engine/sgpx.legs_of skips every leg the record keeps off, so a game's ticket posted
  before a rule cannot hand one to SGPX. Switch: QB_RECORD_OFF_LEGS=off, with the weak legs. The new test
  (tests/test_hockeys_likeliest_shots_ride_no_ticket.py) fails on the code before; the weak legs' test now allows
  their words to name shots at 70% or more.
* Read, not changed: the finder names more markets at 70%+, all football's (receptions and the yardages, said 76-80%,
  hit 51-62%), but those are the board's singles, 0-15% of them legs or report picks, and football's SGPX legs at
  those chances hit (the NFL's two-leg SGPX passing yards 12 of 12). They are the board's to answer (its Most Likely
  calibration at the top), put to the owner, not the tickets'.
* The NBA's SGPX lost most on steals legs (58 of 97 across its kinds, said about 68%), which no ticket or SGPX carries
  since 35c50014 (in this morning's deploy); its assists legs hit 45 of 57.

### 15 December, late morning: college basketball's count curves, a market at a time

The owner: "we wanna make sure the game reports and parlays and sgpx are elite and winning and returning positive roi".
Read first, the record's legs by market (08:01 ET export). College basketball's tickets are in profit (three-leg
+8.74u over 55, two-leg +17.60u over 100, SGPX +2.01u over 35), and its assists are their best legs and the ones we
under-say most: 42 of 49 hit on the three- and two-leg tickets (86%) where we said about 59%, and 8 of 8 on SGPX.
Its threes are the other way: 17 of 36 (47%) where we said about 61%.

* Why: college's count switch has never gone on. The heartbeat of 09:13 ET says every college market's calibration was
  fitted on 29 November (`weekly.deepfit.temperatures.cbb`), the round's college refit finished on 10 December and
  wrote none, and assists, threes, points and PRA sit off the narrow count curve (`nba_switches.count_cbb.store`
  off_curve), so `count_cbb` waits on a whole college refit that has not written a calibration since. The NBA had the
  same wait until 238931e1 fitted its count markets one at a time (its threes, rebounds, assists and steals fitted
  overnight, switch on since 15 December).
* `69c1307e`: a college piece of the deep refit round, `cbb_count`, fits each college count market's calibration on
  the narrow curve in its own child, assists first, then threes, points and PRA. It throws college's switch with its
  first market (the NBA's is left where it is), and the board prices each college market narrow only where its own
  calibration carries the stamp, so the rest price as before until their own fit. It joins the round under way before
  college's own fitters; never tried, it goes first in the next run (stalest first). The switch's log line now names
  college. Switch: `QB_CBB_COUNT_SPREAD=0` on the box keeps the wide curve and fits nothing. The new test
  (tests/test_college_count_curves_fit_a_market_at_a_time.py) fails on the code before; the NBA's own test now stamps
  college's markets so it reads the NBA's piece alone.
* Not yet live: it rides the next deploy, after tonight's games and outside the day's refit window. To check after
  the refit runs: the heartbeat's deep refit lines say "cbb_count — ast fitted on the narrow curve", and
  `nba_switches.count_cbb` reads on, with ast off the off_curve list. Then college assists unders on the tickets,
  read against what we said, as the NBA's were.

### 15 December, late morning: the game parlays at the books' own prices

The owner: "we wanna make sure the game reports and parlays and sgpx are elite and winning and returning positive roi".
The Record grades a game's ticket at our take price, our fair price for the whole ticket plus 5% (parlayledger's
`assumed_dec`, said on the page under the table). Read first, the 327 newest graded tickets in the record's own lists
(each kind's eight; 08:01 ET export): the take price was above the legs' own prices multiplied on 284 of them, every
NBA and college football ticket, 87 of the NFL's 88, 50 of hockey's 56 and 12 of college basketball's 48. A book pays
a same-game parlay less than that product. In the NFL, college football and the NBA it cannot be otherwise: a leg
counts at no more than the book's chance there (gameparlays.BOOK_AGREE_SPORTS), so our fair price for a ticket is
never better than the book's.

* Two estimates for the whole record, neither exact. Carrying each kind's newest tickets' gap between the take price
  and the legs' product over all 4,318 graded tickets: +662u at the take price (+15%), about -89u at the legs' own
  prices (-2%), about -390u after the best case of a book's same-game cut (-9%). Read the other way, each leg against
  the book's own chance at its line (the record's legs once, `fair`): the legs beat the books by a few points a leg
  (NFL three- and two-leg +5.2 and +4.9 points, hockey +4.4 and +3.5, the NBA +2.6 and +3.6, college basketball +8.9
  and +5.5, college football +1.8 and +2.5; football's SGPX prop legs +10 to +21 in the NFL, -1 to -12 in college),
  which over three legs is about the books' margin on them. Told the owner both, and that neither is the answer.
* `dff2baeb`: each league's kind on the record (three, two, scorers and every SGPX kind) now carries `at_book`, the
  same graded tickets at the legs' own prices multiplied (`at_legs`), at that product less the best case of a book's
  same-game cut (`after_cut`, parlays.BEST_CASE_SGP_TAX) and at the take price (`at_take`), a won ticket repriced on
  the legs that stood when one voided; `playable` is the tickets whose product less that cut still reached the take
  price when posted (the card's own `playable`), `take_above_legs` how many had a take price over the legs' product,
  `unpriced` the ones left out for a leg with no price. Each market's legs carry the book's own chance at their lines
  (`fair`, `fair_n`) beside ours. Data only: the page draws nothing new until the owner chooses. The new test
  (tests/test_the_parlay_record_reads_the_tickets_at_the_books_prices.py) fails on the code before.
* Next: read `at_book` league by league once the record is next written after the deploy (the first grades of the
  night), then put to the owner which tickets beat the books' prices and a rule to steer the reports' parlays to
  them. That changes which tickets post, so it waits on the owner's word.
* Later the same morning, `a7a23052`: the SGPX kinds read at the books' prices with no same-game cut. Their legs come
  from different games (engine/sgpx: at most two a game), a book prices legs from different games at their product
  and takes its cut off a same-game piece only, which the journal's legs do not name, so their best case is the
  legs' product itself and a ticket counts as playable where that product reaches the take price. The game reports'
  own tickets keep the best case of the cut. Both went out in the same deploy.

### 15 December, late morning: nobody keeps paid access without paying

The owner: "go through our renewal shit for the site and how people still might have access if they've been paying
for a subscription for a while and they stop paying it, but they still have access or they're not getting charged
... They should automatically be downgraded to the free account and only have access to the free features if they
don't have an active subscription. And make sure there's no way that they could say they have an active subscription
but they're actually not paying and still have access to the site."

Read first. The paywall is on and Stripe is live (/api/billing/status, 09:50 ET: paywall true, configured true, live
true). The public boards carry no paid picks: hockey's /data/nhl.json says 925 recommendations, 61 Most Likely, 12
game parlays and 11 game reports locked, every paid list empty. Paid boards go out only from /api/board, behind the
server's check (server `_entitled`), and the browser stores none of them (the service worker never touches /api/).
Access is moved only by Stripe's signed webhook or a read of Stripe, never by the browser; a failed card walls after
its day of grace, a cancellation at the period's end, a cancelled trial at once. Redeemed codes, gifts and the
owner's grants each carry an end date; the comp list (QB_COMP_EMAILS) is the owner's own and has none.

* What let a row say paid while nobody was paying, each closed in `a735daa7`:
  * An `active` row nothing backed. `entitled` let an active row in whatever its date said, and `refresh` could not
    settle a row Stripe refused to read, one whose id is not Stripe's, or one Stripe never spoke for, so it stayed
    paid for good. A paid row now walls once its paid-through date is two days behind with nothing from Stripe
    since, or (no date, or no Stripe subscription id to read one from) once Stripe's last word on it is two days old
    (billing.unconfirmed, paid_now, last_word). A day late stays in, as before.
  * Stripe answering "no such subscription" (404) was dropped as a read that failed; the row kept `active`. It is now
    `not_found`, which walls and is not final: a later read that finds the subscription puts back what Stripe says.
  * Payment collection paused at Stripe leaves the subscription `active` while nothing is charged: read as `paused`.
  * A chargeback left the subscription `active`: `charge.dispute.created` walls the row until the dispute closes in
    our favour (won), and a new subscription starts clean. Stripe sends only the events the endpoint lists, so
    `launch.py --stripe-webhook` now brings the endpoint's list up to date in place (RUN_NEXT 01f), signing secret
    unchanged.
  * A one-time Checkout read as a subscription's would be a plan with no end (gifts are answered before it, so none
    has been): only a subscription's Checkout grants.
* A paying member is never walled by a late word: before the server walls a row for want of Stripe's word it asks
  Stripe (status_for confirm=True), at most once a minute an account. The owner's desk counts paying members by the
  same rule. New test (tests/test_nobody_keeps_paid_access_without_paying.py) fails on the code before, nine of ten;
  the tenth guards that a read that merely fails changes nothing.
* `35fe7c9d`, RUN_NEXT 01f: `homecheck.py paidaccess` lists every account let into the paid side now and why, the
  accounts these rules drop and the reason for each, and the free access the owner has given apart (codes, grants,
  the comp list), each account by number and a masked address.
* Not built, put to the owner: the Discord. Its invite goes only to a paid account, but nothing takes a lapsed
  member out of the server, and its members' channel posts the Pick of the Day (free since 30 October), the day's
  counts and long shots that already cashed, so nothing paid leaks there; removing lapsed members needs a Discord
  bot with the server's role permissions.
* Later the same morning, `2ed40487`: the gate caught `report()` counting each member's redeemed codes and printing
  only the last end date; the count is gone, the read unchanged. Gate 1332 green (21,925 + 1,655 browser), pushed
  15:29:11Z.

### 15 December, afternoon: the crypto market page

The owner: "something kind of like how Coinbase looks, where you can go through and see the top coins at the market
and look at cap space ... include crypto news ... indicators and shit on the charts automatically there, so users can
go look and have a general idea of where a coin might be heading and what direction".

* A Crypto page (menu: Crypto, after Sim Games; Rocket Radar keeps its tile and is a tab inside the page). The market:
  the top 100 coins by market cap, sortable and searchable, with price, 1h/24h/7d moves, market cap, a day's volume
  and a seven-day line; tabs for top gainers, top losers, CoinGecko's trending list and a watchlist kept on the
  reader's device; the whole market's cap, volume and Bitcoin and Ether dominance; the Fear & Greed Index. A coin's
  page: its chart (1D 1W 1M 3M 1Y ALL) with moving averages 20/50/200, Bollinger bands, volume, RSI and MACD drawn on
  it, today's range, supply, all-time high and low, and the headlines that name it. News: the crypto press's own
  feeds, headlines and links only (the league news's rules).
* The data (crypto_build.py, every five minutes on its own launcher thread): CoinGecko's market list (CoinPaprika's
  when CoinGecko turns the box away), Coinbase's daily candles where Coinbase lists the coin (CoinGecko's daily
  closes otherwise, drawn as a line: no invented open, high or low), Alternative.me's index, six publisher feeds.
  Candles are kept per coin and only the days that can change are asked for again, a dozen coins a run. Not one of
  these hosts is reachable from the session that built this, so every parser is tested on the feeds' documented
  shapes; the first box run is where they meet the real answers, and crypto.json's `errors` says what any source
  answered.
* The direction read (engine/cryptoread): six textbook signals on the last daily close — price against its 200- and
  20-day averages, the 50-day against the 200-day, the MACD histogram, RSI over 50, the month's move — how many
  agree, which way, and why in words; a week-ahead range (one standard deviation of the last 30 days' moves); the
  30- and 90-day highs and lows. None for a dollar coin or a wrapped one. Its record is measured on every coin's
  history a week at a time, using only the candles up to each day, against the best fixed guess on the same weeks
  ("up" every week or "down" every week), with the margin worked out across weeks because coins move together. On
  coins that drift nowhere it says "within noise" (tested), and it is drawn on the page whatever it says.
* Members' only: the read, as the radar's coins are (gate.PAID_KEYS_BY_FILE `crypto.json: reads`); the list, the
  charts, the news and the read's record are facts and free in the file. The page itself sits behind the plans like
  the radar (not in WALL_OPEN); opening it to free readers is one line. The store apps skip it, as they skip the radar.
* The look follows the owner's screenshot of Coinbase's Crypto tab (sent the same afternoon): "Today's most traded"
  and "Top movers" as rows of cards to swipe (the coin's mark, its seven-day line, its name, its price and its day),
  then on a phone the list as Coinbase draws it — the name with "market cap · volume" under it, the price with its
  day on the right, ↗ and ↘. The desktop keeps the sortable table.
* More than the screenshot: a Heatmap tab (every coin a tile, area by the square root of market cap, colour by the
  day); a members' Signals tab (strongest uptrends and downtrends, fresh golden and death crosses, back above or below
  the 200-day this week, oversold and overbought); and on each coin's chart the read's own weekly calls for the last
  half-year, green where the week went the read's way, with the coin's own count ("right in 43 of 89 weekly calls").
* The chart's indicators are computed in the browser from the same candles and held to the engine's numbers to nine
  significant figures by tests/test_the_crypto_page_reads_the_charts_honestly.py (11 tests; node runs the page's own
  functions). Pins that named every page moved with it: the drawer's first tier (Crypto after Sim Games), the store
  app's skipped pages, the early-return pages that write their own address (six), the phone sheet's Research group.
* Later the same afternoon: live with fb25c1a5 at 16:31:58Z. The box's first runs answered from every source
  (`errors` empty): CoinGecko's list of 100 coins, candles from both Coinbase and CoinGecko (14 charts in the first
  minutes, the rest filling a dozen coins a run), Alternative.me's index (5, Extreme Fear), 60 headlines, CoinGecko's
  trending ten. The read's record on its first 521 weekly calls across 11 coins: within the noise of the fixed guess.

### 15–16 December: the crypto page goes deep — a report for every coin, every day

The owner, after the first page: "look at TradingView ... how those lists work, and then dive deeper into just a
crypto model for all the coins ... HMA's 200-week moving average ... ChartInspect ... a quote-unquote game report or
report for each coin that can refresh every single day ... that day, that week, that month, that year ... any coin
possible ... the most advanced crypto guide and tool possible".

* The list grows to CoinGecko's largest page, 250 coins, and becomes a screener: three column sets (Overview;
  Performance — 24h, 7d, 30d, 1y, from its high; Technicals — the indicator board's verdict, RSI, the 200-day, the
  chart read, the week ahead), filters for network (Ethereum, Solana, BNB Chain, Base, Bitcoin and more) and sector
  (layer 1, layer 2, memes, DeFi, AI, real-world assets, …) from CoinGecko's own categories, market-cap bands and the
  board's verdict. Search reaches the top 2,500 coins; a coin past the 250 opens a short page of what CoinGecko's list
  says about it.
* Each coin's daily report (engine/cryptoreport), members': the chance of a higher price by tomorrow, in a week, a
  month and a year, beside the plain base rate, with the 50% and 90% ranges; what the chart signals, the indicator
  board and the long view say; the levels to watch; the market around it; what changed since yesterday. Written from
  numbers only, as the sports reports are. How sure it sounds is measured, not chosen: a horizon leans ("likelier
  higher") only where the outlook beat the base rate on years it never saw, and by three points; otherwise "about the
  usual" or "not yet proven"; the year never leans (a decade of Bitcoin is about ten independent looks).
* The outlook (engine/cryptooutlook): how often days set up like today — the six chart signals, and the market on the
  same side of Bitcoin's 200-day average — were followed by a higher price, pooled over every coin and shrunk toward
  the base rate; ranges from the coins' own volatility-scaled moves. Its record is walk-forward (each year predicted
  from the years before it only) and free: right against the best fixed guess, Brier skill, how often the ranges held.
  Every day's outlook is also logged and graded as each horizon passes — the live record, from 16 December. Tested:
  on pure noise it claims no edge and its ranges hold at the rates they state; where trends persist it finds one.
* The indicator board (engine/cryptotech), free: TradingView's published method — fifteen moving averages and ten
  oscillators, each a vote by its own rule — in plain words, with a dial and every indicator's value.
* The long view (engine/cryptocycle), free: the 200-week average, the Mayer multiple, the Pi cycle lines, the 2-year
  multiplier, the golden-ratio levels, the bull-market support band, and for Bitcoin its power law (fitted to the
  closes held) and the halving clock with where each cycle held peaked; the altcoin season index across the list. The
  on-chain measures (realised price, MVRV) need data the site has no licence to republish, and are left out.
* The chart: day or week candles (the weekly chart carries the whole history, Bitcoin's from July 2015), a log scale,
  the Hull average, the 200-week average on the daily chart, the bull-market band on the weekly one.
* Files: the per-coin file adds its weekly candles, the board and the long view; the members' reads, outlooks and
  reports move to cryptoreads.json (paid whole, loaded when a coin opens) so the list page stays light; the search
  index is crypto_index.json (free). History is kept to 4,400 days a coin, backfilled a page a run.
* Any coin at all, for members (engine/cryptolookup; /api/crypto/search and /api/crypto/coin): past the index, the
  search asks CoinGecko's own (every coin it lists), and a coin past the list opens a full page built when asked — a
  year of CoinGecko's daily closes with the indicators drawn on them, the indicator board on closes, the long view a
  year allows, every network it lives on with its contract address, its categories, links (https only) and
  description (plain text). One budget for the whole box (8 CoinGecko calls a minute across every member) so lookups
  never take the crypto build's own allowance; past it a lookup answers from its last copy or says to try again in a
  minute. Members' only, entitlement checked before anything is fetched.
* The market's day, above the strips: Bitcoin's trend, fear and greed and the altcoin season in one line; how many of
  the list's coins the indicator board calls bullish or bearish and how many rose in the last day; for members, the
  coins whose week leans either way, by name.
* On-chain, a tab of its own, free (engine/sources/onchain): where the money sits — the value locked in each chain's
  apps and its move over a day, a week and a month; the dollars on-chain — every dollar stablecoin's supply and its
  moves; the decentralised exchanges' volume, in all and by exchange (all three from DefiLlama's open data); and
  Bitcoin's own network from mempool.space — the fee for the next block, the hash rate and its month, the next
  difficulty change. Credited on the page. Each feed stands alone: its last good copy stays up, a feed that fails or
  answers slowly rests half an hour (the board's errors say so every run it rests), and the whole gather stops at 40
  seconds, so the list never waits on it. Not the licensed measures above (realised price, MVRV): these are the
  market's plumbing, published openly. A chain's token, a dollar coin and Bitcoin also show their own on-chain rows
  on their pages.
* How a coin moves (engine/cryptorisk), free, from the closes already held: volatility over 30 and 90 days, how
  closely and how far it has followed Bitcoin over 90 (correlation and beta, each day paired with Bitcoin's same
  day), its worst fall in a year (from a high to a later low), and a table of every calendar month's return since
  its history began, with each month's average, middle and how often it rose. A Risk view in the screener sorts the
  list by them. A month whose closes are not at the months' ends is left out rather than stretched over the gap, and
  the month under way is marked as such.
* A Guide tab: every measure the crypto pages show, in plain words — what it is, how the site works it out and how
  it has been read (the list, the chart, the indicator board, the long view, how a coin moves, on-chain, fear and
  greed) — and how the members' daily report is made, when it is allowed to lean, and how it is graded.
* Bitcoin's chart can draw its power law: the long view's fitted line and its band one standard deviation either
  side, over every day or week shown (a Power law button on Bitcoin's chart; best read on the log scale).
* The log scale now hugs the prices shown. It had been meant to since the first deep pages, but a later key in the
  axis's settings undid the bounds, so a log chart ran from one power of ten to the next with the price squeezed
  into the middle; a test now builds the chart's settings and checks them. The price axis labels whole dollars from
  $1,000 up.
* The market's mood, at the top of Signals for everyone: the Fear & Greed index today against a day, a week, a month
  and a year ago, each with the feed's own label, and the year as one line between the fear and greed marks. The
  build now keeps a year and a bit of the index (Alternative.me's daily readings, one a day, compact on the board).
* The screener's Signals filter, for members: overbought (RSI 70+), oversold (30 or under), above or below the
  200-day, the week leaning higher or lower, strong up- or downtrends — over the reads the list already carries.
* A coin's networks and sectors open the list filtered to them, and its sector's five largest other coins are named
  under them: one tap from a coin to its neighbours.
* The apps, from DefiLlama: the On-chain tab lists the largest by value locked (exchanges' own wallets and whole
  chains left out), and a DeFi token's page shows the value locked in its own apps — every version summed (Aave V3
  and V2 share AAVE), with the day's and week's moves worked back from each version's own.
* Each on-chain feed is asked only when its last answer is due — an hour for DefiLlama's chains, dollars and
  exchanges, six for the apps, ten minutes for Bitcoin's network — rather than re-reading a cached answer of a few
  megabytes every five minutes on a one-CPU box. One of Bitcoin's three feeds resting keeps its last numbers for
  two hours, then they drop off the page rather than stand as if fresh.
* Leverage, from Hyperliquid (the largest on-chain futures exchange, its public info endpoint): the On-chain tab
  lists the fifteen markets with the most open interest, with each one's funding as a yearly rate and the day's
  volume, and a coin's page shows its own (matched by ticker among the 150 largest coins only, the larger coin
  first, so a small coin sharing a big one's ticker is never handed its numbers). The endpoint answers a POST, so
  the feed carries its own small cached POST: parse first, cache second, the last copy when the host is down.
* Compare, a tab of its own: up to four coins as one line each, rebased to 100 where the span starts (a month to two
  years, from each coin's own daily closes), with each one's return, volatility and worst fall over the span and how
  closely each pair's daily moves went together, paired day by day.
* Your holdings, kept in the browser only: on any coin's page, enter the amount held and the average price paid.
  The Watchlist then keeps every held coin and adds them up at the list's prices — what they are worth now, the
  day's move in dollars (from each coin's 24-hour change), and the gain or loss, claimed only on coins given a
  price paid. Nothing is sent to the site; a bad copy in the browser's storage reads as no holdings.
* Fixed (live since the first crypto page): on a phone, a coin's direction read ran its longer reasons past the
  card's edge, where they were cut off — four of six lines on every coin page at 390 pixels. The colours that keep
  a move like "↗ 2.41%" on one line were set on each whole reason; the reasons wrap again. Every crypto view was
  then swept at 390 and 320 pixels for any other text past the screen: none.
* Any coin priced in Bitcoin: an In BTC switch on each coin's chart (not on Bitcoin's, a dollar coin's or a wrapped
  coin's) draws the coin's close each day over Bitcoin's close that day — the ETH/BTC kind of chart — paired by
  the day itself, so a day either coin lacks is left out rather than slid against the next; weekly candles the
  same way by their week. A line, since the two coins' highs and lows came at different moments; every indicator
  then reads that line. The hourly spans stay in dollars and are not offered while it is on. The Guide says how to
  read it.
* Sectors and networks, under the heatmap: each of CoinGecko's groups among the list's coins (memes, layer 1s,
  DeFi, AI, …, and the chains: Ethereum, Solana, Base, …) with its move over a day, a week and a month, how many
  of its coins rose today, and its best and weakest coin. A group's move is its total market cap's — today's total
  over what the same coins were worth then — so its biggest coins count the most, as in the market; dollar and
  wrapped coins are left out and a group needs three coins to be shown. Each column sorts it; a group's name opens
  the list filtered to its coins.
* The next halving, counted by the chain: mempool.space's difficulty answer already gave the next retarget's height
  and the blocks left to it, so Bitcoin's height is their difference, the next halving is the next multiple of
  210,000 above it, and its date the retarget's date plus the blocks from there at the recent time a block. The
  network card names the block, the blocks to go and the month; the long view's halving clock counts its days from
  it, and from its own four-year estimate when the feed is down.
* A coin page's jump row, the game page's: chips under the coin's name for each section the page drew (report,
  chart, indicators, market, the holding form, the direction read, the long view, on-chain, how it moves,
  headlines), in the page's order, each landing its section just under the site's bar. A chip whose section came up
  empty is hidden, and shows once it fills; a dollar coin's page has no long view to jump to.
* Buying a little at a time, on every coin's page: the same dollars every week, two weeks or month over a year,
  two, four or all the closes held — what was spent, the coins bought and their average price (dollars over coins),
  what they are worth at the latest close, and the same total spent at once on the first day instead. Each buy at
  that close; the buys keep a fixed calendar (a day with no close buys on the next one held, and the dates after it
  stay put); past the daily closes held, buys a week or more apart run on the weekly closes, which reach years
  further back, and the card says so. A sum of the past, with no fees, not a forecast.
* Rocket Radar moved inside the Crypto page (the owner, the same evening: the Rocket Radar page becomes "the crypto
  page, and then the [Rocket Radar] area will just be like its own page on the crypto page"). The drawer's Radar
  tile is the Crypto tile now, and the list's own Crypto row left with it, so there is one door to one page. The
  Crypto page has three tabs — Markets, News and Rocket Radar — and Rocket Radar's board sits under the same tab row
  at #crypto/rocket-radar; old #memes links still open it. The phone's sheet lists Crypto only.
* Each coin's own Fear & Greed (the owner: "There should be a fear and greed index for coins"). The market's index
  is one number for all of crypto; this is the same idea for one coin, from its own daily candles: momentum, RSI,
  calm (the last two weeks' swings), volume signed by the week's move, and how near the close sits to its year's
  high — each judged against the coin's own last year, so a coin that always swings hard is not "in fear" for
  swinging hard — averaged into one score in the market index's bands (engine/cryptomood.py). On every coin's page
  beside the indicator board: a dial whose needle sweeps in to the score, the five parts as bars, the last 90 days
  over the bands, and what followed that band over every day of every coin's history, a week and a month on, beside
  any day. The screener's Technicals columns carry it (sortable) and a Fear & Greed filter keeps one band; the
  Signals tab shows how the list's coins spread over the bands (a band opens the list filtered to it), the middle
  coin, the most fearful and the greediest, and the record band by band. Free, like the indicator board; it needs
  about five months of a coin's candles. A record of the past, not a forecast: the days overlap and cluster.
* Momentum across coins (the owner: "our models for crypto should be trying too see where the coins will be
  going"). Each Sunday the list's coins are ranked on their last three weeks' return and each fifth is followed
  through the week after: the rule Liu, Tsyvinski and Wu published for crypto's momentum factor (2022), measured on
  the site's own coins and never fitted to them, walk-forward by its construction (engine/cryptomomentum.py). The
  Signals tab shows the leaders and laggards and the record — the top and bottom fifths' week after, the weeks the
  top led, the gap with its standard error, year by year and the last 26 weeks — and calls a gap inside two
  standard errors no reliable edge, whichever way it leans. The Performance columns carry each coin's three weeks
  (sortable, the top and bottom fifths marked) and a coin's How it moves card its place among the list. The coins
  are today's list, so the past leans toward coins that lasted; the page says so.
* The range ahead on every coin's chart (members). The daily outlook already said where the price ended half the
  time and nine times in ten a day, a week and a month after days set up like today; the chart now draws those
  ranges forward from the close the outlook read — two shaded bands and a dashed middle line, straight in log price
  between the horizons — with the days ahead added to every pane's axis so the volume and RSI panes stay lined up.
  The tooltip over a day ahead says the middle and both ranges in dollars; the note under the chart says how often
  the live record has seen the ranges hold (the record began 16 December, so it says so until enough are graded).
  Daily candles in dollars only; a toggle turns it off; free readers see the chart as before.
* Bitcoin's halving cycles, side by side (the long view, free): each cycle's weekly closes from the week its halving
  fell in, as a multiple of that week's close, against the days since — the cycle-chart sites' best-known picture,
  drawn from the closes held (Coinbase's begin in 2015, so the 2012 cycle is not among them; a cycle whose halving
  week is not held is left out rather than started late). The cycle under way is drawn over the finished ones with
  today marked; the key gives each cycle's high and its day, and the note says the highs have shrunk only where the
  closes show it.
* Volume surges: each coin's newest complete day of volume against the average of the thirty days before, from its
  own candles (so the units always match). The Signals tab lists the coins trading twice their usual day or more,
  most first, beside the day's move — a surge says the market noticed something, not which way; the Risk columns
  sort on it and mark a surge; a coin's How it moves card says its own.
* Your wallets (members, on the Watchlist): add a Bitcoin, Ethereum-style or Solana wallet by its public address —
  pasted, or shared by your own browser wallet, which hands over the address and nothing else — and see what it holds
  at today's prices, every wallet summed. An Ethereum-style address is read on Ethereum, Base, Arbitrum, Optimism and
  Polygon at once (Blockscout), Bitcoin from mempool.space (pending included), Solana from its public RPC. Read-only by
  construction: nothing asks for a signature, a transaction or a recovery phrase, and nothing could be signed. The
  server does the reading, so the page still talks to this site alone, and the address travels in the body of the
  request, never in a URL, because access logs write URLs down; the server keeps answers two minutes in memory and
  writes nothing down. A chain's own coin is valued at the list's price; a token only at the explorer's price, never
  by its symbol (spam tokens borrow real ones), so the unpriced are folded apart with a warning never to follow a
  token's link. One budget for the whole box keeps a script from making the site hammer the explorers.
* The charts, for reading and for history (the owner: "the charts are hard to read ... you should be able to see the
  history"): every candle held is now on a coin's chart and the span only opens the window on it — drag, pinch or
  scroll back through all of it, with a navigator under the chart showing the whole history in miniature. Days gain
  2Y, ALL on days opens the weekly candles over the whole history, the dates take their years once the window is wide,
  and a window the reader moved to survives switching an indicator. A readout over the chart replaces the box that
  covered the candles: the candle under the pointer or finger (or the last one) as open, high, low, close and the move
  from the day before, then each line's value in its colour, a read's call on its day, the range ahead's ranges on
  its days. The last price sits on its axis in the day's colour, the short panes name themselves, volume's axis no
  longer crowds RSI's, and RSI is marked at 30 and 70.
* Compare reaches back past two years: 4Y and ALL from each coin's weekly closes, every line from the first week all
  the coins picked hold, on a log scale, with weekly volatility and ties.
* The look (the owner: "better graphics, better animations"): the cards at the top draw their lines in with a soft
  fill when the page opens, say the line's own span and move beside it ("7d") and label the day's move 24h, and rise
  in one after another; a refreshed price that moved flashes green or red for a moment on the table, a phone's list
  and a coin's page; on a phone a coin page's twelve section chips are one swiping line. The site's reduced-motion
  rule ends every animation at once.

### 15 December, evening: the books' own prices, ready for the Record, and a read that walks the legs forward

The exact numbers are now in the record (parlayledger `at_book`, every ticket, live since the afternoon push). On the
record of 15 December (14:43 ET) the 4,318 graded tickets came to +662u at the take price, -122u at each leg's own book
quote multiplied and -374u after the best case of a book's same-game cut; 253 of them were on offer at the take price
or better. Of the estimates above, the one after the cut was close (about -390u against -374u); the one at the
legs' quotes was 33 units too kind (about -89u against -122u).

* The Record can say it: on a kind's card, the units at the legs' own book quotes multiplied (and after that cut where
  it differs), against the units at our take price, and how many tickets were on offer at the take price or better;
  under a list, every kind's together. Built and tested, and switched off (record.js `GP_AT_BOOK`): whether the page
  shows it is the owner's call, and a yes is a one-line change.
* A read for the box, `homecheck.py legsatbook` (RUN_NEXT 01g). Every leg graded on the reports' parlays and SGPX, each
  bet once, by league, market and side as a single at its own quote. Then every ticket walked forward a day at a time,
  each leg judged only on the legs graded before its day (a leg passes while legs like it returned more than they
  cost, 30 of them at least): the tickets whose legs were all beating their prices against the rest, at the books'
  prices, against a bar registered before it runs (money after the cut, and more than two standard errors ahead of the
  rest). It changes no ticket. A rule built on it would change which tickets post, and that waits for the owner.

### 16 December, morning: the cut at its smallest, the band to its largest, and the crypto lookups safe to share

The Record's at-book line is still switched off (record.js `GP_AT_BOOK`); these change what it will say when it is on,
and what `at_book` carries.

* It called the same-game cut a book's "usual" one. The cut it takes (4% on two legs from one game, 12% on three or
  more) is the smallest a book takes, so the card and the docs say so, and the tickets on offer at the take price or
  better now read after that cut too, not before it.
* `at_book` carries the other end of the band: every kind's units after the largest cut (15% and 30%), as
  `after_worst`. A ticket left with one leg standing (the others pushed or void) is paid as a single at that leg's
  quote, with no same-game cut. And it counts the tickets whose legs name more than one book (`mixed_books`), because
  those cannot be placed at one book's prices at all.
* Labels only: the record of 15 December was read at 14:43 Eastern time, not UTC.

The crypto page's two members' lookups go live with this push, and five holes found by review before they did were
closed first (engine/cryptowallet.py, engine/cryptolookup.py), and one bug that touches the whole page:

* A wallet read had one explorer budget for the whole box, 60 calls a minute, and an EVM address costs ten, so one
  member's six EVM reads in a minute (or a Watchlist of six EVM wallets refreshing) left every other reader busy. Each
  explorer now has its own minute, and one member may hold at most half of any explorer's.
* A wallet answer was shared by every reader, so its time told a second reader that somebody had read that address in
  the last two minutes. It is now kept for the member who asked, and dropped two minutes after it was read (it used
  to stay in memory until 400 more addresses came).
* An explorer's answer was read and parsed whole, five networks at once, on the box that serves the whole site. An
  answer past 2 MB is now refused as it arrives, and that network is named as missing.
* A coin CoinGecko does not know spent a call every time it was asked (a 404 keeps no copy), so one member could hold
  the whole box's lookup budget with one made-up id. CoinGecko's "no such coin" is now believed for an hour.
* A coin drawn from a copy kept days before said it was updated now, and the page ends the coin's 7-day line there.
  `updated` is now the copy's own time.

* One more, from the same review, in every coin drawn from CoinGecko (any coin past Coinbase's list, and every coin
  looked up): CoinGecko's point at midnight is the close of the day that has just ended, and it was filed under the
  day that starts there. Those coins ran a day behind the coins drawn from Coinbase: a finished day's own close was
  overwritten by the day's price so far, and the correlation and beta with Bitcoin (drawn from Coinbase) paired each
  day's move with the next day's. A coin priced exactly as Bitcoin came out at a correlation of -0.02; it now comes
  out at 1. The box rewrites each such coin's file every 12 hours, so all of them line up within half a day of this
  push.

Two of the review's findings on the page itself, fixed in the same push:

* A coin's report kept whatever the members' file answered for ten minutes, and when the server erred a paying member
  is answered with the sealed public copy, so they saw locks for ten minutes. A sealed copy is now kept half a minute.
  And a members' file that never came left "Loading today's report…" up for as long as the page was open; the card
  now says the report did not load and to open the coin again in a minute.
* The Technicals, Risk and Performance views are wider than the list's box at a tablet's or a small laptop's width,
  and the box clips: their right-hand columns, the members' Week ahead among them, could not be reached. The table now
  scrolls sideways in its own box.

Still open from that review: one member can still spend the lookup budget with searches that are all different, and
nothing caps the lookups' CoinGecko calls a day. Both need a member's own account to do, and are noted for the crypto
work that comes next.

### 16 December, later in the morning: the review's other fourteen, on the crypto page

The same review left fourteen findings that had not been checked against the code. Two agents checked them: thirteen
held as written, and one held in part. All fourteen are fixed here, each with a test that fails on the code before it.

What the reports are worked out from (crypto_build.py, engine/cryptooutlook.py):

* **The day's close.** A coin's candles are fetched every hour (Coinbase) or every twelve (CoinGecko), a few coins a
  run, and the first run after midnight took the candle as it stood at the last fetch as the day's close: most coins'
  board, outlook and report for the day, and the day's line in the live log, read a price from before the day ended,
  and were not worked out again that day. Each coin's candles now carry the time they were fetched, and a day counts
  as closed for a coin only once its candles were fetched after the day ended. Until then its report stays on the day
  before, and says so by its date. A coin whose close lands before Bitcoin's waits for Bitcoin's, by a day at most,
  because its outlook reads the market's trend that day. A Coinbase coin moves on within the hour after midnight; a
  CoinGecko-only coin within twelve hours. (The review also suggested fetching CoinGecko-only coins first after
  midnight; that spends CoinGecko calls, which have no daily cap yet, so it waits for that cap.)
* **The live log.** The day's outlooks were written to the log before the run saved that it had written them, at the
  end of the run. A run stopped in between (the launcher stops a build at 280 seconds) or a second build alongside
  wrote them again, and the live record counted those days twice. An outlook already in the log is not written again,
  and the grading reads one line per coin and day.
* **The outlook's record** ("How this outlook has done"). It predicted each year from every day that started before
  it, whenever that day's horizon ended: the year ahead was scored with the whole year before, every day of which
  closes inside the year being scored, and the month with the last 30 days before. The page says each year was
  predicted from the years before it only, and now it is. On the test's trending synthetic market the year ahead's
  "right" falls from 58.9% to 49.4% and its first scored year moves a year later; the month and the week barely move.
* **The ranges** (the 50% and 90% bands, and the cone on the chart). They come from one shape of every past day's
  move, across every coin and any setup, sized by the coin's own recent swings, so every setup gets the same band.
  The page said they were where days set up like today ended. The words now say what they are, and that the dashed
  line is the typical move, not a lean. A shape for each setup is a model change to measure before it ships, and
  is noted here for the crypto work that comes next.

What a reader sees on the page (web/js/crypto.js, web/css/crypto.css):

* A section with nothing in it hid its jump chip in the code, but the site's chip style drew it anyway ("Long view",
  "How it moves", "Buy over time" on a young coin or while a file loads). It is hidden now.
* A search's late answer redrew the list into the heatmap's or Compare's box when the reader had moved to one of them,
  leaving a blank box or Compare stuck on "Loading the coins…". Those tabs are left alone.
* Priced in Bitcoin, every volume bar was green (a ratio has no open of its own). The bars are coloured by the close
  against the day before.
* The chart's spans followed the In BTC switch rather than the price drawn: after In BTC on any coin, ALL on Bitcoin's
  page kept two years of daily candles, In BTC at 2Y on weekly candles lit no span, and a 1D picked on Bitcoin's page
  carried onto the next coin in Bitcoin. The spans now follow the price the chart is drawn in.
* Compare drew a line in the colour of the slot before it when a slot was set to None. Each line takes its slot's
  colour, as the dots and the table do.
* Compare's chart did not follow the window when a phone turned or a window was resized. It does.
* A member's search with a "$", brackets, an apostrophe, an accent or another script said "Searching CoinGecko…" for
  good, because the lookup declined to ask. The search is cleaned to what CoinGecko takes ("$pepe" asks for "pepe"),
  and a search that leaves nothing to ask promises nothing.
* Where the browser refuses to save (cookies off, or storage full), a holding vanished on Save and a star went dark
  again. Both are kept for the visit.
* After a deploy that adds a part to the coins' files, Bitcoin's page said its indicator board "waits for 30 days of
  candles". A coin whose file already holds the days now says the part comes with the site's next run.

Before these went live, two agents reviewed the fixes themselves: one the page, one the build and the outlook. Two
more then reviewed those fixes in the same way. What they found is fixed here too, each with a test that fails on the
code before it.

On the page:

* **A cashtag hid the listed coin.** "$pepe" asked CoinGecko for "pepe", but the list was still searched for "$pepe"
  and showed nothing. The list is searched for the cleaned words as well, so "$pepe" finds Pepe on the list.
* **Accents and other scripts.** "Pokémon" was asked as "pok mon". Accented letters fold to their plain letters, on
  the list and in the lookup, and so does what is typed: "Pokémon (SOL)", or a name in Hangul or kana, typed the way
  it is listed, finds it. Letters with no accent to take off read as their plain ones ("Đồng" asks for "dong", not
  "ong", which every Kong and Long answered). A search in a script the lookup cannot take asks it for nothing, and a
  lone accent mark finds nothing rather than every coin.
* **A coin looked up past the list** was promised its own Fear & Greed "with the site's next run". The runs work the
  index out only for the coins on the list, so it never came. The card now says that, without a count of the list's
  coins (that count took in the dollar coins and wrapped copies the index is not worked out for).
* **The board's wait** counted today's unfinished day as one of its 30, so a coin with 29 days that are over was
  promised its board within the hour. It counts the days that are over, as the coin's candles know them: a day counts
  once they were fetched after it ended, which for a coin drawn from CoinGecko can be twelve hours after midnight.
  Each coin's file now says when its candles were fetched.
* **ALL carried to another coin.** ALL tapped on a coin priced in Bitcoin stays on daily candles. Opening Bitcoin's
  page next (it has no In BTC switch), or switching In BTC off at ALL, kept two years of daily candles under a lit
  ALL. ALL now asks for its candles again (the weekly history, where that reaches further), unless the reader picked
  Days at ALL. Weeks that ALL chose (not the reader) go back to days where they should: In BTC switched off and on
  again at ALL, Bitcoin's page between two coins in BTC, and a coin a few weeks old opened after Bitcoin's page used
  to stay on weekly candles.

In the build and the outlook:

* **The day's records and the list's momentum.** The day's-close fix above covered each coin's daily parts and the
  live log, but not the records worked out at the first run after midnight and kept all day: the read's record, the
  outlook's tables, the coins' own Fear & Greed record, momentum's record and the list's momentum ranking. Nor did it
  cover the market read (Bitcoin against its 200-day average, the altcoin season index). They still took each coin's
  last price before midnight as the day's close, up to twelve hours early for a CoinGecko coin: in the review's run,
  one such coin's three weeks read -3.37% on the list at noon, where the real figure was -1.03%. The records now stop
  at the day before yesterday, which every coin has closed by then. The list's momentum is ranked every run on each
  coin's newest closed day, and the market read takes each coin's closed days.
* **When a coin's candles were taken.** Coinbase answering with no candles stamped the coin's file with the new time.
  A CoinGecko copy kept from before midnight (a member's lookup keeps one for six hours under the same name) was
  taken as new. Either way, the coin's day closed on a price from before midnight. An empty answer now leaves the file
  as it was, and the build asks CoinGecko itself.
* **A log line cut short by a crash** took the next one with it: the line appended after it joined it, both were
  skipped, and that coin's outlook for the day was never graded. The cut line is ended first.
* **Bitcoin's candles stuck for a day or more.** A coin waits a day at most for Bitcoin's close. Past that wait, its
  day was worked out with no outlook, and not worked out again when Bitcoin came back. It is now, once Bitcoin's close
  for that day is in. This covers the coin's newest day only: if Bitcoin's candles are stuck across two midnights or
  more, the days in between still go without an outlook, as before.
* **The live record's cost.** Coins now reach the new day one fetch at a time. Every run that logged a line read and
  graded the whole log again: about 70 runs a day, a second a run on a year of log (reading it 0.62 s, grading it
  0.47 s, measured). It is graded at the first run of the day, then at most once an hour while lines come in (13 runs
  in the review's simulation). Appending reads only the log's last megabyte (16 ms). A run stopped after appending
  and before saving (the 280-second limit) used to leave the count of logged outlooks short until the next day; the
  next run now has the record graded again within the hour.
* **An answer from CoinGecko with no prices** left the coin due at every run after, the stalest coin, so it took one
  of each run's two CoinGecko asks every five minutes. It waits six hours, as Coinbase's empty answer does.
* **The day's records on the day this goes live.** The records are kept under the day's key, and the new reading did
  not change that key: the records the old reading worked out that morning would have stood until midnight. The key
  now names the reading, so the first run after the deploy works them out again.


### 16 December, early afternoon: the crypto page's records, worked out less often, and no coin's history lost to a change of source

The crypto page keeps four records for the day: how the read has done, the outlook's tables and their record, the
coins' own Fear & Greed record, and momentum's record. On the live site they were worked out again at 7 of 8 runs
between 09:42 and 10:29 UTC; a run that worked them out took 60 to 141 seconds, against 33 for one that kept them,
on a box with one CPU.

* **Why it happened.** Not a fault in the data. The records are kept under a key of the coins held and their
  history, and the morning's longer list (250 coins, up from 100) moved that key at nearly every run: the coins only
  CoinGecko carries got their first candles two a run, each one a coin more in the key, and a coin crossing the list's
  last places (about 250th) moves it too. A review of the live board confirmed it: at 10:47:57 exactly the next two
  coins in line got their candles, and the records were worked out again over 184 coins where the run before had 182.
* **The change.** Within a UTC day the records are worked out again at most every six hours as the coins held move.
  They are worked out at once at the first run of a new day; after a deploy that changes how they are worked out (the
  build's and the crypto engines' code is part of their key now, so nobody has to remember to say so); and when more
  than a tenth of the coins held are new to them, as on a new box, where the first run holds a few coins and the rest
  come in 25 a run. A coin new to the kept records has its own calls at once (the read's marks on its chart and the
  line under its read), worked out over its own history.
* **Fixed before it went live.** The first version held the first run's records for six hours (the build's own test
  caught it: its outlook's record counted 3 coins of 4); held momentum's "no record yet" while ten coins or more were
  ranked beside it; stopped every run at a kept file the build had not written so; and kept a change to the records'
  code until midnight. A review found the last three. Each fix has a test that fails on the code before it.
* **Measured after the backlog cleared** (11:51 UTC, the last of the new coins in): over the next 13 runs, to 13:00
  UTC, the live code worked the records out again at 2, both for one coin leaving the list's last places and coming
  back (12:37 and 12:49). This push holds both until six hours after the last time: one coin is far under a tenth of
  197.

The same review found three ways a coin lost its history, and all three reproduced on the code before this push:

* **A Coinbase market missing from one day's list of markets** (the list leaves out a market Coinbase has halted,
  disabled or set to cancel-only) put the coin on CoinGecko twelve hours later, and CoinGecko's answer, a year of closes, replaced the coin's
  file: a coin of 1,795 days held 366. Back on Coinbase the next day, the file was dropped and the coin started again
  from one page of 300 days, its history marked as complete, and never asked for more.
* **One run where CoinGecko's price and Coinbase's differed by more than a tenth** (CoinGecko's list is served from
  its last copy, of any age, when CoinGecko refuses; or a fast move) set Coinbase's market aside as another coin's
  for good, with the same loss.
* **A coin only CoinGecko carries never held more than a year**: each answer replaced the last.

Now a CoinGecko answer keeps the days a coin's file holds that it does not give: a Coinbase file's candles for the
days that had closed when they were fetched, and a CoinGecko file's days before the answer's first. A coin back on
Coinbase keeps those candles, and its first page takes the days CoinGecko's closes held, so its file is candles
throughout again. A market set aside as another coin's is asked again a day later; another coin's market disagrees
again and stays aside. Every Coinbase coin asks once for the candles behind its first at the first runs after this
push (ten a run), so a coin cut before has its history again; whether any coin on the box was cut is not known from
here. One of each run's two CoinGecko asks now goes to the stalest coin
already held: while the longer list's new coins took their first closes (more than four hours this morning), no coin
already held was asked.

A second review of the history work, before it went live, found what it brought in, and this push fixes it:

* **Two sources' volumes in one file.** A coin's file can now hold Coinbase candles beside CoinGecko closes, and the
  two count volume differently: a candle the coins traded on Coinbase, a close the dollars traded on every exchange.
  In the review's run a coin's day came out at 2,283 times its month's volume where the truth was 1.6, and its mood
  and its 20-day volume-weighted average went wrong with it, for up to a day. The build now reads a coin's volumes
  from one source, that of its newest day that is over (a coin moved this morning is read on its candles until its
  first CoinGecko close is in); the other source's count as missing, and the coin's mood treats a missing volume as
  missing rather than as a day of none traded. So a coin drawn from CoinGecko shows blank volume figures
  rather than wrong ones: the volume surge and the 20-day volume-weighted average for its first month there, the
  volume part of its mood for about five months (the part is judged against its own last year and needs 120 days of
  it); back on Coinbase, its figures are worked out again the same run, not the next day. A coin that leaves Coinbase
  for good shows the same gaps; CoinGecko's answer carries its volumes for the days the file keeps as candles, and
  keeping those would close them (docs/NEXT.md).
* **Another coin's market, taken back.** Asked again every day, a market set aside as another coin's was taken back
  on the first day the other coin's price came within a tenth of the list's, and with it that coin's history (the
  review's run: 1,480 of the other coin's days in the coin's file). A market is now taken back only if it agrees with
  the coin's own closes over the days both hold (the middle of the ratios within a tenth, days that are over only, so
  a fast day does not set a coin's own market aside); and a coin's Coinbase candles stay under a CoinGecko answer only
  if they price the same coin. One coin's two sources sit well inside that: Coinbase's close over CoinGecko's price
  at the same midnight ran from 0.957 to 1.047 over 721 days of the board's 103 Coinbase coins.
* **A coin whose older history could not be asked for** (its market gone from Coinbase's list, or an ask that
  failed) took one of the run's ten asks for older pages at every run: a coin off the list for 10.7 hours in the
  review's run. The asks for every Coinbase coin's older pages at the first runs after this push would have met it.
  Such a coin now waits for a market, or a day after a failed ask.
* **A file from before files carried the time they were fetched** (07:24 UTC this morning) leaves its last day, which
  may be that day as it stood at the fetch, to the next CoinGecko answer.
* **Not fixed, and logged in docs/NEXT.md, none of it new with this push**: a coin only CoinGecko carried, newly
  listed on Coinbase, keeps only Coinbase's page and drops its closes from before the listing (15 of the board's 103
  Coinbase coins hold under a year of candles, so at most 15 such listings in the year); a coin on CoinGecko for more
  than 300 days, back on Coinbase, has a
  hole between its old candles and its first page; and another coin's market of the same ticker can still be taken
  at a coin's very first ask, when there is nothing to set it against, until the two prices part.

At the first runs after this push: the four records are worked out once (their code changed); the daily figures of
the 147 coins drawn from CoinGecko are worked out once more, the same day, over two runs (125, then 22: under a second
in all, in the review's run on the live files); each Coinbase coin asks once for the candles behind its first, ten a
run (about an hour and a half, by the review's run); and each CoinGecko file is replaced by its next answer once, as
every answer did before, and kept from then on. A CoinGecko file still filed a day behind at the push (one written
before this morning's 1d4988ec: about 45 of 147 at 12:19 UTC, fewer by the push) keeps figures worked out on it until
midnight. The message of 2514dd45 says the coins' daily figures are worked out again "inside PARTS_BUDGET"; they are
not: 147 coins against a budget of 125, so the last 22 wait one run.

Not in this push, for the owner: tokenized stocks (xStocks), yen stablecoins and dollar tokens that pay a yield count
as coins in the records and get a read. Whether they should is a call for the owner.

### 16 December, afternoon: the parlays at the books' prices, SGPX pairs cut, each bet once, the whole band said

The record prices each game parlay and SGPX ticket three ways beside our take price: at its legs' own book quotes
multiplied, after the smallest cut a book takes on legs from one game (4% on two, 12% on three or more), and after the
largest (15% and 30%). Neither cut is measured; they are the two ends of what books are said to take. On the record of
16 December (07:56 Eastern time) the 4,489 graded tickets came to +715.5u at our take price, -91.1u at the legs'
quotes, -354.1u after the smallest cut and -866.1u after the largest. The morning's read and the 01g read the owner
is to run both spoke of the smallest end only. None of these changes which tickets post:

* **An SGPX ticket's two legs of one game take that game's cut** (engine/parlayledger.py, 75448e2c). SGPX tickets took
  no cut at all, but the builder allows two legs from one game (sgpx.MAX_PER_GAME), and 69 of the 223 newest SGPX
  tickets in the record held such a pair. Each leg is placed in its game by its club and the ticket's label. On those
  223 tickets the change is -2.4u after the smallest cut and -9.1u after the largest; scaled to the record's 616 graded
  SGPX tickets, about -7u and -27u (an estimate: the record keeps legs only for its newest tickets). So the -354.1u and
  -866.1u above, built before this, are that much too kind on the SGPX.
* **A leg its club cannot place** no longer stands alone (fd7781ab): n legs over g games hold n - g pairs, two legs at
  most a game, so the label's count decides. Every leg of the 223 newest SGPX tickets was placed by its club; older
  tickets were not measured. Where a leg voided it is not known which pair it left, so the smallest cut takes the
  fewest pairs the legs that stood can hold and the largest the most.
* **An SGPX bet riding tickets of different games counts once** in the markets table (2f64f9d4). The table keyed a leg
  by its ticket's label, and an SGPX label names two or more games, so one bet on two tickets was two rows: 93 of the
  480 SGPX market rows in the record repeated a bet (480 rows become 387).
* **The Record's line at the books' prices** (still switched off, `GP_AT_BOOK` in web/js/record.js; b0d74523, 6db87e70)
  says both ends of the band, and how many tickets took their legs' best prices from more than one book: 2,903 of the
  4,489, so no one book offered those tickets at that price. Of the tickets it calls on offer at our take price or
  better, it says how many were on offer only leg by leg (each cell of at_book now counts its own, `mixed`).
* **01g** (`homecheck.py legsatbook`; 04d920ec, d880c86a) says each side after the smallest cut and after the largest,
  and how many of its tickets mixed books. Its bar was registered on 15 December with no cut on the SGPX, and the
  first version of this change cut the SGPX pairs inside it while saying the bar stood as registered (a review caught
  it: on the record's 327 newest tickets the passing tickets' figure moved from +27.7u to +25.3u). The BAR line is now
  worked out exactly as registered; under it, and not the bar, the same test with the SGPX pairs cut, and the same
  after the largest cut.

What a member sees: on the Record page the SGPX card's legs, overall and by market, count each bet once, so its
leg counts drop (in the sample above 480 rows were 387 bets) and its hit rates can move a little. The line at the
books' prices is still off, and no ticket changes. What the owner sees: 01g's lines read both ends, and its last
three lines are the bar as registered and the two said beside it.

Each change has a test that fails on the code before it
(tests/test_the_parlay_record_reads_the_tickets_at_the_books_prices.py,
tests/test_each_league_records_its_game_parlays.py, tests/test_the_record_can_say_the_books_own_prices.py,
tests/test_legs_are_judged_on_the_days_before_their_own.py). Two reviews before the push: one broke the commits
(fuzzed at_book and unique_legs against the old code, 3,000 and 4,000 batches, every difference the intended one), one
ran them on the saved record of 16 December (41 cards with the switch on, 132 sentences, no bad number or sign).

Correction, 16 December 15:00Z. A third review, of the fixes the first two asked for, found one more fault in them and
two places where the words said more than the code did. All three are fixed in the same push, each with a test that
fails on the code before it:

* **Where the label counts an SGPX ticket's pairs, the placed legs' clubs still count** (b918f093). The count alone
  (fd7781ab, above) was right with no void, but with one it widened the band past what the clubs and the label allow:
  on a three-leg ticket over two games with one leg unplaced and one void, the clubs settle which pair stood in 30 of
  the shape's 54 cases, and the count was off at one end in all 30. The pairs are now counted over every placement the
  clubs and the label both allow. Every leg of the 223 newest SGPX tickets was placed by its club, so those figures do
  not move.
* **01g's bar is the registered arithmetic bit for bit** (11d7fc83). "Worked out exactly as registered" was not yet
  true: the arithmetic of 15 December also cut a game's ticket left with one leg standing as two legs, which that
  morning's correction stopped (a lone leg is a single). The BAR line now repeats that cut too; the line beside it
  carries both of 16 December's corrections. On 20,000 random tickets the bar's figure now matches the 15 December
  arithmetic on every one (1,563 differed before).
* **The Record's line says its tickets in the number they count** (ae20f246, still switched off): "that ticket" for
  one, "was on offer" for one, and "all of them" when every ticket on offer was on offer only leg by leg.

### 16 December, evening: the Crypto page opens on the reader's own coins, on TradingView's charts

The owner, with a picture of Coinbase's home screen beside one of this page: the Crypto page should open the way that
app does (the balance, how it moved, a chart of it), with charts like TradingView's that drag back through a coin's
history with the dates along the bottom, "not just one static view". This push does the charts and the top of the
Markets tab, and the coin chart's day and week in candles. A read-only Coinbase link comes next, built switched off,
because it needs the owner to register an app with Coinbase first.

* **Your crypto, at the top of the Markets tab** (web/js/crypto.js cxHomeHTML, cxHomeCoins; ad006361). The balance
  adds the holdings typed into this browser and, for members, the wallets read from the chain: one line per coin of
  the list (a wallet's Bitcoin and a typed-in Bitcoin are one line, and the row says how much is in the wallets), a
  wallet's USDC, USDT and DAI known by their contracts, never by a symbol, the wallets' other tokens kept apart and
  priced by the explorer, the stablecoins as the cash.
  Under the balance: the move over the span picked (24H, 1W, 1M, 1Y, All), the chart, its spans, a line saying what
  the chart is, Crypto and Cash rows that open to their coins, a form to add or change a coin, and a button to the
  wallets on the Watchlist. With nothing held it shows $0.00 and the form. Nothing new leaves the browser; a member's
  saved wallets are now read on the Markets tab too (the server's own limits stand: 12 reads a minute a member, each
  answer kept two minutes; the top asks a wallet that has answered once every quarter of an hour).
* **The chart is today's coins at past prices, and says so** (cxHomeSeries). No exchange's history is read, so a coin
  bought last week is drawn as if it had been held all along: "as if held all along, not what you held then" is
  written under the chart. Hourly for 24H and 1W (the coin files' hourly week, 168 points), daily for 1M and 1Y (two
  years of daily closes), weekly for All (each coin's whole weekly history), from the first moment every coin held
  has a price, ending on the list's prices now, so the line ends on the balance over it. A coin's price at a moment
  is its last close at or before it, carried two steps at most. A stablecoin's short history does not cut the start:
  measured on the live files of 16 December (16:30 UTC), USDC carries 366 days and 53 weeks of closes against
  Bitcoin's 730 and 596, and the first draft of this started a Bitcoin holder's "All" line a year ago for want of
  USDC's closes. A coin whose closes have not come yet leaves the line empty and says it is waiting, rather than draw
  someone else's holdings; a coin new to the list, with no history here yet, counts at today's worth throughout and
  the note names it.
* **TradingView's Lightweight Charts** (cxDrawHome; the library vendored at 5.4.0 in b9f85247, Apache-2.0, loaded on
  first use): the dates along the bottom to drag back through, a pinch or the wheel to zoom, the price on the right; a
  finger drawn up or down the chart still scrolls the page; the balance follows the crosshair with the move from that
  moment to now; the window the reader dragged to survives the page's five-minute redraw. The move beside the balance
  is worked out from the line itself, so the number and the chart under it never disagree. TradingView's logo sits in
  the chart's corner, linked, and the library's NOTICE is in the Markets tab's foot, as its licence asks.

* **Every coin's chart is TradingView's** (web/js/crypto.js cxChartModel, cxDrawLwc; f555a1c5). It opens on the span
  picked, as it did, but holds the whole history: the daily candles go back two years, and ALL opens the weekly
  candles over the coin's whole history (596 weeks for Bitcoin). Drag the chart to go back; drag the dates under it,
  pinch or scroll to zoom; "Latest →" shows once the last candle is off the screen and brings it back. The window the
  reader dragged to survives switching an indicator on or off and the page's redraw. Volume, RSI 14 and MACD 12·26·9
  sit in panes of their own under the price, each named in its corner, and the line between two panes drags. The
  range ahead is two shaded bands (where nine in ten and half of past moves ended) and a dashed middle line, drawn
  forward from the last close; the calls are arrows on their candles; the readout over the chart reads the candle
  under the finger or pointer, as before. The hourly spans (1D, 1W) are candles where Coinbase lists the coin (below)
  and CoinGecko's line elsewhere, in the reader's own time. TradingView's logo sits in the chart's corner and its
  notice in the coin page's foot. Without the library (a blocked script) the
  chart is the plain line it fell back to before.
* **A log scale fits the prices, not a bad candle** (cxChartModel's floor). Measured on the live Bitcoin file of 16
  December: Coinbase's weekly candle of 10 April 2017 has a low of $0.06, and the 20-week Bollinger lower line is under
  zero from 4 December 2017 to 15 January 2018. On log, ALL squeezed nine years of candles into the top fifth of the
  pane, the axis running from a cent to eight million. On log the scale now never goes under a third of the lowest
  close held, and a line's values at or under zero are left out; the wick is still drawn, running off the foot of the
  pane. Measured after: the axis runs from about 30 to 1,000,000.
* **On a phone, ALL holds every week.** At the library's least spacing (half a pixel a candle), a 390-pixel phone showed
  471 of Bitcoin's 596 weeks on ALL; the least spacing is a tenth of a pixel now, so the whole history fits.
* **Compare is TradingView's too** (cxDrawCompare): a line per coin in its slot's colour, a log scale on the weekly
  span, and a line over the chart with the date and each coin's value under the pointer (the last values at rest). It
  sizes itself to its box rather than listening to the window.
* **The day and the week in candles** (crypto_build.py refresh_hourly and engine/sources/coins.py fetch_cb_hourly,
  384fed84; web/js/crypto.js cxHourCandles, cxSeries and cxChartModel, 406ba2d6; the Guide, fea97117). The owner, with
  pictures of the day and week charts beside the month's: "the week and day charts should look how the month charts
  look with the nice candles and not just straight lines". The day and the week were CoinGecko's seven-day line, a
  price an hour with no open, high or low, and the page never invents those. The builder now asks Coinbase for each
  listed coin's hourly candles, one request for the last 300 hours, every half hour, stalest first and the larger coin
  first among equals. Measured on the live files of 16 December, 10 of 18 sampled coins are drawn from Coinbase, about
  140 of the 250: about 23 requests a run, under a budget of 30 and 30 seconds, beside the daily candles' 25. Only a
  coin whose daily candles come from Coinbase is asked, with the same market; an hour whose close is not within 10% of
  the list's price is kept out; a refusal is asked again in a quarter of an hour. The store keeps three weeks of time
  (where every hour trades, enough for the 200-hour average across the whole week), starts afresh for a coin away
  longer than the answer reaches back, and ships nothing once its candles are three hours old. On the page 1D opens on
  the last 24 candles and 1W on the last 168 hours, in the reader's own time, with up to three weeks to drag back
  through. The
  moving averages, Hull, Bollinger, volume, RSI and MACD are worked out over the hours and named so (MA 20H); the
  200-week average, the power law, the range ahead and the read's calls stay on 1M and longer, and the note under the
  chart says which is which and when the candles were fetched. The night the clocks go back, the repeated hour is one
  candle, the first hour's open and the second's close. A coin Coinbase does not list keeps CoinGecko's line there.
* **Fixed before this push:** the balance's leading and the intro's measure take the site's tokens (8be45161;
  tests/test_measure.py failed on ad006361); the Guide's chart help no longer tells the reader to drag a zoom bar that
  went with ECharts (ac96c964; test_the_guide_describes_the_chart_the_reader_has fails on f555a1c5); "Latest →" is a
  tint without a border, as every pill on the site is (238bc71b; the full gate on d2f20f43 failed
  tests/test_no_hard_lines.py on it).
* **Fixed after a review, before this push.** On 16 December one reviewer read the top of the Markets tab and a second
  tried to refute each finding; all fourteen held. Thirteen are fixed, one commit and one test each (two of them share
  a commit), and each test fails on the commit before its fix and passes on Python 3.9:
  * A finger held on a chart kept the crosshair until the next tap, and until then a swipe that started on the chart
    did not scroll the page (measured: a quick swipe moved it 105 pixels, a swipe after a hold 0). Every chart on the
    Crypto page now lets go when the finger lifts (0063ddb8).
  * The hourly lines spread a coin's prices evenly over seven days however many there were, so a coin listed three
    days ago was stretched over the week (its 24H move read 14% for 33%); the top also put its last point in the hour
    to come. Each price now sits in its own hour (4cce4e37).
  * The night the clocks go back, two hours read the same on the reader's clock and the top kept the earlier; the
    later stands now (4c445291).
  * A wallet being read again dropped out of the balance while it was read (measured: $60,000 to $40,000 for a second
    and a half), and one whose read failed or was turned away stayed out until the reader found Try again. A wallet
    keeps its last answer now and is asked again once the server's two minutes have passed; the top is drawn again
    once a round, not after every wallet, and its note says how many wallets could not be counted (6c13e572).
  * A wallet's USDC and USDT counted as Crypto, and the card said "No stablecoins held". USDC, USDT and DAI on
    Ethereum, Base, Arbitrum, Optimism, Polygon and Solana are the list's coins now, known by their contracts (14
    addresses; the EVM ones checked against Uniswap Labs' default token list, version 23.0.0), and count as cash. A
    token that only borrows the name is still priced by the explorer (916c8544).
  * A coin with 100 days of closes read its move over 99 days and called it 1Y. The move says "since" when the line
    starts inside the span, and the note gives the date (63199c40).
  * On a phone the move's line wrapped as the crosshair's label grew, and the chart moved 17 pixels under the finger.
    Below 560 pixels it is two lines high whatever it says (be8e34ef).
  * The note under the chart filled in a moment after a poll had put the scroll back, moving everything under it 52
    pixels. The top is drawn with the last note it showed (ce4822b3).
  * A box the reader emptied in the form was filled in again from the saved holding on the next redraw (1d58fd4d).
  * A coin new to the list, with no coin file yet, emptied the line for every span (d44b0ccb).
  * A coin both typed in and held in a wallet is still added together (a coin on an exchange and in a wallet is a real
    case), but the row, the form's coin list and a note under the amount now say how much the wallets hold (08c86e44).
  * Not changed: the mouse wheel over a chart zooms it rather than scrolling the page, as the library does by default.
    The page scrolls beside the chart, and a finger drawn up or down the chart scrolls the page.
* **Fixed after the coin chart's review, before this push.** On 16 December one reviewer read the coin chart's move to
  TradingView's library and a second tried to refute each finding; all seven held, and all seven are fixed, one commit
  and one test each. Each test fails on the commit before its fix and passes on Python 3.9:
  * The window the chart opened on was kept as if the reader had dragged to it, so a coin opened again after a new
    candle, or the range ahead switched off and on, showed the newest places past the right edge with "Latest →"
    showing. A window that reached the last candle reaches it again now; one dragged back stays where it was
    (db7c7fcb).
  * A dollar coin's axis, its last-price tag and the crosshair's label printed three figures, so USD Coin's day
    (0.999505 to 0.999676) read "1" on every label. They print the decimals of the chart's own step now: 0.9996
    (908148c0; the log-scale test moved to the same rule in bc6c92ad).
  * The night the clocks go back, CoinGecko's hourly line kept the earlier of the two hours that read the same, so a
    day drawn in the hour after the change ended an hour stale. The later one stands, as on the top (38a37513).
  * Nothing on that line read the price at an hour: the readout was empty and the crosshair's label is the price at the
    pointer's height. It has the readout now, the hour on the reader's clock, its price and the move from the hour
    before (b5794dcd).
  * The range ahead's shading folded back short of the chart's edge after a drag (21 to 27 pixels on Bitcoin's month):
    the library places only the bars on screen, and the band's two points past the edges kept a stale place. They are
    placed from the nearest bar on screen now (02c494f2).
  * "Latest →" sat a fixed 64 pixels from the right edge, over the first digits of a small coin's prices, whose scale
    is 80 to 88 pixels wide. It sits left of the scale's measured width now (308f5f22).
  * Pressed from the keyboard, "Latest →" hid itself and the focus fell to the page. It goes to the chart now, which is
    named for a screen reader and shows the site's focus ring (5a260cf8).
* **Found after that review, before this push.** USD Coin's charts, drawn from the live file of 16 December, and the
  full gate on 430a46a3 found five more, each fixed with a test that fails on the code before it:
  * The readout said "Price 1" (and "MA 20 1.000") for a dollar coin, beside an axis reading 1.0000 and 0.9999. On a
    chart that moves by less than a cent the readout reads its prices to the axis's decimals now (0a2f31f0).
  * A dollar coin's hour that fell by a thousandth of a percent read "−0.00%" in red. A move that rounds to nothing
    reads 0.00%, neither up nor down (24d4ebbb).
  * Every other time on the site is printed in the zone picked in Settings, but the hourly charts moved their hours by
    the device's own offset, and the candles' "fetched at" and the top's "since" printed the device's clock. They
    follow the zone picked now, else the device's own (fb0fa81a; the gate failed tests/test_settings.py on it).
  * The hourly candles' cache file had no place in the site's cache rules; it is pruned with the daily candles' now,
    since the builder keeps its own store of every hour (561512b9; the gate failed tests/test_cacheclass.py).
  * A test of the readout's height still looked for the line that left the hourly line's readout empty (b7c311ce).
* **Found by two more reviews of the candles, before this push.** Each is fixed with a test that fails on the code
  before it:
  * A coin's file was rewritten only when its days moved or it was an hour old, and the hours are asked for twice as
    often as the days. Half the hourly answers never reached the page, the day's candles read up to 95 minutes old,
    and a store gone stale stayed on the page up to four hours where three were meant. The file is rewritten when its
    hours change now (7687337c; its test is
    test_each_hourly_answer_reaches_the_file_in_its_own_run_and_a_stale_store_leaves_it_in_its_own).
  * The store kept two weeks, and this entry said that was enough for the 200-hour average across the whole week. It
    was not: the week is the last 168 hours, the average is 200 candles, and where every hour trades the week's
    candles need the 199 before them, 367 hours in all. At two weeks the line began 31 hours into the week, with the
    averages on by default. The store keeps three weeks now (Bitcoin's are 28 to 30 KB of its file), and where every
    hour trades the average spans the week about 67 hours after a coin's first answer. Coinbase sends no candle for an
    hour without a trade, so on a thin market the line can still start inside the week (on the review's synthetic
    stores, past about 40% of hours untraded). The Guide and the chart's note say "up to three weeks" (5759a5bc;
    test_the_hours_kept_draw_the_200_hour_average_across_the_whole_week, which reads the hours as coin_file ships
    them since d24ba548).
  * With three weeks kept, a coin away longer than the answer's 300 hours (off the list, set aside to CoinGecko, or
    refused that long) came back with its old hours beside the new answer and a hole between them: away 360 hours, 443
    candles with a 61-hour hole, drawn side by side, and 67 of the week's 200-hour averages reaching across it. Such a
    store starts afresh now (d4658014; test_a_coin_away_longer_than_the_answer_reaches_starts_afresh_with_no_hole).
  * Two comments said what was no longer so: the store's figures are for a market that trades every hour, and a
    Coinbase coin's file is written two or three times an hour, not once (3068f66b).

Test: tests/test_the_crypto_page_opens_on_the_readers_own_coins.py (17 tests; its browser half draws the chart at a
phone's width, drags it back through time, follows the crosshair, switches span, and measures the move's line at six
widths, from a phone's to a desktop's). It fails on the code before (cxHomeSeries is not defined) and passes on Python
3.9.

Tests for the coin chart and Compare: tests/test_the_coin_chart_is_tradingviews.py (13 tests; its browser half opens a
coin, drags it back, comes back with "Latest →", keeps the window through an indicator, checks the log scale's low
against the $0.06 wick, reads the hourly line under the pointer, holds a finger on the chart with touch, then swipes,
and, on a coin at $0.0000123, checks where "Latest →" sits on a phone and where the focus goes after it) and
tests/test_the_crypto_page_draws_every_report.py (37 tests, rewritten for the chart's model). On the code before
(8be45161) the rewritten tests fail (cxChartModel is not defined) and so does the browser test; with the floor taken
out, the log test and the browser test fail (the scale's low is $0.06). Both files pass on Python 3.9.

Tests for the day and the week: tests/test_the_day_and_week_are_coinbases_hourly_candles.py (7 tests: the hourly
reading, who is asked and when, a refusal and a price that disagrees, the store's three weeks and its staleness, a
coin back from a long absence starting afresh, one build shipping the hours, and each answer reaching the file in its
own run) and tests/test_the_coin_charts_day_and_week_are_drawn_in_candles.py (9 tests: the reader's clock and the
zone picked in Settings, the night the clocks go back, the span's window and the hours' indicators, the 200-hour
average across the week from the hours coin_file ships, the hourly line's last hour and its readout, the note and the
panes, the Guide, and in a browser 1D and 1W as TradingView's candles, dragged back to "Latest →"). Every test fails on
the code before it.
Each rule also fails its test when it alone is taken out: the price check, the staleness, the daily source, the
shipping, the repeated hour, the daily overlays, the window. Both files pass on Python 3.9.

Correction, 17 December 07:15Z. Coinbase answers 350 hours, not 300, to the request the builder makes for a coin's
hourly candles (one that names no range). It was measured on the box the morning the candles went live: Bitcoin's,
Ethereum's and Solana's first answers came back with 350 hours each. 300 is Coinbase's most for a range asked for,
which is how the daily history's pages are asked. Nothing the builder or the page does depends on the figure, and the
store keeps the whole answer, but three statements above gave 300 or a figure worked out from it: "one request for the
last 300 hours" (the latest 350), "about 67 hours after a coin's first answer" (where every hour trades, the 200-hour
average spans the week 17 hours after it: on the morning of the push its line began 17 hours into the week), and "a
coin away longer than the answer's 300 hours" (350). The comments in crypto_build.py and engine/sources/coins.py say
350 now, and a new test holds the whole answer kept and shipped:
test_coinbases_whole_answer_of_350_hours_is_kept_and_shipped, in
tests/test_the_day_and_week_are_coinbases_hourly_candles.py (8 tests). It fails on the code that kept two weeks, and
with the store or the file cut to 300.
