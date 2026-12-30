"""A pick's share picture says whether it is one of our picks (30 December 2026).

Every prop and game bet on a board has a page, and the page's "Share card" makes a picture of it. Under every one stood
"Journaled at this price · graded in public": under a prop the board passed on too (the NFL's week 17 board holds 1,168
rows; 93 were Edge picks on its Sunday), and under the scorers Long Shots lists "not journaled as bets". A pick whose price
moved after it went up printed today's price beside the same words, where the journal keeps the first. The Pick of the
Day's picture prints the price it was posted at, so it keeps them.

The page's own functions run here in node over a board with a pick, a pass and each list that is graded.

CONTROL: on the page before it the first test fails, the pass reading "Journaled at this price"."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
NODE = shutil.which("node")


def _fn(name):
    at = APP.find(f"function {name}(")
    return APP[at:APP.index("\n}\n", at) + 3] if at >= 0 else ""


def _feet(board, rows):
    """The line at the foot of each row's picture."""
    js = ("const CARD_W=1200, CARD_H=630; let state = {data: " + json.dumps(board) + "};\n"
          "const oddsTxt=(o)=>String(o), teamName=(t)=>t, cardFont=()=>'';\n"
          + "".join(_fn(n) for n in ("propId", "gameBetId", "isOurPick", "shareCardData", "cardFooter"))
          + "const pick=(at)=>at.reduce((o,k)=>o[k],state.data);\n"
          + "const out=" + json.dumps(rows) + ".map((at)=>{const said=[];"
            "const x={beginPath(){},moveTo(){},lineTo(){},stroke(){},fillText(t){said.push(t)}};"
            "const d=at?shareCardData(pick(at)):{}; cardFooter(x,d.claim); return said[0]});\n"
            "console.log(JSON.stringify(out))")
    out = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def _row(player, **kw):
    return {"player": player, "team": "BOS", "opponent": "ATL", "market": "pts", "market_label": "Points", "side": "OVER",
            "line": 20.5, "odds": -115, "hit_prob": 0.58, "edge": 0.04, **kw}


GAME = {"home": "ATL", "away": "BOS", "market": "spread", "side": "BOS", "line": -3.5, "odds": -110, "pick_label": "BOS -3.5"}
BOARD = {
    "recommendations": [_row("The Pick", recommended=True), _row("The Pass", recommended=False),
                        _row("The Likely", recommended=False), _row("The Scorer", market="anytime_td", line=None),
                        _row("The Other Side", recommended=False, side="UNDER")],
    "long_shots": [_row("The Long Shot", odds=450)], "longshot_watch": [_row("The Watched", odds=900)],
    "most_likely": [_row("The Likely", odds=-150, kind="prop"), _row("The Scorer", market="anytime_td", line=0.5, kind="prop"),
                    _row("The Other Side", kind="prop"), {**GAME, "kind": "game"}],
    "likely_board": {"rows": [_row("The Board Row", kind="prop")]},
    "game_bets": [{**GAME, "recommended": False}, {**GAME, "side": "ATL", "line": 3.5, "recommended": False}],
}


def test_a_pass_never_reads_as_a_pick():
    if not NODE:
        return print("  (no node: the picture's own words not run)")
    passed = [["recommendations", 1], ["recommendations", 4], ["longshot_watch", 0], ["game_bets", 1]]
    for at, foot in zip(passed, _feet(BOARD, passed)):
        assert foot.startswith("Not one of our picks"), (at, foot)


def test_a_pick_of_any_list_says_so_and_claims_no_price():
    if not NODE:
        return print("  (no node: the picture's own words not run)")
    ours = [["recommendations", 0], ["recommendations", 2], ["recommendations", 3], ["long_shots", 0],
            ["likely_board", "rows", 0], ["game_bets", 0], ["most_likely", 3]]
    for at, foot in zip(ours, _feet(BOARD, ours)):
        assert foot == "One of our picks · every one graded in public", (at, foot)
    # The Pick of the Day's picture brings no line of its own: its price is the one it went up at (potd.js pdShareData).
    assert _feet(BOARD, [None]) == ["Journaled at this price · graded in public"]
    potd = (ROOT / "web" / "js" / "potd.js").read_text(encoding="utf-8")
    assert "const odds = pick.posted_odds != null ? pick.posted_odds : pick.odds" in potd


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
