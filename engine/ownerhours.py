"""The site's visits, hour by hour, for its owner: kept on the desk and
pushed to the owner's phones at the top of every hour.

The owner, 23 December 2026, with daily videos about the site starting on
Instagram and X: "I want to get a notification every hour knowing how many
accounts have logged into the site per hour, how many visits".

WHERE EACH NUMBER COMES FROM. Nothing here counts anybody. The page already
sends its counts to engine/analytics, which keeps a running total a day; an
hour is the difference between two readings of those totals, so every visit
lands in exactly one hour and a restart loses none (the last reading is kept
beside the accounts, `desk_hour_mark`). The reading is the one analytics took
as the hour turned (`edge`), not the one a minute later when this looks: every
page still open says it is here in between. New accounts, trials and log-ins
are read off the tables and the log that already hold them, by their time.

  visits     a tab opened on the site (analytics' `visit`: once a tab)
  people     different browsers on the site in the hour (`person`). The
             browser remembers the last hour and day it was counted, in its
             own storage, and says "first time this hour" (page `hour`) or
             "first time today" (page `new`): the server is told nothing
             that could tell two of them apart
  signed in  browsers with an account open at some time in the hour (page
             `in`, said once an hour like the others: js/here.js). Its own
             word and not the arrival's: nearly everybody a video sends
             arrives signed out and makes the account a minute later
  new today  browsers here for the first time that day (`person`/`new`),
             which is what adds up to a day's people; each carries where the
             visit came from
  log-ins    passwords, passkeys and phone codes accepted (engine/seclog)
  accounts, trials   made and started in the hour. The owner's own accounts
             (siteowners.own_ids) are in none of these three, and an owner's
             browser tells analytics nothing (js/app.js anSend), so none of
             the hour is the owner looking at their own site
  too busy   requests turned away because every one of the server's answer
             slots was taken (server.BoundedHTTPServer says so here as it
             happens). Those people are in none of the counts above, so a
             rush the site could not carry would read as a quiet hour. Kept
             in memory: a restart forgets the hour under way's

WHAT IS KEPT. `desk_hours`: one row an hour, totals only, KEEP_DAYS days. No
account, address, browser or page is in it (Privacy Policy §2.5).

THE PUSH. One an hour, in the first minutes of the next, to every phone
signed in to an account the desk opens for (engine/siteowners), while the
desk's switch is on. It is its own kind (pushalerts.HOURLY): it goes at night
too unless the desk's "through the night" switch is off, when one line at the
end of the quiet hours says what the night brought; and it never uses up the
day's allowance of the other alerts.

Run from engine/pushmine.run_once, every minute. Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import json
import sqlite3
import time
from pathlib import Path

HOUR_S = 3600
KEEP_DAYS = 35
#: The hours the desk draws.
SHOWN_H = 24
#: What engine/analytics calls the page's "I am here" (js/app.js anPerson).
PERSON = "person"
#: A log-in that went through, as engine/seclog writes it.
LOGIN_KINDS = ("login", "passkey_login", "phone_verify")
#: The words for where a visit came from (analytics.SOURCES), in a push.
SOURCE_WORDS = {"instagram": "Instagram", "x": "X", "tiktok": "TikTok", "youtube": "YouTube", "social": "other social",
                "search": "search", "campaign": "campaign links", "referral": "other sites", "alert": "our alerts",
                "direct": "direct"}
#: The most sources one push names.
SOURCES_SAID = 4
#: The service worker shows this much of a push (web/sw.js).
BODY_MAX = 200
COLS = ("visits", "member_visits", "people", "members", "fresh", "views", "reports", "logins", "accounts", "trials", "busy")
#: The columns that are differences of analytics' running totals.
COUNTED = COLS[:7]

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS desk_hours (
    hour  INTEGER PRIMARY KEY,
    since REAL NOT NULL,
    until REAL NOT NULL,
    {', '.join(f'{c} INTEGER NOT NULL DEFAULT 0' for c in COLS)},
    src   TEXT NOT NULL DEFAULT '{{}}'
);
CREATE TABLE IF NOT EXISTS desk_hour_mark (
    id INTEGER PRIMARY KEY CHECK (id = 1), at REAL NOT NULL, day TEXT NOT NULL, totals TEXT NOT NULL
);
"""


def ensure_tables(conn) -> None:
    conn.executescript(SCHEMA)


# ---- the running totals -------------------------------------------------------------
def _utc_day(t: float) -> str:
    return _dt.datetime.fromtimestamp(t, _dt.timezone.utc).date().isoformat()


def totals(since_day: str, path=None, edge: int | None = None) -> dict:
    """analytics' totals from ``since_day`` on (its days are UTC), as
    {day: {"visits": n, ..., "src": {source: [visits, new today]}}}: as they
    stand, or as they stood when the clock hour ``edge`` began."""
    from . import analytics as AN
    p = Path(path or AN.DB_PATH)
    if not p.is_file():
        return {}
    conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5)
    try:
        rows = conn.execute(AN.HOUR_ROWS, (since_day,)).fetchall()
    finally:
        conn.close()
    # Asked after the table was read: a count that went in between has left its edge by now.
    if edge is not None:
        kept = AN.edge(edge, path)
        if kept is not None and since_day >= _utc_day(edge - (AN.EDGE_DAYS - 1) * 86400):
            rows = [r for r in kept if r[0] >= since_day]
    out: dict = {}
    for day, event, page, source, who, n in rows:
        d = out.setdefault(day, dict({c: 0 for c in COUNTED}, src={}))
        n = int(n or 0)
        inside = who in ("member", "subscriber")
        if event == "visit":
            d["visits"] += n
            d["member_visits"] += n if inside else 0
            d["src"].setdefault(source or "", [0, 0])[0] += n
        elif event == PERSON and page == "in":
            d["members"] += n if inside else 0
        elif event == PERSON and page in ("hour", "new"):
            d["people"] += n
            if page == "new":
                d["fresh"] += n
                d["src"].setdefault(source or "", [0, 0])[1] += n
        elif event == "report_view" or (event == "view" and str(page).startswith("sample_")):
            # The free report pages stand outside the app and send no visit.
            d["reports"] += n
        elif event == "view":
            d["views"] += n
    return out


def _less(now: dict, before: dict) -> dict:
    """``now`` minus ``before``; a total that fell (the counts file was
    replaced) starts again from nothing instead of going negative."""
    out = {c: now.get(c, 0) - before.get(c, 0) if now.get(c, 0) >= before.get(c, 0) else now.get(c, 0)
           for c in COUNTED}
    was = before.get("src") or {}
    out["src"] = {}
    for s, pair in (now.get("src") or {}).items():
        b = was.get(s) or [0, 0]
        d = [a - b[i] if a >= b[i] else a for i, a in enumerate(pair)]
        if any(d):
            out["src"][s] = d
    return out


def _add(a: dict, b: dict) -> dict:
    out = {c: a.get(c, 0) + b.get(c, 0) for c in COUNTED}
    out["src"] = {s: list(v) for s, v in (a.get("src") or {}).items()}
    for s, v in (b.get("src") or {}).items():
        mine = out["src"].setdefault(s, [0, 0])
        mine[0] += v[0]
        mine[1] += v[1]
    return out


def _empty() -> dict:
    return dict({c: 0 for c in COUNTED}, src={})


def _mark(conn) -> dict | None:
    r = conn.execute("SELECT at, day, totals FROM desk_hour_mark WHERE id = 1").fetchone()
    if not r:
        return None
    try:
        got = json.loads(r[2])
    except ValueError:
        got = {}
    return {"at": float(r[0]), "day": str(r[1]), "totals": got if isinstance(got, dict) else {}}


def since_mark(mark: dict, t: float, path=None, edge: int | None = None) -> tuple[dict, dict]:
    """(what the page counted since the mark, the totals of ``t``'s day): as they stand, or up to ``edge``."""
    got = totals(min(mark["day"], _utc_day(t)), path, edge)
    out = _less(got.get(mark["day"]) or _empty(), mark["totals"])
    for day, d in got.items():
        if day > mark["day"]:
            out = _add(out, d)
    return out, got.get(_utc_day(t)) or _empty()


# ---- the tables and the log that already hold the rest -------------------------------
def _login(j: dict):
    if j.get("kind") not in LOGIN_KINDS or j.get("outcome") != "ok":
        return None
    return _dt.datetime.fromisoformat(str(j["ts"])).timestamp(), str(j["kind"]), j.get("who")


def own_logins(conn, lines, a: float, b: float) -> dict:
    """{kind: how many of these log-ins in [a, b) were the owner's own}; ``lines``: (time, kind, the account's tag).

    A password's line carries its account's one-way tag (seclog.who_tag), so the owner's are known by it. A passkey's
    or a phone code's says nothing of whose it was: the owner's are the sessions their accounts began in that time
    which no password line and no new account explains, never more than there are lines of the kind."""
    from . import siteowners as SO
    from . import smsverify as SV
    out = dict.fromkeys(LOGIN_KINDS, 0)
    own = ",".join(str(i) for i in sorted(SO.own_ids(conn)))
    if not own:
        return out
    whose = {int(r[0]): (r[1], float(r[2] or 0)) for r in conn.execute(
        f"SELECT id, email, created_at FROM users WHERE id IN ({own})")}
    tags = SO.own_tags(conn)
    here = [(kind, who) for ts, kind, who in lines if a <= ts < b]
    out["login"] = sum(1 for kind, who in here if kind == "login" and who in tags)
    began = {"passkey_login": -out["login"], "phone_verify": 0}
    for uid, at in conn.execute(f"SELECT user_id, created_at FROM sessions WHERE user_id IN ({own}) AND created_at >= ? "
                                "AND created_at < ?", (a, b)):
        email, made = whose[int(uid)]
        if float(at) > made + 60:                            # the session a sign-up starts is no log-in
            began["phone_verify" if SV.is_placeholder(email) else "passkey_login"] += 1
    for kind, n in began.items():
        out[kind] = min(max(0, n), sum(1 for k, _who in here if k == kind))
    return out


def logins(a: float, b: float, path=None, conn=None) -> int:
    """The log-ins in [a, b); with the accounts to tell by (``conn``), the owner's own left out."""
    from . import ownerdesk as OD
    from . import seclog as SL
    p = Path(path or SL.path())
    got = [x for f in (p.with_suffix(p.suffix + ".1"), p) for x in OD._parsed_lines(f, _login) if a <= x[0] < b]
    return len(got) - (sum(own_logins(conn, got, a, b).values()) if conn is not None and got else 0)


def _between(conn, table: str, col: str, a: float, b: float, who: str = "user_id") -> int:
    """Rows of ``table`` whose ``col`` is in [a, b), the owner's own accounts' (by ``who``) left out."""
    from . import siteowners as SO
    try:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {col} >= ? AND {col} < ?"
                                f"{SO.but(SO.own_ids(conn), who)}", (a, b)).fetchone()[0])
    except sqlite3.Error:                                    # no such table or column on a fresh box
        return 0


#: Requests turned away, by the second. One thread writes it (the one that takes connections in).
_BUSY: dict = {}
_BUSY_KEPT_S = 2 * 86400


def turned_away(now: float | None = None) -> None:
    s = int(time.time() if now is None else now)
    if s not in _BUSY:
        for old in [k for k in _BUSY if k < s - _BUSY_KEPT_S]:
            del _BUSY[old]
    _BUSY[s] = _BUSY.get(s, 0) + 1


def busy(a: float, b: float) -> int:
    return sum(n for s, n in list(_BUSY.items()) if a <= s < b)


def _rest(conn, a: float, b: float, seclog=None) -> dict:
    return {"busy": busy(a, b), "logins": logins(a, b, seclog, conn),
            "accounts": _between(conn, "users", "created_at", a, b, "id"),
            "trials": _between(conn, "subscriptions", "started_at", a, b)}


# ---- closing an hour ------------------------------------------------------------------
def close_hour(conn, now: float | None = None, path=None, seclog=None) -> dict | None:
    """Once the clock has passed an hour, write the one that ended and return
    its row; None before then. The first look ever only takes the reading the
    next hour is measured from."""
    t = time.time() if now is None else float(now)
    ensure_tables(conn)
    this = int(t // HOUR_S) * HOUR_S
    mark = _mark(conn)
    if mark and mark["at"] >= this:
        return None
    if mark is None:
        today = _utc_day(t)
        _save_mark(conn, t, today, totals(today, path).get(today) or _empty())
        conn.commit()
        return None
    counted, standing = since_mark(mark, this, path, this)
    row = dict(counted, hour=this - HOUR_S, since=mark["at"], until=this, **_rest(conn, mark["at"], this, seclog))
    conn.execute(f"INSERT OR REPLACE INTO desk_hours (hour, since, until, {', '.join(COLS)}, src) "
                 f"VALUES (?, ?, ?{', ?' * len(COLS)}, ?)",
                 (row["hour"], row["since"], row["until"], *[row[c] for c in COLS], json.dumps(row["src"])))
    conn.execute("DELETE FROM desk_hours WHERE hour < ?", (this - KEEP_DAYS * 86400,))
    _save_mark(conn, this, _utc_day(this), standing)
    conn.commit()
    return row


def _save_mark(conn, t: float, day: str, standing: dict) -> None:
    conn.execute("INSERT OR REPLACE INTO desk_hour_mark (id, at, day, totals) VALUES (1, ?, ?, ?)",
                 (t, day, json.dumps(standing)))


def rows(conn, a: float, b: float) -> list[dict]:
    """The hours that began in [a, b), oldest first."""
    ensure_tables(conn)
    out = []
    for r in conn.execute(f"SELECT hour, since, until, {', '.join(COLS)}, src FROM desk_hours "
                          "WHERE hour >= ? AND hour < ? ORDER BY hour", (a, b)).fetchall():
        d = dict(zip(("hour", "since", "until") + COLS, r[:-1]))
        try:
            d["src"] = json.loads(r[-1])
        except ValueError:
            d["src"] = {}
        out.append(d)
    return out


def summed(hours: list[dict]) -> dict:
    out = dict({c: 0 for c in COLS}, src={})
    for h in hours:
        for c in COLS:
            out[c] += int(h.get(c) or 0)
        for s, v in (h.get("src") or {}).items():
            mine = out["src"].setdefault(s, [0, 0])
            mine[0] += v[0]
            mine[1] += v[1]
    return out


# ---- the words ---------------------------------------------------------------------------
def _n(n: int, word: str, many: str = "") -> str:
    return f"{n:,} {word if n == 1 else many or word + 's'}"


def _clock(t: float) -> str:
    from . import ownerdesk as OD
    d = _dt.datetime.fromtimestamp(t, OD.ET)
    return f"{d.hour % 12 or 12}{f':{d.minute:02d}' if d.minute else ''} {'AM' if d.hour < 12 else 'PM'}"


def span(row: dict) -> str:
    """"3–4 PM", or "1:20–4 PM" when a stopped site left more than its hour
    to one row (or a new count began inside it)."""
    a, b = float(row["hour"]), float(row["hour"]) + HOUR_S
    if abs(float(row.get("since") or a) - a) > 600:
        a = float(row["since"]) // 60 * 60
    x, y = _clock(a), _clock(b)
    return f"{x[:-3] if x[-2:] == y[-2:] else x}–{y}"


def sources_line(src: dict) -> str:
    """"Instagram 20, X 8, direct 14": the visits, the most first."""
    got = sorted(((v[0], s) for s, v in (src or {}).items() if v[0] and s), key=lambda x: (-x[0], x[1]))
    said = [f"{SOURCE_WORDS.get(s, s)} {n:,}" for n, s in got[:SOURCES_SAID]]
    rest = sum(n for n, _s in got[SOURCES_SAID:])
    return ", ".join(said + ([f"other {rest:,}"] if rest else []))


def words(row: dict, today: dict | None = None, title: str = "") -> tuple[str, str]:
    """An hour as a push says it: (title, body). Several hours, when ``title`` names them."""
    # A tab still open from before the page learned to say "person" sends
    # visits only: the visits head the line then, never "0 people".
    head = (_n(row["people"], "person", "people") if row["people"] or not row["visits"] else _n(row["visits"], "visit"))
    # Most members stay signed in for weeks, so the two are different numbers:
    # on the site with an account open, and logging in during the hour.
    parts = [_n(row["visits"], "visit"),
             f"{row['members']:,} signed in" + (f" ({row['logins']:,} just logged in)" if row["logins"] else "")
             # The same member here for five hours is in all five: log-ins add up, who was signed in does not.
             if not title else f"{row['logins']:,} logged in"]
    if row["accounts"]:
        parts.append(_n(row["accounts"], "new account"))
    if row["trials"]:
        parts.append(_n(row["trials"], "plan or trial", "plans or trials") + " started")
    if row["reports"]:
        parts.append(_n(row["reports"], "free report view"))
    if row.get("busy"):
        parts.append(f"too busy for {_n(row['busy'], 'request')}")
    body = " · ".join(parts)
    lines = [body]
    frm = sources_line(row.get("src") or {})
    if frm:
        lines.append(f"From {frm}")
    if today:
        lines.append(f"{today.get('word') or 'Today'}: {_n(today['fresh'], 'person', 'people')}, "
                     f"{_n(today['visits'], 'visit')}")
    # The service worker cuts a longer line; drop whole parts instead, the sources before the day.
    while len(". ".join(lines)) > BODY_MAX and len(lines) > 1:
        lines.pop(1)
    return title or f"{span(row)}: {head} on Qellys Book", ". ".join(lines)[:BODY_MAX]


# ---- the push ------------------------------------------------------------------------------
def _today(conn, row: dict, t: float) -> dict:
    """The day the hour belongs to (the site's, Eastern), off its closed hours: just after midnight that is the day
    that ended, whole."""
    from . import ownerdesk as OD
    m = OD.midnight(row["hour"])
    return dict(summed(rows(conn, m, row["hour"] + 1)), word="Today" if m == OD.midnight(t) else "The whole day")


def hour_pass(conn, now: float | None = None, path=None, seclog=None) -> int:
    """Close the hour if one has ended, and tell the owner's phones; how many
    were told. The row is written whoever has a phone: the desk draws it."""
    from . import ownerdesk as OD
    from . import pushalerts as PA
    from . import pushmine as PM
    from . import siteowners as SO
    t = time.time() if now is None else float(now)
    row = close_hour(conn, t, path, seclog)
    prefs = OD.prefs()
    if row is None or not prefs["hourly"]:
        return 0
    told = 0
    for uid in SO.desk_accounts(conn):
        if not PM.asked(conn, uid, PA.HOURLY):
            continue
        ended = row["hour"] + HOUR_S - 60                     # the ended hour's last minute
        # The hour that ran up to the quiet ones is told as they begin: it is in no night's line.
        asleep = not prefs["hourly_night"] and PA.quiet_for(conn, uid, ended)
        if asleep and PA.quiet_for(conn, uid, t):
            continue
        title, body = _night(conn, uid, row) if asleep else words(row, _today(conn, row, t))
        # Only the newest is worth a phone's queue (pushmine.KEEP_PER_USER):
        # a day of these must not push the owner's own alerts out of it.
        conn.execute("DELETE FROM push_mine WHERE user_id = ? AND kind = ?", (uid, PA.HOURLY))
        # A second older than whatever else this minute queued. With another
        # alert it is a knock of its own, and the phone is shown each once
        # (pushmine.flush, pushalerts.latest_for).
        told += bool(PM.tell(conn, uid, f"owner:hour:{row['hour']}", PA.HOURLY, title, body, "/#owner", now=t - 1))
    return told


def _night(conn, uid, last: dict) -> tuple[str, str]:
    """The quiet hours in one line, once they are over."""
    from . import pushalerts as PA
    night = [last]
    for h in reversed(rows(conn, last["hour"] - 24 * HOUR_S, last["hour"])):
        if not PA.quiet_for(conn, uid, h["hour"] + HOUR_S - 60):
            break
        night.insert(0, h)
    s = summed(night)
    top = max(night, key=lambda h: h["visits"])
    # Each hour's people cannot be added up (a browser here for three hours is in all three): visits can.
    s["people"] = 0
    title = f"Overnight, {_clock(night[0]['hour'])} to {_clock(last['hour'] + HOUR_S)}: {_n(s['visits'], 'visit')}"
    _t, body = words(s, None, title)
    busiest = f"Busiest {span(top)}, {_n(top['visits'], 'visit')}"
    if top["visits"] and len(body) + len(busiest) + 2 <= BODY_MAX:
        body = f"{body}. {busiest}"
    return title, body


# ---- the desk --------------------------------------------------------------------------------
def desk(conn, now: float | None = None, path=None, seclog=None) -> dict:
    """The last SHOWN_H hours (an hour with no row is a gap, not a nought), the hour under way, today and yesterday."""
    from . import analytics as AN
    from . import ownerdesk as OD
    from . import pushalerts as PA
    from . import pushmine as PM
    from . import siteowners as SO
    t = time.time() if now is None else float(now)
    this = int(t // HOUR_S) * HOUR_S
    m = OD.midnight(t)
    kept = {h["hour"]: h for h in rows(conn, this - SHOWN_H * HOUR_S, this)}
    hours = []
    for k in range(SHOWN_H, 0, -1):
        h = this - k * HOUR_S
        r = kept.get(h)
        hours.append(dict({c: r[c] for c in COLS}, hour=h, span=span(r), src=r["src"]) if r
                     else {"hour": h, "span": span({"hour": h}), "none": True})
    mark = _mark(conn)
    live = None
    if mark:
        counted, _standing = since_mark(mark, t, path)
        live = dict(counted, since=_clock(mark["at"]), **_rest(conn, mark["at"], t, seclog))
    today = summed(rows(conn, m, this) + ([live] if live else []))
    y0 = OD.midnight(m - 3600)
    uids = SO.desk_accounts(conn)
    return {"on": bool(AN.enabled()), "hours": hours, "live": live, "today": today,
            "yesterday": summed(rows(conn, y0, m)), "yesterday_kept": len(rows(conn, y0, m)),
            "phone": any(PM.asked(conn, u, PA.HOURLY) for u in uids), "words": SOURCE_WORDS}
