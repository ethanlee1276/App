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
         {"player": "Any One", "side": "UNDER", "line": 2.5, "market": "Sacks", "anchor": "x", "sealed": "2026-12-26T12:01",
          "lead_min": 1850}]


def _code():
    """The page's own code, with the words it puts a bet in."""
    end = MORE.index("\n}\n", MORE.index("async function renderVerify() {")) + 3
    at = MORE.find("const VF_DOES = {")
    return MORE[at if at >= 0 else MORE.index("async function renderVerify() {"):end]


def _page(days, taps, answers):
    """The page over a witness file with these days: what it says before a tap, and what each day holds after `taps`
    (a list of the days tapped, in order). `answers` is what the site gives each time a day's file is asked for."""
    fn = _code()
    js = """
const W = %s, ANSWERS = %s, asked = [];
const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const oddsTxt = (v) => (v > 0 ? "+" : "") + v;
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
    assert html.count('class="st-row seal-pick st-indent"') == 2, ("two picks, once", html)
    assert "Some &lt;Body&gt; over 1.5 Receptions" in html and "block 900" in html and "90 min before the game" in html
    assert "stamped, pending" in html and "31 hours before the game" in html and "1850" not in html


def test_a_day_is_one_line_until_it_is_opened_and_is_read_once():
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return
    days = [{"date": "2026-12-26", "n": 2, "anchored": 2, "bitcoin": 1, "open": True},
            {"date": "2026-12-27", "n": 4, "anchored": 0, "bitcoin": 0, "open": False}]
    days += [{"date": "2026-W17", "n": 1158, "anchored": 1, "bitcoin": 0, "open": False}]
    out = _page(days, [0, 0, 1, 0], [{"date": "2026-12-26", "picks": PICKS}])
    assert "2026-12-26 — 2 picks, 2 anchored, 1 on Bitcoin</summary></details>" in out["before"], out["before"][-900:]
    assert "2026-12-27 — 4 picks, 0 anchored, 0 on Bitcoin · the picks show once the games are over</summary>" in out["before"]
    assert "NFL, week 17 — 1,158 picks, 1 anchored" in out["before"], "a week's label in words, a thousand with its comma"
    assert out["before"].index("Days</div>") < out["before"].index("Anchors</div>"), "the picks before the technical rows"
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


def test_each_bet_is_said_in_words_with_its_price():
    """The page read "Michael McCarron over 0.5 anytime_goal" and "KXNFLGAME-26DEC28NYGDET-DET no 64.0 kalshi_ml"."""
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return
    says = [
        (("Quentin Grimes", "OVER", 2.5, "reb", -135), "Quentin Grimes over 2.5 rebounds, -135"),
        (("Jalen Johnson", "UNDER", 35.5, "pra", 100), "Jalen Johnson under 35.5 pts+reb+ast, +100"),
        (("Michael McCarron", "OVER", 0.5, "anytime_goal", 450), "Michael McCarron to score a goal, +450"),
        (("Leon Draisaitl", "UNDER", 0.5, "goals", -120), "Leon Draisaitl not to score a goal, -120"),
        (("Leon Draisaitl", "OVER", 1.5, "goals", 900), "Leon Draisaitl over 1.5 goals, +900"),
        (("Samari Howard", "OVER", 0.5, "first_td", 900), "Samari Howard to score the first touchdown, +900"),
        (("Josh Giddey", "OVER", 0.5, "triple_double", 700), "Josh Giddey to have a triple-double, +700"),
        (("JMU", "OVER", 0.5, "moneyline", -150), "JMU to win, -150"),
        (("CAM", "OVER", -31.5, "spread", -110), "CAM −31.5, -110"),
        (("CAM", "OVER", 3, "spread", -110), "CAM +3, -110"),
        (("MTL@VGK", "UNDER", 6.5, "total", -115), "MTL at VGK under 6.5 in total, -115"),
        (("KXNFLGAME-26DEC28NYGDET-DET", "NO", 64.0, "kalshi_ml", None), "DET not to win, on Kalshi at 64¢"),
        (("KXNCAAFGAME-26DEC28DUKEARIZ-DUKE", "YES", 24.5, "kalshi_ml", 300), "DUKE to win, on Kalshi at 24.5¢"),
        (("Somebody New", "OVER", 3.5, "first_3_innings", None), "Somebody New over 3.5 first 3 innings"),
    ]
    rows = [dict(zip(("player", "side", "line", "market", "odds"), pick)) for pick, _ in says]
    js = ("const oddsTxt = (v) => (v > 0 ? '+' : '') + v;\n%s\nconsole.log(JSON.stringify(%s.map((p) => vfBet(p, %s))));"
          % (_code(), json.dumps(rows), json.dumps({"reb": "rebounds", "pra": "pts+reb+ast", "goals": "goals"})))
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-1500:]
    got = json.loads(r.stdout)
    assert got == [w for _, w in says], [(a, b) for a, (_, b) in zip(got, says) if a != b]


def test_a_phone_shows_when_each_pick_was_sealed_and_the_proof_to_download():
    """A phone leaves the third column of these rows out (styles.css .st-sub), and on this page the third column is the
    proof: the minute it was sealed, how long before the game, and an anchor's file to download. On a computer the
    column was 90 pixels wide, five lines to a pick."""
    css = (ROOT / "web" / "css" / "more.css").read_text(encoding="utf-8")
    at = css.index(".seal-head { overflow-wrap: anywhere; }")
    rule = css[at:css.index("\n}\n", at)]
    assert ".seal-pick { grid-template-columns: minmax(0, 1fr) auto 350px; }" in rule
    rule = rule[rule.index("@media (max-width: 640px) {"):]
    assert ".seal-pick { grid-template-columns: minmax(0, 1fr) auto; }" in rule and ".seal-sub { display: block; grid-column: 1 / -1;" in rule
    code = _code()
    assert code.count('<span class="st-sub seal-sub">${sub}</span>') == 1 and code.count('class="st-sub') == 1
    styles = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
    assert ".st-sub { display: none; }" in styles, "a phone still leaves the column out on every other page"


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
    from engine import markets
    stats = {p["market"] for x in whole["days"] for p in x["picks"]}
    assert stats and set(page["words"]) == stats, ("a name for every stat in the days, and no other", page["words"])
    assert all(page["words"][m] == markets.label(m).lower() for m in stats)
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
