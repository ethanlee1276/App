"""The forecast chain's outside witness (engine/witness): OpenTimestamps
proofs for the chain head, the public export, the wiring. Fixtures only —
no calendar, no webhook, no box.

Ethan, 2026-10-06: "we're not actually placing bets, but the bets can
still be tracked … and our record could be verified from recommending
those bets."

Run directly: `python3 tests/test_the_record_has_an_outside_witness.py`
"""
import datetime as dt
import hashlib
import os
import sqlite3
import sys
import tempfile
import urllib.error
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import witness as W                                # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
NOW = dt.datetime(2026, 10, 11, 15, 0, tzinfo=dt.timezone.utc)
CAL = "https://a.pool.opentimestamps.org"
#: The calendar behind that pool, as its receipts name it: the one that has the proof.
ALICE = "https://alice.btc.calendar.opentimestamps.org"


def vb(b: bytes) -> bytes:
    return W.varint(len(b)) + b


def pending_ts(nonce=b"\x01" * 8, uri=ALICE) -> bytes:
    """append(nonce) → sha256 → pending attestation, as a calendar answers."""
    return b"\xf0" + vb(nonce) + b"\x08" + b"\x00" + W.PENDING_TAG + vb(vb(uri.encode()))


def committed(digest: bytes, nonce=b"\x01" * 8) -> bytes:
    """What the calendar holds for a digest it was sent: the digest and its nonce, hashed."""
    return hashlib.sha256(digest + nonce).digest()


def block_ts(height=870000, sibling=b"\x07" * 32) -> bytes:
    """What a calendar answers for a commitment once it is mined: the steps up its tree, then the Bitcoin block."""
    return b"\xf1" + vb(sibling) + b"\x08\x08" + b"\x00" + W.BITCOIN_TAG + vb(W.varint(height))


def bitcoin_ts(height=870000, nonce=b"\x01" * 8) -> bytes:
    """A receipt with a fork: the pending attestation kept beside the Bitcoin block's."""
    pend = b"\x00" + W.PENDING_TAG + vb(vb(ALICE.encode()))
    btc = b"\x00" + W.BITCOIN_TAG + vb(W.varint(height))
    return b"\xf0" + vb(nonce) + b"\x08" + b"\xff" + pend + btc


def test_varints_and_the_ots_file_layout():
    for n in (0, 1, 127, 128, 300, 70000):
        assert W._read_varint(W.varint(n), 0) == (n, len(W.varint(n)))
    digest = hashlib.sha256(b"x").digest()
    f = W.ots_file(digest, pending_ts())
    assert f.startswith(W.MAGIC + b"\x01\x08" + digest) and f.endswith(pending_ts())


def test_walk_reads_pending_and_bitcoin_attestations_and_forks():
    assert W.walk(pending_ts()) == {"pending": [ALICE], "bitcoin": [], "ok": True}
    got = W.walk(bitcoin_ts(870123))
    assert got["bitcoin"] == [870123] and got["pending"] == [ALICE] and got["ok"]
    bad = W.walk(b"\x99\x00")
    assert bad["ok"] is False and "unknown op" in bad["error"]


# ─── a ledger with a forecast chain, and a calendar that answers ───────────

def _ledger(dates):
    """A ledger with one pick sealed for each of ``dates``: the day it is filed under, or (label, the game's day)."""
    d = tempfile.mkdtemp()
    conn = sqlite3.connect(Path(d) / "ledger.db")
    conn.row_factory = sqlite3.Row
    conn.executescript("""CREATE TABLE forecast_log (seq INTEGER PRIMARY KEY AUTOINCREMENT,
        sealed_ts TEXT, bet_id INTEGER, ts TEXT, sport TEXT, date TEXT, player TEXT, market TEXT, side TEXT,
        line REAL, odds INTEGER, hit_prob REAL, category TEXT, lead_min REAL, v INTEGER, prev_hash TEXT, hash TEXT);
        CREATE TABLE bets (id INTEGER PRIMARY KEY, date TEXT, game_day TEXT)""")
    prev = "0" * 64
    for i, day in enumerate(dates):
        day, played = day if isinstance(day, tuple) else (day, None)
        conn.execute("INSERT INTO bets VALUES (?,?,?)", (i + 1, day, played))
        h = hashlib.sha256(f"{prev}{i}".encode()).hexdigest()
        conn.execute("INSERT INTO forecast_log (sealed_ts, bet_id, ts, sport, date, player, market, side, line, odds, "
                     "hit_prob, category, lead_min, v, prev_hash, hash) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,2,?,?)",
                     ("2026-10-11T12:00:00Z", i + 1, "2026-10-11T11:59:00Z", "nfl", day, f"P{i}", "rec_yds", "OVER",
                      50.5, -110, 0.6, "main", 300.0, prev, h))
        prev = h
    conn.commit()
    return conn, Path(d)


class FakeCalendar:
    """A pool that takes digests and the calendar behind it, which answers as the real one does: for what it committed to,
    at its own address, and 404 for anything else, the digest it was sent included."""
    def __init__(self, upgraded=False, down=False, uri=ALICE):
        self.upgraded, self.down, self.uri, self.calls, self.holds, self.late = upgraded, down, uri, [], set(), set()

    def __call__(self, method, url, body=None):
        self.calls.append((method, url))
        if self.down:
            raise OSError("no route to host")
        if method == "POST":
            assert url.endswith("/digest") and len(body) == 32
            self.holds.add(committed(body).hex())
            return pending_ts(uri=self.uri)
        at, _, asked = url.rpartition("/timestamp/")
        if self.upgraded and at == ALICE and asked in self.holds - self.late:
            return block_ts()
        raise urllib.error.HTTPError(url, 404, "Not found", {}, None)


def test_an_anchor_is_made_when_the_head_moves_and_the_gap_has_passed():
    conn, d = _ledger(["2026-10-10", "2026-10-10"])
    store = W.connect(d / "witness.db")
    cal, posts = FakeCalendar(), []
    post = lambda s: posts.append(s) or True
    out = W.anchor(conn, store, NOW, http=cal, post=post, out_dir=d / "ots")
    head, seq = W.chain_head(conn)
    assert out["anchored"] and out["head"] == head and out["seq_to"] == 2 and seq == 2
    assert (d / "ots" / f"{head}.ots").read_bytes() == W.ots_file(bytes.fromhex(head), pending_ts())
    assert len(posts) == 1 and head in posts[0] and "#2" in posts[0]
    row = store.execute("SELECT * FROM anchors").fetchone()
    assert row["status"] == "pending" and row["posted"] == 1 and row["calendar"] == CAL
    # Same head: nothing. New row inside the gap: nothing. Past the gap: a second anchor.
    assert W.anchor(conn, store, NOW, http=cal, post=post, out_dir=d / "ots")["why"] == "the head has not moved"
    conn.execute("INSERT INTO forecast_log (sealed_ts, bet_id, sport, date, player, market, side, prev_hash, hash) "
                 "VALUES ('2026-10-11T12:10:00Z', 3, 'nfl', '2026-10-11', 'P2', 'rec_yds', 'OVER', ?, ?)",
                 (head, hashlib.sha256(b"3").hexdigest()))
    conn.commit()
    soon = NOW + dt.timedelta(minutes=5)
    assert W.anchor(conn, store, soon, http=cal, post=post, out_dir=d / "ots")["why"] == "inside the gap"
    later = NOW + dt.timedelta(minutes=45)
    assert W.anchor(conn, store, later, http=cal, post=post, out_dir=d / "ots")["anchored"]
    assert store.execute("SELECT COUNT(*) FROM anchors").fetchone()[0] == 2 and len(posts) == 2


def test_a_dead_calendar_costs_the_anchor_not_the_seal():
    conn, d = _ledger(["2026-10-10"])
    store = W.connect(d / "witness.db")
    out = W.anchor(conn, store, NOW, http=FakeCalendar(down=True), post=lambda s: True, out_dir=d / "ots")
    assert out["anchored"] is False and "calendars unreachable" in out["why"]
    assert store.execute("SELECT COUNT(*) FROM anchors").fetchone()[0] == 0


def _through(timestamp: bytes, msg: bytes) -> tuple:
    """A receipt with no forks run from its digest, as `ots verify` does: (what it comes to at the block, the block)."""
    pos = 0
    while timestamp[pos] != 0:
        op, arg = timestamp[pos], b""
        pos += 1
        if op in W.OPS_BINARY:
            arg, pos = W._read_varbytes(timestamp, pos)
        msg = {0xf0: lambda: msg + arg, 0xf1: lambda: arg + msg, 0x08: lambda: hashlib.sha256(msg).digest()}[op]()
    assert timestamp[pos + 1:pos + 9] == W.BITCOIN_TAG
    payload, end = W._read_varbytes(timestamp, pos + 9)
    assert end == len(timestamp), "nothing after the block"
    return msg, W._read_varint(payload, 0)[0]


def test_a_pending_anchor_is_upgraded_to_its_bitcoin_block_once_the_calendar_has_it():
    conn, d = _ledger(["2026-10-10"])
    store = W.connect(d / "witness.db")
    cal = FakeCalendar()
    W.anchor(conn, store, NOW, http=cal, post=lambda s: True, out_dir=d / "ots")
    cal.calls.clear()
    assert W.upgrade_pending(store, NOW + dt.timedelta(minutes=10), http=cal, out_dir=d / "ots") == 0 and not cal.calls, "too young"
    assert W.upgrade_pending(store, NOW + dt.timedelta(hours=5), http=cal, out_dir=d / "ots") == 0, "still pending"
    head = store.execute("SELECT head FROM anchors").fetchone()[0]
    digest = bytes.fromhex(head)
    # What it committed to, at its own address: never the head, never the pool the head went to.
    assert cal.calls == [("GET", f"{ALICE}/timestamp/{committed(digest).hex()}")], cal.calls
    cal.upgraded = True
    assert W.upgrade_pending(store, NOW + dt.timedelta(hours=6), http=cal, out_dir=d / "ots") == 1
    row = store.execute("SELECT * FROM anchors").fetchone()
    assert row["status"] == "bitcoin" and row["height"] == 870000
    # The proof a reader downloads runs from the head itself to the block, with no step missing.
    proof = (d / "ots" / f"{head}.ots").read_bytes()
    assert proof == row["ots"] and proof.startswith(W.ots_file(digest, b""))
    want = hashlib.sha256(hashlib.sha256(b"\x07" * 32 + committed(digest)).digest()).digest()
    assert _through(proof[len(W.ots_file(digest, b"")):], digest) == (want, 870000)
    assert W.upgrade_pending(store, NOW + dt.timedelta(hours=7), http=cal, out_dir=d / "ots") == 0, "asked once"


def test_what_a_receipt_waits_for_is_worked_out_through_every_step_it_can_hold():
    digest = hashlib.sha256(b"a head").digest()
    pend = b"\x00" + W.PENDING_TAG + vb(vb(ALICE.encode()))
    steps = b"\xf1" + vb(b"before") + b"\x02" + b"\xf2" + b"\xf3" + b"\xf0" + vb(b"after") + b"\x08"
    want = hashlib.sha256(hashlib.sha1(b"before" + digest).digest()[::-1].hex().encode() + b"after").digest()
    assert W.waiting(steps + pend, digest) == [(want, ALICE, len(steps), len(steps + pend), True)]
    # Two calendars on one receipt: the first is followed by more, so nothing can stand in its place.
    bob = b"\x00" + W.PENDING_TAG + vb(vb(b"https://bob.btc.calendar.opentimestamps.org"))
    got = W.waiting(b"\x08" + b"\xff" + pend + bob, digest)
    assert [(c == hashlib.sha256(digest).digest(), u.split("//")[1][:3], last) for c, u, _s, _e, last in got] == [
        (True, "ali", False), (True, "bob", True)], got
    assert W.waiting(b"\x99\x00", digest) == [] == W.waiting(b"\x08", digest), "not a receipt"


def test_only_a_calendar_the_ots_client_trusts_is_asked():
    digest = hashlib.sha256(b"a head").digest()
    for uri in ("https://localhost", "https://10.0.0.1", "http://alice.btc.calendar.opentimestamps.org",
                "https://calendar.opentimestamps.org.evil.example", "https://alice.btc.calendar.opentimestamps.org:8443",
                "https://user@evil.example/.calendar.opentimestamps.org"):
        asked = []
        assert W.upgrade_receipt(digest, pending_ts(uri=uri), http=lambda *a: asked.append(a)) is None and not asked, uri
    assert W._SameAddress().redirect_request(None, None, 302, "", {}, "http://169.254.169.254/") is None


def test_one_that_is_not_ready_never_holds_up_the_rest():
    conn, d = _ledger(["2026-10-10"])
    store = W.connect(d / "witness.db")
    cal = FakeCalendar(upgraded=True)
    heads = []
    for i in range(7):
        h = hashlib.sha256(f"head {i}".encode()).hexdigest()
        cal("POST", f"{CAL}/digest", bytes.fromhex(h))
        store.execute("INSERT INTO anchors (ts, head, seq_to, n, calendar, status, ots) VALUES (?,?,?,?,?,?,?)",
                      (W._iso(NOW), h, i + 1, i + 1, CAL, "pending", W.ots_file(bytes.fromhex(h), pending_ts())))
        heads.append(h)
    store.commit()
    cal.late = {committed(bytes.fromhex(h)).hex() for h in heads[-2:]}          # the two newest are not mined yet
    done = lambda: [r[0] - 1 for r in store.execute("SELECT id FROM anchors WHERE status='bitcoin' ORDER BY id")]
    at = NOW + dt.timedelta(hours=5)
    for want in ([], [3, 4], [1, 2, 3, 4], [0, 1, 2, 3, 4]):
        W.upgrade_pending(store, at, http=cal, out_dir=d / "ots", limit=2)
        assert done() == want, (want, done())
    # Calendars that do not answer cost three waits, not one for every anchor.
    cal.down = True
    cal.calls.clear()
    for h in heads:
        store.execute("UPDATE anchors SET status='pending', ots=? WHERE head=?", (W.ots_file(bytes.fromhex(h), pending_ts()), h))
    assert W.upgrade_pending(store, at, http=cal, out_dir=d / "ots") == 0 and len(cal.calls) == 3


def test_a_store_from_before_keeps_its_anchors():
    d = Path(tempfile.mkdtemp())
    old = sqlite3.connect(d / "witness.db")
    old.executescript(W.SCHEMA.replace(",\n    asked INTEGER DEFAULT 0", ""))
    old.execute("INSERT INTO anchors (ts, head, status) VALUES ('2026-10-11T12:00:00Z', 'ab', 'pending')")
    old.commit()
    assert "asked" not in {r[1] for r in old.execute("PRAGMA table_info(anchors)")}
    old.close()
    for _ in range(2):
        row = W.connect(d / "witness.db").execute("SELECT * FROM anchors").fetchone()
        assert (row["head"], row["asked"]) == ("ab", 0)


def test_the_export_reveals_picks_only_for_days_whose_games_are_over():
    conn, d = _ledger(["2026-10-10", "2026-10-11", "2026-10-12"])     # yesterday, today (ET), tomorrow
    store = W.connect(d / "witness.db")
    W.anchor(conn, store, NOW, http=FakeCalendar(), post=lambda s: True, out_dir=d / "ots")
    p = W.export_payload(conn, store, NOW)
    assert p["seq"] == 3 and len(p["anchors"]) == 1 and p["anchors"][0]["status"] == "pending"
    days = {x["date"]: x for x in p["days"]}
    assert days["2026-10-10"]["picks"][0]["player"] == "P0" and days["2026-10-10"]["anchored"] == 1
    assert days["2026-10-11"]["n"] == 1 and days["2026-10-11"]["picks"] == [], "today's picks are counted, not shown"
    assert days["2026-10-12"]["picks"] == []
    assert [x["date"] for x in p["days"]] == ["2026-10-12", "2026-10-11", "2026-10-10"]
    out = W.export(conn, store, NOW, path=d / "witness.json")
    assert (d / "witness.json").exists() and out["head"] == p["head"]
    # The head was posted here; where none ever was, the page does not say so (29 December 2026: none of 2,374 had been).
    assert "posted publicly" in p["how"]
    store.execute("UPDATE anchors SET posted=0")
    assert "posted publicly" not in W.export_payload(conn, store, NOW)["how"]
    more = (ROOT / "web" / "js" / "more.js").read_text()
    assert '${(w.anchors || []).some((a) => a.posted) ? ", and posted publicly" : ""}' in more and "and posted publicly." not in more


def test_an_nfl_pick_is_shown_after_its_game_and_never_before_it():
    """The NFL files a pick under its week, and "2026-W17" is text that comes before every day of 2027: at midnight on
    1 January the free file would have listed week 17's picks, three days before most of them were played (made to
    happen on a ledger of week 18's picks with the clock on 7 January: 327 of 327 open picks listed, each with its side,
    its line and its price)."""
    dates = [("2026-W16", "2026-12-27"), ("2026-W17", "2026-12-31"), ("2026-W17", "2027-01-03"), ("2026-W18", "2027-01-10"),
             ("2026-W17", None), "2027-01-01", ("2026-W01", "2026-09-10")]
    conn, d = _ledger(dates)
    store = W.connect(d / "witness.db")

    def days(*ymdh):
        p = W.export_payload(conn, store, dt.datetime(*ymdh, tzinfo=dt.timezone.utc))
        return {x["date"]: (x["n"], [y["player"] for y in x["picks"]]) for x in p["days"]}
    new_years_eve, new_year = days(2027, 1, 1, 4), days(2027, 1, 1, 6)            # 11 PM Eastern, and 1 AM
    told = {who for _n, picks in new_year.values() for who in picks}
    assert not told & {"P2", "P3", "P4", "P5"}, f"picks on games still to be played, in a free file: {sorted(told)}"
    assert new_years_eve["2026-12-27"] == (1, ["P0"]), "a week whose games are over is shown, as the page says"
    assert new_years_eve["2026-12-31"] == (1, []) and new_year["2026-12-31"] == (1, ["P1"])
    assert new_year["2027-01-01"] == (1, []), "tonight's picks are counted, not shown"
    assert new_year["2027-01-03"] == (1, []) and new_year["2027-01-10"] == (1, []), "Sunday's picks before Sunday"
    assert not [v for k, v in {**new_years_eve, **new_year}.items() if "W" in k and v[1]], "a pick with no day is never shown"
    assert "2026-09-10" not in new_year and "2026-W01" not in new_year, "September is not in the last 45 days"
    assert days(2027, 1, 4, 6)["2027-01-03"] == (1, ["P2"]) and days(2027, 2, 14, 18)["2027-01-10"] == (1, ["P3"])


def test_run_does_all_three_and_survives_an_empty_chain():
    conn, d = _ledger([])
    store = W.connect(d / "witness.db")
    out = W.run(conn, store, NOW, http=FakeCalendar(), post=lambda s: True,
                out_dir=d / "ots", path=d / "witness.json")
    assert out["anchored"] is False and "empty" in out["why"] and out["upgraded"] == 0
    assert (d / "witness.json").exists(), "the page it writes is the one it was given, never the live one"


def test_the_sweep_calls_the_witness_after_the_heads_and_the_page_is_wired():
    src = (ROOT / "launch.py").read_text()
    assert src.index("_led.record_heads(conn)") < src.index("_wit.run(conn)") < src.index("forecast log   : +")
    app = (ROOT / "web" / "js" / "app.js").read_text()
    html = (ROOT / "web" / "index.html").read_text()
    assert '"verify"' in app.split("const VIEW_ORDER = [", 1)[1].split("];", 1)[0]
    # The page itself loads with the More menu's room since 2026-10-29
    # (js/more.js); app.js keeps the route and the stub that fetches it.
    more = (ROOT / "web" / "js" / "more.js").read_text()
    assert 'if (name === "verify") renderVerify();' in app and "async function renderVerify()" in more
    assert 'roomCall(renderVerify, "renderVerify", "js/more.js"' in app
    assert 'id="view-verify"' in html and 'id="verify-body"' in html
    from engine import gate
    assert "witness.json" in gate.FREE_FILES


if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in fns:
        fn()
        print(f"  ok  {name}")
    print(f"\n{len(fns)} tests passed.")
