"""Hockey's bets get a second look from the box scores alone (engine/nhl/secondlook, 29 December 2026).

The owner: "NHL ... need to be focused on more ... more tools, invent more things". Walked day by day over the season's
8,812 priced prop bets, the 2,646 this look doubts lost 137.5 units and the rest made 15. What these hold:

  * it reads the box scores and the stored shots, and only the days before the one it speaks of;
  * a man with power-play points and close shots is given more than his double without them, and a goalie who leaks and a
    club that allows more both raise a scorer's number;
  * a season without its shots stored gives no look, and a man it does not know, a market it does not read (saves) and a
    bet with no price are not judged;
  * both switches are off: nothing is refused, spared or even made. On, a bet it doubts is no leg, a goal scorer is never
    refused, and Most Likely keeps a dear pick the look stands behind and no other.

    python3 tests/test_a_hockey_bet_gets_a_second_look.py
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import db, gameparlays as GP, likely as K, secondlooks as L  # noqa: E402
from engine.nhl import secondlook as SL                                   # noqa: E402

START = dt.date(2026, 10, 8)
NAMES = ("Power Man", "Plain Man", "Third Man", "Fourth Man")
TONIGHT = [{"home": "BOS", "away": "NYR"}]


def _rows(day, team, opp, home, men, goalie, sa, ga):
    out = []

    def put(who, pos, **stats):
        for market, value in stats.items():
            out.append({"sport": "nhl", "season": 2026, "period": day, "game_id": f"{who}-{day}", "player": who, "team": team,
                        "opponent": opp, "position": pos, "home": home, "market": market, "value": float(value)})
    for i, who in enumerate(men):
        put(who, "D" if i == 3 else "C", goals=0, assists=1 if i < 2 else 0, points=1 if i < 2 else 0, sog=3, blocks=1, toi=18.)
    put(goalie, "G", saves=sa - ga, shots_against=sa, goals_against=ga, toi=60, started=1)
    return out


def _history(days=24, shots=True, leaky=False):
    """Two clubs over `days` nights: Power Man and Plain Man have the same box score, but his points came on the power
    play and his tries from the crease."""
    conn = db.connect(Path(tempfile.mkdtemp()) / "history.db")
    logs, tries, n = [], [], 0
    for i in range(days):
        day = (START + dt.timedelta(days=2 * i)).isoformat()
        logs += _rows(day, "BOS", "NYR", 1, NAMES, "Bos Goalie", 30, 2)
        logs += _rows(day, "NYR", "BOS", 0, ["Ranger " + n_ for n_ in NAMES], "Leaky Goalie", 30, 6 if leaky else 2)
        for team, opp, men in (("BOS", "NYR", NAMES), ("NYR", "BOS", ["Ranger " + n_ for n_ in NAMES])):
            for j, who in enumerate(men):
                for k in range(3):
                    n += 1
                    goal = j == 2 and k == 0
                    tries.append({"game_id": 2026020000 + i, "event_id": n, "date": day, "season": 2026, "team": team,
                                  "opponent": opp, "shooter": who, "kind": "goal" if goal else "sog", "is_goal": int(goal),
                                  "dist": 5.0 if j == 0 else 50.0, "angle": 10.0, "empty_net": 0,
                                  "strength": "PP" if goal else "EV", "assist1": men[0] if goal else "", "assist2": ""})
    db.upsert_player_logs(conn, logs)
    if shots:
        db.upsert_nhl_shots(conn, tries)
    conn.commit()
    return conn


def _with(env: dict, fn):
    was = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        return fn()
    finally:
        for k, v in was.items():
            os.environ.pop(k) if v is None else os.environ.__setitem__(k, v)


def _look(conn, date, **kw):
    return SL.build(conn, date, TONIGHT, force=True, **kw)


def test_it_reads_the_box_and_the_shots_of_the_days_before_only():
    conn = _history()
    days, said = SL.season_days(conn, 2026, "2026-10-20")
    assert said == {"season": 2026, "games": 6, "with_shots": 1.0} and [str(d) for d, _g in days][-1] == "2026-10-18", said
    man = next(m for m in days[0][1][0]["men"] if m["id"] == "power man")
    assert man["pp"] == 1.0 and man["tries"] == 3.0 and abs(man["xg"] - 3 * SL.XG[0, 0, 0]) < 1e-6, man
    plain = next(m for m in days[0][1][0]["men"] if m["id"] == "plain man")
    assert plain["pp"] == 0.0 and abs(plain["xg"] - 3 * SL.XG[7, 0, 0]) < 1e-6, plain
    # What came later changes nothing it says of an earlier night.
    early = _look(conn, "2026-11-10")
    conn.execute("UPDATE player_game_logs SET value=9 WHERE period>='2026-11-10' AND market IN ('goals','points','sog')")
    conn.execute("UPDATE nhl_shots SET strength='PP', dist=3 WHERE date>='2026-11-10'")
    assert _look(conn, "2026-11-10")["men"] == early["men"] and early["men"], early


def test_a_try_the_other_club_blocked_is_still_his():
    """The league files a blocked try under the club that blocked it: read by club alone, a man lost a quarter of his."""
    conn = _history()
    day, base = START.isoformat(), {"game_id": 2026020000, "date": START.isoformat(), "season": 2026, "shooter": "Plain Man",
                                    "is_goal": 0, "dist": 20., "angle": 0., "empty_net": 0, "strength": "EV", "kind": "block"}
    db.upsert_nhl_shots(conn, [dict(base, event_id=901, team="NYR", opponent="BOS"), dict(base, event_id=902, team="NYR", opponent="BOS"),
                               dict(base, event_id=903, team="BOS", opponent="NYR")])       # the last by his own team-mate
    man = SL.shot_days(conn, 2026)[day, "plain man", "BOS"]
    assert man["tries"] == 6.0 and abs(man["xg"] - 3 * SL.XG[7, 0, 0]) < 1e-6, man


def test_the_power_play_the_shots_and_the_goalie_move_the_number():
    look = _look(_history(), "2026-12-01")
    a, b = look["men"]["power man"], look["men"]["plain man"]
    for stat in ("goals", "assists", "points"):
        assert a[stat][0] > 1.05 * b[stat][0], (stat, a[stat], b[stat])
        assert a[stat][1] == b[stat][1], "the plain number knows only his box score"
    walk = SL.walked(_history(), "2026-12-01")[0]
    day = dt.date(2026, 12, 1)
    base = walk.project("power man", "BOS", "NYR", True, day, "bos goalie")["points"]
    walk.nets["bos goalie"] = [900., 140.]
    assert walk.project("power man", "BOS", "NYR", True, day, "bos goalie")["points"] > 1.02 * base, "a goalie who leaks"
    assert walk.project("power man", "BOS", "NYR", False, day, "bos goalie")["toi"] > 0
    before = walk.project("power man", "BOS", "NYR", True, day)["sog"]
    walk.clubs["NYR"]["a"]["sog"] *= 1.3
    assert walk.project("power man", "BOS", "NYR", True, day)["sog"] > before, "a club that allows more shots"


def test_a_goalie_on_our_own_side_is_not_the_one_he_faces():
    walk = SL.walked(_history(), "2026-12-01")[0]
    names = SL.tonight(walk, "2026-12-01", TONIGHT, goalies={"BOS": "Leaky Goalie"})
    walk.nets["leaky goalie"] = [900., 200.]
    after = SL.tonight(walk, "2026-12-01", TONIGHT, goalies={"BOS": "Leaky Goalie"})
    assert after["power man"]["points"] == names["power man"]["points"]
    assert after["ranger power man"]["points"][0] > names["ranger power man"]["points"][0]


def test_what_it_cannot_read_it_does_not_judge():
    assert _look(_history(shots=False), "2026-12-01")["men"] == {}, "no shots stored, no look"
    table = dict(_look(_history(), "2026-12-01"), sport="nhl")
    bet = {"player": "Power Man", "market": "points", "side": "OVER", "line": 0.5, "odds": -150}
    assert SL.votes(table, bet) in (0, 1, 2)
    for other in (dict(bet, player="Nobody"), dict(bet, market="saves"), dict(bet, odds=None), dict(bet, line=None),
                  dict(bet, side="")):
        assert SL.votes(table, other) is None and not _with({SL.ENV: "on"}, lambda: SL.refuses(table, other)), other
    hurt = SL.build(_history(), "2026-12-01", TONIGHT, hurt={"power man"}, force=True)["men"]
    assert "power man" not in hurt and "plain man" in hurt


def _table(p):
    """A look that gives Star Man exactly this chance of an assist."""
    lo, hi = .001, 5.
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if SL.chance(mid, "assists", "OVER", .5) < p else (lo, mid)
    return {"sport": "nhl", "men": {"star man": {"team": "BOS", "toi": 18., **{k: [lo, lo] for k in SL.STATS}}}}


def test_the_line_is_two_and_a_half_points_under_the_price():
    bet = {"player": "Star Man", "market": "assists", "side": "OVER", "line": 0.5, "odds": -200}      # needs 66.7%
    for said, out, n in ((.70, False, 2), (.66, False, 0), (.645, False, 0), (.638, True, 0)):
        t = _table(said)
        assert _with({SL.ENV: "on"}, lambda: (SL.refuses(t, bet), SL.votes(t, bet))) == (out, n), said
        assert not SL.refuses(t, bet), "off, it refuses nothing"
    scorer = dict(bet, market="anytime_goal", odds=150)
    assert not _with({SL.ENV: "on"}, lambda: SL.refuses(_table(.05), scorer)), "it does not pick goal scorers"


def _board(table):
    row = {"player": "Star Man", "team": "BOS", "opponent": "NYR", "home": "BOS", "away": "NYR", "position": "",
           "market": "assists", "market_label": "Assists", "side": "Over", "line": 0.5, "odds": -200, "book": "DraftKings",
           "model_prob": .68, "implied_prob": .68, "game_date": "2099-12-19", "reasons": ["x"]}
    return {"sport": "nhl", "date": "2099-12-19", "games": [{"home": "BOS", "away": "NYR", "date": "2099-12-19"}],
            "most_likely": [row], L.KEY: table}


def test_on_a_bet_it_doubts_rides_no_parlay_and_off_nothing_moves():
    def riders(p):
        return [l["player"] for l in GP.legs_for(_board(_table(p)), "nhl")]
    assert riders(.40) == ["Star Man"], "off by default"
    assert _with({SL.ENV: "on"}, lambda: (riders(.40), riders(.68))) == ([], ["Star Man"])
    off = SL.build(None, "2026-12-01", TONIGHT)
    assert off == {"men": {}, "off": True}, "off, it is not even made"


def test_most_likely_keeps_a_dear_pick_the_look_stands_behind():
    row = {"player": "Star Man", "team": "BOS", "market": "assists", "side": "OVER", "line": .5, "model_prob": .64, "odds": -200,
           "kind": "prop", "book": "FanDuel", "implied_prob": .65, "market_label": "Assists", "reasons": []}

    def listed(p):
        real, K.from_prop = K.from_prop, lambda r, *_a, **_k: dict(r)
        try:
            return [r["player"] for r in K.build([row], sport="nhl", now="2026-12-28T22:00:00Z", spares=SL.spares(_table(p)))]
        finally:
            K.from_prop = real
    assert K.too_dear(row, "nhl") and listed(.68) == [], "off, the price rule stands alone"
    assert _with({SL.LIKELY_ENV: "on"}, lambda: (listed(.68), listed(.55))) == (["Star Man"], [])
    assert SL.spares({"men": {}}) is None and _with({SL.LIKELY_ENV: "on"}, lambda: SL.spares({"men": {}})) is None


def test_the_other_side_of_a_line_is_the_rest_and_a_push_is_left_out():
    t = _table(.70)
    bet = {"player": "Star Man", "market": "assists", "side": "UNDER", "line": 0.5, "odds": 240}      # needs 29.4%
    assert _with({SL.ENV: "on"}, lambda: SL.votes(t, bet)) == 2 and SL.votes(t, dict(bet, odds=200)) == 0
    over, under = SL.chance(3., "sog", "OVER", 3.), SL.chance(3., "sog", "UNDER", 3.)
    assert abs(over + under - 1) < 1e-9 and over > SL.chance(3., "sog", "OVER", 3.5) + .05, (over, under)


def test_a_season_with_half_its_shots_missing_gives_no_look():
    conn = _history()
    conn.execute("DELETE FROM nhl_shots WHERE date>'2026-10-30'")
    assert _look(conn, "2026-12-01")["men"] == {}


def test_most_likely_is_built_with_it():
    import nhl_build
    from engine import likely
    seen, real = [], likely.build
    likely.build = lambda *_a, **kw: seen.append(kw.get("spares")) or []
    try:
        out = {"recommendations": [], "games": [], SL.KEY: _table(.7)}
        for env in ({}, {SL.LIKELY_ENV: "on"}):
            _with(env, lambda: nhl_build.attach_most_likely(dict(out), str(Path(tempfile.mkdtemp()) / "b.json"), "2026-12-01"))
    finally:
        likely.build = real
    assert seen[0] is None and callable(seen[-1]), seen
    stranger = {"player": "Nobody", "market": "assists", "side": "OVER", "line": .5, "odds": -200}
    assert not seen[-1](stranger), "a man it does not know is not spared"


def test_the_build_makes_it_and_hands_it_on():
    import nhl_build
    said = []
    real = SL.build
    SL.build = lambda conn, date, games, **kw: said.append(kw) or {"men": {"x": {}}, "read": []}
    try:
        conn = _history()
        out, _slate = nhl_build.build("2026-12-01", [dict(TONIGHT[0], start="2026-12-01T23:00:00Z", type=2, final=False)], conn,
                                      injuries={"Plain Man": {"status": "Out", "team": "BOS"}},
                                      starters={"NYR": {"name": "Leaky Goalie", "status": "confirmed"}}, lines={})
    finally:
        SL.build = real
    assert out[SL.KEY]["men"] == {"x": {}} and out["second_look"]["men"] == 1
    assert said[0]["hurt"] == {"plain man"} and said[0]["goalies"]["NYR"] == "Leaky Goalie", said


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
    print(f"{len(fns)} tests passed.")
