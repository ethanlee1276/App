"""The matchup scan: corners, scheme, injuries and a read on every player.

Ethan, 2026-09-24, with a Falcons @ Packers breakdown they want for every
game: "what players could shine and what players couldn't and where
there's holes in the defense and offense". engine/sources/nflscheme reads
the defender-level files (PFR coverage allowed, participation charting);
engine/gamescan sets them against each game and reads every player with
a prop. The reads and their props are paid (`scan_reads`); the rest of
the scan rides free on the game.
"""
import os
from _app import styles_css  # noqa: E402  (styles.css and every room's own sheet)
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import gamescan as G, gate                          # noqa: E402
from engine.sources import nflscheme as N                        # noqa: E402
from _app import app_js  # noqa: E402  (app.js and the rooms it loads on first use)

APP = app_js()
CSS = styles_css()
BUILD = open(os.path.join(ROOT, "nfl_build.py"), encoding="utf-8").read()


def _inj(player, team, pos, status):
    return types.SimpleNamespace(player=player, team=team, position=pos, status=status, role="")


# ── the defender files ──────────────────────────────────────────────────────


def test_passer_rating_is_the_nfl_formula_on_the_season_sums():
    assert N.passer_rating(20, 13, 150, 1, 0) == 104.2, "(1.75 + 1.125 + 1.0 + 2.375) / 6"
    assert N.passer_rating(10, 10, 300, 5, 0) == 158.3, "the cap on every term"
    assert N.passer_rating(0, 0, 0, 0, 0) is None


def test_names_join_across_the_injury_report_and_pfr():
    assert N.name_key("A.J. Terrell") == N.name_key("AJ Terrell")
    assert N.name_key("Billy Bowman Jr.") == N.name_key("Billy Bowman")
    assert N.name_key("Ja'Marr Chase") == N.name_key("JaMarr Chase")


def test_defenders_sum_the_season_and_rate_it():
    rows = [{"game_type": "REG", "team": "ATL", "pfr_player_name": "Mike Hughes", "def_targets": "8",
             "def_completions_allowed": "4", "def_yards_allowed": "50", "def_receiving_td_allowed": "1",
             "def_ints": "0", "def_tackles_combined": "4", "def_missed_tackles": "1", "def_pressures": "0"},
            {"game_type": "REG", "team": "ATL", "pfr_player_name": "Mike Hughes", "def_targets": "4",
             "def_completions_allowed": "4", "def_yards_allowed": "74", "def_receiving_td_allowed": "0",
             "def_ints": "0", "def_tackles_combined": "3", "def_missed_tackles": "0"}]
    d = N.defenders(rows)[("ATL", "mike hughes")]
    assert (d["games"], d["targets"], d["yds_per_tgt"]) == (2, 12.0, 10.3)
    assert d["rating"] == N.passer_rating(12, 8, 124, 1, 0)
    assert N.team_tackling(rows * 3) == {"ATL": round(3 / 24, 3)}


def test_scheme_reads_the_defence_off_the_game_id():
    part = [{"nflverse_game_id": "2025_01_ATL_GB", "possession_team": "ATL",
             "defense_man_zone_type": "ZONE_COVERAGE", "defense_coverage_type": "COVER_2",
             "number_of_pass_rushers": "4", "was_pressure": "FALSE"}] * 60
    part += [{"nflverse_game_id": "2025_01_ATL_GB", "possession_team": "ATL",
              "defense_man_zone_type": "MAN_COVERAGE", "defense_coverage_type": "COVER_1",
              "number_of_pass_rushers": "5", "was_pressure": "TRUE"}] * 40
    s = N.scheme(part)["GB"]
    assert (s["zone"], s["man"], s["mofo"], s["mofc"], s["blitz"], s["pressure"]) == (0.6, 0.4, 0.6, 0.4, 0.4, 0.4)
    assert "ATL" not in N.scheme(part), "the offence is not the defence"


def test_receiver_splits_join_the_play_by_play():
    part = [{"nflverse_game_id": "g1", "play_id": "10", "defense_man_zone_type": "ZONE_COVERAGE",
             "defense_coverage_type": "COVER_3"}]
    pbp = [{"game_id": "g1", "play_id": "10.0", "receiver_player_name": "D.London", "posteam": "ATL",
            "yards_gained": "18", "complete_pass": "1"}]
    got = N.receiver_splits(part, pbp)[("ATL", "D.London")]
    assert got["zone"] == [1, 18.0] and got["mofc"] == [1, 18.0] and got["man"] == [0, 0.0]


# ── the scan ────────────────────────────────────────────────────────────────


CHART = {"ATL": [{"position": "LCB", "players": ["A.J. Terrell", "C.J. Henderson"]},
                 {"position": "RCB", "players": ["Mike Hughes", "Mike Ford"]},
                 {"position": "NB", "players": ["Billy Bowman Jr.", "Sydney Brown"]}]}
DEF = {("ATL", "cj henderson"): {"name": "C.J. Henderson", "targets": 9, "yds_per_tgt": 4.7, "rating": 104.9, "td": 1},
       ("ATL", "mike hughes"): {"name": "Mike Hughes", "targets": 12, "yds_per_tgt": 10.3, "rating": 121.5, "td": 1}}


def test_a_starter_out_is_named_and_the_next_man_up_steps_in():
    room = G.coverage_room("ATL", CHART["ATL"], DEF, None, [_inj("A.J. Terrell", "ATL", "CB", "IR")])
    assert room["missing"] == [{"name": "A.J. Terrell", "spot": "LCB", "status": "IR"}]
    lcb = room["corners"][0]
    assert (lcb["name"], lcb["next_man_up"]) == ("C.J. Henderson", True)
    assert room["weakest"] == "Mike Hughes", "the starter allowing the most, past the bar"


def test_a_receiver_read_counts_its_reasons():
    ratings = {"GB": {"off": {}, "def": {}}, "ATL": {"off": {}, "def": {"passing": {"rank": 24}}}}
    room = G.coverage_room("ATL", CHART["ATL"], DEF, None, [_inj("A.J. Terrell", "ATL", "CB", "IR")])
    kw = dict(usage={"tgt_share": 0.29, "targets_pg": 9.5, "games": 2}, ratings=ratings, room=room,
              scheme={"zone": 0.67, "man": 0.33}, split={"zone": [41, 467.0], "man": [21, 180.0]},
              tackling={}, line_out=[], mates_out=[])
    # Without the model's matchup numbers (college), the unit rank counts.
    # His share is said, first among the notes, and not counted: it is
    # what he is, not the defence he faces (gamescan._label, 2026-11-12).
    x = G.player_read("Christian Watson", "GB", "ATL", "WR", **kw)
    assert x["read"] == "good" and x["pro"] == ["ATL's pass defense ranks 24th"] and not x["con"], x
    assert x["role"] == ["Commands 29% of the targets (9.5 a game)"] and x["notes"][0] == x["role"][0]
    # The corner out, the soft spot and the zone split are shown, not
    # counted: four seasons found no lift in any of them (engine/scanfit).
    assert len(x["notes"]) == 4 and any("Terrell" in n for n in x["notes"])
    # With them (the NFL), the model's own matchup rating and the points the
    # lines expect count, and the unit rank is a note.
    allowed = {"qb_pass_yds": {"rank": 3, "of": 32, "pg": 251.0},
               "wr_rec_yds": {"rank": 16, "of": 32, "pg": 140.0}}
    y = G.player_read("Christian Watson", "GB", "ATL", "WR", allowed=allowed, points=28.25,
                      line_words="−7 at home, total 49.5", **kw)
    assert y["read"] == "breakout", y
    # The pass defence overall, said so; what ATL gives up to receivers, next after his share (step AHO).
    assert "ATL gives up the 3rd-most passing yards overall (251 a game)" in y["pro"]
    assert y["notes"][:2] == [y["role"][0], "Against wide receivers, ATL allows 140 receiving yards (the 16th-most) a "
                                            "game — of 32 defenses"], y["notes"]
    assert "The lines expect GB to score about 28 (−7 at home, total 49.5)" in y["pro"]
    assert "ATL's pass defense ranks 24th" in y["notes"]
    assert "anytime_td" in y["lean"], "a read points at the touchdown too"
    thin = G.player_read("Kyle Pitts", "ATL", "GB", "TE", usage={"tgt_share": 0.07, "games": 2},
                         ratings={"GB": {"def": {"passing": {"rank": 3}}}}, room={}, scheme={},
                         split={}, tackling={}, line_out=[], mates_out=[])
    # A small share is said, never a reason against him: the defence is
    # the one reason, and one reason leans a read.
    assert thin["read"] == "tough" and thin["con"] == ["GB's pass defense ranks 3rd"], thin
    assert thin["role"] == ["Only 7% of the targets so far"]


def test_the_reads_are_paid_and_the_facts_ride_the_game():
    assert "scan_reads" in gate.PAID_KEYS
    real = (G.unit_ratings, N.load_pfr_def, G.scheme_tables)
    G.unit_ratings = lambda *a, **k: {}
    N.load_pfr_def = lambda season: []
    G.scheme_tables = lambda season: {"season": 2025, "defense": {}, "receivers": {}}
    import engine.sources.nflverse as NV
    wk, sn = NV.load_weekly_stats, NV.load_snap_counts
    NV.load_weekly_stats = lambda s: []
    NV.load_snap_counts = lambda s: []
    import engine.teamchange as TC
    real_changes = TC.nfl_changes
    TC.nfl_changes = lambda *a, **k: {}       # never the schedule download
    try:
        result = {"games": [{"home": "GB", "away": "ATL"}],
                  "recommendations": [{"player": "Christian Watson", "team": "GB", "opponent": "ATL",
                                       "position": "WR", "market": "rec_yds", "hit_prob": 0.7, "odds": -150}]}
        slate = types.SimpleNamespace(games=[types.SimpleNamespace(home="GB", away="ATL", injuries=[])])
        assert G.attach_nfl(result, slate, 2026, 3, conn=object()) == 1
    finally:
        G.unit_ratings, N.load_pfr_def, G.scheme_tables = real
        NV.load_weekly_stats, NV.load_snap_counts = wk, sn
        TC.nfl_changes = real_changes
    scan = result["games"][0]["scan"]
    assert "players" not in scan and "microscope" not in scan
    assert [p["player"] for p in result["scan_reads"]["ATL@GB"]["players"]] == ["Christian Watson"]
    public = gate.redact(result, "recommendations.json")
    assert public["scan_reads"] == {} and public["games"][0]["scan"] == scan


def test_a_prop_clears_only_at_65_and_no_heavier_than_minus_250():
    reads = G.scan_game("GB", "ATL", ratings={"ATL": {"def": {"passing": {"rank": 30}}, "off": {}},
                                              "GB": {"off": {}, "def": {}}},
                        charts={}, defenders_now={}, usage={("GB", "christian watson"): {"tgt_share": 0.3, "targets_pg": 9, "games": 2}},
                        props=[{"player": "Christian Watson", "team": "GB", "position": "WR", "market": m,
                                "hit_prob": p, "odds": o} for m, p, o in
                               [("rec_yds", 0.66, -180), ("receptions", 0.70, -260), ("rec_yds", 0.60, -120)]])
    got = [(m["prob"], m["clears"]) for m in reads["microscope"]]
    assert got == [(0.70, False), (0.66, True), (0.60, False)]


def test_a_questionable_player_reads_as_if():
    txt = G._opens(_inj("Billy Bowman Jr.", "ATL", "CB", "QUESTIONABLE"), "ATL", "GB", {}, CHART, {})
    assert txt.startswith("If that player sits, ATL loses a starter in coverage: Sydney Brown steps in, and GB's "
                          "receivers face the backup")


# ── Ask and the pick page ──────────────────────────────────────────────────


def _scanned_board():
    scan = {"units": {"GB": {"off": {"passing": {"rank": 5, "value": 0.2}}, "def": {}},
                      "ATL": {"off": {}, "def": {"passing": {"rank": 27, "value": 0.1}}}},
            "edges": [{"unit": "passing", "off": "GB", "def": "ATL", "off_rank": 5, "def_rank": 27, "gap": 22}],
            "coverage": {"ATL": {"weakest": "Mike Hughes"}}, "injuries": [
                {"team": "ATL", "player": "A.J. Terrell", "position": "CB", "status": "OUT",
                 "opens": "C.J. Henderson steps in at LCB"}],
            "method": {"teams": 32, "opponent_adjusted": True}}
    reads = {"players": [{"player": "Christian Watson", "team": "GB", "pos": "WR", "read": "breakout",
                          "label": "Breakout spot", "pro": ["a", "b"], "con": []}],
             "microscope": [{"player": "Christian Watson", "market": "rec_yds", "side": "OVER",
                             "line": 55.5, "odds": -150, "prob": 0.66, "clears": True}]}
    return {"games": [{"home": "GB", "away": "ATL", "scan": scan}], "scan_reads": {"ATL@GB": reads}}


def test_ask_reads_the_scan_for_a_named_game_only():
    from engine import askbot as AB
    b = _scanned_board()
    g = b["games"][0]
    assert "matchup_scan" not in AB.game_facts(b, g), "the slate listing stays lean"
    ms = AB.game_facts(b, g, scan=True)["matchup_scan"]
    assert ms["unit_ranks"]["ATL"]["def"] == {"passing": 27}
    assert ms["mismatches"] == ["GB offense passing 5 vs ATL defense passing 27: edge GB"]
    assert ms["soft_spot_in_coverage"] == {"ATL": "Mike Hughes"}
    assert ms["player_reads"][0]["read"] == "breakout"
    assert ms["props_under_the_microscope"][0]["clears"] is True
    assert "moves none of our numbers" in AB.SYSTEM
    src = open(os.path.join(ROOT, "engine", "askbot.py"), encoding="utf-8").read()
    # A question that names a game carries it (its report where it has one, since 30 December 2026: _game_asked).
    assert 'facts["games"] = [_game_asked(boards[s], g, s, data_dir, GAME_ROOM[len(games)])' in src
    asked = AB._game_asked(b, g, "nfl", None, AB.GAME_ROOM[1])
    assert asked["matchup_scan"]["mismatches"], "no report written yet: its scan"


def test_the_pick_page_carries_the_players_read():
    """In "Why it's likely", with the rest of the reasons (Ethan,
    2026-09-25: the scan said why St. Brown could do well and the why
    card did not) — not in a section of its own further down."""
    page = APP[APP.index("function renderPropPage("):]
    page = page[:page.index("\n}\n")]
    assert "pickScanHTML" not in APP, "one place for the read, not two"
    why = APP[APP.index("function whyLikelyHTML("):]
    why = why[:why.index("\n}\n")]
    assert "pickScanRead(lk && lk.player ? { ...r, ...lk } : r)" in why
    # Said for the bet since 2026-10-02 ("Worst matchup · backs the under"),
    # not the player's bare label ("Avoid") on an under pick.
    assert "`The matchup — ${escapeHtml(said ? said.text : x.label)}`" in why
    # EVERYTHING THE CARD SAYS, THE WHY SAYS (Ethan, 2026-09-25): both draw
    # the read through the same two helpers — his share of the work, and
    # every reason and note — so they cannot say different things.
    card = APP[APP.index("function scanReadHTML("):]
    card = card[:card.index("\n}\n")]
    for helper in ("scanUsageBits(x)", "scanWhyList(x)"):
        assert helper in why and helper in card, helper
    fn = APP[APP.index("function pickScanRead("):]
    fn = fn[:fn.index("\n}\n")]
    assert "(d.scan_reads || {})[`${g.away}@${g.home}`]" in fn


def test_a_scan_player_opens_his_pick():
    """Ethan, 2026-09-25: "make those players clickable so you could
    click on them ... take you to the why is it likely board and chart"."""
    door = APP[APP.index("function scanDoor("):]
    door = door[:door.index("\n}\n")]
    order = [door.index(k) for k in ("likelyOpen(lk)", 'data-open="prop:', 'data-open="player:')]
    assert order == sorted(order), "his Most Likely pick, then his prop, then his player page"
    card = APP[APP.index("function scanReadHTML("):]
    card = card[:card.index("\n}\n")]
    assert '<div class="ms-read ${escapeHtml(x.read)}"${door.attrs}>' in card
    assert '<button type="button" class="ms-read-head"${door.attrs}>' in card, "a keyboard reaches it"
    micro = APP[APP.index("function scanMicroHTML("):]
    assert "scanDoor({ player: m.player, team: m.team }, m.market)" in micro[:micro.index("\n}\n")]


def test_an_anytime_scorer_reads_as_one_or_more():
    """St. Brown's pick page read "yes 0 Anytime TD", "ODDS (UNDER)" and a
    0/10 hit rate: the Most Likely scorer row carries side "yes" and no
    line, and the page took that as under a line of 0."""
    # Read once for the pick page and the pick heading the player's page (pickTermsFor).
    terms = APP[APP.index("function pickTermsFor("):]
    terms = terms[:terms.index("\n}\n")]
    assert 'const scorer = WHY_SCORER.test(String(r.market || "")) && !(Number(v0.line) >= 1);' in terms
    assert 'side: /^(no|under)$/i.test(String(v0.side || "")) ? "UNDER" : "OVER", line: 0.5' in terms
    words = APP[APP.index("function pickWordsHTML("):]
    assert '${String(v.side).toUpperCase() === "OVER" ? "Yes" : "No"}' in words[:words.index("\n}\n")]


# ── the build and the page ─────────────────────────────────────────────────


def test_the_build_scans_every_game_and_never_fails_on_it():
    """Before the Most Likely board since 2026-09-25 (`_scan_first`, the
    `before_likely` hook), so the reads can pick the side and keep the seat."""
    i = BUILD.index("_scan.attach_nfl(partial, slate, args.season, args.week,")
    block = BUILD[BUILD.rindex("try:", 0, i):BUILD.index("matchup scan skipped", i)]
    assert "except Exception" in block
    assert "scan_depth_rows = rows" in BUILD
    assert "before_likely=_scan_first)" in BUILD
    assert BUILD.index("def _scan_first(") < BUILD.index("result = run_slate(")


def test_the_units_read_as_a_tale_of_the_tape():
    """Ethan, 2026-09-25, on the OFF/DEF cards: "it's hard to tell whose
    defense is good and whose defense is bad". One column per team, the
    rank with its word, the better offense and defense said outright, and
    each mismatch naming the team with the edge."""
    tape = APP[APP.index("function scanTapeHTML("):]
    tape = tape[:tape.index("\n}\n")]
    assert 'group("off", "Offense")' in tape and 'group("def", "Defense")' in tape
    assert 'tapeVerdict(scan, away, home, "off")' in tape and 'tapeVerdict(scan, away, home, "def")' in tape
    tier = APP[APP.index("function tapeTier("):]
    tier = tier[:tier.index("\n}\n")]
    for word in ('"Strong"', '"Above avg"', '"Below avg"', '"Weak"'):
        assert word in tier, word
    edge = APP[APP.index("function scanEdgeLine("):]
    edge = edge[:edge.index("\n}\n")]
    assert "Edge ${teamName(e.off)}" in edge and "Edge ${teamName(e.def)}" in edge
    assert "an edge to the defense" not in edge
    assert "scanUnitsHTML" not in APP and "OFF</span><span>DEF" not in APP


def test_every_teams_key_players_are_read_prop_or_not():
    """Ethan, 2026-09-25: the reads are "really good information we should
    be showing to the user, no matter if we're displaying a prop for that
    player". The starting quarterback (who threw most in his team's latest
    game), the top backs by carry share and the top receivers by target
    share — and nobody ruled out."""
    usage = {("BUF", "josh allen"): {"name": "Josh Allen", "position": "QB", "games": 3, "last_week": 3, "last_attempts": 31},
             ("BUF", "mitchell trubisky"): {"name": "Mitchell Trubisky", "position": "QB", "games": 1, "last_week": 1, "last_attempts": 12},
             ("BUF", "james cook"): {"name": "James Cook", "position": "RB", "games": 3, "carry_share": 0.6},
             ("BUF", "ray davis"): {"name": "Ray Davis", "position": "RB", "games": 3, "carry_share": 0.26},
             ("BUF", "ty johnson"): {"name": "Ty Johnson", "position": "RB", "games": 3, "carry_share": 0.1},
             ("BUF", "dalton kincaid"): {"name": "Dalton Kincaid", "position": "TE", "games": 3, "tgt_share": 0.25},
             ("BUF", "keon coleman"): {"name": "Keon Coleman", "position": "WR", "games": 3, "tgt_share": 0.13},
             ("BUF", "dj moore"): {"name": "DJ Moore", "position": "WR", "games": 3, "tgt_share": 0.14},
             ("BUF", "khalil shakir"): {"name": "Khalil Shakir", "position": "WR", "games": 3, "tgt_share": 0.21},
             ("BUF", "curtis samuel"): {"name": "Curtis Samuel", "position": "WR", "games": 3, "tgt_share": 0.12},
             ("BUF", "dawson knox"): {"name": "Dawson Knox", "position": "TE", "games": 3, "tgt_share": 0.05}}
    got = [r["player"] for r in G.key_players(usage, ("BUF",), [_inj("DJ Moore", "BUF", "WR", "OUT")])]
    assert got == ["Josh Allen", "James Cook", "Ray Davis", "Dalton Kincaid", "Khalil Shakir",
                   "Keon Coleman", "Curtis Samuel"], got
    scan = G.scan_game("BUF", "LAC", ratings={"BUF": {"off": {}, "def": {}}, "LAC": {"off": {}, "def": {}}},
                       charts={}, defenders_now={}, usage=usage, props=[])
    assert "Josh Allen" in {x["player"] for x in scan["players"]}, "read with no prop at all"


def test_the_dashboard_carries_the_reads_of_every_game():
    top = APP[APP.index("function renderScanTop("):]
    top = top[:top.index("\n}\n")]
    assert 'list("Could shine", shine, true)' in top and 'list("Could struggle", struggle, false)' in top
    assert "d.locked && d.locked.scan_reads" in top, "a signed-out reader is told what is behind the paywall"
    row = APP[APP.index("function scanTopRowHTML("):]
    assert "scanDoor(x)" in row[:row.index("\n}\n")], "each row opens his pick or his page"
    assert '<div id="scan-top"></div>' in open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read()
    blocks = APP[APP.index("const BOARD_BLOCKS = ["):]
    assert "renderScanTop();" in blocks[:blocks.index("];")], "drawn with the board's blocks (drawBoard)"
    # Its own class prefix: the first draft used `.st-row`/`.st-sub`, the
    # status page's, whose phone rule hid the team/usage line.
    assert 'class="st-' not in top + row[:row.index("\n}\n")]
    for sel in (".sct-grid {", ".sct-row {", ".sct-sub, .sct-why {"):
        assert sel in CSS, sel


def test_the_game_page_draws_the_scan():
    j = APP.index("function renderGamePage(")
    page = APP[j:APP.index("\n}\n", j)]
    # With the NFL game report on the page the report is the read of the
    # game and the scan steps aside (engine/gamereport, gameReportHTML).
    assert '${report ? "" : matchupScanHTML(g) || mlbScanHTML(g) || nhlScanHTML(g) || nbaScanHTML(g)}' in page \
        and '["gp-sec-scan", "Matchup scan"]' in page
    fn = APP[APP.index("function matchupScanHTML("):]
    fn = fn[:fn.index("\n}\n")]
    assert "(d.scan_reads || {})[`${away}@${home}`]" in fn
    assert "d.locked && d.locked.scan_reads" in fn, "a signed-out reader is told what is behind the paywall"
    assert "moves none of them" in fn and "2022–2025" in fn, "the page says what was measured"
    for sel in (".ms-tape {", ".tp-cell.good {", ".ms-read.breakout {", ".ms-why li.pro::marker {", ".ms-micro {"):
        assert sel in CSS, sel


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
