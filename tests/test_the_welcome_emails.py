"""A new account's three welcome emails (engine/welcome): off until the owner
sets them up, each once and in its window, never past the day's allowance,
none to a member after the first, and one link stops them all."""
import datetime as dt
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import accounts as A, billing as BI, digest as DG, lifecycle as LC, smsverify as SV, welcome as W  # noqa: E402

NOON = dt.datetime(2027, 1, 12, 12, tzinfo=LC.ET).timestamp()
DAY = 86400
SITE = "https://site.test"


class Site:
    """An accounts database, a public Record, and the switches set."""
    def __init__(self, on=True):
        self.on = on

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.web = Path(self.tmp.name)
        (self.web / "data").mkdir()
        days = [{"date": f"2027-01-{d:02d}", "w": 4, "l": 6, "n": 10, "day_u": -2.5} for d in range(1, 20)]
        (self.web / "data" / "record.json").write_text(json.dumps({"pooled": {"curve": days}}))
        self.conn = A.connect(self.web / "a.db")
        BI.init(self.conn)
        self.box = []
        os.environ["QB_UNSUB_KEY"] = "k" * 32
        if self.on:
            os.environ[W.ENV], os.environ[W.ENV_POSTAL] = "1", "PO Box 1, Town"
        return self

    def __exit__(self, *exc):
        for k in (W.ENV, W.ENV_POSTAL, "QB_UNSUB_KEY"):
            os.environ.pop(k, None)
        DG._UNSUB_KEY.clear()
        self.conn.close()
        self.tmp.cleanup()

    def join(self, email, at=NOON):
        uid = int(A.create_user(self.conn, email, "a long pass phrase 9", confirmed=True)[1]["id"])
        self.conn.execute("UPDATE users SET created_at = ? WHERE id = ?", (at, uid))
        self.conn.commit()
        return uid

    def go(self, now, send=None):
        return W.run(self.conn, now=now, send=send or (lambda *a: self.box.append(a)), site=SITE, web=self.web,
                     log=lambda *_: None)


def test_nothing_goes_until_the_switch_and_the_postal_address_are_both_set():
    with Site(on=False) as s:
        s.join("a@example.com")
        assert s.go(NOON) == 0
        os.environ[W.ENV] = "1"
        assert s.go(NOON) == 0, "no postal address: not lawful to send"
        os.environ[W.ENV_POSTAL] = "PO Box 1, Town"
        assert s.go(NOON) == 1


def test_three_emails_each_once_on_its_day():
    with Site() as s:
        s.join("a@example.com")
        went = [h for h in range(0, 24 * 15) if s.go(NOON + h * 3600)]
        assert went == [0, 48, 120], went
        one, two, three = s.box
        assert "4–6" in two[1] and "−2.5u" in two[2], "a losing day is told as one"
        assert "$25" in three[2] and "unless you cancel" in three[2]
        for m in s.box:
            assert "PO Box 1, Town" in m[2] and "PO Box 1, Town" in m[3]
            assert "1-800-GAMBLER" in m[2] and "Stop these emails: " + SITE + "/unsubscribe/welcome-" in m[2]


def test_a_late_night_account_hears_at_once_and_the_rest_wait_for_the_day():
    with Site() as s:
        three_am = NOON - 9 * 3600
        s.join("a@example.com", three_am)
        assert s.go(three_am) == 1
        assert s.go(three_am + 2 * DAY) == 0 and s.go(NOON + 2 * DAY) == 1


def test_who_is_left_alone():
    with Site() as s:
        s.join("old@example.com", NOON - 3 * DAY)
        phone = s.join("p@example.com")
        s.conn.execute("UPDATE users SET email = ? WHERE id = ?", (SV.placeholder_email("+15555550123"), phone))
        s.conn.commit()
        assert s.go(NOON) == 0, "joined before it was switched on, or has no address"
        member, limited = s.join("m@example.com"), s.join("l@example.com")
        assert s.go(NOON) == 2
        s.conn.execute("INSERT INTO subscriptions (user_id, status, updated_at) VALUES (?, 'trialing', ?)", (member, NOON))
        s.conn.commit()
        from engine import limits as keep
        real, keep.reached = keep.reached, lambda conn, now=None, among=None: {limited}
        try:
            assert s.go(NOON + 2 * DAY) == 0, "a member, and one at the week's limit"
        finally:
            keep.reached = real
        assert s.go(NOON + 2 * DAY) == 1, "only the free account once its week is clear"


def test_the_link_stops_these_and_nothing_else():
    with Site() as s:
        a, b = s.join("a@example.com"), s.join("b@example.com")
        DG.optin_set(s.conn, a, True, True)
        s.go(NOON)
        tok = re.search(r"/unsubscribe/(\S+)", s.box[0][2]).group(1)
        assert not DG.unsubscribe(s.conn, tok.replace(f"-{a}.", f"-{b}.")), "a link works for its own account only"
        assert DG.unsubscribe(s.conn, tok), "the site's own unsubscribe page takes it"
        assert DG.optin_get(s.conn, a)["morning"], "the digests are another list"
        assert s.go(NOON + 2 * DAY) == 1 and s.box[-1][0] == "b@example.com"


def test_the_day_has_an_allowance_and_a_bad_address_is_dropped():
    with Site() as s:
        for i in range(W.DAY_MAX + 5):
            s.join(f"u{i}@example.com")
        assert s.go(NOON) == W.DAY_MAX and s.go(NOON + 600) == 0, "resets keep their room"
    with Site() as s:
        s.join("bad@example.com")
        tried = []

        def refuse(*a):
            tried.append(a)
            raise RuntimeError("refused")
        for i in range(8):
            assert s.go(NOON + i * 900, refuse) == 0
        assert len(tried) == W.TRIES


def test_the_membership_pass_runs_it_and_the_account_takes_its_rows_with_it():
    with Site() as s:
        uid = s.join("a@example.com")
        from engine import mailer
        real = mailer.configured, mailer.send
        mailer.configured, mailer.send = (lambda: True), (lambda *a: s.box.append(a))
        try:
            LC.run(s.conn, now=NOON, web=s.web, log=lambda *_: None)
        finally:
            mailer.configured, mailer.send = real
        assert len(s.box) == 1
        s.conn.execute("DELETE FROM users WHERE id = ?", (uid,))
        assert s.conn.execute("SELECT COUNT(*) FROM welcome_emails").fetchone()[0] == 0


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
