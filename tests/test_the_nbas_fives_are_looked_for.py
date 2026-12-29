"""Tonight's starting fives (engine/nbafives): looked for before the tip, kept, and read by nothing.

These hold:

  * off is the default, and nothing asks for a page then;
  * only a game that tips within the window is asked about, no more than once in four minutes;
  * a five is five men the page itself marks as starting, wherever the page lists them; four men are no five;
  * the first and the last five are kept with their times, a page that fails is counted and costs nothing;
  * the early page never lands under the box score's own name in the cache;
  * what was kept is set against who started.

Run directly: `python3 tests/test_the_nbas_fives_are_looked_for.py`
"""
import datetime as dt
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import feedstate, nbafives as F                  # noqa: E402

TIP = dt.datetime(2030, 1, 10, 0, 30, tzinfo=dt.timezone.utc).timestamp()
DAY = "2030-01-09"
GAME = {"game_id": "401", "home": "NY", "away": "IND", "kickoff": "2030-01-10T00:30Z"}


def _page(five=5, away=5):
    def club(abbr, n):
        return {"team": {"abbreviation": abbr}, "statistics": [{"athletes": [
            {"athlete": {"displayName": f"{abbr} Man {'ABCDEFGHI'[i]}"}, "starter": i < n} for i in range(9)]}]}
    return {"boxscore": {"players": [club("NY", five), club("IND", away)]}, "header": {"id": "401"}}


def _in_a_folder(fn):
    was = os.environ.get(feedstate.ENV_VAR)
    os.environ[feedstate.ENV_VAR] = tempfile.mkdtemp()
    try:
        return fn()
    finally:
        os.environ.pop(feedstate.ENV_VAR)
        if was is not None:
            os.environ[feedstate.ENV_VAR] = was


def test_off_is_the_default_and_the_build_asks_only_when_on():
    was = os.environ.pop(F.ENV, None)
    try:
        assert not F.on()
        os.environ[F.ENV] = "look"
        assert F.on()
    finally:
        os.environ.pop(F.ENV, None)
        if was is not None:
            os.environ[F.ENV] = was
    src = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    at = src.index("_fives.look(args.date)")
    assert "if _fives.on():" in src[at - 200:at]


def test_a_five_is_five_men_the_page_marks():
    got = F.fives(_page())
    assert got == {"NYK": [f"NY Man {c}" for c in "ABCDE"], "IND": [f"IND Man {c}" for c in "ABCDE"]}, got
    assert set(F.fives(_page(away=4))) == {"NYK"} and F.fives(_page(0, 0)) == {}
    assert F.fives({"rosters": [{"team": {"abbreviation": "IND"}, "roster": [
        {"starter": True, "athlete": {"displayName": f"A {i}"}} for i in range(5)]}]}).keys() == {"IND"}
    assert F.fives(None) == {} and F.fives({"players": "x"}) == {}


def test_only_the_window_is_asked_and_not_too_often():
    def go():
        asked = []
        ask = lambda gid: asked.append(gid) or _page(0, 0)               # noqa: E731
        slate = lambda day: [GAME]                                        # noqa: E731
        F.look(DAY, TIP - 80 * 60, slate, ask)
        assert asked == [], "too early"
        F.look(DAY, TIP - 60 * 60, slate, ask)
        F.look(DAY, TIP - 58 * 60, slate, ask)
        assert asked == ["401"], "two minutes on is too soon"
        F.look(DAY, TIP - 50 * 60, slate, ask)
        F.look(DAY, TIP + 60, slate, ask)
        assert asked == ["401"] * 2, "after the tip it is the box score's"
    _in_a_folder(go)


def test_what_is_kept_is_set_against_who_started():
    def go():
        slate = lambda day: [GAME]                                        # noqa: E731

        def broken(_gid):
            raise ValueError("no answer")
        assert F.look(DAY, TIP - 60 * 60, slate, broken) == {"asked": 1, "named": 0, "failed": 1}
        F.look(DAY, TIP - 40 * 60, slate, lambda g: _page(0, 0))
        F.look(DAY, TIP - 30 * 60, slate, lambda g: _page())
        F.look(DAY, TIP - 10 * 60, slate, lambda g: _page())
        r = json.load(open(F.path()))[DAY]["IND@NY"]
        assert r["first"]["NYK"][0] == TIP - 30 * 60 and r["last"]["NYK"][0] == TIP - 10 * 60 and r["failed"] == 1
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE player_game_logs (sport, team, period, player, market, value, position)")
        conn.executemany("INSERT INTO player_game_logs VALUES ('nba','NYK',?,?,'min',30,'S')",
                         [(DAY, f"NY Man {c}") for c in "ABCDH"])
        said = "\n".join(F.read(conn))
        assert "3 pages read, 1 could not be read; a five was named before the tip for 2 of 2 clubs" in said, said
        assert "30 minutes before" in said and "4 of 5 men right" in said, said
    _in_a_folder(go)
    assert _in_a_folder(lambda: F.read(None)) == ["no look kept yet"]


def test_the_early_page_has_a_name_of_its_own():
    from engine.sources import fetch
    seen, real = [], fetch.fetch_text
    fetch.fetch_text = lambda url, name, **k: seen.append((url, name)) or "{}"
    try:
        F._page("401")
    finally:
        fetch.fetch_text = real
    assert "summary?event=401" in seen[0][0] and seen[0][1] != "espn_nba_box_401.json", seen


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, f in tests:
        try:
            f()
            print(f"  ok  {name}")
        except Exception as exc:                                    # noqa: BLE001
            fails += 1
            print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed." if not fails else f"\n{fails} failed.")
    sys.exit(1 if fails else 0)
