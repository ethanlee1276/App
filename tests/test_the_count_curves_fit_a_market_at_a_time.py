"""The count curves are fitted a market at a time, threes first, so the narrow curve reaches the board market by
market without waiting for the NBA's whole refit (engine/deepfit.COUNT_FITS, 14 December 2026).

The owner: "we also don't have player 3 points made on the game report either so fix that". On the NBA board of 14
December the books quoted 114 players' threes on both sides and 15 reached Most Likely; every skip was "model and
market disagree", the threes priced on the wide count curve. The narrower curve (step AKN, measured better for
threes every season) waits on a calibration fitted on it, and the NBA's whole refit finished on 11 December without
one. The count piece fits each count market's calibration on the narrow curve in its own child, threes first,
keeps what it fitted when a run ends part-way, tries a market calibrate.py cannot fit once a round, and throws the
league's count switch with its first market; the board then prices each market narrow only where its own
calibration carries the stamp.

    python3 tests/test_the_count_curves_fit_a_market_at_a_time.py
"""
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()
for _k in ("QB_NBA_COUNT_SPREAD", "QB_CBB_COUNT_SPREAD", "QB_NBA_SPREAD"):
    os.environ.pop(_k, None)

from engine import calibrate, deepfit as D, hoops                      # noqa: E402
from engine.nba import prob as P, switches as W                       # noqa: E402

NBA = replace(hoops.NBA, sd_cv=dict(hoops.NBA.sd_cv, reb=0.771, ast=0.981, fg3m=1.072, stl=1.218, blk=1.265,
                                    tov=1.067))
ROUND = "2026-12-09"
TODAY = dt.date.today().isoformat()


def _fresh():
    """Every NBA and college count market's calibration fitted on 17 October on the wide curve (no stamp), the
    switches off, no piece memory."""
    for k in ("QB_NBA_COUNT_SPREAD", "QB_CBB_COUNT_SPREAD"):
        os.environ.pop(k, None)
    Path(W._path()).unlink(missing_ok=True)
    W._cache.update(key=None, data={})
    D.COUNT_FIT_STATE = os.path.join(tempfile.mkdtemp(), "countfit_state.json")
    stored = {}
    for league in ("nba", "cbb"):
        for m in P.COUNT_SPREAD[league]:
            stored[f"{league}:{m}"] = {"temperature": 1.0, "intercept": 0.0, "samples": 5000, "market": m,
                                       "sport": league, "fitted_at": "2026-10-17", "basis": "history"}
    Path(calibrate.DEFAULT_PATH).parent.mkdir(parents=True, exist_ok=True)
    Path(calibrate.DEFAULT_PATH).write_text(json.dumps(stored))
    calibrate.reset_cache()


def _stamp(league, m):
    """What calibrate.py --market leaves behind with the count setting on: the market fitted today, stamped."""
    path = Path(calibrate.DEFAULT_PATH)
    stored = json.loads(path.read_text())
    stored[f"{league}:{m}"] = {"temperature": 0.97, "intercept": 0.0, "samples": 5000, "market": m, "sport": league,
                               "fitted_at": TODAY, "basis": "history", "count_share": P.COUNT_SPREAD[league][m]}
    path.write_text(json.dumps(stored))


class _Done:
    def __init__(self, out="", err="", rc=0):
        self.stdout, self.stderr, self.returncode = out, err, rc


class _Box:
    """calibrate.py, one market a child: each takes ``each`` seconds of a clock it moves, honours its timeout, and
    writes its market's stamped fit unless told not to."""

    def __init__(self, each=300.0, write=True, slow=(), refuse=()):
        self.t, self.each, self.write, self.slow, self.refuse, self.seen = 1000.0, each, write, set(slow), \
            set(refuse), []

    def clock(self):
        return self.t

    def run(self, cmd, cwd=None, capture_output=None, text=None, timeout=None, env=None):
        league, m = cmd[cmd.index("--sport") + 1], cmd[cmd.index("--market") + 1]
        assert cmd[1] == "calibrate.py" and "--from-db" in cmd, cmd
        self.seen.append((league, m, (env or {}).get(W.ENV["count"]), timeout))
        took = 50 * self.each if m in self.slow else self.each
        if took > timeout:
            self.t += timeout
            raise subprocess.TimeoutExpired(cmd, timeout)
        self.t += took
        if m in self.refuse or not self.write:
            return _Done(f"  {m:16} skipped — no player history in the DB for this market\n")
        _stamp(league, m)
        return _Done(f"  {m:16}  5000 settled   Brier 0.2400 → 0.2380   T = 0.97  bias = +0.00\n")


def test_threes_first_a_child_each_on_the_narrow_curve_and_the_switch_follows_the_first():
    _fresh()
    box = _Box(each=300)
    lines, finished = D._run_count_fit("nba_count", "data/history.db", deadline=box.t + 1000, round_of=ROUND,
                                       run=box.run, clock=box.clock)
    assert [m for _l, m, _e, _t in box.seen] == ["fg3m", "reb", "ast", "stl"], box.seen
    assert all(e == "1" for _l, _m, e, _t in box.seen), "each child fits on the narrow curve"
    assert [t for _l, _m, _e, t in box.seen] == [1000, 700, 400, 100], "each bounded by the run's time left"
    assert not finished and lines[-1].startswith("deep refit: nba_count — stl still running after 2 min; stl, blk,"), \
        lines
    assert any("fg3m fitted on the narrow curve" in ln for ln in lines) and any("switched ON" in ln for ln in lines)
    assert W.is_on("count"), "thrown with the first market fitted"
    calibrate.reset_cache()
    assert P.count_share("fg3m", NBA) == P.COUNT_SPREAD["nba"]["fg3m"], "threes: the narrow curve"
    assert P.count_share("stl", NBA) is None, "steals: not fitted yet, the curve it was calibrated on"
    want = round(P.p_over_negbin(2.2, 1.5, NBA.sd_cv["fg3m"] * P.COUNT_SPREAD["nba"]["fg3m"]), 4)
    assert P.p_over("fg3m", 2.2, 1.5, NBA) == want
    assert P.p_over("stl", 1.2, 1.5, NBA) == round(P.p_over_negbin(1.2, 1.5, NBA.sd_cv["stl"]), 4)
    # The next run picks up where this one stopped.
    box.seen.clear()
    lines, finished = D._run_count_fit("nba_count", "data/history.db", deadline=None, round_of=ROUND,
                                       run=box.run, clock=box.clock)
    assert finished and [m for _l, m, _e, _t in box.seen] == ["stl", "blk", "reb_ast", "tov", "pra", "pts_reb",
                                                              "pts_ast", "pts"], box.seen
    assert D.count_store("nba")["off_curve"] == [], "every NBA count market on the narrow curve"
    box.seen.clear()
    lines, finished = D._run_count_fit("nba_count", "data/history.db", round_of=ROUND, run=box.run, clock=box.clock)
    assert finished and not box.seen and "carries the narrow curve's stamp" in lines[0], lines


def test_a_market_it_cannot_fit_is_tried_once_a_round_and_one_too_long_is_set_aside():
    _fresh()
    box = _Box(each=60, refuse={"tov"}, slow={"blk"})
    lines, finished = D._run_count_fit("nba_count", "x.db", round_of=ROUND, run=box.run, clock=box.clock)
    assert finished, lines
    assert any(ln.startswith("⚠️  nba_count: tov — no calibration written on the narrow curve (tov") and
               "skipped — no player history" in ln for ln in lines), lines
    assert any("blk ran the whole 45 min a market may have and did not finish" in ln for ln in lines), lines
    assert set(D.count_store("nba")["off_curve"]) == {"tov", "blk"}
    box.seen.clear()
    lines, finished = D._run_count_fit("nba_count", "x.db", round_of=ROUND, run=box.run, clock=box.clock)
    assert finished and not box.seen and "or was tried this round (blk, tov)" in lines[0], lines
    # A new round tries them again.
    D._run_count_fit("nba_count", "x.db", round_of="2026-12-16", run=box.run, clock=box.clock)
    assert [m for _l, m, _e, _t in box.seen] == ["blk", "tov"], box.seen


def test_a_setting_on_the_box_decides_and_nothing_is_fitted():
    _fresh()
    box = _Box()
    os.environ["QB_NBA_COUNT_SPREAD"] = "0"
    try:
        lines, finished = D._run_count_fit("nba_count", "x.db", round_of=ROUND, run=box.run, clock=box.clock)
    finally:
        os.environ.pop("QB_NBA_COUNT_SPREAD", None)
    assert finished and not box.seen and "nothing to fit" in lines[0], lines


def test_the_round_under_way_takes_it_before_the_nbas_fitters_once():
    _fresh()
    # College's count markets already on the narrow curve: this reads the NBA's piece alone (college's own,
    # cbb_count, has tests/test_college_count_curves_fit_a_market_at_a_time.py).
    for m in P.COUNT_SPREAD["cbb"]:
        _stamp("cbb", m)
    st = {"round": ROUND, "left": ["nfl", "cfb", "nba", "cbb", "nfl_props"], "pieces": {}}
    assert D._late_count_fits(st, ROUND) is True
    assert st["left"] == ["nfl", "cfb", "nba_count", "nba", "cbb", "nfl_props"], st["left"]
    assert D._late_count_fits(st, ROUND) is False, "not twice"
    st = {"round": ROUND, "left": ["cfb"], "pieces": {"nba_count": {"done": "2026-12-10"}}}
    assert D._late_count_fits(st, ROUND) is False, "done this round"
    st = {"round": ROUND, "left": ["cfb"], "pieces": {}}
    assert D._late_count_fits(st, ROUND) is True and st["left"] == ["nba_count", "cfb"], "first, with no NBA owed"
    for m in P.COUNT_SPREAD["nba"]:
        _stamp("nba", m)
    st = {"round": ROUND, "left": ["nba"], "pieces": {}}
    assert D._late_count_fits(st, ROUND) is False, "nothing off the narrow curve: nothing owed"


def test_a_new_round_owes_it_its_place_and_its_runner():
    _fresh()
    got = D.round_pieces({}, {"nba": 9000, "nfl": 9000})
    assert got.index("nba_count") == got.index("nba") - 1 and got.index("nba_count") > got.index("nba_rates"), got
    assert D.PREREQS["nba_count"] == tuple(D.NBA_CHECKS) and D._piece_sports("nba_count") == ("nba",)
    assert D.PIECE_ORDER.index("nba_count") == D.PIECE_ORDER.index("nba") - 1
    src = (ROOT / "engine" / "deepfit.py").read_text(encoding="utf-8")
    assert "if piece in COUNT_FITS:\n        return _run_count_fit(piece, db, deadline, say, round_of=round_of)" in src
    assert "if p not in rows and p not in COUNT_FITS:" in src, "a part-way count piece keeps its markets"
    # The control: with every count market stamped, a new round owes no count piece.
    for m in P.COUNT_SPREAD["nba"]:
        _stamp("nba", m)
    assert "nba_count" not in D.round_pieces({}, {"nba": 9000})


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
