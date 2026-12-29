"""Free codes hold their limits when requests arrive together (29 December 2026).

A free code is good for so many accounts, and an account gets so many wrong
tries. Both are a count followed by a write, so both are only as good as the
lock around the pair. What these hold, for the site's own codes
(engine/redeem) and for gift codes (engine/gifts):

  * forty wrong codes sent together by one account: eight are looked up, the
    rest are told to wait;
  * forty accounts sending a code good for five together: five get it;
  * twenty wrong tries in a day is the most, however they are spaced, and the
    day after the account may try again;
  * an ordinary member who mistypes twice and then types it right gets in;
  * the owner hears of a run of wrong codes, and not of a handful.

Run directly: `python3 tests/test_free_codes_hold_their_limits.py`
"""
import os
import shutil
import sys
import tempfile
import threading
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import accounts as A        # noqa: E402
from engine import gifts as GF          # noqa: E402
from engine import owneralerts as OA    # noqa: E402
from engine import redeem as RD         # noqa: E402

NOW = 1_800_000_000.0
ENV = {"QB_CODES": "MADEUPCODE:12:5"}


def _db(n):
    d = tempfile.mkdtemp()
    path = os.path.join(d, "acc.db")
    conn = A.connect(path)
    RD.init(conn)
    GF.ensure_tables(conn)
    for i in range(1, n + 1):
        conn.execute("INSERT INTO users(id, email, verifier, created_at) VALUES(?,?,?,?)",
                     (i, f"u{i}@x.invalid", "v", NOW))
    conn.commit()
    return d, path, conn


def _together(path, jobs):
    """Each job on its own connection and thread, as the server's requests are."""
    said, gate = [], threading.Barrier(len(jobs))

    def one(job):
        k = A.connect(path)
        gate.wait()
        try:
            job(k)
            said.append("in")
        except RD.RedeemError as exc:
            said.append(str(exc))
        except Exception as exc:                       # noqa: BLE001: the test says what it was
            said.append(f"{type(exc).__name__}: {exc}")
        finally:
            k.close()
    ts = [threading.Thread(target=one, args=(j,)) for j in jobs]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return Counter(said)


def test_wrong_codes_sent_together_get_eight_tries():
    d, path, conn = _db(2)
    try:
        for uid, ask in ((1, lambda k, j: RD.redeem(k, 1, f"WRONG{j}", now=NOW, env=ENV)),
                         (2, lambda k, j: GF.redeem(k, 2, f"GIFT-AAAA-{j:04d}", now=NOW))):
            got = _together(path, [lambda k, j=j, ask=ask: ask(k, j) for j in range(40)])
            assert got["That code is not valid."] == RD.MAX_ATTEMPTS, got
            assert got["Too many attempts. Try again in an hour."] == 40 - RD.MAX_ATTEMPTS, got
            n = conn.execute("SELECT COUNT(*) FROM code_attempts WHERE user_id=?", (uid,)).fetchone()[0]
            assert n == RD.MAX_ATTEMPTS, n
    finally:
        conn.close()
        shutil.rmtree(d)


def test_a_code_good_for_five_goes_to_five():
    d, path, conn = _db(40)
    try:
        got = _together(path, [lambda k, u=u: RD.redeem(k, u, "MADEUPCODE", now=NOW, env=ENV)
                               for u in range(1, 41)])
        assert got["in"] == 5 and RD.uses(conn, "MADEUPCODE") == 5, got
        assert got["That code is not valid."] == 35, got
    finally:
        conn.close()
        shutil.rmtree(d)


def test_twenty_wrong_tries_is_the_most_in_a_day():
    d, path, conn = _db(1)
    try:
        said = Counter()
        for i in range(48):                             # two an hour, all day
            try:
                RD.redeem(conn, 1, f"WRONG{i}", now=NOW + i * 1790, env=ENV)
            except RD.RedeemError as exc:
                said[str(exc)] += 1
        assert said["That code is not valid."] == RD.MAX_ATTEMPTS_DAY, said
        assert said["Too many attempts today. Try again tomorrow."] == 48 - RD.MAX_ATTEMPTS_DAY, said
        # The day after, the account's own code goes in.
        assert RD.redeem(conn, 1, "MADEUPCODE", now=NOW + 48 * 1790 + RD.DAY_S, env=ENV)["months"] == 12
    finally:
        conn.close()
        shutil.rmtree(d)


def test_a_member_who_mistypes_twice_still_gets_in():
    d, path, conn = _db(1)
    try:
        for wrong in ("MADEUPCODF", "MADEUPCOD"):
            try:
                RD.redeem(conn, 1, wrong, now=NOW, env=ENV)
                raise AssertionError("a wrong code went in")
            except RD.RedeemError as exc:
                assert str(exc) == "That code is not valid."
        assert RD.redeem(conn, 1, " madeupcode ", now=NOW, env=ENV)["months"] == 12
        assert RD.active(conn, 1, NOW)
    finally:
        conn.close()
        shutil.rmtree(d)


def test_the_owner_hears_of_a_run_of_wrong_codes():
    d, path, conn = _db(30)
    try:
        assert OA.codes_tried(conn, NOW) == []
        for u in range(1, OA.CODE_GUESSERS):             # one short of a crowd
            conn.execute("INSERT INTO code_attempts(user_id, at) VALUES(?,?)", (u, NOW - 60))
        assert OA.codes_tried(conn, NOW) == []
        conn.execute("INSERT INTO code_attempts(user_id, at) VALUES(?,?)", (29, NOW - 60))
        p = OA.codes_tried(conn, NOW)
        assert [x["key"] for x in p] == ["codes"] and f"{OA.CODE_GUESSERS} accounts" in p[0]["body"], p
        assert OA.codes_tried(conn, NOW + 3700) == []    # an hour later it is over
    finally:
        conn.close()
        shutil.rmtree(d)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
