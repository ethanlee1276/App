"""A new visitor downloads each file once, and the slim record only.

23 December 2026, before the daily videos: ten fresh phones through the live
Caddyfile took 2,145 KB each, and one third of it was waste. The service
worker filled its cache with "reload", which downloads a file the page had
fetched seconds before, and the plans drawn under the sign-up read the whole
record (354 KB) for the parts the slim copy also holds. Both are the box's one
CPU as well as the phone's data: Caddy went from 102 to 84 ms a visit.

Run directly: `python3 tests/test_a_first_visit_downloads_a_file_once.py`
"""
import functools
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as fh:
        return fh.read()


SW, ACCOUNT = _read("web", "sw.js"), _read("web", "js", "account.js")


def _fn(src, head):
    at = src.index(head)
    return src[at:src.index("\n}", at) + 2]


def _node(js):
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return None
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_the_worker_asks_whether_the_browsers_copy_still_stands():
    modes = _node("class Request { constructor(u, o) { this.url = u; this.cache = o.cache; } }\n"
                  + _fn(SW, "function fill(box, urls) {")
                  + "\nconst got = []; fill({ add: (r) => { got.push(r.cache); return Promise.resolve(); } }, ['/a', '/b'])"
                    ".then(() => console.log(JSON.stringify(got)));")
    assert modes in (None, ["no-cache", "no-cache"]), modes


def test_the_plans_read_the_slim_record_and_the_whole_one_only_when_there_is_none():
    js = ("const asked = [];\nlet _pwStatus = {}; const drawn = [];\n"
          "const host = {}; const document = { getElementById: () => host };\n"
          "const paywallHTML = (rec) => { drawn.push(rec && rec.from); return ''; };\n"
          "const adoptPooledRecord = (r) => r;\n"
          "const sweepRings = () => {}, pwDock = () => {}, pwReferral = () => {}, pwTonight = () => {}, pwCaught = () => {};\n"
          "let have = {};\n"
          "const boardFetch = async (u, o) => { asked.push([u, o.cache]); const ok = !!have[u]; "
          "return { ok, json: async () => ({ from: u }) }; };\n"
          + _fn(ACCOUNT, "async function renderPaywall() {") +
          "\n(async () => { have = { '/data/record_head.json': 1, '/data/record.json': 1 }; await renderPaywall();\n"
          "have = { '/data/record.json': 1 }; await renderPaywall();\n"
          "console.log(JSON.stringify({ asked, drawn })); })();")
    got = _node(js)
    if got is None:
        return
    head, whole = ["/data/record_head.json", "no-cache"], ["/data/record.json", "no-cache"]
    assert got["asked"] == [head, head, whole], got["asked"]
    assert got["drawn"] == [head[0], whole[0]], got["drawn"]


def test_in_a_browser_a_first_visit_takes_each_file_once():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    sent, lock = {}, threading.Lock()
    status = {"analytics": False, "paywall": True, "account_wall": True, "signed_in": False, "entitled": False,
              "enabled": True, "plans": [], "trial_days": 7, "trial": {"days": 7}}

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send_response(self, code, message=None):
            with lock:
                sent.setdefault(self.path.split("?")[0], []).append(code)
            super().send_response(code, message)

        def end_headers(self):
            self.send_header("Cache-Control", "no-cache")       # as the site sends its code
            super().end_headers()

        def do_GET(self):
            path = self.path.split("?")[0]
            body = {"/api/billing/status": status, "/data/record_head.json": {"overall": {}},
                    "/data/record.json": {"overall": {}}}.get(path)
            if body is None and not path.startswith(("/api/", "/data/")):
                return super().do_GET()
            raw = json.dumps(body or {}).encode()
            self.send_response(200 if body is not None else 404)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            self.send_response(204)
            self.end_headers()

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                          functools.partial(Handler, directory=os.path.join(ROOT, "web")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
                page.goto(f"http://127.0.0.1:{srv.server_address[1]}/", wait_until="load")
                page.evaluate("navigator.serviceWorker.ready.then(() => true)")
                page.wait_for_timeout(2500)
                walled = page.evaluate("document.body.className.includes('on-wall')")
            finally:
                browser.close()
    finally:
        srv.shutdown()
        srv.server_close()
    assert walled, "the visit has to be a stranger's, on the sign-up"
    shell = json.loads(re.sub(r",\s*\]", "]", re.search(r"const SHELL = (\[.*?\]);", re.sub(r"//[^\n]*", "", SW), re.S).group(1)))
    twice = sorted(p for p in shell if sent.get(p, []).count(200) > 1)
    assert sent.get("/js/app.js", []).count(200) == 1, sent.get("/js/app.js")
    assert not twice, ("downloaded a second time for the worker", twice)
    assert "/data/record.json" not in sent, "the whole record is the Record page's"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
