"""A Pick of the Day whose game has started offers no Bet it (7 December 2026).

Ethan, the Packers' moneyline on the home card with its game under way: "once a Pick of the day bet is on going, we
should not be showing the bet button". The card hid Bet it only while the Live tab's tracker had the game live
(app.js potdLiveRow), and on Home that tracker is the build's own: a football board built before the kickoff says
UPCOMING until the Live tab promotes it, and a game that has ended is not live at all. What these hold:

  * `potdPhase` reads three witnesses, any one enough: the tracker's row in play or over, the game on the
    scoreboard (the board's rows, and the fast feed's once the page has read it) in play or over, and the pick's
    own kickoff passed; a game still to come is not started;
  * the home card, the Picks page's hero and the Pick of the Day page draw no Bet it once it has started, and the
    home card says where the game stands instead (live, final with how it went, or when it started).

    python3 tests/test_a_started_pick_of_the_day_offers_no_bet.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

LT = __import__("test_the_live_tab_says_whose_bets_these_are")    # the node harness (a sibling test file)
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
POTD = (ROOT / "web" / "js" / "potd.js").read_text(encoding="utf-8")

PICK = {"player": "GB", "team": "GB", "opponent": "NO", "market": "moneyline", "side": "GB", "odds": -250,
        "book": "BetRivers", "game_date": "2026-12-06", "date": "2026-W13", "kickoff": "13:00"}
# How long a game started by the clock alone is still called in progress (app.js, 16 December 2026).
GAME_MS = APP[APP.index("const POTD_GAME_MS = "):APP.index("\n", APP.index("const POTD_GAME_MS = "))]


def _phase(pick, data, now_iso, fast=None, d="state.data", sport="nfl"):
    js = f"""
    const state = {{ sport: {json.dumps(sport)}, data: {json.dumps(data)} }};
    const _liveAll = {{ all: {json.dumps(fast or [])} }};
    const liveTrackerRows = (r) => r;
    {LT._fn("escapeHtml")}
    const teamName = (t) => String(t || "");
    const tzTime = (t) => new Date(t).toISOString().slice(11, 16) + " UTC";
    Date.now = () => Date.parse({json.dumps(now_iso)});
    {LT._fn("zonedInstant")}
    {LT._fn("gameStartMs")}
    {LT._fn("fastReads")}
    {LT._fn("spoiledG")}
    {LT._fn("potdPhase")}
    {LT._fn("potdStarted")}
    {LT._fn("potdLiveStrip")}
    {GAME_MS}
    {LT._fn("potdClockWords")}
    {LT._fn("potdDoneStrip")}
    const ph = potdPhase({json.dumps(pick)}, {d}, {json.dumps(sport)});
    console.log(JSON.stringify({{ state: ph.state, started: potdStarted({json.dumps(pick)}, {d}, {json.dumps(sport)}),
                                 strip: potdDoneStrip(ph) }}));
    """
    return LT._node(js)


def test_a_game_still_to_come_is_not_started():
    got = _phase(PICK, {"games": [{"home": "NO", "away": "GB", "date": "2026-12-06", "kickoff": "13:00",
                                   "live": {"state": "scheduled"}}]}, "2026-12-06T17:55:00Z")
    assert got == {"state": "", "started": False, "strip": ""}, got


def test_its_kickoff_passed_is_enough_with_the_scoreboard_unread():
    # 1:00 PM Eastern on 6 December is 18:00Z; the board built before it still says scheduled.
    got = _phase(PICK, {"games": [{"home": "NO", "away": "GB", "date": "2026-12-06", "kickoff": "13:00",
                                   "live": {"state": "scheduled"}}]}, "2026-12-06T18:01:00Z")
    assert got["state"] == "started" and got["started"] is True
    # In progress while it can still be (16 December 2026, the owner: "It should mention that that game is
    # ongoing"); a start long past says only when it was.
    assert "<b>Game in progress</b> · started at 18:00 UTC" in got["strip"], got["strip"]
    assert "no longer at its posted price" in got["strip"]
    assert 'href="#live">Live tab →</a>' in got["strip"]
    late = _phase(PICK, {"games": [{"home": "NO", "away": "GB", "date": "2026-12-06", "kickoff": "13:00",
                                    "live": {"state": "scheduled"}}]}, "2026-12-06T23:00:00Z")
    assert "Started at 18:00 UTC" in late["strip"] and "Game in progress" not in late["strip"], late["strip"]
    # No board at all (the Pick of the Day page): the pick's own kickoff says so.
    alone = _phase(PICK, {}, "2026-12-06T20:00:00Z", d="null")
    assert alone["started"] is True and alone["state"] == "started"
    early = _phase(PICK, {}, "2026-12-06T17:00:00Z", d="null")
    assert early["started"] is False


def test_the_scoreboard_in_play_or_over_says_so_before_any_clock():
    live = {"home": "NO", "away": "GB", "live": {"state": "live", "home_score": 7, "away_score": 3}}
    got = _phase(dict(PICK, kickoff=""), {"games": [live]}, "2026-12-06T12:00:00Z")
    assert got["state"] == "live" and got["started"] is True
    # In play on the scoreboard: the card's own live strip, score and all.
    assert "LIVE" in got["strip"] and "GB 3–7 NO" in got["strip"] and "potd-done" not in got["strip"]
    # The fast feed the page has read wins over a board built before the kickoff.
    fast = [{"sport": "nfl", "g": {"home": "NO", "away": "GB", "live": {"state": "final", "home_score": 33,
                                                                         "away_score": 20}}}]
    over = _phase(dict(PICK, kickoff=""), {"games": [{"home": "NO", "away": "GB", "live": {"state": "scheduled"}}]},
                  "2026-12-06T12:00:00Z", fast=fast)
    assert over["state"] == "final" and "<b>Final</b>" in over["strip"] and "GB 20–33 NO" in over["strip"]
    assert "potd-done" in over["strip"] and "no longer at its posted price" in over["strip"]
    # Another game, or another league's feed, is not this pick's.
    other = _phase(dict(PICK, kickoff=""), {"games": [{"home": "KC", "away": "LA", "live": {"state": "live"}}]},
                   "2026-12-06T12:00:00Z", fast=[{"sport": "nba", "g": {"home": "NO", "away": "GB",
                                                                       "live": {"state": "live"}}}])
    assert other["started"] is False


def test_the_trackers_final_row_says_how_it_went():
    row = {"phase": "final", "status": "lost_pending", "game": {"home": "NO", "away": "GB", "home_score": 33,
                                                              "away_score": 20, "state": "final"}}
    got = _phase(PICK, {"live_potd": [row]}, "2026-12-06T23:00:00Z")
    assert got["state"] == "final" and "· <b>lost</b>" in got["strip"] and "GB 20–33 NO" in got["strip"]
    # A total's "AWAY@HOME" names its two clubs.
    total = {"player": "GB@NO", "market": "total", "side": "Over", "line": 44.5}
    on = _phase(total, {"games": [{"home": "NO", "away": "GB", "live": {"state": "live"}}]}, "2026-12-06T19:00:00Z")
    assert on["state"] == "live"


def test_no_bet_it_anywhere_once_it_has_started():
    home = APP[APP.index("const liveNow = potdLiveRow();"):APP.index("/* ============================================================\n   TODAY’S TOP PICK")]
    assert "const phase = potdPhase(pick);" in home and "const started = !!(liveNow || phase.state);" in home
    assert 'started ? "" : betItHTML(pick, "btn primary potd-betit")' in home
    assert "${liveNow ? potdLiveStrip(liveNow) : potdDoneStrip(phase)}" in home
    hero = APP[APP.index("function potdHeroHTML(d) {"):]
    hero = hero[:hero.index("\n}\n")]
    assert 'const started = typeof potdStarted === "function" && potdStarted(pick, d);' in hero
    assert 'started ? "" : betItHTML(pick, "btn primary hd-betit")' in hero
    page = POTD[POTD.index("function pdBetHTML(card, sport) {"):]
    page = page[:page.index("\n}\n")]
    assert 'const started = typeof potdStarted === "function" && potdStarted(pick, null, sport);' in page
    assert 'card.result || started ? "" : betItHTML(pick, "btn primary potd-betit")' in page
    css = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
    assert ".potd-live-strip.potd-done::after { display: none; }" in css


def test_the_hero_draws_no_button_for_a_started_pick():
    js = f"""
    const state = {{ sport: "nfl", data: {{}} }};
    const betItHTML = () => "[BET IT]";
    const deckPickRow = () => "[row]";
    let startedNow = false;
    const potdStarted = () => startedNow;
    {LT._fn("potdHeroHTML")}
    const d = {{ pick_of_the_day: {{ pick: {json.dumps(PICK)}, verdict: {{ call: "bet" }} }} }};
    const before = potdHeroHTML(d);
    startedNow = true;
    console.log(JSON.stringify({{ before, after: potdHeroHTML(d) }}));
    """
    got = LT._node(js)
    assert "[BET IT]" in got["before"] and "under way" not in got["before"]
    assert "[BET IT]" not in got["after"] and "Pick of the day · under way" in got["after"]


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as e:                                   # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {name}: {type(e).__name__}: {e}")
    if fails:
        sys.exit(1)
    print(f"\n{len(tests)} tests passed.")
