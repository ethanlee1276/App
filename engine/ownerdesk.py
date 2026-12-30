"""The owner's desk — the business at a glance, for the site's own account.

Ethan, 2026-11-02: "deep dive and add more features and tools the Qellys book
owners account should have". Everything here was already known to the box
and printed only over ssh (engine.analytics report, engine.bugscan, the odds
plan, the record export); this gathers what an owner checks first onto one
page the Qellys_Book account can open on a phone (js/owner.js), and nobody
else can (server.py `/api/owner/desk`, the same door as Who's on now).

COUNTS AND THE BUSINESS'S OWN NUMBERS. Accounts are counts; money is counts
by plan and an estimate of the month's recurring revenue; picks are the
books' own record; health is the box's. Who's on now and the accounts name
members, under their own sections of the Privacy Policy (§2.13, §2.14).

THE OWNER IS IN NONE OF THEM (28 December 2026: "I don't want the logons and
all that to be tracking me"). Every count and list here leaves out the
owner's own accounts (`siteowners.own_ids`), whichever way they are used.

Each section is read on its own and fails on its own: a missing table, an
unreadable file or a module that raises leaves that section `{"error": ...}`
and the rest of the desk drawn.

THE SECOND PASS (Ethan, 2026-11-05: "figure out what other features we can
add to the owners desk"). What the box already kept and only printed over
ssh, or kept and never showed: how people use the site (engine/analytics'
counts: visits a day, the pages, where visits come from, which page a
checkout click came from, alerts sent and opened), the way from a visit to
paying (the month's flow, and how many of the trials that have ended are
paying), the business day by day (`desk_days`: the day's totals, written
by the push loop's owner pass), each sport's books over 7 and 30 days, the
odds credits each league spent, the backups (deploy/backup.sh's nightly
copies and its offsite leg, the weekly zip), and the security log
(engine/seclog: sign-ins, failures, the rate limit, Stripe's signatures) —
counts, and the business's own numbers, like the rest. `desk_days` holds
the day's totals and nothing about any account.

ROUND TWO (Ethan, the same day: "Yes keep going"). Who stays (each signup
week's accounts, back after their first day, here this week, paying; the
paid plans cancelled and what a paying member is worth), the emails sent
and failed (engine/mailer's log: by the part of the site that sent them,
never an address), the morning summary (yesterday in a line, pushed to the
owners' phones by engine/owneralerts.morning_pass while `prefs` says so)
and the desk's tables as spreadsheets (`export_csv`, behind the same door).
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import shutil
import sqlite3
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DAY_S = 86400
#: The site's day, as everything else here counts it.
try:
    from zoneinfo import ZoneInfo
    ET = ZoneInfo("America/New_York")
except Exception:                                            # noqa: BLE001 — a box without tzdata
    ET = _dt.timezone(_dt.timedelta(hours=-5))
#: The books, by journal category, in the order the Record page reads them.
BOOKS = (("Edge", ("main", "paper")), ("Most Likely", ("likely", "likely_live")),
         ("Long Shots", ("longshot",)), ("Pick of the Day", ("potd",)), ("Parlays", ("two_leg", "parlay")))
#: The boards whose freshness the desk reports (engine.bugscan's own list).
SIGNUP_DAYS = 14


def midnight(now: float | None = None) -> float:
    """The start of the site's day (Eastern), as epoch seconds."""
    t = _dt.datetime.fromtimestamp(time.time() if now is None else now, ET)
    return t.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def _day(now: float | None = None) -> str:
    return _dt.datetime.fromtimestamp(time.time() if now is None else now, ET).date().isoformat()


def _has(conn, table: str) -> bool:
    return bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone())


def _section(fn, *a, **k) -> dict:
    try:
        return fn(*a, **k)
    except Exception as exc:                                 # noqa: BLE001 — one section, not the desk
        return {"error": f"{type(exc).__name__}: {str(exc)[:160]}"}


# --- right now ----------------------------------------------------------------
def right_now(conn, now: float | None = None) -> dict:
    """Tabs open this minute (engine/whoson): members, visitors, pages."""
    from . import siteowners as SO
    from . import whoson as W
    own = SO.own_ids(conn)
    tabs = [v for v in W.live(now) if v["uid"] not in own]
    members = {v["uid"] for v in tabs if v["uid"]}
    return {"members": len(members), "visitors": sum(1 for v in tabs if not v["uid"]),
            "pages": len({(v["view"], v["detail"]) for v in tabs})}


# --- accounts -----------------------------------------------------------------
def accounts(conn, now: float | None = None) -> dict:
    from . import seendays as SD
    from . import siteowners as SO
    t = time.time() if now is None else float(now)
    m = midnight(t)
    own = SO.own_ids(conn)
    no = SO.but(own)
    one = lambda where, *a: conn.execute(f"SELECT COUNT(*) FROM users WHERE {where}{no}", a).fetchone()[0] or 0  # noqa: E731
    out = {"total": one("1"),
           "new_today": one("created_at >= ?", m),
           "new_7d": one("created_at >= ?", t - 7 * DAY_S),
           "new_30d": one("created_at >= ?", t - 30 * DAY_S),
           # The same people as "Who was here" and the list's "Here today", so the three never disagree.
           "seen_today": len(SD.here_on(conn, SD.day_of(t)) - own),
           "seen_7d": one("last_seen >= ?", t - 7 * DAY_S),
           "seen_30d": one("last_seen >= ?", t - 30 * DAY_S),
           "own": len(own)}
    # A day a bar, oldest first: the site's own days.
    days = []
    for k in range(SIGNUP_DAYS - 1, -1, -1):
        a = m - k * DAY_S
        days.append({"day": _day(a + 3600), "n": one("created_at >= ? AND created_at < ?", a, a + DAY_S)})
    out["signups"] = days
    # Came back: of the accounts old enough to have, how many were seen after their first day / week.
    for after, key in ((1, "back_day1"), (7, "back_week1")):
        row = conn.execute("SELECT COUNT(*), SUM(CASE WHEN last_seen >= created_at + ? THEN 1 ELSE 0 END) "
                           f"FROM users WHERE created_at <= ?{no}", (after * DAY_S, t - (after + 1) * DAY_S)).fetchone()
        out[key] = {"of": row[0] or 0, "back": row[1] or 0}
    # Every account (Ethan, 2026-11-05: "a list of all accounts on the website
    # in this section"), by who it is once the policy says so (`names`).
    # Its own guard: a list that cannot be read never takes the counts down.
    try:
        from . import owneraccounts as OA
        out["list"], out["names"] = OA.listed(conn, now=t), OA.names_ready()
    except Exception as exc:                                 # noqa: BLE001
        out["list"], out["list_error"] = [], f"{type(exc).__name__}: {exc}"
    return out


# --- money --------------------------------------------------------------------
#: A subscription started this many days ago has had its trial (three days)
#: and a day's grace; the desk asks how many of a month of those are paying.
TRIAL_DONE_DAYS = 4
COHORT_DAYS = 30


def money(conn, now: float | None = None) -> dict:
    """Who is paying, on which plan, and what that is worth a month."""
    from . import billing as B
    from . import siteowners as SO
    t = time.time() if now is None else float(now)
    if not _has(conn, "subscriptions"):
        return {"paying": 0, "trialing": 0, "cancelling": 0, "past_due": 0, "by_plan": {}, "mrr": 0.0,
                "new_7d": 0, "lapsed_30d": 0, "renewing_7d": 0, "statuses": {},
                "started_30d": {"n": 0, "paying": 0, "trialing": 0},
                "ended_trials": {"n": 0, "paying": 0, "days": COHORT_DAYS}}
    have = {r[1] for r in conn.execute("PRAGMA table_info(subscriptions)")}
    col = lambda c: c if c in have else "NULL"  # noqa: E731
    rows = conn.execute(f"SELECT status, period_end, {col('plan')} AS plan, {col('cancel_at_end')} AS cae, "
                        f"{col('started_at')} AS started, updated_at, subscription_id, {col('event_at')} AS conf, "
                        f"{col('failed_at')} AS failed, {col('disputed_at')} AS disp FROM subscriptions "
                        f"WHERE 1{SO.but(SO.own_ids(conn), 'user_id')}").fetchall()
    out = {"paying": 0, "trialing": 0, "cancelling": 0, "past_due": 0, "by_plan": {}, "mrr": 0.0,
           "new_7d": 0, "lapsed_30d": 0, "renewing_7d": 0, "statuses": {}}
    # The way to paying: subscriptions started this month and where they
    # stand, and of those started TRIAL_DONE_DAYS or more ago (their trial
    # over, a day's grace past it), how many are paying now.
    out["started_30d"] = {"n": 0, "paying": 0, "trialing": 0}
    out["ended_trials"] = {"n": 0, "paying": 0, "days": COHORT_DAYS}
    for st, end, plan, cae, started, updated, sub_id, conf, failed, disp in rows:
        status = str(st or "none").lower()
        out["statuses"][status] = out["statuses"].get(status, 0) + 1
        # A trial its member cancelled is walled at once (billing.trial_cancel_walls):
        # not a trial on the desk any more, and not a member. THE SITE'S OWN WHOLE RULE (billing.paid_now, 15
        # December 2026): a paid row nothing from Stripe has confirmed lately, or one disputed at the member's bank,
        # is walled on the site and so is no member here either.
        live = B.paid_now(status, end, t, bool(cae), started, failed_at=failed, subscription_id=sub_id,
                          confirmed_at=B.last_word(conf, updated), disputed_at=disp)
        if status == "past_due":
            out["past_due"] += 1
        if live:
            if status == "trialing":
                out["trialing"] += 1
            else:
                out["paying"] += 1
                p = B.PLANS.get(str(plan or B.DEFAULT_PLAN)) or B.PLANS[B.DEFAULT_PLAN]
                out["mrr"] += p["cents"] / 100.0 / max(1, int(p.get("months") or 1))
                key = str(plan or B.DEFAULT_PLAN)
                out["by_plan"][key] = out["by_plan"].get(key, 0) + 1
                if end and not cae and t <= float(end) <= t + 7 * DAY_S:
                    out["renewing_7d"] += 1
            if cae:
                out["cancelling"] += 1
            if started and float(started) >= t - 7 * DAY_S:
                out["new_7d"] += 1
        elif status in ("canceled", "cancelled", "unpaid", "incomplete_expired") and updated and float(updated) >= t - 30 * DAY_S:
            out["lapsed_30d"] += 1
        try:
            began = float(started) if started else None
        except (TypeError, ValueError):
            began = None
        paying_now = bool(live) and status != "trialing"
        if began is not None and began >= t - 30 * DAY_S:
            out["started_30d"]["n"] += 1
            out["started_30d"]["paying"] += paying_now
            out["started_30d"]["trialing"] += bool(live) and status == "trialing"
        if began is not None and t - (COHORT_DAYS + TRIAL_DONE_DAYS) * DAY_S <= began <= t - TRIAL_DONE_DAYS * DAY_S:
            out["ended_trials"]["n"] += 1
            out["ended_trials"]["paying"] += paying_now
    out["mrr"] = round(out["mrr"], 2)
    out["plans"] = {pid: B.PLANS[pid]["name"] for pid in B.PLAN_ORDER}
    return out


# --- the tickets waiting for a book's price ------------------------------------
#: THE DECEMBER AUDIT'S REAL PRICES (docs/QELLYS_FULL_AUDIT_PROMPT.md sections 1.2 and 5: "a way to record a real book
#: price on posted tickets"). Every posted ticket is graded at our own take price until someone writes down what a book
#: would pay for it (`parlayledger.record_quote`, until now a command on the box only); the scoreboard keeps a quoted
#: ticket's units apart from one graded at our take price, and the by-book tax table fills from the quotes. This card
#: lists the newest open tickets with no recorded price, each with its legs, so the owner can price it at FanDuel or
#: DraftKings and type the number in (POST /api/owner/quote).
TICKETS_SHOWN = 12
TICKETS_QUOTED_SHOWN = 5
#: The ticket kinds' names on the card (scoreboard.PARLAY_KINDS' sources).
TICKET_KINDS = {"game_three": "Game parlay", "game_two": "Two-leg parlay", "game_td": "Touchdown pair",
                "game_td3": "Three-leg touchdown parlay",
                "sgpx_props": "SGPX", "sgpx_td": "SGPX touchdowns", "sgpx_day_props": "SGPX of the day",
                "sgpx_day_td": "SGPX touchdowns of the day", "sgpx2_props": "Two-leg SGPX",
                "sgpx2_td": "Two-leg SGPX touchdowns"}


def _american(dec) -> int | None:
    """Decimal odds as American, or None."""
    try:
        d = float(dec)
    except (TypeError, ValueError):
        return None
    if d <= 1.0:
        return None
    return int(round((d - 1.0) * 100)) if d >= 2.0 else -int(round(100.0 / (d - 1.0)))


def tickets(lconn, now: float | None = None) -> dict:
    """``{"open": [...], "n_open", "quoted": [...], "n_quoted"}``: the newest open tickets with no book's price, each
    with its legs and our take price, and the latest priced ones with the tax the book charged. Reads only: a journal
    with no parlay tables yet answers with nothing."""
    have = {r[0] for r in lconn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "parlays" not in have or "parlay_legs" not in have:
        return {"open": [], "n_open": 0, "quoted": [], "n_quoted": 0}
    cols = {r[1] for r in lconn.execute("PRAGMA table_info(parlays)")}
    src = "COALESCE(source, 'edge')" if "source" in cols else "'edge'"

    def card(r) -> dict:
        legs = lconn.execute("SELECT player, team, market, side, line, odds FROM parlay_legs WHERE parlay_id=? "
                             "ORDER BY leg_no", (r["id"],)).fetchall()
        return {"id": r["id"], "sport": str(r["sport"] or "").lower(), "date": r["date"], "game": r["grade"] or "",
                "kind": TICKET_KINDS.get(r["src"], "Parlay"), "n_legs": r["n_legs"],
                "take": _american(r["assumed_dec"] or r["naive_product_dec"]),
                "chance": r["modeled_joint"],
                "legs": [{"player": l["player"], "team": l["team"], "market": l["market"], "side": l["side"],
                          "line": l["line"], "odds": l["odds"]} for l in legs]}

    sel = (f"SELECT id, sport, date, grade, n_legs, assumed_dec, naive_product_dec, modeled_joint, quoted_dec, book, "
           f"correlation_tax, {src} AS src FROM parlays ")
    open_rows = lconn.execute(sel + "WHERE quoted_dec IS NULL AND status='open' ORDER BY id DESC LIMIT ?",
                              (TICKETS_SHOWN,)).fetchall()
    quoted_rows = lconn.execute(sel + "WHERE quoted_dec IS NOT NULL ORDER BY id DESC LIMIT ?",
                                (TICKETS_QUOTED_SHOWN,)).fetchall()
    n_open = lconn.execute("SELECT COUNT(*) FROM parlays WHERE quoted_dec IS NULL AND status='open'").fetchone()[0]
    n_quoted = lconn.execute("SELECT COUNT(*) FROM parlays WHERE quoted_dec IS NOT NULL").fetchone()[0]
    quoted = []
    for r in quoted_rows:
        c = card(r)
        c.update({"quoted": _american(r["quoted_dec"]), "book": r["book"] or "",
                  "tax": None if r["correlation_tax"] is None else round(float(r["correlation_tax"]), 4)})
        quoted.append(c)
    return {"open": [card(r) for r in open_rows], "n_open": int(n_open or 0), "quoted": quoted,
            "n_quoted": int(n_quoted or 0)}


#: The books a price may be recorded at from the desk (the site's main books), by the key the odds feed and the
#: by-book tax table use.
QUOTE_BOOKS = {"fanduel": "FanDuel", "draftkings": "DraftKings"}


def record_ticket_price(lconn, body: dict) -> tuple:
    """``(status, payload)`` for POST /api/owner/quote: ``{"id", "price": "+450", "book": "fanduel"}`` written with
    `parlayledger.record_quote` (which refuses a price without its sign, and reopens a ticket graded at our own price
    so the settle pass grades it again at the book's)."""
    from . import parlayledger as PL
    if not isinstance(body, dict):
        return 400, {"error": "body must be a JSON object"}
    try:
        tid = int(body.get("id"))
    except (TypeError, ValueError):
        return 400, {"error": "which ticket? (id)"}
    book = str(body.get("book") or "").strip().lower()
    if book not in QUOTE_BOOKS:
        return 400, {"error": "FanDuel or DraftKings"}
    price = str(body.get("price") or "").strip().replace("−", "-")
    try:
        got = PL.record_quote(lconn, tid, price, book)
    except KeyError:
        return 404, {"error": f"no ticket {tid}"}
    except ValueError as exc:
        return 400, {"error": str(exc)}
    return 200, got


def record_refusal(lconn, body: dict, where=None) -> tuple:
    """``(status, payload)`` for POST /api/owner/refused: ``{"id", "book": "fanduel"|"draftkings", "undo": false}``,
    one posted ticket a book refused, written to engine/bookrefusals with its legs from the journal. A two-leg ticket
    names its pair, screened from the next build at that book (inside one game where its legs shared one); a longer
    one is kept and names none."""
    from . import bookrefusals as BR
    if not isinstance(body, dict):
        return 400, {"error": "body must be a JSON object"}
    try:
        tid = int(body.get("id"))
    except (TypeError, ValueError):
        return 400, {"error": "which ticket? (id)"}
    book = str(body.get("book") or "").strip().lower()
    if book not in BR.BOOKS:
        return 400, {"error": "FanDuel or DraftKings"}
    have = {r[0] for r in lconn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "parlays" not in have or "parlay_legs" not in have:
        return 404, {"error": f"no ticket {tid}"}
    t = lconn.execute("SELECT id, date, grade FROM parlays WHERE id=?", (tid,)).fetchone()
    if not t:
        return 404, {"error": f"no ticket {tid}"}
    legs = [{"player": l[0], "team": l[1], "market": l[2], "side": l[3], "line": l[4]} for l in lconn.execute(
        "SELECT player, team, market, side, line FROM parlay_legs WHERE parlay_id=? ORDER BY leg_no", (tid,))]
    if body.get("undo"):
        return 200, {"removed": BR.remove(book, legs, where)}
    clubs = {x.strip().upper() for x in str(t[2] or "").replace(" at ", "@").split("@") if x.strip()}
    one_game = len(clubs) == 2 and all(str(l["team"] or "").upper() in clubs for l in legs)
    try:
        got = BR.record(book, legs, one_game, str(t[1] or ""), where)
    except ValueError as exc:
        return 400, {"error": str(exc)}
    return 200, dict(got, book=BR.BOOKS[book], legs=len(legs), one_game=one_game)


# --- the picks ----------------------------------------------------------------
def picks(lconn, now: float | None = None, record_path: Path | None = None) -> dict:
    """Today's board by book (journaled, settled, units) and the record's headline."""
    day = _day(now)
    books = []
    # One read of the journal for every book: it has no index by day, and a read a book was five of them.
    by_cat = {c[0]: c[1:] for c in lconn.execute(
        "SELECT category, COUNT(*), SUM(status='won'), SUM(status='lost'), SUM(status='push'), SUM(status='open'), "
        "COALESCE(SUM(pnl_units), 0) FROM bets WHERE game_day=? GROUP BY category", (day,)).fetchall()}
    for name, cats in BOOKS:
        r = [sum(x or 0 for x in col) for col in zip(*(by_cat[c] for c in cats if c in by_cat))]
        if r:
            books.append({"book": name, "n": r[0], "won": r[1] or 0, "lost": r[2] or 0, "push": r[3] or 0,
                          "open": r[4] or 0, "units": round(r[5] or 0.0, 2)})
    open_all = lconn.execute("SELECT COUNT(*) FROM bets WHERE status='open'").fetchone()[0]
    out = {"day": day, "books": books, "open": open_all}
    out["record"] = _record_head(Path(record_path or ROOT / "web" / "data" / "record.json"))
    return out


_RECORD: dict = {}


def _record_head(p: Path) -> dict | None:
    """The record's headline off a file of megabytes, read again only when it changes; the headline alone is kept."""
    try:
        st = p.stat()
        key = (str(p), st.st_size, st.st_mtime)
        if _RECORD.get("key") != key:
            rec = json.loads(p.read_text(encoding="utf-8"))
            o = rec.get("overall") or {}
            ls = rec.get("longshots") or {}
            _RECORD.update(key=key, head={
                "wins": o.get("wins"), "losses": o.get("losses"), "units": o.get("net_units"),
                "roi": o.get("roi"), "since": rec.get("record_epoch"), "built": rec.get("generated_at"),
                "longshots": {"wins": ls.get("wins"), "losses": ls.get("losses"), "units": ls.get("net_units")}})
        return dict(_RECORD["head"])
    except (OSError, ValueError):
        return None


# --- the box ------------------------------------------------------------------
def _league_playing(league: str) -> bool:
    """Has the league games on its scoreboard (web/data/live_<league>.json)?"""
    try:
        got = json.loads((ROOT / "web" / "data" / f"live_{league}.json").read_text(encoding="utf-8"))
        return bool(got.get("games"))
    except (OSError, ValueError, AttributeError):
        return True                                          # unknown: judged by its age alone


#: An NFL table older than this has missed three asks running (hours): each is asked for twice a day (fetch.DEFAULT_TTL).
TABLE_LATE_H = 36
#: The odds feed is down when at least this many asks running have failed, over this many hours, the newest within the
#: hour. A lane that got no answer asks again five minutes later (oddsbudget.FAILED_PULL_RETRY_S), so an outage passes
#: both bars; one bad answer before the night and one after it do not, and at night nobody asks.
ODDS_DOWN_ASKS, ODDS_DOWN_H = 4, 2


def feeds(now: float | None = None) -> dict:
    """THE FEEDS THAT STOPPED, for `owneralerts.problems` (30 December 2026, the audit of what happens when something
    breaks). A feed that fails or changes its page is answered with its last good copy, and nothing said so: the page
    shows a price's age, the heartbeat the injury boards' and the news', nobody the NFL's own tables'. ``tables``:
    ``{what: hours since it last loaded}`` for the ones past TABLE_LATE_H while the league plays; ``injuries``: the same by
    league for ESPN's lists, at the heartbeat's own bar (livecheck.INJURY_MAX_H); ``odds``: ``{"hours",
    "why"}`` while the odds feed fails us (oddsapi.DOWN_FILE), None while it answers and when it is only the month's
    credits that are gone (the line above says that)."""
    import datetime as dt
    from . import oddsbudget as OB
    from .pipeline import nfl_season_of
    from .livecheck import INJURY_MAX_H
    from .sources import espninjuries, oddsapi
    from .sources.fetch import copy_age
    t = time.time() if now is None else float(now)
    out: dict = {"tables": {}, "odds": None, "injuries": {}}
    for league in espninjuries.LEAGUES:
        age = espninjuries.cache_age_s(league)
        if age is not None and age > INJURY_MAX_H * 3600 and _league_playing(league):
            out["injuries"][league] = round(age / 3600, 1)
    if _league_playing("nfl"):
        yr = nfl_season_of(dt.datetime.fromtimestamp(t).date().isoformat())
        for what, name in (("schedule", "games.csv"), ("player stats", f"player_stats_{yr}.csv"),
                           ("rosters", f"roster_{yr}.csv"), ("snap counts", f"snap_counts_{yr}.csv")):
            age = copy_age(name, t)
            if age is not None and age > TABLE_LATE_H * 3600:
                out["tables"][what] = round(age / 3600, 1)
    try:
        down = json.loads((oddsapi.CACHE_DIR / oddsapi.DOWN_FILE).read_text(encoding="utf-8"))
        hours, newest = (t - float(down["since"])) / 3600, t - float(down["at"])
        if int(down["asks"]) >= ODDS_DOWN_ASKS and hours >= ODDS_DOWN_H and newest < 3600 and OB.load().remaining > 0:
            out["odds"] = {"hours": round(hours, 1), "why": str(down.get("why") or "")[:120]}
    except (OSError, ValueError, TypeError, KeyError):       # no note: the feed answers
        pass
    return out


def health(now: float | None = None) -> dict:
    """The box's own state: crashes, builds, stale boards, the updater, the
    settle pass, odds credits, disk. The service journal is not read from a
    web request (journalctl can take seconds); `engine.bugscan` prints it."""
    from . import bugscan as BS
    t = time.time() if now is None else float(now)
    scan = BS.scan(24, now=t, journal=lambda hours: None)
    crashes = scan.get("crashes") or []
    # A board is stale only while its league is playing: one with no game on
    # its scoreboard (MLB in November) is resting, not broken.
    playing = _league_playing
    old_boards = scan.get("stale") or {}
    out = {"crashes": sum(g.get("n", 0) for g in crashes), "crash_kinds": len(crashes),
           "crash_top": [{"m": str(g.get("m") or "")[:120], "n": g.get("n", 0)} for g in crashes[:3]],
           "builds_warned": sorted((scan.get("builds") or {}).keys()),
           "stale": {k: v for k, v in old_boards.items() if playing(k)},
           "resting": sorted(k for k in old_boards if not playing(k)), "commit": BS.running_commit()}
    # The site's own record of what broke inside it (engine/bugscan.record_server).
    own = scan.get("server") or []
    out.update(server_errors=sum(g.get("n", 0) for g in own), server_kinds=len(own),
               server_top=[{"m": f"{g.get('type') or 'Error'}: {g.get('m') or ''}"[:140],
                            "src": str(g.get("src") or "")[:120], "n": g.get("n", 0)} for g in own[:3]])
    upd = scan.get("update") or {}
    out["update"] = {"ok": upd.get("ok"), "at": upd.get("at"), "commit": upd.get("commit"),
                     "note": str(upd.get("note") or "")[:200]} if upd else None
    # The settle pass (engine/maintenance), every five minutes while there is something to grade.
    try:
        from . import maintenance as M
        st = json.loads(Path(M.STATE_PATH).read_text(encoding="utf-8"))
        last = st.get("last_settle_ts")
        out["settled_ago_s"] = int(t - float(last)) if last else None
    except (OSError, ValueError, TypeError):
        out["settled_ago_s"] = None
    # Requests turned away in the past hour because every answer slot was taken (engine/ownerhours).
    from . import ownerhours as OH
    out["busy"] = OH.busy(t - 3600, t + 1)
    # Odds credits this month (engine/oddsbudget's pool).
    try:
        from . import oddsbudget as OB
        s = OB.load()
        out["odds"] = {"remaining": int(s.remaining), "used": int(s.used),
                       "days_left": OB.days_left_in_month(), "per_day": int(OB.daily_allowance(s))}
    except Exception:                                        # noqa: BLE001
        out["odds"] = None
    try:
        du = shutil.disk_usage(str(ROOT))
        out["disk"] = {"free_gb": round(du.free / 1e9, 1), "used_pct": round(100 * du.used / du.total, 1)}
    except OSError:
        out["disk"] = None
    # The boards, how old each is.
    ages = {}
    for league, rel in BS.BOARDS.items():
        try:
            ages[league] = round((t - os.path.getmtime(ROOT / rel)) / 3600, 1)
        except OSError:
            continue
    out["boards"] = ages
    out["odds_by"] = _section(odds_by_league, t)
    out["backups"] = _section(backups, t)
    out["feeds"] = _section(feeds, t)
    out["security"] = _section(security, t)
    out["mail"] = _section(mail, t)
    out["weekly"] = _section(weekly, t)
    return out


# --- files read again only when they change ---------------------------------------
_LINES: dict = {}


def _parsed_lines(f: Path, parse) -> list:
    """Each line of ``f`` through ``parse`` (None drops it), read again only
    when the file's size or date changes: the desk is redrawn every minute
    and these logs grow all month."""
    try:
        st = f.stat()
    except OSError:
        return []
    key = (st.st_size, st.st_mtime)
    # By the reader too: the security card and the hourly line each read the security log their own way, minute about.
    hit = _LINES.get((str(f), parse))
    if hit and hit[0] == key:
        return hit[1]
    rows = []
    try:
        with f.open(encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    got = parse(json.loads(line))
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                if got is not None:
                    rows.append(got)
    except OSError:
        return []
    _LINES[(str(f), parse)] = (key, rows)
    return rows


# --- odds credits by league -----------------------------------------------------------
def odds_by_league(now: float | None = None, path: Path | None = None) -> list:
    """Credits each league spent today and this billing month (engine/oddsplan's
    lanes: a league, the harvest, the slips), the most first."""
    from . import oddsbudget as OB
    from . import oddsplan as OP
    t = time.time() if now is None else float(now)
    rows = _parsed_lines(Path(path or OB.SPEND_LOG), _spend_row)
    today = _dt.date.fromtimestamp(t)                        # the pacer's own day (the box's clock)
    try:
        start = OP.renewal(today, OB.load())[0]
    except Exception:                                        # noqa: BLE001 — the 1st, as the plan assumes
        start = today.replace(day=1)
    month = OP.month_spend(rows, start)
    day = OP.month_spend(rows, today)
    return sorted(({"lane": k, "today": int(day.get(k, 0)), "month": int(v)} for k, v in month.items() if v),
                  key=lambda r: -r["month"])


def _spend_row(r: dict):
    return {"iso": str(r["iso"]), "kind": r.get("kind"), "sport": r.get("sport"), "credits": int(r.get("credits") or 0)}


# --- the backups ---------------------------------------------------------------------
#: The databases deploy/backup.sh copies every night, the two that cannot be
#: rebuilt first.
NIGHTLY_DBS = ("accounts", "ledger", "zeno", "history")
#: Where the nightly copies may be: QB_BACKUP_DIR when this process has it,
#: then the folder deploy/README.md step 6 gives the app user's cron
#: (outside the checkout), then backup.sh's own default beside the code
#: (root's cron). The one holding the newest copy is the one in use; a
#: folder an older setup left behind never sets off an alarm.
NIGHTLY_DIRS = (Path("/var/backups/qellys"),)
#: A nightly copy of the accounts or the journal older than this needs the owner.
NIGHTLY_LATE_H = 36
#: The newest copy of the odds history (whole, or the tables that cannot be fetched again) older than this.
HISTORY_LATE_D = 8
#: And a weekly zip (engine/maintenance) older than this.
WEEKLY_LATE_D = 9


def _newest_copy(d: Path) -> float:
    try:
        return max((f.stat().st_mtime for f in d.glob("*-*.db.gz")), default=0.0)
    except OSError:
        return 0.0


def _nightly_dir() -> Path:
    """The nightly copies' folder: of the places they may be, the one with
    the newest copy (the first that exists when none has one)."""
    env = os.environ.get("QB_BACKUP_DIR", "").strip()
    places = [Path(env)] if env else []
    places += [q for q in (*NIGHTLY_DIRS, ROOT / "backups") if q not in places]
    there = [q for q in places if q.is_dir()]
    if not there:
        return places[0]
    return max(there, key=lambda q: (_newest_copy(q), -there.index(q)))


def backups(now: float | None = None, nightly: Path | None = None, weekly: Path | None = None) -> dict:
    """How old the newest nightly copy of each database is, whether the last
    run reached the offsite copy (the note deploy/backup.sh leaves beside
    them, `last_run.json`), and the weekly zip of the small files."""
    t = time.time() if now is None else float(now)
    d = Path(nightly) if nightly else _nightly_dir()
    out = {"dbs": {}, "run": None, "weekly": None, "found": d.is_dir(), "dir": str(d)}
    if out["found"]:
        for name in NIGHTLY_DBS:
            got = []
            # History is copied whole, or, when the disk cannot hold that, as
            # the tables that cannot be fetched again (deploy/historykeep.py).
            for f in (*d.glob(f"{name}-*.db.gz"), *d.glob(f"{name}-keep-*.jsonl.gz")):
                try:
                    st = f.stat()
                except OSError:
                    continue
                got.append((st.st_mtime, st.st_size))
            if got:
                m, size = max(got)
                out["dbs"][name] = {"age_h": round((t - m) / 3600, 1), "mb": round(size / 1e6, 1), "kept": len(got)}
        # A history file here and no copy of it anywhere: never backed up.
        if "history" not in out["dbs"] and out["dbs"] and (ROOT / "data" / "history.db").exists():
            out["no_history"] = True
        try:
            run = json.loads((d / "last_run.json").read_text(encoding="utf-8"))
            out["run"] = {"age_h": round((t - float(run["at"])) / 3600, 1), "offsite": str(run.get("offsite") or "")}
            # Why a failed offsite leg failed: the tool's own last error line,
            # cleaned by the script (deploy/backup.sh note_run).
            if run.get("why"):
                out["run"]["why"] = str(run["why"])[:240]
            if run.get("missed"):
                out["run"]["missed"] = str(run["missed"])[:240]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    try:
        from . import maintenance as M
        zips = []
        for f in Path(weekly or M.BACKUP_DIR).glob("backup_*.zip"):
            st = f.stat()
            zips.append((st.st_mtime, st.st_size))
        if zips:
            m, size = max(zips)
            out["weekly"] = {"age_d": round((t - m) / DAY_S, 1), "mb": round(size / 1e6, 1), "kept": len(zips)}
    except Exception:                                        # noqa: BLE001 — the nightly half still reads
        pass
    return out


# --- sign-ins and the security log -----------------------------------------------------
#: (kind, outcome, words), in the order the desk lists them: engine/seclog's lines.
SEC_LINES = (("login", "ok", "Sign-ins"), ("login", "fail", "Failed sign-ins"),
             ("passkey_login", "ok", "Passkey sign-ins"), ("passkey_login", "fail", "Failed passkey sign-ins"),
             ("phone_verify", "ok", "Phone codes accepted"), ("phone_verify", "fail", "Phone codes refused"),
             ("signup", "ok", "Accounts made"), ("signup", "fail", "Sign-ups refused"),
             ("signup", "network_cap", "Sign-ups held: one address past 100 an hour"),
             ("account_data", "too_big", "Saved data refused as too big"),
             ("password_reset_request", "asked", "Password resets asked for"),
             ("password_reset", "ok", "Passwords reset"),
             ("password_reset_mail", "network_cap", "Reset emails held: one address past its share"),
             ("password_reset_mail", "account_cap", "Reset emails held: one account past its share that day"),
             ("password_reset_mail", "new_accounts_cap", "Reset emails held: new accounts past their share"),
             ("password_reset_mail", "daily_cap", "Reset emails held: the day’s allowance used"),
             ("password_reset_mail", "failed", "Reset emails that failed to send"),
             ("rate_limit", "blocked", "Requests slowed by the rate limit"),
             ("owner_token", "refused", "Owner doors refused"), ("founder", "refused", "Founder doors refused"),
             ("webhook", "bad_signature", "Stripe messages failing their signature"),
             ("webhook", "failed", "Stripe messages not applied (Stripe sends them again)"),
             ("webhook", "no_account", "Payments for an account that was deleted"),
             ("redeem", "refused", "Codes refused"),
             ("phone_check", "unavailable", "Phone codes the text service could not check"),
             ("account_delete", "wrong_password", "Deletes with a wrong password"))
#: WHAT A REFUSAL WAS, AND WHETHER IT IS NORMAL (28 December 2026). The owner, of this card: "Also fix these issues". It gave
#: the counts and no more, so the site turning away a typing mistake read the same as something broken. Each line now says
#: what it is, and for the ones the log knows more about, what they were (`_sec_why`).
SEC_NOTES = {
    ("login", "fail"): "A wrong email or password. Eight in a row lock that account for 15 minutes.",
    ("passkey_login", "fail"): "A passkey that did not match, or was cancelled part-way.",
    ("phone_verify", "fail"): "A code typed wrong, or after it ran out. Asking for a new one works.",
    ("phone_check", "unavailable"): "The text service did not answer, so a right code may have been refused.",
    ("signup", "fail"): "The form was sent back, and can be sent again.",
    ("signup", "network_cap"): "Too many new accounts from one address in an hour.",
    ("rate_limit", "blocked"): "Somebody asked too fast and was told to wait a minute.",
    ("owner_token", "refused"): "A page only the owner’s key opens, asked for without the right one.",
    ("founder", "refused"): "A page only the owner’s account opens, asked for by somebody else.",
    ("redeem", "refused"): "A code that did not work, typed by somebody signed in.",
    ("account_delete", "wrong_password"): "The account was kept.",
    ("webhook", "failed"): "Stripe sends each of these again until it is taken.",
    ("webhook", "no_account"): "Somebody paid after deleting their account. Refund it in Stripe: nothing here can use it.",
}
#: The rate limit's counters (server.RATE_*), in words.
RATE_WORDS = {"read": "opening pages very fast", "build": "opening pages very fast", "auth": "tries at signing in or up",
              "push": "alert settings", "calendar": "calendars and widgets", "pace": "calendars and widgets",
              "split": "calendars and widgets", "widget": "calendars and widgets", "ticket": "calendars and widgets",
              "leagueseason": "a fantasy league’s season", "leaguedesk": "a fantasy league’s desk",
              "share": "too many pages at one moment", "crypto": "coin look-ups", "wallet": "wallet look-ups",
              "explain": "questions to Ask", "ask": "questions to Ask", "track": "following bets",
              "activity": "the site’s own visit counts", "here": "the site’s own visit counts",
              "clienterror": "a page reporting its errors"}
#: The doors a key or the owner's account opens, in words.
DOOR_WORDS = {"/api/zeno/tickets": "Zeno’s page, from a browser holding an old owner key",
              "/api/zeno/import": "adding a bet to Zeno’s page", "/api/research": "the research box"}
#: STRIPE'S OWN ADDRESSES, as the networks the log keeps (engine/seclog.mask_ip): docs.stripe.com/ips, "Webhook
#: notifications". A message failing its signature from one of these is Stripe's own, signed with another secret: a second
#: webhook at Stripe for this site, or a secret that changed. From anywhere else it is a stranger's post, and turning it
#: away is what the check is for. (Nine of the twelve were read again on 29 December 2026; the three 54.187 ones could not be.)
STRIPE_NETS = frozenset(f"{a}.0/24" for a in (
    "3.18.12", "3.130.192", "13.235.14", "13.235.122", "18.211.135", "35.154.171", "52.15.183", "54.88.130",
    "54.187.174", "54.187.205", "54.187.216"))


def _sec_why(j: dict) -> str | None:
    """What one refused line was, in a few words: its counter, door, reason or answer. None where the log has no more."""
    kind, outcome = j.get("kind"), j.get("outcome")
    if (kind, outcome) == ("rate_limit", "blocked"):
        b = str(j.get("bucket") or "")
        return RATE_WORDS.get(b) or ("the site’s own visit counts" if b.startswith("event")
                                     else "game pages" if b.startswith(("game", "report")) else b.replace("_", " ") or None)
    if outcome == "refused" and kind in ("owner_token", "founder"):
        p = str(j.get("path") or "").rstrip("/")
        return DOOR_WORDS.get(p) or p or None
    if (kind, outcome) == ("redeem", "refused"):
        r = str(j.get("reason") or "")
        return ("too many tries" if r.startswith("Too many") else "used before" if "already used" in r
                else "not one of our codes" if "not valid" in r else r or None)
    if (kind, outcome) == ("signup", "fail"):
        return {409: "an email that already has an account",
                400: "the email, the password or the 21-or-older box"}.get(j.get("status"))
    if (kind, outcome) == ("login", "fail"):
        return {403: "wrong email or password", 429: "locked after eight tries"}.get(j.get("status"))
    return None
#: Failed sign-ins in the last hour that need the owner: somebody trying passwords.
SPRAY_HOUR = 50
#: Stripe messages failing their signature in a day: the webhook's secret may
#: have changed, and payments stop reaching the site until it matches.
WEBHOOK_BAD = 3


def _sec_row(j: dict):
    return (_dt.datetime.fromisoformat(str(j["ts"])).timestamp(), str(j.get("kind") or ""),
            str(j.get("outcome") or ""), j.get("net"), j.get("who"), _sec_why(j))


def _stripe(rows: list, t: float, conn=None) -> dict:
    """The messages failing Stripe's signature, whose they were, and the ones the site took (billing_events): together
    they say whether payments are reaching it. ``say``: that in words. ``needs``: whether it is the owner's to settle."""
    bad = [(ts, net) for ts, kind, outcome, net, _who, _why in rows if (kind, outcome) == ("webhook", "bad_signature")]
    theirs = [ts for ts, net in bad if net is None or net in STRIPE_NETS]        # (no address kept: cannot be ruled out)
    out = {"bad_day": sum(ts >= t - DAY_S for ts, _n in bad), "bad_week": len(bad),
           "theirs_day": sum(ts >= t - DAY_S for ts in theirs), "theirs_week": len(theirs), "ok_week": None, "ok_last_h": None}
    if conn is not None:
        try:
            n, last = conn.execute("SELECT COUNT(*), MAX(seen_at) FROM billing_events WHERE seen_at >= ?",
                                   (t - 7 * DAY_S,)).fetchone()
            out["ok_week"] = int(n or 0)
            out["ok_last_h"] = round(max(0.0, t - float(last)) / 3600, 1) if last else None
        except Exception:                                    # noqa: BLE001 — no billing table yet: nothing taken to count
            pass
    if not bad:
        return out
    out["needs"] = bool(theirs)
    if not theirs:
        out["say"] = ("None came from Stripe’s own addresses: strangers posting to the payments door, and turned away. "
                      "Nothing to do.")
    elif out["ok_week"]:
        out["say"] = (f"{len(theirs)} of the {len(bad)} came from Stripe itself, signed with a secret that isn’t this site’s, "
                      f"while {out['ok_week']} others were taken this week: payments are arriving. Most likely Stripe has a "
                      "second webhook for this site. At Stripe, open Developers, then Webhooks: the one whose deliveries fail "
                      "is the extra one, and can be removed.")
    else:
        out["say"] = (f"{len(theirs)} of the {len(bad)} came from Stripe itself and none was taken this week: the signing "
                      "secret here does not match Stripe’s. At Stripe, open Developers, then Webhooks, copy the signing "
                      "secret, and set it on the server as STRIPE_WEBHOOK_SECRET.")
    return out


def security(now: float | None = None, path: Path | None = None, conn=None) -> dict:
    """The security log's day and week as counts (engine/seclog), and what
    a password-spraying run would look like: failed sign-ins this hour and
    in the day's worst hour, and the most from one network or on one
    account — counts, never the network or the account.

    With the accounts to tell by (``conn``), what went through for the
    owner's own accounts is left out. What FAILED on one stays in: that is
    somebody at the owner's door, which is what this card is for."""
    from . import ownerhours as OH
    from . import seclog as SL
    from . import siteowners as SO
    t = time.time() if now is None else float(now)
    p = Path(path or SL.path())
    rows = [r for f in (p.with_suffix(p.suffix + ".1"), p) for r in _parsed_lines(f, _sec_row) if r[0] >= t - 7 * DAY_S]
    counts: dict = {}
    whys: dict = {}
    mine = SO.own_tags(conn) if conn is not None else set()
    for ts, kind, outcome, _net, who, why in rows:
        if who and who in mine and outcome in ("ok", "asked", "sent"):
            continue
        if why:
            w = whys.setdefault((kind, outcome), {})
            w[why] = w.get(why, 0) + 1
        c = counts.setdefault((kind, outcome), [0, 0])
        c[1] += 1
        if ts >= t - DAY_S:
            c[0] += 1
    if mine:                         # a passkey's and a phone code's lines say nothing of whose they were
        ok = [(ts, kind, who) for ts, kind, outcome, _net, who, _why in rows if outcome == "ok" and kind in OH.LOGIN_KINDS]
        for i, a in ((0, t - DAY_S), (1, t - 7 * DAY_S)):
            for kind, n in OH.own_logins(conn, ok, a, t + 1).items():
                c = counts.get((kind, "ok"))
                if c and kind != "login":
                    c[i] = max(0, c[i] - n)
    hours: dict = {}
    nets: dict = {}
    whos: dict = {}
    for ts, kind, outcome, net, who, _why in rows:
        if ts < t - DAY_S or outcome != "fail" or kind not in ("login", "passkey_login"):
            continue
        h = int((t - ts) // 3600)
        hours[h] = hours.get(h, 0) + 1
        if net:
            nets[net] = nets.get(net, 0) + 1
        if who:
            whos[who] = whos.get(who, 0) + 1
    stripe = _stripe(rows, t, conn)
    lines = []
    for k, o, words in SEC_LINES:
        if not (counts.get((k, o)) or [0, 0])[1]:
            continue
        x = {"k": words, "day": counts[(k, o)][0], "week": counts[(k, o)][1], "kind": k, "outcome": o}
        note = stripe.get("say") if (k, o) == ("webhook", "bad_signature") else SEC_NOTES.get((k, o))
        if note:
            x["note"] = note
        if whys.get((k, o)):
            x["why"] = [{"w": w, "n": n} for w, n in sorted(whys[(k, o)].items(), key=lambda a: (-a[1], a[0]))[:4]]
        lines.append(x)
    held = (counts.get(("password_reset_mail", "daily_cap"), [0, 0])[0]
            + counts.get(("password_reset_mail", "new_accounts_cap"), [0, 0])[0])
    # What on this card is the owner's to settle; the rest is the site turning a mistake or a stranger away.
    needs = [w for w, hit in (("Stripe’s messages", stripe.get("needs")),
                              ("the failed sign-ins this hour", hours.get(0, 0) >= SPRAY_HOUR),
                              ("the reset emails being held", held),
                              ("the reset emails that failed", counts.get(("password_reset_mail", "failed"), [0, 0])[0]),
                              ("the text service", counts.get(("phone_check", "unavailable"), [0, 0])[0]),
                              ("the Stripe messages not applied", counts.get(("webhook", "failed"), [0, 0])[0]),
                              ("the payment with no account", counts.get(("webhook", "no_account"), [0, 0])[0])) if hit]
    return {"lines": lines, "stripe": stripe, "needs": needs,
            "fails_hour": hours.get(0, 0), "fails_worst_hour": max(hours.values(), default=0),
            "fails_one_network": max(nets.values(), default=0), "networks_failing": len(nets),
            "fails_one_account": max(whos.values(), default=0),
            "stripe_bad_day": stripe["theirs_day"], "resets_held_day": held}


# --- how people use the site ----------------------------------------------------------
#: Visits a day for this many days; the pages, sources and events for a week;
#: the way from a visit to paying for a month.
USAGE_DAYS = 14
USAGE_WEEK = 7
FLOW_DAYS = 30
#: The month's flow, in order: engine/analytics' client and server events.
FLOW = ("visit", "signup", "checkout_click", "trial_started", "subscribed", "trial_converted", "canceled", "renewed")
#: The research's events (docs/RETENTION.md §7) the desk counts, with their words.
DID = (("signup", "Accounts made"), ("bet_logged", "Bets put in My Bets"), ("game_view", "Game pages opened"),
       ("sweat", "Game pages showing the reader's own bets"), ("push_on", "Alerts turned on"),
       ("push_prompt", "Alerts asked for"), ("installed", "Added to a home screen"), ("ask", "Questions to Ask"),
       ("kelly", "Kelly calculator used"), ("billing_portal", "Billing page opened"),
       ("discord", "Discord invite tapped"), ("onboarding", "“Make it yours” answered"),
       ("limit_set", "Limits or breaks set"), ("second_screen", "Second-screen mode"))


def usage(now: float | None = None, path: Path | None = None) -> dict:
    """engine/analytics' counts (Privacy Policy §2.5: a day, an event, a page,
    a broad source, signed in or not — no identifier) as the desk reads them.
    Its days are the server's (UTC), as the counts are kept."""
    from . import analytics as AN
    t = time.time() if now is None else float(now)
    p = Path(path or AN.DB_PATH)
    today = _dt.datetime.fromtimestamp(t, _dt.timezone.utc).date()
    ago = lambda k: (today - _dt.timedelta(days=k)).isoformat()  # noqa: E731
    out = {"on": bool(AN.enabled()), "first": None, "days": [], "pages": [], "sources": [], "checkout_from": [],
           "alerts": {"sent": 0, "opened": 0, "kinds": []}, "did": [], "flow": {}}
    if not p.is_file():
        return out
    conn = sqlite3.connect(str(p), timeout=5)
    try:
        rows = conn.execute("SELECT day, event, page, source, who, n FROM counts WHERE day >= ?",
                            (ago(FLOW_DAYS - 1),)).fetchall()
        out["first"] = conn.execute("SELECT MIN(day) FROM counts").fetchone()[0]
    finally:
        conn.close()
    by_day = {ago(k): {"day": ago(k), "visits": 0, "members": 0, "views": 0} for k in range(USAGE_DAYS - 1, -1, -1)}
    week = ago(USAGE_WEEK - 1)
    pages: dict = {}
    src: dict = {}
    conv: dict = {}
    kinds: dict = {}
    did: dict = {}
    flow: dict = {}
    did_keys = {e for e, _w in DID}
    for day, event, page, source, who, n in rows:
        n = int(n or 0)
        if event in FLOW:
            flow[event] = flow.get(event, 0) + n
        b = by_day.get(day)
        if b is not None and event == "visit":
            b["visits"] += n
            b["members"] += n if who in ("member", "subscriber") else 0
        elif b is not None and event == "view":
            b["views"] += n
        if day < week:
            continue
        if event == "view":
            pages[page or "?"] = pages.get(page or "?", 0) + n
        if event in ("visit", "checkout_click"):
            s = src.setdefault(source or "unknown", [0, 0])
            s[event == "checkout_click"] += n
        if event == "checkout_click":
            conv[page or "?"] = conv.get(page or "?", 0) + n
        if event == "push_sent":
            kinds[page or "?"] = kinds.get(page or "?", 0) + n
        if event in did_keys:
            did[event] = did.get(event, 0) + n
    top = lambda d, k: sorted(d.items(), key=lambda kv: (-kv[1], kv[0]))[:k]  # noqa: E731
    out.update({"days": list(by_day.values()), "pages": top(pages, 10),
                "sources": [{"source": k, "visits": v[0], "checkout": v[1]}
                            for k, v in sorted(src.items(), key=lambda kv: (-kv[1][0], kv[0]))],
                "checkout_from": top(conv, 6),
                "alerts": {"sent": sum(kinds.values()), "opened": (src.get("alert") or [0, 0])[0], "kinds": top(kinds, 8)},
                "did": [{"event": e, "k": w, "n": did[e]} for e, w in DID if did.get(e)], "flow": flow})
    return out


# --- each sport --------------------------------------------------------------------------
SPORT_DAYS = 30


def sports(lconn, now: float | None = None) -> list:
    """Each sport's books: picks journaled today and still open, the last 7
    and 30 days won-lost and units (settled bets, each book's own stakes),
    and when its board last journaled one — the most active sport first."""
    from . import owneralerts as OA
    t = time.time() if now is None else float(now)
    today, d7, d30 = _day(t), _day(t - 6 * DAY_S), _day(t - (SPORT_DAYS - 1) * DAY_S)
    book_of = {c: name for name, cats in BOOKS for c in cats}
    settled = "status IN ('won','lost','push')"
    q = (f"SELECT sport, category, game_day, COUNT(*), SUM(status='won'), SUM(status='lost'), SUM(status='push'), "
         f"SUM(status='open'), COALESCE(SUM(CASE WHEN {settled} THEN pnl_units END), 0), "
         f"COALESCE(SUM(CASE WHEN {settled} THEN stake_units END), 0), MAX(ts) FROM bets WHERE game_day >= ? "
         f"GROUP BY sport, category, game_day")
    acc: dict = {}
    last: dict = {}
    for sport, cat, gd, n, w, lo, pu, op, u, st, ts in lconn.execute(q, (d30,)).fetchall():
        sp = str(sport or "?").lower()
        if ts is not None and (last.get(sp) is None or ts > last[sp]):
            last[sp] = ts
        book = book_of.get(cat)
        if not book:
            continue
        for key in (book, "All"):
            c = acc.setdefault(str(sport or "?").lower(), {}).setdefault(key, {
                "book": key, "n30": 0, "today": 0, "open": 0, "w7": 0, "l7": 0, "u7": 0.0,
                "w30": 0, "l30": 0, "p30": 0, "u30": 0.0, "s30": 0.0})
            c["n30"] += n
            if gd == today:
                c["today"] += n
                c["open"] += op or 0
            if gd >= d7:
                c["w7"] += w or 0
                c["l7"] += lo or 0
                c["u7"] += float(u or 0)
            c["w30"] += w or 0
            c["l30"] += lo or 0
            c["p30"] += pu or 0
            c["u30"] += float(u or 0)
            c["s30"] += float(st or 0)
    out = []
    for sp, books in acc.items():
        rows = []
        for name in [b for b, _c in BOOKS] + ["All"]:
            c = books.get(name)
            if not c:
                continue
            c["roi30"] = round(c["u30"] / c["s30"], 4) if c["s30"] else None
            c["u7"], c["u30"] = round(c["u7"], 2), round(c["u30"], 2)
            del c["s30"]
            rows.append(c)
        # A game TODAY (Eastern), not a week's games on the scoreboard: the
        # NFL's carries Thursday to Monday, and a Tuesday is not a day off
        # the board forgot.
        out.append({"sport": sp, "playing": OA.playing_today(sp, ROOT / "web" / "data", t),
                    "last": last.get(sp), "books": rows})
    out.sort(key=lambda s: (-s["books"][-1]["n30"], s["sport"]))
    return out


# --- the business, day by day ----------------------------------------------------------------
#: How many of the site's days the trend carries.
TREND_DAYS = 90
_DAY_COLS = ("accounts", "new", "seen", "paying", "trialing", "mrr", "past_due", "cancelling")


def _days_table(conn) -> None:
    conn.execute("CREATE TABLE IF NOT EXISTS desk_days (day TEXT PRIMARY KEY, at REAL NOT NULL, accounts INTEGER, "
                 "new INTEGER, seen INTEGER, paying INTEGER, trialing INTEGER, mrr REAL, past_due INTEGER, "
                 "cancelling INTEGER)")


def snapshot(conn, now: float | None = None) -> dict:
    """Write the site's day's totals (written again through the day, so the
    day's last write is its close): accounts, new, signed in, and the money
    card's numbers. The business's own numbers; no account in them.

    ``accounts`` and ``new`` are kept WITH the owner's own accounts and read
    without them (`trend`): the days kept before 28 December 2026 have them
    in, and an account can be marked as the owner's at any time, so taking
    them out on reading is the one way every day answers alike. ``seen`` has
    no such second look, so it is written without them."""
    from . import siteowners as SO
    t = time.time() if now is None else float(now)
    m = midnight(t)
    one = lambda q, *a: conn.execute(q, a).fetchone()[0] or 0  # noqa: E731
    mon = money(conn, t)
    row = {"day": _day(t), "at": t, "accounts": one("SELECT COUNT(*) FROM users"),
           "new": one("SELECT COUNT(*) FROM users WHERE created_at >= ?", m),
           "seen": one(f"SELECT COUNT(*) FROM users WHERE last_seen >= ?{SO.but(SO.own_ids(conn))}", m),
           **{k: mon.get(k) or 0 for k in ("paying", "trialing", "mrr", "past_due", "cancelling")}}
    _days_table(conn)
    conn.execute(f"INSERT OR REPLACE INTO desk_days (day, at, {', '.join(_DAY_COLS)}) VALUES (?, ?{', ?' * len(_DAY_COLS)})",
                 (row["day"], row["at"], *[row[k] for k in _DAY_COLS]))
    conn.commit()
    return row


def trend(conn, now: float | None = None, days: int = TREND_DAYS) -> list:
    """The kept days, oldest first; today's is written if the push loop has
    not yet (a fresh box, or the first read of the day)."""
    t = time.time() if now is None else float(now)
    if not _has(conn, "desk_days") or not conn.execute("SELECT 1 FROM desk_days WHERE day=?", (_day(t),)).fetchone():
        try:
            snapshot(conn, t)
        except sqlite3.Error:                                # a busy write: the kept days still read
            pass
    if not _has(conn, "desk_days"):
        return []
    cols = ("day",) + _DAY_COLS
    out = [dict(zip(cols, r)) for r in conn.execute(
        f"SELECT {', '.join(cols)} FROM desk_days WHERE day >= ? ORDER BY day", (_day(t - (days - 1) * DAY_S),)).fetchall()]
    from . import siteowners as SO
    ids = SO.own_ids(conn)
    made = sorted(_day(r[0]) for r in conn.execute(
        f"SELECT created_at FROM users WHERE id IN ({','.join(str(int(i)) for i in sorted(ids))})")) if ids else []
    for r in out:                    # the owner's own accounts, off the day they were made on
        if r["accounts"] is not None:
            r["accounts"] = max(0, r["accounts"] - sum(1 for d in made if d <= r["day"]))
        if r["new"] is not None:
            r["new"] = max(0, r["new"] - sum(1 for d in made if d == r["day"]))
    return out


# --- the emails --------------------------------------------------------------------------
#: Failed sends in a day that need the owner, when they also outnumber the ones that went.
MAIL_FAILS = 3


def _mail_row(j: dict):
    return (_dt.datetime.fromisoformat(str(j["ts"])).timestamp(), str(j.get("kind") or "Other"),
            bool(j.get("ok")), str(j.get("why") or ""))


def mail(now: float | None = None, path: Path | None = None) -> dict:
    """The emails the site sent and the ones that failed, today and this
    week, by the part of the site that sent them (engine/mailer's log: never
    an address), with the last failure's reason."""
    from . import mailer as MA
    t = time.time() if now is None else float(now)
    p = Path(path or MA.mail_log())
    rows = [r for f in (p.with_suffix(p.suffix + ".1"), p) for r in _parsed_lines(f, _mail_row) if r[0] >= t - 7 * DAY_S]
    kinds: dict = {}
    for ts, kind, ok, _why in rows:
        k = kinds.setdefault(kind, {"kind": kind, "sent_day": 0, "failed_day": 0, "sent_week": 0, "failed_week": 0})
        word = "sent" if ok else "failed"
        k[f"{word}_week"] += 1
        if ts >= t - DAY_S:
            k[f"{word}_day"] += 1
    fails = [r for r in rows if not r[2]]
    last = max(fails, key=lambda r: r[0]) if fails else None
    try:
        on, how = bool(MA.configured()), MA.transport()
    except Exception:                                        # noqa: BLE001
        on, how = False, ""
    total = lambda key: sum(k[key] for k in kinds.values())  # noqa: E731
    return {"configured": on, "transport": how,
            "kinds": sorted(kinds.values(), key=lambda k: (-(k["sent_week"] + k["failed_week"]), k["kind"])),
            "sent_day": total("sent_day"), "failed_day": total("failed_day"),
            "sent_week": total("sent_week"), "failed_week": total("failed_week"),
            "last_fail": ({"ago_h": round(max(0.0, t - last[0]) / 3600, 1), "kind": last[1], "why": last[3]}
                          if last else None)}


# --- who stays ----------------------------------------------------------------------------
#: Weeks of signups the retention table carries, Monday to Sunday, the site's days.
RETENTION_WEEKS = 8
#: A cancelled plan whose paid-through date came within this many days of
#: its start ended on its free trial: the trial card's number, not a lost member.
TRIAL_ONLY_DAYS = 7


def retention(conn, now: float | None = None) -> dict:
    """Who stays, from what every account already has (when it joined, when it
    was last here, its membership): each of the last RETENTION_WEEKS weeks'
    new accounts, how many came back after their first day, how many were
    here this past week and how many pay now; then the paying members'
    side — a month's revenue each, the paid plans cancelled over 90 days,
    the monthly rate that makes and the lifetime value it implies (revenue a
    month ÷ the rate, engine/engagement's reckoning). Counts only."""
    from . import billing as B
    from . import siteowners as SO
    t = time.time() if now is None else float(now)
    own = SO.own_ids(conn)
    today = _dt.datetime.fromtimestamp(t, ET).date()
    monday = today - _dt.timedelta(days=today.weekday())
    paying: set = set()
    cancels = 0
    if _has(conn, "subscriptions"):
        have = {r[1] for r in conn.execute("PRAGMA table_info(subscriptions)")}
        col = lambda c: c if c in have else "NULL"  # noqa: E731
        for uid, st, end, cae, started, updated, sub_id, conf, failed, disp in conn.execute(
                f"SELECT user_id, status, period_end, {col('cancel_at_end')}, {col('started_at')}, updated_at, "
                f"subscription_id, {col('event_at')}, {col('failed_at')}, {col('disputed_at')} "
                f"FROM subscriptions WHERE 1{SO.but(own, 'user_id')}").fetchall():
            status = str(st or "none").lower()
            if B.paid_now(status, end, t, bool(cae), started, failed_at=failed, subscription_id=sub_id,
                          confirmed_at=B.last_word(conf, updated), disputed_at=disp) and status != "trialing":
                paying.add(int(uid))
            if status in ("canceled", "cancelled", "unpaid") and updated and float(updated) >= t - 90 * DAY_S:
                trial_only = (started is not None and end is not None
                              and float(end) - float(started) <= TRIAL_ONLY_DAYS * DAY_S)
                cancels += 0 if trial_only else 1
    weeks = []
    for k in range(RETENTION_WEEKS - 1, -1, -1):
        start = monday - _dt.timedelta(weeks=k)
        a = _dt.datetime.combine(start, _dt.time(0), tzinfo=ET).timestamp()
        b = _dt.datetime.combine(start + _dt.timedelta(days=7), _dt.time(0), tzinfo=ET).timestamp()
        rows = conn.execute(f"SELECT id, created_at, last_seen FROM users WHERE created_at >= ? AND created_at < ?"
                            f"{SO.but(own)}", (a, b)).fetchall()
        weeks.append({"week": start.isoformat(), "joined": len(rows),
                      "back": sum(1 for _i, c, s in rows if s and float(s) >= float(c) + DAY_S),
                      "recent": sum(1 for _i, _c, s in rows if s and float(s) >= t - 7 * DAY_S),
                      "paying": sum(1 for i, _c, _s in rows if int(i) in paying)})
    mon = money(conn, t)
    arpu = round(mon["mrr"] / mon["paying"], 2) if mon.get("paying") else None
    exposure = (mon.get("paying") or 0) * 3 + cancels * 1.5     # member-months over the 90 days
    rate = round(cancels / exposure, 4) if exposure >= 10 else None
    return {"weeks": weeks, "paying": mon.get("paying") or 0, "arpu": arpu, "cancels_90d": cancels,
            "member_months": exposure, "monthly_cancel_rate": rate,
            "lifetime_value": round(arpu / rate, 2) if arpu and rate else None}


# --- the owner's own switches, and the morning summary ---------------------------------------
#: What the owner has switched on the desk (data/cache: gitignored, the box's own).
PREFS_PATH = ROOT / "data" / "cache" / "owner_desk.json"
PREFS = {"morning": True,
         # The hour's visits, pushed every hour (engine/ownerhours), and whether the night's hours go too.
         "hourly": True, "hourly_night": True,
         # Email the members made before it about the day record (engine/policynotice DESK_SWITCH). The owner's to press.
         "tell_seen_days": False}
#: The morning summary goes from this hour, Eastern (engine/owneralerts.morning_pass).
MORNING_HOUR = 8


def prefs() -> dict:
    try:
        got = json.loads(Path(PREFS_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        got = {}
    return {k: bool(got.get(k, v)) for k, v in PREFS.items()}


def set_prefs(changes: dict) -> tuple[int, dict]:
    if not isinstance(changes, dict) or not [k for k in changes if k in PREFS]:
        return 400, {"error": "Nothing to change."}
    now = prefs()
    now.update({k: bool(v) for k, v in changes.items() if k in PREFS})
    p = Path(PREFS_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    part = p.with_suffix(".tmp")
    part.write_text(json.dumps(now), encoding="utf-8")
    os.replace(part, p)
    return 200, {"prefs": now}


def _plural(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def morning(conn, lconn=None, now: float | None = None) -> dict:
    """Yesterday in one line (the site's day), for the owner's phones and the
    desk: accounts made, subscriptions started, paying members and the
    day's change, the month's recurring revenue, the picks' record, and
    reports waiting. The ledger is opened read-only when not given."""
    t = time.time() if now is None else float(now)
    m0 = midnight(t)
    y0 = midnight(m0 - 3600)
    yday, before = _day(y0 + 3600), _day(y0 - 3600)
    one = lambda q, *a: conn.execute(q, a).fetchone()[0] or 0  # noqa: E731
    from . import siteowners as SO
    own = SO.own_ids(conn)
    parts = [_plural(one(f"SELECT COUNT(*) FROM users WHERE created_at >= ? AND created_at < ?{SO.but(own)}", y0, m0),
                     "new account")]
    if _has(conn, "subscriptions") and "started_at" in {r[1] for r in conn.execute("PRAGMA table_info(subscriptions)")}:
        n = one("SELECT COUNT(*) FROM subscriptions WHERE started_at >= ? AND started_at < ?"
                f"{SO.but(own, 'user_id')}", y0, m0)
        if n:
            parts.append(_plural(n, "subscription") + " started")
    mon = money(conn, t)
    change = ""
    if _has(conn, "desk_days"):
        got = dict(conn.execute("SELECT day, paying FROM desk_days WHERE day IN (?, ?)", (yday, before)).fetchall())
        if yday in got and before in got and got[yday] is not None and got[before] is not None:
            d = int(got[yday]) - int(got[before])
            change = f" ({'+' if d > 0 else '−' if d < 0 else '±'}{abs(d)})"
    parts.append(f"{mon['paying']:,} paying{change}")
    parts.append(f"${mon['mrr']:,.0f} a month")
    own = lconn is None
    try:
        if own:
            from . import ledger as L
            p = Path(L.DEFAULT_DB)
            lconn = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5) if p.is_file() else None
        if lconn is not None:
            cats = [c for _n, cs in BOOKS for c in cs]
            w, lo, u = lconn.execute(
                f"SELECT SUM(status='won'), SUM(status='lost'), COALESCE(SUM(CASE WHEN status IN ('won','lost','push') "
                f"THEN pnl_units END), 0) FROM bets WHERE game_day = ? AND category IN ({','.join('?' * len(cats))})",
                (yday, *cats)).fetchone()
            if (w or 0) + (lo or 0):
                parts.append(f"picks {int(w or 0)}-{int(lo or 0)}, {'+' if (u or 0) >= 0 else '−'}{abs(float(u or 0)):.2f}u")
    except sqlite3.Error:
        pass
    finally:
        if own and lconn is not None:
            lconn.close()
    try:
        waiting = int(community(conn, t).get("reports_open") or 0)
    except sqlite3.Error:
        waiting = 0
    if waiting:
        parts.append(_plural(waiting, "report") + " waiting")
    return {"day": yday, "title": "Yesterday on Qellys Book", "body": " · ".join(parts),
            "on": prefs()["morning"], "hour": MORNING_HOUR}


# --- the numbers, as a spreadsheet ------------------------------------------------------------
EXPORTS = ("days", "sports", "usage", "retention", "accounts")


def _cell(v) -> str:
    """What somebody typed about themselves, for a spreadsheet: one that opens like a formula is shown and never run."""
    s = str(v or "")
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def export_csv(conn, lconn, what: str, now: float | None = None) -> tuple[str, str] | None:
    """(file name, CSV text) of one of the desk's tables, or None: the
    business day by day, each sport's books, the usage counts by day, the
    signup weeks. Counts and the business's own numbers only, as on the desk;
    and the desk's list of every account, which says who they are exactly
    while the list does (engine/owneraccounts names_ready)."""
    import csv
    import io
    t = time.time() if now is None else float(now)
    buf = io.StringIO()
    w = csv.writer(buf)
    if what == "days":
        w.writerow(("day",) + _DAY_COLS)
        for r in trend(conn, t, days=3650):
            w.writerow([r["day"]] + [r[c] for c in _DAY_COLS])
    elif what == "sports":
        if lconn is None:
            return None
        w.writerow(("sport", "book", "picks today", "open today", "won 7d", "lost 7d", "units 7d",
                    "won 30d", "lost 30d", "pushed 30d", "units 30d", "return 30d"))
        for sp in sports(lconn, t):
            for b in sp["books"]:
                w.writerow((sp["sport"], b["book"], b["today"], b["open"], b["w7"], b["l7"], b["u7"],
                            b["w30"], b["l30"], b["p30"], b["u30"], b["roi30"]))
    elif what == "usage":
        u = usage(t)
        w.writerow(("day (UTC)", "visits", "visits by members", "pages opened"))
        for d in u["days"]:
            w.writerow((d["day"], d["visits"], d["members"], d["views"]))
    elif what == "retention":
        w.writerow(("week from", "accounts made", "came back after day one", "here in the last 7 days", "paying now"))
        for wk in retention(conn, t)["weeks"]:
            w.writerow((wk["week"], wk["joined"], wk["back"], wk["recent"], wk["paying"]))
    elif what == "accounts":
        from . import owneraccounts as OA
        names, day = OA.names_ready(), (lambda ts: _day(ts) if ts else "")
        w.writerow(("account",) + (("username", "display name", "email or phone") if names else ()) + ("joined", "last here", "membership", "suspended", "yours")
                   + (("days here, at least", "plan", "ends", "cancelled", "free access until", "verified", "alerts") if names else ()))
        for a in OA.listed(conn, limit=10 ** 6, now=t):
            w.writerow([a["id"]] + ([_cell(a["handle"]), _cell(a["name"]), _cell(a["who"])] if names else [])
                       + [day(a["joined"]), day(a["seen"]), a["status"], day(a["suspended"]), "yes" if a["own"] else ""]
                       + ([a["days"], a["plan"] or "", day(a["ends"]), "yes" if a["cancelling"] else "",
                           day(a["free"]) or ("comp list" if a["comped"] else ""), "yes" if a["verified"] else "", "yes" if a["alerts"] else ""] if names else []))
    else:
        return None
    return f"qellys-{what}-{_day(t)}.csv", buf.getvalue()


# --- the room -----------------------------------------------------------------
def community(conn, now: float | None = None) -> dict:
    from . import siteowners as SO
    t = time.time() if now is None else float(now)
    m = midnight(t)
    no = SO.but(SO.own_ids(conn), "user_id")
    out = {"posts_today": 0, "comments_today": 0, "chat_today": 0, "reports_open": 0}
    # What the members wrote: the site's own account posts its picks to the feed every day.
    for key, table in (("posts_today", "feed_posts"), ("comments_today", "feed_comments"), ("chat_today", "chat_msgs")):
        if _has(conn, table):
            out[key] = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE created_at >= ?{no}", (m,)).fetchone()[0]
    if _has(conn, "feed_reports"):
        # A reported post or comment that is still there and still up for
        # everybody: what the Reports card below asks the owner to look at.
        q = ("SELECT COUNT(*) FROM (SELECT DISTINCT r.kind, r.item_id FROM feed_reports r "
             "LEFT JOIN feed_posts p ON r.kind='post' AND p.id=r.item_id "
             "LEFT JOIN feed_comments c ON r.kind='comment' AND c.id=r.item_id "
             "WHERE COALESCE(p.id, c.id) IS NOT NULL AND COALESCE(p.hidden, c.hidden, 0)=0)")
        out["reports_open"] += conn.execute(q).fetchone()[0]
    if _has(conn, "chat_reports") and _has(conn, "chat_msgs"):
        # And a reported game-chat message still showing in its room.
        out["reports_open"] += conn.execute(
            "SELECT COUNT(DISTINCT r.msg_id) FROM chat_reports r JOIN chat_msgs m ON m.id=r.msg_id "
            "WHERE m.hidden=0").fetchone()[0]
    if _has(conn, "push_subs"):
        out["push_phones"] = conn.execute("SELECT COUNT(*) FROM push_subs").fetchone()[0]
    return out


# --- reports to review -------------------------------------------------------------
#: How many of each list the desk carries (it is redrawn every minute).
REPORTS_SHOWN = 25
REPORT_TEXT = 240
#: The two kinds of thing the owner can hide, by where they live.
WHERES = ("feed", "chat")


def reports(conn) -> dict:
    """What readers flagged, the feed and the game chat in one queue, for the
    desk's Hide / Keep it up / Restore (server.py `/api/owner/hide`).

    Still up first, the most-reported first; then what is hidden (enough
    reports hide a thing on their own until somebody looks — engine/
    socialfeed.reports_hide, the feed's and the chat's rule — and the
    founder's menu hides some by hand). The words and the reasons, never who wrote or who reported:
    the decision is about what was said. Until now the game chat's queue had
    no screen at all; only the feed's showed, on the founder's Account tab."""
    from . import gamechat as GC
    from . import socialfeed as SF
    items = []
    for it in SF.reported(conn):
        items.append({"where": "feed", "kind": it["kind"], "id": it["id"], "reports": it["reports"],
                      "reasons": it["reasons"], "hidden": it["hidden"], "text": it["text"][:REPORT_TEXT]})
    for it in GC.reported(conn):
        league, _, event = str(it.get("room") or "").partition("_")
        items.append({"where": "chat", "kind": "message", "id": it["id"], "reports": it["reports"],
                      "reasons": it["reasons"], "hidden": it["hidden"], "text": str(it["text"])[:REPORT_TEXT],
                      "game": f"{league}/{event}" if league and event else ""})
    up = sorted((x for x in items if not x["hidden"]), key=lambda x: (-x["reports"], -x["id"]))
    down = [x for x in items if x["hidden"]]
    return {"open": up[:REPORTS_SHOWN], "open_n": len(up), "hidden": down[:REPORTS_SHOWN], "hidden_n": len(down)}


def moderate(conn, where, kind, item_id, hidden) -> tuple[int, dict]:
    """Hide a reported thing for everybody, or keep it up / put it back (which
    clears its reports), through the same switches the founder's tools use."""
    from . import gamechat as GC
    from . import socialfeed as SF
    try:
        item_id = int(item_id)
    except (TypeError, ValueError):
        return 400, {"error": "Which one?"}
    if where == "chat":
        return GC.set_hidden(conn, item_id, bool(hidden))
    if where == "feed" and kind in ("post", "comment"):
        return SF.set_hidden(conn, kind, item_id, bool(hidden))
    return 400, {"error": "Unknown kind."}


# --- the switches ---------------------------------------------------------------
def switches() -> list:
    """The site's optional features and the letters the policy promises, on or off."""
    out = []
    try:
        from . import analytics as AN
        out.append({"name": "Page counts (analytics)", "on": bool(AN.enabled())})
    except Exception:                                        # noqa: BLE001
        pass
    try:
        from . import activity as ACT
        out.append({"name": "Members' own time (activity)", "on": bool(ACT.enabled())})
    except Exception:                                        # noqa: BLE001
        pass
    try:
        from . import whoson as W
        out.append({"name": "Who's on now", "on": bool(W.policy_ready())})
    except Exception:                                        # noqa: BLE001
        pass
    try:
        from . import policynotice as PN
        armed = [n for n in PN.ORDER if PN.armed(n)]
        out.append({"name": "Privacy Policy notice emails", "on": bool(armed),
                    "note": ", ".join(f"the {n} change" for n in armed)})
    except Exception:                                        # noqa: BLE001
        pass
    try:
        from . import billing as B
        on = B.configured()
        live = on and B.live_mode(B.keys()[0])
        out.append({"name": "Payments (Stripe)", "on": bool(on), "note": "live" if live else ("test mode" if on else "")})
    except Exception:                                        # noqa: BLE001
        pass
    return out


#: THE DESK OPENS AT ONCE (the owner, 28 December 2026: "The owners desk is super slow too load"). The live site's own
#: timing had its slowest answer at 6.1 seconds, and the page is blank until every section is in. These sections read
#: the whole bet journal or the box's logs, so they are worked out on a thread of their own and the last ones kept; the
#: rest (accounts, money, tickets, the room, the switches) is read fresh every time, so a button's work always shows.
SLOW = ("health", "picks", "sports", "usage", "morning")
#: How long an answer waits for them: a quick box sends one whole answer.
SLOW_WAIT_S = 0.4
#: Kept ones this old are worked out again; past the second, the page is told to ask again soon.
SLOW_FRESH_S = 45
SLOW_OLD_S = 180
_SLOW: dict = {}
_SLOW_LOCK = threading.Lock()
_NO_LEDGER = {"error": "the ledger is not readable"}


def _slow_sections(conn, lconn, t: float) -> dict:
    h = _section(health, t)
    if isinstance(h.get("security"), dict) and "error" not in h["security"]:
        h["security"] = _section(security, t, None, conn)    # again, off the lines just read, without the owner's own
    return {"health": h, "usage": _section(usage, t), "morning": _section(morning, conn, lconn, t),
            "picks": _section(picks, lconn, t) if lconn is not None else dict(_NO_LEDGER),
            "sports": _section(_sports, lconn, t) if lconn is not None else dict(_NO_LEDGER)}


def _open_ledger():
    from . import ledger as L
    try:
        return L.connect()
    except Exception:                                        # noqa: BLE001 — the desk opens without its journal
        return None


def _slow_run(key: tuple) -> None:
    """Work the slow sections out on connections of this thread's own, and keep them."""
    from . import accounts as A
    conn = lconn = None
    try:
        conn, lconn = A.connect(key[0]), _open_ledger()
        got = _slow_sections(conn, lconn, time.time())
    except Exception as exc:                                 # noqa: BLE001 — said on each card, asked again next time
        got = {k: {"error": f"{type(exc).__name__}: {str(exc)[:160]}"} for k in SLOW}
    finally:
        for c in (conn, lconn):
            if c is not None:
                c.close()
    with _SLOW_LOCK:
        _SLOW.update(key=key, at=time.time(), got=got, thread=None)


def _slow_kept(conn) -> tuple[dict, bool]:
    """``(sections, ask again soon)``: the kept ones, with a fresh round started when they are not new."""
    from . import ledger as L
    key = (str(conn.execute("PRAGMA database_list").fetchone()[2]), str(L.DEFAULT_DB))
    with _SLOW_LOCK:
        mine = _SLOW.get("key") == key
        th = _SLOW.get("thread")
        if th is None and not (mine and time.time() - _SLOW["at"] < SLOW_FRESH_S):
            th = _SLOW["thread"] = threading.Thread(target=_slow_run, args=(key,), name="owner-desk", daemon=True)
            th.start()
    if th is not None:
        th.join(SLOW_WAIT_S)
    with _SLOW_LOCK:
        if _SLOW.get("key") != key:
            return {k: {"error": "pending", "pending": True} for k in SLOW}, True
        return dict(_SLOW["got"]), time.time() - _SLOW["at"] > SLOW_OLD_S


def desk(conn, lconn=None, now: float | None = None) -> dict:
    """The whole desk; ``lconn`` is the ledger's connection (None: opened here). With neither a ledger nor a time given
    (the site's own call) the slow sections are the kept ones, and ``again`` says fresher ones are on the way."""
    t = time.time() if now is None else float(now)
    own = lconn is None
    if own:
        lconn = _open_ledger()
    try:
        out = {"at": t, "day": _day(t), "now": _section(right_now, conn, t), "accounts": _section(accounts, conn, t),
               "money": _section(money, conn, t),
               "tickets": _section(tickets, lconn, t) if lconn is not None else dict(_NO_LEDGER),
               "alerts": _section(_alerts, conn),
               "community": _section(community, conn, t), "reports": _section(reports, conn),
               "switches": _section(switches), "notice": _section(_notice),
               "hours": _section(_hours, conn, t), "trend": _section(_trend, conn, t),
               "retention": _section(retention, conn, t), "prefs": _section(prefs), "run_next": _section(run_next),
               "seen": _section(_seen_days, conn, t)}
        slow, again = _slow_kept(conn) if own and now is None else (_slow_sections(conn, lconn, t), False)
        h = slow["health"]
        out.update(slow, again=again, needs=_section(_needs, h, t),
                   weekly=h.get("weekly") if isinstance(h, dict) else None)
        if h.get("pending"):
            # The cards drawn off the health section wait with it.
            out["weekly"] = h
            out["health"] = dict(h, **{k: h for k in ("backups", "security", "mail")})
        return out
    finally:
        if own and lconn is not None:
            try:
                lconn.close()
            except sqlite3.Error:
                pass


#: THE WEEKLY JOBS (2026-11-05, Ethan: "add more features for the site and
#: for me"). The deep refit, the Lab, board learning and the rest run beside
#: the boards, each with an hour, and what each did was read off the public
#: heartbeat or the box's logs: the Lab's page went five weeks unchanged and
#: the refit had not reached the NFL since August before anyone saw. Each
#: job's last run as engine.maintenance kept it, the refit's round (what it
#: still owes, where a run's time ran out) and the date each sport's Lab
#: replay is from. The box's own state, like the health card: no person.
WEEKLY_JOB_ORDER = ("deepfit", "lab", "boardlearn", "inventionfit", "bugscan", "backupzip")
#: A sport's Lab numbers this many days old go under Needs you: two of its
#: seven-day turns missed (the page stood at 29 September for five weeks).
LAB_LATE_D = 15
#: A sport the refit owes this round, last fitted this many days ago or
#: never (the NFL went from late August to November).
DEEP_LATE_D = 15
DEEP_SPORTS = ("nfl", "cfb", "nba", "cbb", "mlb", "wnba")
_JSON: dict = {}


def _json_cached(path) -> dict:
    """A JSON file, read again only when its size or date changes (the desk
    is redrawn every minute; the Lab's page is not small)."""
    p = Path(path)
    try:
        st = p.stat()
    except OSError:
        return {}
    key = (st.st_size, st.st_mtime)
    hit = _JSON.get(str(p))
    if hit and hit[0] == key:
        return hit[1]
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    _JSON[str(p)] = (key, d)
    return d


#: THE FIT STORES' OWN DATES (2026-11-05, the owner's desk: "The deep refit
#: has no finished college football fit on record", five sports "none on
#: record"). The round file names a sport's last finished fit only from the
#: rounds run in pieces, since 4 November; the fits before it are in the
#: stores, each entry stamped with when it was fitted. The recency dial and
#: the player memory are fitted per sport by the refit (engine/deepfit runs
#: formfit.py and playerfit.py; `launch.py --relearn` runs the same two by
#: hand). The journal's own memory fits, in the same store, say so
#: (`basis: journal-mae`) and are not the refit's.
FIT_STORES = ("formfit.json", "playerfit.json")


def fit_dates(paths=None) -> dict:
    """``{sport: "YYYY-MM-DD"}``: when each sport's refit last went through
    its stores — the OLDER of the dial's newest fit and the memory's, so a
    run cut off after the dial does not pass for a finished one (a store
    with nothing for the sport, as the dial has nothing for basketball,
    does not count)."""
    from . import modelstate as _ms
    newest: dict = {}
    for i, p in enumerate(paths if paths is not None else [_ms.path(n) for n in FIT_STORES]):
        for key, v in _json_cached(p).items():
            if not isinstance(v, dict) or v.get("basis") == "journal-mae":
                continue
            sp = str(v.get("sport") or str(key).split(":", 1)[0])
            day = str(v.get("fitted") or "")[:10]
            if len(day) == 10 and day > newest.get((i, sp), ""):
                newest[(i, sp)] = day
    out: dict = {}
    for (_i, sp), day in newest.items():
        out[sp] = min(out.get(sp, day), day)
    return out


def deep_round(t: float, deep_path=None, fit_paths=None) -> dict | None:
    """The deep refit's round as of ``t``: what it still owes, what it has
    done, the leagues sitting it out, where a run's time ran out, and each
    owed sport's last finished fit. None with no round on record. The desk's
    Weekly jobs card and the public heartbeat read the same."""
    from . import deepfit as D
    st = _json_cached(deep_path or D.STATE_PATH)
    if not st:
        return None
    start = str(st.get("round") or "")
    pieces = st.get("pieces") or {}
    left = [str(x) for x in (st.get("left") or [])]
    day = _dt.datetime.fromtimestamp(t, ET).date()
    today = day.isoformat()
    # A league at rest (deepfit.resting_pieces) is not owed: the next run
    # takes it out of the round, and until then it is neither "still
    # owed" nor a late fit to alert on. The card names them instead.
    resting = D.resting_pieces(D.PIECE_ORDER, day)
    left = [x for x in left if x not in resting]
    done = [k for k in D.PIECE_ORDER if k not in left and isinstance(pieces.get(k), dict)
            and str(pieces[k].get("done") or "") >= start]
    # A sport's last finished fit: the round file's, or the stores' own
    # date where that is later or the round file has none (`fit_dates`).
    stores = fit_dates(fit_paths)
    return {"round": start or None, "left": left, "done": done, "resting": resting,
            "part_way": D._part_way(pieces, left, start, today),
            "last_done": {k: max(str((pieces.get(k) or {}).get("done") or "")[:10],
                                 stores.get(k, "")) or None
                          for k in left if k in DEEP_SPORTS}}


def weekly(now: float | None = None, jobs: dict | None = None, deep_path=None, lab_path=None,
           attempts_path=None, fit_paths=None) -> dict:
    """``{"jobs": [...], "deep": {...} | None, "lab": {...} | None}``.
    ``fit_paths``: the fit stores (`fit_dates`), for tests."""
    from . import maintenance as M
    t = time.time() if now is None else float(now)
    jobs = M.weekly_jobs_status() if jobs is None else jobs
    keep = ("started", "ended", "minutes", "exit", "cut_off", "running", "last")
    by = {str(m).rsplit(".", 1)[-1]: e for m, e in (jobs or {}).items() if isinstance(e, dict)}
    order = [j for j in WEEKLY_JOB_ORDER if j in by] + sorted(j for j in by if j not in WEEKLY_JOB_ORDER)
    out: dict = {"jobs": [{"job": j, **{k: by[j].get(k) for k in keep}} for j in order]}
    out["deep"] = deep_round(t, deep_path, fit_paths)
    # The Lab: the date each sport's numbers on the page are from, and when a
    # run last started each one.
    from . import gate, lab as LB
    page = _json_cached(gate.board_source(Path(lab_path or LB.LAB_PATH)))
    tried = _json_cached(attempts_path or LB.ATTEMPTS_PATH)
    sports = []
    lab_day = _dt.datetime.fromtimestamp(t, ET).date()
    for sp in LB.SPORT_ORDER:
        blob = (page.get("sports") or {}).get(sp) or {}
        replayed = str(blob.get("replayed_at") or page.get("generated_at") or "")[:10] or None
        try:
            # At rest (engine/lab `_replay_still_holds`): out of season and
            # replayed since its last game, so an old date is not late.
            resting = bool(replayed) and LB._replay_still_holds(sp, _dt.date.fromisoformat(replayed), lab_day)
        except ValueError:
            resting = False
        sports.append({"sport": sp, "replayed": replayed,
                       "tried": str(tried.get(sp) or "")[:10] or None, "resting": resting})
    out["lab"] = {"sports": sports, "every_days": LB.LAB_EVERY_DAYS} if (page or tried) else None
    return out


#: THE COMMANDS WAITING FOR THE OWNER (2026-11-05, Ethan: "add more
#: features for the site and for me"): docs/RUN_NEXT.md is where every box
#: command waiting on him lives, and reading it meant opening GitHub on a
#: phone. The desk lists its numbered sections, each with the commands in
#: its code blocks, newest first as the file keeps them. Read from the
#: running site's own checkout: the file a deploy pulled is the list.
RUN_NEXT_PATH = ROOT / "docs" / "RUN_NEXT.md"
RUN_NEXT_MAX = 40


def run_next(path=None) -> dict:
    """``{"items": [{"title", "commands": [...]}], "n", "updated"}`` off
    docs/RUN_NEXT.md: every ``##`` section with a command in it."""
    import re as _re
    text = Path(path or RUN_NEXT_PATH).read_text(encoding="utf-8")
    items, cur, fence = [], None, False
    for line in text.splitlines():
        if line.startswith("## ") and not fence:
            cur = {"title": line[3:].strip(), "commands": []}
            items.append(cur)
            continue
        if line.strip().startswith("```"):
            fence = not fence
            continue
        if fence and cur is not None and line.strip():
            cur["commands"].append(line.rstrip())
    items = [i for i in items if i["commands"]]
    hit = _re.search(r"Last updated (\d{4}-\d{2}-\d{2})", text)
    return {"items": items[:RUN_NEXT_MAX], "n": len(items), "updated": hit.group(1) if hit else ""}


def _hours(conn, t: float) -> dict:
    from . import ownerhours as OH
    return OH.desk(conn, t)


def _seen_days(conn, t: float) -> dict:
    from . import seendays as SD
    return SD.desk(conn, t)


def _trend(conn, t: float) -> dict:
    return {"days": trend(conn, t)}


def _sports(lconn, t: float) -> dict:
    return {"sports": sports(lconn, t)}


def _needs(h: dict, t: float) -> list:
    """What needs the owner now: the same list engine/owneralerts pushes."""
    from . import owneralerts as OA
    return OA.problems(h, now=t)


def _alerts(conn) -> dict:
    """How many phones signed in to the site's account would hear those."""
    from . import owneralerts as OA
    from . import pushalerts as PA
    uid = OA.site_account(conn)
    if not uid or not _has(conn, "push_subs"):
        return {"phones": 0}
    return {"phones": int(PA.phones(conn, uid))}


def _notice() -> dict:
    from . import sitenotice as SN
    return SN.current() or {}
