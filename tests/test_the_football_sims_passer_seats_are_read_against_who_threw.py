"""Who the football sims seated to throw, read against who threw (engine/simseatread, 15 December 2026).

College football's record read its passers' throws at about half the real ones (12.39 attempts a line simulated
against 23.61 real over 23 lines, the heartbeat's roles_by on 14 December). The engine plays a seated starter at his
side's own volume, so before anything in the sims moves, this read says where the gap lives, a side at a time, off the
kept inputs, the simulation's lines and the box score. These hold:

  * a real starter the sims seated to start reads "start", with his simulated and real attempts;
  * a real starter the sims seated as the second passer (the inputs' starter threw nothing) reads "second", the
    seated starter counts among those who threw no pass, and the reading names the seat;
  * a man who threw and was never seated reads "none";
  * the official rows win over the provisional box's, as the record reads them;
  * a college side's logged games before the sim's day read as the board's profile reads them (attempts, carries,
    who threw most), and the game itself and later ones never;
  * the NFL's games read the same way, off their weeks; the homecheck command prints both, read-only.

Run directly: `python3 tests/test_the_football_sims_passer_seats_are_read_against_who_threw.py`
"""
from __future__ import annotations

import gzip
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck as HC                 # noqa: E402
from engine import simseatread as SS   # noqa: E402


def _db():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT,"
              " home_score INTEGER, away_score INTEGER, date TEXT)")
    c.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT,"
              " team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL)")
    return c


def _q(mid):
    return {"p10": max(0.0, mid - 8), "p50": mid, "p90": mid + 8, "mean": mid}


def _doc(where, day, away, home, players, teams, proj=None, league="cfb"):
    d = Path(where) / "sim_record" / league
    d.mkdir(parents=True, exist_ok=True)
    doc = {"sim": {"date": day, "away": away, "home": home, "players": players},
           "inputs": {"away": away, "home": home, "teams": teams, "proj": proj or {}}, "graded": None}
    with gzip.open(d / f"{day}_{away}_{home}.json.gz", "wt", encoding="utf-8") as fh:
        json.dump(doc, fh)


def _college(where, c):
    """One college game: the visitors' starter seated right; the hosts' inputs seated a man who did not play, their
    real starter seated as the second passer, and a third man who threw never seated."""
    players = [{"name": "Away Starter", "side": 0, "pos": "QB", "lines": {"pass_att": _q(29.0)}},
               {"name": "AWY backup QB", "side": 0, "pos": "QB", "lines": {"pass_att": _q(2.5)}},
               {"name": "Hurt Starter", "side": 1, "pos": "QB", "lines": {"pass_att": _q(31.0)}},
               {"name": "Real Starter", "side": 1, "pos": "QB", "lines": {"pass_att": _q(2.0)}}]
    teams = {"AWY": {"qb": "Away Starter", "qb2": None, "pass_att": 30.0, "rush_att": 36.0, "tempo": 0.97},
             "HOM": {"qb": "Hurt Starter", "qb2": "Real Starter", "pass_att": 32.0, "rush_att": 33.0, "tempo": 1.01}}
    proj = {"HOM": {"Hurt Starter": {"pass_yds": 241.5}}}
    _doc(where, "2026-12-06", "AWY", "HOM", players, teams, proj)
    c.execute("INSERT INTO games VALUES ('cfb', 2026, '2026-12-06', '401', 'HOM', 'AWY', 31, 20, '2026-12-06')")
    rows = [("Away Starter", "AWY", "HOM", 27.0, "401"), ("Real Starter", "HOM", "AWY", 33.0, "401"),
            ("Trick Thrower", "HOM", "AWY", 1.0, "401"),
            # a provisional row the official ones replace
            ("Real Starter", "HOM", "AWY", 12.0, "401-box")]
    c.executemany("INSERT INTO player_game_logs VALUES ('cfb', 2026, '2026-12-07', ?, ?, ?, ?, 'QB', 0, 'pass_att', ?)",
                  [(g, p, t, o, v) for p, t, o, v, g in rows])
    # the hosts' two games before: the real starter threw the first, the hurt one the second
    before = [("2026-11-22", "g1", "Real Starter", "QB", "pass_att", 28.0), ("2026-11-22", "g1", "Home Back", "RB",
              "rush_att", 20.0), ("2026-11-29", "g2", "Hurt Starter", "QB", "pass_att", 25.0),
              ("2026-11-29", "g2", "Home Back", "RB", "carries", 18.0),
              # a second feed's spelling of the same passer, filed under the same day
              ("2026-11-29", "g2x", "R. Starter", "QB", "pass_att", 3.0)]
    c.executemany("INSERT INTO player_game_logs VALUES ('cfb', 2026, ?, ?, ?, 'HOM', 'OPP', ?, 1, ?, ?)", before)


def test_each_man_who_threw_reads_with_the_seat_the_sims_gave_him():
    with tempfile.TemporaryDirectory() as d:
        c = _db()
        _college(d, c)
        res = SS.read(c, d, "cfb")
        assert res["games"] == 1 and len(res["sides"]) == 2, res
        away, home = res["sides"]
        assert away["team"] == "AWY" and away["real_starter_seat"] == "start"
        assert away["throwers"] == [{"name": "Away Starter", "real": 27.0, "seat": "start", "sim": 29.0}]
        assert away["start_sim"] == 29.0 and away["start_real"] == 27.0
        assert home["real_starter_seat"] == "second", home
        assert home["throwers"][0] == {"name": "Real Starter", "real": 33.0, "seat": "second", "sim": 2.0}, home
        assert home["throwers"][1]["seat"] == "none" and home["throwers"][1]["sim"] is None
        assert home["start_real"] == 0.0 and home["proj_yds"] == 241.5 and home["proj_att"] is None
        assert home["team_real"] == 34.0 and home["team_sim"] == 33.0 and home["pa"] == 32.0
        assert home["logs"] == [("11-22", 28.0, 20.0, [("Real Starter", 28.0)]),
                                ("11-29", 28.0, 18.0, [("Hurt Starter", 25.0), ("R. Starter", 3.0)])], home["logs"]
        assert away["logs"] == [], "the visitors' only logged game is the one simulated"


def test_the_sums_and_the_reading_name_the_seat():
    with tempfile.TemporaryDirectory() as d:
        c = _db()
        _college(d, c)
        res = SS.read(c, d, "cfb")
        s = SS.summary(res)
        assert s["real_start"] == {"start": 1, "second": 1, "other": 0, "none": 0}, s
        assert s["starters_sat"] == 1 and s["priced"] == 1
        assert s["seats"]["second"] == {"n": 1, "sim": 2.0, "real": 33.0}, s["seats"]
        assert "the seat: 1 of 2 sides' real starters were not seated to start" in SS.reading(res), SS.reading(res)
        lines = SS.report(c, d, "cfb")
        text = "\n".join(lines)
        assert "1 graded games read, 2 sides" in text, text
        assert "threw: Real Starter 33 (seat second, sims 2.0)" in text, text
        assert "logs before: 11-22 28/20 Real Starter 28; 11-29 28/18 Hurt Starter 25, R. Starter 3" in text, text
        assert "the logged games before each sim (as the board's profile reads them): 28.0 attempts a game, 0 " \
               "game(s) with no passing line" in text, text


def test_the_nfl_reads_off_its_weeks_and_homecheck_prints_both():
    with tempfile.TemporaryDirectory() as d:
        c = _db()
        _college(d, c)
        players = [{"name": "Nfl Passer", "side": 1, "pos": "QB", "lines": {"pass_att": _q(34.0)}}]
        teams = {"NAW": {"qb": "Away Nfl", "pass_att": 33.0}, "NHO": {"qb": "Nfl Passer", "pass_att": 35.0}}
        _doc(d, "2026-12-14", "NAW", "NHO", players, teams, league="nfl")
        c.execute("INSERT INTO games VALUES ('nfl', 2026, '15', 'x', 'NHO', 'NAW', 24, 17, '2026-12-14')")
        c.execute("INSERT INTO player_game_logs VALUES ('nfl', 2026, '015', 'g', 'Nfl Passer', 'NHO', 'NAW', 'QB', 1,"
                  " 'pass_att', 36.0)")
        res = SS.read(c, d, "nfl")
        assert res["games"] == 1, res
        assert [s["real_starter_seat"] for s in res["sides"]] == [None, "start"], res["sides"]
        # the visitors' box holds no passing line: their side says nothing of the box's volume
        assert SS.summary(res)["volume"]["box"] == 36.0, SS.summary(res)["volume"]
        out = HC.qbseats(c, d)
        text = "\n".join(out)
        assert out[0].startswith("QB SEATS") and " college football:" in out and " the NFL (the control):" in out
        assert "threw: Nfl Passer 36 (seat start, sims 34.0)" in text, text
        assert "qbseats" in HC.CHECKS


def test_a_folder_with_nothing_reads_as_nothing():
    with tempfile.TemporaryDirectory() as d:
        c = _db()
        assert SS.report(c, d, "cfb") == ["  0 graded games read, 0 sides (left out: 0 with no final yet, 0 with no "
                                          "passing line in the box yet)"]
        assert SS.reading({"sides": []}) == "no graded game to read"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
