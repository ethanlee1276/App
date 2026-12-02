"""If he sits: a game whose starting quarterback is listed questionable is played a second time (2 December 2026).

The board already prices a questionable starter's team both ways (engine/qbscenario) and the game report says both.
The Sim Game now plays the second version too (engine/simgameboard.sits_inputs, simgame_build): the backup starts,
the starter is out, the receivers move as the board's own if-he-sits change moves them (engine/qbchange.EFFECT and
the backup's lean, engine/qblean), and the team's line moves by what the market did when a team's usual starter sat
(tools/qb_sits_study.py: 3.0 points behind a downgrade, none behind a backup as good). The page offers both versions
(js/simgame.js showSits); the parlay builder and the record stay on the game as the board has it.

Run directly: `python3 tests/test_sim_sits.py`
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def test_the_line_moves_only_the_points_of_the_team_whose_starter_sits():
    from engine import simgameboard as SB
    from engine.simgame import implied_points
    g = {"home": "HOM", "away": "AWY", "spread": -3.0, "total": 44.0}
    h0, a0 = implied_points(-3.0, 44.0)
    sp, tot = SB.sits_line(g, "HOM", -3.0)
    h1, a1 = implied_points(sp, tot)
    assert abs(h1 - (h0 - 3.0)) < 1e-9 and abs(a1 - a0) < 1e-9, (h0, a0, h1, a1)
    assert (sp, tot) == (0.0, 41.0)
    assert SB.sits_line(g, "AWY", -3.0) == (-6.0, 41.0)
    assert SB.sits_line(g, "HOM", 0.0) == (-3.0, 44.0)
    # the measured moves: a downgrade's 3 points (tools/qb_sits_study), none behind a backup as good
    assert SB.SITS_POINTS == {"downgrade": -3.0, "similar": 0.0}


def test_a_touchdown_chance_moves_with_its_teams_scoring():
    from engine import simgameboard as SB
    assert SB._scaled_td(0.4, 1.0) == 0.4
    low = SB._scaled_td(0.4, 0.88)
    assert 0.3 < low < 0.4 and abs(low - (1 - 0.6 ** 0.88)) < 1e-4
    assert SB._scaled_td(0.4, 0.0) == 0.0 and SB._scaled_td(1.0, 1.0) <= 0.999


def test_the_version_s_file_is_never_taken_for_a_game_of_its_own():
    from engine import gate, simgameboard as SB
    g = {"date": "2026-12-07", "away": "TB", "home": "NO"}
    name = SB.sits_file_name(g, "TB")
    assert name == "nfl_simsits_2026-12-07_TB_NO_TB.json", name
    assert not name.startswith(SB.prefix("nfl")), "the list, the sweep of games and the record would read it"
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / name).write_text("{}")
        (Path(d) / "nfl_sim_2026-12-07_TB_NO.json").write_text("{}")
        assert [p.name for p in SB.kept_files(d)] == ["nfl_sim_2026-12-07_TB_NO.json"]
        assert [p.name for p in SB.sits_kept(d)] == [name]
    # members only, through the same door as the game's own file
    assert gate.full_board_file(name) is not None and not gate.is_free(name)
    assert {"sits", "sits_left", "sits_files"} <= set(SB.STATE_KEYS)


def _played(scen, proj, tds, logs=None, qb_pick=None):
    """sits_inputs with the profile step stubbed: what each team was built from, and the result."""
    from engine import simgameboard as SB
    g = {"home": "NO", "away": "TB", "spread": 3.0, "total": 46.0, "date": "2026-12-07"}
    seen = {}

    def team(code, lg, pj, out, changes, league, starter=None):
        seen[code] = {"proj": pj, "out": set(out), "starter": starter}
        return {"qb": qb_pick or starter or f"{code} Usual", "receivers": {}, "rushers": {}}
    orig = SB.team_inputs
    try:
        SB.team_inputs = team
        got = SB.sits_inputs(g, scen, logs or {"TB": {"positions": {"Wide Out": "WR", "Tight End": "TE"}}},
                             proj, tds, {"someoneout"}, {"qb_changes": []})
    finally:
        SB.team_inputs = orig
    return g, seen, got


def test_the_backup_starts_his_receivers_move_and_the_starter_is_out():
    from engine import qbchange
    proj = {"TB": {"Baker Mayfield": {"pass_att": 34.0, "pass_yds": 250.0},
                   "Wide Out": {"receptions": 6.0, "rec_yds": 80.0},
                   "Tight End": {"receptions": 4.0, "rec_yds": 40.0},
                   "Lead Back": {"rush_att": 15.0, "rush_yds": 60.0}},
            "NO": {"Other Passer": {"pass_att": 33.0}}}
    tds = {"TB": {"Baker Mayfield": 0.1, "Wide Out": 0.4}, "NO": {"Other Back": 0.3}}
    scen = {"team": "TB", "starter": "Baker Mayfield", "replacement": "Kyle Trask", "tier": "downgrade",
            "status": "QUESTIONABLE", "headline": "Kyle Trask starts if Baker Mayfield sits",
            "news": {"text": "Mayfield is expected to be a game-time call.", "posted": "2026-12-05T18:00:00Z"}}
    g, seen, got = _played(scen, proj, tds)
    assert got is not None
    inputs, meta = got
    # the backup is named the starter and the starter is out (the other team's out list kept)
    assert seen["TB"]["starter"] == "Kyle Trask" and "bakermayfield" in seen["TB"]["out"]
    assert "someoneout" in seen["TB"]["out"] and inputs["teams"]["TB"]["qb"] == "Kyle Trask"
    assert "Baker Mayfield" not in seen["TB"]["proj"] and "Baker Mayfield" not in inputs["proj"]["TB"]
    # the receivers move by the board's own measured effect; the tight end and the back as the board has them
    wr = inputs["proj"]["TB"]["Wide Out"]
    assert abs(wr["receptions"] - 6.0 * qbchange.EFFECT[("receptions", "WR", "downgrade")]) < 1e-3, wr
    assert abs(wr["rec_yds"] - 80.0 * qbchange.EFFECT[("rec_yds", "WR", "downgrade")]) < 1e-3, wr
    assert inputs["proj"]["TB"]["Tight End"] == {"receptions": 4.0, "rec_yds": 40.0}
    assert inputs["proj"]["TB"]["Lead Back"] == {"rush_att": 15.0, "rush_yds": 60.0}
    assert inputs["proj"]["NO"] == proj["NO"], "the other side is played as the board has it"
    # the line: the away team (3-point favourites) down 3 points, a pick 'em; the home side's held; its touchdown
    # chances with it
    assert (inputs["spread"], inputs["total"]) == (0.0, 43.0), (inputs["spread"], inputs["total"])
    assert "Baker Mayfield" not in inputs["td"]["TB"] and inputs["td"]["TB"]["Wide Out"] < 0.4
    assert inputs["td"]["NO"] == {"Other Back": 0.3}
    assert meta["points"] == -3.0 and meta["was"] == {"spread": 3.0, "total": 46.0}
    assert meta["replacement"] == "Kyle Trask" and meta["status"] == "QUESTIONABLE" and meta["news"]["text"]
    # the news rides beside the version, never in what it is played from (a new blurb plays nothing again)
    assert "sits" not in inputs and "news" not in json.dumps(inputs)
    # nothing the caller passed was changed
    assert proj["TB"]["Wide Out"] == {"receptions": 6.0, "rec_yds": 80.0} and "Baker Mayfield" in tds["TB"]


def test_the_backup_s_own_lean_and_a_backup_as_good_as_the_starter():
    proj = {"TB": {"Baker Mayfield": {"pass_att": 34.0}, "Wide Out": {"receptions": 6.0, "rec_yds": 80.0},
                   "Tight End": {"receptions": 4.0, "rec_yds": 40.0}}}
    scen = {"team": "TB", "starter": "Baker Mayfield", "replacement": "Kyle Trask", "tier": "similar",
            "lean": {"factors": {"WR": 1.05, "TE": 0.9}}}
    _g, _seen, got = _played(scen, proj, {})
    inputs, meta = got
    # no downgrade: the receivers move only by his lean, and the line holds
    assert abs(inputs["proj"]["TB"]["Wide Out"]["receptions"] - 6.3) < 1e-3
    assert abs(inputs["proj"]["TB"]["Tight End"]["rec_yds"] - 36.0) < 1e-3
    assert (inputs["spread"], inputs["total"]) == (3.0, 46.0) and meta["points"] == 0.0


def test_a_version_that_cannot_be_played_is_left_out():
    proj = {"TB": {"Baker Mayfield": {"pass_att": 34.0}}}
    base = {"team": "TB", "starter": "Baker Mayfield", "replacement": "Kyle Trask", "tier": "downgrade"}
    for scen in (dict(base, tier="return"), dict(base, tier=None), dict(base, replacement=""),
                 dict(base, team="DAL"), dict(base, starter="")):
        assert _played(scen, proj, {})[2] is None, scen
    # the profile would not start the backup (another passer took it): no version that says it did
    assert _played(base, proj, {}, qb_pick="Somebody Else")[2] is None


def test_the_build_plays_each_version_and_the_list_offers_it():
    import simgame_build as B
    src = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    # after every game, in what is left of the pass's budget, keyed on its own inputs; the news rewritten alone
    assert 'if league == "nfl":' in src and "QS.for_game(board" in src and "SB.sits_inputs(" in src
    assert src.index("for g, fname, inputs, tickets, key, have in slate:") < src.index("SB.sits_inputs(")
    assert "SITS_KEY" in src and "write(full_dir, sname, dict(old, sits=meta))" in src
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        game = {"away": "TB", "home": "NO", "date": "2026-12-07", "kickoff": "13:00", "median": [20, 23],
                "p_home_win": 0.6}
        (d / "nfl_sim_2026-12-07_TB_NO.json").write_text(json.dumps(game))
        (d / "nfl_simsits_2026-12-07_TB_NO_TB.json").write_text(json.dumps(dict(game, sits={"team": "TB"})))
        meta = {"team": "TB", "starter": "Baker Mayfield", "replacement": "Kyle Trask", "points": -3.0,
                "file": "nfl_simsits_2026-12-07_TB_NO_TB.json"}
        ix = B.index_doc(d, "nfl", [], {"nfl_sim_2026-12-07_TB_NO.json": [meta]})
        assert len(ix["games"]) == 1, "the version is never a game of its own on the list"
        assert ix["games"][0]["sits"] == [meta]
        assert "sits" not in B.index_doc(d, "nfl", [])["games"][0], "a starter no longer unsure is not offered"
        # the sweep takes a version's file when its game is gone, as it takes the game's
        import datetime as dt
        assert B.sweep(d, dt.date(2026, 12, 7) + dt.timedelta(days=B.KEEP_DAYS + 1), "nfl") == 2
        assert not list(d.glob("*.json"))


def test_the_page_offers_both_versions_and_says_what_moved():
    import shutil
    import subprocess
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    sits = [{"team": "TB", "starter": "Baker Mayfield", "replacement": "Kyle Trask", "status": "QUESTIONABLE",
             "tier": "downgrade", "points": -3.0, "spread": 6.0, "total": 43.0, "file": "nfl_simsits_x_TB.json",
             "news": {"text": "Mayfield is a game-time call."}}]
    even = [dict(sits[0], tier="similar", points=0.0, spread=3.0, total=46.0, status="GTD", news=None)]
    g = {"away": "TB", "home": "NO", "spread": 3.0, "total": 46.0}
    prog = ("global.window = global; global.document = { addEventListener() {} };\n"
            "global.escapeHtml = (s) => String(s);\n" + js + "\n"
            "const [S, E, G] = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T = window.QBSim._test;\n"
            "const card = (f) => { const slot = { innerHTML: '' };"
            " return { slot, dataset: { simFile: f }, querySelector: () => slot }; };\n"
            "const ix = (sits) => ({ games: [{ file: 'f.json', away: 'TB', home: 'NO', p_home_win: 0.4,"
            " median: { away: 23, home: 20 }, sits }] });\n"
            "const list = (sits) => { const c = card('f.json');"
            " T.decorate({ querySelectorAll: () => [c] }, ix(sits)); return c.slot.innerHTML; };\n"
            "process.stdout.write(JSON.stringify({off: T.sitsHTML(S, '', G), on: T.sitsHTML(S, S[0].file, G),"
            " even: T.sitsHTML(E, E[0].file, G), list: list(S), plain: list(undefined)}));")
    with tempfile.TemporaryDirectory() as d:
        pf = Path(d) / "page.js"
        pf.write_text(prog, encoding="utf-8")
        out = subprocess.run([node, str(pf)], input=json.dumps([sits, even, g]), capture_output=True, text=True,
                             timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    # two buttons: the game as the board has it (pressed) and the version; no note until the version is picked
    assert got["off"].count('<button type="button" class="sgp-sit') == 2, got["off"]
    assert 'class="sgp-sit on" data-file=""' in got["off"]
    assert "If Baker Mayfield plays" in got["off"] and "If Baker Mayfield sits" in got["off"]
    assert "Kyle Trask starts" in got["off"] and "sgp-sits-note" not in got["off"]
    on = got["on"]
    assert 'class="sgp-sit on" data-file="nfl_simsits_x_TB.json"' in on and 'aria-pressed="true"' in on
    assert "Baker Mayfield is listed questionable" in on and "3 fewer points" in on and "250 first starts" in on
    assert "<q>Mayfield is a game-time call.</q>" in on and "O/U 43" in on
    # a backup as good as the starter: the line holds, and the page says so
    assert "the line holds" in got["even"] and "140 first starts" in got["even"]
    assert "a game-time decision" in got["even"] and "<q>" not in got["even"]
    # the list says which games were also played as if their starter sits
    assert got["list"].count('class="sgl-sits"') == 1 and "Also played if Baker Mayfield sits" in got["list"]
    assert "sgl-sits" not in got["plain"]
    # the page asks for the version's own file; the builder stays on the game as the board has it
    assert "loadSim(ctx.file || fileFor(g))" in js and "build.hidden = !!on" in js
    assert 'league === "nfl" && !startedOf(g)' in js


def test_the_study_reads_a_first_start_against_the_starter_s_own_games():
    from tools import qb_sits_study as Q
    rows = []
    # a team whose usual starter starts four games, then sits for a backup with no passes; its line drops 3 points
    for wk in range(1, 7):
        sits = wk == 5
        rows.append({"game_id": f"g{wk}", "season": "2024", "game_type": "REG", "week": str(wk),
                     "home_team": "HOM", "away_team": f"O{wk}", "spread_line": "0.0" if sits else "3.0",
                     "total_line": "44.0" if sits else "47.0", "home_qb_name": "Backup Guy" if sits else "Star Guy",
                     "away_qb_name": f"Other {wk}", "home_score": "20", "away_score": "17"})
    games = Q.load_games(rows)
    assert len(games) == 6
    res = Q.measure(games, {})
    moves = [r["move"] for r in res["downgrade"]]
    assert len(moves) == 1 and abs(moves[0] - (-3.0)) < 1e-6, res
    # the usual starter's next start after the backup's is not a first start, and his own starts are the control
    assert len(res["control"]) == 2 and all(abs(r["move"]) < 1e-6 for r in res["control"]), res["control"]
    # the board's tier: a backup within 90% of the starter's yards an attempt, at 50 attempts or more, is similar
    pas = Q.load_passing([{"position": "QB", "season_type": "REG", "season": "2023", "week": "3",
                           "player_display_name": n, "attempts": a, "passing_yards": y}
                          for n, a, y in (("Star Guy", "300", "2100"), ("Backup Guy", "60", "300"))])
    assert Q.tier_of(pas, 2024, 5, "Star Guy", "Backup Guy") == "downgrade"   # 5.0 against 7.0 a throw
    pas[2023][3]["backup guy"] = (60.0, 390.0)                                  # 6.5: within 90%
    assert Q.tier_of(pas, 2024, 5, "Star Guy", "Backup Guy") == "similar"
    pas[2023][3]["backup guy"] = (40.0, 300.0)                                  # 7.5, but under 50 attempts
    assert Q.tier_of(pas, 2024, 5, "Star Guy", "Backup Guy") == "downgrade"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
