"""No over on the first men of an NFL club already in the playoffs, in its last game (engine/stakes, 28 December 2026).

The owner: "it needs to realize what teams have clinched ... know that starters are going to be rested ... keep that in
mind with our bets as well". Over 11 seasons those men went over 11.9 points less often in that week. What these hold:

  * "in" is proved: over every way a made-up conference can finish, with every tie going against it, a club called in is
    in, and one not called in can still miss;
  * the first man of a position is who is given most of late, and whoever steps in when he is ruled out;
  * the rule is about the last game alone, the clubs in alone, the first men alone, their overs alone; a touchdown of
    theirs only where the place is settled or the coach has said they sit;
  * the Edge board, the Most Likely board, the reports' tickets and picks, SGPX and the Over/Under page all keep it.

    python3 tests/test_no_over_on_the_stars_of_a_team_already_in_in_its_last_game.py
"""
from __future__ import annotations

import itertools
import json
import os
import random
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gameparlays as GP                             # noqa: E402
from engine import likely as L                                   # noqa: E402
from engine import restwatch as RW                               # noqa: E402
from engine import stakes as K                                   # noqa: E402

DIVS = {f"{c}{d}{i}": (c, d) for c in "AN" for d in "ESWX" for i in range(4)}


def _misses(points: dict, club: str) -> bool:
    """Is ``club`` out of its conference's seven places with every tie going against it?"""
    conf = [t for t in points if DIVS[t][0] == DIVS[club][0]]
    better = sorted(conf, key=lambda t: (-points[t], t == club))
    champs = {}
    for t in better:
        champs.setdefault(DIVS[t], t)
    wild = [t for t in better if t not in champs.values()][:3]
    return club not in champs.values() and club not in wild


def test_in_is_proved_and_nothing_proved_is_missed():
    rng, called, open_ = random.Random(18), 0, 0
    for _ in range(400):
        teams = {}
        for t in DIVS:
            now, left = rng.randint(10, 26), rng.randint(0, 2)
            teams[t] = {"played": 17 - left, "pts": now, "max_pts": now + 2 * left}
        sure = K.certain(teams, DIVS)
        club = rng.choice([t for t in DIVS if DIVS[t][0] == "A"])
        near = [t for t in DIVS if t != club and DIVS[t][0] == "A" and teams[t]["max_pts"] >= teams[club]["pts"]]
        ways = itertools.product((0, 1), repeat=len(near)) if len(near) <= 9 else [(1,) * len(near)]
        missed = False
        for way in ways:
            pts = {t: s["pts"] for t, s in teams.items()}
            pts.update({t: teams[t]["max_pts"] for t, w in zip(near, way) if w})
            missed = missed or _misses(pts, club)
        assert (club in sure) == (not missed), (club, sure.get(club), missed)
        called, open_ = called + (club in sure), open_ + missed
        if sure.get(club) == "division":
            assert not [t for t in near if DIVS[t] == DIVS[club]]
    assert called > 60 and open_ > 60, (called, open_)


def _logs(rows) -> sqlite3.Connection:
    from engine import db
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(db.SCHEMA)
    conn.executemany("INSERT INTO player_game_logs (sport, season, period, game_id, player, team, opponent, position, "
                     "home, market, value) VALUES ('nfl', 2026, ?, ?, ?, ?, 'X', ?, 1, ?, ?)",
                     [(f"{w:03d}", f"{t}-{w}", who, t, pos, m, v) for who, t, pos, m, v, weeks in rows for w in weeks])
    return conn


LATE = range(9, 18)
ROSTER = [("Josh Starter", "BUF", "QB", "pass_att", 33, LATE), ("Second String", "BUF", "QB", "pass_att", 4, LATE),
          ("Jim Lead", "BUF", "RB", "carries", 15, LATE), ("Jim Lead", "BUF", "RB", "targets", 1, LATE),
          ("Pass Catcher", "BUF", "RB", "carries", 6, LATE), ("Pass Catcher", "BUF", "RB", "targets", 7, LATE),
          ("Early Star", "BUF", "WR", "targets", 11, range(1, 11)), ("Wide One", "BUF", "WR", "targets", 8, LATE),
          ("Wide Two", "BUF", "WR", "targets", 6, LATE), ("New Man", "BUF", "WR", "targets", 12, range(15, 18)),
          ("Tight One", "BUF", "TE", "targets", 5, LATE), ("Tight One", "NYJ", "TE", "targets", 9, LATE)]


def test_the_first_man_is_who_is_given_most_of_late():
    conn = _logs(ROSTER)
    first = K.first_men(conn, 2026, ["BUF"])["BUF"]
    assert first == {K._name(n): p for n, p in (("Josh Starter", "QB"), ("Jim Lead", "RB"), ("Wide One", "WR"),
                                                ("Tight One", "TE"))}, first
    stood_in = K.first_men(conn, 2026, ["BUF"], out=["Josh Starter", "Jim Lead"])["BUF"]
    assert stood_in[K._name("Second String")] == "QB" and stood_in[K._name("Pass Catcher")] == "RB"


TEAMS = {"BUF": {"remaining": 1}, "MIA": {"remaining": 1}, "DEN": {"remaining": 2}, "KC": {"remaining": 0}}


def _final(**kw):
    rows = ROSTER + [(f"{t} Passer", t, "QB", "pass_att", 30, LATE) for t in ("MIA", "DEN", "KC")]
    return K.final_week(_logs(rows), 2026, TEAMS, {"BUF": "division", "DEN": "berth", "KC": "berth"}, **kw)


def test_the_last_game_alone_and_the_clubs_in_alone():
    got = _final()
    assert sorted(got) == ["BUF"] and got["BUF"]["why"] == "division" and got["BUF"]["settled"] is False, got
    assert sorted(got["BUF"]["names"]) == ["Jim Lead", "Josh Starter", "Tight One", "Wide One"], "as printed, for the headlines"
    assert _final(race={"BUF": {"seed": 1}})["BUF"]["settled"] is True
    assert _final(race={"BUF": {"seed": None, "in": True}})["BUF"]["settled"] is False
    assert _final(announced=["BUF"])["BUF"]["settled"] is True


def _bet(who, market="rec_yds", side="Over", team="BUF", **kw):
    return dict({"player": who, "team": team, "opponent": "NYJ", "market": market, "market_label": market, "side": side,
                 "line": 40.5, "odds": -140, "book": "DraftKings", "model_prob": .66, "hit_prob": .66,
                 "implied_prob": .58, "fair_prob": .57, "game_date": "2099-01-10", "has_market": True,
                 "reasons": ["x"]}, **kw)


def test_their_overs_alone_and_a_touchdown_only_where_the_place_is_settled():
    final, settled = _final(), _final(announced=["BUF"])
    assert "BUF has won its division" in K.no_over(final, _bet("Wide One"))
    for free in (_bet("Wide One", side="UNDER"), _bet("Wide Two"), _bet("Pass Catcher", "rush_yds"),
                 _bet("MIA Passer", "pass_yds", team="MIA"), _bet("Tight One", team="NYJ"),
                 _bet("Jim Lead", "anytime_td", "Yes")):
        assert K.no_over(final, free) == "", free
    assert K.no_over(settled, _bet("Jim Lead", "anytime_td", "Yes"))
    assert K.no_over(settled, _bet("Pass Catcher", "anytime_td", "Yes")) == ""


def test_every_list_keeps_it():
    final = _final()
    rows = [_bet("Wide One", recommended=True, grade="A"), _bet("Wide Two", recommended=True, grade="A"),
            _bet("Josh Starter", "pass_yds", "Under", recommended=True, grade="B", line=240.5)]
    assert K.hold(rows, final) == 1
    assert rows[0]["recommended"] is False and rows[0]["grade"] == "Pass" and "last game" in rows[0]["reasons"][0]
    assert rows[1]["recommended"] and "no_over" not in rows[1] and rows[2]["recommended"] and rows[2]["no_over"]
    # The Most Likely board: his over is refused by name, his under is not refused for this.
    census: dict = {}
    assert L.from_prop(rows[0], lambda m: True, fits={}, census=census) is None and census == {L.LAST_WEEK: 1}, census
    assert L.from_prop(dict(rows[0], no_over=""), lambda m: True, fits={}), "without the rule he is on it"
    census = {}
    L.from_prop(dict(_bet("Wide One", side="UNDER"), no_over="x"), lambda m: True, fits={}, census=census)
    assert L.LAST_WEEK not in census, census
    # The tickets, and so the report's picks and SGPX.
    board = {"sport": "nfl", "date": "2099-01-10", "games": [{"home": "BUF", "away": "NYJ", "date": "2099-01-10"}],
             "most_likely": [_bet(n) for n in ("Wide One", "Wide Two", "Tight One")] + [_bet("Jim Lead", "anytime_td")],
             "playoff_picture": {"teams": {}, "final_week": final}}

    def riders(b, get=GP.legs_for):
        return sorted(l["player"] for l in get(b, "nfl", floor=0.0)
                      if l["market"] != "anytime_td" or get is GP.scorer_legs)
    assert riders(board) == ["Wide Two"], riders(board)
    assert riders(dict(board, playoff_picture={})) == ["Tight One", "Wide One", "Wide Two"]
    assert riders(board, GP.scorer_legs) == ["Jim Lead"]
    assert riders(dict(board, playoff_picture={"final_week": _final(announced=["BUF"])}), GP.scorer_legs) == []
    why = GP._picks_census(board, "nfl", board["games"][0], [_bet("Wide One", side="OVER")])
    assert why == {"last_week": 1}, why
    os.environ[K.ENV] = "off"
    try:
        assert riders(board) == ["Tight One", "Wide One", "Wide Two"] and _final() == {}
    finally:
        os.environ.pop(K.ENV)


def test_a_read_on_him_names_no_over_to_take():
    """29 December 2026: a made-up week 18 had the report say a man "may be rested", at 86%, and under it "Matchup pick:
    Over 30.5 receiving yards, take it at -182 or better". The pick had left the matchup picks and stayed on his card."""
    from engine import gamereport as GR
    def scan():
        return {"NYJ@BUF": {"players": [{"player": n, "team": "BUF", "read": "shine", "matchup_pick": dict(
            _bet(n, side=side), model_prob=.66)} for n, side in (("Wide One", "OVER"), ("Wide Two", "OVER"),
                                                                 ("Tight One", "UNDER"))]}}
    got = scan()
    assert K.reads(got, _final()) == 1
    one, two, under = got["NYJ@BUF"]["players"]
    assert "matchup_pick" not in one and two["matchup_pick"] and under["matchup_pick"]
    said = GR.read_pick(one)
    assert said.startswith("No pick: BUF has won its division") and "take it at" not in said, said
    assert "take it at" in GR.read_pick(two)
    for none in ({}, None):
        still = scan()
        assert K.reads(still, none) == 0 and still == scan()
    assert K.reads(None, _final()) == 0 and K.reads({"x": None, "y": {"players": None}}, _final()) == 0
    src = (ROOT / "engine" / "pipeline.py").read_text(encoding="utf-8")
    assert src.index("_match_picks(_games") < src.index('_stakes.reads(_partial.get("scan_reads"), _final)')


def test_the_over_under_page_keeps_his_under_alone():
    from engine import overunder as OU
    seen = []
    was = OU.judge
    OU.judge = lambda sigs, sides: seen.append(sides) or was(sigs, sides)
    try:
        g = {"home": "BUF", "away": "NYJ", "date": "2099-01-10", "kickoff": "1:00 PM"}
        board = {"date": "2099-01-10", "games": [g],
                 "recommendations": [_bet("Wide One", no_over="x"), _bet("Wide Two")]}
        OU.league(board, "nfl")
    finally:
        OU.judge = was
    assert seen == [("under",), ("over", "under")], seen


def test_the_picture_names_a_place_won_and_takes_the_race_pages_proofs():
    T = __import__("test_restwatch")
    conn, none = T._season(), T._rest([])
    page = Path(tempfile.mkdtemp()) / "nfl_race.json"
    page.write_text(json.dumps({"season": 2026, "settled": {"BUF": {"in": True}, "BAL": {"in": True, "division": True},
                                                            "MIA": {"out": True}}}), encoding="utf-8")
    plain = RW.picture(conn, 2026, none, race_path=page.with_name("absent.json"))["teams"]
    read = RW.picture(conn, 2026, none, race_path=page)["teams"]
    assert plain["BUF"]["status"] == "in the hunt" and read["BUF"]["status"] == "clinched a playoff place"
    assert read["BUF"]["risk"] == "" and read["BAL"]["status"] == "clinched the division", "not its last game yet"
    assert read["MIA"]["status"] == "eliminated" and read["KC"]["status"] == "clinched the division"
    page.write_text(json.dumps({"season": 2025, "settled": {"BUF": {"in": True}}}), encoding="utf-8")
    assert RW.picture(conn, 2026, none, race_path=page)["teams"]["BUF"]["status"] == "in the hunt", "last season's page"


def test_the_football_build_reads_the_picture_before_it_chooses():
    src = (ROOT / "engine" / "pipeline.py").read_text(encoding="utf-8")
    first = src.index("_stakes.hold(results, _final)")
    assert src.index("pic = _playoff_picture(slate)") < first < src.index("recommended = [r for r in results if r[")
    assert first < src.index("_likely = _likely_board(results, ls, ls_watch")
    assert "_stakes.clear(ls, _final), _stakes.clear(ls_watch, _final)" in src and '_m["td"], _m["props"] = ' in src


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
    print(f"{len(fns)} tests passed.")
