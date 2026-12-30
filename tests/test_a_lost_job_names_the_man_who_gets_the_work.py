"""The Waivers room says who gets the work when a starter is out, and only where there was work to get.

29 December 2026, the week of most fantasy finals: 19 men were Out and 72 on injured reserve, and the page said "Nobody
at a skill position is ruled out right now." The lists asked an injury row for its `position`; the site's own injury
board writes `pos` (engine/sources/espninjuries.parse_injuries), so nobody ever matched, and every test handed the
lists rows of its own making. These rows come out of the feed's parser. With them read, the lists named Christian
McCaffrey as the next man up behind a third back out since October, so a job has to be a real one, lately lost
(`waivers.JOB`, measured on 2018-2025).

Run directly: `python3 tests/test_a_lost_job_names_the_man_who_gets_the_work.py`
"""
import json
import os
import sqlite3
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import fantasy as FN                       # noqa: E402
from engine import waivers as WV                       # noqa: E402
from engine.sources.espninjuries import parse_injuries  # noqa: E402

CLUB = {"TB": "Tampa Bay Buccaneers", "SF": "San Francisco 49ers", "CIN": "Cincinnati Bengals"}


def _feed(*men):
    """The injuries board's rows, through the feed's own parser."""
    return parse_injuries({"injuries": [{"displayName": CLUB[team], "injuries": [
        {"status": status, "date": "2026-12-29T18:00Z", "athlete": {"displayName": name, "position": {"abbreviation": pos}}}]}
        for name, team, pos, status in men]})


INJ = _feed(("Bucky Irving", "TB", "RB", "Out"), ("Isaac Guerendo", "SF", "RB", "Injured Reserve"),
            ("Samaje Perine", "CIN", "RB", "Questionable"))


def _logs():
    """Sixteen weeks: Irving had most of Tampa Bay's carries until he missed week 16, Guerendo one of San Francisco's."""
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE player_game_logs(sport,season,period,player,team,opponent,position,market,value)")
    def put(name, team, pos, wk, market, v):
        c.execute("INSERT INTO player_game_logs VALUES('nfl',2026,?,?,?,'X',?,?,?)", (f"{wk:03d}", name, team, pos, market, v))
    for wk in range(1, 17):
        for name, team, n in (("Bucky Irving", "TB", 15 if wk < 16 else None), ("Sean Tucker", "TB", 5 if wk < 16 else 16),
                              ("Josh Williams", "TB", 0 if wk < 16 else 4), ("Christian McCaffrey", "SF", 18),
                              ("Isaac Guerendo", "SF", 1 if wk < 5 else None), ("Samaje Perine", "CIN", 6 if wk < 16 else 14),
                              ("Chase Brown", "CIN", 14 if wk < 16 else 6)):
            if n is not None:
                put(name, team, "RB", wk, "carries", n)
                put(name, team, "RB", wk, "fp_ppr", n * 0.6)
    return c


def _board():
    c = _logs()
    everyone = FN.usage_board(c, 2026, limit=10 ** 6)
    return WV.board(everyone[:FN.BOARD_LIMIT], INJ, everyone=everyone, held=FN.jobs(FN._weekly(c, 2026))), everyone


def test_the_feed_s_own_rows_find_the_man_behind():
    b, _ = _board()
    top = b["vacancies"][0]
    assert (top["player"], top["hurt"]) == ("Sean Tucker", "Bucky Irving"), b["vacancies"]
    assert top["why"] == "Bucky Irving is out and had 75% of the carries. This player had 80% last game", top["why"]
    assert [(e["hurt"], e["heirs"][0]["player"]) for e in b["next_up"]] == [("Bucky Irving", "Sean Tucker")], b["next_up"]


def test_a_man_with_no_job_leaves_nobody_one():
    """Guerendo: one carry a game in September, on injured reserve since. McCaffrey is nobody's next man up."""
    b, _ = _board()
    named = [r["player"] for r in b["vacancies"]] + [h["player"] for e in b["next_up"] for h in e["heirs"]]
    assert "Christian McCaffrey" not in named, named
    assert FN.jobs(FN._weekly(_logs(), 2026))[("SF", "isaac guerendo")]["missed"] == 12


def test_a_job_lost_long_ago_is_in_the_next_man_s_own_numbers():
    c = _logs()
    held = FN.jobs(FN._weekly(c, 2026))
    assert held[("TB", "bucky irving")] == {"share": 0.75, "missed": 1}
    held[("TB", "bucky irving")]["missed"] = WV.JOB_MISSED + 1
    everyone = FN.usage_board(c, 2026, limit=10 ** 6)
    assert WV.vacancies(INJ, everyone, held=held) == []
    assert WV.next_up(INJ, everyone, held=held), "the injuries page still says who holds the work"


def test_the_man_behind_need_not_be_a_big_mover():
    """Chicago's back held his share week to week, so the sixty biggest movers never held him."""
    c = _logs()
    everyone = FN.usage_board(c, 2026, limit=10 ** 6)
    short = [u for u in everyone if u["player"] != "Sean Tucker"]
    b = WV.board(short, INJ, everyone=everyone, held=FN.jobs(FN._weekly(c, 2026)))
    assert b["vacancies"][0]["player"] == "Sean Tucker"


def test_a_rise_reads_as_two_shares_and_a_listed_man_says_so():
    b, _ = _board()
    rise = {r["player"]: r for r in b["rising"]}
    assert rise["Samaje Perine"]["why"] == "70% of the carries last game, up from 30% over the four before"
    assert rise["Samaje Perine"]["status"] == "Questionable"
    assert "status" not in rise["Sean Tucker"]
    assert "Bucky Irving" not in rise


def test_the_good_spots_leave_out_the_stars_and_the_hurt():
    usage = [{"player": f"Star {i}", "team": "SF", "position": "RB", "last": 0.7, "season": 0.7, "weeks": 15, "fp_pg": 25 - i * 0.1}
             for i in range(WV.TAKEN["RB"])]
    usage += [{"player": "Sean Tucker", "team": "TB", "position": "RB", "last": 0.8, "season": 0.3, "weeks": 15, "fp_pg": 6.0},
              {"player": "Samaje Perine", "team": "CIN", "position": "RB", "last": 0.6, "season": 0.3, "weeks": 15, "fp_pg": 7.0},
              {"player": "Bucky Irving", "team": "TB", "position": "RB", "last": 0.6, "season": 0.6, "weeks": 15, "fp_pg": 5.0}]
    games = [{"home": "SF", "away": "TB", "home_implied": 28.0, "away_implied": 20.0},
             {"home": "CIN", "away": "X", "home_implied": 30.0, "away_implied": 20.0}]
    got = WV.streamers(usage, games, injuries=INJ, skip=WV.taken(usage))["RB"]
    assert [(r["player"], r.get("status")) for r in got] == [("Samaje Perine", "Questionable"), ("Sean Tucker", None)], got
    assert got[0]["why"] == "60% of the carries last game, on a team expected to score 30.0 points"


def test_the_page_marks_a_listed_man():
    src = open(os.path.join(ROOT, "web", "js", "fantasy.js"), encoding="utf-8").read()
    i, j = src.index("const ffListed"), src.index("/* WHICH WEEK THESE PANELS ARE ABOUT")
    js = """const escapeHtml = (s) => String(s), nflName = (t) => t, pct0Or = (v) => `${Math.round(v * 100)}%`, ffShareBar = () => "";
let got = null; const ffRow = (o) => { got = o; return ""; };
""" + src[i:j] + """
waiverRowHTML({ player: "A", team: "CIN", status: "Questionable", share: 0.6 }); console.log(got.chips);
waiverRowHTML({ player: "B", team: "CIN", share: 0.6 }); console.log("[" + got.chips + "]");"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert out.stdout.split("\n")[0] == '<span class="hd-chip warn">Questionable</span>' and "[]" in out.stdout, out.stdout


def test_a_share_reads_the_same_in_the_words_and_beside_them():
    """"This player had 10% last game" stood beside "11%", the same 0.105 rounded once here and once on the page."""
    app = open(os.path.join(ROOT, "web", "js", "app.js"), encoding="utf-8").read()
    start = app.index("const pct0 = ")
    js = app[start:app.index(";", start) + 1] + "console.log(Array.from({length: 1001}, (_, i) => pct0(i / 1000)).join(' '));"
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-600:]
    ours = [WV._whole(i / 1000) for i in range(1001)]
    apart = [(i / 1000, a, b) for i, (a, b) in enumerate(zip(ours, r.stdout.split())) if a != b]
    assert len(ours) == 1001 and not apart, apart[:5]
    assert WV._whole(0.105) == "11%" and WV._whole(None) == "0%"


def _said(board, taken):
    """The two lists' own words for this file, drawn by the page's own functions."""
    page, app = (open(os.path.join(ROOT, "web", "js", n), encoding="utf-8").read() for n in ("fantasy.js", "app.js"))

    def fn(name, src):
        start = src.index(f"function {name}(")
        return src[start:src.index("\n}\n", start) + 3]
    call = "waiverBoardHTML(d.waivers) + streamerHTML(d.streamers)"
    assert call in page, "the room draws them so"
    js = ("const escapeHtml = (s) => String(s), ffRow = () => '', waiverRowHTML = () => '', panelEmpty = (t) => t, ffPos = (p) => p, "
          "ffListed = () => '', nflName = (t) => t;"
          + fn("pluralWord", app) + fn("plural", app) + fn("waiverBoardHTML", page) + fn("streamerHTML", page)
          + "const d = " + json.dumps({"waivers": board, "streamers": {"RB": [{"player": "Sean Tucker"}], **taken}})
          + f"; console.log(({call}).replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' '));")
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-600:]
    return r.stdout


def test_the_page_says_the_rules_the_lists_were_made_by():
    """"The top 36 backs" and "missed two games" were typed on the page a second time, and stood above lists built before
    either rule: the file says its own rules, and a file with none is given no claim."""
    build = open(os.path.join(ROOT, "fantasy_build.py"), encoding="utf-8").read()
    assert 'skip=waivers.taken(everyone)) | {"taken": waivers.TAKEN}' in build, "said by the build that leaves them out"
    now, was = _said(_board()[0], {"taken": WV.TAKEN}), (WV.TAKEN, WV.JOB_MISSED)
    assert "Good spots this week, stars left out" in now and "and has missed 2 games at most." in now, now
    assert "The top 36 backs, 48 receivers and 12 tight ends by points a game are not listed" in now, now
    try:
        WV.TAKEN, WV.JOB_MISSED = {"RB": 30, "WR": 40, "TE": 10}, 1
        moved = _said(_board()[0], {"taken": WV.TAKEN})
    finally:
        WV.TAKEN, WV.JOB_MISSED = was
    assert "The top 30 backs, 40 receivers and 10 tight ends" in moved and "missed 1 game at most" in moved, moved
    before = _said({k: v for k, v in _board()[0].items() if k != "missed"}, {})
    assert "Good spots this week \u2014 a real share of the work, on a team expected to score " in before, before
    assert "stars" not in before and "has missed" not in before and "undefined" not in before, before


def test_a_list_made_without_the_injury_report_does_not_say_nobody_is_out():
    """With the injury file unread, and for a file saved before this list worked, the page said "No back, receiver or tight
    end with a real share of the work is newly out" (30 December 2026: Bucky Irving and Kyle Monangai were). The words fit
    all three: a list that could not be read, one with nobody on it in the summer, and the older file."""
    import fantasy_build as FB
    usage = [{"player": "Sean Tucker", "team": "TB", "position": "RB", "last": 0.79, "delta": 0.5, "weeks": 9, "metric": "carry share"}]
    quiet = FB._waiver_board(usage, [{"player": "Some Guard", "team": "TB", "pos": "OG", "status": "Out"}], usage, {})
    blind = FB._waiver_board(usage, [], usage, {})
    assert "is newly out." in _said(quiet, {}) and "no injury list in this update" not in _said(quiet, {})
    for board in (blind, {k: v for k, v in quiet.items() if k != "missed"}):
        said = _said(board, {})
        assert "There is no injury list in this update" in said and "newly out" not in said, said
    assert "unreadable" in blind["note"] and not blind["vacancies"] and blind["rising"]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
