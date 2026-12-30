"""Last night's alert and email carry the night's game parlays and SGPX tickets (engine/digest.night_parts,
parts_words; engine/pushalerts.due; engine/digest.nightly).

The owner, 9 December 2026, over the lock screen's "Last night: 30–19, +0.9u": "these notifications should also
include a record from the same game parlays and same game parlay X's and all that shit from that date. Because I know
the parlays from last night from NBA made a lot of units or money, and it's not being shown in this notification".
The night's line is the picks' (the feed's settle_recap); the game's own parlays and the SGPX tickets are graded on the
Record day by day (record.json ``everything``). What is held here:

  * the night's families are read off the Record's own day, each its record and its units, in one order: the game
    parlays, then SGPX; a night with none of them reads nothing, and a family with no ticket graded that night is left
    out; the record's small head is read first, the whole record where the head has no ``everything``;
  * the alert keeps the picks' line as its title and puts the night's parlays and SGPX first in its body, and says
    exactly what it said before on a night with neither; it still names no pick;
  * the nightly email carries the same line, in its text and its page;
  * CONTROL: the 8 December night as the Record graded it reads "Game parlays 31–90, +24.6u · SGPX 10–32, −14.1u".

Run directly: `python3 tests/test_last_nights_alert_carries_its_parlays_and_sgpx.py`
"""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import digest as D, gate, pushalerts as PA  # noqa: E402

NIGHT = "2026-12-08"


def _everything():
    """The Record's two families as the live record of 9 December carried them (their last days)."""
    return {"game_parlays": {"settled": 2983, "curve": [
                {"date": "2026-12-07", "n": 71, "w": 23, "l": 48, "staked": 71.0, "day_u": 6.26, "cum_u": 357.4},
                {"date": NIGHT, "n": 121, "w": 31, "l": 90, "staked": 121.0, "day_u": 24.56, "cum_u": 381.96}]},
            "sgpx": {"settled": 323, "curve": [
                {"date": "2026-12-06", "n": 40, "w": 17, "l": 23, "staked": 40.0, "day_u": 17.79, "cum_u": 138.54},
                {"date": NIGHT, "n": 42, "w": 10, "l": 32, "staked": 42.0, "day_u": -14.14, "cum_u": 124.4}]},
            "report_own": {"settled": 243, "curve": []}}


def _web(head=None, record=None, recap=NIGHT, picks=0):
    root = tempfile.mkdtemp(prefix="qblastnight")
    data = os.path.join(root, "web", "data")
    os.makedirs(data)
    ev = [{"kind": "settle_recap", "date": recap, "w": 30, "l": 19, "p": 0, "net_u": 0.9}] if recap else []
    files = {"feed.json": {"events": ev},
             "recommendations.json": {"date": "2020-01-01",
                                      "recommendations": [{"player": "Secret Player", "recommended": True}] * picks}}
    if head is not None:
        files["record_head.json"] = head
    if record is not None:
        files["record.json"] = record
    for name, doc in files.items():
        with open(os.path.join(data, name), "w") as fh:
            json.dump(doc, fh)
    return os.path.join(root, "web")


def _done(web):
    shutil.rmtree(os.path.dirname(web), ignore_errors=True)


def test_the_nights_families_are_read_off_the_records_own_day():
    web = _web(head={"everything": _everything()})
    try:
        got = D.night_parts(NIGHT, web)
        assert got == [{"key": "game_parlays", "label": "Game parlays", "w": 31, "l": 90, "p": 0, "net_u": 24.56},
                       {"key": "sgpx", "label": "SGPX", "w": 10, "l": 32, "p": 0, "net_u": -14.14}], got
        # CONTROL: the 8 December night in words, units to one place
        assert D.parts_words(got) == "Game parlays 31–90, +24.6u · SGPX 10–32, −14.1u"
        # a night the parlays played and SGPX did not
        assert [x["key"] for x in D.night_parts("2026-12-07", web)] == ["game_parlays"]
        assert D.night_parts("2026-12-01", web) == [] and D.night_parts("", web) == []
    finally:
        _done(web)


def test_the_whole_record_is_read_where_the_head_has_no_families():
    web = _web(head={"overall": {}}, record={"everything": _everything()})
    try:
        assert [x["key"] for x in D.night_parts(NIGHT, web)] == ["game_parlays", "sgpx"]
    finally:
        _done(web)
    web = _web()
    try:
        assert D.night_parts(NIGHT, web) == [], "no record at all reads nothing, never an error"
    finally:
        _done(web)


def _due(web):
    real = gate.board_source
    gate.board_source = lambda p: p
    try:
        return [m for m in PA.due({}, web=web, today=dt.date(2026, 12, 9)) if m["kind"] == "settled"]
    finally:
        gate.board_source = real


def test_the_alert_puts_the_nights_parlays_and_sgpx_under_the_picks_line():
    web = _web(head={"everything": _everything()}, picks=3)
    try:
        (m,) = _due(web)
        assert m["title"] == "Last night’s Edge picks: 30–19, +0.9u", m["title"]
        assert m["body"] == ("Game parlays 31–90, +24.6u · SGPX 10–32, −14.1u. Picks at the price we took, "
                             "parlays at the price we said to take."), m["body"]
        assert "Secret Player" not in json.dumps(m), "a pick's name never reaches a lock screen"
    finally:
        _done(web)


def test_a_night_with_neither_reads_as_it_did():
    web = _web(head={"everything": {"game_parlays": {"curve": []}, "sgpx": {"curve": []}}})
    try:
        (m,) = _due(web)
        assert m["title"] == "Last night’s Edge picks: 30–19, +0.9u"
        assert m["body"] == "Every pick graded at the price we took it. The record is free to read."
    finally:
        _done(web)


def test_the_nightly_email_carries_the_same_line():
    web = _web(head={"everything": _everything()})
    try:
        msg = D.nightly(web=web, token="t", today=dt.date(2026, 12, 9))
        assert msg["subject"] == "Last night’s Edge picks: 30-19, +0.9u", msg["subject"]
        assert "Edge picks 30-19, +0.9u.\nGame parlays 31–90, +24.6u · SGPX 10–32, −14.1u.\n" in msg["text"], msg["text"]
        assert "<p><b>Game parlays 31–90, +24.6u · SGPX 10–32, −14.1u</b></p>" in msg["html"]
    finally:
        _done(web)
    web = _web(head={"everything": {}})
    try:
        msg = D.nightly(web=web, token="t")
        assert "Game parlays" not in msg["text"] and "SGPX" not in msg["html"], "a night with neither says nothing"
    finally:
        _done(web)


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
