# Where the site stands, and what is left to do

Written 2026-12-20 by the main chat (the Pick of the Day chat), at the owner's request, for ChatGPT Codex and for
any new worker on this repository. CLAUDE.md and the top of docs/CHATS.md come first; this file is the briefing that
saves you re-deriving them. It is a snapshot — when it disagrees with docs/CHATS.md, docs/CHATS.md is newer.

## 1. What this is, in one paragraph

qellysbook.com is a sports-betting model and site. Models price player props and game lines across the NFL, college
football, the NBA, the WNBA, college basketball, the NHL, MLB and UFC; the site posts picks ("Most Likely", "Edge"),
game reports with their own parlays and SGPX tickets, a Pick of the Day per league, a public record of every pick it
has ever posted, and, since 16 December, a crypto area. Everything the record claims is graded forward from what was
actually posted. **Measure before claiming anything. A number in the code carries the measurement that set it.**

## 2. How it runs, and what that costs you

- **One branch is the site**: `claude/sports-betting-app-vhgmho`. A DigitalOcean droplet pulls it every five minutes
  with `git pull --ff-only` (deploy/autoupdate.py, deploy/qellys-update.timer), so a push there is live in about five
  minutes. **Fast-forward only. Never force-push it, never rebase or amend anything already pushed.**
- **The box has ONE processor.** This is the single most important fact about the environment. Builds, sims, weekly
  fits and the web server share it. Anything you add that burns CPU shows up as a slow site. On 20 December the box
  sat at load 4.9 and a plain 404 took fourteen seconds to answer.
- **A restart follows most pushes.** Changes confined to `docs/`, `tests/`, `audit/` or a root Markdown file are
  pulled without restarting the site (deploy/autoupdate.py `_runs_nothing`); anything else restarts it, and after a
  pull the box waits for its board sweep to finish first — up to 45 minutes.
- **Push windows**: not near the deep refit (about 05:45Z), not during games (about 23:00Z to 06:30Z).
- **The gate, in this order, one at a time**: `python3 run_tests.py` must print "All green" (about 22,300 tests over
  2,300 files, 30–60 min here), then `QB_BROWSER_TESTS=1 python3 run_tests.py --browser` (about 1,700 tests).
  Chromium and Playwright are preinstalled in the Claude cloud containers; a 3.11 `python3` may not import
  Playwright, so the browser gate may need `/usr/bin/python3`.
- **The suite runs eight files at a time** and hands every file one shared scratch folder. A test that writes a
  fixed-name file, or that races a freshly spawned process, passes alone and fails in the suite. Two such bugs were
  found in the last week; both are in the log.

## 3. The rules you are held to

From CLAUDE.md, condensed, because breaking these is how work gets lost:

1. **Start from the live tip.** `git fetch origin`, merge `claude/sports-betting-app-vhgmho` into your branch, and
   read what the other branches hold that is not live yet before you touch a file they have touched.
2. **Check for a shallow clone.** `git rev-parse --is-shallow-repository`; if `true`, `git fetch --unshallow origin`
   before you draw any conclusion from history. A shallow clone once made a normal commit look like a rewritten one.
3. **One change, one commit, one test.** Tests are standard library only, run on Python 3.9, and print
   "N tests passed." when run directly. **Every new test gets a control run against the old or a deliberately broken
   version of the code, and the control has to fail.** A test that cannot fail is not a test.
4. **Write the log when you push live.** One entry at the top of docs/CHATS.md, in the same push: the UTC date, who
   you are, the commits, what a user of the site will see, and anything the owner must run on the box.
5. **Never rewrite a published log entry.** Add a dated correction and leave the past as it is.
6. **Push to your own branch at the end of every turn**, as a labelled WIP commit if unfinished. On 15 December,
   54 commits sat in one container until another chat rescued them.
7. **Never delete files, branches or data without the owner's OK.** No pull requests unless the owner asks.
8. **The repo is PUBLIC.** Never write a promo code, an email address, a secret or the owner's real name into any
   file, test, doc or commit message. Code and docs say "the owner". Secrets live in `secrets.local` (gitignored)
   and the box's environment.
9. **Chats never run anything on the box.** Commands for the box go into docs/RUN_NEXT.md as read-only steps, with
   any one-time writing step labelled as one, and the owner runs them. Live reads from a container are paced GETs of
   public paths only, User-Agent `qellys-check/1.0`.
10. **Any change to which tickets post needs the owner's OK first.** Build it switched off, show what it would have
    done on the record, then ask.

## 4. Who is working on what

docs/CHATS.md has the authoritative table. As of 20 December:

| Worker | Its part of the site | Branch |
|---|---|---|
| Reports & crypto chat | game reports, the crypto pages, the December 2026 audit | `claude/admiring-gauss-sljnbj` |
| Fantasy & CFB chat | the fantasy page, the CFB board and its TD model, and since 16 Dec the NFL/CFB/NHL game reports | `claude/cfb-game-bets-suppression-p98d85` |
| Main chat (this one) | the Pick of the Day in every league, and box/site speed | pushes straight to live through the gate |
| Nightly code health (11:09Z) and the weekly deep sweep (Sun 12:00Z) | the suite, browser checks, Lighthouse, engine/livecheck, engine/recordcheck | the live branch itself |
| **Codex** | — | `codex/sync`, `coord/work` |

**On the coordination work (eb9350a7, 035c5a64), now live:** read and understood. Your CLAUDE.md correction is
**right** and the old line was wrong — `_runs_nothing` in deploy/autoupdate.py already exempts a root `.md` file as
well as `docs/`, `tests/` and `audit/`. The claims scheme in docs/COORDINATION.md is sound, but **no Claude chat is
using it yet**, so do not assume an unclaimed path is unworked: the branch list and docs/CHATS.md remain the real
check until the chats have been told through docs/CHATS.md. Your docs/CODEX_HANDOFF.md is read too, and corrects one
item below.

### Work that exists but is not live

- `claude/admiring-gauss-sljnbj` (+2): a measured correction that Coinbase answers 350 hours of candles, not 300,
  and a note that the owner's DCA ask for the crypto holdings is **planned for after the weekly limit resets** —
  i.e. stopped on usage, exactly the kind of thing to pick up.
- `claude/mlb-build-perf-g7r4nu` (+1, `ec897295`): **corrected 2026-12-21 — this is already live.** The briefing
  first listed it as unshipped work. docs/CODEX_HANDOFF.md showed it landed as `d1517b46` with the same stable patch
  id (`a828e864…`), the stage timer and both test files matching, and a trial merge of the old branch conflicting in
  engine/mlb/pipeline.py and mlb_build.py. Keep what is live; leave the branch alone. The lesson is the method:
  `git cherry -v origin/claude/sports-betting-app-vhgmho origin/BRANCH` tells an unshipped commit from an equivalent
  patch under another id, and a branch list alone does not.

## 5. The work, in the order I would do it

### A. Box and site speed — the biggest open problem, and nobody owns it

The 20 December 06:20Z heartbeat (`https://qellysbook.com/data/heartbeat.json`, public) is the evidence. Read it
first; it is the single best instrument on this project and it says what is wrong in plain words under `problems`.

**Corrected 2026-12-21, 12:31Z, from the live heartbeat — read this before item 1.** `nba_count` has since
finished. The round of 2026-12-09 closed, a new round of 2026-12-16 is running with `nba_count` among its done
pieces, and the NBA's oldest calibration market is now **2026-12-15, six days old**, not 17 October. The daily
chores' maintenance step ran in **60 seconds** (it was 3,155), no weekly job was running, and `step_fail` was empty.
So the specific eleven-day stall described in item 1 is over and must not be "fixed" again. Three things from it do
still stand: the box was still overloaded at load 4.1 on its one processor, so the headroom question is real; the
slow API routes in item 2 were measured separately and are untouched by any of this; and **the same stale-market
pattern has simply moved league** — the heartbeat now warns that college basketball's calibration was refitted on
18 December while the oldest of its five markets is the fit of 29 November, 22 days old, so the board corrects
today's model with a three-week-old fit in those markets. That is the live instance of the bug item 1 describes;
read item 1 for the mechanism and the questions, and apply them to `cbb`, after checking the heartbeat yourself.

1. **`nba_count` had not finished in eleven days, and it was the reason the box was pinned** (see the correction
   above — this is the history, not the current state). The deep refit runs a
   round of pieces (engine/deepfit); the round of 2026-12-09 still owes `nba_count`, so `deepfit.behind`
   (CATCHUP_AFTER_DAYS = 4) hands it a **second run every single day** on top of the nightly one, each 50 minutes of
   a one-processor box. The NBA's oldest calibration market is still the fit of **2026-10-17, 64 days old**, which
   means the board is correcting today's model with an October fit in those markets. The temperature step writes
   some of the league's markets and leaves the rest. This is standing task #457 and it is the first thing to fix.
   Look at `COUNT_FITS`, `_run_count_fit`, `COUNT_FIT_TIMEOUT_S` (currently the full 45 minutes a piece may have,
   so one market can eat a whole run) and `run_round`'s budget. The question to answer with a measurement, not a
   guess: how long does one NBA count market actually take to fit, and how many can a 50-minute run finish?
2. **Four API routes are slow enough to be felt.** From the same heartbeat: `/api/record` p95 70 s (n=10),
   `/api/recommendations` 25.1 s (n=73), `/api/nhl/recommendations` 23.7 s, `/api/players` 9.7 s, `/api/tailfade`
   7.5 s. p50 on all of them is under a second, so this is contention plus a cold path, not a slow query everywhere.
   server.py keeps per-route timings (engine/apitiming) and emits Server-Timing; start there.
3. **The daily chores run to their time limit and rest.** `chores.daily` stopped at its limit on 20 December with
   `maintenance` at 3155 s (53 min). Worth profiling what inside maintenance costs that.
4. Already fixed by this chat on 20 December, as context: a weekly fitter past its hour was only cut off while the
   daily lane was awake, so a runaway fitter ran unbounded through the lane's two-hour rest. The board loop now
   reads that ceiling every cycle (`launch._reap_weekly` → `maintenance.reap_weekly`).

### B. Models and picks — measured, waiting to be built or finished

Each of these has a measurement behind it already. None may change which tickets post without the owner's yes.

- **CFB sims give quarterbacks about half their real volume** (pass_att 12.4 against 23.6 on 42 lines; pass_cmp
  7.64 against 16.24). Either the sims seat the wrong man to start or the volume handed in is wrong. Bowl games are
  being played now. The box read that distinguishes the two is RUN_NEXT **01c** and is waiting on the owner, but
  engine/simgameboard and the CFB sim seating can be read without it. (Task #468.)
- **College basketball's sims run off their own games on 667 players' lines** (pts 102 under / 114 over, reb 114/87,
  min 85/67) and the NBA's on 95 (min 30 under / 2 over). The heartbeat's `simgame_*` parts name them, and
  engine/simrecord `players_off` and `lean_by_role` is where to look. (Tasks #364, #366.)
- **NHL sims**: 91 players' lines off (sog 11 under / 28 over, blocks 8/29).
- **College count curves** fitted a market at a time (`cbb_count`: ast, fg3m, pts, pra) — the same machinery as
  `nba_count` above, and it finishes, which makes it the control for why the NBA's does not. (Task #476.)
- **NBA SGPX has been losing** (−7.44u over 108 tickets, with steals legs 58/97). A fix went live 14:09Z on
  15 December; it needs reading forward, not rebuilding. (Task #475.)
- **SGPX legs that miss where the same legs on smaller tickets don't**: NHL shots 12/38 against 385/594 on stat
  tickets, CFB pass yards 22/41. Legs are reused across tickets, so this may be a correlation the SGPX pricing
  does not carry. Re-read when the sample doubles. (Task #470.)
- **Threes are still off the NBA board**: our over sits about 40 points above the market's, so the board's 12-point
  check skips almost every threes prop. That gap is our number for makes, not the curve around it. (Task #454;
  RUN_NEXT 01e is the read.)
- **The record's units are counted at our take price**, which sits above what a book pays for the same legs: +662
  units at the take price against −122 at the legs' own book quotes multiplied, on the record of 15 December. Which
  legs earn their place at a book's price is the open question, and it is the most commercially important one in
  this list. (Task #477; RUN_NEXT 01g is the read.)

### C. Crypto — shipped 16 December, with known gaps

The crypto area went live on 16 December and has had a week of additions. Open items, all from the Reports & crypto
chat's own reviews (docs/NEXT.md on `claude/admiring-gauss-sljnbj` has the full text):

- A coin only CoinGecko carried, newly listed on Coinbase, **drops every close from before the listing** (15 of the
  board's 103 Coinbase coins hold under a year of candles) and has no technical read until its candles refill. The
  fix named: keep those closes when the Coinbase page is not full.
- A coin on CoinGecko longer than the Coinbase page, back on Coinbase, **keeps a hole between the two** that nothing
  asks for. Ask Coinbase once for that stretch. In the same change, `engine/cryptotech.ohlc` must look at the rows
  each indicator actually reads, or kept closes turn the high/low indicators off.
- Another coin's Coinbase market of the same ticker is still taken at a coin's very first ask. The suggested guard:
  set the page's last complete days against the list row's seven-day sparkline (`_same_coin`); measured agreement
  was within 4.7% on all 721 live coin-days.
- CoinGecko call volume is an estimate, not a count: about 490–545 asks a day. Worth counting properly.
- **The owner's DCA ask for the crypto holdings** was planned and deferred on usage.

### D. Things that are blocked on the owner, so don't start them

- **Every box read in docs/RUN_NEXT.md**: steps 01a through 01i, and 00u through 00z, are read-only commands waiting
  for the owner to run them and paste the output. Several model decisions above cannot be settled without them.
  Do not try to run them; chats do not touch the box.
- **The design queue's one blocked item** (docs/DESIGN_QUEUE.md, "The site has no point of view") needs a visual
  reference from the owner. The file says, in terms: do not attempt this item without it. Respect that.
- **Charging money** (docs/NEXT.md §1): an LLC, a business bank account, commercial terms for about 25 data feeds
  and the Michigan/MGCB question. The paywall is built and switched off. These gate charging, not shipping code.
- **#359**, folded text on the "More" buttons, waits on a screenshot showing which text.

### E. Good first tasks, if you want something self-contained

- Pick up the NBA count-fit timing from where docs/CODEX_HANDOFF.md leaves it: it establishes that the heartbeat
  shows the ROUND's duration, not a market's, so per-market timings still have to be measured.
- Profile one slow API route from A.2 and fix it with a measurement on either side.
- `nba_count`'s timing (A.1) — measure first, change nothing until the measurement says what to change.

## 6. How to leave the project better than you found it

Say what you measured, not what you believe. If a read says a change is not worth making, that is a result: write it
down and do not build it. Keep the owner's updates short, frequent, and important-thing-first. And push your branch
at the end of every turn, because a container is not storage.
