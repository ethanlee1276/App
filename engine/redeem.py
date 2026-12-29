"""Redemption codes — access granted without a payment.

Ethan, 2026-08-20: *"i also want a spot for discount codes. i want code
[the code] to give you 100% off 1 year."* (Its name lives on the box and
nowhere else since 2026-10-28: this repository is public, and a code in it
was a free year for anybody who read it.)

WHY THIS IS NOT A PADDLE COUPON, which is the obvious first answer.

A hundred-percent-off code means THERE IS NO PAYMENT. Routing a
zero-dollar transaction through a merchant of record buys nothing and
costs plenty: it needs a live Paddle account (there is not one yet), a
price object, a coupon object, and a webhook round-trip whose signature
verifier was flagged UNVERIFIED in the (since retired) `paddle.py`. Every one of those is
a way for a free grant to fail in production for a reason nobody can see.

A grant that involves no money should not travel through a payment
processor. So a redeemed code writes an entitlement directly, and Paddle
stays what it is: the thing that handles actual money, later.

The useful consequence is that the paywall can be switched ON before
Paddle is live. Comp addresses and redemption codes are then the two ways
in, both of them under Ethan's hand, and the site is genuinely gated
while the processor is still being set up.

WHERE CODES ARE DEFINED, AND WHY IT IS NOT THE DATABASE
-------------------------------------------------------
In the environment, exactly like `QB_COMP_EMAILS`, and for the same
reason: nothing reachable from the web may mint access. A table of codes
with an admin endpoint is one authentication bug away from being an
unlimited free-subscription generator, and that endpoint would have to be
written, guarded and kept guarded forever. An environment variable cannot
be written by an HTTP request at all.

    QB_CODES="EXAMPLECODE:12:100, ONEMONTH:1:25"
                    │        │   │
                    │        │   └── how many accounts may ever redeem it
                    │        └────── months of access granted
                    └─────────────── the code, case-insensitive

REDEMPTIONS are recorded in the database, because they are facts about
what happened and have to survive a restart, be counted against the cap,
and be auditable afterwards.

THE FOUR WAYS THIS COULD BE ABUSED, AND WHAT STOPS EACH
--------------------------------------------------------
* *Redeeming the same code repeatedly for infinite years.* One redemption
  per account per code, enforced by a primary key rather than by a check
  — a check races with itself under two simultaneous requests and a
  primary key does not.
* *Sharing a code with the world.* Every code carries a `max_uses`. The
  count and the insert happen under one write lock (accounts.one_writer),
  as do the count of wrong tries and the try itself, so requests arriving
  together are answered one after another and both limits hold.
* *Guessing a code.* Attempts are rate-limited per account, and a wrong
  code is answered with the same generic message and the same timing
  whether or not the code exists — a fast "no such code" and a slow
  "already used" together are an oracle for enumerating live codes.
* *Extending an expiry forever by re-redeeming after it lapses.* The
  grant is stored as an absolute paid-through date. Re-redeeming a code
  already redeemed is refused whether or not it has expired.

Standard library only. No fetches, no processor.
"""

from __future__ import annotations

import os
import re
import sqlite3
import time

#: Where codes are defined. See the module docstring for the format.
ENV_CODES = "QB_CODES"

#: A month, for turning "12 months" into a paid-through date. Calendar
#: months vary and a subscription boundary is not a legal deadline; 30.44
#: days is the mean Gregorian month and keeps a twelve-month grant within
#: a day of the anniversary.
MONTH_S = 30.44 * 24 * 3600

#: Codes are typed by hand off a screenshot or a group chat. Case and
#: surrounding space never mean anything; internal punctuation might, so
#: it is kept.
def normalize(code: str) -> str:
    return str(code or "").strip().upper()

#: What a code may contain. Letters, digits, dash and underscore — wide
#: enough for anything anyone would say out loud, narrow enough that a
#: code can never carry a comma or colon and break the env format it is
#: parsed out of.
CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{2,31}$")

#: Wrong attempts allowed per account per window before refusing to look.
MAX_ATTEMPTS = 8
ATTEMPT_WINDOW_S = 3600.0
#: And in a day: a person who mistyped a code needs a handful of tries, and
#: 20 leaves room for two bad hours (8 and 8) with some to spare.
MAX_ATTEMPTS_DAY = 20
DAY_S = 24 * 3600.0


def catalogue(env: dict | None = None) -> dict:
    """`{CODE: {"months": int, "max_uses": int}}` from the environment.

    Malformed entries are DROPPED rather than raising: this is parsed at
    request time, and one typo in a comma-separated list must not take
    the redemption endpoint down for every other code in it.
    """
    raw = (env or os.environ).get(ENV_CODES, "") or ""
    out: dict = {}
    for part in raw.split(","):
        bits = [b.strip() for b in part.split(":")]
        if len(bits) < 2:
            continue
        code = normalize(bits[0])
        if not CODE_RE.match(code):
            continue
        try:
            months = int(bits[1])
            uses = int(bits[2]) if len(bits) > 2 and bits[2] else 0
        except ValueError:
            continue
        if months <= 0 or months > 120:      # ten years is not a promo
            continue
        out[code] = {"months": months, "max_uses": max(0, uses)}
    return out


def init(conn) -> None:
    conn.executescript("""
      CREATE TABLE IF NOT EXISTS code_redemptions (
        code       TEXT NOT NULL,
        user_id    INTEGER NOT NULL
                   REFERENCES users(id) ON DELETE CASCADE,
        months     INTEGER NOT NULL,
        granted_to REAL NOT NULL,
        created_at REAL NOT NULL,
        PRIMARY KEY (code, user_id)
      );
      CREATE INDEX IF NOT EXISTS code_redemptions_user
        ON code_redemptions(user_id);
      -- Wrong guesses, so a code cannot be enumerated by brute force.
      CREATE TABLE IF NOT EXISTS code_attempts (
        user_id INTEGER NOT NULL,
        at      REAL NOT NULL
      );
      CREATE INDEX IF NOT EXISTS code_attempts_user
        ON code_attempts(user_id, at);
    """)
    conn.commit()


def _recent_attempts(conn, user_id: int, now: float, window: float = ATTEMPT_WINDOW_S) -> int:
    row = conn.execute(
        "SELECT COUNT(*) n FROM code_attempts WHERE user_id=? AND at > ?",
        (int(user_id), now - window)).fetchone()
    return int(row["n"] if row else 0)


def hold(conn, user_id: int, now: float) -> str:
    """Why this account may not try a code right now, or "": eight wrong
    ones in an hour, twenty in a day. Gifts (engine/gifts) share the count."""
    if _recent_attempts(conn, user_id, now) >= MAX_ATTEMPTS:
        return "Too many attempts. Try again in an hour."
    if _recent_attempts(conn, user_id, now, DAY_S) >= MAX_ATTEMPTS_DAY:
        return "Too many attempts today. Try again tomorrow."
    return ""


def refusals(conn, now: float, window: float = ATTEMPT_WINDOW_S) -> tuple[int, int]:
    """(wrong codes, accounts that typed them) lately, for the owner's alert."""
    try:
        row = conn.execute("SELECT COUNT(*), COUNT(DISTINCT user_id) FROM code_attempts WHERE at > ?",
                           (now - window,)).fetchone()
    except sqlite3.OperationalError:          # nobody has ever typed one
        return 0, 0
    return int(row[0]), int(row[1])


def _note_attempt(conn, user_id: int, now: float) -> None:
    conn.execute("INSERT INTO code_attempts(user_id, at) VALUES(?, ?)",
                 (int(user_id), now))
    # Keep the table from growing without bound; nothing older than the
    # window is ever read.
    conn.execute("DELETE FROM code_attempts WHERE at < ?",
                 (now - DAY_S,))


def uses(conn, code: str) -> int:
    row = conn.execute("SELECT COUNT(*) n FROM code_redemptions WHERE code=?",
                       (normalize(code),)).fetchone()
    return int(row["n"] if row else 0)


def granted_until(conn, user_id: int) -> float | None:
    """The furthest paid-through date any redeemed code gives this account.

    MAX, not sum: two codes are not additive, and the honest reading of
    "you hold a grant to March and a grant to June" is that you are
    covered until June.
    """
    row = conn.execute(
        "SELECT MAX(granted_to) g FROM code_redemptions WHERE user_id=?",
        (int(user_id),)).fetchone()
    g = row["g"] if row else None
    return float(g) if g else None


def active(conn, user_id: int, now: float | None = None) -> bool:
    until = granted_until(conn, user_id)
    return bool(until and until > (now if now is not None else time.time()))


class RedeemError(RuntimeError):
    """Refusal, with a message written for the person typing the code."""


def redeem(conn, user_id: int, code: str, now: float | None = None,
           env: dict | None = None, elsewhere: dict | None = None) -> dict:
    """Apply a code to an account. Raises RedeemError with a sentence.

    ONE GENERIC REFUSAL for "no such code" and for "that code is used
    up". Telling them apart tells an attacker which codes exist, and the
    person holding a real code sees neither message.

    `elsewhere` is ``{CODE: sentence}`` for codes that belong to a
    DIFFERENT system — today the Stripe checkout promos. Passed in as
    plain data rather than looked up, because this module grants access
    without money and must not acquire an import from the thing that
    moves money to do it; the caller already knows about both systems.
    Such a code is refused with the caller's sentence and does NOT count
    as a failed attempt: typing a real code into the wrong box is not a
    guess, and burning the hourly allowance for it would lock somebody
    out of the code they are holding.
    """
    from . import accounts as AC
    now = time.time() if now is None else now
    code = normalize(code)
    init(conn)
    with AC.one_writer(conn):
        return _redeem(conn, user_id, code, now, env, elsewhere)


def _redeem(conn, user_id: int, code: str, now: float, env, elsewhere) -> dict:
    """redeem's own reads and writes; the caller holds the write lock. A
    wrong try is committed before the refusal, or the refusal would take it
    back."""
    why = hold(conn, user_id, now)
    if why:
        raise RedeemError(why)

    codes = catalogue(env)
    spec = codes.get(code) if CODE_RE.match(code or "") else None

    # The already-redeemed case is checked BEFORE the generic refusal so
    # that a real holder re-typing their own code gets a true answer
    # rather than the decoy.
    mine = conn.execute(
        "SELECT granted_to FROM code_redemptions WHERE code=? AND user_id=?",
        (code, int(user_id))).fetchone()
    if mine:
        raise RedeemError("You have already used this code.")

    if not spec and code in (elsewhere or {}):
        # A CHECKOUT code typed into the redemption box. These are two
        # different systems — this one grants free months with no payment,
        # Stripe's takes a percentage off a real subscription — and the
        # person holding the code has no reason to know which box it goes
        # in. Telling them beats "that code is not valid", which reads as
        # "the code Ethan posted is broken".
        #
        # This says a promo EXISTS, which the generic refusal deliberately
        # never does. That is fine here and only here: a checkout promo is
        # a marketing code, printed on an Instagram post. There is nothing
        # to enumerate that is not already public. QB_CODES — the private
        # 100%-off grants — keep the decoy and the timing they had.
        #
        # It is not counted as a failed attempt either. Typing a real code
        # into the wrong box is not a guess, and burning the hourly
        # allowance for it would lock somebody out of the code they hold.
        raise RedeemError(str((elsewhere or {})[code]))

    if not spec or (spec["max_uses"] and uses(conn, code) >= spec["max_uses"]):
        _note_attempt(conn, user_id, now)
        conn.commit()
        raise RedeemError("That code is not valid.")

    months = int(spec["months"])
    # FROM NOW, not from an existing expiry. Stacking would let a code
    # with a hundred uses be walked forward by a hundred friends into one
    # account holding a decade.
    until = now + months * MONTH_S
    try:
        conn.execute(
            "INSERT INTO code_redemptions(code, user_id, months, granted_to,"
            " created_at) VALUES(?, ?, ?, ?, ?)",
            (code, int(user_id), months, until, now))
    except Exception as exc:                                  # noqa: BLE001
        # The primary key fired, which means a simultaneous request won
        # the race. That is the cap working, not an error worth a 500.
        raise RedeemError("You have already used this code.") from exc
    conn.commit()
    return {"code": code, "months": months, "granted_to": until}


def describe(conn, user_id: int, now: float | None = None) -> dict:
    """What the account page shows about codes on this account."""
    now = time.time() if now is None else now
    until = granted_until(conn, user_id)
    rows = conn.execute(
        "SELECT code, months, granted_to FROM code_redemptions "
        "WHERE user_id=? ORDER BY created_at DESC", (int(user_id),)).fetchall()
    return {
        "active": bool(until and until > now),
        "granted_to": until,
        "codes": [{"code": r["code"], "months": r["months"],
                   "granted_to": r["granted_to"]} for r in rows],
    }
