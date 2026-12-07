"""The Over/Under page: a side on every player line, a pick where every read we have agrees, never against a side we
posted (engine/overunder; 7 December 2026).

Ethan: "add a new page called the "over/under page" where we find picks where we think it will hit either the player
lines over or under ... use all of our data to find those picks including the most likely picks data and sim games
data and game reports data specifically is most important ... make sure it doesn't conflict other information as in if
we recomend st brown over 6 receptions in a game report we shouldn't be taking his under on the over/under page ...
we need too be selecting picks and props not just based off of the book line, but also on the matchup and all of that
data. I can see u always just selecting the side that is a higher chance too hit but that's not always the case".

Held here:
  * each line is read six ways (our number, the game's sim games at that very line, the game report's read, the
    matchup card, the last ten games, the game script) and a pick is made where enough of them agree, none argues hard
    the other way and our number is not against it; strong where nearly all of them do;
  * the price is not a vote: a line the book makes the favourite one way is picked the other way when the reads say so;
  * nothing on the page takes a side against one we posted (a game report's bet or read, a Most Likely pick, an Edge
    pick, a matchup pick, this page's own earlier pick), at any line, or a part over while its sum is under;
  * a listed player is held, a game under way leaves, and a posted pick keeps its side until its game starts or
    another post takes the other side (then it is pulled, saying why);
  * the file is mixed (counts free; picks, every line's call and the pulled picks members'), written each cycle right
    after the Simplified View's feed off the same boards, and counted on the heartbeat.

    python3 tests/test_the_over_under_page.py
"""
import datetime as dt
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine import gate                                               # noqa: E402
from engine import overunder as OU                                    # noqa: E402
from engine import simgame as S                                       # noqa: E402
from engine import simgameboard as SB                                 # noqa: E402

NOW = dt.datetime(2099, 12, 7, 18, 0, tzinfo=dt.timezone.utc)
DAY = "2099-12-07"
G = {"away": "BOS", "home": "NYK", "date": DAY, "kickoff": "2099-12-08T00:30:00Z", "total": 224.5, "spread": -3.5}
GAMES = [G, {"away": "LAL", "home": "PHX", "date": DAY, "kickoff": "2099-12-08T03:00:00Z", "total": 230.5,
             "spread": 1.5},
         {"away": "MIA", "home": "ORL", "date": DAY, "kickoff": "2099-12-08T00:00:00Z", "total": 208.5, "spread": -4.5}]


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def _row(player, team, opp, market, line, side, p, over=-110, under=-110, vals=None, rank=None, **k):
    r = {"player": player, "team": team, "opponent": opp, "market": market, "market_label": market.upper(),
         "line": line, "side": side, "hit_prob": p, "odds": over if side == "OVER" else under, "book": "FanDuel",
         "projection": line + (1.5 if side == "OVER" else -1.5),
         "all_lines": [{"book": "FanDuel", "line": line, "over_odds": over, "under_odds": under},
                       {"book": "DraftKings", "line": line, "over_odds": over - 5, "under_odds": under + 5}],
         "recent_values": vals or [], "injury_status": "", **k}
    if rank:
        r["matchup_card"] = {"opponent": opp, "stat": "points", "per_game": 1, "league": 1, "rank": rank, "of": 30,
                             "games": 20, "text": f"{opp} rank {rank} of 30 in what they allow"}
    return r


def _rows():
    return [
        _row("Jalen Brunson", "NYK", "BOS", "pts", 26.5, "OVER", .58, -115, -105,
             [30, 28, 25, 31, 27, 33, 22, 29, 30, 26], 3),
        _row("Josh Hart", "NYK", "BOS", "reb", 8.5, "UNDER", .53, -105, -115, [7, 9, 6, 8, 10, 5, 7, 8, 9, 6], 25),
        _row("Jayson Tatum", "BOS", "NYK", "pts", 27.5, "UNDER", .55, -110, -110,
             [24, 31, 26, 22, 29, 25, 28, 21, 30, 27]),
        _row("Derrick White", "BOS", "NYK", "fg3m", 2.5, "UNDER", .57, +120, -145, [2, 1, 3, 2, 2, 1, 4, 2, 1, 2]),
        _row("Mitchell Robinson", "NYK", "BOS", "reb", 9.5, "OVER", .62, -110, -110,
             [11, 12, 9, 10, 13, 11, 8, 12, 10, 11], 2, injury_status="Questionable"),
        _row("Mikal Bridges", "NYK", "BOS", "pts", 17.5, "OVER", .56, -110, -110,
             [15, 16, 14, 19, 13, 15, 17, 12, 20, 16]),
        _row("OG Anunoby", "NYK", "BOS", "pts", 15.5, "OVER", .60, -110, -110,
             [17, 18, 14, 19, 16, 13, 18, 20, 15, 17], 4),
        _row("OG Anunoby", "NYK", "BOS", "pra", 25.5, "UNDER", .57, -110, -110,
             [24, 25, 22, 27, 23, 20, 26, 24, 21, 25], recommended=True),
        # The book makes his under the favourite; every read we have says over.
        _row("Kristaps Porzingis", "BOS", "NYK", "reb", 6.5, "OVER", .54, +135, -160,
             [8, 7, 9, 5, 8, 7, 10, 6, 8, 9], 4),
    ]


def _board(**over):
    b = {"sport": "nba", "games": [dict(g) for g in GAMES], "recommendations": _rows(),
         "likely_board": {"rows": [{"player": "Jayson Tatum", "team": "BOS", "market": "pts", "side": "over",
                                    "line": 24.5, "odds": -180, "model_prob": .66, "tier": "top"}]},
         "report_bets": [{"player": "Derrick White", "team": "BOS", "market": "fg3m", "side": "UNDER", "line": 2.5,
                          "odds": -145, "sources": ["card"], "market_label": "Threes", "game": "BOS@NYK"}],
         "scan_reads": {"BOS@NYK": {"players": [{"player": "Jalen Brunson", "team": "NYK", "opp": "BOS",
                                                 "read": "breakout", "lean": ["pts", "pra"]}]}}}
    b.update(over)
    return b


def _bits(share, n=10000, push=0.0):
    k, q = int(share * n), int(push * n)
    out = bytearray([1] * k + [2] * q + [0] * (n - k - q))
    return S.bits(out, 1), S.bits(out, 2)


def _sims(folder):
    legs = []
    for player, team, market, line, share in (("Jalen Brunson", "NYK", "pts", 26.5, .57),
                                               ("Josh Hart", "NYK", "reb", 8.5, .44),
                                               ("Derrick White", "BOS", "fg3m", 2.5, .35),
                                               ("Mikal Bridges", "NYK", "pts", 17.5, .40),
                                               ("Kristaps Porzingis", "BOS", "reb", 6.5, .61)):
        legs.append([player, team, market, line, *_bits(share)])
    with open(os.path.join(folder, SB.file_name(G, "nba")), "w") as fh:
        json.dump({"trials": 10000, "legs": legs}, fh)


def _page(board=None, prev=None, now=NOW):
    d = tempfile.mkdtemp()
    _sims(d)
    return OU.build({"nba": board or _board(), "cbb": None}, now, full_dir=d, prev=prev)


def _pick(page, player, market=None):
    return next((p for p in page["picks"] if p["player"] == player and (market is None or p["market"] == market)),
                None)


def _line(page, player, market):
    return next(x for x in page["lines"] if x["player"] == player and x["market"] == market)


def test_each_line_is_read_six_ways_and_picked_where_they_agree():
    page = _page()
    b = _pick(page, "Jalen Brunson")
    assert b["side"] == "over" and b["tier"] == "strong" and b["for"] == 5 and b["against"] == 0, b
    assert [s["key"] for s in b["signals"]] == ["ours", "sims", "read", "matchup", "form"], b["signals"]
    sims = next(s for s in b["signals"] if s["key"] == "sims")
    assert sims["text"] == "Over in 57% of 10,000 sim games" and sims["agrees"], sims
    assert b["odds"] == -115 and b["book"] == "FanDuel" and b["p"] == .58 and b["game"] == "BOS@NYK"
    assert b["posted"] == ["Game report read: breakout candidate (over on pts)"], b["posted"]
    # the strongest reads on the side first, weighed: the report's breakout read, then our number
    assert b["why"][:2] == ["The game report reads a breakout candidate", "58% to go over by our number (projected 28)"]
    h = _pick(page, "Josh Hart")
    assert h["side"] == "under" and h["tier"] == "solid" and h["for"] == 4, h
    assert (h["odds"], h["book"]) == (-110, "DraftKings"), "the best price on the side, across the books"
    assert all(len({p["id"] for p in page["picks"]}) == len(page["picks"]) for _ in (0,)), "every pick its own id"
    # split reads are no pick: our number says over, the sims and his form say under
    br = _line(page, "Mikal Bridges", "pts")
    assert br["status"] == "split" and _pick(page, "Mikal Bridges") is None, br


def test_the_price_is_not_a_vote():
    page = _page()
    kp = _pick(page, "Kristaps Porzingis")
    assert kp is not None and kp["side"] == "over", page["lines"]
    assert kp["odds"] == 135 and kp["price_p"] < 0.5, "picked at plus money, against the book's favourite"
    assert not any(s["key"] == "market" for s in kp["signals"]), "the book's line is shown, never counted"
    # and a pick whose price asks for more than our number says so (−140, 58%, against our 57%)
    w = _pick(page, "Derrick White")
    assert w["side"] == "under" and w["priced_past"] is True and w["price_p"] > w["p"], w


def test_never_against_a_side_we_posted():
    page = _page()
    # Most Likely took Tatum's points over at 24.5: the page never takes his under, at any line
    t = _line(page, "Jayson Tatum", "pts")
    assert t["side"] == "over" and t["status"] == "split" and _pick(page, "Jayson Tatum") is None, t
    assert t["fixed_by"] == ["Most Likely: Over 24.5 pts"], "the line says which post held its side"
    assert not any(p["player"] == "Jayson Tatum" and p["side"] == "under" for p in page["picks"])
    # the game report's card took White's threes under: the page picks the same side and says where it was posted
    w = _pick(page, "Derrick White")
    assert w["side"] == "under" and w["posted"] == ["Game report: Under 2.5 Threes"], w
    # the Edge board took Anunoby's points + rebounds + assists under: his points over would be a part over its sum
    a = _line(page, "OG Anunoby", "pts")
    assert a["side"] == "under" and a["status"] == "split" and _pick(page, "OG Anunoby", "pts") is None, a
    # the rule itself
    assert OU.clash("receptions", "under", "rec_yds", "over") and OU.clash("rec_yds", "over", "receptions", "under")
    assert OU.clash("pts", "over", "pra", "under") and not OU.clash("pts", "under", "pra", "over")
    assert OU.clash("goals", "over", "points", "under") and not OU.clash("assists", "under", "points", "over")
    assert OU.clash("rec_yds", "over", "rush_rec_yds", "under")
    assert not OU.clash("pts", "over", "reb", "under") and not OU.clash("sog", "over", "goals", "under")
    assert not OU.clash("pts", "over", "pts", "over")
    # posts that disagree with each other shut both sides
    said = [{"team": "NYK", "market": "reb", "side": "over", "where": "likely", "words": "x"},
            {"team": "NYK", "market": "reb", "side": "under", "where": "edge", "words": "y"}]
    assert OU.open_sides(said, "NYK", "reb")[0] == ()
    assert OU.open_sides(said, "LAL", "reb")[0] == ("over", "under"), "another club's player of the same name"


def test_a_listed_player_is_held_and_a_started_game_leaves():
    page = _page()
    r = _line(page, "Mitchell Robinson", "reb")
    assert r["status"] == "held" and r["why_not"] == "listed Questionable" and _pick(page, "Mitchell Robinson") is None
    later = _page(now=dt.datetime(2099, 12, 8, 1, 0, tzinfo=dt.timezone.utc))
    assert later["picks"] == [] and later["lines"] == [], "BOS@NYK is under way: nothing on it stays"


def test_a_posted_pick_keeps_its_side_until_its_game_starts():
    first = _page()
    assert _pick(first, "Josh Hart")["side"] == "under"
    # the next pass: his number and his form have turned over; the side posted stays, at today's chance
    board = _board()
    hart = next(r for r in board["recommendations"] if r["player"] == "Josh Hart")
    hart.update(side="OVER", hit_prob=.56, recent_values=[10, 9, 11, 8, 10, 9, 12, 9, 10, 7])
    again = _page(board, prev=json.loads(json.dumps(first)), now=NOW + dt.timedelta(hours=1))
    h = _pick(again, "Josh Hart")
    assert h["side"] == "under" and h["locked"] is True and h["p"] == .44, h
    assert h["since"] and h["posted_at"] == _pick(first, "Josh Hart")["posted_at"], h
    assert _line(again, "Josh Hart", "reb")["status"] == "pick"
    # a game report now takes his rebounds over: the pick comes off, saying why
    board2 = _board(report_bets=_board()["report_bets"] + [
        {"player": "Josh Hart", "team": "NYK", "market": "reb", "side": "OVER", "line": 7.5, "odds": -150,
         "sources": ["card"], "game": "BOS@NYK"}])
    pulled = _page(board2, prev=json.loads(json.dumps(first)), now=NOW + dt.timedelta(hours=1))
    assert _pick(pulled, "Josh Hart") is None
    assert [(p["player"], p["why"]) for p in pulled["pulled"]] == [
        ("Josh Hart", "another of our posts now takes the over")], pulled["pulled"]


def test_the_sims_count_each_line_off_the_kept_file():
    over, push = _bits(.5, n=1000, push=.1)
    got = OU.sim_shares({"trials": 1000, "legs": [["A B", "X", "pts", 20.0, over, push], ["bad"], ["C", "X", None]]})
    assert got == {("ab", "pts", 20.0): (round(500 / 900, 4), 900)}, got
    assert OU.sim_shares(None) == {} and OU.sim_shares({"trials": 0, "legs": [1]}) == {}
    assert OU.game_sims(G, "nba", tempfile.mkdtemp()) == {}, "no kept file: no sims"


def test_a_board_it_cannot_read_is_named_and_costs_the_rest_nothing():
    page = _page()
    assert page["missing"] == ["cbb"]
    lg = {x["sport"]: x for x in page["leagues"]}
    assert lg["nba"]["n_picks"] == len(page["picks"]) and lg["nba"]["n_lines"] == len(page["lines"]) == 9
    assert lg["nba"]["n_strong"] >= 1 and lg["nba"]["games"] == 1
    broken = OU.build({"nba": {"games": "x", "recommendations": [{"player": "A", "market": "pts", "line": "x"}]}},
                      NOW)
    assert broken["picks"] == [] and broken["lines"] == []
    assert OU.summary(page).startswith("over/under: NBA ")
    c = OU.census(page)
    assert c["leagues"] == {"nba": [len(page["picks"]), 9]} and c["missing"] == ["cbb"], c
    json.dumps(page)


def test_the_file_is_mixed_counts_free_and_picks_paid():
    assert "over_under.json" in gate.KNOWN_BOARDS and "over_under.json" in gate.MIXED_FILES
    assert not gate.is_free("over_under.json") and not gate.is_wholly_paid("over_under.json")
    out = gate.redact(_page(), "over_under.json")
    for k in ("picks", "lines", "pulled"):
        assert k not in out or not out[k], k
    assert out["leagues"] and out["leagues"][0]["n_picks"] >= 3, "a reader without a plan is told how many"


def test_the_cycle_writes_it_right_after_the_feed_off_the_same_boards():
    src = _read("launch.py")
    i = src.index("        _write_simple_feed()\n")
    assert i < src.index("        _write_over_under()\n", i) < src.index("        _checkpoint_wal()\n", i)
    j = src.index("def _write_over_under()")
    body = src[j:src.index("\ndef ", j + 10)]
    assert '_gate.publish(page, out, "over_under.json")' in body
    assert "boards = _take_feed_boards()" in body and "_gate.board_source(ROOT / BOARD_FILES[sport])" in body
    assert "prev = json.load(fh)" in body, "the last full copy, so a posted pick keeps its side"
    assert "full_dir=_gate.FULL_DIR" in body, "the kept Sim Games files"
    k = src.index("def _write_simple_feed()")
    feed = src[k:src.index("\ndef ", k + 10)]
    assert "_FEED_BOARDS.update(at=time.monotonic(), boards=dict(boards))" in feed
    import time as _t
    import launch
    launch._FEED_BOARDS.clear()
    launch._FEED_BOARDS.update(at=_t.monotonic(), boards={"nba": {"x": 1}, "cbb": None})
    assert launch._take_feed_boards() == {"nba": {"x": 1}, "cbb": None}
    assert launch._take_feed_boards() == {}, "taken once"


def test_the_heartbeat_counts_it():
    import launch
    assert '"over_under": _over_under_public()' in _read("launch.py")
    launch._OVER_UNDER_LAST.clear()
    assert launch._over_under_public() == {}
    launch._OVER_UNDER_LAST.update(OU.census(_page()), ms=5, handed=1)
    pub = launch._over_under_public()
    assert pub["leagues"]["nba"][1] == 9 and pub["ms"] == 5 and pub["handed"] == 1
    launch._OVER_UNDER_LAST.clear()


def _browse(page_doc, checks, shot=None):
    """The site on a phone with the Over/Under file (both the members' route and the public copy) and a small NBA
    board routed in; ``checks(page)`` once the page has drawn."""
    import importlib
    from playwright.sync_api import sync_playwright
    rendercheck = importlib.import_module("rendercheck")
    body = json.dumps(page_doc)
    board = json.dumps({"sport": "nba", "generated_from": "live", "date": DAY, "games": GAMES, "recommendations": [],
                        "most_likely": [], "player_stats": {}, "report_bets": [], "game_parlays": {"games": []}})
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                          service_workers="block", device_scale_factor=2 if shot else 1)
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)[:200]))
                page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem('qb_intro_v1',"
                                     " '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                for pat in ("**/api/board/nba.json*", "**/data/nba.json*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=board))
                for pat in ("**/data/over_under.json*", "**/api/board/over_under.json*"):
                    page.route(pat, lambda r: r.fulfill(status=200, content_type="application/json", body=body))
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nba#overunder", wait_until="load")
                page.wait_for_function("() => typeof switchView === 'function'", timeout=20000)
                page.wait_for_timeout(2500)
                checks(page)
                if shot:
                    page.screenshot(path=shot, full_page=False)
                assert not errors, errors
            finally:
                browser.close()
    finally:
        srv.shutdown()


def test_in_a_browser_the_page_draws_each_pick_and_every_line_on_a_phone():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return

    def checks(page):
        s = page.evaluate("""() => ({view: (document.querySelector('.view.active') || {}).id,
          cards: [...document.querySelectorAll('#overunder-body .ovu-card')].map((c) => [
            c.querySelector('.ovu-who b').textContent, c.querySelector('.ovu-side').textContent,
            c.querySelector('.ovu-line').textContent, c.querySelectorAll('.ovu-read.agree').length]),
          sw: [...document.querySelectorAll('#view-overunder .picks-switch .ps-btn')].map((b) => b.textContent.trim()),
          rows: new Set([...document.querySelectorAll('#view-overunder .picks-switch .ps-btn')]
            .map((b) => Math.round(b.getBoundingClientRect().top))).size,
          wide: document.documentElement.scrollWidth - innerWidth,
          tabs: [...document.querySelectorAll('#overunder-body [data-subtab]')].map((b) => b.dataset.subtab)})""")
        assert s["view"] == "view-overunder", s
        assert ["Jalen Brunson", "Over", "26.5", 5] in s["cards"], s["cards"]
        assert any(c[0] == "Josh Hart" and c[1] == "Under" for c in s["cards"]), s["cards"]
        assert s["sw"] == ["Most Likely", "Report Picks", "Best Parlays", "Over/Under"] and s["rows"] == 1, s
        assert s["wide"] <= 0, "nothing runs off a phone's screen"
        assert s["tabs"][:2] == ["picks", "lines"], s["tabs"]
        page.click('#overunder-body [data-subtab="lines"]')
        page.wait_for_timeout(300)
        lines = page.evaluate("""() => [...document.querySelectorAll('#overunder-body .ovu-row')]
          .filter((r) => r.offsetParent).map((r) => [r.querySelector('.ovu-row-who b').textContent,
          r.className.replace(/.*st-/, ''), r.querySelector('.ovu-row-call b').textContent])""")
        assert ["Mitchell Robinson", "held", "Over"] in lines and ["Jayson Tatum", "split", "Split"] in lines, lines
        page.click('#overunder-body [data-subtab="picks"]')
        page.wait_for_timeout(300)
    _browse(_page(), checks)


def test_in_a_browser_a_reader_without_a_plan_sees_how_many():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return

    def checks(page):
        s = page.evaluate("""() => ({cards: document.querySelectorAll('#overunder-body .ovu-card').length,
          lock: !!document.querySelector('#overunder-body .member-lock a[href="#paywall"]'),
          words: (document.querySelector('#overunder-body .member-lock p') || {}).textContent || ''})""")
        assert s["cards"] == 0 and s["lock"], s
        assert "picks on 9 player lines tonight in NBA" in s["words"], s["words"]
    _browse(gate.redact(_page(), "over_under.json"), checks)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
