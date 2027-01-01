# Notes: sums audit, 30 December 2026

Started 06:44Z. Tools here: get.py (paced public GETs, counts in gets.log), serve.py (the tree's web/ on the live files in live/),
look.py HASH name (opens a page, prints its words), rec_dump.py (the Record's words, every tab), sums.py (record.json: every totals block against its parts).
## What I looked at
- 29 December end to end: day API (report 114-65 +0.14u, tickets 109-203 +145.12u; likely 114-58 +0.79u; edge 8-9 -0.62u) = calendars' cells (report cell
  145.33u, list 145.26u: tickets' units are rounded to 2 decimals before they are summed in the list; same to one decimal). Leagues sum to All on every day
  (122 Most Likely days, 45 report days).
- sums.py: 142 totals blocks in record.json, all add up except model_eras v3 (settled 10257, w+l 10256: one push not said; its by_sport leaves out UFC/NHL/CBB).
- Record page's "All bets" tabs read in a browser on the live file (rec/*.txt): headline 7,333-8,635 +892.3u = its four parts; picks 3,406 of 5,329 = its kinds = its places
  = its leagues; parlays+SGPX 2,320 of 7,476 = its leagues; league buttons 27,484 = sum of leagues.
## WRONG, worst first (A..)
A. Record > Profit calendar > Edge bets: a tapped day opens ANOTHER set of bets than its cell counts. Live: 10 Dec cell and head "62 won, 60 lost, -4.4u", the
   list under it 13-12, +2.1u (/api/record/day?date=2026-12-10&book=edge). 108 of 133 days hold another number of bets, 23 the opposite sign (NBA 61 of 65 days).
   Cause: the calendar draws the staked record (engine/stakeplan, since 31 Oct), ledger.settled_on(EDGE_BOOKS) lists every edge pick as placed.
   Way to mend A: the page's own note says "ONE BOOK A CALENDAR: the edge calendar's cells are main+paper"; use pooled.edge_curve for the edge calendar (record.js recCalBooks), falls back to
   src.curve. Then cell = list = "Also tracked > Edge picks" = the week's "Edge picks" line. No server change.
B. Record > Picks > Pick of the Day: "priced near even money" (it has been our likeliest pick since 16 Dec: -187, -195 ...). Check "When nothing clears the bar" too.
C. Record > Picks > More: chance bands printed "75-101%".
D. Why us page (app.js): "The NBA engine maxes at 4 picks a slate" (29 Dec: 17 Edge bets, 97 Most Likely); "No parlay pushing" (every report posts six or more); "Journaled record 4297-3015-0 ... every pick"
   (it is the staked picks; Record says 7,333-8,635 and 18,650 tracked); "Forecast test: beating the close" 0.2472 v 0.2477 (that is the price at the book we bet, the Record calls it the easier test; the
   books' fair price is 0.2482). To check in code.
E. About page: "live prices at ten books", "The board names the book quoting the best number on every pick" (FanDuel/DraftKings only), "sized by a fraction of the Kelly criterion" (price ladder since 31 Oct?). To check.
F. Methodology page: "nothing here re-prices mid-game" (Live tab does?), "This week in the models, Tue, Dec 8 to Mon, Dec 14" on 30 Dec. To check.
G. Sign-up screen, widget: "Last night 11-13, -1.3u" at 06:33Z on the 30th is 28 December's line; no look at the date (account.js, HELD).
H. Sign-up page: Pick of the Day "priced against a sharp book" (account.js, HELD; known from the brief).
I. "Most Likely" is three totals for the NBA: Record's ribbon 7,087 graded, "Most Likely, the record" 6,320, "board by tier" 6,076; Most Likely page 6,320. Is it said why? (to look at)
Pages read (dumps in pub/): features, about, methodology, why, status, paywall, signup, potd, streak, tools, edge, props, likely, reportpicks, bestparlays, longshots, simple, lab, intel. League lines on the pick pages agree
with the Record (Over/Under 453, reports 465, Most Likely 3,199, Edge 1,238, parlays 692, SGPX 249 for the NFL).

MENDED A: c78842c1 edge calendar = its lists (test_a_day_on_the_edge_calendar_lists_what_it_counts.py)
PART 1, one player on every page (a member's NBA board, one.py): pick card, Most Likely, Edge, Report Picks, Tonight, game page, player page print the same chance, price, side, line, book and start time. SOUND.
  Parlay card arithmetic (fair, take price, miss counts, needs) right on the two tickets checked by hand.
J. (small) a ticket's leg row says 69% where the note under it says "68% (ours 72%)" and the pick's card 73%: the page rounds .5 up, Python's round() goes to the even number. gameparlays.py (left alone). To measure how often.
MENDED "last night": 16168f6d (test_last_night_is_last_night_and_says_whose_picks.py)
K. (left) the board's "Last night" strip and the welcome-back line (app.js renderDayCard) are drawn into #daycard-zone, which sits in the Edge page's section, only while the view is "recommended": nobody sees them.
MENDED B: 4af6c682 (test_the_record_says_the_daily_picks_rule_as_it_stands.py)
L. FORECAST TEST, three wrong words and one wrong sum (Why us page; Record > More > Calibration; Record > Verdict):
   "beating the close" / "scored against the closing price": engine/ledger.calibration_report scores our chance against the price AT THE BOOK WE BET, AT THE BET (fair = hit_prob - edge), never the close.
   "closer than the books' fair prices" (Why us) prints 0.2477, which is that same one book's; the field's fair price is 0.2482.
   the field's comparison sets our error over all 2,930 picks beside the field's over the 2,058 that have one: not the same bets.
M. Why us page: "The NBA engine maxes at 4 picks a slate" (4 is a cap per build; the record holds 17 a night at the median, 29 at most, 65 nights); "hard pick caps"; "No parlay pushing"; "Journaled record ... every pick" is the staked picks only.
MENDED L: f8f2b09e forecast test (test_the_forecast_test_names_its_price_and_its_bets.py). AFTER THE NEXT EXPORT: read the verdict's sentence; the sign can turn.
MENDED M: 3dd522bd Why us words (test_why_us_says_what_the_site_does.py). N. HOLD: -115/-105 is 'hold 4.71%' in the Why us calculator, 'Book's hold 4.50%' on Tools, 4.71% in Ask (askbot.odds_calc), and sum-1 in the scanner: one word, two sums. Next: one formula (1 - 1/sum).
MENDED N: 761bdb4d one hold (test_the_hold_is_one_number_everywhere.py)
MENDED (HELD account.js): 5975e898 sign-up page's last night + Pick of the Day
MENDED O: 1dac739b About + How it works (Kelly, best number, ever made, shows you nothing, parlay builder, re-prices mid-game, refit nightly, "This week in the models" 16 days old).
LEFT: web/changelog.json's newest entry is 14 December: the "What's new" list on How it works has nothing of the last 16 days.
MENDED P: 1c693db1 "Edge Board is a watchlist"/"no journal"; 61f023bd UFC stake words.
SOUND: Long Shots 1,304 = leagues = markets, units add (-23.10); parlay classes, take times (75 NFL / 90), 15-minute edit, 2,000 runs, 90 days, grade bar 70, long-shot windows, UFC 88% cap: words = code. About 330 rule sentences in web/js and 95 in engine read.
LEFT: gameparlays.py:4694 note "same-game parlays have lost money on our record so far" (the Record has them up; the note is in the members' data file only, no page prints it).
Q. NAME, two things: "Edge Board" is the list of small edges under the picks on the Edge page (index.html:1126), and "the Edge board" is the staked picks in app.js:9153, 13837-13844, index.html:1380. LEFT for the main chat: name the lower list something else ("Every bet priced better than the book"); the menu's names are the owner's.
CORRECTED: 3fe57687 (my own words of 1dac739b/1c693db1 on what the Edge page lists).
MENDED R: 2d7fae6d "picks are up" alert: the board's own day, "Edge picks", game bets counted (test_the_picks_are_up_alert_names_its_day_and_its_picks.py).
LEFT for the emails' audit (emails are off): digest.card_rows reads a board whatever its date (a ten-day-old board makes "Today's card: 1 Edge pick (NBA)") and leaves staked game bets out; pushalerts.due has both.
LEFT (small, Alerts page live feed, baseball only today): "The card is up - N picks across M games" counts every game of the slate (moments.py:159), not the games the picks are in.
MENDED S: 6cd9b892 model versions' leagues + reports' calendar rounded once; THE LASTING CHECKER engine/recordcheck.adds_up (nightly; python3 -m engine.recordcheck --file record.json) (test_the_record_adds_up.py). Until the next export the live file gives 4 model_eras lines.
MENDED T: d7eb5c06 share picture says pick / not a pick (test_a_shared_picture_says_whether_it_is_a_pick.py).
CHECKED: units = stake x price on all 108,282 settled bets of S/rr/receipts.csv: right on every one but the prediction-market book (544 wins paid without the exchange's fee).
MENDED U: ca267a33 prediction-market wins pay the listed odds (test in test_exchange_edges_are_net_of_fees.py). LEFT: the 544 already settled keep the higher units (game winners +8.75u v +0.26u; weather -183.05u v -188.28u): one labelled correction on the box, or leave and say so.
SOUND (S/rr/results.db): 6,910 graded tickets: each result = its legs' on every one; pay = take price - 1, or the price without the void leg (42); 16,563 legs: grade = the box score's number against the line, all; 24,977 picks: break-even = price, all.
MENDED V: 57272f25 Record > More > Calibration, When we bet: CLV in points, the level share (test_leadtime_clv.py).
BROWSER HALVES (bt.log): 32 of 33 files ok; test_no_two_words_share_a_pixel only needs web/data/record.json, which this worktree does not have (run again with the live file).
FINDING W (big, false in our favour): the UFC record counts one fight two or three times. 49 rows = 32 fights (S/rr/results.db, category ufc): Friday, Saturday and Sunday each journal the same pick, because the card's event_date is the first bout still ahead and moves with the clock (ufc_build.select_card). As shown 20-29, +2.45u, +20.4%; each fight once at its first price 11-21, -0.23u, -3.0%. The UFC page says "49 Total fights".
ALSO: the prediction desk's 8,146 settled rows are 4,818 contracts (one row a contract a day, by design in its docstring; never staked): not mended, in the report.
MENDED W1: 65bb52df one fight is one bet from now on (new test_one_fight_is_one_bet.py, 3). Next: say it on the pages (W2), and a sweep for the past 17, switched off (W3).
MENDED W2: 86132a2d the pages say 49 entries are 32 fights, 11-21, -0.23u, -3.0% (picture pics/ufc_both.png).
MENDED W3: 4827383a RETIRE_REPEATED_FIGHTS, OFF: needs the owner's yes.
CHECKED: the same bet on two neighbouring days in the other leagues (same man, line, price, chance and result): the Edge picks none; Most Likely NBA 2 of 1,582, MLB 7 of 1,226 (August-September); parlay legs CFB 7 of 983. Only the UFC does it as a rule.
FOUND (Side books room): "needs 42.4% to break even" beside a 41.0% hit rate that is UP 30.05u (mixed prices, +410 to -300: an average break-even is not what a book needs); two promotion bars for "every sampler" (100+ graded v 200 settled); 42.1% v 42.0% for one break-even.
MENDED X: 16810732 a rate under break-even can be up: the tile says why (7 of 79 blocks; new test_a_rate_under_break_even_can_be_up.py, 3).
MENDED Y: c856fec9 side books: one break-even a row, no 'every sampler' bar (test_stale_verdict.py).
MENDED Z: 9a22714a Model versus market: what 'beat' is a share of (test_clvboard.py).
MENDED AA: 2b589539 what a share of Kelly keeps; how a pick is staked (new test_what_a_share_of_kelly_keeps.py, 2).
MENDED BB: 054c3192 About: what is sold here, as the Terms say (test_about_and_how_it_works_say_todays_rules.py, test_about_page.py).
ONE CLUB ON TWO PAGES (standings_*.json v the race files, live 08:1xZ): NBA 2 of 30 differ (Cup final counted), NFL/NHL/CBB none that is ours (LSU: ESPN's table a game behind).
MENDED CC: 68c208dc NBA race: the Cup final is in nobody's record; nightly check recordcheck.one_record (new test_one_club_has_one_record.py, 2).
FOUND, public pages, next: (1) CFB race > American table opens with 13 Big Sky schools at 0-0 (cfbdata.CONFERENCE_IDS "20"); (2) CBB Standings: DIFF 0 for 218 of 365 and "5.3/4.6" points a game (the conference table's points over all games);
  (3) CFB Standings: 240 teams under one heading, 104 small schools with one game each ranked among them ("fewest points allowed: 1st Montana St"); (4) NFL: a tie is in the record and in neither home nor road (4 clubs); (5) NHL last ten 4-6 v 4-6-0, streak "—" v "L1".
MENDED DD: 0d06471d CFB race: ESPN's group 20 is the Big Sky (test_the_playoff_race.py).
MENDED EE: 501069b7 CFB race: the title game is in every record on the page (test_one_club_has_one_record.py).
MENDED FF: 90ef074b CBB Standings: points, streak, last ten over all games off our own finals (test_college_basketball_joins.py).
MENDED GG: 200a4b6b Standings: home/road with ties and OT losses, hockey's form the same on both pages, columns wide enough (test_one_club_has_one_record.py).
MENDED HH: 4a3200bc CFB Standings: 138 FBS schools in 11 groups off the race file, BUF/AF/UALB one code (test_standings_one_group.py, test_the_playoff_race.py). Still two codes on the TEAM page: /api/team BUF says 2026 '3-1' (games split over BUF and BUFF).
MENDED II: 329c04cc one team page for BUF/AF/UALB; MENDED JJ: d92577f5 cfb rank among the 138, not 242 (test_one_game_under_two_codes_counts_once.py).
MENDED KK: f09f9cd9 WNBA 2026 final bracket: 3 rounds, first playoff day 27 Sept (test_a_playoff_round...). LEFT: the 2027 WNBA season needs its own first day (seasonstage.POSTSEASON_FROM) before September 2027. MLB 2026 and WNBA 2026 final tables: 2,429 and 330 games, W=L, PF=PA, home+away=record for 30+15 clubs: right.
MENDED LL: 7f26706e team page's Season by season = the header's record (NHL OTL, NBA Cup final), says playoffs are in (test_one_club_has_one_record.py). SEA (NFL) and UGA (CFB) pages already agreed.
MENDED MM: ad15b3f4 Simple: leg 69% v own card 73% explained (test_the_simplified_view_feed.py). Simple's 5 picks = Most Likely's (chance, side, line, price, book), its 5 parlays = the Parlays page (legs, prices, joint, take price): right. LEFT: gameparlays.py:2219 and sgpx.py:430 round half to even (68% in the sentence, 69% beside the leg).
MENDED NN: af4babba averages say how many games they are of (NBA report's absent man, hockey form line); 59 test files ok.
NEXT: My Bets' own arithmetic (never audited): mbProfit, imports, summary, by book, months, curve, CLV.
MENDED OO: 0a848326 My Bets import: an evening bet keeps its day (was +1 day, counted twice). engine/booksync._date_of has the same slip but nothing uses that module. NEXT: mbMarket's [+-−] range: any number after a space reads 'spread'.
MENDED PP: 56b67935 mbMarket: a spread needs its sign.
MENDED QQ: 660b9c0f mbLegs/mbMarket: a combined stat is one leg. NEXT (HELD account.js): card and table count legs the same way; paid_odds said; the Live card's 'set the price on My Bets' cannot be done.
MENDED RR (HELD account.js): f36da6f4 My Bets card/table legs + paid at (pics/mybets_phone.png, mybets_desk.png).
MENDED SS: f9741dbc slip that cannot be priced: words. NEXT: Bankroll page, risk view, alerts' stake words, player page numbers.
FOUND (08:55Z): "Career" on a pick's own page (js/detail.js propFormRows) is no career: NFL = this season's games, NBA = the last twenty or so, college = games read, MLB = this season; the player page's Stats "Career" row = only our seasons (live: Jokic "Career 186 games 27.5" , on file from 2024-25? he has played since 2015; Draisaitl 311; Judge 787; Allen 108 since 2021, in the league since 2018). MLB's "Season" tile = last 15 games (statslogs log_limit 15), the real season average stood under "Career". And "How this number was built" prints the recipe's weights, "career 7% · vs this opponent 7%": no build fills vs_opp, so it is never in the number. Repro: python3 snippet in transcript, compute_form(logs, career, None).
Mend in two commits: labels + MLB season; then the blend's real shares.
