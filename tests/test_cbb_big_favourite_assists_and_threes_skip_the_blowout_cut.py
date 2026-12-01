"""College assists and threes read his minutes without the blowout cut (step ALA, 1 December 2026).

College borrows the WNBA's blowout curves: a big favourite's starters lose up to 5% of their minutes, the underdog 0.6
of that, each against what his base's own games carried. College minutes do fall that way (further, in fact), but on
five seasons of box scores, each held out with every live read on both sides, assists and threes read closer in every
season without the cut, and at any size from a quarter of it the other way to three quarters of it. Points and
rebounds keep the cut; the NBA keeps its own curve. The minutes the page shows keep the cut either way.

    python3 tests/test_cbb_big_favourite_assists_and_threes_skip_the_blowout_cut.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.hoops import CBB, NBA                                # noqa: E402
from engine.nba import minutes as M                              # noqa: E402
from engine.nba.pipeline import project                         # noqa: E402


def _prop(**kw):
    p = {"player": "A Guard", "team": "DUKE", "opponent": "UNC", "market": "ast", "line": 4.5, "over_odds": -110,
         "under_odds": -110, "book": "FanDuel", "minutes": [32.0] * 10, "values": [5.0] * 10, "is_starter": True,
         "spread": -20.0, "is_favorite": True, "rest": "1day"}
    p.update(kw)
    return p


def _keys(out):
    return [st.get("key") for st in (out["chain"].get("steps") or [])]


def _note(out):
    return [n for n in out.get("context", []) if n.startswith("Blowout read left off")]


def test_college_assists_and_threes_read_his_minutes_without_the_cut():
    for market, word in (("ast", "assists"), ("fg3m", "threes")):
        out = project(_prop(market=market), CBB)
        assert out["proj_min"] == 30.4, "the minutes keep the cut (0.95 for a starter past 13.5)"
        assert out["projection"] == 5.0, "five a game in 32 minutes, read at his 32 uncut minutes"
        assert "blowout" in _keys(out)
        step = next(st for st in out["chain"]["steps"] if st.get("key") == "blowout")
        assert step["mult"] == round(32.0 / 30.4, 4) and step["label"] == "Blowout minutes left off"
        note = _note(out)
        assert len(note) == 1 and f"his {word}" in note[0] and "20.0-point spread" in note[0]
        assert "+5% on the projection (measured)" in note[0]


def test_points_and_rebounds_keep_the_cut():
    for market in ("pts", "reb"):
        out = project(_prop(market=market), CBB)
        assert out["proj_min"] == 30.4 and out["projection"] == 4.75
        assert "blowout" not in _keys(out) and not _note(out)


def test_the_underdogs_share_is_left_off_too():
    out = project(_prop(spread=20.0, is_favorite=False), CBB)
    assert out["proj_min"] == round(32.0 * (1 + (0.95 - 1) * CBB.dog_haircut_share), 1)
    assert out["projection"] == 5.0 and _note(out)


def test_the_norm_his_base_games_carried_is_left_off_too():
    margins = [25, 30, 18, 22, 27, 20, 31, 19, 24, 26]           # a club that wins big
    out = project(_prop(spread=-2.0, margins=margins), CBB)
    assert out["proj_min"] > 32.0, "the minutes read his blowout-heavy base back up for a close game"
    assert out["projection"] == 5.0, "assists read the minutes without either"
    note = _note(out)
    assert note and "% on the projection (measured)" in note[0] and "-" in note[0].split("—")[-1]
    pts = project(_prop(market="pts", spread=-2.0, margins=margins), CBB)
    assert pts["projection"] > 5.0, "points keep the norm"


def test_a_close_game_with_a_plain_base_reads_nothing():
    out = project(_prop(spread=-3.0), CBB)
    assert out["projection"] == 5.0 and "blowout" not in _keys(out) and not _note(out)
    walk = project(_prop(spread=0.0, is_favorite=False), CBB)
    assert walk["projection"] == 5.0 and "blowout" not in _keys(walk), "the neutral walk is untouched"


def test_the_nba_keeps_its_cut_and_the_switch_turns_it_off():
    assert project(_prop(), NBA)["projection"] == 4.75
    assert M.blowout_skip("cbb", "ast") and M.blowout_skip("cbb", "fg3m")
    assert not M.blowout_skip("cbb", "pts") and not M.blowout_skip("cbb", "pra")
    assert not M.blowout_skip("nba", "ast") and not M.blowout_skip("wnba", "fg3m")
    old = os.environ.get(M.BLOWOUT_SKIP_ENV)
    try:
        os.environ[M.BLOWOUT_SKIP_ENV] = "off"
        assert not M.blowout_skip("cbb", "ast")
        assert project(_prop(), CBB)["projection"] == 4.75, "off, assists take the cut as before"
    finally:
        if old is None:
            os.environ.pop(M.BLOWOUT_SKIP_ENV, None)
        else:
            os.environ[M.BLOWOUT_SKIP_ENV] = old


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
