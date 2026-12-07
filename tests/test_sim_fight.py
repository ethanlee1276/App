"""The UFC's Sim Game (engine/simfight, engine/simfightboard, simgame_build --league ufc, engine/simfightrecord,
engine/ufc/history.fill_results, web/js/simfight.js).

Ethan, 2026-12-01: "after you're all done with the NFL simulation games and perfected that and added everything
we've talked about, then I want you to move on to every other sport ... we want this feature added for every single
sport." and "we need to add in a record for the simulated games ... to see what we get right and wrong".

What is held here:
  * a replay fights the very fight the 10,000 counted (its winner, ending, round, second and both men's lines), its
    rounds' own numbers add up to the fight's, and every change of spot is written down, so the page can say where the
    fight is at every five-second step (the clinch control the two men split adds up to the clinch's steps);
  * two average men fight like the league (finishes and decisions, strikes a minute, takedowns, control);
  * a bout plays to its market and its method model, and the board's markets on it are counted across the fights;
  * the board reader: the card's bouts and their day in the East, no dossier no fight, the market's chance moving
    a cent fights nothing again, the board's markets once each (the posted pick marked);
  * the build fights a card into the members' folder (its files, index, record and counts), keeps a fight whose
    inputs did not move, and says which bout it could not fight and why;
  * the record grades a fought bout off the stored fight histories (who won, how, when, each man's numbers, the
    board's markets), skips a bout fought against someone else, closes one never fought, and owes the launcher the
    men whose result is not in;
  * the fresh results read files a fighter's newest fights without deleting his history, and the fight log reads a
    recent bout fresh only when asked;
  * the launcher fights the UFC's card each sweep and says so on the heartbeat; the page reads the fights, the Sim tab
    is open for the UFC and each fight card on the UFC tab opens its simulated fight.

Run directly: `python3 tests/test_sim_fight.py`
"""
import datetime as dt
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import simfight as F  # noqa: E402
from engine import simfightboard as FB  # noqa: E402
from engine import simfightrecord as FR  # noqa: E402


def _bout(p_a=0.6, rounds=3):
    wrestler = {"ufc_fights": 8, "td_per15": 4.0, "td_acc": 0.45, "tdd": 0.7, "ctrl_per15": 6.0,
                "archetype": "wrestler", "sub_att_per15": 1.4}
    striker = {"ufc_fights": 8, "slpm": 5.5, "td_per15": 0.3, "archetype": "striker", "kd_per100": 1.6}
    return {"a": "Red Wrestler", "b": "Blue Striker", "date": "2026-12-06", "rounds": rounds, "division": "lightweight",
            "market": {"p_a": p_a}, "fighters": {"Red Wrestler": wrestler, "Blue Striker": striker}}


def _node():
    node = shutil.which("node") or "/opt/node22/bin/node"
    return node if Path(node).exists() else None


def test_a_replay_is_the_fight_the_ten_thousand_counted():
    b = F.Bout(_bout())
    base = F.base_seed(b.a, b.b, "2026-12-06")
    runs = F.simulate(b, 250, base)
    for i in range(250):
        g = F.replay(b, base, i)
        assert (g["winner"], g["method"], g["round"], g["secs"]) == (runs.win[i], runs.method[i], runs.rnd[i],
                                                                     runs.secs[i]), i
        assert [int(v) for v in g["lines"][0] + g["lines"][1]] == [runs.lines[(k, x)][i] for k in (0, 1)
                                                                   for x in range(F.NS)], i
        assert len(g["by_round"]) == g["round"], "a round each, the finishing round the last"
        for k in (0, 1):
            for x in range(F.NS):
                assert abs(sum(r[k][x] for r in g["by_round"]) - g["lines"][k][x]) < 1e-6, (i, k, x)
            landed = sum(r[4] + r[5] + r[6] for r in g["plays"] if r[2] == F.STRIKES and r[3] == k)
            thrown = sum(r[7] for r in g["plays"] if r[2] == F.STRIKES and r[3] == k)
            assert (landed, thrown) == (g["lines"][k][F.SIG_L], g["lines"][k][F.SIG_A]), "every strike on a row"


def test_every_step_of_a_fight_can_be_rebuilt_from_its_rows():
    b = F.Bout(_bout(0.45, 5))
    base = F.base_seed(b.a, b.b, "2026-12-06")
    for i in range(300):
        g = F.replay(b, base, i)
        by_t = {}
        for r in g["plays"]:
            by_t.setdefault(round(r[0], 1), []).append(r)
        for rnd in range(1, g["round"] + 1):
            t0, pos, top, ground, clinch = (rnd - 1) * F.ROUND_S, F.DIST, -1, [0, 0], 0
            for k in range(F.TICKS):
                tk = round(t0 + F.TICK * (k + 1), 1)
                here = [r for r in by_t.get(tk, []) if r[1] == rnd]
                for r in here:
                    if r[2] == F.TD and r[4] == 1:
                        pos, top = F.GROUND, r[3]
                    elif r[2] == F.POS:
                        pos, top = r[4], (r[5] if r[4] == F.GROUND else -1)
                    elif r[2] == F.SWEEP_K:
                        top = r[3]
                if any(r[2] == F.FINISH and r[4] == F.KO for r in here):
                    break
                if pos == F.GROUND:
                    ground[top] += F.TICK
                elif pos == F.CLINCH:
                    clinch += 1
                if any(r[2] == F.FINISH for r in here):
                    break
            exact = [g["by_round"][rnd - 1][s][F.CTRL] for s in (0, 1)]
            rest = [exact[s] - ground[s] for s in (0, 1)]
            assert min(rest) > -1e-9 and abs(sum(rest) - F.TICK * 0.5 * clinch) < 1e-6, (i, rnd, exact, ground, clinch)


def test_two_average_men_fight_like_the_league():
    avg = {"ufc_fights": 0}
    b = F.Bout({"a": "R", "b": "B", "date": "2026-12-06", "rounds": 3, "division": "lightweight",
                "market": {"p_a": 0.5}, "fighters": {"R": avg, "B": avg}})
    runs = F.simulate(b, 3000, 4242)
    sh = F.shares(runs)
    ko, sub = sh["a_ko"] + sh["b_ko"], sh["a_sub"] + sh["b_sub"]
    dec = sh["a_dec"] + sh["b_dec"]
    assert 0.25 < ko < 0.39 and 0.12 < sub < 0.24 and 0.42 < dec < 0.57 and sh["draw"] < 0.03, sh
    mins = sum((r - 1) * 300 + s for r, s in zip(runs.rnd, runs.secs)) / 60.0
    per_min = sum(runs.lines[(0, F.SIG_L)]) / mins
    per15_td = sum(runs.lines[(0, F.TD_L)]) / mins * 15
    assert 3.0 < per_min < 4.1 and 0.8 < per15_td < 1.7, (per_min, per15_td)


def test_a_bout_plays_to_its_market_and_its_method_model_and_counts_the_boards_markets():
    inputs = _bout(0.62)
    inputs["method"] = {"a_ko": 0.12, "a_sub": 0.18, "a_dec": 0.32, "b_ko": 0.2, "b_sub": 0.04, "b_dec": 0.14}
    props = [{"market": "moneyline", "selection": "Red Wrestler", "p": 0.62, "posted": True},
             {"market": "distance", "selection": "Goes the distance", "p": 0.46},
             {"market": "method", "selection": "Blue Striker by KO/TKO", "p": 0.2},
             {"market": "fighter_finish", "selection": "Red Wrestler by finish (KO or SUB)", "p": 0.3},
             {"market": "round", "selection": "Round 1", "p": 0.2}]
    out = F.run(inputs, trials=4000, date="2026-12-06", cal_trials=900, props=props)
    assert abs(out["p_a_win"] + out["p_draw"] / 2 - 0.62) < 0.035, out["p_a_win"]
    for k in ("a_ko", "a_sub", "a_dec", "b_ko", "b_sub", "b_dec"):
        assert abs(out["method"][k] - inputs["method"][k]) < 0.05, (k, out["method"][k])
    hits = {(p["market"], p["selection"]): p["hit"] for p in out["props"]}
    assert abs(hits[("moneyline", "Red Wrestler")] - out["p_a_win"] / (1 - out["p_draw"])) < 0.01
    assert abs(hits[("distance", "Goes the distance")] - out["p_distance"]) < 0.01
    assert abs(hits[("method", "Blue Striker by KO/TKO")] - out["method"]["b_ko"]) < 0.01
    assert hits[("round", "Round 1")] is None, "a market the fights do not answer is not counted"
    assert out["replays"]["typical"]["by_round"] and set(out["replays"]) <= set(F.KIND_NAMES)
    assert len({g["seed"] for g in out["replays"].values()}) == len(out["replays"]), "each kind its own fight"


def _card(start=dt.datetime(2026, 12, 6, 3, tzinfo=dt.timezone.utc)):
    """A two-bout card: the main event at ``start`` (UTC), a prelim three hours before it."""
    iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731

    def rows(a, b, p_a, pick=None):
        mb = [{"market": "moneyline", "selection": a, "p": p_a}, {"market": "moneyline", "selection": b, "p": 1 - p_a},
              {"market": "distance", "selection": "Goes the distance", "p": 0.45}]
        row = {"fight": f"{a} vs {b}", "kind": "pick" if pick else "pass", "market_board": mb}
        if pick:
            row.update(market="moneyline", selection=pick, p_final=p_a)
        return row
    return {"status": "card", "event_date": "2026-12-05",
            "sim_bouts": [{"a": "Islam Striker", "b": "Wally Wrestler", "a_odds": -150, "b_odds": 125,
                           "commence": iso(start), "division": "lightweight", "venue": "UFC APEX",
                           "city": "Las Vegas", "rounds": 5},
                          {"a": "Nobody Known", "b": "Islam Striker", "a_odds": 300, "b_odds": -400,
                           "commence": iso(start - dt.timedelta(hours=3)), "division": "lightweight",
                           "venue": "UFC APEX",
                           "city": "Las Vegas", "rounds": 3}],
            "picks": [rows("Islam Striker", "Wally Wrestler", 0.58, "Islam Striker")], "pass_list": []}


def _dossiers():
    def d(name, **kw):
        x = {"name": name, "age": 30, "division": "lightweight", "archetype": "pressure", "ufc_fights": 9, "fights": 18,
             "record": "15-3", "slpm": 4.1, "sapm": 3.4, "str_def": 0.57, "kd_per100": 1.1, "td_per15": 1.4,
             "td_acc": 0.4, "tdd": 0.66, "ctrl_per15": 2.3, "sub_att_per15": 0.5, "ko_losses": 1, "ko_losses_last3": 0,
             "times_finished": 2, "r3_decay": 0.95, "espn_id": "123"}
        x.update(kw)
        return x
    return {"Islam Striker": d("Islam Striker", archetype="striker", slpm=5.6, kd_per100=1.9),
            "Wally Wrestler": d("Wally Wrestler", archetype="wrestler", td_per15=4.8, ctrl_per15=6.5, espn_id="456")}


def test_the_board_reader_fights_the_card_from_its_own_numbers():
    now = dt.datetime(2026, 12, 5, 12, tzinfo=dt.timezone.utc)
    bouts = FB.board_fights(_card(), now)
    assert [(f["a"], f["date"], f["state"]) for f in bouts] == [("Nobody Known", "2026-12-05", "pre"),
                                                                 ("Islam Striker", "2026-12-05", "pre")], \
        "soonest first, a Saturday night bout after midnight UTC still Saturday's"
    late = FB.board_fights(_card(), dt.datetime(2026, 12, 6, 4, tzinfo=dt.timezone.utc))
    assert all(f["state"] == "post" for f in late)
    from engine.sources.oddsapi import normalize_name
    store = {normalize_name(k): v for k, v in _dossiers().items()}
    f = bouts[1]
    assert FB.fight_inputs(bouts[0], store) is None and FB.missing(bouts[0], store) == ["Nobody Known"]
    inp = FB.fight_inputs(f, store)
    assert inp["market"]["priced"] and abs(inp["market"]["p_a"] - 0.58) < 0.02, inp["market"]
    assert inp["cage_ft"] == 25.0, "the promotion's own facility: a 25-foot cage"
    assert abs(sum(inp["method"].values()) - 1.0) < 0.02 and set(inp["fighters"]) == {"Islam Striker", "Wally Wrestler"}
    nudged = json.loads(json.dumps(inp))
    nudged["market"]["p_a"] += 0.004
    assert FB.inputs_key(nudged, 1, 10000) == FB.inputs_key(inp, 1, 10000), "a cent moves nothing the page shows"
    props = FB.fight_props(_card(), f)
    assert [(p["market"], p["selection"], p["posted"]) for p in props] == [
        ("moneyline", "Islam Striker", True), ("moneyline", "Wally Wrestler", False),
        ("distance", "Goes the distance", False)], "each market once, the posted pick marked"
    assert FB.file_name(f) == "ufc_sim_2026-12-05_ISLAMSTRIKER_WALLYWRESTLER.json"
    assert FB.props_key(props) == FB.props_key([dict(p, p=0.5) for p in props]), "a price moving is not a change"


def test_the_build_fights_a_card_into_the_members_folder():
    tmp = Path(tempfile.mkdtemp())
    try:
        # a card three days out, whatever day the test runs (a bout past its bell keeps its file and is not fought)
        start = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3)).replace(hour=3, minute=0, second=0,
                                                                                  microsecond=0)
        day = (start - dt.timedelta(hours=5)).date().isoformat()
        (tmp / "card.json").write_text(json.dumps(_card(start)))
        (tmp / "dossiers.json").write_text(json.dumps(_dossiers()))
        out, state = tmp / "out", tmp / "state.json"
        args = [sys.executable, str(ROOT / "simgame_build.py"), "--league", "ufc", "--board", str(tmp / "card.json"),
                "--dossiers", str(tmp / "dossiers.json"), "--out", str(out), "--state", str(state), "--trials", "1500"]
        r = subprocess.run(args, capture_output=True, text=True, timeout=300, cwd=str(ROOT))
        assert r.returncode == 0 and "1 bout(s) fought" in r.stdout, r.stdout + r.stderr
        assert "1 without a dossier" in r.stdout, r.stdout
        name = f"ufc_sim_{day}_ISLAMSTRIKER_WALLYWRESTLER.json"
        doc = json.loads((out / name).read_text())
        assert doc["league"] == "ufc" and doc["trials"] == 1500 and doc["cage_ft"] == 25.0 and doc["market"]["priced"]
        assert doc["faces"] == {"0": "https://a.espncdn.com/i/headshots/mma/players/full/123.png",
                                "1": "https://a.espncdn.com/i/headshots/mma/players/full/456.png"}
        assert (out / (name + ".served")).exists(), "served to members like every sim file"
        ix = json.loads((out / "ufc_simindex.json").read_text())
        assert [x["file"] for x in ix["fights"]] == [name] and ix["fights"][0]["typical"]["round"] >= 1
        assert ix["skipped"] == [{"file": f"ufc_sim_{day}_NOBODYKNOWN_ISLAMSTRIKER.json", "a": "Nobody Known",
                                  "b": "Islam Striker", "date": day, "missing": ["Nobody Known"]}]
        rec = json.loads((out / FR.RECORD_NAME).read_text())
        assert rec["league"] == "ufc" and rec["summary"]["fights"] == 0
        assert (out / "sim_record" / "ufc" / f"{day}_ISLAMSTRIKER_WALLYWRESTLER.json.gz").exists()
        st = json.loads(state.read_text())
        assert (st["played"], st["missing"], st["files"]) == (1, 1, 1) and st["game_s"] > 0
        r = subprocess.run(args, capture_output=True, text=True, timeout=300, cwd=str(ROOT))
        assert "0 bout(s) fought" in r.stdout and "1 kept" in r.stdout, r.stdout
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _conn():
    conn = sqlite3.connect(":memory:")
    from engine.ufc.history import COLS
    conn.execute(f"CREATE TABLE ufc_fights ({', '.join(COLS)}, PRIMARY KEY (fighter, comp_id))")
    return conn


def _sim():
    return {"a": "Islam Striker", "b": "Wally Wrestler", "date": "2026-12-05", "rounds": 3, "trials": 10000,
            "market": {"p_a": 0.58, "priced": True}, "p_a_win": 0.57, "p_b_win": 0.42, "p_draw": 0.01,
            "method": {"a_ko": 0.26, "a_sub": 0.06, "a_dec": 0.25, "b_ko": 0.14, "b_sub": 0.04, "b_dec": 0.24,
                       "draw": 0.01},
            "p_distance": 0.5, "finish_round": [[1, 0.12, 0.08], [2, 0.1, 0.05], [3, 0.1, 0.05]],
            "rounds_ou": {"1.5": 0.75, "2.5": 0.58},
            "fighters": [{"name": "Islam Striker", "lines": {"sig": {"mean": 60, "p10": 30, "p50": 58, "p90": 95},
                                                             "td": {"mean": 0.3, "p10": 0, "p50": 0, "p90": 1}}},
                         {"name": "Wally Wrestler", "lines": {"sig": {"mean": 30, "p10": 12, "p50": 28, "p90": 50},
                                                              "td": {"mean": 3, "p10": 1, "p50": 3, "p90": 6}}}],
            "props": [{"market": "moneyline", "selection": "Islam Striker", "p": 0.58, "hit": 0.57, "posted": True},
                      {"market": "distance", "selection": "Goes the distance", "p": 0.45, "hit": 0.5},
                      {"market": "method", "selection": "Islam Striker by KO/TKO", "p": 0.25, "hit": 0.26}]}


def _row(fighter, opp, result, method, rnd, clock, secs, **stats):
    from engine.ufc.history import COLS
    row = {c: None for c in COLS}
    row.update(fighter=fighter, fighter_id="1", comp_id="c1", event_id="e1", date="2026-12-06", opp=opp, opp_id="2",
               result=result, method=method, rnd=rnd, clock=clock, secs=secs, rounds=3, division="Lightweight")
    row.update(stats)
    return row


def _put(conn, row):
    from engine.ufc.history import COLS
    conn.execute(f"INSERT INTO ufc_fights ({', '.join(COLS)}) VALUES ({', '.join('?' * len(COLS))})",
                 [row[c] for c in COLS])


def test_the_record_grades_a_fought_bout_off_the_stored_histories():
    tmp = Path(tempfile.mkdtemp())
    try:
        sim = _sim()
        assert FR.save_pregame(tmp, sim, {"a": sim["a"]})
        conn = _conn()
        today = dt.date(2026, 12, 7)
        assert FR.grade_pass(conn, tmp, today) == {"graded": 0, "waiting": 1, "closed": 0}
        assert FR.owed(tmp, today) == ["Islam Striker", "Wally Wrestler"]
        assert FR.owed(tmp, dt.date(2026, 12, 5)) == [], "the card's own day: nothing to read before the night is over"
        # ESPN's copy before the bell: no winner, no ending — not a result
        _put(conn, _row("Wally Wrestler", "Islam Striker", "D", "", None, "", 900.0))
        assert FR.grade_pass(conn, tmp, today)["graded"] == 0
        conn.execute("DELETE FROM ufc_fights")
        _put(conn, _row("Wally Wrestler", "I. Striker", "L", "KO/TKO", 2, "1:10", 370.0, ssl=20, ssa=50, tdl=4, tda=9,
                        kd=0, sm=1, o_ssl=41, o_ssa=80, o_tdl=0, o_tda=1, o_kd=1, o_sm=0))
        assert FR.grade_pass(conn, tmp, today) == {"graded": 1, "waiting": 0, "closed": 0}
        g = FR.rows(tmp)[0]
        assert g["result"] == {"winner": 0, "how": "ko", "round": 2, "end": 370.0}, "read from the loser's own row"
        assert g["winner_right"] is True and abs(g["said"]["p_way"] - 0.26) < 1e-9
        assert abs(g["brier"]["win"] - (1 - 0.57 / 0.99) ** 2) < 1e-4 and abs(g["brier"]["market"] - 0.42 ** 2) < 1e-4
        assert g["rounds_ou"] == {"1.5": {"p": 0.75, "over": 0}, "2.5": {"p": 0.58, "over": 0}}, "6:10 is under 1.5"
        assert {(b["side"], b["stat"]): b["actual"] for b in g["lines"]} == {(0, "sig"): 41, (0, "td"): 0,
                                                                              (1, "sig"): 20, (1, "td"): 4}
        assert [(p["market"], p["result"]) for p in g["props"]] == [("moneyline", 1.0), ("distance", 0.0),
                                                                    ("method", 1.0)]
        doc = FR.record_doc(tmp)
        s = doc["summary"]
        assert s["fights"] == 1 and s["winner"] == {"right": 1, "of": 1} and s["ways"]["ko"]["seen"] == 1.0
        assert s["lines"]["sig"]["inside"] == 1.0 and s["props"]["won"] == round(2 / 3, 4)
        assert doc["fights"][0]["inside"] == [4, 4] and FR.owed(tmp, today) == []
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_a_bout_fought_against_someone_else_or_never_is_closed_not_graded():
    tmp = Path(tempfile.mkdtemp())
    try:
        sim = _sim()
        FR.save_pregame(tmp, sim, None)
        conn = _conn()
        _put(conn, _row("Islam Striker", "Short Notice Replacement", "W", "DEC", 3, "5:00", 900.0))
        assert FR.grade_pass(conn, tmp, dt.date(2026, 12, 8))["graded"] == 0, "a new opponent is not this bout"
        assert FR.grade_pass(conn, tmp, dt.date(2026, 12, 30)) == {"graded": 0, "waiting": 0, "closed": 1}
        assert FR.rows(tmp) == [] and FR.record_doc(tmp)["summary"]["fights"] == 0
        assert FR.same_man("Jose Aldo", "José Aldo") and FR.same_man("Alex Pereira", "A. Pereira")
        assert not FR.same_man("Alex Pereira", "Bo Pereira") and not FR.same_man("Alex Pereira", "")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_the_fresh_results_read_files_the_newest_fights_and_deletes_nothing():
    from engine.ufc import history as H
    conn = _conn()
    conn.execute("CREATE TABLE ufc_fighters_read (fighter TEXT PRIMARY KEY, fighter_id TEXT, fetched TEXT, fights "
                 "INTEGER, facts TEXT)")
    _put(conn, dict(_row("Islam Striker", "Old Foe", "W", "DEC", 3, "5:00", 900.0), comp_id="old", date="2025-06-01"))
    fight = {"event_id": "e9", "comp_id": "c9", "date": dt.date(2026, 12, 6), "winner": True, "method": "KO/TKO",
             "duration_s": 370.0, "rounds": 3, "division_text": "Lightweight", "period": 2, "clock": 70,
             "opp_id": "2", "opp_name": "Wally Wrestler", "own_row": {"ssl": 41}, "opp_row": {"ssl": 20}}
    calls = []

    def fetch(n):
        calls.append(n)
        if n == "Nobody":
            raise RuntimeError("ESPN down")
        return ("123", [fight])
    out = H.fill_results(conn, ["Nobody", "Islam Striker"], today=dt.date(2026, 12, 7), fetch_fn=fetch)
    assert out == {"read": 2, "fights": 1, "left": 0} and calls == ["Nobody", "Islam Striker"]
    got = conn.execute("SELECT comp_id, result, method, rnd, clock FROM ufc_fights WHERE fighter='Islam Striker' "
                       "ORDER BY date").fetchall()
    assert got == [("old", "W", "DEC", 3, "5:00"), ("c9", "W", "KO/TKO", 2, "1:10")], \
        "the history kept, the new fight filed"
    assert H.fill_results(conn, ["a", "b", "c"], limit=1, fetch_fn=lambda n: None)["left"] == 2


def test_the_fight_log_reads_a_recent_bout_fresh_only_when_asked():
    from engine.sources import espnmma as E
    ME, OPP = "100", "200"
    comps = {"c1": {"id": "c1", "date": "2026-12-06T03:00Z", "format": {"regulation": {"periods": 3}},
                    "competitors": [{"id": ME}, {"id": OPP}]}}
    fresh_comp = {"id": "c1", "date": "2026-12-06T03:00Z", "format": {"regulation": {"periods": 3}},
                  "competitors": [{"id": ME, "winner": True}, {"id": OPP, "winner": False}]}
    seen = []

    def fake(url, cache, ttl=None):
        seen.append((cache, ttl))
        if "eventlog" in url:
            ref = "http://core/events/77/competitions/c1"
            return {"events": {"pageCount": 1, "items": [{"competition": {"$ref": ref}}]}}
        if url.endswith("/status"):
            return {"period": 2, "displayClock": "1:10", "result": {"displayName": "KO/TKO"}}
        if "competitions/" in url:
            return fresh_comp if ttl == E.RESULT_TTL else comps["c1"]
        return {"categories": []}
    keep = E._get_json
    E._get_json = fake
    try:
        _o, plain, _t = E.fight_log(ME, dt.date(2026, 12, 7))
        assert plain[0]["winner"] is None and all(t is None for _c, t in seen), "the scouting read: the cached copies"
        seen.clear()
        _o, fresh, _t = E.fight_log(ME, dt.date(2026, 12, 7), 2, fresh_days=14)
    finally:
        E._get_json = keep
    assert fresh[0]["winner"] is True and fresh[0]["method"] == "KO/TKO" and fresh[0]["duration_s"] == 370
    ttl = dict(seen)
    assert ttl["espn_mma_evlog_100_p1.json"] == E.FRESH_TTL and ttl["espn_mma_stat_c1.json"] == E.RESULT_TTL


def test_the_launcher_fights_the_card_and_reads_the_results_fresh():
    launch = (ROOT / "launch.py").read_text(encoding="utf-8")
    assert 'SIM_LEAGUES = ("nfl", "cfb", "nhl", "nba", "cbb", "ufc", "mlb", "wnba")' in launch
    assert '"simgame_ufc": _simgame_public("ufc"),' in launch
    body = launch[launch.index("def _auto_fight_history("):launch.index("def refresh_ufc(")]
    assert "_sim_fight_results(quiet)" in body and "_hist.fill_results(conn, owed)" in body
    assert "_FR.owed(_gate.FULL_DIR)" in body
    from engine import simgameboard as SB
    import simgame_build as B
    assert "ufc" in SB.LEAGUES and "ufc" in B.LEAGUES and SB.prefix("ufc") == FB.PREFIX
    assert B.BOARDS["ufc"] == "web/data/ufc.json" and B.LEAGUE_BUDGET["ufc"] == (90.0, 200.0)
    assert SB.state_path("ufc").name == "simgame_ufc.json"
    ufc_build = (ROOT / "ufc_build.py").read_text(encoding="utf-8")
    assert 'out["sim_bouts"] = [' in ufc_build


def test_the_page_rebuilds_every_round_and_says_every_ending():
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    out = F.run(_bout(0.55), trials=1500, date="2026-12-06", cal_trials=300)
    js = (ROOT / "web" / "js" / "simfight.js").read_text()
    prog = ("global.window = global; global.document = {}; global.performance = {now: () => 0};\n" + js + "\n"
            "const sim = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSimFight._test;\n"
            "const out = {};\n"
            "for (const [kind, g] of Object.entries(sim.replays)) {\n"
            "  const st = T.stateFor(sim, kind, 'f');\n"
            "  st.i = g.plays.length - 1; st.t = st.end;\n"
            "  const rounds = [];\n"
            "  for (let r = 1; r <= g.round; r++) {\n"
            "    const fs = st.frames.filter((x) => x.rnd === r);\n"
            "    rounds.push([0, 1].map((i) => fs[fs.length - 1].s[i].map((v, k) => v - fs[0].s[i][k])));\n"
            "  }\n"
            "  const said = g.plays.map((r) => T.words(st, r)).filter(Boolean).map((w) => w.text);\n"
            "  const bn = g.plays.map((r, j) => T.bannerFor(st, j)).filter(Boolean).map((b) => b.title);\n"
            "  out[kind] = {last: st.frames[st.frames.length - 1].s, rounds, end: said[said.length - 1], bn};\n"
            "}\n"
            "out.html = T.statsHTML({sim});\n"
            "process.stdout.write(JSON.stringify(out));")
    r = subprocess.run([node, "-e", prog], input=json.dumps(out), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    for kind, g in out["replays"].items():
        x = got[kind]
        for i in (0, 1):
            assert all(abs(a - b) < 1e-6 for a, b in zip(x["last"][i], g["lines"][i])), (kind, i)
        for rnd, want in enumerate(g["by_round"]):
            for i in (0, 1):
                assert all(abs(a - b) < 1e-6 for a, b in zip(x["rounds"][rnd][i], want[i])), (kind, rnd, i)
        winner = (out["a"], out["b"])[g["winner"]] if g["winner"] >= 0 else ""
        assert x["end"].startswith(winner or "A draw") and ("wins by" in x["end"] or "draw" in x["end"]), x["end"]
        last = x["bn"][-1]
        assert last in ("KNOCKOUT", "TKO — GROUND AND POUND", "SUBMISSION", "A DRAW") or "DECISION" in last, last
    assert "What the 1,500 fights said" in got["html"] and "How each man wins" in got["html"]


def test_the_sim_tab_and_each_fight_card_open_the_ufc_s_fights():
    app = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    hv = app[app.index("const HIDDEN_VIEWS = {"):app.index("\n};", app.index("const HIDDEN_VIEWS = {"))]
    assert '  ufc: ["reportpicks", "bestparlays", "overunder", "futures", "injuries", "weather", "race"],' in hv
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    assert 'loadRoom("js/simfight.js")' in js and "window.QBSimFight.mount(el, ctx, KIT, head)" in js
    assert "return `ufc_sim_${date}_${man(g.away)}_${man(g.home)}.json`;" in js, \
        "the build's file name, letter for letter"
    assert 'ufc: "ufc_simindex.json"' in js and 'ufc: "ufc_simrecord.json"' in js
    assert "const boutGames = (d) => (d.sim_bouts || [])" in js and 'href="#ufc">The fight card ›</a>' in js
    more = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
    assert more.count("${simFightLinkHTML(") == 2 and "UFC_SIM_BOUTS = d.sim_bouts || [];" in more
    assert 'href="#sim/ufc/${escapeAttr(slug)}"' in more
    css = (ROOT / "web" / "css" / "simgame.css").read_text(encoding="utf-8")
    assert ".sft-main {" in css and ".sft-cmp li {" in css



def test_the_fight_in_brief():
    """2026-12-02 (js/simfight.js recapOf): the fight shown in a sentence or two, closed under the octagon until
    opened: who won, how and when (or the judges' cards, the winner's score first), and the strikes, knockdowns,
    takedowns and control that told it."""
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simfight.js").read_text()
    # sig, sig tried, head, body, leg, knockdowns, takedowns, tried, control seconds, sub tries, reversals
    lines = [[40, 90, 20, 10, 10, 0, 0, 0, 0, 0, 0], [35, 80, 15, 10, 10, 1, 3, 5, 240, 0, 0]]
    sim = {"a": "Ana Red", "b": "Bo Blue"}
    prog = ("global.window = global; global.document = {};\n" + js + "\n"
            "const I = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSimFight._test, L = I.lines;\n"
            "process.stdout.write(JSON.stringify([\n"
            "  T.recapOf(I.sim, {winner: 1, method: 3, round: 3, secs: 300, cards: [[29, 28], [28, 29], [27, 30]], lines: L}),\n"
            "  T.recapOf(I.sim, {winner: 0, method: 0, round: 1, secs: 75, lines: L}),\n"
            "  T.recapOf(I.sim, {winner: 0, method: 5, round: 3, secs: 300, cards: [[28, 28]], lines: L})]));")
    r = subprocess.run([node, "-e", prog], input=json.dumps({"lines": lines, "sim": sim}), capture_output=True,
                       text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    dec, ko, draw = json.loads(r.stdout)
    assert dec == ("<p>Bo Blue beat Ana Red by split decision (28–29, 29–28, 30–27). Blue landed 35 significant strikes "
                   "to Red’s 40, with a knockdown; Blue landed 3 of 5 takedowns and held 4:00 of control.</p>"), dec
    assert ko.startswith("<p>Ana Red beat Bo Blue by knockout 1:15 into the first round."), ko
    assert draw == "<p>Ana Red and Bo Blue fought to a draw (28–28).</p>", draw
    assert "        ${recapBlock(sim, st.game)}\n        <section class=\"sg-panel sft-stats\"" in js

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
