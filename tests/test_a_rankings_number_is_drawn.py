"""Rankings & standings draw their numbers (29 December 2026, the owner: "we can use better graphics on that page").

A ranking was a column of figures. Each number has a bar from zero now, all the lists of one kind on one scale, with one
mark where the average team stands: gold for a team on the better side of it, grey past it, red where the list ranks a
fault. The table's DIFF has a bar out from its middle, one scale for the whole league. The bar's ground is the line
between two rows, so the lists are no taller; and the table lost the 14 px of nothing the card put over every row
(a line of 26 px stood in 55). CONTROL: the page before it fails every test here."""
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "web" / "css" / "more.css").read_text(encoding="utf-8")
JS = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _fn(src, name):
    j = src.index(f"function {name}(")
    return src[j:src.index("\n}\n", j) + 3]


def _run(sport, call):
    """What ``call`` returns, with the page's own functions and no page."""
    node = shutil.which("node")
    if not node:
        return None
    rates = APP.index("const PRESSURE_RATES = [")
    prog = "\n".join([
        "var state = {sport: %s, data: {}}, _stdUnitsAll = false, _stdPressureAll = false, _stdGroup = '';" % json.dumps(sport),
        "const escapeHtml = String, escapeAttr = String, teamMarkIn = () => '', teamLinkHTML = (s, t, n) => n;",
        "const teamsForSport = () => ({A: {name: 'Alpha City Aces', nick: 'Aces'}});",
        APP[rates:APP.index("];", rates) + 2], _fn(APP, "pressurePct"),
        _fn(APP, "pressureUnit"), _fn(APP, "pressureSpan"),
        *[_fn(JS, n) for n in ("stdBarHTML", "stdAverage", "stdKeyHTML", "stdDiffHTML", "standingsRowHTML",
                               "standingsGroupHTML", "stdGroupsHTML", "pressureHTML", "unitRankingsHTML",
                               "unitRankingsWaitHTML")],
        "console.log(JSON.stringify(%s));" % call])
    out = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


BAR = re.compile(r'<span class="std-bar( bad| off)?" data-mv-bar aria-hidden="true"><i style="width:([\d.]+)%"></i>'
                 r'(?:<em style="left:([\d.]+)%"></em>)?</span>')


def test_points_a_game_are_drawn_from_zero_on_one_scale_beside_the_average():
    ur = {"measure": "points per game",
          "offense": [{"rank": 1, "team": "A", "value": 30, "games": 10, "record": "9-1"},
                      {"rank": 2, "team": "B", "value": 20, "games": 20, "record": "5-15"}],
          "defense": [{"rank": 1, "team": "B", "value": 15, "games": 10, "record": "5-5"},
                      {"rank": 2, "team": "A", "value": 40, "games": 10, "record": "9-1"}]}
    html = _run("nfl", f"unitRankingsHTML({json.dumps(ur)}, {{}})")
    if html is None:
        return
    off, dfn = html[:html.index("fewest points allowed")], html[html.index("fewest points allowed"):]
    # 40 is the most of either list. The average is over games: (30 x 10 + 20 x 20) / 30 = 23.3, not 25.
    assert BAR.findall(off) == [("", "75.0", "58.3"), (" off", "50.0", "58.3")], BAR.findall(off)
    assert "average 23.3</span>" in off
    # Fewest is best: the short bar is the gold one.
    assert BAR.findall(dfn) == [("", "37.5", "68.8"), (" off", "100.0", "68.8")], BAR.findall(dfn)
    assert "average 27.5</span>" in dfn


def test_a_rate_is_out_of_a_hundred_and_a_fault_is_red():
    row = lambda rank, team, won, n: {"rank": rank, "team": team, "won": won, "n": n, "value": 100.0 * won / n}
    pr = {"min_games": 4, "min_rate_n": 5, "one_score": 8, "span": "2024–2026", "ranked": {
        "clutch": [row(1, "A", 8, 10), row(2, "B", 12, 30)], "choke": [row(1, "B", 9, 10), row(2, "A", 1, 10)]}}
    html = _run("nfl", f"pressureHTML({json.dumps(pr)}, {{}})")
    if html is None:
        return
    clutch, choke = html[:html.index("Choke")], html[html.index("Choke"):]
    assert BAR.findall(clutch) == [("", "80.0", "50.0"), (" off", "40.0", "50.0")], "20 of 40 games, not the mean of 80 and 40"
    assert "average 50%</span>" in clutch
    assert BAR.findall(choke) == [(" bad", "90.0", "50.0"), (" off", "10.0", "50.0")], BAR.findall(choke)
    # Four lists side by side leave a name 100 px: a club's nickname is ready for that width, a college's is not a name.
    assert '<span class="pr-f">Alpha City Aces</span><span class="pr-s">Aces</span>' in clutch
    assert "pr-s" not in _run("cfb", f"pressureHTML({json.dumps(pr)}, {{}})")
    assert "@media (min-width: 1100px) {\n  .pr-f { display: none; } .pr-s { display: inline; }" in CSS


def test_the_season_before_is_drawn_while_this_one_waits():
    shapes = {t: {"games": 17, "raw": {"offense": o, "defense": d}} for t, o, d in
              (("A", 30, 20), ("B", 20, 25), ("C", 10, 40), ("D", 20, 15))}
    html = _run("nfl", "(state.data = {team_shapes: %s, team_shapes_season: 2025}, unitRankingsHTML(null, {season: 2026}))"
                % json.dumps(shapes))
    if html is None:
        return
    bars = BAR.findall(html)
    assert len(bars) == 8 and bars[0] == ("", "75.0", "50.0") and bars[3] == (" off", "25.0", "50.0"), bars
    assert bars[4] == ("", "37.5", "62.5") and bars[7] == (" off", "100.0", "62.5"), bars


def test_diff_goes_right_when_ahead_and_left_when_behind_on_one_scale():
    team = lambda t, diff: {"team": t, "rank": 1, "record": "9-1", "pct": .9, "diff": diff, "streak": 1, "streak_label": "W1",
                            "pf_per_game": 1, "pa_per_game": 1, "home": "", "away": "", "last10_label": ""}
    groups = [{"label": "East", "teams": [team("A", 50), team("B", -100)]}, {"label": "West", "teams": [team("C", 0), team("D", 25)]}]
    html = _run("nfl", f"stdGroupsHTML({json.dumps(groups)}, 'PF/PA')")
    if html is None:
        return
    got = re.findall(r'<span class="std-diff" aria-hidden="true"><i style="width:([\d.]+)%;(left|right):50%"></i></span>', html)
    assert got == [("25.0", "left"), ("50.0", "right"), ("0.0", "left"), ("12.5", "left")], got
    assert ".std-diff > i { position: absolute; top: 0; bottom: 0; border-radius: 2px; background: currentColor; }" in CSS


def test_nothing_is_drawn_where_there_is_no_number():
    got = _run("nfl", "[stdBarHTML(null, 40, 20), stdBarHTML(12, 0, 20), stdBarHTML('x', 40, 20), stdDiffHTML(5, 0), stdDiffHTML(undefined, 9)]")
    assert got in (None, ["", "", "", "", ""]), got


def test_the_lists_are_no_taller_and_the_table_lost_its_empty_bands():
    assert ".std-unit-row { row-gap: 2px; padding-top: 6px; padding-bottom: 5px; border-bottom: 0; }" in CSS
    assert re.search(r"\.std-bar \{[^}]*height: 4px;", CSS), "26 of a row, 2 + 4 of bar, 11 of padding: 43 px, where 41 were"
    assert "\n.std-card { gap: 0; }" in CSS
    assert '["[data-mv-bar] > i", "x"]' in (ROOT / "web" / "js" / "motion.js").read_text(encoding="utf-8"), "a tap fills them"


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
