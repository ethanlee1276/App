"""TradingView's own charting library is shipped with the site, pinned, licensed and loaded only when a chart needs it
(web/vendor/lightweight-charts.*, web/js/visuals.js loadLightweightCharts; 16 December 2026).

The owner, 16 December 2026: "all the charts should look like trading views charts. You should be able to go back into
the history of the coin and like should have the scroll wheel with the dates and shit at the bottom to where you can
scroll through the chart and it's not just one static view of the chart". TradingView Lightweight Charts is
TradingView's open-source library for exactly that (Apache-2.0). What these hold:

  * the file is the published 5.4.0 standalone build, its hash in web/vendor/VERSIONS.txt beside the others;
  * its licence and TradingView's NOTICE ship beside it (Apache-2.0 asks for both with a copy);
  * the site loads it from its own server, lazily (no page carries it in a script tag, and the service worker's shell
    does not fetch it), like ECharts: a chart that asks for it gets the library, or null and its own fallback.

Run directly: python3 tests/test_tradingviews_chart_library_is_vendored_and_credited.py
"""
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "web" / "vendor"
LIB = "lightweight-charts.standalone.production.js"


def test_the_published_build_is_pinned_beside_the_others():
    body = (VENDOR / LIB).read_bytes()
    assert hashlib.sha256(body).hexdigest() == "c46c8cf0ece6dbb2c827220ac3c4f530b839766b3f87ec604c6e4a4587f48cbd"
    head = body[:400].decode("utf-8")
    assert "TradingView Lightweight Charts™ v5.4.0" in head and "Apache License 2.0" in head, head
    rows = {r.split()[0]: r.split()[1:] for r in (VENDOR / "VERSIONS.txt").read_text().splitlines()
            if r.strip() and not r.startswith("#")}
    assert rows[LIB][0] == "5.4.0" and rows[LIB][1] == hashlib.sha256(body).hexdigest()


def test_its_licence_and_notice_ship_with_it():
    licence = (VENDOR / "lightweight-charts.LICENSE.txt").read_text(encoding="utf-8")
    assert "Apache License" in licence and "Version 2.0, January 2004" in licence
    assert "Copyright 2023 TradingView, Inc." in licence
    notice = (VENDOR / "lightweight-charts.NOTICE.txt").read_text(encoding="utf-8")
    assert notice.startswith("TradingView Lightweight Charts™") and "https://www.tradingview.com/" in notice


def test_it_is_loaded_from_this_site_and_only_when_a_chart_asks():
    vis = (ROOT / "web" / "js" / "visuals.js").read_text(encoding="utf-8")
    m = re.search(r"function loadLightweightCharts\(\) \{(.*?)\n\}", vis, re.S)
    assert m, "the loader"
    body = m.group(1)
    assert f's.src = "vendor/{LIB}";' in body, body
    assert "window.LightweightCharts" in body and "resolve(null)" in body, "the library, or null and the fallback"
    # Lazy: no page loads it up front, and the shell the service worker caches does not carry it.
    for page in (ROOT / "web").glob("*.html"):
        assert LIB not in page.read_text(encoding="utf-8"), page.name
    sw = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
    shell = sw[sw.index("const SHELL = ["):sw.index("];", sw.index("const SHELL = ["))]
    assert LIB not in shell


if __name__ == "__main__":
    fails = ran = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            ran += 1
            try:
                fn()
                print(f"  ok  {name}")
            except Exception as exc:                                  # noqa: BLE001
                fails += 1
                print(f"  FAIL  {name}: {type(exc).__name__}: {exc}")
    print(f"\n{ran - fails} tests passed." if not fails else f"\n{fails} of {ran} failed.")
    raise SystemExit(1 if fails else 0)
