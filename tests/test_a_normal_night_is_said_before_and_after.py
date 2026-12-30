"""A normal night is said before the games and after them (30 December 2026).

The owner's parlays lost 72, 54 and 56 units on the three nights to 28 December, and nothing on the site said beforehand
that about 7 in 10 of them lose on a normal night. What these hold:

  * how many of a night's parlays should land is their own chances added up, and the range is wider where parlays share
    a bet, since those land and miss together (engine/nightrange);
  * the Record's calendar carries it on each day with parlays, beside the day's parts and never one of them, counted
    over the very parlays the parts count, and a failure there costs the sentence, not the calendar;
  * the Record says it after the games in the same words after a good night as after a bad one: no range for a day still
    being played, no verdict while more than 1 in 20 of the night is ungraded, nothing at all from an older file;
  * an opened day says what sank it and what carried it, a bet each, and never names a college player for a miss;
  * the Parlays page says it before the games by the very same sum, over what is posted and nothing else, however many
    parlays a game has, and a visitor's page holds none of it;
  * Ask can say whether the last night was a normal one, from the same numbers.

    python3 tests/test_a_normal_night_is_said_before_and_after.py
"""
from __future__ import annotations

import contextlib
import io
import json
import math
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import askbot, gate, ledger as L, nightrange as N, parlayledger as PL  # noqa: E402

_JS = {k: (ROOT / "web" / "js" / f"{k}.js").read_text(encoding="utf-8") for k in ("app", "record", "settled", "bestparlays")}

_BET = ("INSERT OR IGNORE INTO bets (ts, sport, date, game_day, player, market, side, line, odds, hit_prob, grade, stake_units, "
        "stake_dollars, status, category, pnl_units) VALUES ('t',?,?,?,?,'points','OVER',?,-110,0.6,'',?,0,?,?,?)")


def _parlay(conn, status, legs, *, sport="nba", day="2026-12-01", date=None, chance=0.3, source="game_three",
            at_start=1, bets=True):
    """One parlay of ``legs`` (player, line, our chance), and its legs' paper rows (one a leg, however many parlays are
    on it), whose game day is its calendar day."""
    n = conn.execute("SELECT COUNT(*) FROM parlays").fetchone()[0]
    pnl = {"won": 2.5, "lost": -1.0}.get(status)
    cur = conn.execute("INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, grade, source, status, "
                       "pnl_units, notional_units, at_start, assumed_dec, modeled_joint) "
                       "VALUES ('2026-11-28T09:00:00',?,?,?,'same_game',?,'BOS@NYK',?,?,?,1.0,?,3.5,?)",
                       (sport, date or day, f"k{n}", len(legs), source, status, pnl, at_start, chance))
    for i, (player, line, p) in enumerate(legs, start=1):
        conn.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, p_final, status) "
                     "VALUES (?,?,?,'BOS','points','OVER',?,?,?)", (cur.lastrowid, i, player, line, p, status))
        if bets:
            conn.execute(_BET, (sport, date or day, day, player, line, 0.1, "won", PL.PARLAY_LEG_CATEGORY, 0.09))


def _journal():
    """1 December: three report picks, and 24 parlays (22 of a game's own, 2 SGPX), 12 of them on one player; 6 landed.
    2 December: 3 parlays. An NFL night filed under its week; a parlay of a set that was replaced before the start."""
    conn = L.connect(":memory:")
    PL.ensure_schema(conn)
    for player, status in (("A", "won"), ("B", "won"), ("C", "lost")):
        conn.execute(_BET, ("nba", "2026-12-01", "2026-12-01", player, 20.5, 0.1, status, "report",
                            0.0909 if status == "won" else -0.1))
    for i in range(24):
        first = ("Tatum", 26.5, 0.6) if i < 12 else (f"One {i}", 26.5, 0.6)
        _parlay(conn, "won" if i % 4 == 0 else "lost", [first, (f"Two {i}", 8.5, 0.7), (f"Three {i}", 4.5, 0.7)],
                source="sgpx_props" if i > 21 else "game_three")
    for i, status in enumerate(("won", "lost", "lost")):
        _parlay(conn, status, [(f"Late {i}", 20.5, 0.5)], day="2026-12-02", chance=(0.08, 0.4, 0.5)[i])
    _parlay(conn, "lost", [("Kelce", 60.5, 0.6)], sport="nfl", date="2026-W14", day="2026-12-06")
    _parlay(conn, "open", [("Hill", 60.5, 0.6)], sport="nfl", date="2026-W14", day="2026-12-06")
    _parlay(conn, "won", [("Earlier", 60.5, 0.6)], at_start=0)
    conn.commit()
    return conn


def _hand(chances, shared=()):
    """The range by hand: ``shared`` is (how many pairs, one pair's chance of both, the product of their own)."""
    spread = sum(c * (1 - c) for c in chances) + 2 * sum(n * (both - apart) for n, both, apart in shared)
    half = 1.2816 * 1.2 * math.sqrt(spread)
    said = sum(chances)
    return max(0, math.floor(said - half + 0.5)), min(len(chances), math.floor(said + half + 0.5))


def test_the_range_is_wider_where_parlays_share_a_bet():
    alone = [(0.3, [(f"a{i}", 0.6), (f"b{i}", 0.7), (f"c{i}", 0.7)]) for i in range(24)]
    got = N.span(alone)
    assert (got["n"], got["said"]) == (24, 7.2) and (got["lo"], got["hi"]) == _hand([0.3] * 24) == (4, 11), got
    # Twelve of them on one player at 60%: each of the 66 pairs lands together 0.3 x 0.3 / 0.6 of the time.
    one = [(0.3, [("Tatum" if i < 12 else f"a{i}", 0.6), (f"b{i}", 0.7), (f"c{i}", 0.7)]) for i in range(24)]
    got = N.span(one)
    assert (got["lo"], got["hi"]) == _hand([0.3] * 24, [(66, 0.15, 0.09)]) == (2, 13), got
    # Two parlays on the same three bets (0.3 x 0.3 over their 0.294 is 0.306) never land together more than either lands.
    twice = N.sums([(0.3, [("a", 0.6), ("b", 0.7), ("c", 0.7)])] * 2)
    assert abs(twice[1] - (2 * 0.21 + 2 * (0.3 - 0.09))) < 1e-9, twice
    # A leg with no chance of its own takes its parlay's, spread evenly; the sum still sees the bet is shared.
    bare = N.span([(c, [(b, None) for b, _ in bets]) for c, bets in one])
    assert (bare["lo"], bare["hi"]) == _hand([0.3] * 24, [(66, 0.09 / 0.3 ** (1 / 3), 0.09)]) == (2, 12), bare
    # Few parlays: what we expected, and no range that would read "0 to 6".
    assert N.span(alone[:19]) == {"n": 19, "said": 5.7}, N.span(alone[:19])
    # Two leagues share no bet: their sums add up to the night's.
    a, b = N.sums(one[:10]), N.sums([(c, [(("nhl", x), p) for x, p in bets]) for c, bets in one[10:]])
    both = N.sums(one[:10] + [(c, [(("nhl", x), p) for x, p in bets]) for c, bets in one[10:]])
    assert all(abs(x + y - z) < 1e-9 for x, y, z in zip(a, b, both)), (a, b, both)


def test_each_day_says_what_its_parlays_should_have_landed():
    cal = L.report_calendar(_journal())
    days = {d["date"]: d for d in cal["all"]["days"]}
    one = days["2026-12-01"]
    # the day itself is what it was: its picks and its parlays, each counted once, and the parts that add up to it
    assert (one["n"], one["w"], one["l"], one["day_u"]) == (27, 8, 19, round(0.0818 + 6 * 2.5 - 18, 2)), one
    assert set(one["parts"]) == {"picks", "parlays", "sgpx"}, one["parts"]
    assert one["parts"]["parlays"] == {"n": 22, "w": 6, "l": 16, "u": -1.0} and one["parts"]["sgpx"]["n"] == 2, one
    night = one["night"]
    assert (night["n"], night["w"]) == (24, 6) == tuple(sum(one["parts"][k][x] for k in ("parlays", "sgpx")) for x in "nw")
    assert night["said"] == 7.2 and (night["lo"], night["hi"]) == (2, 13), night
    assert "open" not in night, "nothing of that night waits to be graded"
    two = days["2026-12-02"]["night"]
    assert two == {"n": 3, "w": 1, "said": 0.98, "long": 0.08}, "a short night has no range, and its longest shot"
    assert {d["date"]: d["night"] for d in cal["nba"]["days"]}["2026-12-01"] == night, "each league's own"
    # The one still to be graded sits on its Sunday, as the graded ones do, not on the day it was filed.
    assert days["2026-12-06"]["night"] == {"n": 1, "w": 0, "open": 1, "said": 0.3, "long": 0.0}, days["2026-12-06"]
    assert "2026-11-28" not in days


def test_the_longest_shot_that_landed_had_every_leg_played():
    """On 29 November a parlay of three at 3 in 100 landed on two, its third man out: that was no 3 in 100 shot."""
    conn = _journal()
    _parlay(conn, "won", [("Bo", 0.5, 0.3), ("Al", 0.5, 0.3), ("Sat out", 0.5, 0.35)], day="2026-12-02", chance=0.031)
    conn.execute("UPDATE parlays SET legs_won=2, legs_void=1 WHERE modeled_joint=0.031")
    night = {d["date"]: d for d in L.report_calendar(conn)["all"]["days"]}["2026-12-02"]["night"]
    assert (night["n"], night["w"], night["said"]) == (4, 2, 1.01), "it counts with the others, landed and said"
    assert night["long"] == 0.08, night
    conn.execute("UPDATE parlays SET legs_won=3, legs_void=0 WHERE modeled_joint=0.031")
    assert {d["date"]: d for d in L.report_calendar(conn)["all"]["days"]}["2026-12-02"]["night"]["long"] == 0.031


def test_a_failure_costs_the_sentence_and_not_the_calendar():
    conn, whole = _journal(), L.report_calendar(_journal())
    old, said = N.sums, io.StringIO()
    N.sums = lambda tickets: 1 / 0
    try:
        with contextlib.redirect_stdout(said):
            got = L.report_calendar(conn)
    finally:
        N.sums = old
    bare = json.loads(json.dumps(whole))
    for scope in bare.values():
        for d in scope["days"]:
            d.pop("night", None)
    assert json.loads(json.dumps(got)) == bare, "the calendar as it was"
    assert "what a normal night is not worked out" in said.getvalue(), said.getvalue()


def _js(src, *names):
    """The named functions and constants of a page file, as they are written there."""
    out = []
    for name in names:
        at = re.search(rf"^(?:async )?(?:function|const) {name}\b", _JS[src], re.M)
        assert at, f"{src}.js has no {name}"
        block = _JS[src][at.start():_JS[src].index("\n", at.start())].endswith("{")
        stop = "\n}\n" if block else ";\n"
        end = _JS[src].index(stop, at.start()) + len(stop)
        out.append(_JS[src][at.start():end])
    return "".join(out)


def _page(expr, **given):
    """``expr`` on the page's own functions, in node, or None where it is not installed. Only the drawings are stood in."""
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    js = """const state = { sport: "nba" }, icon = (n) => `[${n}]`, escapeAttr = (x) => escapeHtml(x), MINUS = "\u2212";
      const teamMark = (t) => `[mark ${t}]`, playerAvatar = (who) => `[face ${who}]`, teamsForSport = () => ({}), _marketWords = {};
      const teamNameIn = (sport, code) => ({ HAW: "Hawaii" })[code] || code;
      """ + _js("app", "escapeHtml", "pluralWord", "plural", "etToday", "toneOf", "marketWord", "RES_GAME_MARKETS") \
        + _JS["settled"].split("//: What the leg's man did")[0] \
        + _js("settled", "settledFaceHTML") + _js("record", "recNightWaits", "recNightWords", "recNightHeld",
                                                  "REC_NIGHTS_SHOWN", "recNightStrip", "recCalBooks", "recLastDayHTML",
                                                  "recDayBets", "recBetSaid", "recDaySankHTML") \
        + "".join(f"const {k} = {json.dumps(v)};\n" for k, v in given.items()) + f"console.log(JSON.stringify({expr}));"
    return _run(js)


def _run(js):
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


def _parlays(expr, today="2026-12-29", sport="nhl", **given):
    """``expr`` on the Parlays page's whole file in node, on ``today`` in the East, or None where node is not installed."""
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    return _run(f"""const state = {{ sport: "{sport}" }}, etToday = () => "{today}", MINUS = "-", window = {{}};
      const place = {{ innerHTML: "" }}, document = {{ getElementById: (id) => (id === "bestparlays-body" ? place : null) }};
      const memberLockHTML = (title, sub) => `<lock>${{title}}. ${{sub}}</lock>`;
      """ + _js("app", "escapeHtml", "pluralWord", "plural", "zonedInstant", "gameStartMs", "etInstant", "SPORT_LABEL", "sportLabel")
      + _JS["bestparlays"] + "".join(f"const {k} = {json.dumps(v)};\n" for k, v in given.items())
      + f"console.log(JSON.stringify({expr}));")


def _text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace(" .", ".").strip()


def _day(date, n, w, said=None, lo=None, hi=None, **more):
    night = dict({"n": n, "w": w, "said": said, "lo": lo, "hi": hi}, **more)
    return {"date": date, "day_u": 1.0, "n": n, "w": w, "l": n - w,
            "night": {k: v for k, v in night.items() if v is not None}}


BAD, GOOD = _day("2026-12-28", 160, 25, 45.72, 29, 62), _day("2026-12-13", 261, 114, 77.53, 57, 98)
AFTER = "2026-12-29T14:00:00Z"


def test_the_record_says_a_bad_night_and_a_good_one_in_the_same_words():
    top = "[days, last, waits, some, bare].map((d) => recLastDayHTML({}, null, { days: [d] }, Date.parse(d.now)))"
    case = lambda d, now: dict(d, now=now)                                                     # noqa: E731
    got = _page(top, days=case(BAD, AFTER), last=case(GOOD, "2026-12-14T14:00:00Z"),
                # 14 of 174 still to be graded: more than 1 in 20, so what it was is kept back; 8 of 168 is not.
                waits=case(_day("2026-12-28", 160, 25, 45.72, 29, 62, open=14), AFTER),
                some=case(_day("2026-12-28", 160, 25, 45.72, 29, 62, open=8), AFTER),
                bare=case({"date": "2026-12-28", "day_u": 1.0, "n": 9, "w": 5, "l": 4}, AFTER))
    if got is None:
        return
    said = [re.findall(r'<p class="rn-said">(.*?)</p>', x) for x in got]
    assert said[0] == ['25 of 160 parlays landed. We had said about 46, and a normal night lands 29 to 62. '
                       '<b class="neg">Fewer than a normal night.</b>'], said[0]
    assert said[1] == ['114 of 261 parlays landed. We had said about 78, and a normal night lands 57 to 98. '
                       '<b class="pos">More than a normal night.</b> Do not expect it tonight.'], said[1]
    assert said[2] == ["25 of 160 parlays landed so far. 14 are still to be graded."], said[2]
    assert said[3] == [said[0][0] + " 8 are still to be graded."], said[3]
    assert said[4] == [] and "rn-" not in got[4], "a file from before this has no night, and draws nothing"


def test_a_day_still_being_played_has_no_range():
    got = _page("[recLastDayHTML({}, null, { days: [day] }, Date.parse(tonight)), recNightWords(day, false, Date.parse(tonight)), "
                "recNightWords(day, false, Date.parse(after)), recNightWords(short, true, Date.parse(after)), "
                "recNightWords(at, false, Date.parse(after)), recNightWords(good, false, Date.parse(after))]",
                day=BAD, tonight="2026-12-29T03:30:00Z", after=AFTER, good=GOOD,         # 10:30 PM on the 28th in the East
                short=_day("2026-12-24", 11, 4, 2.6), at=_day("2026-12-20", 160, 29, 45.72, 29, 62))
    if got is None:
        return
    assert "<h3>Today so far<" in got[0] and "rn-said" not in got[0], got[0]
    assert got[1] == "25 of 160 parlays landed so far.", got[1]
    assert "Fewer than a normal night." in got[2], got[2]
    assert got[3] == "4 of 11 parlays landed. We had said about 3.", "under 20 parlays: what we said, and no range"
    assert got[4].endswith('lands 29 to 62. <b class="">A normal night.</b>'), "the edge of the range is inside it"
    assert got[5].endswith("More than a normal night.</b>"), "opened later, it says nothing about tonight"


def test_the_last_nights_are_drawn_and_counted_from_the_file():
    days = [_day(f"2026-12-{i:02d}", 100, w, 30.2, 20, 40) for i, w in enumerate([30] * 11 + [19, 41, 41, 20], start=1)]
    days += [_day("2026-12-16", 12, 1, 3.1), _day("2026-12-17", 100, 1, 30.2, 20, 40, open=30), _day("2026-12-18", 100, 1, 30.2, 20, 40)]
    got = _page("[recNightStrip(days, Date.parse(now)), recNightStrip(days.slice(0, 4), Date.parse(now)), recNightStrip(undefined, Date.parse(now)),"
                " recNightStrip(days.slice(0, 6), Date.parse(now))]", days=days, now="2026-12-18T22:00:00Z")
    if got is None:
        return
    # fifteen nights count: not the short one, not the one still half ungraded, not today
    assert "It has held on 12 of 15: 1 was worse, 2 were better." in _text(got[0]), _text(got[0])
    label = re.search(r'aria-label="([^"]*)"', got[0]).group(1)
    assert label == "The last 14 nights of 20 parlays or more, December 2 to December 15: 11 normal, 1 worse, 2 better.", label
    marks = re.findall(r'<span class="(\w*)" style="--lo:([\d.]+)%;--hi:([\d.]+)%;--said:([\d.]+)%;--w:([\d.]+)%">', got[0])
    assert [m[0] for m in marks] == [""] * 10 + ["neg", "pos", "pos", ""], marks
    assert marks[10][1:] == ("48.8", "97.6", "73.7", "46.3"), "19 of 100 against 20 to 40, the tallest dot 41 at the top"
    assert got[1] == got[2] == "", "four nights are no picture"
    assert "It has held on all 6." in _text(got[3]), _text(got[3])


def _leg(player, status, market="points", side="OVER", line=20.5, **more):
    return dict({"player": player, "market": market, "side": side, "line": line, "status": status, "team": "BOS"}, **more)


def _ticket(status, *legs, sport="nba", chance=0.3):
    return {"sport": sport, "status": status, "chance": chance, "legs": list(legs)}


def test_an_opened_day_says_what_sank_it_and_what_carried_it():
    one = _leg("Marc", "lost", "assists", "UNDER", 0.5, actual=1)                        # on 3, the only miss on 2
    often = _leg("Seldom Alone", "lost", line=9.5, actual=4)                             # on 4, the only miss on 1
    up, out = _leg("Bo", "won", "pass_yds", line=174.5, actual=314, market_label="Passing Yards"), _leg("Sat Out", "void", line=1.5)
    kid = _leg("Young Man", "lost", "anytime_td", line=0.5, team="HAW", actual=0)
    tix = [_ticket("lost", one, up), _ticket("lost", one, up), _ticket("lost", one, often), _ticket("lost", often, up),
           _ticket("lost", often, kid), _ticket("lost", often, _leg("Other", "lost")),
           _ticket("lost", kid, _leg("Fine", "won"), sport="cfb"), _ticket("lost", kid, _leg("Good", "won"), sport="cfb"),
           _ticket("won", up, out), _ticket("won", up, out), _ticket("lost", _leg("Marc", "lost", "assists", "UNDER", 0.5), sport="nhl")]
    got = _page("[recDaySankHTML(tix), recDaySankHTML(better), recDaySankHTML(apart)]", tix=tix,
                better=[dict(t, chance=0.05) for t in tix], apart=[_ticket("lost", _leg("Alone", "lost"))])
    if got is None:
        return
    heads = lambda html: re.findall(r'<h4 class="rc-h4">(.*?)</h4>', html)                      # noqa: E731
    assert heads(got[0]) == ["What sank it", "What carried it"], "two landed where 3.3 were expected: what sank it leads"
    assert heads(got[1]) == ["What carried it", "What sank it"], "two where 0.55 were expected: what carried it leads"
    rows = [_text(x).replace("\u00a0", " ") for x in re.findall(r"<li .*?</li>", got[0], re.S)]
    assert rows == ["[face Marc] Marc under 0.5 assists On 3 parlays, the only miss on 2. Had 1. [cross]",
                    # a college player who missed is his team and the bet, under the team's mark
                    "[mark HAW] Hawaii, a player to score a touchdown On 2 parlays, the only miss on 2. [cross]",
                    "[face Seldom Alone] Seldom Alone over 9.5 points On 4 parlays, the only miss on 1. Had 4. [cross]",
                    # carried by a bet that won, not by the man who sat out of the same two
                    "[face Bo] Bo over 174.5 passing yards On 5 parlays, 2 landed. Had 314. [check]"], rows
    assert "Young Man" not in got[0] and "Sat Out" not in got[0], got[0]
    assert _text(got[0]).endswith("One night says nothing about the next."), _text(got[0])
    assert got[2] == "", "no bet stood on two of them"
    body = _JS["record"][_JS["record"].index("function recCalDayBodyHTML("):]
    assert "tix.length > REC_DAY_OPEN_MAX ? recDaySankHTML(tix)" in body[:body.index("\n}\n")], "a day of a few shows them all anyway"


def test_a_day_still_opens_where_the_drawings_of_a_settled_ticket_did_not_arrive():
    """js/settled.js comes beside the Record's own file and never holds it back (app.js ROOM_WITH): a day opened after it was
    lost on a bad connection shows its parlays plainly, as it did before, not "Loading" for good."""
    tix = [dict(_ticket("lost", _leg("Marc", "lost"), _leg(f"P{i}", "won")), part="parlays", kind="game_two", pnl_units=-1) for i in range(9)]
    given = (f"const tix = {json.dumps(tix)}, MINUS = '-', recLg = (x) => x, recCalU = String, tlUnits = String, gpKindWord = (k) => k,"
             " recShowFirst = (l) => l.join(''), icon = () => '', escapeAttr = String, recCalBook = () => ({ tap: 'picks and parlays' });\n"
             + _js("app", "escapeHtml", "toneOf") + _js("record", "REC_DAY_OPEN_MAX", "recCalDayBodyHTML", "recDayBets", "recBetSaid",
                                                        "recDaySankHTML", "gpSettledTicketHTML"))
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return
    got = _run(given + "console.log(JSON.stringify(recCalDayBodyHTML([], 'report', tix)));")
    assert got.count('class="rl-row lost"') == 9 and "What sank it" not in got, got[:300]


def test_a_day_that_could_not_be_fetched_is_never_called_an_empty_one():
    """Opened on a lost connection, a day whose own line says 25 of 160 landed read "No settled picks or parlays on this day" under it.
    It says what happened, with a way to ask again; what the page already holds of the day is still listed, and a day that
    was answered with nothing still says so."""
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return
    given = ("const MINUS = '-', icon = () => '', _recCalScope = 'all', _lastGood = new Map(), recCalU = String, recCalBig = () => 0,"
             " recCalPartsHTML = () => '', recCalBook = () => ({ tap: 'picks and parlays' }), recRowDay = (b) => b.date;\n"
             "let _recCalDay = null; const host = { innerHTML: '' }, document = { getElementById: () => host, querySelectorAll: () => [], querySelector: () => null };\n"
             + _js("app", "escapeHtml", "pluralWord", "plural", "etToday", "toneOf", "panelEmpty", "outageHTML") + _js("record", "recNightWaits", "recNightWords", "recCalDayOpen"))
    drawn = {"the page's own": _js("record", "recCalDayBodyHTML"), "a list": "const recCalDayBodyHTML = (rows) => `${rows.length} listed`;\n"}
    day = dict(_day("2026-12-28", 160, 25, 45.7, 29, 62), day_u=-57.16, w=91, l=225, n=316)

    def opened(answer, held=(), body="the page's own"):
        html = _run(given + drawn[body] + f"const fetch = async () => {answer}, day = {json.dumps(day)}, held = {json.dumps(list(held))};\n"
                    "recCalDayOpen(day.date, [day], held, 'report').then(() => console.log(JSON.stringify(host.innerHTML)));")
        return html, _text(html)
    for lost in ("{ throw new Error('no connection'); }", "({ ok: false, status: 502 })"):
        html, words = opened(lost)
        assert "25 of 160 parlays landed" in words and "Couldn’t load this day’s picks and parlays" in words, words
        assert "No settled" not in words and "data-retry" in html, words
        html, words = opened(lost, [{"date": day["date"]}, {"date": "2026-12-27"}], "a list")
        assert "1 listed" in words and "could not be fetched" in words and "data-retry" not in html, words
    assert "No settled picks or parlays on this day" in opened("({ ok: true, json: async () => ({ rows: [], tickets: [] }) })")[1]


def test_the_page_and_the_record_make_the_same_sum():
    rng, tickets = random.Random(30), []
    for _ in range(60):
        bets = rng.sample(range(40), rng.choice((2, 2, 3, 3, 4)))
        tickets.append([round(rng.uniform(0.04, 0.55), 4), [[f"b{b}", None if rng.random() < 0.1 else round(0.45 + b / 100, 4)] for b in bets]])
    few = tickets[:12]
    got = _parlays("[bpNightSpan(all), bpNightSpan(few), bpNightSpan(all.slice(0, 20))]", all=tickets, few=few)
    if got is None:
        return
    for page, record in zip(got, (N.span(tickets), N.span(few), N.span(tickets[:20]))):
        assert abs(page.pop("said") - record.pop("said")) < 0.0051 and page == record, (page, record)
    assert "lo" not in got[1] and got[0]["hi"] - got[0]["lo"] > 10, got
    # …and it is the shared bets that make it: the same sixty with no bet in common stray less.
    apart = N.span([(c, [((i, b), p) for b, p in bets]) for i, (c, bets) in enumerate(tickets)])
    assert apart["hi"] - apart["lo"] < got[0]["hi"] - got[0]["lo"], (apart, got[0])


def _legs(*names, day="2026-12-29"):
    return [{"player": n, "market": "shots", "side": "OVER", "line": 1.5, "p": 0.6, "game_date": day} for n in names]


def _board(games, slots=(), kick="2026-12-30T00:00:00Z", day="2026-12-29"):
    """A member's board: ``games`` is each game's parlays by kind, ({"twos": 3, "scorers": 1}, posted or not)."""
    out = []
    for i, (kinds, posted) in enumerate(games):
        x = {"away": f"A{i}", "home": f"H{i}", "date": day, "kickoff": kick, **({"posted_at": "2026-12-29T22:00:00Z"} if posted else {})}
        for k, n in kinds.items():
            x[k] = [{"joint": 0.3, "legs": _legs(*(f"{i} {k} {j} {q}" for q in range(3 if k == "threes" else 2)), day=day)} for j in range(n)]
        out.append(x)
    return {"sport": "nhl", "date": day, "games": [], "game_parlays": {"games": out, "ranked": {}}, "sgpx": {"slots": list(slots)}}


def test_the_parlays_page_says_it_of_what_is_posted_and_nothing_else():
    said = "boards.map((d) => bpNightHTML(d))"
    seven, one = {"threes": 3, "twos": 3, "scorers": 1}, {"twos": 1}
    cross = {"joint": 0.2, "starts_at": "2026-12-30T00:00:00Z", "legs": _legs("0 twos 0 0", "1 twos 0 0")}
    slot = {"day": True, "posted_at": "2026-12-29T22:00:00Z", "props2": [cross], "tds": []}
    got = _parlays(said, boards=[
        _board([(seven, True)] * 4), _board([(seven, True), (seven, True), (seven, False)]), _board([(seven, True), (one, True)]),
        # one parlay in the day's list and again in its window's: once, as the Record counts it
        _board([(seven, True)], [slot, dict(slot, day=False)]), _board([({"twos": 3, "scorers": 1}, True)]),
        _board([(seven, True)] * 3, kick="2026-12-29T18:00:00Z"), _board([(seven, True)], day="2026-12-31"),
        _board([(seven, True)], day="2026-12-28"), _board([(dict(seven, twos=0), True)], [dict(slot, props2=[dict(cross, joint=None)] * 1)]),
        {"games": [], "game_parlays": {"games": []}}])
    if got is None:
        return
    got = [_text(x) for x in got]
    wide = N.span([(0.3, [(j, None)]) for j in range(28)])
    assert got[0] == (f"We have posted 28 NHL parlays for tonight. On a normal night {wide['lo']} to {wide['hi']} of them land. "
                      "Most lose, on good nights too."), got[0]
    assert got[1] == "We have posted 14 NHL parlays for tonight. On a normal night about 4 of them land.", "the third game has not posted"
    assert got[2] == "We have posted 8 NHL parlays for tonight. On a normal night about 2 of them land.", "a game of seven and a game of one"
    assert got[3].startswith("We have posted 8 NHL parlays"), got[3]
    assert got[4] == "", "four parlays say nothing"
    assert got[5].startswith("We have posted 21 NHL parlays for today. On a normal day ") and got[5].endswith("on good days too."), got[5]
    assert got[6] == "We have posted 7 NHL parlays for Thursday. On a normal day about 2 of them land.", got[6]
    assert got[7] == got[8] == got[9] == "", "a day that is over, a parlay with no chance of its own, an empty board"
    text = _JS["bestparlays"]
    assert text.count("${bpNightHTML(d)}${body}") == 1 and "bpNightHTML(d)" not in text[:text.index("async function renderBestParlays")].split(
        "function bpNightHTML(d)")[0], "over the tabs, once"


def test_a_visitors_parlays_page_holds_no_number_of_a_members():
    board = _board([({"threes": 3, "twos": 3, "scorers": 1}, True)] * 6)
    public = gate.redact(board, "nhl.json")
    got = _parlays("(state.data = d, renderBestParlays(), [place.innerHTML, bpNightHTML(d)])", d=dict(public))
    if got is None:
        return
    assert got[0].startswith("<lock>The best parlays are for members") and not re.search(r"\d|We have posted", got[0]), got[0]
    assert got[1] == "", "nothing of it in the file a visitor is sent either"
    # …and were a member's half ever left in, the lock still comes first.
    whole = _parlays("(state.data = d, renderBestParlays(), place.innerHTML)", d=dict(board, locked=public["locked"]))
    assert whole == got[0], whole


def test_ask_can_say_whether_last_night_was_a_normal_one():
    days = [{"date": "2026-12-27", "night": {"n": 90, "w": 26, "said": 28.4, "lo": 18, "hi": 39}},
            {"date": "2026-12-28", "night": {"n": 160, "w": 25, "said": 45.68, "lo": 29, "hi": 62}},
            # tonight, as the engine writes it: a number for the ones graded so far, and the rest still open
            {"date": "2026-12-29", "night": {"n": 40, "w": 5, "said": 11.9, "lo": 7, "hi": 17, "open": 62}}]
    few = [{"date": "2026-12-28", "night": {"n": 11, "w": 1, "said": 3.2}}]
    record = {"overall": {"settled": 9}, "report_calendar": {"all": {"days": days}, "nfl": {"days": few}, "nba": {"days": days[:1]}}}
    of = lambda sport="", rec=record, day="2026-12-29": askbot.record_facts(rec, sport, day).get("last_night_of_parlays_all_graded")   # noqa: E731
    assert of() == {"date": "2026-12-28", "parlays": 160, "landed": 25, "our_chances_said_about": 46,
                    "a_normal_night_lands": "29 to 62", "it_was": "fewer than a normal night"}, "not the night still being played"
    assert of("nba")["it_was"] == "a normal night" and of("nfl") == {"date": "2026-12-28", "parlays": 11, "landed": 1, "our_chances_said_about": 3}
    assert of(day="2026-12-30")["date"] == "2026-12-28", "the morning after, with 62 of it still open, it is not told either"
    days[-1]["night"].pop("open")
    assert of()["date"] == "2026-12-28", "an evening whose first games are all graded and whose late ones have not begun is not over"
    assert of(day="2026-12-30") == {"date": "2026-12-29", "parlays": 40, "landed": 5, "our_chances_said_about": 12,
                                    "a_normal_night_lands": "7 to 17", "it_was": "fewer than a normal night"}, "and when it is, it is"
    assert of("cbb") is None and of(rec={"overall": {"settled": 9}, "report_calendar": {"all": {"days": [{"date": "2026-12-28"}]}}}) is None
    said = askbot.SITE_GUIDE[askbot.SITE_GUIDE.index("- The Record page"):askbot.SITE_GUIDE.index("- Zeno:")]
    assert "whether the last night's parlays were a normal night" in said and "one night says nothing about the next" in said, said


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
