# What every Sim Game reads, and what it could read next

Written 2 December 2026, for Ethan's ask the same day: "Make sure we are using as much play and team and sport data as
possible and also look at nfl and all the data we pull and use that as an example as well for other sports. We use
team data and chemistry and route charts and all that ... there gotta be stuff like that we can use for nba and nhl and
CFB and all that".

Every sim is anchored the same way: each side's strength to the market (the moneyline, and the total where the
prediction markets quote it), each priced player to the board's own projection. What differs by sport is what shapes
the game underneath: who gets the ball, from where, against whom.

## What each sim reads today

| Sport | Players | Team | Matchups (the NFL's route charts and who's guarding who) |
| --- | --- | --- | --- |
| NFL (engine/simgame, engine/simgameboard, engine/simroutes) | each man's share of the targets and carries, his yards a catch and a carry, the kicker; the board's projections and touchdown chances | the last games' profile and pass/run lean; weather; injuries, the questionable quarterback played both ways; the league's fouls (rate, mix, pass interference's yards) | the route chart's targets; corners on receivers |
| College football (engine/simgame on college logs) | shares and yards off the college logs; the board's projections | the profile; weather; the conferences' availability reports | none: the college chart names no route, side or depth |
| NBA, college basketball, WNBA (engine/simcourt, engine/simcourtboard) | minutes and when in the game he plays, shot zones and spots and his make rates (nba_shots, cbb_shots), free throws, rebounds, assists, steals, blocks, turnovers a minute, foul trouble; since today, a man the board does not price plays to his own points, rebounds, assists and threes a minute | pace, ball security, offensive glass, effective shooting allowed, back-to-backs (the board's tape) | one number for the defence: the effective shooting it allows, on every shot |
| NHL (engine/simrink, engine/simrinkboard) | ice time, shot attempts by location with expected goals, finishing, power-play units, blocks, hits, penalties | lines and pairs, the goalies (saves above expected), shots for and against, back-to-backs | the goalie; since today, once its held-out reading holds, where each defence lets its opponents shoot from (engine/rinkfit) |

## In our database already, not yet in the sims

No new source is needed for any of these: the tables are filled every night.

1. **Basketball's passer-to-scorer pairs** (`nba_shots.assist`, `cbb_shots.assist`: who set up every make). This is
   the NBA's quarterback-receiver chemistry. Today the engine picks the passer by each man's general assist rate
   among the four on the floor, whoever is shooting. NOT BUILT, AND WHY: the table's pairs are mostly two men's shared
   minutes (a bench guard sets up the bench big because they play together), and the engine already picks from the
   men on the floor, so a tilt read off the table would count the shared minutes twice. It waits for the lineups
   below.
2. **Basketball defence by zone** (`nba_shots` by `opponent`: each defence's shots allowed at the rim, in the paint,
   from mid-range, the corner three and above the break, and the make rates it allows at each). This is the NBA's
   who's guarding who. BUILT BEHIND A HELD-OUT GATE on 2 December (engine/courtfit): see below.
3. **Hockey's passer pairs and defence by location** (`nhl_shots.assist1`, `assist2`, and the opponent column: line
   chemistry, and each defence's attempts allowed by location). The defence map is BUILT BEHIND A HELD-OUT GATE on 2
   December (engine/rinkfit): see below. Passer pairs are not, for basketball's reason: a line's pairs are its shared
   ice time, which the engine's lines already play.
4. **Football's team efficiency** (`team_units`: expected points and success rate by pass and run for each offence
   and each defence, explosive plays, third downs, red-zone touchdowns, short, intermediate and deep targets). It feeds
   the game reports' matchup reads but no sim: the sims set each offence only from the market's implied points.
5. **Basketball's referee crews** (`game_officials`, each final's crew). A crew's foul and free-throw rate could set the
   night's whistle; it needs tonight's assignments, which the league posts on the morning of the game (a new read).

## New sources worth adding

- **College football's advanced team stats** from collegefootballdata.com, on the key we already hold: expected points
  per play by down and field position, havoc, line yards and explosiveness. These are the college sims' answer to the
  NFL's route charts.
- **College football's play-by-play** (collegefootballdata.com's plays, on the same key): its fouls' rate and mix.
  The NFL sims call the league's measured fouls since 3 December; the college sims still call the loop's first
  numbers (0.05 a snap, five kinds), which nobody has measured against a college game.
- **NBA lineups** (five-man units on and off the floor): these need the play-by-play's substitutions, which we do not
  store today.
- **NHL line matchups** (who plays against whom; the home side's last change): from the shift charts we already read
  for the lines.
- **NHL faceoffs by player**: the league's box score carries each skater's faceoff share (engine/sources/nhlrink reads
  it for the live page) but nothing stores it, so the hockey sims split every faceoff evenly (they draw them only for
  the box score shown, after the game is played). Stored a game at a time, each centre would take his own share.

## Done on 2 December

- Every league's sims leave out a man ruled out since they were played (Puka Nacua in the Rams-Chiefs sims), are
  played again first, and the page says so until they are
  (tests/test_sims_never_play_a_man_ruled_out.py).
- Basketball: a man the board does not price plays to his own rates. Six real 2025-26 nights were replayed (969
  player-games, each club as of that morning, the men who did not play left out). Players averaging 20 a game had come
  out 3.1 points under what they scored and reserves 0.9 over. Pulled, every band of scorer sits within 0.6 points,
  points miss by 4.91 rather than 4.99 and assists by 1.40 rather than 1.48. The game shown is now matched on every
  rotation line, not six, so its box score reads like the typical lines.
  (tests/test_basketball_sims_play_each_man_his_own_game.py).

- Every league's tail kinds (the shootout, the low-scoring game, the blowout) show a score a book lists. Their games
  were the middle of the top and bottom tenth, reached by one game in twenty (the NBA's 261 and 197 on a 228.5
  total); now each kind is the outer fifth and its game one a sixth of the games reach (249 and 209), hockey's and
  baseball's words kept (a goal fest is 8 goals or more). The engines' spreads were already the real games'
  (football's totals 13.3 about the line, the closes' 13.2). (tests/test_sim_games_shown_are_bettable.py)

- Basketball's defence by zone, built behind a held-out gate (engine/courtfit). Each defence's makes allowed in each
  zone over what its shooters' own rates expected, and its tries allowed in each zone over what their own mixes
  expected, are measured on the box's shot tables every Thursday (the inventions job): each try predicted off the
  days before its own only, the older season picking the strength and the newest judging it. A reading that holds in
  a league (z of 2 or more) is played on its opponents' shooters in that league's Sim Games; until then nothing
  changes. Each sim pass says on the heartbeat which readings it played under (`zones`). On made-up seasons where
  defences really differ by zone both readings hold (z 5.0 and 10.7); where they do not, neither does.
  (tests/test_basketball_defence_by_zone.py)

- Hockey's defence map, built behind a held-out gate (engine/rinkfit). Each defence's unblocked attempts allowed in
  each of the site's bands (the crease, the slot, the high slot and circles, the point) over what its shooters' own
  spots expected, measured on the box's shot table every Thursday the same way: each attempt predicted off the days
  before its own only, the older season picking the strength and the newest judging it. Once it holds, a hockey Sim
  Game draws each shooter's own spots as often as the defence in front of him allows, and the goals stay at the
  market's. Not measured, on purpose: how well a defence stops what it allows, which is mostly its goalie, already
  played by his saves above expected. On made-up seasons with no effect it fails (z -3.2); with an 8% tilt it holds
  (z 4.8). The NHL pass says on the heartbeat (`zones`) what it played under. (tests/test_hockey_defence_map.py)

## Done on 3 December

- The NFL sims call the league's fouls. They called about six a game, nearly half on the defence; real games draw
  ten on plays from scrimmage (2024-2026: 9.1 a game wipe out the play or come before the snap, 1.0 more add 15 yards
  to a play that stands), 59% on the offence. The sims now draw them at the league's rate and in its mix of ten kinds,
  pass interference as a spot foul off the real ones' yards (a few yards to more than forty, mean 18 away from the
  goal), a foul before the snap leaving a stopped clock stopped, and the time between snaps measured again so a team
  still runs 61 plays (60.8). A team's own flag rate was measured and refused: judged on each team's earlier games
  only, it did not carry (the offence's lost most seasons, the defence's never held). Referee crews were measured the
  same night and refused for the same reason. College football is unchanged, to the bit.
  (tests/test_the_nfl_sims_call_the_leagues_fouls.py)
- The sim lane keeps its own clock (launch.SIM_CLOCK_S): see item 4 below.
- Every league's sims play each priced player to the number our posted chance implies: his projection moved toward
  the book's line by the share of the gap the board keeps (engine/simgameboard.posted). The scores were already the
  book's. Our record backs the posted view over the raw one: across 2,159 graded picks it scored a little better than
  the book's price and still ran high where it was surest, and across 20,170 settled picks results ran back toward
  the line on both sides.
- Each kind of game (the upset, the shootout and the rest) carries its own games' average beside the one game shown:
  how many, the average score, each player's lines (simgame.kind_average), and the page says them with the book's
  lines. (tests/test_the_sims_take_the_books_lines_and_each_kinds_average.py)

- The NFL sims break long plays and go for it on fourth down as the league does. Measured against nflverse's
  2024-26 regular seasons, most of a game already matched (plays, sacks, picks, field goals tried, third downs,
  red-zone trips), but a 50-yard catch came a third as often as the league's, a 50-yard run a third as often, and the
  sims went for it on fourth and three or four near midfield one time in ten where the league goes one in two. A break
  run now runs on (a Lomax past its first eight yards), a charted catch's yards after it follow the league's by the
  depth of the throw, an uncharted catch draws from the league's per-receiver shape, and fourth downs follow the
  league's own table by distance and field. Each player keeps his own averages; college keeps its two tries a game.
  (tests/test_the_nfl_sims_break_long_plays_and_go_for_it.py)

- The basketball sims rotate like a real night. Against the 2024-26 NBA regular seasons' box scores the sims'
  starters already spread like the league's from game to game, but the bench was too steady: a 13-minute reserve's
  minutes moved 2.4 a game where the league's move 7.7, so a reserve's points sat closer to his average than real
  reserves' do. Each man's share of the floor is now drawn each game by his role (a reserve's swings more than a
  starter's), the calibration still brings him to his own minutes, and a reserve's points now spread like the
  league's reserves'. College and the WNBA swing by the same share of their 40-minute games; no public college or
  WNBA box file was reachable to check them. (tests/test_basketball_sims_rotate_like_a_real_night.py)

- The NFL sims throw deep as the league does. Against the 2025 season's charted throws, route by route, the sims
  drew each route's depth on a bell curve that stopped at three spreads, so a 50-yard throw came a quarter as often as
  the league's, and a deep ball was caught as often as a short one on its route. Each route's depth now follows the
  route's own shape off the route chart (where it has 300 charted throws; else a curve of its measured skew), and a
  ball is caught less often the deeper it goes, by each route's measured slope. Catches 40 yards in the air now
  come as often as the league's; each receiver keeps his own catches and yards.
  (tests/test_the_nfl_sims_throw_deep_like_the_league.py)

- The hockey sims carry the night's run of play. Against the league's 2024-26 games the sims already matched
  goals, margins, overtimes and empty-net goals, but a side's shots and a starter's saves were steadier than the
  league's from night to night, and the two sides' shots hardly ran against each other. Each game now draws a run of
  play that lifts one side's attempts and cuts the other's by as much, sized to the league's: shots now move as the
  league's do and the two sides' run against each other as theirs do; a starter's saves moved most of the way.
  (tests/test_hockey_sims_carry_the_nights_run_of_play.py)

- The NFL sims keep the league's pace. A game's tempo moved more than the league's (a side's plays, the game's
  possessions), so the two teams' scores rose and fell together and the margins ran a little close; it was also the
  only thing moving a passer's throws as much as the league's. The tempo is narrower now and each side has a game
  plan of its own each week, leaning to the pass or the run, and each receiver's part of the throws moves by his
  role: plays, possessions, totals and margins, a passer's throws, a lead back's carries and a receiver's targets
  all move as the league's do. (tests/test_the_nfl_sims_keep_the_leagues_pace.py)

- The NFL sims run the ball as the league does. A sim run almost never lost yards (0.4% of carries, the league's
  8.8%) and piled a sixth of its carries at no gain, third and one was made 84% of the time (76.5%), and runs near
  the goal scored far too easily (82% from the 1-2, the league's 51%), so a red-zone trip ended in a touchdown 63% of
  the time (58.5%). Runs are now stuffed as often as the league's, short yardage is met at the line as often, and
  near the goal a would-be score is stopped short as often; a better back's extra yards come from his long runs, as
  backs ranked on half their carries showed on the other half. Each back keeps his own yards a carry, and the
  defenders' box scores carry the league's run tackles for loss. (tests/test_the_nfl_sims_run_like_the_league.py)

- The NFL sims throw near the goal as the league does. The league catches a throw into the end zone far less often
  than one short of it (about 47% from 5 and in, 36% from 6-10, a third from 11-20, against about 70%); the sims took
  one chance for the whole zone, caught their end-zone throws 52-60% of the time inside the 10, and ran more catches
  in from short of the goal, so a throw from 6-10 scored 36% of the time (the league's 28%). Each now takes its own
  chance by its distance, a catch short of the goal is stopped short as often as the league's, and a throw with no
  route is caught and scores near the goal as the league's do; a red-zone trip ends in a touchdown as often as the
  league's. (tests/test_the_nfl_sims_score_near_the_goal_like_the_league.py)

- The NFL sims tie a game's players together as the league does. The builder prices a same-game parlay off how a
  game's numbers move together; a lead back's yards were tied to the margin far more than the league's (0.46 against
  0.28). The run-or-pass call now follows the league's by quarter and score (a side ahead by 17 in the third quarter
  ran three plays in four; the league's throw half the time), the lead back gives way to his backups in a
  fourth-quarter blowout as the league's do, and each back's share of the carries moves from game to game. Still
  open: the sims' winners run more plays than the league's. (tests/test_the_nfl_sims_tie_their_players_like_the_league.py)

- The NFL sims keep the league's tempo by the score. Against the 2024-26 regular seasons (two snaps in a row by one
  offence, the first a run or a completed pass that stayed in bounds and kept the ball) a level side snaps every 38
  seconds; a side far behind speeds up through the whole second half (behind by 17 or more: 36.6 in the third quarter,
  32 early in the fourth) and a side far ahead slows (40-43). The sims ran 39 seconds at every score until the last
  minutes, then hurried at 16 seconds a snap where the league's hurry takes 19-23 (26 in the two minutes before the
  half, 27-28 with two timeouts left), and hurried a side down a field goal with four minutes left, which the league's
  do not (36). The gap now follows the league's by quarter and score (every ordinary cell within a second), the hurry
  runs at its pace and waits on the timeouts but in the game's last two minutes, and a side still runs 61 snaps.
  College football's clock is unchanged, to the bit. The winners' extra plays did not move (plays and the margin
  +0.21-0.23, the league's +0.07): see item 2b. (tests/test_the_nfl_sims_keep_the_leagues_tempo_by_the_score.py)

- The NFL sims end close games as the league's do. A spread is priced around the key numbers: the league's final
  margins land on three 15% of the time (2021-26), on seven 7.7%; the sims' landed on three 11.1-11.7% and on seven
  9.4-10.6%, and a game level with five minutes left ended by three 35% of the time (the league's 60%). The last five
  minutes are now the league's: its own fourth-down calls by the clock, the score and whether a kick is in range
  (behind by a field goal in range it kicks 87% of the time; the sims had gone for it by the early-game table); a side
  ahead runs into a defence that expects it (3.84 yards a carry outside the 10, the first three quarters' 4.59; the
  sims' 4.86); level or a field goal behind in range a side runs the clock down and kicks with seconds left (half its
  plays runs, the kick at 9 seconds; the sims' 18% and 45); a side out of timeouts spikes the ball; and behind late a
  side is picked off 4.6% of the time (2.0%) and runs 13% (20%). Now: three 12.5-13.5%, seven 9.2-9.5%, a level game
  late ends by three 50% of the time. College keeps its calls and clock, to the bit.
  (tests/test_the_nfl_sims_end_close_games_like_the_league.py)

- Checked, nothing to change: the NBA sims' starters give way in a blowout as the league's do. A starter's minutes
  against his own season's (2024-26 regular seasons, player box): 1.05 in a game decided by 1-5 points, 1.04 by 6-10,
  1.00 by 11-15, 0.96 by 16-20, 0.93 by 21-25, 0.89 by 26-30, 0.85-0.87 by more, ahead or behind alike; the sims'
  (the suite's match at two prices, 6,000 games) 1.03, 1.03, 1.01, 0.96, 0.93, 0.90 and 0.85. Noted for later: the
  league's games end 31 points or more apart 6% of the time, the sims' (spreads of 4.5 and 10) 3%; without the
  closing lines here it cannot be told how much is the league's bigger spreads.

- The NFL sims try for two as the league's teams do. The league's calls after a touchdown (2021-26 regular seasons,
  7,681 tries): for two 2.2% of the time in the first half, then by the quarter and the lead after the six — in the
  third quarter 9.4% (behind by 5 62% of the time, by 2 90%, ahead by 5 56%), in the fourth 19.8% before its last
  five minutes and 26% in them (the chart's cells nearly always, behind by 8-9 a third to a half of the time, behind
  by 1 late 22%). The sims went for two at random 4% of the time through three quarters and by a hand-set chart in
  the fourth. Now, on the suite's match at spreads of 1.5, 3, 6 and 9 (12,000 games): the first half 2.0%, the third
  quarter 7.5%, the fourth 15.2% and 19.5% (the fourth's calls follow the lead, and the sims' leads late are not yet
  the league's: item 2c). The final margins move toward the league's (24,000 games): one 4.3% to 4.7% (the league's
  4.6%), six 6.1% to 6.5% (6.9%), seven 9.0% to 8.4% (7.7%), ten 5.7% to 5.2% (4.7%), and three 12.9% to 12.4%
  (15.0%); a first half ends a point or two apart 8.3% of the time (8.8%; the league's 6.4%). The two-minute drill's
  catch odds now stop at the 20 (the red zone's are the league's own already): with them, a throw short of the end
  zone from 5 yards out or less was caught 60% of the time (the league's 67%). College keeps its calls.
  (tests/test_the_nfl_sims_end_close_games_like_the_league.py)

- The NFL sims play overtime as the league does under its rule since 2025 (ten minutes, both sides get the ball,
  then the next score wins). The league's 27 overtime games under it (2025-26 regular seasons) ended by three 48% of
  the time, by six 11%, by one 19%, by seven 15% and level 7%; the first side kicked after all 9 of its opening
  touchdowns, and all 5 sides that answered one a point behind went for two (one made it). The sims' (24,000 games
  at spreads of 1.5, 3, 6 and 9) ended by three 43% of the time and by six 29%: after the first side punted, the
  second played on for the touchdown where the league's kick the field goal in range, and an answering touchdown
  ended the game with no try, so the first side won 80 of 92 such games; and 13% of opening touchdowns went for two.
  Now a side level once the other has had the ball kicks the winning field goal in range, the opening touchdown is
  kicked (98%), and the answer gets its try, a point behind going for two OT_TWO (0.9) of the time: overtime (5.8% of
  games; the league's 6.0%) ends by three 54% of the time and by six 18%, and the answer wins 55 of 111. A final
  margin of three from overtime: 3.1% of games (2.3% before). Under the old rule (2021-24, 70 games) the league's
  ended by three 59% of the time and by six 37%, which is why the league's 2021-26 margins land on three 15.0% of
  the time and why the sims, under today's rule, should land a little under it. College keeps its own overtime.
  (tests/test_the_nfl_sims_play_overtime_like_the_league.py)

- The NFL sims kick and keep the half's clock as the league does. Field goals (2021-26 regular seasons, 6,101
  tries): the league makes 94% from 30-39 yards, 79-81% from 40-49, 73% from 50-54 and 58-63% from 55 or more, 85% in
  all; the sims' straight curve made 95%, 87%, 77% and 69%, 90% in all. The curve is now the league's own (logistic
  in yards with a square term, FG_A, FG_B, FG_C): 94%, 83.5%, 72.5% and 66.6% on the suite's match, whose kickers
  make 86% against the league's 84.5%. The long kick: not going for it, the league's teams kick from 55 yards 84% of
  the time, 56 66%, 57 42%, 58 25% (2024-26), where the sims kicked every time to 55 and never past it; KICK_RANGE
  makes it a chance, and 7.3% of the sims' tries now come from 55 or more (the league's 10%; 4% before). The half's
  last two minutes: a league snap takes 12.8 seconds; after an in-bounds play the side with the ball calls time by
  the clock and the timeouts held (3% with 91-120 seconds left, 13% at 61-90, 60% at 31-60, 83% in the last 30) and
  the other side 12-30% of the time, a few seconds after the whistle (8.9 seconds from the snap). The sims' side
  called time after every in-bounds play from 75 seconds on, the other side never, the clock stopping at the whistle,
  and their runs went out of bounds 10% of the time, 20% hurrying (the league's 5.6% and 4.6%; catches 18% and 33%
  against 21.3% and 27.8%): a snap took 9.4 seconds and the half's last minute held 0.77 drives a side where the
  league's hold 0.47. Now HALF_TO_OFF, HALF_TO_DEF, HALF_TO_LAG, OOB_CATCH and OOB_RUN: a snap takes 12.4 seconds,
  0.55 drives a side begin in the last minute, and the field goals tried in the half's last two minutes are the
  league's (0.186 a side, 0.187). The rest of the clock: out of the late windows the league's next snap comes 37.9
  seconds after an in-bounds play, 33.9 after one out of bounds, 5.0 after an incompletion and 47.2 across a foul; the
  sims' 36.9, 37.0, 6.0 and 67.2 (a foul's enforcement took a whole huddle's runoff on top of the one before it), so a
  side ran 60.0 snaps where the league's run 61.9 and the calibration made up the points with more yards a play (5.64,
  the league's 5.44), which let runs of 20 yards or more reach 2.9% of carries (the league's 2.15%). PEN_RO,
  OOB_RO_CUT, INC_S and RUNOFF 27: 37.7, 34.0, 5.0 and 47.6 seconds, 61.8 snaps, 5.49 yards a play, long runs 2.5%. A
  side's first half now has 0.96 field goals (the league's 0.91; 0.99 before); the final margins land on three 13.1%
  of the time (12.5% before, 24,000 games) and on seven 8.4%. Still open: a first half ends a point or two apart 8.2%
  of the time against the league's 6.4% (item 2c), and the total spreads a point less than the league's (item 2e,
  closed by the next entry). College keeps its kicks and clock, to the bit.
  (tests/test_the_nfl_sims_kick_and_keep_the_clock_like_the_league.py)

- The NFL sims' offences have a day of their own and share the game's scoring air, as the league's do. The league's
  games land 13.08 points (standard deviation) from their closing total and 12.54 from their closing spread (2021-26
  regular seasons, 1,538 games): a side's points spread 9.06 about the market and the two sides' run together +0.04
  (their yards a play +0.13 against their own seasons). The sims' sides spread 8.8 and ran together +0.02 (yards a play
  +0.09), so the total spread 12.6 and the margin 12.3 (the suite's match at four prices, 24,000 games with their means
  landed on the price): each game had its pace and each side its plan, but no offence had a day of its own and nothing
  was both offences' alike (the officials, the field, the forecast's misses, both defences' form). An air shared alone
  (ENV_SD 0.045) seemed to bring the total to the league's on a calibration that landed three quarters of a point short,
  but landed on the price it spread the total 13.4, tied the sides +0.09 and their yards a play +0.20, and left the
  margin 12.2. Now the air (ENV_SD 0.025) for both offences and each offence's own day (DAY_SD 0.035), both entering as
  the team's efficiency does (the catch's odds and yards, the run's, the sack and the pick): a side 9.07, together
  +0.035 (yards a play +0.121), the total 13.06 and the margin 12.61. With the days the pass call's table by quarter
  and score (SCRIPT) was fitted again: its cells had drifted since its first fit (a side ahead by 17 or more in the
  first half dropped back 59-62% of the time against the league's 54%, level in the fourth quarter 64% against
  59.5%), and now every cell is within 0.021 of the league's on 6,000 fresh games. And a calibration of several
  rounds in one call (the tests' own; the run plays each round as its own call) reads its slope only off a step it can
  measure (CAL_SECANT_STEP): off a small step the slope was the rounds' noise, clamped to 1.2 or 6.0, and the last step
  overshot, landing a test's totals up to two points short. College keeps its own game, to the bit.
  (tests/test_the_nfl_sims_share_the_games_scoring_air.py,
  tests/test_the_nfl_sims_tie_their_players_like_the_league.py)

- The NFL sims' side behind by a score late meets the league's soft defence. From five minutes to two in the fourth
  (2021-26 regular seasons) the league's side behind 4-8 gains 12.0 yards a catch and 6.83 a dropback (10.9 and 6.31 in
  the first three quarters) and converts 41.5% of its third downs, behind 1-3 11.8, 6.58 and 42.4%: the side ahead plays
  soft, and the drives that start 3-5 minutes out end in a touchdown 42.7% of the time. The sims' side behind met the
  first quarters' defence (10.3 yards, 5.80 and 37%; 10.6 and 6.16), and those drives scored 29% of the time. A catch
  outside the red zone there now runs on PREVENT_YDS times (1.11 behind 1-3, 1.17 behind 4-8): 11.6 yards a catch and
  6.66-6.72 a dropback, third downs 38-40%, those drives 33% touchdowns, and the final margins hold (three 12.7%, seven
  7.6%, 16,000 games). The last two minutes keep their own drill (item 2c). And college keeps the pass-call table it
  had: the NFL's refit with each offence's day (VERSION 17) had reached college's games too, which now play to the bit
  as before it (SCRIPT_CFB). (tests/test_the_nfl_sims_meet_the_soft_defence_late.py)

- The hockey sims ride the bench by the score. Against the league's 2023-26 box scores (each skater's ice time against
  his own over the 10 games either side, by his line and his club's final margin in skaters' goals) a top line plays
  1.02-1.10 of its own in games settled by a goal or in a shootout and 0.93 in wins by three or more, the fourth line
  0.95-0.96 and 1.06, and the pairs alike: a coach rides his best through a close third and rolls his fourth line in a
  rout. The sims' lines moved only for the extra attacker and overtime's units (the top line 0.99-1.06 and 0.97, the
  fourth 0.99-1.01 and 1.01), and a skater's ice time moved about half as much as the league's from night to night.
  Each line's and pair's even-strength time is now charged against its share by the score (BENCH_CLOSE in the third
  from a goal down to two up, BENCH_AHEAD and BENCH_BEHIND three goals either way from the second), so its share there
  moves and nothing is made up after: the table's shape misses the league's by 0.008 where it missed by 0.021 (12,000
  held-out games). Measured beside it and left as they were: a skater's shots on goal (variance over mean 1.00-1.06,
  the league's 1.03-1.10 about his own month), goals, assists and blocks (each within 0.03 of the league's) and the
  club's goals (0.94-1.03, the league's 0.96). A top-six forward's points still spread a little more than the league's
  (0.975-0.99 of a Poisson's, the league's 0.935-0.95). His points track his club's goals as the league's do up to five
  goals, and fall off in a rout less than the league's (0.966 of his share at seven or more with the bench, 0.973
  without, the league's 0.926). The rest of the gap is within a game (a man who has scored or set one up is less
  likely to again, past what his ice time says) and is not built.
  (tests/test_hockey_sims_ride_the_bench_by_the_score.py)

- The NBA sims pass like a real night. Against the league's 2023-26 box scores, each about its own over the 10 games
  either side and past a fixed share's own coin flips, a 28-minute man's share of his side's assists moves 0.203 night
  to night (0.209 in all games: the share hardly moves with who else plays) and a side's assisted share of its made
  shots 0.072; the sims' 0.174 and nothing, so a rotation man's assists spread 1.06-1.08 times their mean where the
  league's spread 1.15-1.16. Each man's share of his side's assists is now drawn each game and each side's assisted
  share (some nights the ball moves, some nights it stops; NIGHT, the NBA's 0.15 and 0.07): the shares move 0.20-0.22
  and 0.07, and a rotation man's assists spread 1.13-1.16. Measured beside it and left as they were: rebounds (their
  share moves 0.20 in the sims and in the league), points (the sims' 2.78 against 2.64 in whole-rotation games and
  2.89 in all) and threes. The league's threes made rise faster than its tries (a slope of 0.44 on a 0.38 rate) and
  the sims' do not; a make drawing the next three gave the slope half its rise but spread the tries 1.31 times their
  mean against the league's 1.02, so it was not built: a coach riding a hot hand's minutes fits the league's reads
  better and is the next to try. A bench man's minutes move more in the sims than in the league's whole-rotation games
  (0.30 of themselves against 0.20; 0.26 in all games): the night's rotation (VERSION 3) was fitted to all games, and
  where a known lineup should sit between the two is open. College basketball draws a man's night too (NIGHT's 0.26,
  the same day): in its 2023-26 box scores a 26-minute man's share moves 0.249, the sims' 0.15-0.19 by the seeds, and
  0.25-0.26 with the draw, a rotation man's assists spreading 1.12 times their mean (1.02 without). A college side's
  assisted share moves 0.160 past the coin, but a home stat crew's own hand (which credits assists more freely in some
  arenas than others) and the schedule's spread are in that number, so college draws no side's night until the two can
  be told apart. The WNBA plays as it did, and only the NBA's and college's kept games are played again
  (league_version: their 4). (tests/test_basketball_sims_pass_like_a_real_night.py)

- The basketball sims' side behind fouls late as the league's does (3 December; NBA and college, the WNBA as it was).
  Against the 2024-26 regular seasons' box scores, each side's free throws against its own season and the opponent's:
  an NBA side's free throws spread 1.97 times their mean, alike however the game ended (1.84-2.10), its winner
  shooting 3.1 more than its usual in a game decided by 4-6 and 1.3 by 7-10, and a small favourite's final margins
  come about as often a point at 4-6 as at 1-3 and 7-10 (college: 2.27, 2.9 and 2.7, and 4-6 its likeliest margins).
  The sims' side behind fouled from any lead of 4-10 in the last minute, every possession: free throws spread 2.76
  (3.41 where decided by 4-10; college 2.87), a 7-10 winner shot 6.5 more (8.3 of them on the take fouls; college
  5.9), and a 4-6 margin came about a quarter less often a point than a 1-3 one (college a third): the leader's free
  throws pushed the lead on past 4-6. LATE_FOUL is now each league's: one or two down from the shot clock's length
  less 2, three from its length and 4, four to six from 40 seconds (college 41) at 70% a possession, seven and eight
  from its length and 6 at 25% and 20% (college to ten, 30% down to 15%), more than that never. NBA: free throws 2.34
  (2.24-2.41 by the margin), the 4-6 winner 1.9 more and the 7-10 winner 1.1, a 4-6 margin 3.3 a point against 3.2 at
  1-3 (a 4.5-point favourite covering -9.5 31% of the time, 36% before); college: 2.46, 1.4 and 1.1, 3.3 against 3.9.
  The leagues foul more late than this and their margins still do not drift: what follows a late foul (the side
  behind's quick scores, a turnover against the press) is the next to measure, and needs the plays. Measured beside it
  and not built: a side's free throws run together with the other's (+0.22 in the NBA, +0.30 in college: the night's
  whistle; the sims' -0.05), a side's rebounds and threes tried move more night to night (NBA 0.88 and 0.89 times
  their mean against the sims' 0.74 and 0.76; college 0.92 and 0.98 against 0.78 and 0.84), college's possessions
  swing 4.60 a game (the sims' 3.92), a rotation man's rebounds and threes made a minute move past a Poisson's in the
  league (+0.11 to +0.18, +0.17 to +0.34) and less than one in the sims (-0.10, -0.12 to -0.27), and an NBA starter's
  minutes move 0.197 of themselves in the sims against the league's 0.167 (the night's rotation carries the points'
  spread the rates miss), so his points, rebounds and assists run together less than the league's (PRA 2.61 times its
  mean against 2.79). (tests/test_basketball_sims_foul_late_like_the_league.py)

- The college football sims draw their own scoring air and each offence's own day (3 December; the NFL as it was).
  College's games drew none of the NFL's (VERSION 17 kept college's game as it was). Without college's closing lines
  its spread about the market was read as the NFL's was found: each season's games fitted by least squares (each
  side's attack and defence in points, a home edge, neutral sites none) and the misses' spread taken past the fit's
  own parameters. So fitted, the NFL's 2021-26 games miss by 12.20 (margin) and 13.08 (total) where their closing lines
  miss by 12.54 and 13.08; college's 2022-25 games between two FBS sides (2,998) miss by 14.08 and 14.97, so college's
  market's are about 14.5 and 15.0, a side's points 10.4 and the two sides together +0.03. The sims' college games
  (the suite's match at six prices, 3,000 games each, landed on the price) spread a side 10.14, the total 14.51 and
  the margin 14.16 (+0.02 together). College now draws its own (CFB_ENV_SD and CFB_DAY_SD, 0.03 each): a side 10.38,
  the total 14.87 and the margin 14.49, +0.03 together (the test's 12,000 games). Measured beside it, each team's game
  against its own season and the opponent's (2022-25): a college side's snaps move 0.142 of themselves from game to
  game (the sims' 0.129; the NFL's 0.126, its sims' 0.136) and the two sides' snaps run together -0.35 (the sims'
  -0.30; the NFL's -0.55, its sims' -0.29); a side that throws more than it runs varies its throws 0.22 of their
  average, as the sims do, but its yards a throw swing 0.265 (about 0.25 past the opponent's own noise) against the
  sims' 0.207 (the NFL's 0.235, its sims' 0.220). A day of the passer's own (his throws' catch, yards and sacks) at
  0.12 brought the sims' yards a throw to 0.250 but spread a side 11.17 and the margin 16.05: the league's extra swing
  is mostly yards that move no score, and a passer's own season changing, which no single game plays, so it was not
  built. Only college's kept games are played again (league_version: college's 19, the NFL at football's 18).
  (tests/test_college_football_sims_draw_their_own_air_and_day.py)

- The basketball sims draw each side's night from deep and on the glass (3 December; NBA and college, the WNBA as it
  was). Against the box scores (the NBA's 2024-26 regular seasons, college's 2023-26), each side about its own season
  and the opponent's: an NBA side's share of its tries from three moves 0.059 from game to game and its share of the
  game's rebounds 0.051 (college 0.073 and 0.061, about 0.071 and 0.059 past the season averages' own error); the
  sims' 0.052 and 0.046 (college 0.064 and 0.056), so a side's threes tried spread 0.74 times their mean (the NBA's
  0.89; college 0.82 against 0.98) and its rebounds 0.74 (0.88; 0.77 against 0.92). Each side now draws its night
  (SIDE_NIGHT: the NBA's 0.06 from deep and 0.095 on the glass, college's 0.08 and 0.065): a log spread on its share
  of tries from three, its two-point tries giving way in proportion, and the odds of its offensive rebound moved by its
  own draw over the other side's. The NBA's shares now move 0.058-0.059 and 0.049-0.050, its threes tried spread
  0.89-0.90 times their mean and its rebounds 0.81-0.82 (college 0.070-0.071 and 0.058-0.059, 0.94-0.96 and 0.82),
  a side's points keeping their mean. What the rebounds still miss is the other side's misses and the game's
  possessions: an NBA game's possessions move 0.19 times their mean in the sims against the league's 0.23, college's
  0.21 against 0.33. Measured beside it, the same reads: an NBA side's points move 1.11 times their mean (the
  league's 1.13) and the two sides' together +0.37-0.38 (+0.26); college's 1.27 (1.38) and +0.30 (+0.25). A rotation
  man's own threes run the other way (each man about his own 20 games around it in the league, about his own average in
  the sims): his tries spread 1.18 times their mean in the sims against the league's 1.04 (a man takes his shots more
  steadily than chance; the sims draw each shot's spot afresh), his makes 1.05 against 1.14 (the league's makes rise
  with his tries, a made-on-tried slope of 0.44 on a 0.37 rate, the sims' 0.35 on 0.36: a shooter's night), and the
  side's night from deep moves both by under 0.01 (2j). Only the NBA's and college's kept games are played again
  (league_version: their 6). (tests/test_basketball_sims_draw_each_sides_night.py)

### A quarterback's scrambles against the pass rush (measured 3 December; not built)
Ethan, on LAR@KC: the Rams' rush and the Chiefs' line should make Mahomes run more. Measured on the 2018-25 regular
seasons' play-by-play (3,881 quarterback games of 15+ dropbacks): each game's scrambles against his own rate in his
other games of the season, by the defence's sack rate in its other games. The elasticity fitted on 2018-22 is -0.04
(each season's own fit swings from -0.36 to +0.42) and on 2023-25 it gains nothing (0.0001 a game); by the defence's
quintile the scrambles run 1.03, 1.02, 1.06, 1.05 and 0.99 of his rate, and the mobile third's elasticity is 0.0. A
rush that gets home takes sacks (the sims draw them, simroutes.rates), not extra scrambles; his own line is already
in his own rate. Not built. Still open: a pass rush whose roster changed in the season (a star added) reads its
whole season's rate (the general defence-recency read was refused for the board on 27 November).

### A defence's pass rush from the men on it (measured 3 December; not built)
Ethan, on LAR@KC (Garrett traded in, Donald back): the Rams' rush reads its club's season (and last at half weight,
simroutes.pressure), not the men it has now. Measured on 2019-26 play-by-play (3,978 defence-games, week 3 on): the
club's shrunk rate against the same moved by the men seen for the club in the last three weeks, each at his own sack
rate in his own games for any club (shrunk, last season at half), less the window's men's share. The move fitted on
2019-22 (0.35 of it) gains nothing held out (2023-26: +0.00003 a game), and in the tenth of games whose roster moved
most it does worse (-0.0057 a game). Where a club added rushers it said 1,162 sacks against 1,069 seen (its club rate
1,079): a man's sacks do not follow him to a new club at his old rate. Each season's own fit swings 0 to 0.85. Not
built; the club rate stands.

## The order I would build next

1. Read the first defence-by-zone and defence-map verdicts (the heartbeat's `zones` on simgame_nba, simgame_cbb and
   simgame_nhl). On 7 December all three still read "unmeasured": Thursday's inventions job (engine/inventionfit)
   ran its fourteen measurements in a fixed order inside its hour, and on 3 December the hour ran out before the
   last two, these. Its jobs now take turns (the ones whose last turn did not end "ok" first), and a map never
   measured is measured alone on any other day (engine/maintenance `_run_sim_maps`). Passer pairs wait for the
   lineups.
2. Hockey's line matchups (who plays against whom), from the shift charts. The bench by the score is in (3
   December); who it sends out against whom still waits for the shift charts.
      Measured from 8 December (engine/nhlmatchups; tests/test_hockey_line_matchups_are_measured.py): the box keeps
   every shift chart the board reads for thirty days (data/cache/nhl_shifts_<game>.json), and every Wednesday each
   kept night's forward lines are read off its own shifts and each second of regulation filed under the two lines out
   (two of a line's three on the ice), each cell set beside chance (its row's share times its column's). The
   heartbeat's weekly.nhlmatchups.last says how often a line meets the other side's same line over chance (F1 to F4,
   and the four together); data/cache/nhl_matchups.json keeps the matrix. Next, once a few weeks are read: if top
   lines meet well past chance, simrink sends the other side's unit out by the matrix's row for the unit on the ice,
   and each unit's attempts read the defending unit too.
   Read on 8 December off the heartbeat's sim record (simgame_nhl `learned.tails`): the sims' ice time misses its
   10-90 range on 54% of 1,332 real lines (26% under, 28% over) with its learned width held at the 1.25 cap, so the
   sims' minutes move too little from game to game (every line's share of the bench is the board's every night; a
   coach's line changes, a man's own penalties and a night on the power play are not in them). No price reads ice
   time, so its width may now go as far as its record asks (engine/simfit SHOWN_ONLY, SHOWN_BOUNDS to 2.5); every
   priced stat keeps BOUNDS. The line matchups above are the engine's way to the same spread, and wait on the box's
   shift charts. Goalies' saves (55 lines, 20% under and 24% over) move inside BOUNDS once 150 lines are in.
   Read on 9 December on the games played since (the heartbeat's saved reads, each `learned.tails.toi` an exact
   count): the width went from the 1.25 cap to 2.125 by 15:25Z on 8 December (2.15 by the evening), and every game
   is played again on a new width (engine/simgame_build keys a game on the widths it is played with). The ten games
   graded since added 359 real lines, 9.4% under the range and 13.1% over it: 77.5% inside, where eight in ten is
   right and 54% was before. The top is still a little short (a man's overtime, a penalty kill's extra shifts), and
   the learner keeps reading it in its steps. Saves are at 63 lines (24% under, 6% over), short of the 150 they move
   at.
   Read on 8 December before they do: the sims' sides' shots and saves already spread as the league's (the suite's
   match at three prices: a side's shots 5.7-6.1 about their mean, its saves 18 to 33 between the 10th and the 90th;
   the league's 2025-26 shots 6.1 about a pre-game expectation, saves 17 to 33; scratch nhlshots/league.py, sims.py).
   The misses were the record's: it graded every goalie with a box-score line, and a side's backup plays a sim game
   only when the starter is pulled, so his range is about nothing, and a night in relief or a start the sims did not
   expect read far over it. A goalie the sims did not start (engine/simrecord GOALIE_STARTS_MIN: under half the sims'
   starts) is no longer graded, and the fit leaves out the ones graded before (a goalie's line with a median of 0);
   a pulled starter still counts (a book's saves bet on him stands). Read saves' tails again at 150 lines.
   College basketball's lines run LOW on the same record (minutes 1.6% under and 15.8% over on 246 lines, points 3.3%
   and 11.8%, rebounds 0.8% and 12.2%): a lean, not a width. From 8 December the record keeps the minutes each man
   was given (simrecord, `target_min`) and the fit reports starters and the bench apart with each group's median miss
   (simfit `roles`, on the heartbeat), to say whether the board's minutes or the engine's rotation runs low. A third
   cause is the record's own: it grades only the men with a box-score line (the men who played), so minutes the sims
   gave a man who sat run every graded line low; the record now counts them by side (simrecord.unplayed_minutes) and
   the fit reports them a team-game (simfit `unplayed`: team-games, men, minutes). Read all three at 40 games.
   The likeliest of the three, from the code (8 December): engine/simcourtboard.player_rates gives a man not priced
   tonight his minutes as the recency-weighted mean of the games he PLAYED (`mine` keeps only games with minutes), and
   team_inputs keeps him unless he missed the club's last ABSENT_GAMES; so a reserve who plays 3 minutes in four of
   ten games is given 3 a night, and engine/simcourt shares the side's 200 (240) minutes out over every man listed,
   the rotation giving up what the deep bench never plays. College prices few men, so most of its minutes come this
   way; the NBA prices its rotation. If `unplayed` reads several minutes a team-game, the fix is the man's share of
   the club's games in the window (his minutes times the games he played over the club's games since his first),
   or a nightly draw of whether he plays, under the basketball engine's next LEAGUE_VERSION.
   BUILT 8 December, measured before the record's 40 games (college's LEAGUE_VERSION 8: engine/simcourtboard
   SIT_LEAGUES and `plays`, engine/simcourt PLAYS; tests/test_college_sims_draw_who_sits.py). Replayed on 3,751 real
   2025-26 college team-games (the public player box scores, each club as player_rates and team_inputs read it that
   morning, overtime left out; scratch cbbmin/replay.py, replay2.py, replay3.py): the share-out gave 15.4 minutes a
   team-game to men who then sat, the starters played 2.5 more than they were given (2.8 at the median; their own
   played-game minutes were 0.85 short before the share-out), the bench 0.2. A man's minutes times his share of the
   club's games (newest ten since his first, weighted 0.85 a game) gave 11.5 and 1.4 short (the newest five 10.8 and
   1.1 short, the bench's miss rising to 0.7); a draw a game of whether he plays on the same share 11.7 and 1.4 short
   with the bench's median miss 0.0 against the sims' own median (the share alone left a reserve a sliver every
   night: the nights he really plays landed over his range). The share says who plays: men at 10-20% played 22% of
   the nights, at 90-100% 96%. Built as the draw: a man the board does not price is given his minutes times his share
   and the engine draws once a game whether he plays (a man drawn out is never sent in), his share of the floor on a
   night he plays set from his minutes over his share so the calibration need not climb to it. On the suite's college
   game with two reserves at 40% each side, the reserves met their minutes (2.2 and 2.3 against 2.34) and sat 75% of
   the games, and the starters took 0.84 minutes more. The NBA is replayed the same way at 37.5 minutes a team-game to
   men who sat and starters 4.3 short with every man unpriced, but its board prices the rotation (whose minutes are
   the board's), its injury report names most of who sits, and its record is inside its ranges (3.7% under and 6.2%
   over on 81 lines): it draws none, and plays to the bit as before. Read college's `tails`, `roles` and `unplayed`
   again at 40 graded games on version 8. Split as the record splits its men (simfit `roles`: given 20 minutes or
   more; scratch cbbmin/replay3_roles.py), the rule before left them 1.5 short (2.2 at the median) and the draw leaves
   them 0.1 (0.7): the 1.4 above splits by who started that night, which reads a man just promoted into the five off
   his bench games' minutes. The men given under 20 now land 2.0 over their minutes tonight (the nights a man drawn
   in plays his own minutes), 1.0 over the sims' median, inside a range that holds both the nights he sits and the
   nights he plays.
   **Read at 18 games on version 8 (the heartbeat of 12:41Z, 9 December; the registered read is at 40, so nothing
   moves on it).** Starters' minutes: 165 lines, 6.1% under the range and 5.5% over, the median 0.4 under the sims'
   (the replay's 0.1 to 0.7 short, on the other side of it and inside it). The bench's: 194 lines, 1.0% under and
   8.8% over, the median 2.15 over the sims' (the replay's 1.0). The minutes given men who then sat: 2.06 men and
   16.0 minutes a team-game on 36 team-games, where the replay left 11.7. Two things read the same way on the bench
   and are told apart at 40: the men drawn in who then sat (their minutes come off the men who played), and the
   grading's own floor (a bench man's range starts at the nights the sims sat him, so his p10 is 0 and a real line
   can never fall under it). Points split the same way (starters 9.7% and 9.7%, the median 1.0 under; the bench
   1.0% and 10.8%, 1.0 over). The scheduled check re-reads it on 11 December.
   **Read at 156 games on version 8 (the heartbeat of 08:11 ET, 14 December; the check fired on 11 December and
   was read on the 14th, past the registered 40).** 11,262 graded lines. Minutes: 2,980 lines, 5.5% under the
   range and 11.6% over, the width drawn in to 0.85 (BOUNDS' floor). Split as the record splits its men
   (`roles`: lines, under, over, the median miss):

   | stat | starters | the bench |
   |---|---|---|
   | minutes | 1,454: 9.1% under, 12.3% over, 0.0 | 1,663: 1.9% under, 11.7% over, +1.9 |
   | points | 1,454: 9.0%, 10.8%, 0.0 | 1,663: 0.4%, 10.9%, 0.0 |
   | rebounds | 1,454: 5.8%, 9.7%, 0.0 | 1,663: 0.4%, 9.4%, 0.0 |
   | assists | 1,454: 1.1%, 10.3%, 0.0 | 1,663: 0.0%, 9.1%, 0.0 |

   The minutes given men who then sat: 2.25 men and 14.15 minutes a team-game on 310 team-games (the replay's
   11.7; 16.0 at 18 games).
   **The bench's lean is the grading's floor, not the men who sat.** Three things say so. Its top tail is where a
   range's should be and no worse than the starters' (11.7% over against 12.3%): minutes given men who sat come
   off the men who played, so had they run the bench low its real lines would land over the top, as every man's
   did before the draw (15.8% over on all minutes, 8 December). Its unders are what a range that starts at 0 allows
   (1.9% minutes, 0.4% points, 0.4% rebounds, none of assists), and the same floor shows wherever a p10 of 0 is
   common, the starters' assists among them (1.1%). And the stats a price reads sit on the sims' median for both
   groups (points, rebounds and assists all 0.0) with 9.1% to 10.9% over, one in ten as a range should. The
   minutes' +1.9 is the range holding the nights the sims sat him: graded only on the nights he played, a reserve
   lands above a median that counts the nights he did not (the replay put that at +1.0). The one number off its
   replay is the men who sat: 2.45 minutes a team-game more than 11.7, about 1% of a side's 200, and it shows only
   in minutes, which no price reads here (the starters at their median rather than the replay's 0.7 short, the
   bench +1.9 rather than +1.0). This record is the season's first two months, non-conference and lopsided games
   where deep benches play; the replay was all of 2025-26. **Nothing changed.** A man the board prices is never
   drawn out (simcourtboard.team_inputs: "a man the board prices tonight plays"), so the floor touches no prop.
   The minutes' width at 0.85 is the floor too (one width for both tails, and a reserve's under side can never
   miss), on a range only shown and graded. Look again if points or rebounds lean (a median miss off 0.0 for
   either group, or either tail past 12%): the first suspect is then the draw not knowing the score, a deep
   reserve's share counting the routs he plays in.
2b. The NFL's winners hold the ball longer than the league's. With the tempo by the score now the league's
   (3 December) a sim winner still runs more plays (plays and the margin +0.21-0.23, the league's +0.07): its
   possession tracks the margin +0.56 (the league's +0.31) and its snaps a drive +0.27 (+0.11), though the
   sims' drives end as the league's do (punts 35%, touchdowns 23% in 7.7 snaps, field goals 17%). Next to
   measure: where a winner's touchdowns start (the league's: 10% inside the 40, 52% from 70 or more out; the
   sims' 8% and 45%) and how a drive's snaps spread within each kind of ending.
   Measured again on 3 December (VERSION 18): plays and the margin +0.25 (the league's +0.10 in 2024-26). By how drives
   end, the gap sits in the side behind's failing drives: the league's turnovers and turnovers on downs carry 7.6 and
   10.4 more of the covariance against the margin than the sims'. By quarter it sits in the third and fourth (the
   sims' +11.3 and -5.5 against the league's +5.9 and -15.5). In the second half the league's side ahead by 9 or more
   gains 4.49 a carry and converts 40.8% of its third downs, and its side behind by 9 or more converts 37.9%; the sims'
   4.65, 42.4% and 35.9%. In the first half the sims' side ahead by 9 or more gains 5.10 a carry and 6.98 a dropback and
   converts 46.6% (the league's 4.81, 6.47 and 41.1%): the sims' sides split by efficiency more than the league's do.
   Next: the second half's score effects (the box against a lead, the soft shell against a deficit) with each
   offence's day refitted so the totals and margins still hold.
   BUILT 7 December (the NFL's VERSION 21: engine/simgame GO_SCORE and LEAD_SHELL; tests/test_the_nfl_sims_go_for_it_
   by_the_score). Drive by drive (2024-26 regular seasons) the gap was the side behind's drives, not the winner's: in
   the second half the league's side behind by 9 or more runs 6.46 snaps a drive and scores a touchdown on 25.6% of
   them (behind by 1-8: 6.15 and 25.6%), the sims' 5.82 and 20.5% (5.82, 21.3%), at the same yards a snap (5.25 and
   5.27); the league's winners' touchdown drives run 7.52 snaps and its losers' 8.29 (the sims' 7.59 and 7.81). Fourth
   down was the lever. Against GO_TABLE's chance for the same spot the league's side behind by 17 or more goes for it
   1.33 times in the first half, 2.73 in the third quarter and 4.38 in the fourth before its last five minutes (behind
   by 9-16: 1.06, 1.49 and 3.15), its side ahead by 9 or more 0.69, 0.73 and 0.54; the sims' 1.13, 1.33 and 2.05 and
   0.83, 0.98 and 0.93. GO_SCORE shifts the table's log-odds by the time and the lead, fitted on the league's 8,765
   fourth downs outside the last five minutes and once more on the sims' own: the sims' second-half calls are now the
   league's in every cell (behind by 17 or more late 4.34 against 4.38, ahead by 9 or more 0.53 against 0.54). On the
   suite's match at four prices (the settings that ship, 6,000 games): snaps against the final margin +0.15 (the
   league's +0.10, the sims' +0.28 before), snaps a drive against it +0.20 (+0.15, +0.30); the side behind by 9 or more
   in the second half 6.20 snaps a drive and 23.7% touchdowns; the winners' touchdown drives 7.53 snaps, the losers'
   7.89; the margins spread 12.54 about their mean (the league's 12.54 about the close), the totals 13.23 (13.08);
   margins of 3 12.9% (the league's 15.1% in 2024-26, about 14.5% at these four prices; the sims' 12.7% before), of 7
   8.2% (7.2-8.2%). LEAD_SHELL (from the third quarter a side behind by 9 or more throws against the soft shell) took
   its third downs from 34.3% to 35.2% (the league's 37.9%).
   LEAD_BOX (a lead's runs into the box) is measured and off: it took a side ahead by 9 or more from 4.61 a carry to
   4.53 (the league's 4.49) but narrowed the margins to 12.44. Left: the sims run 10.8 drives a side (the league's
   10.35) at 5.85 snaps (6.02), with more turnovers (11.7% of drives, the league's 10.3%) and turnovers on downs (7.4%,
   5.9%), and about a snap a side more (62.2, the league's 61.1; GO_SCORE added 0.2 of it).
   Read again on 7 December (2024-26 regular seasons against the suite's match at four prices; scratch
   drives2/league.py and sims.py, sticks/league3.py and sims3.py): drives a side 10.93 (the league's 10.27), snaps
   61.8 (60.5), 5.65 plays a drive (5.89), 29.1 seconds a snap inside a drive (30.3), fourth downs made 49.8% (55.6%).
   Play by play the sims convert third down as the league does (a throw on third and four to six 48.6% against
   48.2%, a run 38.2% against 37.3%; every distance within a point or two), but they called it on a straight line
   with the distance: 43% throws at a yard to go (the league's 24%), 73% at four to six (91%), 61% on fourth and two
   or three (89%). BUILT the same day (LATE_LEAN, the NFL's VERSION 23; tests/
   test_the_nfl_sims_call_third_and_fourth_down_like_the_league.py): each down's lean by the distance, every call
   within 3.1 points of the league's, third and one made 68.7% (68.8%), fourth and four to six 45.0% (43.8% before;
   the league's 49.7%). Those numbers are the suite's match without route charts; with the league's charts on (as
   every real game's file carries them: scratch sticks/sims5.py) a throw converts as the league's does on fourth down
   too (four to six 51.0% against 50.6%, seven to ten 36.2% against 35.2%), though fewer go past the sticks (60% at
   four to six against 78%): the catch's run after makes it up. Drives barely moved (10.89 a side, 5.66 plays, 29.3
   seconds a snap). Still open: fourth and eleven or more (a throw made 16% against 23.6%, 149 of the league's), the
   sims going for it on fourth and long in their own end more often (11% of tries, the league's 7%), and the shorter
   drives: fewer third and ones reached (8.2% of third downs, the league's 12.2%) and a second less a snap.
   The second a snap BUILT 7 December (the NFL's VERSION 24: engine/simgame RUN_S and SACK_S; tests/
   test_the_nfl_sims_take_the_leagues_time_between_snaps). Kind by kind (scratch clock2/league.py and sims.py, the
   league's 2024-26 regular seasons against the suite's match at four prices), out of the late windows the league's
   next snap comes 37.4 seconds after an in-bounds run and after a catch, 39.8 after a sack, 5.0 after an
   incompletion, 13.2 after a foul's no-play and 33.5 after a catch out of bounds; the sims' 36.9, 37.5, 37.0, 5.0,
   13.1 and 33.3, with a few more incompletions (12.9% of the snaps, the league's 12.2%) and no-play fouls (9.0%
   against 8.0%; the league counts another 1.1% as a play with a foul on it): a snap 30.4 seconds after the one before
   (31.1). In the last two minutes the sims' snaps come 1.7 seconds sooner (11.6 against 13.3; the late timeouts,
   below). A run now takes 4-8 seconds (4-7) and a sack 7-10 (5-7): out of the late windows a run's next snap comes
   37.4 seconds after it, a catch's 37.4 and a sack's 39.3, a snap 30.6 seconds after the one before (the rest of
   the league's 31.1 is the sims' extra incompletions and fouls); 61.2 snaps a side (the league's 60.5) and 10.8
   drives (10.3). On 12,000 games each, calibrated alike, the finals' key margins stay as they were (three 13.5%
   against 13.3%, seven 8.4% against 8.0%, ten 5.1% against 5.4%; the league's 15.2%, 7.9% and 4.5% in 2022-26)
   and the total spreads 13.1 (13.1; the league's 13.08 about the close). RUNOFF at 27.5 (27) met the league's 31.1
   seconds and 60.6 snaps a side, but only by running a run's and a catch's gaps half a second long, and a level
   side's snaps then stood too far from a hurrying side's (tests/test_the_nfl_sims_keep_the_leagues_tempo_by_the_
   score, behind 17 or more with five to ten minutes left): kept at 27. College keeps its clock. Still open: the
   extra incompletions (12.9% of snaps, 12.2%) and no-play fouls, and the drives' 5.7 plays (5.9).
   The fourth quarter's timeouts measured again the same day (scratch drill/league_q4to.py, 2021-26): after an
   in-bounds run or catch in the last three minutes the league's side with the ball calls one 14-15% of the time
   behind or level (1-7% with two or three minutes left, 9-21% at 61-90 seconds, 29-66% at 31-60, 72-73% in the last
   30), the sims' 38-50%; the other side calls one to keep time for its own turn when ahead or level (10-38%, the
   sims' never) and, behind, to get the ball back (80-83%, the sims' 86%). The league's table in the sims (6,000 games
   each, scratch clock2/late.py) left the late comebacks where they were (behind 4-8 from 121-180 seconds a
   touchdown 29.5%, before 29.3%, the league's 37.5% in 2022-26; behind 1-3 14.9%, 9.6%, 22.7%) while margins of
   three fell to 12.0% from 13.7% and of seven rose to 8.6% from 7.7%: held back again. The comebacks' gap is the
   late passing game's (2c), not the clock's.
   Measured again on 7 December (VERSION 25; scratch drives/explode.py, passes.py, passes_routed.py): the suite's
   match (4,000 games at four prices) runs 10.73 drives a side at 5.74 snaps a drive against the league's 10.34
   and 5.91 (2024-26), three-and-outs the same (21.0%, 21.1%), first downs a snap the same (0.295, 0.291), runs
   band for band the league's, and dropbacks end as the league's do (sacked 6.5%, 6.7%; picked 2.1%, 2.0%;
   incomplete 30.4%, 30.3%; caught 61.1%, 61.0%). Where they part is a catch's yards: the suite's match has no
   route chart, so every catch is the plain draw (his yards a catch times a gamma of shape 1.6 spliced to a
   lognormal tail), and it stops 1.1% of catches at or behind the line (the league's 4.6%) and leaves 18.0% at
   one to three yards (11.2%), with 36.6% at four to nine (40.7%): short catches that stall a drive. The routed
   draw (the route chart fixture, 1,200 games) is at the league's on both ends (4.8%, 12.1%), so the NFL's
   charted receivers are not it; the plain draw plays every college catch, an NFL receiver off the chart and
   every game the suite measures the NFL on. Built the same night (VERSION 26; engine/simgame PLAIN_STOP,
   PLAIN_STOP_YDS, PLAIN_K; tests/test_football_sims_stop_a_catch_at_the_line.py): a plain catch is stopped at
   or behind the line with the league's chance by the receiver's own yards a catch (under 8: 10.9%; 9.4: 5.1%;
   11.7: 2.5%; 14.6 and more: 1.9%; scratch drives/catchfit.py), for the league's stopped yards (a third at the
   line, the mean 1.8 behind it), and otherwise runs his yards a catch over the catches not stopped on a gamma
   body of shape 2.2 (the shape nearest the league's band by band for every group: the bands' error 16.7
   against the old draw's 94.4; catchfit2.py, catchfit3.py). On the suite's match (4,000 games): stopped 4.0%,
   one to three yards 12.1%; drives a side 10.60 (10.73 before, the league's 10.34), snaps a drive 5.83 (5.74,
   5.91), touchdown drives 22.7% (21.8%, 23.6%), punts 35.1% (36.0%, 35.5%), 20-yard plays a side 3.44 (3.72,
   3.53), finals by seven 8.0% (8.5%, the league's 7.9%), by three 13.2% (13.5%, within the noise). Left: four
   to nine yards still short of the league's (37% against 41%) and ten to nineteen over (35% against 30%), the
   body narrower than the league's; and college keeps its old draw, its margins at its market's 14.5 with it
   (with the NFL's fit they fell to 14.16), until its own play-level fit.
   Measured on 8 December, built and refused (a VERSION 27 that never shipped). The gap is the draw's, not the
   suite's receivers: over the league's own receivers (418 receiver-seasons with 30 or more catches, 21,695 catches,
   each at his own yards a catch; scratch drives/plainmix.py) the body of shape 2.2 from the line puts 36.0% of
   catches at four to nine yards (the league's 40.3%) and 34.2% at ten to nineteen (31.0%). A body starting a yard
   and a half past the line, of shape 1.6, fits the bands far better (error 11.3 against 20.6 on 2024-25, 22.2
   against 30.5 on 2026 held out; with the tail's spread at 0.80-0.88, 8.6-9.6 and 14.6-16.5; plainfit4.py,
   plainfit5.py), and on the suite moved four to nine yards to 40.1% (37.4%, the league's 40.7%) with the mean
   catch the same. But the suite's final margins about the close narrowed with it, 12.35 (12.40 with the longer
   tail) against the league's 12.54, which the plain draw as it is meets: the final score is the page's first
   promise, so the band fit waits until it can come with the margins kept (the short catches' extra first downs
   lengthen drives and even games out).
   Fourth and long in a side's own half, BUILT 8 December (the NFL VERSION 27 that shipped; engine/simgame GO_LONG and
   GO_SCORE refitted; tests/test_the_nfl_sims_go_for_it_by_the_score.py). GO_SCORE's one shift for every cell of a
   time and a lead sent a side down 9 or more in the fourth quarter (before its last five minutes) for it on fourth
   and 8 or more inside its own 25 in 25% of those spots (57 of 224), where the league's went 1 time in 58 (2024-26),
   and in the third quarter 4.9% against 1.4%, while the same sides went for it in the other half less than the
   league's (inside the 30 on fourth and five to seven, 64% against 94%). Fitted on the league's 8,765 fourth downs
   with GO_SCORE again (scratch go2/gofit3.py): a long fourth from the own 26-50 takes 0.79 of a positive shift,
   one inside the own 25 none; GO_SCORE then moved twice by the sims' own calls and smoothed. After: 0.5% inside the
   own 25 (third quarter 0.5%, the league's 1.4%), 78% inside the 30 (94%). On the suite's match at four prices
   (72,000 games each way, twelve seed blocks; scratch sticks/late3b.py and go2/big.sh, each price's own spread as
   env/side.py reads it): margins 12.48 about the price (12.45 before; the league's 12.54 about the close, give or
   take 0.23 on its 1,538 games), totals 13.00 (13.06; 13.08), margins of 3 13.4% (13.6%; about 14.4% at these
   prices) and of 7 8.0% (8.1%), snaps 61.2 and drives 10.66 a side (61.2, 10.65). The first read, 18,000 games on
   three blocks, said 12.53 against 12.44: a block's margin sd moves 0.1 either way, so a change of that size needs
   the twelve. Pooled over the four prices the margins read 12.93 against 12.73, which first looked like a side
   effect; the pooled figure carries the prices' own gaps (about 8.3 of variance), so it is not the league's figure.
   Both goal lines, the plain catch's body and each offence's day, BUILT 8 December (the NFL's VERSION 28;
   engine/simgame GO_GOAL, OWN_END, PLAIN_FROM and PLAIN_K, DAY_SD; tests/test_the_nfl_sims_play_both_goal_lines_
   like_the_league.py; scratch keys2/ for the league's and the sims' reads). The scoring mix, weighted to the suite's
   four prices (2024-26): the sims tried 0.53 field goals a team-game from 12 yards out or closer (the league's 0.39),
   0.097 from 1-4 out outside each half's last two minutes (0.058), scored 2.45 touchdowns (2.55) and gave up 0.042
   safeties (0.024), while their red-zone trips ended as the league's (inside the 20: touchdowns 56.5% and field goals
   30.3%, the league's 56.8% and 30.5%) and their scores alternated between the sides as the league's do (61.6% each).
   Close in, the sims went for it on fourth and one inside the 12 87% of the time and on fourth and two or three 41%
   (the league's 95% and 51%): GO_TABLE's last row read every fourth down under 30 out alike; GO_GOAL splits it at the
   12, each cell fitted so that with GO_SCORE's shift for each of the league's own fourth downs its goes come out as
   they were (keys2/glfit.py; on the league's own downs it reads within a few points in every band of distance and
   shift, keys2/glcheck.py). In their own end (2021-26, 4,673 snaps from the own 10 or deeper) the league throws 45%
   of its snaps from the 1-4 and 53% from the 5-10, its passer is sacked on 1.6% and 4.6% of dropbacks, and 17% of
   the sacks from the 5-10 are safeties; the sims' 59% and 60%, 7.8% and 6.1%, 47% (every sack that ran past the line
   was one): OWN_END leans the call, cuts the sack and lets a sacked passer go down short of the line. Measured as a
   real game is played, with the route chart every NFL game's file carries, VERSION 27's margins had come to 12.35
   about the price (the suite without charts 12.48): each offence's day at 0.04 (DAY_SD) puts them at the league's.
   The plain catch's body (no chart; a yard and a half past the line, shape 1.6: the band fit refused above) comes in
   with it. On 72,000 games each way (go2/big.sh, twelve seed blocks): with the charts, margins 12.46 (12.35), totals
   13.10 (13.00), margins of 3 13.4% (13.4%) and of 7 8.2% (8.2%); without, 12.48 (12.48), 13.05 (13.00), 13.8%
   (13.4%) and 8.2% (8.0%); safeties 0.019 a team-game, field goals from 1-4 out 0.089, touchdowns 2.48. Apart, each
   piece moved the margins of 3 by a few tenths either way between seed blocks (the goal row -0.3 to +0.45, the day
   -0.2, the own end +0.4 to +0.55): the three together hold them or raise them. Left: margins of 3 still short of the
   league's about 14.4% at these prices, the margin already off with five minutes left (level 4.7% of games, the
   league's 6.4%; by 4-6 16% against 11%; by 10 7% against 9%), and fourth and four or more inside the 12 gone for
   19% and 7% on the suite's harder spreads (the league's 15% and 3%). Read after (8,000 games, VERSION 28; scratch
   keys2/league.py, sims.py, zone.py): finals by three 14.1% and by seven 8.3% (the league's 14.4% and 8.3%), by one
   4.6% (4.2%), by ten 5.2% (4.2%). The gap starts in the first half: at the half the sims are level 7.6% of the time
   (6.4%) and a point apart 5.9% (3.7%), by three 11.9% (13.2%) and by seven 11.6% (12.9%), a first half's field goals
   against a side's touchdown. A lead for it: from the other side's 36-40 the sims kick 56% of their fourth downs
   and go for it 28% (the league's 48% and 38%; 2024-26, outside each half's last two minutes). Their 84% from 40-49
   yards (the league's 81%) is the suite's kickers' (an 86% kicker each, the league's 84.5%), not the curve's.
   BUILT the same day (the NFL's VERSION 29; engine/simgame GO_MID; tests/test_the_nfl_sims_play_both_goal_lines_like_
   the_league.py): GO_TABLE's row from 30 to 40 out, split at the 35 and fitted as GO_GOAL's (keys2/midfit.py). The
   league goes for it on fourth and five to seven 9% of the time from the 30-35 and 24% from the 36-40, on three or four
   39% and 59%. After: from the 31-35 the sims kick 74.6% and go 25.4% (the league's 74.0% and 25.7%), from the 36-40
   50.6% and 34.5% (48.2% and 37.6%; 55.6% and 28.3% before). On 72,000 games each way: with the charts margins 12.50
   (12.46), totals 13.15 (13.10), margins of 3 13.5% (13.4%) and of 7 8.2% (8.2%); without, 12.53 (12.48), 13.05
   (13.05), 13.6% (13.8%), 8.3% (8.2%). A point apart at the half 5.4% (5.9%; the league's 3.7%), level 7.8% (6.4%).
   GO_GOAL and GO_MID play regulation only: both are fitted on regulation's fourth downs, and in overtime GO_MID's
   extra goes from the 36-40 sent more games to a touchdown's end (by six 22.3% of the suite's overtimes, the test's
   ceiling 22%, the league's 11%); overtime keeps the table.
   Why, read the same day (keys2/half.py): a side's first-half points spread as the league's do one at a time (0 at
   the half 5.5% against 5.6%, a field goal 10.5% against 10.0%; the half carries 50.3% of the points, 50.5%), but a
   side's spread is narrower (6.66 and 6.28 points against 6.94 and 6.74) and the two run against each other less
   (-0.110 against -0.145), so halves meet: 10-10 2.7% of halves (1.8%), 13-14 1.5% (0.9%). That is 2h's tug over the
   clock (the sides' snaps -0.29 against -0.55): the shared tempo (PACE_SD) carries both sides together where the
   league's take the ball from each other. The fix is 2h's: a narrower shared tempo with each offence's day refitted.
   Measured and held the same day (scratch tug/tug.py, league_snaps.py). The league's side snaps 60.7 a game, 7.4
   against its own season and the opponent's (8.0 raw), the two sides -0.60 (2024-26; 2022-25 the same). The tempo at
   0.05 meets them (7.35, -0.54; 0.1's 8.1 and -0.28; 0.0's 7.1 and -0.64) with a passer's throws still 1.59 of their
   average, but it takes the totals' spread to 12.75 (13.05), and only the shared air gives it back: at 0.035 the
   totals 13.06 and margins 12.53 (72,000 games: 13.12 and 12.47, margins of 3 13.8%; with the charts 13.24 and
   12.46), the scores +0.04 together as the league's, but the two sides' yards a play then run together +0.17 (the
   league's +0.13; the test holds 0.10-0.17), and a half's level and one-point finishes barely move (7.8% and
   5.3%). The air is a shared efficiency;
   what the league shares beyond its tug is not that. Left at 0.1: the totals, margins and the sides' efficiency are
   the league's, the tug is not. Next to look at: what moves both sides' points together in the league with their
   snaps pulling apart (a game's possessions are shared; its kick returns, field position, weather on the kicks).
   The try for two, read again (8 December; scratch keys2/two.py, two3.py): the sims go for two on 2.1% of first-half
   tries, 7.2% of the third quarter's, 16.2% of the fourth's before its last five minutes and 19.8% in them; the
   league's 2024-26 1.9%, 7.8%, 21.2% and 23.7% (2,600 regulation tries after the first half). TWO_CHART is 2021-26's,
   and the league has gone for two more since: behind by 8 after the six in the fourth 45% (the chart's 32%), by 9
   56% (48%), far behind (by 16-19) 50-100% of small cells the chart leaves at TWO_ELSE's 2%. For the next NFL
   VERSION: the chart refitted on 2024-26 where its cells hold 20 or more tries, 2021-26's elsewhere.
   BUILT the same day (the NFL's VERSION 30; scratch keys2/twocells.py, twofit2.py, twoq3.py, sdcheck.py, otcheck.py;
   tests/test_the_nfl_sims_end_close_games_like_the_league.py). A cell holds 2024-26's share where it has 20 tries or
   more, else 2021-26's where that has 5 or more, kept when 0.05 or more and two or more went for two. The thin cells
   the old chart left at 2% come in as the league calls them: behind by 13 in the fourth 15 of 15, by 16-18 58-100%,
   ahead by 4 late 8 of 10 (all cells of the classic two-point chart). Outside the chart, the league goes for two
   1.6-2.9% of the time in each window (2024-26), so TWO_ELSE stays 0.02. On the suite's match (72,000 games on two
   seed blocks, the old chart then the new): the fourth's windows 15.7% and 19.8% to 20.2% and 23.1% (the league's
   21.2% and 23.7%), tries for two 0.19 a side-game to 0.23 (0.224); finals by three 13.65% to 14.0% (the league's
   14.4%), by six 6.15% to 6.65% (6.7%), by one 5.0% to 4.75% (4.2%), by five 4.75% to 4.1% (4.9%: a side ahead by 4
   after the six now goes for the 6); with the route charts on, three 13.5% to 13.95%, six 6.1% to 6.55%. The
   margin's spread holds (12.50 and 12.49 to 12.43 and 12.52; the league's 12.54), overtime comes a touch more often
   (6.0% to 6.3%; 5.7%) and ends by six 21.1% of the time (20.6%; 48,000 games). The third quarter goes for two 9.9%
   of the time (the league's 7.8%; the old chart's 7.1%), each cell's share the league's: the sims' scores after a
   six land behind by 2 and ahead by 1, 5 and 12 more often than the league's (1.7% of the window's tries behind by 2
   against 1.1%, ahead by 1 1.3% against 0.7%), so the old chart's match there was two misses meeting. Next: why the
   sims' third-quarter scores sit there (the field goals before the half, 2c).
2c. The NFL's key numbers, the rest of the way (three 13.1% against the league's 15%, seven 8.4% against 7.7%,
   with the try for two, overtime, the kicks and the half's clock the league's). A first half still ends a point or
   two apart 8.2% of the time (the league's 6.4%): a side's half still holds a few more field goals (0.96 against
   0.91), and a drive that stalls between the 31 and the 40 tries the long kick 44% of the time (the league's 37%);
   the drives themselves are the league's (10.81 a side-game, the league's 10.81). The league's 15% counts overtime
   under its old rule, when a touchdown on the first possession won it (59% of those games ended by three; 48% under
   the rule since 2025): in regulation the league's games end by three 11.6% of the time, the sims' 9.5%. Two parts
   remain. Before the last
   five minutes the sims' margins are already off: level 5.0% of games with five left (the league's 6.2%), by three
   9.0% (9.5%), by 1-2 7.8% (6.5%). And the two-minute drill: the league's passers complete 56% behind late but for
   11.6 yards a catch (the sims' 10.8), so at the league's completion rate the sims' late comebacks fell short (a
   touchdown on 18% of the drives of a side 4-8 behind, the league's 31%); the late catch keeps its odds until a
   catch's yards against a deep defence are measured.
   Measured on 3 December, with each offence's day (VERSION 17): margins land on three 13.2% and on seven 8.2% (12,000
   games of the suite's match), and a first half ends a point or two apart about 7%. The late game, a side behind 1-8
   (2021-26): its passers complete 55.8% in the last two minutes for 11.6 yards a catch, the sims' 63.3% for 10.6, the
   same 5.8 yards a dropback, but between 5:00 and 2:01 the league's side behind 4-8 gains 12.0 yards a catch and 6.83 a
   dropback (10.9 and 6.31 in the first three quarters; the defence ahead plays soft) and converts 41.5% of its third
   downs and 48.8% of its fourth, the sims' 10.3, 5.87, 36% and 41%: its drives that start 3-5 minutes out end in a
   touchdown 42.7% of the time (2-3 minutes out 41.1%, 1-2 25.4%), the sims' about 29%, 26% and 17%, from the same start
   (its own 29, 133-142 seconds left). The clock is not the cause: a side behind's snaps in the last 5:00 take 17.3
   seconds against the league's 17.2. The league's late timeouts (after an in-bounds play, holding one or more): the
   side behind 1-3 calls one 5% of the time with 91-120 seconds left, 16% at 61-90, 43% at 31-60 and 72% in the last 30
   (behind 4-8 7, 21 and 66%; level 2, 9, 29 and 73%), and the side ahead by a score calls one 33, 36, 31 and 28% of the
   time (ahead by 4-8 14, 24 and 11%; level 48, 48, 49 and 25%) to keep time for its own turn; the sims' side behind
   calls one after every in-bounds play from 100 seconds (70% of those plays, the league's 22%). Tried and held back:
   those timeouts (the gaps then the league's within a second: 20.9 seconds after an in-bounds play, 17.1 out of
   timeouts, 9.3 with one, the league's 20.0, 17.0 and 9.6) with the soft defence's longer catches (x1.2 from 5:00,
   x1.12 in the last two minutes) and the drill's fewer (catch odds against x1.5 with no route charted) took the 3-5
   minute drives to 37% touchdowns, but on 8,000 other games margins of seven rose to 8.2% from 7.7% and of three fell
   to 12.2% from 12.4%. Next: a third and a fourth down against the soft defence (the catch to the sticks), then those
   together. The soft defence's catches alone (from 5:00 to 2:01, by the score behind: PREVENT_YDS, VERSION 18) were
   built the same day; the timeouts and the last two minutes' catch rate stay held back.
   Built on 7 December (VERSION 25; tests/test_the_nfl_sims_late_drives_reach_the_sticks.py; scratch sticks/late3.py
   and league_conv.py, the league 2021-26 counted as the sims are): in the last five minutes a side behind 1-8 is
   caught short of the sticks on 15% of its third-down catches outside the red zone with ten or fewer to go from 5:00
   to 2:01 and 18% in the last two minutes (23% in the first three quarters); the sims' 27% and 32% (31% early, where
   their third downs convert at the league's rate all the same, 39.6% against 40.2%). Such a catch runs to the sticks
   PREVENT_STICKS (0.45) of the time there: short 15% and 17%, third downs from 5:00 to 2:01 46% (the league's 44% and
   43% by band, about 39% before), in the last two minutes 39% (the league's 39% and 42%, 35% before). The last two
   minutes' catches were the league's in yards a dropback but not in their make-up (behind 4-8: 63% for 10.3 yards, the
   league's 54% for 11.6; behind 1-3 65% for 11.0, the league's 58% for 11.7), so the clock ran on: they now run on
   DRILL_YDS (1.08) times outside the red zone and the game's drill catches less often (HURRY_ODDS 1.3): 59% for 11.0
   and 60% for 11.8. Measured on the suite's match (64,000 games on two seed blocks, the same games with and without):
   drives behind 4-8 from one to five minutes out scored a touchdown 32.5% and 32.1% of the time (29.9% and 30.0%
   without; the league's 36%), margins of seven 7.7% and 8.0% (8.1% and 8.4%; the league's 7.9%), of three 13.6% and
   13.5% (13.2% and 13.5%; 15.2%); the kick of a side level or behind 1-3 still comes with 8 seconds left (the league's
   9) and half its plays one to three minutes out are runs (52%, the league's 50%). Measured and left: the run to the
   sticks alone (0.3, 5:00 to 2:01 only; no change in the touchdowns or the finals), the drill's catch odds alone
   (fewer catches end more drives on downs: 42% against the league's 25%), and playing for the kick from closer in or
   later (DRILL_FGD 40, DRILL_CLOCK 100, DRILL_LEAN 0.4: a side behind 1-3 from two to three minutes out still scores
   a touchdown on 10-13% of its drives, the league's 21% on 89 drives; over the last five minutes its 13.5% is the
   league's 12.5%). Still apart: a side behind 4-8's drives end on downs more often than the league's (33% against
   25-34%) and score less (32% against 36%), the last two minutes' third downs behind 4-8 (39% against 42%).
   Measured on 8 December (evening, VERSION 30; scratch ideas/stall/stall.py and half_fg.py, the league's 2024-26
   regular seasons band-weighted as the suite, the sims' suite at four prices): the long kick from the 31-40 is the
   league's. On fourth down there, in regulation outside each half's last two minutes, the league goes 34.4%, kicks
   58.5% and punts 7.2% (910 plays), the sims 31.1%, 60.4% and 8.5% (6,000 games); the sims punt on fourth and one or
   two from the 36-40 4-10% of the time, where the league never does, and kick 68.5% on eight or more from there (the
   league's 62.1%). In the first half's last two minutes the league kicks 79.7% from the 31-40 and goes 15.9% (115
   plays), the sims 71.0% and 23.2%: fewer long kicks before the half, not more. A side's first half tries 1.12 field
   goals (the league's 1.10): outside its last two minutes 0.80 (0.75), the excess from drives that stall 13-20 yards
   out (0.176 against 0.150) and 1-12 out (0.192 against 0.181); in them 0.32 (0.36), short of the league's kicks of 58
   yards or more as the half ends (0.010 against 0.027). Why they stall there (scratch ideas/stall/zone_downs.py, 13-20
   yards out outside each half's last two minutes, a game): the fourth down's call is the league's (go 20.9% against
   19.2%, kick 79.0% against 80.8%) and so is each third down's conversion by its distance (1-2 to go 65% against 65%,
   3-6 48% against 48%, 7 or more 24% against 25%); the sims reach the zone a little more often (2.90 first downs
   there against 2.76) and their early downs leave longer thirds (third and 1-2 0.26 a game against 0.32, 7 or more
   0.73 against 0.69). Nothing built: the next look is the early downs' gains in the compressed field (13-20 out),
   then the half's last long kick.
   The early downs (scratch ideas/stall/early.py, ZONES=1; regulation outside each half's last two minutes): on first
   down the league throws less the nearer the goal, 46.1% from its own half, 45.2% from 31-50 out, 41.6% from 21-30,
   39.9% from 13-20, 33.1% from 6-12 and 26.6% from 1-5; the sims throw 50.4-50.8% everywhere from their own half to
   the 6 and 42.3% from 1-5 (their only field term is ytg <= 3). Second down is the league's already (54.1-59.1% against
   54.5-59.1%, 38.4% and 39.5% from 1-5), its lean carrying the distance. The calibration holds each passer's attempts
   to his projection (`lean`), so the throws go elsewhere, and each man's touchdown chance is pulled to the board's
   (_pull_td): the props' means are held, and the miss is in the game's shape (a first-down run near the goal, the
   red-zone stalls above). Built the same evening (the NFL's VERSION 31; tests/test_the_nfl_sims_run_more_near_the_
   goal_on_first_down.py): FIRST_ZONE moves a first down's log-odds to throw by the yards to the goal (-0.24 from the
   own half, -0.28 from 31-50, -0.43 from 21-30, -0.49 from 13-20, -0.79 from 6-12, -0.85 from 1-5), the passers'
   attempts held to their projections as before. On the suite's match the first down's share falls from 49% to 37%
   from the 6-12 and 29% inside the 5, each zone and second down the same few points from the league's (the suite's
   passers throw a little more than the league's). Its throws inside the 5 then came on the league's downs (first down
   31% of them, the league's 28%, 40% before), and the throw with no route there, already caught a little more often
   than the league's, scored 49.0% of the time on 4,077 throws where the league's score 45.4-45.8%: the NFL's takes its
   own odds from 5 yards and in now (ODDS_GOAL_LINE 1.8 against ODDS_GOAL's 1.55; college keeps its), scoring 45.3%
   and caught 49.9% (the league's 52%) on 4,204. Its calls start where they settle (DROP_START): an NFL side's lean
   settles (ten calibration rounds of 600 games, the suite at four prices) above its dropback share's log-odds by
   0.046 plus 0.0255 a point of its expected margin (the favourite runs late), where DROP_LEAN's start (0.35 below)
   left it 0.39 short on average (0.22 before FIRST_ZONE); three or four rounds stopped short of it, and a back's
   share solved from the last round's games (which ran more than the board's) came out short, a lead back projected
   for 19 of 26 carries getting 16.6 (tests/test_sim_game's board check, its 10% band). And a back's share was solved
   as if his games gave him his share of the runs, where they give a lead back less (REST_LEAD late in a blowout,
   BACK_SD's swing) and the backs behind him more: under production's calibration he got 18.2, and 16.6 with his
   second back at 5.25 against 5 when both were projected past the side's runs; each round the share is solved past
   his games' carries against his share's promise now (RUN_GAP, the ratio held to 0.8-1.25): 18.96, and 17.15 and
   4.58 (each about 9% short) when both are (tests/test_the_nfl_sims_give_each_back_his_projected_carries.py).
   College keeps DROP_LEAN and its solve. On 32,000 games against the same games without any of it (seeds 5,100,000
   on) the scoring and the key numbers hold: 2.44 touchdowns a side (2.46; the league's 2.55; the calibration holds
   the points to the prices, and a point is 0.109-0.110 of a touchdown either way), 2.04 field goals tried (2.04);
   finals by three 13.8% (13.9%; 14.4%), six 6.7% (6.75%; 6.7%), seven 8.25% (8.2%), overtime 6.05% (6.2%; 5.7%).
   The red zone's stalls are not this: 13-20 yards out first downs still reach the zone 2.90 times a game (the
   league's 2.76), third and 1-2 0.255 a game (0.316) and 7 or more 0.739 (0.687), first-half field goals tried from
   there 0.175 (0.150). The early downs' throws there end differently (scratch ideas/stall/early_gains.py, first down
   13-20 out outside each half's last two minutes, the suite with the route chart's fixture, a dropback not scrambled):
   the league's are caught 64.6% of the time, fall incomplete 30.3% and are sacked 3.8% (5.3% from 21-50 out: the
   compressed field's quick throw), the suite's 60.2%, 31.4% and 6.6% (6.4% from 21-50); their catches gain 10 yards
   or more on 17.6% of the dropbacks (the league's 11.1%) and 6 or fewer on 19.8% (31.3%). Second down's are the same.
   The next look: the compressed field's sack and short throw, then the half's last long kick.
   Measured the same evening (scratch ideas/stall/drop_zones.py and drop_dist.py, regulation outside each half's last
   two minutes, the suite with the route chart's fixture): the compressed field's sack is the downs' sack. The
   league's passers are sacked on 4.6-4.9% of their first-down dropbacks (2.5% at first and goal from the 1-2), 5.3-5.7%
   on second down, and on third 7.0% at one or two to go, 9.2% at 3-6, 10.7% at 7-10 and 9.5% past ten; their throws
   are caught on 62-65% of first downs at seven or more to go, 60-62% of second downs and 48-54% of third. The sims'
   are sacked 5.8-6.6% on every down and caught 59-60%, 56-60% and 58-59%. Their third downs convert as the league's
   all the same (tests/test_the_nfl_sims_call_third_and_fourth_down_like_the_league.py): the league's third-down catch
   is thrown to the sticks and reaches them, the sims' falls short as often as on any down, and the two misses cancel.
   Built the same night as the NFL's VERSION 32 (tests/test_the_nfl_sims_play_third_down_like_the_league.py; scratch
   ideas/stall/third_fit.py): SACK_DOWN takes a dropback's sack chance by the down (third and fourth by the distance),
   scaled so a passer's sacks over a game stay his own (2.48 a side against 2.46 on 32,000 games; unscaled, 2.58);
   CATCH_DOWN a throw's odds against the catch (first and second down 0.9, third 1.13, 1.26, 1.37 and 1.10 by the
   distance); and STICKS3 (0.15) of a third or fourth down's catch short of sticks short of the goal, 15 or fewer to
   go, is made at them (a side behind by 1-8 in the last five minutes keeps PREVENT_STICKS, its own; with both its
   catches there fell short 12% of the time, the league's 15%). On the suite with the route chart's fixture: sacked
   4.6-5.1% on first down, 5.3-5.5% on second, 7.2%, 9.0%, 10.2% and 9.1% on third; caught 68-69%, 65-68% and 62%,
   61%, 59% and 65%; third downs convert 62.5%, 46.2%, 32.0% and 17.7% (the league's 63.9%, 46.9%, 32.0% and 16.9%;
   63.2%, 49.4%, 34.4% and 15.7% before); the first three quarters' third-down catch falls short of the sticks 23% of
   the time (the league's 22.9%; 31% before).
   Without the sticks the conversions fell 1-2 points short (with the sack table before its scaling: 62.2%, 45.7%,
   30.2% and 15.6%), and at 0.3 they ran past (34.9% and 20.5% at 7-10 and 11 or more). On 32,000 games against the
   same games without it: completions 22.5 a side (22.4), touchdowns 2.46 (2.44), field goals tried 2.05 (2.04),
   punts 3.70 (3.68); finals by three 13.9% (13.8%; the league's 14.4%), six 6.9% (6.7%; 6.7%), seven 8.0% (8.25%;
   7.9%), overtime 5.9% (6.05%; 5.7%). The run test's 800 games (tests/test_the_nfl_sims_run_like_the_league.py)
   read a second back's yards a carry at 0.915 of his own on it, past the 7% band, where two other blocks of 2,400
   games gave 0.968 and 0.989 (VERSION 31's 0.972 and 0.986): chance, at about 2% a back over 800 games; the test
   plays 2,400 now.
   Read after, by the zone (scratch ideas/stall/drop_zones.py and half_fg.py, VERSION 32 against 31): third down's
   sack and catch now hold in the compressed field too (6-12 yards out sacked 9.2% and caught 50.9% a throw, the
   league's 8.7% and 51.6%, 6.4% and 55.2% before; 13-20 out 8.3% and 59.6%, the league's 8.9% and 59.8%, 6.3% and
   62.9% before). Still apart: a third-down catch from 6-12 out scores 42% of the time (the league's 52%; 45% before),
   and the first half outside its last two minutes tries 0.82 field goals a side (the league's 0.75; VERSION 30's
   0.80), the excess from 13-20 out (0.186 against 0.150) and 1-12 (0.202 against 0.181); over a game the tries hold
   (2.05 against 2.04). The half's last long kick, measured and left: from 41 yards out or more (a try of 58 or
   longer) in the first half's last two minutes the league kicks 0.027 a side-game, the sims 0.008-0.010; half of
   them good, it is worth about 0.03 points a side.
   Read again on 9 December (scratch ideas/stall/drop_zones.py, VERSION 32 with the route chart): the 6-12 shortfall is
   third down's alone. There the sims catch as often as the league (0.441 a dropback against 0.443) but land more of
   it short (0-6 yards 0.174 against 0.154; 10 or more without the score 0.017 against 0.005) and less in the end zone
   (0.186 against 0.231), while early downs from 6-12 score as the league's do (0.236 against 0.227). A throw's depth
   comes from the receiver's route and never from the down, and the league throws for the end zone on third down
   there; a third down caught short becomes a short kick, so the same cause may carry some of the first half's 1-12
   excess. Worth about 0.04 touchdowns a side-game, inside a total the market's number sets and finals by 3, 6 and 7
   already within a point of the league's: left measured, not built.
2e. Closed on 3 December: the NFL's total and margin spread as the league's about the closing lines (each offence's day
   and the game's shared air, the last entry above: the total 13.06 against the league's 13.08, the margin 12.61 against
   12.54, a side 9.07 against 9.06).
2f. The NBA's margins have the league's spread but not its tails, and the two sides run together too much. The league's
   2024-26 games (3,693, each side against its own season and the opponent's, home court in): a side's points spread
   11.9 about that, the two sides' surprises run together +0.25 (points a possession +0.15; a game's possessions
   swing 4.9 against the two seasons'), and the margin's kurtosis is 3.39, its share past 3 sds 0.62% (a normal
   curve's 3.0 and 0.27%; the season averages' own error pulls both toward normal, so the league's own are fatter).
   The sims' (the suite's match at p_home 0.55, 0.64, 0.80): a side 11.4-11.6, together +0.39-0.41 (points a
   possession +0.27; possessions 4.5), margin sd 12.6 with kurtosis 2.87 and 0.27% past 3 sds, games 31 or more apart
   1.5-3.7% (the league's 6% at its own spreads). RUBBER (each point of lead off the leader's shooting, to 25) holds
   the margin's sd at the 12.5 the sims price by (Rules.wp_sd), and it is what ties the sides and thins the tails.
   Tried: capped at a 12-point lead, sd 14.0, kurtosis 3.28, together +0.30, 31+ 5.3%; 0.008 capped at 12, sd 12.1,
   kurtosis 3.11, together +0.46; 0.003 to 25, sd 14.2, kurtosis 3.02. Which is right turns on the margin's spread
   about the closing spread, which only the box's NBA closes can give (the board fits its own margin sd there, not
   published): at 12.5 the band stays and the tails want another mechanism (garbage time's benches running a big lead
   on); at 13.5 or more the 12-point cap is the league's in every number above. Since 7 December each basketball
   league's sim pass measures that spread once a day off the tape's last pregame prices (engine/simclose: the
   margin's and the total's sd, kurtosis and misses of 20 or more about the close) and the heartbeat carries it
   (`closes` on simgame_nba, simgame_cbb and simgame_wnba). The WNBA and college basketball share
   RUBBER and would be measured the same way.
   Read on 7 December: the NBA's 229 games this season land 13.36 from the closing spread (kurtosis 3.01) and 17.65
   from the closing total; college's 360 land 12.28 (2.81) and 16.2. Built the same day (engine/simcourt
   LEAGUE_VERSION 7; tests/test_basketball_sims_spread_like_their_closes.py), the suite's match at three prices, 3,000
   games each: the NBA's pull stops at a 14-point lead (RUBBER_CAPS; 13 overshot, 13.69): the margin 13.46, kurtosis
   3.28, games 31 or more apart 5.1% (2.8% before), the total as it was (18.88). College plays its own pace (PACE_SD
   0.042: a game's possessions about 0.31 times their mean, the league's 0.33, 2g) and a lighter pull (CBB_RUBBER
   0.002): the margin 12.45 (kurtosis 3.06), the total 16.03 (11.06 and 15.00 before). A college side's own shooting
   night was tried first and the pull took nearly all of it back (a night of 0.065 moved the margin 11.24 to 11.61
   while the total ran to 17.26). Each league's Rules.wp_sd is now its sims' margin (the NBA's 13.5, college's 12.5).
   Open: the NBA's total spreads 18.88 against the closes' 17.65 (1.5 of its sample's error), and the league's
   possessions swing more than the sims' (0.23 against 0.19), so a wider pace would only widen it: something in the
   league's games pulls a running total back that the sims lack. Re-read at 500 games before building anything.
2g. Basketball's side nights. Each side's night from deep and on the glass is in (3 December, the entry above). Still
   to build: the night's whistle (a side's free throws run with the other's +0.22 in the NBA and +0.30 in college; the
   sims' none), college's pace (a game's possessions move 0.33 times their mean in the league, 0.21 in the sims; the
   NBA's 0.23 and 0.19; college's BUILT 7 December, 2f), and an NBA starter's minutes back to the league's 0.167 of
   themselves (the sims' 0.197), his rates carrying their own night. The whistle and the NBA's pace add to the total's
   spread, which the NBA's closes already find too wide (2f), so they wait.
   The starter's minutes read again on 8 December and left (scratch nbamin/league.py, league2.py, sims.py, sims2.py):
   the league's 2025-26 starters (28 minutes or more over their last 15) swing 0.183 of their own recent mean, the
   sims' 0.199 on the suite's match at two prices; but what the props read already spreads as the league's, each
   stat's variance over its mean against the league's less the noise of a 15-game mean (about 7%): points 2.74 and
   2.81 (the league's 2.98 and 2.79 by band of the mean), rebounds 1.11-1.37 (1.13-1.33), assists 1.13-1.14
   (1.10-1.24), threes 1.05 (1.09). A narrower minute moves the props only with a rate night put back beside it,
   which brings them where they are; the record's rebounds and assists read wide on 81 lines, where a count's ties at
   its 10th and 90th make misses rarer than one in ten. Nothing to build.
   College's whistle measured on 8 December, built and held (scratch whistle/league.py, sims.py, means.py;
   engine/simcourt WHISTLE, empty). In college's 2023-26 regular seasons (22,511 games, each side about its own
   season's and the opponent's, log), a side's free throws tried move together with the other's +0.27 (+0.21 a
   possession) and its fouls +0.39 (+0.31); the sims' +0.02 and -0.01. One draw a game moving both sides' fouls alike
   (the shooting fouls by zone and the fouls away from the shot) at a log spread of 0.16 gives +0.22 and +0.22 (0.08
   +0.07 and +0.04; 0.12 +0.14 and +0.13), but a side's free throws then spread 0.48 of their mean (0.43 without, the
   league's 0.40 with its season averages' own error in it), and the level is short first: every man drawing fouls at
   the league's rate (his free throws 0.33 a try) gets a side 15.9 free throws and 15.6 fouls a game, calibrated (the
   league's 19.4 and 17.0 in 2024-26; the engine's own check on 2 December read 18.7 and 16.9 on a stand-in slate):
   7.2 fouls on a shot, 6.8 away from it (5.5 personal, 1.4 loose), 1.4 offensive and 0.2 take fouls, so the free
   throws want about a sixth more fouls on a shot (NCAA_FOUL_Z) before the whistle is fitted. The total's spread
   would move little: an extra foul turns a possession's point into about 1.44, so a shared 0.16 adds about 0.1 to
   the total's sd (16.03; the closes' 16.2). Held because turning it on plays every kept college game again
   (college's LEAGUE_VERSION), and college's 8 went live this afternoon with its read due at 40 games (the low lean):
   after that read, set WHISTLE['cbb'] near 0.16 with the level checked against the board's own players. The NBA
   waits on its total (2f). The level's step, read the same evening (league-rate drawers, calibrated, 3,000 sides a
   try): the shooting fouls by zone x1.2 give 18.8 free throws and 16.9 fouls a side, x1.3 20.6 and 17.6, x1.2 with
   the fouls away from the shot at 0.095 19.75 and 17.9; about x1.23 on NCAA_FOUL_Z (1.433 to 1.76 of the NBA's) with
   the fouls away from the shot as they are (0.082) meets 19.4 and 17.0, points held by the calibration (73.1-73.9).
   With the whistle's own lift (its draw's mean is about 1.013), x1.22.
2h. Football's snaps a side. The NFL's two sides' snaps run together -0.29 in the sims against the league's -0.55
   (2022-25 regular seasons, each team's game against its own season and the opponent's), a side's snaps move 0.136 of
   themselves against 0.126, and a side that throws more than it runs varies its throws 0.216 of their average against
   0.202 and its carries 0.29 against 0.256: the game's shared tempo (PACE_SD) carries the two sides together where the
   league's tug over the clock pulls them apart. By the arithmetic, taking out a shared part of about 12 snaps squared
   (what PACE_SD's 0.1 makes) leaves about the league's 0.124 and -0.55. The tempo carries part of the total's spread,
   so each offence's day and the air would be refitted with it (2e). College's run the other way: its snaps move 0.142
   and together -0.35, its sims' 0.129 and -0.30 (a wider tempo of its own is the one to try).
2i. The NBA's rotation by the score (measured on 3 December, not built). Calling garbage time earlier brings the
   starters' minutes by the final margin onto the league's (their miss 0.019 to 0.010 of the minutes), but it over-feeds
   the men who play 10-20 minutes in blowouts; in close fourth quarters the sims give the bench 28 of the 60
   player-minutes. How the league splits a close fourth between its starters and its bench needs the stints (who is on
   the floor when), which the box scores do not carry.
2j. A shooter's night (NBA, measured on 3 December): a rotation man's makes from three rise with his tries (a
   made-on-tried slope of 0.44 on a 0.37 rate; the sims' 0.35 on 0.36), so his makes spread 1.14 times their mean
   (the sims' 1.05), while his tries are steadier than chance (1.04; the sims' 1.18, each shot's spot drawn afresh).
   Both together: a night that lifts his make rate and leans his tries with it, on a shot selection held steadier
   than each shot's own draw (a make drawing the next three alone spread his tries 1.31).
   Tried and NOT BUILT on 8 December (scratch nba3/league.py and sims.py, the same arithmetic both sides). The
   league's 2023-26 regular seasons by a man's threes tried over his last 15 (24 minutes or more in them), tried
   var/mean, made var/mean, made-on-tried slope on the rate: 2-4 a night 1.13, 1.23, 0.42 on .351; 4-6 1.04, 1.14,
   0.43 on .368; 6-9 0.98, 1.10, 0.45 on .376. The sims (version 7, the suite's match at two prices): 4-6 1.17, 1.05,
   0.36; 6-9 1.20, 1.05, 0.36. One near-normal night a man, leaning his share from three (0.22, a log spread) and
   lifting his make rate from three (0.13), both mean-kept, his two-or-three calls read off an even sequence (the
   golden ratio's step), fits the pool (tried 1.04, made 1.17, slope 0.43) but splits by volume the wrong way: 4-6
   tried 0.93, made 1.10; 6-9 tried 1.15, made 1.24, wider than today's 1.05 against the league's 1.10, on the
   shooters whose threes are bet most. No shared night fits the league's slope and spread together: the slope's
   excess over the rate is 0.56 of the makes' excess over a coin in the league, and a shared draw gives at most 0.49
   (half of 1 over the tries' var/mean). The rest is tries that answer makes, or a man's role drifting against his
   own 15-game mean, which inputs read fresh each day already carry. Next, if it is tried again: steadier tries for
   the high-volume shooters alone (their attempts move least in the league), and the sims' attempts a night (var/mean
   1.35 against the league's 1.27, 1.22 for the 6-9 shooters), before any night.
2k. A starter's early exit (NFL and college). BUILT 3 December (engine/simgame QB_EXIT, QB_PULL and
   BACKUP_DAY; the NFL's VERSION 19, college's 20; tests/test_football_sims_lose_a_starter_now_and_then). In the 2022-25 regular seasons (the weekly stats), a club's
   usual passer who threw in a game threw under 20% of its throws in 1.3% of his games, under 40% in 2.6%, under 60%
   in 4.1% and under 80% in 6.8%, about half of them in games decided by 17 or more and his side nearly always the one
   behind (benched or hurt, not rested). The sims' passer never leaves: under 40% of his throws 0.1% of the time,
   under 60% 2.2%, from the game's own swings alone. A bet on him stands once he plays, so his overs are a little
   shorter than the sims say and his alternate overs shorter still; about 6.5% of starts ending at a time drawn
   evenly through the game would match. It needs each side's second passer in its roster (the depth chart's, as the
   if-he-sits version reads it) and his own day after the starter leaves. Receivers and backs leave too, a little
   (a receiver at a fifth of his catches or fewer 3.1% of his games, the sims' 0.9-1.6%; a back 1.0%, the sims'
   0.1%), and their teammates take their share without a new man.
   Receivers and backs BUILT 7 December (the NFL's VERSION 21: engine/simgame SKILL_EXIT, SKILL_SWING, Match.exits,
   _exit_keep; tests/test_football_sims_lose_a_receiver_now_and_then). Measured again on men with eight games or more:
   a four-catch receiver ends at a fifth of his catches or fewer in 2.5% of his games and at a fifth of his targets in
   1.5% (the sims' 1.8% and 0.8%), a twelve-carry back at a fifth of his carries in 1.2% (0.3%), while their spreads
   game to game (catches 1.10 times their mean, targets 1.20, carries 1.98) were the sims' already (1.11, 1.25, 1.96).
   So the exits come with each man's own swing narrowed: a receiver leaves 2.5% of his games and a back 3.5%, at a
   time drawn evenly through regulation, and the NFL's target swing is 0.05-0.2 (the shared 0.1-0.3) and a back's 0.18
   (0.25). On the suite's match (8,000 games): the receiver's tails 2.3% and 1.4%, the back's 0.9%, spreads 1.13, 1.26
   and 2.05 (at 6% and 3.5% with the old swings the tails were 3.4% and 1.0% but the catches spread 1.28). A back's runs
   go to the other backs, never the passer (a side's last back stays in); the calibration hands each man back what his
   own exits cost him (to the first order: on fixed shares the lead back's carries fell 0.4-0.9% against a predicted
   1.0%, his backup's rose 0.4-2.7% against 2.6%). The weekly stats hold no row for a man who played without a target
   or a carry: in 2026's snap counts 1 of 354 four-catch receivers' games and 2 of 233 twelve-carry backs' games, which
   would put the league's tails a touch higher (2.3% and 1.3% counting them in 2026, 2.0% and 0.9% without); too few to
   refit on. College's, measured the same day off its play-level player stats (2022-25, men with eight games or more):
   a four-catch receiver at a fifth of his catches 1.8% of his games (catches spread 1.15), which its sims already pass
   (2.8%, spread 1.13, no exit: none added); a twelve-carry back 1.5% with his carries spread 2.33, its sims' 0.3% and
   1.99. So a college back leaves 5% of his games (1.5% and 2.34 on the suite's match at -3 to -21; 4% gave 1.3% and
   2.24, 6% 1.8% and 2.44), its swings the shared ones (college's VERSION 22). Its receivers' short games, more often
   in the sims than in the league, were read again on 7 December and left as they are: their catches spread as the
   league's (1.14 of their mean against 1.15), and the play-level data names a target on too few throws to say which
   games a receiver played (its four-catch receivers come out at a fifth of their mean targets in 46% of their games),
   so a game he caught nothing in is mostly missing from it. Counted only where he caught a ball or carried it, as
   the data sees him, the sims' short games come 2.3% (2.7% in every game) against the league's 1.8%: the rest, half a
   percent of his games at a catch or none, lies below any line a book posts for such a receiver.
   Closed on 8 December (scratch cfbrec/league_bands.py, sims_bands.py, nfl_bands.py, nfl_sims_bands.py): the gap is
   the mix of receivers, not the sims. "A fifth of his mean" is no catches under a five-catch mean and one catch
   from five to ten, so the share turns on where the men's means sit. The league's four-catch receivers are mostly
   4-5 a game (5,418 of its 9,551 games), the suite's match's mostly 5-6. By the mean, college's league against its
   sims (every game): 4-5 0.7% against 0.9%, 5-6 4.4% against 3.8%, 6-7 1.6% against 1.1%, 7-10 0.8% against 0.7%;
   weighted to the league's mix the sims come 1.7% against its 1.8%. The NFL's, read the same way to check the
   receivers' exits built on 7 December: 4-5 1.5% against the sims' 1.5%, 5-6 4.9% against 4.8%, 6-7 2.0% against
   2.1%. Nothing to build in either league.
3. Football's team efficiency into the sims: the NFL's first, then college's with the advanced team stats.
4. The sim lane's share of the box. The box has one core at a load of about 3.5, and the lane runs below every build,
   so an NBA game's 10,000 sims take about nine minutes of the clock. Tonight's NBA games wait behind college
   basketball's sixty, which leaves pages on older lines. On 3 December the lane got its own clock (launch.SIM_CLOCK_S):
   it no longer sits idle through a half-hour board sweep between runs (on 2 December it sat from 23:14Z to 23:42Z,
   and only two of the night's eleven NBA games were played again before the first tip).
