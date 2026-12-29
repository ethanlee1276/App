#!/usr/bin/env python3
"""The owner's desk "Sign-ins and security" card says what each refusal was, and whether it needs the owner
(28 December 2026).

The owner, of a screenshot of it: "Also fix these issues". It gave counts and no more: 25 slowed by the rate limit, 14
Stripe messages failing their signature, 11 owner doors refused, 7 phone codes refused. Nearly all of those are the site
turning away a typing mistake or a stranger, and one kind can mean payments are not arriving. And two of the counts were
the site's own doing: a right phone code refused the second time it was sent, and a browser holding an old owner key
refused at every visit.

  * each refusal says what it was and, where the log knows, how many of each: never the network or the account;
  * Stripe's own messages are told apart from a stranger's by the address Stripe publishes, and only those alert;
  * an ordinary week needs nothing, and the card says so; a real problem is named at its top;
  * a right phone code stays right until it leads to an account, with a handful of wrong guesses at most;
  * Twilio not answering is counted apart from a wrong code, and never with the number;
  * a browser forgets an owner key the server no longer takes.

Run: python3 tests/test_the_security_card_says_what_each_was.py
"""
import datetime as dt
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from engine import owneralerts as OA                                                     # noqa: E402
from engine import ownerdesk as OD                                                       # noqa: E402
from engine import seclog as SL                                                          # noqa: E402
from engine import siteowners as SO                                                      # noqa: E402
from engine import smsverify as SV                                                       # noqa: E402

NOW = 1_798_430_000.0
STRIPE = "54.187.174.0/24"
STRANGER = "203.0.113.0/24"


def _line(ago_h, kind, outcome, net=STRANGER, who=None, **extra):
    j = {"ts": dt.datetime.fromtimestamp(NOW - ago_h * 3600, dt.timezone.utc).isoformat(timespec="seconds"),
         "kind": kind, "outcome": outcome, "net": net, **extra}
    if who:
        j["who"] = who
    return j


def _card(lines, taken=None, last_h=2.0):
    """The desk's reading of these log lines, beside this many Stripe messages taken this week."""
    conn = None
    if taken is not None:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE billing_events (event_id TEXT PRIMARY KEY, seen_at REAL)")
        conn.executemany("INSERT INTO billing_events VALUES (?,?)",
                         [(f"evt_{i}", NOW - (last_h + i) * 3600) for i in range(taken)])
        was, SO.own_tags = SO.own_tags, lambda c: set()
    with tempfile.TemporaryDirectory() as d:
        log = Path(d) / "security.jsonl"
        log.write_text("\n".join(json.dumps(j) for j in lines) + "\n")
        try:
            return OD.security(NOW, path=log, conn=conn)
        finally:
            if conn is not None:
                SO.own_tags = was


def _row(card, kind, outcome):
    return next(x for x in card["lines"] if (x["kind"], x["outcome"]) == (kind, outcome))


def _the_screenshot():
    """The week the owner sent: 24 hours and seven days, as the log would have held it."""
    def some(day, week, kind, outcome, **extra):
        return [_line(3 + i * .5, kind, outcome, **extra) for i in range(day)] + \
               [_line(40 + i * 5, kind, outcome, **extra) for i in range(week - day)]
    return (some(1, 2, "login", "ok") + some(2, 14, "phone_verify", "ok") + some(1, 7, "phone_verify", "fail", status=400)
            + some(1, 8, "signup", "ok") + some(0, 3, "signup", "fail", status=400) + some(5, 25, "rate_limit", "blocked", bucket="read")
            + some(0, 11, "owner_token", "refused", path="/api/zeno/tickets") + some(2, 14, "webhook", "bad_signature", provider="stripe")
            + some(1, 4, "redeem", "refused", reason="That code is not valid."))


def test_each_refusal_says_what_it_was_and_never_whose():
    lines = ([_line(1, "rate_limit", "blocked", bucket=b) for b in ("read", "read", "read", "auth", "report_live", "eventclick")]
             + [_line(1, "owner_token", "refused", path="/api/zeno/tickets")] * 2 + [_line(1, "owner_token", "refused", path="/api/odd/")]
             + [_line(1, "redeem", "refused", who="aa11", reason=r) for r in
                ("That code is not valid.", "That code is not valid.", "You have already used that code.", "Too many tries. Wait an hour.")]
             + [_line(1, "signup", "fail", who="aa11", status=s) for s in (400, 409, 409)]
             + [_line(1, "login", "fail", who="aa11", status=s) for s in (403, 429)]
             + [_line(1, "phone_verify", "fail", status=400)])
    card = _card(lines)
    why = {(x["kind"], x["outcome"]): {w["w"]: w["n"] for w in x.get("why") or []} for x in card["lines"]}
    assert why[("rate_limit", "blocked")] == {"opening pages very fast": 3, "tries at signing in or up": 1, "game pages": 1,
                                              "the site’s own visit counts": 1}, why
    assert why[("owner_token", "refused")] == {"Zeno’s page, from a browser holding an old owner key": 2, "/api/odd": 1}, why
    assert why[("redeem", "refused")] == {"not one of our codes": 2, "used before": 1, "too many tries": 1}, why
    assert why[("signup", "fail")] == {"an email that already has an account": 2, "the email, the password or the 21-or-older box": 1}, why
    assert why[("login", "fail")] == {"wrong email or password": 1, "locked after eight tries": 1}, why
    for x in card["lines"]:
        assert x.get("note"), f"{x['k']} says nothing of itself"
    said = json.dumps(card)
    assert "203.0.113" not in said and "aa11" not in said, "counts, never the network or the account"


def test_every_kind_of_refusal_the_server_logs_has_its_words():
    src = (ROOT / "server.py").read_text(encoding="utf-8")
    buckets = set(re.findall(r'_rate_limited\(\s*\w+,\s*(?:bucket=)?"(\w+)"\)', src)) | {"read", "build", "share"}
    assert len(buckets) > 12, buckets
    for b in sorted(buckets):
        got = OD._sec_why({"kind": "rate_limit", "outcome": "blocked", "bucket": b})
        assert got and got != b.replace("_", " "), f"the {b} counter has no words of its own"
    refusals = {(k, o) for k, o, _w in OD.SEC_LINES if o in ("fail", "refused", "blocked", "wrong_password", "unavailable")}
    assert refusals and not [r for r in refusals if r not in OD.SEC_NOTES], [r for r in refusals if r not in OD.SEC_NOTES]


def test_stripes_own_messages_are_told_from_a_strangers():
    strangers = [_line(i, "webhook", "bad_signature") for i in range(6)]
    card = _card(strangers, taken=9)
    assert card["stripe_bad_day"] == 0 and card["needs"] == [] and card["stripe"]["bad_week"] == 6, card["stripe"]
    assert "strangers" in _row(card, "webhook", "bad_signature")["note"] and "Nothing to do" in card["stripe"]["say"]
    assert "webhook" not in [p["key"] for p in OA.problems({"security": card}, now=NOW)], "a stranger's posts alert nobody"

    second = _card(strangers + [_line(i, "webhook", "bad_signature", net=STRIPE) for i in range(4)], taken=9)
    assert (second["stripe_bad_day"], second["stripe"]["theirs_week"], second["stripe"]["ok_week"]) == (4, 4, 9), second["stripe"]
    assert second["needs"] == ["Stripe’s messages"] and "second webhook" in second["stripe"]["say"], second["stripe"]
    alert = [p for p in OA.problems({"security": second}, now=NOW) if p["key"] == "webhook"]
    assert len(alert) == 1 and alert[0]["body"] == second["stripe"]["say"], "the alert says what the desk says"

    wrong = _card([_line(i, "webhook", "bad_signature", net=STRIPE) for i in range(4)], taken=0)
    assert "none was taken this week" in wrong["stripe"]["say"] and "STRIPE_WEBHOOK_SECRET" in wrong["stripe"]["say"], wrong["stripe"]
    # No address kept with the line: it cannot be ruled out, so it counts as Stripe's.
    assert _card([_line(1, "webhook", "bad_signature", net=None)] * 3)["stripe_bad_day"] == 3
    # The networks are kept as the log keeps an address (seclog.mask_ip), or none would ever match.
    assert all(SL.mask_ip(n.replace(".0/24", ".77")) == n for n in OD.STRIPE_NETS) and STRIPE in OD.STRIPE_NETS


def test_an_ordinary_week_needs_nothing_and_a_real_one_says_what():
    card = _card(_the_screenshot(), taken=12)
    got = {(x["kind"], x["outcome"]): (x["day"], x["week"]) for x in card["lines"]}
    assert got[("rate_limit", "blocked")] == (5, 25) and got[("webhook", "bad_signature")] == (2, 14) and got[("phone_verify", "fail")] == (1, 7), got
    assert card["needs"] == [], card["needs"]
    bad = _card([_line(.2, "login", "fail", status=403)] * OD.SPRAY_HOUR + [_line(1, "password_reset_mail", "failed")]
                + [_line(2, "phone_check", "unavailable", net=None, status=500)] + [_line(2, "webhook", "failed", net=None)])
    assert bad["needs"] == ["the failed sign-ins this hour", "the reset emails that failed", "the text service",
                            "the Stripe messages not applied"], bad["needs"]


class _Phone:
    """The server's own phone sign-in with Twilio stood in for: it approves a number's code once, then has none (404)."""

    def __init__(self, right="424242"):
        self.right, self.asked, self.spent = right, [], False
        self.keep = {k: os.environ.get(k) for k in (SV.ENV_SID, SV.ENV_TOKEN, SV.ENV_SERVICE, "QB_SECLOG")}
        self.real = SV._request
        self.dir = tempfile.mkdtemp()

    def __enter__(self):
        os.environ.update({SV.ENV_SID: "AC_test", SV.ENV_TOKEN: "tok_test", SV.ENV_SERVICE: "VA_test",
                           "QB_SECLOG": str(Path(self.dir) / "security.jsonl")})
        SV._approved.clear()
        SV._request = self._answer
        return self

    def _answer(self, path, form, env=None, opener=None):
        self.asked.append(form.get("Code"))
        if self.spent or form.get("Code") != self.right:
            if self.spent:
                err = SV.SmsUnavailable("Twilio refused the request (HTTP 404).")
                err.status = 404
                raise err
            return {"status": "pending"}
        self.spent = True
        return {"status": "approved"}

    def log(self):
        p = Path(self.dir) / "security.jsonl"
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def __exit__(self, *a):
        SV._request = self.real
        SV._approved.clear()
        for k, v in self.keep.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        shutil.rmtree(self.dir, ignore_errors=True)


def test_a_right_phone_code_is_not_refused_the_second_time():
    from engine import accounts as A
    from engine import socialfeed as SF
    with _Phone() as ph, tempfile.TemporaryDirectory() as d:
        conn = A.connect(Path(d) / "a.db")
        first = A.create_phone_user(conn, "+14155550001", confirmed=True)[1]
        SF.profile_set(conn, first["id"], "taken_name", "")
        h, out = __import__("test_an_account_by_phone")._handler(True)
        os.environ.update({SV.ENV_SID: "AC_test", "QB_SECLOG": str(Path(ph.dir) / "security.jsonl")})
        ask = lambda **more: h._phone_auth(A, conn, "phone-verify", {"phone": "4155552671", "code": "424242", **more})  # noqa: E731
        ask()
        assert out["code"] == 404, "signing in where there is no account yet"
        ask(confirmed=True, handle="taken_name")
        assert out["code"] == 409 and out["body"]["field"] == "handle", out
        ask(confirmed=True, handle="free_name")
        assert out["code"] == 200 and out["body"]["signed_in"], f"the same right code, one press later: {out}"
        assert [x["outcome"] for x in ph.log() if x["kind"] == "phone_verify"] == ["ok"], ph.log()
        ask()
        assert out["code"] == 400, "and once it has made an account it is spent"


def test_the_kept_code_is_only_for_its_number_a_while_and_a_few_guesses():
    a, b = "+14155552671", "+14155552672"
    with _Phone() as ph:
        assert SV.check(a, "424242", now=1000.0) and SV.check(a, "42-42-42", now=1000.0 + SV.KEEP_S - 1)
        assert ph.asked == ["424242"], "asked of Twilio once"
        assert not SV.check(b, "424242", now=1001.0), "another number's"
        assert not SV.check(a, "424242", now=1000.0 + SV.KEEP_S), "past its time"
    with _Phone():
        assert SV.check(a, "424242", now=1.0)
        for i in range(SV.KEEP_TRIES - 1):
            assert not SV.check(a, f"{100000 + i}", now=2.0)
        assert SV.check(a, "424242", now=2.0), "a mistype or two leaves it"
        assert not SV.check(a, "999999", now=2.0)
        assert not SV.check(a, "424242", now=2.0), "past a handful of wrong ones it is spent"
        assert not any("424242" in json.dumps(v) for v in SV._approved.values()), "never held as typed"


def test_twilio_not_answering_is_counted_apart_and_without_the_number():
    with _Phone() as ph:
        ph.spent = True
        assert not SV.check("+14155552671", "424242")
        assert ph.log() == [], "a code that ran out is the ordinary refusal, counted by the server"
        for status in (0, 500, 401):
            def down(*a, status=status, **k):
                err = SV.SmsUnavailable("Could not reach Twilio.")
                err.status = status
                raise err
            SV._request = down
            assert not SV.check("+14155552671", "424242")
        got = ph.log()
    assert [(x["kind"], x["outcome"], x["status"]) for x in got] == [("phone_check", "unavailable", s) for s in (0, 500, 401)], got
    assert "5552671" not in json.dumps(got) and "424242" not in json.dumps(got)


def _node(js):
    node = shutil.which("node")
    if not node:
        return None
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as fh:
        fh.write(js)
    try:
        r = subprocess.run([node, fh.name], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(fh.name)
    assert r.returncode == 0, r.stderr[-900:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def _decls(name, *wanted):
    """Whole declarations out of one of the page's files."""
    from _app import _statement_end
    src = (ROOT / "web" / "js" / name).read_text(encoding="utf-8")
    out = []
    for w in wanted:
        i = re.search(rf"^(?:async )?(?:function|const|let) {re.escape(w)}\b", src, re.M).start()
        out.append(src[i:_statement_end(src, i)])
    return "\n".join(out)


def test_the_card_draws_it():
    fns = _decls("owner.js", "odN", "odRow", "odCard", "odErr", "odAgo", "odSecurityHTML")
    quiet = _card(_the_screenshot(), taken=12)
    loud = _card([_line(i, "webhook", "bad_signature", net=STRIPE) for i in range(4)], taken=0)
    out = _node("const escapeHtml=(s)=>String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;');\n" + fns
                + f"\nconst a={json.dumps(quiet)}, b={json.dumps(loud)};"
                  "\nconsole.log(JSON.stringify({quiet:odSecurityHTML(a), loud:odSecurityHTML(b), none:odSecurityHTML({lines:[]})}));")
    if out is None:
        print("  (no node: the page's part is not checked)")
        return
    assert "Nothing here needs you" in out["quiet"] and "Needs you:" not in out["quiet"]
    assert out["quiet"].count('class="od-sec-why"') == 6, out["quiet"].count('class="od-sec-why"')
    assert "This week: opening pages very fast (25)" in out["quiet"] and "Stripe messages taken, 7 days" in out["quiet"]
    assert "Needs you:</b> Stripe’s messages." in out["loud"] and "STRIPE_WEBHOOK_SECRET" in out["loud"]
    assert "od-sec-say" not in out["none"] and "Nothing in the security log this week." in out["none"]
    css = (ROOT / "web" / "css" / "owner.css").read_text(encoding="utf-8")
    assert all(c in css for c in (".od-sec-why", ".od-sec-say", ".od-sec-say.good", ".od-sec-say.warn"))
    # The desk's tables keep a name on one line; here the words must wrap, or a phone pushes both counts off its side.
    assert '.od-sec th[scope="row"] { white-space: normal; }' in css and 'class="od-tbl od-sec"' in out["quiet"]


def test_a_browser_forgets_an_owner_key_the_server_no_longer_takes():
    out = _node("let _zenoTix=null,_zenoTixAt=0;\n" + _decls("app.js", "zenoTickets") + """
const run=async(status,text)=>{ const gone=[]; let kept=true;
  global.localStorage={removeItem:(k)=>{gone.push(k); kept=false;}};
  global.zenoOwnerToken=()=>"old";
  global.fetch=async()=>({ok:status===200,status,text:async()=>text,json:async()=>JSON.parse(text)});
  global.paidFetch=async()=>({ok:true,json:async()=>({open:[],recent:[1]})});
  const t=await zenoTickets(true); return {gone,owner:t.owner}; };
(async()=>console.log(JSON.stringify({old:await run(403,'{"error":"not the owner"}'), other:await run(403,'{"error":"subscription"}'),
  down:await run(502,"bad gateway"), good:await run(200,'{"open":[],"recent":[]}')})))();
""")
    if out is None:
        return
    assert out["old"] == {"gone": ["qb.zenoOwner"], "owner": False}, out
    assert out["other"]["gone"] == out["down"]["gone"] == out["good"]["gone"] == [], out
    assert out["good"]["owner"] is True


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ok  {name}")
    print(f"\n{len(tests)} tests passed.")
