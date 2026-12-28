"""Who was here each day: the owner's strip of days, and on how many days each account has been here.

The owner, 28 December 2026: "I want a list of the account names that logged on each day, and I don't want the logons and
all that to be tracking me".

WHAT IS WRITTEN DOWN. For a signed-in member, the first and the last time each day one of our pages said it was open
(engine/whoson beats once a minute; `seen_days`). Never which page, no address, no device. Beside it one number a day,
how many members were here in all (`seen_counts`), which names nobody. Both are kept KEEP_DAYS and then dropped, all but
the very first day's number, which says when this began; a member's days go with the account and are in Download my data.

WHO IS NAMED. The Privacy Policy's §13 promises members an email before a change that affects them, so a member is
written down by name only once they were told (engine/policynotice SEENDAYS): an account made after the change, one
emailed a week ago or more, or a phone sign-in a week after it was posted. And only while they leave "Show me in Who's
on now" on: once a member turns it off they are off the card at once, and the days already written for them are deleted
within the hour. Everybody else is in the day's number and nowhere else. The owner's own accounts (engine/siteowners
own_ids) are in neither.

NOTHING UNTIL THE WORDS ARE THERE. While web/privacy.html does not name `seen_days`, what was noted in memory is
forgotten at the next pass and nothing is written (`policy_ready`). The first pass that finds them writes that day down,
and "made after the change" means from the midnight after it (`words_since`): words that go in later than planned move it
by themselves.

THE DAYS BEFORE IT, and the count beside each account in the list (engine/owneraccounts), come from what the site keeps
already: when an account joined, when it was last here (`users.last_seen`, moved at most once in twenty hours), when its
sessions began, and the days it checked in, chatted, reacted or answered the day's question (`karma_events`). A day an
account only looked around may be missing from them, so they are "at least" and the desk says so.

Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import sqlite3
import threading
import time
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
    ET = ZoneInfo("America/New_York")
except Exception:                                            # noqa: BLE001 — a box without tzdata
    ET = _dt.timezone(_dt.timedelta(hours=-5))

#: The Privacy Policy, and the words in it that say this is kept.
POLICY = Path(__file__).resolve().parent.parent / "web" / "privacy.html"
POLICY_SAYS = "<code>seen_days</code>"
#: A day is kept this long (Privacy Policy §7).
KEEP_DAYS = 90
#: The days on the desk's strip, today's the last.
SHOWN_DAYS = 14
#: Notes held between two passes at most: a pass that has stopped must not fill the memory.
MAX_NOTED = 20000
#: Every member with a day written down is asked about again this often: one who said no and left is deleted within it.
SWEEP_S = 3600

#: What a member does on the site that is kept with its day (engine/karma): being here is what they have in common.
HERE_KINDS = ("day", "chat_day", "react_day", "daily_q")
#: Where an account's own dates are: (its number, the time), one query each, so a table never made here is skipped.
_TIMES = ("SELECT id, created_at FROM users",
          "SELECT id, last_seen FROM users WHERE last_seen IS NOT NULL",
          "SELECT user_id, created_at FROM sessions")

_LOCK = threading.Lock()
_NOTED: dict = {}          # (day, account) -> [first, last], since the last pass
_OTHERS: dict = {}         # day -> {account}: here and not to be named, for the day's number alone
_SWEPT = {"at": 0.0}


def day_of(ts) -> str:
    """The site's day (Eastern) a time falls on."""
    return _dt.datetime.fromtimestamp(float(ts), ET).date().isoformat()


def known(conn) -> dict:
    """{account number: {"YYYY-MM-DD", ...}}: every day what is already kept says it was here."""
    out: dict = {}
    for sql in _TIMES:
        try:
            rows = conn.execute(sql).fetchall()
        except sqlite3.OperationalError:                     # that table was never made on this box
            continue
        for uid, ts in rows:
            if ts:
                out.setdefault(int(uid), set()).add(day_of(ts))
    try:
        rows = conn.execute(f"SELECT DISTINCT user_id, day FROM karma_events WHERE kind IN ({','.join('?' * len(HERE_KINDS))})",
                            HERE_KINDS).fetchall()
    except sqlite3.OperationalError:
        rows = []
    for uid, day in rows:
        if int(uid) in out:                                  # an account that is gone left its number, not its days
            out[int(uid)].add(str(day))
    try:
        rows = conn.execute("SELECT user_id, day FROM seen_days").fetchall()
    except sqlite3.OperationalError:
        rows = []
    for uid, day in rows:
        out.setdefault(int(uid), set()).add(str(day))
    return out


def latest(conn) -> dict:
    """{account number: the last moment anything kept says it was here}. `users.last_seen` alone moves once in twenty
    hours, so somebody here last night and again this morning would still read as last night."""
    out: dict = {}
    for sql, args in (("SELECT id, last_seen, NULL FROM users WHERE last_seen IS NOT NULL", ()),
                      ("SELECT user_id, MAX(created_at), NULL FROM sessions GROUP BY user_id", ()),
                      (f"SELECT user_id, MAX(at), day FROM karma_events WHERE kind IN ({','.join('?' * len(HERE_KINDS))}) GROUP BY user_id, day", HERE_KINDS),
                      ("SELECT user_id, MAX(last), NULL FROM seen_days GROUP BY user_id", ())):
        try:
            rows = conn.execute(sql, args).fetchall()
        except sqlite3.OperationalError:                     # that table was never made on this box
            continue
        for uid, ts, day in rows:
            if ts and day and day_of(ts) != day:             # marked later than it happened: the middle of the day it happened
                ts = _dt.datetime.combine(_dt.date.fromisoformat(str(day)), _dt.time(12), ET).timestamp()
            if ts:
                out[int(uid)] = max(out.get(int(uid), 0.0), float(ts))
    return out


# --- the record --------------------------------------------------------------
def policy_ready(path: Path | None = None) -> bool:
    try:
        return POLICY_SAYS in (path or POLICY).read_text(encoding="utf-8")
    except OSError:                                          # no policy to read: nothing is written down
        return False


def init(conn) -> None:
    conn.execute("""CREATE TABLE IF NOT EXISTS seen_days (
        day TEXT NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        first REAL NOT NULL, last REAL NOT NULL, PRIMARY KEY (day, user_id))""")
    conn.execute("CREATE TABLE IF NOT EXISTS seen_counts (day TEXT PRIMARY KEY, n INTEGER NOT NULL)")


def note(user_id, now: float | None = None) -> None:
    """A page of theirs said it is open: remembered until the minute's pass."""
    if not user_id:
        return
    t = time.time() if now is None else float(now)
    _merge({(day_of(t), int(user_id)): [t, t]})


def _merge(notes: dict) -> None:
    with _LOCK:
        for key, (first, last) in notes.items():
            was = _NOTED.get(key)
            if was:
                was[0], was[1] = min(was[0], first), max(was[1], last)
            elif len(_NOTED) < MAX_NOTED:
                _NOTED[key] = [first, last]


def clear() -> None:
    with _LOCK:
        _NOTED.clear()
        _OTHERS.clear()
        _SWEPT["at"] = 0.0


def words_since(conn) -> float:
    """The midnight after the first pass that found the words in the policy: an account made from then on read them when
    it signed up. Until that pass, the midnight after today."""
    try:
        began = conn.execute("SELECT MIN(day) FROM seen_counts").fetchone()[0]
    except sqlite3.OperationalError:                         # not made yet: nothing is written down
        began = None
    d = _dt.date.fromisoformat(began or day_of(time.time())) + _dt.timedelta(days=1)
    return _dt.datetime(d.year, d.month, d.day, tzinfo=ET).timestamp()


def nameable(conn, uids, now: float | None = None) -> set:
    """Of these members, the ones whose days may be written down: told of it, and shown in Who's on now."""
    from . import policynotice as PN
    from . import whoson as W
    return W.nameable(conn, uids, now, notice=PN.SEENDAYS)


def minute_pass(conn, now: float | None = None) -> int:
    """Write down who has been here since the last pass (engine/pushmine.run_once, every minute). How many were named.

    A day turns at midnight Eastern because each note carries the day it was made on: somebody here at 11:59 and at
    12:01 is on both days. A write that fails puts the notes back for the next pass. The day's number never goes down: a
    restart forgets who was here without a name, so it is the most that was ever counted, plus whoever comes after."""
    from . import siteowners as SO
    t = time.time() if now is None else float(now)
    with _LOCK:
        got = dict(_NOTED)
        _NOTED.clear()
    sweep = not 0 <= t - _SWEPT["at"] < SWEEP_S
    if not (got or sweep) or not policy_ready():
        return 0
    written = False
    try:
        init(conn)
        conn.execute("INSERT INTO seen_counts (day, n) SELECT ?, 0 WHERE NOT EXISTS (SELECT 1 FROM seen_counts)", (day_of(t),))
        own = SO.own_ids(conn)
        here = {k: v for k, v in got.items() if k[1] not in own}
        named = nameable(conn, {uid for _day, uid in here}, t) if here else set()
        for (day, uid), (first, last) in here.items():
            if uid in named:
                conn.execute("INSERT INTO seen_days (day, user_id, first, last) VALUES (?,?,?,?) ON CONFLICT(day, user_id) "
                             "DO UPDATE SET first = MIN(first, excluded.first), last = MAX(last, excluded.last)", (day, uid, first, last))
        with _LOCK:
            others = {d: set(s) for d, s in _OTHERS.items() if d >= day_of(t - 86400)}
        # Marked as the owner's own after it was counted: out of those days' numbers too.
        for uid in sorted(own):
            was = {d for (d,) in conn.execute("SELECT day FROM seen_days WHERE user_id = ?", (uid,))} | {d for d in others if uid in others[d]}
            conn.executemany("UPDATE seen_counts SET n = MAX(0, n - 1) WHERE day = ?", [(d,) for d in sorted(was)])
        # One who said no since, or was marked as the owner's own: what was written for them goes.
        gone = ({uid for _day, uid in here} - named) | own
        if sweep:
            kept = {int(r[0]) for r in conn.execute("SELECT DISTINCT user_id FROM seen_days")}
            gone |= kept - nameable(conn, kept, t)
        conn.executemany("DELETE FROM seen_days WHERE user_id = ?", [(u,) for u in sorted(gone)])
        for day, uid in here:
            if uid not in named:
                others.setdefault(day, set()).add(uid)
        for day in sorted({d for d, _uid in here}):
            n = len((here_on(conn, day) | others.get(day, set())) - own)
            conn.execute("INSERT INTO seen_counts (day, n) VALUES (?,?) ON CONFLICT(day) DO UPDATE SET n = MAX(n, excluded.n)", (day, n))
        old = day_of(t - KEEP_DAYS * 86400)
        conn.execute("DELETE FROM seen_days WHERE day < ?", (old,))
        conn.execute("DELETE FROM seen_counts WHERE day < ? AND day > (SELECT MIN(day) FROM seen_counts)", (old,))
        conn.commit()
        written = True
        with _LOCK:
            _OTHERS.clear()
            _OTHERS.update({d: s - own for d, s in others.items()})
        if sweep:
            _SWEPT["at"] = t
    finally:
        if not written:                                      # the caller says why; the notes wait for the next minute
            conn.rollback()
            _merge(got)
    return len({uid for _day, uid in here} & named)


def here_on(conn, day: str) -> set:
    """The accounts anything kept says were here on ``day``: `known` for one day, without reading the rest."""
    d = _dt.date.fromisoformat(day)
    start = _dt.datetime(d.year, d.month, d.day, tzinfo=ET).timestamp()
    n = d + _dt.timedelta(days=1)
    end = _dt.datetime(n.year, n.month, n.day, tzinfo=ET).timestamp()
    out: set = set()
    for sql, args in (("SELECT id FROM users WHERE created_at >= ? AND created_at < ?", (start, end)),
                      ("SELECT id FROM users WHERE last_seen >= ? AND last_seen < ?", (start, end)),
                      ("SELECT user_id FROM sessions WHERE created_at >= ? AND created_at < ?", (start, end)),
                      (f"SELECT DISTINCT user_id FROM karma_events WHERE day = ? AND kind IN ({','.join('?' * len(HERE_KINDS))}) "
                       "AND user_id IN (SELECT id FROM users)", (day,) + HERE_KINDS),
                      ("SELECT user_id FROM seen_days WHERE day = ?", (day,))):
        try:
            out |= {int(r[0]) for r in conn.execute(sql, args)}
        except sqlite3.OperationalError:                     # that table was never made on this box
            continue
    return out


def tell(conn, now: float | None = None) -> dict:
    """The email that has to go before the older accounts are named, and how far it has got: the desk's switch."""
    from . import mailer
    from . import policynotice as PN
    t = time.time() if now is None else float(now)
    subject, text, _html = PN.message(t, notice=PN.SEENDAYS)
    return dict(PN.status(conn, PN.SEENDAYS), subject=subject, text=text, mail=bool(mailer.configured()),
                since=day_of(PN._since(PN.SEENDAYS, conn)))


def desk(conn, now: float | None = None) -> dict:
    """The desk's card: the last SHOWN_DAYS days, how many members were here each day and, by name, the ones who were
    told, with their first and last time. The owner's own accounts are in none of it."""
    from . import owneraccounts as OA
    from . import siteowners as SO
    from . import socialfeed as SF
    t = time.time() if now is None else float(now)
    init(conn)
    SF.ensure_tables(conn)
    own, kept = SO.own_ids(conn), known(conn)
    today = _dt.date.fromisoformat(day_of(t))
    days = [(today - _dt.timedelta(days=i)).isoformat() for i in range(SHOWN_DAYS - 1, -1, -1)]
    counts = {d: int(n) for d, n in conn.execute("SELECT day, n FROM seen_counts WHERE day >= ?", (days[0],))}
    began = conn.execute("SELECT MIN(day) FROM seen_counts").fetchone()[0]
    rows: dict = {}
    for d, uid, first, last in conn.execute("SELECT day, user_id, first, last FROM seen_days WHERE day >= ?", (days[0],)):
        if int(uid) not in own:
            rows.setdefault(d, {})[int(uid)] = (first, last)
    named = nameable(conn, {u for r in rows.values() for u in r}, t) if rows and policy_ready() else set()
    who = {int(r["id"]): r for r in conn.execute(
        "SELECT u.id, u.email, p.handle, p.verified FROM users u LEFT JOIN feed_profiles p ON p.user_id = u.id")} if named else {}
    out = []
    for d in days:
        here = {u for u, ds in kept.items() if d in ds} - own
        people = [{"id": u, "handle": who[u]["handle"] or "", "who": OA._who(who[u]["email"]), "verified": bool(who[u]["verified"]),
                   "first": f, "last": la} for u, (f, la) in rows.get(d, {}).items() if u in named and u in who]
        people.sort(key=lambda p: (-p["last"], p["id"]))
        n = max(counts.get(d, 0), len(here))
        # The day the record began, and every day before it, are only what was kept already.
        out.append({"day": d, "n": n, "who": people, "more": max(0, n - len(people)), "partial": not began or d <= began})
    return {"on": policy_ready(), "days": out, "keep_days": KEEP_DAYS, "tell": tell(conn, t) if policy_ready() else None}
