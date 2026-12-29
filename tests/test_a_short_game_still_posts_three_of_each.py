"""A game short of three parlays of a kind takes a last step to three (28 December 2026).

The owner, on the Lions' report: "there should always be 3 2leg td parlays and 3 3leg td parlays and 3 3leg player prop
parlays and 3 2leg player prop parlays in the game reports". On Sunday the 27th 7 of the NFL's 15 games posted fewer than
three three-leg parlays. What these hold (engine/gameparlays LAST_USES):

  * a game with too few legs for each to ride two of its parlays puts one on a third, and that ticket says which;
  * a game whose legs are too few takes its other props from FILL_LEG_FLOOR, each named on its card;
  * a game that posted short is filled at its next build, what it posted first and as posted;
  * three-leg touchdown parlays are filled the same way;
  * a game that has its three is built exactly as before, and the switch puts the old rule back.

    python3 tests/test_a_short_game_still_posts_three_of_each.py
"""
from __future__ import annotations

import copy
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gameparlays as GP  # noqa: E402

EG = __import__("test_each_game_gets_its_parlays")                  # the shared fixture (a sibling test file)
GAME = EG.GAME


class _Always:
    def __init__(self, word):
        self.word = word

    def __enter__(self):
        self.was = os.environ.get(GP.ALWAYS_ENV)
        os.environ[GP.ALWAYS_ENV] = self.word

    def __exit__(self, *_a):
        os.environ.pop(GP.ALWAYS_ENV) if self.was is None else os.environ.update({GP.ALWAYS_ENV: self.was})


def _legs(n=99):
    return sorted(GP.legs_for(EG.board(), "nfl"), key=lambda l: -float(l["p"]))[:n]


def _made(word, *a, **kw):
    with _Always(word):
        return GP.tickets_of(*a, **kw)


def _ids(ts):
    return [GP.ident(t) for t in ts]


def _rides(ts):
    return Counter(l["player"] for t in ts for l in t["legs"])


def test_four_legs_make_three_three_leg_parlays():
    off, on = (_made(w, "nfl", GAME, _legs(4))["threes"] for w in ("off", "on"))
    assert (len(off), len(on)) == (2, 3), (len(off), len(on))
    assert _ids(on)[:2] == _ids(off), "what it had stands, first"
    last = on[2]
    assert last["fill"] == "last" and last["filled"] is True and "last" in GP.FILL_KINDS
    many = [p for p, n in _rides(on).items() if n == 3]
    assert many and max(_rides(on).values()) == GP.LAST_USES
    said = [c for c in last["caveats"] if "three of this game's three-leg parlays" in c]
    assert len(said) == 1 and all(p in said[0] for p in many if p in [l["player"] for l in last["legs"]]), last["caveats"]
    assert not any("three of this game's" in c for t in on[:2] for c in t.get("caveats") or []), "said once, on the last"


def test_too_few_legs_take_the_games_other_props_and_name_them():
    legs = _legs(2)
    other = [dict(copy.deepcopy(l), p=0.52) for l in _legs()[2:5]]
    own = {GP._leg_id(l) for l in legs}
    off = _made("off", "nfl", GAME, legs, picks=own, last=other)["threes"]
    assert off == [], "two legs make no three-leg parlay"
    on = _made("on", "nfl", GAME, legs, picks=own, last=other)["threes"]
    assert len(on) == 3 and all(t["fill"] == "last" for t in on), [t.get("fill") for t in on]
    for t in on:
        assert float(t["joint"]) >= GP.LAST_FLOOR[3], t["joint"]
        for l in t["legs"]:
            if l["p"] < GP.FILL_OTHER_FLOOR:
                assert l.get("filler") and any(l["player"] in c and "added so the game has" in c for c in t["caveats"]), l
    twos = _made("on", "nfl", GAME, legs, picks=own, last=other, size=2)["twos"]
    assert len(twos) == 3 and all(float(t["joint"]) >= GP.LAST_FLOOR[2] for t in twos), twos


def test_a_game_with_its_three_is_built_as_before():
    for size, key in ((3, "threes"), (2, "twos")):
        off, on = (_made(w, "nfl", GAME, _legs(), size=size)[key] for w in ("off", "on"))
        assert len(off) == 3 and on == off, key


def test_a_game_that_posted_short_is_filled_at_its_next_build():
    built = {"threes": _made("on", "nfl", GAME, _legs(4))["threes"]}
    posted = {GP.POSTED_TICKETS: {"threes": copy.deepcopy(built["threes"][:2])}}
    for word, want in (("off", 2), ("on", 3)):
        x = copy.deepcopy(built)
        with _Always(word):
            GP.hold_posted(x, copy.deepcopy(posted), sport="nfl")
        assert len(x["threes"]) == want, word
        assert _ids(x["threes"])[:2] == _ids(posted[GP.POSTED_TICKETS]["threes"]), "as posted, first"


def test_the_nbas_cap_gives_one_more_and_only_to_a_short_game():
    b = __import__("test_every_league_posts_three_two_leg_parlays")._board("nba")
    g = b["games"][0]
    legs = GP.legs_for(b, "nba")

    def both(word):
        with _Always(word):
            a = GP.tickets_of("nba", g, legs)["threes"]
            return a, GP.tickets_of("nba", g, legs, size=2, prior_uses=GP.game_uses(a))["twos"]
    off, on = both("off"), both("on")
    assert len(off[1]) < 3, "the fixture's five legs leave its two-leg ones short under the cap"
    assert len(on[0]) == 3 and len(on[1]) > len(off[1]), (len(on[0]), len(on[1]))
    assert max(GP.game_uses(*off).values()) <= GP.GAME_CAP_USES
    assert max(GP.game_uses(*on).values()) <= GP.GAME_CAP_USES + GP.LAST_USES - GP.MAX_USES


def test_four_scorers_make_three_three_leg_touchdown_parlays():
    trios = [{"legs": [{"player": p, "market": "anytime_td", "side": "OVER", "team": t} for p, t in legs], "joint": j}
             for j, legs in ((0.12, (("A", "X"), ("B", "Y"), ("C", "X"))), (0.11, (("A", "X"), ("B", "Y"), ("D", "Y"))),
                             (0.10, (("A", "X"), ("C", "X"), ("D", "Y"))), (0.09, (("B", "Y"), ("C", "X"), ("D", "Y"))))]
    with _Always("off"):
        two = GP.choose_all(trios, 3)
    with _Always("on"):
        three = GP.choose_all(trios, 3)
    assert (len(two), len(three)) == (2, 3) and _ids(three)[:2] == _ids(two), (len(two), len(three))
    src = (ROOT / "engine" / "gameparlays.py").read_text(encoding="utf-8")
    assert "got3 = choose_all(trios, TD3_PER_GAME" in src and "got = choose_all(pairs, n_want" in src, "the build uses it"


def test_a_reports_game_hands_over_its_props_under_the_fills_floor():
    TP = __import__("test_the_parlays_are_made_of_the_reports_picks")
    b = EG.board()
    b["game_parlays"] = GP.build(b, "nfl")
    seen = {}
    was = GP.tickets_of

    def watch(*a, **kw):
        seen[kw.get("size", 3)] = kw
        return was(*a, **kw)
    GP.tickets_of = watch
    try:
        GP.from_report(b, "nfl", GAME, TP.PICKS)
    finally:
        GP.tickets_of = was
    for size in (3, 2):
        assert isinstance(seen[size].get("last"), list), size
        ids = {GP._leg_id(l) for l in seen[size]["last"]}
        assert not ids & {GP._leg_id(l) for l in seen[size]["extra"]}, "each prop once"
        assert all(GP.FILL_LEG_FLOOR <= float(l["p"]) < GP.FILL_OTHER_FLOOR for l in seen[size]["last"]), size


def test_the_record_page_has_words_for_it():
    js = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
    words = js[js.index("const GP_FILL_WORDS"):js.index("function gpKindWord")]
    assert words.count("last: ") == 2, "three-leg and two-leg"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
