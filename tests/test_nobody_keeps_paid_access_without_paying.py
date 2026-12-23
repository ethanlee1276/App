"""Nobody keeps paid access without paying: a lapsed, unconfirmed, paused or charged-back account is downgraded to
the free site (engine/billing, 15 December 2026).

The owner: "go through our renewal shit for the site and how people still might have access if they've been
paying for a subscription for a while and they stop paying it, but they still have access or they're not getting
charged ... They should automatically be downgraded to the free account and only have access to the free features
if they don't have an active subscription. And make sure there's no way that they could say they have an active
subscription but they're actually not paying and still have access to the site."

What the audit found, each a way a row said paid while nobody was paying, and what closes it:

  * AN `active` ROW NOTHING BACKED. `entitled` let an `active` row in whatever its date said, and `refresh` could
    not settle a row Stripe refused to read, one whose id is not Stripe's, or one Stripe never spoke for: paid for
    good. A paid row now walls once its paid-through date is two days behind with nothing from Stripe since, or,
    with no date or no Stripe id to read one from, once Stripe's last word on it is two days old (`unconfirmed`).
  * STRIPE SAYING "NO SUCH SUBSCRIPTION" (404) was a read that failed, and the row kept `active`. It is now the end
    of it (`not_found`), and not final: a later read that finds the subscription puts back what Stripe says.
  * PAYMENT COLLECTION PAUSED leaves a Stripe subscription `active` while nothing is charged: read as `paused`.
  * A CHARGEBACK leaves the subscription `active` too: walled from the dispute until it closes in our favour.
  * A ONE-TIME CHECKOUT read as a subscription's would be a plan with no end: only a subscription's Checkout grants.

A paying member is never walled by a late word: a day past the date stays in, and the server's paid check asks
Stripe at once (at most once a minute) before it walls a row for want of Stripe's word.

Every test here is offline: Stripe is a stub, never the network.

    python3 tests/test_nobody_keeps_paid_access_without_paying.py
"""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import accounts as A      # noqa: E402
from engine import billing as B       # noqa: E402

DAY = 86400
SUB = "sub_Paid123"


def _db(email="paid@example.com"):
    d = tempfile.mkdtemp()
    conn = A.connect(os.path.join(d, "acc.db"))
    B.init(conn)
    _code, who = A.create_user(conn, email, "correct-horse-battery", confirmed=True)
    return conn, who["id"]


def _row(conn, uid, status="active", period_end=None, sub=SUB, event_at=None, updated_at=None, cust="cus_P1"):
    conn.execute("INSERT OR REPLACE INTO subscriptions (user_id, customer_id, subscription_id, status, period_end, "
                 "plan, event_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                 (uid, cust, sub, status, period_end, "monthly", event_at,
                  updated_at if updated_at is not None else time.time()))
    conn.commit()


def _sub(status="active", period_end=None, **extra):
    return {"id": SUB, "object": "subscription", "customer": "cus_P1", "status": status,
            "current_period_end": period_end or (time.time() + 20 * DAY), "metadata": {"plan": "monthly"}, **extra}


def test_a_paid_through_date_two_days_gone_with_nothing_from_stripe_walls():
    conn, uid = _db()
    now = time.time()
    # Stripe last spoke a month ago; the date it gave passed three days ago: nothing backs this row.
    _row(conn, uid, period_end=now - 3 * DAY, event_at=now - 33 * DAY, updated_at=now - 33 * DAY)
    st = B.status_for(conn, uid, now=now)
    assert st["entitled"] is False and st["unconfirmed"] is True and st["note"] == B.UNCONFIRMED_NOTE, st
    # A day late stays in: the renewal's word may simply be late.
    _row(conn, uid, period_end=now - 1 * DAY, event_at=now - 31 * DAY, updated_at=now - 31 * DAY)
    st = B.status_for(conn, uid, now=now)
    assert st["entitled"] is True and st["unconfirmed"] is False, st
    # A paid row well inside its period is untouched however long since Stripe last spoke.
    _row(conn, uid, period_end=now + 20 * DAY, event_at=now - 10 * DAY, updated_at=now - 10 * DAY)
    assert B.status_for(conn, uid, now=now)["entitled"] is True
    # A cancellation to the period's end still walls on the second the period ends (unchanged).
    assert not B.paid_now("active", now - 1, now, cancel_at_end=True, subscription_id=SUB, confirmed_at=now)


def test_a_row_stripe_never_backed_walls_once_its_last_word_is_two_days_old():
    conn, uid = _db()
    now = time.time()
    # No Stripe subscription id (a row from before Stripe, say) and no date: paid only while Stripe's word is fresh.
    _row(conn, uid, period_end=None, sub="legacy_9", event_at=None, updated_at=now - 5 * DAY)
    st = B.status_for(conn, uid, now=now)
    assert st["entitled"] is False and st["unconfirmed"] is True, st
    # …a date far ahead does not save a row with no Stripe id to read it from.
    _row(conn, uid, period_end=now + 300 * DAY, sub="legacy_9", event_at=None, updated_at=now - 5 * DAY)
    assert B.status_for(conn, uid, now=now)["entitled"] is False
    # A Checkout that completed an hour ago, its subscription event not landed yet: in.
    _row(conn, uid, period_end=None, sub=SUB, event_at=now - 3600, updated_at=now - 3600)
    assert B.status_for(conn, uid, now=now)["entitled"] is True
    assert B.last_word(None, None) is None and B.last_word(5.0, 9.0) == 9.0 and B.last_word("x", 3.0) == 3.0


def test_stripe_saying_no_such_subscription_walls_and_a_later_read_lets_a_payer_back():
    conn, uid = _db()
    now = time.time()
    _row(conn, uid, period_end=now + 20 * DAY, event_at=now - DAY, updated_at=now - DAY)
    assert B.status_for(conn, uid, now=now)["entitled"] is True

    def gone(_sid):
        err = B.BillingUnavailable("Stripe refused the request (HTTP 404). No such subscription")
        err.http = 404
        raise err
    assert B.refresh(conn, uid, now=now, fetch=gone, every=0) is True
    st = B.status_for(conn, uid, now=now)
    assert st["status"] == B.NOT_FOUND and st["entitled"] is False and "could not find" in st["note"], st
    assert B.NOT_FOUND not in B.FINAL and B.NOT_FOUND not in B.OPEN, "re-read, and deletable"
    # The key put right: the next read finds the subscription, and a paying member is back in.
    assert B.refresh(conn, uid, now=now + 120, fetch=lambda _s: _sub(), every=0) is True
    assert B.status_for(conn, uid, now=now + 120)["entitled"] is True


def test_a_read_that_merely_fails_changes_nothing():
    conn, uid = _db()
    now = time.time()
    _row(conn, uid, period_end=now + 20 * DAY, event_at=now - DAY, updated_at=now - DAY)
    for code in (401, 429, 500, None):
        def boom(_sid, code=code):
            err = B.BillingUnavailable("Stripe refused the request" if code else "Could not reach Stripe")
            if code:
                err.http = code
            raise err
        assert B.refresh(conn, uid, now=now, fetch=boom, every=0) is False, code
        assert B.status_for(conn, uid, now=now)["status"] == "active", code


def test_payment_collection_paused_is_paused():
    ev = B.read_event({"type": "customer.subscription.updated", "created": time.time(),
                       "data": {"object": _sub(pause_collection={"behavior": "void", "resumes_at": None})}})
    assert ev["status"] == "paused" and not B.entitled(ev["status"]), ev
    ev = B.read_event({"type": "customer.subscription.updated", "created": time.time(),
                       "data": {"object": _sub(pause_collection=None)}})
    assert ev["status"] == "active", "resumed: what Stripe says"
    ev = B.read_event({"type": "customer.subscription.updated", "created": time.time(),
                       "data": {"object": _sub(status="canceled", pause_collection={"behavior": "void"})}})
    assert ev["status"] == "canceled"


def test_only_a_subscriptions_checkout_grants_a_plan():
    paid = {"type": "checkout.session.completed", "created": time.time(), "data": {"object": {
        "mode": "payment", "payment_status": "paid", "client_reference_id": "7", "customer": "cus_X"}}}
    assert B.read_event(paid) is None, "a one-time payment is no plan"
    paid["data"]["object"].update(mode="subscription", subscription=SUB)
    assert B.read_event(paid)["status"] == "active"


def test_a_chargeback_walls_until_the_dispute_closes_in_our_favour():
    conn, uid = _db()
    now = time.time()
    _row(conn, uid, period_end=now + 20 * DAY, event_at=now - DAY, updated_at=now - DAY)
    assert set(B.DISPUTE_EVENTS) <= set(B.HANDLED)
    opened = B.read_event({"type": "charge.dispute.created", "created": now,
                           "data": {"object": {"id": "dp_1", "charge": "ch_Paid1", "status": "needs_response"}}})
    asked = []

    def charge(cid):
        asked.append(cid)
        return {"id": cid, "customer": "cus_P1"}
    assert B.apply_dispute(conn, opened, fetch=charge, now=now) is True and asked == ["ch_Paid1"]
    st = B.status_for(conn, uid, now=now)
    assert st["entitled"] is False and st["disputed"] and st["note"] == B.DISPUTED_NOTE, st
    lost = B.read_event({"type": "charge.dispute.closed", "created": now + DAY,
                         "data": {"object": {"id": "dp_1", "charge": "ch_Paid1", "status": "lost"}}})
    assert B.apply_dispute(conn, lost, fetch=charge) is False
    assert B.status_for(conn, uid, now=now)["entitled"] is False, "lost: the wall stays"
    won = dict(lost, dispute_status="won")
    assert B.apply_dispute(conn, won, fetch=charge) is True
    assert B.status_for(conn, uid, now=now)["entitled"] is True, "won: the money is ours again"
    # The webhook's own path (apply_event) hands a dispute to apply_dispute, never writes it as a status.
    B.apply_dispute(conn, opened, fetch=charge, now=now)
    B._get_was = B._get
    try:
        B._get = lambda url, key, timeout=20, headers=None: {"id": "ch_Paid1", "customer": "cus_P1"}
        B.keys_was = B.keys
        B.keys = lambda: ("sk_test_x", "whsec_x", "price_x")
        assert B.apply_event(conn, opened) is True
    finally:
        B._get, B.keys = B._get_was, B.keys_was
    assert B.status_for(conn, uid, now=now)["status"] == "active", "a dispute is no subscription status"
    # A new subscription is paid by a new charge: it starts clean.
    B.apply_event(conn, {"user_id": uid, "customer_id": "cus_P1", "subscription_id": "sub_New456",
                         "status": "active", "period_end": now + 30 * DAY, "at": now + 2 * DAY})
    assert B.status_for(conn, uid, now=now + 2 * DAY)["entitled"] is True


def test_the_paid_check_asks_stripe_before_it_walls_a_payer():
    conn, uid = _db()
    now = time.time()
    _row(conn, uid, period_end=now - 3 * DAY, event_at=now - 33 * DAY, updated_at=now - 33 * DAY)
    reads = []
    saved = (B._get, B.keys)
    try:
        B.keys = lambda: ("sk_test_x", "whsec_x", "price_x")
        B._get = lambda url, key, timeout=20, headers=None: (reads.append(url) or _sub(period_end=now + 27 * DAY))
        st = B.status_for(conn, uid, confirm=True)
        assert st["entitled"] is True and len(reads) == 1 and reads[0].endswith(SUB), (st, reads)
        # Asked at most once a minute: a row Stripe says has lapsed stays walled without a second read.
        _row(conn, uid, period_end=time.time() - 3 * DAY, event_at=now - 33 * DAY, updated_at=now - 33 * DAY)
        conn.execute("UPDATE subscriptions SET checked_at=? WHERE user_id=?", (time.time(), uid))
        conn.commit()
        assert B.status_for(conn, uid, confirm=True)["entitled"] is False and len(reads) == 1
    finally:
        B._get, B.keys = saved
    server = open(os.path.join(ROOT, "server.py"), encoding="utf-8").read()
    body = server[server.index("def _entitled"):][:2200]
    assert 'BI.status_for(conn, who["id"], confirm=True)' in body, "the server's paid check confirms with Stripe"


def test_the_owner_desk_counts_paying_by_the_same_rule():
    from engine import ownerdesk as OD
    conn, uid = _db("desk@example.com")
    now = time.time()
    _row(conn, uid, period_end=now - 3 * DAY, event_at=now - 33 * DAY, updated_at=now - 33 * DAY)
    _c, other = A.create_user(conn, "payer@example.com", "correct-horse-battery", confirmed=True)
    _row(conn, other["id"], period_end=now + 20 * DAY, event_at=now - DAY, updated_at=now - DAY, cust="cus_P2")
    m = OD.money(conn, now)
    assert m["paying"] == 1 and m["statuses"].get("active") == 2, m


def test_the_webhook_setup_adds_the_dispute_events_in_place():
    from engine import stripeset as SS
    posted = []
    saved = (B._get, B._post)
    try:
        B._get = lambda url, key, timeout=20, headers=None: {"data": [
            {"id": "we_1", "url": "https://site.example/api/billing/webhook",
             "enabled_events": list(B.HANDLED[:5])}]}
        B._post = lambda url, headers, body, timeout=20: (posted.append((url, body)) or {"id": "we_1"})
        got = SS.ensure_webhook("sk_test_x", "https://site.example/api/billing/webhook")
    finally:
        B._get, B._post = saved
    assert got.get("updated") is True and got["secret"] is None, got
    assert posted and posted[0][0].endswith("/webhook_endpoints/we_1"), posted
    assert b"charge.dispute.created" in posted[0][1] and b"url=" not in posted[0][1], "events only; URL and secret kept"


def test_the_paywall_says_why_for_each_new_wall():
    """A member walled by these rules sees the server's sentence on the plans page, and for a plan Stripe has not
    confirmed or has no record of, Stripe's billing page one tap away (web/js/account.js pwLapseHTML)."""
    import json
    import subprocess
    acct = open(os.path.join(ROOT, "web", "js", "account.js"), encoding="utf-8").read()

    def fn(name):
        i = acct.index(f"function {name}(")
        return acct[i:acct.index("\n}\n", i) + 3]

    def run(expr):
        js = (f"const escapeHtml = (s) => String(s), icon = () => '', tzOpts = (o) => o;\n{fn('pwSinceHTML')}\n"
              f"{fn('pwLapseHTML')}\nconsole.log(JSON.stringify({expr}));")
        out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout)
    base = "signed_in: true, entitled: false, period_end: 1791072000"
    unconf = run(f"pwLapseHTML({{ {base}, status: 'active', unconfirmed: true, note: 'Not confirmed.' }}, null)")
    assert "Not confirmed." in unconf and 'data-act="billPortal">Manage billing</button>' in unconf, unconf
    gone = run(f"pwLapseHTML({{ {base}, status: 'not_found', note: 'Not found.' }}, null)")
    assert "Not found." in gone and "Manage billing" in gone, gone
    paused = run(f"pwLapseHTML({{ {base}, status: 'paused', note: 'Paused.' }}, null)")
    assert "Paused." in paused and "billPortal" not in paused, paused
    disputed = run(f"pwLapseHTML({{ {base}, status: 'active', disputed: true, note: 'Disputed.' }}, null)")
    assert "Disputed." in disputed and "billPortal" not in disputed, disputed
    card = run(f"pwLapseHTML({{ {base}, status: 'past_due', note: 'Card declined.' }}, null)")
    assert 'data-act="billPortal">Update card</button>' in card, "a failed card keeps its own button"
    assert run(f"pwLapseHTML({{ signed_in: true, entitled: true, status: 'active', note: 'Active.' }}, null)") == ""


def test_a_stripe_message_that_failed_is_applied_when_it_comes_again():
    """23 December 2026: the event was marked done before the work. When Stripe could not be asked whose charge was
    disputed, or the write failed, the retry was answered "duplicate" and the chargeback was never read."""
    import hashlib
    import hmac
    import json
    import server as S
    d = tempfile.mkdtemp()
    path = os.path.join(d, "acc.db")
    conn = A.connect(path)
    B.init(conn)
    _code, who = A.create_user(conn, "paid@example.com", "correct-horse-battery", confirmed=True)
    now = time.time()
    _row(conn, who["id"], period_end=now + 20 * DAY, event_at=now - DAY, updated_at=now - DAY)
    said, logged = [], []

    def deliver(payload):
        raw = json.dumps(payload).encode()
        ts = int(time.time())
        sig = hmac.new(b"whsec_x", f"{ts}.".encode() + raw, hashlib.sha256).hexdigest()
        h = S.Handler.__new__(S.Handler)
        h.headers = {"Stripe-Signature": f"t={ts},v1={sig}"}
        h.client_address = ("127.0.0.1", 1)
        h._send = lambda code, body, *a, **k: said.append((code, json.loads(body)))
        h._billing_webhook(raw)
        return said[-1]

    def down(url, key, timeout=20, headers=None):
        raise B.BillingUnavailable("Could not reach Stripe: timed out")

    def gone(url, key, timeout=20, headers=None):
        exc = B.BillingUnavailable("Stripe refused the request (HTTP 404).")
        exc.http = 404
        raise exc
    event = {"id": "evt_dispute", "type": "charge.dispute.created", "created": now,
             "data": {"object": {"id": "dp_1", "charge": "ch_Paid1", "status": "needs_response"}}}
    saved = (B._get, B.keys, B.apply_event, A.connect, S._seclog)
    from engine import bugscan
    kept, bugscan.record_server = bugscan.record_server, lambda *a, **k: None
    try:
        A.connect = lambda *a, **k: saved[3](path)
        B.keys = lambda: ("sk_test_x", "whsec_x", "price_x")
        S._seclog = lambda kind, outcome, ip=None, **kw: logged.append((kind, outcome))
        B._get = down
        assert deliver(event)[0] == 500 and logged == [("webhook", "failed")], (said, logged)
        assert B.status_for(conn, who["id"], now=now)["entitled"] is True, "nothing was read yet"
        B._get = lambda url, key, timeout=20, headers=None: {"id": "ch_Paid1", "customer": "cus_P1"}
        assert deliver(event) == (200, {"received": True, "applied": True}), said
        assert B.status_for(conn, who["id"], now=now)["entitled"] is False
        assert deliver(event) == (200, {"received": True, "duplicate": True}), "applied once"
        # Stripe's own "no such charge" is an answer: asked for ever would be a loop.
        B._get = gone
        assert deliver(dict(event, id="evt_gone")) == (200, {"received": True, "applied": False}), said
        # A payment whose write failed halfway leaves nothing behind, and is applied the next time.
        sub = {"id": "evt_sub", "type": "customer.subscription.updated", "created": now + 5, "data": {"object": {
            "id": SUB, "customer": "cus_P1", "status": "canceled", "current_period_end": now + 9 * DAY}}}

        def half(c, ev):
            c.execute("UPDATE subscriptions SET status='nonsense'")
            raise RuntimeError("disk I/O error")
        B.apply_event = half
        assert deliver(sub)[0] == 500
        B.apply_event = saved[2]
        assert B.status_for(conn, who["id"], now=now)["status"] == "active"
        assert deliver(sub) == (200, {"received": True, "applied": True}), said
        assert B.status_for(conn, who["id"], now=now)["status"] == "canceled"
    finally:
        B._get, B.keys, B.apply_event, A.connect, S._seclog = saved
        bugscan.record_server = kept


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
