"""A football player who moved in the season has one row for each bet, not two (engine/sources/nflverse).

29 December 2026, a week 18 board built from this season's data: Kirk Cousins (Las Vegas, then Minnesota), Keenan
Allen, Josh Downs and Jacoby Brissett stood on it twice for every bet they had, because each was among the busiest men
of both his clubs and every spec is filed under the club he is with now.

    python3 tests/test_a_man_who_changed_clubs_has_one_row_a_bet.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.sources import nflverse as NV                         # noqa: E402


def _row(name, team, week, pos, pid, **n):
    return {"player_display_name": name, "player_id": pid, "team": team, "week": str(week), "position": pos,
            "season_type": "REG", **{k: str(v) for k, v in n.items()}}


def _rows():
    out = []
    for wk in range(1, 9):
        moved = "IND" if wk < 6 else "SF"
        out.append(_row("Slot Mover", moved, wk, "WR", "00-1", targets=9, receptions=6, receiving_yards=70))
        out.append(_row("Stay Home", "SF", wk, "WR", "00-2", targets=10, receptions=6, receiving_yards=80))
        out.append(_row("Colt One", "IND", wk, "WR", "00-3", targets=5, receptions=3, receiving_yards=30))
    return out


def test_one_row_a_bet():
    specs = NV.top_players_for_week(_rows(), {"SF", "IND"}, 9)
    now = lambda player, pid="": {"Slot Mover": "SF", "Stay Home": "SF", "Colt One": "IND"}[player]      # noqa: E731
    twice = [s for s in specs if s.player == "Slot Mover" and s.market == NV.RECEPTIONS]
    assert len(twice) == 2 and {s.team for s in twice} == {"SF", "IND"}, "the data makes the pair"
    got = NV.one_spec_each(specs, now)
    mine = [s for s in got if s.player == "Slot Mover"]
    assert len(mine) == len({s.market for s in mine}) and {s.team for s in mine} == {"SF"}, "the one at his new club"
    assert [s for s in got if s.player != "Slot Mover"] == [s for s in specs if s.player != "Slot Mover"], "nobody else"


def test_two_men_of_one_name_keep_theirs():
    a = NV.PlayerSpec("Same Name", NV.RECEPTIONS, "wr1", "WR", "SF")
    b = NV.PlayerSpec("Same Name", NV.RECEPTIONS, "wr1", "WR", "IND")
    a.pid, b.pid = "00-7", "00-8"
    assert NV.one_spec_each([a, b], lambda p, pid="": {"00-7": "SF", "00-8": "IND"}[pid]) == [a, b]


def test_a_man_with_rows_at_his_old_club_alone_keeps_his_first():
    a = NV.PlayerSpec("Just Signed", NV.RECEPTIONS, "wr2", "WR", "IND")
    b = NV.PlayerSpec("Just Signed", NV.RECEPTIONS, "wr3", "WR", "TEN")
    assert NV.one_spec_each([a, b], lambda p, pid="": "SF") == [a]


def test_the_build_asks():
    src = (ROOT / "engine" / "sources" / "nflverse.py").read_text(encoding="utf-8")
    assert "specs = one_spec_each(one_quarterback_each(specs, team_of), team_of)" in src


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for f in tests:
        f()
    print(f"{len(tests)} tests passed.")
