"""The Record's Long Shots part names the kinds of bet it really holds, and says how they came out.

Found 30 December 2026, reading each page's sentences against the code. The heading said "first touchdowns and first
baskets since 31 October, home runs and anytime touchdowns before them", and the note under it "the board's actual PICKS,
one a game at most", three weeks after hockey's goal scorers and the NBA's double-doubles had joined at up to two a game.
It told of a watchlist that "is tracked separately" beside a line calling it closed. And it left the reader to work out
from three percentages and a rule whether these bets win: on that day's record we had said 14.3%, the prices needed 11.9%
and 9.7% hit.

CONTROL: the page before fails all four; so does a kind left out of LS_KINDS, the verdict turned round, a verdict with
nothing graded, a kind named that the file does not hold, and "one a game" put back.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import firsttd, markets, nbadoubles          # noqa: E402
from engine.ledger import LONGSHOT_MARKETS                # noqa: E402
from engine.nhl import scorers                            # noqa: E402

JS = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")

#: The Record file's own `longshots`, read off the site on 30 December 2026 (its lists of rows left out).
FILE = {"settled": 1287, "wins": 125, "losses": 1162, "open": 18, "roi": -0.1737, "net_units": -22.35,
        "units_staked": 128.7, "calibration_n": 1284, "avg_model_prob": 0.1427, "avg_implied_prob": 0.1188,
        "actual_hit_rate": 0.0966, "avg_odds": 1030, "odds_range": [105, 5000], "recent": [],
        "watch": {"graded": 0, "wins": 0, "net_units": 0, "roi": 0.0, "open": 0},
        "by_market": {k: {"w": 1, "l": 2, "net_u": -0.1} for k in
                      ("home_runs", "anytime_td", "first_basket", "first_td", "anytime_goal", "double_double",
                       "triple_double")}}


def _draw(**over) -> str:
    """The section as a reader sees it: its words, tags out."""
    i, j = JS.index("const LS_MARKET_ORDER"), JS.index("function recLongshotSection(ls)")
    body = JS[i:JS.index("\n}\n", j) + 3]
    stubs = """const escapeHtml = String, american = String, icon = () => "", recLg = String, recDay = String, recRowDay = () => "";
const marketWord = (k) => k, toneOf = () => "", panelEmpty = (t) => t;
const recDisclosure = (t, b) => `<details><summary>${t}</summary>${b}</details>`, recTile = (a, b, c) => `<i>${a} ${b} ${c}</i>`;
"""
    js = stubs + body + "process.stdout.write(recLongshotSection(%s));" % json.dumps({**FILE, **over})
    got = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=30)
    assert got.returncode == 0, got.stderr[-800:]
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", got.stdout)).replace(" ,", ",").replace(" .", ".")


def _heading(text: str) -> str:
    return text[:text.index("Never mixed into")]


def test_the_heading_names_every_kind_in_the_file_and_no_other():
    said = _heading(_draw())
    assert "double-doubles, triple-doubles, goal scorers, first touchdowns, first baskets, anytime touchdowns and home runs" \
        in said, said
    two = _heading(_draw(by_market={k: FILE["by_market"][k] for k in ("home_runs", "first_td")}))
    assert "first touchdowns and home runs, in a record of their own" in two and "goal scorers" not in two, two
    one = _heading(_draw(by_market={"anytime_goal": FILE["by_market"]["anytime_goal"]}))
    assert "— goal scorers, in a record" in one, one
    old = _heading(_draw(by_market=None))
    assert "bets that pay a lot and mostly lose" in old and "undefined" not in old, old


def test_every_kind_an_engine_journals_has_its_word():
    kinds = json.loads(subprocess.run(
        ["node", "-"], input=JS[JS.index("const LS_MARKET_ORDER"):JS.index("function recLongshotKinds")]
        + "process.stdout.write(JSON.stringify([LS_MARKET_ORDER, LS_KINDS]));", capture_output=True, text=True).stdout)
    engines = set(LONGSHOT_MARKETS) | set(nbadoubles.MARKETS) | {scorers.MARKET, "first_td"}
    assert engines == set(kinds[0]) == set(kinds[1]), (engines, kinds)
    assert all(markets.words().get(k) for k in engines), "each has its row's word as well"


def test_how_many_a_game_is_not_said_wrong():
    """Hockey and the NBA post up to two a game, so the page may not say one."""
    assert max(firsttd.PER_GAME, scorers.PER_GAME, nbadoubles.PER_GAME) > 1
    text = _draw()
    assert "one a game" not in text and "watchlist" not in text.lower(), text
    assert "Only the picks the board posted count here" in text and "same small 0.1u" in text, text
    held = _draw(watch={"graded": 40, "wins": 5, "net_units": -1.0, "roi": -0.2, "open": 0})
    assert "closed, no longer growing" in held and "5/40" in held.replace(" ", ""), held


def test_the_line_under_it_says_which_way_it_came_out():
    text = _draw()
    assert re.search(r"Over 1,284 graded we said 14\.3% on average, the prices needed 11\.9%, and 9\.7% hit\. "
                     r"They have hit less often than their prices needed, so these have not beaten the books\.", text), text
    good = _draw(actual_hit_rate=0.131)
    assert "and 13.1% hit. They have hit more often than their prices needed." in good and "not beaten" not in good, good
    none = _draw(calibration_n=0, avg_model_prob=None, avg_implied_prob=None, actual_hit_rate=None)
    assert "their prices needed" not in none and "NaN" not in none, none


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for f in fns:
        f()
        print("ok  ", f.__name__)
    print(f"{len(fns)} tests passed.")
