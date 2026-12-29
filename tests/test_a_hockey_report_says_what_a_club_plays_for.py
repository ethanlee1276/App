"""Hockey's last weeks: what a club still plays for, on the report and in the second look (engine/nhl/stakes).

The owner, 29 December 2026: "knowing where we are in the seasons and who's going to be used and who's not and who's
clinched and who's not". Over four seasons a club already in the playoffs sat 29% of its first men in its last game and
14% with two or three left, where 3 to 5% is usual. What these hold:

  * nothing is said before a club's last ten games, and what is said is proved off the points (84 games a club);
  * a settled club's first men are given fewer minutes in its last three games and its fourth line more, and nobody
    else's move;
  * the report says it in plain words under Game facts, and says nothing where the board carries nothing;
  * the build hangs it on the game, and a build where it cannot be read is still made.

    python3 tests/test_a_hockey_report_says_what_a_club_plays_for.py
"""
from __future__ import annotations

import copy
import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import db, leaguereport as LR                    # noqa: E402
from engine.nhl import stakes as ST                           # noqa: E402

CLUBS = ("ANA BOS BUF CAR CBJ CGY CHI COL DAL DET EDM FLA LAK MIN MTL NJD NSH NYI NYR OTT PHI PIT SEA SJS STL TBL TOR UTA "
         "VAN VGK WPG WSH").split()


def _season(rounds):
    """Every club plays every round; the one named first in the alphabet's order below always wins, so the table is that
    order. Half of the losses are in overtime."""
    conn, order, rows = db.connect(Path(tempfile.mkdtemp()) / "h.db"), sorted(CLUBS, key=lambda t: (t[1], t)), []
    ring = list(order)
    for r in range(rounds):
        day = (dt.date(2026, 9, 29) + dt.timedelta(days=2 * r)).isoformat()
        for i in range(16):
            h, a = ring[i], ring[31 - i]
            won = order.index(h) < order.index(a)
            rows.append({"sport": "nhl", "season": 2026, "period": day, "game_id": f"{r}-{i}", "home": h, "away": a, "date": day,
                         "home_score": 4 if won else 2, "away_score": 2 if won else 4,
                         "extra": '{"type": 2, "ended_in": "%s"}' % ("OT" if (r + i) % 2 else "REG")})
        ring = [ring[0], ring[-1]] + ring[1:-1]
    db.upsert_games(conn, rows)
    return conn, order


def test_nothing_before_the_last_ten_and_then_only_what_is_proved():
    conn, _o = _season(70)
    assert ST.standing(conn, 2026, "2027-04-01") == {}, "fourteen games left"
    conn, order = _season(82)
    got = ST.standing(conn, 2026, "2027-04-01")
    assert len(got) == 32 and {v["left"] for v in got.values()} == {2}, "84 games a club"
    assert got[order[0]]["state"] == "in" and got[order[-1]]["state"] == "out", got
    assert 10 <= sum(v["state"] == "in" for v in got.values()) <= 16 and sum(v["state"] == "out" for v in got.values()) >= 10, got
    assert ST.standing(_season(84)[0], 2026, "2027-04-20") == {}, "the season is over"


def test_only_a_settled_clubs_first_and_fourth_men_move_and_only_at_the_end():
    last, two = {"state": "in", "left": 1}, {"state": "out", "left": 3}
    assert [ST.minutes(last, m, False) for m in (20., 15., 10.)] == [.95, 1., 1.13]
    assert [ST.minutes(two, m, True) for m in (20., 21., 15.)] == [1., .98, 1.05], "a defenceman's part is at more minutes"
    for none in (None, {}, {"state": "", "left": 1}, {"state": "in", "left": 4}, {"state": "in", "left": 0}):
        assert ST.minutes(none, 20., False) == 1., none


def test_the_second_look_runs_him_less():
    T = __import__("test_a_hockey_bet_gets_a_second_look")   # its two clubs (a sibling test file)
    from engine.nhl import secondlook as SL
    walk = SL.walked(T._history(), "2026-12-01")[0]
    usual = SL.tonight(walk, "2026-12-01", T.TONIGHT)
    rest = SL.tonight(walk, "2026-12-01", T.TONIGHT, stands={"BOS": {"state": "in", "left": 1}})
    him = "power man"                                         # 18 minutes a game
    assert abs(rest[him]["toi"] / usual[him]["toi"] - .95) < .01 and rest[him]["points"][0] < usual[him]["points"][0]
    assert rest["ranger power man"] == usual["ranger power man"], "the other club is not settled"


def _facts(stand):
    E = __import__("test_every_league_gets_a_game_report")    # the shared hockey board (a sibling test file)
    b = copy.deepcopy(E._nhl_board())
    if stand:
        b["games"][0]["nhl_tape"]["sides"]["TOR"]["stand"] = stand
    c = LR.Ctx(b["games"][0], b, names=LR.team_names("nhl"), sport="nhl")
    sec = LR.nhl_facts(c)
    return [x for bl in sec["blocks"] for x in bl.get("items") or [] if "playoff" in x or "playing for its place" in x]


def test_the_report_says_it_in_plain_words():
    assert _facts(None) == []
    one = _facts({"state": "in", "left": 1})
    assert len(one) == 1 and "already in the playoffs, and this is its last game" in one[0] and "3 in 10" in one[0], one
    assert "1 in 7" in _facts({"state": "in", "left": 2})[0] and " sat " not in _facts({"state": "in", "left": 6})[0]
    assert "out of the playoff race, with 3 games left" in _facts({"state": "out", "left": 3})[0]
    assert "still playing for its place, with 9 games left" in _facts({"state": "", "left": 9})[0]
    for s in ("in", "out", ""):
        for n in (1, 2, 7):
            w = ST.words({"state": s, "left": n})
            assert w and "—" not in w and not w.endswith("."), w
            assert ("last game of the regular season" in w) == (n == 1), "a club already in still has the playoffs to play"
    assert ST.words({"state": "in", "left": 11}) == ST.words(None) == ""


def test_the_build_hangs_it_on_the_game_and_is_made_without_it():
    import nhl_build
    B = __import__("test_nhl_board_builds")                   # its ten nights and its slate (a sibling test file)
    real = ST.standing

    def built():
        out, _s = nhl_build.build("2025-10-30", B.TONIGHT, B._history(), attach_odds=B._odds, injuries={}, starters={}, lines={})
        return {t: s.get("stand") for t, s in out["games"][0]["nhl_tape"]["sides"].items()}
    try:
        assert set(built().values()) == {None}, "seventy games left"
        ST.standing = lambda conn, season, today="": {"EDM": {"state": "in", "left": 2}}
        assert built() == {"EDM": {"state": "in", "left": 2}, "CGY": None}

        def broken(*_a, **_k):
            raise RuntimeError("no table")
        ST.standing = broken
        assert set(built().values()) == {None}
    finally:
        ST.standing = real


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
    print(f"{len(fns)} tests passed.")
