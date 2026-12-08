"""Every ESPN JSON reader asks the web door when the site API refuses, and never takes a worse board from it.

Found 8 December 2026: the Injuries & News page read "These designations are 6 days old. ESPN's feed has been
declining". site.api.espn.com has refused the box (403) since 2 December at 17:40Z while site.web.api.espn.com
answers the same /apis/site/v2/ paths (the heartbeat's ``espn_doors``: 403 and 200). The text readers had been
given the second door (fetch_espn_text) and espnhoops keeps its own, but every reader that goes through fetch_json
(the injury boards, the NFL's news, the rosters, the standings, college's data, the NHL's starting goalies) asked
only the refused host and answered with its last copy, which fetch_json hands back without a word.

The web door's answer replaces the copy only when it is the same feed: an error body, a page with none of the
copy's keys, or a board that empties every list the copy had filled is refused and the copy kept (its age still
shows on the banner). An injury board of nobody hurt, from a door this reader had never used, would clear every
Out on the site.

The NHL's starting goalies sent the project's own User-Agent to ESPN, which ESPN has refused since August
(tests/test_espn_agent.py), so no announced starter ever reached the hockey board; that reader now opts out too.

Run directly: `python3 tests/test_espn_json_readers_use_the_web_door.py`
"""

import io
import json
import os
import sys
import tempfile
import time
import urllib.error
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.sources import espninjuries as E                       # noqa: E402
from engine.sources import fetch as F                              # noqa: E402

PATH = "apis/site/v2/sports/football/nfl/injuries"
API = F.ESPN_API_HOST + PATH
WEB = F.ESPN_WEB_HOST + PATH


def _team(status):
    return [{"id": "1", "displayName": "Team", "injuries": [
        {"status": status, "date": "2026-12-08T12:00Z", "athlete": {"displayName": "A Player"}}]}]


BOARD = {"timestamp": "2026-12-08T12:00:00Z", "status": "success", "season": {"year": 2026},
         "injuries": _team("Out")}
FRESH = dict(BOARD, timestamp="2026-12-08T13:00:00Z", injuries=_team("Questionable"))


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def _refused(url):
    return urllib.error.HTTPError(url, 403, "Forbidden", {}, None)


class _Net:
    """urlopen's stand-in: answers per host and remembers what was asked."""

    def __init__(self, api=None, web=None):
        self.answers = {F.ESPN_API_HOST: api, F.ESPN_WEB_HOST: web}
        self.asked: list[str] = []

    def __call__(self, req, timeout=None):
        url = getattr(req, "full_url", req)
        self.asked.append(url)
        for host, answer in self.answers.items():
            if url.startswith(host):
                if answer is None or isinstance(answer, int):
                    raise _refused(url) if answer in (None, 403) else urllib.error.URLError("down")
                return _Resp(answer.encode("utf-8") if isinstance(answer, str) else answer)
        return _Resp(json.dumps({"other": [1]}).encode())


def _run(net, body, copy=None, copy_age_s=7 * 86400):
    """Point the fetcher (and the injury board's age) at a scratch folder, put ``copy`` there ``copy_age_s`` old,
    and run ``body(folder)`` with ``net`` standing in for the wire."""
    saved = F.CACHE_DIR, E.CACHE_DIR, F.urllib.request.urlopen, F._API_RESTING_UNTIL[0]
    with tempfile.TemporaryDirectory() as tmp:
        try:
            F.CACHE_DIR = E.CACHE_DIR = Path(tmp)
            F.urllib.request.urlopen = net
            F._API_RESTING_UNTIL[0] = 0.0
            if copy is not None:
                p = Path(tmp) / "espn_injuries_nfl.json"
                p.write_text(json.dumps(copy), encoding="utf-8")
                old = time.time() - copy_age_s
                os.utime(p, (old, old))
            return body(Path(tmp))
        finally:
            F.CACHE_DIR, E.CACHE_DIR, F.urllib.request.urlopen, F._API_RESTING_UNTIL[0] = saved


def _read(stale_ok=True, url=API):
    return F.fetch_json(url, "espn_injuries_nfl.json", ttl=0, user_agent=F.DEFAULT_AGENT, stale_ok=stale_ok)


def test_a_refused_site_api_reads_the_same_path_at_the_web_door():
    net = _Net(api=403, web=json.dumps(FRESH))

    def body(tmp):
        assert _read() == FRESH
        assert net.asked == [API, WEB]
        assert json.loads((tmp / "espn_injuries_nfl.json").read_text(encoding="utf-8")) == FRESH
    _run(net, body, copy=BOARD)


def test_the_banner_clears_once_the_web_door_answers():
    """The banner reads the copy's age (espninjuries.cache_age_s); a fresh board from the web door is written under
    the same name, so the age drops from days to seconds."""
    net = _Net(api=403, web=json.dumps(FRESH))

    def body(tmp):
        assert E.cache_age_s("nfl") > 6 * 86400
        rows = E.parse_injuries(E.fetch_injuries("nfl"))
        assert rows and E.cache_age_s("nfl") < 60
        assert net.asked[-1].startswith(F.ESPN_WEB_HOST)
    _run(net, body, copy=BOARD)


def test_while_the_site_api_rests_the_web_door_is_asked_first():
    net = _Net(api=403, web=json.dumps(FRESH))

    def body(tmp):
        _read()
        assert F._API_RESTING_UNTIL[0] > time.time() + F.API_REST_S - 60
        net.asked.clear()
        assert _read() == FRESH
        assert net.asked == [WEB], "a refused host is not asked again every minute"
    _run(net, body, copy=BOARD)


def test_a_site_api_that_answers_is_the_only_door_asked():
    net = _Net(api=json.dumps(FRESH), web=json.dumps(BOARD))

    def body(tmp):
        assert _read() == FRESH
        assert net.asked == [API]
    _run(net, body, copy=BOARD)


def test_after_the_rest_the_site_api_is_tried_again():
    net = _Net(api=json.dumps(FRESH), web=json.dumps(BOARD))

    def body(tmp):
        F._API_RESTING_UNTIL[0] = time.time() - 1
        assert _read() == FRESH
        assert net.asked == [API]
    _run(net, body, copy=BOARD)


def test_a_reader_that_keeps_its_own_doors_is_left_to_them():
    """stale_ok=False (espnhoops) says a refusal out loud and tries ESPN's doors itself."""
    net = _Net(api=403, web=json.dumps(FRESH))

    def body(tmp):
        try:
            _read(stale_ok=False)
        except F.DataUnavailable as exc:
            assert exc.status == 403
        else:
            raise AssertionError("a refused read with stale_ok=False must raise")
        assert net.asked == [API]
    _run(net, body, copy=BOARD)


def test_an_error_body_from_the_web_door_never_replaces_the_copy():
    net = _Net(api=403, web=json.dumps({"code": 404, "message": "Not Found"}))

    def body(tmp):
        p = tmp / "espn_injuries_nfl.json"
        before = p.stat().st_mtime
        assert _read() == BOARD
        assert p.stat().st_mtime == before, "the copy's age must keep telling the truth"
    _run(net, body, copy=BOARD)


def test_an_emptied_board_from_the_web_door_never_clears_the_outs():
    net = _Net(api=403, web=json.dumps(dict(BOARD, injuries=[])))

    def body(tmp):
        p = tmp / "espn_injuries_nfl.json"
        before = p.stat().st_mtime
        assert _read() == BOARD
        assert p.stat().st_mtime == before
        assert E.parse_injuries(E.fetch_injuries("nfl")), "the Outs stay until a real board says otherwise"
    _run(net, body, copy=BOARD)


def test_a_page_that_is_not_the_feed_never_replaces_the_copy():
    net = _Net(api=403, web=json.dumps({"articles": [{"headline": "x"}]}))

    def body(tmp):
        assert _read() == BOARD
    _run(net, body, copy=BOARD)


def test_a_non_json_page_from_the_web_door_keeps_the_copy():
    net = _Net(api=403, web="<html>Access denied</html>")

    def body(tmp):
        assert _read() == BOARD
    _run(net, body, copy=BOARD)


def test_with_no_copy_an_error_body_is_refused_out_loud():
    net = _Net(api=403, web=json.dumps({"code": 500, "message": "oops"}))

    def body(tmp):
        try:
            _read()
        except F.DataUnavailable:
            pass
        else:
            raise AssertionError("an error body must not be cached as the board")
        assert not (tmp / "espn_injuries_nfl.json").exists()
    _run(net, body)


def test_with_no_copy_the_web_doors_board_is_taken():
    net = _Net(api=403, web=json.dumps(FRESH))

    def body(tmp):
        assert _read() == FRESH
    _run(net, body)


def test_both_doors_refused_still_answers_with_the_copy():
    net = _Net(api=403, web=403)

    def body(tmp):
        assert _read() == BOARD
        assert net.asked == [API, WEB]
    _run(net, body, copy=BOARD)


def test_another_host_is_never_sent_to_espns_web_door():
    net = _Net(api=403, web=json.dumps(FRESH))

    def body(tmp):
        got = F.fetch_json("https://api-web.nhle.com/v1/standings/now", "x.json", ttl=0)
        assert got == {"other": [1]}
        assert net.asked == ["https://api-web.nhle.com/v1/standings/now"]
    _run(net, body)


def test_the_nhl_starting_goalies_send_no_agent_of_ours():
    """ESPN refuses the project's own User-Agent (tests/test_espn_agent.py); the starting goalies sent it."""
    from engine.sources import nhlstarters
    sent = {}

    def fake(url, name, **kw):
        sent.update(kw, url=url)
        return {"events": []}
    saved = nhlstarters.fetch_json
    try:
        nhlstarters.fetch_json = fake
        assert nhlstarters.tonight("2026-12-08") == {}
    finally:
        nhlstarters.fetch_json = saved
    assert sent["user_agent"] is F.DEFAULT_AGENT
    assert sent["url"].startswith(F.ESPN_API_HOST)


def test_the_reason_is_written_where_the_doors_are_chosen():
    import inspect
    src = inspect.getsource(F.fetch_json)
    assert "6 days old" in src and "ESPN_WEB_HOST" in src and "not_the_feed" in src


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
