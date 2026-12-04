"""Historical database — local SQLite store for both sports.

A single dependency-free (stdlib ``sqlite3``) store that persists the raw
material for real model training and backtesting:

  * ``games``            — one row per game with context (scores, spread,
    total, roof/park, surface, weather);
  * ``player_game_logs`` — one row per (player, game, market) with the stat
    value, the atomic unit the projection/backtest walk forward over;
  * ``ingest_log``       — an audit trail of what was ingested and when.

The database grows every season: ingestion is idempotent (``INSERT OR
REPLACE`` on natural keys), so re-running a season overwrites rather than
duplicates. Query helpers turn the store back into the ``entries`` shape the
backtest and ML trainers consume, so training runs off persisted history
instead of re-hitting the network.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "history.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
    sport TEXT, season INTEGER, period TEXT, game_id TEXT,
    home TEXT, away TEXT, home_score REAL, away_score REAL,
    spread REAL, total REAL, roof TEXT, surface TEXT, temp REAL, wind REAL,
    extra TEXT,
    -- KICKOFF DATE (YYYY-MM-DD). Every source already ships it and this
    -- table has always thrown it away, because `period` was assumed to
    -- BE the date. That holds for the daily sports and not for football,
    -- where a period is a week — and a harvest keyed by a calendar date
    -- then cannot join a bet keyed by a week. `engine/gamecal.py` names
    -- that exact failure and works around it locally; the ledger's
    -- closing-line lookup had no such workaround, so no NFL bet could
    -- ever be given a close (measured 2026-09-06, three days before the
    -- first Week 1 kickoff). This column is the join both of them
    -- needed. Nullable: the daily sports do not have to backfill it,
    -- since for them `period` already is this value.
    date TEXT,
    PRIMARY KEY (sport, season, period, game_id)
);
CREATE TABLE IF NOT EXISTS player_game_logs (
    sport TEXT, season INTEGER, period TEXT, game_id TEXT,
    player TEXT, team TEXT, opponent TEXT, position TEXT, home INTEGER,
    market TEXT, value REAL,
    PRIMARY KEY (sport, season, period, game_id, player, market)
);
-- COLLEGE GRADES ON ESPN'S BOX SCORE (2026-11-14; Ethan, answering RUN_NEXT
-- 00e "grade college on ESPN's box score, the one the books settle on?":
-- "yes"). A final box score's numbers for a college game, kept past its
-- provisional rows (engine/boxsettle): the play file's rows for the same game
-- take them when it lands, and again after every backfill, so a re-pull never
-- puts the play file's number back (boxsettle.apply_box_values).
CREATE TABLE IF NOT EXISTS box_values (
    sport TEXT, season INTEGER, period TEXT, home TEXT, away TEXT,
    player TEXT, team TEXT, market TEXT, value REAL,
    PRIMARY KEY (sport, period, home, away, player, market)
);
-- THE GAME LOGS' GENERATIONS (engine/logcache, 2026-11-09). Every row added
-- to, taken from or changed in player_game_logs counts one more for its
-- sport and season, here, in the same transaction, whoever writes it. The
-- kept game-log reads key on these instead of counting the index entries of
-- the rows they read (4.65 seconds for the NHL's 556,969 on the box at 03:05
-- on 9 November). The '~epoch' row is a random number drawn when the table
-- is made, so counts that start again in a fresh table never match old ones.
--
-- NO CONSTRAINT A WRITE CAN TRIP. SQLite runs a trigger's statements under
-- the conflict policy of the statement that fired it, so under the logs' own
-- INSERT OR REPLACE an "INSERT OR IGNORE" here would REPLACE the row and
-- start its count again at one (measured: five writes left it at 1), and a
-- NOT NULL column met by a row with no season would abort the box score's
-- write. So no column is NOT NULL, a sport and season's row goes in only
-- when it is not there (NOT EXISTS, matched with IS), and the count moves by
-- a plain UPDATE.
CREATE TABLE IF NOT EXISTS log_generations (
    sport TEXT, season INTEGER, gen INTEGER DEFAULT 0,
    PRIMARY KEY (sport, season)
);
INSERT INTO log_generations (sport, season, gen)
    SELECT '~epoch', NULL, abs(random())
    WHERE NOT EXISTS (SELECT 1 FROM log_generations WHERE sport = '~epoch');
CREATE TRIGGER IF NOT EXISTS log_generations_insert AFTER INSERT ON player_game_logs BEGIN
    INSERT INTO log_generations (sport, season, gen) SELECT NEW.sport, NEW.season, 0
        WHERE NOT EXISTS (SELECT 1 FROM log_generations
                          WHERE sport IS NEW.sport AND season IS NEW.season);
    UPDATE log_generations SET gen = gen + 1 WHERE sport IS NEW.sport AND season IS NEW.season;
END;
CREATE TRIGGER IF NOT EXISTS log_generations_delete AFTER DELETE ON player_game_logs BEGIN
    INSERT INTO log_generations (sport, season, gen) SELECT OLD.sport, OLD.season, 0
        WHERE NOT EXISTS (SELECT 1 FROM log_generations
                          WHERE sport IS OLD.sport AND season IS OLD.season);
    UPDATE log_generations SET gen = gen + 1 WHERE sport IS OLD.sport AND season IS OLD.season;
END;
CREATE TRIGGER IF NOT EXISTS log_generations_update AFTER UPDATE ON player_game_logs BEGIN
    INSERT INTO log_generations (sport, season, gen) SELECT OLD.sport, OLD.season, 0
        WHERE NOT EXISTS (SELECT 1 FROM log_generations
                          WHERE sport IS OLD.sport AND season IS OLD.season);
    UPDATE log_generations SET gen = gen + 1 WHERE sport IS OLD.sport AND season IS OLD.season;
    INSERT INTO log_generations (sport, season, gen) SELECT NEW.sport, NEW.season, 0
        WHERE NOT EXISTS (SELECT 1 FROM log_generations
                          WHERE sport IS NEW.sport AND season IS NEW.season);
    UPDATE log_generations SET gen = gen + 1 WHERE sport IS NEW.sport AND season IS NEW.season;
END;
CREATE TABLE IF NOT EXISTS ingest_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sport TEXT, kind TEXT, detail TEXT, rows INTEGER, ts TEXT
);
-- PRESEASON, IN ITS OWN TABLE ON PURPOSE.
--
-- Ethan, 2026-08-14, after preseason opened: "we didn't recommend props or
-- anything like that." Nothing prices August and nothing here changes that
-- — this is the collection step that has to happen first, because the
-- reason we cannot model preseason is that we have never stored a snap of
-- it: `engine/sources/nflverse` keeps season_type REG at ingest, and
-- nflverse does not publish preseason player stats at all.
--
-- THE SEPARATE TABLE IS THE WHOLE SAFETY ARGUMENT. Every consumer of
-- `player_game_logs` reads it by (sport, season, period) and none of them
-- filter by season type, because until now none of them had to. Preseason
-- rows in that table would poison the roster page's "last seen", the
-- identity map's current club, the team-log charts, the projections and
-- every form window — silently, and in August, when a starter's series and
-- a half would land in the same average as a full September game.
--
-- Sharing a table and remembering to filter is a rule someone has to keep.
-- A different table is a rule the schema keeps for them.
CREATE TABLE IF NOT EXISTS preseason_player_logs (
    sport TEXT, season INTEGER, week INTEGER, game_id TEXT,
    player TEXT, team TEXT, opponent TEXT, position TEXT, home INTEGER,
    market TEXT, value REAL,
    PRIMARY KEY (sport, season, week, game_id, player, market)
);
-- Preseason FINALS, in the same quarantine as the box scores above.
--
-- Added 2026-08-14 for one reason: without an outcome column there is
-- nothing for the usage scan to be fitted AGAINST. `preseason_player_logs`
-- says a starting quarterback threw nine times; only this table says the
-- game ended 20-17, and a claim that resting starters moves a total is
-- untestable until both are on disk.
--
-- SAME ARGUMENT AS THE LOGS, one table down. Every consumer of `games`
-- reads it by (sport, season, period) and none filter by season type, so
-- an August exhibition landing in there would enter team ratings, the
-- form windows, the strength-of-schedule work and the moneyline backtest
-- — all of which would then be quietly averaging a game whose starters
-- left in the first quarter beside one that decided a division.
CREATE TABLE IF NOT EXISTS preseason_games (
    sport TEXT, season INTEGER, week INTEGER, game_id TEXT, date TEXT,
    home TEXT, away TEXT, home_score REAL, away_score REAL,
    completed INTEGER, venue TEXT,
    PRIMARY KEY (sport, season, game_id)
);
-- Who a player IS, as opposed to what he did in one game.
--
-- A SEPARATE TABLE, not a column on player_game_logs, for two reasons. An
-- id is a property of a person and would repeat identically across every
-- row that person ever generates — 306,355 NBA log rows for a few hundred
-- players. And the feed that knows the id is the box score, which we walk
-- once per game; writing it per stat row would multiply it by the number
-- of markets.
--
-- `headshot` is stored rather than built. ESPN's box score usually carries
-- the photo URL beside the athlete, and a URL a feed handed us cannot be
-- wrong the way a pattern reconstructed from an id can — the failure mode
-- this session has paid for three times.
CREATE TABLE IF NOT EXISTS player_assets (
    sport TEXT, player TEXT, espn_id TEXT, headshot TEXT, seen TEXT,
    PRIMARY KEY (sport, player)
);
-- Point-in-time sportsbook prices. This is what lets a backtest measure the
-- model against the number a bettor could actually have taken, rather than a
-- naive baseline. Historical API calls cost extra credits and a past price
-- never changes, so rows are keyed to be written once and reused forever.
CREATE TABLE IF NOT EXISTS odds_history (
    sport TEXT, taken_at TEXT, event_id TEXT, home TEXT, away TEXT,
    player TEXT, market TEXT, book TEXT,
    line REAL, over_odds INTEGER, under_odds INTEGER,
    commence_time TEXT,
    PRIMARY KEY (sport, taken_at, event_id, player, market, book)
);
-- Who started each game. The game-level models are dominated by starting
-- pitchers in MLB; without this the moneyline backtest replays every game
-- as bullpen-vs-bullpen (measured: Brier worse than the base rate).
CREATE TABLE IF NOT EXISTS game_starters (
    sport TEXT, season INTEGER, period TEXT, game_id TEXT, team TEXT,
    pitcher TEXT, throws TEXT,
    PRIMARY KEY (sport, season, period, game_id, team)
);
-- Home-plate umpire per game. Umpire zone size measurably moves strikeouts
-- and the run environment; profiles are computed from this table joined to
-- final scores and starter K logs.
CREATE TABLE IF NOT EXISTS game_umpires (
    sport TEXT, season INTEGER, period TEXT, game_id TEXT, umpire TEXT,
    PRIMARY KEY (sport, season, period, game_id)
);
-- Team-week aggregates from play-by-play: volume (plays), intent (PROE —
-- pass rate over expectation), efficiency (EPA per play, offense with
-- pass/rush splits and defense allowed), and neutral pace (seconds per
-- snap, game in the balance). The measured coaching/efficiency layer.
CREATE TABLE IF NOT EXISTS team_weeks (
    sport TEXT, season INTEGER, period TEXT, team TEXT,
    plays INTEGER, proe REAL,
    off_epa REAL, pass_epa REAL, rush_epa REAL, def_epa REAL, pace REAL,
    giveaways INTEGER, takeaways INTEGER, go4_opps INTEGER, go4_att INTEGER,
    go4_conv INTEGER, two_pt_att INTEGER, two_pt_conv INTEGER,
    lead_plays INTEGER, lead_pass INTEGER, trail_plays INTEGER, trail_pass INTEGER,
    PRIMARY KEY (sport, season, period, team)
);
-- Every calibration sweep, kept. "Are we getting better?" was
-- unanswerable: each run printed to a terminal and vanished, so a model
-- change could be evaluated on the forward bet record (see MODEL_ERAS)
-- but never on whether the PROBABILITIES improved — which is the thing
-- the change was actually trying to fix, and the thing that moves years
-- before a P&L sample gets large enough to say anything.
--
-- One row per market per run. `code` is the git SHA, so a jump in ECE
-- can be tied to a commit instead of a memory.
CREATE TABLE IF NOT EXISTS calibration_runs (
    ts TEXT, code TEXT, sport TEXT, market TEXT,
    n INTEGER, brier REAL, ece REAL,
    base_rate REAL, skill REAL, hedged REAL,
    bins TEXT, note TEXT,
    PRIMARY KEY (ts, sport, market)
);
CREATE INDEX IF NOT EXISTS idx_calib_runs
    ON calibration_runs (sport, market, ts);
CREATE INDEX IF NOT EXISTS idx_odds_hist_lookup
    ON odds_history (sport, market, player, taken_at);
CREATE INDEX IF NOT EXISTS idx_logs_lookup
    ON player_game_logs (sport, market, player, season, period);
CREATE INDEX IF NOT EXISTS idx_games_lookup
    ON games (sport, season, period);
-- A DAY'S GAMES WITHOUT ITS SEASON (2026-11-07). Every daily sport's bet
-- locates its day as `sport=? AND period=?` (ledger._hist_where), and the
-- settle pass asks the games table about it once per open bet per pass:
-- is his team's game final, is it in play, is the day in. `season` sits
-- between the two in the index above, so each of those walked the sport's
-- every stored season. This makes each one a lookup.
CREATE INDEX IF NOT EXISTS idx_games_period
    ON games (sport, period);
-- The context joins below key on (sport, period, ...), which is NOT a prefix
-- of either table's primary key — those lead with season. Without these,
-- SQLite falls back to matching on sport alone and re-scans the whole
-- context table once per log row. Measured on a six-season MLB history:
-- one platoon-split call went from >10 minutes to under two seconds. The
-- ordinary cost of holding more history is disk; this was the cost of
-- holding it in a shape the queries could not use.
CREATE INDEX IF NOT EXISTS idx_starters_team
    ON game_starters (sport, period, team);
CREATE INDEX IF NOT EXISTS idx_starters_game
    ON game_starters (sport, period, game_id);
CREATE INDEX IF NOT EXISTS idx_umpires_game
    ON game_umpires (sport, period, game_id);
CREATE INDEX IF NOT EXISTS idx_logs_period
    ON player_game_logs (sport, market, period, player);
-- Joining a player's game log to ANOTHER market's log for the same game —
-- strikeouts to outs, so a rate and the length it was recorded over come
-- from one start rather than from two averages that never met. Both
-- indexes above lead with (sport, market) and then player or period, so
-- the game_id lookup had nothing to use and the join degraded to a scan
-- of the whole table per outer row. SQLite sometimes rescues that with an
-- automatic transient index, which is why it is fast on some databases
-- and hangs on others; the planner's choice depends on statistics an
-- un-ANALYZEd file does not have. This makes it deterministic.
CREATE INDEX IF NOT EXISTS idx_logs_game
    ON player_game_logs (sport, market, game_id, player);
-- WHO, without caring WHAT. Every index above leads (sport, market, …),
-- because the model reads one market at a time. The SITE does not: the
-- player search, the profile head's team lookup, and the head-to-head
-- (versus/opponents_of) all ask "everything on this man" — WHERE sport
-- AND player, no market — and with nothing to use they degraded to
-- scanning the sport's whole partition per query. Measured on a
-- 2,030,400-row fixture: an NFL head-to-head 501ms → 111ms, a CFB
-- name-prefix search 81ms → 5ms — and that is on a dev box with fast
-- disk; the droplet's one core is where Ethan felt it (2026-09-01:
-- "the versus button takes a long time to load"). season+period ride
-- along so "most recent appearance" ordering comes straight off the
-- index.
CREATE INDEX IF NOT EXISTS idx_logs_player
    ON player_game_logs (sport, player, season, period);
-- AND THE SAME TWIN FOR THE QUOTES, for the same reason.
--
-- `idx_odds_hist_lookup` above leads (sport, market, player, taken_at),
-- because the pricing models read one market at a time. The MEASUREMENTS
-- do not: `engine.injurylag` asks "every quote on this man around the
-- moment his status changed" — sport and player and a time window, no
-- market — and with nothing to use, that degrades to the primary key,
-- which leads (sport, taken_at). Scanning a sport's whole 48-hour
-- partition, every player and every book, once per injury filing.
--
-- Ethan, 2026-09-19, twice: `homecheck.py data` ran thirteen minutes,
-- then five more after the first fix bounded the time. The bound was
-- right and still not enough, because a range over (sport, taken_at)
-- is every quote we took that day. This is the index that makes it a
-- handful of rows.
CREATE INDEX IF NOT EXISTS idx_odds_hist_player
    ON odds_history (sport, player, taken_at);
-- WHEN WE LEARNED IT, which is a different fact from what we learned.
--
-- Ethan, 2026-09-07, on the data a winning model needs: "News timing.
-- Injuries, inactives, quarterback changes, weather, each timestamped.
-- The value is not knowing, it is knowing before the soft books move."
--
-- The injuries page has read ESPN's keyless league feed since 2026-08-10
-- and keeps only the CURRENT board: `espninjuries.current_rows` holds the
-- newest filing per player and the older ones are dropped on the next
-- pull. That is right for a page and useless for timing. A designation
-- that appeared at 11:04 and a designation that has stood for three days
-- are the same row, so "did the soft books move after this filing, and
-- how long did they take" cannot be asked at all.
--
-- One row per (sport, player, status, posted_at), which is one row per
-- EVENT: a player moving Questionable to Out writes a second row rather
-- than overwriting the first, because that move is the news.
-- `first_seen` is OUR clock and is written once — an INSERT OR IGNORE,
-- never a REPLACE, or every pull would reset the stamp to now and the
-- column would measure nothing but the last refresh.
--
-- `posted_at` is the feed's own stamp and can be empty; the two are kept
-- apart deliberately. The gap between them is the feed's lag, and the
-- gap between `first_seen` and a price move in `odds_history` is the
-- one the edge lives in.
CREATE TABLE IF NOT EXISTS injury_events (
    sport TEXT, player TEXT, team TEXT, status TEXT,
    posted_at TEXT, first_seen TEXT, injury TEXT, pos TEXT,
    PRIMARY KEY (sport, player, status, posted_at)
);
CREATE INDEX IF NOT EXISTS idx_injury_events_seen
    ON injury_events (sport, first_seen);
-- THE UNITS, per team-week and side of the ball (engine/gamescan).
-- Ethan, 2026-09-24: rank "the defenses and offenses and ... where
-- exactly in the defense and offense is good and bad". SUMS, not
-- averages, so a blend across weeks and seasons is exact; the reader
-- divides. `side` is 'off' (what this team's offense did) or 'def'
-- (what its defense allowed); `opp` is the other team that week.
CREATE TABLE IF NOT EXISTS team_units (
    sport TEXT, season INTEGER, period TEXT, team TEXT, side TEXT, opp TEXT,
    plays INTEGER, epa REAL, success REAL,
    dropbacks INTEGER, pass_epa REAL, pass_success REAL, pass_expl INTEGER,
    rushes INTEGER, rush_epa REAL, rush_success REAL, rush_yds REAL, rush_expl INTEGER,
    sacks INTEGER, hits INTEGER,
    third_att INTEGER, third_conv INTEGER, rz_drives INTEGER, rz_tds INTEGER,
    short_tgt INTEGER, short_yds REAL, mid_tgt INTEGER, mid_yds REAL,
    deep_tgt INTEGER, deep_yds REAL,
    PRIMARY KEY (sport, season, period, team, side)
);
-- HOCKEY SHOTS (2026-10-03, Ethan: "the opposing goalie, the shot quality,
-- the power play role"). One row per shot attempt from the league's
-- play-by-play: where it came from, what kind, at what strength, and
-- whether it went in. engine/nhl/xg.py fits expected goals on these.
-- WHO REFEREED EACH GAME (engine/officials, 2026-10-17): the crew, off the
-- game summary the basketball ingest already reads. Kept so a crew's
-- effect can be measured against the closing total once a season of
-- closes is stored (refcheck.py answered the NFL's: none).
CREATE TABLE IF NOT EXISTS game_officials (
    sport TEXT, game_id TEXT, date TEXT, name TEXT, role TEXT,
    PRIMARY KEY (sport, game_id, name)
);
CREATE INDEX IF NOT EXISTS game_officials_name ON game_officials (sport, name);
CREATE TABLE IF NOT EXISTS nhl_shots (
    game_id INTEGER, event_id INTEGER, date TEXT, season INTEGER,
    team TEXT, opponent TEXT, shooter_id TEXT, shooter TEXT,
    goalie_id TEXT, goalie TEXT, kind TEXT,
    x REAL, y REAL, dist REAL, angle REAL, shot_type TEXT, strength TEXT,
    empty_net INTEGER, rebound INTEGER, rush INTEGER, is_goal INTEGER, period INTEGER,
  assist1 TEXT, assist2 TEXT, t INTEGER, pulled INTEGER,
    PRIMARY KEY (game_id, event_id)
);
CREATE INDEX IF NOT EXISTS nhl_shots_date ON nhl_shots (date);
-- The charts read one shooter's or one goalie's season (engine/nhl/charts,
-- engine/role): by name, so the name is indexed rather than every shot
-- of three seasons read to find his (2026-10-14).
CREATE INDEX IF NOT EXISTS nhl_shots_shooter ON nhl_shots (shooter, season);
CREATE INDEX IF NOT EXISTS nhl_shots_goalie ON nhl_shots (goalie, season);
-- The matchup view's league-wide sums (engine/matchview), one season at a time.
CREATE INDEX IF NOT EXISTS nhl_shots_season ON nhl_shots (season, kind);
-- CARRIES (2026-10-13, Ethan, with the NFL's carry chart for Josh Allen at
-- the Rams: "a carry chart exactly in the screenshot for every player").
-- One row per run: the hole it hit (NFL play-by-play's run_location and
-- run_gap; college plays carry none, so ''), how far it went, where it
-- started and how it ended. engine/carries.py fills it and builds the
-- chart from it. Keyed like `games` (a season's period and game) plus the
-- league's play id.
CREATE TABLE IF NOT EXISTS carries (
    sport TEXT, season INTEGER, period TEXT, game_id TEXT, play_id TEXT,
    date TEXT, player TEXT, player_id TEXT, team TEXT, opponent TEXT, home INTEGER,
    position TEXT, jersey TEXT, qtr INTEGER, clock TEXT, down INTEGER, distance INTEGER,
    yardline_100 INTEGER, yards REAL, hole TEXT, scramble INTEGER, td INTEGER,
    fumble INTEGER, fumble_lost INTEGER, first_down INTEGER,
    PRIMARY KEY (sport, season, period, game_id, play_id)
);
CREATE INDEX IF NOT EXISTS carries_player ON carries (sport, player, season);
CREATE INDEX IF NOT EXISTS carries_season ON carries (sport, season);
-- THE LEAGUE'S RUSHING TRACKING NUMBERS as nflverse publishes them
-- (nextgen_stats/ngs_rushing): one row per player-week, week 0 the season
-- line, running backs past the league's ten-carry minimum. Read by the
-- carry chart for rushing yards over expected; never estimated.
CREATE TABLE IF NOT EXISTS ngs_rushing (
    season INTEGER, week INTEGER, season_type TEXT, player_id TEXT, player TEXT, team TEXT,
    attempts INTEGER, yards REAL, tds INTEGER, expected_yards REAL, ryoe REAL,
    ryoe_per_att REAL, eight_box REAL, time_to_los REAL, efficiency REAL,
    PRIMARY KEY (season, week, season_type, player_id)
);
-- TARGETS (2026-10-13, Ethan, with the NFL's route chart for Sam LaPorta
-- against the Cardinals: "We can add route charts for wr and shit too").
-- One row per pass thrown to a player, off the NFL play-by-play: how far
-- past the line it was thrown (air yards) and to which third of the field,
-- caught or not, the yards after the catch, touchdowns and interceptions.
-- `route`, `coverage` and `shell` are the league's own charting from the
-- participation file where nflverse publishes it (through 2025; '' after);
-- `charting` is FTN's per-play words (screen, play action, contested,
-- drop, created, not catchable). engine/targets.py fills it and builds the
-- route chart from it. Keyed like `carries`.
CREATE TABLE IF NOT EXISTS targets (
    sport TEXT, season INTEGER, period TEXT, game_id TEXT, play_id TEXT,
    date TEXT, player TEXT, player_id TEXT, team TEXT, opponent TEXT, home INTEGER,
    position TEXT, jersey TEXT, qtr INTEGER, clock TEXT, down INTEGER, distance INTEGER,
    yardline_100 INTEGER, air_yards REAL, side TEXT, complete INTEGER, yac REAL, yards REAL,
    td INTEGER, interception INTEGER, first_down INTEGER, route TEXT, coverage TEXT,
    shell TEXT, charting TEXT,
    PRIMARY KEY (sport, season, period, game_id, play_id)
);
CREATE INDEX IF NOT EXISTS targets_player ON targets (sport, player, season);
CREATE INDEX IF NOT EXISTS targets_season ON targets (sport, season);
-- PASSES (2026-10-13, Ethan: "Yes do all of them"): the quarterback's
-- chart, the route chart turned round. One row per dropback that ended in
-- a throw, a spike or a sack (`kind`), off the same NFL play-by-play: air
-- yards and the third of the field, complete or not and to whom, the
-- yards, the yards after the catch, touchdowns, interceptions, a hit on
-- him, nflfastR's completion probability for the throw (`cp`), and FTN's
-- charting words (play action, screen, out of pocket, throwaway, should
-- have been picked, drop, blitz). engine/passes.py fills it and builds
-- the chart from it. Keyed like `carries`.
CREATE TABLE IF NOT EXISTS passes (
    sport TEXT, season INTEGER, period TEXT, game_id TEXT, play_id TEXT,
    date TEXT, player TEXT, player_id TEXT, team TEXT, opponent TEXT, home INTEGER,
    position TEXT, jersey TEXT, qtr INTEGER, clock TEXT, down INTEGER, distance INTEGER,
    yardline_100 INTEGER, kind TEXT, air_yards REAL, side TEXT, complete INTEGER, yards REAL,
    yac REAL, td INTEGER, interception INTEGER, first_down INTEGER, receiver TEXT,
    receiver_id TEXT, hit INTEGER, fumble_lost INTEGER, cp REAL, charting TEXT,
    PRIMARY KEY (sport, season, period, game_id, play_id)
);
CREATE INDEX IF NOT EXISTS passes_player ON passes (sport, player, season);
CREATE INDEX IF NOT EXISTS passes_season ON passes (sport, season);
-- KICKS (2026-10-14, Ethan's list: "Yes do all of them"). Every field
-- goal and extra point off the same NFL play-by-play read: the distance,
-- made, missed, blocked or aborted, the quarter, the clock, the score and
-- the game's roof, surface, temperature and wind. engine/kicks.py.
CREATE TABLE IF NOT EXISTS kicks (
    sport TEXT, season INTEGER, period TEXT, game_id TEXT, play_id TEXT,
    date TEXT, player TEXT, player_id TEXT, team TEXT, opponent TEXT, home INTEGER,
    position TEXT, jersey TEXT, qtr INTEGER, clock TEXT, kind TEXT, distance INTEGER,
    result TEXT, score_diff INTEGER, roof TEXT, surface TEXT, temp REAL, wind REAL,
    PRIMARY KEY (sport, season, period, game_id, play_id)
);
CREATE INDEX IF NOT EXISTS kicks_player ON kicks (sport, player, season);
-- UFC FIGHT HISTORY (2026-10-14, Ethan's list: "Yes do all of them"). Every
-- bout a fighter on the card has had, off the ESPN records the fighter's
-- dossier is drafted from: the opponent, the result, how and when it ended,
-- the rounds scheduled and both fighters' numbers. Its own table so a dossier
-- a human reviewed is never re-drafted to add it. engine/ufc/history.py.
-- `ufc_fighters_read.facts` (2026-11-17) keeps the facts ESPN's athlete page
-- publishes (height, reach, stance, the day born) as JSON, for the fighter's
-- page: kept here, not in the dossier file another process writes.
CREATE TABLE IF NOT EXISTS ufc_fights (
    fighter TEXT, fighter_id TEXT, comp_id TEXT, event_id TEXT, date TEXT, opp TEXT, opp_id TEXT,
    result TEXT, method TEXT, rnd INTEGER, clock TEXT, secs REAL, rounds INTEGER, division TEXT,
    ssl INTEGER, ssa INTEGER, tdl INTEGER, tda INTEGER, kd INTEGER, sm INTEGER,
    o_ssl INTEGER, o_ssa INTEGER, o_tdl INTEGER, o_tda INTEGER, o_kd INTEGER, o_sm INTEGER,
    PRIMARY KEY (fighter, comp_id)
);
CREATE TABLE IF NOT EXISTS ufc_fighters_read (
    fighter TEXT PRIMARY KEY, fighter_id TEXT, fetched TEXT, fights INTEGER, facts TEXT
);
-- MLB PLATE APPEARANCES AND PITCHES (2026-10-13, Ethan: "Can we do a hit
-- tracker for mlb?"). One row per completed plate appearance off the
-- Stats API play-by-play, with the ball in play where there was one (exit
-- velocity, launch angle, distance, trajectory, where it landed), and one
-- row per pitch (type, speed, spin, where it crossed the plate, the zone,
-- the call). engine/mlb/charts.py fills both and draws the hit tracker
-- and the pitch chart from them. A pitch carries ids only; the names live
-- on the plate appearance.
CREATE TABLE IF NOT EXISTS mlb_pa (
    game_pk INTEGER, at_bat INTEGER, season INTEGER, date TEXT,
    batter_id INTEGER, batter TEXT, bat_side TEXT, pitcher_id INTEGER, pitcher TEXT,
    pitch_hand TEXT, team TEXT, opponent TEXT, home INTEGER, inning INTEGER, half TEXT,
    event TEXT, event_type TEXT, rbi INTEGER, pitches INTEGER, launch_speed REAL,
    launch_angle REAL, distance REAL, trajectory TEXT, hardness TEXT, location TEXT,
    coord_x REAL, coord_y REAL, play_id TEXT,
    PRIMARY KEY (game_pk, at_bat)
);
CREATE INDEX IF NOT EXISTS mlb_pa_batter ON mlb_pa (batter_id, season);
CREATE INDEX IF NOT EXISTS mlb_pa_pitcher ON mlb_pa (pitcher_id, season);
-- A chart finds a hitter or a pitcher by the name the page sends.
CREATE INDEX IF NOT EXISTS mlb_pa_batter_name ON mlb_pa (batter);
CREATE INDEX IF NOT EXISTS mlb_pa_pitcher_name ON mlb_pa (pitcher);
CREATE INDEX IF NOT EXISTS mlb_pa_season ON mlb_pa (season);
CREATE TABLE IF NOT EXISTS mlb_pitches (
    game_pk INTEGER, at_bat INTEGER, n INTEGER, season INTEGER, date TEXT,
    pitcher_id INTEGER, batter_id INTEGER, bat_side TEXT, inning INTEGER,
    pitch_type TEXT, speed REAL, spin REAL, px REAL, pz REAL, sz_top REAL, sz_bot REAL,
    zone INTEGER, code TEXT, balls INTEGER, strikes INTEGER,
    PRIMARY KEY (game_pk, at_bat, n)
);
CREATE INDEX IF NOT EXISTS mlb_pitches_pitcher ON mlb_pitches (pitcher_id, season);
-- ONE ROW PER MLB GAME, off the league's own schedule (2026-10-14, Ethan:
-- "do the first 7 page items"): the park it was played in, both clubs'
-- records as the schedule gives them, the final and, in October, the
-- series and the game of it. The hit page's game card reads it by game id
-- (engine/mlb/charts); the nightly fills it from the season schedule the
-- backfill already reads, so it costs no request of its own.
CREATE TABLE IF NOT EXISTS mlb_games (
    game_pk INTEGER PRIMARY KEY, season INTEGER, date TEXT, game_type TEXT, game_number INTEGER,
    home TEXT, away TEXT, home_score INTEGER, away_score INTEGER,
    home_w INTEGER, home_l INTEGER, away_w INTEGER, away_l INTEGER,
    venue TEXT, series TEXT, series_game INTEGER
);
CREATE INDEX IF NOT EXISTS mlb_games_season ON mlb_games (season);
-- HIS RUNS AND STOLEN BASES, GAME BY GAME (the same day): off MLB's own
-- game log for the hitter, which keys each game by its id, so a row joins
-- the hit page's game exactly (no name, no date, no doubleheader leg to
-- match). Filled by engine/mlb/charts.fill_bat from the log the nightly
-- slate build already reads for every hitter in a lineup; a hitter the
-- play-by-play has a game for that this table does not is read again.
CREATE TABLE IF NOT EXISTS mlb_bat_games (
    game_pk INTEGER, batter_id INTEGER, season INTEGER, date TEXT,
    runs INTEGER, sb INTEGER, cs INTEGER,
    PRIMARY KEY (game_pk, batter_id)
);
CREATE INDEX IF NOT EXISTS mlb_bat_games_batter ON mlb_bat_games (batter_id, season);
-- NBA SHOTS (2026-10-13, the shot chart): one row per field-goal attempt
-- and per free throw off the league's own play-by-play — where it was
-- taken (the legacy court coordinates, tenths of a foot from the basket),
-- made or missed, the kind of shot, its distance, the assist and the
-- block — named by the same game's box score. engine/nba/shots.py fills
-- it and draws the shot chart from it.
CREATE TABLE IF NOT EXISTS nba_shots (
    game_id TEXT, action INTEGER, season INTEGER, date TEXT, person_id INTEGER,
    player TEXT, team TEXT, opponent TEXT, home INTEGER, period INTEGER, clock TEXT,
    kind TEXT, made INTEGER, shot TEXT, descriptor TEXT, distance REAL, x REAL, y REAL,
    zone TEXT, area TEXT, assist TEXT, blocked INTEGER, quals TEXT,
    PRIMARY KEY (game_id, action)
);
CREATE INDEX IF NOT EXISTS nba_shots_player ON nba_shots (person_id, season);
CREATE INDEX IF NOT EXISTS nba_shots_name ON nba_shots (player);
CREATE INDEX IF NOT EXISTS nba_shots_league ON nba_shots (season, zone, made);
CREATE INDEX IF NOT EXISTS nba_shots_opp ON nba_shots (season, opponent, zone, made);
-- THE OPENING TIP (engine/nba/shots.fold_espn_tip, 2026-11-05): each final's
-- opening jump ball — the two men who jumped, one a club, and the club of
-- the third man the play names (who it went to, where the feed lists him;
-- engine/firstbasket checks that against who shot first before it trusts
-- it). First basket's team half reads who wins the tip by its jumpers.
CREATE TABLE IF NOT EXISTS nba_tips (
    game_id TEXT PRIMARY KEY, season INTEGER, date TEXT, home TEXT, away TEXT,
    home_jumper TEXT, away_jumper TEXT, third TEXT
);
CREATE INDEX IF NOT EXISTS nba_tips_season ON nba_tips (season, date);
-- COLLEGE BASKETBALL SHOTS (2026-11-13, the shot chart for college): the NBA's
-- rows exactly, off each Division I final's ESPN summary the results ingest
-- already reads (engine/sources/espnhoops.ingest_day), so they cost no fetch.
-- Kept apart from nba_shots because the league's own percentages in each zone
-- are every stored shot of the season: a college shot in the NBA's table
-- would move the NBA's, and the courts are not the same (a 12-foot lane, the
-- three-point line at 22 feet 1.75). engine/nba/shots.py fills and draws it.
CREATE TABLE IF NOT EXISTS cbb_shots (
    game_id TEXT, action INTEGER, season INTEGER, date TEXT, person_id INTEGER,
    player TEXT, team TEXT, opponent TEXT, home INTEGER, period INTEGER, clock TEXT,
    kind TEXT, made INTEGER, shot TEXT, descriptor TEXT, distance REAL, x REAL, y REAL,
    zone TEXT, area TEXT, assist TEXT, blocked INTEGER, quals TEXT,
    PRIMARY KEY (game_id, action)
);
CREATE INDEX IF NOT EXISTS cbb_shots_player ON cbb_shots (person_id, season);
CREATE INDEX IF NOT EXISTS cbb_shots_name ON cbb_shots (player);
CREATE INDEX IF NOT EXISTS cbb_shots_league ON cbb_shots (season, zone, made);
CREATE INDEX IF NOT EXISTS cbb_shots_opp ON cbb_shots (season, opponent, zone, made);
-- THE LEAGUE'S PASSING TRACKING NUMBERS (nextgen_stats/ngs_passing): one
-- row per player-week, week 0 the season line, passers past the league's
-- minimum — time to throw, completion % above expectation, aggressiveness
-- and air yards, as published. Read by the passing chart; never estimated.
CREATE TABLE IF NOT EXISTS ngs_passing (
    season INTEGER, week INTEGER, season_type TEXT, player_id TEXT, player TEXT, team TEXT,
    attempts INTEGER, completions INTEGER, yards REAL, tds INTEGER, ints INTEGER,
    time_to_throw REAL, cpoe REAL, aggressiveness REAL, intended_air REAL, completed_air REAL,
    air_to_sticks REAL, max_air REAL,
    PRIMARY KEY (season, week, season_type, player_id)
);
-- THE LEAGUE'S RECEIVING TRACKING NUMBERS (nextgen_stats/ngs_receiving):
-- one row per player-week, week 0 the season line, receivers and tight
-- ends past the league's five-target minimum — separation, cushion,
-- intended air yards and yards after the catch over expected, as
-- published. Read by the route chart; never estimated.
CREATE TABLE IF NOT EXISTS ngs_receiving (
    season INTEGER, week INTEGER, season_type TEXT, player_id TEXT, player TEXT, team TEXT,
    targets INTEGER, receptions INTEGER, yards REAL, tds INTEGER, separation REAL,
    cushion REAL, intended_air REAL, air_share REAL, yac REAL, expected_yac REAL,
    yac_over REAL, catch_pct REAL,
    PRIMARY KEY (season, week, season_type, player_id)
);
"""

GAME_COLS = ["sport", "season", "period", "game_id", "home", "away",
             "home_score", "away_score", "spread", "total", "roof", "surface",
             "temp", "wind", "extra", "date"]
LOG_COLS = ["sport", "season", "period", "game_id", "player", "team",
            "opponent", "position", "home", "market", "value"]
ODDS_HIST_COLS = ["sport", "taken_at", "event_id", "home", "away", "player",
                  "market", "book", "line", "over_odds", "under_odds",
                  "commence_time"]


#: Concurrency, and why this is not only a test concern.
#:
#: `database is locked` broke two files on the droplet mid-deploy
#: (test_gamebets, test_hr_engine) and almost certainly starved two more
#: into their 900s timeout (test_isotonic, test_ledger). The immediate
#: cause is that a test run on the live box shares these files with the
#: RUNNING SITE — the refresher journals while the suite reads.
#:
#: But the suite only made it visible. The same shape is live traffic:
#: the refresher writes the ledger while the settler grades and the
#: server answers /api/record off it. On the default journal mode a
#: reader and a writer cannot coexist at all, and the default timeout is
#: zero — so the loser raises instead of waiting.
#:
#: WAL lets readers carry on through a write, and a busy timeout makes
#: two writers queue rather than one of them failing. Thirty seconds is
#: chosen to ride out a build's write burst while still surfacing a real
#: deadlock as a failure rather than a hang.
#:
#: Both are per-connection PRAGMAs, except journal_mode, which is a
#: property of the FILE and persists once set — so the first connection
#: after this ships converts the database and every later one inherits
#: it. Wrapped because a read-only directory (or :memory:) refuses the
#: conversion, and that must not take down a caller that only wanted to
#: read.
#: Journal modes that are fine to be in. "wal" is what a file on disk
#: should be; "memory" is what `:memory:` always reports and is not a
#: fault. Anything else is a rollback journal, where a reader blocks a
#: writer and a writer blocks a reader.
OK_JOURNAL = ("wal", "memory")

#: What a write-ahead log is allowed to leave behind after it is reset,
#: in bytes. See the note in `tune`. 64 MB is comfortably more than one
#: cycle writes, so a healthy box never touches the ceiling, and far
#: less than the 610 MB this box reached on 2026-09-16.
WAL_SIZE_LIMIT = 64 * 1024 * 1024

#: One warning per process, not one per connection. `connect()` is called
#: from every build, every tool and every request path.
_JOURNAL_WARNED = False


def tune(conn) -> str:
    """Set WAL and the busy timeout. Returns the journal mode IN FORCE.

    THE PRAGMA'S RESULT IS THE ANSWER, and it was being thrown away.
    `PRAGMA journal_mode=WAL` is a request: it returns the mode the
    database ended up in, and when another connection holds the file it
    comes back "delete" — no exception, no error, just a different
    string. The old body ran it inside a bare `except ... : pass` and
    ignored the row, so a box that failed to enter WAL behaved exactly
    like one that succeeded, right up until the write lock started
    changing hands.

    That matters here more than it would elsewhere. In WAL a reader and
    a writer coexist; in a rollback journal they do not, and this box
    runs builds as concurrent subprocesses against one file. The
    difference between the two modes is the difference between a slow
    cycle and:

        sqlite3.OperationalError: database is locked

    which is what cfb_build, pm_build, the MLB results ingest and the
    NFL box scores were all dying on, every cycle, on 2026-09-15.

    Whether that was the cause there is a question for the box, not for
    this docstring. What is true either way is that the box could not be
    ASKED: nothing recorded which mode it was in. Now it says so, once
    per process, and only when the answer is wrong.
    """
    global _JOURNAL_WARNED
    mode = ""
    try:
        row = conn.execute("PRAGMA journal_mode=WAL").fetchone()
        mode = str((row[0] if row else "") or "").lower()
    except sqlite3.DatabaseError as exc:
        mode = f"unavailable ({type(exc).__name__}: {exc})"
    conn.execute("PRAGMA busy_timeout=30000")
    # AND A CEILING ON THE LOG ITSELF. `journal_size_limit` is what
    # SQLite offers for exactly this: whenever the write-ahead log IS
    # reset — a restart, or a genuine gap between readers — the file is
    # truncated back to this rather than left at whatever high-water mark
    # it reached. Without it a log that once hit 610 MB stays 610 MB for
    # the life of the file, and every reader pays to map it.
    #
    # NOT A FIX FOR THE GROWTH, and it must not be read as one. The log
    # grows because a checkpoint cannot rewind it while readers hold old
    # frames, and this box runs a live build every fifteen seconds on one
    # core, so a reader is essentially always alive. This bounds what a
    # reset leaves behind; `launch._checkpoint_wal` is what tries to earn
    # the reset, and says so out loud when it cannot.
    try:
        conn.execute(f"PRAGMA journal_size_limit={WAL_SIZE_LIMIT}")
    except sqlite3.DatabaseError:
        pass                     # older SQLite; the timeout above stands
    warning = journal_warning(mode)
    if warning and not _JOURNAL_WARNED:
        _JOURNAL_WARNED = True
        print(warning)
    return mode


def read_only(path=None) -> sqlite3.Connection:
    """A connection for READING one of this box’s databases, with none of
    `connect`’s schema work.

    `connect` runs its schema script and a column migration for every
    table on every call. That is right for a writer and it is pure cost
    for a reader — and on 2026-09-15 it was worse than cost: the droplet
    spent a night with cfb_build, pm_build, the MLB results ingest and
    the NFL box scores all failing on "database is locked", and the
    answer to a reader that needs one SELECT is not a sixth process
    taking DDL locks on the same file.

    A missing table raises here rather than being created, which is what
    a reader wants: a caller already treats a database it cannot read as
    "no answer", and silently creating the empty table turns "the
    database is not where you think it is" into "there is nothing in it".

    LIVES HERE RATHER THAN IN `ledger`, WHERE IT WAS BORN. Nothing in it
    was ever about the journal — `ledger.read_only` is now this function
    with the journal’s default path, and the second reader that wanted
    one (`potdbacktest`, against `history.db`) is what made the copy
    worth removing before it was made.
    """
    path = Path(path if path is not None else DEFAULT_DB)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    tune(conn)
    return conn


def journal_warning(mode: str) -> str:
    """The sentence for a journal mode, or "" when there is nothing to
    say. Split out from `tune` so the decision can be tested without a
    second process to contend with — forcing a real lock from inside the
    suite would be a test about process scheduling, not about this."""
    if str(mode).lower() in OK_JOURNAL:
        return ""
    return (f"  ⚠️  SQLite is in \"{mode}\" journal mode, not WAL — in this "
            f"mode a reader blocks a writer, and concurrent builds against "
            f"one file fail with \"database is locked\". Check for another "
            f"process holding {DEFAULT_DB}.")


#: Databases this PROCESS has already brought up to schema: resolved path
#: -> the `PRAGMA schema_version` it was left at. See `needs_schema`.
_SCHEMA_DONE: dict = {}


def needs_schema(conn, path, done: dict = None) -> bool:
    """Does this connection have to run the schema and the migrations?

    ONCE PER FILE PER PROCESS, not once per connection — and the
    difference is write locks. `connect` below and `ledger.connect` each
    run `executescript(SCHEMA)` and then a string of `ALTER TABLE ... ADD
    COLUMN` probes that are EXPECTED to fail, seven or eight of them,
    every single time anyone opens the database. A failing ALTER is still
    a write: SQLite takes the exclusive lock, discovers the column is
    there, and releases it. `CREATE TABLE IF NOT EXISTS` is the same
    story.

    On this box that is not free. The droplet runs its builds as
    concurrent subprocesses against one 3.5 GB file on a single core, and
    spent the evening of 2026-09-15 with cfb_build, pm_build, the MLB
    results ingest and the NFL box scores all dying on

        sqlite3.OperationalError: database is locked

    every cycle, through a 30-second busy timeout, in WAL. WAL lets a
    reader run beside a writer; it does not let two writers overlap. Every
    connection that opened the journal to read one row was queueing behind
    — and adding to — that same write lock.

    NOT A CLAIM THAT THIS WAS THE WHOLE CAUSE. The file is large, the box
    is small, and a real writer holding the lock is still a real writer.
    What is certain is that the DDL was pure waste on every connection
    after the first, and waste on the scarcest resource on the machine.

    KEYED ON `PRAGMA schema_version`, NOT ON THE PATH ALONE, and that is
    the whole correctness argument. SQLite bumps that counter on every
    schema change, so remembering the version we migrated to means the
    memo notices when the file has been altered underneath us and simply
    migrates again. A path-only memo does not, and would turn a real
    migration into a silent no-op the moment anything else touched the
    schema — which is precisely what
    `tests/test_refit_capture.test_the_new_columns_migrate_onto_an_existing_ledger`
    does on purpose, and how this was caught before it shipped. Reading
    the pragma is a pure read and takes no lock, so the check costs
    nothing it is trying to save. In steady state nobody issues DDL, the
    version stops moving, and every connection after the first skips.

    `:memory:` is a NEW, EMPTY database on every connect, so it always
    needs the schema; skipping it there would hand back a connection with
    no tables at all, which is how this would otherwise break the suite.
    """
    done = _SCHEMA_DONE if done is None else done
    if str(path) == ":memory:":
        return True
    try:
        key = str(Path(path).resolve())
    except OSError:
        return True                    # cannot place it; do the safe thing
    try:
        ver = conn.execute("PRAGMA schema_version").fetchone()[0]
    except sqlite3.DatabaseError:
        return True
    return done.get(key) != ver


def mark_schema(conn, path, done: dict = None) -> None:
    """Remember the schema version this file was left at.

    AFTER the work, never before: running the schema is itself a schema
    change, so a version recorded up front is the one we were about to
    move off and every later connection would re-run everything.
    """
    done = _SCHEMA_DONE if done is None else done
    if str(path) == ":memory:":
        return
    try:
        key = str(Path(path).resolve())
        done[key] = conn.execute("PRAGMA schema_version").fetchone()[0]
    except (OSError, sqlite3.DatabaseError, TypeError):
        pass                           # unremembered simply means "redo it"


#: THE GAME LOGS BY TEAM (step AES, 25 November 2026). A basketball board reads its games' players by team
#: (nba_build.player_history: ``team IN (...)`` over two seasons), and no index of player_game_logs holds the team, so
#: the read looked up every row of both seasons to keep its teams': college basketball's took 17 to 62 seconds of a
#: game-night build on 24 November, about 2.2 million rows for ten teams. This index holds (sport, team, season,
#: period). It is NOT in SCHEMA: building it on the box's file takes minutes and holds the history's write lock, too
#: long for whatever connection meets it first, a build under its ten-minute limit among them. The night's chores
#: build it once, in the hours nothing is played (engine/maintenance.build_team_index).
TEAM_INDEX = "idx_logs_team"
TEAM_INDEX_SQL = f"CREATE INDEX IF NOT EXISTS {TEAM_INDEX} ON player_game_logs (sport, team, season, period)"


def column_exists_or_raise(exc: sqlite3.OperationalError) -> None:
    """The one error an `ALTER TABLE ... ADD COLUMN` probe may swallow.

    Every probe caught `OperationalError` and read it as "already there" —
    but "database is locked" is an OperationalError too, and the schema was
    then memoised as done, so the column was missing for the rest of the
    process and every insert naming it failed (audit 2026-09-30, F-10).
    Only "duplicate column" means the column exists; anything else
    re-raises, and the memo is never set."""
    if "duplicate column" not in str(exc).lower():
        raise exc


#: Each table's stored names, folded, per database file and filter: ``(when the list was last read whole, the table's
#: highest rowid it has read to, {folded name: [stored names]})`` (steps AGR and AGW).
_FOLDED_NAMES: dict = {}
_FOLDED_LOCK = threading.Lock()
_FOLDED_READS: dict = {}
_FOLDED_BEHIND: set = set()
#: A list read whole is read whole again after a day, behind the one in hand (step AGW). In between, rows only join
#: it: each ask reads the names of the rows past the highest rowid it has read to, so a row deleted, or a name
#: written over in place, leaves its name in the list until then. No chart table writes a name over in place, and a
#: name left over finds no rows, so its chart is empty, as for a name never stored.
FOLDED_NAMES_FULL_S = 24 * 60 * 60
#: Each list is kept on disk between runs, beside its database: <its folder>/cache/names/<list>.json.gz.
FOLDED_DIR = ("cache", "names")


def folded_names(conn, table: str, where: str = "", args=(), fold=None) -> dict:
    """``{fold(name): [stored names]}`` over the distinct `player` of `table`'s rows (those `where` keeps, with
    `args`), kept per database file and filter, and on disk beside it; never for a database in memory, which a test
    opens fresh. Readers treat it as read-only: it is shared.

    A NAME A TABLE DOES NOT HOLD COST IT THE WHOLE TABLE (step AGR, 25 November 2026; Ethan: "Ok keep going and work
    more on these issues as they are not fixed"). A chart asked for a spelling its table does not keep read every
    stored name to fold each one, on every ask: a college basketball shot chart took 20.3 s on the live site. AGR kept
    the names ten minutes, read off the table's own name index.

    AND THE WHOLE INDEX EVERY TEN MINUTES (step AGW): on the live site, just after an update, the same college shot
    chart took 8.7 s (1.2 s of it work, the rest the disk), an NBA one 2.7 s, and either again ten minutes on. The list
    now grows by the rows the table gained since it was read (their names alone, off the rowid: a table only adds a
    row past its highest), is kept across restarts on disk (as stored, and folded as it is read, so a fold changed by
    an update applies to it), and is read whole again only after a day, behind the one in hand, or when the table's
    highest rowid falls (rows deleted, the file vacuumed or replaced)."""
    fold = fold or (lambda name: name)
    args = tuple(args)
    path = ""
    try:
        row = conn.execute("PRAGMA database_list").fetchone()
        path = str(row[2] or "") if row else ""
        top = conn.execute(f"SELECT MAX(rowid) FROM {table}").fetchone()[0]
    except sqlite3.Error:
        path, top = "", None
    if not path:
        return _folded_read(conn, table, where, args, fold)
    k = (path, table, where, args)
    hit = _folded_hit(k, fold)
    if hit is None or top is None or hit[1] is None or top < hit[1]:
        with _FOLDED_LOCK:
            lock = _FOLDED_READS.setdefault(k, threading.Lock())
        with lock:                                         # one whole read at a time per list
            again = _folded_hit(k, fold)
            if again is not None and again is not hit:
                hit = again                                # read whole while this ask waited
            else:
                out = _folded_read(conn, table, where, args, fold)
                _folded_keep(k, (time.time(), top, out), save=True)
                return out
    at, read_to, out = hit
    if top > read_to:
        added = 0
        for name in _folded_read(conn, table, where, args, None, since=read_to):
            spelled = out.get(fold(name), ())
            if name not in spelled:
                if not added:
                    out = dict(out)                        # a new list: a reader holding the old one keeps it whole
                out[fold(name)] = list(spelled) + [name]
                added += 1
        _folded_keep(k, (at, top, out), save=bool(added))
    if time.time() - at > FOLDED_NAMES_FULL_S:
        _folded_behind(k, fold)
    return out


def _folded_read(conn, table: str, where: str, args: tuple, fold, since=None):
    """The folded list read whole off the table's name index; with `since`, the stored names of the rows past that
    rowid alone, as a list (NOT INDEXED: the filter's index would read the whole league's rows to keep the new)."""
    if since is not None:
        sql = f"SELECT DISTINCT player FROM {table} NOT INDEXED WHERE rowid > ?" + (f" AND ({where})" if where else "")
        return [name for (name,) in conn.execute(sql, (since,) + args) if name]
    out: dict = {}
    for (name,) in conn.execute(f"SELECT DISTINCT player FROM {table}" + (f" WHERE {where}" if where else ""), args):
        if name:
            out.setdefault(fold(name), []).append(name)
    return out


def _folded_file(k: tuple) -> Path:
    path, table, where, args = k
    import hashlib
    import json
    name = hashlib.sha1(json.dumps([table, where, list(args)]).encode()).hexdigest()[:24]
    return Path(path).parent.joinpath(*FOLDED_DIR, name + ".json.gz")


def _folded_hit(k: tuple, fold):
    """The list in memory; else the one kept on disk, folded now (a restart since it was read)."""
    with _FOLDED_LOCK:
        hit = _FOLDED_NAMES.get(k)
    if hit is not None:
        return hit
    import gzip
    import json
    try:
        with gzip.open(_folded_file(k), "rt", encoding="utf-8") as fh:
            kept = json.load(fh)
        if [kept.get("table"), kept.get("where"), kept.get("args")] != [k[1], k[2], list(k[3])]:
            return None
        at, top, names = float(kept["at"]), kept["top"], kept["names"]
        if not isinstance(top, int) or not isinstance(names, list):
            return None
    except (OSError, ValueError, KeyError, TypeError, EOFError):
        return None
    out: dict = {}
    for name in names:
        if isinstance(name, str) and name:
            out.setdefault(fold(name), []).append(name)
    hit = (at, top, out)
    with _FOLDED_LOCK:
        return _FOLDED_NAMES.setdefault(k, hit)


_FOLDED_SAID = [False]


def _folded_keep(k: tuple, hit: tuple, save: bool) -> None:
    """Kept in memory and, with `save`, on disk (as stored: a temporary file, then put in place). A failure to save
    says so once in the service's log, and the list stands in memory."""
    with _FOLDED_LOCK:
        _FOLDED_NAMES[k] = hit
    if not save:
        return
    import gzip
    import json
    import os
    at, top, out = hit
    dest = _folded_file(k)
    tmp = dest.with_name(dest.name + f".{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            json.dump({"table": k[1], "where": k[2], "args": list(k[3]), "at": at, "top": top,
                       "names": sorted({n for names in out.values() for n in names})}, fh)
        os.replace(tmp, dest)
    except (OSError, TypeError, ValueError) as exc:
        try:
            tmp.unlink()
        except OSError:
            pass
        if not _FOLDED_SAID[0]:
            _FOLDED_SAID[0] = True
            import sys
            print(f"⚠️  a chart's name list not kept on disk ({k[1]}: {type(exc).__name__}: {exc}); it is read whole "
                  "again after the next restart", file=sys.stderr)


def _folded_behind(k: tuple, fold) -> None:
    """The list read whole again on its own connection while the one in hand answers (once a day)."""
    with _FOLDED_LOCK:
        if k in _FOLDED_BEHIND:
            return
        _FOLDED_BEHIND.add(k)
    threading.Thread(target=_folded_read_behind, args=(k, fold), daemon=True, name="names-behind").start()


_BEHIND_SAID = [False]


def _folded_read_behind(k: tuple, fold) -> None:
    """`_folded_behind`'s read. A failure leaves the list in hand answering, which reads like a day with no new
    name, so the first one in a process says so in the service's log; the next ask past the day tries again."""
    try:
        conn = connect(k[0])
        try:
            top = conn.execute(f"SELECT MAX(rowid) FROM {k[1]}").fetchone()[0]
            out = _folded_read(conn, k[1], k[2], k[3], fold)
        finally:
            conn.close()
        _folded_keep(k, (time.time(), top, out), save=True)
    except Exception as exc:                              # noqa: BLE001 — the list in hand keeps answering
        if not _BEHIND_SAID[0]:
            _BEHIND_SAID[0] = True
            import sys
            print(f"⚠️  a chart's name list not read again behind the one in hand ({k[1]}: {type(exc).__name__}: "
                  f"{exc}); the one in hand answers until the next try", file=sys.stderr)
    finally:
        with _FOLDED_LOCK:
            _FOLDED_BEHIND.discard(k)


#: ONE STEP FOR A PAGE'S BIG READ (step AHG, 25 November 2026; Ethan: "Ok keep going and work more on these issues as
#: they are not fixed"). Python's sqlite3 lets go of the interpreter for each row it steps through and takes it back
#: after it, and while another of the server's threads is busy (a league's rank table built behind a page, a list of
#: names folded) each taking back waits out that thread's turn. On the live site Connor McDavid's page waited 3.4 s
#: on the read of his rows, 128 ms of it its own work; here 800 rows that read in 1.7 ms alone took 3.2 to 6.1 s
#: beside one busy thread. Read as one JSON text the rows are one step, 18 to 29 ms beside the same thread. A REAL
#: column comes out through quote(), which writes every digit (JSON's own writing keeps fifteen: 21.483333333333334
#: came back 21.4833333333333).
_AT_ONCE = [True]


def rows_at_once(conn, sql: str, args=(), n: int = 1, real=()) -> list:
    """`sql`'s rows as tuples of its `n` columns, read in one step of the database (see above); the columns at the
    indexes in `real` are REAL or NULL. Read the plain way where this one cannot run: a SQLite without JSON, or a
    value that will not read back as its column says (a text in a REAL column), and `sql`'s own error raises there.
    The rows come in the order the read gives them, which no caller may count on."""
    if _AT_ONCE[0]:
        cols = [f"c{i}" for i in range(n)]
        parts = ", ".join(f"quote({c})" if i in real else c for i, c in enumerate(cols))
        try:
            blob = conn.execute(f"WITH q({', '.join(cols)}) AS ({sql}) "
                                f"SELECT json_group_array(json_array({parts})) FROM q", args).fetchone()[0]
            import json
            out = json.loads(blob) if blob else []
            for r in out:
                for i in real:
                    r[i] = None if r[i] == "NULL" else float(r[i])
            return [tuple(r) for r in out]
        except sqlite3.OperationalError as exc:
            if "no such function" in str(exc):
                _AT_ONCE[0] = False                       # no JSON in this SQLite: the plain read from now on
        except (ValueError, TypeError, IndexError):
            pass
    return [tuple(r) for r in conn.execute(sql, args).fetchall()]


def pinned(conn, sql: str, index: str, args=()):
    """`sql` run with its ``{hint}`` as ``INDEXED BY index``; run without it on a file that has no such index.
    Returns the cursor.

    ONE PLAYER'S ROWS, NOT THE LEAGUE'S (steps AGN and AGO, 25 November 2026). This file carries no statistics for
    SQLite to plan by, and a read of one player's season sorted by its games (ORDER BY period, ...) was planned off
    the table's own key (sport, season, period, ...), which is in that order: every row of the league's season,
    read to keep his. Pinned to the index that leads with the player, it reads his rows alone and sorts those."""
    try:
        return conn.execute(sql.format(hint=f" INDEXED BY {index}"), args)
    except sqlite3.OperationalError:
        return conn.execute(sql.format(hint=""), args)


#: The tables a history file must already have for a busy connect to skip its schema step.
CORE_TABLES = ("games", "player_game_logs")


def _has_tables(conn) -> bool:
    """Are the core tables already in the file? A read: takes no write lock."""
    try:
        have = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    except sqlite3.DatabaseError:
        return False
    return all(t in have for t in CORE_TABLES)


def status(path: str | Path = DEFAULT_DB) -> dict:
    """The file's journal mode and its write-ahead log's size, read without changing either (the
    heartbeat's ``history_db``). {} when it cannot be read."""
    import os
    path = Path(path)
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
        try:
            mode = str(conn.execute("PRAGMA journal_mode").fetchone()[0])
        finally:
            conn.close()
    except sqlite3.DatabaseError as exc:
        mode = f"unread ({exc})"
    wal = Path(str(path) + "-wal")
    return {"journal": mode, "wal_mb": round(os.path.getsize(wal) / 1e6, 1) if wal.exists() else 0.0,
            "db_mb": round(os.path.getsize(path) / 1e6, 1) if path.exists() else None}


def connect(path: str | Path = DEFAULT_DB) -> sqlite3.Connection:
    path = Path(path)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    tune(conn)
    if not needs_schema(conn, path):
        return conn
    # A BUSY FILE THAT ALREADY HAS ITS TABLES IS USED AS IT IS (2026-12-04). The schema step takes
    # the write lock, and on 4 December every board build died right here on "database is locked"
    # while another writer held the file; the tables it would have created were all there. Where
    # the schema is in place, a build that cannot take the lock goes on without re-running it and
    # the next connect migrates; a new file still waits for its schema as before.
    try:
        conn.executescript(SCHEMA)
    except sqlite3.OperationalError as exc:
        if "locked" not in str(exc) or not _has_tables(conn):
            raise
        print(f"  ⚠️  {Path(path).name}: schema step skipped, the file is busy ({exc}); its tables are in place")
        return conn
    # Migrations for columns added after a table shipped (CREATE IF NOT
    # EXISTS won't touch an existing table).
    for col in ("off_epa", "pass_epa", "rush_epa", "def_epa", "pace"):
        try:
            conn.execute(f"ALTER TABLE team_weeks ADD COLUMN {col} REAL")
            conn.commit()
        except sqlite3.OperationalError as exc:
            column_exists_or_raise(exc)
    # The turnovers and the coaching tendencies (engine/sources/nflpbp,
    # 2026-10-20). NULL on a week written before them, so a season read
    # tells "none" from "not yet counted".
    for col in TEAM_WEEK_COLS[TEAM_WEEK_COLS.index("giveaways"):]:
        try:
            conn.execute(f"ALTER TABLE team_weeks ADD COLUMN {col} INTEGER")
            conn.commit()
        except sqlite3.OperationalError as exc:
            column_exists_or_raise(exc)
    try:
        conn.execute("ALTER TABLE game_starters ADD COLUMN throws TEXT")
        conn.commit()
    except sqlite3.OperationalError as exc:
        column_exists_or_raise(exc)
    # A fighter's ESPN facts, for the fighter's page (engine/ufc/history,
    # 2026-11-17). NULL on a fighter read before them: the next read adds them.
    try:
        conn.execute("ALTER TABLE ufc_fighters_read ADD COLUMN facts TEXT")
        conn.commit()
    except sqlite3.OperationalError as exc:
        column_exists_or_raise(exc)
    try:
        conn.execute("ALTER TABLE games ADD COLUMN date TEXT")
        conn.commit()
    except sqlite3.OperationalError as exc:
        column_exists_or_raise(exc)
    # The game's scheduled start on every stored price (audit 2026-09-30,
    # P0-2): a price taken at or after it is in-play and never a close.
    # Nullable — rows written before it keep reading as they always have.
    try:
        conn.execute("ALTER TABLE odds_history ADD COLUMN commence_time TEXT")
        conn.commit()
    except sqlite3.OperationalError as exc:
        column_exists_or_raise(exc)
    # Third downs and red-zone trips (2026-10-04, engine/sources/nflunits),
    # and targets and yards by depth zone (2026-10-08). Nullable: a row
    # written before them reads as no targets, never as zero yards.
    for col, kind in (("third_att", "INTEGER"), ("third_conv", "INTEGER"),
                      ("rz_drives", "INTEGER"), ("rz_tds", "INTEGER"),
                      ("short_tgt", "INTEGER"), ("short_yds", "REAL"),
                      ("mid_tgt", "INTEGER"), ("mid_yds", "REAL"),
                      ("deep_tgt", "INTEGER"), ("deep_yds", "REAL")):
        try:
            conn.execute(f"ALTER TABLE team_units ADD COLUMN {col} {kind}")
            conn.commit()
        except sqlite3.OperationalError as exc:
            column_exists_or_raise(exc)
    # The id of the pitch a plate appearance ended on, in MLB's own
    # play-by-play (2026-10-14): the key MLB files that pitch's video under,
    # for the hit page's Watch links. Nullable — a game read before it has
    # none, and its card links to the game's whole video feed instead.
    try:
        conn.execute("ALTER TABLE mlb_pa ADD COLUMN play_id TEXT")
        conn.commit()
    except sqlite3.OperationalError as exc:
        column_exists_or_raise(exc)
    # The assists on a goal (2026-10-03, the power-play role): who set up
    # each power-play goal is half of who is on the top unit.
    for col in ("assist1", "assist2"):
        try:
            conn.execute(f"ALTER TABLE nhl_shots ADD COLUMN {col} TEXT")
            conn.commit()
        except sqlite3.OperationalError as exc:
            column_exists_or_raise(exc)
    # The game clock and the shooter's own empty net (2026-10-17, the
    # endgame model, engine/nhl/endgame): WHEN in the game a goal went in,
    # in seconds from the opening faceoff, and whether the shooter's side
    # had pulled its own goalie for an extra attacker. Without the clock a
    # one-goal lead with two minutes left cannot be told from one with
    # forty, which is the whole of what a pulled goalie changes.
    for col in ("t", "pulled"):
        try:
            conn.execute(f"ALTER TABLE nhl_shots ADD COLUMN {col} INTEGER")
            conn.commit()
        except sqlite3.OperationalError as exc:
            column_exists_or_raise(exc)
    mark_schema(conn, path)
    return conn


#: How many rows one write transaction may carry.
#:
#: A 115,000-row `executemany` is ONE transaction, and it holds SQLite's
#: single write lock for as long as it takes. On the droplet — one core,
#: the refresh loop building boards against the same file — the college
#: backfill and a board build deadlocked each other past the 30-second
#: `busy_timeout` and the ingest died on its third season:
#:
#:     sqlite3.OperationalError: database is locked
#:     (ingest.py cfb --seasons 2022-2026, 2026-09-03, after 229,277 rows)
#:
#: WAL lets readers run during a write; it does NOT let two writers
#: overlap, so the only thing that helps is holding the lock in slices.
#: Committing every few thousand rows means the longest any writer waits
#: is one slice rather than one season.
#:
#: The trade is that a killed ingest leaves part of its rows written.
#: Every writer here is an upsert keyed on identity, so re-running is
#: idempotent and lands exactly where it left off — against the current
#: behaviour, which is that the whole season is lost and the error names
#: a lock rather than the fix.
WRITE_CHUNK = 5000

#: A pause BETWEEN one slice and the next (2026-11-03). Slicing alone does
#: not quite do what the note above promises: the writer that just
#: committed takes the lock straight back for its next slice within
#: microseconds, while a writer waiting in SQLite's busy handler sleeps up
#: to 100 ms between tries and rarely lands in the gap, so a long ingest can
#: still starve every other writer for its whole length. 150 ms is one
#: busy-handler sleep and then some; a 200,000-row ingest pays six seconds
#: for it. The college board's "database is locked" of 3 November, at this
#: function's executemany, turned out to have another holder — the settle
#: pass's open transaction (engine/boxsettle.ingest_for_open) — and this
#: closes the same failure's other road in.
WRITE_YIELD_S = 0.15

#: How many times a slice is tried again after SQLite's own 30-second busy
#: timeout before the error reaches the caller: a build waits up to ninety
#: seconds behind a writer rather than losing its board to the first thirty.
WRITE_RETRIES = 2


def _in_wal(conn) -> bool:
    """Whether the file is in write-ahead-log mode. Asked only on the way to
    a retry, so a write that went through never pays for it."""
    try:
        row = conn.execute("PRAGMA journal_mode").fetchone()
        return str((row[0] if row else "") or "").lower() == "wal"
    except sqlite3.DatabaseError:
        return False


def _chunked(conn, sql: str, params: list, sleep=None) -> int:
    """Run one bulk write in transactions of WRITE_CHUNK rows, with a pause
    between slices for any writer waiting its turn, and a slice that met a
    lock tried again. Before it is tried again its transaction is ended:
    SQLite waits out a lock only from a fresh transaction, and one that has
    read the file fails a write at once ("database is locked", no wait at
    all), so without that every retry fails in the same instant. Ending it
    costs a caller nothing when the slice began it, nor in WAL mode (how
    connect() opens the file), where a write that could not take the lock
    holds no writes. Every writer here is an upsert, so a slice applied
    twice lands once. "database table is locked" is another error (a
    statement in this process in the way) and goes up at once."""
    import time as _time
    sleep = sleep or _time.sleep
    for i in range(0, len(params), WRITE_CHUNK):
        if i:
            sleep(WRITE_YIELD_S)
        chunk = params[i:i + WRITE_CHUNK]
        began = not conn.in_transaction
        for attempt in range(WRITE_RETRIES + 1):
            try:
                conn.executemany(sql, chunk)
                break
            except sqlite3.OperationalError as exc:
                if not str(exc).startswith("database is locked") or attempt == WRITE_RETRIES:
                    raise
                if began or _in_wal(conn):
                    conn.rollback()
        conn.commit()
    return len(params)


def _upsert(conn, table: str, cols: list[str], rows: list[dict]) -> int:
    if not rows:
        return 0
    placeholders = ", ".join(f":{c}" for c in cols)
    sql = f"INSERT OR REPLACE INTO {table} ({', '.join(cols)}) VALUES ({placeholders})"
    return _chunked(conn, sql, [{c: r.get(c) for c in cols} for r in rows])


def upsert_games(conn, rows: list[dict]) -> int:
    """Merge game rows: a NULL in the new row never erases a known value.

    Two ingest layers write the same (sport, season, period, game_id) keys —
    ranged results carry final scores but no weather, per-day slates carry
    park/weather context but NULL scores. A plain INSERT OR REPLACE meant
    whichever ran second wiped the other's columns; the slate loop runs after
    results, which silently blanked every final score in the table (and with
    them team ratings and the moneyline backtest).
    """
    if not rows:
        return 0
    keys = ("sport", "season", "period", "game_id")
    placeholders = ", ".join(f":{c}" for c in GAME_COLS)
    updates = ", ".join(f"{c}=COALESCE(excluded.{c}, games.{c})"
                        for c in GAME_COLS if c not in keys)
    sql = (f"INSERT INTO games ({', '.join(GAME_COLS)}) VALUES ({placeholders}) "
           f"ON CONFLICT({', '.join(keys)}) DO UPDATE SET {updates}")
    return _chunked(conn, sql, [{c: r.get(c) for c in GAME_COLS} for r in rows])


def drop_games(conn, rows: list[dict]) -> int:
    """Remove game rows that are never going to happen on this date.

    A postponed game keeps its schedule entry, so it lands in the table as
    a row with no score — indistinguishable from a game still in progress,
    which is exactly what the settle guard looks for. Every bet on either
    team that night then waits forever on a game that will not be played.

    Only ever called with games the schedule API positively reports as
    postponed/cancelled. Scorelessness alone must NOT reach here: a game in
    progress looks the same, and deleting its row would remove the guard
    that stops bets grading against a partial line. The game returns to the
    table on its make-up date, ingested normally, where it belongs.
    """
    if not rows:
        return 0
    dropped = 0
    for r in rows:
        cur = conn.execute(
            "DELETE FROM games WHERE sport=? AND period=? AND game_id=? "
            # Never delete something that has a result — if a score is
            # present the game was played, whatever the schedule says now.
            "AND home_score IS NULL",
            (r["sport"], r["period"], r["game_id"]))
        dropped += cur.rowcount
    conn.commit()
    return dropped


#: The columns that name a game-log row (its primary key).
LOG_KEYS = ("sport", "season", "period", "game_id", "player", "market")


def _log_key(r) -> tuple | None:
    """A row's primary key as the table compares it: the season an integer
    (INTEGER affinity), the rest text. None when a part is missing, since
    SQLite never treats two NULLs in a key as the same row."""
    out = []
    for c in LOG_KEYS:
        v = r.get(c)
        if v is None:
            return None
        if c == "season":
            try:
                f = float(v)
                v = int(f) if f == int(f) else f
            except (TypeError, ValueError, OverflowError):
                v = str(v)
        elif not isinstance(v, str):
            v = str(v)
        out.append(v)
    return tuple(out)


def last_per_key(rows: list[dict]) -> list[dict]:
    """The game-log rows as the table keeps them: one per primary key, the
    last given, in the order each key first appears. A row with a missing
    key part is kept as given.

    TWO ROWS WITH ONE KEY FLIPPED EVERY PASS (2026-11-10). The key names a
    player by name alone, not by team, so a box score that lists one name
    on both sides of a game (two players who share a name, or a team line
    under the same label on each side) gives two rows one key. The write
    stored the first, then replaced it with the second, so the table ended
    each pass holding the last; on the next pass the first no longer matched
    what was stored, the box-score check (boxsettle.on_file) said the game
    had changed, and both went in again: two changes a key, every pass,
    for ever. From about half past midnight on 10 November the college logs'
    generation count rose by 124 with every settle pass, no game on, and
    every kept college read (engine/logcache) read its rows again. Keeping
    the last row of each key stores exactly what every pass ended with, and
    a pass after it writes nothing."""
    kept: dict = {}
    loose: list = []
    order: list = []
    for r in rows:
        k = _log_key(r)
        if k is None:
            order.append(("loose", len(loose)))
            loose.append(r)
            continue
        if k not in kept:
            order.append(("kept", k))
        kept[k] = r
    return [loose[ref] if kind == "loose" else kept[ref] for kind, ref in order]


def upsert_player_logs(conn, rows: list[dict]) -> int:
    """Store game-log rows: a new row is added, a changed one replaced, and
    one already stored exactly as given is left where it is.

    THE SAME ROW WRITTEN AGAIN IS LEFT ALONE (2026-11-09). A plain INSERT OR
    REPLACE deletes and re-adds a row even when nothing in it changed, which
    files it under a new rowid. Every results pull re-reads days it has
    already stored (the daily catch-up re-reads the last final day; the
    settle pass re-reads each day with an open pick, every pass), so the
    same rows were rewritten over and over, the history file took the
    writes for nothing, and the kept game-log reads (engine/logcache), which
    know a change by the highest rowid of the rows they read, saw a change
    every time and read the table again. A row that differs in any column
    still goes in under a rowid above every other, as before.

    Rows given twice under one key are written once, as the last of them
    (`last_per_key`), which is what the table held after them anyway.

    Returns how many rows were given, stored or already there (as before)."""
    if not rows:
        return 0
    same = " AND ".join([f"{c} = :{c}" for c in LOG_KEYS]
                        + [f"{c} IS :{c}" for c in LOG_COLS if c not in LOG_KEYS])
    sql = (f"INSERT OR REPLACE INTO player_game_logs ({', '.join(LOG_COLS)}) "
           f"SELECT {', '.join(f':{c}' for c in LOG_COLS)} "
           f"WHERE NOT EXISTS (SELECT 1 FROM player_game_logs WHERE {same})")
    _chunked(conn, sql, [{c: r.get(c) for c in LOG_COLS} for r in last_per_key(rows)])
    return len(rows)


def upsert_odds_history(conn, rows: list[dict]) -> int:
    return _upsert(conn, "odds_history", ODDS_HIST_COLS, rows)


INJURY_EVENT_COLS = ["sport", "player", "team", "status", "posted_at",
                     "first_seen", "injury", "pos"]


def insert_injury_events(conn, rows: list[dict]) -> int:
    """Record designations we have not seen before. Returns rows written.

    INSERT OR IGNORE, not OR REPLACE, and that is the whole point of the
    table: `first_seen` is when WE learned it, so a second pull of a
    filing that has not changed must leave the original stamp alone. A
    REPLACE here would rewrite every stamp to the time of the last
    refresh and the column would measure nothing.
    """
    if not rows:
        return 0
    cols = INJURY_EVENT_COLS
    placeholders = ", ".join(f":{c}" for c in cols)
    sql = (f"INSERT OR IGNORE INTO injury_events ({', '.join(cols)}) "
           f"VALUES ({placeholders})")
    before = conn.total_changes
    _chunked(conn, sql, [{c: r.get(c) for c in cols} for r in rows])
    return conn.total_changes - before


PRESEASON_COLS = ["sport", "season", "week", "game_id", "player", "team",
                  "opponent", "position", "home", "market", "value"]


def upsert_preseason_logs(conn, rows: list[dict]) -> int:
    """Store exhibition box-score lines. Same shape as a player log, a
    different table — see the schema note for why that separation is
    structural rather than a convention."""
    if not rows:
        return 0
    cols = ",".join(PRESEASON_COLS)
    marks = ",".join("?" * len(PRESEASON_COLS))
    return _chunked(
        conn,
        f"INSERT OR REPLACE INTO preseason_player_logs ({cols}) VALUES ({marks})",
        [tuple(r.get(c) for c in PRESEASON_COLS) for r in rows])


PRESEASON_GAME_COLS = ["sport", "season", "week", "game_id", "date",
                       "home", "away", "home_score", "away_score",
                       "completed", "venue"]


def upsert_preseason_games(conn, rows: list[dict]) -> int:
    """Exhibition finals. A SCHEDULED game never overwrites a played one.

    The scoreboard is re-read every six hours all August, and a fixture
    that has already finished is still listed — but ESPN sends `score: "0"`
    for anything unplayed, which `parse_games` correctly nulls out. If a
    later read of an unchanged row were allowed to write those nulls back
    the finals would erase themselves the morning after each game, which is
    the exact failure `drop_unplayed` exists to prevent one table over.
    """
    if not rows:
        return 0
    cols = ",".join(PRESEASON_GAME_COLS)
    marks = ",".join("?" * len(PRESEASON_GAME_COLS))
    n = 0
    for r in rows:
        if not r.get("game_id"):
            continue
        if r.get("home_score") is None:
            cur = conn.execute(
                "SELECT home_score FROM preseason_games "
                "WHERE sport=? AND season=? AND game_id=?",
                (r.get("sport", "nfl"), int(r.get("season") or 0),
                 str(r["game_id"]))).fetchone()
            if cur is not None and cur[0] is not None:
                continue                    # a final already stands here
        conn.execute(
            f"INSERT OR REPLACE INTO preseason_games ({cols}) VALUES ({marks})",
            tuple(r.get(c) for c in PRESEASON_GAME_COLS))
        n += 1
    conn.commit()
    return n


ASSET_COLS = ["sport", "player", "espn_id", "headshot", "seen"]


def upsert_player_assets(conn, rows: list[dict]) -> int:
    """Player identity rows, where a BLANK never erases a known value.

    A traded player keeps his id and his photo; what changes is the team,
    and that lives on the game log. So the only thing a re-ingest can do
    here is re-state the same two facts — with one exception that a plain
    INSERT OR REPLACE would get wrong.

    Not every box score carries `athlete.headshot`. A player whose photo we
    already have can appear in a later-written game without one, and last
    write wins would blank the face we had. Backfills do not run in date
    order either, so this is not a rare shape. Same fix `upsert_games`
    uses: keep the old value when the new one is empty. NULLIF, not
    COALESCE alone, because our blank is the empty string, not NULL.
    """
    if not rows:
        return 0
    placeholders = ", ".join(f":{c}" for c in ASSET_COLS)
    updates = ", ".join(
        f"{c}=COALESCE(NULLIF(excluded.{c}, ''), player_assets.{c})"
        for c in ASSET_COLS if c not in ("sport", "player"))
    return _chunked(
        conn,
        f"INSERT INTO player_assets ({', '.join(ASSET_COLS)}) "
        f"VALUES ({placeholders}) "
        f"ON CONFLICT(sport, player) DO UPDATE SET {updates}",
        [{c: r.get(c) for c in ASSET_COLS} for r in rows])


def player_assets(conn, sport: str) -> dict[str, dict]:
    """``{player: {espn_id, headshot}}`` for one sport."""
    out: dict[str, dict] = {}
    try:
        for r in conn.execute(
                "SELECT player, espn_id, headshot FROM player_assets "
                "WHERE sport=?", (sport,)):
            out[r[0]] = {"espn_id": r[1] or "", "headshot": r[2] or ""}
    except Exception:                                         # noqa: BLE001
        pass          # pre-migration database: no faces, not a broken board
    return out


STARTER_COLS = ["sport", "season", "period", "game_id", "team", "pitcher",
                "throws"]
UMPIRE_COLS = ["sport", "season", "period", "game_id", "umpire"]
TEAM_WEEK_COLS = ["sport", "season", "period", "team", "plays", "proe",
                  "off_epa", "pass_epa", "rush_epa", "def_epa", "pace",
                  # engine/sources/nflpbp.TENDENCY_KEYS, in its order
                  "giveaways", "takeaways", "go4_opps", "go4_att", "go4_conv",
                  "two_pt_att", "two_pt_conv", "lead_plays", "lead_pass",
                  "trail_plays", "trail_pass"]


def upsert_team_weeks(conn, rows: list[dict]) -> int:
    return _upsert(conn, "team_weeks", TEAM_WEEK_COLS, rows)


TEAM_UNIT_COLS = ["sport", "season", "period", "team", "side", "opp",
                  "plays", "epa", "success",
                  "dropbacks", "pass_epa", "pass_success", "pass_expl",
                  "rushes", "rush_epa", "rush_success", "rush_yds", "rush_expl",
                  "sacks", "hits", "third_att", "third_conv", "rz_drives", "rz_tds",
                  "short_tgt", "short_yds", "mid_tgt", "mid_yds", "deep_tgt", "deep_yds"]


NHL_SHOT_COLS = ["game_id", "event_id", "date", "season", "team", "opponent", "shooter_id",
                 "shooter", "goalie_id", "goalie", "kind", "x", "y", "dist", "angle",
                 "shot_type", "strength", "empty_net", "rebound", "rush", "is_goal", "period",
                 "assist1", "assist2", "t", "pulled"]


def upsert_nhl_shots(conn, rows: list[dict]) -> int:
    return _upsert(conn, "nhl_shots", NHL_SHOT_COLS, rows)


def upsert_team_units(conn, rows: list[dict]) -> int:
    return _upsert(conn, "team_units", TEAM_UNIT_COLS, rows)


CARRY_COLS = ["sport", "season", "period", "game_id", "play_id", "date", "player", "player_id",
              "team", "opponent", "home", "position", "jersey", "qtr", "clock", "down", "distance",
              "yardline_100", "yards", "hole", "scramble", "td", "fumble", "fumble_lost",
              "first_down"]
NGS_RUSH_COLS = ["season", "week", "season_type", "player_id", "player", "team", "attempts",
                 "yards", "tds", "expected_yards", "ryoe", "ryoe_per_att", "eight_box",
                 "time_to_los", "efficiency"]


def upsert_carries(conn, rows: list[dict]) -> int:
    """Every run on the carry chart (engine/carries.py)."""
    return _upsert(conn, "carries", CARRY_COLS, rows)


def upsert_ngs_rushing(conn, rows: list[dict]) -> int:
    """The league's rushing tracking file, row for row (engine/carries.ngs_rows)."""
    return _upsert(conn, "ngs_rushing", NGS_RUSH_COLS, rows)


TARGET_COLS = ["sport", "season", "period", "game_id", "play_id", "date", "player", "player_id",
               "team", "opponent", "home", "position", "jersey", "qtr", "clock", "down", "distance",
               "yardline_100", "air_yards", "side", "complete", "yac", "yards", "td",
               "interception", "first_down", "route", "coverage", "shell", "charting"]
NGS_REC_COLS = ["season", "week", "season_type", "player_id", "player", "team", "targets",
                "receptions", "yards", "tds", "separation", "cushion", "intended_air",
                "air_share", "yac", "expected_yac", "yac_over", "catch_pct"]


def upsert_targets(conn, rows: list[dict]) -> int:
    """Every pass on the route chart (engine/targets.py)."""
    return _upsert(conn, "targets", TARGET_COLS, rows)


def upsert_ngs_receiving(conn, rows: list[dict]) -> int:
    """The league's receiving tracking file, row for row (engine/targets.ngs_rows)."""
    return _upsert(conn, "ngs_receiving", NGS_REC_COLS, rows)


PASS_COLS = ["sport", "season", "period", "game_id", "play_id", "date", "player", "player_id",
             "team", "opponent", "home", "position", "jersey", "qtr", "clock", "down", "distance",
             "yardline_100", "kind", "air_yards", "side", "complete", "yards", "yac", "td",
             "interception", "first_down", "receiver", "receiver_id", "hit", "fumble_lost", "cp",
             "charting"]
KICK_COLS = ["sport", "season", "period", "game_id", "play_id", "date", "player", "player_id",
             "team", "opponent", "home", "position", "jersey", "qtr", "clock", "kind", "distance",
             "result", "score_diff", "roof", "surface", "temp", "wind"]
NGS_PASS_COLS = ["season", "week", "season_type", "player_id", "player", "team", "attempts",
                 "completions", "yards", "tds", "ints", "time_to_throw", "cpoe", "aggressiveness",
                 "intended_air", "completed_air", "air_to_sticks", "max_air"]


def upsert_passes(conn, rows: list[dict]) -> int:
    """Every throw on the passing chart (engine/passes.py)."""
    return _upsert(conn, "passes", PASS_COLS, rows)


def upsert_kicks(conn, rows: list[dict]) -> int:
    """Every field goal and extra point on the kicker chart (engine/kicks.py)."""
    return _upsert(conn, "kicks", KICK_COLS, rows)


def upsert_ufc_fights(conn, rows: list[dict]) -> int:
    """Every bout on a fighter's history (engine/ufc/history.py)."""
    from .ufc.history import COLS
    return _upsert(conn, "ufc_fights", COLS, rows)


def upsert_ngs_passing(conn, rows: list[dict]) -> int:
    """The league's passing tracking file, row for row (engine/passes.ngs_rows)."""
    return _upsert(conn, "ngs_passing", NGS_PASS_COLS, rows)


def upsert_mlb_pa(conn, rows: list[dict]) -> int:
    """Every plate appearance on the hit tracker (engine/mlb/charts.py)."""
    from .mlb.charts import PA_COLS
    return _upsert(conn, "mlb_pa", PA_COLS, rows)


def upsert_mlb_pitches(conn, rows: list[dict]) -> int:
    """Every pitch on the pitch chart (engine/mlb/charts.py)."""
    from .mlb.charts import PITCH_COLS
    return _upsert(conn, "mlb_pitches", PITCH_COLS, rows)


def upsert_mlb_games(conn, rows: list[dict]) -> int:
    """Every game's park, records and series (engine/mlb/charts.games_info)."""
    from .mlb.charts import GAME_INFO_COLS
    return _upsert(conn, "mlb_games", GAME_INFO_COLS, rows)


def upsert_mlb_bat_games(conn, rows: list[dict]) -> int:
    """A hitter's runs and stolen bases by game (engine/mlb/charts.bat_rows)."""
    from .mlb.charts import BAT_COLS
    return _upsert(conn, "mlb_bat_games", BAT_COLS, rows)


def upsert_nba_shots(conn, rows: list[dict]) -> int:
    """Every shot on the NBA shot chart (engine/nba/shots.py)."""
    from .nba.shots import SHOT_COLS
    return _upsert(conn, "nba_shots", SHOT_COLS, rows)


def upsert_cbb_shots(conn, rows: list[dict]) -> int:
    """Every shot on the college shot chart (engine/nba/shots.py, league cbb)."""
    from .nba.shots import SHOT_COLS
    return _upsert(conn, "cbb_shots", SHOT_COLS, rows)


def upsert_nba_tips(conn, rows: list[dict]) -> int:
    """Each final's opening jump ball (engine/nba/shots.fold_espn_tip)."""
    from .nba.shots import TIP_COLS
    return _upsert(conn, "nba_tips", TIP_COLS, rows)


def upsert_game_starters(conn, rows: list[dict]) -> int:
    return _upsert(conn, "game_starters", STARTER_COLS, rows)


def upsert_game_umpires(conn, rows: list[dict]) -> int:
    return _upsert(conn, "game_umpires", UMPIRE_COLS, rows)


def starters_by_game(conn, sport: str) -> dict:
    """``{(period, game_id): {team: pitcher}}`` for every stored starter."""
    out: dict = {}
    for r in conn.execute(
            "SELECT period, game_id, team, pitcher FROM game_starters "
            "WHERE sport=?", (sport,)):
        out.setdefault((r["period"], r["game_id"]), {})[r["team"]] = r["pitcher"]
    return out


def have_odds_snapshot(conn, sport: str, event_id: str, taken_at: str) -> bool:
    """Has this exact snapshot already been harvested?

    Historical calls are billed at a premium and a past price is immutable, so
    the harvester checks here before spending a credit re-fetching one.

    ANY row counts, which is why the caller must ALSO know whether the
    markets it is asking for were part of that earlier harvest — see
    `markets_at_snapshot`. This question is "have we been here before",
    not "do we already have what we came for", and answering the second
    with the first is how a whole market silently fails to be bought.
    """
    row = conn.execute(
        "SELECT 1 FROM odds_history WHERE sport=? AND event_id=? AND taken_at=? LIMIT 1",
        (sport, event_id, taken_at)).fetchone()
    return row is not None


def markets_at_snapshot(conn, sport: str, taken_at: str) -> set:
    """Every market stored across ALL events in one snapshot.

    The day, not the event, on purpose. A book quotes receptions on most
    games and not all of them, so an event with no receptions row may
    simply never have been offered one — asking per event would re-buy
    that event on every future run forever. If the DAY holds receptions
    rows, receptions was harvested that day, and the events already
    stored can be skipped.
    """
    return {str(r[0]) for r in conn.execute(
        "SELECT DISTINCT market FROM odds_history "
        "WHERE sport=? AND taken_at=?", (sport, taken_at)) if r[0]}


def _commence_sql(conn) -> str:
    """``, commence_time`` when the table has the column, else ``""``.

    A history.db from before the column (or a fixture that builds its own
    table) must keep reading; `connect` adds it, a bare sqlite3 handle
    does not."""
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(odds_history)")}
    except sqlite3.Error:
        return ""
    return ", commence_time" if "commence_time" in cols else ""


def _iso_epoch(stamp) -> float | None:
    import datetime as _dt
    if not stamp:
        return None
    try:
        t = _dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=_dt.timezone.utc)   # stored stamps are UTC
    return t.timestamp()


def _commence_of(r):
    try:
        return r["commence_time"]
    except (IndexError, KeyError):
        return None


def _in_play(r) -> bool:
    """A stored price taken at or after its game's start (P0-2, audit
    2026-09-30). The paid harvest snapshots one hour a day and the build
    tapes write every cycle, so both caught games already under way — and
    the last row of the day became the "close". No start on the row = no
    cut: that row reads exactly as it did before the column existed."""
    start = _iso_epoch(_commence_of(r))
    taken = _iso_epoch(r["taken_at"])
    return start is not None and taken is not None and taken >= start


def _day_windows(days) -> list | None:
    """``[(day, the next day)]``, one per ISO day in ``days``: the taken_at
    range whose rows file under that day (a close is keyed by
    ``taken_at[:10]``). None when ``days`` is None, for no limit; a value
    that is not an ISO day names no window, since no row can file under it.

    WHY THE CLOSES READERS TAKE DAYS (2026-11-07). Both scanned the sport's
    and market's whole tape, every season bought, and the settle pass asked
    each of them once per market it graded, on every pass: two full reads
    of the same rows, in Python, to look up the handful of days its open
    bets fall on. A day's rows are the same rows whether the read is
    bounded or not, and each key is one day's, so a bounded read answers
    every key it holds exactly as the whole read does."""
    if days is None:
        return None
    import datetime as _dt
    out = []
    for d in sorted({str(x)[:10] for x in days if x}):
        try:
            nxt = (_dt.date.fromisoformat(d) + _dt.timedelta(days=1)).isoformat()
        except ValueError:
            continue
        out.append((d, nxt))
    return out


def _closes_rows(conn, sport: str, market: str, days=None):
    """The closes readers' rows for one sport and market, in taken_at order
    within each day: the whole tape, or ``days``' rows only (`_day_windows`)."""
    q = ("SELECT player, book, line, over_odds, under_odds, taken_at"
         f"{_commence_sql(conn)} "
         "FROM odds_history WHERE sport=? AND market=?")
    windows = _day_windows(days)
    if windows is None:
        yield from conn.execute(q + " ORDER BY taken_at", (sport, market))
        return
    for lo, hi in windows:
        yield from conn.execute(q + " AND taken_at >= ? AND taken_at < ? ORDER BY taken_at",
                                (sport, market, lo, hi))


def closing_odds_by_date(conn, sport: str, market: str, days=None) -> dict:
    """Latest harvested price per (player, market) on EACH date.

    ``closing_odds_for`` below keeps only a player's single most-recent
    snapshot — right for "what's the close right now", but as a backtest join
    it discards every earlier harvested day: a player with 25 harvested
    game-days contributes exactly one matchable date, which is how a month of
    purchased history produced almost no extra coverage.

    Returns ``{(player, YYYY-MM-DD): {"line", "over_odds", "under_odds",
    "book", "taken_at"}}`` — within each date, the last snapshot wins, which is
    the closest thing to that day's closing number. ``days`` (ISO dates)
    reads only those days' rows, and each of their keys is the same
    (`_day_windows`); None reads the whole tape.
    """
    # EACH BOOK'S LAST QUOTE, THEN THE MARKET'S NUMBER AMONG THEM
    # (2026-11-05). This kept the day's last row, from whichever book
    # wrote last. The prop tape writes a book only when its number moves,
    # and an exchange moves most, so the last row was often an exchange's.
    # An exchange posts a LADDER under its main market (`odds.is_exchange`),
    # and one quote per book per snapshot keeps whichever rung was written
    # last. The public receipts showed it: 1,062 of 2,537 settled NBA picks
    # had a close 3+ away from their own line, Zach Edey's rebounds at 9.5
    # and 10.5 "closing" at 19.5. The board already refuses an exchange's
    # rung (tests/test_an_exchange_rung_never_prices_the_row.py); the close
    # now does too: the quote at the sportsbooks' number (`odds.market_centre`),
    # an exchange's only when no sportsbook quoted.
    last: dict = {}
    for r in _closes_rows(conn, sport, market, days):
        if _in_play(r):
            continue
        date = str(r["taken_at"])[:10]
        # Ordered by taken_at, so a book's later same-date quote replaces its earlier one.
        last[(r["player"], date, r["book"])] = {
            "line": r["line"], "over_odds": r["over_odds"],
            "under_odds": r["under_odds"], "book": r["book"],
            "taken_at": r["taken_at"], "commence_time": _commence_of(r),
        }
    grouped: dict = {}
    for (player, date, _book), quote in last.items():
        grouped.setdefault((player, date), []).append(quote)
    return {key: close_quote(quotes) for key, quotes in grouped.items()}


def close_quote(quotes: list) -> dict:
    """The one quote that stands for a day's close among each book's last
    quote: the sportsbooks' number (`odds.market_centre`), and an exchange's
    ladder only when no sportsbook quoted. Among the quotes at that number,
    the latest (then the book's name, so the answer never depends on the
    order the rows came back in)."""
    from types import SimpleNamespace

    from .odds import is_exchange, market_centre
    books = [q for q in quotes if not is_exchange(q.get("book") or "")]
    pool = books or list(quotes)
    centre = market_centre([SimpleNamespace(book=q.get("book"), line=q.get("line"),
                                            over_odds=q.get("over_odds"), under_odds=q.get("under_odds"))
                            for q in pool if q.get("line") is not None])
    at = [q for q in pool if centre is not None and q.get("line") is not None
          and float(q["line"]) == centre] or pool
    return max(at, key=lambda q: (str(q.get("taken_at") or ""), str(q.get("book") or "")))


def closing_odds_all_books(conn, sport: str, market: str, days=None) -> dict:
    """``{(player, date): [quote, ...]}`` — EVERY book, not one of them.

    Deliberately a second accessor rather than a wider return from
    `closing_odds_by_date`, whose one-quote-per-key contract the backtest
    joins depend on — the same reasoning `calibrate.load_curves` gives.

    WHY THE OTHER ONE IS NOT ENOUGH. It keeps the last row per
    (player, date), and a single harvest writes every book at ONE
    `taken_at`, so among those rows the winner is whichever SQLite hands
    back last. That is an arbitrary book, and books disagree most exactly
    where the touchdown board lives: a soft +900 and a sharp +650 on the
    same man are a 4-point gap in implied probability. Measuring "what
    the market charged" off a coin-flipped book conflates one book's
    pricing with the market's, and we do not bet an arbitrary book — we
    bet the best price on the screen.

    Each list is the latest snapshot for that date, one entry per book.
    ``days`` reads only those days' rows, as `closing_odds_by_date` does.
    """
    latest: dict = {}
    out: dict = {}
    for r in _closes_rows(conn, sport, market, days):
        if _in_play(r):
            continue
        stamp = str(r["taken_at"])
        key = (r["player"], stamp[:10])
        seen = latest.get(key)
        if seen is not None and stamp < seen:
            continue                       # an older snapshot, already past
        if seen is None or stamp > seen:
            # A newer snapshot for this player-date: start the list over,
            # so a stale book cannot linger beside a fresh one.
            latest[key] = stamp
            out[key] = []
        out[key].append({
            "line": r["line"], "over_odds": r["over_odds"],
            "under_odds": r["under_odds"], "book": r["book"],
            "taken_at": r["taken_at"], "commence_time": _commence_of(r),
        })
    return out


def closing_odds_for(conn, sport: str, market: str,
                     player: str | None = None) -> dict:
    """Latest harvested price per (player, market) — the closing line.

    Returns ``{(player, market): {"line", "over_odds", "under_odds", "book",
    "taken_at"}}``, taking the most recent snapshot for each.
    """
    q = ("SELECT player, market, book, line, over_odds, under_odds, taken_at "
         "FROM odds_history WHERE sport=? AND market=?")
    args: list = [sport, market]
    if player:
        q += " AND player=?"
        args.append(player)
    q += " ORDER BY taken_at"

    out: dict = {}
    for r in conn.execute(q, args):
        # Later rows overwrite earlier ones, so the last seen is the close.
        out[(r["player"], r["market"])] = {
            "line": r["line"], "over_odds": r["over_odds"],
            "under_odds": r["under_odds"], "book": r["book"],
            "taken_at": r["taken_at"],
        }
    return out


def log_ingest(conn, sport: str, kind: str, detail: str, rows: int) -> None:
    import datetime
    conn.execute(
        "INSERT INTO ingest_log (sport, kind, detail, rows, ts) VALUES (?,?,?,?,?)",
        (sport, kind, detail, rows, datetime.datetime.utcnow().isoformat(timespec="seconds")))
    conn.commit()


# --- queries ----------------------------------------------------------------
def seasons_present(conn, sport: str) -> list[int]:
    cur = conn.execute(
        "SELECT DISTINCT season FROM player_game_logs WHERE sport=? "
        "UNION SELECT DISTINCT season FROM games WHERE sport=? ORDER BY season",
        (sport, sport))
    return [r[0] for r in cur.fetchall()]


def entries_for_market(conn, sport: str, market: str,
                       min_games: int = 8, seasons: list[int] | None = None) -> list[dict]:
    """Chronological per-player values for a market, as the backtest's
    ``entries`` shape: ``[{"name", "values": [...]}, ...]``."""
    q = ("SELECT player, value, period, team, opponent, home "
         "FROM player_game_logs WHERE sport=? AND market=?")
    args: list = [sport, market]
    if seasons:
        q += " AND season IN (%s)" % ",".join("?" * len(seasons))
        args += list(seasons)
    q += " ORDER BY player, season, period, game_id"

    grouped: dict[str, list[float]] = {}
    dates: dict[str, list[str]] = {}
    teams: dict[str, list[str]] = {}
    opps: dict[str, list[str]] = {}
    homes: dict[str, list[int]] = {}
    for row in conn.execute(q, args):
        grouped.setdefault(row["player"], []).append(float(row["value"]))
        # ``period`` is the game's real date (see engine.ingest), which is what
        # lets a backtest line each game up with the price offered that day.
        dates.setdefault(row["player"], []).append(str(row["period"]))
        # WHERE each game happened, for the context-aware walk: team +
        # home flag name the park, so a replay can re-run history with
        # the venue layer switched on instead of a neutral stadium.
        teams.setdefault(row["player"], []).append(str(row["team"] or ""))
        opps.setdefault(row["player"], []).append(str(row["opponent"] or ""))
        homes.setdefault(row["player"], []).append(int(row["home"] or 0))
    return [{"name": name, "values": vals, "dates": dates.get(name, []),
             "teams": teams.get(name, []), "opps": opps.get(name, []),
             "homes": homes.get(name, [])}
            for name, vals in grouped.items() if len(vals) >= min_games]


def hoops_entries(conn, sport: str, market: str, min_games: int = 8,
                  seasons: list[int] | None = None) -> list[dict]:
    """A basketball market's walk entries, in the shape the board's own
    projection reads (`engine.nba.pipeline.project`): beside each game's
    value, his minutes and whether he started — minutes × a per-minute
    rate cannot be walked from the values alone. Oldest first, every game
    he has a box row for, his zero-minute nights included: the live
    window (`nba_build.player_history`) keeps them, so the walk does.

    ``values[i]`` is None where that game's box stored no row for the
    market, or for any part of a sum (`hoops.SUMS`: PRA and the two-stat
    combos, which no ingest stores). A missing row is not a zero
    (`hoops.carried`), and a partial sum is a wrong number.

    Replaced `entries_for_sum` (2026-10-14), which summed the parts but
    dropped the minutes the board's model is built on."""
    from .hoops import SUMS
    from .nba import shooting as _SH
    parts = tuple(SUMS.get(market, (market,)))
    want = ("min",) + tuple(p for p in parts if p != "min")
    # The shot columns, for the shooting read the board's projection makes
    # of points and threes (engine/nba/shooting): only where it moves one.
    shots = sport in _SH.LEAGUES and market in _SH.MOVED
    if shots:
        want = want + tuple(k for k in _SH.SHOT_KEYS + ("pts",) if k not in want)
    # And the columns the rates read past his last twenty games is made of
    # (engine/nba/rates, 2026-11-04), for every market it moves.
    from .nba import rates as _RT
    reads = sport in _RT.LEAGUES and market in _RT.PARTS
    if reads:
        want = want + tuple(k for k in _RT.KEYS if k not in want)
        shots = True
    q = ("SELECT player, season, period, team, opponent, home, position, market, value "
         "FROM player_game_logs WHERE sport=? AND market IN (%s)" % ",".join("?" * len(want)))
    args: list = [sport, *want]
    if seasons:
        q += " AND season IN (%s)" % ",".join("?" * len(seasons))
        args += list(seasons)
    games: dict = {}
    for row in conn.execute(q, args):
        g = games.setdefault(row["player"], {}).setdefault(
            str(row["period"]), {"team": str(row["team"] or ""), "opp": str(row["opponent"] or ""),
                                 "home": int(row["home"] or 0), "starter": False, "got": {}})
        g["got"][str(row["market"])] = float(row["value"] or 0.0)
        if row["market"] == "min":
            g["starter"] = row["position"] == "S"
    out = []
    for name, by_day in games.items():
        days = sorted(by_day)
        vals = [round(sum(by_day[d]["got"][p] for p in parts), 1)
                if all(p in by_day[d]["got"] for p in parts) else None for d in days]
        if sum(v is not None for v in vals) < min_games:
            continue
        out.append({"name": name, "values": vals, "dates": days,
                    "minutes": [by_day[d]["got"].get("min", 0.0) for d in days],
                    "starters": [by_day[d]["starter"] for d in days],
                    "teams": [by_day[d]["team"] for d in days],
                    "opps": [by_day[d]["opp"] for d in days],
                    "homes": [by_day[d]["home"] for d in days],
                    **({"games": [by_day[d]["got"] for d in days]} if shots else {})})
    return out


def entries_with_companion(conn, sport: str, market: str, companion: str,
                           min_games: int = 8, seasons: list[int] | None = None) -> list[dict]:
    """`entries_for_market`'s shape with a second stat of THE SAME GAMES
    beside each value — ``"companion"`` — and each game's ``"seasons"``.
    A game with one stat and not the other is left out, so the two lists
    pair game for game (engine/passint builds a rate from picks over the
    throws they came from, and the walk needs the pair to re-build it)."""
    q = ("SELECT player, season, period, game_id, team, opponent, home, market, value "
         "FROM player_game_logs WHERE sport=? AND market IN (?, ?)")
    args: list = [sport, market, companion]
    if seasons:
        q += " AND season IN (%s)" % ",".join("?" * len(seasons))
        args += list(seasons)
    q += " ORDER BY player, season, period, game_id"
    games: dict = {}
    for row in conn.execute(q, args):
        g = games.setdefault(row["player"], {}).setdefault(
            (int(row["season"] or 0), str(row["period"]), str(row["game_id"] or "")),
            {"team": str(row["team"] or ""), "opp": str(row["opponent"] or ""), "home": int(row["home"] or 0)})
        g[str(row["market"])] = float(row["value"] or 0.0)
    out = []
    for name, by_game in games.items():
        keys = sorted(k for k, g in by_game.items() if market in g and companion in g)
        if len(keys) < min_games:
            continue
        out.append({"name": name,
                    "values": [by_game[k][market] for k in keys],
                    "companion": [by_game[k][companion] for k in keys],
                    "dates": [k[1] for k in keys],
                    "seasons": [k[0] for k in keys],
                    "teams": [by_game[k]["team"] for k in keys],
                    "opps": [by_game[k]["opp"] for k in keys],
                    "homes": [by_game[k]["home"] for k in keys]})
    return out


def allowed_timeline(conn, sport: str, market: str, seasons: list[int] | None = None) -> list[tuple]:
    """``[(season, period, opponent, value)]`` for EVERY row of a market —
    what each defence allowed, game by game, from every player who faced
    it (not only the ones with enough games to be walked)."""
    q = ("SELECT season, period, opponent, value FROM player_game_logs "
         "WHERE sport=? AND market=? AND COALESCE(opponent, '') != ''")
    args: list = [sport, market]
    if seasons:
        q += " AND season IN (%s)" % ",".join("?" * len(seasons))
        args += list(seasons)
    return [(int(r["season"] or 0), str(r["period"]), str(r["opponent"]), float(r["value"] or 0.0))
            for r in conn.execute(q, args)]


def date_ranges(conn) -> dict:
    """First/last dates present in each store, so coverage gaps are visible.

    The results store (free) and odds store (metered) grow independently; a
    backtest is only market-relative where they OVERLAP. Seeing the two spans
    side by side is how you spot purchased odds with no settled games to join
    to — or vice versa."""
    out: dict = {}
    for sport in ("nfl", "mlb"):
        lo, hi = conn.execute(
            "SELECT MIN(period), MAX(period) FROM player_game_logs WHERE sport=?",
            (sport,)).fetchone()
        out[f"{sport}_logs"] = (lo, hi)
        lo, hi, n = conn.execute(
            "SELECT MIN(substr(taken_at,1,10)), MAX(substr(taken_at,1,10)), "
            "COUNT(*) FROM odds_history WHERE sport=?", (sport,)).fetchone()
        out[f"{sport}_odds"] = (lo, hi, n)
    return out


#: Reported first, in this order, whether or not they have rows — a board
#: with an EMPTY history is the single most useful thing this summary can
#: say, and omitting it makes "no data" and "no such sport" identical.
CORE_SPORTS = ("nfl", "cfb", "mlb", "nba", "wnba", "nhl", "cbb")


def sports_present(conn) -> list[str]:
    """Every sport with rows, core boards first.

    This used to be the literal tuple ("nfl", "mlb"), which meant a two-hour
    NBA backfill finished by printing a summary that did not mention
    basketball — leaving no way to tell a completed ingest from a broken
    one except by opening SQLite.
    """
    found = set()
    for table in ("games", "player_game_logs"):
        try:
            found.update(r[0] for r in conn.execute(
                f"SELECT DISTINCT sport FROM {table}") if r[0])
        except Exception:                     # table may not exist yet
            continue
    rest = sorted(found - set(CORE_SPORTS))
    return list(CORE_SPORTS) + rest


#: Distinct players PER GAME below which a day's log layer clearly stopped
#: part-way. Per game, not per day: the first version used an absolute 120
#: and flagged eleven days that were simply small slates — 77 players across
#: 3 games is 26 a game, which is a complete ingest of a quiet Monday, and
#: reporting it as a hole sent a repair walk after nothing.
#:
#: A real MLB game logs roughly 20-30 distinct players across both sides once
#: the bullpen and the bench are counted. The floor is set well under that so
#: only an unambiguous shortfall trips it: the days this catches run at 2 a
#: game, which is one real fixture logged among a dozen exhibition ones.
THIN_PLAYERS_PER_GAME = 12


#: A day counts as inside the season once its surrounding week is mostly
#: logged. Baseball is played nearly every day, so a real season is dense;
#: anything sparser is an island.
DENSE_WINDOW_DAYS = 7
DENSE_WINDOW_MIN = 4


def _logged_window(conn, where: str, args: list) -> dict:
    """``{season: (first, last)}`` covering each season's DENSE logged region.

    Min-to-max was the obvious rule and it is wrong for a specific,
    recurring reason: MLB now opens some seasons ABROAD. The Seoul Series
    (2024-03-20/21) and the Tokyo Series (2025-03-18/19) are regular-season
    games played a week before domestic opening day, with spring training
    still running in between. So the first LOGGED day of 2024 is March 20th,
    and a plain min-to-max window drags a dozen exhibition fixtures a day
    into scope behind it — which is precisely the eight days this report was
    still flagging after two rounds of narrowing.

    The season proper is where logging is DENSE. Walk in from each end until
    the surrounding week is mostly logged, and the island falls off both
    times. A genuine mid-season outage does not: the days around it are
    dense, so it stays in scope and stays reported.
    """
    import datetime as _dt
    by_season: dict[int, list[str]] = {}
    for s, day in conn.execute(
            f"SELECT DISTINCT season, period FROM player_game_logs "
            f"WHERE {where} ORDER BY period", args):
        by_season.setdefault(int(s or 0), []).append(day)

    out: dict[int, tuple] = {}
    for season, days in by_season.items():
        have = set(days)

        def dense(day: str) -> bool:
            try:
                d0 = _dt.date.fromisoformat(day)
            except ValueError:
                return True
            n = sum(1 for k in range(-DENSE_WINDOW_DAYS, DENSE_WINDOW_DAYS + 1)
                    if (d0 + _dt.timedelta(days=k)).isoformat() in have)
            return n >= DENSE_WINDOW_MIN

        core = [d for d in days if dense(d)]
        out[season] = (core[0], core[-1]) if core else (days[0], days[-1])
    return out


def coverage_gaps(conn, sport: str = "mlb", start: str | None = None,
                  end: str | None = None) -> list[dict]:
    """Days INSIDE the stored span that are incomplete. Read-only, no network.

    ``date_ranges`` reports first and last, which is the wrong shape for the
    failure that actually happens. A span of 2021 to 2026 is printed with no
    complaint while three days in the middle of it hold nothing — and those
    holes are not cosmetic: a bet whose result was never ingested cannot
    settle, and a day whose finals are missing is exactly the state that let
    the settler grade props against the wrong game.

    Four kinds of hole, named separately because they need different fixes:

      * ``no_finals``  — games are stored for that day and none has a score.
        The scores layer ran and came back empty.
      * ``some_finals`` — some of the day's games have scores and some do not.
        Usually a genuinely suspended game, occasionally a partial run.
      * ``no_logs``    — the day's games are final but no player logs exist.
        The scores layer worked and the log layer did not, which is the
        expensive one: props have nothing to settle against.
      * ``thin_logs``  — logs exist but from too few players to be a slate.

    Empty days are NOT reported. Off days, the All-Star break and the
    offseason all look like an empty day, and a report that cries wolf on
    every Monday in November stops being read. What is reported is a day the
    database itself says is half-finished.

    TWO RESTRICTIONS, both learned from the first run against a real DB,
    which returned 519 days and a five-year repair walk:

    **Only inside each season's own logged window.** Spring training is in
    the schedule and its games have finals, but the ingest deliberately
    never stores player logs for them — so every day from March 1st was
    reported as a hole, 14 games at a time. The window is taken from the
    data rather than from a calendar: the first and last day of that season
    that HAS logs. Anything outside it is scope, not absence.

    **Only what a re-ingest can actually fill.** ``parse_results`` returns
    completed, scored games and nothing else, so a scoreless row on a past
    date is a postponed, cancelled or suspended game that will never be
    scored. Running the ingest again cannot fix it, and listing it next to
    a repairable hole under one heading is how a report sends someone on a
    five-year walk for nothing. Those days are still returned, flagged
    ``repairable=False``, so the caller can report them under their own
    heading with their own remedy.
    """
    where = "sport=?"
    args: list = [sport]
    if start:
        where += " AND period>=?"
        args.append(start)
    if end:
        where += " AND period<=?"
        args.append(end)
    rows = conn.execute(
        f"SELECT period, season, COUNT(*) AS n, "
        f"COALESCE(SUM(home_score IS NOT NULL), 0) AS fin "
        f"FROM games WHERE {where} GROUP BY period, season ORDER BY period",
        args).fetchall()
    logs = {r[0]: (r[1], r[2]) for r in conn.execute(
        f"SELECT period, COUNT(*), COUNT(DISTINCT player) "
        f"FROM player_game_logs WHERE {where} GROUP BY period", args)}
    window = _logged_window(conn, where, args)
    out: list[dict] = []
    for r in rows:
        day, n, fin = r["period"], int(r["n"] or 0), int(r["fin"] or 0)
        lo, hi = window.get(int(r["season"] or 0), (None, None))
        if lo and not (lo <= day <= hi):
            continue                    # outside this season's logged scope
        n_logs, n_players = logs.get(day, (0, 0))
        if not fin:
            kind, detail, ok = ("no_finals",
                                f"{n} game(s) stored, none with a score", False)
        elif fin < n:
            kind, detail, ok = ("some_finals",
                                f"{fin} of {n} game(s) have a score", False)
        elif not n_logs:
            kind, detail, ok = ("no_logs",
                                f"{n} final game(s), no player logs", True)
        elif n and n_players / n < THIN_PLAYERS_PER_GAME:
            kind, detail, ok = ("thin_logs",
                                f"{n_players} player(s) across {n} game(s) — "
                                f"{n_players / n:.1f} a game, against the "
                                f"20-30 a real fixture logs", True)
        else:
            continue
        out.append({"date": day, "kind": kind, "games": n, "finals": fin,
                    "log_rows": n_logs, "players": n_players,
                    "repairable": ok, "detail": detail})
    return out


def summary(conn) -> dict:
    out: dict = {"games": {}, "scored_games": {}, "player_logs": {}, "seasons": {}}
    for sport in sports_present(conn):
        out["games"][sport] = conn.execute(
            "SELECT COUNT(*) FROM games WHERE sport=?", (sport,)).fetchone()[0]
        # Games with a final score — what team ratings and the moneyline
        # backtest actually run on. A big gap vs the raw count means an ingest
        # layer erased results.
        out["scored_games"][sport] = conn.execute(
            "SELECT COUNT(*) FROM games WHERE sport=? AND home_score IS NOT NULL "
            "AND away_score IS NOT NULL", (sport,)).fetchone()[0]
        out["player_logs"][sport] = conn.execute(
            "SELECT COUNT(*) FROM player_game_logs WHERE sport=?", (sport,)).fetchone()[0]
        out["seasons"][sport] = seasons_present(conn, sport)
    return out


def nfl_game_winds(conn, season: int) -> dict[str, float]:
    """``{game_id: wind_mph}`` for one NFL season, game_id being ``AWAY@HOME``.

    This is what fills the conditions column in a player's past-performance
    table (redesign spec §6.4). The weekly player feed carries no weather at
    all — it is the `games` table, populated by a separate ingest, that knows
    the wind — so the table showed a column of em dashes until this join
    existed.

    Keyed by game_id alone rather than (period, game_id): a matchup happens
    at most twice a season and the second meeting is at the other venue, so
    the id already differs. Weeks are therefore not needed to disambiguate,
    and not requiring them means a log whose week numbering is off by a
    playoff round still finds its game.
    """
    out: dict[str, float] = {}
    for row in conn.execute(
            "SELECT game_id, wind FROM games WHERE sport='nfl' AND season=? "
            "AND wind IS NOT NULL", (season,)):
        out[str(row["game_id"])] = float(row["wind"])
    return out
