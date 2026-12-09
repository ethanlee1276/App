# Model audit: WNBA (December 2026)

The audit's section 4 for the WNBA (docs/QELLYS_FULL_AUDIT_PROMPT.md). The season ended in October; numbers are the
public record's (web/data/record.json, 8 December: `board_learning.wnba` and `replay.wnba`) and the code's at the
commit that adds this file. The WNBA is the basketball build's second league (`nba_build.py --league wnba`), each
inherited piece measured on WNBA seasons before it went on (docs/WNBA_LAB.md); Ethan's rule set is docs/WNBA_MODEL.md.
It had no staked book; its record is the Most Likely list's.

## 4.1 The map

`nba_build.py --league wnba` → `engine/nba/pipeline.project` with the WNBA's tuning (`hoops.WNBA`) → `engine/likely`,
`engine/likelyboard`, the parlays. What the WNBA inherits and what it no longer does: docs/WNBA_MODEL.md, "What the
WNBA inherits from the NBA".

## 4.2 The scorecard

| | n | Hit | We said | z | Verdict |
|---|---|---|---|---|---|
| Most Likely, all | 299 | 59.5% | 62.3% | -0.98 | holds up |
| Most Likely, unders | 170 | 55.3% | 62.3% | -1.88 | holds up |
| Most Likely, overs | 126 | 64.3% | 62.4% | +0.43 | holds up |
| Rebounds under | 26 | 42.3% | 60.0% | -1.84 | |
| Assists over | 29 | 51.7% | 64.5% | -1.45 | |
| Assists under | 43 | 53.5% | 61.2% | -1.04 | |
| Threes under | 101 | 59.4% | 63.3% | -0.81 | |
| Threes over | 42 | 61.9% | 59.5% | +0.32 | |
| Rebounds over | 55 | 72.7% | 63.6% | +1.41 | |
| Said 55 to 64% | 217 | 56.7% | 59.9% | -0.98 | |
| Said 65 to 74% | 79 | 67.1% | 68.1% | -0.20 | |

The replay (every stored WNBA prop priced by the model): 44,006 props, Brier 0.2498, **skill −0.0009: no better than
the line**, ECE 0.028. The calibration learner's held-out test (54 games): raw 0.6688, corrected 0.6629, gain
+0.006 with its interval −0.001 to +0.014: not passed, so nothing was changed.

**What it says.** The unders over-claimed by 7 points (55% hit against 62% said, 170 picks); the overs held. The
model as a whole did not beat the line in the replay. Nothing is at stake until May.

## 4.3 Rule ablation

Done on the WNBA's seasons before the board went up (docs/WNBA_LAB.md, "What held up" and "Measured, and left off").
The open item is the spread curve, built behind the NBA's switch.

## 4.4 Distribution shape

One CV per stat until the NBA's spread switch goes on; the WNBA's curve is fitted and waiting (docs/WNBA_LAB.md).

## 4.5 Opportunity first

Minutes first (the starting fives' news, the first game back), as the NBA's.

## 4.6 The gap test

Not run: no staked book and 299 picks. Run `homecheck.py gaptest` on the WNBA's Most Likely rows before May.

## 4.7 The unmeasured markets

The rank fitter gates the WNBA's markets as it does the NBA's.

## 4.8 Systematic errors

The unders (fix #1). Rebound unders (42% on 26) and assist overs (52% on 29) are the worst slices, both small.

## 4.9 Extras, and one note for section 11

docs/WNBA_MODEL.md's last section, "The one gap worth money", says the model cannot see the WNBA's injury report. That
gap is closed in the code: `nba_build.hoops_injuries` reads ESPN's WNBA injury board (`engine/sources/espninjuries`,
LEAGUES "wnba") and keeps the worse status of two names alike. The doc gets a dated note (this commit), not a
rewrite.

## The fix list (due before May)

| # | Fix | Expected gain | Evidence | Cost |
|---|---|---|---|---|
| 1 | Unders: the calibration correction by side, refit on the season's held-out half | 7 points of over-claim on 57% of picks | 170 unders: hit 55% vs said 62% | low |
| 2 | Most Likely ranks picks within our chance first (the cross-league fix) | the split every league shows | by_price, other leagues | low |
| 3 | Re-run the replay on 2026's games with this season's tuning; if skill stays ≤ 0, the WNBA board posts as a lean, not a pick | honesty | skill −0.0009 | medium |
