"""The reason on a basketball pick is about the bet it sits under (29 December 2026).

Found on a rendered NBA report: "over 5.5 rebounds" opened with the points the other side allows, and an under on steals
was backed by how few points its team should score. One matchup read a man served every kind of bet on him. Now a reason
about a stat goes only on a bet on that stat (engine/nba/legwords), on the pick's card and on its parlays' legs, and
every kind says how often his own last games landed on its side, which no basketball card did.

    python3 tests/test_a_basketball_picks_reason_fits_the_bet.py
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gameparlays as GP                                 # noqa: E402
from engine import gamereport as R                                   # noqa: E402

PTS = "NYK allows the 2nd-most points a game (121.0)"
REB = "NYK allows the 5th-most rebounds a game (46.1)"
AST = "NYK allows the 3rd-fewest assists a game (22.0)"
FEW = "NYK allows the 2nd-fewest points a game (104.0)"
LOW = "BOS is expected to score only 104.0 by the lines — -9.0 on the league's average"
MINS = "Minutes down 14% over the last five (26.0 a game, 30.2 before)"
SLOW = "A slow game: BOS and NYK average 96.0 possessions per 48 between them (-3.0 on the league)"
OURS = "Projected 31 min × per-minute rate → 5.0"


def _read(pro=(), con=(), read="good"):
    return {"player": "Ann", "team": "BOS", "opp": "NYK", "read": read, "label": "Good spot", "pro": list(pro),
            "con": list(con), "notes": [], "lean": []}


def _row(market, side, line, vals=(6, 8, 4, 6, 6, 8, 3, 6, 6, 6), **over):
    return dict({"player": "Ann", "team": "BOS", "opponent": "NYK", "home": "BOS", "away": "NYK", "market": market,
                 "market_label": market, "side": side, "line": line, "odds": -150, "book": "FanDuel", "model_prob": 0.7,
                 "recent_values": list(vals), "reasons": [OURS]}, **over)


def _ctx(read, form=None):
    c = R.Ctx.__new__(R.Ctx)
    c.reads, c.form, c.sport = [read], form or {}, "nba"
    return c


def _why(row, read):
    return R.card_why(_ctx(read), row, {})


def _leg(row, read):
    return GP.why_lines(row, row, read)


def test_a_rebounds_over_is_backed_by_rebounds_not_by_points():
    row, read = _row("reb", "Over", 5.5), _read([PTS, REB])
    assert _why(row, read) == [REB], _why(row, read)
    assert _leg(row, read) == [REB, OURS], _leg(row, read)


def test_an_under_says_what_holds_that_stat_down():
    read = _read([], [FEW, LOW, MINS, SLOW], "tough")
    for market, line in (("stl", 1.5), ("blk", 1.5), ("reb", 7.5)):
        row = _row(market, "Under", line)
        assert _why(row, read) == [MINS, SLOW], (market, _why(row, read))
        assert _leg(row, read) == [MINS, SLOW, OURS], (market, _leg(row, read))
    assert _why(_row("fg3m", "Under", 1.5), read) == [LOW, MINS], "a side's scoring does bear on threes"


def test_a_sum_takes_the_reasons_of_its_parts():
    both = _read([PTS, REB], [AST], "neutral")
    assert _why(_row("reb_ast", "Under", 9.5), both) == [AST, f"The main way it loses: {REB}"]
    assert _why(_row("pra", "Over", 30.5), both)[:2] == [PTS, REB]


def test_a_read_that_leans_nowhere_still_says_what_it_found_on_this_bet():
    read = _read([], ["NYK allows the fewest rebounds a game (38.2)", FEW], "neutral")
    assert _why(_row("reb", "Under", 7.5), read) == ["NYK allows the fewest rebounds a game (38.2)"]
    assert _why(_row("stl", "Under", 1.5), read) == []
    nfl = _read([], ["NYG allows the fewest receiving yards (180 a game)"], "neutral")
    assert _why(_row("rec_yds", "Under", 46.5), nfl) == [], "another league's card is as it was"


def test_the_way_it_loses_is_about_the_bet_too():
    read = _read([MINS.replace("down", "up")], [FEW])
    assert not any("main way" in x for x in _why(_row("reb", "Over", 5.5), read)), "points allowed do not cost a rebounds over"
    assert any("main way" in x for x in _why(_row("pts", "Over", 15.5), read))


def test_every_kind_says_his_own_last_games_on_its_side():
    c = _ctx(_read())
    assert R.card_form(c, _row("reb", "Over", 5.5)) == "Over 5.5 in 8 of the last 10 games (last 5: 6, 8, 4, 6, 6)"
    got = R.card_form(c, _row("stl", "Under", 1.5, (1, 0, 2, 1, 1, 3, 0)))
    assert got == "Under 1.5 in 5 of the last 7 games (last 5: 1, 0, 2, 1, 1)", got
    assert R.card_form(c, _row("ast", "Under", 5.0, (5, 4, 6, 5, 4))).startswith("Under 5 in 2 of the last 5"), "on the number is no win"
    assert R.card_form(c, _row("reb", "Over", 5.5, (6, 7))) == "" and R.card_form(c, _row("reb", "Over", None)) == ""


def test_a_mans_shots_are_no_reason_for_a_rebounds_or_a_steals_bet():
    up = "Usage up: 24% of BOS's plays while on the floor over the last five, 19% before"
    took = "In the 9 games Bo missed, this player took 24% of BOS's points (19% with Bo playing)"
    read = _read([up, took, MINS.replace("down", "up")])
    for market in ("reb", "stl", "blk"):
        assert _why(_row(market, "Over", 1.5), read) == [MINS.replace("down", "up")], (market, _why(_row(market, "Over", 1.5), read))
    assert _why(_row("pts", "Over", 15.5), read)[:2] == [up, took]


def test_the_last_games_are_ten_at_most():
    got = R.card_form(_ctx(_read()), _row("reb", "Over", 5.5, (6,) * 10 + (1, 1)))
    assert got == "Over 5.5 in 10 of the last 10 games (last 5: 6, 6, 6, 6, 6)", got


def test_the_other_leagues_say_what_they_said():
    nfl = _read(["NYG allows the 2nd-most receiving yards (260 a game)", "KC is expected to score 30.0 by the lines"])
    assert _why(_row("rec_yds", "Over", 46.5), nfl) == nfl["pro"]
    assert _leg(_row("rec_yds", "Over", 46.5), nfl)[:2] == nfl["pro"]
    assert R.card_form(_ctx(nfl), _row("rec_yds", "Over", 46.5)) == "", "no game log, nothing said"


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
