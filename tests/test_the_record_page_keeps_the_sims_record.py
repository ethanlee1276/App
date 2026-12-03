"""The Record page keeps the sims' record in its own tab, beside the Sim Games page's (3 December 2026).

Ethan: "make sure the sims record has its own spot on our record page along side its record spot on the sim page as
well". The Record page's "Sim Games" tab reads the same `<league>_simrecord.json` files the Sim Games page reads
(engine/simrecord, engine/simfightrecord) and shows each league's winners called, the final score tracker, players'
lines inside their range and our picks; a page scoped to one league shows that league's; a reader the files refuse
is pointed to the Sim Games page.

    python3 tests/test_the_record_page_keeps_the_sims_record.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")


def test_the_record_page_has_a_sim_games_tab():
    assert '["sims", "Sim Games",' in JS and 'id="rec-sims"' in JS
    assert 'recSimsMount(host, scoped ? scope : "");' in JS
    assert "`${lg}_simrecord.json`" in JS and 'href="#sim"' in JS
    from engine import simfightrecord, simrecord
    names = {lg for lg, _ in json.loads("[" + JS[JS.index("const REC_SIM_LEAGUES = [") + 25:
                                                  JS.index("];", JS.index("const REC_SIM_LEAGUES = ["))] + "]")}
    assert {simrecord.record_name(lg).split("_")[0] for lg in ("nfl", "cfb", "nba", "cbb", "nhl", "mlb", "wnba")} \
        | {simfightrecord.RECORD_NAME.split("_")[0]} == names


def test_each_league_reads_its_record_in_a_card():
    node = shutil.which("node")
    if not node:
        return
    i, j = JS.index("const REC_SIM_LEAGUES = ["), JS.index("async function recSimsMount(")
    nfl = {"summary": {"games": 14, "winner": {"right": 9, "of": 14},
                       "score": {"n": 14, "exact": 1, "close": 3, "within": 3, "side_miss": 7.42},
                       "players": {"pass_yds": {"n": 20, "inside": 0.8}, "rec_yds": {"n": 80, "inside": 0.75}},
                       "props": {"n": 30, "won": 0.6, "sim": 0.58}}}
    ufc = {"summary": {"fights": 12, "winner": {"right": 8, "of": 12}, "said_way": 0.41}}
    code = "const escapeHtml = (s) => String(s);\n" + JS[i:j] + f"""
      console.log(JSON.stringify([recSimRowHTML("nfl", "NFL", {json.dumps(nfl)}),
        recSimRowHTML("ufc", "UFC", {json.dumps(ufc)}), recSimRowHTML("nhl", "NHL", {{}})]));"""
    out = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    a, b, c = json.loads(out.stdout)
    for want in ("NFL <span>14 games graded", "9 of 14</b><span>winners called", "1 of 14</b><span>final scores called "
                 "exactly", "both teams within 3 pts", "7.4 pts", "76%</b>", "60%</b><span>of our picks won (the sims "
                 "said 58%)"):
        assert want in a, (want, a)
    assert "12 fights graded" in b and "8 of 12</b><span>winners called" in b and "41%" in b
    assert c == "", "a league with nothing graded says nothing"


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
