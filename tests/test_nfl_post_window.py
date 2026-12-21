"""The NFL posting deadline does not depend on an injury feed answering."""
import datetime as dt
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import launch
from engine.sources import espninjuries

GAME = {"home": "MIN", "away": "DET", "date": "2026-12-20", "kickoff": "20:20",
        "post_at": "2026-12-21T00:05:00Z"}
BOARD = {"game_parlays": {"games": [GAME]}}
START = dt.datetime(2026, 12, 21, 1, 20, tzinfo=dt.timezone.utc)


def due(minutes):
    return launch._nfl_due_now(START - dt.timedelta(minutes=minutes), BOARD)


def test_late_post_does_not_require_the_feed():
    with patch.object(espninjuries, "fetch_injuries", side_effect=TimeoutError) as get:
        assert due(50) == ["DET@MIN"]
        assert due(49) == ["DET@MIN"]
        get.assert_not_called()


def test_only_check_inactives_in_the_window():
    with patch.object(espninjuries, "fetch_injuries", side_effect=TimeoutError) as get:
        assert due(76) == []
        get.assert_not_called()
        assert due(75) == [] and due(51) == []
        assert get.call_count == 2


if __name__ == "__main__":
    test_late_post_does_not_require_the_feed()
    test_only_check_inactives_in_the_window()
    print("2 tests passed.")
