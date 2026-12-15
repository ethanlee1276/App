"""College basketball's count curves are fitted a market at a time, assists first, like the NBA's
(engine/deepfit.COUNT_FITS "cbb_count", 15 December 2026).

The owner: "we wanna make sure the game reports and parlays and sgpx are elite and winning". College's count switch
never went on: every college market's calibration was still dated 29 November on 15 December, the refit of 10
December wrote none, and assists, threes, points and PRA sat off the narrow curve, so the switch waited on a whole
college refit that has not written a calibration since. College assists were the report tickets' best legs and the
ones we under-said most (42 of 49 on the three- and two-leg tickets against about 59% said; 8 of 8 on SGPX).

The college piece fits each of college's count markets on the narrow curve in its own child, assists first, throws
college's switch (not the NBA's) with its first market, and the board prices each college market narrow only where
its own calibration carries the stamp. It joins the round before college's own fitters.

    python3 tests/test_college_count_curves_fit_a_market_at_a_time.py
"""
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()
for _k in ("QB_NBA_COUNT_SPREAD", "QB_CBB_COUNT_SPREAD", "QB_NBA_SPREAD"):
    os.environ.pop(_k, None)

from engine import calibrate, deepfit as D, hoops                      # noqa: E402
from engine.nba import prob as P, switches as W                       # noqa: E402

CBB = hoops.CBB
ROUND = "2026-12-09"
TODAY = dt.date.today().isoformat()


def _fresh():
    """Every NBA and college count market's calibration fitted on 29 November on the wide curve (no stamp), the
    switches off, no piece memory."""
    for k in ("QB_NBA_COUNT_SPREAD", "QB_CBB_COUNT_SPREAD", "QB_NBA_SPREAD"):
        os.environ.pop(k, None)
    Path(W._path()).unlink(missing_ok=True)
    W._cache.update(key=None, data={})
    D.COUNT_FIT_STATE = os.path.join(tempfile.mkdtemp(), "countfit_state.json")
    stored = {}
    for league in ("nba", "cbb"):
        for m in P.COUNT_SPREAD[league]:
            stored[f"{league}:{m}"] = {"temperature": 1.0, "intercept": 0.0, "samples": 5000, "market": m,
                                       "sport": league, "fitted_at": "2026-11-29", "basis": "history"}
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
    writes its market's stamped fit."""

    def __init__(self, each=300.0):
        self.t, self.each, self.seen = 1000.0, each, []

    def clock(self):
        return self.t

    def run(self, cmd, cwd=None, capture_output=None, text=None, timeout=None, env=None):
        league, m = cmd[cmd.index("--sport") + 1], cmd[cmd.index("--market") + 1]
        assert cmd[1] == "calibrate.py" and "--from-db" in cmd, cmd
        env = env or {}
        self.seen.append((league, m, env.get(W.ENV["count_cbb"]), env.get(W.ENV["count"])))
        if self.each > timeout:
            self.t += timeout
            raise subprocess.TimeoutExpired(cmd, timeout)
        self.t += self.each
        _stamp(league, m)
        return _Done(f"  {m:16}  5000 settled   Brier 0.2400 → 0.2380   T = 0.97  bias = +0.00\n")


def test_assists_first_a_child_each_on_colleges_narrow_curve_and_colleges_switch_follows():
    _fresh()
    wide_ast = P.p_over("ast", 3.4, 4.5, CBB)
    wide_pts = P.p_over("pts", 14.2, 15.5, CBB)
    assert wide_ast == round(P.p_over_negbin(3.4, 4.5, CBB.sd_cv["ast"]), 4), "before: the wide curve"
    box = _Box(each=300)
    lines, finished = D._run_count_fit("cbb_count", "data/history.db", deadline=box.t + 700, round_of=ROUND,
                                       run=box.run, clock=box.clock)
    assert [(lg, m) for lg, m, _c, _n in box.seen] == [("cbb", "ast"), ("cbb", "fg3m"), ("cbb", "pts")], box.seen
    assert all(c == "1" for _l, _m, c, _n in box.seen), "each child fits on college's narrow curve"
    assert all(n is None for _l, _m, _c, n in box.seen), "the NBA's setting is not touched"
    assert not finished and lines[-1].startswith("deep refit: cbb_count — pts still running"), lines
    assert any("ast fitted on the narrow curve" in ln for ln in lines), lines
    assert any(ln.startswith("College basketball count_cbb: switched ON") for ln in lines), lines
    assert W.is_on("count_cbb") and not W.is_on("count"), "college's switch thrown, the NBA's left where it was"
    calibrate.reset_cache()
    assert P.count_share("ast", CBB) == P.COUNT_SPREAD["cbb"]["ast"] == 0.5, "assists: the narrow curve"
    assert P.count_share("fg3m", CBB) == P.COUNT_SPREAD["cbb"]["fg3m"], "threes: the narrow curve"
    assert P.count_share("pts", CBB) is None, "points: not fitted yet, the curve it was calibrated on"
    narrow = round(P.p_over_negbin(3.4, 4.5, CBB.sd_cv["ast"] * 0.5), 4)
    assert P.p_over("ast", 3.4, 4.5, CBB) == narrow
    assert 1 - narrow > 1 - wide_ast, "an under well clear of the line reads likelier on the narrow curve"
    assert P.p_over("pts", 14.2, 15.5, CBB) == wide_pts, "points price as they did until their own fit"
    # The next run picks up where this one stopped, and every college count market ends on the narrow curve.
    box.seen.clear()
    lines, finished = D._run_count_fit("cbb_count", "data/history.db", deadline=None, round_of=ROUND,
                                       run=box.run, clock=box.clock)
    assert finished and [m for _l, m, _c, _n in box.seen] == ["pts", "pra"], box.seen
    assert D.count_store("cbb")["off_curve"] == [], "every college count market on the narrow curve"
    assert D.count_store("nba")["off_curve"], "the NBA's are its own piece's"


def test_the_round_under_way_takes_it_before_colleges_own_fitters_once():
    _fresh()
    for m in P.COUNT_SPREAD["nba"]:
        _stamp("nba", m)
    st = {"round": ROUND, "left": ["nfl", "cfb", "nba", "cbb", "nfl_props"], "pieces": {}}
    assert D._late_count_fits(st, ROUND) is True
    assert st["left"] == ["nfl", "cfb", "nba", "cbb_count", "cbb", "nfl_props"], st["left"]
    assert D._late_count_fits(st, ROUND) is False, "not twice"
    st = {"round": ROUND, "left": ["nfl"], "pieces": {"cbb_count": {"done": "2026-12-16"}}}
    assert D._late_count_fits(st, ROUND) is False, "done this round"
    st = {"round": ROUND, "left": ["nfl", "nfl_props"], "pieces": {}}
    assert D._late_count_fits(st, ROUND) is True and st["left"] == ["cbb_count", "nfl", "nfl_props"], \
        "college's own refit done this round: first"
    for m in P.COUNT_SPREAD["cbb"]:
        _stamp("cbb", m)
    st = {"round": ROUND, "left": ["cbb"], "pieces": {}}
    assert D._late_count_fits(st, ROUND) is False, "nothing off the narrow curve: nothing owed"


def test_a_new_round_owes_it_right_before_college_and_it_runs_as_a_count_piece():
    _fresh()
    got = D.round_pieces({}, {"cbb": 9000, "nba": 9000, "nfl": 9000})
    assert got.index("cbb_count") == got.index("cbb") - 1, got
    assert got.index("nba_count") == got.index("nba") - 1, got
    assert D._piece_sports("cbb_count") == ("cbb",) and "cbb_count" not in D.PREREQS
    # Every count piece sits right before its league in the round's own order (stalest first breaks ties by it).
    for piece, (league, _markets) in D.COUNT_FITS.items():
        assert D.PIECE_ORDER.index(piece) == D.PIECE_ORDER.index(league) - 1, (piece, D.PIECE_ORDER)
    assert D.COUNT_FITS["cbb_count"] == ("cbb", ("ast", "fg3m", "pts", "pra")), "assists first, then threes"
    assert set(D.COUNT_FITS["cbb_count"][1]) == set(P.COUNT_SPREAD["cbb"]), "every college count market"
    # The control: with every college count market stamped, a new round owes no college count piece.
    for m in P.COUNT_SPREAD["cbb"]:
        _stamp("cbb", m)
    assert "cbb_count" not in D.round_pieces({}, {"cbb": 9000})


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
