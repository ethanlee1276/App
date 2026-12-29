"""Sign up and sign in with a phone number: a code by text, through Twilio Verify.

Ethan, 2026-10-25, on Real's first screen: "you can either make an account
with an email or a phone number. So we should add that option as well."

OFF UNTIL IT IS CONFIGURED. Three values, set with `sudo ./deploy/setenv.sh`
and never written anywhere else:

    TWILIO_ACCOUNT_SID   the account
    TWILIO_AUTH_TOKEN    its secret
    TWILIO_VERIFY_SID    a Verify service (VA…), made in Twilio's console

Without all three, `configured()` is False, the page never offers the phone
option, and the two endpoints answer 503. Nothing here holds a code: Twilio
generates, texts and checks it, so a code never touches this server's disk
or logs.

WHAT IT COSTS, AND WHY IT IS FENCED. Each code sent is a paid text (Twilio
Verify bills per successful verification, plus the carrier's fee), and an
open "text this number" button is how SMS-pumping fraud runs up a bill:
somebody scripts it at premium-rate numbers abroad. So:
  * US and Canadian numbers only (+1, by area code), checked here before
    Twilio is asked, and at most PER_DAY codes in a day from the whole site;
  * at most PER_NUMBER sends to one number and PER_IP from one address an
    hour, in memory (Twilio's own Fraud Guard sits behind that);
  * a wrong code is answered the same way whatever was wrong.

A phone account has no password. It signs in the way it signed up — a
code — and its email column holds a non-deliverable placeholder
(`{digits}@phone.invalid`, `.invalid` being the name reserved for exactly
this) so every part of the site keyed on an account's address keeps
working; engine/mailer refuses to send to one.

Standard library only.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

ENV_SID, ENV_TOKEN, ENV_SERVICE = "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_VERIFY_SID"
API = "https://verify.twilio.com/v2/Services"
PER_NUMBER = 3
PER_IP = 6
WINDOW_S = 3600
PLACEHOLDER = "@phone.invalid"

_sent: dict = {}

#: A RIGHT CODE STAYS RIGHT UNTIL IT HAS LED TO AN ACCOUNT (28 December 2026, from the owner's "Phone codes refused" count).
#: Twilio approves a code once. But a new account can be sent back after that (its username is taken) with the right code
#: still in the box, and pressing again read "That code isn't right". So the code Twilio approved for a number is taken
#: again for KEEP_S, until an account answers to that number (`used`, called by engine/accounts). In memory, as a hash.
#: Twilio allows a code a handful of wrong guesses; so does this: KEEP_TRIES of them and the approved one is spent too.
KEEP_S = 600
KEEP_TRIES = 5
_approved: dict = {}                                 # number -> [the code's hash, good until, wrong guesses since]


class SmsUnavailable(RuntimeError):
    """Twilio is not configured, or would not answer. ``status``: its HTTP answer, 0 where there was none."""
    status = 0


#: Twilio's own prefixes: an account is AC…, a Verify service VA…. The two
#: sit a click apart in Twilio's console and are easy to swap (2026-10-26:
#: the account's went into both), and a swapped pair would put a button on
#: the page that fails on every tap — so a value of the wrong shape counts
#: as not set, and `python3 -m engine.smsverify --check` says which.
PREFIX = {ENV_SID: "AC", ENV_SERVICE: "VA"}
#: A Verify service needs a paid account (2026-10-27, Ethan: "I don't have a
#: paid twillo account so I don't get the VA key thing"): a free trial only
#: texts numbers its owner verified, five at most, and offers no service to
#: copy. The check says so rather than sending him looking for it.
WHERE = {ENV_SID: "the Account SID, on the console's home page",
         ENV_TOKEN: "the Auth Token, beside the Account SID",
         ENV_SERVICE: ("Verify → Services → Create new → Service SID, which Twilio offers once the "
                       "account is upgraded from its free trial (the API key option is not needed)")}


def problems(env=None) -> list:
    """What is missing or the wrong shape, in words; never a value."""
    e = os.environ if env is None else env
    out = []
    for k in (ENV_SID, ENV_TOKEN, ENV_SERVICE):
        v = str(e.get(k) or "").strip()
        if not v:
            out.append(f"{k} is not set — it is {WHERE[k]}.")
        elif k in PREFIX and not v.startswith(PREFIX[k]):
            also = " This one starts with AC, which is the Account SID." if k == ENV_SERVICE and v.startswith("AC") else ""
            out.append(f"{k} should start with {PREFIX[k]} — it is {WHERE[k]}.{also}")
    return out


def configured(env=None) -> bool:
    return not problems(env)


#: +1 IS TWENTY COUNTRIES. A text to the others' numbers costs many times a
#: US one, and a 900 number bills whoever calls it; toll-free and personal
#: numbers take no code. Puerto Rico, the US Virgin Islands, Guam, American
#: Samoa and the Northern Marianas are the US and stay (29 December 2026).
NOT_OURS = frozenset(
    "242 246 264 268 284 345 441 473 649 658 664 721 758 767 784 809 829 849 868 869 876 "    # other countries
    "900 700 456 710 500 521 522 523 524 525 526 527 528 529 533 544 566 577 588 "              # no place, or paid
    "800 822 833 844 855 866 877 888".split())                                                    # toll-free
#: Codes the whole site texts in a day. Each is about five cents, so this is
#: about $25 on the worst day; the phone option was off that day.
PER_DAY = 500


def normalize(phone) -> str:
    """``+1XXXXXXXXXX`` for a US or Canadian number, or "". The area code and
    exchange may not start with 0 or 1 (the North American plan's own rule),
    and the area code is one of theirs (NOT_OURS)."""
    d = re.sub(r"\D", "", str(phone or ""))
    if len(d) == 11 and d.startswith("1"):
        d = d[1:]
    if len(d) != 10 or d[0] in "01" or d[3] in "01" or d[:3] in NOT_OURS or d[1:3] == "11":
        return ""
    return "+1" + d


def placeholder_email(phone: str) -> str:
    return re.sub(r"\D", "", phone) + PLACEHOLDER


def is_placeholder(email) -> bool:
    return str(email or "").lower().endswith(PLACEHOLDER)


def say(phone: str) -> str:
    """``(555) 201-4567`` for a page; the stored form stays E.164."""
    d = re.sub(r"\D", "", phone)[-10:]
    return f"({d[:3]}) {d[3:6]}-{d[6:]}" if len(d) == 10 else phone


def allow(phone: str, ip: str, now: float | None = None) -> bool:
    """Room for one more text to this number from this address."""
    t = time.time() if now is None else now
    for k in list(_sent):
        _sent[k] = [x for x in _sent[k] if t - x < (86400 if k == "day" else WINDOW_S)]
        if not _sent[k]:
            _sent.pop(k)
    if len(_sent.get(f"n:{phone}", [])) >= PER_NUMBER or len(_sent.get(f"i:{ip}", [])) >= PER_IP:
        return False
    if len(_sent.get("day", [])) >= PER_DAY:
        from . import seclog
        seclog.event("phone_start", "day_full")
        return False
    _sent.setdefault("day", []).append(t)
    _sent.setdefault(f"n:{phone}", []).append(t)
    _sent.setdefault(f"i:{ip}", []).append(t)
    return True


def _request(path: str, form: dict, env=None, opener=None) -> dict:
    """NOTHING FROM THE AUTH HEADER EVER REACHES AN EXCEPTION, as with
    engine/billing's Stripe calls: the token in a traceback is the token in
    a log file."""
    e = os.environ if env is None else env
    sid, token, service = (str(e.get(k) or "").strip() for k in (ENV_SID, ENV_TOKEN, ENV_SERVICE))
    if not (sid and token and service):
        raise SmsUnavailable("Phone sign-in is not switched on.")
    req = urllib.request.Request(
        f"{API}/{service}/{path}", data=urllib.parse.urlencode(form).encode(),
        headers={"Authorization": "Basic " + base64.b64encode(f"{sid}:{token}".encode()).decode(),
                 "Content-Type": "application/x-www-form-urlencoded"}, method="POST")
    try:
        with (opener or urllib.request.urlopen)(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        err = SmsUnavailable(f"Twilio refused the request (HTTP {exc.code}).")
        err.status = int(exc.code)
        raise err from None
    except Exception:                                        # noqa: BLE001
        raise SmsUnavailable("Could not reach Twilio.") from None


def start(phone: str, env=None, opener=None) -> bool:
    """Text a code to this number. True when Twilio says one is on its way."""
    out = _request("Verifications", {"To": phone, "Channel": "sms"}, env, opener)
    return str(out.get("status") or "") == "pending"


def used(phone: str) -> None:
    """An account answers to this number now: the code that proved it is spent (KEEP_S)."""
    _approved.pop(str(phone or ""), None)


def check(phone: str, code, env=None, opener=None, now: float | None = None) -> bool:
    """True only when Twilio approves this code for this number, or did within KEEP_S and nothing came of it yet."""
    c = re.sub(r"\D", "", str(code or ""))
    if not 4 <= len(c) <= 10:
        return False
    t = time.time() if now is None else now
    for k in [k for k, held in list(_approved.items()) if held[1] <= t]:
        _approved.pop(k, None)
    mark = hashlib.sha256(f"{phone}:{c}".encode()).hexdigest()
    held = _approved.get(phone)
    if held:
        if hmac.compare_digest(held[0], mark):
            return True
        held[2] += 1
        if held[2] >= KEEP_TRIES:
            _approved.pop(phone, None)
    try:
        out = _request("VerificationCheck", {"To": phone, "Code": c}, env, opener)
    except SmsUnavailable as exc:
        # 404 is Twilio's word for a code that ran out or was used. Anything else is no answer at all, and a right code
        # may have been refused: the owner's desk counts those apart (engine/ownerdesk SEC_LINES), never the number.
        if exc.status != 404:
            from . import seclog
            seclog.event("phone_check", "unavailable", status=exc.status)
        return False
    if str(out.get("status") or "") != "approved":
        return False
    _approved[phone] = [mark, t + KEEP_S, 0]
    return True


if __name__ == "__main__":
    import sys
    if sys.argv[1:] != ["--check"]:
        sys.exit("usage: python3 -m engine.smsverify --check")
    from engine import secrets as _s
    _s.load_local_secrets()
    found = problems()
    print("\n".join(found) if found else "All three Twilio values are set and the right shape.")
    sys.exit(1 if found else 0)
