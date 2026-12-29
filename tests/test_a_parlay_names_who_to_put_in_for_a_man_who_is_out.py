"""A parlay with a man ruled out names the leg to put in, and the Parlays page lists each parlay's backups (29 December
2026; web/js/report.js `outWords`, `spareFor`, web/js/bestparlays.js `bpSpares`, `bpSpareLines`).

Every posted parlay carries, for each of its legs, the one to take if that man is out (engine/gameparlays.backups), and a
report's card lists them. The line that says a man was ruled out did not say who to put in, and the Parlays page, where
most parlays are read, never showed a backup at all. What these hold:

  * with one man out the line names his parlay's own backup, on a report's card and on the Parlays page, the same one;
  * with two out, with a backup who is out himself, or with none, it names nobody;
  * the Parlays page lists the backups under "Why this parlay", the legs that share one on one line, off the board's own
    ticket, before js/report.js is in as well as after;
  * in a browser (QB_BROWSER_TESTS=1): the page left open says it when the news lands, and nothing is cut on a phone.

    python3 tests/test_a_parlay_names_who_to_put_in_for_a_man_who_is_out.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

MINUS = "\u2212"
LIKELY = "Isaiah Likely over 2.5 receptions (-180, 64%)"
SAID = "Our backup for that leg, as we posted it: "


def _node(updates, body, report=True):
    """``body`` run with js/bestparlays.js loaded, js/report.js before it where the page has it, the watch's file read."""
    R = __import__("test_a_ruled_out_leg_is_said_on_its_parlay")
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        return None
    js = """
      const vm = require('vm'), fs = require('fs');
      const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => '&#' + c.charCodeAt(0) + ';');
      const ctx = { window: {}, escapeHtml: esc, escapeAttr: esc, icon: () => '', playerAvatar: () => '', console, MINUS: '\\u2212',
        slugify: (s) => String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-'), teamName: (t) => t, plural: (n, w) => n + ' ' + w,
        tzTime: (d) => d.toISOString().slice(11, 16), state: { sport: 'nfl', data: {} }, whenLabel: () => '', gameId: () => 'g',
        bookTileHTML: () => '', bookHomeTilesHTML: () => '', marketWord: (m) => m, storeArt: () => true, chanceRing: () => '',
        teamsForSport: () => ({}), team: (c) => ({ id: c }), logoUrl: () => '', initials: (s) => s, teamMark: () => '', teamMarkIn: () => '', idealText: () => '#fff', faceImg: () => ({}),
        fetch: () => Promise.resolve({ ok: true, json: () => Promise.resolve(%s) }) };
      vm.createContext(ctx);
      %s
      vm.runInContext(fs.readFileSync(%s, 'utf8'), ctx);
      (async () => { if (ctx.window.QBReport) await ctx.window.QBReport.newsRead();
        process.stdout.write(JSON.stringify(vm.runInContext('(() => { ' + %s + ' })()', ctx))); })();""" % (
        json.dumps(R._doc(updates, game="GB@DET")),
        "vm.runInContext(fs.readFileSync(%s, 'utf8'), ctx);" % json.dumps(str(ROOT / "web" / "js" / "report.js")) if report else "",
        json.dumps(str(ROOT / "web" / "js" / "bestparlays.js")), json.dumps(body))
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def _out(player, team):
    R = __import__("test_a_ruled_out_leg_is_said_on_its_parlay")
    return R._up(player, team, "Out", 41)


def _tickets():
    """The made-up night's own parlays, built by the site: (its first two-leg one, its first three-leg one)."""
    x = __import__("test_the_report_says_what_it_left_off_and_why")._night()[1]
    return x["twos"][0], x["threes"][0]


def _card(ticket, updates, report=True):
    row = {"e": {"game": "GB@DET", "tier": "top", "against": []}, "t": ticket, "g": None, "x": {}}
    return _node(updates, f"""const row = {json.dumps(row, default=str)};
        row.news = window.QBReport ? row.t.legs.map((l) => window.QBReport.legNews('nfl', 'GB@DET', l, '2030-12-17T23:00:00Z')) : [];
        return bpCardHTML(row, 1, row.t.legs.length === 2 ? 'twos' : 'threes', 'nfl');""", report)


def test_a_reports_card_names_its_own_backup():
    R = __import__("test_a_ruled_out_leg_is_said_on_its_parlay")
    rep = R._report()
    rep["sections"][0]["blocks"][0]["items"][0]["backups"] = [
        f"If Malik Nabers is out or that number moves: {LIKELY}",
        "If Jayden Daniels is out or that number moves: Cam Skattebo over 11.5 rushes (-150, 61%)"]

    def cards(*updates):
        return R._node(R._doc(list(updates)), f"""const html = R.html({json.dumps(rep)}, {{ watch: R.gameNews('nfl', 'WAS@NYG'), sport: 'nfl' }});
            return html.split('<div class="gr-parlay">').slice(1).map((c) => c.split('</section>')[0]);""")
    got = cards(_out("Malik Nabers", "NYG"))
    if got is None:
        return
    his, other = got
    assert f"{SAID}{LIKELY}. News like this moves prices, so check it first." in his and SAID not in other, his
    assert his.index("Malik Nabers is out") < his.index(SAID), "after what the ruling means for the parlay"
    # The other man out: his own backup, not the first on the list.
    assert f"{SAID}Cam Skattebo over 11.5 rushes" in cards(_out("Jayden Daniels", "WAS"))[0]
    # Both out: one backup does not mend it. The backup out himself: not named, on the line or under Backups.
    both = cards(_out("Malik Nabers", "NYG"), _out("Jayden Daniels", "WAS"))[0]
    assert "are out" in both and SAID not in both, both
    gone = cards(_out("Malik Nabers", "NYG"), _out("Isaiah Likely", "NYG"))[0]
    assert "Malik Nabers is out" in gone and SAID not in gone and "Isaiah Likely" not in gone, gone
    assert SAID not in " ".join(cards()), "nobody out: nothing to say"


def test_the_parlays_page_names_the_same_one():
    two, _ = _tickets()
    first, second = [l["player"] for l in two["legs"]]
    b = {x["for"]: x["leg"] for x in two["backups"]}
    got = _card(two, [_out(first, two["legs"][0]["team"])])
    if got is None:
        return
    leg = b[first]
    words = f"{leg['player']} over {leg['line']:g} {str(leg['market_label']).lower()} ({str(leg['odds']).replace('-', MINUS)}, {round(100 * leg['p'])}%)"
    assert f"{SAID}{words}. News like this" in got and got.count('class="bp-out"') == 1, (words, got)
    none = _card(two, [_out(first, two["legs"][0]["team"]), _out(leg["player"], leg["team"])])
    assert f"{first} is out" in none and SAID not in none and f"put in {leg['player']}" not in none, none
    assert SAID not in _card(two, [_out(first, two["legs"][0]["team"]), _out(second, two["legs"][1]["team"])])
    assert SAID not in _card(dict(two, backups=[]), [_out(first, two["legs"][0]["team"])])
    # Each man his own: the second one's backup is not the first one's.
    each = dict(two, backups=[{"for": first, "leg": leg}, {"for": second, "leg": dict(leg, player="Bo Melton", line=1.5)}])
    got = _card(each, [_out(second, two["legs"][1]["team"])])
    assert f"{SAID}Bo Melton over 1.5 " in got and f"{SAID}{leg['player']}" not in got, got


def test_the_parlays_page_lists_the_backups():
    two, three = _tickets()
    got = _card(two, [], report=False)                                # before js/report.js is in
    if got is None:
        return
    lines = lambda html: html.split("<h3>If someone is out</h3><ul>")[1].split("</ul>")[0].replace("<li>", "").split("</li>")[:-1]  # noqa: E731
    leg = two["backups"][0]["leg"]
    pays = f"({str(leg['odds']).replace('-', MINUS)}, {round(100 * leg['p'])}%)"
    assert len({x["leg"]["player"] for x in two["backups"]}) == 1 and lines(got) == [
        f"If either one is out, put in {leg['player']} over {leg['line']:g} {leg['market_label'].lower()} {pays}."], lines(got)
    assert got.index("If someone is out") > got.index("Why each leg") and got.count("<details class=\"bp-more-why\"") == 1
    # Three legs: all three share one here; with one of them another man's, the two that share are said together.
    assert lines(_card(three, []))[0].startswith("If any of them is out, put in ")
    mixed = dict(three, backups=[dict(three["backups"][0]), dict(three["backups"][1]),
                                 {"for": three["backups"][2]["for"], "leg": dict(leg, player="Bo Melton", line=1.5, odds=-140, p=.61)}])
    a, b, c = [x["for"] for x in mixed["backups"]]
    said = lines(_card(mixed, []))
    assert said[0].startswith(f"If {a} or {b} is out, put in ") and said[1].startswith(f"If {c} is out, put in Bo Melton over 1.5 "), said
    assert "If someone is out" not in _card(dict(two, backups=[]), []) and "If someone is out" not in _card(
        {k: v for k, v in two.items() if k != "backups"}, []), "none: no empty heading"


def test_in_a_browser_the_page_left_open_names_the_backup():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("  … browser half skipped (QB_BROWSER_TESTS=1 runs it)")
        return
    R = __import__("test_a_ruled_out_leg_is_said_on_its_parlay")
    B, board, now, said, watch, out = R._board_and_watch()
    look = """() => { const c = [...document.querySelectorAll('#bestparlays-body [data-subgroup="all"] .bp-card')]
        .find((x) => x.querySelector('.bp-out')); c.querySelector('.bp-more-why').open = true;
      const bits = [...c.querySelectorAll('.bp-out, .bp-more-why h3, .bp-more-why li')].map((e) => e.getBoundingClientRect());
      return { line: c.querySelector('.bp-out').textContent, heads: [...c.querySelectorAll('.bp-more-why h3')].map((h) => h.textContent),
        out: bits.filter((r) => r.left < 0 || r.right > innerWidth + 1).length, wide: document.documentElement.scrollWidth - innerWidth }; }"""

    def checks(page):
        B._until(page, "document.querySelectorAll('#bestparlays-body .betit').length > 6 && !!window.QBReport")
        said["ups"] = [out]
        B._run(page, 130)
        B._until(page, "!!document.querySelector('#bestparlays-body .bp-out')", 300, 1000)
        for w in (320, 390, 1280):
            page.set_viewport_size({"width": w, "height": 800})
            got = page.evaluate(look)
            assert "Malik Nabers is out" in got["line"] and SAID in got["line"] and "Malik Nabers over" not in got["line"], (w, got)
            assert "If someone is out" in got["heads"] and not got["out"] and got["wide"] <= 0, (w, got)
    B._play(checks, now=now, url="index.html?sport=nfl#bestparlays",
            routes={"recommendations": lambda: board, "report_watch.json": watch})


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
