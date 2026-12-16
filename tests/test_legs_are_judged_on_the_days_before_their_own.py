"""The legs at their books' own prices, walked forward (engine/legsatbook, homecheck `legsatbook`, 15 December 2026).

The game reports' parlays and SGPX tickets are graded at our take price, which stands above what a book pays for the
same legs; at each leg's own quote, multiplied, the record's tickets lost money where the take price says they made
it. Whether a rule that lets a leg ride only while legs like it beat their prices would have paid is a question for
the posted tickets, judged honestly: each ticket only on the legs graded on the days BEFORE its own, each bet once
however many tickets it rode. What these hold:

  * a ticket is judged on earlier days' legs only, never its own day's (a look-ahead would sink a ticket the walk
    must pass), and a leg under the least record a cell needs is unjudged and passes;
  * a bet that rode three tickets counts once, in the cells and in the walk;
  * the passing and failing tickets are priced at the record's own arithmetic (parlayledger.at_book): the legs'
    quotes multiplied, a book's same-game cut on a game's own parlays and none on the SGPX, and our take price
    (16 December: an SGPX ticket's legs of one game take that game's cut, at both ends of the band);
  * the BAR is worked out as it was registered on 15 December (the smallest cut, none on the SGPX), and the same
    test with those legs cut and after the largest cut is said beside it, not as the bar (16 December, 15:00Z: bit
    for bit, so a game's ticket left with one leg standing is cut as two legs there, as that day's arithmetic did;
    the line beside it pays that leg as a single);
  * the bar holds only where the passing tickets made money after the cut AND beat the others by more than two
    standard errors;
  * the read is homecheck's `legsatbook`, read-only and apart from `all`, and a journal it cannot read is one line.

Run directly: python3 tests/test_legs_are_judged_on_the_days_before_their_own.py
"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import legsatbook as LB          # noqa: E402
from engine import parlayledger as PL        # noqa: E402

MIN = 4                                      # the least record a cell needs, in the fixture
GOOD, BAD = ("ast", "UNDER", -150), ("stl", "UNDER", -200)   # 1.667 and 1.5 as decimals


def _journal():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    PL.ensure_schema(c)
    ids = {}

    def ticket(name, day, legs, source="game_two", take=4.0):
        won = all(st == "won" for _p, _k, st in legs)
        cur = c.execute(
            "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, source, at_start, status, "
            "pnl_units, assumed_dec, notional_units) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            ((day + "T12:00:00") if day[:2] == "20" and len(day) == 10 else "", "nba", day, name, "game", len(legs),
             source, 1, "won" if won else "lost", (take - 1.0) if won else -1.0, take, 1.0))
        for i, (player, (market, side, odds), st) in enumerate(legs):
            c.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, market, side, line, odds, status) "
                      "VALUES (?,?,?,?,?,?,?,?)", (cur.lastrowid, i, player, market, side, 1.5, odds, st))
        ids[name] = cur.lastrowid

    d1, d2, d3 = "2026-12-01", "2026-12-02", "2026-12-03"
    # Day 1: nothing before it, every ticket unjudged. Steals bet S1 rides two tickets: one bet.
    ticket("T1", d1, [("A1", GOOD, "won"), ("S1", BAD, "lost")])
    ticket("T2", d1, [("A2", GOOD, "won"), ("S1", BAD, "lost")])
    ticket("T3", d1, [("A3", GOOD, "won"), ("S2", BAD, "lost")])
    ticket("T4", d1, [("A4", GOOD, "lost"), ("S3", BAD, "won")])
    # Day 2: assists have 4 legs before it (3 won: +25% at -150) and pass; steals have 3 (S1 once), unjudged.
    ticket("T5", d2, [("A5", GOOD, "won"), ("S4", BAD, "lost")])
    ticket("T6", d2, [("A6", GOOD, "won"), ("A7", GOOD, "won")])
    # Day 3: steals have 4 legs before it, 1 won at -200 (-62.5%): a steals leg fails its ticket, even one that won.
    ticket("T7", d3, [("A8", GOOD, "won"), ("S5", BAD, "won")])
    ticket("T8", d3, [("A9", GOOD, "won"), ("A10", GOOD, "lost")])
    ticket("T9", d3, [("A11", GOOD, "won"), ("A12", GOOD, "won")], source="sgpx_props")
    # A week-labelled ticket with no day it can be put on: neither side of the walk.
    ticket("T10", "2026-W49", [("A13", GOOD, "lost"), ("A14", GOOD, "won")])
    c.commit()
    return c, ids


def test_each_ticket_is_judged_on_the_days_before_its_own():
    c, ids = _journal()
    w = LB.walk(LB.load(c), MIN)
    gp, sg = w["game parlays"], w["SGPX"]
    # T5 passes: its steals leg had three bets behind it (S1 once), and day 2's own legs are not yet the record.
    assert sorted(gp["pass"]) == sorted(ids[k] for k in ("T1", "T2", "T3", "T4", "T5", "T6", "T8")), gp
    assert gp["fail"] == [ids["T7"]], gp
    assert gp["undated"] == 1 and ids["T10"] not in gp["pass"] + gp["fail"]
    assert sg["pass"] == [ids["T9"]] and not sg["fail"], sg


def test_a_bet_counts_once_however_many_tickets_it_rode():
    c, _ids = _journal()
    cells = LB.cells(LB.load(c))
    st, ast = cells[("nba", "stl", "UNDER")], cells[("nba", "ast", "UNDER")]
    assert (st["n"], st["won"]) == (5, 2), st                       # S1 to S5, S1 on two tickets
    assert abs(st["ret"] - (2 * 0.5 - 3) / 5) < 1e-9 and abs(st["dec"] - 1.5) < 1e-9, st
    # A1 to A12 and the undated ticket's two: 14 bets, 11 won, at -150.
    assert (ast["n"], ast["won"]) == (14, 11), ast
    assert abs(ast["ret"] - (11 * (2 / 3) - 3) / 14) < 1e-9, ast


def test_the_sides_are_priced_as_the_record_prices_them():
    c, ids = _journal()
    lines = LB.report(c, min_prior=MIN, min_cell=1)
    text = "\n".join(lines)
    # Passing game parlays: T6 won at the legs' 1.667 x 1.667 = 2.78 (+1.78u; 2.78 x 0.96 - 1 = +1.67u after a
    # book's two-leg cut; +3.0u at our 4.0 take price), the other six lost a unit each.
    assert ("every leg passing: 7 tickets, 1 won; at the legs' quotes -4.2u (-60.3%), after the smallest cut -4.3u "
            "(-61.9%), after the largest -4.6u (-66.3%), at our take price -3.0u") in text, text
    # T7, the steals ticket that won anyway: 1.667 x 1.5 = 2.5 (+1.5u; 2.5 x 0.96 - 1 = +1.4u).
    assert ("a leg not passing: 1 ticket, 1 won; at the legs' quotes +1.5u (+150.0%), after the smallest cut +1.4u "
            "(+140.0%), after the largest +1.1u (+112.0%), at our take price +3.0u") in text, text
    # The SGPX ticket, legs from different games: no same-game cut.
    sgpx = text[text.index("    SGPX:"):]
    assert ("every leg passing: 1 ticket, 1 won; at the legs' quotes +1.8u (+178.0%), after the smallest cut +1.8u "
            "(+178.0%), after the largest +1.8u (+178.0%), at our take price +3.0u") in sgpx, sgpx
    assert "nba  stl          UNDER     5 legs, hit  40.0% at 1.50 on average:  -40.0%" in text, text
    assert ("BAR (registered 15 December 2026, with that day's arithmetic: after the smallest cut a book takes, none on "
            "the SGPX): ") in text, text
    assert "(These are the tickets the builder made." in text


def test_the_bar_asks_money_after_the_cut_and_two_errors():
    up = {"n": 400, "after_cut": 12.0, "mean": 0.03, "se": 0.02}
    down = {"n": 900, "after_cut": -90.0, "mean": -0.10, "se": 0.015}
    holds, words = LB.verdict(up, down)
    assert holds and words.startswith("HOLDS") and "z 5.20" in words, words
    # Ahead of the rest by far, still losing after the cut: no.
    holds, words = LB.verdict(dict(up, after_cut=-1.0), down)
    assert not holds and words.startswith("DOES NOT HOLD"), words
    # Making money, not two errors clear of the rest: no.
    holds, words = LB.verdict(up, dict(down, mean=0.0))
    assert not holds and "z 1.20" in words, words
    holds, words = LB.verdict(up, {"n": 0, "after_cut": 0.0, "mean": None, "se": None})
    assert not holds and words.startswith("not judged"), words


def test_each_side_says_both_ends_of_the_cut_and_the_tickets_that_mix_books():
    """16 December 2026: "after the cut" was the smallest cut a book takes, the kind end of a band nobody has measured.
    Each side says the largest beside it and how many tickets took their legs from more than one book; an SGPX
    ticket's two legs of one game take that game's cut (the legs' clubs are read); the bar stands as registered, and
    the same test at the largest cut is said beside it."""
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    PL.ensure_schema(c)
    cur = c.execute(
        "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, grade, source, at_start, status, "
        "pnl_units, assumed_dec, notional_units) VALUES ('2026-12-15T12:00:00','nhl','2026-12-15','k','sgpx',3,"
        "'SGPX NYI@UTA, WSH@DAL','sgpx_props',1,'won',2.6,3.6,1.0)")
    for i, (team, odds, book) in enumerate((("WSH", -200, "fanduel"), ("WSH", -200, "draftkings"),
                                            ("UTA", -150, "fanduel"))):
        c.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, odds, book, status) "
                  "VALUES (?,?,?,?,'assists','UNDER',0.5,?,?,'won')", (cur.lastrowid, i, f"P{i}", team, odds, book))
    c.commit()
    (_n, same, tickets, legs), = [p for p in LB.load(c) if p[0] == "SGPX"]
    g = LB.tally(LB.priced(tickets, legs, same))
    # 1.5 x 1.5 x 1.667 = 3.75; the two Washington legs are one game's: 3.75 x 0.96 - 1 and 3.75 x 0.85 - 1.
    assert (g["at_legs"], g["after_cut"], g["after_worst"], g["mixed"]) == (2.75, 2.6, 2.19, 1), g
    text = "\n".join(LB.report(c, min_prior=MIN, min_cell=1))
    assert ("every leg passing: 1 ticket, 1 won; at the legs' quotes +2.8u (+275.0%), after the smallest cut +2.6u "
            "(+260.0%), after the largest +2.2u (+219.0%), at our take price +2.6u; 1 with legs at more than one book"
            ) in text, text
    assert "The same after the largest cut (not the bar, said beside it): " in text, text
    # The bar stands at the smallest cut; at the largest the same tickets can fail it.
    up = {"n": 400, "after_cut": 12.0, "mean": 0.03, "se": 0.02, "after_worst": -20.0, "mean_worst": -0.05,
          "se_worst": 0.02}
    down = {"n": 900, "after_cut": -90.0, "mean": -0.10, "se": 0.015, "after_worst": -150.0, "mean_worst": -0.17,
            "se_worst": 0.015}
    holds, words = LB.verdict(up, down)
    assert holds and "after the smallest cut" in words and "z 5.20" in words, words
    holds, words = LB.verdict(up, down, worst=True)
    assert not holds and "-20.0u after the largest cut" in words and "z 4.80" in words, words


def test_the_bar_is_worked_out_as_registered_and_the_corrections_beside_it():
    """The BAR was registered on 15 December with no cut on the SGPX. An SGPX ticket can hold two legs of one game,
    and since 16 December those take that game's cut; the bar's own figure is still worked out as registered, and the
    corrected figure and the largest cut are said beside it, each on its own line, neither as the bar."""
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    PL.ensure_schema(c)
    cur = c.execute(
        "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, grade, source, at_start, status, "
        "pnl_units, assumed_dec, notional_units) VALUES ('2026-12-15T12:00:00','nhl','2026-12-15','k','sgpx',3,"
        "'SGPX NYI@UTA, WSH@DAL','sgpx_props',1,'won',2.6,3.6,1.0)")
    for i, (team, odds) in enumerate((("WSH", -200), ("WSH", -200), ("UTA", -150))):
        c.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, odds, book, status) "
                  "VALUES (?,?,?,?,'assists','UNDER',0.5,?,'fanduel','won')", (cur.lastrowid, i, f"P{i}", team, odds))
    c.commit()
    (_n, same, tickets, legs), = [p for p in LB.load(c) if p[0] == "SGPX"]
    (_t, r), = LB.priced(tickets, legs, same)
    # 1.5 x 1.5 x 1.667 = 3.75: as registered, the product (no cut on the SGPX); with the pair cut, 3.75 x 0.96.
    assert (r["as_registered"], r["after_cut"], r["after_worst"]) == (2.75, 2.6, 2.19), r
    g = LB.tally([(_t, r)])
    assert (g["as_registered"], g["mean_reg"], g["se_reg"]) == (2.75, 2.75, None), g
    # A game's own tickets read the same either way, their cut always taken...
    c2, _ids = _journal()
    (_n2, same2, tickets2, legs2), = [p for p in LB.load(c2) if p[0] == "game parlays"]
    assert all(row["as_registered"] == row["after_cut"] for _t2, row in LB.priced(tickets2, legs2, same2))
    # ...but one left with a single leg standing: 15 December's arithmetic cut it as two legs (_sgp_cut's clamp),
    # 16 December's pays it as a single. Won at +120 with the other leg void: 2.2 x 0.96 - 1 as registered.
    c3 = sqlite3.connect(":memory:")
    c3.row_factory = sqlite3.Row
    PL.ensure_schema(c3)
    cur = c3.execute(
        "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, grade, source, at_start, status, "
        "pnl_units, assumed_dec, notional_units) VALUES ('2026-12-15T12:00:00','nba','2026-12-15','k1','game',2,"
        "'MIA@ORL','game_two',1,'won',1.6,2.6,1.0)")
    for i, (odds, st) in enumerate(((120, "won"), (-110, "void"))):
        c3.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, odds, status) "
                   "VALUES (?,?,?,'MIA','reb','OVER',6.5,?,?)", (cur.lastrowid, i, f"L{i}", odds, st))
    c3.commit()
    (_n3, same3, tickets3, legs3), = [p for p in LB.load(c3) if p[0] == "game parlays"]
    (_t3, lone), = LB.priced(tickets3, legs3, same3)
    assert (lone["as_registered"], lone["after_cut"], lone["after_worst"]) == (
        round(2.2 * (1 - PL._sgp_cut(2)) - 1.0, 2), 1.2, 1.2), lone
    # The bar reads the registered figure, and only the registered one is called the bar.
    up = {"n": 400, "after_cut": -2.0, "mean": 0.01, "se": 0.02, "as_registered": 12.0, "mean_reg": 0.03,
          "se_reg": 0.02, "after_worst": -20.0, "mean_worst": -0.05, "se_worst": 0.02}
    down = {"n": 900, "after_cut": -95.0, "mean": -0.11, "se": 0.015, "as_registered": -90.0, "mean_reg": -0.10,
            "se_reg": 0.015, "after_worst": -150.0, "mean_worst": -0.17, "se_worst": 0.015}
    holds, words = LB.verdict(up, down, registered=True)
    assert holds and "+12.0u after the smallest cut" in words and "z 5.20" in words, words
    holds, words = LB.verdict(up, down)
    assert not holds and "-2.0u after the smallest cut" in words, words
    # On a journal where the two differ: an SGPX ticket of day 3 with two Washington legs, every leg an assists
    # under (passing), won at 1.667 cubed = 4.63 (+3.63u as registered, 4.63 x 0.96 - 1 = +3.45u with the pair
    # cut); and a second game ticket with a steals leg (failing), so both sides can be judged.
    for name, grade, source, legs in (
            ("T11", "SGPX NYI@UTA, WSH@DAL", "sgpx_props", (("A15", "WSH", "won"), ("A16", "WSH", "won"),
                                                           ("A17", "UTA", "won"))),
            ("T12", None, "game_two", (("A18", None, "won"), ("S6", None, "lost")))):
        won = all(st == "won" for _p, _tm, st in legs)
        cur = c2.execute(
            "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, grade, source, at_start, status, "
            "pnl_units, assumed_dec, notional_units) VALUES ('2026-12-03T12:00:00','nba','2026-12-03',?,?,?,?,?,1,?,"
            "?,5.0,1.0)", (name, "sgpx" if grade else "game", len(legs), grade, source, "won" if won else "lost",
                           4.0 if won else -1.0))
        for i, (player, team, st) in enumerate(legs):
            market, side, odds = BAD if player.startswith("S") else GOOD
            c2.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, odds, status) "
                       "VALUES (?,?,?,?,?,?,?,?,?)", (cur.lastrowid, i, player, team, market, side, 1.5, odds, st))
    c2.commit()
    text = "\n".join(LB.report(c2, min_prior=MIN, min_cell=1))
    lines = [ln for ln in text.splitlines() if ln.startswith("  BAR") or ln.startswith("  The same")]
    assert [ln.split(":")[0] for ln in lines] == [
        "  BAR (registered 15 December 2026, with that day's arithmetic",
        "  The same with 16 December's corrections (an SGPX ticket's legs of one game cut, a ticket left with one "
        "leg paid as a single; not the bar, said beside it)",
        "  The same after the largest cut (not the bar, said beside it)"], lines
    figure = [float(ln.split("the passing tickets ")[1].split("u ")[0]) for ln in lines]
    # The bar's figure is the registered one: the pair's cut (3.63 - 3.45 = 0.18u) is in the line beside it only.
    assert round(figure[0] - figure[1], 1) in (0.1, 0.2) and figure[2] < figure[1], (figure, lines)


def test_it_is_homechecks_own_read_and_says_when_it_cannot_read():
    import homecheck
    assert "legsatbook" in homecheck.CHECKS and homecheck.CHECKS["legsatbook"][2] is False
    c, _ids = _journal()
    assert homecheck.legsatbook(c)[0].startswith("LEGS AT THEIR BOOKS' PRICES")
    empty = sqlite3.connect(":memory:")
    empty.row_factory = sqlite3.Row
    PL.ensure_schema(empty)
    assert LB.report(empty)[1] == "  no graded tickets"
    gone = sqlite3.connect(":memory:")
    gone.close()
    got = LB.report(gone)
    assert len(got) == 2 and got[1].startswith("  the journal could not be read (ProgrammingError"), got


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("  ok ", t.__name__)
    print(f"\n{len(tests)} tests passed.")
