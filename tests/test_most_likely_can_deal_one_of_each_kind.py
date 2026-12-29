"""Most Likely can be read as the best of each kind of bet first (web/js/app.js obSorted; 29 December 2026).

The owner: "It seems like we're only cycling through like the same 3 picks for NBA." By hit rate the first ten of an
NBA night's list were rebounds overs, steals unders and assists overs 77 times in 100 (1 to 28 December, 26 nights,
about 104 picks each). "Best of each kind" deals the likeliest of every kind, then the second of each. It is an
order and nothing else: every pick is still there, under its own tier, and hit rate stays what the page opens on.

CONTROL: on the code before it all but one test fail (no such order); broken by hand, a pick left out, the deal by side
instead of by kind, the weaker of a kind first, the other orders dealt too, and the choice not kept each fail the
test that names them. With QB_BROWSER_TESTS=1 the last test picks it on the real page, on a phone and a computer, and
the menu has the room its longest order needs: the same evening's "best of each kind first" was cut on a phone."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _cut(head, end="\n}\n"):
    i = APP.index(head)
    return APP[i:APP.index(end, i) + len(end)]


def _orders(rows, *orders):
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    js = ("const state = {};\n" + _cut("const OB_SORTS = ", "];\n") + _cut("function obSorted(") + "\nconst rows = "
          + json.dumps(rows) + ";\n" + "console.log(JSON.stringify(" + json.dumps(list(orders))
          + ".map((k) => { state.obSort = k; return obSorted(rows).map((r) => r.player); })));")
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def _r(player, market, p, side="over", odds=-200, at="2026-12-30T01:00:00Z", m=0):
    return {"player": player, "market": market, "model_prob": p, "side": side, "odds": odds, "kickoff": at, "matchup_strength": m}


NIGHT = [_r("reb1", "reb", .78), _r("reb2", "reb", .77), _r("stl1", "stl", .76, "under"), _r("reb3", "reb", .75),
         _r("ast1", "ast", .74), _r("reb4", "reb", .73, "under"), _r("stl2", "stl", .72, "under"), _r("pts1", "pts", .61)]


def test_the_likeliest_of_every_kind_stand_first_then_the_second_of_each():
    got = _orders(NIGHT, "mix")
    if got is None:
        return
    assert got[0] == ["reb1", "stl1", "ast1", "pts1", "reb2", "stl2", "reb3", "reb4"], got[0]


def test_it_is_an_order_no_pick_is_left_out_or_shown_twice():
    many = [_r(f"p{i}", ("reb", "ast", "stl", "pra", "blk")[i % 5 if i < 9 else 0], .80 - i / 200) for i in range(40)]
    got = _orders(many, "mix", "prob")
    if got is None:
        return
    assert sorted(got[0]) == sorted(got[1]) == sorted(r["player"] for r in many)
    assert got[0][0] == got[1][0] == "p0", "the night's likeliest pick is first either way"


def test_every_other_order_reads_as_it_did():
    rows = [_r("a", "reb", .70, odds=-240, at="2026-12-30T03:00:00Z", m=1), _r("b", "reb", .66, odds=-150, at="2026-12-30T00:00:00Z", m=3),
            _r("c", "ast", .60, odds=110, at="2026-12-30T01:00:00Z", m=2)]
    got = _orders(rows, "prob", "best", "kick", "price")
    if got is None:
        return
    assert got == [["a", "b", "c"], ["b", "c", "a"], ["b", "c", "a"], ["c", "b", "a"]], got


def test_the_page_opens_on_hit_rate_and_remembers_what_a_reader_chose():
    assert re.search(r'obSort: \(\(\) => \{ try \{ return localStorage\.getItem\("qb\.obSort"\) \|\| "prob"; \} catch', APP)
    bind = _cut("function bindOneBoard(")
    assert 'localStorage.setItem("qb.obSort", state.obSort)' in bind, "the choice is kept"
    assert '["mix", "Best of each kind"]' in _cut("const OB_SORTS = ", "];\n")


ORDER = """() => [...document.querySelectorAll(".view.active .ob-tier")].map((t) => ({
  title: (t.querySelector(".ob-sec-title") || {}).textContent || "",
  cards: [...t.querySelectorAll(".ob-card")].map((c) => c.innerText.replace(/\\s+/g, " ").slice(0, 300))}))"""


#: The menu's width, and the one it would take for its longest order (a phone cut "best of each kind first" to "... kind fi").
ROOM = """() => { const s = document.querySelector(".view.active [data-ob-sort]"), has = s.offsetWidth;
  s.style.maxWidth = "none"; const wants = s.offsetWidth; s.style.maxWidth = ""; return [has, wants]; }"""


def test_in_a_browser_a_reader_picks_it_and_finds_it_again_after_a_reload():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    from playwright.sync_api import sync_playwright
    import _sweep_boards as SB
    import rendercheck as RC
    from engine import lightboard as LB
    board = SB.nba()
    board["most_likely"] = [dict(r) for r in board["likely_board"]["rows"]]
    rows = board["likely_board"]["rows"]
    boards = {"nba.json": json.dumps(board), f"nba{LB.SUFFIX}.json": json.dumps(LB.light(board))}
    member = json.dumps({"signed_in": True, "email": "member@example.com", "handle": "Member", "name": "Member"})
    srv, port = RC._serve()
    base = f"http://127.0.0.1:{port}"

    def api(route):
        path = route.request.url[len(base):].split("?")[0]
        body = json.dumps(RC.SWEEP_MEMBER) if path.startswith("/api/billing/status") else member if path.startswith("/api/account/me") else None
        m = re.fullmatch(r"/api/(\w+)/recommendations", path)
        body = body or boards.get(path.rsplit("/", 1)[-1]) or (boards.get(f"{m.group(1)}.json") if m else None) or "{}"
        route.fulfill(status=200, content_type="application/json", body=body)

    def data(route):
        body = boards.get(route.request.url.split("?")[0].rsplit("/", 1)[-1])
        route.fulfill(status=200, content_type="application/json", body=body) if body else route.continue_()

    def names(page):
        """The cards' players, a tier at a time, as the page has them."""
        men = sorted({r["player"] for r in rows if r.get("player")}, key=len, reverse=True)
        return [[next((m for m in men if m in c), "?") for c in t["cards"]] for t in page.evaluate(ORDER)]

    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            for w, h in ((390, 844), (1280, 860)):
                ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=w < 900, has_touch=w < 900, service_workers="block")
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.add_init_script(RC.SWEEP_INIT)
                page.route(base + "/api/**", api)
                page.route(base + "/data/**", data)
                page.goto(f"{base}/?sport=nba#likely")
                page.wait_for_selector(".view.active .ob-card", state="attached", timeout=15000)
                sel = page.locator(".view.active [data-ob-sort]").first
                assert sel.input_value() == "prob", "the page opens on hit rate"
                before = names(page)
                sel.select_option("mix")
                page.wait_for_timeout(300)
                after = names(page)
                assert [sorted(t) for t in after] == [sorted(t) for t in before], "the same picks under the same tiers"
                box = page.locator(".view.active [data-ob-sort]").first.bounding_box()
                assert box and box["x"] >= 0 and box["x"] + box["width"] <= w, (w, box)
                has, wants = page.evaluate(ROOM)
                assert has >= wants, (w, f"the menu cuts its own words: {has} px wide, and its longest order needs {wants}")
                assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, w
                page.reload()
                page.wait_for_selector(".view.active .ob-card", state="attached", timeout=15000)
                assert page.locator(".view.active [data-ob-sort]").first.input_value() == "mix", (w, "the choice was not kept")
                assert names(page) == after, w
                assert not errs, errs
                ctx.close()
            b.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
