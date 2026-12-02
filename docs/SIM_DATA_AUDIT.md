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
| NFL (engine/simgame, engine/simgameboard, engine/simroutes) | each man's share of the targets and carries, his yards a catch and a carry, the kicker; the board's projections and touchdown chances | the last games' profile and pass/run lean; weather; injuries, the questionable quarterback played both ways | the route chart's targets; corners on receivers |
| College football (engine/simgame on college logs) | shares and yards off the college logs; the board's projections | the profile; weather; the conferences' availability reports | none: the college chart names no route, side or depth |
| NBA, college basketball, WNBA (engine/simcourt, engine/simcourtboard) | minutes and when in the game he plays, shot zones and spots and his make rates (nba_shots, cbb_shots), free throws, rebounds, assists, steals, blocks, turnovers a minute, foul trouble; since today, a man the board does not price plays to his own points, rebounds, assists and threes a minute | pace, ball security, offensive glass, effective shooting allowed, back-to-backs (the board's tape) | one number for the defence: the effective shooting it allows, on every shot |
| NHL (engine/simrink, engine/simrinkboard) | ice time, shot attempts by location with expected goals, finishing, power-play units, blocks, hits, penalties | lines and pairs, the goalies (saves above expected), shots for and against, back-to-backs | the goalie only |

## In our database already, not yet in the sims

No new source is needed for any of these: the tables are filled every night.

1. **Basketball's passer-to-scorer pairs** (`nba_shots.assist`, `cbb_shots.assist`: who set up every make). This is
   the NBA's quarterback-receiver chemistry. Today the engine picks the passer by each man's general assist rate,
   whoever is shooting; with the pairs, a point guard's assists follow the men he really feeds, and a same-game parlay
   of a passer's assists and his scorer's points is counted together the way those two games really move.
2. **Basketball defence by zone** (`nba_shots` by `opponent`: each defence's shots allowed at the rim, in the paint,
   from mid-range, the corner three and above the break, and the make rates it allows at each). This is the NBA's
   who's guarding who. Today every shot meets the same single number.
3. **Hockey's passer pairs and defence by location** (`nhl_shots.assist1`, `assist2`, and the opponent column: line
   chemistry, and each defence's attempts allowed by location, an expected-goals-against map). Today the defence
   enters only as shots on goal against.
4. **Football's team efficiency** (`team_units`: expected points and success rate by pass and run for each offence
   and each defence, explosive plays, third downs, red-zone touchdowns, short, intermediate and deep targets). It feeds
   the game reports' matchup reads but no sim: the sims set each offence only from the market's implied points.
5. **Basketball's referee crews** (`game_officials`, each final's crew). A crew's foul and free-throw rate could set the
   night's whistle; it needs tonight's assignments, which the league posts on the morning of the game (a new read).

## New sources worth adding

- **College football's advanced team stats** from collegefootballdata.com, on the key we already hold: expected points
  per play by down and field position, havoc, line yards and explosiveness. These are the college sims' answer to the
  NFL's route charts.
- **NBA lineups** (five-man units on and off the floor): these need the play-by-play's substitutions, which we do not
  store today.
- **NHL line matchups** (who plays against whom; the home side's last change): from the shift charts we already read
  for the lines.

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

## The order I would build next

1. Basketball defence by zone and passer pairs (the data is in hand). Each is measured on the same replay of real
   nights (each player's sim line against what he did) before it ships.
2. Hockey's pairs and defence map.
3. Football's team efficiency into the sims: the NFL's first, then college's with the advanced team stats.
4. The sim lane's share of the box. The box has one core at a load of about 3.5, and the lane runs below every build,
   so an NBA game's 10,000 sims take about nine minutes of the clock. Tonight's NBA games wait behind college
   basketball's sixty, which leaves pages on older lines.
