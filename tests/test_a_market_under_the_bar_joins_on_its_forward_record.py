"""H24: a market the Most Likely rank bar refuses joins the board when its own forward record at real prices passes
(engine/livebar, 9 December 2026).

The owner: college basketball "is not getting any most likely picks or game report picks or parlays". At noon its board
offered Most Likely 55 priced props and showed 12; all 28 points props were refused for "this market ranks under the
bar", a walk at a trailing-average line with no context. H24 reads the audit's shadow book (the gap log, which journals
every prop offered the board at FanDuel or DraftKings with what the board did with it) forward from 10 December: the
college points rows refused for the rank alone, at the board's floor and under its price cap. At 150 decided rows,
their hit rate less their prices' break-even, interval clear of zero, passes and admits the market; anything else
fails; once decided it is never read again.

    python3 tests/test_a_market_under_the_bar_joins_on_its_forward_record.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()
os.environ.pop("QB_LIVE_BAR", None)

from engine import ledger, likely, livebar as LB                     # noqa: E402

# The walk's figures, as the box's rank store holds them: college points and the NBA's under the bar, rebounds above.
Path(os.environ["QB_MODELS_DIR"], "rank_auc.json").write_text(json.dumps(
    {"cbb:pts": {"auc": 0.571}, "cbb:reb": {"auc": 0.66}, "nba:pts": {"auc": 0.58}}))


def _book():
    d = tempfile.mkdtemp()
    return ledger.connect(Path(d) / "shadow.db")


def _row(conn, i, *, sport="cbb", market="pts", date="2026-12-11", odds=-120, ours=0.62, status="won",
         evidence="unranked", category="gap"):
    conn.execute("INSERT INTO bets (game_day, ts, sport, date, player, market, side, line, book, odds, hit_prob, "
                 "stake_units, stake_dollars, status, category, evidence) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (date, "2026-12-11T15:00:00", sport, date, f"Player {i}", market, "UNDER", 14.5, "FanDuel", odds,
                  ours, 1.0, 0.0, status, category, evidence))


_SEQ = [0]


def _fill(conn, wins, losses, **kw):
    """``wins`` won and ``losses`` lost rows, each its own player (the journal keeps one row a pick)."""
    for status, n in (("won", wins), ("lost", losses)):
        for _ in range(n):
            _SEQ[0] += 1
            _row(conn, f"n{_SEQ[0]}", status=status, **kw)
    conn.commit()


def _fresh_store():
    p = Path(os.environ["QB_MODELS_DIR"]) / LB.STORE
    if p.exists():
        p.unlink()
    LB._CACHE.update(mtime=None, doc={})


def test_the_price_to_beat():
    assert abs(LB.break_even(-120) - 120 / 220) < 1e-12
    assert abs(LB.break_even(150) - 100 / 250) < 1e-12
    assert LB.break_even(-100) == 0.5 and LB.break_even(None) is None and LB.break_even(50) is None


def test_the_rows_are_the_refused_points_rows_the_board_would_have_shown_forward_only():
    c = _book()
    _fill(c, 3, 2)                                            # counted: 5
    _row(c, "nba", sport="nba")                               # another league
    _row(c, "reb", market="reb")                              # another market
    _row(c, "shown", evidence="shown")                        # the board showed it
    _row(c, "early", date="2026-12-09")                       # before the registered day
    _row(c, "floor", ours=0.54)                               # under the board's floor (likely.MIN_PROB)
    _row(c, "heavy", odds=-260)                               # past the board's cap (likely.HEAVIEST_PRICE)
    _row(c, "open", status="open")                            # not decided
    _row(c, "loose", category="loose")                        # the near-miss book, not the gap log
    _row(c, "fair", evidence="unranked; fair=book")           # the gap log's note on where the fair came from
    c.commit()
    rs = LB.rows(c, "cbb", "pts", LB.REGISTERED[("cbb", "pts")])
    assert len(rs) == 6, rs
    assert sum(r["won"] for r in rs) == 4


def test_waiting_then_a_pass_beats_the_price_and_a_record_at_the_price_fails():
    st, words = LB.verdict([{"odds": -110, "ours": 0.6, "won": True}] * 149)
    assert st == "waiting" and words == "waiting: 149 of 150 decided rows"
    good = [{"odds": -115, "ours": 0.62, "won": i < 110} for i in range(150)]     # 73.3% against 53.5%
    st, words = LB.verdict(good)
    assert st == "pass", words
    assert words.startswith("passes: 110 of 150 won (73.3%) against 53.5% to break even"), words
    # The control: hitting at the price is no reason to show a market the walk cannot rank.
    even = [{"odds": -110, "ours": 0.6, "won": i < 79} for i in range(150)]      # 52.7% against 52.4%
    st, words = LB.verdict(even)
    assert st == "fail" and words.startswith("fails: 79 of 150 won (52.7%)") and "the bar stands" in words, words


def test_refresh_keeps_a_decided_verdict_and_never_reads_it_again():
    _fresh_store()
    c = _book()
    _fill(c, 40, 20)
    got = LB.refresh(c, today="2026-12-15")
    assert got["cbb:pts"]["state"] == "waiting" and "read_on" not in got["cbb:pts"]
    _fill(c, 80, 10)                                          # 150 decided: 120-30
    got = LB.refresh(c, today="2026-12-20")
    assert got["cbb:pts"]["state"] == "pass" and got["cbb:pts"]["read_on"] == "2026-12-20", got
    _fill(c, 0, 400)                                          # a collapse after the verdict
    again = LB.refresh(c, today="2026-12-30")
    assert again["cbb:pts"] == got["cbb:pts"], "a decided verdict is never read again"


def test_a_pass_admits_the_market_to_the_board_and_nothing_else():
    _fresh_store()
    assert likely.rankable("reb", "cbb") is True, "measured at the bar: as before"
    assert likely.rankable("pts", "cbb") is False, "under the bar, no verdict: refused as before"
    LB.save({"cbb:pts": {"state": "waiting", "words": "waiting: 12 of 150 decided rows", "at": "2026-12-12"}})
    assert likely.rankable("pts", "cbb") is False, "waiting admits nothing"
    LB.save({"cbb:pts": {"state": "pass", "words": "passes", "at": "2026-12-20", "read_on": "2026-12-20"}})
    os.utime(Path(os.environ["QB_MODELS_DIR"]) / LB.STORE, None)
    assert likely.rankable("pts", "cbb") is True
    # The control: another league under the same bar, and an unregistered market, are not admitted by it.
    assert likely.rankable("pts", "nba") is False
    LB.save({"cbb:pts": {"state": "pass"}, "nba:pts": {"state": "pass"}})
    assert likely.rankable("pts", "nba") is False, "only a registered market reads a verdict"
    os.environ["QB_LIVE_BAR"] = "off"
    try:
        assert likely.rankable("pts", "cbb") is False, "the switch off admits nothing whatever the verdict"
    finally:
        os.environ.pop("QB_LIVE_BAR", None)
    LB.save({"cbb:pts": {"state": "fail", "words": "fails", "read_on": "2026-12-20"}})
    os.utime(Path(os.environ["QB_MODELS_DIR"]) / LB.STORE, None)
    LB._CACHE.update(mtime=None)
    assert likely.rankable("pts", "cbb") is False, "a fail leaves the bar as it stands"
    _fresh_store()


def test_the_board_refuses_under_the_bar_until_the_pass():
    _fresh_store()
    census = {}
    row = {"market": "pts", "player": "Player X", "side": "UNDER", "line": 14.5, "odds": -120, "hit_prob": 0.66,
           "book": "FanDuel", "has_market": True}
    assert likely.from_prop(row, lambda m: False, census=census, sport="cbb") is None
    assert census == {likely.UNDER_BAR: 1}, census
    LB.save({"cbb:pts": {"state": "pass", "read_on": "2026-12-20"}})
    census = {}
    likely.from_prop(row, lambda m: False, census=census, sport="cbb")
    assert likely.UNDER_BAR not in census, "admitted: the rank bar no longer refuses it"
    _fresh_store()


def test_the_shadow_books_own_grade_reads_it_and_the_box_can_ask():
    sb = (ROOT / "engine" / "shadowbook.py").read_text(encoding="utf-8")
    chore = sb[sb.index("def settle_due("):sb.index("def heartbeat(")]
    assert chore.index("graded = ledger.settle_from_history(sconn, hconn)") < chore.index("livebar.refresh(sconn)"), \
        "read on the shadow file's fresh grades"
    assert "livebar" not in (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8"), \
        "never inside the journal's own pass (the shadow book's rule)"
    hc = (ROOT / "homecheck.py").read_text(encoding="utf-8")
    assert '"livebar": (livebar, ' in hc and "_lb.report(sconn)" in hc
    assert "homecheck.py livebar" in (ROOT / "docs" / "RUN_NEXT.md").read_text(encoding="utf-8")
    assert "else PASSED if likely.side_ranks(market, sport, side) else UNRANKED)" in sb   # one side: H24's sided test
    # 14 December 2026: the NBA's markets on trial registered beside it (LB.TRIAL; tests/test_the_nba_new_markets_
    # stand_trial_before_they_reach_a_pick.py).
    assert {k: v for k, v in LB.REGISTERED.items() if k not in LB.TRIAL} == {("cbb", "pts"): "2026-12-10"}
    assert LB.READ_AT == 150


def test_the_heartbeat_says_where_the_test_stands_and_the_live_check_counts_no_picks_in_it():
    from engine import livecheck as LC, shadowbook as SB
    _fresh_store()
    where = Path(tempfile.mkdtemp()) / "shadow.db"
    c = ledger.connect(where)
    _fill(c, 2, 1)
    c.close()
    hb = SB.heartbeat(where)
    assert "h24" not in hb, "nothing read yet, nothing said"
    LB.save({"cbb:pts": {"state": "waiting", "words": "waiting: 3 of 150 decided rows", "at": "2026-12-12"}})
    hb = SB.heartbeat(where)
    assert hb["h24"] == {"cbb:pts": "waiting: 3 of 150 decided rows"}, hb
    assert hb["gap"] == {"won": 2, "lost": 1}
    # the live check counts open picks by log: the test's words are not a log
    assert LC._shadow({"shadow": dict(hb, graded_at=None)}, 2_000_000_000, {}) == []
    _fresh_store()


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
