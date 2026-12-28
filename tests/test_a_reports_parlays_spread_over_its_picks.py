"""A report's parlays spread over every pick it shows (RPCOVER1, 7 December 2026).

Ethan, of a hockey game's report: "we offer 6 picks or whatever in the game report ... but then we only use like 3
of them in the game report parlays so that doesn't make much sense either". A report's picks made its tickets only
from LEG_FLOOR (60%) up, and its tickets were taken likeliest first: a card whose last picks were priced at 50-60%
posted its three two-leg tickets on its first three picks (A+B, A+C, B+C), while the rest of what it showed rode none.
Now:

  * a report's picks from REPORT_LEG_FLOOR (the fill's 50%) are its legs (engine/gameparlays.from_report), each
    ticket still to its own bar (TWO_FLOOR, THREE_FLOOR);
  * the tickets spread over them (`_choose` ``cover``): while one of the report's picks rides no ticket, the
    likeliest fitting ticket that puts it on comes first, ahead of a likelier one that rides the same picks again;
  * the board's own build (no report yet) and every posted ticket are as they were; QB_REPORT_COVER=off restores the
    old choice.

    python3 tests/test_a_reports_parlays_spread_over_its_picks.py
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

# THREE OF EACH, AS THIS FILE'S RULES WERE WRITTEN: since the owner's yes of 28 December 2026 engine/parlayplan says how
# many a game posts and which stay off (tests/test_fewer_parlays_where_the_record_says_so.py holds that).
import os as _plan_os                                                                       # noqa: E402
for _rule in ("QB_ONE_PAIR", "QB_FEWER_PARLAYS", "QB_NO_DAY_TD", "QB_NO_BOWL_TD", "QB_NO_ARGUED_LEGS",
              "QB_LIKELIEST_LEGS"):
    _plan_os.environ[_rule] = "off"
from engine import gameparlays as GP                                  # noqa: E402

GAME = {"home": "COL", "away": "NYI", "date": "2099-12-07", "kickoff": "21:00", "spread": -1.5, "total": 6.0}


def _leg(player, market, p, team="COL", side="UNDER", line=0.5):
    return {"player": player, "team": team, "opponent": "NYI" if team == "COL" else "COL", "home": "COL",
            "away": "NYI", "position": "C", "market": market, "market_label": market, "side": side, "line": line,
            "odds": -200, "book": "FanDuel", "p": p, "game_date": "2099-12-07"}


def _picks():
    # three picks at 60% and better, three in the fifties: six on the card
    return [_leg("A Horvat", "goals", 0.75, team="NYI"), _leg("B Landeskog", "assists", 0.72),
            _leg("C Lehkonen", "goals", 0.70), _leg("D Nelson", "sog", 0.58, team="NYI", side="OVER", line=1.5),
            _leg("E Toews", "points", 0.57), _leg("F Pageau", "blocks", 0.56, team="NYI", side="OVER", line=0.5)]


def _ridden(tickets):
    return {l["player"] for t in tickets for l in t["legs"]}


def test_the_two_leg_tickets_spread_over_the_picks_instead_of_pairing_the_top_three_again():
    legs = _picks()
    ids = {GP._leg_id(l) for l in legs}
    spread = GP.tickets_of("nhl", GAME, legs, picks=ids, size=2)["twos"]
    assert len(spread) == GP.TWO_MIN, spread
    assert all(float(t["joint"]) >= GP.TWO_FLOOR for t in spread), [t["joint"] for t in spread]
    # the old choice: the first three picks, each on two tickets
    was = GP.REPORT_COVER
    try:
        GP.REPORT_COVER = False
        top = GP.tickets_of("nhl", GAME, legs, picks=ids, size=2)["twos"]
    finally:
        GP.REPORT_COVER = was
    assert len(_ridden(spread)) > len(_ridden(top)), (_ridden(spread), _ridden(top))
    assert {"A Horvat", "B Landeskog", "C Lehkonen", "D Nelson"} <= _ridden(spread), _ridden(spread)


def _unders():
    # six unders a quiet game backs together (an over beside a teammate's under is no ticket: `pair_link`)
    return [_leg("A Horvat", "goals", 0.75, team="NYI"), _leg("B Landeskog", "assists", 0.72),
            _leg("C Lehkonen", "goals", 0.70), _leg("D Nelson", "sog", 0.66, team="NYI", line=2.5),
            _leg("E Toews", "points", 0.64), _leg("F Pageau", "blocks", 0.63, team="NYI", line=1.5)]


def test_the_three_leg_tickets_put_every_pick_on_a_ticket_when_they_can():
    legs = _unders()
    ids = {GP._leg_id(l) for l in legs}
    threes = GP.tickets_of("nhl", GAME, legs, picks=ids, size=3)["threes"]
    assert len(threes) == GP.THREE_MIN and all(float(t["joint"]) >= GP.THREE_FLOOR for t in threes), threes
    assert _ridden(threes) == {l["player"] for l in legs}, _ridden(threes)
    # and no leg rides more tickets than a leg may (MAX_USES)
    uses = {}
    for t in threes:
        for l in t["legs"]:
            uses[l["player"]] = uses.get(l["player"], 0) + 1
    assert max(uses.values()) <= GP.MAX_USES, uses


def test_the_board_build_and_posted_tickets_are_as_they_were():
    legs = _picks()
    # no report picks handed in (the board's own build before its reports): the likeliest first, as before
    plain = GP.tickets_of("nhl", GAME, legs, size=2)["twos"]
    was = GP.REPORT_COVER
    try:
        GP.REPORT_COVER = False
        off = GP.tickets_of("nhl", GAME, legs, picks={GP._leg_id(l) for l in legs}, size=2)["twos"]
    finally:
        GP.REPORT_COVER = was
    assert [GP.ident(t) for t in plain] == [GP.ident(t) for t in off]
    # a ticket posted last build is kept first, whatever it covers
    ids = {GP._leg_id(l) for l in legs}
    posted = {"twos": [list(GP.ident(t)) for t in off[:1]]}
    kept = GP.tickets_of("nhl", GAME, legs, picks=ids, size=2, posted=posted)["twos"]
    assert GP.ident(kept[0]) == GP.ident(off[0]), (kept[0], off[0])


def test_a_reports_picks_in_the_fifties_are_its_legs():
    assert GP.REPORT_LEG_FLOOR == GP.FILL_LEG_FLOOR == 0.50 and GP.LEG_FLOOR == 0.60
    src = (ROOT / "engine" / "gameparlays.py").read_text(encoding="utf-8")
    i = src.index("def from_report(")
    body = src[i:src.index("\ndef ", i + 10)]
    assert 'and float(l.get("p") or 0) >= REPORT_LEG_FLOOR]' in body
    assert "cover = (set(picks) & in_pool) if picks is not None and REPORT_COVER else None" in src
    assert 'REPORT_LEG_FLOOR = FILL_LEG_FLOOR if REPORT_COVER else LEG_FLOOR' in src


if __name__ == "__main__":
    import inspect
    fails = ran = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                import traceback
                traceback.print_exc(limit=6)
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
