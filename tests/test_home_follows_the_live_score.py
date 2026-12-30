"""Home's Pick of the Day and its riding bets stand where the game stands, not where the board's build left them.

29 December 2026, 00:43Z, Chicago at Atlanta: Home said "LIVE Bulls 25–15 Hawks · Q1" on the Pick of the Day, over the
game's own card at 31–25 with 9:53 left in the second quarter, and a rebounds pick already won stood at "Tracking 0".
Only the Live tab asks for the reads the picks were moved by (`_liveAll`), so on Home they kept the numbers of the
board's last build, a round of which took 13.6 to 28.4 minutes that night, while the cards beside them had the
scoreboard's (`_pbpStrip`, `_deckFast`).

    python3 tests/test_home_follows_the_live_score.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _fn(name):
    m = re.search(rf"^(?:async )?function {name}\(", APP, re.M)
    return APP[m.start():APP.index("\n}\n", m.start()) + 3]


def _node(js):
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _game(away_score, home_score, period, state="live", reb=1.0):
    return {"away": "CHI", "home": "ATL", "live": {"state": state, "away_score": away_score, "home_score": home_score, "period": period},
            "players": [{"player": "Norman Powell", "team": "CHI", "stats": {"pts": 0.0, "reb": reb}}]}


#: The pick as the build of 00:15Z had it.
ROW = {"player": "Norman Powell", "market": "reb", "side": "OVER", "line": 0.5, "phase": "live", "status": "tracking", "current": 0,
       "game": {"away": "CHI", "home": "ATL", "away_score": 25, "home_score": 15, "period": "Q1", "state": "live"}}


def _rows(strip=None, live=None, deck=None, sport="nba"):
    """The picks' rows with each of the page's reads as [when, league, its game]."""
    i = APP.index("/* Tracker rows with their phase read off the fast scoreboard")
    s, lv, d = strip or [0, "", None], live or [0, "", None], deck or [0, "", None]
    one = lambda r: json.dumps([{"sport": r[1], "g": r[2]}] if r[2] else [])
    return _node(f"""const state = {{ sport: {json.dumps(sport)} }}, spoiledG = () => false;
    const _pbpStrip = {{ at: {s[0]}, league: "{s[1]}", games: {json.dumps([s[2]] if s[2] else [])} }};
    const _liveAll = {{ at: {lv[0]}, all: {one(lv)}, games: {one(lv)}.filter((e) => e.g.live.state === "live"), finals: {one(lv)}.filter((e) => e.g.live.state === "final") }};
    const _deckFast = {{ at: {d[0]}, games: {one(d)} }}, _tipRead = {{ at: 0, league: "", games: [] }};
    {_fn("fastReads") if "function fastReads(" in APP else ""}
    {APP[i:APP.index("function renderLivePicks() {")]}
    console.log(JSON.stringify(liveTrackerRows([{json.dumps(ROW)}]).map((r) => [r.game.away_score, r.game.home_score, r.game.period, r.current, r.status, r.phase])[0]));""")


def test_a_pick_reads_the_newest_scoreboard_the_page_has():
    assert _rows() == [25, 15, "Q1", 0, "tracking", "live"], "nothing read yet: the board's own word"
    assert _rows(strip=[5, "nba", _game(31, 25, "Q2")]) == [31, 25, "Q2", 1, "cleared", "live"]
    assert _rows(deck=[5, "nba", _game(31, 25, "Q2")]) == [31, 25, "Q2", 1, "cleared", "live"]
    assert _rows(strip=[5, "nba", _game(31, 25, "Q2")], live=[9, "nba", _game(34, 29, "Q2")])[:2] == [34, 29], "the Live tab's, when it is the newer"
    assert _rows(strip=[9, "nba", _game(34, 29, "Q2")], live=[5, "nba", _game(31, 25, "Q2")])[:2] == [34, 29]
    assert _rows(strip=[9, "nba", _game(118, 121, "Final", "final")], live=[5, "nba", _game(116, 121, "Q4")]) == [118, 121, "Final", 1, "won_pending", "final"]


def test_another_leagues_read_moves_nothing():
    assert _rows(strip=[5, "cbb", _game(31, 25, "2nd")], deck=[6, "cbb", _game(31, 25, "2nd")]) == [25, 15, "Q1", 0, "tracking", "live"]


def _card(was, phase):
    """What potdKeepUp does to a card whose strip is ``was`` (None: it has none) when the pick stands at ``phase``."""
    return _node(f"""const node = (h) => {{ const m = /class="([^"]*)">(.*)<\\/div>/.exec(h || ""); return m ? {{ className: m[1], textContent: m[2] }} : null; }};
    let strip = node({json.dumps(was)}), whole = 0;
    if (strip) strip.replaceWith = (n) => {{ strip = n; }};
    const document = {{ querySelector: (q) => ({"true" if was != "no card" else "false"} && q === "#potd-zone .potd-hero" ? {{ querySelector: () => strip }} : null),
                       createElement: () => ({{ set innerHTML(h) {{ this.firstElementChild = node(h); }} }}) }};
    const state = {{ data: {{ pick_of_the_day: {{ pick: {{ player: "Norman Powell" }} }} }} }};
    const potdPhase = () => ({json.dumps(phase)}), renderPickOfTheDay = () => {{ whole++; }};
    const potdLiveStrip = (r) => `<div class="potd-live-strip">${{r.say}}</div>`, potdDoneStrip = (ph) => ph.state === "final" ? `<div class="potd-live-strip potd-done">Final</div>` : "";
    {_fn("potdKeepUp")}
    potdKeepUp();
    console.log(JSON.stringify([strip && strip.textContent, whole]));""")


def test_the_card_follows_and_is_drawn_whole_only_when_the_game_starts_or_ends():
    live = lambda say: f'<div class="potd-live-strip">{say}</div>'
    on = lambda say: {"state": "live", "row": {"say": say}}
    assert _card(live("Bulls 25–15 Hawks · Q1"), on("Bulls 31–25 Hawks · Q2")) == ["Bulls 31–25 Hawks · Q2", 0]
    assert _card(live("Bulls 31–25 Hawks · Q2"), on("Bulls 31–25 Hawks · Q2")) == ["Bulls 31–25 Hawks · Q2", 0]
    assert _card(None, on("Bulls 2–0 Hawks · Q1"))[1] == 1, "the tip: Bet it has to go too"
    assert _card(live("Bulls 116–121 Hawks · Q4"), {"state": "final", "row": None})[1] == 1, "the final: its headline changes"
    assert _card('<div class="potd-live-strip potd-done">Final</div>', {"state": "final", "row": None})[1] == 0
    assert _card("no card", on("Bulls 2–0 Hawks · Q1")) == [None, 0]


def test_the_cards_redraw_carries_them():
    games = _fn("renderGames")
    assert games.index('host.innerHTML = games.map(gameCard).join("");') < games.index("potdKeepUp();") < games.index("armDashLive(")
    warm = games[games.index("pbpStripGames(state.sport).then("):]
    assert "renderHomeDeck({ still: true });" in warm[:warm.index("armDashLive(")], "the riding bets are read again as the scoreboard lands"
    assert "fastReads(state.sport)" in _fn("freshTipState"), "one list of the page's reads"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for f in fns:
        f()
        print("ok", f.__name__)
    print(f"{len(fns)} tests passed.")
