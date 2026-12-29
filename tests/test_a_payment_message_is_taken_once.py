"""A message from the payment processor is taken once, and never by the wrong account (29 December 2026).

  * the same message delivered twice at the same moment is taken once, and the
    second is called a duplicate rather than an error (an error's handling
    takes the first one's mark away, so it could be taken again);
  * a payment for an account that has been deleted is acknowledged, writes no
    row, and is put on the owner's desk: before, it failed and was sent again
    for three days with nothing to say why.

Every test is offline.

    python3 tests/test_a_payment_message_is_taken_once.py
"""
import json
import os
import shutil
import sys
import tempfile
import threading
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import accounts as A      # noqa: E402
from engine import billing as B       # noqa: E402
from engine import ownerdesk as OD    # noqa: E402

GOOD = "correct horse battery"


def test_two_deliveries_at_once_are_one():
    d = tempfile.mkdtemp()
    try:
        path = os.path.join(d, "acc.db")
        conn = A.connect(path)
        B.init(conn)
        said = []
        for n in range(20):                                # twenty messages, each delivered eight times together
            gate = threading.Barrier(8)

            def one():
                k = A.connect(path)
                gate.wait()
                try:
                    said.append(B.already_handled(k, f"evt_{n}"))
                except Exception as exc:                   # noqa: BLE001: the test says what it was
                    said.append(type(exc).__name__)
                k.close()
            ts = [threading.Thread(target=one) for _ in range(8)]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
        assert Counter(said) == {False: 20, True: 140}, Counter(said)
        # One whose work failed is taken again, as before.
        B.forget_event(conn, "evt_3")
        assert B.already_handled(conn, "evt_3") is False and B.already_handled(conn, "evt_3") is True
        conn.close()
    finally:
        shutil.rmtree(d)


def _paid(uid):
    return {"id": "evt_x", "type": "checkout.session.completed", "created": 1_800_000_000,
            "data": {"object": {"client_reference_id": str(uid), "customer": "cus_1", "subscription": "sub_1",
                                "payment_status": "paid", "metadata": {"plan": "monthly"}}}}


def test_a_payment_after_the_account_is_gone():
    d = tempfile.mkdtemp()
    was = os.environ.get("QB_SECLOG")
    os.environ["QB_SECLOG"] = log = os.path.join(d, "security.jsonl")
    try:
        conn = A.connect(os.path.join(d, "acc.db"))
        B.init(conn)
        stays = A.create_user(conn, "stays@x.invalid", GOOD, confirmed=True)[1]["id"]
        gone = A.create_user(conn, "gone@x.invalid", GOOD, confirmed=True)[1]["id"]
        A.delete_user(conn, gone)
        assert B.apply_event(conn, B.read_event(_paid(gone))) is False
        assert conn.execute("SELECT COUNT(*) FROM subscriptions").fetchone()[0] == 0
        line = json.loads(open(log).read().splitlines()[-1])
        assert (line["kind"], line["outcome"]) == ("webhook", "no_account"), line
        s = OD.security(path=Path(log))
        assert "the payment with no account" in s["needs"], s["needs"]
        # The account that is still here is served as ever.
        assert B.apply_event(conn, B.read_event(_paid(stays))) is True
        assert B.entitled(conn.execute("SELECT status FROM subscriptions WHERE user_id=?", (stays,)).fetchone()[0])
        conn.close()
    finally:
        if was is None:
            os.environ.pop("QB_SECLOG", None)
        else:
            os.environ["QB_SECLOG"] = was
        shutil.rmtree(d)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
