"""Your games first, the Sweat Board and the second screen (js/app.js
myBetTeams and the strip and Live board's order, js/detail.js PBP_BIG).

Ethan's second research paper (2026-10-29): "Rank every card on the home
screen and live page with one simple score: a user's tracked bet counts
most, then followed players and teams ... then how close the game is to
starting", "All-games Sweat Board: every game a user has action on, on one
screen" (ESPN's Multiview) and "Second-screen mode: big-text live view built
for a phone next to the TV, with alerts" (StreamCenter). What these hold:

  * an open bet's legs name its games' teams, in their own league; a
    settled bet names none;
  * the home strip puts a game a bet of yours rides on ahead of your teams,
    live games still first and the picks' own order untouched;
  * the Live tab, every league showing, gives your games their own shelf
    over the full slate (a scoreboard's favourites over its list); one
    league, your games first in it;
  * the second screen opens from a live game's TV row, shows the score, the
    clock, the last play, who the plays favour and the reader's legs, is
    the page's held copy (the TV delay holds it too), never a veiled game's,
    lights the score and taps once when it changes, and is counted;
  * its last play is said as the page's own list says it, who did it first,
    in basketball, hockey and football (30 December 2026: "Defensive
    Rebound", "TV Timeout" and "Rush" were all it said).

Run directly: `python3 tests/test_your_games_first_and_the_second_screen.py`
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from _app import decl                                             # noqa: E402

READ = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")   # noqa: E731
APP, DET, RINK = READ("web", "js", "app.js"), READ("web", "js", "detail.js"), READ("web", "js", "rinkcast.js")


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 2]


def _node(js):
    node = shutil.which("node")
    if not node:
        print("      (skipped: no node)")
        return None
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


def test_an_open_bet_names_its_games_teams_in_their_league():
    bets = [
        {"result": "pending", "legs": [{"sport": "nba", "team": "LAL", "game": "BOS @ LAL"},
                                       {"sport": "nfl", "team": "BUF", "game": "BUF @ LA"}]},
        {"result": "pending", "legs": [{"sport": "NBA", "player": "Jokic", "game": "DEN vs. PHX"}]},
        {"result": "win", "legs": [{"sport": "nba", "team": "NYK", "game": "NYK @ MIA"}]},
        {"result": "pending", "desc": "a bet logged by hand"},
    ]
    got = _node(f"const mbLoad = () => {json.dumps(bets)};\n" + _fn(APP, "myBetTeams") + _fn(APP, "myBetOn") + """
      const nba = myBetTeams("nba"), nfl = myBetTeams("nfl");
      console.log(JSON.stringify({ nba: [...nba].sort(), nfl: [...nfl].sort(),
        on: myBetOn({ home: "lal", away: "GSW" }, nba), off: myBetOn({ home: "NYK", away: "MIA" }, nba),
        none: myBetOn(null, nba) }));""")
    if got is None:
        return
    assert got["nba"] == ["BOS", "DEN", "LAL", "PHX"], got
    assert got["nfl"] == ["BUF", "LA"], "the Bills game's teams, in the NFL alone"
    assert got["on"] is True and got["off"] is False and got["none"] is False, "a settled bet names none"


def test_the_strip_and_the_live_board_put_your_games_first():
    strip = APP[APP.index("const fav = (g) => (isFavTeam(g.home) || isFavTeam(g.away)) ? 0 : 1;"):]
    strip = strip[:strip.index("|| startKey(a).localeCompare(startKey(b)));")]
    assert "const mine = myBetTeams(state.sport), bet = (g) => myBetOn(g, mine) ? 0 : 1;" in strip
    assert strip.index("rank(a) - rank(b)") < strip.index("bet(a) - bet(b)") < strip.index("fav(a) - fav(b)"), \
        "live first, then your bets, then your teams"
    board = APP[APP.index("async function renderLiveBoard()"):]
    board = board[:board.index("\n}\n")]
    assert "const yours = _liveChip === \"all\" ? games.filter(isYours) : [];" in board
    shelf = board.index("Your games <span class=\"mini\">— ${yours.length} with your bets on</span>")
    assert shelf < board.index("Object.keys(LIVE_FEEDS).filter((s) => bySport[s])"), \
        "your games over the full slate, the way a scoreboard's favourites sit over its list"
    assert "shown.sort((a, b) => isYours(b) - isYours(a));" in board, "one league: yours lead its grid"
    # The picks' order is the product (Ethan, 2026-08-20): nothing of this touches a board of picks.
    assert "myBetTeams(" not in APP[APP.index("function renderLivePicks()"):APP.index("function renderLivePicks()") + 6000]


def test_the_second_screen_is_the_held_copy_and_never_a_veiled_game():
    tv = _fn(DET, "pbpTvHTML")
    assert 'if (!d || (d.live || {}).state !== "live") return "";' in tv and 'data-big="on">Second screen</button>' in tv
    page = DET[DET.index("async function renderPbpPage("):]
    held, veil = page.index("d = tvHeld.d;\n  PBP_BIG.d = null;"), page.index("if (d && spoiledG(league,")
    shown = page.index("PBP_BIG.d = d;")
    assert held < veil < shown < page.index("chatMount(league, event, d);"), "set only after the veil's check"
    wire = page[page.index("  const wire = () => {"):page.index("  const wire = () => {") + 900]
    assert "pbpBigPaint();" in wire
    paint = _fn(DET, "pbpBigPaint")
    assert 'if (!PBP_BIG.on || state.view !== "pbp" || !PBP_BIG.d) {' in paint, "leaving the game closes it"
    assert "pbpBigLock(true);" in paint and 'buzz("tap");' in paint and "prefers-reduced-motion" in paint
    assert 'track("second_screen", ' in DET and 'e.key === "Escape"' in DET
    from engine import analytics as AN
    assert "second_screen" in AN.CLIENT_EVENTS


def test_the_second_screen_says_the_game_big_and_your_legs():
    d = {"home": "LAL", "away": "BOS", "live": {"state": "live", "period": "Q3", "clock": "6:00",
                                                 "home_score": 70, "away_score": 66},
         "plays": [{"event": "Tatum makes a three", "wp": 41}]}
    got = _node("""
      const escapeHtml = (s) => String(s);
      const icon = () => "x";
      let tvDelay = () => 30;
      const PBP_ACT = { list: [{ legs: [{ player: "LeBron James" }] }] };
      const pbpLegLine = (l) => `<li>${l.player}</li>`;
      const state = {}, PBP_FOOTBALL = new Set(["nfl", "cfb"]), liveWords = (sport, g) => ({ plays: g.plays, say: null });
      """ + _fn(APP, "scoreShown") + DET[DET.index("const PBP_BIG = {"):DET.index("async function pbpBigLock(")] + f"""
      PBP_BIG.d = {json.dumps(d)};
      const a = pbpBigHTML();
      tvDelay = () => 0; PBP_BIG.d = {{ home: "LAL", away: "BOS", live: {{ state: "final" }}, plays: [] }};
      PBP_ACT.list = [];
      const b = pbpBigHTML();
      PBP_BIG.d = {{ home: "LAL", away: "BOS", live: {{ state: "scheduled", away_score: 0, home_score: 0 }}, plays: [] }};
      console.log(JSON.stringify({{ a, b, c: pbpBigHTML() }}));""")
    if got is None:
        return
    a = got["a"]
    for want in ("<span>BOS</span><b>66</b>", "<span>LAL</span><b>70</b>", "Q3 · 6:00", "Tatum makes a three",
                 "BOS 59% to win", "<li>LeBron James</li>", "30s behind, with your TV"):
        assert want in a, (want, a)
    assert "Final" in got["b"] and "<ul" not in got["b"] and "behind" not in got["b"], got["b"]
    # Before the tip the feed's zeros are not a score (Ethan, 2026-11-15).
    assert "<span>BOS</span><b>–</b>" in got["c"] and "<span>LAL</span><b>–</b>" in got["c"], got["c"]


def test_leaving_the_game_by_the_back_button_closes_the_second_screen():
    """Nashville at Tampa Bay, 30 December 2026: opened from the Live tab, then the phone's Back. The page under it changed and the second screen
    stayed over it, "OT 1:55" standing still, until its cross was found. Escape closed it, and the arenas' full view closes on the same signal."""
    i = DET.index('if (typeof document !== "undefined" && typeof document.addEventListener === "function" && !window._bigBound) {')
    got = _node("""
      const on = {}, listen = { addEventListener: (k, f) => (on[k] = f) }; let paints = 0;
      const document = listen, window = { ...listen }, PBP_BIG = { on: true, score: "" }, pbpBigPaint = () => paints++, state = {}, track = () => {};
    """ + DET[i:DET.index("\n}\n", i) + 2] + """
      if (on.hashchange) on.hashchange(); const left = [PBP_BIG.on, paints]; if (on.hashchange) on.hashchange();
      PBP_BIG.on = true; on.keydown({ key: "Escape" }); console.log(JSON.stringify([left, paints, PBP_BIG.on]));""")
    assert got in (None, [[False, 1], 2, False]), "Back leaves the second screen over the next page: %r" % got


def test_the_last_play_is_said_as_the_list_under_it_says_it():
    """Rows as Chicago at Atlanta, Montreal at Columbus and Clemson against Oklahoma State sent them on 29 December 2026."""
    nba = {"home": "ATL", "away": "CHI", "players": [{"player": "Josh Giddey", "team": "CHI"}]}
    board = {"team": "CHI", "player": "Josh Giddey", "event": "Defensive Rebound", "period": 3, "clock": "11:12"}
    sub, tv = {"team": "CHI", "player": "Josh Giddey", "event": "Substitution", "period": 3}, {"team": "", "player": "", "event": "TV Timeout", "period": 3}
    end = {"team": "", "player": "", "event": "End Period", "period": 2}
    nhl = {"home": "CBJ", "away": "MTL", "plays": [{"team": "CBJ", "player": "Noah Dobson", "event": "Blocked", "period": 2}],
           "rink": {"events": [{"id": 1, "kind": "sog", "team": "CBJ", "player": "Sean Monahan", "player2": "Jakub Dobes", "shot": "wrist",
                                "sc": "1551", "period": 2, "clock": "11:22"}]}}
    cfb = {"home": "OKST", "away": "CLEM", "plays": [{"kind": "football", "team": "OKST", "event": "Pass Incompletion", "down": 2, "distance": 2, "period": 2,
                                                      "clock": "1:49", "yards": 0, "players": ["Broderick Vehrs", "Oscar Hammond"], "dir": "sl"}]}
    asks = [["nba", {**nba, "plays": [board]}], ["nba", {**nba, "plays": [board, sub]}], ["nba", {**nba, "plays": [board, tv]}], ["nhl", nhl], ["cfb", cfb],
            ["nba", {**nba, "plays": []}], ["ufc", {"plays": [{"event": "Knock <down>"}]}],
            ["nba", {**nba, "plays": [board, end], "live": {"state": "live", "period": "Q2", "clock": "", "hold": "Halftime"}}],
            ["nba", {**nba, "plays": [board, end], "live": {"state": "live", "period": "Q2", "clock": "0.0"}}]]
    got = _node("""globalThis.window = globalThis; const state = { pbp: {} };
      const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"), teamNameIn = () => "";
      """ + "\n".join(decl(n) for n in ("PBP_FOOTBALL", "LIVE_WORDS", "liveWords", "FB_PERIOD", "footballWords", "FB_DIR", "footballLine"))
                + READ("web", "js", "hoopscast.js") + READ("web", "js", "rinkcast.js") + _fn(DET, "pbpBigSaid") + f"""
      console.log(JSON.stringify({json.dumps(asks)}.map(([league, d]) => {{ state.pbp.league = league; return pbpBigSaid(d, d.plays[d.plays.length - 1] || {{}}); }})));""")
    if got is None:
        return
    assert got[0] == got[1] == "<b>Josh Giddey</b> grabs a defensive rebound", "a substitution after it is no play: %r" % got[:2]
    assert got[2] == "Media timeout", got[2]
    assert got[3] == "<b>Sean Monahan</b> shoots (wrist), saved by <b>Jakub Dobes</b>", "the league's own events, as on the page: %r" % got[3]
    assert "<b>Broderick Vehrs</b>" in got[4] and "<b>Oscar Hammond</b>" in got[4] and "Pass Incompletion" not in got[4], got[4]
    assert got[5] == "" and got[6] == "Knock &lt;down&gt;", "no play, and a sport with no words of its own: %r" % got[5:]
    assert got[7] == "<b>Josh Giddey</b> grabs a defensive rebound", "at the half, the last play and not the half again: %r" % got[7]
    assert got[8] == "End of the 2nd quarter", "with no break called, the moment is what happened last: %r" % got[8]
    assert '<p class="pbp-big-last">${said}</p>' in _fn(DET, "pbpBigHTML")


def test_a_hockey_page_has_one_clock_and_a_break_says_its_name():
    """Montreal at Columbus at 01:23:48Z on 30 December 2026: the score read 8:29, the arena's boards and the second screen 8:35. At the
    half of Chicago at Atlanta the second screen read "Q2" with no clock."""
    def nhl(left, n=2, clock="8:35", inter=False, **live):
        return {"home": "CBJ", "away": "MTL", "live": {"state": "live", "period": "P2", "clock": clock, "home_score": 1, "away_score": 3, **live},
                "rink": {"clock": {"period": n, "left": left, "intermission": inter}}}
    so = nhl("00:00", 5, "0:00", period="P5")
    docs = [nhl("08:29"), nhl("12:04", 3, "0:00"), nhl("04:50", 4, "0:00"), nhl("00:27", 1, "", True, period="P1", hold="End of 1st Period"), so,
            {**so, "rink": {"clock": {"period": 5, "left": "11:02"}, "game_type": 3}},
            nhl("08:29", state="final", period="Final"), {"home": "ATL", "away": "CHI", "live": {"state": "live", "period": "Q2", "clock": "1:04"}}, None]
    half = {"home": "ATL", "away": "CHI", "live": {"state": "live", "period": "Q2", "clock": "", "hold": "Halftime", "home_score": 44, "away_score": 50}, "plays": []}
    got = _node("""const escapeHtml = (s) => String(s), icon = () => "", tvDelay = () => 0, PBP_ACT = { list: [] }, pbpLegLine = () => "";
      const state = { pbp: { league: "nba" } }, PBP_FOOTBALL = new Set(["nfl"]), liveWords = (sport, g) => ({ plays: g.plays || [], say: null });
      """ + _fn(APP, "scoreShown") + _fn(DET, "pbpArenaPeriod") + DET[DET.index("const PBP_BIG = {"):DET.index("async function pbpBigLock(")] + f"""
      const docs = {json.dumps(docs)}, one = docs.map(pbpOneClock);
      const big = (d) => {{ PBP_BIG.d = d; return /pbp-big-clock">([^<]*)</.exec(pbpBigHTML())[1]; }};
      console.log(JSON.stringify({{ clocks: one.map((d) => d && [d.live.period, d.live.clock]), same: one.map((d, i) => d === docs[i]),
        big: [one[0], one[2], one[3], one[4], one[5], {json.dumps(half)}].map(big) }}));""")
    if got is None:
        return
    assert got["clocks"][:3] == [["P2", "8:29"], ["P3", "12:04"], ["P4", "4:50"]], "the file's own name for overtime: %r" % got["clocks"]
    assert got["same"] == [False, False, False, True, False, False, True, True, True], \
        "a break, a final, another sport and no file are left alone: %r" % got["same"]
    assert got["clocks"][4] == ["P5", ""], "a shootout has no clock: %r" % got["clocks"][4]
    assert got["big"] == ["P2 · 8:29", "OT · 4:50", "End of 1st Period", "SO", "2OT · 11:02", "Halftime"], got["big"]
    page = DET[DET.index("async function renderPbpPage("):]
    assert page.index("d = tvHeld.d;") < page.index("d = pbpOneClock(d);") < page.index("PBP_BIG.d = d;"), "before the page or the second screen reads it"


def test_a_playoffs_second_overtime_keeps_its_clock_when_the_leagues_own_block_is_missing():
    """Whether a P5 is a shootout or a playoff's second overtime is on the league's block, and a page's file can be without one (Nashville at
    Tampa Bay's had none at 02:58:54Z on 30 December 2026). With its clock taken away, a second overtime reads as a shootout everywhere."""
    lv = lambda clock: {"home": "TBL", "away": "NSH", "live": {"state": "live", "period": "P5", "clock": clock, "home_score": 3, "away_score": 3}}
    docs = [lv("11:02"), lv("0:00"), {**lv("5:00"), "rink": {"game_type": 2}}, {**lv("11:02"), "rink": {"game_type": 3}}]
    got = _node(_fn(DET, "pbpOneClock") + _fn(APP, "liveSaid") + f"""
      console.log(JSON.stringify({json.dumps(docs)}.map((d) => liveSaid(pbpOneClock(d).live).join(" ").trim())));""")
    if got is None:
        return
    assert got == ["2OT 11:02", "SO", "SO", "2OT 11:02"], got


def test_overtime_and_the_shootout_go_by_their_names_in_every_place_that_says_the_clock():
    """Nashville at Tampa Bay, 30 December 2026, 02:54:56Z, in its shootout: the Live tab's card and the bar that stays read "P5 0:00", the
    page's chip "P5", over plays that said "OT 0:10", and the score card "Shootout 0:00". Thirteen files of that night carry P5, eleven with a clock
    of 0:00 and two with none: a shootout has none. A P5 with a running clock is the playoffs' second overtime."""
    kick = RINK[RINK.index("live: lv.state === \"live\" && per"):RINK.index("} : null,", RINK.index("live: lv.state === \"live\" && per"))] + "} : null"
    got = _node(_fn(APP, "liveSaid") + _fn(APP, "liveHoldWord") + _fn(DET, "gpClockWord") + """
      const pbpTime = (t) => t || "", L = (period, clock, x) => ({ state: "live", period, clock, ...(x || {}) });
      const kit = (type, left, n, lv) => { const c = { type, left, period: n }, per = n; return ({ """ + kick + """ }).live; };
      console.log(JSON.stringify({
        said: [L("P3", "0:59"), L("P4", "4:50"), L("P5", "0:00"), L("P5", ""), L("P5", "11:02"), L("P6", "3:00"), L("Q4", "0:07.9"), L("Top 9th"), {}].map(liveSaid),
        bar: [L("P5", "0:00"), L("P4", "4:50"), L("P5", "", { hold: "End of SO" }), { state: "final", period: "Final/SO" },
              { state: "final", period: "Final/2OT" }, { state: "final", period: "Final" }].map((lv) => gpClockWord("nhl", lv)),
        kit: [kit("SO", "00:00", 5, L("P5", "")), kit("OT", "04:50", 4, L("P4", "4:44"))] }));""")
    if got is not None:
        assert got["said"] == [["P3", "0:59"], ["OT", "4:50"], ["SO", ""], ["SO", ""], ["2OT", "11:02"], ["3OT", "3:00"], ["Q4", "0:07.9"],
                               ["Top 9th", ""], ["", ""]], got["said"]
        assert got["bar"] == ["SO", "OT 4:50", "End of SO", "Final/SO", "Final/2OT", "Final"], got["bar"]
        assert got["kit"] == [{"period": "P5", "clock": ""}, {"period": "P4", "clock": "4:50"}], "the score card's own clock: %r" % got["kit"]
    # The Live tab's card, the board's live list, its cards (seen, and as a listener hears them) and its strip, the held badge
    # and the Pick of the Day's strip.
    assert len(re.findall(r"(?<!function )liveSaid\(", APP)) == 8, "a place that says a live clock without the one way of saying it"
    row = next(ln for ln in APP.splitlines() if '<div class="status-badge final">' in ln)
    end = _node("console.log(JSON.stringify(['Final', 'Final/SO', 'Final/2OT', '', 'Postponed'].map((period) => { const live = { period }; let badge;"
                + "const escapeHtml = (s) => String(s);" + row + " return badge.replace(/<[^>]+>/g, ''); })));")
    assert end in (None, ["Final", "Final/SO", "Final/2OT", "Final", "Postponed"]), 'the board read "FINAL · FINAL/SO": %r' % end
    assert not re.search(r"escapeHtml\((?:String\()?(?:lv|live)\.(?:period|clock)", APP.replace(row, "")), "the file's own P4 and P5 on a card"
    assert "liveSaid(lv)[0]" in DET[DET.index('<div class="pbp-chip-foot">'):][:90], "the page's chips"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
