# a_night: a live game night, watched (29/30 December 2026)

- 23:58:31Z recorder started: `recorder.py` (cap 655 requests, stops 07:00Z, 3.2 s between requests, live files each 160 s while
  a game is on, boards/heartbeat/report_watch each 900 s). Recording in `rec/`, one line a request in `rec/index.jsonl`.
  By hand: 1 probe so far.

## Findings as I go (not all are faults yet)
- F1 Live, Pick of the Day panel: "tracked from first pitch to final" on every sport (app.js 7080). startWord() exists.
- F2 Live cards: "Catching up, this strip is a pass or two behind" on 13 of 22 college cards at 00:03Z, many of them at half time with the whole half on the strip (plays_state carried but newest play = card's score). Measure: how many carried strips are really behind.
- replay.py / drive.py / members.py: the night played back to the newest code with made member picks. t1-t3 first pictures.
- F3 Final card of a college blowout (BCU 59 at CIN 94): "Play of the game: Jumpball 1.2" (cbb_401921752 deep file at the final). A jump ball is no play of the game.
- F4 Win chance panel: "CIN 100% now" with 41 s left (99.9 rounded) and still "now" after the final.
- F5 Tracker at the horn: every non-baseball prop says "FINAL, awaiting the overnight settle" with the build's older number, while the final box (deep file, 47 s after the last play) has the answer and the settle clock grades within minutes (launch.py FINAL_KICK_GAP_S 90). Words are out of date; result could be said at once.
- F6 https://qellysbook.com/data/pbp/nba_401910211.json before the tip answers 200 with the whole home page (108,121 bytes of HTML), not 404. See how the page reads it.
- F3b The opening row of every ESPN basketball game (Jumpball / Period Start) has no play before it, so playmoments falls back to a "by kind" 1.2 and beats every real play in a blowout (BCU-CIN top real play 0.4): page card and the phone's Final alert say "Play of the game: Jumpball".
- F7 Phone alerts (engine/pushmine.clutch_line, engine/finals): an unassisted basket has `player` but no `players`: "Jump Shot, Q1, 9:23" with no name, and a fan of that player is not told (_follows reads batter/pitcher/players only). College halves said "Q1"/"Q2".
- F8 College football plays carry no rating (None) in the deep file; look at `big`.
- FIXED: football deep file plays had no wp / rating (0 of 92): Win chance card, play of the game, comeback line, big-moment alerts all missing for NFL and CFB pages. espnplays.football_drives now rates. Test test_a_football_games_page_has_its_win_chance.py, control fails.
- F10 Drive line "3 plays, 27 yards, 0:00" while the drive runs: ESPN's elapsed is a placeholder until it ends.
- NOTE: commit 82364a85 lost its message (only the trailer): it is 'A big-moment alert names the player who did it, and reaches the people who follow him' (engine/pushmine.py + test). No amend allowed; say it in the result.


## Brought up to date 01:02Z, 30 December (UTC)
Commits so far on local/a-night (14): 8f811e32, 82364a85 (message lost: "A big-moment alert names the player who did it, and reaches the people who follow him"),
df9ab8d8, 494e31c3, 11a836f3, 6474b6a9, 09f38c82, 4ee4349e, 38a0a93e (563 bytes gzipped a game, not 650), 9af8a4a7, c1362c31, 1400ebf4, 5dd8c244, 5e78cb22.
- F11 "CBJ Giveaway by Sean Monahan" / "MTL Takeaway by Phillip Danault" on hockey read raw. Moneylines hyphen beside a true minus.
- F12 the second screen prints the raw label ("TV Timeout", "Jump Shot") for basketball and hockey.
- F13 no pick said won or lost at the horn (9af8a4a7). F14 the opening tip was the play of the game (c1362c31). F15 double-doubles have no count on the page between boards.
- F16 Home's Pick of the Day and riding bets stood at the build's score (5dd8c244).
- F17 college football's clock stands still between punts, time-outs and scores: 81 of 107 plays (5e78cb22).
- BING 82 -> 79 at 00:44:55Z: ESPN's own correction (box and plays went with it), not ours.
- check.py: hockey win chance and clock mended. check3.py: finals, lag, clubs, jumps. New play reaches the file after: nba median 68 s, nhl 117, cbb 94, cfb 96
  (from ESPN's own stamp on the play to the generated_at of the first file WE have with it, so up to 180 s of it is our own reading gap).

## Second hand on this job, 01:51Z to 02:05Z (the first one died with the machine at about 01:38Z)
- e56a32fd the pace card, Your action and The members' split keep what they said while they ask again (the detail.js that lay open). Old: 680px card to 0 and back twice in 35 s, tabs jump 851 and 680px. New: 680px in every frame (t27.py). Control fails.
- F12 FIXED 16072070: second screen's last play in the list's own words (basketball, hockey, football). t28.py old and new. Control fails.
- F11 FIXED b1ac2081 (one minus sign: Live tab, Home's live cards, a final's lines, box score) and 70c3cccf ("gives the puck away"). t29.py. Controls fail.
- t.sh runs tests with the repository's network guard in front (bare runs tried a.espncdn.com and api.the-odds-api.com 18 times and were refused; nothing went out).

02:05Z to 02:23Z
- 147 test files that read the page's own files: 145 pass. test_the_game_page_wears_the_team_colours was red because its stand-in page had no
  trueMinus (b1ac2081 writes the box score's cells through it): 9d62aa89, 521cfc60. test_typography was red before this branch (5718582a gave the
  page a second hashchange handler); mended on two other branches (37cf3bf9, 26a406ce), so left alone here.
- Browser halves, one at a time: 43 files, all pass.
- d04bdf8c basketball sentences: every distinct one of the recorded night printed once (words.py: 91 kinds of play, 87 sentences; the commit says 88,
  written before it was counted). Five read wrong: "makes a alley-oop layup", "makes a layup running reverse", "turns it over: out of bounds - step",
  "coach's challenge (stands)", a technical free throw said as any other. 24 test files that read hoopscast.js pass.
- de81ce3c the words of a play-by-play begin at one place (47/55/63px before in the NBA). 32 test files that read detail.css pass; browser half with control.
- Pictures read: t28_new_nba, t28_new_nhl, t30_html, t30_404 (all right), late_nba_open, t31_both.
- late.py is the late games' look: `late.py nba <event> <at> [later...]`.
02:24Z to 02:29Z
- 389cf005 one clock on a hockey page (score 8:29, arena and second screen 8:35 before) and the break's name on the second screen. Found with late.py on the
  recorded Montreal at Columbus. 35 test files, 4 browser halves, 2 controls. Pictures t32_*.png.
- First job closed at 02:23Z: CALENDAR.md has its last line (1 April: 2,502 files, 23,688 tests, 1 red = no models folder here).
- Recorder: want.json holds the three late games' files; start 02:50Z with REC_STOP 04:05Z.
02:29Z to 02:41Z
- 7d4cc102 second screen: 118 to 124 fits from 320px up, the close button in the screen's corner (t33.py, pics/t33_now.png and t33_new.png).
- 40441b8f chat buttons of hockey rows under one another (130 of 134 rows were 8px in; t34.py, t35.py, pics/t35_nhl_cut.png).
- bb8c678f correction of 389cf005: overtime stays P4 in the page's copy, the second screen says OT / 2OT / SO.
- f1f74532 "3 prices pulled since the start" (was "since first pitch" on San Antonio at Memphis, found with late.py at 02:37Z).
- 94e696de "Delay of game (puck over the glass)".
- Recorder running since 02:37:16Z, process 1608, stops itself at 04:05Z; want.json is read again every loop.
- Looked at while being played: SAS@MEM (Q3 6:39) and NJD@UTA (P1 5:06): every line right but the two above. Pages open at pics/late_nba_open.png, late_nhl_open.png.
02:42Z to 03:25Z (written at 03:24Z)
- 1ec7fe94 a hockey page keeps its rink to the end (livescore_build.py), e1c133cd a page left open at the horn gets the last plays and the whole box
  score (detail.js; 140 files naming renderPbpPage read, all pass). Both joined by the coordinator with the 24 before them.
- 4d0e0f47 overtime and shootout by name wherever a clock is said, no clock in a shootout. d4913aff a break said once, a suspended game says where it
  stopped. bc04c292 the strip's test only. app.js: spare 5,138 -> 5,069 -> 5,005 (4d0e0f47's message says 104 bytes: 69 when measured).
- e1626335 the shootout's tries are on the page (nhlrink.py kind "try", rinkcast.js). No raw league file of a shootout is on record here: look at the next one.
- 7ad2ce65 "0 SOG" on every hockey player: ESPN's shots on goal are its column "S" (236 skaters, 7 games; the league agrees in 195 of 195 rows).
- b950a64f a shootout's rows are no goals of the game: "Walk-off, Dominic James, Missed" was the play of the game and would have been an alert.
- 8d08e019 the goal that tied Nashville at Tampa Bay was not among the scoring plays (1 of 40).
- 5e6eeb30 a shootout's card in the play list counts its tries (was "NSH 0, TBL 0").
- 10527ceb a heave that missed is in no count of the shot chart (42/90 over 42/89 on LAC at IND; 42 sides read, 38 agreed before, 41 after, 1 live lag).
- Looked at: Montreal at Columbus at the horn, Nashville at Tampa Bay through overtime and shootout to the final, Los Angeles at Indiana finished,
  Milwaukee at Oklahoma City at the horn (03:23:24Z: every line says "End of 4th Quarter", last play and score right).
- Tools: t37.py, t39.py, t40.py (shootout page with its tries), t41.py (finished shootout page with the mended file), horn2.py.
03:24Z to 03:33Z
- 064b25b8 "End of the 4th quarter" twice at the end of an NBA game: the second row (ESPN's "End Game") is "End of the game"; overtime ends as "End of OT".
- 16948cbd a shootout's try is no goal and no play of the game in a file made before the update (Nashville at Tampa Bay's, kept until about 15:00Z on
  31 December). Read again on a phone: eight scoring plays, play of the game "Steven Stamkos — Goal 9.0", no "Overtime".
- 396d7978 the line score adds up while a game is played ("7" in the 1st and 9 in all, BKN at POR 03:24:45Z). lines.py counts it: 16 of 94 sides with the
  newer scoreboard over the play file (NBA 13 of 44, NHL 2 of 44, college 1 of 6), 5 of 196 in a play file alone.
- 0204e946 "Final 2OT" and "Final SO" on a finished game's page and its bar.
- Second NBA horn, San Antonio at Memphis: Q4 0:33.7 at 03:26:16Z, final at 03:26:46Z; every line right.
- Pages read while played: Brooklyn at Portland (03:24:45Z, Q1 5:59) and Toronto at Anaheim (03:30:20Z, P1 8:56): words, numbers, second screen right but
  for the line score above; no page errors. Pictures pics/late_nba_open.png, pics/late_nhl_open.png.
- Pictures not read before, read now: so_final.png, t41_0.png, horn_nhl_1.png, t37_030058.png (sheet_a.png): right, but for "Final" alone (0204e946).
03:33Z to 03:47Z (the end)
- 06fcd40c + 05aa30be (take the two together): the cards of a game page are one width on a computer and an iPad held upright. The newest play, the win chance,
  the call and the chat stood 86px wider than the score, the arena, the tabs and the plays at 1440px, 406px at 1920px, 48 and 62px on an iPad (820, 834px).
  06fcd40c alone held the arena at 720px when it is opened full, and drew the football field 720px wide where its own rule says 640; the arena's browser test
  caught it, 05aa30be mends both. Controls: the one page's test fails on the old stylesheet (357 to 1077 against 234 to 1200) and on 06fcd40c (field 720).
- Pages read: Brooklyn at Portland on a computer in the light look (scrolled, ordinary pictures: the wash stays with the window, no pale cards; what a
  full-page picture showed was only the way that picture is taken), Toronto at Anaheim at 1440, 1920 and 834px, Milwaukee at Oklahoma City's final at 1440px,
  the break after Brooklyn at Portland's first quarter on a phone (03:39:30Z: "End of 1st Quarter" everywhere, 28 to 29).
- NOT a fault: score 16-20 at 2:36 over a play at 2:11 in pics/light_sheet.png. The replay (replay.py `deep`) cuts a later play file back and lays the older
  recorded scoreboard over it; the site's own file of 03:33:31Z says 2:11, 18-20 for both.
- Tests at the end: 86 test files that read what changed pass; browser halves one at a time on the last code: 15 files, all pass (tb11.out and after).
- Recorder stopped by its id (1608) at 03:45:50Z: 419 requests in all since 23:58Z, 401 answered 200, 18 answered 304. Two came closer than 3 seconds
  (1.8 and 2.8 s, 00:38Z and 00:41Z: single asks made beside the recorder).
- Joined copy (local/join-fast, read at 03:45Z) holds every commit of both folders, 82364a85 with its lost message put back (51de9387).
- Tools: t45.py (a page at any width), t46.py (edges of finished and live pages), t47.py (light look, scrolled).
- 03:47Z: the five browser halves that had run a minute before 05aa30be (hockey page, every game's page, game beside its list, Open Duo, chat) run again on it: 30, 22, 4, 5 and 9 pass.
