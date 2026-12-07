"""The hockey report says its special teams (7 December 2026).

Ethan: "NFL is pretty dialed in ... but NHL and NBA and all those other sports could be doing better and have more
information." The hockey report's tale of the tape had goals, shots and expected goals, and nothing on the power
play, where a hockey game's points props live. Now, from the play-by-play we already store:

  * engine/nhl/xg.power_play counts each team's penalty kill: the power-play goals it allowed in its own newest
    games (``pk_goals``, an open net aside, as its own power play's goals are counted);
  * engine/nhl/scan.tape carries each side's power-play goals a game and its kill's goals allowed a game, ranked
    across the league (1st the most scored, the fewest allowed), and its power-play points leaders who dress;
  * the report's tale of the tape shows both rows, and the matchup says it when a power play near the top of the
    league meets a kill near the bottom (or the other way round), in goals a game with the ranks.

    python3 tests/test_the_hockey_report_says_its_special_teams.py
"""
import copy
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gamereport as R                                   # noqa: E402
from engine import leaguereport as L                                 # noqa: E402
from engine.nhl import scan as S                                     # noqa: E402
from engine.nhl import xg as X                                       # noqa: E402


class _Fixtures:
    """The every-league report test's boards, imported when a test needs them."""
    def __getattr__(self, attr):
        import importlib
        return getattr(importlib.import_module("test_every_league_gets_a_game_report"), attr)


E = _Fixtures()


def _row(gid, team, opp, shooter, goal=1, strength="PP", empty=0, kind="goal"):
    return {"game_id": gid, "team": team, "opponent": opp, "shooter": shooter, "kind": kind, "strength": strength,
            "empty_net": empty, "is_goal": goal, "assist1": "", "assist2": "", "xg": 0.1}


def test_each_teams_kill_counts_the_power_play_goals_it_allowed_in_its_own_newest_games():
    rows = []
    for gid in range(25, 0, -1):                       # newest first, as game_rows gives them
        rows.append(_row(gid, "AAA", "BBB", "Sniper"))                     # AAA scores on every power play
        if gid % 2 == 0:
            rows.append(_row(gid, "BBB", "AAA", "Shooter"))                # BBB on every other night
        rows.append(_row(gid, "AAA", "BBB", "Grinder", strength="EV"))     # even strength: no one's kill
    rows.insert(0, _row(26, "BBB", "AAA", "Shooter", empty=1))            # into an open net: not the kill's
    pp = X.power_play(rows)
    # each team's newest twenty games are 26 to 7: AAA scored on the power play in 25 to 7, against BBB's kill
    assert pp["BBB"]["pk_goals"] == 19, pp["BBB"]
    # and BBB on 24, 22, ... 8 against AAA's (the open net on 26 left out)
    assert pp["AAA"]["pk_goals"] == 9 and pp["BBB"]["pp_goals"] == 9, (pp["AAA"], pp["BBB"])
    assert pp["AAA"]["pp_goals"] == 19, "AAA's own power play in the same games"
    assert X.BOARD_VERSION == 4, "the kept summaries are rebuilt with the kill"


def _teams():
    base = {"gf": 3.0, "ga": 3.0, "sog_for": 30.0, "sog_against": 30.0}
    return {t: dict(base) for t in ("AAA", "BBB", "CCC")}


PP = {"AAA": {"games": 20, "pp_goals": 19, "pk_goals": 10,
              "players": {"Sniper": {"pp_points": 12}, "Quarterback": {"pp_points": 9}, "Point": {"pp_points": 9},
                          "Hurt": {"pp_points": 15}, "Net": {"pp_points": 1}}},
      "BBB": {"games": 20, "pp_goals": 8, "pk_goals": 18, "players": {}},
      "CCC": {"games": 10, "pp_goals": 6, "pk_goals": 6, "players": {}}}


def test_the_tape_carries_each_sides_special_teams_ranked_and_its_leaders_who_dress():
    t = S.tape("BBB", "AAA", _teams(), {}, pp=PP, dressed={"Sniper", "Quarterback", "Point", "Net"})
    a, b = t["sides"]["AAA"], t["sides"]["BBB"]
    assert (a["ppg"], a["pkga"], a["pp_games"]) == (0.95, 0.5, 20), a
    assert (b["ppg"], b["pkga"]) == (0.4, 0.9), b
    # 1st the most power-play goals scored, the fewest allowed
    assert (a["ranks"]["ppg"], a["ranks"]["pkga"]) == (1, 1) and (b["ranks"]["ppg"], b["ranks"]["pkga"]) == (3, 3)
    assert t["pp_teams"] == 3
    # two points at least, three at most, nobody who is not dressed tonight (Hurt), ties by name
    assert a["pp_leaders"] == [["Sniper", 12], ["Point", 9], ["Quarterback", 9]], a["pp_leaders"]
    assert b["pp_leaders"] == []
    # without the play-by-play the tape is as it was
    bare = S.tape("BBB", "AAA", _teams(), {})
    assert "ppg" not in bare["sides"]["AAA"] and "ppg" not in bare["sides"]["AAA"]["ranks"]
    assert "pp_teams" not in bare
    src = (ROOT / "engine" / "nhl" / "scan.py").read_text(encoding="utf-8")
    assert "tape(home, away, teams, ctx, pp=pp, dressed=dressed)" in src
    assert 'pp=(xs or {}).get("pp")' in (ROOT / "nhl_build.py").read_text(encoding="utf-8"), "the build hands it"


def _board(bos: dict, tor: dict, teams: int = 32):
    board = copy.deepcopy(E._nhl_board())
    tape = board["games"][0]["nhl_tape"]
    for side, st in (("BOS", bos), ("TOR", tor)):
        s = tape["sides"][side]
        s.update({k: v for k, v in st.items() if k != "ranks"})
        s["ranks"].update(st.get("ranks") or {})
    tape["pp_teams"] = teams
    L.attach(board, "nhl")
    return R.to_text(board["game_reports"][0])


BOS = {"ppg": 0.4, "pkga": 0.9, "pp_games": 20, "pp_leaders": [["David Pastrnak", 5]],
       "ranks": {"ppg": 27, "pkga": 29}}
TOR = {"ppg": 0.95, "pkga": 0.55, "pp_games": 20,
       "pp_leaders": [["Auston Matthews", 9], ["William Nylander", 7], ["Mitch Marner", 6]],
       "ranks": {"ppg": 2, "pkga": 6}}


def test_the_report_shows_both_rows_and_says_the_mismatch_both_ways():
    text = _board(BOS, TOR)
    assert "Power-play goals a game" in text and "Power-play goals allowed a game" in text, text
    assert "0.95 (2nd)" in text and "0.90 (29th)" in text, text
    assert "The power play and the penalty kill are each team's last 20 games, from the play-by-play." in text
    # said as the shots are ("TOR takes the second-most shots (33.2 a game), and BOS allows the sixth-most ...")
    assert ("TOR's power play has scored the second-most goals in the league over its last 20 games (0.95 a game), "
            "and BOS's penalty kill has allowed the fourth-most (0.9 a game) — TOR's power-play points in those "
            "games: Auston Matthews 9, William Nylander 7 and Mitch Marner 6.") in text, text
    assert ("BOS's power play has scored the sixth-fewest goals in the league over its last 20 games (0.4 a game), "
            "and TOR's penalty kill has allowed the sixth-fewest (0.55 a game).") in text, text


def test_nothing_is_said_between_the_ends_and_nothing_at_all_without_the_play_by_play():
    middle = {"ranks": {"ppg": 12, "pkga": 15}}
    text = _board({**BOS, **middle}, {**TOR, **middle})
    assert "Power-play goals a game" in text, "the rows stay"
    assert "power play has scored" not in text, text
    bare = copy.deepcopy(E._nhl_board())
    L.attach(bare, "nhl")
    text = R.to_text(bare["game_reports"][0])
    assert "Power-play goals" not in text and "play-by-play" not in text, text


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
