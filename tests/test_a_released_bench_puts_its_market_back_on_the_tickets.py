"""A bench the record has lifted puts its market back on the tickets (14 December 2026).

The owner, of the NBA's game reports and parlays: "I'm kind of wondering why we haven't been doing over points for
certain players". The NBA's points were benched on 18 November (stakeplan.MARKET_BENCH: its Edge picks 63-71, -10.2
units), and a benched market is no parlay leg (PARLAYWIN1). A bench lifts by itself once MARKET_RELEASE_N of its
picks graded since make money, and the record's stake plan (web/data/record.json `staked.plan`, read 14 December)
says the NBA's points were staked again after 10 December: 61 graded since, +10.8% at flat stakes. The tickets read
the bench without the stored plan, so it never lifted for them, and since 3 December a report's picks are its
tickets' legs, so no NBA report has posted a points pick since. These hold:

  * the legs read the stored plan (gameparlays.stake_plan): a released bench's market is a leg again, and one still
    benched (the NFL's quarterback completions) is not;
  * with no stored plan, or one that has not released it, the bench holds as before;
  * the heartbeat's count of what became of a report's picks (`_picks_census`) says "benched" only of a bench in force;
  * the plan is read once a build, never per leg, and a plan that cannot be read is no plan (never raises).

Run directly: `python3 tests/test_a_released_bench_puts_its_market_back_on_the_tickets.py`
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import gameparlays as GP          # noqa: E402
from engine import ledger as L                # noqa: E402

SRC = (ROOT / "engine" / "gameparlays.py").read_text(encoding="utf-8")
RELEASED = {"nba": {"benched_markets": {"pts": {"since": "2026-11-18", "released": "2026-12-10", "n": 61,
                                                "roi": 0.1083, "words": "points"}}},
            "nfl": {"benched_markets": {"pass_cmp": {"since": "2026-11-18", "released": None, "n": 27,
                                                     "roi": -0.1365, "words": "quarterback completions"}}}}
GAME = {"home": "BOS", "away": "NYK", "date": "2099-11-12", "kickoff": "19:30"}


def _row(player, market, side, line, p, odds=-220, team="BOS", position="F"):
    return {"player": player, "team": team, "opponent": "NYK", "home": "BOS", "away": "NYK", "position": position,
            "market": market, "market_label": market, "side": side, "line": line, "odds": odds, "book": "DraftKings",
            "model_prob": p, "implied_prob": p, "bettable": True, "game_date": "2099-11-12",
            "kickoff": "2099-11-12T19:30:00-05:00"}


def _board():
    return {"date": "2099-11-12", "games": [dict(GAME)], "recommendations": [],
            "most_likely": [_row("Scoring Wing", "pts", "Over", 14.5, 0.66), _row("Good Wing", "reb", "Over", 4.5, 0.66),
                            _row("Point Guard", "ast", "Over", 5.5, 0.66)]}


class _Plan:
    """ledger.stake_plan as the export left it, for one block."""

    def __init__(self, plan):
        self.plan, self.was = plan, None

    def __enter__(self):
        self.was = L.stake_plan
        L.stake_plan = lambda conn=None: self.plan
        GP._BOARD_LEGS.clear()
        return self

    def __exit__(self, *exc):
        L.stake_plan = self.was
        GP._BOARD_LEGS.clear()
        return False


def test_a_released_bench_lets_its_market_ride_and_one_in_force_does_not():
    with _Plan(RELEASED):
        got = {l["player"]: l["market"] for l in GP.legs_for(_board(), "nba")}
    assert got.get("Scoring Wing") == "pts", got
    assert {"Good Wing", "Point Guard"} <= set(got), got
    for plan in ({}, {"nba": {"benched_markets": {"pts": {"since": "2026-11-18", "released": None}}}}):
        with _Plan(plan):
            got = {l["player"] for l in GP.legs_for(_board(), "nba")}
        assert "Scoring Wing" not in got and {"Good Wing", "Point Guard"} <= got, (plan, got)
    # The NFL's completions are still benched under the same plan: only a released bench lifts.
    with _Plan(RELEASED):
        nfl = {"date": "2099-11-12", "games": [{"home": "WAS", "away": "DAL", "date": "2099-11-12", "kickoff": "13:00"}],
               "recommendations": [], "most_likely": [
                   dict(_row("Field General", "pass_cmp", "Over", 19.5, 0.70, team="WAS", position="QB"),
                        opponent="DAL", home="WAS", away="DAL"),
                   dict(_row("Field General", "pass_yds", "Over", 210.5, 0.70, team="WAS", position="QB"),
                        opponent="DAL", home="WAS", away="DAL")]}
        markets = {l["market"] for l in GP.legs_for(nfl, "nfl")}
    assert "pass_cmp" not in markets and "pass_yds" in markets, markets


def test_the_census_says_benched_only_of_a_bench_in_force():
    # A report's points pick at a line no leg holds: benched while the bench holds, another line once it lifts.
    pick = _row("Scoring Wing", "pts", "Over", 16.5, 0.60)
    with _Plan({}):
        held = GP._picks_census(_board(), "nba", dict(GAME), [pick])
    with _Plan(RELEASED):
        lifted = GP._picks_census(_board(), "nba", dict(GAME), [pick])
    assert held == {"benched": 1}, held
    assert "benched" not in lifted and lifted.get("other_line") == 1, lifted


def test_the_plan_is_read_once_a_build_and_a_broken_one_is_no_plan():
    calls = []

    def count(conn=None):
        calls.append(1)
        return RELEASED
    was = L.stake_plan
    L.stake_plan = count
    try:
        GP._BOARD_LEGS.clear()
        GP.legs_for(_board(), "nba")
        assert len(calls) == 1, f"read {len(calls)} times for one board"
    finally:
        L.stake_plan = was
    for broken in (lambda conn=None: 1 / 0, lambda conn=None: ["not", "a", "plan"], lambda conn=None: None):
        L.stake_plan = broken
        try:
            assert GP.stake_plan() == {}
            GP._BOARD_LEGS.clear()
            assert "Scoring Wing" not in {l["player"] for l in GP.legs_for(_board(), "nba")}, "no plan: the bench holds"
        finally:
            L.stake_plan = was
    GP._BOARD_LEGS.clear()


def test_both_bench_reads_carry_the_plan_and_the_why_is_in_its_words():
    assert SRC.count("market_benched(sport, leg.get(\"market\"), plan)") == 1
    assert SRC.count("market_benched(sport, k[1], plan)") == 1
    assert "market_benched(sport, leg.get(\"market\"))" not in SRC and "market_benched(sport, k[1])" not in SRC
    body = SRC[SRC.index("def stake_plan() -> dict:"):SRC.index("#: A QUARTERBACK'S PASS-ATTEMPT OVER RIDES NO TICKET")]
    for words in ("released on 10 December (61 graded since", "+10.8% at flat stakes", "since 3 December",
                  "why we haven't been doing over points"):
        assert words in body, words


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
