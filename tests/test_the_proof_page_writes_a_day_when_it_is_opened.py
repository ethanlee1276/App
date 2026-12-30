"""Verify reads and writes a day's picks when the day is opened (web/js/more.js renderVerify, engine/witness.export).

The page lists every sealed pick under its day, folded: 50,744 picks on the live file of 27 December 2026, all written into
the page at once, 204,344 pieces of it on a phone (29 December), and all in the one file the page waits for, 828 KB on the
wire: 14.8 seconds from the tap to its first word on a slow phone. Now a day is one line until it is tapped; then its own
file is read (web/data/witness/<day>.json) and its picks are written, once.

CONTROL: on the code of 28 December the picks are in the page before anybody opens a day; on the code of 29 December the
export writes one file with every pick in it, and a day from a file without them opens on nothing.
"""
import datetime as dt
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
MORE = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")

PICKS = [{"player": "Some <Body>", "side": "OVER", "line": 1.5, "market": "Receptions", "height": 900, "sealed": "2026-12-26T12:00",
          "lead_min": 90},
         {"player": "Any One", "side": "UNDER", "line": 2.5, "market": "Sacks", "anchor": "x", "sealed": "2026-12-26T12:01"}]


def _page(days, taps, answers):
    """The page over a witness file with these days: what it says before a tap, and what each day holds after `taps`
    (a list of the days tapped, in order). `answers` is what the site gives each time a day's file is asked for."""
    at = MORE.index("async function renderVerify() {")
    fn = MORE[at:MORE.index("\n}\n", at) + 3]
    js = """
const W = %s, ANSWERS = %s, asked = [];
const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const formatGameDate = (d) => d, safeHref = (u) => u, location = { origin: "" }, outageHTML = () => "out";
const boardFetch = async (url) => { asked.push(url); const a = ANSWERS.shift();
  if (!a) throw new Error("Failed to fetch");
  return { ok: a !== 404, status: a === 404 ? 404 : 200, json: async () => a }; };
const fetchJSON = async () => ({ data: W });
const heads = [];
const host = { innerHTML: "", querySelectorAll(sel) {
  if (sel !== "[data-vday] > summary") throw new Error(sel);
  [...this.innerHTML.matchAll(/data-vday="(\\d+)"/g)].forEach((m) => { const h = { parentNode: { dataset: { vday: m[1] } }, nextSibling: null, said: [],
    addEventListener(k, f) { this.tap = f; this.kind = k; },
    insertAdjacentHTML(where, html) { if (where !== "afterend" || this.nextSibling) throw new Error("two answers under one day");
      this.said.push(html); this.nextSibling = { html, remove: () => { this.nextSibling = null; } }; } }; heads.push(h); });
  return heads; } };
const document = { getElementById: (id) => id === "verify-body" ? host : null };
%s
renderVerify().then(async () => {
  const before = host.innerHTML;
  for (const i of %s) await heads[i].tap();
  console.log(JSON.stringify({ before, asked, kinds: heads.map((h) => h.kind), said: heads.map((h) => h.said),
    now: heads.map((h) => h.nextSibling && h.nextSibling.html) }));
});
""" % (json.dumps({"head": "ab", "seq": 3, "anchors": [], "days": days}), json.dumps(answers), fn, json.dumps(taps))
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def _is_the_day(html):
    assert html.count('class="st-row st-indent"') == 2, ("two picks, once", html)
    assert "Some &lt;Body&gt; over 1.5 Receptions" in html and "block 900" in html and "90 min before the game" in html
    assert "stamped, pending" in html


def test_a_day_is_one_line_until_it_is_opened_and_is_read_once():
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return
    days = [{"date": "2026-12-26", "n": 2, "anchored": 2, "bitcoin": 1, "open": True},
            {"date": "2026-12-27", "n": 4, "anchored": 0, "bitcoin": 0, "open": False}]
    out = _page(days, [0, 0, 1, 0], [{"date": "2026-12-26", "picks": PICKS}])
    assert "2026-12-26 — 2 picks, 2 anchored, 1 on Bitcoin</summary></details>" in out["before"], out["before"][-900:]
    assert "2026-12-27 — 4 picks, 0 anchored, 0 on Bitcoin · the picks show once the games are over</summary>" in out["before"]
    assert out["asked"] == ["data/witness/2026-12-26.json"], ("its own file, once, however often it is tapped", out["asked"])
    assert out["said"][0][0].count("Reading the day’s picks") == 1 and len(out["said"][0]) == 2
    _is_the_day(out["now"][0])
    assert out["said"][1] == [], "a day still to be played has nothing under it and asks for nothing"


def test_a_day_that_does_not_come_says_so_and_the_next_tap_asks_again():
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return
    day = [{"date": "2026-12-26", "n": 2, "anchored": 2, "bitcoin": 1, "open": True}]
    for first in (None, 404):
        out = _page(day, [0], [first])
        assert "Couldn’t load this day’s picks" in out["now"][0], (first, out["now"])
        out = _page(day, [0, 0, 0], [first, {"date": "2026-12-26", "picks": PICKS}])
        assert len(out["asked"]) == 2
        _is_the_day(out["now"][0])


def test_a_file_from_before_still_opens():
    """The page's code goes live up to 45 minutes before the box writes the new files."""
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return
    out = _page([{"date": "2026-12-26", "n": 2, "anchored": 2, "bitcoin": 1, "picks": PICKS},
                 {"date": "2026-12-27", "n": 4, "anchored": 0, "bitcoin": 0, "picks": []}], [0, 1], [])
    assert "Any One" not in out["before"] and "Some" not in out["before"], "no pick before its day is opened"
    assert out["asked"] == [] and out["said"][1] == []
    _is_the_day(out["now"][0])


def test_the_box_writes_the_page_and_a_file_a_day():
    import test_the_record_has_an_outside_witness as T
    from engine import gate, witness as W
    conn, d = T._ledger(["2026-10-09", "2026-10-10", "2026-10-11", "2026-10-12"])
    store = W.connect(d / "witness.db")
    W.anchor(conn, store, T.NOW, http=T.FakeCalendar(), post=lambda s: True, out_dir=d / "ots")
    (d / "witness").mkdir()
    (d / "witness" / "2026-08-01.json").write_text("{}")              # a day that has left the last 45
    whole = W.export(conn, store, T.NOW, path=d / "witness.json")
    page = json.loads((d / "witness.json").read_text())
    files = {f.name: json.loads(f.read_text()) for f in (d / "witness").iterdir()}
    assert sorted(files) == ["2026-10-09.json", "2026-10-10.json"], ("only days whose games are over, no leftovers", sorted(files))
    assert [(x["date"], x["n"], x["open"]) for x in page["days"]] == [
        ("2026-10-12", 1, False), ("2026-10-11", 1, False), ("2026-10-10", 1, True), ("2026-10-09", 1, True)]
    assert not [x for x in page["days"] if "picks" in x] and "P0" not in json.dumps(page), "no pick in the page's file"
    by_day = {x["date"]: x["picks"] for x in whole["days"]}
    for name, doc in files.items():
        assert doc == {"date": name[:-5], "picks": by_day[name[:-5]]} and len(doc["picks"]) == 1, name
        assert gate.is_free(f"witness/{name}"), "anybody can check the proof"
    assert page["head"] == whole["head"] and page["anchors"] == whole["anchors"]
    # A day that has not changed is not written again; one whose proof reached a Bitcoin block is.
    f = d / "witness" / "2026-10-10.json"
    was = f.stat().st_ino
    W.export(conn, store, T.NOW + dt.timedelta(minutes=20), path=d / "witness.json")
    assert f.stat().st_ino == was
    store.execute("UPDATE anchors SET status='bitcoin', height=930001")
    store.commit()
    W.export(conn, store, T.NOW + dt.timedelta(minutes=40), path=d / "witness.json")
    assert f.stat().st_ino != was and json.loads(f.read_text())["picks"][0]["height"] == 930001
    assert not list(d.glob("*.tmp")) + list((d / "witness").glob("*.tmp"))


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
