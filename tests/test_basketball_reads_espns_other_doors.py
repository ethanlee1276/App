"""Basketball reads ESPN's other doors when the site API refuses (3 December 2026).

From 2 December 17:40Z ESPN's site API answered our server 403, and every basketball page stopped at 1 December:
the NBA banner said its data wasn't all in, and BALLDONTLIE's free plan carries scores but no player stats. Ethan:
"we need to find another way, we are not paying for public information". The same public scoreboards and box scores
are served at ESPN's other addresses, so (engine/sources/espnhoops):

  * a refused read asks the site API's web host, then the gamecast's cdn.espn.com page, in the site API's shape;
  * a door that refuses rests half an hour before it is asked again;
  * when every door refuses, the last copy answers, as it always did;
  * a settled day's copy taken before its games ended is read again, not kept a month.

    python3 tests/test_basketball_reads_espns_other_doors.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.sources import espnhoops as H, fetch as F  # noqa: E402

BOARD = {"events": [{"id": "401", "status": {"type": {"state": "post", "completed": True}}, "competitions": [
    {"competitors": [{"homeAway": "home", "team": {"abbreviation": "BOS"}},
                     {"homeAway": "away", "team": {"abbreviation": "NY"}}]}]}]}
BOX = {"boxscore": {"players": []}, "header": {}}


class _Doors:
    """fetch_json stand-in: each host answers what ``pages`` says (an exception is a refusal)."""

    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def __call__(self, url, cache_name, ttl=0, user_agent=None, stale_ok=True, **kw):
        host = url.split("/")[2] + ("" if user_agent is F.DEFAULT_AGENT else " as ours")
        self.asked.append(host)
        got = self.pages.get(host)
        if got is None or isinstance(got, Exception):
            raise F.DataUnavailable(f"Could not fetch {url}: HTTP Error 403: Forbidden", status=403)
        F.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        (F.CACHE_DIR / cache_name).write_text(json.dumps(got))          # as fetch_json keeps what it read
        return got


def _with(pages, fn):
    real_fetch, real_dir = H.fetch_json, F.CACHE_DIR
    F.CACHE_DIR = Path(tempfile.mkdtemp())
    doors = _Doors(pages)
    H.fetch_json = doors
    try:
        return fn(doors)
    finally:
        H.fetch_json, F.CACHE_DIR = real_fetch, real_dir


def test_a_refused_scoreboard_is_read_at_the_web_host_then_the_gamecast():
    def run(doors):
        got = H.fetch_scoreboard("2026-12-02", league="nba")
        assert got == BOARD and doors.asked == ["site.api.espn.com", "site.web.api.espn.com"], doors.asked
        return True
    assert _with({"site.web.api.espn.com": BOARD}, run)

    def run2(doors):
        got = H.fetch_scoreboard("2026-12-02", league="cbb")
        assert got == BOARD and doors.asked == ["site.api.espn.com", "site.web.api.espn.com", "cdn.espn.com"]
        assert H._espn_json.__doc__ and "mens-college-basketball" in H.CDN_SPORT.values()
        # the refusing hosts rest: the next read goes straight to the door that answered
        doors.asked.clear()
        H.fetch_scoreboard("2026-12-01", league="cbb")
        assert doors.asked == ["cdn.espn.com"], doors.asked
        # and a copy still in its time answers with no read at all
        doors.asked.clear()
        H.fetch_scoreboard("2026-12-01", league="cbb")
        assert doors.asked == [], doors.asked
        return True
    assert _with({"cdn.espn.com": {"content": {"sbData": BOARD}}}, run2)


def test_a_refused_box_score_is_read_from_the_gamecast():
    def run(doors):
        assert H.fetch_summary("401", league="nba") == BOX
        return True
    assert _with({"cdn.espn.com": {"gamepackageJSON": BOX}}, run)


def test_every_door_refusing_answers_with_the_last_copy_or_says_so():
    def run(doors):
        F.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        (F.CACHE_DIR / "espn_nba_box_401.json").write_text(json.dumps(BOX))
        assert H.fetch_summary("401", league="nba") == BOX
        try:
            H.fetch_summary("402", league="nba")
        except F.DataUnavailable as exc:
            return "403" in str(exc)
        return False
    assert _with({}, run)


def test_a_settled_days_copy_from_before_its_games_ended_is_read_again():
    def run(doors):
        F.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        pre = {"events": [{"id": "401", "competitions": [{"status": {"type": {"state": "pre"}}}]}]}
        (F.CACHE_DIR / "espn_nba_20261202.json").write_text(json.dumps(pre))
        import os
        import time
        os.utime(F.CACHE_DIR / "espn_nba_20261202.json", (time.time() - 86400, time.time() - 86400))
        assert H._unfinished_copy("espn_nba_20261202.json")
        (F.CACHE_DIR / "espn_nba_20261201.json").write_text(json.dumps(BOARD))
        assert not H._unfinished_copy("espn_nba_20261201.json") and not H._unfinished_copy("none.json")
        got = H.fetch_scoreboard("2026-12-02", league="nba")
        assert got == BOARD and "site.web.api.espn.com" in doors.asked, "the pre-tip copy is not the day's answer"
        return True
    assert _with({"site.web.api.espn.com": BOARD}, run)


def test_each_door_is_asked_under_our_own_name_too_and_says_what_it_answered():
    def run(doors):
        got = H.fetch_summary("401", league="nba")
        assert got == BOX and doors.asked == ["site.api.espn.com", "site.web.api.espn.com", "cdn.espn.com",
                                              "site.api.espn.com as ours"], doors.asked
        seen = H.door_status()
        assert seen["site.api.espn.com"]["status"] == 403 and seen["cdn.espn.com"]["status"] == 403
        assert seen["site.api.espn.com as qellys-book"]["status"] == 200, seen
        assert H.OUR_AGENT.startswith("qellys-book/") and "Mozilla" not in H.OUR_AGENT, "never a browser's name"
        src = (ROOT / "launch.py").read_text(encoding="utf-8")
        assert '"espn_doors": _espn_doors_public(),' in src and "espnhoops.door_status()" in src
        return True
    assert _with({"site.api.espn.com as ours": BOX}, run)


def test_the_fetcher_can_refuse_to_answer_with_a_stale_copy():
    src = (ROOT / "engine" / "sources" / "fetch.py").read_text(encoding="utf-8")
    assert "stale_ok: bool = True" in src and "if stale_ok and old is not None:" in src


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
