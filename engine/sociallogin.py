"""Browser-bound OAuth code flows. No provider tokens persist beyond a callback."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import sqlite3
import time
from urllib import parse, request

from . import accounts as A

# authorization, token, userinfo, scopes
PROVIDERS = {
    "google": ("https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token",
               "https://openidconnect.googleapis.com/v1/userinfo", "openid email"),
    "discord": ("https://discord.com/oauth2/authorize", "https://discord.com/api/oauth2/token",
                "https://discord.com/api/users/@me", "identify email"),
    "apple": ("https://appleid.apple.com/auth/authorize", "https://appleid.apple.com/auth/token", "", "email"),
}
COOKIE = "__Host-qb-login"
TTL = 600


def _keys(name):
    prefix = "QB_" + name.upper()
    return tuple(os.environ.get(prefix + key, "").strip() for key in ("_CLIENT_ID", "_CLIENT_SECRET"))


def enabled():
    if not A.site_url().startswith("https://"):
        return []
    names = [n for n in PROVIDERS if all(_keys(n))]
    if "apple" in names:
        try:
            from jwt import PyJWKClient
            from jwt.algorithms import RSAAlgorithm
        except ImportError:
            names.remove("apple")
    return names


def _redirect(name):
    return A.site_url() + "/api/account/social/" + name


def _digest(value):
    return hashlib.sha256(value.encode()).digest()


def _schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS login_flows (
        state BLOB PRIMARY KEY, browser BLOB, provider TEXT, expires REAL,
        verifier TEXT, signup INTEGER, referral TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS login_identities (
        provider TEXT, subject TEXT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        PRIMARY KEY(provider, subject))""")


def begin(conn, body):
    name = body.get("provider")
    if name not in enabled() or body.get("mode") not in ("signup", "login"):
        raise ValueError("Unavailable sign-in option.")
    signup = body["mode"] == "signup"
    if signup and body.get("confirmed") is not True:
        raise ValueError("Confirm you are 21 or older and accept the Terms and Privacy Policy.")
    state, browser, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    _schema(conn)
    with conn:
        conn.execute("DELETE FROM login_flows WHERE expires<=?", (time.time(),))
        conn.execute("INSERT INTO login_flows VALUES(?,?,?,?,?,?,?)",
                     (_digest(state), _digest(browser), name, time.time() + TTL, verifier, int(signup),
                      str(body.get("ref") or "")[:16] if signup else ""))
    auth, _, _, scope = PROVIDERS[name]
    args = dict(client_id=_keys(name)[0], redirect_uri=_redirect(name), state=state,
                response_type="code", scope=scope)
    if name == "apple":
        args.update(response_mode="form_post", nonce=verifier)
    else:
        args.update(code_challenge_method="S256",
                    code_challenge=base64.urlsafe_b64encode(_digest(verifier)).decode().rstrip("="))
    return auth + "?" + parse.urlencode(args), browser


def _consume(conn, name, state, browser):
    if not state or not browser or name not in enabled():
        return None
    _schema(conn)
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT verifier, signup, referral FROM login_flows WHERE state=? AND browser=? "
                           "AND provider=? AND expires>?", (_digest(state), _digest(browser), name, time.time())).fetchone()
        if row:
            conn.execute("DELETE FROM login_flows WHERE state=?", (_digest(state),))
        return row


def _json(url, data=None, token=None):
    headers = {"Accept": "application/json", "User-Agent": "QellysBook/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = request.Request(url, data=parse.urlencode(data).encode() if data else None, headers=headers)
    # Only fixed HTTPS endpoints may receive credentials. Never follow redirects.
    with request.build_opener(_NoRedirect()).open(req, timeout=10) as r:
        return json.loads(r.read(65536))


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def identity(name, code, verifier):
    _, endpoint, info, _ = PROVIDERS[name]
    client, secret = _keys(name)
    form = dict(grant_type="authorization_code", client_id=client, client_secret=secret,
                code=code, redirect_uri=_redirect(name))
    if name != "apple":
        form["code_verifier"] = verifier
    result = _json(endpoint, form)
    if name == "apple":
        import jwt
        token = result["id_token"]
        key = jwt.PyJWKClient("https://appleid.apple.com/auth/keys", timeout=10).get_signing_key_from_jwt(token)
        user = jwt.decode(token, key.key, algorithms=["RS256"], audience=client, issuer="https://appleid.apple.com",
                          options={"require": ["sub", "exp", "iat", "nonce"]})
        if user["nonce"] != verifier:
            raise ValueError("Wrong login")
    else:
        user = _json(info, token=result["access_token"])
    sub = user.get("id" if name == "discord" else "sub")
    verified = user.get("verified" if name == "discord" else "email_verified")
    if not isinstance(sub, str) or not 0 < len(sub) <= 255:
        raise ValueError("Missing identity")
    email = user.get("email") if verified is True or (name == "apple" and verified == "true") else None
    return sub, A.normalize_email(email)


def finish(conn, name, state, browser, code):
    flow = _consume(conn, name, state, browser)
    if not flow or not code:
        return "retry", None
    verifier, signup, referral = flow
    subject, email = identity(name, code, verifier)
    # An email match alone must never authenticate or attach to an existing user.
    try:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT user_id FROM login_identities WHERE provider=? AND subject=?",
                               (name, subject)).fetchone()
            if row:
                uid = row[0]
                if A.suspended(conn, uid):
                    return "suspended", None
                return "returning", uid
            if not signup:
                return "signup", None
            if not A.email_ok(email):
                return "email", None
            now = time.time()
            uid = conn.execute("INSERT INTO users (email,verifier,created_at,age_confirmed,terms_accepted_at) "
                               "VALUES (?,?,?,1,?)", (email, A.hash_password(secrets.token_urlsafe(32)),
                                                       now, now)).lastrowid
            conn.execute("INSERT INTO login_identities VALUES(?,?,?)", (name, subject, uid))
    except sqlite3.IntegrityError:
        return "existing", None
    A._consented(conn, uid)
    if referral:
        try:
            from . import referrals
            referrals.attach(conn, uid, referral)
        except Exception:
            pass  # A referral failure must not strand a new account.
    return "created", uid
