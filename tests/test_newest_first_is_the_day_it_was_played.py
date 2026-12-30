"""The Record's "newest first" lists hold the newest picks of every league (29 December 2026).

The NFL's picks are filed by week, and a week's label sorts after every calendar date ("2026-W16" > "2026-12-28"). The
lists that run across leagues were ordered by that label, so from September on they held NFL picks and nothing else. Read
off the live record on 29 December: all sixty of "Settled bets, newest first", all forty of the game reports' picks, all
forty of Over/Under's and the newest fifteen parlays were week 16's; the basketball and hockey graded the night before
were on none of them, the reports' picks under NBA or NHL said nothing at all, and the sign-up page's "last pick we
graded" was an NFL one whatever else had been graded since.

What holds it:
  * the day the game was played decides, on every list and on the pages the Record asks for after it, so the two join;
  * a league with few picks keeps its newest ten on the lists a page cuts to one league;
  * a row filed under a week says its day beside it, and the pages write that day;
  * a row that never had a day stands after every dated one.

    python3 tests/test_newest_first_is_the_day_it_was_played.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import firstlook, ledger, parlayledger          # noqa: E402

REC = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
OWNER = (ROOT / "web" / "js" / "owner.js").read_text(encoding="utf-8")
WEEK = "2026-W16"


def _journal(rows):
    """``rows``: (sport, date it is filed under, day it was played, player), each a settled edge pick, in that order."""
    conn = ledger.connect(":memory:")
    for r in rows:
        sport, date, day, player = r[:4]
        cat = r[4] if len(r) > 4 else "main"
        conn.execute("INSERT INTO bets (sport,date,game_day,player,market,side,line,odds,book,hit_prob,stake_units,"
                     "stake_dollars,status,category,pnl_units) VALUES (?,?,?,?,'reb','OVER',1.5,-110,'FanDuel',0.6,1.0,10.0,"
                     "'won',?,0.91)", (sport, date, day, player, cat))
    conn.commit()
    return conn


def _who(rows):
    return [r["player"] for r in rows]


def _week():
    """Sunday's and Monday's NFL games, and two other leagues' nights before, beside and after them. The football is
    graded last, and Sunday's after Monday's, so the order the rows were written in gives nothing away."""
    out = [("nhl", "2026-12-26", "2026-12-26", f"Skater {i}") for i in range(12)]
    out += [("nba", "2026-12-28", "2026-12-28", f"Guard {i}") for i in range(30)]
    out += [("nba", "2026-12-29", "2026-12-29", "Tonight")]
    out += [("nfl", WEEK, "2026-12-28", f"Monday {i}") for i in range(5)]
    out += [("nfl", WEEK, "2026-12-27", f"Sunday {i}") for i in range(50)]
    return out


def test_the_newest_day_leads_whatever_league_it_was():
    conn = _journal(_week())
    got = ledger.recent_settled(conn, 60)
    who = _who(got)
    assert who[0] == "Tonight", who[:3]
    night = who[1:36]
    assert sorted(night) == sorted([f"Monday {i}" for i in range(5)] + [f"Guard {i}" for i in range(30)]), \
        "the night of the 28th: five NFL picks and thirty NBA ones, before Sunday's fifty"
    assert all(w.startswith("Sunday") for w in who[36:]) and len(who) == 60, who[36:40]
    # …and the page the Record asks for next carries straight on from it, no pick twice and none missed.
    page = ledger.settled_page(conn, offset=0)
    rest = ledger.settled_page(conn, offset=50)
    assert _who(page["rows"]) == who[:50] and _who(rest["rows"])[:10] == who[50:], "the two lists join"
    assert page["total"] == len(set(_who(page["rows"]) + _who(rest["rows"]))) == 98


def test_a_week_filed_row_says_its_day_and_nobody_elses_says_it_twice():
    conn = _journal(_week())
    by = {r["player"]: r for r in ledger.recent_settled(conn, 60)}
    assert by["Monday 1"]["date"] == WEEK and by["Monday 1"]["day"] == "2026-12-28", by["Monday 1"]
    assert "day" not in by["Guard 1"] and by["Guard 1"]["date"] == "2026-12-28", by["Guard 1"]
    assert all("id" not in r for r in by.values()), "the journal's own number stays in the journal"


def test_a_row_without_a_day_stands_after_every_dated_one():
    conn = _journal([("nfl", "2026-W15", None, "No day"), ("nba", "2026-11-02", "2026-11-02", "November")])
    assert _who(ledger.recent_settled(conn, 5)) == ["November", "No day"]
    assert ledger.newest_settled(conn)["player"] == "November"

    # Inside one week too: "2026-W16" sorts above every day of it, so the row with no day stood in for the league's newest.
    week = [("nba", "2026-12-26", "2026-12-26", "Saturday"), ("nfl", WEEK, None, "No day"), ("nfl", WEEK, "2026-12-28", "Monday")]
    conn = _journal(week)
    assert _who(ledger.recent_settled(conn, 5)) == ["Monday", "Saturday", "No day"]
    assert ledger.newest_settled(conn)["player"] == "Monday", "the sign-up page names the pick the Record opens with"
    assert ledger.newest_settled(conn, "nfl")["player"] == "Monday"


def test_a_quiet_league_keeps_its_newest_on_the_lists_a_page_cuts_to_one_league():
    rows = [("cbb", "2026-12-25", "2026-12-25", f"Forward {i}", ledger.REPORT_CATEGORY) for i in range(2)]
    rows += [("nhl", "2026-12-26", "2026-12-26", f"Skater {i}", ledger.REPORT_CATEGORY) for i in range(12)]
    rows += [("nfl", WEEK, "2026-12-28", f"Monday {i}", ledger.REPORT_CATEGORY) for i in range(45)]
    conn = _journal(rows)
    flat = ledger.recent_settled(conn, 40, category=ledger.REPORT_CATEGORY)
    assert {r["sport"] for r in flat} == {"nfl"}, "forty from one night: the other leagues are cut off"
    full = ledger.recent_settled(conn, 40, category=ledger.REPORT_CATEGORY, each=10)
    assert [r["sport"] for r in full] == ["nfl"] * 40 + ["nhl"] * 10 + ["cbb"] * 2, [r["sport"] for r in full]
    assert _who(full)[40:50] == [f"Skater {i}" for i in range(11, 1, -1)], "its newest ten, newest first"
    # The record file asks for them that way, for each of the three lists the page cuts by league.
    src = (ROOT / "engine" / "ledger.py").read_text(encoding="utf-8")
    assert src.count("each=LEAGUE_ROWS)") == 3 and ledger.LEAGUE_ROWS == 10


def test_the_sign_up_page_shows_the_newest_of_every_league_and_its_day():
    conn = _journal(_week())
    assert ledger.newest_settled(conn)["player"] == "Tonight"
    assert firstlook.last_graded(conn)["player"] == "Tonight"
    # When football is the newest, its day is written, not "2026-W16".
    conn = _journal([r for r in _week() if r[3] != "Tonight" and r[0] != "nba"])
    last = firstlook.last_graded(conn)
    assert last["player"] == "Monday 4" and last["date"] == "2026-12-28", last
    assert set(last) == set(firstlook.LAST_FIELDS), last


def test_the_newest_parlays_are_every_leagues_too():
    conn = ledger.connect(":memory:")
    parlayledger.ensure_schema(conn)

    def ticket(sport, date, ts, name):
        cur = conn.execute("INSERT INTO parlays (ts,sport,date,legs_key,parlay_type,n_legs,grade,source,status,assumed_dec,"
                           "pnl_units,notional_units,stake_units) VALUES (?,?,?,?,'two',2,?,'game_two','won',2.5,1.5,1.0,0)",
                           (ts, sport, date, name, name))
        conn.execute("INSERT INTO parlay_legs (parlay_id,leg_no,player,market,side,line,odds,status) VALUES (?,1,?,'reb','OVER',"
                     "1.5,-110,'won')", (cur.lastrowid, name))

    ticket("nba", "2026-12-28", "2026-12-28 17:00:00", "NBA Monday")
    ticket("nfl", WEEK, "2026-12-27 12:00:00", "NFL Sunday")
    ticket("nhl", "2026-12-26", "2026-12-26 18:00:00", "NHL Saturday")
    conn.commit()
    want = ["NBA Monday", "NFL Sunday", "NHL Saturday"]
    assert [t["legs"][0]["player"] for t in parlayledger._recent(conn)] == want
    two = parlayledger.report_twoleg(conn, sources={"two": "game_two"})["two"]
    assert [t["legs"][0]["player"] for t in two["recent"]] == want
    conn.execute("UPDATE parlays SET quoted_dec=NULL")
    assert [t["grade"] if "grade" in t else t["sport"] for t in parlayledger.awaiting_quote(conn)] == want


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 3]


def _node(js):
    node = shutil.which("node")
    if not node:
        print("  SKIP node not installed")
        return None
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def test_the_pages_read_the_day_beside_the_week():
    rows = [{"date": "2026-12-29", "sport": "nba", "player": "Tonight", "status": "won", "pnl_units": 0.5, "market": "reb"},
            {"date": WEEK, "day": "2026-12-28", "sport": "nfl", "player": "Monday", "status": "won", "pnl_units": 0.9, "market": "rec"},
            {"date": "2026-12-28", "sport": "nba", "player": "Guard", "status": "won", "pnl_units": 0.4, "market": "reb"},
            {"date": WEEK, "day": "2026-12-27", "sport": "nfl", "player": "Sunday", "status": "lost", "pnl_units": -1, "market": "rec"},
            {"date": "2026-W15", "sport": "nfl", "player": "No day", "status": "won", "pnl_units": 0.9, "market": "rec"}]
    got = _node(f"""
const TEAM_SIDE_MARKETS = new Set(["moneyline", "spread", "team_total"]);
const formatGameDate = (s) => (/^\\d{{4}}-\\d{{2}}-\\d{{2}}/.test(s) ? "on " + s.slice(5, 10) : "");
{_fn(REC, "recDay")}{_fn(REC, "recRowDay")}{_fn(REC, "recBetKind")}{_fn(REC, "recBetsLocal")}{_fn(OWNER, "skWins")}
const rows = {json.dumps(rows)};
console.log(JSON.stringify({{ since: recBetsLocal(rows, {{ since: "2026-12-28" }}).map((b) => b.player),
  words: rows.map((b) => recDay(recRowDay(b))), wins: skWins({{ recent: rows.slice(1) }}).map((b) => b.player) }}));""")
    if got is None:
        return
    assert got["words"] == ["on 12-29", "on 12-28", "on 12-28", "on 12-27", "NFL week 15"], got["words"]
    assert got["since"][:3] == ["Tonight", "Monday", "Guard"] and "Sunday" not in got["since"], got["since"]
    assert got["wins"] == ["Monday", "Guard"], "the owner's post of a night's wins: that night's football and basketball"
    # Every list the Record draws from these rows writes the day, never the label.
    assert 'escapeHtml(b.date || "")' not in REC and REC.count("recDay(recRowDay(b))") == 6
    assert "rows = (recent || []).filter((b) => recRowDay(b) === date);" in REC, "a tapped day finds its football"


def _run():
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"  ok  {name}")
            n += 1
    print(f"\n{n} tests passed.")


if __name__ == "__main__":
    _run()
