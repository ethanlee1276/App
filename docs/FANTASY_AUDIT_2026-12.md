# The fantasy page audit, December 2026

The owner, 2026-12-15: "go through the fantasy page on the site and make sure the fantasy page is up to date.
It's getting all the correct data on time ... and that it has actually been working and doing what it's
supposed to be doing ... we want to make sure that's all been recorded and we've been making the correct
selections, and if not, the model has been learning from itself."

Six readers each took one question. A second reader then tried to refute every finding against the code
and the real 2026 data. Only findings that survived are listed as found. Scratch scripts and the full
journal are not in the repo; the numbers below are the ones the second reader reproduced.

## The short answers

- **On time?** Mostly. The page moves to the new week at 06:00 ET on Tuesday, on the server and in the
  browser alike, and injury news reaches the week's file within one NFL build. It did not say how old its
  numbers were, and the free panels mixed weeks without saying so. Both fixed.
- **Correct calls?** The weekly projection beats the season average. Today's code, replayed on 2026 weeks
  4-14, ordered the higher scorer first in 72.0% of same-position pairs, against 70.8% for the season
  average (t 3.66 over 2,595 player-weeks). Its miss was 4.72 points a week, against 5.00. It has held up
  against 2023-2025 (72.3% vs 71.3%). The desks built on it were wrong in ways the projection was not.
  Players who had stopped playing were started at their full average, and lineup swaps were paired across
  positions. ESPN and Yahoo injury statuses were dropped, and trades ran past the deadline. All fixed; see
  below.
- **Recorded?** No, until now. Each build overwrote the week's file and nothing kept it, so the projections
  published for Weeks 7-14 are gone. From this change every build keeps each player's projection until his
  own kickoff, and the nightly maintenance grades each finished week (engine/fantasyrecord.py).
- **Learning from its misses?** Partly. The numbers underneath (player memory, form, the calibration curves)
  are refit every Wednesday by the deep round (engine/deepfit.py). The fantasy layer's own fit (ranges,
  chance to play) was last saved by hand on 2026-10-22 (engine/fantasyweekfit.py). Until this change,
  nothing compared what the page told people with what happened. That comparison now runs every night; a
  refit gated on it is proposed below, not built.

## Where the projection is weak (measured, not changed)

- Quarterbacks: 59.3% of pairs against 58.0% for the season average (t 1.01), the weakest position.
- Late season: the edge over the season average falls below one point of pairs after Week 8 in every
  season, 2023-2026 (2026: +2.42 in weeks 4-7, +0.57 in weeks 8-14).
- Close calls: within 2 points the projection is near a coin flip (53-59%). The Start A or B tool already
  says "too close for the numbers to split them" there (engine/fantasy_compare.py), so nothing was added.
- Touchdowns run low: actual over projected is QB ×1.49, RB ×1.55, WR ×1.21, TE ×1.32. A fitted scale
  moves the average miss toward zero but raises the absolute miss in every season, so it is not applied.

## Fixed in this change

| What the user saw | Now | Where |
|---|---|---|
| A player not on the week's board was worth his full season average however many games he had missed (Puka Nacua at 24.8 a game, no game since Week 9) | He counts at what such players scored the next week: unlisted 39.5% of his average after one missed game, 14.4% after two or more; Questionable 50.6% and 36.6%. Set on 2023-25, held out on 2026: the miss falls from 7.18 to 4.76 points (one missed) and from 8.87 to 2.86 (two or more), with the average error near zero | fantasyweek.ABSENT_SHARE, fantasy_lineup.per_game `_missed` |
| A Questionable or Doubtful player off the board counted at his full average | He counts at the designation's measured chance to play, the same as the board's own rows | fantasyweek._off_board |
| ESPN and Yahoo never passed injury statuses; IR players started | Both carry the status; every spelling (INJURY_RESERVE, O, IR-R, PUP-P, SUSP) rules him out | espnfantasy, yahoofantasy, fantasyweek.is_out |
| With no week file (Tuesday 06:00 ET to the next build) the Sleeper desk dropped Sleeper's IR/Out | Statuses and missed games apply with or without a week | fantasyweek.with_week, server.py |
| Lineup swaps paired a quarterback with a receiver (1,675 of 6,000 random rows) | Each swap is the single move re-seated; each player moves once | fantasy_lineup.lineup |
| ESPN superflex, RB/WR and WR/TE seats were not read | Slots 3, 5 and 7 are read | espnfantasy.SLOT_IDS |
| Trades after the league's deadline, built on IR players at full value | Closed past Sleeper's trade deadline, and the page says so; IR, PUP, NFI and suspended players are in no trade | fantasy_trade.deadline_passed, .tradeable |
| FAAB bids cut to the minimum in the playoffs ($2 of $40 for a +7 back) | Full scale from the first playoff week | fantasy_waivers._weeks_left |
| Usage, risers, heirs, best spots and waiver watch listed men whose "last week" was months ago (17 of 60 rows) | Only men who played their team's latest game; "Games through Week N" | fantasy.usage_board, fantasy_build |
| One heir listed twice; the share bar's "before" drawn on two bases | One row per heir, naming everyone hurt; the bar is last game against the four before | waivers.vacancies |
| A Sleeper outage unlinked the league | Only "no such user" unlinks | web/js/fantasy.js |
| The week room never said how old its numbers were | "Projections built N hours ago", with a warning past a day | web/js/fantasyweek.js |
| Nothing kept or graded the calls | Kept per kickoff in history.db `fantasy_calls`; graded nightly; the page shows the graded line beside the backtest's once a week is graded | engine/fantasyrecord.py |

## Found and still open

- **Who gets a weekly projection.** Through the production path, the share of each week's top scorers
  with no projection (2026 weeks 5-14) is QB 10.0%, RB 2.1%, WR 11.7% (of the top 36) and TE 2.5%. A
  quarterback who took over mid-season with fewer than three games (ARI's Kedon Slovis) has no row, so he
  cannot be offered as a pickup. The limits are three players per team and the three-game minimum in the
  NFL board's player selection (engine/sources/nflverse.py, engine/carry.py). Those also decide which props
  are priced, so this is the board's question, not only the fantasy page's.
- **"Best spots this week" ranks worse than the season average** (63% of pairs against 69% on 2026). Its
  pass-rate tilt is never applied (a units bug the tests lock in). Proposal: show the week file's own top
  rows there, which are measured, or retire the panel.
- **The fantasy fit is hand-run.** Proposal: refit weekly, with player memory switched off for the held-out
  season, and save only what beats the current fit on held-out weeks and on the live graded record. The
  first version proposed was refuted on two counts. Its cache, keyed on the code version, would miss almost
  every week, so the full replay (about 10 minutes and 650 MB) would run inside a Wednesday round that
  already runs late. And its held-out checks would have scored projections that already carried the
  held-out season's player memory.
- **ESPN and Yahoo trade deadlines** are not read yet (Sleeper's is).
- **Minor:** "Your season" in Week 15 says "0 times" when no regular-season games are left. The defense
  card's "implied 22.0" claims a line it may not have. Season means join on exact names, so suffixes ("Jr.")
  can miss.

## Refuted, and not acted on

- Choosing who gets a weekly projection by recent volume, not season volume: tested through the production
  path, and no better (QB 10.0% of top scorers unprojected becomes 11.7%). Relaxing the three-game minimum
  after Week 3 was already measured and rejected in engine/carry.py.
- The first coverage figures: they measured `top_players_for_week` alone, not the production `--carry`
  path. The figures above are the corrected ones.
- A "toss-up" label for close calls: already there (engine/fantasy_compare.py).
- Grading hooked inside settle_and_export: that path does not run on the box while the settle lane is
  alive. The grade runs from maintenance instead, after the NFL results ingest.

## The second review (2026-12-16)

A second review read the fixes above before they went live. Each finding it confirmed is fixed in a commit of its
own, with a test that fails on the code before it.

| What it found | Now | Where |
|---|---|---|
| The trade finder scored every deal from scratch: 130.7 s for a twelve-team Sleeper league (11 rivals) | It skips a deal only when a ceiling proves it cannot lift both lineups: the same trades on 22 leagues, 8.6 s for that league | fantasy_trade.generate |
| Past the trade deadline the search still ran, and its result was thrown away | It does not run | server.py, the Sleeper desk |
| The to-do list printed each platform's code ("Ja'Marr Chase is injury_reserve", "is o") and "is listed" for a man nobody had listed | "is on IR", "is out", "is suspended"; "missed his team's last game" | fantasyweek.out_label, fantasy_todo |
| Week 18's Saturday games ended the season a day early, so the missed-games marks came off for Sunday (2025: 247 marked at Week 17's end, 0 that Saturday) | The season ends when every club that played Week 17 has played Week 18 (250 marked that Saturday) | fantasy_lineup.per_game |
| The missed-games note quoted PPR points in every league (7.9 beside a half-PPR row of 6.71) | The row's own points, in the league's scoring | web/js/fantasyweek.js `seat` |
| The record's floor of 100 skill players a file would have kept no playoff round after the wild cards | 3 a club on the file | fantasyrecord.MIN_PER_CLUB |
| The injuries page ranked the next man up by season share and named heirs ruled out themselves, so it and the waivers room disagreed (under Ollie Gordon II: Jaylen Wright first on one, Kaytron Allen on the other) | Both rank on his last game's share, and neither names a ruled-out heir | waivers.next_up |
| A traded man's weeks were divided by his new club's totals (Kendre Miller: 20 New Orleans carries over Dallas's 15 in Week 6; a four-week share of 63.8% for a true 47.5%) | Each week over the club he played for that week | fantasy._weekly, usage_board |
| A Sleeper name the server can never look up (an email, a name with a space) stayed linked behind "reload in a minute" | It is unlinked, with the reason; an account with no league says so | web/js/fantasy.js, web/js/account.js |
| "Games through Week N" named the latest week anyone had played, so Thursday's game moved it on before the other clubs had played | The week at least half the clubs have played, then "and one Week N+1 game" | fantasy.games_through |
| In a superflex the change list could pair a ruled-out quarterback with a skill player while a quarterback came in, and show a change that loses points (112 of 7,637 rows) | The pairing is chosen as a whole (the Hungarian method). On 19,973 random lineups: 0 losing rows (580 before), 0 such quarterback pairings (462 before) | fantasy_lineup._pairing |

Corrections to "Fixed in this change" above: the lineup-swaps row held in standard leagues but not always in a
superflex (the last row here), and the "Games through Week N" it describes is the label as now defined.

Still open: "missed his team's last game" means no statistic in it. Of 475 players the desks marked that way
(Weeks 4 to 15, averaging 5 points or more over 3 games or more), 27 had played at least a quarter of the snaps
without recording one. The 39.5% and 14.4% shares were fitted on the same definition, so they hold on average; a
refit on snap counts would sharpen them, once the box is confirmed to keep snap shares.

Refuted: the free panels' offseason filter is a product choice, not a bug.
