"""`explain_open` — why an open bet has not settled, and the --why-open CLI.

Ethan, 2026-08-10: "it doesn't seem like the bets settled from last night.
They are still not automatically settling."

"Not settling" has three different fixes and the record page cannot tell
them apart: a READY bet still open means the settle PASS is not running
(server down / nightly job not installed), NO_RESULTS means the ingest
never reached that date, and NO_STATLINE/NO_GRADE_SOURCE mean it cannot
grade from what exists (DNP, name mismatch, preseason props). This pins
that each classification matches what a real settle pass would find, by
reusing the settler's own lookups against the same in-memory fixtures the
settle tests use.
"""

import datetime as _dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import ledger                                       # noqa: E402
from engine import db as hist_db                                # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = _dt.date.today().isoformat()
OLD = "2026-07-24"          # firmly in the past, so the strict window is off


def _conn():
    conn = ledger.connect(":memory:")
    ledger.configure_bankroll(conn, starting=1000, unit_pct=1.0)
    return conn


def _prop(conn, player, date=OLD, market="total_bases"):
    r = {"sport": "mlb", "date": date, "recommendations": [
        {"player": player, "market": market, "side": "UNDER", "line": 2.5,
         "odds": -120, "recommended": True, "grade": "Play",
         "stake_units": 1.0, "edge": 0.05, "confidence": 6.0,
         "win_prob": 0.55}]}
    ledger.log_recommendations(conn, r)


def test_a_bet_with_results_in_reads_ready_not_stuck():
    """The smoking-gun bucket: results are present, so a settle pass WOULD
    close it — if it is still open, the pass is not running."""
    conn = _conn()
    _prop(conn, "Aaron Judge")
    hist = hist_db.connect(":memory:")
    hist_db.upsert_player_logs(hist, [
        {"sport": "mlb", "season": 2026, "period": OLD, "game_id": "g",
         "player": "Aaron Judge", "team": "NYY", "opponent": "BOS",
         "position": "RF", "home": 1, "market": "total_bases", "value": 1.0}])
    rep = ledger.explain_open(conn, hist, today=TODAY)
    assert rep["counts"]["ready"] == 1
    assert rep["total"] == 1
    # And it really would settle — the classification is not a guess.
    assert ledger.settle_from_history(conn, hist, sport="mlb") == 1
    assert ledger.explain_open(conn, hist, today=TODAY)["total"] == 0


def test_no_results_ingested_is_its_own_bucket():
    """An empty history DB is 'ingest has not reached it', not a DNP."""
    conn = _conn()
    _prop(conn, "Mike Trout")
    hist = hist_db.connect(":memory:")
    rep = ledger.explain_open(conn, hist, today=TODAY)
    assert rep["counts"]["no_results"] == 1
    assert rep["counts"]["ready"] == 0


def test_day_ingested_but_player_absent_is_a_missing_statline():
    """Other players logged that day, this one not: a DNP or a name the
    feed spells differently — distinct from 'no results at all'."""
    conn = _conn()
    _prop(conn, "Someone Whodidnotplay")
    hist = hist_db.connect(":memory:")
    hist_db.upsert_player_logs(hist, [
        {"sport": "mlb", "season": 2026, "period": OLD, "game_id": "g",
         "player": "Aaron Judge", "team": "NYY", "opponent": "BOS",
         "position": "RF", "home": 1, "market": "total_bases", "value": 2.0}])
    rep = ledger.explain_open(conn, hist, today=TODAY)
    assert rep["counts"]["no_statline"] == 1
    assert rep["counts"]["no_results"] == 0


def test_a_scheduled_unplayed_game_bet_reads_waiting_not_ready():
    """Found on Ethan's real ledger, first live run: seven NFL W01 game
    bets read READY while --settle all said nothing to settle — the
    schedule ingest writes September's rows in August with NULL scores,
    and a game ROW is not a game RESULT. Back-to-back commands from the
    same tool must not contradict each other."""
    conn = _conn()
    result = {"sport": "nfl", "date": "2026-W01", "recommendations": [],
              "game_bets": [{"bet_type": "total", "recommended": True,
                             "matchup": "ATL @ PIT", "side": "OVER",
                             "line": 44.5,
                             "odds": -110, "win_prob": 0.55, "edge": 0.04,
                             "confidence": 6.0, "grade": "Play",
                             "stake_units": 1.0}]}
    assert ledger.log_recommendations(conn, result) == 1
    hist = hist_db.connect(":memory:")
    hist_db.upsert_games(hist, [
        {"sport": "nfl", "season": 2026, "period": "001",
         "game_id": "ATL@PIT", "home": "PIT", "away": "ATL",
         "home_score": None, "away_score": None, "spread": -3.0,
         "total": 44.5, "roof": "open", "surface": "grass",
         "temp": None, "wind": None, "extra": ""}])
    rep = ledger.explain_open(conn, hist, today=TODAY)
    assert rep["counts"]["ready"] == 0, \
        "a scheduled row with NULL scores must never read ready"
    assert rep["counts"]["waiting"] == 1
    # And once the score is real, the same bet flips to ready.
    hist.execute("UPDATE games SET home_score=24, away_score=17")
    rep2 = ledger.explain_open(conn, hist, today=TODAY)
    assert rep2["counts"]["ready"] == 1


def test_a_game_bet_with_a_final_reads_ready():
    conn = _conn()
    result = {"sport": "mlb", "date": OLD, "recommendations": [],
              "game_bets": [{"bet_type": "moneyline", "recommended": True,
                             "pick": "NYY", "odds": -125, "win_prob": 0.6,
                             "edge": 0.04, "confidence": 6.0, "grade": "Play",
                             "stake_units": 1.0}]}
    ledger.log_recommendations(conn, result)
    hist = hist_db.connect(":memory:")
    hist_db.upsert_games(hist, [
        {"sport": "mlb", "season": 2026, "period": OLD, "game_id": "BOS@NYY",
         "home": "NYY", "away": "BOS", "home_score": 5, "away_score": 3,
         "spread": 0.0, "total": None, "roof": "open", "surface": "grass",
         "temp": None, "wind": None, "extra": ""}])
    rep = ledger.explain_open(conn, hist, today=TODAY)
    assert rep["counts"]["ready"] == 1


def test_todays_finished_but_uningested_bet_is_not_called_ready():
    """A bet dated TODAY with no results must never read 'ready' — that
    would tell the user to run --settle when the game may still be on."""
    conn = _conn()
    _prop(conn, "Shohei Ohtani", date=TODAY)
    hist = hist_db.connect(":memory:")
    rep = ledger.explain_open(conn, hist, today=TODAY)
    assert rep["counts"]["ready"] == 0
    assert rep["counts"]["no_results"] == 1


def test_the_cli_is_wired_and_explains_the_three_fixes():
    src = open(os.path.join(ROOT, "launch.py"), encoding="utf-8").read()
    assert '"--why-open" in argv' in src
    i = src.index("def why_open")
    body = src[i:src.index("\ndef ", i + 10)]
    assert "explain_open" in body
    # Each bucket must name its own fix, or the tool just restates the
    # symptom the user already sees.
    assert "--settle all" in body            # the READY fix
    assert "--check" in body                 # the NO_RESULTS fix


def test_settle_all_with_nothing_by_date_still_runs_the_repair_audit():
    """The doctor's grade-evidence check prescribes --settle all, but
    with no ISO day holding an open pick, settle_all returned before the
    repair pass ever ran — Ethan's first nightly hit exactly that: two
    flagged bets, and the prescribed command said 'Nothing open to
    settle.' The empty branch now runs the audit, which also grades
    week-labelled bets the ISO sweep can never reach."""
    src = open(os.path.join(ROOT, "launch.py"), encoding="utf-8").read()
    i = src.index("def settle_all")
    body = src[i:src.index("\ndef ", i + 10)]
    assert "_repair_sweep()" in body, "the empty branch dead-ends again"
    j = src.index("def _repair_sweep")
    rbody = src[j:src.index("\ndef ", j + 10)]
    for needle in ("settle_from_history", "resettle_mismatches",
                   "parlayledger", "export_json"):
        assert needle in rbody, f"repair audit lost {needle}"


def test_a_football_pick_still_to_be_played_is_not_overdue_in_january():
    """The NFL files a pick under its week, and "2026-W18" is text from before every day of 2027: from New Year's Day
    the two lists the owner reads would have called next Sunday's picks past due. The day is the game's own."""
    from engine import todo
    conn = ledger.connect(":memory:")
    for i, (week, played) in enumerate((("2026-W17", "2026-12-31"), ("2026-W17", "2027-01-03"), ("2026-W18", "2027-01-10"),
                                        ("2026-W18", None))):
        conn.execute("INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, odds, stake_units, status, category) "
                     "VALUES ('t','nfl',?,?,?,'rec_yds','OVER',50.5,-110,1,'open','main')", (week, played, f"P{i}"))
    conn.commit()

    def overdue(today):
        rep = ledger.explain_open(conn, hist_db.connect(":memory:"), today=today)
        told = next(i for i in todo.book_items(conn, today=today) if i.name == "open picks on past days")
        return sorted(x["player"] for v in rep["buckets"].values() for x in v if x["stale"]), told.state, told.evidence
    assert overdue("2026-12-31")[:2] == ([], todo.DONE)
    assert overdue("2027-01-01") == (["P0"], todo.TODO, "1 day(s) before today still hold open picks (4 open in total)")
    assert overdue("2027-01-11")[0] == ["P0", "P1", "P2"], "a pick with no day is not called late either way"
    conn.close()


def test_reasons_table_covers_every_bucket():
    """Every key explain_open can return must have human copy, or the CLI
    prints a bare slug.

    Written as a frozen list of the five buckets that existed the day it
    was written, which asks the opposite question: it passed for a
    missing explanation and failed for a NEW bucket that had one. Adding
    the prediction-market bucket — with its copy, and listed in the CLI's
    print order — turned the suite red. The question is coverage; ask
    coverage.
    """
    import inspect
    import re

    src = inspect.getsource(ledger.explain_open)
    used = set(re.findall(r'buckets\[\s*"([a-z_]+)"', src))
    used |= set(re.findall(r'return\s+"([a-z_]+)"', src))
    missing = used - set(ledger.OPEN_REASONS)
    assert not missing, f"buckets with no human copy: {sorted(missing)}"
    for key, copy in ledger.OPEN_REASONS.items():
        assert copy and copy.strip() != key, key


def test_the_cli_prints_every_bucket_the_table_defines():
    """Copy nobody prints is copy nobody reads: a bucket left out of the
    CLI's print order is silently omitted bets, which is worse than the
    bare slug the table exists to prevent."""
    import inspect

    import launch
    order = inspect.getsource(launch.why_open).split(
        "order = [", 1)[1].split("]", 1)[0]
    for key in ledger.OPEN_REASONS:
        assert f'"{key}"' in order, f"{key} is never printed"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
