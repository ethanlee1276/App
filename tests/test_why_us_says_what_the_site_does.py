"""The Why us page's claims, held against the code they describe (30 December 2026).

It said "The NBA engine maxes at 4 picks a slate". Four is what ONE build of the board may post, and the board is built
again every few minutes: the Record counts 17 NBA Edge picks on 29 December, 17 on the middle night of the season and 29
on the fullest. It said "No parlay pushing" while every report posts parlays, and "Journaled record ... every pick"
over the picks we stake, which are 7,312 of the 25,962 graded. What it says now is true of the code: the leagues whose
stakes are halved, the size of the run that halves them, and that a posted parlay carries its chance and its price.

CONTROL: on the page before it all four tests fail."""
import inspect
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import ledger                                        # noqa: E402

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
WHY = APP[APP.index("async function renderWhy("):]
WHY = re.sub(r"\s+", " ", WHY[:WHY.index("\n}\n")])
NAMES = {"nfl": "NFL", "nba": "NBA", "mlb": "baseball", "nhl": "hockey", "cfb": "college football", "ufc": "UFC"}


def test_the_page_counts_no_picks_a_slate_and_no_pushing():
    for gone in ("maxes at", "picks a slate", "hard pick caps", "Hard caps", "No parlay pushing", "every pick, no deletions"):
        assert gone not in WHY, gone


def test_the_tile_names_the_picks_it_counts():
    assert 'tile("The picks we stake", `${o.wins}-${o.losses}-${o.pushes}`' in WHY


def test_the_leagues_whose_stakes_are_halved_are_the_ones_that_do_it():
    said = re.search(r'"([^"]+) stakes are halved after a (\d+)-unit losing run, not doubled', WHY)
    assert said, "the page says whose stakes are halved, and when"
    halve = {b.name[:-len("_build.py")] for b in ROOT.glob("*_build.py")
             if re.search(r"ledger\.drawdown_factor\(", b.read_text(encoding="utf-8"))}
    named = {k for k, v in NAMES.items() if re.search(rf"\b{v}\b", said.group(1))}
    assert named == halve, (named, halve)
    run = inspect.signature(ledger.drawdown_factor).parameters["drawdown_u"].default
    assert int(said.group(2)) == run, (said.group(2), run)


def test_a_posted_parlay_carries_its_chance_and_its_lowest_price():
    assert "each one we post says how often it should hit and the lowest price worth taking" in WHY
    rpk = (ROOT / "web" / "js" / "reportpicks.js").read_text(encoding="utf-8")
    assert "take it at <b>${escapeHtml(t.take_words)}</b> or better" in rpk and "${rpDial(t.joint)}<small>our chance</small>" in rpk


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
