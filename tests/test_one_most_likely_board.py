"""One Most Likely board: every pick in one pool, four checks, a tier.

Ethan, 2026-09-26: "combine the matchup picks and most likely picks into
one big, just most likely pick area ... I don't want to lose any picks,
but I want to just be more confident in what we're selecting ... so we're
not confusing the user and don't have a million different places for a
million different picks." To the plan (the pool, the model / matchup /
market / record checks, Top · Strong · Worth a look, a touchdown lane):
"yeah do it". engine/likelyboard.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# THE SHARED BARS, NOT THE NFL'S TIGHTENED ONE. These fixtures were tuned
# to MIN_PROB 0.55 (an NFL prop showing 58.8%) and test other rules; the
# NFL's 60% bar and its holds (2026-10-31) have their own file,
# tests/test_the_nfl_board_is_tightened.py.
os.environ["QB_NFL_TIGHT"] = "off"
from engine import likelyboard as B                                  # noqa: E402
from _app import app_js  # noqa: E402  (app.js and the rooms it loads on first use)

GAME = {"home": "DET", "away": "NYJ",
        "scan": {"units": {"NYJ": {"def": {"passing": {"rank": 27}, "rushing": {"rank": 25}}},
                           "DET": {"def": {"passing": {"rank": 10}, "rushing": {"rank": 12}}}},
                 "redzone": {"DET": {"off": 12.6, "off_rel": 0.44, "def": 10.6, "def_rel": 0.2},
                             "NYJ": {"off": 6.7, "off_rel": -0.23, "def": 8.2, "def_rel": -0.07}}}}


def _result(**kw):
    base = {"games": [GAME], "recommendations": [{"player": "Amon-Ra St. Brown", "position": "WR"}],
            "scan_reads": {"NYJ@DET": {"players": [
                {"player": "Amon-Ra St. Brown", "team": "DET", "opp": "NYJ", "pos": "WR", "read": "good",
                 "label": "Good matchup", "lean": ["receptions"], "usage": {"tgt_share": 0.30}},
                {"player": "Garrett Wilson", "team": "NYJ", "opp": "DET", "pos": "WR", "read": "tough",
                 "label": "Tough matchup", "lean": ["rec_yds"]}]}},
            "most_likely": [], "matchup_picks": [], "td_scenarios": []}
    base.update(kw)
    return base


def _td(player="Amon-Ra St. Brown", prob=0.52, odds=-115, **kw):
    return {"kind": "td", "player": player, "team": "DET", "opponent": "NYJ", "market": "anytime_td",
            "side": "YES", "line": 0.5, "odds": odds, "book": "FanDuel", "model_prob": prob,
            "implied_prob": 0.50, "rz_chances": 3.1, "implied_total": 27.5, **kw}


def test_one_bet_from_two_makers_is_one_row_that_remembers_both():
    ml = dict(_td(), line=None, side="yes")          # the Most Likely board's shape
    mp = {"game": "NYJ@DET", "home": "DET", "away": "NYJ", "props": [],
          "td": [dict(_td(), matchup_score=8, matchup_lines=["NYJ’s pass defence ranks 27th of 32"])]}
    sc = dict(_td(), scenario=True, scenario_lines=["DET expected to score 27.5 by the lines"])
    b = B.build(_result(most_likely=[ml], matchup_picks=[mp], td_scenarios=[sc]))
    assert len(b["rows"]) == 1, [r["sources"] for r in b["rows"]]
    r = b["rows"][0]
    assert r["sources"] == ["likely", "matchup", "scenario"]
    assert r["case_lines"] == ["NYJ’s pass defence ranks 27th of 32", "DET expected to score 27.5 by the lines"]
    assert r["lane"] == "td" and r["game"] == "NYJ@DET"


def test_the_four_checks_and_the_tiers():
    top = _td()                                              # 52% ≥ 40%, matchup 8/8, 52 vs 50
    b = B.build(_result(most_likely=[top]))
    r = b["rows"][0]
    assert r["checks"] == {"model": True, "matchup": True, "market": True, "record": None}, r["checks"]
    assert r["tier"] == "top" and r["tier_label"] == "Top pick"
    assert r["matchup_score"] >= B.TD_CASE, "a Most Likely scorer is scored off his game's scan"
    far = _td(player="Far Off", prob=0.70, implied_prob=0.50)
    b = B.build(_result(most_likely=[far]))
    # Fifteen points or more above every book goes on paper, recorded and
    # never posted, since 2026-11-15 (engine/paperhold: picks like it said
    # 76% and hit 36%) — the market check still says why.
    held = {x["player"]: x for x in b["held"]}
    assert "Far Off" in held and not b["rows"]
    assert held["Far Off"]["checks"]["market"] is False
    assert "far above every book" in held["Far Off"]["check_notes"]["market"]
    assert held["Far Off"]["held_note"].startswith("on paper, not posted")
    near = _td(player="Near Off", prob=0.62, implied_prob=0.50)          # 12 points: the market check, no hold
    rows = {x["player"]: x for x in B.build(_result(most_likely=[near]))["rows"]}
    assert rows["Near Off"]["tier"] != "top"


def test_a_prop_is_checked_against_the_matchup_read():
    over = {"kind": "prop", "player": "Amon-Ra St. Brown", "team": "DET", "opponent": "NYJ",
            "market": "receptions", "side": "OVER", "line": 6.5, "odds": -130, "model_prob": 0.62,
            "implied_prob": 0.57}
    against = {"kind": "prop", "player": "Garrett Wilson", "team": "NYJ", "opponent": "DET",
               "market": "rec_yds", "side": "OVER", "line": 60.5, "odds": -110, "model_prob": 0.60,
               "implied_prob": 0.52}
    # Two pass catchers in football: since 21 November their coverage reads explain and count nothing
    # (likelyboard.COVERAGE_READ_SPORTS); with no measured step on the row there is nothing to call.
    rows = {r["player"]: r for r in B.build(_result(most_likely=[over, against]))["rows"]}
    for who, label in (("Amon-Ra St. Brown", "Good matchup"), ("Garrett Wilson", "Tough matchup")):
        assert rows[who]["checks"]["matchup"] is None, (who, rows[who]["check_notes"])
        assert f"the coverage read, {label}, explains the pick and is not counted" in rows[who]["check_notes"]["matchup"]
    # The same reads on two backs' carries still decide, both ways.
    backs = {"NYJ@DET": {"players": [
        {"player": "Amon-Ra St. Brown", "team": "DET", "opp": "NYJ", "pos": "RB", "read": "good",
         "label": "Good matchup", "lean": ["rush_att"]},
        {"player": "Garrett Wilson", "team": "NYJ", "opp": "DET", "pos": "RB", "read": "tough",
         "label": "Tough matchup", "lean": ["rush_yds"]}]}}
    rows = {r["player"]: r for r in B.build(_result(most_likely=[dict(over, market="rush_att"), dict(against, market="rush_yds")],
                                                    scan_reads=backs))["rows"]}
    assert rows["Amon-Ra St. Brown"]["checks"]["matchup"] is True
    assert rows["Garrett Wilson"]["checks"]["matchup"] is False
    assert "leans the other way" in rows["Garrett Wilson"]["check_notes"]["matchup"]
    assert rows["Amon-Ra St. Brown"]["tier"] in ("top", "strong")


def test_the_record_check_reads_our_own_journal():
    from engine import ledger
    conn = ledger.connect(":memory:")
    for i in range(30):
        conn.execute("INSERT INTO bets (sport, date, player, market, side, line, hit_prob, status, category) "
                     "VALUES ('nfl', ?, ?, 'receptions', 'over', 4.5, 0.65, ?, 'likely')",
                     (f"2026-W0{i % 3 + 1}", f"P{i}", "won" if i < 20 else "lost"))
    # The same bet in a second bucket is counted once.
    conn.execute("INSERT INTO bets (sport, date, player, market, side, line, hit_prob, status, category) "
                 "VALUES ('nfl', '2026-W01', 'P0', 'receptions', 'over', 4.5, 0.65, 'won', 'matchup_prop')")
    t = B.record_table(conn, "nfl")
    cell = t[("receptions", "over", 0.60)]
    assert cell["n"] == 30 and cell["hits"] == 20
    ok, words = B.record_check(t, "receptions", "over", 0.63)
    assert ok is True and "hit 67% of 30 when we said 65%" in words
    none, words = B.record_check(t, "rush_yds", "under", 0.63)
    assert none is None and "too short" in words


def test_the_tier_rule():
    assert B.tier_of({"model": True, "matchup": True, "market": True, "record": None}) == "top"
    assert B.tier_of({"model": True, "matchup": True, "market": True, "record": True}) == "top"
    assert B.tier_of({"model": True, "matchup": True, "market": None, "record": None}) == "strong"
    assert B.tier_of({"model": True, "matchup": True, "market": True, "record": False}) == "strong"
    # The box, 2026-09-26: 42 Top picks, most with no matchup read. Without
    # the matchup a pick tops out at Strong, whatever else agrees.
    assert B.tier_of({"model": True, "matchup": None, "market": True, "record": True}) == "strong"
    assert B.tier_of({"model": False, "matchup": True, "market": True, "record": True}) == "look"
    assert B.tier_of({"model": True, "matchup": False, "market": False, "record": True}) == "look"


def test_it_is_built_journaled_and_paywalled():
    build = open(os.path.join(ROOT, "nfl_build.py"), encoding="utf-8").read()
    # Step AJD hands the board the backs' snap-share moves too (engine/roletrend).
    assert 'result["likely_board"] = _lb.build(result, record=_rec, trends=snap_trends)' in build
    assert 'category="board", grade_label=_label' in build
    from engine import gate
    assert "likely_board" in gate.PAID_KEYS


def test_the_page_draws_one_board_everywhere():
    js = app_js()
    # The Most Likely page and Home draw it when the build carries it…
    assert "host.innerHTML = oneBoardHTML() + likelyScriptsHTML(rows)" in js
    assert "${oneBoardHomeHTML()}" in js
    # …the separate shelves fold into it…
    assert 'function matchupPicksHTML() {\n  if (oneBoardOn()) return "";' in js
    assert 'function tdScenariosHTML() {\n  if (oneBoardOn()) return "";' in js
    # …the game page shows this game's rows by tier in place of its old cards…
    assert "if (oneBoardOn()) return obGameHTML(g);" in js
    assert "const likelies = oneBoardOn() ? [] : gameLikely.filter" in js
    # …every row carries its four checks and its why, a touchdown says it
    # in plain words, and a row opens its own pick page.
    for bit in ('["model", "Our number"]', '["matchup", "Matchup"]', '["market", "Market"]',
                '["record", "Our record"]', # a missing probability says so rather than "1 in 10" (audit P1-9)
                "hits about ${Math.max(1, Math.round(Number(r.model_prob) * 10))} in 10",
                "((state.data || {}).likely_board || {}).rows || []);"):
        assert bit in js, bit
    # Best of the slate or By game, with lane filters.
    assert 'data-ob-view="best">${icon("trophy", 15)} Best of the slate' in js and 'data-ob-view="game">By game' in js
    assert 'localStorage.setItem("qb.obView", state.obView)' in js


def test_the_record_reads_the_board_back_by_tier():
    """Ethan, 2026-09-26: "yes do the record page next". Every board row is
    journaled on paper under 'board' with its tier as the grade; the Record
    page shows each tier's W-L, hit rate against what we claimed, and ROI."""
    from engine import ledger
    conn = ledger.connect(":memory:")
    rows = [("Top pick", "won", 0.8), ("Top pick", "won", 0.9), ("Top pick", "lost", -1.0),
            ("Strong", "lost", -1.0), ("Worth a look", "open", 0.0)]
    for i, (g, st, pnl) in enumerate(rows):
        conn.execute("INSERT INTO bets (sport, date, player, market, side, line, odds, hit_prob, stake_units, "
                     "pnl_units, status, category, grade) VALUES ('nfl', '2026-W04', ?, 'rec_yds', 'over', 24.5, "
                     "-120, 0.66, 1.0, ?, ?, 'board', ?)", (f"P{i}", pnl, st, g))
    rep = ledger.board_report(conn, sport="nfl")
    top, strong, look = rep["tiers"]
    assert [t["tier"] for t in rep["tiers"]] == list(ledger.BOARD_TIERS) == ["Top pick", "Strong", "Worth a look"]
    assert (top["w"], top["l"], top["settled"], top["actual"], top["claimed"]) == (2, 1, 3, 0.6667, 0.66)
    assert top["units"] == 0.7 and abs(top["roi"] - 0.7 / 3) < 1e-3
    assert (strong["w"], strong["l"]) == (0, 1) and look["open"] == 1 and look["actual"] is None
    assert rep["settled"] == 4 and rep["open"] == 1
    src = open(os.path.join(ROOT, "engine", "ledger.py"), encoding="utf-8").read()
    assert '"board": board_report(conn, since=since),' in src and '"board_by_sport": {' in src
    js = app_js()
    assert "+ recBoardSection(scoped ? (d.board_by_sport || {})[scope] : d.board, scope)" in js
    assert "Most Likely board · by tier" in js


def test_the_picks_tab_is_the_one_board_and_one_door_to_the_edge_picks():
    """Ethan, 2026-09-26: "any user could hop on and know exactly, 'okay,
    these are the bets I need to do'". The phone's Picks tab is the Pick of
    the Day, then Top picks, then Strong; the edge bets are one button to
    their own page, not a second copy of them."""
    js = app_js()
    tn = js[js.index("function renderTonight() {"):]
    tn = tn[:tn.index("\nfunction ", 10)]
    branch = tn[tn.index("if (oneBoardOn()) {"):tn.index("/* The Picks page in the redesign's shape")]
    assert (branch.index("${potdHeroHTML(d)}") < branch.index('<div class="section-title">Top picks')
            < branch.index('<div class="section-title">Strong'))
    assert 'data-goto="edge">Edge picks · ${plural(n, "bet")} tonight' in branch
    assert "edgeRow" not in branch and "cardHTML" not in branch, "no second copy of the edge bets"
    assert "(r.checks || {}).matchup === true" in branch, "the note is the matchup's reason, only when it backs the pick"
    guide = js[js.index("function renderLikely() {"):]
    assert "Every pick goes through four checks" in guide[:9000]


def test_the_page_and_home_follow_the_render():
    """Ethan, 2026-09-26, two renders of the Most Likely page: "For when you
    click on the most likely bets and it takes you to the full page, follow
    this render. And then obviously on the main dashboard, we want to follow
    this render as well." The hero over the stadium art, the four pills, and
    each pick as a card: rank, face with the team mark, the bet and book,
    the tags, the four checks and Why?, the price, the ring (TOP on a Top
    pick), the door and View details. Home draws the same card."""
    js = app_js()
    css = open(os.path.join(ROOT, "web", "css", "styles.css"), encoding="utf-8").read()
    hero = js[js.index("function obHeroHTML() {"):]
    hero = hero[:hero.index("\nfunction ", 10)]
    for bit in ("Most Likely <em>to Hit</em>", "Every pick in one place, tiered by how many checks agree.",
                "img/venues/variants/${art}-gold.jpg", "How we know", "How it’s ranked and what it turned down",
                'href="#record"'):
        assert bit in hero, bit
    card = js[js.index("function obCardHTML(r, rank, opts = {}) {"):]
    card = card[:card.index("\nfunction ", 10)]
    for bit in ('<span class="ob-rank">#${rank}</span>', "${obFaceHTML(r)}", "${tags}", "${obChecksHTML(r)}",
                '<span class="ob-odds">', "${obRingHTML(r)}", 'class="ob-door"', "View details"):
        assert bit in card, bit
    assert card.count("${door}") == 3, "the face, the door and View details all open the pick"
    assert '${r.tier === "top" ? "<small>TOP</small>" : ""}' in js
    assert "obCardHTML(r, i + 1, { why: false })" in js, "Home draws the same card"
    assert "note.innerHTML = obHeroHTML();" in js and ".view.ob-on > .section-title { display: none; }" in css
    assert 'const OB_SORTS = [["prob", "Highest hit rate"], ["mix", "Best of each kind first"], ["best", "Strongest matchup"], ["kick", "Kickoff"],' in js
    # A phone reads the picks first: one sideways row of pills, tiers and lanes.
    phone = css[css.index(".ob-pills, .one-board .ob-summary, .ob-filters { flex-wrap: nowrap;") - 400:]
    assert "@media (max-width: 760px)" in phone[:400]


def test_every_chip_counts_the_cards_it_shows():
    """Ethan, 2026-09-26: "It'll display we're showing 70 yard picks, but
    then we'll only show 10… it shows that we have 153 picks total, but it
    doesn't show that many." The tier chips and the kind chips are two
    filters on one list; each chip counts what it would show with the other
    as it stands; every counted pick is drawn — no fold, no closed tier —
    and a line says how many are showing and how they split."""
    js = app_js()
    css = open(os.path.join(ROOT, "web", "css", "styles.css"), encoding="utf-8").read()
    fn = lambda name: js[js.index(f"function {name}("):][:js[js.index(f"function {name}("):].index("\nfunction ", 10)]
    board, secs, games = fn("oneBoardHTML"), fn("obTierSections"), fn("obByGameHTML")
    for body in (secs, games):
        assert "foldRowsHTML" not in body and "<details" not in body, "a counted pick is never folded away"
    assert "const rows = obPicked(all, tier, f);" in board
    assert "obPicked(all, t, f).length" in board and "<span>${obPicked(all, tier, k).length}</span>" in board, \
        "each chip counts with the other filter applied"
    assert '[["all", "All tiers"], ...OB_TIERS]' in board and 'data-ob-tier="${t}"' in board
    assert "${obShowingHTML(rows, tier)}" in board
    assert 'state.obTier = b.dataset.obTier === state.obTier ? "all" : b.dataset.obTier;' in js
    assert 'obFilter: "all", obTier: "all",' in js
    # The phone card is two lines: who beside the price and ring, then the checks.
    phone = css[css.index('everything\'s very bulky'):]
    phone = phone[:phone.index("\n}\n")]
    assert 'grid-template-areas: "who odds ring" "checks checks checks";' in phone
    assert ".ob-door { display: none; }" in phone and ".ob-sec-sub { display: none; }" in phone


def test_the_record_check_says_its_numbers_and_every_check_is_coloured():
    """Ethan, 2026-09-26: "what is this our record thing and why is it not
    green? And is this something we need to fill in with data" — then, on a
    game page, "make sure it's colored how it's supposed to be". The record
    fills itself as our own picks settle; the card now says where it stands
    (7 of 20 graded, or hit 71% of 34), and ✓/✕/— read green/red/grey on
    every page that draws a pick, the game page included."""
    from engine import ledger
    conn = ledger.connect(":memory:")
    for i in range(7):
        conn.execute("INSERT INTO bets (sport, date, player, market, side, line, hit_prob, status, category) "
                     "VALUES ('nfl', '2026-W01', ?, 'rush_yds', 'over', 70.5, 0.66, 'won', 'likely')", (f"R{i}",))
    for i in range(30):
        conn.execute("INSERT INTO bets (sport, date, player, market, side, line, hit_prob, status, category) "
                     "VALUES ('nfl', '2026-W02', ?, 'receptions', 'over', 4.5, 0.65, ?, 'likely')",
                     (f"P{i}", "won" if i < 20 else "lost"))
    t = B.record_table(conn, "nfl")
    assert B.record_seen(t, "rush_yds", "over", 0.66) == {"n": 7, "need": B.RECORD_MIN_N}
    assert B.record_seen(t, "receptions", "over", 0.63) == {"n": 30, "need": 20, "rate": 0.6667, "claimed": 0.65}
    assert B.record_seen(t, "anytime_td", "over", 0.66) == {"n": 0, "need": 20}
    src = open(os.path.join(ROOT, "engine", "likelyboard.py"), encoding="utf-8").read()
    assert '"record_seen": record_seen(record, r.get("market"), _side(r), prob),' in src
    js = app_js()
    css = open(os.path.join(ROOT, "web", "css", "styles.css"), encoding="utf-8").read()
    # Reworded 2026-09-28 ("Record: 9 of 20 graded" read like a hit rate).
    assert "if (s.rate == null) return `Record: too new (${s.n} of ${s.need})`;" in js
    assert "return `Record: picks like it hit ${Math.round(s.rate * 100)}% of ${s.n}`;" in js
    assert 'k === "record" ? obRecordLabel(r) : label' in js
    # The colours are not scoped to one page.
    assert "\n.ob-check.yes { color: var(--good); }" in css and "\n.ob-check.no { color: var(--bad); }" in css
    assert ".one-board .ob-check.yes" not in css
    assert '<div id="gp-sec-matchup" class="matchup-picks one-board">' in js
    assert "${obTierSections(rows, { sort: false })}" in js, "no sort box on the game page: nothing wires it there"


def test_every_sport_gets_the_board_with_its_own_matchup_read():
    """Ethan, 2026-09-26: "we need to make sure that every other sport that
    has the Qellys' top picks is getting the same remodel". The board is
    built on every sport's build; what the matchup check reads is the
    sport's own — the scan in hockey, the scan or the projection's
    Matchup step in baseball and (Ethan, 2026-10-14, "do 1-11") football,
    and in basketball (2026-10-20, Ethan: "make sure NBA has the same") the
    NBA scan's read, else the projection's Matchup step: what tonight's
    defence allows at the share measured to reach one player
    (engine/hoopsdvp; 2026-10-14, it said "no read yet" while the
    projection read the defence). A sport with no read says so, and its
    picks top out at Strong."""
    assert B.MATCHUP_SOURCE == {"nfl": "scan+model", "cfb": "scan+model", "mlb": "scan+model", "nhl": "scan",
                                "nba": "scan+model", "wnba": "scan+model", "cbb": "scan+model"}
    def rec(player, market, mult, why="opp starter K% +12%"):
        return {"player": player, "market": market,
                "chain": {"base": 1.0, "steps": [{"key": "park", "mult": 1.02},
                                                 {"key": "matchup", "mult": mult, "why": why}]}}
    def ml(player, market, side, prob=0.66, odds=-190):
        return {"player": player, "team": "NYY", "market": market, "side": side, "line": 5.5,
                "model_prob": prob, "odds": odds, "kind": "prop"}
    result = {"games": [], "recommendations": [rec("Cole", "strikeouts", 1.08), rec("Judge", "hits", 0.99),
                                               rec("Soto", "total_bases", 0.94)],
              "most_likely": [ml("Cole", "strikeouts", "over"), ml("Judge", "hits", "over"),
                              ml("Soto", "total_bases", "over"), ml("Nobody", "hits", "over")]}
    board = B.build(result, record={}, sport="mlb")
    by = {r["player"]: r for r in board["rows"]}
    assert board["matchup_source"] == "scan+model"
    assert by["Cole"]["checks"]["matchup"] is True and "+8%" in by["Cole"]["check_notes"]["matchup"]
    assert by["Cole"]["tier"] == "top"
    assert by["Judge"]["checks"]["matchup"] is None and "not enough to call" in by["Judge"]["check_notes"]["matchup"]
    assert by["Soto"]["checks"]["matchup"] is False
    assert by["Nobody"]["checks"]["matchup"] is None
    # An under reads the step the other way.
    under = B.build({"games": [], "recommendations": [rec("Cole", "strikeouts", 0.92)],
                     "most_likely": [ml("Cole", "strikeouts", "under")]}, record={}, sport="mlb")
    assert under["rows"][0]["checks"]["matchup"] is True
    # Basketball: the projection's measured Matchup step backs a pick, and
    # a pick with no step is said and stays under Top.
    hoops = B.build({"games": [], "recommendations": [rec("Brunson", "pts", 1.06, "BOS allow 118 a game"),
                                                      rec("Hart", "reb", 1.01)],
                     "most_likely": [ml("Brunson", "pts", "over"), ml("Hart", "reb", "over"),
                                     ml("Bridges", "pts", "over")]}, record={}, sport="nba")
    hb = {r["player"]: r for r in hoops["rows"]}
    # The NBA scan's read decides where it has one (2026-10-20); with no
    # reads on the board the projection's step decides, as before.
    assert hoops["matchup_source"] == "scan+model"
    assert hb["Brunson"]["checks"]["matchup"] is True and "+6%" in hb["Brunson"]["check_notes"]["matchup"]
    read = {"NYK@BOS": {"players": [{"player": "Brunson", "team": "NYK", "read": "tough",
                                      "label": "Tough matchup", "lean": ["pts"]}]}}
    leaned = B.build({"games": [], "scan_reads": read,
                      "recommendations": [rec("Brunson", "pts", 1.06, "BOS allow 118 a game")],
                      "most_likely": [dict(ml("Brunson", "pts", "over"), team="NYK")]}, record={}, sport="nba")
    assert leaned["rows"][0]["checks"]["matchup"] is False, leaned["rows"][0]["check_notes"]
    assert "leans the other way" in leaned["rows"][0]["check_notes"]["matchup"]
    assert hb["Hart"]["checks"]["matchup"] is None and "not enough to call" in hb["Hart"]["check_notes"]["matchup"]
    assert hb["Bridges"]["checks"]["matchup"] is None and hb["Bridges"]["tier"] != "top"
    assert hb["Bridges"]["check_notes"]["matchup"] == "the model has no matchup step for this market"
    # A sport with no read at all: said, and nothing above Strong.
    none = B.build({"games": [], "most_likely": [ml("Somebody", "points", "over")]}, record={}, sport="ufc")
    r = none["rows"][0]
    assert none["matchup_source"] == "none" and r["checks"]["matchup"] is None
    assert r["check_notes"]["matchup"] == "no matchup read for this sport yet" and r["tier"] == "strong"
    # The builds attach and journal it.
    for build, sport in (("mlb_build.py", "'mlb'"), ("nba_build.py", "args.league"), ("cfb_build.py", "'cfb'")):
        src = open(os.path.join(ROOT, build), encoding="utf-8").read()
        assert f"_lb.attach({'result' if build == 'mlb_build.py' else 'out'}, {sport})" in src, build
        assert "_lb.journal(lconn, " in src, build
    # Off football the kind chips are the sport's own markets.
    js = app_js()
    assert "if (!obFootball()) return `m:${m}`;" in js and "const filters = obFilterList(all);" in js
    assert 'if (src === "none") return "no matchup read for this sport yet, so its picks top out at Strong";' in js



def test_a_losing_pick_comes_off_only_when_our_reads_also_say_no():
    """Ethan, 2026-10-04: "I don't wanna take picks off bc they are going bad
    only if they also don't link to what we are trying to achieve." Losing
    alone keeps a pick; losing AND the matchup leaning the other way takes
    it off, into the held list with the reason; a posted pick never."""
    against = {"kind": "prop", "player": "Garrett Wilson", "team": "NYJ", "opponent": "DET", "sources": ["likely"],
               "market": "rush_yds", "side": "OVER", "line": 60.5, "odds": -110, "model_prob": 0.66,
               "implied_prob": 0.52}
    backs = {"NYJ@DET": {"players": [
        {"player": "Amon-Ra St. Brown", "team": "DET", "opp": "NYJ", "pos": "RB", "read": "good",
         "label": "Good matchup", "lean": ["rush_att"]},
        {"player": "Garrett Wilson", "team": "NYJ", "opp": "DET", "pos": "RB", "read": "tough",
         "label": "Tough matchup", "lean": ["rush_yds"]}]}}
    # Two backs' carries: a pass catcher's read is a coverage read and counts nothing in football
    # since 21 November (likelyboard.COVERAGE_READ_SPORTS), so this rule is shown on backs.
    backed = {"kind": "prop", "player": "Amon-Ra St. Brown", "team": "DET", "opponent": "NYJ", "sources": ["likely"],
              "market": "rush_att", "side": "OVER", "line": 6.5, "odds": -130, "model_prob": 0.70,
              "implied_prob": 0.57}
    losing = {"nfl": {"groups": {"list|over": {"k": 0.5, "n": 80, "hit": 0.50, "claimed": 0.66}}}}
    b = B.build(_result(most_likely=[dict(against), dict(backed)], scan_reads=backs), calibration=losing)
    shown = {r["player"] for r in b["rows"]}
    assert shown == {"Amon-Ra St. Brown"}, "losing, but the matchup backs him: he stays"
    assert [r["player"] for r in b["held"]] == ["Garrett Wilson"]
    assert "matchup read leans the other way" in b["held"][0]["held_note"]
    # The matchup against him, but no proven losing record: he stays.
    b = B.build(_result(most_likely=[dict(against)], scan_reads=backs))
    assert [r["player"] for r in b["rows"]] == ["Garrett Wilson"] and b["held"] == []
    # Already posted: never taken off.
    b = B.build(_result(most_likely=[dict(against, locked=True)], scan_reads=backs), calibration=losing)
    assert [r["player"] for r in b["rows"]] == ["Garrett Wilson"] and b["held"] == []

def test_a_pick_corrected_under_even_comes_off_unless_the_matchup_backs_it():
    """Ethan, 2026-10-07: "take picks off once they drop under 50% unless we
    have data to back the other side even tho its less confident. we cant
    stop a bet from posting bc its bellow 55%." On the box Justice Hill's
    under read 49% after the record's correction and still sat on the
    board. Under 50% after the correction: held back with the reason —
    unless the matchup read backs it. 50-55% stays. Touchdowns (bar 40%)
    and posted picks are never judged on it."""
    plain = {"kind": "prop", "player": "Nobody", "team": "NYJ", "opponent": "DET", "sources": ["likely"],
             "market": "rec_yds", "side": "OVER", "line": 40.5, "odds": 130, "model_prob": 0.60,
             "implied_prob": 0.43}
    # (Backed on a back's carries: a pass catcher's coverage read counts nothing in football since 21 November.)
    backed = dict(plain, player="Amon-Ra St. Brown", team="DET", opponent="NYJ", market="rush_att", line=6.5)
    reads = {"NYJ@DET": {"players": [{"player": "Amon-Ra St. Brown", "team": "DET", "opp": "NYJ", "pos": "RB",
                                      "read": "good", "label": "Good matchup", "lean": ["rush_att"]}]}}
    losing = {"nfl": {"groups": {"list|over": {"k": 0.3, "n": 80, "hit": 0.45, "claimed": 0.62}}}}
    b = B.build(_result(most_likely=[dict(plain), dict(backed)], scan_reads=reads), calibration=losing)
    held = {r["player"]: r for r in b["held"]}
    assert set(held) == {"Nobody"}, [(r["player"], r["model_prob"]) for r in b["rows"] + b["held"]]
    assert float(held["Nobody"]["model_prob"]) < B.DROP_FLOOR
    assert "under 50%, and no matchup read backs it" in held["Nobody"]["held_note"]
    assert [r["player"] for r in b["rows"]] == ["Amon-Ra St. Brown"], "the matchup backs him: he stays"
    # Pulled only to the 50s: stays, Worth a look.
    mild = {"nfl": {"groups": {"list|over": {"k": 0.6, "n": 80, "hit": 0.52, "claimed": 0.62}}}}
    b = B.build(_result(most_likely=[dict(plain)]), calibration=mild)
    assert [r["player"] for r in b["rows"]] == ["Nobody"] and b["held"] == []
    assert B.DROP_FLOOR <= float(b["rows"][0]["model_prob"]) < 0.55 and b["rows"][0]["tier"] == "look"
    # Posted: never taken off.
    b = B.build(_result(most_likely=[dict(plain, locked=True)]), calibration=losing)
    assert b["held"] == []
    # A touchdown at 42% lives under 50% by nature.
    b = B.build(_result(most_likely=[_td(prob=0.42, odds=150)]))
    assert b["held"] == [] and len(b["rows"]) == 1
    js = app_js()
    assert "under 50% with nothing else behind it" in js


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
