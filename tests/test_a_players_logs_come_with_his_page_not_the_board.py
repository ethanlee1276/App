"""A priced player's logs come with his page, not with the board (the speed audit, 9 December 2026).

`player_stats`, every priced player's logs in every market, was half of what a phone downloaded for the football
board: 65 of 133 KB gzipped (1.1 of 1.5 MB of JSON) on the live NFL board at 10:13Z, sent again at every rebuild a
reader polled into, and read by one thing, the card on a player's own page, his peek and a search
(docs/SPEED_2026-12.md, "measured but not built"). Now:

  * the board a browser gets (engine/served.py `served`, both the public file and a member's copy) leaves it out; the
    private copy on the box keeps it for the tools;
  * /api/players/logs takes his club (`team`) and reads his logs as the board did, so a name two players share is his
    club's games (statlogs.other_clubs, the two Byron Youngs);
  * app.js `leagueLogs` asks with the club of the row the page holds for him (as his page asks his game log), and
    `playerStats` reads only what was asked for;
  * a priced player's page in the leagues whose boards carried the table (NFL, college football, MLB) asks for his
    alone and draws his other markets' chips when they land, into the same page.

    python3 tests/test_a_players_logs_come_with_his_page_not_the_board.py     (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
PAGE = (ROOT / "web" / "js" / "playerpage.js").read_text(encoding="utf-8")
SRV = (ROOT / "server.py").read_text(encoding="utf-8")


def _fn(src: str, head: str) -> str:
    i = src.index(head)
    return src[i:src.index("\n}\n", i) + 2]


def test_the_board_a_browser_gets_carries_no_player_logs():
    from engine import served
    board = {"sport": "nfl", "recommendations": [{"player": "A", "market": "rec", "alt_lines": [1]}],
             "games": [{"home": "GB"}], "td_census": {"x": 1},
             "player_stats": {"A": {"Receptions": [{"week": 9, "value": 4.0}]}}}
    got = served.served(board)
    assert "player_stats" not in got, "sent apart"
    assert got["games"] == [{"home": "GB"}] and got["recommendations"] == [{"player": "A", "market": "rec"}]
    assert "td_census" not in got, "the diagnostics still go"
    assert board["player_stats"]["A"]["Receptions"][0]["value"] == 4.0, "the private copy keeps them"
    assert served.APART == ("player_stats",)
    assert "player_stats" in served.ASK_DROP_TOP, "Ask never read them either"


def test_his_logs_with_his_club_are_the_boards():
    import importlib
    from engine import statlogs
    path = importlib.import_module("test_one_name_two_players_keeps_his_club")._file()
    for club in ("LA", "PHI"):
        board = statlogs.for_board([{"player": "Byron Young", "team": club, "market": "tackles_ast"}], "nfl",
                                   db_path=path)["Byron Young"]
        assert statlogs.for_player("nfl", "Byron Young", db_path=path, team=club) == board, club
    phi = statlogs.for_player("nfl", "Byron Young", db_path=path, team="PHI")["Tackles + Assists"]
    assert all(g["opponent"].startswith("P") for g in phi), "the Philadelphia man's games only"
    plain = statlogs.for_player("nfl", "Byron Young", db_path=path)["Tackles + Assists"]
    assert plain[0]["week"] == 12 and all(g["opponent"].startswith("R") for g in plain), \
        "no club asked: the club of the newest game, as before"


def test_the_endpoint_reads_his_club_and_keeps_each_apart():
    import server
    from engine import statlogs
    seen = []
    real = statlogs.for_player
    statlogs.for_player = lambda sport, player, team="": seen.append((sport, player, team)) or {"Carries": []}
    try:
        assert json.loads(server._player_logs_made("nfl", "Byron Young", "PHI")) == {
            "player": "Byron Young", "stats": {"Carries": []}}
        server._player_logs_made("nfl", "Byron Young")
    finally:
        statlogs.for_player = real
    assert seen == [("nfl", "Byron Young", "PHI"), ("nfl", "Byron Young", "")]
    i = SRV.index("    def _players_logs(self, q):")
    logs = SRV[i:SRV.index("\n    def ", i + 1)]
    assert 'club = (q.get("team") or [""])[0][:40].strip()' in logs
    assert "key = (sport, player.lower(), club)" in logs, "one kept answer a club"
    assert logs.count("_player_logs_made(sport, player, club)") == 2, "read and read again behind with it"


def test_the_page_asks_with_his_club_and_reads_only_what_it_asked():
    stats = _fn(APP, "function playerStats(name) {")
    assert "return _searchStats[name];" in stats and "player_stats" not in stats, "the board is no longer asked"
    logs = _fn(APP, "async function leagueLogs(player, sport) {")
    assert "&team=${encodeURIComponent(((_profRows.get(player) || [])[0] || {}).team || \"\")}" in logs
    from engine import shrink
    assert "player_stats" not in shrink.trimmed("js/app.js", APP), "the code a browser gets never reads the table"
    draw = _fn(PAGE, "function renderPlayerPage(host, player, sport) {")
    assert 'const PLR_APART = ["nfl", "cfb", "mlb"];' in PAGE
    assert ("if (PLR_APART.includes(sport) && r0.market_label && typeof playerStats === \"function\" "
            "&& !playerStats(player))") in draw
    assert "_searchStats[player] = st;" in draw and "renderPlayers();" in draw
    assert draw.index("leagueLogs(player, sport)") > draw.index("plrMarkets(page, kept);"), "once the page is drawn"


def _holder(asked, held):
    """A route handler of one argument (Playwright hands a second one the request): each ask held, to be answered
    once the page is drawn without them."""
    def _hold(route):
        asked.append(route.request.url)
        held.append(route)
    return _hold


def test_in_a_browser_his_page_asks_for_his_logs_and_draws_his_other_markets():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    board = importlib.import_module("test_the_whole_pick_card_opens_its_pick")._board()
    board.pop("player_stats", None)                         # the board as a browser gets it now
    body = json.dumps(board)
    g = lambda w, v: {"week": w, "opponent": "NO", "home": bool(w % 2), "value": v}  # noqa: E731
    logs = {"player": "Chuba Hubbard", "stats": {
        "Rushing Yards": [g(w, 40 + w) for w in range(9, 3, -1)], "Receptions": [g(w, w % 4) for w in range(9, 3, -1)],
        "Carries": [g(w, 10 + w % 3) for w in range(9, 3, -1)]}}
    srv, port = rendercheck._serve()
    runs = {}
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                for way in ("now", "without"):
                    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                              service_workers="block")
                    page = ctx.new_page()
                    errs, asked, held = [], [], []
                    page.on("pageerror", lambda e: errs.append(str(e)[:200]))
                    page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem("
                                         "'qb_intro_v1', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                    page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                    page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                    for pat in ("**/api/recommendations*", "**/data/recommendations*.json*"):
                        page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=body))
                    page.route("**/api/players/logs*", _holder(asked, held))
                    page.goto(f"http://127.0.0.1:{port}/index.html?sport=nfl#likely", wait_until="load")
                    page.wait_for_selector("#view-likely .ob-card", timeout=20000)
                    if way == "without":
                        # CONTROL: the board without the table and no page asking, what this change would be alone.
                        page.evaluate("async () => { await loadRoom('js/playerpage.js', 'css/playerpage.css');"
                                      " PLR_APART.length = 0; }")
                    page.evaluate("openPlayerRoute('chuba-hubbard', 'Chuba Hubbard')")
                    page.wait_for_selector(".plr", state="attached", timeout=20000)
                    for _ in range(30):
                        if held:
                            break
                        page.wait_for_timeout(100)
                    chips = "() => [...document.querySelectorAll('.prof-tab')].map((b) => b.dataset.mkt)"
                    before = page.evaluate(f"() => {{ const p = document.querySelector('.plr'); p._mark = 1; "
                                           f"return ({chips})(); }}")
                    for route in held:
                        route.fulfill(status=200, content_type="application/json", body=json.dumps(logs))
                    if way == "now":
                        page.wait_for_function(f"() => ({chips})().includes('Rushing Yards')", timeout=8000)
                    else:
                        page.wait_for_timeout(1500)
                    runs[way] = {"asked": list(asked), "before": before, "after": page.evaluate(chips),
                                 "same": page.evaluate("() => !!(document.querySelector('.plr') || {})._mark"),
                                 "stats": page.evaluate("() => Object.keys(playerStats('Chuba Hubbard') || {})"),
                                 "errs": list(errs)}
                    ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()
    now, without = runs["now"], runs["without"]
    assert len(now["asked"]) == 1, now["asked"]
    assert "sport=nfl" in now["asked"][0] and "team=CAR" in now["asked"][0], now["asked"][0]
    assert now["before"] == [], ("drawn at once with his priced market, before his logs", now)
    assert now["after"][0] == "Receptions" and {"Rushing Yards", "Carries"} <= set(now["after"]), now
    assert now["same"], "his other markets join the page drawn; the page is not drawn again"
    assert set(now["stats"]) == {"Rushing Yards", "Receptions", "Carries"}, now["stats"]
    assert without["asked"] == [] and without["after"] == [], ("without the page's ask, his other markets are lost",
                                                               without)
    assert not now["errs"] and not without["errs"], (now["errs"], without["errs"])


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"  ✓ {name}")
    print(f"\n{len(tests)} tests passed.")
