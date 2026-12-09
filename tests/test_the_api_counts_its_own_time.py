"""Each API route's answers are timed and their p50 and p95 ride the heartbeat (the December 2026 audit, section 3).

What is held here (engine/apitiming, server.py `_send`, launch.py `_api_public`, engine/livecheck `_api`):
  * a route is /api/ and its next word, a league's routes keep their own word, and no name, id or file rides;
  * the last answers' p50, p95 and slowest are kept per route, the busiest first, and a bad number is no number;
  * every /api/ answer's Server-Timing time is recorded; the heartbeat carries the summary; the live check warns on a
    route whose p95 runs past 8 s over at least 30 answers.

Run directly: `python3 tests/test_the_api_counts_its_own_time.py`
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import apitiming as AT  # noqa: E402
from engine import livecheck as LC  # noqa: E402


def test_a_route_is_its_word_and_never_a_name():
    assert AT.route_of("/api/board/nba.json") == "/api/board"
    assert AT.route_of("/api/player/juan-soto?x=1") == "/api/player"
    assert AT.route_of("/api/nba/recommendations") == "/api/nba/recommendations"
    assert AT.route_of("/api/nba/2026-12-08_BOS@ATL") == "/api/nba"
    assert AT.route_of("/api/record") == "/api/record" and AT.route_of("/data/nba.json") == ""
    assert AT.route_of("/api/12345") == "/api/?"


def test_the_quantiles_of_the_last_answers():
    AT.reset()
    for ms in range(1, 101):
        AT.record("/api/record", ms)
    AT.record("/api/board/nhl.json", 12.0)
    AT.record("/api/board/nhl.json", float("nan"))
    AT.record("/api/board/nhl.json", -3)
    AT.record("/data/x.json", 5)
    got = AT.summary()
    rec = got["routes"]["/api/record"]
    assert rec == {"n": 100, "kept": 100, "p50": 50, "p95": 95, "max": 100}, rec
    assert got["routes"]["/api/board"] == {"n": 1, "kept": 1, "p50": 12, "p95": 12, "max": 12}
    assert list(got["routes"]) == ["/api/record", "/api/board"], "the busiest first"
    for _ in range(AT.KEEP + 50):
        AT.record("/api/record", 1)
    assert AT.summary()["routes"]["/api/record"]["kept"] == AT.KEEP
    AT.reset()


def test_the_server_records_it_the_heartbeat_carries_it_and_the_check_reads_it():
    server = (ROOT / "server.py").read_text(encoding="utf-8")
    i = server.index("took_ms = (time.perf_counter() - clock[0]) * 1000.0")
    assert 'apitiming.record(str(getattr(self, "path", "")), took_ms)' in server[i:i + 600]
    launch = (ROOT / "launch.py").read_text(encoding="utf-8")
    assert '"api": _api_public(),' in launch and "return apitiming.summary()" in launch
    assert LC.RULES["api"] is LC._api
    slow = {"api": {"routes": {"/api/player": {"n": 80, "kept": 80, "p50": 900, "p95": 9500, "max": 22000},
                               "/api/record": {"n": 10, "kept": 10, "p50": 9000, "p95": 20000, "max": 20000},
                               "/api/board": {"n": 500, "kept": 400, "p50": 40, "p95": 300, "max": 900}}}}
    got = LC._api(slow, 0, {})
    assert [p["part"] for p in got] == ["api./api/player"], got
    assert "p95 9.5 s over its last 80 answers" in got[0]["what"] and got[0]["level"] == LC.WARN
    assert LC._api({"api": None}, 0, {}) == []


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(fns) - fails} tests passed.")
    sys.exit(1 if fails else 0)
