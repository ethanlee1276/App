"""A coin's own Fear & Greed (engine/cryptomood.py, 15 December 2026; the owner: "There should be a fear and greed
index for coins").

What these hold:
  * the bands are the market index's own (0-24 extreme fear … 76-100 extreme greed);
  * a coin rallying hard to new highs reads greed, a coin falling hard and wildly reads fear;
  * each coin is judged against its own year: the same chart at four times the swing reads about the same, where a
    fixed yardstick would call the wilder coin far greedier;
  * the volume part is signed by the week's move: rising volume on a rise is greed, on a fall fear;
  * a part with no data (a coin with no volume) leaves the others to carry the score; too little history scores
    nothing;
  * the record pools every coin's scored days by band, 7 and 30 days on, and leaves out a move across a gap.
"""
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import cryptomood as M  # noqa: E402

DAY = 86400
T0 = 18000 * DAY


def _walk(rets, vols=None, start=100.0):
    rows, p = [], start
    for k, r in enumerate(rets):
        o = p
        p = p * math.exp(r)
        rows.append([T0 + k * DAY, o, max(o, p), min(o, p), p, (vols[k] if vols else 1000.0)])
    return rows


def _noise(n, sd, seed):
    rnd = random.Random(seed)
    return [rnd.gauss(0.0, sd) for _ in range(n)]


def test_the_bands_are_the_market_indexs_own():
    want = {0: "EF", 24: "EF", 25: "F", 46: "F", 47: "N", 54: "N", 55: "G", 75: "G", 76: "EG", 100: "EG"}
    assert {s: M.band(s)[0] for s in want} == want
    assert M.band(10)[1] == "Extreme fear" and M.band(90)[1] == "Extreme greed"


def test_a_rally_to_new_highs_reads_greed_and_a_wild_fall_fear():
    base = _noise(500, 0.02, 1)
    rally = _walk(base + [0.04] * 20)
    rnd = random.Random(2)
    fall = _walk(base + [rnd.uniform(-0.12, 0.03) for _ in range(20)])
    up, down = M.summary(rally), M.summary(fall)
    assert up["band"] == "EG" and up["score"] >= 76, up
    # At a new high the high part can only reach what the year's usual distance below it allows (it is capped at 0).
    assert up["parts"]["mom"] >= 90 and up["parts"]["high"] >= 75 and up["parts"]["rsi"] >= 80, up["parts"]
    assert down["band"] == "EF" and down["score"] <= 24, down
    assert down["parts"]["vol"] <= 25 and down["parts"]["high"] <= 10, down["parts"]      # wild swings are fear
    assert len(up["hist"]) == M.HIST_DAYS and up["hist"][-1] == [rally[-1][0], up["score"]]
    assert up["week_ago"] is not None and up["week_ago"] < up["score"]


def test_each_coin_is_judged_against_its_own_year():
    shape = _noise(500, 1.0, 3) + [1.5] * 8 + [-0.5, 2.0]
    calm = M.summary(_walk([x * 0.01 for x in shape]))
    wild = M.summary(_walk([x * 0.04 for x in shape]))
    # The same chart, four times the swing: the parts are each judged against the coin's own year, so the two read
    # alike. A fixed yardstick (a 6% move is a 6% move) would put the wild coin near 100 and the calm one far below.
    assert abs(calm["score"] - wild["score"]) < 8, (calm["score"], wild["score"], calm["parts"], wild["parts"])
    assert calm["band"] in ("G", "EG") and wild["band"] in ("G", "EG")


def test_the_volume_part_is_signed_by_the_weeks_move():
    base = _noise(500, 0.02, 4)
    rnd = random.Random(7)
    flat = [1000.0 * (1 + 0.1 * rnd.gauss(0, 1)) for _ in range(520)]       # ordinary day-to-day volume
    surge = flat[:513] + [3 * v for v in flat[513:]]           # the last week trades three times its usual
    dry = flat[:513] + [v / 3 for v in flat[513:]]             # … or a third of it
    rise = base + [0.01] * 20
    fall = base + [-0.01] * 20
    up_surge, up_dry = M.summary(_walk(rise, surge)), M.summary(_walk(rise, dry))
    down_surge, down_dry = M.summary(_walk(fall, surge)), M.summary(_walk(fall, dry))
    # Buying on a surge is greed; a rise on thin volume is not. Selling on a surge is fear; a fall that dries up
    # less so.
    assert up_surge["parts"]["volu"] > up_dry["parts"]["volu"] + 40, (up_surge["parts"], up_dry["parts"])
    assert down_surge["parts"]["volu"] < down_dry["parts"]["volu"] - 40, (down_surge["parts"], down_dry["parts"])


def test_a_part_with_no_data_leaves_its_weight_and_a_short_history_scores_nothing():
    rows = _walk(_noise(500, 0.02, 5), [0.0] * 500)
    s = M.summary(rows)
    assert s is not None and "volu" not in s["parts"] and set(s["parts"]) == {"mom", "rsi", "vol", "high"}
    w = sum(M.WEIGHTS[k] for k in s["parts"])
    assert abs(s["score"] - sum(M.WEIGHTS[k] * v for k, v in s["parts"].items()) / w) < 0.6
    assert M.summary(_walk(_noise(100, 0.02, 6))) is None          # under MIN_WINDOW days behind every part


def test_a_day_with_no_volume_is_missing_and_a_month_holding_one_has_no_volume_part():
    """A day with no volume read as a day of none traded: a month holding 23 such days and a week of volume put that
    week at 4.3 times its month (16 December 2026). The build reads a coin's other source's volumes as missing (a
    Coinbase candle counts coins, a CoinGecko close dollars), so such months come with every coin that moves between
    them. A month holding a missing day has no volume part; with every day's volume it is as before."""
    rows = _walk(_noise(400, 0.02, 8), [1000.0 + 50 * math.sin(k) for k in range(400)])
    full = M.raw_parts(rows)
    closes, vols = [r[4] for r in rows], [r[5] for r in rows]
    for i in range(29, 400):
        move = closes[i] / closes[i - 7] - 1
        want = (sum(vols[i - 6:i + 1]) / 7 / (sum(vols[i - 29:i + 1]) / 30) - 1) * (1 if move > 0 else -1)
        assert abs(full[i]["volu"] - want) < 1e-9, (i, full[i]["volu"], want)
    holed = [list(r) for r in rows]
    for r in holed[300:323]:
        r[5] = None                                    # 23 days without a volume, then a week with
    parts = M.raw_parts(holed)
    assert all(parts[i]["volu"] is None for i in range(300, 352)), "a month holding a missing day"
    for i in list(range(270, 300)) + list(range(352, 400)):
        assert abs(parts[i]["volu"] - full[i]["volu"]) < 1e-9, i
    assert all(parts[i][k] == full[i][k] for i in range(400) for k in ("mom", "rsi", "vol", "high"))
    assert "volu" in M.summary(holed)["parts"], "the month behind the newest day is whole again"


def test_the_record_pools_every_coin_by_band_and_skips_a_gap():
    coins = {}
    for k in range(4):
        rnd = random.Random(10 + k)
        rets = []
        for d in range(700):                                  # falls followed by rebounds: fear then gains
            rets.append(rnd.uniform(-0.10, -0.03) if d % 60 in range(0, 6) else
                        rnd.uniform(0.0, 0.03) if d % 60 in range(6, 30) else rnd.gauss(0, 0.015))
        coins[f"c{k}"] = _walk(rets)
    rows = coins["c0"]
    gapped = rows[:600] + rows[601:]                          # one missing day
    rec = M.record(coins)
    assert rec["coins"] == 4 and set(rec) == {"coins", "7", "30"}
    for h in ("7", "30"):
        assert set(rec[h]) == {"EF", "F", "N", "G", "EG", "all"}
        assert rec[h]["all"]["n"] == sum(v["n"] for k, v in rec[h].items() if k != "all")
    assert rec["30"]["EF"]["up"] > rec["30"]["all"]["up"], rec["30"]          # fear days were followed by gains here
    # A move needs its end day exactly h days on: the gap leaves out the scored days whose window crosses it.
    one = M.record({"c0": rows})["7"]["all"]["n"]
    s = M.scores(gapped)
    at = {r[0]: i for i, r in enumerate(gapped)}
    want = sum(1 for t, _, _ in s if at[t] + 7 < len(gapped) and gapped[at[t] + 7][0] - t == 7 * DAY)
    assert M.record({"c0": gapped})["7"]["all"]["n"] == want < one


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"{len(tests)} tests passed.")
