"""The football sims lose a starting passer now and then, as the leagues do: hurt or benched at a time drawn evenly
through the game (engine/simgame QB_EXIT), sat down in a game going away (QB_PULL), his side's second passer taking his
throws, his runs and a day a little worse (BACKUP_DAY), so a bet on him carries the chance a real one does.

3 December, Ethan: "keep working harder on the sims for all sports. There's room too improve and be more accurate".
In the 2022-25 regular seasons (the weekly stats) a club's usual passer who threw in a game threw under 20% of its
throws in 1.3% of his games, under 40% in 2.6%, under 60% in 4.1% and under 80% in 6.8%: in games his side lost by 17
or more 22.7%, 14.8% and 9.4% (under 80, 60 and 40%), won by 17 or more 3.3%, 1.2% and 0.8%, the rest 5.1%, 3.1% and
1.9%. College's (its play-by-play, FBS against FBS): 2.3%, 4.8%, 8.6% and 17.5%; lost by 17 or more 30.5% and 17.9%
(under 80 and 60%), won by 17 or more 19.1% and 5.4% (rested), the rest 12.1% under 80% and 3.8% under 40%. The sims'
passer never left. What is held here:
  * each league's exit, its rests and the backup's day are its own, and each side seats its second passer after every
    other man (the club's other passer of late, else a stand-in), never the starter;
  * with the exit at nothing and no rests a game plays as it did, to the bit;
  * on the suite's match (the NFL's and college's), a starter's share of his side's throws falls under each cut about
    as often as the league's, and by how the game ended;
  * the second passer takes the throws, the passer's runs and a worse day: a side scores less once he is in;
  * the board seats the club's other passer (not one who is out, a passer by his position);
  * every kept football game is played again (VERSION 19, college's 20).

Run directly: `python3 tests/test_football_sims_lose_a_starter_now_and_then.py`
"""
from __future__ import annotations

import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import simgame as S  # noqa: E402

_RUN: dict = {}
N = 3000


def _inputs(league: str, **kw) -> dict:
    import importlib
    inp = importlib.import_module("test_sim_game")._inputs(spread=-3.0, total=55.5 if league == "cfb" else 46.5)
    inp = dict(inp, league=league)
    for code, extra in kw.items():
        inp["teams"] = dict(inp["teams"])
        inp["teams"][code] = dict(inp["teams"][code], **extra)
    return inp


def _with(**kw):
    keep = {k: getattr(S, k) for k in kw}
    for k, v in kw.items():
        setattr(S, k, v)

    def undo():
        for k, v in keep.items():
            setattr(S, k, v)
    return undo


def _shares(league: str) -> list:
    """The suite's match in ``league``, calibrated, N games: each side's (the starter's share of its throws, its final
    margin)."""
    if league not in _RUN:
        m = S.Match(_inputs(league))
        S.calibrate(m, S.base_seed("HOM", "AWY", "2026-12-06"), rounds=2, trials=400)
        M = m.pack()
        out = []
        for i in range(N):
            st = [0] * (len(m.players) * S.NS)
            a, h, *_ = S.play(random.Random(7_300_000 + i).random, M, st)
            for o in (0, 1):
                one, two = st[m.qb[o] * S.NS + S.PA], st[m.qb2[o] * S.NS + S.PA]
                out.append((one / (one + two) if one + two else 1.0, (h - a) if o == 1 else (a - h)))
        _RUN[league] = out
    return _RUN[league]


def _rate(rows, cut, sel=lambda m: True) -> float:
    xs = [s for s, m in rows if sel(m)]
    return sum(1 for s in xs if s < cut) / max(1, len(xs))


def test_each_leagues_exit_rest_and_backup_are_its_own():
    assert S.QB_EXIT == {"nfl": 0.05, "cfb": 0.10} and S.BACKUP_DAY == 0.92
    assert S.QB_PULL == {"nfl": ((21, 4, 480, 0.2), (17, 3, 900, 0.15)), "cfb": ((17, 3, 300, 0.6), (24, 3, 300, 0.25))}
    src = (ROOT / "engine" / "simgame.py").read_text()
    assert 'h_exit = QB_EXIT.get(lg_key, 0.0) if len(qbi) > 2 else 0.0' in src
    assert "            qbi[o] = second_\n" in src, "the second passer takes the throws"
    assert "uidx[o] = tuple(second_ if i == first_ else i for i in uidx[o])" in src, "and the passer's runs"
    assert "            env[o] *= BACKUP_DAY\n" in src, "and a day a little worse"


def test_each_side_seats_its_second_passer_last():
    m = S.Match(_inputs("nfl"))
    assert [m.players[i][0] for i in m.qb2] == ["AWY backup QB", "HOM backup QB"], "a stand-in when none is named"
    assert sorted(m.qb2) == [len(m.players) - 2, len(m.players) - 1], "after every other man"
    assert all(m.players[i][2] == "QB" and m.players[i][1] == o for o, i in enumerate(m.qb2))
    m = S.Match(_inputs("nfl", HOM={"qb2": "HOM Relief"}))
    assert m.players[m.qb2[1]][0] == "HOM Relief"
    qb = m.players[m.qb[1]][0]
    m = S.Match(_inputs("nfl", HOM={"qb2": qb}))
    assert m.qb2[1] != m.qb[1] and m.players[m.qb2[1]][0] == "HOM backup QB", "never the starter"


def test_with_no_exit_and_no_rest_a_game_plays_as_it_did():
    # no second passer packed (the games before) and one packed with the exit at nothing: the same games to the bit
    undo = _with(QB_EXIT={"nfl": 0.0, "cfb": 0.0}, QB_PULL={})
    try:
        for league in ("nfl", "cfb"):
            m = S.Match(_inputs(league))
            M = m.pack()
            M2 = (M[:3] + (M[3][:2],) + M[4:])
            for i in range(25):
                a, b, ra, rb = [0] * (len(m.players) * S.NS), [0] * (len(m.players) * S.NS), [], []
                assert S.play(random.Random(9_400 + i).random, M, a, ra) == \
                    S.play(random.Random(9_400 + i).random, M2, b, rb) and a == b and ra == rb, (league, i)
                assert not any(a[m.qb2[o] * S.NS + S.PA] for o in (0, 1))
    finally:
        undo()


def test_an_nfl_starter_leaves_as_often_as_the_leagues():
    rows = _shares("nfl")
    # these 6,000 side-games: under 20/40/60/80% 1.2%, 2.6%, 4.6% and 6.2% (the league's 1.3, 2.6, 4.1 and 6.8%)
    assert 0.006 <= _rate(rows, 0.2) <= 0.02 and 0.018 <= _rate(rows, 0.4) <= 0.035
    assert 0.03 <= _rate(rows, 0.6) <= 0.06 and 0.05 <= _rate(rows, 0.8) <= 0.085
    # by how the game ended: lost by 17 or more 20.4% under 80% (the league's 22.7%), won by 17 or more 2.6% (3.3%),
    # the rest 2.3% under 40% (1.9%)
    assert 0.14 <= _rate(rows, 0.8, lambda m: m <= -17) <= 0.29
    assert _rate(rows, 0.8, lambda m: m >= 17) <= 0.06
    assert 0.012 <= _rate(rows, 0.4, lambda m: -17 < m < 17) <= 0.032


def test_a_college_starter_leaves_and_rests_as_often_as_the_leagues():
    rows = _shares("cfb")
    # these 6,000: 2.6%, 4.4%, 7.0% and 12.5%; won by 17 or more 18.3% under 80% (the league's 19.1%: rested), lost by
    # 17 or more 24.9% (30.5%), the rest 4.1% under 40% (3.8%)
    assert 0.015 <= _rate(rows, 0.2) <= 0.035 and 0.03 <= _rate(rows, 0.4) <= 0.06
    assert 0.12 <= _rate(rows, 0.8, lambda m: m >= 17) <= 0.27
    assert 0.17 <= _rate(rows, 0.8, lambda m: m <= -17) <= 0.34
    assert 0.025 <= _rate(rows, 0.4, lambda m: -17 < m < 17) <= 0.055


def test_the_second_passer_takes_the_throws_the_runs_and_a_worse_day():
    # half the starters hurt and none rested: the sides whose second passer came in score less than with the same
    # games' second passer as good as the starter
    m = S.Match(_inputs("nfl"))
    M = m.pack()
    got = {}
    for day in (S.BACKUP_DAY, 1.0):
        undo = _with(QB_EXIT={"nfl": 0.5, "cfb": 0.5}, QB_PULL={}, BACKUP_DAY=day)
        try:
            pts, runs = [], 0
            for i in range(2000):
                st = [0] * (len(m.players) * S.NS)
                a, h, *_ = S.play(random.Random(9_600 + i).random, M, st)
                for o in (0, 1):
                    if st[m.qb2[o] * S.NS + S.PA]:
                        pts.append((a, h)[o])
                        runs += st[m.qb2[o] * S.NS + S.RA]
            got[day] = (statistics.fmean(pts), len(pts), runs)
        finally:
            undo()
    worse, same = got[S.BACKUP_DAY], got[1.0]
    assert worse[1] > 1500 and worse[2] > 0, worse         # he came in about half the time and ran the passer's runs
    assert worse[0] < same[0] - 0.3, (worse, same)


def test_the_board_seats_the_clubs_other_passer():
    from engine import simgameboard as SB
    games = [(2026, w, {"HOM Quarterback": {"pass_att": 33.0, "rush_att": 3.0, "rush_yds": 12.0},
                        "HOM Relief": {"pass_att": 6.0 if w in (3, 6) else 0.0},
                        "HOM Hurt": {"pass_att": 20.0 if w == 7 else 0.0},
                        "HOM Receiver 1": {"targets": 9.0, "receptions": 6.0, "rec_yds": 80.0, "pass_att": 1.0},
                        "HOM Back": {"rush_att": 18.0, "rush_yds": 80.0}})
             for w in range(1, 9)]
    for _s, _w, g in games:
        for k in [p for p, v in g.items() if not any(v.values())]:
            del g[k]
    logs = {"games": games, "positions": {"HOM Receiver 1": "WR"}, "kicker": "HOM Kicker", "kick_rate": 0.9}
    out = SB.out_players({"sports": {"nfl": [{"player": "HOM Hurt", "status": "Out"}]}})
    t = SB.team_inputs("HOM", logs, {"HOM Quarterback": {"pass_yds": 240.0}}, out)
    assert t["qb"] == "HOM Quarterback" and t["qb2"] == "HOM Relief", t.get("qb2")  # not the man out, not a receiver
    t = SB.team_inputs("HOM", logs, {"HOM Quarterback": {"pass_yds": 240.0}}, set())
    assert t["qb2"] == "HOM Hurt", "the other passer with the most throws of late"
    lone = {"games": [(2026, w, {"HOM Quarterback": {"pass_att": 30.0},
                                 "HOM Back": {"rush_att": 15.0, "rush_yds": 60.0}}) for w in range(1, 9)],
            "positions": {}}
    assert SB.team_inputs("HOM", lone, {}, set())["qb2"] is None, "none, and the game seats a stand-in"


def test_every_kept_football_game_is_played_again():
    # 19 for this, college's 20; since, the NFL's 21 (tests/test_football_sims_lose_a_receiver_now_and_then)
    assert S.VERSION >= 19 and S.league_version("cfb") >= 20 and S.league_version("nfl") == S.VERSION
    out = S.run(_inputs("nfl"), trials=80, date="2099-01-01", cal_rounds=1, cal_trials=60)
    assert out["version"] == S.VERSION
    names = [r[0] for r in out["roster"]]
    assert "AWY backup QB" in names and "HOM backup QB" in names, "on the roster (the defenders seat after him)"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
