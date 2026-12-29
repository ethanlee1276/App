"""A pick card on an upright iPad keeps its number beside the face, and its chance in the middle of its ring.

28 December 2026, at 820 px: the price stood alone in the rank's column and made it 129 px wide, so "#1" was by itself at
the card's left and the face began 113 px on; and the ring's "63%" and "TOP" were pushed to its top and its foot. The
price spans two columns now, and the ring holds its two lines in its middle; a tag is as wide as its words.
CONTROL: both tests fail on the code before it.
With QB_BROWSER_TESTS=1 the last test draws the card at 820, 390 and 844x390 and measures it."""
import os
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "web" / "css" / "styles.css").read_text(encoding="utf-8")
NC = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)


def test_an_upright_ipad_wears_the_wide_screens_card():
    """29 December 2026: the price and the ring stood on a third row of their own there, 336 px a card at 820 px wide
    where a 1,000 px screen's card was 209. The wide card's two rows start at an iPad's width now; a phone on its side
    (under 501 px tall) keeps the phone's."""
    wide = re.search(r"@media \(min-width: 901px\), \(min-width: 761px\) and \(min-height: 501px\) \{\s*\.ob-card \{([^}]*)\}", NC).group(1)
    assert '"rank who odds ring door" "rank checks odds ring door"' in wide
    assert "odds odds ring door" not in NC, "the price on a third row"


def test_a_desktops_card_gives_its_words_the_width():
    """29 December 2026: at 1,280 px a card is 740 px wide and "View details" and the chart door, which open the same page,
    stood beside the price and the ring: "Over 59.5 Rush + Rec Yards" had about 170 px and wrapped. One door now, under the
    price; five picks are 1,392 px where they were 1,905."""
    m = re.search(r"@media \(min-width: 1280px\) \{\s*\.ob-card \{([^}]*)\}(.*?)\n\}", NC, re.S)
    assert '"rank who odds ring" "rank checks view view"' in m.group(1)
    assert ".ob-door { display: none; }" in m.group(2)
    assert NC.index(m.group(0)) > NC.index('"rank who odds ring door"'), "it comes after the narrower card's rule"
    assert "@media (max-width: 1279px) { .ob-view { display: none; } }" in NC, "and the narrower card keeps the chart door"


def test_a_phone_can_switch_to_by_game():
    """The view's two buttons stood after the four tiers in a row that scrolls sideways, off a phone's screen. "By game" is
    the row's first button there, and a second tap goes back."""
    phone = NC[NC.index(".ob-bar .ob-summary, .ob-bar .ob-controls { flex: none; }"):][:400]
    assert ".ob-bar .ob-controls { order: -1; }" in phone and '.ob-view-btn[data-ob-view="best"] { display: none; }' in phone
    js = (Path(__file__).resolve().parents[1] / "web" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'state.obView = state.obView === b.dataset.obView ? "best" : b.dataset.obView;' in js
    assert 'aria-pressed="${view === "game"}" data-ob-view="game">By game' in js


def test_the_ring_centres_its_two_lines_and_a_tag_fits_its_words():
    ring = re.search(r"\n\.ob-ring \{([^}]*)\}", NC).group(1)
    assert "place-content: center;" in ring and "text-align: center;" in ring
    assert ".ob-what > .ml-tag { align-self: flex-start; }" in NC


def test_the_card_measured_in_a_browser():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: QB_BROWSER_TESTS=1 draws it)")
        return
    from playwright.sync_api import sync_playwright
    body = ('<div class="one-board"><div class="ob-card tier-top"><span class="ob-rank">#1</span>'
            '<div class="ob-who"><i class="face" style="width:52px;height:52px"></i><div class="ob-what"><b>A name</b>'
            '<span class="ml-tag t">Good matchup</span></div></div><div class="ob-checkcol" style="grid-area:checks">checks</div>'
            '<div class="ob-odds" style="grid-area:odds"><b>-230</b><small>take at -167 or better</small></div>'
            '<div class="ob-ring tier-top" style="grid-area:ring"><b>63%</b><small>TOP</small></div></div></div>')
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in ((820, 1180), (390, 844), (844, 390)):
            page = b.new_page(viewport={"width": w, "height": h})
            page.set_content(f"<style>{CSS}</style>{body}")
            m = page.evaluate("""() => { const r = (s) => document.querySelector(s).getBoundingClientRect(), k = r('.ob-ring'),
              a = r('.ob-ring b'), c = r('.ob-ring small'), t = r('.ml-tag');
              return { gap: r('.ob-who').left - r('.ob-rank').right, off: (a.top + c.bottom) / 2 - (k.top + k.bottom) / 2,
                between: c.top - a.bottom, shown: c.height > 0, tag: t.width, what: r('.ob-what').width }; }""")
            if w == 820:
                assert m["gap"] < 40, m
            if m["shown"]:                      # a phone's smaller ring leaves "TOP" out
                assert abs(m["off"]) < 2 and m["between"] < 3, (w, m)
            page.close()
        b.close()


if __name__ == "__main__":
    ran = fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            ran += 1
            try:
                fn()
            except (AssertionError, AttributeError, StopIteration, ValueError) as e:
                fails += 1
                print("FAIL", name, str(e)[:200])
    print(f"{ran} tests, {fails} failed" if fails else f"{ran} tests passed.")
    raise SystemExit(1 if fails else 0)
