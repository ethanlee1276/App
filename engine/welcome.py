"""The welcome emails: three, over a new account's first days, then never again.

    python3 -m engine.welcome              # print all three, and what is missing before they can send

The owner, 26 December 2026, on a reel about keeping customers by email:
build a welcome series first. A new account heard nothing after signing up.

  1. at sign-up: what a free account opens, and where it is;
  2. the third day: how the board's picks did yesterday and over the week,
     win or lose, off the public Record;
  3. the sixth day: what members get, and the free trial with its price.

OFF UNTIL THREE THINGS ARE SET (`missing`): QB_WELCOME_EMAILS=1, a mail
relay (engine/mailer), and QB_MAIL_POSTAL, the site's postal address, which
US law (CAN-SPAM) wants in every marketing email. The repo is public, so
the address lives on the box and never here.

WHO: an account with a real address, made inside each email's window, so
switching this on writes to nobody who joined before that day. The second
and third go only to an account with no plan and no past one: a member has
no use for them, and one who left has engine/lifecycle.winbacks. A reached
weekly limit stops them too (engine/limits), as it stops the promotional
alerts. Every email carries a link that stops them all, no sign-in.

DAY_MAX a day at most: the mail plan is 100 a day and password resets come
out of the same hundred. An email that fails is tried TRIES times.

Standard library only. No address is ever printed or logged.
"""
from __future__ import annotations

import datetime as _dt
import hmac
import html as _html
import os
import re
import secrets
import time
from pathlib import Path

from engine import digest as DG
from engine import lifecycle as LC

ENV = "QB_WELCOME_EMAILS"
ENV_POSTAL = "QB_MAIL_POSTAL"
PREFIX = "welcome-"
#: Emails in any 24 hours, of the mail plan's 100.
DAY_MAX = 40
TRIES = 3
DAY_S = 86400
#: Each email's window, in days since the account was made: (from, until).
#: One that finds no room or no graded picks inside it is not sent late.
WINDOWS = {1: (0, 1), 2: (2, 4), 3: (5, 9)}
#: Never two inside this long, however late the first one went.
APART_S = 20 * 3600
#: Eastern hours the second and third go out in; the first goes at once.
HOURS = (11, 19)
_DERIVED = re.compile(r"(\d{1,12})\.([A-Za-z0-9_-]{24,64})")


def postal() -> str:
    return " ".join(os.environ.get(ENV_POSTAL, "").split())


def missing() -> list:
    """What still has to be set before one can go. Names, never values."""
    from engine import mailer
    out = [] if os.environ.get(ENV, "").strip() == "1" else [ENV + "=1"]
    return out + ([] if postal() else [ENV_POSTAL]) + mailer.missing()


def ensure_tables(conn) -> None:
    conn.execute("""CREATE TABLE IF NOT EXISTS welcome_emails (
        user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
        salt    TEXT NOT NULL,
        off     INTEGER NOT NULL DEFAULT 0,
        sent1   REAL,
        sent2   REAL,
        sent3   REAL,
        tries   INTEGER NOT NULL DEFAULT 0
    )""")
    conn.commit()


# ---- the link that stops them --------------------------------------------------------
def link_token(user_id: int, salt: str) -> str:
    """The digest's own HMAC over (user, this list's salt); the prefix routes it."""
    return PREFIX + DG.link_token(user_id, salt)


def unsubscribe(conn, token: str) -> bool:
    """These emails off for one account, nothing else touched."""
    tok = str(token or "").strip()
    m = _DERIVED.fullmatch(tok[len(PREFIX):]) if tok.startswith(PREFIX) else None
    if not m:
        return False
    ensure_tables(conn)
    uid = int(m.group(1))
    row = conn.execute("SELECT salt FROM welcome_emails WHERE user_id = ?", (uid,)).fetchone()
    if row is None or not hmac.compare_digest(link_token(uid, row[0]), tok):
        return False
    conn.execute("UPDATE welcome_emails SET off = 1 WHERE user_id = ?", (uid,))
    conn.commit()
    return True


# ---- the words -----------------------------------------------------------------------
def _records(now: float, web: Path):
    """(yesterday's, the last seven days') graded picks, either one None."""
    today = _dt.datetime.fromtimestamp(now, LC.ET).date()
    day = lambda n: (today - _dt.timedelta(days=n)).isoformat()       # noqa: E731
    return LC.board_record(day(1), day(1), web), LC.board_record(day(7), day(1), web)


def words(step: int, site: str, records=(None, None)):
    """(subject, paragraphs, (button, link)), or None when there is nothing true to say."""
    from engine import billing as BI
    site = site.rstrip("/")
    if step == 1:
        return ("Welcome to Qellys Book: start here", [
            "Your free account is ready. Here is what it opens:",
            "The Pick of the Day: one pick in every league with games that day, chosen by our models.",
            "Every game live: scores, stats and the game chat.",
            "The Record: every pick we post is graded there, wins and losses both. Read it before you trust us.",
        ], ("See today's games", site + "/#live"))
    if step == 2:
        last, week = records
        if not last:
            return None
        return (f"Yesterday's picks went {last['w']}–{last['l']}", [
            f"Our board's graded picks yesterday: {LC.record_words(last)}.",
            *([f"The last seven days: {LC.record_words(week)}."] if week else []),
            "The u is units: what you would be up or down betting the same base amount on our sizing.",
            "Good day or bad, every pick stays on the Record where anyone can check it.",
        ], ("Open the Record", site + "/#record"))
    p = BI.PLANS[BI.TRIAL_PLAN]
    price = LC._money(p["cents"])
    return (f"What members get, free for {BI.TRIAL_DAYS} days", [
        "Your free account keeps the Pick of the Day and every live game. Members also get:",
        "Every pick on every board, not one a day.",
        "The full report on each game before it starts, with its picks.",
        "The parlays built from those reports.",
        f"The {p['name'].lower()} plan starts with a {BI.TRIAL_DAYS}-day free trial. It takes a card, and it is "
        f"{price} a month after that unless you cancel first. We email you about a day before any charge. "
        "One free trial per person.",
    ], ("See the plans", site + "/#paywall"))


def message(step: int, site: str, token: str, records=(None, None)):
    """(subject, text, html) for one email, or None."""
    got = words(step, site, records)
    if not got:
        return None
    subject, paras, (button, link) = got
    stop = f"{site.rstrip('/')}/unsubscribe/{token}"
    why = f"You are getting this because you made a Qellys Book account. It is email {step} of 3."
    fine = "This is analysis, not advice. No bets are taken here. 21+. Gambling problem? Call 1-800-GAMBLER."
    address = postal() or f"[the postal address: {ENV_POSTAL}]"
    # "Stop these emails:" is the line engine/mailer turns into the mail
    # app's own unsubscribe button.
    text = "\n\n".join(paras) + (f"\n\n{button}: {link}\n\n—\n{why}\nStop these emails: {stop}\n{fine}\n"
                                 f"Qellys Book, {address}\n")
    esc = lambda s: _html.escape(str(s), quote=True)                  # noqa: E731
    html = ('<div style="background:#0b0906;color:#f5efe6;padding:26px;'
            'font-family:system-ui,-apple-system,sans-serif;font-size:16px;line-height:1.5;max-width:600px">'
            '<p style="color:#e8b64c;font-weight:700;letter-spacing:.04em">QELLYS BOOK</p>'
            + "".join(f"<p>{esc(x)}</p>" for x in paras)
            + f'<p style="margin:26px 0"><a href="{esc(link)}" style="background:#e8b64c;color:#0b0906;'
              'padding:12px 20px;border-radius:10px;font-weight:700;text-decoration:none;'
              f'display:inline-block">{esc(button)}</a></p>'
              '<div style="color:#a79c91;font-size:13px;margin-top:30px">'
              f'<p>{esc(why)} <a href="{esc(stop)}" style="color:#e8b64c">Stop these emails</a></p>'
              f"<p>{esc(fine)}</p><p>Qellys Book, {esc(address)}</p></div></div>")
    return subject, text, html


# ---- the pass ------------------------------------------------------------------------
def due(conn, step: int, now: float) -> list:
    """[(user id, address)] owed this email now, the newest account last."""
    from engine import billing as BI
    from engine import gate, limits
    from engine import smsverify as SV
    BI.init(conn)
    ensure_tables(conn)
    a, b = WINDOWS[step]
    before = "" if step == 1 else (f" AND w.sent{step - 1} IS NOT NULL AND w.sent{step - 1} <= {now - APART_S}"
                                   " AND COALESCE(s.status, 'none') = 'none' AND s.subscription_id IS NULL")
    rows = conn.execute(
        "SELECT u.id, u.email FROM users u LEFT JOIN welcome_emails w ON w.user_id = u.id "
        "LEFT JOIN subscriptions s ON s.user_id = u.id "
        f"WHERE u.created_at <= ? AND u.created_at > ? AND COALESCE(w.off, 0) = 0 AND w.sent{step} IS NULL "
        f"AND COALESCE(w.tries, 0) < ?{before} ORDER BY u.created_at",
        (now - a * DAY_S, now - b * DAY_S, TRIES)).fetchall()
    out = [(int(r[0]), str(r[1] or "").strip()) for r in rows]
    out = [(u, e) for u, e in out if e and not SV.is_placeholder(e)]
    if step > 1:
        full = limits.reached(conn, now, among=[u for u, _ in out])
        out = [(u, e) for u, e in out if u not in full and not gate.comped(e)]
    return out


def _sent_today(conn, now: float) -> int:
    return sum(int(conn.execute(f"SELECT COUNT(*) FROM welcome_emails WHERE sent{n} > ?",
                                (now - DAY_S,)).fetchone()[0]) for n in WINDOWS)


def run(conn, now: float | None = None, send=None, site: str | None = None, web: Path = LC.WEB, log=print) -> int:
    """Send what is due; how many went. Nothing at all until `missing` is empty."""
    if os.environ.get(ENV, "").strip() != "1" or not postal():
        return 0
    if send is None:
        from engine import mailer
        if not mailer.configured():
            return 0
        send = mailer.send
    t = time.time() if now is None else float(now)
    site = site or LC._site()
    ensure_tables(conn)
    room = DAY_MAX - _sent_today(conn, t)
    daytime = HOURS[0] <= _dt.datetime.fromtimestamp(t, LC.ET).hour < HOURS[1]
    told = 0
    for step in (1, 2, 3) if daytime else (1,):
        if room <= 0:
            break
        records = _records(t, web) if step == 2 else (None, None)
        if step == 2 and not records[0]:
            continue
        for uid, to in due(conn, step, t)[:room]:
            conn.execute("INSERT OR IGNORE INTO welcome_emails (user_id, salt) VALUES (?, ?)",
                         (uid, secrets.token_urlsafe(16)))
            # Counted before it is tried, so a pass that dies mid-send
            # cannot repeat one email for ever.
            conn.execute("UPDATE welcome_emails SET tries = tries + 1 WHERE user_id = ?", (uid,))
            conn.commit()
            salt = conn.execute("SELECT salt FROM welcome_emails WHERE user_id = ?", (uid,)).fetchone()[0]
            room -= 1
            try:
                send(to, *message(step, site, link_token(uid, salt), records))
            except Exception as exc:                          # noqa: BLE001 — the next pass tries again
                log(f"welcome email {step}: one send failed ({type(exc).__name__})")
                continue
            conn.execute(f"UPDATE welcome_emails SET sent{step} = ?, tries = 0 WHERE user_id = ?", (t, uid))
            conn.commit()
            told += 1
    return told


def _cli() -> int:
    from engine import secrets as _local
    _local.load_local_secrets()
    site, now = LC._site(), time.time()
    records = _records(now, LC.WEB)
    for step in WINDOWS:
        got = message(step, site, "EXAMPLE", records)
        print(f"===== email {step} =====")
        print(f"Subject: {got[0]}\n\n{got[1]}" if got else "Not sent today: too few graded picks yesterday.\n")
    gaps = missing()
    print("Still to set: " + ", ".join(gaps) if gaps else "On: these are sending.")
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
