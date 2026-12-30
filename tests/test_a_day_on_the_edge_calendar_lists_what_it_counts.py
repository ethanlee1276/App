"""A day on the Record's Edge calendar opens on the bets it counts (30 December 2026).

The cells were drawn from the staked record (the Most Likely picks a league's rule staked in it, the Edge picks the rule
only tracks left out) while a tap lists the Edge picks. On the live site 108 of the calendar's 133 days opened on
another number of bets than the cell counts, and 23 of those with the other sign: 10 December read "62 won, 60 lost,
-4.4u" over a list that went 13-12, +2.1u.

The whole way is run here: a journal with both books in it, the export's own reports, the page's own functions, and
every cell held to the rows the server hands back for that day.

CONTROL: on the page before it the first test fails on the first day (the cell counts 6, the list holds 7: the +200 pick
the rule only tracks), and with that pick left out it fails on the second (the cell counts the staked Most Likely picks)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import ledger as L, stakeplan as SP                  # noqa: E402

REC = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
SINCE = "2026-09-01"


def _fn(src, name):
    at = src.index(f"function {name}(")
    return src[at:src.index("\n}\n", at) + 3]


def _journal():
    """Three days of Edge picks beside a Most Likely list good enough that the rule stakes it from the second day."""
    conn = L.connect(":memory:")
    rows = []
    for day in ("2026-09-01", "2026-09-02", "2026-09-03"):
        for i in range(240):                          # 85% of -200 picks: far past the price, so staked from day two
            rows.append((day, "nba", f"L{i}", "likely_live", -200, "won" if i % 7 else "lost", 0.1))
        for i in range(5):
            rows.append((day, "nba", f"E{i}", "main", -110, "won" if i < 2 else "lost", 1.0))
        rows.append((day, "nba", "long", "main", 200, "won", 0.3))    # past +130: tracked by the rule, never staked
        rows.append((day, "nfl", "N", "main", -110, "won", 1.0))
    rows.append(("2026-09-03", "wnba", "bench", "main", -110, "won", 1.0))
    for day, sport, who, cat, odds, status, stake in rows:
        won = stake * (100 / -odds if odds < 0 else odds / 100)
        conn.execute("INSERT INTO bets (ts,sport,date,player,market,side,line,odds,status,category,stake_units,pnl_units,"
                     "hit_prob) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (day + "T18:00:00", sport, day, who, "pts", "OVER", 20.5, odds, status, cat, stake,
                      won if status == "won" else -stake, 0.6))
    conn.commit()
    return conn


def _calendar(record, scope):
    """The edge calendar's days as the page draws them, off a record file."""
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    js = _fn(APP, "adoptPooledRecord") + _fn(REC, "recCalBooks") + f"""
const d = adoptPooledRecord({json.dumps(record)}), scope = {json.dumps(scope)};
const src = scope ? d.by_sport[scope] : d;
console.log(JSON.stringify({{ days: recCalBooks(src).edge[0], lead: src.curve }}));"""
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def _record(conn):
    staked = SP.staked_reports(conn, sports=["nba", "nfl"], since=SINCE)
    def part(sp):
        return {"overall": L.performance(conn, sp, since=SINCE), "curve": L.pnl_curve(conn, sp, since=SINCE),
                "recent": [], "pooled": L.pooled_report(conn, sp, since=SINCE)}
    return {**part(None), "staked": {k: staked[k] for k in ("overall", "curve", "recent", "plan")},
            "by_sport": {sp: {**part(sp), "staked": staked["by_sport"][sp]} for sp in ("nba", "nfl")}}


def test_every_cell_counts_the_bets_its_list_holds():
    conn = _journal()
    record = _record(conn)
    for scope in (None, "nba", "nfl"):
        got = _calendar(record, scope)
        if got is None:
            return
        assert [d["date"] for d in got["days"]] == ["2026-09-01", "2026-09-02", "2026-09-03"], got["days"]
        for d in got["days"]:
            rows = L.settled_on(conn, d["date"], sport=scope, categories=L.edge_books_for(scope or ""))
            won = sum(r["status"] == "won" for r in rows)
            assert (d["n"], d["w"], d["l"]) == (len(rows), won, len(rows) - won), (scope, d, len(rows), won)
            assert abs(d["day_u"] - sum(r["pnl_units"] for r in rows)) < 0.006, (scope, d)
    # …and this journal is one where the two records part, or the test above proves nothing
    lead = {d["date"]: d["n"] for d in _calendar(record, None)["lead"]}
    assert lead["2026-09-03"] > 200, "the staked record holds the Most Likely picks the rule staked"


def test_a_league_with_a_book_of_its_own_keeps_its_days():
    got = _calendar({"overall": {"settled": 0}, "by_sport": {"ufc": {"overall": {"settled": 1}, "curve": [
        {"date": "2026-11-07", "n": 1, "w": 1, "l": 0, "day_u": 0.9}]}}}, "ufc")
    if got is not None:
        assert [d["date"] for d in got["days"]] == ["2026-11-07"], got


def test_with_the_server_away_the_rows_held_are_the_edge_picks_too():
    i = REC.index("  const calRecent = ")
    assert "(src.pooled || {}).edge_recent || src.recent || []" in REC[i:i + 260]


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
