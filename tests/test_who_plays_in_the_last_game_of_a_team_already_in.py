"""How likely an NFL club already in the playoffs is to rest its first men, and who plays then (engine/lastgame).

The owner (29 December 2026): "the best decisions for picks and the best data and predictions we could have". What these
hold: the chance rises with a settled seed and a line shorter than the club's own, and falls while the week off is open;
the lines alone give back the clubs' strengths; the reader names the first men and the ones behind, never a man ruled
out; the report says it in plain words; the Fantasy page counts a man for the part of a game he can be expected to
play, and nobody else for less; the public copy of the board keeps the chance to itself; no other week says anything.

    python3 tests/test_who_plays_in_the_last_game_of_a_team_already_in.py
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import fantasyweek as FW                              # noqa: E402
from engine import gate                                           # noqa: E402
from engine import lastgame as LG                                 # noqa: E402

POWER = {"BUF": 7.0, "NYJ": -6.0, "MIA": 1.0, "NE": -2.0}
MEN = (("Ace Thrower", "QB", "pass_att", 34), ("Old Backup", "QB", "pass_att", 6), ("Lead Back", "RB", "carries", 18),
       ("Next Back", "RB", "carries", 7), ("Deep Back", "RB", "carries", 2), ("Top Catcher", "WR", "targets", 9),
       ("Two Catcher", "WR", "targets", 6), ("Slot Man", "WR", "targets", 5), ("Four Man", "WR", "targets", 3),
       ("Five Man", "WR", "targets", 1), ("Big End", "TE", "targets", 6), ("Gone Star", "WR", "targets", 12))


def _conn():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE games (sport TEXT, season INT, period TEXT, home TEXT, away TEXT, home_score REAL, "
                 "away_score REAL, spread REAL)")
    conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INT, period TEXT, player TEXT, team TEXT, "
                 "position TEXT, market TEXT, value REAL)")
    clubs = sorted(POWER)
    for wk in range(1, 18):
        for i, home in enumerate(clubs):
            away = clubs[(i + 1 + wk % 3) % 4]
            conn.execute("INSERT INTO games VALUES ('nfl',2026,?,?,?,20,17,?)",
                         (f"{wk:03d}", home, away, -(POWER[home] - POWER[away] + 1.5)))
        for name, pos, market, n in MEN:
            conn.execute("INSERT INTO player_game_logs VALUES ('nfl',2026,?,?,'BUF',?,?,?)",
                         (f"{wk:03d}", name, pos, market, n))
    conn.execute("INSERT INTO games VALUES ('nfl',2026,'018','BUF','NYJ',NULL,NULL,0.0)")
    return conn


def _picture(announced=(), week=18):
    keys = {"ace thrower": "QB", "lead back": "RB", "top catcher": "WR", "big end": "TE"}
    return {"season": 2026, "week": week, "announced": list(announced),
            "final_week": {"BUF": {"why": "division", "men": keys, "settled": True}}}


def _read(spread=-14.5, race=None, **kw):
    return LG.read(_conn(), _picture(**kw), [{"home": "BUF", "away": "NYJ", "spread": spread, "posted": True}],
                   {"BUF": race or {}}, None, ["Gone Star"])


def test_the_chance_moves_the_way_eleven_seasons_say():
    assert LG.chance(True, False, 8.0) > 0.75 > LG.chance(True, False, 0.0) > LG.chance(False, True, 0.0)
    assert LG.chance(False, True, 0.0) < 0.10 and LG.chance(True, False) > 0.6 > 0.1 > LG.chance(False, True)
    assert LG.chance(False, True, 40.0) == LG.chance(False, True, 14.0), "a freak line is read no further than the study"
    assert LG.chance(False, True, -3.0, announced=True) == LG.ANNOUNCED


def test_the_depth_charts_second_passer_keeps_his_printed_name():
    """The walk through week 18 (29 December 2026): every report said the ball would go to "kyle allen"."""
    chart = [{"week": "18", "club_code": "BUF", "full_name": n, "depth_position": "QB", "depth_team": r}
             for n, r in (("Ace Thrower", "1"), ("Kid McBackup Jr.", "2"), ("Old Backup", "3"))]
    got = LG.read(_conn(), _picture(), [], {"BUF": {"seed": 1}}, chart)["BUF"]
    assert got["next"][0]["player"] == "Kid McBackup Jr." and "Kid McBackup Jr." in " ".join(LG.say(got, "The Bills"))


def test_the_lines_give_back_each_clubs_strength():
    power, home = LG.ratings(LG._lines(_conn(), 2026), 18)
    assert len(power) == 4 and abs((power["BUF"] - power["NYJ"]) - 13.0) < 1.5 and abs(home - 1.5) < 0.5, (power, home)
    # due about 14.5 at home; a line of 5 is 9 or so short, and from the other side the same with the sign turned
    short = LG.shortfall((power, home), "BUF", "BUF", "NYJ", -5.0)
    assert 7.5 < short < 10.5 and abs(short + LG.shortfall((power, home), "NYJ", "BUF", "NYJ", -5.0)) < 1e-9
    assert LG.ratings(LG._lines(_conn(), 2026), 2) == ({}, 0.0), "two weeks of lines rate nobody"


def test_the_first_men_and_the_ones_behind_are_named_and_no_one_ruled_out():
    row = _read(-5.0, {"seed": 1})["BUF"]
    assert [m["player"] for m in row["men"]] == ["Ace Thrower", "Lead Back", "Top Catcher", "Big End"]
    assert [(m["player"], m["role"]) for m in row["next"]] == [
        ("Old Backup", "QB2"), ("Next Back", "RB2"), ("Deep Back", "RB3"), ("Four Man", "WR4"), ("Five Man", "WR5")]
    assert row["seed"] == 1 and not row["open"] and row["chance"] > 0.75 and row["gap"] > 7
    level = _read(-14.5, {"in": True})["BUF"]
    assert level["open"] and level["chance"] < 0.12, level
    assert LG.read(_conn(), dict(_picture(), final_week={}), [], {}) == {}, "every other week"


def test_the_report_says_it_in_plain_words():
    words = " ".join(LG.say(_read(-5.0, {"seed": 1})["BUF"], "The Bills"))
    assert "The Bills have won their division" in words and "We expect them to rest" in words
    assert "number 1 seed" in words and "Old Backup" in words and "threw 20 passes" in words
    assert "Big End would leave early or not play" in words and " out " not in words, "the report prints that word in red"
    assert "\u2014" not in words and "{" not in words and "None" not in words
    play = LG.say(_read(-14.5, {"in": True})["BUF"], "The Bills")
    assert len(play) == 1 and "We expect their first-choice players to play" in play[0], play
    said = LG.say(_read(-14.5, {"in": True}, announced=["BUF"])["BUF"], "The Bills")
    assert "They have said they will rest" in said[0] and "%" not in said[0], said


def test_each_reason_stands_on_its_own_side():
    """The check of 29 December 2026: "We expect them to rest ..., because they can still win the week off" and "We expect
    them to play ..., because the betting line rates them 4 points below" each gave the other side's reason."""
    def head(chance, **kw):
        return LG.say({"why": "berth", "men": [{"player": "A"}], "next": [], "seed": None, "open": False, "known": True,
                       "gap": None, "chance": chance, **kw}, "The Bills")[0]
    assert "11%, because their place in the order can still move" in head(0.11)
    low = head(0.18, open=True, gap=4.0)
    assert "18%, because they can still win the week off in the first round, though the betting line rates them 4 points below" in low
    high = head(0.64, gap=9.0)
    assert "64%, because the betting line rates them 9 points below" in high and "though their place in the order can" in high
    assert "because their place is settled as the number 3 seed" in head(0.57, seed=3, gap=4.0)
    tight = head(0.08, seed=3, gap=-6.0)
    assert "because the betting line rates them 6 points above" in tight and "though their place is settled" in tight
    assert head(0.26, known=False).endswith("26%")


def test_nothing_proved_is_nothing_claimed():
    row = _read(-14.5, None)["BUF"]
    words = LG.say(row, "The Bills")[0]
    assert not row["open"] and "win the week off" not in words and "place in the order" not in words, words


def test_the_report_of_its_game_carries_it():
    sys.path.insert(0, str(ROOT / "tests"))
    import test_the_game_report_reads_like_the_research as T
    board = T._board()
    assert "do the starters play" not in T._text(T._report(board))
    board["last_game"] = {"DET": dict(_read(-5.0, {"seed": 1})["BUF"])}
    text = T._text(T._report(board))
    assert "Lions: do the starters play?" in text and "The Lions have won their division" in text


def test_the_report_opens_on_no_man_who_may_be_rested():
    """Week 18 walked (29 December 2026): "who could have a big day: Christian McCaffrey" stood in the short version of
    a report that said further down his team had announced its starters would sit."""
    sys.path.insert(0, str(ROOT / "tests"))
    import test_the_game_report_reads_like_the_research as T
    board = T._board()
    big = "big day: Jahmyr Gibbs, the Lions"
    assert big in T._text(T._report(board))
    row = {"chance": 0.8, "announced": False, "said": None, "why": "division", "seed": 1, "open": False, "gap": None,
           "men": [{"player": "Jahmyr Gibbs", "pos": "RB"}, {"player": "Jared Goff", "pos": "QB"}], "next": []}
    board["last_game"] = {"DET": row}
    rep = T._report(board)
    text = T._text(rep)
    short = T._text(next(s for s in rep["sections"] if s["key"] == "short"))
    assert big not in text and "still runs through" not in short, short[:900]
    assert "may rest Jahmyr Gibbs and Jared Goff: we put the chance at 80%" in short
    assert text.count("Jahmyr Gibbs may be rested") == 2, "on his matchup and on his card"
    assert "May be rested" in text
    # A club that plays on changes nothing, and neither does another man of the same club.
    board["last_game"] = {"DET": dict(row, chance=0.1)}
    assert big in T._text(T._report(board))
    board["last_game"] = {"DET": dict(row, men=[{"player": "Jared Goff", "pos": "QB"}])}
    assert big in T._text(T._report(board))


def test_the_report_says_who_is_in_once():
    sys.path.insert(0, str(ROOT / "tests"))
    import test_the_game_report_reads_like_the_research as T
    board = T._board()
    board["playoff_picture"] = {"teams": {"DET": {"status": "clinched the division", "wins": 12, "losses": 4},
                                          "GB": {"status": "eliminated", "wins": 5, "losses": 11}}}
    text = T._text(T._report(board))
    assert text.count("clinched") == 1 and "The Lions have clinched the division" in text, text.count("clinched")
    assert "The Packers are out of the playoff race" in text and "eliminated" not in text
    board["last_game"] = {"DET": dict(_read(-5.0, {"seed": 1})["BUF"])}
    assert "clinched" not in T._text(T._report(board)), "the last game's own list says it"


def test_fantasy_counts_a_first_man_by_the_chance_he_is_not_rested():
    rows = [{"player": n, "team": "BUF", "position": p, "market": m, "projection": v} for n, p, m, v in (
        ("Ace Thrower", "QB", "pass_yds", 250), ("Four Man", "WR", "rec_yds", 40))]
    last = _read(-5.0, {"seed": 1})
    was = {r["player"]: r for r in FW.project_players(rows)}
    now = {r["player"]: r for r in FW.project_players(rows, last_game=last)}
    assert was["Ace Thrower"]["expected"] == 10.0 and now["Ace Thrower"]["ppr"] == 10.0
    assert now["Ace Thrower"]["expected"] < 4.0 and now["Ace Thrower"]["status"] == "Likely to be rested", now["Ace Thrower"]
    assert now["Four Man"]["expected"] == was["Four Man"]["expected"]
    calm = {r["player"]: r for r in FW.project_players(rows, last_game=_read(-14.5, {"in": True}))}
    assert calm["Ace Thrower"]["expected"] == 10.0 and not calm["Ace Thrower"]["status"], "a club that plays on"


def test_the_weeks_file_is_built_with_it():
    board = {"date": "2027-W18", "games": [{"home": "BUF", "away": "NYJ"}], "recommendations": [
        {"player": "Ace Thrower", "team": "BUF", "opponent": "NYJ", "position": "QB", "market": "pass_yds",
         "projection": 250}]}
    ace = lambda b: next(p for p in FW.from_board(b)["players"] if p["player"] == "Ace Thrower")        # noqa: E731
    assert not ace(board)["status"]
    got = ace(dict(board, last_game=_read(-5.0, {"seed": 1})))
    assert got["status"] == "Likely to be rested" and got["expected"] < ace(board)["expected"], got


def test_a_receiver_who_is_rested_still_plays_a_part():
    """In the 33 games a first receiver kept about a third of his ball and a quarterback about an eighth."""
    last = {"BUF": {"chance": 1.0, "men": [{"player": "Ace Thrower", "pos": "QB"}, {"player": "Top Catcher", "pos": "WR"}]}}
    qb, wr = LG.share(last, "BUF", "Ace Thrower"), LG.share(last, "buf", "Top Catcher")
    assert 0.05 < qb < 0.2 and 0.2 < wr < 0.45, (qb, wr)
    assert LG.share(last, "BUF", "Four Man") == 1.0 == LG.share(last, "NYJ", "Ace Thrower") == LG.share(None, "", "")


def test_a_coach_who_says_they_play_is_believed_and_a_line_no_book_posted_is_not():
    import time
    said = [{"title": "Bills' starters will play in Week 18, coach says", "epoch": time.time() - 60, "source": "ESPN"}]
    args = (_conn(), _picture(), [{"home": "BUF", "away": "NYJ", "spread": -5.0, "posted": True}], {"BUF": {"seed": 1}})
    assert LG.read(*args)["BUF"]["chance"] > 0.75 > LG.PLAYS >= LG.read(*args, news=said)["BUF"]["chance"]
    assert "will play" in LG.say(LG.read(*args, news=said)["BUF"], "The Bills")[0]
    made_up = LG.read(_conn(), _picture(), [{"home": "BUF", "away": "NYJ", "spread": -5.0, "posted": False}], {"BUF": {"seed": 1}})
    assert made_up["BUF"]["gap"] is None, "a number of our own is no word from the books"


def test_the_public_copy_keeps_the_chance_to_itself():
    pub = gate.redact({"games": [], "recommendations": [], "last_game": _read(-5.0, {"seed": 1})}, "recommendations.json")
    assert not pub.get("last_game"), pub.get("last_game")


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for f in fns:
        f()
    print(f"{len(fns)} tests passed.")
