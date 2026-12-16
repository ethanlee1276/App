"""A traded man's usage share each week is of the club he played for that week.

The usage board (engine/fantasy.usage_board) divides a man's carries or targets each week by his club's. Since
2026-12-15 he is filed under his latest game's club, and every week was divided by that club's totals, his weeks
for the club he left included. The 2026-12-16 review found Kendre Miller (New Orleans to Dallas) with Week 6 at
133% (20 New Orleans carries over Dallas's 15), his 4-week share 63.8% against a true 47.5%, and the board ranking
him 4th of its 60 movers. Each week is now over the club he played for that week: on the same rows he reads season
38.0%, 4-week 47.5%, last 25.9%, no share on the board over 100%.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import db                                         # noqa: E402
from engine import fantasy as F                               # noqa: E402


def _log(player, team, wk, value, market="carries"):
    return {"sport": "nfl", "season": 2026, "period": f"{wk:03d}", "game_id": f"{team}-{wk:03d}", "player": player,
            "team": team, "opponent": "OPP", "position": "RB", "home": 1, "market": market, "value": value}


def _conn():
    """The traded back: New Orleans weeks 1 to 7 (20 carries in Week 6), Dallas weeks 11 to 13 (7 a game). New
    Orleans' other back takes 18 a game; Dallas's lead back 12, and Dallas has a light Week 6 (5 carries)."""
    conn = db.connect(":memory:")
    rows = []
    for wk in range(1, 8):
        rows += [_log("Traded Back", "NO", wk, 20.0 if wk == 6 else 10.0), _log("Saints Back", "NO", wk, 18.0)]
    for wk in range(1, 14):
        if wk == 10:
            continue
        rows.append(_log("Dallas Lead", "DAL", wk, 5.0 if wk == 6 else 12.0))
        if wk >= 11:
            rows.append(_log("Traded Back", "DAL", wk, 7.0))
    for r in list(rows):
        rows.append({**r, "market": "fp_ppr", "value": 10.0})
    db.upsert_player_logs(conn, rows)
    return conn


def test_each_week_is_over_the_club_he_played_for():
    board = {r["player"]: r for r in F.usage_board(_conn(), 2026)}
    back = board["Traded Back"]
    own = [10 / 28] * 5 + [20 / 38, 10 / 28] + [7 / 19] * 3          # weeks 1-7 at NO, 11-13 at DAL
    assert back["team"] == "DAL"
    assert back["last"] == round(7 / 19, 3), back
    assert back["l4"] == round(sum(own[-5:-1]) / 4, 3), back
    assert back["season"] == round(sum(own) / len(own), 3), back
    assert all(r[k] is None or r[k] <= 1.0 for r in board.values() for k in ("season", "l4", "last")), board


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
