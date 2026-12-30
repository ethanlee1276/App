"""The Fantasy page opens on the week: the best lineup on a field, who may not play, then every player (29 December 2026).

The owner, 28 December: "The site can use better graphics". Measured on a 390 px phone with the live week of 28 December:
a first visit put the week's first number 1,920 px down, under an open how-to (872 px), three lines of small print and a
search box. What this holds (js/fantasyweek.js bestNine, fieldHTML, doubtHTML, lineupField; js/fantasy.js ff101HTML;
css/fantasy.css):

  - the week's best nine are our top projections in a standard lineup, the flex last, from games that have not kicked off;
    their points are added up, and a seat nobody can fill stays drawn;
  - the receivers stand at the ends of the line, the quarterback behind it, the kicker and the defense in the corners;
  - a reader's own lineup stands on the same field, every slot of the league, with the league desk's own total;
  - the listed players worth the most are named with their chance to play and the kickoff, never one ruled out or begun;
  - the field comes first in the room, the list keeps its title, and the rows of a list touch (the card's 14 px stood
    between them on top of their own room);
  - in a browser: every name whole and nothing wider than the screen on a small phone, a phone and a computer, a tap on a
    player opens the player's page, and the players walk on once, never for a reader who asked for less movement.

    python3 tests/test_fantasy_opens_on_the_week.py
    QB_BROWSER_TESTS=1 python3 tests/test_fantasy_opens_on_the_week.py
"""
import functools
import http.server
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
WEEK = (WEB / "js" / "fantasyweek.js").read_text(encoding="utf-8")
APP = "".join((WEB / "js" / f).read_text(encoding="utf-8") for f in ("app.js", "fantasy.js"))
CSS = (WEB / "css" / "fantasy.css").read_text(encoding="utf-8")
#: Thursday noon, Eastern: one game on Thursday night, one on Sunday, one played on Wednesday.
NOW = "2026-12-24T17:00:00Z"


def _man(name, pos, pts, team="AAA", opp="BBB", date="2026-12-27", kick="13:00", **kw):
    r = {"player": name, "position": pos, "team": team, "opponent": opp, "expected": pts, "ppr": pts, "play": 1.0,
         "status": "", "headshot": "", "range": [1, 30], "game": {"date": date, "kickoff": kick, "home": team, "away": opp}}
    r.update(kw)
    return r


def _week():
    gone = {"date": "2026-12-23", "kick": "20:15"}
    return {"week": 16, "season": 2026, "built_at": "2026-12-24T16:00:00Z", "byes": [],
            "teams": {"AAA": {"date": "2026-12-27", "kickoff": "13:00"}, "BBB": {"date": "2026-12-27", "kickoff": "13:00"}},
            "players": [
                _man("Second Quarter", "QB", 21.0), _man("Gone Passer", "QB", 40.0, **gone), _man("Ann Quarter", "QB", 21.5),
                _man("Run One", "RB", 20.0), _man("Run Two", "RB", 18.0), _man("Run Three", "RB", 17.0),
                _man("Wide One", "WR", 19.0), _man("Wide Two", "WR", 16.0), _man("Wide Three", "WR", 15.0),
                _man("Tight One", "TE", 14.0), _man("Tight Two", "TE", 13.0),
                _man("Kick One", "K", 9.0), _man("Alphas", "DEF", 8.0, team="AAA"),
                _man("Maybe Star", "WR", 11.9, ppr=17.0, play=0.7, status="QUESTIONABLE", practice="Limited", injury="Ribs"),
                _man("Next Man", "QB", 4.2, ppr=14.0, play=0.3, status="Backup to Maybe Star"),
                _man("Maybe Small", "RB", 3.5, ppr=5.0, play=0.7, status="QUESTIONABLE", practice="Full", injury="Knee"),
                _man("Maybe Gone", "RB", 11.0, ppr=16.0, play=0.7, status="QUESTIONABLE", **gone),
                _man("Out Star", "RB", 0.0, ppr=22.0, play=0.0, status="OUT", practice="DNP", injury="Knee"),
            ]}


def _node(expr, week=None, now=NOW):
    """js/fantasyweek.js whole, as the page runs it, at a set time."""
    js = f"""
    const RealDate = Date, AT = RealDate.parse({json.dumps(now)});
    globalThis.Date = class extends RealDate {{ constructor(...a) {{ super(...(a.length ? a : [AT])); }} static now() {{ return AT; }} }};
    const window = globalThis;
    const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");
    const escapeHtml = esc, escapeAttr = esc;
    const NAMES = {{ AAA: "Alphas", BBB: "Betas" }};
    const nflName = (t) => NAMES[t] || String(t || ""), nflMap = () => ({{}});
    const playerAvatar = (n) => `<i class="face" data-n="${{esc(n)}}"></i>`, teamMark = (t) => `<i class="club" data-t="${{t}}"></i>`;
    const icon = (n) => `<i class="ic-${{n}}"></i>`, panelEmpty = (s) => `<p>${{s}}</p>`;
    const ffNorm = (s) => String(s || "").toLowerCase(), slateDay = () => "2026-12-24";
    const tzTime = (t) => new RealDate(t).toISOString().slice(0, 16);
    const localStorage = {{ getItem: () => null, setItem: () => {{}} }};
    let _ffWeek = {json.dumps(week or _week())};
    {WEEK}
    console.log(JSON.stringify({expr}));"""
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def _field(html):
    """The field's rows as [[(seat, name, points)]], its title and its total."""
    if 'class="fff-field"' not in html:
        return None
    card = html[html.index('class="card fff'):]
    rows = []
    for row in card[card.index('class="fff-field"'):].split('<div class="fff-r')[1:]:
        men = []
        for m in row.split('<div class="fff-m')[1:]:
            seat = re.search(r'class="ffpos[^"]*">([^<]+)<', m).group(1)
            name = re.search(r'class="fff-n">([^<]+)<', m).group(1)
            pts = re.search(r'class="fff-p">([^<]+)<', m)
            men.append((seat, name, float(pts.group(1)) if pts else None))
        rows.append(men)
    return {"rows": rows, "title": re.search(r"<b>([^<]+)</b>", card).group(1),
            "total": float(re.search(r'class="fff-sum"><b>([^<]+)<', card).group(1))}


def test_show_all_answers_the_tap_with_forty_and_the_rest_follow():
    """29 December 2026: the week's 421 players at once were 52,000 elements, and the tap showed nothing for 1.7 s on a
    slow phone. The same men, in the same order, on the same scale; a filter tapped meanwhile stops the old list."""
    w = _week()
    w["players"] = [_man(f"Man {i:03d}", "QB" if i % 4 else "WR", 30 - i / 10) for i in range(150)]
    got = _node("""(() => {
      const TASKS = [], realTimeout = setTimeout; globalThis.setTimeout = (f) => { TASKS.push(f); return 0; };
      let click = null; const list = { isConnected: true, html: "", insertAdjacentHTML(_, h) { this.html += h; } };
      const host = { dataset: {}, innerHTML: "", addEventListener: (k, f) => { if (k === "click") click = f; }, querySelector: () => list };
      QBWeek.bind({ querySelector: () => host });
      const tap = (sel, data) => click({ target: { closest: (s) => s === sel ? { dataset: data || {} } : null } });
      const men = (h) => [...h.matchAll(/data-dossier="(Man \\d+)"[^>]*tabindex="0">\\s*<span class="ffr-face"/g)].map((m) => m[1]);
      const button = (QBWeek.room(_ffWeek).match(/Show all [^<]*/) || [""])[0];
      tap("[data-ffwmore]"); const first = men(host.innerHTML);
      let tasks = 0; while (TASKS.length) { TASKS.shift()(); tasks++; }
      const all = first.concat(men(list.html)), bars = new Set((host.innerHTML + list.html).match(/0–\\d+/g));
      list.html = ""; tap("[data-ffwmore]"); TASKS.shift()(); const one = men(list.html).length;
      list.isConnected = false; while (TASKS.length) TASKS.shift()();
      return { button, first: first.length, tasks, all, one, stopped: men(list.html).length };
    })()""".replace("\\\\", "\\"), week=w)
    assert got["button"] == "Show all 150 players ▾", got["button"]
    assert got["first"] == 40 and got["tasks"] == 4, (got["first"], got["tasks"])
    assert got["all"] == [f"Man {i:03d}" for i in range(150)], len(got["all"])
    assert got["one"] == got["stopped"] == 40, "a list that is gone is not added to"


def test_the_best_nine_are_our_top_projections_still_to_play():
    f = _field(_node("QBWeek.room(_ffWeek)"))
    line, behind, back = f["rows"]
    assert line == [("WR", "W. One", 19.0), ("TE", "T. One", 14.0), ("FLEX", "R. Three", 17.0), ("WR", "W. Two", 16.0)], line
    assert behind == [("QB", "A. Quarter", 21.5)], ("the passer whose game was yesterday, or the second one", behind)
    assert back == [("K", "K. One", 9.0), ("RB", "R. One", 20.0), ("RB", "R. Two", 18.0), ("D/ST", "Alphas", 8.0)], back
    assert f["total"] == 142.5, f["total"]
    assert f["title"] == "The best lineup still to play", ("a game has been played, so it is not the whole week's", f["title"])
    whole = _week()
    whole["players"] = [r for r in whole["players"] if r["game"]["date"] != "2026-12-23"]
    assert _field(_node("QBWeek.room(_ffWeek)", whole))["title"] == "The best lineup this week"


def test_a_seat_nobody_fills_stays_and_too_few_players_draw_no_field():
    w = _week()
    w["players"] = [r for r in w["players"] if r["position"] not in ("K", "DEF")]
    back = _field(_node("QBWeek.room(_ffWeek)", w))["rows"][2]
    assert back == [("K", "Nobody", None), ("RB", "R. One", 20.0), ("RB", "R. Two", 18.0), ("D/ST", "Nobody", None)], back
    assert _field(_node("QBWeek.room(_ffWeek)", now="2026-12-27T19:00:00Z")) is None, "every game has kicked off"
    w["players"] = w["players"][:5]
    assert _field(_node("QBWeek.room(_ffWeek)", w)) is None, "four players are not a lineup"


def test_the_readers_own_lineup_stands_on_the_same_field():
    seats = [("QB", "Ann Quarter", "QB"), ("RB", "Run One", "RB"), ("RB", "Run Two", "RB"), ("WR", "Wide One", "WR"),
             ("WR", "Wide Two", "WR"), ("WR", "Wide Three", "WR"), ("TE", "Tight One", "TE"), ("FLEX", "Run Three", "RB"),
             ("SUPER_FLEX", "Second Quarter", "QB"), ("K", None, None), ("DEF", "Alphas", "DEF"), ("LB", "Def Man", "LB")]
    starters = [{"slot": s, "player": n, "position": p, "points": 10.25, "basis": "week",
                 "week": {"team": "AAA", "opponent": "BBB", "home": True}} for s, n, p in seats]
    f = _field(_node(f"QBWeek.field({json.dumps(starters)}, 131.4)"))
    assert [[m[0] for m in r] for r in f["rows"]] == [["WR", "WR", "TE", "FLEX", "WR"], ["QB", "SFLEX"],
                                                      ["K", "RB", "RB", "D/ST"], ["LB"]], f["rows"]
    assert f["rows"][2][0] == ("K", "Nobody", None) and f["rows"][3][0][1] == "D. Man"
    assert f["total"] == 131.4, "the desk's own total, not a second sum"
    assert _node("QBWeek.field([], 0)") == ""
    desk = APP[APP.index("function ffLineupHTML("):]
    assert "${W?.field?.(starters, L.total) || \"\"}" in desk[:desk.index("\n}\n")], "the desk's lineup opens on it"


def test_who_may_not_play_is_said_with_the_chance_and_the_kickoff():
    html = _node("QBWeek.room(_ffWeek)")
    card = html[html.index('class="card ffw-doubt"'):html.index('class="section-title"')]
    assert re.findall(r'data-dossier="([^"]+)"', card) == ["Maybe Star"], card
    assert "Ribs · limited in practice · 2026-12-27T18:00" in card and "<b>70%</b>" in card
    well = _week()
    well["players"] = [r for r in well["players"] if not r["status"]]
    assert "ffw-doubt" not in _node("QBWeek.room(_ffWeek)", well), "nobody listed, nothing drawn"


def test_the_field_comes_first_and_the_list_keeps_its_title():
    html = _node("QBWeek.room(_ffWeek)")
    at = [html.index(s) for s in ('class="card fff', 'id="ffc"', 'class="card ffw-doubt"', 'class="section-title"',
                                  "Projections built", 'data-ffwpos="ALL"', 'class="card ffw-list ffr-list"')]
    assert at == sorted(at), at


def test_the_rows_of_a_list_touch():
    rule = re.search(r"^\.ffr-list \{([^}]*)\}", CSS, re.M).group(1)
    assert re.search(r"\bgap: 0;", rule), rule
    card = re.search(r"^\.card \{(.*?)\}", (WEB / "css" / "styles.css").read_text(encoding="utf-8"), re.M | re.S).group(1)
    assert "gap: 14px" in card, "the card this undoes; if it is gone, so may this be"


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def test_in_a_browser_the_names_are_whole_and_the_players_walk_on_once():
    if not os.environ.get("QB_BROWSER_TESTS"):
        return print("  SKIP needs QB_BROWSER_TESTS=1")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return print("  SKIP playwright not installed")
    long = _week()
    for r, n in zip([r for r in long["players"] if r["position"] in ("WR", "RB")],
                    ("Christian McCaffrey", "Rhamondre Stevenson", "Kenneth Walker III", "Jaxon Smith-Njigba", "KC Concepcion")):
        r["player"] = n
    starters = [{"slot": s, "player": n, "position": p, "points": 10.25, "basis": "week", "week": {"team": "WAS", "opponent": "TB"}}
                for s, n, p in (("QB", "Patrick Mahomes", "QB"), ("RB", "Christian McCaffrey", "RB"), ("RB", "Kenneth Walker III", "RB"),
                                ("RB", "Rhamondre Stevenson", "RB"), ("WR", "Jaxon Smith-Njigba", "WR"), ("WR", "KC Concepcion", "WR"),
                                ("WR", "Malik Nabers", "WR"), ("TE", "Pat Freiermuth", "TE"), ("FLEX", "Zach Charbonnet", "RB"),
                                ("K", "Andres Borregales", "K"), ("DEF", "Washington Commanders", "DEF"))]
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(WEB)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    exe = "/opt/pw-browsers/chromium"
    read = """async () => {
      const out = {}, view = document.getElementById('view-fantasy');
      const broken = (host) => [...host.querySelectorAll('.fff-n')].filter((n) => {
        // a word cut in two: some word of the name lies on more than one line
        const t = n.firstChild, words = [...n.textContent.matchAll(/[^\\s-]+/g)];
        return words.some((m) => { const r = document.createRange(); r.setStart(t, m.index); r.setEnd(t, m.index + m[0].length);
          return new Set([...r.getClientRects()].map((b) => Math.round(b.top))).size > 1; }); }).map((n) => n.textContent);
      // two names over each other, letter against letter (a name's box is wider than its letters once it wraps)
      const letters = (n) => { const r = document.createRange(); r.selectNodeContents(n); return [...r.getClientRects()]; };
      const touch = (host) => [...host.querySelectorAll('.fff-r')].flatMap((row) => { const ns = [...row.querySelectorAll('.fff-n')];
        return ns.flatMap((a, i) => ns.slice(i + 1).filter((b) => letters(a).some((x) => letters(b).some((y) =>
          x.left < y.right && y.left < x.right && x.top < y.bottom - 1 && y.top < x.bottom - 1)))
          .map((b) => a.textContent + ' / ' + b.textContent)); });
      const over = (host) => [...host.querySelectorAll('.fff-m')].filter((m) => { const b = m.getBoundingClientRect();
        return b.left < -0.5 || b.right > innerWidth + 0.5; }).length;
      for (const [k, html] of [['week', QBWeek.room(WEEK)], ['own', QBWeek.field(OWN, 99)]]) {
        view.innerHTML = `<div id="ff-week">${html}</div>`;
        await new Promise((d) => setTimeout(d, 60));
        await document.fonts.ready;                                          // measured in the page's own type, not the stand-in's
        const f = view.querySelector('.fff');
        out[k] = { broken: broken(view), touch: touch(view), over: over(view), wide: document.documentElement.scrollWidth - innerWidth,
                   walks: getComputedStyle(f.querySelector('.fff-m')).animationName, rows: view.querySelectorAll('.fff-r').length };
      }
      view.innerHTML = `<div id="ff-week">${QBWeek.room(WEEK)}</div>`;
      view.querySelector('.fff-m[data-dossier]').click();
      await new Promise((d) => setTimeout(d, 400));
      const card = document.querySelector('#ffd-overlay.open .ffd-card');
      out.opened = card ? card.getAttribute('aria-label') : null;
      return out; }"""
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"], **({"executable_path": exe} if os.path.exists(exe) else {}))
            for w, h, calm in ((320, 640, False), (360, 740, False), (390, 844, False), (1280, 900, False), (390, 844, True)):
                c = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce" if calm else "no-preference",
                                  service_workers="block", is_mobile=w < 700, has_touch=w < 700)
                page = c.new_page()
                page.clock.set_fixed_time(NOW)
                page.route("**/api/**", lambda r: r.fulfill(status=404, body="{}"))
                # no wall: the sign-up page's own padding would narrow the field by 32 px
                page.route("**/api/billing/status*", lambda r: r.fulfill(
                    status=200, content_type="application/json", body='{"paywall": false, "account_wall": false, "entitled": true}'))
                page.goto(f"http://127.0.0.1:{srv.server_port}/index.html#fantasy")
                for _ in range(100):
                    if page.evaluate("typeof QBWeek !== 'undefined' && [...document.styleSheets].some((s) => (s.href || '').includes('fantasy.css'))"):
                        break
                    page.wait_for_timeout(100)
                assert not page.evaluate("document.documentElement.classList.contains('on-wall')"), "the test looks at the wall"
                got = page.evaluate(read.replace("WEEK", json.dumps(long)).replace("OWN", json.dumps(starters)))
                c.close()
                for k in ("week", "own"):
                    assert got[k]["broken"] == [], (w, k, "a name cut in two", got[k])
                    assert got[k]["touch"] == [], (w, k, "two names over each other", got[k])
                    assert got[k]["over"] == 0 and got[k]["wide"] <= 0, (w, k, "wider than the screen", got[k])
                    assert got[k]["rows"] == 3, (w, k, got[k])
                assert got["week"]["walks"] == ("none" if calm else "fff-on"), (w, calm, got["week"])
                assert got["own"]["walks"] == "none", ("the players walk on once a page load", w, got["own"])
                assert got["opened"] == "Fantasy dossier: Jaxon Smith-Njigba", ("a tap on a player opened", w, got["opened"])
            b.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
    sys.exit(0)
