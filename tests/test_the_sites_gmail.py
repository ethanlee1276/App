"""The site sends its password resets from its own Gmail, and publishes it.

Ethan, 2026-10-11: "i have an email for the site. its qellysbook@gmail.com.
also we have to have a forgot a password feture". The reset flow was built
and waiting on a mail relay; Gmail's SMTP server is that relay, with an app
password made on the account.

These check, one rule each: Gmail is recognised, an app password's spaces
come out (and only Gmail's), a bare address gets the site's name in front;
the digests never go out through Gmail and the account page does not offer
them there; reset emails stop at a daily cap that keeps the account well
under Gmail's limits; the test command sends, names an app-password
mistake when the login is refused, and never prints the password; the box
settings script refuses a mistyped mail setting; every page publishes the
one inbox, and the privacy page names Google as the service that carries
the reset email.

No network: every send here is a stand-in.

Run directly: `python3 tests/test_the_sites_gmail.py`
"""
import io
import os
import smtplib
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["QB_ENV_FILE"] = os.path.join(tempfile.mkdtemp(), "no-such-env")
os.environ["QB_ACCOUNTS_DB"] = os.path.join(tempfile.mkdtemp(), "accounts.db")

from engine import mailer as M                                      # noqa: E402

GMAIL = {"QB_SMTP_HOST": "smtp.gmail.com", "QB_SMTP_PORT": "587",
         "QB_SMTP_USER": "qellysbook@gmail.com", "QB_SMTP_PASS": "abcd efgh ijkl mnop",
         "QB_MAIL_FROM": "qellysbook@gmail.com"}
SITE = "qellysbook@gmail.com"


class _env:
    def __init__(self, values):
        self.values = values

    def __enter__(self):
        self.saved = {k: os.environ.get(k)
                      for k in M.REQUIRED + (M.ENV_PORT, M.ENV_RESEND, M.ENV_REPLY_TO)}
        for k in self.saved:
            os.environ.pop(k, None)
        os.environ.update(self.values)

    def __exit__(self, *_):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _read(*parts):
    return open(os.path.join(ROOT, *parts), encoding="utf-8").read()


def test_gmail_is_recognised_and_its_app_password_loses_its_spaces():
    with _env(GMAIL):
        assert M.configured() and M.is_gmail()
        assert M._clean_password(os.environ["QB_SMTP_PASS"]) == "abcdefghijklmnop", \
            "Google shows the sixteen letters in groups of four"
    with _env({**GMAIL, "QB_SMTP_HOST": "smtp.postmarkapp.com"}):
        assert not M.is_gmail()
        assert M._clean_password("pass word") == "pass word", "another provider's space is real"


def test_a_bare_address_is_sent_as_qellys_book():
    with _env(GMAIL):
        assert M.sender() == "Qellys Book <qellysbook@gmail.com>"
        assert M.message("fan@example.com", "s", "t")["From"] == "Qellys Book <qellysbook@gmail.com>"
    with _env({**GMAIL, "QB_MAIL_FROM": "Picks Desk <qellysbook@gmail.com>"}):
        assert M.sender() == "Picks Desk <qellysbook@gmail.com>", "a name already given is kept"


def test_the_digests_never_go_out_through_gmail():
    with _env(GMAIL):
        assert not M.bulk_ok()
        import digest
        out = io.StringIO()
        with redirect_stdout(out):
            assert digest._send("morning") == 2
        assert "one-to-one" in out.getvalue() and "Nothing was sent" in out.getvalue()
    with _env({**GMAIL, "QB_SMTP_HOST": "smtp.postmarkapp.com"}):
        assert M.bulk_ok()
    server = _read("server.py")
    assert 'out["available"] = mailer.bulk_ok()' in server, \
        "the account page offers the digests only where they can be sent"


def test_reset_emails_stop_at_a_daily_cap():
    import server
    from engine import accounts as A
    assert server.RESET_MAIL_PER_DAY < 100, "under Resend's free 100 a day, and Gmail's few hundred"
    sent = []
    real_send, real_cap = M.send, server.RESET_MAIL_PER_DAY
    M.send = lambda to, subject, text, html="": sent.append(to)
    server.RESET_MAIL_PER_DAY = 2
    server._RESET_SENT.clear()
    try:
        c = A.connect()
        for who in ("a@example.com", "b@example.com", "c@example.com"):
            A.create_user(c, who, "correct horse battery", confirmed=True)
        c.close()
        for who in ("a@example.com", "b@example.com", "c@example.com"):
            server._send_reset(who)
    finally:
        M.send, server.RESET_MAIL_PER_DAY = real_send, real_cap
        server._RESET_SENT.clear()
    assert sent == ["a@example.com", "b@example.com"], sent
    src = _read("server.py")
    body = src[src.index("def _send_reset("):src.index("\ndef ", src.index("def _send_reset(") + 1)]
    assert body.index("if not token:") < body.index("_reset_budget_ok("), \
        "an address with no account never spends the allowance"


def test_one_network_cannot_spend_the_days_reset_emails():
    """23 December 2026: thirty throwaway accounts from one network used the whole day's allowance, three links each."""
    import server
    from engine import accounts as A
    sent, said = [], []
    real = M.send, server._seclog
    M.send = lambda to, subject, text, html="": sent.append(to)
    server._seclog = lambda kind, outcome, ip=None, **kw: said.append(outcome)

    def clear():
        server._RESET_SENT.clear(), server._RESET_YOUNG.clear(), server._RESET_NETS.clear(), sent.clear(), said.clear()
        server._RESET_ACCTS.clear()
    try:
        clear()
        c = A.connect()
        for i in range(80):
            c.execute("INSERT INTO users (email, verifier, created_at) VALUES (?,?,?)", (f"n{i}@example.com", "x", time.time()))
        c.execute("INSERT INTO users (email, verifier, created_at) VALUES (?,?,?)",
                  ("member@example.com", "x", time.time() - 30 * 86400))
        c.commit()
        c.close()
        # One address, another account each time: its hour's share and no more. A home's IPv6 is one address.
        for ips in (["203.0.113.9"] * 40, [f"2001:db8:1:2::{i + 1:x}" for i in range(40)]):
            clear()
            for i, ip in enumerate(ips):
                server._send_reset(f"n{i}@example.com", ip)
            assert len(sent) == server.RESET_NET_PER_HOUR == 6 and set(said) == {"sent", "network_cap"}, (len(sent), set(said))
        # Its neighbours behind the same phone carrier still get theirs.
        server._send_reset("member@example.com", "203.0.113.10")
        assert sent[-1] == "member@example.com", said[-1]
        # The hours of a day (as a member's own account: no young accounts' share in the way).
        clear()
        c = A.connect()
        c.execute("DELETE FROM password_resets")
        c.execute("UPDATE users SET created_at = created_at - 90000")
        c.commit()
        c.close()
        for h in range(5):
            server._RESET_NETS.update({k: [t - 3600 for t in v] for k, v in server._RESET_NETS.items()})
            for i in range(6 * h, 6 * h + 6):
                server._send_reset(f"n{i}@example.com", "203.0.113.9")
        assert len(sent) == server.RESET_NET_PER_DAY == 20, len(sent)
        # A stranger asking all hour: two links and no more, so one of the account's three is still the member's.
        clear()
        for _ in range(4):
            server._send_reset("member@example.com", "198.51.100.1")
        assert len(sent) == server.RESET_ACCOUNT_PER_HOUR == 2 < A.RESET_PER_HOUR and said[-1] == "account_cap", (len(sent), said)
        server._send_reset("member@example.com", "198.51.100.2")
        assert len(sent) == 3 and said[-1] == "sent", "the member asks from their own phone the same hour"
        # Asks that brought no mail are not the member's to pay for: three strangers held the hour's links, or the relay
        # was down. And a made-up address leaves nothing behind.
        def hour_on():
            c = A.connect()
            c.execute("UPDATE password_resets SET created_at = created_at - 3700")
            c.commit()
            c.close()
            server._RESET_NETS.clear()
        hour_on(), clear()
        for i in range(3):
            server._send_reset("member@example.com", f"198.51.100.{i + 1}")
        for _ in range(5):
            server._send_reset("member@example.com", "192.0.2.4")
        assert len(sent) == 3, said
        hour_on()
        M.send = lambda *a, **k: 1 / 0
        for _ in range(2):
            server._send_reset("member@example.com", "192.0.2.4")
        assert said[-2:] == ["failed", "failed"], said
        M.send = lambda to, subject, text, html="": sent.append(to)
        server._send_reset("member@example.com", "192.0.2.4")
        assert len(sent) == 4 and said[-1] == "sent", (len(sent), said)
        clear()
        server._send_reset("nobody@example.com", "192.0.2.4")
        assert server._RESET_ACCTS == {}, server._RESET_ACCTS

        # One account: five a day to one caller, and a stranger's five are not the member's own.
        def ask(ip):
            c = A.connect()
            c.execute("DELETE FROM password_resets")
            c.commit()
            c.close()
            server._send_reset("member@example.com", ip)
        clear()
        for _ in range(6):                                   # an hour apart
            server._RESET_ACCTS.update({k: [t - 3600 for t in v] for k, v in server._RESET_ACCTS.items()})
            ask("198.51.100.1")
        assert len(sent) == server.RESET_ACCOUNT_PER_DAY == 5 and said[-1] == "account_cap", (len(sent), said)
        ask("198.51.100.2")
        assert len(sent) == 6 and said[-1] == "sent", "the member asks from their own phone the same day"
        # And one inbox has an end, however many ask: fifteen, then one an hour, so nobody can shut it for the day.
        for i in range(20):
            ask(f"198.51.{i}.9")
        assert len(sent) == server.RESET_INBOX_PER_DAY + 1 == 16 and said[-1] == "account_cap", (len(sent), said)
        hourly = server._RESET_ACCTS["member@example.com hourly"]
        hourly[:] = [t - 3600 for t in hourly]
        ask("198.51.100.2")
        assert len(sent) == 17 and said[-1] == "sent", "the member, an hour on"
        # Eighty networks: the accounts made today have most of the day's, and a member still gets theirs.
        clear()
        c = A.connect()
        c.execute("DELETE FROM password_resets")
        c.execute("UPDATE users SET created_at = created_at + 90000 WHERE email LIKE 'n%'")
        c.commit()
        c.close()
        for i in range(80):
            server._send_reset(f"n{i}@example.com", f"198.51.{i}.7")
        assert len(sent) == server.RESET_YOUNG_PER_DAY == 65 and said.count("new_accounts_cap") == 15, (len(sent), said[-1])
        server._send_reset("member@example.com", "192.0.2.4")
        assert sent[-1] == "member@example.com" and server.RESET_MAIL_PER_DAY - server.RESET_YOUNG_PER_DAY == 25
        # A link that was held is not promised for ever: the card says where to write, to every address alike.
        app = _read("web", "js", "app.js")
        card = app[app.index("  if (_resetSent) {"):]
        assert "mailto:qellysbook@gmail.com" in card[card.index("Check your email"):card.index("${back}")]
        # The page's own request says where it came from.
        src = _read("server.py")
        assert "args=(A.normalize_email(email), self._client_ip())" in src
    finally:
        M.send, server._seclog = real
        clear()


def test_the_test_command_sends_and_explains_a_refused_login():
    real = M.send
    try:
        with _env(GMAIL):
            got = []
            M.send = lambda to, subject, text, html="": got.append((to, subject))
            out = io.StringIO()
            with redirect_stdout(out):
                assert M._cli(["test", "ethan@example.com"]) == 0
            assert got == [("ethan@example.com", "Qellys Book: test email")]
            assert "Qellys Book <qellysbook@gmail.com>" in out.getvalue()

            def refuse(*_a, **_k):
                raise smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")
            M.send = refuse
            out = io.StringIO()
            with redirect_stdout(out):
                assert M._cli(["test", "ethan@example.com"]) == 1
            said = out.getvalue()
            assert "APP PASSWORD" in said and "apppasswords" in said
            assert "abcd" not in said and "mnop" not in said, "the password is never printed"

            def unreachable(*_a, **_k):
                raise TimeoutError("timed out")
            M.send = unreachable
            out = io.StringIO()
            with redirect_stdout(out):
                assert M._cli(["test", "ethan@example.com"]) == 1
            assert "DigitalOcean" in out.getvalue() and "smtp.gmail.com" in out.getvalue(), \
                "a blocked mail port is named as the hosting company's block, not a bad password"
        with _env({}):
            out = io.StringIO()
            with redirect_stdout(out):
                assert M._cli(["test", "ethan@example.com"]) == 1
            assert "QB_SMTP_PASS" in out.getvalue() and "Nothing was sent" in out.getvalue()
    finally:
        M.send = real


def test_the_settings_script_refuses_a_mistyped_mail_setting():
    env_file = os.path.join(tempfile.mkdtemp(), "env")
    run = lambda *a: subprocess.run(["bash", os.path.join(ROOT, "deploy", "setenv.sh"), *a],  # noqa: E731
                                    env={**os.environ, "QB_ENV_FILE": env_file},
                                    capture_output=True, text=True)
    assert run("QB_SMTP_HOST", "https://smtp.gmail.com").returncode != 0
    assert run("QB_SMTP_PORT", "five-eight-seven").returncode != 0
    assert run("QB_SMTP_USER", "qellysbook").returncode != 0
    assert run("QB_MAIL_FROM", "qellysbook").returncode != 0
    assert run("QB_RESEND_KEY", "sk_live_nope").returncode != 0, "a Resend key starts with re_"
    assert run("QB_MAIL_REPLY_TO", "gmail").returncode != 0
    for k, v in (("QB_SMTP_HOST", "smtp.gmail.com"), ("QB_SMTP_PORT", "587"),
                 ("QB_SMTP_USER", SITE), ("QB_MAIL_FROM", SITE)):
        assert run(k, v).returncode == 0, k
    assert open(env_file).read().count("=") == 4


RESEND = {"QB_RESEND_KEY": "re_test_key_123", "QB_MAIL_FROM": "noreply@qellysbook.com",
          "QB_MAIL_REPLY_TO": "qellysbook@gmail.com"}


class _Resp:
    def __init__(self):
        self.read = lambda: b'{"id":"abc"}'

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def test_resend_takes_over_when_its_key_is_set():
    """The box could not reach smtp.gmail.com: DigitalOcean blocks the mail
    ports. Resend's API is HTTPS on port 443, which nothing blocks."""
    with _env({**GMAIL, **RESEND}):
        assert M.transport() == "resend" and M.configured()
        assert not M.is_gmail(), "the Gmail settings are ignored while Resend sends"
        assert not M.bulk_ok(), "Resend's free plan is 100 a day: never a mailing list"
    with _env({"QB_RESEND_KEY": "re_x"}):
        assert M.missing() == ["QB_MAIL_FROM"], "only the from address is still needed"
    with _env(GMAIL):
        assert M.transport() == "smtp"


def test_the_resend_request_carries_the_whole_message_and_never_logs_the_key():
    import json
    seen = []

    def opener(req, timeout=30):
        seen.append((req.full_url, req.get_method(), dict(req.header_items()),
                     json.loads(req.data), timeout))
        return _Resp()

    with _env(RESEND):
        M._send_resend("fan@example.com", "Reset", "the text", "<p>the html</p>", opener=opener)
    url, method, headers, body, timeout = seen[0]
    assert url == "https://api.resend.com/emails" and method == "POST" and timeout == 30
    assert headers["Authorization"] == "Bearer re_test_key_123"
    assert headers["User-agent"].startswith("qellysbook"), "not the bare Python agent"
    assert body == {"from": "Qellys Book <noreply@qellysbook.com>", "to": ["fan@example.com"],
                    "subject": "Reset", "text": "the text", "html": "<p>the html</p>",
                    "reply_to": "qellysbook@gmail.com"}, body


def test_a_resend_refusal_says_what_and_never_the_key():
    import urllib.error

    def refuse(req, timeout=30):
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {},
                                     io.BytesIO(b'{"name":"validation_error",'
                                                b'"message":"The qellysbook.com domain is not verified."}'))
    with _env(RESEND):
        try:
            M._send_resend("fan@example.com", "s", "t", opener=refuse)
            raise AssertionError("no error raised")
        except M.ResendError as exc:
            assert exc.status == 403 and exc.name == "validation_error"
            assert "re_test_key_123" not in str(exc)
        real = M._send_resend
        try:
            def unverified(*_a, **_k):
                return real(*_a, opener=refuse, **_k)
            M._send_resend = unverified
            out = io.StringIO()
            with redirect_stdout(out):
                assert M._cli(["test", "ethan@example.com"]) == 1
            assert "Verified" in out.getvalue() and "noreply@qellysbook.com" in out.getvalue()
        finally:
            M._send_resend = real


def test_replies_go_to_the_sites_inbox():
    with _env({**GMAIL, "QB_MAIL_REPLY_TO": "qellysbook@gmail.com"}):
        assert M.message("fan@example.com", "s", "t")["Reply-To"] == "qellysbook@gmail.com"
    with _env(GMAIL):
        assert M.message("fan@example.com", "s", "t")["Reply-To"] is None


def test_every_page_publishes_the_one_inbox():
    import server
    assert server.SUPPORT_EMAIL == SITE
    for rel in (("web", "js", "app.js"), ("web", "privacy.html"), ("web", "terms.html")):
        text = _read(*rel)
        assert f"mailto:{SITE}" in text, rel
        assert "support@qellysbook.com" not in text and "privacy@qellysbook.com" not in text, rel


def test_the_privacy_page_names_who_carries_the_reset_email():
    privacy = _read("web", "privacy.html")
    i = privacy.index("<b>Resend</b>")
    assert "Forgot password" in privacy[i:i + 400]
    j = privacy.index("<b>Google LLC</b>")
    assert "Forgot password" in privacy[j:j + 400] and "Gmail" in privacy[j:j + 400]


if __name__ == "__main__":
    fails = ran = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except Exception as exc:                          # noqa: BLE001
                import traceback
                traceback.print_exc()
                fails += 1
                print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
