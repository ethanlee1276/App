"""The season's logs are complete when every club has played Week 18, not when the first one has.

per_game marks a man who has missed his club's last games (`_missed`), and stops marking anyone once the regular
season's logs are complete, so a man rested in Week 18 is not marked absent all offseason. Until 2026-12-16
"complete" was the latest week ANY club had logged. Week 18 has Saturday games (2025: CAR-TB and SEA-SF on 3
January), so on that Saturday night the season looked over a day early, and every mark came off for Sunday's
lineups: on 2025's logs cut there, 247 men marked at Week 17's end, none with the Saturday games in (Patrick
Mahomes, two games missed, and Lamar Jackson, one, among them). Now the earliest club's latest week decides, and
the same cut keeps 250 (the three more are men who sat out those Saturday games).
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import fantasy_lineup as FL                       # noqa: E402

COLS = "sport, season, period, game_id, player, team, opponent, position, home, market, value"


def _db(last_week, saturday_clubs=(), playoffs=()):
    """Four clubs, a starter on each. Every club has played weeks 1 to `last_week`; the clubs in
    `saturday_clubs` have played Week 18 too, and those in `playoffs` Week 19. The Sunday club's back has
    not played since Week 15."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(f"CREATE TABLE player_game_logs ({COLS})")
    men = {"CAR": ("Saturday Back", "RB"), "TB": ("Saturday Receiver", "WR"),
           "KC": ("Sunday Passer", "QB"), "BAL": ("Sunday Back", "RB")}
    rows = []
    for club, (name, pos) in men.items():
        weeks = list(range(1, last_week + 1))
        weeks += [18] if club in saturday_clubs else []
        weeks += [19] if club in playoffs else []
        for wk in weeks:
            rows.append(("nfl", 2025, f"{wk:03d}", f"{club}-{wk:03d}", f"{club} Mate", club, "X", "WR", 1,
                         "fp_ppr", 8.0))
            if name == "Sunday Back" and wk > 15:
                continue
            rows.append(("nfl", 2025, f"{wk:03d}", f"{club}-{wk:03d}", name, club, "X", pos, 1, "fp_ppr", 15.0))
    conn.executemany(f"INSERT INTO player_game_logs ({COLS}) VALUES ({','.join('?' * 11)})", rows)
    return conn


def test_week_18_s_saturday_games_leave_the_marks_on():
    got = FL.per_game(_db(17, saturday_clubs=("CAR", "TB")), 2025)
    assert got["Sunday Back"].get("_missed") == 2, got["Sunday Back"]
    assert got["Saturday Back"].get("_missed") == 0 and got["Sunday Passer"].get("_missed") == 0


def test_before_week_18_a_man_who_has_missed_games_is_marked():
    got = FL.per_game(_db(17), 2025)
    assert got["Sunday Back"].get("_missed") == 2, got["Sunday Back"]


def test_once_every_club_has_played_week_18_nobody_is_marked():
    for playoffs in ((), ("KC",)):
        got = FL.per_game(_db(18, playoffs=playoffs), 2025)
        assert not any(w.get("_missed") for w in got.values()), (playoffs, got["Sunday Back"])


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
