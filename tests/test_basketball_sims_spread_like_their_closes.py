"""The basketball sims' finals spread about the price as each league's finals spread about its closing lines
(engine/simcourt PACE_SD, CBB_RUBBER, RUBBER_CAPS; 7 December 2026, Ethan, of the sims: "fix that and any other
issues with the sims").

Since 7 December each basketball league's sim pass reads how far its finals land from the tape's last pregame prices
(engine/simclose, `closes` on the heartbeat). College's 360 games this season land 12.28 from the closing spread and
16.2 from the closing total; its sims landed 11.06 and 15.00 about their own price, too sure of themselves both
ways, so their cover and over chances leaned too far from even. College's games swing in pace more than its sims'
did (a game's possessions 0.33 times their mean in the league, 0.21 in the sims), and the lead's pull (RUBBER) held
its margin in: a side's own shooting night was tried first and the pull took nearly all of it back. The NBA's 229
games land 13.36 from the closing spread; its sims' 12.76, the pull holding a blowout's lead as tightly as a close
game's (games 31 or more apart 2.8%, the league's box scores about 6%). What is held here:
  * college plays its own pace (PACE_SD) and a lighter pull (CBB_RUBBER), the NBA's pull stops at a 14-point lead
    (RUBBER_CAPS), and each league's Rules.wp_sd (a spread's win chance where no price says it, and the in-game win
    chance) is its sims' margin; the WNBA plays to the bit as before;
  * on the suite's college games (three prices, the same seeds before and after), the margin and the total spread
    as the closes do, the market's win chance still met;
  * on the suite's NBA game the margin spreads wider with the cap, as the closes do;
  * only the NBA's and college's kept games are played again (league_version: their 7, the WNBA's 3).
What remains (docs/SIM_DATA_AUDIT.md 2f): the NBA's total spreads 18.9 against the closes' 17.65, 1.5 of its
sample's error, re-read at 500 games.

Run directly: `python3 tests/test_basketball_sims_spread_like_their_closes.py`
"""
from __future__ import annotations

import importlib
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simcourt as C  # noqa: E402

FIXTURE = {"nba": "test_sim_basketball", "cbb": "test_sim_college_basketball", "wnba": "test_sim_wnba"}


class _Old:
    """The engine as it played before 7 December (the shared pull and pace, no cap of its own) until closed."""

    def __enter__(self):
        self.keep = (dict(C.PACE_SD), dict(C.RUBBER_CAPS), C.NCAA.rubber)
        C.PACE_SD.clear()
        C.RUBBER_CAPS.clear()
        C.NCAA.rubber = C.RUBBER
        return self

    def __exit__(self, *exc):
        C.PACE_SD.update(self.keep[0])
        C.RUBBER_CAPS.update(self.keep[1])
        C.NCAA.rubber = self.keep[2]
        return False


def _spread(league: str, prices, n: int) -> dict:
    """The suite's game of ``league`` at each home chance in ``prices``, calibrated and played ``n`` times from fixed
    seeds: the margin's and the total's sd about each price's own mean, and the home side's win share at each."""
    T = importlib.import_module(FIXTURE[league])
    mar, tot, wins = [], [], []
    for k, ph in enumerate(prices):
        m = C.Match(T._inputs(p_home=ph))
        C.calibrate(m, C.base_seed("HOM", "AWY", "2026-12-06"), rounds=3, trials=300)
        M = m.pack()
        a_, h_ = [], []
        for g in range(n):
            r = C.play(random.Random(2_000_000 + k * 100_000 + g).random, M, [0] * (len(m.players) * C.NS))
            a_.append(r[0])
            h_.append(r[1])
        mm = statistics.fmean(h - a for a, h in zip(a_, h_))
        mt = statistics.fmean(a + h for a, h in zip(a_, h_))
        mar += [h - a - mm for a, h in zip(a_, h_)]
        tot += [a + h - mt for a, h in zip(a_, h_)]
        wins.append(sum(1 for a, h in zip(a_, h_) if h > a) / n)
    return {"margin": statistics.pstdev(mar), "total": statistics.pstdev(tot), "wins": wins}


def test_each_league_plays_its_own_spread_and_the_wnba_as_it_did():
    assert C.PACE_SD == {"cbb": 0.042} and C.GAME_PACE_SD == 0.015
    assert C.NCAA.rubber == C.CBB_RUBBER == 0.002 and C.NBA.rubber == C.WNBA.rubber == C.RUBBER == 0.0047
    assert C.RUBBER_CAPS == {"nba": 14} and C.RUBBER_CAP == 25
    assert C.NBA.wp_sd == 13.5 and C.NCAA.wp_sd == 12.5 and C.WNBA.wp_sd == 11.0
    # the WNBA's games play to the bit as before: it is in none of the tables
    T = importlib.import_module(FIXTURE["wnba"])
    m = C.Match(T._inputs())
    M = m.pack()
    now = [C.play(random.Random(7 + i).random, M, [0] * (len(m.players) * C.NS)) for i in range(40)]
    with _Old():
        before = [C.play(random.Random(7 + i).random, M, [0] * (len(m.players) * C.NS)) for i in range(40)]
    assert now == before


def test_college_spreads_as_its_closes_do():
    prices = (0.55, 0.70, 0.85)
    new = _spread("cbb", prices, 1000)
    with _Old():
        old = _spread("cbb", prices, 1000)
    # the closes (360 games): the margin 12.28, the total 16.2; the sims' were 11.06 and 15.00
    assert old["margin"] < 11.5 and old["total"] < 15.4, old
    assert 11.9 <= new["margin"] <= 13.0, new
    assert 15.5 <= new["total"] <= 16.8, new
    # the market's win chance still met at every price
    for ph, w in zip(prices, new["wins"]):
        assert abs(w - ph) < 0.035, (ph, w)
    # the win spread says the sims' own margin
    assert abs(C.NCAA.wp_sd - new["margin"]) < 0.6, (C.NCAA.wp_sd, new["margin"])


def test_the_nbas_margin_spreads_as_its_closes_do():
    new = _spread("nba", (0.64,), 1500)
    with _Old():
        old = _spread("nba", (0.64,), 1500)
    # the closes (229 games): 13.36; the sims' were 12.76 with the pull held to a 25-point lead
    assert new["margin"] > old["margin"] + 0.3, (new, old)
    assert 12.9 <= new["margin"] <= 14.0, new
    assert abs(new["wins"][0] - 0.64) < 0.035, new
    assert abs(C.NBA.wp_sd - new["margin"]) < 0.7, (C.NBA.wp_sd, new["margin"])


def test_only_the_nbas_and_colleges_kept_games_are_played_again():
    assert C.league_version("nba") == 7 and C.league_version("cbb") >= 7, "college's 8: who sits (PLAYS)"
    assert C.league_version("wnba") == C.VERSION == 3
    import simgame_build as B
    assert B.engine_version("nba") == 7 and B.engine_version("cbb") == C.league_version("cbb")
    assert B.engine_version("wnba") == 3


if __name__ == "__main__":
    random.seed(0)
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(fns) - fails} tests passed.")
    sys.exit(1 if fails else 0)
