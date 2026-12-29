"""THE LIVE SITE'S OWN CHECK: every part of the box's heartbeat read for what is wrong, and why (8 December 2026).

Ethan: "make sure our nightly code health checks and all the other shit that we run, like on a schedule, whatever is
working, because I see a lot of the time it'll say some shit didn't run or something's not working, but it didn't fix
it, so go through those as well and make sure they're updated for all the new shit looking for everything it should
be looking for".

The nightly check read the code only, and the box's own jobs said what they did on a heartbeat nothing read part by
part: ESPN's injury boards served a six-day-old copy (2 to 8 December) while every check stayed green, because nothing
looked at how old they were. This reads the heartbeat the box writes every cycle (launch.py, served at
/data/heartbeat.json) and turns each part into plain problems: what is wrong, how long it has been, and where in the
code to look. ``RULES`` names a reader for every part the heartbeat carries, and
tests/test_the_live_check_reads_every_part.py fails when launch.py writes a part with none, so a new job is checked
from the day it ships.

The box computes the same list into its own heartbeat (``problems``, launch.py) and the Status page shows it; the
nightly code check runs this against the live site and fixes what the code can fix.

    python3 -m engine.livecheck                          # the live site
    python3 -m engine.livecheck --file web/data/heartbeat.json
    python3 -m engine.livecheck --expect "$(git rev-parse --short=8 HEAD)"
    python3 -m engine.livecheck --json

Read-only: one GET of a public file, nothing else.
"""
from __future__ import annotations

import datetime as _dt
import json
import re
import sys
import time

#: The public heartbeat.
URL = "https://qellysbook.com/data/heartbeat.json"
#: A plain name for the one read (no address of anyone's in it).
AGENT = "qellys-check/1.0"

BAD, WARN = "bad", "warn"

#: The sports boards; each is rebuilt every cycle in season.
SPORTS = ("nfl", "cfb", "mlb", "nba", "cbb", "wnba", "nhl", "ufc")
#: How old a board may be before it reads as stuck, in hours: in season a board rebuilds every cycle (ten to twenty
#: minutes on the box), so two hours is six missed rebuilds.
BOARD_MAX_H = 2.0
#: The heartbeat itself: past this many cycles' time (and never under twenty minutes) the refresh loop has stopped.
LOOP_CYCLES = 3
LOOP_MIN_S = 20 * 60
#: Free disk on the data drive, in GB: a full disk stopped every board on 1 October 2026.
DISK_BAD_GB, DISK_WARN_GB = 3.0, 8.0
#: The box's load: past this many times its processors, every lane waits on the others.
LOAD_PER_CPU = 3.0
#: A step slower than this in one cycle is worth a look (seconds).
STEP_SLOW_S = 30 * 60
#: The daily chores finish once a day; past this they did not finish yesterday's (hours).
CHORES_MAX_H = 30.0
#: The settle pass runs through the day (hours).
SETTLE_MAX_H = 8.0
#: The sims' one step is every league's pass in turn: no pass starts after half an hour, and a pass is stopped at forty
#: minutes (launch.SIM_LANE_S, SIM_PASS_TIMEOUT_S), so nothing is wrong with it before the two together. The heartbeat
#: calls any step stuck at 45 minutes, and on 29 December the rounds took 30 to 47, with one at 51 while 64 college and
#: 20 NBA and hockey games were played again: the Status page said "Needs fixing" of a lane at work.
SIM_STUCK_S = 70 * 60
#: A weekly job past this many days since it last ended has missed its week (days); the backup is the one that
#: matters most.
WEEKLY_MAX_DAYS = 8.5
#: Jobs that run only when something calls for them, never on a calendar.
ON_DEMAND = ("chartfill",)
#: A job's last line that says it died. The box restarts into every push, and a job that ends under the next process
#: is reaped from its pid file with no exit code to read (maintenance._reap_pid_files: `exit` null), so its last line
#: is the only word of how it ended.
DIED = re.compile(r"Traceback|\b\w*Error\b|Exception|Killed|No space left|out of memory|Segmentation", re.I)
#: The deep refit's round: past this many days owing pieces it is behind; past the second, stuck (deepfit carries a
#: round at most ROUND_CARRY_MAX_DAYS).
ROUND_WARN_DAYS, ROUND_BAD_DAYS = 7, 14
#: A DEEP REFIT RUN THAT FINISHED NOTHING (16 December 2026). A run that reaches its own end says which pieces it did
#: ("round of <date>: nothing done this run; left for the next: ..." when none finished), so a night spent whole on a
#: piece that did not finish is written in plain words on the heartbeat and nothing read it: the round's own rule
#: above waits for ROUND_WARN_DAYS and then blames the budget, and the NBA's calibration sat at 17 October while run
#: after run ended this way. A run given at least this many minutes (deepfit.DEEP_BUDGET_S is fifty) that completed
#: no piece is the warning; a shorter run that did nothing was stopped, which the rules above already say.
REFIT_NOTHING_MIN = 40
#: A league in season whose newest calibration (`deepfit.temperature_ages`) is older than this many days: three weekly
#: rounds have gone by without its temperature step writing one market. Its OLDEST is read against the same bar, so a
#: league whose step writes a market or two and leaves the rest on an old fit is not silent (15 December 2026).
TEMPS_STALE_DAYS = 21
#: An in-season league's injury board older than this is a stale board (hours): the fetchers ask every few minutes
#: before games and every fifteen otherwise (espninjuries.ttl_for).
INJURY_MAX_H = 6.0
#: News a league reads (hours).
NEWS_MAX_H = 24.0
#: A league's sim pass older than this has not been reached by the sim lane (hours).
SIM_MAX_H = 12.0
#: The men whose simulated lines run off their own games before the page says so: luck alone names about one in a
#: league (engine/simrecord.off_bar).
OFF_MEN = 3
#: The Over/Under page and the Live tab's report bets are made every cycle (hours).
PAGE_MAX_H = 3.0
#: A BOARD WITH NO SLATE, IN ITS OWN WORD (`launch._board_counts` carries the builds' `status`). A quiet date and a
#: finished season are nights off: the league plays nobody, so no board, no picks, no sims and no line on the
#: Over/Under page are right, not missing. "schedule unknown" is the third empty day and the only one that is ours:
#: the build found no games AND could not fetch the lookback that would say whether the season is running, so it
#: refuses to guess (nba_build: "That is a gap on our side, not a claim that the league is finished"). Nothing read
#: that word until 9 December 2026, which is how a schedule reader that had stopped answering looked exactly like a
#: night off — an empty board, ok and fresh, with every check green.
SCHEDULE_UNKNOWN = "schedule unknown"
DARK_WORDS = ("no games today", "offseason", SCHEDULE_UNKNOWN)
SLATE = "slate"


def _board_words(hb: dict) -> tuple:
    """(the leagues whose board says it has no slate tonight, the leagues whose board says it priced one), by each
    board's own word. Both empty where no build says — and where `boards` is not a dict at all, since this runs
    before the readers and must never be what takes the check down."""
    boards = hb.get("boards")
    if not isinstance(boards, dict):
        return set(), set()
    said = {k: r.get("status") for k, r in boards.items() if isinstance(r, dict)}
    return ({k for k, st in said.items() if st in DARK_WORDS}, {k for k, st in said.items() if st == SLATE})


def _problem(part: str, level: str, what: str, look: str = "") -> dict:
    return {"part": part, "level": level, "what": what, **({"look": look} if look else {})}


def _age_words(s: float) -> str:
    s = max(0.0, float(s))
    if s < 90:
        return f"{s:.0f} seconds"
    if s < 90 * 60:
        return f"{s / 60:.0f} minutes"
    if s < 36 * 3600:
        return f"{s / 3600:.1f} hours"
    return f"{s / 86400:.1f} days"


def _epoch(v) -> float | None:
    """A heartbeat time as epoch seconds: a number, or a stamp (the box writes its local time without a zone, and a
    "Z" stamp in UTC)."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    if not isinstance(v, str) or not v:
        return None
    try:
        d = _dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.timestamp() if d.tzinfo else None


def _local_age(stamp, hb: dict, now: float) -> float | None:
    """How old a stamp in the box's own local time is: the heartbeat's own ``at`` (local) beside its ``at_epoch``
    gives the box's offset, so no zone has to be guessed."""
    if isinstance(stamp, (int, float)) and not isinstance(stamp, bool):
        return now - float(stamp)
    if not isinstance(stamp, str) or not stamp:
        return None
    if stamp.endswith("Z") or "+" in stamp[10:]:
        e = _epoch(stamp)
        return None if e is None else now - e
    try:
        here = _dt.datetime.fromisoformat(stamp[:19])
        box_at = _dt.datetime.fromisoformat(str(hb.get("at"))[:19])
        box_epoch = float(hb["at_epoch"])
    except (ValueError, TypeError, KeyError):
        return None
    return now - (box_epoch - (box_at - here).total_seconds())


def in_season(hb: dict) -> set:
    """The leagues in season, by the heartbeat's own word (``seasons.over`` names the ones out)."""
    over = set(((hb.get("seasons") or {}).get("over")) or [])
    return {s for s in SPORTS if s not in over}


# ---- one reader a part ----------------------------------------------------------------------------------------------

def _loop(hb, now, ctx):
    out = []
    at = hb.get("at_epoch")
    if not isinstance(at, (int, float)):
        return [_problem("loop", BAD, "The heartbeat carries no time: the refresh loop may never have finished a "
                         "cycle.", "launch.py write_heartbeat")]
    limit = max(LOOP_MIN_S, LOOP_CYCLES * float(hb.get("cycle_p50_s") or 0))
    if now - at > limit:
        out.append(_problem("loop", BAD, f"The refresh loop last wrote {_age_words(now - at)} ago, so every board is "
                            "frozen where it stopped.",
                            "launch.py main loop; the watchdog restarts it after 90 minutes"))
    if hb.get("warming"):
        out.append(_problem("loop", WARN, "The box restarted and has not finished its first full build yet."))
    swept = str(hb.get("swept") or "")
    if swept and swept != "ran" and not swept.startswith("skipped"):
        out.append(_problem("loop", WARN, f"The last cycle's sweep: {swept}.", "launch.py _swept"))
    return out


def _commit(hb, now, ctx):
    want = (ctx.get("expect") or "")[:8]
    have = str(hb.get("commit") or "")
    if want and have and have[:8] != want:
        return [_problem("commit", WARN, f"The box runs {have}; the branch's head is {want}. A push not taken within "
                         "the hour means the updater is stuck or a build of the new code failed.",
                         "deploy/autoupdate.py")]
    if not have:
        return [_problem("commit", WARN, "The heartbeat does not say which code is running.", "launch._running_commit")]
    return []


def _steps(hb, now, ctx):
    out = []
    for step, why in sorted((hb.get("step_fail") or {}).items()):
        out.append(_problem("step_fail", BAD, f"The {step} step failed: {why}", f"launch.py, the {step} step"))
    for step, secs in sorted((hb.get("step_s") or {}).items()):
        if isinstance(secs, (int, float)) and secs > STEP_SLOW_S:
            out.append(_problem("step_s", WARN, f"The {step} step took {_age_words(secs)} in one cycle.",
                                f"launch.py, the {step} step"))
    return out


def _disk(hb, now, ctx):
    gb = hb.get("disk_free_gb")
    if not isinstance(gb, (int, float)):
        return []
    if gb < DISK_BAD_GB:
        return [_problem("disk_free_gb", BAD, f"Only {gb:.1f} GB free on the data disk: a full disk stops every board.",
                         "data/cache, old backups, the history file's log")]
    if gb < DISK_WARN_GB:
        return [_problem("disk_free_gb", WARN, f"{gb:.1f} GB free on the data disk and falling as history grows.",
                         "data/cache, old backups (maintenance BACKUP_KEEP)")]
    return []


def _box(hb, now, ctx):
    b = hb.get("box") or {}
    cpus, load = b.get("cpus"), b.get("load")
    if isinstance(cpus, (int, float)) and cpus > 0 and isinstance(load, list) and len(load) >= 3:
        if float(load[2]) > LOAD_PER_CPU * cpus:
            return [_problem("box", WARN, f"The box is overloaded: load {float(load[2]):.1f} over 15 minutes on "
                             f"{int(cpus)} processor{'s' if cpus != 1 else ''}, so builds, sims and the weekly fits "
                             "wait on each other.", "launch._box_public")]
    return []


def _boards(hb, now, ctx):
    out = []
    live = ctx["season"]
    for k, r in sorted((hb.get("boards") or {}).items()):
        if not isinstance(r, dict):
            continue
        if k in SPORTS and k not in live:
            continue
        if r.get("ok") is False:
            out.append(_problem(f"boards.{k}", BAD, f"The {k} build failed and the page keeps its last good board: "
                                f"{r.get('note') or 'no reason given'}.", f"{k}_build.py, launch.refresh_{k}"))
        at = r.get("at_epoch")
        if isinstance(at, (int, float)) and now - at > BOARD_MAX_H * 3600:
            out.append(_problem(f"boards.{k}", BAD, f"The {k} board was last rebuilt {_age_words(now - at)} ago.",
                                f"launch.refresh_{k}"))
        if r.get("status") == SCHEDULE_UNKNOWN:
            out.append(_problem(f"boards.{k}", BAD, f"The {k} schedule could not be read: no games came back for "
                                "today and neither did the lookback that would say whether the season is running, "
                                "so the board is empty and says so. Until it reads, the league has no board, no "
                                "picks, no sims and no line anywhere on the site.",
                                f"{k}_build.py, the schedule step; engine/sources/fetch.py"))
        t = r.get("truth") or {}
        if isinstance(t, dict) and t.get("count"):
            what = ", ".join(f"{a} {b}" for a, b in sorted((t.get("by_check") or {}).items()))
            out.append(_problem(f"boards.{k}", BAD, f"The {k} board's self-check: {t['count']} of {t.get('checked')} "
                                f"claims fail ({what}).", "engine/boardtruth"))
    return out


def _chores(hb, now, ctx):
    out = []
    for lane, c in sorted((hb.get("chores") or {}).items()):
        if not isinstance(c, dict):
            continue
        if c.get("stuck") and not (lane == "sim" and (c.get("running_s") or 0) <= SIM_STUCK_S):
            out.append(_problem(f"chores.{lane}", BAD, f"The {lane} chores are stuck in {c.get('step')} for "
                                f"{_age_words(c.get('running_s') or 0)}.", "engine/maintenance"))
        if c.get("killed"):
            out.append(_problem(f"chores.{lane}", BAD, f"The system killed the {lane} chores in "
                                f"{(c.get('killed') or {}).get('step') or 'a step'} (out of memory, most likely).",
                                "engine/maintenance"))
        rest = c.get("resting_until_epoch")
        if isinstance(rest, (int, float)) and rest > now and not c.get("killed"):
            out.append(_problem(f"chores.{lane}", WARN, f"The {lane} chores stopped at their time limit; they run "
                                f"again in {_age_words(rest - now)}.",
                                "engine/maintenance, the lane's stack in the log"))
        done = c.get("done_epoch")
        limit = {"daily": CHORES_MAX_H, "settle": SETTLE_MAX_H}.get(lane)
        if limit and isinstance(done, (int, float)) and not c.get("step") and now - done > limit * 3600:
            out.append(_problem(f"chores.{lane}", BAD, f"The {lane} chores last finished {_age_words(now - done)} ago.",
                                "engine/maintenance"))
    return out


def _weekly(hb, now, ctx):
    out = []
    for job, e in sorted((hb.get("weekly") or {}).items()):
        if not isinstance(e, dict):
            continue
        if e.get("exit") not in (None, 0):
            out.append(_problem(f"weekly.{job}", BAD, f"The {job} job exited with {e.get('exit')}: "
                                f"{e.get('last') or 'no last line'}.", f"engine/{job}.py; maintenance weekly log"))
        elif e.get("exit") is None and not e.get("running") and DIED.search(str(e.get("last") or "")):
            out.append(_problem(f"weekly.{job}", BAD, f"The {job} job's last line says it died: {e.get('last')}.",
                                f"engine/{job}.py; maintenance weekly log"))
        if e.get("cut_off"):
            out.append(_problem(f"weekly.{job}", WARN, f"The {job} job was cut off at its time limit: "
                                f"{e.get('last') or 'no last line'}.", f"engine/{job}.py"))
        age = _local_age(e.get("ended"), hb, now)
        if (job not in ON_DEMAND and not e.get("running") and age is not None
                and age > WEEKLY_MAX_DAYS * 86400):
            out.append(_problem(f"weekly.{job}", BAD if job.startswith("backup") else WARN,
                                f"The {job} job last ended {_age_words(age)} ago, past its week.",
                                "engine/maintenance, the day it is due"))
        # A WEEKLY JOB THAT NEVER SAID ITS LAST WORD (10 December 2026). The deep refit of 10 December ended after
        # 25 minutes of its 50 with no exit code, not cut off at its ceiling, and its last line was "deep refit:
        # nfl_props — starting (4 left in this round)": a piece beginning, not a round closing. `deepfit.run_round`
        # always ends on a line of its own ("round of <date>: … left for the next: …", or "… complete"), and the log
        # is written as the job speaks, so a last word that is a piece's start means the run was stopped inside that
        # piece — with no traceback for `DIED` to catch, no ceiling for `cut_off`, and no exit code, because an
        # earlier process was its parent (maintenance._reap_pid_files records exit None there for a clean finish
        # too, which is why the last line is the only witness). On one processor at load 4.5, with every weekly child
        # nice'd and put first in line for the OOM killer (childproc.below_server), the kernel is what stops it.
        # Nothing read this, so a round that is being killed every night looked merely slow and the round's own line
        # below blamed a 50-minute budget for time the run never got to spend.
        if (job == "deepfit" and e.get("exit") is None and not e.get("running") and not e.get("cut_off")
                and " — starting (" in str(e.get("last") or "")):
            mins = e.get("minutes")
            out.append(_problem("weekly.deepfit", BAD, "The deep refit was stopped inside a piece"
                                + (f" after {mins} minutes" if isinstance(mins, (int, float)) else "")
                                + f" and never finished its run: its last word is {str(e.get('last'))!r}, a piece "
                                "starting, where a run that reaches its own end says which pieces it did and which "
                                "it leaves. Nothing cut it off at its ceiling and it left no exit code, so the box "
                                "stopped it — out of memory, most likely.",
                                "engine/maintenance._reap_pid_files, engine/childproc.below_server; the box's free "
                                "memory while the refit runs beside the builds"))
        rnd = e.get("round") or {}
        # A NIGHT SPENT AND NO PIECE FINISHED (16 December 2026, REFIT_NOTHING_MIN). The run of this morning took 51 of
        # its 50 minutes and its own last word was "round of 2026-12-09: nothing done this run": the first piece in
        # line ran the whole budget, did not finish, and went to the back of the queue, which is how the round of
        # 9 December still owed seven pieces a week later and the NBA's count markets still carried October's
        # calibration. Nothing read that line. The round's rule below only counts the round's days and then blames
        # the fifty minutes, and a run killed inside a piece is the rule above; this is the run that was given its
        # whole night, ended properly, and wrote nothing.
        if (job == "deepfit" and not e.get("running")
                and re.search(r"round of \S+: nothing done this run", str(e.get("last") or ""))
                and float(e.get("minutes") or 0) >= REFIT_NOTHING_MIN):
            part = "; ".join(rnd.get("part_way") or []) if isinstance(rnd, dict) else ""
            left = ", ".join(rnd.get("left") or []) if isinstance(rnd, dict) else ""
            out.append(_problem("weekly.deepfit", WARN,
                                f"The deep refit ran {float(e.get('minutes') or 0):.0f} minutes and finished no piece"
                                + (f": the round of {rnd.get('round')} still owes {left}" if left else "")
                                + (f" (part-way: {part})" if part else "")
                                + ". A run spends its night on the first piece in line that fits the time left, and a "
                                "piece that does not finish keeps nothing but what its resuming fitters wrote, so a "
                                "league whose fitters outlast one run is refitted by no run at all.",
                                "engine/deepfit run_round (need_of, the piece that did not finish) and "
                                "DEEP_BUDGET_S; the piece named part-way"))
        if job == "deepfit" and isinstance(rnd, dict) and rnd.get("left"):
            try:
                days = (_dt.date.fromtimestamp(now) - _dt.date.fromisoformat(str(rnd.get("round"))[:10])).days
            except ValueError:
                days = 0
            if days > ROUND_WARN_DAYS:
                part = "; ".join(rnd.get("part_way") or [])
                out.append(_problem("weekly.deepfit", BAD if days > ROUND_BAD_DAYS else WARN,
                                    f"The deep refit's round of {rnd.get('round')} still owes "
                                    f"{', '.join(rnd['left'])} after {days} days"
                                    + (f" (part-way: {part})" if part else "")
                                    + ". One run a night of 50 minutes is not enough for a sport whose fitters take "
                                    "longer, so what waits on the round waits with it.",
                                    "engine/deepfit DEEP_BUDGET_S, run_round"))
        # A LEAGUE'S CALIBRATION NOBODY REWRITES (14 December 2026): the NBA's was 58 days old, from 17 October, under
        # a board whose threes the clamp then killed nearly all of (`deepfit.temperature_ages`). In season only.
        temps = e.get("temperatures") if job == "deepfit" else None
        for sp in sorted(ctx.get("season") or ()) if isinstance(temps, dict) else ():
            t = temps.get(sp) if isinstance(temps.get(sp), dict) else {}
            try:
                days = (_dt.date.fromtimestamp(now) - _dt.date.fromisoformat(str(t.get("newest") or "")[:10])).days
            except ValueError:
                continue
            if days > TEMPS_STALE_DAYS:
                out.append(_problem("weekly.deepfit", WARN,
                                    f"The {sp.upper()}'s calibration was last fitted on {t['newest']}, {days} days "
                                    f"ago: none of its {t.get('markets')} markets since. The weekly refit's "
                                    "temperature step has not written it, so the board corrects today's model with "
                                    "an old fit.",
                                    "engine/deepfit _refit_sport (temperatures) and COUNT_FITS; calibrate.py"))
                continue
            # THE MARKETS THE STEP LEAVES BEHIND (15 December 2026): the rule above reads the league's NEWEST fit, so
            # it falls silent the moment one market is written — and on 15 December the NBA's newest was that very
            # day while its oldest was still 17 October, the fit the owner's complaint of 14 December named. Eleven
            # markets, four of them refitted and seven still carrying October's (the heartbeat's own
            # nba_switches.count.store off_curve). A league whose oldest fit is weeks old is correcting today's model
            # with an old one in those markets, whatever its newest says.
            try:
                old_days = (_dt.date.fromtimestamp(now) - _dt.date.fromisoformat(str(t.get("oldest") or "")[:10])).days
            except ValueError:
                continue
            if old_days > TEMPS_STALE_DAYS:
                # AND WHICH MARKETS THEY ARE (21 December 2026). The warning said one of college basketball's five
                # was still 29 November and left the owner to work out which. `cbb_count` refits four of the five
                # (ast, fg3m, pts, pra) and the heartbeat had all four on the narrow curve, so the stale one was the
                # fifth, which no per-market refit touches — the fact that says where to look. The names come from
                # `deepfit.temperature_ages`'s by_market; without it the line reads as it did before.
                named = ", ".join(sorted(m for m, d in (t.get("by_market") or {}).items()
                                         if str(d or "")[:10] == str(t.get("oldest") or "")[:10]))
                out.append(_problem("weekly.deepfit", WARN,
                                    f"The {sp.upper()}'s calibration was refitted on {t['newest']}, but the oldest "
                                    f"of its {t.get('markets')} markets is still the fit of {t['oldest']}, "
                                    f"{old_days} days old"
                                    + (f" ({named})" if named else "")
                                    + ": the temperature step is writing some of the league's "
                                    "markets and leaving the rest on an old fit, so the board corrects today's "
                                    "model with it in those.",
                                    "engine/deepfit _refit_sport (temperatures) and COUNT_FITS; calibrate.py"))
    return out


def _doors(hb, now, ctx):
    doors = {k: v for k, v in (hb.get("espn_doors") or {}).items() if isinstance(v, dict)}
    if not doors:
        return []
    bad = {k: v.get("status") for k, v in doors.items() if v.get("status") not in (200, None)}
    if bad and len(bad) == len(doors):
        return [_problem("espn_doors", BAD, "Every ESPN address refuses the box ("
                         + ", ".join(f"{k} {v}" for k, v in sorted(bad.items()))
                         + "): scores, injuries, news and rosters are served from old copies.",
                         "engine/sources/fetch.py, espnhoops._espn_json")]
    if bad:
        return [_problem("espn_doors", WARN, ", ".join(f"{k} answers {v}" for k, v in sorted(bad.items()))
                         + "; the readers go to the other address.", "engine/sources/fetch.py ESPN_WEB_HOST")]
    return []


def _feeds(hb, now, ctx):
    out = []
    f = hb.get("feeds") or {}
    live = ctx["season"]
    for kind, limit, level in (("injuries", INJURY_MAX_H, BAD), ("news", NEWS_MAX_H, WARN)):
        for lg, age in sorted((f.get(kind) or {}).items()):
            if lg in live and isinstance(age, (int, float)) and age > limit * 3600:
                what = "injury board" if kind == "injuries" else kind
                look = "engine/sources/espninjuries.py" if kind == "injuries" else "engine/sources/espnnews.py"
                out.append(_problem(f"feeds.{kind}", level, f"The {lg} {what} is {_age_words(age)} old: the page and "
                                    "the board read that copy.", look))
    return out


def _sims(hb, now, ctx):
    out = []
    live = ctx["season"]
    for key, v in sorted(hb.items()):
        if not key.startswith("simgame") or not isinstance(v, dict):
            continue
        lg = key.split("_", 1)[1] if "_" in key else "nfl"
        if lg not in live:
            continue
        res = str(v.get("result") or "")
        if v.get("error"):
            out.append(_problem(key, BAD, f"The {lg} sim pass failed: {v['error']}", "simgame_build.py"))
        if res == "no logs":
            out.append(_problem(key, BAD, f"The {lg} sims could not read the players' game logs.", "simgame_build.py"))
        # "NO BOARD" IS A NIGHT OFF OR A LANE THAT CANNOT REACH THE LEAGUE (9 December 2026). `board_doc` answers
        # None for a board with no `games` at all, which is every dark night as well as a board the lane cannot
        # open — so it was never worth saying until the board's own word could tell the two apart. With a slate
        # priced and the lane still finding nothing, the league's sims, its sim record and the parlay legs they
        # feed have all stopped.
        if res == "no board" and lg in ctx["slated"]:
            out.append(_problem(key, BAD, f"The {lg} sim lane found no board with games to play, though the {lg} "
                                "board was built with a priced slate: no sims, no sim record and no simulated "
                                "parlay legs for the league.",
                                "simgame_build.board_doc, engine/gate.full_board_file"))
        age = _local_age(v.get("at"), hb, now)
        if age is not None and age > SIM_MAX_H * 3600:
            out.append(_problem(key, WARN, f"The {lg} sim pass last ran {_age_words(age)} ago.",
                                "launch._sim_lane, simgame_build.py"))
        if v.get("out_kept_n") or (v.get("outs") and v.get("out_left")):
            out.append(_problem(key, BAD, f"The {lg} sims still play a man ruled out (outs {v.get('outs') or 0}, left "
                                f"{v.get('out_left') or 0}, kept {v.get('out_kept_n') or 0}).",
                                "simgame_build.py outs; the injury readers"))
        if lg in ("nba", "cbb", "nhl") and v.get("zones") == "unmeasured":
            out.append(_problem(key, WARN, f"The {lg} sims' defence map has never been measured.",
                                "engine/maintenance.maybe_sim_maps, engine/inventionfit"))
        # WHO THE SIMS RUN OFF HIS OWN NIGHTS (14 December 2026; the owner, of a Lions passer the sims ran six times a
        # game: "figure out where any other issues like that could be popping up for all sports"): the record's
        # counts (engine/simrecord.off_counts), the names on the members' Sim Games record. Luck alone names about one
        # man a league (simrecord.off_bar), so a man or two is the record's to show and not a fault to look for.
        off = v.get("off") if isinstance(v.get("off"), dict) else {}
        named = int(off.get("players") or 0) >= OFF_MEN
        if named or off.get("roles"):
            bits = []
            if named:
                bits.append(f"{off['players']} players' lines run off their own games over three or more of them, "
                            "where luck gives about one")
                # which stats, the most first (simrecord.off_by_stat): under = the sims' line below the real one
                by = off.get("by_stat") if isinstance(off.get("by_stat"), dict) else {}
                most = sorted(((st, d) for st, d in by.items() if isinstance(d, dict)),
                              key=lambda sd: (-(int(sd[1].get("low") or 0) + int(sd[1].get("high") or 0)), sd[0]))[:3]
                if most:
                    bits[-1] += " (" + "; ".join(f"{st}: {int(d.get('low') or 0)} under, {int(d.get('high') or 0)} over"
                                                  for st, d in most) + ")"
            if off.get("roles"):
                bits.append(f"{off['roles']} position stat{'s' if off['roles'] != 1 else ''} lean off the real ones")
                # which, the furthest first (simrecord.off_counts ``roles_by``: [lines, simulated, real] averages)
                rb = off.get("roles_by") if isinstance(off.get("roles_by"), dict) else {}
                far = []
                for st, by in rb.items():
                    for pos, v in (by.items() if isinstance(by, dict) else ()):
                        try:
                            n, sim, real = int(v[0]), float(v[1]), float(v[2])
                        except (TypeError, ValueError, IndexError):
                            continue
                        far.append((abs(real - sim) / max(abs(sim), abs(real), 1e-9), st, pos, n, sim, real))
                far.sort(key=lambda x: (-x[0], x[1], x[2]))
                if far:
                    bits[-1] += " (" + "; ".join(f"{pos} {st}: sims {sim:g}, real {real:g} over {n} lines"
                                                  for _r, st, pos, n, sim, real in far[:3]) + ")"
            out.append(_problem(key, WARN, f"The {lg} sims: {' and '.join(bits)} (the Sim Games record names them).",
                                "engine/simrecord.players_off and lean_by_role; the inputs (engine/simgameboard) "
                                "or the engine"))
    return out


def _pages(hb, now, ctx):
    out = []
    live = ctx["season"] - {"ufc"}
    for key, label in (("over_under", "Over/Under page"), ("simple_feed", "simplified view's feed")):
        v = hb.get(key) or {}
        if not v:
            continue
        if v.get("error"):
            out.append(_problem(key, BAD, f"The {label} could not be made: {v['error']}",
                                f"engine/{key.replace('_', '')}.py"))
        for lg, why in sorted((v.get("errors") or {}).items()):
            out.append(_problem(key, WARN, f"The {label} could not read the {lg} board ({why}).",
                                f"engine/{key.replace('_', '')}.py"))
        age = _local_age(v.get("at"), hb, now)
        if age is not None and age > PAGE_MAX_H * 3600:
            out.append(_problem(key, WARN, f"The {label} was last made {_age_words(age)} ago.", "launch.py"))
        # A LEAGUE THAT IS NOT PLAYING IS NOT A MISSING BOARD (9 December 2026). Both pages carry a league only
        # where it has something to show, so every dark night read as a page with a board missing from it: on 9
        # December the check said "The Over/Under page has no nba board in it" on an NBA Cup knockout night, when
        # the league itself was not playing. `boards.<lg>.status` is the board's own word for that, and a board
        # that says "schedule unknown" is reported by `_boards` as the schedule read it is, not twice as a page.
        # NOR IS A LEAGUE STILL WAITING ON ITS PRICES (10 December 2026): the same wolf, cried from the other side.
        # On 10 December this said "The Over/Under page has no cbb, nhl board in it" at 06:30, with both boards
        # built, fresh and carrying a full slate — 19 college games and 11 hockey games — because at that hour not
        # one player line in either league was quoted yet (cbb's prop inputs 0 s, the hockey scorers 0 quoted), and
        # a page that lists a league only once it has a line to show had nothing to list. `weighed` is each page's
        # own word for every league it was handed a board for, so the one hole left to report is the real one: a
        # league in season, playing tonight, whose board never reached the page at all. Read off `leagues` where a
        # heartbeat predates `weighed` (the box runs the branch's head, but never mid-deploy).
        held = set(v.get("weighed") or (v.get("leagues") or {}).keys()) | set(v.get("missing") or [])
        missing = sorted(live - held - ctx["dark"])
        if held and missing:
            out.append(_problem(key, WARN, f"The {label} has no {', '.join(missing)} board in it.", "launch.py"))
    r = hb.get("report_live") or {}
    if r:
        if r.get("warm") is False:
            out.append(_problem("report_live", WARN, "The Live tab's report bets are not being made ahead: each is "
                                "made when a member asks, slower.", "server.report_live_warm"))
        age = _local_age(r.get("at"), hb, now)
        if age is not None and age > PAGE_MAX_H * 3600:
            out.append(_problem("report_live", WARN, f"The Live tab's report bets were last made {_age_words(age)} "
                                "ago.", "engine/reportlive"))
    return out


def _history(hb, now, ctx):
    h = hb.get("history_db") or {}
    wal = h.get("wal_mb")
    if isinstance(wal, (int, float)) and wal > 2048:
        return [_problem("history_db", WARN, f"The history file's write-ahead log is {wal / 1024:.1f} GB: nothing has "
                         "folded it back in.", "engine/db, the checkpoint")]
    return []


def _team_index(hb, now, ctx):
    t = hb.get("team_index") or {}
    res = t.get("result")
    if res and res not in ("built", "kept", "exists", "fresh"):
        return [_problem("team_index", WARN, f"The game logs' team index: {res}.", "engine/maintenance team index")]
    return []


def _kalshi(hb, now, ctx):
    k = hb.get("kalshi") or {}
    if k.get("mode") not in (None, "off") and k.get("stopped"):
        return [_problem("kalshi", WARN, f"The Kalshi trader is stopped: {k.get('stopped')}.", "engine/kalshitrade")]
    return []


def _problems_part(hb, now, ctx):
    return []


#: THE AUDIT'S SHADOW BOOK (engine/shadowbook, 8 December 2026): it grades every 3 hours (SETTLE_EVERY_S) as its own
#: chore; a book with picks still open whose last grading is older than this has stopped grading.
SHADOW_MAX_H = 12


def _shadow(hb, now, ctx):
    sh = hb.get("shadow")
    if not isinstance(sh, dict):
        return []                                   # no file yet (a new box, or the book switched off): nothing to grade
    open_ = sum(int(n) for _cat, by in sh.items() if isinstance(by, dict)
                for status, n in by.items() if status == "open" and isinstance(n, (int, float)))
    at = sh.get("graded_at")
    if open_ and (not isinstance(at, (int, float)) or now - at > SHADOW_MAX_H * 3600):
        when = f"last graded {_age_words(now - at)} ago" if isinstance(at, (int, float)) else "has never graded"
        return [_problem("shadow", WARN, f"The audit's shadow book holds {open_} open picks and {when}.",
                         "engine/shadowbook.settle_due; launch._run_autosettle")]
    return []


#: A route whose answers' p95 runs past this, over at least API_MIN_N answers, is slow enough to say (engine/apitiming).
API_P95_WARN_MS = 8000
API_MIN_N = 30


def _api(hb, now, ctx):
    out = []
    for route, r in sorted(((hb.get("api") or {}).get("routes") or {}).items()):
        if not isinstance(r, dict):
            continue
        p95, n = r.get("p95"), r.get("kept") or r.get("n") or 0
        if isinstance(p95, (int, float)) and p95 > API_P95_WARN_MS and n >= API_MIN_N:
            out.append(_problem(f"api.{route}", WARN, f"{route} answers slowly: p95 {p95 / 1000:.1f} s over its last "
                                f"{n} answers (p50 {(r.get('p50') or 0) / 1000:.1f} s).",
                                "server.py Server-Timing on that route; engine/apitiming"))
    return out


def _quiet(hb, now, ctx):
    return []


#: Every part the heartbeat writes and the reader that checks it. A part read with another's reader names that one; a
#: part that only informs (``_quiet``) says why it needs no check. tests/test_the_live_check_reads_every_part.py holds
#: this table to launch.py's heartbeat.
RULES = {
    "at": _loop, "at_epoch": _loop, "cycle_p50_s": _loop, "cycle_s": _loop, "cycles_s": _loop, "cycles_timed": _loop,
    "interval_s": _loop, "swept": _loop, "warming": _loop,
    "commit": _commit,
    # the updater's flag: the box takes pushes through deploy/autoupdate.py either way (the commit is the check)
    "auto_update": _quiet,
    "step_fail": _steps, "step_s": _steps,
    "disk_free_gb": _disk,
    "box": _box,
    "boards": _boards,
    "chores": _chores,
    "weekly": _weekly,
    "espn_doors": _doors,
    "feeds": _feeds,
    "history_db": _history,
    "simgame": _sims, "simgame_cfb": _sims, "simgame_nhl": _sims, "simgame_nba": _sims, "simgame_cbb": _sims,
    "simgame_ufc": _sims, "simgame_mlb": _sims, "simgame_wnba": _sims,
    "over_under": _pages, "simple_feed": _pages, "report_live": _pages,
    "shadow": _shadow,
    "api": _api,
    "team_index": _team_index,
    "kalshi": _kalshi,
    # the leagues out of season: read by every other reader (in_season), nothing of its own to fail
    "seasons": _quiet,
    # counts of what the kept reads did, the odds bill and the college copies: measurements, not jobs
    "logcache": _quiet, "odds_bill": _quiet, "cfb_copies": _quiet,
    # what the NBA's own checks decided: a verdict, not a job (their runs are the deep refit's, read above)
    "nba_switches": _quiet,
    # this check's own answer, written back by the box
    "problems": _problems_part,
}


def problems(hb: dict, now: float | None = None, expect: str = "") -> list:
    """Every problem the heartbeat shows, the bad ones first: ``[{"part", "level", "what", "look"}]``. A part with no
    reader in RULES is itself a problem, so a new part is never silently unchecked. Never raises."""
    if not isinstance(hb, dict) or not hb:
        return [_problem("heartbeat", BAD, "No heartbeat could be read.", "launch.py write_heartbeat")]
    now = time.time() if now is None else float(now)
    dark, slated = _board_words(hb)
    ctx = {"season": in_season(hb), "expect": expect or "", "dark": dark, "slated": slated}
    out, seen = [], set()
    for key in hb:
        fn = RULES.get(key)
        if fn is None:
            out.append(_problem(key, WARN, f"The heartbeat has a part named {key} that nothing checks.",
                                "engine/livecheck RULES"))
            continue
        if fn in seen:
            continue
        seen.add(fn)
        try:
            out.extend(fn(hb, now, ctx))
        except Exception as exc:                                    # noqa: BLE001 — one reader, never the check
            out.append(_problem(key, WARN, f"This check could not read {key}: {type(exc).__name__}: {exc}",
                                "engine/livecheck"))
    return sorted(out, key=lambda p: (p["level"] != BAD, p["part"]))


def fetch(url: str = URL, timeout: int = 30) -> dict:
    """The live heartbeat, read once."""
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def report(found: list) -> str:
    if not found:
        return "live check: nothing wrong"
    lines = [f"live check: {sum(p['level'] == BAD for p in found)} bad, {sum(p['level'] == WARN for p in found)} to "
             "watch"]
    for p in found:
        lines.append(f"  {'✗' if p['level'] == BAD else '!'} {p['part']}: {p['what']}"
                     + (f"  [look: {p['look']}]" if p.get("look") else ""))
    return "\n".join(lines)


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Read the box's heartbeat for what is wrong.")
    ap.add_argument("--file", help="a heartbeat file instead of the live site")
    ap.add_argument("--url", default=URL, help="the heartbeat's address (the live site's by default)")
    ap.add_argument("--expect", default="", help="the commit the box should be running")
    ap.add_argument("--json", action="store_true", help="the problems as JSON, for a script or the weekly sweep")
    a = ap.parse_args(argv)
    try:
        hb = json.load(open(a.file, encoding="utf-8")) if a.file else fetch(a.url)
    except Exception as exc:                                        # noqa: BLE001
        print(f"live check: the heartbeat could not be read ({type(exc).__name__}: {exc})")
        return 2
    found = problems(hb, expect=a.expect)
    print(json.dumps(found, ensure_ascii=False, indent=1) if a.json else report(found))
    return 1 if any(p["level"] == BAD for p in found) else 0


if __name__ == "__main__":                                          # pragma: no cover
    sys.exit(main())
