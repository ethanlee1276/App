"""Each coin's daily report (engine/cryptoreport.py) and the outlook's live record (engine/cryptooutlook.log_lines,
live_record): the owner, 15 December 2026 — "a quote-unquote game report or report for each coin that can refresh
every single day with a new report ... where we think a coin's going ... that day, that week, that month, that year".

What is held here, offline:
  * the report leans only where the outlook's walk-forward record has earned it, by a margin; elsewhere it says the
    chance is about the usual, and the year — thin by construction — never leans;
  * Bitcoin's history (Mayer 2.4 and 0.8, the 200-week line under cycle lows, the Pi cycle) is said of Bitcoin only;
  * every sentence comes from a number handed in — no buy, no sell, no straight apostrophes in the page's words;
  * "since yesterday" says what moved, or that nothing did;
  * the live record grades only what was logged, on the close the horizon names, and counts the report's leans
    apart from the raw chance.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import cryptooutlook as O                 # noqa: E402
from engine import cryptoreport as P                  # noqa: E402

DAY = 86400
AS_OF = 1_765_756_800                                 # 15 December 2025 00:00 UTC (a candle's start)

GOOD = {"by_h": {"1": {"skill": 0.002}, "7": {"skill": 0.01}, "30": {"skill": 0.02},
                 "365": {"skill": 0.03, "thin": True}}}
NONE = {"by_h": {"1": {"skill": -0.001}, "7": {"skill": 0.0}, "30": {"skill": -0.01}, "365": {"skill": 0.2}}}


def _outlook(p7=0.58, p30=0.40, p1=0.51, p365=0.7):
    rng = {"lo90": 90.0, "lo50": 96.0, "mid": 100.0, "hi50": 104.0, "hi90": 110.0}
    return {"as_of": AS_OF, "price": 100.0, "score": 4, "btc_up": True,
            "h": {"1": {"p": p1, "n": 9000, "base": 0.51, **rng}, "7": {"p": p7, "n": 8800, "base": 0.52, **rng},
                  "30": {"p": p30, "n": 8000, "base": 0.53, **rng}, "365": {"p": p365, "n": 5000, "base": 0.55,
                                                                           "years": 6}}}


READ = {"lean": "up", "label": "Trending up", "as_of": AS_OF,
        "reasons": [{"key": "price_200", "up": True, "text": "Above its 200-day average ($80.00) for 41 days"},
                    {"key": "cross", "up": True, "text": "The 50-day average has been above the 200-day"},
                    {"key": "price_20", "up": True, "text": "Above its 20-day average"},
                    {"key": "macd", "up": True, "text": "MACD above its signal line"},
                    {"key": "rsi", "up": False, "text": "RSI 48 (under 50)"},
                    {"key": "month", "up": True, "text": "Up 6.0% over 30 days"}],
        "levels": {"high_30": 108.0, "low_30": 92.0, "high_90": 120.0, "low_90": 85.0}}
TECH = {"label": "Bullish", "rating": 0.3,
        "ma": {"label": "Strongly bullish", "bull": 13, "bear": 2, "neutral": 0},
        "osc": {"label": "Neutral", "bull": 1, "bear": 1, "neutral": 8}}
CYCLE = {"wma200": 31.25, "wma200_x": 3.2, "mayer": 2.6, "mayer_pct": 0.97,
         "bull_band": {"sma20w": 90.0, "ema21w": 92.0, "where": "above"},
         "pi_cycle": {"crossed": True, "gap": 0.01},
         "power_law": {"fair": 80.0, "low": 50.0, "high": 130.0, "x": 1.25},
         "halving": {"since_days": 605, "next_days": 860, "last": 1713571200,
                     "cycles": [{"days": 526, "done": True}, {"days": 547, "done": True}, {"days": 534, "done": False}]}}


def test_it_leans_only_where_the_record_earned_it():
    out = P.report({"id": "x", "name": "Coin X"}, READ, TECH, None, _outlook(), GOOD)
    tiles = {t["h"]: t for t in out["horizons"]}
    assert [t["label"] for t in out["horizons"]] == ["Today", "This week", "This month", "This year"]
    assert tiles["7"]["lean"] == "up" and tiles["7"]["words"] == "Likelier higher: 58%"
    assert tiles["30"]["lean"] == "down" and tiles["30"]["words"] == "Likelier lower: 60%"
    assert tiles["1"]["lean"] == "even"                       # 51% against 51%: inside the margin
    assert tiles["365"]["lean"] == "even"                     # the year is thin: never a lean
    assert out["headline"] == "Coin X: trending up; the week ahead likelier higher"
    assert tiles["365"]["words"] == "70% higher (usual 55%), thin history"
    # The same numbers under a record with no skill: no horizon leans, and each says why.
    flat = P.report({"id": "x", "name": "Coin X"}, READ, TECH, None, _outlook(), NONE)
    assert {t["lean"] for t in flat["horizons"]} == {"even"}
    assert flat["headline"] == "Coin X: trending up; the week ahead 58% higher against a usual 52%, not yet proven"
    words = {t["h"]: t["words"] for t in flat["horizons"]}
    assert words["1"] == "About the usual: 51% higher" and words["7"] == "58% higher (usual 52%), not yet proven"
    near = P.report({"id": "x", "name": "Coin X"}, READ, TECH, None, _outlook(p7=0.53), GOOD)
    assert near["headline"].endswith("the week ahead about the usual (53% higher)")
    assert P.report({"id": "x"}, None, None, None, None, GOOD) is None


def test_bitcoins_history_is_said_of_bitcoin_only():
    btc = " ".join(P.report({"id": "bitcoin", "name": "Bitcoin"}, READ, TECH, CYCLE, _outlook(), GOOD)["lines"])
    alt = " ".join(P.report({"id": "x", "name": "Coin X"}, READ, TECH, CYCLE, _outlook(), GOOD)["lines"])
    for said in ("Over 2.4 has marked Bitcoin’s overheated tops", "Pi cycle lines have crossed",
                 "far above it, where its cycle tops have come"):
        assert said in btc and said not in alt, said
    assert "the high came 526 and 547 days after the halving" in btc
    assert "this cycle’s highest close so far came on day 534" in btc
    assert "Mayer multiple 2.60" in alt and "higher than on 97% of the days held" in alt
    assert "Above the bull-market support band" in alt


def test_every_word_is_measured_and_none_is_advice():
    out = P.report({"id": "bitcoin", "name": "Bitcoin"}, READ, TECH, CYCLE, _outlook(), GOOD,
                   market={"fng": {"value": 22, "label": "Extreme fear"}, "btc_up": False,
                           "altseason": {"index": 18, "label": "Bitcoin season"}})
    text = " ".join([out["headline"]] + out["lines"] + [t["words"] for t in out["horizons"]])
    assert not re.search(r"\b(buy|sell|guaranteed|will rise|will fall)\b", text, re.I), text
    assert "'" not in text, text
    assert "4 of 6 chart signals" not in text and "5 of 6 chart signals point up" in text
    assert "a higher price a week later 58% of the time, on 8,800 such days" in text
    assert "support near $92.00 and $85.00" in text and "resistance near $108.00 and $120.00" in text
    assert "Fear & Greed 22 (Extreme fear)" in text and "altcoin season index 18 (Bitcoin season)" in text
    assert out["date"] == "2025-12-16" and out["as_of"] == AS_OF


def test_since_yesterday_says_what_moved():
    first = P.report({"id": "x", "name": "Coin X"}, READ, TECH, None, _outlook(), GOOD)
    assert first["changed"] is None
    same = P.report({"id": "x", "name": "Coin X"}, READ, TECH, None, _outlook(), GOOD, yesterday=first["snap"])
    assert same["changed"] == "Since yesterday: nothing material changed."
    moved = P.report({"id": "x", "name": "Coin X"}, dict(READ, lean="down"), dict(TECH, label="Neutral"), None,
                     _outlook(p7=0.49), GOOD, yesterday=first["snap"])
    assert "the indicator board moved from Bullish to Neutral" in moved["changed"]
    assert "the week’s chance of a higher price went from 58% to 49%" in moved["changed"]
    assert "the chart signals turned from up to down" in moved["changed"]


def test_the_live_record_grades_only_what_was_logged():
    o = _outlook()
    tiles = P.report({"id": "a", "name": "A"}, READ, TECH, None, o, GOOD)["horizons"]
    lines = O.log_lines("2025-12-16", {"a": (o, tiles), "b": (None, [])})
    assert len(lines) == 1 and lines[0]["h"]["7"][:3] == [0.58, 0.52, "up"]
    day0 = AS_OF // DAY
    # A week later the close is 103: the week's chance (58% higher) was right, its lean right, inside both ranges.
    # The next day closed at 100, unchanged: not graded. The month and the year have not come round.
    rec = O.live_record(lines, {"a": {day0: 100.0, day0 + 1: 100.0, day0 + 7: 103.0}})
    assert set(rec["by_h"]) == {"7"} and rec["since"] == "2025-12-16"
    w = rec["by_h"]["7"]
    assert w["n"] == 1 and w["hit_rate"] == 1.0 and w["leans"] == 1 and w["lean_right"] == 1.0
    assert abs(w["brier"] - 0.42 ** 2) < 1e-9 and abs(w["brier_base"] - 0.48 ** 2) < 1e-9
    assert w["held50"] == 1.0 and w["held90"] == 1.0
    # A fall to 95: wrong, outside the 50% range, inside the 90%.
    rec2 = O.live_record(lines, {"a": {day0: 100.0, day0 + 7: 95.0}})["by_h"]["7"]
    assert rec2["hit_rate"] == 0.0 and rec2["lean_right"] == 0.0 and rec2["held50"] == 0.0 and rec2["held90"] == 1.0
    assert O.live_record([], {"a": {}}) == {"since": None, "by_h": {}}


if __name__ == "__main__":
    fns = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for name, fn in fns:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as exc:                             # noqa: BLE001
            failed += 1
            import traceback
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
            traceback.print_exc()
    if failed:
        print(f"\n{failed} failed")
        raise SystemExit(1)
    print(f"\n{len(fns)} tests passed.")
