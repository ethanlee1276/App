"""Basketball reads home court (step AJV, 30 November 2026).

The projection read a player's recent games as if every one were on a neutral floor. On five seasons of ESPN's box
scores, each held out, in the board's own form, ``1 + lift * (home tonight - his rate's home share)`` was closer in
every season for college players' points, rebounds, assists (home scorers credit them freely) and threes, and their
combos by their parts; in the NBA only the assists held. A college game at a neutral site reads as neither.

    python3 tests/test_a_player_reads_home_court.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.nba import context as C                              # noqa: E402
from engine.nba.pipeline import project                         # noqa: E402

HOMES = [1, 0, 0, 1, 0, 1, 0, 0]                 # newest first: 3 of his last 8 at home
MINS = [30.0, 30.0, 30.0, 30.0, 30.0, 30.0, 30.0, 30.0]


def test_home_tonight_lifts_him_against_his_runs_home_share():
    m, note = C.home_factor("cbb", "ast", 1, HOMES, MINS)
    assert m == round(1 + 0.129 * (1 - 3 / 8), 4)
    assert "Playing at home tonight, against a recent run 38% at home" in note and "on the projection" in note
    road, note = C.home_factor("cbb", "ast", 0, HOMES, MINS)
    assert road == round(1 - 0.129 * 3 / 8, 4) and "on the road" in note
    neutral, note = C.home_factor("cbb", "pts", 0.5, HOMES, MINS)
    assert neutral == round(1 + 0.047 * (0.5 - 3 / 8), 4) and "neutral site" in note


def test_his_share_is_minutes_weighted_over_his_newest_twenty():
    homes = [1] + [0] * 19 + [1] * 10
    mins = [40.0] + [10.0] * 29
    m, _ = C.home_factor("cbb", "reb", 1, homes, mins)
    share = 40.0 / (40.0 + 19 * 10.0)
    assert m == round(1 + 0.049 * (1 - share), 4), "the 21st game on is not read; a big night weighs more"
    assert C.home_factor("cbb", "reb", 1, [], []) == (1.0, None)
    assert C.home_factor("cbb", "reb", None, HOMES, MINS) == (1.0, None), "an unknown floor reads nothing"


def test_only_what_was_measured_and_the_switch_turns_it_off():
    assert C.home_factor("nba", "pts", 1, HOMES, MINS) == (1.0, None), "the NBA's points were mixed"
    assert C.home_factor("nba", "ast", 1, HOMES, MINS)[0] == round(1 + 0.026 * (1 - 3 / 8), 4)
    assert C.home_factor("wnba", "ast", 1, HOMES, MINS) == (1.0, None)
    assert C.home_factor("nhl", "sog", 1, HOMES, MINS) == (1.0, None)
    old = os.environ.get(C.HOME_ENV)
    try:
        os.environ[C.HOME_ENV] = "off"
        assert C.home_factor("cbb", "ast", 1, HOMES, MINS) == (1.0, None) and not C.home_on()
    finally:
        if old is None:
            os.environ.pop(C.HOME_ENV, None)
        else:
            os.environ[C.HOME_ENV] = old


def test_a_combo_reads_its_parts_by_his_mix_where_every_part_has_one():
    mix = {"pts": 20.0, "reb": 5.0, "ast": 5.0}
    lift = (20 * 0.047 + 5 * 0.049 + 5 * 0.129) / 30
    assert abs(C.home_lift("cbb", "pra", mix) - lift) < 1e-12
    assert C.home_factor("cbb", "pra", 1, HOMES, MINS, mix=mix)[0] == round(1 + lift * (1 - 3 / 8), 4)
    assert C.home_lift("nba", "pra", mix) == 0.0, "the NBA's points and rebounds carry no lift"
    assert C.home_lift("cbb", "pra", None) == 0.0


def _prop(**kw):
    p = {"player": "A Guard", "team": "DUKE", "opponent": "UNC", "market": "ast", "line": 4.5, "over_odds": -110,
         "under_odds": -110, "book": "FanDuel", "minutes": [32.0] * 8, "values": [5.0] * 8, "is_starter": True,
         "spread": -3.0, "is_favorite": True, "rest": "1day"}
    p.update(kw)
    return p


def test_the_projection_multiplies_it_in_and_the_chain_says_it():
    flat = project(_prop())
    home = project(_prop(home_mult=1.08, home_note="Playing at home tonight"))
    assert home["projection"] > flat["projection"]
    keys = [st.get("key") for st in (home["chain"].get("steps") or [])]
    assert "home" in keys and "home" not in [st.get("key") for st in (flat["chain"].get("steps") or [])]
    build = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert '"home_mult": _hm, "home_note": _hn or "",' in build
    assert "0.5 if _g.get(\"neutral\")" in build


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
