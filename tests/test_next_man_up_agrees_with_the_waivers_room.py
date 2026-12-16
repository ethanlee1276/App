"""The injuries page's "Next man up" and the waivers room name the same heirs, in the same order, at the same share.

Both come from one join in engine/waivers.py: `vacancies` (the waivers room's inherited jobs) and `next_up` (the
injuries page's line under each hurt man). On 2026-12-15 `vacancies` moved to each heir's LAST game's share, the
share he holds now, and stopped naming an heir the injury report has ruled out himself. `next_up` kept the
season's share and every heir, and the 2026-12-16 review found the two pages naming the next man in opposite
orders on real 2026 rows: under Ollie Gordon II, "Jaylen Wright 16% · Kaytron Allen 14%" on the injuries page, and
Kaytron Allen at 50% then Jaylen Wright at 30% in the waivers room.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import waivers as WV                              # noqa: E402

USAGE = [
    {"player": "Season Back", "team": "MIA", "position": "RB", "season": 0.163, "last": 0.30, "delta": 0.05,
     "last_week": 14},
    {"player": "Rising Back", "team": "MIA", "position": "RB", "season": 0.138, "last": 0.50, "delta": 0.36,
     "last_week": 14},
    {"player": "Hurt Too", "team": "MIA", "position": "RB", "season": 0.40, "last": 0.60, "delta": 0.0,
     "last_week": 14},
    {"player": "No Last Game", "team": "MIA", "position": "RB", "season": 0.20, "last": None, "delta": None,
     "last_week": 13},
]
INJURIES = [{"team": "MIA", "player": "Star Back", "position": "RB", "status": "Out"},
            {"team": "MIA", "player": "Hurt Too", "position": "RB", "status": "Out"}]


def test_both_pages_name_the_same_heirs_in_the_same_order_at_the_same_share():
    room = [(r["player"], r["share"]) for r in WV.vacancies(INJURIES, USAGE) if r["hurt"] == "Star Back"]
    line = next(n for n in WV.next_up(INJURIES, USAGE) if n["hurt"] == "Star Back")
    assert room == [("Rising Back", 0.50), ("Season Back", 0.30), ("No Last Game", 0.20)], room
    assert [(h["player"], h["share"]) for h in line["heirs"]] == room, line["heirs"]
    assert line["heirs"][0]["share_season"] == 0.138, "the season's share is kept beside it"


def test_a_man_ruled_out_himself_is_nobody_s_next_man_up():
    for n in WV.next_up(INJURIES, USAGE):
        assert "Hurt Too" not in [h["player"] for h in n["heirs"]], n


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
