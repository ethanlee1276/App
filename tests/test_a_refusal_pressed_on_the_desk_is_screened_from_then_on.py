"""A refusal pressed on the owner's desk is kept, and a two-leg ticket's pair is screened at that book from then on.

9 December 2026. The pairs a book refuses were remembered from chat and typed into engine/parlays.REFUSED_PAIRS by hand;
the audit plan's row said "a desk button to log 'this book refused this ticket' (so refusals are collected, not
remembered) is not built". What is held here (engine/bookrefusals, engine/ownerdesk.record_refusal, server.py
/api/owner/refused, js/owner.js odRefused):
  * a press keeps the ticket's legs and the book beside the journal; the same press twice is one row; an undo removes it;
  * a two-leg ticket names its pair: every ticket's mark refuses it at that book (gameparlays.main_books), inside one
    game where the two legs shared one, and no other book; nothing is killed for it;
  * a longer ticket is kept and names no pair; a file that can't be read refuses nothing;
  * the desk draws the two buttons on each open ticket, the server routes the press behind the desk's door.

Run directly: `python3 tests/test_a_refusal_pressed_on_the_desk_is_screened_from_then_on.py`
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import bookrefusals as BR  # noqa: E402
from engine import gameparlays as G  # noqa: E402
from engine import ownerdesk as OD  # noqa: E402
from engine import parlays as P  # noqa: E402


def _leg(player, team, market, side, line, home="SAS", away="BOS"):
    return {"player": player, "team": team, "opponent": away if team == home else home, "market": market,
            "side": side, "line": line, "home": home, "away": away, "game_date": "2026-12-09", "p": 0.6,
            "odds": -150, "book": "DraftKings"}


def _journal(tickets):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE parlays (id INTEGER PRIMARY KEY, date TEXT, grade TEXT)")
    conn.execute("CREATE TABLE parlay_legs (parlay_id INTEGER, leg_no INTEGER, player TEXT, team TEXT, market TEXT, "
                 "side TEXT, line REAL)")
    for tid, game, legs in tickets:
        conn.execute("INSERT INTO parlays VALUES (?,?,?)", (tid, "2026-12-09", game))
        for i, (player, team, market, side, line) in enumerate(legs):
            conn.execute("INSERT INTO parlay_legs VALUES (?,?,?,?,?,?,?)", (tid, i, player, team, market, side, line))
    return conn


class _Where:
    def __enter__(self):
        self.d = tempfile.mkdtemp()
        self.path = os.path.join(self.d, BR.FILE_NAME)
        self.was = os.environ.get(BR.PATH_ENV)
        os.environ[BR.PATH_ENV] = self.path
        BR._CACHE.update(key=None, rows=(), checked=0.0, where=None)
        return self.path

    def __exit__(self, *a):
        if self.was is None:
            os.environ.pop(BR.PATH_ENV, None)
        else:
            os.environ[BR.PATH_ENV] = self.was
        BR._CACHE.update(key=None, rows=(), checked=0.0, where=None)


def test_a_two_leg_press_names_its_pair_and_every_ticket_reads_it():
    reb = _leg("Derrick White", "BOS", "reb", "over", 4.5)
    blk = _leg("Stephon Castle", "SAS", "blk", "under", 0.5)
    conn = _journal([(7, "BOS@SAS", [("Derrick White", "BOS", "reb", "OVER", 4.5),
                                    ("Stephon Castle", "SAS", "blk", "UNDER", 0.5)])])
    with _Where() as where:
        assert P.refused_books([reb, blk]) == {}, "nothing before the press"
        code, out = OD.record_refusal(conn, {"id": 7, "book": "fanduel"})
        assert code == 200 and out["one_game"] is True and out["legs"] == 2, out
        assert out["pair"] == "an over on rebounds beside an under on blocks", out
        BR._CACHE["checked"] = 0.0
        assert P.refused_books([reb, blk]) == {"fanduel": out["pair"]}
        assert P.refused_books([blk, dict(reb, player="Someone Else")]) == {"fanduel": out["pair"]}, "whoever's legs"
        other_game = _leg("Jalen Brunson", "NYK", "blk", "under", 0.5, home="NYK", away="MIA")
        assert P.refused_books([reb, other_game]) == {}, "inside one game, where the two legs shared one"
        assert not P.books_refuse(reb, blk), "one book's refusal kills no ticket"
        idx = {}
        m = G.main_books([reb, blk], idx, None, "nba")
        assert m["fanduel"]["ok"] is False and m["fanduel"]["refused"], m
        # the same press twice is one row; an undo removes it
        OD.record_refusal(conn, {"id": 7, "book": "fanduel"})
        assert len(BR.load(where)) == 1
        code, out = OD.record_refusal(conn, {"id": 7, "book": "fanduel", "undo": True})
        assert code == 200 and out == {"removed": 1}
        BR._CACHE["checked"] = 0.0
        assert P.refused_books([reb, blk]) == {}


def test_a_longer_ticket_is_kept_and_names_no_pair():
    conn = _journal([(9, "BOS@SAS", [("A", "BOS", "reb", "OVER", 4.5), ("B", "SAS", "blk", "UNDER", 0.5),
                                    ("C", "SAS", "ast", "OVER", 3.5)])])
    with _Where() as where:
        code, out = OD.record_refusal(conn, {"id": 9, "book": "draftkings"})
        assert code == 200 and out["pair"] is None and out["legs"] == 3, out
        assert len(BR.load(where)) == 1 and BR.rows(where) == ()


def test_the_desk_refuses_what_it_should():
    conn = _journal([(1, "BOS@SAS", [("A", "BOS", "reb", "OVER", 4.5), ("B", "SAS", "blk", "UNDER", 0.5)])])
    with _Where():
        assert OD.record_refusal(conn, {"id": 1, "book": "betmgm"})[0] == 400
        assert OD.record_refusal(conn, {"id": "x", "book": "fanduel"})[0] == 400
        assert OD.record_refusal(conn, {"id": 2, "book": "fanduel"})[0] == 404
        assert OD.record_refusal(conn, "nope")[0] == 400
    # an SGPX ticket's legs from two games: one_game False, so the pair is refused across games too
    conn = _journal([(3, "slot", [("A", "BOS", "reb", "OVER", 4.5), ("B", "NYK", "blk", "UNDER", 0.5)])])
    with _Where():
        assert OD.record_refusal(conn, {"id": 3, "book": "draftkings"})[1]["one_game"] is False


def test_a_file_it_cannot_read_refuses_nothing():
    with _Where() as where:
        Path(where).write_text("{not json", encoding="utf-8")
        assert BR.load(where) == [] and BR.rows(where) == ()
        assert P.refused_books([_leg("A", "BOS", "reb", "over", 4.5), _leg("B", "SAS", "blk", "under", 0.5)]) == {}


def test_the_desk_draws_it_and_the_server_routes_it():
    owner = (ROOT / "web" / "js" / "owner.js").read_text(encoding="utf-8")
    assert 'data-od-refused="${id}"' in owner and "refused it</button>" in owner
    assert 'const refused = t && t.closest("[data-od-refused]");' in owner and "async function odRefused(b)" in owner
    srv = (ROOT / "server.py").read_text(encoding="utf-8")
    assert '"/api/owner/refused"' in srv and "def _owner_refused_post(self):" in srv
    body = srv[srv.index("def _owner_refused_post(self):"):]
    body = body[:body.index("\n    def ")]
    assert "self._site_door(conn)" in body and "OD.record_refusal(lconn, got)" in body


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
            import traceback
            traceback.print_exc()
    print(f"\n{len(fns) - fails} tests passed." if not fails else f"\n{fails} of {len(fns)} failed.")
    sys.exit(1 if fails else 0)
