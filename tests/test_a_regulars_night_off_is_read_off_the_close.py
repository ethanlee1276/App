"""The What-if Sim's measurement: what the close does to a basketball team's points when one of its top three regulars
sits (engine/sitsread, 9 December 2026).

The owner said yes to the What-if Sim (idea 2), the NBA first. The NFL's if-he-sits game moves its team's line by what
the market measured when a usual starting quarterback sat (3.03 points behind a downgrade, a control beside it), and a
basketball game played without a man needs the same number first: the sims play each side to the points its line
implies. `homecheck.py sits` reads it on the box's tape and box scores: a team's implied points on the first night one
of its top three sits (he played the night before and plays again within ten), against its last four with all three,
by his place in the three, beside a control (all three play after a night all three played) and the opponent's move.
Read-only; nothing it reads moves a line until its counts are enough.

    python3 tests/test_a_regulars_night_off_is_read_off_the_close.py
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db, sitsread as SR                                     # noqa: E402

DAYS = [f"2026-11-{d:02d}" for d in range(1, 25)]


def _conn():
    c = db.connect(Path(tempfile.mkdtemp()) / "history.db")
    return c


def _game(c, d, home, away, spread, total):
    """A played game and its close: the home side's spread and the total, taken before the tip."""
    c.execute("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score) "
              "VALUES ('nba', 2027, ?, ?, ?, ?, 110, 100)", (d, f"{d}{home}", home, away))
    ev = f"{d}_{away}_{home}"
    for market, player, line in (("spread", home, spread), ("total", "TOTAL", total)):
        c.execute("INSERT INTO odds_history (sport, taken_at, event_id, home, away, player, market, book, line, "
                  "over_odds, commence_time) VALUES ('nba', ?, ?, ?, ?, ?, ?, 'best', ?, -110, ?)",
                  (f"{d}T20:00:00Z", ev, home, away, player, market, line, f"{d}T23:30:00Z"))


def _mins(c, d, team, players):
    for p, m in players.items():
        c.execute("INSERT INTO player_game_logs (sport, season, period, game_id, player, team, market, value) "
                  "VALUES ('nba', 2027, ?, ?, ?, ?, 'min', ?)", (d, f"{d}{team}", p, team, m))


def _season(c, star_out_on=None, gone_after=None):
    """HOM plays VIS every day: HOM's three regulars A (36), B (32), C (28) and a bench man; the close gives HOM 115 a
    night (total 220, HOM -10), and on the night A sits the market takes HOM to 110 (total 216, HOM -4)."""
    for i, d in enumerate(DAYS):
        out = d == star_out_on or (gone_after is not None and i > gone_after)
        if out:
            _game(c, d, "HOM", "VIS", -4.0, 216.0)          # HOM 110, VIS 106
        else:
            _game(c, d, "HOM", "VIS", -10.0, 220.0)         # HOM 115, VIS 105
        team = {"B": 32.0, "C": 28.0, "D": 18.0}
        if not out:
            team["A"] = 36.0
        _mins(c, d, "HOM", team)
        _mins(c, d, "VIS", {"X": 34.0, "Y": 33.0, "Z": 30.0})
    c.commit()


def test_implied_points_from_the_close():
    imp = SR.implied({("2026-11-01", "HOM", "VIS"): {"spread": -10.0}}, {("2026-11-01", "HOM", "VIS"): 220.0})
    assert imp == {("2026-11-01", "HOM"): 115.0, ("2026-11-01", "VIS"): 105.0}


def test_the_first_night_the_top_man_sits_moves_his_teams_points_and_the_control_does_not():
    c = _conn()
    _season(c, star_out_on=DAYS[12])
    r = SR.read(c, "nba", [2027])
    sat = r["sat"][1]["team"]
    assert sat == {"n": 1, "mean": -5.0, "se": None}, r["sat"]
    assert r["sat"][1]["opp"]["mean"] == 1.0, "the visitors' points rose a point that night"
    assert r["sat"][2]["team"] is None and r["sat"][3]["team"] is None
    ctrl = r["control"]["team"]
    assert ctrl["mean"] == 0.0 and ctrl["n"] > 10, ctrl
    # Both teams' full nights after a full night: HOM's 17 (the night after he sits is neither a first night out nor a
    # control, the night before was not a full one) and VIS's 19, whose +1 that night its next four give back.
    assert ctrl["n"] == 36 and ctrl["mean"] == 0.0, ctrl
    lines = SR.report(c, leagues=("nba",), seasons=[2027])
    assert "  first by minutes sits: team -5.00 (n 1); the opponent +1.00 (n 1)" in lines, lines
    assert any(x.startswith("  control, all three play: team +0.00") for x in lines), lines


def test_a_man_who_never_comes_back_is_gone_not_sitting():
    c = _conn()
    _season(c, gone_after=12)
    r = SR.read(c, "nba", [2027])
    assert r["sat"][1]["team"] is None, "no return within ten: a departure, not a night off"


def test_two_of_three_out_together_are_counted_apart():
    c = _conn()
    for d in DAYS:
        _game(c, d, "HOM", "VIS", -10.0, 220.0)
        _mins(c, d, "VIS", {"X": 34.0, "Y": 33.0, "Z": 30.0})
        if d == DAYS[12]:
            _mins(c, d, "HOM", {"C": 28.0, "D": 18.0, "E": 30.0})
        else:
            _mins(c, d, "HOM", {"A": 36.0, "B": 32.0, "C": 28.0, "D": 18.0})
    c.commit()
    r = SR.read(c, "nba", [2027])
    assert r["two_out"] == 1 and all(r["sat"][k]["team"] is None for k in (1, 2, 3))


def test_the_box_can_ask():
    hc = (ROOT / "homecheck.py").read_text(encoding="utf-8")
    assert '"sits": (sits, ' in hc
    assert "homecheck.py sits" in (ROOT / "docs" / "RUN_NEXT.md").read_text(encoding="utf-8")
    assert "homecheck.py sits" in (ROOT / "docs" / "WHEN_YOU_ARE_HOME.md").read_text(encoding="utf-8")


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
