"""Football's scoreboard and summaries ask ESPN's web host when site.api refuses, so a final still lands."""
import io
import os
import sys
import tempfile
import time
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.sources import fetch  # noqa: E402

API = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
WEB = "https://site.web.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _with(fake, fn):
    old_open, old_dir = fetch.urllib.request.urlopen, fetch.CACHE_DIR
    with tempfile.TemporaryDirectory() as d:
        fetch.CACHE_DIR = Path(d)
        fetch.urllib.request.urlopen = fake
        try:
            return fn(Path(d))
        finally:
            fetch.urllib.request.urlopen = old_open
            fetch.CACHE_DIR = old_dir
            fetch.STALE_SERVED.clear()


def _refuse_api(asked):
    def fake(req, timeout=None):
        url = req.full_url
        asked.append(url)
        if url.startswith(fetch.ESPN_API_HOST):
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        return _Resp(b'{"door": "web"}')
    return fake


def test_a_refused_ask_with_no_copy_reads_the_web_door():
    asked = []
    text = _with(_refuse_api(asked), lambda d: fetch.fetch_espn_text(API, "espn_nfl_scoreboard.json", ttl=30))
    assert text == '{"door": "web"}'
    assert asked == [API, WEB]


def test_a_refused_ask_over_an_old_copy_reads_the_web_door_not_the_copy():
    asked = []

    def run(d):
        p = d / "espn_nfl_scoreboard.json"
        p.write_text('{"door": "old"}')
        os.utime(p, (time.time() - 3600, time.time() - 3600))
        text = fetch.fetch_espn_text(API, "espn_nfl_scoreboard.json", ttl=30)
        return text, p.read_text(), dict(fetch.STALE_SERVED)
    text, kept, stale = _with(_refuse_api(asked), run)
    assert text == '{"door": "web"}' and kept == '{"door": "web"}'
    assert "espn_nfl_scoreboard.json" not in stale


def test_both_doors_shut_falls_back_to_the_old_copy():
    def fake(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)

    def run(d):
        p = d / "c.json"
        p.write_text("old")
        os.utime(p, (time.time() - 3600, time.time() - 3600))
        return fetch.fetch_espn_text(API, "c.json", ttl=30)
    assert _with(fake, run) == "old"


def test_an_answered_ask_never_knocks_twice():
    asked = []

    def fake(req, timeout=None):
        asked.append(req.full_url)
        return _Resp(b"ok")
    assert _with(fake, lambda d: fetch.fetch_espn_text(API, "c.json", ttl=30)) == "ok"
    assert asked == [API]


def test_football_readers_use_the_two_door_fetch():
    import inspect
    from engine.sources import espnplays, livescores
    assert "fetch_espn_text" in inspect.getsource(livescores.fetch_rows)
    assert "fetch_espn_text" in inspect.getsource(livescores.fetch_live)
    assert "fetch_espn_text" in inspect.getsource(espnplays.fetch_summary)


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
