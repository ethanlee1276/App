"""23 December 2026, before the daily videos: a video names a player and twenty people open his page together. With
nothing kept yet, each of the twenty made the whole page (0.5 to 4 s of the box's one processor each), and one address
could ask for 300 different new pages a minute. A page is made once however many ask for it at that moment, and an
address has a minute's worth of new pages; one already made is an ordinary read.

    python3 tests/test_a_page_everybody_opens_is_made_once.py
"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import server as S                                                   # noqa: E402

PAGE = json.dumps({"player": "Jalen Example", "sport": "nba", "season": [1], "games": [1]}).encode()


class _Site:
    """The real server with its four builders stood in for by slow ones that count; nothing read from or kept on disk."""

    def __init__(self, slow=0.3, fail=False):
        self.n, self.slow, self.fail, self.lock = {}, slow, fail, threading.Lock()

    def _build(self, what, answer):
        def made(*_a, **_k):
            with self.lock:
                self.n[what] = self.n.get(what, 0) + 1
            time.sleep(self.slow)
            if self.fail:
                raise OSError("the history file is busy")
            return answer
        return made

    def __enter__(self):
        put = {"_player_page_made": self._build("page", PAGE), "_gamelog_made": self._build("gamelog", PAGE),
               "_player_logs_made": self._build("logs", PAGE), "_team_made": self._build("team", (200, PAGE, None, "BOS")),
               "_player_page_whole": lambda body: True, "_player_games_stamp": lambda *a: (1, 1),
               "_team_games_stamp": lambda *a: (1, 1), "_kept_load": lambda *a: None, "_kept_save": lambda *a, **k: None}
        self.was = {k: getattr(S, k) for k in put if hasattr(S, k)}
        for k in self.was:
            setattr(S, k, put[k])
        for kept in (S._PLAYER_PAGES, S._GAMELOGS, S._PLAYER_LOGS, S._TEAM_PAGES, S._RATE):
            kept.clear()
        self.srv = S.BoundedHTTPServer(("127.0.0.1", 0), S.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_a):
        self.srv.shutdown()
        self.srv.server_close()
        for k, v in self.was.items():
            setattr(S, k, v)
        for kept in (S._PLAYER_PAGES, S._GAMELOGS, S._PLAYER_LOGS, S._TEAM_PAGES, S._RATE):
            kept.clear()

    def get(self, path, ip="203.0.113.7"):
        req = urllib.request.Request(f"http://127.0.0.1:{self.srv.server_address[1]}{path}", headers={"X-Forwarded-For": ip})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()

    def together(self, path, n=20):
        got = []
        crowd = [threading.Thread(target=lambda i=i: got.append(self.get(path, f"198.51.100.{i}"))) for i in range(n)]
        for t in crowd:
            t.start()
        for t in crowd:
            t.join()
        return got


PATHS = {"page": "/api/players/page?sport=nba&player=Jalen+Example&team=BOS",
         "gamelog": "/api/players/gamelog?sport=nba&player=Jalen+Example&team=BOS",
         "logs": "/api/players/logs?sport=nba&player=Jalen+Example&team=BOS",
         "team": "/api/team?sport=nba&team=Boston"}


def test_twenty_people_opening_one_page_are_one_build():
    with _Site() as site:
        for what, path in PATHS.items():
            got = site.together(path)
            assert [code for code, _ in got] == [200] * 20 and {body for _, body in got} == {PAGE}, (what, got[:3])
            assert site.n[what] == 1, f"{what}: {site.n[what]} builds for twenty people"
        # One season's schedule (the Schedule tab's chips) is never kept, and is one build for a crowd too.
        site.n.clear()
        site.together(PATHS["team"] + "&only=schedule&season=2024")
        assert site.n["team"] == 1, site.n
        assert S._MAKING == {}, "nothing left behind"


def test_a_build_that_fails_is_everybodys_answer_and_the_next_ask_tries_again():
    with _Site(fail=True) as site:
        got = site.together(PATHS["page"], 6)
        assert [code for code, _ in got] == [503] * 6 and site.n["page"] == 1, (got[:2], site.n)
        site.fail = False
        assert site.get(PATHS["page"]) == (200, PAGE) and S._MAKING == {}


def test_one_address_has_a_minutes_worth_of_new_pages():
    with _Site(slow=0) as site:
        codes = [site.get(f"/api/team?sport=nba&team=Team+{i}")[0] for i in range(S.RATE_BUILD_PER_MIN + 5)]
        assert codes == [200] * S.RATE_BUILD_PER_MIN + [429] * 5, codes[-8:]
        assert site.n["team"] == S.RATE_BUILD_PER_MIN
        # What is already made is still theirs to read, and nobody else pays for it.
        assert site.get("/api/team?sport=nba&team=Team+3")[0] == 200
        assert site.get("/api/team?sport=nba&team=Somebody", ip="192.0.2.9")[0] == 200


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
