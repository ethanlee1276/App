# The two Routines

**Both are scheduled and live as of 2026-08-07.**

| | trigger | schedule (UTC) | local |
|---|---|---|---|
| nightly code health | `trig_0132CD3JgU6TJTijmBjCWuf1` | `0 11 * * *` | 7:00 AM ET |
| weekly deep sweep | `trig_01T6HVdd3VN7SceXshHa7SM7` | `0 12 * * 0` | 8:00 AM ET Sundays |

Both fire a fresh session per run, with push notification on. The prompts
below are what was created, verbatim.

## The four sessions of "blocked by approval" were my mistake

This file previously said `create_trigger` sat behind an account-level
approval nobody could clear, on the evidence of
`MCP error -32003: MCP tool call requires approval` across four sessions.

That was wrong, and the way it was wrong is worth keeping. **I was calling
the tool under the wrong server name.** The MCP server is named for a UUID
— `mcp__bf7c680d-5fdc-5ef4-b4a0-abadb619bf0a__*` — and I kept calling
`mcp__Claude_Code_Remote__*`, a name that reads like the right one and does
not exist. An unmatched tool name matches no allow-rule, falls through to
"requires approval", and in a session with nowhere to show a prompt comes
back as -32003.

`.claude/settings.local.json` had already allowed
`mcp__bf7c680d-5fdc-5ef4-b4a0-abadb619bf0a__create_trigger` the whole time.
Called by its real name, the read-only `list_triggers` returned an empty
list immediately.

The lesson is the one this repo keeps relearning: **an error message
describing a permission is not evidence that a permission is missing.** I
read the message, believed it, wrote it down as fact, and repeated it three
more times without once checking the name I was calling. Four sessions of
"waiting on approval" were four sessions of a typo.

## Why they are worth having at all

A Routine can do one thing GitHub Actions cannot: **fix what it finds and
push the fix.** Actions can only go red. That difference is the entire
argument for scheduling these, and it is why the nightly one's job is
mostly "if the suite is red, make it green".

Everything a Routine could check *without* fixing is already covered by
`.github/workflows/nightly.yml`, which has been running since 2026-08-02
on the same 7am-ET schedule.

## What a fired session can and cannot see

**Since 8 December 2026 the Default environment allows qellysbook.com**, so a
fired session can read the live site's public heartbeat
(`/data/heartbeat.json`), read-only, through `engine/livecheck`. That is the
box's own report of every job, and the nightly run reads it and fixes what
the code can fix (below).

Both prompts say this, and it is the thing that goes wrong if omitted. A
Routine fires into a **fresh clone** in a remote container:

* `data/history.db`, `data/ledger.db` and `web/data/` are gitignored, so
  the bet journal, the stats and the built slates are **not there**.
  `doctor.py`'s data checks correctly report "not my machine". That is
  right behaviour, not a finding.
* `statsapi.mlb.com` and the odds APIs are **not reachable**. Anything
  needing a live slate — `sim_reconcile.py`, a real build — cannot run.
  Its absence is not a failure either.

A session that forgets this reports the environment as broken every night,
and a report that is wrong every night is one nobody opens.

---

## 8 December 2026 — the Routines read the live site and fix what they find

Ethan: "make sure our nightly code health checks and all the other shit that
we run, like on a schedule, whatever is working, because I see a lot of the
time it'll say some shit didn't run or something's not working, but it didn't
fix it, so go through those as well and make sure they're updated for all the
new shit looking for everything it should be looking for".

What had gone wrong. The nightly run checked the code only, ran 14 of the
175 browser test files (the list was typed into the prompt in October and
never grew), and was told to report a judgement call instead of fixing it.
The box's own jobs said what they did on a heartbeat no check read part by
part, so ESPN's injury boards served a six-day-old copy (2 to 8 December)
while every check stayed green.

What changed:

* `engine/livecheck` reads every part of the heartbeat and turns it into
  plain problems, each with where in the code to look. Every part has a rule
  (`RULES`), and `tests/test_the_live_check_reads_every_part.py` fails when
  `launch.py` writes a part with none, so a new job is checked from the day
  it ships. The box writes the same list into its heartbeat (`problems`)
  and the Status page leads with it, beside each league's injury report and
  news age (`feeds`).
* The nightly prompt runs the whole suite, **every** browser test file
  (`run_tests.py --browser`), Lighthouse and the live check, and for each
  problem finds the cause and fixes it in the code with a test; what needs
  the box or a judgement on a model number it reports with exactly what
  Ethan has to do.
* The weekly prompt reads the week's jobs off the heartbeat and names what
  keeps going wrong, and the backlog it checks is `docs/RUN_NEXT.md` and
  `docs/SIM_DATA_AUDIT.md` beside `docs/COMPETITIVE_RECIPE.md`.

Both prompts below are the triggers' text as of that day, verbatim.

---

## Routine 1 — Nightly code health check

**Schedule:** `0 11 * * *` (UTC; 7:00 AM Eastern)
**Mode:** fresh session per firing · push notification on

```
Nightly health check for Qellys Book (repo ethanlee1276/App, branch
claude/sports-betting-app-vhgmho).

Ethan, 8 December 2026: "make sure our nightly code health checks and all
the other shit that we run, like on a schedule, whatever is working,
because I see a lot of the time it'll say some shit didn't run or
something's not working, but it didn't fix it". So this run FIXES what it
finds wherever the fix is in the code, and says plainly what it cannot fix,
why, and what Ethan has to do.

WHAT YOU CAN SEE. A fresh clone: data/history.db, data/ledger.db and
web/data/ are gitignored, so the bet journal, the stats and the built
boards are not here, and doctor.py's data checks say "not my machine" —
right, not a finding. The live site IS reachable, read-only:
https://qellysbook.com/data/heartbeat.json is the box's own report of every
job, and engine/livecheck reads it (one GET of a public file with the
User-Agent "qellys-check/1.0"; nothing else on that host, no other host,
never post, never log in). ESPN, statsapi.mlb.com and the odds APIs are not
reachable from here; their absence is not a failure.

1. git checkout claude/sports-betting-app-vhgmho && git pull origin
   claude/sports-betting-app-vhgmho
2. THE SUITE: python3 run_tests.py. If red, this comes first: diagnose,
   fix, add or correct tests, re-run until green. Before assuming the code
   is wrong, check whether the TEST is: one that reads a real store, a real
   database or the network passes here and fails on the box, or the
   reverse; isolate it. One that fails only in the full run and passes
   alone is a flaky test: make its claim hold under load (8 December: a
   spin by the clock became a spin by its own processor time). Never
   delete a test or loosen it until it proves nothing.
3. THE BROWSER CHECKS, all of them: QB_BROWSER_TESTS=1 python3
   run_tests.py --browser (Chromium is preinstalled — never run
   "playwright install"; if python3 cannot import playwright, use
   /usr/bin/python3). A failure is a broken page a person would see: fix it
   like a red suite. The phone-speed bars in
   test_the_first_screen_holds_still are loose on purpose; if it fails by a
   hair once, run that file again before calling it a regression.
4. LIGHTHOUSE: python3 tools/lighthouse_check.py. SLOWER: run it once more;
   still SLOWER, find the commit since the baseline's date that made the
   first screen heavier (git log on web/) and report the numbers and that
   commit; never rewrite the baseline or chase the score. WORSE: fix an
   accessibility or SEO defect it names when the fix is unambiguous (a
   missing label, a skipped heading level), report the rest. Best
   practices sits at 96 here because this sandbox cannot reach ESPN's logo
   server. Its line goes in the report only when it says SLOWER or WORSE.
5. THE LIVE SITE: python3 -m engine.livecheck --expect "$(git rev-parse
   --short=8 origin/claude/sports-betting-app-vhgmho)"
   It reads the heartbeat part by part and lists every problem, the bad
   ones first, each with where in the code to look: the refresh loop
   stopped, a board not rebuilt or failing its self-check, a step failing,
   the chores stuck, killed or not finished, a weekly job missed, cut off
   or failed (a missed backup is bad), the deep refit's round behind, ESPN
   refusing, an injury board or the news stale in season, a sim lane not
   reaching a league or still playing a man ruled out, the Over/Under page,
   the simplified feed or the Live tab's bets not being made, the disk
   filling, the box overloaded, the box not running the branch's head.
   For EACH problem:
   a. Find the cause. The box's logs are not here: reason from the code its
      `look` names, the heartbeat's own numbers and git log.
   b. If the cause is in the code, fix it: change the code, add a test that
      fails without the fix, run the suite. A job that "did not run" is a
      bug until you know why it did not.
   c. If the fix needs the box itself (its disk, a credential, its network,
      a command run there) or a judgement on a model number (a constant, a
      threshold, a pricing path: those move only on a measurement), do not
      guess: report the problem, its cause and exactly what Ethan has to do
      or decide.
   A problem the heartbeat shows that the check misses is itself a bug:
   add a rule to engine/livecheck.RULES with a test. A part of the
   heartbeat with no rule is reported by the check ("nothing checks") and
   tests/test_the_live_check_reads_every_part.py fails on it: give it one.
6. CODE HEALTH SWEEP, once 2-5 are green: modules that fail to import
   across engine/ and *_build.py; dead code you can prove is dead (a CSS
   selector matching no element, a var() fallback for a token that exists,
   a function nothing calls); comment blocks that reopen
   (test_comments_are_balanced). Fix the unambiguous; report the rest.
7. Commit what you changed with a message explaining the reasoning, not
   just the change, ending with:
   Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>
   Push with: git push -u origin claude/sports-betting-app-vhgmho (retry a
   network error up to four times with backoff). If the push is refused
   because the branch moved, fetch it, merge it (git merge --no-edit), run
   the suite and push again; never force-push.
   ALWAYS report whether that push succeeded, in one line, whenever you
   committed anything. A commit that never reached the remote is the one
   outcome that looks like success from inside the session and is total
   work loss from outside it. If the push fails for any reason, run `git
   format-patch origin/claude/sports-betting-app-vhgmho..HEAD --stdout` and
   put the entire patch in your report, untruncated.
   Never push to another branch. Never open a pull request.

REPORT: what was wrong, what you fixed (with its commit) and what is left
for Ethan, one plain line each, the worst first. If the suite and the
browser checks were green, Lighthouse was within its baseline, the live
check found nothing and nothing needed pushing, say exactly that in one
line and stop — a nightly "all clear" every morning trains him to stop
reading them.

Never put a model identifier in a commit message or any file in the repo.
```

---

## Amendment after the run of 14 December 2026 — two steps of Routine 1 that cannot be carried out as written

The prompt above is still what the trigger holds, verbatim. Two of its
steps asked for something that does not exist in the container the run
lands in, and a run that follows them literally burns the step and reports
"could not run" — the exact failure Ethan named on 8 December. Neither can
be fixed from inside a session: the trigger's stored prompt is edited where
it was created. They are written down here so the next run recognises them
in one read instead of rediscovering them, and so the wording can be
corrected at the source.

**Step 3, the browser checks — `/usr/bin/python3` is not the fallback.** The
step says "if python3 cannot import playwright, use /usr/bin/python3". A
fresh cloud container has Chromium at `/opt/pw-browsers` and Playwright for
**node**, and no `playwright` for python under *either* interpreter —
`/usr/local/bin/python3` or `/usr/bin/python3`. `run_tests.py` already says
so in the comment above `_playwright_missing` (9 December) and already
prints the command that does work, which is the pinned library, not a
browser download:

    /usr/local/bin/python3 -m pip install 'playwright==1.63.0'

On 14 December that install took about twenty seconds and the browser gate
then ran all 1,646 of its checks green. The gate itself behaved correctly
throughout: it refused the run rather than print a green it had not earned.
The step's wording is the only thing wrong. **What to do:** replace the
parenthesis in step 3 with the pip line above, and keep "never run
`playwright install`", which is still right and still the trap.

**Step 4, Lighthouse — there is no commit to find.** The step says that a
second SLOWER verdict should be traced to "the commit since the baseline's
date that made the first screen heavier (git log on web/)". The baseline in
`tools/lighthouse_baseline.json` is dated **2026-10-25**. This repository's
root commit is `8dea3c2`, dated **2026-12-09**, and it carries all 3,527
files, `web/` entire. There is no commit from before the baseline, so there
is nothing to bisect: a run that follows the step either reports an innocent
commit or reports that it could not comply. **What to do:** either take a
baseline against the tree that is actually in the history, or change the
step to ask for the cause rather than the commit.

### What the SLOWER verdict of 14 December actually is

Measured, so the next run need not re-derive it. Median of three, mobile
preset, two separate invocations: score 51 then 73 (baseline 81), blocked
262 ms then 242 ms (baseline 97 ms), layout shift **1.000 then 0.105**
(baseline 0.000). Accessibility 100, SEO 100, best practices 96 — all at
baseline.

The shift is `boot.js`'s sign-up guess, and it is the guess being **wrong**
that costs the page, not the guess itself. A device that has never signed
in here gets `html.walled.on-wall` before the first paint, and
`styles.css` hides `.topbar` under those classes; when the server answers
"not walled", `app.js` (the `paywallCheck` handler) takes the classes off
and the 43–64 px top bar drops in, pushing `.shell` down. Measured on a
throttled phone viewport against the same server the gate uses:

| the device | layout shift |
|---|---|
| never been here (what Lighthouse always is) | 0.1045 — 0.078 the top bar, 0.027 `#rail` collapsing |
| has learned this site does not wall (`qb_nowall`) | 0.0000 |
| signed in (`qb_acct_v1`) | 0.0000 |

**No visitor to the live box is in the first row.** `engine.gate
.account_wall` stands wherever the paywall does, so a signed-out visitor
keeps the wall and never sees the swap, and a member has `qb_acct_v1` and
never guesses. Lighthouse is the only reader that takes the wrong-guess
path, and it takes it every run because its Chrome profile is always fresh.
Whether that makes the number a false alarm or a real first-visit cost is
the decision below, and it is Ethan's: it is a judgement about how the
sign-up screen looks, which no run should make on its own.

**The choices, as the code actually constrains them.** Reserving the top
bar's box while the guess is up (`visibility` rather than `display`) would
cost nothing on either path, but it leaves a 64 px empty band above the
sign-up, which is a change to how that screen looks. Teaching the gate to
measure a device that has been here before is the honest alternative, but
Lighthouse's CLI cannot seed `localStorage`, so it would mean the harness
serving something the page would not otherwise get — and it would retire
the only measurement of the first visit anyone takes. Moving the baseline
deliberately, with `--write-baseline`, is the third, and a Routine may not
do it.

Until one of those is chosen, this verdict will repeat every night, which
is itself the thing to weigh: a gate that cries the same wolf every morning
is read once and then never again.
---

## Routine 2 — Weekly deep sweep

**Schedule:** `0 12 * * 0` (UTC; 8:00 AM Eastern, Sundays)
**Mode:** fresh session per firing · push notification on

Chosen by Ethan on 2026-08-05 over a chore-nag and a calibration watch.
Its job is precisely the half the nightly Routine is **forbidden** from
touching: the judgement calls. It reports; it does not autonomously
rewrite the models.

```
Weekly deep sweep for Qellys Book (repo ethanlee1276/App, branch
claude/sports-betting-app-vhgmho).

Same visibility as the nightly run: a fresh clone (no ledger.db, no
history.db, no web/data/), no route to ESPN, statsapi.mlb.com or the odds
APIs, and the live site's public heartbeat readable through
engine/livecheck (one GET, User-Agent "qellys-check/1.0", nothing else on
that host). Never report missing data as a finding and never recommend an
ingest or a settle from this session.

The nightly run fixes what the code can fix. This is where the judgement
calls get looked at, and where what keeps going wrong week after week gets
named. You are REPORTING, not re-architecting: do not change a model
constant, a threshold or a pricing path. Fix only documentation and
comments, and only where the code is unambiguously the source of truth.

1. git checkout claude/sports-betting-app-vhgmho && git pull
2. python3 run_tests.py — if red, stop and say so; the nightly Routine
   owns that and duplicating the fix risks two sessions pushing at once.
3. THE WEEK ON THE BOX: python3 -m engine.livecheck --json. Beyond
   tonight's list, read the heartbeat's `weekly` part: every weekly job's
   last start, end, minutes, cut-offs and last line, and the deep refit's
   round (what it still owes and for how long). Report each job that missed
   its week, was cut off or failed, and each problem that the nightly runs
   reported before and is still there: its cause as far as the code shows
   it, and the fix you would make, ranked by what it costs while it stays.
4. python3 mapcheck.py — the implementation maps' ✅ rows against the code
   they cite. It only checks that cited files and symbols still EXIST; it
   cannot tell whether the code does what the row claims. That second
   question is yours. Spot-check three or four ✅ rows per model doc
   against the actual implementation and report any that overstate.
5. Backlog vs reality. Read docs/RUN_NEXT.md ("Pick up here" and the sim
   queue), docs/SIM_DATA_AUDIT.md and the "still open" notes in
   docs/COMPETITIVE_RECIPE.md. Report:
   - anything marked pending that the code shows is finished
   - anything marked done whose evidence you cannot find
   - anything blocked on a condition that has since cleared
6. Read the last week of commits (git log --since="7 days ago"). Report
   any change that shipped WITHOUT a test, any constant that moved without
   its comment moving with it, and any new part of the site or the box
   that no check covers (a heartbeat part with no engine/livecheck rule, a
   page with no browser test). This repo's convention is that a number
   carries the measurement that set it; a number that lost its provenance
   is the finding.
7. Report ONE digest, ordered by what would cost the most if left. Say
   plainly when a week found nothing — that is a real answer, and padding
   it teaches him to skim.

Commit only documentation fixes, with reasoning, ending:
Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>
Push with: git push -u origin claude/sports-betting-app-vhgmho
ALWAYS report whether that push succeeded, in one line, whenever you
committed anything. If the push fails for any reason, run `git
format-patch origin/claude/sports-betting-app-vhgmho..HEAD --stdout` and
put the entire patch in your report, untruncated.
Never push elsewhere. Never open a pull request. Never put a model
identifier in a commit or any file.
```

---

## The mechanised part, which needs no permission

`mapcheck.py` is step 3 of the weekly sweep, extracted so it runs whether
or not a Routine ever fires. It parses every implementation map, pulls the
backticked files and symbols out of each ✅ row, and checks they still
exist — 132 rows in about two seconds. It runs in CI on every push and
every night.

It is deliberately the dumb half. It cannot tell whether `engine/rules.py`
really implements a forcing rule; it can tell you the constant that row
names was renamed three weeks ago. Nobody was ever going to check that by
hand, and the maps are what get believed.

`lineupwatch.py` is the other one — and unlike the two Routines above it
must run on the laptop, not in a fired session, because a fired session
can reach neither `statsapi.mlb.com` nor the odds feed.

§5 holds every MLB hitter prop until its lineup is posted, and the parlay
screen fails closed on it. So an afternoon board carries one leg per game
— the starting pitcher — no same-game pair exists anywhere on the slate,
and the Parlay Zone has nothing to offer but cross-game constructions that
§0.3 proves singles beat. A 1pm build and a 5pm build are different boards
from the same data, and remembering which one you are looking at is
exactly the chore that should not depend on remembering.

    python3 lineupwatch.py --check      # report, never build
    python3 lineupwatch.py              # build if cards have posted
    python3 lineupwatch.py --watch      # poll until the slate is set

The design rests on one asymmetry: **lineups are free, rebuilds are not.**
Cards come from `statsapi.mlb.com`, which is unmetered; only the rebuild
spends Odds API credits. So it polls as often as is useful (`--every`,
default 10m; the boxscore cache's 5-minute TTL is the point below which a
poll re-reads one file and learns nothing, and the flag's help says so —
but it is advice, not a clamp. The only hard floor is 60s) and builds as
rarely as is useful:

* `--min-gap` (25m) — cards trickle out over an hour or more. Rebuilding
  on each one spends a day's credits to reach the board one build at the
  end would have produced.
* `--max-builds` (3) — a ceiling per run, so a pathological night cannot
  drain the budget. Checked BEFORE the gap, or a run at its ceiling
  reports a wait that will never end.

The trigger is cards posted **since the board was built**, never an
absolute count — otherwise every poll after the first rebuilds forever.
`decide()` is pure and tested without a network or a clock; the API half
is a thin wrapper on purpose.

Run it once when you sit down, or leave `--watch` going through the
afternoon. Either way the board you read is the board the cards support.


---

## The Mac-side runner, which is not a Routine

`tools/install-nightly.sh` installs a launchd agent that runs
`tools/nightly.sh` at 06:00 local. That script runs `launch.py --nightly`
(settle, rebuild, `doctor.py` against **real** data, then exit) and then
`watch.py`.

> **It ran bare `launch.py` until 2026-08-09, and that was two bugs.**
> Bare `launch.py` ends in `server.serve_forever()`, so the job never
> returned: `watch.py` never ran, the EXIT trap never fired, and
> `.nightly.lock` survived to make every following night print "another
> nightly run is still going; skipping". One hang silenced the automation
> permanently — the shape of the 7-27/7-28/7-30 gap. It also never
> settled: `refresh_all()` rebuilds boards and does not grade anything,
> so settling had only ever happened when a human typed `--settle`.

A second agent handles the pre-kickoff pull:

    bash tools/install-nightly.sh --pre-kickoff            # 07:00 local
    bash tools/install-nightly.sh --pre-kickoff --at 07:30
    bash tools/install-nightly.sh --pre-kickoff --remove

And a third for the lineup cards:

    bash tools/install-nightly.sh --lineups                # 11:00 local
    bash tools/install-nightly.sh --lineups --at 10:30

**It has to start before the cards post**, and that is the whole reason it
is scheduled rather than run by hand. `engine/mlb/lineuptimes` records the
first moment each card is seen up, and the width of the window the real
release sits in is the gap since the PREVIOUS look at that game. A watch
started at 3pm finds ten cards already up with no previous look, so their
boundaries are unbounded and unusable. Measured on the first real run:
**15 games, 11 caught, 1 usable.** It polls every 5 minutes — the interval
IS the precision of every boundary — and exits when the slate is set.

The pre-kickoff agent runs `launch.py --nightly --odds-only`: refresh the
odds, rebuild the boards, settle nothing. The 6am pass prices a 9:30am kickoff on lines
three and a half hours old, which is the window a Saturday-night number
becomes a Sunday-morning one. Separate label, separate lock, separate log
— a 6am run that overruns must not block the pull with a deadline.

It is not a fallback for the Routines and never was. The division is about
where the data lives:

| | GitHub Actions | Routine | launchd on the Mac |
|---|---|---|---|
| sees the code | yes | yes | yes |
| sees `ledger.db` | no | no | **yes** |
| can reach the sports APIs | no | no | **yes** |
| can fix and push | no | **yes** | no |

So the Routines maintain the code, and the Mac-side runner is the only one
of the three that can say anything about the model. Both are wanted.

One consequence of how the triggers were created: they store no MCP
connectors, so a fired session has no `mcp__*` tools — including the GitHub
ones. That is fine here because both prompts push with plain `git`, which
the fired session's credentials already cover. It would matter if a prompt
were ever rewritten to use the GitHub MCP tools.

### The repo cannot live in ~/Desktop, ~/Documents or ~/Downloads

macOS protects those three under TCC. Terminal reads them because you
approved a prompt once; **a launchd agent inherits no such grant.** Found
2026-08-09 with all three agents installed and none able to run:

    /bin/bash: /Users/…/Desktop/App/tools/nightly.sh: Operation not permitted

`launchctl list` showed exit 126, and `logs/nightly-<date>.log` did not
exist — bash never got far enough to open it. Everything worked by hand
the whole time, which is exactly why it went unnoticed.

The fix is to move the repo; the home directory root is unprotected.
Reinstall every agent afterwards, since each plist embeds the absolute
path. The installer now warns when it detects this.

launchd rather than cron for one reason that matters on a laptop: a
`StartCalendarInterval` job runs when the machine **wakes** if it was
asleep at the scheduled hour. A cron job shut out at 6am is simply skipped,
and skipped ingest is the failure this is meant to prevent — it has already
happened once, on 7-27/7-28/7-30.

    bash tools/install-nightly.sh              # 06:00 local
    bash tools/install-nightly.sh --at 04:30   # some other hour
    bash tools/install-nightly.sh --now        # run it once, now
    bash tools/install-nightly.sh --remove

`watch.py` prints nothing on a quiet night and sends no notification. That
silence is the design: a nightly ping that says "all fine" every day gets
swiped away, and then so does the one that mattered.

## Amendment after run #1 — the push that did not happen

The first firing (manual, 2026-08-07 01:12 UTC) worked: it found a genuinely
dead function in `bleed.py` and a test that had gone blind to two files'
worth of inline CSS, committed both with real reasoning, and stopped. Then
it **did not push**, and said nothing about not pushing.

That is the worst shape a failure can take here. The session did the
thinking, produced the fix, and left it in a container that gets reclaimed.
The work survived only because the patch was exported by hand.

Push in these containers is authenticated by the agent proxy rather than by
anything in `.git/config` — no credential helper, no token in the remote
URL. So a fired session can clone (read) and still lack the grant to push
(write), and nothing in the prompt made it check.

**Both prompts need these two lines, and neither trigger has them yet.**
Applying them needs `update_trigger`, which this session cannot call.

Replacing the push line in step 5 (nightly) and the closing block (weekly):

```
   Push with: git push -u origin claude/sports-betting-app-vhgmho
   ALWAYS report whether that push succeeded, in one line, whenever you
   committed anything — even under the "report only if something was
   wrong" rule below. A commit that never reached the remote is the one
   outcome that looks like success from inside the session and is total
   work loss from outside it.
   If the push fails for any reason, run `git format-patch origin/
   claude/sports-betting-app-vhgmho..HEAD --stdout` and put the entire
   patch in your report. Do not summarise it and do not truncate it —
   the patch IS the deliverable when the remote is unreachable.
```

The "report only if something was wrong" instruction stays. A failed push
IS something wrong, so the two do not conflict — but it was not obvious
enough to a session that had just succeeded at everything else, and
spelling it out costs one paragraph.

## Turning the Routines off

    list_triggers                       # ids, schedules, next run
    delete_trigger trig_...             # permanent
    update_trigger trig_... enabled:false   # keeps the run history

Or from claude.ai's Routines UI.
