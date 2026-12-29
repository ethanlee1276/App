"""A league out of season stands last in the league row (29 December 2026).

Its button went grey on the owner's word (6 November) and kept its place: in December baseball's grey button stood third,
between college football and the NBA, both with games that night, and on a phone the row runs off the screen, so every place
counts. The greyed ones stand after the rest now, each half in the order it always had, and a season that comes back puts
a league where it was. The list is kept in the browser, so the next visit draws the row in its order from the start and it does
not move under a thumb.

And the league last read is the one the site opens on next time: one whose season has ended no longer is, so somebody who
followed baseball until October does not open on its empty page all winter. A link that names it still does.

CONTROL: on the page before it the first two tests fail (the row never moves, nothing is kept). Broken by hand, a sort by
name, a move on every heartbeat and a place that is not given back each fail the first."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")


def _row():
    return re.findall(r'<button class="sport-btn[^"]*" data-sport="(\w+)" data-kind="league"', HTML)


def _run(steps, last="nba"):
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    at = APP.index("function markSeasons(")
    js = """
let kept = { "qb.sport": %s }, moves = 0;
const localStorage = { setItem: (k, v) => { kept[k] = v; }, getItem: (k) => (k in kept ? kept[k] : null), removeItem: (k) => { delete kept[k]; } };
const box = { kids: [], append(b) { moves++; this.kids = this.kids.filter((x) => x !== b).concat([b]); } };
box.kids = %s.map((s) => ({ dataset: { sport: s }, title: s, parentNode: box, getAttribute() { return this.title; },
  classList: { on: false, toggle(_, v) { this.on = v; } } }));
const document = { querySelectorAll: () => box.kids };
%s
const said = %s.map((x) => { moves = 0; markSeasons(x); return [box.kids.map((b) => b.dataset.sport), moves]; });
console.log(JSON.stringify([said, kept]));""" % (json.dumps(last), json.dumps(_row()), APP[at:APP.index("\n}\n", at) + 3], json.dumps(steps))
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def test_the_out_of_season_stand_last_and_come_back_to_their_place():
    was = _row()
    assert was[:3] == ["nfl", "cfb", "mlb"] and len(was) == 8, was
    got = _run([{"over": ["mlb", "wnba"]}, {"over": ["mlb", "wnba"]}, {}, {"over": ["nfl", "cfb", "wnba"]}, {"over": []}])
    if got is None:
        return
    (dec, first), (again, second), (older, third), (july, _), (back, _) = got[0]
    assert dec == ["nfl", "cfb", "nba", "cbb", "nhl", "ufc", "mlb", "wnba"], dec
    assert first and not second and not third, ("the row moves once, not on every heartbeat", first, second, third)
    assert again == dec == older
    assert july == ["mlb", "nba", "cbb", "nhl", "ufc", "nfl", "cfb", "wnba"], july
    assert back == was, back


def test_the_next_visit_draws_the_row_in_its_order_at_once():
    got = _run([{"over": ["mlb"]}])
    if got is not None:
        assert json.loads(got[1]["qb_over"]) == {"over": ["mlb"]}, got[1]
    assert re.search(r'leagueCrests\(\);\ntry \{ markSeasons\(JSON\.parse\(localStorage\.getItem\("qb_over"\)\)\); \} catch', APP)


def test_the_next_visit_does_not_open_on_a_season_that_is_over():
    over = _run([{"over": ["mlb"]}], last="mlb")
    on = _run([{"over": ["mlb"]}], last="nba")
    if over is None:
        return
    assert "qb.sport" not in over[1], "startSport takes the league in season when none is kept"
    assert on[1]["qb.sport"] == "nba", "a league still playing is opened again"
    at = APP.index("function startSport(")
    assert 'localStorage.getItem("qb.sport")' in APP[at:APP.index("\n}\n", at)]


def test_a_swipe_follows_the_row_as_it_stands():
    fn = APP[APP.index("function visibleSports("):]
    assert '.sportbar-in .sport-btn[data-sport]' in fn[:300], "the swipe reads the row on the page, so it needs no list of its own"


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
