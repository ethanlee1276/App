"""The NBA's SGPX windows are all up before the night's first tip, and stay as drawn (engine/sgpx, 16 December 2026).

The owner: "nba games sgpx are not posting due too there being games at 7,7:30,8,8:30 so it's creating a weird gap
for sgpx too be posted to fix that so sgpx can be ready before the 7pm games start". That night's slate tipped at
7:00 (five games), 7:30 (two), 8:00 (four), 8:30 and 9:30 ET. Replayed through engine/sgpx.attach build by build
before this change, the 7 PM window (seven games) posted at 6:05, the 8 PM window (five) only at 7:45, after the
first tips, and once the 7 PM games tipped the windows were drawn again from the games left: a 7:30 window of the
7:30 and 8 PM games posted at 7:05, those legs a second time, and the day's tickets with it. What these hold:

  * before then the 8 PM window says it posts with the 7 PM window's; at 6:05 PM both windows have posted: the 8 PM window's games still to post give their legs as built, each
    marked and its ticket saying it was picked before that game posted its own;
  * after the 7 PM tips no window is drawn again: the posted windows are the only ones, and no new one posts;
  * that holds in a league whose later windows wait for their own games (college basketball): no window is drawn
    again after a tip, and its later window waits;
  * with QB_SGPX_EARLY off the NBA's later window waits for its own games, as before.

    python3 tests/test_the_nbas_sgpx_are_all_up_before_the_first_tip.py
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gameparlays as GP, sgpx as S                   # noqa: E402

UTC = dt.timezone.utc
#: The night's tips (UTC), the clubs as fixtures: five at 7:00 ET, two at 7:30, four at 8:00, one at 8:30 and 9:30.
SLATE = [("A1", "H1", "00:00"), ("A2", "H2", "00:00"), ("A3", "H3", "00:00"), ("A4", "H4", "00:00"),
         ("A5", "H5", "00:00"), ("A6", "H6", "00:30"), ("A7", "H7", "00:30"), ("A8", "H8", "01:00"),
         ("A9", "H9", "01:00"), ("B1", "J1", "01:00"), ("B2", "J2", "01:00"), ("B3", "J3", "01:30"),
         ("B4", "J4", "02:30")]
MARKETS = ("points", "rebounds", "assists", "threes", "pra")


def _leg(player, team, home, away, market, p):
    return {"player": player, "team": team, "home": home, "away": away, "market": market, "side": "Over",
            "line": 4.5, "odds": -150, "book": "DraftKings", "p": p, "position": "G", "game_date": "2030-12-16"}


def _game(away, home, tip, i):
    # Each game's legs a little apart, every game with strong ones, so tickets come from every window.
    legs = [_leg(f"{home} P{j}", home, home, away, MARKETS[j], round(0.80 - 0.003 * i - 0.04 * j, 4))
            for j in range(5)]
    return {"away": away, "home": home, "kickoff": f"2030-12-17T{tip}Z", "threes": [{"legs": legs[:3]}],
            "twos": [{"legs": legs[3:5]}], "scorers": []}


def _pair(sport, legs, game, memo=None):
    j = 0.9
    for leg in legs:
        j *= float(leg["p"])
    return {"joint": round(j, 4), "links": []}


def _et(h, m):
    return dt.datetime(2030, 12, 16, 5, 0, tzinfo=UTC) + dt.timedelta(hours=h, minutes=m)


def _build(sport, out, now, slate=SLATE):
    """One build as the board leaves it: a started game dropped from the game parlays, a game still to post held
    (its lists emptied, its legs as built set aside, gameparlays.hold_until_post)."""
    games = [_game(a, h, t, i) for i, (a, h, t) in enumerate(slate)]
    held, live = {}, []
    for g in games:
        if GP.game_start(g) <= now:
            continue
        GP.hold_until_post(g, sport, now=now, stash=held)
        live.append(g)
    res = {"date": "2030-12-16",
           "games": [{"away": g["away"], "home": g["home"], "kickoff": g["kickoff"]} for g in games],
           "game_parlays": {"sport": sport, "games": live}, GP.HELD_KEY: held}
    S.attach(res, sport, out=out, now=now)
    return res["sgpx"]["slots"]


def _out():
    out = Path(tempfile.mkdtemp()) / "web" / "data" / "nba.json"
    out.parent.mkdir(parents=True)
    return out


def _windows(entries):
    return {e["key"]: e for e in entries if not e.get("day")}


def _legs(e):
    return [leg for k in S.KINDS for t in e.get(k) or [] for leg in t["legs"]]


def test_both_windows_post_before_the_first_tip():
    out = _out()
    for h, m in ((17, 0), (17, 45)):
        waiting = _build("nba", out, _et(h, m))
        assert not any(e.get("posted_at") for e in waiting), (h, m)
    note = _windows(waiting)["2030-12-17T01:00Z"]["post_note"]
    assert note.startswith("These SGPX parlays post with the Mon 7:00 PM ET window's"), note
    w = _windows(_build("nba", out, _et(18, 5)))
    assert sorted(w) == ["2030-12-17T00:00Z", "2030-12-17T01:00Z"], sorted(w)
    # Not one of the 8 PM window's games has posted at 6:05, so it has no ticket yet (the owner, 25 December 2026:
    # engine/sgpx NOTHING BEFORE A REPORT); its 8:00 games post at 6:30, still before the first tip.
    assert not w["2030-12-17T01:00Z"].get("posted_at"), w["2030-12-17T01:00Z"]
    assert w["2030-12-17T01:00Z"]["post_note"].startswith("These SGPX parlays post once one of these games has posted")
    w = _windows(_build("nba", out, _et(18, 35)))
    late = w["2030-12-17T01:00Z"]
    assert late.get("posted_at") == "2030-12-16T23:35:00Z", late.get("posted_at")
    assert all(late.get(k) for k in ("props", "props2")), late
    for t in late["props"] + late["props2"]:
        assert not all(leg.get("sgpx_early") for leg in t["legs"]), t["legs"]
    for t in [t for t in late["props"] + late["props2"] if any(leg.get("sgpx_early") for leg in t["legs"])]:
        assert t["caveats"][0].startswith("Picked before ") and "posted" in t["caveats"][0], t["caveats"]
    first = w["2030-12-17T00:00Z"]
    assert not any(leg.get("sgpx_early") for leg in _legs(first)), "the 7 PM window's games had posted"


def test_no_window_is_drawn_again_after_the_tips():
    out = _out()
    posted = _windows(_build("nba", out, _et(18, 35)))
    for h, m in ((19, 5), (19, 20), (19, 45)):
        w = _windows(_build("nba", out, _et(h, m)))
        assert sorted(w) == sorted(posted), (h, m, sorted(w))
        for k in w:
            assert w[k]["posted_at"] == posted[k]["posted_at"], (h, m, k)


def test_a_league_without_early_windows_draws_none_again_and_waits():
    out = _out()
    slate = [("A1", "H1", "00:00"), ("A2", "H2", "00:00"), ("A6", "H6", "00:30"), ("A7", "H7", "00:30"),
             ("A8", "H8", "01:00"), ("A9", "H9", "01:00"), ("B3", "J3", "01:30")]
    w = _windows(_build("cbb", out, _et(18, 5), slate))
    assert w["2030-12-17T00:00Z"].get("posted_at"), w
    assert not w["2030-12-17T01:00Z"].get("posted_at"), "college basketball's 8 PM window waits for its games"
    w = _windows(_build("cbb", out, _et(19, 5), slate))
    assert "2030-12-17T00:30Z" not in w, sorted(w)
    assert sorted(w) == ["2030-12-17T00:00Z", "2030-12-17T01:00Z"], sorted(w)


def test_the_switch_off_waits_as_before():
    out = _out()
    os.environ[S.EARLY_ENV] = "off"
    try:
        w = _windows(_build("nba", out, _et(18, 5)))
    finally:
        os.environ.pop(S.EARLY_ENV, None)
    assert w["2030-12-17T00:00Z"].get("posted_at")
    assert not w["2030-12-17T01:00Z"].get("posted_at"), w["2030-12-17T01:00Z"]


if __name__ == "__main__":
    os.environ["QB_SGPX"] = "on"
    was = GP.ticket
    GP.ticket = _pair
    try:
        fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
        for fn in fns:
            fn()
            print(f"ok {fn.__name__}")
    finally:
        GP.ticket = was
    print(f"{len(fns)} tests passed.")
