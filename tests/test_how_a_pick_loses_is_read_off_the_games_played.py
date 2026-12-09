"""How this loses: each pick's losing game scripts, counted off the games its sim already played (docs/IDEAS.md idea 1).

9 December 2026, the audit's section 9.1: "Show the sim's two likeliest losing paths and how often each happens."
engine/losepaths reads each game's script (who leads at the half, or after the first period in hockey, and by how
much; over or under the market's total) and, for each of the board's picks on the game, the scripts costing it the
most losses beyond its own average. What is held here:
  * a script is the half's lead in five bins and the final's side of the total; the words name the side and the line;
  * the paths are ranked by losses beyond the pick's average, so the game's commonest script is not named just for
    being common, and each says how often it comes up and how often the pick loses in it;
  * the football, basketball and hockey sims attach them to their picks without moving a number they count;
  * the graded sims keep the mark H20 reads (engine/losepathread), and its test reads not proven, holds and no;
  * every league's Sim Game page says them under the pick.

Run directly: `python3 tests/test_how_a_pick_loses_is_read_off_the_games_played.py`
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import homecheck  # noqa: E402
from engine import losepathread as LR  # noqa: E402
from engine import losepaths as LP  # noqa: E402


def test_a_script_is_the_half_s_lead_and_the_final_s_side_of_the_total():
    away = [10, 30, 20, 14, 7]
    home = [31, 10, 20, 17, 3]
    mid = ([0, 21, 7, 10, 7], [21, 0, 7, 3, 0])            # home by 21, away by 21, level, away by 7, away by 7
    s = LP.label(away, home, mid, ("AWY", "HOM"), 14, "at the half", 40.5)
    assert list(s["of"]) == [9, 0, 4, 2, 2], list(s["of"])
    assert s["words"][9] == "HOM lead by 14+ at the half, total over 40.5"
    assert s["words"][2] == "AWY lead by up to 13 at the half, total under 40.5"
    assert s["words"][4] == "level at the half, total under 40.5", "20-20 is under 40.5"
    assert sum(s["count"]) == 5 and s["count"][2] == 2
    hockey = LP.label([2], [3], ([0], [1]), ("A", "H"), 2, "after the first period", None)
    assert hockey["words"][6] == "H lead by 1 after the first period, total under 5.5", hockey["words"][6]
    assert LP.label([], [], ([], []), ("A", "H"), 14, "at the half") is None


def test_the_paths_are_the_losses_beyond_the_pick_s_average_not_the_commonest_script():
    # 100 games: script 0 in 60 (the pick loses 30 of them, its own rate), script 1 in 30 (loses 24), script 2 in 10
    of = bytearray([0] * 60 + [1] * 30 + [2] * 10)
    scripts = {"of": of, "words": ["common", "trailing big", "rare"], "count": [60, 30, 10]}
    out = bytearray([0] * 30 + [1] * 30 + [0] * 24 + [1] * 6 + [1] * 10)
    got = LP.paths(out, scripts)
    assert [p["how"] for p in got["loses"]] == ["trailing big"], got
    assert got["loses"][0] == {"how": "trailing big", "share": 0.3, "rate": 0.8}
    assert got["against_likeliest"] is False, "it loses its usual share in the game's commonest script"
    worse = bytearray([0] * 45 + [1] * 15 + [0] * 5 + [1] * 25 + [1] * 10)
    assert LP.paths(worse, scripts)["against_likeliest"] is True
    assert LP.paths(bytearray([1] * 100), scripts) == {}, "a pick that never loses has no losing path"
    assert LP.paths(out, None) == {} and LP.paths(None, scripts) == {}


def test_the_football_sim_says_how_each_pick_loses_without_moving_its_count():
    import test_sim_game as T
    from engine import simgame as S
    props = [{"player": "HOM Back", "team": "HOM", "market": "rush_yds", "line": 55.5, "side": "over"},
             {"player": "HOM Receiver 1", "team": "HOM", "market": "receptions", "line": 5.5, "side": "under"}]
    out = S.run(T._inputs(), trials=800, date="2026-12-07", cal_rounds=2, cal_trials=300, props=props)
    assert out["script"]["how"].endswith("total under 46.5") or out["script"]["how"].endswith("total over 46.5")
    assert 0 < out["script"]["share"] < 1
    for p in out["props"]:
        lost = 1.0 - p["hit"] - p["push"]
        assert p.get("loses"), p
        for path in p["loses"]:
            assert path["rate"] > lost and path["share"] >= LP.MIN_SHARE, (p, path)
            assert path["how"].startswith(("AWY", "HOM", "level")), path
        assert isinstance(p["against_likeliest"], bool)
    src = (ROOT / "engine" / "simgame.py").read_text(encoding="utf-8")
    body = src[src.index("def run(inputs: dict"):src.index("def payload(match")]
    assert body.index("runs = simulate(match, trials, base)") < body.index("runs.scripts = LP.label(")
    assert "**LP.paths(res, getattr(runs, \"scripts\", None))" in src
    assert "random" not in (ROOT / "engine" / "losepaths.py").read_text(encoding="utf-8"), "it draws nothing"


def test_basketball_and_hockey_say_it_too():
    for name, mid, when in (("simcourt", "runs.h1", "at the half"), ("simrink", "runs.p1", "after the first period")):
        src = (ROOT / "engine" / f"{name}.py").read_text(encoding="utf-8")
        flat = " ".join(src.split())
        assert f"runs.scripts = LP.label(runs.away, runs.home, {mid}, match.codes, LEAD_BIG, \"{when}\", inputs.get(\"total\"))" in flat, name
        assert "**LP.paths(res, getattr(runs, \"scripts\", None))" in src, name
        assert 'out["script"] = LP.likeliest(runs.scripts)' in src, name


def test_the_graded_sims_keep_the_mark_and_h20_reads_it():
    rec = (ROOT / "engine" / "simrecord.py").read_text(encoding="utf-8")
    assert '"kind", "odds", "against_likeliest")} | {"result": g})' in rec

    def rows(marked_won, rest_won, n_marked, n_rest):
        props = [{"against_likeliest": True, "result": 1.0 if i < marked_won else 0.0, "hit_prob": 0.6, "odds": -150}
                 for i in range(n_marked)]
        props += [{"against_likeliest": False, "result": 1.0 if i < rest_won else 0.0, "hit_prob": 0.6, "odds": -150}
                  for i in range(n_rest)]
        props += [{"result": 1.0, "hit_prob": 0.6}]           # graded before the mark: not read
        return [{"props": props}]

    few = LR.judge(LR.picks(rows(50, 300, 100, 500)))
    assert LR.verdict(few).startswith("not proven yet: 100 marked"), LR.verdict(few)
    weak = LR.judge(LR.picks(rows(150, 300, 400, 500)))     # 37.5% against 60%
    assert LR.verdict(weak).startswith("holds"), weak
    same = LR.judge(LR.picks(rows(240, 300, 400, 500)))     # 60% against 60%
    assert LR.verdict(same).startswith("no"), same
    assert abs(weak["marked"]["price"] - 0.6) < 1e-9 and weak["marked"]["n"] == 400
    assert "losepaths" in homecheck.CHECKS and homecheck.CHECKS["losepaths"][2] is False
    src = (ROOT / "engine" / "losepathread.py").read_text(encoding="utf-8")
    for word in ("INSERT", "UPDATE ", "DELETE", "write_text", ".commit(", "_write("):
        assert word not in src, word


def test_every_league_s_page_says_it_under_the_pick():
    sim = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    i = sim.index("function losesHTML(r) {")
    fn = sim[i:sim.index("\n  }\n", i) + 4]
    js = ("const esc = (v) => String(v).replace(/&/g, '&amp;').replace(/</g, '&lt;');\n"
          "const pct = (x) => `${Math.round(100 * x)}%`;\n" + fn
          + "console.log(JSON.stringify([losesHTML({loses: [{how: 'SEA lead by 14+ at the half, total under 44.5',"
            " share: 0.21, rate: 0.62}, {how: 'a <b>', share: 0.08, rate: 0.5}]}), losesHTML({}),"
            " losesHTML(null)]));")
    got = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert got.returncode == 0, got.stderr
    two, none, cold = json.loads(got.stdout)
    assert two == ('<details class="sg-loses"><summary>How it loses</summary><span>Loses most when SEA lead by 14+ at the '
                   'half, total under 44.5 (1 in 5 games; it loses 62% of them); or when a &lt;b> (1 in 13 games; it loses '
                   '50% of them).</span></details>'), two
    assert none == "" and cold == ""
    assert "window.QBSim = { mount, fileFor, boxThrough, words, frame, pickSims, losesHTML," in sim
    assert '<small class="sg-kindtag">${r.kind === "edge" ? "Edge" : "Most likely"}</small>${losesHTML(r)}</td>' in sim
    for name in ("simcourt", "simrink"):
        src = (ROOT / "web" / "js" / f"{name}.js").read_text(encoding="utf-8")
        assert "window.QBSim && window.QBSim.losesHTML ? window.QBSim.losesHTML(r) : \"\"" in src, name
    css = (ROOT / "web" / "css" / "simgame.css").read_text(encoding="utf-8")
    assert ".sg-loses summary { cursor: pointer; padding: 14px 0; line-height: 16px;" in css, "a thumb's height: 44px"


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
            import traceback
            traceback.print_exc()
    print(f"\n{len(fns) - fails} tests passed." if not fails else f"\n{fails} of {len(fns)} failed.")
    sys.exit(1 if fails else 0)
