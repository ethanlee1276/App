# Handoff checks, 20 December 2026

Compared the briefing with the live branch at d24d3ef2 and the public heartbeat
stamped 2026-12-20T06:49:26. Check current GitHub branches and docs/CHATS.md
before resuming. An empty claim list cannot identify work in an older session.

## MLB lineup performance is already included

The September change ec897295 on claude/mlb-build-perf-g7r4nu appears as
d1517b46 on live. Both commits have the same stable Git patch ID
`a828e86449358f17fe7b9d878160568f86baaffe`. The stage timer and both test
files match. The current code passed all 15 simjoint and 8 stagetime tests.
A trial merge reported conflicts in engine/mlb/pipeline.py and mlb_build.py.
Keep the current implementation. For a similar check use
`git cherry -v origin/claude/sports-betting-app-vhgmho origin/BRANCH`.
A minus sign marks an equivalent patch under a different commit ID.

## NBA calibration still needs per-market timings

The public heartbeat identified one CPU, load averages of 3.3, 3.8 and 4.6,
and nba_count alone left in the 9 December round. The oldest of 11 NBA fits
was dated 17 October and the newest 20 December. At that sample the weekly
deepfit job was still marked running 160 minutes after its recorded start.
That interval covers the job. It cannot establish the duration of a market.

In engine/deepfit.py, run_round gives its first runnable piece the remaining
budget without a time estimate check. _run_count_fit allows each market up to
45 minutes within the 50-minute round. A timeout only counts as tried when
both the allowance and elapsed time reach 40.5 minutes. A shorter timeout
leaves the market due. A finished fit is checked for its stored stamp.
The existing whole-bound and catch-up tests passed (five checks).

Before changing the limits, compare the deepfit start, completion and timeout
lines by market across two runs. Check the process exit against the weekly
status and which market stamps persisted. The public snapshot lacks these
details. No model settings, ticket selection or server state changed here.

## NBA update, 20 December 2026, round completed

The public heartbeat at 09:02:17 server time showed only pts in
nba_switches.count.store.off_curve and only nba_count left. The 13:28:18
snapshot on the same running commit d24d3ef2 showed both lists empty.
All 11 NBA markets were dated 15–20 December. The October fit and both
weekly.deepfit warnings were gone.

The recorded final job ran from 10:08:05 to 10:25:29, or 1,044 seconds.
Its summary names nba_count alone. That is one outstanding market cleared
within 17 minutes 24 seconds including job overhead. The heartbeat has
no individual child timings. Two jobs of that duration would fit in 50
minutes, three would exceed it by 132 seconds. This does not establish
the cost of a different market. The round began on 9 December and the
count piece joined on 14 December. The round age does not measure how
long one fit has been running.

Keep the current time limits. If this recurs, compare off_curve before
and after each run with the market names and elapsed times in deepfit
logs before changing scheduling. No manual rerun is needed for this round.
