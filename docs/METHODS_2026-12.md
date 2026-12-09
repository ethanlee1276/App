# The science: methods to try (December 2026)

The audit's section 8 (docs/QELLYS_FULL_AUDIT_PROMPT.md). The books run the standard equations; wins above price
come where they are thin: (a) volume and role changes priced late, (b) game script on props, (c) news before the
market moves, (d) thin markets, (e) correlation the same-game engine misprices, (f) betting before the close. Each
method below is aimed at one of those, checked first against what the engine already has (docs/INVENTORY.md and
`engine/`), and registered before anything is built (docs/AUDIT_2026-12_PLAN.md, H11 to H18). Nothing below moves a
number until its held-out test passes, in shadow first.

| # | Method | Aims at | Already in the engine | The gap | Registered test |
|---|---|---|---|---|---|
| 1 | Empirical-Bayes shrinkage toward position, role and team priors, at each stat's stabilisation point | (a), (d) | Basketball's shooting and rates reads shrink to the league's and the role's (`engine/nba/shooting`, `engine/nba/rates`; measured on the NBA, the WNBA and college); the stat spread fitted per league (`hoops_fit`) | no measured stabilisation point per stat; football, hockey and baseball rates are not shrunk to a role prior | H11: per market, held-out log-loss at the real lines lower with the shrinkage than without, every judged season |
| 2 | A residual learner on each projection (small, regularised, monotone where the direction is known), shipped as coefficients | all | `engine/deepfit` (the box's fits), `isotonic` and `conformal` calibrate the chances after the fact | nothing learns the projection's own misses by feature | H12: held-out log-loss and WAP by market better than the hand projection, the earlier half fitting and the later judging |
| 3 | Script-conditional props: P(over) = Σ P(over given script) × P(script), scripts from the sims | (b) | `gamescript` and `scriptfit` (the spread's effect on touchdowns, measured twice), the sims' scripts (engine/simgame) | props are priced on one script, the expected one | H13: held-out log-loss lower on the markets the script moves (rushing, receiving, a starter's minutes) |
| 4 | Stacked ensembles of the projection, the sim, the de-vigged sharp price and the prediction markets, weighted per market | all | each source is on the pick (`raw_prob`, `fair_consensus`, the sims' medians, `engine/kalshi` where it quotes) | no weights fitted across them | H14: per market, held-out log-loss against the close lower than the best single source |
| 5 | A close-movement model: which way a line moves before the close, and posting where CLV says to | (f) | `linemoves` (snapshots and steam), `booksharp` (which books lead, measured), `betclv`, `clvboard` | no model of the move; posts are timed by the build cycle | H15: the predicted side's CLV positive held out, and WAP on picks posted at the predicted time above those posted at others |
| 6 | A news-to-market lag clock: how long after injury, lineup or goalie news each market adjusts the teammates' props | (c) | `injurylag` (the player's own line against his filing), `engine/nba/vacancy` (who takes a ruled-out man's minutes), `newsqb` | the teammates' props are not timed against the news | H16: the median minutes to adjust per market and league, and WAP on teammates' picks posted inside that window above those after it |
| 7 | The alt-line ladder: where our curve beats the book's ladder by the most | (d) | `altcurve` (the market's curve from the ladders beside ours), the bigger lines under each pick | not a pick source; read only | H17: WAP on the rungs where ours parts from the market's by the tail gap, held out |
| 8 | Team strength done properly in each sport, opponent-adjusted with recency | (a), (b) | NFL and college EPA and success rate (`teamdex`, `teamprofiles`), college basketball's ratings (`cbbratings`), hockey's expected goals and goalie saves above expected (`engine/nhl/xg`) | the NBA's tempo-free ratings are the board's pace and four factors, not opponent-adjusted the way college's are | H18: the adjusted ratings' held-out margin and total error lower than the market's implied ones' residual, per sport |

## What can be built and measured here, and what needs the box

The box holds the history (box scores, odds snapshots, the journal); this environment holds the code and a public
record. Each method's fit and its held-out read run on the box, as the gap test and the scoreboard do; the code and
its tests are built here first, the read a `homecheck.py` command. The order, by what the record says loses the most
units now (docs/MODEL_AUDIT_<SPORT>.md, the fix lists):

1. **Method 4's first half, the market's fair against our chance (H8 is its first read).** Every league's
   priced-above picks lose: the cheapest stack is our chance pulled toward the market's fair where they part, weighted
   by market. H8 (`homecheck.py withinfirst`) reads the effect first. Built the same night: `homecheck.py blend`
   (engine/blendread), one weight per league and market between our chance and the market's fair at pick time,
   fitted on the one board's history and judged on the picks from 9 December on (H14's first half).
2. **Method 6, the lag clock**, on `injurylag`'s table: the NBA's replaced ticket versions (docs/PARLAY_AUDIT_2026-12.md,
   H10) are the same question asked of tickets.
   Its first half built the same night: `homecheck.py newslag` (engine/newslag), the teammates' lines timed
   against each OUT or DOUBTFUL filing. Read 9 December night: a window in the NBA (the teammates' lines move a
   median 18 to 115 minutes after our sight), none in the NFL (the market first by hours). Its second half, the
   NBA's teammate picks posted inside the window against those after it, registered and built 10 December
   (H16), printed by the same command.
3. **Method 3, scripts**, on the sims already kept before every game (`homecheck.py signals` opens them).
4. Methods 1, 2, 5, 7, 8 in that order.
   **All eight first halves are built (9 December, early morning)**, each a read-only `homecheck.py` command in
   RUN_NEXT 00w, pre-registered in docs/AUDIT_2026-12_PLAN.md and judged on picks or games the fit never saw:
   `shrink` (1, H11), `residual` (2, H12), `scripts` (3, H13), `blend` (4, H14), `closes` (5, H15),
   `newslag` (6, H16), the shadow book's S4 (7, H17) and `ratings` (8, H18). None changes a pick. Each second
   half is built only where its first half's read clears its bar.
   Method 7 could not wait its turn: the journal never kept the rungs, so its data starts now, the shadow book's
   S4 (the rung where our curve stands furthest above the rung's own price, once a prop a day), read at 300.

## The fix list

| # | Fix | Expected gain | Evidence | Cost |
|---|---|---|---|---|
| 1 | H8's read, then a per-market blend of our chance with the market's fair (method 4, shadow) | the priced-above picks' losses in every league | section 4 | medium |
| 2 | The teammates' lag clock on `injurylag`'s table (method 6) | early posts where the market is slow | (c) | medium |
| 3 | Script-conditional chances from the kept sims for rushing, receiving and minutes (method 3) | game-script edges the main line misses | (b) | high |
