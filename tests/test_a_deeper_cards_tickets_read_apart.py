"""A ticket riding a deeper card's fifth or sixth pick reads apart on the record (engine/gameparlays.mark_deep,
engine/gamereport.deep_seat_keys; 15 December 2026).

Every game's card ranks six picks since 15 December, where a featured game's alone did (gamereport.card_deep_on;
the owner: "every NFL game should get the feature treatment ... every other sport should also get the featured
treatment"), so a game's tickets take more of the report's own picks and fill less. On the record to 15 December the
three- and two-leg tickets made of the report's own picks alone hit what we said for them (365 of 931 where we said
366), and those with a leg the report did not pick beat it (603 of 1,635 where we said 535). So a ticket of the
report's own picks that rides a pick only a fifth or sixth seat gave it says so (`fill` "deep", journaled), and
the record reads those tickets beside the ones the first four seats make. These hold:

  * a ticket of the report's picks riding a deep seat's pick is marked "deep", every other ticket is as it was, and
    no ticket's legs, caveats or count change;
  * a filled ticket keeps its own kind (one other prop, the board's picks, the game's best props);
  * the deep seats are the card's past CARD_MAX, and only a pick the report shows on its card alone (one it also
    shows as a read is the report's whatever its seat);
  * the record journals the kind, and the Record says it in words.

Run directly: `python3 tests/test_a_deeper_cards_tickets_read_apart.py`
"""
from __future__ import annotations

import os
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", "/tmp")

from engine import gameparlays as GP, gamereport as GR, parlayledger as PL       # noqa: E402

# THE FIXTURE'S GAMES PREDATE THE CARRIES BENCH (engine/stakeplan.MARKET_BENCH), as its sibling test says.
from engine import stakeplan as _SPL                                                  # noqa: E402
_SPL.MARKET_BENCH = tuple(b for b in _SPL.MARKET_BENCH if (b["sport"], b["market"]) != ("nfl", "rush_att"))

EG = __import__("test_each_game_gets_its_parlays")                  # the shared fixture (a sibling test file)
GAME = EG.GAME


def _pick(player, market, side, line, team="NYG"):
    opp = "WAS" if team == "NYG" else "NYG"
    return {"player": player, "market": market, "side": side, "line": line, "team": team, "opponent": opp}


PICKS = [_pick("Malik Nabers", "receptions", "OVER", 4.5),
         _pick("Jayden Daniels", "rush_yds", "OVER", 24.5, team="WAS"),
         _pick("Cam Skattebo", "rush_att", "OVER", 11.5),
         _pick("Isaiah Likely", "receptions", "OVER", 3.5),
         _pick("Chig Okonkwo", "receptions", "OVER", 2.5, team="WAS")]


def _built():
    b = EG.board()
    b["game_parlays"] = GP.build(b, "nfl")
    return b


def _tickets(x):
    return [t for k in ("threes", "twos") for t in x.get(k) or []]


def _shape(x):
    return [(tuple(GP._pick_key(l) for l in t["legs"]), tuple(t.get("caveats") or []), bool(t.get("filled")))
            for t in _tickets(x)]


def test_a_ticket_on_a_deep_seats_pick_says_so_and_nothing_else_moves():
    plain = GP.from_report(_built(), "nfl", GAME, PICKS)
    assert _tickets(plain) and not any(t.get("fill") == GP.DEEP_FILL for t in _tickets(plain))
    rides = {}
    for t in _tickets(plain):
        for l in t["legs"]:
            rides[GP._pick_key(l)] = rides.get(GP._pick_key(l), 0) + 1
    # The pick riding the fewest tickets (one at least), as a fifth seat's would.
    deep = min(rides, key=lambda k: (rides[k], k))
    x = GP.from_report(_built(), "nfl", GAME, PICKS, deep={deep})
    assert _shape(x) == _shape(plain), "the mark moves no leg, caveat or ticket"
    marked = [t for t in _tickets(x) if t.get("fill") == GP.DEEP_FILL]
    assert marked, rides
    for t in _tickets(x):
        on_deep = any(GP._pick_key(l) == deep for l in t["legs"])
        before = next(p for p in _tickets(plain) if _shape({"threes": [p]}) == _shape({"threes": [t]}))
        if before.get("fill"):
            assert t.get("fill") == before["fill"], "a filled ticket keeps its own kind"
        else:
            assert (t.get("fill") == GP.DEEP_FILL) == on_deep, (t.get("fill"), [l["player"] for l in t["legs"]])
    # No deep seat, no mark: as every ticket was.
    none = GP.from_report(_built(), "nfl", GAME, PICKS, deep=set())
    assert [t.get("fill") for t in _tickets(none)] == [t.get("fill") for t in _tickets(plain)]


def test_a_filled_ticket_keeps_its_kind():
    leg = lambda p: {"player": p, "market": "receptions", "side": "OVER", "line": 3.5}     # noqa: E731
    own = {"legs": [leg("A"), leg("B"), leg("C")]}
    filled = {"legs": [leg("A"), leg("B"), leg("D")], "fill": "one", "filled": True}
    deeper = {"legs": [leg("A"), leg("D"), leg("E")]}
    assert GP.mark_deep([own, filled, deeper], {GP._pick_key(leg("D"))}) == 1
    assert "fill" not in own and filled["fill"] == "one" and deeper["fill"] == GP.DEEP_FILL
    assert "filled" not in deeper and "caveats" not in deeper, "the mark says nothing on the ticket's card"
    assert GP.mark_deep([own], set()) == 0 and GP.mark_deep(None, {"x"}) == 0 and GP.mark_deep([None, 3], {"x"}) == 0


def test_the_deep_seats_are_the_cards_past_four_on_the_card_alone():
    rows = [{"player": f"P{i}", "market": "receptions", "side": "OVER", "line": 3.5, "team": "NYG"} for i in range(6)]
    picks = [dict(r, sources=["card"]) for r in rows]
    picks[5]["sources"] = ["card", "read"]                     # also a matchup read's pick: the report's anyway
    got = GR.deep_seat_keys(rows, picks)
    assert got == {GP._pick_key(rows[4])}, got
    assert GR.CARD_MAX == 4
    assert GR.deep_seat_keys(rows[:4], picks) == set(), "a four-pick card has no deep seat"
    assert GR.deep_seat_keys(None, None) == set() and GR.deep_seat_keys([3, None], [{}]) == set()
    # The report hands them to its tickets.
    src = (ROOT / "engine" / "gamereport.py").read_text(encoding="utf-8")
    body = src[src.index("def _parlays_from_picks"):src.index("def section_hint")]
    assert "deep=deep_seat_keys(rows, picks)" in body and "reportbets.pool(rows, c.reads)" in body


def test_the_record_journals_the_kind_and_says_it():
    assert GP.DEEP_FILL == "deep" and GP.DEEP_FILL in GP.FILL_KINDS
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    PL.ensure_schema(c)
    leg = lambda p: {"player": p, "team": "KC", "market": "receptions", "side": "OVER", "line": 3.5,   # noqa: E731
                     "odds": -150, "book": "DraftKings", "p": 0.7}
    t = lambda fill, *ps: dict({"legs": [leg(p) for p in ps], "joint": 0.3, "take_dec": 3.5,             # noqa: E731
                                "naive_dec": 3.4, "independent": 0.34}, **({"fill": fill} if fill else {}))
    gp = {"games": [{"away": "DEN", "home": "KC", "game": "DEN@KC",
                     "threes": [t(None, "A", "B", "C"), t("deep", "A", "B", "D"), t("one", "A", "C", "E")]}]}
    assert PL.log_game_parlays(c, gp, "nfl", "2026-W15") == 3
    assert [r["fill"] for r in c.execute("SELECT fill FROM parlays ORDER BY id")] == [None, "deep", "one"]
    js = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
    words = js[js.index("const GP_FILL_WORDS"):js.index("function gpKindWord")]
    for kind in ("three", "two"):
        part = re.search(kind + r": \{(.*?)\}", words, re.S).group(1)
        assert 'deep: "with a fifth or sixth pick"' in part, part


if __name__ == "__main__":
    n = 0
    for name, fn in sorted((k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)):
        fn()
        n += 1
    print(f"{n} tests passed.")
