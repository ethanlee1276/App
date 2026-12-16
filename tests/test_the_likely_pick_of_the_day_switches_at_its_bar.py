"""The Likely Pick of the Day becomes each league's Pick of the Day only when its registered test passes, or when the
owner switches it on (engine/likelypotd; 16 December 2026).

S1 (docs/AUDIT_2026-12_PLAN.md, registered 8 December 2026): the first 120 settled shadow picks, every league pooled,
in the order their games were played; it passes when their wins above the price's break-even are above zero and their
units are no fewer than the Pick of the Day's on the same league-days. The owner said yes to switching on that bar on
9 December. The verdict is kept once decided, as H8's is, and the fight card, which has no one board, never switches.

    python3 tests/test_the_likely_pick_of_the_day_switches_at_its_bar.py
"""
from __future__ import annotations

import datetime as _dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import ledger, likelypotd                         # noqa: E402
from engine.shadowbook import POTD_CATEGORY                   # noqa: E402

SPORTS = ("nba", "nhl", "cbb")
#: The switch as committed, read before any test moves it.
COMMITTED = likelypotd.OWNER_SWITCH


def _fresh_state():
    """Each test keeps its verdict in its own models folder, and reads the test as it runs with the owner's switch off
    (the switch itself is `test_the_owner_switched_it_on`'s)."""
    os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()
    os.environ.pop("QB_LIKELY_POTD", None)
    likelypotd.OWNER_SWITCH = False


def _day(i: int) -> tuple:
    """Row i's league and game day: three leagues a day from 8 December, one Likely pick each."""
    return SPORTS[i % 3], (_dt.date(2026, 12, 8) + _dt.timedelta(days=i // 3)).isoformat()


def _insert(conn, i, sport, day, category, status, odds, grade):
    won = status == "won"
    pnl = (100.0 / abs(odds) if odds < 0 else odds / 100.0) if won else (-1.0 if status == "lost" else 0.0)
    conn.execute("INSERT INTO bets (ts, sport, date, player, market, side, line, book, odds, status, pnl_units, "
                 "stake_units, category, game_day, grade, hit_prob) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (f"{day}T16:00:{i % 60:02d}", sport, day, f"PLAYER{i}", "points", "OVER", 20.5, "FanDuel", odds,
                  status, round(pnl, 4), 1.0, category, day, grade, 0.66))


def _books(likely, potd=()):
    """``likely``: (status, odds) for shadow rows 0.. in game order; ``potd``: (row index, status, odds) for the
    Pick of the Day on that row's league-day."""
    sconn = ledger.connect(os.path.join(tempfile.mkdtemp(), "shadow.db"))
    mconn = ledger.connect(os.path.join(tempfile.mkdtemp(), "ledger.db"))
    for i, (status, odds) in enumerate(likely):
        sport, day = _day(i)
        _insert(sconn, i, sport, day, POTD_CATEGORY, status, odds, "Likely POTD")
    for i, status, odds in potd:
        sport, day = _day(i)
        _insert(mconn, 10000 + i, sport, day, ledger.POTD_CATEGORY, status, odds, "Pick of the Day")
    sconn.commit()
    mconn.commit()
    return sconn, mconn


def _winning(n=120):
    """Two of three won at -150: a 66.7% hit rate against a 60% break-even, +13.33u on 120."""
    return [("won", -150) if i % 3 else ("lost", -150) for i in range(n)]


def test_it_waits_until_the_registered_sample_is_settled():
    _fresh_state()
    sconn, mconn = _books(_winning(119) + [("open", -150)])
    got = likelypotd.refresh(sconn, mconn, today="2026-12-20")
    assert got["state"] == "waiting" and "119 of 120" in got["words"], got
    assert not likelypotd.adopted() and not likelypotd.on("nba")


def test_it_passes_on_wins_above_the_price_and_no_fewer_units():
    _fresh_state()
    potd = [(i, "won" if i % 2 else "lost", -118) for i in range(0, 120, 2)]
    sconn, mconn = _books(_winning(), potd)
    got = likelypotd.refresh(sconn, mconn, today="2027-01-20")
    assert got["state"] == "pass" and got["read_on"] == "2027-01-20", got
    assert "+6.7 points" in got["words"] and "above zero" in got["words"], got["words"]
    assert likelypotd.adopted() and likelypotd.on("nba") and likelypotd.on("nfl")


def test_it_fails_when_the_picks_do_not_win_above_their_price():
    _fresh_state()
    likely = [("won", -150) if i % 12 < 7 else ("lost", -150) for i in range(120)]   # 58.3% against 60%
    potd = [(i, "lost", -110) for i in range(0, 120, 3)]              # -40u: the units bar alone would pass
    sconn, mconn = _books(likely, potd)
    got = likelypotd.refresh(sconn, mconn, today="2027-01-20")
    assert got["state"] == "fail" and "not above zero" in got["words"], got
    assert not likelypotd.on("nba")


def test_it_fails_when_the_pick_of_the_day_made_more_on_the_same_days():
    _fresh_state()
    potd = [(i, "won", 100) for i in range(120)]                      # +120u on the same league-days
    sconn, mconn = _books(_winning(), potd)
    got = likelypotd.refresh(sconn, mconn, today="2027-01-20")
    assert got["state"] == "fail" and "(fewer)" in got["words"], got
    assert not likelypotd.on("nba")


def test_the_sample_is_the_first_120_by_game_day():
    """Thirty losses after the first 120 do not reach the test: the sample is registered, not the latest rows."""
    _fresh_state()
    sconn, mconn = _books(_winning() + [("lost", -150)] * 30)
    got = likelypotd.refresh(sconn, mconn, today="2027-01-20")
    assert got["state"] == "pass", got


def test_a_decided_verdict_stands():
    _fresh_state()
    sconn, mconn = _books(_winning())
    assert likelypotd.refresh(sconn, mconn, today="2027-01-20")["state"] == "pass"
    sconn.execute("UPDATE bets SET status='lost', pnl_units=-1.0")
    sconn.commit()
    again = likelypotd.refresh(sconn, mconn, today="2027-01-21")
    assert again["state"] == "pass" and again["read_on"] == "2027-01-20", again


def test_the_fight_card_keeps_its_own_pick():
    _fresh_state()
    sconn, mconn = _books(_winning())
    likelypotd.refresh(sconn, mconn, today="2027-01-20")
    assert likelypotd.on("nba") and not likelypotd.on("ufc")


def test_the_owners_switch_puts_it_on_before_the_test_reads():
    _fresh_state()
    sconn, mconn = _books(_winning(30))
    was = likelypotd.OWNER_SWITCH
    try:
        assert not likelypotd.on("nba")
        likelypotd.OWNER_SWITCH = True
        assert likelypotd.on("nba") and not likelypotd.on("ufc")
        got = likelypotd.refresh(sconn, mconn, today="2026-12-20")
        assert got["state"] == "owner" and "30 of 120" in got["words"], got
        assert likelypotd.load() == {}, "the owner's switch keeps no verdict"
    finally:
        likelypotd.OWNER_SWITCH = was


def test_the_box_read_says_where_the_switch_stands():
    """`homecheck.py shadow` (RUN_NEXT 01i) prints whether it is on, the kept verdict and the test read now."""
    _fresh_state()
    sconn, mconn = _books(_winning(3))
    import homecheck
    out = "\n".join(homecheck.shadow(sconn, mconn))
    assert "THE LIKELY PICK OF THE DAY AS THE PICK OF THE DAY" in out and "  on: no " in out, out
    assert "read now: waiting: 3 of 120 settled Likely picks" in out, out


def test_the_settle_chore_reads_it_once_the_shadow_book_has_graded():
    """Read on the grades just written, beside the journal's pass and never inside it (the shadow book's own rule)."""
    src = (ROOT / "launch.py").read_text(encoding="utf-8")
    chore = src[src.index("def _run_autosettle"):src.index("def why_live")]
    assert chore.index("_shadow.settle_due(force=force)") < chore.index("_lp.refresh_files()"), chore
    assert "likelypotd" not in (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")


def test_the_files_are_read_read_only_and_the_verdict_kept():
    _fresh_state()
    sconn, mconn = _books(_winning())
    spath = sconn.execute("PRAGMA database_list").fetchone()[2]
    mpath = mconn.execute("PRAGMA database_list").fetchone()[2]
    sconn.close()
    mconn.close()
    was_db, was_env = ledger.DEFAULT_DB, os.environ.get("QB_SHADOW_DB")
    try:
        ledger.DEFAULT_DB = mpath
        os.environ["QB_SHADOW_DB"] = spath
        got = likelypotd.refresh_files(today="2027-01-20")
        assert got["state"] == "pass" and likelypotd.adopted(), got
        os.environ["QB_SHADOW_DB"] = spath + ".missing"
        assert likelypotd.refresh_files() == {}, "no shadow file yet: nothing read, nothing written"
    finally:
        ledger.DEFAULT_DB = was_db
        if was_env is None:
            os.environ.pop("QB_SHADOW_DB", None)
        else:
            os.environ["QB_SHADOW_DB"] = was_env


def test_the_owner_switched_it_on():
    """The owner, 16 December 2026: "Yeah switch too the likley picks and update any picks of the day too show those
    instead". On as committed; every league but the fight card."""
    assert COMMITTED is True
    likelypotd.OWNER_SWITCH = COMMITTED
    _was = os.environ.get("QB_MODELS_DIR")
    os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()
    try:
        assert all(likelypotd.on(s) for s in likelypotd.LEAGUES) and not likelypotd.on("ufc")
    finally:
        if _was is not None:
            os.environ["QB_MODELS_DIR"] = _was


def test_the_environment_says_off_or_on_before_the_switch():
    """QB_LIKELY_POTD: "off" runs the game-line path whatever is committed (a test of that path, a build it runs as
    its own process, or the box if the owner wants it off before a push); "on" the Likely one; unset, the switch."""
    _fresh_state()
    try:
        likelypotd.OWNER_SWITCH = True
        os.environ["QB_LIKELY_POTD"] = "off"
        assert not likelypotd.on("nba")
        likelypotd.OWNER_SWITCH = False
        os.environ["QB_LIKELY_POTD"] = "on"
        assert likelypotd.on("nba") and not likelypotd.on("ufc"), "the fight card never switches"
        os.environ.pop("QB_LIKELY_POTD")
        assert not likelypotd.on("nba")
    finally:
        os.environ.pop("QB_LIKELY_POTD", None)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
