"""Momentum across coins (engine/cryptomomentum.py): each Sunday the list's coins ranked on their last three weeks'
return, and each fifth followed through the week after — the published rule (Liu, Tsyvinski and Wu, 2022), measured
on the site's own coins.

What is held here:
  * where winners keep winning, the top fifth leads the bottom the week after, by what the closes say; where they
    turn, the bottom leads — the record says which, from the closes alone;
  * each week reads nothing past the week it follows: changing every close after a week's end leaves that week as
    it was, and changing the week's end close changes the outcome without moving who was ranked where;
  * a coin missing a close the week needs sits that week out; a week with fewer than ten coins is not ranked;
  * the record's numbers: the fifths' means, the gap's mean, middle and standard error, the weeks led, by year;
  * the ranking now: each coin's three-week return, its percentile and its fifth, a stale coin left out.
"""
from __future__ import annotations

import datetime as dt
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import cryptomomentum as M        # noqa: E402

DAY = 86400
SUNDAY = 20002            # 6 October 2024, a Sunday by the calendar (checked in the first test)


def _rows(closes: dict) -> list:
    return [[d * DAY, c, c, c, c, 1.0] for d, c in sorted(closes.items())]


def _drift_world(n=20, days=400, seed=3):
    """Coins with steady drifts, from falling to rising, and a little noise: winners keep winning."""
    rnd = random.Random(seed)
    world = {}
    for i in range(n):
        d = -0.01 + 0.02 * i / (n - 1)
        p, c = 100.0, {}
        for k in range(days):
            c[SUNDAY - 300 + k] = p
            p *= math.exp(d + rnd.gauss(0, 0.002))
        world[f"c{i:02d}"] = c
    return world


def test_winners_that_keep_winning_lead_the_week_after():
    world = _drift_world()
    ws = M.weeks({cid: _rows(c) for cid, c in world.items()})
    assert len(ws) >= 40 and all(w[4] == 20 for w in ws)
    # Each ranking falls on a Sunday by the calendar, not by the module's own arithmetic.
    assert all((dt.date(1970, 1, 1) + dt.timedelta(days=w[0])).weekday() == 6 for w in ws + [(SUNDAY,)])
    rec = M.record({cid: _rows(c) for cid, c in world.items()})
    # The top fifth is the four steepest drifts, the bottom the four lowest: about their drifts' week apart.
    drifts = [-0.01 + 0.02 * i / 19 for i in range(20)]
    want = (sum(math.exp(7 * d) - 1 for d in drifts[-4:]) - sum(math.exp(7 * d) - 1 for d in drifts[:4])) / 4 * 100
    assert abs(rec["gap"] - want) < 0.6, (rec["gap"], want)
    assert rec["led"] == 1.0 and rec["top"] > rec["all"] > rec["bottom"] and rec["se"] < 0.2
    assert rec["lookback"] == 21 and rec["hold"] == 7 and rec["coins"] == 20.0


def test_winners_that_turn_put_the_bottom_ahead():
    """Two groups whose weeks alternate up and down out of step: three weeks up-down-up are followed by a down week,
    so the past three weeks' winners lose the week after, every week."""
    world = {}
    for i in range(12):
        group = i % 2
        p, c = 100.0 * (1 + i / 1000), {}
        for k in range(300):
            day = SUNDAY - 200 + k
            if (day + 3) % 7 == 0:                               # a Monday: the week's move lands on its close
                week = (day - (SUNDAY - 200)) // 7
                p *= 1.10 if (week + group) % 2 == 0 else 1 / 1.10
            c[day] = p
        world[f"t{i:02d}"] = c
    rec = M.record({cid: _rows(c) for cid, c in world.items()})
    assert rec["weeks"] >= 20 and rec["led"] == 0.0
    assert abs(rec["gap"] - (1 / 1.10 - 1.10) * 100) < 0.01 and rec["mid_gap"] == rec["gap"]


def test_a_week_reads_nothing_after_it():
    world = _drift_world(seed=5)
    rows = {cid: _rows(c) for cid, c in world.items()}
    ws = M.weeks(rows)
    s = ws[len(ws) // 2][0]
    # Every close after the week's end changed: the week, and every week before it, read as before.
    later = {cid: _rows({d: (v * (3.0 if d > s + 7 else 1.0)) for d, v in c.items()}) for cid, c in world.items()}
    after = M.weeks(later)
    assert [w for w in after if w[0] <= s] == [w for w in ws if w[0] <= s]
    # The week's end close moved for a coin in the middle: the outcome moves, the fifths' members do not.
    mid = sorted(world, key=lambda cid: world[cid][s] / world[cid][s - 21])[10]
    moved = {cid: _rows({d: (v * (1.5 if cid == mid and d == s + 7 else 1.0)) for d, v in c.items()})
             for cid, c in world.items()}
    this = {w[0]: w for w in M.weeks(moved)}[s]
    was = {w[0]: w for w in ws}[s]
    assert this[1] == was[1] and this[2] == was[2] and this[3] > was[3]


def test_a_coin_missing_a_close_sits_the_week_out_and_a_thin_week_is_not_ranked():
    world = _drift_world(n=11, seed=7)
    rows = {cid: _rows(c) for cid, c in world.items()}
    ws = {w[0]: w for w in M.weeks(rows)}
    s = sorted(ws)[5]
    assert ws[s][4] == 11
    gap = {cid: dict(c) for cid, c in world.items()}
    del gap["c03"][s - 21]                                    # the close three weeks back is missing
    held = {w[0]: w for w in M.weeks({cid: _rows(c) for cid, c in gap.items()})}
    assert held[s][4] == 10 and held[s + 7][4] == 11          # that week only; never stretched to a nearby day
    gap["c04"].pop(s + 7)                                     # and another coin's week-end close: nine left
    thin = {w[0] for w in M.weeks({cid: _rows(c) for cid, c in gap.items()})}
    assert s not in thin and s + 14 in thin


def test_the_records_numbers():
    s = SUNDAY
    ws = [(s, 0.05, 0.01, 0.02, 10), (s + 7, -0.02, 0.0, 0.0, 10), (s + 14, 0.03, 0.03, 0.03, 12)]
    got = M._stats(ws)
    gaps = [0.04, -0.02, 0.0]
    sd = math.sqrt(sum((g - sum(gaps) / 3) ** 2 for g in gaps) / 2)
    assert got == {"weeks": 3, "top": 2.0, "bottom": 1.33, "all": 1.67, "gap": 0.67, "mid_gap": 0.0,
                   "se": round(sd / math.sqrt(3) * 100, 2), "led": 0.333, "coins": 10.7}
    assert M._stats([]) == {"weeks": 0}
    rec = M.record({cid: _rows(c) for cid, c in _drift_world().items()})
    years = rec["years"]
    assert sum(y["weeks"] for y in years.values()) == rec["weeks"] and len(years) == 2
    assert rec["recent"]["weeks"] == M.RECENT_WEEKS and rec["since"] < rec["through"]
    assert M.record({}) is None and M.weeks({"a": _rows({SUNDAY: 1.0})}) == []


def test_the_ranking_now():
    world = _drift_world(n=12, seed=11)
    rows = {cid: _rows(c) for cid, c in world.items()}
    stale = dict(world["c00"])
    newest = max(stale)
    for d in (newest, newest - 1, newest - 2):
        stale.pop(d)                                          # three days behind the list
    rows["stale"] = _rows(stale)
    now = M.ranks_now(rows)
    assert "stale" not in now and len(now) == 12
    order = sorted(now, key=lambda cid: now[cid]["r"])
    assert [now[c]["pct"] for c in (order[0], order[-1])] == [0, 100]
    assert [now[c]["fifth"] for c in order] == [1, 1, 1, 2, 2, 3, 3, 3, 4, 4, 5, 5]
    c = world[order[-1]]
    assert now[order[-1]]["r"] == round((c[max(c)] / c[max(c) - 21] - 1) * 100, 2)
    assert M.ranks_now(dict(list(rows.items())[:9])) == {}    # under ten coins: no ranking


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print("  ok ", fn.__name__)
    print(f"\n{len(tests)} tests passed.")
