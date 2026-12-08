"""College basketball's sims draw who sits tonight (engine/simcourtboard SIT_LEAGUES, PLAYS_GAMES; engine/simcourt
PLAYS; college's LEAGUE_VERSION 8; 8 December 2026).

Ethan, 8 December: "We still have more work to do for all game reports and sims". College's sim record ran its graded
men over their ranges far more than under them (minutes 15.8% over and 1.6% under on 246 lines, points 11.8% and
3.3%). A man's minutes were the mean of the games he PLAYED, and a side's 200 were shared out over every man listed:
a reserve who plays 3 minutes in four games of ten was given 3 every night, and the men who play gave up what he never
plays. Replayed on 3,751 real 2025-26 college team-games (each club as the rule reads it that morning), the share-out
gave 15.4 minutes a team-game to men who then sat and the starters played 2.5 more than they were given; with each
man given his minutes times his share of the club's games and a draw a game of whether he plays, 11.7 and 1.4, the
bench's median miss 0.0 against the sims' own median.

What is held here:
  * a man's share of the club's games since his first (the newest PLAYS_GAMES, the newest weighted most) rides on his
    rates (`plays`), and the kept rates are read again for it (RATES_VERSION 4);
  * in college a man the board does not price is given his minutes times his share and carries it to the engine; a
    man the board prices plays, and the NBA's men carry none (its record is inside its ranges and its board prices
    the rotation);
  * the engine draws once a game whether such a man plays: a man drawn out is never sent in, his average over the
    games meets his minutes tonight, and the side's men who play take what he would have had;
  * a man with no share draws nothing, so the NBA's and the WNBA's games play to the bit as before, and only
    college's kept games are played again.

Run directly: `python3 tests/test_college_sims_draw_who_sits.py`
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
from engine import simcourtboard as CB  # noqa: E402


def _game(day: int, mins: float = 20.0) -> dict:
    return {"date": f"2099-01-{day:02d}", "game_id": str(day), "team": "HOM", "starter": mins >= 25, "min": mins,
            "pts": 8.0, "fga": 7.0, "fgm": 3.0, "fta": 2.0, "ftm": 1.0, "fg3a": 2.0, "fg3m": 1.0, "tov": 1.0,
            "ast": 1.0, "oreb": 1.0, "reb": 3.0, "stl": 0.0, "blk": 0.0}


def test_each_man_carries_his_share_of_the_clubs_games():
    every = [_game(d, 30.0) for d in range(20, 0, -1)]                   # newest first, as player_games keeps them
    some = [_game(d, 4.0) for d in (20, 17, 14, 11, 8, 5, 2)]            # four in ten, about
    late = [_game(d, 12.0) for d in (20, 19, 18)]                        # here since the 18th: every game since
    rates = CB.player_rates(None, ["HOM"], (2099,), shots=[], games_by_player={
        "Starter": {"team": "HOM", "games": every}, "Reserve": {"team": "HOM", "games": some},
        "Arrival": {"team": "HOM", "games": late}})["HOM"]
    assert CB.RATES_VERSION == 4, "the kept rates are read again for the share"
    assert rates["Starter"]["plays"] == 1.0 and rates["Arrival"]["plays"] == 1.0, rates
    w = [0.85 ** i for i in range(10)]
    want = sum(wi for wi, d in zip(w, range(20, 10, -1)) if d in (20, 17, 14, 11)) / sum(w)
    assert abs(rates["Reserve"]["plays"] - want) < 1e-3, (rates["Reserve"]["plays"], want)
    assert rates["Reserve"]["min"] == 4.0, "his minutes are still the games he played"


def _rates():
    row = {"minutes": 400.0, "pts": 0.4, "fg3m": 0.05, "ast": 0.1, "oreb": 0.03, "dreb": 0.1, "games": 10,
           "missed": 0}
    return {"HOM": {"Regular": dict(row, min=30.0, plays=1.0), "Reserve": dict(row, min=6.0, plays=0.4),
                    "Priced": dict(row, min=20.0, plays=0.5), "Rare": dict(row, min=0.8, plays=0.3)}}


def test_college_gives_an_unpriced_man_his_share_and_the_nba_does_not():
    assert CB.SIT_LEAGUES == frozenset({"cbb"})
    proj = {"HOM": {"Priced": {"pts": 12.5, "min": 24.0}}}
    t = CB.team_inputs("HOM", {"home": "HOM", "away": "AWY"}, _rates(), proj, set(), league="cbb")["players"]
    assert t["Reserve"]["min"] == 2.4 and t["Reserve"]["plays"] == 0.4, t["Reserve"]
    assert "plays" not in t["Regular"] and t["Regular"]["min"] == 30.0, "a man who plays every game draws nothing"
    assert "plays" not in t["Priced"] and t["Priced"]["min"] == 24.0, "the board prices him tonight: he plays"
    assert "Rare" not in t, "under a minute on the nights he plays, as before"
    n = CB.team_inputs("HOM", {"home": "HOM", "away": "AWY"}, _rates(), proj, set(), league="nba")["players"]
    assert "plays" not in n["Reserve"] and n["Reserve"]["min"] == 6.0, "the NBA's men as they were"


def _inputs(new: bool):
    T = __import__("test_sim_college_basketball")
    x = T._inputs()
    for code in ("HOM", "AWY"):
        pl = x["teams"][code]["players"]
        base = dict(next(iter(pl.values())))
        for k in (1, 2):
            r = dict(base, starter=False, num=90 + k, pos="G")
            if new:
                r["min"], r["plays"] = 2.4, 0.4
            else:
                r["min"] = 6.0
            pl[f"{code} Deep{k}"] = r
    return x


def _play(x, n=600):
    m = C.Match(x)
    C.calibrate(m, C.base_seed("HOM", "AWY", "2026-12-06"), rounds=3, trials=300)
    M = m.pack()
    mins = {i: [] for i in range(len(m.players))}
    for g in range(n):
        st = [0] * (len(m.players) * C.NS)
        C.play(random.Random(5_000_000 + g).random, M, st)
        for i in mins:
            mins[i].append(st[i * C.NS + C.MIN] / 60.0)
    return m, mins


def test_the_engine_draws_who_plays_and_his_side_takes_what_he_leaves():
    old, before = _play(_inputs(False))
    new, after = _play(_inputs(True))
    deep = [i for i, p in enumerate(new.players) if "Deep" in p[0]]
    assert [new.plays[i] for i in deep] == [0.4] * 4 and new.pack()[-1][deep[0]] == 0.4
    for i in deep:
        sat = sum(1 for v in after[i] if v == 0) / len(after[i])
        assert sat >= 0.55, f"{new.players[i][0]} sat {sat:.0%}: drawn out three nights in five, at least"
        mean = statistics.fmean(after[i])
        assert abs(mean - new.target_min[i]) <= 0.35 * new.target_min[i], (mean, new.target_min[i])
    starters = [i for i, p in enumerate(new.players) if new.starter[i]]
    gain = statistics.fmean(statistics.fmean(after[i]) for i in starters) - \
        statistics.fmean(statistics.fmean(before[i]) for i in starters)
    assert gain > 0.4, f"the men who play take what the reserves leave: {gain:+.2f} a starter"


def test_a_league_that_draws_none_plays_to_the_bit_as_before():
    T = __import__("test_sim_basketball")
    m = C.Match(T._inputs())
    assert set(m.plays) == {1.0} and set(m.pack()[-1]) == {1.0}, "an NBA man carries no share: no draw"
    src = (ROOT / "engine" / "simcourt.py").read_text(encoding="utf-8")
    assert "if PLAYS[p] < 1.0 and rand() >= PLAYS[p]:" in src, "a draw only for a man with a chance under 1"
    assert C.league_version("cbb") == 8 and C.league_version("nba") == 7 and C.league_version("wnba") == C.VERSION


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(fns) - fails} tests passed." if not fails else f"\n{fails} of {len(fns)} failed.")
    sys.exit(1 if fails else 0)
