"""Fantasy from the end of week 18 to September: the playoffs by their rounds, and a season that is over (30 December 2026).

Read on a made-up January to March with the clock moved: "Week 19" on the page's first line with twenty teams "On a bye",
eighteen of them out of the playoffs; "7 Week 19 games" in the lists' line, when the round has six; and from 15 February to
September "Next week's projections build with the next NFL board", "No schedule on this machine yet" and "lines are
ingested". What this holds:

  - in the Wild Card round the two top seeds are on a bye, and a team that is out is out, not on one; without the playoff
    page neither is said; from the next round nobody is on a bye; the regular season is as it was;
  - a man whose team is out counts for nothing in a lineup and says why;
  - the page goes by the round's name and says whom these numbers are for;
  - while the NFL still plays it is the fantasy season that is over, not "the season"; "The season is over" comes after the
    Super Bowl and not one round sooner, and the empty rooms say when they fill.

    python3 tests/test_fantasy_in_the_playoffs_and_after.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from engine import fantasyweek as FW                                      # noqa: E402
from engine.divisions import NFL                                          # noqa: E402

FANTASY = (ROOT / "web" / "js" / "fantasy.js").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
PLAY = {"KC", "CIN", "PIT", "JAX", "NE", "DEN", "MIN", "CAR", "SEA", "CHI", "DET", "NYG"}
RACE = {t: ({"in": True, "top": True, "seed": 1} if t in ("BUF", "SF") else {"in": True, "no_top": True, "seed": 4} if t in PLAY
            else {"out": True, "no_top": True}) for t in NFL}


def _doc(week, play, race=RACE):
    games = [{"home": h, "away": a, "date": "2027-01-17", "kickoff": "13:00"} for h, a in zip(sorted(play)[::2], sorted(play)[1::2])]
    row = {"player": "Star Back", "team": "KC", "opponent": "CIN", "position": "RB", "market": "rush_yds", "projection": 90}
    kept, FW._raced = FW._raced, lambda season: race
    try:
        return FW.from_board({"games": games, "recommendations": [row]}, season=2026, week=week)
    finally:
        FW._raced = kept


def test_only_the_top_seeds_are_on_a_bye_in_the_playoffs():
    d = _doc(19, PLAY)
    assert d["byes"] == ["BUF", "SF"] and len(d["over"]) == 18 and "DAL" in d["over"] and not set(d["over"]) & (PLAY | {"BUF", "SF"})
    blind = _doc(19, PLAY, race={})
    assert blind["byes"] == [] and blind["over"] == [], "not known is not said"
    after = _doc(20, {"BUF", "KC", "DEN", "PIT", "SF", "CAR", "CHI", "DET"})
    assert after["byes"] == [] and len(after["over"]) == 24
    usual = _doc(9, PLAY)
    assert len(usual["byes"]) == 20 and usual["over"] == []


def test_a_man_whose_team_is_out_counts_for_nothing_and_says_so():
    means = {n: {"fp_ppr": 15.0, "rush_yds": 80.0, "position": "RB", "team": t} for n, t in
             (("Out Back", "DAL"), ("Bye Back", "BUF"), ("Star Back", "KC"))}
    got = FW.with_week(means, _doc(19, PLAY), teams={"Out Back": "DAL", "Bye Back": "BUF", "Star Back": "KC"})
    assert got["Out Back"]["fp_ppr"] == 0 and got["Out Back"]["_week"]["status"] == "season over", got["Out Back"]
    assert got["Bye Back"]["fp_ppr"] == 0 and got["Bye Back"]["_week"].get("bye") is True
    assert got["Star Back"]["fp_ppr"] > 0


def _room(week, day, **more):
    import test_fantasy_opens_on_the_week as W
    doc = {**W._week(), "week": week, "over": ["CCC"], **more}
    for t in doc["teams"].values():
        t["date"] = day
    js = "[QBWeek.room(_ffWeek), QBWeek.weekWord(18), QBWeek.weekWord(21), QBWeek.dossier(QBWeek.rowFor('Nobody', 'CCC') || {})]"
    room, w18, w21, note = W._node(js, doc)
    return " ".join(re.sub(r"<[^>]+>", " ", room).split()), w18, w21, " ".join(re.sub(r"<[^>]+>", " ", note).split())


def test_the_page_goes_by_the_round_and_says_whom_it_is_for():
    room, w18, w21, note = _room(19, "2026-12-27")
    assert "Wild Card round in fantasy points" in room and "Week 19" not in room, room[:300]
    assert "Most fantasy leagues have finished" in room and "only players whose team is still playing" in room
    assert (w18, w21) == ("Week 18", "Conference championship")
    assert note == "The season is over for CCC."
    usual = _room(16, "2026-12-27")[0]
    assert "Week 16 in fantasy points" in usual and "leagues have finished" not in usual


def test_the_next_round_follows_a_round_and_the_next_week_a_week():
    between = _room(19, "2026-12-20")[0]
    assert "The Wild Card round is over" in between and "The next round’s projections" in between and "season is over" not in between
    assert "Week 17’s games are over" in _room(17, "2026-12-20")[0]


def test_the_season_is_over_after_the_super_bowl_and_no_sooner():
    done = _room(22, "2026-12-20")[0]
    assert "The season is over" in done and "September" in done and "Next week" not in done and "next NFL board" not in done
    assert "The season is over" not in _room(22, "2026-12-27")[0], "the Super Bowl is still to come"


def _fns(names, js):
    body = "".join(FANTASY[FANTASY.index(f"function {n}("):][:FANTASY[FANTASY.index(f"function {n}("):].index("\n}\n") + 3] for n in names)
    r = subprocess.run(["node", "-e", "const escapeHtml = (s) => String(s), nflName = (s) => s;\n" + body + js], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-900:]
    return json.loads(r.stdout)


def test_the_lists_say_the_playoffs_and_not_a_week_19():
    got = _fns(["ffThroughHTML"], """console.log(JSON.stringify([[18, 7], [18, 0], [17, 3]].map(([w, a]) =>
        ffThroughHTML({ usage_through_week: w, usage_games_ahead: a }).replace(/\\s+/g, " "))));""")
    assert "Games through Week 18 and the playoffs." in got[0] and "Week 19" not in got[0] and "plays again" not in got[0], got[0]
    assert "Games through Week 18." in got[1] and "3 Week 18 games" in got[2]


def test_while_the_nfl_still_plays_it_is_the_fantasy_season_that_is_over():
    got = _fns(["ffPhase", "ffPhaseHTML", "ffRanksForHTML"], """console.log(JSON.stringify([...["trade", "waivers", "usage"].map((r) =>
        ffPhaseHTML({ usage_through_week: 18 }, r)), ffRanksForHTML({ usage_through_week: 18 })]));""")
    for line in got:
        assert "The fantasy season is over" in line and "The season is over" not in line, line


def test_a_game_script_goes_by_its_round_too():
    assert "ffWeekWord(parseInt(s.week, 10) || s.week)" in FANTASY


def test_the_empty_rooms_say_when_they_fill():
    for text, page in (("No schedule on this machine", APP), ("schedule cache exists", APP), ("lines are ingested", FANTASY)):
        assert text not in page, text
    assert "next season’s schedule in May" in APP and "This fills when the next ones are posted" in FANTASY
    strip = _fns(["ffPhase", "ffStripHTML"], """const _ffWeek = null, ffWeekWord = String;
        console.log(JSON.stringify([18, 9].map((w) => ffStripHTML({ season: 2026, usage_through_week: w }).replace(/<[^>]+>/g, "").trim())));""")
    # Between two playoff rounds the NFL's season is not finished; the fantasy one is.
    assert strip == ["2026 fantasy season, finished", "2026 season"], strip


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("ok", name); n += 1
    print(f"{n} tests passed.")
