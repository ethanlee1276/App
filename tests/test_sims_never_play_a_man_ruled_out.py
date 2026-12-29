"""A man the injury report has out is never played in any league's Sim Game, and a game played before he was ruled
out is played again first.

2026-12-02, Ethan: "you are still using players in the simulation that are injured and shit. I see Puka Nacua in the
rams vs chiefs sim but he's out for mcl surgery and won't be back for the rest of the season so fix that and any other
issues like that and make sure we never run into that issue again for any sport". What these hold:

  - a name matches however it is spelled: accents folded, not dropped (ESPN's "Nikola Jokic" against the stats
    feed's "Nikola Jokić"), a trailing Jr. dropped; the page matches as the server does;
  - every league's out words: hockey's long-term injured reserve, baseball's injured lists, ESPN's suspension;
  - a basketball player or a hockey skater who has missed the club's newest games is left out unless the board
    prices him tonight (hockey: unless the board's lines name him), as the NFL's reader already did;
  - a file playing a man now out is played again before any other change (why "out", tier 0); a file the inputs
    still play him in is counted on the heartbeat, never replayed for it;
  - the lane never sits a league out while one of its files plays a man now out;
  - the page names him in red until the game is played again; the heartbeat carries counts, never names;
  - and only that man: with the Browns' linebacker Justin Jefferson out (27 December 2026), the Vikings' receiver of
    the same name plays in the Vikings' sims, and the page does not call him ruled out;
  - every seat reads the list, the quarterback's, the kicker's and the defence's too: with nobody named to start or to
    kick, the game seats a man with no name before it seats one who is out.

    python3 tests/test_sims_never_play_a_man_ruled_out.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

NAMES = ["Nikola Jokić", "Nikola Jokic", "Luka Dončić", "Alexis Lafrenière", "Michał Kempný",
         "Marvin Harrison Jr.", "Puka Nacua", "José Ramírez", "Kristaps Porziņģis", "Alperen Şengün"]


def _node():
    return shutil.which("node")


def _js(prog: str, data=None) -> dict:
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "run.js"
        f.write_text("const fs = require('fs');\nglobal.window = global; global.document = { addEventListener() {} };\n"
                     "global.escapeHtml = (s) => String(s);\n"
                     f"eval(fs.readFileSync({json.dumps(str(ROOT / 'web' / 'js' / 'simgame.js'))}, 'utf8'));\n"
                     "const T = window.QBSim._test;\n" + prog, encoding="utf-8")
        r = subprocess.run([_node(), str(f)], input=json.dumps(data or {}), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_a_name_matches_however_it_is_spelled():
    from engine import simgameboard as SB
    assert SB._norm("Nikola Jokić") == SB._norm("Nikola Jokic") == "nikolajokic"
    assert SB._norm("Luka Dončić") == SB._norm("Luka Doncic")
    assert SB._norm("Michał Kempný") == "michalkempny", "a letter with no mark to take off is folded too"
    assert SB._norm("Marvin Harrison Jr.") == SB._norm("Marvin Harrison")
    if not _node():
        print("      (page parity skipped: no node)")
        return
    got = _js("const I = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
              "process.stdout.write(JSON.stringify(I.names.map((n) => T.normName(n))));", {"names": NAMES})
    assert got == [SB._norm(n) for n in NAMES], "the page matches a name as the server does"


def test_every_league_reads_its_own_out_words():
    from engine import simgameboard as SB
    inj = {"sports": {
        "nhl": [{"player": "Long Term", "status": "Long-Term Injured Reserve"},
                {"player": "Short", "status": "Day-To-Day"}, {"player": "On Ir", "status": "Injured Reserve"}],
        "mlb": [{"player": "Ten Day", "status": "10-Day IL"}, {"player": "Sixty Day", "status": "60-Day IL"},
                {"player": "Seven Day", "status": "7-Day IL"}],
        "nfl": [{"player": "Puka Nacua", "status": "Injured Reserve"}, {"player": "Banned", "status": "Suspension"},
                {"player": "Maybe", "status": "Questionable"}],
        "nba": [{"player": "Nikola Jokic", "status": "Out"}, {"player": "Probably", "status": "Probable"}]}}
    assert SB.out_players(inj, "nhl") == {"longterm", "onir"}
    assert SB.out_players(inj, "mlb") == {"tenday", "sixtyday", "sevenday"}
    assert SB.out_players(inj, "nfl") == {"pukanacua", "banned"}
    assert SB.out_players(inj, "nba") == {"nikolajokic"}
    # the board's own game-day rows read the same words (basketball's and hockey's tape)
    from engine import simcourtboard as CB, simrinkboard as RB
    tape = {"tape": {"HOM": {"injuries": [{"player": "Taped Out", "status": "Long-Term Injured Reserve"}]}}}
    assert "tapedout" in RB.out_players(tape, {}) and "tapedout" in CB.out_players(tape, {}, "nba")


def _hoops_game(day):
    return {"date": day, "game_id": day, "team": "HOM", "starter": True, "min": 30.0, "pts": 15.0, "fga": 12.0,
            "fta": 3.0, "ftm": 2.0, "fg3a": 4.0, "tov": 2.0, "ast": 4.0, "oreb": 1.0, "reb": 6.0, "stl": 1.0,
            "blk": 0.0}


def test_basketball_leaves_out_a_man_away_from_the_clubs_newest_games():
    from engine import simcourtboard as CB
    days = [f"2026-11-{d:02d}" for d in range(30, 16, -1)]
    gbp = {"Every Game": {"team": "HOM", "games": [_hoops_game(d) for d in days]},
           "Hurt Weeks": {"team": "HOM", "games": [_hoops_game(d) for d in days[4:]]},
           "Missed Two": {"team": "HOM", "games": [_hoops_game(d) for d in days[2:]]}}
    rates = CB.player_rates(None, ["HOM"], (2025, 2026), games_by_player=gbp, shots=[], league="nba")
    got = {n: rates["HOM"][n]["missed"] for n in gbp}
    assert got == {"Every Game": 0, "Hurt Weeks": 4, "Missed Two": 2}, got
    t = CB.team_inputs("HOM", {"tape": {}}, rates, {}, set(), "nba")
    assert "Hurt Weeks" not in t["players"] and {"Every Game", "Missed Two"} <= set(t["players"])
    priced = CB.team_inputs("HOM", {"tape": {}}, rates, {"HOM": {"Hurt Weeks": {"min": 28.0}}}, set(), "nba")
    assert "Hurt Weeks" in priced["players"], "a man the board prices tonight is back"
    listed = CB.team_inputs("HOM", {"tape": {}}, rates, {}, {"everygame"}, "nba")
    assert "Every Game" not in listed["players"], "a man listed out is out whatever he played"
    assert CB.RATES_VERSION >= 2, "a slate's kept rates from before the count are read again"


def test_hockey_dresses_no_skater_away_from_the_clubs_newest_games():
    from engine import simrinkboard as RB
    days = [f"2026-11-{d:02d}" for d in range(30, 14, -1)]

    def sk(pos, toi, n0=0):
        return {"team": "HOM", "position": pos, "games": [
            {"date": d, "team": "HOM", "toi": toi, "goals": 0, "assists": 0, "sog": 2, "blocks": 1, "hits": 1, "pim": 0}
            for d in days[n0:]]}
    gbp = {f"F{i}": sk("C", 14.0 - i * 0.1) for i in range(12)}
    gbp.update({f"D{i}": sk("D", 20.0 - i * 0.1) for i in range(6)})
    gbp["Star Hurt"] = sk("C", 22.0, n0=5)
    rates = RB.player_rates(None, ["HOM"], (2025, 2026), None, games_by_player=gbp, shots=[])
    assert rates["HOM"]["skaters"]["Star Hurt"]["missed"] == 5 and rates["HOM"]["skaters"]["F0"]["missed"] == 0
    names, _f, _d = RB._dressed(rates["HOM"], {}, set())
    assert "Star Hurt" not in names and len(names) == 18, "the most ice time of all, and five games missed"
    lines = {"forwards": [["Star Hurt", "F0", "F1"]]}
    assert "Star Hurt" in RB._dressed(rates["HOM"], lines, set())[0], "the board's lines name him: he plays"


def test_a_file_playing_a_man_now_out_is_played_first():
    from engine import simgameboard as SB
    import simgame_build as B
    inj = {"sports": {"nfl": [{"player": "Puka Nacua", "status": "Injured Reserve"}]}}
    have = {"roster": [["Puka Nacua", 0, "WR"], ["Matthew Stafford", 0, "QB"], ["Patrick Mahomes", 1, "QB"]]}
    assert SB.ruled_out(have, SB.out_players(inj, "nfl")) == ["Puka Nacua"]
    assert SB.ruled_out(have, set()) == [] and SB.ruled_out(None, {"pukanacua"}) == []
    assert B.tier_of("out", 5 * 86400) == 0 and B.tier_of("teams", 5 * 86400) == 1
    src = (ROOT / "simgame_build.py").read_text()
    assert "gone = SB.ruled_out(have, outs_of(g)) if have else []" in src
    assert 'if gone and why:\n            why = "out"' in src and "elif gone:\n            out_kept.extend(gone)" in src
    assert src.count("def outs_of(g):") == 4, "every engine's pass reads its own out list"
    assert 'out_left += why == "out"' in src


def test_the_lane_never_waits_with_a_man_ruled_out():
    import launch
    from engine import simgameboard as SB
    keep_path, keep_pub = SB.players_path, launch._simgame_public
    with tempfile.TemporaryDirectory() as d:
        players = Path(d) / "simplayers_nfl.json"
        inj = Path(d) / "injuries.json"
        players.write_text(json.dumps({"files": {"nfl_sim_x.json": ["pukanacua", "matthewstafford"]}}))
        try:
            SB.players_path = lambda league="nfl": players
            launch._simgame_public = lambda league="nfl": {}
            inj.write_text(json.dumps({"sports": {"nfl": [{"player": "Puka Nacua", "status": "Injured Reserve"}]}}))
            assert launch._sim_out_pending("nfl", injuries_path=inj)
            inj.write_text(json.dumps({"sports": {"nfl": [{"player": "Puka Nacua", "status": "Questionable"}]}}))
            assert not launch._sim_out_pending("nfl", injuries_path=inj)
            launch._simgame_public = lambda league="nfl": {"out_left": 1}
            assert launch._sim_out_pending("nfl", injuries_path=inj), "its last pass left such a game for later"
        finally:
            SB.players_path, launch._simgame_public = keep_path, keep_pub
    keep = launch._sim_out_pending
    try:
        launch._sim_out_pending = lambda league, injuries_path=None: True
        assert launch._sim_can_wait("nfl", ["nfl", "nba"]) is False
    finally:
        launch._sim_out_pending = keep


def test_the_page_names_a_man_ruled_out_since():
    if not _node():
        print("      (skipped: no node)")
        return
    board = {"sports": {"nfl": [{"player": "Puka Nacua", "status": "Injured Reserve"},
                                {"player": "Davante Adams", "status": "Questionable"}],
                        "nba": [{"player": "Nikola Jokic", "status": "Out"}]}}
    got = _js("const I = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
              "const ram = [['Puka Nacua', 0, 'WR'], ['Davante Adams', 0, 'WR']];\n"
              "const nfl = T.ruledOutNow({roster: ram}, I.b, 'nfl');\n"
              "const nba = T.ruledOutNow({roster: [['Nikola Jokić', 0, 'C', 15]]}, I.b, 'nba');\n"
              "process.stdout.write(JSON.stringify({nfl, nba, html: T.staleOutHTML(nfl), none: T.staleOutHTML([])}));",
              {"b": board})
    assert got["nfl"] == [["Puka Nacua", "Injured Reserve"]], got
    assert got["nba"] == [["Nikola Jokić", "Out"]], "the accented spelling in the file, the plain one on the report"
    assert "Ruled out since these sims were played:</b> Puka Nacua (injured reserve)" in got["html"]
    assert 'class="sgp-inj-stale"' in got["html"] and got["none"] == ""
    js = (ROOT / "web" / "js" / "simgame.js").read_text()
    assert 'checkOutNow(cond.querySelector(".sgp-inj") || cond, doc, g);' in js
    assert 'checkOutNow(el.querySelector(".pps"), doc, g);' in js, "a pick's page says so too"
    css = (ROOT / "web" / "css" / "simgame.css").read_text()
    assert ".sgp-inj-stale {" in css and "var(--bad)" in css[css.index(".sgp-inj-stale {"):][:200]


def test_the_heartbeat_counts_without_names():
    from engine import simgameboard as SB
    assert {"outs", "out_left", "out_kept_n"} <= set(SB.STATE_KEYS)
    assert "out_kept" not in SB.STATE_KEYS and "out_games" not in SB.STATE_KEYS
    # the names go to the build's own log, never the pass's state (the heartbeat's: every key in it is a STATE_KEY)
    src = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    assert 'queued again for a man ruled out: ' in src
    call = src[src.rindex("note_pass(state, result=\"played\""):]
    call = call[:call.index("\n    return 0")]
    assert "out_kept_n=len(set(out_kept))" in call and "out_kept=" not in call and "out_games=" not in call


def test_a_man_on_a_reserve_list_is_out_in_every_sport():
    # 3 December, Ethan: Puka Nacua (out for the season) still played in the Rams' sim: the report read him
    # "on a reserve list", which starts with no out word
    from engine import simgameboard as SB
    for league in ("nfl", "cfb", "nba", "nhl", "mlb", "wnba"):
        inj = {"sports": {SB.league_of(league): [
            {"player": "Puka Nacua", "status": "on a reserve list"},
            {"player": "A Reserve", "status": "Reserve/Injured"},
            {"player": "B Return", "status": "IR-R"}, {"player": "C Season", "status": "Season-ending surgery"},
            {"player": "D Tagged", "status": "Questionable"}, {"player": "E Day", "status": "Day-To-Day"}]}}
        out = SB.out_players(inj, league)
        assert {"pukanacua", "areserve", "breturn"} <= out and not {"dtagged", "eday"} & out, (league, out)
    row = {"market": "rec_yds", "team": "LAR", "player": "Puka Nacua", "injury_status": "on a reserve list",
           "line": 70.5, "model_prob": 0.5, "side": "over"}
    assert "Puka Nacua" not in (SB.projections({"recommendations": [row]}).get("LAR") or {})


def test_an_nfl_man_on_his_clubs_reserve_list_sits_and_is_listed_out():
    # 3 December, Ethan, again: Puka Nacua still played in the Rams' sim and the page did not list him out. The weekly
    # injury report never carries a man on a reserve list; the roster file does (nflverse.reserve_index, "LA" for the
    # Rams), so the build reads it: his club's men on one sit, by club (another club's same name plays)
    from engine import simgameboard as SB
    res = {("LA", "puka nacua"): "on injured reserve", ("KC", "a back"): "on the PUP list",
           ("JAX", "josh allen"): "on injured reserve"}
    logs = {"LAR": {"games": [(2025, 9, {"Puka Nacua": {"targets": 9.0}, "Davante Adams": {"targets": 8.0}})]},
            "KC": {"games": [(2025, 9, {"A Back": {"rush_att": 3.0}})]},
            "BUF": {"games": [(2025, 9, {"Josh Allen": {"pass_att": 30.0}})]}}
    rows = SB.reserve_rows(res, logs, ("KC", "LAR"))
    assert {(r["player"], r["team"]) for r in rows} == {("Puka Nacua", "LAR"), ("A Back", "KC")}
    assert SB.reserve_rows(res, logs, ("BUF", "MIA")) == [], "the Bills' Josh Allen plays"
    note = SB.injury_note({}, [["Davante Adams", 1]], ("KC", "LAR"), rows)
    assert ["Puka Nacua", "LAR", "on injured reserve"] in note["out"], note
    assert SB.reserve_list("nba", 2025) == {} and SB.reserve_list("nfl", None) == {}
    src = (ROOT / "simgame_build.py").read_text()
    assert "reserve = SB.reserve_list(league, latest)" in src
    assert 'return out | {SB.at_club(r["player"], r["team"])' in src
    assert 'for r in SB.reserve_rows(reserve, logs, (g["away"], g["home"]))}' in src
    assert "return SB.game_inputs(g, logs, proj, tds, outs_of(g), board, routes, league)" in src
    assert "SB.reserve_rows(reserve, logs, (g[\"away\"], g[\"home\"])) if reserve else None," in src


# ---- two men, one name (29 December 2026) ----------------------------------------------------------------------------

JJ = "Justin Jefferson"
REPORT = {"sports": {"nfl": [
    {"team": "Cleveland Browns", "player": JJ, "pos": "LB", "status": "Out"},
    {"team": "Minnesota Vikings", "player": "MIN Wide", "pos": "WR", "status": "Out"},
    # traded while hurt: the report has him at his new club, his old one's games still carry him
    {"team": "Dallas Cowboys", "player": "MIN Traded", "pos": "WR", "status": "Out"}]}}
ROSTERS = {"teams": {"CLE": {"players": [{"player": JJ, "position": "LB"}]},
                     "MIN": {"players": [{"player": JJ, "position": "WR"}, {"player": "MIN Wide", "position": "WR"}]},
                     "DAL": {"players": [{"player": "MIN Traded", "position": "WR"}]}}}


def _two():
    from engine import simgameboard as SB
    return SB.two_clubs(ROSTERS)


def _club_logs(code: str, star: str = "", tackler: str = "") -> dict:
    """Eight games of one club as simgameboard.team_logs hands them: ``star`` its best receiver, ``tackler`` a
    linebacker."""
    from engine import simgameboard as SB
    names = [star or f"{code} Star", f"{code} Wide", f"{code} Traded"]
    games = []
    for week in range(9, 17):
        g = {f"{code} Passer": {"pass_att": 34.0, "pass_yds": 250.0, "rush_att": 3.0, "rush_yds": 12.0},
             f"{code} Back": {"rush_att": 17.0, "rush_yds": 75.0, "targets": 3.0, "receptions": 2.0, "rec_yds": 15.0},
             f"{code} End": {"targets": 6.0, "receptions": 4.0, "rec_yds": 40.0}}
        for i, n in enumerate(names):
            g[n] = {"targets": 9.0 - i, "receptions": 6.0 - i, "rec_yds": 80.0 - 15 * i}
        games.append((2026, week, g))
    pos = dict({n: "WR" for n in names}, **{f"{code} Passer": "QB", f"{code} Back": "RB", f"{code} End": "TE"})
    line = dict({m: 1.0 for m in SB.DEF_MARKETS.values()}, tk=9.0, recent=True)
    return {"games": games, "positions": pos, "kicker": f"{code} Kicker", "kick_rate": 0.86,
            "defenders": {n: dict(line) for n in (tackler or f"{code} Tackler", f"{code} Safety")}}


def _game(away: str, home: str) -> dict:
    return {"away": away, "home": home, "spread": -3.0, "total": 45.0, "date": "2027-01-03", "kickoff": "13:00",
            "state": "pre"}


def test_another_clubs_man_with_his_name_never_sits_him():
    from engine import simgameboard as SB
    out = SB.out_players(REPORT, "nfl", _two())
    logs = {"MIN": _club_logs("MIN", star=JJ), "GB": _club_logs("GB"), "CLE": _club_logs("CLE", tackler=JJ),
            "PIT": _club_logs("PIT")}
    proj, tds = {"MIN": {JJ: {"rec_yds": 74.0}}}, {"MIN": {JJ: 0.41}}
    vikings = SB.game_inputs(_game("MIN", "GB"), logs, proj, tds, out, {})
    assert JJ in vikings["teams"]["MIN"]["receivers"], "the Browns' linebacker is out; the Vikings' receiver plays"
    assert vikings["proj"]["MIN"] == {JJ: {"rec_yds": 74.0}} and vikings["td"]["MIN"] == {JJ: 0.41}
    # his club's own man listed out sits, and so does the one traded while hurt (one man, wherever he is listed)
    assert not {"MIN Wide", "MIN Traded"} & set(vikings["teams"]["MIN"]["receivers"])
    browns = SB.game_inputs(_game("PIT", "CLE"), logs, {}, {}, out, {})
    assert JJ not in browns["teams"]["CLE"]["defenders"] and "CLE Safety" in browns["teams"]["CLE"]["defenders"]
    # and when the two clubs meet, each man is read on his own side
    both = SB.game_inputs(_game("CLE", "MIN"), logs, proj, tds, out, {})
    assert JJ in both["teams"]["MIN"]["receivers"] and JJ not in both["teams"]["CLE"]["defenders"]
    note = SB.injury_note({"scan": {"injuries": [{"player": JJ, "team": "CLE", "status": "Out"}]}},
                          [[JJ, 1, "WR"]], ("CLE", "MIN"), None, _two())
    assert note == {"out": [[JJ, "CLE", "out"]], "in": []}, note


def test_a_shared_name_is_told_by_the_rosters_or_not_at_all():
    from engine import simgameboard as SB
    assert _two() == {"justinjefferson": {"CLE", "MIN"}}
    assert SB.two_clubs(None) == {} == SB.two_clubs({"teams": {}})
    # no rosters to tell them apart, or a club the map does not know: out wherever he is, the safe way round
    for out in (SB.out_players(REPORT, "nfl", {}),
                SB.out_players({"sports": {"nfl": [{"team": "Browns", "player": JJ, "status": "Out"}]}}, "nfl",
                               _two())):
        assert "justinjefferson" in SB.out_at(out, "MIN") and "justinjefferson" in SB.out_at(out, "CLE")
    # the Rams are "LA" on the rosters and "LAR" on some boards: one club
    rams = {"teams": {"LA": {"players": [{"player": "Byron Young"}]}, "PHI": {"players": [{"player": "Byron Young"}]}}}
    out = SB.out_players({"sports": {"nfl": [{"team": "Los Angeles Rams", "player": "Byron Young", "status": "Out"}]}},
                         "nfl", SB.two_clubs(rams))
    assert "byronyoung" in SB.out_at(out, "LAR") and "byronyoung" not in SB.out_at(out, "PHI")


def test_basketball_and_hockey_read_a_shared_name_by_club_too():
    from engine import simcourtboard as CB, simrinkboard as RB
    inj = {"sports": {"nba": [{"team": "Utah Jazz", "player": "Same Name", "status": "Out"}],
                      "nhl": [{"team": "Utah Mammoth", "player": "Same Name", "status": "Injured Reserve"}]}}
    two = {"samename": {"UTA", "DEN"}, "other": {"COL", "UTA"}}
    man = {"min": 30.0, "missed": 0, "pts": 0.6, "minutes": 900.0}
    rates = {c: {"Same Name": dict(man), "Mate": dict(man)} for c in ("UTA", "DEN")}
    got = {c: set(CB.team_inputs(c, {}, rates, {}, CB.out_players({}, inj, "nba", two))["players"])
           for c in ("UTA", "DEN")}
    assert got == {"UTA": {"Mate"}, "DEN": {"Same Name", "Mate"}}, got
    two = {"samename": {"UTA", "COL"}}
    skater = {"pos": "C", "toi": 17.0, "att60": 9.0, "a60": 1.0, "missed": 0}
    side = {"skaters": {n: dict(skater) for n in ("Same Name", "Mate")}, "goalies": {"Same Name": {}, "Goalie": {}},
            "pp": {}}
    out = RB.out_players({}, inj, two)
    t = {c: RB.team_inputs(c, {}, {}, {c: side}, {}, out) for c in ("UTA", "COL")}
    assert "Same Name" in t["COL"]["skaters"] and "Same Name" in t["COL"]["goalies"]
    assert "Same Name" not in t["UTA"]["skaters"] and "Same Name" not in t["UTA"]["goalies"]


def test_the_lane_and_the_page_never_take_him_for_the_other_man():
    import launch
    import simgame_build as B
    from engine import simgameboard as SB
    two = _two()
    vikings = {"away": "MIN", "home": "GB", "roster": [[JJ, 0, "WR"], ["GB Passer", 1, "QB"]]}
    browns = {"away": "PIT", "home": "CLE", "roster": [[JJ, 1, "LB"]]}
    out = SB.out_players(REPORT, "nfl", two)
    assert SB.ruled_out(vikings, out) == [] and SB.ruled_out(browns, out) == [JJ]
    # between passes the launcher reads the files' players against the report: his file never holds the lane
    keep_path, keep_pub = SB.players_path, launch._simgame_public
    with tempfile.TemporaryDirectory() as d:
        players, inj = Path(d) / "simplayers_nfl.json", Path(d) / "injuries.json"
        inj.write_text(json.dumps(REPORT))
        try:
            SB.players_path = lambda league="nfl": players
            launch._simgame_public = lambda league="nfl": {}
            for doc, waits in ((vikings, False), (browns, True)):
                B.note_players(players, {"nfl_sim_x.json": SB.players_in(doc, two)})
                assert launch._sim_out_pending("nfl", injuries_path=inj) is waits, (doc, players.read_text())
        finally:
            SB.players_path, launch._simgame_public = keep_path, keep_pub
    # the file says whose name else it is, and the page leaves that club's row alone
    assert SB.others_of(vikings, two, "nfl") == {"justinjefferson": ["Cleveland Browns"]}
    assert SB.others_of({"away": "GB", "home": "CHI", "roster": [["GB Passer", 0, "QB"]]}, two, "nfl") == {}
    if not _node():
        print("      (page check skipped: no node)")
        return
    prog = ("const I = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
            "process.stdout.write(JSON.stringify(I.docs.map((d) => T.ruledOutNow(d, I.b, 'nfl'))));")
    his = {"sports": {"nfl": REPORT["sports"]["nfl"]
                      + [{"team": "Minnesota Vikings", "player": JJ, "status": "Doubtful"}]}}
    doc = dict(vikings, others=SB.others_of(vikings, two, "nfl"))
    assert _js(prog, {"docs": [doc, browns], "b": REPORT}) == [[], [[JJ, "Out"]]], "the page called a healthy man out"
    assert _js(prog, {"docs": [doc], "b": his}) == [[[JJ, "Doubtful"]]], "and names him when it is really him"


def test_the_nightly_pass_plays_him_and_says_so_in_the_file():
    """End to end (simgame_build.main): the Vikings' game on the board, the Browns' man on the report."""
    import sqlite3
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "web" / "data").mkdir(parents=True)
        (d / "web" / "data" / "injuries.json").write_text(json.dumps(REPORT))
        (d / "web" / "data" / "rosters_nfl.json").write_text(json.dumps(ROSTERS))
        conn = sqlite3.connect(d / "h.db")
        conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT,"
                     " player TEXT, team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL)")
        for code, star in (("MIN", JJ), ("GB", "")):
            club = _club_logs(code, star=star)
            conn.executemany("INSERT INTO player_game_logs VALUES ('nfl',2026,?,?,?,?,'OPP',?,1,?,?)",
                             [(str(week), f"{code}{week}", p, code, club["positions"][p], m, v)
                              for _s, week, g in club["games"] for p, line in g.items() for m, v in line.items()])
        conn.commit()
        conn.close()
        (d / "board.json").write_text(json.dumps({"games": [dict(_game("MIN", "GB"), date="2099-01-01")]}))
        code = ("import sys; sys.path.insert(0, %r)\n"
                "from pathlib import Path\n"
                "import engine.db as D\n"
                "o = D.connect\n"
                "D.connect = lambda path=None: o(%r)\n"
                "import engine.simgameboard as SB\n"
                "SB.reserve_list = lambda league, season: {}\n"
                "import engine.simgame as S\n"
                "real = S.run\n"
                "S.run = lambda inputs, **kw: real(inputs, **dict(kw, cal_rounds=1, cal_trials=100))\n"
                "import simgame_build as B\n"
                "B.ROOT = Path(%r)\n"
                "sys.exit(B.main(['--board', %r, '--out', %r, '--trials', '200', '--state', %r]))\n") % (
            str(ROOT), str(d / "h.db"), str(d), str(d / "board.json"), str(d / "built"), str(d / "state.json"))
        for said in ("1 game(s) played", "0 game(s) played"):
            r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
            assert r.returncode == 0 and said in r.stdout, r.stdout + r.stderr
        doc = json.loads((d / "built" / "nfl_sim_2099-01-01_MIN_GB.json").read_text())
        names = [r[0] for r in doc["roster"] if r[1] == 0]
        assert JJ in names and "MIN Wide" not in names, names
        assert doc["others"] == {"justinjefferson": ["Cleveland Browns"]}
        noted = json.loads((d / "state.json").read_text())
        assert noted["outs"] == noted["out_kept_n"] == 0, noted
        files = json.loads((d / "simplayers_nfl.json").read_text())["files"]
        assert "justinjefferson@MIN" in files["nfl_sim_2099-01-01_MIN_GB.json"], files


# ---- every seat reads the list (29 December 2026) --------------------------------------------------------------------

def _seat(gone=(), relief: dict | None = None, kickers=None, **kw):
    """The home club's seats with ``gone`` out: ``relief`` {week: {passer: attempts}} throws beside its starter."""
    from engine import simgameboard as SB
    logs = _club_logs("HOM")
    for week, line in (relief or {}).items():
        for p, n in line.items():
            logs["games"][week - 9][2][p] = {"pass_att": float(n)}
    if kickers:
        logs["kickers"] = kickers
    return SB.team_inputs("HOM", logs, kw.pop("proj", {}), {SB._norm(n) for n in gone}, **kw)


def test_no_quarterback_who_is_ruled_out_is_seated():
    from engine import simgame as S, simgameboard as SB
    assert _seat()["qb"] == "HOM Passer"
    # he threw every pass of the newest game, and nothing says who starts: the newest man who threw before him
    out = ["HOM Passer"]
    assert _seat(out, {10: {"HOM Older": 30.0}, 13: {"HOM Second": 22.0, "HOM Third": 4.0}})["qb"] == "HOM Second"
    # the man who relieved him is out as well, and a receiver's one trick throw makes nobody a passer
    both = out + ["HOM Second"]
    t = _seat(both, {16: {"HOM Second": 9.0}, 15: {"HOM Wide": 1.0}, 12: {"HOM Older": 18.0}})
    assert t["qb"] == "HOM Older", t["qb"]
    # a book still pricing him alone, a replacement who is out himself: nobody by name
    change = [{"team": "HOM", "starter": "HOM Passer", "replacement": "HOM Second"}]
    for t in (_seat(out), _seat(out, proj={"HOM Passer": {"pass_yds": 245.0}}), _seat(both, qb_changes=change)):
        assert t["qb"] is None and "HOM Passer" not in t["rushers"], t
    assert _seat(out, qb_changes=change)["qb"] == "HOM Second", "the depth chart's man, when he plays"
    assert _seat(out, proj={"HOM Passer": {"pass_yds": 245.0}, "HOM Second": {"pass_yds": 190.0}})["qb"] == "HOM Second"
    # the game is still played, under names nobody has
    logs = {"HOM": _club_logs("HOM"), "AWY": _club_logs("AWY")}
    gone = {SB._norm("HOM Passer"), SB._norm("AWY Kicker")}
    doc = S.run(SB.game_inputs(_game("AWY", "HOM"), logs, {}, {}, gone, {}), trials=60, cal_rounds=1, cal_trials=60,
                date="2027-01-03")
    names = [r[0] for r in doc["roster"]]
    assert "HOM QB" in names and "HOM Passer" not in names, names
    assert SB.ruled_out(doc, gone - {"awykicker"}) == []


def test_no_kicker_who_is_ruled_out_is_seated():
    import sqlite3
    from engine import simgameboard as SB
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT,"
                 " team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL)")
    club = _club_logs("KC")
    rows = [(week, p, m, v) for _s, week, g in club["games"] for p, line in g.items() for m, v in line.items()]
    # the regular through week 15, a man signed for week 16, one who filled in during week 10, one cut in week 3
    for week, who, tries, made in [(w, "Regular", 3, 3) for w in range(9, 16) if w != 10] + [
            (16, "Signed", 2, 1), (10, "Fill In", 2, 2), (3, "Cut Early", 4, 1)]:
        rows += [(week, who, "fg_att", tries), (week, who, "fg_made", made)]
    conn.executemany("INSERT INTO player_game_logs VALUES ('nfl',2026,?,'g',?,'KC','OPP','',1,?,?)",
                     [(str(w), p, m, v) for w, p, m, v in rows])
    logs = SB.team_logs(conn, ["KC"], (2025, 2026))["KC"]
    assert [k for k, _r in logs["kickers"]] == ["Signed", "Regular", "Fill In"], logs["kickers"]
    assert (logs["kicker"], logs["kick_rate"]) == logs["kickers"][0], "the kicker with nobody out is who it was"
    assert abs(logs["kick_rate"] - (1 + 0.845 * 20) / 22) < 1e-9

    def seat(*gone):
        t = SB.team_inputs("KC", logs, {}, set(map(SB._norm, gone)))
        return t["kicker"], t["kick_rate"]
    assert seat() == logs["kickers"][0] and seat("Signed") == logs["kickers"][1]
    assert seat("Signed", "Regular") == logs["kickers"][2]
    assert seat("Signed", "Regular", "Fill In") == (None, None), "a man cut in September never kicks for him"


def test_the_reserve_list_finds_the_defence_and_the_kicker():
    from engine import simgameboard as SB
    logs = {"LAR": _club_logs("LAR"), "PHI": _club_logs("PHI", tackler="Byron Young")}
    logs["LAR"]["defenders"]["Byron Young"] = dict(logs["LAR"]["defenders"]["LAR Safety"])
    logs["PHI"]["defenders"]["Long Gone"] = dict(logs["PHI"]["defenders"]["PHI Safety"], recent=False)
    res = {("PHI", "byron young"): "on injured reserve", ("PHI", "long gone"): "on injured reserve",
           ("LA", "lar kicker"): "on injured reserve", ("LA", "lar wide"): "on the PUP list"}
    rows = SB.reserve_rows(res, logs, ("LAR", "PHI"))
    assert [(r["player"], r["team"]) for r in rows] == [("LAR Wide", "LAR"), ("LAR Kicker", "LAR"),
                                                        ("Byron Young", "PHI")], rows
    # each club's own man: the Eagles' Byron Young sits, the Rams' plays, in the same game
    out = {SB.at_club(r["player"], r["team"]) for r in rows}
    teams = SB.game_inputs(_game("LAR", "PHI"), logs, {}, {}, out, {})["teams"]
    assert "Byron Young" in teams["LAR"]["defenders"] and "Byron Young" not in teams["PHI"]["defenders"]
    assert teams["LAR"]["kicker"] is None and teams["PHI"]["kicker"] == "PHI Kicker"
    assert "LAR Wide" not in teams["LAR"]["receivers"]


def test_the_if_he_sits_version_leaves_the_reserve_list_out_too():
    from engine import simgameboard as SB
    logs = {"HOM": _club_logs("HOM"), "AWY": _club_logs("AWY")}
    scen = {"team": "HOM", "starter": "HOM Passer", "replacement": "HOM Second", "tier": "downgrade"}
    rows = SB.reserve_rows({("HOM", "hom wide"): "on injured reserve"}, logs, ("AWY", "HOM"))
    inputs, meta = SB.sits_inputs(_game("AWY", "HOM"), scen, logs, {}, {}, {SB.at_club(r["player"], r["team"])
                                                                          for r in rows})
    assert "HOM Wide" not in inputs["teams"]["HOM"]["receivers"] and inputs["teams"]["HOM"]["qb"] == "HOM Second"
    assert meta["starter"] == "HOM Passer"
    src = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    assert "got = SB.sits_inputs(g, scen, logs, proj, tds, outs_of(g), board, routes)" in src, "the build hands it them"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
