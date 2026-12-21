"""A holding's DCA plan adds its buys to the holding every day (web/js/crypto.js cxDcaBuys, cxHeld, cxSetHolding).

The owner, 17 December 2026: "if I'm DCAing, obviously I'm adding more every day. So I want to have an option where we
can implement someone's DCAing, it'll add to their value every day on their account, so they can track that as well
instead of having to update their own balance every single day." What these hold, with the page's own code under node:
  * each buy is its dollars over that day's close from the coin's daily candles; the day still running takes the
    list's price now, and a day with no candle the next day's close;
  * a weekly plan buys every seventh day, a monthly one on the start's day of the month (the month's last day where
    it is shorter);
  * only buys after the day the amount was saved are added to it; the average paid moves with them;
  * the holdings chart holds, at each past moment, what was held then: the later buys taken back off;
  * saving the same amount with a new plan folds the buys so far into it first (none is repriced or lost), and a
    form with no dollars is no plan.
"""
import importlib.util
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location("_cxdraw", ROOT / "tests" / "test_the_crypto_page_draws_every_report.py")
_cx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cx)

DAY = 86400
D0 = 1_796_256_000                                   # 2026-12-03 00:00 UTC
CLOSES = [100.0 + k for k in range(10)]              # D0 .. D9
DAILY = [[D0 + k * DAY, c - 1, c + 1, c - 2, c, 5.0] for k, c in enumerate(CLOSES)]
NOW = D0 + 9 * DAY + 5 * 3600                        # five hours into D9: D9's candle is still running
STORE = """
const __s = {};
globalThis.localStorage = { getItem: (k) => (k in __s ? __s[k] : null), setItem: (k, v) => { __s[k] = String(v); },
  removeItem: (k) => { delete __s[k]; } };
"""


def _node():
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return False
    return True


def test_each_buy_is_its_dollars_over_that_days_close():
    if not _node():
        return
    got = _cx._run(f"""const daily = {json.dumps(DAILY)};
const plan = {{ usd: 10, every: "day", start: {D0 + 2 * DAY} }};
const gap = daily.filter((r) => r[0] !== {D0 + 4 * DAY});
process.stdout.write(JSON.stringify({{
  buys: cxDcaBuys(plan, daily, 200, {NOW}),
  gap: cxDcaBuys(plan, gap, 200, {NOW}).find((b) => b[0] === {D0 + 4 * DAY}),
  none: cxDcaBuys(plan, [], 200, {NOW}).map((b) => b[3]),
  off: cxDcaBuys({{ usd: 0, every: "day", start: {D0} }}, daily, 200, {NOW}),
}}));""")
    buys = got["buys"]
    assert [b[0] for b in buys] == [D0 + k * DAY for k in range(2, 10)], buys
    for b in buys[:-1]:
        k = (b[0] - D0) // DAY
        assert abs(b[1] - 10 / CLOSES[k]) < 1e-12 and b[2] == 10 and b[3] == "close", b
    assert abs(buys[-1][1] - 10 / 200) < 1e-12 and buys[-1][3] == "now", buys[-1]       # today: the price now
    assert got["gap"][3] == "next" and abs(got["gap"][1] - 10 / CLOSES[5]) < 1e-12, got["gap"]
    assert set(got["none"]) == {"now"} and got["off"] == [], got


def test_a_weekly_plan_buys_every_seventh_day_and_a_monthly_one_on_its_day():
    if not _node():
        return
    jan31 = 1_801_353_600                                # 2027-01-31 00:00 UTC
    got = _cx._run(f"""process.stdout.write(JSON.stringify({{
  week: cxDcaDays({{ usd: 5, every: "week", start: {D0} }}, {D0 + 20 * DAY + 60}),
  month: cxDcaDays({{ usd: 5, every: "month", start: {jan31} }}, {jan31 + 70 * DAY}).map((t) => new Date(t * 1000).toISOString().slice(0, 10)),
}}));""")
    assert got["week"] == [D0, D0 + 7 * DAY, D0 + 14 * DAY], got["week"]
    assert got["month"] == ["2027-01-31", "2027-02-28", "2027-03-31"], got["month"]


def test_only_buys_after_the_save_are_added_and_the_price_paid_moves_with_them():
    if not _node():
        return
    since = D0 + 5 * DAY
    got = _cx._run(f"""const h = {{ bitcoin: {{ amt: 1, cost: 50, dca: {{ usd: 10, every: "day", start: {D0 + 2 * DAY}, since: {since} }} }},
  ethereum: {{ amt: 2, cost: null }} }};
const coins = [{{ id: "bitcoin", price: 200 }}, {{ id: "ethereum", price: 3 }}];
process.stdout.write(JSON.stringify(cxHeld(h, coins, {{ bitcoin: {{ daily: {json.dumps(DAILY)} }} }}, {NOW})));""")
    b, e = got["bitcoin"], got["ethereum"]
    added = [10 / CLOSES[k] for k in (6, 7, 8)] + [10 / 200]
    assert abs(b["amt"] - (1 + sum(added))) < 1e-12 and b["typed"] == 1, b
    assert b["dcaAdded"]["n"] == 4 and b["dcaAdded"]["usd"] == 40 and b["dcaAdded"]["est"] is False, b["dcaAdded"]
    assert abs(b["cost"] - (1 * 50 + 40) / b["amt"]) < 1e-9, b["cost"]
    assert len(b["buys"]) == 8 and b["buys"][0][0] == D0 + 2 * DAY, b["buys"]     # every buy, for the chart
    assert e == {"amt": 2, "cost": None}, e


def test_the_chart_holds_at_each_day_what_was_held_then():
    if not _node():
        return
    got = _cx._run(f"""const h = {{ bitcoin: {{ amt: 1, cost: null, dca: {{ usd: 10, every: "day", start: {D0 + 2 * DAY}, since: {D0 + 5 * DAY} }} }} }};
const coins = [{{ id: "bitcoin", name: "Bitcoin", sym: "BTC", price: 200, chg_24h: 0 }}];
const files = {{ bitcoin: {{ daily: {json.dumps(DAILY)} }} }};
const held = cxHeld(h, coins, files, {NOW});
const p = cxHomeCoins(held, [], coins);
const s = cxHomeSeries(p.lines, files, "1M", {NOW});
process.stdout.write(JSON.stringify({{ t: s.t, v: s.v, amt: p.lines[0].amt, buys: held.bitcoin.buys }}));""")
    buys = got["buys"]
    for t, v in zip(got["t"][:-1], got["v"][:-1]):
        k = (t - D0) // DAY
        held = got["amt"] - sum(b[1] for b in buys if b[0] > t)
        assert abs(v - held * CLOSES[k]) < 1e-9, (k, v, held)
    # Before the plan started the holding was the amount typed less the buys it already held (D2..D5).
    first = got["v"][0] / CLOSES[0]
    assert abs(first - (got["amt"] - sum(b[1] for b in buys))) < 1e-12 and first < got["amt"], first
    assert abs(got["v"][-1] - got["amt"] * 200) < 1e-9, got["v"][-1]


def test_saving_the_same_amount_with_a_new_plan_folds_the_buys_in_first():
    if not _node():
        return
    t0 = D0 + 2 * DAY + 3600
    got = _cx._run(STORE + f"""let clock = {t0};
Date.now = () => clock * 1000;
CX.board = {{ coins: [{{ id: "bitcoin", price: 200 }}] }};
CX.file = {{ bitcoin: {{ at: 0, doc: {{ daily: {json.dumps(DAILY)} }} }} }};
cxSetHolding("bitcoin", 1, 0, {{ usd: 10, every: "day", start: {D0 + 2 * DAY} }});
const first = cxHoldings().bitcoin;
clock = {D0 + 6 * DAY + 3600};                       // four days on: D3, D4, D5 closed, D6 running
const before = cxHeldNow().bitcoin.amt;
cxSetHolding("bitcoin", 1, 0, {{ usd: 25, every: "week", start: {D0 + 6 * DAY} }});
const folded = cxHoldings().bitcoin;
cxSetHolding("bitcoin", 3, 0);                       // a new count, the plan kept: the reader's own number
const recount = cxHoldings().bitcoin;
process.stdout.write(JSON.stringify({{ first, before, folded, recount,
  none: cxDcaFromForm({{ dca_usd: {{ value: "" }}, dca_every: {{ value: "day" }}, dca_start: {{ value: "" }} }}) }}));""")
    assert got["first"]["dca"] == {"usd": 10, "every": "day", "start": D0 + 2 * DAY, "since": D0 + 2 * DAY}, got["first"]
    expect = 1 + 10 / CLOSES[3] + 10 / CLOSES[4] + 10 / CLOSES[5] + 10 / 200
    assert abs(got["before"] - expect) < 1e-12, got["before"]
    assert abs(got["folded"]["amt"] - expect) < 1e-12, got["folded"]
    assert got["folded"]["dca"] == {"usd": 25, "every": "week", "start": D0 + 6 * DAY, "since": D0 + 6 * DAY}, got["folded"]
    assert got["recount"]["amt"] == 3 and got["recount"]["dca"]["usd"] == 25, got["recount"]
    assert got["none"] is None


def test_both_holding_forms_carry_the_plan():
    if not _node():
        return
    got = _cx._run(STORE + f"""Date.now = () => {NOW} * 1000;
CX.board = {{ coins: [{{ id: "bitcoin", name: "Bitcoin", sym: "BTC", price: 200, rank: 1 }}] }};
CX.file = {{ bitcoin: {{ at: 0, doc: {{ daily: {json.dumps(DAILY)} }} }} }};
localStorage.setItem("qb_cx_holdings", JSON.stringify({{ bitcoin: {{ amt: 1, cost: null,
  dca: {{ usd: 10, every: "day", start: {D0 + 2 * DAY}, since: {D0 + 7 * DAY} }} }} }}));
process.stdout.write(JSON.stringify({{ coin: cxHoldingHTML(CX.board.coins[0]), home: cxHomeFormHTML(CX.board, true) }}));""")
    for where, html in got.items():
        _cx._clean(html, where)
        assert 'name="dca_usd" value="10"' in html and 'value="2026-12-05"' in html, (where, html[:400])
        assert "2 buys added since you saved" in html and "before fees" in html, (where, html)
    assert "with your DCA buys" in got["coin"], got["coin"]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"{len(tests)} tests passed.")
