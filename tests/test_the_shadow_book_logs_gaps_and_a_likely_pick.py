"""The audit's shadow book logs the gap test's rows and a Likely Pick of the Day, in its own file.

8 December 2026, the audit's section 1.2 (docs/QELLYS_FULL_AUDIT_PROMPT.md): "Start these shadow logs now, each
pre-registered with its pass bar: a Likely POTD next to the current POTD, every league, every day; gap buckets: each
Most Likely row's gap between our chance and the price's chance, saved going forward so 4.6 has forward data as well
as history." The rules are written in docs/AUDIT_2026-12_PLAN.md before a row was logged; engine/shadowbook keeps
them. What is held here:
  * the file is its own, beside the journal (a test that moves the journal moves it), and the journal gets no row:
    the calibration fit and the conformal intervals read every settled journal row whatever its category;
  * the gap log takes a FanDuel or DraftKings prop whose side we give 50% or more within ten points of the market's
    fair for that side (an under's fair is one less the over's), before its game, once a prop a day at its first
    sighting, and says what the board did with it (shown, passed over, unranked) and the market's AUC then;
  * the Likely Pick of the Day is the one board's first row in -200..+120 at a main book, today, before its game,
    once a league a day, at one unit, and never on a day the league names no pick;
  * the grade runs at most every three hours, on the shadow file only, beside the journal's settle pass and never
    inside it; a broken payload never raises into a build; a test's stand-in journal gets no shadow book, and the
    suite keeps its own file; the read prints the buckets, the pick beside the Pick of the Day, and the replay on
    the journal's history.

Run directly: `python3 tests/test_the_shadow_book_logs_gaps_and_a_likely_pick.py`
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import ledger, likely  # noqa: E402
from engine import shadowbook as SH  # noqa: E402

# Tuesday 8 December 2026, 3 PM Eastern; the games tip at 7:30 PM Eastern (00:30Z on the 9th).
NOW = dt.datetime(2026, 12, 8, 20, 0, tzinfo=dt.timezone.utc)
TIP = "2026-12-09T00:30:00Z"


def _rec(player, market="pts", side="OVER", hit=0.60, fc=0.56, book="fanduel", odds=-120, line=20.5, **kw):
    r = {"player": player, "team": "BOS", "market": market, "side": side, "line": line, "book": book, "odds": odds,
         "hit_prob": hit, "fair_consensus": fc, "consensus_books": 5, "fair_prob": None, "has_market": True,
         "game_date": "2026-12-08", "kickoff": TIP, "projection": 22.0}
    r.update(kw)
    return r


def _result(recs, board=(), most_likely=()):
    return {"sport": "nba", "date": "2026-12-08", "recommendations": list(recs),
            "most_likely": list(most_likely), "likely_board": {"rows": list(board)}, "games": []}


class _Sandbox:
    """The journal and the shadow book in a temp folder, and a stand-in for the store of measured AUCs."""

    def __enter__(self):
        self.dir = tempfile.TemporaryDirectory()
        self.keep_db, self.keep_auc = ledger.DEFAULT_DB, likely.rank_auc
        self.keep_env = {k: os.environ.pop(k, None) for k in (SH.SWITCH, SH.PATH_ENV, "QB_MODELS_DIR")}
        ledger.DEFAULT_DB = Path(self.dir.name) / "ledger.db"
        # and the models folder: the shadow book's grade reads H24 (engine/livebar) and keeps its verdict there
        os.environ["QB_MODELS_DIR"] = str(Path(self.dir.name) / "models")
        likely.rank_auc = lambda sport, market: {"pts": 0.72, "reb": 0.64}.get(market)
        return self

    def __exit__(self, *exc):
        ledger.DEFAULT_DB, likely.rank_auc = self.keep_db, self.keep_auc
        os.environ.pop("QB_MODELS_DIR", None)
        for k, v in self.keep_env.items():
            if v is not None:
                os.environ[k] = v
        self.dir.cleanup()


def test_the_buckets_and_the_file():
    assert SH.bucket(-0.10) == "-10 to -5" and SH.bucket(-0.05) == "-5 to 0"
    assert SH.bucket(0.0) == "0 to +5" and SH.bucket(0.0499) == "0 to +5"
    assert SH.bucket(0.05) == "+5 to +10" and SH.bucket(0.10) == "+5 to +10"
    assert SH.bucket(0.1001) is None and SH.bucket(-0.1001) is None and SH.bucket(None) is None
    with _Sandbox() as box:
        assert SH.path() == Path(box.dir.name) / "shadow.db", "beside the journal, wherever a test puts it"
        os.environ[SH.PATH_ENV] = str(Path(box.dir.name) / "elsewhere.db")
        try:
            assert SH.path() == Path(box.dir.name) / "elsewhere.db"
        finally:
            os.environ.pop(SH.PATH_ENV)


def test_the_gap_log_takes_the_main_books_props_inside_ten_points():
    recs = [
        _rec("Shown Over", hit=0.60, fc=0.56),                       # +4 -> "0 to +5", on the list
        _rec("Passed Under", market="reb", side="UNDER", hit=0.58, fc=0.40, line=8.5),  # fair 0.60 -> -2
        _rec("Unranked", market="stl", hit=0.62, fc=0.55, line=1.5),  # +7, no measured AUC
        _rec("Other Book", book="betmgm"),
        _rec("Proxy Book", book="proxy"),
        _rec("Too Unlikely", hit=0.45, fc=0.40),
        _rec("Too Far", hit=0.75, fc=0.60),
        _rec("Game Row", market="total", line=221.5),
        _rec("Yes No", market="anytime_td", line=0.5),
        _rec("Started", kickoff="2026-12-08T19:00:00Z"),
        _rec("Sharp No Field", fc=None, sharp_anchored=True, raw_prob=0.61, fair_prob=0.52),
        _rec("Book Fair", fc=None, side="UNDER", hit=0.57, fair_prob=0.55, line=21.5),
        _rec("Unpriced", has_market=False),
    ]
    with _Sandbox():
        got = {g["row"]["player"]: g for g in SH.gap_rows(
            _result(recs, most_likely=[{"player": "Shown Over", "market": "pts"}]), "nba", now=NOW)}
    assert set(got) == {"Shown Over", "Passed Under", "Unranked", "Book Fair"}, sorted(got)
    assert got["Shown Over"]["bucket"] == "0 to +5" and got["Shown Over"]["status"] == SH.SHOWN
    assert abs(got["Passed Under"]["gap"] - (-0.02)) < 1e-9 and got["Passed Under"]["status"] == SH.PASSED
    assert got["Unranked"]["bucket"] == "+5 to +10" and got["Unranked"]["status"] == SH.UNRANKED
    # The bet book's own fair stands in when the card had no field, stored as the over's and said so.
    assert got["Book Fair"]["book_fair"] and abs(got["Book Fair"]["fair_over"] - 0.45) < 1e-9
    assert abs(got["Book Fair"]["gap"] - 0.02) < 1e-9


def test_each_prop_is_logged_once_a_day_in_the_shadow_file_and_never_in_the_journal():
    with _Sandbox() as box:
        first = _result([_rec("Jayson Tatum"), _rec("Jaylen Brown", hit=0.57, fc=0.55)])
        # The alt rung joined the book on 9 December 2026 (S4; tests/test_the_alt_rung_is_kept_in_shadow.py).
        # S5 and S6 (9 December 2026) count their own rows; these builds write none
        assert SH.journal(first, "nba", now=NOW) == {"gap": 2, "potd": 0, "alt": 0, "shape": 0, "reads": 0}
        # A later build re-quotes Tatum a point higher at another price: the first sighting is the row.
        later = _result([_rec("Jayson Tatum", line=21.5, odds=-105, hit=0.58, fc=0.53)])
        assert SH.journal(later, "nba", now=NOW) == {"gap": 0, "potd": 0, "alt": 0, "shape": 0, "reads": 0}
        sconn = SH.connect()
        rows = {r["player"]: r for r in sconn.execute("SELECT * FROM bets WHERE category='gap'")}
        t = rows["Jayson Tatum"]
        assert (t["line"], t["odds"], t["grade"], t["status"], t["stake_units"], t["stake_dollars"]) == \
            (20.5, -120, "0 to +5", "open", 1.0, 0.0)
        assert abs(t["edge"] - 0.04) < 1e-9 and abs(t["hit_prob"] - 0.60) < 1e-9
        assert t["evidence"] == SH.PASSED and abs(t["confidence"] - 0.72) < 1e-9 and t["fair_consensus"] == 0.56
        assert t["game_day"] == "2026-12-08" and t["team"] == "BOS" and t["lead_min"] > 0
        sconn.close()
        main = ledger.connect(Path(box.dir.name) / "ledger.db")
        assert main.execute("SELECT COUNT(*) FROM bets").fetchone()[0] == 0, "the journal is never written"
        main.close()


def _brow(player, odds, tier="top", book="draftkings", prob=0.62, **kw):
    r = {"player": player, "team": "BOS", "market": "pts", "side": "OVER", "line": 20.5, "odds": odds,
         "book": book, "model_prob": prob, "implied_prob": 0.55, "tier": tier, "game_date": "2026-12-08",
         "kickoff": TIP}
    r.update(kw)
    return r


def test_the_likely_pick_is_the_one_boards_first_row_in_the_band_once_a_day():
    board = [_brow("Too Heavy", -250), _brow("Not Main", 110, book="betmgm"),
             _brow("Started", -130, kickoff="2026-12-08T19:00:00Z"), _brow("Reserve", -140, reserve=True),
             _brow("Tomorrow", -125, game_date="2026-12-09"), _brow("The Pick", 110, tier="strong"),
             _brow("Runner Up", -150, tier="look")]
    with _Sandbox():
        pick, why = SH.likely_pick(_result([], board=board), "nba", now=NOW)
        assert pick["player"] == "The Pick" and not why
        got = SH.journal(_result([], board=board), "nba", now=NOW)
        # S6 (9 December 2026) logs each board row not yet started with its reads: six of the seven
        assert got == {"gap": 0, "potd": 1, "alt": 0, "shape": 0, "reads": 6}, got
        # A later build with a different first row the same day names nothing new.
        assert SH.journal(_result([], board=[_brow("Later Pick", -110)]), "nba", now=NOW)["potd"] == 0
        sconn = SH.connect()
        rows = sconn.execute("SELECT player, odds, stake_units, grade, game_day FROM bets "
                             "WHERE category='potd_likely'").fetchall()
        assert [tuple(r) for r in rows] == [("The Pick", 110, 1.0, "Likely POTD", "2026-12-08")]
        sconn.close()
        # Out of the band everywhere: no pick, and the reason says the band.
        none, why = SH.likely_pick(_result([], board=[_brow("Heavy", -260)]), "nba", now=NOW)
        assert none is None and "-200..+120" in why
        # The NFL names a pick on Monday, Thursday and Sunday only; this is a Tuesday.
        none, why = SH.likely_pick(_result([], board=board), "nfl", now=NOW)
        assert none is None and "names a pick" in why


def test_a_broken_payload_never_raises_and_the_switch_writes_nothing():
    with _Sandbox() as box:
        got = SH.journal({"recommendations": 5, "likely_board": "x"}, "nba", now=NOW)
        assert "error" in got and SH.say(got).startswith("⚠️")
        os.environ[SH.SWITCH] = "off"
        try:
            assert SH.journal(_result([_rec("Jayson Tatum")]), "nba", now=NOW) == {"off": True}
        finally:
            os.environ.pop(SH.SWITCH)
        assert SH.say({"gap": 0, "potd": 0}) == ""
        assert SH.say({"gap": 3, "potd": 1}) == ("Shadow book: 3 gap row(s), the Likely Pick of the Day on paper "
                                                 "(engine/shadowbook).")
        assert not (Path(box.dir.name) / "ledger.db").exists() or \
            ledger.connect(Path(box.dir.name) / "ledger.db").execute("SELECT COUNT(*) FROM bets").fetchone()[0] == 0


def test_the_grade_runs_on_the_shadow_file_at_most_every_three_hours():
    seen = []
    keep = ledger.settle_from_history
    with _Sandbox() as box:
        assert SH.settle_due(1000.0, hconn=object()) is None, "nothing written yet: nothing to grade"
        SH.journal(_result([_rec("Jayson Tatum")]), "nba", now=NOW)
        ledger.settle_from_history = lambda conn, hconn, sport=None: seen.append(
            conn.execute("PRAGMA database_list").fetchone()[2]) or 7
        try:
            assert SH.settle_due(1000.0, hconn=object()) == 7, "the first grade"
            assert SH.settle_due(1000.0 + 60, hconn=object()) is None, "not due"
            assert SH.settle_due(1000.0 + SH.SETTLE_EVERY_S + 1, hconn=object()) == 7
            assert SH.settle_due(1000.0 + SH.SETTLE_EVERY_S + 2, hconn=object(), force=True) == 7
        finally:
            ledger.settle_from_history = keep
        assert len(seen) == 3 and all(Path(p).name == "shadow.db" and Path(p).parent == Path(box.dir.name)
                                      for p in seen), seen
    src = (ROOT / "launch.py").read_text(encoding="utf-8")
    chore = src[src.index("def _run_autosettle"):src.index("def why_live")]
    assert "_shadow.settle_due(force=force)" in chore, "graded beside the journal's settle pass"
    assert "shadowbook" not in (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8"), \
        "never inside the journal's own pass"


def test_a_stand_in_journal_gets_no_shadow_book():
    keep = ledger.connect
    with _Sandbox() as box:
        stand_in = ledger.connect(Path(box.dir.name) / "stand-in.db")
        ledger.connect = lambda *a, **k: stand_in
        try:
            assert SH.journal(_result([_rec("Jayson Tatum")]), "nba", now=NOW)["off"] is True
            assert SH.settle_due(1000.0, hconn=object()) is None
            assert stand_in.execute("SELECT COUNT(*) FROM bets").fetchone()[0] == 0, "still open, nothing in it"
        finally:
            ledger.connect = keep
        assert not (Path(box.dir.name) / "shadow.db").exists()
        stand_in.close()
    run = (ROOT / "run_tests.py").read_text(encoding="utf-8")
    assert 'env["QB_SHADOW_DB"] = os.path.join(sandbox, "shadow.db")' in run, "the suite's own file, never data/"


def test_the_read_prints_the_buckets_the_pick_and_the_replay():
    with _Sandbox() as box:
        SH.journal(_result([_rec("A", hit=0.60, fc=0.56), _rec("B", hit=0.61, fc=0.57),
                            _rec("C", market="reb", hit=0.52, fc=0.60, line=8.5)],
                           board=[_brow("The Pick", 110)]), "nba", now=NOW)
        sconn = SH.connect()
        for player, status, pnl in (("A", "won", 0.833), ("B", "lost", -1.0), ("C", "lost", -1.0),
                                    ("The Pick", "won", 1.1)):
            sconn.execute("UPDATE bets SET status=?, pnl_units=? WHERE player=?", (status, pnl, player))
        sconn.commit()
        main = ledger.connect(Path(box.dir.name) / "ledger.db")
        for i, (cat, grade, odds, prob, status, pnl, day) in enumerate([
                ("board", "Worth a look", -110, 0.70, "lost", -1.0, "2026-12-01"),
                ("board", "Top pick", -150, 0.60, "won", 0.667, "2026-12-01"),
                ("likely", None, -300, 0.80, "won", 0.33, "2026-12-01"),
                ("potd", None, 105, 0.50, "lost", -1.0, "2026-12-01"),
                ("potd", None, 110, 0.50, "won", 1.1, "2026-12-08")]):
            main.execute("INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, book, odds, "
                         "hit_prob, grade, stake_units, status, pnl_units, category, fair_consensus) "
                         "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (f"2026-12-01T1{i}:00", "nba", day, day, f"P{i}", "pts", "OVER", 20.5, "FanDuel", odds,
                          prob, grade, 1.0, status, pnl, cat, 0.55))
        main.commit()
        before = (sconn.total_changes, main.total_changes)
        text = "\n".join(homecheck.shadow(sconn, main))
        assert (sconn.total_changes, main.total_changes) == before, "the read writes nothing"
        assert "settled 3, open 0" in text
        assert "0 to +5: n 2 · hit 50.0%" in text and "-10 to -5: n 1 · hit 0.0%" in text
        assert "passed over: n 2" in text and "0 to +10, AUC 0.70+: n 2" in text
        assert "NBA likely (1 days): n 1 · hit 100.0%" in text and "NBA the POTD, same days: n 1" in text
        # The replay takes the Top pick over the likelier Worth a look, and leaves the -300 out of the band.
        assert "NBA replayed (1 days): n 1 · hit 100.0%" in text, text
        assert "NBA the POTD, all its days: n 2" in text
        sconn.close()
        main.close()
    assert homecheck.CHECKS["shadow"][2] is False


def test_the_heartbeat_counts_the_shadow_book():
    with _Sandbox():
        assert SH.heartbeat() is None, "no file yet"
        SH.journal(_result([_rec("Jayson Tatum"), _rec("Jaylen Brown")], board=[_brow("The Pick", 110)]), "nba",
                   now=NOW)
        sconn = SH.connect()
        sconn.execute("UPDATE bets SET status='won' WHERE player='Jayson Tatum'")
        sconn.commit()
        sconn.close()
        hb = SH.heartbeat()
    # S6 (9 December 2026) keeps the Likely pick's reads beside it, counted with the rest
    assert hb == {"gap": {"open": 1, "won": 1}, "potd_likely": {"open": 1}, "reads": {"open": 1},
                  "graded_at": None}, hb
    src = (ROOT / "launch.py").read_text(encoding="utf-8")
    assert '"shadow": _shadow_public(),' in src and "shadowbook.heartbeat()" in src

def test_the_live_check_says_when_the_shadow_book_stops_grading():
    from engine import livecheck as LC
    now = 2_000_000_000
    stale = {"shadow": {"gap": {"open": 40, "won": 3}, "graded_at": now - 13 * 3600}}
    got = LC._shadow(stale, now, {})
    assert len(got) == 1 and got[0]["level"] == LC.WARN and "holds 40 open picks" in got[0]["what"], got
    assert "has never graded" in LC._shadow({"shadow": {"potd_likely": {"open": 1}, "graded_at": None}}, now, {})[0]["what"]
    assert LC._shadow({"shadow": {"gap": {"open": 40}, "graded_at": now - 3600}}, now, {}) == []
    assert LC._shadow({"shadow": {"gap": {"won": 2}, "graded_at": None}}, now, {}) == [], "nothing open, nothing to grade"
    assert LC._shadow({"shadow": None}, now, {}) == [] and LC.RULES["shadow"] is LC._shadow


def test_every_league_build_journals_the_shadow_book():
    # 14 December 2026: the NBA's markets on trial ride along for the gap log alone (engine/livebar.on_trial).
    for name, call in (("nba_build.py", "_shadow.journal(dict(out, trial_rows=trial_rows), args.league, args.date)"),
                       ("cfb_build.py", '_shadow.journal(out, "cfb", args.date)'),
                       ("mlb_build.py", '_shadow.journal(result, "mlb", args.date)'),
                       ("nfl_build.py", '_shadow.journal(result, "nfl", result.get("date", ""))'),
                       ("nhl_build.py", "shadowbook.journal(out, SPORT, date)")):
        assert call in (ROOT / name).read_text(encoding="utf-8"), name


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
