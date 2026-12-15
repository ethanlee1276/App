"""The NBA's threes read puts our projection beside what each man made (engine/threesread, homecheck `threes`;
15 December 2026).

After the NBA's count markets were refitted on the narrower curve, the 15 December board's 12-point clamp skipped 21
threes props with our over 39.7 points above the market's (it was 22.2 on 14 December): a gap that wide is our number,
not the curve, so this read measures the number. These hold:

  * each settled threes pick counts once, however many books journaled it, and an open or unpriced one not at all;
  * every slice says our projection against the makes, our number against the line, and what we said against what
    hit, by side, before and after the narrower curve, and by how high we put him;
  * a journal it cannot read is a line saying so; the box command is registered, read-only, and not part of `all`.

Run directly: `python3 tests/test_the_threes_read_puts_our_number_beside_the_makes.py`
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import threesread as TR           # noqa: E402


def _journal(rows):
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE bets (id INTEGER PRIMARY KEY, sport TEXT, date TEXT, player TEXT, market TEXT, side TEXT, "
              "line REAL, projection REAL, hit_prob REAL, status TEXT, actual REAL, category TEXT)")
    for r in rows:
        c.execute("INSERT INTO bets (sport, date, player, market, side, line, projection, hit_prob, status, actual, "
                  "category) VALUES (?,?,?,?,?,?,?,?,?,?,?)", r)
    return c


ROWS = [
    # sport, date, player, market, side, line, projection, said, status, made, book
    ("nba", "2026-12-01", "Hot Hand", "fg3m", "OVER", 2.5, 3.4, 0.66, "lost", 2.0, "likely"),
    ("nba", "2026-12-01", "Hot Hand", "fg3m", "over", 2.5, 3.4, 0.66, "lost", 2.0, "report"),   # the same pick again
    ("nba", "2026-12-03", "Cold Hand", "fg3m", "UNDER", 2.5, 1.6, 0.70, "won", 1.0, "likely"),
    ("nba", "2026-12-15", "Hot Hand", "fg3m", "OVER", 1.5, 3.1, 0.82, "won", 4.0, "likely"),
    ("nba", "2026-12-15", "Open Man", "fg3m", "OVER", 1.5, 2.9, 0.80, "open", None, "likely"),    # not settled
    ("nba", "2026-12-15", "No Number", "fg3m", "OVER", 1.5, None, 0.80, "won", 3.0, "likely"),    # no projection
    ("nba", "2026-12-15", "Big Man", "reb", "OVER", 8.5, 9.9, 0.66, "won", 11.0, "likely"),       # another market
    ("cbb", "2026-12-15", "College Shooter", "fg3m", "OVER", 1.5, 2.2, 0.62, "won", 3.0, "likely"),  # another league
    ("nba", "2026-10-20", "Preseason", "fg3m", "OVER", 1.5, 2.2, 0.62, "won", 3.0, "likely"),     # before SINCE
]


def test_each_pick_counts_once_and_only_settled_threes():
    got = TR.rows(_journal(ROWS))
    assert [(r["date"], r["player"], r["side"]) for r in got] == [
        ("2026-12-01", "Hot Hand", "OVER"), ("2026-12-03", "Cold Hand", "UNDER"), ("2026-12-15", "Hot Hand", "OVER")]
    assert [r["won"] for r in got] == [False, True, True]


def test_every_slice_says_our_number_against_the_makes():
    out = TR.report(_journal(ROWS))
    assert out[0].startswith("THREES: the NBA's settled fg3m picks since 2026-11-01"), out[0]
    every = out[1]
    # (3.4 + 1.6 + 3.1) / 3 = 2.70 projected; (2 + 1 + 4) / 3 = 2.33 made; ours +0.37; against the line (+0.9 - 0.9
    # + 1.6) / 3 = +0.53; we said (0.66 + 0.70 + 0.82) / 3 = 72.7%, 2 of 3 hit.
    assert "every pick: 3 picks; we projected 2.70 threes a man, they made 2.33 (ours +0.37" in every, every
    assert "our number +0.53 off the line" in every and "we said 72.7%, 2 of 3 hit (66.7%)" in every, every
    joined = "\n".join(out)
    assert "  overs: 2 picks; we projected 3.25" in joined and "  unders: 1 picks; we projected 1.60" in joined
    assert "before 2026-12-15 (the fitted spread): 2 picks" in joined
    assert "from 2026-12-15 (the narrower curve): 1 picks" in joined
    assert "we projected 1.5 to 2.5: 1 picks" in joined and "we projected 2.5 to 3.5: 2 picks" in joined
    assert "we projected 0 to 1.5: none" in joined and "we projected 3.5 or more: none" in joined


def test_an_empty_or_unreadable_journal_says_so_and_the_box_has_the_command():
    assert TR.report(_journal([]))[1] == "  none settled"
    broken = sqlite3.connect(":memory:")
    out = TR.report(broken)
    assert len(out) == 2 and "the bet journal could not be read (OperationalError" in out[1], out
    sys.path.insert(0, str(ROOT))
    import homecheck as H
    fn, words, in_all = H.CHECKS["threes"]
    assert fn is H.threes and in_all is False and words.startswith("THREES:")
    assert H.threes(_journal(ROWS))[1].startswith("  every pick: 3 picks")
    doc = (ROOT / "docs" / "RUN_NEXT.md").read_text(encoding="utf-8")
    assert "homecheck.py threes > /tmp/01e.txt" in doc, "the command waits in RUN_NEXT"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
