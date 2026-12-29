"""Verify writes a day's picks when the day is opened (web/js/more.js renderVerify, 29 December 2026).

The page lists every sealed pick under its day, folded: 50,744 picks on the live file of 27 December, all written into the
page at once, 204,344 pieces of it on a phone. Now a day is one line until it is tapped, and then has its picks once.

CONTROL: on the code before, the picks are in the page before anybody opens a day.
"""
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MORE = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")

WITNESS = {"head": "ab", "seq": 3, "anchors": [], "days": [
    {"date": "2026-12-26", "n": 2, "anchored": 2, "bitcoin": 1, "picks": [
        {"player": "Some <Body>", "side": "OVER", "line": 1.5, "market": "Receptions", "height": 900, "sealed": "2026-12-26T12:00", "lead_min": 90},
        {"player": "Any One", "side": "UNDER", "line": 2.5, "market": "Sacks", "anchor": "x", "sealed": "2026-12-26T12:01"}]},
    {"date": "2026-12-27", "n": 4, "anchored": 0, "bitcoin": 0}]}


def test_a_day_is_one_line_until_it_is_opened():
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return
    at = MORE.index("async function renderVerify() {")
    fn = MORE[at:MORE.index("\n}\n", at) + 3]
    js = """
const W = %s;
const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const formatGameDate = (d) => d, safeHref = (u) => u, location = { origin: "" }, outageHTML = () => "out";
const boardFetch = () => {}, fetchJSON = async () => ({ data: W });
const heads = [];
const host = { innerHTML: "", querySelectorAll(sel) {
  if (sel !== "[data-vday] > summary") throw new Error(sel);
  [...this.innerHTML.matchAll(/data-vday="(\\d+)"/g)].forEach((m) => heads.push({ parentNode: { dataset: { vday: m[1] } }, nextSibling: null,
    addEventListener(k, f, o) { this.tap = f; this.kind = k; this.once = o && o.once; },
    insertAdjacentHTML(where, html) { this.nextSibling = this.nextSibling || {}; this.got = (this.got || "") + where + "|" + html; } }));
  return heads; } };
const document = { getElementById: (id) => id === "verify-body" ? host : null };
%s
renderVerify().then(() => {
  const before = host.innerHTML;
  heads.forEach((h) => { h.tap(); h.tap(); });
  console.log(JSON.stringify({ before, got: heads.map((h) => h.got || ""), kinds: heads.map((h) => h.kind) }));
});
""" % (json.dumps(WITNESS), fn)
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-1500:]
    out = json.loads(r.stdout)
    assert "2026-12-26 — 2 picks, 2 anchored, 1 on Bitcoin</summary></details>" in out["before"], out["before"][-900:]
    assert "Any One" not in out["before"] and "Some" not in out["before"], "no pick before its day is opened"
    assert "2026-12-27 — 4 picks, 0 anchored, 0 on Bitcoin · the picks show once the games are over</summary>" in out["before"]
    day = out["got"][0]
    assert day.startswith("afterend|") and day.count('class="st-row st-indent"') == 2, ("two picks, once, however often it is tapped", day)
    assert "Some &lt;Body&gt; over 1.5 Receptions" in day and "block 900" in day and "90 min before the game" in day
    assert "stamped, pending" in day


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
