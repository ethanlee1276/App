"""The Sim Games page lists every final score we recommend (7 December 2026).

Ethan: "there is no spot in the sims too see all final scores we recommend, so there needs to be a spot for that".
Each game's final as we call it sat on its own card, day by day, and a finished game fell off the list with the board.
What these hold (js/simgame.js finalsHTML, showFinals):
  * one section above the games lists each game's final as we call it, the typical game's final (the one score its
    card, its page and the record say), with who wins how often;
  * the games to come and under way come first, soonest first, each with its score so far while it is played; the
    finished ones follow, newest first, beside the real final with how near we were and whether we had the winner;
  * a game the board has as over joins the finished ones before the record grades it, and a graded game is listed once;
  * the finished part's count is the record's own (the final score tracker's), so the two never say two things;
  * each part shows four and folds the rest under one line; a fight card has no section (a fight has no score).

    python3 tests/test_the_sim_games_list_every_final_we_recommend.py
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

JS = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")


def _games():
    return [
        {"away": "DAL", "home": "SEA", "date": "2099-01-04", "kickoff": "20:15", "live": {"state": "scheduled"}},
        {"away": "HOU", "home": "PIT", "date": "2099-01-03", "kickoff": "20:20",
         "live": {"state": "live", "away_score": 7, "home_score": 10, "period": "Q3", "clock": "4:12"}},
        {"away": "GB", "home": "NO", "date": "2099-01-03", "kickoff": "13:00",
         "live": {"state": "final", "away_score": 20, "home_score": 33}},
        {"away": "KC", "home": "DEN", "date": "2099-01-05", "kickoff": "16:25"},
        {"away": "BUF", "home": "MIA", "date": "2099-01-05", "kickoff": "13:00"},
        {"away": "LAR", "home": "ARI", "date": "2099-01-05", "kickoff": "16:05"},
    ]


def _index():
    t = {"DAL": [20, 24, 0.63], "HOU": [17, 20, 0.58], "GB": [27, 20, 0.36], "KC": [20, 23, 0.55],
         "BUF": [27, 20, 0.29], "LAR": [24, 20, 0.41]}
    return {"league": "nfl", "games": [{"file": f"nfl_sim_{g['date']}_{g['away']}_{g['home']}.json", "away": g["away"],
                                        "home": g["home"], "date": g["date"], "typical": t[g["away"]][:2],
                                        "p_home_win": t[g["away"]][2]} for g in _games()]}


def _record():
    def g(d, a, h, t, f, p):
        return {"date": d, "away": a, "home": h, "typical": {"away": t[0], "home": t[1]},
                "final": {"away": f[0], "home": f[1]}, "p_home_win": p, "winner": True}
    score = {"n": 3, "exact": 1, "close": 2, "within": 3, "winner": 2}
    return {"league": "nfl", "summary": {"games": 3, "score": score},
            "games": [g("2099-01-01", "CHI", "DET", (20, 27), (17, 24), 0.71),
                      g("2099-01-01", "NYJ", "NE", (17, 20), (24, 10), 0.6),
                      g("2098-12-31", "CIN", "CLE", (23, 17), (23, 17), 0.3)]}


def _render(index, rec, games, league="nfl"):
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        return None
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');\n"
            "global.gameSlug = (g) => `${g.away}-${g.home}-${String(g.date).slice(5, 7)}${"
            "String(g.date).slice(8, 10)}`.toLowerCase();\n"
            "global.whenLabel = (d, k) => `${d}${k ? ' ' + k : ''}`;\n"
            "global.kickInstant = (g) => Date.parse(`${g.date}T${g.kickoff || '12:00'}:00Z`);\n"
            + JS + "\n"
            "const A = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "global.state = { sport: A.league, data: { games: A.games } };\n"
            "window.QBSim._test.setLeague(A.league);\n"
            "process.stdout.write(window.QBSim._test.listHTML(A.league) + '\\n@@\\n'"
            " + window.QBSim._test.finalsHTML(A.index, A.rec));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps({"index": index, "rec": rec, "games": games,
                                                                 "league": league}),
                             capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    page, finals = out.stdout.split("\n@@\n")
    return page, finals


def test_a_tab_of_its_own_lists_our_final_for_each_game():
    got = _render(_index(), _record(), _games())
    if got is None:
        print("      (skipped: no node)")
        return
    page, html = got
    # a tab of its own beside the games and the record (the games' tab first and open, so nothing lands above them)
    assert ('<button type="button" role="tab" class="subnav-btn active" data-sgl-tab="games" aria-selected="true">Games'
            in page)
    tab = '<button type="button" role="tab" class="subnav-btn" data-sgl-tab="finals" aria-selected="false">'
    assert tab + "Final scores" in page
    assert page.index('data-sgl-pane="games"') < page.index('class="sgl-card"') < page.index('data-sgl-pane="finals"')
    assert '<div class="sgl-pane" data-sgl-pane="finals" hidden><section class="sgr sgf" id="sg-finals">' in page
    assert page.index('id="sg-finals"') < page.index('id="sg-record"')
    assert "Final scores we recommend" in html
    # our final for a game to come, with who wins how often, and a door to its page
    assert ('<a class="sgf-go" href="#sim/nfl/dal-sea-0104"><b>DAL at SEA</b>' in html
            and 'Our final: <b class="sgf-score">DAL 20, SEA 24</b> · SEA wins 63%' in html)
    # under way: the score so far beside ours
    assert '<span class="sgf-live">Now: HOU 7, PIT 10 · Q3 4:12</span>' in html


def test_the_games_to_come_first_soonest_first_then_the_finished_newest_first():
    page, html = _render(_index(), _record(), _games())
    ahead = html[:html.index("Finished")]
    order = [ahead.index(f"<b>{a} at {h}</b>") for a, h in (("HOU", "PIT"), ("DAL", "SEA"), ("BUF", "MIA"),
                                                            ("LAR", "ARI"))]
    assert order == sorted(order), order
    assert "GB at NO" not in ahead, "a game the board has as over is a finished one"
    done = html[html.index("Finished"):]
    # newest first: the game over on the board (3 Jan) before the graded ones (1 Jan, 31 Dec)
    assert done.index("GB at NO") < done.index("CHI at DET") < done.index("CIN at CLE")
    assert ("Final: GB 20, NO 33 <em class=\"sgr-miss\">✗ missed</em><em class=\"sgr-miss\">✗ winner</em>"
            " · on the record once its box score is in") in done
    assert 'Final: CHI 17, DET 24 <em class="sgr-push">close</em><em class="sgr-hit">✓ winner</em>' in done
    assert 'Final: CIN 23, CLE 17 <em class="sgr-hit">✓ exact</em><em class="sgr-hit">✓ winner</em>' in done
    # the finished part's count is the record's own
    assert "the record: winner right in 2 of 3, 2 close, 1 exact" in done


def test_four_a_part_and_the_rest_folded():
    page, html = _render(_index(), _record(), _games())
    ahead = html[:html.index("Finished")]
    assert ahead.count('class="sgr-game sgf-game"') == 5
    assert '<details data-sgf="ahead"><summary><b>Show 1 more</b>' in ahead
    shown = ahead[:ahead.index("<details")]
    assert shown.count('class="sgr-game sgf-game"') == 4 and "KC at DEN" in ahead[ahead.index("<details"):]


def test_a_graded_game_is_listed_once_and_a_fight_card_has_no_section():
    rec = _record()
    rec["games"].append({"date": "2099-01-03", "away": "GB", "home": "NO", "typical": {"away": 27, "home": 20},
                         "final": {"away": 20, "home": 33}, "p_home_win": 0.36, "winner": False})
    page, html = _render(_index(), rec, _games())
    assert html.count("<b>GB at NO</b>") == 1 and "on the record once" not in html
    # nothing to list (no member's index or record): nothing drawn (the pane says why: paneNote)
    page, html = _render(None, None, _games())
    assert html == "" and 'id="sg-finals"' in page
    page, _ = _render(None, None, [], league="ufc")
    assert 'id="sg-finals"' not in page and 'data-sgl-tab="finals"' not in page and 'data-sgl-tab="record"' in page


def test_the_page_loads_it_with_the_index_and_the_record():
    i = JS.index("      host.innerHTML = listHTML(league);")
    block = JS[i:JS.index("      return;", i)]
    assert "Promise.all([ixP, recP]).then(([ix, rec]) => {" in block
    assert 'if (!showFinals(host, ix, rec)) paneNote(host.querySelector("#sg-finals"), ' in block
    assert '"our final score for every game");' in block
    assert "wireTabs(host);" in block
    css = (ROOT / "web" / "css" / "simgame.css").read_text(encoding="utf-8")
    assert ".sgf-score {" in css and ".sgf-live {" in css
    # a finished game on the board reads final whichever word the board uses
    assert 'const overOf = (g, league) => ["post", "final"].includes((g.live || {}).state)' in JS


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
