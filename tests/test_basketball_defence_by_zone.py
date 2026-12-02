"""Basketball's defence by zone: measured held out on the box's shot table, played in the Sim Games only once it
holds (engine/courtfit, engine/ideagate's "zones" gate, engine/inventionfit's weekly job, engine/simcourtboard,
engine/simcourt).

Ethan, 2026-12-02: "make sure we're using all the data that we're using for our pick should also be used for the
simulation as well ... figure out what we're not using, what we are using, and add what needs to be used".

Every basketball Sim Game shot met one number for the defence. The shot table says which defences give up the rim and
which the corner three, and which zones they push shooters into. What is held here:
  * each try is predicted off the days before its own only, and a defence's factor is what it allowed over what its
    shooters' own rates and mixes expected (so a defence that met good shooters is not called soft);
  * on made-up seasons where defences really differ by zone both readings hold, and where they do not, neither does;
  * nothing reaches a sim until a reading holds in its league: no verdict, or a failed one, and the inputs and the
    engine are as before; a holding reading hands each club its own factors and the engine plays them on its
    opponents' shooters (their zone rates, their mix), the calibration keeping the level at the market's;
  * the box measures both leagues every Thursday (the inventions job), the gate says so, and each sim pass reports
    the readings it played under on the heartbeat, in words only.

Run directly: `python3 tests/test_basketball_defence_by_zone.py`
"""
import json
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


def _db(effect, seed=1, seasons=(2025, 2026), days=70):
    """Two made-up seasons of tries: thirty clubs, nine shooters each, each defence's own make factor and mix tilt by
    zone (``effect``: their spread)."""
    from engine import courtfit as CF
    rng = random.Random(seed)
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE nba_shots (game_id TEXT, season INTEGER, date TEXT, player TEXT, team TEXT, "
                 "opponent TEXT, kind TEXT, made INTEGER, zone TEXT)")
    teams = [f"T{i:02d}" for i in range(30)]
    base, mix = [0.65, 0.42, 0.42, 0.39, 0.36], [0.30, 0.15, 0.12, 0.10, 0.33]
    dmake = {t: [1.0 + effect * rng.gauss(0, 1) for _ in range(5)] for t in teams}
    dmix = {t: [1.0 + 2 * effect * rng.gauss(0, 1) for _ in range(5)] for t in teams}
    shooters = {t: [(f"{t}P{j}", [b * (1 + 0.08 * rng.gauss(0, 1)) for b in base]) for j in range(9)] for t in teams}
    rows, gid = [], 0
    for s in seasons:
        for d in range(days):
            date = f"{s}-{1 + d // 28:02d}-{1 + d % 28:02d}"
            rng.shuffle(teams)
            for g in range(6):
                gid += 1
                a, h = teams[2 * g], teams[2 * g + 1]
                for off, de in ((a, h), (h, a)):
                    for _ in range(88):
                        name, rates = rng.choice(shooters[off])
                        z = rng.choices(range(5), weights=[mix[k] * max(0.2, dmix[de][k]) for k in range(5)])[0]
                        made = 1 if rng.random() < min(0.95, rates[z] * max(0.5, dmake[de][z])) else 0
                        rows.append((str(gid), s, date, name, off, de, "3pt" if z >= 3 else "2pt", made, CF.ZONES[z]))
    conn.executemany("INSERT INTO nba_shots VALUES (?,?,?,?,?,?,?,?,?)", rows)
    return conn


def test_a_try_is_read_off_the_days_before_its_own():
    from engine import courtfit as CF
    rows = CF.read_rows(_db(0.06, days=30), "nba")[2026]
    cut = sorted({r[0] for r in rows})[-1]
    early = CF.Walk().run([r for r in rows if r[0] < cut])
    full = CF.Walk().run(rows)
    for k in range(len(CF.VARIANTS)):
        assert full.make_days[k][:-1] == early.make_days[k] and full.mix_days[k][:-1] == early.mix_days[k], \
            "the last day's tries change no earlier day's predictions"
    # a defence's factor is its makes over what its own shooters' rates expected, not over the league's rate: a
    # shooter who makes everything at the rim, known as such, does not make the defence he meets look soft
    w = CF.Walk(variants=())
    w.run([("2026-01-01", "AAA", "OTH", "AAA Ace", 0, 1)] * 300
          + [("2026-01-01", "CCC", "OTH", "CCC Avg", 0, k % 2) for k in range(1000)])
    w.run([("2026-01-02", "AAA", "DEF", "AAA Ace", 0, 1)] * 30)
    w.run([("2026-01-03", "BBB", "XXX", "BBB Two", 0, 0)])
    rate, mix = w._league()
    by_own = w.defence("DEF", rate, mix, 300.0)[0][0]
    by_league = (30 + 300 * rate[0]) / (30 * rate[0] + 300 * rate[0])
    assert by_own < 1.02 < by_league, (by_own, by_league)


def test_real_zone_defences_hold_and_none_do_not():
    from engine import courtfit as CF
    none = CF.measure(CF.read_rows(_db(0.0), "nba"))
    conn = _db(0.06)
    some = CF.measure(CF.read_rows(conn, "nba"))
    assert CF.measure_conn(conn, "nba") == some, "the box's streamed walk is the same walk"
    assert not none["make"]["holds"] and not none["mix"]["holds"], none
    assert some["make"]["holds"] and some["mix"]["holds"], some
    assert some["make"]["how"] == "2025 picks, 2026 judges" and some["make"]["tries"] >= CF.MIN_TRIES
    assert (some["make"]["m"], some["make"]["w"]) in CF.VARIANTS
    single = _db(0.06, seasons=(2026,))
    one = CF.measure({2026: CF.read_rows(single, "nba")[2026]})
    assert one["mix"]["how"].endswith("its second judges"), "one season: its first half picks, its second judges"
    assert CF.measure_conn(single, "nba") == one


def test_nothing_moves_until_a_reading_holds():
    from engine import courtfit as CF, simcourtboard as CB
    conn = _db(0.06, days=20)
    rows = CF.read_rows(conn, "nba")[2026]
    T = __import__("test_sim_basketball")
    with _Models() as m:
        assert CF.gate_word("nba") == "unmeasured" and CF.sim_defence(conn, "nba") == {}
        m.put(CF.STORE, {"nba": {"make": {"holds": False, "m": 300.0, "w": 1.0}, "mix": {"holds": False}}})
        assert CF.gate_word("nba") == "no" and CF.sim_defence(conn, "nba") == {}
        m.put(CF.STORE, {"nba": {"make": {"holds": True, "m": 300.0, "w": 0.5}, "mix": {"holds": False}}})
        assert CF.gate_word("nba") == "make"
        dz = CF.sim_defence(conn, "nba", rows=rows)
        assert set(dz) == {r[2] for r in rows}, "every defence that met a try"
        one = next(iter(dz.values()))
        assert len(one["make"]) == 5 and one["mix"] is None and one["w_make"] == 0.5
        # the board's game inputs carry each club's own, and none without
        rates, proj = {c: T._team(c)["players"] for c in ("HOM", "AWY")}, {}
        game = {"home": "HOM", "away": "AWY", "date": "2099-01-01", "spread": -4.5, "total": 228.5}
        plain = CB.game_inputs(game, {"games": []}, rates, proj, set(), "nba")
        with_dz = CB.game_inputs(game, {"games": []}, rates, proj, set(), "nba",
                                 dzone={"HOM": one, "OTH": one})
        assert plain is not None and all("dzone" not in t for t in plain["teams"].values())
        assert with_dz["teams"]["HOM"]["dzone"] == one and "dzone" not in with_dz["teams"]["AWY"]
        # the factors are kept on disk against the season's newest day and count
        f1 = CF.factors(conn, "nba", 300.0)
        assert os.path.exists(os.path.join(m.tmp.name, CF.FACTOR_STORE)) and CF.factors(conn, "nba", 300.0) == f1


def test_the_engine_plays_a_defence_on_its_opponents_shooters():
    from engine import simcourt as C
    T = __import__("test_sim_basketball")
    plain = C.Match(T._inputs())
    inputs = T._inputs()
    inputs["teams"]["HOM"]["dzone"] = {"make": [1.2, 1.0, 1.0, 1.0, 0.9], "mix": [1.5, 1.0, 1.0, 1.0, 1.0],
                                       "w_make": 1.0, "w_mix": 1.0}
    m = C.Match(inputs)
    away, home = m.codes.index("AWY"), m.codes.index("HOM")
    for p in m.side_players[away]:
        assert abs(m.zfg[p][C.RA] - min(0.85, plain.zfg[p][C.RA] * 1.2)) < 1e-9
        assert abs(m.zfg[p][C.A3] - max(0.15, plain.zfg[p][C.A3] * 0.9)) < 1e-9
        assert m.zmix[p][C.RA] > plain.zmix[p][C.RA] and abs(sum(m.zmix[p]) - 1.0) < 1e-9
    for p in m.side_players[home]:
        assert m.zfg[p] == plain.zfg[p] and m.zmix[p] == plain.zmix[p], "a club's own defence leaves its shooters be"
    a = C.run(T._inputs(), trials=300, date="2099-01-01", cal_trials=200)
    b = C.run(T._inputs(), trials=300, date="2099-01-01", cal_trials=200)
    assert a["median"] == b["median"], "without a defence by zone a game plays as it did"


def test_the_box_measures_it_weekly_and_says_what_the_sims_play_under():
    from engine import courtfit as CF, ideagate as G, inventionfit as I, simgameboard as SB
    assert dict(I.JOBS)["zones"] == ("-m", "engine.courtfit", "--save")
    assert any(n == "zones" and mod == "courtfit" for n, mod, *_x in G.GATES)
    with _Models() as m:
        st = {sp: dict((n, s) for n, _mod, _w, s in G.state(sp))["zones"] for sp in ("nba", "cbb", "nfl")}
        assert st == {"nba": G.UNMEASURED, "cbb": G.UNMEASURED, "nfl": G.ELSEWHERE}
        m.put(CF.STORE, {"cbb": {"mix": {"holds": True, "m": 1000.0, "w": 0.5}}})
        assert dict((n, s) for n, _mod, _w, s in G.state("cbb"))["zones"] == G.HOLDS
        assert dict((n, s) for n, _mod, _w, s in G.state("nba"))["zones"] == G.UNMEASURED
    assert "zones" in SB.STATE_KEYS
    src = (ROOT / "simgame_build.py").read_text()
    assert '**({"zones": CF.gate_word(league)} if league in ("nba", "cbb") else {})' in src
    assert "dzone = CF.sim_defence(conn, league)" in src and "league, dzone=dzone)" in src


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
