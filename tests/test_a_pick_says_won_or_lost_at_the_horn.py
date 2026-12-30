"""The moment a game ends, each pick on it says won, lost or a push, with the final number.

29 December 2026, Bethune-Cookman 59, Cincinnati 94, final at 00:05Z: every player pick on it turned from its count to
"FINAL, awaiting the overnight settle" beside the number its board had been built with, a team's side and total the
same, though the final box was on the server's disk 47 seconds after the last play and the grading starts on a final
by itself (launch.SETTLE_CLOCK_S). The page now does at the final what the board's build does (livepicks.
assemble_live_picks): the score settles a team's pick, the final lines a player's. A finished game's row carries those
lines for three quarters of an hour (livescore_build._final_box); it had none.
"""

import datetime as dt
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import livescore_build as B                                  # noqa: E402
from engine.sources import espnplays as E                    # noqa: E402

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")

#: The final lines of three men that night, as the box had them.
LINES = [{"player": "Mari Jordan", "team": "BCU", "stats": {"min": 33.0, "pts": 10.0, "reb": 4.0, "ast": 1.0}},
         {"player": "Daniel Johnson", "team": "BCU", "stats": {"min": 25.0, "pts": 6.0, "reb": 1.0, "ast": 2.0}},
         {"player": "Vuk Boskovic", "team": "CIN", "stats": {"min": 21.0, "pts": 9.0, "reb": 3.0, "ast": 2.0}}]


def _node(js):
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _final(players=LINES, home=94, away=59):
    g = {"home": "CIN", "away": "BCU", "live": {"state": "final", "home_score": home, "away_score": away, "period": "Final"}}
    return dict(g, players=players) if players is not None else g


def _pick(player, market, line, side="OVER", status="tracking", current=None):
    return {"player": player, "market": market, "market_label": market, "side": side, "line": line, "odds": -110, "phase": "live",
            "status": status, "current": current, "category": "likely", "stake_units": 1.0, "game": {"home": "CIN", "away": "BCU"}}


def _rows(rows, game):
    i = APP.index("/* Tracker rows with their phase read off the fast scoreboard")
    return _node(f"""const state = {{ sport: "cbb" }}, spoiledG = () => false;
    const _liveAll = {{ at: 1, games: [], finals: [{{ sport: "cbb", g: {json.dumps(game)} }}] }};
    {APP[i:APP.index("function renderLivePicks() {")]}
    console.log(JSON.stringify(liveTrackerRows({json.dumps(rows)})));""")


def test_a_players_pick_is_called_from_his_final_line():
    got = _rows([_pick("Mari Jordan", "pts", 9.5, current=8), _pick("Daniel Johnson", "pts", 7.5), _pick("Vuk Boskovic", "ast", 1.5, "UNDER"),
                 _pick("Vuk Boskovic", "reb", 3), _pick("Daniel Johnson", "reb", 1.5, "UNDER", status="upcoming")], _final())
    assert [(r["phase"], r["status"], r["current"]) for r in got] == [
        ("final", "won_pending", 10), ("final", "lost_pending", 6), ("final", "lost_pending", 2), ("final", "push_pending", 3),
        ("final", "won_pending", 1)], got


def test_a_teams_pick_is_called_from_the_score():
    """A side's number is kept turned about: Cincinnati -28.5 is line 28.5, over; Bethune-Cookman +36.5 is -36.5, over."""
    got = _rows([_pick("CIN", "moneyline", 0), _pick("BCU", "moneyline", 0), _pick("CIN", "spread", 28.5), _pick("CIN", "spread", 35.5),
                 _pick("BCU", "spread", -36.5), _pick("BCU@CIN", "total", 153), _pick("BCU@CIN", "total", 160.5, "UNDER"),
                 _pick("BCU", "team_total", 60.5)], _final(players=None))
    assert [r["status"] for r in got] == ["won_pending", "lost_pending", "won_pending", "lost_pending", "won_pending", "push_pending",
                                          "won_pending", "lost_pending"], got
    assert got[0].get("current") is None, "a moneyline has no count to show"
    tie = _rows([_pick("CIN", "moneyline", 0)], _final(players=None, home=20, away=20))[0]
    assert tie["status"] == "final_pending", "a tied game's moneyline waits for the record"


def test_a_man_in_nobodys_line_waits_and_a_verdict_stands():
    got = _rows([_pick("Jizzle James", "pts", 12.5, current=None), _pick("Mari Jordan", "pts", 12.5, "UNDER", status="busted", current=13)], _final())
    assert got[0]["status"] == "final_pending" and got[1]["status"] == "busted", got
    assert _rows([_pick("Mari Jordan", "pts", 9.5, current=8)], _final(players=None))[0]["status"] == "final_pending", "no lines yet: nobody guesses"


def _panel(rows):
    def fn(name):
        m = re.search(rf"^function {name}\(", APP, re.M)
        return APP[m.start():APP.index("\n}\n", m.start()) + 3]
    return _node(f"""const state = {{ sport: "cbb", view: "live", data: {{ live_picks: {json.dumps(rows)}, live_potd: [], long_shots: [], games: [] }} }};
    const lgCode = (s) => s.toUpperCase(), icon = () => "", iconMark = () => "", american = String, teamName = String, betMark = () => "",
      ridingAttrs = () => "", placedStamp = () => "", plural = (n, w) => n + " " + w + (n === 1 ? "" : "s"), pluralWord = (n, w) => w + (n === 1 ? "" : "s"),
      whenLabel = () => "today", buzzOnSettle = () => {{}}, liveTrackerRows = (r) => r, isWalled = () => false, memberLockHTML = () => "",
      tonightSignals = () => ({{ props: [], sharpBets: [], modelBets: [] }});
    const host = {{ innerHTML: "" }}, document = {{ getElementById: (id) => id === "live-picks" ? host : null }};
    {fn("escapeHtml")} {fn("emptySlate")} {fn("trackerBetText")} {fn("isLikelyBook")} {fn("renderLivePicks")}
    renderLivePicks();
    console.log(JSON.stringify(host.innerHTML.replace(/<[^>]+>/g, " ").replace(/\\s+/g, " ")));""")


def test_the_row_and_the_line_over_the_finished_ones_say_it():
    done = lambda p, status, cur=None, **kw: dict(_pick(p, "pts", 9.5, status=status, current=cur), phase="final", **kw)
    said = _panel([done("Daniel Johnson", "lost_pending", 6), done("Mari Jordan", "won_pending", 10), done("Vuk Boskovic", "won_pending", 12)])
    assert "3 finished: 2 won, 1 lost graded on the Record page" in said, said
    assert said.index("WON finished at 10") < said.index("WON finished at 12") < said.index("LOST finished at 6"), (said, "winners up, losers down")
    assert "overnight" not in said, said
    waits = _panel([done("Jizzle James", "final_pending")])
    assert "1 finished — waiting on the official result graded on the Record page" in waits and "FINAL waiting on the official result" in waits, waits


# --- the lines on the finished game's row ---------------------------------------------------------
def _live_game(state):
    return {"event_id": "401921752", "home": "CIN", "away": "BCU", "home_name": "Cincinnati", "away_name": "Bethune-Cookman", "home_id": "2132",
            "away_id": "2065", "live": {"state": state, "home_score": 94, "away_score": 59, "period": "Final", "clock": "", "start_time": ""}}


def _summary():
    man = lambda name, stats: {"athlete": {"displayName": name, "position": {"abbreviation": "G"}}, "stats": stats}
    return {"plays": [], "header": {"id": "401921752"}, "boxscore": {"teams": [], "players": [
        {"team": {"id": "2065", "abbreviation": "BCU"}, "statistics": [{"names": ["MIN", "PTS", "REB", "AST"], "athletes": [
            man("Mari Jordan", ["33", "10", "4", "1"]), man("Quinton Heady", ["0", "0", "0", "0"]), man("Ray Ray", [])]}]}]}}


def _pass(prev=None):
    games, real = [_live_game("final")], E.fetch_summary
    pbp = Path(tempfile.mkdtemp())
    (pbp / "cbb_401921752.json").write_text(json.dumps({"league": "cbb", "event_id": "401921752", "live": {"state": "live"}}))
    B._carry_box(games, prev)
    E.fetch_summary = lambda lg, eid, ttl=30: _summary()
    try:
        B.attach_plays(games, "cbb", pbp_dir=pbp, prev=prev)
    finally:
        E.fetch_summary = real
    return games[0]


def test_a_finished_games_row_takes_its_final_lines_once_and_for_a_while():
    g = _pass()
    assert [(p["player"], p["stats"]["pts"]) for p in g["players"]] == [("Mari Jordan", 10.0)], "a man who never got on is no lost pick"
    at = g["boxed_at"]
    late = [_live_game("final")]
    B._carry_box(late, {"games": [g]}, now=at + B.FINAL_BOX_S - 1)
    assert late[0]["players"] == g["players"] and late[0]["boxed_at"] == at, "they stay on from pass to pass"
    B._carry_box(late := [_live_game("final")], {"games": [g]}, now=at + B.FINAL_BOX_S)
    assert "players" not in late[0] and late[0]["boxed_at"] == at, "then they go, and the word that they were there stays"
    B._final_box(late[0], g["players"])
    assert "players" not in late[0], "so they are never laid on twice"
    mid = [_live_game("final")]
    B._carry_box(mid, {"games": [dict(_live_game("live"), players=LINES)]})
    assert "players" not in mid[0], "a line from before the end is never a final one"


def test_hockeys_come_with_the_leagues_own_final():
    man = {"playerId": 1, "name": {"default": "N. Suzuki"}, "position": "C", "goals": 0, "assists": 1, "points": 1, "sog": 3, "toi": "19:02"}
    box = {"homeTeam": {"abbrev": "CIN"}, "awayTeam": {"abbrev": "BCU"}, "playerByGameStats": {
        "homeTeam": {"forwards": [man, dict(man, playerId=2, name={"default": "N. Obody"}, assists=0, points=0, sog=0, toi="0:00")], "defense": [], "goalies": []},
        "awayTeam": {"forwards": [], "defense": [], "goalies": []}}}

    def run(state):
        day = {"games": [{"id": 7, "gameType": 2, "gameState": state, "startTimeUTC": "2026-12-30T00:00:00Z",
                          "homeTeam": {"abbrev": "CIN", "score": 4}, "awayTeam": {"abbrev": "BCU", "score": 2}}]}
        g = _live_game("final")
        B.nhl_box_pass([g], Path(tempfile.mkdtemp()), names={}, today=dt.date(2026, 12, 29), fetch_day=lambda d: day,
                       fetch_box=lambda gid, final=False, fresh=False: box)
        return g
    assert "players" not in run("LIVE"), "over on the scoreboard, not yet on the league's: no line is final"
    g = run("OFF")
    assert [(p["player"], p["stats"]["sog"], p["stats"]["points"]) for p in g["players"]] == [("N. Suzuki", 3.0, 1.0)] and g["boxed_at"], g


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for f in fns:
        f()
        print("ok", f.__name__)
    print(f"{len(fns)} tests passed.")
