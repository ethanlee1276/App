"""Fantasy stops giving advice nobody can take: trades after the deadline, a lineup after the season.

30 December 2026, two days before most leagues' finals. Only a Sleeper league hands over its trade deadline, so an ESPN
or a Yahoo league was still shown trades to send, and "Trade idea with ..." on its to-do list, in Week 17 and Week 18;
and from the end of Week 18 to September the desk would have gone on saying "Your week: what to do now". The last week
the clubs have played (`usage_through_week`) says where the season stands; no clock is read.

Run directly: `python3 tests/test_fantasy_knows_the_season_is_ending.py`
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import fantasy_todo as TD                          # noqa: E402

PAGE = open(os.path.join(ROOT, "web", "js", "fantasy.js"), encoding="utf-8").read()
TRADE = [{"with": "Team D", "give": ["C"], "get": ["D"], "my_gain": 1.4, "their_gain": 0.8}]


def _fn(name):
    i = PAGE.index(f"function {name}(")
    return PAGE[i:PAGE.index("\n}\n", i) + 3]


def _node(js):
    got = subprocess.run(["node", "-e", "const escapeHtml = (s) => String(s);\n" + js], capture_output=True, text=True, timeout=60)
    assert got.returncode == 0, got.stderr[-800:]
    return json.loads(got.stdout)


def _kinds(week):
    return [t["kind"] for t in TD.build(lineup={"starters": [{"player": "A"}]}, trades=TRADE, week=week)]


def test_no_trade_is_on_the_list_once_the_playoffs_begin():
    assert "trade" in _kinds(10) and "trade" in _kinds(TD.LAST_TRADE_WEEK)
    for week in (15, 16, 17, 18):
        assert "trade" not in _kinds(week), week


def test_week_18_says_whom_the_list_is_for_and_after_it_there_is_no_list():
    first = TD.build(lineup={"starters": [{"player": "A"}]}, week=18)[0]
    assert first["title"] == "Most leagues finished in Week 17" and "rest their best players" in first["detail"]
    assert "season" not in _kinds(17), "Week 17 is most leagues' final: say nothing of the kind"
    after = TD.build(lineup={"starters": [{"player": "A"}]}, trades=TRADE, week=19)
    assert [t["title"] for t in after] == ["The fantasy season is over"], after


def test_the_season_stands_where_the_games_say_it_does():
    got = _node(_fn("ffPhase") + "console.log(JSON.stringify([1, 13, 14, 16, 17, 18, 22, null].map((w) => ffPhase({usage_through_week: w}))));")
    assert got == ["", "", "late", "late", "last", "over", "over", ""], got


def test_each_room_says_it_where_it_matters():
    js = _fn("ffPhase") + _fn("ffPhaseHTML") + """
const at = (w, room) => ffPhaseHTML({ usage_through_week: w }, room);
console.log(JSON.stringify([at(12, "trade"), at(16, "trade"), at(18, "trade"), at(16, "waivers"), at(17, "waivers"), at(18, "waivers"), at(18, "usage")]));"""
    none, late, over, wk17, wk18, wire, usage = _node(js)
    assert none == wk17 == "", "a season in play needs no word"
    assert "stopped trading" in late and "nobody to trade for" in over
    assert "finished in Week 17" in wk18 and "nobody to pick up" in wire and "start again in September" in usage
    for room in ("trade", "waivers", "usage"):
        assert f'ffPhaseHTML(d, "{room}")' in PAGE, room


def test_an_espn_or_yahoo_league_is_told_to_check_and_nobody_trades_after_the_final():
    js = _fn("ffTradesHTML") + f"""
const say = (platform, week, sum) => ffTradesHTML({{ platform, week, trades: sum ? [] : {json.dumps(TRADE)}, trade_summary: sum || {{}} }});
console.log(JSON.stringify([say("espn", 9), say("espn", 17), say("yahoo", 16), say(undefined, 17), say("espn", 18), say(undefined, 17, {{closed_after_week: 11}})]));"""
    early, espn, yahoo, sleeper, done, closed = _node(js)
    check = "Most leagues stop trading before their playoffs"
    assert check not in early and check in espn and check in yahoo
    assert check not in sleeper, "Sleeper's own deadline is read: a league still open is open"
    assert "you send" not in done and "Most leagues have finished" in done
    assert "Week 11" in closed


def test_after_the_season_the_desk_keeps_how_it_went_and_nothing_to_do():
    body = _fn("renderLeagueDesk") if "function renderLeagueDesk(" in PAGE else ""
    over = body[body.index('if (ffPhase(_ffData) === "over") {'):]
    over = over[:over.index("return;")]
    assert "ffSeasonOverHTML(d) + ffStandingsHTML(d)" in over and "W.season(host" in over
    for gone in ("W.todo", "ffLineupHTML", "W.pickups", "ffTradesHTML", "ffH2HHTML"):
        assert gone not in over, gone
    html = _node(_fn("ffSeasonOverHTML") + 'console.log(JSON.stringify(ffSeasonOverHTML({ league: "Ours" })));')
    assert "The fantasy season is over." in html and "<b>Ours</b> went is below" in html


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
