"""A Likely Pick of the Day says its chance is ours and where it came from (web/js/app.js potdLikelyWhy, web/js/potd.js;
16 December 2026).

Once the Likely Pick of the Day is each league's Pick of the Day (engine/likelypotd), the card's pick is the one board's
first row priced -200 to +120 at FanDuel or DraftKings, and its chance is the board's own, measured on its record. The
cards said only two things until now: a sharp book's fair, or, for a game line no sharp book quotes, "We do not name a
day after our own number alone". Neither is true of a Likely pick. So its line leads with our chance, names its tier
on the Most Likely board, and gives the price's own chance beside it; the share card's fact is "Our chance"; and a
game line's card reads as it did.

    python3 tests/test_the_likely_pick_of_the_day_says_whose_chance_it_is.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

LT = __import__("test_the_live_tab_says_whose_bets_these_are")    # the node harness (a sibling test file)
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
POTD = (ROOT / "web" / "js" / "potd.js").read_text(encoding="utf-8")
VISUALS = (ROOT / "web" / "js" / "visuals.js").read_text(encoding="utf-8")

LIKELY = {"player": "Pascal Siakam", "team": "IND", "market": "pts", "market_label": "Points", "side": "OVER",
          "line": 20.5, "odds": 110, "book": "DraftKings", "model_prob": 0.62, "price_implied": 0.4762,
          "fair_prob": 0.62, "evidence": "model", "source": "likely", "tier_label": "Strong"}
SHARP = {"player": "IND", "team": "IND", "opponent": "BOS", "market": "moneyline", "side": "OVER", "line": 0.5,
         "odds": -138, "book": "FanDuel", "model_prob": None, "price_implied": 0.58, "fair_prob": 0.61,
         "evidence": "sharp"}


def _fn_in(src: str, name: str) -> str:
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 3]


def _why(pick, card=None, style=None):
    js = f"""
    {LT._fn("escapeHtml")}
    {LT._fn("potdLikelyWhy")}
    console.log(JSON.stringify(potdLikelyWhy({json.dumps(pick)}, {json.dumps(card)}, {json.dumps(style)})));
    """
    return LT._node(js)


def _page(card, sport="nba"):
    """The Pick of the Day page's bet block for ``card``, with the page's own helpers and the shared ones stubbed."""
    js = f"""
    {LT._fn("escapeHtml")}
    {_fn_in(VISUALS, "escapeAttr")}
    {LT._fn("potdLikelyWhy")}
    const american = (o) => (o > 0 ? "+" : "") + o;
    const potdBetText = (p) => "BET:" + p.player;
    const betItHTML = () => "<button>Bet it</button>";
    const pdMark = () => "";
    const pdTeamName = (s, a) => String(a || "");
    const potdStarted = () => false;
    const MINUS = "\\u2212";
    {POTD[POTD.index("const PD_WITNESS = "):POTD.index(";", POTD.index("const PD_WITNESS = ")) + 1]}
    {_fn_in(POTD, "pdRingHTML")}
    {_fn_in(POTD, "pdBetHTML")}
    console.log(JSON.stringify(pdBetHTML({json.dumps(card)}, {json.dumps(sport)})));
    """
    return LT._node(js)


def test_the_line_leads_with_our_chance_and_names_the_board():
    got = _why(LIKELY)
    assert got == "<b>62%</b> our chance · Strong on the Most Likely board · this price implies 48%", got
    styled = _why(LIKELY, None, "color:var(--text)")
    assert styled.startswith('<b style="color:var(--text)">62%</b> our chance'), styled


def test_a_pick_read_back_from_the_journal_is_still_the_likely_pick():
    """A pick shown from its lock carries no tier and may not carry the mark; the card it sits on does."""
    bare = {k: v for k, v in LIKELY.items() if k not in ("source", "tier_label")}
    got = _why(bare, {"source": "likely"})
    assert got == "<b>62%</b> our chance · the Most Likely board’s pick · this price implies 48%", got


def test_any_other_pick_draws_nothing_here():
    assert _why(SHARP) == "" and _why(SHARP, {"source": None}) == ""
    assert _why({**LIKELY, "model_prob": None}) == "", "no chance of ours, no line"


def test_the_tier_is_escaped():
    got = _why({**LIKELY, "tier_label": "<i>Top</i>"})
    assert "&lt;i&gt;Top&lt;/i&gt;" in got and "<i>" not in got, got


def test_the_page_draws_it_and_a_game_lines_card_reads_as_it_did():
    likely = _page({"source": "likely", "pick": LIKELY})
    assert '<p class="pd-fair"><b>62%</b> our chance · Strong on the Most Likely board' in likely, likely
    assert "Bet it" in likely
    sharp = _page({"pick": SHARP})
    assert '<p class="pd-fair"><b>61%</b> the sharp book’s fair · this price implies 58%</p>' in sharp, sharp
    assert "our chance" not in sharp


def test_the_home_card_and_the_share_card_use_it():
    home = APP[APP.index("async function renderPickOfTheDay("):]
    home = home[:home.index("\n}\n")]
    assert 'potdLikelyWhy(pick, got, "color:var(--text)")' in home
    i, j = home.index("${likelyWhy ? `"), home.index("No sharp book is quoting this market")
    assert i < j, "the Likely line is asked before the model-only line"
    share = _fn_in(POTD, "pdShareData")
    assert '["Our chance"' in share and share.index('["Our chance"') < share.index('["Fair"'), share


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
