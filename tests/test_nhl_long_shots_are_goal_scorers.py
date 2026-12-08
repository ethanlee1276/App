"""The NHL's Long Shots are its goal scorers (7 December 2026).

Ethan: "NHL should have long shots as well. The long shots for NHL would be goal scorers. So guessing the correct
goal scorer." The anytime scorer was priced on the board all along, but only ever taken on his "no" (400 of the
record's 401 graded goal picks were unders), and the Long Shots tab said hockey had none. Held here:

  * each skater's "to score" price is read on his yes (engine/nhl/scorers): the board's own goals as a chance, pulled
    toward the market's fair chance by the haircut every hockey prop gets, against the best price a reader can take;
  * a pick is a price our chance beats by 10% or more between +120 and +1000, from a steady role, two a game and ten
    on the board, ranked by expected return; a man listed day-to-day or with an unsteady role is shown, never picked;
  * a skater with no price yet is listed by our chance with the price that would make him a pick;
  * the build fills the board and journals the picks at 0.1u on paper; the journal grades an anytime goal off his
    goals in the box score, as an over 0.5;
  * the page opens the tab for the NHL and reads the board as it reads the first-scorer boards.

    python3 tests/test_nhl_long_shots_are_goal_scorers.py
"""
import datetime as dt
import math
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import db, ledger                                       # noqa: E402
from engine.betting import temper_edge                              # noqa: E402
from engine.nhl import scorers as SC                                # noqa: E402

GAMES = [{"home": "COL", "away": "NYI", "date": "2099-12-07", "kickoff": "21:00"},
         {"home": "BOS", "away": "TOR", "date": "2099-12-07", "kickoff": "19:00"}]


def _quotes(yes, no=None, book="FanDuel", sharp_yes=None):
    out = [{"book": book, "line": 0.5, "over_odds": yes, "under_odds": no}]
    if sharp_yes:
        out.append({"book": "Pinnacle", "line": 0.5, "over_odds": sharp_yes, "under_odds": None})
    return out


def _rec(player, team, goals, yes, side="UNDER", fair=None, market="anytime_goal", opp=None, **kw):
    """A priced prop row as nhl_build.price_slate leaves it: its side, its own side's fair chance."""
    p_yes = 1.0 - math.exp(-goals)
    fair_yes = fair if fair is not None else min(0.95, 100.0 / (yes + 100.0) * 0.93)
    row = {"player": player, "team": team, "opponent": opp or "", "market": market, "line": 0.5, "side": side,
           "projection": round(goals, 3), "fair_prob": fair_yes if side == "OVER" else 1.0 - fair_yes,
           "all_lines": _quotes(yes), "proj_minutes": 18.0, "position": "C", "headshot": "",
           "reasons": [f"Ice time: 18.0 min a game — steady", "Something else entirely"],
           "scalpy_pass": "", "scalpy_flags": [], "recent_values": [1, 0, 0, 1], "raw_check": p_yes}
    row.update(kw)
    return row


def test_his_chance_and_the_price_that_makes_a_pick():
    assert abs(SC.chance(0.29) - (1 - math.exp(-0.29))) < 1e-12 and SC.chance(None) == 0.0
    assert SC.fair_odds(0.25) == 300 and SC.fair_odds(0.6) == -150
    # 10% over a 25% chance: decimal 4.4, +340; never shorter than the window's +120, never past +1000
    assert SC.need_odds(0.25) == 340 and SC.need_odds(0.6) == 120
    assert SC.need_odds(0.05) is None and SC.need_odds(0.9) is None
    # the best price a reader can take, the sharp book's only when no other book quoted it
    assert SC.yes_price(_quotes(250, sharp_yes=290)) == (250, "FanDuel")
    assert SC.yes_price([{"book": "Pinnacle", "line": 0.5, "over_odds": 290}]) == (290, "Pinnacle")
    assert SC.yes_price([{"book": "FanDuel", "line": 1.5, "over_odds": 900}]) is None


def test_a_no_row_is_read_on_his_yes_with_the_boards_haircut():
    # Horvat's row was his "no" at -230 (75%); his yes is +170 at another book, our goals 0.29
    rec = _rec("Bo Horvat", "NYI", 0.29, 170, side="UNDER", fair=0.30, opp="COL")
    y = SC._yes_row(rec)
    raw = 1 - math.exp(-0.29)
    want, _e, _c = temper_edge(raw, 0.30, "FanDuel")
    assert abs(y["raw"] - raw) < 1e-9 and abs(y["fair"] - 0.30) < 1e-9 and y["odds"] == 170
    assert abs(y["prob"] - want) < 0.02, (y, want)
    # a row on another line, or another market, is not a scorer
    assert SC._yes_row(dict(rec, line=1.5)) is None and SC._yes_row(dict(rec, market="sog")) is None


def _board_recs():
    return [
        # value: our goals 0.30 (25.9%) against +400 (18.6% fair), 22.3% after the haircut: +11% at the price
        _rec("Value Sniper", "COL", 0.30, 400, opp="NYI"),
        # the likeliest scorer, priced right: no value
        _rec("Star Center", "COL", 0.70, 100, fair=0.50, opp="NYI"),
        # value, but his ice time moved: shown, never a pick
        _rec("Moved Winger", "NYI", 0.30, 400, opp="COL", scalpy_pass="ice time moved 15% over the last 5 games"),
        # value in the other game, on the goals market at 0.5
        _rec("Other Sniper", "BOS", 0.30, 400, market="goals", side="OVER", opp="TOR"),
        # a third value pick in COL's game: two a game
        _rec("Third Man", "COL", 0.29, 420, opp="NYI"),
        _rec("Fourth Man", "COL", 0.28, 430, opp="NYI"),
        # our number far past the market's (36% against 18.6%): read as our error, never a pick
        _rec("Too Good", "NYI", 0.45, 400, opp="COL"),
        # past the window: a defenceman at +1400
        _rec("Long Dman", "NYI", 0.12, 1400, opp="COL"),
    ]


def test_the_board_lists_every_priced_scorer_and_picks_the_value_two_a_game():
    b = SC.board(_board_recs(), GAMES, "2099-12-07")
    names = [r["player"] for r in b["rows"]]
    assert names[0] == "Star Center", names                          # likeliest first
    assert b["quoted"] == 8 and b["games"] == 2
    picks = [r["player"] for r in b["picks"]]
    assert not {"Star Center", "Moved Winger", "Long Dman", "Too Good"} & set(picks), picks
    assert "Other Sniper" in picks, picks
    col = [p for p in b["picks"] if p["team"] == "COL"]
    assert len(col) == SC.PER_GAME, col
    for r in b["picks"]:
        assert r["grade"] == "Goal Scorer" and r["stake_units"] == 0.1 and r["market"] == "anytime_goal"
        assert r["side"] == "OVER" and r["line"] == 0.5 and SC.ODDS[0] <= r["odds"] <= SC.ODDS[1]
        assert r["ev"] >= SC.MIN_EV and abs(r["edge"] - (r["prob"] - r["implied"])) < 1e-9
        assert r["game"] in ("NYI@COL", "TOR@BOS") and r["game_kickoff"]
    # ranked by expected return
    evs = [r["ev"] for r in b["picks"]]
    assert evs == sorted(evs, reverse=True), evs
    # every listed row says the price that would make him a pick
    star = next(r for r in b["rows"] if r["player"] == "Star Center")
    assert star["need_odds"] == SC.need_odds(star["prob"]) and star["priced"] is True


def test_a_skater_with_no_price_is_listed_by_our_chance_and_never_picked():
    gp = {"Unpriced Ace": {"goals": 0.55, "team": "BOS", "opponent": "TOR", "toi": 20.0, "headshot": ""},
          "Unpriced Two": {"goals": 0.20, "team": "BOS", "opponent": "TOR", "toi": 12.0, "headshot": ""},
          "Value Sniper": {"goals": 0.45, "team": "COL", "opponent": "NYI", "toi": 18.0, "headshot": ""},
          "Not Tonight": {"goals": 0.5, "team": "SEA", "opponent": "VAN", "toi": 18.0, "headshot": ""}}
    b = SC.board(_board_recs()[:1], GAMES, "2099-12-07", goal_proj=gp)
    ours = [r["player"] for r in b["ours"]]
    assert ours == ["Unpriced Ace", "Unpriced Two"], ours          # the priced man and a team not on tonight left out
    assert b["ours_games"] == 1
    ace = b["ours"][0]
    assert ace["priced"] is False and ace["need_odds"] == SC.need_odds(1 - math.exp(-0.55))
    # nothing priced at all: the reader's line, and still the list
    empty = SC.board([], GAMES, "2099-12-07", goal_proj=gp)
    assert empty["picks"] == [] and "to score" in empty["why"] and len(empty["ours"]) == 3


def _history(day):
    t = Path(tempfile.mkdtemp())
    L = ledger.connect(t / "l.db")
    ledger.configure_bankroll(L, starting=1000, unit_pct=1)
    H = db.connect(t / "h.db")
    H.execute("INSERT INTO games (sport, season, period, game_id, date, home, away, home_score, away_score) "
              "VALUES ('nhl', 2026, ?, '2026020400', ?, 'COL', 'NYI', 4, 2)", (day, day))
    for player, goals in (("Value Sniper", 1), ("Third Man", 0)):
        db.upsert_player_logs(H, [{"sport": "nhl", "season": 2026, "period": day, "game_id": "2026020400",
                                   "player": player, "team": "COL", "opponent": "NYI", "position": "C", "home": 1,
                                   "market": "anytime_goal", "value": float(goals)}])
    H.commit()
    return L, H


def test_the_picks_are_journaled_on_paper_and_graded_off_his_goals():
    assert "anytime_goal" in ledger.SETTLEABLE_LONGSHOTS
    day = (dt.date.today() - dt.timedelta(days=3)).isoformat()
    L, H = _history(day)
    games = [dict(g, date=day) for g in GAMES]
    b = SC.board(_board_recs(), games, day)
    col = [r for r in b["picks"] if r["team"] == "COL"]
    assert {r["player"] for r in col} == {"Value Sniper", "Third Man"}, col
    n = ledger.log_longshots(L, {"sport": "nhl", "date": day, "games": games, "long_shots": col})
    assert n == 2
    rows = L.execute("SELECT player, market, side, line, stake_units, category FROM bets ORDER BY player").fetchall()
    assert [tuple(r) for r in rows] == [("Third Man", "anytime_goal", "OVER", 0.5, 0.1, "longshot"),
                                       ("Value Sniper", "anytime_goal", "OVER", 0.5, 0.1, "longshot")], rows
    assert ledger.settle_from_history(L, H) == 2
    got = {r["player"]: r["status"] for r in L.execute("SELECT player, status FROM bets")}
    assert got == {"Value Sniper": "won", "Third Man": "lost"}, got


def test_the_build_fills_the_board_and_journals_it():
    src = (ROOT / "nhl_build.py").read_text(encoding="utf-8")
    assert "goal_out: dict | None = None, att_fit: dict | None = None) -> tuple[list[dict], dict]:" in src
    assert "goal_out=goal_proj, att_fit=att_fit)" in src
    assert 'out["goal_scorers"] = _scorers.board(_sc_recs, out["games"], date, goal_proj=_gp)' in src
    assert 'out["long_shots"] = out["goal_scorers"]["picks"]' in src
    assert 'ls = ledger.log_longshots(lconn, {"sport": SPORT, "date": date, "games": out.get("games") or [],' in src
    # a man every book took down is off it; a man listed day-to-day is held off the picks
    assert "if normalize_name(r[\"player\"]) not in pulled]" in src
    assert "f\"listed {r['injury_status']}\" if r.get(\"injury_status\") else \"\"" in src


def test_each_game_keeps_its_own_scorers_for_its_report():
    # The slate's twelve rows leave most games without one; each game keeps its own likeliest priced skaters, the
    # picks marked, for its report (leaguereport.nhl_scorers).
    b = SC.board(_board_recs(), GAMES, "2099-12-07")
    assert set(b["by_game"]) == {"NYI@COL", "TOR@BOS"}, b["by_game"].keys()
    for game, rows in b["by_game"].items():
        assert 0 < len(rows) <= SC.BY_GAME_ROWS
        probs = [r["prob"] for r in rows]
        assert probs == sorted(probs, reverse=True), (game, probs)
        assert set(rows[0]) <= set(SC.GAME_KEYS) | {"pick"}
    picked = {(r["player"], r["team"]) for r in b["picks"]}
    marked = {(r["player"], r["team"]) for rows in b["by_game"].values() for r in rows if r["pick"]}
    assert marked == picked & {(r["player"], r["team"]) for rows in b["by_game"].values() for r in rows}, marked


def test_the_hockey_report_says_who_scores_tonight():
    import copy
    import importlib
    from engine import gamereport as R
    from engine import leaguereport as L
    E = importlib.import_module("test_every_league_gets_a_game_report")
    board = copy.deepcopy(E._nhl_board())
    g = board["games"][0]
    game = f"{g['away']}@{g['home']}"
    # the fixture's report calls Matthews a breakout candidate and fades Pastrnak (a tough goalie)
    rows = [{"player": "Auston Matthews", "team": g["home"], "position": "C", "prob": 0.41, "odds": 175,
             "book": "FanDuel", "implied": 0.3636, "ev": 0.1275, "fair_odds": 144, "pick": True},
            {"player": "David Pastrnak", "team": g["away"], "position": "R", "prob": 0.38, "odds": 200,
             "book": "DraftKings", "implied": 0.3333, "ev": 0.14, "fair_odds": 163, "pick": True},
            {"player": "Mitch Marner", "team": g["home"], "position": "R", "prob": 0.30, "odds": 150,
             "book": "DraftKings", "implied": 0.4, "ev": -0.25, "fair_odds": 233, "pick": False}]
    picks = [{**r, "game": game, "market": "anytime_goal", "side": "OVER", "line": 0.5} for r in rows[:2]]
    board["goal_scorers"] = {"by_game": {game: rows}, "picks": picks, "ours": []}
    L.attach(board, "nhl")
    rep = board["game_reports"][0]
    keys = [s["key"] for s in rep["sections"]]
    assert "scorers" in keys and keys.index("watch") < keys.index("scorers"), keys
    from engine import gamereport as _R
    assert _R.REPORT_ORDER.index("watch") < _R.REPORT_ORDER.index("scorers") < _R.REPORT_ORDER.index("parlays")
    text = R.to_text(rep)
    assert "WHO SCORES TONIGHT" in text and "The goal-scorer board" in text, text
    assert "Auston Matthews (" + g["home"] + ") to score: +175 at FanDuel, 41% by our numbers against 36% in the " \
           "price" in text, text
    # one verdict a player: the report fades Pastrnak, so the scorer board names him no pick
    assert "Who could have a hard day: David Pastrnak" in text and "David Pastrnak (" + g["away"] + ") to score" \
        not in text, text
    sec = next(s for s in rep["sections"] if s["key"] == "scorers")
    table = next(b for b in sec["blocks"] if b.get("type") == "table")
    assert table["head"] == ["Scorer", "Ours", "Fair", "Best price", "Our call"]
    assert table["rows"][0] == [f"Auston Matthews ({g['home']} C)", "41%", "+144", "+175 FanDuel", "Pick"], table
    assert [r[-1] for r in table["rows"][1:]] == ["—", "—"], table["rows"]
    # no price on file yet: our likeliest, with the price that would make each a pick
    board2 = copy.deepcopy(E._nhl_board())
    board2["goal_scorers"] = {"by_game": {}, "picks": [], "ours": [
        {"player": "David Pastrnak", "team": g["away"], "game": game, "prob": 0.41, "need_odds": 169}]}
    L.attach(board2, "nhl")
    text2 = R.to_text(board2["game_reports"][0])
    assert "No “to score” prices are on file for this game yet" in text2, text2
    assert "David Pastrnak (" + g["away"] + "): 41% by our numbers — a pick at +169 or longer" in text2, text2
    # nothing for this game: no section
    board3 = copy.deepcopy(E._nhl_board())
    L.attach(board3, "nhl")
    assert "scorers" not in [s["key"] for s in board3["game_reports"][0]["sections"]]


def test_the_hockey_report_says_how_often_each_scored_in_the_sims():
    # The game's own sims count every priced skater's goal (the builder's legs): the report carries each one's share
    # beside ours, a second opinion, never the number the picks are made from.
    import copy
    import importlib
    from engine import gamereport as R
    from engine import leaguereport as L
    from engine import simgame as S
    from engine import simgameboard as SB
    n = 10
    scored = lambda games: S.bits([1 if i in games else 0 for i in range(n)], 1)   # noqa: E731
    doc = {"trials": n, "p_home_win": 0.55, "legs": [
        ["Auston Matthews", "TOR", "anytime_goal", 0.5, scored({1, 3, 5, 7}), None],
        ["Mitch Marner", "TOR", "goals", 0.5, scored({2}), None],
        ["Mitch Marner", "TOR", "sog", 2.5, scored({0, 1, 2}), None],               # not a goal: left out
        ["David Pastrnak", "BOS", "anytime_goal", 1.5, scored({0}), None],          # 2+ goals: left out
        ["Brad Marchand", "BOS", "anytime_goal", 0.5, None, None]]}                 # never scored
    assert SB.scorer_shares(doc, n) == {"Auston Matthews": 0.4, "Mitch Marner": 0.1, "Brad Marchand": 0.0}
    assert SB.report_sim(doc, "nhl")["scorers"] == SB.scorer_shares(doc, n)
    assert SB.scorer_shares({"legs": "junk"}, n) == {} and SB.scorer_shares(doc, 0) == {}
    E = importlib.import_module("test_every_league_gets_a_game_report")
    board = copy.deepcopy(E._nhl_board())
    g = board["games"][0]
    game = f"{g['away']}@{g['home']}"
    rows = [{"player": "Auston Matthews", "team": g["home"], "position": "C", "prob": 0.41, "odds": 175,
             "book": "FanDuel", "implied": 0.3636, "fair_odds": 144, "pick": True},
            {"player": "Mitch Marner", "team": g["home"], "position": "R", "prob": 0.30, "odds": 150,
             "book": "DraftKings", "implied": 0.4, "fair_odds": 233, "pick": False}]
    board["goal_scorers"] = {"by_game": {game: rows}, "ours": [],
                             "picks": [{**rows[0], "game": game, "market": "anytime_goal", "side": "OVER"}]}
    g["sim"] = {"source": "simgame", "league": "nhl", "trials": 10000, "p_home_win": 0.55,
                "scorers": {"Auston Matthews": 0.385}}
    L.attach(board, "nhl")
    rep = board["game_reports"][0]
    text = R.to_text(rep)
    assert ("Auston Matthews (" + g["home"] + ") to score: +175 at FanDuel, 41% by our numbers against 36% in the "
            "price; he scored in 38% of our 10,000 simulated games") in text, text
    sec = next(s for s in rep["sections"] if s["key"] == "scorers")
    table = next(b for b in sec["blocks"] if b.get("type") == "table")
    assert table["head"] == ["Scorer", "Ours", "Sims", "Fair", "Best price", "Our call"], table
    assert table["rows"][0] == [f"Auston Matthews ({g['home']} C)", "41%", "38%", "+144", "+175 FanDuel", "Pick"]
    assert table["rows"][1][2] == "—", "a skater the sims did not count says so"
    assert "10,000 games our hockey simulator played" in table["note"]


def test_a_player_the_card_says_will_not_score_is_never_a_scorer_pick():
    # (a goals pick on the under on the card, as a fade in Players to watch: leaguereport._goal_unders)
    import copy
    import importlib
    from engine import leaguereport as L
    E = importlib.import_module("test_every_league_gets_a_game_report")
    board = copy.deepcopy(E._nhl_board())
    g = board["games"][0]
    game = f"{g['away']}@{g['home']}"
    row = {"player": "David Pastrnak", "team": g["away"], "prob": 0.41, "odds": 175, "book": "FanDuel",
           "implied": 0.3636, "fair_odds": 144, "pick": True}
    board["goal_scorers"] = {"by_game": {game: [row]}, "picks": [{**row, "game": game}], "ours": []}
    orig = L._goal_unders
    L._goal_unders = lambda c: {"David Pastrnak"}
    try:
        L.attach(board, "nhl")
    finally:
        L._goal_unders = orig
    sec = next(s for s in board["game_reports"][0]["sections"] if s["key"] == "scorers")
    assert not [b for b in sec["blocks"] if b.get("type") == "list"], "no pick line for him"
    table = next(b for b in sec["blocks"] if b.get("type") == "table")
    assert table["rows"][0][-1] == "—", table["rows"]


def test_a_scorer_another_post_says_will_not_score_is_held_off_the_board():
    """One verdict a player across the pages (Ethan, 7 December: "make sure it doesn't conflict other information"):
    a Most Likely, Edge, report or matchup post that he will not score (his goals, or his points, under) takes his
    goal-scorer pick off the Long Shots and out of its game's report rows; a post the same way leaves it."""
    horvat = {"player": "Bo Horvat", "team": "NYI", "market": "anytime_goal", "odds": 260, "prob": 0.33,
              "game": "NYI@COL"}
    barzal = dict(horvat, player="Mat Barzal", odds=300, prob=0.29)
    mackinnon = dict(horvat, player="Nathan MacKinnon", team="COL")
    out = {"goal_scorers": {"picks": [dict(horvat), dict(barzal), dict(mackinnon)],
                            "by_game": {"NYI@COL": [dict(r, pick=True) for r in (horvat, barzal, mackinnon)]}},
           "long_shots": [dict(horvat), dict(barzal), dict(mackinnon)],
           "most_likely": [{"player": "Bo Horvat", "team": "NYI", "market": "goals", "side": "under", "line": 0.5,
                            "odds": -200, "model_prob": 0.7}],
           "recommendations": [
               {"player": "Mat Barzal", "team": "NYI", "market": "points", "side": "over", "line": 0.5,
                "recommended": True},
               {"player": "Nathan MacKinnon", "team": "COL", "market": "points", "side": "under", "line": 0.5,
                "recommended": True}]}
    held = SC.hold(out)
    assert [p["player"] for p in held] == ["Bo Horvat", "Nathan MacKinnon"], held
    assert held[0]["held_by"] == ["Most Likely: Under 0.5 goals"], held[0]
    assert held[1]["held_by"] == ["Edge board: Under 0.5 points"], "a goal is a point: his points under holds him"
    assert [p["player"] for p in out["goal_scorers"]["picks"]] == ["Mat Barzal"]
    assert [p["player"] for p in out["long_shots"]] == ["Mat Barzal"]
    assert [(r["player"], r["pick"]) for r in out["goal_scorers"]["by_game"]["NYI@COL"]] == [
        ("Bo Horvat", False), ("Mat Barzal", True), ("Nathan MacKinnon", False)]
    assert SC.hold(out) == [], "run again: nothing more to hold"
    src = (ROOT / "nhl_build.py").read_text(encoding="utf-8")
    i, j = src.index("    _hold_scorers(out)\n    # The shared after-hooks"), src.index('("open-bet tracker"')
    k = src.index("    _hold_scorers(out)\n    _clock.mark(\"live lines + tracker")
    assert i < j < k < src.index("            journal(out, args.date)"), "before the reports and after, then the journal"


def test_the_whole_board_is_a_members():
    # Like first_td and first_basket: its picks were stripped by name, but `rows` and `ours` carried every skater's
    # chance by our numbers, its value and the price that would make him a pick onto the public hockey file.
    from engine import gate
    assert "goal_scorers" in gate.PAID_KEYS and "goal_scorers" in gate.paid_keys_for("nhl.json")
    b = SC.board(_board_recs(), GAMES, "2099-12-07")
    assert b["rows"] and b["picks"]
    out = gate.redact({"games": [{"away": "NYI", "home": "COL"}], "goal_scorers": b, "long_shots": b["picks"]},
                      "nhl.json")
    assert out["goal_scorers"] == {} and out["long_shots"] == [], out
    assert out["games"] == [{"away": "NYI", "home": "COL"}], "the free half stays"
    assert out["locked"]["goal_scorers"] and out["locked"]["long_shots"] == len(b["picks"]), out["locked"]
    assert "Star Center" not in str(out)


def test_the_hockey_sims_count_our_goal_scorers():
    # A game's 10,000 games say how often each of our scorer picks scored, beside our chance and the price's: the
    # picks ride with the board's Most Likely and Edge picks on that game, once each, each as his anytime goal.
    from engine import simrinkboard as RB
    b = SC.board(_board_recs(), GAMES, "2099-12-07")
    assert b["picks"]
    ml = {"player": "Other Skater", "team": "COL", "market": "sog", "side": "OVER", "line": 2.5, "hit_prob": 0.7}
    board = {"most_likely": [ml], "recommendations": [], "goal_scorers": b, "long_shots": b["picks"]}
    game = {"home": "COL", "away": "NYI"}
    props = RB.game_props(board, game)
    mine = [p for p in b["picks"] if p["team"] in ("COL", "NYI")]
    got = [p for p in props if p.get("kind") == RB.SCORER_KIND]
    assert props[0]["player"] == "Other Skater", "the board's own picks first"
    assert [p["player"] for p in got] == [p["player"] for p in mine] and got, (got, mine)
    for p, r in zip(got, mine):
        assert (p["market"], p["side"], p["line"]) == ("anytime_goal", "OVER", 0.5)
        assert p["hit_prob"] == r["prob"] and p["odds"] == r["odds"]
    # another game's scorers stay on their own game; a scorer already on the list is not counted twice
    assert all(p["team"] in ("COL", "NYI") for p in props)
    again = dict(board, most_likely=[ml, {**got[0], "kind": "likely"}])
    assert sum(1 for p in RB.game_props(again, game) if p["player"] == got[0]["player"]) == 1
    # no scorer board (an older file): the long shots stand in; neither: the board's own picks alone
    assert [p["player"] for p in RB.game_props({"long_shots": b["picks"]}, game)] == [p["player"] for p in mine]
    assert RB.game_props({"most_likely": [ml]}, game) == [{k: ml.get(k) for k in (
        "player", "team", "market", "side", "line", "hit_prob")} | {"odds": None, "kind": "likely"}]
    # the pages say so: "Goal scorer" beside the pick, its share read against the chance its price says
    rink = (ROOT / "web" / "js" / "simrink.js").read_text(encoding="utf-8")
    assert 'r.kind === "scorer" ? "Goal scorer" : "Most likely"' in rink
    assert 'const tone = paid ? (r.hit >= paid ? "up" : "down")' in rink
    sg = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    # (an NBA double-double Long Shot is named on the same row since 8 December 2026: simcourtboard.DOUBLES_KIND)
    assert 'kind === "scorer" ? "Goal scorer" : kind === "longshot" ? "Long shot" : "Most likely"' in sg


def test_the_page_opens_the_tab_for_the_nhl_and_reads_the_board():
    app = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    hv = app[app.index("const HIDDEN_VIEWS = {"):app.index("\n};", app.index("const HIDDEN_VIEWS = {"))]
    assert '  nhl: ["weather"],' in hv
    assert 'nhl: { weather: "played indoors" },' in app
    assert ': d.goal_scorers ? { key: "goal_scorers", b: d.goal_scorers, what: "goal scorers" } : null;' in app
    assert 'const anytime = fs.key === "goal_scorers";' in app
    assert '${goals ? "Who scores tonight, by our numbers" : firstTd ? "Who scores first, by our numbers"' in app
    assert ': r.market === "anytime_goal" ? "Expected goals"' in app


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
