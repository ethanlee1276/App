"""How a coin moves (engine/cryptorisk.py): the measures the chart sites list beside a price — volatility, the
correlation and beta to Bitcoin, the worst fall in a year, and each calendar month's return. The owner, 15 December
2026: "There's so many metrics and data we can access for our own site and use and put on the site as well".

What is held here, on prices whose answers are known:
  * volatility is the daily returns' spread over a year of 365 trading days (crypto never closes), and a window the
    history does not mostly cover gives no number;
  * correlation and beta pair each coin's day with Bitcoin's same day — a coin missing a day is not slid against
    Bitcoin's next one — and Bitcoin is not measured against itself;
  * the worst fall is from a high to a LATER low, never from a low that came first;
  * a month runs from the last close of the month before to its own last close, a month whose closes are not at the
    months' ends is left out rather than stretched, and the month under way is "to date".
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import cryptorisk as K                    # noqa: E402

DAY = 86400
JAN_2020 = 18262                                      # 1 January 2020, as a UTC day number


def _rows(closes, start=JAN_2020):
    return [[(start + k) * DAY, c, c, c, c, 1.0] for k, c in enumerate(closes)]


def _walk(n, sigma, seed, start=JAN_2020, shocks=None):
    rnd = random.Random(seed)
    p, out, eps = 100.0, [], []
    for k in range(n):
        e = shocks[k] if shocks is not None else rnd.gauss(0, sigma)
        eps.append(e)
        p *= math.exp(e)
        out.append([(start + k) * DAY, p, p, p, p, 1.0])
    return out, eps


def test_volatility_is_a_year_of_365_days_and_needs_its_window():
    rows, _ = _walk(3000, 0.03, seed=1)
    want = 0.03 * math.sqrt(365) * 100                    # 57.3% a year
    got = K.volatility(rows, 2500)
    assert abs(got - want) / want < 0.04, (got, want)
    assert K.volatility(rows[:20], 30) is None             # twenty days are not a thirty-day window
    holes = [r for k, r in enumerate(rows[-30:]) if k % 3]  # a third of the window missing
    assert K.volatility(holes, 30) is None
    assert K.volatility(_rows([5.0] * 40), 30) == 0.0      # a dollar coin does not move
    assert K.volatility([[1, None, None, None, None, 0], ["x"]], 30) is None


def test_correlation_and_beta_pair_the_same_days():
    btc, eps = _walk(400, 0.03, seed=2)
    rnd = random.Random(3)
    coin, _ = _walk(400, 0, seed=0, shocks=[1.5 * e + rnd.gauss(0, 0.02) for e in eps])
    got = K.versus(coin, btc, 365)
    want_corr = 1.5 * 0.03 / math.sqrt((1.5 * 0.03) ** 2 + 0.02 ** 2)
    assert abs(got["beta"] - 1.5) < 0.12 and abs(got["corr"] - want_corr) < 0.05 and got["days"] == 365, got
    assert K.versus(btc, btc, 90) == {"corr": 1.0, "beta": 1.0, "days": 90}
    loner, _ = _walk(400, 0.03, seed=11)
    assert abs(K.versus(loner, btc, 365)["corr"]) < 0.15
    # A coin missing one day in the window: the days either side are not paired with Bitcoin's neighbours.
    gap = coin[:-40] + coin[-39:]
    got_gap = K.versus(gap, btc, 90)
    assert got_gap["days"] == 88 and abs(got_gap["corr"] - K.versus(coin, btc, 90)["corr"]) < 0.03, got_gap
    # Bitcoin's newest day not in yet: the window ends on the last day both have.
    assert K.versus(coin, btc[:-1], 90)["days"] == 90
    assert K.versus(coin[:50], btc, 90) is None
    summary = K.summary(btc, btc, is_btc=True)
    assert summary["btc_corr"] is None and summary["btc_beta"] is None and summary["vol_30"] > 0


def test_the_worst_fall_is_from_a_high_to_a_later_low():
    closes = [100.0] * 100 + [150.0] * 100 + [90.0] * 100 + [120.0] * 65
    got = K.worst_fall(_rows(closes), 365)
    # From the day the high was first reached to the day the low was first reached.
    assert got == {"pct": -40.0, "from": (JAN_2020 + 100) * DAY, "to": (JAN_2020 + 200) * DAY}, got
    # A low that came before the high is no fall: 100 → 50 → 200 fell 50%, not 75%.
    early_low = [100.0] * 120 + [50.0] * 120 + [200.0] * 125
    assert K.worst_fall(_rows(early_low), 365)["pct"] == -50.0
    assert K.worst_fall(_rows([1.0 + k for k in range(365)]), 365)["pct"] == 0.0
    assert K.worst_fall(_rows([1.0] * 100), 365) is None


def _month_closes(spec, start_day):
    """Daily closes where each month's every day holds that month's level (so the month's last close is its level)."""
    import datetime as dt
    rows, day = [], dt.date(1970, 1, 1) + dt.timedelta(days=start_day)
    levels = dict(spec)
    while (day.year, day.month) in levels:
        d = (day - dt.date(1970, 1, 1)).days
        rows.append([d * DAY, 1, 1, 1, levels[(day.year, day.month)], 1])
        day += dt.timedelta(days=1)
    return rows


def test_each_month_runs_from_the_last_close_before_it_to_its_own():
    spec = [((2021, 1), 100.0), ((2021, 2), 110.0), ((2021, 3), 99.0), ((2021, 4), 99.0), ((2021, 5), 148.5)]
    rows = _month_closes(spec, 18628)                       # 1 January 2021
    got = K.monthly_returns(rows)
    assert got == {"months": [[2021, 2, 10.0], [2021, 3, -10.0], [2021, 4, 0.0], [2021, 5, 50.0]],
                   "to_date": None}, got
    # The month under way: from April's last close to the newest day in May.
    under_way = K.monthly_returns(rows[:-10])
    assert under_way["months"][-1] == [2021, 4, 0.0] and under_way["to_date"] == [2021, 5, 50.0], under_way
    # March's last week missing: March and April are not stretched over the gap, the others stand.
    import datetime as dt
    cut = {(dt.date(2021, 3, d) - dt.date(1970, 1, 1)).days for d in range(25, 32)}
    holed = [r for r in rows if r[0] // DAY not in cut]
    assert K.monthly_returns(holed)["months"] == [[2021, 2, 10.0], [2021, 5, 50.0]]
    # A whole month missing: the month after it has nothing to run from.
    no_march = [r for r in rows if dt.date(1970, 1, 1) + dt.timedelta(days=r[0] // DAY) not in
                {dt.date(2021, 3, d) for d in range(1, 32)}]
    assert K.monthly_returns(no_march)["months"] == [[2021, 2, 10.0], [2021, 5, 50.0]]
    assert K.monthly_returns(rows[:30]) is None



def test_a_days_volume_is_set_against_its_own_month():
    """The newest day's volume over the average of the thirty days before it, on the coin's own series; a day with
    no volume, a window mostly missing, or a month of no volume at all gives nothing rather than a number."""
    t0 = 20000 * DAY
    rows = [[t0 + k * DAY, 1.0, 1.0, 1.0, 1.0, 100.0 + (k % 3)] for k in range(40)]
    rows[-1][5] = 303.0                                             # three times the month's average (101)
    assert K.volume_surge(rows) == 3.0
    month = [r[5] for r in rows[-31:-1]]
    assert K.volume_surge(rows) == round(303.0 / (sum(month) / len(month)), 2)
    # The window is the thirty days before: an older spike outside it moves nothing.
    spiked = [list(r) for r in rows]
    spiked[0][5] = 1e9
    assert K.volume_surge(spiked) == K.volume_surge(rows)
    quiet = [list(r) for r in rows]
    quiet[-1][5] = 0.0
    assert K.volume_surge(quiet) is None                            # no volume on the day
    holes = [r for k, r in enumerate(rows) if k == len(rows) - 1 or k % 2]
    assert K.volume_surge(holes) is None                            # half the month missing
    flat = [[r[0], 1, 1, 1, 1, 0.0] for r in rows[:-1]] + [rows[-1]]
    assert K.volume_surge(flat) is None and K.volume_surge([]) is None
    assert K.summary(rows)["vol_x"] == 3.0

if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
