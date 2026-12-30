"""The Record adds up, and a check that runs every night says so when it does not (30 December 2026).

The live file's 142 totals were added up by hand that day. One was wrong: "Model versions" on the Record gives each
league's wins, losses and units under each version, and those units were rounded at every bet, so stakes of a twentieth
of a unit drifted (the NFL's 2,571 bets read +1.87u there and +2.14u on the NFL's own Record; four leagues 0.75u out
together). The game reports' calendar rounded at every ticket the same way (0.04u over its 45 days so far).
engine/recordcheck.adds_up now does that addition on the published file, beside the checks the nightly already reads.

CONTROL: on the ledgers before it the first test finds the model versions and the reports' calendar, and each broken
record below (one bet, one day or one line changed) has to be named by its own part."""
import copy
import json
import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import ledger as L, parlayledger, recordcheck as RC      # noqa: E402

BOOKS = ("main", "main", "likely_live", "report", "overunder", "potd", "longshot")


def _record():
    """The export's own file, from a journal with every book in it: three leagues, twelve days, pushes, parlays, SGPX."""
    rng = random.Random(30)
    conn = L.connect(":memory:")
    parlayledger.ensure_schema(conn)
    n = 0
    for sport in ("nba", "nfl", "cfb"):
        for d in range(1, 13):
            day = f"2026-12-{d:02d}"
            for i in range(42):
                n += 1
                cat = BOOKS[i % len(BOOKS)]
                odds = rng.choice((-185, -140, -115, 105, 130))
                stake = {"main": 0.0541, "potd": 1.0}.get(cat, 0.1)
                status = rng.choice(("won", "won", "won", "lost", "lost", "push" if i % 21 == 0 else "lost"))
                win = stake * (100 / -odds if odds < 0 else odds / 100)
                conn.execute(
                    "INSERT INTO bets (ts,sport,date,game_day,player,market,side,line,book,odds,hit_prob,grade,stake_units,"
                    "stake_dollars,status,category,pnl_units,closing_line) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (day + "T18:00:00", sport, day, day, f"P{n}", rng.choice(("points", "rebounds")),
                     rng.choice(("OVER", "UNDER")), 9.5, rng.choice(("FanDuel", "DraftKings")), odds, 0.6,
                     rng.choice(("A", "B")), stake, 0.0, status, cat,
                     round({"won": win, "lost": -stake}.get(status, 0.0), 4), 9.5))
            for src in ("game_three", "game_two", "sgpx_props"):
                won = rng.random() < 0.4
                conn.execute(
                    "INSERT INTO parlays (ts,sport,date,legs_key,parlay_type,n_legs,source,status,pnl_units,notional_units,"
                    "at_start,modeled_joint) VALUES (?,?,?,?,'same_game',3,?,?,?,0.1,1,0.3)",
                    (day + "T12:00:00", sport, day, f"{sport}{day}{src}", src, "won" if won else "lost",
                     0.2417 if won else -0.1))
    conn.commit()
    path = os.path.join(tempfile.mkdtemp(), "record.json")
    L.export_json(conn, path)
    return json.loads(Path(path).read_text(encoding="utf-8"))


RECORD = _record()


def _parts(record):
    return sorted({p["part"] for p in RC.adds_up(record)})


def test_the_export_adds_up():
    r = RECORD
    # Every book is in it, or the sums below would be of nothing.
    assert r["overall"]["settled"] and r["report"]["settled"] and r["potd"]["settled"] and r["overunder"]["settled"]
    assert r["pooled"]["likely"]["settled"] and r["everything"]["sgpx"]["settled"] == 36, r["everything"]["sgpx"]
    assert any(b.get("pushes") for _p, b in RC._blocks(r)), "no push in it"
    assert r["report_calendar"]["all"]["days"] and r["likely_calendar"]["all"]["days"] and r["product_lines"]["parlays"]
    got = RC.adds_up(r)
    assert not got, [p["what"] for p in got]


def test_a_versions_leagues_carry_the_leagues_own_units():
    era = RECORD["model_eras"]["eras"][-1]
    assert era["settled"] == era["wins"] + era["losses"] + era["pushes"], era
    for lg, d in era["by_sport"].items():
        own = RECORD["by_sport"][lg]["overall"]
        assert (d["w"], d["l"]) == (own["wins"], own["losses"]) and abs(d["net_u"] - own["net_units"]) < 0.006, (lg, d)


def test_each_broken_sum_is_named_by_its_part():
    def broken(change):
        r = copy.deepcopy(RECORD)
        change(r)
        return _parts(r)

    def bump(b, k, by=1):
        b[k] += by
    says = lambda parts, name: any(p == f"sums.{name}" or p.startswith(f"sums.{name}.") for p in parts)   # noqa: E731
    # A push left out of a total.
    assert says(broken(lambda r: bump(r["overall"], "pushes")), "overall")
    # A bet in no market; a market's units off by a tenth.
    assert says(broken(lambda r: bump(r["report"]["by_market"]["points"], "l", -1)), "report.by_market")
    assert says(broken(lambda r: bump(r["report"]["by_market"]["points"], "net_u", 0.1)), "report.by_market")
    # A league's own total apart from All.
    assert says(broken(lambda r: bump(r["report_by_sport"]["nba"], "wins")), "report.leagues")
    assert says(broken(lambda r: r["by_sport"]["cfb"]["everything"].pop("sgpx")), "everything.sgpx.leagues")
    # The Edge calendar's cells another set than the Edge picks: what 108 of the live calendar's 133 days were.
    assert says(broken(lambda r: r["pooled"].update(edge_curve=r["staked"]["curve"][:-1])), "edge calendar")
    assert says(broken(lambda r: r["likely_calendar"]["all"]["days"].pop()), "likely calendar")
    # A night's parlays not on the reports' calendar, and one league's day apart from All's.
    assert says(broken(lambda r: bump(r["report_calendar"]["all"]["days"][3], "l", -1)), "report calendar")
    assert says(broken(lambda r: bump(r["report_calendar"]["nfl"]["days"][3], "w")), "report_calendar")
    # A pick page's line that is not the Record's number.
    assert says(broken(lambda r: bump(r["product_lines"]["edge"]["nba"], "settled")), "line.edge.nba")
    assert says(broken(lambda r: bump(r["product_lines"]["parlays"]["nfl"], "net_units", 1.0)), "line.parlays.nfl")


def test_the_nightly_reads_it_and_an_old_or_empty_file_is_not_a_fault():
    assert RC.adds_up in RC.CHECKS
    assert RC.adds_up({}) == [] and RC.adds_up({"by_sport": {"nba": {}}, "pooled": {}, "report_calendar": {}}) == []
    # Another app's file of the owner's bets is not ours to add up.
    assert RC.adds_up({"zeno": {"overall": {"settled": 9, "wins": 1, "losses": 1}}}) == []
    bad = [p for p in RC.check({**RECORD, "overall": {**RECORD["overall"], "settled": 1}}) if p["part"] == "sums.overall"]
    assert bad and bad[0]["level"] == RC.BAD and "1 settled, but" in bad[0]["what"], bad


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
