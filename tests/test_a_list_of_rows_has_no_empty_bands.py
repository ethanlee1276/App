"""A list's rows touch: the card's own 14 px does not stand between them (29 December 2026).

A `.card` is a column with a 14 px gap, right for a heading and a paragraph and wrong for a list: every row of the
standings, the week's fantasy players, the injuries and the roster moves already carries its own room above and below, so
each stood 14 px further from the next than its own rule says. Measured on a 390 px phone: an injuries row 56 px tall
every 70, a roster move 39 every 53; the week's 30 fantasy rows were 406 px longer.

    python3 tests/test_a_list_of_rows_has_no_empty_bands.py
"""
import re
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"
#: Where each list of rows is drawn: the class on its card, and the sheet that says how it stands.
LISTS = [("inj-list", "css/styles.css", "js/more.js"), ("ffr-list", "css/fantasy.css", "js/fantasyweek.js"),
         ("std-card", "css/more.css", "js/more.js")]


def test_the_card_still_has_the_gap_these_undo():
    css = (WEB / "css" / "styles.css").read_text(encoding="utf-8")
    card = re.search(r"^\.card \{(.*?)\}", css, re.M | re.S).group(1)
    assert "flex-direction: column" in card and "gap: 14px" in card, "if the card has none, neither do these need theirs"


def test_every_list_of_rows_closes_it():
    for cls, sheet, script in LISTS:
        rules = re.findall(rf"^\.{cls} \{{([^}}]*)\}}", (WEB / sheet).read_text(encoding="utf-8"), re.M)
        assert any(re.search(r"(^|[;\s])gap: 0;", r) for r in rules), (cls, rules)
        assert re.search(rf'class="card[^"]*\b{cls}\b', (WEB / script).read_text(encoding="utf-8")), (cls, "drawn nowhere")


def test_the_roster_moves_close_it_too():
    js = (WEB / "js" / "more.js").read_text(encoding="utf-8")
    fn = js[js.index("function transactionsHTML("):]
    card = re.search(r'<div class="card" style="([^"]*)">\s*\$\{moves', fn[:fn.index("\n}\n")]).group(1)
    assert "gap:0" in card.replace(" ", "").split(";"), card


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
    sys.exit(0)
