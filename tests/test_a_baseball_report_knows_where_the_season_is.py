"""A baseball report says what this point of the season does to starters and bats (29 December 2026; engine/mlb/stakes):
the playoffs, the last week of a team that has clinched or is out of it, a team's first ten games. "Clinched" and "out" are
proved, never guessed. Words alone: no pick is moved.

    python3 tests/test_a_baseball_report_knows_where_the_season_is.py
"""
from __future__ import annotations

import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import divisions, leaguereport                          # noqa: E402
from engine.mlb import stakes                                       # noqa: E402

CLUBS = sorted(divisions.MLB)


def group(t):
    return divisions.group_of("mlb", t)


def _places(wins, rng):
    """The twelve in: each division's most wins, then three wild cards a league, ties settled by a coin."""
    order = sorted(CLUBS, key=lambda t: (-wins[t], rng.random()))
    first = {group(t): t for t in reversed(order)}
    got = set(first.values())
    for lg in {group(t)[0] for t in CLUBS}:
        got |= set([t for t in order if group(t)[0] == lg and t not in got][:stakes.WILD_CARDS])
    return got, set(first.values())


def test_clinched_and_out_hold_however_the_games_left_go():
    rng = random.Random(5)
    seen = {"out": 0, "first": 0, "in": 0, "open": 0}
    for _ in range(60):
        left = rng.randint(1, 9)
        wins = {t: rng.randint(60, 100) for t in CLUBS}
        got = stakes.standing([{"team": t, "wins": wins[t], "games": 162 - left} for t in CLUBS], group)
        for t in CLUBS:
            seen[got[t]["state"]] += 1
        for k in range(60):
            # …the worst for every club in turn: it loses the rest and all others win; then chance.
            me = CLUBS[k % 30]
            end = {t: wins[t] + (rng.randint(0, left) if k >= 30 else 0 if t == me else left) for t in CLUBS}
            flip = dict(end, **{me: wins[me] + left}) if k < 30 else end
            flip = {t: (v if t == me else wins[t]) for t, v in flip.items()} if k < 30 else flip
            for final in (end, flip):
                places, firsts = _places(final, rng)
                for t in CLUBS:
                    st = got[t]["state"]
                    assert not (st == "out" and t in places), (t, "was called out and got in")
                    assert not (st in ("in", "first") and t not in places), (t, "was called in and missed")
                    assert not (st == "first" and t not in firsts), (t, "was called first and was not")
    assert min(seen.values()) > 20, seen


DATES = {"regular_start": "2027-03-25", "post_start": "2027-09-28"}


def _rows(left, wins):
    return [{"team": t, "wins": wins[t], "games": 162 - left} for t in CLUBS]


def _wins():
    return dict({t: 80 for t in CLUBS}, LAD=105, SF=52)


def _said(day, games, rows, dates=DATES):
    return stakes.report(day, games, table=lambda season, d: rows, dates=lambda season: dates)


def test_the_reports_words_come_off_the_leagues_table():
    games = [{"away": "SF", "home": "LAD"}, {"away": "NYY", "home": "BOS"}]
    got = _said("2027-09-20", games, _rows(4, _wins()))
    assert set(got) == {"SF@LAD"}, "a game between two clubs still in it says nothing"
    s = got["SF@LAD"]["stakes"]
    assert (s["LAD"]["state"], s["SF"]["state"], s["LAD"]["left"]) == ("first", "out", 4), s
    assert _said("2027-09-16", games, _rows(8, _wins())) == {}, "the division is won, but eight games left is not the last week"
    assert _said("2027-09-20", games, _rows(4, _wins())[:29]) == {}, "a table short of a club proves nothing"


def test_the_playoffs_start_when_the_league_says():
    g = [{"away": "SF", "home": "LAD"}]
    oct_ = {"SF@LAD": {"stakes": {"playoffs": True}}}
    assert _said("2027-09-28", g, []) == oct_, "the league's own first day"
    assert _said("2027-10-02", g, [], {}) == oct_, "no calendar: the usual date"


def test_a_clubs_first_ten_games_start_on_opening_day():
    g, none = [{"away": "SF", "home": "LAD"}], [{"team": t, "wins": 0, "games": 0} for t in CLUBS]
    first = _said("2027-03-25", g, none)["SF@LAD"]["stakes"]
    assert set(first) == {"SF", "LAD"} and first["SF"]["played"] == 0, first
    assert _said("2027-03-20", g, none) == {}, "spring training is not the season"
    assert _said("2027-03-20", g, none, {}) == {}, "no calendar and nothing played: nothing said"
    ten = [{"team": t, "wins": 5, "games": 10} for t in CLUBS]
    assert _said("2027-04-05", g, ten) == {}, "the eleventh game is like any other"


def test_spring_finals_and_an_old_copy_never_count():
    """The finals on file hold spring training too (engine/db.coverage_gaps says so), so the table is the league's; and
    a copy of it kept from two days ago says nothing of tonight."""
    import os
    import time
    from engine.sources import fetch as F, leaguestandings as L
    d = Path(tempfile.mkdtemp())
    keep = (F.CACHE_DIR, L.fetch)
    F.CACHE_DIR = d
    asked = []
    L.fetch = lambda sport, season: asked.append((sport, season)) or [{"team": "LAD", "wins": 3, "losses": 1}]
    try:
        assert stakes._table(2027, "2027-04-01") == [{"team": "LAD", "wins": 3, "games": 4}]
        assert asked == [("mlb", 2027)]
        kept = d / "standings_mlb_2027.json"
        kept.write_text("{}", encoding="utf-8")
        assert stakes._table(2027, "2027-04-01"), "a copy of this hour is good"
        os.utime(kept, (time.time() - 2 * 86400,) * 2)
        assert stakes._table(2027, "2027-04-01") == []
    finally:
        F.CACHE_DIR, L.fetch = keep


def _short(said):
    g = {"away": "SF", "home": "LAD", "date": "2027-09-24", "kickoff": "2027-09-25T02:10:00Z"}
    r = leaguereport.build(g, {"games": [g]}, sport="mlb", names={"SF": "Giants", "LAD": "Dodgers"}, meta=said)
    return str(r)


def test_the_report_says_it_and_says_nothing_the_rest_of_the_year():
    s = {"LAD": {"state": "first", "left": 4, "played": 158}, "SF": {"state": "out", "left": 1, "played": 161}}
    text = _short({"stakes": s})
    assert "The Dodgers have won the division, with 4 games left. Teams like that pull their starters early" in text, text[:800]
    assert "The Giants can no longer make the playoffs, with one game left." in text
    assert "Starters come out early in the playoffs." in _short({"stakes": {"playoffs": True}})
    cold = _short({"stakes": {t: {"state": "open", "left": 156, "played": 6} for t in ("SF", "LAD")}})
    assert cold.count("Bats are a little cold") == 1 and cold.count("Starters are held back in a team's first ten games") == 1
    both = _short({"stakes": {t: {"state": "in", "left": 2, "played": 160} for t in ("SF", "LAD")}})
    assert both.count("have clinched a playoff place, with 2 games left.") == 2, both[:800]
    assert both.count("pull their starters early") == 1 and "The same goes for their starter." in both, "said once"
    plain = _short({})
    assert "pull their starters" not in plain and "Bats are a little cold" not in plain and "held back" not in plain


def test_the_build_hands_it_to_the_reports():
    src = (ROOT / "mlb_build.py").read_text(encoding="utf-8")
    assert "_lgr.attach(result, 'mlb', meta=_when, out=args.out)" in src
    assert src.index("_stk.report(") < src.index("_lgr.attach(result, 'mlb'")


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print(f"  ok  {name}")
    print(f"\n{n} tests passed.")
