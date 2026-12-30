"""What did not clear the Edge bar is said the way it is kept (30 December 2026).

The Edge page has the picks we stake, then two lists of what fell short of the bar: "Every market, the best we have" and
the Edge Board, every bet priced better than the book's number. The Record said "the Edge Board is a watchlist, not
tracked bets", where the rest of the site calls the picks themselves the Edge board; and the first list said "No stake,
no journal". Since 30 November each build journals the best of what just missed, on paper (ledger.log_prop_near_misses,
a flat 0.1 unit in the looser-gates book, never in the headline), so neither was true.

CONTROL: on the pages before it the first two tests fail."""
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import ledger                                         # noqa: E402

APP = re.sub(r"\s+", " ", (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8"))
REC = re.sub(r"\s+", " ", (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8"))


def test_the_record_does_not_call_the_edge_board_a_watchlist():
    at = REC.index('recDisclosure("What counts as a tracked bet"')
    said = REC[at:at + 1200]
    assert "watchlist" not in said, said[:900]
    assert "so are the near misses the Edge page lists below its picks." in said


def test_the_list_itself_claims_no_empty_journal():
    at = APP.index('<div class="section-title minor">Every market, the best we have')
    assert "no journal" not in APP[at:at + 400] and "No stake." in APP[at:at + 400]


def test_a_near_miss_is_journaled_on_paper_and_out_of_the_headline():
    conn = ledger.connect(":memory:")
    row = {"player": "A Shooter", "market": "pts", "side": "OVER", "line": 20.5, "odds": -110, "book": "FanDuel",
           "hit_prob": 0.52, "edge": -0.004, "team": "BOS", "opponent": "NYK", "has_market": True}
    ledger.log_prop_near_misses(conn, {"sport": "nba", "date": "2026-12-29", "games": [], "near_miss_rows": [row],
                                       "recommendations": [row]})
    got = conn.execute("SELECT category, stake_units, stake_dollars FROM bets").fetchall()
    assert len(got) == 1 and got[0][0] == "loose" and got[0][1] == 0.1 and not got[0][2], [tuple(g) for g in got]
    assert ledger.performance(conn).get("open") == 0, "never in the headline record"


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
