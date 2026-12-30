"""Fantasy in week 18, when a team already in the playoffs may rest its stars (30 December 2026).

Measured on every club already in before its last game, 2015 to 2025, by the chance engine/lastgame gives it: the first man
of a position scored next to nothing when he was rested, where the page counted on 8% to 31% of his usual points; the back,
receiver and tight end behind him kept about a third of theirs, and the page took nothing off them. What this holds:

  - a first man counts for the chance he is NOT rested, the second man for that and a third of the rest, nobody else moves;
  - the second man is the one who has played all year, not whoever had one big game;
  - the backup quarterback counts for the whole chance his starter is rested;
  - on the Monday that ends week 17 nobody "may be rested": most clubs have one game left, and that board is not it; a
    week 17 score still missing takes no warning off week 18's;
  - the page says it first, a team a row, with the chance, the names and who would play quarterback, and which teams are in
    and expected to play their starters; a man who may be rested is not in the list of the hurt; a game that has started
    drops off; week 17 says nothing.

    python3 tests/test_fantasy_in_the_last_week_of_the_season.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from engine import fantasyqb as FQ, fantasyweek as FW, lastgame as LG      # noqa: E402

ROWS = (("Ace Thrower", "QB", "pass_yds", 250), ("Lead Back", "RB", "rush_yds", 100), ("Next Back", "RB", "rush_yds", 50),
        ("Deep Back", "RB", "rush_yds", 20), ("Top Catcher", "WR", "rec_yds", 90), ("Two Catcher", "WR", "rec_yds", 60),
        ("Slot Man", "WR", "rec_yds", 50), ("Big End", "TE", "rec_yds", 40), ("Their Back", "RB", "rush_yds", 80))


def _last(spread=-5.0, race=None, **kw):
    import test_who_plays_in_the_last_game_of_a_team_already_in as W
    return W._read(spread, race or {"seed": 1}, **kw)


def _board(last=None):
    return {"date": "2026-W18", "games": [{"home": "BUF", "away": "NYJ", "date": "2027-01-10", "kickoff": "13:00"}],
            "last_game": last, "recommendations": [
                {"player": n, "team": "NYJ" if n.startswith("Their") else "BUF", "opponent": "BUF" if n.startswith("Their") else "NYJ",
                 "position": p, "market": m, "projection": v} for n, p, m, v in ROWS]}


def _week(last=None):
    return FW.from_board(_board(last), season=2026, week=18)


def test_a_rested_starter_counts_for_nothing_and_the_man_behind_him_for_a_third():
    last = _last()
    c = last["BUF"]["chance"]
    assert c > 0.75, c
    was = {p["player"]: p for p in _week()["players"]}
    now = {p["player"]: p for p in _week(last)["players"]}
    for n in ("Ace Thrower", "Lead Back", "Top Catcher", "Big End"):
        assert abs(now[n]["expected"] - was[n]["ppr"] * (1 - c)) < 0.02 and now[n]["ppr"] == was[n]["ppr"], (n, now[n])
        assert now[n]["status"] == "Likely to be rested" and now[n]["rest"] is True, now[n]
    for n in ("Next Back", "Two Catcher"):
        assert abs(now[n]["expected"] - was[n]["ppr"] * (1 - c * 0.64)) < 0.02 and now[n]["rest"], (n, now[n])
    for n in ("Deep Back", "Slot Man", "Their Back"):
        assert now[n]["expected"] == was[n]["expected"] and not now[n]["status"] and "rest" not in now[n], (n, now[n])
    fair = {p["player"]: p for p in _week({"BUF": dict(last["BUF"], chance=0.40)})["players"]}
    assert fair["Ace Thrower"]["status"] == "May be rested" and abs(fair["Ace Thrower"]["play"] - 0.60) < 1e-9
    calm = _week({"BUF": dict(last["BUF"], chance=0.08)})
    assert not any(p.get("rest") or p["status"] for p in calm["players"]), "a team that plays on is no news about its men"


def test_the_second_man_has_played_all_year():
    import test_who_plays_in_the_last_game_of_a_team_already_in as W
    conn = W._conn()
    conn.execute("INSERT INTO player_game_logs VALUES ('nfl',2026,'017','One Big Game','BUF','RB','carries',15)")
    got = LG.read(conn, W._picture(), [], {"BUF": {"seed": 1}}, None, ["Gone Star"])["BUF"]
    assert [(m["player"], m["pos"]) for m in got["second"]] == [("Next Back", "RB"), ("Two Catcher", "WR")], got["second"]


def test_the_backup_takes_the_whole_chance():
    last = _last()
    doc = _week(last)
    FQ.add(doc, {"BUF": ["Ace Thrower", "Old Backup"]}, {}, lambda n: (0, {}))
    him = next(p for p in doc["players"] if p["player"] == "Old Backup")
    assert abs(him["play"] - last["BUF"]["chance"]) < 1e-9 and him["status"] == "Backup to Ace Thrower", him
    assert 9.0 < him["expected"] < 12.5, "a fill-in's usual 13 points, by the chance he is needed"


def test_nobody_may_be_rested_on_the_monday_that_ends_week_17():
    assert _last()["BUF"]["men"] and _last(week=17) == {}, "last Sunday's board is not the last game"
    import test_who_plays_in_the_last_game_of_a_team_already_in as W
    assert W._picture(week=17)["final_week"], "the club has one game left on that Monday too"


def test_a_week_17_score_still_missing_takes_no_warning_off_week_18():
    """The standings turn to week 18 with week 17's last score, the board by the calendar (launch._current_nfl_week): a game
    put off, or a score not read yet on the Tuesday, left week 18's report, pick cards and Fantasy without a word."""
    import test_who_plays_in_the_last_game_of_a_team_already_in as W
    games = [{"home": "BUF", "away": "NYJ", "spread": -5.0, "posted": True}]

    def read(week, board):
        return LG.read(W._conn(), W._picture(week=week), games, {"BUF": {"seed": 1}}, None, ["Gone Star"], board=board)
    assert read(17, 18) == _last() and _last()["BUF"]["men"], read(17, 18)
    assert read(18, 17) == {} == read(17, 17), "week 17's board, whatever the standings say"
    build = (ROOT / "nfl_build.py").read_text(encoding="utf-8")
    call = build[build.index('result["last_game"] = _lg.read('):]
    assert "board=args.week)" in call[:call.index("finally:")], "the build names the board's week"


def _page(doc, now="2027-01-09T17:00:00Z"):
    import test_fantasy_opens_on_the_week as P
    html = P._node("QBWeek.room(_ffWeek)", doc, now)
    return html, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_page_says_who_may_be_rested_before_anything_else():
    last = _last()
    doc = _week({"BUF": last["BUF"], "NYJ": dict(last["BUF"], chance=0.05, men=[], second=[])})
    FQ.add(doc, {"BUF": ["Ace Thrower", "Old Backup"]}, {}, lambda n: (0, {}))
    assert [(r["team"], bool(r["men"])) for r in doc["rest"]] == [("BUF", True), ("NYJ", False)], doc["rest"]
    assert doc["rest"][0]["men"][:3] == ["Ace Thrower", "Lead Back", "Top Catcher"], "the best first, not the least marked down"
    html, text = _page(doc)
    pct = f"{round(100 * last['BUF']['chance'])}%"
    head = text.index("These stars may not play this week")
    assert head < text.index("Week 18 in fantasy points") and head < html.index("ffc") * 10, "first in the room"
    box = text[head:text.index("Already in too")]
    for bit in ("Ace Thrower", "Lead Back", "Top Catcher", "Old Backup would play quarterback", pct, "to rest them"):
        assert bit in box, (bit, box)
    assert "we expect their starters to play: " in text and "Check before kickoff" not in text, "nobody here is hurt"
    assert "Likely to be rested" in text and "\u2014" not in box
    begun, words = _page(doc, "2027-01-10T19:00:00Z")
    assert "These stars may not play" not in words, "its game has started"
    assert "These stars" not in _page(_week())[1], "a week in which nobody may be rested says nothing"


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]

if __name__ == "__main__":
    for t in TESTS:
        t()
    print(f"{len(TESTS)} tests passed.")
