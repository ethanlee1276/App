"""Run the deep fitters for every sport that has the history to support it.

Three rungs walk the HISTORY DB through a sport's own engine rather than
through the journal: the recency dial (`formfit`), the per-player memory
(`playerfit`) and the probability temperatures (`calibrate`). They are
the strongest fits this project has, and until now they were the only
learning on the site a human had to remember to run.

The gap, quoting launch.py's own note from 2026-08-16 — Ethan: *"i wanna
make sure the self learning and all of that shit is wrapped into nfl
too."* — was never the code. All three take ``--sport`` and all three
DEFAULT TO MLB, so unless somebody typed the flag, only baseball had
ever been deep-fitted. `engine.journalfit` covers every sport off the
journal and runs nightly; that is the universal rung, and it is a
different and weaker thing than this.

It was worth automating because it is not a formality. Run against the
NFL's 329,434 ingested log rows for the first time on 2026-08-27, the
recency dial moved three of its four markets, each on more than twenty
thousand settled predictions.

ORDER IS LOAD-BEARING and is the one launch.py's refit command uses:
dial, then memory, then temperature LAST — the first two move the model
the third is calibrating, and a temperature fitted before them describes
a model that no longer exists.

Each fitter carries its own adoption gate (a minimum sample, a Brier
margin, a plateau check), so a sport without the history declines on its
own. That is why this can be scheduled generously: the schedule does not
decide what gets adopted, the evidence does.

Standard library only.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: dial → memory → temperature. Do not reorder; see the docstring.
REFIT_ORDER = (("recency dial", "formfit.py"),
               ("player memory", "playerfit.py"),
               ("temperatures", "calibrate.py"))

#: Log rows a sport needs before a deep fit is even attempted. Well below
#: any fitter's own adoption bar — this only avoids spending minutes of a
#: 1-vCPU box's night walking an empty table.
MIN_LOG_ROWS = 2_000

#: A fitter that has not finished in this long has found something
#: pathological. Bounded so a weekly job cannot become a permanent one.
#: Forty-five minutes since 2026-10-14: the NBA's temperature fit, on
#: twice the history it had (last season's box scores read again with
#: steals, blocks and turnovers), ran past the old fifteen and was skipped;
#: run by hand without a limit on the box it took 17 minutes, niced, beside
#: the board sweep. The refit is a detached child, outside the chores'
#: hour, so the longer bound costs the site nothing.
TIMEOUT_S = 2700


def sports_with_history(db: str = "data/history.db") -> list[str]:
    """Which supported sports actually have enough logs to fit."""
    return list(_row_counts(db))


def _row_counts(db: str = "data/history.db") -> dict:
    """{sport: its player_game_logs rows} for every supported sport with
    enough of them to fit, in sport order. The round reads the count as
    "has anything new landed since this sport's last full fit"."""
    import sqlite3
    try:
        from formfit import SPORT_MARKETS          # noqa: PLC0415
    except Exception:                              # noqa: BLE001
        sys.path.insert(0, ROOT)
        from formfit import SPORT_MARKETS          # noqa: PLC0415
    path = db if os.path.isabs(db) else os.path.join(ROOT, db)
    if not os.path.isfile(path):
        return {}
    conn = sqlite3.connect(path)
    try:
        out = {}
        for sport in sorted(SPORT_MARKETS):
            n = conn.execute(
                "SELECT COUNT(*) FROM player_game_logs WHERE sport=?",
                (sport,)).fetchone()[0]
            if n >= MIN_LOG_ROWS:
                out[sport] = n
        return out
    finally:
        conn.close()


def refit_sport(sport: str, db: str = "data/history.db", say=None) -> list[str]:
    """Run all three fitters for one sport. Returns log lines.

    Invokes the real CLIs rather than reimplementing them, so there is
    exactly one definition of each fit and this cannot drift from the
    thing it runs — the same reasoning launch.py's refit command gives.

    ``say``, when given, hears each fitter start and finish as it happens
    (`python3 -m engine.deepfit nba` passes print). The lines alone come
    back only at the end — the runbook's step AI printed nothing for 25
    minutes on 2026-10-17 and was stopped, when the temperature fit on its
    own had taken 17 the run before.
    """
    return _refit_sport(sport, db, say)[0]


def _refit_sport(sport: str, db: str = "data/history.db", say=None,
                 deadline: float | None = None, skip=(), on_done=None,
                 clean_before: bool = True, last: str | None = None,
                 round_of: str | None = None, aside=()) -> tuple[list[str], bool]:
    """`refit_sport`, and whether all three fitters ran to an answer.

    ``deadline`` (a time.monotonic() reading) bounds every fitter by what
    is left of the weekly job's budget as well as by TIMEOUT_S, so a piece
    stops itself before the chores' reaper stops the whole job. A fitter
    cut off by either bound leaves the sport unfinished: the round keeps
    it, and the next run tries it again.

    RESUMED INSIDE THE SPORT (2026-11-05). The live heartbeat that morning:
    the round ran 68 minutes and finished nothing, the NFL first in line,
    its fits still dated late August. A sport's three fitters were one
    piece, so a run that finished the recency dial and was cut off in the
    player memory threw the dial's work away and began again at the dial:
    a sport whose three fitters outgrow one run could never finish.
    ``skip`` names the fitters already done this round, which are not run
    again; ``on_done(label, seconds, status)`` hears each fitter as it ends
    ("ok", "failed", "cut_off", or "cut_short" for one that had only the
    last minutes of a run and kept nothing new in them), so the round
    writes it down at once (the reaper may stop the job before this
    returns). ``clean_before`` is
    False when a fitter failed in an earlier run of the round, so the
    NBA's switch still waits for a clean refit. ``last`` is a fitter cut
    off earlier in the round: it goes last, so one fitter that outgrows a
    run cannot keep the other two from theirs (the board keeps reading its
    previous fit meanwhile).

    ``round_of`` is the round's first day. The recency dial and the
    temperatures are handed it (``--resume-after``): each writes a market
    as it is fitted and keeps the ones fitted since then, so a run cut off
    inside one loses only the market it was walking.

    THE TEMPERATURES AFTER WHATEVER THEY WERE MEASURED ON (29 December 2026).
    They correct the chances the dial and the player memory make. With the
    dial cut off and taken last, a round fitted them on the old dial, then
    finished the dial, and the board read that pair until the next week. When
    the dial or the memory finishes in a round whose temperatures are done,
    they are run once more, and each market whose settings did not change is
    kept (calibrate._kept). ``aside``: the fitters of ``skip`` that were set
    aside for the round, which stay so."""
    import time as _time
    lines = []
    finished = True
    clean = clean_before
    #: what made this run not clean, for a count switch's wait (`_count_waits`)
    bad: list = []
    tell = on_done or (lambda *_a: None)
    note = say or (lambda _l: None)
    # THE NBA FITS ON WHAT ITS OWN CHECK DECIDED (engine/nba/switches): the
    # spread its verdict asks for, so the calibration is fitted on the board
    # as it will price — and the switch is thrown only after this refit has
    # run clean, the runbook's order. A setting on the box decides outright:
    # then there is no target, and the fitters read the box's setting.
    env = None
    held: list = []
    if sport == "nba":
        from .nba import switches
        want = switches.target("spread")
        if want is not None:
            env = dict(os.environ, QB_NBA_SPREAD="1" if want else "0")
            held.append("spread")
            lines.append(f"deep refit: nba fits with the spread that follows the projection "
                         f"{'ON' if want else 'OFF'}, as the box's own check asks")
    # THE COUNT CURVES THE SAME WAY (step AKN): the league's refit fits its
    # calibration on the narrower count curve the measurement asks for, and
    # the switch follows only a clean refit whose stored corrections say they
    # were fitted on it (engine/nba/switches.MEASURED; its line comes last).
    count = {"nba": "count", "cbb": "count_cbb"}.get(sport)
    if count:
        from .nba import switches
        want = switches.target(count)
        if want is not None:
            env = dict(env or os.environ, **{switches.ENV[count]: "1" if want else "0"})
            held.append(count)
    # ON A CURVE THE BOARD IS NOT ON YET, ALL OR NOTHING (29 December 2026). calibrate.py saves each market as it is
    # fitted. While a switch this refit decides is still to be thrown (`switches.apply_target`, after a clean refit) the
    # board prices on the old curve, and a market saved early would correct it for the new one for as long as the refit
    # takes; those markets are saved together at the end, as they always were, in the one run that throws the switch.
    waiting = [n for n in held if switches.is_on(n) != switches.target(n)]
    order = [f for f in REFIT_ORDER if f[0] != last] + [f for f in REFIT_ORDER if f[0] == last]
    #: done this round, before this run or in it
    done = set(skip)
    while order:
        label, script = order.pop(0)
        if label in done:
            lines.append(f"deep refit: {sport} {label} — done earlier this round")
            continue
        cmd = [sys.executable, script, "--from-db", db, "--sport", sport]
        at_end = bool(waiting) and script == "calibrate.py"
        resumes = label in RESUMES and not at_end
        if round_of and resumes:
            cmd += ["--resume-after", round_of]
        if at_end:
            cmd += ["--save-at-end"]
        t0 = _time.monotonic()
        bound = TIMEOUT_S if deadline is None else min(TIMEOUT_S, deadline - t0)
        if bound < 1:
            lines.append(f"⚠️  {sport} {label}: no time left in this run — left for the next")
            note(lines[-1])
            finished = False
            break
        note(f"  {sport} {label}: running {script} (up to {bound / 60:.0f} min)…")
        kept_before = _dial_kept(sport, round_of) if script == "formfit.py" else None
        try:
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True,
                               text=True, timeout=bound, env=env)
        except subprocess.TimeoutExpired as exc:
            ran = _time.monotonic() - t0
            whole = bound >= TOO_LONG_SHARE * TIMEOUT_S and ran >= TOO_LONG_SHARE * TIMEOUT_S
            # How far it got before the cut, in its own words (formfit.py
            # says each setting as it is kept, calibrate.py each market, both
            # flushed): the log then shows how long one takes on the box.
            text, said, what, stuck = _timed_out_text(exc), [], "", False
            if script == "formfit.py":
                said, what = [ln.strip() for ln in text.splitlines() if " scored — " in ln], "setting(s) scored"
                kept_after = _dial_kept(sport, round_of)
                stuck = kept_before is not None and (kept_after is None or kept_after <= kept_before)
            elif resumes:
                said, what = _fitted_lines(text), "market(s) fitted and saved"
                stuck = not said
            if said:
                lines.append(f"deep refit: {sport} {label} — {len(said)} {what} before "
                             f"the cut; the last: {said[-1]}")
                note(lines[-1])
            if resumes and whole and stuck:
                # Its whole time, and not one setting or market more kept (a
                # market's grid it had to start afresh counts as none): it did
                # not move. The round counts the stall (STALLS_TO_SET_ASIDE).
                lines.append(f"⚠️  {sport} {label}: ran the whole {bound / 60:.0f} min a fitter may "
                             f"have and kept no market it had not kept before — stalled")
                note(lines[-1])
                finished = False
                tell(label, ran, "stalled")
                continue
            if whole and not resumes:
                # The whole of a fitter's time, and still not done: no run
                # can finish it. Set aside for the round so the sport's
                # other fitters, and what waits on the sport, go ahead; the
                # store keeps its last fit, and the NBA's switch is not
                # thrown on a refit missing one.
                lines.append(f"⚠️  {sport} {label}: ran the whole {bound / 60:.0f} min a fitter "
                             f"may have and did not finish — too long for a run; set aside for this "
                             f"round, its last fit stands")
                note(lines[-1])
                clean = False
                bad.append(f"{label} set aside as too long")
                tell(label, ran, "too_long")
                continue
            lines.append(f"⚠️  {sport} {label}: still running after "
                         f"{bound:.0f}s — skipped")
            note(lines[-1])
            finished = False
            tell(label, _time.monotonic() - t0, "cut_short" if resumes and stuck else "cut_off")
            continue
        note(f"  {sport} {label}: done in {_time.monotonic() - t0:.0f}s")
        if r.returncode != 0:
            tail = ((r.stderr or r.stdout or "").strip().splitlines()
                    or ["no output"])[-1]
            lines.append(f"⚠️  {sport} {label} failed: {tail}")
            clean = False
            bad.append(f"{label} failed")
            tell(label, _time.monotonic() - t0, "failed")
            continue
        tell(label, _time.monotonic() - t0, "ok")
        done.add(label)
        if round_of and not waiting and label in SHAPES and "temperatures" in done - set(aside):
            # Fitted earlier in the round, on what this one has just changed: once more, when the rest have had theirs.
            done.discard("temperatures")
            order = [f for f in order if f[0] != "temperatures"] + [f for f in REFIT_ORDER if f[0] == "temperatures"]
        # A fit the sport's board has nothing for (formfit.NO_DIAL: the
        # basketball projection has no recency dial) says so, not "nothing
        # adopted" as if the record had been asked and said no.
        declined = [ln.split(": not fitted — ", 1)[1].strip() for ln in (r.stdout or "").splitlines()
                    if ": not fitted — " in ln]
        if declined:
            lines.append(f"deep refit: {sport} {label} — not fitted: {declined[0]}")
            continue
        # ADOPTIONS ONLY. These CLIs print a paragraph per market; a
        # nightly log that reprints all of it teaches you to skip the
        # nightly log. What matters is which markets MOVED.
        moved = [ln.strip() for ln in (r.stdout or "").splitlines()
                 if "the record moved" in ln or "adopted" in ln.lower()]
        # The markets fitted in an earlier run of the round, kept.
        kept = [ln for ln in (r.stdout or "").splitlines() if " kept — fitted " in ln]
        fitted_now = _fitted_lines(r.stdout or "")
        if kept:
            lines.append(f"deep refit: {sport} {label} — {len(kept)} market(s) fitted earlier "
                         f"this round, kept")
        if moved:
            lines.append(f"deep refit: {sport} {label} — {len(moved)} "
                         f"market(s) moved")
            for m in moved[:4]:
                lines.append(f"    {m}")
        elif script == "calibrate.py":
            # It stores what it measured for every market it walks: nothing here is adopted or refused.
            if fitted_now or not kept:
                lines.append(f"deep refit: {sport} {label} — {len(fitted_now)} market(s) fitted and saved")
        elif fitted_now or not kept:
            lines.append(f"deep refit: {sport} {label} — nothing adopted "
                         f"(the record did not beat the default)")
    if env is not None and finished and clean:
        for name in held:
            if name != "spread" and name in waiting:
                # Only a run that fitted the count markets' calibration itself, on the narrow curve, throws the
                # count switch: not one whose calibration was fitted earlier in the round (maybe on the wide
                # curve, before a deploy), nor one whose store does not show each of them fitted today.
                from .nba.prob import COUNT_SPREAD
                unfit = _not_fitted_narrow(sport, COUNT_SPREAD.get(sport, {}))
                if "temperatures" in skip or unfit:
                    why = ("its calibration was fitted earlier this round" if "temperatures" in skip
                           else "no calibration fitted today on the narrower curve for " + ", ".join(unfit))
                    lines.append(f"deep refit: {sport} {name} switch waits — {why}")
                    _count_waits(switches, name, why)
                    continue
            thrown = switches.apply_target(name)
            if thrown:
                lines.append(thrown)
    elif env is not None:
        # A COUNT SWITCH THAT WAITS SAYS WHY, WHERE IT CAN BE READ (14 December 2026). The count curves were measured
        # on 1 December and both leagues' switches were still off two weeks later: the leagues' refits had finished
        # (the NBA on the 11th, college on the 10th) and the heartbeat could not say why neither threw its switch.
        # The refit's own log is written over every night, and a run that was cut off or not clean said nothing of
        # the switch at all. Each wait is now kept beside the switch (switches.note_wait) and shown on the heartbeat.
        for name in held:
            if name == "spread" or name not in waiting:
                continue
            why = ("the refit was cut off before its fitters were done; the next run resumes it" if not finished
                   else "not a clean refit: " + ("; ".join(bad) if bad else
                                                 "a fitter failed or was set aside earlier in this round"))
            lines.append(f"deep refit: {sport} {name} switch waits — {why}")
            _count_waits(switches, name, why)
    return lines, finished


def _fitted_lines(text: str) -> list:
    """A fitter's own line for each market it fitted, out of what it printed."""
    return [ln.strip() for ln in text.splitlines() if " settled " in ln and "Brier" in ln]


def _count_waits(switches, name: str, why: str) -> None:
    """Keep why a count switch was left where it was (`switches.note_wait`), only while it is not where its verdict
    asks: a switch already thrown, or one the box's setting decides, has nothing to wait for."""
    want = switches.target(name)
    if want is None or switches.is_on(name) == want:
        return
    try:
        switches.note_wait(name, why)
    except OSError:
        pass                                       # a note never stops a refit


def _not_fitted_narrow(sport: str, markets: dict) -> list:
    """The markets of ``sport`` whose stored calibration (engine/calibrate's store, the one the board reads) was not
    fitted today on the narrower count curve (its ``count_share``, stamped by calibrate.py) -- what keeps a count switch
    from following a refit that did not really refit them on it (step AKN)."""
    import json
    from . import calibrate as cal
    try:
        with open(cal.DEFAULT_PATH, encoding="utf-8") as fh:
            stored = json.load(fh)
    except (OSError, ValueError):
        stored = {}
    if not isinstance(stored, dict):
        stored = {}
    today = _dt.date.today().isoformat()

    def fitted(m):
        e = stored.get(f"{sport}:{m}") or {}
        try:
            return str(e.get("fitted_at") or "") == today and abs(float(e.get("count_share") or 0) - markets[m]) < 1e-9
        except (TypeError, ValueError):
            return False
    return [m for m in markets if not fitted(m)]


#: The stores `count_store` read, by path: ``{path: ((path, mtime, size), data)}``. The heartbeat asks every cycle;
#: the stores change once a week.
_STORE_SEEN: dict = {}


def _json_by_mtime(path) -> dict:
    """A JSON object off disk, read again only when the file changes; {} when it is missing or unreadable."""
    p = str(path)
    try:
        st = os.stat(p)
    except OSError:
        return {}
    key = (p, st.st_mtime_ns, st.st_size)
    hit = _STORE_SEEN.get(p)
    if hit and hit[0] == key:
        return hit[1]
    try:
        with open(p, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        data = {}
    data = data if isinstance(data, dict) else {}
    _STORE_SEEN[p] = (key, data)
    return data


#: THE TEMPERATURE STEP'S OWN DATES, LEAGUE BY LEAGUE (14 December 2026). The NBA's threes went missing from its
#: board with the clamp killing 97 of 114 quoted both ways, and the calibration under them was the one fitted on 17
#: October: the league's refit had finished round after round while its temperature step wrote none of its eleven
#: markets. Nothing said so. The bug scan's fit ages read each store's file date (bugscan.stale_fits), and this store
#: is shared, rewritten every week by college's fit and the NFL's. Each league's own entries carry their day.
def temperature_ages(cal_path=None) -> dict:
    """``{sport: {"markets": n, "newest": day, "oldest": day, "undated": k, "by_market": {market: day}}}``: the days
    each league's calibrations were fitted by calibrate.py (basis "history", or none on an entry from before the
    field), the alternate rungs' keys left out; a day is None when no entry of the league carries one. {} when the
    store will not read.

    WHICH MARKET, NOT JUST THAT ONE IS OLD (2026-12-21). The live check warned that college basketball was refitted
    on 18 December with the oldest of its five markets still the fit of 29 November, and nothing said which of the
    five. The owner cannot act on that and nor can the next chat: `cbb_count` covers four markets (ast, fg3m, pts,
    pra) and the heartbeat showed all four on the narrow curve with an empty ``off_curve``, so the stale one is the
    fifth, which no per-market refit touches. ``by_market`` names it. An undated entry is carried as None, so a
    market the store has but never stamped is visible too."""
    from . import calibrate as cal
    stored = _json_by_mtime(cal_path or cal.DEFAULT_PATH)
    got: dict = {}
    for key, e in stored.items():
        if not isinstance(key, str) or ":" not in key or cal.LADDER in key or not isinstance(e, dict):
            continue
        if str(e.get("basis") or cal.BASIS_HISTORY) != cal.BASIS_HISTORY:
            continue
        sp, market = key.split(":", 1)
        mine = got.setdefault(sp, {"days": [], "undated": 0, "by_market": {}})
        day = str(e.get("fitted_at") or "")[:10]
        try:
            _dt.date.fromisoformat(day)
        except ValueError:
            mine["undated"] += 1
            mine["by_market"][market] = None
            continue
        mine["days"].append(day)
        mine["by_market"][market] = day
    return {sp: {"markets": len(v["days"]) + v["undated"], "newest": max(v["days"]) if v["days"] else None,
                 "oldest": min(v["days"]) if v["days"] else None, "undated": v["undated"],
                 "by_market": dict(sorted(v["by_market"].items()))}
            for sp, v in sorted(got.items())}


def count_store(sport: str, state_path=None, cal_path=None) -> dict:
    """What the box keeps that says why a league's count switch is where it is (step AKN), for the heartbeat: the day
    the league's weekly refit last finished (``refit_done``, the round's record), each day its count markets' stored
    calibration was fitted (``fitted``; null for a market never fitted), and the count markets whose stored
    calibration was not fitted on the narrower curve (``off_curve``: no stamp, or another share). A switch follows only
    the refit that fitted every count market on the narrow curve the day it finished the league, clean
    (`_refit_sport`), so these three say which of its waits held it. Read-only; {} for a league with no count curve."""
    from .nba.prob import COUNT_SPREAD
    from . import calibrate as cal
    markets = COUNT_SPREAD.get(sport) or {}
    if not markets:
        return {}
    st = _json_by_mtime(state_path or STATE_PATH)
    stored = _json_by_mtime(cal_path or cal.DEFAULT_PATH)
    piece = (st.get("pieces") or {}).get(sport) or {}
    fitted, off = set(), []
    for m, k in markets.items():
        e = stored.get(f"{sport}:{m}") or {}
        e = e if isinstance(e, dict) else {}
        fitted.add(str(e.get("fitted_at") or "")[:10] or None)
        try:
            narrow = abs(float(e.get("count_share") or 0.0) - float(k)) < 1e-9
        except (TypeError, ValueError):
            narrow = False
        if not narrow:
            off.append(m)
    return {"refit_done": str((piece if isinstance(piece, dict) else {}).get("done") or "")[:10] or None,
            "fitted": sorted(fitted, key=lambda d: d or ""), "off_curve": off}


def refit_nfl_props(db: str = "data/history.db") -> list[str]:
    """The yardage and reception markets, against REAL book lines.

    `calibrate.py` fits these through `engine.logwalk`, which prices
    every game against a trailing-average proxy. The correction it learns
    is about that proxy and is applied live against a book — and on
    2026-08-28 two of the four markets had been fitted into corrections
    that could never output more than 0.470, so rushing and receiving
    yards could only ever be bet UNDER, for any player, in any game.

    `engine.propcal` refits them on the book-priced subset of the
    walk-forward, and refuses a market that has too little of it rather
    than accepting one fitted against the wrong opponent.
    """
    try:
        from . import db as _db
        from . import propcal
        path = db if os.path.isabs(db) else os.path.join(ROOT, db)
        if not os.path.isfile(path):
            return []
        conn = _db.connect(path)
        try:
            out = propcal.fit(conn, log=lambda *a: None)
        finally:
            conn.close()
    except Exception as exc:                              # noqa: BLE001
        return [f"⚠️  nfl prop calibration skipped: {exc}"]
    return propcal.report_lines(out)


def refit_td_scale(db: str = "data/history.db") -> list[str]:
    """engine/tdscale: how hard a scorer's chance follows his team's
    expected points, per position, adopted only on held-out seasons —
    the NFL on its replay, college on its own."""
    try:
        import sqlite3
        from .tdscale import refit
        path = db if os.path.isabs(db) else os.path.join(ROOT, db)
        if not os.path.isfile(path):
            return []
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        out = []
        try:
            for sport in ("nfl", "cfb"):
                try:
                    out += [f"deep refit:{line}" for line in refit(conn, sport=sport)]
                except Exception as exc:                  # noqa: BLE001
                    out.append(f"⚠️  {sport} touchdown team-total fit skipped: {exc}")
            return out
        finally:
            conn.close()
    except Exception as exc:                              # noqa: BLE001
        return [f"⚠️  touchdown team-total fit skipped: {exc}"]


def refit_touchdowns(db: str = "data/history.db") -> list[str]:
    """The touchdown market, which no other fitter can reach.

    `calibrate.SPORT_MARKETS["nfl"]` lists the yardage and reception
    props; `anytime_td` is absent because `fit_market` walks over/under
    props and a touchdown has no LINE to compare a projection against.
    So the market that drives every longshot on the board carried a
    neutral correction from the day it shipped, while
    `longshots.calibrated_prob` faithfully applied it to every pick.

    `engine.tdbacktest` replays the model forward and produces the
    (claimed, scored) pairs `calibrate.fit` wants, which is the front
    door after all.
    """
    try:
        import sqlite3
        from .tdbacktest import fit_calibration, MIN_FIT_PAIRS
        path = db if os.path.isabs(db) else os.path.join(ROOT, db)
        if not os.path.isfile(path):
            return []
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        try:
            fit, report = fit_calibration(conn)
        finally:
            conn.close()
    except Exception as exc:                              # noqa: BLE001
        return [f"⚠️  touchdown calibration skipped: {exc}"]
    if fit is None:
        return [f"deep refit: touchdowns — {report.n:,} graded player-weeks, "
                f"needs {MIN_FIT_PAIRS:,}"]
    return [f"deep refit: touchdowns refit on {report.n:,} player-weeks — "
            f"T={fit.temperature} bias={fit.intercept:+.2f}, Brier "
            f"{fit.brier_before:.4f} → {fit.brier_after:.4f}"]


def refit_cfb_touchdowns(db: str = "data/history.db") -> list[str]:
    """The college touchdown market, for the same reason the NFL's is here.

    `calibrate.SPORT_MARKETS` leaves CFB out entirely and `fit_market`
    could not fit a touchdown anyway — there is no line to compare a
    projection against. So `correction_for("cfb", "anytime_td")` returned
    the neutral (1.0, 0.0) from the day the college longshot board
    shipped, while `longshots.calibrated_prob` faithfully applied it.

    `engine.cfbtdfit` replays the model's role chain over every ingested
    college season and produces the (claimed, scored) pairs
    `calibrate.fit` wants. It is a prior, not the final word — the
    journal fitter replaces this key once 200 college touchdown picks
    have settled — and it is a prior the measurement says the board
    needs: conservative by five points in the band the longshots live
    in.
    """
    try:
        import sqlite3
        from .cfbtdfit import fit_calibration, MIN_FIT_PAIRS
        path = db if os.path.isabs(db) else os.path.join(ROOT, db)
        if not os.path.isfile(path):
            return []
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        try:
            fit, report = fit_calibration(conn)
        finally:
            conn.close()
    except Exception as exc:                              # noqa: BLE001
        return [f"⚠️  cfb touchdown calibration skipped: {exc}"]
    if fit is None:
        return [f"deep refit: cfb touchdowns — {report.n:,} graded "
                f"player-games, needs {MIN_FIT_PAIRS:,}"]
    return [f"deep refit: cfb touchdowns refit on {report.n:,} "
            f"player-games — T={fit.temperature} bias={fit.intercept:+.2f}, "
            f"Brier {fit.brier_before:.4f} → {fit.brier_after:.4f}"]


def refit_yardage_mixture(db: str = "data/history.db") -> list[str]:
    """Refit the zero-inflated mixture the LIKELIHOOD board displays.

    Not the betting path — that still asks `statmath.prob_over`, because
    against real closes the mixture makes no money the normal was not
    already making. This is the number the Most Likely page quotes, and
    there it is measurably closer to what lands: it halves the miss in
    both markets big enough to score.

    It matters most where the calibration store cannot help at all.
    `calibrate.correction_for` discards a boundary fit rather than
    applying it, so rush_yds and rec_yds — whose fitted temperatures both
    ran to the grid cap — were displayed with NO correction whatsoever.
    """
    try:
        import sqlite3
        from .yardagefit import save_fits
        path = db if os.path.isabs(db) else os.path.join(ROOT, db)
        if not os.path.isfile(path):
            return []
        conn = sqlite3.connect(path)
        try:
            wrote = save_fits(conn)
        finally:
            conn.close()
    except Exception as exc:                              # noqa: BLE001
        return [f"⚠️  yardage mixture skipped: {exc}"]
    if not wrote:
        return ["deep refit: yardage mixture — not enough logged rows yet"]
    bits = ", ".join(f"{m} sigma {g['sigma']:.2f}"
                     for m, g in sorted(wrote.items()))
    return [f"deep refit: yardage mixture for the likelihood board — {bits}"]


def refit_all(db: str = "data/history.db") -> list[str]:
    """Every sport with the history for it. Returns log lines."""
    sports = sports_with_history(db)
    if not sports:
        return ["deep refit: no sport has enough ingested logs yet"]
    lines = []
    for sport in sports:
        lines.extend(refit_sport(sport, db))
    # Outside the per-sport loop: both touchdown fits are driven by their
    # own replays rather than by the three CLIs above, because a
    # touchdown has no line for `calibrate.fit_market` to walk.
    lines.extend(refit_yardage_mixture(db))
    # The team-total exponent FIRST (engine/tdscale), so the temperature
    # below is always fitted on top of it.
    lines.extend(refit_td_scale(db))
    lines.extend(refit_touchdowns(db))
    lines.extend(refit_cfb_touchdowns(db))
    # AFTER the three CLIs above, deliberately. `calibrate.py` fits these
    # same markets against a trailing-average proxy; this refits them
    # against real book lines and must therefore be the last word, not
    # the first. It refuses a market with too little book-priced history
    # rather than leaving the proxy fit in place unremarked.
    lines.extend(refit_nfl_props(db))
    # The conviction ladder, re-measured against the ingested seasons.
    # Weekly and not nightly on purpose: it replays every prop week by
    # week and a season is minutes, not seconds.
    try:
        from .ladder import refresh as _ladder_refresh
        lines.extend(_ladder_refresh())
    except Exception as exc:                              # noqa: BLE001
        lines.append(f"⚠️  grade ladder skipped: {exc}")
    return lines


# --- THE WEEKLY JOB FINISHES IN PIECES (2026-11-03) ------------------------
#
# `refit_all` walked every sport and then the extras in one child, and the
# chores' reaper kills a weekly child past the hour
# (maintenance.WEEKLY_JOB_TIMEOUT_S, since 2026-09-02). College goes first
# and finished; MLB's fits ran into the hour and the child died there, every
# Wednesday, so the NFL (fourth), the WNBA, the touchdown fits, the NFL
# props' refit against book lines and the conviction ladder stopped running.
# On 3 November the Record page's own dates said so: the NFL's recency dial
# last fitted 25 August and its player memory 29 August, MLB's dial
# 1 September, college's memory 28 October. A cut-off child also printed
# nothing, because `refit_all` returns its lines at the end. And the journal
# fitter fits a market's FIRST temperature only, leaving refits to this job
# (journalfit's docstring), so the NFL's temperatures had stopped moving too.
#
# So the weekly job is a ROUND of pieces (each sport's three fitters, and
# each extra), begun every Wednesday and continued day by day until every
# piece in it has run, each run stopping itself inside a budget under the
# reaper's hour. A piece is marked attempted before it starts and done when
# it finishes; the order is stalest first, so a piece that was cut off goes
# to the back of the line instead of starving the rest. A sport whose
# history has not grown since its last full fit is left out of the round:
# refitting it would measure the same rows again (MLB and the WNBA out of
# season). Every piece says when it starts and ends, flushed, so the
# reaper's last line names where the time went.

#: The round's state, beside the chores' own (maintenance.STATE_PATH).
STATE_PATH = os.path.join(ROOT, "data", "cache", "deepfit_state.json")

#: How long one run may work: under maintenance.WEEKLY_JOB_TIMEOUT_S (an
#: hour), with room for the last piece to write its stores.
DEEP_BUDGET_S = 50 * 60

#: A piece is not started with less than this left, or less than a fifth
#: over its own last running time, unless it is the first piece of a run.
MIN_PIECE_LEFT_S = 5 * 60

#: THE NBA'S OWN CHECKS (2026-11-04; Ethan: "I don't want to have to
#: specifically ask you for certain tools ... I want you to just do it").
#: Three changes the NBA lab measured waited on a command typed on the box
#: (runbook JY and JZ). Each is a piece of the round now, run before the
#: NBA's fitters so its calibration is fitted on the board as it will price:
#: the rotation's three rules (on or off by the box's own seasons), the
#: minutes a fresh absence opens (its held-out verdict saved, which the board
#: reads only when it holds), and the spread that follows the projection
#: (its verdict filed; the NBA's refit then fits on it and only then throws
#: the switch — engine/nba/switches). A fourth joined the same day: the
#: rates read past his last twenty games, on or off by the box's own
#: seasons (`nbarates.py`). Each script and its arguments.
NBA_CHECKS = {"nba_rules": ("nbarules.py", ("--save",)),
              "nba_vacancy": ("nbavacancy.py", ("nba", "--heldout", "--save")),
              # The rates read past his last twenty games (engine/nba/rates,
              # 2026-11-04): on or off by the box's own seasons, as the rules.
              "nba_rates": ("nbarates.py", ("--save",)),
              "nba_spread": ("nbalabcheck.py", ("--part", "spread", "--save-verdict"))}
#: A CHECK WHOSE MEASURING CODE CHANGED IS OWED AGAIN (2026-11-14). Each
#: check's version is written beside its done date (`run`); a round whose
#: NBA fitters are still owed runs a check again before them when its
#: version here is newer than the one it last ran (`_late_checks`), so a
#: fixed check is not left standing on its old verdict for a week, and the
#: NBA's calibration is fitted on the board the fixed check leaves. 2: the
#: rotation's rules and the rates read judge only FINISHED seasons
#: (nbarules, nbarates) — three and a half weeks of the season in progress
#: crossed the rules' floor on 2026-11-14 and switched them off.
NBA_CHECK_VERSION = {"nba_rules": 2, "nba_rates": 2}


def _check_stale(piece: str, pieces: dict) -> bool:
    """Did this check last run an older version of its code than this one?"""
    if piece not in NBA_CHECK_VERSION:
        return False
    try:
        ran = int((pieces.get(piece) or {}).get("v") or 1)
    except (TypeError, ValueError):
        ran = 1
    return ran < NBA_CHECK_VERSION[piece]


#: The time a check is given before its own first run has said how long it
#: takes: the spread's replay reads every stored NBA game four times over and
#: prices a ladder twice (the lab's two seasons took seven minutes on a fast
#: machine; the box is one niced vCPU beside the boards).
NBA_CHECK_GUESS_S = {"nba_rules": 10 * 60, "nba_vacancy": 35 * 60, "nba_rates": 10 * 60,
                     "nba_spread": 45 * 60}
# The box's own times, 5 November: the rotation's rules 30 minutes (1,823 s)
# and the rates 11; the teammate-out minutes replay the same games as the
# rules and were started on the old ten-minute guess with half an hour left,
# so they were cut off and owed again every run. Their guess is the rules'
# time now, and the spread's (the heaviest: four replays) a whole run.

#: THE COUNT CURVES, FITTED A MARKET AT A TIME (14 December 2026). The owner: "we also don't have player 3 points
#: made on the game report either so fix that". On the NBA board of 14 December the books quoted 114 players' threes
#: on both sides and 15 reached Most Likely: all 187 of the board's skips were "model and market disagree" (past 12
#: points apart), the threes priced on the count curve at the league's fitted game-to-game spread (1.07 of a man's
#: average), which step AKN measured (1 December) to read threes 0.85% to 1.31% of the Brier score worse around our
#: own number than half that width, every season. The narrower curve waits on a calibration fitted on it, and the
#: NBA's own refit, whose temperatures fit every market in one child behind its dial and its player memory, finished
#: on 11 December without one (every count market's calibration still dated 17 October) and waits behind the NFL's
#: on the box's one CPU. This piece fits the count markets' calibration on the narrow curve a market at a time, a
#: child each (calibrate.py --market, which merges into the store), in the order below, threes first. A market
#: whose stored calibration already carries the narrow stamp is passed; a market fitted stays fitted when a run ends
#: part-way, and the next run picks up the rest. The first market it fits throws the league's count switch: the
#: board prices each market on the narrow curve only where its own loaded calibration carries the stamp
#: (engine/nba/prob.count_share), so every other market prices as it did until its own is fitted.
#:
#: COLLEGE'S THE SAME WAY, ASSISTS FIRST (15 December 2026). The owner: "we wanna make sure the game reports and
#: parlays and sgpx are elite and winning". College basketball's count switch never went on: every college market's
#: calibration was still dated 29 November on 15 December (the heartbeat's temperatures), the refit of 10 December
#: wrote none, and its assists, threes, points and PRA sat off the narrow curve (count_store's off_curve), so the
#: switch waited on a whole college refit that has not written a calibration since. On the record of 15 December
#: college assists were the report tickets' best legs and the ones we under-said most: 42 of 49 hit on the three- and
#: two-leg tickets (86%) against about 59% said, and 8 of 8 on SGPX. They go first; threes, the legs we over-said
#: (17 of 36 against 61%), next.
COUNT_FITS = {"nba_count": ("nba", ("fg3m", "reb", "ast", "stl", "blk", "reb_ast", "tov",
                                     "pra", "pts_reb", "pts_ast", "pts")),
              "cbb_count": ("cbb", ("ast", "fg3m", "pts", "pra"))}
#: The most one market's child may run: a fitter's own bound (TIMEOUT_S), so a market that cannot finish in it cannot
#: finish in any run and is set aside for the round; a run's own time left bounds it first.
#:
#: NOT A SHARE OF OCTOBER'S 17 MINUTES (14 December 2026). The NBA's whole temperature fit took 17 minutes on the box
#: in October. From 4 November its walk also prices four alternate rungs a game and reads shot volume for points and
#: threes, and the history kept growing: about an hour now by the walk's own cost (timed here per market on a
#: synthetic history, linear in player-games), so the one child outran its 45 minutes and was set aside, its October
#: fit standing. A market is about a ninth of that, threes and points a little more, so 20 minutes would be a margin
#: of three on a box this loaded, and a market set aside waits a week. Threes go first, so the first market of a run
#: may take the run.
COUNT_FIT_TIMEOUT_S = TIMEOUT_S
#: The piece's time before a run of it has said (`run_round`'s need of a piece).
COUNT_FIT_GUESS_S = 10 * 60
#: The markets each piece tried this round and could not fit (calibrate.py wrote no narrow stamp, or one market ran
#: the whole of its time): tried once a round, not every run.
COUNT_FIT_STATE = os.path.join(ROOT, "data", "cache", "countfit_state.json")

#: TOO LONG FOR A RUN (2026-11-06). A piece or a fitter that was given this
#: share of the most a run can give and still did not finish cannot finish
#: in any run: it is set aside for the round, its last result stands, and
#: what waited on it goes ahead. Until then one stuck NBA check kept the
#: NBA's own fitters waiting all week (their alternate-line correction was
#: still dated 17 October on 6 November).
TOO_LONG_SHARE = 0.9

#: Fitters that keep what they fitted when they are cut off (the recency
#: dial writes each market as it goes, ``--resume-after``): one cut off by
#: its whole time has still moved, so it is tried again. The others start
#: over each time and are the ones a run can be too short for.
#:
#: THE TEMPERATURES TOO (29 December 2026). calibrate.py wrote a league's
#: markets once, after the last, so the NBA's eleven and college
#: basketball's five, which take longer than a fitter may have, were set
#: aside every round with nothing kept. The pieces that fit one market at a
#: time (COUNT_FITS) take only the markets still off the narrow curve: once
#: each was on it (20 December) nothing refitted any of them again. Now each
#: market is written as it is fitted, the oldest first, and the round's next
#: run fits the ones it has not reached. Not while a switch waits on this
#: refit: `_refit_sport`.
RESUMES = ("recency dial", "temperatures")

#: A RESUMING FITTER THAT KEEPS NOTHING HAS STALLED (2026-11-06). The dial is
#: tried again after a cut on the belief that a cut-off run "has still
#: moved": it writes each market as it finishes. That is checked now. A run
#: that gave the dial its whole time and left no more of the sport's markets
#: kept this round than it found (`_dial_kept`) is a stall; the round's
#: second stall sets the dial aside like a fitter no run can finish (its last
#: fit stands), so one market that outgrows a run cannot keep the sport's
#: other two fitters, and with them the round, waiting for ever. One stall
#: alone is a busy night and is tried again. The temperatures the same way:
#: a whole run in which calibrate.py finished no market is a stall.
#: Each fitter has its own count (29 December 2026): with one between them, a
#: league whose dial and temperatures both stall takes them in turn (the one
#: cut off last goes last), each started the other's count over, and the
#: round, and every other league with it, waited on that league for ever.
STALLS_TO_SET_ASIDE = 2


def _stalls(entry: dict, start: str) -> dict:
    """``{fitter: [its stalls in a row, the last one's day]}`` in the round of ``start``."""
    s = entry.get("stalled") or {}
    if s.get("round") != start:
        return {}
    if "runs" not in s:                                        # one count for them all, before 29 December 2026
        return {s["fitter"]: [int(s.get("n") or 0), s.get("on")]} if s.get("fitter") else {}
    return {k: list(v) for k, v in s["runs"].items()}


#: The fitters whose answer changes the raw chances the temperatures correct (calibrate._shaped_by).
SHAPES = ("recency dial", "player memory")

#: AN UNFINISHED ROUND CARRIES OVER (2026-11-06). Each Wednesday began a new
#: round whatever the last one still owed, and with it went the dial's kept
#: markets (`formfit.py --resume-after` the round's first day) and each
#: sport's fitters done. The round of 4 November still owed nine pieces after
#: three runs; with one run a night, stalest first, the NFL's turn came about
#: once a week, so a sport whose three fitters need two of its turns could
#: never finish. Now a round runs to its end before the next begins (the run
#: after it ends). Past this many days a new round begins anyway, so nothing
#: owed for ever can hold every other fit back.
ROUND_CARRY_MAX_DAYS = 21


def _carries(start: str, today: _dt.date) -> bool:
    """Does the round begun ``start`` carry on past its own week (it owes
    pieces)? Not once it is older than ROUND_CARRY_MAX_DAYS, nor when its
    date will not read."""
    try:
        return (today - _dt.date.fromisoformat(str(start)[:10])).days <= ROUND_CARRY_MAX_DAYS
    except ValueError:
        return False


def _timed_out_text(exc) -> str:
    """What a fitter the refit cut off had printed, as text (``run`` hands it
    back as bytes whatever ``text`` was asked)."""
    out = getattr(exc, "stdout", None) or getattr(exc, "output", None) or ""
    return out.decode("utf-8", "replace") if isinstance(out, (bytes, bytearray)) else str(out)


def _dial_kept(sport: str, round_of: str | None, path=None) -> int | None:
    """How far ``sport``'s recency dial has got this round, in settings
    scored: each market the store holds fitted on or after ``round_of``
    (what `formfit.py --resume-after` keeps) counts its whole grid, and a
    market part-way the settings it has kept (`formfit.GridCheckpoint`,
    2026-11-06: one NFL market alone outgrew a run, so a run that scored
    settings without finishing a market has still moved). None when there
    is no round or the store cannot be read."""
    if not round_of:
        return None
    try:
        from . import formfit as ff
        stored = ff._load(ff.DEFAULT_PATH if path is None else path)
        part = ff.partial_counts(sport)
    except Exception:                                     # noqa: BLE001
        return None
    done = {str(k).partition(":")[2] for k, v in (stored or {}).items()
            if str(k).partition(":")[0] == sport and isinstance(v, dict)
            and str(v.get("fitted") or "") >= round_of}
    return len(ff.GRID) * len(done) + sum(n for m, n in part.items() if m not in done)


def dial_progress(sport: str, round_of: str | None, path=None, partial_path=None) -> dict:
    """``{market: "fitted 2026-11-09" | "12 of 21 scored" | "owed"}``: where
    each of ``sport``'s recency-dial markets stands in the round begun
    ``round_of`` — fitted this round (the store's date), part-way (the
    settings its checkpoint kept), or not begun. Empty for a sport with no
    dial (basketball) or no round; a store or checkpoint that will not read
    has kept nothing, so its markets read "owed". The public
    heartbeat carries it, so a night's progress inside the NFL's dial can be
    read without the box (2026-11-08: the round's one line said only "cut
    off after 8 min")."""
    if not round_of:
        return {}
    try:
        from formfit import NO_DIAL, SPORT_MARKETS          # noqa: PLC0415
    except Exception:                                       # noqa: BLE001
        sys.path.insert(0, ROOT)
        from formfit import NO_DIAL, SPORT_MARKETS          # noqa: PLC0415
    if sport in NO_DIAL or sport not in SPORT_MARKETS:
        return {}
    try:
        from . import formfit as ff
        stored = ff._load(ff.DEFAULT_PATH if path is None else path) or {}
        part = ff.partial_counts(sport, partial_path)
    except Exception:                                       # noqa: BLE001
        return {}
    out = {}
    for market in SPORT_MARKETS[sport]:
        v = stored.get(f"{sport}:{market}")
        fitted = str(v.get("fitted") or "") if isinstance(v, dict) else ""
        if fitted >= round_of:
            out[market] = f"fitted {fitted[:10]}"
        elif part.get(market):
            out[market] = f"{part[market]} of {len(ff.GRID)} scored"
        else:
            out[market] = "owed"
    return out

#: Every piece, in the order a round takes them when they are equally
#: stale: the sports first (football leads in the autumn; the NBA's checks
#: right before its fitters), then the extras in the order refit_all always
#: ran them.
PIECE_ORDER = ("nfl", "cfb", *NBA_CHECKS, "nba_count", "nba", "cbb_count", "cbb", "mlb", "wnba",
               "yardage_mixture", "td_scale", "touchdowns", "cfb_touchdowns",
               "nfl_props", "ladder")

#: A piece waits while a piece it builds on is still owed this round: the
#: touchdown temperatures sit on the team-total exponent, the NFL props'
#: book-line fit must be the last word over the NFL's own temperatures, and
#: the NBA's fitters fit on what the NBA's checks decided.
PREREQS = {"touchdowns": ("td_scale",), "cfb_touchdowns": ("td_scale",),
           "nfl_props": ("nfl",), "nba": tuple(NBA_CHECKS), "nba_count": tuple(NBA_CHECKS)}


def _ladder(db: str = "data/history.db") -> list[str]:
    """The conviction ladder, as refit_all runs it."""
    try:
        from .ladder import refresh as _ladder_refresh
        return list(_ladder_refresh())
    except Exception as exc:                              # noqa: BLE001
        return [f"⚠️  grade ladder skipped: {exc}"]


#: The pieces that are not a sport, each taking the history path.
EXTRAS = {"yardage_mixture": refit_yardage_mixture, "td_scale": refit_td_scale,
          "touchdowns": refit_touchdowns, "cfb_touchdowns": refit_cfb_touchdowns,
          "nfl_props": refit_nfl_props, "ladder": _ladder}

#: THE LEAGUES AT REST SIT THE ROUND OUT (2026-11-07). A round reaches about
#: one piece a night on the box's one CPU, and on 7 November MLB and the WNBA,
#: their seasons over, held two of its seven places while the NFL, first on
#: every board, still carried its 25 August fit. A league at rest
#: (`oddsplan.resting`: out of season, and its next season more than
#: RESTING_LEAD_DAYS away) is left out of new rounds and taken out of the one
#: under way; its last fit stands until it comes back, three weeks before its
#: season, to be fitted on everything its last season played. A piece rests
#: when every league it serves rests: the NBA's checks with the NBA, each
#: football extra with its football; the ladder serves every sport and never
#: rests.
EXTRA_SPORTS = {"yardage_mixture": ("nfl", "cfb"), "td_scale": ("nfl", "cfb"),
                "touchdowns": ("nfl",), "cfb_touchdowns": ("cfb",), "nfl_props": ("nfl",)}


def _piece_sports(piece: str) -> tuple:
    """The leagues a piece of the round serves (none: it never rests)."""
    if piece in NBA_CHECKS:
        return ("nba",)
    if piece in COUNT_FITS:
        return (COUNT_FITS[piece][0],)
    if piece in EXTRA_SPORTS:
        return EXTRA_SPORTS[piece]
    if piece in EXTRAS:
        return ()
    return (piece,)


def resting_pieces(pieces, today: _dt.date) -> list[str]:
    """Which of ``pieces`` rest on ``today``: every league each serves is at
    rest (`oddsplan.resting`). Never raises; a calendar that cannot be read
    rests nothing."""
    try:
        from .oddsplan import resting
        out = []
        for p in pieces:
            sports = _piece_sports(p)
            if sports and all(resting(sp, today) for sp in sports):
                out.append(p)
        return out
    except Exception:                                      # noqa: BLE001
        return []


def _read_state(path) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            st = json.load(fh)
    except (OSError, ValueError):
        return {}
    return st if isinstance(st, dict) else {}


def _write_state(path, st: dict) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(st, fh, indent=1, sort_keys=True)
    os.replace(tmp, path)


def round_start(today: _dt.date) -> _dt.date:
    """The Wednesday a round belongs to: today's, or the last one."""
    return today - _dt.timedelta(days=(today.weekday() - 2) % 7)


def due(path, today: _dt.date) -> bool:
    """Should the chores start the job on a day that is not Wednesday?
    When this week's round still has pieces left, or this week's round never
    began (a Wednesday the box was down). With no state at all it waits for
    a Wednesday, as the first round always has."""
    st = _read_state(path)
    if not st:
        return False
    left = list(st.get("left") or [])
    if left:
        # Pieces at rest are not owed: a round left holding only those has
        # nothing to start for, and the next run drops them anyway.
        rest = set(resting_pieces(left, today))
        if any(p not in rest for p in left):
            return True
    return str(st.get("round") or "") < round_start(today).isoformat()


#: A ROUND THIS FAR BEHIND GETS A SECOND RUN IN THE DAY (8 December 2026). The round of 2 December still owed the
#: NFL, college football, the NBA, college basketball and the NFL's props on the 8th: one fifty-minute run a night on
#: a one-processor box at load 3, and college basketball's fitters alone outran a night's run, so every sport waited
#: behind it, and the owner's desk calls a sport late at fifteen days (ownerdesk.DEEP_LATE_D). Past this many days a
#: round still owing a piece that is not at rest is given a second run in the day (maintenance.maybe_deep_catchup),
#: niced like the first; the stalest-first order hands it the next piece, not the one the night's run had.
CATCHUP_AFTER_DAYS = 4


def behind(path, today: _dt.date) -> bool:
    """Is the round CATCHUP_AFTER_DAYS or more old and still owing a piece not at rest? Its reads never raise (a
    state that will not read is no round, a calendar that will not read rests nothing); a round whose date will not
    read is not this rule's to start."""
    st = _read_state(path)
    left = [p for p in (st.get("left") or []) if isinstance(p, str)] if isinstance(st.get("left"), list) else []
    if not left:
        return False
    rest = set(resting_pieces(left, today))
    if all(p in rest for p in left):
        return False
    try:
        start = _dt.date.fromisoformat(str(st.get("round") or "")[:10])
    except ValueError:
        return False
    return (today - start).days >= CATCHUP_AFTER_DAYS


def round_pieces(state: dict, rows: dict, today: _dt.date | None = None) -> list[str]:
    """What a new round owes: every sport with history whose rows have grown
    since its last full fit, and every extra (they read the same history).

    The sports are whatever `_row_counts` found — formfit's own table, the
    one list (tests/test_cfb_calibration.py) — in PIECE_ORDER where it names
    them and after them where it does not, so a sport added to the fitters'
    table joins the round without a second list to remember."""
    done = state.get("pieces") or {}
    rank = {p: i for i, p in enumerate(PIECE_ORDER)}
    out = []
    for sp in sorted(rows, key=lambda s: (rank.get(s, len(PIECE_ORDER)), s)):
        last = done.get(sp) or {}
        if last.get("done") and last.get("rows") == rows[sp]:
            continue
        out.append(sp)
    if "nba" in out:
        # The NBA's checks come with its fitters, right before them.
        i = out.index("nba")
        out[i:i] = list(NBA_CHECKS)
    for piece, (league, _markets) in COUNT_FITS.items():
        # A league with history whose count markets are off the narrow curve: before its own fitters when it owes
        # them, else at the end of the sports (`COUNT_FITS`).
        if league in rows and _count_owed(league):
            at = out.index(league) if league in out else len(out)
            out.insert(at, piece)
    if rows:
        out.extend(EXTRAS)
    if today is not None:
        # A league at rest is not owed a fit until its season comes near.
        rest = set(resting_pieces(out, today))
        out = [p for p in out if p not in rest]
    return out


def _late_checks(st: dict, start: str) -> bool:
    """A round already under way when the NBA's checks joined (4 November
    2026) still owes them before its NBA fitters, so the switches do not
    wait a week. True when the round's list changed."""
    left = st.get("left") or []
    if "nba" not in left:
        return False
    pieces = st.get("pieces") or {}
    # A check set aside this round as too long for a run is not owed again.
    missing = [c for c in NBA_CHECKS
               if c not in left
               and (str((pieces.get(c) or {}).get("done") or "") < start or _check_stale(c, pieces))
               and ((pieces.get(c) or {}).get("too_long") or {}).get("round") != start]
    if not missing:
        return False
    i = left.index("nba")
    st["left"] = left[:i] + missing + left[i:]
    return True


def _count_owed(league: str) -> bool:
    """Does any of the league's count markets carry a stored calibration fitted on the wide curve (no narrow stamp,
    `count_store`)? A market never fitted at all is its league's own refit's to fit. Never raises: the store's read
    gives {} for a file missing or unreadable, and a stamp that will not read is no stamp."""
    from . import calibrate as cal
    from .nba.prob import COUNT_SPREAD
    stored = _json_by_mtime(cal.DEFAULT_PATH)
    for m, k in (COUNT_SPREAD.get(league) or {}).items():
        e = stored.get(f"{league}:{m}")
        if not isinstance(e, dict) or not e.get("fitted_at"):
            continue
        try:
            share = float(e.get("count_share") or 0.0)
        except (TypeError, ValueError):
            share = 0.0
        if abs(share - float(k)) >= 1e-9:
            return True
    return False


def _late_count_fits(st: dict, start: str) -> bool:
    """A round already under way when `COUNT_FITS` joined (14 December 2026) takes each count piece its league owes,
    ahead of the league's own fitters (or first, when the league owes none), so the narrow curve does not wait for the
    next round. Not one done or set aside this round. True when the round's list changed."""
    left = list(st.get("left") or [])
    pieces = st.get("pieces") or {}
    changed = False
    for piece, (league, _markets) in COUNT_FITS.items():
        e = pieces.get(piece) or {}
        if (piece in left or str(e.get("done") or "") >= str(start)
                or (e.get("too_long") or {}).get("round") == start or not _count_owed(league)):
            continue
        at = left.index(league) if league in left else 0
        left.insert(at, piece)
        changed = True
    if changed:
        st["left"] = left
    return changed


def _run_count_fit(piece: str, db: str, deadline: float | None = None, say=None, round_of: str | None = None,
                   run=None, clock=None) -> tuple[list[str], bool]:
    """A count piece (`COUNT_FITS`): (its lines, whether every market it owes was fitted or tried this round). Each
    market a child of its own, ``calibrate.py --market`` with the league's count setting on, bounded by
    COUNT_FIT_TIMEOUT_S and the run's time; the first market whose stored calibration then carries the narrow stamp
    throws the league's count switch (`switches.apply_target`). ``run``/``clock`` stand in for the tests."""
    import time as _time
    run = run or subprocess.run
    clock = clock or _time.monotonic
    league, order = COUNT_FITS[piece]
    from .nba import switches
    from .nba.prob import COUNT_SPREAD, COUNT_SWITCH
    name = COUNT_SWITCH[league]
    lines: list[str] = []

    def note(line: str) -> None:
        lines.append(line)
        if say:
            say(line)

    if switches.target(name) is not True:
        note(f"deep refit: {piece} — the {league} count curve is the box's own setting, or its verdict is off: "
             f"nothing to fit")
        return lines, True
    shares = COUNT_SPREAD.get(league) or {}
    mem = _read_state(COUNT_FIT_STATE)
    mine = mem.get(piece) if isinstance(mem.get(piece), dict) else {}
    if mine.get("round") != round_of:
        mine = {"round": round_of, "tried": []}
    tried = [m for m in (mine.get("tried") or []) if isinstance(m, str)]

    def keep() -> None:
        mem[piece] = {"round": round_of, "tried": tried}
        _write_state(COUNT_FIT_STATE, mem)

    off = set(count_store(league).get("off_curve") or [])
    owed = [m for m in order if m in shares and m in off and m not in tried]
    if not owed:
        note(f"deep refit: {piece} — each {league} count market's calibration carries the narrow curve's stamp"
             + (f", or was tried this round ({', '.join(tried)})" if tried else ""))
        return lines, True
    env = dict(os.environ, **{switches.ENV[name]: "1"})
    for i, m in enumerate(owed):
        t0 = clock()
        bound = COUNT_FIT_TIMEOUT_S if deadline is None else min(COUNT_FIT_TIMEOUT_S, deadline - t0)
        if bound < 60:
            note(f"deep refit: {piece} — no time left in this run; {', '.join(owed[i:])} left for the next")
            return lines, False
        cmd = [sys.executable, "calibrate.py", "--from-db", db, "--sport", league, "--market", m]
        try:
            r = run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=bound, env=env)
        except subprocess.TimeoutExpired:
            ran = clock() - t0
            if bound >= TOO_LONG_SHARE * COUNT_FIT_TIMEOUT_S and ran >= TOO_LONG_SHARE * COUNT_FIT_TIMEOUT_S:
                tried.append(m)
                keep()
                note(f"⚠️  {piece}: {m} ran the whole {bound / 60:.0f} min a market may have and did not finish — "
                     f"set aside for this round, its last fit stands")
                continue
            note(f"deep refit: {piece} — {m} still running after {bound / 60:.0f} min; "
                 f"{', '.join(owed[i:])} left for the next run")
            return lines, False
        took = clock() - t0
        if m in set(count_store(league).get("off_curve") or []):
            out = str(getattr(r, "stdout", "") or "")
            said = [ln.strip() for ln in out.splitlines() if "skipped" in ln]
            tail = said or ((str(getattr(r, "stderr", "") or "") or out).strip().splitlines() or ["no output"])[-1:]
            tried.append(m)
            keep()
            note(f"⚠️  {piece}: {m} — no calibration written on the narrow curve ({tail[0]}); tried once this round")
            continue
        note(f"deep refit: {piece} — {m} fitted on the narrow curve in {max(took, 0) / 60:.1f} min")
        thrown = switches.apply_target(name)
        if thrown:
            note(thrown)
    return lines, True


def _first_on_new_code(piece: str, pieces: dict) -> bool:
    """A check owed again because its measuring code changed, and not yet
    tried on that code (`attempted_v`, written as a run starts it)."""
    if not _check_stale(piece, pieces):
        return False
    try:
        tried = int((pieces.get(piece) or {}).get("attempted_v") or 0)
    except (TypeError, ValueError):
        tried = 0
    return tried < NBA_CHECK_VERSION[piece]


def _stalest_first(left: list[str], state: dict) -> list[str]:
    """The round's pieces, the one whose last turn is oldest first.

    A FIXED CHECK GOES FIRST (2026-11-15). Step PM told Ethan that the night
    after the rotation and rates checks were fixed (NBA_CHECK_VERSION 2),
    the refit would run them first. The run of 15 November ran the
    teammate-out replay instead, then stopped with 43 of its 50 minutes left,
    and the rotation stayed `not yet`. Their done date, 14 November, was the
    OLD code's run, and stalest first read it as the freshest in the round,
    so they sorted last, behind three pieces of 45 minutes each. A check not
    yet tried on its current code has no date that counts, so it goes to the
    front. Once tried on that code it takes its place by its dates, like any
    piece, so a check that fails on the new code does not take the first
    place every night and stop the rest of the round."""
    pieces = state.get("pieces") or {}

    def key(p):
        e = pieces.get(p) or {}
        when = "" if _first_on_new_code(p, pieces) else max(str(e.get("done") or ""),
                                                          str(e.get("attempted") or ""))
        return (when, PIECE_ORDER.index(p) if p in PIECE_ORDER else len(PIECE_ORDER))
    return sorted(left, key=key)


def _run_check(piece: str, deadline: float | None = None, say=None) -> tuple[list[str], bool]:
    """One of the NBA's checks, as a child like the fitters: (its lines,
    whether it ran to an answer). Bounded by what is left of the run; a
    check that has not answered in time stays owed. Only its verdict lines
    come back — the tables are for a person running it by hand."""
    import time as _time
    script, args = NBA_CHECKS[piece]
    note = say or (lambda _l: None)
    t0 = _time.monotonic()
    bound = TIMEOUT_S if deadline is None else min(TIMEOUT_S, deadline - t0)
    if bound < 1:
        return [f"⚠️  {piece}: no time left in this run — left for the next"], False
    note(f"  {piece}: running {script} (up to {bound / 60:.0f} min)…")
    try:
        r = subprocess.run([sys.executable, script, *args], cwd=ROOT, capture_output=True,
                           text=True, timeout=bound)
    except subprocess.TimeoutExpired:
        return [f"⚠️  {piece}: still running after {bound:.0f}s — left for the next run"], False
    note(f"  {piece}: done in {_time.monotonic() - t0:.0f}s")
    out = (r.stdout or "").splitlines()
    if r.returncode != 0:
        tail = ((r.stderr or r.stdout or "").strip().splitlines() or ["no output"])[-1]
        return [f"⚠️  {piece} failed: {tail}"], True
    keep = [ln.strip() for ln in out
            if any(w in ln for w in ("HOLDS", "DOES NOT HOLD", "verdict filed", "verdict not filed",
                                     "saved:", "spread: ready", "spread: not yet", "No NBA logs",
                                     "No nba logs"))]
    return [f"{piece}: {ln}" for ln in keep] or [f"{piece}: ran (no verdict line printed)"], True


def _run_piece(piece: str, db: str, deadline: float, say=None, skip=(), on_done=None,
               clean_before: bool = True, last: str | None = None,
               round_of: str | None = None, aside=()) -> tuple[list[str], bool]:
    """One piece: (its log lines, whether it ran to an answer). ``skip``,
    ``on_done``, ``clean_before``, ``last``, ``round_of`` and ``aside``
    reach a sport's fitters (`_refit_sport`)."""
    if piece in NBA_CHECKS:
        return _run_check(piece, deadline, say)
    if piece in COUNT_FITS:
        return _run_count_fit(piece, db, deadline, say, round_of=round_of)
    if piece in EXTRAS:
        try:
            return list(EXTRAS[piece](db) or []), True
        except Exception as exc:                          # noqa: BLE001
            return [f"⚠️  {piece} failed: {type(exc).__name__}: {exc}"], True
    return _refit_sport(piece, db, say=say, deadline=deadline, skip=skip, on_done=on_done,
                        clean_before=clean_before, last=last, round_of=round_of, aside=aside)


def _part_way(pieces: dict, left: list, start: str, today: str) -> list[str]:
    """``["nfl (recency dial done; player memory cut off after 45 min)"]``:
    each owed sport that is part-way through this round, and where this
    run's time ran out in it."""
    out = []
    for p in left:
        e = pieces.get(p) or {}
        fd = e.get("fitters_done") or {}
        mine = fd.get("round") == start
        aside = list(fd.get("too_long") or []) if mine else []
        done = [f for f in (fd.get("done") or []) if f not in aside] if mine else []
        cut = e.get("cut_off") or {}
        bits = [f"{', '.join(done)} done"] if done else []
        if aside:
            bits.append(f"{', '.join(aside)} set aside")
        if cut.get("on") == today and cut.get("fitter"):
            n, on = _stalls(e, start).get(cut["fitter"]) or (0, None)
            bits.append(f"{cut['fitter']} cut off after {max(1, round(cut.get('after_s', 0) / 60))} min"
                        + (f", nothing new kept (stall {n} of {STALLS_TO_SET_ASIDE})" if on == today else ""))
        if bits:
            out.append(f"{p} ({'; '.join(bits)})")
    return out


def run_round(db: str = "data/history.db", state_path=None, today: _dt.date | None = None,
              budget_s: float = DEEP_BUDGET_S, clock=None, run_piece=None, say=None) -> list[str]:
    """The weekly job: begin this week's round if it has not begun, then run
    its pieces, stalest first, until the round is done or the budget is
    spent. Returns every line it said."""
    import time as _time
    clock = clock or _time.monotonic
    today = today or _dt.date.today()
    path = state_path or STATE_PATH
    custom = run_piece
    out: list[str] = []

    def emit(line: str) -> None:
        out.append(line)
        if say:
            say(line)

    rows = _row_counts(db)
    if not rows:
        emit("deep refit: no sport has enough ingested logs yet")
        return out
    st = _read_state(path)
    pieces = st.setdefault("pieces", {})
    rest = resting_pieces(st.get("left") or [], today)
    if rest:
        # A round under way gives up the pieces of leagues now at rest before
        # anything is chosen, so one holding only those is done, and the
        # week's own round can begin in this same run.
        st["left"] = [p for p in st["left"] if p not in rest]
        _write_state(path, st)
        from .oddsplan import RESTING_LEAD_DAYS
        emit(f"deep refit: {', '.join(rest)} at rest (out of season) — left out of the round; "
             f"the last fit stands until {RESTING_LEAD_DAYS} days before the season")
    week = round_start(today).isoformat()
    start = str(st.get("round") or "")
    if start and start != week and st.get("left") and _carries(start, today):
        # Last week's round still owes pieces: it runs to its end first,
        # keeping what each sport has done in it (ROUND_CARRY_MAX_DAYS).
        emit(f"deep refit: the round of {start} carries on — {len(st['left'])} piece(s) still owed "
             f"({', '.join(st['left'])}); this week's begins when it is done")
        if _late_checks(st, start) | _late_count_fits(st, start):
            _write_state(path, st)
    elif start != week:
        start = week
        st["round"] = start
        st["left"] = round_pieces(st, rows, today)
        _write_state(path, st)
        emit(f"deep refit: the round of {start} owes {len(st['left'])} piece(s): "
             f"{', '.join(st['left']) or 'none'}")
    elif _late_checks(st, start):
        _late_count_fits(st, start)
        _write_state(path, st)
        emit(f"deep refit: the NBA's own checks join this round before its fitters: "
             f"{', '.join(st['left'])}")
    elif _late_count_fits(st, start):
        _write_state(path, st)
        emit(f"deep refit: the count curves join this round, a market at a time: {', '.join(st['left'])}")
    left = list(st.get("left") or [])
    deadline = clock() + budget_s
    done_now: list[str] = []
    set_aside: list[str] = []
    started = 0

    def run_piece(p, db_, deadline_, say_):
        """The piece, resumed where this round left it (`_refit_sport`):
        each fitter written down the moment it ends."""
        if custom is not None:
            return custom(p, db_, deadline_, say_)
        e = pieces.setdefault(p, {})
        fd = e.get("fitters_done") or {}
        mine = fd.get("round") == start
        skip = set(fd.get("done") or []) if mine else set()

        def on_done(label, secs, status):
            cur = e.get("fitters_done") or {}
            if cur.get("round") != start:
                cur = {"round": start, "done": []}
            e.setdefault("fitter_seconds", {})[label] = round(secs)
            runs = _stalls(e, start)
            if status == "stalled":
                # A run that kept nothing new in a fitter's whole time: counted
                # for the round, in a row; the STALLS_TO_SET_ASIDE-th sets it
                # aside (its last fit stands), the ones before are a cut.
                n = (runs.get(label) or [0])[0] + 1
                runs[label] = [n, today.isoformat()]
                status = "too_long" if n >= STALLS_TO_SET_ASIDE else "cut_off"
            elif status == "cut_short":
                status = "cut_off"            # only the last minutes of a run: no stall, and no sign that it moves
            else:
                runs.pop(label, None)         # it moved, or finished: its count starts again
            if runs:
                e["stalled"] = {"round": start, "runs": runs}
            else:
                e.pop("stalled", None)
            if status == "ok" and label in SHAPES and "temperatures" not in (cur.get("too_long") or []):
                # What the temperatures were measured on may have changed: they are owed again, and keep every market
                # it did not change for (calibrate._kept).
                cur["done"] = [f for f in cur["done"] if f != "temperatures"]
            if status == "cut_off":
                # The longest cut today names the fitter that outgrew the
                # run; one cut a few minutes later, only because the run's
                # time was nearly gone, must not take its place.
                was = e.get("cut_off") or {}
                if not (was.get("round") == start and was.get("on") == today.isoformat()
                        and float(was.get("after_s") or 0) >= secs):
                    e["cut_off"] = {"fitter": label, "after_s": round(secs), "on": today.isoformat(),
                                    "round": start}
            else:
                if label not in cur["done"]:
                    cur["done"].append(label)
                if status == "failed" and label not in cur.setdefault("failed", []):
                    cur["failed"].append(label)
                if status == "too_long" and label not in cur.setdefault("too_long", []):
                    # Skipped by the rest of the round like a done fitter,
                    # and named, so the round's line and the desk say so.
                    cur["too_long"].append(label)
                    cur.setdefault("failed", []).append(label)
            e["fitters_done"] = cur
            _write_state(path, st)
        cut = e.get("cut_off") or {}
        return _run_piece(p, db_, deadline_, say_, skip=skip, on_done=on_done,
                          clean_before=not (mine and fd.get("failed")),
                          last=cut.get("fitter") if cut.get("round") == start else None,
                          round_of=start, aside=set(fd.get("too_long") or []) if mine else set())
    def need_of(p):
        # ITS OWN TIME (2026-11-06): its last full run, its guess before it
        # has one, and never less than it has already been seen to run
        # without finishing (``min_s``).
        e0 = pieces.get(p) or {}
        took = max(float(e0.get("seconds") or 0)
                   or float(NBA_CHECK_GUESS_S.get(p, 0) or (COUNT_FIT_GUESS_S if p in COUNT_FITS else 0)),
                   float(e0.get("min_s") or 0))
        return min(budget_s * 0.9, max(MIN_PIECE_LEFT_S, 1.2 * took))

    while left:
        # Chosen afresh after every piece: one that waited on another
        # (PREREQS) may run as soon as that one is done.
        runnable = [p for p in _stalest_first(left, st)
                    if not any(q in left for q in PREREQS.get(p, ()))]
        if not runnable:
            break
        # THE TIME LEFT GOES TO A PIECE THAT FITS IT (2026-11-15). A run's
        # first piece starts whatever it needs. After that, the run used to
        # stop at the first piece that needed more than the time left: on 15
        # November that was 43 of 50 minutes, with a 13-minute check owed
        # behind it. Now the first piece in line that fits runs. The one that
        # did not fit is never started, so it keeps its place and starts the
        # next run.
        p = runnable[0] if not started else next(
            (q for q in runnable if deadline - clock() >= need_of(q)), None)
        if p is None:
            break
        started += 1
        entry = pieces.setdefault(p, {})
        entry["attempted"] = today.isoformat()
        if p in NBA_CHECK_VERSION:
            # Tried on this code: from here its dates place it (_stalest_first).
            entry["attempted_v"] = NBA_CHECK_VERSION[p]
        _write_state(path, st)
        emit(f"deep refit: {p} — starting ({len(left)} left in this round)")
        t0 = clock()
        lines, finished = run_piece(p, db, deadline, say)
        for ln in lines:
            emit(f"  {ln}")
        if not finished:
            ran = clock() - t0
            if p not in rows and p not in COUNT_FITS:
                # A check or an extra is all or nothing: what it ran is the
                # least it needs, so it is not started again with less. (A
                # count piece keeps each market it fitted, `_run_count_fit`.)
                entry["min_s"] = max(int(entry.get("min_s") or 0), int(round(ran)))
                if ran >= TOO_LONG_SHARE * min(TIMEOUT_S, budget_s):
                    entry["too_long"] = {"round": start, "after_s": int(round(ran)),
                                         "on": today.isoformat()}
                    left.remove(p)
                    st["left"] = left
                    _write_state(path, st)
                    set_aside.append(p)
                    emit(f"deep refit: {p} ran {ran / 60:.0f} min, the most a run can give, and did "
                         f"not finish — too long for a run; set aside for this round (its last result "
                         f"stands) and what waited on it goes ahead")
                    continue
            emit(f"deep refit: {p} did not finish in this run — it goes to the back of the line")
            break
        entry.update({"done": today.isoformat(), "seconds": round(clock() - t0),
                      "rows": rows.get(p)})
        if p in NBA_CHECK_VERSION:
            entry["v"] = NBA_CHECK_VERSION[p]
        entry.pop("fitters_done", None)
        entry.pop("cut_off", None)
        entry.pop("min_s", None)
        entry.pop("too_long", None)
        entry.pop("stalled", None)
        left.remove(p)
        st["left"] = left
        _write_state(path, st)
        done_now.append(p)
    st["left"] = left
    _write_state(path, st)
    aside = f"; set aside as too long for a run: {', '.join(set_aside)}" if set_aside else ""
    if left:
        part = _part_way(pieces, left, start, today.isoformat())
        emit(f"deep refit: round of {start}: {', '.join(done_now) or 'nothing'} done this run; "
             f"left for the next: {', '.join(left)}"
             + (f"; part-way: {', '.join(part)}" if part else "") + aside)
    else:
        emit(f"deep refit: round of {start} complete"
             + (f" — {', '.join(done_now)} this run" if done_now else "") + aside)
    return out


if __name__ == "__main__":                       # pragma: no cover
    # `python3 -m engine.deepfit nba` refits one sport and says each step as
    # it goes; `--all` runs every sport and extra in one go (by hand only:
    # it outlasts the chores' hour); with nothing, this week's round, as the
    # chores start it.
    if len(sys.argv) > 1 and sys.argv[1] == "--all":
        for _line in refit_all():
            print(_line, flush=True)
    elif len(sys.argv) > 1:
        for _line in refit_sport(sys.argv[1].lower(), say=lambda l: print(l, flush=True)):
            print(_line, flush=True)
    else:
        run_round(say=lambda l: print(l, flush=True))
