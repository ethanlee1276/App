"""The Sim Game page's parlay builder: every priced prop on a game as the 10,000 games played it
(engine/simgame.leg_bits, engine/simgameboard.game_legs), and the page counting the legs a reader picks
(js/simgame.js builderHTML, buildCount).

Ethan, 2026-11-30, on the Sim Game: "dive deaper into it and add more features and ideas too it too make it better
then intended". A same-game parlay's legs are not independent (a passer's yards and his receiver's ride together);
the sims play every leg in the same game, so the share of games in which every leg came in is the count a reader
cannot get from the legs' own chances.

Run directly: `python3 tests/test_sim_builder.py`
"""
import base64
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import simgame as S  # noqa: E402
from engine import simgameboard as SB  # noqa: E402
from engine import simrecord as SR  # noqa: E402


def _decode(b64, n):
    if b64 is None:
        return [0] * n
    raw = base64.b64decode(b64)
    return [(raw[i >> 3] >> (i & 7)) & 1 for i in range(n)]


def test_the_game_s_own_lines_are_legs_counted_off_the_same_games():
    """2026-12-02: the builder's moneyline, spread and total beside the props (engine/simgame.game_leg_bits): the home
    side to win (a tie pushes), the home side to cover its line, and the over, each a bit a game."""
    away, home = [10, 20, 17, 21], [20, 17, 17, 24]          # margins 10, -3, 0, 3; totals 30, 37, 34, 45
    rows = S.game_leg_bits(away, home, "HOM", -3.0, 37.0)
    assert [r[:4] for r in rows] == [["", "HOM", "moneyline", 0], ["", "HOM", "spread", -3.0], ["", "", "total", 37.0]]
    ml, sp, tt = rows
    assert _decode(ml[4], 4) == [1, 0, 0, 1] and _decode(ml[5], 4) == [0, 0, 1, 0], "a tie pushes the moneyline"
    assert _decode(sp[4], 4) == [1, 0, 0, 0] and _decode(sp[5], 4) == [0, 0, 0, 1], "won by three: a push at -3"
    assert _decode(tt[4], 4) == [0, 0, 0, 1] and _decode(tt[5], 4) == [0, 1, 0, 0]
    # a line the game was not given is left out; no game played, no legs
    assert [r[2] for r in S.game_leg_bits(away, home, "HOM", None, "x")] == ["moneyline"]
    assert S.game_leg_bits([], [], "HOM", -3, 40) == [] and S.game_leg_bits([1], [1, 2], "HOM") == []
    # every engine writes them beside its props (baseball's spread is its run line)
    for name, call in (("simgame", 'out["game_legs"] = game_leg_bits(runs.away, runs.home, match.home, '
                                   'inputs.get("spread"), inputs.get("total"))'),
                       ("simcourt", 'out["game_legs"] = S.game_leg_bits(runs.away, runs.home, match.home, '
                                    'inputs.get("spread"), inputs.get("total"))'),
                       ("simrink", 'out["game_legs"] = S.game_leg_bits(runs.away, runs.home, match.home, '
                                   'inputs.get("spread"), inputs.get("total"))'),
                       ("simdiamond", 'out["game_legs"] = S.game_leg_bits(runs.away, runs.home, match.home, '
                                      'inputs.get("run_line"), inputs.get("total"))')):
        assert call in (ROOT / "engine" / f"{name}.py").read_text(encoding="utf-8"), name


def test_the_builder_lists_the_game_s_lines_and_saves_them_as_the_tracker_s():
    """The page puts the game's lines first ("The game": who wins, the spread, the total), counts them with the props,
    never offers a side's win as riding with its own spread, and saves them as the tracker's own game legs
    (engine/slipgrade.clean_slip: the team picked and its number, or the total's side)."""
    from engine import slipgrade as SG
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    # 8 games: the home side wins 0, 1, 2, 4 and 7 (game 3 a tie), covers -3.5 in 0, 1 and 7, the over in 0, 1, 2, 7
    doc = dict(_DOC, away="AWY", home="HOM", date="2026-12-07",
               game_legs=[["", "HOM", "moneyline", 0, "lw==", "CA=="], ["", "HOM", "spread", -3.5, "gw==", None],
                          ["", "", "total", 44.5, "hw==", None], ["junk"], ["", "HOM", "first_half", 0, "AQ==", None]])
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n"
            "let BETS = [];\n"
            "global.mbLoad = () => BETS.slice(); global.mbSave = (b) => { BETS = b.slice(); };\n" + js + "\n"
            "const D0 = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSim._test;\n"
            "T.setLeague('nfl');\n"
            "const D = T.withGameLegs(D0);\n"
            "const W = (i, s) => T.buildLegWords(D.legs[i], s);\n"
            "T.setLeague('nhl'); const goals = W(5, 'over'); T.setLeague('nfl');\n"
            "process.stdout.write(JSON.stringify({n: D.legs.length, same: T.withGameLegs(Object.assign({}, D0,\n"
            "  {game_legs: []})).legs.length, words: [W(3, 'over'), W(3, 'under'), W(4, 'over'), W(4, 'under'),\n"
            "  W(5, 'over'), W(5, 'under'), goals],\n"
            "  list: T.builderHTML(D), count: T.buildCount(D, [[3, 'over'], [5, 'over']]),\n"
            "  tie: T.buildCount(D, [[3, 'under']]),\n"
            "  riders: T.ridersOf(D, [3, 'over']).map((r) => [r.i, r.side]),\n"
            "  entry: T.slipEntry(D, [[3, 'under'], [4, 'over'], [5, 'under'], [0, 'over']], 600, 5),\n"
            "  keys: [T.slipEntry(D, [[3, 'over'], [0, 'over']], 300, 5).slip_key,\n"
            "    T.slipEntry(D, [[3, 'under'], [0, 'over']], 300, 5).slip_key]}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps(doc), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    # the three game lines ride after the props (the engine's pairs keep their indexes); a row it can't read is left
    assert got["n"] == 6 and got["same"] == 3
    assert got["words"] == ["HOM to win", "AWY to win", "HOM −3.5", "AWY +3.5", "Over 44.5 points", "Under 44.5 points",
                            "Over 44.5 goals"], got["words"]
    lst = got["list"]
    assert lst.index('class="sgb-p sgb-game"') < lst.index('class="sgb-p"'), "the game first"
    assert "<b>The game</b>" in lst and "AWY @ HOM" in lst and 'data-find="the game moneyline to win spread' in lst
    assert ">To win</em>" in lst and 'data-leg="3" data-side="over"' in lst and ">HOM <small>63%</small>" in lst
    assert ">AWY <small>25%</small>" in lst, "the tie is neither side's"
    assert ">Spread</em>" in lst and "HOM −3.5 <small>38%</small>" in lst and "AWY +3.5 <small>63%</small>" in lst
    assert ">Total 44.5</em>" in lst and "Over <small>50%</small>" in lst
    # counted with the rest: the home side won and the over came in together in games 0, 1, 2 and 7
    assert got["count"]["won"] == 4 and got["count"]["each"] == [0.625, 0.5]
    # the away side: games 5 and 6; the tie, game 3, a push
    assert got["tie"]["won"] == 2 and got["tie"]["voids"] == 1
    # a side's win never rides with its own spread (the same thing said twice); the total may
    assert all(i != 4 for i, _side in got["riders"]), got["riders"]
    # saved: the tracker's own game legs
    e = got["entry"]
    clean = SG.clean_slip({"legs": e["legs"]})
    assert clean["dropped"] == 0 and len(clean["legs"]) == 4, clean
    ml, sp, tt = clean["legs"][:3]
    assert (ml["market"], ml["team"], ml["side"], ml["line"], ml["player"]) == ("moneyline", "AWY", "team", 0, "")
    assert (sp["market"], sp["team"], sp["side"], sp["line"]) == ("spread", "HOM", "team", -3.5)
    assert (tt["market"], tt["team"], tt["side"], tt["line"]) == ("total", "", "under", 44.5)
    assert ml["game"] == "AWY @ HOM" and e["desc"].startswith("4-leg parlay: AWY to win + HOM −3.5 + Under 44.5 points")
    # one side's win and the other's are two slips
    assert got["keys"][0] != got["keys"][1]


def test_a_sim_played_on_an_older_line_says_so():
    """2026-12-02: a game's sims are played on the line as it stood; when the board's has moved half a point or more
    since and the game has not started, its page says so (js/simgame.js movedNote), and the note hides while an
    if-he-sits version (its own moved line) is shown."""
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const T = window.QBSim._test; T.setLeague('nfl');\n"
            "const g = {home: 'HOM', away: 'AWY', spread: -4.5, total: 45.5, date: '2099-01-01', kickoff: '13:00'};\n"
            "process.stdout.write(JSON.stringify([T.movedNote({spread: -3.5, total: 44.5}, g),\n"
            "  T.movedNote({spread: -4.5, total: 45.5}, g), T.movedNote({spread: -4.5, total: 45.5, error: 1}, g),\n"
            "  T.movedNote({spread: -4.25, total: 45.5}, g), T.movedNote({spread: -3.5, total: 44.5},\n"
            "  Object.assign({}, g, {date: '2001-01-01'})), T.movedNote({spread: -3.5}, Object.assign({}, g,\n"
            "  {spread: null})), T.movedNote(null, g)]));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    moved, same, broken, small, started, no_line, none = json.loads(out.stdout)
    assert "These sims were played on HOM −3.5 · O/U 44.5." in moved and "moved to HOM −4.5 · O/U 45.5" in moved
    assert same == "" and broken == "" and small == "", "the same line, a file that failed, or less than half a point"
    assert started == "", "a game under way is graded, not played again"
    assert no_line == "" and none == ""
    src = js[js.index("function showSits("):]
    assert 'if (note) note.hidden = !!on;' in src[:src.index("function showGraded(")]
    assert '<div id="sgp-moved"></div>' in js and 'if (note) note.innerHTML = movedNote(doc, g);' in js


def test_the_list_says_how_far_the_slate_has_got_and_no_page_promises_an_hour():
    """2026-12-02: a big night's list fills game by game, soonest first (college basketball's ran to 58 games and
    more), so the Sim Games list says how many of the games still to start are simulated so far, and no viewer's
    not-yet line promises a game "within the hour" any more."""
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n"
            "global.state = {sport: 'cbb', data: {games: [\n"
            "  {away: 'AAA', home: 'BBB', date: '2099-01-01', kickoff: '19:00'},\n"
            "  {away: 'CCC', home: 'DDD', date: '2099-01-01', kickoff: '19:00'},\n"
            "  {away: 'EEE', home: 'FFF', date: '2099-01-01', kickoff: '21:00'},\n"
            "  {away: 'GGG', home: 'HHH', date: '2099-01-01', kickoff: '21:00'},\n"
            "  {away: 'III', home: 'JJJ', date: '2001-01-01', kickoff: '21:00'}]}};\n" + js + "\n"
            "const T = window.QBSim._test; T.setLeague('cbb');\n"
            "const el = {hidden: true, textContent: ''};\n"
            "const host = {querySelectorAll: () => [], querySelector: (q) => (q === '#sgl-progress' ? el : null)};\n"
            "const file = (a, h, d) => `cbb_sim_${d}_${a}_${h}.json`;\n"
            "T.decorate(host, {games: [{file: file('AAA', 'BBB', '2099-01-01')}, {file: file('III', 'JJJ', '2001-01-01')}],\n"
            "  skipped: [{file: file('GGG', 'HHH', '2099-01-01')}]});\n"
            "const first = [el.hidden, el.textContent];\n"
            "T.decorate(host, {games: ['AAA BBB', 'CCC DDD', 'EEE FFF'].map((x) => ({file: file(...x.split(' '), '2099-01-01')})),\n"
            "  skipped: [{file: file('GGG', 'HHH', '2099-01-01')}]});\n"
            "process.stdout.write(JSON.stringify({first, all: [el.hidden, el.textContent],\n"
            "  list: T.listHTML('cbb')}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    # one of the three still to start is played (the fourth can't be, the fifth is over): the rest are being played
    hidden, text = got["first"]
    assert hidden is False and text.startswith("1 of the 3 games still to start here are simulated so far."), text
    assert "The other 2 are being played, the soonest first" in text
    assert got["all"] == [True, ""], "every game played: nothing to say"
    assert '<p class="sgl-progress" id="sgl-progress" hidden></p>' in got["list"]
    for name in ("simgame", "simcourt", "simrink", "simdiamond", "simfight"):
        src = (ROOT / "web" / "js" / f"{name}.js").read_text(encoding="utf-8")
        assert "within the hour" not in src and "as soon as its turn comes" in src, name


def test_a_prop_is_a_bit_a_game():
    out = bytearray([1, 0, 2, 1, 1, 0, 0, 0, 1, 2, 0])
    assert _decode(S.bits(out, 1), len(out)) == [1, 0, 0, 1, 1, 0, 0, 0, 1, 0, 0]
    assert _decode(S.bits(out, 2), len(out)) == [0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 0]
    # no game: nothing to carry
    assert S.bits(bytearray([0, 0, 0]), 1) is None and S.bits(bytearray(), 1) is None
    # 10,000 games are 1,250 bytes
    big = bytearray([1, 0] * 5000)
    assert len(base64.b64decode(S.bits(big, 1))) == 1250 and sum(_decode(S.bits(big, 1), 10000)) == 5000


def test_every_priced_prop_on_the_game_is_kept_once():
    board = {"recommendations": [
        {"player": "HOM Receiver 1", "team": "HOM", "market": "rec_yds", "line": 60.5, "side": "over"},
        {"player": "HOM Receiver 1", "team": "HOM", "market": "rec_yds", "line": 60.5, "side": "under"},
        {"player": "HOM Receiver 1", "team": "HOM", "market": "rec_yds", "line": 70.5, "side": "over"},
        {"player": "AWY Back", "team": "AWY", "market": "rush_yds", "line": "55.5"},
        {"player": "OTH Passer", "team": "OTH", "market": "pass_yds", "line": 240.5},
        {"player": "HOM Hurt", "team": "HOM", "market": "receptions", "line": 3.5, "injury_status": "Out"},
        {"player": "HOM Odd", "team": "HOM", "market": "receptions", "line": None}],
        "td_field": [{"player": "HOM Back", "team": "HOM", "model_prob": 0.4},
                     {"player": "OTH Back", "team": "OTH", "model_prob": 0.4}]}
    g = {"home": "HOM", "away": "AWY"}
    assert SB.game_legs(board, g) == [
        {"player": "HOM Receiver 1", "team": "HOM", "market": "rec_yds", "line": 60.5},
        {"player": "HOM Receiver 1", "team": "HOM", "market": "rec_yds", "line": 70.5},
        {"player": "AWY Back", "team": "AWY", "market": "rush_yds", "line": 55.5},
        {"player": "HOM Back", "team": "HOM", "market": "anytime_td", "line": 0.5}]
    # hockey, basketball and baseball carry no touchdown field
    assert [x["market"] for x in SB.game_legs(board, g, scorers=False)] == ["rec_yds", "rec_yds", "rush_yds"]
    assert SB.game_legs({}, g) == [] and SB.game_legs(None, g) == []


def test_the_engine_carries_every_prop_as_the_games_played_it():
    sys.path.insert(0, str(ROOT / "tests"))
    import test_sim_game as T
    legs = [{"player": "HOM Receiver 1", "team": "HOM", "market": "rec_yds", "line": 60.5},
            {"player": "HOM Receiver 1", "team": "HOM", "market": "receptions", "line": 5.0},
            {"player": "HOM Back", "team": "HOM", "market": "anytime_td", "line": 0.5},
            {"player": "Nobody", "team": "HOM", "market": "rec_yds", "line": 10.5}]
    props = [dict(x, side="over") for x in legs[:3]]
    out = S.run(T._inputs(), trials=600, date="2026-12-07", cal_rounds=2, cal_trials=300, props=props, legs=legs)
    rows, n = out["legs"], out["trials"]
    assert [(r[0], r[2]) for r in rows] == [("HOM Receiver 1", "rec_yds"), ("HOM Receiver 1", "receptions"),
                                            ("HOM Back", "anytime_td")], "a player the game does not play is left out"
    # each prop's bits say what the page's own count of the same pick says
    share = {(p["player"], p["market"], p["line"]): (p["hit"], p["push"]) for p in out["props"]}
    for player, _team, mkt, line, over, push in rows:
        hit, pushed = share[(player, mkt, line)]
        assert abs(sum(_decode(over, n)) / n - hit) < 1e-3 and abs(sum(_decode(push, n)) / n - pushed) < 1e-3
    assert rows[1][5] is not None, "five catches on a line of five is a push"
    # the pairs the builder offers first index the same rows, two players apart
    assert all(0 <= p[0] < len(rows) and 0 <= p[2] < len(rows) and rows[p[0]][0] != rows[p[2]][0]
               for p in out["pairs"]), out["pairs"]
    assert "pairs" not in SR.KEEP_KEYS
    # the record keeps the game's numbers, never the props' bits
    assert "legs" not in SR.KEEP_KEYS
    # without any, no props are carried
    assert S.run(T._inputs(), trials=200, date="2026-12-07", cal_rounds=1, cal_trials=200)["legs"] == []


def test_the_pairs_that_ride_together_most_come_first():
    # eight games: A over in 0-3; B over in 0, 1 and 4 (pushed in 7); C (A's own scorer) in 0 and 5; D over in 0-5
    bit = lambda games, n=8: S.bits(bytearray(1 if g in games else 0 for g in range(n)), 1)  # noqa: E731
    rows = [["P1", "HOM", "rec_yds", 60.5, bit({0, 1, 2, 3}), None],
            ["P2", "HOM", "receptions", 5.0, bit({0, 1, 4}), bit({7})],
            ["P1", "HOM", "anytime_td", 0.5, bit({0, 5}), None],
            ["P3", "AWY", "rush_yds", 40.5, bit({0, 1, 2, 3, 4, 5}), None]]
    got = S.leg_pairs(rows, 8)
    # A with D gains most (half the games together against 38% apart), then B with D, then A with B; A never pairs
    # with its own player's scorer, and the pairs that come in no more often than apart are left out
    assert got == [[0, 0, 3, 0, 0.5, 0.375], [1, 0, 3, 0, 0.375, 0.2812], [0, 0, 1, 0, 0.25, 0.1875]], got
    assert S.leg_pairs([], 8) == [] and S.leg_pairs(rows, 0) == []
    # a leg rides in at most two of them
    assert S.leg_pairs(rows, 8, top=1) == [[0, 0, 3, 0, 0.5, 0.375]]


def test_the_pairs_carry_their_legs_for_the_record():
    rows = [["P1", "HOM", "rec_yds", 60.5, None, None], ["P2", "AWY", "rush_yds", 40.5, None, None]]
    got = S.pair_legs(rows, [[0, 0, 1, 1, 0.4, 0.3], [5, 0, 1, 0, 0.2, 0.1], "junk"])
    assert got == [{"a": {"player": "P1", "team": "HOM", "market": "rec_yds", "line": 60.5, "side": "over"},
                    "b": {"player": "P2", "team": "AWY", "market": "rush_yds", "line": 40.5, "side": "under"},
                    "together": 0.4, "apart": 0.3}], "a pair naming no row is left out"
    assert S.pair_legs(None, None) == []
    src = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    assert 'doc["pair_legs"] = S.pair_legs(doc.get("legs"), doc.get("pairs"))' in src


def test_every_file_is_played_once_more_to_carry_the_props():
    import simgame_build as B
    src = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    assert B.LEGS_KEY and src.count("legs=SB.game_legs(board, g") == 4, "every league's engine is handed the props"
    assert '+ LEGS_KEY' in src


def test_the_server_keeps_at_most_so_many_files():
    """Every Sim Game is a members' file of its own, so the server's byte cache holds at most _BOARD_CACHE_MAX of
    them, the least recently stored out first."""
    import server as SV
    saved = dict(SV._BOARD_CACHE)
    try:
        SV._BOARD_CACHE.clear()
        with SV._BOARD_LOCK:
            for i in range(SV._BOARD_CACHE_MAX + 10):
                SV._keep(f"nba_sim_{i}.json", (i, b"x", '"e"'))
            SV._keep("nba_sim_15.json", (99, b"y", '"f"'))     # stored again: the newest now
            SV._keep("one_more.json", (1, b"z", '"g"'))
        assert len(SV._BOARD_CACHE) == SV._BOARD_CACHE_MAX
        assert "nba_sim_0.json" not in SV._BOARD_CACHE and "nba_sim_10.json" not in SV._BOARD_CACHE
        assert list(SV._BOARD_CACHE)[-2:] == ["nba_sim_15.json", "one_more.json"]
        assert SV._BOARD_CACHE["nba_sim_15.json"][0] == 99
        src = (ROOT / "server.py").read_text(encoding="utf-8")
        assert "_BOARD_CACHE[name] =" not in src and "_BOARD_CACHE[key] = (" not in src, "every store goes through _keep"
    finally:
        SV._BOARD_CACHE.clear()
        SV._BOARD_CACHE.update(saved)


#: Eight games: A over in games 0-3; B over in 0, 1 and 4 and pushed in 7; C (a scorer) in 0 and 5.
_DOC = {"trials": 8, "legs": [["HOM Receiver 1", "HOM", "rec_yds", 60.5, "Dw==", None],
                              ["HOM Receiver 1", "HOM", "receptions", 5, "Ew==", "gA=="],
                              ["HOM Back", "HOM", "anytime_td", 0.5, "IQ==", None]]}


def test_the_page_counts_the_legs_a_reader_picks():
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSim._test;\n"
            "process.stdout.write(JSON.stringify({\n"
            "  both: T.buildCount(D, [[0, 'over'], [1, 'over']]),\n"
            "  under: T.buildCount(D, [[0, 'over'], [1, 'under']]),\n"
            "  one: T.buildCount(D, [[1, 'over']]),\n"
            "  scorer: T.buildCount(D, [[2, 'under']]),\n"
            "  odds: [T.fairOdds(0.25), T.fairOdds(0.75), T.fairOdds(3 / 7), T.fairOdds(0), T.fairOdds(1)],\n"
            "  list: T.builderHTML(D), none: T.builderHTML({trials: 8, legs: []}),\n"
            "  slip: T.buildSlipHTML(D, [[0, 'over'], [1, 'over']]), alone: T.buildSlipHTML(D, [[1, 'over']]),\n"
            "  empty: T.buildSlipHTML(D, []),\n"
            "  riders: T.ridersOf(D, [0, 'over']), ofB: T.ridersOf(D, [1, 'over']),\n"
            "  noRiders: T.ridersOf(D, [1, 'under']), scorer2: T.buildSlipHTML(D, [[2, 'under'], [0, 'over']]),\n"
            "  paired: T.builderHTML(Object.assign({}, D, {pairs: [[0, 0, 2, 1, 0.25, 0.1875], [0, 0, 9, 0, 0.3, 0.2]]})),\n"
            "  many: T.builderHTML(Object.assign({}, D, {pairs: [[0, 0, 2, 1, .25, .19], [0, 1, 2, 0, .2, .1],\n"
            "    [1, 0, 2, 0, .2, .1], [1, 1, 2, 1, .3, .2], [0, 0, 1, 1, .3, .2]]}))}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps(_DOC), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    # A and B over: both in games 0 and 1, B's push in 7 drops out but A lost it
    assert got["both"]["won"] == 2 and got["both"]["voids"] == 0
    assert got["both"]["each"] == [0.5, 0.375] and abs(got["both"]["apart"] - 0.1875) < 1e-12
    # B under came in where it neither went over nor pushed: 2, 3, 5 and 6, with A over in 2 and 3
    assert got["under"]["won"] == 2 and got["under"]["each"] == [0.5, 0.5]
    # B alone: in 3 games, pushed in 1 (no result)
    assert got["one"]["won"] == 3 and got["one"]["voids"] == 1
    # no touchdown from C: every game but 0 and 5
    assert got["scorer"]["won"] == 6
    assert got["odds"] == ["+300", "-300", "+133", "—", "—"]
    # the list: each player once, each prop's two sides with their shares
    lst = got["list"]
    assert got["none"] == ""
    assert lst.count('class="sgb-p"') == 2 and "Build a parlay from this game" in lst
    # each player is found by his name, his club or his props' words
    assert 'data-find="hom receiver 1 hom rec yds receptions"' in lst and 'data-find="hom back hom anytime td"' in lst
    assert "Rec Yds 60.5" in lst and "Receptions 5" in lst and "Anytime TD" in lst
    assert 'data-leg="1" data-side="over"' in lst and "Over <small>38%</small>" in lst and "Under <small>50%</small>" in lst
    assert "Yes <small>25%</small>" in lst and "No <small>75%</small>" in lst
    # the slip: every leg in, the legs apart, the fair odds, and which way the legs lean
    slip = got["slip"]
    assert "25.0%" in slip and "of the 8 games had every leg come in" in slip and "18.8%" in slip and "+300" in slip
    assert "These legs tend to come in together." in slip
    assert "H.RECEIVER 1 over 60.5 Rec Yds" in slip and "H.RECEIVER 1 over 5 Receptions" in slip
    # one leg: its odds on the games it settled, no apart and no lean
    assert "+133" in got["alone"] and "taken apart" not in got["alone"] and "tend to" not in got["alone"]
    assert "No legs yet" in got["empty"]
    # what rides with A over: B over, together in 2 of 8 games against 19% apart; B under and C either way come in
    # with it no more often than apart
    riders = got["riders"]
    assert [(r["i"], r["side"]) for r in riders] == [(1, "over")]
    assert riders[0]["together"] == 0.25 and abs(riders[0]["apart"] - 0.1875) < 1e-12
    # with B over: A over and C over, the one together more often first; with B under, nothing rides
    assert [(r["i"], r["side"]) for r in got["ofB"]] == [(0, "over"), (2, "over")]
    assert got["noRiders"] == []
    # one leg on the slip lists its riders, each a button that adds it
    assert "Legs that ride with it in the sims" in got["alone"]
    assert 'class="btn-quiet sgb-add" data-leg="0" data-side="over">+ H.RECEIVER 1 over 60.5 Rec Yds' in got["alone"]
    assert "Legs that ride with it" not in got["slip"], "only with one leg on the slip"
    # the engine's pairs at the top of the builder, each a button that adds both legs (one naming no leg is left out)
    paired = got["paired"]
    assert "The pairs on this game that came in together most often" in paired and paired.count('class="btn-quiet sgb-pair"') == 1
    assert 'data-a="0:over" data-b="2:under">+ H.RECEIVER 1 over 60.5 Rec Yds and H.BACK no TD' in paired
    assert "together 25% · apart 19%" in paired and "sgb-pair" not in got["list"] and "more pair" not in paired
    # the first three open, the rest a tap away
    many = got["many"]
    assert many.count('class="btn-quiet sgb-pair"') == 5 and "<summary>2 more pairs</summary>" in many
    assert many.index("<summary>") > many.index('data-a="1:over" data-b="2:over"')
    # a scorer's leg in its own words
    assert "H.BACK no TD" in got["scorer2"] and "anytime td" not in got["scorer2"]


def test_the_slip_says_which_leg_sank_it_most():
    """2026-12-02 (js/simgame.js buildCount's rest and only, sinkerOf): with three legs or more, each leg says how the
    rest did without it, and the slip names the leg that was the only one to miss in the most games, off the same games
    the parlay is counted on (a pushed leg drops out as a book settles it)."""
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSim._test;\n"
            "const three = [[0, 'over'], [1, 'over'], [2, 'over']], pushy = [[0, 'over'], [1, 'under'], [2, 'under']];\n"
            "const two = [[0, 'over'], [1, 'over']];\n"
            "process.stdout.write(JSON.stringify({\n"
            "  three: T.buildCount(D, three), pushy: T.buildCount(D, pushy), two: T.buildCount(D, two),\n"
            "  sinkers: [T.sinkerOf(T.buildCount(D, three)), T.sinkerOf(T.buildCount(D, pushy)),\n"
            "    T.sinkerOf(T.buildCount(D, two))],\n"
            "  slip3: T.buildSlipHTML(D, three), slip2: T.buildSlipHTML(D, two)}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps(_DOC), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    # A, B and C over: every leg in game 0 only; in game 1 the touchdown was the one leg to miss
    three = got["three"]
    assert three["won"] == 1 and three["rest"] == [0.125, 0.125, 0.25] and three["only"] == [0, 0, 0.125]
    # each leg's rest is the parlay with it taken off: A and B over came in together in 2 of the 8 (game 0 and 1)
    assert three["rest"][2] == got["two"]["won"] / 8
    # A over, B under, no TD: all three in games 2 and 3; A the one miss in 6 and 7 (B pushed in 7, so the touchdown
    # alone carried the rest there), B the one miss in game 1
    pushy = got["pushy"]
    assert pushy["won"] == 2 and pushy["rest"] == [0.5, 0.375, 0.25] and pushy["only"] == [0.25, 0.125, 0]
    # the sinker: the touchdown on the first slip, A over on the second; never on two legs
    assert got["sinkers"] == [2, 0, -1]
    slip3 = " ".join(got["slip3"].split())
    assert ("H.BACK anytime TD sank it most often: the only leg to miss in 12.5% of the games. Without it, the rest "
            "came in together in 25.0%.") in slip3, slip3
    assert slip3.count('class="sgb-wo"') == 3 and "without it, the rest came in 25.0%" in slip3
    slip2 = got["slip2"]
    assert "sank it" not in slip2 and "sgb-wo" not in slip2


def test_a_shown_game_keeps_its_own_lines_and_its_own_verdicts():
    """2026-12-02 (engine/simgame.ShownLines, mark_shown): the games shown keep their own lines before the learned
    ranges stretch the 10,000 (simfit.widen), and each carries its own verdict on every prop the builder lists, in the
    builder's order, a prop the game does not play left out as leg_bits leaves it out."""
    from array import array
    from engine import simfit as SFIT
    ry = S.STAT_NAMES.index("rec_yds")
    lines = {(0, ry): array("h", [50, 59, 70, 61])}
    shown = S.ShownLines(lines, [3, 1, 3])
    assert shown.seeds == [1, 3] and shown.lines[(0, ry)] == [59, 61] and len(shown) == 2
    SFIT.widen(lines, S.STAT_NAMES, {"rec_yds": 3.0})
    assert list(lines[(0, ry)]) != [50, 59, 70, 61], "the 10,000 stretch"
    assert shown.lines[(0, ry)] == [59, 61], "the shown games keep their own"

    def outcomes(leg):
        if leg["player"] != "A":
            return None
        return bytearray(2 if v == leg["line"] else 1 if v > leg["line"] else 0 for v in shown.lines[(0, ry)])
    legs = [{"player": "A", "team": "HOM", "market": "rec_yds", "line": 60.5},
            {"player": "Nobody", "team": "HOM", "market": "rec_yds", "line": 9.5},
            {"player": "A", "team": "HOM", "market": "rec_yds", "line": 59}]
    out = {"legs": [["A", "HOM", "rec_yds", 60.5, None, None], ["A", "HOM", "rec_yds", 59, None, None]],
           "replays": {"typical": {"seed": 3}, "upset": {"seed": 1}, "other": {"seed": 2}}}
    assert S.mark_shown(out, shown, outcomes, legs) == 2
    # game 3 (61 yards): over 60.5 and over 59; game 1 (59): under 60.5, a push on 59
    assert out["replays"]["typical"]["legs"] == "11" and out["replays"]["upset"]["legs"] == "02"
    assert "legs" not in out["replays"]["other"], "a game not kept is not marked"
    # a row that would not line up with the builder's props marks nothing
    short = {"legs": [["A", "HOM", "rec_yds", 60.5, None, None]], "replays": {"typical": {"seed": 3}}}
    assert S.mark_shown(short, shown, outcomes, legs) == 0 and "legs" not in short["replays"]["typical"]
    assert S.mark_shown(out, None, outcomes, legs) == 0


def _verdicts_match_the_box(E, out, td=()):
    """Each shown game's verdicts (mark_shown) against its own box score, the engine's PROP_STATS summed."""
    rows, names = out["legs"], [r[0] for r in out["roster"]]
    assert rows and out["replays"]
    for kind, g in out["replays"].items():
        v = g.get("legs")
        assert isinstance(v, str) and len(v) == len(rows), (kind, v)
        for j, (player, _team, mkt, line, _over, _push) in enumerate(rows):
            box = g["box"].get(str(names.index(player))) or [0] * E.NS
            x = sum(box[st] for st in E.PROP_STATS[mkt])
            if mkt in td:
                x = 1 if x > 0 else 0
            want = "2" if x == float(line) else "1" if x > float(line) else "0"
            assert v[j] == want, (kind, player, mkt, line, x, v[j])


def test_a_shown_game_s_verdicts_are_its_own_box_score():
    """The verdicts kept on each shown game are what its own box score says, with the learned ranges stretching the
    10,000 games' lines wide (football and basketball; hockey and baseball mark theirs through the same mark_shown)."""
    sys.path.insert(0, str(ROOT / "tests"))
    import test_sim_game as T
    legs = [{"player": "HOM Receiver 1", "team": "HOM", "market": "rec_yds", "line": 60.5},
            {"player": "HOM Receiver 1", "team": "HOM", "market": "receptions", "line": 5.0},
            {"player": "HOM Back", "team": "HOM", "market": "anytime_td", "line": 0.5},
            {"player": "Nobody", "team": "HOM", "market": "rec_yds", "line": 10.5}]
    out = S.run(T._inputs(), trials=600, date="2026-12-07", cal_rounds=2, cal_trials=300, legs=legs,
                fit={"rec_yds": 1.8, "receptions": 1.8})
    _verdicts_match_the_box(S, out, td=("anytime_td",))
    import test_sim_basketball as TB
    from engine import simcourt as C
    legs = [{"player": "HOM PG", "team": "HOM", "market": "pts", "line": 24.5},
            {"player": "HOM PG", "team": "HOM", "market": "pra", "line": 40.5},
            {"player": "HOM PG", "team": "HOM", "market": "ast", "line": 7.0}]
    out = C.run(TB._inputs(), trials=600, date="2026-12-06", cal_trials=200, legs=legs, fit={"pts": 1.8, "ast": 1.8})
    _verdicts_match_the_box(C, out)
    for src in ("simrink", "simdiamond"):
        code = (ROOT / "engine" / f"{src}.py").read_text(encoding="utf-8")
        assert "S.mark_shown(out, shown, lambda leg: leg_outcomes(match, shown, leg), legs)" in code, src
        assert code.index("runs.shown = S.ShownLines(") < code.index("SFIT.widen(runs.lines, STAT_NAMES, fit)"), src


def test_the_slip_offers_a_shown_game_in_which_every_leg_came_in():
    """2026-12-02 (js/simgame.js watchKinds, watchSlipHTML, watchKind): a slip whose every leg came in during a game shown
    above offers to play that game: its own verdicts for the props (never the 10,000 games' bits, which the learned
    ranges stretch), its number among the 10,000 for the game's own lines; a game kept without verdicts is never
    offered."""
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    doc = dict(_DOC, home="HOM", away="AWY",
               # the home side won games 5 and 6 (bits 5 and 6); none pushed
               game_legs=[["", "HOM", "moneyline", 0, "YA==", None]],
               # the typical game (game 0) says the catches went under, though the bits say over: its own verdicts rule
               replays={"typical": {"seed": 0, "legs": "100"}, "shootout": {"seed": 5, "legs": "112"},
                        "blowout": {"seed": 6, "legs": "110"}, "upset": {"seed": 1}})
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const T = window.QBSim._test, D = T.withGameLegs(JSON.parse(require('fs').readFileSync(0, 'utf8')));\n"
            "const clicked = [];\n"
            "const tab = (a, k, on) => ({ getAttribute: (x) => (x === a ? k : null), classList: { contains: () => on },\n"
            "  click: () => clicked.push(k) });\n"
            "const viewer = { querySelectorAll: () => [tab('data-scr-kind', 'typical', true), tab('data-scr-kind', 'shootout', false)],\n"
            "  querySelector: (q) => (q === '.sg-start' ? { hidden: false, click: () => clicked.push('start') } : null),\n"
            "  scrollIntoView: () => clicked.push('scroll') };\n"
            "const host = { querySelector: (q) => (q === '#sgp-viewer' ? viewer : null) };\n"
            "T.watchKind(host, 'shootout'); T.watchKind(host, 'typical');\n"
            "process.stdout.write(JSON.stringify({\n"
            "  ab: T.watchKinds(D, [[0, 'over'], [1, 'over']]), a: T.watchKinds(D, [[0, 'over']]),\n"
            "  win: T.watchKinds(D, [[0, 'over'], [3, 'over']]), lose: T.watchKinds(D, [[3, 'under']]),\n"
            "  none: T.watchKinds(D, []), html: T.watchSlipHTML(D, [[0, 'over'], [1, 'over']]),\n"
            "  one: T.watchSlipHTML(D, [[0, 'over']]), slip: T.buildSlipHTML(D, [[0, 'over'], [1, 'over']]),\n"
            "  old: T.watchKinds(Object.assign({}, D, {replays: {typical: {seed: 0}}}), [[0, 'over']]), clicked}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps(doc), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    # A and B over: the shootout (both over) and the blowout; not the typical game, whose own catches went under
    assert got["ab"] == ["shootout", "blowout"], got["ab"]
    assert got["a"] == ["typical", "shootout", "blowout"]
    # the game's own lines off the 10,000 games' bits at the shown game's number: the home side won 5 and 6, not 0
    assert got["win"] == ["shootout", "blowout"] and got["lose"] == ["typical"]
    assert got["none"] == [] and got["old"] == [], "no slip, or a game kept before its verdicts: nothing offered"
    html = " ".join(got["html"].split())
    assert "Every leg came in during two of the games above." in html, html
    assert 'data-watch="shootout">▶ Watch the shootout</button>' in html and "▶ Watch the blowout" in html
    assert "It came in during three of the games above." in " ".join(got["one"].split())
    assert "sgb-watch" in got["slip"]
    # the button: the shootout's own tab in the viewer above; the kind already shown starts from its start button
    assert got["clicked"] == ["shootout", "scroll", "start", "scroll"], got["clicked"]


def test_a_built_parlay_saves_to_my_bets_as_a_slip_the_live_tab_follows():
    """Saved, a built parlay is a My Bets slip (js/slip.js entryOf's shape) whose every leg passes the tracker's own
    check (engine/slipgrade.clean_slip), so the Live tab follows it and the box score settles it."""
    from engine import slipgrade as SG
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    doc = dict(_DOC, away="AWY", home="HOM", date="2026-12-07")
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n"
            "let BETS = [];\n"
            "global.mbLoad = () => BETS.slice(); global.mbSave = (b) => { BETS = b.slice(); };\n" + js + "\n"
            "const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSim._test;\n"
            "T.setLeague('nfl');\n"
            "const picks = [[0, 'over'], [2, 'under']];\n"
            "const before = T.buildSlipHTML(D, picks);\n"
            "const entry = T.slipEntry(D, picks, 450, 10);\n"
            "BETS.push(entry);\n"
            "process.stdout.write(JSON.stringify({entry, before, after: T.buildSlipHTML(D, picks),\n"
            "  one: T.buildSlipHTML(D, [[0, 'over']]), markets: T.SLIP_MARKETS}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps(doc), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    e = got["entry"]
    assert e["src"] == "slip" and e["result"] == "pending" and e["odds"] == 450 and e["stake"] == 10
    assert e["sport"] == "NFL" and e["date"] == "2026-12-07" and e["slip_key"].startswith("sg")
    assert e["desc"] == "2-leg parlay: H.RECEIVER 1 over 60.5 Rec Yds + H.BACK no TD"
    # the tracker keeps every leg: a scorer's is a "no", the game is the matchup
    clean = SG.clean_slip({"legs": e["legs"]})
    assert clean["dropped"] == 0 and len(clean["legs"]) == 2, clean
    assert clean["legs"][1]["market"] == "anytime_td" and clean["legs"][1]["side"] == "no"
    assert clean["legs"][0]["game"] == "AWY @ HOM" and clean["legs"][0]["line"] == 60.5
    # before it is saved the slip asks for the book's price and the stake; after, it says it is followed
    assert "Your book’s price" in got["before"] and "Save to My Bets" in got["before"]
    assert "Saved to My Bets · followed on the Live tab" in got["after"] and "data-sgb-odds" not in got["after"]
    assert "Save to My Bets" not in got["one"], "a single leg is no parlay"
    # every market a built parlay may save is one the tracker carries
    assert set(got["markets"]) <= set(SG.MARKETS), set(got["markets"]) - set(SG.MARKETS)


def test_our_picks_are_followed_through_the_game_on_the_field():
    """The viewer's box panel follows each of our picks through the game being played (picksNowHTML): his number so
    far, won once an over clears the line or lost once an under passes it, and the rest settled at the final."""
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    sim = {"roster": [["Hom Passer", 1, "QB"], ["Awy Wideout", 0, "WR"], ["Hom Back", 1, "RB"],
                      ["Amon-Ra St. Brown", 0, "WR"]],
           "props": [{"player": "Hom Passer", "market": "pass_yds", "side": "OVER", "line": 245.5},
                     {"player": "Awy Wideout", "market": "receptions", "side": "UNDER", "line": 4.5},
                     {"player": "Hom Back", "market": "rush_yds", "side": "OVER", "line": 60.5},
                     {"player": "Amon-Ra St.Brown", "market": "rec_yds", "side": "UNDER", "line": 80.5},
                     {"player": "Hom Back", "market": "anytime_td", "side": "OVER", "line": 0.5},
                     {"player": "Nobody Here", "market": "rec_yds", "side": "OVER", "line": 40.5},
                     {"player": "Hom Passer", "market": "tackles", "side": "OVER", "line": 2.5}]}
    box = {"0": {"py": 251, "pa": 30, "pc": 20}, "1": {"rec": 5, "recy": 61}, "2": {"ry": 44, "rtd": 0},
           "3": {"rec": 4, "recy": 72}}
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const [S, B] = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const box = new Map(Object.entries(B).map(([k, v]) => [Number(k), v]));\n"
            "const T = window.QBSim._test;\n"
            "process.stdout.write(JSON.stringify({mid: T.picksNowHTML(S, box, false),"
            " end: T.picksNowHTML(S, box, true), none: T.picksNowHTML({roster: S.roster, props: []}, box, true)}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps([sim, box]), capture_output=True, text=True,
                             timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    mid, end = got["mid"], got["end"]
    assert "OUR PICKS IN THIS GAME" in mid and got["none"] == ""
    # five picks the game plays (an unknown player and a market the box does not keep are left out)
    assert mid.count('class="sg-bx-row sg-pk') == 5 and "Nobody" not in mid and "TACKLES" not in mid
    # mid-game: the passer's over has cleared, the receiver's under has passed (lost); the rest are open
    assert 'sg-pk hit"><small>OVER 245.5 PASS YDS</small><b>H.PASSER</b><span>251 ✓' in mid, mid
    assert 'sg-pk miss"><small>UNDER 4.5 RECEPTIONS</small><b>A.WIDEOUT</b><span>5 ✗' in mid, mid
    assert '"sg-bx-row sg-pk"><small>OVER 60.5 RUSH YDS</small><b>H.BACK</b><span>44</span>' in mid, mid
    # a name the board spells another way still finds its man
    assert '"sg-bx-row sg-pk"><small>UNDER 80.5 REC YDS</small><b>A.ST. BROWN</b><span>72</span>' in mid, mid
    # at the final: the open over lost, the open under won, the scorer with no touchdown lost
    assert 'sg-pk miss"><small>OVER 60.5 RUSH YDS</small><b>H.BACK</b><span>44 ✗' in end, end
    assert 'sg-pk hit"><small>UNDER 80.5 REC YDS</small><b>A.ST. BROWN</b><span>72 ✓' in end, end
    assert 'sg-pk miss"><small>ANYTIME TD</small><b>H.BACK</b><span>— ✗' in end, end


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
