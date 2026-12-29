"""A game report's own picks wear a face and the ring of our chance (29 December 2026).

"Our picks for this game" was the one list of bets on the site with no picture: a number, words and a price. The parlays
right under it had the player's face in the ring that fills to our chance. The picks have it now, and in "last 5: 13, 11,
9" the games that would have won the bet stand out. What is drawn has to be what the pick says.

    python3 tests/test_a_reports_picks_wear_a_face_and_a_ring.py
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "web" / "js" / "report.js").read_text(encoding="utf-8")
VIS = (ROOT / "web" / "js" / "visuals.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "report.css").read_text(encoding="utf-8")


def _run(expr):
    node = shutil.which("node")
    if not node:
        return None
    a = JS.index("  let FACES = {};")
    part = JS[a:JS.index("  //: …or started", a)]
    i = VIS.index("const chanceRing = ")
    ring = VIS[i:VIS.index("`;\n", i) + 2]
    js = ("const escapeHtml = (s) => String(s), playerAvatar = (n, t, o) => `[face ${n} ${t} ${o.headshot || 'none'}]`,"
          " teamMarkIn = (s, t) => `[mark ${s} ${t}]`, leagueMark = (s) => `[league ${s}]`;\n" + ring + part
          + f"\nconsole.log(JSON.stringify({expr}));")
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-900:]
    return json.loads(out.stdout)


def test_the_ring_is_filled_to_our_chance():
    for p in (0.6955, 0.51, 0.88):
        html = _run(f"pickFace({{player: 'A', team: 'EDM', chance: {p}}}, 'nhl')")
        if html is None:
            return
        on, full = map(float, re.search(r'stroke-dasharray="([\d.]+) ([\d.]+)"', html).groups())
        assert abs(on / full - p) <= 0.0051, (p, on, full)


def test_the_face_is_the_reports_own_and_a_game_bet_has_a_mark():
    got = _run("(FACES = facesOf({sections: [{blocks: [{items: [{player: 'A', headshot: 'a.png'}]}, {items: [{legs: "
               "[{player: 'B', headshot: 'b.png'}]}]}, {}]}, null, {}]}), ["
               "{player: 'A', team: 'X'}, {player: 'B', team: 'X'}, {player: 'C', team: 'X'}, "
               "{player: '', team: 'X', bet: {market: 'spread'}}, {player: '', team: 'X', bet: {market: 'total'}}, "
               "{player: '', team: 'X', bet: {market: 'team_total'}}, {player: ''}].map((v) => pickFace(v, 'nba')))")
    if got is None:
        return
    for html, want in zip(got, ("[face A X a.png]", "[face B X b.png]", "[face C X none]", "[mark nba X]", "[league nba]",
                                "[mark nba X]")):
        assert want in html, (want, html)
    assert got[6] == "", "nothing to draw, no empty hole"


def test_the_games_that_would_have_won_stand_out():
    over = _run("formHTML({form: 'Over 8.5 in 3 of 5 games (last 5: 13, 8, 9.5, 8.5, 5)', bet: {side: 'over', line: 8.5}})")
    if over is None:
        return
    assert re.findall(r'class="hit">([\d.]+)<', over) == ["13", "9.5"], over
    assert re.sub("<[^>]+>", "", over) == "Over 8.5 in 3 of 5 games (last 5: 13, 8, 9.5, 8.5, 5)", "the sentence is unchanged"
    under = _run("formHTML({form: 'x (last 3: 0, 1, 0)', bet: {side: 'under', line: 0.5}})")
    assert re.findall(r'class="hit">([\d.]+)<', under) == ["0", "0"], under
    assert "hit" not in _run("formHTML({form: 'x (last 3: 0, 1, 0)', bet: {side: 'under'}})"), "no line, nothing to judge by"


def test_the_page_draws_them():
    picks = JS[JS.index('if (b.type === "picks") {'):]
    picks = picks[:picks.index("</ol>`;")]
    assert "pickFace(v, (POSTED || {}).sport)" in picks and "${formHTML(v)}" in picks
    assert "FACES = facesOf(r);" in JS
    assert ".gr-pick.faced .gr-pick-head { position: relative;" in CSS


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
    print(f"{len(fns)} tests passed.")
