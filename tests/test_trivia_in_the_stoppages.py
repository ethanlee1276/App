"""Trivia in the stoppages: a running quiz about the two teams in a live game,
at every break, answered on the game page (docs/IDEAS.md, the live game
list's eleventh; built 2026-10-28, runbook FV; a quiz since 8 December 2026:
"we can't just ask one question, we gotta keep asking questions since it's
supposed too be a pass time. Make sure it's specific too the teams in that
game").

What these hold:

  * a break is read off the game's own file: a timeout or the two-minute
    warning as the last play, the clock run out, the scoreboard holding
    (halftime, the end of a period, a delay), and baseball's middle and end
    of an inning; play on, or a game not live, is no break; and the page's
    copy of the rule (js/detail.js trStop) reads every case the same;
  * every question is about the two teams, off their logs under every
    spelling of a team: who leads either one in a stat, of four across both,
    how many the second man has, who had the biggest game, who leads over
    the last five, which side does more a game, who starred and who won the
    last time they met, each side's record and scoring; a tied top two is
    never asked, a count never reaches zero, and a side too early in its
    season is asked about last season, in words that say so;
  * this game's own box comes first at every break (who leads the game so
    far), keyed by the break, so the numbers asked are the break's own;
  * a break is a quiz: answer one and the next comes back with it, each
    reader at their own pace through the same questions in the same order,
    the room's copy of a question the one everyone answers, none asked twice,
    a score kept for the game, and the game runs out rather than repeat;
  * an answer is once per account, only while a break lasts, only to a
    question the room asked (not a past break's box question, not a
    question kept before the quiz);
  * the endpoint reads the deep file like Call it, answers need an account,
    and the answers go with the account and are named in the policy;
  * and in a browser, a timeout on an NFL game page asks, a tap answers,
    and Next brings the following question.

Run directly: `python3 tests/test_trivia_in_the_stoppages.py`
(the browser check with QB_BROWSER_TESTS=1 and /usr/bin/python3).
"""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine import trivia as TV  # noqa: E402

DETAIL = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "detail.css").read_text(encoding="utf-8")


def _doc(league="nfl", state="live", period="Q2", clock="4:12", hold="", last=None, eid="401", players=None):
    plays = [{"id": "p1", "event": "Pass Reception"}]
    if last:
        plays.append({"id": "p2", "event": last})
    out = {"league": league, "event_id": eid, "home": "CIN", "away": "LAR",
           "live": {"state": state, "period": period, "clock": clock, "hold": hold}, "plays": plays}
    if players is not None:
        out["players"] = players
    return out


CASES = [
    ("timeout", _doc(last="Timeout"), "to:p2"),
    ("official timeout", _doc(last="Official Timeout"), "to:p2"),
    ("two-minute warning", _doc(last="Two-minute warning"), "to:p2"),
    ("clock run out", _doc(clock="0:00"), "brk:Q2"),
    ("halftime", _doc(clock="", hold="Halftime"), "hold:Q2:halftime"),
    ("end of the 3rd", _doc(period="Q3", clock="", hold="End of 3rd"), "hold:Q3:end of 3rd"),
    ("play on", _doc(last="Rush"), None),
    ("not live", _doc(state="final", clock="0:00"), None),
    ("mlb middle", _doc(league="mlb", period="Middle 5th", clock=""), "inn:Middle 5th"),
    ("mlb end", _doc(league="mlb", period="End 7th", clock=""), "inn:End 7th"),
    ("mlb top", _doc(league="mlb", period="Top 6th", clock=""), None),
]


def test_a_break_is_read_off_the_game_s_own_file():
    for name, doc, want in CASES:
        assert TV.stoppage(doc) == want, (name, TV.stoppage(doc))


def _fn(src, name):
    i = src.index(f"function {name}(")
    ends = [src.find(m, i + 10) for m in ("\nfunction ", "\nasync function ", "\nconst ", "\nlet ", "\n/* ", "\nif (")]
    ends = [e for e in ends if e != -1] or [len(src)]
    return src[i:min(ends)]


def test_the_page_reads_every_break_the_same_way():
    node = shutil.which("node")
    if not node:
        print("      (skipped: no node)")
        return
    prog = f"""
      const TR_RUN_OUT = new Set(["0:00", "0.0", "0:00.0", "00:00"]);
      {_fn(DETAIL, "trStop")}
      const cases = {json.dumps([[n, d] for n, d, _w in CASES])};
      console.log(JSON.stringify(cases.map(([n, d]) => trStop(d, d.league) || null)));
    """
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write(prog)
        path = fh.name
    try:
        out = subprocess.run([node, path], capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(path)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [w for _n, _d, w in CASES]


# --- the two teams' history -------------------------------------------------------------------
#: (player, receiving yards a game, catches a game). Gesicki's week-5 game is the season's biggest.
CIN_MEN = (("Ja'Marr Chase", 100, 7), ("Tee Higgins", 70, 5), ("Mike Gesicki", 40, 4), ("Andrei Iosivas", 30, 3),
           ("Chase Brown", 20, 2))
LA_MEN = (("Puka Nacua", 110, 8), ("Davante Adams", 80, 6), ("Tyler Higbee", 30, 3), ("Kyren Williams", 10, 2))
BIG_GAME = ("Mike Gesicki", 5, 130)
#: Opponents week by week; week 3 is the two of them (the logs spell the Rams "LA", the game file "LAR").
CIN_OPP = ("PIT", "BAL", "LA", "CLE", "BAL", "PIT")
LA_OPP = ("SF", "SEA", "CIN", "ARI", "SF", "SEA")
#: The games table: (week, home, away, home score, away score). CIN 4–2, the Rams 3–2–1; week 3 CIN won 27–20 away.
GAMES = ((1, "CIN", "PIT", 24, 17), (2, "CIN", "BAL", 20, 23), (3, "LA", "CIN", 20, 27), (4, "CIN", "CLE", 31, 10),
         (5, "CIN", "BAL", 13, 16), (6, "CIN", "PIT", 28, 21),
         (1, "LA", "SF", 21, 14), (2, "LA", "SEA", 10, 24), (4, "LA", "ARI", 17, 17), (5, "LA", "SF", 30, 3),
         (6, "LA", "SEA", 24, 20))


def _hist(season=2026, cin_games=6, lar_games=6, tie=False):
    h = sqlite3.connect(":memory:")
    h.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT, "
              "team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL)")
    h.execute("CREATE TABLE games (sport TEXT, season INTEGER, period TEXT, game_id TEXT, home TEXT, away TEXT, "
              "home_score REAL, away_score REAL, spread REAL, total REAL, roof TEXT, surface TEXT, temp REAL, "
              "wind REAL, extra TEXT, date TEXT)")
    rows = []

    def add(team, games, men, opps):
        for g in range(games):
            for name, yds, rec in men:
                if name == "Tee Higgins" and tie:
                    yds = 99
                if (name, g + 1) == BIG_GAME[:2]:
                    yds = BIG_GAME[2]
                for market, v in (("rec_yds", yds), ("receptions", rec)):
                    rows.append(("nfl", season, f"{g + 1:03d}", f"{team}-{g + 1:03d}", name, team, opps[g], "WR",
                                 int(team != "LA" or g != 2), market, v))
    add("CIN", cin_games, CIN_MEN, CIN_OPP)
    add("LA", lar_games, LA_MEN, LA_OPP)
    # Last season's, for the fallback.
    for g in range(10):
        for name, per in (("Old Leader", 90), ("Old Two", 50), ("Old Three", 40), ("Old Four", 30)):
            rows.append(("nfl", season - 1, f"{g + 1:03d}", f"old{g}", name, "CIN", "X", "WR", 1, "rec_yds", per))
    h.executemany("INSERT INTO player_game_logs VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    games = {"CIN": cin_games, "LA": lar_games}
    h.executemany("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score) "
                  "VALUES ('nfl', ?, ?, ?, ?, ?, ?, ?)",
                  [(season, f"{wk:03d}", f"g{wk}{hm}", hm, aw, hs, as_) for wk, hm, aw, hs, as_ in GAMES
                   if wk <= min(games.get(t, 99) for t in (hm, aw))])
    return h


def _bank(**kw):
    TV._bank.clear()
    return TV.bank(_hist(**kw), "nfl", "CIN", "LAR", now=1000.0)


def _by(qs):
    return {q["qid"]: q for q in qs}


def _right(q):
    return q["options"][q["answer"]]


def test_the_questions_come_from_both_teams_season_logs():
    qs = {q["text"]: q for q in _bank()}
    cin = qs["Who leads CIN in receiving yards this season?"]
    assert len(cin["options"]) == 4 and _right(cin) == "Ja'Marr Chase", cin
    assert cin["why"] == "Ja'Marr Chase: 600 receiving yards" and "Chase Brown" not in cin["options"]
    assert cin["qid"] == "lead:rec_yds:CIN" and cin["tag"] == "This season" and cin["kind"] == "names"
    lar = qs["Who leads LAR in receiving yards this season?"]
    assert _right(lar) == "Puka Nacua", "the Rams found under the logs' spelling"
    both = qs["Who has the most receiving yards this season of these four?"]
    assert sorted(both["options"]) == ["Davante Adams", "Ja'Marr Chase", "Puka Nacua", "Tee Higgins"]
    assert _right(both) == "Puka Nacua"


def test_every_question_is_about_the_two_teams_in_the_game():
    qs = _bank()
    ids = {q["qid"] for q in qs}
    for want in ("lead:rec_yds:CIN", "lead:receptions:LAR", "howmany:rec_yds:CIN", "best:rec_yds:CIN",
                 "last5:rec_yds:LAR", "most4:receptions", "side:rec_yds", "met:rec_yds", "met:won", "record:CIN",
                 "record:LAR", "scores:CIN", "scores:LAR"):
        assert want in ids, (want, sorted(ids))
    theirs = {n for n, _y, _r in CIN_MEN + LA_MEN}
    for q in qs:
        assert "CIN" in q["text"] or "LAR" in q["text"] or "of these four" in q["text"], q["text"]
        if q["kind"] == "names":
            assert set(q["options"]) <= theirs, (q["qid"], q["options"])
        elif q["kind"] == "sides":
            assert sorted(q["options"]) == ["CIN", "LAR"], q
        assert 0 <= q["answer"] < len(q["options"]) and len(set(q["options"])) == len(q["options"]), q
    assert len(ids) == len(qs), "one question per qid"
    assert [q["qid"] for q in qs] == [q["qid"] for q in _bank()], "the same order every time it is built"


def test_the_harder_questions_say_the_true_thing():
    qs = _by(_bank())
    hm = qs["howmany:rec_yds:CIN"]
    assert hm["text"] == "How many receiving yards does CIN’s Tee Higgins have this season?" and hm["kind"] == "numbers"
    assert _right(hm) == "420" and hm["why"] == "Tee Higgins: 420 receiving yards this season"
    vals = [float(o.replace(",", "")) for o in hm["options"]]
    assert vals == sorted(vals) and min(vals) > 0
    best = qs["best:rec_yds:CIN"]
    assert best["text"] == "Who had the most receiving yards in one game for CIN this season?"
    assert _right(best) == "Mike Gesicki" and best["why"] == "Mike Gesicki: 130 receiving yards against BAL"
    l5 = qs["last5:rec_yds:CIN"]
    assert l5["tag"] == "Last five games" and _right(l5) == "Ja'Marr Chase"
    assert l5["why"] == "Ja'Marr Chase: 500 receiving yards in CIN’s last five"
    side = qs["side:rec_yds"]
    assert side["text"] == "Which side has more receiving yards a game this season, LAR or CIN?"
    assert side["options"] == ["LAR", "CIN"] and _right(side) == "CIN"
    assert side["why"] == "LAR 230.0 a game, CIN 275.0"


def test_their_last_meeting_and_their_records():
    qs = _by(_bank())
    met = qs["met:rec_yds"]
    assert met["text"] == "Who had the most receiving yards the last time LAR and CIN met?"
    assert met["tag"] == "Last time they met" and _right(met) == "Puka Nacua"
    assert met["why"] == "Puka Nacua (LAR): 110 receiving yards, week 3 of 2026"
    won = qs["met:won"]
    assert won["options"] == ["LAR", "CIN"] and _right(won) == "CIN"
    assert won["why"] == "CIN won 27–20, week 3 of 2026"
    rec = qs["record:CIN"]
    assert rec["text"] == "What’s CIN’s record this season?" and _right(rec) == "4–2"
    assert all(sum(map(int, o.split("–"))) == 6 for o in rec["options"]), rec["options"]
    wins = [int(o.split("–")[0]) for o in rec["options"]]
    assert wins == sorted(wins, reverse=True) and len(set(wins)) == 4
    tie = qs["record:LAR"]
    assert _right(tie) == "3–2–1" and all(o.endswith("–1") for o in tie["options"])
    sc = qs["scores:CIN"]
    assert sc["text"] == "How many points a game does CIN score this season?" and _right(sc) == "23.8"
    assert sc["why"] == "CIN: 23.8 points a game this season"


def test_a_number_never_reaches_zero():
    for seed in range(40):
        opts, k = TV._near(3.0, seed)
        assert all(float(o) > 0 for o in opts) and opts[k] == "3", (seed, opts, k)
        opts, k = TV._near(0.4, seed, frac=0.1, places=1)
        assert all(float(o) > 0 for o in opts) and opts[k] == "0.4", (seed, opts, k)
        got = TV._records(0, 5, 0, seed)
        assert got and got[0][got[1]] == "0–5" and all(not o.startswith("-") for o in got[0]), got
        got = TV._records(5, 0, 0, seed)
        assert got and got[0][got[1]] == "5–0" and all("–-" not in o for o in got[0]), got
    assert TV._records(1, 1, 0, 0) is None, "two games give three records: no question"


def test_a_tie_at_the_top_is_never_asked():
    texts = [q["text"] for q in _bank(tie=True)]
    assert "Who leads CIN in receiving yards this season?" in texts, "100 v 99 is no tie"
    TV._bank.clear()
    h = _hist()
    h.execute("UPDATE player_game_logs SET value=100 WHERE player='Tee Higgins' AND season=2026 AND market='rec_yds'")
    texts = [q["text"] for q in TV.bank(h, "nfl", "CIN", "LAR", now=1000.0)]
    assert "Who leads CIN in receiving yards this season?" not in texts


def test_a_young_season_asks_about_last_season_and_says_so():
    qs = {q["text"]: q for q in _bank(cin_games=2, lar_games=2)}
    q = qs["Who led CIN in receiving yards last season?"]
    assert _right(q) == "Old Leader" and q["why"] == "Old Leader: 900 receiving yards" and q["tag"] == "Last season"
    assert not any("this season" in t or "last five" in t for t in qs), "both teams young: nothing about this season"


# --- this game so far -------------------------------------------------------------------------
def _box(nacua=62):
    rows = (("Ja'Marr Chase", "CIN", 45, 3), ("Tee Higgins", "CIN", 30, 2), ("Puka Nacua", "LAR", nacua, 5),
            ("Davante Adams", "LAR", 12, 1), ("Tyler Higbee", "LAR", 8, 1))
    return [{"player": p, "team": t, "position": "WR", "stats": {"rec_yds": y, "receptions": r}}
            for p, t, y, r in rows]


def test_this_game_so_far_comes_first_at_every_break():
    doc = _doc(last="Timeout", players=_box())
    qs = TV.game_questions(doc, "to:p2")
    assert [q["qid"] for q in qs] == ["now:to:p2:rec_yds", "now:to:p2:receptions"], "two at most"
    q = qs[0]
    assert q["text"] == "Who leads this game in receiving yards so far?" and q["tag"] == "This game so far"
    assert _right(q) == "Puka Nacua" and q["why"] == "Puka Nacua (LAR): 62 receiving yards so far"
    assert set(q["options"]) <= {r["player"] for r in _box()}
    # A box with fewer than four men in a stat, or a tie at the top, asks nothing of it.
    thin = [r for r in _box() if r["team"] == "LAR"][:3]
    assert TV.game_questions(_doc(last="Timeout", players=thin), "to:p2") == []
    tied = _box(nacua=45)
    assert [q["qid"] for q in TV.game_questions(_doc(players=tied), "brk:Q2")] == ["now:brk:Q2:receptions"]
    # The stream: this break's box first, then the season's questions.
    TV._bank.clear()
    s = TV.stream(_hist(), doc, "to:p2", now=1000.0)
    assert [x["qid"] for x in s[:2]] == ["now:to:p2:rec_yds", "now:to:p2:receptions"]
    assert [x["qid"] for x in s[2:]] == [x["qid"] for x in TV.bank(_hist(), "nfl", "CIN", "LAR", now=1000.0)]


def test_hockey_reads_its_box_off_the_loop_s_own_file():
    skaters = [{"player": n, "team": t, "position": "C", "stats": {"goals": g, "assists": a, "points": g + a, "sog": s}}
               for n, t, g, a, s in (("Auston Matthews", "TOR", 1, 0, 6), ("William Nylander", "TOR", 0, 1, 3),
                                     ("Brad Marchand", "BOS", 1, 1, 4), ("David Pastrnak", "BOS", 0, 0, 2),
                                     ("Charlie McAvoy", "BOS", 0, 1, 1))]
    goalie = {"player": "Joseph Woll", "team": "TOR", "position": "G", "stats": {"saves": 14, "goals_against": 1}}
    doc = {"league": "nhl", "event_id": "501", "home": "TOR", "away": "BOS",
           "live": {"state": "live", "period": "2nd", "clock": "", "hold": "End of 1st"}, "plays": []}
    with tempfile.TemporaryDirectory() as d:
        box = Path(d) / TV.NHL_BOX_FILE
        box.write_text(json.dumps({"games": [{"away": "NYR", "home": "NJ", "players": skaters[:1]},
                                             {"away": "BOS", "home": "TOR", "players": skaters + [goalie]}]}))
        now = box.stat().st_mtime + 60
        got = TV.with_box(doc, d, now=now)
        assert len(got["players"]) == 6 and "players" not in doc, "the file read, the game's own copy untouched"
        qs = TV.game_questions(got, TV.stoppage(got))
        assert [q["qid"] for q in qs] == ["now:hold:2nd:end of 1st:points", "now:hold:2nd:end of 1st:sog"], qs
        assert qs[1]["text"] == "Who leads this game in shots on goal so far?" and _right(qs[1]) == "Auston Matthews"
        assert "Joseph Woll" not in qs[0]["options"], "a goalie's saves are not a skater's line"
        assert "players" not in TV.with_box(doc, d, now=box.stat().st_mtime + TV.BOX_FRESH_S + 1), "a stale box"
        assert "players" not in TV.with_box(dict(doc, home="MTL"), d, now=now), "another game's box"
        other = dict(doc, league="nba", players=[])
        assert TV.with_box(other, d, now=now) is other, "the other leagues' deep files carry their own box"
    assert TV.with_box(doc, "/nonexistent", now=now) is doc
    src = (ROOT / "server.py").read_text(encoding="utf-8")
    assert 'doc = TV.with_box(doc, WEB / "data")' in src


def test_the_question_cache_keeps_only_the_hour_s_games():
    TV._bank.clear()
    h = _hist()
    TV.bank(h, "nfl", "CIN", "LAR", now=1000.0)
    assert ("nfl", "CIN", "LAR") in TV._bank
    TV.bank(h, "nfl", "LAR", "CIN", now=1000.0 + TV.BANK_TTL_S + 1)
    assert list(TV._bank) == [("nfl", "LAR", "CIN")], "an old game's questions are let go"


# --- asking and answering ---------------------------------------------------------------------
def _acct():
    c = sqlite3.connect(":memory:")
    TV.ensure_tables(c)
    return c


def test_a_break_is_a_quiz_one_question_after_another():
    TV._bank.clear()
    c, h = _acct(), _hist()
    to1 = _doc(last="Timeout", players=_box())
    k1, q1 = TV.ask(c, h, to1, now=1000.0, user_id=1)
    assert k1 == "now:to:p2:rec_yds" and q1["qid"] == k1
    st = TV.state(c, h, 1, to1, now=1000.5)
    assert st["open"]["qkey"] == k1 and "answer" not in st["open"] and st["open"]["tag"] == "This game so far"
    assert st["score"] == {"right": 0, "answered": 0} and st["signed_in"] is True
    # Answer it: the answer, the room's split, the next question and the score come back together.
    code, out = TV.answer(c, h, 1, to1, k1, q1["answer"], now=1001.0)
    assert code == 200 and out["mine"] == out["answer"] == q1["answer"] and out["split"][q1["answer"]] == 1
    assert out["score"] == {"right": 1, "answered": 1}
    nxt = out["next"]
    assert nxt["qkey"] == "now:to:p2:receptions" and "answer" not in nxt and nxt["open"] is True
    # Wrong on the next; the one after is the first of the season's, and the tally keeps up.
    code, out = TV.answer(c, h, 1, to1, nxt["qkey"], (q1["answer"] + 1) % 4, now=1002.0)
    assert code == 200 and out["score"] == {"right": 1, "answered": 2}
    first_season = TV.bank(h, "nfl", "CIN", "LAR", now=1002.0)[0]["qid"]
    assert out["next"]["qkey"] == first_season
    assert TV.state(c, h, 1, to1, now=1003.0)["open"]["qkey"] == first_season, "the page reads the same next one"
    # Another reader starts at the start, with the same question the room was asked.
    st2 = TV.state(c, h, 2, to1, now=1004.0)
    assert st2["open"]["qkey"] == k1 and st2["open"]["options"] == q1["options"]
    code, out2 = TV.answer(c, h, 2, to1, k1, (q1["answer"] + 1) % 4, now=1005.0)
    assert code == 200 and sum(out2["split"]) == 2 and out2["score"] == {"right": 0, "answered": 1}
    # A reader without an account is shown the first question, unanswerable.
    anon = TV.state(c, h, None, to1, now=1006.0)
    assert anon["open"]["qkey"] == k1 and anon["signed_in"] is False and "score" not in anon


def test_the_room_keeps_the_question_it_asked():
    TV._bank.clear()
    c, h = _acct(), _hist()
    to1 = _doc(last="Timeout")
    k1, q1 = TV.ask(c, h, to1, now=1000.0, user_id=1)
    # The night's logs move the numbers; the bank is rebuilt; the room's question is still the one it asked.
    h.execute("UPDATE player_game_logs SET value=value*2 WHERE season=2026")
    TV._bank.clear()
    k2, q2 = TV.ask(c, h, to1, now=5000.0, user_id=2)
    assert k2 == k1 and q2 == q1, "every reader answers the same question with the same answer"


def test_answered_once_only_in_a_break_only_what_the_room_asked():
    TV._bank.clear()
    c, h = _acct(), _hist()
    to1 = _doc(last="Timeout", players=_box())
    k1, q1 = TV.ask(c, h, to1, now=1000.0, user_id=1)
    assert TV.answer(c, h, 1, to1, k1, 9, now=1001.0)[0] == 400
    assert TV.answer(c, h, 1, to1, k1, "x", now=1001.0)[0] == 400
    assert TV.answer(c, h, 1, to1, k1, 0, now=1001.0)[0] == 200
    code, out = TV.answer(c, h, 1, to1, k1, 0, now=1002.0)
    assert code == 409 and out["error"] == "You already answered this one."
    code, out = TV.answer(c, h, 1, to1, "lead:rec_yds:NYJ", 0, now=1002.0)
    assert code == 409 and out["error"] == "That question is over.", "never asked in this room"
    # A question kept before the quiz (keyed by its break, no qid) is over.
    c.execute("INSERT INTO trivia_asked (room, qkey, q, at) VALUES (?, ?, ?, ?)",
              ("nfl_401", "to:p1", json.dumps({"text": "Old?", "options": ["a", "b", "c", "d"], "answer": 0,
                                               "why": "a"}), 900.0))
    assert TV.answer(c, h, 1, to1, "to:p1", 0, now=1003.0)[1]["error"] == "That question is over."
    # Play back on: no answers until the next break, whose box questions are its own.
    on = _doc(last="Rush", players=_box())
    code, out = TV.answer(c, h, 2, on, k1, 0, now=1100.0)
    assert code == 409 and out["error"] == "Play’s back on — more questions at the next break."
    brk = _doc(clock="0:00", players=_box(nacua=90))
    assert TV.answer(c, h, 2, brk, k1, 0, now=1200.0)[1]["error"] == "That question is over.", "the last break's box"
    k3, q3 = TV.ask(c, h, brk, now=1200.0, user_id=2)
    assert k3 == "now:brk:Q2:rec_yds" and q3["why"] == "Puka Nacua (LAR): 90 receiving yards so far"
    # A season question asked at the last break can still be answered at this one.
    season_q = TV.bank(h, "nfl", "CIN", "LAR", now=1200.0)[0]
    TV.ask(c, h, to1, now=1000.0, user_id=99)                    # served at the timeout to someone
    TV._serve(c, "nfl_401", season_q, 1000.0)
    assert TV.answer(c, h, 2, brk, season_q["qid"], 0, now=1201.0)[0] == 200


def test_out_of_a_break_the_last_break_s_own_question_shows_with_its_answer():
    TV._bank.clear()
    c, h = _acct(), _hist()
    to1 = _doc(last="Timeout", players=_box())
    k1, q1 = TV.ask(c, h, to1, now=1000.0, user_id=1)
    _code, out = TV.answer(c, h, 1, to1, k1, q1["answer"], now=1001.0)
    k2 = out["next"]["qkey"]                                    # this game's catches, first asked at 1001
    _code, out = TV.answer(c, h, 1, to1, k2, 0, now=1002.0)
    assert not out["next"]["qkey"].startswith("now:"), "then a season question, first asked at 1002"
    on = _doc(last="Rush", players=_box())
    st = TV.state(c, h, 3, on, now=1100.0)
    assert st["open"] is None and st["last"]["qkey"] == k2, "never a season question a reader may yet be asked"
    assert st["last"]["answer"] is not None and st["last"]["at"] == 1001.0 and st["last"]["open"] is False
    assert st["score"] == {"right": 0, "answered": 0}
    st1 = TV.state(c, h, 1, on, now=1100.0)
    assert st1["score"] == {"right": 1, "answered": 2}, "a reader's score stays on the card between breaks"
    # A game whose breaks asked only season questions shows nothing once play is on.
    TV._bank.clear()
    c2 = _acct()
    TV.ask(c2, h, _doc(last="Timeout"), now=1000.0, user_id=1)
    assert TV.state(c2, h, 1, _doc(last="Rush"), now=1100.0)["last"] is None


def test_a_two_way_question_splits_two_ways():
    TV._bank.clear()
    c, h = _acct(), _hist()
    to1 = _doc(last="Timeout")
    side = _by(TV.bank(h, "nfl", "CIN", "LAR", now=1000.0))["side:rec_yds"]
    TV._serve(c, "nfl_401", side, 1000.0)
    code, out = TV.answer(c, h, 1, to1, "side:rec_yds", 1, now=1001.0)
    assert code == 200 and out["split"] == [0, 1] and out["options"] == ["LAR", "CIN"]
    assert TV.answer(c, h, 2, to1, "side:rec_yds", 2, now=1002.0)[0] == 400, "two sides, no third"


def test_a_game_runs_out_of_questions_rather_than_repeat_one():
    TV._bank.clear()
    c, h = _acct(), _hist()
    doc = _doc(last="Timeout", players=_box())
    n = len(TV.stream(h, doc, "to:p2", now=1000.0))
    seen = []
    k, q = TV.ask(c, h, doc, now=1000.0, user_id=1)
    while k is not None:
        assert k not in seen, k
        seen.append(k)
        code, out = TV.answer(c, h, 1, doc, k, q["answer"], now=1000.0 + len(seen))
        assert code == 200, out
        k, q = (out["next"]["qkey"], TV._asked(c, "nfl_401", out["next"]["qkey"])[0]) if out["next"] else (None, None)
    assert len(seen) == n > 20, (len(seen), n)
    assert out["score"] == {"right": n, "answered": n}
    st = TV.state(c, h, 1, doc, now=2000.0)
    assert st["open"] is None and st["done"] is True
    assert TV.ask(c, h, doc, now=2000.0, user_id=1) == (None, None)
    # The next break brings this game's box again, then nothing more.
    brk = _doc(clock="0:00", players=_box(nacua=90))
    k, _q = TV.ask(c, h, brk, now=2100.0, user_id=1)
    assert k == "now:brk:Q2:rec_yds"


def test_answers_and_questions_are_swept_after_three_days():
    TV._bank.clear()
    c, h = _acct(), _hist()
    k, _q = TV.ask(c, h, _doc(last="Timeout"), now=1000.0, user_id=1)
    TV.answer(c, h, 1, _doc(last="Timeout"), k, 0, now=1000.0)
    TV.prune(c, now=1000.0 + TV.KEEP_S + 1)
    assert c.execute("SELECT COUNT(*) FROM trivia_asked").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM trivia_answers").fetchone()[0] == 0


def test_today_s_question_is_four_names_never_a_number_or_a_side():
    import engine.trivia as T
    keep = T.bank
    try:
        T.bank = lambda *a, **k: [q for q in keep(*a, **k) if q["kind"] != "names"]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "live_nfl.json").write_text(json.dumps({"games": [{"home": "CIN", "away": "LAR"}]}))
            TV._bank.clear()
            assert T.daily(_acct(), _hist(), "2026-12-08", d, now=1000.0) is None
            T.bank = keep
            TV._bank.clear()
            q = T.daily(_acct(), _hist(), "2026-12-08", d, now=1000.0)
            assert q and q["kind"] == "names" and len(q["options"]) == 4 and q["game"] == "LAR @ CIN"
    finally:
        T.bank = keep


# --- the endpoint, the policy, the account ----------------------------------------------------
def test_the_endpoint_reads_the_game_like_call_it_and_answers_need_an_account():
    import server
    from engine import accounts as AC
    from engine import db as DB
    TV._bank.clear()
    keep, real, keep_db = server.WEB, DB.connect, AC.DB_PATH
    with tempfile.TemporaryDirectory() as d:
        server.WEB = Path(d)
        AC.DB_PATH = Path(d) / "accounts.db"
        (Path(d) / "data" / "pbp").mkdir(parents=True)
        doc = _doc(last="Timeout", players=_box())
        doc.pop("league")
        (Path(d) / "data" / "pbp" / "nfl_401.json").write_text(json.dumps(doc))
        DB.connect = lambda *a, **k: _hist()
        out = {}
        h = object.__new__(server.Handler)
        h._send = lambda code, body, kind=".json", headers=None: out.update(code=code, body=json.loads(body))
        h._account = lambda conn: None
        try:
            for bad in ("nfl2/401", "nfl/../x", "nfl/40a", "nfl/", "nfl/123456789012345", "soccer/1", "nfl/402"):
                h._trivia(bad)
                assert out["code"] == 404, bad
            h._trivia("nfl/401")
            assert out["code"] == 200 and out["body"]["open"]["qkey"] == "now:to:p2:rec_yds", out
            assert "answer" not in out["body"]["open"] and out["body"]["signed_in"] is False
            h._trivia("nfl/401", {"qkey": "now:to:p2:rec_yds", "pick": 0})
            assert out["code"] == 401, "an answer needs an account"
            h._account = lambda conn: {"id": 7}
            h._trivia("nfl/401")
            assert out["body"]["score"] == {"right": 0, "answered": 0}
            q = out["body"]["open"]
            right = q["options"].index("Puka Nacua")
            h._trivia("nfl/401", {"qkey": q["qkey"], "pick": right})
            assert out["code"] == 200 and out["body"]["answer"] == right, out
            assert out["body"]["next"]["qkey"] == "now:to:p2:receptions" and out["body"]["score"]["right"] == 1
            assert out["body"].get("karma", {}).get("got") == 5, "a right answer pays"
        finally:
            server.WEB, DB.connect, AC.DB_PATH = keep, real, keep_db
    src = (ROOT / "server.py").read_text(encoding="utf-8")
    assert 'if parsed.path.startswith("/api/trivia/"):\n            return self._trivia(' in src
    assert 'or parsed.path.startswith("/api/trivia/")' in src, "a POST body is read for it"
    assert 'str(body.get("qkey") or "")[:80]' in src, "room for the longest question key"
    longest = max((q["qid"] for q in TV.bank(_hist(), "nfl", "CIN", "LAR", now=1000.0)), key=len)
    assert len("now:hold:Q2:" + "x" * 24 + ":total_bases") <= 80 and len(longest) <= 80


def test_the_answers_go_with_the_account_and_the_policy_names_them():
    acc = (ROOT / "engine" / "accounts.py").read_text(encoding="utf-8")
    gone = acc[acc.index("def delete_user("):acc.index("def export_user(")]
    assert '"trivia_answers"' in gone
    assert 'out["trivia_answers"] = rows' in acc[acc.index("def export_user("):]
    privacy = (ROOT / "web" / "privacy.html").read_text(encoding="utf-8")
    assert "<code>trivia_answers</code>" in privacy and "<code>trivia_asked</code>" in privacy


def test_the_card_rides_with_call_it_asks_only_in_a_break_and_keeps_going():
    ci = _fn(DETAIL, "pbpCallItHTML")
    assert "return `${pbpTriviaHTML(d, league)}<div class=\"card ci-card\"" in ci
    tr = _fn(DETAIL, "pbpTriviaHTML")
    assert "if (stop !== _tr.stop || (stop && Date.now() - _tr.at > 8000)) { _tr.stop = stop; trFetch(key); }" in tr
    body = _fn(DETAIL, "trBodyHTML")
    for part in ("escapeHtml(name)", "escapeHtml(q.text)", "escapeHtml(q.why)", "escapeHtml(q.tag)",
                 "Make a free account to answer", 'data-tr-next="1">Next question</button>',
                 "right this game", "That’s every question we have for this game. Well played."):
        assert part in body, part
    assert re.search(r"const TR_NEXT_MS = \d{4,5};", DETAIL), "the next question comes by itself after a while"
    adv = _fn(DETAIL, "trAdvance")
    assert "if (_tr.v && _tr.next && _tr.stop) _tr.v.open = _tr.next;" in adv and "trFetch(key)" in adv
    assert "_tr.timer = setTimeout(() => trAdvance(key), TR_NEXT_MS);" in DETAIL
    for sel in (".tr-tag {", ".pbp-rail-head .tr-tally {", ".tr-next {"):
        assert sel in CSS, sel


def test_play_back_on_holds_the_next_question_for_the_next_break():
    node = shutil.which("node")
    if not node:
        print("      (skipped: no node)")
        return
    q2 = {"qkey": "side:rec_yds", "text": "Which side?", "options": ["LAR", "CIN"], "mine": None, "open": True}
    res = {"qkey": "lead:rec_yds:CIN", "text": "Who leads CIN?", "options": ["A", "B", "C", "D"], "mine": 0,
           "answer": 1, "why": "B: 600", "split": [1, 2, 0, 0], "open": True, "tag": "This season"}
    prog = f"""
      const escapeHtml = (x) => String(x), escapeAttr = (x) => String(x);
      let fetched = 0, painted = 0;
      const trPaint = () => {{ painted++; }}, trFetch = () => {{ fetched++; }};
      const _tr = {{ key: "nfl/401", at: 0, v: null, note: "", stop: "", result: null, next: null, timer: 0 }};
      {_fn(DETAIL, "trBodyHTML")}
      {_fn(DETAIL, "trAdvance")}
      const out = {{}};
      const v = {{ signed_in: true, open: {json.dumps(res)}, last: null, score: {{ right: 0, answered: 1 }} }};
      Object.assign(_tr, {{ v, result: {json.dumps(res)}, next: {json.dumps(q2)}, stop: "to:p2" }});
      out.inBreak = trBodyHTML(v);
      _tr.stop = "";
      out.playOn = trBodyHTML(v);
      trAdvance("nfl/401");
      out.afterOpen = _tr.v.open ? _tr.v.open.qkey : null;
      Object.assign(_tr, {{ v: {{ signed_in: true, open: null, last: null }}, result: {json.dumps(res)},
                            next: {json.dumps(q2)}, stop: "brk:Q2" }});
      trAdvance("nfl/401");
      out.inBreakOpen = _tr.v.open ? _tr.v.open.qkey : null;
      out.fetched = fetched;
      console.log(JSON.stringify(out));
    """
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write(prog)
        path = fh.name
    try:
        run = subprocess.run([node, path], capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(path)
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout)
    assert 'data-tr-next="1">Next question</button>' in out["inBreak"], out["inBreak"]
    assert "data-tr-next" not in out["playOn"] and "Play’s back on — more questions at the next break." in out["playOn"]
    assert out["afterOpen"] is None, "play on: the answered question put away, the next one not opened"
    assert out["inBreakOpen"] == "side:rec_yds" and out["fetched"] == 2


# --- in a browser (opt-in) --------------------------------------------------------------------
def test_in_a_browser_a_timeout_asks_a_tap_answers_and_next_asks_again():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    live = {"state": "live", "period": "Q2", "clock": "4:12", "away_score": 7, "home_score": 3}
    plays = [{"kind": "football", "id": "p1", "period": 2, "clock": "4:20", "team": "LAR", "event": "Rush",
              "yards": 4, "away_score": 7, "home_score": 3},
             {"kind": "football", "id": "p2", "period": 2, "clock": "4:12", "team": "CIN", "event": "Timeout",
              "yards": 0, "away_score": 7, "home_score": 3}]
    pbp = {"league": "nfl", "event_id": "401", "home": "CIN", "away": "LAR", "generated_at": "2026-10-25T17:00:00Z",
           "live": live, "plays": plays, "drives": []}
    q1 = {"qkey": "lead:rec_yds:CIN", "text": "Who leads CIN in receiving yards this season?", "tag": "This season",
          "options": ["Tee Higgins", "Ja'Marr Chase", "Mike Gesicki", "Andrei Iosivas"], "mine": None, "open": True}
    q2 = {"qkey": "side:rec_yds", "text": "Which side has more receiving yards a game this season, LAR or CIN?",
          "tag": "This season", "options": ["LAR", "CIN"], "mine": None, "open": True}
    answered = dict(q1, mine=0, answer=1, why="Ja'Marr Chase: 600 receiving yards", split=[3, 9, 0, 0],
                    next=q2, score={"right": 0, "answered": 1})
    me = {"signed_in": True, "email": "you@example.com", "profile": {"handle": "fan0"}}
    posted = []
    room = {"open": q1, "score": {"right": 0, "answered": 0}}

    def trivia(route):
        if route.request.method == "POST":
            posted.append(json.loads(route.request.post_data or "{}"))
            room.update(open=q2, score=answered["score"])
            body = answered
        else:
            body = {"signed_in": True, "open": room["open"], "last": None, "score": room["score"]}
        route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            b = pw.chromium.launch(**kw)
            try:
                p = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                  service_workers="block").new_page()
                errs = []
                p.on("pageerror", lambda e: errs.append(str(e)))
                p.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                p.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                mk = lambda body: (lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(body)))  # noqa: E731
                p.route("**/data/pbp/nfl_401.json*", mk(pbp))
                p.route("**/api/account/me*", mk(me))
                p.route("**/api/trivia/**", trivia)
                p.route("**/api/chat/room*", mk({"room": "nfl_401", "messages": [], "votes": {"home": 0, "away": 0}}))
                p.goto(f"http://127.0.0.1:{port}/index.html?sport=nfl#pbp/nfl/401", wait_until="load")
                p.wait_for_selector(".tr-card:not([hidden]) [data-tr-pick]", timeout=20000)
                card = " ".join(p.inner_text(".tr-card").split())
                assert "Who leads CIN in receiving yards this season?" in card and "Ja'Marr Chase" in card, card
                assert p.inner_text(".tr-card .tr-tag") == "This season"
                p.click(".tr-card [data-tr-pick='0']")
                p.wait_for_selector(".tr-card .tr-opt.is-right", timeout=10000)
                card = " ".join(p.inner_text(".tr-card").split())
                assert "Not this time — Ja'Marr Chase: 600 receiving yards · 12 answered" in card, card
                assert "75%" in card and "25%" in card and "0 of 1 right this game" in card, card
                assert posted == [{"qkey": "lead:rec_yds:CIN", "pick": 0}], posted
                assert p.query_selector(".tr-card .tr-opt.is-wrong .tr-name").inner_text() == "Tee Higgins"
                # Next: the following question, two sides to choose from, ready for a tap.
                p.click(".tr-card [data-tr-next]")
                p.wait_for_selector(".tr-card [data-tr-pick][data-tr-q='side:rec_yds']", timeout=10000)
                card = " ".join(p.inner_text(".tr-card").split())
                assert "Which side has more receiving yards a game this season, LAR or CIN?" in card, card
                assert len(p.query_selector_all(".tr-card [data-tr-pick]")) == 2
                assert not p.query_selector(".tr-card .tr-opt.is-right") and "0 of 1 right this game" in card
                assert not errs, errs
            finally:
                b.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as exc:                                    # noqa: BLE001
            import traceback
            fails += 1
            print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=4)
    print(f"\n{len(tests) - fails} tests passed." if not fails else f"\n{fails} failed.")
    sys.exit(1 if fails else 0)
