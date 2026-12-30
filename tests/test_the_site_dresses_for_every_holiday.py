"""The site wears a look around every holiday, by itself, and takes it off by itself (web/js/holidays.js, holidaysky.js,
web/css/holidays.css, app.js holidayLook; 30 December 2026).

The owner: "Christmas time gets snow on the site and New Year's Day and eve gets a new years theme and all the other
holidays ... literally all of them get themes too", and "There should NOT be a setting toggle for the themes, they
wouldn't take over forever, just around those holiday times". So every day to the end of 2031 is worked out here a second
time (the Hebrew calendar by its own arithmetic, the moon's months against the moon) and held against both lists of
days, the look's own and the short one app.js asks by; no look lasts longer than Christmas's twelve days; and there is
no switch for it. What falls is drawn in a worker, comes down once a day with the day's sign, is over in five seconds
(ten as the year turns), rests while somebody types, and is given up by a phone it is too much for.

CONTROL: a day either way in one row of either list, a look left out, a picture's name misspelled, a sky that never
ends, one that runs on in a hidden tab, one that falls again at every visit: each fails its own test.

    QB_BROWSER_TESTS=1 python3 tests/test_the_site_dresses_for_every_holiday.py
"""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
LOOKS = (ROOT / "web" / "js" / "holidays.js").read_text(encoding="utf-8")
SKY = (ROOT / "web" / "js" / "holidaysky.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "holidays.css").read_text(encoding="utf-8")
FIRST, LAST = dt.date(2026, 12, 30), dt.date(2031, 12, 31)


def _node(js):
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return None
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def _look(body):
    return _node("global.document = { documentElement: { getAttribute: () => null } }; global.window = global;\n" + LOOKS
                 + "\nconst Q = window.QBHoliday, out = {};\n" + body + "\nconsole.log(JSON.stringify(out));")


# --------------------------------------------------------------- the days, worked out again
def _nth(y, m, wd, n):
    """The nth weekday (Monday 0) of a month; -1 is its last."""
    d = dt.date(y, m, 1)
    days = [d + dt.timedelta(i) for i in range(31) if (d + dt.timedelta(i)).month == m and (d + dt.timedelta(i)).weekday() == wd]
    return days[n - 1] if n > 0 else days[n]


def _hebrew_new_year(h):
    """1 Tishri of a Hebrew year: the molad's arithmetic with its four postponements."""
    def elapsed(y):
        months = (235 * y - 234) // 19
        day = 29 * months + (12084 + 13753 * months) // 25920
        return day + 1 if (3 * (day + 1)) % 7 < 3 else day
    a, b, c = elapsed(h - 1), elapsed(h), elapsed(h + 1)
    return dt.date.fromordinal(-1373427 + b + (2 if c - b == 356 else 1 if b - a == 382 else 0))


def _rosh(y):
    return _hebrew_new_year(y + 3761)


def _passover(y):
    return _rosh(y) - dt.timedelta(163)


def _hanukkah(y):
    long = (_hebrew_new_year(y + 3762) - _rosh(y)).days % 10 == 5
    return _rosh(y) + dt.timedelta(30 + (30 if long else 29) + 24)


EASTER = {2027: (3, 28), 2028: (4, 16), 2029: (4, 1), 2030: (4, 21), 2031: (4, 13)}
# Published tables (chinahighlights.com, rmg.co.uk, officeholidays.com, timeanddate.com, read 30 December 2026).
MOON = {"lunar": {2027: (2, 6), 2028: (1, 26), 2029: (2, 13), 2030: (2, 3), 2031: (1, 23)},
        "eid": {2027: (3, 10), 2028: (2, 27), 2029: (2, 15), 2030: (2, 5), 2031: (1, 25)},
        "adha": {2027: (5, 16), 2028: (5, 5), 2029: (4, 24), 2030: (4, 14), 2031: (4, 3)},
        "holi": {2027: (3, 22), 2028: (3, 11), 2029: (3, 1), 2030: (3, 20), 2031: (3, 9)},
        "diwali": {2027: (10, 29), 2028: (10, 17), 2029: (11, 5), 2030: (10, 26), 2031: (11, 14)}}


def _easter(y):
    return dt.date(y, *EASTER[y]) if y in EASTER else None


def _table(key):
    return lambda y: dt.date(y, *MOON[key][y]) if y in MOON[key] else None


def _on(m, d):
    return lambda y: dt.date(y, m, d)


# look: (its own day, days before it, days after it)
WHEN = {
    "newyear": (_on(1, 1), 2, 0), "xmas": (_on(12, 25), 10, 1), "bowl": (lambda y: _nth(y, 2, 6, 2), 0, 0),
    "thanks": (lambda y: _nth(y, 11, 3, 4), 2, 1), "july4": (_on(7, 4), 1, 0), "halloween": (_on(10, 31), 4, 0),
    "easter": (_easter, 2, 0), "love": (_on(2, 14), 2, 0), "patrick": (_on(3, 17), 1, 0), "lunar": (_table("lunar"), 1, 2),
    "mlk": (lambda y: _nth(y, 1, 0, 3), 0, 0), "presidents": (lambda y: _nth(y, 2, 0, 3), 0, 0),
    "mardi": (lambda y: _easter(y) and _easter(y) - dt.timedelta(47), 1, 0), "fools": (_on(4, 1), 0, 0),
    "mother": (lambda y: _nth(y, 5, 6, 2), 1, 0), "memorial": (lambda y: _nth(y, 5, 0, -1), 0, 0),
    "juneteenth": (_on(6, 19), 0, 0), "father": (lambda y: _nth(y, 6, 6, 3), 1, 0), "labor": (lambda y: _nth(y, 9, 0, 1), 0, 0),
    "columbus": (lambda y: _nth(y, 10, 0, 2), 0, 0), "veterans": (_on(11, 11), 0, 0), "muertos": (_on(11, 2), 1, 0),
    "cinco": (_on(5, 5), 0, 0), "earth": (_on(4, 22), 0, 0), "hanukkah": (_hanukkah, 1, 7), "kwanzaa": (_on(12, 26), 0, 6),
    "passover": (_passover, 1, 1), "rosh": (_rosh, 1, 1), "eid": (_table("eid"), 1, 1), "adha": (_table("adha"), 1, 1),
    "diwali": (_table("diwali"), 1, 1), "holi": (_table("holi"), 0, 1),
}


def _expected():
    out = {}
    for key, (own, before, after) in WHEN.items():
        for y in range(2026, 2033):
            d = own(y)
            for n in range(-before, after + 1) if d else ():
                day = d + dt.timedelta(n)
                if FIRST <= day <= LAST:
                    out.setdefault(day.isoformat(), {})[key] = n
    return out


def _runs(want, year):
    """A year's days with a look as app.js writes them: month and day as one number, a stretch as first-last."""
    out, day = [], dt.date(year, 1, 1)
    while day.year == year:
        if day.isoformat() in want:
            n = day.month * 100 + day.day
            if out and out[-1][2] == day - dt.timedelta(1):
                out[-1][1:] = [n, day]
            else:
                out.append([n, n, day])
        day += dt.timedelta(1)
    return " ".join(str(a) if a == b else f"{a}-{b}" for a, b, _ in out)


def test_every_day_to_2031_wears_the_look_of_its_holiday_and_no_other_day_wears_one():
    got = _look("""
for (let d = new Date(2026, 11, 30); d < new Date(2032, 0, 1); d = new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1)) {
  const k = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  out[k] = Q.looksOn(new Date(d.getFullYear(), d.getMonth(), d.getDate(), 18, 30)).map((x) => [x.key, x.day]);
}""")
    if got is None:
        return
    want = _expected()
    assert len(got) == (LAST - FIRST).days + 1
    for day, looks in got.items():
        due = want.get(day, {})
        assert all(due.get(k) == n for k, n in looks) and len(looks) == min(2, len(due)), (day, looks, due)
        if any(n == 0 for n in due.values()) and "newyear" not in due:
            assert looks[0][1] == 0, f"{day}: {looks[0][0]} leads on somebody else's own day {due}"
    worn = [d for d in got if got[d] and d.startswith("2027")]
    assert 50 < len(worn) < 90, len(worn)                                      # "they wouldn't take over forever"


def test_the_page_asks_for_the_looks_on_those_days_and_on_no_other():
    want, table = _expected(), dict(re.findall(r'^  (20\d\d): "([\d\- ]+)",$', APP[APP.index("const LOOK_DAYS = {"):APP.index("function holidayLook()")], re.M))
    assert sorted(table) == ["2026", "2027", "2028", "2029", "2030", "2031"], sorted(table)
    right = "\n".join(f'  {y}: "{_runs(want, y)}",' for y in range(2026, 2032))
    day = FIRST
    while day <= LAST:
        n = day.month * 100 + day.day
        named = any(int(w.split("-")[0]) <= n <= int(w.split("-")[-1]) for w in table[str(day.year)].split())
        assert named == (day.isoformat() in want), f"{day}: {want.get(day.isoformat()) or 'no holiday'}. LOOK_DAYS in web/js/app.js should read:\n{right}"
        day += dt.timedelta(1)
    own = APP[APP.index("function holidayLook()"):APP.index("\n}\n", APP.index("function holidayLook()"))]
    assert "!window.QB_STALE" in own, "an old page must not be sent to reload by a decoration"


def test_the_moons_days_keep_to_the_moon():
    """Every date of the table against the mean new moon (6 January 2000, 18:14; 29.530589 days): a misread row cannot pass."""
    for key, low, high in (("lunar", -1.2, 1.3), ("diwali", -1.3, 1.3), ("eid", .2, 3.0), ("adha", 8.8, 12.0), ("holi", 13.0, 16.6)):
        for y, md in MOON[key].items():
            days = (dt.datetime(y, *md, 12) - dt.datetime(2000, 1, 6, 18, 14)).total_seconds() / 86400
            age = days % 29.530588853
            age = age - 29.530588853 if age > 20 else age
            assert low <= age <= high, (key, y, md, round(age, 2))
    assert (_rosh(2026), _passover(2026), _hanukkah(2026)) == (dt.date(2026, 9, 12), dt.date(2026, 4, 2), dt.date(2026, 12, 5))


def test_no_look_outlasts_its_holiday_and_there_is_no_switch_for_it():
    got = _look("out.long = Q.DAYS.map(([k, , b, a]) => [k, b + a + 1]); out.looks = Object.keys(Q.LOOKS);")
    if got is None:
        return
    assert max(n for _, n in got["long"]) == 12 and dict(got["long"])["xmas"] == 12
    assert sorted(k for k, _ in got["long"]) == sorted(got["looks"]) == sorted(WHEN), "a look with no days, or days with no look"
    account = (ROOT / "web" / "js" / "account.js").read_text(encoding="utf-8")
    assert not re.search(r"holiday look|holidays\.js|qb_look|QBHoliday", account), "the owner: no setting for the themes"


def test_every_look_is_whole_on_every_one_of_its_days():
    got = _look("""
out.bad = []; out.said = {};
for (const [key, , before, after] of Q.DAYS) {
  const L = Q.LOOKS[key], have = (a) => typeof Q.ART[a] === "function";
  for (const f of L.fall) { if (!["paper", "soft"].includes(f.a) && !have(f.a)) out.bad.push(`${key} falls ${f.a}`);
    if (f.l && f.l.length > f.c.length + 1) out.bad.push(`${key} ${f.a}: colours`); }
  for (const [a] of L.hang) if (!have(a)) out.bad.push(`${key} hangs ${a}`);
  if (!have(L.crown[0])) out.bad.push(`${key} wears ${L.crown[0]}`);
  if (L.lie && L.lie !== "snow") for (const [a] of L.lie) if (a !== "paper" && !have(a)) out.bad.push(`${key} lies ${a}`);
  const drawn = [Q.stringTile(L).base, L.lie ? Q.lieTile(L) : ""].map(decodeURIComponent).join();
  if (/undefined|NaN/.test(drawn)) out.bad.push(`${key}: a picture with a hole in it`);
  for (let y = 2027; y <= 2031; y++) for (let i = 0; i < 366; i++) { const d = new Date(y, 0, 1 + i, 9), on = Q.looksOn(d).find((x) => x.key === key);
    if (!on) continue; const s = L.say(on.day, d).join(" · "); if (!s || /undefined|NaN|null/.test(s)) out.bad.push(`${key} ${on.day}: ${s}`); }
}
const say = (y, m, d) => { const x = new Date(y, m - 1, d, 20), k = Q.looksOn(x); return k.map((l) => Q.LOOKS[l.key].say(l.day, x).filter(Boolean).join(" · ")); };
out.said = [say(2026, 12, 30), say(2027, 1, 1), say(2027, 2, 6), say(2027, 2, 12), say(2028, 2, 12), say(2027, 12, 18), say(2027, 12, 25), say(2031, 12, 16)];
out.holy = [say(2027, 4, 22), say(2028, 5, 5)];
out.easter = [say(2027, 3, 26), say(2027, 3, 27), say(2027, 3, 28)]; out.king = decodeURIComponent(Q.stringTile(Q.LOOKS.mlk).base);
out.left = [Q.left(new Date(2026, 11, 31, 23, 59, 52)), Q.left(new Date(2026, 11, 31, 21, 0, 3)), Q.left(new Date(2026, 11, 31, 23, 17, 0))];
const eve = Q.signHTML([{ key: "newyear", day: -1 }], new Date(2026, 11, 31, 23, 59, 52)); out.eve = eve;""")
    if got is None:
        return
    assert not got["bad"], got["bad"][:8]
    assert got["said"] == [["Happy New Year · 2027 is almost here", "Happy Kwanzaa · Day 5 of 7"], ["Happy New Year · Welcome to 2027", "Happy Kwanzaa · Day 7 of 7"],
                           ["Happy Lunar New Year · Year of the Goat"], ["Valentine’s Day is Sunday"], ["Valentine’s Day is Monday"], ["7 days to Christmas"],
                           ["Merry Christmas", "Happy Hanukkah · Tonight is night 2 of 8"], ["9 days to Christmas", "Happy Hanukkah · Tonight is night 8 of 8"]], got["said"]
    # A holy day leads a light one that falls on it.
    assert got["holy"] == [["Happy Passover", "Happy Earth Day"], ["Eid Mubarak · Happy Eid al-Adha", "Happy Cinco de Mayo"]], got["holy"]
    # Good Friday is not a happy day, and no bead of Martin Luther King Jr. Day is brown.
    assert got["easter"] == [["Easter is Sunday"], ["Happy Easter weekend"], ["Happy Easter"]], got["easter"]
    assert "7A4A24" not in got["king"] and got["king"].count("<") > 20
    assert got["left"] == ["0:08", "2:59:57", "43:00"], got["left"]
    # The clock says a new second every second: it is not read out by a screen reader.
    assert 'class="hol-clock" aria-hidden="true">2027 in <b>0:08</b>' in got["eve"], got["eve"][-200:]


def test_a_white_picture_can_be_seen_on_the_light_look():
    """Martin Luther King Jr. Day's doves, Juneteenth's star and the white pennants were white on near-white there."""
    got = _look("""
const seen = (theme) => { global.document.documentElement.getAttribute = () => theme; const n = {};
  for (const [k, L] of Object.entries(Q.LOOKS)) n[k] = [decodeURIComponent(Q.stringTile(L).base), Q.signHTML([{ key: k, day: 0 }], new Date(2027, 5, 1))].map((s) => s.split('stroke="#8592A6"').length - 1);
  return n; };
out.light = seen("light"); out.dark = seen(null);""")
    if got is None:
        return
    assert got["light"]["mlk"] == [2, 1] and got["light"]["juneteenth"] == [1, 1] and got["light"]["july4"][0] == 1, got["light"]
    assert got["light"]["xmas"] == [0, 0] and not any(any(v) for v in got["dark"].values()), got["dark"]


def test_a_firework_can_be_seen_on_the_light_look():
    """Three of New Year's five colours were white, cream and a pale blue: on the light page midnight was close to empty."""
    got = _look("""
const all = (theme) => { global.document.documentElement.getAttribute = () => theme; return Object.fromEntries(Object.entries(Q.LOOKS).filter(([k, L]) => L.show).map(([k, L]) => [k, Q.sparks(L)])); };
out.light = all("light"); out.dark = all(null); out.own = Object.fromEntries(Object.entries(Q.LOOKS).filter(([k, L]) => L.show).map(([k, L]) => [k, L.show])); out.none = Q.sparks(Q.LOOKS.memorial);""")
    if got is None:
        return

    def bright(c):                                                             # WCAG's relative luminance
        r, g, b = (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)))
        return .2126 * r + .7152 * g + .0722 * b

    assert sorted(got["light"]) == ["diwali", "july4", "lunar", "newyear"] and got["dark"] == got["own"] and got["none"] == []
    pale = {k: [c for c in v if bright(c) > .5] for k, v in got["light"].items()}
    assert not any(pale.values()), f"not seen on the light page: {pale}"
    assert "show: lead.show ? sparks(lead) : null" in LOOKS


def test_nothing_of_a_look_can_be_tapped_but_its_sign():
    for cls in ("hol-sky", "hol-string", "hol-lie", "hol-crown", "hol-sign", "hol-tag"):
        rule = re.search(r"^\." + cls + r" \{([^}]*)\}", CSS, re.M | re.S)
        assert rule and "pointer-events: none" in rule.group(1), cls
        layer = re.search(r"z-index: (\d+)", rule.group(1))
        assert layer is None or int(layer.group(1)) < 45, f"{cls} lies over a menu or a sheet"
    assert re.search(r"^\.hol-board \{[^}]*pointer-events: auto", CSS, re.M | re.S)
    still = CSS[CSS.index("@media (prefers-reduced-motion: reduce)"):]
    assert ".hol-board" in still and "holTwinkle" not in still and "animation: none" in still


def _sky(body, conf="{}"):
    """The sky's own code on a stand-in canvas and a clock moved by hand, 16 ms a frame."""
    return _node("""
let clock = 0, queue = [], costs = 0; const drew = [];
global.performance = { now: () => clock };
global.self = { document: {}, requestAnimationFrame: (f) => queue.push(f) };
const ctx = new Proxy({}, { get: (o, k) => (k in o ? o[k] : k === "createRadialGradient" ? () => ({ addColorStop() {} }) : (...a) => { if (k === "fillRect") { drew.push(1); clock += costs; } }), set: (o, k, v) => { o[k] = v; return true; } });
const canvas = { width: 0, height: 0, getContext: () => ctx };
(function (self) {
""" + SKY.replace("})(self);", "})(global.self);") + """
})(global.self);
const conf = Object.assign({ w: 390, h: 844, r: 1.5, light: false, short: false, burst: false, show: ["#FFC93C"], fall: [{ n: 1, s: [5, 9], v: 62, paper: ["#FFC93C", "#ffffff"], pics: null }] }, """ + conf + """);
const tell = self.QBSky(canvas, conf), look = () => tell({ look: 1 }), out = {};
const run = (s, step) => { for (const end = clock + s * 1000; clock < end;) { clock += step || 16; queue.splice(0).forEach((f) => f(clock)); if (!queue.length) { clock = end; break; } } };
""" + body + "\nconsole.log(JSON.stringify(out));")


def test_the_sky_is_a_few_seconds_and_then_nothing():
    """The owner, 30 December 2026: "the constant fireworks and sparkles all on the screen is disracting so we need to
    tone that down". It had gone on for as long as a page was open: 11 pieces and a firework every twenty seconds."""
    got = _sky("run(3); out.first = look(); let most = 0; for (let i = 0; i < 20; i++) { run(.1); most = Math.max(most, look().booms); } out.most = most; run(3); out.later = look(); out.asked = queue.length; drew.length = 0; tell({ away: false }); run(60); out.drawn = drew.length;")
    if got is None:
        return
    assert 8 <= got["first"]["pieces"] <= 16 and got["first"]["quiet"] > .9, got["first"]
    assert 1 <= got["most"] <= 6, "three fireworks, and each may open with a second ring"
    assert got["later"]["ended"] and got["asked"] == 0 and got["drawn"] == 0, "seven seconds in there is nothing on the page"


def test_the_sky_rests_while_somebody_types_and_midnight_is_for_everybody():
    got = _sky("""run(2); tell({ away: true }); run(3); out.away = look(); out.asked = queue.length; drew.length = 0; run(5); out.drawn = drew.length;
tell({ away: false }); run(1); out.back = look(); run(6); out.end = look();""")
    if got is None:
        return
    assert not got["away"]["going"] and not got["away"]["ended"] and got["asked"] == 0 and got["drawn"] == 0, got["away"]
    assert got["back"]["going"] and got["back"]["quiet"] > .9 and got["end"]["ended"], got
    late = _sky("tell({ away: true }); run(1.5); out.midnight = look(); run(5); out.still = look(); run(6); out.after = look();", "{ midnight: true }")
    assert late["midnight"]["going"] and late["midnight"]["pieces"] > 20 and late["midnight"]["quiet"] > .9, late["midnight"]
    assert late["still"]["going"] and late["after"]["ended"], "ten seconds of it, once a year"


def test_a_phone_it_is_too_much_for_gets_a_third_and_then_none():
    got = _sky("run(2.8, 70); out.third = look(); run(1.4, 70); out.none = look(); out.asked = queue.length;")
    if got is None:
        return
    assert got["third"]["cut"] == .34 and not got["third"]["ended"], got["third"]
    assert got["none"]["ended"] and got["asked"] == 0 and got["none"]["t"] < 4.5, got["none"]
    fine = _sky("run(4.5, 16); out.fine = look();")
    assert fine["fine"]["cut"] == 1 and not fine["fine"]["ended"]


def test_a_browser_that_cannot_hand_its_canvas_over_gets_half_of_it():
    got = _sky("run(3); out.first = look(); run(5); out.end = look(); out.asked = queue.length;", "{ short: true }")
    if got is None:
        return
    assert 4 <= got["first"]["pieces"] <= 8 and got["end"]["ended"] and got["asked"] == 0, got
    assert "transferControlToOffscreen" in LOOKS and "short: !over" in LOOKS


# --------------------------------------------------------------- in a browser
def _clock(when):
    """The page at that moment. __go(moment) moves its clock, __hide(true) puts its tab behind another."""
    return """(() => { const D = Date; let off = new D('%s').getTime() - D.now(), hid = false;
  class ND extends D { constructor(...a) { if (a.length) super(...a); else super(D.now() + off); } static now() { return D.now() + off; } }
  window.Date = ND; window.__go = (to) => { off = new D(to).getTime() - D.now(); };
  Object.defineProperty(document, "hidden", { get: () => hid, configurable: true });
  window.__hide = (h) => { hid = h; document.dispatchEvent(new Event("visibilitychange")); }; })()""" % when


def _until(page, js, ms=15000):
    for _ in range(ms // 100):
        if page.evaluate(js):
            return
        page.wait_for_timeout(100)
    raise AssertionError(f"never came true: {js}")


SIGN = "(document.querySelector('.hol-sign') || {}).innerText || ''"


def _in_browser(fn):
    """fn(visit): visit(moment) is the site on a phone at that moment, on the Most Likely page."""
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    from playwright.sync_api import sync_playwright
    import rendercheck
    srv, port = rendercheck._serve()
    home, errors = f"http://127.0.0.1:{port}/", []
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch()

            def visit(when, first=False, wall=False, held=None, sheet=None, extra="", at="?sport=nba#likely", **more):
                shape = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "timezone_id": "America/New_York"}
                cx = b.new_context(service_workers="block", **{**shape, **more})
                cx.add_init_script(_clock(when) + ";" + extra)
                if not first:
                    cx.add_init_script("try{localStorage.setItem('qb-seen-intro','1');localStorage.setItem('qb_intro_v1','1');localStorage.setItem('qb.tour','done')}catch(e){}")
                page = cx.new_page()
                page.asked = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("request", lambda r: page.asked.append(r.url) if "holiday" in r.url else None)
                page.route(lambda u: not u.startswith(home), lambda r: r.abort())
                page.route("**/data/**", lambda r: r.fulfill(status=404, body="{}"))
                bill = json.dumps({"paywall": wall, "account_wall": wall, "entitled": not wall})
                page.route("**/api/**", lambda r: r.fulfill(status=404, body="{}") if "billing/status" not in r.request.url
                           else held.append(r) if held is not None else r.fulfill(status=200, content_type="application/json", body=bill))
                if sheet is not None:                                          # the look's sheet: held back by the test
                    page.route("**/css/holidays.css", lambda r: sheet.append(r))
                page.goto(home + at)
                return page

            fn(visit)
            b.close()
        assert not errors, errors
    finally:
        srv.shutdown()


def test_in_a_browser_the_year_turns_and_an_ordinary_day_asks_for_nothing():
    def night(visit):
        # Eight seconds before midnight, 31 December, on the Most Likely page.
        page = visit("2026-12-31T23:59:50")
        _until(page, "!!document.querySelector('.hol-clock b')")
        assert re.fullmatch(r"0:0\d", page.evaluate("document.querySelector('.hol-clock b').textContent"))
        assert "Happy New Year’s Eve" in page.evaluate("document.querySelector('.hol-sign').innerText")
        page.wait_for_timeout(1000)                                            # the sign has swung past
        under = page.evaluate("[20, 200, 370].map((x) => { const e = document.elementFromPoint(x, 66); return e ? e.className + '' : ''; }).join()")
        assert "hol-" not in under, f"the string takes the taps of what lies under it: {under}"
        _until(page, "/Welcome to 2027/.test((document.querySelector('.hol-sign') || {}).innerText || '')")
        page.wait_for_timeout(1500)
        sky = page.evaluate("QBHoliday.worn().sky.look()")
        assert sky["going"] and sky["pieces"] > 20 and page.evaluate("QBHoliday.worn().looks[0].day") == 0, sky
        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        assert page.evaluate("document.querySelectorAll('.hol-string, .hol-crown, .hol-lie, canvas.hol-sky').length") == 4
        page.locator(".hol-board").tap()
        _until(page, "!document.querySelector('.hol-sign')", 3000)
        # It goes with the page, fading (the owner, 30 December 2026: "this light thing should move with the page and then fade away").
        page.evaluate("document.body.style.minHeight = '4000px'")
        at = "(() => { const n = document.querySelector('.hol-string'); return [Math.round(n.getBoundingClientRect().top), Number(n.style.opacity)]; })()"
        top = page.evaluate(at)
        page.evaluate("window.scrollTo(0, 24)")
        _until(page, "document.querySelector('.hol-string').style.opacity === '0.5'", 3000)
        assert top[1] == 1 and page.evaluate(at) == [top[0] - 24, .5], (top, page.evaluate(at))
        page.evaluate("window.scrollTo(0, 600)")
        _until(page, "document.querySelector('.hol-string').classList.contains('up')", 3000)
        page.context.close()
        # A phone set to less movement: the string, the hat and the sign, and nothing falls.
        page = visit("2027-12-20T12:00:00", reduced_motion="reduce")
        _until(page, SIGN)
        assert page.evaluate("document.querySelectorAll('canvas.hol-sky').length") == 0
        assert page.evaluate("document.querySelectorAll('.hol-string, .hol-crown, .hol-lie').length") == 3
        assert "5 days to Christmas" in page.evaluate("document.querySelector('.hol-sign').innerText")
        page.context.close()
        # An ordinary Wednesday: not one byte of it.
        page = visit("2027-01-20T12:00:00")
        page.wait_for_timeout(3500)
        assert page.asked == [] and page.evaluate("document.querySelectorAll('[class^=hol-]').length") == 0, page.asked

    _in_browser(night)


def test_it_falls_once_a_day_and_then_the_page_is_still():
    """Whoever comes back the same day, or goes on reading, has the lights, the hat and the sign's day, and nothing moving."""
    def day(visit):
        page = visit("2026-12-30T12:00:00")
        _until(page, "!!document.querySelector('canvas.hol-sky')", 6000)
        assert page.evaluate("document.querySelector('.hol-string').classList.contains('tw')")
        _until(page, "!document.querySelector('canvas.hol-sky')", 11000)
        assert not page.evaluate("document.querySelector('.hol-string').classList.contains('tw')"), "the lights go on blinking"
        page.reload()
        _until(page, "!!document.querySelector('.hol-string')")
        page.wait_for_timeout(2500)
        assert page.evaluate("document.querySelectorAll('canvas.hol-sky, .hol-sign, .hol-string.tw').length") == 0, "it falls again at every visit"
        assert page.evaluate("document.querySelectorAll('.hol-string, .hol-crown, .hol-lie').length") == 3
        page.context.close()
        # The last evening's sign comes at every visit, for its count; what falls does not.
        page = visit("2026-12-31T20:00:00")
        _until(page, "!!document.querySelector('canvas.hol-sky')", 6000)
        page.evaluate("sessionStorage.clear()")
        page.reload()
        _until(page, SIGN)
        page.wait_for_timeout(600)
        assert page.evaluate("document.querySelectorAll('canvas.hol-sky').length") == 0

    _in_browser(day)


def test_the_last_minute_of_the_year_is_counted_to_its_end_for_whoever_comes_in_it():
    """Opened at 23:59:20, the day's own sign (nine seconds) took the count's place, and nothing counted the last half
    minute of the year; back at 23:59:30 in a tab that had been behind another at 23:59, there was no count at all."""
    def night(visit):
        page = visit("2026-12-31T23:59:20")
        _until(page, "!!document.querySelector('.hol-clock b')")
        page.wait_for_timeout(1500)
        page.evaluate("__go('2026-12-31T23:59:40')")
        page.wait_for_timeout(9000)                                            # past the nine seconds of the day's own sign
        assert re.search(r"2027 in\s+0:1\d", page.evaluate(SIGN)), page.evaluate(SIGN)
        page.context.close()
        page = visit("2026-12-31T23:50:00")
        _until(page, SIGN)
        page.evaluate("document.querySelector('.hol-board').click(); __hide(true); __go('2026-12-31T23:59:10')")
        page.wait_for_timeout(1300)
        page.evaluate("__go('2026-12-31T23:59:30'); __hide(false)")
        _until(page, "/2027 in\\s+0:2\\d/.test(" + SIGN + ")", 3000)

    _in_browser(night)


def test_the_sign_waits_until_somebody_can_read_it():
    """It came down once, whoever could see it: behind the first visit's tour, over the sign-up page while the server
    had not answered yet and at midnight, in a tab opened behind another; and a year that turned in one had spent its
    greeting and its fireworks before the reader came back."""
    def day(visit):
        page = visit("2026-12-31T23:50:00")
        _until(page, SIGN)
        page.evaluate("document.querySelector('.hol-board').click(); __hide(true); __go('2027-01-01T00:00:01')")
        page.wait_for_timeout(2500)
        assert not page.evaluate(SIGN), "the new year's sign came down in a tab nobody looks at"
        page.evaluate("__go('2027-01-01T00:20:00'); __hide(false)")
        _until(page, "/Welcome to 2027/.test(" + SIGN + ")", 3000)
        page.context.close()
        page = visit("2026-12-30T12:00:00", extra="__hide(true)")
        _until(page, "!!window.QBHoliday")
        page.wait_for_timeout(1500)
        assert page.evaluate("document.querySelectorAll('[class^=hol-]').length") == 0, "dressed in a tab nobody has looked at"
        page.evaluate("__hide(false)")
        _until(page, "/2027 is almost here/.test(" + SIGN + ")", 3000)
        page.context.close()
        # A computer's first visit: the tour first, then the sign.
        page = visit("2026-12-30T12:00:00", first=True, at="?sport=nba", viewport={"width": 1440, "height": 900}, is_mobile=False, has_touch=False)
        _until(page, "!!document.getElementById('tour-overlay') && !!document.querySelector('.hol-string')")
        page.wait_for_timeout(1500)
        assert not page.evaluate(SIGN), "the sign came down behind the tour"
        page.locator(".tour-never").click()
        _until(page, "/2027 is almost here/.test(" + SIGN + ")", 3000)
        page.context.close()
        # The sign-up page, before the server has answered (boot.js's guess), after, and at midnight.
        held = []
        page = visit("2026-12-31T23:59:53", first=True, wall=True, held=held, at="?sport=nba")
        _until(page, "!!document.querySelector('.hol-string')")
        page.wait_for_timeout(1500)
        assert held and page.evaluate("document.documentElement.classList.contains('on-wall')")
        assert not page.evaluate(SIGN), "the sign lies over the sign-up page"
        for r in held:
            r.fulfill(status=200, content_type="application/json", body='{"paywall": true, "account_wall": true, "entitled": false}')
        _until(page, "document.body.classList.contains('on-wall') && QBHoliday.worn().looks[0].day === 0")
        page.wait_for_timeout(1200)
        assert not page.evaluate(SIGN) and page.evaluate("QBHoliday.worn().sky") is None, "midnight on the sign-up page: it waits for whoever goes in"

    _in_browser(day)


def test_a_browser_that_refuses_storage_or_a_worker_still_has_the_rest_of_the_look():
    """With its cookies blocked a browser throws where storage is read, and one may throw where a worker is made: the
    count of the year's last minute never came, the string never folded, and nothing was ever taken off again."""
    def day(visit):
        refused = "{ get() { throw new DOMException('refused', 'SecurityError'); }, configurable: true }"
        page = visit("2026-12-31T23:59:20", extra=f"for (const k of ['localStorage', 'sessionStorage']) Object.defineProperty(window, k, {refused});")
        _until(page, "/2027 in/.test(" + SIGN + ")", 6000)
        page.context.close()
        for how in ("window.Worker = class { constructor() { throw new DOMException('refused', 'SecurityError'); } };",
                    "HTMLCanvasElement.prototype.getContext = () => null;"):
            page = visit("2026-12-31T12:00:00", extra=how + " const SI = setInterval; window.setInterval = (f, ms) => SI(f, ms === 60000 ? 500 : ms);")
            _until(page, "/2027 in/.test(" + SIGN + ")", 6000)
            assert page.evaluate("document.querySelectorAll('.hol-string').length") == 1, how
            page.evaluate("__go('2027-01-02T09:00:00')")
            _until(page, "!document.querySelector('[class^=hol-]')", 4000)
            page.context.close()

    _in_browser(day)


def test_nothing_is_hung_before_the_looks_sheet_is_in_and_nothing_at_all_without_it():
    """The script and its sheet come side by side. Before the sheet (or without it) the canvas stood at the foot of the
    page as a box of its own, 844 pixels tall, and the hat pushed the brand along the top bar."""
    def day(visit):
        sheet = []
        page = visit("2026-12-30T12:00:00", sheet=sheet)
        _until(page, "!!window.QBHoliday")
        page.wait_for_timeout(700)
        assert sheet and page.evaluate("document.querySelectorAll('[class^=hol-], canvas.hol-sky').length") == 0, "hung without its sheet"
        sheet.pop().fulfill(status=200, content_type="text/css", body=CSS)
        _until(page, "getComputedStyle(document.querySelector('canvas.hol-sky') || document.body).position === 'fixed'", 4000)
        page.context.close()
        page = visit("2026-12-30T12:00:00", sheet=sheet)
        _until(page, "!!window.QBHoliday")
        sheet.pop().fulfill(status=404, body="gone")
        page.wait_for_timeout(1500)
        assert page.evaluate("document.querySelectorAll('[class^=hol-], canvas.hol-sky').length") == 0

    _in_browser(day)


def test_the_last_hours_clock_lies_over_nothing_that_is_read_or_tapped():
    """It hung 18 pixels under the bar from 23:00 to 23:59: over the last of the Picks page's four buttons once the row was
    pinned, and over two leagues' marks. And a page that turned into the sign-up kept it."""
    def night(visit):
        page = visit("2026-12-31T23:10:00")
        _until(page, "!!document.querySelector('.hol-tag') && !!document.querySelector('.view.active .picks-switch a, .view.active .picks-switch button')")
        _until(page, SIGN)
        page.evaluate("document.querySelector('.hol-board').click(); for (let e = document.querySelector('.view.active .picks-switch'); (e = e.parentElement) && e !== document.body;) e.style.minHeight = '3000px'")
        page.evaluate("window.scrollTo(0, document.querySelector('.view.active .picks-switch').getBoundingClientRect().top - 40)")
        page.wait_for_timeout(900)
        covered = """(() => { const t = document.querySelector('.hol-tag').getBoundingClientRect(), out = new Set();
          for (let y = t.top + 1; y < t.bottom; y += 3) for (let x = t.left + 1; x < t.right; x += 4) {     // what a tap there would meet: words or a picture
            const e = document.elementFromPoint(x, y); if (!e || e.closest('.topbar')) continue; if (e.closest('svg, img')) out.add(e.closest('svg, img').outerHTML.slice(0, 60));
            for (const n of e.childNodes) if (n.nodeType === 3 && n.data.trim()) { const r = document.createRange(); r.selectNodeContents(n);
              for (const q of r.getClientRects()) if (q.left <= x && q.right >= x && q.top <= y && q.bottom >= y) out.add(n.data.trim()); } }
          return [...out]; })()"""
        assert 60 < page.evaluate("document.querySelector('.view.active .picks-switch').getBoundingClientRect().top") < 66, "the row is not pinned: nothing is tested"
        assert page.evaluate(covered) == [], page.evaluate(covered)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(700)
        assert page.evaluate(covered) == [], page.evaluate(covered)
        page.evaluate("document.body.classList.add('on-wall')")
        _until(page, "!document.querySelector('.hol-tag').getClientRects().length", 2500)

    _in_browser(night)


def test_the_year_is_counted_on_the_second():
    """The count had a beat of its own, begun when the page was opened: midnight rang up to a second late, and a beat that
    fell on the second's edge showed one number twice and left the next out."""
    def night(visit):
        page = visit("2026-12-31T23:50:00")
        _until(page, "/2027 in/.test((document.querySelector('.hol-tag') || {}).textContent || '')")
        page.wait_for_timeout(11000)                                           # as a page that has been open for a while
        page.evaluate("__go('2026-12-31T23:55:00')")
        assert page.evaluate("QBHoliday.worn().sky") is None, "something still falls eleven seconds in"
        # From the beat the page has, to the worst place on the second: .95 past it.
        page.evaluate("""() => { window.said = []; const see = (e, f) => { const o = new MutationObserver(() => f(o)); o.observe(e, { childList: true, subtree: true, characterData: true }); };
          see(document.querySelector(".hol-tag"), (o) => { o.disconnect(); __go("2026-12-31T23:59:52.950"); see(document.body, () => { const c = document.querySelector(".hol-sign .hol-clock b"), t = c && c.textContent; if (t && said[said.length - 1] !== t) said.push(t); }); });
          window.rung = new Promise((ok) => { const t = setInterval(() => { if (QBHoliday.worn().looks[0].day === 0) { clearInterval(t); ok(new Date() - new Date(2027, 0, 1)); } }, 5); }); }""")
        late = page.evaluate("rung")
        assert 0 <= late < 400, f"midnight rang {late} ms late"
        assert page.evaluate("said.slice(-5).join()") == "0:05,0:04,0:03,0:02,0:01", page.evaluate("said.join()")

    _in_browser(night)



def test_the_sign_is_told_to_a_screen_reader_escape_sends_it_off_and_high_contrast_can_read_it():
    """The status was born with its words, which most screen readers pass over; no key sent it off; and in a system's high
    contrast colours, which take every gradient away, its words lay bare on the page's own under falling confetti."""
    watch = ("window.__told = []; new MutationObserver(() => { const n = document.querySelector('.hol-sign'); if (!n) return;"
             " const s = (n.getAttribute('role') || '') + ':' + (n.innerText ? 'words' : ''); if (__told[__told.length - 1] !== s) __told.push(s); })"
             ".observe(document, { childList: true, subtree: true })")

    def day(visit):
        page = visit("2026-12-30T12:00:00", extra=watch)
        _until(page, SIGN)
        assert page.evaluate("__told") == ["status:", "status:words"], page.evaluate("__told")
        assert page.evaluate("document.querySelectorAll('.hol-sign, [aria-hidden=true].hol-string, [aria-hidden=true].hol-lie, [aria-hidden=true].hol-crown').length") == 4
        page.keyboard.press("Escape")
        _until(page, "!document.querySelector('.hol-sign')", 1500)
        page.context.close()
        page = visit("2026-12-30T12:00:00", forced_colors="active")
        _until(page, SIGN)
        bare = page.evaluate("getComputedStyle(document.querySelector('.hol-board')).backgroundColor")
        assert "rgba" not in bare, f"the sign has no ground of its own: {bare}"
        assert page.evaluate("document.querySelectorAll('canvas.hol-sky').length") == 0

    _in_browser(day)

if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("  ok ", name)
    print(f"\n{n} tests passed.")
