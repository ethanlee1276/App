"""Who was here each day: the days are written down only for members who were told, and never the owner's own.

The owner, 28 December 2026: "I want a list of the account names that logged on each day, and I don't want the logons and
all that to be tracking me". engine/seendays, engine/policynotice SEENDAYS, web/js/owner.js odSeenHTML. These hold:

  * a signed-in member's first and last time each day is noted in memory and written once a minute; a day turns at midnight
    Eastern; a visitor, and a beat that says nothing real, leave nothing;
  * while the Privacy Policy does not say it is kept, nothing is written, whatever was noted;
  * by name only an account made after the change, one emailed a week ago, or a phone sign-in a week after it was posted;
    everybody else is in the day's number and nowhere else; "after the change" is after the day the words really went live;
  * the owner's own accounts are in neither, and one marked as the owner's later loses what was written;
  * a member who turns off "Show me in Who's on now" is a number from then on and their days go, within the hour even if
    they left at once;
  * the day's number only grows, through a restart too; a day goes after ninety; the rows go with the account and are in
    Download my data and in What we keep; a write that fails is tried again;
  * the minute's pass runs it with no phone subscribed at all, and one part's failure leaves the rest of the minute;
  * the email goes out only when the owner has said so and the policy says what the email says; the three before it are
    word for word what they were;
  * the desk's card: fourteen days, who was here on the day tapped, the ones without a name counted and why, the exact
    email before the button, and two taps to send it.

Run directly: `python3 tests/test_who_was_here_each_day.py`
"""
import datetime as dt
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_TMP = Path(tempfile.mkdtemp())
os.environ.pop("QB_POLICY_NOTICE", None)

from engine import accounts as A                                  # noqa: E402
from engine import billing as B                                   # noqa: E402
from engine import ownerdesk as OD                                # noqa: E402
from engine import owneraccounts as OA                            # noqa: E402
from engine import policynotice as PN                             # noqa: E402
from engine import seendays as SD                                 # noqa: E402
from engine import siteowners as SO                               # noqa: E402
from engine import socialfeed as SF                               # noqa: E402
from engine import whoson as W                                    # noqa: E402
from engine import yourdata as YD                                 # noqa: E402

A.DB_PATH = _TMP / "accounts.db"
OD.PREFS_PATH = _TMP / "owner_desk.json"
READ = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")   # noqa: E731
PASS = "correct horse battery"
DAY = 86400
AT = lambda *a: dt.datetime(*a, tzinfo=SD.ET).timestamp()         # noqa: E731
NOON = AT(2027, 1, 12, 12)                                        # after the change, its week and the phones' date
TAB = "0123456789abcdef"
SAYS = _TMP / "says.html"
SAYS.write_text("<p>the first and the last time (<code>seen_days</code>), for 90 days</p>", encoding="utf-8")
SILENT = _TMP / "silent.html"
SILENT.write_text("<p>It is never written to a disk or a database.</p>", encoding="utf-8")


def _db(began="2026-12-28", path=None):
    """A database the words went live over on ``began``: accounts from the next midnight read them when they signed up."""
    SD.clear()
    W.clear()
    SD.POLICY = SAYS
    conn = A.connect(path or str(Path(tempfile.mkdtemp(dir=_TMP)) / "a.db"))
    B.init(conn), OA.init(conn), SO.init(conn), SF.ensure_tables(conn)
    if began:
        SD.init(conn)
        conn.execute("INSERT INTO seen_counts VALUES (?, 0)", (began,))
        conn.commit()
    return conn


def _user(conn, email, made=NOON - 5 * DAY, handle=None):
    """An account made after the change unless ``made`` says before; last seen when it was made."""
    uid = int(A.create_user(conn, email, PASS, confirmed=True)[1]["id"])
    conn.execute("UPDATE users SET created_at = ?, last_seen = ? WHERE id = ?", (made, made, uid))
    conn.commit()
    if handle:
        assert SF.profile_set(conn, uid, handle, "")[0] == 200
    return uid


OLD = AT(2026, 11, 20, 12)                                        # made before the change


def _rows(conn):
    SD.init(conn)
    return [tuple(r) for r in conn.execute("SELECT day, user_id, first, last FROM seen_days ORDER BY day, user_id")]


def _n(conn):
    SD.init(conn)
    return dict(tuple(r) for r in conn.execute("SELECT day, n FROM seen_counts WHERE n > 0"))


def test_the_first_and_the_last_time_each_day_and_a_day_turns_at_midnight():
    conn = _db()
    a, b = _user(conn, "a@example.com", handle="fan_a"), _user(conn, "b@example.com")
    assert W.beat(TAB, a, "likely", "nfl", now=NOON) and W.beat(TAB, a, "props", "", now=NOON + 40)
    assert W.beat("fedcba9876543210", None, "likely", "nfl", now=NOON), "a visitor counts on the page as ever"
    assert not W.beat("not a tab", b, "likely", "", now=NOON), "a beat that says nothing real"
    assert _rows(conn) == [], "in memory until the minute's pass"
    assert SD.minute_pass(conn, NOON + 60) == 1
    assert _rows(conn) == [("2027-01-12", a, NOON, NOON + 40)], _rows(conn)
    assert SD.minute_pass(conn, NOON + 120) == 0, "nothing new, nothing written"
    late = AT(2027, 1, 12, 23, 59)
    W.beat(TAB, a, "likely", "nfl", now=late), W.beat(TAB, a, "likely", "nfl", now=late + 90), W.beat(TAB, b, "likely", "nfl", now=late + 100)
    assert SD.minute_pass(conn, late + 120) == 2
    assert _rows(conn) == [("2027-01-12", a, NOON, late), ("2027-01-13", a, late + 90, late + 90), ("2027-01-13", b, late + 100, late + 100)]
    assert _n(conn) == {"2027-01-12": 1, "2027-01-13": 2}
    cols = [r[1] for r in conn.execute("PRAGMA table_info(seen_days)")] + [r[1] for r in conn.execute("PRAGMA table_info(seen_counts)")]
    assert cols == ["day", "user_id", "first", "last", "day", "n"], "no page, no address, no device"


def test_nothing_is_written_until_the_policy_says_so():
    conn = _db(began=None)
    a = _user(conn, "a@example.com")
    for page in (SILENT, _TMP / "no-such-page.html"):
        SD.POLICY = page
        W.beat(TAB, a, "likely", "nfl", now=NOON)
        assert SD.minute_pass(conn, NOON + 60) == 0
        assert not conn.execute("SELECT 1 FROM sqlite_master WHERE name IN ('seen_days','seen_counts')").fetchone(), page
    SD.POLICY = SAYS
    assert SD.minute_pass(conn, NOON + 120) == 0 and _rows(conn) == [], "what was noted before is forgotten, not kept for later"
    # The page and the list say the same whichever words are live, and the words' dates are the code's own.
    SD.POLICY = ROOT / "web" / "privacy.html"
    priv = " ".join(READ("web", "privacy.html").split())
    assert SD.policy_ready() == ("<code>seen_days</code>" in priv) == ("The days you were here" in priv)
    if SD.policy_ready():
        import re
        said = re.search(r"An account made before (\d+ \w+ \d{4}) has its days kept only from a week after we email it about "
                         r"this change \(one without an email address, from (\d+ \w+ \d{4})\)", priv)
        since, phones = (dt.datetime.strptime(x, "%d %B %Y").replace(tzinfo=PN.ET) for x in said.groups())
        assert since.timestamp() >= PN.SEENDAYS_SINCE and phones == since + dt.timedelta(days=PN.NOTICE_DAYS), said.groups()
        assert f"for {SD.KEEP_DAYS} days" in priv


def test_by_name_only_those_who_were_told():
    conn = _db()
    new, old, told, late = (_user(conn, "new@example.com"), _user(conn, "old@example.com", OLD), _user(conn, "told@example.com", OLD),
                            _user(conn, "late@example.com", OLD))
    code, out = A.create_phone_user(conn, "+15555550123", confirmed=True)
    assert code == 200, out
    phone = int(out["id"])
    conn.execute("UPDATE users SET created_at = ?, last_seen = ? WHERE id = ?", (OLD, OLD, phone))
    PN.ensure_tables(conn)
    conn.execute("INSERT INTO policy_notices VALUES (?,?,?)", (told, PN.SEENDAYS, NOON - 7 * DAY))
    conn.execute("INSERT INTO policy_notices VALUES (?,?,?)", (late, PN.SEENDAYS, NOON - 6 * DAY))
    conn.execute("INSERT INTO policy_notices VALUES (?,?,?)", (old, PN.WHOSON, NOON - 60 * DAY))
    conn.commit()
    for u in (new, old, told, late, phone):
        SD.note(u, NOON)
    assert SD.minute_pass(conn, NOON + 30) == 3
    assert [r[1] for r in _rows(conn)] == sorted([new, told, phone]), "not the one told of another change, nor one told six days ago"
    assert _n(conn) == {"2027-01-12": 5}, "and everybody is in the number"
    before = AT(2027, 1, 4, 12)
    SD.note(phone, before), SD.note(new, before)
    conn.execute("UPDATE users SET created_at = ? WHERE id = ?", (AT(2026, 12, 29), new))
    SD.minute_pass(conn, before + 30)
    assert [r[1] for r in _rows(conn) if r[0] == "2027-01-04"] == [new], "a phone sign-in only from its date; one made that first midnight at once"


def test_words_that_go_in_later_move_everything_with_them():
    """The dates are the first day the server found the words, never the day they were written: an account that signed
    up in between read a policy without them."""
    conn = _db(began=None)
    between, after = _user(conn, "between@example.com", AT(2026, 12, 30, 9)), _user(conn, "after@example.com", AT(2027, 1, 6))
    code, out = A.create_phone_user(conn, "+15555550123", confirmed=True)
    assert code == 200, out
    phone = int(out["id"])
    conn.execute("UPDATE users SET created_at = ?, last_seen = ? WHERE id = ?", (OLD, OLD, phone))
    conn.commit()
    assert SD.words_since(conn) > dt.datetime.now().timestamp(), "until then nobody has read them"
    went_live = AT(2027, 1, 5, 15)
    assert SD.minute_pass(conn, went_live) == 0
    assert [tuple(r) for r in conn.execute("SELECT day, n FROM seen_counts")] == [("2027-01-05", 0)], "with nobody here at all"
    assert SD.day_of(SD.words_since(conn)) == "2027-01-06" and SD.tell(conn, went_live)["since"] == "2027-01-06"
    ok = lambda t: SD.nameable(conn, [between, after, phone], t)  # noqa: E731
    assert ok(went_live + DAY) == {after}, "made on 30 December, before the words were there: it waits for the email"
    assert [u for u, _e in PN.pending(conn, PN.SEENDAYS)] == [between], "and it is on the list for it"
    assert ok(AT(2027, 1, 12, 23)) == {after} and ok(AT(2027, 1, 13)) == {after, phone}, "a phone sign-in a week after"


def test_the_owners_own_are_in_no_row_and_no_number():
    conn = _db()
    fan, boss, test = _user(conn, "fan@example.com"), _user(conn, "boss@example.com"), _user(conn, "tester@example.com", handle="JustTesting")
    assert SO.add(conn, "boss@example.com")[0]
    for u in (fan, boss, test):
        SD.note(u, NOON)
    SD.minute_pass(conn, NOON + 30)
    assert [r[1] for r in _rows(conn)] == [fan, test] and _n(conn) == {"2027-01-12": 2}
    # Marked as the owner's the next minute: what was written goes, and the desk's day says one.
    assert OA.act(conn, test, "mine", now=NOON + 40)[0] == 200
    SD.note(fan, NOON + 60)
    SD.minute_pass(conn, NOON + 90)
    assert [r[1] for r in _rows(conn)] == [fan]
    day = SD.desk(conn, NOON + 100)["days"][-1]
    assert [p["id"] for p in day["who"]] == [fan] and (day["n"], day["more"]) == (1, 0), "out of the number it was in, too"
    # The same for one that was only counted: here without a name, then marked.
    other = _user(conn, "other@example.com", OLD)
    SD.note(other, NOON + 110)
    SD.minute_pass(conn, NOON + 120)
    assert _n(conn) == {"2027-01-12": 2} and OA.act(conn, other, "mine", now=NOON + 130)[0] == 200
    conn.execute("UPDATE seen_counts SET n = 5 WHERE day = '2027-01-12'")   # three more, that a restart has forgotten
    conn.commit()
    for later in (150, 210):
        SD.note(fan, NOON + later), SD.note(other, NOON + later)
        SD.minute_pass(conn, NOON + later + 10)
        assert _n(conn) == {"2027-01-12": 4}, "once, not every minute"
    SD.clear()
    SD.note(boss, NOON + DAY)
    SD.minute_pass(conn, NOON + DAY + 30)
    assert SD.desk(conn, NOON + DAY + 40)["days"][-1]["n"] == 0, "a day only the owner was here is a day nobody was"
    conn.execute("UPDATE users SET created_at = ?", (OLD,))
    conn.commit()
    assert [u for u, _e in PN.pending(conn, PN.SEENDAYS)] == [fan], "nor is the owner emailed about a record they are not in"
    assert [u for u, _e in PN.pending(conn, PN.WHOSON)] == [], "the earlier changes keep their own list"
    conn.execute("UPDATE users SET created_at = ?", (AT(2026, 10, 1),))
    assert [u for u, _e in PN.pending(conn, PN.WHOSON)] == [fan, boss, test, other]


def test_saying_no_takes_the_name_and_the_days():
    conn = _db()
    a, b = _user(conn, "a@example.com"), _user(conn, "b@example.com")
    for u in (a, b):
        SD.note(u, NOON), SD.note(u, NOON - DAY)
    SD.minute_pass(conn, NOON + 30)
    assert len(_rows(conn)) == 4
    A.save_sections(conn, a, {"settings": {"data": {"whoson": "off"}, "ts": 1}})
    assert [p["id"] for p in SD.desk(conn, NOON + 40)["days"][-1]["who"]] == [b], "off the card at once"
    SD.note(a, NOON + 60)
    SD.minute_pass(conn, NOON + 90)
    assert {r[1] for r in _rows(conn)} == {b} and SD.desk(conn, NOON + 100)["days"][-1]["n"] == 2, "a number still"
    # One who says no and closes the site: gone within the hour, with nobody here at all.
    A.save_sections(conn, b, {"settings": {"data": {"whoson": "off"}, "ts": 2}})
    assert SD.minute_pass(conn, NOON + 1800) == 0 and _rows(conn)
    SD.minute_pass(conn, NOON + 90 + SD.SWEEP_S)
    assert _rows(conn) == [], "the sweep"


def test_the_number_only_grows_and_old_days_go():
    conn = _db()
    a, b, c = (_user(conn, f"{x}@example.com", OLD) for x in "abc")
    for u in (a, b, c):
        SD.note(u, NOON)
    SD.minute_pass(conn, NOON + 30)
    assert _n(conn) == {"2027-01-12": 3} and _rows(conn) == []
    SD.clear()                                                    # the server starts again
    SD.note(a, NOON + 600)
    SD.minute_pass(conn, NOON + 630)
    assert _n(conn) == {"2027-01-12": 3}, "a restart takes nobody back out of the day"
    assert "a@example.com" not in json.dumps(SD.desk(conn, NOON + 700)["days"])
    new = _user(conn, "new@example.com")
    SD.note(new, NOON)
    SD.minute_pass(conn, NOON + 700)
    later = NOON + (SD.KEEP_DAYS + 1) * DAY
    SD.note(new, later)
    SD.minute_pass(conn, later + 30)
    assert [r[0] for r in _rows(conn)] == [SD.day_of(later)] and list(_n(conn)) == [SD.day_of(later)]
    assert conn.execute("SELECT MIN(day) FROM seen_counts").fetchone()[0] == "2026-12-28", "the first day stays: it says when this began"


def test_the_rows_go_with_the_account_and_are_theirs_to_see():
    conn = _db()
    a = _user(conn, "a@example.com")
    SD.note(a, NOON), SD.note(a, NOON + 300)
    SD.minute_pass(conn, NOON + 330)
    assert A.export_user(conn, a)["days_you_were_here"] == [{"day": "2027-01-12", "first": NOON, "last": NOON + 300}]
    kept = {g["title"]: g for g in YD.summary(conn, a)}
    assert kept["The days you were here"]["n"] == 1 and "90 days" in kept["The days you were here"]["kept"], kept
    assert A.delete_user(conn, a) is not False and _rows(conn) == []
    # Deleted between the note and the pass: nothing is written for an account that is gone.
    SD.note(a, NOON + 400)
    assert SD.minute_pass(conn, NOON + 420) == 0 and _rows(conn) == []


def test_a_write_that_fails_is_tried_again():
    conn = _db()
    a = _user(conn, "a@example.com")
    SD.note(a, NOON)
    real = SD.here_on

    def broken(*_a):
        raise sqlite3.OperationalError("database is locked")
    SD.here_on = broken
    try:
        SD.minute_pass(conn, NOON + 30)
        raise AssertionError("the caller is told")
    except sqlite3.OperationalError:
        pass
    finally:
        SD.here_on = real
    assert _rows(conn) == [], "nothing half written"
    SD.note(a, NOON + 50)
    assert SD.minute_pass(conn, NOON + 60) == 1 and _rows(conn) == [("2027-01-12", a, NOON, NOON + 50)]


def test_the_minutes_pass_runs_it_with_no_phone_subscribed():
    from engine import pushmine as PM
    path = str(Path(tempfile.mkdtemp(dir=_TMP)) / "m.db")
    conn = _db(path=path)
    a = _user(conn, "a@example.com")
    W.beat(TAB, a, "likely", "nfl", now=NOON)
    said = []
    PM.run_once(connect=lambda: A.connect(path), now=NOON + 30, log=said.append)
    assert _rows(conn) == [("2027-01-12", a, NOON, NOON)], said
    real, SD.minute_pass = SD.minute_pass, lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no"))
    try:
        assert PM.run_once(connect=lambda: A.connect(path), now=NOON + 90, log=said.append) == {"messages": 0}
    finally:
        SD.minute_pass = real
    assert any("who was here today" in s and "RuntimeError" in s for s in said), said


def test_the_email_waits_for_the_owner_and_for_the_words():
    conn = _db()
    old, new = _user(conn, "old@example.com", OLD), _user(conn, "new@example.com")
    box = []
    send = lambda *a: box.append(a)                               # noqa: E731
    morning = AT(2027, 1, 12, 11)
    assert OD.prefs()["tell_seen_days"] is False and PN.armed(PN.SEENDAYS) is False
    assert PN.run(conn, now=morning, send=send, site="https://x.example") == 0 and not box, "nothing goes until the owner says so"
    assert OD.set_prefs({"tell_seen_days": True})[0] == 200
    try:
        SD.POLICY = SILENT
        assert PN.armed(PN.SEENDAYS) is False and PN.run(conn, now=morning, send=send, site="https://x.example") == 0, \
            "never an email about words the policy does not have"
        SD.POLICY = SAYS
        assert [PN.armed(n) for n in PN.ORDER] == [False, False, False, True], "the switch sends this one and no other"
        assert PN.run(conn, now=morning, send=send, site="https://x.example", log=lambda *_: None) == 1
    finally:
        OD.set_prefs({"tell_seen_days": False})
    to, subject, text, html = box[0]
    assert to == "old@example.com" and "A change to the Qellys Book Privacy Policy" == subject, "not the account made after it"
    said = SD.tell(conn, morning)
    assert (said["subject"], said["text"]) == (subject, text.replace("https://x.example", A.site_url().rstrip("/"))), "the desk shows the email that goes"
    for want in ("From 19 January 2027 at the earliest", "for 90 days", "Never which pages you opened", "Show me in Who's on now",
                 "every account in one list", "#who-is-on"):
        assert want in text and (want in html or "'" in want), want
    assert said["told"] == 1 and said["to_go"] == 0 and said["since"] == "2026-12-29"
    assert "Privacy Policy (28 December 2026)" in text and "Privacy Policy (28 December 2026)" in html
    later = _TMP / "later.html"
    later.write_text('<p class="legal-date">Last updated 3 January 2027</p>' + SAYS.read_text(encoding="utf-8"), encoding="utf-8")
    SD.POLICY = later
    assert "Privacy Policy (3 January 2027)" in PN.message(morning, notice=PN.SEENDAYS)[1], "the date the policy itself has"
    SD.POLICY = SAYS
    for t in (morning, morning + 6 * DAY):
        assert SD.nameable(conn, [old, new], t) == {new}
    assert SD.nameable(conn, [old, new], morning + 7 * DAY) == {old, new}
    assert PN.run(conn, now=morning, send=send, site="https://x.example") == 0, "switched off again, it stops"
    os.environ[PN.ENV] = PN.SEENDAYS
    try:
        assert PN.armed(PN.SEENDAYS) and not PN.armed(PN.WHOSON), "the box's own setting does the same"
        SD.POLICY = SILENT
        assert not PN.armed(PN.SEENDAYS)
    finally:
        os.environ.pop(PN.ENV)


def test_the_desk_has_the_fortnight():
    conn = _db()
    a, old, once = _user(conn, "a@example.com", handle="courtside"), _user(conn, "old@example.com", OLD), _user(conn, "once@example.com", NOON - 3 * DAY)
    conn.execute("UPDATE users SET last_seen = ? WHERE id = ?", (NOON - 2 * DAY, old))
    conn.commit()
    early = {x["day"]: x["partial"] for x in SD.desk(conn, AT(2026, 12, 30, 12))["days"]}
    assert [d for d, part in early.items() if not part] == ["2026-12-29", "2026-12-30"], "the day it began, and those before it, are not whole"
    d = SD.desk(conn, NOON)
    assert d["on"] is True and [x["day"] for x in d["days"]] == [f"2026-12-{x}" for x in (30, 31)] + [f"2027-01-{x:02d}" for x in range(1, 13)]
    assert {x["day"]: x["n"] for x in d["days"] if x["n"]} == {"2027-01-07": 1, "2027-01-09": 1, "2027-01-10": 1}, "from what is kept already"
    assert all(x["who"] == [] for x in d["days"]), "and nobody is named off that"
    for u, t in ((a, NOON), (old, NOON), (a, NOON + 7200), (once, NOON + 60)):
        SD.note(u, t)
    SD.minute_pass(conn, NOON + 7260)
    SD.note(a, NOON + DAY)
    SD.minute_pass(conn, NOON + DAY + 60)
    days = {x["day"]: x for x in OD.desk(conn, sqlite3.connect(":memory:"), NOON + DAY + 90)["seen"]["days"]}
    x = days["2027-01-12"]
    assert (x["n"], x["more"], x["partial"]) == (3, 1, False)
    assert [(p["handle"] or p["who"], p["first"], p["last"]) for p in x["who"]] == [("courtside", NOON, NOON + 7200), ("once@example.com", NOON + 60, NOON + 60)]
    assert (days["2027-01-13"]["n"], days["2027-01-13"]["more"], days["2027-01-13"]["partial"]) == (1, 0, False)
    assert "old@example.com" not in json.dumps(days)
    # And the list of accounts counts the day and knows the minute.
    OA.POLICY = SAYS
    row = {r["id"]: r for r in OA.listed(conn, now=NOON + DAY + 90)}[a]
    assert row["seen"] == NOON + DAY and row["days"] == 3, row
    SD.POLICY = SILENT
    d = SD.desk(conn, NOON + DAY)
    assert d["on"] is False and d["tell"] is None and not [p for x in d["days"] for p in x["who"]], "no words, no names"


STUBS = """
  const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const escapeAttr = escapeHtml; const safeHref = escapeHtml; const toneOf = () => "";
  // As the site's own clock does (app.js tzTime): the zone the reader chose, unless the one asking names another.
  const tzTime = (ms, o) => new Date(ms).toLocaleTimeString("en-US", { timeZone: "America/Los_Angeles", ...o });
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
    return [" ".join(x.split()) if isinstance(x, str) else x for x in json.loads(out.stdout)]


def _day(day, n=0, who=(), partial=False):
    return {"day": day, "n": n, "who": list(who), "more": n - len(who), "partial": partial}


def test_the_card_draws_the_days_the_names_and_the_email_first():
    who = [{"id": 5, "handle": "court<b>", "who": "c@example.com", "verified": True, "first": NOON, "last": NOON + 7200},
           {"id": 6, "handle": "", "who": "plain@example.com", "verified": False, "first": NOON, "last": NOON + 10}]
    tell = {"notice": PN.SEENDAYS, "armed": False, "told": 0, "to_go": 16, "per_day": 60, "subject": "A change <now>", "text": "Line one.\n\nLine two.",
            "mail": True, "since": "2026-12-29"}
    s = {"on": True, "keep_days": 90, "tell": tell, "days": [_day("2027-01-11", 4, partial=True), _day("2027-01-12", 5, who)]}
    got = _node(f"const S = {json.dumps(s)}; OUT.push(odSeenHTML(S)); _odDay = '2027-01-11'; OUT.push(odSeenHTML(S)); _odTellArmed = true; OUT.push(odSeenHTML(S));"
                "S.tell.mail = false; OUT.push(odSeenHTML(S)); S.tell.mail = true; S.tell.armed = true; S.tell.told = 4; S.tell.to_go = 12; OUT.push(odSeenHTML(S)); S.tell.to_go = 0; OUT.push(odSeenHTML(S));"
                "S.on = false; S.tell = null; OUT.push(odSeenHTML(S)); OUT.push(odSeenHTML({ error: 'x' })); OUT.push(odHTML({ seen: S }));"
                "_oa.acc = { names: true, list: [] }; OUT.push(odSeenHTML(S)); S.on = true; OUT.push(odSeenHTML(S));"
                "_oa.acc.names = false; S.on = false; OUT.push(odSeenHTML(S));")
    if got is None:
        return
    today, other, armed, unset, going, done, off, err, desk, listed, live, bare = got
    assert today.count("data-od-day=") == 2 and 'aria-pressed="true" aria-label="Tuesday, January 12: 5 members"' in today, today[:900]
    assert "Tuesday, January 12: 5 members</h3>" in today and "@court&lt;b&gt;</button>" in today and "<b></button>" not in today
    assert "12:00 PM to 2:00 PM" in today and ">12:00 PM</span>" in today and "plain@example.com" in today
    assert "3 more members were here, counted without a name." in today and 'data-oa-open="5"' in today
    assert "16 accounts made before December 29, 2026 are counted without a name" in today and "Nothing is sent until you say so." in today
    assert "A change &lt;now&gt;" in today and "Line one. Line two." in today, "the email itself"
    assert today.index("Line two.") < today.index("Send this email to 16 accounts") and 'data-od-tell="1"' in today
    assert "4 members were here, counted without a name." in other and "may have missed some" in other and "may have missed some" not in today
    assert "@court" not in other and "Tap again to email 16 accounts" in armed
    assert "not set up on the box" in unset and "data-od-tell" not in unset, "no button that would do nothing"
    assert "4 told, 12 to go, at most 60 a day" in going and 'data-od-tell="0">Stop sending' in going and 'data-od-tell="1"' not in going
    assert "All 4 have been told." in done and "data-od-tell" not in done
    assert "names start once the Privacy Policy says so" in off and "data-od-tell" not in off
    assert 'by name: <button type="button" class="oa-link" data-od-today="today">Here today</button>' in listed, "today's are in the list"
    assert 'by number: <button type="button" class="oa-link" data-od-today="today">Here today</button>' in bare and "data-od-today" not in off + live
    assert "Could not read this part" in err
    assert desk.index('id="od-who"') < desk.index('id="od-seen"') < desk.index('id="od-acct"'), "right after who is on now"
    js = READ("web", "js", "owner.js")
    assert 'if (on && !_odTellArmed) {' in js and 'odPrefSet("tell_seen_days", on)' in js, "two taps to email anybody, one to stop"


if __name__ == "__main__":
    try:
        for name, fn in sorted(globals().items()):
            if name.startswith("test_") and callable(fn):
                fn(); print(f"  ok  {name}")
        print(f"\n{sum(1 for n in globals() if n.startswith('test_'))} tests passed.")
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
