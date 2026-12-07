"""Every league's sim game page carries the same parts (7 December 2026).

Ethan: "every sports sim page looks a little different, but we should be using all the same shit, and it should all
look the same". Read part by part at phone width, the pages differed: football's had no line score, no totals chart
and no game's best; hockey's no line score; baseball's and basketball's no commonest finals; and the game's best went
by three names. What these hold:
  * football's page (js/simgame.js) carries a line score (each quarter's points off the plays, overtime once played,
    the total the score so far), the game's best by the box score's own sum once it is over, and a totals chart beside
    the margins and the commonest finals, as hockey's page lays them out;
  * hockey's page (js/simrink.js) carries a line score: each period's goals, overtime once played, and the shootout's
    one goal to its winner once decided (the shootout's own tally is not the game's);
  * baseball's (js/simdiamond.js) and basketball's (js/simcourt.js) pages list the commonest finals, and basketball's
    engine keeps them (engine/simcourt.run "finals"), as hockey's, baseball's and football's do;
  * the game's best is "Best in the game" on football's, basketball's and baseball's pages (hockey keeps its stars).

    python3 tests/test_every_sim_page_carries_the_same_parts.py
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

JS = ROOT / "web" / "js"
STUBS = ("global.window = global; global.document = { addEventListener() {} };\n"
         "global.escapeHtml = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');\n")


def _consts(src: str, names: tuple) -> dict:
    """The viewer's own field and kind numbers, read off its source (so a row built here is the viewer's row)."""
    out = {}
    for nm in names:
        m = re.search(rf"\b{nm} = (\d+)\b", src)
        assert m, nm
        out[nm] = int(m.group(1))
    return out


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


def _cells(html: str) -> list:
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    return [re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.S) for r in rows]


def test_football_carries_a_line_score_and_the_games_best():
    src = (JS / "simgame.js").read_text(encoding="utf-8")
    c = _consts(src, ("Q", "KIND", "YDS", "A", "B", "FL", "SH", "SA", "RUN", "PASS"))
    width = 19

    def row(q, sa, sh, kind=None, yds=0, a=-1, b=-1, fl=0):
        r = [-1] * width
        r[c["Q"]], r[c["SA"]], r[c["SH"]] = q, sa, sh
        r[c["KIND"]] = c["RUN"] if kind is None else kind
        r[c["YDS"]], r[c["A"]], r[c["B"]], r[c["FL"]] = yds, a, b, fl
        return r
    plays = [row(1, 0, 0), row(1, 0, 7, c["RUN"], 12, 1, -1, 1), row(2, 3, 7), row(2, 3, 14, c["PASS"], 40, 0, 2, 1),
             row(3, 3, 14), row(4, 10, 14), row(5, 10, 17)]
    sim = {"away": "AWY", "home": "HOM", "players": [{"i": 0, "name": "Hom Passer", "pos": "QB", "side": 1},
                                                      {"i": 1, "name": "Hom Back", "pos": "RB", "side": 1},
                                                      {"i": 2, "name": "Hom Catcher", "pos": "WR", "side": 1}]}
    prog = (STUBS + src + "\nconst A = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "window.QBSim._test.setLeague('nfl');\n"
            "const st = { sim: A.sim, game: { plays: A.plays } };\n"
            "process.stdout.write(JSON.stringify({ all: window.QBSim._test.lineScoreHTML(st, A.plays.length - 1),\n"
            "  half: window.QBSim._test.lineScoreHTML(st, 3),\n"
            "  best: window.QBSim._test.bestHTML(st, A.plays.length - 1) }));")
    got = _node(prog, {"sim": sim, "plays": plays})
    if got is None:
        print("      (skipped: no node)")
        return
    cells = _cells(got["all"])
    assert cells[0] == ["", "Q1", "Q2", "Q3", "Q4", "OT", "T"], cells[0]
    assert cells[1] == ["<b>AWY</b>", "0", "3", "0", "7", "0", "<b>10</b>"], cells[1]
    assert cells[2] == ["<b>HOM</b>", "7", "7", "0", "0", "3", "<b>17</b>"], cells[2]
    # part way through: the quarters to come stand empty, the total is the score so far
    half = _cells(got["half"])
    assert half[0] == ["", "Q1", "Q2", "Q3", "Q4", "T"], half
    assert half[2] == ["<b>HOM</b>", "7", "7", "", "", "<b>14</b>"], half
    assert "<h4>Best in the game <small>by the box score's own sum</small></h4>" in got["best"]
    # the sum: a catch's yards and score count as a carry's do, a throw's at a passer's rate (25 yards a point)
    best = got["best"]
    assert best.index("Hom Catcher") < best.index("Hom Back") < best.index("Hom Passer"), best
    assert "<b>Hom Catcher</b> <small>HOM · WR · 1 rec, 40 yds, 1 TD</small>" in best
    assert "<b>Hom Passer</b> <small>HOM · QB · 1/1, 40 pass yds, 1 TD</small>" in best
    # where it sits: first in the game's own panels; the game's best once it is over
    assert "        ${lineScoreHTML(st, upto)}\n        <section class=\"sg-panel\"><h4>Scoring</h4>" in src
    assert "        ${over ? bestHTML(st, upto) : \"\"}" in src


def test_football_draws_the_totals_beside_the_margins():
    src = (JS / "simgame.js").read_text(encoding="utf-8")
    i = src.index("  function statsHTML(st) {")
    body = src[i:src.index("\n  }\n", i)]
    assert "const th = (sim.total_hist || []).slice().sort((a, b) => a[0] - b[0]);" in body
    assert body.index("<h4>Final margin") < body.index("<h4>Total points") < body.index("<h4>Most common finals")


def test_hockey_carries_a_line_score_with_its_shootout():
    src = (JS / "simrink.js").read_text(encoding="utf-8")
    c = _consts(src, ("PER", "KIND", "SIDE", "SA", "SH", "GOAL", "SO", "SOG"))
    width = 17

    def row(per, kind, side=0, sa=0, sh=0):
        r = [0] * width
        r[c["PER"]], r[c["KIND"]], r[c["SIDE"]], r[c["SA"]], r[c["SH"]] = per, kind, side, sa, sh
        return r
    goal, shot, so = c["GOAL"], c["SOG"], c["SO"]
    plays = [row(1, goal, 1), row(2, goal, 0), row(3, shot), row(4, shot), row(5, so, 0, 1, 0), row(5, so, 1, 1, 1),
             row(5, so, 0, 2, 1)]
    prog = (STUBS + "global.KIT = null;\n" + src + "\nconst A = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const sim = { away: 'AWY', home: 'HOM' };\n"
            "const f = window.QBSimRink._test.lineScoreHTML;\n"
            "process.stdout.write(JSON.stringify({ over: f({ sim, game: { plays: A.plays }, i: A.plays.length - 1 }),\n"
            "  mid: f({ sim, game: { plays: A.plays }, i: 1 }), so: f({ sim, game: { plays: A.plays }, i: 4 }) }));")
    got = _node(prog, {"plays": plays})
    if got is None:
        print("      (skipped: no node)")
        return
    over = _cells(got["over"])
    assert over[0] == ["", "P1", "P2", "P3", "OT", "SO", "T"], over[0]
    assert over[1] == ["<b>AWY</b>", "0", "1", "0", "0", "1", "<b>2</b>"], over[1]
    assert over[2] == ["<b>HOM</b>", "1", "0", "0", "0", "0", "<b>1</b>"], over[2]
    mid = _cells(got["mid"])
    # part way through: the period not reached stands empty, the total is the score so far
    assert mid[0] == ["", "P1", "P2", "P3", "T"] and mid[1] == ["<b>AWY</b>", "0", "1", "", "<b>1</b>"], mid
    # a shootout under way: its column stands empty and no one has the extra goal yet
    so_ = _cells(got["so"])
    assert so_[0][-2] == "SO" and so_[1][-2] == "" and so_[1][-1] == "<b>1</b>" and so_[2][-1] == "<b>1</b>", so_
    assert "      ${lineScoreHTML(st)}\n      <section class=\"sg-panel\"><h4>Scoring</h4>" in src


def test_every_page_lists_the_commonest_finals_and_calls_the_best_one_name():
    for f in ("simgame.js", "simrink.js", "simdiamond.js", "simcourt.js"):
        src = (JS / f).read_text(encoding="utf-8")
        assert "<h4>Most common finals" in src and "(sim.finals || []).slice(0, 6)" in src, f
        assert "Best on the night" not in src and "Best on the day" not in src, f
    for f in ("simgame.js", "simdiamond.js", "simcourt.js"):
        src = (JS / f).read_text(encoding="utf-8")
        assert "<h4>Best in the game <small>by the box score's own sum</small></h4>" in src, f
    eng = (ROOT / "engine" / "simcourt.py").read_text(encoding="utf-8")
    assert '"finals": [[a, h, c] for (a, h), c in common],' in eng


def test_basketballs_engine_keeps_its_commonest_finals():
    sys.path.insert(0, str(ROOT / "tests"))
    import importlib
    T = importlib.import_module("test_sim_basketball")
    from engine import simcourt as C
    out = C.run(T._inputs(), trials=300, date="2026-12-06", cal_trials=100)
    fin = out["finals"]
    assert 1 <= len(fin) <= 8 and all(len(x) == 3 for x in fin), fin
    counts = [x[2] for x in fin]
    assert counts == sorted(counts, reverse=True) and sum(counts) <= 300, counts
    assert all(isinstance(x[0], int) and isinstance(x[1], int) for x in fin)


def test_footballs_sims_say_who_leads_at_the_half():
    """Basketball's page has always said who leads at the half; football's now does, off each game's score at the
    half (engine/simgame.Runs.h1), read once and drawing nothing, so every game plays as it did."""
    from engine import simgame as S
    sys.path.insert(0, str(ROOT / "tests"))
    import importlib
    T = importlib.import_module("test_sim_game")
    m = S.Match(T._inputs(spread=-6.5))
    runs = S.simulate(m, 300, 777)
    assert len(runs.h1[0]) == len(runs.h1[1]) == len(runs) == 300
    assert all(runs.h1[0][i] <= runs.away[i] and runs.h1[1][i] <= runs.home[i] for i in range(300))
    fh = S.first_half(runs)
    assert set(fh) == {"away", "home", "points"} and fh["home"] > fh["away"], fh
    full = sum(runs.away[i] + runs.home[i] for i in range(300)) / 300
    assert 0 < fh["away"] + fh["home"] <= 1 and 0 < fh["points"] < full, (fh, full)
    # the same games with the half read as without (play's own half=None path)
    rng = S._rng_for(777, 5).random
    st = [0] * (len(m.players) * S.NS)
    plain = S.play(rng, m.pack(), st)
    rng2 = S._rng_for(777, 5).random
    st2 = [0] * (len(m.players) * S.NS)
    half = [0, 0]
    assert S.play(rng2, m.pack(), st2, half=half) == plain and st == st2 and half[0] <= plain[0]
    src = (JS / "simgame.js").read_text(encoding="utf-8")
    assert "leads at the half`" in src and "...(sim.first_half ? [[" in src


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
