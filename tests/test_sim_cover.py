"""Who's guarding who in the Sim Game (engine/simgameboard.coverage_rooms, engine/simgame._seat_coverage and
credit_defense, web/js/simgame.js).

Ethan, 2026-12-01: "Also make sure we are using all of our data and shit like that for simulated games too. Like
who's guarding who and all that shit ... look at defense and how they guard certain players and teams as a whole."

What is held here:
  * the board's corners (the game report's "Who's guarding who", off the published depth chart) reach the sim's
    inputs, with the slate's corners together as the baseline;
  * a wide receiver meets the corners on the thirds of the field he is thrown to: the offense's right is the left
    corner, its left the right corner, the middle the nickel;
  * a corner who has allowed more lifts the receiver's catches and yards a target, one who has allowed less holds
    them down, by half the shrunk difference; tight ends and backs meet no corner;
  * the corner on a throw is the one credited most often with its breakup, pick or stop;
  * the sim's file carries each receiver's corner, and the page names the defender on every play.

Run directly: `python3 tests/test_sim_cover.py`
"""
import json
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402
from engine import simgameboard as SB  # noqa: E402


def _sim_tests():
    """The Sim Game's own test helpers (tests/test_sim_game.py), read when a test asks: a test file imports no
    module beside the app's own at the top (tests/test_doctor)."""
    import importlib
    return importlib.import_module("test_sim_game")


def _js(node, prog, **kw):
    """Run a node program from a file: the page's script with it is past what one command-line argument may carry
    (128 KB on Linux, 2026-12-02), so `node -e` stopped starting."""
    import os
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as fh:
        fh.write(prog)
    try:
        return subprocess.run([node, fh.name], **kw)
    finally:
        os.unlink(fh.name)


def _route_tests():
    import importlib
    return importlib.import_module("test_sim_routes")


#: The home side's corners: a soft left corner, a stingy right corner, a nickel about the league's.
CORNERS = [["HOM Left Corner", "LCB", 60, 45, 700], ["HOM Right Corner", "RCB", 60, 30, 380],
           ["HOM Nickel", "NB", 40, 26, 290]]
BASE = [2400.0, 1536.0, 17520.0]           # the slate: 64% caught, 7.3 yards a target


def _inputs(coverage=True) -> dict:
    inp = _sim_tests()._inputs()
    # the home defense lines up three corners, each with little of his own to break up
    d = inp["teams"]["HOM"]["defenders"]
    for name in ("HOM Left Corner", "HOM Right Corner", "HOM Nickel"):
        d[name] = {"tk": 3.0, "sk": 0.0, "int": 0.05, "pd": 0.2, "qbh": 0.0}
    routes = _route_tests()._routes()
    # the away side's first receiver is thrown to his right (at the left corner), the second to his left
    routes["players"] = {"AWY": {"AWY Receiver 1": {"routes": {}, "bands": {}, "sides": {"R": 80, "L": 10, "M": 10}},
                                 "AWY Receiver 2": {"routes": {}, "bands": {}, "sides": {"L": 80, "R": 10, "M": 10}},
                                 "AWY Receiver 3": {"routes": {}, "bands": {}, "sides": {"M": 70, "L": 15, "R": 15}}}}
    inp["routes"] = routes
    if coverage:
        inp["coverage"] = {"HOM": [list(c) for c in CORNERS]}
        inp["cb_base"] = list(BASE)
    return inp


def _rec(m: S.Match, name: str) -> list:
    return next(r for r in m.rec[0] if m.players[r[0]][0] == name)


def test_the_boards_corners_reach_the_sims_inputs():
    game = {"home": "HOM", "away": "AWY", "spread": -3.0, "total": 44.5, "date": "2026-12-07",
            "scan": {"coverage": {"HOM": {"corners": [
                {"name": "HOM Left Corner", "spot": "LCB", "targets": 60, "cmp": 45, "yds": 700, "status": "ACTIVE"},
                {"name": "HOM Right Corner", "spot": "RCB", "targets": 60, "cmp": 30, "yds": 380},
                {"name": "A Safety", "spot": "FS", "targets": 9, "cmp": 5, "yds": 60}]},
                "AWY": {"corners": [{"name": "AWY Corner", "spot": "LCB", "targets": 30, "cmp": 20, "yds": 250}]}}}}
    rooms = SB.coverage_rooms(game)
    assert rooms == {"HOM": [["HOM Left Corner", "LCB", 60, 45, 700], ["HOM Right Corner", "RCB", 60, 30, 380]],
                     "AWY": [["AWY Corner", "LCB", 30, 20, 250]]}, rooms
    assert SB.coverage_rooms({"home": "HOM"}) == {} and SB.coverage_rooms({"scan": {"coverage": None}}) == {}
    games = SB.board_games({"games": [game, {"home": "B", "away": "A", "spread": 1.0, "total": 40.0}]})
    g = next(x for x in games if x["home"] == "HOM")
    assert g["coverage"] == rooms and g["cb_base"] == [150.0, 95.0, 1330.0], g
    assert "coverage" not in next(x for x in games if x["home"] == "B")
    # the inputs carry each defense's corners and the slate's, beside the teams
    logs = {"HOM": {"games": []}, "AWY": {"games": []}}
    teams = {"HOM": _sim_tests()._team("HOM"), "AWY": _sim_tests()._team("AWY")}
    orig = SB.team_inputs
    try:
        SB.team_inputs = lambda code, *a, **k: teams[code]
        inp = SB.game_inputs(g, logs, {}, {}, set(), {"games": [g]})
    finally:
        SB.team_inputs = orig
    assert inp["coverage"] == rooms and inp["cb_base"] == g["cb_base"], inp.get("coverage")


def test_the_route_chart_says_which_third_each_receiver_is_thrown_to():
    import sqlite3
    from engine import simroutes as R
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE targets (sport TEXT, season INTEGER, period TEXT, game_id TEXT, play_id TEXT, player TEXT, "
              "team TEXT, opponent TEXT, position TEXT, air_yards REAL, complete INTEGER, yac REAL, yards REAL, "
              "interception INTEGER, route TEXT, side TEXT)")
    rows = [("nfl", 2025, "5", "g", f"a{i}", "Wide Out", "HOM", "AWY", "WR", 8.0, 1, 3.0, 11.0, 0, "SLANT", "M")
            for i in range(4)]
    rows += [("nfl", 2026, "9", "h", f"b{i}", "Wide Out", "HOM", "XXX", "WR", 12.0, 1, 2.0, 14.0, 0, "",
              "R" if i < 8 else "L") for i in range(10)]
    c.executemany("INSERT INTO targets VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    d = R.read(c, ["HOM", "AWY"], 2026)
    # this season counts double, as the depth does
    assert d["players"]["HOM"]["Wide Out"]["sides"] == {"M": 4, "R": 16, "L": 4}, d["players"]["HOM"]["Wide Out"]
    assert R.for_game(d, "HOM", "AWY", {"HOM": {"Wide Out"}, "AWY": set()})["players"]["HOM"]["Wide Out"]["sides"]


def test_a_receiver_meets_the_corner_on_his_side_of_the_field():
    m = S.Match(_inputs())
    by = {m.players[i][0]: picks for i, picks in m.cover[0].items()}
    # thrown to his right: the defense's left corner; to his left: its right corner; the middle: the nickel
    assert by["AWY Receiver 1"][0][:2] == ("HOM Left Corner", "LCB") and by["AWY Receiver 1"][0][2] > 0.6, by
    assert by["AWY Receiver 2"][0][:2] == ("HOM Right Corner", "RCB") and by["AWY Receiver 2"][0][2] > 0.6, by
    assert by["AWY Receiver 3"][0][:2] == ("HOM Nickel", "NB"), by
    assert all(abs(sum(w for _n, _s, w in p) - 1.0) < 1e-9 for p in by.values())
    # tight ends and backs meet no corner, and the home side, with no corners across from it, none either
    assert "AWY Tight End" not in by and "AWY Back" not in by and not m.cover[1]
    # no corners on the board: nothing moves
    plain = S.Match(_inputs(coverage=False))
    assert not plain.cover[0] and not plain.cover[1] and plain.cover_rows == [[], []]


def test_a_soft_corner_lifts_his_receiver_and_a_stingy_one_holds_him_down():
    with_c, plain = S.Match(_inputs()), S.Match(_inputs(coverage=False))
    for name, up in (("AWY Receiver 1", True), ("AWY Receiver 2", False)):
        a, b = _rec(with_c, name), _rec(plain, name)
        ypt_a, ypt_b = a[2] * a[3], b[2] * b[3]
        assert (a[2] > b[2]) == up and (ypt_a > ypt_b) == up, (name, a, b)
        # by half the shrunk difference, never the whole of it
        assert abs(ypt_a / ypt_b - 1.0) < 0.2, (name, ypt_a, ypt_b)
    # his thirds (80 right, 10 left, 10 middle, with ten of the league's 0.39/0.22/0.39 before them) at each
    # corner's yards a target, shrunk by 40 toward the slate's 7.3, half the difference
    w = {"LCB": (80 + 3.9) / 110, "RCB": (10 + 3.9) / 110, "NB": (10 + 2.2) / 110}
    ypt = {"LCB": (700 + 40 * 7.3) / 100, "RCB": (380 + 40 * 7.3) / 100, "NB": (290 + 40 * 7.3) / 80}
    want = 1.0
    for sp in w:
        want *= (ypt[sp] / 7.3) ** (0.5 * w[sp])
    a, b = _rec(with_c, "AWY Receiver 1"), _rec(plain, "AWY Receiver 1")
    assert abs((a[2] * a[3]) / (b[2] * b[3]) - want) < 0.002, ((a[2] * a[3]) / (b[2] * b[3]), want)
    # the tight end is as he was
    assert _rec(with_c, "AWY Tight End")[2:4] == _rec(plain, "AWY Tight End")[2:4]


def test_the_corner_on_a_throw_makes_its_play_most_often():
    m = S.Match(_inputs())
    m.seat_defense()
    idx = {p[0]: i for i, p in enumerate(m.players)}
    qb, wr1 = idx["AWY Quarterback"], idx["AWY Receiver 1"]
    left = idx["HOM Left Corner"]
    plays = [[1, 900, 890, 0, 2, 8, 40, S.INC, 0, qb, wr1, 0, 0, 0, None] for _ in range(600)]
    S.credit_defense(m, plays, random.Random(11).random)
    pds = [r[S.T1] for r in plays if r[S.T1] >= 0]
    assert len(pds) > 100
    # the left corner breaks up most of the throws to the man on his side, his own share of breakups small
    assert pds.count(left) / len(pds) > 0.38, (pds.count(left), len(pds))
    picks = [[1, 900, 890, 0, 2, 8, 40, S.INTERCEPTED, 0, qb, wr1, 0, 0, 0, None] for _ in range(300)]
    S.credit_defense(m, picks, random.Random(12).random)
    assert sum(1 for r in picks if r[S.T1] == left) / len(picks) > 0.3
    # without the board's corners the breakups follow the defense's own shares, the left corner seldom
    m2 = S.Match(_inputs(coverage=False))
    m2.seat_defense()
    left2 = {p[0]: i for i, p in enumerate(m2.players)}["HOM Left Corner"]
    plays2 = [[1, 900, 890, 0, 2, 8, 40, S.INC, 0, qb, wr1, 0, 0, 0, None] for _ in range(600)]
    S.credit_defense(m2, plays2, random.Random(11).random)
    pd2 = [r[S.T1] for r in plays2 if r[S.T1] >= 0]
    assert pd2.count(left2) / len(pd2) < 0.15, (pd2.count(left2), len(pd2))


def test_the_sims_file_carries_each_receivers_corner_and_the_page_names_the_defender():
    out = S.run(_inputs(), trials=600, date="2026-12-07", cal_rounds=2, cal_trials=300)
    ro = out["roster"]
    rows = {ro[g["r"]][0]: g for g in (out.get("coverage") or [[], []])[0]}
    assert rows["AWY Receiver 1"]["cb"] == "HOM Left Corner" and rows["AWY Receiver 1"]["spot"] == "LCB", rows
    g = rows["AWY Receiver 1"]
    assert g["tg"] == 60 and g["cmp"] == 0.75 and g["ypt"] == 11.7 and g["lift"] > 0, g
    assert rows["AWY Receiver 2"]["lift"] < 0 and not (out["coverage"][1]), out["coverage"]
    json.dumps(out)
    node = _sim_tests()._node()
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    ix = {p[0]: i for i, p in enumerate(ro)}
    qb, wr, lb, cb = ix["AWY Quarterback"], ix["AWY Receiver 1"], ix["HOM Linebacker"], ix["HOM Left Corner"]
    edge = ix["HOM Edge"]

    def play(kind, yds, t1=-1, t2=-1, fl=0):
        return [1, 900, 880, 0, 1, 10, 40, kind, yds, qb, wr if kind != S.SACKED else -1, fl, 0, 0, 0.5, t1, t2, -1, 0]
    plays = [play(S.PASS, 12, cb), play(S.PASS, 6, lb, cb), play(S.INC, 0, cb), play(S.INTERCEPTED, 0, cb),
             play(S.SACKED, -7, edge), play(S.RUN, 4, lb)]
    prog = ("global.window = {}; global.document = {};\n" + js + "\n"
            "const d = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "process.stdout.write(JSON.stringify(d.plays.map((r) => window.QBSim.words(d.sim, r, null).text)));")
    r = _js(node, prog, input=json.dumps({"sim": out, "plays": plays}), capture_output=True,
                       text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    said = json.loads(r.stdout)
    assert said[0].endswith("FOR 12 (H.LEFT CORNER)"), said[0]
    assert said[1].endswith("FOR 6 (H.LINEBACKER, H.LEFT CORNER)"), said[1]
    assert "INCOMPLETE TO A.RECEIVER 1" in said[2] and said[2].endswith("BROKEN UP BY H.LEFT CORNER"), said[2]
    assert "INTERCEPTED BY H.LEFT CORNER" in said[3], said[3]
    assert "SACKED BY H.EDGE FOR -7" in said[4], said[4]
    assert said[5].endswith("RUSH FOR 4 (H.LINEBACKER)"), said[5]
    # the page's who's-guarding-who table reads the file's rows
    assert "Who's guarding who" in js and "sim.coverage" in js and "Corner on him most" in js


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
