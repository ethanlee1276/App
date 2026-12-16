"""The game tickets split by their legs' prices, read off the journal on the box (engine/redlegs, 16 December 2026).

The owner asked this chat to make the hockey, NFL and college football game reports better. A report's picks are its
tickets' legs, and two kinds of leg lost as singles all season: hockey's Red-priced picks (the report's, 16 November
to 15 December: 380, -4.6% a bet) and college football's props priced past -180 (in every college book). What they
did to the tickets the public record cannot say, since it lists no ticket's legs. This read splits the tickets each
report carried at its game's start by how many of each kind of leg they held, prices each group with the Record's
own arithmetic (parlayledger.at_book), and reads hockey's Edge picks on paper by grade. It writes nothing.

    python3 tests/test_the_tickets_are_split_by_their_legs_prices_on_the_box.py
"""
import contextlib
import hashlib
import io
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())

from engine import ledger, parlayledger                                 # noqa: E402
from engine import redlegs as R                                         # noqa: E402


def _ticket(conn, sport, date, game, source, status, take, legs, at_start=1, ts=None):
    """One journaled ticket, graded at ``take``: legs (odds, the journal's final chance, status[, our own chance
    before the correction and the book's cap, ``p_raw``])."""
    pnl = None if status == "open" else (round(take - 1.0, 4) if status == "won" else -1.0)
    n = conn.execute("SELECT COUNT(*) FROM parlays").fetchone()[0]
    cur = conn.execute(
        "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, grade, source, assumed_dec, status, "
        "pnl_units, at_start) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (ts or f"{date}T12:00:00", sport, date, f"{game}|{n}", "same_game", len(legs), game, source, take, status,
         pnl, at_start))
    for i, (odds, p, st, *raw) in enumerate(legs, 1):
        conn.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, market, side, line, odds, p_final, status, "
                     "p_raw) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (cur.lastrowid, i, f"P{n}-{i}", "sog", "OVER", 1.5, odds, p, st, raw[0] if raw else None))
    return cur.lastrowid


GREEN = (-150, 0.65)        # needs 60.0%
YELLOW = (-150, 0.59)       # needs 60.0%: one point short
RED = (-250, 0.66)          # needs 71.4%: five points short


def _journal():
    path = os.path.join(tempfile.mkdtemp(), "ledger.db")
    conn = ledger.connect(path)
    parlayledger.ensure_schema(conn)
    three, two = "game_three", "game_two"
    _ticket(conn, "nhl", "2026-11-20", "BOS@TOR", three, "won", 3.9,
            [(*GREEN, "won"), (-140, 0.62, "won"), (-120, 0.56, "won")])
    _ticket(conn, "nhl", "2026-12-05", "NYR@NJD", three, "won", 3.6,
            [(*YELLOW, "won"), (*GREEN, "won"), (*GREEN, "won")])
    _ticket(conn, "nhl", "2026-12-02", "WSH@DAL", three, "lost", 3.3,
            [(*RED, "lost"), (*GREEN, "won"), (*GREEN, "won")])
    _ticket(conn, "nhl", "2026-12-03", "SEA@NSH", three, "won", 3.0,
            [(*RED, "won"), (-240, 0.65, "won"), (-110, 0.55, "won")])
    _ticket(conn, "nhl", "2026-12-04", "TBL@PIT", three, "lost", 3.4,
            [(-150, None, "lost"), (*GREEN, "won"), (*GREEN, "won")])
    # Left out: a version replaced before the start, one whose start was never kept, an open one, and the two-leg
    # ticket, read under its own kind.
    _ticket(conn, "nhl", "2026-12-02", "WSH@DAL", three, "lost", 3.3, [(*RED, "lost")] * 3, at_start=0)
    _ticket(conn, "nhl", "2026-12-02", "WSH@DAL", three, "won", 3.3, [(*RED, "won")] * 3, at_start=None)
    _ticket(conn, "nhl", "2026-12-16", "WPG@STL", three, "open", 3.3, [(*RED, "open")] * 3)
    _ticket(conn, "nhl", "2026-12-06", "TOR@MIN", two, "lost", 2.4, [(*GREEN, "lost"), (*GREEN, "won")])
    # College football: legs priced past -180, or not.
    _ticket(conn, "cfb", "2026-11-22", "MICH@OSU", three, "won", 4.4,
            [(-150, 0.62, "won"), (-160, 0.64, "won"), (-180, 0.66, "won")])
    _ticket(conn, "cfb", "2026-11-29", "TENN@VAN", three, "lost", 3.0,
            [(-200, 0.70, "lost"), (-150, 0.62, "won"), (-150, 0.62, "won")])
    _ticket(conn, "cfb", "2026-12-05", "TEX@UGA", three, "won", 2.9,
            [(-250, 0.74, "won"), (-190, 0.68, "won"), (120, 0.48, "won")])
    # Hockey's Edge picks on paper (and rows that are not).
    for date, player, market, odds, p, status, cat, sport in (
            ("2026-12-01", "A", "sog", -110, 0.60, "won", "paper", "nhl"),
            ("2026-12-01", "B", "points", -250, 0.66, "lost", "paper", "nhl"),
            ("2026-12-01", "C", "moneyline", 120, 0.50, "won", "paper", "nhl"),
            ("2026-12-01", "D", "assists", -200, 0.65, "won", "paper", "nhl"),
            ("2026-12-01", "E", "sog", -110, 0.60, "won", "main", "nhl"),
            ("2026-12-01", "F", "sog", -110, 0.60, "open", "paper", "nhl"),
            ("2026-12-01", "G", "pts", -110, 0.60, "won", "paper", "nba")):
        conn.execute("INSERT INTO bets (sport, date, player, market, side, line, odds, hit_prob, status, category, "
                     "stake_units) VALUES (?,?,?,?,?,?,?,?,?,?,1)",
                     (sport, date, player, market, "OVER", 1.5, odds, p, status, cat))
    conn.commit()
    conn.close()
    return path


def test_a_leg_is_counted_by_its_grade_or_its_price():
    leg = lambda odds, p=0.6: {"odds": odds, "p_final": p}              # noqa: E731
    assert R.flagged([leg(*GREEN), leg(*YELLOW), leg(*GREEN)], "red") == 0, "a Yellow leg is not a Red one"
    assert R.flagged([leg(*RED), leg(*GREEN)], "red") == 1
    assert R.flagged([leg(*RED)] * 3, "red") == 3
    assert R.flagged([leg(*RED), leg(-150, None)], "red") is None, "a leg with no chance cannot be graded"
    assert R.flagged([leg(None, 0.6)], "red") is None, "nor one with no price"
    assert R.flagged([], "red") is None
    assert R.flagged([leg(-181), leg(-180), leg(120), leg(-250)], "short") == 2, "past -180: -181 and shorter"
    assert R.flagged([leg(-200, None)], "short") == 1, "the price alone decides a short leg"
    assert R.flagged([leg(None), leg(-200)], "short") is None
    assert R.flagged([leg(50)], "short") is None, "an American price between -100 and +100 is no price"
    assert [R.bucket_of(n) for n in (0, 1, 2, 3, None)] == ["none", "one", "two or more", "two or more",
                                                            "a leg not read"]


def test_each_league_and_kind_reads_the_graded_tickets_at_the_start_only():
    conn = R.open_ro(_journal())
    got = R.split(conn, "nhl", "three", "red")
    assert {b: (c["tickets"], c["wins"]) for b, c in got.items()} == {
        "none": (2, 2), "one": (1, 0), "two or more": (1, 1), "a leg not read": (1, 0)}, got
    assert got["none"]["at_take"] == round(2.9 + 2.6, 2)
    assert got["one"]["at_take"] == -1.0 and got["two or more"]["at_take"] == 2.0
    assert list(got["none"]["months"]) == ["2026-11", "2026-12"]
    assert got["a leg not read"]["priced"] == 1, "a leg with no chance keeps its price: the books' read counts it"
    two = R.split(conn, "nhl", "two", "red")
    assert {b: c["tickets"] for b, c in two.items()} == {"none": 1}, two
    assert R.split(conn, "nba", "three", "red") == {}


def test_college_tickets_split_by_their_legs_priced_past_minus_180():
    conn = R.open_ro(_journal())
    got = R.split(conn, "cfb", "three", "short")
    assert {b: (c["tickets"], c["wins"], c["at_take"]) for b, c in got.items()} == {
        "none": (1, 1, 3.4), "one": (1, 0, -1.0), "two or more": (1, 1, 1.9)}, got
    hockey = R.split(conn, "nhl", "three", "short")
    assert sum(c["tickets"] for c in hockey.values()) == 5, "each test reads the same tickets"


def test_each_group_is_priced_by_the_records_own_arithmetic():
    conn = R.open_ro(_journal())
    graded, legs = R.tickets(conn, "nhl", "three")
    mine: dict = {}
    for l in legs:
        mine.setdefault(l["parlay_id"], []).append(l)
    clean = [t for t in graded if R.flagged(mine[t["id"]], "red") == 0]
    want = parlayledger.at_book(clean, legs)["all"]
    got = R.split(conn, "nhl", "three", "red")["none"]
    for k in ("at_take", "at_legs", "after_cut", "after_worst"):
        assert got[k] == want[k], (k, got[k], want[k])
    product = (1 + 100 / 150) * (1 + 100 / 140) * (1 + 100 / 120) + (1 + 100 / 150) ** 3
    assert abs(got["at_legs"] - round(product - 2.0, 2)) < 0.011, got["at_legs"]


def test_hockeys_edge_picks_on_paper_by_grade():
    got = R.paper(R.open_ro(_journal()), "nhl")
    assert {k: (c["picks"], c["wins"], round(c["units"], 3)) for k, c in got.items()} == {
        ("props", "green"): (1, 1, 0.909), ("props", "red"): (1, 0, -1.0), ("props", "yellow"): (1, 1, 0.5),
        ("game lines", "green"): (1, 1, 1.2)}, got


def test_the_read_writes_nothing_and_says_what_it_found():
    path = _journal()
    before = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert R.main([path]) == 0
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == before
    text = out.getvalue()
    for words in ("NHL three-leg tickets each report carried at its game's start, graded: 5",
                  "CFB three-leg tickets each report carried at its game's start, graded: 3",
                  "NFL two-leg tickets each report carried at its game's start, graded: 0",
                  " by their Red-priced legs:", " by their legs priced past -180:",
                  "at the legs' prices by month: 2026-11 ",
                  "NHL Edge picks on paper, settled, one unit each: 4"):
        assert words in text, (words, text)
    try:
        R.open_ro(path).execute("DELETE FROM parlays")
    except sqlite3.OperationalError:
        pass
    else:
        raise AssertionError("the read's connection could write")
    with contextlib.redirect_stdout(io.StringIO()):
        assert R.main([os.path.join(tempfile.mkdtemp(), "none.db")]) == 1


def test_red_is_our_own_number_where_the_journal_kept_it():
    """The review of 16 December: a leg's journaled chance is held to the book's in football and the NBA
    (gameparlays.book_capped) and corrected by the record in every league (engine/legfit), and graded on it nearly
    every NBA leg read Red. The card graded our own number, which the journal keeps as ``p_raw``."""
    capped = {"odds": -200, "p_final": 0.62, "p_raw": 0.70}    # needs 66.7%: ours Green, the book's cut Red
    moved = {"odds": -250, "p_final": 0.7033, "p_raw": 0.66}   # needs 71.4%: ours Red, the corrected Yellow
    assert R.own_chance(capped) == 0.70 and R.flagged([capped], "red") == 0
    assert R.own_chance(moved) == 0.66 and R.flagged([moved], "red") == 1
    assert R.own_chance({"odds": -200, "p_final": 0.62, "p_raw": None}) == 0.62, "none kept: the journal's"
    path = _journal()
    conn = ledger.connect(path)
    _ticket(conn, "nba", "2026-12-10", "SAS@CLE", "game_three", "won", 3.5,
            [(-200, 0.62, "won", 0.70), (-180, 0.60, "won", 0.68), (-150, 0.58, "won")])
    conn.commit()
    conn.close()
    got = R.split(R.open_ro(path), "nba", "three", "red")
    assert {b: c["tickets"] for b, c in got.items()} == {"none": 1}, got


def test_football_has_no_red_split_and_the_nfls_weeks_are_read_by_their_day():
    path = _journal()
    conn = ledger.connect(path)
    for date, ts, status in (("2026-W11", "2026-11-16T15:00:00", "won"), ("2026-W14", "2026-12-07T15:00:00", "lost"),
                             ("2026-W15", "2026-12-14T15:00:00", "won")):
        _ticket(conn, "nfl", date, f"G{date}", "game_three", status, 3.2,
                [(-150, 0.62, status), (-160, 0.63, status), (-170, 0.64, status)], ts=ts)
    conn.commit()
    conn.close()
    got = R.split(R.open_ro(path), "nfl", "three", "short")
    assert list(got["none"]["months"]) == ["2026-11", "2026-12"], got["none"]["months"]
    assert [c["tickets"] for c in got["none"]["months"].values()] == [1, 2]
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert R.main([path]) == 0
    text = out.getvalue()
    nfl = text[text.index("NFL three-leg"):text.index("NFL two-leg")]
    assert " by their Red-priced legs: none, since NFL's numbers are tied to the books' prices" in nfl, nfl
    assert "2026-W1" not in nfl and "at the legs' prices by month: 2026-11 " in nfl, nfl
    nhl = text[text.index("NHL three-leg"):text.index("NHL two-leg")]
    assert " by their Red-priced legs (our own chance: 0 of 15 legs carry it apart from the journal's final one):" \
        in nhl, nhl
    cfb = text[text.index("CFB three-leg"):text.index("CFB two-leg")]
    assert "Red-priced legs: none" in cfb and " by their legs priced past -180:" in cfb, cfb


def test_a_journal_path_with_a_hash_opens_read_only_and_creates_nothing():
    src = _journal()
    where = Path(tempfile.mkdtemp()) / "x#y?z%20"
    where.mkdir()
    path = where / "ledger.db"
    path.write_bytes(Path(src).read_bytes())
    before = sorted(p.name for p in where.parent.iterdir())
    want = sqlite3.connect(src).execute("SELECT COUNT(*) FROM parlays").fetchone()[0]
    conn = R.open_ro(path)
    assert want > 0 and conn.execute("SELECT COUNT(*) FROM parlays").fetchone()[0] == want, "the file named is read"
    try:
        conn.execute("CREATE TABLE probe (x)")
    except sqlite3.OperationalError:
        pass
    else:
        raise AssertionError("the read's connection could write")
    conn.close()
    assert sorted(p.name for p in where.parent.iterdir()) == before, "no other file was opened or made"


def test_the_paper_picks_are_said_green_to_red_one_pick_at_a_time():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert R.main([_journal()]) == 0
    text = out.getvalue()
    tail = text[text.index("NHL Edge picks on paper"):].splitlines()
    assert tail[0] == "NHL Edge picks on paper, settled, one unit each: 4", tail
    assert [ln.split()[:2] for ln in tail[1:]] == [["props", "green"], ["props", "yellow"], ["props", "red"],
                                                   ["game", "lines"]], tail
    assert "    1 pick, " in tail[1] and " picks, " not in tail[1], tail[1]


def test_the_box_command_waits_on_the_run_next_page():
    text = (ROOT / "docs" / "RUN_NEXT.md").read_text()
    assert "python3 -m engine.redlegs" in text


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    fails = 0
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as exc:                                        # noqa: BLE001
            fails += 1
            print(f"  FAIL {name}: {exc!r}")
    print(f"\n{len(tests) - fails} tests passed." if not fails else f"\n{fails} of {len(tests)} failed.")
    sys.exit(1 if fails else 0)
