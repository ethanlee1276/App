"""The live site's own check reads every part of the heartbeat, says what is wrong and why, and the box shows it.

Ethan, 8 December 2026: "make sure our nightly code health checks and all the other shit that we run, like on a
schedule, whatever is working, because I see a lot of the time it'll say some shit didn't run or something's not
working, but it didn't fix it ... make sure they're updated for all the new shit looking for everything it should be
looking for". ESPN's injury boards had been served six days old while every check stayed green: nothing read how old
they were.

What is held here (engine/livecheck, launch.py, js/more.js):
  * every part launch.py writes into the heartbeat has a reader in livecheck.RULES, and every rule reads a part that
    is written, so a new job is checked from the day it ships;
  * each reader turns its part into plain problems, bad or to watch, with where to look: the loop stopped, a board
    not rebuilt or failing its self-check, a step failing, the chores stuck or not finished, a weekly job missed or
    failed (the backup bad), the deep refit's round behind, ESPN refusing, an injury board or the news stale in
    season, a sim lane playing a man ruled out, the disk filling, the box overloaded, the box behind the branch;
  * a league out of season is not held to its in-season clock; a part with no reader is itself a problem; a reader
    that fails never fails the check;
  * the heartbeat carries each feed's age and the box's own problems; the Status page leads with them.

Run directly: `python3 tests/test_the_live_check_reads_every_part.py`
"""
from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import livecheck as L  # noqa: E402

NOW = 1_796_734_556.0                                # 2026-12-08 12:55:56Z, the box's 07:55:56


def _written_parts() -> set:
    """The parts launch._write_heartbeat writes: the dict's keys, and each key set on it after."""
    src = (ROOT / "launch.py").read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == "_write_heartbeat")
    keys = set()
    for n in ast.walk(fn):
        if isinstance(n, ast.Dict):
            got = [k.value for k in n.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
            if "at_epoch" in got:
                keys.update(got)
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if (isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id == "hb"
                        and isinstance(t.slice, ast.Constant)):
                    keys.add(t.slice.value)
    return keys


def test_every_part_the_heartbeat_writes_has_a_reader():
    written = _written_parts()
    assert {"boards", "weekly", "chores", "espn_doors", "feeds", "problems", "simgame_nba"} <= written, written
    unread = sorted(written - set(L.RULES))
    assert not unread, f"heartbeat parts nothing checks (add each to engine/livecheck.RULES): {unread}"
    stale = sorted(set(L.RULES) - written)
    assert not stale, f"rules for parts the heartbeat no longer writes: {stale}"


def _hb(**kw):
    hb = {"at_epoch": NOW, "at": "2026-12-08T07:55:56", "interval_s": 60, "cycle_s": 600.0, "cycle_p50_s": 700.0,
          "cycles_s": [600.0], "cycles_timed": 1, "swept": "ran", "warming": False, "commit": "87f44f46",
          "auto_update": False, "step_fail": {}, "step_s": {"nfl": 200.0}, "disk_free_gb": 20.0,
          "box": {"cpus": 2, "load": [1.0, 1.0, 1.0]}, "seasons": {"over": ["mlb", "wnba"]},
          "boards": {"nfl": {"ok": True, "at_epoch": NOW - 600, "truth": {"checked": 600, "count": 0}},
                     "mlb": {"ok": True, "at_epoch": NOW - 30 * 3600}},
          "chores": {"daily": {"done_epoch": NOW - 3600}, "settle": {"done_epoch": NOW - 600}},
          "weekly": {"backupzip": {"ended": "2026-12-03T00:43:36", "exit": None, "cut_off": False},
                     "chartfill": {"ended": "2026-11-17T13:17:56", "exit": None, "cut_off": False}},
          "espn_doors": {"site.api.espn.com": {"status": 200}, "site.web.api.espn.com": {"status": 200}},
          "feeds": {"injuries": {"nfl": 300, "nba": 400, "mlb": 9 * 86400}, "news": {"nfl": 600}},
          "history_db": {"journal": "wal", "wal_mb": 1.0},
          "simgame": {"at": "2026-12-08T06:28:04", "result": "played", "outs": 0, "out_left": 0, "out_kept_n": 0},
          "simgame_nba": {"at": "2026-12-08T06:50:13", "result": "played", "zones": "make"},
          "simgame_mlb": {"at": "2026-12-01T03:33:00", "result": "no board"},
          "over_under": {"at": "2026-12-08T12:55:55Z", "leagues": {"nfl": [1, 2], "cfb": [1, 1], "nba": [1, 1],
                                                                   "cbb": [1, 1], "nhl": [1, 1]}},
          "report_live": {"at": NOW - 60, "warm": True}, "team_index": {"result": "built"}, "kalshi": {"mode": "off"},
          "logcache": {}, "odds_bill": {}, "cfb_copies": {}, "nba_switches": {}}
    hb.update(kw)
    return hb


def _parts(found):
    return {(p["part"], p["level"]) for p in found}


def test_a_healthy_heartbeat_reads_clean():
    found = L.problems(_hb(), now=NOW, expect="87f44f46")
    assert found == [], found
    # MLB's thirty-hour board, its nine-day injury board and its week-old sim pass: out of season, not held to it
    assert not any("mlb" in p["part"] or "mlb" in p["what"] for p in found)


def test_the_six_day_injury_board_is_bad():
    hb = _hb(feeds={"injuries": {"nfl": 6 * 86400, "nba": 300}, "news": {"nfl": 2 * 86400}})
    found = L.problems(hb, now=NOW)
    inj = [p for p in found if p["part"] == "feeds.injuries"]
    assert len(inj) == 1 and inj[0]["level"] == L.BAD and "nfl injury board is 6.0 days old" in inj[0]["what"], inj
    assert ("feeds.news", L.WARN) in _parts(found)
    # bad ones first
    assert found[0]["level"] == L.BAD


def test_the_loop_the_boards_the_steps_and_the_chores():
    hb = _hb(at_epoch=NOW - 3 * 3600, step_fail={"nba": "TimeoutError: build ran out of time"},
             boards={"nfl": {"ok": False, "note": "kept last board", "at_epoch": NOW - 5 * 3600,
                             "truth": {"checked": 600, "count": 3, "by_check": {"FLOOR": 3}}}},
             chores={"daily": {"stuck": True, "step": "export", "running_s": 7200},
                     "settle": {"done_epoch": NOW - 20 * 3600}})
    found = L.problems(hb, now=NOW)
    got = _parts(found)
    assert ("loop", L.BAD) in got and ("step_fail", L.BAD) in got
    nfl = [p["what"] for p in found if p["part"] == "boards.nfl"]
    assert any("build failed" in w for w in nfl) and any("last rebuilt" in w for w in nfl)
    assert any("3 of 600 claims fail (FLOOR 3)" in w for w in nfl)
    assert ("chores.daily", L.BAD) in got and ("chores.settle", L.BAD) in got


def test_the_sims_are_not_stuck_while_their_round_may_still_run():
    """Every league's pass in one step (launch.refresh_simgame): "stuck in simgame for 51 minutes" on 29 December, with
    the lane at work. The limit is the lane's own, read here off launch.py; the other lanes' is as it was."""
    src = (ROOT / "launch.py").read_text(encoding="utf-8")
    own = [int(a) * int(b) for a, b in re.findall(r"^SIM_(?:LANE_S|PASS_TIMEOUT_S) = (\d+) \* (\d+)$", src, re.M)]
    assert len(own) == 2 and L.SIM_STUCK_S == sum(own), (own, L.SIM_STUCK_S)

    def said(lane, s):
        return [p["what"] for p in L.problems(_hb(chores={lane: {"stuck": True, "step": "simgame", "running_s": s}}), now=NOW)
                if p["part"] == f"chores.{lane}"]
    assert said("sim", 51 * 60) == [] and said("sim", L.SIM_STUCK_S) == []
    assert said("sim", 71 * 60) == ["The sim chores are stuck in simgame for 71 minutes."]
    assert said("daily", 51 * 60) == ["The daily chores are stuck in simgame for 51 minutes."]
    assert said("settle", 51 * 60)


def test_the_weekly_jobs_and_the_deep_refit_round():
    weekly = {"backupzip": {"ended": "2026-11-28T00:43:36", "exit": None},
              "lab": {"ended": "2026-12-08T02:34:12", "exit": 1, "last": "lab: Traceback"},
              "chemfit": {"ended": "2026-12-02T00:44:23", "cut_off": True, "last": "cut off"},
              "chartfill": {"ended": "2026-10-01T00:00:00"},
              "deepfit": {"ended": "2026-12-08T02:30:41", "exit": None,
                          "round": {"round": "2026-11-30", "left": ["nfl", "cbb"],
                                    "part_way": ["cbb (temperatures cut off after 5 min)"]}}}
    found = L.problems(_hb(weekly=weekly), now=NOW)
    got = _parts(found)
    assert ("weekly.backupzip", L.BAD) in got, "a missed backup is bad"
    # reaped by the next process with no exit code (the box restarts into every push): its last line is the word
    died = L.problems(_hb(weekly={"lab": {"ended": "2026-12-08T02:34:12", "exit": None,
                                          "last": "MemoryError: cannot allocate"},
                                  "nflrefs": {"ended": "2026-12-08T01:41:15", "exit": None,
                                              "last": "Alan Eck  37 games  11.3 pen"}}), now=NOW)
    assert ("weekly.lab", L.BAD) in _parts(died) and not any(p["part"] == "weekly.nflrefs" for p in died)
    assert ("weekly.lab", L.BAD) in got and ("weekly.chemfit", L.WARN) in got
    assert not any(p["part"] == "weekly.chartfill" for p in found), "on demand, never late"
    deep = [p for p in found if p["part"] == "weekly.deepfit"]
    assert deep and deep[0]["level"] == L.WARN and "still owes nfl, cbb after 8 days" in deep[0]["what"], deep
    weekly["deepfit"]["round"]["round"] = "2026-11-20"
    deep = [p for p in L.problems(_hb(weekly=weekly), now=NOW) if p["part"] == "weekly.deepfit"]
    assert deep[0]["level"] == L.BAD


def test_a_deep_refit_stopped_inside_a_piece_is_bad_and_not_a_slow_round():
    """10 December 2026, the live site: the deep refit ended after 25 minutes of its 50 with no exit code, not cut
    off at its ceiling, and its last word was "deep refit: nfl_props — starting (4 left in this round)". Every check
    was quiet about it: `DIED` had no traceback to catch, `cut_off` was false, and the round's own line called it a
    budget too small for the fitters — blaming 50 minutes for 25 the run never got to spend. `run_round` always ends
    on a line of its own, so a last word that is a piece starting is a run the box stopped mid-piece, and on one
    processor at load 4.5 with every weekly child first in line for the OOM killer that is the kernel."""
    killed = {"deepfit": {"started": "2026-12-08T00:54:51", "ended": "2026-12-08T01:19:47", "minutes": 25,
                          "exit": None, "cut_off": False, "running": False,
                          "last": "deep refit: nfl_props — starting (4 left in this round)",
                          "round": {"round": "2026-12-08", "left": ["cfb", "nba", "cbb", "nfl_props"]}}}
    bad = [p for p in L.problems(_hb(weekly=killed), now=NOW) if p["part"] == "weekly.deepfit"]
    assert len(bad) == 1 and bad[0]["level"] == L.BAD, bad
    assert "stopped inside a piece after 25 minutes" in bad[0]["what"], bad[0]["what"]
    assert "out of memory" in bad[0]["what"] and "nfl_props" in bad[0]["what"], bad[0]["what"]
    assert "childproc.below_server" in bad[0]["look"], bad[0]["look"]
    # a run that reached its own end is no such thing, whoever reaped it and whatever the round still owes
    for word in ("deep refit: round of 2026-12-08: nfl done this run; left for the next: cfb, nba",
                 "deep refit: round of 2026-12-08 complete — nfl, ladder this run"):
        done = {"deepfit": dict(killed["deepfit"], last=word)}
        said = [p for p in L.problems(_hb(weekly=done), now=NOW) if p["part"] == "weekly.deepfit"]
        assert not [p for p in said if "stopped inside a piece" in p["what"]], word
    # nor is one still running, nor one the ceiling cut off: each of those is already said in its own words
    for extra in ({"running": True}, {"cut_off": True}):
        on = {"deepfit": dict(killed["deepfit"], **extra)}
        said = [p for p in L.problems(_hb(weekly=on), now=NOW) if p["part"] == "weekly.deepfit"]
        assert not [p for p in said if "stopped inside a piece" in p["what"]], extra
    # and `run_round` really does always say a last line of its own, which is what makes the test above sound
    src = (ROOT / "engine" / "deepfit.py").read_text(encoding="utf-8")
    i = src.index("def run_round(")
    body = src[i:src.index("\nif __name__", i)]
    assert 'emit(f"deep refit: {p} — starting ({len(left)} left in this round)")' in body
    assert body.count('emit(f"deep refit: round of {start}') == 2, "a round closes on its own line, either way"


def test_espn_the_sims_the_disk_and_the_box():
    hb = _hb(espn_doors={"site.api.espn.com": {"status": 403}, "site.web.api.espn.com": {"status": 403}},
             simgame_nba={"at": "2026-12-07T06:50:13", "result": "played", "outs": 2, "out_left": 1,
                          "out_kept_n": 1, "zones": "unmeasured"},
             disk_free_gb=2.5, box={"cpus": 1, "load": [3.5, 3.4, 3.3]})
    found = L.problems(hb, now=NOW)
    got = _parts(found)
    assert ("espn_doors", L.BAD) in got
    assert ("simgame_nba", L.BAD) in got and any("ruled out" in p["what"] for p in found)
    assert any(p["part"] == "simgame_nba" and "last ran" in p["what"] for p in found)
    assert any(p["part"] == "simgame_nba" and "never been measured" in p["what"] for p in found)
    assert ("disk_free_gb", L.BAD) in got and ("box", L.WARN) in got
    # one door refusing while the other answers: to watch, the readers use the other
    one = L.problems(_hb(espn_doors={"site.api.espn.com": {"status": 403}, "site.web.api.espn.com": {"status": 200}}),
                     now=NOW)
    assert ("espn_doors", L.WARN) in _parts(one)


def test_a_league_that_is_not_playing_tonight_is_not_a_page_with_a_board_missing():
    """9 December 2026, the live site: "The Over/Under page has no nba, nhl board in it" and "The simplified view's
    feed has no nba board in it" on an NBA Cup knockout night, when the league was not playing. Both pages carry a
    league only where it has something to show, so every dark night read as two boards gone missing — and a
    nightly report that cries wolf is the one Ethan stops reading."""
    dark = _hb(boards={"nfl": {"ok": True, "at_epoch": NOW - 600, "status": "slate"},
                       "nba": {"ok": True, "at_epoch": NOW - 600, "status": "no games today"},
                       "cbb": {"ok": True, "at_epoch": NOW - 600, "status": "slate"},
                       "nhl": {"ok": True, "at_epoch": NOW - 600, "status": "slate"},
                       "cfb": {"ok": True, "at_epoch": NOW - 600, "status": "offseason"}},
               over_under={"at": "2026-12-08T12:55:55Z", "leagues": {"nfl": [1, 2], "cbb": [1, 1], "nhl": [1, 1]}},
               simple_feed={"at": "2026-12-08T12:55:55Z", "leagues": {"nfl": [0, 2], "cbb": [0, 1], "nhl": [0, 0]}})
    found = L.problems(dark, now=NOW)
    assert not [p for p in found if p["part"] in ("over_under", "simple_feed")], found
    # …and a league in season, playing tonight, really missing from a page is still said
    gone = dict(dark)
    gone["boards"] = dict(dark["boards"], nba={"ok": True, "at_epoch": NOW - 600, "status": "slate"})
    said = [p for p in L.problems(gone, now=NOW) if p["part"] == "over_under"]
    assert len(said) == 1 and said[0]["level"] == L.WARN and "no nba board in it" in said[0]["what"], said


def test_a_league_still_waiting_on_its_prices_is_not_a_page_with_a_board_missing():
    """10 December 2026, the live site: "The Over/Under page has no cbb, nhl board in it" at 06:30, with both boards
    built, fresh and carrying a full slate — 19 college basketball games and 11 hockey games — because at that hour
    not one player line in either league was quoted (college basketball's prop inputs took 0 s, the hockey scorers
    had 0 quoted). The same wolf as 9 December's dark night, cried from the other side: a page lists a league once it
    has a line to show, so a league weighed and empty left the census and read as a board gone missing. Each page now
    says which leagues it was handed a board for (`weighed`: overunder.build, simplefeed.build) and the check reports
    the one hole that is real — a league playing tonight whose board never reached the page."""
    waiting = _hb(boards={"nfl": {"ok": True, "at_epoch": NOW - 600, "status": "slate"},
                          "nba": {"ok": True, "at_epoch": NOW - 600, "status": "slate"},
                          "cbb": {"ok": True, "at_epoch": NOW - 600, "status": "slate"},
                          "nhl": {"ok": True, "at_epoch": NOW - 600, "status": "slate"},
                          "cfb": {"ok": True, "at_epoch": NOW - 600, "status": "slate"}},
                  over_under={"at": "2026-12-08T12:55:55Z", "leagues": {"nfl": [1, 2], "cfb": [1, 1], "nba": [1, 1]},
                              "weighed": ["nfl", "cfb", "nba", "cbb", "nhl"]},
                  simple_feed={"at": "2026-12-08T12:55:55Z", "leagues": {"nfl": [0, 2], "cfb": [0, 1], "nba": [0, 1]},
                               "weighed": ["nfl", "cfb", "nba", "cbb", "nhl"]})
    assert not [p for p in L.problems(waiting, now=NOW) if p["part"] in ("over_under", "simple_feed")], \
        L.problems(waiting, now=NOW)
    # a league playing tonight whose board never reached the page at all is still said, on both pages
    never = dict(waiting)
    never["over_under"] = dict(waiting["over_under"], weighed=["nfl", "cfb", "nba", "cbb"])
    never["simple_feed"] = dict(waiting["simple_feed"], weighed=["nfl", "cfb", "nba", "cbb"])
    said = [p for p in L.problems(never, now=NOW) if p["part"] in ("over_under", "simple_feed")]
    assert len(said) == 2 and all(x["level"] == L.WARN and "no nhl board in it" in x["what"] for x in said), said
    # a board handed and unreadable is the page's own `missing`, not a league gone from it
    unread = dict(waiting)
    unread["over_under"] = dict(waiting["over_under"], weighed=["nfl", "cfb", "nba", "cbb"], missing=["nhl"])
    assert not [p for p in L.problems(unread, now=NOW) if p["part"] == "over_under"], L.problems(unread, now=NOW)
    # and a heartbeat written before `weighed` existed is read off `leagues`, exactly as it was
    old = _hb(boards=waiting["boards"],
              over_under={"at": "2026-12-08T12:55:55Z", "leagues": {"nfl": [1, 2], "cfb": [1, 1], "nba": [1, 1]}},
              simple_feed={"at": "2026-12-08T12:55:55Z", "leagues": {"nfl": [0, 2], "cfb": [0, 1], "nba": [0, 1]}})
    was = [p for p in L.problems(old, now=NOW) if p["part"] == "over_under"]
    assert len(was) == 1 and "no cbb, nhl board in it" in was[0]["what"], was


def test_a_schedule_the_board_could_not_read_is_bad_and_says_so():
    """The builds' third empty day: no games came back AND no lookback either, so nba_build/cfb_build/nhl_build
    write `status: "schedule unknown"` rather than guess ("That is a gap on our side, not a claim that the league
    is finished"). Nothing read that word, so a schedule reader that had stopped answering looked exactly like a
    night off: an empty board, ok and fresh, with every check green."""
    hb = _hb(boards={"nfl": {"ok": True, "at_epoch": NOW - 600, "status": "slate"},
                     "nba": {"ok": True, "at_epoch": NOW - 600, "status": "schedule unknown"}},
             over_under={"at": "2026-12-08T12:55:55Z",
                         "leagues": {"nfl": [1, 2], "cfb": [1, 1], "cbb": [1, 1], "nhl": [1, 1]}},
             simple_feed={"at": "2026-12-08T12:55:55Z",
                          "leagues": {"nfl": [0, 2], "cfb": [0, 1], "cbb": [0, 1], "nhl": [0, 0]}})
    found = L.problems(hb, now=NOW)
    bad = [p for p in found if p["part"] == "boards.nba"]
    assert len(bad) == 1 and bad[0]["level"] == L.BAD, found
    assert "schedule could not be read" in bad[0]["what"] and "nba_build.py" in bad[0]["look"], bad
    # the schedule is the one problem: it is not also reported twice over as two pages with a board missing
    assert not [p for p in found if p["part"] in ("over_under", "simple_feed")], found
    # and the bad one leads the report
    assert found[0]["part"] == "boards.nba"


def test_a_sim_lane_that_cannot_reach_a_league_with_a_slate_is_bad():
    """`simgame_build.board_doc` answers None for a board with no games at all, and the lane writes `no board` —
    the same word for a dark night as for a lane that cannot open a board that exists. With the board's own word
    beside it the two come apart: a priced slate and a lane still finding nothing means the league's sims, its sim
    record and the parlay legs they feed have all stopped."""
    boards = {"nfl": {"ok": True, "at_epoch": NOW - 600, "status": "slate"},
              "nba": {"ok": True, "at_epoch": NOW - 600, "status": "slate"}}
    hb = _hb(boards=boards, simgame_nba={"at": "2026-12-08T06:50:13", "result": "no board"},
             over_under={"at": "2026-12-08T12:55:55Z", "leagues": {"nfl": [1, 2], "nba": [1, 1], "cfb": [1, 1],
                                                                   "cbb": [1, 1], "nhl": [1, 1]}},
             simple_feed={"at": "2026-12-08T12:55:55Z", "leagues": {"nfl": [0, 2], "nba": [0, 1], "cfb": [0, 1],
                                                                    "cbb": [0, 1], "nhl": [0, 0]}})
    bad = [p for p in L.problems(hb, now=NOW) if p["part"] == "simgame_nba"]
    assert len(bad) == 1 and bad[0]["level"] == L.BAD, bad
    assert "found no board with games to play" in bad[0]["what"], bad
    assert "board_doc" in bad[0]["look"], bad
    # a night off is a night off, and a heartbeat whose board says nothing is not guessed at either way
    for st in ("no games today", "offseason", None):
        b = dict(boards, nba={k: v for k, v in dict(boards["nba"], status=st).items() if v is not None})
        quiet = _hb(boards=b, simgame_nba={"at": "2026-12-08T06:50:13", "result": "no board"},
                    over_under={"at": "2026-12-08T12:55:55Z", "leagues": {"nfl": [1, 2], "nba": [1, 1]}},
                    simple_feed={"at": "2026-12-08T12:55:55Z", "leagues": {"nfl": [0, 2], "nba": [0, 1]}})
        assert not [p for p in L.problems(quiet, now=NOW) if p["part"] == "simgame_nba"], st


def test_the_board_s_own_word_for_an_empty_day_reaches_the_heartbeat():
    """The word the three rules above read: `launch._board_counts` carries the build's `status` onto the board's
    heartbeat row. Without it every one of them is blind and the check is back to guessing."""
    src = (ROOT / "launch.py").read_text(encoding="utf-8")
    i = src.index("def _board_counts(")
    body = src[i:src.index("\ndef ", i + 10)]
    assert 'out["status"] = b["status"][:40]' in body, "the build's own status never reaches the heartbeat"
    assert set(L.DARK_WORDS) == {"no games today", "offseason", "schedule unknown"} and L.SLATE == "slate"
    # every word the builds write is one the check knows
    written = set()
    for f in ("nba_build.py", "cfb_build.py", "nhl_build.py"):
        text = (ROOT / f).read_text(encoding="utf-8")
        for word in ("slate", "no games today", "offseason", "schedule unknown"):
            if f'status="{word}"' in text:
                written.add(word)
    assert written <= set(L.DARK_WORDS) | {L.SLATE}, sorted(written - set(L.DARK_WORDS) - {L.SLATE})
    assert {"schedule unknown", "no games today"} <= written, written


def test_the_box_behind_the_branch_a_new_part_and_a_reader_that_fails():
    found = L.problems(_hb(), now=NOW, expect="c70ed760")
    assert ("commit", L.WARN) in _parts(found)
    found = L.problems(_hb(something_new={"x": 1}), now=NOW)
    assert any(p["part"] == "something_new" and "nothing checks" in p["what"] for p in found)
    found = L.problems(_hb(boards="not a dict"), now=NOW)
    assert any(p["part"] == "boards" and "could not read" in p["what"] for p in found)
    assert L.problems({}, now=NOW)[0]["level"] == L.BAD


def test_the_box_writes_its_feeds_and_its_own_problems():
    src = (ROOT / "launch.py").read_text(encoding="utf-8")
    i = src.index("def _feeds_public")
    feeds = src[i:src.index("\ndef ", i + 10)]
    assert "_inj.cache_age_s(lg)" in feeds and 'copy_age(f"espn_news_{lg}.json")' in feeds
    assert 'hb["problems"] = _live_problems(hb)' in src and '"feeds": _feeds_public(),' in src
    i = src.index("def _live_problems")
    body = src[i:src.index("\ndef ", i + 10)]
    assert "livecheck.problems({k: v for k, v in hb.items() if k != \"problems\"})" in body
    # the check's own read: one public file, a plain name
    assert L.URL == "https://qellysbook.com/data/heartbeat.json" and L.AGENT == "qellys-check/1.0"


def test_the_command_says_it_and_exits_on_a_bad_one(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "hb.json"
        f.write_text(json.dumps(_hb(feeds={"injuries": {"nfl": 6 * 86400}}, at_epoch=NOW)), encoding="utf-8")
        out = subprocess.run([sys.executable, "-m", "engine.livecheck", "--file", str(f)], cwd=ROOT,
                             capture_output=True, text=True, timeout=60)
    assert out.returncode == 1, out.stdout + out.stderr
    assert "live check:" in out.stdout and "nfl injury board" in out.stdout


def test_the_status_page_leads_with_them():
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
    i, j = js.index("const LIVE_LEVEL = "), js.index("function buildsCardHTML(")
    hb = {"problems": [{"part": "feeds.injuries", "level": "bad", "what": "The nfl injury board is 6.0 days old.",
                        "look": "engine/sources/espninjuries.py"},
                       {"part": "box", "level": "warn", "what": "The box is overloaded."}],
          "feeds": {"injuries": {"nfl": 6 * 86400, "nba": 300, "mlb": 9 * 86400}, "news": {"nfl": 600}},
          "seasons": {"over": ["mlb", "wnba"]}}
    code = ("const escapeHtml = (s) => String(s);\n"
            "const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;\n"
            "const ageText = (s) => `${Math.round(s / 3600)}h`;\n" + js[i:j]
            + f"\nconst hb = {json.dumps(hb)};\nconsole.log(JSON.stringify([problemsCardHTML(hb), feedsCardHTML(hb),"
            " problemsCardHTML({}), feedsCardHTML({})]));")
    out = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    probs, feeds, none1, none2 = json.loads(out.stdout)
    assert "Needs attention" in probs and "1 thing wrong" in probs and "1 thing to watch" in probs
    assert ('<span class="st-v st-bad">The NFL injury report is 6 days old. Picks and the Injuries page read that '
            'copy.</span>') in probs, probs
    # the check's own words and the place in the code are under the fold
    fold = probs[probs.index("Where to look"):]
    assert "The nfl injury board is 6.0 days old." in fold and "look at engine/sources/espninjuries.py" in fold
    assert 'class="st-v st-warn"' in probs
    assert "Injury reports and news" in feeds and "injuries read 144h ago" in feeds and "st-bad" in feeds
    assert "the board and the Injuries page read this old copy" in feeds and "MLB" not in feeds
    assert none1 == "" and none2 == ""
    # the verdict hears a bad problem, and both cards sit under it
    assert 'wrong.length\n        ? ["warn", `Running, but ${plural(wrongRows, "thing")}' in js
    assert "${problemsCardHTML(hb)}\n    ${buildsCardHTML(hb)}\n    ${feedsCardHTML(hb)}" in js
    css = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
    assert ".st-row.st-problem { grid-template-columns: minmax(0, 1fr); gap: 2px; }" in css


def test_the_routines_doc_runs_the_live_check_and_every_browser_file():
    """docs/ROUTINES.md keeps the scheduled checks' prompts verbatim: the nightly one runs every browser file (the
    October list named 14 of 175) and the live check, and fixes what it finds; the weekly one reads the week's jobs."""
    doc = (ROOT / "docs" / "ROUTINES.md").read_text(encoding="utf-8")
    i = doc.index("## Routine 1 — Nightly code health check")
    nightly = doc[i:doc.index("## Routine 2 — Weekly deep sweep")]
    weekly = doc[doc.index("## Routine 2 — Weekly deep sweep"):doc.index("## The mechanised part")]
    assert "QB_BROWSER_TESTS=1 python3\n   run_tests.py --browser" in nightly
    assert "python3 -m engine.livecheck --expect" in nightly and "If the cause is in the code, fix it" in nightly
    assert "tests/test_the_live_check_reads_every_part.py" in nightly
    assert "python3 -m engine.livecheck --json" in weekly and "docs/RUN_NEXT.md" in weekly
    assert "test_every_page_opens_clean.py" not in nightly, "the browser files are run whole, not listed"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(fns) - fails} tests passed.")
    sys.exit(1 if fails else 0)
