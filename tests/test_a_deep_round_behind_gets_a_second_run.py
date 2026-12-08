"""A deep refit round that has fallen behind its week gets a second run in the day (8 December 2026).

Ethan: the scheduled jobs "say some shit didn't run or something's not working, but it didn't fix it". The deep
refit's round of 2 December still owed the NFL, college football, the NBA, college basketball and the NFL's props on
the 8th: one fifty-minute run a night on a one-processor box at load 3, and college basketball's fitters alone outran
a night's run. The owner's desk calls a sport late at fifteen days.

What is held here (engine/deepfit.behind, engine/maintenance.maybe_deep_catchup):
  * a round CATCHUP_AFTER_DAYS old that still owes a piece not at rest is behind; a fresh round, one owing nothing,
    or one owing only pieces at rest is not;
  * once the night's own run has started, a round behind gets one more run that day, in DEEP_CATCHUP_HOURS only,
    never into a restart and never beside a heavy weekly job (the night's own run still going is one), once a day;
  * every cycle after the chores asks, as it asks for the Sim Games' maps.

Run directly: `python3 tests/test_a_deep_round_behind_gets_a_second_run.py`
"""
import datetime as dt
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import deepfit as D                                    # noqa: E402
from engine import maintenance as M                                # noqa: E402

MONDAY = dt.date(2026, 12, 7)


def _round(where, start, left):
    p = os.path.join(where, "deepfit_state.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump({"round": start, "left": left, "pieces": {}}, fh)
    return p


def test_a_round_is_behind_once_it_is_days_old_and_owes_a_sport():
    keep = D.resting_pieces
    try:
        D.resting_pieces = lambda pieces, today: [p for p in pieces if p in ("mlb", "wnba")]
        with tempfile.TemporaryDirectory() as d:
            p = _round(d, "2026-12-02", ["nfl", "cbb"])
            assert D.behind(p, dt.date(2026, 12, 8)), "six days and owing two sports"
            assert not D.behind(p, dt.date(2026, 12, 3)), "a day old is not behind"
            assert D.behind(p, dt.date(2026, 12, 2) + dt.timedelta(days=D.CATCHUP_AFTER_DAYS))
            p = _round(d, "2026-12-02", ["mlb", "wnba"])
            assert not D.behind(p, dt.date(2026, 12, 8)), "only pieces at rest: nothing to start for"
            p = _round(d, "2026-12-02", [])
            assert not D.behind(p, dt.date(2026, 12, 8))
            assert not D.behind(os.path.join(d, "none.json"), dt.date(2026, 12, 8)), "no state: never"
            with open(os.path.join(d, "bad.json"), "w") as fh:
                fh.write("{not json")
            assert not D.behind(os.path.join(d, "bad.json"), dt.date(2026, 12, 8))
    finally:
        D.resting_pieces = keep
    assert 3 <= D.CATCHUP_AFTER_DAYS <= 6


def test_a_round_behind_gets_one_more_run_that_day():
    path = os.path.join(tempfile.mkdtemp(), "maint_state.json")
    keep = (M.updater_waiting, M.heavy_running, M._continue_deep_refit, M._deep_behind)
    started = []
    lo, hi = M.DEEP_CATCHUP_HOURS
    try:
        M._continue_deep_refit = lambda log: (started.append(1), ["started"])[1]
        M._deep_behind = lambda state_path, today: True
        M.updater_waiting, M.heavy_running = (lambda now=None: ""), (lambda but="": "")
        state = {}
        assert M.maybe_deep_catchup(state, path, MONDAY, lambda s: None, hour=lo) is False and not started, \
            "not before the night's own run"
        state["deep_attempted"] = MONDAY.isoformat()
        assert M.maybe_deep_catchup(state, path, MONDAY, lambda s: None, hour=lo - 1) is False, "outside its hours"
        assert M.maybe_deep_catchup(state, path, MONDAY, lambda s: None, hour=hi) is False
        M.updater_waiting = lambda now=None: "abc123"
        assert M.maybe_deep_catchup(state, path, MONDAY, lambda s: None, hour=lo) is False, "never into a restart"
        M.updater_waiting = lambda now=None: ""
        M.heavy_running = lambda but="": "engine.deepfit"
        assert M.maybe_deep_catchup(state, path, MONDAY, lambda s: None, hour=lo) is False, \
            "never beside the night's run still going"
        M.heavy_running = lambda but="": ""
        M._deep_behind = lambda state_path, today: False
        assert M.maybe_deep_catchup(state, path, MONDAY, lambda s: None, hour=lo) is False, "a round on time"
        M._deep_behind = lambda state_path, today: True
        assert M.maybe_deep_catchup(state, path, MONDAY, lambda s: None, hour=lo) is True and started == [1]
        assert state["deep_catchup"] == MONDAY.isoformat()
        with open(path, encoding="utf-8") as fh:
            assert json.load(fh)["deep_catchup"] == MONDAY.isoformat(), "marked before it starts, on disk"
        assert M.maybe_deep_catchup(state, path, MONDAY, lambda s: None, hour=hi - 1) is False and started == [1], \
            "once a day"
    finally:
        M.updater_waiting, M.heavy_running, M._continue_deep_refit, M._deep_behind = keep
    assert M.DEEP_CATCHUP_HOURS[0] >= 9 and M.DEEP_CATCHUP_HOURS[1] <= 17, "after the sims, before the games"


def test_every_cycle_after_the_chores_asks():
    src = open(os.path.join(ROOT, "engine", "maintenance.py"), encoding="utf-8").read()
    done = src[src.index('if not force and state.get("last_done") == today.isoformat():'):]
    block = done[:2000]
    assert "maybe_sim_maps(state, state_path, today, log)" in block
    assert "maybe_deep_catchup(state, state_path, today, log)" in block, "asked again once the chores are done"
    i = src.index("def maybe_deep_catchup")
    body = src[i:src.index("\ndef ", i + 10)]
    assert 'state.get("deep_attempted") != today.isoformat()' in body and "or heavy_running()" in body
    assert "_continue_deep_refit(log)" in body, "the same niced child as the night's run"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
