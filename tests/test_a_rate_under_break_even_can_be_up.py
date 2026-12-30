"""A hit rate under its break-even beside units that are up is said to be both (30 December 2026).

The Record read as if it could not add. The NBA's verdict: "60.9% win rate, break-even 61.4% at the prices taken" beside
"+1.9% ROI". The stale-line sampler: "41.0%, needs 42.4% to break even" beside +30.05 units. Both are right: a
break-even over many prices is the average of what each one asked for, and a win at +400 pays for four losses. The tile
says so when the two point different ways, and no tile says a book "needs" that average.

    python3 tests/test_a_rate_under_break_even_can_be_up.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
REC = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
UP, DOWN = " · up all the same: the wins paid more", " · down all the same: the losses cost more"


def _fn(name):
    i = REC.index(f"function {name}(")
    return REC[i:REC.index("\n}\n", i) + 3]


def _run(js):
    out = subprocess.run([shutil.which("node"), "-"], input=js, text=True, capture_output=True, timeout=60)
    assert out.returncode == 0, out.stderr[-900:]
    return json.loads(out.stdout)


def test_the_reason_is_given_only_when_they_point_different_ways():
    if not shutil.which("node"):
        return
    got = _run(_fn("rateNote") + "console.log(JSON.stringify([rateNote(0.6089,0.6141,0.0193), rateNote(0.55,0.52,-0.01),"
               "rateNote(0.588,0.586,0.032), rateNote(0.40,0.45,-0.1), rateNote(0.5861,0.5863,0.004), rateNote(null,0.5,0.1),"
               "rateNote(0.4,null,0.1), rateNote(0.4,0.5,0)]))")
    assert got == [UP, DOWN, "", "", "", "", "", ""], got


def test_the_samplers_tiles_say_it():
    """`recStaleSection` and `recFormSection` run whole, on the live record's own numbers of 30 December."""
    if not shutil.which("node"):
        return
    stubs = ("const recTile=(a,b,c)=>`[${a}: ${b} · ${c}]`, recDisclosure=()=>'', panelEmpty=String, toneOf=()=>'', icon=String,"
             "escapeHtml=String, recDay=String, recRowDay=()=>'', teamName=String, american=String, plural=String;")
    stale = {"wins": 5040, "losses": 7249, "settled": 12289, "open": 84, "roi": 0.0244, "net_units": 30.05,
             "units_staked": 1228.9, "avg_taken_implied": 0.4235, "recent": []}
    form = {"wins": 193, "losses": 192, "settled": 385, "open": 1, "roi": -0.081, "net_units": -3.12,
            "units_staked": 38.5, "avg_taken_implied": 0.5423, "recent": []}
    a, b = _run(stubs + _fn("rateNote") + _fn("recStaleSection") + _fn("recFormSection")
                + f"console.log(JSON.stringify([recStaleSection({json.dumps(stale)}), recFormSection({json.dumps(form)})]))")
    assert f"[Hit rate: 41.0% · break-even 42.4% at the prices taken{UP}]" in a, a[:900]
    assert "[Hit rate: 50.1% · break-even 54.2% at the prices taken]" in b, b[:900]


def test_the_verdict_tile_says_it():
    if not shutil.which("node"):
        return
    T = __import__("test_a_league_that_stakes_nothing_reads_its_record_like_the_nfls")
    o = {"wins": 3256, "losses": 2091, "pushes": 0, "settled": 5347, "open": 0, "win_rate": 0.6089, "breakeven": 0.6141,
         "roi": 0.0193, "net_units": 30.39, "units_staked": 1574.7}
    html = T._run("recordVerdictHTML(" + json.dumps({"overall": o, "calibration": {"buckets": []}}) + ", 'the NBA', null, {})")
    assert "break-even 61.4% at the prices taken" + UP in html, html[:1500]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
