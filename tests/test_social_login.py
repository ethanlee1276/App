"""Provider sign-in never links by email or creates an account without consent."""
import http.client
import json
import os
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse, urlencode

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server
from engine import accounts as A, sociallogin as S

BASE = "https://example.test"
ENV = {"QB_SITE_URL": BASE, "QB_GOOGLE_CLIENT_ID": "example", "QB_GOOGLE_CLIENT_SECRET": "dummy"}
SIGNUP = dict(mode="signup", provider="google", confirmed=True)


def _start(conn, **changes):
    url, browser = S.begin(conn, {**SIGNUP, **changes})
    query = parse_qs(urlparse(url).query)
    assert query["redirect_uri"] == [BASE + "/api/account/social/google"]
    assert query["code_challenge_method"] == ["S256"]
    return query["state"][0], browser


def test_consent_and_browser_binding():
    with patch.dict(os.environ, ENV), tempfile.TemporaryDirectory() as d:
        conn = A.connect(Path(d) / "test.db")
        for change in ({"confirmed": False}, {"confirmed": "false"}, {"provider": "other"}):
            try:
                _start(conn, **change)
            except ValueError:
                continue
            raise AssertionError(change)
        state, browser = _start(conn)
        with patch.object(S, "identity") as identity:
            assert S.finish(conn, "google", state, "different", "code") == ("retry", None)
            assert S.finish(conn, "google", state, browser, "") == ("retry", None)
            assert S.finish(conn, "google", state, browser, "code") == ("retry", None)
            state, browser = _start(conn)
            with conn:
                conn.execute("UPDATE login_flows SET expires=0")
            assert S.finish(conn, "google", state, browser, "code") == ("retry", None)
            identity.assert_not_called()
        conn.close()


def test_no_link_by_email_and_no_suspension_bypass():
    with patch.dict(os.environ, ENV), tempfile.TemporaryDirectory() as d:
        conn = A.connect(Path(d) / "test.db")
        email = "player" + chr(64) + "example.test"

        def finish(subject, mode="signup", address=email):
            state, browser = _start(conn, mode=mode)
            with patch.object(S, "identity", return_value=(subject, address)):
                return S.finish(conn, "google", state, browser, "code")

        assert finish("one", "login") == ("signup", None)
        assert finish("one", address="") == ("email", None)
        status, uid = finish("one")
        assert status == "created" and uid
        assert finish("two") == ("existing", None)
        assert finish("one", "login") == ("returning", uid)
        with conn:
            conn.execute("UPDATE users SET suspended_at=1")
        assert finish("one") == ("suspended", None)
        A.delete_user(conn, uid)
        assert not conn.execute("SELECT * FROM login_identities").fetchall()
        conn.close()


def test_provider_email_verification_and_pkce():
    for name, key, verified in [("google", "sub", "email_verified"), ("discord", "id", "verified")]:
        for flag in [True, False, "false"]:
            email = "user" + chr(64) + "example.test"
            with patch.object(S, "_json", side_effect=[{"access_token": "opaque"},
                              {key: "subject", verified: flag, "email": email}]) as get:
                assert S.identity(name, "code", "proof") == ("subject", email if flag is True else "")
                assert get.call_args_list[0].args[1]["code_verifier"] == "proof"


def test_apple_rejects_a_mismatched_nonce():
    jwt = Mock()
    jwt.decode.return_value = {"sub": "subject", "nonce": "other"}
    with patch.dict(sys.modules, {"jwt": jwt}), patch.object(S, "_json", return_value={"id_token": "test"}):
        try:
            S.identity("apple", "code", "expected")
        except ValueError:
            pass
        else:
            raise AssertionError("an unrelated Apple response was accepted")
        args = jwt.decode.call_args.kwargs
        assert args["algorithms"] == ["RS256"] and args["issuer"] == "https://appleid.apple.com"
        assert "exp" in args["options"]["require"] and "audience" in args


def test_provider_configuration_is_independent():
    with patch.object(A, "site_url", return_value=BASE), patch.dict(os.environ, ENV, clear=True):
        assert S.enabled() == ["google"]
        del os.environ["QB_GOOGLE_CLIENT_SECRET"]
        assert S.enabled() == []


def test_oauth_roundtrip():
    with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, ENV), \
            patch.object(A, "DB_PATH", Path(d) / "accounts.db"), patch.object(server, "_seclog"), \
            patch.object(S, "enabled", return_value=list(S.PROVIDERS)), \
            ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as srv:
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def call(method, path, data=None, headers=None):
            client = http.client.HTTPConnection(*srv.server_address, timeout=10)
            client.request(method, "/api/account/" + path, data,
                           {"X-Forwarded-Proto": "https", **(headers or {})})
            res = client.getresponse()
            raw = res.read()
            client.close()
            return res, json.loads(raw) if raw else {}

        try:
            headers = {"Content-Type": "application/json"}
            assert call("POST", "social-start", json.dumps(SIGNUP), headers)[0].status == 403
            headers["Origin"] = BASE
            for name in S.PROVIDERS:
                res, out = call("POST", "social-start", json.dumps(dict(SIGNUP, provider=name)), headers)
                assert res.status == 200 and "dummy" not in out["url"]
                cookie = res.getheader("Set-Cookie")
                assert "Secure" in cookie and "HttpOnly" in cookie
                args = parse_qs(urlparse(out["url"]).query)
                query = urlencode({"state": args["state"][0], "code": "code"})
                h = {"Cookie": cookie.split(";")[0]}
                with patch.object(S, "identity", return_value=(name, name + chr(64) + "example.test")):
                    if name == "apple":
                        assert args["response_mode"] == ["form_post"] and args["nonce"]
                        h["Content-Type"] = "application/x-www-form-urlencoded"
                        res, _ = call("POST", "social/apple", query, h)
                    else:
                        res, _ = call("GET", "social/" + name + "?" + query, headers=h)
                assert res.status == 303 and res.getheader("Location") == "/?signin=created#account"
                session = next(v.split(";")[0] for k, v in res.getheaders()
                               if k.lower() == "set-cookie" and v.startswith(server.SESSION_COOKIE + "="))
                assert call("GET", "me", headers={"Cookie": session})[1]["signed_in"]
        finally:
            srv.shutdown()


def test_phone_signup_and_profile_choice():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        return
    import rendercheck
    from playwright.sync_api import sync_playwright
    srv, port = rendercheck._serve()
    base = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            p = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, service_workers="block")
            p.set_default_timeout(20000)
            p.add_init_script("""for (const k of ['qb_welcome_v1','qb-seen-intro','qb_intro_v1'])
                                    localStorage.setItem(k, '1')""")
            p.route(lambda u: not u.startswith(base), lambda r: r.abort())
            p.route("**/api/**", lambda r: r.fulfill(json={}))
            p.route("**/data/**", lambda r: r.fulfill(json={}))
            me = dict(signed_in=False, providers=list(S.PROVIDERS))
            p.route("**/api/account/me", lambda r: r.fulfill(json=me))
            p.goto(base + "/index.html#signup")
            p.locator("#su-form [data-provider=google]").click()
            assert p.locator("#su-form .provider-message").inner_text().startswith("Confirm")
            assert p.locator("#su-form [data-provider]").count() == 3
            p.locator("#su-form .acct-age").check()
            p.route("**/api/account/social-start", lambda r: r.fulfill(json={"url": base + "/?signin=created#account"}))
            me.update(signed_in=True, email="test" + chr(64) + "example.test")
            p.locator("#su-form [data-provider=apple]").click()
            p.locator(".provider-welcome a").click()
            p.wait_for_url("**/#live")
            me["signed_in"] = False
            p.goto(base + "/index.html#account")
            p.wait_for_selector(".acct-signin [data-provider=discord]")
            assert p.locator(".acct-signin .acct-age").count() == 0
            browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    tests = [f for k, f in globals().items() if k.startswith("test_")]
    for test in tests:
        test()
    print(f"{len(tests)} tests passed.")
