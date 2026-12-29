"""The NBA's Sim Game (engine/simcourt, engine/simcourtboard, simgame_build --league nba, engine/simrecord,
web/js/simcourt.js).

Ethan, 2026-12-01: "after you're all done with the NFL simulation games and perfected that and added everything
we've talked about, then I want you to move on to every other sport, starting with college football, then NHL, NBA,
MLB ... we want this feature added for every single sport."

What is held here:
  * basketball's rules: no game ends tied; overtime comes only after a tie at the end of regulation and runs five
    minutes; every side has five on the floor all game (its minutes are five times the game's); a side's points are
    its players' points and its makes' points; a man's sixth foul sits him for good; free throws come only where the
    rules give them (a fouled try, a defensive foul in the bonus); every name in the record is on the floor;
  * the same seed plays the same game, and the game a page replays is the very game the 10,000 counted (a draw made
    only while recording once moved every replay off its game: a typical game won by the underdog);
  * the games played win and go over as the market says, each man plays the minutes he is given, and the typical
    game and its kin are what their names say;
  * the board reader: the market, the board's games, its projections and minutes, who is out, the game minute a shot
    came in, a player's share of the floor by minute, his rates and his own shots, the team and the game, and the key
    a game is played again for;
  * the build plays an NBA board into the members' folder with its own index, record and counts;
  * the record grades an NBA game off its day, the right night of two meetings on one court;
  * the page counts the box score as the engine does, says the plays in the feed's order with the score never
    stepping back, and the tab and the game page's button are open for the NBA.

Run directly: `python3 tests/test_sim_basketball.py`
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

from engine import simcourt as C  # noqa: E402
from engine import simcourtboard as CB  # noqa: E402
from engine import simgameboard as SB  # noqa: E402
from engine import simrecord as REC  # noqa: E402

# a club's thirteen by role: (slot, position, starter, minutes tonight, usage scale)
ROSTER = (("PG", "G", True, 34.0, 1.25), ("SG", "G", True, 33.0, 1.05), ("SF", "F", True, 32.0, 0.95),
          ("PF", "F", True, 30.0, 0.9), ("C", "C", True, 29.0, 0.9), ("G6", "G", False, 23.0, 1.0),
          ("F7", "F", False, 19.0, 0.9), ("C8", "C", False, 16.0, 0.85), ("G9", "G", False, 12.0, 0.85),
          ("F10", "F", False, 8.0, 0.8), ("G11", "G", False, 4.0, 0.8), ("F12", "F", False, 0.0, 0.8),
          ("C13", "C", False, 0.0, 0.8))


def _team(code):
    """A club as engine/simcourtboard hands it over: each man's minutes tonight, his rates a minute and his zones."""
    players = {}
    for k, (slot, pos, starter, mins, use) in enumerate(ROSTER):
        lg = C.POS_RATE[pos]
        zt = [round(300 * use * m) for m in C.POS_ZONE[pos]]
        zm = [round(t * C.LEAGUE_ZFG[z] * C.POS_ZFG[pos][z]) for z, t in enumerate(zt)]
        players[f"{code} {slot}"] = {"pos": pos, "num": k, "min": mins, "starter": starter, "minutes": 600.0,
                                     "fga": lg["fga"] * use, "fta": lg["fta"] * use, "tov": lg["tov"] * use,
                                     "ast": lg["ast"], "oreb": lg["oreb"], "dreb": lg["dreb"], "stl": lg["stl"],
                                     "blk": lg["blk"], "ftm": 47.0, "ftas": 60.0, "zones": zt, "zmade": zm}
    return {"players": players, "pace": 99.5, "proj": {}}


def _inputs(p_home=0.64, p_over=0.5, total=228.5, spread=-4.5):
    return {"league": "nba", "home": "HOM", "away": "AWY", "date": "2026-12-06", "spread": spread, "total": total,
            "market": {"p_home": p_home, "p_over": p_over, "p_cover": None},
            "teams": {"HOM": _team("HOM"), "AWY": _team("AWY")}}


def _games(n=1500):
    """``n`` games, each with its box and its record."""
    m = C.Match(_inputs())
    M = m.pack()
    out = []
    for i in range(n):
        st = [0] * (len(m.players) * C.NS)
        rec = []
        res = C.play(random.Random(i).random, M, st, rec)
        out.append((res, st, rec))
    return m, out


def _line(m, st, o, s):
    return sum(st[p * C.NS + s] for p in m.side_players[o])


def _left(r):
    """The seconds left in the row's period."""
    per, t = r[1], r[0]
    start = (per - 1) * C.QUARTER if per <= C.QUARTERS else C.REG + (per - C.QUARTERS - 1) * C.OT_LEN
    return (C.QUARTER if per <= C.QUARTERS else C.OT_LEN) - (t - start)


def test_no_game_ends_tied_and_overtime_follows_a_tie():
    m, games = _games()
    ot = 0
    for res, st, rec in games:
        a, h, ots, ra, rh = res[0], res[1], res[2], res[4], res[5]
        assert a != h, "no game ends level"
        if ots:
            ot += 1
            assert ra == rh, "overtime only after a tie at the end of regulation"
            starts = {r[1]: r[0] for r in rec if r[2] == C.START}
            ends = {r[1]: r[0] for r in rec if r[2] == C.END}
            for per in range(C.QUARTERS + 1, C.QUARTERS + ots + 1):
                assert abs(ends[per] - starts[per] - C.OT_LEN) < 1e-6, "an overtime is five minutes"
        else:
            assert (ra, rh) == (a, h)
    assert 0.02 < ot / len(games) < 0.10, ot / len(games)


def test_minutes_points_and_boards_add_up():
    m, games = _games()
    for res, st, rec in games:
        a, h, ots = res[0], res[1], res[2]
        length = C.REG + C.OT_LEN * ots
        score = (a, h)
        for o in (0, 1):
            assert abs(_line(m, st, o, C.MIN) - 5 * length) < 1e-6, "five on the floor, every second"
            assert _line(m, st, o, C.PTS) == score[o]
            fgm, tpm, ftm = (_line(m, st, o, s) for s in (C.FGM, C.TPM, C.FTM))
            assert 2 * (fgm - tpm) + 3 * tpm + ftm == score[o], "the makes are the points"
            assert _line(m, st, o, C.REB) == _line(m, st, o, C.OREB) + _line(m, st, o, C.DREB)
            assert _line(m, st, o, C.PM) == 5 * (score[o] - score[1 - o]), "the plus-minus is the margin, five times"
            for p in m.side_players[o]:
                v = st[p * C.NS:(p + 1) * C.NS]
                assert v[C.FGM] <= v[C.FGA] and v[C.TPM] <= v[C.TPA] <= v[C.FGA] and v[C.FTM] <= v[C.FTA]
                assert v[C.PF] <= C.FOUL_OUT


def test_every_name_in_the_record_is_on_the_floor():
    m, games = _games(600)
    for res, st, rec in games:
        on = [[], []]
        sc = [0, 0]
        for r in rec:
            k, o = r[2], r[3]
            if k == C.CHANGE:
                assert len(r[14]) == 5 and len(set(r[14])) == 5, "five a side"
                assert all(m.players[p][1] == o for p in r[14])
                on[o] = r[14]
                continue
            if k in (C.SHOT, C.FT) and r[8]:
                sc[o] += r[8]
                assert [r[11], r[12]] == sc, "the score after each basket is the running score"
            if k in (C.SHOT, C.FT, C.TURNOVER):
                assert r[4] in on[o], "the shooter, the man who lost it"
            if k == C.SHOT and r[5] >= 0:
                assert r[5] in on[o if r[7] else 1 - o], "the assist his side's, the block the other's"
            if k == C.REBOUND and r[4] >= 0:
                assert r[4] in on[o]
            if k == C.TURNOVER and r[5] >= 0:
                assert r[5] in on[1 - o], "the steal the other side's"
            if k == C.FOUL and r[4] >= 0:
                assert r[4] in on[o] and (r[5] < 0 or r[5] in on[1 - o])
        assert sc == [res[0], res[1]]


def test_a_man_s_sixth_foul_sits_him_for_good():
    m, games = _games()
    seen = 0
    for res, st, rec in games:
        pf = {}
        out = set()
        for r in rec:
            if r[2] == C.FOUL and r[4] >= 0:
                pf[r[4]] = pf.get(r[4], 0) + 1
                if pf[r[4]] == C.FOUL_OUT:
                    out.add(r[4])
                    seen += 1
            elif r[2] == C.CHANGE:
                assert not out & set(r[14]), "a man with six fouls is never back on the floor"
    assert seen > 0, "some men foul out"


def test_free_throws_come_only_where_the_rules_give_them():
    m, games = _games()
    trips = {"and_one": 0, "shooting": 0, "bonus": 0}
    for res, st, rec in games:
        for j, r in enumerate(rec):
            if r[2] == C.FOUL and r[6] in (C.PERSONAL_F, C.LOOSE_F, C.TAKE_F):
                q, per = r[3], r[1]
                before = [x for x in rec[:j] if x[2] == C.FOUL and x[3] == q and x[1] == per and x[6] != C.OFFENSIVE_F]
                lim = 4 if per <= C.QUARTERS else 3
                late = [x for x in before if _left(x) <= 120.0 + 1e-6]
                bonus = len(before) >= lim or (_left(r) <= 120.0 + 1e-6 and len(late) >= 1)
                nx = rec[j + 1] if j + 1 < len(rec) else None
                shoots = nx is not None and nx[2] == C.FT and nx[6] == 1
                assert shoots == bonus, ("a defensive foul away from the shot gives two shots in the bonus, and only "
                                         "there", per, len(before), _left(r))
                if shoots:
                    assert nx[14] == 2 and nx[4] == r[5], "two shots for the man fouled"
                    trips["bonus"] += 1
                assert bool(r[13] & C.F_TAKE) == (r[6] == C.TAKE_F)
            if r[2] == C.FT and r[6] == 1:
                prev = rec[j - 1]
                if prev[2] == C.SHOT:
                    assert prev[7] == 1 and prev[13] & C.F_FOULED and r[14] == 1, "an and-one: one shot"
                    assert rec[j - 2][2] == C.FOUL and rec[j - 2][6] == C.SHOOTING_F
                    trips["and_one"] += 1
                else:
                    assert prev[2] == C.FOUL, "a trip follows a foul"
                    if prev[6] == C.SHOOTING_F:
                        assert r[14] in (2, 3), "a missed fouled try: two shots, three from deep"
                        trips["shooting"] += 1
    assert all(trips.values()), trips


def test_the_same_seed_plays_the_same_game_and_a_replay_is_its_game():
    m = C.Match(_inputs())
    M = m.pack()
    a = [0] * (len(m.players) * C.NS)
    b = [0] * (len(m.players) * C.NS)
    assert C.play(C._rng_for(7, 3).random, M, a) == C.play(C._rng_for(7, 3).random, M, b) and a == b
    base = C.base_seed(m.home, m.away, "2026-12-06")
    runs = C.simulate(m, 200, base)
    for i in range(200):
        g = C.replay(m, base, i)
        assert (g["away"], g["home"]) == (runs.away[i], runs.home[i]), ("a replay is the game it replays", i)
        for (p, s), arr in runs.lines.items():
            if s != C.MIN:
                assert (g["box"].get(str(p)) or [0] * C.NS)[s] == arr[i], (i, p, s)


def test_a_game_plays_to_its_market_and_each_man_his_minutes():
    out = C.run(_inputs(), trials=2000, date="2026-12-06", cal_trials=500)
    assert abs(out["p_home_win"] - 0.64) < 0.05, out["p_home_win"]
    assert abs(out["p_over"] - 0.5) < 0.06, out["p_over"]
    assert 200 < out["points"]["away"] + out["points"]["home"] < 260
    for p in out["players"]:
        if p["target_min"] >= 4:
            got = p["lines"]["min"]["mean"]
            assert abs(got - p["target_min"]) < 3.2, (p["name"], got, p["target_min"])
    # the typical game and its kin are what their names say
    fav = 1 if out["median"]["margin"] > 0 else 0
    for kind, g in out["replays"].items():
        margin = g["home"] - g["away"]
        won = 1 if margin > 0 else 0
        if kind == "typical":
            assert won == fav and not g["ot"], "the typical game: the favourite's, in regulation"
            assert abs(margin - out["median"]["margin"]) <= 8
            assert abs(g["home"] + g["away"] - out["median"]["total"]) <= 15
        if kind == "upset":
            assert won != fav
        if kind == "thriller":
            assert abs(margin) <= 3 or g["ot"]
        if kind == "blowout":
            # the favourite's biggest fifth of wins, never under 15 (engine/simgame.tail_cut, 2026-12-02: 20 was a
            # one-in-twenty margin on a near pick'em, past every alternate spread)
            assert won == fav and abs(margin) >= g["cut"] >= C.BLOWOUT_BY
        if kind == "comeback":
            hole, sc = 0, [0, 0]
            for r in g["plays"]:
                if len(r) >= 15 and r[2] in (C.SHOT, C.FT) and r[8]:
                    sc = [r[11], r[12]]
                    hole = max(hole, sc[1 - won] - sc[won])
            assert hole >= 15, "won from fifteen down"


def test_the_board_reads_the_market_games_projections_and_who_is_out():
    g = {"home": "HOM", "away": "AWY", "spread": -4.5, "total": 228.5, "home_ml": -190, "away_ml": 160,
         "date": "2026-12-06", "kickoff": "2026-12-07T00:30Z", "live": {"state": "scheduled"},
         "crowd": {"books": 0.63, "total_line": 228.5, "poly_over": 0.52, "kalshi_over": 0.48,
                   "spread_home_line": -5.5, "poly_home_cover": 0.5},
         "nba_tape": {"sides": {"HOM": {"pace": 100.5, "rest": "b2b",
                                        "injuries": [{"player": "HOM C8", "status": "Out"},
                                                     {"player": "HOM G9", "status": "Questionable"}]}}}}
    mk = CB.market(g)
    assert mk == {"p_home": 0.63, "p_over": 0.5, "p_cover": None}, "a cover is read only on tonight's own spread"
    g2 = dict(g, crowd={"total_line": 230.5, "poly_over": 0.6})
    mk2 = CB.market(g2)
    assert mk2["p_over"] is None and abs(mk2["p_home"] - CB._vig_free(-190, 160)) < 1e-4, "the moneyline, vig-free"
    games = CB.board_games({"games": [g, dict(g, home="X1", away="X2", total=None), dict(g, home="B", away="A",
                                                                                         date="2026-12-05")]})
    assert [x["home"] for x in games] == ["B", "HOM"], "priced games only, soonest first"
    assert games[1]["tape"]["HOM"]["pace"] == 100.5 and games[1]["state"] == "pre"
    board = {"recommendations": [
        {"team": "HOM", "player": "HOM PG", "market": "pts", "projection": 24.5, "proj_minutes": 35.5},
        {"team": "HOM", "player": "HOM PG", "market": "pts", "projection": 30.0},
        {"team": "HOM", "player": "HOM SG", "market": "reb", "projection": 4.5,
         "reasons": ["Projected 31.2 min × 0.14 a minute"]},
        {"team": "HOM", "player": "HOM SF", "market": "pra", "projection": 30.0, "proj_minutes": 30.0},
        {"team": "HOM", "player": "HOM PF", "market": "ast", "projection": 3.0, "injury_status": "out"}]}
    proj = CB.projections(board)
    assert proj["HOM"]["HOM PG"] == {"pts": 24.5, "min": 35.5}, "the first projection and its minutes"
    assert proj["HOM"]["HOM SG"] == {"reb": 4.5, "min": 31.2}, "minutes off the row's own reason"
    assert proj["HOM"]["HOM SF"] == {"min": 30.0}, "a market the sim keeps none of still says his minutes"
    assert "HOM PF" not in proj["HOM"], "a man ruled out projects nothing"
    out = CB.out_players(games[1], {"nba": [{"player": "AWY PG", "status": "Out"}]})
    assert SB._norm("HOM C8") in out and SB._norm("HOM G9") not in out


def test_the_minute_a_shot_came_in_and_a_man_s_share_of_the_floor():
    assert CB.minute_of(1, "12:00") == 0 and CB.minute_of(1, "0:30") == 11 and CB.minute_of(4, "0:01") == 47
    assert CB.minute_of(2, "PT05M30.00S") == 18 and CB.minute_of(5, "3:00") == 48 and CB.minute_of(0, "1:00") is None
    at = [0] * 49
    for m in range(0, 8):
        at[m] = 10
    cv = CB.curve_of(at, 10, 30.0)
    assert len(cv) == 48 and max(cv) <= CB.CURVE_CAP and cv[20] == 0.0 and cv[3] > 0.9
    assert CB.curve_of([0] * 49, 0, 30.0) is None


def _logs_and_shots(teams=("HOM", "AWY"), games=12, season=2098, traded=None):
    """Both clubs' players over ``games`` games: their logs and their tries (nba_shots' columns)."""
    rng = random.Random(5)
    logs, shots = [], []
    zone_xy = {"ra": (0.0, 10.0), "paint": (40.0, 80.0), "mid": (120.0, 120.0), "corner3": (225.0, 20.0),
               "above3": (0.0, 260.0)}
    for code in teams:
        for k in range(games):
            day = f"{season}-12-{20 - k:02d}"
            for slot, pos, starter, mins, use in ROSTER:
                name = f"{code} {slot}"
                if mins <= 0:
                    continue
                gid = f"{code}{k}"
                played = mins + rng.uniform(-2, 2)
                fga = max(1, int(0.42 * use * played * rng.uniform(0.8, 1.2)))
                vals = {"min": round(played, 1), "pts": 0.0, "fga": float(fga), "fgm": 0.0, "fg3a": 0.0, "fta": 2.0,
                        "ftm": 1.0, "reb": 10.0 if pos == "C" else 3.0, "oreb": 1.0,
                        "ast": 6.0 if pos == "G" else 2.0, "stl": 1.0, "blk": 1.5 if pos == "C" else 0.0, "tov": 1.0,
                        "fg3m": 0.0}
                for a in range(fga):
                    zone = ("ra", "paint", "mid", "corner3", "above3")[(a + k) % 5]
                    made = int(rng.random() < 0.45)
                    three = zone in ("corner3", "above3")
                    vals["fgm"] += made
                    vals["pts"] += made * (3 if three else 2)
                    vals["fg3a"] += three
                    vals["fg3m"] += made * three
                    x, y = zone_xy[zone]
                    per = 1 + a % 4
                    shots.append((gid, len(shots), season, day, 0, name, code, "OPP", 1, per, f"{11 - a % 10}:00",
                                  "3pt" if three else "2pt", made, "", "", 0.0, x, y, zone, "", "", 0, ""))
                vals["pts"] += vals["ftm"]
                logs += [("nba", season, day, gid, name, code, "OPP", "S" if starter else "B", 1, mk, float(v))
                         for mk, v in vals.items()]
    if traded:
        name, club, day = traded
        logs.append(("nba", season, day, "T1", name, club, "OPP", "B", 1, "min", 20.0))
    return logs, shots


def _fill(conn, logs, shots):
    conn.executemany("INSERT INTO player_game_logs (sport, season, period, game_id, player, team, opponent, position, "
                     "home, market, value) VALUES (?,?,?,?,?,?,?,?,?,?,?)", logs)
    conn.executemany("INSERT INTO nba_shots (game_id, action, season, date, person_id, player, team, opponent, home, "
                     "period, clock, kind, made, shot, descriptor, distance, x, y, zone, area, assist, blocked, quals)"
                     " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", shots)
    conn.commit()


def test_each_player_s_rates_zones_spots_and_floor_are_his_own():
    from engine import db as D
    with tempfile.TemporaryDirectory() as d:
        conn = D.connect(str(Path(d) / "b.db"))
        logs, shots = _logs_and_shots(traded=("AWY G11", "XYZ", "2098-12-25"))
        _fill(conn, logs, shots)
        rates = CB.player_rates(conn, ["HOM", "AWY"], (2097, 2098))
        conn.close()
    hom, awy = rates["HOM"], rates["AWY"]
    assert "AWY G11" not in awy, "a man whose newest game is for another club has been traded away"
    pg = hom["HOM PG"]
    assert pg["games"] == 12 and pg["starter"] and not hom["HOM G6"]["starter"]
    assert abs(pg["min"] - 34.0) < 2.5 and pg["pos"] == "G" and hom["HOM C"]["pos"] == "C"
    assert sum(pg["zones"]) > 100 and len(pg["spots"]) == CB.SPOTS and all(len(s) == 4 for s in pg["spots"])
    assert all(0 <= z <= 4 for _x, _y, z, _m in pg["spots"])
    assert pg["fga"] > hom["HOM C"]["fga"] and len(pg["curve"]) == 48 and pg["curve_n"] > 100
    inp = CB.game_inputs({"home": "HOM", "away": "AWY", "date": "2098-12-21", "spread": -3.5, "total": 225.5,
                          "market": {"p_home": 0.6}, "tape": {"HOM": {"pace": 101.0, "rest": "b2b"}}},
                         {"games": []}, rates, {"HOM": {"HOM PG": {"min": 36.0, "pts": 25.0, "pra": 40.0}}},
                         {SB._norm("HOM C8")})
    t = inp["teams"]["HOM"]
    assert "HOM C8" not in t["players"], "a man ruled out does not play"
    assert t["players"]["HOM PG"]["min"] == 36.0 and t["proj"]["HOM PG"] == {"min": 36.0, "pts": 25.0}
    # every other man carries his own rates a minute (2026-12-02: tests/test_basketball_sims_play_each_man_his_own_game)
    own = {n for n, p in t["players"].items() if n != "HOM PG" and p["minutes"] >= CB.OWN_MIN}
    assert own and set(t["proj"]) == own | {"HOM PG"} and all("_per_min" in t["proj"][n] for n in own)
    assert t["b2b"] and t["pace"] == 101.0 and not inp["teams"]["AWY"]["b2b"]
    thin = {"HOM": dict(list(rates["HOM"].items())[:7]), "AWY": rates["AWY"]}
    assert CB.game_inputs({"home": "HOM", "away": "AWY"}, {}, thin, {}, set()) is None, "eight a side or no game"


def test_a_cent_on_the_market_does_not_play_a_game_again():
    inp = _inputs()
    base = CB.inputs_key(inp, C.VERSION, 10000)
    moved = json.loads(json.dumps(inp))
    moved["market"]["p_home"] = 0.645
    moved["home_ml"] = -190
    assert CB.inputs_key(moved, C.VERSION, 10000) == base, "a cent, or the moneyline's own price, plays nothing again"
    moved["market"]["p_home"] = 0.69
    assert CB.inputs_key(moved, C.VERSION, 10000) != base
    assert CB.inputs_key(inp, C.VERSION + 1, 10000) != base and CB.inputs_key(inp, C.VERSION, 400) != base


def test_the_build_plays_an_nba_board_into_the_members_folder():
    from engine import db as D
    with tempfile.TemporaryDirectory() as d:
        dbp = Path(d) / "b.db"
        conn = D.connect(str(dbp))
        _fill(conn, *_logs_and_shots())
        conn.close()
        board = {"games": [{"home": "HOM", "away": "AWY", "spread": -3.5, "total": 226.5, "home_ml": -160,
                            "away_ml": 140, "date": "2099-01-01", "kickoff": "2099-01-02T00:30Z",
                            "live": {"state": "scheduled"}, "crowd": {"books": 0.6, "total_line": 226.5,
                                                                       "poly_over": 0.5},
                            "nba_tape": {"sides": {"HOM": {"pace": 100.0}, "AWY": {"pace": 98.0}}}}],
                 "recommendations": [{"team": "HOM", "player": "HOM PG", "market": "pts", "projection": 26.5,
                                      "proj_minutes": 35.0, "side": "over", "line": 24.5, "hit_prob": 0.6,
                                      "recommended": True}]}
        bp = Path(d) / "nba.json"
        bp.write_text(json.dumps(board))
        out = Path(d) / "built"
        state = Path(d) / "state.json"
        code = ("import sys, json; sys.path.insert(0, %r)\n"
                "import engine.db as D\n"
                "o = D.connect\n"
                "D.connect = lambda path=None: o(%r)\n"
                "import engine.simcourt as C\n"
                "run = C.run\n"
                "C.run = lambda *a, **k: run(*a, **dict(k, cal_trials=200))\n"
                "import simgame_build\n"
                "sys.exit(simgame_build.main(['--league', 'nba', '--board', %r, '--out', %r, '--trials', '300',"
                " '--state', %r]))\n") % (str(ROOT), str(dbp), str(bp), str(out), str(state))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "Sim Game (NBA): 1 game(s) played" in r.stdout, r.stdout
        f = out / "nba_sim_2099-01-01_AWY_HOM.json"
        doc = json.loads(f.read_text())
        assert doc["league"] == "nba" and doc["trials"] == 300 and doc["replays"]["typical"]["plays"]
        assert doc["market"]["p_home"] == 0.6
        roster = {r_[0] for r_ in doc["roster"]}
        assert "HOM PG" in roster and "AWY C" in roster
        pg = next(p for p in doc["players"] if p["name"] == "HOM PG")
        assert pg["target_min"] == 35.0, "the board's minutes for the men it prices"
        assert [p["market"] for p in doc["props"]] == ["pts"] and 0 < doc["props"][0]["hit"] < 1
        idx = json.loads((out / "nba_simindex.json").read_text())
        assert idx["league"] == "nba" and [g["file"] for g in idx["games"]] == [f.name]
        assert not (out / "nfl_simindex.json").exists(), "a basketball pass writes no football file"
        kept = json.loads(gzip.open(out / "sim_record" / "nba" / "2099-01-01_AWY_HOM.json.gz", "rt").read())
        assert kept["inputs"]["league"] == "nba" and kept["graded"] is None
        # the end of the bench's lines over the games they get on in go with the kept sim, for its grade
        assert "on_floor" not in doc and kept["sim"]["on_floor"], "never in the page's file"
        assert set(kept["sim"]["on_floor"]) <= {str(p["i"]) for p in kept["sim"]["players"]}, "by the men's own numbers"
        assert json.loads((out / "nba_simrecord.json").read_text())["league"] == "nba"
        noted = json.loads(state.read_text())
        assert noted["played"] == 1 and noted["files"] == 1 and set(noted) <= set(SB.STATE_KEYS)
        assert noted["read_s"] >= 0 and noted["game_s"] > 0, "where the pass's time went, on the heartbeat"
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
        assert "0 game(s) played" in r.stdout and "1 kept" in r.stdout, r.stdout + r.stderr


def test_the_record_grades_an_nba_game_off_its_day():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT,"
              " home_score INTEGER, away_score INTEGER, date TEXT)")
    c.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT,"
              " team TEXT, opponent TEXT, market TEXT, value REAL)")
    # the pair meets twice on one court this season: each night is its own
    c.execute("INSERT INTO games VALUES ('nba', 2026, '2026-11-03', 'AWY@HOM', 'HOM', 'AWY', 99, 120, NULL)")
    c.execute("INSERT INTO games VALUES ('nba', 2026, '2026-12-06', 'AWY@HOM', 'HOM', 'AWY', 118, 104, NULL)")
    for mk, v in (("pts", 31), ("reb", 6), ("ast", 9), ("min", 36), ("fg3m", 4)):
        c.execute("INSERT INTO player_game_logs VALUES ('nba', 2026, '2026-12-06', 'g', 'HOM PG', 'HOM', 'AWY', ?, ?)",
                  (mk, v))
    c.execute("INSERT INTO player_game_logs VALUES ('nba', 2026, '2026-11-03', 'g0', 'HOM PG', 'HOM', 'AWY', 'pts', 8)")
    sim = {"date": "2026-12-06", "home": "HOM", "away": "AWY"}
    final = REC.final_for(c, sim, "nba")
    assert final == {"away": 104, "home": 118, "season": 2026, "period": "2026-12-06"}, final
    assert REC.final_for(c, dict(sim, date="2026-11-03"), "nba")["home"] == 99
    assert REC.final_for(c, dict(sim, date="2026-11-20"), "nba") is None, "no game that night"
    assert REC.final_for(c, sim, "nhl") is None, "the NBA's own games only"
    lines = REC.lines_for(c, final, "HOM", "AWY", "nba")
    assert lines == {REC.name_key("HOM PG"): {"pts": 31.0, "reb": 6.0, "ast": 9.0, "min": 36.0, "fg3m": 4.0}}, lines
    out = C.run(_inputs(), trials=600, date="2026-12-06", cal_trials=200,
                props=[{"player": "HOM PG", "market": "pts", "side": "over", "line": 24.5},
                       {"player": "HOM PG", "market": "pra", "side": "under", "line": 44.5}])
    row = REC.grade_game(out, final, lines, key="k")
    assert row["final"] == {"away": 104, "home": 118} and row["winner"] is True
    assert 0.0 < row["pit"]["margin"] < 1.0 and 0.0 < row["pit"]["total"] < 1.0
    stats = {p["stat"] for p in row["players"] if p["name"] == "HOM PG"}
    assert {"pts", "reb", "ast", "min", "fg3m"} <= stats
    assert [p["result"] for p in row["props"]] == [1.0, 0.0], "31 points over 24.5; 46 the combo, over 44.5"
    assert REC.record_name("nba") == "nba_simrecord.json" and SB.state_path("nba").name == "simgame_nba.json"
    game = {"date": "2026-12-06", "away": "AWY", "home": "HOM"}
    assert SB.file_name(game, "nba") == "nba_sim_2026-12-06_AWY_HOM.json"


def _node():
    node = shutil.which("node") or "/opt/node22/bin/node"
    return node if Path(node).exists() else None


def test_the_page_counts_the_box_score_as_the_engine_does():
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    out = C.run(_inputs(), trials=1500, date="2026-12-06", cal_trials=300)
    js = (ROOT / "web" / "js" / "simcourt.js").read_text()
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const sim = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSimCourt._test;\n"
            "const out = {};\n"
            "for (const [kind, g] of Object.entries(sim.replays)) {\n"
            "  const t = T.tally(sim, g, g.plays.length - 1, null);\n"
            "  const ev = T.decode(sim, g);\n"
            "  out[kind] = {P: [...t.P.entries()], ev, box: T.boxOf(sim, t, g.starters),\n"
            "    ts: T.teamStatsOf(sim, g, t, g.plays.length - 1, g.starters)};\n"
            "}\n"
            "process.stdout.write(JSON.stringify(out));")
    r = subprocess.run([node, "-e", prog], input=json.dumps(out), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert set(got) == set(out["replays"])
    keys = {"pts": C.PTS, "fgm": C.FGM, "fga": C.FGA, "tpm": C.TPM, "tpa": C.TPA, "ftm": C.FTM, "fta": C.FTA,
            "oreb": C.OREB, "dreb": C.DREB, "ast": C.AST, "stl": C.STL, "blk": C.BLK, "tov": C.TOV, "pf": C.PF,
            "pm": C.PM}
    for kind, g in out["replays"].items():
        page = {int(i): x for i, x in got[kind]["P"]}
        for i, line in g["box"].items():
            x = page.get(int(i), {})
            assert abs(x.get("min", 0) - line[C.MIN]) <= 2, (kind, i, x.get("min"), line[C.MIN])
            want = {k: line[s] for k, s in keys.items()}
            assert {k: x.get(k, 0) for k in want} == want, (kind, out["roster"][int(i)][0], x, line)
        # the plays: the score never steps back; a substitution brings on a man off the floor for one on it
        ev = got[kind]["ev"]
        assert len(ev) > 300
        last = [0, 0]
        for p in ev:
            if p.get("home_score") is not None:
                assert p["away_score"] >= last[0] and p["home_score"] >= last[1], (kind, p)
                last = [p["away_score"], p["home_score"]]
            if p.get("shot") and p.get("points_attempted", 0) >= 2:
                assert -1 <= p["x"] <= 51 and -6 <= p["y"] <= 70, (kind, p)
        assert last == [g["away"], g["home"]]
        names = {o: [out["roster"][p][0] for p in g["starters"][o]] for o in (0, 1)}
        floor = {out["away"]: set(names[0]), out["home"]: set(names[1])}
        for p in ev:
            if p["event"] == "Substitution":
                enter, leave = p["players"]
                assert enter not in floor[p["team"]] and leave in floor[p["team"]], (kind, p)
                floor[p["team"]].remove(leave)
                floor[p["team"]].add(enter)
        # the box: starters first, as the live page's table splits them; the team totals add the box up
        for side in got[kind]["box"]:
            rows = side["groups"][0]["rows"]
            assert sum(1 for x in rows if x["starter"]) == 5 and all(x["starter"] for x in rows[:5])
            fg = [sum(int(x["stats"][1].split("-")[k]) for x in rows) for k in (0, 1)]
            team = next(t for t in got[kind]["ts"][side["team"]] if t["name"] == "fieldGoalsMade-fieldGoalsAttempted")
            assert team["value"] == f"{fg[0]}-{fg[1]}"


def test_our_picks_are_followed_through_the_game_on_the_court():
    """The court's floor panel follows each of our picks through the game being played (picksNowHTML): his number so
    far, won once an over clears the line or lost once an under passes it, and the rest settled at the final."""
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simcourt.js").read_text()
    sim = {"roster": [["Star Guard", 0, "G"], ["Big Center", 1, "C"], ["Wing Shooter", 1, "F"]],
           "props": [{"player": "Star Guard", "market": "pts", "side": "OVER", "line": 22.5},
                     {"player": "Big Center", "market": "reb", "side": "UNDER", "line": 9.5},
                     {"player": "Wing Shooter", "market": "fg3m", "side": "OVER", "line": 2.5},
                     {"player": "Star Guard", "market": "pra", "side": "UNDER", "line": 40.5},
                     {"player": "Nobody", "market": "pts", "side": "OVER", "line": 10.5},
                     {"player": "Big Center", "market": "dunks", "side": "OVER", "line": 1.5}]}
    stats = {"0": {"pts": 24, "oreb": 1, "dreb": 4, "ast": 7}, "1": {"pts": 12, "oreb": 4, "dreb": 7},
             "2": {"pts": 6, "tpm": 2}}
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const [S, X] = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T_ = { P: new Map(Object.entries(X).map(([k, v]) => [Number(k), v])) };\n"
            "const T = window.QBSimCourt._test;\n"
            "process.stdout.write(JSON.stringify({mid: T.picksNowHTML(S, T_, false),"
            " end: T.picksNowHTML(S, T_, true)}));")
    r = subprocess.run([node, "-e", prog], input=json.dumps([sim, stats]), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    mid, end = got["mid"], got["end"]
    assert "OUR PICKS IN THIS GAME" in mid and mid.count('class="sg-bx-row sg-pk') == 4, mid
    assert "Nobody" not in mid and "DUNKS" not in mid
    # the scorer's over has cleared; the center's boards (4 + 7) have passed his under; the rest are open
    assert 'sg-pk hit"><small>OVER 22.5 POINTS</small><b>Star Guard</b><span>24 ✓' in mid, mid
    assert 'sg-pk miss"><small>UNDER 9.5 REBOUNDS</small><b>Big Center</b><span>11 ✗' in mid, mid
    assert '"sg-bx-row sg-pk"><small>OVER 2.5 THREES</small><b>Wing Shooter</b><span>2</span>' in mid, mid
    assert '"sg-bx-row sg-pk"><small>UNDER 40.5 PTS + REB + AST</small><b>Star Guard</b><span>36</span>' in mid, mid
    # at the final: the open over lost and the open under won
    assert 'sg-pk miss"><small>OVER 2.5 THREES</small><b>Wing Shooter</b><span>2 ✗' in end, end
    assert 'sg-pk hit"><small>UNDER 40.5 PTS + REB + AST</small><b>Star Guard</b><span>36 ✓' in end, end
    assert "picksNowHTML(sim, T_, over)" in js


def test_a_reader_follows_a_player_on_the_court():
    """2026-12-02: a man in the on-the-floor list is followed (js/simcourt.js renderFloor, wire), and "Next: <name>"
    jumps to his next play: his try, free throw, board, turnover or foul, or the assist, block, steal or foul the row
    names him in (touchOf); a substitution is nobody's play."""
    # t, period, kind, side, a, b: a make by 3 that 5 assisted, a miss by 7 that 6 blocked, 4's board, 3's free throw,
    # a change
    rows = [[10, 1, 0, 0, 3, 5], [20, 1, 0, 1, 7, 6], [21, 1, 2, 0, 4, -1], [30, 1, 1, 0, 3, -1], [31, 1, 5, 0, -1, -1]]
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simcourt.js").read_text()
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const R = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSimCourt._test;\n"
            "process.stdout.write(JSON.stringify([3, 5, 6, 4, 7, 9].map((p) => R.map((r) => T.touchOf(r, p)))"
            ".concat([R.map((r) => T.touchOf(r, null))])));")
    r = subprocess.run([node, "-e", prog], input=json.dumps(rows), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    three, five, six, four, seven, nine, none = json.loads(r.stdout)
    assert three == [True, False, False, True, False], three
    assert five == [True, False, False, False, False] and six == [False, True, False, False, False]
    assert four == [False, False, True, False, False] and seven == [False, True, False, False, False]
    assert nine == [False] * 5 and none == [False] * 5
    assert 'data-scr-follow="${p}" role="button" tabindex="0"' in js
    assert 'if (what === "touch") return stepTo(st, nextShown(st, (r) => touchOf(r, st.follow)));' in js
    assert 'data-scr="touch" title="Jump to his next play" hidden>Next play</button>' in js
    # before the tip the list holds each side's starting five (its first change), so a man can be followed at once
    tip = [[0, 1, 6, 0, -1, -1], [0, 1, 5, 0, [1, 2, 3, 4, 5], -1], [0, 1, 5, 1, [6, 7, 8, 9, 10], -1],
           [12, 1, 0, 0, 3, -1], [40, 1, 5, 0, [1, 2, 3, 4, 11], -1]]
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const R = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSimCourt._test;\n"
            "process.stdout.write(JSON.stringify([[-1, 0], [-1, 1], [0, 0], [2, 0], [4, 0], [2, 1]]"
            ".map(([i, side]) => T.nextOn(R, i, side))));")
    r = subprocess.run([node, "-e", prog], input=json.dumps(tip), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [[1, 2, 3, 4, 5], [6, 7, 8, 9, 10], [1, 2, 3, 4, 5], [1, 2, 3, 4, 11], [], []]
    assert "const on = (now.length || over ? now : nextOn(st.game.plays, st.i, side)).slice()" in js
    assert 'const state = over ? "Final" : !now.length ? "Before the tip"' in js


def test_the_game_in_brief_on_the_court():
    """2026-12-02 (js/simcourt.js recapOf, as js/simgame.js's): the game shown in a few sentences, closed under the
    court until opened: the final, the basket that put the winner ahead for good with the hole it came back from, and
    each side's leading scorer off the game's own box."""
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simcourt.js").read_text()
    # t, period, kind, side, a, b, zone, made, points, x, y, away, home, flags, extra: the visitors lead by 13 in the
    # third, the home side's three with 6:10 left in the fourth puts it ahead for good
    rows = [[30, 1, 0, 0, 0, -1, 3, 1, 3, 0, 0, 3, 0, 0, 0], [1500, 3, 0, 0, 1, -1, 1, 1, 2, 0, 0, 15, 2, 0, 0],
            [2400, 4, 0, 1, 5, -1, 1, 1, 2, 0, 0, 15, 14, 0, 0], [2510, 4, 0, 1, 6, -1, 3, 1, 3, 0, 0, 15, 17, 0, 0],
            [2800, 4, 1, 0, 0, -1, 0, 1, 1, 0, 0, 16, 17, 0, 0]]
    roster = [["Away Zero", 0, "G"], ["Away One", 0, "F"], ["Away Two", 0, "F"], ["Away Three", 0, "C"],
              ["Home Four", 1, "G"], ["Home Five", 1, "C"], ["Home Six", 1, "G"]]
    sim = {"league": "nba", "away": "AWY", "home": "HOM", "roster": roster}
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const I = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSimCourt._test;\n"
            "process.stdout.write(JSON.stringify([T.recapOf(I.sim, {away: 16, home: 17, ot: 0, plays: I.rows}),\n"
            "  T.recapOf(I.sim, {away: 16, home: 17, ot: 2, plays: I.rows}),\n"
            "  T.recapOf(I.sim, {away: 3, home: 3, plays: I.rows})]));")
    r = subprocess.run([node, "-e", prog], input=json.dumps({"rows": rows, "sim": sim}), capture_output=True, text=True,
                       timeout=60)
    assert r.returncode == 0, r.stderr
    one, two, tie = json.loads(r.stdout)
    assert one.startswith("<p>HOM beat AWY 17–16. HOM came back from 13 points down and went ahead for good on Home "
                          "Six’s three-pointer with 6:10 left in the fourth quarter."), one
    assert "Home Six (HOM) had 3 points; Away Zero (AWY) had 4 points." in one, one
    assert two.startswith("<p>HOM beat AWY 17–16 in double overtime."), two
    assert tie == ""
    assert "        ${recapBlock(sim, st.game)}\n        <section class=\"scr-cards\"" in js
    assert '<details class="sg-recap"><summary>The game in brief <small>tells how it ends</small></summary>' in js


def test_the_sim_tab_and_the_game_page_button_are_open_for_the_nba():
    app = (ROOT / "web" / "js" / "app.js").read_text()
    hv = app[app.index("const HIDDEN_VIEWS = {"):app.index("\n};", app.index("const HIDDEN_VIEWS = {"))]
    assert '  nba: ["weather"],' in hv
    why = app[app.index("const HIDDEN_WHY = {"):app.index("\n};", app.index("const HIDDEN_WHY = {"))]
    assert '  nba: { weather: "played indoors" },' in why
    det = (ROOT / "web" / "js" / "detail.js").read_text()
    assert 'const simOn = ["nfl", "cfb", "nhl", "nba", "cbb", "mlb", "wnba"].includes(state.sport)' in det
    assert 'state.sport === "nba"' in det[det.index("function simButtonHTML("):det.index("function gameReportHTML(")]
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    assert 'nba: "nba_simindex.json"' in js and 'nba: "nba_simrecord.json"' in js
    assert 'loadRoom("js/simcourt.js")' in js and "window.QBSimCourt.mount(el, ctx, KIT, head)" in js
    hc = (ROOT / "web" / "js" / "hoopscast.js").read_text()
    assert 'typeof host._hcRedraw === "function"' in hc, "the court redraws the sim's own stage, not the live page"
    launch = (ROOT / "launch.py").read_text()
    assert '"simgame_nba": _simgame_public("nba"),' in launch
    import simgame_build as B
    assert B.BOARDS["nba"] == "web/data/nba.json" and B.index_name("nba") == "nba_simindex.json"
    assert "nba" in SB.LEAGUES and "nba" in B.LEAGUES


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
