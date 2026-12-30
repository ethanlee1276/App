"""A normal night is said before the games and after them (30 December 2026).

The owner's parlays lost 72, 54 and 56 units on the three nights to 28 December, and nothing on the site said beforehand
that about 7 in 10 of them lose on a normal night. What these hold:

  * how many of a night's parlays should land is their own chances added up, and the range is wider where parlays share
    a bet, since those land and miss together (engine/nightrange);
  * the Record's calendar carries it on each day with parlays, beside the day's parts and never one of them, counted
    over the very parlays the parts count, and a failure there costs the sentence, not the calendar.

    python3 tests/test_a_normal_night_is_said_before_and_after.py
"""
from __future__ import annotations

import contextlib
import io
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import ledger as L, nightrange as N, parlayledger as PL  # noqa: E402

_BET = ("INSERT OR IGNORE INTO bets (ts, sport, date, game_day, player, market, side, line, odds, hit_prob, grade, stake_units, "
        "stake_dollars, status, category, pnl_units) VALUES ('t',?,?,?,?,'points','OVER',?,-110,0.6,'',?,0,?,?,?)")


def _parlay(conn, status, legs, *, sport="nba", day="2026-12-01", date=None, chance=0.3, source="game_three",
            at_start=1, bets=True):
    """One parlay of ``legs`` (player, line, our chance), and its legs' paper rows (one a leg, however many parlays are
    on it), whose game day is its calendar day."""
    n = conn.execute("SELECT COUNT(*) FROM parlays").fetchone()[0]
    pnl = {"won": 2.5, "lost": -1.0}.get(status)
    cur = conn.execute("INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, grade, source, status, "
                       "pnl_units, notional_units, at_start, assumed_dec, modeled_joint) "
                       "VALUES ('2026-11-28T09:00:00',?,?,?,'same_game',?,'BOS@NYK',?,?,?,1.0,?,3.5,?)",
                       (sport, date or day, f"k{n}", len(legs), source, status, pnl, at_start, chance))
    for i, (player, line, p) in enumerate(legs, start=1):
        conn.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, p_final, status) "
                     "VALUES (?,?,?,'BOS','points','OVER',?,?,?)", (cur.lastrowid, i, player, line, p, status))
        if bets:
            conn.execute(_BET, (sport, date or day, day, player, line, 0.1, "won", PL.PARLAY_LEG_CATEGORY, 0.09))


def _journal():
    """1 December: three report picks, and 24 parlays (22 of a game's own, 2 SGPX), 12 of them on one player; 6 landed.
    2 December: 3 parlays. An NFL night filed under its week; a parlay of a set that was replaced before the start."""
    conn = L.connect(":memory:")
    PL.ensure_schema(conn)
    for player, status in (("A", "won"), ("B", "won"), ("C", "lost")):
        conn.execute(_BET, ("nba", "2026-12-01", "2026-12-01", player, 20.5, 0.1, status, "report",
                            0.0909 if status == "won" else -0.1))
    for i in range(24):
        first = ("Tatum", 26.5, 0.6) if i < 12 else (f"One {i}", 26.5, 0.6)
        _parlay(conn, "won" if i % 4 == 0 else "lost", [first, (f"Two {i}", 8.5, 0.7), (f"Three {i}", 4.5, 0.7)],
                source="sgpx_props" if i > 21 else "game_three")
    for i, status in enumerate(("won", "lost", "lost")):
        _parlay(conn, status, [(f"Late {i}", 20.5, 0.5)], day="2026-12-02", chance=(0.08, 0.4, 0.5)[i])
    _parlay(conn, "lost", [("Kelce", 60.5, 0.6)], sport="nfl", date="2026-W14", day="2026-12-06")
    _parlay(conn, "open", [("Hill", 60.5, 0.6)], sport="nfl", date="2026-W14", day="2026-12-06")
    _parlay(conn, "won", [("Earlier", 60.5, 0.6)], at_start=0)
    conn.commit()
    return conn


def _hand(chances, shared=()):
    """The range by hand: ``shared`` is (how many pairs, one pair's chance of both, the product of their own)."""
    spread = sum(c * (1 - c) for c in chances) + 2 * sum(n * (both - apart) for n, both, apart in shared)
    half = 1.2816 * 1.2 * math.sqrt(spread)
    said = sum(chances)
    return max(0, math.floor(said - half + 0.5)), min(len(chances), math.floor(said + half + 0.5))


def test_the_range_is_wider_where_parlays_share_a_bet():
    alone = [(0.3, [(f"a{i}", 0.6), (f"b{i}", 0.7), (f"c{i}", 0.7)]) for i in range(24)]
    got = N.span(alone)
    assert (got["n"], got["said"]) == (24, 7.2) and (got["lo"], got["hi"]) == _hand([0.3] * 24) == (4, 11), got
    # Twelve of them on one player at 60%: each of the 66 pairs lands together 0.3 x 0.3 / 0.6 of the time.
    one = [(0.3, [("Tatum" if i < 12 else f"a{i}", 0.6), (f"b{i}", 0.7), (f"c{i}", 0.7)]) for i in range(24)]
    got = N.span(one)
    assert (got["lo"], got["hi"]) == _hand([0.3] * 24, [(66, 0.15, 0.09)]) == (2, 13), got
    # Two parlays on the same three bets (0.3 x 0.3 over their 0.294 is 0.306) never land together more than either lands.
    twice = N.sums([(0.3, [("a", 0.6), ("b", 0.7), ("c", 0.7)])] * 2)
    assert abs(twice[1] - (2 * 0.21 + 2 * (0.3 - 0.09))) < 1e-9, twice
    # A leg with no chance of its own takes its parlay's, spread evenly; the sum still sees the bet is shared.
    bare = N.span([(c, [(b, None) for b, _ in bets]) for c, bets in one])
    assert (bare["lo"], bare["hi"]) == _hand([0.3] * 24, [(66, 0.09 / 0.3 ** (1 / 3), 0.09)]) == (2, 12), bare
    # Few parlays: what we expected, and no range that would read "0 to 6".
    assert N.span(alone[:19]) == {"n": 19, "said": 5.7}, N.span(alone[:19])
    # Two leagues share no bet: their sums add up to the night's.
    a, b = N.sums(one[:10]), N.sums([(c, [(("nhl", x), p) for x, p in bets]) for c, bets in one[10:]])
    both = N.sums(one[:10] + [(c, [(("nhl", x), p) for x, p in bets]) for c, bets in one[10:]])
    assert all(abs(x + y - z) < 1e-9 for x, y, z in zip(a, b, both)), (a, b, both)


def test_each_day_says_what_its_parlays_should_have_landed():
    cal = L.report_calendar(_journal())
    days = {d["date"]: d for d in cal["all"]["days"]}
    one = days["2026-12-01"]
    # the day itself is what it was: its picks and its parlays, each counted once, and the parts that add up to it
    assert (one["n"], one["w"], one["l"], one["day_u"]) == (27, 8, 19, round(0.0818 + 6 * 2.5 - 18, 2)), one
    assert set(one["parts"]) == {"picks", "parlays", "sgpx"}, one["parts"]
    assert one["parts"]["parlays"] == {"n": 22, "w": 6, "l": 16, "u": -1.0} and one["parts"]["sgpx"]["n"] == 2, one
    night = one["night"]
    assert (night["n"], night["w"]) == (24, 6) == tuple(sum(one["parts"][k][x] for k in ("parlays", "sgpx")) for x in "nw")
    assert night["said"] == 7.2 and (night["lo"], night["hi"]) == (2, 13), night
    assert "open" not in night, "nothing of that night waits to be graded"
    two = days["2026-12-02"]["night"]
    assert two == {"n": 3, "w": 1, "said": 0.98, "long": 0.08}, "a short night has no range, and its longest shot"
    assert {d["date"]: d["night"] for d in cal["nba"]["days"]}["2026-12-01"] == night, "each league's own"
    # The one still to be graded sits on its Sunday, as the graded ones do, not on the day it was filed.
    assert days["2026-12-06"]["night"] == {"n": 1, "w": 0, "open": 1, "said": 0.3, "long": 0.0}, days["2026-12-06"]
    assert "2026-11-28" not in days


def test_a_failure_costs_the_sentence_and_not_the_calendar():
    conn, whole = _journal(), L.report_calendar(_journal())
    old, said = N.sums, io.StringIO()
    N.sums = lambda tickets: 1 / 0
    try:
        with contextlib.redirect_stdout(said):
            got = L.report_calendar(conn)
    finally:
        N.sums = old
    bare = json.loads(json.dumps(whole))
    for scope in bare.values():
        for d in scope["days"]:
            d.pop("night", None)
    assert json.loads(json.dumps(got)) == bare, "the calendar as it was"
    assert "what a normal night is not worked out" in said.getvalue(), said.getvalue()


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
