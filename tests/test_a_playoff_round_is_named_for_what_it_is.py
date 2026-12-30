"""A playoff game stands under its own round, however far the bracket has got.

    python3 tests/test_a_playoff_round_is_named_for_what_it_is.py

The standings page named its rounds back from the end of the league's list, right only once the last game was in. On
30 December 2026 the live college football page had 28 bowls under "Semifinals" and two of them, filed twice, under
"National Championship"; the NFL's first wild card games (16 January 2027) would have stood under "Super Bowl", the NBA's
first round under "NBA Finals", and hockey's page said "No postseason defined for nhl.". The round is the NFL's week, a
college night when both teams are in the playoff, and a series' place counted from the first round.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import standings_build                                            # noqa: E402
from engine import cfprace, db, ncaarace, playoffs                # noqa: E402


def _games(sport, rows, season=2026):
    c = db.connect(":memory:")
    c.executemany("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score, extra) "
                  "VALUES (?,?,?,?,?,?,?,?,?)",
                  [(sport, season, r[0], r[5] if len(r) > 5 else f"g{i}", r[1], r[2], r[3], r[4],
                    json.dumps(r[6]) if len(r) > 6 else None) for i, r in enumerate(rows)])
    c.commit()
    return c


def _said(b):
    return [(r["name"], sorted("-".join(m["teams"]) for m in r["matchups"])) for r in b["rounds"]]


WEEKS = [[("019", "CIN", "KC", 27, 35), ("019", "CAR", "MIN", 20, 23)],
         [("020", "BUF", "KC", 30, 20), ("020", "SF", "MIN", 17, 13), ("020", "JAX", "DEN", 10, 24)],
         [("021", "BUF", "DEN", 14, 21), ("021", "SF", "CHI", 3, 6)],
         [("022", "DEN", "CHI", 20, 27)]]


def test_the_nfls_rounds_after_each_weekend():
    names = ["Wild Card", "Divisional", "Conference Championship", "Super Bowl"]
    for n in range(1, 5):
        c = _games("nfl", [("018", "CIN", "CLE", 20, 10)] + [g for w in WEEKS[:n] for g in w])
        got = _said(playoffs.bracket(c, "nfl", 2026, "2027-02-15"))
        assert [name for name, _m in got] == names[:n], (n, got)
        assert got[0][1] == ["CAR-MIN", "CIN-KC"], got
    assert got[1][1] == ["BUF-KC", "DEN-JAX", "MIN-SF"], got


# The bowls as the live page's file held them on 30 December 2026: a game filed under two ids, and one under two codes.
BOWLS = [("2026-12-15", "UNT", "BUF", 31, 20, "401"), ("2026-12-15", "UNT", "BUFF", 31, 20, "BUFF@UNT"),
         ("2026-12-15", "TLSA", "KENN", 24, 10, "402"), ("2026-12-16", "TLSA", "KENN", 24, 10, "KENN@TLSA"),
         ("2026-12-18", "ALA", "CIN", 40, 20), ("2026-12-18", "BYU", "IU", 31, 21),
         ("2026-12-19", "TEX", "BOIS", 44, 18), ("2026-12-19", "MIA", "TTU", 35, 33), ("2026-12-19", "TENN", "IOWA", 24, 25)]
QUARTERS = [("2026-12-30", "UTAH", "MIA", 28, 21), ("2027-01-01", "UGA", "BYU", 35, 10), ("2027-01-01", "OSU", "LSU", 20, 17)]
TWELVE = ["WAKE", "ND", "UTAH", "UGA", "TEX", "TENN", "MIA", "BYU", "IU", "TTU", "IOWA", "BOIS"]


def test_a_bowl_is_a_bowl_and_a_playoff_game_is_its_round():
    field = {"teams": TWELVE, "nights": cfprace.PLAYOFF_NIGHTS}
    now = _said(playoffs.bracket(_games("cfb", BOWLS), "cfb", 2026, "2026-12-30", field))
    assert now == [("First Round", ["BOIS-TEX", "BYU-IU", "IOWA-TENN", "MIA-TTU"]),
                   ("Bowl games", ["ALA-CIN", "BUF-UNT", "KENN-TLSA"])] \
        or now == [("First Round", ["BOIS-TEX", "BYU-IU", "IOWA-TENN", "MIA-TTU"]),
                   ("Bowl games", ["ALA-CIN", "BUFF-UNT", "KENN-TLSA"])], now
    b = playoffs.bracket(_games("cfb", BOWLS + QUARTERS), "cfb", 2026, "2027-01-02", field)
    got = dict(_said(b))
    assert list(got) == ["First Round", "Quarterfinals", "Bowl games"], got
    assert got["Quarterfinals"] == ["BYU-UGA", "MIA-UTAH"] and "LSU-OSU" in got["Bowl games"], got
    assert all(m["games"] == 1 for r in b["rounds"] for m in r["matchups"]), "one bowl is one game, however it is filed"
    late = _said(playoffs.bracket(_games("cfb", BOWLS + QUARTERS + [("2027-01-14", "UTAH", "UGA", 20, 27),
                                                                    ("2027-01-26", "UGA", "TEX", 20, 27)]),
                                  "cfb", 2026, "2027-01-26", field))
    assert [n for n, _m in late] == ["First Round", "Quarterfinals", "Semifinals", "National Championship", "Bowl games"], late
    assert [n for n, _m in _said(playoffs.bracket(_games("cfb", BOWLS), "cfb", 2026, "2026-12-30"))] == ["Postseason games"], \
        "with nobody's field to go by, no round is claimed"


def test_the_tournaments_nights():
    field = {"teams": ["DUKE", "UNC", "GONZ", "SIU", "NCAT", "KU"], "nights": ncaarace.nights(2026)}
    c = _games("cbb", [("2027-03-12", "DUKE", "UNC", 80, 70), ("2027-03-16", "SIU", "NCAT", 70, 60),
                       ("2027-03-17", "OSU", "MSST", 70, 60), ("2027-03-18", "DUKE", "SIU", 90, 60),
                       ("2027-03-20", "DUKE", "GONZ", 80, 75), ("2027-04-05", "DUKE", "KU", 80, 75)])
    assert _said(playoffs.bracket(c, "cbb", 2026, "2027-04-06", field)) == [
        ("First Four", ["NCAT-SIU"]), ("First Round", ["DUKE-SIU"]), ("Second Round", ["DUKE-GONZ"]),
        ("National Championship", ["DUKE-KU"]), ("Other tournaments", ["MSST-OSU"])]


def test_a_series_counts_its_rounds_from_the_first():
    first = [("2027-04-13", "PHI", "ORL", 100, 90), ("2027-04-16", "ORL", "CHI", 100, 90),
             ("2027-04-17", "BOS", "ORL", 110, 100), ("2027-04-18", "MIL", "PHI", 105, 108)]
    assert _said(playoffs.bracket(_games("nba", first), "nba", 2026, "2027-04-19")) == [
        ("Play-In", ["CHI-ORL", "ORL-PHI"]), ("First Round", ["BOS-ORL", "MIL-PHI"])]
    more = first + [("2027-05-03", "BOS", "PHI", 100, 90)]
    assert [n for n, _m in _said(playoffs.bracket(_games("nba", more), "nba", 2026, "2027-05-04"))] == [
        "Play-In", "First Round", "Conference Semifinals"]


def test_the_wnbas_three_rounds_are_its_playoffs_only():
    """30 December 2026, live: the 2026 final bracket had eight rounds, "First Round" with seven pairs to "Round 8", for a
    league that plays three. Its season ran to 24 September, two weeks past the first playoff day kept for any year."""
    season = [("2026-09-17", "ATL", "CON"), ("2026-09-18", "NYL", "MIN"), ("2026-09-19", "GSV", "SEA"), ("2026-09-21", "ATL", "NYL"),
              ("2026-09-22", "GSV", "POR"), ("2026-09-24", "WAS", "CHI"), ("2026-09-24", "IND", "MIN")]
    series = [("2026-09-27", "ATL", "WAS", 2), ("2026-09-27", "GSV", "DAL", 3), ("2026-09-27", "LVA", "IND", 3), ("2026-09-27", "NYL", "MIN", 2),
              ("2026-10-04", "GSV", "LVA", 3), ("2026-10-04", "ATL", "NYL", 3), ("2026-10-17", "GSV", "ATL", 7)]
    played = [(d, h, a, 80, 70) for d, h, a in season]
    for first, h, a, n in series:
        played += [(f"{first[:8]}{int(first[8:]) + 2 * i:02d}", h, a, 80, 70) for i in range(n) if int(first[8:]) + 2 * i <= 31]
    got = _said(playoffs.bracket(_games("wnba", played), "wnba", 2026, "2026-12-30"))
    assert got == [("First Round", ["ATL-WAS", "DAL-GSV", "IND-LVA", "MIN-NYL"]), ("Semifinals", ["ATL-NYL", "GSV-LVA"]),
                   ("WNBA Finals", ["ATL-GSV"])], got


def test_a_one_game_round_shows_its_final_score_and_a_series_its_games():
    """Every NFL playoff game and every bowl on the page read "1" and "0" (seen on the live college page, 30 December 2026)."""
    at = lambda b, name: next(r for r in b["rounds"] if r["name"] == name)["matchups"]                       # noqa: E731
    nfl = playoffs.bracket(_games("nfl", WEEKS[0]), "nfl", 2026, "2027-01-19")
    assert [(m["teams"], m["points"], m["score"]) for m in at(nfl, "Wild Card")] == [
        (["CAR", "MIN"], [20, 23], [0, 1]), (["CIN", "KC"], [27, 35], [0, 1])]
    bowls = playoffs.bracket(_games("cfb", BOWLS), "cfb", 2026, "2026-12-30", {"teams": TWELVE, "nights": cfprace.PLAYOFF_NIGHTS})
    assert next(m for m in at(bowls, "Bowl games") if m["teams"] == ["ALA", "CIN"])["points"] == [40, 20]
    spring = playoffs.bracket(_games("nba", [("2027-04-13", "PHI", "ORL", 100, 90), ("2027-04-17", "BOS", "MIA", 110, 100),
                                             ("2027-04-19", "BOS", "MIA", 90, 100)]), "nba", 2026, "2027-04-20")
    assert at(spring, "Play-In")[0]["points"] == [90, 100] and "points" not in at(spring, "First Round")[0]
    assert at(spring, "First Round")[0]["score"] == [1, 1]
    js = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
    if not shutil.which("node"):
        return
    src = js[js.index("function brkSub("):js.index("function seedsHTML(")]
    out = subprocess.run(["node", "-"], input="const escapeHtml = String;\n" + src + f"""
      const words = (b) => bracketHTML(b).replace(/<[^>]+>/g, " ").replace(/\\s+/g, " ").trim();
      const [nfl, nba] = {json.dumps([nfl, spring])};
      console.log(JSON.stringify([words(nfl), brkSub(nfl), brkSub(nba), brkSub(nba, true), words(nba)]));""",
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    got = json.loads(out.stdout)
    assert got[0] == "Wild Card CAR 20 MIN 23 CIN 27 KC 35", got[0]
    assert got[1] == "every game here was played, with its final score."
    assert "games won, so an unfinished series" in got[2] and got[3].endswith("Series scores are games won."), got[2:4]
    assert got[4].endswith("First Round BOS 1 MIA 1"), got[4]
    assert js.count("${brkSub(b") == 2, "the season under way and the finished one"


def test_hockeys_are_the_games_the_league_calls_playoff_games():
    season = [("2027-04-10", "TOR", "OTT", 3, 2, "a", {"type": 2})]
    b = playoffs.bracket(_games("nhl", season), "nhl", 2026, "2027-04-11")
    assert not b["started"] and b["note"].startswith("No playoff game is on file yet."), b["note"]
    got = _said(playoffs.bracket(_games("nhl", season + [("2027-04-12", "TOR", "OTT", 3, 2, "b", {"type": 3}),
                                                        ("2027-04-14", "TOR", "OTT", 1, 2, "c", {"type": 3})]),
                                 "nhl", 2026, "2027-04-15"))
    assert got == [("First Round", ["OTT-TOR"])], got


def test_the_build_reads_the_field_off_the_race_pages_file():
    d = Path(tempfile.mkdtemp())
    assert standings_build._field("cfb", 2026, d) is None and standings_build._field("nfl", 2026, d) is None
    race = {"season": 2026, "bracket": {"set": True, "seeds": [{"seed": 1, "team": "WAKE"}], "nights": {"final": ["2027-01-25"]}}}
    (d / "cfp_race.json").write_text(json.dumps(race))
    assert standings_build._field("cfb", 2026, d) == {"teams": ["WAKE"], "nights": {"final": ["2027-01-25"]}}
    assert standings_build._field("cfb", 2027, d) is None, "last season's field is not this one's"
    (d / "cfp_race.json").write_text(json.dumps({**race, "bracket": None}))
    assert standings_build._field("cfb", 2026, d) is None, "before the twelve are picked"
    (d / "ncaa_race.json").write_text(json.dumps({"season": 2026, "nights": {"r64": ["2027-03-18"]},
                                                  "bracket": {"set": True, "seeds": {"DUKE": [1, "East"]}}}))
    assert standings_build._field("cbb", 2026, d) == {"teams": ["DUKE"], "nights": {"r64": ["2027-03-18"]}}


if __name__ == "__main__":
    n = 0
    for _name, _fn in sorted(globals().items()):
        if _name.startswith("test_") and callable(_fn):
            _fn()
            print("  ok  " + _name)
            n += 1
    print(f"\n{n} tests passed.")
