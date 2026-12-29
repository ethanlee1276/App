"""One simulator on every report and game page (7 December 2026).

Ethan: "it seems like the sims is misconstruing informations and we are not showing the same info." An NFL game's
report (the market, the short version, how the game could go, who we think wins) and its page's replay panel quoted
the drive simulator (engine/drivesim: the posted lines alone, 4,000 games, "drive by drive"), while the Sim Games page
shows the play-by-play sims' own 10,000 games. One game carried two "our simulation" chances to win, cover and go
over. Now:

  * engine/simgameboard.report_sim reads a game's kept Sim Games file into the shape the report and the page already
    read (win, cover and over at the lines the games were played at, one-score and blowout shares, the six-bucket
    margin), marked ``source`` "simgame";
  * the NFL build quotes it on every game the Sim Games have played (attach_report_sims), and nothing of a simulation
    on a game they have not: the drive simulator keeps only its journal;
  * every sentence that quotes it says how it played the games ("play by play", from "both teams' players"), and the
    page's panel says they are the Sim Games' own;
  * every other league's report quotes its own Sim Games the same way (college football, basketball "possession by
    possession", hockey "shift by shift", baseball "pitch by pitch"), and the numbers are a member's on every board.

    python3 tests/test_one_simulator_on_every_report.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gamereport as R                                   # noqa: E402
from engine import simgameboard as SB                                # noqa: E402


def _doc(home_by=(-3, 0, 3, 7, 10, 17), trials=10_000):
    """A kept Sim Games file: 10,000 games, a home margin a sixth of the time at each of ``home_by``."""
    hist = [0] * 61
    for m in home_by:
        hist[m + 30] += trials // len(home_by)
    hist[30 + home_by[0]] += trials - sum(hist)
    return {"away": "GB", "home": "DET", "date": "2026-12-07", "trials": trials, "p_home_win": 0.61,
            "p_home_cover": 0.52, "p_push": 0.03, "p_over": 0.47, "margin_sd": 13.4, "spread": -3.0,
            "total": 47.5, "margin_hist": hist}


def test_a_sim_games_file_reads_in_the_shape_the_report_reads():
    s = SB.report_sim(_doc())
    assert s["source"] == "simgame" and s["trials"] == 10_000
    assert (s["p_home_win"], s["cover"], s["cover_push"], s["over"]) == (0.61, 0.52, 0.03, 0.47), s
    assert (s["spread"], s["total"], s["margin_sd"]) == (-3.0, 47.5, 13.4)
    # home by 17 / 10 / 3 and 7 / -, away by 3 (a tie counted nowhere, as the drive simulator counts it)
    sixth = round((10_000 // 6) / 10_000, 4)
    assert s["margin_hist"] == [sixth, sixth, round(2 * sixth, 4), round(1 - 5 * sixth, 4), 0.0, 0.0], s["margin_hist"]
    assert s["one_score"] == round(1 - 2 * sixth, 4) and s["blowout"] == sixth, s
    for bad in (None, {}, {"trials": 0, "p_home_win": 0.5, "margin_hist": [0] * 61},
                {"trials": 10, "p_home_win": 0.5, "margin_hist": [1] * 60}, {"trials": 10, "margin_hist": [1] * 61}):
        assert SB.report_sim(bad) is None, bad


def test_the_board_quotes_the_sim_games_and_nothing_where_they_have_not_played():
    d = Path(tempfile.mkdtemp())
    played = {"away": "GB", "home": "DET", "date": "2026-12-07", "sim": {"trials": 4000, "p_home_win": 0.58}}
    waiting = {"away": "NE", "home": "CHI", "date": "2026-12-07", "sim": {"trials": 4000, "p_home_win": 0.6}}
    broken = {"away": "KC", "home": "LV", "date": "2026-12-07", "sim": {"trials": 4000, "p_home_win": 0.3}}
    (d / SB.file_name(played, "nfl")).write_text(json.dumps(_doc()))
    (d / SB.file_name(broken, "nfl")).write_text("{not json")
    assert SB.attach_report_sims([played, waiting, broken, "junk", {}], "nfl", full_dir=d) == (1, 2)
    assert played["sim"]["source"] == "simgame" and played["sim"]["p_home_win"] == 0.61
    assert "sim" not in waiting and "sim" not in broken, "the drive simulator is never what a page quotes"
    src = (ROOT / "nfl_build.py").read_text(encoding="utf-8")
    assert src.index("drivesim.journal(_sim_recs)") < src.index("_report_sims(result.get(\"games\"), \"nfl\")")
    # a member's alone, as the drive simulator's numbers were (engine/gate: games[].sim on the NFL board)
    from engine import gate
    assert gate.ROW_PAID_KEYS_BY_FILE["recommendations.json"] == ("games", ("sim", "kinds"))


def _report(sim):
    game = {"away": "GB", "home": "DET", "date": "2026-12-07", "kickoff": "13:00", "spread": -3.5, "total": 48.5,
            "home_ml": -160, "away_ml": 135, "sim": sim}
    board = {"date": "2026-W14", "games": [game]}
    return R.to_text(R.build(game, board, names={"GB": "Packers", "DET": "Lions"}))


def test_every_sentence_that_quotes_it_says_how_it_played_the_games():
    text = _report(SB.report_sim(_doc()))
    # the market, at the lines the games were played at (the board has moved to -3.5 and 48.5 since)
    assert ("We simulated this game 10,000 times, play by play, from these lines and both teams' players: DET won "
            "61%, covered −3 in 52% (a push in 3%) and the game went over 47.5 in 47%. That's a simulation, not a pick"
            ) in text, text
    # who we think wins
    assert "Our simulation of the game, play by play, 10,000 times: the Lions 61%." in text, text
    # the short version
    assert "Our simulator, which plays the game out play by play 10,000 times, has the Lions winning 61% of the time" \
        in text, text
    # how the game could go
    assert "10,000 games played play by play from the lines and both teams' players. A simulation, not a pick." in text
    assert "drive by drive" not in text, "the drive simulator's words are gone with its numbers"


def test_an_older_board_with_the_drive_simulator_reads_as_it_did():
    text = _report({"trials": 4000, "p_home_win": 0.58, "cover": 0.5, "over": 0.5, "one_score": 0.45})
    assert "We simulated this game 4,000 times, drive by drive, from these lines and both teams' numbers" in text
    assert R.sim_how({"source": "simgame"}) == "play by play" and R.sim_how(None) == "drive by drive"
    assert R.sim_from({"source": "simgame"}) == "both teams' players" and R.sim_from({}) == "both teams' numbers"


def test_the_game_pages_panel_says_whose_games_they_are():
    src = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")
    assert 'const simOwn = !!(g.sim && g.sim.source === "simgame");' in src
    assert "play by play: the Sim Games’ own games" in src
    assert "They are the games the Sim Games page plays. " in src



def _hoops_doc():
    return {"away": "MIA", "home": "BOS", "date": "2026-10-22", "trials": 10_000, "p_home_win": 0.85,
            "p_home_cover": 0.52, "p_push": 0.0, "p_over": 0.47, "margin_sd": 12.9, "spread": -11.5, "total": 214.5,
            "margin_hist": [[5, 10], [10, 30]]}


def test_every_league_reads_its_own_sim_games_in_its_own_words():
    s = SB.report_sim(_hoops_doc(), "nba")
    assert s == {"source": "simgame", "league": "nba", "trials": 10_000, "p_home_win": 0.85, "cover": 0.52,
                 "cover_push": 0.0, "over": 0.47, "margin_sd": 12.9, "spread": -11.5, "total": 214.5}, s
    assert "margin_hist" not in s, "football's margin buckets are football's"
    words = {lg: R.sim_how({"source": "simgame", "league": lg}) for lg in ("nfl", "cfb", "nba", "cbb", "nhl", "mlb")}
    assert words == {"nfl": "play by play", "cfb": "play by play", "nba": "possession by possession",
                     "cbb": "possession by possession", "nhl": "shift by shift", "mlb": "pitch by pitch"}, words
    import copy
    import importlib
    sys.path.insert(0, str(ROOT / "tests"))
    E = importlib.import_module("test_every_league_gets_a_game_report")
    board, meta = E._nba_board()
    board = copy.deepcopy(board)
    board["games"][0]["sim"] = s
    rep, _line = E._attach(board, "nba", meta=meta)
    text = R.to_text(rep)
    assert ("We simulated this game 10,000 times, possession by possession, from these lines and both teams' "
            "players: BOS won 85%, covered −11.5 in 52% and the game went over 214.5 in 47%. That's a simulation, "
            "not a pick") in text, text


def test_every_build_quotes_them_before_its_reports_and_keeps_them_a_members():
    for build, before in (("nba_build.py", "_lgr.attach(out, args.league, meta=_gr_meta, out=args.out)"),
                          ("mlb_build.py", "_lgr.attach(result, 'mlb', meta=_when, out=args.out)"),
                          ("cfb_build.py", "_gr_line = _greport.attach(out, season=")):
        src = (ROOT / build).read_text(encoding="utf-8")
        assert "_report_sims(" in src and src.index("_report_sims(") < src.index(before), build
    src = (ROOT / "nhl_build.py").read_text(encoding="utf-8")
    assert src.index('("Sim Games numbers"') < src.index('("game reports"'), "hockey's hooks, in order"
    from engine import gate
    for name in ("recommendations.json", "cfb.json", "nba.json", "wnba.json", "cbb.json", "nhl.json",
                 "mlb_recommendations.json"):
        assert gate.ROW_PAID_KEYS_BY_FILE[name] == ("games", ("sim", "kinds")), name
    public = gate.redact({"games": [{"home": "BOS", "away": "MIA", "sim": SB.report_sim(_hoops_doc(), "nba")}]},
                         "nba.json")
    assert public["games"] == [{"home": "BOS", "away": "MIA"}], public


if __name__ == "__main__":
    import inspect
    fails = ran = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                import traceback
                traceback.print_exc(limit=6)
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
