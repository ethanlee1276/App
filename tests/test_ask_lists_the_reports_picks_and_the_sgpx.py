"""Asked what we like tonight, Ask can list what the site runs on: every game report's own picks, and the SGPX parlays.

The owner: "The game reports, their parlays and SGPX are what the site runs on, and their record decides" (CLAUDE.md, from
the owner's words of December 2026); of Ask, 17 November: "make sure the ask qellys feature is working correctly and has
access to everything on the site and the game reports and all the data". Its picks look-up had seven kinds and neither of
these: "your best picks tonight" could only be answered from the staked edges and the Most Likely page, with 107 report
picks on the NBA's board of 27 December 2026 and sixteen SGPX parlays beside them. The night in brief that goes with every
question named neither.

Guarded here: report_picks across games and leagues, likeliest first, a read never among them; the SGPX parlays that are
posted, each by the Record page's name for its kind; a night's parlays in the Parlays page's order (one that can still be
bet first, one a single book has whole before the rest, then the likeliest); any pick of a game that has started says so
and stands last; and the brief opens with the picks still to be played.

    python3 tests/test_ask_lists_the_reports_picks_and_the_sgpx.py
"""

import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_ASK_CACHE", str(Path(tempfile.mkdtemp()) / "ask_cache.json"))
os.environ.setdefault("QB_ASK_USAGE", str(Path(tempfile.mkdtemp()) / "ask_usage.json"))

from engine import askbot as AB  # noqa: E402
from engine import askcards as CARDS  # noqa: E402


def _pick(player, away, home, p, **more):
    return {"player": player, "team": home, "opponent": away, "market": "pts", "market_label": "Points", "side": "OVER",
            "line": 20.5, "odds": -130, "book": "FanDuel", "model_prob": p, "kind": "prop", "home": home, "away": away,
            "game": f"{away}@{home}", "game_date": "2026-12-30", **more}


def _ticket(joint, names, **more):
    return {"legs": [{"player": n, "team": "NYK", "market": "pts", "market_label": "Points", "side": "OVER", "line": 20.5,
                      "odds": -150, "p": 0.6} for n in names], "joint": joint, "take_words": "+150", "naive_words": "+140", **more}


def _nba():
    return {"sport": "nba", "date": "2026-12-30",
            "games": [{"home": "NYK", "away": "BOS"}, {"home": "LAL", "away": "DEN"}],
            "recommendations": [_pick("Edge Early", "BOS", "NYK", 0.55, recommended=True, edge=0.09),
                                _pick("Edge Late", "DEN", "LAL", 0.54, recommended=True, edge=0.03)],
            "report_bets": [_pick("Early Guard", "BOS", "NYK", 0.71), _pick("Late Center", "DEN", "LAL", 0.66),
                            _pick("Late Guard", "DEN", "LAL", 0.69), _pick("A Read", "DEN", "LAL", 0.9, read_only=True)],
            "game_parlays": {"games": [
                {"home": "NYK", "away": "BOS", "twos": [_ticket(0.52, ["Early Guard", "Early Wing"])]},
                {"home": "LAL", "away": "DEN",
                 "twos": [_ticket(0.47, ["No Book", "Has It Whole"]),
                          _ticket(0.44, ["Late Guard", "Late Center"], one_book={"book": "FanDuel", "words": "All at FanDuel"})],
                 "threes": [_ticket(0.31, ["Late Guard", "Late Center", "Late Wing"], one_book={"gone": True, "words": "Gone"})]}]},
            "sgpx": {"sport": "nba", "note": "", "slots": [
                {"key": "d", "label": "Wednesday", "day": True, "posted": True, "posted_at": "2026-12-30T23:00:00Z",
                 "props": [_ticket(0.33, ["Early Guard", "Late Guard", "Late Center"], games=["BOS@NYK", "DEN@LAL"])]},
                {"key": "s", "label": "Wed 10:00 PM ET", "posted": True, "posted_at": "2026-12-30T23:30:00Z",
                 "props2": [_ticket(0.5, ["Late Guard", "Other Guard"], games=["DEN@LAL", "SAC@GSW"], playable=False,
                                    caveats=["At best a book pays about +101 for these legs once it takes its same-game cut, "
                                             "short of the +110 this needs \u2014 pass, or play the legs as singles, unless "
                                             "your book pays +110 or better"])]},
                {"key": "x", "label": "Wed 10:30 PM ET", "props": [_ticket(0.9, ["Not", "Posted", "Yet"], games=["DEN@LAL"])]}]}}


def _nfl():
    return {"sport": "nfl", "date": "2026-12-31", "games": [{"home": "BAL", "away": "CIN"}],
            "report_bets": [_pick("Back One", "CIN", "BAL", 0.7)],
            "sgpx": {"slots": [{"key": "s", "label": "Thu 8:15 PM ET", "posted_at": "2027-01-01T00:05:00Z",
                                "tds2": [_ticket(0.4, ["Back One", "Other Back"], games=["CIN@BAL", "KC@LAC"])]}]}}


def _data():
    """The site's own scoreboard: Boston at New York is under way, Denver at Los Angeles is not."""
    d = Path(tempfile.mkdtemp())
    (d / "live_nba.json").write_text(json.dumps({"generated_at": "2026-12-31T01:10:00Z", "games": [
        {"away": "BOS", "home": "NYK", "live": {"state": "live", "away_score": 60, "home_score": 55}},
        {"away": "DEN", "home": "LAL", "live": {"state": "pre"}}]}))
    return d


def _run(kind, sport="nba", boards=None, **a):
    return AB.run_tool("our_picks", {"kind": kind, "sport": sport, **a}, boards or {"nba": _nba(), "nfl": _nfl()}, prefer="nba",
                       data_dir=_data())


def test_every_reports_picks_in_one_list():
    out = _run("report_picks")
    assert [r["player"] for r in out["rows"]] == ["Late Guard", "Late Center", "Early Guard"], out["rows"]
    assert out["count"] == 3 and "A Read" not in json.dumps(out), "a read is not a bet"
    row = out["rows"][0]
    assert row["game"] == "DEN @ LAL" and row["model_prob"] == 0.69 and row["odds"] == -130 and "game_started" not in row
    assert out["rows"][2]["game_started"] is True, "its game is under way: said, and last"
    every = _run("report_picks", sport="all")
    assert [(r["league"], r["player"]) for r in every["rows"]][:2] == [("nfl", "Back One"), ("nba", "Late Guard")]
    assert _run("report_picks", limit=1)["count"] == 3, "how many there are, whatever is shown"


def test_the_sgpx_parlays_by_the_records_own_names():
    out = _run("sgpx")
    assert [r["pool"] for r in out["rows"]] == ["SGPX two-leg parlay", "SGPX day three-leg parlay"], out["rows"]
    assert out["rows"][0]["game"] == "DEN @ LAL, SAC @ GSW"
    assert out["rows"][0]["pays_about"] == "+101" and "its_card_says" not in out["rows"][0], "what a book pays at its best"
    assert out["rows"][1]["game_started"] is True, "one of its games has begun"
    assert "Not" not in json.dumps([r["legs"] for r in out["rows"]]), "built is not posted"
    assert "staked at nothing" in out["note"]
    assert _run("sgpx", sport="nfl")["rows"][0]["pool"] == "SGPX two-leg touchdown parlay"
    kinds = (ROOT / "web/js/record.js").read_text(encoding="utf-8")
    kinds = kinds[kinds.index("const GP_KIND ="):]
    kinds = kinds[:kinds.index("};")].lower()
    for words in ("sgpx parlays", "sgpx two-leg parlays", "sgpx touchdown parlays", "sgpx day parlays"):
        assert words in kinds, words


def test_a_nights_parlays_come_in_the_pages_order():
    out = _run("parlays")
    assert [r["model_chance"] for r in out["rows"]] == [0.44, 0.47, 0.31, 0.52], \
        "one book has it whole; then the rest; then one that can't be placed; then the one under way"
    assert out["rows"][2]["cannot_be_placed_now"] is True and out["rows"][3]["game_started"] is True
    page = (ROOT / "web/js/bestparlays.js").read_text(encoding="utf-8")
    assert re.search(r"function bpAllRows\(", page), "the page's own order (js/bestparlays.js)"


def test_any_pick_of_a_game_under_way_says_so():
    out = _run("best_bets")
    assert [(r["player"], r.get("game_started")) for r in out["rows"]] == [("Edge Late", None), ("Edge Early", True)]
    assert "game_started true" in next(t for t in AB.TOOLS if t["name"] == "our_picks")["description"]


def test_nothing_posted_yet_says_when_it_will_be():
    board = {"nba": {"sport": "nba", "games": [{"home": "NYK", "away": "BOS"}]}}
    assert "before its game" in _run("report_picks", boards=board)["note"]
    assert _run("sgpx", boards=board)["note"].startswith("no SGPX parlays on tonight's boards for NBA")
    from engine import gameparlays as GP
    assert GP.post_lead("nfl") == 75 and GP.post_lead("nba") == GP.post_lead("cfb") == 90, "the minutes the note says"


def test_the_night_in_brief_opens_with_the_reports_picks():
    s = AB.board_summary(_nba(), {"nba": _nba(), "nfl": _nfl()}, _data())
    assert [r["player"] for r in s["report_picks"]] == ["Late Guard", "Late Center"], "still to be played"
    assert s["report_picks_total"] == {"posted": 3, "in_games_not_started": 2}
    assert s["every_league_tonight"]["nfl"]["report_picks"] == 1
    req = AB.build_request(_nba(), "what do you like tonight", boards={"nba": _nba()}, data_dir=_data())
    assert "Late Guard" in req["system"][1]["text"]
    assert "report_picks" not in AB.board_summary({"sport": "nba", "games": []}), "none posted, none said"


def test_the_steps_and_the_chips_say_which_list():
    assert CARDS.step_label("our_picks", {"kind": "report_picks"}) == "Reading every game report’s picks"
    assert CARDS.step_label("our_picks", {"kind": "sgpx"}) == "Reading our SGPX parlays"
    assert CARDS.step_label("our_picks", {"kind": "long_shots"}) == "Reading our picks for tonight"
    assert CARDS.step_label("game_report", {"team": "Lions"}) == "Reading the Lions game report"
    assert AB.tool_source("our_picks", {}, {"kind": "sgpx"})["label"] == "Our SGPX parlays tonight"
    assert AB.tool_source("our_picks", {}, {"kind": "report_picks"})["label"] == "The game reports’ picks tonight"


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok", name)
    print(f"\n{n} tests passed.")
