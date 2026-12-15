"""The paid-access read names who is let into the paid side and why (homecheck paidaccess, engine/paidaudit,
15 December 2026).

The owner: "go through our renewal shit for the site and how people still might have access if they've been
paying for a subscription for a while and they stop paying it". The read lists every account let into the paid side
now by what lets it in, the accounts the billing rules of 15 December drop to free with the reason for each, and the
free access the owner has given (codes, grants, the comp list) apart, each account by number and a masked address.

    python3 tests/test_the_paid_access_read_names_who_is_in_and_why.py
"""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import accounts as A          # noqa: E402
from engine import billing as B           # noqa: E402
from engine import owneraccounts as OA    # noqa: E402
from engine import paidaudit as PA        # noqa: E402
from engine import redeem as RD           # noqa: E402

DAY = 86400


def _db():
    conn = A.connect(os.path.join(tempfile.mkdtemp(), "acc.db"))
    B.init(conn)
    RD.init(conn)
    OA.init(conn)
    return conn


def _user(conn, email):
    _c, who = A.create_user(conn, email, "correct-horse-battery", confirmed=True)
    return who["id"]


def _sub(conn, uid, status, end, sub="sub_Ok1", word=None, disputed=None):
    conn.execute("INSERT OR REPLACE INTO subscriptions (user_id, customer_id, subscription_id, status, period_end, "
                 "plan, event_at, updated_at, disputed_at) VALUES (?,?,?,?,?,?,?,?,?)",
                 (uid, f"cus_{uid}", sub, status, end, "monthly", word, word or time.time(), disputed))
    conn.commit()


def test_it_names_who_pays_who_is_dropped_and_why_and_the_free_access_apart():
    conn = _db()
    now = time.time()
    payer = _user(conn, "payer@example.com")
    stale = _user(conn, "stale@example.com")
    legacy = _user(conn, "legacy@example.com")
    gone = _user(conn, "gone@example.com")
    charged_back = _user(conn, "chargeback@example.com")
    coder = _user(conn, "coder@example.com")
    friend = _user(conn, "friend@example.com")
    _user(conn, "freebie@example.com")
    _sub(conn, payer, "active", now + 20 * DAY, word=now - DAY)
    _sub(conn, stale, "active", now - 5 * DAY, word=now - 35 * DAY)
    _sub(conn, legacy, "active", now + 200 * DAY, sub="pdl_123", word=now - 40 * DAY)
    _sub(conn, gone, B.NOT_FOUND, now + 10 * DAY, word=now - 3600)
    _sub(conn, charged_back, "active", now + 15 * DAY, word=now - DAY, disputed=now - 3600)
    conn.execute("INSERT INTO code_redemptions (code, user_id, months, granted_to, created_at) VALUES (?,?,?,?,?)",
                 ("ANYCODE", coder, 1, now + 20 * DAY, now - 10 * DAY))
    conn.execute("INSERT INTO owner_grants (user_id, until, at) VALUES (?,?,?)", (friend, now + 30 * DAY, now))
    conn.commit()
    lines = PA.report(conn, now=now, comp_emails=["freebie@example.com", "nobody@example.com"])
    text = "\n".join(lines)
    assert "Paid through Stripe now: 1 account(s)" in text, text
    assert "Walled by the rules of 15 December" in text and ": 4 — 3 of them were let in before these rules" in text, text
    assert f"#{stale} s***@e***.com: active — paid through" in text, text
    assert f"#{legacy} l***@e***.com: active — no Stripe subscription id" in text, text
    assert f"#{gone} g***@e***.com: not_found — Stripe has no such subscription" in text, text
    assert f"#{charged_back} c***@e***.com: active — a payment disputed at the bank" in text, text
    assert "Comp list (QB_COMP_EMAILS): 2 address(es), 1 with an account" in text, text
    assert "Free access the owner has given, not a payment: 3 grant(s)" in text, text
    assert f"#{coder} c***@e***.com: redeemed code(s) until" in text and f"#{friend} f***@e***.com: the owner's grant until" in text
    for whole in ("payer@example.com", "stale@example.com", "freebie@example.com", "ANYCODE"):
        assert whole not in text, whole
    assert PA.masked("Jane.Doe@Gmail.com") == "j***@g***.com" and PA.masked("") == "—"


def test_the_comp_list_unread_says_so_and_homecheck_runs_it_read_only():
    conn = _db()
    text = "\n".join(PA.report(conn, comp_emails=None))
    assert "not readable from this shell" in text and "Paid through Stripe now: 0" in text, text
    import homecheck as H
    assert "paidaccess" in H.CHECKS and H.CHECKS["paidaccess"][2] is False, "its own command, not part of all"
    src = open(os.path.join(ROOT, "homecheck.py"), encoding="utf-8").read()
    fn = src[src.index("def _accounts_ro"):src.index("def paidaccess")]
    assert "mode=ro" in fn, "the accounts database opened read-only"
    run = open(os.path.join(ROOT, "docs", "RUN_NEXT.md"), encoding="utf-8").read()
    assert "homecheck.py paidaccess > /tmp/01f.txt" in run and "launch.py --stripe-webhook" in run


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
