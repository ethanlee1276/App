"""One game the odds feed will not answer for costs that game's new price, never the whole board.

30 December 2026, the audit of what happens when something breaks. The prop pull asks game by game, and the first
refusal (a game the feed has dropped, "too many requests", an error of its own, the credits gone half way) was raised
out of the whole pull: every price of the night off the NFL's, the NBA's, the WNBA's, college basketball's, hockey's
and baseball's board on that build, the copies of a few minutes ago unread on the disk. The one request for a league's
game lines did the same to college football's board, and so did the free list of the night's games.

Run directly: `python3 tests/test_one_games_failed_ask_is_not_the_whole_boards.py`
"""
import contextlib
import datetime as dt
import io
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import cfb_build as C                                                     # noqa: E402
import nba_build as N                                                     # noqa: E402
from engine import linemoves as LM, oddsbudget as B, pricedplayers as PP  # noqa: E402
from engine.sources import oddsapi as O                                   # noqa: E402

KICK = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
CLUBS = (("BOS", "Boston Celtics", "MIA", "Miami Heat", "Jaylen Brown"),
         ("DEN", "Denver Nuggets", "UTA", "Utah Jazz", "Jamal Murray"),
         ("LAL", "Los Angeles Lakers", "PHX", "Phoenix Suns", "Austin Reaves"),
         ("NYK", "New York Knicks", "CHI", "Chicago Bulls", "Jalen Brunson"),
         ("OKC", "Oklahoma City Thunder", "DAL", "Dallas Mavericks", "Jalen Williams"))
os.environ["ODDS_API_KEY"] = "k"
for _k in ("ODDS_API_KEY_2", "ODDS_API_KEYS"):
    os.environ.pop(_k, None)


def _game(i, ml=-150):
    _h, home, _a, away, man = CLUBS[i]
    return {"id": f"e{i}", "commence_time": KICK, "home_team": home, "away_team": away, "bookmakers": [
        {"key": "draftkings", "markets": [
            {"key": "h2h", "outcomes": [{"name": home, "price": ml}, {"name": away, "price": 130}]},
            {"key": "player_points", "outcomes": [
                {"name": "Over", "description": man, "price": -110, "point": 22.5},
                {"name": "Under", "description": man, "price": -110, "point": 22.5}]}]}]}


class _Resp(io.BytesIO):
    headers = {"x-requests-remaining": "900", "x-requests-used": "100", "x-requests-last": "4"}


def _refusal(code, body):
    return lambda url: urllib.error.HTTPError(url, code, "no", {}, io.BytesIO(body))


REFUSALS = {"game gone": _refusal(404, b'{"error_code": "EVENT_NOT_FOUND"}'), "busy": _refusal(429, b"slow down"),
            "down": _refusal(500, b"oops"), "gateway": _refusal(503, b"<html>"), "forbidden": _refusal(403, b"no"),
            "credits gone": _refusal(401, b'{"error_code": "OUT_OF_USAGE_CREDITS"}'),
            "no answer": lambda url: TimeoutError("timed out")}


class _Feed:
    """The feed for ``n`` games; ``fails`` says which addresses it refuses (by a piece of the path) and how. Every
    file it leaves behind is its own, and a good pull an hour old is on the disk unless ``kept`` is False."""

    def __init__(self, n=3, fails=None, how="down", kept=True, league="nba"):
        self.n, self.fails, self.how, self.had, self.league = n, fails, how, kept, league
        self.asked, self.snaps = [], 0

    def _open(self, req, timeout=None):
        path = req.full_url.split("?")[0]
        self.asked.append(path)
        if self.fails and self.now and any(path.endswith(f) for f in self.fails):
            raise REFUSALS[self.how](req.full_url)
        ml = -170 if self.now else -150                    # the new price, and the one of an hour ago
        if path.endswith("/events"):
            data = [{k: v for k, v in _game(i).items() if k != "bookmakers"} for i in range(self.n)]
        elif "/events/" in path:
            data = _game(int(path.split("/events/e")[1].split("/")[0]), ml)
        else:
            data = [_game(i, ml) for i in range(self.n)]
        return _Resp(json.dumps(data).encode())

    def slate(self):
        s = N._Slate([N._Game(h, a, KICK) for h, _hn, a, _an, _m in CLUBS[:self.n]],
                     [N._Prop(m, "pts", h) for h, _hn, _a, _an, m in CLUBS[:self.n]])
        s.date = KICK[:10]
        return s

    def pull(self, **kw):
        slate = self.slate()
        with contextlib.redirect_stdout(io.StringIO()):
            return O.apply_odds_to_slate(slate, sport="nba", ttl=300, **kw), slate

    def __enter__(self):
        self.dir = Path(tempfile.mkdtemp())
        self.was = (urllib.request.urlopen, O.CACHE_DIR, B.STATE_PATH, B.SPEND_LOG, LM.record_snapshots, PP.Tracker.save)
        urllib.request.urlopen = self._open
        O.CACHE_DIR, B.STATE_PATH, B.SPEND_LOG = self.dir, self.dir / "b.json", self.dir / "s.jsonl"
        LM.record_snapshots = lambda *a, **k: setattr(self, "snaps", self.snaps + 1)
        PP.Tracker.save = lambda *a, **k: None
        self.now = False
        if self.had:
            self.pull()
            O.fetch_sport_odds("nba", cache_tag="lines")
            O.fetch_sport_odds("cfb")
            hour = time.time() - 3600
            for p in self.dir.glob("odds_*.json"):
                os.utime(p, (hour, hour))
        self.now, self.asked, self.snaps = True, [], 0
        return self

    def __exit__(self, *a):
        (urllib.request.urlopen, O.CACHE_DIR, B.STATE_PATH, B.SPEND_LOG, LM.record_snapshots, PP.Tracker.save) = self.was


def test_the_other_games_get_tonights_prices_and_that_one_keeps_its_last():
    for how in REFUSALS:
        with _Feed(fails=["/events/e1/odds"], how=how) as f:
            res, slate = f.pull()
            assert [g.home_ml for g in slate.games] == [-170, -150, -170], (how, [g.home_ml for g in slate.games])
            assert res.matched == 3 and res.asks_failed == 1 and res.from_cache is False, (how, res)
            ages = [g.price_age_s for g in slate.games]
            assert ages[0] < 60 and 3500 < ages[1] < 3800 and ages[2] < 60, (how, "its hour is not on it", ages)


def test_a_game_never_priced_is_the_only_one_without_a_price():
    with _Feed(fails=["/events/e1/odds"], how="game gone", kept=False) as f:
        res, slate = f.pull()
        assert [bool(g.home_ml) for g in slate.games] == [True, False, True] and res.cache_misses == 1, res


def test_a_feed_that_is_down_is_asked_three_times_and_the_last_pull_stands():
    for how in ("down", "no answer", "credits gone"):
        with _Feed(n=5, fails=["/odds", "/events"], how=how) as f:
            res, slate = f.pull()
            assert [g.home_ml for g in slate.games] == [-150] * 5 and res.matched == 5, (how, res)
            assert sum("/events/" in p for p in f.asked) == O.ASKS_FAILED_MAX, (how, f.asked)
            assert res.from_cache is True and f.snaps == 0, (how, "an old price went into the line history as new")
        with _Feed(n=5, fails=["/odds", "/events"], how=how, kept=False) as f:
            try:
                f.pull()
            except O.OddsAPIError:
                pass
            else:
                raise AssertionError((how, "nothing bought, nothing kept, and nobody is told"))


def test_the_list_of_games_can_fail_too():
    for how in REFUSALS:
        with _Feed(fails=["/events"], how=how) as f:
            res, slate = f.pull()
            assert [g.home_ml for g in slate.games] == [-170] * 3 and not res.asks_failed, (how, res)


def test_a_leagues_one_request_that_fails_leaves_the_last_lines_up():
    for how in ("down", "busy", "no answer", "credits gone"):
        with _Feed(fails=["/odds"], how=how) as f:
            with contextlib.redirect_stdout(io.StringIO()):
                slate = f.slate()
                res = O.apply_board_lines_to_slate(slate, sport="nba")
                games = [{"game_id": f"g{i}", "home": h, "away": a, "date": KICK[:10], "kickoff": KICK}
                         for i, (h, _hn, a, _an, _m) in enumerate(CLUBS[:3])]
                names = {full: code for h, hn, a, an, _m in CLUBS for code, full in ((h, hn), (a, an))}
                real = C.cfbdata.resolve_team
                C.cfbdata.resolve_team = lambda raw, lookup: names.get(raw)
                try:
                    priced, note = C.attach_odds(games, {}, cache_only=False)
                finally:
                    C.cfbdata.resolve_team = real
            assert res.games_priced == 3 and res.from_cache and 3500 < slate.games[0].price_age_s < 3800, (how, res)
            assert len(priced) == 3 and priced["g0"]["moneyline"] == (-150, 130), (how, note)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
