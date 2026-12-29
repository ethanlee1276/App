"""An account number is never given out twice (29 December 2026).

SQLite gives a new row one past the highest left, so when the newest account
was deleted the next person to join got its number. What is kept outside the
accounts by number (a checkout still open at the payment processor, the
record of the owner's own actions) would then have named the new person.

  * the newest account goes, the next one gets a fresh number: by email and
    by phone, and through a restart;
  * forty people joining at once get forty numbers;
  * a deletion leaves no row of any table naming the account, the welcome
    emails' included, even on a connection without foreign keys.

Run directly: `python3 tests/test_an_account_number_is_never_given_out_twice.py`
"""
import os
import shutil
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import accounts as A    # noqa: E402
from engine import welcome as W     # noqa: E402

GOOD = "correct horse battery"


def _join(conn, who):
    code, out = A.create_user(conn, f"{who}@x.invalid", GOOD, confirmed=True)
    assert code == 200, out
    return out["id"]


def test_the_newest_number_is_not_handed_on():
    d = tempfile.mkdtemp()
    try:
        path = os.path.join(d, "acc.db")
        conn = A.connect(path)
        a, b = _join(conn, "a"), _join(conn, "b")
        assert (a, b) == (1, 2)
        A.delete_user(conn, b)
        c = _join(conn, "c")
        assert c == 3, f"the deleted account's number {b} went to the next one"
        A.delete_user(conn, a)                       # an older one going changes nothing
        code, p = A.create_phone_user(conn, "+12125550142", confirmed=True)
        assert code == 200 and p["id"] == 4, p
        A.delete_user(conn, 4)
        code, p = A.create_phone_user(conn, "+12125550143", confirmed=True)
        assert code == 200 and p["id"] == 5, f"a phone sign-up was given a number that had been used: {p}"
        A.delete_user(conn, 5)
        conn.close()
        conn = A.connect(path)                       # as after a restart
        A.delete_user(conn, 3)                       # every account gone
        assert _join(conn, "d") == 6
        # A refused sign-up still says why.
        assert A.create_user(conn, "d@x.invalid", GOOD, confirmed=True)[0] == 409
        conn.close()
    finally:
        shutil.rmtree(d)


def test_forty_at_once_get_forty_numbers():
    d = tempfile.mkdtemp()
    real, A.hash_password = A.hash_password, lambda p: "v"      # the hashing is not what is tested
    try:
        path = os.path.join(d, "acc.db")
        conn = A.connect(path)
        ids, gate = [], threading.Barrier(40)

        def one(i):
            k = A.connect(path)
            gate.wait()
            ids.append(_join(k, f"m{i}"))
            k.close()
        ts = [threading.Thread(target=one, args=(i,)) for i in range(40)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        assert sorted(ids) == list(range(1, 41)), sorted(ids)
        conn.close()
    finally:
        A.hash_password = real
        shutil.rmtree(d)


def test_the_welcome_emails_go_with_the_account():
    d = tempfile.mkdtemp()
    try:
        conn = A.connect(os.path.join(d, "acc.db"))
        W.ensure_tables(conn)
        uid = _join(conn, "a")
        conn.execute("INSERT OR REPLACE INTO welcome_emails (user_id, salt) VALUES (?, 's')", (uid,))
        conn.commit()
        conn.execute("PRAGMA foreign_keys=OFF")      # a script's connection, say
        A.delete_user(conn, uid)
        assert conn.execute("SELECT COUNT(*) FROM welcome_emails").fetchone()[0] == 0
        conn.close()
    finally:
        shutil.rmtree(d)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
