# LOG of the turn-of-the-year audit (key: a_turn)

- 29 Dec 23:58Z started. Worktree S/a_turn, branch local/a-turn, base 43f1f451.
- The moved clock: new/a_turn/clock/shiftclock.so (my own small LD_PRELOAD library, source in clock/src), used through clock/at.sh "<moment>" cmd...
  It moves the wall clock AND file times for Python, SQLite's now, node, date; monotonic time is left alone. Proven by clock/prove.py
  (all of those at 1 Jan, 11 Jan, 31 Dec 23:50, 15 Feb).
- Test runner under the moved clock: clock/runclock.py --when ... --name ... ; results runs/<name>.jsonl, failing output runs/<name>/<file>.txt.
- 00:02Z started the full list at 1 Jan 2027 11:00 ET (runs/jan1.*), 3 at a time, niced.
- FOUND, not about dates: tests/test_cfb_silent_saturday.py and tests/test_cfb_unreadable_feed.py fail on the base commit today
  (34a1a165 moved the words they search for). Mended in the first commit of this branch.
- Commits so far: ae166d47 (two stale college tests), 3446604a (rookies job on 7 Jan), 1be435b8 (practice job), ba7bccb1 (college advanced
  numbers' 30-day cache from 1 Jan), ada528c1 (ESPN fantasy leagues from 1 Jan), + router/runner stale tests.
- DATED TESTS found by the 1 January run: test_a_finished_game_reads_final_on_its_page (year shown in January), test_karma_given_by_hand and
  test_mentions_friends_ladder_and_pins (the founding badge ends 1 Jan 2027; their accounts are made "now").

## 00:26Z (30 Dec)
- jan1 run DONE 2,499 files, 10 bad: 9 mended (7 before, test_the_record_has_windows 8ca19022, test_typography 37cf3bf9: both red today too),
  1 is my runner's (test_a_dial_longer_than_a_run_finishes_over_two: no models folder in the sandbox).
- jan11 run started 00:18Z, 2 at a time.
- f556e77e THE BIG ONE: web/data/witness.json (free) would list every open NFL pick from 1 January. Live file read once: 10.2 MB, 95 picks under 2026-W17.
- e21ff226 smartwall, 472242a4 proptape, d828ab4e record_split (Ask), eda97724 todo + explain_open, then the three year fallbacks.
- Scratch world works: S/new/a_turn/world (fakenet, gen.py truth.json, run.sh, step.py, hist.py), site in S/new/a_turn/site.

## 00:45Z (30 Dec)
- jan11 run DONE 2,499 files, 2 bad: the founding-fan badge test (mended 250f2202) and my runner's own (test_a_dial...). Nothing else is dated at 11 January.
- 2e8113e2 year fallbacks; 866dc064 playoff rounds on the Standings page (LIVE TODAY: 28 bowls under "Semifinals"); c2e0ee02 the pick card's next day.
- Scratch site played 7 Jan -> 16 Feb whole (world/snap/<mm-dd_hh>/data = what was published; drive.log). No build failed.
- GETs of qellysbook.com so far: 4 (witness, standings_cfb, standings_nfl, cfp_race).

01:20Z  NEW COMMITS since the last note
  bcb93e10 after the Super Bowl: "The NFL season is over" instead of "the build has not run"; oddsplan NFL playoffs end 14 Feb
  4847b832 playoff weeks go by their round on parlays, the late-data line, the owner's cards
  3d731141 a playoff report's player lines say "Wild card CIN", not "Wk 19 CIN"
  df65b34e one-game rounds on the Standings bracket show the final score
  (m23) NBA board leaves All-Star sides out (19 and 21 February); (m24) "Who is in" once the regular season is over
READ: week 18 on the scratch site (4, 7, 9, 10, 11 January): boards 16/16/16/16/6 games, 331 picks open on the 9th, 307 settled by the 11th,
  the Record's last night/this week/January right. New Year's Eve pages right.

01:20Z (30 Dec, second note)
  99924469 NBA board leaves the All-Star sides out; db01664e "Who is in" from 11 January; cfe33acc a finished league's empty board says so;
  7f39f0f8 no spring training on the MLB board; f56a3236 oddsplan's NHL and MLB dates; 6a521d2e the Super Bowl's card names SoFi Stadium
  71191d21 FOUND: the "our data isn't all in yet" bar would have stood over every NFL page from 20 January to the season's end
  (the scan's unit ratings hold no playoff game; freshness asked them for one).
  MEASURED, left alone: the carries hold (engine/roletrend) reads week 18's rest as a lost role: 2015-2025, 18 backs whose share fell more
  than 30 points in the last week carried 0.85 of their average in their first playoff game (0.93 for backs with no move): it does no harm.
  The dial test fails in my sandbox at the real date too: my runner's, not the date's.
  Started the full list at 14 March 2027 11:00 ET (runs/mar14.*), 2 at a time.

## 01:49Z (30 Dec), taken over after the 01:38Z restart
- e6790eef all-star games leave the DAY's list (build looks ahead: 8 January goes on to 14 January) and the Live tab's own read. Controls fail.
- mar14 run DONE: 2,502 files, 23,623 tests, 6 bad: 4 dated tests mended in one commit (load_coalesce from 15 Feb, your_activity from 26 Feb,
  statlogs from 1 Mar, no_bets_in_play on 14 Mar); 1 my runner's (test_a_dial...); 1 my half-filled data/cache (moved to cache_aside/).
- Next: CALENDAR.md, then a_night (detail.js, F11, F12, recorder from 02:55Z).

02:07Z CALENDAR.md written (31 December to 1 April, one line a date, 34 lines). Hockey's All-Star weekend read in the code: nhl_build keeps types 2 and 3 only.
       apr1 run (1 April 11:00, whole list) going since 01:50Z, one at a time; its result goes on the calendar's last line.
02:23Z apr1 run DONE (1 April 11:00): 2,502 files, 23,688 tests, 1 bad = the runner's own (no models folder here). CALENDAR.md closed with it.
       College on 6 and 7 January checked in the code: LOOKAHEAD_DAYS 6, so the semifinals of the 14th show from the 8th; status "no games today",
       the page says "No games on the board right now"; the league is not greyed (season_phase "bowls"). The board's engineering note is printed only
       when a feed fails, so no reader sees it on a quiet day.
