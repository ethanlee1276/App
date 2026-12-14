"""H24's second registration: the NBA's points-family UNDERS, read as one test, admitted alone when their forward record
at real prices passes (engine/livebar.SIDED, 14 December 2026).

The owner: "it just seems like every game report and all parlays and all picks is either just rebounds or assists or
steals so we need too figure out why we are not offering other picks". The NBA board of 14 December refused every
points, points-rebounds-assists, points-rebounds and points-assists prop for the rank alone (416 of 881), before
their ladders were priced. The looser-gates book had the four's overs losing at the books' prices and their unders
winning (92-52 together), so the unders are the side read: the four markets as ONE test on the gap log's rows from 15
December, the side in its own column. A pass admits the unders alone, main line or rung; the overs stay under the bar.

    python3 tests/test_the_nbas_points_unders_earn_their_place_on_their_forward_record.py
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

from engine import ledger, likely, livebar as LB, shadowbook as SB     # noqa: E402

# The walk's figures as the box holds them: the NBA's points under the bar, rebounds above it.
RANKS = {"nba:pts": {"auc": 0.58}, "nba:pra": {"auc": 0.57}, "nba:pts_reb": {"auc": 0.57},
         "nba:pts_ast": {"auc": 0.56}, "nba:reb": {"auc": 0.66}, "cbb:pts": {"auc": 0.571}}


def _ranks(store: dict) -> None:
    """The rank store (engine/rankfit reads it on every ask)."""
    Path(os.environ["QB_MODELS_DIR"], "rank_auc.json").write_text(json.dumps(store))


_ranks(RANKS)

KEY = "nba:points_unders"
FOUR = ("pts", "pra", "pts_reb", "pts_ast")


def _book():
    return ledger.connect(Path(tempfile.mkdtemp()) / "shadow.db")


_SEQ = [0]


def _row(conn, *, sport="nba", market="pts", side="UNDER", date="2026-12-16", odds=-115, ours=0.60, status="won",
         evidence="unranked", category="gap"):
    _SEQ[0] += 1
    conn.execute("INSERT INTO bets (game_day, ts, sport, date, player, market, side, line, book, odds, hit_prob, "
                 "stake_units, stake_dollars, status, category, evidence) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (date, "2026-12-16T15:00:00", sport, date, f"Player {_SEQ[0]}", market, side, 22.5, "FanDuel", odds,
                  ours, 1.0, 0.0, status, category, evidence))


def _fill(conn, wins, losses, **kw):
    """``wins`` won and ``losses`` lost rows, each its own player, spread over the four markets."""
    i = 0
    for status, n in (("won", wins), ("lost", losses)):
        for _ in range(n):
            _row(conn, market=FOUR[i % 4], status=status, **kw)
            i += 1
    conn.commit()


def _fresh_store():
    p = Path(os.environ["QB_MODELS_DIR"]) / LB.STORE
    if p.exists():
        p.unlink()
    LB._CACHE.update(mtime=None, doc={})


def _save(doc):
    LB.save(doc)
    os.utime(Path(os.environ["QB_MODELS_DIR"]) / LB.STORE, None)
    LB._CACHE.update(mtime=None)


# A points prop the engine read as an over, with a ladder both ways at the main books. Our curve (21.0, sd 6.0) has
# over 16.5 at 77% and under 24.5 at 72%, each credible against its own rung's price: as a whole market, the over
# would be the row; with the unders admitted alone, the under is.
PROP = {"market": "pts", "player": "Player Y", "team": "DET", "opponent": "BKN", "side": "OVER", "line": 22.5,
        "odds": -115, "hit_prob": 0.56, "book": "FanDuel", "has_market": True, "projection": 21.0, "proj_std": 6.0,
        "fair_prob": 0.52,
        "alt_lines": [{"line": 16.5, "book": "FanDuel", "over_odds": -250, "under_odds": 195},
                      {"line": 19.5, "book": "FanDuel", "over_odds": -170, "under_odds": 140},
                      {"line": 24.5, "book": "DraftKings", "over_odds": 165, "under_odds": -205},
                      {"line": 26.5, "book": "DraftKings", "over_odds": 230, "under_odds": -290}]}


def test_registered_as_one_test_of_one_side_from_the_fifteenth():
    assert LB.SIDED == {KEY: {"sport": "nba", "markets": FOUR, "side": "UNDER", "since": "2026-12-15"}}, LB.SIDED
    # 14 December 2026: the NBA's new markets registered beside it (LB.TRIAL), none of them a points market.
    assert {k: v for k, v in LB.REGISTERED.items() if k not in LB.TRIAL} == {("cbb", "pts"): "2026-12-10"}, \
        "the NBA's points are not registered whole"
    assert ("nba", "pts") not in LB.REGISTERED
    assert LB.READ_AT == 150
    # The NBA's markets on trial (14 December 2026) read between the two, each its own test.
    assert [t[0] for t in LB._tests()] == ["cbb:pts", "nba:fgm", "nba:ftm", "nba:stl_blk", KEY]


def test_the_rows_are_the_four_markets_unders_the_board_would_have_shown_forward_only():
    c = _book()
    for m in FOUR:
        _row(c, market=m)                                     # counted: one won row in each of the four
    _row(c, market="pra", status="lost")                      # counted: a loss
    _row(c, side="OVER")                                      # the side that stays under the bar
    _row(c, market="reb")                                     # a market outside the family
    _row(c, sport="cbb")                                      # another league
    _row(c, date="2026-12-14")                                # before the registered day
    _row(c, evidence="shown")                                 # the board showed it
    _row(c, ours=0.54)                                        # under the board's floor (likely.MIN_PROB)
    _row(c, odds=-260)                                        # past the board's cap (likely.HEAVIEST_PRICE)
    _row(c, status="open")                                    # not decided
    _row(c, category="loose")                                 # the near-miss book, not the gap log
    _row(c, evidence="unranked; fair=book")                   # counted: the gap log's note on its fair
    c.commit()
    spec = LB.SIDED[KEY]
    rs = LB.rows(c, "nba", spec["markets"], spec["since"], side=spec["side"])
    assert len(rs) == 6 and sum(r["won"] for r in rs) == 5, rs
    # The control: the same rows read without the side count the over too.
    assert len(LB.rows(c, "nba", spec["markets"], spec["since"])) == 7
    # One market read alone, as the registered markets are, still works.
    assert len(LB.rows(c, "nba", "pra", spec["since"], side="UNDER")) == 2


def test_refresh_reads_the_four_as_one_and_keeps_its_verdict():
    _fresh_store()
    c = _book()
    _fill(c, 40, 20)
    got = LB.refresh(c, today="2026-12-18")
    assert got[KEY] == {"state": "waiting", "words": "waiting: 60 of 150 decided rows", "at": "2026-12-18"}, got
    assert got["cbb:pts"]["state"] == "waiting", "the first registration is read as before"
    _fill(c, 70, 20)                                          # 150 decided at -115: 110-40, 73.3% against 53.5%
    got = LB.refresh(c, today="2026-12-24")
    assert got[KEY]["state"] == "pass" and got[KEY]["read_on"] == "2026-12-24", got
    assert got[KEY]["words"].startswith("passes: 110 of 150 won (73.3%) against 53.5% to break even"), got[KEY]
    assert got[KEY]["words"].endswith("the pts, pra, pts_reb and pts_ast unders join the Most Likely board from the "
                                      "next build"), got[KEY]
    _fill(c, 0, 400)                                          # a collapse after the verdict
    assert LB.refresh(c, today="2027-01-05")[KEY] == got[KEY], "a decided verdict is never read again"
    _fresh_store()


def test_a_record_at_its_prices_fails_and_admits_nothing():
    _fresh_store()
    c = _book()
    _fill(c, 81, 69, odds=-115)                               # 54.0% against 53.5%: hitting at the price
    got = LB.refresh(c, today="2026-12-24")
    assert got[KEY]["state"] == "fail" and got[KEY]["words"].endswith("the bar stands"), got[KEY]
    assert LB.admitted_sides("nba", "pts") == frozenset()
    _fresh_store()


def test_a_pass_admits_the_unders_alone_on_the_main_line_and_the_ladder():
    _fresh_store()
    assert likely.side_ranks("pts", "nba", "UNDER") is False and LB.admitted_sides("nba", "pts") == frozenset()
    census = {}
    assert likely.from_prop(dict(PROP), lambda m: False, census=census, sport="nba") is None
    assert census == {likely.UNDER_BAR: 1}, "before a verdict: refused as before"
    _save({KEY: {"state": "waiting", "words": "waiting: 12 of 150 decided rows"}})
    assert likely.from_prop(dict(PROP), lambda m: False, census={}, sport="nba") is None, "waiting admits nothing"
    _save({KEY: {"state": "pass", "words": "passes", "read_on": "2026-12-24"}})
    for m in FOUR:
        assert LB.admitted_sides("nba", m) == frozenset({"UNDER"}), m
        assert likely.side_ranks(m, "nba", "UNDER") is True and likely.side_ranks(m, "nba", "OVER") is False, m
        assert likely.rankable(m, "nba") is False, "the market as a whole stays under the bar"
    assert LB.admitted_sides("nba", "reb") == frozenset() and LB.admitted_sides("cbb", "pts") == frozenset()
    # The engine's over, priced with its ladder: the likeliest number the unders admit is the row.
    census = {}
    got = likely.from_prop(dict(PROP), lambda m: False, census=census, sport="nba")
    assert got is not None and (got["side"], got["line"], got["odds"]) == ("under", 24.5, -205), got
    assert got["rung"] == "alt" and abs(got["model_prob"] - 0.72) < 0.01, got
    # The control: the same prop with the whole market ranking shows the likelier over.
    _ranks(dict(RANKS, **{"nba:pts": {"auc": 0.62}}))
    try:
        assert likely.rankable("pts", "nba") is True
        whole = likely.from_prop(dict(PROP), lambda m: False, census={}, sport="nba")
        assert whole is not None and (whole["side"], whole["line"], whole["odds"]) == ("over", 16.5, -250), whole
    finally:
        _ranks(RANKS)
    assert likely.rankable("pts", "nba") is False
    # An over with no under to show is refused for the bar, as before.
    over_only = dict(PROP, alt_lines=[ln for ln in PROP["alt_lines"] if ln["line"] < 22.5])
    census = {}
    assert likely.from_prop(over_only, lambda m: False, census=census, sport="nba") is None
    assert census == {likely.UNDER_BAR: 1}, census
    # The engine's own under on the main line is shown on it.
    under_main = dict(PROP, side="UNDER", hit_prob=0.60, fair_prob=0.50, alt_lines=[])
    got = likely.from_prop(under_main, lambda m: False, census={}, sport="nba")
    assert got is not None and (got["side"], got["line"], got["rung"]) == ("UNDER", 22.5, "main"), got
    _fresh_store()


def test_the_switch_off_admits_no_side():
    _fresh_store()
    _save({KEY: {"state": "pass", "read_on": "2026-12-24"}})
    os.environ["QB_LIVE_BAR"] = "off"
    try:
        assert LB.admitted_sides("nba", "pts") == frozenset()
        assert likely.from_prop(dict(PROP), lambda m: False, census={}, sport="nba") is None
    finally:
        os.environ.pop("QB_LIVE_BAR", None)
    _fresh_store()


def test_the_gap_log_marks_an_admitted_side_passed_over_and_the_other_still_unranked():
    _fresh_store()
    board = {"date": "2026-12-24", "recommendations": [
        {"player": "Player U", "team": "DET", "market": "pts", "side": "UNDER", "line": 22.5, "odds": -115,
         "book": "FanDuel", "has_market": True, "hit_prob": 0.58, "fair_consensus": 0.50},
        {"player": "Player O", "team": "DET", "market": "pts", "side": "OVER", "line": 21.5, "odds": -115,
         "book": "FanDuel", "has_market": True, "hit_prob": 0.58, "fair_consensus": 0.50}]}
    before = {g["row"]["player"]: g["status"] for g in SB.gap_rows(board, "nba")}
    assert before == {"Player U": SB.UNRANKED, "Player O": SB.UNRANKED}, before
    _save({KEY: {"state": "pass", "read_on": "2026-12-24"}})
    after = {g["row"]["player"]: g["status"] for g in SB.gap_rows(board, "nba")}
    assert after == {"Player U": SB.PASSED, "Player O": SB.UNRANKED}, after
    _fresh_store()


def test_the_box_read_names_the_test_and_its_rows():
    _fresh_store()
    lines = LB.report()
    assert "H24 nba pts + pra + pts_reb + pts_ast unders, read as one (rows from 2026-12-15): not read yet" in lines, \
        lines
    assert "H24 cbb pts (rows from 2026-12-10): not read yet" in lines, lines
    c = _book()
    _fill(c, 3, 1)
    lines = LB.report(c)
    i = lines.index("H24 nba pts + pra + pts_reb + pts_ast unders, read as one (rows from 2026-12-15): not read yet")
    assert lines[i + 1].startswith("  now: 3 of 4 won (75.0%)"), lines
    hc = (ROOT / "homecheck.py").read_text(encoding="utf-8")
    assert "the NBA's points-family unders the rank" in hc
    _fresh_store()


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
