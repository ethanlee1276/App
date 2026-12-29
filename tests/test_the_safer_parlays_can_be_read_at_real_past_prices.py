"""The safer parlays at the books' real past prices (engine/saferpast, 29 December 2026): a read the owner runs by hand.

The replay behind the safer versions worked its easier numbers' prices out, so whether they make money is not known. The
odds feed sells the past, at 10 credits a kind of bet a game. What these hold:

  * it buys each game's list once, at the minute its parlays went up, and only the kinds of bet its legs are;
  * it says what that comes to and spends nothing until it is told yes, and never past its budget;
  * the safer version is the page's own rule on those prices, read off each man's real number;
  * a game it could not price is counted and said, never read as a loss;
  * the give or take counts games, not parlays, and the journal is not written to.

    python3 tests/test_the_safer_parlays_can_be_read_at_real_past_prices.py
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import oddsbudget, parlayledger as PL, saferlines as SL, saferpast as SP, sliplive  # noqa: E402
from engine.sources import oddshistory as oh                                                    # noqa: E402

J = __import__("test_a_parlay_has_a_safer_version")                  # its made-up game and its graded journal

EASIER = {"Malik Nabers": 3.5, "Isaiah Likely": 2.5, "Jayden Daniels": 14.5, "Cam Skattebo": 10.5, "Chig Okonkwo": 1.5}
KEY = {"receptions": "player_receptions_alternate", "rush_yds": "player_rush_yds_alternate",
       "rush_att": "player_rush_attempts_alternate"}


def _night():
    """The game's six parlays on a journal, every man one short of our number and over the easier one."""
    _b, x = J._built()
    conn = J._conn()
    PL.log_game_parlays(conn, {"games": [x]}, "nfl", "2026-W16")
    men = {l["player"]: l for t in x["threes"] + x["twos"] for l in t["legs"]}
    J._grade(conn, {p: l["line"] - (0.5 if l["market"] in ("receptions", "rush_att") else 4.5) for p, l in men.items()})
    return conn, men


class Feed:
    """The past-price endpoints, answering from here; ``left`` is the month's credits as the feed counts them."""

    def __init__(self, men, start="2099-01-01T18:00:00Z", listed=True, empty=False, left=5000):
        self.men, self.start, self.listed, self.empty, self.left, self.calls = men, start, listed, empty, left, []

    def events(self, sport, when, api_key=None):
        self.calls.append(("events", sport, when))
        self.left -= 1
        games = [{"id": "later", "home_team": "New York Giants", "away_team": "Washington Commanders",
                  "commence_time": "2099-06-01T18:00:00Z"},
                 {"id": "ev1", "home_team": "New York Giants", "away_team": "Washington Commanders",
                  "commence_time": self.start}]
        return SimpleNamespace(data=games if self.listed else [])

    def odds(self, event_id, sport, when, markets=None, books=None, api_key=None):
        self.calls.append(("odds", event_id, when, tuple(markets), tuple(books)))
        self.left -= 10 * len(markets)
        if self.empty:
            return SimpleNamespace(data={"bookmakers": []})
        made = []
        for book, price in (("fanduel", -410), ("draftkings", -390)):
            of: dict = {}
            for p, l in self.men.items():
                of.setdefault(KEY[l["market"]], []).append(
                    {"name": "Over", "description": p, "point": EASIER[p], "price": price})
            made.append({"key": book, "markets": [{"key": k, "outcomes": v} for k, v in of.items() if k in markets]})
        return SimpleNamespace(data={"bookmakers": made})


def _run(conn, feed, *argv, answer="y"):
    """main() on ``conn`` with the feed answered from here: what it said."""
    said, asked = [], []
    was = oh.fetch_historical_events, oh.fetch_historical_event_odds, oddsbudget.load
    oh.fetch_historical_events, oh.fetch_historical_event_odds = feed.events, feed.odds
    oddsbudget.load = lambda *a, **k: SimpleNamespace(remaining=feed.left, last_seen_iso="2026-12-29T00:00:00")
    try:
        assert SP.main(["nfl", *argv], conn=conn, ask=lambda q: asked.append(q) or answer, log=said.append) == 0
    finally:
        oh.fetch_historical_events, oh.fetch_historical_event_odds, oddsbudget.load = was
    return "\n".join(said), asked


def test_it_buys_what_the_legs_are_at_the_minute_they_went_up():
    conn, men = _night()
    feed = Feed(men)
    _run(conn, feed)
    ts = conn.execute("SELECT MAX(ts) FROM parlays").fetchone()[0]
    at = SP._utc(ts)
    assert feed.calls == [("events", "nfl", at),
                          ("odds", "ev1", at, tuple(sorted({KEY[l["market"]] for l in men.values()})),
                           ("fanduel", "draftkings"))], feed.calls
    assert at.endswith("00Z") and len(at) == 20, at
    # The journal's stamps are the box's own clock, five hours behind the feed's.
    was = os.environ.get("TZ")
    os.environ["TZ"] = "EST5"
    time.tzset()
    try:
        assert SP._utc("2026-12-28T19:00:41") == "2026-12-29T00:00:00Z"
    finally:
        os.environ.pop("TZ")
        if was is not None:
            os.environ["TZ"] = was
        time.tzset()
    # A kind of bet the feed sells no easier numbers of is not asked for: interceptions.
    legs = [{"market": "pass_int"}, {"market": "receptions"}]
    want = SP.asks("nfl", [{"day": "2026-12-27", "grade": "NYG@DET", "ts": ts, "legs": legs}])
    assert want[("2026-12-27", "NYG@DET")]["keys"] == [KEY["receptions"]] and SP.cost(want) == 11, want
    assert SP.asks("nfl", [{"day": "2026-12-27", "grade": "NYG@DET", "ts": ts, "legs": legs[:1]}]) == {}


def test_nothing_is_spent_until_it_is_told_yes():
    conn, men = _night()
    for argv, answer in (((), "n"), ((), ""), (("--dry-run",), "y")):
        feed = Feed(men)
        said, asked = _run(conn, feed, *argv, answer=answer)
        assert feed.calls == [] and feed.left == 5000 and "about 31 credits" in said, (argv, said)
        assert bool(asked) == (not argv), "a dry run asks nothing"
    feed = Feed(men)
    said, asked = _run(conn, feed, "--yes")
    assert not asked and feed.left == 5000 - 31 and "went down by 31" in said, said
    # Past the budget nothing is bought, and it is said.
    feed = Feed(men)
    said, _ = _run(conn, feed, "--budget", "20")
    assert feed.left == 5000 and "1 game left for another run: the budget was reached" in said, said


def test_the_budget_holds_whatever_the_count_of_credits_does():
    """The count is a file the site writes as it buys: it can be missing, or go up when the month turns over."""
    _conn, men = _night()
    keys = sorted(KEY.values())[:2]
    want = {(f"2026-12-{d}", "WAS@NYG"): {"at": f"2026-12-{d}T18:00:00Z", "keys": keys} for d in range(10, 20)}
    assert SP.cost(want) == 210

    def buy(feed, budget, state):
        was = oh.fetch_historical_events, oh.fetch_historical_event_odds, oddsbudget.load, time.sleep
        oh.fetch_historical_events, oh.fetch_historical_event_odds = feed.events, feed.odds
        oddsbudget.load, time.sleep = state, lambda s: None
        try:
            return SP.buy("nfl", want, [], budget, log=lambda s: None)
        finally:
            oh.fetch_historical_events, oh.fetch_historical_event_odds, oddsbudget.load, time.sleep = was

    seen = lambda left: SimpleNamespace(remaining=left, last_seen_iso="2026-12-29T00:00:00")            # noqa: E731
    feed = Feed(men)
    got, said, missed = buy(feed, 100, lambda *a, **k: seen(feed.left))
    assert (len(got), said, 5000 - feed.left) == (4, 84, 84), (len(got), said, feed.left)
    # No count to read: nothing is bought, and it says why.
    feed = Feed(men)
    got, said, missed = buy(feed, 100, lambda *a, **k: SimpleNamespace(remaining=0, last_seen_iso=""))
    assert not got and feed.left == 5000 and "could not be read" in next(iter(missed)), (missed, feed.left)
    # …with no budget to keep, it goes ahead: the whole was said and answered yes to.
    feed = Feed(men)
    assert len(buy(feed, 0, lambda *a, **k: SimpleNamespace(remaining=0, last_seen_iso=""))[0]) == 10
    # The month turns over after the second game: what was spent before it still counts.
    feed = Feed(men)
    got, said, missed = buy(feed, 100, lambda *a, **k: seen(feed.left + (20000 if feed.left < 4960 else 0)))
    assert 63 <= 5000 - feed.left <= 105 and len(got) < 6, (len(got), said, 5000 - feed.left)
    # The first game of a day carries that day's list too, and a budget one short of the two stops before it.
    feed = Feed(men)
    assert not buy(feed, 20, lambda *a, **k: seen(feed.left))[0] and feed.left == 5000


def test_the_safer_ones_are_the_pages_own_rule_on_those_prices():
    conn, men = _night()
    tix = SP.tickets(conn, "nfl", "2020-01-01")
    assert len(tix) == 6 and all(len(t["legs"]) in (2, 3) for t in tix)
    feed = Feed(men)
    body = feed.odds("ev1", "nfl", "x", markets=list(KEY.values()), books=SP.BOOKS).data
    index = SP.index_of(body, "nfl", [l for t in tix for l in t["legs"]])
    rows, without = SP.replay(tix, {(tix[0]["day"], "WAS@NYG"): index})
    assert len(rows) == 6 and without == 0
    for t, r in zip(tix, rows):
        board = sliplive.quote_index({"recommendations": [
            {"player": p, "market": l["market"],
             "all_lines": [{"book": "DraftKings", "line": l["line"], "over_odds": l["odds"], "under_odds": 0}],
             "alt_lines": [{"book": b, "line": EASIER[p], "over_odds": o, "under_odds": 0}
                           for b, o in (("FanDuel", -410), ("DraftKings", -390))]} for p, l in men.items()]})
        v = SL.version(t["legs"], board, t["modeled_joint"], t["independent_joint"])
        assert (r["book"], r["chance"]) == (v["book"], v["joint"]) == ("DraftKings", v["joint"]), (r, v)
        # Every man fell between the two numbers: ours lost, the safer one landed at its legs' prices multiplied.
        assert r["posted"][0] is False and r["safer"][0] is True and abs(r["safer"][1] - v["dec"]) < 1e-3, (r, v)
    said, _ = _run(conn, Feed(men))
    assert "6 have a safer version" in said and "won 0 of 100" in said and "won 100 of 100" in said, said
    assert "lost: 100 of 100 as posted, 0 of 100 as the safer version" in said, said
    # The leg's own posted price stands where a man has no easier number: his ticket keeps him at ours.
    only = {p: l for p, l in men.items() if p != "Malik Nabers"}
    body = Feed(only).odds("ev1", "nfl", "x", markets=list(KEY.values()), books=SP.BOOKS).data
    index = SP.index_of(body, "nfl", [l for t in tix for l in t["legs"]])
    t = next(t for t in tix if any(l["player"] == "Malik Nabers" for l in t["legs"]))
    v = SL.version(t["legs"], index, t["modeled_joint"], t["independent_joint"])
    assert v and [m["moved"] for l, m in zip(t["legs"], v["legs"]) if l["player"] == "Malik Nabers"] == [False], v


def test_a_game_it_could_not_price_is_said_and_never_read_as_a_loss():
    conn, men = _night()
    for feed, why in ((Feed(men, listed=False), "not on the feed's list of that day's games"),
                      (Feed(men, empty=True), "no easier numbers on file at that minute"),
                      (Feed(men, start="2020-01-01T00:00:00Z"), "already under way when its parlays were filed")):
        said, _ = _run(conn, feed)
        assert f"1 game {why}." in said and "0 have a safer version" in said and "won" not in said, said
    refused = Feed(men)

    def no(*a, **k):
        raise oh.OddsAPIError("422 INVALID_MARKET")
    refused.odds = no
    said, _ = _run(conn, refused)
    assert "1 game refused by the feed (422 INVALID_MARKET)." in said, said


def test_the_give_or_take_counts_games():
    """Twelve parlays in two games that each went one way are two results, not twelve."""
    row = lambda game, won: {"game": game, "kind": "two", "chance": 0.6, "book": "FanDuel",            # noqa: E731
                             "posted": (False, 2.0), "safer": (won, 1.5)}
    rows = [row("a", True) for _ in range(6)] + [row("b", False) for _ in range(6)]
    s = SP.summary(rows)
    assert (s["n"], s["games"], s["won"]) == (12, 2, (0.0, 0.5)) and s["none_won"] == (1.0, 0.5), s
    assert abs(s["net"][1] - (6 * 0.5 - 6) / 12) < 1e-9 and abs(s["gap"] - 0.75) < 1e-9, s
    alone = SP.summary([dict(r, game=i) for i, r in enumerate(rows)])
    assert s["give"] > 2 * alone["give"] > 0, (s["give"], alone["give"])
    # The smallest cut a book takes comes off what a won one pays, by how many legs it has.
    three = SP.summary([dict(row("a", True), kind="three"), dict(row("b", True), kind="three")])
    assert abs(three["cut_net"][1] - (1.5 * 0.88 - 1)) < 1e-9 and abs(three["net"][1] - 0.5) < 1e-9, three


def test_the_journal_is_only_read():
    conn, men = _night()
    path = conn.execute("PRAGMA database_list").fetchone()[2]
    conn.commit()
    before = "\n".join(conn.iterdump())
    from engine import ledger
    was, ledger.DEFAULT_DB = ledger.DEFAULT_DB, path
    try:
        said, _ = _run(None, Feed(men))
    finally:
        ledger.DEFAULT_DB = was
    assert "6 have a safer version" in said, said
    assert "\n".join(conn.iterdump()) == before
    assert os.path.exists(path)


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
        print("ok", name)
    print(f"\n{len(tests)} tests passed.")
