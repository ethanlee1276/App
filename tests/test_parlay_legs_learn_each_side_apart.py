"""A parlay leg's market learns its overs and its unders apart (14 December 2026).

The owner, of the NBA's game reports and parlays: "we do a lot of under assists and under rebounds that are not
hitting", and why so few overs. The legs' learned correction (engine/legfit) moved a market's overs and unders by one
shift, and on the record they do not miss alike: the NBA's rebound overs hit 66.5% where we said 62.7% and its unders
56.7% where we said 59.0%; its assists legs (nearly all overs) 71.2% where we said 63.5%, its steals legs (nearly all
unders) 64.5% where we said 66.0%. These hold:

  * where a market's legs ride both sides, each side with MARKET_MIN_N graded legs learns its own shift under
    "market|SIDE", the way the market learns its own (held out on its newest legs), and the market keeps its own;
  * a market one side of learns no side cell (its market's is its side's), nor does a side short of MARKET_MIN_N;
  * a leg takes its side's shift where its side has one, else its market's (`cell_shift`), in `apply`, in the fit's
    own scoring (`_predict`) and in the census; QB_LEG_SIDES=off gives every leg its market's again;
  * the graded legs carry their side, and every place that reads them still reads them.

Run directly: `python3 tests/test_parlay_legs_learn_each_side_apart.py`
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# ITS OWN FOLDER, NOT THE RUN'S (16 December 2026): run_tests.py hands every file one shared models folder, and this
# file and its neighbour both write and remove leg_fit.json there; run side by side, one removed the other's fit
# mid-test. Run alone, each already had a folder of its own.
os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()

from engine import legfit as LF               # noqa: E402
from engine import modelstate                 # noqa: E402
from engine import parlayledger as PL         # noqa: E402


def _hits(k, rate):
    return ((k * 37) % 100) < round(rate * 100)


def _journal():
    """NBA three-leg tickets, two legs each, every leg its own bet, through November: 150 rebound overs claiming
    62% and hitting 76%, 150 rebound unders claiming 62% and hitting 46%, 100 steals unders claiming 66% and hitting
    66%, 30 assists overs (too few to learn). The books' chance agrees with ours, so only the shifts can move."""
    legs = []
    for k in range(150):
        legs.append(("reb", "OVER", 0.62, _hits(k, 0.76)))
        legs.append(("reb", "UNDER", 0.62, _hits(k + 11, 0.46)))
        if k < 100:
            legs.append(("stl", "UNDER", 0.66, _hits(k + 23, 0.66)))
        if k < 30:
            legs.append(("ast", "OVER", 0.63, _hits(k + 5, 0.70)))
    conn = sqlite3.connect(":memory:")
    PL.ensure_schema(conn)
    for i in range(0, len(legs) - 1, 2):
        cur = conn.execute("INSERT INTO parlays (sport, date, legs_key, parlay_type, n_legs, grade, source, status) "
                           "VALUES ('nba', ?, ?, 'same_game', 2, ?, 'game_three', 'lost')",
                           (f"2026-11-{1 + (i * 28) // len(legs):02d}", f"k{i}", f"A{i}@H{i}"))
        for j, (market, side, p, won) in enumerate(legs[i:i + 2]):
            conn.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, market, side, line, p_final, fair, p_raw, "
                         "status, pool) VALUES (?,?,?,?,?,?,?,?,?,?, 'likely')",
                         (cur.lastrowid, j + 1, f"P{i + j}", market, side, 5.5, p, p, p, "won" if won else "lost"))
    conn.commit()
    return conn


def _fit():
    return LF.fit(_journal(), write=False)["fits"]["nba:three"]


def test_each_side_of_a_two_sided_market_learns_its_own_shift():
    f = _fit()
    cells = f["markets"]
    assert cells["reb|OVER"]["shift"] > 0.2, cells["reb|OVER"]
    assert cells["reb|UNDER"]["shift"] < -0.2, cells["reb|UNDER"]
    assert cells["reb|OVER"]["n"] == 150 and cells["reb|UNDER"]["n"] == 150
    # The market keeps its own, learned on both sides together (they hit 61% where we said 62%: next to nothing).
    assert "reb" in cells and abs(cells["reb"]["shift"]) <= 0.15, cells["reb"]


def test_a_one_sided_market_and_a_short_side_learn_no_side_of_their_own():
    cells = _fit()["markets"]
    assert "stl" in cells and "stl|UNDER" not in cells, sorted(cells)
    assert "ast" not in cells and "ast|OVER" not in cells, sorted(cells)


def test_a_leg_takes_its_sides_shift_and_the_switch_takes_it_back():
    cells = _fit()["markets"]
    over, under = LF.cell_shift(cells, "reb", "Over"), LF.cell_shift(cells, "reb", "UNDER")
    assert over == cells["reb|OVER"]["shift"] and under == cells["reb|UNDER"]["shift"]
    assert LF.cell_shift(cells, "stl", "UNDER") == cells["stl"]["shift"], "no side cell: the market's"
    assert LF.cell_shift(cells, "ast", "OVER") == 0.0 and LF.cell_shift(cells, "reb", None) == cells["reb"]["shift"]
    os.environ[LF.SIDE_ENV] = "off"
    try:
        assert LF.cell_shift(cells, "reb", "UNDER") == cells["reb"]["shift"]
    finally:
        os.environ.pop(LF.SIDE_ENV, None)


def test_the_fit_on_file_moves_an_over_up_and_an_under_down():
    f = _fit()
    path = modelstate.path(LF.FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"fits": {"nba:three": f}}, fh)
    try:
        leg = {"player": "A", "market": "reb", "line": 6.5, "p": 0.62, "fair": 0.62, "odds": -160}
        up = LF.apply(dict(leg, side="OVER"), "nba", "three")
        down = LF.apply(dict(leg, side="Under"), "nba", "three")
        assert up["p"] > 0.66 and up["p_raw"] == 0.62, up
        assert down["p"] < 0.58 and down["p_raw"] == 0.62, down
        # The fit's own scoring reads the side the same way `apply` does.
        assert abs(LF._predict(f, 0.62, 0.62, "reb", "OVER") - up["p"]) < 1e-3
        assert abs(LF._predict(f, 0.62, 0.62, "reb", "UNDER") - down["p"]) < 1e-3
        assert LF.market_shift_for("nba", "three", "reb", "UNDER") == f["markets"]["reb|UNDER"]["shift"]
        # The census carries the side cells beside the markets.
        assert "reb|UNDER" in LF.census("nba")["three"]["markets"]
    finally:
        os.remove(path)


def test_the_graded_legs_carry_their_side():
    rows = LF.graded_legs(_journal())[("nba", "three")]
    assert len(rows[0]) == 8 and {r[7] for r in rows} == {"OVER", "UNDER"}, rows[0]
    assert LF.side_of("Yes") == "OVER" and LF.side_of("no") == "UNDER" and LF.side_of("under") == "UNDER"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
