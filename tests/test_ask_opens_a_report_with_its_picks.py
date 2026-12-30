"""Asked about a game, Ask is handed that game's report: its picks and every parlay first, then what the report says.

The owner, 26 September 2026: "we need to be able to answer any question about sports and any questions about the actual
site." Asked on the site's own files of 30 December 2026, a football game's report came to Ask as its unit ranks and game
plan first, 17,000 characters cut at 6,000: no pick and no parlay reached it. A report carries up to twelve parlays and
Ask was shown seven, so two of its three touchdown parlays were never seen. A question that named a game carried the same
ranks with it (22,000 characters a game) and none of our picks. "Weather tonight" carried twelve games' reports: 153,000
characters, about eight cents a question. And last night's report could not be asked for once the team had a game coming.

Guarded here: every pick and all twelve parlays, each with every leg, its price to take and its safer version (said not to
be one of our bets), inside the room; what we left off, never as a pick; each part of the report says something before any
says everything; the parts of the other leagues' reports Ask never saw; a game under way says so; ``finished`` finds the
last one; and a question that names a game carries the same answer, one about the weather only the weather.

    python3 tests/test_ask_opens_a_report_with_its_picks.py
"""

import json
import os
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_ASK_CACHE", str(Path(tempfile.mkdtemp()) / "ask_cache.json"))
os.environ.setdefault("QB_ASK_USAGE", str(Path(tempfile.mkdtemp()) / "ask_usage.json"))

from engine import askbot as AB  # noqa: E402
from engine import gameparlays as GP  # noqa: E402

RACES = "test_ask_reads_the_reports_and_the_races"


def _leg(i):
    return {"player": f"Receiver Number{i}", "team": "DET", "market": "rec_yds", "market_label": "Receiving Yards",
            "side": "OVER", "line": 40.5 + i, "odds": -115, "p": 0.6}


def _ticket(n, legs, safer=True):
    t = {"legs": [_leg(n * 3 + j) for j in range(legs)], "joint": 0.41 - n / 100, "fair_words": "+144", "take_words": "+160",
         "naive_words": "+149", "playable": False,
         "caveats": ["The legs' own prices multiplied pay +149, short of the +160 this needs once a book takes its "
                     "same-game cut \u2014 pass, or play the legs as singles, unless your book pays +160 or better"]}
    if safer:
        t["safer"] = {"book": "DraftKings", "joint": 0.584, "pays": "-104", "take": "+118",
                      "legs": [{"pick": f"Receiver Number{n * 3 + j} over {30.5 + j} receiving yards", "odds": -320}
                               for j in range(legs)]}
    return t


def _td(n, legs):
    return dict(_ticket(n, legs, safer=False), legs=[dict(_leg(20 + n * 3 + j), market="anytime_td", line=None, side="YES",
                                                          market_label="Anytime TD") for j in range(legs)])


def _lines(what, n, words=22):
    return [f"{what} {i}: " + "the reason for it " * words for i in range(n)]


def _sections():
    p = lambda key, items: {"key": key, "title": key, "blocks": [{"type": "list", "items": items}]}   # noqa: E731
    return [
        {"key": "verdict", "blocks": [{"type": "winner", "team": "CHI", "other": "DET", "name": "Bears", "other_name": "Lions",
                                       "chance": 0.64, "source": "market"}]},
        p("short", _lines("Short", 8)), p("changes", ["10:40 AM ET, Wednesday: the total moved from 49.5 to 50.5."]),
        p("facts", ["Kickoff: Sunday, Jan. 3, 4:25 PM ET."] + _lines("Fact", 6)),
        {"key": "injuries", "title": "Injuries", "blocks": [
            {"type": "h", "text": "Lions"}, {"type": "list", "items": [f"Lineman Number{i} (T) \u2014 out." for i in range(9)]},
            {"type": "h", "text": "Bears"}, {"type": "list", "items": ["Corner Number1 (CB) \u2014 questionable."]}]},
        p("angles", _lines("Angle", 6)), p("redzone", _lines("Red zone", 9)), p("scripts", _lines("Script", 5)),
        p("context", _lines("Rest", 4, 6) + ["The Lions have clinched a playoff place."]),
        p("meetings", _lines("Meeting", 6)), p("before", ["The inactive list comes out about 2:55 PM ET."]),
        {"key": "left", "title": "What we left off, and why", "blocks": [{"type": "left", "items": [
            {"label": "Backup", "title": "Backup Number1 over 3.5 receptions", "price": "-140", "chance": 0.61,
             "why": "On our parlays' cards as the backup if Receiver Number0 is out."},
            {"label": "Left off", "title": "Quarterback Number1 over 21.5 completions", "why": "Too heavy a price."}]}]},
    ]


def _board(**more):
    g = {"home": "CHI", "away": "DET", "date": "2027-01-03", "kickoff": "16:25", "spread": -4.5, "favorite": "CHI",
         "total": 50.5, "scan": {"units": {"DET": {"off": {"passing": {"rank": 3}}, "def": {}}}}}
    picks = [dict(_leg(i), home="CHI", away="DET", model_prob=0.66 - i / 100, book="FanDuel", kind="prop",
                  game_date="2027-01-03") for i in range(12)]
    tix = {"home": "CHI", "away": "DET", "twos": [_ticket(i, 2) for i in range(GP.TWO_PER_GAME)],
           "threes": [_ticket(3 + i, 3) for i in range(GP.THREE_PER_GAME)],
           "scorers": [_td(i, 2) for i in range(GP.SCORER_PER_GAME)] + [_td(3 + i, 3) for i in range(GP.SCORER_PER_GAME)]}
    return {"sport": "nfl", "date": "2027-01-03", "games": [g], "report_bets": picks,
            "game_parlays": {"games": [tix]},
            "game_reports": [{"away": "DET", "home": "CHI", "sport": "nfl", "sections": _sections()}], **more}


def _sent(tool, args, boards, data_dir=None):
    """A look-up's answer as the model is sent it."""
    req = {"boards": boards, "league": "nfl", "data_dir": data_dir, "messages": [], "system": []}
    first = types.SimpleNamespace(stop_reason="tool_use", content=[types.SimpleNamespace(type="tool_use", id="1", name=tool,
                                                                                        input=args)])
    calls = []

    def create(**kw):
        calls.append(kw)
        return first if len(calls) == 1 else types.SimpleNamespace(stop_reason="end_turn", content=[])
    AB.converse(types.SimpleNamespace(messages=types.SimpleNamespace(create=create)), "m", req, [])
    return calls[1]["messages"][-1]["content"][0]["content"]


def test_every_pick_and_all_twelve_parlays_reach_the_model():
    assert AB.REPORT_TICKETS_SHOWN >= GP.TWO_PER_GAME + GP.THREE_PER_GAME + 2 * GP.SCORER_PER_GAME, \
        "a football report carries that many"
    text = _sent("game_report", {"team": "Lions", "sport": "nfl"}, {"nfl": _board()})
    out = json.loads(text)
    assert len(text) <= AB.TOOL_ROOM["game_report"] and "not_all_shown" not in out, out.get("not_all_shown")
    assert len(out["report_picks"]) == 12
    kinds = [t["pool"] for t in out["report_parlays"]]
    assert kinds == ["two-leg parlay"] * 3 + ["three-leg parlay"] * 3 + ["two-leg touchdown parlay"] * 3 + \
        ["three-leg touchdown parlay"] * 3, kinds
    assert [len(t["legs"]) for t in out["report_parlays"]] == [2] * 3 + [3] * 3 + [2] * 3 + [3] * 3
    order = [k for k in out if k in ("report_picks", "report_parlays", "left_off_and_why_not_picks", "game_report", "game_plan",
                                     "matchup_scan")]
    assert order[:4] == ["report_picks", "report_parlays", "left_off_and_why_not_picks", "game_report"], order


def test_a_parlay_says_what_to_take_it_at_and_its_safer_version_is_not_ours():
    out = AB.game_report({"nfl": _board()}, "Lions", "nfl")
    t = out["report_parlays"][0]
    assert t["take_it_at"] == "+160" and t["playable"] is False and t["pays_about"] == "+149"
    assert "its_card_says" not in t, "both numbers are said; the long sentence with them is not"
    assert t["safer_version"] == ("Receiver Number0 over 30.5 receiving yards (-320) + Receiver Number1 over 31.5 receiving "
                                  "yards (-320): 58% to land, pays about -104 at DraftKings, worth it at +118 or better")
    assert "not one of our bets" in out["safer_version_note"]
    assert "safer_version" not in out["report_parlays"][6], "a touchdown parlay has none"
    assert out["left_off_and_why_not_picks"][0].startswith("Backup: Backup Number1 over 3.5 receptions (-140), 61%. On our")
    assert not any("Backup Number1" in json.dumps(p) for p in out["report_picks"]), "left off is never a pick"


def test_each_part_of_the_report_says_something_before_any_says_everything():
    said = AB.game_report({"nfl": _board()}, "Lions", "nfl")["game_report"]
    assert said["who_we_think_wins"]["pick"] == "Bears" and len(said["short_version"]) >= AB.REPORT_FIRST
    assert said["injuries"][0] == "Lions: Lineman Number0 (T) \u2014 out.", "who is hurt is never what goes"
    assert said["what_each_club_plays_for"] == ["The Lions have clinched a playoff place."]
    whole = AB.report_facts(_board(), {"away": "DET", "home": "CHI"}, 60_000)
    assert len(whole["short_version"]) == 8 and len(whole["injuries"]) == 10 and whole["game_facts"][0].startswith("Kickoff")
    short = AB.report_facts(_board(), {"away": "DET", "home": "CHI"}, 4000)
    assert len(json.dumps(short, ensure_ascii=False)) <= 4400
    assert {"who_we_think_wins", "short_version", "what_changed", "injuries"} <= set(short), sorted(short)
    assert len(short["short_version"]) < 8, "a little of each first"


def test_the_other_leagues_parts_ask_never_saw():
    keys = ("absences", "script", "lines", "scorers", "doubles", "meetings")
    secs = [{"key": k, "title": k, "blocks": [{"type": "p", "text": f"What the {k} part says."}]} for k in keys]
    said = AB.report_facts({"game_reports": [{"away": "BOS", "home": "NYR", "sport": "nhl", "sections": secs}]},
                           {"away": "BOS", "home": "NYR"})
    assert set(keys) <= set(said), sorted(said)


def test_a_game_under_way_says_so():
    d = Path(tempfile.mkdtemp())
    (d / "live_nfl.json").write_text(json.dumps({"generated_at": "2027-01-03T22:10:00Z", "games": [
        {"away": "DET", "home": "CHI", "live": {"state": "live", "away_score": 14, "home_score": 10, "period": "Q3",
                                                "clock": "8:12"}}]}))
    out = AB.game_report({"nfl": _board()}, "Lions", "nfl", data_dir=d)
    assert out["now"]["score"] == "DET 14, CHI 10" and out["status"].startswith("under way")
    assert "now" not in AB.game_report({"nfl": _board()}, "Lions", "nfl", data_dir=Path(tempfile.mkdtemp()))


def test_the_last_one_can_be_asked_for_with_another_game_coming():
    R = __import__(RACES)
    saved = AB._archive_dir, AB.LEDGER_DB
    try:
        R._with_archive(R._kept_archive(), R.MARKS._journal())
        boards = {"nfl": _board()}
        ahead = AB.run_tool("game_report", {"team": "Lions", "sport": "nfl"}, boards)
        assert ahead["status"] == "not finished"
        done = AB.run_tool("game_report", {"team": "Lions", "sport": "nfl", "finished": True}, boards)
        assert done["status"] == "finished" and done["date"] == "2026-11-15", done.get("status")
        props = next(t for t in AB.TOOLS if t["name"] == "game_report")["input_schema"]["properties"]
        assert props["finished"]["type"] == "boolean"
    finally:
        AB._archive_dir, AB.LEDGER_DB = saved


def _facts(req):
    return json.loads(req["messages"][-1]["content"].split("Facts for this question:\n")[1])


def test_a_question_that_names_a_game_carries_its_report():
    facts = _facts(AB.build_request(_board(), "Who do you like in DET @ CHI?", data_dir=Path(tempfile.mkdtemp())))
    game, = facts["games"]
    assert len(game["report_picks"]) == 12 and len(game["report_parlays"]) == 12
    assert len(json.dumps(game, separators=(",", ":"))) <= AB.GAME_ROOM[1]
    # Three games named: less of each, and never more than one game's room and a half in all.
    b = _board()
    b["games"] += [dict(b["games"][0], home=h, away=a) for h, a in (("BUF", "NYJ"), ("KC", "LV"))]
    b["game_reports"] += [dict(b["game_reports"][0], home=h, away=a) for h, a in (("BUF", "NYJ"), ("KC", "LV"))]
    three = _facts(AB.build_request(b, "DET CHI or BUF or KC, which one?", data_dir=Path(tempfile.mkdtemp())))["games"]
    assert [g["game"] for g in three] == ["DET @ CHI", "NYJ @ BUF", "LV @ KC"]
    assert len(json.dumps(three, separators=(",", ":"))) <= 1.5 * AB.GAME_ROOM[1]
    assert three[0]["report_parlays"] and all(len(t["legs"]) >= 2 for t in three[0]["report_parlays"])


def test_a_question_about_the_weather_carries_the_weather():
    b = _board()
    b["games"][0].update(weather={"temp_f": 21, "wind_mph": 14}, roof="outdoors")
    b["games"] = [dict(b["games"][0], home=f"H{i}") for i in range(16)]
    facts = _facts(AB.build_request(b, "what's the weather tonight", data_dir=Path(tempfile.mkdtemp())))
    assert len(facts["games"]) == 16 and facts["games"][0]["weather"]["wind_mph"] == 14
    assert not any("game_report" in g or "matchup_scan" in g for g in facts["games"])
    assert len(json.dumps(facts)) < 6000


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok", name)
    print(f"\n{n} tests passed.")
