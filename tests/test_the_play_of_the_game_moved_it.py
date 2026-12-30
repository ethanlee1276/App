"""The play of the game is one that moved it, and a rout has none.

29 December 2026: nine of the night's first thirteen college finals said "Play of the game: Jumpball 1.2", on the
game's page (js/detail.js recapFacts), in its Share and in the final score sent to phones (engine/finals.message).
The opening tip has no play before it to measure a swing from, so it carries a reading of its kind, and in a rout that
beat every play that was measured (engine/playmoments.play_of_the_game).

    python3 tests/test_the_play_of_the_game_moved_it.py
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import finals as F                                # noqa: E402
from engine import playmoments as M                           # noqa: E402

DET = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")


def _row(event, rating, wpa=None, player="", a=0, h=0, **kw):
    r = {"id": event + str(rating), "kind": "hoops", "event": event, "player": player, "period": 2, "clock": "4:16", "away_score": a, "home_score": h,
         "rating": rating, **kw}
    return r if wpa is None else dict(r, wpa=wpa)


#: Bethune-Cookman 59, Cincinnati 94, and Stonehill 55, Dartmouth 47: each game's best rows as its own file had them.
ROUT = {"league": "cbb", "event_id": "401921752", "home": "CIN", "away": "BCU", "live": {"state": "final", "away_score": 59, "home_score": 94},
        "plays": [_row("Jumpball", 1.2), _row("Jump Shot", 0.4, 0.8, "Riley Allenspach", 0, 3), _row("Jump Shot", 0.4, -0.7, "Vuk Boskovic", 8, 11),
                  _row("End Period", 1.0, a=25, h=44)],
        "players": [{"player": "Riley Allenspach", "team": "CIN", "stats": {"pts": 21.0, "reb": 8.0, "ast": 1.0}}]}
CLOSE = dict(ROUT, home="DART", away="STO", live={"state": "final", "away_score": 55, "home_score": 47},
             plays=[_row("Jumpball", 1.2), _row("Jump Shot", 5.4, -14.2, "Trenton Ruth", 46, 45), _row("End Period", 6.0, a=26, h=20)])


def test_the_best_measured_play_or_none():
    assert M.play_of_the_game(ROUT["plays"]) is None, "0.4 is the most any play moved it"
    assert M.play_of_the_game(CLOSE["plays"])["player"] == "Trenton Ruth", "a reading of a kind never beats a measured swing"
    ice = [dict(_row("Goal", 6.1), kind="hockey"), dict(_row("Hit", 1.0), kind="hockey")]
    assert M.play_of_the_game(ice)["event"] == "Goal", "a league with no win chance on file goes by the kind, as it did"
    assert M.play_of_the_game([_row("Free Throw", 1.6, 3.2)]) is None and M.play_of_the_game([]) is None and M.play_of_the_game(None) is None


def test_the_alert_leaves_the_tip_out():
    title, body = F.message(ROUT)
    assert title.startswith("Final: BCU 59") and "Play of the game" not in body and body.startswith("Best line: Riley Allenspach"), body
    assert "Play of the game" in F.message(CLOSE)[1] and "Trenton Ruth" in F.message(CLOSE)[1], F.message(CLOSE)


def test_the_page_and_its_share_say_the_same():
    src = DET[DET.index("const AWAY_KEY"):DET.index("function pbpAwayHTML(")]
    src += DET[DET.index("function recapTop("):DET.index("if (typeof window !== \"undefined\" && !window._recapBound)")]
    out = subprocess.run(["node", "-"], capture_output=True, text=True, input=(
        "const escapeHtml = (s) => String(s), escapeAttr = escapeHtml;\n" + src
        + f"\nconsole.log(JSON.stringify([{json.dumps(ROUT)}, {json.dumps(CLOSE)}].map((d) => pbpRecapHTML(d, \"cbb\"))));"))
    assert out.returncode == 0, out.stderr
    rout, close = json.loads(out.stdout)
    assert "The game in 30 seconds" in rout and "Play of the game" not in rout and "Jumpball" not in rout, rout
    assert "Biggest lead" in rout and "Riley Allenspach" in rout, rout
    assert close.count("Play of the game") == 2 and "Trenton Ruth — Jump Shot<em>5.4</em>" in close and "End Period" not in close, close
    assert f"Number(pog.rating) >= {M.POG_MIN:g} ?" in DET, "the page and the alert draw the line at one place"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for f in fns:
        f()
        print("ok", f.__name__)
    print(f"{len(fns)} tests passed.")
