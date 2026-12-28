"""The Report picks calendar carries its parlays (8 December 2026).

Ethan, with a screenshot of the Record page's Report picks calendar ("Units by day, every pick our game reports posted,
0.1 unit each"): "Also make sure the units from the sgp and sgpx are being put on the calander too, not just the
specific picks". The calendar drew the report book alone: each game's parlays and the SGPX tickets kept their own
tables under it, because one ticket at a unit outweighs ten tenth-unit picks. What these hold:

  * a ticket sits on the day of its last game (its legs' paper rows' game day), so an NFL ticket filed under its week
    is on its Monday or its Sunday, and one with no leg rows on the day it was journaled;
  * each day's cell is its picks and its tickets, each counted once, a ticket at its own units, and the day says what
    each part added (picks, game parlays, SGPX), so a ticket's unit is never hidden in a day of picks; a day with
    tickets alone is on it too, and each league's scope has its own;
  * a tapped day lists its tickets beside its picks, from the same endpoint, each as the Record's parlay cards draw
    their newest tickets, and the day's summary groups them by league and kind.

    python3 tests/test_the_report_calendar_carries_its_parlays.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from engine import ledger as L, parlayledger as PL  # noqa: E402
from _app import app_js  # noqa: E402  (app.js and the rooms it loads on first use)

APP = app_js()
SERVER = (ROOT / "server.py").read_text(encoding="utf-8")

_INS = ("INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, odds, hit_prob, grade, stake_units, "
        "stake_dollars, status, category, pnl_units) VALUES ('t',?,?,?,?,?,?,?,?,0.6,'',?,0,?,?,?)")


def _pick(conn, player, status, *, sport="nba", day="2026-12-01", cat="report", stake=0.1, date=None):
    pnl = round(stake * 100 / 110, 4) if status == "won" else -stake
    conn.execute(_INS, (sport, date or day, day, player, "points", "OVER", 20.5, -110, stake, status, cat, pnl))


def _ticket(conn, source, status, legs, *, sport="nba", date="2026-12-01", ts="2026-12-01T12:00:00", pnl=None,
            game="BOS@NYK"):
    n = conn.execute("SELECT COUNT(*) FROM parlays").fetchone()[0]
    pnl = (2.5 if status == "won" else -1.0) if pnl is None else pnl
    cur = conn.execute("INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, grade, source, status, "
                       "pnl_units, notional_units, at_start, assumed_dec, modeled_joint) "
                       "VALUES (?,?,?,?,'same_game',?,?,?,?,?,1.0,1,3.5,0.3)",
                       (ts, sport, date, f"k{n}", len(legs), game, source, status, pnl))
    for i, (player, day, st) in enumerate(legs, start=1):
        conn.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, status, actual) "
                     "VALUES (?,?,?,?,?,?,?,?,?)", (cur.lastrowid, i, player, "BOS", "points", "OVER", 20.5, st, 25))
        if day:
            _pick(conn, player, st, sport=sport, day=day, cat=PL.PARLAY_LEG_CATEGORY, date=date)


def _journal():
    conn = L.connect(":memory:")
    PL.ensure_schema(conn)
    # 1 December: three report picks (2-1) and a game parlay that won, an SGPX ticket that lost.
    _pick(conn, "A", "won")
    _pick(conn, "B", "won")
    _pick(conn, "C", "lost")
    _ticket(conn, "game_three", "won", [("Tatum", "2026-12-01", "won"), ("Brown", "2026-12-01", "won")])
    _ticket(conn, "sgpx_props", "lost", [("Brunson", "2026-12-01", "won"), ("Jokic", "2026-12-01", "lost")],
            game="SGPX BOS@NYK, DEN@LAL")
    # 2 December: a ticket and no pick.
    _ticket(conn, "game_two", "won", [("Banchero", "2026-12-02", "won")], date="2026-12-02", pnl=1.6,
            ts="2026-12-02T12:00:00", game="MIA@ORL")
    # Hockey's ticket that night, in its own scope.
    _ticket(conn, "game_td", "won", [("Matthews", "2026-12-02", "won")], sport="nhl", date="2026-12-02", pnl=4.0,
            ts="2026-12-02T12:00:00", game="MTL@TOR")
    # An NFL ticket filed under its week, its last leg on Monday night; and one with no leg rows (its journal day).
    _ticket(conn, "game_three", "won", [("Kelce", "2026-12-06", "won"), ("Allen", "2026-12-07", "won")],
            sport="nfl", date="2026-W14", ts="2026-12-04T09:00:00", game="KC@BUF")
    _ticket(conn, "game_two", "lost", [("Hurts", None, "lost")], sport="nfl", date="2026-W14",
            ts="2026-12-05T09:00:00", game="PHI@DAL")
    conn.commit()
    return conn


def test_a_ticket_sits_on_the_day_of_its_last_game():
    conn = _journal()
    days = {t["grade"]: t["day"] for t in PL._graded_tickets(conn, sport="nfl")}
    assert days == {"KC@BUF": "2026-12-07", "PHI@DAL": "2026-12-05"}, days


def test_each_day_is_its_picks_and_its_tickets_and_says_what_each_added():
    conn = _journal()
    cal = L.report_calendar(conn)
    days = {d["date"]: d for d in cal["all"]["days"]}
    one = days["2026-12-01"]
    assert (one["n"], one["w"], one["l"]) == (5, 3, 2), one
    picks = round(2 * 0.1 * 100 / 110 - 0.1, 4)
    assert abs(one["day_u"] - (picks + 2.5 - 1.0)) < 0.011, one
    assert one["parts"]["picks"]["n"] == 3 and one["parts"]["parlays"] == {"n": 1, "w": 1, "l": 0, "u": 2.5}
    assert one["parts"]["sgpx"] == {"n": 1, "w": 0, "l": 1, "u": -1.0}
    two = days["2026-12-02"]
    assert (two["n"], two["day_u"]) == (2, 5.6) and "picks" not in two["parts"], "a day with tickets alone is on it"
    assert days["2026-12-07"]["parts"]["parlays"]["u"] == 2.5, "the NFL ticket on its Monday"
    assert [d["date"] for d in cal["all"]["days"]] == sorted(days), "in the curve's order"
    nhl = {d["date"]: d for d in cal["nhl"]["days"]}
    assert set(nhl) == {"2026-12-02"} and nhl["2026-12-02"]["day_u"] == 4.0, "each league's scope its own"
    assert "state" in cal["nhl"], "a scope with tickets alone still says what is waiting"


def test_a_tapped_day_lists_its_tickets():
    conn = _journal()
    got = PL.tickets_on(conn, "2026-12-01")
    assert [(t["part"], t["kind"], t["status"]) for t in got] == [("parlays", "three", "won"),
                                                                  ("sgpx", "sgpx_props", "lost")], got
    t = got[0]
    assert t["game"] == "BOS@NYK" and t["price_dec"] == 3.5 and t["chance"] == 0.3 and t["sport"] == "nba"
    assert [leg["player"] for leg in t["legs"]] == ["Tatum", "Brown"] and t["legs"][0]["actual"] == 25
    assert [t["sport"] for t in PL.tickets_on(conn, "2026-12-02", sport="nhl")] == ["nhl"]
    assert "tickets = PL.tickets_on(conn, date, sport=sport or None)" in SERVER
    assert 'out["tickets"] = tickets' in SERVER, "the report book's tap carries them"


def test_a_tapped_days_legs_wear_their_faces():
    # 28 December 2026, the owner: "headshots are not showing on the calendar". Each league's own photos, off the name.
    faces = {"nba": {"tatum": "https://x/nba.png"}, "nhl": {"tatum": "https://x/wrong.png"}}
    legs = {leg["player"]: leg for t in PL.tickets_on(_journal(), "2026-12-01", faces=faces) if t["part"] == "parlays"
            for leg in t["legs"]}
    assert legs["Tatum"].get("headshot") == "https://x/nba.png" and "headshot" not in legs["Brown"], legs


def _fn(name):
    i = APP.index(f"function {name}(")
    ends = [APP.find(m, i + 10) for m in ("\nfunction ", "\nasync function ", "\nconst ", "\nlet ", "\n/* ")]
    ends = [e for e in ends if e != -1] or [len(APP)]
    return APP[i:min(ends)]


def _const(name):
    i = APP.index(f"const {name} = ")
    return APP[i:APP.index(";\n", i) + 2]


def _node(prog):
    node = shutil.which("node")
    if not node:
        return None
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write(prog)
        path = fh.name
    try:
        out = subprocess.run([node, path], capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(path)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip())


def test_the_page_says_each_part_and_lists_the_tickets():
    src = "\n".join([_const("REC_CAL_PARTS")] + [_fn(n) for n in ("escapeHtml", "recCalBook", "recCalU",
                                                                   "recCalPartsHTML", "recCalDayBodyHTML",
                                                                   "gpSettledTicketHTML", "recShowFirst")])
    got = _node(f"""
      const toneOf = (v) => (v > 0 ? "pos" : v < 0 ? "neg" : "");
      const panelEmpty = (t) => `<p class="empty">${{t}}</p>`;
      const recSettledRow = (r) => `<div>${{r.player}}</div>`;
      const recLg = (s) => String(s || "").toUpperCase();
      const marketWord = (m) => m;
      const teamName = (c) => c;
      const gpKindWord = (k) => k;
      const settledTicketHTML = (t) => `<tix>${{t.title}}|${{t.units}}</tix>`;
      const REC_DAY_OPEN_MAX = 6;
      {src}
      const rows = Array.from({{length: 6}}, (_, i) => ({{player: "P" + i, sport: "nba", market: "pts",
        status: i % 2 ? "lost" : "won", pnl_units: i % 2 ? -0.1 : 0.09}}));
      const tickets = [{{sport: "nba", kind: "three", part: "parlays", game: "BOS@NYK", status: "won", pnl_units: 2.5,
                         legs: []}},
                       {{sport: "nba", kind: "sgpx_props", part: "sgpx", game: "SGPX BOS@NYK, DEN@LAL", status: "lost",
                         pnl_units: -1, legs: []}}];
      const parts = {{picks: {{n: 3, w: 2, l: 1, u: 0.08}}, parlays: {{n: 1, w: 1, l: 0, u: 2.5}},
                      sgpx: {{n: 1, w: 0, l: 1, u: -1}}}};
      console.log(JSON.stringify({{
        parts: recCalPartsHTML(parts), picksOnly: recCalPartsHTML({{picks: parts.picks}}),
        day: recCalDayBodyHTML(rows, "report", tickets), few: recCalDayBodyHTML([], "report", tickets.slice(0, 1)),
        picks: recCalDayBodyHTML(rows.concat([rows[0]]), "report", []),
        sub: recCalBook("report").sub}}));
    """)
    if got is None:
        print("  SKIP node not installed")
        return
    assert got["parts"] == ('<div class="rc-parts"><span><i>picks</i><b class="pos">+0.1u</b><i>2-1</i></span>'
                            '<span><i>game parlays</i><b class="pos">+2.5u</b><i>1-0</i></span>'
                            '<span><i>SGPX</i><b class="neg">−1.0u</b><i>0-1</i></span></div>'), got["parts"]
    assert got["picksOnly"] == "", "a day of picks alone needs no split"
    day = got["day"]
    assert "NBA · Game parlays" in day and "NBA · SGPX parlays" in day, day
    assert all(f"Show the day’s {w}" in day for w in ("1 SGPX parlays", "1 game parlays", "6 picks")) and "<tix>three · BOS at NYK" not in day
    assert "<tix>BOS at NYK|2.5</tix>" in day and "<tix>sgpx_props · BOS at NYK, DEN at LAL|-1</tix>" in day, day
    assert got["few"] == '<div class="rec-list"><tix>BOS at NYK|2.5</tix></div>', got["few"]
    assert "Show the day’s 7 picks</span>" in got["picks"], "a day of picks alone says picks"
    # Their units are at our take price, and the switch's line says so (the December audit's section 11, 9 Dec 2026).
    assert "SGPX parlays (1 unit a ticket, at our take price)" in got["sub"]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
