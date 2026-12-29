"""A game short of three parlays of a kind takes a last step to three (28 December 2026).

The owner, on the Lions' report: "there should always be 3 2leg td parlays and 3 3leg td parlays and 3 3leg player prop
parlays and 3 2leg player prop parlays in the game reports". On Sunday the 27th 7 of the NFL's 15 games posted fewer than
three three-leg parlays. What these hold (engine/gameparlays LAST_USES):

  * a game with too few legs for each to ride two of its parlays puts one on a third, and that ticket says which;
  * a game whose legs are too few takes its other props from FILL_LEG_FLOOR, each named on its card;
  * a game that posted short is filled at its next build, what it posted first and as posted;
  * three-leg touchdown parlays are filled the same way;
  * an NBA game with three three-leg parlays has three two-leg ones, past the cap on a leg where nothing else fills the
    place, and only as far past it as that takes (PAST_CAP, 29 December);
  * a game's first posting loses nothing to the lock: the kept file's record of a game that waited has its lists empty,
    and was read as lists it "never posted", so 83 of 261 NBA games since 16 November posted short of a two-leg parlay,
    two of the evening of 29 December's first three among them;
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
    assert last["fill"] == "last" and "last" in GP.FILL_KINDS
    assert not last.get("filled"), "every leg is the report's own, so none is from beyond its picks"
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


def _nba(n):
    """An NBA game of ``n`` legs that fit together: rebounds and assists overs, a man each, across the two clubs."""
    ps = (0.72, 0.70, 0.68, 0.66, 0.64, 0.62)
    return [{"player": f"Man {i}", "team": ("DAL", "MIA")[i % 2], "opponent": ("MIA", "DAL")[i % 2],
             "market": ("reb", "ast")[(i // 2) % 2], "side": "OVER", "line": 4.5, "odds": -190, "book": "FanDuel",
             "p": ps[i], "home": "DAL", "away": "MIA", "position": "G"} for i in range(n)]


NBA_GAME = {"home": "DAL", "away": "MIA", "date": "2099-12-29", "kickoff": "2099-12-29T20:00:00-05:00"}


def _both(word, legs, game=NBA_GAME):
    with _Always(word):
        a = GP.tickets_of("nba", game, legs)["threes"]
        return a, GP.tickets_of("nba", game, legs, size=2, prior_uses=GP.game_uses(a))["twos"]


def test_the_nbas_cap_gives_one_more_and_only_to_a_short_game():
    b = __import__("test_every_league_posts_three_two_leg_parlays")._board("nba")
    legs = GP.legs_for(b, "nba")
    off, on = (_both(w, legs, b["games"][0]) for w in ("off", "on"))
    assert len(off[1]) < 3, "the fixture's five legs leave its two-leg ones short under the cap"
    assert len(on[0]) == 3 and len(on[1]) > len(off[1]), (len(on[0]), len(on[1]))
    assert max(GP.game_uses(*off).values()) <= GP.GAME_CAP_USES
    # Six legs have room under the cap's last step, so none goes past it.
    six = _both("on", _nba(6))
    assert (len(six[0]), len(six[1])) == (3, 3), (len(six[0]), len(six[1]))
    assert max(GP.game_uses(*six).values()) <= GP.GAME_CAP_USES + GP.LAST_USES - GP.MAX_USES, GP.game_uses(*six)


def test_an_nba_game_of_four_legs_has_its_three_two_leg_parlays():
    a, b = _both("on", _nba(4))
    assert (len(a), len(b)) == (3, 3), (len(a), len(b))
    assert len(set(_ids(b))) == 3, "three different ones"
    # Four legs, nine rides on the three-leg ones: 15 in all, so one leg rides four at least, and none rides more.
    assert max(GP.game_uses(a, b).values()) == 4, GP.game_uses(a, b)
    # The ones past the cap are journaled apart, and are not said to have a leg from beyond the report's picks.
    last = [t for t in b if t.get("fill") == "last"]
    assert last and not any(t.get("filled") for t in last), [(t.get("fill"), t.get("filled")) for t in b]
    with _Always("on"):
        made = GP.tickets_of("nba", NBA_GAME, _nba(4), size=2, prior_uses=GP.game_uses(a))
        six = GP.tickets_of("nba", NBA_GAME, _nba(6), size=2, prior_uses=GP.game_uses(_both("on", _nba(6))[0]))
    assert made["past_cap"] and made["past_cap"] <= {GP.ident(t) for t in b}, "named, for the chooser after it"
    assert six["past_cap"] == set(), "none was needed"


def test_an_nba_game_that_posted_short_is_filled_past_the_cap():
    a, b = _both("on", _nba(4))
    built = {"threes": a, "twos": b}
    for posted, word, want in (({"threes": a, "twos": b[:1]}, "on", 3), ({"threes": a, "twos": b[:1]}, "off", 1),
                               ({"threes": a}, "on", 3), ({"threes": a}, "off", 0)):
        x = copy.deepcopy(built)
        with _Always(word):
            GP.hold_posted(x, {GP.POSTED_TICKETS: copy.deepcopy(posted)}, sport="nba")
        assert len(x["twos"]) == want, (sorted(posted), word, len(x["twos"]))
        assert _ids(x["threes"]) == _ids(a) and _ids(x["twos"])[:len(posted.get("twos") or [])] == _ids(posted.get("twos") or [])


def _waited(path):
    """The kept file's record of the game while it waited for its post time, as engine/reportkeep writes it and the next
    build reads it: every list there, and empty."""
    from engine import reportkeep
    entry = {"home": "DAL", "away": "MIA", "date": "2099-12-29", "threes": [], "twos": [], "scorers": [],
             "post_at": "2099-12-29T23:30:00Z", "legs_from": GP.LEGS_FROM_REPORT}
    board = {"games": [dict(NBA_GAME)], "game_parlays": {"sport": "nba", "games": [entry]}}
    reportkeep.hold(board, [{"home": "DAL", "away": "MIA", "date": "2099-12-29", "sections": []}], path, at="2099-12-29T20:00:00Z")
    return GP.posted_from(path)["MIA@DAL|2099-12-29"]


def test_a_games_first_posting_loses_nothing_to_the_lock():
    a, b = _both("on", _nba(4))
    with tempfile.TemporaryDirectory() as d:
        mine = _waited(Path(d) / "nba_reports.json")
    assert mine[GP.POSTED_TICKETS] == {"threes": [], "twos": [], "scorers": []} and not GP.already_posted(mine), mine
    for word in ("on", "off"):
        x = {"threes": copy.deepcopy(a), "twos": copy.deepcopy(b)}
        with _Always(word):
            assert GP.hold_posted(x, mine, sport="nba") == 0
        assert (_ids(x["threes"]), _ids(x["twos"])) == (_ids(a), _ids(b)), (word, len(x["threes"]), len(x["twos"]))
    # With its three-leg ones posted the lock holds them, and the two-leg ones it has not posted fill up beside them.
    x = {"threes": copy.deepcopy(a[::-1]), "twos": copy.deepcopy(b)}
    mine[GP.POSTED_TICKETS]["threes"] = copy.deepcopy(a)
    with _Always("on"):
        assert GP.hold_posted(x, mine, sport="nba") == 3
    assert _ids(x["threes"]) == _ids(a) and len(x["twos"]) == 3, (len(x["threes"]), len(x["twos"]))


def test_a_short_game_does_not_blame_a_cap_the_last_step_goes_past():
    made = {"size": 2, "sport": "nba", "twos": [1], "game_capped": True, "fill_clear": 9}
    with _Always("on"):
        assert GP._uses_words(made) == ", with no leg on more than 3 tickets", GP._uses_words(made)
    with _Always("off"):
        assert GP._uses_words(made) == ", with no leg on more than 2 of the game's parlays", GP._uses_words(made)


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
