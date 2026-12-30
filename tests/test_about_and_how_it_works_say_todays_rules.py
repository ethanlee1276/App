"""About and How it works, held against the rules the code runs on today (30 December 2026).

Two pages a careful reader opens first said what the site did in the summer: stakes "sized by a fraction of the Kelly
criterion" (the price has set them since 12 August), "the book quoting the best number on every pick" (FanDuel's or
DraftKings' since 8 December), "every pick this site has ever made" (the Record starts on 6 August and says so), a board
that "shows you nothing ... often" (the NBA's Edge board posted a pick on 66 of the season's first 71 days), "a parlay
screen, not a parlay builder" (Tools has a Parlay builder), and "nothing here re-prices mid-game" (the Live tab does).

CONTROL: on the page before it every test fails."""
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import ledger, livewp, odds, stakeplan, staking       # noqa: E402
from engine.ufc import grade                                       # noqa: E402

MORE = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")


def _page(name):
    at = MORE.index(f"function {name}(")
    return re.sub(r"\s+", " ", MORE[at:MORE.index("\n}\n", at)])


ABOUT, HOW = _page("renderAbout"), _page("renderMethodology")


def test_about_and_the_terms_say_the_same_of_the_plan():
    """About said "no money changes hands on this site", "we ... process no payments" and "a private analytics tool"
    beside a checkout; the Terms say what is sold, and who handles the card. Before the change this fails on About."""
    terms = re.sub(r"\s+", " ", (ROOT / "web" / "terms.html").read_text(encoding="utf-8"))
    assert "analytics tool</b>, sold as a software subscription." in terms and "Payments are processed by <b>Stripe" in terms
    assert "This is an analytics tool, sold as a software subscription." in ABOUT
    assert "What you can buy is a software subscription, and Stripe processes its payments." in ABOUT
    for old in ("process no payments", "no money changes hands", "private analytics tool"):
        assert old not in ABOUT, old
    assert "We take no bets and hold no betting money." in ABOUT and "no betting money changes hands" in ABOUT


def test_the_stake_is_said_as_it_is_set():
    assert round(staking.units_for_price(-110), 2) == 1.0 and staking.units_for_price(200) < staking.units_for_price(-110)
    for page in (ABOUT, HOW):
        assert "about 1 unit at −110, less at longer prices" in page
        assert "fraction of Kelly" not in page and "fraction of the Kelly" not in page
    assert f"no stake past +{stakeplan.EDGE_MAX_ODDS}" in HOW
    tilt = stakeplan.SIDE_TILT
    assert set(tilt["sports"]) == {"nfl", "nba", "cfb"} and tilt["factor"]["UNDER"] > tilt["factor"]["OVER"]
    assert "In the NFL, the NBA and college football an under carries more than an over" in HOW
    assert (grade.KELLY_FLOOR, grade.KELLY_CEILING) == (0.125, 0.25) and "UFC stakes are an eighth to a quarter of Kelly" in HOW


def test_the_ufc_pages_say_the_same_stake():
    rec = re.sub(r"\s+", " ", (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8"))
    assert [grade.kelly_fraction(s) for s in (70, 80, 90)] == [0.125, 0.1875, 0.25]
    assert "stakes an eighth to a quarter of Kelly" in rec and "stakes an eighth to a quarter of Kelly · journaled" in MORE
    assert "one-fifth Kelly" not in rec + MORE and "newest graded module" not in rec   # college basketball is newer


def test_the_price_to_take_is_at_the_two_main_books():
    assert odds.MAIN_BOOKS == ("fanduel", "draftkings")
    assert "priced at FanDuel or DraftKings, whichever pays more" in ABOUT and "best number on every pick" not in ABOUT


def test_the_record_starts_where_the_page_says():
    assert ledger.RECORD_EPOCH == "2026-08-06" and "every pick since August 6, 2026" in ABOUT and "ever made" not in ABOUT


def test_the_edge_page_is_the_one_that_passes_and_the_tools_have_a_builder():
    assert "shows you nothing" not in ABOUT and "caps its slates" not in ABOUT and "how many picks can exist" not in HOW
    assert "Most Likely is another list" in ABOUT
    # The Edge page does list what fell short, below the picks (index.html's Edge Board, app.js's best-we-have box).
    assert "It is not shown" not in ABOUT and "the Edge page lists it below the picks, says it fell short" in ABOUT
    app = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    assert "that did NOT clear the bar" in app and "No qualifying plays at current numbers." in app
    assert "Parlay builder" in (ROOT / "web" / "js" / "extras.js").read_text(encoding="utf-8")
    assert "not a parlay builder" not in ABOUT


def test_a_live_chance_is_said_with_what_it_cannot_see():
    assert callable(livewp.win_prob) and "re-prices mid-game" not in HOW
    assert "our own win chance reads the score and the clock" in HOW and "no bets on a game that has started" in HOW


def test_what_is_refit_each_night_and_what_each_week():
    assert "refit nightly" not in HOW
    assert "What reads our own graded picks is refit as they settle, the rest once a week" in HOW


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
