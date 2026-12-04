"""A team short two or more of its five starting offensive linemen (step AJC, 29 November 2026).

Ethan, 29 November: "We need to go deeper into team balance and knowing the team health". Measured with
olhealthfit.py on nflverse's files (fitted on 2016-2025, 2026 apart): a team missing two or more of its five starting
linemen by the inactives, against a line that was not, covered the closing spread 98 times in 219 (44.7%), under half
in nine seasons of ten, and 4-7 in 2026; as the favorite it won 56.5% where the moneyline said 67.8%. A lean, short of
the bar written for it, so nothing moves by itself. What these hold:

  * the five are the five linemen with the most snaps over the team's last three games, each a regular there;
  * out is what the board knows by the inactives (out, doubtful, injured reserve, inactive, suspended, PUP, a
    reserve list), never "questionable";
  * a line is short at two of the five; a pick backs a short team only when the other side's line is not short;
  * the build stamps each game and the board, every card of the game carries the line, and the report says the
    record beside it;
  * with QB_SHORT_LINE_HOLD off (the default) no pick changes; with it on, the Most Likely board refuses the short
    team's moneyline or spread after its flip to the favorite, and an Edge game line backing it is information.

    python3 tests/test_a_short_line_is_said_and_can_be_held.py
"""
from __future__ import annotations

import contextlib
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gamereport as R  # noqa: E402
from engine import likely as K  # noqa: E402
from engine import olhealth as O  # noqa: E402

FIVE = ("A", "B", "C", "D", "E")
SPOT = {0: "T", 1: "G", 2: "C", 3: "G", 4: "T"}


@contextlib.contextmanager
def _hold(value):
    was = os.environ.get(O.HOLD_ENV)
    os.environ[O.HOLD_ENV] = value
    try:
        yield
    finally:
        if was is None:
            os.environ.pop(O.HOLD_ENV, None)
        else:
            os.environ[O.HOLD_ENV] = was


def _snaps(team="NE", weeks=(1, 2, 3), five=FIVE, extra=()):
    rows = []
    for wk in weeks:
        for i, who in enumerate(five):
            rows.append({"game_type": "REG", "week": wk, "team": team, "position": SPOT[i], "player": who,
                         "offense_pct": 1.0})
        for who, pct in extra:
            rows.append({"game_type": "REG", "week": wk, "team": team, "position": "G", "player": who,
                         "offense_pct": pct})
        rows.append({"game_type": "REG", "week": wk, "team": team, "position": "WR", "player": "Wideout",
                     "offense_pct": 0.97})
    return rows


def test_the_five_are_who_has_been_starting():
    assert O.starting_five(_snaps(extra=(("Backup", 0.1),)), before_week=4) == {"NE": list(FIVE)}, \
        "a backup on 10% of the snaps and a receiver are not linemen who start"
    # Hurt in week 2 and out since: by week 7 his replacement is one of the five.
    rows = [r for r in _snaps(weeks=range(1, 7)) if not (r["player"] == "A" and r["week"] >= 3)]
    rows += [dict(r, player="Next", offense_pct=1.0) for r in _snaps(weeks=range(3, 7)) if r["player"] == "A"]
    assert O.starting_five(rows, before_week=7)["NE"] == ["B", "C", "D", "E", "Next"]
    # Missed one of the three and started the other two: still a regular.
    rows = [r for r in _snaps() if not (r["player"] == "B" and r["week"] == 2)]
    assert "B" in O.starting_five(rows, before_week=4)["NE"]
    assert O.starting_five(_snaps(weeks=(1, 2)), before_week=3) == {}, "three games before there is a five"
    assert O.starting_five(_snaps(weeks=(1, 2, 3, 4)), before_week=4) == {"NE": list(FIVE)}, "week 4 is not read"
    assert set(O.starting_five(_snaps(team="LAR"), before_week=4)) == {"LA"}, "one spelling a club"


def test_who_counts_as_out():
    five = list(FIVE)
    inj = [{"player": "A", "team": "NE", "status": "Out"}, {"player": "B", "team": "NE", "status": "QUESTIONABLE"},
           {"player": "C", "team": "NE", "status": "Doubtful"}, {"player": "D", "team": "CHI", "status": "OUT"}]
    assert O.out_of("NE", five, inj) == ["A", "C"], "questionable plays; another club's man is not ours"
    for status in ("IR", "INACTIVE", "SUSPENDED", "PUP"):
        assert O.out_of("NE", five, [{"player": "D", "team": "NE", "status": status}]) == ["D"], status
    assert O.out_of("NE", five, [], {("NE", O._name("E")): "on injured reserve"}) == ["E"], "the reserve list"
    from engine.models import Injury
    assert O.out_of("LA", five, [Injury(player="A", team="LAR", position="G", role="", status="OUT")]) == ["A"]


def test_a_line_is_short_at_two_and_a_pick_backs_it_only_against_a_whole_line():
    five = {"NE": list(FIVE), "CHI": ["V", "W", "X", "Y", "Z"]}
    two = [{"player": "A", "team": "NE", "status": "OUT"}, {"player": "C", "team": "NE", "status": "OUT"},
           {"player": "V", "team": "CHI", "status": "OUT"}]
    sl = O.short_lines(["NE", "CHI"], five, two)
    assert sl == {"NE": ["A", "C"]}, "one out (Chicago's) is nothing: 619-617"
    assert O.backs_short("NE", "CHI", "NE", sl) is True
    assert O.backs_short("CHI", "CHI", "NE", sl) is False, "the other side is the lean's own side"
    assert O.backs_short("NE", "CHI", "NE", dict(sl, CHI=["V", "W"])) is False, "both short is no lean"
    assert O.backs_short("NE", "CHI", "DAL", sl) is False and O.backs_short("", "CHI", "NE", sl) is False
    assert O.backs_short("NE", "CHI", "NE", None) is False


def test_the_build_stamps_each_game_and_the_board():
    five = {"NE": list(FIVE)}
    g = SimpleNamespace(home="CHI", away="NE", injuries=[{"player": "A", "team": "NE", "status": "OUT"},
                                                        {"player": "B", "team": "NE", "status": "INACTIVE"}])
    quiet = SimpleNamespace(home="DAL", away="NYG", injuries=[])
    assert O.stamp([g, quiet], five, {}) == {"NE": ["A", "B"]}
    assert g.short_lines == {"NE": ["A", "B"]} and quiet.short_lines == {}
    src = (ROOT / "nfl_build.py").read_text(encoding="utf-8")
    at = src.index("short_lines = _olh.stamp(slate.games, _five, _reserve)")
    assert src.index("QB change check skipped") < at < src.index("A TEAMMATE AT HIS POSITION RULED OUT"), \
        "after the quarterback changes, before the slate is priced"
    assert "_snaps = _lsc(args.season)" in src and "_five = _olh.starting_five(_snaps, before_week=args.week)" in src
    assert 'result["short_lines"] = dict(short_lines)' in src, "the reports read it off the board"
    pipe = (ROOT / "engine" / "pipeline.py").read_text(encoding="utf-8")
    body = pipe[pipe.index("def _game_bets("):pipe.index("\ndef price_props(")]
    assert "_olh.mark_cards(out, games, _info_only)" in body


def test_every_card_says_it_and_the_hold_waits_for_its_switch():
    g = SimpleNamespace(home="CHI", away="NE", short_lines={"NE": ["A", "C"]})

    def cards():
        return [dict(bet_type="moneyline", home="CHI", away="NE", team="NE", recommended=True, warnings=["QB"]),
                dict(bet_type="spread", home="CHI", away="NE", team="CHI", recommended=True),
                dict(bet_type="total", home="CHI", away="NE", team="", recommended=True),
                dict(bet_type="moneyline", home="DAL", away="NYG", team="DAL", recommended=True)]
    held = []

    def info(d, why):
        held.append((d["bet_type"], why))
        d["recommended"] = False
    with _hold("off"):
        cs = cards()
        assert O.mark_cards(cs, [g], info) == 0 and not held, "off: nothing changes but the words"
        assert cs[0]["warnings"] == ["QB", "Two of NE's five starting offensive linemen are out (A and C)."]
        assert cs[2]["short_lines"] == {"NE": ["A", "C"]} and "short_lines" not in cs[3]
        assert all(c["recommended"] for c in cs)
    with _hold("on"):
        cs = cards()
        assert O.mark_cards(cs, [g], info) == 1
        assert held == [("moneyline", "Held: its offensive line is short two or more of its five starters.")]
        assert cs[1]["recommended"] and cs[2]["recommended"] and cs[3]["recommended"], \
            "the other side, the total and another game stay"


def _card(**kw):
    """An NFL moneyline card as `pipeline._finish_bet` publishes one (tests/test_game_price_names_its_book.py)."""
    d = dict(bet_type="moneyline", market="moneyline", market_label="Moneyline",
             has_market=True, home="MIN", away="GB", team="MIN", pick="MIN",
             pick_is_home=True, pick_label="MIN ML", side="", line=0.0,
             matchup="GB @ MIN", win_prob=0.66, fair_prob=0.62, edge=0.04,
             odds=-165, home_odds=-165, away_odds=140, book="DraftKings",
             ev_per_unit=0.05, confidence=6.0, stake_units=0.5,
             grade="B", credible=True, headline="MIN ML", reasons=[],
             recommended=True, live=False, date="2026-09-13",
             kickoff="2026-09-13T20:25:00+00:00",
             short_lines={"MIN": ["A", "B"]}, warnings=[O.card_note("MIN", ["A", "B"])])
    d.update(kw)
    return d


def test_most_likely_refuses_the_short_favorite_only_with_the_switch():
    with _hold("off"):
        row = K.from_game_bet(_card(), "nfl")
        assert row is not None and row["warnings"] == ["Two of MIN's five starting offensive linemen are out (A and B)."]
    with _hold("on"):
        census = {}
        assert K.from_game_bet(_card(), "nfl", census) is None
        assert census == {"its offensive line is short two or more of its five starters": 1}, census
        # The edge card backed the dog: the board flips to the short favorite, and that is the row it refuses.
        dog = _card(team="GB", pick="GB", pick_is_home=False, pick_label="GB ML", win_prob=0.34, fair_prob=0.38,
                    odds=140, headline="GB ML")
        assert K.from_game_bet(dog, "nfl", {}) is None
        # The short club is the dog: the favorite the board shows is the lean's own side.
        row = K.from_game_bet(_card(short_lines={"GB": ["A", "B"]}), "nfl")
        assert row is not None and row.get("team") == "MIN"
        both = _card(short_lines={"MIN": ["A", "B"], "GB": ["C", "D"]})
        assert K.from_game_bet(both, "nfl") is not None, "both short: no lean"
    src = (ROOT / "engine" / "likely.py").read_text(encoding="utf-8")
    body = src[src.index("def from_game_bet("):]
    assert body.index("odds, prob, fair, flipped = other_odds") < body.index("_olh.backs_short(team, home, away") \
        < body.index('return _refuse(census, "under the likelihood floor")'), "after the flip, before the floor"


def test_the_report_says_the_record_beside_the_line():
    g = {"away": "NE", "home": "CHI", "scan": {
        "line_out": {"NE": ["Alijah Vera-Tucker (LG)", "Ben Brown (RG)"]},
        "injuries": [{"team": "NE", "player": "Alijah Vera-Tucker", "position": "G", "status": "OUT"},
                     {"team": "NE", "player": "Ben Brown", "position": "C", "status": "OUT"}]}}
    names = {"NE": "Patriots", "CHI": "Bears"}
    board = {"games": [g], "short_lines": {"NE": ["Alijah Vera-Tucker", "Ben Brown"]}}
    head = "Two of the Patriots' starting offensive linemen are out (Alijah Vera-Tucker and Ben Brown)."
    with _hold("off"):
        said = R.line_sentence(R.Ctx(g, board, names=names))
        assert said == head + " " + O.record_words(held=False), said
        for bit in ("98 times in 219 (45%)", "under half in nine seasons of ten", "4 times in 11 this season",
                    "won 56% of the time where the moneyline said 68%", "so our numbers and picks stay as they are"):
            assert bit in said, bit
    with _hold("on"):
        said = R.line_sentence(R.Ctx(g, board, names=names))
        assert said.endswith("So we do not back them on the moneyline or the spread; their players' numbers stay "
                             "as they are."), said
    both = dict(board, short_lines={"NE": ["Alijah Vera-Tucker", "Ben Brown"], "CHI": ["X", "Y"]})
    assert R.line_sentence(R.Ctx(g, both, names=names)) == (
        head + " Two of the Bears' starting offensive linemen are out (X and Y)."), "both short: both said, no lean"
    # The board's five count it where the depth chart's spots name one.
    thin = {"away": "NE", "home": "CHI", "scan": {"line_out": {"NE": ["Alijah Vera-Tucker (LG)"]}}}
    said = R.line_sentence(R.Ctx(thin, dict(board, games=[thin]), names=names))
    assert said.startswith(head), said


def test_the_fit_counts_as_the_board_does():
    src = (ROOT / "olhealthfit.py").read_text(encoding="utf-8")
    assert "from engine import olhealth as O" in src and "five = O.starting_five(rows).get(t) or []" in src
    import olhealthfit as F
    rows = [{"past": 3.0, "margin": 7, "fair": 0.6}, {"past": -2.0, "margin": -3, "fair": 0.4},
            {"past": 0.0, "margin": 1, "fair": 0.5}]
    rec = F.record(rows)
    assert (rec["covered"], rec["failed"]) == (1, 1), "a push is neither"
    m = O.MEASURED
    assert (m["covered"], m["failed"], m["unseen_covered"], m["unseen_failed"]) == (98, 121, 4, 7)
    assert "covered 98-121 (44.7%)" in O.__doc__ and "4-7 in 2026" in O.__doc__
    assert O.HOLD_ENV == "QB_SHORT_LINE_HOLD" and not O.hold_on() or os.environ.get(O.HOLD_ENV), "off by default"


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
