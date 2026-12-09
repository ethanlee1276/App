"""The final score tracker opens on its games (7 December 2026; Ethan, on the Sim Games record: "you should be able too
click on all of these and it shows all the scores it missed and what the scores actually were").

What is held here:
  * engine/simrecord.score_track keeps the newest SCORE_GAMES graded games, newest first, each with its real final,
    its typical score and every sim game its page showed (a part it was not graded with left out), beside the counts
    it already gave; never the six likeliest finals (9 December 2026: the owner, "get rid of 'our 6 likliest' and
    just keep the regular sim game scores");
  * on the page (js/simgame.js) every tracker tile is a button that opens its games' list below the tiles: the typical
    score's four, the two "one of the sim games shown" tiles, and the record's winners and misses (every graded
    game);
  * each kind of sim game shown (the blowout, the defensive battle, the nail-biter...) opens on every game it was shown
    in: the score it showed beside the real final, exact, close or missed;
  * a game called exactly opens on everything its page showed;
  * a record written before the games were kept reads as it did, its counts only.

Run directly: `python3 tests/test_the_sim_record_opens_every_score_it_showed.py`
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

from engine import simrecord as R  # noqa: E402


def _rows():
    # newest first, as simrecord.rows gives them
    return [
        {"date": "2026-12-06", "away": "HOU", "home": "PIT", "final": {"away": 10, "home": 13}, "winner": True,
         "sim": {"median": {"away": 20, "home": 23}},
         "shown": {"typical": [20, 23], "upset": [24, 20], "blowout": [10, 31], "defense": [12, 13]},
         "likely": [[20, 23], [17, 20], [10, 13], [23, 20], [24, 20], [20, 17]]},
        {"date": "2026-12-04", "away": "DAL", "home": "DET", "final": {"away": 30, "home": 44}, "winner": True,
         "sim": {"median": {"away": 24, "home": 27}}, "shown": {"typical": [24, 27], "blowout": [30, 44]},
         "likely": [[24, 27]]},
        # graded before the page's games were kept: its final and typical score only
        {"date": "2026-11-30", "away": "NYG", "home": "NE", "final": {"away": 17, "home": 20}, "winner": True,
         "sim": {"median": {"away": 17, "home": 21}}},
        # no final yet: never listed
        {"date": "2026-12-07", "away": "KC", "home": "LV", "sim": {"median": {"away": 27, "home": 17}}},
    ]


def test_the_tracker_keeps_each_game_newest_first():
    t = R.score_track(_rows(), "nfl")
    g = t["games"]
    assert [x["d"] for x in g] == ["2026-12-06", "2026-12-04", "2026-11-30"]
    first = g[0]
    assert first == {"d": "2026-12-06", "a": "HOU", "h": "PIT", "f": [10, 13], "t": [20, 23],
                     "s": {"blowout": [10, 31], "defense": [12, 13], "typical": [20, 23], "upset": [24, 20]}}
    assert "s" not in g[2] and g[2]["t"] == [17, 21]
    assert all("l" not in x for x in g), "a game's likeliest finals ride on no tracker game"
    # the counts are as they were
    assert t["n"] == 3 and t["shown"]["kinds"]["blowout"] == {"n": 2, "exact": 1, "close": 1}
    # at most SCORE_GAMES, the newest
    keep = R.SCORE_GAMES
    try:
        R.SCORE_GAMES = 2
        assert [x["d"] for x in R.score_track(_rows(), "nfl")["games"]] == ["2026-12-06", "2026-12-04"]
    finally:
        R.SCORE_GAMES = keep
    assert 50 <= R.SCORE_GAMES <= 200


def _render(rec):
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        return None
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');\n" + js + "\n"
            "const R = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "process.stdout.write(window.QBSim._test.recordHTML(R));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps(rec), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return out.stdout


def _record(rows):
    got = [dict(r, brier={"win": 0.2, "cover": None, "over": None}, pit={},
                err={"margin": 1.0, "total": 2.0, "typical_margin": None, "typical_total": None})
           for r in rows if r.get("final")]
    return {"league": "nfl", "summary": R.summary(got, "nfl"), "games": [R.public_row(r) for r in got]}


def test_every_tile_and_kind_opens_on_its_games():
    html = _render(_record(_rows()))
    if html is None:
        print("      (skipped: no node)")
        return
    # every tile with games behind it is a button that opens its list, and each list is there
    for key in ("typ", "all", "graded"):
        assert f'data-sgr-open="{key}"' in html and f'data-sgr-list="{key}"' in html, key
    assert 'data-sgr-open="likely"' not in html and 'data-sgr-list="likely"' not in html, "no likeliest tile or list"
    assert html.count('data-sgr-open="typ"') == 4 and html.count('data-sgr-open="graded"') == 3
    assert "<summary><b>Our final, game by game</b><span>3 games</span>" in html
    # the typical score against each final, the winner said
    assert "<span>Our final: HOU 20, PIT 23</span><span>Final: HOU 10, PIT 13 " in html
    # our final missed and no sim game was the final; the defensive battle came close, and the line says so (8
    # December: every sim game's score is checked, tests/test_every_final_score_we_showed_counts.py). The likeliest
    # list had the final in it, and claims nothing (9 December).
    assert ('<em class="sgr-push">close: the defensive battle</em> · our final missed · right winner' in html)
    assert ("<span>Our final: NYG 17, NE 21</span><span>Final: NYG 17, NE 20 "
            "<em class=\"sgr-push\">close</em>") in html
    # each kind of sim game shown opens on every game it was shown in: what it showed, the final, how near
    assert "<summary><b>the blowout</b><span>exact 1 of 2 · close 1 of 2</span></summary>" in html
    assert ("<span>The blowout: HOU 10, PIT 31</span><span>Final: HOU 10, PIT 13 "
            "<em class=\"sgr-miss\">✗ missed</em>") in html
    assert ("<span>The blowout: DAL 30, DET 44</span><span>Final: DAL 30, DET 44 "
            "<em class=\"sgr-hit\">✓ exact</em>") in html
    assert ("<span>The defensive battle: HOU 12, PIT 13</span><span>Final: HOU 10, PIT 13 "
            "<em class=\"sgr-push\">close") in html
    # every sim game shown, game by game; the likeliest finals nowhere
    assert "<b>Every final score we showed, game by game</b><span>3 games</span>" in html
    assert "<li>The upset: HOU 24, PIT 20 <em class=\"sgr-miss\">✗ missed</em></li>" in html
    assert "likeliest" not in html and "the final was one of them" not in html and "20–23 · 17–20" not in html
    # a game called exactly opens on everything its page showed
    assert ("<summary><b>DAL 30, DET 44</b><span>2026-12-04 · called exactly by the blowout</span></summary>"
            "<ul class=\"sgr-said\">") in html
    # every graded game behind the record's winners and misses
    assert "<summary><b>Every graded game, the sims’ score against the final</b><span>3 games</span>" in html


def test_a_record_kept_before_the_games_reads_as_it_did():
    rec = _record(_rows())
    rec["summary"]["score"].pop("games")
    rec["games"] = []
    html = _render(rec)
    if html is None:
        print("      (skipped: no node)")
        return
    assert "data-sgr-open" not in html and "data-sgr-list" not in html and "<details" not in html
    assert "<li class=\"sgr-game\"><b>the blowout</b><span>exact 1 of 2 · close 1 of 2</span></li>" in html
    assert "final scores called exactly" in html


def test_a_tile_opens_its_list_and_the_rows_look_tappable():
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    assert 'e.target.closest("[data-sgr-open]")' in js and "d.open = true;" in js
    assert 'details[data-sgr-list="${b.dataset.sgrOpen}"]' in js
    css = (ROOT / "web" / "css" / "simgame.css").read_text(encoding="utf-8")
    for rule in (".sgr-tap {", ".sgr-tap::after {", ".sgr-open > details > summary {",
                 ".sgr-open > details[open] > summary::after {", ".sgr-said {"):
        assert rule in css, rule


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(fns) - fails} tests passed.")
    sys.exit(1 if fails else 0)
