"""An NBA parlay leg needs the box scores behind it at its price (engine/nba/secondlook, 28 December 2026).

The owner: "NBA has been struggling, it feels like". Of the NBA legs our parlays rode from 14 October to 27 December, the
1,430 that neither of two box-score numbers backed at their price lost 134.7 units; the 1,131 one or both backed made
20.3. What these hold:

  * the look's numbers are the ones that were measured, to the sixth decimal, on a made-up league;
  * it reads the stored box scores as the build keeps them: both spellings of a club, the days before tonight only, no
    All-Star side, and no season whose rows lack the shots;
  * the injury report moves a man's minutes the way it should, and with no report everybody who missed the last game is
    taken as out;
  * a bet no number backs rides no NBA parlay; other leagues, a man it does not know and the look off are as before;
  * the numbers never leave the server.

    python3 tests/test_an_nba_leg_needs_the_box_scores_behind_it.py
"""
from __future__ import annotations

import datetime as dt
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
from engine.nba import secondlook as S                           # noqa: E402

CLUBS = [("BOS", "NYK"), ("LAL", "DEN"), ("MIA", "ORL")]
TONIGHT = dt.date(2026, 12, 19)


def _day(rng, i):
    """One made-up night: three games, nine men a side. BOS's star misses the last four, LAL's second man seven."""
    out = []
    for a, b in CLUBS if i % 2 else [(b, a) for a, b in CLUBS]:
        men = []
        for t in (a, b):
            for j in range(9):
                if (t == "BOS" and j == 0 and i >= 20) or (t == "LAL" and j == 1 and 15 <= i < 22):
                    continue
                up = j < 5
                men.append({"id": f"{t.lower()} {j}", "team": t, "starter": up,
                            "min": float(rng.randint(26, 38) if up else rng.randint(8, 22)),
                            **{k: float(rng.randint(*r)) for k, r in (
                                ("pts", (2, 28)), ("reb", (0, 12)), ("ast", (0, 9)), ("stl", (0, 3)), ("blk", (0, 2)),
                                ("fg3m", (0, 4)), ("fga", (3, 20)), ("fg3a", (1, 9)), ("fta", (0, 8)), ("oreb", (0, 3)),
                                ("tov", (0, 4)))}})
        g = {"teams": {}, "men": men}
        for t, home in ((a, True), (b, False)):
            g["teams"][t] = {"home": home, "score": sum(m["pts"] for m in men if m["team"] == t)}
        out.append(g)
    return out


def _league():
    """[(season, date, games)]: 12 nights of last season, 24 of this one, the last two days before TONIGHT."""
    rng = random.Random(28)
    return ([(2025, dt.date(2025, 11, 1) + dt.timedelta(days=2 * i), _day(rng, i)) for i in range(12)]
            + [(2026, dt.date(2026, 11, 1) + dt.timedelta(days=2 * i), _day(rng, i)) for i in range(24)])


def _walked():
    look, season = S.Look(), None
    for se, d, games in _league():
        if se != season:
            look.season(se)
            season = se
        look.add_day(d, games)
    return look


#: The study's own code on this league (the walk behind the numbers in the module's docstring).
MEASURED = {
    ("bos 1", "BOS", "NYK", True): {"min": 31.86216, "pts": 14.740756, "reb": 6.5016, "ast": 4.885474, "stl": 1.544569,
                                    "blk": .831557, "fg3m": 1.646892, "pra": 26.12783, "plain_pts": 14.140312,
                                    "plain_reb_ast": 10.97724},
    ("lal 3", "LAL", "DEN", False): {"min": 34.204416, "pts": 15.532738, "reb": 4.906917, "ast": 4.359399,
                                     "stl": 1.216973, "blk": .941188, "fg3m": 1.636242, "pra": 24.799054,
                                     "plain_pts": 15.614629, "plain_reb_ast": 8.920933},
    ("mia 6", "MIA", "ORL", True): {"min": 16.492115, "pts": 17.51599, "reb": 5.372702, "ast": 4.432064,
                                    "stl": 1.243535, "blk": 1.193833, "fg3m": 2.445498, "pra": 27.320756,
                                    "plain_pts": 15.533931, "plain_reb_ast": 8.903997},
}


def test_its_numbers_are_the_ones_that_were_measured():
    look = _walked()
    for (man, team, opp, home), want in MEASURED.items():
        got = look.project(man, team, opp, home, TONIGHT)
        for k, v in want.items():
            assert abs(got[k] - v) < 1e-6, (man, k, got[k], v)
    known = look.project("lal 3", "LAL", "DEN", False, TONIGHT, out=set(), opp_out=set(), back=30.)
    assert abs(known["min"] - 33.429516) < 1e-6 and abs(known["pts"] - 15.168708) < 1e-6, "with a man back"
    for mean, stat, side, line, want in ((8.4, "reb", "OVER", 6.5, .68699922), (8.4, "reb", "UNDER", 8.0, .48720446),
                                         (31.2, "pra", "OVER", 24.5, .75323858), (1.1, "stl", "UNDER", 1.5, .70038664)):
        assert abs(S.chance(mean, stat, side, line) - want) < 1e-7, (stat, side)
    assert look.project("nobody", "BOS", "NYK", True, TONIGHT) is None


def _db(rows=None, drop=()):
    """The made-up league in the box's own table, clubs under both spellings, a man who did not play among them."""
    from engine import db
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(db.SCHEMA)
    old = {"NYK": "NY"}
    out = []
    for se, d, games in rows or _league():
        for g in games:
            a, b = list(g["teams"])
            for m in g["men"] + [{"id": f"{a.lower()} sat", "team": a, "starter": False, **{k: 0. for k in S.STORED}}]:
                t, u = m["team"], b if m["team"] == a else a
                spell = (lambda c: old.get(c, c)) if se == 2025 else (lambda c: c)
                out += [("nba", se, d.isoformat(), f"{m['id']}-{d}", m["id"].title(), spell(t), spell(u),
                         "S" if m["starter"] else "B", int(g["teams"][t]["home"]), k, m[k])
                        for k in S.STORED if k not in drop]
    conn.executemany("INSERT INTO player_game_logs (sport, season, period, game_id, player, team, opponent, position,"
                     " home, market, value) VALUES (?,?,?,?,?,?,?,?,?,?,?)", out)
    return conn


GAMES = [{"home": "BOS", "away": "NY"}, {"home": "DEN", "away": "LAL"}]


def test_it_reads_the_stored_box_scores_and_only_the_days_before_tonight():
    conn, look = _db(), _walked()
    got = S.build(conn, TONIGHT.isoformat(), GAMES, {}, injuries_read=False)
    assert "error" not in got, got.get("error")
    assert [r["games"] for r in got["read"]] == [36, 72], got["read"]
    for man, team, opp, home in (("bos 1", "BOS", "NYK", True), ("lal 3", "LAL", "DEN", False)):
        want = look.project(man, team, opp, home, TONIGHT)
        assert got["men"][man]["team"] == team
        for k in S.SPREAD:
            assert got["men"][man][k] == [round(want[k], 3), round(want["plain_" + k], 3)], (man, k)
    assert "mia 6" not in got["men"] and "bos sat" not in got["men"]
    # A night already in the table for tonight or after changes nothing.
    rng = random.Random(1)
    more = _league() + [(2026, TONIGHT, _day(rng, 3)), (2026, TONIGHT + dt.timedelta(days=1), _day(rng, 4))]
    assert S.build(_db(more), TONIGHT.isoformat(), GAMES, {}, injuries_read=False)["men"] == got["men"]


def test_a_season_with_no_shots_stored_and_an_all_star_side_are_not_read():
    days, said = S.season_days(_db(drop=("fga",)), 2026)
    assert days == [] and said["whole"] == 0.
    # …and with neither season readable nothing is said, so nothing is refused.
    bare = S.build(_db(drop=("fga",)), TONIGHT.isoformat(), GAMES, {}, injuries_read=True)
    assert bare["men"] == {} and not S.refuses(bare, {"player": "Bos 1", "market": "pts", "side": "Over", "line": 40.5,
                                                      "odds": -200})
    star = _league()[:12] + [(2026, dt.date(2026, 11, 2), [{
        "teams": {"EAST": {"home": True, "score": 0}, "WEST": {"home": False, "score": 0}},
        "men": [dict(_league()[0][2][0]["men"][0], team=t, id=f"star {t}") for t in ("EAST", "WEST")]}])]
    assert S.season_days(_db(star), 2026)[0] == []


def test_the_injury_report_moves_the_minutes():
    look = _walked()

    def mins(hurt, where=None):
        got = S.tonight(look, TONIGHT, GAMES, hurt, where)
        return {m: got[m]["min"] for m in ("bos 1", "lal 3") if m in got}
    none = mins(None)
    still_out, back = mins({"bos 0"}), mins(set())
    # BOS's star has missed four: named on the report he is out, off it he is back and the others' minutes fall.
    assert still_out["bos 1"] == none["bos 1"], "no report: everybody who missed the last game is taken as out"
    assert back["bos 1"] < still_out["bos 1"] - .2, (back, still_out)
    # Off the report because he plays for another club now: gone, not back.
    assert mins(set(), {"bos 0": "MIA"})["bos 1"] == still_out["bos 1"]
    # A man the report rules out has no number tonight.
    assert "bos 1" not in S.tonight(look, TONIGHT, GAMES, {"bos 1"})


TABLE = {"men": {"star man": {"team": "BOS", "min": 34., "pts": [22., 21.], "reb": [8., 5.]},
                 "role man": {"team": "BOS", "min": 20., "reb": [3., 3.1]}}}


def _bet(who, market, side, line, odds):
    return {"player": who, "market": market, "side": side, "line": line, "odds": odds}


def test_a_vote_is_a_number_at_or_above_what_the_price_needs():
    assert S.votes(TABLE, _bet("Star Man", "pts", "Over", 14.5, -250)) == 2
    assert S.votes(TABLE, _bet("Star Man", "reb", "OVER", 5.5, -200)) == 1, "the fitted number alone"
    assert S.votes(TABLE, _bet("Role Man", "reb", "over", 3.5, -150)) == 0
    # The same bet at a price that needs less is backed.
    assert S.votes(TABLE, _bet("Role Man", "reb", "over", 3.5, 250)) == 2
    for quiet in (_bet("No Body", "pts", "Over", 14.5, -250), _bet("Role Man", "pts", "Over", 9.5, -250),
                  _bet("Star Man", "pts", "Over", None, -250), _bet("Star Man", "pts", "Over", 14.5, None),
                  _bet("Star Man", "pts", "", 14.5, -250)):
        assert S.votes(TABLE, quiet) is None and not S.refuses(TABLE, quiet), quiet
    assert S.refuses(TABLE, _bet("Role Man", "reb", "over", 3.5, -150))
    assert not S.refuses(None, _bet("Role Man", "reb", "over", 3.5, -150))


def _board():
    def ml(who, team, market, line, p, odds):
        return {"player": who, "team": team, "opponent": "NYK" if team == "BOS" else "BOS", "home": "BOS", "away": "NYK",
                "position": "", "market": market, "market_label": market, "side": "Over", "line": line, "odds": odds,
                "book": "DraftKings", "model_prob": p, "implied_prob": p, "game_date": "2099-12-19", "reasons": ["x"]}
    return {"sport": "nba", "date": "2099-12-19", "games": [{"home": "BOS", "away": "NYK", "date": "2099-12-19"}],
            "most_likely": [ml("Star Man", "BOS", "reb", 5.5, .68, -200), ml("Role Man", "BOS", "reb", 3.5, .66, -170)]}


def _riders(board, sport="nba"):
    return sorted(l["player"] for l in GP.legs_for(board, sport))


def test_a_bet_no_number_backs_rides_no_nba_parlay():
    assert _riders(_board()) == ["Role Man", "Star Man"], "no look made: as before"
    looked = dict(_board(), **{S.KEY: TABLE})
    assert _riders(looked) == ["Star Man"], _riders(looked)
    was = os.environ.get(S.ENV)
    os.environ[S.ENV] = "off"
    try:
        assert _riders(looked) == ["Role Man", "Star Man"], "off, as before"
        assert S.build(_db(), TONIGHT.isoformat(), GAMES, {}) == {"men": {}, "off": True}
    finally:
        os.environ.pop(S.ENV) if was is None else os.environ.__setitem__(S.ENV, was)
    assert GP.second_look(looked, "cbb") is None and GP.second_look(looked, "nba") is TABLE
    why = GP._picks_census(looked, "nba", looked["games"][0], [_bet("Role Man", "reb", "OVER", 3.5, -170)])
    assert why == {"not_backed": 1}, why


def test_a_game_short_of_a_parlay_says_the_box_scores_held_picks_off():
    game = {"home": "BOS", "away": "NYK", "date": "2099-12-19"}
    picks = [{"player": w, "market": "reb", "side": "OVER", "line": n} for w, n in (("Star Man", 5.5), ("Role Man", 3.5))]

    def notes(look):
        b = dict(_board(), **({S.KEY: look} if look else {}))
        b["game_parlays"] = GP.build(b, "nba")
        x = GP.from_report(b, "nba", game, picks)
        return len(x["twos"]), str(x.get("threes_note") or ""), str(x.get("twos_note") or "")
    why = "; 1 more pick of this game is kept off parlays, because the box scores do not back it at the price"
    pairs, three, two = notes(TABLE)
    assert pairs == 0 and three.endswith(why) and two and why not in two, f"said once, under the first: {three} | {two}"
    _pairs, three, two = notes(None)
    assert three and "box scores" not in three + two, "no look made: nothing held off, nothing said: " + three + " | " + two
    assert GP._unbacked_note({"not_backed": 3}) == ("; 3 more picks of this game are kept off parlays, because the box "
                                                    "scores do not back them at the price") and GP._unbacked_note({}) == ""


def test_the_build_makes_it_and_the_numbers_stay_on_the_server():
    from engine import gate
    src = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    made = src.index("out[_second.KEY] = _look = _second.build(conn, args.date, games, injuries,")
    assert src.rindex('if args.league == "nba":', 0, made) > made - 300, "the NBA's alone: the lines are fitted to it"
    assert made < src.index("out[_potd_keys.POOL_KEY] = _ml_cut = []"), "before any leg is read"
    public = Path(tempfile.mkdtemp()) / "web" / "data" / "nba.json"
    public.parent.mkdir(parents=True)
    sent = [Path(p).read_text(encoding="utf-8") for p in gate.publish(dict(_board(), **{S.KEY: TABLE}), public)]
    assert len(sent) == 2 and all("Star Man" in t or "BOS" in t for t in sent) and not any(S.KEY in t for t in sent)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
    print(f"{len(fns)} tests passed.")
