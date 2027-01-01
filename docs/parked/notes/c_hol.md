# c_hol: trying to break the holiday looks (started 2026-12-30 02:22Z, ends 04:00Z)
Worktree S/c_hol, branch local/holidays-check, from 19688f11.
Tools: h.py (movable clock __go(), hidden tab __hide()), nye1.py (18:00 to 2 Jan), nye2.py CASE (awkward moments).
- 02:27 New York 18:00 -> 2 Jan walked: right at every step, all gone on the 2nd.
- BUG 1 (confirmed): first opened at 23:59:12, the welcome sign (9 s) replaces the last minute's sign: nothing counts from 23:59:25 to midnight.
- asleep 23:10 -> 00:20: right (sign, fireworks).
- BUG 2 (confirmed): a computer's tab in the background over midnight: the new year's sign and show are spent on nobody; looked at at 00:20 there is no sign, all day (qb_look is set).
- BUG 3 (confirmed): tab hidden over 23:59:00, looked at at 23:59:30: no countdown until midnight.
- BUG 4 (confirmed): page opened in a background tab: its sign has come and gone before it is looked at.
- BUG 5 (confirmed): storage refused (cookies blocked): no sign, no countdown, and the rest of holidays.js never runs (string never folds, look never taken off).
- BUG 6 (confirmed): server slow to answer billing/status: boot.js's guess is on <html>, wall() reads <body>: the sign lies over the sign-up page.
- two tabs: both right. 31 Dec -> 2 Jan open all along: all gone.
- opened 29 Dec and never left: no look on the 30th until the tab is looked at again (small; app.js bytes; left).
- BUG 7 (confirmed, picture t_desk.png): a computer's first visit: the tour's dark sheet comes over the sign after .9 s, the sign is gone before the tour is.
- At midnight on the sign-up page the sign lay over "Welcome to Qellys Book" (everywhere else the wall gets no sign).
- Holi 2027: some calendars say 22 March, some 23: the look has both days. Lunar 6 Feb, Eid 10 March (9-10), Adha 16 May, Diwali 29 Oct 2027 agree with FAU, TMU, Elon, Union calendars.
PLAN: one rule "nobody can read it now" (hidden tab, wall, open sheet/menu/tour) that the sign waits for; seen is written when it is shown; wear() changes nothing in a hidden tab; storage inside try; sky() failing leaves the rest; wait for the sheet; the clock ticks on the second.
- BUG 8 (picture tag.png): from 23:00 to 23:59 the small clock lies over "Over/Under" in the pinned Picks row and over two leagues' marks: an hour is "covered for long". Plan: hang it at the bar's foot (12 px under the bar, on the string), where nothing is.
- first visit's spare bytes: 3,365.
- the hat after a turn or a fold of the screen: right to within 3 px at every size (fails.py resize). Nothing to mend.
- worker 404: canvas goes, the rest stays (right). No OffscreenCanvas: right.
- BUG 9 (confirmed): sheet 404, or simply later than the script: the canvas is a bare box at the foot of the page (844 px longer), the hat pushes the brand, the sign lies in the page.
- BUG 10 (confirmed): a browser that refuses the worker by throwing: the string, hat and pile are hung and never taken off, no sign, nothing listens.
- 02:45 MENDED 1+3: last minute's count (commit above). Tools: t.sh TEST.. (browser half), ctl.py REV PATHS TESTS browser (control), ci.sh (commit).
- 02:46 MENDED: 2, 4, 6, 7 (the sign waits, 3ce33ce2), 5 and 10 (storage, worker, b9d6cf4f), 9 (the sheet).
- NEXT: 8 (the last hour's clock at the bar's foot), clock ticking on the second, sky awake in the last minute; then cost, forced colours, RTL, 200%, print, all 32 looks, dates.
- 02:52 MENDED: 8 (7dd94d95) and the beat on the second + sky awake in the last minute. mut.sh = control with one line broken.
- 02:58 all 32 seen on a phone dark (pics/g_a_phone_*.png) and 1440 light (g_a_desk_l_*.png); every greeting of 2027 read (say.js). My bench's wear(k) by hand is turned back by the page's own minute (hanukkah, passover slots show kwanzaa: artefact).
- BUG 11: in the light look white pieces vanish: MLK Day's doves (string, crown, sign), Juneteenth's star, white pennants. Plan: a thin grey edge on pale pieces in the light look.
- 2027-04-22: Earth Day leads over the first day of Passover; 2028-05-05 Cinco de Mayo over Eid al-Adha. Plan: the light days last in DAYS.
- 03:11 commits 87857e97 (white pieces seen on the light look), 617cc83a (Passover, Eid lead Earth Day, Cinco), 7942a9b2 (screen reader, Escape, high contrast), e590cb2a (Good Friday, King Day's beads; its message says two brown beads a length of string, the count is ONE).
- Walked LA, Honolulu, London, Sydney (nye1.py 12 / 34): the same right steps as New York; 2 January: nothing left.
- Print: nothing of the look. 200% text: sign on two lines, nothing sideways, the clock 40 px high over two league marks (left). RTL: mirrored right. Desk at 200% zoom: right. Bet it sheet, menu, player sheet: all over the look. Keyboard: shift+tab from the bar lands on the sign, Enter sends it off.
- Cost, phone, CPU slowed 4x: page thread 11.3 ms/s without, 24.1 first six seconds, 24.8 after. Record scrolled for 4 s, phone and desk: 60 frames a second with and without, no gap over 50 ms. No worker left after takeOff.
- 03:19 BUG 12, the worst of them: a86b9295 what falls never took up again after its first rest past ten seconds (typing, another tab, two minutes untouched): holidaysky.js `last = 0` was read as a frame to skip, for ever. Found because the last-minute picture had an empty sky; my own test for the last minute had rested too early to see it.
- BUG 13: fireworks white/cream/pale blue on the light page: deeper colours there.
- 03:25 Whole holiday file, both halves: 20 tests pass, 1 min 49 s. Tests that read every script or sheet (served code, no script in markup, stamp, feels quick, light in squares, words on gold, served what it reads, silent failures, hard lines, blends, design tells; newlook and measure at 03:05): all pass.
- Top bar's buttons open pages, nothing drops from the bar under the string. Bet it, menu, player sheet, Simple page, log-in page looked at with the sign down.
- Left, small: a page opened on 29 December and never left has no look on the 30th until the tab is looked at again (app.js bytes). At 200% text the last hour's clock is 40 px high and lies over a league mark. No OffscreenCanvas (iPhones before iOS 16.4): ten seconds of it, then still.
- app.js untouched: the first visit's bytes are what they were. Nothing pushed. Done 03:27.
