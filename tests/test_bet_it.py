"""Bet it: every pick carries the book's own bet-slip link (engine/betlinks),
and the Discord page shows what the site posts by itself.

Ethan, 2026-10-06: "build the bet it button and the discord page too."
Fixtures only; no network, nothing written outside a temp directory.

Run directly: `python3 tests/test_bet_it.py`
"""
import json
from _app import styles_css  # noqa: E402  (styles.css and every room's own sheet)
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import betlinks as B                               # noqa: E402
from _app import app_js  # noqa: E402  (app.js and the rooms it loads on first use)

ROOT = Path(__file__).resolve().parents[1]
DK = "https://sportsbook.draftkings.com/event/1?outcomes="
MGM = "https://sports.{state}.betmgm.com/en/sports?options="


def _o(name, price, link=None, point=None, desc=None):
    o = {"name": name, "price": price}
    if point is not None:
        o["point"] = point
    if desc:
        o["description"] = desc
    if link:
        o["link"] = link
    return o


def _event():
    return {
        "id": "ev1", "commence_time": "2026-10-11T17:00:00Z",
        "home_team": "Buffalo Bills", "away_team": "Los Angeles Chargers",
        "bookmakers": [
            {"key": "draftkings", "link": "https://sportsbook.draftkings.com/event/1",
             "markets": [
                 {"key": "player_pass_yds", "link": "https://sportsbook.draftkings.com/event/1?cat=pass",
                  "outcomes": [_o("Over", -110, DK + "allen-o", 249.5, "Josh Allen"),
                               _o("Under", -110, DK + "allen-u", 249.5, "Josh Allen")]},
                 {"key": "player_rush_yds_alternate",
                  "outcomes": [_o("Over", -180, DK + "cook-60", 60.5, "James Cook")]},
                 {"key": "player_anytime_td",
                  "outcomes": [_o("Yes", 450, DK + "coleman-td", None, "Keon Coleman")]},
                 {"key": "spreads",
                  "outcomes": [_o("Buffalo Bills", -110, DK + "buf-6.5", -6.5),
                               _o("Los Angeles Chargers", -110, DK + "lac+6.5", 6.5)]},
                 {"key": "totals",
                  "outcomes": [_o("Over", -105, DK + "o47.5", 47.5), _o("Under", -115, DK + "u47.5", 47.5)]},
             ]},
            {"key": "fanduel", "link": "https://sportsbook.fanduel.com/event/1",
             "markets": [{"key": "player_pass_yds", "outcomes": [
                 _o("Over", 100, "https://sportsbook.fanduel.com/addToBetslip?id=allen-o", 249.5, "Josh Allen")]}]},
            {"key": "pinnacle", "link": "https://www.pinnacle.com/e/1",
             "markets": [{"key": "player_pass_yds", "outcomes": [
                 _o("Over", 105, "https://www.pinnacle.com/allen-o", 249.5, "Josh Allen")]}]},
            {"key": "betmgm", "link": "https://sports.{state}.betmgm.com/en/sports/events/1",
             "markets": [
                 {"key": "h2h", "outcomes": [_o("Buffalo Bills", -300, MGM + "buf-ml"),
                                             _o("Los Angeles Chargers", 240, MGM + "lac-ml")]},
                 {"key": "player_receptions", "outcomes": [_o("Over", -120, None, 3.5, "Khalil Shakir")]},
             ]},
        ]}


def _banked(tmp, cache_name="odds_event_nfl_ev1_abcd1234.json", now=None):
    body = json.dumps(_event())
    out = B.bank(body, cache_name, cache_dir=tmp, now=now)
    return body, out


def _board():
    allen = {"player": "Josh Allen", "market": "pass_yds", "side": "OVER", "line": 249.5, "odds": -110,
             "book": "DraftKings", "team": "BUF", "opponent": "LAC",
             "all_lines": [{"book": "DraftKings", "line": 249.5, "over_odds": -110, "under_odds": -110},
                           {"book": "FanDuel", "line": 249.5, "over_odds": 100, "under_odds": -120}]}
    return {
        "recommendations": [dict(allen),
                            {"player": "James Cook", "market": "rush_yds", "side": "OVER", "line": 60.5,
                             "odds": -180, "book": "DraftKings", "team": "BUF", "opponent": "LAC"},
                            {"player": "Khalil Shakir", "market": "receptions", "side": "OVER", "line": 3.5,
                             "odds": -120, "book": "BetMGM", "team": "BUF", "opponent": "LAC"},
                            {"player": "Nobody", "market": "receptions", "side": "OVER", "line": 3.5,
                             "odds": -120, "book": "Fliff", "team": "BUF", "opponent": "LAC"}],
        "long_shots": [{"player": "Keon Coleman", "market": "anytime_td", "side": "YES", "line": 0.5,
                        "odds": 450, "book": "DraftKings", "team": "BUF", "opponent": "LAC"}],
        "game_bets": [{"bet_type": "spread", "market": "spread", "team": "BUF", "line": -6.5, "odds": -110,
                       "book": "DraftKings", "home": "BUF", "away": "LAC", "pick_label": "BUF -6.5"},
                      {"bet_type": "total", "market": "total", "side": "Over", "line": 47.5, "odds": -105,
                       "book": "DraftKings", "home": "BUF", "away": "LAC", "pick_label": "Over 47.5"},
                      {"bet_type": "moneyline", "market": "moneyline", "team": "BUF", "line": 0, "odds": -300,
                       "book": "BetMGM", "home": "BUF", "away": "LAC", "pick_label": "BUF ML"}],
        "pick_of_the_day": {"date": "2026-10-11", "pick": dict(allen)},
        "player_stats": {"Josh Allen": {"book": "DraftKings", "odds": -110, "player": "x", "market": "y", "side": "z"}},
    }


def test_the_links_leave_the_paid_cache_for_their_own_small_file():
    tmp = Path(tempfile.mkdtemp())
    body, out = _banked(tmp)
    assert '"link"' in body and '"link"' not in out, "the odds cache keeps the body WITHOUT the links"
    back = json.loads(out)
    assert back["bookmakers"][0]["markets"][0]["outcomes"][0]["price"] == -110, "prices untouched"
    # In their own folder since 14 December 2026, not beside the paid files (betlinks.SIDE_DIR).
    side = tmp / "betlinks" / "betlinks_event_nfl_ev1_abcd1234.json"
    assert side.exists() and not (tmp / side.name).exists()
    ev = json.loads(side.read_text())["events"]["ev1"]
    assert ev["slip"]["draftkings|player_pass_yds|josh allen|over|249.5"] == DK + "allen-o"
    assert ev["slip"]["draftkings|player_anytime_td|keon coleman|yes|"] == DK + "coleman-td"
    assert ev["slip"]["draftkings|totals|los angeles chargers@buffalo bills|over|47.5"] == DK + "o47.5"
    assert ev["page"]["draftkings"].endswith("/event/1")
    # A body with no links, or that is not ours, comes back exactly as it went in.
    plain = json.dumps({"id": "x", "bookmakers": []})
    assert B.bank(plain, "odds_event_nfl_x_1.json", cache_dir=tmp) == plain
    assert B.bank("not json", "odds_event_nfl_x_1.json", cache_dir=tmp) == "not json"
    assert B.bank(body, "odds_budget.json", cache_dir=tmp) == body


def test_old_link_files_are_pruned_and_never_read():
    tmp = Path(tempfile.mkdtemp())
    _banked(tmp)
    old = tmp / "betlinks" / "betlinks_event_nfl_old_1.json"
    old.write_text(json.dumps({"events": {"old": {"slip": {"x": "https://x"}, "page": {}}}}))
    stale = time.time() - B.KEEP_S - 60
    os.utime(old, (stale, stale))
    assert "old" not in B.load("nfl", cache_dir=tmp)
    assert B.prune(tmp) == 1 and not old.exists()
    assert B.load("nba", cache_dir=tmp) == {}, "another league's links are not this one's"


def test_a_read_of_the_bank_says_where_its_seconds_went():
    """25 November 2026: "bet link files" was 13.7 of college basketball's publishing seconds, and nothing said
    whether listing the folder or reading the files was it. A read keeps both, with the files and megabytes."""
    tmp = Path(tempfile.mkdtemp())
    _banked(tmp)
    B.LAST.clear()
    B._MEMO.clear()
    B.load("nfl", cache_dir=tmp)
    assert {"scan_s", "read_s", "files", "mb", "parsed"} <= set(B.LAST), B.LAST
    assert B.LAST["files"] >= 1 and B.LAST["parsed"] == B.LAST["files"] and B.LAST["mb"] >= 0
    B.load("nfl", cache_dir=tmp)
    assert B.LAST["parsed"] == 0, "a file the process has read and that has not changed is not read again"
    src = (ROOT / "engine" / "gate.py").read_text(encoding="utf-8")
    assert 'took["bet link scan"]' in src and 'took["bet link read"]' in src


def test_every_kind_of_pick_gets_its_own_slip():
    tmp = Path(tempfile.mkdtemp())
    _banked(tmp)
    board = _board()
    n = B.stamp(board, "recommendations.json", env={}, cache_dir=tmp)
    rec = board["recommendations"]
    assert rec[0]["bet_link"] == DK + "allen-o" and rec[0]["bet_link_kind"] == "slip"
    assert rec[1]["bet_link"] == DK + "cook-60", "a Most Likely rung on the alternate ladder"
    assert board["long_shots"][0]["bet_link"] == DK + "coleman-td", "anytime TD: Yes, no line on the book"
    gb = board["game_bets"]
    assert gb[0]["bet_link"] == DK + "buf-6.5", "the team's own spread number"
    assert gb[1]["bet_link"] == DK + "o47.5", "the total, matched to its game"
    assert gb[2]["bet_link"] == "https://sports.mi.betmgm.com/en/sports?options=buf-ml", "{state} → mi"
    assert board["pick_of_the_day"]["pick"]["bet_link"] == DK + "allen-o"
    assert n == 9, "every pick with a slip or its game's pages, the Fliff row included"


def test_a_stamp_names_each_team_and_player_once_and_times_its_files():
    """THE NAMES, ONCE A PROCESS (2026-11-09). The NFL publish spent 7.1 of
    its 11.1 seconds stamping links at 03:20 on 9 November, every pick row
    asking the same few hundred names to be normalised against every banked
    game; they are kept now, and give the same answers. And a stamp that
    reads the banked files says how long (gate.publish reports it apart)."""
    from engine.sources.oddsapi import normalize_name
    for text in ("Amon-Ra St. Brown", "Ronald Acu\u00f1a Jr.", "A\u2019ja Wilson", "", "BUF", "Buffalo Bills"):
        assert B.norm(text) == normalize_name(text), text
        assert B.norm(text) == normalize_name(text), "asked again, the same"
    assert B.norm(None) == "" and B.norm(12) == normalize_name("12")
    assert B._names_for("BUF", "nfl") == {"buf", "buffalo bills"}, B._names_for("BUF", "nfl")
    assert B._names_for(" buf ", "nfl") == B._names_for("BUF", "nfl")
    assert B._names_for(None, "nfl") == frozenset() == B._names_for("  ", "nfl")
    tmp = Path(tempfile.mkdtemp())
    _banked(tmp)
    B.LAST.clear()
    board = _board()
    n = B.stamp(board, "recommendations.json", env={}, cache_dir=tmp)
    assert n == 9 and B.LAST.get("load_s", -1) >= 0, B.LAST
    again = _board()
    assert B.stamp(again, "recommendations.json", env={}, cache_dir=tmp) == n and again == board, \
        "the same links, asked twice in one process"


def test_the_box_lists_every_book_with_the_bet_own_book_first_then_best_price():
    """Ethan, 2026-10-06: "a box that shows all the different sports books …
    so it doesn't just send someone to one specific sportsbook"."""
    tmp = Path(tempfile.mkdtemp())
    _banked(tmp)
    board = _board()
    B.stamp(board, "recommendations.json", env={}, cache_dir=tmp)
    allen = board["recommendations"][0]
    assert allen["bet_links"] == [["DraftKings", DK + "allen-o", -110],
                                  ["FanDuel", "https://sportsbook.fanduel.com/addToBetslip?id=allen-o", 100]]
    assert all(t != "Pinnacle" for t, _, _ in allen["bet_links"]), "no US action, never offered"
    # The game's page at every book, once on the board; the row points at it.
    nobody = board["recommendations"][3]
    assert nobody["bet_ev"] == "ev1" and "bet_link" not in nobody
    pages = dict(board["bet_pages"]["ev1"])
    assert set(pages) == {"DraftKings", "FanDuel", "BetMGM"}
    assert pages["BetMGM"] == "https://sports.mi.betmgm.com/en/sports/events/1"


def test_no_outcome_link_falls_back_to_the_game_page_and_no_book_means_no_button():
    tmp = Path(tempfile.mkdtemp())
    _banked(tmp)
    board = _board()
    B.stamp(board, "recommendations.json", env={"QB_BET_STATE": "NJ"}, cache_dir=tmp)
    shakir, nobody = board["recommendations"][2], board["recommendations"][3]
    assert shakir["bet_link_kind"] == "page" and shakir["bet_link"] == "https://sports.nj.betmgm.com/en/sports/events/1"
    assert "bet_link" not in nobody, "a book with nothing banked gets no button"
    assert "bet_link" not in board["player_stats"]["Josh Allen"], "stats are not picks"


def test_a_wrong_line_or_side_is_never_linked_to_a_neighbour():
    tmp = Path(tempfile.mkdtemp())
    _banked(tmp)
    board = {"recommendations": [
        {"player": "Josh Allen", "market": "pass_yds", "side": "OVER", "line": 250.5, "odds": -110,
         "book": "DraftKings", "team": "BUF", "opponent": "LAC"},
        {"player": "Josh Allen", "market": "pass_yds", "side": "UNDER", "line": 249.5, "odds": -110,
         "book": "DraftKings", "team": "BUF", "opponent": "LAC"}],
        "game_bets": [{"bet_type": "spread", "market": "spread", "team": "LAC", "line": -6.5, "odds": -110,
                       "book": "DraftKings", "home": "BUF", "away": "LAC"}]}
    B.stamp(board, "recommendations.json", env={}, cache_dir=tmp)
    a, b = board["recommendations"]
    assert a["bet_link_kind"] == "page", "250.5 is not on the book's slip: the game, not the 249.5"
    assert b["bet_link"] == DK + "allen-u"
    assert board["game_bets"][0]["bet_link_kind"] == "page", "LAC -6.5 is not LAC +6.5"


def test_the_switch_and_the_boards_it_touches():
    tmp = Path(tempfile.mkdtemp())
    _banked(tmp)
    board = _board()
    assert B.stamp(board, "recommendations.json", env={"QB_BET_LINKS": "0"}, cache_dir=tmp) == 0
    assert B.stamp(board, "record.json", env={}, cache_dir=tmp) == 0
    assert B.stamp(board, "nba.json", env={}, cache_dir=tmp) == 0, "the NFL's links never land on the NBA board"
    assert "bet_link" not in json.dumps(board)


def test_the_paywall_strips_the_link_with_the_pick():
    from engine import gate
    tmp = Path(tempfile.mkdtemp())
    _banked(tmp)
    board = _board()
    board["games"] = [{"home": "BUF", "away": "LAC"}]
    B.stamp(board, "recommendations.json", env={}, cache_dir=tmp)
    keep = os.environ.get(gate.ENV_ENABLED)
    os.environ[gate.ENV_ENABLED] = "1"
    try:
        public = gate.redact(board, "recommendations.json")
    finally:
        if keep is None:
            os.environ.pop(gate.ENV_ENABLED, None)
        else:
            os.environ[gate.ENV_ENABLED] = keep
    # Every paid row loses its link with the row; the Pick of the Day, which
    # is free since 2026-10-30, keeps its own — it is what its Bet it opens.
    free = public.pop("pick_of_the_day")
    assert "bet_link" not in json.dumps(public) and public.get("games")
    assert free["pick"]["player"] == "Josh Allen" and free["pick"].get("bet_links")


def test_the_odds_request_asks_for_links_and_banks_them():
    src = (ROOT / "engine" / "sources" / "oddsapi.py").read_text()
    assert src.count("_ask_for_links(params)") == 2, "both the board pull and the event pull"
    i = src.index('if "includeLinks=true" in url:')
    assert src.index("betlinks.bank(body, cache_name, cache_dir=CACHE_DIR)") < src.index("path.write_text(body)", i)
    fut = src[src.index("def fetch_outrights"):src.index("def parse_outrights")]
    assert "_ask_for_links" not in fut, "the futures request stays one market, one region, nothing else"
    gate_src = (ROOT / "engine" / "gate.py").read_text()
    pub = gate_src[gate_src.index("def publish("):gate_src.index("def served_sidecar")]
    assert pub.index("betlinks.stamp(payload, label)") < pub.index("would_downgrade(payload, full, label)")
    from engine.maintenance import PRUNABLE_CACHE_PREFIXES
    assert "betlinks_" in PRUNABLE_CACHE_PREFIXES


def test_the_page_draws_the_button_safely_where_the_picks_are():
    js = app_js()
    fn = js[js.index("function bookTileHTML("):js.index("function escapeHtml(")]   # the tile, then Bet it
    assert 'href="${safeHref(url)}"' in fn and 'rel="noopener noreferrer nofollow"' in fn and 'target="_blank"' in fn
    assert "1-800-GAMBLER" in fn and "bet_links" in fn and "bet_pages" in fn, "every book, not one"
    assert 'window.addEventListener("click"' in fn and "stopPropagation" in fn, "a tap in the box never opens the card"
    # game-line cards, Edge rows, Most Likely cards (the Over / Under page's side-by-side props cards carried one
    # until the board left the page on 8 December 2026; its picks carry their own, js/overunder.js "ovu-betit")
    assert js.count('betItHTML(r, "mini")') >= 3, "game-line cards, Edge rows, Most Likely cards"
    assert '"ovu-betit")' in js, "every Over / Under pick a door to the books"
    for where in ('betItHTML(lk || r, "btn primary")',          # the pick page
                  '${obPriceHTML(r)}${betItHTML(r, "mini")}',     # Most Likely cards
                  'betItHTML(pick, "btn primary hd-betit")'):    # the Pick of the Day
        assert where in js, where
    # the Edge row, up to the Over / Under page's note that follows it
    edge = js[js.index("function edgeRowHTML("):js.index("OVER / UNDER — THE ONE PAGE")]
    assert 'betItHTML(r, "mini")' in edge
    assert js.count("bet_link: r.bet_link") + js.count("bet_link: b.bet_link") == 2


def test_the_box_is_a_sheet_of_book_tiles_with_every_colour_set():
    """Ethan, 2026-10-07, from their phone, at a black panel with one price in
    it: "It should be showing a box with the Score Bets logo, FanDuel's
    logo … all the sportsbooks logos that we offer. The click button to
    take you to that sportsbook and bet the bet."

    The black panel: the first box was a dropdown that INHERITED its text
    colour, and the pick page's gold button handed it ink. So the sheet
    lives on its own layer at the end of <body>, sets every colour, and
    draws a tile per book — mark, name, price — from a <template> the card
    rendered beside the button."""
    js = app_js()
    fn = js[js.index("const BOOKS = {"):js.index("function escapeHtml(")]
    assert '<template class="betit-tpl">' in fn and 'class="bk-tile"' in fn and "bookMarkHTML(title)" in fn
    assert 'document.body.appendChild(host)' in fn and 'role="dialog"' in fn, "its own layer, not the card's"
    assert "<details" not in fn and "<summary" not in fn, "the dropdown is gone"
    # Every book the odds feed can name has a mark; the sharp reference never shows.
    from engine.sources.oddsapi import BOOK_TITLES, SHARP_BOOKS
    import re
    keys = set(re.findall(r"^  ([a-z0-9]+): \[", fn, re.M))
    alias = dict(re.findall(r"(\w+): \"(\w+)\"", fn[fn.index("const BOOK_ALIAS"):fn.index("let _bookLogos")]))
    norm = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    names = {norm(BOOKS_NAME) for BOOKS_NAME in re.findall(r"^  [a-z0-9]+: \[\"([^\"]+)\"", fn, re.M)}
    for k, title in BOOK_TITLES.items():
        if k in SHARP_BOOKS:
            continue
        n = norm(title)
        assert n in names or alias.get(n) in keys or alias.get(norm(k)) in keys or norm(k) in keys, f"no mark for {title}"
    assert "pinnacle" not in keys
    # Icons come off the manifest the box writes, so a missing file is never a 404 per book per open.
    assert 'fetch("img/books/manifest.json"' in fn and 'data-onerr="remove"' in fn
    # The best price is tagged, and the book you took last time goes first.
    assert "Best price" in fn and "Your book" in fn and 'localStorage.setItem(BET_BOOK_KEY' in fn
    css = styles_css()
    sheet = css[css.index(".betit-sheet {"):css.index("body.betit-open")]
    assert "#betit-sheet" not in css, "a class, not an id: the Most Likely block forbids a #"
    assert "color: var(--text)" in sheet[:sheet.index(".betit-x {")], "the panel sets its own text colour"
    assert ".bk-tile {" in sheet and "color: var(--text)" in sheet[sheet.index(".bk-tile {"):sheet.index(".bk-tile:hover")]
    assert "z-index: 70" in sheet and "position: fixed" in sheet
    assert "@media (max-width: 760px)" in css[css.index(".betit-fine {"):css.index(".dc-feed {")], "a bottom sheet on a phone"


def test_every_pick_of_the_day_has_the_button_and_the_sheet_always_opens():
    """Ethan, 2026-10-07, circling the MLB Pick of the Day on Home: "all
    pick of the days should also have a 'bet it' button with the same
    boxes with the sports books."

    The home card had no button at all; the deck's hero had one that
    drew nothing when the pick carried no slip link (a total priced at
    ProphetX, say). So the home card gets the button, and the sheet
    always opens for a priced bet: slip links when the board has them,
    and under "Key it in at" every book's front door, the book that
    priced the pick first and tagged. Only an unpriced row has no button."""
    js = app_js()
    fn = js[js.index("function betItHTML("):js.index("function betItOpen(")]
    assert 'if (!slips.length && !pages.length && r.odds == null) return "";' in fn
    assert "bookHomeTilesHTML([...slips, ...pages].map((x) => bookKey(x[0])), r.book_name || r.book)" in fn
    assert "Key it in at" in fn and "Or key it in at" in fn
    doors = js[js.index("function bookHomeTilesHTML(skip, first)"):js.index("function betItHTML(")]
    assert '"Priced here"' in doors
    at = js.index('<div class="card potd-hero"')
    home = js[at:js.index('<div id="potd-top-pick"', at)]
    assert 'betItHTML(pick, "btn primary potd-betit")' in home, "the Home card"
    assert 'betItHTML(pick, "btn primary hd-betit")' in js, "the deck's hero"


def test_the_whole_bar_opens_the_sheet_not_just_the_word():
    """Ethan, 2026-10-07, a screenshot of the MLB Pick of the Day's gold
    bar: "Fix how you have to click here [where] it says bet it. We should
    be able to click this full bar and it pulls up the menu."

    The box is what's drawn as the button (`btn primary` on the box) but
    the <button> inside was only as big as its word, and the handler only
    listened to the button: measured, 2 of 27 points across the Home bar
    opened the sheet (8 of 27 on the Picks hero, 6 of 27 on the pick
    page's strip cell). Now the word's hit area covers its box, the
    handler takes a tap on the box itself as well, the focus ring goes
    round the bar, and the Home bar centres its word. The small chips
    (.mini) are outlined pills that are their whole button, so the card
    around a chip still opens the card: no stretched area there."""
    css = styles_css()
    assert ".betit-box.btn { position: relative; }" in css
    assert '.betit-box.btn .betit::after { content: ""; position: absolute; inset: 0; }' in css
    assert ".betit-box.btn:has(.betit:focus-visible) { outline: var(--focus-w) solid var(--brand);" in css
    assert ".potd-hero .potd-betit { margin-top: 10px; display: flex; justify-content: center; }" in css
    # On a touch screen alone the small chip answers 12 px past itself (28 December 2026); the card round it still opens
    # the card.
    reach = css.index(".betit-box.mini .betit::after")
    assert css.count(".betit-box.mini .betit::after") == 1 and "inset: -12px -6px" in css[reach:reach + 90]
    assert css.rindex("@media (", 0, reach) == css.rindex("@media (pointer: coarse) {", 0, reach)
    assert ".betit-box::after" not in css
    js = app_js()
    at = js.index("function betItClose(")
    handler = js[js.index('window.addEventListener("click", (e) => {', at):js.index("function escapeHtml(")]
    assert 't.closest(".betit-box .betit") || t.closest(".betit-box.btn")' in handler


def test_the_discord_page_shows_what_the_site_posts_and_nothing_private():
    js = app_js()
    page = js[js.index("const DISCORD_FEED"):js.index("function dcFirstStop(")]
    assert 'boardFetch("data/community.json"' in js
    for ch in ("record", "picks", "anchors"):
        assert f'["{ch}",' in page
    assert "${dcFeedHTML(feed)}" in page and "webhook" not in page.split("*/", 1)[1].lower()
    assert '["The Discord",' in js and '"discord"]' in js


def test_the_feed_writes_only_the_public_posts_for_the_page():
    import datetime as dt
    from engine import discordfeed as D
    from engine import ledger
    d = Path(tempfile.mkdtemp())
    conn = ledger.connect(d / "ledger.db")
    conn.execute("INSERT INTO bets (ts, sport, date, player, market, side, line, book, odds, hit_prob, status, "
                 "pnl_units, category, game_day) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 ("2026-10-12T12:00:00", "nfl", "2026-10-12", "Josh Allen", "pass_yds", "OVER", 249.5,
                  "DraftKings", -110, 0.62, "won", 0.91, "likely_live", "2026-10-12"))
    conn.commit()
    env = {"QB_DISCORD_RECORD_WEBHOOK": "https://discord.test/api/webhooks/1/SECRET-RECORD",
           "QB_DISCORD_PICKS_WEBHOOK": "https://discord.test/api/webhooks/2/SECRET-PICKS",
           "QB_DISCORD_SPORTS": "nfl"}
    sent = []
    now = dt.datetime(2026, 10, 13, 15, 0, tzinfo=dt.timezone.utc)
    board = {"games": [{"home": "BUF", "away": "LAC", "date": "2026-10-13"}],
             "pick_of_the_day": {"date": "2026-10-13", "pick": {"player": "Josh Allen", "market": "pass_yds",
                                 "side": "OVER", "line": 249.5, "odds": -110}, "verdict": {"bet": True}}}
    D.run(conn, now, env=env, boards={"nfl": board}, post_fn=lambda u, t: sent.append(u) or True,
          state_path=d / "s.json", community_path=d / "community.json")
    out = json.loads((d / "community.json").read_text())
    text = json.dumps(out)
    assert "SECRET" not in text and "discord.test" not in text, "never a webhook URL"
    assert out["channels"] == {"record": True, "picks": True, "anchors": False}
    kinds = [p["kind"] for p in out["posts"]]
    assert "record" in kinds and "potd" not in kinds and "board" not in kinds, "#picks stays in #picks"
    assert "Pick of the Day" not in text
    # A run with its own state and no community path writes no site copy at all.
    d2 = Path(tempfile.mkdtemp())
    before = D.COMMUNITY.stat().st_mtime if D.COMMUNITY.exists() else None
    D.run(conn, now, env=env, boards={}, post_fn=lambda u, t: True, state_path=d2 / "s.json")
    assert not (d2 / "community.json").exists()
    assert (D.COMMUNITY.stat().st_mtime if D.COMMUNITY.exists() else None) == before, "the site's copy untouched"


def test_the_props_report_tells_game_lines_from_player_props():
    """Ethan's first run banked 29 games × 6 game-line links and no prop;
    --props counts only the player-prop keys, and names the books."""
    tmp = Path(tempfile.mkdtemp())
    (tmp / "betlinks_event_nfl_e1_x.json").write_text(json.dumps({"sport": "nfl", "events": {"e1": {"slip": {
        "fanduel|player_reception_yds|amon ra st brown|over|64.5": "https://a",
        "draftkings|h2h|detroit lions||": "https://b"}, "page": {}}}}))
    lines = B.props_report("nfl", cache_dir=tmp)
    assert "1 per-game link file" in lines[0] and "0 per-game odds file" in lines[0]
    assert lines[1].strip() == "player-prop slip links banked: 1 at fanduel"
    empty = B.props_report("nfl", cache_dir=Path(tempfile.mkdtemp()))
    assert "newest none" in empty[0] and empty[1].strip() == "player-prop slip links banked: 0"



def test_a_board_with_nothing_to_link_reads_no_bank():
    """THE TUESDAY BOARD (2026-11-10). The NFL build spent 3.2 of its 4.8
    publishing seconds at 03:18 on 10 November reading three days of banked
    links for a board with no pick, no game bet and no long shot on it. The
    rows are gathered first now: a board without one reads nothing and comes
    back exactly as it went in; a board with picks reads the bank once and
    is stamped as before."""
    import copy
    tmp = Path(tempfile.mkdtemp())
    _banked(tmp)
    real, asked = B.load, []
    B.load = lambda *a, **k: (asked.append(a[0] if a else k.get("sport")), real(*a, **k))[1]
    try:
        empty = {"recommendations": [], "game_bets": [], "long_shots": [], "most_likely": [],
                 "games": [{"home": "BUF", "away": "LAC", "book": "DraftKings", "odds": -110,
                            "market": "spread"}],
                 "player_stats": {"Josh Allen": {"book": "DraftKings", "odds": -110, "player": "x",
                                                 "market": "y", "side": "z"}}}
        before = copy.deepcopy(empty)
        B.LAST.clear()
        assert B.stamp(empty, "recommendations.json", env={}, cache_dir=tmp) == 0
        assert asked == [] and B.LAST == {"load_s": 0.0}, (asked, B.LAST)
        assert empty == before, "no row, no change: not even bet_pages"
        board = _board()
        n = B.stamp(board, "recommendations.json", env={}, cache_dir=tmp)
        assert asked == ["nfl"] and n == 9 and B.LAST["load_s"] >= 0.0, (asked, n)
        assert board["recommendations"][0]["bet_link"] == DK + "allen-o" and board.get("bet_pages")
    finally:
        B.load = real


if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in fns:
        fn()
        print(f"  ok  {name}")
    print(f"\n{len(fns)} tests passed.")
