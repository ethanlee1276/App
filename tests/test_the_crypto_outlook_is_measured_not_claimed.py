"""The crypto page's deeper tools (engine/cryptotech.py, engine/cryptocycle.py, engine/cryptooutlook.py): the owner,
15 December 2026 — "look at TradingView ... HMA's 200-week moving average ... ChartInspect ... a daily outlook where
we think a coin's going, using all the metrics together ... that day, that week, that month, that year".

What is held here, offline:
  * the indicators are the textbook ones — a Hull average has no lag on a straight line, the Stochastic and Williams
    %R sit at the ends of the range when the price does, ADX reads a steady climb as a strong trend up — and the
    technical summary's bands are TradingView's own (past ±0.5 "strongly", inside ±0.1 neutral, the edges where
    TradingView puts them);
  * the cycle measures are the published formulas: weeks run Monday to Sunday, the 200-week average needs 200 weeks,
    the Mayer multiple is the price over the 200-day average, a power law fitted to a power law gives back its slope,
    and the altcoin season index counts the coins that beat Bitcoin;
  * the outlook is a frequency, shrunk toward the base rate, scored year by year on years it never saw: on markets
    that are pure noise it claims no edge and its ranges hold at the rates they state; on markets whose trends
    persist it finds the edge; and a year can never be predicted from itself.
"""

from __future__ import annotations

import json
import math
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import cryptocycle as Y                   # noqa: E402
from engine import cryptooutlook as O                 # noqa: E402
from engine import cryptotech as T                    # noqa: E402

DAY = 86400
MONDAY = 1704067200                                   # Monday 1 January 2024, 00:00 UTC
JAN_2015 = 16436                                      # the Unix day of 1 January 2015


def _rows(closes, t0=MONDAY, ohlc=True, vol=1000.0):
    """Daily rows [t, open, high, low, close, volume] around a list of closes."""
    out = []
    prev = closes[0]
    for k, c in enumerate(closes):
        hi, lo = (max(prev, c) * 1.01, min(prev, c) * 0.99) if ohlc else (None, None)
        out.append([t0 + k * DAY, prev if ohlc else None, hi, lo, c, vol])
        prev = c
    return out


def _grow(n, rate=0.01, start=100.0):
    return [start * (1 + rate) ** k for k in range(n)]


def _walk(seed, n, start_day, vol=0.03, drift=0.0):
    rnd = random.Random(seed)
    p, rows = 100.0, []
    for k in range(n):
        o = p
        p *= math.exp(drift + rnd.gauss(0, vol))
        rows.append([(start_day + k) * DAY, o, max(o, p) * 1.01, min(o, p) * 0.99, p, 1000.0])
    return rows


def _regime_walk(seed, n, start_day, drift=0.004, vol=0.03, switch=1 / 120):
    """A market whose trends persist: the drift flips sign about every 120 days."""
    rnd = random.Random(seed)
    p, rows, up = 100.0, [], rnd.random() < 0.5
    for k in range(n):
        if rnd.random() < switch:
            up = not up
        o = p
        p *= math.exp((drift if up else -drift) + rnd.gauss(0, vol))
        rows.append([(start_day + k) * DAY, o, max(o, p) * 1.01, min(o, p) * 0.99, p, 1000.0])
    return rows


# --- the technical summary ---------------------------------------------------------------------------------------
def test_the_weighted_and_hull_averages_are_the_textbook_ones():
    assert abs(T.wma([1.0, 2.0, 3.0], 3)[2] - 14 / 6) < 1e-12
    assert T.wma([1.0, 2.0, 3.0], 3)[:2] == [None, None]
    line = [float(k) for k in range(60)]
    h = T.hma(line, 9)
    # A Hull average's whole point: no lag on a straight line, once it has the days to be worked out.
    assert all(v is None for v in h[:10]) and h[10] is not None
    assert all(abs(v - k) < 1e-9 for k, v in enumerate(h) if v is not None)
    vw = T.vwma([1.0, 3.0], [3.0, 1.0], 2)
    assert abs(vw[1] - 1.5) < 1e-12


def test_the_range_oscillators_sit_where_the_price_does():
    n = 40
    closes = _grow(n)
    highs, lows = [c * 1.01 for c in closes], [c * 0.99 for c in closes]
    k, d = T.stochastic(highs, lows, closes)
    assert k[-1] > 90 and d[-1] > 90                    # a close near the top of every recent range
    w = T.williams_r(highs, lows, closes)
    assert -10 < w[-1] <= 0
    down = closes[::-1]
    w2 = T.williams_r([c * 1.01 for c in down], [c * 0.99 for c in down], down)
    assert -100 <= w2[-1] < -90
    # ADX on a steady climb: every day a higher high and a higher low — a strong trend, the up line on top.
    a, pdi, mdi = T.adx(highs, lows, closes)
    assert a[-1] > 60 and pdi[-1] > mdi[-1]
    cc = T.cci(highs, lows, closes)
    assert cc[-1] > 100


def test_the_summary_bands_are_tradingviews():
    assert T.label_of(None) is None
    assert T.label_of(0.51) == "Strongly bullish" and T.label_of(0.5) == "Bullish"
    assert T.label_of(0.11) == "Bullish" and T.label_of(0.1) == "Neutral"
    assert T.label_of(0.0) == "Neutral" and T.label_of(-0.1) == "Neutral"
    assert T.label_of(-0.11) == "Bearish" and T.label_of(-0.5) == "Bearish"
    assert T.label_of(-0.51) == "Strongly bearish"


def test_the_summary_reads_a_climb_and_a_fall_and_closes_alone():
    up = T.summary(_rows(_grow(260, 0.004)))
    assert up["ma"]["label"] == "Strongly bullish" and up["ma"]["bear"] == 0
    assert up["ma"]["bull"] == len(up["ma"]["rows"]) == 15     # 12 EMA/SMA, Hull, VWMA, Ichimoku's base line
    assert up["label"] in ("Bullish", "Strongly bullish")
    assert len(up["osc"]["rows"]) == 10 and up["ohlc"]
    down = T.summary(_rows(_grow(260, -0.004)))
    assert down["ma"]["label"] == "Strongly bearish" and down["label"] in ("Bearish", "Strongly bearish")
    # CoinGecko's closes carry no high or low: the board is what a close alone can give, never an invented range.
    bare = T.summary(_rows(_grow(260, 0.004), ohlc=False))
    names = {r["name"] for r in bare["ma"]["rows"] + bare["osc"]["rows"]}
    assert not bare["ohlc"] and "Ichimoku base line 26" not in names and "ADX 14" not in names
    assert len(bare["ma"]["rows"]) == 14 and len(bare["osc"]["rows"]) == 4
    assert T.summary(_rows(_grow(29))) is None


# --- the cycle measures ------------------------------------------------------------------------------------------
def test_weeks_run_monday_to_sunday_and_the_200_week_average_needs_200():
    rows = _rows([float(k + 1) for k in range(15)])          # Monday 1 Jan 2024 for 15 days
    wk = Y.weekly_closes(rows)
    assert [t for t, _ in wk] == [MONDAY, MONDAY + 7 * DAY, MONDAY + 14 * DAY]
    assert [c for _, c in wk] == [7.0, 14.0, 15.0]           # each week's last close; this week as it stands
    assert Y.wma200(_rows([1.0] * (199 * 7)))[0] is None
    val, series = Y.wma200(_rows([2.0] * (200 * 7)))
    assert val == 2.0 and len(series) == 1


def test_the_long_view_measures_are_the_published_formulas():
    closes = [100.0] * 300 + [150.0]
    out = Y.cycle(_rows(closes), "some-coin")
    assert abs(out["mayer"] - 150 / ((199 * 100 + 150) / 200)) < 1e-3
    assert "power_law" not in out and "halving" not in out and "from_ath" not in out
    assert "pi_cycle" not in out                                # under 350 days
    # A parabola: the 111-day average runs past twice the 350-day — the Pi cycle "top" sign.
    para = [100.0 * math.exp(0.00002 * k * k) for k in range(800)]
    pc = Y.cycle(_rows(para), "x")["pi_cycle"]
    assert pc["crossed"] and pc["gap"] > 0
    flat = Y.cycle(_rows([100.0] * 800), "x")
    assert not flat["pi_cycle"]["crossed"] and abs(flat["ma2y"]["x"] - 1) < 1e-9
    assert flat["golden_ratio"]["x2"] == 200.0
    assert flat["bull_band"]["where"] == "inside"
    assert Y.bull_band(_rows(_grow(200, 0.01)))["where"] == "above"
    assert Y.bull_band(_rows(_grow(200, -0.01)))["where"] == "below"


def test_a_power_law_fitted_to_a_power_law_gives_back_its_slope():
    rnd = random.Random(3)
    t0 = Y.GENESIS + 2000 * DAY
    rows = []
    for k in range(1500):
        t = t0 + k * DAY
        days = (t - Y.GENESIS) / DAY
        rows.append([t, None, None, None, 10 ** (-17 + 5.8 * math.log10(days) + rnd.gauss(0, 0.05)), None])
    b, a, sd = Y.power_law_fit(rows)
    assert abs(b - 5.8) < 0.1 and abs(sd - 0.05) < 0.01
    out = Y.cycle(rows, "bitcoin")
    assert 0.8 < out["power_law"]["x"] < 1.25 and out["power_law"]["low"] < out["power_law"]["fair"] < out["power_law"]["high"]
    assert out["halving"]["last"] == max(h for h in Y.HALVINGS if h <= rows[-1][0])
    # The fit rides along, so the chart can draw the line over every day: it gives back today's fair value.
    fa, fb, fsd = out["power_law"]["fit"]
    days = (rows[-1][0] - out["power_law"]["genesis"]) / DAY
    assert abs(10 ** (fa + fb * math.log10(days)) / out["power_law"]["fair"] - 1) < 0.002
    assert abs(fb - b) < 1e-5 and abs(fsd - sd) < 1e-5


def test_each_halving_cycles_high_is_measured_on_the_closes_held():
    h16, h20, h24 = Y.HALVINGS[1:]
    peaks = {h16 + 526 * DAY: 2.0, h20 + 547 * DAY: 3.0, h24 + 200 * DAY: 4.0}
    start, end = h16 - 10 * DAY, h24 + 300 * DAY
    rows = [[t, None, None, None, peaks.get(t, 1.0), None] for t in range(start, end, DAY)]
    got = Y.halving_highs(rows)
    # The 2012 cycle is not held, so it is not claimed; the 2024 cycle is still running.
    assert [(c["halving"], c["days"], c["done"]) for c in got] == [(h16, 526, True), (h20, 547, True), (h24, 200, False)]
    late = [r for r in rows if r[0] >= h16 + 40 * DAY]                       # closes that start after the halving
    assert [c["halving"] for c in Y.halving_highs(late)] == [h20, h24]


def test_the_altcoin_season_index_counts_the_coins_that_beat_bitcoin():
    moves = {f"c{k}": (0.5 if k < 40 else -0.5) for k in range(50)}
    got = Y.altseason(moves, 0.0)
    assert got["index"] == 80 and got["beat"] == 40 and got["label"] == "Altcoin season"
    assert Y.altseason({f"c{k}": -0.1 for k in range(50)}, 0.0)["label"] == "Bitcoin season"
    assert Y.altseason({f"c{k}": 0.1 for k in range(60)}, 0.0)["of"] == 50     # the 50 largest only
    assert Y.altseason({f"c{k}": 0.1 for k in range(19)}, 0.0) is None
    assert Y.altseason(moves, None) is None


# --- the outlook -------------------------------------------------------------------------------------------------
def test_a_thin_cell_says_little_and_the_ranges_come_from_the_shape():
    base = [1000, 600]
    assert O.Tables.chance(None, base) == 0.6
    assert abs(O.Tables.chance([10, 10], base) - (10 + O.SHRINK * 0.6) / (10 + O.SHRINK)) < 1e-12
    assert abs(O.Tables.chance([100000, 30000], base) - 0.3) < 0.01
    hist = [0] * O.NBINS
    for z in range(-100, 101):                                    # a flat shape on −1..+1
        hist[O._bin(z / 100.0)] += 10
    q = O.Tables.quantiles(hist)
    assert abs(q[2]) < 0.06 and abs(q[0] + 0.9) < 0.06 and abs(q[4] - 0.9) < 0.06
    assert O.Tables.quantiles([0] * O.NBINS) is None


def test_a_year_is_never_predicted_from_itself():
    t = O.Tables()
    # 2018: one setup went up 90% of the time and its opposite 10%; 2019 turned both round. Walk-forward predicts
    # 2019 from 2018 alone, so it is badly wrong, and says so — a record that peeked at 2019 would call the two
    # setups even and lose nothing.
    t.cells[7] = {2018: {"6|u": [1000, 900], "-6|d": [1000, 100]},
                  2019: {"6|u": [1000, 100], "-6|d": [1000, 900]}}
    rec = t.record()["by_h"]["7"]
    assert rec["years"] == [2019, 2019] and rec["days"] == 2000
    assert rec["skill"] is not None and rec["skill"] < -1, rec
    assert rec["hit_rate"] is not None and abs(rec["hit_rate"] - 0.1) < 1e-9, rec
    cells, base = t._pool(7, before=2019)
    assert base == [2000, 1000] and cells == {"6|u": [1000, 900], "-6|d": [1000, 100]}


def test_on_pure_noise_it_claims_no_edge_and_its_ranges_hold():
    btc = _walk(1, 2600, JAN_2015)
    stores = {"bitcoin": btc}
    for c in range(16):
        stores[f"c{c}"] = _walk(100 + c, 2000, JAN_2015 + 600, vol=0.045)
    rec = O.build(stores, btc).record()["by_h"]
    for h in ("1", "7", "30"):
        r = rec[h]
        assert abs(r["skill"]) < 0.01, (h, r["skill"])
        assert r["hit_rate"] < r["fixed_rate"] + 0.02, (h, r)
        assert 0.45 < r["held50"] < 0.56 and 0.87 < r["held90"] < 0.93, (h, r)
    assert rec["365"]["thin"]


def test_where_trends_persist_it_finds_the_edge():
    btc = _regime_walk(1, 2600, JAN_2015)
    stores = {"bitcoin": btc}
    for c in range(16):
        stores[f"c{c}"] = _regime_walk(100 + c, 2000, JAN_2015 + 600)
    tables = O.build(stores, btc)
    rec = tables.record()["by_h"]
    assert rec["30"]["skill"] > 0.01 and rec["30"]["hit_rate"] > rec["30"]["fixed_rate"] + 0.03, rec["30"]
    # Today's outlook for a coin: a chance per horizon, the ranges in order, the year without one.
    out = tables.outlook(stores["c3"], O.regime_by_day(btc))
    assert set(out["h"]) == {"1", "7", "30", "365"}
    for h in ("1", "7", "30"):
        r = out["h"][h]
        assert 0 < r["p"] < 1 and r["lo90"] < r["lo50"] < r["mid"] < r["hi50"] < r["hi90"]
    assert "lo50" not in out["h"]["365"] and out["h"]["365"]["years"] >= 1
    # The tables survive the trip through the daily cache unchanged.
    again = O.from_json(json.loads(json.dumps(O.to_json(tables))))
    assert again.record() == tables.record()
    assert tables.outlook(stores["c3"][:150], O.regime_by_day(btc)) is None      # too little history
    assert tables.outlook(stores["c3"], {}) is None                               # no market regime to read



def test_each_year_is_scored_only_on_what_had_closed_by_its_first_day():
    """16 December 2026: the walk-forward record predicted each year from every window that STARTED before it,
    whenever it closed. For the year ahead that was the whole year before, every window of it closing inside the year
    being scored; for the month, its last 30 days. The page says each year was predicted from the years before it
    only. What these hold, against tables built from the history cut at each 1 January (which can only hold the
    windows closed by then): the prior and the ranges' shape each year is scored on are exactly those, and the
    record scores the year ahead on them."""
    btc = _regime_walk(1, 1700, JAN_2015)
    stores = {"bitcoin": btc, "c1": _regime_walk(7, 1500, JAN_2015 + 200), "c2": _regime_walk(9, 1500, JAN_2015 + 200)}
    full = O.build(stores, btc)
    rec = full.record()["by_h"]
    years = sorted(full.cells[365])
    checked = 0
    for yr in years[1:]:
        cut = int(datetime(yr, 1, 1, tzinfo=timezone.utc).timestamp())
        known = O.build({cid: [r for r in rows if r[0] < cut] for cid, rows in stores.items()},
                        [r for r in btc if r[0] < cut])
        for h in (7, 30, 365):
            want_cells, want_base = known._pool(h)
            got_cells, got_base = full._known(h, yr)
            assert got_base == want_base, (yr, h, got_base, want_base)
            assert {c: v for c, v in got_cells.items() if v[0]} == want_cells, (yr, h)
        for h in (7, 30):
            assert full._known_hist(h, yr) == known._hist(h), (yr, h)
        checked += 1
    assert checked >= 3
    # The year ahead, scored the strict way: a year whose prior was all still open is not scored at all, and every
    # year that is uses only what had closed.
    strict = {"days": 0, "years": []}
    for yr in years[1:]:
        prior, base = full._known(365, yr)
        if base[0]:
            strict["years"].append(yr)
            strict["days"] += sum(n for n, _ in full.cells[365][yr].values())
    assert rec["365"]["days"] == strict["days"] and rec["365"]["years"] == [strict["years"][0], strict["years"][-1]]
    assert strict["years"][0] > years[1], (strict, years)          # the first year after the start: nothing closed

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
