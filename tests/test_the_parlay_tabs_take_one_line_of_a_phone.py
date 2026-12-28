"""The Parlays and Report Picks tabs hold one line of a phone, under their short names.

28 December 2026: held under the bar they took 146 of an 844 px screen, two rows of tabs and a sentence ("Player prop
parlays", "How our reports did"), the Record's own tabs having been made one line on 24 December. A phone reads "All,
By game, Props, TDs, SGPX" and "Today, SGPX, Record, How we did" on one line of 48 px, from 320 px up; a wider screen
keeps the full names.
CONTROL: both tests fail on the code before it."""
import re
import subprocess
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"
APP = (WEB / "js" / "app.js").read_text(encoding="utf-8")


def test_a_tab_carries_its_short_name_when_it_has_one():
    i = APP.index("function subtabbedHTML(view, groups, opts) {")
    js = ("const escapeHtml=(s)=>String(s).replace(/&/g,'&amp;'), escapeAttr=escapeHtml, _subtab={};\n"
          + APP[i:APP.index("\n}\n", i) + 3]
          + "console.log(subtabbedHTML('x',[['a','All parlays','h','<p>1</p>','All'],['b','More & more','h','<p>2</p>']]));")
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=20)
    assert '<span class="sn-f">All parlays</span><span class="sn-s">All</span></button>' in out.stdout, out.stdout + out.stderr
    assert re.search(r'>More &amp; more</button>', out.stdout), "a tab with one name is as it was"


def test_both_pages_name_their_tabs_short_and_keep_them_on_one_line():
    for page, names in (("bestparlays", ("All", "Props", "SGPX")), ("reportpicks", ("Today", "SGPX", "How we did"))):
        js = (WEB / "js" / f"{page}.js").read_text(encoding="utf-8")
        call = js[js.index(f'subtabbedHTML("{page}", ['):]
        call = call[:call.index("]])")]
        for n in names:
            assert f', "{n}"' in call, (page, n)
        css = (WEB / "css" / f"{page}.css").read_text(encoding="utf-8")
        assert ".sn-s { display: none; }" in css
        m = css[css.rindex("@media (max-width: 720px) {"):]
        assert f'[data-subnav="{page}"] .subnav {{ flex-wrap: nowrap;' in m, page
        assert f'[data-subnav="{page}"] .subnav-hint, .sn-f {{ display: none; }}' in m and ".sn-s { display: inline; }" in m


if __name__ == "__main__":
    ran = fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            ran += 1
            try:
                fn()
            except (AssertionError, ValueError) as e:
                fails += 1
                print("FAIL", name, str(e)[:200])
    print(f"{ran} tests, {fails} failed" if fails else f"{ran} tests passed.")
    raise SystemExit(1 if fails else 0)
