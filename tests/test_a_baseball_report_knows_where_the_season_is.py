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

from engine import db, divisions, leaguereport                      # noqa: E402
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


def _season(conn, day, left, wins):
    """Finals that give each club ``wins`` of its 162 - left games before ``day``: every game against a team of no league."""
    import datetime as dt
    rows, start = [], dt.date(2027, 3, 28)
    for t in CLUBS:
        for i in range(162 - left):
            d = (start + dt.timedelta(days=i)).isoformat()
            rows.append({"sport": "mlb", "season": 2027, "period": d, "date": d, "game_id": f"{t}-{i}", "home": t,
                         "away": "ZZZ", "home_score": 5.0 if i < wins[t] else 2.0, "away_score": 3.0, "total": 8.5,
                         "spread": 0.0})
    db.upsert_games(conn, rows)
    conn.commit()


def test_the_reports_words_come_off_the_stored_finals():
    from engine import standings
    conn = db.connect(Path(tempfile.mkdtemp()) / "h.db")
    wins = {t: 80 for t in CLUBS}
    lad, sf = "LAD", "SF"
    wins[lad], wins[sf] = 105, 52
    keep = standings.compute
    # The finals of a real season are 30 clubs' own; the made-up opponent is taken out of the table here.
    _season(conn, "2027-09-10", 4, wins)

    def table(*a, **k):
        got = keep(*a, **k)
        got["groups"] = [dict(g, teams=[r for r in g["teams"] if r["team"] in divisions.MLB]) for g in got["groups"]]
        return got
    standings.compute = table
    try:
        got = stakes.report(conn, "2027-09-20", [{"away": sf, "home": lad}, {"away": "NYY", "home": "BOS"}])
        oct_ = stakes.report(conn, "2027-10-15", [{"away": sf, "home": lad}])
    finally:
        standings.compute = keep
    assert set(got) == {"SF@LAD"}, "a game between two clubs still in it says nothing"
    s = got["SF@LAD"]["stakes"]
    assert (s[lad]["state"], s[sf]["state"], s[lad]["left"]) == ("first", "out", 4), s
    assert oct_ == {"SF@LAD": {"stakes": {"playoffs": True}}}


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
    assert cold.count("Bats are a little cold") == 1
    plain = _short({})
    assert "pull their starters" not in plain and "Bats are a little cold" not in plain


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
