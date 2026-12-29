"""The first-touchdown grade opens the season's play-by-play when it can grade something (engine/firsttd.settle).

A season's play-by-play is about 98 MB, and while one NFL first-touchdown bet was open every settle pass, five minutes
apart, parsed all of it: 9.4 and 5.2 seconds of a pass on the box's one processor in the two health files of 28
December, for a file that is fetched once a day. A pass keeps which games the file says are over now, and these hold:

  * a second pass over the same file reads nothing while none of the open bets' games is over in it, a bet posted
    since included;
  * the file is read again when it changes, when an open bet's game is over in it (a new bet, or one the journal did
    not take), when the code that reads it changes, and when it is past its day, which is when it is asked for again;
  * a file swapped while it was being read, or fetched on the way, is not taken for the one that was read;
  * over a made-up month of passes, new bets and new files, the bets grade on the same pass with the same results as
    when every pass read the file, and the settle pass keeps the note from one process to the next.
"""

import contextlib
import csv
import gzip
import inspect
import io
import json
import os
import random
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import firsttd as F                            # noqa: E402
from engine import ledger, logcache                        # noqa: E402
from engine.sources import fetch, nflpbp                   # noqa: E402

COLS = ["game_id", "season", "season_type", "week", "home_team", "away_team", "posteam", "touchdown", "td_team",
        "td_player_name", "td_player_id", "pass_touchdown", "rush_touchdown", "desc"]
#: Whether this code keeps a note between passes (a control runs the code that had none).
KEEPS = "kept" in inspect.signature(F.settle).parameters


def _game(week, home, away, scorer=None, over=True, kind="REG"):
    """A game's plays: a kickoff, its first touchdown (``(player, club)``, or none), and its last play once over."""
    base = {"game_id": f"2026_{week:02d}_{away}_{home}", "season": "2026", "season_type": kind, "week": str(week),
            "home_team": home, "away_team": away, "posteam": home, "touchdown": "0", "desc": "kicks off"}
    plays = [dict(base)]
    if scorer:
        plays.append({**base, "posteam": scorer[1], "touchdown": "1", "td_team": scorer[1],
                      "td_player_name": scorer[0], "rush_touchdown": "1", "desc": "TOUCHDOWN"})
    return plays + ([{**base, "desc": "END GAME"}] if over else [])


def _csv(*games):
    out = io.StringIO()
    w = csv.DictWriter(out, COLS, restval="NA")
    w.writeheader()
    w.writerows(p for g in games for p in g)
    return out.getvalue()


class _Site:
    """The cached file in a folder of its own, a journal, and the note as the settle state's file keeps it."""

    def __init__(self):
        self.dir = Path(tempfile.mkdtemp())
        self.conn = ledger.connect(self.dir / "ledger.db")
        self.note, self.reads, self.clock = "{}", 0, time.time_ns() - 3600 * 10 ** 9
        self.file = self.dir / "cache" / "pbp_2026.csv"

    @contextlib.contextmanager
    def open(self):
        real = (fetch.CACHE_DIR, nflpbp.load_pbp_rows, fetch.urllib.request.urlopen)

        def read(season, columns=None):
            self.reads += 1
            return real[1](season, columns=columns)

        def refused(*_a, **_k):
            raise OSError("no network here")
        fetch.CACHE_DIR, nflpbp.load_pbp_rows, fetch.urllib.request.urlopen = self.file.parent, read, refused
        self.file.parent.mkdir(exist_ok=True)
        try:
            yield self
        finally:
            fetch.CACHE_DIR, nflpbp.load_pbp_rows, fetch.urllib.request.urlopen = real
            self.conn.close()

    def publish(self, *games):
        """The day's file, swapped in as a fetch does (`fetch.fetch_text`)."""
        tmp = self.file.with_name("new")
        tmp.write_text(_csv(*games), encoding="utf-8")
        self.clock += 10 ** 9
        os.utime(tmp, ns=(self.clock, self.clock))
        os.replace(tmp, self.file)

    def bet(self, week, *men):
        return ledger.log_longshots(self.conn, {"sport": "nfl", "date": f"2026-W{week:02d}", "long_shots": [
            {"player": p, "team": t, "market": "first_td", "odds": 1100, "book": "DraftKings", "model_prob": 0.09,
             "edge": 0.01, "grade": "First TD"} for p, t in men]})

    def settle(self, reads):
        """One pass in a process of its own: how many bets it graded, having read the file ``reads`` times."""
        self.reads, note = 0, json.loads(self.note)
        n = F.settle(self.conn, **({"kept": note} if KEEPS else {}))
        self.note = json.dumps(note)
        assert self.reads == reads, f"the file was read {self.reads} times for {reads}"
        return n

    def said(self):
        return {(r[0], r[1]): r[2] for r in self.conn.execute("SELECT player, date, status FROM bets")}


W16 = _game(16, "DET", "MIN", ("J.Gibbs", "DET"))
W17 = _game(17, "GB", "DET", ("J.Jacobs", "GB"))
W17_ON = _game(17, "GB", "DET", ("J.Jacobs", "GB"), over=False)


def test_a_file_with_nothing_to_grade_is_read_once():
    with _Site().open() as s:
        s.publish(W16, W17_ON)
        assert s.settle(0) == 0, "no bet, no file"
        s.bet(17, ("Jahmyr Gibbs", "DET"), ("Josh Jacobs", "GB"))
        assert s.settle(1) == 0 and s.settle(0) == 0
        # A bet posted since, on a game still ahead, needs no look either.
        s.bet(17, ("Jayden Reed", "GB"))
        s.bet(18, ("Jahmyr Gibbs", "DET"))
        assert s.settle(0) == 0
        assert set(s.said().values()) == {"open"}


def test_a_new_file_is_read_and_grades_what_it_can():
    with _Site().open() as s:
        s.publish(W16, W17_ON)
        s.bet(17, ("Jahmyr Gibbs", "DET"), ("Josh Jacobs", "GB"))
        s.bet(18, ("Jahmyr Gibbs", "DET"))
        s.settle(1)
        s.publish(W16, W17)
        assert s.settle(1) == 2
        assert s.said() == {("Jahmyr Gibbs", "2026-W17"): "lost", ("Josh Jacobs", "2026-W17"): "won",
                            ("Jahmyr Gibbs", "2026-W18"): "open"}
        assert s.settle(0) == 0, "week 18 is still ahead, and week 17 is graded"
        # A bet filed after its game: the same file can grade it, so it is read.
        s.bet(17, ("David Montgomery", "DET"))
        assert s.settle(1) == 1 and s.said()[("David Montgomery", "2026-W17")] == "lost"
        # A bet put right (another week, another club) is asked about as it stands now.
        s.conn.execute("UPDATE bets SET date='2026-W16' WHERE status='open'")
        assert s.settle(1) == 1 and s.said()[("Jahmyr Gibbs", "2026-W16")] == "won"


def test_the_same_size_and_a_new_time_is_a_new_file():
    with _Site().open() as s:
        s.publish(W16, W17_ON)
        s.bet(18, ("Jahmyr Gibbs", "DET"))
        s.settle(1)
        s.publish(W16, W17_ON)
        s.settle(1)
        s.settle(0)
        # The same time and another size, too.
        s.clock -= 10 ** 9
        s.publish(W16, W17)
        s.settle(1)
        s.settle(0)


def test_a_file_past_its_day_is_asked_for_again():
    with _Site().open() as s:
        s.publish(W16, W17_ON)
        s.bet(17, ("Josh Jacobs", "GB"))
        s.settle(1)
        old = time.time_ns() - (nflpbp.PBP_TTL + 60) * 10 ** 9
        os.utime(s.file, ns=(old, old))
        asked = []
        body = {"plays": None}

        def answers(req, timeout=None):
            asked.append(req.full_url)
            if body["plays"] is None:
                raise OSError("no network here")
            return io.BytesIO(gzip.compress(_csv(*body["plays"]).encode()))
        fetch.urllib.request.urlopen = answers
        # Refused: every pass asks, and reads the old copy, as it always did.
        s.settle(1)
        s.settle(1)
        assert len(asked) == 2, asked
        body["plays"] = (W16, W17_ON)
        s.settle(1)                                        # fetched on the way: not taken for the one on file before
        s.settle(1)
        s.settle(0)
        assert len(asked) == 3
        # The next day's file has the game over.
        os.utime(s.file, ns=(old, old))
        body["plays"] = (W16, W17)
        assert s.settle(1) == 1 and s.said() == {("Josh Jacobs", "2026-W17"): "won"} and s.settle(0) == 0


def test_a_file_swapped_while_it_is_read_is_looked_at_again():
    with _Site().open() as s:
        s.publish(W16, W17_ON)
        s.bet(17, ("Josh Jacobs", "GB"))
        inner = nflpbp.load_pbp_rows

        def swapped(season, columns=None):
            plays = list(inner(season, columns=columns))
            s.publish(W16, W17)                            # another process's fetch lands while this one reads
            return plays
        nflpbp.load_pbp_rows = swapped
        assert s.settle(1) == 0
        nflpbp.load_pbp_rows = inner
        assert s.settle(1) == 1 and s.said() == {("Josh Jacobs", "2026-W17"): "won"}


def test_a_verdict_the_journal_did_not_take_is_tried_again():
    with _Site().open() as s:
        s.publish(W16, W17)
        s.bet(17, ("Josh Jacobs", "GB"))
        real = ledger.settle
        ledger.settle = lambda *_a, **_k: 0
        try:
            assert s.settle(1) == 0 and s.settle(1) == 0
        finally:
            ledger.settle = real
        assert s.settle(1) == 1 and s.settle(0) == 0


def test_new_code_reads_it_again():
    with _Site().open() as s:
        s.publish(W16, W17_ON)
        s.bet(17, ("Josh Jacobs", "GB"))
        real = logcache.code_hash
        for f in (F.__file__, nflpbp.__file__):
            s.settle(1)
            s.settle(0)
            logcache.code_hash = lambda p, f=f: real(p) + ("new" if p == f else "")
            try:
                s.settle(1)
                s.settle(0)
            finally:
                logcache.code_hash = real


def test_a_month_of_passes_grades_the_same_bets_on_the_same_pass():
    clubs = ["DET", "MIN", "GB", "CHI", "KC", "BUF", "NYJ", "MIA"]
    for seed in range(4):
        rng = random.Random(seed)
        state = {wk: [(clubs[i], clubs[i + 1], None, 0) for i in range(0, 8, 2)] for wk in (14, 15, 16, 17)}
        with _Site().open() as s:
            twin = ledger.connect(s.dir / "twin.db")        # the same bets, graded off the file on every pass
            plays = lambda: [g for wk, games in state.items() for h, a, who, stage in games if stage  # noqa: E731
                             for g in [_game(wk, h, a, who, over=stage == 2)]]
            s.publish(*plays())
            looked = passes = graded = 0
            for _step in range(100):
                what = rng.random()
                if what < 0.12:                             # a day's file: some games started, some ended
                    for wk, games in state.items():
                        for i, (h, a, who, stage) in enumerate(games):
                            if stage < 2 and rng.random() < 0.6 / (wk - 13):
                                team = rng.choice([h, a])
                                who = who or (rng.choice([(f"A.{team}", team), (f"B.{team}", team), None]))
                                games[i] = (h, a, who, stage + 1)
                    s.publish(*plays())
                elif what < 0.3:                            # a board posts
                    wk, team = rng.choice([14, 15, 16, 17]), rng.choice(clubs)
                    man = rng.choice(["Al", "Bo"]) + " " + team.title()
                    s.bet(wk, (man, team))
                    own, s.conn = s.conn, twin
                    s.bet(wk, (man, team))
                    s.conn = own
                else:
                    s.reads, note = 0, json.loads(s.note)
                    n = F.settle(s.conn, **({"kept": note} if KEEPS else {}))
                    s.note, looked, passes = json.dumps(note), looked + s.reads, passes + 1
                    graded += n
                    assert n == F.settle(twin, plays_for=lambda season: nflpbp.load_pbp_rows(season, columns=F._PLAY_COLS))
                    q = "SELECT date, player, team, status, pnl_units FROM bets ORDER BY date, player, team"
                    assert list(map(tuple, s.conn.execute(q))) == list(map(tuple, twin.execute(q))), (seed, _step)
            twin.close()
            assert graded >= 8 and passes > 50, (seed, graded, passes)
            assert looked < passes / 2, f"seed {seed}: the file was read on {looked} of {passes} passes, {graded} graded"


def test_the_settle_pass_keeps_the_note_between_processes():
    from engine import db, ingest, maintenance as M
    real = {}

    def put(module, name, value):
        real[(module, name)] = getattr(module, name)
        setattr(module, name, value)
    with _Site().open() as s:
        s.publish(W16, W17_ON)
        import datetime
        today = datetime.date(2026, 12, 29)
        s.bet(17, ("Josh Jacobs", "GB"))
        s.conn.execute("UPDATE bets SET game_day='2026-12-27'")
        s.conn.commit()
        path = s.dir / "ledger.db"
        said: list = []
        try:
            put(ledger, "connect", lambda p=None, _real=ledger.connect: _real(path))
            put(db, "connect", lambda p=None: None)
            put(F, "settle_espn", lambda lconn: 0)
            put(ingest, "ingest_mlb_results", lambda *a, **k: {"games": 0})
            put(ledger, "settle_from_history", lambda *a, **k: 0)
            put(ledger, "auto_void_unplayed", lambda *a, **k: [])
            put(ledger, "settle_predmarket", lambda *a, **k: {"settled": 0, "voided": 0, "checked": 0})
            put(ledger, "export_json", lambda *a, **k: None)
            put(M, "ingest_for_open_bets", lambda *a, **k: {"games": 0})
            put(M, "_learn_due", lambda *a: False)
            state = s.dir / "maintenance.json"
            for n, reads in enumerate((1, 0, 0)):
                s.reads = 0
                M.settle_open(log=said.append, state_path=state, today=today, now=1000.0 + 400 * n, force=True)
                assert s.reads == reads, (n, s.reads, said)
            assert not [x for x in said if "first-touchdown" in x], said
            s.publish(W16, W17)
            assert M.settle_open(log=said.append, state_path=state, today=today, now=3000.0, force=True) == 1
            assert any("First-touchdown bets graded: 1" in x for x in said), said
        finally:
            for (module, name), value in real.items():
                setattr(module, name, value)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
