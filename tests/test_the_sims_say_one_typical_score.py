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
    everything at once it could end 20-21 where the middle margin was 3, a final 17 of 10,000 games ended on;
  * the tiles a score's own odds do not cover say what the sims expected too (engine/simgame.score_expect): the
    typical game's average miss on a side's score, and one of the games shown landing close, counted game by game
    since two scores a point apart are close to the same finals (their odds would add to more than the whole).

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
    # one of the games shown landing exactly: their distinct scores' own odds added; close: at least the likeliest
    # kind's own and no more than their sum
    ex_any, cl_any = out["score_exp"]["any"]
    distinct = {(g["away"], g["home"]): odds[k][0] for k, g in out["replays"].items()}
    assert abs(ex_any - sum(distinct.values())) < 1e-3, (ex_any, distinct)
    assert max(o[1] for o in odds.values()) - 1e-9 <= cl_any <= sum(o[1] for o in odds.values()) + 1e-9, cl_any
    assert 0.0 < out["score_exp"]["miss"] < 30.0, out["score_exp"]
    for f in ("simcourt.py", "simrink.py", "simdiamond.py"):
        src = (ROOT / "engine" / f).read_text(encoding="utf-8")
        assert '"score_odds": S.score_odds(runs.away, runs.home, S.shown_scores(replays),' in src, f
        assert '"score_exp": S.score_expect(runs.away, runs.home, S.shown_scores(replays),' in src, f
    assert "score_odds" in R.KEEP_KEYS and "score_exp" in R.KEEP_KEYS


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
    assert 'common=TYPICAL_COMMON if kind_name == "typical" else KIND_COMMON' in src and S.TYPICAL_COMMON == 0.5
    import simgame_build as B
    assert B.SHOWN_KEY == "-shown4", "every kept file played once more for its odds, its typical game and score_exp"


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
    # the six likeliest finals are counted nowhere (9 December), though each row keeps its list and its share
    assert "likely" not in t, sorted(t)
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
    assert ("final scores called exactly by our final</span>"
            "<small class=\"sgr-exp\">the sims expected 0.02</small>") in html
    assert "of our final</span><small class=\"sgr-exp\">the sims expected 0.1</small>" in html
    assert "likeliest" not in html, "the six likeliest finals are on no tile (9 December)"
    assert "right winner</span><small class=\"sgr-exp\">the sims expected 0.6</small>" in html
    # every sim game's score the game showed, one count (8 December): none was the final (the likeliest list had it,
    # and is counted nowhere since 9 December), and each score's own chance adds up to what the sims expected
    assert ("<b>0 of 1</b><span>games one of our final scores called exactly</span>"
            "<small class=\"sgr-exp\">the sims expected 0.03</small></button>") in html
    # a small count reads to two places, so it never says "expected 0.0" of a twentieth
    assert "the sims expected 0.0<" not in html and "the sims expected 0.0 " not in html
    # the typical game once: the other kinds apart, said to be ways the game could go
    assert "<b>the typical game</b>" not in html and "<b>our final</b>" not in html and "<b>the upset</b>" in html
    assert "Each other sim game shown" in html and "not a forecast" in html
    assert "exact 0 of 1 · close 0 of 1 · the sims expected under 0.01 and 0.05" in html
    # each score beside the sims' own odds on it
    assert "Our final: HOU 20, PIT 23 (the sims gave it 2.1% exact, 12% close)" in html


def test_what_the_other_tiles_should_come_to():
    away = [20, 20, 17, 21, 24, 10]
    home = [23, 24, 24, 23, 20, 31]
    shown = {"typical": [20, 23], "thriller": [21, 23], "blowout": [10, 31]}
    got = S.score_expect(away, home, shown, "nfl")
    # exact: 20-23, 21-23 and 10-31, three of six; close: every game near one of them (24-20 near the 21-23 alone),
    # where the kinds' own close shares (4, 4 and 1 of 6) would add to more than every game
    assert got["any"] == [0.5, 1.0], got
    kinds = S.score_odds(away, home, shown, "nfl")
    assert sum(v[1] for v in kinds.values()) > 1.0
    # the typical game's miss on a side: (0 + 1 + 4 + 1 + 7 + 18) over the twelve sides
    assert got["miss"] == round(31 / 12, 2), got
    assert S.score_expect(away, home, {"blowout": [10, 31]}, "nfl") == {"any": [round(1 / 6, 4), round(1 / 6, 4)]}
    assert S.score_expect([], [], shown, "nfl") == {} and S.score_expect(away, home, {}, "nfl") == {}


def test_the_record_says_what_the_sims_expected_of_the_miss_and_of_any_close():
    rows = [_row(exp={"any": [0.03, 0.2], "miss": 7.5}),
            _row(date="2026-12-04", final={"away": 20, "home": 23}, exp={"any": [0.03, 0.25], "miss": 8.0}),
            _row(date="2026-11-30", odds={}, exp={})]
    t = R.score_track(rows, "nfl")
    # the sims' 7.5 and 8.0 average 7.75 over the two games that carry it, whose own miss was 10 a side and none
    assert t["miss_priced"] == 2 and t["exp_miss"] == 7.75 and t["miss_of_priced"] == 5.0, t
    assert abs(t["side_miss"] - 20 / 3) < 0.01, "the tile's own miss is every game's"
    sh = t["shown"]
    # any close: each game's own share (0.2 and 0.25), not the kinds' close odds added
    assert sh["close_priced"] == 2 and abs(sh["exp_close"] - 0.45) < 1e-9, sh
    # any exact: the game's own count where it carries one (0.03, not its kinds' 0.021 + 0.004), none unpriced
    assert sh["priced"] == 2 and abs(sh["exp_exact"] - 0.06) < 1e-9, sh
    # a game graded before score_exp: the odds added as before, and no close expectation
    old = R.score_track([_row()], "nfl")
    assert "exp_miss" not in old and "exp_close" not in old["shown"] and abs(old["shown"]["exp_exact"] - 0.025) < 1e-9
    # grading keeps it, a file without it keeps nothing
    sim = {"date": "2026-12-06", "away": "HOU", "home": "PIT", "trials": 1000, "p_home_win": 0.6,
           "score_exp": {"any": [0.03, 0.2], "miss": 7.5}}
    assert R.grade_game(sim, {"away": 10, "home": 13})["exp"] == {"any": [0.03, 0.2], "miss": 7.5}
    assert R.grade_game(dict(sim, score_exp=None), {"away": 10, "home": 13})["exp"] == {}
    assert R._exp_of({"score_exp": {"any": [1], "miss": "x"}}) == {}


def test_the_tracker_says_the_sims_miss_and_any_close():
    rows = [dict(_row(exp={"any": [0.03, 0.2], "miss": 7.5}), brier={"win": 0.2, "cover": None, "over": None}, pit={},
                 err={"margin": 1.0, "total": 2.0, "typical_margin": None, "typical_total": None}),
            dict(_row(date="2026-12-04", exp={}), brier={"win": 0.2, "cover": None, "over": None}, pit={},
                 err={"margin": 1.0, "total": 2.0, "typical_margin": None, "typical_total": None})]
    rec = {"league": "nfl", "summary": R.summary(rows, "nfl"), "games": [R.public_row(r) for r in rows]}
    html = _render(rec)
    if html is None:
        print("      (skipped: no node)")
        return
    assert ("average miss on a team's score</span><small class=\"sgr-exp\">the sims expected 7.5 pts in the 1 game "
            "they priced, which missed by 10.0</small>") in html
    assert ("within 3 pts</span><small class=\"sgr-exp\">the sims expected 0.2 in the 1 game they priced"
            "</small>") in html
    # every game priced: no "in the ... games they priced"
    one = [rows[0]]
    html = _render({"league": "nfl", "summary": R.summary(one, "nfl"), "games": [R.public_row(r) for r in one]})
    assert "average miss on a team's score</span><small class=\"sgr-exp\">the sims expected 7.5 pts</small>" in html


def test_the_card_and_every_page_say_the_typical_games_final():
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    # one name for the one score (7 December): the list's card, the finals tab and every page say "Our final"
    assert "Our final: <b>${esc(r.away)} ${esc(tp[0])}, ${esc(r.home)} ${esc(tp[1])}</b>" in js
    assert "Array.isArray(r.typical)" in js and "typOf(sim)[0]" in js
    for f in ("simgame.js", "simcourt.js", "simrink.js", "simdiamond.js"):
        src = (ROOT / "web" / "js" / f).read_text(encoding="utf-8")
        assert "Median final:" not in src and "Our final (the typical game): ${esc(sim.away)}" in src, f
    build = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    assert 'shown = S_.shown_scores(doc.get("replays"))' in build and 'typical = shown.get("typical")' in build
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
