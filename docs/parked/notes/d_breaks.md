# Notes: breaks audit, 30 December 2026

Tools (all in S/new/d_breaks): odds_faults.py [ROOT] [fault words] = a made-up odds API, one thing broken at a time; results before any mend in odds_faults_before.txt.
series_fault.py = two games of one series in the feed's list.
## Part 2, the odds feed: what was made to happen (06:43Z to 07:10Z), worst first
D. TOMORROW'S GAME PRICES TONIGHT'S CARD: with two games of the same two clubs in the same park within a day (every baseball series; NBA/NHL two-in-a-row) the later one in the feed's list overwrote tonight's moneyline, spread and total, and both days' player lines were mixed on one man. oddsapi.apply_odds_to_slate + apply_board_lines_to_slate.
B. ONE GAME'S FAILED ASK (403/404/429/500/credits gone half way) raised out of the whole pull: every price in the league off the board on that build (NFL, NBA, WNBA, CBB, NHL, MLB; college football already carries on). Same for the FREE list of games.
C. A PAGE THAT IS NOT PRICES (empty, half, HTML, null) was saved over the last good prices BEFORE it was read, then the build died on JSONDecodeError (not the error the builds catch); one odd row (text price, text line, null list) killed the build AND every free build after it until the next paid pull.
A. PRICE 1, 0, 1.91: shown as the best price of the game's moneyline/spread/total (props already refuse them).
F. An empty list of games ([]) on a night with games to come wipes the board.
- 1 DONE: series rule committed
- 2 DONE: not-prices/atomic write committed
- 3 DONE: Quota.stale committed (cfb age 0 on a 3-day-old copy was the worst)
- 4 DONE: one failed ask committed
- 5 DONE: odd rows/impossible prices left out, committed.
  Left on purpose: a REAL-LOOKING misposted price (+1450 for +145, Over at +1100) tops a game line's card: props have an outlier rule (odds.field_outliers, 3 books), game lines have none. Would change which prices/picks show -> for the main chat.
  Odds table after the mends: S/new/d_breaks/o2.txt (before the row filter), o3.txt.
- 6 DONE: past game page 503 LIVE for NFL/NHL since 2 Dec (gamearchive.day_games one door only; 3 live GETs used, all 503) mended with nflpreseason + nbafives.
  Every other reader of site.api.espn.com goes through fetch_json/fetch_espn_text (both doors) or espnhoops' own doors: checked by list + AST scan in the test.
- NEXT: fetch.py (fetch_json not atomic + OSError on full disk; fetch_text/fetch_csv keep an empty/HTML 200), sources/cfbd.py (_get: 429/500 raise past the copy; writes before parsing), espnmma._get_json (half file -> JSONDecodeError until TTL).
- 7 DONE: fetch.keep_copy (atomic) for fetch_json, cfbd, espnmma, onchain, solrpc.
- NEXT 8: fetch_text keeps an empty/HTML 200/half JSON/header-only CSV over a good copy for the whole TTL (up to 12 h): NFL injuries/rosters/stats, live scoreboards, ESPN summaries. Then a mutation fuzz of each league's parsers (S/new/a_breaks/guards.py lists source calls nothing catches: nba_build 1379 schedule only guarded for DataUnavailable; nhl_build 1063 load_rosters, 1083 nhlstarters none).
- 8 WRITTEN (not committed until the 307 related tests are read): fetch.not_the_file + tests/test_an_empty_page_never_replaces_a_table.py
- INJECTOR (NBA): S/new/a_breaks/nba_run.py (real nba_build.main on a made-up web, 0.3 s) + nba_faults.py; table in nba_1.txt (156 builds). FOUND:
  a) injury board: a 200 with nothing/HTML/half/{}/[]/null/renamed from ESPN's first door throws away the good copy: a man ruled OUT gets picked again (4 picks for 3). fetch_json: first door has no last-copy answer and no not_the_feed check.
  b) schedule: {} or [] or null or one null row, later in the day: empty "unreachable" board over the good one / build dies.
  c) every field renamed: schedule reads "offseason".
  Odd-row fuzz: odd_rows.py + samples.py: 7,651 changes to one row, 421 stop the whole page (types no feed sends mostly; null row, null list, "" score are the likely ones).
- PLAN 9: fetch_json: every door the same: not JSON / not the feed = a failed ask -> next door -> last copy. PLAN 10: decorator "one odd row costs that row" on the main parsers.
- 8 DONE (committed).
- 9 WRITTEN (tests running, rt2.txt): fetch.fetch_json holds every door to the same rule; espnhoops first door read by _has(); tests/test_a_bad_answer_never_puts_an_injured_man_back.py
- NHL injector: S/new/a_breaks/nhl_run.py + nhl_faults.py (table nhl_1.txt, 156 builds). renamed.py nba|nhl (one field renamed everywhere; renamed_nba.txt, renamed_nhl.txt): NBA schedule 5 of 55 names -> "offseason; 0 games" over the good board; NHL 5 of 17 -> "no games today"; injury board 2 of 35 (status, athlete) -> nobody out, a man who is out is picked.
- PLAN 9b: type mismatch (list for dict) refused for every address. PLAN 10: fetch_json(readable=...) for schedule/injuries (rows listed, none read = not the page); nba_build/nhl_build "unreachable" keeps TODAY'S board as cfb_build does. PLAN 11: one odd row costs that row (decorator).
- 9 DONE. CFB injector: cfb_run.py + cfb_faults.py, table cfb_1.txt (234 builds): only "one null row" (dies) and a list on the first read (dies) left; everything else keeps the last or says so.
- 11 WRITTEN (tests running, rt4.txt): fetch.row_by_row on 11 parsers (schedules, live scores, injury board, starters; box scores/rosters/teams list: unreadable = DataUnavailable); cfbdata.schools_only guarded; tests/test_one_odd_row_costs_that_row_never_the_page.py (5 checks, control 5 fail); test_faces_hoops.py pin moved. odd_rows.py: 421 -> 84 stops, all box scores/rosters (that game waits).
- NEXT 12: fetch_json(good=...) so a schedule/injury board whose field NAMES changed is refused before it is kept (reads(parse, keys)): nhldata.fetch_score, espninjuries.fetch_injuries, espnhoops.fetch_scoreboard (doors' _has -> reads), cfbdata.fetch_scoreboard.
- 11 DONE (a981b5c3).
- 12 WRITTEN (tests running, rt5.txt): fetch.reads(parse, keys) + fetch_json(good=): schedule (NBA/WNBA/CBB doors, NHL, CFB) and injury boards: a page that lists rows nobody can read is refused before it is kept; NotTheFeed -> door status "shape" (livecheck _doors says it). tests/test_a_page_whose_names_changed_is_not_an_empty_day.py: 4 checks, 3 fail on old. renamed.py after: schedules 55/55 and 17/17 as good, injury 35/35 both. Odds fields renamed -> no prices, no picks (right).
- NFL injector ready: nfl_run.py (real nflverse files cut to BAL/CIN/WAS/JAX, wk 17, 6 s a build) + nfl_faults.py later|first. Not run yet (wait for rt5).
- Writes scan: S/new/a_breaks/writes.py -> writes.txt (136; those with tmp.* are atomic). PLAN 13: one helper for whole-file writes, used by every in-place save of a store others read.

## 07:50Z 30 Dec
- 12 DONE 721e041d + 8bca0bf7: a page whose fields changed their names is no longer read as an empty day or nobody hurt (411 related test files; the one that failed pinned a line end, mended in 8bca0bf7).
- NFL builds (nfl_faults.py later, 97 builds): 13 not as good: schedule half / columns renamed / last weeks missing (exit 2, last board stays, good copy gone), player stats half / renamed / old, roster half / renamed / old.
- renamed_nfl.txt (36 builds, one nflverse column at a time): 20 changed the picks and said nothing (away_team gone = games against nobody, receiving_yards gone = every receiver caught for 0).
- 13 IN HAND: fetch.has_columns + good= on fetch_text/fetch_csv; the four NFL tables ask for their columns; a CSV cut mid-line is not kept over a whole one. Test tests/test_a_table_that_lost_a_column_is_not_used.py (4, control 3 fail). Related tests running (rt6.txt).
- 13 DONE 483d5c10 (an NFL table without a column it needs, or cut short, is not used; 36 of 36 single-column faults as good, 20 were wrong; 322 related tests).
- 14 DONE 2dd64b94 (two settling passes at once counted each bet's dollars twice in the bankroll, 5 of 5; now 0 of 5; kill -9 mid settle 10 of 10 the same). Drill: new/a_breaks/settle_kill.py.
- 15 IN HAND: engine/wholefile.put + 70 in-place writes converted (59 files), test tests/test_a_store_is_written_whole_or_not_at_all.py (3, control 3 fail: 17 of 17 stores emptied by a full disk before). Related tests on a snapshot: rts.sh whole (rts_whole/done says the result).
- NEXT: nhldata.refresh_rosters keeps yesterday's club when the page has no players; credits gone (new/a_breaks/credits_gone.py is written, not run); fixed ".tmp" names shared by two processes; restart leftovers; database locked; restore drill.
- 15 DONE 5b8da354 (engine/wholefile.put; 69 in-place writes in 58 files; 433 related tests; 17 of 17 stores were emptied by a full disk before).
- 16 DONE b5b846f1 (hockey club page with nobody keeps yesterday's club).
- 17 IN HAND: the owner's phone says when the odds feed fails (4+ asks running, 2+ hours) or an NFL table has not loaded for 36 h (ownerdesk.feeds, owneralerts keys odds-feed and feed-nfl, oddsapi.DOWN_FILE). Test tests/test_the_owner_hears_when_a_feed_stops.py (5; 7 broken versions caught). Related tests: rts.sh alerts -> rts_alerts/done.
- NFL tables' first addresses all answer today (HEAD, 30 Dec). Left: a reader with a copy never tries the second address when the first is gone.
- The heartbeat (launch.py, held) says nothing about these two; the phone alert does.
- 17 DONE 006b8c01 (owner's phone: odds-feed and feed-nfl). NEXT: credits_gone.py (part 2), then part 3 drills (locked journal, two builds, leftovers, clock), then part 4 (restore drill), map line.
- PART 2, CREDITS GONE (drill new/a_breaks/old_prices.py, two_ages.py; both made to happen, 08:05Z):
  (a) NFL: a player's row takes its price's age from the GAME, and the cheap whole-slate game-lines pull overwrites the game's stamp after the player prices are attached. Player prices 9 h old + game lines 12 min old -> every player row (and Most Likely) says "priced 12m ago". False in ordinary running. engine/pipeline.py:1233, oddsapi.py:3076/3608.
  (b) NBA, NHL (nba_build, nhl_build): prop rows carry no price_age_s at all, so no chip, and potd._price_is_stale ("no age = just fetched") lets a Pick of the Day stand on a price 40 h old (made to happen: potd row on the record).
  (c) The written rule (commit 39e49a16; chip's words "we do not recommend it until a fresh pull confirms it") is applied to game lines and to college football's players only: NBA recommends the same 3 props at 0.5, 7 and 40 h (stops at 48 h). Changing that changes which picks post -> behind a switch that is OFF + question for the owner.
  Ordinary day: hoops/hockey pulls 7am, noon, 6pm ET, so ages stay within 6 h; (c) bites only when pulls fail or credits are gone.
- 18 DONE 2f843825 a player's price says its own age (NFL said the game lines' age; the other leagues nothing). 413 + 56 test files pass. boldcheck and potd.STALE_PRICE now see the true age (rules unchanged).
- NEXT: 19 the chip's words ("we do not recommend it until a fresh pull confirms it" is not true for props) in web/js/app.js; 20 switch OFF: the Likely Pick of the Day passes over a price past six hours (rule written 14 Oct in docs/PICK_OF_THE_DAY.md 3l, lost when the owner switched to the likely pick on 16 Dec; shadowbook.likely_pick). Then part 3 drills, part 4, map line.
- 19 DONE d725417c the old-price chip's words in web/js/app.js (true of every row). 16 files pass.
- 20 DONE 8e103c57 switch OFF likelypotd.FRESH_PRICE_ONLY / QB_POTD_FRESH_PRICE: the Pick of the Day waits for a price from the last six hours. OWNER QUESTION. 138 files pass (test_push_alerts fails only in a snapshot: it runs git check-ignore).
- CLOCK (a_breaks/clock.py): a copy or a stamp dated in the future (clock jumped ahead, came back) is "fresh" until that time comes: free feeds (fetch.fetch_text/json), odds feed (oddsapi._request), MLB (mlbstats._get_json), pacer (oddsbudget: sport_last_refresh, retry_after). MENDING as 21.
- 21 DONE 4c65303e a clock that ran ahead and came back (copies, pacer, settle). 194+65 files.
- 22 IN TEST: every league's game says its lines are old (only the NFL's did; hoops, hockey, college, baseball said nothing on lines 30 h old, 0 of 5; their page never warned and lineopen kept them as the close). tests/test_a_games_old_lines_say_so.py, 4 checks. rts_lines running.
- Fixed ".tmp" names: builds run one at a time (_BUILD_LOCK), chores lanes apart; overlap needs two writers inside a millisecond: left as advice (engine/wholefile.put).
- 22 DONE 8a426330 every league's game says its lines are old; old lines never kept as the close. 411 files.
- PART 4 (backup), made to happen (a_breaks/bk_busy.py, bk_bad.py): (a) one line appended to line_history.jsonl while tar packs it -> tar exits 1 -> set -e ends the script: nothing pruned, NOTHING OFFSITE, no note; (b) one small store that cannot be read (crowd.db garbage) -> the same, and every store after it is not copied; the owner's phone hears nothing (last_run.json keeps yesterday's "ok", the local accounts/ledger copies are fresh). MENDING as 23.
- PART 4, missing from both backups: data/shadow.db (the forward tests since 9 Dec), data/models (every fit; docs call a box without it "the blank brain"), data/push/vapid.json (every phone's alerts are tied to it: app.js getSubscription() keeps the old one), data/unsub.key (links in sent emails), data/built/report_archive ("kept for good"). MENDING as 24 with a restore run from the docs' own block.
- 23 DONE ab515d82 one bad store no longer stops the nightly backup before the offsite copy; note says what was missed; alerts backup-missed and backup-cut. 135 files.
- 24 DONE 262b9000 the backup holds data/models, shadow.db, data/push, data/unsub.key, report_archive, ufc_dossiers.json; docs/BACKUPS.md "A whole new box", its lines run by a test. 115 files. For the owner's list (read-only, sizes): du -sh data/models data/built/report_archive data/shadow.db
- DATABASE LOCKED (a_breaks/locked.py, nba+nhl, journal or history held for a whole build): SOUND. The board builds, the log says "journal skipped: database is locked", the next build puts the picks on the record.
- NEXT: a restart in the middle of a build/nightly job (leftovers, half-done states), last week's file, MLB's fetchers, the hockey board's word on an unread injury page, final tables, map line.
- 26 DONE 0f68bfd6 baseball's and the fights' own readers keep the last good page (null, {}, a list, the server's own error with a 200). CORRECTION to its message: 7 of 11 faults kept the good copy before (not 8), the check has 10 faults (not 9).
- Drills 30 Dec 08:40-09:00: kill_build.py (a build killed at 12 moments, nba and nhl: 24 of 24 files whole, next build the same); two_builds.py (two builds of a league at the same moment: the record 0 doubles in 170 pairs; BUT reportkeep_<league>.json torn 6 of 100 nba, 1 of 70 nhl because every writer shares "<name>.tmp"); tmp_names.py (which shared names a build uses: 7 files); bad_models.py (32 builds with every stored file wrong: 13 died, now 0); bad_each.py (one reader at a time: nfl 4 of 40 stopped it, nba/nhl/cfb 0 of 29/21/28).
- 27/28 WRITTEN, tests running (rts_shapes.out): two builds share no half-written file; a stored fit of the wrong shape is no fit. Two commits, files named in each.
