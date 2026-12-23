"""Every hour the site tells its owner how many people came, on the desk and on the phone.

The owner, 23 December 2026, with daily videos about the site starting on
Instagram and X: "I want to get a notification every hour knowing how many
accounts have logged into the site per hour, how many visits". These hold:

  * an hour is the difference between two readings of the running totals the
    site already keeps, so each visit is in exactly one hour, over midnight
    (UTC) and over a restart, and no hour is made up while the site was down;
  * log-ins, new accounts and trials are counted by their own time;
  * the line goes once an hour to every phone of the desk's accounts and to
    nobody else's, through the night too unless the desk says not to, when
    one line in the morning covers the night;
  * it uses up none of the day's other alerts and is not one of the alerts
    the site counts as sent;
  * the page says "first time this hour" once an hour a browser, and names
    the network a visit came from and nothing else about it;
  * what is kept is totals: no account, address or browser.

Run directly: `python3 tests/test_the_owner_hears_the_hours_visits.py`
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

from engine import accounts as A                                  # noqa: E402
from engine import analytics as AN                                # noqa: E402
from engine import ownerdesk as OD                                # noqa: E402
from engine import ownerhours as OH                               # noqa: E402
from engine import pushalerts as PA                               # noqa: E402
from engine import pushmine as PM                                 # noqa: E402
from engine import siteowners as SO                               # noqa: E402

READ = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")   # noqa: E731
APP = READ("web", "js", "app.js")
#: 3pm Eastern on a Wednesday in December (EST, UTC-5): 20:00 UTC.
T = dt.datetime(2026, 12, 23, 20, 0, tzinfo=dt.timezone.utc).timestamp()
H = 3600


class Box:
    """A scratch site: accounts, counts, security log and desk switches of its own."""

    def __enter__(self):
        self.d = Path(tempfile.mkdtemp())
        self.db, self.sec = self.d / "analytics.db", self.d / "security.jsonl"
        self.was = (OD.PREFS_PATH, os.environ.get(AN.ENV), AN.DB_PATH)
        OD.PREFS_PATH = self.d / "owner_desk.json"
        AN.DB_PATH = self.db
        os.environ[AN.ENV] = "1"
        self.conn = A.connect(self.d / "accounts.db")
        PM.ensure_tables(self.conn)
        SO.init(self.conn)
        self.owner, self.other = self.user("owner@example.com"), self.user("reader@example.com")
        self.conn.execute("INSERT INTO site_owners (user_id, added_at) VALUES (?, 0)", (self.owner,))
        self.conn.commit()
        return self

    def __exit__(self, *a):
        self.conn.close()
        OD.PREFS_PATH, env, AN.DB_PATH = self.was
        os.environ.pop(AN.ENV, None)
        if env is not None:
            os.environ[AN.ENV] = env
        shutil.rmtree(self.d, ignore_errors=True)

    def user(self, email, at=1.0):
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(users)")]
        given = {"email": email, "verifier": "x", "created_at": at, "last_seen": at}
        need = {r[1]: 0 for r in self.conn.execute("PRAGMA table_info(users)") if r[3] and r[4] is None and not r[5]}
        row = {k: v for k, v in dict(need, **given).items() if k in cols}
        cur = self.conn.execute(f"INSERT INTO users ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
                                tuple(row.values()))
        self.conn.commit()
        return cur.lastrowid

    def phone(self, uid, name="a", kind="web"):
        self.conn.execute("INSERT INTO push_subs (endpoint, kind, user_id, topics, leagues, created) "
                          "VALUES (?,?,?,?,?,?)", (f"https://fcm.googleapis.com/fcm/send/{name}-{uid}", kind, uid,
                                                   "posted", "", "2026-11-01T00:00:00"))
        self.conn.commit()

    def count(self, event, page="", source="direct", who="visitor", n=1, at=T):
        for _ in range(n):
            assert AN.record(event, page, source, who, day=OH._utc_day(at), path=self.db, at=at)

    def login(self, at, kind="login", outcome="ok"):
        with self.sec.open("a") as fh:
            fh.write(json.dumps({"ts": dt.datetime.fromtimestamp(at, dt.timezone.utc).isoformat(timespec="seconds"),
                                 "kind": kind, "outcome": outcome, "net": "1.2.3.0/24", "who": "abc"}) + "\n")

    def close(self, at):
        return OH.close_hour(self.conn, at, self.db, self.sec)

    def go(self, at):
        return OH.hour_pass(self.conn, at, self.db, self.sec)

    def queued(self, uid=None):
        return self.conn.execute("SELECT id, kind, title, body, url, until - at FROM push_mine WHERE user_id = ? "
                                 "ORDER BY at", (uid or self.owner,)).fetchall()


def test_an_hour_is_the_difference_between_two_readings():
    with Box() as b:
        b.count("visit", "home", n=5)
        assert b.close(T + 20) is None, "the first look takes a reading: what came before it is nobody's hour"
        b.count("visit", "home", "instagram", n=3)
        b.count("visit", "home", "x", "member")
        b.count("person", "new", "instagram", n=2)
        b.count("person", "hour", "x")                        # came signed out...
        b.count("person", "in", "x", "subscriber")            # ...and signed in here
        b.count("view", "record", n=7)
        b.count("view", "sample_nfl_instagram", "campaign", n=4)
        assert b.close(T + 1800) is None, "the hour is not over"
        b.login(T + 600)
        b.login(T + 700, "passkey_login")
        b.login(T + 800, outcome="fail")
        b.login(T - 600)
        b.user("new@example.com", T + 900)
        row = b.close(T + H + 40)
        got = {k: row[k] for k in OH.COLS}
        assert got == {"visits": 4, "member_visits": 1, "people": 3, "members": 1, "fresh": 2, "views": 7, "reports": 4,
                       "logins": 2, "accounts": 1, "trials": 0, "busy": 0}, got
        assert row["src"] == {"instagram": [3, 2], "x": [1, 0]}, row["src"]
        assert b.close(T + H + 100) is None, "once an hour"
        quiet = b.close(T + 2 * H + 5)
        assert not any(quiet[k] for k in OH.COLS) and quiet["src"] == {}, "a quiet hour is a row of noughts"
        assert [r["hour"] for r in OH.rows(b.conn, T, T + 3 * H)] == [T, T + H]


def test_no_visit_is_lost_or_counted_twice_over_midnight_and_a_stop():
    with Box() as b:
        m = dt.datetime(2026, 12, 24, 0, 0, tzinfo=dt.timezone.utc).timestamp()
        b.close(m - H + 10)
        b.count("visit", n=6, at=m - 60)
        b.count("visit", n=2, at=m + 5)                       # the counts' new day, before the pass that closes the hour
        first = b.close(m + 30)
        assert first["visits"] == 6 and OH.span(first) == "6–7 PM", (first["visits"], OH.span(first))
        b.count("visit", n=1, at=m + 60)
        # Nothing ran for three hours.
        b.count("visit", n=9, at=m + 100)
        late = b.close(m + 4 * H + 50)
        assert late["visits"] == 12 and OH.span(late) == "7–11 PM", (late["visits"], OH.span(late))
        assert OH.summed(OH.rows(b.conn, m - H, m + 5 * H))["visits"] == 18, "every visit once"
        assert len(OH.rows(b.conn, m - H, m + 5 * H)) == 2, "the hours nobody was counting are not written as noughts"
        # A counts file replaced (a restore) starts again and never goes negative.
        b.db.unlink()
        b.count("visit", n=1, at=m + 4 * H + 100)
        assert b.close(m + 5 * H + 1)["visits"] == 1


def test_the_line_goes_to_the_desks_phones_once_an_hour_and_to_nobody_elses():
    with Box() as b:
        b.phone(b.owner)
        b.phone(b.other)
        b.go(T + 5)
        b.count("visit", "home", "instagram", n=40)
        b.count("visit", "home", "direct", "member", n=11)
        b.count("person", "new", "instagram", n=38)
        b.count("person", "hour", "direct", "member", n=4)
        b.count("person", "in", "direct", "member", n=4)
        b.login(T + 60)
        b.user("new@example.com", T + 90)
        assert b.go(T + H + 30) == 1
        assert b.go(T + H + 90) == 0, "once"
        rows = b.queued()
        assert len(rows) == 1 and rows[0][0] == f"owner:hour:{int(T)}" and rows[0][1] == PA.HOURLY, rows
        title, body = rows[0][2], rows[0][3]
        assert title == "3–4 PM: 42 people on Qellys Book", title
        assert body == ("51 visits · 4 signed in (1 just logged in) · 1 new account. From Instagram 40, direct 11. "
                        "Today: 38 people, 51 visits"), body
        assert rows[0][4] == "/#owner" and len(body) <= OH.BODY_MAX and rows[0][5] == 55 * 60
        assert b.queued(b.other) == [], "a reader's phone never hears the site's numbers"
        # The next replaces it: a day of them never pushes the owner's own alerts out of the queue.
        PM.tell(b.conn, b.owner, "bet:1", PA.ACCOUNT, "t", "b", "/", now=T + H + 200)
        assert b.go(T + 2 * H + 30) == 1
        assert [r[0] for r in b.queued()] == ["bet:1", f"owner:hour:{int(T + H)}"]
        assert b.queued()[1][2] == "4–5 PM: 0 people on Qellys Book"
        OD.set_prefs({"hourly": False})
        assert b.go(T + 3 * H + 30) == 0 and len(OH.rows(b.conn, T, T + 9 * H)) == 3, "off: still kept for the desk"


def test_just_after_midnight_the_day_that_ended_is_given_whole():
    with Box() as b:
        b.phone(b.owner)
        eleven = T + 8 * H                                    # 11 PM Eastern
        b.go(eleven + 5)
        b.count("visit", n=3, at=eleven + 60)
        assert b.go(eleven + H + 20) == 1
        title, body = b.queued()[0][2:4]
        assert title.startswith("11 PM–12 AM: 3 visits"), title
        assert "The whole day: 0 people, 3 visits" in body, body


def test_through_the_night_or_one_line_for_it():
    with Box() as b:
        b.phone(b.owner)
        ten = T + 7 * H                                       # 10 PM Eastern; quiet from eleven to nine
        assert b.go(ten + 5) == 0
        assert b.go(ten + H + 5) == 1
        b.count("visit", n=2, at=ten + H + 60)
        assert b.go(ten + 2 * H + 5) == 1, "every hour, the night's too"
        OD.set_prefs({"hourly_night": False})
        b.count("visit", n=5, at=ten + 3 * H - 60)
        assert [b.go(ten + k * H + 5) for k in range(3, 11)] == [0] * 8, "paused overnight"
        assert b.go(ten + 11 * H + 5) == 1, "nine in the morning"
        title, body = b.queued()[-1][2:4]
        assert title == "Overnight, 11 PM to 9 AM: 7 visits", title
        assert body.startswith("7 visits · 0 logged in") and "Busiest 12–1 AM, 5 visits" in body, body
        assert b.go(ten + 12 * H + 5) == 1 and b.queued()[-1][2].startswith("9–10 AM:"), "then the hours again"
    assert PA.HOURLY not in PM.HELD, "the night's lines are not held to the morning one by one"


def test_it_uses_up_none_of_the_days_alerts_and_is_not_counted_as_one():
    with Box() as b:
        b.phone(b.owner)
        knocks = []
        send = lambda now: PM.flush(b.conn, knock=lambda e, k, topic="": knocks.append(topic) or 201,  # noqa: E731
                                    vapid={"k": 1}, apns_cfg={}, now=now)
        for k in range(20):
            PM.tell(b.conn, b.owner, f"owner:hour:{k}", PA.HOURLY, "t", "b", "/#owner", now=T + k)
            send(T + k)
        assert len(knocks) == 20
        day_n = lambda: b.conn.execute("SELECT day_n FROM push_subs").fetchone()[0] or 0  # noqa: E731
        assert day_n() == 0, "twenty hours of it leave the day's alerts untouched"
        PM.tell(b.conn, b.owner, "x", PA.ACCOUNT, "t", "b", "/", now=T + 30)
        send(T + 30)
        assert day_n() == 1
        today = PA.eastern_day(T)
        b.conn.execute("UPDATE push_subs SET day = ?, day_n = 99", (today,))
        PM.tell(b.conn, b.owner, "owner:hour:99", PA.HOURLY, "t", "b", "/#owner", now=T + 40)
        assert send(T + 40)["sent"] == 1, "and a day whose alerts are used up still hears it"
        sent = sqlite3.connect(b.db).execute("SELECT page, SUM(n) FROM counts WHERE event = 'push_sent' GROUP BY page").fetchall()
        assert sent == [("account", 1)], sent


def test_the_iphone_app_hears_it_past_a_full_day_and_the_days_room_goes_to_the_rest():
    with Box() as b:
        b.phone(b.owner, "ios", "apns")
        got = []
        PM.tell(b.conn, b.owner, "x", PA.ACCOUNT, "t", "b", "/", now=T)
        PM.tell(b.conn, b.owner, "owner:hour:1", PA.HOURLY, "t", "b", "/#owner", now=T)
        PM.flush(b.conn, apns=lambda e, m, c: got.append(m["id"]) or 200, vapid={"k": 1}, apns_cfg={"x": 1}, now=T)
        assert sorted(got) == ["owner:hour:1", "x"]
        assert b.conn.execute("SELECT day_n FROM push_subs").fetchone()[0] == 1


def test_a_rush_the_site_could_not_carry_is_said_and_not_read_as_a_quiet_hour():
    """People turned away at the door are in no count, so a video that brought more than the site could answer read as
    a quiet hour, and nobody was told (the traffic review, 23 December 2026)."""
    import socket

    import server as S
    from engine import owneralerts as OA
    OH._BUSY.clear()
    srv = S.BoundedHTTPServer(("127.0.0.1", 0), S.Handler)
    held = 0
    try:
        while srv._slots.acquire(blocking=False):
            held += 1
        for _ in range(3):
            a, b = socket.socketpair()
            srv.process_request(a, ("127.0.0.1", 1))
            assert b" 503 " in b.recv(400).split(b"\r\n")[0], "told, and to come back"
            b.close()
        now = OH.time.time()
        assert srv.shed == 3 and OH.busy(now - 60, now + 1) == 3
        assert OD.health(now)["busy"] == 3
    finally:
        for _ in range(held):
            srv._slots.release()
        srv.server_close()
        OH._BUSY.clear()
    try:
        with Box() as b:
            b.phone(b.owner)
            b.go(T + 5)
            b.count("visit", n=6)
            for k in range(1200):
                OH.turned_away(T + 100 + k % 7)
            assert OH.desk(b.conn, T + 900, b.db, b.sec)["today"]["busy"] == 1200, "on the desk as it happens"
            b.go(T + H + 30)
            assert "too busy for 1,200 requests" in b.queued()[0][3], b.queued()[0]
            b.go(T + 2 * H + 30)
            assert "busy" not in b.queued()[0][3], "that hour's, once"
        OH.turned_away(T + 3 * 86400)
        assert len(OH._BUSY) == 1, "two days kept, no more"
    finally:
        OH._BUSY.clear()
    keys = lambda n: [p["key"] for p in OA.problems({"busy": n}, now=T)]  # noqa: E731
    assert "busy" in keys(OA.BUSY_N) and "busy" not in keys(OA.BUSY_N - 1) and "busy" not in keys(None)


def test_a_long_line_drops_whole_parts_and_never_a_number():
    row = dict({c: 1234567 for c in OH.COLS}, hour=T, since=T, until=T + H,
               src={s: [1234567, 1] for s in AN.SOURCES})
    title, body = OH.words(row, dict(row, word="Today"))
    assert len(body) <= OH.BODY_MAX and body.endswith("too busy for 1,234,567 requests"), body
    row["busy"] = 0
    title, body = OH.words(row, dict(row, word="Today"))
    assert len(body) <= OH.BODY_MAX and body.endswith("Today: 1,234,567 people, 1,234,567 visits"), body
    assert OH.sources_line({"x": [2, 0], "direct": [9, 1], "": [5, 5], "search": [0, 4]}) == "direct 9, X 2"


def test_the_desk_draws_the_day_and_says_what_was_not_counted():
    with Box() as b:
        OH.ensure_tables(b.conn)
        d = OD.desk(b.conn, sqlite3.connect(":memory:"), T)["hours"]
        assert len(d["hours"]) == 24 and all(h.get("none") for h in d["hours"]) and d["live"] is None, d
        assert d["phone"] is False and d["on"] is True
        b.close(T + 5)
        b.count("visit", n=4)
        b.close(T + H + 5)
        b.count("visit", n=2)
        b.phone(b.owner)
        d = OH.desk(b.conn, T + H + 900, b.db, b.sec)
        assert d["hours"][-1]["visits"] == 4 and d["hours"][-2].get("none") is True and d["hours"][-1]["span"] == "3–4 PM"
        assert d["live"]["visits"] == 2 and d["today"]["visits"] == 6 and d["phone"] is True
        assert d["yesterday_kept"] == 0


def test_what_is_kept_is_totals_and_only_for_its_days():
    with Box() as b:
        b.close(T - 40 * 86400)
        b.close(T - 40 * 86400 + H)
        assert len(OH.rows(b.conn, 0, T)) == 1
        b.close(T)
        assert [r["hour"] for r in OH.rows(b.conn, 0, T + H)] == [T - H], "35 days, then gone"
        cols = [r[1] for r in b.conn.execute("PRAGMA table_info(desk_hours)")]
        assert cols == ["hour", "since", "until", *OH.COLS, "src"], "no column could name a person"
    priv = READ("web", "privacy.html")
    assert "<code>desk_hours</code>" in priv and "as hourly and daily totals only" in priv and "Kept 35 days." in priv
    assert OH.KEEP_DAYS == 35 and "the last hour and day this\n      browser was counted" in priv


def test_the_minutes_pass_runs_it_with_or_without_a_phone():
    src = READ("engine", "pushmine.py")
    run = src[src.index("def run_once("):]
    assert run.index("_oh.hour_pass(conn, now=t)") < run.index('return {"messages": 0}'), \
        "the desk keeps its hours whether or not anybody has a phone with alerts on"
    with Box() as b:
        path = b.d / "accounts.db"
        for at in (T + 5, T + H + 5):
            PM.run_once(connect=lambda: A.connect(path), now=at, log=lambda *_: None)
        assert [r["hour"] for r in OH.rows(b.conn, T, T + H)] == [T]


def test_somebody_here_as_the_hour_turns_is_one_person_in_each_hour():
    """23 December 2026: every page left open says it is here within a minute of the turn, and the hour was closed at
    the next look, so 100 people watching at four were 159 in the hour before and 41 in their own."""
    with Box() as b:
        b.phone(b.owner)
        b.go(T + 5)
        b.count("person", "new", "instagram", n=100, at=T + 1800)
        b.count("visit", "home", "instagram", n=100, at=T + 1800)
        b.count("person", "hour", "instagram", n=59, at=T + H + 20)      # their own word, before the pass looks
        assert b.go(T + H + 40) == 1
        assert b.queued()[-1][2].startswith("3–4 PM: 100 people") and "Today: 100 people, 100 visits" in b.queued()[-1][3]
        b.count("person", "hour", "instagram", n=41, at=T + H + 50)
        assert b.go(T + 2 * H + 40) == 1
        assert b.queued()[-1][2].startswith("4–5 PM: 100 people"), b.queued()[-1][2]
        # Eastern midnight, where the word is "new": the day that ended keeps its own.
        late = T + 8 * H
        b.go(late + 5)
        b.count("person", "new", "x", n=20, at=late + 60)
        b.count("person", "new", "x", n=12, at=late + H + 10)
        b.go(late + H + 40)
        assert "The whole day: 120 people" in b.queued()[-1][3], b.queued()[-1][3]
        b.go(late + 2 * H + 40)
        assert b.queued()[-1][2].startswith("12–1 AM: 12 people") and "Today: 12 people" in b.queued()[-1][3], b.queued()[-1][2:4]
    # A site started again with nothing in memory measures from its next look, as before.
    AN._EDGE.clear()
    assert AN.edge(T) is None


def test_the_hour_that_runs_up_to_the_quiet_ones_is_told_as_they_begin():
    """23 December 2026: with the night paused, 10 to 11 PM was skipped at eleven and was in no morning line."""
    with Box() as b:
        b.phone(b.owner)
        OD.set_prefs({"hourly_night": False})
        ten = T + 7 * H
        b.go(ten + 5)
        b.count("visit", n=120, at=ten + 60)
        assert b.go(ten + H + 5) == 1 and b.queued()[-1][2].startswith("10–11 PM: 120 visits"), b.queued()
        b.count("person", "in", "direct", "member", n=3, at=ten + H + 60)
        assert [b.go(ten + k * H + 5) for k in range(2, 11)] == [0] * 9
        b.go(ten + 11 * H + 5)
        assert b.queued()[-1][2] == "Overnight, 11 PM to 9 AM: 0 visits", b.queued()[-1][2]
        assert "signed in" not in b.queued()[-1][3], "the same three in five hours are not fifteen"


def test_the_hourly_line_hides_no_other_alert():
    """23 December 2026: a web phone's knock has no words and was answered with the newest message, so the nine o'clock
    line covered the morning summary and every alert held overnight, all of them marked sent."""
    with Box() as b:
        b.phone(b.owner)
        was, PA.LATEST = PA.LATEST, b.d / "latest.json"
        PA._SHOWN.clear(), PA._OWED.clear()
        phone, shown = b.conn.execute("SELECT endpoint FROM push_subs").fetchone()[0], []

        def minute(at):
            """One pass, each knock answered as the server answers the phone."""
            def knock(e, _k, topic=""):
                sub = PA.subscription(b.conn, e)
                shown.append(PA.latest_for(sub, now=at, mine=PM.mine(b.conn, b.owner, at), phone=e)["tag"])
                return 201
            shown.clear()
            PM.flush(b.conn, knock=knock, vapid={"k": 1}, apns_cfg={}, now=at)
            return list(shown)
        try:
            three = T + 12 * H                                # 3 AM Eastern
            PM.tell(b.conn, b.owner, "owner:disk", PA.ACCOUNT, "Disk", "b", "/", now=three)
            PM.tell(b.conn, b.owner, "owner:hour:3", PA.HOURLY, "3 AM", "b", "/#owner", now=three - 1)
            assert minute(three) == ["owner:hour:3"], "at night: the hour's line, not the one that waits for the morning"
            nine = T + 18 * H
            PM.tell(b.conn, b.owner, "owner:morning", PA.ACCOUNT, "Yesterday", "b", "/", now=nine - 3000)
            PM.tell(b.conn, b.owner, "owner:hour:9", PA.HOURLY, "9 AM", "b", "/#owner", now=nine - 1)
            assert sorted(minute(nine)) == ["owner:disk", "owner:hour:9", "owner:morning"], shown
            assert minute(nine + 60) == [], "each once"
            # One that is newer than the hourly line does not take its place either.
            PM.tell(b.conn, b.owner, "bet:1", PA.ACCOUNT, "t", "b", "/", now=nine + H)
            PM.tell(b.conn, b.owner, "owner:hour:10", PA.HOURLY, "10 AM", "b", "/#owner", now=nine + H - 1)
            assert sorted(minute(nine + H)) == ["bet:1", "owner:hour:10"], shown
            assert PA.latest_for(PA.subscription(b.conn, phone), now=nine + H, phone=phone,
                                 mine=PM.mine(b.conn, b.owner, nine + H))["tag"] == "bet:1", "all seen: the newest"
            # What it saw before a restart, or while no hourly line was about, takes no other's place at nine.
            b.conn.execute("UPDATE push_subs SET topics = 'posted,settled,bets'")
            for forget in (True, False):
                held = nine + 24 * H - 9.5 * H + (0 if forget else 24 * H)           # half past eleven at night
                PM.tell(b.conn, b.owner, f"owner:grading:{forget}", PA.ACCOUNT, "Grading stopped", "b", "/", now=held)
                PM.tell(b.conn, b.owner, f"won:{forget}", "bets", "Won", "b", "/", ttl="settled", now=held + 3.5 * H)
                if forget:
                    PM.tell(b.conn, b.owner, "owner:hour:3am", PA.HOURLY, "3 AM", "b", "/#owner", now=held + 3.5 * H - 1)
                assert f"won:{forget}" in minute(held + 3.5 * H), shown
                if forget:
                    PA._SHOWN.clear(), PA._OWED.clear()
                else:
                    b.conn.execute("DELETE FROM push_mine WHERE id LIKE 'owner:hour:%'")
                PM.tell(b.conn, b.owner, f"owner:hour:9:{forget}", PA.HOURLY, "9 AM", "b", "/#owner", now=held + 9.5 * H - 1)
                assert sorted(minute(held + 9.5 * H)) == [f"owner:grading:{forget}", f"owner:hour:9:{forget}"], (forget, shown)
            # Nor does the site's own alert, knocked for a moment before.
            late = nine + 72 * H
            PM.tell(b.conn, b.owner, "owner:stale", PA.ACCOUNT, "A board is stale", "b", "/", now=late - 5 * H)
            PM.tell(b.conn, b.owner, "owner:hour:late", PA.HOURLY, "9 AM", "b", "/#owner", now=late - 1)
            PA._save(PA.LATEST, {"messages": [{"id": "settled:x", "kind": "settled", "title": "Last night", "body": "b",
                                               "url": "/", "at": int(late) + 1}]})
            PA._SHOWN.clear()
            assert sorted(minute(late + 2)) == ["owner:hour:late", "owner:stale"], shown
            # A knock the phone never asked about takes nobody's place later. The site's alerts are sent by the chores'
            # process (launch._lane_child): this one hears of no knock, only that the phone asks.
            def ask(at):
                return PA.latest_for(PA.subscription(b.conn, phone), now=at, mine=PM.mine(b.conn, b.owner, at), phone=phone)["tag"]
            PA.owe(phone, ["owner:stale"], late + 60, desk=True)
            PA._save(PA.LATEST, {"messages": [{"id": f"settled:{n}", "kind": "settled", "title": "Last night", "body": "b",
                                               "url": "/", "at": int(late) + at} for n, at in (("x", 1), ("y", 300))]})
            assert [ask(late + 301), ask(late + 302)] == ["settled:y", "owner:stale"], "then the one it still waited for"
            # Nor does one it was shown in the night, when the last hourly line had left the queue.
            PM.tell(b.conn, b.owner, "won:late", "bets", "Won", "b", "/", ttl="settled", now=late + 3 * H)
            assert minute(late + 3 * H) == ["won:late"], shown
            PM.tell(b.conn, b.owner, "owner:hour:later", PA.HOURLY, "3 PM", "b", "/#owner", now=late + 6 * H - 2)
            PA._save(PA.LATEST, {"messages": [{"id": "settled:z", "kind": "settled", "title": "Last night", "body": "b",
                                               "url": "/", "at": int(late + 6 * H) - 1}]})
            assert ask(late + 6 * H) == "settled:z", "its knock came before the hour's own"
            assert minute(late + 6 * H + 1) == ["owner:hour:later"], "each once"
            PA.LATEST.unlink()
            # A reader's phone is knocked once and shown the newest, as it always was.
            b.phone(b.other)
            for k in (1, 2):
                PM.tell(b.conn, b.other, f"mine:{k}", PA.ACCOUNT, "t", "b", "/", now=nine + H + k)
            knocks = []
            PM.flush(b.conn, knock=lambda e, k, topic="": knocks.append(topic) or 201, vapid={"k": 1}, apns_cfg={}, now=nine + H + 9)
            assert knocks == ["mine-2"] and list(PA._OWED) == list(PA._SHOWN) == [phone], (knocks, PA._OWED)
        finally:
            PA.LATEST = was
    assert 'phone=endpoint if sub else ""' in READ("server.py")


def _node(body):
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return None
    an = APP[APP.index("const AN_QUEUE_MAX"):APP.index("// A tap on a marked link (data-an=")]
    fns = APP[APP.index("function anSend("):APP.index("/* ============================================================\n   ACCOUNTS — one name")]
    day = APP[APP.index("function etToday("):]
    js = """
    const store = {}; let blocked = false, now = 0;
    const bag = { getItem: (k) => { if (blocked) throw new Error("no"); return k in store ? store[k] : null; },
                  setItem: (k, v) => { if (blocked) throw new Error("no"); store[k] = v; } };
    const localStorage = bag, sessionStorage = { getItem: () => null, setItem() {} };
    const RealDate = Date; class FakeDate extends RealDate { constructor(...a) { super(...(a.length ? a : [now])); } }
    globalThis.Date = FakeDate;
    const location = { search: "", hostname: "qellysbook.com" }, document = { referrer: "" };
    const nav = { userAgent: "" };
    Object.defineProperty(globalThis, "navigator", { value: nav, configurable: true });
    const history = {}; let _pwStatus = null; const state = { view: "home", sport: "nfl" }; const sent = [];
    const fetch = (u, o) => { sent.push(JSON.parse(o.body)); return Promise.resolve(); };
    """ + day[:day.index("\n}\n") + 3] + an + fns + "\nconst out = (() => {" + body + "})();\nconsole.log(JSON.stringify(out));"
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def test_the_page_says_first_this_hour_once_an_hour_a_browser():
    got = _node("""
      const at = (iso) => { now = RealDate.parse(iso); anPerson(); };
      const said = () => sent.splice(0).map((x) => `${x.e}:${x.page}`);
      const r = [];
      at("2026-12-23T20:01:00Z"); r.push(said());                  // the server has not said whether it counts
      _pwStatus = { analytics: false }; at("2026-12-23T20:02:00Z"); r.push(said());
      _pwStatus = { analytics: true }; at("2026-12-23T20:03:00Z"); r.push(said());
      at("2026-12-23T20:59:00Z"); r.push(said());
      at("2026-12-23T21:00:00Z"); r.push(said());
      at("2026-12-24T01:00:00Z"); r.push(said());                  // 8 PM Eastern: the same day there
      at("2026-12-24T05:00:00Z"); r.push(said());                  // midnight Eastern
      r.push(store["qb.on"]);
      blocked = true; at("2026-12-24T05:30:00Z"); r.push(said()); at("2026-12-24T06:30:00Z"); r.push(said());
      return r;""")
    if got is None:
        return
    assert got == [[], [], ["person:new"], [], ["person:hour"], ["person:hour"], ["person:new"],
                   "2026-12-24T05|2026-12-24", [], ["person:hour"]], got
    # Whoever a video sends arrives signed out: signing in is a word of its own, once an hour (js/here.js).
    here = READ("web", "js", "here.js")
    fn = here[here.index('  let inAt = "";'):here.index('  let last = "";')]
    got = _node("let acct = false; const acctSignedIn = () => acct;" + fn + """
      const at = (iso) => { now = RealDate.parse(iso); anPerson(); signedIn(); return sent.splice(0).map((x) => `${x.e}:${x.page}`); };
      const r = []; r.push(at("2026-12-23T20:01:00Z")); _pwStatus = { analytics: true };
      r.push(at("2026-12-23T20:02:00Z")); acct = true; r.push(at("2026-12-23T20:03:00Z"), at("2026-12-23T20:04:00Z"));
      r.push(store["qb.on"], at("2026-12-23T21:00:30Z"));
      acct = false; at("2026-12-23T22:59:00Z"); acct = true; now = RealDate.parse("2026-12-23T23:00:02Z"); signedIn();
      r.push(sent.splice(0).map((x) => x.page), at("2026-12-23T23:00:40Z"));
      blocked = true; r.push(at("2026-12-24T00:00:00Z"), at("2026-12-24T00:01:00Z"));
      return r;""")
    assert got == [[], ["person:new"], ["person:in"], [], "2026-12-23T20|2026-12-23|in", ["person:hour", "person:in"],
                   [], ["person:hour", "person:in"],                # not in the moment before the new hour's own word
                   ["person:hour", "person:in"], []], got
    for ev, page in (("person", "new"), ("person", "hour"), ("person", "in")):
        assert AN.clean(ev, page, "x", "visitor") == (ev, page, "x", "visitor")
    assert 'setInterval(() => { if (document.visibilityState !== "hidden") signedIn(); }, 5000);' in here, "a sign-up stays put"
    tell = here[here.index("const tell = (force) => {"):]
    assert tell.index('"hidden") return;') < tell.index("anPerson();") < tell.index("post({ tab"), "only while in front of somebody"


def test_each_network_is_counted_by_its_name():
    got = _node("""
      const at = (ref, search = "", ua = "") => { document.referrer = ref; location.search = search; nav.userAgent = ua; return anSource(); };
      return [at("https://l.instagram.com/?u=x"), at("https://t.co/abc"), at("https://x.com/a"), at("android-app://com.instagram.android/"),
        at("https://www.tiktok.com/"), at("https://m.youtube.com/watch"), at("https://www.reddit.com/r/x"), at("https://www.netflix.com/"),
        at("", "?utm_source=instagram&utm_campaign=d1"), at("", "?utm_source=IG"), at("", "?utm_source=newsletter"), at("", "?utm_source=constructor"),
        at("", "", "Mozilla/5.0 (iPhone) Mobile/15E148 Instagram 300.0.0"), at("", "", "Mozilla/5.0 (iPhone) Twitter for iPhone/10"),
        at("", "", "Mozilla/5.0 (iPhone) Safari/604"), at("https://qellysbook.com/#x")];""")
    if got is None:
        return
    assert got == ["instagram", "x", "x", "instagram", "tiktok", "youtube", "social", "referral", "instagram", "instagram",
                   "campaign", "campaign", "instagram", "x", "direct", "direct"], got
    assert set(got) <= set(AN.SOURCES)


def test_the_desk_page_draws_the_hours_and_the_switches():
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return
    src = READ("web", "js", "owner.js")
    head = src[src.index("const odN = "):src.index("/* Signups a day for two weeks")]
    card = src[src.index("const OD_SOURCES"):src.index("const OD_DID_SHOWN")] + \
        src[src.index("let _odHrsOpen"):src.index("// One of the desk's switches")]
    hour = lambda h, v: {"hour": h, "span": f"{h}", "visits": v, "people": v, "members": 1, "logins": 2, "accounts": 3}  # noqa: E731
    d = {"on": True, "phone": False, "hours": [{"hour": 1, "span": "1–2 PM", "none": True}, hour(2, 5), hour(3, 50)],
         "live": dict(hour(0, 7), since="4 PM"), "today": {"fresh": 44, "visits": 62, "src": {"instagram": [40, 30], "direct": [22, 14]}},
         "yesterday": {"fresh": 10, "visits": 12, "accounts": 1}, "yesterday_kept": 5}
    js = ("const escapeHtml = (s) => String(s).replace(/</g, '&lt;'), escapeAttr = escapeHtml;\n" + head + card +
          f"\nconst D = {json.dumps(d)};\nconsole.log(JSON.stringify([odHoursHTML(D, {{hourly: true, hourly_night: true}}),"
          "odHoursHTML(Object.assign(D, {phone: true}), {hourly: false}), odHoursHTML({error: '<b>'}, null)]));")
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    on, off, bad = json.loads(r.stdout)
    for w in ("<b>44</b><span>People today", "<b>62</b><span>Visits today", 'class="gap" title="1–2 PM: not counted"', "height:100%",
              "Since 4 PM", "Instagram</span><b>40 · 30 new", 'data-od-pref="hourly"', 'data-od-pref="hourly_night"',
              "No phone signed in to this account has alerts on", "5 of its hours were counted", "day and night"):
        assert w in on, (w, on)
    assert "Turn the hourly alert on" in off and 'data-on="0"' in off and "hourly_night" not in off and "No phone" not in off
    assert "&lt;b>" in bad and "<b>" not in bad.split("od-note")[1]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
