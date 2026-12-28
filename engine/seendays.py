"""Which days each account was here, off what the site already keeps.

The owner, 28 December 2026: "I want it to show the username or the email or whatever, so I can figure out exactly which
account that is". Beside who an account is, the desk's list says how many days it has been here, so somebody who joined
and left reads differently from somebody who is here every evening.

NOTHING NEW IS KEPT FOR IT. The days come from the dates already on an account: when it joined, when it was last here
(`users.last_seen`, moved at most once a day while signed in), when each of its sessions began, and the days it checked
in, chatted, reacted or answered the day's question (`karma_events`). A day it only looked around may be missing from
them, so the number is "at least".

Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import sqlite3

try:
    from zoneinfo import ZoneInfo
    ET = ZoneInfo("America/New_York")
except Exception:                                            # noqa: BLE001 — a box without tzdata
    ET = _dt.timezone(_dt.timedelta(hours=-5))

#: What a member does on the site that is kept with its day (engine/karma): being here is what they have in common.
HERE_KINDS = ("day", "chat_day", "react_day", "daily_q")
#: Where an account's own dates are: (its number, the time), one query each, so a table never made here is skipped.
_TIMES = ("SELECT id, created_at FROM users",
          "SELECT id, last_seen FROM users WHERE last_seen IS NOT NULL",
          "SELECT user_id, created_at FROM sessions")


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
    return out
