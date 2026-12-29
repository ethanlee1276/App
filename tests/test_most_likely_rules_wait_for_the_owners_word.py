"""Most Likely's three new rules are built and off (engine/likelyrules, 29 December 2026).

The NBA's box-score check, the NFL's near-even prop and college football's dear touchdown were each read on the record; the
owner says whether they go on. What these hold:

  * off, every list is as it was, and nothing more is read;
  * on, a new pick the rule minds is no pick, the counts say why, and the reports' parlays still see it;
  * a pick already posted stays, on the main list and where only the matchup picks made it;
  * a pick it keeps off leaves its seat empty: the next likeliest, which no replay read, does not take it;
  * each rule is its own league's alone, and one switch turns on one rule.

    python3 tests/test_most_likely_rules_wait_for_the_owners_word.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import likely as K                                   # noqa: E402
from engine import likelyboard as B                              # noqa: E402
from engine import likelyrules as R                              # noqa: E402
from engine import potd                                          # noqa: E402
from engine import secondlooks                                   # noqa: E402

SWITCHES = [env for _l, env, _w in R.RULES.values()]
# The star's rebounds clear 5.5 by the box scores, the role man's do not come near 3.5.
LOOK = {"men": {"star man": {"team": "BOS", "reb": [9.0, 9.2]}, "role man": {"team": "BOS", "reb": [2.0, 2.1]}}, "sport": "nba"}
STAR = {"player": "Star Man", "market": "reb", "side": "OVER", "line": 5.5, "model_prob": .70, "odds": -200}
ROLE = {"player": "Role Man", "market": "reb", "side": "OVER", "line": 3.5, "model_prob": .66, "odds": -170}
LONG = {"player": "Long Back", "market": "rush_att", "side": "UNDER", "line": 9.5, "model_prob": .72, "odds": -120}
SHORT = {"player": "Short Back", "market": "rush_att", "side": "UNDER", "line": 12.5, "model_prob": .72, "odds": -200}
DEAR_TD = {"kind": "td", "player": "Dear Back", "market": "anytime_td", "side": "YES", "model_prob": .56, "odds": -200}
FAIR_TD = {"kind": "td", "player": "Fair Back", "market": "anytime_td", "side": "YES", "model_prob": .56, "odds": -115}


class _on:
    """One switch on (or none), the rest off, and the list built from rows the makers have already read."""

    def __init__(self, *rules):
        self.rules = rules

    def __enter__(self):
        self.was = {e: os.environ.get(e) for e in SWITCHES}
        for e in SWITCHES:
            os.environ.pop(e, None)
        for r in self.rules:
            os.environ[R.RULES[r][1]] = "on"

    def __exit__(self, *_a):
        for e, v in self.was.items():
            os.environ.pop(e, None) if v is None else os.environ.__setitem__(e, v)


def _full(r):
    return dict({"kind": "prop", "team": "BOS", "opponent": "NYK", "home": "BOS", "away": "NYK", "book": "FanDuel",
                 "implied_prob": .62, "market_label": "x", "reasons": [], "line": None}, **r)


def _list(rows, sport, previous=None, look=None, **kw):
    real = K.from_prop
    K.from_prop = lambda row, *_a, **_k: dict(row)
    try:
        cut, kinds = [], {}
        got = K.build([_full(r) for r in rows], sport=sport, cut=cut, census_by_kind=kinds, previous=previous, look=look,
                      now="2026-12-29T22:00:00Z", **kw)
        return got, cut, kinds
    finally:
        K.from_prop = real


def _who(rows):
    return sorted(r["player"] for r in rows)


def test_off_every_list_is_as_it_was():
    with _on():
        assert not any(R.on(k) or R.any_on(R.RULES[k][0]) for k in R.RULES)
        for sport, rows in (("nba", [STAR, ROLE]), ("nfl", [LONG, SHORT]), ("cfb", [LONG, SHORT])):
            got, cut, _k = _list(rows, sport, look=LOOK)
            assert len(got) == 2 and not cut, (sport, _who(got))
        assert R.remember({}, "nba", "/nowhere/at/all.json", "2026-12-29") == 0


def test_the_box_scores_check_on_the_nbas_list():
    with _on("look"):
        got, cut, kinds = _list([STAR, ROLE], "nba", look=LOOK)
        assert _who(got) == ["Star Man"] and _who(cut) == ["Role Man"], (_who(got), _who(cut))
        assert kinds["prop"]["refused"].get(R.RULES["look"][2]) == 1, kinds["prop"]
        # Posted this morning, it stays; with no table made tonight nothing is refused.
        before = _full(dict(ROLE, since="2026-12-29T15:00:00Z"))
        got, cut, _k = _list([STAR, ROLE], "nba", previous={"rows": [before]}, look=LOOK)
        assert _who(got) == ["Role Man", "Star Man"] and not cut, "a posted pick was turned away"
        assert _who(_list([STAR, ROLE], "nba", look=None)[0]) == ["Role Man", "Star Man"]


def test_a_pick_kept_off_leaves_its_seat_empty():
    # One market has K.PER_MARKET seats: the role man (66%) holds one of them, and the last man, the least likely, none.
    men = [dict(ROLE, player=f"Man {i}", model_prob=round(.69 - i / 1000, 3)) for i in range(K.PER_MARKET - 1)]
    rows = men + [ROLE, dict(ROLE, player="Last Man", model_prob=.60)]
    with _on():
        assert "Role Man" in _who(_list(rows, "nba", look=LOOK, limit=1)[0]) and len(_list(rows, "nba", look=LOOK, limit=1)[0]) == K.PER_MARKET
    with _on("look"):
        got, cut, _k = _list(rows, "nba", look=LOOK, limit=1)
        assert _who(got) == _who(men), ("a pick nobody measured took the seat", _who(got))
        assert _who(cut) == ["Last Man", "Role Man"], "both still go where the reports' parlays look"


def test_the_near_even_prop_and_the_dear_touchdown():
    with _on("price"):
        got, cut, _k = _list([LONG, SHORT], "nfl")
        assert _who(got) == ["Short Back"] and _who(cut) == ["Long Back"]
        assert R.refusal(DEAR_TD, "nfl") is None, "the prop rule read a touchdown"
        assert len(_list([LONG, SHORT], "cfb")[0]) == 2, "the NFL's rule answered for college"
    with _on("score"):
        assert R.refusal(DEAR_TD, "cfb") and R.refusal(FAIR_TD, "cfb") is None
        assert R.refusal(DEAR_TD, "nfl") is None and R.refusal(LONG, "cfb") is None
        assert R.refusal(dict(DEAR_TD, odds=None), "cfb") is None and R.refusal(dict(DEAR_TD, model_prob=None), "cfb") is None


def _board(**extra):
    """The NBA's board where the matchup picks alone made two picks the box scores do not back."""
    mine = [_full(dict(ROLE, game="NYK@BOS")), _full(dict(ROLE, player="Second Man", game="NYK@BOS"))]
    look = {"men": dict(LOOK["men"], **{"second man": {"team": "BOS", "reb": [2.0, 2.0]}})}
    return dict({"games": [{"home": "BOS", "away": "NYK"}], "most_likely": [], secondlooks.KEY: look, potd.POOL_KEY: [],
                 "matchup_picks": [{"props": mine, "td": []}]}, **extra)


def test_the_matchup_picks_ask_the_same_and_a_posted_one_stays():
    with _on():
        assert _who(B.build(_board(), sport="nba")["rows"]) == ["Role Man", "Second Man"]
    with _on("look"):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "nba.json")
            Path(path).write_text(json.dumps({"date": "2026-12-29", "likely_board": {"rows": [ROLE]}}), encoding="utf-8")
            result = _board()
            assert R.remember(result, "nba", path, "2026-12-28") == 0, "another night's picks were kept"
            assert R.remember(result, "nba", path, "2026-12-29") == 1
        board = result["likely_board"] = B.build(result, sport="nba")
        assert _who(board["rows"]) == ["Role Man"], "the one already posted stays, the new one is held back"
        assert _who(board["held"]) == ["Second Man"] and board["rule_held"] == 1
        assert "box-score" in board["held"][0]["held_note"]
        # One carried forward as locked is not asked at all, whatever the last board said of it.
        carried = _board()
        carried["matchup_picks"][0]["props"][1]["locked"] = True
        again = B.build(carried, sport="nba")
        assert _who(again["rows"]) == ["Second Man"] and again["rule_held"] == 1 and _who(carried[potd.POOL_KEY]) == ["Role Man"]
        # Off the page's matchup picks, and still where the reports' parlays look.
        B.harmonize(result)
        assert _who(result["matchup_picks"][0]["props"]) == ["Role Man"] and _who(result[potd.POOL_KEY]) == ["Second Man"]


def test_the_builds_ask_before_they_post():
    nba = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert "look=_looks.tonight(out, args.league))" in nba
    assert nba.index("out[_second.KEY]") < nba.index("look=_looks.tonight(out, args.league))"), "asked before it was made"
    for f, board in (("nba_build.py", "_lb.attach(out, args.league)"), ("cfb_build.py", "_lb.attach(out, 'cfb')"),
                     ("nfl_build.py", "_lb.build(result, record=_rec")):
        src = (ROOT / f).read_text(encoding="utf-8")
        assert src.count("_lrules.remember(") == 1 and src.index("_lrules.remember(") < src.index(board), f


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"{len(tests)} tests passed.")
