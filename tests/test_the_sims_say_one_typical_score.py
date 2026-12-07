"""The sims say one typical score everywhere, and the record says what the sims expected (7 December 2026; Ethan, of
the final score tracker: "these are not making much sense and it seems like the typical score we say we recommended is
different from the typical score the sim produces so fix that").

The list's card said each side's own median ("Typical game: HOU 20, PIT 23"), a score no one game need ever end on;
the game's page played a typical game that could end 17-24; and the record graded the medians. What is held here:
  * the typical score is the typical game's own final: the list's line carries it (simgame_build.index_doc), the
    card and every league's game page say it (js/simgame.js, simcourt.js, simrink.js, simdiamond.js), and the record
    grades it (engine/simrecord._typical; each side's median only for a game kept before its typical game was);
  * every engine keeps its own odds on each score it shows (engine/simgame.score_odds: the share of its games ending
    on the score exactly and with both sides within the league's close), and the record keeps them and the
    likeliest scores' own share, so each count on the tracker stands beside what the sims expected it to come to;
  * the typical game is graded once: the other sim games shown are listed apart, each said to be one way the game
    could go rather than a forecast;
  * a football game's typical game ends on a final the sims often end on (engine/simgame.typical_final): matched on
    everything at once it could end 20-21 where the middle margin was 3, a final 17 of 10,000 games ended on.

Run directly: `python3 tests/test_the_sims_say_one_typical_score.py`
"""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402
from engine import simrecord as R  # noqa: E402


def test_the_sims_own_odds_on_each_score_shown():
    away = [20, 20, 17, 21, 24, 10]
    home = [23, 24, 24, 23, 20, 31]
    got = S.score_odds(away, home, {"typical": [20, 23], "blowout": [10, 31]}, "nfl")
    # exact: one game of six each; close (both within 3): 20-23, 20-24, 17-24 and 21-23 for the typical, 10-31 for
    # the blowout
    assert got == {"blowout": [round(1 / 6, 4), round(1 / 6, 4)], "typical": [round(1 / 6, 4), round(4 / 6, 4)]}
    assert S.score_odds([], [], {"typical": [1, 2]}, "nfl") == {}
    assert S.SCORE_CLOSE is R.SCORE_CLOSE and R.SCORE_CLOSE["nhl"] == 1
    assert S.shown_scores({"typical": {"away": 20, "home": 23}, "bad": {"away": None}}) == {"typical": [20, 23]}


def test_an_engine_keeps_its_odds_and_its_typical_game_is_the_typical_score():
    import importlib
    T = importlib.import_module("test_sim_game")
    out = S.run(T._inputs(), trials=300, date="2026-12-07", cal_rounds=1, cal_trials=150)
    odds = out["score_odds"]
    typ = out["replays"]["typical"]
    assert set(odds) == set(out["replays"]) and "typical" in odds
    for k, (ex, cl) in odds.items():
        assert 0.0 <= ex <= cl <= 1.0, (k, ex, cl)
    # the typical game's own final is a score the sims played, so its exact share is at least one game's; and it is
    # one of the commoner finals of the favourite's wins (typical_final)
    assert odds["typical"][0] >= 1 / 300 - 1e-9, (typ["away"], typ["home"], odds["typical"])
    fav_home = typ["home"] > typ["away"]
    top = max(f[2] for f in out["finals"] if (f[1] > f[0]) == fav_home)
    assert odds["typical"][0] * out["trials"] >= S.TYPICAL_COMMON * top - 1e-6, (odds["typical"], top)
    for f in ("simcourt.py", "simrink.py", "simdiamond.py"):
        src = (ROOT / "engine" / f).read_text(encoding="utf-8")
        assert '"score_odds": S.score_odds(runs.away, runs.home, S.shown_scores(replays),' in src, f
    assert '"score_odds"' in "".join(R.KEEP_KEYS) or "score_odds" in R.KEEP_KEYS


def test_the_typical_final_is_a_common_one_nearest_the_middle():
    from types import SimpleNamespace
    finals = [(20, 23)] * 10 + [(20, 21)] * 2 + [(17, 24)] * 6 + [(20, 27)] * 9 + [(23, 20)] * 4
    runs = SimpleNamespace(away=[a for a, _ in finals], home=[h for _, h in finals])
    wins = [i for i, (a, h) in enumerate(finals) if h > a]
    # the middle margin 2 and total 41 sit nearest 20-21, a final two games ended on: the commonest near it instead
    got = S.typical_final(runs, wins, 0.5, (2.0, 41.0, 13.5, 13.5))
    assert {(runs.away[i], runs.home[i]) for i in got} == {(20, 23)} and len(got) == 10
    # two as near: the commoner (20-27 against 17-24 sit the same way from a middle of margin 7 and total 44)
    got = S.typical_final(runs, wins, 0.5, (7.0, 44.0, 13.5, 13.5))
    assert {(runs.away[i], runs.home[i]) for i in got} == {(20, 27)}
    # nothing to choose from: the games as they came
    assert S.typical_final(runs, [], 0.5, (0.0, 0.0, 1.0, 1.0)) == []
    src = (ROOT / "engine" / "simgame.py").read_text(encoding="utf-8")
    assert 'common=TYPICAL_COMMON if kind_name == "typical" else None' in src and S.TYPICAL_COMMON == 0.5
    import simgame_build as B
    assert B.SHOWN_KEY == "-shown3", "every kept file played once more for its odds and its typical game"


def _row(**kw):
    base = {"date": "2026-12-06", "away": "HOU", "home": "PIT", "final": {"away": 10, "home": 13}, "winner": True,
            "sim": {"median": {"away": 21, "home": 23}, "p_home_win": 0.6},
            "shown": {"typical": [20, 23], "upset": [24, 20]},
            "likely": [[20, 23], [10, 13]], "likely_p": 0.031,
            "odds": {"typical": [0.021, 0.12], "upset": [0.004, 0.05]}}
    base.update(kw)
    return base


def test_the_record_grades_the_typical_game_and_says_what_the_sims_expected():
    assert R._typical(_row()) == [20, 23], "the typical game's own final, not each side's median"
    assert R._typical(_row(shown={})) == [21, 23], "a game kept before its typical game was: the medians"
    rows = [_row(), _row(date="2026-12-04", final={"away": 20, "home": 23}),
            _row(date="2026-11-30", shown={}, odds={}, likely_p=None)]
    t = R.score_track(rows, "nfl")
    assert t["n"] == 3 and t["exact"] == 1, t
    assert t["priced"] == 2 and abs(t["exp_exact"] - 0.04) < 1e-9 and abs(t["exp_close"] - 0.24) < 1e-9, t
    # the typical game's winner (PIT each time) won 60% of the sims' games: 1.8 of the 3 expected, all 3 came in
    assert t["win_priced"] == 3 and abs(t["exp_winner"] - 1.8) < 1e-9 and t["winner"] == 3, t
    up = t["shown"]["kinds"]["upset"]
    assert up["priced"] == 2 and abs(up["exp_exact"] - 0.008) < 1e-9 and abs(up["exp_close"] - 0.1) < 1e-9, up
    # one of the games shown landing exactly: the typical's 0.021 and the upset's 0.004 add, a game each
    sh = t["shown"]
    assert sh["priced"] == 2 and abs(sh["exp_exact"] - 0.05) < 1e-9, sh
    # two kinds that end on one score carry its one chance: counted once
    one = R.score_track([_row(shown={"typical": [20, 23], "thriller": [20, 23]},
                              odds={"typical": [0.021, 0.12], "thriller": [0.021, 0.12]})], "nfl")["shown"]
    assert abs(one["exp_exact"] - 0.021) < 1e-9, one
    unpriced = R.score_track([_row(odds={"typical": [0.021, 0.12]})], "nfl")["shown"]
    assert "exp_exact" not in unpriced, "a game whose upset carries no odds says nothing"
    lk = t["likely"]
    assert lk["priced"] == 2 and abs(lk["exp"] - 0.06) < 0.006, lk
    g = t["games"][0]
    assert g["t"] == [20, 23] and g["o"]["typical"] == [0.021, 0.12]
    # the public line says the same typical score
    assert R.public_row(_row())["typical"] == {"away": 20, "home": 23}


def test_grading_keeps_the_odds_and_the_likeliest_scores_share():
    sim = {"date": "2026-12-06", "away": "HOU", "home": "PIT", "spread": -3.0, "total": 44.0, "trials": 1000,
           "p_home_win": 0.6, "points": {"away": 20.5, "home": 23.5},
           "median": {"away": 21, "home": 23, "margin": 3, "total": 44},
           "shown": {"typical": [20, 23]}, "score_odds": {"typical": [0.021, 0.12]},
           "finals": [[20, 23, 25], [17, 20, 20], [20, 24, 18], [23, 20, 15], [24, 20, 12], [20, 17, 10], [27, 24, 9]]}
    row = R.grade_game(sim, {"away": 10, "home": 13})
    assert row["odds"] == {"typical": [0.021, 0.12]}
    assert row["likely_p"] == round(100 / 1000, 4), "the six likeliest scores' own count over the games played"
    # the typical game's own miss: 20-23 against 10-13 is the margin right and the total 20 over
    assert row["err"]["typical_margin"] == 0 and row["err"]["typical_total"] == 20
    assert R._likely_p({"trials": 0, "finals": [[1, 2, 3]]}) is None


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


def test_the_tracker_says_what_the_sims_expected_and_grades_the_typical_game_once():
    rows = [dict(_row(), brier={"win": 0.2, "cover": None, "over": None}, pit={},
                 err={"margin": 1.0, "total": 2.0, "typical_margin": None, "typical_total": None})]
    rec = {"league": "nfl", "summary": R.summary(rows, "nfl"), "games": [R.public_row(r) for r in rows]}
    html = _render(rec)
    if html is None:
        print("      (skipped: no node)")
        return
    assert ("final scores called exactly by the typical game</span>"
            "<small class=\"sgr-exp\">the sims expected 0.0</small>") in html
    assert "of the typical game</span><small class=\"sgr-exp\">the sims expected 0.1</small>" in html
    assert "likeliest scores</span><small class=\"sgr-exp\">the sims expected 0.0</small>" in html
    assert "right winner</span><small class=\"sgr-exp\">the sims expected 0.6</small>" in html
    assert "hit the final exactly</span><small class=\"sgr-exp\">the sims expected 0.0</small>" in html
    # the typical game once: the other kinds apart, said to be ways the game could go
    assert "<b>the typical game</b>" not in html and "<b>the upset</b>" in html
    assert "Each other sim game shown" in html and "not a forecast" in html
    assert "exact 0 of 1 · close 0 of 1 · the sims expected 0.0 and 0.1" in html
    # each score beside the sims' own odds on it
    assert "Typical game: HOU 20, PIT 23 (the sims gave it 2.1% exact, 12% close)" in html


def test_the_card_and_every_page_say_the_typical_games_final():
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    assert "Typical game: <b>${esc(r.away)} ${esc(tp[0])}, ${esc(r.home)} ${esc(tp[1])}</b>" in js
    assert "Array.isArray(r.typical)" in js and "typOf(sim)[0]" in js
    for f in ("simgame.js", "simcourt.js", "simrink.js", "simdiamond.js"):
        src = (ROOT / "web" / "js" / f).read_text(encoding="utf-8")
        assert "Median final:" not in src and "Typical game: ${esc(sim.away)}" in src, f
    build = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    assert 'typical = S_.shown_scores(doc.get("replays")).get("typical")' in build
    assert '| ({"typical": typical} if typical else {})' in build


if __name__ == "__main__":
    random.seed(0)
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
