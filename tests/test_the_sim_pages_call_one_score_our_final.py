"""Every sim page calls the one score we recommend "our final", in the same words (7 December 2026).

Ethan: "It's seems like the sims is misconstruing informations and we are not showing the same info". One score went
by four names on the Sim Games pages: the list's card said "Typical game: DAL 20, SEA 24", the new final scores tab
"Our final: DAL 20, SEA 24", the game's own tab "the median of all 10,000", its header "MEDIAN GAME OF 10,000 SIMS"
and the line under it "The game shown is the median one." What these hold (js/simgame.js and every league's viewer):
  * the typical game's tab says our final, the score the list's card, the finals tab and the record say
    (KIT.typicalSub), in every league; a file with no typical game keeps the old words;
  * the header, the line under it, the page's lede and "What the games said" call it our final, every league;
  * the record grades "our final" (its tiles, its game by game list, every game's scores);
  * a fight's tab says our call on it, the way the list's card does ("Our call: Jones by KO/TKO, round 2").

    python3 tests/test_the_sim_pages_call_one_score_our_final.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

JS = ROOT / "web" / "js"
VIEWERS = ("simgame.js", "simcourt.js", "simrink.js", "simdiamond.js")


def _node(prog: str, data: dict):
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        return None
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps(data), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


STUBS = ("global.window = global; global.document = { addEventListener() {} };\n"
         "global.escapeHtml = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');\n")


def test_the_typical_tab_says_our_final():
    prog = (STUBS + (JS / "simgame.js").read_text(encoding="utf-8") + "\n"
            "const A = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "process.stdout.write(JSON.stringify(A.sims.map((s) => window.QBSim._test.kindCount(s, 'typical'))));")
    got = _node(prog, {"sims": [{"trials": 10000}]})
    if got is None:
        print("      (skipped: no node)")
        return
    assert got == ["OUR FINAL, FROM 10,000 SIMS"]
    src = (JS / "simgame.js").read_text(encoding="utf-8")
    i = src.index("  function typicalSub(sim, old) {")
    fn = src[i:src.index("\n  }\n", i) + 4]
    prog = ("const A = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + fn +
            "process.stdout.write(JSON.stringify(A.sims.map((s) => typicalSub(s, 'OLD'))));")
    sims = [{"away": "DAL", "home": "SEA", "replays": {"typical": {"away": 20, "home": 24}}},
            {"away": "DAL", "home": "SEA", "replays": {"typical": {"away": 0, "home": 3}}},
            {"away": "DAL", "home": "SEA", "replays": {"upset": {"away": 27, "home": 20}}},
            {"away": "DAL", "home": "SEA"}]
    got = _node(prog, {"sims": sims})
    assert got == ["our final: DAL 20, SEA 24", "our final: DAL 0, SEA 3", "OLD", "OLD"], got


def test_every_viewer_says_it_in_the_same_words():
    for f in VIEWERS:
        src = (JS / f).read_text(encoding="utf-8")
        assert "MEDIAN GAME OF" not in src and "The game shown is the median one." not in src, f
        assert "`OUR FINAL, FROM ${trials} SIMS`" in src and '"The game shown ends on our final."' in src, f
        assert "Our final (the typical game): ${esc(sim.away)}" in src, f
        if f == "simgame.js":
            assert 'const kindSub = { typical: typicalSub(sim, "the median of all 10,000"),' in src
        else:
            assert 'const kindSub = { typical: (KIT && KIT.typicalSub ? KIT.typicalSub(sim, "") : "")' in src, f
    sg = (JS / "simgame.js").read_text(encoding="utf-8")
    assert "holdShape, holdTall, typicalSub };" in sg, "the viewers read it off the kit"
    assert "Sim game <span class=\"sub\">— our final: the typical game of 10,000 simulations," in sg
    assert '<span class="sgl-said">Our final: <b>' in sg and "Typical game: <b>" not in sg


def test_the_record_grades_our_final():
    sg = (JS / "simgame.js").read_text(encoding="utf-8")
    for words in ('"final scores called exactly by our final"', "`both teams within ${within} ${units} of our final`",
                  '"our final had the right winner"', 'scoreLine(g, "Our final", g.t, within,',
                  'openRow("Our final, game by game"', "rows.push(`<li>Our final: ${esc(scoreOf(g, g.t))}"):
        assert words in sg, words
    assert "called exactly by the typical game" not in sg and "The typical game: " not in sg


def test_a_fights_tab_says_our_call():
    src = (JS / "simfight.js").read_text(encoding="utf-8")
    prog = (STUBS + "global.KIT = null;\n" + src + "\n"
            "const A = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "process.stdout.write(JSON.stringify(A.sims.map((s) => window.QBSimFight._test.callSub(s))));")
    sims = [{"a": "Jon Jones", "b": "Tom Aspinall", "replays": {"typical": {"winner": 0, "method": 0, "round": 2}}},
            {"a": "Jon Jones", "b": "Tom Aspinall", "replays": {"typical": {"winner": 1, "method": 1, "round": 3}}},
            {"a": "Jon Jones", "b": "Tom Aspinall", "replays": {"typical": {"winner": 1, "method": 2, "round": 5}}},
            {"a": "Jon Jones", "b": "Tom Aspinall", "replays": {"typical": {"winner": 0, "method": 5}}},
            {"a": "Jon Jones", "b": "Tom Aspinall", "replays": {}}]
    got = _node(prog, {"sims": sims})
    if got is None:
        print("      (skipped: no node)")
        return
    assert got == ["our call: Jones by KO/TKO, round 2", "our call: Aspinall by submission, round 3",
                   "our call: Aspinall by decision", "our call: a draw", ""], got
    assert "const kindSub = { typical: callSub(sim) || `the median of all" in src
    assert '"OUR CALL, FROM" : "ONE OF"' in src and "MEDIAN FIGHT OF" not in src
    sg = (JS / "simgame.js").read_text(encoding="utf-8")
    assert '<span class="sgl-said">Our call: <b>' in sg and "Typical fight: <b>" not in sg


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as e:                                   # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {name}: {type(e).__name__}: {e}")
    if fails:
        sys.exit(1)
    print(f"\n{len(tests)} tests passed.")
