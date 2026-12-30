"""Three sentences on the Edge page had stopped being true (web/js/app.js; 30 December 2026).

* The NFL board said of its yardage and catches props "so far none has cleared" the bar. It was true in September; 295
  catches bets were staked from week 4 to week 16. The note counts the rows in front of it now.
* "Tracked signals tonight" tagged every league's long shots "HR" and quoted the home-run tier's first 214 bets, +11%.
  The NFL's are first touchdowns and the NBA's triple-doubles, and that tier's 521 to the end of September are 5.5 units
  down. The row says what it is and how this league's own long shots have done.
* The quality chip said "Below 70 is never a bet" and named football's weights in every league: baseball's bar is 66 and
  its weights are its own.

The bars and the weights are read from the engine here, so a change there that forgets the page fails.
A fifth, the same day: a sharp pick that came without its reason was called "backtested +13.5%", a baseball replay's.
A sixth: two sentences sent a reader to "the Recommended page", which the menu calls Dashboard.
CONTROL: the page before fails all six; so do a note that always says none, one that counts touchdowns, a record taken
from another league, and either bar typed wrong."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _cut(start, end):
    i = APP.index(start)
    return APP[i:APP.index(end, i) + len(end)]


def _node(js):
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_the_nfl_note_counts_the_props_in_front_of_it():
    row = lambda tier, clears: {"tier": tier, "clears": clears}           # noqa: E731
    cases = [[row(1, True), row(1, True), row(2, False), row(3, True), {"market": "Game lines"}],
             [row(1, False), row(2, False)], [row(2, True), row(1, False)], [row(3, True)], []]
    got = _node(_cut("function nflYardageNote(", "\n}\n") + "const out = " + json.dumps(cases)
                + ".map((r) => nflYardageNote(r).replace(/\\s+/g, ' ')); process.stdout.write(JSON.stringify(out));")
    assert "2 of the 3 here clear it." in got[0], got[0]                 # a touchdown and a game line are not counted
    assert "None of the 2 here clears it." in got[1], got[1]
    assert "1 of the 2 here clears it." in got[2], got[2]
    assert got[3] == got[4] == "", "no yardage or catches on the list: nothing to say"
    from engine.quality import TIER_MIN_EDGE
    assert all(f"{TIER_MIN_EDGE[1] * 100:g}–{TIER_MIN_EDGE[2] * 100:g}% bar" in g and "ranked on Most Likely" in g for g in got[:3])
    assert "none has cleared" not in APP.replace("The note said \"so far none has cleared it\"", ""), "it claimed what it can count"
    assert '${state.sport === "nfl" ? nflYardageNote(rows) : ""}' in APP
    row = _cut("function edgePropRow(", "\n}\n")
    assert "tier: r.tier, clears: !!r.recommended," in row, "cleared is the build's own word, not the reader's sliders"


def _signals(sport, shots):
    loop = _cut("  const ls = ((rec.longshots || {})", "\n  }\n")
    rec = {"longshots": {"by_sport": {"nfl": {"n": 204, "w": 24, "net_u": 1.16}, "nba": {"n": 500, "w": 33, "net_u": -10.38}}}}
    return _node("""const american = (v) => (v > 0 ? "+" : "") + v, pct = (p) => `${Math.round(p * 100)}%%`, signals = [];
const trueMinus = (s) => String(s).replace(/-/g, "\\u2212");
const state = { sport: %s }, rec = %s, sig = { hr: %s };
%s
process.stdout.write(JSON.stringify(signals));""" % (json.dumps(sport), json.dumps(rec), json.dumps(shots), loop))


def test_a_long_shot_is_called_one_and_carries_its_own_leagues_record():
    td = {"player": "A Back", "market_label": "First touchdown", "odds": 550, "book": "FanDuel", "model_prob": .19}
    [s] = _signals("nfl", [td])
    assert s["tag"] == "LONG" and s["label"] == "A Back — First touchdown +550 (FanDuel)", s
    assert s["why"] == "a long shot, kept in its own record, 24 of 204 hit so far (+1.2u) · never a headline pick", s
    assert "33 of 500 hit so far (−10.4u)" in _signals("nba", [td])[0]["why"]
    assert _signals("cbb", [td])[0]["why"] == "a long shot, kept in its own record · never a headline pick", "no record yet: none said"
    assert "strict HR tier" not in APP


def test_the_quality_chip_names_this_leagues_weights_and_bar():
    from engine.mlb.quality import MLB_QUALITY_FLOOR
    from engine.quality import GRADE_BANDS
    fn = _cut("function qualityChip(", "\n}\n")
    got = _node("const state = {};\n" + fn + """
process.stdout.write(JSON.stringify(["nfl", "cfb", "mlb"].map((s) => { state.sport = s; return qualityChip({ quality: 84 }); })));""")
    for html, bar in zip(got, (GRADE_BANDS[-1][1], GRADE_BANDS[-1][1], MLB_QUALITY_FLOOR)):
        assert f"Below {bar:g} is never a bet." in html and "Q 84/100" in html, html
        assert sum(int(x) for x in re.findall(r"(\d+)%", html)) == 100, html
    assert "usage stability 15%" in got[0] and got[0] == got[1] and "the lineup 15%" in got[2] and "stability" not in got[2]


def test_baseballs_census_names_baseballs_bar():
    from engine.mlb.quality import MLB_QUALITY_FLOOR
    assert f'quality_under_70: "quality grade under {MLB_QUALITY_FLOOR:g}"' in APP
    assert "quality_under_70" not in (ROOT / "engine" / "pipeline.py").read_text(encoding="utf-8"), "football counts its own way"


def test_a_sharp_pick_without_its_reason_quotes_no_replay():
    """"backtested +13.5% against real closes" was one replay of baseball's 2025 lines (engine/lineledger.py), said of a
    pick in any league."""
    loop = _cut("  for (const b of sig.sharpBets) {", "\n  }\n")
    got = _node("""const picks = [], american = String, signedPct = String, betMark = () => "", whenLabel = () => "";
const sig = { sharpBets: [{ headline: "A", matchup: "B" }, { headline: "C", matchup: "D", reasons: ["x", "Sharp anchor: -120 there"] }] };
""" + loop + """
process.stdout.write(JSON.stringify(picks.map((p) => p.why)));""")
    assert got[1] == "Sharp anchor: -120 there", "the pick's own numbers when it carries them"
    assert "sharpest book" in got[0] and not re.search(r"[\d%]", got[0]), got[0]


def test_no_page_calls_home_by_its_old_name():
    """The Dashboard was "the Recommended page" and its bar "the Recommended bar"; the menu has said Dashboard for months,
    so a reader sent to either looked for a page that is not there."""
    menu = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    label = re.search(r'data-view="recommended"[^>]*>(.*?)</button>', menu, re.S).group(1)
    assert "Dashboard" in label, "the page was renamed: the two sentences in app.js name it too"
    said = re.sub(r"/\*.*?\*/|^\s*//[^\n]*", "", APP, flags=re.S | re.M)
    assert "Recommended page" not in said and "Recommended bar" not in said
    assert "on the Dashboard.${!watch.length" in APP and "don’t clear the bar for a pick" in APP


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            f()
            n += 1
            print("ok  ", k)
    print(f"{n} tests passed.")
