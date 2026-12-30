"""The basketball report says what changes if a questionable man sits (7 December 2026).

Ethan: "NFL is pretty dialed in ... but NHL and NBA and all those other sports could be doing better and have more
information." The NFL report says what changes if a questionable key player sits; basketball's "What the absences
change" said it only for the men already ruled out. Now:

  * nba_build.maybes finds each club's biggest rotation man (20 minutes a game or more) listed as maybe tonight:
    ESPN's Questionable or game-time decision, or its bare Day-To-Day when his blurb gives no word for the game or
    says questionable. Probable is left out (he nearly always plays), doubtful is with the ruled out;
  * the build measures who took his share of the points in the games he missed this season, as it does for the
    ruled-out man (engine/nba/onoff.inheritance), and the research meta carries it (`maybe`);
  * the report says him under each side's absences: his minutes and points, then "If he sits:" who took his points,
    or that he has missed too few games to say.

    python3 tests/test_the_basketball_report_says_if_he_sits.py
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
from engine.sources.oddsapi import normalize_name                    # noqa: E402


class _Fixtures:
    """The every-league report test's boards, imported when a test needs them."""
    def __getattr__(self, attr):
        import importlib
        return getattr(importlib.import_module("test_every_league_gets_a_game_report"), attr)


E = _Fixtures()


def _nba_build():
    import importlib
    return importlib.import_module("nba_build")


DAYS = ["2026-10-20", "2026-10-18", "2026-10-16", "2026-10-14"]


def _h(team, mins, days=DAYS):
    return {"team": team, "minutes": [mins] * len(days), "pts": [20] * len(days),
            "by_week": {d: {"min": mins, "pts": 20} for d in days}}


def _inj(name, status, comment=""):
    return {normalize_name(name): {"player": name, "status": status, "injury": "Ankle",
                                   **({"comment": comment} if comment else {})}}


def test_each_side_names_its_biggest_rotation_man_who_may_sit():
    B = _nba_build()
    hist = {"Jaylen Brown": _h("BOS", 34), "Al Horford": _h("BOS", 25), "Bench Guy": _h("MIA", 12),
            "Bam Adebayo": _h("MIA", 35), "Tyler Herro": _h("MIA", 34), "Duncan Robinson": _h("MIA", 22),
            "Long Gone": _h("MIA", 30, days=["2026-09-30"])}
    inj = {}
    for name, status, comment in (("Jaylen Brown", "Questionable", ""), ("Al Horford", "Questionable", ""),
                                  ("Bench Guy", "Questionable", ""),
                                  ("Bam Adebayo", "Day-To-Day", "Adebayo is probable for Thursday's game."),
                                  ("Tyler Herro", "Out", ""), ("Duncan Robinson", "Day-To-Day", ""),
                                  ("Long Gone", "Questionable", "")):
        inj.update(_inj(name, status, comment))
    # 22 October 2026 is a Thursday
    got = B.maybes(hist, inj, "2026-10-22")
    assert got == {"BOS": ("Jaylen Brown", 34.0, "questionable"), "MIA": ("Duncan Robinson", 22.0, "day-to-day")}, got
    # a blurb that says questionable for the game counts; a game-time decision says so
    inj.update(_inj("Bam Adebayo", "Day-To-Day", "Adebayo is questionable for Thursday's game."))
    assert B.maybes(hist, inj, "2026-10-22")["MIA"] == ("Bam Adebayo", 35.0, "questionable")
    inj.update(_inj("Bam Adebayo", "GTD"))
    assert B.maybes(hist, inj, "2026-10-22")["MIA"] == ("Bam Adebayo", 35.0, "game-time decision")
    # the ruled-out list is as it was (Doubtful and Out), the maybes never in it
    assert [n for n, _m in B.absences(hist, inj).get("MIA", [])] == ["Tyler Herro"]


def _research(n_out=4, enough=True):
    hist = {"Jaylen Brown": {"team": "BOS", "pts": [24, 22, 20], "minutes": [34, 33, 35]},
            "Derrick White": {"team": "BOS"}, "Payton Pritchard": {"team": "BOS"}, "Jrue Holiday": {"team": "BOS"},
            "Traded Away": {"team": "MIA"}}
    inherit = {"player": "Jaylen Brown", "n_out": n_out, "enough": enough, "beneficiaries": {
        "Derrick White": {"with": 0.16, "without": 0.22, "delta": 0.06},
        "Payton Pritchard": {"with": 0.10, "without": 0.14, "delta": 0.04},
        "Jrue Holiday": {"with": 0.12, "without": 0.13, "delta": 0.01},             # too small a gain to name
        "Traded Away": {"with": 0.10, "without": 0.20, "delta": 0.10}}}           # not his club now
    g = {"home": "BOS", "away": "MIA"}
    maybe = {"BOS": {"player": "Jaylen Brown", "mpg": 34.0, "status": "questionable", "inherit": inherit}}
    gone = {"BOS": [("Payton Pritchard", 24.0)]}                                  # out tonight: takes nothing
    return L.basketball_research(g, hist=hist, gone=gone, vacancy={}, maybe=maybe)


def test_the_research_carries_who_took_his_points_and_leaves_out_who_cannot():
    m = _research()["maybe"]["BOS"]
    assert (m["player"], m["status"], m["mpg"], m["ppg"], m["n_out"], m["enough"]) == \
        ("Jaylen Brown", "questionable", 34.0, 22.0, 4, True), m
    assert [x["player"] for x in m["takers"]] == ["Derrick White"], m["takers"]
    assert "maybe" not in L.basketball_research({"home": "BOS", "away": "MIA"}, hist={}, gone={}, vacancy={})


def _report(maybe):
    board, meta = E._nba_board()
    meta = copy.deepcopy(meta)
    for v in meta.values():
        v["maybe"] = maybe
    rep, _line = E._attach(board, "nba", meta=meta)
    return R.to_text(rep), [s["key"] for s in rep["sections"]]


def test_the_report_says_if_he_sits_under_the_absences():
    text, keys = _report(_research()["maybe"])
    assert "absences" in keys, keys
    assert "Jaylen Brown is questionable: 34 minutes and 22 points a game over the last 3." in text, text     # three on file
    assert ("If Jaylen Brown sits: in the 4 games Jaylen Brown missed this season, Derrick White took 22% of the "
            "Celtics' points (16% with Jaylen Brown playing).") in text, text


def test_an_average_of_six_games_does_not_say_ten():
    """A rookie, or a man traded in who has six games on file: "34 minutes and 22 points a game over the last ten"."""
    hist = {name: {"team": t, "minutes": [m] * n, "pts": [p] * n} for name, t, m, p, n in (
        ("Six Games", "BOS", 34, 22, 6), ("One Game", "BOS", 30, 9, 1), ("Twelve Games", "MIA", 30, 10, 12))}
    got = L.basketball_research({"home": "BOS", "away": "MIA"}, hist=hist, gone={"BOS": [("One Game", 30.0)], "MIA": [("Twelve Games", 30.0)]},
                                vacancy={}, maybe={"BOS": {"player": "Six Games", "mpg": 34.0, "status": "questionable"}})
    text, _keys = _report(got["maybe"])
    assert "Six Games is questionable: 34 minutes and 22 points a game over the last 6." in text, text
    said = {x["player"]: L._over_said(x) for t in got["absences"].values() for x in t["out"]}
    assert said == {"One Game": "in his last game", "Twelve Games": "a game over the last ten"}, got["absences"]


def test_too_few_games_missed_says_so_and_none_says_none():
    text, _keys = _report(_research(n_out=2, enough=False)["maybe"])
    assert ("If Jaylen Brown sits: Jaylen Brown has missed 2 games this season, too few to say who takes those "
            "shots.") in text, text
    text, _keys = _report(_research(n_out=0, enough=False)["maybe"])
    assert ("If Jaylen Brown sits: Jaylen Brown has not missed a game this season, so who takes those shots is "
            "still to be seen.") in text, text
    text, keys = _report({})
    assert "If " not in text.split("WHAT THE ABSENCES CHANGE")[-1].split("\n\n")[0], text


def test_the_build_measures_and_hands_it_on():
    src = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert "maybe = maybes(hist, injuries, args.date)" in src
    assert "_maybe[_t] = {" in src and "maybe=_maybe" in src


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
