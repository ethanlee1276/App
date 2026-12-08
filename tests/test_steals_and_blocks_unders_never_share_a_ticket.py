"""A steals under and a blocks under never share a ticket (8 December 2026).

Ethan: "for the nba parlays and game report bets, we can't parlay under steals and under blocks together".

What is held here (engine/parlays.NO_UNDER_PAIR, books_refuse):
  * the clash taxonomy kills the pair, whoever's legs, within one game and across games, in every basketball
    league, before anything else is asked of it; an over beside either, or two of one stat, is not this rule;
  * so a game's tickets (the report's bets and the Best Parlays page), the two-leg parlays (across games too), the
    slip check and the builder all refuse it;
  * the Sim Games builder never suggests the pair (engine/simgame.leg_pairs), a page kept from before hides it, its
    riders never offer one, and a slip that has both says the books will not take it.

Run directly: `python3 tests/test_steals_and_blocks_unders_never_share_a_ticket.py`
"""
from __future__ import annotations

import base64
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gameparlays as G  # noqa: E402
from engine import parlays as P  # noqa: E402
from engine import simgame as S  # noqa: E402
from engine import twoleg as T  # noqa: E402


def _leg(player, team, market, side, line=0.5, home="LAL", away="BOS", day="2026-12-08", p=0.7):
    return {"player": player, "team": team, "opponent": away if team == home else home, "market": market,
            "side": side, "line": line, "home": home, "away": away, "game_date": day, "p": p, "odds": -200,
            "position": "F"}


STL_U = _leg("Anthony Davis", "LAL", "stl", "under", 1.5)
BLK_U = _leg("Jayson Tatum", "BOS", "blk", "under", 0.5)


def test_the_taxonomy_kills_the_pair_wherever_it_is():
    for lg in ("nba", "wnba", "cbb"):
        rel = P.relate(lg, STL_U, BLK_U)
        assert rel.verdict == "kill" and "books will not take" in rel.mechanism, (lg, rel)
        assert P.relate(lg, BLK_U, STL_U).verdict == "kill"
    # teammates, and two games apart
    mate = dict(BLK_U, player="LeBron James", team="LAL", opponent="BOS")
    assert P.relate("nba", STL_U, mate).verdict == "kill"
    other = _leg("Jalen Brunson", "NYK", "blk", "under", 0.5, home="NYK", away="MIA")
    assert P.relate("nba", STL_U, other).verdict == "kill", "across games too"
    assert P.books_refuse(STL_U, BLK_U) and P.books_refuse({"market": "blk", "side": "Under"},
                                                            {"market": "stl", "side": "U"})


def test_an_over_or_two_of_one_stat_is_not_this_rule():
    assert not P.books_refuse(STL_U, dict(BLK_U, side="over"))
    assert not P.books_refuse(dict(STL_U, side="over"), BLK_U)
    assert not P.books_refuse(STL_U, dict(BLK_U, market="stl", player="Jaylen Brown"))
    assert not P.books_refuse(STL_U, dict(BLK_U, market="reb"))
    # hockey's blocked shots are another market and another sport's
    assert not P.books_refuse({"market": "blocks", "side": "under"}, {"market": "stl", "side": "under"})
    assert P.relate("nba", STL_U, dict(BLK_U, side="over")).mechanism != P.relate("nba", STL_U, BLK_U).mechanism


def test_a_games_tickets_and_the_two_leg_parlays_refuse_it():
    fits, _rho, why, _cav = G.pair_link("nba", STL_U, BLK_U, None)
    assert fits is False and "books will not take" in why
    third = _leg("Austin Reaves", "LAL", "ast", "over", 4.5)
    assert G.ticket("nba", [STL_U, BLK_U, third], None) is None
    assert T.pair("nba", STL_U, BLK_U) is None
    other = _leg("Jalen Brunson", "NYK", "blk", "under", 0.5, home="NYK", away="MIA")
    assert T.pair("nba", STL_U, other) is None, "the two-leg parlays across games too"


def _bits(games):
    v = 0
    for g in games:
        v |= 1 << g
    return base64.b64encode(v.to_bytes(4, "little")).decode()


def test_the_sim_builder_never_suggests_it():
    n = 20
    # both under in the same 16 games (each over in 4): the strongest pair on the game, and refused
    rows = [["Anthony Davis", "LAL", "stl", 1.5, _bits(range(4)), None],
            ["Jayson Tatum", "BOS", "blk", 0.5, _bits(range(4)), None],
            ["Austin Reaves", "LAL", "ast", 4.5, _bits(range(4)), None]]
    got = S.leg_pairs(rows, n)
    for i, si, j, sj, *_ in got:
        assert not ({rows[i][2], rows[j][2]} == {"stl", "blk"} and si == sj == 1), got
    assert any({rows[i][2], rows[j][2]} == {"stl", "ast"} for i, _si, j, _sj, *_ in got), "others still pair"


def test_the_page_hides_it_and_the_slip_says_so():
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    js = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    i, j = js.index("  const NO_UNDER_PAIR = "), js.index("  function ridersOf(")
    k = js.index("  const ONE_BOOK_REFUSES = ")
    code = ("const esc = (s) => String(s);\n" + js[i:j] + js[k:js.index("  function ridersHTML(", k)]
            + "\nconst doc = { legs: [['A', 'LAL', 'stl', 1.5], ['B', 'BOS', 'blk', 0.5], ['C', 'LAL', 'ast', 4.5]] };"
            "\nconsole.log(JSON.stringify([booksRefuse('stl', 'under', 'blk', 'under'),"
            " booksRefuse('stl', 'under', 'blk', 'over'), booksRefuse('stl', 'under', 'stl', 'under'),"
            " refusedHTML(doc, [[0, 'under'], [1, 'under']]), refusedHTML(doc, [[0, 'under'], [2, 'over']])]));")
    out = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    a, b, c, said, dk = json.loads(out.stdout)
    assert a is True and b is False and c is False
    assert "The books will not take a steals under and a blocks under" in said
    # a steals under beside an assists over: DraftKings only, so the slip says so and keeps the pair (8 December)
    assert "DraftKings won't take an over on assists beside an under on steals on one ticket" in dk, dk
    assert "&& !booksRefuse(legs[x[0]][2], sideWord(x[1]), legs[x[2]][2], sideWord(x[3])));" in js
    assert "if (booksRefuse(a[2], aside, leg[2], side)) return;" in js


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(fns) - fails} tests passed.")
    sys.exit(1 if fails else 0)
