"""The NBA's parlays take every kind of bet the box scores back (engine/nba/wider, 29 December 2026).

The owner: "It seems like we're only cycling through like the same 3 picks for NBA, so we need to expand more if
possible." From 14 to 27 December 85% of the NBA's parlay legs were rebounds or assists overs. What these hold, on a
made-up game with ten men priced on five kinds of bet:

  * on in the NBA alone, and one word turns it off (QB_NBA_WIDER=off): then a game posts exactly what it posted;
  * on, the game still posts three and three, of more kinds of bet, and no leg rides more than two of the six;
  * steals, blocks and rebounds-plus-assists unders ride again where the look backs them, and only there;
  * no over on points rides, and nothing one play settles;
  * an over and an under may share a ticket, which then says it needs no special game; two teammates pulling one team's
    game two ways, and one man twice, still may not;
  * a ticket holds two legs of one kind only where there is nothing else as good;
  * a thin game still ends with three and three, its two-leg parlays chosen around the three-leg ones that stand, the
    first time it posts too, and never the same parlay twice;
  * what a game posted stays; a night with no look, a game too thin, or a fault in the choosing posts what it would have.

    python3 tests/test_the_nbas_parlays_take_every_kind_the_box_scores_back.py
"""
from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())
os.environ.pop("QB_NBA_WIDER", None)

from engine import gameparlays as GP                             # noqa: E402
from engine.nba import secondlook as S                           # noqa: E402
from engine.nba import wider as W                                # noqa: E402

GAME = {"home": "BOS", "away": "NYK", "date": "2099-12-19"}
#: (man, team, market, side, line, price, the look's number: one that backs the bet, or None for one that does not)
PRICED = [
    ("Ann Reb", "BOS", "reb", "Over", 5.5, -230, True), ("Bob Reb", "NYK", "reb", "Over", 6.5, -225, True),
    ("Cal Reb", "BOS", "reb", "Over", 4.5, -220, True), ("Dee Ast", "NYK", "ast", "Over", 3.5, -215, True),
    ("Eve Ast", "BOS", "ast", "Over", 4.5, -210, True), ("Fay Stl", "NYK", "stl", "Under", 1.5, -200, True),
    ("Gus Two", "BOS", "reb_ast", "Under", 9.5, -120, True), ("Hal Reb", "NYK", "reb", "Under", 7.5, -125, True),
    ("Ida Stl", "BOS", "stl", "Under", 1.5, -200, False), ("Jon Pts", "NYK", "pts", "Over", 14.5, -180, True),
    ("Kim Blk", "BOS", "blk", "Under", 0.5, -180, True),
]


@contextlib.contextmanager
def _wider(value="on"):
    was = os.environ.get(W.ENV)
    os.environ.pop(W.ENV, None) if value is None else os.environ.__setitem__(W.ENV, value)
    try:
        yield
    finally:
        os.environ.pop(W.ENV, None) if was is None else os.environ.__setitem__(W.ENV, was)


def _backs(market, side, line, yes):
    """A number for the stat that backs this bet at any price here, or one that does not."""
    a, c = S.SPREAD[market]
    far = 3. * (a * line ** c) ** .5 + 1.
    up = (side == "Over") == yes
    return [line + far] * 2 if up else [max(.05, line - far)] * 2


def _board(priced=None, look=True):
    rows, men = [], {}
    for who, team, market, side, line, odds, yes in priced or PRICED:
        opp = "NYK" if team == "BOS" else "BOS"
        rows.append({"player": who, "team": team, "opponent": opp, "home": "BOS", "away": "NYK", "position": "",
                     "market": market, "market_label": market, "side": side, "line": line, "odds": odds,
                     "book": "DraftKings", "model_prob": .72, "implied_prob": .6, "game_date": "2099-12-19", "reasons": ["x"]})
        men.setdefault(S._name(who), {"team": team, "min": 30.})[market] = _backs(market, side, line, yes)
    b = {"sport": "nba", "date": "2099-12-19", "games": [dict(GAME)], "most_likely": rows}
    if look:
        b[S.KEY] = {"men": men}
    b["game_parlays"] = GP.build(b, "nba")
    return b


def _picks(b, n=99):
    return [{k: r[k] for k in ("player", "market", "side", "line")} for r in b["most_likely"][:n]]


def _posted(b, picks=None):
    return GP.from_report(b, "nba", GAME, picks or _picks(b))


def _tickets(x):
    return [[(l["player"], l["market"], str(l["side"]).upper()) for l in t["legs"]] for k in ("threes", "twos") for t in x[k]]


def _legs(x):
    return {l for t in _tickets(x) for l in t}


def test_on_in_the_nba_alone_and_one_word_turns_it_off():
    with _wider(None):
        assert W.on("nba") and W.on("NBA") and not any(W.on(s) for s in ("cbb", "wnba", "nhl", "nfl", "", None))
    for word in ("off", "OFF ", "0", "no", "false"):
        with _wider(word):
            assert not W.on("nba"), word
    with _wider("off"):
        off = _tickets(_posted(_board()))
        whole, W.choose_wider = W.choose_wider, lambda *a, **k: 1 / 0
        try:
            assert _tickets(_posted(_board())) == off, "never asked"
        finally:
            W.choose_wider = whole
        assert not {m for _p, m, s in {l for t in off for l in t} if s == "UNDER"} & {"stl", "blk", "reb_ast"}, off
    with _wider():
        assert W.on("NBA") and not any(W.on(s) for s in ("cbb", "wnba", "nhl", "nfl", "", None))


def test_a_game_posts_three_and_three_of_more_kinds():
    with _wider("off"):
        was = _posted(_board())
    with _wider():
        x = _posted(_board())
    assert len(x["threes"]) == 3 and len(x["twos"]) == 3, _tickets(x)
    kinds = lambda y: {(m, s) for _p, m, s in _legs(y)}                                    # noqa: E731
    assert len(kinds(x)) >= 5 and len(kinds(x)) > len(kinds(was)), (kinds(was), kinds(x))
    for leg in _legs(x):
        assert sum(leg in t for t in _tickets(x)) <= GP.GAME_CAP_USES, leg
    assert len({tuple(sorted(t)) for t in _tickets(x)}) == 6
    said = " ".join(c for k in ("threes", "twos") for t in x[k] for c in t["caveats"])
    assert "is not one of this report's picks" not in said and "under the 60%" not in said, "they are its picks: " + said


def test_an_under_the_record_took_off_rides_where_the_look_backs_it():
    with _wider():
        got = _legs(_posted(_board()))
        assert ("Fay Stl", "stl", "UNDER") in got and ("Gus Two", "reb_ast", "UNDER") in got, got
        assert not {p for p, _m, _s in got} & {"Ida Stl", "Jon Pts", "Kim Blk"}, "no vote, points, one play: " + str(got)
        look = _board()[S.KEY]
        leg = lambda *a: dict(zip(("player", "market", "side", "line", "odds"), a))        # noqa: E731
        assert W.rides("nba", leg("Fay Stl", "stl", "Under", 1.5, -200), look)
        assert not W.rides("nba", leg("Fay Stl", "stl", "Over", 1.5, -200), look), "the unders alone"
        assert not W.rides("nba", leg("Fay Stl", "stl", "Under", 1.5, -200), None), "no look, no exception"
        assert not W.rides("cbb", leg("Fay Stl", "stl", "Under", 1.5, -200), look)
        assert not W.may_ride(look, leg("Jon Pts", "pts", "Over", 14.5, -180))
    with _wider("off"):
        assert not W.rides("nba", leg("Fay Stl", "stl", "Under", 1.5, -200), look)


def test_an_over_and_an_under_may_share_a_ticket_that_says_so():
    a = {"player": "Ann Reb", "team": "BOS", "opponent": "NYK", "market": "reb", "side": "OVER", "line": 5.5}
    b = {"player": "Hal Reb", "team": "NYK", "opponent": "BOS", "market": "reb", "side": "UNDER", "line": 7.5}
    assert not GP.pair_link("nba", a, b, GAME)[0], "the game parlays' own rule is left as it is"
    assert W.link("nba", a, b, GAME) == (True, 0.0, "", "")
    assert not W.link("nba", a, dict(b, team="BOS", opponent="NYK"), GAME)[0], "teammates pulling two ways"
    assert not W.link("nba", a, dict(a, side="UNDER"), GAME)[0], "one man twice"
    with _wider():
        x = _posted(_board())
    lean = {"stl": 0, "blk": 0}
    both = [t for k in ("threes", "twos") for t in x[k]
            if len({str(l["side"]).upper() for l in t["legs"] if l["market"] not in lean}) == 2]
    assert both, _tickets(x)
    assert all(t["script"] == W.ANY_GAME and not t["need_points"] for t in both), [t["script"] for t in both]
    assert all(t["script"] != W.ANY_GAME for k in ("threes", "twos") for t in x[k] if t not in both)


def test_a_ticket_takes_two_of_a_kind_only_when_nothing_else_is_as_good():
    legs = [dict(player=w, team=t, opponent="x", market=m, side=s.upper(), line=n, odds=-200, p=.64)
            for w, t, m, s, n in (("A", "BOS", "reb", "Over", 5.5), ("B", "NYK", "reb", "Over", 6.5), ("C", "BOS", "reb", "Over", 4.5),
                                  ("D", "NYK", "ast", "Over", 3.5), ("E", "BOS", "stl", "Under", 1.5), ("F", "NYK", "fg3m", "Over", 1.5),
                                  ("G", "BOS", "ast", "Under", 6.5), ("H", "NYK", "stl", "Under", 1.5), ("I", "BOS", "blk", "Over", .5))]
    got = W.tickets("nba", GAME, legs)
    assert len(got[3]) == 3 and len(got[2]) == 3
    twins = [c for c in got[3] + got[2] if len({W.kind(l) for l in c}) < len(c)]
    assert not twins, [[(l["player"], l["market"]) for l in c] for c in twins]
    only = W.tickets("nba", GAME, [dict(l, team="BOS" if i % 2 else "NYK", market="reb", side="OVER") for i, l in enumerate(legs)])
    assert only[2] and all(len({W.kind(l) for l in c}) == 1 for c in only[2]), "one kind on the board: still posted"


def test_a_posted_parlay_stays_and_takes_its_place():
    with _wider():
        b = _board()
        x = _posted(b)
        mine = [l for l in GP._board_legs(b, "nba") if l["player"] in ("Cal Reb", "Hal Reb", "Dee Ast")]
        held = [dict(GP.ticket("nba", [l for l in mine if l["player"] != "Hal Reb"], GAME))]
        got = W.tickets("nba", GAME, [l for l in GP._board_legs(b, "nba") if W.may_ride(b[S.KEY], l)], held={2: [held[0]["legs"]]})
        assert [l["player"] for l in got[2][0]] == [l["player"] for l in held[0]["legs"]] and len(got[2]) == 3, "first, and one of three"
        for l in held[0]["legs"]:
            assert sum(l["player"] == o["player"] for c in got[3] + got[2] for o in c) <= 2
    assert len(x["twos"]) == 3


def test_what_it_cannot_do_posts_what_was_posted():
    with _wider("off"):
        no_look, thin = _tickets(_posted(_board(look=False))), _tickets(_posted(_board(PRICED[:2])))
        whole = _tickets(_posted(_board()))
    with _wider():
        assert _tickets(_posted(_board(look=False))) == no_look, "no look made"
        assert _tickets(_posted(_board(PRICED[:2]))) == thin and thin, "two legs: the game's own"
        keep, W.tickets = W.tickets, lambda *a, **k: [][0]
        said = io.StringIO()
        try:
            with contextlib.redirect_stdout(said):
                got = _posted(_board())
        finally:
            W.tickets = keep
    assert len(got["threes"]) >= min(3, sum(len(t) == 3 for t in whole)) and "wider parlays not chosen for NYK@BOS (IndexError" in said.getvalue(), said.getvalue()


def _men(*rows):
    """Bare legs: (man, team, market, side, line, price)."""
    return [dict(player=w, team=t, opponent="NYK" if t == "BOS" else "BOS", market=m, side=s, line=n, odds=o, p=GP._dec(o) ** -1 / 1.045)
            for w, t, m, s, n, o in rows]


#: A real night's shape (found on review, 29 December): four men, seven bets the look backs.
THIN = [("Gia Stl", "BOS", "stl", "Under", 1.5, -250, True), ("Tam Reb", "NYK", "reb", "Over", 4.5, -240, True),
        ("Tam Reb", "NYK", "reb", "Over", 5.5, -130, True), ("Rae All", "NYK", "stl", "Over", 0.5, -205, True),
        ("Rae All", "NYK", "ast", "Over", 1.5, -235, True), ("Rae All", "NYK", "reb_ast", "Under", 5.5, -128, True),
        ("Vee Stl", "NYK", "stl", "Under", 1.5, -220, True)]


def test_a_thin_game_still_ends_with_three_and_three():
    """Its three-leg parlays took the legs its two-leg ones were made of, and the game posted one two-leg parlay where it
    had posted three."""
    with _wider("off"):
        off = _posted(_board(THIN))
    with _wider():
        x = _posted(_board(THIN))
    assert len(x["threes"]) == 3 and len(x["twos"]) == 3, (_tickets(off), _tickets(x))
    assert len({tuple(sorted(t)) for t in _tickets(x)}) == 6, "never one parlay twice"


def test_the_first_time_it_posts_a_thin_game_keeps_all_six():
    """The kept file has a record of every game that waited, its lists empty: the lock read it as a game that had posted
    and threw out every parlay past the cap (gameparlays.hold_posted, 29 December)."""
    with _wider():
        b = _board(THIN)
        b[GP.POSTED_KEY] = {"NYK@BOS|2099-12-19": {"threes": [], "twos": [], "scorers": [], GP.POSTED_TICKETS: {
            "threes": [], "twos": [], "scorers": []}}}
        x = _posted(b)
        six = _tickets(x)
        assert max(sum(leg in t for t in six) for leg in _legs(x)) > GP.GAME_CAP_USES, "the fixture has a leg past the cap"
        GP.as_posted(b, "nba", x)
        assert _tickets(x) == six and len(six) == 6, (six, _tickets(x))
        GP.report_only(b)
    assert _tickets(GP.for_game(b, "BOS", "NYK")) == six, "nor when the lock is asked again after the reports"


def test_the_same_parlay_is_never_on_a_report_twice():
    """Three bets the look backs, two of them one man's: two pairs, and no third to be had. The step for an empty place
    took one of the two again (5 of 281 games since 16 November)."""
    rows = [("Gia Stl", "BOS", "stl", "Under", 1.5, -250, True), ("Rae All", "NYK", "ast", "Over", 1.5, -235, True),
            ("Rae All", "NYK", "stl", "Over", 0.5, -205, True)]
    with _wider():
        x = _posted(_board(rows))
    twos = [tuple(sorted(t)) for t in _tickets(x) if len(t) == 2]
    assert len(twos) == 2 and len(set(twos)) == 2, twos


def test_a_parlay_past_the_cap_comes_after_every_other():
    """The game's own ticket that rides a leg past the cap (`past_cap`) takes a place only where the bets the look backs
    leave one: a game that was complete before that step is chosen as it was."""
    def chosen(b, legs, twos=(), posted=None):
        made3, made2 = {"threes": []}, {"twos": list(twos), "past_cap": {GP.ident(t) for t in twos}}
        W.choose_wider(b, "nba", GAME, made3, made2, legs, posted)
        return made3["threes"], made2["twos"]
    ids = lambda ts: [GP.ident(t) for t in ts]                                             # noqa: E731

    def another(legs, but):
        pairs = (GP.ticket("nba", [x, y], GAME) for i, x in enumerate(legs) for y in legs[i + 1:])
        return next(t for t in pairs if t and GP.ident(t) not in ids(but))
    with _wider():
        b = _board()
        legs = GP._board_legs(b, "nba")
        whole = chosen(b, legs)
        late = another(legs, whole[1])
        assert len(whole[1]) == 3 and [ids(t) for t in chosen(b, legs, [late])] == [ids(t) for t in whole], "a full game takes none"
        # …and one that is posted already keeps its place among the first.
        assert chosen(b, legs, [late], {GP.POSTED_TICKETS: {"twos": [late]}})[1][0] is late
        # Three bets, two of them one man's: two pairs, and the third place is the late one's.
        b = _board(THIN)
        legs = GP._board_legs(b, "nba")
        few = [l for l in legs if l["player"] == "Gia Stl" or (l["player"], l["market"]) in (("Rae All", "ast"), ("Rae All", "stl"))]
        two = chosen(b, few)[1]
        late = another(legs, two)
        assert (len(few), len(two)) == (3, 2)
        got = chosen(b, few, [late])[1]
        assert len(got) == 3 and got[2] is late, [t["legs"] for t in got]


def test_the_two_leg_parlays_are_chosen_around_the_three_leg_ones_that_stand():
    legs = _men(*[(f"M{i}", "BOS" if i % 2 else "NYK", m, s, n, -150 - 5 * i) for i, (m, s, n) in enumerate(
        [("reb", "OVER", 5.5), ("ast", "OVER", 3.5), ("stl", "UNDER", 1.5), ("fg3m", "UNDER", 2.5), ("reb", "UNDER", 7.5),
         ("ast", "UNDER", 6.5), ("reb_ast", "UNDER", 9.5), ("blk", "OVER", .5)])])
    asked, was = [], W.tickets
    stand = [{"legs": legs[a:a + 3]} for a in (0, 3, 5)]
    made3, made2 = {"threes": list(stand)}, {"twos": []}

    def spy(*a, **k):
        asked.append((a[5], a[4]))
        return {3: [], 2: []} if a[5] == (3,) else was(*a, **k)
    W.tickets, look = spy, W.may_ride
    W.may_ride = lambda *_a: True
    try:
        W.choose_wider({}, "nba", GAME, made3, made2, legs)
    finally:
        W.tickets, W.may_ride = was, look
    assert made3["threes"] == stand, "none better: the game's own stand"
    beside = next(h for n, h in asked if n == (2,))
    assert beside[3] == [t["legs"] for t in stand], "chosen around the ones that stand"
    uses = lambda l: sum(l["player"] == o["player"] for t in made3["threes"] + made2["twos"] for o in t["legs"])   # noqa: E731
    assert len(made2["twos"]) == 3 and max(map(uses, legs)) <= GP.GAME_CAP_USES, [uses(l) for l in legs]


def test_a_posted_parlay_is_still_there_after_the_choosing():
    with _wider():
        b = _board()
        mine = [l for l in GP._board_legs(b, "nba") if l["player"] in ("Cal Reb", "Dee Ast")]
        posted = GP.ticket("nba", mine, GAME)
        made3, made2 = {"threes": []}, {"twos": [posted]}
        W.choose_wider(b, "nba", GAME, made3, made2, GP._board_legs(b, "nba"), {GP.POSTED_TICKETS: {"twos": [posted]}})
    assert made2["twos"][0] is posted and len(made2["twos"]) == 3 and len(made3["threes"]) == 3


def test_what_costs_a_parlay_its_place():
    """The mix, one cost at a time: equal legs, so the cost alone decides."""
    six = _men(("A", "BOS", "reb", "OVER", 5.5, -200), ("B", "NYK", "reb", "OVER", 5.5, -200), ("C", "BOS", "ast", "OVER", 3.5, -200),
               ("D", "NYK", "ast", "OVER", 3.5, -200), ("E", "BOS", "fg3m", "UNDER", 2.5, -200), ("F", "NYK", "stl", "UNDER", 1.5, -200))
    got = W.tickets("nba", GAME, six, sizes=(2,))[2]
    assert all(len({l["team"] for l in c}) == 2 for c in got), "both clubs, where it costs nothing"
    assert len({l["player"] for c in got for l in c}) == 6, "a man again only when the others are used"
    many = six + _men(("G", "BOS", "reb", "OVER", 6.5, -205), ("H", "NYK", "reb", "OVER", 6.5, -205), ("I", "BOS", "reb", "OVER", 7.5, -205))
    kinds = [W.kind(l) for c in W.tickets("nba", GAME, many, sizes=(2,))[2] for l in c]
    assert max(kinds.count(k) for k in kinds) <= 2 and len(set(kinds)) >= 4, kinds
    pair = {"A", "C"}
    first = W.tickets("nba", GAME, six, books=lambda t: 0 if {l["player"] for l in t["legs"]} == pair else 1, sizes=(2,))[2][0]
    assert {l["player"] for l in first} == pair, "what one book prices whole comes first"
    long = [dict(l, p=.3) for l in six]
    assert W.tickets("nba", GAME, long, sizes=(2,)) == {3: [], 2: []}, "nothing under the game parlays' own lowest chance"
    old, look = W.backed, dict(player="A", market="reb", side="OVER")
    W.backed = lambda *_a: True
    try:
        assert W.may_ride({}, look) and not W.may_ride({}, dict(look, _unlisted=True)), "no book lists it: no new parlay takes it"
    finally:
        W.backed = old


def test_the_hooks_are_two_marked_lines():
    src = (ROOT / "engine" / "gameparlays.py").read_text(encoding="utf-8")
    assert src.count("NBA WIDER HOOK") == 2 and src.count("_nba_wider.") == 3
    doc = " ".join((W.__doc__ or "").split())
    for said in ("ON since that day's evening", "1,634, 35.1% against 33.0%, +75 (+97, then -22)", "QB_NBA_WIDER=off on the box takes it back"):
        assert said in doc, said


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
    print(f"{len(fns)} tests passed.")
