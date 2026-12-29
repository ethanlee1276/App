"""The weekly refit fits every market of a league, over as many runs as it takes (engine/deepfit, calibrate.py,
29 December 2026).

The NBA's eleven markets take longer to calibrate than the 45 minutes a fitter may have, so the league's run was set
aside every round, and the pieces that fit one market at a time take only a market still on the wide count curve: once
the last was on the narrow one, on 20 December, nothing refitted any of them again. The live check calls them stale
from 6 January. What these hold:

  * the round hands calibrate.py its first day: a market fitted since then is kept, the others are fitted, the oldest
    first, and two nights of a slow box fit all eleven, each once;
  * a market fitted before the round, or on another curve than this run prices, is fitted again;
  * so is one whose recency dial or player memory has changed since: a dial that is cut off goes last, and the
    temperatures fitted before it finished corrected the old one for the week;
  * a market whose correction comes from the books' own lines is not walked: that fit was never stored;
  * a market no run can finish goes last, so the others get theirs; two whole runs with nothing finished set it aside;
  * while a switch waits on the refit the league is fitted in one run, as before, and says nothing of waiting after;
  * the log says how many markets were fitted, before the cut as well.

    python3 tests/test_the_weekly_calibration_carries_on_where_it_stopped.py
"""
import datetime as dt
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import types
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()
for _k in ("QB_NBA_COUNT_SPREAD", "QB_CBB_COUNT_SPREAD", "QB_NBA_SPREAD"):
    os.environ.pop(_k, None)

import calibrate as CLI                                            # noqa: E402
from engine import calibrate as cal, deepfit as D, formfit as FF, playerfit as PF  # noqa: E402
from engine.form import WINDOW_WEIGHTS                             # noqa: E402
from engine.nba import prob as P, switches as W                    # noqa: E402

D.resting_pieces = lambda pieces, today: []
D._late_checks = lambda st, start: False

WED = dt.date(2026, 12, 30)
NBA = {"ast": "2026-12-15", "blk": "2026-12-17", "fg3m": "2026-12-15", "pra": "2026-12-19", "pts": "2026-12-20",
       "pts_ast": "2026-12-20", "pts_reb": "2026-12-19", "reb": "2026-12-15", "reb_ast": "2026-12-19",
       "stl": "2026-12-15", "tov": "2026-12-19"}


class _Stopped(BaseException):
    """The child's time is up."""


def _entry(sport, market, day, **kw):
    share = P.COUNT_SPREAD.get(sport, {}).get(market, 0.0)
    return dict({"temperature": 1.1, "intercept": 0.0, "samples": 900, "market": market, "sport": sport,
                 "fitted_at": day, "basis": "history"}, **({"count_share": share} if share else {}), **kw)


def _store(sport, days, **kw):
    path = Path(tempfile.mkdtemp()) / "calibration.json"
    path.write_text(json.dumps({f"{sport}:{m}": _entry(sport, m, d, **kw) for m, d in days.items()}))
    return path


class _Box:
    """The refit's children on a slow box: ``cost`` minutes a market. calibrate.py's own main runs over a stubbed walk
    and is stopped where the time it was given ends, as the refit stops it."""

    def __init__(self, store, cost, day=WED):
        self.store, self.cost, self.now, self.day, self.walked, self.cmds = store, cost, 1000.0, day, [], []
        CLI.BEGUN_PATH = os.path.join(tempfile.mkdtemp(), "calibrate_begun.json")

    def fit_market(self, conn, market, min_history, min_samples, sport="mlb"):
        self.walked.append(market)
        self.now += 60.0 * (self.cost.get(market, 7) if isinstance(self.cost, dict) else self.cost)
        if self.now > self.until:
            self.now = self.until
            raise _Stopped()
        c = cal.Calibration(temperature=1.2, samples=500, market=market, sport=sport)
        return (c, types.SimpleNamespace(ladder_pairs=[])), None

    def calibrate(self, args):
        keep = (cal.DEFAULT_PATH, cal.save.__defaults__, CLI.fit_market, CLI._db.connect, CLI._dt, sys.argv)
        cal.DEFAULT_PATH, cal.save.__defaults__ = self.store, (self.store,)
        CLI.fit_market, CLI._db.connect = self.fit_market, lambda path: object()
        CLI._dt = types.SimpleNamespace(date=types.SimpleNamespace(today=lambda: self.day))
        sys.argv = ["calibrate.py", *args]
        out, stopped = io.StringIO(), False
        try:
            with redirect_stdout(out):
                CLI.main()
        except _Stopped:
            stopped = True
        finally:
            cal.DEFAULT_PATH, cal.save.__defaults__, CLI.fit_market, CLI._db.connect, CLI._dt, sys.argv = keep
            cal.reset_cache()
        return out.getvalue(), stopped

    def __call__(self, cmd, **kw):
        self.cmds.append(cmd)
        if Path(cmd[1]).name != "calibrate.py":
            self.now += 300.0
            return subprocess.CompletedProcess(cmd, 0, "", "")
        self.until = self.now + kw["timeout"]
        env = {k: v for k, v in (kw.get("env") or {}).items() if k.endswith("COUNT_SPREAD")}
        os.environ.update(env)
        try:
            out, stopped = self.calibrate(cmd[2:])
        finally:
            for k in env:
                os.environ.pop(k, None)
        if stopped:
            raise subprocess.TimeoutExpired(cmd, kw["timeout"], output=out.encode())
        return subprocess.CompletedProcess(cmd, 0, out, "")

    def night(self, path, day, sport="nba"):
        """One run of the round, as the chores start it: its lines."""
        self.day, self.walked = day, []
        keep = (D._row_counts, subprocess.run, time.monotonic, cal.DEFAULT_PATH)
        D._row_counts, cal.DEFAULT_PATH = lambda db="data/history.db": {sport: 250_000}, self.store
        subprocess.run, time.monotonic = self, lambda: self.now
        try:
            return D.run_round(db="unused", state_path=path, today=day, budget_s=D.DEEP_BUDGET_S)
        finally:
            D._row_counts, subprocess.run, time.monotonic, cal.DEFAULT_PATH = keep

    def days(self, sport="nba"):
        return {k.split(":", 1)[1]: v["fitted_at"] for k, v in json.loads(self.store.read_text()).items()
                if k.startswith(sport + ":")}


def _round(start=WED, sport="nba"):
    path = Path(tempfile.mkdtemp()) / "deepfit_state.json"
    path.write_text(json.dumps({"round": start.isoformat(), "left": [sport], "pieces": {}}))
    return path


def _settings(dial=None, memory=None, basis=None):
    """What the two fitters before this one leave behind: ``dial`` a recency setting for each NFL market, ``memory``
    one man's correction for each."""
    rows = {f"nfl:{m}": {"sport": "nfl", "market": m, "adopted": True, "samples": 9000, "r": r,
                         "weights": FF.family(WINDOW_WEIGHTS, r)} for m, r in (dial or {}).items()}
    Path(FF.DEFAULT_PATH).write_text(json.dumps(rows))
    rows = {f"nfl:{m}": dict({"sport": "nfl", "market": m, "adopted": True, "samples": 9000,
                              "players": {"a back": {"mult": x, "games": 40}}}, **({"basis": basis} if basis else {}))
            for m, x in (memory or {}).items()}
    Path(PF.DEFAULT_PATH).write_text(json.dumps(rows))
    FF._cache.clear(), PF._cache.clear()


def _switches(count=True):
    Path(W._path()).unlink(missing_ok=True)
    W._cache.update(key=None, data={})
    if count:
        W.apply_target("count")
        W.apply_target("count_cbb")


def test_two_nights_of_a_slow_box_fit_all_eleven_nba_markets_each_once():
    _switches()
    box, path = _Box(_store("nba", NBA), cost=7), _round()
    first = box.night(path, WED)
    night1 = list(box.walked)
    assert len(night1) == 6 and set(night1[:4]) == {"ast", "fg3m", "reb", "stl"}, ("the oldest first", night1)
    fitted = [m for m, d in box.days().items() if d == WED.isoformat()]
    assert sorted(fitted) == sorted(night1[:5]), ("the five it finished are kept", fitted, night1)
    assert any("5 market(s) fitted and saved before the cut; the last: " in ln for ln in first), first
    second = box.night(path, WED + dt.timedelta(days=1))
    assert not set(box.walked) & set(night1[:5]) and len(box.walked) == 6, box.walked
    assert box.walked[-1] == night1[5], ("the one the first night was stopped in goes last", box.walked)
    assert all(d >= WED.isoformat() for d in box.days().values()), box.days()
    assert any("temperatures — 5 market(s) fitted earlier this round, kept" in ln for ln in second), second
    assert any("temperatures — 6 market(s) fitted and saved" in ln for ln in second), second
    assert not any("switch waits" in ln for ln in first + second), "the board is on the narrow curve already"
    st = json.loads(path.read_text())
    assert st["left"] == [] and st["pieces"]["nba"]["done"] == "2026-12-31", st


def test_only_a_market_fitted_this_round_on_the_same_curve_is_kept():
    _switches()
    days = dict(NBA, ast="2026-12-30", reb="2026-12-31", pts="2026-12-29")
    store = _store("nba", days)
    got = json.loads(store.read_text())
    got["nba:reb"].pop("count_share")                              # fitted this round, on the wide curve
    got["nba:tov"].update(fitted_at="2026-12-31", basis="journal")  # and one the picks' own results fitted
    store.write_text(json.dumps(got))
    box = _Box(store, cost=1, day=dt.date(2027, 1, 1))
    box.until = 1e9
    os.environ["QB_NBA_COUNT_SPREAD"] = "1"
    try:
        out, _ = box.calibrate(["--from-db", "unused", "--sport", "nba", "--resume-after", "2026-12-30"])
        assert sorted(box.walked) == sorted(set(NBA) - {"ast"}), box.walked
        assert out.count(" kept — fitted 2026-12-30, earlier this round") == 1, out
        box.walked = []
        out, _ = box.calibrate(["--from-db", "unused", "--sport", "nba", "--resume-after", "2026-12-30"])
        assert box.walked == [] and "Nothing left to fit this round." in out and "Ingest" not in out, out
        out, _ = box.calibrate(["--from-db", "unused", "--sport", "nba"])
        assert len(box.walked) == 11, "a run by hand fits every market"
    finally:
        os.environ.pop("QB_NBA_COUNT_SPREAD", None)


def test_a_market_whose_dial_or_memory_changed_since_is_fitted_again():
    nfl = CLI.SPORT_MARKETS["nfl"]
    box = _Box(_store("nfl", {}), cost=1)
    box.until = 1e9

    def walked(**kw):
        _settings(**kw)
        box.walked = []
        box.calibrate(["--from-db", "unused", "--sport", "nfl", "--resume-after", WED.isoformat()])
        return box.walked
    try:
        first = dict(dial={"rush_yds": 1.0, "rec_yds": 1.0}, memory={"receptions": 1.05})
        assert walked(**first) == list(nfl) and walked(**first) == [], "fitted once, and kept"
        later = dict(dial={"rush_yds": 0.8, "rec_yds": 1.0}, memory={"receptions": 1.09})
        assert sorted(walked(**later)) == ["receptions", "rush_yds"], box.walked
        assert walked(**later) == [], "and those two are kept in their turn"
        assert walked(dial=later["dial"]) == ["receptions"], "a memory that is no longer adopted is a change too"
        # A memory the picks' own results keep is written again as they settle: no market is begun again for it.
        assert walked(dial=later["dial"], memory={"receptions": 1.07}, basis="journal-mae") == [], box.walked
        assert "shaped_by" not in json.loads(box.store.read_text())["nfl:pass_yds"], "nothing shapes it: no mark"
    finally:
        _settings()


def test_the_round_that_finishes_its_dial_last_fits_what_the_dial_changed_again():
    class _LateDial(_Box):
        def __call__(self, cmd, **kw):
            script = Path(cmd[1]).name
            if script == "formfit.py" and self.day == WED:
                self.now += kw["timeout"]
                raise subprocess.TimeoutExpired(cmd, kw["timeout"], output=b"")
            if script == "formfit.py":
                _settings(dial={"rush_yds": 0.8, "rec_yds": 1.0})
            if script == "calibrate.py":
                return super().__call__(cmd, **kw)
            self.now += 30.0
            return subprocess.CompletedProcess(cmd, 0, "", "")
    try:
        _settings(dial={"rush_yds": 1.0, "rec_yds": 1.0})
        box, path = _LateDial(_store("nfl", {}), cost=0.2), _round(sport="nfl")
        box.night(path, WED, sport="nfl")
        assert sorted(box.walked) == sorted(CLI.SPORT_MARKETS["nfl"]), ("on the old dial, while it is owed", box.walked)
        assert json.loads(path.read_text())["left"] == ["nfl"]
        lines = box.night(path, WED + dt.timedelta(days=1), sport="nfl")
        assert box.walked == ["rush_yds"], ("only the market the dial changed", box.walked)
        assert json.loads(path.read_text())["left"] == [], lines
        assert json.loads(box.store.read_text())["nfl:rush_yds"]["shaped_by"] == CLI._shaped_by("nfl", "rush_yds")
    finally:
        _settings()


def test_a_market_the_books_lines_decide_is_not_walked():
    store = _store("nfl", {"rush_yds": "2026-12-01", "rec_yds": "2026-12-01", "receptions": "2026-12-01"},
                   basis="book")
    before = json.loads(store.read_text())
    box = _Box(store, cost=1)
    box.until = 1e9
    out, _ = box.calibrate(["--from-db", "unused", "--sport", "nfl", "--resume-after", "2026-12-30"])
    want = [m for m in CLI.SPORT_MARKETS["nfl"] if f"nfl:{m}" not in before]
    assert want and box.walked == want, box.walked
    assert out.count("kept — the books' own lines have the last word on it") == 3, out
    after = json.loads(store.read_text())
    assert {k: after[k] for k in before} == before, "their stored corrections are as they were"


def test_a_market_no_run_can_finish_goes_last_and_two_stalls_set_it_aside():
    _switches()
    box, path = _Box(_store("nba", NBA), cost={"ast": 60}), _round()
    walks, said, day = [], [], WED
    while json.loads(path.read_text())["left"] and len(walks) < 12:
        said += box.night(path, day)
        walks.append(list(box.walked))
        day += dt.timedelta(days=1)
    assert [m for m, d in box.days().items() if d < WED.isoformat()] == ["ast"], ("the others are fitted", box.days())
    assert walks[0][-1] == "ast" and "ast" not in walks[1] and walks[2][-1] == "ast", walks
    stalls = [ln for ln in said if "kept no market it had not kept before — stalled" in ln]
    assert len(stalls) == D.STALLS_TO_SET_ASIDE and walks[-3:-1] == [["ast"], ["ast"]], (stalls, walks)
    e = json.loads(path.read_text())["pieces"]["nba"]
    assert e["done"] and "stalled" not in e, e


def test_a_refit_a_switch_waits_on_is_one_run_as_before():
    _switches(count=False)
    box, path = _Box(_store("nba", NBA), cost=7), _round()
    lines = box.night(path, WED)
    assert all("--resume-after" not in c for c in box.cmds if c[1] == "calibrate.py"), box.cmds
    assert set(box.days().values()) == set(NBA.values()), "nothing is saved for a curve the board is not on"
    assert not W.is_on("count") and any("count switch waits" in ln for ln in lines), lines
    lines = box.night(path, WED + dt.timedelta(days=1))
    assert any("temperatures: ran the whole 45 min a fitter may have and did not finish" in ln for ln in lines), lines
    assert json.loads(path.read_text())["left"] == [], "set aside for the round, as it was"
    today = dt.date.today()                                        # the switch asks for corrections fitted today
    fast = _Box(_store("nba", NBA), cost=2)
    lines = fast.night(_round(D.round_start(today)), today)
    assert W.is_on("count") and any("narrower count curve" in ln for ln in lines), lines
    assert set(fast.days().values()) == {today.isoformat()}, fast.days()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
