"""The NBA's sit draw is replayed on its own graded games before the NBA draws anything (15 December 2026).

The NBA's sims gave 13.3 minutes a side to men who then sat and left its bench men who played 3.0 minutes short (the
record's ``unplayed`` and ``roles``, 14 December). College's sit draw fixed that leak there (engine/simcourtboard
SIT_LEAGUES). engine/sitdrawread replays the rule on the NBA's graded games with what each was played from: the kept
inputs (the board's priced minutes, every other man's own), each unpriced man's share of his club's games as
player_rates reads it that morning, and the box score's minutes; it prints the minutes to men who sat and the unpriced
men's miss now and under the draw, against a bar written before the first read. `python3 homecheck.py nbasits`.

Run directly: `python3 tests/test_the_nba_sit_draw_is_replayed_before_it_is_built.py`
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import sitdrawread as SD             # noqa: E402
from engine import simcourtboard as SB           # noqa: E402

DAY0 = dt.date(2026, 12, 1)


def _days(n):
    return [str(DAY0 + dt.timedelta(days=i)) for i in range(n)]


def _db(rows):
    """A history database holding ``rows`` of (player, team, day, minutes)."""
    path = Path(tempfile.mkdtemp()) / "history.db"
    conn = sqlite3.connect(str(path))
    conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT, "
                 "team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL, "
                 "PRIMARY KEY (sport, season, period, game_id, player, market))")
    conn.executemany("INSERT INTO player_game_logs VALUES ('nba', 2026, ?, ?, ?, ?, 'X', 'B', 1, 'min', ?)",
                     [(d, f"{t}-{d}", p, t, m) for p, t, d, m in rows])
    conn.commit()
    return conn


def _record(where, day, away, home, teams):
    p = Path(where) / "sim_record" / "nba" / f"{day}_{away}_{home}.json.gz"
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, "wt", encoding="utf-8") as fh:
        json.dump({"sim": {"date": day, "away": away, "home": home}, "inputs": {"teams": teams}, "graded": None}, fh)


def test_a_mans_share_is_player_rates_own():
    days = _days(12)
    club = {"BOS": set(days[:11])}
    played = {(SD._key("Deep Bench"), "BOS"): {days[10], days[8], days[6]}}        # newest first: games 0, 2 and 4
    got = SD.share("Deep Bench", "BOS", days[11], club, played)
    span = sorted((d for d in days[:11] if d >= days[6]), reverse=True)[:SB.PLAYS_GAMES]
    want = sum(0.85 ** i for i, d in enumerate(span) if d in {days[10], days[8], days[6]}) / sum(
        0.85 ** i for i in range(len(span)))
    assert abs(got - want) < 1e-12 and 0.4 < got < 0.8, (got, want)
    assert SD.share("Nobody", "BOS", days[11], club, played) == 1.0, "no game on file: nothing says he sits"
    # Only the mornings before the game count.
    assert SD.share("Deep Bench", "BOS", days[6], club, played) == 1.0


def test_one_side_shared_out_now_and_under_the_draw():
    team = {"players": {"Star": {"min": 36.0}, "Wing": {"min": 34.0}, "Sixth": {"min": 20.0}, "Ninth": {"min": 10.0},
                        "Twelfth": {"min": 10.0}},
            "proj": {"Star": {"min": 36.0, "pts": 28.5}, "Wing": {"min": 34.0}, "Sixth": {"_per_min": {"pts": 0.4}}}}
    box = {SD._key("Star"): 38.0, SD._key("Wing"): 34.0, SD._key("Sixth"): 28.0, SD._key("Ninth"): 20.0}
    shares = {"Sixth": 1.0, "Ninth": 0.5, "Twelfth": 0.25}
    got = SD.side(team, box, shares, total=120.0)
    # Room 120 - 70 = 50 over the unpriced men's 40 minutes: 1.25 each now.
    assert abs(got["sat_now"] - 12.5) < 1e-9, got                      # Twelfth: 10 x 1.25
    assert sorted(round(x, 4) for x in got["free_now"]) == [3.0, 7.5], got   # Sixth 28 - 25, Ninth 20 - 12.5
    # Under the draw: 20 + 5 + 2.5 = 27.5 shared to 50, k = 1.818...; Twelfth expected 2.5 x k, on a night 10 x k.
    k = 50.0 / 27.5
    assert abs(got["sat_draw"] - 2.5 * k) < 1e-9
    assert sorted(round(x, 4) for x in got["free_draw"]) == sorted([round(28 - 20 * k, 4), round(20 - 10 * k, 4)])
    assert got["priced"] == [2.0, 0.0] and got["sat_priced"] == 0.0
    assert sorted(got["bands"]) == [(0.25, False), (0.5, True), (1.0, True)]
    assert SD.side({"players": {"Star": {"min": 36.0}}, "proj": {"Star": {"min": 36.0}}}, box, {}) is None


def test_the_read_over_the_kept_games_and_the_box_scores():
    days = _days(16)
    rows = []
    for d in days[:15]:
        for p, m in (("Star", 36), ("Wing", 34), ("Big", 32), ("Guard", 30), ("Forward", 28), ("Sixth", 26),
                     ("Seventh", 22), ("Eighth", 20)):
            rows.append((p, "BOS", d, m))
        rows += [("Other Star", "NYK", d, 48), ("Other Two", "NYK", d, 48), ("Other Three", "NYK", d, 48),
                 ("Other Four", "NYK", d, 48), ("Other Five", "NYK", d, 48)]
    for i, d in enumerate(days[:14]):
        if i % 5 == 0:
            rows.append(("Deep", "BOS", d, 8))                  # plays one night in five
    conn = _db(rows)
    where = tempfile.mkdtemp()
    priced = {"Star": 36.0, "Wing": 34.0, "Big": 32.0, "Guard": 30.0, "Forward": 28.0}
    bos = {"players": {**{n: {"min": m} for n, m in priced.items()}, "Sixth": {"min": 26.0}, "Seventh": {"min": 22.0},
                       "Eighth": {"min": 20.0}, "Deep": {"min": 8.0}},
           "proj": {n: {"min": m} for n, m in priced.items()}}
    nyk = {"players": {n: {"min": 48.0} for n in ("Other Star", "Other Two", "Other Three", "Other Four", "Other Five")},
           "proj": {}}
    _record(where, days[14], "NYK", "BOS", {"BOS": bos, "NYK": nyk})          # the game of the 15th: Deep sat
    _record(where, str(DAY0 + dt.timedelta(days=30)), "NYK", "BOS", {"BOS": bos})   # no box score yet
    res = SD.read(conn, where)
    assert res["games"] == 1 and res["sides"] == 2 and res["no_box"] == 1, res
    # BOS: room 240 - 160 = 80 over 26 + 22 + 20 + 8 = 76 now, so Deep (who sat) had 8 x 80/76.
    assert abs(res["sat_now"] - 8 * 80 / 76) < 1e-6, res
    assert res["sat_draw"] < res["sat_now"] / 2, "a man who plays one night in five is given a fifth or less"
    lines = SD.report(conn, where)
    text = "\n".join(lines)
    assert "1 graded games read, 2 sides" in text and "1 with no box score yet" in text, text
    assert "minutes a side the share-out gave men who then sat: now" in text and "under the draw" in text
    assert "FOR the draw" in text or "AGAINST the draw" in text
    # An overtime side is left out (the engine's 240 are regulation): thirty more minutes on the box come to 258.
    conn.execute("INSERT INTO player_game_logs VALUES ('nba', 2026, ?, 'ot', 'Extra', 'BOS', 'X', 'B', 1, 'min', 30)",
                 (days[14],))
    conn.commit()
    res = SD.read(conn, where)
    assert res["overtime"] == 1 and res["sides"] == 1 and res["games"] == 1, res


def test_the_bar_as_written():
    v = SD.verdict
    base = {"sides": 10, "sat_now": 100.0, "free_now": [3.0] * 5, "free_draw": [0.5] * 5}
    assert v(dict(base, sat_draw=40.0)).startswith("FOR the draw")
    assert "do not fall by a third" in v(dict(base, sat_draw=80.0))
    assert "no nearer nought" in v(dict(base, sat_draw=40.0, free_draw=[3.5] * 5))
    assert "passes nought further" in v(dict(base, sat_draw=40.0, free_draw=[-4.0] * 5))
    assert v({"sides": 0}) == "no graded game to read"
    assert SD.SAT_CUT == 1.0 / 3.0


def test_the_read_is_wired_and_named():
    import homecheck
    assert "nbasits" in homecheck.CHECKS and homecheck.CHECKS["nbasits"][2] is False
    conn = _db([])
    got = homecheck.nbasits(conn, tempfile.mkdtemp())
    assert got[0].startswith("NBA SITS") and "0 graded games read" in got[1], got
    assert "homecheck.py nbasits" in (ROOT / "docs" / "WHEN_YOU_ARE_HOME.md").read_text(encoding="utf-8")
    src = (ROOT / "engine" / "sitdrawread.py").read_text(encoding="utf-8")
    assert "INSERT" not in src and "UPDATE" not in src and ".write" not in src, "read-only"


if __name__ == "__main__":
    import inspect
    fails = ran = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                import traceback
                traceback.print_exc()
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
