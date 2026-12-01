"""The count curves tighten around our number, once a refit has fitted on them (steps AKN, AKO, 1 December 2026).

Rebounds, assists, threes, steals, blocks and turnovers ride a negative binomial whose spread is the league's fitted
CV: each player's game-to-game spread over his average. Around the board's own number the night is far tighter, and
at the measured share of that spread (`prob.COUNT_SPREAD`) the main line read closer in every season. The stored
calibration was fitted on the wide curve, and the narrow curve through it read worse than today's board, so each
league's switch (`count`, `count_cbb` in engine/nba/switches) goes on only after that league's weekly refit has
fitted its calibration on the narrow curve and run clean.

    python3 tests/test_count_curves_tighten_after_their_refit.py
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()
for _k in ("QB_NBA_COUNT_SPREAD", "QB_CBB_COUNT_SPREAD", "QB_NBA_SPREAD"):
    os.environ.pop(_k, None)

from dataclasses import replace                             # noqa: E402

from engine import hoops                                    # noqa: E402
from engine.nba import prob as P, switches as W              # noqa: E402

#: The spreads the live build fits (engine/hoops_fit), wide enough that the count curve is past its Poisson floor.
NBA = replace(hoops.NBA, sd_cv=dict(hoops.NBA.sd_cv, reb=0.771, ast=0.981, fg3m=1.072, stl=1.218, blk=1.265,
                                    tov=1.067))
CBB = replace(hoops.CBB, sd_cv=dict(hoops.CBB.sd_cv, reb=0.767, ast=1.021, fg3m=1.095))


def _fresh():
    os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()
    for k in ("QB_NBA_COUNT_SPREAD", "QB_CBB_COUNT_SPREAD", "QB_NBA_SPREAD"):
        os.environ.pop(k, None)
    from engine import calibrate
    Path(calibrate.DEFAULT_PATH).unlink(missing_ok=True)
    calibrate.reset_cache()


def _store_fitted_today(sport, marked=True):
    """What calibrate.py leaves behind: each count market's correction, fitted today, stamped with the count curve's
    share its walk priced (``marked``)."""
    import datetime as dt
    import json
    from engine import calibrate
    path = Path(calibrate.DEFAULT_PATH)
    stored = json.loads(path.read_text()) if path.is_file() else {}
    for m, k in P.COUNT_SPREAD[sport].items():
        stored[f"{sport}:{m}"] = {"temperature": 1.0, "intercept": 0.0, "samples": 5000, "market": m,
                                  "sport": sport, "fitted_at": dt.date.today().isoformat(), "basis": "history",
                                  **({"count_share": k} if marked else {})}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stored))


def _wide(stat, mu, line, tune):
    return round(P.p_over_negbin(mu, line, tune.sd_cv[stat]), 4)


def test_measured_for_the_nba_and_college_only():
    assert set(P.COUNT_SPREAD) == {"nba", "cbb"} and P.COUNT_SWITCH == {"nba": "count", "cbb": "count_cbb"}
    for league, table in P.COUNT_SPREAD.items():
        assert table, league
        for stat, k in table.items():
            assert 0.0 < k < 1.0, (league, stat, k)
    # The NBA's counts (AKN) and its points and combos (AKO); college's assists, threes and points.
    assert set(P.COUNT_SPREAD["nba"]) == {"reb", "ast", "fg3m", "stl", "blk", "tov",
                                          "pts", "pra", "pts_reb", "pts_ast", "reb_ast"}
    assert set(P.COUNT_SPREAD["cbb"]) == {"ast", "fg3m", "pts", "pra"}, "college's rebounds keep the fitted spread"


def test_until_a_refit_throws_the_switch_the_board_prices_as_before():
    _fresh()
    for league, tune in (("nba", NBA), ("cbb", CBB)):
        for stat in P.COUNT_SPREAD[league]:
            assert P.count_share(stat, tune) is None, (league, stat)
            if stat in P.DISCRETE:
                assert P.p_over(stat, 6.0, 5.5, tune) == _wide(stat, 6.0, 5.5, tune), (league, stat)
            else:
                want = round(P.p_over_normal(20.0, 19.5, P.sd_for(stat, 20.0, tune)), 4)
                assert P.p_over(stat, 20.0, 19.5, tune) == want, (league, stat)
    assert not W.is_on("count") and not W.is_on("count_cbb")
    assert W.target("count") is True and W.target("count_cbb") is True, "measured: the refit fits on the narrow curve"


def test_the_refits_setting_prices_the_narrow_curve():
    _fresh()
    os.environ["QB_NBA_COUNT_SPREAD"] = "1"
    try:
        for stat, k in P.COUNT_SPREAD["nba"].items():
            assert P.count_share(stat, NBA) == k
            want = round(P.p_over_negbin(6.0, 5.5, NBA.sd_cv[stat] * k), 4)
            assert P.p_over(stat, 6.0, 5.5, NBA) == want, stat
        stat = next(iter(P.COUNT_SPREAD["cbb"]))
        assert P.count_share(stat, CBB) is None, "college reads its own switch"
        # Points and the combos ride the count curve too (AKO), above any line.
        for stat, mu, line in (("pts", 20.0, 19.5), ("pts", 31.0, 33.5), ("pra", 36.0, 34.5)):
            want = round(P.p_over_negbin(mu, line, NBA.sd_cv[stat] * P.COUNT_SPREAD["nba"][stat]), 4)
            assert P.p_over(stat, mu, line, NBA) == want, stat
        assert P.p_over("pts", 20.0, 19.5, CBB) == round(
            P.p_over_normal(20.0, 19.5, P.sd_for("pts", 20.0, CBB)), 4), "college's points wait for college's refit"
        assert W.target("count") is None, "a setting on the box decides, and nothing fits against it"
    finally:
        os.environ.pop("QB_NBA_COUNT_SPREAD", None)


def test_a_clean_refit_throws_it_and_the_board_follows_its_stamped_corrections():
    from engine import calibrate
    _fresh()
    assert "narrower count curve" in W.apply_target("count")
    assert W.is_on("count") and W.apply_target("count") == ""
    stat, k = next(iter(P.COUNT_SPREAD["nba"].items()))
    assert P.count_share(stat, NBA) is None, "no correction fitted on the narrow curve loaded: the wide curve"
    _store_fitted_today("nba")
    assert P.count_share(stat, NBA) is None, "a process keeps the corrections it loaded, and their curve"
    calibrate.reset_cache()
    assert P.count_share(stat, NBA) == k and calibrate.count_share_for("nba", stat) == k
    assert P.p_over(stat, 6.0, 5.5, NBA) != _wide(stat, 6.0, 5.5, NBA)
    assert not W.is_on("count_cbb"), "each league's own refit throws its own"
    os.environ["QB_NBA_COUNT_SPREAD"] = "0"
    try:
        assert P.count_share(stat, NBA) is None, "the box's setting still wins"
    finally:
        os.environ.pop("QB_NBA_COUNT_SPREAD", None)


def test_the_projection_following_spread_is_left_alone():
    _fresh()
    W.apply_target("count")
    os.environ["QB_NBA_SPREAD"] = "1"
    try:
        stat = next(s for s in P.COUNT_SPREAD["nba"] if (NBA.sd_power or {}).get(s))
        psd = P._power_sd(stat, 6.0, NBA)
        assert psd is not None
        assert P.p_over(stat, 6.0, 5.5, NBA) == round(P.p_over_negbin(6.0, 5.5, psd / 6.0), 4)
    except StopIteration:
        pass
    finally:
        os.environ.pop("QB_NBA_SPREAD", None)


class _Done:
    def __init__(self, code=0):
        self.returncode, self.stdout, self.stderr = code, "", ""


def _refit(sport, code_for, skip=(), stores=True, marked=True):
    import subprocess
    import time
    from engine import deepfit as D
    seen, keep = [], subprocess.run

    def fake(cmd, **kw):
        env = kw.get("env") or {}
        seen.append((cmd[1], env.get("QB_NBA_COUNT_SPREAD"), env.get("QB_CBB_COUNT_SPREAD")))
        code = code_for(cmd)
        if cmd[1] == "calibrate.py" and code == 0 and stores:
            _store_fitted_today(sport, marked)
        return _Done(code)
    subprocess.run = fake
    try:
        lines, finished = D._refit_sport(sport, deadline=time.monotonic() + 3000, skip=skip)
    finally:
        subprocess.run = keep
    return seen, lines, finished


def test_each_leagues_refit_fits_on_the_narrow_curve_and_only_a_clean_one_throws_it():
    _fresh()
    seen, _lines, _f = _refit("nba", lambda cmd: 1 if cmd[1] == "calibrate.py" else 0)
    assert seen and all(n == "1" for _s, n, _c in seen), seen
    assert not W.is_on("count"), "a refit that did not run clean throws nothing"
    seen, lines, finished = _refit("nba", lambda cmd: 0)
    assert finished and W.is_on("count") and any("narrower count curve" in ln for ln in lines), lines
    assert not W.is_on("count_cbb")
    seen, lines, finished = _refit("cbb", lambda cmd: 0)
    assert seen and all(c == "1" for _s, _n, c in seen) and W.is_on("count_cbb"), seen
    _fresh()
    seen, lines, finished = _refit("nba", lambda cmd: 0, stores=False)
    assert finished and not W.is_on("count") and any("no calibration fitted today" in ln for ln in lines), \
        "a calibration run that stored nothing for the counts throws nothing"
    _fresh()
    seen, lines, finished = _refit("nba", lambda cmd: 0, marked=False)
    assert finished and not W.is_on("count"), "corrections fitted today on the wide curve throw nothing"
    _fresh()
    _store_fitted_today("nba")
    seen, lines, finished = _refit("nba", lambda cmd: 0, skip=("temperatures",))
    assert finished and "calibrate.py" not in [c for c, _n, _b in seen] and not W.is_on("count"), \
        "a calibration fitted earlier in the round (maybe on the wide curve) throws nothing"
    assert any("switch waits" in ln for ln in lines), lines
    _fresh()
    os.environ["QB_NBA_COUNT_SPREAD"] = "0"
    try:
        seen, _lines, _f = _refit("nba", lambda cmd: 0)
    finally:
        os.environ.pop("QB_NBA_COUNT_SPREAD", None)
    assert all(n in (None, "0") for _s, n, _c in seen) and not W.entry("count").get("on"), \
        "the box's setting: the fitters read it, nothing is thrown"


def test_calibrate_stamps_the_count_curve_its_walk_priced():
    import importlib
    sys.path.insert(0, str(ROOT))
    script = importlib.import_module("calibrate")
    from engine import calibrate as cal
    _fresh()
    assert script._count_share("nba", "reb") == 0.0 and script._count_share("nfl", "receptions") == 0.0
    os.environ["QB_NBA_COUNT_SPREAD"] = "1"
    try:
        assert script._count_share("nba", "reb") == P.COUNT_SPREAD["nba"]["reb"]
        assert script._count_share("nba", "pts") == P.COUNT_SPREAD["nba"]["pts"], "points too (AKO)"
        assert script._count_share("cbb", "ast") == 0.0, "college reads its own switch"
        assert script._count_share("wnba", "reb") == 0.0
    finally:
        os.environ.pop("QB_NBA_COUNT_SPREAD", None)
    c = cal.Calibration(temperature=1.1, market="reb", sport="nba")
    assert "count_share" not in c.to_dict(), "an entry fitted on the fitted spread reads as before"
    c.count_share = 0.4
    assert c.to_dict()["count_share"] == 0.4
    src = (ROOT / "calibrate.py").read_text(encoding="utf-8")
    assert "c.count_share = _count_share(sport, market)" in src and "lc.count_share = c.count_share" in src


def test_the_refit_fits_on_the_narrow_curve_and_the_heartbeat_shows_it():
    src = (ROOT / "engine" / "deepfit.py").read_text(encoding="utf-8")
    assert 'count = {"nba": "count", "cbb": "count_cbb"}.get(sport)' in src
    assert "switches.ENV[count]" in src and "for name in held:" in src
    _fresh()
    import launch
    pub = launch._nba_switches_public()
    assert pub["count"]["on"] is False and pub["count_cbb"]["on"] is False, pub


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
