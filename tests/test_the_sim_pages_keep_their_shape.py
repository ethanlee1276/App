"""The Sim Games pages keep their shape while a game plays (7 December 2026).

Ethan: "the sim pages are very glitch trying too scroll and use the pages". Measured at a phone's width
(390 px), every viewer grew as its game played: the NFL's box score from 278 to 863 px, the NBA's cards from
740 to 1,843 and its play panel from nothing to 384, the ballpark's stage by 770 (its pitch list grows through
each at-bat). Everything under them slid down every few seconds under the reader's thumb, and an iPhone's Safari
keeps no place on a page that changes above it. And on the list, the record and the final scores landed after
the games and sat above them, pushing a reader already scrolling the games down by a thousand pixels.

What these hold:
  * js/simgame.js holdShape draws a viewer at a few points of its game (and any point the viewer names), holds
    each growing part at least as tall as the tallest from the first play, and puts the game back as it stood;
    holdTall, after each draw, never lets a held part get shorter, and measures afresh at a new width;
  * every viewer (football, basketball, hockey, baseball, the fight) holds its scoreboard, its stage, its play
    panel, its win chart, its side panel, its box scores and its summary, and baseball samples its longest at-bat;
  * a held play panel stays open while it is empty and says what goes there;
  * the list's games, final scores and record are three tabs, the games' first, so nothing lands above the games.

    python3 tests/test_the_sim_pages_keep_their_shape.py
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

JS = {n: (ROOT / "web" / "js" / f"{n}.js").read_text(encoding="utf-8")
      for n in ("simgame", "simcourt", "simrink", "simdiamond", "simfight")}
CSS = (ROOT / "web" / "css" / "simgame.css").read_text(encoding="utf-8")


def _node(body):
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        return None
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + JS["simgame"] + "\nconst T = window.QBSim._test;\n" + body)
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "hold.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


# Two parts that grow and shrink through a game (a box score that grows; a play panel whose height swings and is
# empty before the first play), on a root of a set width; drawAt(f) sets each part's content for that share.
HARNESS = """
const el = (name) => ({ name, content: 0, style: {}, dataset: {},
  get offsetHeight() { return Math.max(this.content, parseFloat(this.style.minHeight) || 0); } });
const parts = { "#box": el("box"), "#now": el("now") };
const root = { dataset: {}, clientWidth: 390, querySelector: (s) => parts[s] || null };
let at = null, scale = 1;
const box = (f) => Math.round(200 + 600 * f) * scale;
const now = (f) => (f == null ? 0 : [300, 120, 360, 90, 200][Math.round(f * 4)]) * scale;
const drawAt = (f) => {
  at = f;
  parts["#box"].content = box(f == null ? 0.1 : f);
  parts["#now"].content = now(f);
};
"""


def test_the_tallest_of_the_game_is_held_from_the_first_play():
    got = _node(HARNESS + """
    drawAt(null);
    T.holdShape(root, ["#box", "#now", "#gone"], drawAt);
    const held = [parts["#box"].style.minHeight, parts["#now"].style.minHeight, parts["#now"].dataset.sgHeld, at];
    console.log(JSON.stringify(held));
    """)
    if got is None:
        print("      (skipped: no node)")
        return
    # the box at its end (800), the panel's tallest of the points drawn (0.75: 360), and the game put back (null)
    assert got == ["800px", "360px", "1", None], got


def test_a_held_part_never_shrinks_and_a_new_width_measures_again():
    got = _node(HARNESS + """
    drawAt(null);
    T.holdShape(root, ["#box", "#now"], drawAt);
    // a moment taller than any point drawn: held from then on
    parts["#now"].content = 420; T.holdTall(root, ["#box", "#now"], () => T.holdShape(root, ["#box", "#now"], drawAt));
    parts["#now"].content = 50; T.holdTall(root, ["#box", "#now"], () => T.holdShape(root, ["#box", "#now"], drawAt));
    const after = parts["#now"].style.minHeight;
    // a phone turned: half the width, the parts half as tall at every point, measured afresh
    root.clientWidth = 780; scale = 0.5;
    T.holdTall(root, ["#box", "#now"], () => T.holdShape(root, ["#box", "#now"], drawAt));
    const held = [parts["#box"].style.minHeight, parts["#now"].style.minHeight, root.dataset.sgHoldW];
    console.log(JSON.stringify([after, ...held]));
    """)
    assert got == ["420px", "400px", "180px", "780"], got


def test_a_drawing_hold_does_not_measure_itself():
    got = _node(HARNESS + """
    let again = 0;
    root._sgHolding = true;
    root.dataset.sgHoldW = "1";
    T.holdTall(root, ["#box"], () => { again++; });
    console.log(JSON.stringify([again, parts["#box"].style.minHeight || ""]));
    """)
    assert got == [0, ""], got


def test_every_viewer_holds_its_growing_parts():
    sg = JS["simgame"]
    assert 'const SG_HOLD = ["#sg-board", "#sg-ticker", "#sg-wp", "#sg-box", "#sg-boxscore", "#sg-more"];' in sg
    assert "    paintAll(st, true);\n    holdField(st);\n    startWeather(st);" in sg
    assert "    holdTall(st.el, SG_HOLD, () => holdField(st));\n  }" in sg
    assert "startKind, urlKind: () => START_KIND, holdShape, holdTall, typicalSub };" in sg
    want = {"simcourt": ["#scr-board", ".scr-stagewrap", "#scr-now", "#scr-wp", "#scr-floor", "#scr-cards",
                         "#scr-more"],
            "simrink": ["#srk-board", ".srk-stagewrap", "#srk-now", "#srk-wp", "#srk-ice", "#srk-cards", "#srk-more"],
            "simdiamond": ["#sdm-board", ".sdm-stagewrap", "#sdm-now", "#sdm-wp", "#sdm-order", "#sdm-cards",
                           "#sdm-more"],
            "simfight": ["#sft-board", ".sft-stagewrap", "#sft-now", "#sft-wp", "#sft-sofar", "#sft-stats",
                         "#sft-cards", "#sft-feed"]}
    for name, sels in want.items():
        src = JS[name]
        assert f"const HOLD = {json.dumps(sels)};" in src, name
        assert "    holdPage(st);\n    if (st.playing) loop(st);" in src, name
        tall = 'if (KIT && typeof KIT.holdTall === "function") KIT.holdTall(st.el, HOLD, () => holdPage(st));'
        assert tall in src, name
        for s in sels:
            assert f'"{s[1:]}"' in src or f'id="{s[1:]}"' in src or f'class="{s[1:]}' in src, (name, s)
    # baseball's longest at-bat is one of its points
    assert "if (x.done && x.k > most) { most = x.k; long = i; }" in JS["simdiamond"]
    assert "}, long > 0 && last ? [long / last] : []);" in JS["simdiamond"]


def test_a_held_play_panel_stays_open_while_empty():
    assert (".srk-now:empty:not([data-sg-held]), .scr-now:empty:not([data-sg-held]), "
            ".sdm-now:empty:not([data-sg-held])") in CSS
    assert ".sft-now:empty:not([data-sg-held]) { display: none; }" in CSS
    assert 'content: "Each play shows here as the game is played."' in CSS
    assert 'content: "Each exchange shows here as the fight goes."' in CSS


def test_the_list_is_three_tabs_with_the_games_first():
    sg = JS["simgame"]
    i = sg.index("  function listHTML(league) {")
    body = sg[i:sg.index("\n  }\n", i)]
    assert '["games", league === "ufc" ? "Fights" : "Games"]' in body and '["finals", "Final scores"]' in body
    assert '["record", "Record"]' in body
    # the games' pane is drawn first; the record and the final scores after it, each in its own pane
    assert '${lede}${bar}${pane("games", `<p class="sgl-progress" id="sgl-progress" hidden></p>' in body
    assert "finals}${rec}`;" in body
    assert 'class="subnav-wrap sgl-tabs"' in body and 'class="subnav-btn${k === tab ? " active" : ""}"' in body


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
