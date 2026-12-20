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
