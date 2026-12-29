"""Ask Qellys reads the game reports, how they did, and the playoff races (POLISH7, 2026-11-17).

Ethan, 2026-11-17: "make sure the ask qellys feature is working correctly and
has access to everything on the site and the game reports and all the data".
What Ask could not reach before this: a game's report unless the question named
a game on the board it was asked from (and then without the call on who wins,
the angles, the red zone or how the game should go); a finished game's report,
its fact check and how each of its picks and parlays did; the reports' own
record; the report picks' and the game parlays' records; and the playoff races.

Guarded here: the call, the angles, the red zone and the script ride with any
named game's report; game_report finds a team's game tonight (its picks and
parlays with it) or else its newest finished one (the final, the fact check,
what it said, each pick and leg won or lost); report_record totals the finished
games; our_record carries the Report book and the game parlays; playoff_race
reads a race as its page draws it, and a playoff under way with its results, who
is out and what is next; and every new lookup is dispatched and given its chip.

    python3 tests/test_ask_reads_the_reports_and_the_races.py
"""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_ASK_CACHE", str(Path(tempfile.mkdtemp()) / "ask_cache.json"))
os.environ.setdefault("QB_ASK_USAGE", str(Path(tempfile.mkdtemp()) / "ask_usage.json"))

from engine import askbot as AB  # noqa: E402
from engine import reportarchive as RA  # noqa: E402
from engine import reportrecord as RR  # noqa: E402


class _Sibling:
    """A sibling test module's fixtures, loaded when first used (a sibling is not imported at module scope)."""
    def __init__(self, name):
        self._name = name

    def __getattr__(self, attr):
        import importlib
        return getattr(importlib.import_module(self._name), attr)


MARKS = _Sibling("test_every_finished_game_marks_its_picks_and_parlays")
RACES = _Sibling("test_the_race_pages")
NFL_PLAYOFFS = _Sibling("test_the_nfl_playoff_bracket")
CFP = _Sibling("test_the_cfp_bracket")

VERDICT = {"key": "verdict", "blocks": [
    {"type": "winner", "team": "DET", "other": "NE", "name": "Lions", "other_name": "Patriots", "chance": 0.71,
     "word": "likely", "source": "market", "ratings": {"team": "DET", "name": "Lions", "chance": 0.64},
     "sim": {"team": "DET", "chance": 0.68}},
    {"type": "p", "text": "The Lions run on a defense that gives up 5.1 yards a carry."}]}
SECTIONS = [VERDICT,
            {"key": "short", "blocks": [{"type": "p", "text": "Detroit should control it on the ground."}]},
            {"key": "angles", "blocks": [{"type": "list", "items": ["Gibbs gets the goal-line work."]}]},
            {"key": "redzone", "blocks": [{"type": "p", "text": "Inside the 20, Detroit scores touchdowns 68% of the time."}]},
            {"key": "scripts", "blocks": [{"type": "p", "text": "A lead by the half, then the run game."}]}]


def _kept_archive():
    """NE at DET, finished and graded, with the set its report carried; the ledger beside it."""
    where = Path(tempfile.mkdtemp())
    report = {"away": "NE", "home": "DET", "sections": SECTIONS,
              "graded": {"status": "graded", "right": 7, "graded": 10,
                         "groups": [{"key": "matchups", "right": 3, "graded": 4}],
                         "call": {"team": "DET", "right": True},
                         "injuries": {"right": 5, "wrong": 1, "missed_names": ["A Regular"]},
                         "tds": {"n": 4, "scored": 2, "expected": 1.6}}}
    doc = {"sport": "nfl", "date": "2026-11-15", "label": "2026-W11", "away": "NE", "home": "DET", "game": "NE@DET",
           "final": {"away": 10, "home": 35}, "report": report, "results": {}, "parlays": MARKS.KEPT}
    RA.write(RA.path_for(where, "nfl", "2026-11-15", "NE", "DET"), doc)
    RR.refresh(where, "nfl")
    return where


def _with_archive(where, ledger):
    AB._archive_dir = lambda: where
    AB.LEDGER_DB = str(ledger)


def _tonight():
    return {"games": [{"home": "BUF", "away": "KC", "spread": -2.5, "total": 47.5}],
            "game_reports": [{"away": "KC", "home": "BUF", "sections": [dict(VERDICT, blocks=[dict(
                VERDICT["blocks"][0], team="BUF", other="KC", name="Bills", other_name="Chiefs")])]}],
            "report_bets": [{"player": "James Cook", "market": "rush_yds", "side": "OVER", "line": 64.5,
                             "home": "BUF", "away": "KC", "model_prob": 0.62},
                            {"player": "Jahmyr Gibbs", "market": "rush_yds", "side": "OVER", "line": 74.5,
                             "home": "DET", "away": "NE", "model_prob": 0.6}],
            "game_parlays": {"games": [{"home": "BUF", "away": "KC", "threes": [{"legs": [
                {"player": "James Cook", "market": "rush_yds", "side": "OVER", "line": 64.5},
                {"player": "Josh Allen", "market": "pass_yds", "side": "OVER", "line": 240.5},
                {"player": "Travis Kelce", "market": "receptions", "side": "OVER", "line": 4.5}], "joint": 0.21}],
                "scorers": []}]}}


def test_a_named_game_s_report_brings_the_call_the_angles_and_the_red_zone():
    facts = AB.report_facts({"game_reports": [{"away": "NE", "home": "DET", "sections": SECTIONS}]},
                            {"away": "NE", "home": "DET"})
    call = facts["who_we_think_wins"]
    assert call["pick"] == "Lions" and call["over"] == "Patriots" and call["chance"] == 0.71
    assert call["our_ratings_alone"]["chance"] == 0.64 and "unproven" in call["our_ratings_alone"]["note"]
    assert call["our_simulation"] == {"pick": "DET", "chance": 0.68}
    assert call["the_case"] == ["The Lions run on a defense that gives up 5.1 yards a carry."]
    assert facts["angles"] == ["Gibbs gets the goal-line work."]
    assert facts["red_zone"] and facts["how_it_should_go"] and facts["short_version"]


def test_a_long_report_drops_its_least_needed_parts_first():
    long = [dict(s) for s in SECTIONS] + [{"key": "context", "blocks": [{"type": "list", "items": ["x" * 390] * 40}]}]
    facts = AB.report_facts({"game_reports": [{"away": "NE", "home": "DET", "sections": long}]},
                            {"away": "NE", "home": "DET"})
    import json
    assert len(json.dumps(facts, ensure_ascii=False)) <= AB.REPORT_CHARS
    assert "who_we_think_wins" in facts and "short_version" in facts, "the call and the short version stay"


def test_tonight_s_game_report_brings_its_own_picks_and_parlays():
    out = AB.game_report({"nfl": _tonight()}, "Bills", "nfl")
    assert out["status"] == "not finished" and out["league"] == "nfl"
    assert out["game_report"]["who_we_think_wins"]["pick"] == "Bills"
    assert [p["player"] for p in out["report_picks"]] == ["James Cook"], "only this game's picks"
    assert out["report_parlays"][0]["pool"] == "three-leg parlay" and len(out["report_parlays"][0]["legs"]) == 3
    assert AB.game_report({"nfl": _tonight()}, "Chiefs", "nfl", "Bills")["status"] == "not finished"
    assert "report_parlays_note" not in out and "its_card_says" not in out["report_parlays"][0]
    # A ticket's card notes ride with it (a leg that is not the report's own pick is named there), and a
    # game short of its two says why in the report's own words.
    b = _tonight()
    x = b["game_parlays"]["games"][0]
    x["threes"][0]["caveats"] = ["Travis Kelce is not one of this report's picks: a Most Likely pick for this "
                                 "game the report's card did not list, added so the game has 2 three-leg parlays"]
    x["threes_note"] = "1 of 2: this report's 3 picks at 60% or better make no more three that fit together"
    out = AB.game_report({"nfl": b}, "Bills", "nfl")
    assert out["report_parlays"][0]["its_card_says"][0].startswith("Travis Kelce is not one of this report's picks")
    assert out["report_parlays_note"].startswith("1 of 2: this report's 3 picks")
    x["threes"], x["threes_note"] = [], "the books' player props for this game are bought from three days before it"
    assert AB.game_report({"nfl": b}, "Bills", "nfl")["report_parlays_note"].startswith("the books' player props")


def test_a_finished_game_s_report_says_how_it_did_and_marks_each_pick_and_leg():
    _with_archive(_kept_archive(), MARKS._journal())
    out = AB.game_report({"nfl": {}}, "Patriots", "nfl")
    assert out["status"] == "finished" and out["date"] == "2026-11-15"
    assert out["final"] == "NE 10, Lions 35" or out["final"].endswith("35")
    did = out["how_the_report_did"]
    assert did["our_call"] == {"pick": "Lions", "right": True, "chance": 0.71}
    assert did["reads_right"] == "7 of 10" and did["reads_right_by_kind"] == {"matchups": "3 of 4"}
    assert did["injury_report_right"] == "5 of 6" and did["regulars_the_injury_report_missed"] == 1
    assert did["touchdowns"].startswith("2 of the 4")
    assert out["what_the_report_said"]["who_we_think_wins"]["pick"] == "Lions"
    picks = {p["bet"]: p for p in out["report_picks"]}
    assert picks["Jahmyr Gibbs over 74.5 Rushing Yards"]["result"] == "won"
    assert picks["Jahmyr Gibbs over 74.5 Rushing Yards"]["finished_with"] == 142
    three = out["report_parlays"][0]
    assert three["ticket"] == "three-leg parlay" and three["result"] == "lost"
    assert [l["result"] for l in three["legs"]] == ["won", "lost", "won"]
    # One set a game (ZP, 20 November; Ethan: "There should only be 3 parlays made per game"): the version
    # the board replaced before the start is neither said nor counted.
    assert len([t for t in out["report_parlays"] if t["ticket"] == "three-leg parlay"]) == 1
    assert not any(k.startswith("earlier") for k in out) and "parlays_note" not in out, sorted(out)
    assert AB.game_report({"nfl": {}}, "Packers", "nfl").get("found") is False


def test_a_finished_game_whose_set_was_never_kept_says_so():
    # A game from before 16 November: no set kept at the start, so none of the board's versions is listed
    # as the report's parlays, and Ask says why.
    where = _kept_archive()
    doc = RA.load("nfl", "2026-11-15", "NE", "DET", where)
    doc.pop("parlays")
    RA.write(RA.path_for(where, "nfl", "2026-11-15", "NE", "DET"), doc)
    _with_archive(where, MARKS._journal())
    out = AB.game_report({"nfl": {}}, "Patriots", "nfl")
    assert "report_parlays" not in out and out["report_picks"], out
    assert out["parlays_note"] == ("the parlays this report carried at the start were not kept for this game (the "
                                   "site keeps them from 16 November on): none are listed or counted on the Record")


def test_a_finished_game_s_parlays_on_paper_are_said_never_posted():
    # GPWIN2: the same set, its league's three-leg tickets on paper at the start.
    where = _kept_archive()
    doc = RA.load("nfl", "2026-11-15", "NE", "DET", where)
    doc["parlays"] = dict(MARKS.KEPT, threes=[], paper_threes=MARKS.KEPT["threes"], threes_paper=True)
    RA.write(RA.path_for(where, "nfl", "2026-11-15", "NE", "DET"), doc)
    _with_archive(where, MARKS._journal())
    out = AB.game_report({"nfl": {}}, "Patriots", "nfl")
    assert not any(t["ticket"] == "three-leg parlay" for t in out.get("report_parlays") or []), "never posted"
    paper = out["parlays_on_paper_never_posted"]
    assert paper[0]["ticket"] == "three-leg parlay" and paper[0]["result"] == "lost"
    assert out["on_paper"] == ["the league's three-leg parlays were on paper at the start: built and graded "
                               "to learn from, never posted"]
    assert not any(k.startswith("earlier") for k in out), "the replaced version is not said"


def test_the_reports_record_totals_every_finished_game():
    _with_archive(_kept_archive(), MARKS._journal())
    out = AB.report_record("nfl")["leagues"]["nfl"]
    assert out["every_game"]["games"] == 1 and out["every_game"]["call_right"] == "1 of 1"
    assert out["every_game"]["reads_right"] == "7 of 10"
    assert out["newest_games"][0]["our_call"]["pick"] == "Lions"
    assert AB.report_record("nba").get("found") is False


def test_the_record_brings_the_report_book_and_the_game_parlays():
    rec = {"report": {"settled": 12, "wins": 8, "losses": 4, "net_units": 2.6},
           "report_by_sport": {"nfl": {"settled": 5, "wins": 3, "losses": 2, "net_units": 0.4}},
           "game_parlay_record": {"nfl": {"threes": {"graded": 9, "wins": 2, "losses": 7, "net_units": -1.5,
                                                     "one_away": 4, "chance": 0.24,
                                                     "legs": {"graded": 27, "won": 18}}}}}
    out = AB.record_facts(rec)
    assert out["game_report_picks"]["wins"] == 8
    assert out["game_report_parlays"]["nfl"]["three-leg parlay"]["lost_by_one_leg"] == 4
    assert out["game_report_parlays"]["nfl"]["three-leg parlay"]["legs_hit"] == "18 of 27"
    assert AB.record_facts(rec, "nfl")["game_report_picks"]["wins"] == 3
    assert "game_report_parlays" not in AB.record_facts(rec, "nba")
    # By where the report showed the pick (PICKSRC1): the book's own split by label, the old label last.
    assert "game_report_picks_by_where_the_report_showed_them" not in out, "one old label is no split"
    split = AB.record_facts({"report": {"settled": 12, "wins": 8, "losses": 4, "net_units": 2.6, "by_grade": {
        "Our picks": {"w": 5, "l": 1, "net_u": 0.3}, "Matchup read": {"w": 1, "l": 2, "net_u": -0.1},
        "Fade": {"w": 0, "l": 0, "net_u": 0}, "Report pick": {"w": 2, "l": 1, "net_u": 0.05}}}})
    kinds = split["game_report_picks_by_where_the_report_showed_them"]
    assert kinds["Our picks"] == {"wins": 5, "losses": 1, "net_units": 0.3} and kinds["Matchup read"]["losses"] == 2
    assert "Fade" not in kinds and kinds["earlier picks, every kind together"]["wins"] == 2
    # One set a game, said once beside the counts.
    assert out["game_report_parlays_note"].startswith("one set a game: the tickets each report carried when")
    # THE RECORD'S OWN KINDS ARE "three", "two", "scorers" (engine/gameparlays.SOURCES): Ask named a real
    # record's three-leg parlays "three". And the tickets built since the rebuild are said apart, graded
    # or still waiting on their games.
    real = {"game_parlay_record": {"nba": {
        "three": {"graded": 18, "wins": 3, "losses": 15, "net_units": -8.4, "one_away": 9, "chance": 0.318,
                  "legs": {"graded": 54, "won": 36},
                  "since_rules": {"from": "2026-11-19", "graded": 6, "wins": 3, "chance": 0.33, "net_units": 4.2,
                                  "roi": 0.7, "open": 2}},
        "two": {"graded": 0, "wins": 0, "since_rules": {"from": "2026-11-19", "graded": 0, "wins": 0, "open": 4}},
        "scorers": {"graded": 0, "wins": 0, "since_rules": None}}}}
    got = AB.record_facts(real, "nba")["game_report_parlays"]["nba"]
    assert set(got) == {"three-leg parlay", "two-leg parlay"}, got
    assert got["three-leg parlay"]["wins"] == 3 and got["three-leg parlay"]["since_the_rebuild"] == {
        "from": "2026-11-19", "wins": 3, "graded": 6, "net_units": 4.2, "our_average_chance": 0.33,
        "still_waiting_on_their_games": 2}, got["three-leg parlay"]
    assert got["two-leg parlay"] == {"since_the_rebuild": {"from": "2026-11-19", "wins": 0, "graded": 0,
                                                             "still_waiting_on_their_games": 4}}, got["two-leg parlay"]


def test_the_playoff_race_is_read_as_its_page_draws_it():
    d = RACES._nfl()
    AB._paid = lambda name, data_dir=None: d if name == "nfl_race.json" else {}
    out = AB.playoff_race("nfl")
    one = d["today"]["AFC"]["seeds"][0]
    assert out["race"] == "the NFL playoffs" and out["today"]["AFC"]["seeds"][0].startswith(f"1. {one['team']}")
    assert len(out["today"]["AFC"]["seeds"]) == 7 and "just_outside" in out["today"]["AFC"]
    lead = [x["playoffs"] for x in out["best_chances"]]
    assert lead == sorted(lead, reverse=True) and len(lead) <= AB.RACE_TEAMS
    if d["swing"]:
        assert out["games_that_swing_it"][0]["moves"]
    team = AB.playoff_race("nfl", one["team"])
    assert list(team["team"].values())[0]["playoffs"] == round(d["chances"][one["team"]]["playoffs"], 3)
    assert AB.playoff_race("cfb").get("found") is False, "a race not built says so"
    assert "error" in AB.playoff_race("mlb")


def test_a_club_has_clinched_only_where_the_race_has_proved_it():
    # 28 December 2026: the page called a club clinched on its chance alone, and Ask was handed the chance and nothing else.
    chances = {"BUF": {"playoffs": 1.0, "title": 0.2}, "KC": {"playoffs": 0.999, "title": 0.1}, "NYJ": {"playoffs": 0.0, "title": 0.0}}
    race = {"chances": chances, "settled": {"BUF": {"in": True, "division": True, "seed": 2}, "NYJ": {"out": True}}, "today": {}}
    old = AB._paid
    for league, name in (("nfl", "nfl_race.json"), ("nba", "nba_race.json")):
        AB._paid = lambda n, data_dir=None, name=name: race if n == name else {}
        try:
            out = AB.playoff_race(league)
            rows = {x["team"]: x for x in out["best_chances"]}
            assert [x["decided"] for x in rows.values()] == [
                ["won its division", "clinched a playoff place", "locked into the 2 seed"], "nothing yet"], rows
            assert "never call it clinched" in out["how_to_read"]
            if league == "nfl":
                assert list(AB.playoff_race(league, "NYJ")["team"].values())[0]["decided"] == ["out of the playoffs"]
            # A race that proves nothing (college's, the Cup's) says nothing about it.
            bare = dict(race)
            bare.pop("settled")
            AB._paid = lambda n, data_dir=None, name=name: bare if n == name else {}
            out = AB.playoff_race(league)
            assert "how_to_read" not in out and "decided" not in out["best_chances"][0]
        finally:
            AB._paid = old


def test_a_playoff_under_way_brings_its_results_who_is_out_and_what_is_next():
    # 29 December 2026: with college football's first round played, Ask was handed the twelve seeds, no result, nobody's
    # chance and no word on who was out.
    import json
    s = {x["seed"]: x["team"] for x in CFP._built()["bracket"]["seeds"]}
    cfb = CFP._built([CFP._post(s[5], s[12], "2026-12-19", 44, 18), CFP._post(s[6], s[11], "2026-12-19", 24, 25),
                      CFP._post(s[7], s[10], "2026-12-19", 35, 33), CFP._post(s[8], s[9], "2026-12-18", 31, 21)], today="2026-12-20")
    cfb["bracket_lines"]["qf1"] = {"p_home": 0.7}
    d = {}
    old = AB._paid
    AB._paid = lambda name, data_dir=None: d.get(name, {})
    try:
        d["cfp_race.json"] = cfb
        out = AB.playoff_race("cfb")
        label = {x["seed"]: x.get("name") or x["team"] for x in cfb["bracket"]["seeds"]}
        now = out["playoff_so_far"]
        assert now["results"][0] == f"{label[8]} beat {label[9]} 31-21 in the first round, 2026-12-18", "first to last"
        assert set(now["results"][1:]) == {f"{label[w]} beat {label[x]} {sc} in the first round, 2026-12-19"
                                           for w, x, sc in ((5, 12, "44-18"), (11, 6, "25-24"), (7, 10, "35-33"))}, now["results"]
        assert [(g["game"], g["round"]) for g in now["next"] if label[1] in g["game"]] == [(f"{label[8]} v {label[1]}", "the quarterfinals")]
        assert [g["home_win_chance"] for g in now["next"] if label[1] in g["game"]] == [0.7] and "champion" not in now
        still = {label[k] for k in (1, 2, 3, 4, 5, 7, 8, 11)}
        rows = out["best_chances"]
        assert {x["team"] for x in rows} == still and [x["title"] for x in rows] == sorted((x["title"] for x in rows), reverse=True)
        assert all(x["decided"] == ["still in it, next in the quarterfinals"] for x in rows)
        gone = list(AB._event_race("cfb", s[6], None)["team"].values())[0]
        assert gone["decided"] == [f"knocked out in the first round by {label[11]}, 25-24"] and gone["title"] == 0, gone

        d["nfl_race.json"] = NFL_PLAYOFFS._at(2025, 8, sims=500)
        out = AB.playoff_race("nfl", "BUF")
        assert out["playoff_so_far"]["results"][6] == "DEN beat BUF 33-30 in overtime in the divisional round, 2026-01-17"
        assert {g["game"] for g in out["playoff_so_far"]["next"]} == {"HOU at NE", "LA at CHI"}
        assert list(out["team"].values())[0]["decided"] == [
            "clinched a playoff place", "locked into the 6 seed", "knocked out in the divisional round by DEN, 33-30 in overtime"]
        assert {x["team"] for x in out["best_chances"]} == {"SEA", "DEN", "NE", "HOU", "CHI", "LA"}
        assert all("playoffs" not in x and 0 < x["title"] < 1 for x in out["best_chances"]), "what is left to win"
        assert list(AB.playoff_race("nfl", "DET")["team"].values())[0]["decided"] == ["out of the playoffs"]
        assert json.loads(AB.fit(out))["playoff_so_far"] == out["playoff_so_far"], "it fits in one answer whole"

        # After two Wild Card games Chicago is sure of a home game, and Los Angeles, a 5 seed, of nothing but its place: the
        # lowest seed left goes to the 1 seed. Until 29 December 2026 the Rams were in no list at all, as if they had lost.
        d["nfl_race.json"] = NFL_PLAYOFFS._at(2025, 2, sims=500)
        out = AB.playoff_race("nfl", "LA")
        assert {"LA", "CHI"} < {x["team"] for x in out["best_chances"]} and len(out["best_chances"]) == 12, out["best_chances"]
        assert not {"CAR", "GB"} & {x["team"] for x in out["best_chances"]}, "the two that lost are out"
        assert list(out["team"].values())[0]["decided"][-1] == "still in it, its next opponent not known yet", out["team"]

        d["nfl_race.json"] = NFL_PLAYOFFS._at(2025, 13, sims=1)
        out = AB.playoff_race("nfl", "SEA")
        assert out["playoff_so_far"]["champion"] == "SEA" and out["best_chances"] == [] and out["playoff_so_far"]["next"] == []
        assert list(out["team"].values())[0]["decided"][-1] == "won the Super Bowl"

        # While the season runs there is no playoff to speak of.
        d["nfl_race.json"] = RACES._nfl()
        assert "playoff_so_far" not in AB.playoff_race("nfl")
    finally:
        AB._paid = old


def test_the_new_lookups_are_dispatched_and_chipped():
    names = [t["name"] for t in AB.TOOLS]
    assert {"game_report", "report_record", "playoff_race"} <= set(names)
    for name in ("game_report", "report_record", "playoff_race"):
        assert AB.run_tool(name, {}, {}).get("error") != f"there is no lookup called {name}"
    assert AB.tool_source("game_report", {}, {"status": "finished", "game": "NE at DET"})["label"] == \
        "NE at DET, the report and how it did"
    assert AB.tool_source("report_record", {}, {"leagues": {}})["label"] == "How our reports did"
    assert AB.tool_source("playoff_race", {}, {"race": "the NFL playoffs"})["label"] == "The race for the NFL playoffs"
    import re
    said = AB.SYSTEM.replace("never he or she", "") + " ".join(t["description"] for t in AB.TOOLS)
    assert not re.findall(r"\b(?:he|his|him)\b", said), "Ask's prompt and lookups are player-neutral"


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
                traceback.print_exc()
                print(f"  FAIL {name}: {exc!r}")
    print()
    print(f"{fails} failed" if fails else f"{ran} tests passed.")
    sys.exit(1 if fails else 0)
