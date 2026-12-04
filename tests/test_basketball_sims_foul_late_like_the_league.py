"""The basketball sims foul late as each league's side behind does: by the lead it chases, from a time off the shot
clock or a set time, at each possession with its own chance (engine/simcourt LATE_FOUL, LATE_FOUL_BEFORE), so a
side's free throws spread as the league's do and a lead late is not pushed past the margins the league's games end on.

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
Against the 2024-26 regular seasons' box scores (each side's free throws against its own season and the opponent's),
an NBA side's free throws spread 1.97 times their mean, alike however the game ended, its winner shooting 3.1 more than
its usual where the game was decided by 4-6 and 1.3 by 7-10, and a small favourite's final margins come about as often
a point at 4-6 as at 1-3 and 7-10 (college: 2.27, 2.9 and 2.7, 4-6 its likeliest margins). The sims' side behind
fouled from any lead of 4 to 10 in the last minute, every possession: free throws spread 2.76 (college 2.87), a 7-10
winner shot 6.5 more (5.9), 8.3 of them on the take fouls, and a 4-6 margin came about a third less often a point
than a 1-3 one: the ahead's free throws pushed the lead on. What is held here:
  * each league's table is its own (the NBA's, college's; the WNBA's the rule before), and the rule before is the
    table before, every lead's time as the old thresholds' and every chance 1;
  * the WNBA's games play to the bit as before, and a league whose table is the rule before plays as before;
  * on the suite's NBA and college games at three prices, from the same seeds with the league's table and the rule
    before: a side's free throws spread less and alike by the margin, a 7-10 winner's take-foul free throws are a few,
    and a 4-6 margin comes about as often a point as a 1-3 one;
  * the games still win and go over as the market says;
  * only the NBA's and college's kept games are played again (league_version: their 5, the WNBA's 3).

Run directly: `python3 tests/test_basketball_sims_foul_late_like_the_league.py`
"""
from __future__ import annotations

import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simcourt as C  # noqa: E402

FIXTURE = {"nba": "test_sim_basketball", "cbb": "test_sim_college_basketball", "wnba": "test_sim_wnba"}
#: each league's three prices: the home side's chance, its spread, the total
PRICES = {"nba": ((0.55, -1.5, 226.5), (0.64, -4.5, 228.5), (0.80, -10.5, 230.5)),
          "cbb": ((0.55, -1.5, 145.5), (0.70, -6.5, 145.5), (0.85, -13.5, 145.5))}
N = 1200
_RUN: dict = {}


def _matches(league: str) -> list:
    """The suite's game in ``league`` at its three prices, each calibrated once at the engine's own settings."""
    if ("m", league) not in _RUN:
        import importlib
        T = importlib.import_module(FIXTURE[league])
        out = []
        for k, (ph, sp, tot) in enumerate(PRICES[league]):
            m = C.Match(T._inputs(p_home=ph, total=tot, spread=sp))
            C.calibrate(m, C.base_seed("HOM", "AWY", "2026-12-06") + k, rounds=2, trials=300)
            out.append((m, m.pack()))
        _RUN[("m", league)] = out
    return _RUN[("m", league)]


def _with_table(league: str, table):
    """The engine's late fouls for ``league`` set to ``table`` (None: the rule before) until the undo is called."""
    keep = dict(C.LATE_FOUL)
    if table is None:
        C.LATE_FOUL.pop(league, None)
    else:
        C.LATE_FOUL[league] = table

    def undo():
        C.LATE_FOUL.clear()
        C.LATE_FOUL.update(keep)
    return undo


def _games(league: str, new: bool) -> list:
    """N games at each price from the same seeds, the league's table or the rule before: each game's sides' free
    throws, the take fouls' free throws, the final score and the price."""
    key = (league, new)
    if key not in _RUN:
        rows = []
        undo = _with_table(league, C.LATE_FOUL[league] if new else None)
        try:
            for k, (m, M) in enumerate(_matches(league)):
                side_of = {p: (0 if p in m.side_players[0] else 1) for p in range(len(m.players))}
                for i in range(N):
                    st, rec = [0] * (len(m.players) * C.NS), []
                    a, h, *_ = C.play(random.Random(6_100_000 + k * 100_000 + i).random, M, st, rec)
                    fta = [sum(st[p * C.NS + C.FTA] for p in m.side_players[o]) for o in (0, 1)]
                    take, last = [0, 0], None
                    for e in rec:
                        if e[2] == C.FOUL:
                            last = e[6]
                        elif e[2] == C.FT and last == C.TAKE_F:
                            take[side_of[e[4]]] += 1
                    rows.append((fta, take, a, h, k))
        finally:
            undo()
        _RUN[key] = rows
    return _RUN[key]


def _read(rows: list) -> dict:
    """A side's free throws' variance over mean (all, and where the game was decided by 4-10), the 7-10 winner's
    take-foul free throws, and the final margin's share a point at 1-3, 4-6 and 7-10."""
    mu = {}
    for k in {r[4] for r in rows}:
        mu[k] = [statistics.fmean(r[0][o] for r in rows if r[4] == k) for o in (0, 1)]
    sq = mean = sq_mid = mean_mid = 0.0
    take_710, n_710 = 0, 0
    by = {"1-3": 0, "4-6": 0, "7-10": 0}
    for fta, take, a, h, k in rows:
        mg = abs(h - a)
        for o in (0, 1):
            d2 = (fta[o] - mu[k][o]) ** 2
            sq += d2
            mean += mu[k][o]
            if 4 <= mg <= 10:
                sq_mid += d2
                mean_mid += mu[k][o]
        if 7 <= mg <= 10:
            take_710 += take[1 if h > a else 0]
            n_710 += 1
        for b, (lo, hi) in (("1-3", (1, 3)), ("4-6", (4, 6)), ("7-10", (7, 10))):
            by[b] += lo <= mg <= hi
    n = len(rows)
    return {"vm": sq / mean, "vm_mid": sq_mid / mean_mid, "take_710": take_710 / max(1, n_710),
            "pt": {b: v / n / (3 if b != "7-10" else 4) for b, v in by.items()}}


def test_each_leagues_late_fouls_are_its_own():
    assert set(C.LATE_FOUL) == {"nba", "cbb"}, "the WNBA's are not measured: it keeps the rule before"
    for lg, table in C.LATE_FOUL.items():
        assert all(len(t) == 3 and 0.0 < t[2] <= 1.0 for t in table), lg
        assert table[0][2] == table[1][2] == 1.0, "a point or two down with the shot clock off: always"
        assert all(t[2] < 1.0 for t in table[6:]), "seven or more down: some nights it lets the game go"
    src = (ROOT / "engine" / "simcourt.py").read_text()
    assert "lfoul = LATE_FOUL.get(RU.league, LATE_FOUL_BEFORE)" in src
    assert "lfoul[lead - 1][2] >= 1.0 or rand() < lfoul[lead - 1][2]" in src


def test_the_rule_before_is_the_table_before():
    # one or two points down from the shot clock's length less 2, three from its length and 11, four to ten from a
    # minute, every time; nothing past ten
    assert len(C.LATE_FOUL_BEFORE) == 10
    for sc in (24.0, 30.0):
        for lead in range(1, 11):
            off, sec, ch = C.LATE_FOUL_BEFORE[lead - 1]
            old = sc - 2.0 if lead <= 2 else sc + 11.0 if lead == 3 else max(sc + 11.0, 60.0)
            assert max(sc + off, sec) == old and ch == 1.0, (sc, lead)


def test_the_wnba_and_the_rule_before_play_as_they_did():
    import importlib
    m = C.Match(importlib.import_module(FIXTURE["wnba"])._inputs())
    M = m.pack()
    out = []
    for table in (None, C.LATE_FOUL["nba"]):
        undo = _with_table("nba", table)
        try:
            recs = []
            for i in range(60):
                st, rec = [0] * (len(m.players) * C.NS), []
                recs.append((C.play(random.Random(6_900_000 + i).random, M, st, rec), st, rec))
        finally:
            undo()
        out.append(recs)
    assert out[0] == out[1], "the NBA's table never reaches the WNBA's games"
    # a league whose table is the rule before plays its games as with no table at all
    m = C.Match(importlib.import_module(FIXTURE["nba"])._inputs())
    M = m.pack()
    out = []
    for table in (None, C.LATE_FOUL_BEFORE):
        undo = _with_table("nba", table)
        try:
            recs = []
            for i in range(60):
                st, rec = [0] * (len(m.players) * C.NS), []
                recs.append((C.play(random.Random(6_950_000 + i).random, M, st, rec), st, rec))
        finally:
            undo()
        out.append(recs)
    assert out[0] == out[1]


def test_an_nba_side_behind_fouls_late_as_the_leagues_does():
    new, old = _read(_games("nba", True)), _read(_games("nba", False))
    # a side's free throws: the league's 1.97, alike by the margin (2.10 where decided by 4-10); 2.34 and 2.76 here
    assert new["vm"] <= 2.6 and new["vm"] < old["vm"] - 0.2, (new["vm"], old["vm"])
    assert new["vm_mid"] < new["vm"] * 1.15 and old["vm_mid"] > old["vm"] * 1.15, (new, old)
    # a 7-10 winner's take-foul free throws: about 1 with the table, 8 with the rule before
    assert new["take_710"] <= 2.5 and old["take_710"] >= 5.0, (new["take_710"], old["take_710"])
    # a 4-6 margin as often a point as a 1-3 one (the league's), not a quarter less: 0.93 and 0.73 here
    r_new, r_old = new["pt"]["4-6"] / new["pt"]["1-3"], old["pt"]["4-6"] / old["pt"]["1-3"]
    assert r_new >= 0.85 and r_new >= r_old + 0.1, (new["pt"], old["pt"])


def test_a_college_side_behind_fouls_late_as_the_leagues_does():
    new, old = _read(_games("cbb", True)), _read(_games("cbb", False))
    # the league's 2.27, alike by the margin (2.37 where decided by 4-10); 2.46 and 2.87 here
    assert new["vm"] <= 2.7 and new["vm"] < old["vm"] - 0.2, (new["vm"], old["vm"])
    assert new["vm_mid"] < new["vm"] * 1.15 and old["vm_mid"] > old["vm"] * 1.15, (new, old)
    assert new["take_710"] <= 2.5 and old["take_710"] >= 4.5, (new["take_710"], old["take_710"])
    # the league's 4-6 margins its likeliest a point (1.08 of 1-3's); 0.80 here, 0.57 with the rule before
    r_new, r_old = new["pt"]["4-6"] / new["pt"]["1-3"], old["pt"]["4-6"] / old["pt"]["1-3"]
    assert r_new >= 0.7 and r_new >= r_old + 0.12, (new["pt"], old["pt"])


def test_the_games_still_win_and_go_over_as_the_market_says():
    # the middle price calibrated four rounds as a kept game is (two leave the side ahead's fewer free throws short)
    import importlib
    for league in ("nba", "cbb"):
        ph, sp, tot = PRICES[league][1]
        m = C.Match(importlib.import_module(FIXTURE[league])._inputs(p_home=ph, total=tot, spread=sp))
        C.calibrate(m, C.base_seed("HOM", "AWY", "2026-12-06") + 1, rounds=4, trials=600)
        M = m.pack()
        wins = overs = 0
        for i in range(1500):
            st = [0] * (len(m.players) * C.NS)
            a, h, *_ = C.play(random.Random(6_200_000 + i).random, M, st)
            wins += h > a
            overs += a + h > tot
        assert abs(wins / 1500 - ph) < 0.035, (league, ph, wins / 1500)
        assert 0.42 <= overs / 1500 <= 0.58, (league, tot, overs / 1500)


def test_only_the_nbas_and_colleges_kept_games_are_played_again():
    # 5 for this; 6 since (tests/test_basketball_sims_draw_each_sides_night)
    assert C.league_version("nba") >= 5 and C.league_version("cbb") >= 5
    assert C.league_version("wnba") == C.VERSION == 3
    import simgame_build as B
    assert B.engine_version("nba") == C.league_version("nba") and B.engine_version("cbb") == C.league_version("cbb")
    assert B.engine_version("wnba") == 3


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
