"""No page gets heavier without somebody deciding it: what each page brings, draws, reads again and moves is counted
(29 December 2026).

The day's speed work took a page's own code to the front of the queue, stopped pages drawing what nobody can see, and
held the place of what lands late. Each of those is undone by one line in one page, and nothing on a fast computer
shows it. So six pages are opened at a phone's size on a made-up NFL board of eight games, and counted, never timed:

  * `kb`     the scripts and styles the page has asked for by the time it is still (gzip of the trimmed copies: what a
             phone downloads);
  * `drawn`  the elements in the page then, hidden ones too: each is made, styled and laid out by the phone;
  * `moved`  the browser's own layout-shift score, held under 0.1, where a reader is said to notice (the tests of each
             page's own places hold them tighter);
  * the walk: from page to page in one visit, the elements read again by the pass that dresses what was drawn (app.js
             settleNow). It was 120,591 on opening Edge before that day, 3,309 after, on the week's real board.

The first two and the walk come out the same on any machine. The bars stand 6 in a hundred above the download measured
that day (about 30 KB) and a quarter above the rest. A page that grows past its bar for a good reason has its number
measured again (run this file: it prints them) and written here with the reason.

    QB_BROWSER_TESTS=1 python3 tests/test_every_page_stays_as_light_as_it_is.py
"""

from __future__ import annotations

import datetime as dt
import gzip
import json
import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
WEB = ROOT / "web"

#: page: (kb, drawn). Measured 29 December 2026, the same on two runs in a row. The Record's is of a made-up season since the
#: evening of that day: it was measured empty before (457, 826), and the full run, whose folder holds a real record, read
#: 805 and 4,645. Of those 805, 327 were the chart library, which now waits for its chart
#: (test_the_chart_library_waits_for_a_chart.py).
TODAY = {"likely": (463, 3689), "bestparlays": (531, 13366), "reportpicks": (535, 2126), "live": (459, 880), "edge": (461, 856),
         "record": (478, 1798), "fantasy": (551, 920), "crypto": (541, 837)}
#: One visit from Most Likely on through these: elements read again on each change. The parlay page dresses its own 12,000.
WALK = {"bestparlays": 24331, "reportpicks": 1509, "edge": 382, "live": 179, "edge again": 214, "bestparlays again": 25334,
        "likely again": 3036}
KB_ROOM, ROOM, FEW, SHIFT = 1.06, 1.25, 1000, 0.1
#: A HOLIDAY'S LOOK IS WEIGHED APART (30 December 2026). On a holiday's days every page also asks for these, once it stands,
#: and on any other day for none of them (tests/test_the_site_dresses_for_every_holiday.py). Counted as the page's own they
#: made this test pass or fail by the date: the Record, 490 KB of its own, read 507 on the first day of the New Year's look.
LOOK, LOOK_KB = ("js/holidays.js", "js/holidaysky.js", "css/holidays.css"), 21
CLUBS = ["ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN", "DET", "GB", "HOU", "IND", "JAX", "KC"]

COUNT = """(() => {
  try { localStorage.setItem('qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); localStorage.setItem('qb_mode', 'advanced'); } catch (e) {}
  window.__cls = 0; window.__swept = 0;
  new PerformanceObserver((l) => l.getEntries().forEach((e) => { if (!e.hadRecentInput) window.__cls += e.value; })).observe({ type: 'layout-shift', buffered: true });
  const all = (r) => (r || document).getElementsByTagName('*').length;
  document.addEventListener('DOMContentLoaded', () => {
    const was = window.enhanceSectionSubs;
    window.enhanceSectionSubs = (r, s) => { window.__swept += all(r); return was(r, s); };
  });
})();"""


def _board():
    """The parlay tests' game, eight times over, each with its own clubs and men, tomorrow."""
    from engine import gameparlays as GP
    one = json.dumps(__import__("test_each_game_gets_its_parlays").board())
    day = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)).strftime("%Y-%m-%d")
    out = None
    for i in range(8):
        text = one.replace("WAS", CLUBS[2 * i]).replace("NYG", CLUBS[2 * i + 1])
        for man in ("Malik Nabers", "Jayden Daniels", "Cam Skattebo", "Isaiah Likely", "Chig Okonkwo", "Stefon Diggs", "Rachaad White"):
            text = text.replace(man, f"{man} {chr(65 + i)}")
        b = json.loads(text)
        for g in b["games"]:
            g["date"] = day
        if out is None:
            out = b
            continue
        for k, v in b.items():
            if isinstance(v, list):
                out[k] += v
            elif isinstance(v, dict):
                out[k].update(v)
    out["game_parlays"] = GP.build(out, "nfl")
    GP.attach_ranked(out, "nfl")
    out.pop("locked", None)
    return out


def _record():
    """A made-up season for the Record: forty days of five leagues' picks and parlays through the journal's own export, so
    its page is weighed as a reader sees it. Half a second to make."""
    from engine import ledger, parlayledger
    rng, today, n = random.Random(29), dt.date.today(), 0
    conn = ledger.connect(":memory:")
    parlayledger.ensure_schema(conn)
    for back in range(1, 41):
        day = (today - dt.timedelta(days=back)).isoformat()
        for sport in ("nfl", "nba", "nhl", "cfb", "cbb"):
            for cat, stake in (("main", 1), ("likely", 0), ("report", 1), ("overunder", 0), ("potd", 1)):
                for _ in range(1 if cat == "potd" else 2):
                    n, won = n + 1, rng.random() < .56
                    conn.execute("INSERT INTO bets (ts,sport,date,game_day,player,market,side,line,odds,book,hit_prob,stake_units,"
                                 "stake_dollars,status,category,pnl_units) VALUES (?,?,?,?,?,?,?,4.5,-120,'FanDuel',.57,?,?,?,?,?)",
                                 (f"{day} 12:00:00", sport, day, day, f"Player {n % 90}", ("reb", "ast", "pts")[n % 3],
                                  "OVER" if n % 2 else "UNDER", stake, 10.0 * stake, "won" if won else "lost", cat,
                                  (.83 if won else -1.0) * stake))
            for kind, legs in (("game_two", 2), ("game_three", 3), ("game_td", 2)):
                won = rng.random() < .35
                cur = conn.execute("INSERT INTO parlays (ts,sport,date,legs_key,parlay_type,n_legs,grade,source,status,assumed_dec,"
                                   "modeled_joint,pnl_units,notional_units,stake_units,at_start) VALUES (?,?,?,?,?,?,'AAA@BBB',?,?,2.9,"
                                   ".38,?,1.0,0,1)", (f"{day} 12:00:00", sport, day, f"{sport}{day}{kind}", kind, legs, kind,
                                                      "won" if won else "lost", 1.9 if won else -1.0))
                for k in range(legs):
                    conn.execute("INSERT INTO parlay_legs (parlay_id,leg_no,player,market,side,line,odds,p_final,status) VALUES "
                                 "(?,?,?,'reb','OVER',4.5,-150,.62,?)", (cur.lastrowid, k + 1, f"Player {(n + k) % 90}",
                                                                        "won" if won or k else "lost"))
    conn.commit()
    with tempfile.TemporaryDirectory() as tmp:
        ledger.export_json(conn, Path(tmp) / "record.json")
        return {f"data/{name}": (Path(tmp) / name).read_text() for name in ("record.json", "record_head.json")}


def _kb(files):
    from engine import shrink
    n = 0
    for rel in files:
        text = (WEB / rel).read_text(encoding="utf-8")
        n += len(gzip.compress((shrink.trimmed(rel, text) if rel in shrink.FILES else text).encode("utf-8"), 9))
    return round(n / 1024)


def _measure():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return None
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return None
    import rendercheck
    body, data = json.dumps(_board()), _record()
    srv, port = rendercheck._serve()
    local, got, walk = f"http://127.0.0.1:{port}/", {}, {}
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            for name in PAGES:
                page = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block", is_mobile=True,
                                           has_touch=True, reduced_motion="reduce").new_page()
                asked, errors = set(), []
                page.on("pageerror", lambda e: errors.append(str(e)))

                def serve(route):
                    url = route.request.url
                    if not url.startswith(local):
                        return route.abort()
                    rel = url[len(local):].split("?")[0]
                    if rel.endswith((".js", ".css")) and (WEB / rel).exists():
                        asked.add(rel)
                    if "recommendations" in rel:
                        return route.fulfill(status=200, content_type="application/json", body=body)
                    if "billing/status" in rel:
                        return route.fulfill(status=200, content_type="application/json", body='{"billing": false, "entitled": true}')
                    # Every other file and answer is this test's own or missing, never what lies in the checkout: the full
                    # run keeps a real record in web/data, and on 29 December the Record weighed 805 KB there and 459 alone.
                    if rel in data:
                        return route.fulfill(status=200, content_type="application/json", body=data[rel])
                    if rel.startswith(("data/", "api/")):
                        return route.fulfill(status=404, content_type="application/json", body="{}")
                    return route.continue_()

                page.route("**/*", serve)
                page.add_init_script(COUNT)
                page.goto(f"{local}index.html?sport=nfl#{name}", wait_until="load")
                page.wait_for_timeout(4000)
                drawn, moved = page.evaluate("[document.getElementsByTagName('*').length, __cls]")
                got[name] = {"kb": _kb(asked - set(LOOK)), "drawn": drawn, "moved": round(moved, 3), "errors": errors}
                if name == PAGES[0]:
                    for to in WALK:                                 # the same visit walks on, and comes back
                        page.evaluate("(v) => { __swept = 0; location.hash = v; }", to.split()[0])
                        page.wait_for_timeout(2500)
                        walk[to] = page.evaluate("__swept")
                page.context.close()
            browser.close()
    finally:
        srv.shutdown()
    return got, walk


PAGES = tuple(TODAY)

def judge(got, walk):
    """What grew past its bar, in words."""
    bad = []
    for name, (kb, drawn) in TODAY.items():
        g = got[name]
        if g["errors"]:
            bad.append(f"{name}: an error on the page: {g['errors'][0][:160]}")
        if g["kb"] > kb * KB_ROOM:
            bad.append(f"{name} downloads {g['kb']} KB of scripts and styles; {kb} on 29 December 2026")
        if g["drawn"] > drawn * ROOM:
            bad.append(f"{name} draws {g['drawn']:,} elements; {drawn:,} on 29 December 2026")
        if g["moved"] > SHIFT:
            bad.append(f"{name} moves while it fills: {g['moved']}")
    for step, was in WALK.items():
        if walk[step] > was * ROOM + FEW:
            bad.append(f"the change to {step} reads {walk[step]:,} elements again; {was:,} on 29 December 2026")
    return bad


def test_what_grew_is_named_and_what_did_not_is_left_alone():
    got = {k: {"kb": v[0], "drawn": v[1], "moved": 0.0, "errors": []} for k, v in TODAY.items()}
    assert judge(got, dict(WALK)) == []
    got["live"]["drawn"] = 6000
    got["record"]["kb"] = 520
    got["edge"]["moved"] = 0.2
    said = judge(got, {**WALK, "edge": 120591})
    assert [x.split()[0] for x in said] == ["live", "edge", "record", "the"], said
    assert "120,591" in said[-1] and "edge" in said[-1], said


def test_a_holidays_look_stays_small():
    assert _kb(LOOK) <= LOOK_KB * KB_ROOM, f"a holiday's look is {_kb(LOOK)} KB; {LOOK_KB} on 30 December 2026"
    app = (WEB / "js" / "app.js").read_text(encoding="utf-8")
    asks = app[app.index("function holidayLook()"):]
    asks = asks[:asks.index("\n}\n")]
    assert all(f'"{x}"' in asks or x == "js/holidaysky.js" for x in LOOK), "what app.js asks for on a holiday is what is weighed here"
    assert "js/holidaysky.js" in (WEB / "js" / "holidays.js").read_text(encoding="utf-8")


def test_every_page_is_as_light_as_it_was():
    seen = _measure()
    if not seen:
        return
    for name, g in seen[0].items():
        print(f"      {name}: {g['kb']} KB, {g['drawn']:,} elements, moved {g['moved']}")
    print("      walk: " + ", ".join(f"{k} {v:,}" for k, v in seen[1].items()))
    bad = judge(*seen)
    assert not bad, "\n".join(bad)


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(list(globals().items())):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("  ok ", name)
    print(f"\n{n} tests passed.")
