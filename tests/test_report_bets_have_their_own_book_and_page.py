"""Every bet and parlay the game reports post: their own book on the Record
page, and a page of their own.

Ethan, 2026-11-16: "all bets and parlays made from the game reports should be
categorized as 'report' bets under each sport on the record page and also we
should have a page like the most likely bets page but all game report parlays
and bets."

engine/reportbets reads the bets a finished report shows (its picks card, its
matchup reads' picks, its breakout candidates' and fades' picks), each matched
to the board row it came from and tagged with where the report shows it; the
board carries them as `report_bets` (paid); the pass that journals every
board's parlays writes them to the record under `report`, the Most Likely way.
The record export carries the book pooled and per sport with its receipts, and
the Record page draws it with the reports' parlays as "The Game Report Picks
and Parlays" (record.js recReportBook), in no other book's total. The Report Picks page lists them
game by game with each game's tickets (js/reportpicks.js).
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import reportbets as RB  # noqa: E402

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
RECORD = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
PAGE = (ROOT / "web" / "js" / "reportpicks.js").read_text(encoding="utf-8")
HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
REPORT_JS = ROOT / "web" / "js" / "report.js"

ROW = {"kind": "prop", "player": "Jaylen Brown", "team": "BOS", "opponent": "IND", "market": "assists",
       "market_label": "Assists", "side": "Over", "line": 2.5, "odds": -150, "book": "DraftKings",
       "model_prob": 0.64, "headshot": "https://x/jb.png", "tier_label": "Strong", "game_date": "2026-11-16",
       "reasons": ["a long note the list need not carry"]}
READ = {"player": "Pascal Siakam", "team": "IND", "pos": "F", "headshot": "https://x/ps.png", "read": "breakout",
        "matchup_pick": {"market": "points", "market_label": "Points", "side": "over", "line": 20.5, "odds": -115,
                         "book": "FanDuel", "model_prob": 0.58}}
GAME_ROW = {"kind": "game", "player": "BOS ML", "pick_label": "Celtics ML", "team": "BOS", "market": "moneyline",
            "bet_type": "moneyline",
            "side": "", "line": None, "odds": -140, "book": "BetMGM", "model_prob": 0.6, "matchup": "IND @ BOS"}


def _sections():
    from engine.gameresults import bet_of, read_bet
    jb, ps, ml = bet_of(ROW), read_bet(READ), bet_of(GAME_ROW)
    return [
        {"key": "card", "blocks": [{"type": "picks", "items": [{"rank": 1, "bet": jb}, {"rank": 2, "bet": ml},
                                                                {"rank": 3}]}]},
        {"key": "verdict", "blocks": [{"type": "winner", "team": "BOS"}]},
        {"key": "matchups", "blocks": [{"type": "verdicts", "items": [{"verdict": "favorable", "bet": jb}]}]},
        {"key": "watch", "blocks": [{"type": "verdicts", "items": [{"verdict": "up", "bet": ps},
                                                                   {"verdict": "down", "bet": dict(jb, side="under")}]}]},
    ]


def test_each_bet_the_report_shows_once_with_its_price_and_where_it_shows():
    rows = RB.bets_of(_sections(), RB.pool([ROW, GAME_ROW], [READ]))
    by = {(r.get("player"), r["market"], str(r.get("side") or "").lower()): r for r in rows}
    assert len(rows) == 4, rows
    jb = by[("Jaylen Brown", "assists", "over")]
    assert jb["sources"] == ["card", "read"], "his card pick is his read's pick too: one row, both places"
    assert (jb["odds"], jb["book"], jb["model_prob"], jb["tier_label"]) == (-150, "DraftKings", 0.64, "Strong")
    assert "reasons" not in jb, "the list keeps what the page shows and the record journals"
    ps = by[("Pascal Siakam", "points", "over")]
    assert ps["sources"] == ["breakout"] and ps["team"] == "IND" and ps["headshot"] == "https://x/ps.png"
    assert (ps["odds"], ps["model_prob"], ps["position"]) == (-115, 0.58, "F"), "the read's own pick, its face on it"
    assert by[("Jaylen Brown", "assists", "under")]["sources"] == ["fade"], "a fade's pick is its own bet"
    ml = by[("BOS ML", "moneyline", "")]
    assert ml["kind"] == "game" and ml["odds"] == -140 and ml["matchup"] == "IND @ BOS"
    assert ml["pick_label"] == "Celtics ML", "the row's own words for a game bet (app.js deckPickRow reads them)"
    assert RB.bets_of([{"key": "card", "blocks": [{"type": "picks", "items": [{"bet": {"market": "assists",
             "side": "over", "line": 1.5, "player": "No Row"}}]}]}])[0] == {
        "player": "No Row", "market": "assists", "side": "over", "line": 1.5, "sources": ["card"]}, \
        "a bet with no board row stays on the list, with no price for the record to take"


def test_the_board_carries_them_and_the_reports_no_longer_do():
    result = {"game_reports": [{"game": "IND@BOS", "away": "IND", "home": "BOS",
                                "_bets": RB.bets_of(_sections(), RB.pool([ROW, GAME_ROW], [READ]))},
                               {"game": "NYK@PHI", "away": "NYK", "home": "PHI"}]}
    assert RB.attach(result) == 4
    assert all("_bets" not in r for r in result["game_reports"])
    assert {b["game"] for b in result[RB.KEY]} == {"IND@BOS"}
    assert all(b["home"] == "BOS" and b["away"] == "IND" for b in result[RB.KEY])
    empty = {"game_reports": [{"game": "A@B"}], RB.KEY: [{"stale": 1}]}
    assert RB.attach(empty) == 0 and RB.KEY not in empty, "no bets, no list left behind"
    gr = (ROOT / "engine" / "gamereport.py").read_text(encoding="utf-8")
    assert "bets = reportbets.bets_of(sections if legs_card is None else [legs_card]," in gr
    assert '**({"_bets": bets} if bets else {}),' in gr, "every league's report, in the step they share"
    lr = (ROOT / "engine" / "leaguereport.py").read_text(encoding="utf-8")
    assert gr.count("n_bets = _lift_bets(result)") == 1 and lr.count("n_bets = _lift_bets(result)") == 1
    from engine import gate
    assert RB.KEY in gate.PAID_KEYS, "the picks under another name: paid"


def test_the_record_journals_them_in_their_own_book_the_most_likely_way():
    from engine import ledger
    conn = ledger.connect(":memory:")
    rows = [dict(r, game="IND@BOS") for r in RB.bets_of(_sections(), RB.pool([ROW, GAME_ROW], [READ]))]
    rows.append({"player": "No Price", "market": "assists", "side": "over", "line": 1.5, "sources": ["card"],
                 "model_prob": 0.7, "game": "IND@BOS"})
    board = {"date": "2026-11-16", "games": [], RB.KEY: rows}
    n = RB.journal(conn, board, "nba")
    got = conn.execute("SELECT player, market, side, category, stake_units, stake_dollars FROM bets").fetchall()
    assert n == 3 and len(got) == 3, [tuple(g) for g in got]
    assert {g[3] for g in got} == {"report"}
    assert all(g[4] == 0.1 and not g[5] for g in got), "a flat 0.1 unit, no money"
    assert {(g[0], g[1], g[2]) for g in got} == {("Jaylen Brown", "assists", "OVER"), ("BOS", "moneyline", "OVER"),
                                                 ("Pascal Siakam", "points", "OVER")}, \
        "a game bet keyed off its club; the fade's under and No Price carry no price: no bet"
    assert RB.journal(conn, board, "nba") == 0, "a pick already in the book is not written twice"
    # Each under the first place its report shows it, in the report's words (PICKSRC1): the record's
    # split by label then says how each kind has done. A row naming no place keeps the old label.
    assert dict(conn.execute("SELECT player, grade FROM bets").fetchall()) == {
        "Jaylen Brown": "Our picks", "BOS": "Our picks", "Pascal Siakam": "Breakout candidate"}
    assert RB.first_source({"sources": ["read", "card"]}) == "card" and RB.first_source({"sources": ["fade"]}) == "fade"
    assert RB.first_source({}) == "" and RB.SOURCE_WORDS.get("", RB.GRADE_BEFORE) == "Report pick"
    old = {"player": "Old Row", "team": "BOS", "market": "reb", "side": "over", "line": 4.5, "odds": -120,
           "book": "DraftKings", "model_prob": 0.6, "game": "IND@BOS"}
    assert RB.journal(conn, {"date": "2026-11-16", "games": [], RB.KEY: [old]}, "nba") == 1
    assert conn.execute("SELECT grade FROM bets WHERE player='Old Row'").fetchone()[0] == "Report pick"
    # A pick still open under the old label takes its kind's the next time its board is journaled (the
    # NFL's Sunday picks, written on Thursday); a graded row keeps what it was graded as.
    conn.execute("UPDATE bets SET grade='Report pick'")
    conn.execute("UPDATE bets SET status='won' WHERE player='Jaylen Brown'")
    assert RB.journal(conn, board, "nba") == 0
    assert dict(conn.execute("SELECT player, grade FROM bets").fetchall()) == {
        "Jaylen Brown": "Report pick", "BOS": "Our picks", "Pascal Siakam": "Breakout candidate", "Old Row": "Report pick"}
    assert ledger.REPORT_CATEGORY == RB.CATEGORY
    assert RB.CATEGORY not in ledger.RECOMMENDED_CATEGORIES, "a lens on other books' picks: in no chip or total"
    pl = (ROOT / "engine" / "parlayledger.py").read_text(encoding="utf-8")
    assert "reportbets.journal(conn, board, sport)" in pl and "board = json.loads(path.read_text())" in pl
    src = (ROOT / "engine" / "ledger.py").read_text(encoding="utf-8")
    for k in ('"report": performance(conn, category=REPORT_CATEGORY, since=since),', '"report_by_sport": {',
              '"report_recent": recent_settled(conn, REPORT_RECENT_LIMIT, category=REPORT_CATEGORY,'):
        assert k in src, k


def _node(js):
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        return None
    out = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


STUBS = ("const esc = (s) => String(s == null ? '' : s).replace(/[&<>\"']/g, (c) => '&#' + c.charCodeAt(0) + ';');"
         "const escapeHtml = esc, escapeAttr = esc; const MINUS = '−';"
         "const icon = (n) => `<i data-ic=\"${n}\"></i>`; const PARLAY_RATE_FLOOR = 10;"
         "const plural = (n, one, many) => `${n} ${n === 1 ? one : (many || one + 's')}`;"
         "const trueMinus = (s) => String(s); const toneOf = (v) => (v > 0 ? 'pos' : v < 0 ? 'neg' : '');"
         "const american = (o) => (o > 0 ? '+' : '') + o; const lgCode = (s) => String(s).toUpperCase();"
         "const marketWord = (m) => ({ assists: 'Assists', receptions: 'Receptions', reb: 'Rebounds' })[m] || m;"
         "const formatGameDate = (d) => d;"
         "function recTile(k, v, sub) { return `<tile k=\"${k}\" v=\"${v}\">${sub || ''}</tile>`; }"
         "const SPORT_META = { nfl: { name: 'NFL' }, nba: { name: 'NBA' }, cfb: { name: 'College Football' } };\n")


def test_the_record_page_draws_the_reports_picks_and_parlays_in_one_section():
    """Ethan, 2026-11-16: "on the record page I want it to be labeled 'The Game
    Report Picks and Parlays' and it will record the game report bets and picks
    both td and player props from all sports." One section above the folds
    (record.js recReportBook): the picks by kind off the book's market split,
    the newest picks, the parlays and pairs; a league's own, or every league."""
    i = RECORD.index("const tlAmerican = ")
    code = RECORD[i:RECORD.index("/* The Most Likely paper record.")]
    nfl = {"settled": 9, "open": 3, "wins": 6, "losses": 3, "pushes": 1, "net_units": 0.21,
           "by_market": {"receptions": {"w": 4, "l": 1, "net_u": 0.25}, "anytime_td": {"w": 1, "l": 2, "net_u": -0.13},
                         "spread": {"w": 1, "l": 0, "net_u": 0.09}}}
    nba = {"settled": 39, "open": 0, "wins": 28, "losses": 11, "pushes": 0, "net_units": 0.34,
           "by_market": {"reb": {"w": 14, "l": 4, "net_u": 0.3}, "assists": {"w": 14, "l": 7, "net_u": 0.04}}}
    pooled = {"settled": 48, "open": 16, "wins": 34, "losses": 14, "pushes": 1, "net_units": 0.55,
              "by_market": {**nfl["by_market"], **nba["by_market"]}}
    by_sport = {"nba": nba, "cfb": {"settled": 0, "open": 13, "wins": 0, "losses": 0, "by_market": {}}, "nfl": nfl}
    recent = [{"date": "2026-W11", "sport": "nfl", "player": "Jahmyr Gibbs", "market": "anytime_td", "side": "OVER",
               "line": 0.5, "odds": -150, "status": "won"},
              {"date": "2026-W11", "sport": "nfl", "player": "Amon-Ra St. Brown", "market": "receptions",
               "side": "OVER", "line": 6.5, "odds": -140, "status": "lost"},
              {"date": "2026-11-15", "sport": "nba", "player": "Jaylen Brown", "market": "assists", "side": "OVER",
               "line": 2.5, "odds": -150, "status": "won"}]
    block = {"graded": 4, "wins": 1, "losses": 3, "net_units": -0.8, "open": 2, "since": "2026-W10", "chance": 0.3,
             "one_away": 2, "legs": {"graded": 12, "won": 8, "lost": 4, "chance": 0.66}, "markets": [], "recent": []}
    parlays = {"nfl": {"three": block, "scorers": dict(block, graded=2, wins=1, net_units=3.5)}, "nba": {"three": block}}
    x = lambda rep: json.dumps({"rep": rep, "bySport": by_sport, "recent": recent, "parlays": parlays})
    got = _node(STUBS + code + f"""
      process.stdout.write(JSON.stringify([recReportBook({x(nfl)}, 'nfl'), recReportBook({x(pooled)}, ''),
        recReportBook({{ rep: null, bySport: {{}}, recent: [], parlays: null }}, 'nhl')]));""")
    if got is None:
        return
    nfl_html, pooled_html, none = got
    assert "The Game Report Picks and Parlays" in nfl_html and "every pick and parlay our NFL game reports" in nfl_html
    assert 'k="Picks that hit" v="6 of 9"' in nfl_html and "67% · +0.21u at 0.1 unit a pick · 1 push" in nfl_html
    assert 'k="Still riding" v="3"' in nfl_html
    for kind, line in (("Player props", "<b>4 of 5</b> hit · 80%"), ("Touchdown picks", "<b>1 of 3</b> hit · 33%"),
                       ("Game bets", "<b>1 of 1</b> hit · 100%")):
        assert kind in nfl_html and line in nfl_html, kind
    assert nfl_html.index("Player props") < nfl_html.index("Touchdown picks") < nfl_html.index("Game bets")
    assert "Jahmyr Gibbs to score a touchdown" in nfl_html and "Amon-Ra St. Brown over 6.5 Receptions" in nfl_html
    assert "Jaylen Brown" not in nfl_html, "the league's own picks"
    assert "Three-leg parlays" in nfl_html and "Touchdown pairs" in nfl_html, "and its parlays and pairs"
    # Since 8 December 2026 the main record adds the reports' own picks, their parlays and the SGPX in, once each.
    assert "The Record page’s main record counts each pick and ticket" in nfl_html and "once: a card pick" in nfl_html
    assert "none of it is staked or added into the books’ totals" not in nfl_html
    assert "Picks · every league" in pooled_html and "Touchdown and goal-scorer picks" in pooled_html
    assert "Picks, league by league" in pooled_html and "Parlays and pairs, league by league" in pooled_html
    league_rows = pooled_html[pooled_html.index("Picks, league by league"):pooled_html.index("Parlays and pairs")]
    assert league_rows.index("<b>NFL</b>") < league_rows.index("<b>NBA</b>") < league_rows.index("<b>CFB</b>"), \
        "the site's league order"
    assert "13 riding" in league_rows, "a league with nothing graded yet says how many ride"
    assert "<b>NFL</b> Jahmyr Gibbs" in pooled_html and "<b>NBA</b> Jaylen Brown" in pooled_html
    assert none == ""
    assert "By where the report showed it" not in nfl_html, "one label alone (the old one) is no split"
    # The picks by where the report showed them (PICKSRC1): the book's own split by label.
    split = dict(nba, by_grade={"Our picks": {"w": 9, "l": 3, "net_u": 0.2}, "Matchup read": {"w": 4, "l": 4, "net_u": -0.05},
                                "Fade": {"w": 0, "l": 0, "net_u": 0}, "Report pick": {"w": 15, "l": 4, "net_u": 0.19}})
    one = dict(nba, by_grade={"Report pick": {"w": 28, "l": 11, "net_u": 0.34}})
    got2 = _node(STUBS + code + f"""
      process.stdout.write(JSON.stringify([recReportBook({x(split)}, 'nba'), recReportBook({x(one)}, 'nba'),
        rpSourcesHTML({{ by_grade: {{ "Our picks": {{ w: 3, l: 1, net_u: 0.1 }} }} }})]));""")
    with_split, old_only, lone = got2
    assert "By where the report showed it" in with_split
    part = with_split[with_split.index("By where the report showed it"):]
    assert "<b>9 of 12</b> hit · 75%" in part and "<b>4 of 8</b> hit · 50%" in part and "<b>15 of 19</b> hit · 79%" in part
    assert part.index("Our picks") < part.index("Matchup reads") < part.index("Earlier picks, every kind together")
    assert "Fades" not in part, "a kind with nothing graded has no row"
    assert "By where the report showed it" not in old_only and lone == "", "a split is two rows or more"
    # The Record page draws the picks on its Game reports tab and the parlays on its Parlays tab (8 December 2026).
    assert "const reportPicks = recReportPicksBook({ rep: scoped ? (d.report_by_sport || {})[scope] : d.report," in RECORD
    assert 'const reports = reportPicks + (scoped ? recFactsSlot(scope) : "");' in RECORD
    assert "recReportSection" not in RECORD, "drawn once, above the folds, not again inside one"
    css = (ROOT / "web" / "css" / "record.css").read_text(encoding="utf-8")
    assert ".rec-report .rr-pos { color: var(--good);" in css and ".rec-rp-head {" in css


def test_report_picks_has_a_door_everywhere_a_page_does():
    assert 'data-view="reportpicks" id="reportpicks-tab"' in HTML and '<section class="view" id="view-reportpicks">' in HTML
    assert '<div id="reportpicks-body"></div>' in HTML
    assert ('function renderReportPicks(...a) { return roomCall(renderReportPicks, "renderReportPicks", '
            '"js/reportpicks.js", "css/reportpicks.css", a); }') in APP
    assert '  if (name === "reportpicks") renderReportPicks();' in APP
    assert '["reportpicks-body", () => renderReportPicks(), true],' in APP
    for lst in ('const VIEW_ORDER = [', 'const BOARD_VIEWS = [', 'const SWIPE_VIEWS = ['):
        i = APP.index(lst)
        assert '"reportpicks"' in APP[i:APP.index("];", i)], lst
    assert '"view:longshots", "view:reportpicks"' in APP, "the phone's menu, where the Parlays page sat"
    assert 'ufc: ["reportpicks",' in APP, "a fight card has no game reports"
    assert '"js/reportpicks.js", "css/reportpicks.css",' in (ROOT / "engine" / "shrink.py").read_text(encoding="utf-8")
    assert '"/js/reportpicks.js", "/css/reportpicks.css",' in (ROOT / "web" / "sw.js").read_text(encoding="utf-8")


def test_the_page_lays_each_game_out_with_its_picks_then_its_tickets():
    """Ethan, 2026-11-16: "organize the page better to make it easier to read and
    go through." Each game is a card folded to one line (when, what it carries,
    and once final how its picks and tickets went); today's tab groups the games
    by where they stand, the next one open."""
    rows = [dict(r, game="IND@BOS", home="BOS", away="IND")
            for r in RB.bets_of(_sections(), RB.pool([ROW, GAME_ROW], [READ]))]
    knicks = [{"player": "Jalen Brunson", "market": "points", "side": "Over", "line": 24.5, "game": "NYK@PHI"},
              {"player": "Josh Hart", "market": "rebounds", "side": "Over", "line": 8.5, "game": "NYK@PHI"}]
    d = {"games": [{"away": "NYK", "home": "PHI", "date": "2026-11-16",
                    "live": {"state": "final", "away_score": 100, "home_score": 108}},
                   {"away": "IND", "home": "BOS", "date": "2026-11-16", "kickoff": "19:30"},
                   {"away": "LAL", "home": "GSW", "date": "2026-11-16", "live": {"state": "live"}}],
         "report_bets": rows + knicks,
         "game_parlays": {"games": [{"away": "IND", "home": "BOS", "threes": [{}, {}], "scorers": [{}]},
                                    {"away": "NYK", "home": "PHI", "threes": [{"legs": [{}, {}]}, {"legs": [{}]}],
                                     "scorers": []},
                                    {"away": "LAL", "home": "GSW", "threes": [{"legs": [{}]}], "scorers": []}]}}
    rec = {"report_by_sport": {"nba": {"settled": 5, "wins": 3, "losses": 2, "net_units": -0.1}},
           "two_leg": {"game": {"three": {"by_sport": {"nba": {"graded": 6, "wins": 1}}}, "scorers": {"by_sport": {"nfl": {"graded": 9, "wins": 2}}},
                                 "scorers3": {"by_sport": {"nfl": {"graded": 4, "wins": 1}, "nhl": {"graded": 5, "wins": 1}}}}}}
    got = _node(STUBS + """
      const state = { sport: 'nba' };
      const teamName = (t) => ({ BOS: 'Celtics', IND: 'Pacers', NYK: 'Knicks', PHI: '76ers', LAL: 'Lakers', GSW: 'Warriors' })[t] || t;
      const whenLabel = (dt, k) => k ? 'Tonight 7:30 PM' : '';
      const gameId = (g) => `${g.date}_${g.away}@${g.home}`;
      const likelyOpen = (r) => ` data-open="likely:${r.player}"`;
      const deckPickRow = (r, o) => `<row ${o.door}>${r.player}|${o.note}</row>`;
      const resFinal = (g) => (g.live || {}).state === 'final' ? { away: g.live.away_score, home: g.live.home_score } : null;
      const reportResults = (g) => resFinal(g) ? { grade: (b) => ({ status: b.player === 'Jalen Brunson' ? 'won' : 'lost' }),
                                                   ticket: (legs) => ({ status: legs.length > 1 ? 'won' : 'lost' }) } : null;
      let SPOILED = false; const spoiledG = () => SPOILED;
      """ + PAGE + f"""
      const d = {json.dumps(d)};
      const bos = rpGameHTML(d, 'IND@BOS', d.report_bets.filter((r) => r.game === 'IND@BOS'), d.game_parlays.games[0], true);
      const phi = rpGameHTML(d, 'NYK@PHI', d.report_bets.filter((r) => r.game === 'NYK@PHI'), d.game_parlays.games[1], false);
      const empty = rpGameHTML(d, 'LAL@GSW', [], d.game_parlays.games[2], false);
      const byGame = new Map([['NYK@PHI', {{ bets: d.report_bets.filter((r) => r.game === 'NYK@PHI'), tix: d.game_parlays.games[1] }}],
                              ['IND@BOS', {{ bets: d.report_bets.filter((r) => r.game === 'IND@BOS'), tix: d.game_parlays.games[0] }}],
                              ['LAL@GSW', {{ bets: [], tix: d.game_parlays.games[2] }}]]);
      const today = rpTodayHTML(d, byGame, ['NYK@PHI', 'IND@BOS', 'LAL@GSW']);
      const only = rpTodayHTML(d, new Map([...byGame].filter(([k]) => k !== 'IND@BOS')), ['NYK@PHI', 'LAL@GSW']);
      SPOILED = true;
      const hidden = rpGameHTML(d, 'NYK@PHI', d.report_bets.filter((r) => r.game === 'NYK@PHI'), d.game_parlays.games[1], false);
      process.stdout.write(JSON.stringify([bos, phi, empty, today, hidden, rpRecordLine({json.dumps(rec)}, 'nba'),
                                           rpRecordLine({{}}, 'nba'), rpRecordLine({json.dumps(rec)}, 'nfl'),
                                           rpRecordLine({json.dumps(rec)}, 'nhl'), only]));""")
    if got is None:
        return
    bos, phi, empty, today, hidden, line, none, nfl_line, nhl_line, only = got
    assert '<details class="rpk-game" id="rpk-LAL-GSW" open>' in only and "Still to play" not in only, "with none to come, the one being played"
    assert '<details class="rpk-game" id="rpk-IND-BOS" open>' in bos and "<b>Pacers at Celtics</b>" in bos
    assert "Tonight 7:30 PM · 4 picks · 2 parlays · 1 scorer parlay" in bos
    assert 'data-gid="2026-11-16_IND@BOS">Open the report</button>' in bos, "the game opens with its report"
    # A pick's line says where else the report makes its case: the card's own pick says nothing ("Our
    # picks" was on every row), a card pick a read also backs says so, a read's own pick names itself.
    assert '<row  data-open="likely:Jaylen Brown">Jaylen Brown|Also a matchup read</row>' in bos
    assert "Pascal Siakam|Breakout candidate</row>" in bos and "|Fade</row>" in bos
    assert "|Our picks" not in bos and "BOS ML|</row>" in bos, bos
    assert bos.index(">Picks</h4>") < bos.index(">Parlays</h4>") < bos.index('data-rpk-tix="IND@BOS"')
    assert '<div class="rpk-tix" data-rpk-tix="IND@BOS"></div>' in bos, "its tickets, filled by the report's own renderer"
    assert "Final: Knicks 100, 76ers 108 · 2 picks · 2 parlays" in phi and ' open>' not in phi
    assert '<span class="rpk-tally">picks 1-1 · 1 of 2 tickets hit</span>' in phi, "a finished game says how it went"
    assert "No single pick on this game clears our bars." in empty and "On now" in empty
    assert "Final" in hidden and "100" not in hidden and "rpk-tally" not in hidden, "a game saved for later says nothing"
    assert "<b>3 games · 6 picks · 5 parlays · 1 scorer parlay</b>" in today
    assert "Finished so far: picks 1-1 · 1 of 2 tickets hit" in today
    # What can still be bet first (30 December 2026: with a game on, the page opened on that one), the chips in that order too.
    assert today.index(">Still to play <span>1</span>") < today.index(">On now <span>1</span>") \
        < today.index(">Finished <span>1</span>"), "by where each game stands"
    assert today.index('data-rpk-jump="rpk-IND-BOS"') < today.index('data-rpk-jump="rpk-LAL-GSW"') < today.index('data-rpk-jump="rpk-NYK-PHI"')
    assert '<details class="rpk-game" id="rpk-IND-BOS" open>' in today, "the first game still to go is open"
    assert '<details class="rpk-game" id="rpk-LAL-GSW">' in today and '<details class="rpk-game" id="rpk-NYK-PHI">' in today
    assert 'data-rpk-jump="rpk-IND-BOS"' in today and 'data-rpk-tab="record"' in today
    assert line == "On the record so far: picks 3-2 (−0.10u) · three-leg parlays 1 of 6 hit."
    # The three-leg touchdown parlays (gameparlays.TD3_TOTAL) are the record's own kind, beside the pairs.
    assert nfl_line == "On the record so far: touchdown pairs 2 of 9 hit · three-leg touchdown parlays 1 of 4 hit.", nfl_line
    assert nhl_line == "On the record so far: three-leg goal-scorer parlays 1 of 5 hit.", nhl_line
    assert none == ""
    assert "R.gameTickets(x.tix, state.sport, { results: () => reportResults(rpGame(d, el.dataset.rpkTix)) })" in PAGE
    assert 'memberLockHTML("Today’s picks are for members", "Each one with its price and our chance' in PAGE, \
        "today's picks are a member's, said once (the page's title already names them)"
    assert "Every pick and parlay our game reports post" not in PAGE, \
        "the heading's line says what the page is; no second sentence under it"


def test_a_game_past_its_start_is_not_still_to_play():
    """The page took the board's word alone: for a build or two after the start a game under way stood under "Still to
    play", and since 30 December 2026 the first of those is the one the page opens. A fresh scoreboard that says the ball
    is not up holds it back (app.js gameKickedOff), and a board more than a day old is left as the build wrote it."""
    cut = re.search(r"function rpPhase\(g\) \{.*?\n\}\n", PAGE, re.S).group(0)
    got = _node("let KICKED = true; const gameStartMs = (g) => g.at, gameKickedOff = () => KICKED, now = Date.now();\n" + cut + """
      const at = (ms, state) => rpPhase({ at: ms == null ? null : now + ms, live: state ? { state } : undefined });
      const said = [at(-6e4), at(6e4), at(-9e7), at(null), rpPhase(null), at(-6e4, 'final'), at(6e4, 'live'), at(-6e4, 'pre')];
      KICKED = false;
      process.stdout.write(JSON.stringify([...said, at(-6e4)]));""")
    if got is None:
        return
    assert got == ["live", "next", "next", "next", "next", "final", "live", "live", "next"], got


def test_the_page_has_its_own_record_tab():
    """Ethan, 2026-11-16: "On the report picks page, we should have a record page
    on there too to see if the parlays won and if the individual picks won from
    the game reports." Three tabs; the Record tab draws the Record page's own
    section for the league (record.js renderReportBook, through its room), the
    first time it opens, from the whole record."""
    i = PAGE.index('subtabbedHTML("reportpicks", [')
    tabs = PAGE[i:PAGE.index("]])}`;", i)]
    assert tabs.index('["today", "Today’s picks",') < tabs.index('["record", "Record",') \
        < tabs.index('["facts", "How our reports did",')
    assert 'rpOnShow(host, "record", (p) => renderReportBook(p.querySelector("[data-rpk-book]"), state.sport));' in PAGE
    assert 'rpOnShow(host, "facts", () => rpFactsFill(host));' in PAGE, "the checks too, when their tab opens"
    assert 'if (window._rpWantFacts) _subtab.reportpicks = "facts";' in PAGE, "a finished game's link opens the checks"
    assert "bindSubtabs(host);" in PAGE
    assert ('function renderReportBook(...a) { return roomCall(renderReportBook, "renderReportBook", '
            '"js/record.js", "css/record.css", a); }') in APP
    i = RECORD.index("async function renderReportBook(slot, league) {")
    body = RECORD[i:RECORD.index("\n}\n", i)]
    assert 'boardFetch("data/record.json", { cache: "no-cache" })' in body, "the whole record, not the slim copy"
    assert "recReportBook({ rep: (d.report_by_sport || {})[league], bySport: d.report_by_sport," in body
    assert "parlays: d.game_parlay_record }, league)" in body
    css = (ROOT / "web" / "css" / "reportpicks.css").read_text(encoding="utf-8")
    for sel in (".rpk-game > summary {", ".rpk-game[open] > summary .row-fold-chev", ".rpk-title .rpk-tally",
                ".rpk-group {", ".rpk-summary {", "button.rpk-rec {", ".rpk-sub {"):
        assert sel in css, sel


def test_one_game_s_tickets_draw_as_the_report_draws_them():
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        return
    leg = {"player": "Jaylen Brown", "team": "BOS", "market": "assists", "side": "over", "line": 2.5, "odds": -150,
           "book": "DraftKings", "p": 0.64}
    g = {"away": "IND", "home": "BOS", "threes": [{"legs": [leg, dict(leg, player="Pascal Siakam")], "joint": 0.4}],
         "scorers": [], "scorers_note": "No pair clears the bar."}
    js = ("const vm = require('vm'); const fs = require('fs');"
          "const esc = (s) => String(s == null ? '' : s).replace(/[&<>\"']/g, (c) => '&#' + c.charCodeAt(0) + ';');"
          "const ctx = { window: {}, escapeHtml: esc, escapeAttr: esc, slugify: (s) => s, teamName: (t) => t,"
          " playerAvatar: () => '' }; vm.createContext(ctx);"
          f"vm.runInContext(fs.readFileSync({json.dumps(str(REPORT_JS))}, 'utf8'), ctx);"
          f"const g = {json.dumps(g)}; const R = ctx.window.QBReport;"
          "process.stdout.write(JSON.stringify([R.gameTickets(g, 'nba'), typeof R.gameParlays]));")
    out = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    one, gone = json.loads(out.stdout)
    assert "Pascal Siakam" in one and "No pair clears the bar." in one
    assert '<div class="gr-block gr-parlays">' in one or "gr-parlay" in one, one[:400]
    # The Parlays page drew every game's at once through gameParlays; it left
    # every league 2026-11-16, and the renderer with it.
    assert gone == "undefined", gone


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as exc:                                    # noqa: BLE001
            import traceback
            fails += 1
            print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=4)
    print(f"\n{len(tests) - fails} tests passed." if not fails else f"\n{fails} failed.")
    sys.exit(1 if fails else 0)
