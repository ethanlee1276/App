"""Your ticket in the game's chat: a saved parlay's legs in this game, with
the box's number so far, pinned under the room's scoreboard
(engine/sliplive.room_tickets, POST /api/chat/ticket, js/chat.js).

The score's facts and nothing of the membership's: no chance, no hedge, no
cash-out. Only the legs in THIS game; a leg in another game is counted, not
drawn. The tickets are the reader's own, from My Bets on their device.

    python3 tests/test_your_ticket_in_the_game_chat.py
"""
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import sliplive as SL                                  # noqa: E402


def _fast(d):
    base = Path(d)
    (base / "pbp").mkdir(parents=True)
    (base / "live_nfl.json").write_text(json.dumps({"games": [
        {"event_id": "55", "home": "CIN", "away": "PIT",
         "live": {"state": "live", "home_score": 17, "away_score": 14, "period": 3, "clock": "4:12"}},
        {"event_id": "66", "home": "KC", "away": "BUF", "live": {"state": "scheduled"}}]}))
    (base / "pbp" / "nfl_55.json").write_text(json.dumps({"league": "nfl", "event_id": "55", "home": "CIN", "away": "PIT",
        "players": [{"player": "Ja'Marr Chase", "team": "CIN", "stats": {"receptions": 6, "rec_yds": 58}},
                    {"player": "Joe Burrow", "team": "CIN", "stats": {"pass_yds": 301, "pass_td": 2}}]}))
    return base


TICKET = {"id": "t1", "desc": "3-leg parlay: Chase o71.5 rec yds + Burrow o274.5 pass yds + Allen o1.5 pass TD",
          "legs": [{"sport": "NFL", "player": "Ja'Marr Chase", "team": "CIN", "game": "PIT @ CIN",
                    "market": "rec_yds", "side": "OVER", "line": 71.5, "odds": -115},
                   {"sport": "nfl", "player": "Joe Burrow", "team": "CIN", "game": "PIT @ CIN",
                    "market": "pass_yds", "side": "OVER", "line": 274.5, "odds": -110},
                   {"sport": "nfl", "player": "Josh Allen", "team": "BUF", "game": "BUF @ KC",
                    "market": "pass_td", "side": "OVER", "line": 1.5, "odds": -140}]}


def test_only_this_games_legs_with_the_box_number_and_never_the_chance():
    with tempfile.TemporaryDirectory() as d:
        base = _fast(d)
        got = SL.room_tickets([TICKET], "nfl", "CIN", "PIT", fast_dir=base, now=time.time())
        assert len(got) == 1 and got[0]["of"] == 3 and got[0]["id"] == "t1"
        legs = got[0]["legs"]
        assert [l["player"] for l in legs] == ["Ja'Marr Chase", "Joe Burrow"], "Allen's game is another room"
        assert legs[0]["current"] == 58 and legs[0]["result"] is None and legs[0]["state"] == "live"
        assert legs[1]["current"] == 301 and legs[1]["result"] == "won", "an over past its number has won"
        assert all(set(l) == {"player", "market", "side", "line", "current", "result", "state", "note"} for l in legs), \
            "no chance, no hedge, no price"
        assert SL.room_tickets([TICKET], "nfl", "KC", "BUF", fast_dir=base, now=time.time())[0]["legs"][0]["current"] is None
        assert SL.room_tickets([TICKET], "nba", "CIN", "PIT", fast_dir=base) == []
        assert SL.room_tickets(["junk", {"legs": "x"}], "nfl", "CIN", "PIT", fast_dir=base) == []


def _final_night(d, *played):
    """Oklahoma City's final with these men in its box score, and enough others for it to be a whole one."""
    base = Path(d)
    (base / "pbp").mkdir(parents=True, exist_ok=True)
    (base / "live_nba.json").write_text(json.dumps({"games": [{"event_id": "9", "home": "OKC", "away": "LAL", "live": {
        "state": "final", "home_score": 110, "away_score": 100}}]}))
    rows = [{"player": n, "team": "OKC", "side": "home", "stats": {"pts": 9}} for n in played]
    rows += [{"player": f"{a} Man", "team": t, "side": sd, "stats": {"pts": 5}} for sd, t in
             (("home", "OKC"), ("away", "LAL")) for a in ("Abe", "Bo", "Cy", "Dan", "Ed")]
    (base / "pbp" / "nba_9.json").write_text(json.dumps({"live": {"state": "final"}, "players": rows}))
    return base


def _his(d, slip, *played):
    leg = {"sport": "nba", "player": slip, "team": "OKC", "game": "LAL @ OKC", "market": "pts", "side": "over",
           "line": 5.5}
    got = SL.room_tickets([{"id": "1", "desc": "x", "legs": [leg]}], "nba", "OKC", "LAL", _final_night(d, *played),
                          time.time())[0]["legs"][0]
    return got["current"], got["result"], bool(got["note"])


def test_a_leg_is_never_read_off_another_mans_line():
    """29 December 2026: Jalen Williams sat out and his leg "won" on Jaylin Williams' nine points. A short name on the
    slip is still his, and nobody is told a man did not play: a slip's own words may be a name the box does not use."""
    with tempfile.TemporaryDirectory() as d:
        assert _his(d, "Jalen Williams", "Jaylin Williams") == (None, None, True)
        assert _his(d, "Jalen Williams", "Jaylin Williams", "Jalen Williams") == (9, "won", False)
        for slip, box in (("J. Williams", "Jaylin Williams"), ("Nic Claxton", "Nicolas Claxton"),
                          ("Nicholas Claxton", "Nick Claxton"), ("Mike Conley", "Michael Conley"),
                          ("Joseph Ingles", "Joe Ingles"), ("Jalen Williams", "J. Williams")):
            assert _his(d, slip, box) == (9, "won", False), (slip, box)
        assert _his(d, "J. Williams", "Jaylin Williams", "Jalen Williams") == (None, None, True), "two of them fit"


def test_the_page_says_what_it_knows_of_each_leg():
    """A game not begun read "0, 6 to go": no number is null, and Number(null) is 0."""
    node = shutil.which("node")
    if not node:
        return
    chat, page = ((ROOT / "web" / "js" / n).read_text() for n in ("chat.js", "detail.js"))
    fns = (chat[chat.index("function chatTixLegHTML("):chat.index("async function chatDrawTix(")]
           + page[page.index("function pbpLegLine("):page.index("function pbpActionHTML(")])
    leg = {"player": "Jalen Williams", "market": "points", "side": "OVER", "line": 5.5, "current": None,
           "result": None, "state": "scheduled", "note": ""}
    legs = [leg, dict(leg, state="live", note="not in the box score yet"),
            dict(leg, state="final", note="not in the box score"), dict(leg, state="live", current=0),
            dict(leg, state="live", current=4), dict(leg, state="final", current=9, result="won"),
            dict(leg, market="anytime TD", line=None, state="live", current=0)]
    js = ("const chEsc = (x) => String(x == null ? '' : x), escapeHtml = chEsc;\n" + fns
          + "\nconst plain = (h) => h.replace(/<[^>]*>/g, ' ').replace(/\\s+/g, ' ').trim();"
          + f"\nconsole.log(JSON.stringify({json.dumps(legs)}.map((l) => [chatTixLegHTML(l), pbpLegLine(l)].map(plain))));")
    out = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    said = ["o5.5 points not started", "o5.5 points no stats yet", "o5.5 points no stat line", "o5.5 points 0, 6 to go",
            "o5.5 points 4, 2 to go", "o5.5 points 9 ✓", "anytime TD 0"]
    assert json.loads(out.stdout) == [[f"Jalen Williams {w}"] * 2 for w in said], out.stdout


def test_the_endpoint_needs_a_real_room_and_no_account():
    import server
    with tempfile.TemporaryDirectory() as d:
        keep = server.WEB
        server.WEB = Path(d)
        (Path(d) / "data" / "pbp").mkdir(parents=True)
        (Path(d) / "data" / "pbp" / "nfl_55.json").write_text(json.dumps({"home": "CIN", "away": "PIT"}))
        out = {}
        h = object.__new__(server.Handler)
        h._send = lambda code, body, kind=".json", headers=None: out.update(code=code, body=json.loads(body))
        h._rate_limited = lambda limit, bucket="read": False
        try:
            for bad in ("", "nfl_55/../x", "soccer_1", "nfl_99"):
                h._chat_ticket({"room": bad, "tickets": [TICKET]})
                assert out["code"] == 404, bad
            h._chat_ticket({"room": "nfl_55", "tickets": "nope"})
            assert out["code"] == 200 and out["body"] == {"tickets": []}
        finally:
            server.WEB = keep
    src = (ROOT / "server.py").read_text()
    post = src[src.index("    def _chat_post(self, path: str, body: dict):"):]
    assert post.index('return self._chat_ticket(body)') < post.index("who = self._account(conn)"), \
        "the tickets are the reader's own, from their device: no account needed to read the box"


def test_the_chat_draws_it_and_shares_it():
    chat = (ROOT / "web" / "js" / "chat.js").read_text()
    assert '<div class="gch-tix" hidden></div>' in chat
    head = chat[chat.index("function chatDrawHead("):chat.index("function chatTixMine(")]
    assert "chatDrawTix();" in head
    fn = chat[chat.index("async function chatDrawTix("):]
    fn = fn[:fn.index("\n}\n")]
    assert '"/api/chat/ticket"' in fn and "Date.now() - CH.tixAt < 30000" in fn
    leg = chat[chat.index("function chatTixLegHTML("):chat.index("async function chatDrawTix(")]
    assert "chEsc(l.player)" in leg and "chEsc(word" in leg
    assert 'if (act === "tikshare") {' in chat
    mine = chat[chat.index("function chatTixMine("):chat.index("function chatTixLegHTML(")]
    assert 'b.result === "pending" && b.src === "slip"' in mine


if __name__ == "__main__":
    fails = ran = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except AssertionError as exc:
                fails += 1
                print(f"  FAIL {name}: {exc}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
