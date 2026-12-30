"""Ask the record: the settled picks cut by rest, side, price and book (9 December 2026).

The December audit's idea 12 (docs/IDEAS.md, the top-scored idea not waiting on a read): answer "How do our NBA
rebound unders do on back-to-backs?" from the record with fixed, templated cuts, never a query of Ask's own. What is
held here:
  * each pick's bucket: `rest_days` 1 is the second night of a back-to-back (the days since the team's last game),
    2 one day off, more two or more, none "rest not recorded"; the price in four bands; overs, unders, game lines;
  * ledger.record_split reads the record as `performance` reads it: the headline's books, staked rows only, the
    bench out unless named, from the record's epoch, narrowed by market and side, each bucket with W-L, units,
    return, the hit rate against what we said and what the price needed, and thin under 30 decided;
  * Ask's `our_record` takes split, market (in words or its id) and side, and answers through it;
  * the split names are one list in the ledger and in Ask.

Run directly: `python3 tests/test_ask_cuts_the_record_by_rest_side_price_and_book.py`
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import askbot, ledger  # noqa: E402

_SEQ = [0]


def _bet(conn, sport="nba", market="reb", side="UNDER", status="won", rest=1, odds=-120, p=0.6, stake=1.0,
         cat="likely", day="2026-12-01", book="FanDuel"):
    _SEQ[0] += 1
    pnl = (100 / abs(odds) if odds < 0 else odds / 100) * stake if status == "won" else (
        -stake if status == "lost" else 0.0)
    conn.execute("INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, book, odds, hit_prob, "
                 "stake_units, status, pnl_units, category, rest_days) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (day + "T12:00", sport, day, day, f"P{_SEQ[0]}", market, side, 7.5, book, odds, p, stake, status,
                  round(pnl, 4), cat, rest))


def _journal(d):
    conn = ledger.connect(os.path.join(d, "ledger.db"))
    for i in range(40):                       # rebound unders on the second night of a back-to-back: 30-10
        _bet(conn, status="won" if i < 30 else "lost", rest=1)
    for i in range(10):                       # one day off: 4-6
        _bet(conn, status="won" if i < 4 else "lost", rest=2)
    _bet(conn, rest=None)                     # rest not recorded
    _bet(conn, market="pts", side="OVER")     # another market and side
    _bet(conn, sport="wnba")                  # a benched league
    _bet(conn, cat="report")                  # a book outside the headline's
    _bet(conn, stake=0.0)                     # staked at nothing: never a bet
    _bet(conn, day="2026-07-01")              # before the record's epoch
    conn.commit()
    return conn


def test_each_pick_falls_in_one_bucket():
    b = ledger.split_bucket
    assert [b("rest", {"rest_days": d}) for d in (1, 2, 3, 7, None)] == [
        "second night of a back-to-back", "one day off", "two or more days off", "two or more days off",
        "rest not recorded"]
    assert [b("price", {"odds": o}) for o in (-250, -200, -150, -101, 100, 150)] == [
        "-200 or shorter", "-200 or shorter", "-199 to -150", "-149 to -101", "even money or longer",
        "even money or longer"]
    assert [b("side", {"side": s}) for s in ("OVER", "Under", "Celtics")] == ["overs", "unders", "game-line sides"]
    assert b("book", {"book": "DraftKings"}) == "DraftKings"
    assert askbot.RECORD_SPLITS == ledger.RECORD_SPLITS, "one list of splits"


def test_the_split_reads_the_record_as_the_record_does():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d)
        got = ledger.record_split(conn, "rest", "nba", ("reb",), "under")
        assert got["settled"] == 51, got["settled"]
        b2b, off, none = got["buckets"]
        assert b2b["bucket"] == "second night of a back-to-back" and (b2b["wins"], b2b["losses"]) == (30, 10)
        assert b2b["win_rate"] == 0.75 and b2b["said"] == 0.6 and abs(b2b["breakeven"] - 120 / 220) < 1e-4
        assert abs(b2b["net_units"] - (30 * 100 / 120 - 10)) < 0.01 and not b2b["thin"]
        assert off["bucket"] == "one day off" and (off["wins"], off["losses"]) == (4, 6) and off["thin"]
        assert none["bucket"] == "rest not recorded" and none["wins"] == 1
        every = ledger.record_split(conn, "side")
        assert {x["bucket"]: x["wins"] + x["losses"] for x in every["buckets"]} == {"overs": 1, "unders": 51}, \
            "the bench, the report book, an unstaked row and a row before the epoch are not the record"
        assert ledger.record_split(conn, "side", "wnba")["settled"] == 1, "the bench by name"
        conn.close()


def test_the_last_seven_days_hold_the_nfl_in_january_and_not_its_whole_season_in_december():
    """The NFL files a pick under its week, and "2026-W17" is text from after every day of 2026 and before every day of
    2027. A window goes by the day of the game, as the Record's list of bets does (ledger.settled_page)."""
    with tempfile.TemporaryDirectory() as d:
        conn = ledger.connect(os.path.join(d, "ledger.db"))
        for i, (week, played, status) in enumerate((("2026-W03", "2026-09-27", "lost"), ("2026-W17", "2027-01-03", "won"),
                                                    ("2026-W18", "2027-01-10", "won"), ("2026-W18", "2027-01-10", "lost"))):
            conn.execute("INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, odds, stake_units, status, "
                         "pnl_units, category) VALUES ('t','nfl',?,?,?,'rec_yds','OVER',50.5,-110,1,?,?,'main')",
                         (week, played, f"P{i}", status, 0.91 if status == "won" else -1.0))
        conn.commit()
        n = {since: ledger.record_split(conn, "side", "nfl", since=since)["settled"]
             for since in (None, "2026-12-27", "2027-01-04", "2027-01-11")}
        assert n == {None: 4, "2026-12-27": 3, "2027-01-04": 2, "2027-01-11": 0}, n
        page = ledger.settled_page(conn, "nfl", since="2027-01-04")["total"]
        assert page == 2, "the list of bets says the same"
        conn.close()


def test_ask_answers_it_through_its_own_tool():
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d)
        conn.close()
        data = Path(d) / "data"
        data.mkdir()
        (data / "record.json").write_text(json.dumps({"overall": {"settled": 52, "wins": 36, "losses": 16}}))
        keep = askbot.LEDGER_DB
        askbot.LEDGER_DB = os.path.join(d, "ledger.db")
        try:
            out = askbot.our_record("nba", split="rest", market="rebounds", side="under", data_dir=data)
            nope = askbot.our_record("nba", split="rest", market="curling stones", data_dir=data)
        finally:
            askbot.LEDGER_DB = keep
        sp = out["split"]
        assert sp["market"] == ["reb"] and sp["side"] == "under" and sp["buckets"][0]["wins"] == 30, sp
        assert "thin has under 30 decided picks" in sp["how_to_read"]
        assert nope["split"] == {"error": "no market of ours is called 'curling stones'"}
        assert askbot.market_keys("points") == ("points", "pts"), "a word names every market called it"
    tool = next(t for t in askbot.TOOLS if t["name"] == "our_record")
    props = tool["input_schema"]["properties"]
    assert props["split"]["enum"] == list(ledger.RECORD_SPLITS) and props["side"]["enum"] == ["over", "under"]
    assert "rebound unders do on back-to-backs" in tool["description"]


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
