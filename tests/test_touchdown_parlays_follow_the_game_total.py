#!/usr/bin/env python3
"""The touchdown parlays follow the game's total (29 December 2026).

The owner: "the touchdown game report parlays should be based on the game total and ... other data too like we talked
about". A side's touchdowns were scaled straight with its expected points; on 5,244 team-games they rise faster
(engine/touchdowns.NFL_TD_POINTS_POWER), so a scorer of a high-scoring side was put too low and one of a low-scoring side
too high, and the parlays ranked on those chances.

  * a side's touchdowns read as ten seasons of them did, at every band of expected points, where the straight line is off;
  * a man's own chance moves with it, and QB_TD_CURVE=off puts the straight line back;
  * a stored NFL exponent fitted on the straight line is not counted on top of it; college's is read as before;
  * two scorers of one NFL team are priced a little under unrelated, two of opposite teams as unrelated, whatever weight
    the record gives a positive link; college is as it was;
  * a football game's touchdown parlays carry what its total says, in the report, on the by-game list and in the copy.

Run: python3 tests/test_touchdown_parlays_follow_the_game_total.py
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
os.environ.pop("QB_TD_CURVE", None)
from engine import gameparlays as GP                                                     # noqa: E402
from engine import parlays as P                                                          # noqa: E402
from engine import tdscale as T                                                          # noqa: E402
from engine import touchdowns as TD                                                      # noqa: E402

#: Expected points of a side and the touchdowns it scored: 5,244 regular-season team-games, 2017 to week 16 of 2026.
REAL = ((14.8, 1.33), (17.23, 1.67), (19.18, 1.88), (21.17, 2.12), (23.14, 2.40), (25.08, 2.70), (27.08, 3.09), (29.80, 3.32))


def test_a_sides_touchdowns_read_as_they_were():
    for points, real in REAL:
        assert abs(TD.expected_team_tds(points) - real) <= .2, (points, TD.expected_team_tds(points), real)
    assert abs(TD.expected_team_tds(TD.NFL_AVG_TEAM_POINTS) - TD.NFL_AVG_TEAM_OFF_TDS) < 1e-9, "the average side is as it was"
    assert TD.expected_team_tds(0) == 0 and TD.expected_team_tds(-3) == 0
    miss = lambda f: sum(abs(f(p) - r) for p, r in REAL)                                                 # noqa: E731
    straight = lambda p: p * TD.NFL_AVG_TEAM_OFF_TDS / TD.NFL_AVG_TEAM_POINTS                            # noqa: E731
    assert miss(TD.expected_team_tds) < .5 * miss(straight), (miss(TD.expected_team_tds), miss(straight))
    assert max(abs(straight(p) - r) for p, r in REAL) > .2, "the line these chances were made on was not"
    os.environ["QB_TD_CURVE"] = "off"
    try:
        assert abs(TD.expected_team_tds(29.8) - straight(29.8)) < 1e-9, "the switch"
    finally:
        del os.environ["QB_TD_CURVE"]


def _chance(total, pos):
    """One man's chance to score in an even game at this total, off the engine's own function."""
    p, *_ = __import__("test_longshots")._nfl(pos, 0.22, 0.0, float(total))
    return p


def test_a_mans_own_chance_moves_with_it():
    rate = lambda p: -math.log(1.0 - p)                                                                  # noqa: E731
    lo, hi = rate(_chance(36, "WR")), rate(_chance(58, "WR"))
    assert abs(hi / lo - (58 / 36) ** TD.NFL_TD_POINTS_POWER) < .02, (hi / lo, 58 / 36)
    os.environ["QB_TD_CURVE"] = "off"
    try:
        a, b = rate(_chance(36, "WR")), rate(_chance(58, "WR"))
        assert abs(b / a - 58 / 36) < .02, b / a
        assert lo < a and hi > b, "a low total's scorer comes down and a high total's goes up"
    finally:
        del os.environ["QB_TD_CURVE"]


def test_an_exponent_fitted_on_the_old_line_is_not_counted_twice():
    was = os.environ.get("QB_MODELS_DIR")
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["QB_MODELS_DIR"] = tmp
        try:
            for name in ("td_implied.json", "cfb_td_implied.json"):
                Path(tmp, name).write_text(json.dumps({"version": 1, "gamma": {"RB": {"g": 0.4, "n": 9000}}}))
            T._CACHE.clear()
            assert T.gamma_for("RB") == 0.0, "the NFL's old file waits for the next weekly fit"
            assert T.gamma_for("RB", "cfb") == 0.4, "college's base has not changed"
            T.save({"RB": {"g": 0.1, "n": 9000, "gain": .001, "passed": True}})
            assert T.gamma_for("RB") == 0.1, "a fit made on the new base is read"
        finally:
            T._CACHE.clear()
            if was is None:
                del os.environ["QB_MODELS_DIR"]
            else:
                os.environ["QB_MODELS_DIR"] = was


def _leg(player, team, pos, p):
    return {"player": player, "team": team, "opponent": "DET" if team == "GB" else "GB", "position": pos,
            "market": "anytime_td", "side": "Over", "line": 0.5, "p": p, "odds": 110, "book": "FanDuel", "home": "DET",
            "away": "GB"}


def test_two_scorers_are_linked_as_they_were_measured():
    game = {"home": "DET", "away": "GB", "total": 50.5, "spread": -3.0, "date": "2026-10-04"}
    back, end, other = _leg("Back One", "DET", "RB", .45), _leg("End One", "DET", "TE", .40), _leg("Back Two", "GB", "RB", .45)
    was = GP.link_weight
    try:
        for w in (0.0, 1.0):                                  # what the record says a positive link is worth
            GP.link_weight = lambda *_league: w
            mates, across = GP.ticket("nfl", [back, end], game), GP.ticket("nfl", [back, other], game)
            assert abs(across["joint"] - .45 * .45) < .0006, (w, across["joint"])
            assert abs(mates["joint"] - P.joint_two(.45, .40, -0.06)) < .0002 and mates["joint"] < .45 * .40 - .005, mates["joint"]
            assert not across["links"], "no pace said to tie them"
        college = GP.ticket("cfb", [back, other], game), GP.ticket("cfb", [back, end], game)
        assert college[0]["joint"] > .45 * .45 + .01 and abs(college[1]["joint"] - .45 * .40) < .0006, "college is as it was"
    finally:
        GP.link_weight = was


def _board(total, spread, sport="nfl"):
    b = __import__("test_each_game_gets_its_parlays").board()
    for g in b["games"]:
        g["total"], g["spread"] = total, spread
    return GP.build(b, sport)["games"][0]


def test_a_game_says_what_its_total_means():
    out = GP.td_outlook("nfl", {"home": "DET", "away": "NYG", "total": 51.5, "spread": -7.5})
    assert [(t["team"], t["points"], t["tds"]) for t in out["teams"]] == [("NYG", 22.0, 2.3), ("DET", 29.5, 3.4)], out
    assert out["land"] == {"two": 20, "three": 7} and "47.5 or more" in out["land_text"] and out["text"].endswith(out["land_text"])
    low = GP.td_outlook("nfl", {"home": "CLE", "away": "PIT", "total": 38.5, "spread": 3.0})
    assert low["land"] == {"two": 13, "three": None} and "under 44.5" in low["text"] and "three" not in low["text"], low
    assert [t["points"] for t in low["teams"]] == [20.8, 17.8], "the underdog at home is under the visitor"
    cfb = GP.td_outlook("cfb", {"home": "OSU", "away": "ORE", "total": 55.5, "spread": -3.0})
    assert "land" not in cfb and "in 100" not in cfb["text"] and cfb["teams"][1]["tds"] > 3, cfb
    for none in ({"home": "A", "away": "B", "total": None, "spread": 1}, {"home": "A", "away": "B", "total": 44, "spread": None}, {}):
        assert GP.td_outlook("nfl", none) is None
    assert GP.td_outlook("nhl", {"home": "A", "away": "B", "total": 6.5, "spread": -1.5}) is None
    g = _board(51.5, -7.5)
    assert g["scorers"] and g["td_outlook"]["total"] == 51.5
    assert "td_outlook" not in _board(51.5, None)


def test_a_game_with_no_touchdown_parlay_up_says_nothing_of_it():
    b = __import__("test_each_game_gets_its_parlays").board()
    for g in b["games"]:
        g.update(total=51.5, spread=-7.5, kickoff="2099-10-04T20:00:00-04:00", date="2099-10-04")
    b["game_parlays"] = GP.build(b, "nfl")
    x = b["game_parlays"]["games"][0]
    assert x["scorers"] and x.get("td_outlook")
    was = os.environ.pop("QB_PARLAY_POST_LATE", None)
    try:
        assert GP.post_late(b) == len(b["game_parlays"]["games"]), "long before kickoff every game waits"
    finally:
        if was is not None:
            os.environ["QB_PARLAY_POST_LATE"] = was
    assert not x["scorers"] and "td_outlook" not in x, "said above nothing"


def test_the_report_puts_it_above_its_touchdown_parlays():
    R = __import__("engine.gamereport", fromlist=["x"])
    g = _board(51.5, -7.5)

    class C:
        sport, home, away = "nfl", g["home"], g["away"]
        result = {"game_parlays": {"games": [g]}}
    sec = R.sec_parlays(C)
    kinds = [b["type"] if b["type"] != "parlays" else b["kind"] for b in sec["blocks"]]
    assert kinds.index("tdline") < kinds.index("scorers"), kinds
    text = R.to_text({"title": "x", "game": "y", "when": "z", "minutes": 1, "sections": [sec]})
    assert "Over/under 51.5: the lines expect about 22 points" in text


def test_the_page_draws_it_and_copies_it():
    node = shutil.which("node")
    if not node:
        print("  (no node: the page's part is not checked)")
        return
    g = _board(51.5, -7.5)
    js = """
const fs=require("fs"), vm=require("vm");
const ctx={console, window:{}, document:{addEventListener(){},querySelector(){return null},querySelectorAll(){return []}}, localStorage:{getItem(){return null},setItem(){}},
  escapeHtml:(s)=>String(s??"").replace(/&/g,"&amp;").replace(/</g,"&lt;"), escapeAttr:(s)=>String(s??""), slugify:(s)=>String(s||"").toLowerCase(),
  teamNameIn:(sp,a)=>`${sp}-${a}`, teamName:(a)=>a, teamMarkIn:(sp,a)=>`[mark ${a}]`, playerAvatar:()=>"", formatGameDate:(d)=>d, plural:(n,w)=>`${n} ${w}s`, setTimeout, clearTimeout, URL, Intl, Date};
ctx.window=Object.assign(ctx.window,{addEventListener(){}}); ctx.globalThis=ctx; vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[2],"utf8"),ctx);
const g=JSON.parse(fs.readFileSync(process.argv[3],"utf8")), R=ctx.window.QBReport;
const html=R.gameTickets(g,"nfl"), kept=R.gameTickets(Object.assign({},g,{kept:true}),"nfl");
const copy=R.toText?R.toText({title:"T",sections:[{key:"parlays",title:"P",blocks:[Object.assign({type:"tdline"},g.td_outlook)]}]},""):null;
console.log(JSON.stringify({html,kept,copy}));
"""
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "h.js").write_text(js)
        Path(tmp, "g.json").write_text(json.dumps(g))
        r = subprocess.run([node, str(Path(tmp, "h.js")), str(ROOT / "web/js/report.js"), str(Path(tmp, "g.json"))],
                           capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-900:]
    out = json.loads(r.stdout.strip().splitlines()[-1])
    html = out["html"]
    at = html.index('class="gr-tdl"')
    assert at < html.index("gr-parlays", at) and "Over/under 51.5" in html and "about 5.7 touchdowns expected" in html
    assert f"nfl-{g['away']}" in html and f"[mark {g['home']}]" in html, "each side by its league's own name and mark"
    assert "--n:2.3" in html and "--n:3.4" in html and "--m:3.4" in html and "20 times in 100" in html
    assert 'class="gr-tdl"' not in out["kept"], "a finished game's tickets carry their results, not what was expected"
    if out["copy"] is not None:
        assert "Over/under 51.5: the lines expect" in out["copy"]
    css = (ROOT / "web/css/report.css").read_text(encoding="utf-8")
    for cls in ("gr-tdl", "gr-tdl-head", "gr-tdl-side", "gr-tdl-who", "gr-tdl-balls", "gr-tdl-n"):
        assert f".{cls}" in css and cls in html, cls


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ok  {name}")
    print(f"\n{len(tests)} tests passed.")
