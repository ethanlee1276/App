"""H8 switches itself on when its forward test passes, and not before (engine/withinfirst refresh, adopted, apply;
engine/maintenance's learners; engine/likelyboard.attach).

The owner, 9 December 2026, on moving the one board's picks priced above our own chance down a tier: "Yes, I guess,
whatever you think", and of every decision that day: "I say yes to everything if you think everything improves the
site". The change was registered before it was read (H8, docs/AUDIT_2026-12_PLAN.md), so it is made the day its test
passes and not a day sooner. What is held here:

  * the settle pass's learners read the test on fresh grades and keep the verdict; while the forward rows are short
    of the sample it reads "waiting" and nothing moves;
  * the first read past the sample decides it, pass or fail, and a decided verdict is never read again, whatever
    the rows do after (a test read until it says yes is no test);
  * on "pass" each Top pick or Strong pick marked "Priced above our number" sits one tier down, with its new label,
    a note saying why and its new tier's own record; Worth a look's and unmarked picks stay; nothing leaves the list;
    the rows sort the board's way and the tiers are recounted;
  * the board build applies it only once the kept verdict is a pass (CONTROL: the same board, waiting, is untouched).

Run directly: `python3 tests/test_h8_switches_itself_on_when_its_test_passes.py`
"""
from __future__ import annotations

import copy
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()

from engine import likelyboard, withinfirst as WF  # noqa: E402


def _journal(d, forward_rows):
    import importlib
    return importlib.import_module("test_picks_priced_above_our_chance_are_read_a_tier_down")._journal(d, forward_rows)


def _fresh():
    p = Path(os.environ["QB_MODELS_DIR"]) / WF.STORE
    if p.exists():
        p.unlink()


def test_the_test_is_read_on_fresh_grades_and_waits_for_its_sample():
    _fresh()
    with tempfile.TemporaryDirectory() as d:
        conn = _journal(d, forward_rows=40)
        v = WF.refresh(conn, today="2026-12-10")
        conn.close()
    assert v["state"] == "waiting" and "40 of 1,000" in v["words"] and "read_on" not in v, v
    assert WF.load() == v and not WF.adopted()
    src = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    assert 'verdicts["H8 tiers"] = {"state": withinfirst.refresh(lconn).get("state")}' in src


def test_the_first_read_past_the_sample_decides_it_and_it_stands():
    _fresh()
    old = WF.FORWARD_N
    try:
        WF.FORWARD_N = 40
        with tempfile.TemporaryDirectory() as d:
            conn = _journal(d, forward_rows=40)
            v = WF.refresh(conn, today="2026-12-20")
            conn.close()
        assert v["state"] == "pass" and v["read_on"] == "2026-12-20", v
        assert WF.adopted()
        # the rows change after it is decided: the kept verdict stands, unread
        with tempfile.TemporaryDirectory() as d:
            conn = _journal(d, forward_rows=0)
            assert WF.refresh(conn, today="2026-12-21") == v
            conn.close()
        # a kept fail stands the same way, and switches nothing
        WF.save({"state": "fail", "words": "fail: …", "at": "2026-12-20", "read_on": "2026-12-20"})
        with tempfile.TemporaryDirectory() as d:
            conn = _journal(d, forward_rows=40)
            assert WF.refresh(conn, today="2026-12-21")["state"] == "fail"
            conn.close()
        assert not WF.adopted()
    finally:
        WF.FORWARD_N = old
        _fresh()


def test_the_read_says_what_the_switch_does_now():
    _fresh()
    try:
        with tempfile.TemporaryDirectory() as d:
            conn = _journal(d, forward_rows=0)
            said = lambda: "\n".join(WF.report(conn))           # noqa: E731
            assert "THE SWITCH (kept by the settle pass): off until the test passes" in said()
            WF.save({"state": "pass", "words": "pass: …", "at": "2026-12-20", "read_on": "2026-12-20"})
            assert "THE SWITCH (kept by the settle pass): on since 2026-12-20" in said()
            WF.save({"state": "fail", "words": "fail: …", "at": "2026-12-20", "read_on": "2026-12-20"})
            assert "stays off (the test failed, 2026-12-20)" in said()
            conn.close()
    finally:
        _fresh()


def _row(player, tier, above, prob, strength=1.0):
    r = {"player": player, "tier": tier, "tier_label": likelyboard.TIER_LABEL[tier], "model_prob": prob,
         "matchup_strength": strength}
    if above:
        r[likelyboard.PRICE_KEY] = {"needs": prob + 0.05, "ours": prob, "tag": likelyboard.PRICE_TAG}
    return r


def _board():
    rows = [_row("Top Above", "top", True, 0.70), _row("Top Within", "top", False, 0.66),
            _row("Strong Above", "strong", True, 0.64), _row("Strong Within", "strong", False, 0.60),
            _row("Look Above", "look", True, 0.58)]
    return {"rows": rows, "tiers": {"top": 2, "strong": 2, "look": 1}}


def test_on_a_pass_each_priced_above_pick_sits_one_tier_down():
    board = _board()
    board["rows"][0]["tier_rate"], board["rows"][0]["tier_n"] = 0.9, 500     # a Top pick's own, which no longer fits
    seen = {"strong": {"n": 400, "hits": 240}, "look": {"n": 400, "hits": 220}}
    assert WF.apply(board, seen) == 2
    by = {r["player"]: r for r in board["rows"]}
    assert by["Top Above"]["tier"] == "strong" and by["Top Above"]["tier_label"] == "Strong"
    assert by["Top Above"]["tier_was"] == "top" and "one tier down" in by["Top Above"]["h8_note"]
    # its new tier's own record where the board shows one (likelyboard.REAL_RATE_TIERS), never its old tier's
    assert "tier_rate" not in by["Top Above"] and by["Strong Above"]["tier_rate"] == 0.55, by
    assert by["Strong Above"]["tier"] == "look" and by["Look Above"]["tier"] == "look", "Worth a look has nowhere lower"
    assert by["Top Within"]["tier"] == "top" and "h8_note" not in by["Strong Within"]
    assert len(board["rows"]) == 5, "nothing leaves the list"
    assert [r["player"] for r in board["rows"]] == ["Top Within", "Top Above", "Strong Within", "Strong Above",
                                                    "Look Above"], "the board's own order: tier, strength, chance"
    assert board["tiers"] == {"top": 1, "strong": 2, "look": 2}


def _attach(board):
    """likelyboard.attach on a board `build` hands back as given, with no journal to read."""
    keep = likelyboard.build, likelyboard.harmonize
    likelyboard.build = lambda result, record=None, sport="nfl", tiers_seen=None: copy.deepcopy(board)
    likelyboard.harmonize = lambda result: 0
    try:
        result = {}
        likelyboard.attach(result, "nfl", conn=None)
        return result["likely_board"]
    finally:
        likelyboard.build, likelyboard.harmonize = keep


def test_the_build_applies_it_only_once_the_kept_verdict_is_a_pass():
    _fresh()
    WF.save({"state": "waiting", "words": "waiting", "at": "2026-12-10"})
    before = _attach(_board())
    # CONTROL: waiting, the board is as built
    assert [r["tier"] for r in before["rows"]] == ["top", "top", "strong", "strong", "look"]
    assert "h8_moved" not in before
    WF.save({"state": "pass", "words": "pass", "at": "2026-12-20", "read_on": "2026-12-20"})
    try:
        after = _attach(_board())
    finally:
        _fresh()
    assert after["h8_moved"] == 2 and {r["player"]: r["tier"] for r in after["rows"]}["Top Above"] == "strong"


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
