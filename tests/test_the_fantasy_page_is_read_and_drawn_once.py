#!/usr/bin/env python3
"""THE FANTASY PAGE IS READ ONCE AND DRAWN ONCE (29 December 2026).

It was asked for twice on a cold start: when it opened, and again when the server had said who is reading. Each read
the page's six files (103 KB) and built its whole room. On a slow phone (4x slower, slow 4G) its largest words stood at
8.9 s; they stand at 5.6 s now, and the time the page could not answer a tap fell from 1.9 s to 1.0 s. Counted here,
not timed: how often a file is asked for, how often a room is built, how often a name is read.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
JS = ROOT / "web" / "js"
APP = (JS / "app.js").read_text()
FANTASY = (JS / "fantasy.js").read_text()
WEEK = (JS / "fantasyweek.js").read_text()


def _cut(src, start, end="\n}\n"):
    i = src.index(start)
    return src[i:src.index(end, i) + len(end)]


def _node(js):
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def _room():
    """renderFantasy as far as the page is drawn: past that, what it builds is not this test's."""
    f = _cut(FANTASY, "async function renderFantasy() {")
    return f[:f.index("  if (!d || !d.season) {")] + "  DRAWS.push([d && d.season, fantasyFailed]);\n}\n"


READER = """
let _acctUser = null, _ffTurn = 0, _ffWeek, _ffNight; const window = globalThis, DRAWS = [], ASKED = [], _lastGood = new Map();
const document = { getElementById: () => ({}) };
const wait = (ms, x) => new Promise((r) => setTimeout(r, ms, x));
const read = (name) => { ASKED.push(name); return wait(20, { ok: OK, status: STATUS, json: async () => ({ season: 2026 }) }); };
const paidFetch = read, loadInjuryBoard = () => read("injuries"), ffWeekLoad = () => read("room"),
  loadFantasyWeek = () => read("week"), ffNightLoad = () => read("night");
"""


def test_two_asks_at_once_read_the_files_once_and_draw_once():
    for ok, status, want in (("true", 200, [[2026, False]]), ("false", 503, [[None, True]]), ("false", 404, [[None, False]])):
        got = _node(READER.replace("OK,", ok + ",").replace("STATUS", str(status))
                    + _cut(APP, "function oneAsk(key, make) {") + _room() + """
(async () => { await Promise.all([renderFantasy(), wait(5).then(renderFantasy)]); const first = DRAWS.slice(), n = ASKED.length;
  await renderFantasy(); console.log(JSON.stringify({ first, n, then: DRAWS.length, asked: ASKED.length })); })();""")
        assert got["first"] == want and got["n"] == 5, (got, "drawn twice, or a file read twice")
        assert got["then"] == 2 and got["asked"] == 10, (got, "a later visit reads the files again, as before")


def test_the_page_is_drawn_again_only_for_another_reader():
    i = APP.index("  await acctWho(true);")
    tail = APP[i:APP.index("  acctSync();", i)]
    got = _node("""
let _acctUser = null, ME = { signed_in: true, email: "a@example.com" }, DREW = 0, ASKED = 0; const window = globalThis;
const state = { view: "fantasy" }, renderFantasy = () => { DREW++; }, renderMyBets = () => {};
const fetch = async () => { ASKED++; return { ok: true, json: async () => ME }; };
""" + _cut(APP, "function oneAsk(key, make) {") + _cut(APP, "async function acctWho(force) {") + """
const boot = async () => {""" + tail + """};
(async () => { const out = {};
  await Promise.all([acctWho(), acctWho(), acctWho(true)]); out.asked = ASKED;
  window.FF_DRAWN = undefined; await boot(); out.notYetDrawn = DREW;
  window.FF_DRAWN = JSON.stringify(ME); await boot(); out.same = DREW;
  ME = { signed_in: false }; await boot(); out.another = DREW;
  console.log(JSON.stringify(out)); })();""")
    assert got == {"asked": 1, "notYetDrawn": 1, "same": 1, "another": 2}, got


def test_a_mans_injury_is_found_without_reading_the_whole_league():
    got = _node("""
let READ = 0; const _n = (s) => String(s || "").toLowerCase().normalize("NFD").replace(/[\\u0300-\\u036f]/g, "")
  .replace(/[.'’`-]/g, " ").replace(/\\b(jr|sr|ii|iii|iv|v)\\b/g, "").replace(/\\s+/g, " ").trim();
const ffNorm = (s) => { READ++; return _n(s); };
const rows = []; for (let i = 0; i < 400; i++) rows.push({ player: `Man ${i % 300}${i % 7 ? "" : " Jr."}`, status: i % 11 ? "Out" : "Active", n: i, cleared: i % 13 === 0 });
rows.push({ player: "José Ramírez", status: "Questionable", n: 900 });
let _injBoard = { sports: { nfl: rows } };
""" + _cut(APP, "function isReturnRow(r) {") + _cut(APP, "function injFind(sport, player) {") + """
const was = (p) => rows.find((r) => !isReturnRow(r) && _n(r.player) === _n(p)) || null;
let wrong = 0; for (let i = 0; i < 320; i++) if (injFind("nfl", `man ${i}`) !== was(`man ${i}`)) wrong++;
const read = READ, accent = injFind("nfl", "Jose Ramirez").n, other = injFind("nba", "man 1");
_injBoard = { sports: { nfl: [{ player: "Man 1", status: "Doubtful", n: -1 }] } };
console.log(JSON.stringify({ wrong, read, accent, other, fresh: injFind("nfl", "Man 1").n }));""")
    assert got["wrong"] == 0 and got["accent"] == 900 and got["other"] is None and got["fresh"] == -1, got
    assert got["read"] <= 401 + 320, (got["read"], "every man on the page read the league's whole list again")


def test_the_eastern_clock_is_made_once():
    got = _node("""
let MADE = 0; const Real = Intl.DateTimeFormat; Intl.DateTimeFormat = function (...a) { MADE++; return new Real(...a); };
let easternHour = null;
""" + _cut(WEEK, "  function kickMs(g) {", "\n  }\n") + """
const at = [["2026-12-27", "13:00"], ["2026-09-13", "13:00"], ["2026-11-01", "20:20"], ["2026-12-27", "00:15"], ["", "13:00"]]
  .map(([date, kickoff]) => { const t = kickMs({ date, kickoff }); return t == null ? null : new Date(t).toISOString(); });
console.log(JSON.stringify({ MADE, at }));""")
    assert got["at"] == ["2026-12-27T18:00:00.000Z", "2026-09-13T17:00:00.000Z", "2026-11-02T01:20:00.000Z",
                         "2026-12-27T05:15:00.000Z", None], got
    assert got["MADE"] == 1, (got["MADE"], "a clock was built for every man on the page")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} tests passed.")
