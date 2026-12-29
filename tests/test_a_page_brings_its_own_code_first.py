#!/usr/bin/env python3
"""A PAGE'S OWN CODE COMES WITH THE PAGE (29 December 2026).

Measured on a phone-sized page over slow 4G with a processor four times slower: a link to Fantasy, the crypto page or
an account drew its first real content 8.3 to 8.9 seconds in. The page's own file was asked for only once app.js had
run, and then shared the line with a league's board (314 KB in its two copies), the record and the injury report, which
none of those pages reads first. js/boot.js now asks for the page's file with the page, and the pages that read no
board have the line to themselves until they have drawn (app.js boardAfterFeed).

Held here, on the page's own code: the two lists name real pages and the very files app.js opens them with; a link asks
for the right things and nothing else; a page that needs no board tells the waiting board when it has drawn, drawn or
failed; and the pictures on Zeno's page say their size (they pushed the page 0.24 as they landed).
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
WEB = ROOT / "web"
APP = (WEB / "js" / "app.js").read_text()
BOOT = (WEB / "js" / "boot.js").read_text()
HTML = (WEB / "index.html").read_text()


def _early():
    return BOOT[BOOT.index("var QB_EARLY_BOARD = null;"):]


def _names(which):
    body = re.search(r"var %s = \{(.*?)\};" % which, BOOT, re.S).group(1)
    return dict(re.findall(r'(\w+): "(\w+)"', body))


def _node(src):
    r = subprocess.run(["node", "-e", src], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_the_lists_name_real_pages_and_the_files_that_draw_them():
    free, room = _names("FREE"), _names("ROOM")
    assert len(free) >= 12 and len(room) >= 9 and not set(free) & set(room), (free, room)
    opened = set(re.findall(r'roomCall\(\w+, "\w+", "js/(\w+)\.js", "css/(\w+)\.css"', APP))
    for page, name in {**free, **room}.items():
        assert f'id="view-{page}"' in HTML or page == "player", page
        assert (name, name) in opened, (page, name, "not a file app.js opens a page with")
        own = re.search(r'roomCall\(\w+, "render%s", "js/(\w+)\.js"' % page, APP, re.I)      # renderRace draws "race", ...
        assert not own or own.group(1) == name, (page, name, "the page is drawn by js/%s.js" % (own and own.group(1)))
        assert (WEB / "js" / f"{name}.js").is_file() and (WEB / "css" / f"{name}.css").is_file(), name


def _ask(hash_, search="?sport=nfl", wall=False):
    return _node("""
const window = { fetch: 1 }, asks = [], links = [];
if (WALL) window.QB_ROOM_FIRST = 1;
const location = { hash: HASH, search: SEARCH, pathname: "/" }, localStorage = { getItem: () => null };
const document = { createElement: () => ({}), head: { appendChild: (l) => links.push(l.href) } };
const fetch = (u) => { asks.push(u); return Promise.resolve({}); };
EARLY
console.log(JSON.stringify({ asks, links, first: !!window.QB_ROOM_FIRST }));
""".replace("WALL", json.dumps(wall)).replace("HASH", json.dumps(hash_)).replace("SEARCH", json.dumps(search)).replace("EARLY", _early()))


def test_a_link_asks_for_its_page_and_no_board_it_does_not_read():
    board = ["/api/board/recommendations_picks.json"]
    for page, name in _names("FREE").items():
        assert _ask("#" + page) == {"asks": [], "links": [f"js/{name}.js", f"css/{name}.css"], "first": True}, page
    assert _ask("#crypto/bitcoin")["links"] == ["js/crypto.js", "css/crypto.css"]
    for page, name in _names("ROOM").items():
        assert _ask(f"#{page}/nfl/x") == {"asks": board, "links": [f"js/{name}.js", f"css/{name}.css"], "first": False}, page
    for plain in ("", "#recommended", "#likely", "#live", "#nope"):
        assert _ask(plain) == {"asks": board, "links": [], "first": False}, plain
    assert _ask("", wall=True) == {"asks": [], "links": [], "first": True}, "the sign-up reads no board"


def _cut(start):
    i = APP.index(start)
    return APP[i:APP.index("\n}\n", i) + 3]


def test_the_board_waits_for_the_page_and_never_for_ever():
    js = """
const heard = []; const window = { QB_ROOM_FIRST: FIRST, _qbRooms: new Map() };
class Event { constructor(n) { this.n = n; } }
const dispatchEvent = (e) => heard.push(e.n), ROOM_WAIT_MS = 150, roomWait = () => null, roomFailed = () => {}, document = { querySelectorAll: () => [] };
const loadRoom = async () => OK;
let landed; const stub = () => {}; window.draw = () => new Promise((ok, no) => { landed = DRAWS ? ok : no; });
CALL
(async () => {
  const p = roomCall(stub, "draw", "js/x.js", "css/x.css", []); p && p.catch(() => {});
  await new Promise((r) => setTimeout(r, 5)); const before = heard.length;
  if (landed) landed(); await new Promise((r) => setTimeout(r, 5));
  console.log(JSON.stringify([before, heard.length])); process.exit(0);
})();
""".replace("CALL", _cut("function roomCall("))
    run = lambda first, draws: _node(js.replace("FIRST", first).replace("DRAWS", draws).replace("OK;", "true;"))  # noqa: E731
    assert run("1", "true") == [0, 1], "told once the page has its own answers, not before"
    assert run("1", "false") == [0, 1], "a page that failed lets the board go too"
    assert run("0", "true") == [0, 0], "any other page says nothing"
    assert 'if (state.view === "simple" || window.QB_ROOM_FIRST) boardAfterFeed(); else load();' in APP
    move = _cut("function _switchViewNow(")
    assert 'if (!booting && name !== "signup" && window.QB_ROOM_FIRST) dispatchEvent(new Event("qb:simple-drawn"));' in move, \
        "a reader who moves on takes the board with him"
    # …but the Simplified View's board still waits for its feed: a device that was only guessed to be at the sign-up asked
    # for the board 0.2 s in, beside a feed that landed at 0.9 (the browser half of tests/test_the_simplified_view_feed.py).
    assert 'window.QB_ROOM_FIRST = 2;' in BOOT and """
      if (window.QB_ROOM_FIRST === 2 && state.view !== "simple") dispatchEvent(new Event("qb:simple-drawn"));
      return;""" in APP[APP.index("if (!walled && !door) {"):], \
        "a sign-up guessed for a device that is not walled holds nothing once the server has said so"
    assert "setTimeout(go, FEED_FIRST_MS);" in _cut("function boardAfterFeed()"), "and it never waits longer than that"


def test_zenos_receipts_say_their_size():
    more = (WEB / "js" / "more.js").read_text()
    i = more.index('<img src="${escapeAttr(w.receipt)}"')
    assert 'width="768" height="922"' in more[i:more.index("/>", i)]
    css = (WEB / "css" / "more.css").read_text()
    i = css.index(".zeno-receipt img {")
    assert "height: auto" in css[i:css.index("}", i)], "the size is a shape to hold, not a height"


def test_the_league_desk_comes_with_the_pages_that_draw_it():
    """29 December 2026: 600 lines (5 KB on the wire of every visit) that only Fantasy and a Yahoo league on Account
    draw. app.js keeps the door, which fetches the room; the room has every part once."""
    app, room = ((ROOT / "web" / "js" / f).read_text(encoding="utf-8") for f in ("app.js", "fantasy.js"))
    assert ('function renderLeagueDesk(...a) { return roomCall(renderLeagueDesk, "renderLeagueDesk", "js/fantasy.js", '
            '"css/fantasy.css", a); }') in app
    for name in ("ffH2HHTML", "ffLineupHTML", "ffTradesHTML", "ffStandingsHTML", "ffTeamsHTML", "ffRosterCalendarHTML", "paintMyCalendar"):
        assert f"function {name}(" not in app and room.count(f"\nfunction {name}(") == 1, name
    assert room.count("\nasync function renderLeagueDesk(") == 1


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} tests passed.")
