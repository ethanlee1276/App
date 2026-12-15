"""The Live tab names every market the journal keeps (engine/livepicks.market_label, 15 December 2026).

The owner's screenshot of the Live tab, 14 December at 9:06 PM ET: "Alex Sarr OVER 0.5 fg3m". A row whose game has
started no longer finds its board object, so its label comes from `livepicks.market_label`, which asked the NFL's
labels and its own short list: that list knew "threes" but not `fg3m`, the key the NBA's journal keeps, nor `pts`,
`reb`, `ast`, or hockey's `sog`, `goals`, `saves`, `blocks`, and each of those printed raw. What these hold:

  * the journal's basketball and hockey keys read as the site names them everywhere else (engine/markets);
  * every market the site's vocabulary names reads in words here too, never its key;
  * the labels that already read in words read as before, and a key nobody names still comes back as it is.

    python3 tests/test_the_live_tab_names_every_market_the_journal_keeps.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import livepicks as LP, markets as M  # noqa: E402


def test_the_journals_basketball_and_hockey_keys_read_in_words():
    assert LP.market_label("fg3m", "nba") == "3-Pointers Made"
    assert LP.market_label("pts", "nba") == "Points"
    assert LP.market_label("reb", "nba") == "Rebounds"
    assert LP.market_label("ast", "nba") == "Assists"
    assert LP.market_label("sog", "nhl") == "Shots on Goal"
    assert LP.market_label("goals", "nhl") == "Goals"
    assert LP.market_label("saves", "nhl") == "Saves"
    assert LP.market_label("blocks", "nhl") == "Blocked Shots"


def test_every_market_the_site_names_reads_in_words_here():
    raw = sorted(k for k in M.WORDS if LP.market_label(k) == k and M.WORDS[k] != k)
    assert not raw, f"keys the Live tab would print raw: {raw}"


def test_the_words_already_shown_stay_and_an_unknown_key_comes_back():
    assert LP.market_label("threes") == "3-Pointers" and LP.market_label("stl") == "Steals"
    assert LP.market_label("anytime_td") == "Anytime TD" and LP.market_label("spread", "mlb") == "Run Line"
    assert LP.market_label("something_new") == "something_new"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
