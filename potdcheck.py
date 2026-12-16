#!/usr/bin/env python3
"""Is every league's Pick of the Day reaching its record? Read-only, on the box.

    cd /srv/qellys && sudo -u qellys python3 potdcheck.py

Ethan, 2026-10-14: "we only show the pick of the day record for nfl and
mlb but no other sport. Fix that". The college and basketball builds
journaled the card before `potd.attach` had made it, so they recorded
nothing (fixed that day: `ledger.journal_potd`, after the attach). One
line per league, journal then card:

* journal — the Picks of the Day recorded under that league: how many,
  how many riding, W-L-P, the first and the last day. "none ever" is
  the bug this check was written for when the card has been saying BET.
* card — what the league's board shows now: BET (pick, price, book,
  whose fair) or NO BET and why. "recorded today" when the card is the
  pick the journal holds for today; "NOT RECORDED" when the card says
  BET and today's journal holds nothing for the league — after a build
  on this code that line should never stay.
* record — the leagues record.json carries a Pick of the Day record for,
  which is what the Record page draws under each league.

Writes nothing.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

#: Every league the journal keeps, in the launcher's order, with the
#: board the page reads its card from (launch.py's *_OUT).
BOARDS = {
    "nfl": "web/data/recommendations.json",
    "cfb": "web/data/cfb.json",
    "mlb": "web/data/mlb_recommendations.json",
    "nba": "web/data/nba.json",
    "wnba": "web/data/wnba.json",
    "cbb": "web/data/cbb.json",
    "nhl": "web/data/nhl.json",
    "ufc": "web/data/ufc.json",
}


def _journal(conn) -> dict:
    """{sport: {"n", "open", "won", "lost", "push", "first", "last"}}."""
    out: dict = {}
    for sport, status, n, first, last in conn.execute(
            "SELECT sport, status, COUNT(*), MIN(substr(ts,1,10)), MAX(substr(ts,1,10)) "
            "FROM bets WHERE category='potd' GROUP BY sport, status"):
        s = out.setdefault(sport, {"n": 0, "open": 0, "won": 0, "lost": 0, "push": 0,
                                   "first": first, "last": last})
        s["n"] += n
        if status in s:
            s[status] += n
        s["first"], s["last"] = min(s["first"], first), max(s["last"], last)
    return out


def _journal_line(j) -> str:
    if not j:
        return "none ever"
    return (f"{j['n']} recorded ({j['open']} riding) {j['won']}-{j['lost']}-{j['push']}, "
            f"first {j['first']}, last {j['last']}")


def _card_line(card, today_key) -> str:
    """What the league's card says, and whether the journal holds it."""
    from engine import ledger
    if not isinstance(card, dict) or not card:
        return "no card on this board"
    pick = card.get("pick")
    call = str((card.get("verdict") or {}).get("call") or "")
    if not isinstance(pick, dict) or pick.get("below_bar") or call != "bet":
        why = (pick or {}).get("below_bar") if isinstance(pick, dict) else ""
        why = why or (card.get("verdict") or {}).get("why") or card.get("note") or "no pick"
        return f"NO BET — {why}"
    fair = pick.get("fair_prob")
    said = (f"BET {pick.get('player') or pick.get('pick_label') or '?'} at {pick.get('odds')} "
            f"{pick.get('book') or ''} ({pick.get('evidence') or '?'} fair "
            f"{'?' if fair is None else f'{float(fair):.0%}'})").replace("  ", " ")
    key = ledger.potd_row_key(pick)
    if today_key is None:
        return f"{said} — NOT RECORDED: today's journal holds nothing for this league"
    if key is not None and tuple(key) == tuple(today_key):
        return f"{said} — recorded today"
    return f"{said} — today's record holds a different pick ({today_key[0]} {today_key[1]})"


def _locks(conn, day: str) -> dict:
    """{sport: journal key} — the pick each league locked for ``day``
    (Eastern), found the way `ledger.relock_potd` finds it: the lock is
    keyed on its game's day (`ledger.POTD_DAY_SQL`, 16 December 2026;
    until then it tried that UTC date and the next, because an evening
    pick in the East is written after midnight UTC)."""
    from engine import ledger
    out: dict = {}
    for sport, got in ledger.locked_potd_picks(conn, day).items():
        gday = str(got.get("game_day") or "")[:10]
        if not gday or gday == day:
            out[sport] = got["_key"]
    return out


def report(conn, cards: dict, record=None, day: str | None = None) -> list[str]:
    """The check's lines. ``cards`` is {sport: the board's pick_of_the_day
    or None}; ``record`` is record.json as published (None to skip);
    ``day`` is the Eastern slate day (`potd.slate_day`, the default)."""
    from engine import ledger, potd
    day = day or potd.slate_day()
    journal = _journal(conn)
    locked = _locks(conn, day)
    out = [f"pick of the day check — slate day {day} (Eastern)"]
    for sport in BOARDS:
        bench = " (benched — off the Record page)" if ledger.is_benched(sport) else ""
        out.append(f"{sport:<5} journal: {_journal_line(journal.get(sport))}{bench}")
        out.append(f"{'':<5} card:    {_card_line(cards.get(sport), locked.get(sport))}")
    if record is not None:
        by = record.get("potd_by_sport") or {}
        pooled = record.get("potd") or {}
        out.append(f"record.json: a Pick of the Day record for {', '.join(sorted(by)) or 'no league'}"
                   f" (pooled {pooled.get('settled', 0)} settled, {pooled.get('open', 0)} riding)")
    return out


def evening_lines(conn) -> list[str]:
    """The record's Picks of the Day by when each was written (16 December 2026).

    Until that day the journal kept one pick a league per UTC date, and the site's day is the Eastern one: a pick
    written after midnight UTC (7 PM Eastern) for one of the evening's late games took the next day's place, and
    the next day's card pick could not be recorded (`ledger.log_pick_of_the_day`). These lines say how much of the
    record that touched: per league, the picks written on their game's own day and the picks written after it (by
    the UTC date), each with W-L-P and units, and the game days holding more than one pick."""
    from engine import ledger
    rows = conn.execute("SELECT sport, ts, game_day, status, pnl_units FROM bets WHERE category=? ORDER BY ts",
                        (ledger.POTD_CATEGORY,)).fetchall()
    by: dict = {}
    days: dict = {}
    for sport, ts, gday, status, pnl in rows:
        gday, written = str(gday or "")[:10], str(ts or "")[:10]
        kind = "after" if gday and written > gday else "own"
        t = by.setdefault(sport, {"own": [0, 0, 0, 0, 0.0], "after": [0, 0, 0, 0, 0.0]})[kind]
        t[0] += 1
        if status in ("won", "lost", "push"):
            t[{"won": 1, "lost": 2, "push": 3}[status]] += 1
            t[4] += float(pnl or 0)
        if gday:
            days[(sport, gday)] = days.get((sport, gday), 0) + 1
    if not by:
        return ["when the picks were written: none journaled"]

    def said(t):
        return f"{t[0]} ({t[1]}-{t[2]}-{t[3]}, {t[4]:+.2f}u)"
    out = ["when the picks were written (UTC date against the game's day; the lock counted UTC dates until 16 Dec):"]
    for sport in sorted(by):
        two = sum(1 for (s, _), n in days.items() if s == sport and n > 1)
        out.append(f"  {sport:<5} on the game's day {said(by[sport]['own'])} · after it {said(by[sport]['after'])}"
                   f" · game days with two picks {two}")
    return out


def _load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def main(argv=None) -> int:
    from engine import gate, ledger
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", default=str(ledger.DEFAULT_DB))
    a = ap.parse_args(argv)
    conn = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        cards = {}
        for sport, rel in BOARDS.items():
            board = _load(gate.board_source(ROOT / rel))
            cards[sport] = (board or {}).get("pick_of_the_day")
        for line in report(conn, cards, _load(ROOT / "web/data/record.json")) + evening_lines(conn):
            print(line)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
