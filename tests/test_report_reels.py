"""Run the offline CLI against the actual parlay DDL, never a live board."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import parlayledger, ledger


def run(line=5.5, count=6, label="6+", update="", change=None, license=None):
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        db = base / "sample.db"
        conn = sqlite3.connect(db)
        parlayledger.ensure_schema(conn)
        conn.execute(ledger._BETS_TABLE)
        conn.execute("""INSERT INTO parlays(id,sport,date,grade,source,n_legs,qualified,at_start,
            parlay_type,status,settled_ts,legs_won,legs_lost,legs_void,assumed_dec,pnl_units)
            VALUES(1,'nfl','2025-W01','AAA@BBB','game_two',2,1,1,'same_game','lost',
            '2025-09-08T01:00:00',1,1,0,3.5,-1)""")
        for i, name, status, actual in [(1, "Example One", "won", count), (2, "Example Two", "lost", 2)]:
            conn.execute("""INSERT INTO parlay_legs(parlay_id,leg_no,player,team,market,side,line,status,actual)
                VALUES(1,?,?,'AAA','receptions','OVER',?,?,?)""", (i, name, line, status, actual))
            conn.execute("""INSERT INTO bets(sport,date,player,market,category,game_day)
                VALUES('nfl','2025-W01',?,'receptions','parlay_leg','2025-09-07')""", (name,))
        if update:
            conn.executescript(update)
        conn.commit()
        conn.close()
        shared = dict(player_id="P1", game_id="G1", market="receptions", revision="r2")
        game = dict(sport="nfl", day="2025-09-07", game="AAA@BBB")
        feed = dict(**shared, **game, environment="fixture", provider="example", origin="official",
                    final=True, complete=True, approved=True, grade_revision="r2", ticket=1, leg=1,
                    settled_ts="2025-09-08T01:00:00", box_total=count, label=label,
                    schedule=[dict(**game, id="G1")],
                    roster=[dict(name="Example One", team="AAA", id="P1")],
                    events=[dict(**shared, seq=i, id=f"E{i}", period="Q4", clock="02:15",
                                 decision="overturned" if i == 2 else "confirmed") for i in range(1, count + 2)])
        if change:
            change(feed)
        file = base / "events.json"
        file.write_text(json.dumps(feed))
        cmd = [sys.executable, str(ROOT / "tools/report_reels.py"), str(file),
               "--fixture-db", str(db), "--queue", temp]
        if license:
            ref = base / "license.json"
            ref.write_text(json.dumps(license))
            cmd.extend(["--rights", str(ref)])
        before = db.read_bytes()
        first = subprocess.run(cmd, capture_output=True)
        assert before == db.read_bytes()
        assert not (base / "production-reels.sqlite").exists()
        if first.returncode:
            assert b"Blocked:" in first.stderr, first.stderr
            return None
        assert subprocess.run(cmd, capture_output=True).returncode != 0
        with sqlite3.connect(base / "fixture-reels.sqlite") as queue:
            for day, topic in [("2025-09-07", "other"), ("2025-09-08", json.loads(first.stdout)["topic"])]:
                try:
                    queue.execute("INSERT INTO drafts VALUES ('nfl', ?, ?, '{}')", (day, topic))
                except sqlite3.IntegrityError:
                    continue
                raise AssertionError("duplicate day or topic accepted")
        return json.loads(first.stdout)


def test_threshold_reversal_loss_and_deduplication():
    draft = run()
    assert draft["event_id"] == "E7" and draft["net_units"] == -1
    assert draft["losses"] == 1 and draft["footage"] == "blocked" and not draft["publish"]
    assert run(label="over 5.5")["event_id"] == "E7"
    assert run(6, 7, "over 6.0")["event_id"] == "E8"
    assert run(6, 6, "over 6.0") is None
    assert run(6, 7, "6+") is None


def test_ambiguous_or_ineligible():
    for change in [lambda f: f["roster"].append(f["roster"][0]),
                   lambda f: f["schedule"].append(f["schedule"][0]),
                   lambda f: f.update(grade_revision="r1"), lambda f: f.update(market="targets"),
                   lambda f: f.update(environment="production"), lambda f: f.update(origin="demo"),
                   lambda f: f["events"][0].update(id="E2"), lambda f: f.update(complete=False)]:
        assert run(change=change) is None
    for clause in ("at_start=0", "source='demo'", "source='sgpx_props'", "source='backtest'", "status='open'", "pnl_units=1"):
        assert run(update="UPDATE parlays SET " + clause) is None


def test_rights_and_winning_ticket():
    rights = dict(environment="fixture", owner="Test owner", license_id="test", approved=True,
                  asset_ref="example", game_id="G1", event_id="E7", platform="instagram",
                  commercial_organic=True, geography="worldwide", edit_scope="trim_crop_caption_brand",
                  expires="2099-01-01T00:00:00Z")
    win = run(license=rights, update="""UPDATE parlays SET status='won',legs_won=2,legs_lost=0,pnl_units=2.5;
        UPDATE parlay_legs SET status='won',actual=6 WHERE leg_no=2;""")
    assert win["wins"] == 1 and win["clip"]["asset_ref"] == "example" and not win["publish"]
    for bad in [dict(platform="threads"), dict(expires="2020-01-01T00:00:00Z"),
                dict(owner=""), dict(event_id="other"), dict(commercial_organic=False)]:
        assert run(license={**rights, **bad}) is None


def test_fixture_render_dry_run():
    draft = run()
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "story.json"
        cmd = [sys.executable, str(ROOT / "tools/render_report_reel.py"), str(path),
               "--out", temp, "--dry-run"]
        assert subprocess.run(cmd, capture_output=True).returncode
        path.write_text(json.dumps(draft))
        review = json.loads(subprocess.check_output(cmd))
        movie = Path(review["output"])
        assert review["publish"] is False and review["environment"] == "fixture"
        assert not movie.exists()
        for bad in [dict(environment="production"), dict(publish=True), dict(clip="https://example.invalid"),
                    dict(generated_at="2020-01-01T00:00:00+00:00"), dict(revision="r1"),
                    dict(frames=[]), dict(reason="wrong"), dict(ticket_grade="won")]:
            path.write_text(json.dumps({**draft, **bad}))
            assert subprocess.run(cmd, capture_output=True).returncode, bad
        path.write_text(json.dumps(draft))
        movie.write_bytes(b"original")
        assert subprocess.run(cmd, capture_output=True).returncode
        assert movie.read_bytes() == b"original"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
