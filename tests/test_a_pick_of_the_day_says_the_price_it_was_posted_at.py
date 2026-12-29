"""A Pick of the Day whose price has moved says the price it was posted at (engine/potd._posted; js/potd.js, js/app.js).

29 December 2026, the live page: hockey's pick stood at -225, past the rule's own -200 limit, and the college one and
the basketball one had moved too. The card carries today's price on purpose and the record counts the morning's, and
nothing told a reader there were two. The card says both now, with which is better; and the picture a reader shares,
whose foot says "journaled at this price", prints the price it was journaled at.

CONTROL: on the code before it every test fails (no `posted_odds`, no note, the picture at today's price); with the two
prices swapped, "better" and "worse" swapped, or the note left on a graded card, the test that names it fails."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import ledger, potd  # noqa: E402

JS = (ROOT / "web" / "js" / "potd.js").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
ROW = {"kind": "prop", "player": "A Skater", "team": "ANA", "opponent": "TOR", "market": "points", "side": "OVER",
       "line": .5, "odds": -225, "book": "DraftKings", "model_prob": .64, "fair_prob": .64}


def _relock(now, was, on_board=True):
    row = dict(ROW, odds=now)
    key = ledger.potd_row_key(row)
    journal = {**{k: row[k] for k in ("player", "market", "side", "line", "book", "model_prob")}, "odds": was,
               "locked_grade": ledger.LIKELY_POTD_GRADE}
    return potd.relock({"sport": "nhl", "source": "likely", "pick": None}, [row] if on_board else [], key, journal)


def test_a_moved_price_is_said_with_the_price_the_record_counts():
    pick = _relock(-225, -190)["pick"]
    assert pick["odds"] == -225 and pick["posted_odds"] == -190 and pick["posted_book"] == "DraftKings"
    assert pick["posted_note"] == "Posted at \u2212190 at DraftKings, and the record counts that price."
    assert pick["posted_now"] == " It is \u2212225 now, a worse price."
    assert _relock(-150, -190)["pick"]["posted_now"].endswith("It is \u2212150 now, a better price.")
    assert "Posted at +110" in _relock(-105, 110)["pick"]["posted_note"]


def test_a_price_that_has_not_moved_says_nothing_and_a_card_off_the_board_already_wears_its_own():
    still = _relock(-190, -190)["pick"]
    assert still["posted_odds"] == -190 and "posted_note" not in still
    gone = _relock(-225, -190, on_board=False)["pick"]
    assert gone["odds"] == -190 and gone["off_board"] and "posted_note" not in gone


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}", i) + 2]


def test_the_page_prints_it_until_the_pick_is_graded_and_the_picture_wears_the_posted_price():
    assert 'const relockNote = pick.posted_note ? pick.posted_note + (started ? "" : pick.posted_now) : got.relocked' in APP, "the league page's card"
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return
    pick = _relock(-225, -190)["pick"]
    js = "\n".join(["const escapeHtml = String, escapeAttr = String, american = String, MINUS = '-';",
                    "const document = {createElement: () => ({set innerHTML(v) { this.value = v; }})};",
                    "const pdTeamName = (s, t) => t, pdMark = () => '', potdBetText = () => 'A Skater Over 0.5 Points', betItHTML = () => '';",
                    "const pdName = () => 'NHL', oddsTxt = String;", _fn(APP, "obImplied"), _fn(JS, "pdRingHTML"), _fn(JS, "pdBetHTML"), _fn(JS, "pdShareData"),
                    f"const pick = {json.dumps(pick)};",
                    "const d = pdShareData({pick, date: '2026-12-29'}, 'nhl', {});",
                    "console.log(JSON.stringify([pdBetHTML({pick}, 'nhl'), pdBetHTML({pick, result: {status: 'won'}}, 'nhl'), d.odds, d.facts,",
                    "  (globalThis.potdStarted = () => true, pdBetHTML({pick}, 'nhl'))]))"])
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-500:]
    before, graded, odds, facts, playing = json.loads(out.stdout)
    assert pick["posted_note"] + pick["posted_now"] in before and "Posted at" not in graded
    assert pick["posted_note"] in playing and " now, " not in playing, "nobody can have today's price once the game is on"
    assert odds == "-190 · DraftKings" and ["Implied", "66%"] in facts, (odds, facts)


if __name__ == "__main__":
    ran = fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            ran += 1
            try:
                fn()
            except (AssertionError, KeyError, ValueError) as e:
                fails += 1
                print("FAIL", name, str(e)[:300])
    print(f"{ran} tests, {fails} failed" if fails else f"{ran} tests passed.")
    raise SystemExit(1 if fails else 0)
