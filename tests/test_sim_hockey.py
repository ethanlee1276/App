"""The NHL's Sim Game (engine/simrink, engine/simrinkboard, simgame_build --league nhl, engine/simrecord,
web/js/simrink.js).

Ethan, 2026-12-01: "after you're all done with the NFL simulation games and perfected that and added everything
we've talked about, then I want you to move on to every other sport, starting with college football, then NHL, NBA,
MLB ... we want this feature added for every single sport."

What is held here:
  * hockey's rules: no game ends tied; extra time is one goal (three on three, then the shootout, whose winner made
    more of his tries); every skater's ice time is the time his units were on the ice and every goalie's the time he
    was in his net; a goalie's shots against are his saves and his goals against, a side's shots on goal are the
    other side's goalies' shots against plus its empty-net goals (a shot on goal at an open net is a goal); a goal's
    power-play, shorthanded and empty-net marks agree with the skaters on the ice; a power-play goal ends the minor
    it was scored on and a minor otherwise runs its two minutes; a goalie is pulled only in the third, his side
    behind, and the record says when he goes back in;
  * the same seed plays the same game; the games played win and go over as the market says; the typical game is the
    median one and ends the way most games do;
  * the board reader: the market, the board's games, its projections and who is out, a shot turned to face the
    right-hand net, each skater's rates and his own shots, the power-play units, the dressed lineup, the goalies, and
    the key a game is played again for;
  * the build plays a hockey board into the members' folder with its own index, record and counts;
  * the record grades a hockey game off its day (a game's logs filed a day late are still its own);
  * the page counts the box score as the engine does, and the tab and the game page's button are open for the NHL.

Run directly: `python3 tests/test_sim_hockey.py`
"""
import gzip
import json
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import simgameboard as SB  # noqa: E402
from engine import simrecord as REC  # noqa: E402
from engine import simrink as R  # noqa: E402
from engine import simrinkboard as RB  # noqa: E402

# a club's skaters by line: (minutes, attempts a sixty, assists a sixty)
F_LINE = ((19.0, 15.5, 1.9), (16.5, 13.0, 1.4), (14.0, 11.0, 1.0), (11.0, 9.5, 0.7))
D_PAIR = ((23.0, 11.5, 1.2), (20.5, 10.0, 0.9), (17.5, 8.5, 0.6))


def _team(code, sv=0.905):
    """A club as engine/simrinkboard hands it over: four lines, three pairs, a spare forward and defenceman, two
    goalies."""
    sk, F, D = {}, [], []
    for k, (toi, att, a60) in enumerate(F_LINE):
        line = []
        for j, pos in enumerate("CLR"):
            name = f"{code} Forward {k + 1}{pos}"
            sk[name] = {"pos": pos, "toi": toi, "att60": att, "a60": a60, "blk60": 1.0, "hit60": 2.5 + k,
                        "pim60": 1.0, "num": 10 + 3 * k + j}
            line.append(name)
        F.append(line)
    for k, (toi, att, a60) in enumerate(D_PAIR):
        pair = []
        for j in range(2):
            name = f"{code} Defence {k + 1}{'LR'[j]}"
            sk[name] = {"pos": "D", "toi": toi, "att60": att, "a60": a60, "blk60": 3.4, "hit60": 3.0, "pim60": 1.1,
                        "num": 2 + 2 * k + j}
            pair.append(name)
        D.append(pair)
    sk[f"{code} Spare Forward"] = {"pos": "C", "toi": 9.0, "att60": 9.0, "a60": 0.6, "num": 40}
    sk[f"{code} Spare Defence"] = {"pos": "D", "toi": 15.0, "att60": 8.0, "a60": 0.5, "num": 44}
    goalies = {f"{code} Starter": {"sv": sv, "games": 20}, f"{code} Backup": {"sv": 0.895, "games": 8}}
    return {"skaters": sk, "goalies": goalies, "starter": f"{code} Starter", "backup": f"{code} Backup",
            "lines": {"forwards": F, "defence": D}, "sog_for": 28.5, "sog_against": 28.5, "proj": {}}


def _inputs(p_home=0.58, p_over=0.5, total=6.0, spread=-1.5):
    return {"league": "nhl", "home": "HOM", "away": "AWY", "date": "2026-12-06", "spread": spread, "total": total,
            "market": {"p_home": p_home, "p_over": p_over, "p_cover": None}, "playoff": False, "league_sog": 28.5,
            "teams": {"HOM": _team("HOM"), "AWY": _team("AWY", 0.9)}}


_PLAYED: dict = {}


def _games(n=2500):
    """``n`` games of the stand-in match, each with its record and its players' lines (played once a run)."""
    if n not in _PLAYED:
        m = R.Match(_inputs())
        M = m.pack()
        out = []
        for i in range(n):
            st = [0] * (len(m.players) * R.NS)
            rec = []
            res = R.play(random.Random(i).random, M, st, rec)
            out.append((res, rec, st))
        _PLAYED[n] = (m, out)
    return _PLAYED[n]


def _side(m, st, o, stat, goalies=False):
    return sum(st[p * R.NS + stat] for p, pl in enumerate(m.players) if pl[1] == o and (pl[2] == "G") == goalies)


def test_no_game_ends_tied_and_extra_time_is_one_goal():
    m, games = _games()
    ot = so = three = ot_starts = 0
    for res, rec, _st in games:
        a, h, x, _first, ra, rh = res[:6]
        assert a != h, "a hockey game always has a winner"
        tries = [r for r in rec if r[2] == R.SO_TRY]
        assert bool(tries) == (x == 2), "the shootout is played only when overtime ends level"
        if not x:
            assert (ra, rh) == (a, h)
            continue
        ot += 1
        assert ra == rh and abs(a - h) == 1 and a + h == ra + rh + 1, "extra time adds the one deciding goal"
        if x == 1:
            last = max(k for k, r in enumerate(rec) if r[2] == R.GOAL)
            assert rec[last][1] == 4, "an overtime game ends on an overtime goal"
            assert all(r[2] in (R.CHANGE, R.END) for r in rec[last + 1:]), "nothing is played after it"
        else:
            so += 1
            made = [sum(r[16] for r in tries if r[3] == o) for o in (0, 1)]
            assert made[0] != made[1] and (made[1] > made[0]) == (h > a), "the shootout's winner made more"
            assert not any(r[2] == R.GOAL and r[1] == 4 for r in rec), "a shootout game had no overtime goal"
        start = next(k for k, r in enumerate(rec) if r[2] == R.START and r[1] == 4)
        sizes = [len(r[16]) for r in rec[start + 1:start + 3] if r[2] == R.CHANGE]
        ot_starts += 1
        three += sizes == [3, 3]
    n = len(games)
    assert 0.12 < ot / n < 0.32 and 0.025 < so / n < 0.12, (ot / n, so / n)
    assert three / ot_starts > 0.8, "overtime is three on three (a penalty carried over aside)"


def test_ice_time_shots_and_goals_add_up():
    m, games = _games()
    for res, rec, st in games:
        a, h, x = res[:3]
        size, last, acc = [5, 5], [0.0, 0.0], [0.0, 0.0]
        net, gt, since = [True, True], [0.0, 0.0], [0.0, 0.0]
        goals, en = [0, 0], [0, 0]
        for r in rec:
            k, o = r[2], r[3]
            if k == R.CHANGE:
                acc[o] += size[o] * (r[0] - last[o])
                last[o], size[o] = r[0], len(r[16])
            elif k == R.START:
                net, since = [True, True], [r[0], r[0]]
            elif k == R.END and r[1] <= 4:
                for q in (0, 1):
                    acc[q] += size[q] * (r[0] - last[q])
                    last[q] = r[0]
                    gt[q] += r[0] - since[q] if net[q] else 0.0
                    since[q], net[q] = r[0], True
            elif k == R.PULL:
                assert net[o]
                gt[o] += r[0] - since[o]
                net[o] = False
            elif k == R.BACK:
                assert not net[o], "a goalie goes back in only from the bench"
                net[o], since[o] = True, r[0]
            elif k == R.GOAL:
                goals[o] += 1
                en[o] += bool(r[16] & 8)
            elif k == R.SHOT_ON:
                assert r[5] >= 0, "a save is a goalie's"
        for o in (0, 1):
            d = 1 - o
            # each skater's minutes are his units' time on the ice, each goalie's his time in his net
            assert abs(_side(m, st, o, R.TOI) - acc[o]) < 1e-6 * acc[o], (o, _side(m, st, o, R.TOI), acc[o])
            assert abs(_side(m, st, o, R.TOI, True) - gt[o]) < 1e-6 * max(1.0, gt[o])
            # a shot on goal is saved or scored; at an open net it is a goal
            assert _side(m, st, o, R.SOG) == _side(m, st, d, R.SA, True) + en[o]
            assert goals[o] == _side(m, st, d, R.GA, True) + en[o] == _side(m, st, o, R.G)
            for p, pl in enumerate(m.players):
                if pl[1] == o and pl[2] == "G":
                    line = st[p * R.NS:(p + 1) * R.NS]
                    assert line[R.SA] == line[R.SV] + line[R.GA]
        for o, final in ((0, a), (1, h)):
            assert final == goals[o] + (1 if x == 2 and final > (a + h - final) else 0), "the shootout counts one"


def test_a_goal_s_marks_agree_with_the_skaters_on_the_ice():
    _m, games = _games()
    seen = {"pp": 0, "sh": 0, "en": 0}
    for _res, rec, _st in games:
        size = [5, 5]
        for r in rec:
            if r[2] == R.CHANGE:
                size[r[3]] = len(r[16])
            if r[2] != R.GOAL:
                continue
            o, d = r[3], 1 - r[3]
            mine, theirs = (r[14], r[15]) if o == 0 else (r[15], r[14])
            # skaters on the ice (the extra attacker counted) tens, the goalie in his net ones
            assert (mine // 10, theirs // 10) == (size[o], size[d]), (r, size)
            n_o, n_d = mine // 10 - (1 - mine % 10), theirs // 10 - (1 - theirs % 10)
            assert bool(r[16] & 2) == (n_o > n_d) and bool(r[16] & 4) == (n_o < n_d), r
            assert bool(r[16] & 8) == (theirs % 10 == 0) and (r[5] == -1) == bool(r[16] & 8), r
            seen["pp"] += bool(r[16] & 2)
            seen["sh"] += bool(r[16] & 4)
            seen["en"] += bool(r[16] & 8)
    assert seen["pp"] > 500 and seen["sh"] > 30 and seen["en"] > 200, seen


def test_a_power_play_goal_ends_the_minor_and_a_minor_runs_two_minutes():
    _m, games = _games()
    served = ended = 0
    for _res, rec, _st in games:
        size, net = [5, 5], [True, True]
        for j, r in enumerate(rec):
            k = r[2]
            if k == R.CHANGE:
                size[r[3]] = len(r[16])
            elif k == R.PULL:
                net[r[3]] = False
            elif k == R.BACK:
                net[r[3]] = True
            elif k == R.START:
                net = [True, True]
            # a plain minor (not one of a coincidental pair) at five on five, all over inside regulation
            if k != R.PENALTY or r[9] == 1 or r[16] != 2 or size != [5, 5] or not all(net) or r[0] + 121 > 3600:
                continue
            d, t0 = r[3], r[0]
            back, ppg, clean = None, None, True
            for x in rec[j + 1:]:
                if x[0] > t0 + 121:
                    break
                if x[2] in (R.PENALTY, R.FIGHT, R.PULL):
                    clean = False
                    break
                if x[2] == R.GOAL and x[3] != d and ppg is None:
                    ppg = x
                if x[2] == R.CHANGE and x[3] == d and len(x[16]) == 5:
                    back = x[0]
                    break
            if not clean or back is None:
                continue
            if ppg is not None:
                assert ppg[16] & 2 and back == ppg[0], "the power-play goal sends the man out of the box"
                ended += 1
            else:
                assert abs(back - (t0 + 120.0)) < 1e-6, "with no goal against, the minor is served in full"
                served += 1
    assert served > 800 and ended > 150, (served, ended)


def test_the_goalie_is_pulled_only_in_the_third_with_his_side_behind():
    _m, games = _games()
    pulled = empty = 0
    for res, rec, _st in games:
        pulls = [r for r in rec if r[2] == R.PULL]
        for r in pulls:
            assert r[1] == 3, "a pull in regulation's last period only"
            o = r[3]
            mine, theirs = (r[12], r[13]) if o == 0 else (r[13], r[12])
            assert mine < theirs, "his side is behind"
            assert r[0] > 3600 - 360, "late in the game"
        pulled += bool(pulls)
        empty += res[9] > 0
    n = len(games)
    assert 0.2 < pulled / n < 0.8 and 0.1 < empty / n < 0.45, (pulled / n, empty / n)


def test_the_same_seed_plays_the_same_game():
    m = R.Match(_inputs())
    base = R.base_seed(m.home, m.away, "2026-12-06")
    runs = R.simulate(m, 40, base)
    for i in (3, 17, 39):
        one, two = R.replay(m, base, i), R.replay(m, base, i)
        assert one == two
        assert (one["away"], one["home"], one["ot"]) == (runs.away[i], runs.home[i], runs.ot[i])
        goals = [sum(line[R.G] for p, line in one["box"].items() if m.players[int(p)][1] == o) for o in (0, 1)]
        so = [1 if one["ot"] == 2 and (one["home"] > one["away"]) == bool(o) else 0 for o in (0, 1)]
        assert [goals[0] + so[0], goals[1] + so[1]] == [one["away"], one["home"]]
        dec = sorted(one["decision"].values())
        assert dec in (["L", "W"], ["OTL", "W"]) and (dec[0] == "OTL") == bool(one["ot"])
    assert R.base_seed("HOM", "AWY", "2026-12-06") != R.base_seed("HOM", "AWY", "2026-12-07")


def test_a_game_plays_to_its_market():
    out = R.run(_inputs(p_home=0.66, p_over=0.44, total=6.5), trials=2000, date="2026-12-06", cal_trials=600)
    assert abs(out["p_home_win"] - 0.66) < 0.045 and abs(out["p_over"] - 0.44) < 0.045, (out["p_home_win"],
                                                                                         out["p_over"])
    assert out["league"] == "nhl" and out["trials"] == 2000 and out["p_tie"] == 0.0
    assert len(out["margin_hist"]) == 13 and len(out["total_hist"]) == 13 and sum(out["margin_hist"]) == 2000
    assert 0.0 < out["p_so"] < out["p_ot"] < 0.4
    typ = out["replays"]["typical"]
    assert typ["home"] > typ["away"] and typ["ot"] == 0, "the favourite wins the typical game, in regulation"
    assert {"upset", "thriller", "blowout"} <= set(out["replays"]), sorted(out["replays"])
    up = out["replays"]["upset"]
    assert up["away"] > up["home"]
    # every player kept has his lines; the starters their saves
    starters = {out["roster"][g][0] for g in (out["units"]["goalies"][0][0], out["units"]["goalies"][1][0])}
    saves = {p["name"]: p["lines"]["saves"]["mean"] for p in out["players"]
             if p["pos"] == "G" and "saves" in p["lines"]}
    assert set(saves) >= starters and all(18 < saves[s] < 34 for s in starters), saves


def test_the_median_game_ends_the_way_most_games_do():
    def runs(ots):
        rr = R.Runs(0)
        for x in ots:
            rr.add((2, 3, x, 1, 2 if x else 2, 2 if x else 3, 0, 0, 0, 0), [])
        return rr
    rr = runs([1, 0, 0, 0, 1, 0, 0, 0, 0])
    # every game 2-3: as near the median as each other, so the first is picked; but most end in regulation
    assert R.pick_game(rr, [], list(range(9))) == 0
    assert R.pick_game(rr, [], list(range(9)), ending=True) == 1
    rr = runs([0, 1, 2, 1, 1, 0, 2, 1, 0])
    assert R.pick_game(rr, [], list(range(9)), ending=True) == 1, "most went to extra time: so does the pick"


def test_a_shot_s_chance_falls_with_distance_and_angle():
    for ang in (0, 20, 45):
        xs = [R.fallback_xg(d, ang) for d in range(4, 70, 3)]
        assert all(p > q for p, q in zip(xs, xs[1:])), ang
    for dist in (8, 25, 50):
        xs = [R.fallback_xg(dist, a) for a in range(0, 90, 10)]
        assert all(p > q for p, q in zip(xs, xs[1:])), dist
    plain = R.fallback_xg(20, 10)
    assert 0.06 < plain < 0.11 and R.fallback_xg(6, 10) > 0.2 and R.fallback_xg(55, 10) < 0.02
    assert R.fallback_xg(20, 10, rebound=True) > R.fallback_xg(20, 10, rush=True) > plain
    assert R.fallback_xg(20, 10, pp=True) > plain and R.fallback_xg(20, 10, "wrap-around") < plain
    assert R.fallback_xg(1, 0, "tip-in", rebound=True, pp=True) == 0.5 and R.fallback_xg(99, 89) == 0.004
    # a point man's shots come from the point, a forward's nearer the net
    d_far = sum(1 for s in R.pool_shots("D", 400, 1) if R.shot_geometry(s[0], s[1])[0] > 45)
    f_far = sum(1 for s in R.pool_shots("C", 400, 1) if R.shot_geometry(s[0], s[1])[0] > 45)
    assert d_far > 200 > 100 > f_far, (d_far, f_far)
    # his own spots are his shots, topped up from his position's only when he has few
    own = [[84.0, 4.0, "tip-in", False, False]] * 20
    tm = R.templates(own, "F", 5)
    assert len(tm) == R.TEMPLATES and all((t[0], t[1], t[2]) == (84.0, 4.0, R.SHOT_TYPES.index("tip-in")) for t in tm)
    few = R.templates(own[:3], "F", 5)
    assert 0 < sum(1 for t in few if (t[0], t[1]) == (84.0, 4.0)) < R.TEMPLATES


def test_the_lineup_never_puts_one_player_on_two_units_at_once():
    t = _team("HOM")
    # a forward short: the spare forward takes the hole; two short, the spare defenceman then a top-six forward
    for gone in ([], ["HOM Forward 2L"], ["HOM Forward 2L", "HOM Forward 4R", "HOM Spare Forward"]):
        tt = json.loads(json.dumps(t))
        for n in gone:
            tt["skaters"].pop(n)
        inp = _inputs()
        inp["teams"]["HOM"] = tt
        m = R.Match(inp)
        F, D = m.F[1], m.D[1]
        on_pairs = {p for pr in D for p in pr}
        assert len(F) == 4 and all(len(ln) == 3 for ln in F) and len(D) == 3 and all(len(pr) == 2 for pr in D)
        assert not on_pairs & {p for ln in F for p in ln}, "a defenceman on a pair is never on a line too"
        assert len(on_pairs) == 6
        if len(gone) == 3:
            dmen = [p for ln in F for p in ln if m.players[p][2] == "D"]
            assert [m.players[p][0] for p in dmen] == ["HOM Spare Defence"]


def _shot_row(name, team, day, kind, dist, ang, strength="EV", game="g1", goal=False, x_side=1, **kw):
    x, y = R._place(dist, ang, 1.0)
    return {"game_id": game, "date": day, "team": team, "opponent": "OPP", "shooter": name, "kind": kind,
            "x": x * x_side, "y": y * x_side, "dist": dist, "angle": ang, "shot_type": "wrist", "rebound": 0,
            "rush": 0, "strength": strength, "empty_net": kw.get("empty_net", 0), "is_goal": int(goal),
            "assist1": kw.get("assist1"), "assist2": None}


def test_the_board_reads_the_market_games_projections_and_who_is_out():
    g = {"home": "HOM", "away": "AWY", "total": 6.0, "spread": -1.5, "home_ml": -150, "away_ml": 130,
         "crowd": {"books": 0.585, "total_line": 6.0, "poly_over": 0.47, "kalshi_over": 0.49, "spread_home_line": 1.5,
                   "poly_home_cover": 0.7}}
    mk = RB.market(g)
    # the books' own vig-free chance; the over where they quote tonight's total; no cover off another line
    assert mk == {"p_home": 0.585, "p_over": 0.48, "p_cover": None}
    assert RB.market(dict(g, crowd={}))["p_home"] == round(RB._vig_free(-150, 130), 4)
    assert RB.market(dict(g, crowd={"total_line": 5.5, "poly_over": 0.6}))["p_over"] is None
    board = {"games": [dict(g, date="2026-12-07", kickoff="2026-12-08T00:00Z", live={"state": "scheduled"}),
                       dict(g, home="CCC", away="DDD", date="2026-12-06", kickoff="2026-12-07T00:30Z"),
                       dict(g, home="EEE", away="FFF", total=None, date="2026-12-05")]}
    games = RB.board_games(board)
    assert [x["home"] for x in games] == ["CCC", "HOM"], "a game with no total is not priced; soonest first"
    assert games[1]["state"] == "pre" and games[1]["market"]["p_home"] == 0.585
    recs = {"recommendations": [
        {"team": "HOM", "player": "A", "market": "sog", "projection": 3.1, "proj_minutes": 19.0},
        {"team": "HOM", "player": "A", "market": "anytime_goal", "projection": 0.42},
        {"team": "HOM", "player": "B", "market": "anytime_goal", "projection": 0.31},
        {"team": "HOM", "player": "B", "market": "goals", "projection": 0.29},
        {"team": "HOM", "player": "C", "market": "points", "projection": 0.9, "injury_status": "Out"},
        {"team": "HOM", "player": "G", "market": "saves", "projection": 27.5, "proj_minutes": 60.0},
        {"team": "HOM", "player": "A", "market": "spread", "projection": 1.0}]}
    pj = RB.projections(recs)["HOM"]
    assert pj["A"] == {"sog": 3.1, "toi": 19.0, "goals": 0.42}, "an anytime goal reads as his goals"
    assert pj["B"] == {"goals": 0.29}, "his goals' own row beats the anytime goal's"
    assert "C" not in pj and pj["G"] == {"saves": 27.5}
    tape = {"HOM": {"injuries": [{"player": "Hurt Guy", "status": "Out"},
                                 {"player": "Sore Guy", "status": "Day-To-Day"},
                                 {"player": "Long Guy", "status": "IR"}]}}
    out = RB.out_players({"tape": tape}, {})
    assert RB._norm("Hurt Guy") in out and RB._norm("Long Guy") in out and RB._norm("Sore Guy") not in out


def test_a_shot_is_turned_to_face_the_right_hand_net():
    r = _shot_row("A", "HOM", "2026-12-01", "sog", 20.0, 30.0)
    x, y = RB._orient(r)
    assert (round(x, 1), round(y, 1)) == (round(r["x"], 1), round(r["y"], 1))
    x2, y2 = RB._orient(_shot_row("A", "HOM", "2026-12-01", "sog", 20.0, 30.0, x_side=-1))
    assert (round(x2, 1), round(y2, 1)) == (round(r["x"], 1), round(r["y"], 1)), "the other end's shot turned round"


def test_each_skater_s_rates_and_shots_are_his_own():
    day = [f"2026-11-{d:02d}" for d in range(30, 10, -1)]
    gbp = {"Shooter": {"team": "HOM", "position": "C", "games": [
        {"date": d, "toi": 18.0, "goals": 1 if i % 4 == 0 else 0, "assists": 1, "sog": 4, "blocks": 0, "hits": 2,
         "pim": 2 if i % 5 == 0 else 0} for i, d in enumerate(day)]},
           "Quiet D": {"team": "HOM", "position": "D", "games": [
               {"date": d, "toi": 21.0, "goals": 0, "assists": 0, "sog": 1, "blocks": 3, "hits": 1, "pim": 0}
               for d in day[:3]]},
           "Netminder": {"team": "HOM", "position": "G", "games": [
               {"date": d, "toi": 60.0, "started": 1, "saves": 27, "shots_against": 30} for d in day[:10]]},
           "Elsewhere": {"team": "OTH", "position": "C", "games": [{"date": day[0], "toi": 15.0}]}}
    shots = []
    for i, d in enumerate(day):
        shots.append(_shot_row("Shooter", "HOM", d, "goal" if i % 4 == 1 else "sog", 12.0, 15.0, game=f"g{i}",
                               goal=i % 4 == 1, strength="PP" if i % 2 else "EV", assist1="Quiet D"))
        shots.append(_shot_row("Shooter", "HOM", d, "miss", 30.0, 40.0, game=f"g{i}", x_side=-1))
        shots.append(_shot_row("Shooter", "HOM", d, "block", 40.0, 20.0, game=f"g{i}"))
    rates = RB.player_rates(None, ["HOM"], (2025, 2026), None, games_by_player=gbp, shots=shots)
    t = rates["HOM"]
    assert set(t["skaters"]) == {"Shooter", "Quiet D"} and set(t["goalies"]) == {"Netminder"}
    me = t["skaters"]["Shooter"]
    mins = 20 * 18.0
    # his attempts a sixty from his sixty attempts, shrunk toward a forward's by PRIOR_MIN minutes
    want = (60 + RB.PRIOR_MIN["att"] * RB.LEAGUE60["F"]["att"] / 60.0) / (mins + RB.PRIOR_MIN["att"]) * 60.0
    assert abs(me["att60"] - round(want, 3)) < 1e-9
    assert abs(me["blk_own"] - round((20 + 60 * 0.23) / (60 + 60.0), 4)) < 1e-9
    assert abs(me["miss"] - round((20 + 80 * 0.29) / (40 + 80.0), 4)) < 1e-9
    # his places: his own unblocked attempts, every one facing the right-hand net
    assert len(me["shots"]) == 40 and all(s[0] >= 25.0 for s in me["shots"])
    # a defenceman with no play-by-play: his attempts read off his shots on goal
    qd = t["skaters"]["Quiet D"]
    want = (3 / RB.ON_NET + RB.PRIOR_MIN["att"] * RB.LEAGUE60["D"]["att"] / 60.0) / (63 + RB.PRIOR_MIN["att"]) * 60.0
    assert abs(qd["att60"] - round(want, 3)) < 1e-9 and "shots" not in qd
    assert t["goalies"]["Netminder"]["sv"] == 0.9 and t["goalies"]["Netminder"]["games"] == 10
    # the power play's first unit off its points and attempts
    assert t["pp"]["units"][0][:2] == ["Shooter", "Quiet D"]
    assert t["pim"] is not None and t["pim"] > 0


def test_the_dressed_lineup_and_the_team_s_goalies():
    sk = {}
    for k in range(14):
        sk[f"F{k}"] = {"pos": "C", "toi": 20.0 - k, "att60": 10.0, "a60": 1.0}
    for k in range(7):
        sk[f"D{k}"] = {"pos": "D", "toi": 24.0 - k, "att60": 8.0, "a60": 0.8}
    rates = {"skaters": sk, "goalies": {"G1": {"sv": 0.91, "games": 15, "starts": 15},
                                        "G2": {"sv": 0.9, "games": 6, "starts": 6},
                                        "G3": {"sv": 0.88, "games": 1, "starts": 1}},
             "pp": {"units": [["F0", "F1", "F2", "D0", "F3"], ["F4", "F5"]],
                    "players": {"F0": {"pp_iff": 40, "pp_assists": 6}}, "games": 20}, "pim": 3.1}
    lines = {"forwards": [{"players": ["F0", "F1", "F2"]}, {"players": ["F3", "F4", "F5"]},
                          {"players": ["F6", "F7", "F8"]}, {"players": ["F9", "F10", "F11"]}],
             "defence": [{"players": ["D0", "D1"]}, {"players": ["D2", "D3"]}, {"players": ["D4", "D5"]}]}
    names, F, D = RB._dressed(rates, lines, {RB._norm("F4"), RB._norm("D1")})
    # the man out's hole goes to the next skater by ice time, each line below moving up, the spare in at the bottom
    assert F == [["F0", "F1", "F2"], ["F3", "F5", "F6"], ["F7", "F8", "F9"], ["F10", "F11", "F12"]], F
    assert D == [["D0", "D2"], ["D3", "D4"], ["D5", "D6"]], D
    assert len(names) == 18 and "F4" not in names and "F13" not in names
    board = {"lines": {"HOM": lines}}
    game = {"tape": {"HOM": {"starter": "G2", "starter_gsax": 4.5, "starter_gsax_games": 18, "sog_for": 31.0,
                             "b2b": True, "likely_backup": "G1", "likely_backup_rate": 0.905}}}
    proj = {"HOM": {"F0": {"sog": 3.3, "toi": 22.0}, "G2": {"saves": 26.0}, "Gone": {"sog": 2.0}}}
    t = RB.team_inputs("HOM", game, board, {"HOM": rates}, proj, set())
    assert t["starter"] == "G2" and t["goalies"]["G2"]["gsax"] == 4.5 and t["goalies"]["G2"]["games"] == 18
    assert t["backup"] == "G1" and t["goalies"]["G1"]["sv"] == 0.91
    assert t["skaters"]["F0"]["toi"] == round(0.5 * 20.0 + 0.5 * 22.0, 2), "the board's minutes beside his own"
    assert t["skaters"]["F0"]["pp_att60"] == round(10.0 * 0.6 + 40 / 20 * 30.0, 3)
    assert t["pp_units"] == [["F0", "F1", "F2", "D0", "F3"]], "a unit of two is no unit"
    assert t["proj"] == {"F0": {"sog": 3.3, "toi": 22.0}, "G2": {"saves": 26.0}}
    assert t["b2b"] and t["sog_for"] == 31.0 and t["pen"] == 3.1
    # a club with fewer than ten skaters on file is not played
    assert RB.game_inputs({"home": "HOM", "away": "AWY", "tape": {}}, board, {"HOM": rates}, proj, set()) is None


def test_a_cent_on_the_market_does_not_play_a_game_again():
    inp = _inputs()
    base = RB.inputs_key(inp, R.VERSION, 10000)
    moved = json.loads(json.dumps(inp))
    moved["market"]["p_home"] = 0.585
    moved["home_ml"] = -160
    assert RB.inputs_key(moved, R.VERSION, 10000) == base, "a cent, or the moneyline's own price, plays nothing again"
    moved["market"]["p_home"] = 0.62
    assert RB.inputs_key(moved, R.VERSION, 10000) != base
    assert RB.inputs_key(inp, R.VERSION + 1, 10000) != base and RB.inputs_key(inp, R.VERSION, 400) != base


def _nhl_db(path):
    """A small hockey history: both clubs' skaters and goalies over twelve games, their logs and attempts."""
    from engine import db as D
    conn = D.connect(path)
    rng = random.Random(3)
    logs, shots = [], []
    for code in ("HOM", "AWY"):
        t = _team(code)
        for k in range(12):
            day = f"2098-12-{20 - k:02d}"
            gid = f"{code}{k}"
            for name, p in t["skaters"].items():
                toi = p["toi"] + rng.uniform(-1.5, 1.5)
                att = max(1, int(p["att60"] * toi / 60.0 + rng.random()))
                sog = goals = 0
                for a in range(att):
                    kind = ("block", "miss", "sog", "sog")[(a + k) % 4]
                    s = R.pool_shots("D" if p["pos"] == "D" else "F", 1, rng.randrange(10 ** 9))[0]
                    dist, ang = R.shot_geometry(s[0], s[1])
                    goal = kind == "sog" and rng.random() < 0.1
                    sog += kind == "sog"
                    goals += goal
                    shots.append((gid, len(shots), day, 2098, code, "OPP", "", name, "", "", "goal" if goal else kind,
                                  s[0], s[1], dist, ang, s[2], "PP" if a == 0 and p["toi"] > 15 else "EV", 0, 0, 0,
                                  int(goal), 1, None, None, None, 0))
                vals = {"toi": round(toi, 2), "goals": goals, "assists": int(rng.random() < 0.3), "sog": sog,
                        "blocks": int(rng.random() * 2.5), "hits": int(rng.random() * 3), "pim": 0, "points": goals}
                logs += [("nhl", 2098, day, gid, code, "OPP", name, p["pos"], 1, mk, float(v))
                         for mk, v in vals.items()]
            for name in t["goalies"]:
                start = name.endswith("Starter") or k % 4 == 0
                if start:
                    logs += [("nhl", 2098, day, gid, code, "OPP", name, "G", 1, mk, v) for mk, v in
                             (("saves", 26.0), ("shots_against", 29.0), ("goals_against", 3.0), ("toi", 60.0),
                              ("started", 1.0))]
    conn.executemany("INSERT INTO player_game_logs (sport, season, period, game_id, team, opponent, player, position, "
                     "home, market, value) VALUES (?,?,?,?,?,?,?,?,?,?,?)", logs)
    conn.executemany("INSERT INTO nhl_shots (game_id, event_id, date, season, team, opponent, shooter_id, shooter, "
                     "goalie_id, goalie, kind, x, y, dist, angle, shot_type, strength, empty_net, rebound, rush, "
                     "is_goal, period, assist1, assist2, t, pulled) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,"
                     "?,?,?,?,?)", shots)
    conn.commit()
    return conn


def test_the_build_plays_a_hockey_board_into_the_members_folder():
    with tempfile.TemporaryDirectory() as d:
        dbp = Path(d) / "h.db"
        _nhl_db(str(dbp)).close()
        lines = {code: {"forwards": [{"players": ln} for ln in _team(code)["lines"]["forwards"]],
                        "defence": [{"players": pr} for pr in _team(code)["lines"]["defence"]]}
                 for code in ("HOM", "AWY")}
        board = {"games": [{"home": "HOM", "away": "AWY", "spread": -1.5, "total": 6.0, "home_ml": -150,
                            "away_ml": 130, "date": "2099-01-01", "kickoff": "2099-01-02T00:00Z",
                            "live": {"state": "scheduled"}, "crowd": {"books": 0.58, "total_line": 6.0,
                                                                       "poly_over": 0.5},
                            "nhl_tape": {"sides": {"HOM": {"starter": "HOM Starter", "starter_sv": 0.912,
                                                           "sog_for": 30.0, "sog_against": 27.0},
                                                   "AWY": {"starter": "AWY Starter", "sog_for": 28.0}}}}],
                 "lines": lines,
                 "recommendations": [{"team": "HOM", "player": "HOM Forward 1C", "market": "sog", "projection": 3.6,
                                      "proj_minutes": 19.5}]}
        bp = Path(d) / "nhl.json"
        bp.write_text(json.dumps(board))
        out = Path(d) / "built"
        state = Path(d) / "state.json"
        code = ("import sys, json; sys.path.insert(0, %r)\n"
                "import engine.db as D\n"
                "o = D.connect\n"
                "D.connect = lambda path=None: o(%r)\n"
                "import engine.simrink as R\n"
                "run = R.run\n"
                "R.run = lambda *a, **k: run(*a, **dict(k, cal_trials=200))\n"
                "import simgame_build\n"
                "sys.exit(simgame_build.main(['--league', 'nhl', '--board', %r, '--out', %r, '--trials', '300',"
                " '--state', %r]))\n") % (str(ROOT), str(dbp), str(bp), str(out), str(state))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "Sim Game (NHL): 1 game(s) played" in r.stdout, r.stdout
        f = out / "nhl_sim_2099-01-01_AWY_HOM.json"
        doc = json.loads(f.read_text())
        assert doc["league"] == "nhl" and doc["trials"] == 300 and doc["replays"]["typical"]["plays"]
        assert doc["market"]["p_home"] == 0.58 and doc["sog_target"][1] > doc["sog_target"][0]
        roster = {r_[0] for r_ in doc["roster"]}
        assert "HOM Forward 1C" in roster and "HOM Starter" in roster and "HOM Spare Forward" not in roster
        assert [doc["roster"][g][0] for g in (doc["units"]["goalies"][1][0],)] == ["HOM Starter"]
        idx = json.loads((out / "nhl_simindex.json").read_text())
        assert idx["league"] == "nhl" and [g["file"] for g in idx["games"]] == [f.name]
        assert not (out / "nfl_simindex.json").exists(), "a hockey pass writes no football file"
        kept = json.loads(gzip.open(out / "sim_record" / "nhl" / "2099-01-01_AWY_HOM.json.gz", "rt").read())
        assert kept["inputs"]["league"] == "nhl" and kept["graded"] is None
        assert json.loads((out / "nhl_simrecord.json").read_text())["league"] == "nhl"
        noted = json.loads(state.read_text())
        assert noted["played"] == 1 and noted["files"] == 1 and set(noted) <= set(SB.STATE_KEYS)
        # the same board again: kept
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
        assert "0 game(s) played" in r.stdout and "1 kept" in r.stdout, r.stdout + r.stderr


def test_the_record_grades_a_hockey_game_off_its_day():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT,"
              " home_score INTEGER, away_score INTEGER, date TEXT)")
    c.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT,"
              " team TEXT, opponent TEXT, market TEXT, value REAL)")
    c.execute("INSERT INTO games VALUES ('nhl', 2026, '2026-12-06', '2026020400', 'HOM', 'AWY', 4, 2, '2026-12-06')")
    # the game's logs filed under the next day (the feed's UTC day); the clubs' next meeting two days on is another's
    c.execute("INSERT INTO player_game_logs VALUES ('nhl', 2026, '2026-12-07', '2026020400', 'HOM Forward 1C', 'HOM',"
              " 'AWY', 'goals', 2)")
    c.execute("INSERT INTO player_game_logs VALUES ('nhl', 2026, '2026-12-07', '2026020400', 'HOM Forward 1C', 'HOM',"
              " 'AWY', 'sog', 5)")
    # his ice time: the box carries it for every skater (a stat no line carries is not graded, 15 December 2026)
    c.execute("INSERT INTO player_game_logs VALUES ('nhl', 2026, '2026-12-07', '2026020400', 'HOM Forward 1C', 'HOM',"
              " 'AWY', 'toi', 17.5)")
    c.execute("INSERT INTO player_game_logs VALUES ('nhl', 2026, '2026-12-09', '2026020420', 'HOM Forward 1C', 'HOM',"
              " 'AWY', 'goals', 0)")
    sim = {"date": "2026-12-06", "home": "HOM", "away": "AWY"}
    final = REC.final_for(c, sim, "nhl")
    assert final == {"away": 2, "home": 4, "season": 2026, "period": "2026-12-06"}
    assert REC.final_for(c, sim, "nfl") is None, "the NFL's own games only"
    lines = REC.lines_for(c, final, "HOM", "AWY", "nhl")
    assert lines == {REC.name_key("HOM Forward 1C"): {"goals": 2.0, "sog": 5.0, "toi": 17.5}}, lines
    out = R.run(_inputs(), trials=600, date="2026-12-06", cal_trials=200,
                props=[{"player": "HOM Forward 1C", "market": "anytime_goal", "side": "over", "line": 0.5}])
    row = REC.grade_game(out, final, lines, key="k")
    assert row["final"] == {"away": 2, "home": 4} and row["winner"] is True
    assert 0.0 < row["pit"]["margin"] < 1.0 and 0.0 < row["pit"]["total"] < 1.0
    stats = {p["stat"] for p in row["players"] if p["name"] == "HOM Forward 1C"}
    assert {"goals", "sog", "toi"} <= stats
    assert [t_["hit"] for t_ in row["tds"] if t_["name"] == "HOM Forward 1C"] == [1.0], "his goal chance graded"
    assert [p["result"] for p in row["props"]] == [1.0], "two goals are one or more"
    assert REC.record_name("nhl") == "nhl_simrecord.json" and SB.state_path("nhl").name == "simgame_nhl.json"
    game = {"date": "2026-12-06", "away": "AWY", "home": "HOM"}
    assert SB.file_name(game, "nhl") == "nhl_sim_2026-12-06_AWY_HOM.json"


def _node():
    node = shutil.which("node") or "/opt/node22/bin/node"
    return node if Path(node).exists() else None


def test_the_page_counts_the_box_score_as_the_engine_does():
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    out = R.run(_inputs(), trials=1500, date="2026-12-06", cal_trials=300)
    js = (ROOT / "web" / "js" / "simrink.js").read_text()
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const sim = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSimRink._test;\n"
            "const out = {};\n"
            "for (const [kind, g] of Object.entries(sim.replays)) {\n"
            "  const t = T.tally(sim, g, g.plays.length - 1, null);\n"
            "  out[kind] = {P: [...t.P.entries()], gk: t.gk, events: T.decode(sim, g).length};\n"
            "}\n"
            "process.stdout.write(JSON.stringify(out));")
    r = subprocess.run([node, "-e", prog], input=json.dumps(out), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert set(got) == set(out["replays"])
    for kind, g in out["replays"].items():
        page = {int(i): x for i, x in got[kind]["P"]}
        assert got[kind]["events"] > 100 and all(q >= 0 for q in got[kind]["gk"]), "the goalies are in at the end"
        for i, line in g["box"].items():
            x = page.get(int(i), {})
            if out["roster"][int(i)][2] == "G":
                want = {"sa": line[R.SA], "ga": line[R.GA]}
                assert abs(x.get("gtoi", 0) - line[R.TOI]) <= 2, (kind, i)
            else:
                want = {"g": line[R.G], "a": line[R.A], "sog": line[R.SOG], "blk": line[R.BLK], "pim": line[R.PIM],
                        "pm": line[R.PM], "hits": line[R.HIT], "ppg": line[R.PPG]}
                assert abs(x.get("toi", 0) - line[R.TOI]) <= 2, (kind, i, x.get("toi"), line[R.TOI])
            assert {k: x.get(k, 0) for k in want} == want, (kind, out["roster"][int(i)][0], x, line)


def test_our_picks_are_followed_through_the_game_on_the_ice():
    """The rink's on-ice panel follows each of our picks through the game being played (picksNowHTML): his number so
    far, won once an over clears the line or lost once an under passes it, and the rest settled at the final."""
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simrink.js").read_text()
    sim = {"roster": [["Top Center", 0, "C"], ["Big Defender", 1, "D"], ["Home Goalie", 1, "G"]],
           "props": [{"player": "Top Center", "market": "sog", "side": "OVER", "line": 2.5},
                     {"player": "Top Center", "market": "points", "side": "UNDER", "line": 0.5},
                     {"player": "Big Defender", "market": "blocks", "side": "OVER", "line": 1.5},
                     {"player": "Home Goalie", "market": "saves", "side": "OVER", "line": 27.5},
                     {"player": "Big Defender", "market": "anytime_goal", "side": "OVER", "line": 0.5},
                     {"player": "Big Defender", "market": "pp_points", "side": "OVER", "line": 0.5}]}
    stats = {"0": {"g": 0, "a": 1, "sog": 3}, "1": {"blk": 1, "g": 0}, "2": {"sa": 30, "ga": 2}}
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const [S, X] = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T_ = { P: new Map(Object.entries(X).map(([k, v]) => [Number(k), v])) };\n"
            "const T = window.QBSimRink._test;\n"
            "process.stdout.write(JSON.stringify({mid: T.picksNowHTML(S, T_, false),"
            " end: T.picksNowHTML(S, T_, true)}));")
    r = subprocess.run([node, "-e", prog], input=json.dumps([sim, stats]), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    mid, end = got["mid"], got["end"]
    # five picks the rink keeps (power-play points are not in its tally, so that one is left out)
    assert "OUR PICKS IN THIS GAME" in mid and mid.count('class="sg-bx-row sg-pk') == 5 and "PP_POINTS" not in mid
    assert 'sg-pk hit"><small>OVER 2.5 SHOTS ON GOAL</small><b>Top Center</b><span>3 ✓' in mid, mid
    assert 'sg-pk miss"><small>UNDER 0.5 POINTS</small><b>Top Center</b><span>1 ✗' in mid, mid
    assert 'sg-pk hit"><small>OVER 27.5 SAVES</small><b>Home Goalie</b><span>28 ✓' in mid, mid
    assert '"sg-bx-row sg-pk"><small>OVER 1.5 BLOCKED SHOTS</small><b>Big Defender</b><span>1</span>' in mid, mid
    # at the final: the open blocks over and the scorer with no goal lost
    assert 'sg-pk miss"><small>OVER 1.5 BLOCKED SHOTS</small><b>Big Defender</b><span>1 ✗' in end, end
    assert 'sg-pk miss"><small>ANYTIME GOAL</small><b>Big Defender</b><span>0 ✗' in end, end
    assert "picksNowHTML(sim, T_, over)" in js


def test_a_reader_follows_a_player_on_the_ice():
    """2026-12-02: a man in the on-the-ice list, the goalie too, is followed (js/simrink.js renderIce, wire), and
    "Next: <name>" jumps to his next play: his shot on goal, wide or blocked, his goal or either assist, the shot he
    blocked or faced in net, a penalty he took or drew (touchOf); a line change is nobody's play."""
    # t, period, kind, side, a, b, x, y, code, xg, assist 1, assist 2: 7 scores on goalie 2 (from 5 and 9), 4's shot on
    # goal, 8's shot that 6 blocked, 3's penalty that 4 drew, a change
    rows = [[0, 1, 3, 0, 7, 2, 0, 0, 0, 0, 5, 9], [0, 1, 0, 0, 4, 2, 0, 0, 0, 0, -1, -1],
            [0, 1, 2, 0, 8, 6, 0, 0, 0, 0, -1, -1], [0, 1, 4, 1, 3, 4, 0, 0, 0, 0, -1, -1],
            [0, 1, 6, 0, -1, -1, 0, 0, 0, 0, -1, -1]]
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simrink.js").read_text()
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const R = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSimRink._test;\n"
            "process.stdout.write(JSON.stringify([7, 2, 5, 9, 4, 6, 3, 11].map((p) => R.map((r) => T.touchOf(r, p)))"
            ".concat([R.map((r) => T.touchOf(r, null))])));")
    r = subprocess.run([node, "-e", prog], input=json.dumps(rows), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    seven, goalie, five, nine, four, six, three, eleven, none = json.loads(r.stdout)
    assert seven == [True, False, False, False, False] and goalie == [True, True, False, False, False]
    assert five == nine == [True, False, False, False, False]
    assert four == [False, True, False, True, False] and six == [False, False, True, False, False]
    assert three == [False, False, False, True, False] and eleven == [False] * 5 and none == [False] * 5
    assert 'data-srk-follow="${p}" role="button" tabindex="0"' in js and 'data-srk-follow="${g}"' in js
    assert 'if (what === "touch") return stepTo(st, nextShown(st, (r) => touchOf(r, st.follow)));' in js
    assert 'data-srk="touch" title="Jump to his next play" hidden>Next play</button>' in js
    # between whistles (before a period's first faceoff) the list holds the unit each side sends out next
    drop = [[0, 1, 10, 0, -1, -1], [0, 1, 6, 0, [1, 2, 3, 4, 5], -1], [0, 1, 6, 1, [6, 7, 8, 9, 10, -1], -1],
            [45, 1, 6, 0, [11, 12, 13, 4, 5], -1], [1200, 1, 11, 0, -1, -1], [1200, 2, 10, 0, -1, -1],
            [1200, 2, 6, 1, [14, 15, 16, 9, 10], -1]]
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const R = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSimRink._test;\n"
            "process.stdout.write(JSON.stringify([[-1, 0], [-1, 1], [1, 0], [4, 1], [5, 0]]"
            ".map(([i, side]) => T.nextOn(R, i, side))));")
    r = subprocess.run([node, "-e", prog], input=json.dumps(drop), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [[1, 2, 3, 4, 5], [6, 7, 8, 9, 10], [11, 12, 13, 4, 5], [14, 15, 16, 9, 10], []]
    assert "const on = (now.length || over ? now : nextOn(st.game.plays, st.i, side)).slice()" in js
    assert ': on.length ? `Next out: ${unitName(sim, side, on)}` : "Between whistles")' in js


def test_the_game_in_brief_on_the_ice():
    """2026-12-02 (js/simrink.js recapOf, as js/simgame.js's): the game shown in a few sentences, closed under the rink
    until opened: the final, the goal that put the winner ahead for good (and its helpers, the hole it came back
    from), or the shootout that settled it."""
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simrink.js").read_text()
    # t, period, kind, side, scorer, goalie, x, y, code, xg, assist 1, assist 2, away, home, -, -, flags: the visitors
    # go two up (the second on the power play), the home side scores three, the last 15:02 into the third
    def goal(t, per, side, a, b, a1, a2, sa, sh, flags=0):
        return [t, per, 3, side, a, b, 0, 0, 0, 0, a1, a2, sa, sh, 0, 0, flags]
    rows = [goal(300, 1, 0, 0, 8, 1, -1, 1, 0), goal(1500, 2, 0, 0, 8, -1, -1, 2, 0, 2),
            goal(2000, 2, 1, 5, 9, 6, -1, 2, 1), goal(2600, 3, 1, 6, 9, 5, 7, 2, 2),
            goal(3302, 3, 1, 5, 9, 6, -1, 2, 3)]
    roster = [["Away Sniper", 0, "C"], ["Away Setup", 0, "D"], ["Away Two", 0, "W"], ["Away Three", 0, "W"],
              ["Away Four", 0, "D"], ["Home Five", 1, "C"], ["Home Six", 1, "W"], ["Home Seven", 1, "D"],
              ["Home Goalie", 1, "G"], ["Away Goalie", 0, "G"]]
    sim = {"league": "nhl", "away": "AWY", "home": "HOM", "roster": roster}
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const I = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSimRink._test;\n"
            "const d = {'8': 'W', '9': 'L'};\n"
            "process.stdout.write(JSON.stringify([\n"
            "  T.recapOf(I.sim, {away: 2, home: 3, ot: 0, plays: I.rows, decision: d}),\n"
            "  T.recapOf(I.sim, {away: 2, home: 3, ot: 2, plays: I.rows.slice(0, 4), decision: d})]));")
    r = subprocess.run([node, "-e", prog], input=json.dumps({"rows": rows, "sim": sim}), capture_output=True, text=True,
                       timeout=60)
    assert r.returncode == 0, r.stderr
    reg, so = json.loads(r.stdout)
    assert reg.startswith("<p>HOM beat AWY 3–2. HOM came back from two goals down and went ahead for good on Home "
                          "Five’s goal (from Home Six) 15:02 into the third period."), reg
    assert "Away Sniper (AWY) scored twice" in reg and "Home Goalie (HOM) made" in reg, reg
    assert so.startswith("<p>HOM beat AWY 3–2 in a shootout. The teams were level after overtime, and HOM won the "
                         "shootout, having come back from two goals down."), so
    assert "        ${recapBlock(sim, st.game)}\n        <section class=\"srk-cards\"" in js


def test_the_sim_tab_and_the_game_page_button_are_open_for_the_nhl():
    app = (ROOT / "web" / "js" / "app.js").read_text()
    hv = app[app.index("const HIDDEN_VIEWS = {"):app.index("\n};", app.index("const HIDDEN_VIEWS = {"))]
    assert '  nhl: ["weather"],' in hv, "the Sim tab open (and Long Shots, the goal scorers, since 2026-12-07)"
    det = (ROOT / "web" / "js" / "detail.js").read_text()
    assert ('const simOn = ["nfl", "cfb", "nhl", "nba", "cbb", "mlb", "wnba"].includes(state.sport) && g.home '
            '&& g.away') in det
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    assert 'nhl: "nhl_simindex.json"' in js and 'nhl: "nhl_simrecord.json"' in js
    assert 'loadRoom("js/simrink.js")' in js and "window.QBSimRink.mount(el, ctx, KIT, head)" in js
    rc = (ROOT / "web" / "js" / "rinkcast.js").read_text()
    assert 'typeof host._rcRedraw === "function"' in rc, "the arena redraws the sim's own stage, not the live page"
    launch = (ROOT / "launch.py").read_text()
    assert '"simgame_nhl": _simgame_public("nhl"),' in launch
    import simgame_build as B
    assert B.BOARDS["nhl"] == "web/data/nhl.json" and B.index_name("nhl") == "nhl_simindex.json"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            import traceback
            failed += 1
            print(f"FAIL  {fn.__name__}: {type(exc).__name__}: {exc}")
            traceback.print_exc()
    print(f"\n{len(fns) - failed} tests passed." if not failed else f"{failed} test(s) failed.")
    sys.exit(1 if failed else 0)
