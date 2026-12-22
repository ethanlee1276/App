"""Check the signed-out paywall header and sample link at phone and desktop widths."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_sample_link_clears_paywall_header():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        return
    from playwright.sync_api import sync_playwright
    import rendercheck
    server, port = rendercheck._serve()
    tags = "?utm_source=instagram&utm_medium=social&utm_campaign=nfl_sample"
    try:
        with sync_playwright() as pw:
            options = {"args": ["--no-sandbox"]}
            if Path("/opt/pw-browsers/chromium").exists():
                options["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**options)
            for width in (390, 1440):
                page = browser.new_page(viewport={"width": width, "height": 844},
                                        is_mobile=width == 390, has_touch=width == 390,
                                        service_workers="block")
                page.route("**/api/billing/status*", lambda r: r.fulfill(json={
                    "signed_in": False, "paywall": True, "account_wall": True,
                    "instagram": "https://www.instagram.com/", "analytics": False}))
                page.goto(f"http://127.0.0.1:{port}/{tags}#paywall")
                link = page.locator("#view-paywall .sample-link")
                link.wait_for()
                page.evaluate("document.fonts.ready")
                gaps = link.evaluate("""link => {
                  const host = document.querySelector('#view-paywall');
                  const header = host.querySelector('header');
                  const bottom = Math.max(...[header, ...header.querySelectorAll('*')]
                    .map(el => el.getBoundingClientRect().bottom));
                  const box = link.getBoundingClientRect();
                  return [box.top - bottom, host.querySelector('h1').getBoundingClientRect().top - box.bottom];
                }""")
                print(width, gaps)
                assert min(gaps) >= 8, (width, gaps)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                link.click()
                page.wait_for_url("**/sample-nfl.html" + tags)
                assert page.locator("#record").get_attribute("href").endswith(tags + "#record")
                page.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
