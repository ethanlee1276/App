"""An SGPX window posts before its first kickoff, even if a later game in it is still waiting (step AIU, 28 November 2026).

Rivalry Saturday, read off the live heartbeat: the noon window held nine noon games, Illinois at Northwestern at 12:30
and LSU at Arkansas at 12:45 (a window takes every game kicking off within 45 minutes of its first). A college game
between two schools that file waits for their game-day availability reports, at the latest until 50 minutes before
its own kickoff, which for the 12:45 game was five minutes before the noon games started; and a window posts only once
every game in it has posted, before its first kickoff. It posted at 11:30 ET because the SEC's reports came in early;
a build after noon would have left the window, and the day's tickets that post with it, never posted. What these hold:

  * until the last call (20 minutes before the first kickoff) a window with a game still to post waits, as before;
  * at the last call it posts from the games that have posted, two or more, and names the one it left out; that
    game's legs are in none of its tickets, and the report's lead says so;
  * with fewer than two posted games it still waits; after its first kickoff nothing posts, as before;
  * the day's tickets post at the last call too, the waiting game's legs read as a later game's are: as built,
    marked early, and the ticket says so.

    python3 tests/test_a_window_posts_before_its_first_kickoff.py
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gameparlays as GP, sgpx as S                   # noqa: E402

UTC = dt.timezone.utc
#: A Saturday still to come (fixture players and lines, not real ones).
SAT = "2030-11-23"


class T:
    """The helpers tests/test_sgpx_joins_the_best_picks_across_games.py builds its slates with, the college ones."""

    @staticmethod
    def _cfb_leg(player, team, home, away, market, p, odds=-150, line=0.5, side="Over", pos="WR"):
        return {"player": player, "team": team, "home": home, "away": away, "market": market, "side": side,
                "line": line, "odds": odds, "book": "DraftKings", "p": p, "position": pos, "game_date": SAT,
                "why": [f"{player}'s case"]}

    @staticmethod
    def _cfb_game(away, home, kickoff, props, tds, **kw):
        """A game's posted entry, as engine/gameparlays leaves it: its tickets' legs are what SGPX reads."""
        return dict({"away": away, "home": home, "kickoff": kickoff, "date": SAT,
                     "threes": [{"legs": props[:3]}], "twos": [{"legs": props[3:5]}] if len(props) > 3 else [],
                     "scorers": [{"legs": tds}]}, **kw)

    @staticmethod
    def _stub_pairs():
        """Two legs of one game counted as 0.9 of their product, so the arithmetic is the test's own."""
        was = GP.ticket

        def pair(sport, legs, game, memo=None):
            j = 0.9
            for leg in legs:
                j *= float(leg["p"])
            return {"joint": round(j, 4), "links": [f"{legs[0]['player']} and {legs[1]['player']}: one game"]}
        GP.ticket = pair
        return was

    @staticmethod
    def _public(root):
        out = Path(root) / "web" / "data" / "recommendations.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        return out


def _slate(waiting=True):
    """Two noon games that posted, a 12:45 one still waiting on its reports, and a 3:30 one (so the day has two
    windows)."""
    osu = T._cfb_game("MICH", "OSU", "12:00",
                      [T._cfb_leg("Jeremiah Smith", "OSU", "OSU", "MICH", "receptions", 0.77),
                       T._cfb_leg("Carnell Tate", "OSU", "OSU", "MICH", "rec_yds", 0.64, line=49.5)],
                      [T._cfb_leg("Jeremiah Smith", "OSU", "OSU", "MICH", "anytime_td", 0.52, 110, side="Yes"),
                       T._cfb_leg("Bo Jackson", "OSU", "OSU", "MICH", "anytime_td", 0.49, 120, side="Yes", pos="RB")])
    uk = T._cfb_game("LOU", "UK", "12:00",
                     [T._cfb_leg("Dane Key", "UK", "UK", "LOU", "receptions", 0.71)],
                     [T._cfb_leg("Dane Key", "UK", "UK", "LOU", "anytime_td", 0.47, 125, side="Yes")])
    ark = T._cfb_game("LSU", "ARK", "12:45",
                      [T._cfb_leg("Aaron Anderson", "LSU", "ARK", "LSU", "receptions", 0.79)],
                      [T._cfb_leg("Caden Durham", "LSU", "ARK", "LSU", "anytime_td", 0.58, -110, side="Yes", pos="RB")],
                      **({"post_at": "2030-11-23T17:55:00Z"} if waiting else {}))
    bama = T._cfb_game("AUB", "ALA", "15:30",
                       [T._cfb_leg("Ryan Williams", "ALA", "ALA", "AUB", "receptions", 0.74)],
                       [T._cfb_leg("Ryan Williams", "ALA", "ALA", "AUB", "anytime_td", 0.5, 120, side="Yes")],
                       post_at="2030-11-23T19:00:00Z")
    return [osu, uk, ark, bama]


def _result(games):
    r = {"date": SAT, "games": [{"away": g["away"], "home": g["home"], "kickoff": g["kickoff"], "date": SAT}
                                for g in games],
         "game_parlays": {"sport": "cfb", "games": games}}
    # The waiting games' tickets as each would post them now (gameparlays.HELD_KEY).
    held = {f"{x['away']}@{x['home']}": x for x in _slate()}
    r[GP.HELD_KEY] = {k: {"threes": held[k]["threes"], "scorers": held[k]["scorers"]}
                      for k in ("LSU@ARK", "AUB@ALA") if any(f"{g['away']}@{g['home']}" == k and g.get("post_at")
                                                             for g in games)}
    return r


def _noon(entries):
    return next(e for e in entries if not e.get("day") and e["key"] == "2030-11-23T17:00Z")


def test_the_noon_window_takes_the_1245_game():
    ss = S.slots(_slate())
    assert [[f"{x['away']}@{x['home']}" for x in s["games"]] for s in ss] == [
        ["MICH@OSU", "LOU@UK", "LSU@ARK"], ["AUB@ALA"]], "a game 45 minutes after the first shares its window"
    assert S.LAST_CALL_MIN == 20


def test_before_the_last_call_it_waits_as_before():
    was = T._stub_pairs()
    try:
        r = _result(_slate())
        S.attach(r, "cfb", None, now=dt.datetime(2030, 11, 23, 16, 30, tzinfo=UTC))    # 11:30 AM ET
        noon = _noon(r["sgpx"]["slots"])
        assert "post_note" in noon and "props" not in noon and "all 3 games" in noon["post_note"], noon
        day = next(e for e in r["sgpx"]["slots"] if e.get("day"))
        assert "post_note" in day and "props" not in day
    finally:
        GP.ticket = was


def test_at_the_last_call_it_posts_from_the_games_that_posted():
    was = T._stub_pairs()
    try:
        root = tempfile.mkdtemp()
        out = T._public(root)
        r = _result(_slate())
        S.attach(r, "cfb", out, now=dt.datetime(2030, 11, 23, 16, 45, tzinfo=UTC))     # 11:45 AM ET
        noon = _noon(r["sgpx"]["slots"])
        assert noon["posted"] and noon["posted_at"] == "2030-11-23T16:45:00Z", noon
        assert noon["games"] == ["MICH@OSU", "LOU@UK"] and noon["left_out"] == ["LSU@ARK"]
        for k in S.KINDS:
            assert noon[k], k
            assert all(leg["sgpx_game"] != "LSU@ARK" for t in noon[k] for leg in t["legs"]), \
                "the waiting game's legs are in none of its tickets"
        kept = json.loads((Path(root) / "data" / "built" / "sgpx_cfb.json").read_text(encoding="utf-8"))
        assert "2030-11-23T17:00Z" in kept["slots"], "kept as posted"
        lead = S.section([noon])["blocks"][0]["text"]
        assert lead.endswith("LSU at ARK had not posted its own picks by 20 minutes before the first kickoff, "
                             "so it is not in these."), lead
        assert "(MICH at OSU, LOU at UK)" in lead, "the games in it, as each leg names its game"
        # The day's tickets post then too: the waiting game's legs as built, marked early, the ticket saying so.
        day = next(e for e in r["sgpx"]["slots"] if e.get("day"))
        assert day["posted"] and any(day[k] for k in S.KINDS)
        early = [leg for k in S.KINDS for t in day[k] for leg in t["legs"] if leg.get("sgpx_early")]
        assert {leg["sgpx_game"] for leg in early} <= {"LSU@ARK", "AUB@ALA"}
        for k in S.KINDS:
            for t in day[k]:
                if any(leg.get("sgpx_game") == "LSU@ARK" for leg in t["legs"]):
                    assert any(leg.get("sgpx_early") for leg in t["legs"] if leg["sgpx_game"] == "LSU@ARK")
                    assert t["caveats"][0].startswith("Picked before ") and "LSU at ARK" in t["caveats"][0], t["caveats"]
        # The next build: kept as posted, even once the 12:45 game posts.
        r2 = _result(_slate(waiting=False))
        S.attach(r2, "cfb", out, now=dt.datetime(2030, 11, 23, 16, 55, tzinfo=UTC))
        again = _noon(r2["sgpx"]["slots"])
        assert again["left_out"] == ["LSU@ARK"] and again["games"] == ["MICH@OSU", "LOU@UK"]
    finally:
        GP.ticket = was


def test_a_window_whose_games_all_posted_reads_as_before():
    was = T._stub_pairs()
    try:
        r = _result(_slate(waiting=False))
        S.attach(r, "cfb", None, now=dt.datetime(2030, 11, 23, 16, 30, tzinfo=UTC))
        noon = _noon(r["sgpx"]["slots"])
        assert noon["posted"] and "left_out" not in noon and noon["games"] == ["MICH@OSU", "LOU@UK", "LSU@ARK"]
        assert not S.section([noon])["blocks"][0]["text"].endswith("so it is not in these."), "nothing to say"
    finally:
        GP.ticket = was


def test_too_few_posted_games_still_wait_and_a_started_window_never_posts():
    was = T._stub_pairs()
    try:
        games = _slate()
        games[1]["post_at"] = "2030-11-23T15:30:00Z"                 # the UK game waiting too: one posted
        r = _result(games)
        S.attach(r, "cfb", None, now=dt.datetime(2030, 11, 23, 16, 50, tzinfo=UTC))
        noon = _noon(r["sgpx"]["slots"])
        assert "post_note" in noon and "props" not in noon, "two posted games at least"
        r2 = _result(_slate())
        S.attach(r2, "cfb", None, now=dt.datetime(2030, 11, 23, 17, 5, tzinfo=UTC))
        assert all(e["key"] != "2030-11-23T17:00Z" for e in r2["sgpx"]["slots"] if not e.get("day")), \
            "after its first kickoff, nothing posts"
    finally:
        GP.ticket = was


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
