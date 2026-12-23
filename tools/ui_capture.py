"""Offline, local-only Qellys Book component screenshots. See docs/UI_CAPTURE.md."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import rendercheck

# Room, visible component, required text, allowed data source
ROOMS = {
    "compare": ("fantasy", "#ffc", "Start A or B?", "fantasy_week.json"),
    "injuries": ("injuries", "#injuries-body > .stats", "Players listed", "injuries.json"),
    "crypto": ("crypto", ".cx-hero .cx-stats", "Crypto market cap", "crypto.json"),
    "audit": ("record", ".rpk-fact-row", "Reads", "report_record?league=nba"),
}
FIXTURES = {
    "compare": {"week": 5},
    "injuries": {"out": 2, "questionable": 3},
    "crypto": {"mcap": 2000000000000, "vol": 50000000000, "btc_dom": 50, "eth_dom": 20, "mcap_chg_24h": 1.2},
    "audit": {"date": "2025-01-01", "away": "ATL", "home": "BOS", "scores": [100, 102],
              "reads": [3, 7], "ratings": "wrong", "sim": "right"},
}


def check(ok):
    if not ok:
        raise ValueError("Invalid public projection or unexpected crop")


def payload(scope, data):
    check(type(data) is dict and data.keys() == FIXTURES[scope].keys())
    if scope == "compare":
        check(type(data["week"]) is int and 1 <= data["week"] <= 22)
        return {"fantasy.json": {"season": 2026}, "fantasy_week.json": dict(data, players=[])}
    if scope == "injuries":
        check(all(type(x) is int and 0 <= x <= 100 for x in data.values()) and sum(data.values()))
        rows = [{"player": f"Example {i}", "team": "DET", "status": status.title()}
                for status, n in data.items() for i in range(n)]
        return {"injuries.json": {"sports": {"nfl": rows}}}
    if scope == "crypto":
        check(all(type(n) in (int, float) and math.isfinite(n) and abs(n) < 1e17 for n in data.values()))
        check(data["mcap"] > 0 and data["vol"] >= 0 and 0 <= data["btc_dom"] <= 100
              and 0 <= data["eth_dom"] <= 100 - data["btc_dom"])
        return {"crypto.json": {"global": data, "coins": [{"id": "bitcoin", "sym": "BTC", "name": "Bitcoin"}]}}
    a, h = data["away"], data["home"]
    check(a != h and all(re.fullmatch("[A-Z]{3}", x) for x in (a, h)))
    check(datetime.strptime(data["date"], "%Y-%m-%d").date().isoformat() == data["date"])
    for key in ("reads", "scores"):
        pair = data[key]
        check(len(pair) == 2 and all(type(n) is int and 0 <= n <= 300 for n in pair))
    check(data["reads"][0] <= data["reads"][1] and data["reads"][1] and len(set(data["scores"])) == 2)
    check(all(data[k] in ("right", "wrong") for k in ("ratings", "sim")))
    row = dict(data, game=f"{a}@{h}", final=dict(zip(("away", "home"), data["scores"])))
    record = {"overall": {"settled": 1}, "tracked_sports": ["nba"], "by_sport": {"nba": {"overall": {"settled": 1}}}}
    return {"record.json": record, "report_record": {"games": [row], "totals": {"games": 1, "reads": data["reads"]}}}


def capture(browser, base, scope, width, folder, snapshot=None):
    room, selector, required, source = ROOMS[scope]
    asof = None
    if snapshot is not None:
        check(scope in ("crypto", "audit") and set(snapshot) == {"scope", "source", "as_of", "data", "approved_public"})
        check(snapshot["scope"] == scope and snapshot["approved_public"] is True and snapshot["source"] == source)
        stamp = datetime.fromisoformat(snapshot["as_of"].replace("Z", "+00:00"))
        check(stamp.tzinfo and stamp <= datetime.now(timezone.utc))
        asof = stamp.astimezone(timezone.utc).isoformat()
    data = snapshot["data"] if snapshot is not None else FIXTURES[scope]
    feeds = payload(scope, data)
    if snapshot is not None and scope == "audit":
        check(data["date"] <= asof[:10])
    kind = "archived" if asof else "illustrative"
    title = {"audit": "Game Report audit", "injuries": "Injuries & News",
             "crypto": "Crypto market", "compare": "Fantasy Compare"}[scope]
    label = f"Qellys Book · {title} · " + ("Archive " + asof[:10] if asof else "Illustrative")
    feeds.update(status=rendercheck.SWEEP_MEMBER, me={"signed_in": True})
    page = browser.new_page(viewport={"width": width, "height": 844}, device_scale_factor=2,
                            is_mobile=width == 390, has_touch=width == 390, service_workers="block")
    page.set_default_timeout(6500)
    page.add_init_script(rendercheck.SWEEP_INIT)
    page.route_web_socket("**/*", lambda ws: ws.close())

    def intercept(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(base + "/"):
            return route.abort()
        if path.startswith(("/api/", "/data/")):
            return route.fulfill(json=feeds.get(path.split("/")[-1], {}))
        if req.method == "GET" and (path == "/" or path.endswith((".css", ".js", ".woff2", ".svg", ".png", ".ico", ".webp"))):
            return route.continue_()
        return route.abort()

    page.route("**/*", intercept)
    path = ("/?sport=nba" if scope == "audit" else "/") + "#" + room
    page.goto(base + path)
    if scope == "audit":
        page.locator('[data-subtab="reports"]:visible').first.click()
    node = page.locator(selector + ":visible")
    node.wait_for()
    page.evaluate("document.fonts.ready")
    if scope == "compare":
        check(node.locator("#ffc-in").input_value() == "")
        check(node.locator("[data-ffcsc]").all_text_contents() == ["PPR", "Half", "Std"])
    text = node.inner_text()
    check(required.lower() in text.lower())
    check(not re.search(r"bet|pick[s]? of|odds|stake|wallet|holding|@|https?://|plan[s]?\b|subscribe|[+-]\d{3}", text, re.I))
    check(not node.locator("a,iframe,img,canvas,video,.ffc-chip,.ffc-call,.rpk-fact-bets:not(:empty)").count())
    if scope == "crypto":
        # Chromium can pick a missing glyph from the app font. Keep the site's
        # actual text, sign and colour. Only the arrow gets a local symbol font.
        node.locator(".cx-arrow").evaluate_all("""arrows => arrows.forEach(el => {
          el.style.fontFamily = '"DejaVu Sans", "DejaVu Sans Mono", "Segoe UI Symbol", sans-serif';
        })""")
    if scope == "crypto" and width == 390:
        # The phone uses a horizontal rail. Crop at the second tile boundary.
        node.evaluate("""el => {
          const end = el.children[1].getBoundingClientRect().right;
          el.style.width=(end-el.getBoundingClientRect().left)+'px';
        }""")
    # Only a provenance strip is added. Preserve the actual app's elements and computed layout.
    node.evaluate("""(el,label) => {
      el.style.position='relative';
      el.style.paddingTop=(parseFloat(getComputedStyle(el).paddingTop)+38)+'px';
      const strip=document.createElement('div');
      strip.textContent=label;
      strip.style.cssText='position:absolute;inset:0 0 auto;height:34px;background:#342911;color:#ffcf70;font:bold 12px/34px sans-serif;text-align:center';
      el.prepend(strip);
      el.scrollIntoView({block:'center',behavior:'instant'});
    }""", label)
    check(node.evaluate("""el => (el.scrollWidth <= el.clientWidth+1 || el.matches('.cx-stats'))
        && el.firstChild.scrollWidth<=el.firstChild.clientWidth"""))
    check(node.locator("div").first.inner_text() == label)
    png = node.screenshot(animations="disabled", caret="hide")
    page.close()
    name = f"{scope}-{kind}-{width}"
    meta = dict(scope=scope, source=source if asof else "tools/ui_capture.py FIXTURES",
                input_shape=source, projection_sha256=hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(), kind=kind, as_of=asof, captured_at=datetime.now(timezone.utc).isoformat(),
                route=path, selector=selector, viewport=width, sha256=hashlib.sha256(png).hexdigest(),
                revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())
    with (folder / (name + ".png")).open("xb") as f:
        f.write(png)
    with (folder / (name + ".json")).open("x") as f:
        json.dump(meta, f, indent=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope", choices=[*ROOMS, "all"])
    parser.add_argument("out", type=Path)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--width", type=int, choices=(390, 1440))
    args = parser.parse_args()
    snap = json.loads(args.snapshot.read_text()) if args.snapshot else None
    check(not args.snapshot or (args.scope in ("audit", "crypto") and isinstance(snap, dict)))
    check(not args.out.resolve().is_relative_to(ROOT / "web"))
    args.out.mkdir(mode=0o700)
    from playwright.sync_api import sync_playwright
    server, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            opts = {"args": ["--no-sandbox"]}
            if Path("/opt/pw-browsers/chromium").exists():
                opts["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**opts)
            for scope in ROOMS if args.scope == "all" else [args.scope]:
                for width in [args.width] if args.width else [390, 1440]:
                    capture(browser, f"http://127.0.0.1:{port}", scope, width, args.out, snap)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
