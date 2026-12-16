"""The game parlays' record reads each ticket at the books' own prices too (engine/parlayledger.at_book,
15 December 2026).

The owner: "we wanna make sure the game reports and parlays and sgpx are elite and winning and returning positive
roi". A game's tickets are graded at our take price (our fair price for the whole ticket, plus 5%), which the Record
page says; on the record of 15 December that price was above the legs' own prices multiplied on 284 of the 327
newest tickets, and a book pays a same-game parlay less than that product. Each league's kind now carries the same
tickets at the legs' own prices multiplied, at that product less the best case of a book's same-game cut, and at the
take price, with the tickets whose product still reached the take price apart; each market's legs carry the book's
own chance at their lines beside ours.

16 December 2026: that cut is the smallest a book takes (parlays.BEST_CASE_SGP_TAX), so each cell carries the same
tickets at the largest beside it (``after_worst``, WORST_CASE_SGP_TAX); a leg left standing alone is paid as a single,
with no same-game cut; and a ticket whose legs name more than one book is counted (``mixed_books``), since one book
prices the whole ticket and the legs' product was on offer at none.

16 December, 15:00Z: where the label's count decides an SGPX ticket's pairs, the legs its clubs place still count
(``_placements``): the count alone was off at one end when a leg voided.

    python3 tests/test_the_parlay_record_reads_the_tickets_at_the_books_prices.py
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())

from engine import ledger, parlayledger, parlays                        # noqa: E402
from engine import sgpx as sgpx_mod                                     # noqa: E402

THREE = "game_three"


def _ticket(conn, sport, date, game, status, joint, take, legs):
    """One journaled ticket at the start of its game, graded at ``take`` as the journal does: (player, market,
    side, line, odds, our chance, status, the book's chance at the leg's line)."""
    pnl = round(take - 1.0, 4) if status == "won" else -1.0
    n = conn.execute("SELECT COUNT(*) FROM parlays").fetchone()[0]
    cur = conn.execute(
        "INSERT INTO parlays (sport, date, legs_key, parlay_type, n_legs, grade, source, modeled_joint, "
        "assumed_dec, status, pnl_units, legs_won, legs_lost, legs_void, at_start) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,1)",
        (sport, date, f"{game}|{n}", "same_game", len(legs), game, THREE, joint, take, status, pnl,
         sum(1 for l in legs if l[6] == "won"), sum(1 for l in legs if l[6] == "lost"),
         sum(1 for l in legs if l[6] == "void")))
    for i, (player, market, side, line, odds, p, st, fair) in enumerate(legs, 1):
        conn.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, market, side, line, odds, p_final, "
                     "status, fair_line) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (cur.lastrowid, i, player, market, side, line, odds, p, st, fair))
    return cur.lastrowid


def _journal():
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "l.db"))
    parlayledger.ensure_schema(conn)
    # Won: -200, -200, -150 multiply to 3.75; graded at our take price 4.2.
    _ticket(conn, "nba", "2026-12-10", "BOS@NYK", "won", 0.25, 4.2, [
        ("A", "reb", "UNDER", 8.5, -200, 0.62, "won", 0.64),
        ("B", "ast", "UNDER", 5.5, -200, 0.63, "won", 0.65),
        ("C", "reb", "OVER", 6.5, -150, 0.58, "won", 0.58)])
    # Lost: one unit at every price (-180, -190, -140 multiply to 4.07, under its take price of 4.3).
    _ticket(conn, "nba", "2026-12-10", "BOS@NYK", "lost", 0.26, 4.3, [
        ("D", "ast", "OVER", 4.5, -180, 0.62, "lost", 0.62),
        ("E", "reb", "UNDER", 9.5, -190, 0.62, "won", 0.63),
        ("F", "pts", "OVER", 14.5, -140, 0.57, "won", 0.56)])
    # Won with a leg voided: paid on the two that stood (+120 and +100: 4.4), and it was playable when posted
    # (+120, +100, -110 multiply to 8.4; less the best-case cut, 7.39, over its take price of 7.0).
    _ticket(conn, "nba", "2026-12-11", "LAL@DEN", "won", 0.15, 7.0, [
        ("G", "pts", "OVER", 20.5, 120, 0.48, "won", 0.45),
        ("H", "reb", "OVER", 7.5, 100, 0.52, "won", 0.50),
        ("I", "ast", "OVER", 6.5, -110, 0.50, "void", 0.50)])
    # A leg with no price in the journal: left out of the books' read, still on the record.
    _ticket(conn, "nba", "2026-12-11", "LAL@DEN", "lost", 0.30, 3.5, [
        ("J", "reb", "OVER", 5.5, None, 0.66, "lost", None),
        ("K", "ast", "UNDER", 3.5, -150, 0.60, "won", 0.60)])
    conn.commit()
    return conn


def test_each_kind_reads_its_tickets_at_the_legs_prices_beside_the_take_price():
    rec = parlayledger.game_parlay_record(_journal())
    k = rec["nba"]["three"]
    assert k["graded"] == 4 and round(k["net_units"], 2) == round(3.2 - 1.0 + 6.0 - 1.0, 2), k["net_units"]
    b = k["at_book"]
    assert b["unpriced"] == 1, b
    a = b["all"]
    assert (a["graded"], a["wins"]) == (3, 2), a
    cut3, cut2 = parlays.BEST_CASE_SGP_TAX[3], parlays.BEST_CASE_SGP_TAX[2]
    assert a["at_take"] == round(3.2 - 1.0 + 6.0, 2), a
    legs_won = 1.5 * 1.5 * (1 + 100 / 150)
    assert a["at_legs"] == round((legs_won - 1.0) - 1.0 + (2.2 * 2.0 - 1.0), 2), a
    assert a["after_cut"] == round((legs_won * (1 - cut3) - 1.0) - 1.0 + (2.2 * 2.0 * (1 - cut2) - 1.0), 2), a
    assert a["after_cut"] < a["at_legs"] < a["at_take"], "the books pay less than the take price"
    # The take price was over the legs' product on the two -200/-150 tickets, under it on the +120 one.
    assert b["take_above_legs"] == 2, b
    p = b["playable"]
    assert (p["graded"], p["wins"]) == (1, 1) and p["at_legs"] == round(2.2 * 2.0 - 1.0, 2), p


def test_each_market_carries_the_books_own_chance_beside_ours():
    rec = parlayledger.game_parlay_record(_journal())
    rows = {m["market"]: m for m in rec["nba"]["three"]["markets"]}
    reb = rows["reb"]
    assert reb["fair_n"] == 4 and reb["fair"] == round((0.64 + 0.58 + 0.63 + 0.50) / 4, 3), reb
    ast = rows["ast"]
    assert ast["graded"] == 3 and ast["fair_n"] == 3 and ast["fair"] == round((0.65 + 0.62 + 0.60) / 3, 3), \
        "the voided leg is no graded leg"


def test_an_sgpx_ticket_across_games_takes_no_same_game_cut():
    """Legs from different games: a book pays their product, so its best case is the product itself."""
    conn = _journal()
    rows = conn.execute("SELECT * FROM parlays WHERE status IN ('won','lost') ORDER BY id").fetchall()
    legs = conn.execute("SELECT parlay_id, odds, status FROM parlay_legs ORDER BY parlay_id, leg_no").fetchall()
    same = parlayledger.at_book(rows, legs)
    apart = parlayledger.at_book(rows, legs, same_game=False)
    assert apart["all"]["after_cut"] == apart["all"]["at_legs"] == same["all"]["at_legs"], apart
    assert same["all"]["after_cut"] < apart["all"]["after_cut"]
    # Playable across games: the product reaches the take price (3.75 under 4.2; 4.07 under 4.3; 8.4 over 7.0).
    assert apart["playable"]["graded"] == 1 and apart["take_above_legs"] == same["take_above_legs"] == 2, apart
    src = (ROOT / "engine" / "parlayledger.py").read_text(encoding="utf-8")
    assert "priced = at_book(graded, legs, same_game=sources is None)" in src, "the SGPX read as across games"


def test_a_ticket_with_no_priced_leg_leaves_no_books_read():
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "l.db"))
    parlayledger.ensure_schema(conn)
    _ticket(conn, "nhl", "2026-12-12", "BOS@TOR", "won", 0.3, 3.5, [
        ("A", "points", "OVER", 0.5, None, 0.6, "won", None), ("B", "sog", "OVER", 1.5, None, 0.7, "won", None)])
    conn.commit()
    k = parlayledger.game_parlay_record(conn)["nhl"]["three"]
    assert k["graded"] == 1 and "at_book" not in k, k
    assert "fair" not in k["markets"][0], "no book chance kept: none said"


def test_each_cell_carries_the_band_to_the_largest_cut():
    rec = parlayledger.game_parlay_record(_journal())
    a = rec["nba"]["three"]["at_book"]["all"]
    worst3, worst2 = parlays.WORST_CASE_SGP_TAX[3], parlays.WORST_CASE_SGP_TAX[2]
    legs_won = 1.5 * 1.5 * (1 + 100 / 150)
    assert a["after_worst"] == round((legs_won * (1 - worst3) - 1.0) - 1.0 + (2.2 * 2.0 * (1 - worst2) - 1.0), 2), a
    assert a["after_worst"] < a["after_cut"] < a["at_legs"], "the largest cut pays least"
    p = rec["nba"]["three"]["at_book"]["playable"]
    assert p["after_worst"] == round(2.2 * 2.0 * (1 - worst2) - 1.0, 2), p
    # Across games (the SGPX) with no leg's club to tell its game by, no cut is taken at either end.
    conn = _journal()
    rows = conn.execute("SELECT * FROM parlays WHERE status IN ('won','lost') ORDER BY id").fetchall()
    legs = conn.execute("SELECT parlay_id, odds, status FROM parlay_legs ORDER BY parlay_id, leg_no").fetchall()
    apart = parlayledger.at_book(rows, legs, same_game=False)["all"]
    assert apart["after_worst"] == apart["after_cut"] == apart["at_legs"], apart


def test_a_leg_left_standing_alone_is_paid_as_a_single():
    """Two legs, one voided: a book pays the other at its own price, with no same-game cut at either end."""
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "l.db"))
    parlayledger.ensure_schema(conn)
    _ticket(conn, "nba", "2026-12-12", "MIA@ORL", "won", 0.4, 2.6, [
        ("A", "reb", "OVER", 6.5, 120, 0.55, "won", 0.5), ("B", "ast", "OVER", 4.5, -110, 0.6, "void", 0.55)])
    conn.commit()
    b = parlayledger.game_parlay_record(conn)["nba"]["three"]["at_book"]["all"]
    assert b["at_legs"] == 1.2 and b["after_cut"] == 1.2 and b["after_worst"] == 1.2, b
    assert parlayledger._sgp_cut(1) == parlayledger._sgp_cut(1, worst=True) == 0.0
    assert parlayledger._sgp_cut(2) == parlays.BEST_CASE_SGP_TAX[2]
    assert parlayledger._sgp_cut(5, worst=True) == parlays.WORST_CASE_SGP_TAX[3], "past the longest, the longest's"


def test_an_sgpx_tickets_legs_of_one_game_take_that_games_cut():
    """An SGPX ticket takes up to two legs from one game; a book cuts those two as a same-game parlay and multiplies
    the rest. The journal keeps the ticket's games and each leg's club: the legs of one game are found by both."""
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "l.db"))
    parlayledger.ensure_schema(conn)

    def sgpx(label, status, take, legs):
        n = conn.execute("SELECT COUNT(*) FROM parlays").fetchone()[0]
        cur = conn.execute(
            "INSERT INTO parlays (sport, date, legs_key, parlay_type, n_legs, grade, source, assumed_dec, status, "
            "pnl_units, at_start) VALUES ('nhl','2026-12-15',?,'sgpx',?,?,'sgpx',?,?,?,1)",
            (f"k{n}", len(legs), label, take, status, round(take - 1.0, 4) if status == "won" else -1.0))
        for i, (team, odds, st) in enumerate(legs, 1):
            conn.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, odds, "
                         "status) VALUES (?,?,?,?,'assists','UNDER',0.5,?,?)", (cur.lastrowid, i, f"P{n}{i}", team,
                                                                               odds, st))

    # Two Washington legs (one game) and one Utah leg: 1.5 x 1.5 x 1.6667 = 3.75, the pair cut as two legs.
    sgpx("SGPX NYI@UTA, WSH@DAL", "won", 3.7, [("WSH", -200, "won"), ("WSH", -200, "won"), ("UTA", -150, "won")])
    # A day's ticket, three legs of three games: no piece to cut.
    sgpx("SGPX day LAK@DET, SEA@NSH, TBL@PIT", "won", 3.6,
         [("LAK", -200, "won"), ("SEA", -200, "won"), ("TBL", -150, "won")])
    # A club in none of the ticket's games cannot be placed, but three legs over two games hold one pair whatever
    # the clubs say (two legs at most from one game): the label's count decides (16 December, later).
    sgpx("SGPX NYI@UTA, WSH@DAL", "won", 3.6, [("XYZ", -200, "won"), ("WSH", -200, "won"), ("UTA", -150, "won")])
    # Three legs over three games, one of them unplaced: no pair.
    sgpx("SGPX NYI@UTA, WSH@DAL, LAK@DET", "won", 3.6, [("", -200, "won"), ("WSH", -200, "won"), ("UTA", -150, "won")])
    # Four legs over three games (one pair), one unplaced and one void: the three that stood may hold the pair or
    # not, so the smallest cut takes none and the largest takes it.
    sgpx("SGPX NYI@UTA, WSH@DAL, LAK@DET", "won", 3.6,
         [("", -200, "won"), ("WSH", -200, "void"), ("UTA", -150, "won"), ("LAK", -200, "won")])
    conn.commit()
    rows = conn.execute("SELECT * FROM parlays ORDER BY id").fetchall()
    legs = conn.execute("SELECT parlay_id, team, odds, status, book FROM parlay_legs ORDER BY parlay_id, leg_no"
                        ).fetchall()
    one = parlayledger.at_book(rows[:1], legs, same_game=False)["all"]
    best2, worst2 = parlays.BEST_CASE_SGP_TAX[2], parlays.WORST_CASE_SGP_TAX[2]
    assert one["at_legs"] == 2.75, one
    assert one["after_cut"] == round(3.75 * (1 - best2) - 1.0, 2), one
    assert one["after_worst"] == round(3.75 * (1 - worst2) - 1.0, 2), one
    # Not on offer at its take price of 3.7: 3.75 less the pair's smallest cut is 3.6.
    assert parlayledger.at_book(rows[:1], legs, same_game=False)["playable"]["graded"] == 0
    for t in (rows[1], rows[3]):
        b = parlayledger.at_book([t], legs, same_game=False)["all"]
        assert b["after_cut"] == b["after_worst"] == b["at_legs"] == 2.75, (t["grade"], b)
    counted = parlayledger.at_book([rows[2]], legs, same_game=False)["all"]
    assert (counted["at_legs"], counted["after_cut"], counted["after_worst"]) == (
        2.75, one["after_cut"], one["after_worst"]), counted
    voided = parlayledger.at_book([rows[4]], legs, same_game=False)["all"]
    assert (voided["at_legs"], voided["after_cut"], voided["after_worst"]) == (
        2.75, 2.75, round(3.75 * (1 - worst2) - 1.0, 2)), voided
    # The count rests on the builder's own limit: two legs at most from one game.
    assert parlayledger._SGPX_MOST_A_GAME == sgpx_mod.MAX_PER_GAME
    assert parlayledger._label_games("SGPX day LAK@DET, SEA@NSH") == ["LAK@DET", "SEA@NSH"]
    assert parlayledger._leg_game("SGPX day LAK@DET, SEA@NSH", "nsh") == "SEA@NSH"
    assert parlayledger._leg_game("WSH@DAL", "DAL") == "WSH@DAL"
    assert parlayledger._leg_game("SGPX NYI@UTA, WSH@DAL", "") is None
    assert parlayledger._leg_game("SGPX NYI@UTA, WSH@DAL", "BOS") is None


def test_where_the_label_counts_the_pairs_the_placed_legs_clubs_still_count():
    """16 December, 15:00Z. Where a leg cannot be placed and one voided, the legs the clubs do place settle which
    pair stood: the band is taken over the placements the clubs and the label both allow, not the count alone."""
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "l.db"))
    parlayledger.ensure_schema(conn)
    for n, legs in enumerate((
            # The two that stood are both Washington's: one game's pair, cut at both ends.
            [("WSH", -200, "won"), ("WSH", -200, "won"), ("XYZ", -150, "void")],
            # The two that stood are in different games: no pair at either end.
            [("WSH", -200, "won"), ("UTA", -150, "won"), ("XYZ", -200, "void")],
            # Three legs the clubs put in one game, which the builder never makes: the label's count alone.
            [("WSH", -200, "won"), ("DAL", -200, "won"), ("WSH", -200, "won"), ("XYZ", -200, "won")])):
        cur = conn.execute(
            "INSERT INTO parlays (sport, date, legs_key, parlay_type, n_legs, grade, source, assumed_dec, status, "
            "pnl_units, at_start) VALUES ('nhl','2026-12-15',?,'sgpx',?,'SGPX NYI@UTA, WSH@DAL','sgpx',3.6,'won',"
            "2.6,1)", (f"k{n}", len(legs)))
        for i, (team, odds, st) in enumerate(legs, 1):
            conn.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, odds, "
                         "status) VALUES (?,?,?,?,'assists','UNDER',0.5,?,?)", (cur.lastrowid, i, f"P{n}{i}", team,
                                                                               odds, st))
    conn.commit()
    rows = conn.execute("SELECT * FROM parlays ORDER BY id").fetchall()
    legs = conn.execute("SELECT parlay_id, team, odds, status, book FROM parlay_legs ORDER BY parlay_id, leg_no"
                        ).fetchall()
    best2, worst2 = parlays.BEST_CASE_SGP_TAX[2], parlays.WORST_CASE_SGP_TAX[2]
    pair = parlayledger.at_book(rows[:1], legs, same_game=False)["all"]
    assert (pair["at_legs"], pair["after_cut"], pair["after_worst"]) == (
        1.25, round(2.25 * (1 - best2) - 1.0, 2), round(2.25 * (1 - worst2) - 1.0, 2)), pair
    apart = parlayledger.at_book(rows[1:2], legs, same_game=False)["all"]
    assert (apart["at_legs"], apart["after_cut"], apart["after_worst"]) == (1.5, 1.5, 1.5), apart
    odd = parlayledger.at_book(rows[2:3], legs, same_game=False)["all"]
    assert odd["after_cut"] == round(1.5 ** 4 * (1 - best2) ** 2 - 1.0, 2), odd
    assert odd["after_worst"] == round(1.5 ** 4 * (1 - worst2) ** 2 - 1.0, 2), odd
    # The placements themselves: every game used, two legs at most in one, the placed legs where their clubs say.
    assert parlayledger._placements(2, {0: 1, 1: 1}, 3) == [(1, 1, 0)]
    assert parlayledger._placements(2, {0: 1, 1: 0}, 3) == [(1, 0, 0), (1, 0, 1)]
    assert parlayledger._placements(2, {0: 1, 1: 1, 2: 1}, 4) == []
    assert parlayledger._placements(2, {}, 13) == [], "more than _PLACEMENTS_MOST to try: the count decides"


def test_a_ticket_whose_legs_name_more_than_one_book_is_counted():
    conn = _journal()
    ids = [r[0] for r in conn.execute("SELECT id FROM parlays ORDER BY id")]
    # The first ticket's legs at two books; the second's at one; the third's legs name none.
    for leg_no, book in ((1, "fanduel"), (2, "draftkings"), (3, "fanduel")):
        conn.execute("UPDATE parlay_legs SET book=? WHERE parlay_id=? AND leg_no=?", (book, ids[0], leg_no))
    conn.execute("UPDATE parlay_legs SET book='FanDuel' WHERE parlay_id=?", (ids[1],))
    conn.commit()
    b = parlayledger.game_parlay_record(conn)["nba"]["three"]["at_book"]
    assert b["mixed_books"] == 1, b
    # Each cell counts its own (16 December, later): the third ticket, on offer at its take price when posted, takes
    # its legs from two books too, so it was on offer only leg by leg, each at its own best book.
    for leg_no, book in ((1, "fanduel"), (2, "draftkings")):
        conn.execute("UPDATE parlay_legs SET book=? WHERE parlay_id=? AND leg_no=?", (book, ids[2], leg_no))
    conn.commit()
    b = parlayledger.game_parlay_record(conn)["nba"]["three"]["at_book"]
    assert (b["mixed_books"], b["all"]["mixed"], b["playable"]["graded"], b["playable"]["mixed"]) == (2, 2, 1, 1), b
    # A leg row without a book column at all (an older reader's select) counts as naming none.
    rows = conn.execute("SELECT * FROM parlays WHERE status IN ('won','lost') ORDER BY id").fetchall()
    legs = conn.execute("SELECT parlay_id, odds, status FROM parlay_legs ORDER BY parlay_id, leg_no").fetchall()
    assert parlayledger.at_book(rows, legs)["mixed_books"] == 0


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
