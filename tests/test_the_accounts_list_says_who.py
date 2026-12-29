"""The desk's list of every account says who each one is, where its membership stands, and finds anybody as you type.

The owner, 28 December 2026: "in the account list that lists each account, it just says account number 16, 15, 14. I want
it to show the username or the email or whatever, so I can figure out exactly which account that is, because it's hard to
have to click on every account". engine/owneraccounts listed(), engine/seendays, web/js/owner.js. These hold:

  * a row carries the username, the email (or phone number), the display name and the badge, the plan and when it ends,
    whether it is leaving, free access and its date, whether a phone takes its alerts, and on how many days it was here;
  * the days come from what the site keeps already: joining, signing in, checking in, chatting, the day's question; and
    "here today" is the same people in the list, in the numbers and in "Who was here", by the site's own day;
  * the names wait for the Privacy Policy: while it promises the list is by number alone, a row holds nothing of who it is;
  * the owner's own accounts are marked, and the page shows them under "Yours" and in no other filter or count;
  * the page: who it is first with the number small beside it, words from an account escaped, the filters, the search by
    name, email, number and phone, the orders, and "New" on accounts made since the owner's last look;
  * an open account has the one before and the one after a tap away, in the list as it stands, and a button pressed once on
    one account never acts on the next;
  * while the names wait, the page says so and shows numbers.

Run directly: `python3 tests/test_the_accounts_list_says_who.py`
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_TMP = Path(tempfile.mkdtemp())

from engine import accounts as A                                  # noqa: E402
from engine import billing as B                                   # noqa: E402
from engine import ownerdesk as OD                                # noqa: E402
from engine import owneraccounts as OA                            # noqa: E402
from engine import pushalerts as PA                                # noqa: E402
from engine import siteowners as SO                               # noqa: E402
from engine import socialfeed as SF                               # noqa: E402

A.DB_PATH = _TMP / "accounts.db"
OD.PREFS_PATH = _TMP / "owner_desk.json"
READ = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")   # noqa: E731
PASS = "correct horse battery"
NOW = OD.midnight(time.time()) + 15 * 3600                       # 3pm on the site's day
DAY = 86400
OLD_WORDS = "<p>The same page lists every account by its\n   number alone, newest first.</p>"
NEW_WORDS = "<p>The same page lists every account by who it is, newest first.</p>"


def _policy(words):
    p = Path(tempfile.mkdtemp(dir=_TMP)) / "privacy.html"
    p.write_text(words, encoding="utf-8")
    OA.POLICY = p


def _db():
    conn = A.connect(str(Path(tempfile.mkdtemp(dir=_TMP)) / "a.db"))
    B.init(conn)
    OA.init(conn)
    SO.init(conn)
    SF.ensure_tables(conn)
    return conn


def _user(conn, email, made=NOW - 3600, seen=NOW - 60, handle=None, name=""):
    uid = int(A.create_user(conn, email, PASS, confirmed=True)[1]["id"])
    conn.execute("UPDATE users SET created_at = ?, last_seen = ? WHERE id = ?", (made, seen, uid))
    conn.commit()
    if handle:
        assert SF.profile_set(conn, uid, handle, "")[0] == 200
        conn.execute("UPDATE feed_profiles SET display_name = ? WHERE user_id = ?", (name, uid))
        conn.commit()
    return uid


def _sub(conn, uid, status="active", started=NOW - 1800, end=NOW + 5 * DAY, leaving=0):
    conn.execute("INSERT INTO subscriptions (user_id, customer_id, subscription_id, status, period_end, updated_at, plan, "
                 "cancel_at_end, started_at) VALUES (?,?,?,?,?,?,'monthly',?,?)",
                 (uid, f"cus_{uid}", f"sub_{uid}", status, end, NOW, leaving, started))
    conn.commit()


def test_a_row_says_who_it_is_and_where_it_stands():
    _policy(NEW_WORDS)
    conn = _db()
    fan = _user(conn, "fan@example.com", made=NOW - 40 * DAY, handle="courtside", name="Court Side")
    assert SF.set_verified(conn, "courtside", True)[0] == 200
    _sub(conn, fan, end=NOW + 9 * DAY, leaving=1)
    trial = _user(conn, "trial@example.com", made=NOW - 3 * DAY, seen=None)
    _sub(conn, trial, "trialing", end=NOW + 2 * DAY)
    gift = _user(conn, "gift@example.com", made=NOW - 2 * DAY)
    assert OA.act(conn, gift, "grant", {"days": 30}, now=NOW)[0] == 200
    code, out = A.create_phone_user(conn, "+15555550123", confirmed=True)
    assert code == 200, out
    phone = int(out["id"])
    conn.execute("UPDATE users SET created_at = ? WHERE id = ?", (NOW - DAY, phone))
    PA.ensure_tables(conn)
    conn.execute("INSERT INTO push_subs (endpoint, user_id, created) VALUES ('https://push.example/1',?,'2026-12-01')", (phone,))
    conn.commit()
    rows = OA.listed(conn, now=NOW)
    assert [r["id"] for r in rows] == [phone, gift, trial, fan], "newest first"
    by = {r["id"]: r for r in rows}
    want = {"id", "who", "phone", "handle", "name", "color", "verified", "own", "joined", "seen", "days", "suspended", "status",
            "entitled", "plan", "ends", "cancelling", "charges", "free", "given", "comped", "alerts"}
    assert all(set(r) == want for r in rows), set(rows[0]) ^ want
    r = by[fan]
    assert (r["who"], r["handle"], r["name"], r["verified"]) == ("fan@example.com", "courtside", "Court Side", True), r
    assert r["status"] == "active" and r["entitled"] and r["plan"] and r["ends"] == NOW + 9 * DAY and r["cancelling"], r
    assert not r["alerts"] and not r["phone"] and r["free"] is None and not r["given"] and not r["own"], r
    r = by[trial]
    assert (r["who"], r["handle"]) == ("trial@example.com", "") and r["status"] == "trialing" and r["ends"] == NOW + 2 * DAY, r
    assert r["charges"] is True and r["seen"] is None, r
    r = by[gift]
    assert r["given"] and abs(r["free"] - (NOW + 30 * DAY)) < 2 * DAY and r["status"] == "none" and not r["entitled"], r
    r = by[phone]
    assert r["phone"] and "555" in r["who"] and "phone.invalid" not in r["who"] and r["alerts"], r
    # The search's answer is the same row, so what it finds reads like the rest.
    assert set(OA.find(conn, "courtside")[0]) == want
    assert OA.listed(conn, limit=2, now=NOW) == rows[:2], "as many as it is asked, newest first"
    desk = OD.accounts(conn, NOW)
    assert desk["names"] is True and [x["who"] for x in desk["list"]] == [x["who"] for x in rows]


def test_the_names_wait_for_the_policy():
    conn = _db()
    _user(conn, "fan@example.com", handle="courtside", name="Court Side")
    _policy(OLD_WORDS)
    assert OA.names_ready() is False, "the promise stands, however its lines are broken"
    desk = OD.accounts(conn, NOW)
    assert desk["names"] is False and len(desk["list"]) == 1
    assert set(desk["list"][0]) == {"id", "joined", "seen", "suspended", "status", "entitled", "own"}, desk["list"][0]
    said = json.dumps(desk)
    assert not [w for w in ("fan@", "example.com", "courtside", "Court Side") if w in said], said
    OA.POLICY = _TMP / "no-such-page.html"
    assert OA.names_ready() is False and "fan@" not in json.dumps(OD.accounts(conn, NOW)), "no policy to read: keep to the promise"
    _policy(NEW_WORDS)
    desk = OD.accounts(conn, NOW)
    assert desk["names"] is True and desk["list"][0]["who"] == "fan@example.com"
    # The live page and the live list say the same, whichever words are up.
    OA.POLICY = ROOT / "web" / "privacy.html"
    priv = " ".join(READ("web", "privacy.html").split())
    assert OA.names_ready() == ("by its number alone" not in priv)
    assert OA.names_ready() == ("lists every account by who it is" in priv), "names show only under words that say so"


def test_the_sites_own_policy_says_the_list_is_by_name():
    """The owner approved the words on 29 December 2026: the page the site serves says who the list shows, so it shows them."""
    OA.POLICY = ROOT / "web" / "privacy.html"
    assert OA.names_ready() is True, "the desk would go back to account numbers"
    priv = " ".join(READ("web", "privacy.html").split())
    said = priv[priv.index("lists every account by who it is"):][:900]
    for part in ("username, display name, email or phone number and account number", "when it joined", "when it was last here",
                 "on how many days", "membership", "free access", "verified badge", "suspended", "alerts", "spreadsheet"):
        assert part in said, f"a row shows it and the page does not say so: {part}"


def test_the_days_here_come_from_what_is_kept_already():
    from engine import karma as K
    from engine import seendays as SD
    conn = _db()
    fan = _user(conn, "fan@example.com", made=NOW - 30 * DAY, seen=NOW - 60)
    once = _user(conn, "once@example.com", made=NOW - 9 * DAY, seen=NOW - 9 * DAY)
    K.ensure_tables(conn)
    for back, kind in ((20, "day"), (20, "chat_day"), (11, "daily_q"), (10, "react_day"), (5, "mp_win")):
        d = SD.day_of(NOW - back * DAY)
        conn.execute("INSERT INTO karma_events (user_id, kind, ref, pts, at, day) VALUES (?,?,?,1,?,?)", (fan, kind, f"{kind}{d}", NOW, d))
    conn.execute("INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES ('x',?,?,?)", (fan, NOW - 2 * DAY, NOW + DAY))
    conn.execute("INSERT INTO karma_events (user_id, kind, ref, pts, at, day) VALUES (99999,'day','gone',1,?,'2026-01-01')", (NOW,))
    conn.commit()
    got = SD.known(conn)
    # Joined, checked in and chatted (one day), the question, a reaction, a sign-in, today. Winning a game is not being here.
    assert sorted(got[fan]) == sorted(SD.day_of(NOW - n * DAY) for n in (30, 20, 11, 10, 2, 0)), got[fan]
    assert got[once] == {SD.day_of(NOW - 9 * DAY)} and 99999 not in got
    _policy(NEW_WORDS)
    by = {r["id"]: r["days"] for r in OA.listed(conn, now=NOW)}
    assert by == {fan: 6, once: 1}
    assert OA.card(conn, fan, NOW)["days"] == 6


def test_here_today_is_the_same_people_everywhere():
    """The strip, the numbers and the list's own filter agree, and somebody here last night and again this morning is
    here today: `users.last_seen` alone moves once in twenty hours."""
    import datetime as dt
    from engine import karma as K
    from engine import seendays as SD
    _policy(NEW_WORDS)
    conn = _db()
    K.ensure_tables(conn)
    at = lambda day, hour: dt.datetime(2026, 12, day, hour, tzinfo=SD.ET).timestamp()   # noqa: E731
    now, night, early = at(28, 11), at(27, 20), at(28, 9) + 1800
    checked, signed, away = (_user(conn, f"{x}@example.com", made=at(1, 12), seen=night) for x in ("checked", "signed", "away"))
    fresh = _user(conn, "fresh@example.com", made=at(28, 9), seen=at(28, 9) + 5)
    once = _user(conn, "once@example.com", made=at(10, 12), seen=at(10, 12) + 5)
    boss = _user(conn, "boss@example.com", made=at(1, 12), seen=at(28, 10))
    assert OA.act(conn, boss, "mine", now=now)[0] == 200
    conn.execute("INSERT INTO karma_events (user_id, kind, ref, pts, at, day) VALUES (?,'day','2026-12-28',5,?,'2026-12-28')", (checked, early))
    conn.execute("INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES ('t',?,?,?)", (signed, at(28, 10), now + DAY))
    # A mark written this morning for something done two days ago is that day's, not today's.
    conn.execute("INSERT INTO karma_events (user_id, kind, ref, pts, at, day) VALUES (?,'chat_day','2026-12-26',5,?,'2026-12-26')", (away, at(28, 8)))
    conn.commit()
    rows = {r["id"]: r for r in OA.listed(conn, now=now)}
    assert (rows[checked]["seen"], rows[signed]["seen"], rows[away]["seen"]) == (early, at(28, 10), night), rows
    assert rows[fresh]["seen"] is None and rows[once]["seen"] is None, "signing up is not coming back"
    assert OA.card(conn, checked, now=now)["seen"] == early, "the account's own card says the same"
    today = {checked, signed, fresh}
    assert OD.accounts(conn, now=now)["seen_today"] == len(today) == SD.desk(conn, now)["days"][-1]["n"], "never the owner's own"
    got = _node(f"Date.now = () => {now} * 1000; _oa.acc = {json.dumps({'list': list(rows.values()), 'names': True, 'total': 5, 'own': 1})};"
                "_odFilter = 'today'; OUT.push(oaShown().map((a) => a.id)); OUT.push(odEveryHTML()); _odFilter = 'all'; _odSort = 'seen';"
                "OUT.push(oaShown().map((a) => a.id));"
                f"Date.now = () => {at(28, 1)} * 1000; OUT.push(odSeen({at(27, 23)})); OUT.push(odSeen({at(28, 0)})); OUT.push(odSeen({at(26, 23)}));")
    if got is None:
        return
    assert set(got[0]) == today and "Here today <b>3</b>" in got[1] and got[1].count("here today") == 3, got[0]
    assert got[2] == [signed, checked, fresh, away, once], "Last here: who was here last, first"
    assert got[3:] == ["here yesterday", "here today", "here 2 days ago"], "two hours ago can be yesterday, as the strip has it"


def test_the_spreadsheet_is_the_same_list():
    """The desk's Accounts download: who they are exactly while the list says it, and nothing in it runs when opened."""
    import csv
    import io
    conn = _db()
    fan = _user(conn, "fan@example.com", made=NOW - 40 * DAY, seen=NOW - DAY, handle="courtside", name='=HYPERLINK("http://bad.example","Hi")')
    _sub(conn, fan, end=NOW + 9 * DAY, leaving=1)
    sly = _user(conn, "+cmd@example.com", made=NOW - 2 * DAY, seen=None)
    assert OA.act(conn, sly, "grant", {"days": 30}, now=NOW)[0] == 200
    boss = _user(conn, "boss@example.com", made=NOW - DAY, handle="TheBoss")
    assert OA.act(conn, boss, "mine", now=NOW)[0] == 200

    def sheet():
        name, text = OD.export_csv(conn, None, "accounts", now=NOW)
        assert name == f"qellys-accounts-{OD._day(NOW)}.csv"
        return text, list(csv.DictReader(io.StringIO(text)))
    _policy(NEW_WORDS)
    text, rows = sheet()
    assert [int(r["account"]) for r in rows] == [boss, sly, fan] == [r["id"] for r in OA.listed(conn, now=NOW)], "the list, in its order"
    by = {int(r["account"]): r for r in rows}
    r = by[fan]
    assert (r["username"], r["email or phone"], r["membership"], r["cancelled"], r["yours"]) == ("courtside", "fan@example.com", "active", "yes", ""), r
    assert (r["joined"], r["last here"], r["ends"]) == tuple(OD._day(NOW + d * DAY) for d in (-40, -1, 9)) and r["plan"], r
    assert r["display name"] == '\'=HYPERLINK("http://bad.example","Hi")' and by[sly]["email or phone"] == "'+cmd@example.com", "shown, never run"
    assert by[sly]["free access until"] == OD._day(NOW + 30 * DAY) and by[sly]["last here"] == "" and by[boss]["yours"] == "yes"
    assert not [c for row in rows for c in row.values() if c[:1] in ("=", "+", "-", "@")], "no cell opens like a formula"
    _policy(OLD_WORDS)
    text, rows = sheet()
    assert "example.com" not in text and "courtside" not in text and "HYPERLINK" not in text, "by number alone while the list is"
    assert list(rows[0]) == ["account", "joined", "last here", "membership", "suspended", "yours"] and len(rows) == 3
    got = _node("OUT.push(odExportsHTML()); _oa.acc = { names: true, list: [] }; OUT.push(odExportsHTML());")
    if got is not None:
        assert all('href="/api/owner/export?what=accounts" download' in g for g in got)
        assert "by number alone while the list is" in got[0] and "keep that file to yourself" in got[1]


def test_the_owners_own_are_marked_in_the_list():
    _policy(NEW_WORDS)
    conn = _db()
    fan = _user(conn, "fan@example.com", handle="courtside")
    boss = _user(conn, "boss@example.com", handle="TheBoss")
    test = _user(conn, "tester@example.com", handle="JustTesting")
    assert SO.add(conn, "boss@example.com")[0] and OA.act(conn, test, "mine")[0] == 200
    assert {r["id"]: r["own"] for r in OA.listed(conn)} == {fan: False, boss: True, test: True}


STUBS = """
  const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const escapeAttr = escapeHtml; const safeHref = escapeHtml;
  const toneOf = () => ""; const tzTime = () => "3:00 PM";
  const document = { addEventListener() {}, getElementById() { return null; } };
"""


def _node(code):
    node = shutil.which("node")
    if not node:
        return None
    fd, path = tempfile.mkstemp(suffix=".js")
    with os.fdopen(fd, "w") as fh:
        fh.write(STUBS + READ("web", "js", "owner.js") + "\nconst OUT = [];\n" + code + "\nprocess.stdout.write(JSON.stringify(OUT));")
    try:
        out = subprocess.run([node, path], capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(path)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def _row(i, **kw):
    base = {"id": i, "who": f"fan{i}@example.com", "phone": False, "handle": f"fan_{i}", "name": "", "color": 0, "verified": False,
            "own": False, "joined": time.time() - i * DAY, "seen": time.time() - 60, "days": 3, "suspended": False, "status": "none",
            "entitled": False, "plan": "", "ends": None, "cancelling": False, "charges": False, "free": None, "given": False,
            "comped": False, "alerts": False}
    return dict(base, **kw)


def _acc(rows, names=True):
    return {"total": sum(1 for r in rows if not r.get("own")), "own": sum(1 for r in rows if r.get("own")), "names": names, "list": rows}


def test_the_page_puts_who_it_is_first():
    t = time.time()
    rows = [_row(1, handle="courtside", who="court@example.com", name="<b>Court</b>", verified=True, status="active", entitled=True,
                 plan="Monthly", ends=t + 9 * DAY, days=12, alerts=True),
            _row(2, handle="", who="(555) 555-0123", phone=True), _row(3, handle="", who="plain@example.com"),
            _row(4, own=True, handle="TheBoss", who="boss@example.com")]
    got = _node(f"_oa.acc = {json.dumps(_acc(rows))}; OUT.push(odEveryHTML()); _odFilter = 'mine'; OUT.push(odEveryHTML());"
                "OUT.push(odHTML({ accounts: _oa.acc }));")
    if got is None:
        return
    html, mine, desk = got
    assert "<b>@courtside</b>" in html and "#1</span>" in html, "the username large, the number small beside it"
    assert html.index("@courtside") < html.index("#1</span>") < html.index("court@example.com") < html.index('od-pill">Paying')
    assert "&lt;b&gt;Court&lt;/b&gt;" in html and "<b>Court" not in html, "what an account calls itself is text"
    assert "12 days here" in html and "alerts on" in html and 'aria-label="verified"' in html and "Monthly, renews" in html
    assert "<b>(555) 555-0123</b>" in html and "<b>plain@example.com</b>" in html, "no username: the email or the number"
    assert "Account #" not in html
    assert "@TheBoss" not in html and "All <b>3</b>" in html and "Yours <b>1</b>" in html, "the owner's own are under Yours alone"
    assert "@TheBoss" in mine and "@courtside" not in mine and "in none of the desk’s numbers" in mine
    # One Accounts card near the top; the numbers keep a card of their own below.
    assert desk.index('id="od-acct"') < desk.index("Every account") < desk.index("Accounts in numbers</h2>") and desk.count("Every account") == 1
    assert "Accounts names everybody who has an account" in " ".join(desk.split())


def test_the_filters_the_search_and_the_orders():
    t = time.time()
    rows = [
        _row(11, handle="NewHere", joined=t - 3600, seen=t - 60, days=1),
        _row(12, handle="Trialist", joined=t - 2 * DAY, status="trialing", entitled=True, ends=t + DAY),
        _row(13, handle="LongTrial", joined=t - 3 * DAY, status="trialing", entitled=True, ends=t + 6 * DAY),
        _row(14, handle="payer", name="Pay Er", joined=t - 60 * DAY, status="active", entitled=True, ends=t + 9 * DAY, days=40),
        _row(15, handle="gone_quiet", joined=t - 61 * DAY, seen=t - 12 * DAY, status="active", entitled=True, ends=t + 9 * DAY),
        _row(16, handle="cardfail", joined=t - 62 * DAY, status="past_due", entitled=False),
        _row(17, handle="friend", joined=t - 63 * DAY, free=t + 40 * DAY, given=True),
        _row(18, handle="lapsed", joined=t - 64 * DAY, status="canceled"),
        _row(19, handle="onevisit", joined=t - 65 * DAY, seen=t - 65 * DAY, days=1),
        _row(20, handle="barred", joined=t - 66 * DAY, suspended=True),
        _row(21, handle="", who="(555) 555-0123", phone=True, joined=t - 67 * DAY),
        _row(22, handle="mytest", joined=t - 68 * DAY, own=True, status="active", entitled=True)]
    ids = "oaShown().map((a) => a.id)"
    got = _node(f"_oa.acc = {json.dumps(_acc(rows))}; _odSince = {t - DAY};\n"
                f"const by = {{}}; OD_FILTERS.forEach(([k]) => {{ _odFilter = k; by[k] = {ids}; }}); OUT.push(by); _odFilter = 'all';\n"
                f"const q = {{}}; ['PAYER', '@pay', 'pay er', 'fan18@', '17', '#17', '555-01', '(555) 555', 'mytest', 'zzz'].forEach((w) => {{ _oa.q = w; q[w] = {ids}; }});"
                f"OUT.push(q); OUT.push(odEveryHTML()); _oa.q = 'payer'; OUT.push(odEveryHTML()); _oa.q = '';\n"
                f"const o = {{}}; OD_SORTS.forEach(([k]) => {{ _odSort = k; o[k] = {ids}; }}); OUT.push(o); _odSort = 'new'; OUT.push(odEveryHTML());")
    if got is None:
        return
    by, q, none, one, order, html = got
    assert by["all"] == list(range(11, 22)) and by["mine"] == [22], by
    assert by["new"] == [11] and by["trial"] == [12, 13] and by["ending"] == [12], by
    assert by["paying"] == [14, 15] and by["quiet"] == [15] and by["failing"] == [16], by
    assert by["free"] == [17] and by["ended"] == [18] and by["never"] == [19] and by["suspended"] == [20], by
    assert q["PAYER"] == q["@pay"] == q["pay er"] == [14] and q["fan18@"] == [18], q
    assert 17 in q["17"] and q["#17"] == [17] and q["555-01"] == q["(555) 555"] == [21], q
    assert q["mytest"] == [] and q["zzz"] == [], "the owner's own come up under Yours, not in a search of everybody"
    assert "No account matches “zzz”" in none and "1 matches “payer”" in one
    assert order["new"] == list(range(11, 22)), order
    assert order["seen"][-1] == 19 and order["days"][0] == 14 and order["ends"][:2] == [12, 13], order
    assert order["name"][:3] == [21, 20, 16], "names in order, whatever their capitals"
    assert html.count('class="od-new"') == 1 and html.index("@NewHere") < html.index('class="od-new"') < html.index("@Trialist")
    assert "Trial ends within 3 days <b>1</b>" in html and "Paying but not here in a week <b>1</b>" in html


def test_the_next_account_is_a_tap_away_from_an_open_one():
    """The owner: "it's hard to have to click on every account". An open account steps through the list as it stands, and a
    button pressed once on one account can never do its thing to the next."""
    rows = [_row(1), _row(2), _row(3, own=True), _row(4, status="past_due"), _row(5, status="past_due")]
    card = lambda i: json.dumps({"id": i, "who": f"fan{i}@example.com", "handle": "", "membership": {"status": "none"}, "log": []})   # noqa: E731
    got = _node(f"_oa.acc = {json.dumps(_acc(rows))}; const ids = (h) => [...h.matchAll(/data-oa-open=\"(\\d+)\"/g)].map((m) => +m[1]);"
                f"OUT.push(ids(oaStepHTML(1)), ids(oaStepHTML(2)), ids(oaStepHTML(5)), oaStepHTML(2), oaStepHTML(3), oaStepHTML(77), oaCardHTML({card(2)}));"
                "_odFilter = 'failing'; OUT.push(ids(oaStepHTML(4)), oaStepHTML(2)); _odFilter = 'all'; _oa.q = 'fan_1'; OUT.push(oaStepHTML(1)); _oa.q = '';"
                "_oa.acc.names = false; _oa.list = [{ id: 5 }, { id: 1 }]; OUT.push(ids(oaStepHTML(5)));")
    if got is None:
        return
    first, middle, last, html, mine, gone, page, failing, elsewhere, alone, found = got
    assert (first, middle, last) == ([2], [1, 4], [4]), "the list's own order, the owner's own left out, nothing before the first or after the last"
    assert "2 of 4" in " ".join(html.split()) and 'aria-label="The next account"' in html and mine == "" and gone == "", (mine, gone)
    assert page.index("All accounts") < page.index('class="oa-step"') < page.index("fan2@example.com") and "#2</span>" in page
    assert failing == [5] and elsewhere == "" and alone == "", "only through what the list shows now"
    assert found == [1], "by number alone, through what was found"
    race = _node("const say = process.stdout.write.bind(process.stdout); process.stdout.write = () => true;"      # said when it has come back
                 "globalThis.window = { scrollY: 0 }; let send; globalThis.fetch = () => new Promise((r) => { send = r; });"
                 "const done = oaOpen(7); _oa.armed = 'suspend';"
                 f"send({{ ok: true, status: 200, json: async () => ({{ card: {card(7)} }}) }});"
                 "done.then(() => { OUT.push(_oa.card.id, _oa.armed); say(JSON.stringify(OUT)); });")
    assert race == [7, ""], race


def test_new_means_since_the_last_look():
    got = _node("""
      const box = {}; globalThis.localStorage = { getItem: (k) => (k in box ? box[k] : null), setItem: (k, v) => { box[k] = v; } };
      let clock = 1000000; Date.now = () => clock * 1000;
      const go = (s) => { clock += s; };
      const last = () => JSON.parse(box[OD_LOOK_KEY]);
      odLook(true); OUT.push(clock - _odSince);           // never here before: the last day's are new
      go(600); odLook();                                  // open for ten minutes more
      const left = clock;
      go(900); odLook(true); OUT.push(left - _odSince);   // back within half an hour: the same look
      go(60); odLook(); const closed = clock;
      go(7200); odLook(true); OUT.push(closed - _odSince); // two hours on: since it was last open
      box[OD_LOOK_KEY] = "not json"; odLook(true); OUT.push(clock - _odSince);
      globalThis.localStorage = { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("blocked"); } };
      odLook(true); OUT.push(clock - _odSince);
    """)
    if got is None:
        return
    assert got == [86400, 600 + 86400, 0, 86400, 86400], got


def test_while_the_names_wait_the_page_says_so_and_shows_numbers():
    rows = [{"id": 9 - i, "joined": time.time() - i * DAY, "seen": time.time() - 60, "suspended": False, "status": "none",
             "entitled": False, "own": i == 2} for i in range(3)]
    got = _node(f"_oa.acc = {json.dumps(_acc(rows, names=False))}; OUT.push(odEveryHTML()); OUT.push(oaInner()); OUT.push(odHTML({{ accounts: _oa.acc }}));"
                "_oa.q = 'courtside'; OUT.push(oaShown().length);")
    if got is None:
        return
    html, card, desk, n = got
    assert "<b>Account #9</b>" in html and "Account #8" in html and "Account #7" not in html
    assert "by number alone while the Privacy Policy (§2.14) says it is" in html
    assert "Email, username or number" in card
    assert "the list of every account names each by its number alone" in " ".join(desk.split())
    assert n == 2, "a search is the server's until the names show, and hides none of the numbers"


if __name__ == "__main__":
    try:
        for name, fn in sorted(globals().items()):
            if name.startswith("test_") and callable(fn):
                fn(); print(f"  ok  {name}")
        print(f"\n{sum(1 for n in globals() if n.startswith('test_'))} tests passed.")
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
