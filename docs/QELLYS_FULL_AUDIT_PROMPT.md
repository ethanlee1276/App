# Qellys Book — full audit, every model in every sport, and more winning picks

You're working in the Qellys Book repo (`ethanlee1276/App`, live at qellysbook.com): a multi-sport betting model (NFL, CFB, MLB, NBA, WNBA, NCAAB, NHL, UFC) plus the prediction desk and fantasy. The engine and tests are Python on stdlib, `web/` is a no-build SPA, tests run through `run_tests.py`, and production runs on the droplet.

This is a long, multi-session job. Read all of it before you start, then work through it in order. Every change follows the rules in "How to work".

The owner is Ethan. In anything public-facing he is **Zeno**. Never put "Ethan" in user-visible copy.

---

## What Ethan is asking for, in his words

> "I want more winning bets on the site. I want the users to experience more wins. I want the picks of the day to be better. I want all of that to be better."

> "We're just trying to know what's gonna happen in a game ... there is obviously a science behind it. Like, we predicted that Jaxon Smith-Njigba was going to go under on his receptions last night, and we were able to use a combination of game sims and stuff."

> "Audit the models for every sport ... the game report picks and the most likely bets and the edge bets and the same game parlay X bets, and add and improve to all the models ... Those models were created by me, not an AI, so we can improve on those models. I'm sure for every sport we can improve on."

> "Think of and invent and implement new features on the site and new ideas."

He also wants a full visual audit (every phone and desktop shape, portrait and landscape) and a code and speed audit, and he wants you to keep going on the Sim Games and game reports already in progress.

---

## The goal, stated so it can't be gamed

The target is more winning bets. Measure it so that it means users win more, not that prices got shorter.

**Wins above price (WAP)** is a set of graded picks' hit rate minus the hit rate their prices implied (the de-vigged chance at the price we posted). The Record already prints both halves: "hit 67% (we said 65%, the price said 67%)". That set's WAP is 0.

- **Positive WAP means we knew what was going to happen better than the book did.** That's Ethan's "know what's going to happen in a game", in a form you can count.
- **More wins from shorter prices isn't progress.** A −400 that wins 80% adds wins and no knowledge.
- **Report every result by price band.** Each result shows hit %, we said, the price said, WAP, units, n and a 95% interval, split into −250…−181, −180…−141, −140…−111, −110…+110 and plus money. A change that raises the hit rate but lowers WAP or units is a regression.
- **Keep Ethan's price caps.** Nothing heavier than −250 on any board or parlay leg (`likely.admissible` already caps it).
- **Know what each number is for.** Calibration (we said vs landed) and ranking (AUC) are the means. WAP and units are the scoreboard. CLV (our posted price against the close) is the early warning, because it reads within weeks.

---

## Where things stand: read off the live site, 8 Dec 2026, about 4:35 PM ET

Re-read these on the box before you rely on them. They're the baseline every change is measured against.

| Product | What the Record showed | What it says |
|---|---|---|
| NHL Most Likely picks | 2,736–1,464 (65% hit), −2.7u, −0.6% ROI over 4,200; this week hit 67%, we said 65%, the price said 67% | It wins a lot, but no more often than the price says. WAP ≈ 0. |
| NBA Most Likely, this week | 180–109, hit 62%, we said 60%, the price said 61%, +0.8u | Same pattern. |
| NBA Edge picks, this week | 37–28, hit 57%, we said 53%, the price said 49%, +7.7u | Positive WAP on a small sample. Track it; don't trust it yet. |
| Staked picks, lifetime | NBA +3.0% ROI (4,738 graded), NFL +2.8% (722), CFB +9.1% (299) | Modestly positive at real prices. |
| Game reports' own picks | NFL 31–18, NBA 29–8, NHL 24–6, CFB 43–36 (−1.4% ROI) | High hit rates on tiny samples. |
| Pick of the Day | 37–39, −6.64u, 49% hit; a pick on only 20 of the last 28 slates; NBA 10–13, CFB 8–9, NCAAB 3–4 | The weakest product. It's priced off a sharp book's fair, which is the model's weakest skill, not off likelihood, its strongest. |
| NFL game parlays | 3-leg: 24 of 97 tickets (25%), legs 64%. 2-leg: 44 of 112 (39%), legs 64%. TD pairs: 26 of 119 (22%) | Independent legs at 64% would make 3-leg tickets hit about 26%. They hit 25%, so the correlation the tickets count on isn't showing up yet. |
| NFL SGPX | 7 of 14 (50%), legs 72%; 2-leg 8 of 13 (62%), legs 73%; TD 5 of 15 (33%) | Legs taken from the day's best across games hit more often than legs from one game (72–73% vs 64%). |
| Parlay and SGPX **units** | NFL SGPX +44.4%, CFB SGPX +51.3%, NBA game parlays +21.9% ROI | **Not real money.** `parlayledger` grades every ticket at "the least price its card says to take it at": our own fair price plus `gameparlays.TAKE_EDGE` (5%), not a FanDuel or DraftKings quote. A perfectly calibrated ticket shows about +5% by construction. The ticket hit rates are real; the units aren't. |
| NFL Sim Games | 14 games graded: winners 8 of 14; 61% of picks won (sims said 61%); 83% of player lines inside their range (target 80%); 7.4-point average miss on a team's score | Calibrated so far, but 14 games proves nothing either way. |
| Most Likely, NBA, today | 54 shown, 177 turned down; 95 of those for "no measured ranking for this market yet" | More than half of what's turned down has never been measured. That's free headroom. |

Two things follow from this table and shape everything below:

1. **The boards know what happens about as well as the book does, and not better.** Most Likely hits 62–67%, but the prices said 61–67%. The work is to push "hit %" above "the price said %". Being right a lot isn't enough; the picks have to be right more often than the price says.
2. **The Record mixes real-money units with units graded at our own price.** Until parlays are graded at real quotes, their units aren't evidence, and they shouldn't be marketed.

---

## How to work (non-negotiable, every phase)

- **Measure before you claim and before you change.** Every model change names the number it's meant to move (normally WAP, by band), reproduces the before on the same instrument, and reports the after. Visual changes follow the DESIGN_QUEUE protocol: the same Playwright script runs before and after.
- **Hold out, or it didn't happen.** Fit on older games and judge on newer ones, splitting by date, never by shuffled rows. Use the repo's adopt gates (`ADOPT_Z`, paired log-loss against the incumbent, `engine/prereg.py` pre-registration). Every exciting small sample in this repo's history has vanished at 3–6x the data (STRATEGY.md). Assume yours will too until a held-out read says otherwise.
- **Know your sample size.** Telling a 2-point WAP apart from zero takes roughly 2,500 picks per arm. A Pick of the Day makes one pick a day per league, so test POTD rules on the whole Most Likely history (thousands of rows), never on the POTD's own 76 picks.
- **Beware the winner's curse.** Picking the top rows by any score inflates that score. Read `docs/SELECTION_CORRECTION.md` and correct for it.
- **The market is the prior.** Keep `temper_edge`, the credibility caps and the shrink toward the de-vigged price unless a held-out WAP test says to loosen them. "This pick looks right" is never a reason.
- **Shadow first.** Build a new model, signal or pick rule, then log and grade it in shadow (never shown as a pick, never staked) until it passes a pre-registered bar. This is the same pattern as `drivesim.ENABLED = False` and the "adopted / held" fit files. Ethan decides when a product switches over.
- **Never rewrite history.** Don't re-grade, delete or re-price anything on the record. New logic applies from now on, and the record notes the date it changed.
- **Lose nothing.** No page, board, field or feature disappears. Things can move; nothing vanishes.
- **One change, one commit, one test.** Tests go under `tests/`: stdlib only, Python 3.9-compatible, run by `run_tests.py` (`--browser` for anything visual). Commit messages follow the repo's style: one plain sentence saying what is now true.
- **Box work goes in `docs/RUN_NEXT.md`.** Anything that has to run on the droplet (refits, backfills, reading the live record) goes there as a one-line command, saying when to run it and what output to paste back. Prefer a read-only `homecheck.py` subcommand to a heredoc.
- **No secrets, no paywall or billing changes.** Leave `QB_PAYWALL`, billing, keys and `/etc/qellys/env` alone. Add no paid data source without its cost and terms in `docs/DATA_SOURCES.md` and Ethan's yes.
- **Respect every source's terms.** Don't get around a 403 or a refusal by trying another route. Don't use anything whose terms forbid commercial use.
- **Treat Ethan's rules as hypotheses with priors.** He wrote the instruction sets himself. Each rule is a prior belief:
  - keep it where the data agrees;
  - re-size it where the idea is right but the size is wrong;
  - retire it where it hurts.

  Write down which one happened and why. Don't throw a rule out for being hand-made, and don't keep it because it's his.

---

## 0. Read, and finish what's in flight

1. **Read the docs, in this order:**
   - `README.md`, `STRATEGY.md`, and `docs/RUN_NEXT.md` ("Pick up here" is the live state);
   - `docs/SIM_DATA_AUDIT.md`, `docs/PARLAY_MODEL.md`, `docs/LIKELY_GAME_LINES.md`, `docs/SELECTION_CORRECTION.md` and `docs/PICK_OF_THE_DAY.md`;
   - every `docs/*_MODEL.md` and `docs/*_LAB.md`;
   - `docs/DESIGN_QUEUE.md`, `docs/VISUAL_AUDIT.md` and `docs/REDESIGN_DECISIONS.md`;
   - `docs/INVENTORY.md`, `docs/DATA_SOURCES.md` and `docs/IDEAS.md`.
2. **Read these modules' docstrings:**
   - in `engine/`: `likely`, `likelyboard`, `potd`, `betting`, `gamereport`, `reportbets`, `simrecord` and `reportrecord`;
   - the sims: `simgame`, `simgameboard`, `simcourt`, `simrink`, `simdiamond`, `simfight`, `playsim` and `drivesim`;
   - the parlays: `gameparlays`, `sgpx`, `parlays`, `parlayledger` and `legfit`.
3. **Finish the in-flight Sim Games and game report work first:** the NFL sim versions, the open SIM_DATA_AUDIT items, college basketball's next version, and SGPX in every sport. Reach a clean stopping point, with no half-bumped VERSION and nothing left ungraded.
4. **Start `docs/AUDIT_2026-12_PLAN.md`**, the hand-off file for later sessions. It holds what was in flight, what you finished, the order you'll run everything below, and (added as you go) every hypothesis with its result. Failed ideas stay written down as failed, so nobody runs them again.

## 1. Day one: start the clocks

Shadow tests need games to pile up, so start them before the long visual and code phases.

1. **The scoreboard.** Add a read-only `homecheck.py scoreboard` (or extend `recordcheck.py`) that prints the table above.
   - **Rows:** every sport × product (Most Likely by tier, Edge, report picks, POTD, game 3-leg, game 2-leg, TD pairs, each SGPX kind, Long Shots, Sim Game picks) × window (7 days, 30 days, season).
   - **Each line:** n, hit %, we said, the price said, WAP with a 95% interval, units at real prices, CLV, and the breakdown by price band.
   - **Parlay lines also show:** leg hit %, ticket hit %, what independent legs would have hit, the joint we claimed, which leg killed each losing ticket (by market and kind), and the same legs bet as singles (PARLAY_MODEL §0.3).

   Put the command in RUN_NEXT and ask Ethan to paste its output. **Don't tune anything until you've read it.**
2. **Start these shadow logs now**, each pre-registered with its pass bar:
   - a **Likely POTD** next to the current POTD, every league, every day (§6);
   - **gap buckets:** each Most Likely row's gap between our chance and the price's chance, saved going forward so §4.6 has forward data as well as history;
   - **SGP quotes:** a way to record a real book price on posted tickets (§5).

## 2. Visual audit: every screen, every shape

**Instrument.** Use the repo's Playwright setup: Chromium at `/opt/pw-browsers/`, a fixture server over `web/`, `rendercheck.py` and the `--browser` tests. Extend `rendercheck.py` instead of writing a parallel tool. Use fixture boards with real-shaped data for every sport, plus empty, off-season and error states.

**Emulate devices, don't just set widths.** Use Playwright's device descriptors (`isMobile`, `hasTouch`, `deviceScaleFactor`) so that `(hover: none)`, `(pointer: coarse)` and touch behaviour actually run. **Run WebKit as well as Chromium**, because iPhone browsers render with WebKit, and WebKit handles `100vh`/`100dvh`, safe areas and sticky positioning differently. Install WebKit for Playwright if it's missing. A check in Ethan's desktop Chrome on 8 Dec couldn't get the window below about 800 px, so nobody has checked the phone shapes by hand. They have to be checked here.

**Matrix.** Cover every page:

- every game, pick, team and player page;
- Sim Games for each sport;
- game reports: pregame, live and final;
- Most Likely, Report Picks, and Best Parlays/SGPX;
- the Record, all six tabs;
- the slip and My Bets;
- account and settings, plus sign-in, sign-up and reset;
- the More sheet, the Owner desk and the Simple view.

Run each one at:
- phones, portrait: 320×568, 360×740, 375×667, 390×844, 393×852, 414×896 and 430×932;
- phones, landscape: 568×320, 667×375, 844×390 and 932×430;
- tablets: 768×1024, 820×1180 and 1024×1366, each in both orientations;
- desktop: 1280×800, 1440×900, 1920×1080 and 2560×1440.

Each viewport runs in dark and light theme, signed out and signed in as a member, and with reduced motion on and off. Also check the installed (standalone) PWA and 200% text zoom.

**Automated bug checks.** Flag:
- horizontal overflow;
- clipped or overlapping text, and names that wrap badly;
- touch targets under 44×44;
- anything colliding with the header, tab bar or slip;
- content hidden under the landscape keyboard or the safe areas;
- tables that don't scroll inside their own box;
- broken or stretched images and SVGs, and fallbacks that never show;
- layout shift after data arrives (CLS);
- contrast below WCAG AA (`contrast.py`);
- invisible focus states and keyboard traps;
- emoji and `::before` leaks (see the DESIGN_QUEUE's "two rules");
- light-theme asset errors;
- spacing, radius, type and button styles drifting between pages.

**Taste.** The whole app should read as **Night Form**: bone and amber on black, a Bodoni masthead, agate past-performance tables, engraved venue marks. Work on hierarchy and reading order on a phone, especially how a game report scans top to bottom and how a Sim Game reads on a phone held sideways.

**Output.**
- Write `docs/VISUAL_AUDIT_2026-12.md`: each finding with its page, viewport, engine, a screenshot, its severity and the fix, plus a contact sheet for each page.
- Fix the worst findings first.
- Put taste items in DESIGN_QUEUE, one item per commit, with before and after shots.
- Pin the worst bug classes as permanent browser tests: overflow at 320, landscape phones, tab-bar overlap, touch targets, and a WebKit pass.

## 3. Code health and speed

**Code health.**
- **Dead code:** find it with `engine/wiremap.py` and `tools/inventory.mjs`. Delete only with proof that nothing reaches it.
- **Silent failures:** continue the sweep. Every fallback says on the board why it fell back.
- **Stale paths:** freshness that's never checked, caches without a TTL, and fit files nobody refits. Extend `freshness.py` and `bugscan.py`.
- **Season states:** every sport's in-season, off-season and playoff states, on every board.
- **Empty tests:** tests that pass trivially or only test a mock.
- **The giant files** (`launch.py` ~730 KB, `server.py` ~430 KB, `styles.css` ~680 KB): split them only where their size has a real cost, and without changing behaviour.

**Speed.** Measure first with `tools/lighthouse_check.py` against its baseline, on throttled mobile. Then cover:
- critical CSS per view, and purging rules that nothing renders;
- loading each view's JS only when it opens (the Simple view's 8 Dec preload is the pattern);
- per-game payloads instead of whole boards;
- brotli or gzip in Caddy;
- `Cache-Control` and ETag on the feeds;
- stale-while-revalidate in the service worker, with a visible "updated X min ago";
- SSE or long-poll for the live pages;
- p95 latency per endpoint (add timing where there's none);
- SQLite indexes on the hot record and history queries (check with `EXPLAIN QUERY PLAN`);
- build and sim wall time.

Write the before and after for all of it in `docs/SPEED_2026-12.md`.

## 4. The model audit: every sport, every product (the main event)

Write one `docs/MODEL_AUDIT_<SPORT>.md` per sport, covering every product: Most Likely by tier, Edge picks, the game reports' picks and reads, game parlays, SGPX, Long Shots, POTD and Sim Game picks.

- **In season now:** NFL, CFB, NBA, NCAAB and NHL.
- **On history only:** MLB and WNBA while they're out of season, and UFC (46 graded bets) and NCAAB (158) wherever their samples are too thin to fit.

**4.1 Map the model.** List the sport's pipeline files. Then go through every rule in Ethan's instruction set for that sport (NFL v2, Scalpy 2.0 for MLB, CFB Website Edition, Scalpy 3.0 for the NBA, WNBA Website Edition, Scalpy MMA 1.0, and the parlay set) and mark each one **built**, **partly built** or **not built**, with its file and line.

**4.2 The scorecard.** For each market × product: n, hit, we said, the price said, WAP by band, units, CLV and AUC. Sort by where WAP is most negative on the largest n. That's the fix list.

**4.3 Rule ablation.** Take every adjustment that moves a number:
- matchup multipliers, pace, and home/away;
- rest and back-to-backs, and travel;
- weather;
- injury knock-ons, and usage and vacancy;
- the umpire, ref or whistle, and coordinator tendencies;
- the form blend's weights and the variance floors.

For each one, measure its marginal effect held out: the board with the rule against the board without it, on log-loss and WAP. Then do one of three things:
- **keep** it if it earns;
- **re-size** it if the idea is right and the size is wrong: fit the coefficient with Ethan's hand-set value as the prior, shrinking toward that value as much as the evidence is thin;
- **retire** it if it hurts, behind a shadow period.

Report each verdict in plain words.

**4.4 Distribution shape, market by market.** The README describes prop hit probabilities as coming from a normal model. For low counts, a normal curve is wrong at half-point lines and in the tails. That covers receptions, assists, steals, blocks, threes, shots, strikeouts and points under 10, which are exactly the markets Most Likely leans on.

For every market, check which shape is used now. Compare it against discrete fits on held-out log-loss at the real lines:
- negative binomial / Poisson-gamma for counts;
- zero-inflated for scorers and goals;
- beta-binomial for rates such as catch % and FT %.

Some of this exists (`research/exp8_nba_shape_box.py`, `exp9_nhl_shape_box.py`, `shapecheck.py`). Finish it everywhere it isn't done.

**4.5 Opportunity first.** In every sport, project volume separately from efficiency, with its own uncertainty:
- snaps, routes, targets and carries;
- minutes and usage;
- time on ice and shot attempts;
- plate appearances and pitch counts;
- fight rounds.

Most prop misses are volume misses: a role change, a blowout, foul trouble, a minutes limit, garbage time. Model minutes and time on ice using the sim's game script and blowout risk, and model injury returns with their minute restrictions.

**4.6 The gap test (the single most important experiment).** Most Likely's market check keeps only rows where our chance is close to the price's. That's protective, because the model's big disagreements have been noise (edge AUC 0.468). But by design it also caps the board at WAP ≈ 0.

Test the middle ground on existing history: NHL's Most Likely book alone has 4,200 graded rows, and the NBA's staked book has 4,738.
- Bucket the rows by our chance minus the price's: −10 to −5, −5 to 0, 0 to +5, +5 to +10.
- Split the buckets by market and by each market's measured AUC.
- In each bucket, read the hit rate against the price-said rate, corrected for selection.

If modest positive gaps on well-ranked markets show positive WAP held out, that's the lever: let those rows rank higher, in shadow first. If they don't, write it down and keep the check.

**4.7 Measure the unmeasured markets.** Of the 177 NBA rows turned down today, 95 were for "no measured ranking for this market yet". Backfill each market's ranking AUC from history in every sport, so the markets that rank well can join the pool. A bigger qualified pool means better top picks.

**4.8 Hunt systematic errors.** Look for bias in:
- overs vs unders, and favourites vs dogs;
- stars vs role players;
- home vs away, and national TV vs not;
- early vs late season;
- rest spots and weather.

Fix what you find as fitted corrections, held out.

**4.9 Per-sport extras, at least:**
- **NFL/CFB:** usage conditional on game script; pass rate over expected by score and time; red-zone roles; QB changes; the depth chart's injury cascade.
- **NBA/WNBA/NCAAB:** minutes under blowout and foul risk; vacancy redistribution (`nbavacancy`); pace and possessions; back-to-back legs; the referee crew's whistle.
- **NHL:** when goalie confirmations land; power-play unit changes; empty-net and late-game script for points and shots props; line matchups (`nhlmatchups`).
- **MLB, before spring:** pitch mix against batter splits; the umpire's zone; park and weather carry; bullpen state; lineup spot to plate appearances.
- **UFC:** too thin to fit. Keep the priors and grade.

Each sport's doc ends with a ranked fix list giving each fix's expected WAP gain, the evidence for it and its cost. Then do the fixes in that order, one commit each, through shadow.

## 5. Same-game parlays and SGPX

**Make the units real.**
- Add an owner "log the book's price" control on every posted ticket.
- Harvest real SGP and SGPX prices from slips users upload (`engine/slipread` and the slip modules) into `quoted_dec`.
- Fill the by-book SGP tax table that `parlayledger` already declares.
- Until a product has real quotes on enough tickets, the Record labels its units "graded at our take price, not a book quote", and the scoreboard keeps them apart from real-money units.

**Fewer, stronger, shorter.** On the record so far, 2-leg tickets hit 39% against 25% for 3-leg, and SGPX legs hit 72–73% against 64% for single-game legs. Test these pairs, judged on how often tickets hit and on units at real or estimated prices:
- 2-leg vs 3-leg;
- SGPX built from the day's strongest legs vs single-game tickets;
- cross-game tickets of independent legs (priced as plain parlays, so with no same-game correlation tax) vs same-game tickets;
- singles vs parlays.

Move the products toward whatever wins, and show the comparison on the page.

**Joint calibration.** Compare the joint chance we claimed with how often tickets actually hit, bucket by bucket. If tickets hit at the independent rate, the correlation priors are crediting links that aren't there. Then either re-fit them (`corrfit`, `legfit`) or take a sport's joints from its sim, once `simrecon` shows the sim's joints beat the copula priors.

**Leg killers.** Find the leg kinds that sink tickets, and bar or discount them on tickets.

**One-story tickets (experiment).** Build tickets whose legs all win in the sim's most likely game script ("Lions lead early, Gibbs closes it out"). Grade them against tickets built the current way.

## 6. Pick of the Day

The POTD is 37–39, −6.64u, 49% hit, and it sits out about 30% of slates. It's priced off a sharp book's fair, which is the model's weakest skill.

- **Shadow a Likely POTD.** For each league each day, after inactives, take the top Most Likely pick inside a price band. Start the band at −200 to +120 and tune it held out. The pick needs the most independent signals agreeing (§7) and a clean "how this loses" (§9). Backtest the rule on the full Most Likely history first, then run it in shadow next to the current POTD for a pre-registered sample.
- **Switch when the shadow earns it:** it wins more often than the price said (positive WAP) and loses no more units than the current POTD. Ethan makes the call.
- **A pick every day.** Users want one. "No bet" appears only when nothing clears the band's bar, and the card says why in one line.

## 7. Sim Games and game reports

**Finish SIM_DATA_AUDIT.** For each sport, `simrecord` reports the PIT spread, band coverage, Brier against the market, and pick WAP.
- Fix systematic misses as VERSION bumps, each graded before the next.
- Feed in the items listed as "in our database already, not yet in the sims", one at a time, held out.
- Don't tune a sim on a sample its own record can't support. The NFL has 14 graded games.

**The Smith-Njigba pattern.** Pull Ethan's example from the record: the Jaxon Smith-Njigba receptions under. Write down every signal it had:
- the sim's median and range against the line;
- the matchup read and the game script;
- the price and how the line moved.

Then find every past pick with the same signature (the sim's median on the other side of the line from the price's favoured side, with the matchup agreeing) and measure its WAP. If the signature wins above price, make it a named signal and give it weight. If it doesn't, say so.

**Confluence.** For every pick, count how many independent reads agree: the projection, the sim's median, the matchup read, the script, the line's move, a sharp book, and the prediction markets. Measure WAP by that count. If more agreement means more wins above price, use the count in Most Likely's tiers, in the POTD and in the parlay legs, and show it on the pick.

**Reports.**
- Use `reportrecord` to rank each kind of read against its own baseline, not against 50%. Promote the kinds that beat it into the report's picks, and demote the ones that don't.
- Make `contradictions.py` check that the report's picks, its parlays and the sim never disagree inside one game.
- Each report says at the top how its kinds of read have done this season.

## 8. The science: methods to try

The books already run the standard equations (ratings, Poisson, simulation, correlation), with sharp money correcting them. Wins above price come from where the books are thin:
- **(a)** volume and role changes, priced late;
- **(b)** game-script effects on props;
- **(c)** news that lands before the market moves;
- **(d)** thin markets: alt lines, role players, small college games, the WNBA, early-week lines;
- **(e)** correlation the SGP engine misprices;
- **(f)** betting earlier than the close.

Aim each method at one of these. First check `docs/INVENTORY.md` and `engine/`, because much of this already exists in part: `booksharp`, `stale_lines`, `kalshiprops`, `linemoves`, `altcurve`, `injurylag`, `lineupwatch`, `newsqb`, `nbavacancy`, `isotonic`, `conformal`. Pre-register each method, build it in shadow, and measure it.

1. **Empirical-Bayes / hierarchical shrinkage.** Shrink player rates toward position, role and team priors, using each stat's measured stabilisation point. This matters most for rookies, role changes, college and the WNBA.
2. **A residual learner** on top of each projection: a small gradient-boosted or regularised model trained on what the hand rules missed, with monotonic constraints wherever the direction is known, and gated on held-out log-loss. The tests stay stdlib; the fit can run wherever the box's environment allows and ship as coefficients.
3. **Script-conditional props:** P(over) = the sum over scripts of P(over | script) × P(script), with the scripts taken from the sims.
4. **Stacked ensembles** of the projection, the sim, the de-vigged sharp price and the prediction markets. Weight them per market on held-out data, and judge them on log-loss against the close.
5. **A close-movement model.** Predict which way a line moves before the close, take the side the market is moving toward, and time posts where CLV says to (`bettiming`).
6. **A news-to-market lag clock.** Measure how long after injury, lineup or goalie news each market finishes adjusting the teammates' props, and post inside that window.
7. **The alt-line ladder.** Find where our curve beats the book's alt ladder by the most (`altcurve`). The same work powers the "safer line" for users (§9).
8. **Team strength done properly in each sport:** EPA and success rate (NFL/CFB), tempo-free efficiency (basketball), expected goals and goalie saves above expected (NHL). Each with opponent adjustment and recency, and checked against what already exists.

## 9. Invent and build new things

Ethan asked for ideas nobody has had. Each one below is a candidate built from data the site already holds. Score each in `docs/IDEAS.md` by value per unit of work, then build the top ones one commit at a time, behind flags wherever they touch picks.

1. **"How this loses" on every pick.** Show the sim's two likeliest losing paths and how often each happens ("loses if Seattle leads by 14+ at half, about 1 in 5 sims"). It doubles as a filter: a pick whose losing path is the game's most likely script is a weak pick.
2. **What-if Sim.** A user takes a player out or changes the weather or the pace, and the game re-sims. Precompute the common questions ("if X sits"). Built from `simgame`, `qbscenario` and `nbavacancy`.
3. **Watch the pick hit.** Tap a pick to see three short sim snippets where it hits and one where it misses.
4. **Safer line.** Next to each pick, show the alt line where our chance is about 75% and the price is still no heavier than −200. Same read, more wins.
5. **Confluence meter.** How many independent reads agree, each with its own track record (§7).
6. **Live parlay sweat and hedge helper.** While legs are still to play, show the live chance each one hits, and the fair value of a hedge or of a cash-out offer the user types in. It helps users lock wins in. Built from `livewp`, `proplive` and `sweat`.
7. **Live alerts that matter.** Push when the live state makes a pregame pick much more or much less likely: a blowout benching the starters, or a goalie pulled.
8. **"Bet now or wait" badge.** From the close-movement model: whether this price is likely to get worse before the game.
9. **Beat-the-close receipts.** Every pick shows the price we posted next to where it closed, so users see the site got the better number even on a loss.
10. **Your edge map.** From a user's Tail/Fade history, the sports and markets where the site's picks have won for them, with their feed leading with those.
11. **What the model learned this week.** An auto-written note, in plain words, of the model changes the record drove.
12. **Ask the record.** Answer questions like "How do our NBA rebound unders do on back-to-backs?" from the record with safe, templated queries (extend `askbot`).
13. **Social kit for the owner.** POTD cards, win cards and weekly recaps rendered in Night Form for Instagram (@Zenos_props, branded Qellys Book, signed as Zeno). Reel covers brand the series and never show the picks.
14. **Anything better you find while doing the work.** Write it up the same way before you build it.

## 10. Data we could add

Before ingesting anything, check `docs/INVENTORY.md` and `docs/DATA_SOURCES.md`, write down the source's terms, and get Ethan's yes for anything paid. Candidates to evaluate:
- FTN's NFL charting via nflverse: play-action, motion, blitzers, catchable targets and drops. Check its licence.
- collegefootballdata's PPA, havoc, returning production, talent composite and recruiting. Ethan wants recruiting and high-school data in the CFB model.
- Referee and umpire assignments that aren't already read.
- Travel distance and altitude.
- Prediction-market props.
- Any free, terms-clean feed that a held-out test could show matters.

Each one gets one hypothesis and one held-out test before it touches a board.

## 11. Show the truth on the site

- Every product's page leads with its own line in the Record's language ("hit X% · we said Y% · the price said Z%"), plus units at real prices.
- Parlay and SGPX units carry the "graded at our take price" label until real quotes back them.
- When a product is losing over a meaningful sample, its page says so plainly and points to what is working.

---

## Reporting back

At the end of each session, update `docs/AUDIT_2026-12_PLAN.md` and `docs/RUN_NEXT.md`, and give Ethan a short summary:
- what shipped;
- what WAP and units did, before and after, by product and sport;
- what's waiting on a box command or on his decision;
- the single next item.

Lead with any number that went the wrong way. A result that hasn't survived a held-out read is "not proven yet", never "working".
