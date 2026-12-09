# Model audit: college football (December 2026)

The audit's section 4 for college football (docs/QELLYS_FULL_AUDIT_PROMPT.md). Numbers are the public record's
(web/data/record.json, 8 December, 17:36 UTC) and the code's at the commit that adds this file; what only the box can
answer is named with its `homecheck.py` command (`homecheck.py scoreboard` for the full scoreboard with WAP). The
break-even is the price's own, margin included. Bowl season is weeks away: December is its own sport here
(`model.december_window`, through 20 January).

## 4.1 The map

The pipeline: `cfb_build.py` → `engine/cfb/` (15 modules: `ratings` (team strength and one league-wide home field,
2.47, fitted 2022 to 2024), `teamrates` (opponent-adjusted efficiency since 2 September), `context` (letdown,
lookahead, short weeks, late-season rivalries), `model` (the December window, Kelly), the player props) →
`engine/likely`, `engine/likelyboard`, `engine/gameparlays`, `engine/sgpx`, `engine/potd`, the CFB Sim Games.

Ethan's CFB Website Edition, rule by rule (docs/CFB_MODEL.md, `python3 mapcheck.py --summary`): **20 built, 6 partly
built.** Partly: December as a different sport (held, not yet verified against its own results), opponent-adjusted
efficiency, venue-specific home field (one league-wide number), situational spots, the drawdown rule, line shopping
and entry timing.

## 4.2 The scorecard

| Product | Graded | Hit | Break-even (the price) | Hit − price, pts | Units (ROI) |
|---|---|---|---|---|---|
| Edge (staked) | 299 | 56.9% | 52.5% | +4.4 | +25.08u (9.1%) |
| Most Likely | 1472 | 60.5% | 63.8% | -3.3 | -8.14u (-4.2%) |
| Report picks | 522 | 57.1% | 61.3% | -4.2 | -3.46u (-6.6%) |
| Pick of the Day | 17 | 47.1% | 53.9% | -6.8 | -1.30u (-7.7%) |
| Long Shots: touchdowns (added 9 December; the 8 December scorecard left the Long Shots out) | 71 | 4.2% (we said 8.3%) | 6.7% | -2.5 | -1.75u (-24.6%) |
| Game parlays, two legs | 165 | 40.6% (we said 39.1%) | graded at our take price | legs 61.8% vs said 62.5% | +16.03u (9.7%) |
| Game parlays, three legs | 96 | 29.2% (we said 24.3%) | graded at our take price | legs 62.3% vs said 62.4% | +21.83u (22.7%) |

Edge is college football's one product clear of the price (+4.4 points on 299). Most Likely and the report's picks
are not.

Most Likely's bands:

| Our chance | n | We said | Hit | ROI |
|---|---|---|---|---|
| 0.45 to 0.60 | 603 | 55.9% | 56.2% | -4.6% |
| 0.60 to 0.75 | 855 | 65.4% | 63.0% | -4.8% |
| 0.75 to 1.00 | 14 | 84.1% | 92.9% | 44.6% |

Most Likely by market and side, the units lost first:

| Market | Side | n | We said | Hit | Hit − said | ROI | Units |
|---|---|---|---|---|---|---|---|
| receptions | over | 197 | 63.6% | 61.4% | -2.2 | -8.8% | -17.3 |
| rush_yds | over | 228 | 64.4% | 60.5% | -3.9 | -7.1% | -16.2 |
| anytime_td | over | 100 | 59.3% | 61.0% | +1.7 | -13.5% | -13.5 |
| pass_yds | over | 120 | 65.1% | 60.8% | -4.2 | -9.9% | -11.9 |
| total | under | 47 | 58.1% | 48.9% | -9.1 | -19.9% | -9.4 |
| receptions | under | 79 | 62.5% | 53.2% | -9.3 | -9.9% | -7.8 |
| moneyline | over | 204 | 61.7% | 60.3% | -1.4 | -3.5% | -7.2 |
| pass_int | over | 18 | 59.8% | 44.4% | -15.4 | -27.1% | -4.9 |
| rec_yds | over | 188 | 64.2% | 65.4% | +1.3 | 1.1% | +2.2 |
| spread | over | 114 | 56.2% | 57.9% | +1.7 | 2.8% | +3.2 |
| pass_int | under | 24 | 61.0% | 79.2% | +18.1 | 21.6% | +5.2 |
| rush_att | over | 20 | 56.0% | 75.0% | +19.0 | 36.8% | +7.4 |

| The price | n | We said | It needed | Hit | ROI |
|---|---|---|---|---|---|
| above our chance | 1078 | 61.1% | 64.9% | 60.5% | -6.9% |
| within our chance | 394 | 63.4% | 60.8% | 60.7% | 1.1% |

| Side | W-L | Units | Avg CLV |
|---|---|---|---|
| over | 760-487 | -8.2 | 10.92 |
| under | 131-94 | +0.0 | -0.05 |

**What it says.** The clearest case in the house for the price check: the 73% of Most Likely picks priced above our
own chance lose 6.9%, the rest win 1.1%. The volume overs leak as in the NFL (receptions, rushing yards, passing
yards: −45u on 545), and they hit 2 to 4 points under what we said. Anytime touchdowns hit what we said and still lose
13.5%: the price is the problem there, not the chance. As in the NFL, the overs carry a large positive CLV (10.9)
while they lose.

## 4.3 Rule ablation

| Adjustment | Verdict | Evidence |
|---|---|---|
| Opponent-adjusted efficiency | keep | solved jointly with team strength since 2 September |
| One league-wide home field | keep, venue-specific open | 2.47 points fitted 2022 to 2024 |
| Situational spots (letdown, lookahead, short week) | keep | `engine/cfb/context` proves each from the schedule |
| December's own sport | held | the window is built; its verification waits on bowl results |

The held-out board with and without each needs the graded history on the box (the scoreboard's splits by market
first).

## 4.4 Distribution shape

As the NFL's: yardage normal, counts for receptions and attempts, scorer chances for touchdowns. The thin college
props (attempts, completions, interceptions: under 40 picks each) are too small to fit a shape on; the volume overs
are the place to look first (4.2).

## 4.5 Opportunity first

Snaps and touches come from the team's projected plays and each player's share; college depth charts are thin and
late, so a role change is read from the last games. Open: a held-out check of the touches share on bowl games, where
opt-outs move roles most.

## 4.6 The gap test

`homecheck.py gaptest` (college football is in its books); the price split above is its first read and the most
one-sided in the house.

## 4.7 The unmeasured markets

College football's ranked markets (engine/rankfit.MARKETS): passing attempts, completions, interceptions and yards,
receiving yards, receptions, rushing attempts and yards. `homecheck.py ranks` gives each one's AUC; anytime
touchdowns and the game lines are not on the list.

## 4.8 Systematic errors

Over-heavy (1,247 overs to 225 unders) and the overs lose. Totals unders lose 19.9% on 47 (we said 58%, hit 49%):
the college totals under is a market to stop picking until it is measured. Bowls and opt-outs: December's window.

## 4.9 Extras

Usage conditional on game script: the Sim Games carry it, the props do not yet. Red-zone roles: the touchdown
scenarios. QB changes and the depth chart's cascade: from the injury reads, thinner than the NFL's.

## The fix list

| # | Fix | Expected gain | Evidence | Cost |
|---|---|---|---|---|
| 1 | Most Likely ranks picks within our chance first; picks priced above it drop a tier (shadow first) | about +8 points of ROI on the 73% priced above our chance | 1,078 above: −6.9%; 394 within: +1.1% | low |
| 2 | College totals unders off Most Likely until measured | the −9.4u on 47 | said 58%, hit 49% | low |
| 3 | The volume overs: shrink toward the team's play count, held out (as the NFL's fix 2) | the −45u on 545 | hit 2 to 4 points under what we said | medium |
| 4 | Anytime touchdowns at the price: rank by the edge at the price | the −13.5u on 100 | hit what we said, lose to the price | low |
| 5 | Touchdowns on the Long Shots: our claim is twice what lands (8.3% said, 4.2% landed, 3 of 71) | an honest claim | 71 settled, too few alone | the box read: `homecheck.py longshots` (H19) reads it beside the NFL's; the off season leaves time |
