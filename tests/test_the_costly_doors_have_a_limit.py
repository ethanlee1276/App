"""The doors that cost the most work have a limit of their own.

29 December 2026, the security review: the league desk searches every trade in
a league on each open and had only the general 300 reads a minute; the team
page took a word it does not know, made the whole page and kept none of it.

Run directly: `python3 tests/test_the_costly_doors_have_a_limit.py`
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import server as S                                          # noqa: E402


class Door(S.Handler):
    def __init__(self, ip="203.0.113.5"):
        self.said, self.path, self.client_address, self.headers = [], "/api/leaguedesk", (ip, 1), {}

    def _send(self, code, body, *a, **k):
        self.said.append(code)

    def _league_desk_espn(self, league_id, user_id, query):
        self.said.append(200)


def test_the_league_desk_opens_twenty_times_a_minute_and_the_live_look_is_free():
    S._RATE.clear()
    ask = {"platform": ["espn"], "league": ["12345"]}
    d = Door()
    for _ in range(25):
        d._league_desk(ask)
    assert d.said == [200] * S.RATE_DESK_PER_MIN + [429] * (25 - S.RATE_DESK_PER_MIN), d.said
    # A league desk that ignores the live word cannot be opened past the limit by saying it.
    d._league_desk(dict(ask, live=["1"]))
    assert d.said[-1] == 429
    # The Live tab's Sleeper look is not counted: it gets as far as the league itself (a bad user is a 400).
    live = {"platform": ["sleeper"], "league": ["12345"], "live": ["1"], "user": ["not a name!"]}
    d._league_desk(live)
    assert d.said[-1] == 400
    # And somebody else's desk opens.
    other = Door("198.51.100.7")
    other._league_desk(ask)
    assert other.said == [200]
    S._RATE.clear()


def test_a_word_the_team_page_does_not_know_makes_nothing():
    was, made = S._team_made, []
    S._team_made = lambda *a, **k: made.append(a) or (200, b"{}", [], None)
    try:
        d = Door()
        d._team({"sport": ["nfl"], "team": ["Lions"], "only": ["anything"]})
        assert (d.said, made) == ([400], []), (d.said, made)
        d._team({"sport": ["nfl"], "team": ["Lions"], "only": ["schedule"], "season": ["2024"]})
        assert d.said[-1] == 200 and len(made) == 1
    finally:
        S._team_made = was
        S._RATE.clear()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
