"""The NBA's second look can count tonight's own injury news (engine/nba/latenews, 29 December 2026), switched off.

The second look (engine/nba/secondlook) leaves out a man who is ruled out for the first time tonight. On four seasons of
box scores counting him, and reading how his teammates ran without him before, took 6.5 to 8.6% off the squared error of
the minutes. What these hold:

  * off, nothing changes; on, a man newly ruled out moves the others' minutes, and most those who ran more without him;
  * a man who plays like the missing one gains more than one who does not;
  * the last ten games read what the club still plays for, and nothing before them or after the 82nd;
  * hours before the tip, the news still to come is allowed for, less of it as the tip comes closer;
  * the saved walk of one look is never read as the other's.

    python3 tests/test_a_man_ruled_out_tonight_moves_his_teammates_minutes.py
"""
from __future__ import annotations

import datetime as dt
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import db                                            # noqa: E402
from engine.nba import latenews as L                             # noqa: E402
from engine.nba import secondlook as S                           # noqa: E402

TONIGHT = dt.date(2026, 12, 20)
STAR_SAT = (4, 9, 14)


def _nights(n=18, day=TONIGHT - dt.timedelta(days=40), step=2):
    """BOS against NYK. Man 0 of each club runs 34; BOS's sat out three nights, and man 5 ran 12 more in each."""
    out = []
    for i in range(n):
        men = []
        for t in ("BOS", "NYK"):
            for j in range(9):
                sat = t == "BOS" and i in STAR_SAT
                if sat and j == 0:
                    continue
                big = j in (0, 6)
                mins = 34. if j == 0 else 30. if j < 5 else 16. + (12. if sat and j == 5 else 0.)
                men.append({"id": f"{t.lower()} {j}", "team": t, "starter": j < 5, "min": mins, "pts": mins / 2,
                            "reb": mins / (3. if big else 9.), "ast": mins / (20. if big else 6.), "stl": 1., "blk": 1.,
                            "fg3m": 2., "fga": mins / 3, "fg3a": 4., "fta": 2., "oreb": 1., "tov": 2.})
        out.append((day + dt.timedelta(days=step * i), [{
            "teams": {t: {"home": t == "BOS", "score": sum(m["pts"] for m in men if m["team"] == t)}
                      for t in ("BOS", "NYK")}, "men": men}]))
    return out


def _walk(kind, nights=None):
    look = kind()
    look.season(2026)
    for d, games in nights or _nights():
        look.add_day(d, games)
    return look


def _mins(look, hurt, **game):
    got = S.tonight(look, TONIGHT, [{"home": "BOS", "away": "NYK", **game}], hurt)
    return {i: r["min"] for i, r in got.items()}


def test_a_man_newly_ruled_out_moves_the_others():
    old, new = _walk(S.Look), _walk(L.Fresh)
    assert _mins(old, {"bos 0"})["bos 5"] == _mins(old, set())["bos 5"], "the look as it is does not see him"
    full, short = _mins(new, set()), _mins(new, {"bos 0"})
    gain = {i: short[i] - full[i] for i in short if i.startswith("bos")}
    assert "bos 0" not in short and gain["bos 5"] > 2.5, gain
    # Man 7 is the same sort of reserve; he never ran more without him.
    assert gain["bos 5"] > gain["bos 7"] + 1., gain
    # Man 6 rebounds as the missing man does.
    assert gain["bos 6"] > gain["bos 7"] + .2, gain


def test_his_own_nights_without_the_man_are_shrunk_and_only_that_clubs():
    new = _walk(L.Fresh)
    over, games = new.without["bos 5"]["BOS", "bos 0"]
    assert games == len(STAR_SAT) and 25. < over < 36., (over, games)
    own = new.extras("bos 5", "BOS", TONIGHT, {"bos 0"}, 16.)[0]
    assert abs(own - over / (games + 3.)) < 1e-9
    assert new.extras("bos 5", "BOS", TONIGHT, set(), 16.)[0] == 0. and "nyk 5" not in {
        m for m, w in new.without.items() if w}


def test_the_last_ten_games_read_what_is_left_to_play_for():
    look = L.Fresh()
    look.season(2026)
    east = ["BOS", "NYK", "CLE", "MIL", "ORL", "DET", "ATL", "CHI", "IND", "MIA", "TOR", "PHI", "BKN", "CHA", "WAS"]
    for i, t in enumerate(east):                   # five wins apart, two to play: every seed is settled
        look.gone_by[t], look.won[t] = 80, 72 - 5 * i
    assert look.where("BOS") == ("locked", 2) and look.where("WAS") == ("out", 2), (look.where("BOS"), look.where("WAS"))
    assert look.extras("x", "BOS", TONIGHT, set(), 34.)[3:] == (.5, 0., 0., 0.)
    assert look.extras("x", "WAS", TONIGHT, set(), 12.)[3:] == (0., 0., 1., 0.)
    assert look.extras("x", "WAS", TONIGHT, set(), 34.)[3:] == (0., 0., 0., 0.)
    look.gone_by["BOS"] = 82
    assert look.where("BOS")[0] == "", "the 82 are played: a playoff game is no last night"
    look.gone_by["BOS"] = 71
    assert look.where("BOS") == ("", 11)
    assert L.B[25] < 0 < min(L.B[26], L.B[27]), "a settled club's regulars run less, its bench more"


def test_the_news_still_to_come_shrinks_as_the_tip_comes_near():
    look, now = L.Fresh(), dt.datetime(2026, 12, 20, 15, tzinfo=dt.timezone.utc)
    got = []
    for h in (20, 9, 5, 1.5, .5, 0, -2):
        look.hear((now + dt.timedelta(hours=h)).isoformat(), now)
        got.append(look.unheard)
    assert got == sorted(got, reverse=True) and abs(got[0] - 18. * .66) < 1e-9 and got[-2:] == [0., 0.], got
    for odd in ("", None, "soon", "2026-12-20T19:00:00"):
        look.hear(odd, now)
        assert look.unheard == 0., odd
    new = _walk(L.Fresh)
    late = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).isoformat()
    assert _mins(new, set(), kickoff=late)["bos 7"] > _mins(new, set())["bos 7"]


def _db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(db.SCHEMA)
    conn.executemany(
        "INSERT INTO player_game_logs (sport, season, period, game_id, player, team, opponent, position, home, market,"
        " value) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        [("nba", 2026, d.isoformat(), f"{m['id']}-{d}", m["id"].title(), m["team"],
          "NYK" if m["team"] == "BOS" else "BOS", "S" if m["starter"] else "B", int(m["team"] == "BOS"), k, m[k])
         for d, games in _nights() for g in games for m in g["men"] for k in S.STORED])
    return conn


def test_the_switch_chooses_the_look_and_its_saved_walk():
    games, hurt = [{"home": "BOS", "away": "NYK"}], {"bos 0": {"status": "Out"}}
    was = os.environ.pop(L.ENV, None)
    try:
        assert not L.on(), "off as shipped"
        off, name_off = S.build(_db(), TONIGHT.isoformat(), games, hurt), S._kind()
        os.environ[L.ENV] = "on"
        on, name_on = S.build(_db(), TONIGHT.isoformat(), games, hurt), S._kind()
    finally:
        os.environ.pop(L.ENV, None)
        if was is not None:
            os.environ[L.ENV] = was
    assert "error" not in off and "error" not in on, (off.get("error"), on.get("error"))
    assert off["men"]["bos 5"]["min"] == _mins(_walk(S.Look), {"bos 0"})["bos 5"]
    assert on["men"]["bos 5"]["min"] == _mins(_walk(L.Fresh), {"bos 0"})["bos 5"] > off["men"]["bos 5"]["min"] + 1.
    assert name_off[0] is S.Look and name_on[0] is L.Fresh and name_off[1] != name_on[1]
    assert L.__file__ in name_on[2] and len(L.B) == len(S.MIN_B) + 7


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
    print(f"{len(fns)} tests passed.")
