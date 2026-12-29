"""The fantasy page's season is read once a build, and not at all until a game is added (engine/fantasy._weekly and
_pbp_weekly, through engine/logcache.memo).

One build asked for the season's weekly rows seven times (the draft kit, the usage board, buy and sell, the rates three
times over) and for its play-by-play rows three times: 3.3 of the build's 4.2 seconds on a history of 3.2 million rows,
and most of a step that took 59.0 and 44.2 seconds on the box. What these hold, on whole builds made offline:

  * one build reads each of the two once, the next reads neither, and both make the page the plain reads make;
  * a game added, a stat corrected or a row taken away is on the page at once, and another season's, another league's
    or the schedule's is no reason to read again (the page still shows the schedule's);
  * a change to the code that reads them reads again, and a read that fails is never kept;
  * what a caller does to its copy does not reach the next caller's.
"""
import contextlib
import importlib
import io
import json
import os
import random
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import fantasy_build as B                                           # noqa: E402
from engine import db, fantasy as F, gate, logcache, offseason      # noqa: E402
from engine.sources import nflverse                                 # noqa: E402
from engine.sources.fetch import DataUnavailable                    # noqa: E402

WEEKLY, PBP = "'fp_ppr')", "'i5_car')"


def _row(season, wk, player, team, pos, market, value, sport="nfl"):
    return {"sport": sport, "season": season, "period": f"{wk:03d}", "game_id": f"{team}{season}{wk}", "player": player,
            "team": team, "opponent": "OPP", "position": pos, "home": 1, "market": market, "value": float(value)}


def _season(season=2026, weeks=7, seed=4):
    """A made-up season: six clubs, some men who missed weeks, one traded in week four, one with no club on a row."""
    rng, out = random.Random(seed), []
    for t in ("AAA", "BBB", "CCC", "DDD", "EEE", "FFF"):
        for n, pos in enumerate(("QB", "RB", "RB", "WR", "WR", "WR", "TE")):
            for wk in range(1, weeks + 1):
                if rng.random() < 0.15:
                    continue
                team = "BBB" if t == "AAA" and n == 3 and wk >= 4 else t
                work = rng.randrange(1, 14)
                for market, value in (("targets", work), ("carries", work if pos in ("RB", "QB") else 0),
                                      ("receptions", work * 0.6), ("air_yards", work * 7.5), ("fp_ppr", work * 1.6 + n),
                                      ("xfp", work * 1.4), ("rz_tgt", work % 4), ("i5_car", work % 3)):
                    out.append(_row(season, wk, f"{'ABCDEFG'[n]}ndy {t.title()}man{n}", team, pos, market, value))
    out.append(_row(season, 2, "No Club", "", "WR", "targets", 4))
    return out


class _History:
    """A history in a folder of its own, with the kept reads on; `reads` counts what each build asked the log."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "history.db")
        self.old, os.environ["QB_FEEDSTATE_DIR"] = os.environ.get("QB_FEEDSTATE_DIR"), os.path.join(self.tmp.name, "fs")
        self.on, logcache.enabled_for = logcache.enabled_for, lambda c: True
        self.conn = db.connect(self.path)
        self.add(_season() + _season(2025, 5, 9))
        return self

    def __exit__(self, *exc):
        self.conn.close()
        logcache.enabled_for = self.on
        if self.old is None:
            os.environ.pop("QB_FEEDSTATE_DIR", None)
        else:
            os.environ["QB_FEEDSTATE_DIR"] = self.old
        self.tmp.cleanup()

    def add(self, rows):
        db.upsert_player_logs(self.conn, rows)
        self.conn.commit()

    def do(self, sql, *args):
        self.conn.execute(sql, args)
        self.conn.commit()

    def build(self, kept=True):
        """(the page, how often the weekly rows were read, how often the play-by-play's) of one whole build."""
        asked, page = [], {}

        def connect():
            c = db.connect(self.path)
            c.set_trace_callback(asked.append)
            return c

        def no_schedule(*_a, **_k):
            raise DataUnavailable("not here")
        spots = ((B, "connect", connect), (offseason, "load_sleeper_players", lambda *a, **k: None),
                 (offseason, "load_trending", lambda *a, **k: None), (nflverse, "load_schedules", no_schedule),
                 (nflverse, "headshot_map", lambda *a, **k: {}), (logcache, "enabled_for", lambda c: kept),
                 (gate, "publish", lambda out, p, name: page.update(json.loads(json.dumps(out)))))
        real = [(o, k, getattr(o, k)) for o, k, _v in spots]
        argv = sys.argv
        try:
            for o, k, v in spots:
                setattr(o, k, v)
            sys.argv = ["fantasy_build.py", "--out", os.path.join(self.tmp.name, "out", "fantasy.json")]
            with contextlib.redirect_stdout(io.StringIO()):
                B.main()
        finally:
            sys.argv = argv
            for o, k, v in real:
                setattr(o, k, v)
        page.pop("generated_at", None)
        asked = [q for q in asked if q.startswith("SELECT player, team")]
        return page, sum(WEEKLY in q for q in asked), sum(PBP in q for q in asked)


def test_one_build_reads_each_once_and_the_next_reads_neither():
    with _History() as h:
        plain, weekly, pbp = h.build(kept=False)
        assert (weekly, pbp) == (7, 3), "what the page asks for, with nothing kept"
        first = h.build()
        assert first[1:] == (1, 1), first[1:]
        again = h.build()
        assert again[1:] == (0, 0), again[1:]
        assert first[0] == plain and again[0] == plain
        assert json.dumps(again[0]) == json.dumps(plain), "the same order too"
        assert len(plain["usage"]) > 20 and plain["draft_kit"]["board"] and plain["rates"] and plain["buy_sell"]["buy_low"]
        bases = {r["basis"] for r in plain["buy_sell"]["buy_low"] + plain["buy_sell"]["sell_high"]}
        assert "xfp" in bases and any(r["rz_pg"] for r in plain["usage"]), "the play-by-play's numbers are on it"


def test_a_row_of_the_season_that_moves_is_on_the_page_at_once():
    with _History() as h:
        was = h.build()[0]
        man = was["usage"][0]["player"]
        for step in (lambda: h.add([_row(2026, 8, man, was["usage"][0]["team"], "WR", m, 9) for m in ("targets", "fp_ppr")]),
                     lambda: h.do("UPDATE player_game_logs SET value=value+6 WHERE sport='nfl' AND season=2026 AND "
                                  "player=? AND market IN ('fp_ppr', 'targets') AND period='003'", was["usage"][2]["player"]),
                     lambda: h.do("UPDATE player_game_logs SET value=value+9 WHERE sport='nfl' AND season=2026 AND "
                                  "market='xfp' AND period='002'"),
                     lambda: h.do("DELETE FROM player_game_logs WHERE sport='nfl' AND season=2026 AND player=?", man)):
            step()
            got, weekly, pbp = h.build()
            assert (weekly, pbp) == (1, 1), (weekly, pbp)
            assert got == h.build(kept=False)[0] and got != was, "the page did not move with the row"
            was = got
        assert man not in {r["player"] for r in was["usage"]}


def test_nothing_else_is_a_reason_to_read_again():
    with _History() as h:
        was = h.build()[0]
        h.add([_row(2025, 9, "Old Hand", "AAA", "WR", "targets", 7)])
        h.add([_row(2026, 9, "A Hooper", "LAL", "G", "pts", 30, sport="nba")])
        h.do("INSERT INTO games (sport, season, period, game_id, home, away, spread, total) VALUES "
             "('nfl', 2026, '009', 'g9', 'AAA', 'BBB', -7.0, 44.5)")
        got, weekly, pbp = h.build()
        assert (weekly, pbp) == (0, 0), (weekly, pbp)
        assert got["scripts"] and not was["scripts"] and got == h.build(kept=False)[0], "the schedule's rows are read"


def test_new_reading_code_reads_again_and_a_failed_read_is_not_kept():
    with _History() as h:
        h.build()
        real = logcache.code_hash
        try:
            logcache.code_hash = lambda p: real(p) + ("new" if str(p) == F.__file__ else "")
            assert h.build()[1:] == (1, 1), "the file that reads the rows changed"
            assert h.build()[1:] == (0, 0)
        finally:
            logcache.code_hash = real
        h.add([_row(2026, 8, "New Man", "CCC", "WR", "targets", 5)])
        reads = F._read_weekly, F._read_pbp_weekly

        def broken(*_a):
            raise sqlite3.OperationalError("database is locked")
        for name, ask in (("_read_weekly", F._weekly), ("_read_pbp_weekly", F._pbp_weekly)):
            setattr(F, name, broken)
            try:
                ask(h.conn, 2026)
                raise AssertionError("a failed read was answered")
            except sqlite3.OperationalError:
                pass
        F._read_weekly, F._read_pbp_weekly = reads
        assert h.build()[1:] == (1, 1), "nothing was kept from the failure"


def test_a_callers_copy_is_its_own():
    with _History() as h:
        F._weekly(h.conn, 2026)
        mine, key = F._weekly(h.conn, 2026), None
        plain = json.dumps(sorted(mine["players"]))
        for key in list(mine["players"]):
            mine["players"][key]["weeks"].clear()
        mine["players"].clear()
        next_one = F._weekly(h.conn, 2026)
        assert json.dumps(sorted(next_one["players"])) == plain and all(p["weeks"] for p in next_one["players"].values())
        # And a new process reads the same thing off the disk.
        import engine
        gone = {n: sys.modules.pop(n) for n in ("engine.fantasy", "engine.logcache")}
        delattr(engine, "fantasy"), delattr(engine, "logcache")
        try:
            fresh, cache = importlib.import_module("engine.fantasy"), importlib.import_module("engine.logcache")
            cache.enabled_for = lambda c: True
            fresh._read_weekly = lambda *_a: 1 / 0
            assert fresh._weekly(h.conn, 2026) == next_one
        finally:
            for n, m in gone.items():
                sys.modules[n] = m
                setattr(engine, n.split(".")[1], m)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
