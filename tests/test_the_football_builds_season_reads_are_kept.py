"""The football build reads its season tables once, and again only when that season's rows change (29 December 2026).

Four parts of the NFL build walked the season's game logs on every build, up to 60.6 and 28.2 of its 408 and 253 seconds
on the box in the two health files of 28 December, for numbers that move only when a game is ingested. Each is kept
between builds now (engine/logcache.memo), and each is held here the same way: two builds in two processes read the logs
once and say the same, word for word, as a fresh read; a new row of that season, another week or new code reads them
again; another season's row does not; and a read that failed is not kept.

  * the report's angles (engine/angles.nfl_tables): 17.8 and 13.3 seconds;
  * the round numbers a player is chasing and the bonuses on file (engine/incentives.milestones and report): 9.9 and 5.4;
  * each man's share of the work game by game, where a new role shows (engine/rolechange.ideas_section): 8.2 and 3.2;
  * who changed clubs and who took a job over, whose older games are left out (engine/reset.build): 24.7 and 6.3.

    python3 tests/test_the_football_builds_season_reads_are_kept.py
"""
from __future__ import annotations

import importlib
import json
import os
import random
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

import engine                                                                       # noqa: E402
from engine import db, logcache                                                     # noqa: E402

SEASON = 2026
CLUBS = ("BUF", "MIA", "NE", "NYJ", "KC", "DEN", "LV", "LAC")
#: (position, {market: (low, high)}) of the men each club has.
MEN = (("QB", {"rush_yds": (-3, 60), "rush_att": (1, 9), "pass_yds": (150, 340), "pass_td": (0, 4), "snap_pct": (.9, 1)}),
       ("RB", {"rush_yds": (10, 130), "carries": (4, 24), "targets": (0, 6), "receptions": (0, 5), "rz_car": (0, 4),
               "i5_car": (0, 2), "anytime_td": (0, 2), "snap_pct": (.2, .8)}),
       ("RB", {"rush_yds": (0, 60), "carries": (0, 12), "targets": (0, 4), "rz_car": (0, 2), "snap_pct": (.1, .7)}),
       ("WR", {"targets": (4, 14), "receptions": (2, 10), "rec_yds": (15, 150), "rec_td": (0, 2), "rz_tgt": (0, 3),
               "anytime_td": (0, 2), "snap_pct": (.6, 1)}),
       ("WR", {"targets": (1, 9), "receptions": (0, 6), "rec_yds": (0, 90), "rec_td": (0, 1), "snap_pct": (.2, 1)}),
       ("TE", {"targets": (1, 9), "receptions": (0, 7), "rec_yds": (0, 90), "rec_td": (0, 1), "rz_tgt": (0, 2),
               "snap_pct": (.4, 1)}))


def _season_rows(season, weeks, seed=5):
    """A season of eight clubs: every club plays every week, one man changes club halfway and one takes a job over."""
    rnd, rows = random.Random(seed), []
    for wk in range(1, weeks + 1):
        order = list(CLUBS)
        rnd.shuffle(order)
        for home, away in zip(order[::2], order[1::2]):
            for club, opp, at_home in ((home, away, 1), (away, home, 0)):
                for i, (pos, markets) in enumerate(MEN):
                    name = f"{club} {pos}{i} Smith"
                    if (club, i) == ("MIA", 4) and wk > weeks // 2:
                        name = "BUF WR4 Smith"                      # he was Buffalo's until the season's middle
                    if (club, i) == ("BUF", 4) and wk > weeks // 2:
                        name = "BUF WR9 Newman"
                    for market, (lo, hi) in markets.items():
                        v = rnd.uniform(lo, hi)
                        if (club, i, market) == ("NE", 2, "snap_pct"):
                            v = .1 if wk <= weeks // 2 else .8      # and he takes the job over
                        rows.append({"sport": "nfl", "season": season, "period": f"{wk:03d}", "game_id":
                                     f"{season}-{wk}-{home}", "player": name, "team": club, "opponent": opp,
                                     "position": pos, "home": at_home, "market": market,
                                     "value": round(v, 2) if market == "snap_pct" else round(v)})
    return rows


class _Site:
    """A real history file in a folder of its own, the kept reads on, and every question about the game logs counted."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("QB_FEEDSTATE_DIR")
        os.environ["QB_FEEDSTATE_DIR"] = os.path.join(self.tmp.name, "kept")
        self.was, logcache.enabled_for = logcache.enabled_for, lambda conn: True
        self.conn = db.connect(os.path.join(self.tmp.name, "history.db"))
        db.upsert_player_logs(self.conn, _season_rows(SEASON - 1, 6, seed=9) + _season_rows(SEASON, 12))
        self.conn.executemany("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score) "
                              "VALUES ('nfl',?,?,?,?,?,?,?)",
                              [(SEASON, f"{w:03d}", f"{SEASON}-{w}-{h}", h, a, 20, 17)
                               for w in range(1, 13) for h, a in zip(CLUBS[::2], CLUBS[1::2])])
        self.conn.commit()
        self.asked = []
        return self

    def __exit__(self, *exc):
        logcache.enabled_for = self.was
        self.conn.close()
        if self.old is None:
            os.environ.pop("QB_FEEDSTATE_DIR", None)
        else:
            os.environ["QB_FEEDSTATE_DIR"] = self.old
        self.tmp.cleanup()

    def add(self, season=SEASON, week=13, player="KC WR3 Smith", market="rec_yds", value=171.0, team="KC"):
        db.upsert_player_logs(self.conn, [{"sport": "nfl", "season": season, "period": f"{week:03d}", "game_id":
                                           f"{season}-{week}-{team}", "player": player, "team": team, "opponent": "LV",
                                           "position": "WR", "home": 1, "market": market, "value": value}])
        self.conn.commit()

    def build(self, module, ask, kept=True):
        """What a build in a new process gets from ``ask(module)``, and how many times it read the logs."""
        sys.modules.pop(f"engine.{module}", None)
        if hasattr(engine, module):
            delattr(engine, module)
        logcache.enabled_for = lambda conn: kept
        asked = []
        self.conn.set_trace_callback(lambda q: asked.append(q) if "FROM player_game_logs" in q else None)
        try:
            return ask(importlib.import_module(f"engine.{module}")), len(asked)
        finally:
            self.conn.set_trace_callback(None)
            logcache.enabled_for = lambda conn: True


def _held(site, module, ask, most=1, touch=None):
    """The rule every one of the reads keeps: read once, said again word for word, and read again when it should be."""
    fresh, n = site.build(module, ask, kept=False)
    assert fresh and n >= most, (fresh, n)
    first, n1 = site.build(module, ask)
    second, n2 = site.build(module, ask)
    assert repr(first) == repr(fresh) and repr(second) == repr(fresh), f"{module}: not what a fresh read says"
    assert n1 >= most and n2 == 0, f"{module}: the second build read the logs {n2} times"
    site.add(season=SEASON - 1, week=7)
    assert site.build(module, ask) == (fresh, 0), f"{module}: read again for another season's row"
    (touch or site.add)()
    moved, n3 = site.build(module, ask)
    assert n3 >= most and repr(moved) == repr(site.build(module, ask, kept=False)[0]), f"{module}: a new row not read"
    assert repr(moved) != repr(fresh), f"{module}: the new row changes nothing, so this shows nothing"
    was = logcache.code_hash
    logcache.code_hash = lambda p: was(p) + ("new" if f"{module}.py" in str(p) else "")
    try:
        assert site.build(module, ask)[1] >= most, f"{module}: new code served the old code's answer"
    finally:
        logcache.code_hash = was


def test_the_reports_angles_are_read_once():
    with _Site() as site:
        _held(site, "angles", lambda m: m.nfl_tables(site.conn, SEASON, before_week=16))
        # Another week is another answer, and a day's board (no week) one more.
        week = lambda m, w: m.nfl_tables(site.conn, SEASON, before_week=w)             # noqa: E731
        for w in (6, None):
            got, n = site.build("angles", lambda m: week(m, w))
            assert n == 1 and repr(got) == repr(site.build("angles", lambda m: week(m, w), kept=False)[0]), w
        assert site.build("angles", lambda m: week(m, 6))[0]["wr1"]["LV"]["games"] == 5, "five games before week six"


class _Locked:
    """The history connection while another program holds the file: a question about the logs fails, the rest answer."""

    def __init__(self, conn, on="FROM player_game_logs"):
        self.conn, self.on = conn, on

    def execute(self, q, *args):
        if self.on in q:
            raise sqlite3.OperationalError("database is locked")
        return self.conn.execute(q, *args)


def test_angles_that_could_not_be_read_are_not_kept():
    with _Site() as site:
        from engine import angles
        assert angles.nfl_tables(_Locked(site.conn), SEASON, before_week=16) == {}, "nothing said, as before"
        assert angles.nfl_tables(site.conn, SEASON, before_week=16)["wr1"], "and read as soon as it can be"


def test_the_round_numbers_are_read_once_and_the_games_left_counted_every_time():
    with _Site() as site:
        _held(site, "incentives", lambda m: m.milestones(site.conn, SEASON))
        chase = site.build("incentives", lambda m: m.milestones(site.conn, SEASON))[0]
        assert {"rec_yds", "rush_yds"} & {x["stat"] for x in chase}, chase
        # A final is on file before its stat lines are: a game fewer is left, off the same kept totals.
        left = {x["player"]: x["games_left"] for x in chase}
        site.conn.execute("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score) "
                          "VALUES ('nfl',?,'014','late','BUF','MIA',20,17)", (SEASON,))
        site.conn.commit()
        after, n = site.build("incentives", lambda m: m.milestones(site.conn, SEASON))
        now = {x["player"]: x["games_left"] for x in after}
        assert n == 0 and repr(after) == repr(site.build("incentives", lambda m: m.milestones(site.conn, SEASON),
                                                         kept=False)[0])
        fewer = {p: left[p] - now[p] for p in left if p in now}
        assert {v for p, v in fewer.items() if p.startswith("BUF RB")} == {1}, fewer
        assert {v for p, v in fewer.items() if p.startswith("KC")} <= {0}, fewer


def test_the_bonuses_are_measured_off_kept_totals():
    with _Site() as site:
        table = Path(site.tmp.name) / "incentives.json"
        rows = [("KC WR3 Smith", "rec_yds", 1500, "KC"), ("KC WR3 Smith", "receptions", 60, ""),
                ("NE RB1 Smith", "rush_yds", 5000, ""), ("nyj te5  smith", "receptions", 45, "NYJ"),
                ("Nobody At All", "rec_yds", 500, "DEN"), ("BUF WR4 Smith", "rec_yds", 900, "")]
        table.write_text(json.dumps({"season": SEASON, "entries": [
            {"player": p, "stat": stat, "threshold": t, "team": club, "bonus_usd": 1e5 * i, "source": "https://a.b/c"}
            for i, (p, stat, t, club) in enumerate(rows)]}), encoding="utf-8")
        # Six entries name three stats: each stat is read once.
        ask = lambda m: m.report(site.conn, SEASON, path=table)                          # noqa: E731
        assert site.build("incentives", ask, kept=False)[1] == 3, "each stat read once, however many entries name it"
        _held(site, "incentives", ask, most=1)
        # Each man's own numbers, as the tracker always measured them: his rows under his name, however it is spelled.
        from engine.sources.oddsapi import normalize_name
        got = {(r["player"], r["stat"]): r for r in site.build("incentives", ask)[0]["entries"]}
        for name, stat, target, club in rows:
            his = [r for r in site.conn.execute("SELECT player, value, period, team FROM player_game_logs WHERE sport='nfl' "
                                                "AND season=? AND market=?", (SEASON, stat))
                   if normalize_name(r["player"]) == normalize_name(name)]
            r = got[(name, stat)]
            total, played = round(sum(float(x["value"]) for x in his), 1), len({x["period"] for x in his})
            assert (repr(r["total"]), r["games_played"]) == (repr(total), played), (name, stat, r)
            assert r["team"] == (club or his[-1]["team"]) and r["need"] == max(0.0, round(target - total, 1)), r
        assert got[("Nobody At All", "rec_yds")]["status"] == "collecting" and len(got) == 6
        # The table itself is read every time: a bonus added now is measured now, off the same totals.
        was = json.loads(table.read_text(encoding="utf-8"))
        was["entries"].append({"player": "KC TE5 Smith", "stat": "receptions", "threshold": 50, "team": "KC"})
        table.write_text(json.dumps(was), encoding="utf-8")
        more, n = site.build("incentives", ask)
        assert n == 0 and len(more["entries"]) == 7


def test_the_shares_a_new_role_shows_in_are_read_once():
    with _Site() as site:
        board = {"recommendations": [{"player": f"{c} {pos}{i} Smith", "team": c, "opponent": "LV"}
                                     for c in CLUBS for i, (pos, _m) in enumerate(MEN)]}
        ask = lambda m: m.ideas_section([], [], board, "nfl", site.conn)                 # noqa: E731
        # Which season is the newest is asked every time, off an index alone; that season's rows are read once.
        fresh, n = site.build("rolechange", ask, kept=False)
        assert n == 2 and fresh["players"]["NE RB2 Smith"]["reads"]["snap"]["games_ago"] == 6, (n, fresh)
        assert site.build("rolechange", ask) == (fresh, 2)
        again, n = site.build("rolechange", ask)
        assert n == 1 and repr(again) == repr(fresh), f"the second build read the logs {n} times"
        site.add(season=SEASON - 1, week=7, market="targets", value=9)
        assert site.build("rolechange", ask) == (fresh, 1), "another season's row"
        site.add(market="targets", value=30)
        moved, n = site.build("rolechange", ask)
        assert n == 2 and repr(moved) == repr(site.build("rolechange", ask, kept=False)[0]) != repr(fresh)
        assert moved["players"]["KC WR3 Smith"]["reads"]["tgt"]["weeks"][-1] == 13
        was = logcache.code_hash
        logcache.code_hash = lambda p: was(p) + "new"
        try:
            assert site.build("rolechange", ask)[1] == 2, "new code reads them again"
        finally:
            logcache.code_hash = was
        # A new season's first game makes it the newest: his shares there are what the page says.
        site.add(season=SEASON + 1, week=1, market="targets", value=8)
        first, n = site.build("rolechange", ask)
        assert n == 2 and set(first["players"]) <= {"KC WR3 Smith"}, first


def test_who_moved_and_who_took_a_job_over_are_read_once():
    with _Site() as site:
        ask = lambda m: m.build(site.conn, SEASON, [])                                   # noqa: E731
        found = site.build("reset", ask)[0]
        assert found["moves"] == {"BUF WR4 Smith": (7, "BUF", "MIA")}, found["moves"]
        assert found["roles"]["NE RB2 Smith"] == (7, 0.1, 0.567), found["roles"]
        site.add(player="Somebody Else", season=SEASON)                 # so that the first read below is a first read
        _held(site, "reset", ask, most=2, touch=lambda: site.add(player="DEN TE5 Smith", team="LAC"))
        moved = site.build("reset", ask)[0]
        assert moved["moves"]["DEN TE5 Smith"] == (13, "DEN", "LAC") and len(moved["moves"]) == 2
        # A new season starts with nobody moved, and last season's answer is its own.
        assert site.build("reset", lambda m: m.build(site.conn, SEASON + 1, []))[0]["moves"] == {}
        assert repr(site.build("reset", ask)) == repr((moved, 0))


def test_names_the_reset_read_is_given_are_part_of_what_it_is_kept_on():
    """Another list of names is another answer, in whatever order it comes and however it is handed over."""
    with _Site() as site:
        from engine import reset
        asked = []

        def who(conn, season, sport="nfl", shared=()):
            asked.append(sorted(shared))
            return sorted(shared)
        kept = reset._kept(who)
        assert kept.__name__ == "who"
        for _ in range(2):
            assert kept(site.conn, SEASON) == [] and kept(site.conn, SEASON, "nfl", {"B", "A"}) == ["A", "B"]
            assert kept(site.conn, SEASON, "nfl", shared=("A", "B")) == ["A", "B"]
            assert kept(site.conn, SEASON, "nfl", {"C"}) == ["C"]
        assert len(asked) == 8, "each list of names in turn: a file holds the last one asked for"
        assert kept(site.conn, SEASON, "nfl", {"C"}) == ["C"] and len(asked) == 8


if __name__ == "__main__":
    n = 0
    for k, v in sorted(list(globals().items())):
        if k.startswith("test_") and callable(v):
            v()
            n += 1
    print(f"{n} tests passed.")
