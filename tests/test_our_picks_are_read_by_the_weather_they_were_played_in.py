"""Our NFL picks and parlay legs, read by the weather each game was played in (engine/wetpicks, homecheck wetpicks).

The owner, 15 December 2026: "We have had a lot of games recently where we recommend passing yards or something
when it's a super rainy game". The guard built the same night looks forward at the forecast; this read looks back:
each graded report pick and parlay leg put in the weather its game was PLAYED in (the schedule's roof, wind and
temperature and the game book's kickoff sky off the cached play-by-play), and the tickets that carried a passing or
receiving over through the rain.
"""
import csv
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import parlayledger as PL  # noqa: E402
from engine import wetpicks as WP  # noqa: E402

SKIES = {
    "2026_14_NYG_SEA": "Rain Temp: 45° F, Humidity: 90%, Wind: NW 17 mph",    # rain with wind: harsh
    "2026_14_KC_DEN": "Sunny Temp: 50° F, Humidity: 30%, Wind: S 6 mph",      # fair
    "2026_14_BUF_NE": "Light Rain Temp: 50° F, Humidity: 95%, Wind: N 8 mph",  # rain, mild
    "2026_13_GB_CHI": "Snow Temp: 28° F, Humidity: 80%, Wind: W 10 mph",      # snow
    "2026_14_DET_MIN": "N/A (Indoors)",                                        # dome
    "2026_14_LA_ARI": "N/A (Indoors)",                                         # closed roof
}
GAMES = [  # season, week, home, away, roof, temp, wind, day
    (2026, 14, "SEA", "NYG", "outdoors", 45, 17, "2026-12-13"),
    (2026, 14, "DEN", "KC", "outdoors", 50, 6, "2026-12-13"),
    (2026, 14, "NE", "BUF", "outdoors", 50, 8, "2026-12-13"),
    (2026, 13, "CHI", "GB", "outdoors", 28, 10, "2026-12-06"),
    (2026, 14, "MIN", "DET", "dome", None, None, "2026-12-13"),
    (2026, 14, "ARI", "LA", "closed", None, None, "2026-12-14"),
    (2026, 14, "PIT", "BAL", "outdoors", 40, 9, "2026-12-14"),     # no sky on file: unknown
]


def _history():
    h = sqlite3.connect(":memory:")
    h.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT, "
              "home_score REAL, away_score REAL, spread REAL, total REAL, roof TEXT, surface TEXT, temp REAL, "
              "wind REAL, extra TEXT, date TEXT)")
    h.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT, "
              "team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL)")
    for s, w, home, away, roof, temp, wind, day in GAMES:
        h.execute("INSERT INTO games (sport, season, period, game_id, home, away, roof, temp, wind, date) "
                  "VALUES ('nfl',?,?,?,?,?,?,?,?,?)", (s, f"{w:03d}", f"{away}@{home}", home, away, roof, temp,
                                                       wind, day))
    # A pick journaled without its club finds it on the player's own box-score row.
    h.execute("INSERT INTO player_game_logs VALUES ('nfl',2026,'014','BUF@NE','Pat Nobody','NE','BUF','QB',1,"
              "'pass_yds',180)")
    return h


def _journal():
    j = sqlite3.connect(":memory:")
    j.row_factory = sqlite3.Row
    j.execute("CREATE TABLE bets (id INTEGER PRIMARY KEY, sport TEXT, date TEXT, game_day TEXT, team TEXT, "
              "player TEXT, market TEXT, side TEXT, line REAL, status TEXT, hit_prob REAL, pnl_units REAL, "
              "category TEXT)")
    picks = [  # week, team, player, market, side, status, said
        (14, "SEA", "Sea Thrower", "pass_yds", "OVER", "lost", 0.62),
        (14, "NYG", "Nyg Catcher", "rec_yds", "OVER", "lost", 0.60),
        (14, "NYG", "Nyg Runner", "rush_yds", "OVER", "won", 0.58),
        (14, "DEN", "Den Thrower", "pass_yds", "OVER", "won", 0.61),
        (14, "KC", "Kc Catcher", "receptions", "UNDER", "won", 0.57),
        (14, None, "Pat Nobody", "pass_yds", "OVER", "lost", 0.60),       # club off his box-score row: mild rain
        (13, "GB", "Gb Thrower", "pass_yds", "OVER", "lost", 0.59),       # snow
        (14, "LAR", "La Thrower", "pass_yds", "OVER", "won", 0.63),       # the board's spelling of the Rams: roof
        (14, "BAL", "Bal Thrower", "pass_yds", "OVER", "won", 0.60),      # no sky on file: unknown
        (14, "XXX", "Who Knows", "pass_yds", "OVER", "won", 0.60),        # no game found
        (14, "SEA", "Sea Kicker", "kicking_pts", "OVER", "void", 0.55),   # not graded: left out
    ]
    for wk, team, player, market, side, status, said in picks:
        j.execute("INSERT INTO bets (sport, date, game_day, team, player, market, side, line, status, hit_prob, "
                  "pnl_units, category) VALUES ('nfl',?,?,?,?,?,?,1.5,?,?,?,'report')",
                  (f"2026-W{wk:02d}", "2026-12-13", team, player, market, side, status, said,
                   0.9 if status == "won" else -1.0))
    PL.ensure_schema(j)

    def ticket(source, key, status, pnl, legs, at_start=1):
        cur = j.execute("INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, source, status, "
                        "pnl_units, notional_units, at_start) VALUES ('t','nfl','2026-W14',?,'sgp',?,?,?,?,1.0,?)",
                        (key, len(legs), source, status, pnl, at_start))
        for i, (player, team, market, side, st, p) in enumerate(legs):
            j.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, status, "
                      "p_final) VALUES (?,?,?,?,?,?,1.5,?,?)", (cur.lastrowid, i, player, team, market, side, st, p))
    ticket("game_three", "a", "lost", -1.0, [("Sea Thrower", "SEA", "pass_yds", "OVER", "lost", 0.64),
                                             ("Sea Runner", "SEA", "rush_att", "OVER", "won", 0.66)])
    ticket("game_two", "b", "won", 2.5, [("Den Thrower", "DEN", "pass_yds", "OVER", "won", 0.65),
                                         ("Kc Catcher", "KC", "receptions", "UNDER", "won", 0.62)])
    ticket("sgpx_props", "c", "lost", -1.0, [("Nyg Catcher", "NYG", "rec_yds", "OVER", "lost", 0.63),
                                             ("Den Thrower", "DEN", "pass_yds", "OVER", "won", 0.65)])
    # A version the report replaced before kickoff is not on the record: left out.
    ticket("game_three", "d", "lost", -1.0, [("Sea Thrower", "SEA", "pass_yds", "OVER", "lost", 0.64)], at_start=0)
    j.commit()
    return j


def _cache(tmp: str) -> str:
    with open(os.path.join(tmp, "pbp_2026.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["play_id", "game_id", "home_team", "weather"])
        for gid, sky in SKIES.items():
            w.writerow(["1", gid, gid.split("_")[-1], ""])          # a game's first row can carry no sky
            w.writerow(["2", gid, gid.split("_")[-1], sky])
    return tmp


def _cell(res, src, kind, cls):
    c = res["grid"][src][kind][cls]
    return c["w"], c["l"]


def test_each_game_is_classed_by_the_weather_it_was_played_in():
    assert WP.played("dome", None, None, "") == "roof" and WP.played("closed", 50, 3, "Rain") == "roof"
    assert WP.played("outdoors", 45, 6, "") == "unknown", "no sky on file: whether it rained cannot be said"
    sky = "Rain Temp: 58° F, Humidity: 84%, Wind: East 11 mph"
    assert WP.played("outdoors", 58, 11, sky) == "rain"
    assert WP.played("outdoors", 58, 16, sky) == "harsh rain", "rain with 15 mph or more is the guard's"
    assert WP.played("outdoors", 38, 5, sky) == "harsh rain", "and cold rain is"
    assert WP.played("outdoors", None, None, "Light Rain Temp: 39° F, Wind: N 5 mph") == "harsh rain", \
        "the sky's temperature fills the schedule's blank"
    assert WP.played("outdoors", 30, 10, "Snow Temp: 30° F") == "snow"
    assert WP.played("outdoors", 50, 5, "Cloudy, chance of rain later") == "fair", "a chance of rain is no rain"
    assert WP.played("outdoors", None, None, "Clear Temp: 30° F, Wind: NW 18 mph") == "windy"
    assert WP.kind_of("pass_yds", "OVER") == "pass/catch over" and WP.kind_of("receptions", "Under") == \
        "pass/catch under" and WP.kind_of("rush_yds", "OVER") == "other"


def test_the_skies_come_off_the_cached_play_by_play_and_else_the_fits_cache():
    with tempfile.TemporaryDirectory() as tmp:
        _cache(tmp)
        with open(os.path.join(tmp, "nfl_game_skies.csv"), "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["game_id", "weather"])
            w.writerow(["2025_10_NYJ_BUF", "Snow Temp: 25° F"])
        got, notes = WP.skies([2025, 2026, 2024], tmp)
        assert got["2026_14_NYG_SEA"] == SKIES["2026_14_NYG_SEA"], "each game's first sky, not its first row"
        assert got["2025_10_NYJ_BUF"] == "Snow Temp: 25° F", "a season with no play-by-play reads the fit's skies"
        assert any("2025" in n and "weather fit" in n for n in notes)
        assert any("2024" in n and "unknown" in n for n in notes), "a season neither holds is said"


def test_report_picks_and_legs_are_scored_in_their_games_weather():
    with tempfile.TemporaryDirectory() as tmp:
        res = WP.read(_journal(), _history(), _cache(tmp))
    over, under, other = WP.KINDS
    assert _cell(res, "report picks", over, "harsh rain") == (0, 2)
    assert _cell(res, "report picks", over, "rain") == (0, 1), "Pat Nobody's club came off his box-score row"
    assert _cell(res, "report picks", over, "snow") == (0, 1)
    assert _cell(res, "report picks", over, "fair") == (1, 0)
    assert _cell(res, "report picks", over, "roof") == (1, 0), "the board's LAR is the schedule's LA"
    assert _cell(res, "report picks", over, "unknown") == (1, 0)
    assert _cell(res, "report picks", under, "fair") == (1, 0)
    assert _cell(res, "report picks", other, "harsh rain") == (1, 0)
    assert res["lost"] == {"report picks": 1, "parlay legs": 0}, "the void pick is left out, XXX is no game"
    assert res["n"] == {"report picks": 10, "tickets": 3, "parlay legs": 6}, "the replaced version is not counted"
    assert _cell(res, "parlay legs", over, "harsh rain") == (0, 2)
    assert _cell(res, "parlay legs", over, "fair") == (2, 0)
    assert _cell(res, "parlay legs", under, "fair") == (1, 0)
    assert _cell(res, "parlay legs", other, "harsh rain") == (1, 0)
    said = res["grid"]["report picks"][over]["harsh rain"]
    assert abs(said["said"] / said["said_n"] - 0.61) < 1e-9
    assert res["tickets"]["game parlays"] == {"wet over": [0, 1, -1.0], "rest": [1, 0, 2.5]}
    assert res["tickets"]["SGPX"] == {"wet over": [0, 1, -1.0], "rest": [0, 0, 0.0]}
    assert res["unknown_games"] == 1
    s = WP.summary(res)
    assert (s["harsh"]["w"], s["harsh"]["l"]) == (0, 5) and (s["wet"]["w"], s["wet"]["l"]) == (0, 6)
    assert (s["dry"]["w"], s["dry"]["l"]) == (4, 0)


def test_the_report_names_the_wet_games_and_reads_them():
    with tempfile.TemporaryDirectory() as tmp:
        lines = WP.report(_journal(), _history(), _cache(tmp))
    text = "\n".join(lines)
    assert "10 graded report picks and 6 graded legs on 3 tickets" in text
    assert "2026-12-13 NYG @ SEA — harsh rain (17 mph, 45°F): passing/receiving overs 0-4" in text, text
    assert "2026-12-06 GB @ CHI — snow" in text and "2026-12-13 BUF @ NE — rain" in text
    assert "game parlays: with a passing or receiving over in a wet game 0-1 (-1.0u); the rest 1-0 (+2.5u)" in text
    assert "reading: In rain or snow our passing and receiving overs went 0-6 (0%" in text
    assert f"Fewer than {WP.MIN_N} wet ones, too few to judge" in text


def _res(wet_w, wet_l, said, dry_w, dry_l):
    res = {"grid": {src: {k: {c: WP._cell() for c in WP.CLASSES} for k in WP.KINDS}
                    for src in ("report picks", "parlay legs")}}
    for c, w, l in (("rain", wet_w, wet_l), ("fair", dry_w, dry_l)):
        cell = res["grid"]["report picks"]["pass/catch over"][c]
        cell.update(w=w, l=l, said=said * (w + l), said_n=w + l)
    return res


def test_the_reading_judges_only_on_enough_wet_overs():
    assert "nothing yet to read" in WP.reading(_res(0, 0, 0.6, 10, 5))
    assert "too few to judge" in WP.reading(_res(5, 9, 0.62, 30, 20))
    short = WP.reading(_res(9, 16, 0.62, 30, 20))
    assert "9-16 (36% against 62% said)" in short and "The rain cost them more than we said" in short
    held = WP.reading(_res(15, 10, 0.62, 30, 20))
    assert "They held near what we said in the rain" in held


def test_the_owner_has_the_read():
    hc = (ROOT / "homecheck.py").read_text()
    assert '"wetpicks": (wetpicks,' in hc and "def wetpicks(" in hc
    assert "python3 homecheck.py wetpicks" in (ROOT / "docs" / "WHEN_YOU_ARE_HOME.md").read_text()
    run_next = (ROOT / "docs" / "RUN_NEXT.md").read_text()
    assert "## 01d" in run_next and "homecheck.py wetpicks" in run_next
    import homecheck
    with tempfile.TemporaryDirectory() as tmp:
        out = homecheck.wetpicks(_journal(), _history(), _cache(tmp))
    assert out[0].startswith("WET PICKS — ") and any(x.startswith("  reading: ") for x in out), out


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
