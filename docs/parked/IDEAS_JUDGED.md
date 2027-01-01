# The judge: four features to build now (30 December 2026)

Four to build now, in this order: A normal night, How you see it, Who we need now, and The year, honestly. None of them changes a pick, a parlay, a price or what gets posted, and none needs a file another chat holds. The first matters most after the last three nights: the site will say before the games that about 7 in 10 of our parlays lose on a normal night, and in the morning whether last night was one. Only the year card needs your yes: read it once before New Year's Eve, above all the three lines about what we had wrong.

Read with S/briefs/IDEAS_NEW.md, COMMON5.md and BUILD_NEW.md. S = /tmp/claude-0/s/051938033059/scratchpad. The code is S/w_join (branch local/join-fast). Every line number was read again at commit 78ae3f40 and moves when somebody commits, so find the function by its name. Hours are on the scale the inventors used, to compare sizes; they are not a clock.

## Who builds what

- Builder A: item 1, then item 4. The Record page, and one line on Parlays.
- Builder B: item 2, then item 3. Parlays, the game report and the Live tab.
- They can work at the same time. Both add to web/js/bestparlays.js, in different functions: A writes a new function and touches only the last host.innerHTML of renderBestParlays; B is in bpByGameHTML, bpCardHTML and the list of buttons at the end. In bestparlays.css A puts its rule beside .bp-how, B at the end of the file.
- Items 1 and 4 are both in record.js: 1 around recLastDayHTML and the opened day, 4 in new functions at the end of the file and one line in renderRecord. Items 2 and 3 are both in report.js: 2 after heatWas and in the parlays block, 3 after livePanel.
- Together about 16 hours. Spare, if one of them is early: No shared names (2.5 hours, Parlays' All tab).

## Rules that bind all four

- No held file and none of the main chat's (gameparlays, gamereport, sgpx, scriptodds, saferlines, gamescript, nba/wider): read them, do not change them. app.js, boot.js, index.html, styles.css and visuals.js have no room: nothing goes into the first visit.
- No new served file. engine/nightrange.py is read by the server only.
- No pick, parlay, price or order of posting changes. Nothing new is kept about a member on the server.
- A visitor sees the lock card they see today, never a member's number. The Record stays free.
- Plain words, no em dashes, they and them, counts as '46 in 100' or a percent, money as units. Never 'due', never 'bet more'.
- 320, 390, 669 and a computer, dark and light, targets of 40 px or more, no sideways scroll, no jump. The picture of a losing night first.
- The repository is public: no real names of people behind the site, no address, no code.

## 1. A normal night

**Before the games, how many of tonight's parlays land on a normal night. In the morning, whether last night was one, and which picks sank it or carried it.** Score 9.4. About 5.5 hours.

**Why.** Three of the four inventors came to it on their own. The last three nights lost 72, 54 and 56 units, and nowhere does the site say beforehand that about 7 in 10 of our parlays lose on a normal night. Said before the games it is honest, and in the morning it answers the first thing a member asks: was that just a bad night, or is something wrong? It gives them a line to repeat: they said 29 to 62 would land.

**The owner.** None to build it. Show the owner the sentences once before the push, because the site will now say plainly that most parlays lose on a normal night.

**Files.** engine/nightrange.py (new), engine/parlayledger.py, engine/ledger.py, engine/askbot.py, web/js/record.js, web/css/record.css, web/js/bestparlays.js, web/css/bestparlays.css, tests/test_a_normal_night_is_said_before_and_after.py (new). Held files: none.

**Plan.**

THE SUM (arithmetic, no simulation). For one night's parlays: c = our chance of the whole parlay (modeled_joint in the journal, t.joint on the board); p = our chance of each leg (parlay_legs.p_final, legs[].p; where one is missing, c to the power 1/number of legs). said = the sum of c. spread squared = the sum of c(1-c), plus, for every pair of parlays that share one or more of the same bets (player, market, side, line), 2 x (both - c1 x c2), where both = min(c1 x c2 / the product of the shared bets' p, c1, c2). low and high = said minus and plus 1.2816 x 1.2 x spread, rounded, held between 0 and the count. The 1.2 is measured: over 42 nights of 20 parlays or more (16 November to 28 December) the plain spread held 32 nights, with 1.2 it holds 35 (20 of 22 up to 8 December, 15 of 20 after; 3 below, 4 above), and 74 of 87 single-league nights. It was chosen on these same nights, so the page prints its own running count. Copy from, and check against, S/new/ideas/judge/range.py and halves.py (they read S/rr/results.db; all 43 nights took 0.02 seconds).

STEPS
1. engine/nightrange.py, new, read only by the server (so no shrink.py, Caddyfile or sw.js entry). span(tickets) takes [(c, [(bet key, p), ...])] and returns {n, said, lo, hi}; under MIN_FOR_RANGE = 20 parlays only n and said. Find the pairs through a map of bet to parlays, never by trying all pairs.
2. engine/parlayledger.py ticket_calendar (1034): add an argument nights=None. Handed a dict, it gathers each scope's and day's tickets in the loop it already runs (so the slow read, _graded_tickets at 973, still runs once), reads the legs in one SELECT (parlay_id, player, market, side, line, p_final), and fills nights[scope][day] with span(...) plus w (landed), long (the smallest c that landed; the year card uses it) and open (parlays of that day not graded yet: status 'open', the same sources and AT_START, by ticket_day). What it returns does not change.
3. engine/ledger.py report_calendar (13358): pass nights={}, and after d["parts"] is set put d["night"] = nights[scope][day] where there is one. Its own key, never inside parts, because that loop adds up everything in parts. In a try of its own: a failure costs the sentence, never the calendar. report_calendar goes only to the Record page, so the first visit gets no byte of it.
4. web/js/record.js: recNightWords(p), recNightHeld(days), recNightStrip(days), above recLastDayHTML (5551). recLastDayHTML prints the sentence and the picture under its tiles for the report book's day, only when that day is over. recCalDayOpen (915) prints the sentence under recCalPartsHTML(p.parts) for the report book. recCalDayBodyHTML (970), on a day with 6 parlays or more, gets 'What sank it' and 'What carried it' after 'Best hits', worked out in the page from tickets[]: a bet = league, player, market, side, line; in a lost parlay each missed leg counts once, and 'the only miss on' counts the parlays it lost by itself; three rows each, most 'only miss' first, then most parlays; carried = the legs of the parlays that landed. When fewer landed than we said, sank comes first; else carried does. Faces and pick words as settledTicketHTML draws them; how it ended is in leg.actual. A college player is never named on the sank side: the team and the bet are.
5. THE PICTURE: the last 14 finished nights of 20 parlays or more, a column each: a soft band from low to high, a thin line at what we said, a dot at what landed, all as a share of that night's parlays, so a night of 40 and one of 400 read alike. The dot is red under the band, green over it, the text colour inside. 72 px tall, the first and last date under it, one spoken label, nothing to tap. That is 18 px a column at 320.
6. web/js/bestparlays.js: bpNightHTML(d), one line above the tabs, added in the last host.innerHTML of renderBestParlays (740). It counts every parlay this board has posted for its next day with games: game_parlays.games[] twos, threes and scorers (posted_at set, by the game's date) and sgpx.slots[] props, props2, tds and tds2 (posted_at set). Games already started count too, so it says 'posted'. The same sum in JavaScript, held to the Python one by a test. Under 5 parlays, nothing. A visitor's board returns at 648, before it.
7. engine/askbot.py SITE_GUIDE (379): one sentence, so Ask can say whether last night was a normal one.

STATES. Nothing yet (no night field, a league with no graded parlay): nothing is drawn. Before the games: the Parlays line. During them: the Record's 'Today so far' has no range, because a lost parlay is graded before one that is still alive, and a half-done night would read worse than it is. The morning: the sentence; while more than 1 in 20 of the night is ungraded it says how many are left and keeps the verdict back. Bad night: the same place and size as a good one, its units beside it in red as now.
LIMITS. It changes no pick, parlay or price. Never 'due', never 'bounce back'. Past nights are free on the Record; tonight's line is for members, behind the Parlays page's own lock.

**The words on the page.**

Parlays, above the tabs: 'We have posted 99 NHL parlays for tonight. On a normal night 16 to 42 of them land. Most lose, on good nights too.' Under 20 parlays: 'We have posted 11 NFL parlays for today. On a normal day about 3 of them land.'
Record, under Last night's tiles. A bad night: '25 of 160 parlays landed. We had said about 46, and a normal night lands 29 to 62. Fewer than a normal night.' A normal one: '103 of 362 parlays landed. We had said about 110, and a normal night lands 84 to 137. A normal night.' A good one: '111 of 254 parlays landed. We had said about 77, and a normal night lands 57 to 97. More than a normal night. Do not expect it tonight.' Not finished: '12 are still to be graded.'
Under the picture: 'The band is a normal night by the chances we posted before the games: 8 nights in 10 should land inside it. It has held on 35 of 42: 3 were worse, 4 were better.'
In the day: 'What sank it'. 'Jonathan Marchessault under 0.5 assists. On 12 parlays, the only miss on 5. Had 1.' 'What carried it'. 'Bo Nix over 174.5 passing yards. On 10 parlays, 9 landed.' A college player: 'Hawaii, a player to score a touchdown. On 5 parlays, the only miss on 2.' Under both: 'One night says nothing about the next.'

**Tests.** New: tests/test_a_normal_night_is_said_before_and_after.py, standard library, a plain script. (1) span() by hand: parlays that share nothing give the plain spread; twelve parlays on one player give a clearly wider one; under 20 there is no range; a missing p does not break it. (2) A small journal of 25 parlays: each day's night has n and w equal to its parts', and the day's n, w, l, day_u and parts are exactly as before. (3) record.js through node: 28 December's numbers print 'Fewer than a normal night.', 13 December's 'More than', 'Today so far' prints no range, a night with 8% ungraded keeps the verdict back. (4) The JavaScript and the Python sum agree on 60 made-up parlays. (5) What sank it on made-up parlays: right counts, right order, no college name. (6) A visitor's Parlays page holds no number. Controls that must fail: the sum without shared bets (1), night put inside parts (2), the page as it was (3), a sort by parlays instead of by 'only miss' (5). Run beside it: test_report_picks_have_a_calendar, test_the_report_calendar_carries_its_parlays, test_the_record_opens_on_the_last_day, test_profit_calendar, test_the_record_calendar_shows_big_days, test_the_parlays_page_lists_every_games_tickets_by_game, test_the_best_parlays_are_ranked_on_their_own_page, test_ask_knows_zeno_and_the_site. Pictures: 28 December first, then 13 December; 320, 390, 669 and a computer, dark and light.

**What was checked.** Read parlayledger.ticket_calendar and _graded_tickets, ledger.report_calendar, record.js recLastDayHTML, recCalDayOpen and recCalDayBodyHTML, bestparlays.js renderBestParlays, and server.py _record_day (it only passes tickets on, so it need not change). Searched the code for a normal, usual or expected night, 'should land', carried and sank: nothing of the kind. Measured on the 6,910 graded parlays in S/rr/results.db: 2,176 landed, our chances said 2,094, the range held on 35 of 42 nights. The live record file of 29 December has each day's parts for all five leagues with parlays, and the journal keeps every leg's own chance. On 28 December five picks that missed were on 45 of the 135 lost parlays.

## 2. How you see it

**Tap how you think a game goes, and its parlays line up by how well they fit, each with two numbers side by side: as posted, and if you are right.** Score 9.0. About 4 hours.

**Why.** Two inventors came to it on their own. Every member has an opinion on the game, and today the site never asks for it: the parlays stand in one order for everybody. The numbers are already in the page, measured on ten seasons. It is the one to hand to a friend: tap 'High-scoring' and a parlay goes from 45% to 63%.

**The owner.** None. Nothing we posted changes, and nothing moves until the reader taps.

**Files.** web/js/report.js, web/css/report.css, web/js/bestparlays.js, web/css/bestparlays.css, tests/test_how_you_see_it_sorts_a_games_parlays.py (new). Held files: none.

**Plan.**

DATA, all in a member's page already. The board's game has kinds = {sub, often, fav, dog, cuts, low, high, words} (engine/scriptodds.stamp; a visitor never gets it, engine/gate.py 447). Each report parlay has t.kinds = {p: its chance in each kind of game, fav} (scriptodds.attach). In the game's own report each parlay item has kinds and kinds_fav (gameparlays.py 3891), and the grid's block has the same head (heat: sub, often, fav, dog, cuts, low, high). Columns: the favorite's biggest win first, to the underdog's biggest win last (m of them, k = m/2 = cuts.length), then low-scoring (m) and high-scoring (m+1). Only read these: scriptodds, gamereport and gameparlays belong to the main chat tonight.

THE FIVE BUTTONS: the favorite clearly (columns 0 to k-2), close (k-1 and k), the underdog clearly (k+1 to m-1), low-scoring (m), high-scoring (m+1). 'Clearly' starts at cuts[k-2]: 8 in football and basketball, 3 in hockey. How often = the sum of often[] over the button's columns. A parlay's chance under a button = the sum of p[i] x often[i], divided by the sum of often[i], over its columns. Where t.kinds.fav is not the game's fav, turn the first m values of p round first (scriptodds.turned, 493).

STEPS
1. web/js/report.js, after heatWas (720): seeButtons(kinds, sport), seeChance(p, fav, kinds, button), seeRowHTML(kinds, sport, pressed). One new Object.assign(window.QBReport, ...) line beside the others at the end (1949 to 1953) hands them out.
2. web/js/bestparlays.js, the By game tab. _bpSee = new Map(): game and date to the pressed button, for this visit only. In bpByGameHTML (582) the row goes after bpSharedHTML(x.rows). With a button pressed, sort the game's rows inside each size (three-leg, two-leg and scorers stay three blocks) by the chance under it, a parlay with a ruled-out player last as now, and set y.r.see = {as, now}. In bpCardHTML (272) print one line after bpPostedHTML when row.see is set. Bind the buttons beside the other chips at the end of renderBestParlays: a tap presses it and draws the page again as the size chips do, keeps the scroll, and puts the focus back on the button; a second tap brings our order back. The slot waits for report.js the way data-bp-shared does.
3. The game's own report, web/js/report.js: the same row once, above the first block of parlays that has two or more measured ones (the parlays part of block(), 1024). Each .gr-parlay carries its numbers in data attributes; one listener moves the cards inside their own .gr-parlays and writes the same line; a second tap restores the posted order. Only before the start (CLOSED is false).
4. Draw the buttons only where some parlay moves 5 points or more under some button; otherwise the one quiet line. A parlay without kinds keeps its place at the end and gets no second number.
5. The honest line comes from S/new/ideas/science_work/m3.py ('all two': 540 games with three or more two-leg parlays; run again at 00:45 UTC, 45.9 against 38.9 on a right call, 42.4 on a wrong one). Put that measurement in the comment beside the sentence. To run it, copy its games.pkl to a folder of your own first: it reads and writes where it stands.

STATES. No spread or total yet: no row. On opening: nothing pressed, our order. Started: the game has left the tab, and its report shows no row. Ruled out: last and red, as now. Bad night: nothing changes; the honest line always stands under the row.
LIMITS. It builds no bet and changes nothing we posted, only the order on this screen while a button is pressed. Not named 'Call it': the karma game has that name. Buttons at least 44 px tall, on two or three lines on a phone, no sideways scroll at 320.

**The words on the page.**

'How do you see this game?'
Buttons, each with its share under it: 'Jaguars by 8 or more', '31 in 100'. 'Decided by 7 or fewer', '52 in 100'. 'Cowboys by 8 or more', '17 in 100'. 'Low-scoring, 47 or fewer', '22 in 100'. 'High-scoring, 68 or more', '23 in 100'. Hockey: 'Decided by 1 or 2', 'Low-scoring, 4 goals or fewer', 'High-scoring, 8 goals or more'.
On each card once one is pressed: '45% as posted. 63% if you are right.'
Under the buttons then: 'A high-scoring game happens about 23 times in 100 here. The parlays below are in that order. Tap it again for ours.'
Always under the row, small: 'On 540 finished games: when the call was right, the two-leg parlay that fit it best landed 46 times in 100 and the one that fit least 39. When the call was wrong it landed 42, the same as any of them.'
Where nothing moves: 'How this game goes changes little for these parlays.'

**Tests.** New: tests/test_how_you_see_it_sorts_a_games_parlays.py, report.js and bestparlays.js through node. (1) Kinds made so that the five answers are known (45 as posted; 37, 51, 38, 26 and 63) come out so, and each button's 'in 100' is the sum of its columns. (2) A favorite that changed since posting turns the winning columns round and leaves low and high alone. (3) On opening no button is pressed and the order is exactly today's. (4) Pressed: the order changes inside each size only, the ruled-out parlay stays last, both numbers stand on each card. Pressed again: today's order. (5) Nothing moves 5 points: the quiet line and no buttons. No kinds: nothing. (6) A visitor's board and a finished game's report show no row. Controls that must fail: a chance read from one column only (1), no turning (2), a sort across sizes (4). Run beside it: test_how_a_pick_holds_up_in_each_kind_of_game, test_the_parlays_page_lists_every_games_tickets_by_game, test_the_best_parlays_are_ranked_on_their_own_page, test_a_tap_on_a_parlay_says_why, test_the_pages_show_a_parlays_safer_version, test_no_two_scripts_share_a_global_name. Pictures: a football game pressed and not pressed, a hockey game, an NBA game with the quiet line; 320, 390, 669 and a computer, dark and light.

**What was checked.** Read scriptodds attach, stamp and turned, gameparlays 3891, report.js heatHTML, kindsHTML, heatWas and the parlays block, bestparlays.js bpRows, bpByGameHTML and bpCardHTML. The report has a grid of the same numbers (How each pick holds up), but nowhere can a reader choose, and no page sorts a game's parlays by it. The field is on the report parlays of the NFL, college football, the NBA, college basketball and the NHL where the bet was measured; SGPX parlays have none. The inventors' counts: some button moves the parlay 5 points or more on 65 of 70 NFL parlays, 58 of 63 hockey ones and only 9 of 72 NBA ones, so most NBA games will show the quiet line. The second number was checked too (S/new/ideas/judge/right.py, 620 finished games, 4,428 parlays, calls that came true): parlays the call lifted by 10 points or more were posted at 36 in 100, said 51 and landed 55 (404 of them); lifted 5 to 10: posted 27, said 34, landed 36; lowered by 10 or more: posted 37, said 21, landed 27. So 'if you are right' is a number the site can print.

## 3. Who we need now

**While the games are on: one list, across every league, of the picks most of our live parlays still need, with what each one still needs.** Score 8.8. About 3.5 hours.

**Why.** On a busy night the Live tab is a long scroll of parlays, one league at a time, and the same player stands on ten of them. On 28 December our 160 parlays came down to 121 bets, and ten of those bets were on 74 of the parlays. This is the list a member keeps open on the sofa and reads out: we need two more assists from Mitchell, ten parlays are on it.

**The owner.** None.

**Files.** web/js/report.js, web/css/report.css, tests/test_who_we_need_now_counts_live_parlays.py (new). Held files: none.

**Plan.**

DATA. The Live tab already reads /api/report_live every 15 seconds (RL_MS, app.js 24965) into _rl.doc, for members, every league in one answer: leagues[].games[] = {away, home, state live, final or upcoming, clock, tickets[]}; each ticket {state alive, won, lost, void or push, left, legs[]}; each leg {player, team, pick, market, side, line, current, need, result, note, start, headshot, game_bet}. The SGPX group is a game with sgpx: true, and its legs carry their own game. No new server work and no new request.

STEPS, all in web/js/report.js after livePanel (1918)
1. needNow(doc, spoiled) walks every ticket of every league. A bet = league, game, player (the team for a game bet), market, side, line. For each bet: n = parlays still alive that need it (its leg has no result yet); last = how many of those need nothing else (left is 1); the leg itself; its game's state and clock. Beside them the bets already in (result won) and missed (result lost), each with how many parlays it was on, and how many parlays are alive, landed and lost in games under way or over. A game saved for later is left out (spoiledG(league, g), app.js 8513). A locked doc gives nothing.
2. needHTML(x): the title, the count line, six rows, 'Show all 43', then two folds of equal size, 'Already in' and 'Missed'. Order: games being played first, then most parlays, then most that need nothing else. A row is liveLegHTML (1717: the face, the pick, 'Has 2 of 3.5', the bar, 'Needs 2 more') with its tags: 'On 10 live parlays', '4 need nothing else', and the game with its clock.
3. needDraw() writes it into #live-report. For a member that place stands empty today: app.js reportLiveDraw (about 25084) puts only a visitor's lock card there and leaves it alone for a member, and the Live tab's Bets button already scrolls to it (29502). Call needDraw() on the first line of livePanel, so the list and the panel under it arrive in the same frame and nothing jumps. Then a timer of its own: every 15 seconds, while the Live tab is open and the page is in view, it reads _rl.doc again and redraws only when the words changed, through whenStill('need-now', ...) (app.js 2776), with the box kept at least as tall as it was. mountLiveTicks(box) after each draw, so the numbers tick. What the reader opened stays open. If doc.locked, return without touching the place.
4. Styles in web/css/report.css beside .grl-tally (442).

STATES. Nothing posted, or no game under way: the place stays empty, as today. Live: the list. Every parlay in play decided: one line. Over: it goes with the last game; the panel's own folds stay until the record has graded them. Bad night: 'have lost' stands in the first line at the same size as 'still alive', and Missed is as easy to open as Already in.
LIMITS. No Bet it button, no live chance, no alert. Counted by our parlays, never by anyone's money. What the member has on it themselves, and the TV channel, are left for later.

**The words on the page.**

'Who we need now'
'5 games being played. 31 of our parlays are still alive, 12 have landed, 94 have lost.'
A row: 'Donovan Mitchell over 3.5 assists'. 'Has 2 of 3.5'. 'Needs 2 more'. 'On 10 live parlays'. '4 need nothing else'. Then the game and its clock. An under says 'Can give up 1 more' or 'Holding: none yet' (the engine's own words, reportlive.need_words).
'Show all 43', 'Show the top six'
'Already in: 22 picks' and 'Missed: 31 picks'; in both folds each row ends 'On 12 parlays'.
All decided: '12 landed, 48 lost. Nothing left to need tonight.'
Under it, small: 'Counted by our parlays, not by your money. A game you saved for later is left out.'

**Tests.** New: tests/test_who_we_need_now_counts_live_parlays.py, report.js through node with a made-up answer of two leagues and an SGPX group. (1) One bet on three live parlays and one lost one: 'On 3 live parlays'. (2) 'need nothing else' counts only parlays with one leg left. (3) The same player's other number is another row. (4) An SGPX leg is counted with the same bet on its game's own parlays. (5) A saved game's bets are nowhere in it. (6) Locked, nothing posted, or only games to come: nothing is drawn, and a lock card already there is left alone. (7) All decided: the one line. (8) Names are escaped, and 200 parlays take under 50 ms. Controls that must fail: counting lost parlays too (1), grouping by player only (3), no saved-game check (5). Run beside it: test_the_live_tab_draws_every_report_bet_by_game, test_the_live_tabs_parlays_show_at_once, test_the_live_tab_goes_straight_to_our_bets, test_a_reports_parlays_are_followed_live. Pictures: a night with most parlays lost first, then an early one; 320, 390, 669 and a computer, dark and light; and one redraw while scrolled down, to show that nothing jumps.

**What was checked.** Read engine/reportlive.py (need_words, standing, the legs, game_tickets, sgpx_tickets), report.js from liveLegHTML to liveGame, and app.js renderLivePicks and reportLiveDraw. The tab draws one league at a time, a card a game, every leg inside its own parlay; nothing on it puts one pick that is on ten parlays in one row. The live answer at 00:05 UTC on 30 December counted 201 parlays and 123 picks in 23 games. Real nights from S/rr/results.db: 28 December 160 parlays on 121 bets, the top ten on 74; 21 December 157 on 158, the top ten on 56; 27 December 362 on 255, the top ten on 93.

## 4. The year, honestly

**One card on New Year's Eve with what the site did in 2026, the worst night as large as the best, and one picture to share.** Score 8.5. About 3 hours.

**Why.** It has one right day, and it is the only thing here that people who are not members will see. Nobody expects a betting site to open its year on '31 of 180 landed' and to list what it had wrong, and that is why people will pass it on. It joins the main chat's idea with one inventor's '2026, the whole book'.

**The owner.** Yes, before it shows. It is built switched off (REC_YEAR_ON = false) and turned on once the owner has seen the picture of it: the three lines under 'What we had wrong', and the choice to count the parlays that landed instead of printing their units (up 665 units at the price we say to take, down 563 at the legs' own prices multiplied).

**Files.** web/js/record.js, web/css/record.css, tests/test_the_year_is_told_with_its_losses.py (new). Held files: none.

**Plan.**

Needs item 1 (night.said, night.long), so the same builder does it, after item 1. It must be pushed by the morning of 31 December; if it is not ready, leave it out.

DATA, all in record.json, which the Record page already reads: report_calendar.all.days[].parts (parlays and sgpx: n, w) and .night (said, long); each league's own days in report_calendar[league]; curve[] for Edge bets (n, w, l, day_u, staked, be_sum and be_n a day); likely_calendar.all.days[] for Most Likely (n, w, l, day_u) with pooled.likely.breakeven for what its prices needed; potd (wins, losses, breakeven, net_units). Add up only days up to 2026-12-31, so January never leaks in. Pick of the Day has no days in the file, so its line says 'to date'.

STEPS, web/js/record.js, new functions after recCalendarsHTML (the end of the file), named recYear...
1. recYearSums(d): parlays graded, landed and said; the worst and the best night = the largest gap under and over what we had said, among nights of 20 or more; the longest run of nights under it and over it; each league's graded, landed and said; the longest shot that landed (the smallest night.long and its day); the three pick lines.
2. recYearHTML(d, now): one card, drawn in renderRecord right after recLastDayHTML (one new line at 4416), only while REC_YEAR_ON is true (it is committed false, so a push before the owner's yes shows nothing), only on All bets, from 31 December to 10 January by etToday(). After that the same card stands closed, as a fold at the foot of the page. The worst night first, the same size as the best. No parlay units anywhere, and the sentence that says why.
3. YEAR_WRONG: three fixed, dated lines. Check each against docs/CHATS.md before the push (28 December 22:06 UTC; 29 December, 'Beat the close' and 'touchdowns follow the game's total').
4. 'Your own 2026': from mbLoad() (app.js 17364) on this phone: bets dated 2026 with a result; won, lost, and mbProfit added up in mbMoney. Drawn only when there is one. Nothing is sent, and it is never in the picture.
5. recYearCanvas(sums): 1200 x 630 with app.js cardStage, cardSerif, cardFont and cardFooter, the way karma.js krMonthCanvas does it, handed to exportCard. Two halves of the same size, the worst night on the left.
6. 'See that day' opens the day on the calendar the way the last day's tiles do (data-rc-last).

STATES. Switched off, or before 31 December: nothing. No report_calendar: nothing. No night.said yet: the counts alone. 31 December's own games: 'to December 30' until they are graded, then to the 31st. Another bad night before then: it takes the worst place by itself.
LIMITS. No promise for 2027, no price, no code, nothing to buy inside the card. It says only what the Record page can show.

**The words on the page.**

'2026, honestly'. 'August 6 to December 28. The bad nights are as large as the good ones.'
'Worst night: Monday, December 14. 31 of 180 parlays landed. We had said about 59.' 'Best night: Sunday, December 13. 114 of 261 parlays landed. We had said about 79.'
'2,210 of 7,162 parlays landed. The chances we posted said about 2,125.'
'In a row: 4 nights under what we said, December 25 to 28. 9 nights over it, November 26 to December 4.'
'Edge bets: 58.8% won, their prices needed 58.7%. Up 75.9 units on 3,710 bet.' 'Most Likely: 61.9% won, their prices needed 63.2%. Down 49.1 units.' 'Pick of the Day, to date: 52.5% won, their prices needed 57.5%. Down 9.6 units.'
'Best league for our parlays: college football, 264 of 935 landed, we had said about 236. Worst: college basketball, 77 of 272, we had said about 83.'
'The longest shot that landed: 3 in 100 by our own chance, November 29.' 'See that day'
'What we had wrong'. 'We gave NFL teams 100% before they had clinched. Seattle read 100% when it was 94%. Fixed December 28.' 'We said most of our Most Likely picks had beaten the closing line. We counted easier numbers as if the line had moved; it had gone our way 4,667 times and against us 3,214. Fixed December 29.' 'We gave low-scoring NFL teams too many touchdowns. One expected to score 15 now gets about 15% fewer. Fixed December 29.'
'Why no units for parlays: what a parlay pays depends on your book, and many pay less than the price we say to take. So this counts the ones that landed.'
'Your own 2026'. 'From My Bets on this phone: 41 won, 58 lost. Down $112.' 'Only you see this. It is not in the picture.'
'Share the picture'
(The numbers are from the record file of 29 December. The page works them out itself.)

**Tests.** New: tests/test_the_year_is_told_with_its_losses.py, record.js through node. (1) Nothing while REC_YEAR_ON is false; switched on in the test: nothing on 30 December, the card from 31 December to 10 January, the fold after that, by Eastern days. (2) January's days change no number. (3) The worst night first, both tiles with the same class, and the right nights picked from made-up days. (4) No units beside any parlay count, and the sentence that says why is there. (5) The runs of nights and the best and worst league are right on made-up days. (6) Your own 2026 only with a settled 2026 bet, and its numbers never reach the picture's function. (7) No report_calendar, or an old file without night: no crash and no invented number. Controls that must fail: the best night first (3), sums without the date stop (2), the page as it was (1). Run beside it: test_the_record_opens_on_the_last_day, test_profit_calendar, test_report_picks_have_a_calendar, test_no_two_scripts_share_a_global_name. Pictures: the card at 320, 390, 669 and on a computer, dark and light, and the shared picture itself.

**What was checked.** Read the live record file of 29 December (19:03 UTC): every field named here is in it, and the sums give the numbers in the words. Read record.js renderRecord, recLastDayHTML and recPageCurve (so Most Likely is counted as the page's own tile counts it), app.js exportCard and the card drawing, karma.js krMonthCanvas, My Bets' mbLoad and mbProfit. Searched for a year page, a year in review and a wrapped: only Karma's 'Your month' and My Bets' own month exist, and neither is about the site's record. The runs of nights and the longest shot come from S/rr/results.db.

## Later

- **What has to happen.** First in line. The few things a whole game's parlays need, with a dot for each parlay, is worth having, but it stands in the very place How you see it takes tonight, and its one-line version (the pick most of a game's parlays share) has been there since 29 December.
- **New since you read it.** Second in line. 8 of 9 NBA games moved after a member could have read the report. It needs a new served file and a note on the phone for each report read, so build it when nobody else is in report.js.
- **No shared names.** The spare, 2.5 hours, if a builder finishes early: one switch on Parlays' All tab. The top three two-leg parlays share a player on 85 of 115 league nights.
- **Theirs, then ours.** Our posted parlay on the same game, beside the slip a member checks. Good and small, but only for the few who upload a slip, and the slip checker never opens our posted parlays today.
- **Got their chances?** 38 football picks are too few to print 'with their usual work 13 of 22 won'. Measure it on the whole season first; in time for the playoffs.
- **The game it's become.** Tested on 240 NFL games only, and it needs engine/scriptodds.py, which the main chat is working in. For the playoffs, 16 January.
- **Last look, with 'Is your book paying enough?'.** On 27 December only 11 of 335 parlays reached our price even with the legs multiplied, so the Bet it sheet would mostly say pass. Its red warning for a ruled-out player is on the card already. Owner: May the Bet it sheet say 'pass' when the book pays less than our price? Most parlays will say it.
- **Hour by hour, with 'When we'll know' and 'Since you last looked'.** One evening timeline, not three features: 9 hours or more, a new served file, and one read on the box for when each doubt is usually answered. What is new already stands on every card.
- **Your short list, with 'I placed it'.** Starred parlays kept on the phone. Good, but the words around placing a bet need the owner's look, and the account's copy lives in a file another chat holds. Owner: A look at the words of 'I placed it' before it is built.
- **Tell me tomorrow, with 'When it lands'.** Both need how long NBA and NHL games really run, measured first; only the NFL is known (184 minutes). Owner: A new choice under Alerts: one message in the morning instead of results at night.
- **'The parlays are in' alert.** The strongest idea left from 28 December, and it cannot start without the owner. Owner: One alert when a game's parlays post, for members who ask for it, and one new clause in the Privacy Policy.
- **Games like this one.** 9 hours, because every sim has to keep its half-time score first.
- **Listen to the report.** The phone's own voice can do it, but it says some names badly. Owner: One listen on the owner's own phone.
- **Sayings, tested.** A good story for a quiet week: 7 hours and a weekly job on the box.
- **My 2026, added up.** A member's full year belongs in My Bets, and account.js is held by another chat. The year card carries their one line on 31 December; the page can come in January.
- **Gift a report.** The best of the four bold ideas for new members, but it opens a paid page to a person without an account. Owner: May a member send one report by link, and the new privacy words for it?
- **Still open from 28 December: Owner's desk (who needs you), Posted before the game with proof, a Bitcoin price alert, Last night's parlays as a post, Pause my plan, An account taken out of TikTok's browser.** Judged on 28 December and nothing has changed since. None beats the four above tonight, and most need a held file or the owner. Owner: Pause my plan, the proof's last step and the Bitcoin alert each need their own yes.

## Dropped

- **Eyes in the building.** Members at the arena reporting the warm-up: the server would keep and show what a member did, and one false tap could move everybody's bets.
- **Rain check, and the bad-night promise.** A free day after a bad night changes the billing and reads like a guarantee. By its own sum it would come about one night in ten.
- **Was that normal?, Tonight's range, Carried us, sank us.** The same idea three times. All of it is in A normal night.
- **How you see it, the second one.** The same idea from two inventors, built once.
- **2026, the whole book.** The same as The year, honestly, which leaves out parlay units because what a parlay pays depends on the book.
- **He's out (28 December).** Built: a parlay with a ruled-out player turns red, loses its Bet it button and goes to the end.
- **Fix the lines on the site that stopped being true (28 December).** Built for the most part, and a turn-of-the-year reader is mending the rest tonight.
- **Which leg lost it (28 December).** Built: a saved slip keeps how each leg ended and the alert names the one that missed (engine/slipwatch.legs_end, web/js/slip.js).
