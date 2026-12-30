"""Formatters and tokens: one formatStamp() that honours the Times
setting, one `fmt` shelf, spacing tokens, and the row templates' inline
styles moved to classes so the phone rules lose their !importants.

Audit 2026-09-30, V-24 / D-1 / D-2 (roadmap #50). Build times printed raw
ISO, ISO with the T swapped out, or the UTC hour sliced out of the string
— "Updated 23:41" at 7:41pm Eastern — in no zone the reader chose.
"""

import json
from _app import styles_css  # noqa: E402  (styles.css and every room's own sheet)
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from _app import app_js  # noqa: E402  (app.js and the rooms it loads on first use)

ROOT = Path(__file__).resolve().parents[1]
APP = app_js()
CSS = styles_css()


def _fn(name):
    i = APP.index(f"function {name}(")
    return APP[i:APP.index("\n}\n", i) + 2]


def test_the_stamp_reads_in_the_chosen_zone_and_says_which():
    node = shutil.which("node")
    if not node:
        print("  SKIP node not installed"); return
    prog = ("let _tz = 'America/New_York'; const settings = () => ({ tz: _tz });\n"
            + _fn("tzOpts") + _fn("stampMs") + _fn("formatStamp") + """
      const iso = "2026-09-30T23:41:00Z";
      const out = { ny: formatStamp(iso), nyTime: formatStamp(iso, "time") };
      _tz = "America/Los_Angeles"; out.la = formatStamp(iso, "time");
      out.bad = formatStamp(""); out.junk = formatStamp("not a date");
      out.day = formatStamp("2026-09-30");
      console.log(JSON.stringify(out));""")
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write(prog); path = fh.name
    try:
        r = subprocess.run([node, path], capture_output=True, text=True, timeout=30,
                           env={**os.environ, "TZ": "UTC", "LANG": "en_US.UTF-8"})
    finally:
        os.unlink(path)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert "7:41" in got["nyTime"] and re.search(r"E[DS]T", got["nyTime"]), got
    assert "4:41" in got["la"] and re.search(r"P[DS]T", got["la"]), got
    assert "Sep 30" in got["ny"] and "7:41" in got["ny"]
    assert got["bad"] == "—" and got["junk"] == "—"
    assert "Sep 30" in got["day"] and "2026" in got["day"], "a bare day is that day, not the evening before"


def test_no_build_stamp_prints_raw_iso_or_the_utc_hour():
    assert "(d.generated_at || \"\").slice(11, 16)" not in APP
    assert "((d || {}).generated_at || \"\").slice(11, 16)" not in APP
    assert 'escapeHtml((d.generated_at || "").replace("T", " "))' not in APP
    assert APP.count("formatStamp(d.generated_at") >= 5


def _said(expr, tz):
    """What the page's own functions say on a phone whose clock is set to ``tz``, the Times setting untouched."""
    race = (ROOT / "web" / "js" / "race.js").read_text(encoding="utf-8")
    one = race[race.index("function rcBuilt("):]
    prog = ("const settings = () => ({}); const escapeHtml = (s) => String(s);\n" + _fn("tzOpts") + _fn("stampMs")
            + _fn("formatStamp") + one[:one.index("\n}\n") + 3] + f"console.log(JSON.stringify({expr}));")
    r = subprocess.run(["node", "-"], input=prog, capture_output=True, text=True, timeout=30,
                       env={**os.environ, "TZ": tz, "LANG": "en_US.UTF-8"})
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_a_time_without_a_zone_is_the_boxs_clock_and_not_the_readers():
    """The builders write "2026-12-29T07:36:21": the box's own clock, US Eastern. Read as the reader's clock, every
    "Updated" on the site was one to three hours out for everybody outside the East (seen 30 December 2026)."""
    if not shutil.which("node"):
        print("  SKIP node not installed"); return
    for tz, winter, summer in (("America/Los_Angeles", "4:36 AM PST", "4:36 AM PDT"),
                               ("America/Chicago", "6:36 AM CST", "6:36 AM CDT"),
                               ("America/New_York", "7:36 AM EST", "7:36 AM EDT")):
        got = _said('[formatStamp("2026-12-29T07:36:21", "time"), formatStamp("2026-07-29T07:36:21", "time"), '
                    'formatStamp("2026-12-29T12:36:21Z", "time")]', tz)
        got = [re.sub(r"\s", " ", g) for g in got]
        assert got == [winter, summer, winter], (tz, got)


def test_a_playoff_page_says_when_it_was_updated_in_words():
    if not shutil.which("node"):
        print("  SKIP node not installed"); return
    got = _said('[rcBuilt({ generated_at: "2026-12-29T07:36:21" }), rcBuilt({}), rcBuilt(null), '
                'rcBuilt({ generated_at: "soon" })]', "America/Chicago")
    assert re.sub(r"\s", " ", got[0]) == "Updated Dec 29, 6:36 AM CST.", got
    assert got[1:] == ["", "", ""], "no time in the file: nothing is said"
    race = (ROOT / "web" / "js" / "race.js").read_text(encoding="utf-8")
    assert race.count("rcBuilt(d)") >= 7, "all seven places that say when the numbers were worked out"


def test_no_page_prints_a_time_the_way_a_machine_writes_it():
    """"Built 2026-12-29 07:36." and "Played 2026-12-29T07:36:21": twenty places printed the file's own text. What is
    left is named here: the proof page's stamps are in UTC on purpose, a ticket's own time comes from the owner's
    spreadsheet, and the rest is on the owner's desk or in the sign-up file."""
    left = {"account.js": 1, "app.js": 1, "more.js": 2, "owner.js": 2}
    got = {p.name: p.read_text(encoding="utf-8").count('replace("T", " ")') for p in sorted((ROOT / "web" / "js").glob("*.js"))}
    assert {k: v for k, v in got.items() if v} == left, {k: v for k, v in got.items() if v}


def test_one_shelf_of_formatters():
    i = APP.index("const fmt = Object.freeze({")
    shelf = APP[i:APP.index("});", i)]
    for k in ("odds", "pct", "money", "stamp", "time", "date"):
        assert re.search(rf"get {k}\(\)", shelf), k
    assert "get stamp() { return formatStamp; }" in shelf


def test_spacing_tokens_exist():
    for n, px in ((1, 4), (2, 8), (3, 12), (4, 16), (5, 24), (6, 32)):
        assert f"--sp-{n}: {px}px;" in CSS


def test_the_row_templates_use_classes_and_the_importants_are_gone():
    for name in ("renderSleeperPanel", "renderUFC"):
        body = _fn(name)
        assert 'style="flex:1' not in body, name
    assert '<span class="drow-label">' in _fn("renderSleeperPanel")
    assert '<span class="ufc-verdict ${r._pick ? "bet" : "pass"}">' in _fn("renderUFC")
    assert '[style*="flex:1"]' not in CSS and 'span[style*="text-align:right"]' not in CSS
    for sel in (".drow >", ".ufc-edge-row"):
        lines = [l for l in CSS.splitlines() if l.strip().startswith(sel)]
        assert lines and not any("!important" in l for l in lines), sel


if __name__ == "__main__":
    fails = ran = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); ran += 1; print(f"  ok  {name}")
            except AssertionError as exc:
                fails += 1; print(f"  FAIL {name}: {exc}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
