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
    # the record keeps the game's numbers, never the props' bits
    assert "legs" not in SR.KEEP_KEYS
    # without any, no props are carried
    assert S.run(T._inputs(), trials=200, date="2026-12-07", cal_rounds=1, cal_trials=200)["legs"] == []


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
            "  noRiders: T.ridersOf(D, [1, 'under']), scorer2: T.buildSlipHTML(D, [[2, 'under'], [0, 'over']])}));")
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
    # a scorer's leg in its own words
    assert "H.BACK no TD" in got["scorer2"] and "anytime td" not in got["scorer2"]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
