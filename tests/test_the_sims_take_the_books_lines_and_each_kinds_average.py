"""The Sim Games take the book's lines and show each kind's average (engine/simgameboard.posted, simgame.kind_average).

Ethan, 3 December, with a screenshot of an NBA Sim Game's upset ("THE UPSET · ONE OF 10,000 SIMS"): "we should go
deeper on the actual outcomes of these games and what they would most likely be. We can use book lines I feel like
as well too get a general guess of each score and player lines ... If we should be using the average outcome of each
of theses sims for each one or just 1 of 10,000 for all of them like it is already". What is held here:
  * a priced player plays to the number his posted chance implies: his projection moved toward the book's line by
    the share of the gap the board's posted chance keeps (the same where the two chances agree, the projection where
    a row has no engine chance), in every league's board reader; a Most Likely row keeps its projection (its own
    raw_prob is its display number), and the NBA's rows carry the model's chance under a name Most Likely never reads;
  * each kind of game carries its own games' average beside its game shown: how many, each side's points, each
    player's lines (the typical game's, every game's);
  * the page says how many games each kind is, their average score and the lines that moved most against every
    game's, with the book's line where the board prices it; and the watch button never reads "the the".

Run directly: `python3 tests/test_the_sims_take_the_books_lines_and_each_kinds_average.py`
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgameboard as SB  # noqa: E402


def _node():
    node = shutil.which("node") or "/opt/node22/bin/node"
    return node if Path(node).exists() else None


def _row(**kw) -> dict:
    r = {"player": "A Guard", "team": "NYK", "market": "pts", "side": "OVER", "line": 22.5, "projection": 24.0,
         "hit_prob": 0.5455, "raw_prob": 0.591}
    r.update(kw)
    return r


def test_a_priced_player_plays_to_the_number_his_posted_chance_implies():
    # the board kept half the gap: 24.0 against a 22.5 line plays at about 23.25
    assert abs(SB.posted(_row()) - 23.245) < 0.01
    # the same row from the Under's side reads the same number
    assert abs(SB.posted(_row(side="UNDER", hit_prob=1 - 0.5455, raw_prob=1 - 0.591)) - 23.245) < 0.01
    # the two chances agree: the projection itself
    assert SB.posted(_row(hit_prob=0.591)) == 24.0
    # the book leans further the same way (a juiced Over): past the line by more than half the gap
    assert 23.6 < SB.posted(_row(hit_prob=0.58)) < 24.0
    # no engine chance on the row, or a projection on its line: the projection
    assert SB.posted(_row(raw_prob=None)) == 24.0
    assert SB.posted(_row(projection=22.6, raw_prob=0.505, hit_prob=0.52)) == 22.6
    # the NBA's rows name it sim_raw_prob
    assert abs(SB.posted(_row(raw_prob=None, sim_raw_prob=0.591)) - 23.245) < 0.01
    # never below zero, and None without a projection
    assert SB.posted(_row(projection=0.3, line=1.5, raw_prob=0.2, hit_prob=0.05)) >= 0.0
    assert SB.posted({"line": 22.5}) is None
    saved = SB.SIM_POSTED
    try:
        SB.SIM_POSTED = False
        assert SB.posted(_row()) == 24.0, "the switch plays every man to his raw projection again"
    finally:
        SB.SIM_POSTED = saved


def test_every_league_reads_the_posted_number():
    from engine import simcourtboard as CB, simdiamondboard as DB, simrinkboard as RB
    nfl = SB.projections({"recommendations": [_row(market="rec_yds", line=60.5, projection=70.0, hit_prob=0.56,
                                                   raw_prob=0.62, team="KC", player="A Receiver")]})
    want = SB.posted(_row(market="rec_yds", line=60.5, projection=70.0, hit_prob=0.56, raw_prob=0.62))
    assert nfl["KC"]["A Receiver"]["rec_yds"] == want and 60.5 < want < 70.0
    nba = CB.projections({"recommendations": [_row(raw_prob=None, sim_raw_prob=0.591)]})
    assert abs(nba["NYK"]["A Guard"]["pts"] - 23.245) < 0.01
    nhl = RB.projections({"recommendations": [_row(market="sog", line=2.5, projection=3.2, hit_prob=0.56,
                                                   raw_prob=0.64, team="BOS", player="A Wing")]})
    assert 2.5 < nhl["BOS"]["A Wing"]["sog"] < 3.2
    mlb_row = _row(market="hits", line=0.5, projection=1.3, hit_prob=0.62, raw_prob=0.70, team="NYY",
                   player="A Hitter")
    mlb = DB.projections({"recommendations": [mlb_row]})
    assert 0.5 < mlb["NYY"]["hitters"]["A Hitter"]["proj"]["hits"] < 1.3
    # a Most Likely row's raw_prob is its display number, not the engine's claim: its projection stands
    likely = DB.projections({"most_likely": [mlb_row]})
    assert likely["NYY"]["hitters"]["A Hitter"]["proj"]["hits"] == 1.3


def test_the_nba_rows_carry_the_models_chance_under_their_own_name():
    from engine.hoops import NBA
    from engine.nba import pipeline as NP
    prop = {"player": "A Guard", "market": "pts", "minutes": [34, 35, 33, 36, 34, 32, 35, 34],
            "values": [24, 28, 22, 30, 26, 25, 27, 23], "is_starter": True, "spread": -4.0,
            "is_favorite": True, "rest": "1day", "game_total": 232.0, "days_off": 1, "dvp_mult": 1.04,
            "dvp_note": "Matchup: BOS allow 118.0 points a game", "line": 25.5, "over_odds": -110,
            "under_odds": -110, "book": "dk", "opponent": "BOS", "team": "NYK"}
    rec = NP.shared_recommendations([prop], tune=NBA)[0]
    assert "raw_prob" not in rec, "Most Likely reads raw_prob as the engine's claim and bars rows on it"
    assert 0.0 < rec["sim_raw_prob"] < 1.0
    src = (ROOT / "engine" / "nba" / "pipeline.py").read_text(encoding="utf-8")
    assert '"sim_raw_prob": r.get("p_model")' in src


def test_each_kind_carries_its_own_average():
    from engine import simgame as S
    from test_sim_game import _inputs
    out = S.run(_inputs(), trials=1200, date="2026-12-07", cal_rounds=3, cal_trials=300)
    trials = out["trials"] if "trials" in out else 1200
    by_name = {p["name"]: p for p in out["players"]}
    for kind, g in out["replays"].items():
        a = g["avg"]
        assert a["n"] == (trials if kind == "typical" else round(g["share"] * trials)), (kind, a["n"])
        assert a["away"] >= 0 and a["home"] >= 0 and a["lines"], kind
    typ = out["replays"]["typical"]["avg"]
    assert abs(typ["away"] - out["points"]["away"]) < 0.11 and abs(typ["home"] - out["points"]["home"]) < 0.11
    qb = by_name["HOM Quarterback"]
    assert abs(typ["lines"][str(qb["i"])]["pass_yds"] - qb["lines"]["pass_yds"]["mean"]) < 0.11
    # an upset is the underdog's win: in it the underdog outscores the favourite on average
    up = out["replays"]["upset"]["avg"]
    assert up["away"] > up["home"], up
    # each engine attaches it in its kinds loop
    for name in ("simcourt", "simrink", "simdiamond"):
        src = (ROOT / "engine" / f"{name}.py").read_text(encoding="utf-8")
        assert 'g["avg"] = S.kind_average(runs, every if kind_name == "typical" else members, avg_keys)' in src, name


def _sim():
    return {"away": "MEM", "home": "DET", "trials": 10000,
            "players": [{"i": 0, "name": "Ja Morant", "lines": {"pts": {"mean": 24.1}, "ast": {"mean": 7.4}}},
                        {"i": 1, "name": "Cade Cunningham", "lines": {"pts": {"mean": 26.0}}}],
            "props": [{"player": "Ja Morant", "market": "pts", "line": 24.5},
                      {"player": "Cade Cunningham", "market": "pts", "line": 25.5}],
            "replays": {"typical": {"avg": {"n": 10000, "away": 106.04, "home": 109.61,
                                            "lines": {"0": {"pts": 24.1, "ast": 7.4}, "1": {"pts": 26.0}}}},
                        "upset": {"avg": {"n": 4214, "away": 112.3, "home": 106.1,
                                          "lines": {"0": {"pts": 29.8, "ast": 7.6}, "1": {"pts": 23.1}}}},
                        "shootout": {"cut": 231, "avg": {"n": 2100, "away": 119.0, "home": 121.4,
                                                         "lines": {"0": {"pts": 27.0}}}},
                        "comeback": {}}}


def test_the_page_says_each_kinds_count_and_average():
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simcourt.js").read_text(encoding="utf-8")
    prog = ("global.window = global; global.document = { addEventListener() {} };\n" + js + "\n"
            "const T = window.QBSimCourt._test, sim = " + json.dumps(_sim()) + ";\n"
            "process.stdout.write(JSON.stringify({c: ['typical', 'upset', 'comeback'].map((k) => T.kindCount(sim, k)),"
            " h: ['typical', 'upset', 'shootout', 'comeback'].map((k) => T.kindAvgHTML(sim, k))}));")
    r = subprocess.run([node, "-"], input=prog, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got["c"] == ["OUR FINAL, FROM 10,000 SIMS", "4,214 OF 10,000 SIMS", "ONE OF 10,000 SIMS"]
    typ, up, shoot, none = got["h"]
    assert "On average across all 10,000: <b>MEM 106.0, DET 109.6</b>" in typ
    assert "Cunningham <b>26.0</b> pts (line 25.5)" in typ and "Morant <b>24.1</b> pts (line 24.5)" in typ
    assert "The game shown ends on our final." in typ
    assert "On average in these 4,214: <b>MEM 112.3, DET 106.1</b>" in up
    assert "Morant <b>29.8</b> pts (24.1 in all, line 24.5)" in up and "Cunningham <b>23.1</b> pts" in up
    assert "ast" not in up.split("Morant")[1].split("·")[0], "a line that hardly moved is left out"
    assert "nearest their middle" in up and "at a score books list" in shoot
    assert none == "", "a file played before the averages shows nothing"


def test_every_viewer_shows_the_average_and_never_says_the_the():
    for name, main in (("simcourt", "scr-main"), ("simgame", "sg-main"), ("simrink", "srk-main"),
                       ("simdiamond", "sdm-main")):
        src = (ROOT / "web" / "js" / f"{name}.js").read_text(encoding="utf-8")
        assert "<small>${kindCount(sim, st.kind)}</small>" in src, name
        assert f"${{kindAvgHTML(sim, st.kind)}}\n        <div class=\"{main}\">" in src, name
        assert "kindAvgHTML, kindCount" in src, name
    for name in ("simcourt", "simgame", "simrink", "simdiamond", "simfight"):
        src = (ROOT / "web" / "js" / f"{name}.js").read_text(encoding="utf-8")
        i = src.index('class="sg-start"')
        button = src[i:src.index("</button>", i)]
        assert '.replace(/^the\\s+/i, "")' in button, (name, "Watch the the upset game")
    css = (ROOT / "web" / "css" / "simgame.css").read_text(encoding="utf-8")
    assert ".sg-avg {" in css


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
