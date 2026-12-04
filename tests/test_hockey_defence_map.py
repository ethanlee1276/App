"""Hockey's defence map: where each club lets its opponents shoot from, measured held out on the box's shot table and
played in the Sim Games only once it holds (engine/rinkfit, engine/ideagate's "rinkmap" gate, engine/inventionfit's
weekly job, engine/simrinkboard, engine/simrink).

Ethan, 2026-12-02: "make sure we're using all the data that we're using for our pick should also be used for the
simulation as well ... figure out what we're not using, what we are using, and add what needs to be used".

Every hockey Sim Game shot is one of the shooter's own, and the defence entered only as its shots on goal against
and its goalie. The shot table says which defences let their opponents into the crease and the slot and which keep
them at the point. What is held here:
  * each attempt is predicted off the days before its own only, and a defence's map is what it allowed over what its
    shooters' own spots expected (so a club that met point-shooting defencemen is not called soft at the point);
  * on made-up seasons where defences really differ by band the map holds, and where they do not, it does not;
  * nothing reaches a sim until the map holds: no verdict, or a failed one, and the inputs and the engine are as
    before; a holding map hands each club its own, and the engine draws its opponents' shots from their own spots as
    often as the map says (a map of ones plays the game exactly as before), the calibration keeping the level at the
    market's;
  * the box measures it every Thursday (the inventions job), the gate says so, and each hockey sim pass says on the
    heartbeat what it played under, in words only.

Run directly: `python3 tests/test_hockey_defence_map.py`
"""
import json
import math
import os
import random
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))


class _Models:
    """A models directory of its own (engine/modelstate reads QB_MODELS_DIR each call)."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("QB_MODELS_DIR")
        os.environ["QB_MODELS_DIR"] = self.tmp.name
        return self

    def put(self, name, doc):
        with open(os.path.join(self.tmp.name, name), "w") as fh:
            json.dump(doc, fh)

    def __exit__(self, *exc):
        if self.old is None:
            os.environ.pop("QB_MODELS_DIR", None)
        else:
            os.environ["QB_MODELS_DIR"] = self.old
        self.tmp.cleanup()


#: each band's distance range in feet (the crease, the slot, the high slot and circles, the point)
_SPAN = ((2.0, 9.9), (10.0, 19.9), (20.0, 34.9), (35.0, 60.0))


def _db(effect, seed=1, seasons=(2025, 2026), days=70):
    """Made-up seasons of unblocked attempts: thirty-two clubs, eight forwards and four defencemen each with their own
    spots, each defence's own tilt by band (``effect``: its spread, on the log scale)."""
    rng = random.Random(seed)
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE nhl_shots (game_id INTEGER, event_id INTEGER, date TEXT, season INTEGER, team TEXT, "
                 "opponent TEXT, shooter TEXT, kind TEXT, dist REAL, empty_net INTEGER)")
    teams = [f"T{i:02d}" for i in range(32)]
    tilt = {t: [math.exp(effect * rng.gauss(0, 1)) for _ in range(4)] for t in teams}
    fwd, dmen = [0.12, 0.33, 0.35, 0.20], [0.02, 0.08, 0.20, 0.70]
    shooters = {t: [(f"{t}F{j}", [max(0.01, b * (1 + 0.25 * rng.gauss(0, 1))) for b in fwd]) for j in range(8)]
                + [(f"{t}D{j}", [max(0.01, b * (1 + 0.25 * rng.gauss(0, 1))) for b in dmen]) for j in range(4)]
                for t in teams}
    rows, gid = [], 0
    for s in seasons:
        for d in range(days):
            date = f"{s}-{1 + d // 28:02d}-{1 + d % 28:02d}"
            rng.shuffle(teams)
            for g in range(8):
                gid += 1
                a, h = teams[2 * g], teams[2 * g + 1]
                ev = 0
                for off, de in ((a, h), (h, a)):
                    for _ in range(44):
                        name, mix = rng.choice(shooters[off])
                        b = rng.choices(range(4), weights=[mix[k] * tilt[de][k] for k in range(4)])[0]
                        lo, hi = _SPAN[b]
                        ev += 1
                        kind = rng.choice(("sog", "sog", "miss", "goal")) if b < 2 else rng.choice(("sog", "miss"))
                        rows.append((gid, ev, date, s, off, de, name, kind, round(lo + (hi - lo) * rng.random(), 1), 0))
                # an attempt at an open net and a blocked one are not read
                rows.append((gid, ev + 1, date, s, a, h, f"{a}F0", "goal", 80.0, 1))
                rows.append((gid, ev + 2, date, s, h, a, f"{h}F0", "block", 50.0, 0))
    conn.executemany("INSERT INTO nhl_shots VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    return conn


def test_an_attempt_is_read_off_the_days_before_its_own():
    from engine import rinkfit as RF
    from engine.nhl import charts
    assert [hi for _lo, hi, _k, _n in charts.BANDS[:-1]] == list(RF.BAND_EDGES), "the site's own bands"
    assert [k for _lo, _hi, k, _n in charts.BANDS] == list(RF.BANDS)
    assert [RF.band_of(d) for d in (0, 9.9, 10, 19.9, 20, 34.9, 35, 90)] == [0, 0, 1, 1, 2, 2, 3, 3]
    rows = RF.read_rows(_db(0.15, days=30))[2026]
    assert all(r[0].startswith("2026") for r in rows) and len(rows) == 30 * 8 * 88, "open nets and blocks left out"
    cut = sorted({r[0] for r in rows})[-1]
    early = RF.Walk().run([r for r in rows if r[0] < cut])
    full = RF.Walk().run(rows)
    for k in range(len(RF.VARIANTS)):
        assert full.day_gains[k][:-1] == early.day_gains[k], "the last day's attempts change no earlier day's"
    # a defence's map is its attempts allowed over what its own shooters' spots expected, not over the league's: a
    # defenceman who shoots from the point, known as such, does not make the club he meets look soft at the point
    w = RF.Walk(variants=())
    w.run([("2026-01-01", "AAA", "OTH", "AAA D", 3)] * 300
          + [("2026-01-01", "CCC", "OTH", "CCC F", k % 4) for k in range(1000)])
    w.run([("2026-01-02", "AAA", "DEF", "AAA D", 3)] * 30)
    w.run([("2026-01-03", "BBB", "XXX", "BBB F", 0)])
    mix = w._league()
    by_own = w.defence("DEF", mix, 200.0)[3]
    by_league = (30 + 200 * mix[3]) / (30 * mix[3] + 200 * mix[3])
    assert by_own < 1.03 < by_league, (by_own, by_league)


def test_a_real_map_holds_and_none_does_not():
    from engine import rinkfit as RF
    none = RF.measure(RF.read_rows(_db(0.0)))
    conn = _db(0.15)
    some = RF.measure(RF.read_rows(conn))
    assert RF.measure_conn(conn) == some, "the box's streamed walk is the same walk"
    assert not none["map"]["holds"], none["map"]
    assert some["map"]["holds"], some["map"]
    assert some["map"]["how"] == "2025 picks, 2026 judges" and some["map"]["tries"] >= RF.MIN_TRIES
    assert (some["map"]["m"], some["map"]["w"]) in RF.VARIANTS
    single = _db(0.15, seasons=(2026,))
    one = RF.measure({2026: RF.read_rows(single)[2026]})
    assert one["map"]["how"].endswith("its second judges"), "one season: its first half picks, its second judges"
    assert RF.measure_conn(single) == one


def test_nothing_moves_until_the_map_holds():
    from engine import rinkfit as RF, simrinkboard as RB
    conn = _db(0.15, days=20)
    rows = RF.read_rows(conn)[2026]
    T = __import__("test_sim_hockey")
    with _Models() as m:
        assert RF.gate_word() == "unmeasured" and RF.sim_defence(conn) == {}
        m.put(RF.STORE, {"map": {"holds": False, "m": 200.0, "w": 1.0}})
        assert RF.gate_word() == "no" and RF.sim_defence(conn) == {}
        m.put(RF.STORE, {"map": {"holds": True, "m": 200.0, "w": 0.5}})
        assert RF.gate_word() == "map"
        dm = RF.sim_defence(conn, rows=rows)
        assert set(dm) == {r[2] for r in rows}, "every defence that met an attempt"
        one = next(iter(dm.values()))
        assert len(one["mix"]) == 4 and one["w"] == 0.5
        # the board's game inputs carry each club's own, and none without
        rates = {c: {k: T._team(c)[k] for k in ("skaters", "goalies")} for c in ("HOM", "AWY")}
        game = {"home": "HOM", "away": "AWY", "date": "2099-01-01", "spread": -1.5, "total": 6.0}
        plain = RB.game_inputs(game, {"games": []}, rates, {}, set())
        with_map = RB.game_inputs(game, {"games": []}, rates, {}, set(), rmap={"HOM": one, "OTH": one})
        assert plain is not None and all("rmap" not in t for t in plain["teams"].values())
        assert with_map["teams"]["HOM"]["rmap"] == one and "rmap" not in with_map["teams"]["AWY"]
        # the maps are kept on disk against the season's newest day and count
        f1 = RF.factors(conn, 200.0)
        assert os.path.exists(os.path.join(m.tmp.name, RF.FACTOR_STORE)) and RF.factors(conn, 200.0) == f1


def test_the_engine_draws_a_shooters_own_spots_by_the_map():
    from engine import rinkfit as RF, simrink as R
    T = __import__("test_sim_hockey")
    plain = R.Match(T._inputs())
    inputs = T._inputs()
    inputs["teams"]["HOM"]["rmap"] = {"mix": [1.6, 1.3, 1.0, 0.6], "w": 1.0}
    m = R.Match(inputs)
    away, home = m.codes.index("AWY"), m.codes.index("HOM")

    def share(tl, b):
        return sum(1 for tp in tl if RF.band_of(R.shot_geometry(tp[0], tp[1])[0]) == b) / len(tl)
    moved = 0
    for i, (_n, side, pos, _num) in enumerate(m.players):
        if pos == "G" or not m.tmpl[i]:
            continue
        mine = set(m.tmpl[i])
        assert mine <= set(plain.tmpl[i]), "a shot is still one of his own"
        if side == away:
            assert len(m.tmpl[i]) == R.MAP_RES * len(plain.tmpl[i])
            if 0 < share(plain.tmpl[i], 3) < 1:
                assert share(m.tmpl[i], 3) < share(plain.tmpl[i], 3), "fewer from the point against this defence"
                moved += 1
        else:
            assert m.tmpl[i] == plain.tmpl[i], "a club's own map leaves its shooters be"
    assert moved >= 5
    # a map of ones draws every shot as before, so the game plays as before, seed for seed
    flat = T._inputs()
    flat["teams"]["HOM"]["rmap"] = {"mix": [1.0, 1.0, 1.0, 1.0], "w": 1.0}
    a = R.run(T._inputs(), trials=300, date="2026-12-06", cal_trials=200)
    b = R.run(flat, trials=300, date="2026-12-06", cal_trials=200)
    assert a["median"] == b["median"]


def test_the_box_measures_it_weekly_and_says_what_the_sims_play_under():
    from engine import rinkfit as RF, ideagate as G, inventionfit as I, simgameboard as SB, wiremap as W
    assert dict(I.JOBS)["rinkmap"] == ("-m", "engine.rinkfit", "--save")
    assert any(n == "rinkmap" and mod == "rinkfit" for n, mod, *_x in G.GATES)
    assert any(row[0] == "engine.rinkfit" for row in W.FITS)
    with _Models() as m:
        st = {sp: dict((n, s) for n, _mod, _w, s in G.state(sp))["rinkmap"] for sp in ("nhl", "nba")}
        assert st == {"nhl": G.UNMEASURED, "nba": G.ELSEWHERE}
        m.put(RF.STORE, {"map": {"holds": False, "m": 600.0, "w": 0.5}})
        assert dict((n, s) for n, _mod, _w, s in G.state("nhl"))["rinkmap"] == G.MEASURED
        m.put(RF.STORE, {"map": {"holds": True, "m": 600.0, "w": 0.5}})
        assert dict((n, s) for n, _mod, _w, s in G.state("nhl"))["rinkmap"] == G.HOLDS
    assert "zones" in SB.STATE_KEYS
    src = (ROOT / "simgame_build.py").read_text()
    assert '**({"zones": RF.gate_word()} if league == "nhl" else {})' in src
    assert "rmap = RF.sim_defence(conn)" in src and "rmap=rmap)" in src


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
