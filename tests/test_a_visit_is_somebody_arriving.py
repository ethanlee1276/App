"""A visit is somebody arriving: each once, by the network that sent them, and no robot.

The owner, 23 December 2026, with daily videos about the site starting on
Instagram and X: they want to know every hour "how many visits". Reviewed the
same day on a clock of its own, a tab counted once and never again however
often its reader came back; a page a robot ran was a visit; the free sample
the videos can link to counted nobody; and twenty people a minute behind one
address used up that address's allowance. These hold:

  * coming back after half an hour is a new visit, filed as direct, and a tab
    left open (in front or behind) adds nothing however long it stands;
  * an alert's tap is a visit of its own, and a page nobody has seen yet is
    not one until it is seen;
  * the network is read off the link's own marks when no address was sent;
  * the page behind the sign-up is not a view of that page;
  * the free sample says who came, once a tab with the site itself;
  * a robot is not counted, and a full house behind one address is.

Run directly: `python3 tests/test_a_visit_is_somebody_arriving.py`
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_TMP = Path(tempfile.mkdtemp())
os.environ["QB_ANALYTICS"] = "1"

from engine import accounts as A                                  # noqa: E402
from engine import analytics as AN                                # noqa: E402

A.DB_PATH = _TMP / "accounts.db"
AN.DB_PATH = _TMP / "analytics.db"
READ = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")   # noqa: E731
APP = READ("web", "js", "app.js")
SAMPLE = READ("web", "js", "sample-nfl.js")

BROWSER = """
const store = {}, session = {}, sent = [], heard = {};
let now = Date.parse("2026-12-23T20:00:00Z"), opened = "navigate";
const RealDate = Date;
globalThis.Date = class extends RealDate { constructor(...a) { super(...(a.length ? a : [now])); } static now() { return now; } };
const bag = (o) => ({ getItem: (k) => (k in o ? o[k] : null), setItem: (k, v) => { o[k] = String(v); } });
const set = (k, v) => Object.defineProperty(globalThis, k, { value: v, configurable: true, writable: true });
set("localStorage", bag(store)); set("sessionStorage", bag(session));
set("location", { search: "", hash: "", hostname: "qellysbook.com" });
set("performance", { getEntriesByType: () => [{ type: opened }] });
set("navigator", { userAgent: "" });
set("history", { replaceState() {} });
const hear = (k, fn) => { (heard[k] = heard[k] || []).push(fn); };
set("document", { referrer: "", visibilityState: "visible", addEventListener: hear });
set("addEventListener", hear);
const show = (v) => { document.visibilityState = v ? "visible" : "hidden"; (heard.visibilitychange || []).splice(0).forEach((f) => { f(); hear("visibilitychange", f); }); };
const wait = (min) => { now += min * 60000; };
const said = () => sent.splice(0).filter((x) => x.e !== "person").map((x) => `${x.e}:${x.page}:${x.src}`);
"""


def _run(js):
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return None
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-2500:]
    return json.loads(r.stdout)


def _app(body, before=""):
    """The site's own counting code (app.js), run on a clock and a tab the test turns."""
    an = APP[APP.index("const AN_QUEUE_MAX"):APP.index("// A tap on a marked link (data-an=")]
    fns = APP[APP.index("function anSend("):APP.index("/* ============================================================\n   ACCOUNTS — one name")]
    day = APP[APP.index("function etToday("):]
    return _run(BROWSER + """
    set("fetch", (u, o) => { sent.push(JSON.parse(o.body)); return Promise.resolve(); });
    let _pwStatus = null; const state = { view: "home", sport: "nfl" };
    """ + before + day[:day.index("\n}\n") + 3] + an + fns
        + "\nconst on = () => { _pwStatus = Object.assign({ analytics: true }, _pwStatus); anFlush(); };"
        + "\nconst out = (() => {" + body + "})();\nconsole.log(JSON.stringify(out));")


def test_coming_back_is_a_visit_and_an_open_tab_is_not():
    got = _app("""
      const r = []; document.referrer = "https://l.instagram.com/"; _anSrc = anSource();
      on(); r.push(said());
      for (let i = 0; i < 12; i++) { wait(5); anFlush(); }                 // an hour in front, untouched
      r.push(said());
      show(false); for (let i = 0; i < 12; i++) { wait(5); anFlush(); }    // an hour behind another tab
      r.push(said());
      show(true); r.push(said());                                          // and back
      show(false); wait(10); show(true); r.push(said());                   // ten minutes away
      return r;""")
    if got is None:
        return
    assert got == [["visit:home:instagram", "view:home:instagram"], [], [], ["visit:home:direct"], []], got


def test_a_tab_the_phone_dropped_and_a_link_followed_into_it():
    load = lambda was, how: _app(  # noqa: E731
        f'session["qb.visit"] = {was}; opened = "{how}"; document.referrer = "https://t.co/a"; _anSrc = anSource(); on();'
        ' return said().filter((x) => x.startsWith("visit"));')
    if load('"1"', "reload") is None:
        return
    assert load('"1"', "reload") == [], "a reload is no new visit"
    assert load("String(now - 60000)", "reload") == []
    assert load("String(now - 3 * 3600000)", "reload") == ["visit:home:direct"], "back after hours: the old link did not bring them"
    assert load("String(now - 3 * 3600000)", "navigate") == ["visit:home:x"], "a link just followed did"


def test_an_alert_is_its_own_visit_and_a_page_unseen_is_none():
    got = _app("""on(); return said();""", 'location.search = "?from=alert"; session["qb.visit"] = "1";')
    if got is None:
        return
    assert "visit:home:alert" in got, got
    got = _app("""
      const r = []; show(false); on(); r.push(said().filter((x) => x.startsWith("visit")), sent.length);
      show(true); r.push(said()); return r;""")
    assert got == [[], 0, ["visit:home:direct"]], got


def test_the_network_is_read_off_the_link_s_own_marks():
    got = _app("""
      const at = (ref, search = "") => { document.referrer = ref; location.search = search; return anSource(); };
      return [at("", "?igsh=abc"), at("", "?twclid=1"), at("", "?ttclid=1"), at("", "?fbclid=1"),
        at("https://www.threads.com/@a"), at("android-app://com.instagram.barcelona/"), at("https://mail.google.com/mail/u/0"),
        at("https://www.google.com/"), at("", "?utm_medium=social"), at("", "?utm_source=letter&utm_medium=social"),
        at("https://someblog.net/", "?fbclid=1")];""")
    if got is None:
        return
    assert got == ["instagram", "x", "tiktok", "social", "social", "social", "referral", "search", "social", "campaign",
                   "referral"], got
    assert set(got) <= set(AN.SOURCES)


def test_the_page_behind_the_sign_up_is_not_a_view():
    walls = 'const ACCOUNT_OPEN = ["signup", "record"]; const acctWallUp = () => _pwStatus.account_wall && !_pwStatus.signed_in;'
    run = lambda st, view="potd": _app(  # noqa: E731
        f'state.view = "{view}"; track("view", "{view}"); _pwStatus = {st}; on(); track("view", "signup"); return said();', walls)
    got = run("{ account_wall: true, signed_in: false }")
    if got is None:
        return
    assert got == ["visit:potd:direct", "view:signup:direct"], got
    assert run("{ account_wall: true, signed_in: false }", "record")[:2] == ["visit:record:direct", "view:record:direct"]
    assert "view:potd:direct" in run("{ account_wall: true, signed_in: true }")


def _sample(before):
    """The free sample's own script, from its load to its counts."""
    return _run(BROWSER + """
    const el = () => ({ addEventListener() {}, after() {}, before() {}, append() {}, querySelector: () => null, style: {}, classList: { add() {} },
      setAttribute() {}, get textContent() { return ""; }, set textContent(v) {} });
    document.getElementById = document.querySelector = () => el(); document.querySelectorAll = () => []; document.createElement = el;
    document.head = document.body = el(); location.pathname = "/sample-nfl.html"; location.href = "https://qellysbook.com/sample-nfl.html";
    globalThis.window = globalThis;
    set("fetch", (u, o) => { if (o && o.body) { sent.push(JSON.parse(o.body)); return Promise.resolve({}); }
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ analytics: true }) }); });
    """ + before + "\n" + SAMPLE + """
    setTimeout(() => { if (globalThis.after) globalThis.after(); setTimeout(() =>
      console.log(JSON.stringify([sent.map((x) => `${x.e}:${x.page}:${x.src}`), session["qb.visit"] || null, store["qb.on"] || null])), 20); }, 20);""")


def test_the_free_sample_counts_who_came():
    got = _sample('location.search = "?utm_source=instagram&utm_campaign=dec";')
    if got is None:
        return
    said, tab, on = got
    assert said[:2] == ["visit:sample_nfl:instagram", "person:new:instagram"], said
    assert sum(x.startswith("visit") for x in said) == 1 and any(x.startswith("view:sample_nfl") for x in said), said
    assert tab == "1" and on == "2026-12-23T20|2026-12-23", "the keys app.js keeps, so going on into the site is not a second"
    said = _sample('session["qb.visit"] = "1"; store["qb.on"] = "2026-12-23T20|2026-12-23";')[0]
    assert not [x for x in said if x.startswith(("visit", "person"))], said
    assert _sample('document.referrer = "https://t.co/x";')[0][0] == "visit:sample_nfl:x"
    said = _sample('document.visibilityState = "hidden";')[0]
    assert not [x for x in said if x.startswith("visit")], said
    said = _sample('document.visibilityState = "hidden"; globalThis.after = () => show(true);')[0]
    assert [x for x in said if x.startswith("visit")] == ["visit:sample_nfl:direct"], said


def test_the_sample_and_the_site_name_a_source_alike():
    cases = [("https://l.instagram.com/", "", ""), ("https://t.co/a", "", ""), ("https://www.tiktok.com/", "", ""),
             ("https://m.youtube.com/watch", "", ""), ("https://www.reddit.com/r/x", "", ""), ("https://www.threads.com/", "", ""),
             ("https://www.google.com/", "", ""), ("https://mail.google.com/", "", ""), ("https://www.netflix.com/", "", ""),
             ("android-app://com.instagram.android/", "", ""), ("android-app://com.twitter.android/", "", ""),
             ("android-app://com.zhiliaoapp.musically/", "", ""), ("", "?utm_source=IG", ""), ("", "?utm_source=twitter", ""),
             ("", "?utm_source=constructor", ""), ("", "?utm_medium=social", ""), ("", "?utm_campaign=d", ""), ("", "?igsh=1", ""),
             ("", "?fbclid=1", ""), ("", "", "Mozilla/5.0 (iPhone) Instagram 300.0"), ("", "", "Mozilla/5.0 (iPhone) Twitter for iPhone/10"),
             ("", "", "Mozilla/5.0 (iPhone) Safari/604"), ("https://qellysbook.com/", "", "")]
    each = "return %s.map(([ref, search, ua]) => { document.referrer = ref; location.search = search; navigator.userAgent = ua; return %s; });"
    site = _app(each % (json.dumps(cases), "anSource()"))
    if site is None:
        return
    fn = SAMPLE[SAMPLE.index("function cameFrom()"):SAMPLE.index("// One visit a tab and one person")]
    page = _run(BROWSER + "let incoming;" + fn + "\nconsole.log(JSON.stringify((() => {"
                + each % (json.dumps(cases), "(incoming = new URLSearchParams(search), cameFrom())") + "})()));")
    assert page == site, [(c, a, b) for c, a, b in zip(cases, site, page) if a != b]


def _post(base, body, ua="Mozilla/5.0 (iPhone) Safari/604"):
    req = urllib.request.Request(base + "/api/event", data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": ua})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def _counts():
    if not AN.DB_PATH.exists():
        return {}
    c = sqlite3.connect(str(AN.DB_PATH))
    try:
        return dict(c.execute("SELECT event, SUM(n) FROM counts GROUP BY event").fetchall())
    finally:
        c.close()


def test_a_robot_is_nobody_and_a_full_house_behind_one_address_is_counted():
    import server
    from http.server import ThreadingHTTPServer
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        for ua in ("Mozilla/5.0 (compatible; Googlebot/2.1)", "Mozilla/5.0 HeadlessChrome/120", "facebookexternalhit/1.1",
                   "Mozilla/5.0 Chrome-Lighthouse", "qellys-check/1.0", "Slackbot-LinkExpanding 1.0"):
            assert _post(base, {"e": "visit", "page": "home", "src": "direct"}, ua) == 204, ua
        assert _counts() == {}, "a robot's page is answered and counted nowhere"
        assert _post(base, {"e": "visit", "page": "home", "src": "direct"}, "Mozilla/5.0 (Linux; Android 12; CUBOT NOTE 20)") == 204
        assert _counts() == {"visit": 1}, "a CUBOT is a phone"
        server._RATE.clear()
        n = 40
        codes = [_post(base, {"e": e, "page": p, "src": "instagram"})
                 for _ in range(n) for e, p in (("visit", "home"), ("person", "new"), ("person", "in"), ("view", "signup"))]
        got = _counts()
        assert got["visit"] == n + 1 and got["person"] == 2 * n and got["view"] == n, (got, codes.count(429))
    finally:
        httpd.shutdown()
    src = READ("server.py")
    gate = src[src.index("auth = parsed.path.rstrip(\"/\") in GUESS_DOORS"):]
    assert 'if parsed.path.rstrip("/") != "/api/event" and self._rate_limited(' in gate[:400], "a count is not a read"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    try:
        for fn in fns:
            fn()
            print(f"  ok  {fn.__name__}")
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    print(f"\n{len(fns)} tests passed.")
