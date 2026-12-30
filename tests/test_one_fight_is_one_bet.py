"""One fight is one bet in the UFC record (30 December 2026).

The Record and the UFC page read 20-29, +2.45 units, +20.4% over "49 total fights". They were 32 fights. The fight
card's date is the day of its first bout still ahead, so it moves with the clock, and the journal's key holds the date:
a pick up from Friday to Sunday was written down on each of those days and graded each time. With each fight once, at
the first price, the same record is 11-21, -0.23 units, -3.0%.

    python3 tests/test_one_fight_is_one_bet.py
"""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import ufc_build  # noqa: E402
from engine import ledger  # noqa: E402

#: One Saturday card (12 December 2026) as the odds feed lists it: a prelim on Friday night of another show, two
#: bouts on Saturday evening, and the main event after midnight in London.
FEED = [("Early Bird", "Night Owl", "2026-12-11T23:00:00Z"), ("Ada Striker", "Dee Jabs", "2026-12-12T22:00:00Z"),
        ("Bo Grappler", "Al Chin", "2026-12-13T03:30:00Z")]


def _conn():
    return ledger.connect(os.path.join(tempfile.mkdtemp(), "led.db"))


def _card(now, odds):
    """The card as `ufc_build` writes it at this hour: its date from the builder's own rule, and two picks."""
    events = [{"home_team": a, "away_team": b, "commence_time": t} for a, b, t in FEED]
    day, bouts = ufc_build.select_card(events, dt.datetime.fromisoformat(now + "+00:00"))
    ahead = {b["home_team"]: b["commence_time"] for b in bouts}
    return {"status": "card", "event_date": day,
            "sim_bouts": [{"a": a, "b": b, "commence": t} for a, b, t in FEED if a in ahead],
            "picks": [{"pick": a, "odds": odds, "book": "DK", "p_final": 0.5, "edge": 0.05, "stake_units": 0.25}
                      for a in ("Ada Striker", "Bo Grappler") if a in ahead]}


def test_a_pick_up_all_weekend_is_one_bet():
    conn = _conn()
    labels = []
    for now, odds in (("2026-12-11T15:00:00", 136), ("2026-12-12T15:00:00", 130), ("2026-12-13T02:00:00", 125),
                      ("2026-12-13T12:00:00", 120)):
        card = _card(now, odds)
        labels.append(card["event_date"])
        ledger.log_ufc_picks(conn, card)
    assert labels == ["2026-12-11", "2026-12-12", "2026-12-12", "2026-12-13"], labels       # the card's date moved
    rows = [tuple(r) for r in conn.execute("SELECT player, date, odds FROM bets ORDER BY id")]
    # Friday's price for the one on Friday's card, Saturday's for the main event (it joins the card on Saturday).
    assert rows == [("Ada Striker", "2026-12-12", 136), ("Bo Grappler", "2026-12-12", 130)], rows


def test_a_pick_filed_under_the_cards_old_date_is_not_filed_again():
    """A card journaled before this rule, and one whose bout times the feed left out: the same man, a day on."""
    conn = _conn()
    old = {"status": "card", "event_date": "2026-12-11",
           "picks": [{"pick": "Ada Striker", "odds": 136, "book": "DK", "stake_units": 0.25}]}
    assert ledger.log_ufc_picks(conn, old) == 1
    assert ledger.log_ufc_picks(conn, dict(old, event_date="2026-12-12")) == 0
    assert ledger.log_ufc_picks(conn, _card("2026-12-12T15:00:00", 130)) == 1, "Bo Grappler's first"
    # His next fight, weeks on, is a bet of its own.
    assert ledger.log_ufc_picks(conn, dict(old, event_date="2027-01-16")) == 1
    assert conn.execute("SELECT COUNT(*) FROM bets WHERE player='Ada Striker'").fetchone()[0] == 2


def test_the_bet_is_graded_from_its_bouts_own_day():
    conn = _conn()
    ledger.log_ufc_picks(conn, _card("2026-12-11T15:00:00", 136))        # Friday's card: Saturday's bout is on it
    asked = []

    def fetch(name, since):
        asked.append((name, since.isoformat()))
        return {"won": True, "date": "2026-12-12"}

    assert ledger.settle_ufc(conn, fetch_result=fetch, today=dt.date(2026, 12, 11)) == 0 and not asked, "not on Friday"
    assert ledger.settle_ufc(conn, fetch_result=fetch, today=dt.date(2026, 12, 13)) == 1
    assert asked == [("Ada Striker", "2026-12-12")], asked
    rep = ledger.ufc_report(conn)
    assert (rep["settled"], rep["wins"], rep["net_units"]) == (1, 1, 0.34), rep["net_units"]


def _settled(conn, rows):
    """Settled fight picks as the journal held them before the rule: (fighter, date, odds, won)."""
    for name, day, odds, won in rows:
        conn.execute("INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, odds, stake_units, "
                     "stake_dollars, status, category, pnl_units) VALUES (?, 'ufc', ?, ?, ?, 'moneyline', 'OVER', 0.5, ?, "
                     "0.2, 0, ?, 'ufc', ?)", (day + "T12:00:00", day, day, name, odds, "won" if won else "lost",
                                              round(0.2 * odds / 100, 4) if won else -0.2))
    conn.commit()


#: A man on three days, a man on two, a man once, and the first man again a month on: seven entries, four fights.
WEEKENDS = [("Ada Striker", "2026-10-16", 180, True), ("Ada Striker", "2026-10-17", 180, True),
            ("Ada Striker", "2026-10-18", 178, True), ("Bo Grappler", "2026-10-23", 144, False),
            ("Bo Grappler", "2026-10-24", 150, False), ("Cy Clinch", "2026-10-24", 200, False),
            ("Ada Striker", "2026-11-21", 120, False)]


def test_the_report_says_the_fights_own_record():
    conn = _conn()
    _settled(conn, WEEKENDS)
    rep = ledger.ufc_report(conn)
    assert (rep["settled"], rep["wins"], rep["losses"]) == (7, 3, 4), "the settled rows are left as they are"
    once = rep["each_fight_once"]
    assert {k: once[k] for k in ("entries", "fights", "wins", "losses", "net_units", "units_staked", "roi")} == \
        {"entries": 7, "fights": 4, "wins": 1, "losses": 3, "net_units": -0.24, "units_staked": 0.8, "roi": -0.3}, once
    assert once["note"].startswith("7 entries for 4 fights: ") and once["note"].endswith("1-3, \u22120.24u, \u221230.0%."), once
    alone = _conn()
    _settled(alone, [WEEKENDS[0], WEEKENDS[3], WEEKENDS[6]])
    assert ledger.ufc_report(alone)["each_fight_once"] is None, "nothing to say when every fight is in it once"


def test_the_past_repeats_are_retired_only_when_the_owner_says_yes():
    """Built switched off: it changes what the public record counts (seven entries here; the site's 49 become 32)."""
    conn = _conn()
    _settled(conn, WEEKENDS)
    assert ledger.RETIRE_REPEATED_FIGHTS is False
    before = [tuple(r) for r in conn.execute("SELECT * FROM bets ORDER BY id")]
    assert ledger.retire_repeated_fights(conn) == 0
    assert [tuple(r) for r in conn.execute("SELECT * FROM bets ORDER BY id")] == before, "off, no row is touched"
    ledger.RETIRE_REPEATED_FIGHTS = True
    try:
        assert ledger.retire_repeated_fights(conn) == 3 and ledger.retire_repeated_fights(conn) == 0
    finally:
        ledger.RETIRE_REPEATED_FIGHTS = False
    rows = conn.execute("SELECT id, player, category, status, why_note FROM bets ORDER BY id").fetchall()
    assert len(rows) == 7, "no row leaves the journal"
    gone = {r["id"]: r["why_note"].split(" ")[2] for r in rows if r["category"] == "dropped:ufc" and r["status"] == "void"}
    assert gone == {2: "#1", 3: "#1", 5: "#4"}, gone
    rep = ledger.ufc_report(conn)
    assert (rep["settled"], rep["wins"], rep["losses"], rep["net_units"]) == (4, 1, 3, -0.24) and rep["each_fight_once"] is None
    src = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    assert "ledger.retire_repeated_fights(lconn)" in src, "the settle pass runs it"


def test_the_ufc_pages_own_line_says_it_too():
    """"Fight picks, UFC: hit 40.8% ... +2.45u on 49 settled" leads the UFC page (web/js/prodline.js)."""
    conn = _conn()
    _settled(conn, WEEKENDS)
    rep = ledger.ufc_report(conn)
    lines = ledger.product_lines({"by_sport": {"ufc": {"overall": rep}}, "ufc_record": rep})
    assert lines["ufc"]["ufc"]["note"] == rep["each_fight_once"]["note"]
    assert "note" not in ledger.product_lines({"by_sport": {"ufc": {"overall": rep}}})["ufc"]["ufc"]
    node = shutil.which("node")
    if not node:
        return
    src = (ROOT / "web" / "js" / "prodline.js").read_text(encoding="utf-8")
    fn = src[src.index("  function lineHTML("):src.index("\n  }\n", src.index("  function lineHTML(")) + 4]
    js = ("const PL_MIN=100, PL_NAME={ufc:'Fight picks'}, pct=(x)=>(100*x).toFixed(1)+'%', units=String, esc=String;"
          "const block=(r,p,s)=>r[p][s];" + fn + "console.log(lineHTML(" + json.dumps(lines) + ",'ufc','ufc'))")
    out = subprocess.run([node, "-"], input=js, text=True, capture_output=True, timeout=60)
    assert out.returncode == 0 and "7 entries for 4 fights" in out.stdout, out.stdout + out.stderr[-600:]


def test_every_page_that_counts_the_entries_says_it():
    """The Record's own section and its UFC side, run in node, and the UFC page's box."""
    rec = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
    more = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
    assert "recFightsNote(recordOwnBook(d, scope))" in rec, "the UFC side of the Record, under its headline"
    box = more[more.index('<div class="section-title">UFC record'):more.index('<div class="ufc-rb-head">Record breakdown')]
    assert "escapeHtml(u.each_fight_once.note)" in box and "Total fights" not in box
    assert 'caption: u.each_fight_once ? "Entries" : "Total fights"' in more, "seven entries are not seven fights"
    node = shutil.which("node")
    if not node:
        return
    fns = "".join(rec[rec.index(f"function {f}("):rec.index("\n}\n", rec.index(f"function {f}(")) + 3]
                  for f in ("recFightsNote", "recUfcSection", "recordOwnBook"))
    conn = _conn()
    _settled(conn, WEEKENDS)
    js = ("const escapeHtml=String, fmtRoi=String, icon=String, american=String, recDay=String, recRowDay=(b)=>b.date, "
          "toneOf=()=>'', recTile=(a,b,c)=>`[${a}: ${b} · ${c}]`, recDisclosure=(a,b)=>b, panelEmpty=String;" + fns
          + "const d={ufc_record:" + json.dumps(ledger.ufc_report(conn), default=str) + "};"
          "console.log(recUfcSection(d.ufc_record)); console.log('SIDE'+recFightsNote(recordOwnBook(d,'ufc')));"
          "console.log('NONE['+recFightsNote(recordOwnBook(d,'nfl'))+recFightsNote({settled:4})+']')")
    out = subprocess.run([node, "-"], input=js, text=True, capture_output=True, timeout=60)
    assert out.returncode == 0, out.stderr[-900:]
    section, side = out.stdout.split("SIDE")
    assert "7 entries for 4 fights" in section and "7 entries for 4 fights" in side and "NONE[]" in side, out.stdout[-600:]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
