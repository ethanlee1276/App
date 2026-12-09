"""Every final score a game showed counts on the record, not only our final (8 December 2026).

Ethan, with the NHL record's "Our final, game by game" open on COL at NYI (our final COL 4, NYI 2; the real one COL 2,
NYI 1, marked "✗ missed"): "We missed the typical final score, but we did get the defensive battle final score correct
because I bet that and I won that. So we also need to state that. I don't want to record just the typical final score
getting correct, but we need to record every single final score, and if we get any of those correct ... do that for
all sports."

9 December 2026, the owner, over the same record: "we shouldn't have so many likley scores on top of all of our sim
scores, that's too many, obv we will win one of them so get rid of 'our 6 likliest' and just keep the regular sim game
scores." The six likeliest finals are counted nowhere: a game's row still keeps them, and no count, line or list
reads them.

What is held here:
  * engine/simrecord checks a graded game's real final against every sim game's score its page showed: our final
    (the typical game's) and each other sim game (the upset, the defensive battle, the blowout...), never the six
    likeliest finals (game_scores, called_by); the tracker's ``every`` counts the games one of them called exactly or close, which ones
    did, the newest calls, and what the sims' own odds said the exact count would come to (each distinct score's
    chance added, only where every score carries one); each public game row says which scores called it
    (``called``, ``near``); the heartbeat's record numbers carry it (``finals``);
  * the Sim Games record leads with that count, says by which scores, and its game-by-game lists mark a game called
    by another score as called ("✓ the defensive battle called it exactly · our final missed");
  * the Final scores tab marks each finished game the same way, every score under a fold, a game just ended read
    off the index's own scores (simgame_build.index_doc carries them), and its count is the record's;
  * the Record page's Sim Games card leads with the same count;
  * every league's record carries it, each with its own close margin.

Run directly: `python3 tests/test_every_final_score_we_showed_counts.py`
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

SIMGAME_JS = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
RECORD_JS = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")


def _col_nyi(**kw):
    """The game in the screenshot: our final COL 4, NYI 2; the defensive battle's COL 2, NYI 1; the real final 2-1."""
    base = {"date": "2026-12-07", "away": "COL", "home": "NYI", "final": {"away": 2, "home": 1}, "winner": True,
            "sim": {"median": {"away": 4, "home": 2}, "p_home_win": 0.31},
            "shown": {"typical": [4, 2], "upset": [2, 3], "defense": [2, 1], "goalfest": [6, 4], "blowout": [6, 1]},
            "odds": {"typical": [0.036, 0.31], "upset": [0.03, 0.3], "defense": [0.06, 0.4], "goalfest": [0.01, 0.1],
                     "blowout": [0.012, 0.08]},
            "likely": [[3, 2], [4, 2], [2, 1], [3, 1], [4, 3], [2, 3]],
            "likely_ps": [0.07, 0.036, 0.06, 0.055, 0.05, 0.03]}
    base.update(kw)
    return base


def _rows():
    # newest first, as simrecord.rows gives them
    return [
        _col_nyi(),
        # nothing it showed was the final: our final and the sim games all missed (and the likeliest, not counted)
        {"date": "2026-12-06", "away": "OTT", "home": "MTL", "final": {"away": 2, "home": 1}, "winner": True,
         "sim": {"median": {"away": 4, "home": 2}}, "shown": {"typical": [4, 2], "blowout": [6, 2]},
         "odds": {"typical": [0.04, 0.3], "blowout": [0.01, 0.05]},
         "likely": [[4, 2], [5, 2]], "likely_ps": [0.04, 0.03]},
        # our final called it (and the likeliest list too, not counted)
        {"date": "2026-12-06", "away": "WPG", "home": "ANA", "final": {"away": 3, "home": 4}, "winner": True,
         "sim": {"median": {"away": 3, "home": 4}}, "shown": {"typical": [3, 4], "upset": [4, 2]},
         "odds": {"typical": [0.05, 0.4], "upset": [0.02, 0.2]},
         "likely": [[3, 4], [2, 3]], "likely_ps": [0.05, 0.045]},
    ]


def test_every_score_a_game_showed_is_checked():
    r = _col_nyi()
    srcs = [s for s, _ in R.game_scores(r)]
    assert srcs[0] == "typical" and srcs.count("typical") == 1, "our final first, once"
    assert {"upset", "defense", "goalfest", "blowout"} <= set(srcs) and "likely" not in srcs, srcs
    assert len(srcs) == 5, "our final and the four other sim games: the six likeliest finals are not among them"
    exact, close = R.called_by(r, R.SCORE_CLOSE["nhl"])
    assert exact == ["defense"], exact
    assert "typical" not in exact
    # nothing before the final is in
    assert R.called_by(dict(r, final=None), 1) is None
    pub = R.public_row(r, "nhl")
    assert pub["called"] == ["defense"] and "defense" in pub["near"]
    # the sim games' own field stays as it was; the likeliest list's is gone
    assert pub["shown_exact"] == ["defense"] and "likely_hit" not in pub


def test_the_tracker_counts_a_game_any_of_its_scores_called():
    t = R.score_track(_rows(), "nhl")
    ev = t["every"]
    assert ev["n"] == 3 and ev["exact"] == 2, ev
    assert t["exact"] == 1, "our final's own count stays its own"
    assert ev["by"] == {"defense": 1, "typical": 1}, ev["by"]
    # the newest call first, each with the scores that called it
    assert ev["hits"][0] == ["2026-12-07", "COL", "NYI", 2, 1, ["defense"]]
    assert ev["hits"][1] == ["2026-12-06", "WPG", "ANA", 3, 4, ["typical"]]
    # what the sims' own odds said: each distinct sim game's score's chance once (COL-NYI: 4-2 0.036, 2-3 0.03, 2-1
    # 0.06, 6-4 0.01, 6-1 0.012; OTT-MTL: 4-2 0.04, 6-2 0.01; WPG-ANA: 0.05 + 0.02)
    want = (0.036 + 0.03 + 0.06 + 0.01 + 0.012) + (0.04 + 0.01) + (0.05 + 0.02)
    assert ev["priced"] == 3 and abs(ev["exp_exact"] - want) < 1e-6, ev
    # a sim game's score with no chance of its own: that game claims no expectation; the likeliest list's chances
    # change nothing
    t2 = R.score_track([_col_nyi(odds={"typical": [0.036, 0.31]})], "nhl")
    assert "priced" not in t2["every"] and "exp_exact" not in t2["every"]
    assert R.score_track([_col_nyi(likely_ps=None)], "nhl")["every"]["priced"] == 1
    # and the tracker has no likeliest count
    assert "likely" not in t, sorted(t)
    # the heartbeat's numbers: [games, our final exact, any score exact, any score close]
    assert R.scores({"games": 3, "score": t})["finals"] == [3, 1, 2, ev["close"]]


def test_every_league_counts_every_score():
    for lg in ("nfl", "cfb", "nba", "cbb", "wnba", "nhl", "mlb"):
        t = R.score_track(_rows(), lg)
        assert t["every"]["n"] == 3 and t["every"]["exact"] == 2, lg
        assert t["within"] == R.SCORE_CLOSE.get(R._sport(lg), 3), lg


def _node():
    node = shutil.which("node") or "/opt/node22/bin/node"
    return node if Path(node).exists() else None


def _record(league="nhl"):
    rows = [dict(r, brier={"win": 0.2, "cover": None, "over": None}, pit={},
                 err={"margin": 1.0, "total": 2.0, "typical_margin": None, "typical_total": None}) for r in _rows()]
    return {"league": league, "summary": R.summary(rows, league), "games": [R.public_row(r, league) for r in rows]}


def _render_record(rec):
    node = _node()
    if not node:
        return None
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');\n" + SIMGAME_JS + "\n"
            "const R = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "window.QBSim._test.setLeague(R.league);\n"
            "process.stdout.write(window.QBSim._test.recordHTML(R));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps(rec), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return out.stdout


def test_the_record_says_the_defensive_battle_called_it():
    html = _render_record(_record())
    if html is None:
        print("      (skipped: no node)")
        return
    # the first tile: the games one of our final scores called, and by which
    track = html[html.index("Final score tracker"):]
    first = track[track.index('<div class="sgr-tiles">'):]
    first = first[:first.index("</button>")]
    assert "<b>2 of 3</b><span>games one of our final scores called exactly</span>" in first, first
    assert "by our final 1 · the defensive battle 1</small>" in first, first
    assert "the sims expected" in first
    # our final's own count stays, named as ours
    assert "<b>1 of 3</b><span>final scores called exactly by our final</span>" in html
    # the game in the screenshot: our final missed, the defensive battle called it, and the line says so
    assert ("<span>Our final: COL 4, NYI 2 (the sims gave it 3.6% exact, 31% close)</span><span>Final: COL 2, NYI 1 "
            "<em class=\"sgr-hit\">✓ the defensive battle called it exactly</em> · our final "
            "missed · right winner</span>") in html
    # a game every score missed says all of them did: its two sim games' scores, not the likeliest list's too
    assert "Final: OTT 2, MTL 1 <em class=\"sgr-miss\">✗ missed by all 2 of our scores</em> · right winner" in html
    # our final called it: exact, and nothing else claims it
    assert "Final: WPG 3, ANA 4 <em class=\"sgr-hit\">✓ exact</em> · right winner" in html
    # the six likeliest finals are on no tile, line or list
    assert "likeliest" not in html, html[html.index("likeliest") - 200:html.index("likeliest") + 100]
    # every final score, game by game, each with its verdict and everything its page showed
    assert "<b>Every final score we showed, game by game</b><span>3 games</span>" in html
    assert ("<span>Final: COL 2, NYI 1 <em class=\"sgr-hit\">✓ the defensive battle called it "
            "exactly</em> · our final missed</span><ul class=\"sgr-said\">") in html
    assert "<li>The defensive battle: COL 2, NYI 1 <em class=\"sgr-hit\">✓ exact</em></li>" in html
    # the games called exactly name the scores that called them
    assert "2026-12-07 · called exactly by the defensive battle</span>" in html
    # the record's own game lines
    assert " · called exactly by the defensive battle</span>" in html or " · called exactly by the defensive battle " in html


def test_a_close_call_by_another_score_says_which():
    """Our final missed and nothing was exact, but one of the other scores came within the league's close margin:
    the line says which came close, and that our final missed."""
    row = {"date": "2026-12-06", "away": "OTT", "home": "MTL", "final": {"away": 2, "home": 1}, "winner": True,
           "sim": {"median": {"away": 4, "home": 2}}, "shown": {"typical": [4, 2], "defense": [3, 1]},
           "likely": [[4, 2], [5, 2]]}
    rows = [dict(row, brier={"win": 0.2, "cover": None, "over": None}, pit={},
                 err={"margin": 1.0, "total": 2.0, "typical_margin": None, "typical_total": None})]
    rec = {"league": "nhl", "summary": R.summary(rows, "nhl"), "games": [R.public_row(r, "nhl") for r in rows]}
    assert rec["summary"]["score"]["every"]["close"] == 1 and rec["summary"]["score"]["every"]["exact"] == 0
    html = _render_record(rec)
    if html is None:
        print("      (skipped: no node)")
        return
    assert ("Final: OTT 2, MTL 1 <em class=\"sgr-push\">close: the defensive battle</em> · our final missed · right "
            "winner") in html, html[:400]


def _render_finals(index, rec, games, league="nhl"):
    node = _node()
    if not node:
        return None
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');\n"
            "global.gameSlug = (g) => `${g.away}-${g.home}-${String(g.date).slice(5, 7)}${"
            "String(g.date).slice(8, 10)}`.toLowerCase();\n"
            "global.whenLabel = (d, k) => `${d}${k ? ' ' + k : ''}`;\n"
            "global.kickInstant = (g) => Date.parse(`${g.date}T${g.kickoff || '12:00'}:00Z`);\n"
            + SIMGAME_JS + "\n"
            "const A = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "global.state = { sport: A.league, data: { games: A.games } };\n"
            "window.QBSim._test.setLeague(A.league);\n"
            "process.stdout.write(window.QBSim._test.finalsHTML(A.index, A.rec));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps({"index": index, "rec": rec, "games": games,
                                                                 "league": league}),
                             capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return out.stdout


def test_the_final_scores_tab_checks_every_score():
    # a game just ended on the board, not graded yet: its index row carries its other scores
    games = [{"away": "CBJ", "home": "TBL", "date": "2099-01-03", "kickoff": "19:00",
              "live": {"state": "final", "away_score": 1, "home_score": 3}}]
    index = {"league": "nhl", "games": [{"file": "nhl_sim_2099-01-03_CBJ_TBL.json", "away": "CBJ", "home": "TBL",
                                         "date": "2099-01-03", "typical": [2, 3], "p_home_win": 0.6,
                                         "shown": {"upset": [3, 2], "defense": [1, 3]},
                                         "likely": [[2, 3], [1, 2]]}]}
    html = _render_finals(index, _record(), games)
    if html is None:
        print("      (skipped: no node)")
        return
    done = html[html.index("Finished"):]
    assert ("Final: CBJ 1, TBL 3 <em class=\"sgr-hit\">✓ the defensive battle called it exactly</em> · our final "
            "close<em class=\"sgr-hit\">✓ winner</em> · on the record once its box score is in") in done, done
    assert ("Final: COL 2, NYI 1 <em class=\"sgr-hit\">✓ the defensive battle called it "
            "exactly</em> · our final missed<em class=\"sgr-hit\">✓ winner</em>") in done
    assert "likeliest" not in done, "an old index's likeliest list is read nowhere"
    # every score under a fold, each with its own mark
    assert '<details class="sgf-all"><summary>Every score we showed</summary><ul class="sgr-said">' in done
    # the count is the record's: one of our scores, then our final's own
    assert "the record: one of our scores called it exactly in 2 of 3, our final in 1; winner right in 3 of 3" in done


def test_the_record_page_leads_with_the_same_count():
    node = _node()
    if not node:
        return
    i, j = RECORD_JS.index("const REC_SIM_LEAGUES = ["), RECORD_JS.index("async function recSimsMount(")
    rec = _record()
    code = "const escapeHtml = (s) => String(s);\n" + RECORD_JS[i:j] + f"""
      console.log(JSON.stringify(recSimRowHTML("nhl", "NHL", {json.dumps(rec)})));"""
    out = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    html = json.loads(out.stdout)
    a, b = html.index("2 of 3</b><span>games one of our final scores called exactly"), html.index(
        "1 of 3</b><span>called exactly by our final")
    assert a < b, html


def test_the_index_carries_every_score_a_game_showed():
    src = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    i = src.index("def index_doc(")
    body = src[i:src.index("\ndef ", i + 10)]
    assert 'others = {k: v for k, v in shown.items() if k != "typical"}' in body
    assert '({"shown": others} if others else {})' in body
    assert '"likely"' not in body and "LIKELY_SHOWN" not in body, "the index carries the sim games' scores only"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(fns) - fails} tests passed.")
    sys.exit(1 if fails else 0)
