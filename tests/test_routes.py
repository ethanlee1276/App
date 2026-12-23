"""Real addresses — /mlb, /player/juan-soto, /game/ne-sea-0909, /pick/…

Ethan, 2026-08-25: *"Give the site places — entity pages and real URLs …
links unfurl correctly in texts."*

Three things have to hold, and they are in different files, which is
why this file exists rather than a few lines added to three others:

  * the SLUGS have to mean the same thing in Python and in JavaScript,
    or Copy link emits an address the server cannot resolve;
  * the preview text for a PICK must never carry the pick. This module
    reads the private board — it has to, or a permalink breaks for
    exactly the picks worth sharing — so the discipline is in what it
    prints, and that discipline needs a test that fails loudly;
  * a path that is not a route must keep falling through to the static
    handler and the real 404.

Run directly: `python3 tests/test_routes.py`
"""

import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import routes                                    # noqa: E402
from _app import app_js  # noqa: E402  (app.js and the rooms it loads on first use)


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


APP = app_js()
HTML = _read("web", "index.html")
CADDY = _read("deploy", "Caddyfile")
SERVER = _read("server.py")


# --- the slugs, both spellings ----------------------------------------------

NAMES = ["Juan Soto", "José Ramírez", "Ronald Acuña Jr.", "T.J. Watt",
         "De'Von Achane", "Amon-Ra St. Brown", "  padded  ", "O'Neil Cruz"]


def _node():
    return shutil.which("node") or shutil.which("nodejs")


def test_the_two_slugify_implementations_agree():
    """Copy link is written in JavaScript and resolved in Python. A
    disagreement about one apostrophe is a link that 404s for the only
    people who ever click it — the ones it was sent to.

    Run in NODE against the real function lifted out of app.js, not
    eyeballed. Where node is missing the shapes are compared instead,
    and the test says which of the two it did.
    """
    want = [routes.slugify(n) for n in NAMES]
    node = _node()
    if not node:
        # The weaker check, named as such: the same normalisation, the
        # same class of kept characters, the same trim.
        fn = APP[APP.index("function slugify(text)"):]
        fn = fn[:fn.index("\n}")]
        assert 'normalize("NFD")' in fn and "\\u0300-\\u036f" in fn
        assert "[^A-Za-z0-9]+" in fn and "toLowerCase()" in fn
        return
    src = APP[APP.index("function slugify(text)"):]
    src = src[:src.index("\n}") + 2]
    prog = src + "\nconsole.log(JSON.stringify(%s.map(slugify)));" % json.dumps(NAMES)
    out = subprocess.run([node, "-e", prog], capture_output=True, text=True,
                         timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == want, "the slugs have drifted apart"


def test_a_pick_slug_is_the_player_and_the_market_and_nothing_else():
    """The side and the line are the PICK. In the address they would be
    published in the share text itself, in every group chat the link is
    forwarded to, before anybody clicked anything."""
    row = {"player": "Juan Soto", "market": "home_runs", "side": "OVER",
           "line": 0.5, "odds": 320}
    slug = routes.pick_slug(row)
    assert slug == "juan-soto-home-runs"
    for leak in ("over", "0-5", "320"):
        assert leak not in slug


def test_a_game_slug_names_the_meeting_not_just_the_teams():
    g = {"away": "NE", "home": "SEA", "date": "2026-09-09"}
    assert routes.game_slug(g) == "ne-sea-0909"
    assert routes.game_slug(dict(g, game_number=2)) == "ne-sea-0909-g2"
    # A doubleheader's second game is a different game, different
    # lineups, different prices — and it must not share an address.
    assert routes.game_slug(dict(g, game_number=2)) != routes.game_slug(g)


# --- the gate, applied to preview text ---------------------------------------

def _tree(files):
    """A throwaway tree, and it has to be shaped `<root>/web/data`.

    `gate.board_source` derives the private directory from the public
    one — `…/web/data` → `…/data/built` — and falls back to the repo's
    real data/built for anything else. A fixture in a bare temp dir
    therefore reads THIS MACHINE'S boards, which is how the first cut of
    this file passed while testing nothing. Returns the web/ path.
    """
    tmp = tempfile.mkdtemp(prefix="qbroutes")
    data = os.path.join(tmp, "web", "data")
    os.makedirs(data)
    for name, doc in files.items():
        with open(os.path.join(data, name), "w") as fh:
            json.dump(doc, fh)
    return os.path.join(tmp, "web")


def test_a_pick_preview_never_carries_the_pick():
    """THE ONE THAT MATTERS. `find_pick` reads the private copy, so this
    function can see the product. A preview card reading "Juan Soto OVER
    0.5 home runs, +11% edge" is the paid board published to anyone who
    can guess a slug, one row at a time."""
    row = {"player": "Juan Soto", "team": "NYY", "opponent": "BOS",
           "market": "home_runs", "market_label": "Home Runs",
           "side": "OVER", "line": 0.5, "odds": 320, "book": "DraftKings",
           "projection": 0.71, "hit_prob": 0.41, "edge": 0.113,
           "stake_units": 1.4, "ev": 0.09}
    web = _tree({"recommendations.json": {"recommendations": [row]}})
    try:
        meta = routes.pick_meta("juan-soto-home-runs", web)
        blob = (meta["title"] + " " + meta["description"]).lower()
        assert "juan soto" in blob and "home runs" in blob, \
            "the preview does not even name what it is"
        assert "bos" in blob or "nyy" in blob, "no matchup in the preview"
        for leak in ("over", "0.5", "320", "0.71", "41%", "11", "1.4",
                     "draftkings", "edge", "projection", "stake"):
            assert leak not in blob, f"the preview leaks {leak!r}"
    finally:
        shutil.rmtree(os.path.dirname(web), ignore_errors=True)


def test_the_pick_resolver_has_exactly_one_caller():
    """`find_pick` reads the member copy. A second caller is a second
    place to print it, and this is the file that would not notice."""
    src = _read("engine", "routes.py")
    assert src.count("find_pick(") == 2, \
        "find_pick has grown a caller — check what it prints"
    # …and nothing outside this module reaches for it.
    hits = []
    for base, _dirs, files in os.walk(ROOT):
        if any(p in base for p in (".git", "node_modules", "__pycache__")):
            continue
        for f in files:
            if not f.endswith(".py") or f in ("routes.py", "test_routes.py"):
                continue
            try:
                body = open(os.path.join(base, f), encoding="utf-8").read()
            except OSError:
                continue
            if "find_pick(" in body:
                hits.append(f)
    assert not hits, f"find_pick is called from {hits}"


def test_a_player_page_works_for_somebody_nobody_priced():
    """The rosters are free files carrying every player in every league
    we ingest. A player page that only worked for tonight's board would
    be a board page with a different name."""
    web = _tree({"rosters_nfl.json": {"teams": {"NO": {"players": [
        {"player": "Chris Olave", "team": "NO", "position": "WR"}]}}}})
    try:
        meta = routes.player_meta("chris-olave", web)
        assert "Chris Olave" in meta["title"]
        assert meta["sport"] == "nfl"
        assert meta["hash"] == "player/nfl/chris-olave"
    finally:
        shutil.rmtree(os.path.dirname(web), ignore_errors=True)


def test_a_shared_link_is_looked_up_not_searched_for():
    """23 December 2026, before the daily videos: each visit to a shared player link turned every roster name into an
    address until one matched, 41,990 college football players before the first basketball player, 146 ms of the one
    processor a visit."""
    made = {"n": 0}
    real = routes.slugify

    def counted(text):
        made["n"] += 1
        return real(text)
    college = {f"T{t}": {"players": [{"player": f"Player {t} {i}", "team": f"T{t}", "position": "WR"} for i in range(100)]}
               for t in range(50)}
    pick = {"player": "Jalen Example", "team": "BOS", "opponent": "NYK", "market": "points", "market_label": "Points",
            "side": "OVER", "line": 21.5, "odds": -110, "hit_prob": 0.6}
    web = _tree({"rosters_cfb.json": {"teams": college},
                 "rosters_nba.json": {"teams": {"LAL": {"players": [{"player": "José Star", "team": "LAL", "position": "F"},
                                                                    {"player": "Player 3 7", "team": "LAL"}]}}},
                 "nba.json": {"recommendations": [pick, dict(pick, opponent="second")],
                              "games": [{"away": "NYK", "home": "BOS", "date": "2026-12-25", "total": 221.5}]}})
    routes.slugify = counted
    try:
        first = routes.player_meta("jose-star", web)
        assert first["hash"] == "player/nba/jose-star" and "F · LAL" in first["description"], first
        made["n"] = 0
        assert routes.player_meta("jose-star", web) == first
        assert routes.player_meta("nobody-by-that-name", web)["sport"] == ""
        assert made["n"] < 20, f"{made['n']} names turned into addresses for two visits"
        # The answers are the search's own: the leagues in their order, the board before the roster, the first of two.
        assert routes.find_player("player-3-7", web)["sport"] == "cfb"
        assert routes.find_player("jalen-example", web) == {"player": "Jalen Example", "team": "BOS", "position": None,
                                                            "sport": "nba", "opponent": "NYK"}
        assert "NYK at BOS" in routes.game_meta("nyk-bos-1225", web)["title"]
        assert "BOS vs NYK" in routes.pick_meta("jalen-example-points", web)["description"]
        # A kept table is one more copy of a board: the pick itself is not in it.
        assert not set(routes._links("nba", web)["picks"]["jalen-example-points"]) & {"side", "line", "odds", "hit_prob"}
        # A board written again is read again.
        time.sleep(0.01)
        with open(os.path.join(web, "data", "nba.json"), "w") as fh:
            json.dump({"recommendations": [dict(pick, player="Somebody Else")]}, fh)
        assert routes.find_player("somebody-else", web) and not routes.find_player("jalen-example", web)
    finally:
        routes.slugify = real
        shutil.rmtree(os.path.dirname(web), ignore_errors=True)


def test_a_link_checker_asking_for_headers_alone_is_told_the_page_is_there():
    """23 December 2026: HEAD /record, /nfl and every /player link answered 404 while the page itself opened, so a
    tool that checks a link before posting it could call the owner's own links broken."""
    import http.client
    import threading
    import server
    srv = server.BoundedHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def head(path):
        c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
        c.request("HEAD", path)
        r = c.getresponse()
        got = r.status, r.getheader("Content-Type"), r.read()
        c.close()
        return got
    try:
        for path in ("/record", "/nfl", "/nfl/", "/player/lebron-james", "/game/ne-sea-0909", "/pick/a-b", "/sim/x"):
            assert head(path) == (200, "text/html; charset=utf-8", b""), (path, head(path))
        for path in ("/nosuchpage", "/player", "/player/a/b", "/js/gone.js", "/record/gone.png", "/data/gone.json"):
            assert head(path)[0] == 404, path
        assert head("/index.html")[0] == 200
    finally:
        srv.shutdown()
        srv.server_close()
    # The shape says what the lookup says, wherever the lookup needs no file.
    for path in [f"/{n}" for n in routes.SECTIONS] + ["/player/x", "/game/x", "/pick/x", "/sim/x", "/", "/zz", "/zz/x"]:
        assert routes.is_address(path) == (routes.resolve(path) is not None), path


# --- what is and is not a route ----------------------------------------------

def test_an_unknown_path_is_not_a_route():
    """It has to keep falling through to the static handler, which is
    what serves the real files and the real 404. A router that swallowed
    unknown paths would turn every typo into a soft landing on the
    board."""
    for path in ("/nope", "/", "/player", "/player/x/y/z", "/deep/er/still",
                 "/checkout", "/paywall", "/signup"):
        assert routes.resolve(path) is None, f"{path} resolved to something"


def test_every_section_names_a_view_the_app_actually_has():
    """A table that can invent a destination is a table that will."""
    order = APP[APP.index("const VIEW_ORDER = ["):]
    order = order[:order.index("];")]
    sports = ["mlb", "nfl", "nba", "wnba", "cfb", "cbb", "nhl"]
    for name, (kind, target, label, desc) in routes.SECTIONS.items():
        assert label and desc, f"{name} has no preview text"
        if kind == "sport":
            assert target in sports, f"{name} names a league we do not build"
        else:
            assert f'"{target}"' in order, f"{name} points at a view that is gone"


def test_college_basketball_has_its_own_address():
    """2026-11-14: every league's board had a clean path but college
    basketball's, so a shared college link unfurled as the generic site
    card and opened on the NFL."""
    r = routes.resolve("/cbb")
    assert (r["sport"], r["hash"], r["kind"]) == ("cbb", "cbb", "section")
    assert r["canonical"] == "https://qellysbook.com/cbb" and r["title"].startswith("College basketball")
    assert "Division I" in r["description"]
    assert '"cbb"' in APP[APP.index("const SPORT_CODES = ["):][:80], "the app adopts the hint's league"
    assert " /cbb " in CADDY[CADDY.index("@sections path "):][:200], "Caddy hands the path to the app"


def test_hockey_has_its_own_address():
    """2026-11-17: hockey's board had no path either: /nhl opened the site
    on another league and unfurled as the generic card, and the app read a
    shared hockey player (`player/nhl/<slug>`) as a player named "nhl"."""
    r = routes.resolve("/nhl")
    assert (r["sport"], r["hash"], r["kind"]) == ("nhl", "nhl", "section")
    assert r["canonical"] == "https://qellysbook.com/nhl" and r["title"].startswith("NHL")
    codes = APP[APP.index("const SPORT_CODES = ["):]
    codes = codes[:codes.index("];")]
    assert '"nhl"' in codes, "the app adopts the hint's league"
    assert " /nhl " in CADDY[CADDY.index("@sections path "):][:200], "Caddy hands the path to the app"
    # The app's list is the server's: every board file's league, nothing else.
    import re
    assert sorted(re.findall(r'"([a-z]+)"', codes)) == sorted(routes.BOARD_FILES)


def test_an_address_the_page_opens_by_itself_lands_where_the_server_sends_it():
    """23 December 2026: with the site too busy to answer, Caddy hands over the plain page and the page reads its own
    address. /sim/… and /changelog opened the first screen, and a game in another league said it was not on the slate
    with no way back to the server, which knows the league."""
    node = _node()
    if not node:
        print("      (skipped: no node)")
        return
    lift = lambda src, name: src[src.index(f"function {name}("):src.index("\n}\n", src.index(f"function {name}(")) + 3]  # noqa: E731
    detail = _read("web", "js", "detail.js")
    codes = APP[APP.index("const SPORT_CODES = ["):]
    views = APP[APP.index("const VIEW_ORDER = ["):]
    prog = (codes[:codes.index("];") + 2] + views[:views.index("];") + 2] + lift(APP, "routeFromPath") + lift(detail, "askAgainHTML")
            + f"\nconsole.log(JSON.stringify([{json.dumps(sorted(routes.SECTIONS))}.map((s) => routeFromPath('/' + s)),"
              "['/sim/hou-phi-1224', '/game/por-bos-1223', '/live/nba/401', '/nowhere/x'].map(routeFromPath),"
              "askAgainHTML('game', 'por-bos-1223'), askAgainHTML('pick', '\"><b>'), askAgainHTML('game', '2026-12-23_POR@BOS')]));")
    out = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    sections, entities, link, bad, old = json.loads(out.stdout)
    for name, got in zip(sorted(routes.SECTIONS), sections):
        want = routes.resolve("/" + name)
        assert got and got["hash"] == want["hash"], (name, got, want["hash"])
    assert [e and e["hash"] for e in entities] == ["sim/hou-phi-1224", "game/por-bos-1223", "pbp/nba/401", None], entities
    assert 'href="/game/por-bos-1223"' in link and bad == old == "", (link, bad, old)
    for kind, slug in (("game", "gameId"), ("pick", "propId")):
        assert f'askAgainHTML("{kind}", state.{slug})' in detail
    # The sim page is a file of its own, drawn here with another league's board up.
    js = """const vm = require("vm"), host = { innerHTML: "", querySelector: () => null, querySelectorAll: () => [] };
      const ctx = { console, setTimeout, Promise, URL, fetch: () => Promise.reject(1), addEventListener() {},
        matchMedia: () => ({ matches: false, addEventListener() {} }), localStorage: { getItem: () => null, setItem() {} },
        navigator: { userAgent: "" }, location: { hash: "", pathname: "/" }, document: { addEventListener() {},
          getElementById: (x) => x === "sim-body" ? host : null, querySelector: () => null, querySelectorAll: () => [],
          createElement: () => ({ style: {}, getContext: () => null }), body: {} } };
      ctx.window = ctx.globalThis = ctx; vm.createContext(ctx);
      vm.runInContext(`let state = { sport: "nfl", simGame: "", data: { games: [] } }; const escapeHtml = (s) => s;`, ctx);
      vm.runInContext(require("fs").readFileSync(process.argv[1], "utf8"), ctx);
      console.log(JSON.stringify(["por-bos-1223", "nfl/por-bos-1223", 'a"><b>'].map((g) => {
        ctx.g = g; vm.runInContext("state.simGame = g; renderSim()", ctx); return host.innerHTML; })));"""
    out = subprocess.run([node, "-e", js, os.path.join(ROOT, "web", "js", "simgame.js")], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    alone, named, bad = json.loads(out.stdout)
    assert all("not on the board any more" in x for x in (alone, named, bad)), (alone, named, bad)
    assert 'href="/sim/por-bos-1223"' in alone and 'href="/sim/' not in named + bad, (alone, named, bad)


def test_the_proxy_and_the_table_name_the_same_sections():
    """Caddy has to hand these paths to the app or the preview tags
    never get written — the page would still work, off disk, unfurling
    as the generic site card in every text message."""
    line = CADDY[CADDY.index("@sections path "):]
    line = line[:line.index("\n")]
    listed = set(re.findall(r"/([a-z]+)", line))
    assert listed == set(routes.SECTIONS), \
        f"the Caddyfile and SECTIONS disagree: {listed ^ set(routes.SECTIONS)}"
    assert "@entity path /player/* /game/* /pick/*" in CADDY
    assert "handle @entity {" in CADDY and "handle @sections {" in CADDY


def test_no_handle_directive_carries_a_path_list():
    """`handle` accepts at most ONE matcher token, and `handle /a /b` is
    a PARSE error, not a misroute: caddy validate refused the whole file
    (2026-08-25, "wrong argument count or unexpected line ending after
    '/game/*'"), deploy.sh's guard kept the old config serving, and
    every clean URL quietly stayed dead in production while the repo
    said otherwise. A path LIST belongs on a named `path` matcher.

    Neither this sandbox nor CI has a caddy binary, so this shape check
    is the substitute for `caddy validate` — it pins exactly the arity
    rule that failed, and the named matchers it forces are valid by
    construction.
    """
    matchers = set()
    for raw in CADDY.splitlines():
        ln = raw.strip()
        # `@name path …`, a reply's `@name status …`, or a block of conditions `@name {`.
        if re.match(r"@\w+ (path |status |\{$)", ln):
            matchers.add(ln.split()[0])
        if ln.startswith("#") or not ln.startswith("handle"):
            continue
        args = ln.split("{")[0].split()[1:]
        assert len(args) <= 1, \
            f"handle takes one matcher, this line hands it {len(args)}: {ln!r}"
        if args and args[0].startswith("@"):
            assert args[0] in matchers, \
                f"{args[0]} is referenced before any `@name …` defines it"


def test_a_real_file_beats_a_route():
    """/privacy.html is a page on disk. If a route ever claimed a name a
    file also uses, the file is what every existing link expects."""
    i = SERVER.index("def _entity_page")
    body = SERVER[i:SERVER.index("\n    def _static", i)]
    assert 'if "." in path.rsplit("/", 1)[-1]' in body, \
        "an asset path would be answered with a page of HTML"
    assert "target.is_file()" in body and "return False" in body


# --- the document ------------------------------------------------------------

def test_the_preview_block_is_marked_in_the_page_itself():
    assert routes.META_OPEN in HTML and routes.META_CLOSE in HTML
    head = HTML.index(routes.META_OPEN)
    tail = HTML.index(routes.META_CLOSE)
    block = HTML[head:tail]
    for tag in ("<title>", "og:title", "og:description", "canonical", "og:url"):
        assert tag in block, f"{tag} is outside the block that gets swapped"
    # The icon and manifest tags are the same on every page; re-emitting
    # them per entity is one more thing to drift.
    assert 'rel="manifest"' not in block and 'rel="icon"' not in block


def test_every_relative_asset_resolves_from_the_root():
    """The one line that makes two-segment addresses possible. Without
    it `css/styles.css` at /player/juan-soto resolves to
    /player/css/styles.css, and the page arrives unstyled with no
    script — a 404 nobody sees, on the links most likely to be a
    stranger's first visit."""
    assert '<base href="/" />' in HTML
    assert HTML.index('<base href="/" />') < HTML.index('href="css/styles.css"')


def test_the_swapped_document_is_the_app_not_a_landing_page():
    route = routes.resolve("/record")
    doc = routes.document(route, HTML)
    assert "Track record" in doc[:doc.index("</head>")]
    assert 'id="view-record"' in doc, "the app's own markup is gone"
    assert doc.count("<base href=\"/\" />") == 1
    # The hint is a <meta> since audit E-10 (an inline script was blocked
    # by the CSP and never ran).
    m = re.search(r'<meta name="qb-route" content="([^"]*)" />', doc)
    assert m, "no route hint"
    hint = json.loads(html.unescape(m.group(1)))
    assert hint["hash"] == "record"
    assert "<script>window.__QB_ROUTE__" not in doc


def test_the_hint_cannot_close_the_script_it_rides_in():
    """The injection a hint in the document still has: a slug carrying
    markup or a quote must not end the attribute it rides in and become
    markup. (A <meta> since audit E-10; the attribute is HTML-escaped.)"""
    doc = routes.document({"hash": 'player/x"></script><img src=x>',
                           "sport": "", "kind": "player"}, HTML)
    assert "</script><img" not in doc and "<img src=x>" not in doc
    m = re.search(r'<meta name="qb-route" content="([^"]*)" />', doc)
    assert m and json.loads(html.unescape(m.group(1)))["hash"] == 'player/x"></script><img src=x>'


def test_the_preview_image_is_absolute_on_an_entity_page():
    """A scraper is not a browser: most resolve a relative image against
    the page URL without reading <base>, so `og-card-v2.png` at
    /player/juan-soto is fetched from /player/ and the link unfurls with
    no picture at all."""
    block = routes.meta_block(routes.resolve("/record"))
    m = re.search(r'og:image" content="([^"]+)"', block)
    assert m and m.group(1).startswith("https://qellysbook.com/")


# --- the app's half ----------------------------------------------------------

def test_the_clean_url_is_adopted_before_the_chrome_is_drawn():
    """/mlb has to have switched the league before applySport runs, or
    the page comes up wearing the NFL's tabs over baseball's board."""
    i = APP.index("\nadoptCleanURL();")
    j = APP.index("\napplySport();")
    assert i < j


def test_both_hash_entry_points_route_entities():
    """A cold load never fires hashchange and a hashchange is not a cold
    load, so a route registered in one of the two is a link that works
    only when you were already on the site."""
    assert APP.count("if (entityRoute(h)) return;") == 2
    assert APP.count('h.startsWith("prop/")') == 2, "both legacy entry points"


def test_old_links_still_open():
    """#game/2026-09-09_NE@SEA and #prop/Juan Soto|home_runs|OVER|0.5 are
    in somebody's messages already. Both resolvers take either
    spelling."""
    fn = APP[APP.index("const findGame = "):]
    fn = fn[:fn.index(";\n")]
    assert "gameId(g) === gid" in fn and "gameSlug(g) === gid" in fn
    fn = APP[APP.index("function findProp(id)"):]
    fn = fn[:fn.index("\n}")]
    assert "propId(x) === id" in fn and "pickSlug(x) === id" in fn


def test_a_sub_routed_page_keeps_its_own_address():
    """The bug this guard replaces: the prop branch wrote
    `#pick/juan-soto-…` and then fell through to a line that saw
    `location.hash !== "#prop"` and replaced the id with a bare `#prop`
    — so every pick link flattened itself before it could be copied, and
    refreshing one landed on "That pick is not on tonight's board" for a
    pick that was."""
    assert "const subRouted = (name === \"prop\" && state.propId)" in APP
    assert "if (!subRouted && location.hash !== `#${name}`)" in APP


def test_a_player_page_keeps_his_name_in_the_address():
    """Same flattening the prop page had, from the other side: the
    Players view would write `#players` over `#player/chris-olave` on
    the way in, so the one URL worth copying survived until the render
    finished. And typing in the box clears it — a search is not a
    player page, and an address claiming to link to whoever was open
    before is worse than a generic one."""
    # A fighter's address names UFC (2026-11-18), so a reload opens the fighter, not the league before the UFC tab.
    assert '`#player/${searchLeague() === "ufc" ? "ufc/" : ""}${encodeURIComponent(state.playerSlug)}`' in APP
    assert '(name === "players" && state.playerSlug)' in APP
    i = APP.index('document.getElementById("player-search").addEventListener("input"')
    body = APP[i:i + 600]
    assert 'state.playerSlug = ""' in body
    # The entry is still the one a link opened, so where it came from
    # stays on it (the way back, 2026-11-15).
    assert 'history.replaceState(wayKeepState({ view: "players" }), "", "#players")' in body


def test_the_players_render_cannot_be_overwritten_by_its_own_slow_lookup():
    """A deep link renders before the board has landed, so it takes the
    league-search path — and its two requests come back AFTER renderAll
    has drawn the real profile from the board. The late write replaced
    it with "No players match", for a player who was on the board.
    Measured in Chromium on the route that made player pages linkable."""
    i = APP.index("async function renderPlayers()")
    body = APP[i:APP.index("\nfunction profileHTML", i)]
    assert "const seq = ++_playersSeq;" in body
    assert body.count("if (seq !== _playersSeq) return;") >= 3, \
        "an await without a token check is a render that can lose a race"


def test_the_share_control_emits_the_clean_url_not_the_address_bar():
    """The address bar shows the app's hash spelling of the same place,
    and a hash is the half a scraper never sees."""
    fn = APP[APP.index("function copyLink(kind, slug, btn)"):]
    fn = fn[:fn.index("\n}")]
    assert "cleanURL(kind, slug)" in fn
    # The share-sheet/clipboard mechanics moved to copyRawURL when the
    # friend-invite button needed them for a URL that is NOT an entity
    # page (2026-08-25) — one copy, both callers.
    assert "copyRawURL(" in fn
    raw = APP[APP.index("function copyRawURL(url, btn)"):]
    raw = raw[:raw.index("\n}")]
    assert "navigator.share" in raw and "navigator.clipboard" in raw
    for surface in ('shareBtn("pick", pickSlug(r))',
                    'shareBtn("game", gameSlug(g))',
                    'shareBtn("player", slugify(r.player))'):
        assert surface in APP, f"no share control on {surface}"


def test_every_prop_reaches_the_player_page():
    """The entity-pages list: "Every prop card links to one." A prop card
    opens the prop page, and the prop page's nav row carries the door —
    so every priced row is two taps from the full player page, logs and
    form windows and all."""
    assert 'data-player-page="${escapeAttr(slugify(r.player))}"' in APP
    # The listener's own block, not a character count (tests/_windows.py):
    # the door yields to a card's own controls since 2026-09-02, and the
    # guard sits between the lookup and the open.
    from _windows import until
    # ANCHORED ON THE CLICK LISTENER'S OWN COMMENT, not on the first
    # mention of the selector: a keydown handler for the same door
    # landed above it on 2026-09-10 (a `role="link"` row had told a
    # screen reader it was operable and answered only a mouse), and
    # this window would otherwise open on that one instead.
    listener = until(APP, "// A whole card can be this door now (likelyDoor)",
                     "});")
    assert "openPlayerRoute(b.dataset.playerPage)" in listener


def test_a_player_page_is_the_players_view_with_his_name_in_it():
    """Not a new page: the profile card already draws the headshot, the
    game logs and the form windows. What it never had was an address."""
    fn = APP[APP.index("function openPlayerRoute(slug, shown, pick)"):]
    fn = fn[:fn.index("\n}")]
    assert "state.search = name" in fn
    assert 'switchView("players")' in fn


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
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
