"""The two emails: this morning's card, and last night's result.

Ethan, 2026-08-25: *"Comms — email makes it a company. Push
notifications make it a habit; email makes it an institution. A morning
'Today's Card' digest and a nightly settle recap, same content as the
site's anchor moments."*

WHAT THIS MODULE IS, AND WHAT IT DELIBERATELY IS NOT
---------------------------------------------------
It BUILDS the two digests and it does not send them. Sending needs
three things this repo does not have and cannot invent: a delivery
provider, DNS records on qellysbook.com (SPF, DKIM and DMARC — without
them mail from a DigitalOcean droplet is filed as spam or refused
outright, and DO blocks port 25 on new accounts anyway), and a working
unsubscribe. `engine/mailer.py` is the one-function seam where a
provider plugs in, and it refuses loudly rather than pretending. See
docs/EMAIL.md for the three steps in order.

Which means what is here is the part that is actually hard — the
content, the gate discipline and the opt-in — and the part that is
missing is a credential.

THE GATE APPLIES TO AN EMAIL, AND MORE STRICTLY THAN TO A PAGE
--------------------------------------------------------------
A page is fetched by somebody who is signed in right now. An email is a
copy of the product that leaves the building, gets forwarded, and sits
in an inbox indefinitely. So `build` takes `entitled` and an unentitled
digest carries COUNTS and free facts only — the same locked-state
honesty `gate.redact` gives a board ("14 picks behind the subscription")
rather than an empty message that looks like a quiet night.

The morning digest is the card; the nightly one is the result. The
result is free by the same rule record.json is: it is the evidence, and
a proof nobody can read persuades nobody.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import re
import sqlite3
import secrets
from pathlib import Path

from engine import gate
from engine.db import column_exists_or_raise

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"

#: How many picks a morning digest names before it stops listing and
#: starts counting. An email is a nudge to open the site, not a
#: replacement for it — and a message with thirty rows in it is one
#: nobody reads twice.
MAX_PICKS = 5

SITE = "https://qellysbook.com"

BOARDS = (
    ("mlb", "mlb_recommendations.json", "MLB"),
    ("nfl", "recommendations.json", "NFL"),
    ("cfb", "cfb.json", "College football"),
    ("nba", "nba.json", "NBA"),
    ("wnba", "wnba.json", "WNBA"),
    ("cbb", "cbb.json", "NCAAB"),
)


# --- the opt-in --------------------------------------------------------------

def ensure_tables(conn) -> None:
    """The mailing list, beside the accounts.

    One row per account that has asked for mail, with the token that
    turns an unsubscribe link into a single click. A LIST YOU CANNOT
    LEAVE IS NOT A LIST, it is a complaint — and in the US it is also
    illegal, which is the smaller of the two reasons.
    """
    conn.execute("""CREATE TABLE IF NOT EXISTS digest_optin (
        user_id     INTEGER PRIMARY KEY,
        morning     INTEGER NOT NULL DEFAULT 0,
        nightly     INTEGER NOT NULL DEFAULT 0,
        token       TEXT NOT NULL,
        created_at  INTEGER NOT NULL DEFAULT 0
    )""")
    # NO TOKEN AT REST (audit E-12, roadmap #52). A link's token is now an
    # HMAC of (user, salt) under a key that is not in the database, so a
    # copy of the accounts DB unsubscribes nobody. `token` keeps the clear
    # tokens already sitting in inboxes, honoured until `legacy_until`
    # (set when a row first gets a salt) and then blanked.
    #
    # The read is a fast path, not a lock: `ensure_tables` runs on every
    # opt-in read from a threaded server, so on the first pass after a
    # deploy two requests both see the column missing and both ALTER it.
    # Eight of sixteen threads raised `duplicate column name: salt` here
    # (nightly run, 2026-10-27), and a raise out of ensure_tables is a 500
    # on the request that was unlucky. Only the duplicate is swallowed —
    # a lock must still raise (audit 2026-09-30, F-10).
    cols = {r[1] for r in conn.execute("PRAGMA table_info(digest_optin)")}
    for col, kind in (("salt", "TEXT"), ("legacy_until", "INTEGER")):
        if col in cols:
            continue
        try:
            conn.execute(f"ALTER TABLE digest_optin ADD COLUMN {col} {kind}")
        except sqlite3.OperationalError as exc:
            column_exists_or_raise(exc)
    conn.commit()


#: How long a clear token already delivered keeps working after its row
#: moves to derived links — past any reasonable "I'll read it later".
LEGACY_TOKEN_DAYS = 60
_UNSUB_KEY: list = []
_DERIVED = re.compile(r"(\d{1,12})\.([A-Za-z0-9_-]{24,64})")


def unsub_key_path() -> Path:
    return ROOT / "data" / "unsub.key"


def _unsub_key() -> bytes:
    """QB_UNSUB_KEY when set, else a random key kept at data/unsub.key
    (0600, gitignored), minted on first use."""
    if _UNSUB_KEY:
        return _UNSUB_KEY[0]
    env = os.environ.get("QB_UNSUB_KEY", "").strip()
    key = env.encode() if env else b""
    if not key:
        try:
            key = unsub_key_path().read_bytes().strip()
        except OSError:
            key = b""
    if len(key) < 16:
        key = secrets.token_hex(32).encode()
        try:
            unsub_key_path().parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(unsub_key_path()), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(key)
        except OSError:
            pass
    _UNSUB_KEY.append(key)
    return key


def link_token(user_id: int, salt: str) -> str:
    """The token a link carries: the user and a MAC over (user, salt)."""
    import base64
    import hashlib
    import hmac
    mac = hmac.new(_unsub_key(), f"unsub:{int(user_id)}:{salt}".encode(),
                   hashlib.sha256).digest()
    return f"{int(user_id)}." + base64.urlsafe_b64encode(mac).decode().rstrip("=")[:32]


def _salt_for(conn, user_id: int) -> str:
    """The row's salt, minting one (and starting the legacy clock) if the
    row predates derived links."""
    import time
    row = conn.execute("SELECT salt, token FROM digest_optin WHERE user_id=?",
                       (int(user_id),)).fetchone()
    if row is None:
        return ""
    if row["salt"]:
        return row["salt"]
    salt = secrets.token_urlsafe(16)
    until = int(time.time()) + LEGACY_TOKEN_DAYS * 86400 if row["token"] else None
    conn.execute("UPDATE digest_optin SET salt=?, legacy_until=? WHERE user_id=?",
                 (salt, until, int(user_id)))
    conn.commit()
    return salt


def optin_get(conn, user_id: int) -> dict:
    ensure_tables(conn)
    row = conn.execute("SELECT morning, nightly FROM digest_optin "
                       "WHERE user_id=?", (int(user_id),)).fetchone()
    if row is None:
        return {"morning": False, "nightly": False, "token": ""}
    return {"morning": bool(row["morning"]), "nightly": bool(row["nightly"]),
            "token": link_token(user_id, _salt_for(conn, user_id))}


def optin_set(conn, user_id: int, morning: bool, nightly: bool) -> dict:
    """Turn either digest on or off. Returns the stored state.

    The token is minted once and KEPT across changes: an unsubscribe
    link in a message sent last week has to keep working, and re-minting
    on every toggle would quietly break every link already delivered.
    """
    import time
    ensure_tables(conn)
    # A new row stores a salt and NO token; an existing row keeps its salt
    # (and so its links) across every toggle.
    conn.execute(
        "INSERT INTO digest_optin (user_id, morning, nightly, token, created_at, salt) "
        "VALUES (?,?,?,'',?,?) ON CONFLICT(user_id) DO UPDATE SET "
        "morning=excluded.morning, nightly=excluded.nightly",
        (int(user_id), 1 if morning else 0, 1 if nightly else 0,
         int(time.time()), secrets.token_urlsafe(16)))
    conn.commit()
    token = link_token(user_id, _salt_for(conn, user_id))
    return {"morning": bool(morning), "nightly": bool(nightly), "token": token}


def unsubscribe(conn, token: str) -> bool:
    """One click, no sign-in, both digests off.

    NO SIGN-IN ON PURPOSE. An unsubscribe that asks somebody to remember
    a password is an unsubscribe that becomes a spam report instead. The
    token is unguessable and can do exactly one thing.
    """
    import hmac
    import time
    tok = str(token or "").strip()
    if not tok or len(tok) < 16:
        return False
    if tok.startswith("welcome-"):
        # The welcome emails are their own list: the link in one stops
        # those and nothing else (engine/welcome).
        from engine import welcome
        return welcome.unsubscribe(conn, tok)
    ensure_tables(conn)
    m = _DERIVED.fullmatch(tok)
    if m:
        uid = int(m.group(1))
        row = conn.execute("SELECT salt FROM digest_optin WHERE user_id=?",
                           (uid,)).fetchone()
        if row is None or not row["salt"] or not hmac.compare_digest(
                link_token(uid, row["salt"]), tok):
            return False
        cur = conn.execute("UPDATE digest_optin SET morning=0, nightly=0 "
                           "WHERE user_id=?", (uid,))
    else:
        # A clear token from a message sent before derived links, honoured
        # until its row's legacy window closes.
        cur = conn.execute(
            "UPDATE digest_optin SET morning=0, nightly=0 WHERE token=? AND token!='' "
            "AND (legacy_until IS NULL OR legacy_until > ?)", (tok, int(time.time())))
    conn.commit()
    return cur.rowcount > 0


def recipients(conn, kind: str) -> list[dict]:
    """Everyone who asked for this digest, with their address.

    Reads the accounts table by join rather than storing an address
    here: two copies of somebody's email is one that goes stale the day
    they change it, and the wrong one is a message delivered to an
    address they thought they had removed.
    """
    if kind not in ("morning", "nightly"):
        return []
    import time
    ensure_tables(conn)
    # Close the legacy windows that have run out: the clear token goes.
    conn.execute("UPDATE digest_optin SET token='' WHERE legacy_until IS NOT NULL "
                 "AND legacy_until < ? AND token!=''", (int(time.time()),))
    conn.commit()
    rows = conn.execute(
        f"SELECT u.id, u.email FROM digest_optin d "
        f"JOIN users u ON u.id = d.user_id WHERE d.{kind} = 1").fetchall()
    return [{"user_id": r["id"], "email": r["email"],
             "token": link_token(r["id"], _salt_for(conn, r["id"]))}
            for r in rows]


# --- reading what the site already published ---------------------------------

def _load(path: Path) -> dict:
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def _board(file: str, web: Path) -> dict:
    return _load(gate.board_source(Path(web) / "data" / file))


def card_rows(web: Path = WEB) -> list[dict]:
    """Today's recommended picks across every league, best EV first."""
    out = []
    for sport, file, label in BOARDS:
        board = _board(file, web)
        for r in board.get("recommendations") or []:
            if not isinstance(r, dict) or not r.get("recommended"):
                continue
            out.append({
                "sport": sport, "league": label,
                "player": r.get("player") or "",
                "market": r.get("market_label") or r.get("market") or "",
                "side": r.get("side") or "",
                "line": r.get("line"),
                "odds": r.get("odds"),
                "book": r.get("book") or "",
                "ev": r.get("ev_per_unit"),
                "slug": f"{_slug(r.get('player'))}-{_slug(r.get('market'))}",
            })
    out.sort(key=lambda r: -(r["ev"] or 0))
    return out


def _slug(text) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "-", str(text or "")).strip("-").lower()
    return s


def last_night(web: Path = WEB) -> dict | None:
    """Last night's graded line, off the feed's own settle_recap event.

    The SAME event the site's anchor moment reads, deliberately: the
    email and the page must not be able to disagree about what last
    night was, and a second computation of "how did we do" is a second
    answer waiting to differ from the first.
    """
    feed = _board("feed.json", web)
    recaps = [e for e in feed.get("events") or []
              if isinstance(e, dict) and e.get("kind") == "settle_recap"]
    if not recaps:
        return None
    recaps.sort(key=lambda e: str(e.get("date") or ""))
    # The feed carries one recap PER SPORT since 2026-09-14; the email's
    # one line is every league's night added up, on the newest night.
    date = recaps[-1].get("date")
    night = [e for e in recaps if e.get("date") == date]
    return {"date": date,
            "w": sum(int(e.get("w", 0) or 0) for e in night),
            "l": sum(int(e.get("l", 0) or 0) for e in night),
            "p": sum(int(e.get("p", 0) or 0) for e in night),
            "net_u": round(sum(float(e.get("net_u", 0) or 0) for e in night), 2)}


def night_name(date, today: _dt.date | None = None) -> str:
    """"Last night’s" for yesterday's line, "Sunday’s" for an older one.

    A night's line comes out once its last pick is graded, which for football can be two days on; the sign-up page
    said "Last night 11–13" of 28 December on the 30th. And WHOSE line it is goes with it, every time it is said: it
    counts the Edge picks alone (17 of the 189 picks graded for 29 December, beside the reports' and the parlays)."""
    today = today or _dt.date.today()
    try:
        day = _dt.date.fromisoformat(str(date or "")[:10])
    except ValueError:
        return "The last night’s"
    return "Last night’s" if day == today - _dt.timedelta(days=1) else f"{day:%A}’s"


#: THE NIGHT'S PARLAYS AND SGPX (9 December 2026). The owner, over the morning alert ("Last night: 30–19, +0.9u"):
#: "these notifications should also include a record from the same game parlays and same game parlay X's and all that
#: shit from that date. Because I know the parlays from last night from NBA made a lot of units or money, and it's not
#: being shown in this notification". The night's line is the picks' (the feed's settle_recap, above); the game's own
#: parlays and the SGPX tickets are graded on the Record, each family day by day at the price we took
#: (record.json ``everything``: engine/ledger), and the alert and the email carry that same day's lines beside it.
#: 8 December read: game parlays 31–90, +24.56u; SGPX 10–32, −14.14u.
PARTS = (("game_parlays", "Game parlays"), ("sgpx", "SGPX"))


def night_parts(date, web: Path = WEB) -> list[dict]:
    """``[{"key", "label", "w", "l", "p", "net_u"}]``: each family in PARTS the Record graded on ``date``, in that
    order, off the record's small head (record_head.json) and else the record itself; [] for a night with none."""
    if not date:
        return []
    rec = _load(Path(web) / "data" / "record_head.json")
    if not isinstance(rec.get("everything"), dict):
        rec = _load(Path(web) / "data" / "record.json")
    every = rec.get("everything") if isinstance(rec.get("everything"), dict) else {}
    out = []
    for key, label in PARTS:
        fam = every.get(key) if isinstance(every.get(key), dict) else {}
        for d in fam.get("curve") or []:
            if not isinstance(d, dict) or str(d.get("date") or "") != str(date):
                continue
            try:
                w, l, p = int(d.get("w") or 0), int(d.get("l") or 0), int(d.get("p") or 0)
                u = round(float(d.get("day_u") or 0), 2)
            except (TypeError, ValueError):
                break
            if w or l:
                out.append({"key": key, "label": label, "w": w, "l": l, "p": p, "net_u": u})
            break
    return out


def parts_words(parts: list) -> str:
    """"Game parlays 31–90, +24.6u · SGPX 10–32, −14.1u": the night's families, units to one place."""
    def one(x):
        u = float(x.get("net_u") or 0)
        push = f"–{x['p']}" if x.get("p") else ""
        return f"{x['label']} {x['w']}–{x['l']}{push}, {'+' if u >= 0 else '−'}{abs(u):.1f}u"
    return " · ".join(one(x) for x in parts or [])


# --- the two messages --------------------------------------------------------

def _price(odds) -> str:
    try:
        n = int(odds)
    except (TypeError, ValueError):
        return ""
    return f"+{n}" if n > 0 else str(n)


def _esc(text) -> str:
    return (str(text or "").replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def morning(entitled: bool = True, web: Path = WEB,
            token: str = "") -> dict | None:
    """Today's card. None when there is nothing to send.

    NOTHING TO SEND IS A REAL ANSWER. A daily email that arrives on a
    day with no picks, saying there are no picks, teaches people to
    filter it — and this model passes often enough that it would happen
    most weeks in February.
    """
    rows = card_rows(web)
    if not rows:
        return None
    n = len(rows)
    leagues = sorted({r["league"] for r in rows})
    subject = (f"Today's card: {n} Edge pick{'' if n == 1 else 's'} "
               f"({', '.join(leagues)})")
    if not entitled:
        text = (f"{n} Edge pick{'' if n == 1 else 's'} on the board today across "
                f"{', '.join(leagues)}.\n\n"
                "They are behind the subscription — the record that says "
                "whether they are worth it is not:\n"
                f"{SITE}/record\n")
        body = (f"<p><b>{n} Edge pick{'' if n == 1 else 's'}</b> on the board today "
                f"across {_esc(', '.join(leagues))}.</p>"
                "<p>They are behind the subscription. The record that says "
                "whether they are worth it is not — "
                f'<a href="{SITE}/record">every pick graded in public</a>.</p>')
        return _wrap(subject, text, body, token)
    shown = rows[:MAX_PICKS]
    lines = []
    html_rows = []
    for r in shown:
        line = "" if r["line"] is None else f" {r['line']}"
        pick = f"{r['side']}{line} {r['market']}".strip()
        lines.append(f"  {r['player']} — {pick} {_price(r['odds'])}"
                     f"{'  (' + r['book'] + ')' if r['book'] else ''}")
        html_rows.append(
            f'<tr><td style="padding:6px 12px 6px 0"><b>{_esc(r["player"])}</b>'
            f'<br><span style="color:#8b8178">{_esc(r["league"])}</span></td>'
            f'<td style="padding:6px 12px 6px 0">{_esc(pick)}</td>'
            f'<td style="padding:6px 0"><b>{_esc(_price(r["odds"]))}</b></td></tr>')
    more = n - len(shown)
    text = (f"{n} Edge pick{'' if n == 1 else 's'} on the board today.\n\n"
            + "\n".join(lines)
            + (f"\n\n  …and {more} more on the board.\n" if more else "\n")
            + f"\nThe full card, with the reasoning on every one:\n{SITE}\n")
    body = (f"<p><b>{n} Edge pick{'' if n == 1 else 's'}</b> on the board today.</p>"
            f'<table style="border-collapse:collapse">{"".join(html_rows)}</table>'
            + (f'<p style="color:#8b8178">…and {more} more on the board.</p>'
               if more else "")
            + f'<p><a href="{SITE}">The full card, with the reasoning on every '
              "one →</a></p>")
    return _wrap(subject, text, body, token)


def nightly(web: Path = WEB, token: str = "", today: _dt.date | None = None) -> dict | None:
    """Last night, graded. Free — it is the evidence, not the product."""
    rec = last_night(web)
    if not rec:
        return None
    settled = (rec["w"] or 0) + (rec["l"] or 0) + (rec["p"] or 0)
    if not settled:
        return None
    net = rec["net_u"] or 0
    line = f"{rec['w']}-{rec['l']}" + (f"-{rec['p']}" if rec["p"] else "")
    sign = "+" if net >= 0 else ""
    subject = f"{night_name(rec['date'], today)} Edge picks: {line}, {sign}{net}u"
    # …and the night's game parlays and SGPX tickets, off the Record (night_parts)
    parts = parts_words(night_parts(rec["date"], web))
    # A parlay has no closing price to be graded against, and its price is the one we said to take (29 December 2026).
    ours = ("Every pick is journaled at the price it was published at and graded against the close as well as the result; "
            "every parlay at the price we said to take, not a book's quote. The ones that lost are in it."
            if parts else "Every one of those is journaled at the price it was published at and graded against the close "
            "as well as the result, including the ones that lost.")
    text = (f"Edge picks {line}, {sign}{net}u.\n"
            + (f"{parts}.\n" if parts else "") + f"\n{ours}\n\n{SITE}/record\n")
    body = (f'<p style="font-size:22px">Edge picks <b>{_esc(line)}</b> '
            f'<b>{_esc(sign + str(net))}u</b></p>'
            + (f"<p><b>{_esc(parts)}</b></p>" if parts else "") + f"<p>{_esc(ours)}</p>"
            f'<p><a href="{SITE}/record">The whole record →</a></p>')
    return _wrap(subject, text, body, token)


def _wrap(subject: str, text: str, body_html: str, token: str) -> dict:
    """One message, both parts, with the unsubscribe on every copy.

    THE FOOTER IS NOT OPTIONAL and it is not decoration: an email
    without a working unsubscribe is what turns a reader into a spam
    report, and one spam report costs more deliverability than a hundred
    opens earn. It rides here rather than in each builder so a new
    digest cannot ship without it.
    """
    # In the PATH, not a query string (audit E-12): the server's request
    # log redacts the segment, and nothing downstream logs it as a param.
    link = f"{SITE}/unsubscribe/{token}" if token else f"{SITE}/account"
    foot_text = ("\n—\nYou are getting this because you asked for it on your "
                 f"Qellys Book account.\nStop these emails: {link}\n"
                 "This is analysis, not advice. No bets are taken here.\n")
    foot_html = (
        '<hr style="border:0;border-top:1px solid #2a2622;margin:22px 0">'
        '<p style="color:#8b8178;font-size:12px">You are getting this because '
        "you asked for it on your Qellys Book account. "
        f'<a href="{link}" style="color:#8b8178">Stop these emails</a>.<br>'
        "This is analysis, not advice. No bets are taken here.</p>")
    html = ('<div style="background:#0b0906;color:#f5efe6;padding:26px;'
            'font-family:system-ui,-apple-system,sans-serif;max-width:600px">'
            f'<p style="color:#e8b64c;font-weight:700;letter-spacing:.04em">'
            "QELLYS BOOK</p>"
            f"{body_html}{foot_html}</div>")
    return {"subject": subject, "text": text + foot_text, "html": html}


def build(kind: str, entitled: bool = True, web: Path = WEB,
          token: str = "") -> dict | None:
    if kind == "morning":
        return morning(entitled=entitled, web=web, token=token)
    if kind == "nightly":
        return nightly(web=web, token=token)
    return None
