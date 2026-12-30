"""Rankings & standings: "If the season ended today" names the clubs that would be in, in the places they would have.

29 December 2026: the list took each conference's first eight by record in every league. The NFL's page (live, 28
December) had Kansas City 4th in the AFC and Carolina 7th in the NFC, when a division winner is never below 4th, an
eighth club for a field of seven, and Cleveland where New England is on the league's tiebreakers. The playoff race page,
one tap away, had them right. The leagues' own fields now: division winners first where the league seeds them first,
the hockey divisions' places, one table for the WNBA, none for a college league. Where the race file (the same folder)
is this season's and fresh, its order is used, so the two pages cannot name different clubs. CONTROL: the code before
fails every test here."""
import datetime
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import standings as ST                                      # noqa: E402

#: The NFL on 28 December 2026: (wins, losses, ties, difference), by division.
NFL = {"AFC East": {"BUF": (13, 2, 0, 119), "NE": (8, 7, 0, -26), "NYJ": (6, 9, 0, 7), "MIA": (1, 14, 0, -164)},
       "AFC North": {"CIN": (10, 5, 0, 79), "PIT": (8, 6, 1, 10), "CLE": (8, 7, 0, -15), "BAL": (5, 9, 1, -53)},
       "AFC South": {"JAX": (11, 4, 0, 149), "HOU": (6, 9, 0, 32), "IND": (4, 11, 0, -87), "TEN": (3, 12, 0, -110)},
       "AFC West": {"DEN": (11, 4, 0, 34), "KC": (10, 5, 0, 111), "LV": (6, 9, 0, -20), "LAC": (5, 10, 0, -60)}}


def _table(sport, groups, season=2026, points=False):
    out = []
    for label, clubs in groups.items():
        conf, _, div = label.partition(" ")
        rows = [{"team": t, "conference": conf, "division": div, "wins": w, "losses": l, "ties": x, "diff": d,
                 "pct": (w + x / 2) / (w + l + x), "record": f"{w}-{l}" + (f"-{x}" if x or points else ""),
                 **({"points": 2 * w + x} if points else {})} for t, (w, l, x, d) in clubs.items()]
        rows.sort(key=lambda r: (-r["pct"], -r["diff"]))
        out.append({"conference": conf, "division": div, "label": label, "teams": rows})
    return {"sport": sport, "season": season, "groups": out}


def _seats(seeds):
    return {c["conference"]: [(t["seed"], t["team"], t["why"]) for t in c["seeds"]] for c in seeds}


def test_a_division_winner_is_never_below_a_wild_card():
    afc = _seats(ST.conference_seeds(_table("nfl", NFL)))["AFC"]
    assert [t for _n, t, _w in afc] == ["BUF", "JAX", "DEN", "CIN", "KC", "PIT", "CLE"], afc
    assert afc[3] == (4, "CIN", "AFC North leader") and afc[4] == (5, "KC", "Wild card"), "a better record, and still 5th"
    al = _seats(ST.conference_seeds(_table("mlb", {
        "AL East": {"NYY": (95, 67, 0, 90), "BOS": (94, 68, 0, 80), "TBR": (90, 72, 0, 10)},
        "AL Central": {"CLE": (86, 76, 0, 5), "DET": (85, 77, 0, 4)}, "AL West": {"SEA": (91, 71, 0, 50), "HOU": (89, 73, 0, 9)}})))["AL"]
    assert [t for _n, t, _w in al] == ["NYY", "SEA", "CLE", "BOS", "TBR", "HOU"], al


def test_the_nba_names_ten_the_nhl_its_divisions_places_and_a_college_nobody():
    east = _seats(ST.conference_seeds(_table("nba", {"East Atlantic": {f"A{i}": (30 - i, i, 0, 0) for i in range(6)},
                                                     "East Central": {f"C{i}": (29 - i, i + 1, 0, 0) for i in range(6)}})))["East"]
    assert len(east) == 10 and [w for _n, _t, w in east] == [""] * 6 + ["Play-in"] * 4, east
    west = _seats(ST.conference_seeds(_table("nhl", {
        "Western Central": {"MIN": (24, 9, 7, 9), "COL": (22, 10, 5, 8), "WPG": (20, 13, 7, 4), "DAL": (21, 12, 4, 5), "NSH": (8, 25, 5, -40)},
        "Western Pacific": {"VGK": (19, 12, 5, 9), "EDM": (18, 13, 5, 3), "LAK": (17, 14, 5, 1), "SEA": (12, 20, 5, -9)}}, points=True)))["Western"]
    assert west == [(1, "MIN", "Central 1"), (2, "COL", "Central 2"), (3, "WPG", "Central 3"), (1, "VGK", "Pacific 1"),
                    (2, "EDM", "Pacific 2"), (3, "LAK", "Pacific 3"), (1, "DAL", "Wild card 1"), (2, "SEA", "Wild card 2")], \
        f"by points: Winnipeg's 47 from 40 games are over Dallas's 46 from 37 {west}"
    w = _seats(ST.conference_seeds(_table("wnba", {"East ": {f"E{i}": (30 - i, 10 + i, 0, 0) for i in range(6)},
                                                   "West ": {f"W{i}": (20 - i, 20 + i, 0, 0) for i in range(6)}})))
    assert list(w) == ["League"] and [t for _n, t, _w in w["League"]] == ["E0", "E1", "E2", "E3", "E4", "E5", "W0", "W1"], w
    assert ST.conference_seeds(_table("cfb", {"SEC ": {"UGA": (11, 1, 0, 200)}})) == [], "its field comes off a ranking"


def _race(**kw):
    seat = lambda n, t, w: {"seed": n, "team": t, "record": "x", "why": w}             # noqa: E731
    return {"season": 2026, "date": "2026-12-28", "today": {"AFC": {"seeds": [
        seat(1, "BUF", "AFC East leader"), seat(2, "DEN", "AFC West leader"), seat(3, "JAX", "AFC South leader"),
        seat(4, "CIN", "AFC North leader"), seat(5, "KC", "Wild card"), seat(6, "PIT", "Wild card"), seat(7, "NE", "Wild card")],
        "hunt": []}}, **kw}


def test_the_race_pages_order_is_used_while_it_is_this_tables():
    table = _table("nfl", NFL)
    got = ST.conference_seeds(table, _race())
    assert [t["team"] for t in got[0]["seeds"]] == ["BUF", "DEN", "JAX", "CIN", "KC", "PIT", "NE"], got
    assert got[0]["seeds"][6]["record"] == "8-7", "the record is this table's, never the file's"
    own = [t["team"] for t in ST.conference_seeds(table)[0]["seeds"]]
    for bad in (_race(season=2025), _race(today={"AFC": {"seeds": []}}), _race(today={"seeds": [{"seed": 1, "team": "UGA"}]}),
                _race(today={"AFC": {"seeds": [{"seed": 1, "team": "OAK", "why": ""}]}}), {}, None):
        assert [t["team"] for t in ST.conference_seeds(table, bad)[0]["seeds"]] == own, bad


def test_the_build_reads_the_race_file_beside_it_and_not_an_old_one():
    import standings_build as SB
    with tempfile.TemporaryDirectory() as d:
        assert SB._race("nfl", Path(d), "2026-12-29") is None
        (Path(d) / "nfl_race.json").write_text(json.dumps(_race()))
        assert SB._race("nfl", Path(d), "2026-12-29")["season"] == 2026
        assert SB._race("nfl", Path(d), "2027-01-02") is None, "five days old: a week of games ago"
        (Path(d) / "nfl_race.json").write_text("[]")
        assert SB._race("nfl", Path(d), "2026-12-29") is None
    src = (ROOT / "standings_build.py").read_text(encoding="utf-8")
    assert "standings.conference_seeds(table, race)" in src and "blob = build(sport, season, today, out_dir)" in src


def test_once_the_last_game_is_in_the_places_are_set():
    """11 to 16 January 2027 (a scratch copy of the site at that moment): every NFL game played, the seeds settled, and the
    page said "If the season ended today ... A PROJECTION" until the first wild card game."""
    import standings_build as SB
    table = _table("nfl", NFL)
    table["projected_seeds"] = ST.conference_seeds(table, _race())
    assert SB._seeds_by(table, _race(games_left=32)) == SB._seeds_by(table, _race()) == "race"
    assert SB._seeds_by(table, _race(games_left=0)) == "set"
    assert SB._seeds_by(table, _race(season=2025, games_left=0)) == SB._seeds_by(table, None) == "table"
    assert SB._seeds_by({**table, "projected_seeds": []}, _race(games_left=0)) == ""
    assert 'table["seeds_by"] = _seeds_by(table, race)' in (ROOT / "standings_build.py").read_text(encoding="utf-8")
    node = shutil.which("node")
    if not node:
        return
    js = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
    j = js.index("function seedsHTML(")
    prog = ("var state = {sport: 'nfl'}; const escapeHtml = String, teamMarkIn = () => '', teamsForSport = () => ({});\n"
            + js[j:js.index("\n}", j) + 2]
            + f"\nconsole.log(seedsHTML({json.dumps(table['projected_seeds'])}, 'set').replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' '));")
    out = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-500:]
    assert out.stdout.strip().startswith("Who is in — the regular season is over, and these are the places it gave."), out.stdout[:200]
    assert "PROJECTION" not in out.stdout and "ended today" not in out.stdout and "can still get in" not in out.stdout, out.stdout


def test_the_page_draws_a_place_a_crest_a_name_and_why():
    node = shutil.which("node")
    if not node:
        return
    js = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
    j = js.index("function seedsHTML(")
    seeds = ST.conference_seeds(_table("nfl", NFL), _race())
    prog = ("var state = {sport: 'nfl'}; const escapeHtml = String, teamMarkIn = (s, t) => `<i data-crest='${t}'></i>`, "
            "teamsForSport = () => ({KC: {name: 'Kansas City Chiefs', nick: 'Chiefs'}});\n" + js[j:js.index("\n}", j) + 2]
            + "\nconst say = (h) => h.replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' ');"
            + f"\nconst h = seedsHTML({json.dumps(seeds)}, 'race'), t = seedsHTML({json.dumps(seeds)}, 'table');"
            + "\nconsole.log(JSON.stringify([say(h), h, say(t), seedsHTML([], 'race')]));")
    out = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-500:]
    said, html, own, none = json.loads(out.stdout)
    assert "5 Kansas City Chiefs Wild card 10-5" in said and "data-crest='KC'" in html, said
    assert "4 CIN North leader 10-5" in said, "the list is headed AFC: a phone has room for a name, a reason and a record"
    assert "as on the playoff race page" in said and 'href="#race"' in html
    assert "not the league’s official tiebreakers" in own and "#race" not in own and none == ""
    css = (ROOT / "web" / "css" / "more.css").read_text(encoding="utf-8")
    assert ".std-row.std-seed-row { grid-template-columns: 24px 34px minmax(0, 1fr) auto; }" in css, "four cells, four columns"
    assert css.index(".std-row.std-seed-row {") > css.index("  .std-head, .std-row {\n    grid-template-columns: 20px")
    assert "a:where(:not([class])) { color: var(--brand-2); }" in (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8"), \
        "the link under the list was the browser's own blue, purple once visited"


def test_the_line_under_it_is_plain_words():
    from engine import playoffs
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE games (sport, season, period, home, away, home_score, away_score, extra, game_id)")
    note = playoffs.bracket(conn, "nfl", 2026, "2026-12-29")["note"]
    assert note == "No playoff game is on file yet. The bracket is drawn here from the games, once they are played.", note


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as exc:                                        # noqa: BLE001
            fails += 1
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed." if not fails else f"\n{fails} failed")
    raise SystemExit(1 if fails else 0)
