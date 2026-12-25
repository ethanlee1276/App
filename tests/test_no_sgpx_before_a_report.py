"""No SGPX parlay is made only of games whose reports are not out (25 December 2026).

The owner, on Christmas: "I know once 12 hit the parlays for the green bay game was out so the sgpx with the bills game was
made but I also saw sgpx parlays made for the bills and the rams games which doesn't make sense bc neither of those game
reports we written". Every ticket has a leg from a game that has posted (engine/sgpx ``unwritten``).

    python3 tests/test_no_sgpx_before_a_report.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import sgpx as S                                        # noqa: E402

L = __import__("test_new_sgpx_post_from_the_later_games")

CHRISTMAS = [("GB", "CHI", "13:00"), ("BUF", "DEN", "16:30"), ("LA", "SEA", "20:15")]


def _games(t):
    return {leg["sgpx_game"] for leg in t["legs"]}


def test_christmas_has_only_the_packers_game_to_build_on_at_noon():
    # The later games' legs are far the likeliest, as when they crowd the posted game's out of the pool.
    d = L.Day("nfl", CHRISTMAS, change=lambda leg: leg.update(p=0.9 if leg["player"][:3] != "CHI" else 0.62))
    d.build("12:42")
    first = d.tickets()
    assert len(first) >= 4, ("the day's first set is still made", len(first))
    assert all("GB@CHI" in _games(t) for t in first), [sorted(_games(t)) for t in first]
    assert {"BUF@DEN", "LA@SEA"} <= set().union(*map(_games, first)), "beside either later game"
    d.build("16:10")
    new = d.tickets(later=True)
    assert new and all("BUF@DEN" in _games(t) for t in new), ("once Buffalo's report is out", [_games(t) for t in new])


def test_a_leg_from_a_posted_game_is_enough_and_none_is_not():
    early, up = {"sgpx_early": True}, {"sgpx_early": False}
    assert S.unwritten([early, early]) and S.unwritten([early] * 3)
    assert not S.unwritten([early, up]) and not S.unwritten([{}, {}])


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
