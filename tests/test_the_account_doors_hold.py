"""The account's own doors, under a crowd and from another site's page (23 December 2026).

What the review before the social push found on /api/account/ and /api/passkey/:

  * another site's page could sign its visitor in to an account the page's maker holds (signing in needs no cookie, so
    the cookie's SameSite does not guard it), and the bets kept in that visitor's browser were then saved there;
  * saving bets, settings and sign-outs spent the same twenty a minute as password guesses, so a dorm of members shut
    the sign-in door on the next one;
  * sign-ins past the hashing budget waited without a limit, each holding one of the site's workers;
  * one address could make 1,200 accounts an hour, and each could keep five megabytes here.

    python3 tests/test_the_account_doors_hold.py
"""

import json
import os
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["QB_ACCOUNTS_DB"] = os.path.join(tempfile.mkdtemp(), "accounts.db")
for _k in ("QB_PAYWALL", "QB_SITE_URL"):
    os.environ.pop(_k, None)

import server as S                                                # noqa: E402
from engine import accounts as A                                  # noqa: E402

GOOD = "correct horse battery"
_SRV: list = []


def _site():
    if not _SRV:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = int(s.getsockname()[1])
        srv = S.BoundedHTTPServer(("127.0.0.1", port), S.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        _SRV.append((srv, port))
    return _SRV[0][1]


def _post(path, body, ip="203.0.113.5", cookie="", raw=None, **headers):
    port = _site()
    h = {"Content-Type": "application/json", "X-Forwarded-For": ip, "X-Forwarded-Proto": "https",
         "Host": "qellys.example", **{k.replace("_", "-"): v for k, v in headers.items()}}
    if cookie:
        h["Cookie"] = cookie
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=raw or json.dumps(body).encode(), headers=h)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b"{}"), r.headers
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}"), e.headers


def _join(email, ip):
    code, out, h = _post("/api/account/signup", {"email": email, "password": GOOD, "confirmed": True}, ip=ip)
    assert code == 200, (code, out)
    return h["Set-Cookie"].split(";")[0]


def test_another_sites_page_cannot_sign_its_visitor_in():
    _join("fan@example.com", "203.0.113.1")
    login = {"email": "fan@example.com", "password": GOOD}
    # What a form on another page sends: a body the server reads as JSON, and the browser's own words about it.
    form = json.dumps(login).encode()[:-1] + b', "x": "="}'
    for i, said in enumerate(({"Origin": "https://evil.example", "Sec_Fetch_Site": "cross-site"},
                              {"Origin": "https://evil.example"}, {"Origin": "null"},
                              {"Origin": "https://qellys.example.evil.example"},
                              {"Origin": "http://[bad"},
                              {"Sec_Fetch_Site": "cross-site"})):
        code, out, h = _post("/api/account/login", None, ip=f"203.0.113.{20 + i}", raw=form,
                             Content_Type="text/plain", **said)
        assert code == 403 and "another site" in out["error"] and not h["Set-Cookie"], (said, code, out)
    assert _post("/api/passkey/login-options", {}, Origin="https://evil.example")[0] == 403
    # The site's own pages, the Home Screen app, and a caller that is not a browser.
    for i, said in enumerate(({"Origin": "https://qellys.example", "Sec_Fetch_Site": "same-origin"},
                              {"Origin": "https://qellys.example"}, {"Origin": "https://QELLYS.example"}, {},
                              {"Origin": "https://qellys.example", "Host": "127.0.0.1:8000",
                               "X_Forwarded_Host": "qellys.example"})):
        code, out, h = _post("/api/account/login", login, ip=f"203.0.113.{40 + i}", **said)
        assert code == 200 and h["Set-Cookie"], (said, code, out)
    # Mail programs and the payment company post from elsewhere, and are meant to.
    src = (ROOT / "server.py").read_text(encoding="utf-8")
    post = src[src.index("    def do_POST(self):"):]
    assert post.index('"/unsubscribe/"') < post.index("self._from_elsewhere()")
    assert 'own = parsed.path.startswith(("/api/account/", "/api/passkey/"))' in post


def test_a_room_of_members_saving_bets_leaves_the_sign_in_door_open():
    ip = "198.51.100.9"
    cookies = [_join(f"m{i}@example.com", f"198.51.100.{100 + i}") for i in range(4)]
    codes = [_post("/api/account/data", {"sections": {}}, ip=ip, cookie=c)[0] for c in cookies for _ in range(10)]
    assert codes == [200] * 40, codes
    assert _post("/api/account/login", {"email": "m1@example.com", "password": GOOD}, ip=ip)[0] == 200
    # One browser's own posts have a ceiling, wherever they come from; nobody else's is spent.
    codes = [_post("/api/account/data", {"sections": {}}, ip=f"198.51.100.{50 + i}", cookie=cookies[0])[0]
             for i in range(S.RATE_ACCOUNT_EACH_PER_MIN)]
    assert codes.count(429) == 10, codes
    assert _post("/api/account/data", {"sections": {}}, ip=ip, cookie=cookies[1])[0] == 200
    # Guessing keeps the tight one, and every door a guess can be made at is on it.
    codes = [_post("/api/account/login", {"email": "m2@example.com", "password": "x"}, ip="198.51.100.7")[0]
             for _ in range(S.RATE_AUTH_PER_MIN + 3)]
    assert codes[-3:] == [429] * 3, codes
    for door in ("signup", "login", "password", "delete", "forgot", "reset", "referral", "phone-start", "phone-verify"):
        assert "/api/account/" + door in S.GUESS_DOORS, door
        assert _post(f"/api/account/{door}/", {}, ip="198.51.100.7")[0] == 429, door
    assert "/api/passkey/login" in S.GUESS_DOORS
    # A door spelled another way is no door: "//login" reached the password check on the roomy allowance.
    for path in ("/api/account//login", "/api/account//signup", "/api/account//reset/", "/api/passkey//login"):
        code, out, _h = _post(path, {"email": "m2@example.com", "password": GOOD}, ip="198.51.100.8")
        assert code == 404, (path, code, out)
    assert _post("/api/account/data", {"sections": {}}, ip="198.51.100.7", cookie=cookies[3])[0] == 200


def test_a_flood_of_sign_ins_says_it_is_busy_and_costs_the_account_nothing():
    _join("busy@example.com", "192.0.2.1")
    login = {"email": "busy@example.com", "password": GOOD}
    held = [A._AUTH_SLOTS.acquire(blocking=False) for _ in range(A.AUTH_CONCURRENCY)]
    assert all(held)
    was, A.AUTH_WAIT_S = A.AUTH_WAIT_S, 0.4
    try:
        t0 = time.time()
        for i in range(A.MAX_FAILS + 1):
            code, out, h = _post("/api/account/login", login, ip="192.0.2.9")
            assert code == 503 and h["Retry-After"] and "right now" in out["error"], (code, out)
        assert 0.4 * A.MAX_FAILS < time.time() - t0 < 12
        # The line itself is bounded: past it, nobody waits at all.
        A.AUTH_WAIT_S, line = 2.0, A.AUTH_CONCURRENCY + A.AUTH_WAITING
        done = []
        ts = [threading.Thread(target=lambda i=i: done.append((_post("/api/account/login", login, ip=f"192.0.2.{20 + i}")[0],
                                                               time.time()))) for i in range(line + 6)]
        t0 = time.time()
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        quick = [c for c, at in done if at - t0 < 1.5]
        assert [c for c, _at in done] == [503] * len(ts) and len(quick) == 6, (len(quick), done)
    finally:
        A.AUTH_WAIT_S = was
        for _ in held:
            A._AUTH_SLOTS.release()
    assert _post("/api/account/login", login, ip="192.0.2.9")[0] == 200, "a busy answer is not a wrong password"
    assert A.AUTH_CONCURRENCY + A.AUTH_WAITING < S.MAX_INFLIGHT / 2, "most of the workers are for the site"


def test_one_address_makes_a_hundred_accounts_an_hour_and_no_more():
    said, saved = [], (S.SIGNUPS_PER_HOUR, S.SIGNUPS_PER_DAY, S._seclog)
    assert S.SIGNUPS_PER_HOUR == 100 and S.SIGNUPS_PER_DAY == 300, "a dorm or a phone carrier watching one video"
    S.SIGNUPS_PER_HOUR, S.SIGNUPS_PER_DAY = 3, 5
    S._seclog = lambda kind, outcome, ip=None, **kw: said.append((kind, outcome))
    ip = "192.0.2.77"
    try:
        make = lambda e, ip=ip, pw=GOOD: _post("/api/account/signup", {"email": e, "password": pw, "confirmed": True}, ip=ip)
        assert make("nope@example.com", pw="short")[0] == 400 and not S._SIGNUPS.get(ip), "nothing was made"
        assert [make(f"s{i}@example.com")[0] for i in range(4)] == [200, 200, 200, 429]
        code, out, _h = make("s9@example.com")
        assert code == 429 and "an hour" in out["error"] and ("signup", "network_cap") in said, (code, out)
        assert make("other@example.com", ip="192.0.2.78")[0] == 200, "the next address"
        assert _post("/api/account/login", {"email": "s1@example.com", "password": GOOD}, ip=ip)[0] == 200, "signing in"
        S._SIGNUPS[ip] = [t - 3700 for t in S._SIGNUPS[ip]]
        assert [make(f"t{i}@example.com")[0] for i in range(3)] == [200, 200, 429], "and a day's"
        # A door too busy to look makes nobody, and costs the address nothing.
        held = [A._AUTH_SLOTS.acquire(blocking=False) for _ in range(A.AUTH_CONCURRENCY)]
        was, A.AUTH_WAIT_S = A.AUTH_WAIT_S, 0.05
        try:
            assert [make(f"u{i}@example.com", ip="192.0.2.79")[0] for i in range(4)] == [503] * 4
        finally:
            A.AUTH_WAIT_S = was
            for _ in held:
                A._AUTH_SLOTS.release()
        assert not S._SIGNUPS.get("192.0.2.79") and make("u9@example.com", ip="192.0.2.79")[0] == 200
        # A home's IPv6 is one address.
        assert S._one_caller("2001:db8:1:2::9") == S._one_caller("2001:db8:1:2:ffff::1") == "2001:db8:1:2::/64"
        assert S._one_caller("192.0.2.4") == "192.0.2.4" and S._one_caller("") == S._one_caller(None) == ""
    finally:
        S.SIGNUPS_PER_HOUR, S.SIGNUPS_PER_DAY, S._seclog = saved


def test_an_account_keeps_its_bets_and_not_five_megabytes_of_anything():
    said, real = [], S._seclog
    S._seclog = lambda kind, outcome, ip=None, **kw: said.append((kind, outcome, kw.get("sections")))
    cookie = _join("full@example.com", "192.0.2.90")
    try:
        ranks = {"list": ["a player" * 4] * 5000}
        big = {"sections": {"fantasy": {"ts": 5, "data": ranks}, "settings": {"ts": 5, "data": {"x": "y" * 270_000}},
                            "search": {"ts": 5, "data": {"q": ["bears"]}},
                            "mybets": {"ts": 5, "data": {"rows": [{"id": str(i), "desc": f"{i} " + "z" * 400, "book": "b", "odds": -110,
                                                                   "stake": 1, "result": "win"} for i in range(900)],
                                                         "deleted": []}}}}
        assert 150_000 < len(json.dumps(ranks)) < A.MAX_OTHER_BYTES < 300_000
        code, out, _h = _post("/api/account/data", big, ip="192.0.2.90", cookie=cookie)
        assert code == 200, (code, out)
        conn = A.connect()
        kept = {r[0]: r[1] for r in conn.execute(
            "SELECT section, length(payload) FROM user_data WHERE user_id=(SELECT id FROM users WHERE email='full@example.com')")}
        conn.close()
        assert set(kept) == {"fantasy", "search", "mybets"} and kept["mybets"] > 400_000, kept
        assert ("account_data", "too_big", ["settings"]) in said, said
    finally:
        S._seclog = real


def test_a_nearly_full_disk_stops_growth_and_never_an_ordinary_save():
    conn = A.connect()
    uid = A.create_user(conn, "room@example.com", "a long enough password", confirmed=True)[1]["id"]
    save = lambda n, name="mybets": A.save_sections(conn, uid, {name: {"ts": 1, "data": "x" * n}})      # noqa: E731
    kept = lambda name="mybets": conn.execute("SELECT LENGTH(payload) FROM user_data WHERE user_id=? AND section=?",   # noqa: E731
                                              (uid, name)).fetchone()[0]
    real = A.shutil.disk_usage
    free = [50_000_000_000]
    A.shutil.disk_usage = lambda p: type("U", (), {"free": free[0]})()
    try:
        A._room_seen[:] = [0.0, False]
        assert save(200_000) == [] and kept() == 200_002
        free[0], A._room_seen[0] = 500_000_000, 0.0
        assert save(200_100) == ["mybets"] and kept() == 200_002, "it grew on a full disk"
        assert save(150_000) == [] and kept() == 150_002, "smaller is always kept"
        assert save(60_000, "settings") == [] and save(63_000, "settings") == [] and kept("settings") == 63_002, \
            "an ordinary save was refused"
        assert save(70_000, "fantasy") == ["fantasy"]
        free[0], A._room_seen[0] = 50_000_000_000, 0.0
        assert save(200_100) == [], "room again"
    finally:
        A.shutil.disk_usage = real
        A._room_seen[:] = [0.0, False]
        conn.close()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
