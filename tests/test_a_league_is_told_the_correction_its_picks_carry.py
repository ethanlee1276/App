"""A league's page names the correction its picks really carry (web/js/app.js haircutLine, web/js/record.js; 30 Dec 2026).

The boards lower our chances by the league's own correction where its record earned one, and by the one fitted on every
league where it did not (engine/selectionfit.live_shift). The Edge page and the Record named the every-league one whatever
the league: on the record of 29 December the NBA's pages said a 55% call ships as 53.6%, and its picks were lowered to
52.2%. What these hold: for every league the figure printed is the one the engine works out from the same file, and the
Record calls it "under the 52.4% a −110 price needs" only where it is (it said so of 53.6%).

CONTROL: the pages before fail each test here; so do the own correction read when it was refused, the shared one given to a
league that was refused it, and the shared one left out for a league with no line of its own yet."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from engine import selectionfit as SF  # noqa: E402

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
REC = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")


def fit(n, claimed, landed, shift, applied):
    return {"n": n, "claimed": claimed, "landed": landed, "shift": shift, "applied": applied, "se": 0.015, "gap": landed - claimed,
            "example_55": round(SF.shift_prob(0.55, shift), 4), "reason": "a reason"}


# The live record's own figures of 29 December 2026.
BLOB = {"fitted_at": "2026-12-29", "min_settled": 100, "pooled": fit(3735, .5158, .4975, -0.056, True),
        "sports": {"cfb": fit(355, .5307, .5718, 0.101, False), "mlb": fit(1090, .5074, .4697, -0.126, True),
                   "nba": fit(1052, .5291, .4943, -0.113, True), "nfl": fit(1238, .5077, .5032, 0.0, False)}}


def page(blob):
    """The page's file, as the box writes it from the same store the boards read."""
    store = Path(tempfile.mkdtemp()) / "selection.json"
    store.write_text(json.dumps(blob), encoding="utf-8")
    SF.reset_cache()
    return SF.report(store)


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 3]


def _node(js):
    out = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def edge(sh, leagues):
    label = re.search(r"const LEAGUE_LABEL = \{.*?\};", APP, re.S).group(0)
    code = next(x for x in APP.splitlines() if x.startswith("const lgCode = "))
    return _node(f"""{label}\n{code}\nconst escapeHtml = String;\n{_fn(APP, "haircutLine")}
const sh = {json.dumps(sh)};
console.log(JSON.stringify(Object.fromEntries({json.dumps(leagues)}.map((s) => [s, haircutLine(sh, s).replace(/\\s+/g, " ")]))));""")


def record(sh, scope):
    return " ".join(_node(f"""const escapeHtml = String, pctOr = (x) => x == null ? "—" : (x * 100).toFixed(1) + "%", toneOf = () => "";
const recLg = (s) => s.toUpperCase();\n{_fn(REC, "recSelectionHaircut")}
console.log(JSON.stringify(recSelectionHaircut({json.dumps(sh)}, {json.dumps(scope)})));""").split())


def test_every_leagues_figure_is_the_one_its_picks_are_lowered_by():
    leagues = ["nba", "mlb", "nfl", "cfb", "nhl", "cbb"]                  # the last two have no line of their own yet
    said = edge(page(BLOB), leagues)
    for s in leagues:
        want = f"{100 * SF.shift_prob(0.55, SF.live_shift(BLOB, s)):.1f}%"
        assert f"a 55% call is shown as {want} before" in said[s], (s, want, said[s])
    assert "Over 1,052 settled NBA bets we said 52.9% and 49.4% landed" in said["nba"], said["nba"]
    assert "Over 3,735 settled bets in every league we said 51.6% and 49.8% landed" in said["nfl"], said["nfl"]


def test_a_league_refused_the_shared_one_is_told_of_no_correction():
    """Most of the shared sample and refused by its own test: its picks carry our own numbers (selectionfit.borrow_block)."""
    most = dict(BLOB, sports=dict(BLOB["sports"], nfl=fit(3400, .5077, .5032, 0.0, False)))
    assert SF.live_shift(most, "nfl") == 0.0, "the engine lowers nothing there"
    said = edge(page(most), ["nfl", "nba"])
    assert said["nfl"] == "", said
    assert "shown as 52.2%" in said["nba"], "the others keep theirs"
    off = dict(BLOB, pooled=dict(BLOB["pooled"], applied=False), sports={"nfl": BLOB["sports"]["nfl"]})
    assert edge(page(off), ["nfl"]) == {"nfl": ""}, "nothing in force, nothing said"


def test_the_record_says_the_leagues_own_and_calls_it_under_only_where_it_is():
    nba, every = record(page(BLOB), "nba"), record(page(BLOB), None)
    assert "ships as <strong>52.2%</strong> — under the 52.4% a −110 price needs — so its edge" in nba, nba[-1500:]
    assert "ships as <strong>53.6%</strong>, where a −110 price needs 52.4%, so its edge" in every, every[-1500:]
    nfl = record(page(BLOB), "nfl")
    assert "ships as <strong>53.6%</strong>, where" in nfl, "the league that borrows the shared one is told the shared one"


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            f()
            n += 1
            print("ok  ", k)
    print(f"{n} tests passed.")
