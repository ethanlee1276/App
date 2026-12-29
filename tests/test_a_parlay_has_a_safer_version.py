"""Beside each of a game's two- and three-leg parlays: the same men at easier numbers, at one book (engine/saferlines,
29 December 2026).

The owner's research for the Giants at Lions game asked for much less of the same men than our report did and six of
its seven legs came in; every player-prop parlay of ours lost. Our legs sit at the number nearest -250 because no pick
may be heavier (the owner's own word), so the safer version is a second ticket beside ours, never ours made easier.
What these hold:

  * every leg at one book, moved to the number that book prices nearest -400, -250 to -700, half points only; a leg with
    none keeps its own number if that book lists it, or that book makes none;
  * the chance is never more than the book's own price less its cut, and a leg we like less than the book stays so;
  * an easier number is never said to land less often than the leg's own, nor a version than the parlay it stands under;
  * a posted ticket keeps the version it went up with, and one posted without gets none later;
  * our own tickets are the same with it on and off;
  * the journal keeps it once and grades it off each man's real number, apart from the record.

    python3 tests/test_a_parlay_has_a_safer_version.py
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())
os.environ.pop("QB_SAFER_LINES", None)

from engine import gameparlays as GP, ledger, parlayledger as PL, saferlines as SL, sliplive  # noqa: E402

EG = __import__("test_each_game_gets_its_parlays")                  # the shared fixture (a sibling test file)
TP = __import__("test_the_parlays_are_made_of_the_reports_picks")
PC = __import__("test_a_posted_parlay_never_changes")


def _row(player, market, main, ladder):
    """A board row as the odds feed leaves it: each book's main line, then its other numbers."""
    return {"player": player, "market": market,
            "all_lines": [{"book": b, "line": l, "over_odds": o, "under_odds": u} for b, l, o, u in main],
            "alt_lines": [{"book": b, "line": l, "over_odds": o, "under_odds": u} for b, l, o, u in ladder]}


GIBBS = _row("Jahmyr Gibbs", "rush_yds", [("FanDuel", 104.5, -114, -114), ("DraftKings", 103.5, -115, -113)],
             [("FanDuel", 89.5, -210, 0), ("FanDuel", 79.5, -325, 0), ("FanDuel", 69.5, -550, 0),
              ("DraftKings", 89.5, -205, 0), ("DraftKings", 79.5, -300, 0), ("DraftKings", 69.5, -480, 0)])
NABERS = _row("Malik Nabers", "receptions", [("FanDuel", 5.5, -120, -110)],
              [("FanDuel", 4.5, -250, 0), ("FanDuel", 3.5, -480, 0), ("DraftKings", 4.5, -245, 0),
               ("DraftKings", 3.5, -455, 0)])


def _leg(player, team, market, side, line, odds, p, **more):
    return dict({"player": player, "team": team, "market": market, "market_label": market.replace("_", " "),
                 "side": side, "line": line, "odds": odds, "book": "FanDuel", "p": p}, **more)


def _legs():
    return [_leg("Jahmyr Gibbs", "DET", "rush_yds", "OVER", 89.5, -210, 0.65),
            _leg("Malik Nabers", "NYG", "receptions", "OVER", 4.5, -250, 0.68)]


def _index(*rows):
    return sliplive.quote_index({"recommendations": list(rows)})


def _implied(odds):
    return 1.0 / GP._dec(odds)


def test_the_same_men_at_easier_numbers_at_one_book():
    legs = _legs()
    v = SL.version(legs, _index(GIBBS, NABERS), 0.442, 0.442)
    # FanDuel's -325 is nearer -400 than its -550. DraftKings' nearest is -480, so its two pay less: FanDuel it is.
    assert v["book"] == "FanDuel" and v["moved"] == 2, v
    assert [(m["line"], m["odds"], m["moved"]) for m in v["legs"]] == [(79.5, -325, True), (3.5, -480, True)], v
    assert v["pays"] == GP._price_words(v["dec"]) == "-172", v
    # The least price worth taking it at, by the posted ticket's rule (5% over fair), and its legs never multiply to it.
    assert v["take"] == GP._price_words(1.05 / v["joint"]) == "-131" and v["dec"] < 1.0 / v["joint"], v
    for l, m in zip(legs, v["legs"]):
        # Never more than the book's own price for it less its cut, and likelier than the leg it stands for.
        assert l["p"] < m["p"] <= _implied(m["odds"]) / SL.EASIER_HOLD + 1e-4, (l["p"], m)
    assert abs(v["dec"] - GP._dec(v["legs"][0]["odds"]) * GP._dec(v["legs"][1]["odds"])) < 1e-3, v
    assert abs(v["joint"] - v["legs"][0]["p"] * v["legs"][1]["p"]) < 1e-3, "no link between them: the two multiplied"
    assert [m["pick"] for m in v["legs"]] == [GP.pick_words(dict(l, line=m["line"])) for l, m in zip(legs, v["legs"])]
    assert v["legs"][1]["pick"].startswith("Malik Nabers over 3.5"), v["legs"][1]
    # Legs that pull against each other keep the same share off; a link that helped is not counted again.
    apart = SL.version(legs, _index(GIBBS, NABERS), 0.40, 0.442)
    assert abs(apart["joint"] - v["joint"] * 0.40 / 0.442) < 1e-3, apart
    assert SL.version(legs, _index(GIBBS, NABERS), 0.50, 0.442)["joint"] == v["joint"]
    # The legs handed in are the ticket's own, and they are left as they were.
    assert legs == _legs()


def test_an_under_steps_up_and_a_whole_number_is_left_out():
    low = _row("Trey McBride", "receptions", [("DraftKings", 6.5, -115, -115)],
               [("DraftKings", 7.5, 0, -230), ("DraftKings", 8.0, 0, -400), ("DraftKings", 8.5, 0, -330),
                ("DraftKings", 5.5, 0, -400)])
    legs = [_leg("Trey McBride", "ARI", "receptions", "UNDER", 7.5, -230, 0.67), _legs()[0]]
    v = SL.version(legs, _index(low, GIBBS))
    assert v["book"] == "DraftKings", "FanDuel lists nothing on the first man"
    assert v["legs"][0]["line"] == 8.5 and v["legs"][0]["odds"] == -330, v["legs"][0]


def test_how_much_we_like_a_leg_goes_with_it():
    """Our chance moves by what the book's own two prices say the easier number is worth: a leg we like less than the
    book does stays under the book's, and one we like more is held to it."""
    ix = _index(GIBBS, NABERS)
    under = SL.version([_leg("Jahmyr Gibbs", "DET", "rush_yds", "OVER", 89.5, -210, 0.60), _legs()[1]], ix)["legs"][0]
    over = SL.version([_leg("Jahmyr Gibbs", "DET", "rush_yds", "OVER", 89.5, -210, 0.75), _legs()[1]], ix)["legs"][0]
    top = _implied(over["odds"]) / SL.EASIER_HOLD
    assert abs(over["p"] - top) < 1e-3, (over, top)
    assert 0.60 < under["p"] < top - 0.02, (under, top)


def test_a_leg_with_no_easier_number_keeps_its_own_or_the_book_makes_none():
    only = _row("Isaiah Likely", "receptions", [("FanDuel", 3.5, -225, 170), ("DraftKings", 3.5, -220, 165)],
                [("DraftKings", 2.5, -900, 0)])
    legs = _legs() + [_leg("Isaiah Likely", "NYG", "receptions", "OVER", 3.5, -225, 0.68)]
    v = SL.version(legs, _index(GIBBS, NABERS, only))
    assert v["moved"] == 2 and [m["moved"] for m in v["legs"]] == [True, True, False], v
    assert v["legs"][2]["line"] == 3.5 and v["legs"][2]["p"] == 0.68, "-900 is past the heaviest: he stays where he was"
    assert v["legs"][2]["odds"] == {"FanDuel": -225, "DraftKings": -220}[v["book"]], "at that book's own price"
    # A man neither of the two books lists: no slip of theirs holds all of it.
    away = _row("Isaiah Likely", "receptions", [("BetMGM", 3.5, -225, 170)], [("BetMGM", 2.5, -400, 0)])
    assert SL.version(legs, _index(GIBBS, NABERS, away)) is None
    assert SL.version(legs[:1], _index(GIBBS)) is None and SL.version(legs, {}) is None and SL.version([], None) is None


def test_a_book_that_will_not_take_two_of_them_together_is_passed_over():
    """DraftKings refuses an assists over beside a steals under of one game (parlays.REFUSED_PAIRS)."""
    ast = _row("Tyrese Maxey", "ast", [("DraftKings", 6.5, -200, 150), ("FanDuel", 6.5, -205, 155)],
               [("DraftKings", 5.5, -400, 0), ("FanDuel", 5.5, -520, 0)])
    stl = _row("Jalen Johnson", "stl", [("DraftKings", 1.5, 140, -190), ("FanDuel", 1.5, 145, -195)],
               [("DraftKings", 2.5, 0, -400), ("FanDuel", 2.5, 0, -520)])
    both = [_leg("Tyrese Maxey", "PHI", "ast", "OVER", 6.5, -200, 0.66, opponent="ATL"),
            _leg("Jalen Johnson", "ATL", "stl", "UNDER", 1.5, -190, 0.64, opponent="PHI")]
    assert SL.version(both, _index(ast, stl))["book"] == "FanDuel", "though DraftKings' two pay more"
    apart = [both[0], dict(both[1], side="OVER", odds=140, p=0.40)]
    assert SL.version(apart, _index(ast, stl))["book"] == "DraftKings", "an over beside an over it takes"


def test_nothing_easier_or_nothing_near_it_makes_none():
    flat = _row("Jahmyr Gibbs", "rush_yds", [("FanDuel", 89.5, -210, 160)], [])
    alone = _row("Malik Nabers", "receptions", [("FanDuel", 4.5, -250, 190)], [])
    assert SL.version(_legs(), _index(flat, alone)) is None, "no leg moves: the parlay itself"

    def two(a, b, own=-210):
        return SL.version(_legs(), _index(
            _row("Jahmyr Gibbs", "rush_yds", [("FanDuel", 89.5, own, 160)], [("FanDuel", 49.5, a, 0)]),
            _row("Malik Nabers", "receptions", [("FanDuel", 4.5, -250, 190)], [("FanDuel", 3.5, b, 0)])))
    assert two(-700, -700)["dec"] > 1.3 and two(-701, -300)["moved"] == 1, "past -700 is no number of ours"
    # A number barely likelier than the leg's own is not another ticket, nor is one we could have picked ourselves.
    assert two(-255, -258, own=-240) is None and two(-249, -250) is None
    assert two(-251, -300)["moved"] == 2


def test_it_is_never_less_likely_than_what_it_stands_under():
    """Hockey's and college basketball's legs are not held to the book's chance, so ours can stand well over it: a goalie
    at 78% for 25 saves, whose 24 saves the book prices at -300, was said to make those 73% of the time."""
    saves = _row("Igor Shesterkin", "saves", [("FanDuel", 24.5, -245, 190)], [("FanDuel", 23.5, -300, 0)])
    shots = _row("Artemi Panarin", "sog", [("FanDuel", 2.5, -230, 180)], [("FanDuel", 1.5, -650, 0)])
    near = _row("Artemi Panarin", "sog", [("FanDuel", 2.5, -230, 180)], [("FanDuel", 1.5, -290, 0)])
    legs = [_leg("Igor Shesterkin", "NYR", "saves", "OVER", 24.5, -245, 0.78),
            _leg("Artemi Panarin", "NYR", "sog", "OVER", 2.5, -230, 0.74)]
    v = SL.version(legs, _index(saves, shots), 0.577, 0.577)
    assert [(m["line"], m["p"], m["moved"]) for m in v["legs"]] == [(24.5, 0.78, False), (1.5, 0.8414, True)], v
    assert all(m["p"] >= l["p"] for m, l in zip(v["legs"], legs)) and v["joint"] > 0.577, v
    assert SL.version(legs, _index(saves, near), 0.577, 0.577) is None, "neither man has an easier number"
    # A pair whose link lifts it: what helped is not counted again, so the two easier numbers can come out under it.
    assert SL.version(_legs(), _index(GIBBS, NABERS), 0.55, 0.442)["joint"] > 0.55
    assert SL.version(_legs(), _index(GIBBS, NABERS), 0.63, 0.442) is None, "no more likely than the parlay itself"


def _board():
    """The Giants game with a ladder at FanDuel and DraftKings on every man in it."""
    b = EG.board()
    for m in b["most_likely"]:
        over, step = str(m["side"]).upper() == "OVER", 1.0 if m["market"] in ("receptions", "rush_att", "pass_cmp") else 10.0
        at, own = float(m["line"]), int(m["odds"])
        rung = lambda book, line, odds: dict({"book": book, "line": line},                      # noqa: E731
                                             **({"over_odds": odds, "under_odds": 0} if over
                                                else {"over_odds": 0, "under_odds": odds}))
        way = -1.0 if over else 1.0
        m["all_lines"] = [rung("DraftKings", at, own), rung("FanDuel", at, own - 5)]
        m["alt_lines"] = [rung("DraftKings", at + way * step, -390), rung("FanDuel", at + way * step, -410),
                          rung("DraftKings", at + way * 2 * step, -1100)]
    return b


def _built(board=None, posted=None):
    return PC._build(board or _board(), posted=posted)


def test_every_parlay_of_a_game_gets_one_and_ours_stay_as_they_were():
    _b, x = _built()
    tickets = [t for k in SL.KINDS for t in x.get(k) or []]
    assert len(x["threes"]) == 3 and len(x["twos"]) == 3, (len(x["threes"]), len(x["twos"]))
    for t in tickets:
        s = t["safer"]
        assert s and s["moved"] == len(t["legs"]) and s["joint"] > t["joint"] and s["dec"] < t["naive_dec"], s
        assert [m["pick"].split(" over ")[0].split(" under ")[0] for m in s["legs"]] == [l["player"] for l in t["legs"]]
    assert all("safer" not in t for t in x.get("scorers") or []), "a scorer's bet has no easier number"
    was = os.environ.get("QB_SAFER_LINES")
    os.environ["QB_SAFER_LINES"] = "off"
    try:
        _b2, y = _built()
    finally:
        os.environ.pop("QB_SAFER_LINES") if was is None else os.environ.__setitem__("QB_SAFER_LINES", was)
    assert not any("safer" in t for k in SL.KINDS for t in y.get(k) or []), "off is off"
    bare = copy.deepcopy(x)
    for k in SL.KINDS:
        for t in bare[k]:
            t.pop("safer")
    assert json.dumps(bare, sort_keys=True, default=str) == json.dumps(y, sort_keys=True, default=str), \
        "our own tickets are the same with it on and off"


def test_a_posted_ticket_keeps_the_version_it_went_up_with():
    _b, x = _built()
    posted = PC._posted(x)
    # An hour later: every easier number is dearer, and one book's has gone.
    later = _board()
    for m in later["most_likely"]:
        for q in m["alt_lines"]:
            for side in ("over_odds", "under_odds"):
                q[side] = {-390: -450, -410: -460}.get(q[side], q[side])
        if m["player"] == "Malik Nabers":
            m["alt_lines"] = [q for q in m["alt_lines"] if q["book"] != x["threes"][0]["safer"]["book"]]
    _b2, y = _built(later, posted=posted)
    kept = lambda t: [(m["pick"], m["line"], m["odds"], m["p"]) for m in t["safer"]["legs"]]     # noqa: E731
    for k in SL.KINDS:
        assert [kept(t) for t in y[k]] == [kept(t) for t in x[k]], k
        assert [(t["safer"]["book"], t["safer"]["joint"], t["safer"]["dec"]) for t in y[k]] == \
            [(t["safer"]["book"], t["safer"]["joint"], t["safer"]["dec"]) for t in x[k]], k
    legs = [m for k in SL.KINDS for t in y[k] for m in t["safer"]["legs"]]
    assert {m.get("now") for m in legs if not m.get("gone")} <= {-450, -460}, legs
    gone = [m for m in legs if m.get("gone")]
    assert gone and all(m["pick"].startswith("Malik Nabers") and "now" not in m for m in gone), gone
    # What it pays now, at those prices; nothing where the book has one of them down.
    for k in SL.KINDS:
        for t in y[k]:
            s, dec = t["safer"], 1.0
            for m in s["legs"]:
                dec *= GP._dec(m.get("now") or m["odds"])
            assert s.get("pays_now") == (None if any(m.get("gone") for m in s["legs"]) else GP._price_words(dec)), s
            assert s.get("pays_now") != s["pays"], s
    assert any("pays_now" in t["safer"] for k in SL.KINDS for t in y[k])
    assert not any("pays_now" in t["safer"] for k in SL.KINDS for t in x[k]), "as posted, one price"
    # Posted before there were any: none turns up later, for its record would not hold it.
    old = copy.deepcopy(posted)
    for g in old.values():
        for k in SL.KINDS:
            for t in g[GP.POSTED_TICKETS].get(k) or []:
                t["safer"] = {}
    _b3, z = _built(posted=old)
    assert all(t["safer"] == {} for k in SL.KINDS for t in z[k]), [t.get("safer") for t in z["threes"]]


def test_a_game_under_way_is_never_priced_at_its_in_game_numbers():
    """A book's screen an hour in has Nabers' 3.5 catches at -2000: no price of ours, and the posted legs show none either
    (gameparlays.price_ticket)."""
    legs = _legs()
    ix = _index(GIBBS, NABERS)
    t = {"legs": legs, "joint": 0.442, "independent": 0.442}
    assert SL.attach({"twos": [t]}, ix) == 1
    live = _index(_row("Jahmyr Gibbs", "rush_yds", [("FanDuel", 104.5, -114, -114)], [("FanDuel", 79.5, -900, 0)]),
                  _row("Malik Nabers", "receptions", [("FanDuel", 6.5, -120, -110)], [("FanDuel", 4.5, -700, 0)]))
    SL.attach({"twos": [t]}, live)
    assert [(m.get("now"), m.get("gone")) for m in t["safer"]["legs"]] == [(-900, None), (None, True)], t["safer"]
    began = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)
    for l in legs:
        l["kickoff"], l["game_date"] = began.isoformat(), began.date().isoformat()
    assert all(GP.leg_under_way(l) for l in legs), "the fixture's game has started"
    SL.attach({"twos": [t]}, live)
    assert not any(k in m for m in t["safer"]["legs"] for k in ("now", "gone")) and "pays_now" not in t["safer"], t["safer"]


def test_the_card_and_the_copied_report_say_it():
    from engine import gamereport
    _b, x = _built()
    t = x["twos"][0]
    c = GP.card(t, 1, "two", "nfl")
    assert c["safer"]["pays"] == GP._price_words(t["safer"]["dec"])
    assert c["safer"]["ours"] == {"joint": t["joint"], "pays": t["naive_words"]}, c["safer"]
    line, = SL.text(c["safer"])
    assert line.startswith(f"Safer version, {t['safer']['joint']:.0%}: {t['safer']['legs'][0]['pick']} -"), line
    assert line.endswith(f"The legs multiplied pay {c['safer']['pays']} at {t['safer']['book']}; take it at {t['safer']['take']} or better"), line
    assert SL.text({k: v for k, v in c["safer"].items() if k != "take"})[0].endswith(f"at {t['safer']['book']}"), "one kept from before"
    said = gamereport.to_text({"title": "x", "sections": [{"title": "P", "blocks": [{"type": "parlays", "items": [c]}]}]})
    assert line in said, said
    none = GP.card(dict(t, safer={}), 1, "two", "nfl")
    assert "safer" not in none and SL.text(None) == [] and SL.words({}) == {}


def _conn():
    conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "l.db"))
    PL.ensure_schema(conn)
    return conn


def _grade(conn, numbers):
    """Each man's real number on every leg of his, each ticket graded as the settle pass grades it and marked as the
    game's own at its start (the Record counts no other)."""
    conn.execute("UPDATE parlays SET at_start=1")
    for i, player, side, line in conn.execute("SELECT id, player, side, line FROM parlay_legs").fetchall():
        n = numbers.get(player)
        status = "void" if n is None else "won" if (n > line if side.upper() == "OVER" else n < line) else "lost"
        conn.execute("UPDATE parlay_legs SET status=?, actual=? WHERE id=?", (status, n, i))
    for t in conn.execute("SELECT id, assumed_dec FROM parlays").fetchall():
        rows = [r[0] for r in conn.execute("SELECT status FROM parlay_legs WHERE parlay_id=?", (t[0],))]
        live = [r for r in rows if r != "void"]
        st = "void" if len(live) < 2 else "won" if all(r == "won" for r in live) else "lost"
        conn.execute("UPDATE parlays SET status=?, pnl_units=? WHERE id=?",
                     (st, 0.0 if st == "void" else t[1] - 1 if st == "won" else -1.0, t[0]))
    conn.commit()


def test_the_journal_keeps_it_once_and_reads_how_it_did():
    _b, x = _built()
    conn = _conn()
    n = PL.log_game_parlays(conn, {"games": [x]}, "nfl", "2099-W10")
    assert n == len(x["threes"]) + len(x["twos"]) + len(x["scorers"]), n
    rows = conn.execute("SELECT id, source, safer_book, safer_joint FROM parlays ORDER BY id").fetchall()
    props = [r for r in rows if r["source"] in ("game_three", "game_two")]
    assert len(props) == 6 and all(r["safer_book"] in ("FanDuel", "DraftKings") for r in props), [tuple(r) for r in rows]
    assert all(r["safer_book"] is None for r in rows if r not in props), "a scorer pair has none"
    first = x["threes"][0]
    kept = conn.execute("SELECT player, line, safer_line, safer_odds, safer_p FROM parlay_legs WHERE parlay_id=? "
                        "ORDER BY leg_no", (rows[0]["id"],)).fetchall()
    assert [(r["player"], r["safer_line"], r["safer_odds"], r["safer_p"]) for r in kept] == \
        [(l["player"], m["line"], m["odds"], m["p"]) for l, m in zip(first["legs"], first["safer"]["legs"])]
    # The next build's prices change nothing of it, journal nothing new and take no lock on the journal.
    again = copy.deepcopy(x)
    for t in again["threes"]:
        t["safer"]["legs"][0]["odds"] = -300
    assert PL.log_game_parlays(conn, {"games": [again]}, "nfl", "2099-W10") == 0 and not conn.in_transaction
    assert conn.execute("SELECT COUNT(*) FROM parlay_legs WHERE safer_odds=-300").fetchone()[0] == 0
    # Everyone one short of our number and over the easier one, but for the men who came in: ours all lose, theirs land.
    easy = {l["player"]: l for t in x["threes"] + x["twos"] for l in t["legs"]}
    between = {p: l["line"] - 0.5 if l["market"] in ("receptions", "rush_att", "pass_cmp") else l["line"] - 4.5
               for p, l in easy.items()}
    _grade(conn, between)
    rec = PL.game_parlay_record(conn)["nfl"]
    for kind, key in (("three", "threes"), ("two", "twos")):
        s = rec[kind]["safer"]
        assert (s["graded"], s["won"], s["posted_won"], s["posted_net"]) == (3, 3, 0, -3.0), (kind, s)
        assert abs(s["net"] - sum(t["safer"]["dec"] - 1 for t in x[key])) < 0.02, (kind, s)
        assert abs(s["chance"] - sum(t["safer"]["joint"] for t in x[key]) / 3) < 2e-3, (kind, s)
        assert rec[kind]["wins"] == 0 and rec[kind]["net_units"] == -3.0, "the record itself is ours alone"
    # Everyone well past our number: both land, each at its own legs' prices multiplied.
    _grade(conn, {p: l["line"] + 20 if l["side"].upper() == "OVER" else 0 for p, l in easy.items()})
    rec = PL.game_parlay_record(conn)["nfl"]
    for kind, key in (("three", "threes"), ("two", "twos")):
        s, own = rec[kind]["safer"], 0.0
        for t in x[key]:
            dec = 1.0
            for l in t["legs"]:
                dec *= GP._dec(l["odds"])
            own += dec - 1.0
        assert (s["won"], s["posted_won"]) == (3, 3) and abs(s["posted_net"] - own) < 0.01 < own - s["net"], (kind, s, own)
    assert "safer" not in (rec.get("scorers") or {})


def test_a_box_score_put_right_reaches_the_safer_version():
    """Through the settle pass itself: a back given 85 yards that night had 74 by the morning. Over 89.5 lost either way,
    so the pass left his leg alone, and the safer one's over 79.5 stood as landed for good."""
    _b, x = _built()
    conn = _conn()
    PL.log_game_parlays(conn, {"games": [x]}, "nfl", dt.date.today().isoformat())
    PL.settle(conn)                                          # each leg's own row in the singles journal, still open
    conn.execute("UPDATE parlays SET at_start=1")
    ask = "SELECT DISTINCT l.player, l.market, l.line, l.safer_line FROM parlay_legs l JOIN parlays p ON p.id=l.parlay_id "
    legs = [r for r in conn.execute(ask + "WHERE l.safer_line IS NOT NULL").fetchall()]

    def box(who, market, n):
        conn.execute("UPDATE bets SET actual=?, status=CASE WHEN ?>line THEN 'won' ELSE 'lost' END, pnl_units=0 "
                     "WHERE player=? AND market=?", (n, n, who, market))
    for who, market, line, easy in legs:
        box(who, market, (line + easy) / 2 if easy < line else line + 1)
    conn.execute("UPDATE bets SET status='won', actual=1, pnl_units=0 WHERE status='open'")
    assert PL.settle(conn)["settled"] == len(x["threes"]) + len(x["twos"]) + len(x["scorers"])
    had = PL.game_parlay_record(conn)["nfl"]["two"]
    assert had["safer"]["won"] == 3, had["safer"]
    who, market, line, easy = next(r for r in legs if r[3] < r[2] and any(r[0] in str(t["legs"]) for t in x["twos"]))
    box(who, market, easy - 1)
    assert PL.resettle(conn)["fixed"] == [], "no parlay of ours moved"
    now = PL.game_parlay_record(conn)["nfl"]["two"]
    on = sum(any(l["player"] == who and l["market"] == market for l in t["legs"]) for t in x["twos"])
    assert on and now["safer"]["won"] == 3 - on, (who, on, now["safer"])
    assert {k: now[k] for k in ("wins", "net_units", "graded")} == {k: had[k] for k in ("wins", "net_units", "graded")}


def test_a_man_who_sat_out_comes_off_both_and_a_missed_one_loses_both():
    rows = lambda *legs: [{"parlay_id": 1, "side": s, "line": l, "odds": o, "status": st, "actual": a,       # noqa: E731
                           "safer_line": sl, "safer_odds": so} for s, l, o, st, a, sl, so in legs]
    won3 = [("OVER", 4.5, -250, "lost", 4, 3.5, -480), ("OVER", 89.5, -210, "won", 94, 79.5, -325),
            ("UNDER", 7.5, -230, "won", 5, 8.5, -330)]
    assert PL.safer_verdict(rows(*won3))[0] == "won"
    assert PL.safer_verdict(rows(("OVER", 4.5, -250, "lost", 3, 3.5, -480), *won3[1:]))[0] == "lost"
    out = PL.safer_verdict(rows(("OVER", 4.5, -250, "void", None, 3.5, -480), *won3[1:]))
    assert out[0] == "won" and abs(out[1] - GP._dec(-325) * GP._dec(-330)) < 1e-9, "two men left: graded on the two"
    assert PL.safer_verdict(rows(("OVER", 4.5, -250, "void", None, 3.5, -480), won3[1]))[0] == "void"
    # A push of ours is a number under it: our leg came off, the easier one is graded on what he did.
    pushed = PL.safer_verdict(rows(("OVER", 4.0, -250, "void", 4, 3.5, -480), won3[1]))
    assert pushed[0] == "won", pushed
    # Still open, or without a version: nothing is said.
    assert PL.safer_verdict(rows(("OVER", 4.5, -250, "open", None, 3.5, -480), won3[1])) == ("", None)
    assert PL.safer_verdict(rows(("OVER", 4.5, -250, "won", 9, None, None), won3[1])) == ("", None)


def test_a_ticket_journaled_before_it_had_one_takes_it_once():
    _b, x = _built()
    conn = _conn()
    bare = copy.deepcopy(x)
    for k in SL.KINDS:
        for t in bare[k]:
            t.pop("safer")
    PL.log_game_parlays(conn, {"games": [bare]}, "nfl", "2099-W10")
    assert conn.execute("SELECT COUNT(*) FROM parlays WHERE safer_book IS NOT NULL").fetchone()[0] == 0
    assert PL.log_game_parlays(conn, {"games": [x]}, "nfl", "2099-W10") == 0, "no ticket is new"
    assert conn.execute("SELECT COUNT(*) FROM parlays WHERE safer_book IS NOT NULL").fetchone()[0] == 6
    assert conn.execute("SELECT COUNT(*) FROM parlay_legs WHERE safer_line IS NOT NULL").fetchone()[0] == 15
    # …and a league whose tickets never had any says nothing of it.
    old = _conn()
    PL.log_game_parlays(old, {"games": [bare]}, "nfl", "2099-W10")
    _grade(old, {l["player"]: 0 for t in x["threes"] + x["twos"] for l in t["legs"]})
    rec = PL.game_parlay_record(old)["nfl"]
    assert rec["three"]["graded"] == 3 and "safer" not in rec["three"] and "safer" not in rec["two"], rec


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
