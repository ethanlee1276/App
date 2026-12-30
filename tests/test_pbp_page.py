"""Click a live game, read its whole play-by-play.

Ethan, 2026-09-05: "You should be able to click on each live game and
see a deeper play by play." The data half (tests/test_pbp_files.py)
writes one file per live game; this is the page that reads it.

Source pins, because the page is a few dozen lines of a 30,000-line
file and the failure modes — a door that opens the wrong page, a hash
nobody routes, a timer that keeps polling after the reader has left, a
renderer that reaches for a text field the file does not carry — are
all things no unit renders. The row language is the card's own
(`playsHTML`), so the football, hoops and MLB row pins in their files
cover this page too.
"""

import re
from _app import styles_css  # noqa: E402  (styles.css and every room's own sheet)
import sys
from pathlib import Path
from _app import app_js  # noqa: E402  (app.js and the rooms it loads on first use)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

APP = app_js()
HTML = (ROOT / "web" / "index.html").read_text()
CSS = styles_css()


def _fn(name):
    i = APP.index(f"function {name}(")
    ends = [APP.find(m, i + 10) for m in ("\nfunction ", "\nasync function ", "\n/* ")]
    ends = [e for e in ends if e != -1] or [len(APP)]
    return APP[i:min(ends)]


def test_the_view_exists_and_is_a_detail_view():
    assert '<section class="view" id="view-pbp">' in HTML
    assert '<div id="pbp-body"></div>' in HTML
    assert '"game", "pbp", "tonight"' in APP, "pbp sits in VIEW_ORDER beside game"
    assert 'const DETAIL_VIEWS = ["prop", "game", "pbp"];' in APP


def test_the_switcher_renders_it_lights_live_and_writes_the_hash():
    i = APP.index('  if (name === "pbp") {')
    seg = APP[i:i + 500]
    assert "renderPbpPage();" in seg
    assert "`#pbp/${encodeURIComponent(state.pbp.league)}/${encodeURIComponent(state.pbp.event)}`" in seg
    assert "_landScroll(name, leaving);" in seg
    assert ': name === "pbp" ? "live" : name;' in APP, "the Live tab stays lit"


def test_both_hash_routers_open_it_and_a_bad_hash_falls_back_to_live():
    assert APP.count('if (h.startsWith("pbp/")) { openPbpHash(h.slice(4)); return; }') == 2, \
        "the hash is routed in both places game/ is"
    body = _fn("openPbpHash")
    assert 'switchView("live")' in body
    assert 'openPbp(parts[0], parts[1], "live")' in body, "a hash landing goes back to Live"


def test_the_page_is_redrawn_where_the_game_page_is():
    """Both dispatch sites the game page has — the data refresh and the
    sport switch — pinned by their neighbours, since the page's own
    refresh timer uses the same line a third time."""
    assert ('  if (state.view === "game") renderGamePage();\n'
            '  if (state.view === "prop") renderPropPage();\n'
            '  if (state.view === "pbp") renderPbpPage();\n') in APP
    assert ('  if (state.view === "game") renderGamePage();\n'
            '  if (state.view === "pbp") renderPbpPage();\n'
            '});') in APP


def test_a_live_or_final_card_opens_the_play_by_play_and_a_scheduled_one_does_not():
    card = _fn("liveCardHTML")
    assert '(lv.state === "live" || lv.state === "final") && (g.event_id || g.game_pk)' in card
    assert 'data-pbp="${escapeAttr(String(g.event_id || g.game_pk))}"' in card
    board = _fn("renderLiveBoard")
    assert "if (el.dataset.pbp) { openPbp(s, el.dataset.pbp); return; }" in board
    # The door comes BEFORE the sport-switch dance, which is for the game page.
    assert board.index("if (el.dataset.pbp)") < board.index("if (s !== state.sport)")


def test_it_reads_the_deep_file_and_nothing_else():
    body = _fn("renderPbpPage")
    assert "boardFetch(`data/pbp/${encodeURIComponent(league)}_${encodeURIComponent(event)}.json`" in body
    assert "await fetch(" not in body, "a bare fetch is one whose failure nobody counts"
    assert "paidFetch" not in body, "free file, no entitlement"
    for prose in ("p.text", "p.description", "shortDescription", "d.text"):
        assert prose not in body, prose


def test_rows_are_drawn_by_the_cards_own_renderer():
    """Football and hoops rows still come from the card's renderer; the
    rail moved into `pbpRailHTML` when the page went to the render
    (2026-09-05), and baseball's pitch rows have their own row function
    there (tests/test_pbp_render.py)."""
    body = _fn("pbpRailHTML")
    # The league rides along (2026-11-14): a finished college game has no
    # room to say it, and its halves are read off the league.
    # The clubs' short names and the sport's own words for a play ride too (21 November 2026: one page for every
    # sport, so the side list reads as the period cards beside it do — hockey's from the league's events).
    assert ("playsHTML({ plays: g.rows, home: d.home, away: d.away, home_abbr: d.home_abbr, away_abbr: d.away_abbr, league,\n"
            "                           room: pbpRoom(d, league), say: opt.say })") in body
    assert "pbpGroups(opt.plays ? { ...d, plays: opt.plays } : d)" in body, "a sport's own rows, when it has them"


def test_groups_are_the_way_each_sport_is_read_newest_first():
    body = _fn("pbpGroups")
    assert '(d.drives || []).slice().reverse()' in body, "football: newest drive first"
    assert '"SCORE"' in body and '"TURNOVER"' in body and '"IN PROGRESS"' in body
    assert "`${p.half || \"\"}${p.inning || \"\"}`" in body, "baseball: the card's own T6 label"
    assert "`OT${p.period - 4}`" in body, "hoops: OT past the fourth"
    assert "groups.forEach((g) => g.rows.reverse());" in body
    assert "return groups.reverse();" in body


def test_it_refreshes_while_live_and_stops_when_the_reader_leaves():
    body = _fn("renderPbpPage")
    # One clock for every sport's page: while the game is on, through the hour before it starts, and after the
    # scoreboard's final until the game's own file has it.
    assert 'if (lv.state === "live" || pbpStartsSoon(lv)) again();' in body and body.count("again();") == 4
    assert 'if (state.view === "pbp") renderPbpPage(true);' in body, "the timer checks the view before redrawing"
    assert 'if (state.view !== "pbp") return;' in body, "a fetch that lands after leaving draws nothing"
    assert "clearTimeout(_pbpTimer)" in body
    # Every five seconds since 2026-10-25 (tests/test_live_delay_budget.py
    # adds the whole delay up).
    assert "}, PBP_POLL_MS);" in body


def test_a_missing_file_says_why_and_offers_the_way_back():
    body = _fn("renderPbpPage")
    # A game past its live file asks the server's archive first
    # (engine/gamearchive, tests/test_every_game_has_a_page.py); only a game
    # the feed has nothing for reaches the empty state.
    assert "const got = await pbpArchived(league, event);" in body
    assert "No play-by-play for this game yet" in body
    # The way back is wherever the reader came from (pinned in
    # tests/test_pbp_doors.py); here, only that the page offers one.
    assert "const way = pbpBack();" in body and "switchView(way.view)" in body


def test_the_header_names_the_teams_in_the_leagues_own_vocabulary():
    page = _fn("renderPbpPage")
    assert "host.innerHTML = gpPageHTML(" in page and "${pbpBoardHTML(d, league, at, {" in APP, "the page's header is the scoreboard"
    body = _fn("pbpBoardHTML")
    assert "teamMarkIn(league, abbr, 56)" in body, "the basketball board's crest size"
    assert "teamNameIn(league, abbr)" in body
    names = _fn("pbpSideNames")
    assert "return { big: t.nick || full," in names, "a pro club by its nickname"
    assert 'name.endsWith(` ${t.nick}`) ? name.slice(0, -t.nick.length - 1) : (t.loc || "")' in names, \
        "under its city: the full name before the nickname"
    assert "big: school || full" in names, "a college by its school"


def test_the_styles_exist():
    """Every class the page emits has to be a class the stylesheet knows,
    and the check has to name the classes the page emits TODAY. This test
    pinned .pbp-head and .pbp-score for a day after the hero replaced them:
    the rules were still in the stylesheet, so the test stayed green while
    guarding markup that no longer existed — a test can only pin what it is
    told to look for, so tell it the header the renderer actually writes."""
    for cls in (".pbp-hero", ".pbp-sb-side", ".pbp-sb-pts", ".pbp-sb-mid", ".pbp-sb-side.home",
                ".pbp-sb-nick", ".pbp-sb-rec", ".pbp-group-head", ".pbp-tag.turnover"):
        assert cls in CSS, cls


def test_the_retired_header_left_no_rules_behind():
    """The other half of the same lesson. .pbp-head and .pbp-score styled
    the header renderPbpPage wrote on 2026-09-05 morning; the hero replaced
    it that afternoon and the rules stayed. Dead CSS is not inert — it is
    the first thing somebody edits when the header looks wrong, and it will
    never change anything on the screen."""
    body = _fn("renderPbpPage") + _fn("pbpBoardHTML")
    # Comments stripped first: the note recording the removal names the
    # classes, and a note is not a rule. Matched as whole class tokens so
    # a future .pbp-headline is not read as .pbp-head coming back.
    # The second row is the hero the scoreboard replaced on 2026-10-27.
    rules = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    for cls in ("pbp-head", "pbp-score", "pbp-home", "pbp-at",
                "pbp-hero-side", "pbp-hero-score", "pbp-hero-mid", "pbp-hero-home", "pbp-hero-rec",
                "pbp-hero-tv", "pbp-nm-full", "pbp-nm-nick"):
        edge = re.compile(re.escape(cls) + r"(?![\w-])")
        assert not edge.search(body), f"{cls} is back in the markup; restore its CSS"
        assert not edge.search(rules), f".{cls} styles nothing"


if __name__ == "__main__":
    fails = ran = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except AssertionError as exc:
                fails += 1
                print(f"  FAIL {name}: {exc}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
