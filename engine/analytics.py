"""First-party product analytics: counts, never people. OFF until Ethan says yes.

Ethan's product audit, 2026-09-23, item 14: "for a company trying to grow,
you need to know: where did the subscriber come from? Which page converted
them? … Where did the trial user stop? … How many open the Record?" He
answered "Ok keep going" to building it next.

THE PROMISE THIS HAS TO KEEP. The Privacy Policy says, in bold, "We run no
analytics, no advertising, no tracking pixels and no third-party scripts."
So this ships SWITCHED OFF, the way the paywall did: `QB_ANALYTICS=1` turns
it on, and until then the page is told it is off (via /api/billing/status)
and sends nothing at all, the endpoint stores nothing, and a subscription
change counts nothing. The policy wording that goes with turning it on is
drafted in docs/AUDIT_2026-09-23.md, item 14, for Ethan to sign off; the
switch and the new wording go live together.

WHAT IS KEPT, when on: one row per (day, event, page, source, who) and a
count. No user id, no IP address, no cookie, no URL or referrer, no device,
no time finer than the day (the owner's hours, engine/ownerhours, are the
difference between two readings of these totals an hour apart: totals too). `source` is a coarse bucket the page works out
from where the visit came from (direct · search · social · referral ·
campaign); `who` is the server's own reading of the request (visitor ·
member · subscriber). Nothing here can say what one person did.

The one per-person write is `users.last_seen`, which the Privacy Policy
already lists: a signed-in visit refreshes it, at most once a day, so the
report can say what share of accounts came back after their first day and
after their first week. Before the switch it only moved at sign-in.

    python3 -m engine.analytics report        # last 7 days
    python3 -m engine.analytics report 30
"""
from __future__ import annotations

import datetime as _dt
import os
import re
import sqlite3
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("QB_ANALYTICS_DB", "").strip() or (ROOT / "data" / "analytics.db"))
ENV = "QB_ANALYTICS"

#: What the page may send. `view` carries the page's own name; `ask` is a
#: question put to Ask; `checkout_click` is the plan button, with the page
#: the reader came from before the plans.
CLIENT_EVENTS = ("visit", "view", "ask", "checkout_click",
                 # The research's list (Ethan, 2026-10-29: docs/RETENTION.md
                 # §7), as counts: an account made, a bet put in My Bets (the
                 # page column says how: by hand, from Ask, a saved slip), a
                 # game's page opened (its league, "-bet" when the reader has
                 # a bet on it), the alerts ask shown and alerts turned on
                 # (where), the app added to a home screen, the Kelly
                 # calculator used, Stripe's billing page opened, the Discord
                 # invite tapped.
                 "signup", "bet_logged", "game_view", "push_prompt", "push_on", "installed", "kelly",
                 "billing_portal", "discord",
                 # A game's page showing the reader their own bets in it
                 # (detail.js, "Your action"): the research's "sweat".
                 "sweat",
                 # The second paper's (the ESPN Playbook): "Make it yours"
                 # answered (what they are here for), a limit or break set.
                 "onboarding", "limit_set",
                 # This browser's first time here this hour ("hour") or today
                 # ("new"), or signed in this hour ("in"), by its own memory of
                 # when it last said so: people, for the owner's hours, without
                 # an identifier (engine/ownerhours).
                 "person",
                 # A live game opened as the phone's second screen (detail.js).
                 "second_screen", "sample_trial_click")
#: What only the server knows: a Stripe status change (see transition()).
SERVER_EVENTS = ("trial_started", "subscribed", "trial_converted", "canceled", "renewed",
                 # An alert that reached a phone, by its kind (the page column
                 # carries the kind): engine/pushalerts and engine/pushmine.
                 "push_sent")
EVENTS = CLIENT_EVENTS + SERVER_EVENTS
SOURCES = ("direct", "search", "social", "referral", "campaign",
           # The networks the site posts on, each by name (js/app.js AN_NETS).
           "instagram", "x", "tiktok", "youtube",
           # A visit opened by tapping one of our alerts (sw.js and the iOS
           # app add ?from=alert to the address the alert opens).
           "alert")
WHO = ("visitor", "member", "subscriber")
PAGE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
#: What a "person" may say, and nothing else is counted.
PERSON_SAYS = ("hour", "new", "in")
#: Different rows one day may hold. Everything the site's own pages can say, from every source and kind of reader, comes
#: to about 6,400 (54 pages, 23 December 2026); a page name is whatever the caller types, and one address could file a
#: quarter of a million made-up ones a day, each kept for good. Past this, a page nobody has named yet today is "other",
#: but for what only the server says and the pages the reports ask for by name.
DAY_ROWS = 10_000
OWN_PAGES = ("paywall", "sample_nfl", "sample_nfl_instagram", "sample_nfl_newsletter", "sample_nfl_partner")
#: Browsers that are nobody's: link previews, crawlers, page testers, our own
#: checks. A CUBOT is a phone.
ROBOT = re.compile(r"(?<!cu)bot|crawl|spider|headless|lighthouse|preview|facebookexternalhit|qellys-check", re.I)
#: A signed-in visit refreshes last_seen at most this often.
SEEN_EVERY_S = 20 * 3600
DAY_S = 86400

_LOCK = threading.Lock()
SCHEMA = """
CREATE TABLE IF NOT EXISTS counts (
    day    TEXT NOT NULL,
    event  TEXT NOT NULL,
    page   TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    who    TEXT NOT NULL DEFAULT '',
    n      INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day, event, page, source, who)
);
"""


def enabled() -> bool:
    return os.environ.get(ENV, "").strip() == "1"


def today() -> str:
    return _dt.datetime.now(_dt.timezone.utc).date().isoformat()


def _connect(path=None) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path or DB_PATH), timeout=5)
    conn.executescript(SCHEMA)
    return conn


_KEPT: dict = {}


def _writer(path=None) -> sqlite3.Connection:
    """The one connection counts are written through, kept open. Call with _LOCK held.

    A COUNT IS NOT WORTH FOUR WAITS ON THE DISK (23 December 2026, before the daily videos). Each one opened the file,
    checked its table, wrote and closed, and made the disk confirm four times before the next could start; on the site
    one took 67 ms, half a second at worst, and a first visit sends three. Kept open, in SQLite's write-ahead mode, a
    count waits on the disk not at all. A power cut can lose the last few; a restart loses none. The file being
    replaced under it (a restore) is seen by its own number on the disk, and the new one opened."""
    p = str(path or DB_PATH)

    def number():
        try:
            st = os.stat(p)
            return p, st.st_dev, st.st_ino
        except OSError:
            return None
    kept = _KEPT.get("conn")
    if kept and kept[0] == number():
        return kept[1]
    _drop()
    conn = sqlite3.connect(p, timeout=5, check_same_thread=False)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.executescript(SCHEMA)
    except sqlite3.Error:
        conn.close()
        raise
    _KEPT["conn"] = (number(), conn)
    return conn


def _drop() -> None:
    _NAMES.clear()
    kept = _KEPT.pop("conn", None)
    if kept:
        try:
            kept[1].close()
        except sqlite3.Error:
            pass


def clean(event: str, page: str = "", source: str = "", who: str = "") -> tuple | None:
    """The row's key, every part checked against its list, or None for an unknown event."""
    if event not in EVENTS or event == "person" and str(page or "").strip().lower() not in PERSON_SAYS:
        return None
    page = str(page or "").strip().lower()
    return (event, page if PAGE.match(page) else "", source if source in SOURCES else "",
            who if who in WHO else "")


#: The days an hour's edge is read back over: a site stopped longer than this measures from the reading it takes itself.
EDGE_DAYS = 8
_EDGE: dict = {}
#: What engine/ownerhours adds up, a row for each thing it tells apart and not one for each page: read as they stand and
#: at the hour's edge by the same words, so the two can never disagree, and a thousand rows to keep and not every one.
HOUR_ROWS = """
SELECT day, event,
       CASE WHEN event = 'person' THEN page WHEN event = 'view' AND substr(page, 1, 7) = 'sample_' THEN 'sample_'
            ELSE '' END,
       source, who, SUM(n)
FROM counts WHERE day >= ? AND event IN ('visit', 'view', 'report_view', 'person') GROUP BY 1, 2, 3, 4, 5"""
_NAMES: dict = {}


def _room(conn, path, day: str, key: tuple) -> tuple:
    """The key to count under: its own, or its event's "other" once the day is full of names. Call with _LOCK held."""
    if key[0] == "person" or key[0] in SERVER_EVENTS or key[1] in OWN_PAGES:
        return key
    if _NAMES.get("of") != (str(path or DB_PATH), day):
        _NAMES.update(of=(str(path or DB_PATH), day), keys={tuple(r) for r in conn.execute(
            "SELECT event, page, source, who FROM counts WHERE day = ?", (day,))})
    keys = _NAMES["keys"]
    if key in keys:
        return key
    if len(keys) >= DAY_ROWS:
        return key[0], "other", key[2], key[3]
    keys.add(key)
    return key


def _edge(conn, path, t: float) -> None:
    """The totals as they stood when this clock hour began, read before its first count goes in. Call with _LOCK held.

    engine/ownerhours closes an hour at its next look, up to a minute late and more after a restart, and every page left
    open says it is here within a minute of the turn: 100 people watching at four were 159 in the hour before and 41 in
    their own (23 December 2026). In memory; what is on the disk still says a day and nothing finer, so after a restart
    inside that minute the hour is measured at the next look, as it always was: nothing is lost, some of it moves."""
    p, hour = str(path or DB_PATH), int(t // 3600) * 3600
    if (_EDGE.get("path"), _EDGE.get("hour")) != (p, hour):
        day = _dt.datetime.fromtimestamp(t - EDGE_DAYS * DAY_S, _dt.timezone.utc).date().isoformat()
        _EDGE.update(path=p, hour=hour, rows=conn.execute(HOUR_ROWS, (day,)).fetchall())


def edge(hour: float, path=None) -> list | None:
    """The rows as they stood when `hour` began, or None when nothing has been counted since."""
    with _LOCK:
        return _EDGE["rows"] if (_EDGE.get("path"), _EDGE.get("hour")) == (str(path or DB_PATH), hour) else None


def record(event: str, page: str = "", source: str = "", who: str = "", day: str | None = None,
           path=None, at: float | None = None) -> bool:
    """Add one to a count. False, and nothing written, while switched off or for an unknown event."""
    key = clean(event, page, source, who) if enabled() else None
    if key is None:
        return False
    try:
        with _LOCK:
            try:
                conn = _writer(path)
                _edge(conn, path, time.time() if at is None else at)
                conn.execute("INSERT INTO counts (day, event, page, source, who, n) VALUES (?,?,?,?,?,1) "
                             "ON CONFLICT(day, event, page, source, who) DO UPDATE SET n = n + 1",
                             (day or today(), *_room(conn, path, day or today(), key)))
                conn.commit()
            except (sqlite3.Error, OSError):
                _drop()                   # the next one starts with a fresh connection
                raise
    except (sqlite3.Error, OSError):
        return False                  # a lost count is never worth a failed page or payment
    return True


def transition(prev_status: str | None, prev_end, status: str | None, period_end) -> str | None:
    """The business event a subscription change is, if it is one."""
    p, s = str(prev_status or "none"), str(status or "none")
    if s == p:
        try:
            later = float(period_end) > float(prev_end) + DAY_S
        except (TypeError, ValueError):
            later = False
        return "renewed" if s == "active" and later else None
    if s == "trialing":
        return "trial_started"
    if s == "active":
        return "trial_converted" if p == "trialing" else None if p == "past_due" else "subscribed"
    if s == "canceled":
        return "canceled"
    return None


def seen(conn, user_id: int, now: float | None = None) -> bool:
    """Refresh a signed-in account's last_seen, at most once a day, while switched on."""
    if not enabled():
        return False
    t = now or time.time()
    cur = conn.execute("UPDATE users SET last_seen=? WHERE id=? AND (last_seen IS NULL OR last_seen < ?)",
                       (t, int(user_id), t - SEEN_EVERY_S))
    conn.commit()
    return cur.rowcount > 0


# ---- the report --------------------------------------------------------------------
def _rows(days: int, path=None) -> list[tuple]:
    if not Path(path or DB_PATH).exists():
        return []
    since = (_dt.datetime.now(_dt.timezone.utc).date() - _dt.timedelta(days=days - 1)).isoformat()
    conn = _connect(path)
    try:
        return conn.execute("SELECT day, event, page, source, who, n FROM counts WHERE day >= ?",
                            (since,)).fetchall()
    finally:
        conn.close()


def _pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f}%" if b else "—"


def accounts_summary(accounts_path=None, days: int = 7, now: float | None = None) -> list[str]:
    """Signups, subscriptions and who came back, from the accounts database: nothing new collected."""
    from engine import accounts as A
    p = Path(accounts_path or A.DB_PATH)
    if not p.exists():
        return ["  no accounts database here"]
    t = now or time.time()
    conn = sqlite3.connect(str(p))
    try:
        new = conn.execute("SELECT COUNT(*) FROM users WHERE created_at >= ?", (t - days * DAY_S,)).fetchone()[0]
        out = [f"  new accounts, last {days} days: {new}"]
        try:
            subs = conn.execute("SELECT status, COUNT(*) FROM subscriptions GROUP BY status "
                                "ORDER BY COUNT(*) DESC").fetchall()
        except sqlite3.Error:
            subs = []
        if subs:
            out.append("  subscriptions now: " + ", ".join(f"{s} {n}" for s, n in subs))
        for after in (1, 7, 30):
            old, back = conn.execute(
                "SELECT COUNT(*), SUM(CASE WHEN last_seen >= created_at + ? THEN 1 ELSE 0 END) "
                "FROM users WHERE created_at <= ?", (after * DAY_S, t - (after + 1) * DAY_S)).fetchone()
            out.append(f"  came back after day {after}: {back or 0} of {old} accounts at least "
                       f"{after + 1} days old ({_pct(back or 0, old)})")
    finally:
        conn.close()
    return out


def switch_line() -> str:
    """Whether it is counting, by this shell's settings when it has them,
    else by the running site's own word (engine/sitesays: a report's shell
    cannot read the service's settings, and said OFF while it counted)."""
    from engine import sitesays as SS
    on, whose = SS.switch(ENV, enabled, "analytics")
    if on is None:
        return (f"Switched on or off: can't tell from here. This shell has no {ENV} (only root reads the "
                "service's settings) and the running site did not answer.")
    said = "" if whose == SS.SHELL else f"{whose} says so; "
    return f"Switched {'ON' if on else 'OFF: nothing is being counted'} ({said}{ENV})."


def report(days: int = 7, path=None, accounts_path=None) -> str:
    rows = _rows(days, path)
    head = [f"Qellys analytics, last {days} days (UTC days). {switch_line()}"]
    by_day: dict = {}
    pages: dict = {}
    src: dict = {}
    conv: dict = {}
    alerts: dict = {}
    for day, event, page, source, _who, n in rows:
        if event == "push_sent":
            alerts[page or "?"] = alerts.get(page or "?", 0) + n
        d = by_day.setdefault(day, {})
        key = "paywall" if event == "view" and page == "paywall" else event
        d[key] = d.get(key, 0) + n
        if event == "view":
            pages[page or "?"] = pages.get(page or "?", 0) + n
        if event in ("visit", "checkout_click"):
            s = src.setdefault(source or "unknown", {"visit": 0, "checkout_click": 0})
            s[event] += n
        if event == "checkout_click":
            conv[page or "?"] = conv.get(page or "?", 0) + n
    cols = ("visit", "view", "ask", "paywall", "checkout_click", "trial_started", "subscribed",
            "trial_converted", "canceled", "renewed")
    out = head + ["", "day         " + "  ".join(f"{c[:9]:>9}" for c in cols)]
    for day in sorted(by_day):
        out.append(f"{day}  " + "  ".join(f"{by_day[day].get(c, 0):>9}" for c in cols))
    if not by_day:
        out.append("  (no counts in this window)")
    # Billing transitions have no source. Never attribute them to a browser click.
    sample = {}
    for _day, event, page, source, _who, n in rows:
        if source != "campaign" or event not in ("view", "sample_trial_click"):
            continue
        if page in OWN_PAGES[2:]:
            counts = sample.setdefault(page[len("sample_nfl_"):], [0, 0])
            counts[int(event == "sample_trial_click")] += n
    if sample:
        out += ["", "NFL sample campaign", "source          views   trial button clicks"]
        out.extend(f"{channel:<15} {views:>5}   {clicks:>5}" for channel, (views, clicks) in sorted(sample.items()))
        starts = sum(row.get("trial_started", 0) for row in by_day.values())
        out.append(f"Sitewide trial starts (unattributed)  {starts}")
    if pages:
        out += ["", "most viewed pages:"] + [f"  {p:<16}{n:>7}" for p, n in
                                            sorted(pages.items(), key=lambda kv: -kv[1])[:12]]
    if src:
        out += ["", "where visits came from:  visits  checkout clicks"]
        out += [f"  {s:<22}{v['visit']:>7}  {v['checkout_click']:>7}  ({_pct(v['checkout_click'], v['visit'])})"
                for s, v in sorted(src.items(), key=lambda kv: -kv[1]["visit"])]
    if alerts:
        sent = sum(alerts.values())
        opened = (src.get("alert") or {}).get("visit", 0)
        out += ["", f"alerts sent: {sent}; visits from tapping one: {opened} ({_pct(opened, sent)})"]
        out += [f"  {k:<16}{n:>7}" for k, n in sorted(alerts.items(), key=lambda kv: -kv[1])]
    did: dict = {}
    for _day, event, page, _source, _who, n in rows:
        if event in CLIENT_EVENTS[4:]:
            did.setdefault(event, {}).setdefault(page or "-", 0)
            did[event][page or "-"] += n
    if did:
        out += ["", "what readers did (the research's events):"]
        out += [f"  {e:<16}{sum(v.values()):>7}  " + ", ".join(f"{k} {n}" for k, n in sorted(v.items(), key=lambda kv: -kv[1])[:6])
                for e, v in sorted(did.items(), key=lambda kv: -sum(kv[1].values()))]
    if conv:
        out += ["", "the page a checkout click came from:"]
        out += [f"  {p:<16}{n:>7}" for p, n in sorted(conv.items(), key=lambda kv: -kv[1])[:8]]
    out += ["", "accounts (from the accounts database):"] + accounts_summary(accounts_path, days)
    return "\n".join(out)


if __name__ == "__main__":                              # python3 -m engine.analytics report [days]
    import sys
    if sys.argv[1:2] == ["report"]:
        print(report(int(sys.argv[2]) if len(sys.argv) > 2 else 7))
    else:
        print("usage: python3 -m engine.analytics report [days]")
