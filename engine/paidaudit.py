"""PAID ACCESS: who has it now, and why — a read for the owner (15 December 2026).

The owner: "go through our renewal shit for the site and how people still might have access if they've been
paying for a subscription for a while and they stop paying it ... There should be no users that used to pay have
access to a paid account if they're not paying."

Read-only, on the accounts database: every account the site lets into the paid side right now, by what lets it in,
with the ones the rules of 15 December wall (engine/billing.paid_now: a paid row nothing from Stripe has confirmed
lately, Stripe saying it has no such subscription, payment collection paused, a chargeback) named with their
reason, and every way in that is not a payment (a redeemed code, the owner's grant, the comp list) counted apart so
the owner can see the free access they have given. Accounts are named by number and a masked address, never in
full: this is pasted back into a chat.

    python3 homecheck.py paidaccess

Standard library only.
"""
from __future__ import annotations

import os
import time

#: How many rows each list prints.
SHOWN = 40


def masked(email) -> str:
    """``j***@g***.com``: enough for the owner to know whose, not enough to be an address."""
    e = str(email or "").strip().lower()
    if "@" not in e:
        return "—"
    name, _, dom = e.partition("@")
    host, dot, tld = dom.rpartition(".")
    host = host or dom
    return f"{name[:1]}***@{host[:1]}***{dot}{tld if dot else ''}"


def _day(ts) -> str:
    try:
        return time.strftime("%Y-%m-%d", time.gmtime(float(ts))) if ts else "—"
    except (TypeError, ValueError):
        return "—"


def _has(conn, table: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is not None


def _cols(conn, table: str) -> set:
    return {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}


def report(conn, now: float | None = None, comp_emails=None) -> list:
    """The read, as lines. ``comp_emails``: the comp list when the caller can read it (None: not readable here)."""
    from . import billing as B
    t = time.time() if now is None else float(now)
    out = ["PAID ACCESS — who is let into the paid side now, and why (accounts database, read-only)"]
    emails = {int(r[0]): r[1] for r in conn.execute("SELECT id, email FROM users")} if _has(conn, "users") else {}
    paid: dict = {}
    if _has(conn, "subscriptions"):
        have = _cols(conn, "subscriptions")
        col = lambda c: c if c in have else "NULL"  # noqa: E731
        rows = conn.execute(
            f"SELECT user_id, status, period_end, subscription_id, {col('cancel_at_end')}, {col('started_at')}, "
            f"{col('failed_at')}, {col('event_at')}, updated_at, {col('disputed_at')}, {col('plan')} "
            f"FROM subscriptions").fetchall()
        by_status: dict = {}
        walled_new, unpaid_old = [], 0
        for uid, st, end, sid, cae, started, failed, ev_at, upd, disp, plan in rows:
            status = str(st or "none").lower()
            by_status[status] = by_status.get(status, 0) + 1
            word = B.last_word(ev_at, upd)
            old = B.entitled(status, end, now=t, cancel_at_end=bool(cae), started_at=started, failed_at=failed)
            new = B.paid_now(status, end, t, bool(cae), started, failed_at=failed, subscription_id=sid,
                             confirmed_at=word, disputed_at=disp)
            if new:
                paid[int(uid)] = f"Stripe {status}" + (f" ({plan})" if plan else "")
            elif old or status == B.NOT_FOUND or disp:
                if disp:
                    why = "a payment disputed at the bank"
                elif status == B.NOT_FOUND:
                    why = "Stripe has no such subscription"
                elif not B._SUB_ID.fullmatch(str(sid or "")):
                    why = "no Stripe subscription id, nothing from Stripe since " + _day(word)
                elif not end:
                    why = "no paid-through date, nothing from Stripe since " + _day(word)
                else:
                    why = f"paid through {_day(end)}, nothing from Stripe since {_day(word)}"
                walled_new.append((int(uid), status, why))
            if old and not new:
                unpaid_old += 1
        out.append("  Stripe rows by status: " + (", ".join(f"{k} {v}" for k, v in sorted(by_status.items()))
                                                 or "none"))
        out.append(f"  Paid through Stripe now: {sum(1 for v in paid.values() if v.startswith('Stripe'))} "
                   f"account(s)")
        out.append(f"  Walled by the rules of 15 December (paid under the old rule, or said walled for these "
                   f"reasons): {len(walled_new)} — {unpaid_old} of them were let in before these rules")
        for uid, status, why in walled_new[:SHOWN]:
            out.append(f"    #{uid} {masked(emails.get(uid))}: {status} — {why}")
        if len(walled_new) > SHOWN:
            out.append(f"    … and {len(walled_new) - SHOWN} more")
    else:
        out.append("  No subscriptions table: billing has never run on this database.")
    # Every way in that is not a payment.
    free: list = []
    if _has(conn, "code_redemptions"):
        for uid, until, code_n in conn.execute(
                "SELECT user_id, MAX(granted_to), COUNT(*) FROM code_redemptions GROUP BY user_id").fetchall():
            if until and float(until) > t:
                free.append((int(uid), f"redeemed code(s) until {_day(until)}"))
    if _has(conn, "owner_grants"):
        for uid, until in conn.execute("SELECT user_id, until FROM owner_grants").fetchall():
            if until and float(until) > t:
                free.append((int(uid), f"the owner's grant until {_day(until)}"))
    if comp_emails is not None:
        listed = {e.strip().lower() for e in comp_emails if str(e).strip()}
        with_account = [uid for uid, e in emails.items() if str(e or "").strip().lower() in listed]
        out.append(f"  Comp list (QB_COMP_EMAILS): {len(listed)} address(es), {len(with_account)} with an account "
                   f"— full access with no end date, by the owner's hand")
        free += [(uid, "the comp list, no end date") for uid in with_account]
    else:
        out.append("  Comp list (QB_COMP_EMAILS): not readable from this shell (the service's settings file); "
                   "`sudo grep -c @ /etc/qellys/env` counts the lines that hold an address")
    out.append(f"  Free access the owner has given, not a payment: {len(free)} grant(s)")
    for uid, why in free[:SHOWN]:
        out.append(f"    #{uid} {masked(emails.get(uid))}: {why}" + (" (also paying)" if uid in paid else ""))
    if len(free) > SHOWN:
        out.append(f"    … and {len(free) - SHOWN} more")
    out.append("  Everyone else is on the free side.")
    return out
