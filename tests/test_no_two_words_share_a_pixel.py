"""No two pieces of text are drawn over each other, anywhere on a page (8 December 2026).

Ethan, 8 December, with a screen recording of words from the page showing under a pinned row of tabs: "fix this
visual bug where u can see this shit overlapping and make sure that doesn't happen anywhere else". The held bars
and rows were fixed first (tests/test_the_pinned_rows_wear_the_page.py, tests/test_the_duo_wears_glass.py). Then
every page was swept on a member's board (every pick list filled, long real names, the parlays the site's own
builder makes) at a small phone, a phone, the folded Duo with its side strip, the open Duo, an iPad and a desktop:
each screen of each page, every pair of text runs whose line boxes share a patch, each hidden in turn to see that
both are inked there. What it found is held here.

  * The Methodology page's model eras: the era's name sat in a column that may shrink to nothing beside its dates
    and its result, so on a 360px phone "Original model" was drawn over "the beginning → 2026-07-…". On a narrow
    screen the name now has its own line.

Opt-in browser half, like the other browser checks: `QB_BROWSER_TESTS=1`, with Playwright.
Run directly: `python3 tests/test_no_two_words_share_a_pixel.py`
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")


def _rule(sel_re, text=CSS):
    m = re.search(sel_re + r"\s*\{([^}]*)\}", text)
    assert m, sel_re
    return m.group(1)


def test_a_model_eras_name_has_its_own_line_on_a_narrow_screen():
    assert "grid-template-columns: minmax(0, 1fr) auto auto" in _rule(r"\.mth-era")
    name = _rule(r"\.mth-era > b")
    assert "min-width: 0" in name and "overflow-wrap: anywhere" in name, name
    i = CSS.index("@media (max-width: 560px) {\n  .mth-era {")
    block = CSS[i:CSS.index("\n}\n", i)]
    assert "grid-template-columns: minmax(0, 1fr) auto" in block and ".mth-era > b { grid-column: 1 / -1; }" in block, \
        block


ERAS = r"""() => {
  // the text itself, not its box: a name that overflows a column shrunk to nothing is drawn past its own box
  const runs = (el) => { const r = document.createRange(); r.selectNodeContents(el); return [...r.getClientRects()]; };
  const hit = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1
    && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1;
  return [...document.querySelectorAll('#view-methodology .mth-era')].map((row) => {
    const name = runs(row.querySelector('b')), rest = [...row.querySelectorAll('span')].flatMap(runs);
    return {name: row.querySelector('b').textContent.trim(), overlap: name.some((a) => rest.some((b) => hit(a, b)))};
  });
}"""


def test_in_a_browser_no_eras_name_runs_under_its_dates():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import json
    import rendercheck
    rec = json.loads((ROOT / "web" / "data" / "record.json").read_text(encoding="utf-8"))
    if not ((rec.get("model_eras") or {}).get("eras")):
        rec["model_eras"] = {"eras": [{"key": "v1", "label": "Original model", "to": "2026-07-14", "settled": 412,
                                       "net_units": 12.5},
                                      {"key": "v2", "label": "Re-tuned model", "from": "2026-07-15", "settled": 980,
                                       "net_units": -3.25}]}
    body = json.dumps(rec)
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                for w in (360, 390, 1280):
                    ctx = browser.new_context(viewport={"width": w, "height": 780}, is_mobile=w < 600,
                                              has_touch=w < 600, service_workers="block")
                    page = ctx.new_page()
                    page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                         "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                    page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                    page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                    page.route("**/data/record.json*", lambda r: r.fulfill(status=200, content_type="application/json",
                                                                           body=body))
                    page.goto(f"http://127.0.0.1:{port}/index.html#methodology", wait_until="load")
                    page.wait_for_function("() => document.querySelectorAll('#view-methodology .mth-era').length > 0",
                                           timeout=20000)
                    rows = page.evaluate(ERAS)
                    assert rows and not any(r["overlap"] for r in rows), (w, rows)
                    ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("  ok ", t.__name__)
    print(f"\n{len(tests)} tests passed.")
