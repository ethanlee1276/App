"""What the pages say a pick and a price are is what they are (29 December 2026).

Four lines had stopped being true:

* the Pick of the Day has been each league's likeliest row on its own board since 16 December, by our own numbers
  (engine/likelypotd), and its page, the glossary and the features list still said "priced against a sharp book’s fair,
  never our model alone";
* the features list still said a report makes one parlay of three legs, one of two and one touchdown pair: it makes three
  of each since 28 December;
* the morning alert and the nightly email said every bet is graded at the price we took, over totals that hold parlays,
  which are graded at the price we said to take and have no closing price to be graded against.

(The sign-up page's line about the Pick of the Day, web/js/account.js WF_FEATURES, is under another reservation.)

    python3 tests/test_the_pages_say_what_the_pick_and_the_price_are.py
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

LT = __import__("test_the_live_tab_says_whose_bets_these_are")              # the node harness (a sibling test file)
NIGHT = __import__("test_last_nights_alert_carries_its_parlays_and_sgpx")   # a night with parlays, on disk
from engine import digest, gameparlays, likelypotd, shadowbook              # noqa: E402

POTD = (ROOT / "web" / "js" / "potd.js").read_text(encoding="utf-8")
MORE = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")


def _fn(src: str, name: str) -> str:
    i = src.index(f"function {name}(")
    line = src[i:src.index("\n", i) + 1]
    return line if line.rstrip().endswith("}") else src[i:src.index("\n}\n", i) + 3]


def _lede(leagues) -> str:
    """The Pick of the Day page's first line for a day's cards, as a reader reads it."""
    js = f"""
    {LT._fn("escapeHtml")}
    const PD_ORDER = {json.dumps(["nfl", "cfb", "nba", "cbb", "nhl", "mlb", "wnba", "ufc"])};
    const SPORT_META = {{}}, LEAGUE_LABEL = {{}};
    const pdIsBet = (c) => !!(c && c.pick), pdTally = () => "", plural = (n, w) => n + " " + w;
    const pdCardHTML = () => "", pdWhen = () => "", pdAlertHTML = () => "", icon = () => "", memberLockHTML = () => "";
    {_fn(POTD, "pdName")}
    {_fn(POTD, "pdPageHTML")}
    console.log(JSON.stringify(pdPageHTML({json.dumps({"leagues": leagues})}, {{}}, false)));
    """
    out = LT._node(js)
    line = out[out.index('<p class="pd-lede">'):out.index("</p>")]
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", line)).split())


LIKELY = {"source": "likely", "pick": {"player": "Pascal Siakam", "source": "likely"}}
PRICED = {"pick": {"player": "A fighter", "evidence": "sharp"}}


def test_the_pick_of_the_day_page_says_whose_number_it_is():
    assert likelypotd.OWNER_SWITCH is True, "if this is ever switched off, these lines go back too"
    got = _lede({"nba": LIKELY, "nhl": LIKELY})
    assert got.startswith("One bet a day per league: the pick on its board we think is likeliest to hit, at −200 to +120, "
                          "by our own numbers."), got
    assert "sharp" not in got, got
    assert (shadowbook.POTD_MIN_ODDS, shadowbook.POTD_MAX_ODDS) == (-200, 120), "the prices the line names"
    # The fight card keeps the older rule (likelypotd.LEAGUES), so on a day it has a pick the line says that one apart.
    assert "ufc" not in likelypotd.LEAGUES
    got = _lede({"nba": LIKELY, "ufc": PRICED})
    assert "Today’s UFC pick is chosen by the price instead: the one furthest off a sharp book’s." in got, got
    got = _lede({"nba": PRICED, "ufc": PRICED})
    assert "Today’s NBA and UFC picks are chosen by the price instead" in got, got
    assert "instead" not in _lede({"nba": LIKELY, "ufc": {"off_day": True}}), "a league with no pick is not named"


def test_the_glossary_and_the_features_say_the_same():
    lines = [ln for ln in MORE.splitlines() if ln.strip().startswith('["Pick of the Day"')]
    assert len(lines) == 2, lines
    for ln in lines:
        assert "likeliest to hit" in ln and "never our model alone" not in ln and "priced against a sharp" not in ln, ln


def test_the_features_say_how_many_parlays_a_report_makes():
    (ln,) = [x for x in MORE.splitlines() if x.strip().startswith('["The report’s picks and parlays"')]
    assert "three of two legs, three of three" in ln and "one touchdown" not in ln, ln
    assert (gameparlays.TWO_PER_GAME, gameparlays.THREE_PER_GAME) == (3, 3), "how many of each a report makes"


def test_a_nights_words_tell_a_picks_price_from_a_parlays():
    web = NIGHT._web(head={"everything": NIGHT._everything()}, picks=3)
    try:
        (alert,) = NIGHT._due(web)
        assert alert["body"].endswith("Picks at the price we took, parlays at the price we said to take."), alert["body"]
        mail = digest.nightly(web=web, token="t")
        for part in (mail["text"], html.unescape(mail["html"])):
            assert "every parlay at the price we said to take, not a book's quote" in part, part
            assert "Every pick is journaled at the price it was published at and graded against the close" in part, part
    finally:
        NIGHT._done(web)
    # A night with no parlays has nothing to tell apart, and reads as it did.
    web = NIGHT._web(head={"everything": {"game_parlays": {"curve": []}, "sgpx": {"curve": []}}})
    try:
        (alert,) = NIGHT._due(web)
        assert alert["body"] == "Every pick graded at the price we took it. The record is free to read.", alert["body"]
        text = digest.nightly(web=web, token="t")["text"]
        assert "parlay" not in text and "graded against the close as well as the result" in text, text
    finally:
        NIGHT._done(web)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
