# Model audit: NHL (December 2026)

The audit's section 4 for the NHL (docs/QELLYS_FULL_AUDIT_PROMPT.md). Numbers are the public record's (web/data/
record.json, 8 December, 17:36 UTC) and the code's at the commit that adds this file; what only the box can answer is
named with its `homecheck.py` command (`homecheck.py scoreboard` for the full scoreboard with WAP). The break-even is
the price's own, margin included. **The NHL is on probation**: graded and journaled, not bet (its board says so);
Edge has no staked NHL book for that reason.

## 4.1 The map

The pipeline: `nhl_build.py` → `engine/nhl/` (12 modules: ice time, shot attempts (shots from every attempt since
f260b6fd, verdict on the weekly `nhlattempts` read), line matchups (`nhlmatchups`, measured weekly), the starting goalie,
rest and travel like basketball's) → `engine/likely`, `engine/likelyboard`, `engine/gameparlays`, `engine/sgpx`,
`engine/potd`, `engine/longshots` (goal scorers), the hockey Sim Games (ice-time width learned at 2.15).

There is no Ethan rule set for hockey; docs/NHL_LAB.md is its lab, each idea measured on the box's seasons before
it moves a number.

## 4.2 The scorecard

| Product | Graded | Hit | Break-even (the price) | Hit − price, pts | Units (ROI) |
|---|---|---|---|---|---|
| Most Likely | 3875 | 64.9% | 66.0% | -1.1 | -5.70u (-1.5%) |
| Report picks | 772 | 67.0% | 67.3% | -0.4 | -0.32u (-0.4%) |
| Pick of the Day | 5 | 20.0% | 56.4% | -36.4 | -3.26u (-65.2%) |
| Over/Under page | 19 | 47.4% | 58.4% | -11.0 | -0.36u (-18.8%) |
| Game parlays, two legs | 393 | 47.1% (we said 47.1%) | graded at our take price | legs 66.7% vs said 68.6% | +23.45u (6.0%) |
| Game parlays, three legs | 424 | 34.7% (we said 31.6%) | graded at our take price | legs 68.7% vs said 67.9% | +61.96u (14.6%) |

Most Likely's bands:

| Our chance | n | We said | Hit | ROI |
|---|---|---|---|---|
| 0.45 to 0.60 | 914 | 57.5% | 60.0% | -0.4% |
| 0.60 to 0.75 | 2953 | 66.5% | 66.4% | -1.8% |
| 0.75 to 1.00 | 8 | 76.2% | 62.5% | -12.1% |

Most Likely by market and side, the units lost first:

| Market | Side | n | We said | Hit | Hit − said | ROI | Units |
|---|---|---|---|---|---|---|---|
| assists | under | 727 | 67.2% | 65.1% | -2.2 | -5.5% | -40.2 |
| points | under | 577 | 64.4% | 64.8% | +0.4 | -2.1% | -12.2 |
| saves | over | 216 | 62.6% | 63.9% | +1.3 | -5.4% | -11.7 |
| anytime_goal | under | 35 | 65.6% | 48.6% | -17.0 | -29.2% | -10.2 |
| blocks | over | 93 | 60.4% | 62.4% | +2.0 | -3.9% | -3.6 |
| sog | over | 876 | 63.8% | 65.2% | +1.3 | -0.3% | -2.8 |
| blocks | under | 67 | 58.1% | 58.2% | +0.1 | -3.7% | -2.5 |
| assists | over | 71 | 61.8% | 60.6% | -1.2 | -2.0% | -1.4 |
| sog | under | 277 | 61.0% | 61.4% | +0.4 | 0.1% | +0.4 |
| points | over | 529 | 63.8% | 65.2% | +1.4 | 2.0% | +10.7 |
| goals | under | 398 | 67.0% | 70.9% | +3.9 | 4.1% | +16.3 |

| The price | n | We said | It needed | Hit | ROI |
|---|---|---|---|---|---|
| above our chance | 2377 | 63.1% | 66.6% | 65.0% | -2.4% |
| within our chance | 1498 | 66.4% | 64.9% | 64.8% | -0.0% |

| Side | W-L | Units | Avg CLV |
|---|---|---|---|
| under | 1360-730 | -4.8 | -0.18 |
| over | 1155-630 | -0.9 | 0.85 |

**What it says.** The model's chances are honest in hockey (the 0.60 to 0.75 band: said 66.5%, hit 66.4%); the losses
are the price. 61% of Most Likely's picks are priced above our own chance and they lose 2.4%; the rest break even.
Assists unders are the one big leak (−40u on 727: hit 2.2 points under what we said, at heavy prices); goals unders
and points overs win. Anytime-goal unders lose badly on a small sample (hit 49% against 66% said, 35 picks). Unders'
CLV is negative (−0.18): the market moves against our unders after we post them.

## 4.3 Rule ablation

Each hockey read is measured before it moves a number (docs/NHL_LAB.md). The two weekly reads landed on Wednesday
9 December (the box's own run, 00:42 to 00:54 ET, read off the heartbeat):
* **Shots from every attempt: adopted.** "w 0.8 k 400, z 2.75 on 28812 judged games (843 skaters)": the blend of the
  attempts read and the shots read, chosen on the older half of the games and judged on the newer, beat the shots
  read alone past its pre-set bar (ADOPT_Z 2.0). The board reads the blend from this run on.
* **Line matchups: measured, the case not made.** 215 games of shift charts: a line meets the other side's same line
  1.106 times chance on the first lines, 1.057 on the second, 1.126 on the third and 1.815 on the fourth (1.166 for
  all four together). The bar written before the read was 2 or more; the fourth lines are closest. The Sim Games keep
  drawing their units unpaired, and the read runs again every Wednesday.
The ice-time width (learned 2.15) reads its tails on new games. Rest and travel: built 8 December, like basketball's;
its held-out effect is the next read.

## 4.4 Distribution shape

Counts for shots, blocks, saves, points and assists; zero-heavy scorers for goals. EXP-009 (`research/exp9_nhl_shape_box.py`)
compares shapes on the box's box scores and answered "not yet: no complete NHL season in the table"; it runs again
once one is stored.

## 4.5 Opportunity first

Built: ice time is projected (the Sim Games' width, 2.15), shot attempts from every attempt; the starting goalie
read for saves. Open: when the goalie confirmation lands against when picks post (4.9).

## 4.6 The gap test

`homecheck.py gaptest` on the NHL's Most Likely book (its 4,200 graded rows are the brief's example). The public
split above is its first read: the rows the check lets through below our chance lose.

## 4.7 The unmeasured markets

Ranked (engine/rankfit.MARKETS): anytime goals, assists, blocks, goals, points, saves, shots on goal.
`homecheck.py ranks` gives each one's AUC beside tonight's funnel.

## 4.8 Systematic errors

Unders lose a little and drift against us after posting; overs nearly break even with positive CLV. The assists under
is the bias (4.2).

## 4.9 Extras

Goalie confirmations: `starters_announced` reads them (20 on 8 December); the board posts before some land. Power-play
units and empty-net script: in the Sim Games, not on the props. Line matchups: measured weekly.

## The fix list

| # | Fix | Expected gain | Evidence | Cost |
|---|---|---|---|---|
| 1 | Most Likely ranks picks within our chance first; picks priced above it drop a tier (shadow first) | about +2.4 points of ROI on 61% of the board | 2,377 above: −2.4%; 1,498 within: 0.0% | low |
| 2 | Assists unders: rank by the edge at the price, and check the assist rate's under side | the −40u on 727 | hit 2.2 points under what we said, heavy prices | low |
| 3 | Anytime-goal unders off Most Likely until measured | the −10u on 35 | said 66%, hit 49% | low |
| 4 | Post saves picks after the goalie is confirmed | the saves overs' −11.7u on 216 | heavy-priced overs; confirmation timing | medium |
| 5 | Probation ends when its own record says so | none to bet until then | the probation reasons on the board | owner's call |
