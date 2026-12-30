"""A look-up's answer that is too long for Ask loses rows from the ends of its lists, evenly, and says so.

30 December 2026. An answer over 6,000 characters lost half of its longest list at the top, again and again, and where it
had none left the text itself was cut. Asked on the site's own files of that day:

    "what games are on tonight"       one league of five came back
    "how did you do yesterday"        the text stopped inside the parlays' table, before it reached yesterday
    "what's the Lions' parlay"        17,000 characters with the matchup scan in front: it stopped before the first pick,
                                      in the middle of a word, and the model was handed broken JSON

Guarded here: the answer is always whole JSON inside its room; every league of a list of leagues stays, each losing rows
from its end only once it is among the longest; a parlay never loses a leg; a table with no list in it goes before any
list pays for it; and ``not_all_shown`` names what was cut and by how much.

    python3 tests/test_a_long_answer_reaches_ask_whole.py
"""

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_ASK_CACHE", str(Path(tempfile.mkdtemp()) / "ask_cache.json"))
os.environ.setdefault("QB_ASK_USAGE", str(Path(tempfile.mkdtemp()) / "ask_usage.json"))

from engine import askbot as AB  # noqa: E402

GAME = {"game": "BOS @ NYK", "kickoff": "19:30", "spread": -4.5, "favorite": "NYK", "total": 224.5, "home_ml": -180}


def _slates(**games):
    return {"slates": [{"sport": s, "date": "2026-12-30", "games": [dict(GAME, n=i) for i in range(n)]}
                       for s, n in games.items()]}


def _ticket(i, legs=3):
    return {"pool": "three-leg parlay", "legs": [f"Player number {i}-{j} OVER 24.5 Points (-115)" for j in range(legs)],
            "model_chance": 0.31, "take_it_at": "+260", "note": "x" * 120}


def test_every_league_stays_and_the_long_ones_pay():
    text = AB.fit(_slates(nba=30, nfl=3, nhl=30, cbb=40))
    out = json.loads(text)
    assert len(text) <= AB.MAX_TOOL_CHARS
    got = {s["sport"]: len(s["games"]) for s in out["slates"]}
    assert set(got) == {"nba", "nfl", "nhl", "cbb"}, got
    assert got["nfl"] == 3, "the three NFL games are not the ones that are too many"
    assert min(got["nba"], got["nhl"], got["cbb"]) >= 5 and max(got.values()) - got["nba"] <= 1, got
    assert [g["n"] for g in out["slates"][0]["games"]] == list(range(got["nba"])), "cut from the end, in order"
    said = out["not_all_shown"]
    assert said["slates.nba.games"] == f"{got['nba']} of 30" and said["slates.cbb.games"] == f"{got['cbb']} of 40", said
    assert "slates.nfl.games" not in said


def test_a_parlay_never_loses_a_leg():
    text = AB.fit({"league": "nfl", "report_parlays": [_ticket(i) for i in range(40)]})
    out = json.loads(text)
    assert len(text) <= AB.MAX_TOOL_CHARS and 5 <= len(out["report_parlays"]) < 40
    assert all(len(t["legs"]) == 3 for t in out["report_parlays"]), "two legs of a three-leg parlay are another parlay"
    assert out["not_all_shown"] == {"report_parlays": f"{len(out['report_parlays'])} of 40"}
    # One parlay a league, each leg a long sentence: the sentences are shortened, and no leg goes.
    long = dict(_ticket(0), legs=[f"leg {j} " + "and its reason " * 18 for j in range(3)])
    out = json.loads(AB.fit({"boards": [{"sport": f"league {i}", "ticket": long} for i in range(9)]}))
    assert [len(b["ticket"]["legs"]) for b in out["boards"]] == [3] * 9


def test_one_game_s_own_lists_are_cut_and_not_the_game():
    """A list of one row is entered: its game's lists lose rows, never the game itself."""
    text = AB.fit({"boards": [{"sport": "nfl", "rows": [dict(GAME, n=i) for i in range(10)],
                               "games": [{"game": "NYG @ DET", "angles": ["a fact " * 12] * 60}]}]})
    out = json.loads(text)
    board = out["boards"][0]
    assert len(text) <= AB.MAX_TOOL_CHARS and board["games"][0]["game"] == "NYG @ DET"
    assert len(board["rows"]) == 10, "ten short rows are not what is too long"
    assert 10 <= len(board["games"][0]["angles"]) < 60
    assert out["not_all_shown"] == {"boards.games.angles": f"{len(board['games'][0]['angles'])} of 60"}


def test_a_big_table_goes_before_the_lists_pay_for_it():
    """The record: a table of 9,000 characters (no list in it) cost every list its rows and the window its place."""
    table = {f"league {i}": {f"kind {j}": {"wins": 100 + j, "losses": 200, "net_units": 12.34, "said": 0.31}
                             for j in range(12)} for i in range(12)}
    text = AB.fit({"all_bets": {"wins": 4298, "losses": 3014}, "bands": [{"said": "60-75%", "hit": 0.66}] * 4,
                   "by_kind": table, "markets": [{"market": "receptions", "wins": 239}] * 6,
                   "yesterday": {"wins": 122, "losses": 67}})
    out = json.loads(text)
    assert out["yesterday"] == {"wins": 122, "losses": 67} and out["all_bets"]["wins"] == 4298
    assert len(out["bands"]) == 4 and len(out["markets"]) == 6, "no list paid for the table"
    assert "by_kind" not in out and out["not_all_shown"] == {"by_kind": "left out"}


def test_whatever_comes_it_is_json_inside_its_room():
    for shape in ({"text": "a long sentence. " * 2000}, {"a": {"b": {"c": ["word " * 400] * 9}}, "d": "e " * 4000},
                  {"rows": [["x" * 900] * 3] * 50}, _slates(nba=400), {"legs": ["y" * 100] * 300, "ok": True},
                  {"q": "\u2014 \u201cquoted\u201d \U0001F3C8" * 900, "ok": True}):
        for most in (0, 2400, 12000):
            text = AB.fit(shape, most)
            assert isinstance(json.loads(text), dict) and len(text) <= (most or AB.MAX_TOOL_CHARS), (len(text), most)


def test_an_answer_that_fits_is_left_alone():
    small = _slates(nba=4)
    assert AB.fit(small) == json.dumps(small, separators=(",", ":"))
    assert json.loads(AB.fit(_slates(nba=60), 40_000)) == _slates(nba=60), "a look-up with more room keeps it all"


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok", name)
    print(f"\n{n} tests passed.")
