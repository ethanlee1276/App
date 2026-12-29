"""An NBA game report says who may sit tonight, who returns, and what a club has left to play for (29 December 2026).

The owner: "back to back games, who's going to be used and who's not ... knowing where we are in the seasons". Read off
the stored box scores by engine/nba/whoplays and engine/nba/stakes. What these hold:

  * a man's own second nights in a row set his chance: one who sits them is named, one who plays them is not;
  * a man the injury report names is left to the injury report, and as the tip comes near the chance fades;
  * where a club stands is proved from the wins alone: out, seed settled, sure of the top six, of the play-in;
  * the sentences are whole, in plain words, and reach the report's short version;
  * no pick moves: turning away an over on such a man waits behind its own switch.

    python3 tests/test_an_nba_report_says_who_may_sit_tonight.py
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

from engine import db, leaguereport as LR                        # noqa: E402
from engine.nba import latenews, secondlook as S, stakes, whoplays as W    # noqa: E402

DAY = dt.date(2026, 12, 20)
GAMES = [{"home": "BOS", "away": "MIA", "kickoff": "2026-12-20T23:30:00Z"}]
MORNING = dt.datetime(2026, 12, 20, 12, 30, tzinfo=dt.timezone.utc)


def _nights():
    """BOS and MIA play every third and fourth day, tonight a second night. "Rest Man" of BOS sits every second night;
    "Iron Man" plays them all."""
    out, day = [], DAY - dt.timedelta(days=1)
    for i in range(24):
        out.append((day, i % 2 == 1))                  # the newest is a first night, so tonight is the second
        day -= dt.timedelta(days=2 if i % 2 == 0 else 1)
    return sorted(out)


def _db(extra=()):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(db.SCHEMA)
    days = [d for d, _s in _nights()]
    rows = []
    for d in days:
        second = d - dt.timedelta(days=1) in days
        for t, u in (("BOS", "MIA"), ("MIA", "BOS")):
            for n, m in (("Rest Man", 34.), ("Iron Man", 33.), ("Third Man", 28.), ("Bench Man", 12.)):
                if n == "Rest Man" and t == "BOS" and second:
                    continue
                rows.append(("nba", 2026, d.isoformat(), d.isoformat(), f"{n} {t}", t, u, "min", m))
    conn.executemany("INSERT INTO player_game_logs (sport, season, period, game_id, player, team, opponent, market, value)"
                     " VALUES (?,?,?,?,?,?,?,?,?)", rows + list(extra))
    return conn


def _full_db():
    """`_db` with the whole box score behind each man, as the second look needs it."""
    conn = _db()
    conn.execute("UPDATE player_game_logs SET home = (team = 'BOS'), position = 'S'")
    for k in S.STORED[1:]:
        conn.execute("INSERT INTO player_game_logs (sport, season, period, game_id, player, team, opponent, home, position,"
                     " market, value) SELECT sport, season, period, game_id, player, team, opponent, home, position, ?,"
                     " value / 6 FROM player_game_logs WHERE market = 'min'", (k,))
    return conn


def test_a_man_who_sits_second_nights_is_named_and_one_who_plays_them_is_not():
    got = W.report(_db(), DAY.isoformat(), GAMES, at=MORNING)["MIA@BOS"]
    assert list(got) == ["BOS"], got
    may = got["BOS"]["may"]
    assert [m["player"] for m in may] == ["Rest Man BOS"] and may[0]["sat"] == may[0]["of"] >= 8, may
    said = W.lines("the Celtics", "are", got["BOS"])
    assert len(said) == 1 and said[0].endswith(
        f"chance that Rest Man BOS sits for the Celtics. He has missed {may[0]['sat']} of his {may[0]['of']} second"
        " nights of a back-to-back since last season."), said
    p = W.chances(_db(), DAY.isoformat(), GAMES)
    assert p[S._name("Rest Man BOS")] > .3 > .1 > p[S._name("Iron Man BOS")], p
    # A day later it is no second night, and nobody is named for it.
    later = (DAY + dt.timedelta(days=1)).isoformat()
    assert W.chances(_db(), later, GAMES)[S._name("Rest Man BOS")] < .15


def test_the_injury_report_and_the_clock_take_over():
    named = W.report(_db(), DAY.isoformat(), GAMES, {"Rest Man BOS": {"status": "Questionable"}}, at=MORNING)
    assert named == {}, named
    late = W.report(_db(), DAY.isoformat(), GAMES, at=dt.datetime(2026, 12, 20, 22, 45, tzinfo=dt.timezone.utc))
    assert late == {}, "an hour before the tip nearly everybody who sits has been named"
    assert W.now(.3, "2026-12-20T23:30:00Z", MORNING) < .3 and W.now(.3, "", MORNING) == 0.


def test_who_returns_is_said_with_his_minutes():
    got = W.report(_db(), DAY.isoformat(), GAMES, {"Rest Man BOS": {}}, {"MIA": [("Big Man", 32., 9)]}, MORNING)
    said = W.lines("the Heat", "are", got["MIA@BOS"]["MIA"])
    assert said == ["Big Man is set to return for the Heat after missing 9 games. A first game back is usually about 16% "
                    "short of a man's minutes, near 27 for him."], said


def test_a_man_the_report_doubts_only_may_return_and_a_long_absence_costs_more():
    listed = {"Big Man": {"status": "Questionable"}, "Rest Man BOS": {}}
    got = W.report(_db(), DAY.isoformat(), GAMES, listed, {"MIA": [("Big Man", 32., 12)]}, MORNING)
    assert W.lines("the Heat", "are", got["MIA@BOS"]["MIA"]) == [
        "Big Man may return for the Heat after missing 12 games. A first game back is usually about 23% short of a man's "
        "minutes, near 25 for him."], got


def test_a_man_traded_since_the_last_game_is_not_his_old_clubs():
    where = {S._name("Rest Man BOS"): "LAL", S._name("Iron Man BOS"): "BOS"}
    assert W.report(_db(), DAY.isoformat(), GAMES, at=MORNING, now_at=where) == {}, "Boston's report named a Laker"
    assert S._name("Rest Man BOS") not in W.chances(_db(), DAY.isoformat(), GAMES, where)
    assert S._name("Iron Man BOS") in W.chances(_db(), DAY.isoformat(), GAMES, where), "a man not traded stays"
    assert "now_at=roster" in (ROOT / "nba_build.py").read_text(encoding="utf-8"), "the build hands its rosters over"


def test_only_nights_before_tonight_are_read_and_a_man_already_out_is_not_news():
    log = lambda day, who, m: ("nba", 2026, day, day, who, "BOS", "MIA", "min", m)   # noqa: E731
    # He sits second nights like Rest Man, and he missed the last game too: the injury report's business, not news.
    gone = [log(d.isoformat(), "Gone Man", 33.) for d, second in _nights()[:-1] if not second]
    p = W.chances(_db(gone), DAY.isoformat(), GAMES)
    assert S._name("Gone Man") not in p and S._name("Rest Man BOS") in p, p
    # Tonight's own box score, already stored, changes nothing.
    tonight = [log(DAY.isoformat(), n + " BOS", 30.) for n in ("Iron Man", "Third Man")]
    assert W.chances(_db(tonight), DAY.isoformat(), GAMES) == W.chances(_db(), DAY.isoformat(), GAMES)


def test_only_the_82_before_tonight_are_counted():
    """Tonight's own final and the Cup's final are stored with the rest and must not count: with either, a club looks one
    game nearer the end than it is, and a place can read as settled that is not."""
    conn = _db()
    put = lambda day, h, a, hs, as_: conn.execute(  # noqa: E731
        "INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score) VALUES ('nba',2026,?,?,?,?,?,?)",
        (day, f"{day}{h}", h, a, hs, as_))
    first = dt.date(2027, 1, 1)
    for i in range(75):
        put((first + dt.timedelta(days=i)).isoformat(), "BOS", "LAL", 100 + (i % 2), 100.5)
    put(stakes.cup_final(), "BOS", "LAL", 120, 100)
    put("2027-03-20", "BOS", "LAL", 120, 100)
    who = W.Who()
    who.clubs = {"BOS": list(range(75))}
    got = W.standing(conn, who, "2027-03-20")
    assert got["BOS"]["left"] == got["LAL"]["left"] == 7, got
    look = latenews.Fresh()
    look.season(2026)
    game = {"teams": {"BOS": {"home": True, "score": 110.}, "LAL": {"home": False, "score": 100.}}, "men": []}
    look._add_game(dt.date.fromisoformat(stakes.cup_final()), game)
    assert not look.gone_by and not look.won, "the minutes look counts it no more than the words do"
    look._add_game(dt.date(2026, 12, 13), game)
    assert look.gone_by == {"BOS": 1, "LAL": 1} and look.won == {"BOS": 1, "LAL": 0}


def _table(wins, games=80):
    return [{"team": f"T{i:02d}", "wins": w, "games": games} for i, w in enumerate(wins)]


def test_where_a_club_stands_is_proved_from_the_wins():
    s = stakes.standing(_table([70, 65, 60, 55, 50, 46, 44, 43, 42, 38, 33, 30, 28, 20, 15]), lambda t: "East")
    state = [s[f"T{i:02d}"]["state"] for i in range(15)]
    assert state[:5] == ["locked"] * 5 and state[10:] == ["out"] * 5, state
    assert state[5] == "climb", "two up with two to play: level on wins proves nothing"
    assert state[7] == "playin" and s["T07"]["best"] > 6 >= s["T05"]["best"], state
    top = stakes.standing(_table([60, 60, 59, 59, 58, 58, 50, 45, 44, 43, 30, 29, 28, 20, 15]), lambda t: "East")
    assert {top[f"T{i:02d}"]["state"] for i in range(6)} == {"top6"} and top["T00"]["left"] == 2
    # One club it cannot catch short of ten: tenth can still be had, and it is not out.
    last = stakes.standing(_table([70, 69, 68, 67, 66, 65, 64, 63, 62, 40, 39, 30, 29, 28, 27]), lambda t: "East")["T10"]
    assert last["best"] == 10 and last["state"] == "open", last
    early = stakes.standing(_table([12, 11, 10, 10, 9, 9, 8, 8, 7, 7, 6, 6, 5, 4, 3], 15), lambda t: "East")
    assert {r["state"] for r in early.values()} == {"open"}


def test_what_is_left_to_play_for_is_said_in_plain_words():
    say = lambda state, left, are="are": W.lines("the Hawks" if are == "are" else "Miami", are, {   # noqa: E731
        "state": state, "left": left})
    assert say("locked", 1) == ["The Hawks cannot move from the seed they hold in the last game of the season. Teams like "
                                "that have sat 57% of their regulars this late."]
    assert say("top6", 3, "is") == ["Miami is sure of a top-six seed with 3 games left. Teams like that have sat 39% of "
                                    "their regulars this late."]
    assert say("out", 8) == ["The Hawks cannot reach the play-in any more with 8 games left. Bench men on teams like "
                             "that run about a quarter more minutes than usual."]
    # A club that holds fourth and could still fall out is in this state too, so the words may not say it is below six.
    held = stakes.standing(_table([70, 60, 58, 48, 47, 47, 47, 46, 40, 30, 20, 19, 18, 17, 16]), lambda t: "East")["T03"]
    assert held["state"] == "climb" and held["best"] == 4, held
    assert say("climb", 2) == ["The Hawks still have a top-six seed to play for with 2 games left. Teams like that still "
                               "play their regulars, and sat only 9% of them this late."], say("climb", 2)
    every = [x for k in W.STANDS for n in (1, 2, 8) for x in say(k, n)] + [
        x for m in ({"of": 9, "sat": 4}, {"back": 1}, {"back": 3}, {"last": 1}, {"second": True}, {"away": 5}) for x in W.lines(
            "the Heat", "are", {"may": [{"player": "A", "chance": .2, "second": False, "sat": 0, "of": 0, "away": 0, "back": 0,
                                         "missed": 2, "last": 0, **m}]})]
    assert len(every) == 17 and not [x for x in every if ":" in x], "a colon sets the words before it in bold"
    assert say("locked", 7) == [] and say("open", 2) == [] and say("", 0) == []


def test_the_reports_short_version_says_it():
    board = {"date": "2026-12-20", "games": [{"home": "BOS", "away": "MIA", "date": "2026-12-20",
                                              "kickoff": "2026-12-20T23:30:00Z"}]}
    meta = {"MIA@BOS": {"who": W.report(_db(), DAY.isoformat(), GAMES, at=MORNING)["MIA@BOS"]}}
    LR.attach(board, "nba", meta=meta)
    short = next(s for s in board["game_reports"][0]["sections"] if s.get("key") == "short")
    text = str(short)
    assert "chance that Rest Man BOS sits for the Celtics. He has missed" in text, text[:600]
    bare = {"date": "2026-12-20", "games": [dict(board["games"][0])]}
    LR.attach(bare, "nba", meta={})
    assert "chance that" not in str(bare["game_reports"][0]["sections"])


def test_no_pick_moves_until_its_switch_is_on():
    table = {"men": {"rest man": {"team": "BOS", "sit": .3, "pts": [20., 20.]}, "iron man": {"sit": .02, "pts": [20., 20.]}}}
    bet = lambda who, side: {"player": who, "market": "pts", "side": side, "line": 14.5 if side == "OVER" else 24.5,   # noqa: E731
                             "odds": -120}
    was = os.environ.pop(W.ENV, None)
    try:
        assert not W.on() and not S.refuses(table, bet("Rest Man", "OVER"))
        assert "sit" not in str(S.build(_db(), DAY.isoformat(), GAMES, {}).get("men"))
        os.environ[W.ENV] = "on"
        assert S.refuses(table, bet("Rest Man", "OVER"))
        kept = S.build(_full_db(), DAY.isoformat(), GAMES, {})["men"]
        assert kept[S._name("Rest Man BOS")]["sit"] > .3, "the look carries the chance"
        moved = S.build(_full_db(), DAY.isoformat(), GAMES, {}, roster={S._name("Rest Man BOS"): "MIA"})["men"]
        assert "sit" not in moved[S._name("Rest Man BOS")], "traded: his old club's night is not his"
        assert not S.refuses(table, bet("Rest Man", "UNDER")) and not S.refuses(table, bet("Iron Man", "OVER"))
    finally:
        os.environ.pop(W.ENV, None)
        if was is not None:
            os.environ[W.ENV] = was


def test_the_build_reads_it_for_the_nba_alone_and_never_fails_on_it():
    src = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    at = src.index("_whos = _who.report(conn, args.date, out.get(\"games\") or [], listed,")
    assert 'if args.league == "nba":\n                try:' in src[at - 300:at]
    assert '_gr_meta.setdefault(_wk, {})["who"] = _wv' in src[at:at + 600] and "who-plays facts skipped" in src[at:at + 900]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
    print(f"{len(fns)} tests passed.")
