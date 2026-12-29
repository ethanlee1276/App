#!/usr/bin/env python3
"""THE ONLY PARLAY OF ITS KIND HAS NO NUMBER (28 December 2026).

A game went from three parlays of each kind to one (engine/parlayplan). "Three-leg parlay 1" under the heading "Three-leg
parlays" then promised a second that is not there. One of a kind reads "Three-leg parlay" on its own card, with no heading
saying the same words over it; two or more keep their numbers, as every ticket posted before the change still has them.
A game that posts one scorer pair and has none says "No touchdown pair", not "0 of 1".

Run: python3 tests/test_the_only_parlay_of_its_kind_has_no_number.py
"""
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

os.environ["QB_LEGFIT"] = "off"
from engine import gamereport as GR                                      # noqa: E402
from engine import gameparlays as GP                                     # noqa: E402
from engine import reportlive as RL                                      # noqa: E402


def _leg(who, team, market="receptions", side="OVER", line=4.5):
    return {"player": who, "team": team, "market": market, "market_label": market.replace("_", " "), "side": side,
            "line": line, "odds": -140, "book": "FanDuel", "p": 0.62, "why": [], "headshot": ""}


def _ticket(*legs, joint=0.3):
    return {"legs": list(legs), "joint": joint, "independent": joint, "fair_words": "+233", "take_words": "+250",
            "caveats": [], "links": [], "backups": []}


def _board(threes, twos, scorers):
    def make(n, size, market="receptions"):
        return [_ticket(*[_leg(f"Man {i}{j}", "DET" if j % 2 else "NYG", market, "YES" if market == "anytime_td" else "OVER",
                               0.5 if market == "anytime_td" else 4.5) for j in range(size)]) for i in range(n)]
    return {"game_parlays": {"games": [{"away": "NYG", "home": "DET", "date": "2026-W16", "threes": make(threes, 3),
                                        "twos": make(twos, 2), "scorers": make(scorers, 2, "anytime_td")}]}}


def _section(*counts):
    return GR.sec_parlays(GR.Ctx({"away": "NYG", "home": "DET", "date": "2026-W16"}, _board(*counts), sport="nfl"))["blocks"]


def test_one_of_each_reads_as_one():
    blocks = _section(1, 1, 1)
    heads = [b["text"] for b in blocks if b.get("type") == "h"]
    assert heads == [], ("one card's own title says it", heads)
    titles = [t["title"] for b in blocks if b.get("type") == "parlays" for t in b["items"]]
    assert titles == ["Three-leg parlay", "Two-leg parlay", "Touchdown pair"], titles


def test_several_keep_their_numbers():
    blocks = _section(2, 3, 2)
    heads = [b["text"] for b in blocks if b.get("type") == "h"]
    assert heads == ["Three-leg parlays", "Two-leg parlays", "Touchdown pairs"], heads
    titles = [t["title"] for b in blocks if b.get("type") == "parlays" for t in b["items"]]
    assert titles == ["Three-leg parlay 1", "Three-leg parlay 2", "Two-leg parlay 1", "Two-leg parlay 2", "Two-leg parlay 3",
                      "Touchdown pair 1", "Touchdown pair 2"], titles


def test_the_live_tab_says_the_same_names():
    now = time.time()
    said = {}
    real = RL.live_state
    RL.live_state = lambda *a, **k: {"state": "live", "clock": "Q2 4:10", "away_score": 7, "home_score": 3}
    try:
        with tempfile.TemporaryDirectory() as d:
            for counts in ((1, 1, 1), (2, 1, 2)):
                got = RL.league("nfl", _board(*counts), d, now)
                said[counts] = [t["title"] for t in got[0]["tickets"]]
    finally:
        RL.live_state = real
    assert sorted(said[(1, 1, 1)]) == ["Three-leg parlay", "Touchdown pair", "Two-leg parlay"], said
    assert sorted(said[(2, 1, 2)]) == ["Three-leg parlay 1", "Three-leg parlay 2", "Touchdown pair 1", "Touchdown pair 2",
                                       "Two-leg parlay"], said


def test_the_page_draws_the_same_names():
    """web/js/report.js titles a game's tickets by itself (Report Picks, the Parlays page's report): run it."""
    import json
    import subprocess
    boards = [_board(1, 1, 1), _board(2, 1, 3)]
    stubs = """
    const window = {};
    const escapeHtml = (s) => String(s == null ? "" : s), escapeAttr = escapeHtml, slugify = (s) => s, teamName = (t) => String(t || "");
    const playerAvatar = () => "", betMark = () => "", american = (o) => String(o);
    """
    js = stubs + (ROOT / "web" / "js" / "report.js").read_text(encoding="utf-8") + f"""
    for (const b of {json.dumps(boards)}) {{
      const html = window.QBReport.gameTickets(b.game_parlays.games[0], "nfl", {{}});
      console.log(JSON.stringify([...html.matchAll(/>((?:Three-leg parlay|Two-leg parlay|Touchdown pair)(?: \\d)?)</g)].map((m) => m[1])));
    }}"""
    # On standard input: one argument holds 128 KB at most, and report.js alone is past it with these boards.
    got = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert got.returncode == 0, got.stderr[-600:]
    one, many = (json.loads(x) for x in got.stdout.strip().splitlines())
    assert one == ["Three-leg parlay", "Two-leg parlay", "Touchdown pair"], one
    assert many == ["Three-leg parlay 1", "Three-leg parlay 2", "Two-leg parlay", "Touchdown pair 1", "Touchdown pair 2",
                    "Touchdown pair 3"], many


def test_none_of_one_is_said_in_words():
    assert GP.pairs_lead(1, 3, "nfl") == "1 of 3" and GP.pairs_lead(0, 3, "nhl") == "0 of 3"
    assert GP.pairs_lead(0, 1, "cfb") == "No touchdown pair" and GP.pairs_lead(0, 1, "nhl") == "No goal-scorer pair"
    b = __import__("test_each_game_gets_its_parlays").board()                         # the shared fixture…
    b["td_field"] = []                                                               # …with no scorer priced
    was = os.environ.get("QB_ONE_PAIR")
    os.environ["QB_ONE_PAIR"] = "on"                                                 # …and one pair a game
    try:
        note = GP.build(b, "nfl")["games"][0].get("scorers_note") or ""
    finally:
        os.environ.pop("QB_ONE_PAIR") if was is None else os.environ.update(QB_ONE_PAIR=was)
    assert note.startswith("No touchdown pair: ") and "0 of" not in note and " 0 more" not in note, note


def test_numbered_is_the_one_place_that_decides():
    assert GP.numbered([]) == [] and GP.numbered(None) == []
    assert GP.numbered(["a"]) == [("", "a")]
    assert GP.numbered(["a", "b"]) == [(1, "a"), (2, "b")]


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
