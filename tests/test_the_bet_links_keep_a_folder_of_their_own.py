"""The bet-slip links keep a folder of their own (engine/betlinks, 14 December 2026).

The links banked from each odds pull sat beside the paid odds files in data/cache, and finding them
meant listing that whole folder: every odds file ever bought, and every other cached fetch. On the
box at 4:28 PM ET on 14 December that listing was 21.2 of the NFL board's 21.4 seconds of reading
links and all 17.5 of college football's, while the files themselves took 0.2; `prune` listed the
same folder again after every pull that banked links. They live in data/cache/betlinks/ now. The
first pull to bank links after the change moves the old ones across, once a box, and leaves a mark;
until then a read looks in both places, so no pick loses its link for a cycle.

Fixtures only; nothing is written outside a temp directory.

Run directly: `python3 tests/test_the_bet_links_keep_a_folder_of_their_own.py`
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import betlinks as B                               # noqa: E402
from engine import maintenance                                 # noqa: E402

DK = "https://sportsbook.draftkings.com/event/1?outcomes="


def _event(eid="ev1", link="allen-o"):
    return {"id": eid, "commence_time": "2026-12-14T18:00:00Z",
            "home_team": "Buffalo Bills", "away_team": "Los Angeles Chargers",
            "bookmakers": [{"key": "draftkings", "link": "https://sportsbook.draftkings.com/event/1",
                            "markets": [{"key": "player_pass_yds", "outcomes": [
                                {"name": "Over", "price": -110, "point": 249.5, "description": "Josh Allen",
                                 "link": DK + link}]}]}]}


def _side(eid, slip_key="draftkings|player_pass_yds|josh allen|over|249.5", url=DK + "old"):
    return json.dumps({"sport": "nfl", "events": {eid: {"t": "2026-12-14T18:00:00Z", "home": "Buffalo Bills",
                                                         "away": "Los Angeles Chargers",
                                                         "slip": {slip_key: url}, "page": {}}}})


def _fresh():
    B._MEMO.clear()
    B.LAST.clear()
    return Path(tempfile.mkdtemp())


def test_a_pull_banks_its_links_in_their_own_folder_and_a_read_lists_only_that():
    tmp = _fresh()
    (tmp / "odds_event_nfl_ev1_abcd1234.json").write_text("{}")          # a paid file stays where it is
    out = B.bank(json.dumps(_event()), "odds_event_nfl_ev1_abcd1234.json", cache_dir=tmp)
    assert '"link"' not in out, "the paid body still goes back without its links"
    folder = tmp / "betlinks"
    assert (folder / "betlinks_event_nfl_ev1_abcd1234.json").exists()
    assert not list(tmp.glob("betlinks_*.json")), "nothing banked beside the paid files"
    assert B.side_dir(tmp) == folder
    assert (tmp / "odds_event_nfl_ev1_abcd1234.json").exists() and (folder / B.MOVED).exists()
    # Once the move is done, a read never lists the big folder for links: a stray file left at the
    # top level is not read (it would be, if the top level were still listed).
    (tmp / "betlinks_event_nfl_stray_1.json").write_text(_side("stray"))
    got = B.load("nfl", cache_dir=tmp)
    assert set(got) == {"ev1"}, set(got)
    assert got["ev1"]["slip"]["draftkings|player_pass_yds|josh allen|over|249.5"] == DK + "allen-o"
    assert B.LAST["files"] == 1, B.LAST


def test_the_links_banked_before_the_change_move_across_once_and_still_link_a_pick():
    tmp = _fresh()
    # Before the change: two games' links at the top level, one of them 2 days old (inside the 3 days).
    old = tmp / "betlinks_event_nfl_ev9_aaaa.json"
    old.write_text(_side("ev9", url=DK + "ev9-slip"))
    two_days = time.time() - 2 * 86400
    os.utime(old, (two_days, two_days))
    (tmp / "betlinks_board_nfl.json").write_text(_side("evb", url=DK + "board-slip"))
    (tmp / "betlinks_event_nfl_ev9_aaaa.json.tmp").write_text("half written")   # never moved
    # The publish right after the deploy, before any pull: both places are read, nothing is moved.
    got = B.load("nfl", cache_dir=tmp)
    assert set(got) == {"ev9", "evb"}, set(got)
    assert old.exists() and not (tmp / "betlinks").exists(), "a read moves nothing and makes nothing"
    # The first pull that banks links moves them across, keeps their age, and leaves the mark.
    B.bank(json.dumps(_event()), "odds_event_nfl_ev1_abcd1234.json", cache_dir=tmp)
    folder = tmp / "betlinks"
    moved = folder / old.name
    assert moved.exists() and not old.exists()
    assert abs(moved.stat().st_mtime - two_days) < 2, "a moved file keeps its age, so it still leaves at 3 days"
    assert (folder / "betlinks_board_nfl.json").exists() and not (tmp / "betlinks_board_nfl.json").exists()
    assert json.loads((folder / B.MOVED).read_text())["moved"] == 2
    assert (tmp / "betlinks_event_nfl_ev9_aaaa.json.tmp").exists(), "only whole files move"
    got = B.load("nfl", cache_dir=tmp)
    assert set(got) == {"ev9", "evb", "ev1"}, set(got)
    assert got["ev9"]["slip"]["draftkings|player_pass_yds|josh allen|over|249.5"] == DK + "ev9-slip"
    # The move happens once: the next pull finds the mark and never lists the top level again.
    calls, real = [], B.settle
    B.settle = lambda *a, **k: (calls.append(1), real(*a, **k))[1]
    try:
        B.bank(json.dumps(_event("ev2")), "odds_event_nfl_ev2_abcd1234.json", cache_dir=tmp)
    finally:
        B.settle = real
    assert calls == [] and (folder / "betlinks_event_nfl_ev2_abcd1234.json").exists(), calls


def test_a_file_banked_in_the_folder_is_never_overwritten_by_an_older_one_moving_in():
    tmp = _fresh()
    folder = tmp / "betlinks"
    folder.mkdir()
    name = "betlinks_event_nfl_ev1_abcd1234.json"
    (folder / name).write_text(_side("ev1", url=DK + "new"))      # banked by another process just now
    (tmp / name).write_text(_side("ev1", url=DK + "old"))         # left at the top level before the change
    assert B.settle(tmp) == 0
    assert DK + "new" in (folder / name).read_text(), "the newer file stays"
    assert not (tmp / name).exists(), "and the older one is gone, not left to be read"
    assert (folder / B.MOVED).exists()


def test_old_links_leave_the_folder_and_the_cache_prune_steps_round_it():
    tmp = _fresh()
    B.bank(json.dumps(_event()), "odds_event_nfl_ev1_abcd1234.json", cache_dir=tmp)
    old = tmp / "betlinks" / "betlinks_event_nfl_gone_1.json"
    old.write_text(_side("gone"))
    stale = time.time() - B.KEEP_S - 60
    os.utime(old, (stale, stale))
    assert "gone" not in B.load("nfl", cache_dir=tmp)
    assert B.prune(tmp) == 1 and not old.exists()
    assert (tmp / "betlinks" / "betlinks_event_nfl_ev1_abcd1234.json").exists()
    # The maintenance prune reads the top level only and walks past the folder without touching it.
    n, _freed = maintenance.prune_cache(max_age_days=0, cache_dir=tmp)
    assert (tmp / "betlinks").is_dir() and (tmp / "betlinks" / B.MOVED).exists()
    assert (tmp / "betlinks" / "betlinks_event_nfl_ev1_abcd1234.json").exists()
    # The props report reads the links from their folder, and the odds files from the top level.
    (tmp / "odds_event_nfl_ev1_abcd1234.json").write_text("{}")
    lines = B.props_report("nfl", cache_dir=tmp)
    assert "1 per-game link file" in lines[0] and "1 per-game odds file" in lines[0], lines


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for _name, fn in tests:
        fn()
    print(f"{len(tests)} tests passed.")
