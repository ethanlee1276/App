"""Every league's Pick of the Day on the feed, and a started one says its game is on (16 December 2026).

The owner: "I want to make sure that we can have more than one pick of the day, as in like if we make a pick of the
day for NBA and there's also NFL games on that day, there can be a pick of the day for NFL as well ... once we make
that selection for the pick of the day, it needs to stay like that ... when the pick of the day is live and that game
is going, it should no longer show that bet it button. It should mention that that game is ongoing."

What these hold:

  * `potdInPlayHTML` (app.js), the line drawn where Bet it stood: nothing while the game is to come; "Game in
    progress" by the clock, or with the score and the period when the scoreboard has the game in play; final until
    the grade lands; and a start long past says only when it was;
  * the Simplified View draws a card for every league whose Pick of the Day is a bet today, the day's Top Pick first,
    not the Top Pick alone; a card whose game has started keeps its place with the game's state and no Bet it, and a
    graded one says how it went;
  * the Pick of the Day page and the Picks tab's hero draw that line in the button's place.

    python3 tests/test_every_leagues_pick_shows_and_a_live_one_says_so.py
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
SIMPLE = (ROOT / "web" / "js" / "simple.js").read_text(encoding="utf-8")
POTD = (ROOT / "web" / "js" / "potd.js").read_text(encoding="utf-8")
VISUALS = (ROOT / "web" / "js" / "visuals.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")


def _line(src: str, start: str) -> str:
    i = src.index(start)
    return src[i:src.index("\n", i)]


def _fn_in(src: str, name: str) -> str:
    i = src.index(f"function {name}(")
    if src[max(0, i - 6):i] == "async ":
        i -= 6
    return src[i:src.index("\n}\n", i) + 3]


PICK = {"player": "GB", "team": "GB", "opponent": "NO", "market": "moneyline", "side": "GB", "odds": -250,
        "book": "FanDuel", "game_date": "2026-12-06", "date": "2026-W13", "kickoff": "13:00"}
BOARD = {"games": [{"home": "NO", "away": "GB", "date": "2026-12-06", "kickoff": "13:00",
                    "live": {"state": "scheduled"}}]}


def _inplay(pick, data, now_iso, fast=None):
    js = f"""
    const state = {{ sport: "nfl", data: {json.dumps(data)} }};
    const _liveAll = {{ all: {json.dumps(fast or [])} }};
    const liveTrackerRows = (r) => r;
    {LT._fn("escapeHtml")}
    const teamNameIn = (s, a) => String(a || "");
    const tzTime = (t) => new Date(t).toISOString().slice(11, 16) + " UTC";
    Date.now = () => Date.parse({json.dumps(now_iso)});
    {LT._fn("zonedInstant")}
    {LT._fn("gameStartMs")}
    {LT._fn("fastReads")}
    {LT._fn("spoiledG")}
    {LT._fn("potdPhase")}
    {_line(APP, "const POTD_GAME_MS = ")}
    {LT._fn("potdClockWords")}
    {LT._fn("liveSaid")}
    {LT._fn("potdInPlayHTML")}
    console.log(JSON.stringify(potdInPlayHTML({json.dumps(pick)}, state.data, "nfl")));
    """
    return LT._node(js)


def test_the_line_where_bet_it_stood_says_the_game_is_on():
    assert _inplay(PICK, BOARD, "2026-12-06T17:55:00Z") == "", "a game still to come draws nothing"
    # 1:00 PM Eastern is 18:00Z: started by the clock, the board still says scheduled.
    on = _inplay(PICK, BOARD, "2026-12-06T18:05:00Z")
    assert 'class="potd-inplay"' in on and "live-dot" in on, on
    assert "<b>Game in progress</b> · started at 18:00 UTC" in on, on
    # In play on the scoreboard: the score and the period.
    live = dict(BOARD, games=[{"home": "NO", "away": "GB", "live": {"state": "live", "home_score": 7,
                                                                      "away_score": 3, "period": "Q2"}}])
    got = _inplay(dict(PICK, kickoff=""), live, "2026-12-06T18:40:00Z")
    assert "<b>Game in progress</b> · GB 3–7 NO · Q2" in got, got
    # Over: final until the grade lands, and no live dot.
    fast = [{"sport": "nfl", "g": {"home": "NO", "away": "GB", "live": {"state": "final", "home_score": 33,
                                                                        "away_score": 20}}}]
    fin = _inplay(dict(PICK, kickoff=""), BOARD, "2026-12-06T22:00:00Z", fast=fast)
    assert 'class="potd-inplay done"' in fin and "<b>Final</b> · GB 20–33 NO · graded on the Record page" in fin, fin
    assert "live-dot" not in fin
    # Started long ago by the clock alone: when it started, not "in progress".
    old = _inplay(PICK, BOARD, "2026-12-06T23:30:00Z")
    assert "Started at 18:00 UTC" in old and "Game in progress" not in old and "live-dot" not in old, old


def _feed(top, started=(), now_iso="2026-12-16T22:00:00Z"):
    js = f"""
    const state = {{ sport: "nba", data: {{}} }};
    {LT._fn("escapeHtml")}
    {_fn_in(VISUALS, "escapeAttr")}
    const sfLabel = (s) => String(s).toUpperCase();
    const sfLogo = () => "";
    const sfPct = (x) => Math.round(100 * x) + "%";
    const sfOdds = (o) => String(o);
    const loadTopPickOnce = async () => ({json.dumps(top)});
    const potdBetText = (p) => escapeHtml(p.team + " Moneyline");
    const potdStarted = (p, d, s) => {json.dumps(list(started))}.includes(s);
    const potdInPlayHTML = (p, d, s) => "[IN PLAY " + s + "]";
    const betItHTML = (p, cls) => "[BET IT " + p.team + "]";
    {_line(SIMPLE, "const SF_LEAGUES = ")}
    {_line(SIMPLE, "const SF_POTD_RESULT = ")}
    {_fn_in(SIMPLE, "sfTopPickHTML")}
    const sfPotdFace = () => "";
    {_fn_in(SIMPLE, "sfPotdCardHTML")}
    sfTopPickHTML().then((html) => {{
      const cards = html.split("<article").slice(1).map((c) => ({{
        sport: (c.match(/data-sf-potd="([a-z]+)"/) || [])[1], top: c.includes("Today’s Top Pick"),
        bet: (c.match(/\\[BET IT [A-Z]+\\]/) || [""])[0], inplay: (c.match(/\\[IN PLAY [a-z]+\\]/) || [""])[0],
        result: (c.match(/<b>(Won|Lost|Push)<\\/b>[^<]*/) || [""])[0] }}));
      console.log(JSON.stringify(cards));
    }});
    """
    return LT._node(js)


def _card(team, call="bet", **kw):
    return dict({"pick": {"team": team, "player": f"{team} ML", "market": "moneyline", "odds": -140,
                          "book": "FanDuel", "below_bar": ""}, "verdict": {"call": call}}, **kw)


TOP = {"pick": {"team": "IND", "player": "IND ML", "market": "moneyline", "odds": -138, "sport": "nba",
                "below_bar": ""},
       "sport": "nba", "runners_up": [{"sport": "nhl"}],
       "leagues": {"nfl": {"off_day": True, "pick": None, "verdict": {"call": "no bet"}},
                   "cbb": _card("DUKE", call="no bet"),
                   "nhl": _card("VGK"), "nba": _card("IND")}}


def test_every_league_with_a_bet_has_its_card_on_the_feed():
    cards = _feed(TOP)
    assert [c["sport"] for c in cards] == ["nba", "nhl"], cards
    assert cards[0]["top"] and not cards[1]["top"], "the Top Pick first, and named so"
    assert [c["bet"] for c in cards] == ["[BET IT IND]", "[BET IT VGK]"], cards


def test_a_started_pick_stays_on_the_feed_and_a_graded_one_says_how_it_went():
    cards = _feed(TOP, started=("nba",))
    nba, nhl = cards
    assert nba["sport"] == "nba" and nba["bet"] == "" and nba["inplay"] == "[IN PLAY nba]", nba
    assert nhl["bet"] == "[BET IT VGK]" and nhl["inplay"] == "", nhl
    graded = json.loads(json.dumps(TOP))
    graded["leagues"]["nba"]["result"] = {"status": "won", "units": 0.72}
    nba = _feed(graded, started=("nba",))[0]
    assert nba["result"] == "<b>Won</b> +0.72u" and nba["bet"] == "" and nba["inplay"] == "", nba


def test_the_pages_draw_the_line_in_bet_its_place():
    page = POTD[POTD.index("function pdBetHTML(card, sport) {"):]
    page = page[:page.index("\n}\n")]
    assert "potdInPlayHTML(pick, null, sport)" in page and "Under way: no longer at its posted price" not in page
    assert '<div class="pd-acts">${inPlay}${' in page
    hero = APP[APP.index("function potdHeroHTML(d) {"):]
    hero = hero[:hero.index("\n}\n")]
    assert 'started && typeof potdInPlayHTML === "function" ? potdInPlayHTML(pick, d) : ""' in hero
    assert ".potd-inplay {" in CSS and ".potd-inplay.done {" in CSS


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
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
