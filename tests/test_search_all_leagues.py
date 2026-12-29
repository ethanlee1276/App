"""One search box, every league.

Ethan, 2026-08-23: "when i try to search nfl players, only wbna players
show up. so that raises a bigger thing … searching for a player should
search through ALL players for ALL sports. so even if im selected on nfl,
i shoudl still be able to look up mlb or ufc or wnba players."

The search shipped scoped to `state.sport`, which made an empty result
mean two different things at once — "we have no logs on him" and "you are
standing on the wrong tab" — and gave the visitor no way to tell which.
That is the failure he actually hit: names came back from a league he had
not chosen and nothing said so.

Two halves, and both matter. The search now spans every league we store;
and every row it returns carries its own sport, because the abbreviations
do not disambiguate themselves — CIN, ATL, SF and TB each name more than
one club, and the colours, the logo host and the injury board are all
keyed by them.
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import db, statlogs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# NO ROSTERS, ON PURPOSE, FOR THE WHOLE FILE. Since 2026-09-19 the search
# tops up its answer from the published `web/data/rosters_<sport>.json`, so
# a man who has not played yet is still findable. Every claim in this file
# is about the LOG store — who ranks first, which leagues reach the list,
# what a blank query does — and pointing the top-up at the repo's real
# `web/data` would make those answers depend on which roster files happen
# to be on the box. One empty directory, passed everywhere, keeps them
# reading only the fixture they build. The roster top-up has its own file:
# tests/test_a_rostered_player_is_findable_before_he_plays.py
NO_ROSTERS = tempfile.mkdtemp()


def _db_with_all_leagues():
    path = os.path.join(tempfile.mkdtemp(), "h.db")
    conn = db.connect(path)
    rows = []

    def log(sport, period, player, team, market, gid):
        rows.append({"sport": sport, "season": 2026, "period": period,
                     "game_id": gid, "player": player, "team": team,
                     "opponent": "OPP", "position": "X", "home": 1,
                     "market": market, "value": 5.0})

    for i in range(6):
        log("nfl", f"{i:03d}", "Patrick Mahomes", "KC", "pass_yds", f"n{i}")
        log("nfl", f"{i:03d}", "Joe Burrow", "CIN", "pass_yds", f"nb{i}")
        log("mlb", f"2026-08-{10 + i}", "Aaron Judge", "NYY", "hits", f"m{i}")
        log("mlb", f"2026-08-{10 + i}", "Elly De La Cruz", "CIN", "hits",
            f"mc{i}")
        log("wnba", f"2026-08-{10 + i}", "Aja Wilson", "LV", "pts", f"w{i}")
        log("nba", f"2026-08-{10 + i}", "Jayson Tatum", "BOS", "pts", f"b{i}")
        # One same-tier name per league, so a ranking test can vary the
        # preferred tab without a leading-letter match deciding it first.
        log("nfl", f"{i:03d}", "Zay Flowers", "BAL", "rec_yds", f"nz{i}")
        log("mlb", f"2026-08-{10 + i}", "Zack Wheeler", "PHI", "outs", f"mz{i}")
        log("nba", f"2026-08-{10 + i}", "Zach Edey", "MEM", "pts", f"bz{i}")
        log("wnba", f"2026-08-{10 + i}", "Zia Cooke", "LA", "pts", f"wz{i}")
    db.upsert_player_logs(conn, rows)
    conn.close()
    return path


def _js():
    return open(os.path.join(ROOT, "web", "js", "fantasy.js"),
                encoding="utf-8").read() + "\n" + open(os.path.join(ROOT, "web", "js", "app.js"),
                encoding="utf-8").read()


def _fn(src, decl):
    """One function's source, cut at the next top-level declaration.

    NEVER A FIXED SLICE. `renderPlayers` is the function this suite keeps
    slicing, it is the one that keeps growing, and a window around it has
    now produced five false failures — the last of them for a COMMENT
    added inside it. A test that goes red when a file gets longer teaches
    people to stop reading it.
    """
    i = src.index(decl)
    j = len(src)
    for end in ("\nfunction ", "\nasync function ", "\nconst ", "\n/* "):
        k = src.find(end, i + len(decl))
        if k != -1:
            j = min(j, k)
    return src[i:j]


# --- the search itself ----------------------------------------------------

def test_an_nfl_name_is_found_while_standing_on_the_wnba_tab():
    """The complaint, exactly: on one tab, looking for a player on
    another."""
    path = _db_with_all_leagues()
    hits = statlogs.search_all("mahomes", prefer="wnba", db_path=path,
                               data_dir=NO_ROSTERS)
    assert [h["player"] for h in hits] == ["Patrick Mahomes"]
    assert hits[0]["sport"] == "nfl"


def test_every_league_reaches_a_short_list():
    """A merged ORDER BY would hand the whole list to whichever league's
    period format sorts highest — NFL weeks are '005', baseball dates are
    '2026-08-14', and they mean nothing against each other. Round-robin
    needs no cross-league comparison, and no league can crowd out the
    rest."""
    path = _db_with_all_leagues()
    got = {h["sport"] for h in statlogs.search_all(
        "a", limit=6, db_path=path, data_dir=NO_ROSTERS)}
    assert got == {"nfl", "mlb", "nba", "wnba"}


def test_a_name_that_starts_with_the_query_leads():
    """"judge" must find Aaron Judge before any longer name that merely
    contains those letters."""
    path = _db_with_all_leagues()
    hits = statlogs.search_all("judge", db_path=path, data_dir=NO_ROSTERS)
    assert hits and hits[0]["player"] == "Aaron Judge"


def test_the_preferred_league_leads_but_never_excludes():
    """`sport` is the tab you are on. It orders the answer WITHIN a tier;
    it must not shrink it. "z" matches one same-tier name in each league,
    so nothing but the preference can decide who goes first."""
    path = _db_with_all_leagues()
    for tab in ("nfl", "mlb", "nba", "wnba"):
        hits = statlogs.search_all("z", limit=12, prefer=tab,
                                   db_path=path, data_dir=NO_ROSTERS)
        assert hits[0]["sport"] == tab, tab
        assert len({h["sport"] for h in hits}) == 4, tab


def test_the_tab_you_are_on_empties_its_shelf_before_other_leagues():
    """Ethan, 2026-09-01: "MLB players are popping up on the NFL search."
    They stay findable — his 2026-08-23 ask is why the box spans leagues
    at all — but the round-robin WOVE them between the NFL names on the
    NFL tab. Within a tier, the tab's own league now lists ALL of its
    names before another league takes a turn."""
    path = _db_with_all_leagues()
    conn = db.connect(path)
    db.upsert_player_logs(conn, [{
        "sport": "nfl", "season": 2026, "period": f"{i:03d}",
        "game_id": f"nz2{i}", "player": "Zamir White", "team": "LV",
        "opponent": "OPP", "position": "RB", "home": 1,
        "market": "rush_yds", "value": 40.0} for i in range(6)])
    conn.close()
    hits = statlogs.search_all("z", limit=12, prefer="nfl", db_path=path,
                               data_dir=NO_ROSTERS)
    sports = [h["sport"] for h in hits]
    assert sports[:2] == ["nfl", "nfl"], \
        f"an MLB name was woven between the NFL hits: {sports}"
    assert len(set(sports)) == 4, "the other leagues must still be reachable"


def test_a_leading_match_outranks_the_tab_you_are_standing_on():
    """The preference is a tie-break, not a thumb on the scale: someone
    whose name STARTS with what you typed is the better answer even when
    he plays in another league."""
    path = _db_with_all_leagues()
    hits = statlogs.search_all("a", limit=12, prefer="nfl", db_path=path,
                               data_dir=NO_ROSTERS)
    assert hits[0]["player"] in ("Aaron Judge", "Aja Wilson")
    assert hits[0]["sport"] != "nfl"


def test_every_hit_names_its_own_league():
    """CIN is the Bengals and the Reds. A row that does not say which is a
    row the page will colour wrong."""
    path = _db_with_all_leagues()
    # matches nothing
    hits = statlogs.search_all("cin", db_path=path, data_dir=NO_ROSTERS)
    hits = statlogs.search_all("e", limit=12, db_path=path,
                               data_dir=NO_ROSTERS)
    assert hits and all(h.get("sport") in statlogs.SPORT_MARKETS
                        for h in hits)
    cin = {h["sport"] for h in hits if h["team"] == "CIN"}
    assert cin == {"nfl", "mlb"}, "both CIN clubs must be reachable"


def test_single_league_search_is_unchanged_and_now_tagged():
    path = _db_with_all_leagues()
    hits = statlogs.search("nfl", "mahomes", db_path=path, data_dir=NO_ROSTERS)
    assert [h["player"] for h in hits] == ["Patrick Mahomes"]
    assert hits[0]["sport"] == "nfl"


def test_no_database_is_an_empty_list_not_a_crash():
    assert statlogs.search_all("anyone", db_path="/no/such/file.db",
                               data_dir=NO_ROSTERS) == []
    assert statlogs.search_all("", db_path="/no/such/file.db",
                               data_dir=NO_ROSTERS) == []


def test_a_blank_query_matches_nobody():
    """LIKE '%%' matches the entire league. A cleared search box must not
    dump every player who has ever been logged."""
    path = _db_with_all_leagues()
    assert statlogs.search_all("   ", db_path=path, data_dir=NO_ROSTERS) == []


def test_the_limit_is_honoured_across_leagues():
    path = _db_with_all_leagues()
    assert len(statlogs.search_all("a", limit=3, db_path=path,
                                   data_dir=NO_ROSTERS)) == 3


# --- the endpoint ---------------------------------------------------------

def test_the_endpoint_searches_every_league_by_default():
    src = open(os.path.join(ROOT, "server.py"), encoding="utf-8").read()
    i = src.index("def _players_search(")
    body = src[i:src.index("\n    def ", i + 10)]
    # THE UNSCOPED CALL, NOT ONE FUNCTION'S NAME. This pinned
    # "search_all" and went red when fighters joined the box — they are
    # not in the history DB, so the merged reader that finds them lives
    # in engine/playersearch.py and the endpoint calls that instead. The
    # contract is that the default search names no single league.
    assert "prefer=sport" in body, "the default search is scoped again"
    assert "statlogs.search_all(" in body or "playersearch.search(" in body
    # And it is still not behind the paywall: game logs are facts.
    assert "_entitled" not in body


def test_one_league_can_still_be_asked_for_explicitly():
    src = open(os.path.join(ROOT, "server.py"), encoding="utf-8").read()
    i = src.index("def _players_search(")
    body = src[i:src.index("\n    def ", i + 10)]
    assert '"scope"' in body and "statlogs.search(sport, term, took=took)" in body


# --- the page -------------------------------------------------------------

def test_the_page_scopes_the_search_to_the_tab_and_says_so_when_empty():
    """THE DECISION REVERSED, on the record. 2026-08-23: "even if im
    selected on nfl, i shoudl still be able to look up mlb or ufc or
    wnba players" — the box went league-wide. 2026-09-01: "i wanna
    switch that decicion … if im on mlb then i should only be able to
    search mlb and so forth" — scoped again, with both versions lived
    in. What must NOT come back is the original scoped box's sin: an
    empty answer that cannot be told apart from "wrong tab" — so the
    apology now names the league it looked in and points at the tabs.
    The engine keeps its all-league search for callers that want it;
    this pins only what the PAGE asks for."""
    js = _js()
    body = _fn(js, "async function leagueSearch(")
    assert "&scope=sport" in body, "the page's search lost its tab scope"
    apology = _fn(js, "async function renderPlayers(")
    # THE ONE WINDOW LEFT, AND IT IS MEASURING PROXIMITY ON PURPOSE.
    # Every other slice in this file was a byte count standing in for a
    # structural boundary and has been replaced by one. This pair is not:
    # the claim is that the league name and the "switch the sport" hint
    # sit in the SAME empty-state message as the count, not merely
    # somewhere in a four-hundred-line renderer. Widening it to the whole
    # function would leave the test passing with the two halves in
    # different branches, which is the state it exists to refuse.
    k = apology.index("players match “${")
    # The search's league (2026-11-18): the lit one, or UFC from the UFC tab.
    assert "lgCode(searchLeague())" in apology[k - 300:k], \
        "an empty scoped answer must name the league it looked in"
    assert "pick another above" in apology[k:k + 300]


def test_the_search_page_wears_its_scope_and_a_hop_keeps_the_typed_name():
    """Ethan, 2026-09-01, minutes after the scoping: "on the search page
    we should be letting people know what sport they are searching for,
    so maybve we add a little button showing what sport they are on."
    Chips for every league the box can reach, the lit one being the
    scope — and hopping leagues from the row must carry the typed name
    across, or the empty state's own advice ("switch the sport up top")
    costs the reader a retype."""
    html = open(os.path.join(ROOT, "web", "index.html"),
                encoding="utf-8").read()
    assert 'id="search-scope"' in html
    js = _js()
    i = js.index("const SEARCH_SCOPES")
    decl = js[i:js.index(";", i) + 1]
    assert '"nfl", "cfb", "mlb", "nba", "cbb", "wnba", "nhl", "ufc"' in decl, \
        "the row is the honest list of where the box can look, in his order"
    fn = js[js.index("function renderSearchScope("):]
    fn = fn[:fn.index("\n}")]
    # The search's league (2026-11-18): the lit board league, or UFC, which is a tab rather than a board league.
    assert 's === searchLeague() ? " on"' in fn, "the lit chip is the scope"
    assert "lgCode(s)" in fn, "league names come from the one table (app.js lgCode)"
    j = js.index('e.target.closest(".scope-chip")')
    # The handler's own end, not a byte count: `});` closes the listener.
    hop = js[j:js.index("\n  });", j) + 6]
    assert ".sport-btn[data-sport=" in hop, \
        "the hop must ride the real switcher, not a second one"
    assert "state.search = q" in hop and "inp.value = q" in hop, \
        "a league hop wiped the typed name"


def test_the_ufc_tab_still_finds_fighters_under_the_scope():
    """Fighters are not in the history DB — a scope branch that only
    knows statlogs turns the UFC tab's search box into a 400."""
    src = open(os.path.join(ROOT, "server.py"), encoding="utf-8").read()
    i = src.index("def _players_search(")
    body = src[i:src.index("\n    def ", i + 10)]
    # `body` is already cut at the next method, so the rest of it IS the
    # structural window — a second byte count inside one buys nothing.
    j = body.index('== "sport"')
    scoped = body[j:]
    assert 'sport == "ufc"' in scoped and "fighters.search(term)" in scoped


def test_a_failed_search_is_retried_not_cached_for_the_session():
    """Ethan, 2026-09-01: "it wont let me search any nfl player at all."
    He had opened the app in the exact minute the auto-updater was
    restarting the service; every name they typed cached a permanent empty
    answer, and search stayed dead long after the server was back. A
    failure may be remembered for seconds — never for the session."""
    js = _js()
    body = _fn(js, "async function leagueSearch(")
    assert "hit.ok || Date.now() - hit.at < LEAGUE_RETRY_MS" in body, \
        "a failed fetch must expire, not answer forever"
    assert "ok = true" in body, "only a 200 earns the permanent cache"
    assert "LEAGUE_RETRY_MS = 30000" in js


def test_a_hits_logs_come_from_that_hits_league():
    """Asking the NFL endpoint for a WNBA guard returns an empty card —
    which looks exactly like "found him, know nothing about him"."""
    js = _js()
    body = _fn(js, "async function leagueLogs(")
    assert "leagueLogs(player, sport)" in body.splitlines()[0], \
        "the league must be a parameter, not read off the tab"
    assert "sport || state.sport" in body
    assert "leagueLogs(m.player, m.sport)" in _fn(js, "async function renderPlayers(")


def test_a_searched_row_carries_its_league_into_the_profile_card():
    js = _js()
    assert "sport: m.sport" in _fn(js, "async function renderPlayers("), \
        "the head-only row dropped its league"
    # `_fn`, NOT `js[k:k + 1200]`. This test sat two lines below that
    # helper's own docstring — "NEVER A FIXED SLICE … five false
    # failures, the last of them for a COMMENT added inside it" — and
    # was itself a fixed slice. It went red on 2026-09-10 for the sixth
    # time in the same way, when a note explaining the head's new door
    # pushed `teamMarkIn(` past the window.
    head = _fn(js, "function _profileHead(")
    assert "r.sport || state.sport" in head
    for helper in ("teamMarkIn(", "teamNameIn("):
        assert helper in head, helper


def test_the_row_says_which_league_it_is_from():
    js = _js()
    assert "function leagueBadge(" in js
    # A search answers with name rows since 2026-11-17 (searchRowHTML).
    assert "leagueBadge(m.sport)" in _fn(js, "function searchRowHTML(")
    css = open(os.path.join(ROOT, "web", "css", "styles.css"),
               encoding="utf-8").read()
    assert ".lg-badge" in css, "the badge has no styling at all"


def test_the_players_page_does_not_need_a_board_to_search():
    """Found by a live page-error listener while checking this change,
    2026-08-23, on the very page Ethan was searching from:

        Cannot read properties of null (reading 'recommendations')

    `renderPlayers` is ASYNC and awaits the injury board before touching
    `state.data`, so the throw lands after the await — a rejected promise
    the browser swallows. The cold-open probe wraps `switchView` in a
    try/catch, which by then has already returned, so the view reported
    clean while rendering nothing at all.

    And it never needed the board: search reads the history DB. An absent
    board costs you tonight's priced cards, not the page."""
    js = _js()
    body = _fn(js, "async function renderPlayers(")
    assert "state.data.recommendations" not in body, \
        "the board is dereferenced unguarded again"
    assert "const board = state.data || {}" in body
    # And the logs it fetches must land somewhere that exists without a
    # board, or caching them throws on the same null.
    assert "state.data.player_stats =" not in js, \
        "a searched player's logs are written into a board that may be null"
    assert "const _searchStats = {}" in js and "function playerStats(" in js


def test_the_peek_is_board_free_too():
    """A peek opens from a live row, which can be on screen before the
    board payload lands."""
    js = _js()
    assert "async function openPeek(" in js, "the peek lost its own function"
    assert "playerStats(name)" in _fn(js, "async function openPeek("), \
        "the peek must read the player endpoint, not the board payload"


def test_the_cross_league_helpers_fall_back_to_the_active_tab():
    """Every existing caller passes no sport, and must keep working: a row
    with no league is a row from the board already on screen."""
    js = _js()
    body = _fn(js, "const teamsIn = ")
    assert "sport !== state.sport" in body and "activeTeams()" in body


def test_fantasy_and_the_mock_draft_ask_football_outright():
    """Both are always NFL, and both used to inherit whichever tab the
    reader came from — a dossier opened off the MLB board asked the
    baseball endpoint for a wide receiver."""
    js = _js()
    for fn in ("_ffDossierCharts", "_mockTrend"):
        assert 'leagueLogs(name, "nfl")' in _fn(js, f"async function {fn}("), fn


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
