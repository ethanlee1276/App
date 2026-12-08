"""The Methodology page's What's new shows its newest eight changes; the rest wait behind one button (8 December 2026).

Ethan: "make sure there's no other confusing pages or crowded pages or cluttered pages with cluttered information.
Everything needs to be organized, easy to read, easy to navigate". Forty changes ran 16,000 of the page's 20,000 px on
a phone. And the Features page names where the Record page's rooms live now, its More tab.

Run directly: `python3 tests/test_the_newest_changes_lead_and_the_rest_wait.py`
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MORE = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")


def _fn(name):
    i = MORE.index(f"function {name}(")
    return MORE[i:MORE.index("\n}\n", i) + 3]


def test_eight_changes_and_a_button_for_the_rest():
    fn = _fn("renderChangelog")
    assert "const rows = entries.slice(0, 40).map((e) => `" in fn, "still the newest forty in the page"
    assert "const shown = 8;" in fn
    assert '<div class="cl-more" hidden>${rows.slice(shown).join("")}</div>' in fn
    assert "Show ${rows.length - shown} earlier changes" in fn
    assert 'host.querySelector(".cl-more").hidden = false; more.remove();' in fn, "the button opens the rest"


def test_the_features_page_says_where_the_records_rooms_live():
    receipts = MORE[MORE.index('["The receipts", '):]
    receipts = receipts[:receipts.index("]]],")]
    for name in ("By product", "Calibration", "What it learned", "Model vs market"):
        i = receipts.index(f'["{name}", "')
        assert "On the Record page’s More tab." in receipts[i:receipts.index("\n", i)], name
    i = receipts.index('[["Record", "')
    assert "a tab for each record" in receipts[i:receipts.index("\n", i)]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
