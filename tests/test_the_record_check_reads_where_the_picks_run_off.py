"""The record's own check says where the picks run off what we said, from the public files (14 December 2026).

The owner: "It still feels like the nightly checks aren't doing much and the weekly checks aren't doing much". The
nightly read the code and whether the box's jobs ran (engine/livecheck), never whether the picks were any good: on 14
December the NBA reports' rebounds-plus-assists unders had gone 15-26 and the NBA's points had been off every ticket
for four days after their bench was released, and nothing scheduled said so. engine/recordcheck reads record.json and
the heartbeat and says, in livecheck's shape:

  * a released bench whose picks the board still counts benched (bad); a bench in force, or none counted, is quiet;
  * a report market and side far under the league's other report picks (bad past REPORT_BAD_Z, a warning before);
  * a market's parlay legs far under the chance the tickets were priced on (bad);
  * a Most Likely side whose chance is too high (bad) or too low (a warning);
  * nothing on a small market or inside DRIFT_Z; the bad first; read from files without the network.

Run directly: `python3 tests/test_the_record_check_reads_where_the_picks_run_off.py`
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import recordcheck as RC   # noqa: E402


def _record(bench_released="2026-12-10", rb_ast=(15, 26), legs=(20, 50), ast_side=(0.60, 0.50, 200),
            rb_key="pra|UNDER"):
    """``rb_key`` is the report side read: rebounds-plus-assists unders since their fix are recordcheck.HANDLED
    (tests/test_the_record_check_holds_an_answered_side_at_its_count.py), so the plain reading uses another side."""
    said, hit, n = ast_side
    return {
        "staked": {"plan": {"nba": {"benched_markets": {"pts": {"since": "2026-11-18", "released": bench_released}}}}},
        "report_by_sport": {"nba": {"by_market_side": {
            "reb|OVER": {"w": 400, "l": 190, "net_u": 0.4}, "ast|OVER": {"w": 300, "l": 140, "net_u": 0.5},
            rb_key: {"w": rb_ast[0], "l": rb_ast[1], "net_u": -1.51},
            "blk|OVER": {"w": 2, "l": 1, "net_u": 0.1}}}},
        "game_parlay_record": {"nba": {
            "three": {"markets": [{"market": "reb", "won": 230, "graded": 356, "chance": 0.631},
                                  {"market": "stl", "won": legs[0], "graded": legs[1], "chance": 0.63}]},
            "two": {"markets": [{"market": "reb", "won": 190, "graded": 288, "chance": 0.631}]}}},
        "likely_by_sport": {"nba": {"by_market": {
            "ast": {"sides": {"UNDER": {"n": n, "claimed": said, "actual": hit},
                              "OVER": {"n": 30, "claimed": 0.6, "actual": 0.9}}},
            "reb": {"sides": {"OVER": {"n": 1060, "claimed": 0.627, "actual": 0.665}}}}}},
    }


def _hb(benched=4):
    return {"boards": {"nba": {"pick_fates": {"picks": 40, "strong": 23, "benched": benched}}}}


def _parts(found, level=None):
    return {p["part"] for p in found if level is None or p["level"] == level}


def test_a_released_bench_still_counted_benched_is_bad_and_nothing_else_is():
    got = RC.bench(_record(), _hb(4))
    assert _parts(got, RC.BAD) == {"bench.nba"} and "released 2026-12-10" in got[0]["what"], got
    assert RC.bench(_record(), _hb(0)) == []
    assert RC.bench(_record(bench_released=None), _hb(4)) == [], "a bench in force counts its picks benched"
    assert RC.bench(_record(), None) == []


def test_a_report_side_far_under_the_others_is_named():
    got = RC.report_sides(_record())
    assert _parts(got) == {"report.nba.pra|UNDER"} and got[0]["level"] == RC.BAD, got
    assert "went 15-26" in got[0]["what"]
    # closer to the rest: a warning, then nothing; a side of three picks never
    mid = RC.report_sides(_record(rb_ast=(20, 21)))
    assert [p["level"] for p in mid] == [RC.WARN], mid
    assert RC.report_sides(_record(rb_ast=(27, 14))) == []


def test_parlay_legs_far_under_their_chance_are_named():
    got = RC.parlay_legs(_record())
    assert _parts(got) == {"legs.nba.stl"} and got[0]["level"] == RC.BAD and "20 of 50" in got[0]["what"], got
    assert RC.parlay_legs(_record(legs=(31, 50))) == []
    assert RC.parlay_legs(_record(legs=(5, 30))) == [], "under LEGS_MIN_N graded: nothing"


def test_a_most_likely_side_too_high_is_bad_and_too_low_a_warning():
    got = RC.likely_sides(_record())
    assert {(p["part"], p["level"]) for p in got} == {("likely.nba.ast.UNDER", RC.BAD), ("likely.nba.reb.OVER", RC.WARN)}
    assert "too high" in [p for p in got if p["level"] == RC.BAD][0]["what"]
    assert all("ast.OVER" not in p["part"] for p in got), "thirty picks say nothing"
    assert not [p for p in RC.likely_sides(_record(ast_side=(0.60, 0.58, 200))) if "ast" in p["part"]]


def test_the_check_puts_the_bad_first_and_reads_files_without_the_network():
    found = RC.check(_record(), _hb(4))
    levels = [p["level"] for p in found]
    assert levels == sorted(levels, key=lambda lv: lv != RC.BAD) and levels[0] == RC.BAD
    d = tempfile.mkdtemp()
    rp, hp = os.path.join(d, "record.json"), os.path.join(d, "heartbeat.json")
    json.dump(_record(), open(rp, "w"))
    json.dump(_hb(4), open(hp, "w"))
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = RC.main(["--file", rp, "--heartbeat", hp, "--json"])
    assert code == 1 and {p["part"] for p in json.loads(buf.getvalue())} == _parts(found)
    quiet = _record(rb_ast=(27, 14), legs=(31, 50), ast_side=(0.6, 0.6, 200))
    quiet["likely_by_sport"]["nba"]["by_market"].pop("reb")
    json.dump(quiet, open(rp, "w"))
    json.dump(_hb(0), open(hp, "w"))
    buf = io.StringIO()
    with redirect_stdout(buf):
        assert RC.main(["--file", rp, "--heartbeat", hp]) == 0
    assert "nothing runs off" in buf.getvalue()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
