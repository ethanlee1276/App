"""Hockey's shots on goal read off every attempt (engine/nhlattempts; 8 December 2026).

A skater's shots on goal are the attempts that reached the net. The box keeps every attempt (nhl_shots: on goal, a
goal, missed, blocked), so his shots can be read off his attempts a minute times the share that reaches the net,
shrunk toward his position's share. What these hold:

  * the attempts are counted off nhl_shots by shooter and night, and a skater's games take them by name and date;
  * the box's weekly fit walks every skater's games forward, chooses the blend on the older half and judges it on
    the newer: a league where shooters differ in how often they shoot but not in how often they hit the net adopts
    it, and a league where the share is each man's own and lasting holds it;
  * the board reads attempts only once the fit is adopted, and only for shots on goal;
  * the fit runs every Wednesday beside the other weekly measurements.
"""

import math
import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import db as D                                 # noqa: E402
from engine import nhlattempts as NA                       # noqa: E402
from engine.nhl import model as M                          # noqa: E402


def _conn():
    d = tempfile.mkdtemp()
    return D.connect(os.path.join(d, "h.db"))


def _poisson(rng, lam):
    k, p, x = 0, math.exp(-lam), rng.random()
    s = p
    while x > s:
        k += 1
        p *= lam / k
        s += p
    return k


def _league(conn, share_of, rate_of, skaters=150, games=64, seed=7):
    """A synthetic league: each skater's attempts a game Poisson at his own rate (18 minutes a night), each one on
    net at his own share; his box score's shots on goal are his attempts on net."""
    rng = random.Random(seed)
    logs, shots = [], []
    ev = 0
    start = 20251001
    for i in range(skaters):
        name = f"Skater {i}"
        pos = "D" if i % 3 == 0 else "C"
        lam, share = rate_of(rng, i), share_of(rng, i)
        for j in range(games):
            date = f"2025-{10 + j // 28:02d}-{1 + j % 28:02d}" if j < 56 else f"2026-01-{1 + j - 56:02d}"
            att = _poisson(rng, lam)
            onnet = sum(1 for _ in range(att) if rng.random() < share)
            gid = 900000 + j * 100 + i % 50
            for k in range(att):
                ev += 1
                kind = "sog" if k < onnet else ("miss" if k % 2 else "block")
                shots.append({"game_id": gid * 1000 + i, "event_id": ev, "date": date, "season": 2025,
                              "team": "AAA", "opponent": "BBB", "shooter_id": str(i), "shooter": name,
                              "goalie_id": "", "goalie": "", "kind": kind, "x": 50.0, "y": 0.0, "dist": 30.0,
                              "angle": 0.0, "shot_type": "wrist", "strength": "ev", "empty_net": 0, "rebound": 0,
                              "rush": 0, "is_goal": 0, "period": 1, "assist1": "", "assist2": "", "t": 100,
                              "pulled": 0})
            for market, value in (("sog", onnet), ("toi", 18.0)):
                logs.append({"sport": "nhl", "season": 2025, "period": date, "game_id": str(gid), "player": name,
                             "team": "AAA", "opponent": "BBB", "position": pos, "home": 1, "market": market,
                             "value": float(value)})
    D.upsert_player_logs(conn, logs)
    D.upsert_nhl_shots(conn, shots)
    conn.commit()


def test_attempts_are_counted_by_shooter_and_night_and_a_skaters_games_take_them():
    conn = _conn()
    _league(conn, lambda rng, i: 0.5, lambda rng, i: 3.0, skaters=3, games=6)
    got = NA.counts(conn)
    rows = conn.execute("SELECT shooter, date, COUNT(*), SUM(kind IN ('goal', 'sog')) FROM nhl_shots "
                        "GROUP BY shooter, date").fetchall()
    assert got and all(got[(r[0], r[1])] == (r[2], r[3]) for r in rows)
    players = NA._logs(conn, None)
    n = NA.attach(conn, players)
    assert n == sum(1 for p in players.values() for g in p["games"] if g.get("att") is not None) > 0
    for name, p in players.items():
        for g in p["games"]:
            if g.get("att") is not None:
                assert g["onnet"] == g["sog"], "a box score's shots on goal are its attempts on net here"


def test_a_league_whose_shooters_differ_in_volume_adopts_the_read():
    # every man hits the net half the time; how often he shoots is his own (1 to 8 attempts a night)
    conn = _conn()
    _league(conn, lambda rng, i: 0.5, lambda rng, i: 1.0 + 7.0 * rng.random(), skaters=160, games=64)
    keep = NA.MIN_JUDGED
    try:
        NA.MIN_JUDGED = 1500
        doc = NA.fit(conn, today="2026-01-10")
    finally:
        NA.MIN_JUDGED = keep
    assert doc["adopted"] and doc["w"] > 0 and doc["z"] >= NA.ADOPT_Z, doc
    assert doc["deviance"]["blend"] < doc["deviance"]["shots"]
    assert abs(doc["priors"]["ratio"] - 1.0) < 1e-6, "the box score's shots are the play-by-play's on net here"
    assert "adopted" in NA.verdict(doc)


def test_a_league_whose_aim_is_each_mans_own_holds_it():
    # every man shoots as often (4 a night); how often he hits the net is his own and lasting (20% to 80%)
    conn = _conn()
    _league(conn, lambda rng, i: 0.2 + 0.6 * rng.random(), lambda rng, i: 4.0, skaters=160, games=64, seed=11)
    keep = NA.MIN_JUDGED
    try:
        NA.MIN_JUDGED = 1500
        doc = NA.fit(conn, today="2026-01-10")
    finally:
        NA.MIN_JUDGED = keep
    assert not doc["adopted"], doc
    assert "held" in NA.verdict(doc)


def test_the_projection_blends_shots_on_goal_alone_and_only_on_an_adopted_fit():
    games = [{"date": f"2025-12-{28 - i:02d}", "toi": 18.0, "sog": 1.0, "points": 0.0, "att": 8.0, "onnet": 4.0}
             for i in range(20)]
    p = {"position": "C", "team": "AAA", "games": games}
    league = {"F": {"sog": 7.0, "points": 2.0, "goals": 0.8, "assists": 1.2, "blocks": 1.5, "sh": 0.09},
              "D": {"sog": 5.0, "points": 1.2, "goals": 0.3, "assists": 0.9, "blocks": 4.0, "sh": 0.05},
              "sv": 0.9, "bands": {}}
    fit = {"adopted": True, "w": 0.6, "k": 150.0,
           "priors": {"F": {"att": 14.0, "share": 0.5, "sog": 7.0}, "D": {"att": 10.0, "share": 0.5, "sog": 5.0},
                      "ratio": 1.0}}
    plain = M.skater_projection(p, "sog", league, {}, "")
    read = M.skater_projection(p, "sog", league, {}, "", att_fit=fit)
    assert plain["att_rate60"] is None and read["att_rate60"] is not None
    # four of his eight a night reach the net: read off his attempts he is a two-shot man, not a one-shot one
    assert read["mean"] > plain["mean"]
    want = (1 - 0.6) * plain["rate60"] + 0.6 * read["att_rate60"]
    assert abs(read["rate60"] - round(want, 3)) <= 0.002
    pts = M.skater_projection(p, "points", league, {}, "")
    assert M.skater_projection(p, "points", league, {}, "", att_fit=fit)["mean"] == pts["mean"]


def test_the_board_reads_attempts_only_once_the_box_has_adopted_them():
    held = {"adopted": False, "w": 0.5, "priors": {"F": {}}}
    adopted = {"adopted": True, "w": 0.5, "k": 150.0, "priors": {"F": {"att": 1, "share": 0.5}}}
    d = Path(tempfile.mkdtemp())
    NA.save(held, d / "f.json")
    assert NA.adopted(d / "f.json") is None
    NA.save(adopted, d / "f.json")
    assert NA.adopted(d / "f.json") == adopted
    assert NA.adopted(d / "missing.json") is None
    src = (ROOT / "nhl_build.py").read_text(encoding="utf-8")
    assert "att_fit = NA.adopted()\n    if att_fit:\n        NA.attach(conn, players)" in src
    assert 'att_fit=att_fit if prop.market == "sog" else None' in src
    assert "goal_out=goal_proj, att_fit=att_fit)" in src


def test_the_week_runs_the_fit():
    mt = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    assert '+ _spawn_module("engine.nhlattempts", log)\n' in mt


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
