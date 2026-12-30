"""The button that buys a longer plan can be read (30 December 2026, the access audit).

On the plans page the 6 months' and the year's "Choose" stood in near-black on near-black (1.5 to 1; white on white by day):
every .btn was made a faint fill further down the stylesheet, which took the gold from under .pw-buy and left its dark ink.
The month's own button wears .primary as well and kept its gold. A button whose own rule gives it the gold's ink has to
hold the gold by a rule stronger than the shared one.

    python3 tests/test_a_plans_button_can_be_read.py      (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import contrast as ct                                           # noqa: E402

WEB = ROOT / "web"
SHEETS = {p.name: re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S) for p in sorted((WEB / "css").glob("*.css"))}
MARKUP = "\n".join(p.read_text(encoding="utf-8") for p in sorted((WEB / "js").glob("*.js")))


def _inked() -> set:
    """Classes whose own one-class rule in styles.css writes in the gold's ink on the gold."""
    out = set()
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", SHEETS["styles.css"]):
        if "color: var(--brand-ink)" in body and "background" in body:
            out |= {s.strip()[1:] for s in sel.split(",") if re.fullmatch(r"\.[\w-]+", s.strip())}
    return out


def test_no_button_is_left_with_the_golds_ink_and_not_the_gold():
    inked = _inked()
    assert "pw-buy" in inked, "the plans' button is no longer where this looks"
    lost = []
    for cls in sorted(inked):
        for names in re.findall(r'class="(btn [\w -]*)["$]', MARKUP):
            worn = names.split()
            if cls in worn and "primary" not in worn and f".btn.{cls}" not in SHEETS["styles.css"]:
                lost.append(names)
    assert ".btn.pw-buy, .btn.pw-buy:hover { background-color: var(--brand-solid); }" in SHEETS["styles.css"], "under a pointer too"
    assert not lost, f"drawn on the shared faint fill in the gold's dark ink: {sorted(set(lost))}"


def test_in_a_browser_choose_is_read_in_both_looks():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    srv, port = rendercheck._serve()
    got = {}
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                for look in ("dark", "light"):
                    page.goto(f"http://127.0.0.1:{port}/index.html?theme={look}#recommended", wait_until="load")
                    page.wait_for_function("() => typeof loadRoom === 'function'", timeout=20000)
                    got[look] = page.evaluate("""async (look) => {
                      document.documentElement.setAttribute('data-theme', look);
                      await loadRoom('js/account.js', 'css/account.css');
                      const b = document.createElement('button'); b.className = 'btn pw-buy pw-buy-sm'; b.textContent = 'Choose';
                      document.body.append(b); await new Promise((ok) => setTimeout(ok, 400));
                      const c = getComputedStyle(b); return [c.color, c.backgroundColor, c.backgroundImage]; }""", look)
            finally:
                browser.close()
    finally:
        srv.shutdown()
    for look, (ink, fill, art) in got.items():
        parts = [tuple(float(x) for x in re.findall(r"[\d.]+", v)) for v in (ink, fill)]
        if art == "none":
            assert len(parts[1]) == 3 or parts[1][3] == 1, (look, "a fill that is hardly there", fill)
            ratio = ct.wcag(tuple(int(x) for x in parts[0][:3]), tuple(int(x) for x in parts[1][:3]))
            assert ratio >= 4.5, (look, round(ratio, 2), ink, fill)
        else:
            assert "gradient" in art, (look, art)


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
