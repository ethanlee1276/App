"""A game report its reader has had open before opens on what is new since then (30 December 2026).

A report is read in the afternoon and bet in the evening, and in between the prices and the injury report move: on 28
December eight of nine NBA games' lines had moved between 3:41 PM and 7:12 PM. "What changed" said all of it since the
report was first written, folded, to a new reader and to one who had read it an hour ago alike. Now (js/report.js, NEW
SINCE YOU LAST LOOKED) somebody who comes back gets what is new for THEM first: what the report has written down since they
last had it open, and our picks if those have posted since. Report Picks says the same of a game in its row.

The sentences come from the engine here (engine/reportlog.update, engine/gamereport.sec_changes), so the page is held to the
words that really reach it.

    python3 tests/test_a_report_you_come_back_to_says_what_is_new.py            (QB_BROWSER_TESTS=1 for the walk in a browser)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from engine import gamereport as R  # noqa: E402
from engine import reportlog as L  # noqa: E402

JS = ROOT / "web" / "js"
APP = (JS / "app.js").read_text(encoding="utf-8")
DAY = "2026-12-30"
WHO = {"Jaylen Brown": "BOS", "Derrick White": "BOS", "OG Anunoby": "NYK", "Jalen Brunson": "NYK", "Miles McBride": "NYK"}


def _fn(name):
    i = APP.index(f"function {name}(")
    return APP[i:APP.index("\n}\n", i) + 3]


def _sec(snaps, sport="nba", home="NYK", away="BOS"):
    """The report's own "What changed" after these builds: [(Eastern time, facts)], the first the report's first."""
    path = Path(tempfile.mkdtemp()) / "log.json"
    key, got = f"{away}@{home}|{DAY}", {}
    for at, facts in snaps:
        got = L.update(path, {key: (dict({"who": WHO}, **facts), home, away)}, f"{DAY}T{at}:00", today=dt.date(2026, 12, 30))
    c = R.Ctx({"away": away, "home": home, "date": DAY}, {}, sport=sport, names={}, meta={}, conn=None)
    c.changes = got[key]
    return R.sec_changes(c)


def _report(snaps, picks=0, parlays=0, posted="", built=None, **over):
    secs = []
    if picks or posted:
        card = {"key": "card", "title": "Our picks for this game", "blocks": [{"type": "picks", "items": [
            {"rank": i + 1, "player": p, "team": WHO[p], "pick": f"{p} over 3.5 assists", "price": "FanDuel -115", "chance": 0.6}
            for i, p in enumerate(list(WHO)[:picks])]}]}
        if posted:
            card["posted_at"] = posted
        secs.append(card)
    if parlays:
        secs.append({"key": "parlays", "title": "Parlays", "blocks": [{"type": "parlays", "items": [
            {"title": f"Parlay {i}", "legs": [{"player": p, "team": WHO[p], "pick": f"{p} over 3.5 assists"} for p in list(WHO)[i % 2:i % 2 + 2]]}
            for i in range(parlays)]}]})
    changed = _sec(snaps)
    return dict({"game": "BOS@NYK", "away": "BOS", "home": "NYK", "date": DAY, "starts": f"{DAY}T19:30:00-05:00",
                 "built_at": f"{DAY}T{built or snaps[-1][0]}:00", "minutes": 5,
                 "sections": secs + ([changed] if changed else [])}, **over)


RIG = r"""
const vm = require('vm'), fs = require('fs');
let NOW = 0;
class D extends Date { constructor(...a) { if (a.length) super(...a); else super(NOW); } static now() { return NOW; } }
const store = {}, timers = [];
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const ctx = { window: {}, Date: D, Intl, console, escapeHtml: esc, escapeAttr: esc, icon: (n) => `[${n}]`, teamName: (t) => t,
  playerAvatar: (n, t) => `{face ${n} ${t}}`, teamMarkIn: (s, t) => `{club ${t}}`, slugify: (s) => String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-'),
  localStorage: { getItem: (k) => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); } },
  document: { visibilityState: 'visible', addEventListener() {}, querySelectorAll: () => [], getElementById: () => null },
  state: { view: 'game', data: {}, gameId: 'x' }, gameStartMs: (g) => Date.parse(g.starts), settings: () => ({ tz: 'America/New_York' }),
  setTimeout: (f, ms) => { timers.push([f, NOW + ms]); return timers.length; }, clearTimeout: (i) => { timers[i - 1] = null; } };
vm.createContext(ctx);
vm.runInContext(CLOCKS, ctx);
vm.runInContext(fs.readFileSync(REPORT, 'utf8'), ctx);
const QR = ctx.window.QBReport, at = (hhmm) => Date.parse(`2026-12-30T${hhmm}:00-05:00`);
const run = () => { timers.forEach((t, i) => { if (t && t[1] <= NOW) { timers[i] = null; t[0](); } }); };
const plain = (h) => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').replace(/ ,/g, ',').trim();
const out = STEPS.map((s) => {
  NOW = at(s.at) + (s.plus || 0);
  run();
  if (s.view) ctx.state.view = s.view;
  if (s.hidden != null) ctx.document.visibilityState = s.hidden ? 'hidden' : 'visible';
  if (s.list) return QR.newSince('nba', s.list);
  if (!s.report) return null;
  const h = QR.html(s.report, Object.assign({ sport: 'nba' }, s.extras || {})).replace(/\s+/g, ' ');
  const i = h.indexOf('gr-since"'), q = /<p class="gr-watch-quiet">(.*?)<\/p>/.exec(h);
  const card = i < 0 ? '' : h.slice(i, h.indexOf('gr-card'));
  return { quiet: q ? plain(q[1]) : '', head: card ? plain((/gr-watch-h">(.*?)<\/div>/.exec(card) || [])[1] || '') : '',
           lines: [...card.matchAll(/<li( class="(\w+)")?>(.*?)<\/li>/g)].map((m) => [m[2] || '', plain(m[3])]), more: plain((/gr-since-all[^>]*>(.*?)<\/button>/.exec(card) || [])[1] || '') };
});
console.log(JSON.stringify({ out, store }));
"""


def _walk(*steps, report=None):
    node = shutil.which("node")
    if not node:
        return None, None
    js = (f"const REPORT = {json.dumps(str(report or JS / 'report.js'))}, STEPS = {json.dumps(steps)}, CLOCKS = "
          + json.dumps(_fn("tzOpts") + _fn("tzTime") + _fn("stampMs")) + ";" + RIG)
    got = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert got.returncode == 0, got.stderr[-1500:]
    d = json.loads(got.stdout)
    return d["out"], d["store"]


AFTERNOON = ("14:30", {"spread": -4.5, "total": 229.5, "sim_home": 0.60, "injuries": {"Jaylen Brown": "questionable"}, "pulled": []})
EVENING = ("16:20", {"spread": -6.0, "total": 227.5, "sim_home": 0.66, "injuries": {"Jaylen Brown": "out"}, "pulled": ["Jaylen Brown"]})


def test_each_change_carries_its_own_time():
    sec = _sec([AFTERNOON, EVENING])
    heads = [b for b in sec["blocks"] if b["type"] == "h"]
    assert heads == [{"type": "h", "text": "Wed 4:20 PM ET", "at": f"{DAY}T16:20:00"}], heads


def test_the_first_time_there_is_no_card_and_the_next_time_it_says_what_moved():
    first, later = _report([AFTERNOON]), _report([AFTERNOON, EVENING])
    out, store = _walk({"at": "15:41", "report": first}, {"at": "15:42"}, {"at": "18:41", "report": later})
    if out is None:
        return
    assert not out[0]["lines"] and not out[0]["quiet"], out[0]
    assert out[2]["head"] == "New since you last looked 3 hr ago", out[2]
    assert out[2]["lines"] == [
        ["down", "{face Jaylen Brown BOS} Jaylen Brown (BOS) is now out (listed questionable before)"],
        ["", "[chart] The spread moved from NYK −4.5 to NYK −6"],
        ["", "[chart] The total moved from 229.5 to 227.5"],
        ["", "[chart] Our simulator moved NYK from 60% to 66% to win"]], out[2]["lines"]
    # On this device only, one short note a report.
    kept = json.loads(store["qb_report_read_v1"])
    assert list(kept) == [f"nba|BOS@NYK|{DAY}"] and len(store["qb_report_read_v1"]) < 260, kept


def test_what_they_had_already_seen_is_not_said_again_and_two_moves_are_one():
    snaps = [AFTERNOON, ("15:10", dict(AFTERNOON[1], spread=-5.0)), ("16:20", dict(AFTERNOON[1], spread=-5.5, total=228.5)),
             ("17:05", dict(AFTERNOON[1], spread=-7.0, total=229.5))]
    out, _ = _walk({"at": "15:41", "report": _report(snaps[:2])}, {"at": "15:42"}, {"at": "18:41", "report": _report(snaps)})
    if out is None:
        return
    assert not out[0]["lines"], "a first visit is told nothing is new"
    # From where they left it (−5), and the total that went and came back is no news.
    assert out[2]["lines"] == [["", "[chart] The spread moved from NYK −5 to NYK −7"]], out[2]["lines"]


def test_a_change_stamped_before_they_opened_it_but_not_on_their_screen_is_new():
    # The build is stamped 3:40 and reaches the site at 3:45; the reader opened the one before it at 3:41.
    old, new = _report([AFTERNOON]), _report([AFTERNOON, ("15:40", dict(AFTERNOON[1], total=231.0))])
    out, _ = _walk({"at": "15:41", "report": old}, {"at": "15:42"}, {"at": "15:46", "report": new})
    if out is None:
        return
    assert out[2]["lines"] == [["", "[chart] The total moved from 229.5 to 231"]], out[2]


def test_our_picks_posted_since_lead_the_card():
    before = _report([AFTERNOON])
    after = _report([AFTERNOON, EVENING], picks=5, parlays=9, posted=f"{DAY}T23:41:00Z")
    out, _ = _walk({"at": "15:41", "report": before}, {"at": "15:42"}, {"at": "18:55", "report": after},
                   {"at": "18:56"}, {"at": "19:10", "report": after})
    if out is None:
        return
    assert out[2]["lines"][0] == ["ours", "[ticket] Our picks are in: 5 picks and 9 parlays, posted 6:41 PM"], out[2]["lines"]
    assert not out[4]["lines"], "read at 6:55, so nothing is new at 7:10"
    none = _report([AFTERNOON, EVENING], picks=0, posted=f"{DAY}T23:41:00Z")
    out, _ = _walk({"at": "15:41", "report": before}, {"at": "15:42"}, {"at": "18:55", "report": none})
    assert not any(t == "ours" for t, _w in out[2]["lines"]), "a card with no pick on it has no picks to announce"


def test_a_bet_the_report_holds_on_a_man_now_out_is_named():
    posted = f"{DAY}T20:15:00Z"
    snaps = [("14:30", {"injuries": {}, "pulled": []}), ("16:20", {"injuries": {"Jaylen Brown": "out"}, "pulled": ["Jaylen Brown"]})]
    out, _ = _walk({"at": "15:41", "report": _report(snaps[:1], picks=2, parlays=4, posted=posted)}, {"at": "15:42"},
                   {"at": "18:41", "report": _report(snaps, picks=2, parlays=4, posted=posted)})
    if out is None:
        return
    assert [t for t, _w in out[2]["lines"]] == ["down"], out[2]["lines"]
    said = out[2]["lines"][0][1]
    assert said.endswith("Jaylen Brown (BOS) is listed out In 1 pick and 2 parlays we posted here. What we posted never changes, so don’t bet those as written."), said
    # Before our picks post, the report written since has already dropped him: nothing to warn about.
    out, _ = _walk({"at": "15:41", "report": _report(snaps[:1], picks=2)}, {"at": "15:42"}, {"at": "18:41", "report": _report(snaps, picks=2)})
    assert out[2]["lines"] == [["down", "{face Jaylen Brown BOS} Jaylen Brown (BOS) is listed out"]], out[2]["lines"]


def test_the_same_visit_keeps_its_card_and_a_slip_of_the_thumb_is_no_visit():
    first, later = _report([AFTERNOON]), _report([AFTERNOON, EVENING])
    out, _ = _walk({"at": "15:41", "report": first}, {"at": "15:42"}, {"at": "18:41", "report": later},
                   {"at": "18:42", "report": later}, {"at": "18:43", "view": "reportpicks"}, {"at": "18:50", "view": "game", "report": later})
    if out is None:
        return
    assert out[2]["lines"] == out[3]["lines"] == out[5]["lines"] and len(out[2]["lines"]) == 4, "the card went while they were still there"
    # …and stands after a look at another game's report in between.
    other = dict(first, game="PHI@MIA")
    out, _ = _walk({"at": "15:41", "report": first}, {"at": "15:42"}, {"at": "18:41", "report": later}, {"at": "18:42"},
                   {"at": "18:43", "report": other}, {"at": "18:44"}, {"at": "18:46", "report": later})
    assert len(out[6]["lines"]) == 4 and not out[4]["lines"], (out[4], out[6])
    # Opened for two seconds and left: not read, so the news is still news later.
    out, _ = _walk({"at": "15:41", "report": first}, {"at": "15:42"}, {"at": "18:41", "report": later}, {"at": "18:41", "plus": 2000, "view": "simple"},
                   {"at": "19:05", "view": "game", "report": later})
    assert len(out[4]["lines"]) == 4, out[4]
    # …nor is a page drawn in a tab nobody is looking at.
    out, _ = _walk({"at": "15:41", "report": first}, {"at": "15:42"}, {"at": "18:41", "hidden": True, "report": later}, {"at": "18:50", "report": later},
                   {"at": "19:05", "hidden": False, "report": later})
    assert len(out[4]["lines"]) == 4, out[4]


def test_nothing_moved_is_said_in_the_quiet_line_of_a_report_written_since():
    r = _report([AFTERNOON])
    out, _ = _walk({"at": "15:41", "report": r}, {"at": "15:42"}, {"at": "18:41", "report": dict(r, built_at=f"{DAY}T18:20:00")},
                   {"at": "18:42"}, {"at": "19:01", "report": dict(r, built_at=f"{DAY}T18:20:00")})
    if out is None:
        return
    assert out[2]["quiet"] == "[check] Nothing big has moved since you last looked, 3 hr ago" and not out[2]["lines"], out[2]
    assert out[4]["quiet"] == "", "the same report as they read is no word on what has happened since"
    watch = {"checked_at": "2026-12-30T23:38:00Z", "updates": [], "news": []}
    out, _ = _walk({"at": "15:41", "report": r, "extras": {"watch": watch}}, {"at": "15:42"},
                   {"at": "18:41", "report": dict(r, built_at=f"{DAY}T18:20:00"), "extras": {"watch": watch}})
    assert out[0]["quiet"].startswith("[check] No new injury moves or headlines since this report was written"), out[0]
    assert out[2]["quiet"] == "[check] Nothing big has moved since you last looked, 3 hr ago · checked 3 min ago", out[2]


def test_a_started_game_and_a_report_without_times_say_nothing():
    first, later = _report([AFTERNOON]), _report([AFTERNOON, EVENING])
    out, _ = _walk({"at": "15:41", "report": first}, {"at": "15:42"}, {"at": "19:35", "report": later}, {"at": "19:36", "report": dict(later, kept="Wed 7:28 PM ET")})
    if out is None:
        return
    assert not out[2]["lines"] and not out[3]["lines"], "the game has started"
    bare = json.loads(json.dumps(later))
    for b in bare["sections"][-1]["blocks"]:
        b.pop("at", None)
    out, store = _walk({"at": "15:41", "report": bare}, {"at": "15:42"}, {"at": "18:41", "report": bare})
    assert not out[2]["lines"] and "qb_report_read_v1" not in store, "a report from before its changes had times on them"


def test_every_kind_of_change_the_engine_writes_is_folded_and_ordered():
    a = {"spread": 1.5, "kickoff": "19:30", "injuries": {"Derrick White": "questionable", "OG Anunoby": "questionable"}, "pulled": ["Miles McBride"],
         "reads": {"Jalen Brunson": "neutral"}, "practice": {"OG Anunoby": "DNP"}, "qb": [], "starters": {}, "starter_word": "starting goalie",
         "confirmed": {"NYK": False}, "lineups": False, "weather": {"temp_f": 51.0, "wind_mph": 6.0, "precip_chance": 0.1}}
    b = dict(a, spread=0.0, kickoff="20:00", injuries={"OG Anunoby": "questionable", "Jaylen Brown": "questionable"}, pulled=[],
             reads={"Jalen Brunson": "avoid"}, practice={"OG Anunoby": "Limited"}, qb=["Jalen Brunson starts for NYK (Miles McBride out)"],
             starters={"BOS": "Jeremy Swayman", "NYK": "Igor Shesterkin"}, confirmed={"NYK": True}, lineups=True,
             weather={"temp_f": 44.0, "wind_mph": 18.0, "precip_chance": 0.6})
    c = dict(b, spread=-2.0, injuries={"Derrick White": "questionable", "OG Anunoby": "doubtful"}, pulled=["OG Anunoby", "Derrick White"],
             reads={"Jalen Brunson": "good"}, practice={"OG Anunoby": "Full"}, weather={"temp_f": 38.0, "wind_mph": 18.0, "precip_chance": 0.6})
    out, _ = _walk({"at": "13:00", "report": _report([("12:00", a)])}, {"at": "13:01"},
                   {"at": "18:41", "report": _report([("12:00", a), ("14:00", b), ("16:00", c)])})
    if out is None:
        return
    lines = out[2]["lines"]
    assert lines[:3] == [
        ["down", "{face OG Anunoby NYK} OG Anunoby (NYK) is now doubtful (listed questionable before)"],
        ["", "{face Jalen Brunson NYK} Jalen Brunson starts for NYK (Miles McBride out)"],
        ["down", "{face Derrick White BOS} Every book took down its props on Derrick White (BOS)"]], lines
    said = " | ".join(w for _t, w in lines)
    assert "Jaylen Brown" not in said, "listed and off again since they looked is no news"
    assert "props on OG Anunoby" not in said, "a man who is out has his props down"
    assert out[2]["more"] == "7 more under What changed" and len(lines) == 6, (out[2]["more"], lines)
    # The ones under the fold, in the words they will have.
    whole, _ = _walk({"at": "13:00", "report": _report([("12:00", a)])}, {"at": "13:01"},
                     {"at": "18:41", "report": _report([("12:00", a), ("14:00", b), ("16:00", c)])}, report=_all_of_it())
    said = [w for _t, w in whole[2]["lines"]]
    for want in ("{club BOS} BOS named its starting goalie: Jeremy Swayman", "[people] Both lineups are out",
                 "[chart] The spread moved from BOS −1.5 to NYK −2", "[clock] Kickoff moved from 7:30 PM to 8:00 PM ET",
                 "[cloud] The forecast moved from 51°F, wind 6 mph, a 10% chance of rain to 38°F, wind 18 mph, a 60% chance of rain",
                 "{face OG Anunoby NYK} OG Anunoby (NYK) practiced fully (the day before: limited)",
                 "{face Jalen Brunson NYK} The read on Jalen Brunson (NYK) went from neutral to favorable",
                 "{face Miles McBride NYK} The books have props on Miles McBride (NYK) again"):
        assert want in said, (want, said)


def _all_of_it():
    """The page with no bound on how many it shows, for reading every line."""
    s = (JS / "report.js").read_text(encoding="utf-8")
    assert s.count("SINCE_MAX = 6;") == 1
    p = Path(tempfile.mkdtemp()) / "report.js"
    p.write_text(s.replace("SINCE_MAX = 6;", "SINCE_MAX = 60;"), encoding="utf-8")
    return p


def test_report_picks_says_how_many_are_new_and_none_once_read():
    first, later = _report([AFTERNOON]), _report([AFTERNOON, EVENING])
    out, _ = _walk({"at": "15:40", "list": later}, {"at": "15:41", "report": first}, {"at": "15:42"}, {"at": "18:40", "list": later},
                   {"at": "18:41", "report": later}, {"at": "18:42"}, {"at": "18:43", "list": later}, {"at": "19:40", "list": later})
    if out is None:
        return
    assert [out[0], out[3], out[6], out[7]] == [0, 4, 0, 0], out
    js = (JS / "reportpicks.js").read_text(encoding="utf-8")
    body = js[js.index("function rpGameHTML("):js.index("\n}\n", js.index("function rpGameHTML("))]
    assert 'phase === "next" ? rpNewWords(d, key) : ""' in body, "only a game still to play"
    fill = js[js.index("  loadReport().then((R) => {"):]
    assert '"[data-rpk-new][hidden]"' in fill[:fill.index("[data-rpk-tix]")], "the page opened cold fills it once the script is here"


def test_sixty_reports_are_kept_and_the_oldest_go():
    first = _report([AFTERNOON])
    steps = []
    for i in range(70):
        hh, mm = divmod(9 * 60 + i * 2, 60)
        steps += [{"at": f"{hh:02d}:{mm:02d}", "report": dict(first, game=f"A{i}@NYK")}, {"at": f"{hh:02d}:{mm + 1:02d}"}]
    _out, store = _walk(*steps)
    if store is None:
        return
    kept = json.loads(store["qb_report_read_v1"])
    assert len(kept) == 60 and f"nba|A69@NYK|{DAY}" in kept and f"nba|A9@NYK|{DAY}" not in kept, len(kept)


def test_the_card_leads_the_report_and_its_button_opens_the_whole_list():
    js = (JS / "report.js").read_text(encoding="utf-8")
    assert "${tools}${fresh}${watch}<div class=\"card gr-card\">" in js
    assert 'closest("[data-gr-changes]")' in js and 'document.getElementById("gr-changes")' in js
    css = (ROOT / "web" / "css" / "report.css").read_text(encoding="utf-8")
    for cls in re.findall(r'class="(?:card )?(gr-since[\w-]*)', js) + ["gr-since-list li.down"]:
        assert f".{cls}" in css, cls


def _boards():
    """The same NFL game's board at 2:30 PM and at 4:20 PM, whole, as the build writes them."""
    import copy
    from engine import db, gameparlays as GP
    T = __import__("test_the_parlays_are_made_of_the_reports_picks")
    where = Path(tempfile.mkdtemp()) / "web" / "data" / "recommendations.json"
    where.parent.mkdir(parents=True)

    def board(at, status, kraft, temp, wind, wet, **g):
        r = copy.deepcopy(T._nfl_result()[0])
        man = lambda t, p, pos, st: {"team": t, "player": p, "position": pos, "status": st}  # noqa: E731
        r["games"][0].update(g, scan={"injuries": [man("DET", "Amon-Ra St. Brown", "WR", status)] + kraft * [man("GB", "Tucker Kraft", "TE", "QUESTIONABLE")],
                                      "pulled": []},
                             weather={"forecast": True, "dome": False, "temp_f": temp, "wind_mph": wind, "precip_chance": wet, "rain": wet > .5, "snow": False})
        r["built_at"] = at
        r["game_parlays"] = GP.build(r, "nfl")
        GP.attach_ranked(r, "nfl")
        R.attach(r, conn=db.connect(":memory:"), ideas={}, out=str(where), at=at)
        r.pop("locked", None)
        return r
    return (board("2026-12-30T14:30:00", "QUESTIONABLE", 1, 51.0, 6.0, .1, spread=-2.5, total=48.5, kickoff="13:00", sim={"p_home_win": .58}),
            board("2026-12-30T16:20:00", "OUT", 0, 44.0, 18.0, .6, spread=-3.5, total=46.0, kickoff="13:05", sim={"p_home_win": .64}))


def test_in_a_browser_a_report_read_and_opened_again():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck as RC
    was = {k: os.environ.get(k) for k in ("QB_PARLAY_POST_LATE", "QB_REPORT_PICKS_POST")}
    os.environ.update({k: "off" for k in was})
    try:
        first, later = (json.dumps(b) for b in _boards())
    finally:
        for k, v in was.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
    srv, port = RC._serve()
    base, now = f"http://127.0.0.1:{port}", {"board": first}
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists("/opt/pw-browsers/chromium"):
        kw["executable_path"] = "/opt/pw-browsers/chromium"

    def route(q):
        u = q.request.url
        path = u[len(base):].split("?")[0] if u.startswith(base) else None
        if path is None:
            return q.abort()
        if not path.startswith(("/api/", "/data/")):
            return q.continue_()
        body = json.dumps(RC.SWEEP_MEMBER) if path.startswith("/api/billing/status") else now["board"] if "recommendations" in path else "{}"
        return q.fulfill(status=200, content_type="application/json", body=body)
    NEWS = "[...document.querySelectorAll('.rpk-new')].filter((e) => e.offsetHeight).map((e) => e.textContent)"
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch(**kw)
            for w, h, phone in ((320, 700, True), (1280, 900, False)):
                now["board"], errors = first, []
                c = br.new_context(viewport={"width": w, "height": h}, is_mobile=phone, has_touch=phone, service_workers="block")
                g = c.new_page()
                g.on("pageerror", lambda e: errors.append(str(e)))
                g.route("**/*", route)
                g.add_init_script(RC.SWEEP_INIT)

                def lists(again=""):
                    g.goto(f"{base}/index.html?sport=nfl{again}#reportpicks", wait_until="load")
                    g.wait_for_selector(".rpk-game .rpk-tix .gr-parlay", timeout=20000, state="attached")
                    return g.evaluate(NEWS)

                def opened():
                    g.evaluate("document.querySelector('.rpk-game').open = true")
                    g.locator(".rpk-open").first.click()
                    g.wait_for_selector("#gp-sec-report .gr-card", timeout=20000)
                assert lists() == [], (w, "nothing is new in a report never opened")
                opened()
                for _ in range(40):
                    if g.evaluate("!!localStorage.getItem('qb_report_read_v1')"):
                        break
                    g.wait_for_timeout(250)
                assert g.locator(".gr-since").count() == 0, w
                # Three hours later the report has been written again.
                g.evaluate("""() => { const k = 'qb_report_read_v1', x = JSON.parse(localStorage.getItem(k));
                  Object.values(x).forEach((v) => { v.now.t -= 108e5; v.was.t -= 108e5; }); localStorage.setItem(k, JSON.stringify(x)); }""")
                now["board"] = later
                assert lists("&again=1") == ["7 new since you last looked"], (w, g.evaluate(NEWS))
                opened()
                card = g.locator(".gr-since")
                assert card.locator("li").count() == 6 and "3 hr ago" in card.inner_text(), (w, card.inner_text())
                assert "Amon-Ra St. Brown (DET WR) is now out" in card.locator("li").first.inner_text().replace("\n", " "), w
                assert g.evaluate("document.querySelector('.gr-since').getBoundingClientRect().top < document.querySelector('.gr-card').getBoundingClientRect().top"), w
                card.locator(".gr-since-all").click()
                for _ in range(20):
                    at = g.evaluate("(() => { const d = document.getElementById('gr-changes'), r = d.getBoundingClientRect(); return [d.open, Math.round(r.top)]; })()")
                    if at[0] and 40 < at[1] < 260:
                        break
                    g.wait_for_timeout(150)
                assert at[0] and 40 < at[1] < 260, (w, "the whole list is open and in view", at)
                g.wait_for_timeout(4200)
                g.evaluate("switchView('reportpicks', true)")
                g.wait_for_selector(".rpk-game", timeout=20000)
                assert g.evaluate(NEWS) == [], (w, "read now", g.evaluate(NEWS))
                assert g.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0 and not errors, (w, errors)
                c.close()
            br.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            n += 1
            print("ok", k)
    print(f"{n} tests passed.")
