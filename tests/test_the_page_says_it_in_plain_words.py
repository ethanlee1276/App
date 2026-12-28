"""Five lines that read like the machine's own notes, said plainly (28 December 2026).

"matchup moved our number +0% — not enough to call", "the fast scoreboard loop is not running", "No pick today: the one
board is empty", "WHERE THE MONEY IS GOING % OF MONEY", and a coin's "Loading the indicator board…" that stayed for good
when the coin's file did not come. (The scoreboard line is held by tests/test_live_feed_why.py.)
Standard library only."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
APP = (ROOT / "web/js/app.js").read_text(encoding="utf-8")
CRYPTO = (ROOT / "web/js/crypto.js").read_text(encoding="utf-8")
DETAIL = (ROOT / "web/js/detail.js").read_text(encoding="utf-8")


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 3]


def _node(js):
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


def test_a_matchup_that_moves_nothing_says_so():
    from engine import likelyboard as LB
    row = {"player": "A", "market": "receptions", "side": "over"}
    say = lambda m, why="": LB._model_matchup(row, {("A", "receptions"): (m, why)})
    assert say(1.0) == (None, "the matchup does not move our number"), say(1.0)
    assert say(0.996, "NYJ allow 7.4 catches") == (None, "the matchup does not move our number (NYJ allow 7.4 catches)")
    assert say(1.02)[1].endswith("moved our number +2% — not enough to call"), "a small move is still said"
    assert say(1.07)[0] is True and say(0.93)[0] is False, "the check itself is unchanged"


def test_it_is_not_a_cards_one_reason_either():
    rows = [{"check_notes": {"matchup": "the matchup does not move our number (x)"}},
            {"check_notes": {"matchup": "matchup moved our number +0% — not enough to call"}},   # a board built before
            {"check_notes": {"matchup": "matchup moved our number -0% (x) — not enough to call"}},
            {"check_notes": {"matchup": "matchup moved our number +10% (x)"}}]
    out = _node("function escapeHtml(s){return String(s)}\n" + _fn(APP, "obWhyLine")
                + f"\nconsole.log(JSON.stringify({json.dumps(rows)}.map(obWhyLine)));")
    assert out[:3] == ["", "", ""], out
    assert "+10%" in out[3], out[3]


def test_an_empty_board_is_nothing_on_the_board_yet():
    assert '.replace("the one board is empty", "nothing is on the board yet")' in APP
    from engine import shadowbook
    src = Path(shadowbook.__file__).read_text(encoding="utf-8")
    assert '"the one board is empty"' in src, "the engine's words changed: the page's replacement has nothing to do"


def test_the_money_label_and_its_unit_are_two_things():
    assert 'Where the money is going <span class="mini">· % of money</span>' in DETAIL


def test_a_coin_whose_file_did_not_come_says_so_and_can_be_asked_again():
    c = {"id": "x", "name": "Coin", "kind": "coin", "chart": True}
    out = _node("function cxEsc(s){return String(s)}\n" + _fn(CRYPTO, "cxTechHTML")
                + f"\nconst c = {json.dumps(c)};\nconsole.log(JSON.stringify([cxTechHTML(null, c), cxTechHTML(null, c, true)]));")
    assert "Loading the indicator board" in out[0] and "data-cx-again" not in out[0]
    assert "Loading" not in out[1] and "did not load" in out[1] and ">Try again</button>" in out[1], out[1]
    load = CRYPTO[CRYPTO.index("async function cxLoadCoin("):]
    load = load[:load.index("\n}\n")]
    assert "cxTechHTML(doc || (c.chart ? null : {}), c, true)" in load
    assert "again.onclick = () =>" in load and "cxLoadCoin(host, c); };" in load, "the button asks again"


if __name__ == "__main__":
    fails = 0
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        try:
            fn()
        except (AssertionError, ValueError) as e:
            fails += 1
            print(f"FAIL {name}: {e}")
    print(f"{len(tests)} tests, {fails} failed" if fails else f"{len(tests)} tests passed.")
    sys.exit(1 if fails else 0)
