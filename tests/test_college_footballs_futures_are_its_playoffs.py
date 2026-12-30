"""College football's Futures page is the playoff page's own run, and in a playoff both football pages show the rounds left
(engine/cfprace.futures_payload, engine/futures.rounds_left, futures_build).

The owner, 28 December 2026: "We're showing teams have a 100% clinch chance when they actually don't". The NFL's page was
put right that evening. College football's played out a playoff of its own: the six teams with the most wins of the whole
country, whoever the committee had named. A team left out of the twelve could stand at 100% for the playoff, a team in it
at far less, and one already beaten could still win the title. Held here:

  * once the field is named the page is the twelve and nobody else, each chance the playoff page's own, only those still in
    it listed, over the rounds somebody has yet to reach; each playoff result is on the record; a champion ends it;
  * while the season is on, every chance is the race's, the projected wins are its own, and their band is worked out from
    the same chances;
  * the loop's daily rebuild and the college build write the same file, neither spends a credit, and once a champion is
    crowned the page waits for the next season's schedule;
  * a season not begun promises no division, no conference and a field of twelve;
  * in the NFL's playoffs the division, the wins and "Playoff 100%" make way for the seed and the rounds left, and a
    season's totals are not projected on into the playoffs;
  * Ask finds a school by its name and says those rounds.

Run directly: `python3 tests/test_college_footballs_futures_are_its_playoffs.py`
"""
import itertools
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import futures_build as FB                                        # noqa: E402
from engine import cfprace as C                                   # noqa: E402
from engine import futures as FU                                  # noqa: E402
from engine import gate                                           # noqa: E402

T = __import__("test_the_cfp_bracket")                            # the playoff's own made-up season (a sibling test file)

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _rows(d):
    return {r["team"]: r for r in d["teams"]}


def _rounds():
    """The bracket after the first round, after the quarterfinals, after the semifinals and with a champion."""
    s, first = T._first_round_played()
    games = [T._post(s[5], s[12], "2026-12-18", 20, 27), T._post(s[6], s[11], "2026-12-18", 35, 10),
             T._post(s[7], s[10], "2026-12-19", 24, 21), T._post(s[8], s[9], "2026-12-19", 17, 14)]
    out = [first]
    for more, day in (([T._post(s[1], s[8], "2027-01-01", 30, 20, "x"), T._post(s[2], s[7], "2027-01-01", 27, 24, "x"),
                        T._post(s[3], s[6], "2026-12-31", 14, 21, "x"), T._post(s[12], s[4], "2026-12-31", 28, 24, "x")],
                       "2027-01-02"),
                      ([T._post(s[1], s[12], "2027-01-09", 35, 17, "x"), T._post(s[6], s[2], "2027-01-08", 21, 20, "x")],
                       "2027-01-10"),
                      ([T._post(s[6], s[1], "2027-01-19", 24, 31, "x")], "2027-01-20")):
        games = games + more
        out.append(T._built(games, today=day))
    return s, out


def test_the_page_is_the_twelve_and_every_chance_is_the_playoff_pages():
    race = T._built()
    d = C.futures_payload(race)
    seeds = {x["team"]: x for x in race["bracket"]["seeds"]}
    assert set(_rows(d)) == set(seeds) and len(d["teams"]) == 12, "the committee's twelve, not the six with the most wins"
    # An unbeaten side the committee left out has more wins than three of the twelve, and is not on the page.
    out = next(r for r in race["teams"] if r["team"] == "MW0")
    assert out["record"] == "4-0" and out["team"] not in _rows(d)          # three games and its own title game
    for t, r in _rows(d).items():
        c = race["chances"][t]
        assert (r["p_semifinals"], r["p_final"], r["p_title"]) == (c["semifinals"], c["final"], c["title"]), t
        assert r["p_playoffs"] == 1.0 and r["seed"] == seeds[t]["seed"] and r["p_division"] is None
    assert [r["p_title"] for r in d["teams"]] == sorted((r["p_title"] for r in d["teams"]), reverse=True)
    assert abs(sum(r["p_title"] for r in d["teams"]) - 1) < 0.02, "one champion"
    assert _rows(d)["SE0"]["p_conference"] == 1.0 and _rows(d)["SE1"]["p_conference"] == 0.0, "the titles are won"
    assert d["fixtures_remaining"] == 11 and d["trials"] == race["sims"] and d["prior_share"] == 0 and d["note"] == ""
    assert d["labels"] == {"group": "Conf", "proj": "Seed", "div": "Semis", "po": "Final"} and d["how"] == C.BRACKET_HOW
    assert len(d["sub"]) <= 90, "a line, not folded away behind why?"


def test_each_result_is_on_the_record_and_those_beaten_leave_the_page():
    s, (first, quarters, semis, over) = _rounds()
    before = _rows(C.futures_payload(T._built()))
    d = C.futures_payload(first)
    for seed in (12, 6, 7, 8):
        assert _rows(d)[s[seed]]["wins"] == before[s[seed]]["wins"] + 1, f"the {seed} seed won its first game"
        assert _rows(d)[s[seed]]["losses"] == before[s[seed]]["losses"]
    for seed in (5, 11, 10, 9):
        r = _rows(d)[s[seed]]
        assert (r["losses"], r["p_title"], r["p_semifinals"]) == (before[s[seed]]["losses"] + 1, 0.0, 0.0)
    shown = [r["team"] for r in d["teams"][:d["rows_shown"]]]
    assert d["rows_shown"] == 8 and set(shown) == {s[k] for k in (1, 2, 3, 4, 12, 6, 7, 8)}, "the eight still in it"
    assert d["fixtures_remaining"] == 7
    # Four left: every one of them is in the semifinals, so that column would say 100% four times.
    d = C.futures_payload(quarters)
    assert (d["rows_shown"], d["labels"]["div"], d["columns"]["div"]) == (4, "Final", "p_final")
    assert d["columns"]["po"] is None and d["labels"]["po"] == " " and d["fixtures_remaining"] == 3
    d = C.futures_payload(semis)
    assert d["rows_shown"] == 2 and d["columns"] == {"proj": "seed", "div": None, "po": None}
    # A champion: the season is over, and the table says how far each of the twelve went.
    d = C.futures_payload(over)
    champ = _rows(d)[s[1]]
    assert d["champion"] == s[1] and d["teams"][0] is champ and champ["p_title"] == 1.0 and d["fixtures_remaining"] == 0
    assert champ["wins"] == before[s[1]]["wins"] + 3 and d["rows_shown"] == 12
    assert d["columns"] == {"proj": "seed", "div": "p_semifinals", "po": "p_final"}
    assert d["sub"].startswith("the 2026 season is over: ") and d["sub"].endswith(" won the title.")
    assert _rows(d)[s[6]]["p_final"] == 1.0 and _rows(d)[s[6]]["p_title"] == 0.0


def _midseason():
    games, ratings, ranks = T._T()._league()
    return C.build(games, ratings, T.HFA, T.SD, "2026-10-29", ranks=ranks, sims=400, seed=3)


def test_in_season_every_chance_is_the_races():
    race = _midseason()
    d = C.futures_payload(race)
    assert len(d["teams"]) == len(race["chances"]) and d["rows_shown"] == C.FUTURES_ROWS
    for t, r in _rows(d).items():
        c = race["chances"][t]
        assert (r["p_playoffs"], r["p_conference"], r["p_title"]) == (c["playoff"], c["conf"], c["title"]), t
        assert r["proj_wins"] == c["proj"][0] and r["wins"] <= r["proj_wins_lo"] <= r["proj_wins_hi"], t
        assert r["proj_wins_hi"] <= r["wins"] + len(race["remaining"].get(t) or [])
        assert r["p_division"] is None, "college football has no divisions"
    # The playoff stands in the column a phone keeps.
    assert d["labels"] == {"group": "Conf", "div": "Playoff", "po": "Conf title"}
    assert d["columns"] == {"div": "p_playoffs", "po": "p_conference"} and d["how"] == C.RACE_HOW
    crowned = len(race.get("champions") or {})
    conferences = [c for c in race["standings"] if c != C.INDEPENDENTS]
    assert d["fixtures_remaining"] == race["games_left"] + len(conferences) - crowned, "the title games are to come"
    assert not d["champion"] and 0 < d["prior_share"] < 0.5 and "sub" not in d


def test_the_band_is_worked_out_from_the_same_chances():
    for ps in ([], [0.5], [0.9, 0.2, 0.65], [0.97] * 4, [0.55, 0.61, 0.4, 0.83, 0.12]):
        chance = {k: 0.0 for k in range(len(ps) + 1)}
        for won in itertools.product((0, 1), repeat=len(ps)):
            p = 1.0
            for w, q in zip(won, ps):
                p *= q if w else 1 - q
            chance[sum(won)] += p
        run, low, high = 0.0, None, None
        for k in range(len(ps) + 1):
            run += chance[k]
            low = k if low is None and run >= 0.10 - 1e-9 else low
            high = k if high is None and run >= 0.90 - 1e-9 else high
        assert C.win_band(ps) == (low, high), (ps, C.win_band(ps), (low, high))


class _World:
    """futures_build over a folder of its own: a kept race, and a season run that says when it is asked."""

    def __init__(self, race, left=0):
        self.dir, self.asked, self.left = Path(tempfile.mkdtemp()), [], left
        if race is not None:
            (self.dir / "cfp_race.json").write_text(json.dumps(race), encoding="utf-8")

    def __enter__(self):
        self.keep = FB.OUT, FB.FD.project, FB.gate.full_board, C.season_of
        FB.OUT = self.dir
        FB.gate.full_board = lambda name: {"teams": {"UGA": {"nick": "Georgia", "name": "Georgia Bulldogs"}}} if name == "cfb.json" else None

        def project(conn, sport, trials=0, live_odds=False):
            self.asked.append((sport, live_odds))
            return {"sport": sport, "season": 2027, "fixtures_remaining": self.left, "note": "", "teams": [
                {"team": "UGA", "wins": 0, "losses": 0, "p_division": 0.0, "p_playoffs": 1.0, "p_conference": 0.2, "p_title": 0.2}]}
        FB.FD.project = project
        C.season_of = lambda day: 2026
        return self

    def __exit__(self, *a):
        FB.OUT, FB.FD.project, FB.gate.full_board, C.season_of = self.keep


def test_the_daily_rebuild_reads_the_race_and_plays_no_season_of_its_own():
    race = dict(T._built(), generated_at="2026-12-30T01:00:00")
    with _World(race) as w:
        d = FB.build("cfb", None)
        assert w.asked == [], "no second run of the season"
        assert set(_rows(d)) == {x["team"] for x in race["bracket"]["seeds"]} and d["race_built"] == race["generated_at"]
        # The board's own last step leaves it alone: a team that IS in the playoff says 100%, with games still to play.
        assert all(r["p_playoffs"] == 1.0 for r in FB.as_the_race_says("cfb", d)["teams"])
    # The race of another season is nobody's.
    with _World(dict(race, season=2025)) as w:
        FB.build("cfb", None)
        assert w.asked == [("cfb", False)]


def test_a_finished_season_stands_until_the_next_ones_schedule_is_out():
    _s, stages = _rounds()
    with _World(stages[-1], left=0) as w:
        d = FB.build("cfb", None)
        assert w.asked and d["champion"] and "season is over" in d["sub"]
    with _World(stages[-1], left=780) as w:
        d = FB.build("cfb", None)
        assert d["season"] == 2027 and not d.get("champion"), "the next season is on"
        r = d["teams"][0]
        assert (r["name"], r["p_division"], r["p_conference"], r["p_playoffs"]) == ("Georgia", None, None, 1.0)
        assert d["labels"]["div"] == "Playoff" and d["columns"] == {"div": "p_playoffs", "po": None}
        assert FB.as_the_race_says("cfb", d)["teams"][0]["p_playoffs"] < 1.0, "nothing is certain before a game is played"
    shape = FU.SHAPES["cfb"]
    assert (shape.berths, shape.byes) == (12, 4), "it played out a field of six"


def test_it_is_written_beside_the_race_paid_whole_and_costs_nothing():
    import inspect
    from engine.sources import oddsapi
    keep, asked = (oddsapi.fetch_outrights, oddsapi.parse_outrights, gate.enabled), []
    oddsapi.fetch_outrights = lambda sport, cache_only=False: (asked.append((sport, cache_only)), ([], None))[1]
    oddsapi.parse_outrights = lambda payload, names: {"SE0": {"odds": 350, "book": "BookA", "implied": 0.2222}} if names else {}
    gate.enabled = lambda: True
    try:
        out = Path(tempfile.mkdtemp()) / "web" / "data" / "futures_cfb.json"
        line = C.write_futures(T._built(), out, {"Southeast Zero": "SE0"})
        assert line == "futures: 12 team(s), 1 priced" and asked == [("cfb", True)], "kept prices only"
        full = json.loads(Path(gate.board_source(out)).read_text(encoding="utf-8"))
        top = _rows(full)["SE0"]
        assert top["title_odds"] == 350 and top["title_edge_pts"] == round((top["p_title"] - 0.2222) * 100, 1)
        assert "teams" not in json.loads(out.read_text(encoding="utf-8")), "a visitor's copy holds none of it"
    finally:
        oddsapi.fetch_outrights, oddsapi.parse_outrights, gate.enabled = keep
    assert inspect.signature(C.title_prices).parameters["cache_only"].default is True
    src = inspect.getsource(C.publish)
    i, j = src.index("gate.publish(out, p, p.name)"), src.index('write_futures(out, p.with_name("futures_cfb.json")')
    assert i < j and "try:" in src[i:j], "after the race, and never at its expense"
    assert C.full_names({"UGA": {"name": "Georgia Bulldogs"}, "X": {}}) == {"Georgia Bulldogs": "UGA"}


def test_the_nfls_playoffs_show_the_rounds_left():
    import test_the_nfl_playoff_bracket as N
    keep = gate.full_board

    def at(k):
        race = N._at(2025, k)
        gate.full_board = lambda name: race if name == "nfl_race.json" else None
        rows = [{"team": t, "wins": 9, "losses": 8, "proj_wins": 9.0, "p_division": 0.5, "p_playoffs": 0.5, "p_conference": 0.5,
                 "p_title": 0.5} for t in race["chances"]]
        return race, FB.as_the_race_says("nfl", {"season": 2025, "fixtures_remaining": 0, "note": "no unplayed games found",
                                                 "trials": 20000, "teams": rows})
    try:
        race, d = at(0)
        assert d["rows_shown"] == 14 and d["note"] == "" and d["how"] == FB.PLAYOFF_HOW and len(d["sub"]) <= 90
        assert d["labels"] == {"proj": "Seed", "div": "Conf final", "po": "Super Bowl"}
        for t, r in _rows(d).items():
            c = race["chances"][t]
            assert (r["seed"], r["p_conf_final"], r["p_conference"]) == (c["seed"], c["championship"], c["conference"]), t
        race, d = at(10)                       # the four championship clubs are known
        assert (d["rows_shown"], d["columns"]) == (4, {"proj": "seed", "div": "p_conference", "po": None})
        assert {r["team"] for r in d["teams"][:4]} == {"DEN", "NE", "SEA", "LA"}
        race, d = at(13)
        assert d["champion"] == "SEA" and d["sub"] == "the 2025 season is over: the Seahawks won the Super Bowl."
        assert d["rows_shown"] == 14 and d["teams"][0]["team"] == "SEA" and d["columns"]["po"] == "p_conference"
    finally:
        gate.full_board = keep


def test_no_total_is_projected_once_the_season_is_played_out():
    """The logs go on through the playoffs, so "Season totals" grew with every round of a season that was over."""
    keep, asked = (FB.FD.project, FB.FD.player_season_totals), []
    FB.FD.player_season_totals = lambda conn, sport, market, **k: asked.append(market) or [{"player": "A", "mean": 1}]
    try:
        for left, want in (({"KC": 2, "LV": 0}, 4), ({"KC": 0, "LV": 0}, 0), ({}, 0)):
            asked.clear()
            FB.FD.project = lambda *a, left=left, **k: {"season": 2026, "teams": [], "games_left": dict(left)}
            got = FB.build("nfl", None)["season_totals"]
            assert len(got) == len(asked) == want, (left, len(got), asked)
    finally:
        FB.FD.project, FB.FD.player_season_totals = keep


def test_ask_finds_a_school_by_its_name_and_says_the_rounds():
    from engine import askbot as A
    d = C.futures_payload(T._built())
    for r in d["teams"]:
        r["name"] = {"SE0": "Georgia", "AC0": "Wake Forest"}.get(r["team"], r["team"])
    keep, A._paid = A._paid, lambda name, data_dir=None: d if name == "futures_cfb.json" else {}
    try:
        got = A.futures("cfb", "georgia")
        assert [r["team"] for r in got["rows"]] == ["Georgia"], got
        r, his = got["rows"][0], _rows(d)["SE0"]
        assert r["semifinals_chance"] == round(his["p_semifinals"], 3) and r["final_chance"] == round(his["p_final"], 3)
        assert r["title_chance"] == round(his["p_title"], 3) and "division_chance" not in r and "projected_wins" not in r
        assert [x["team"] for x in A.futures("cfb", "Wake Forest")["rows"]] == ["Wake Forest"]
    finally:
        A._paid = keep


# --- the page -------------------------------------------------------------------------------------
NODE = next((n for n in ("/opt/node22/bin/node", "/usr/bin/node", "/usr/local/bin/node") if os.path.exists(n)), "node")


def _table(d):
    fn = APP[APP.index("function futuresTeamTable(d) {"):APP.index("function futuresTotals(d) {")]
    js = ("const escapeHtml = (s) => String(s); const american = (v) => (v > 0 ? '+' : '') + v;\n" + fn
          + f"\nprocess.stdout.write(futuresTeamTable({json.dumps(d)}));")
    out = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-800:]
    rows = []
    for part in out.stdout.split('<div class="fx-row')[1:]:
        cells = {}
        for bit in part.split('<span class="fx-')[1:]:
            name, rest = bit.split('">', 1) if '">' in bit else (bit, "")
            cells.setdefault(name.split(" ")[0].split('"')[0], rest.split("<")[0].strip())
        rows.append(cells)
    return out.stdout, rows


def test_the_table_draws_the_columns_it_is_given():
    try:
        subprocess.run([NODE, "-v"], capture_output=True, timeout=20, check=True)
    except (OSError, subprocess.SubprocessError):
        print("      (skipped: no node)")
        return
    race = T._built()
    d = C.futures_payload(race)
    html, rows = _table(d)
    head, first = rows[0], rows[1]
    assert (head["proj"], head["div"], head["po"], head["ttl"]) == ("Seed", "Semis", "Final", "Title"), head
    top = d["teams"][0]
    assert first["proj"] == str(top["seed"]) and first["div"] == f"{top['p_semifinals'] * 100:.0f}%", first
    assert first["po"] == f"{top['p_final'] * 100:.0f}%" and d["sub"] in html and "projected wins" not in html
    # Four left: a blank column, not a dash four times, and only those four.
    _s, stages = _rounds()
    d = C.futures_payload(stages[1])
    html, rows = _table(d)
    assert len(rows) == 5 and rows[0]["div"] == "Final" and rows[0]["po"] == "" == rows[1]["po"], rows
    # In season: the playoff first, the wins with their band.
    d = C.futures_payload(_midseason())
    html, rows = _table(d)
    assert (rows[0]["proj"], rows[0]["div"], rows[0]["po"]) == ("Proj", "Playoff", "Conf title"), rows[0]
    assert rows[1]["proj"] == f"{d['teams'][0]['proj_wins']:.1f}" and "10th–90th band" in html
    # Every other league's board says what it always did.
    old = {"trials": 20000, "teams": [{"team": "BOS", "conference": "East", "division": "Atlantic", "wins": 20, "losses": 9,
           "proj_wins": 55.4, "proj_wins_lo": 50, "proj_wins_hi": 61, "p_division": 0.61, "p_playoffs": 0.999, "p_title": 0.143}]}
    _h, rows = _table(old)
    assert (rows[0]["proj"], rows[0]["div"], rows[0]["po"]) == ("Proj", "Div", "Playoff")
    assert (rows[1]["proj"], rows[1]["div"], rows[1]["po"], rows[1]["ttl"]) == ("55.4", "61%", ">99%", "14%"), rows[1]


def test_every_name_fits_its_column():
    """The names are the schools', not three letters: on a phone the column beside them must stay clear."""
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: browser half; QB_BROWSER_TESTS=1)")
        return
    from playwright.sync_api import sync_playwright
    d = C.futures_payload(T._built())
    names = ["Georgia", "Utah", "Notre Dame", "Wake Forest", "Texas", "Tennessee", "Miami", "BYU", "Indiana", "Texas Tech",
             "Iowa", "Boise State"]
    for r, n in zip(d["teams"], names):
        r["name"] = n
    season = C.futures_payload(_midseason())
    for r, n in zip(season["teams"], ["James Madison", "North Carolina", "Mississippi State", "South Carolina"] + names):
        r["name"] = n
    css = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w in (320, 390, 820, 1280):
            pg = b.new_page(viewport={"width": w, "height": 900})
            for d_, what in ((d, "bracket"), (season, "season")):
                html, _r = _table(d_)
                pg.set_content(f"<style>{css}</style><main style='padding:0 14px'>{html}</main>")
                bad = pg.evaluate("""() => [...document.querySelectorAll('.fx-row')].flatMap((row) => {
                  const cells = [...row.children].filter((c) => c.getClientRects().length && c.textContent.trim());
                  const box = (c) => { const r = document.createRange(); r.selectNodeContents(c); return r.getBoundingClientRect(); };
                  const out = [];
                  for (let i = 1; i < cells.length; i++) {
                    const a = box(cells[i - 1]), z = box(cells[i]);
                    if (a.right > z.left - 2 && a.bottom > z.top + 2 && z.bottom > a.top + 2) out.push(cells[i - 1].textContent.trim() + ' | ' + cells[i].textContent.trim());
                  }
                  return out; })""")
                assert not bad, (w, what, bad[:4])
                wide = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
                assert wide <= 0, (w, what, wide)
                # A row's words stand midway between its two lines: the card's own gap had pushed them down on the lower.
                off = pg.evaluate("""() => { const [a, b] = [...document.querySelectorAll('.fx-row')].slice(1, 3), t = b.querySelector('.fx-team').getBoundingClientRect();
                  return Math.abs((t.top + t.bottom) / 2 - (a.getBoundingClientRect().bottom + b.getBoundingClientRect().bottom) / 2); }""")
                assert off <= 1.5, (w, what, off)
            pg.close()
        b.close()


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} tests passed.")
