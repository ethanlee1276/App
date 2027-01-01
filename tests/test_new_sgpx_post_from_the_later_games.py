"""New SGPX day parlays post from the later games once earlier ones start (engine/sgpx.later_tickets, 24 December 2026).

The owner: "new parlays can replace them if there is later games in the day that can be parlayed with other later games
in the day", "fill with other game report parlays and picks just how we select the other parlays and picks, I don't
want too just force random parlays", and "some games picks will be posted while others won't be since it won't be close
enough too game time so figure that out too". What these hold, whole days replayed build by build:

  * a college Saturday: nothing new until every game of the next window has posted its picks, the page saying when;
    then a set of the day's size, numbered on, from games still to start, each across windows or marked; a posted one
    never changes;
  * games that cannot wait for a much later window's picks go up as the first ones tip, at whatever minute the build
    lands, and no time is said for tickets that will not come;
  * a game still to post is waited for, ticket by ticket, when its picks will be up with time left to bet, and gives its
    leg as built, said so and beside one that has posted, when they will not;
  * a night of staggered tips: one set a window started, never more than the day's size open, no ticket twice, a leg on
    no more of the day's tickets than the caps allow, those with time to bet them first;
  * one game that has posted keeps its place beside a big night slate that has not;
  * no leg its report did not pick (gameparlays "filler"), under the 60% a report builds a leg to, of a player ruled out
    since (a build drops his rows: his game's own injury list names him), that the books have taken down or moved off its
    number, or against a leg already up; a line that moved is the same bet; and where nothing else is left no ticket is;
  * nothing is promised from games no book has priced a prop in, and nothing waits for them;
  * one window under way with games still to tip combines those; one window still to start makes none of its own;
  * QB_SGPX_LATER off posts none, and each is journaled with the day's, marked "later".

    python3 tests/test_new_sgpx_post_from_the_later_games.py
"""
from __future__ import annotations

import datetime as dt
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())
os.environ.pop("QB_SGPX_LATER", None)

# THREE OF EACH, AS THIS FILE'S RULES WERE WRITTEN: since the owner's yes of 28 December 2026 engine/parlayplan says how
# many a game posts and which stay off (tests/test_fewer_parlays_where_the_record_says_so.py holds that).
import os as _plan_os                                                                       # noqa: E402
for _rule in ("QB_ONE_PAIR", "QB_FEWER_PARLAYS", "QB_NO_DAY_TD", "QB_NO_BOWL_TD", "QB_NO_ARGUED_LEGS",
              "QB_LIKELIEST_LEGS"):
    _plan_os.environ[_rule] = "off"
from engine import gameparlays as GP, sgpx as S                      # noqa: E402

N = __import__("test_the_nbas_sgpx_are_all_up_before_the_first_tip")  # its slate, legs and builds

UTC = dt.timezone.utc
SATURDAY = ([(f"A{i}", f"H{i}", "12:00") for i in range(4)] + [(f"B{i}", f"J{i}", "15:30") for i in range(3)]
            + [("B3", "J3", "16:00")] + [(f"C{i}", f"K{i}", "19:00") for i in range(3)])
TIPS = ([(f"A{i}", f"H{i}", "19:00") for i in range(5)] + [("A6", "H6", "19:30"), ("A7", "H7", "19:30")]
        + [(f"B{i}", f"J{i}", "20:00") for i in range(4)] + [("B5", "J5", "20:30"), ("C1", "K1", "21:30")])


def _at(clock):
    h, m = map(int, clock.split(":"))
    return N._et(h, m)


class Day:
    """One league's day, built at each clock in turn, its kept file carried from build to build."""

    def __init__(self, sport, slate, filler=(), change=None, board=None, unpriced=(), on_game=None):
        self.sport, self.slate, self.out, self.filler = sport, slate, N._out(), set(filler)
        self.unpriced, self.on_game = set(unpriced), on_game  # (games no book prices; what the board's own game holds)
        self.change, self.board = change, board              # (a leg's own change; more of the board a build reads)
        self.start = {f"{a}@{h}": _at(t) for a, h, t in slate}

    def build(self, clock):
        was_game, was_ticket = N._game, GP.ticket

        def game(a, h, t, i):
            x = was_game(a, h, "00:00", i)
            x["kickoff"] = _at(t).strftime("%Y-%m-%dT%H:%MZ")
            for tk in x["threes"] + x["twos"]:
                for leg in tk["legs"]:
                    if f"{a}@{h}" in self.filler:
                        leg["filler"] = True
                    if self.change:
                        self.change(leg)
            if t in self.unpriced:                            # as gameparlays.build leaves a game with no priced prop
                x.update(threes=[], twos=[], no_props="no_props_priced")
            return x

        def attach(res, *args, **kw):
            res.update(self.board or {})
            for g in res["games"]:
                g.update((self.on_game or {}).get(f"{g['away']}@{g['home']}") or {})
            return was_attach(res, *args, **kw)
        was_attach = S.attach
        N._game, GP.ticket, S.attach = game, N._pair, attach
        try:
            self.entries = N._build(self.sport, self.out, _at(clock), self.slate)
        finally:
            N._game, GP.ticket, S.attach = was_game, was_ticket, was_attach
        self.day = next((e for e in self.entries if e.get("day")), {})
        return self.day

    def tickets(self, later=None):
        return [t for k in S.KINDS for t in self.day.get(k) or [] if later is None or bool(t.get("later")) == later]

    def open(self, kind):
        return [t for t in self.day.get(kind) or [] if not t.get("begun")]


def _who(t):
    return sorted((leg["player"], leg["market"]) for leg in t["legs"])


def test_a_college_saturday_waits_for_the_next_windows_picks_then_posts_a_set():
    d = Day("cfb", SATURDAY)
    d.build("10:35")
    first = [_who(t) for t in d.tickets()]
    assert len(first) == 6 and not d.tickets(later=True), "the day's own set, before noon"
    for clock in ("12:05", "14:05", "14:25"):                     # the 4 PM game posts its picks at 2:30
        day = d.build(clock)
        assert not d.tickets(later=True), (clock, "not while a game of the next window has still to post")
        assert day["next_note"] == ("New SGPX day parlays from Monday's later games post once the games starting at "
                                    "Mon 3:30 PM ET have posted their own picks, about Mon 2:30 PM ET"), day
        assert {"type": "p", "text": day["next_note"] + "."} in day["blocks"], day["blocks"]
        cards = [c for b in day["blocks"] if b.get("type") == "parlays" for c in b["items"]]
        assert cards and all(c["leaves_at"] > c["starts_at"] for c in cards), "listed only for a game still to start"
    day = d.build("14:35")
    new = d.tickets(later=True)
    assert [len(d.open(k)) for k in ("props", "props2")] == [3, 3] and len(new) == 6 and "next_note" not in day
    window = {g: t for (a, h, t) in SATURDAY for g in [f"{a}@{h}"]}
    late = {"15:30", "16:00"}
    for t in new:
        clocks = {window[leg["sgpx_game"]] for leg in t["legs"]}
        assert "12:00" not in clocks and clocks & late and "19:00" in clocks, ("the later windows', across them", clocks)
        early = {leg["sgpx_game"] for leg in t["legs"] if leg.get("sgpx_early")}
        assert early and all(window[g] == "19:00" for g in early), "the 7 PM games post at 5:30, too late to wait for"
        assert t["caveats"][0].startswith("Picked before ") and t["posted_at"] == "2030-12-16T19:35:00Z", t["caveats"]
    cards = [c for b in day["blocks"] if b.get("type") == "parlays" for c in b["items"]]
    assert [c["title"] for c in cards][:3] == ["SGPX day parlay 4", "SGPX day parlay 5", "SGPX day parlay 6"], cards
    assert day["blocks"][0]["text"].startswith("Our strongest picks from Monday's games still to start, combined")
    up = [_who(t) for t in new]
    d.build("15:00")
    assert [_who(t) for t in d.tickets(later=True)] == up, "posted once, never changed"
    assert [_who(t) for t in d.tickets(later=False)] == first, "and the day's first stay as posted, for the Live tab"
    d.build("17:35")                                              # 3:30's have started; the 7 PM games have posted
    assert [_who(t) for t in d.tickets(later=True)] == up, "one window left makes its own tickets, not the day's"


def test_games_that_cannot_wait_for_a_late_window_go_up_as_the_first_ones_tip():
    # 7:00, 7:30 and 10:00: the 10:00 games post at 8:30, long after the 7:30 ones start.
    slate = [(f"A{i}", f"H{i}", "19:00") for i in range(3)] + [("B0", "J0", "19:30"), ("B1", "J1", "19:30"),
                                                               ("C0", "K0", "22:00"), ("C1", "K1", "22:00")]
    for first in range(1, S.BUILD_GAP_MIN + 1):
        d = Day("nhl", slate)
        d.build("18:05")
        d.build("18:50")
        for m in range(60 * 19 + first, 60 * 21, S.BUILD_GAP_MIN):
            day = d.build(f"{m // 60}:{m % 60:02d}")
            assert "next_note" not in day, ("the 10:00 games alone make no day ticket", m, day.get("next_note"))
        new = d.tickets(later=True)
        assert len(new) == 6, (first, len(new))
        for t in new:
            assert min(d.start[leg["sgpx_game"]] for leg in t["legs"]) == _at("19:30"), _who(t)
            assert not any(leg.get("sgpx_early") for leg in t["legs"]), "the 7:30 games' own posted picks"
    # Two such windows: the 7:30 games' set does not spend the one the next window's picks bring.
    d = Day("nhl", slate + [("D0", "L0", "23:30")])
    d.build("18:05")
    day = d.build("19:05")
    assert len(d.tickets(later=True)) == 6 and "next_note" not in day, "with its own tickets open it says nothing"
    assert d.build("19:35")["next_note"].endswith("the games starting at Mon 10:00 PM ET have posted their own picks, "
                                                  "about Mon 8:30 PM ET"), d.day
    d.build("20:35")
    assert len(d.tickets(later=True)) == 12, len(d.tickets(later=True))


def test_nothing_is_promised_from_games_no_book_has_priced():
    # College basketball lists every game and prices a few: noon's and 2:30's here, none of 5:00's or 7:30's.
    slate = ([(f"A{i}", f"H{i}", "12:00") for i in range(3)] + [(f"B{i}", f"J{i}", "14:30") for i in range(3)]
             + [(f"C{i}", f"K{i}", "17:00") for i in range(3)] + [(f"D{i}", f"L{i}", "19:30") for i in range(3)])
    notes = {}
    for priced, unpriced in (("two", ("17:00", "19:30")), ("all", ())):
        d = Day("cbb", slate, unpriced=unpriced)
        for clock in ("10:35", "12:10", "13:05", "14:35", "15:35"):
            notes[priced, clock] = d.build(clock).get("next_note")
        notes[priced] = len(d.tickets(later=True))
    assert notes["all", "12:10"] and notes["all"], notes
    assert not any(notes["two", c] for c in ("12:10", "13:05", "14:35", "15:35")) and not notes["two"], notes
    # Beside an unpriced game that posts later, a priced one's tickets do not wait.
    slate = [("A0", "H0", "17:00"), ("A1", "H1", "17:00"), ("B0", "J0", "18:30"), ("B1", "J1", "18:30"),
             ("C0", "K0", "21:00"), ("C1", "K1", "21:00"), ("X0", "Y0", "18:45")]
    d = Day("cbb", slate, unpriced=("18:45",))
    d.build("15:35")
    d.build("17:05")
    assert d.tickets(later=True), d.day.get("next_note")


def test_waiting_is_judged_ticket_by_ticket():
    # The 8:15 game posts at 6:45: in time for a ticket starting at 7:45, too late for one starting at 7:00.
    d = Day("cfb", [("A0", "H0", "17:00"), ("A1", "H1", "17:00"), ("B0", "J0", "19:00"), ("B1", "J1", "19:45"),
                    ("C0", "K0", "20:15")])
    d.build("15:35")
    d.build("17:05")
    assert not d.tickets(later=True) and d.day["next_note"].endswith("about Mon 6:15 PM ET"), d.day
    d.build("18:20")
    early = [t for t in d.tickets(later=True) if any(leg.get("sgpx_early") for leg in t["legs"])]
    assert early and all("B0@J0" in {leg["sgpx_game"] for leg in t["legs"]} for t in early), [_who(t) for t in early]
    assert all(any(not leg.get("sgpx_early") for leg in t["legs"]) for t in early), "always beside one that has posted"


def test_one_posted_game_keeps_its_place_beside_a_big_night_slate():
    # The 4:05 game's legs are the least likely on the board, and every ticket before the night needs one.
    slate = [("A0", "H0", "13:05"), ("A1", "H1", "13:05")] + [(f"C{i}", f"K{i}", "19:05") for i in range(9)]
    d = Day("mlb", slate + [("B0", "J0", "16:05")],
            change=lambda leg: leg["player"].startswith("J0 ") and leg.update(p=0.61))
    d.build("11:45")
    d.build("14:40")
    new = d.tickets(later=True)
    assert len(new) >= 4 and all("B0@J0" in {leg["sgpx_game"] for leg in t["legs"]} for t in new), len(new)


def test_new_ones_go_beside_the_ones_still_open():
    # A first window of 5:30 and 6:10: the day's first set keeps tickets with no leg of the 5:30 game, still open once it
    # starts. (Every ticket has a leg from a game that has posted since 25 December 2026, so a window of one game, as
    # this day had, leaves none open.)
    a, b, c = ("A0", "H0", "17:30"), ("B0", "J0", "19:00"), ("C0", "K0", "20:45")
    a2 = ("A1", "H1", "18:10")
    for slate in ([a, a2, b, c], [c, a, a2, b, ("B1", "J1", "19:00"), ("B2", "J2", "19:00")]):
        d = Day("cfb", slate)
        d.build("16:45")
        d.build("17:35")
        assert [k for k in ("props", "props2") if {bool(t.get("later")) for t in d.open(k)} == {True, False}], (
            {k: [(bool(t.get("later")), _who(t)) for t in d.open(k)] for k in ("props", "props2")})
        for k in ("props", "props2"):
            mine = [set(map(tuple, _who(t))) for t in d.open(k)]
            assert all(len(x & y) <= S.MAX_SHARED for i, x in enumerate(mine) for y in mine[i + 1:]), (k, mine)
            uses = [sum(leg in x for x in mine) for leg in set().union(*mine)]
            assert max(uses) <= S.MAX_USES and len(mine) <= S.PER_KIND, (k, uses)


def _sets_only(fn):
    """The sets alone, without the ticket a game with none gets (test_every_game_left_is_on_one_to_bet)."""
    def run():
        os.environ[S.COVER_ENV] = "off"
        try:
            fn()
        finally:
            os.environ.pop(S.COVER_ENV)
    run.__name__ = fn.__name__
    return run


@_sets_only
def test_a_staggered_night_gets_one_set_a_window_started():
    d = Day("nba", TIPS)
    d.build("18:05")
    lead = dt.timedelta(minutes=S.LATER_LEAD_MIN)
    seen: dict = {}
    for clock in ("19:05", "19:15", "19:35", "19:50", "20:05", "20:20", "20:35", "21:05", "21:35"):
        d.build(clock)
        for k in ("props", "props2"):
            assert len(d.open(k)) <= S.PER_KIND, (clock, k)
            uses: dict = {}
            for t in d.day[k]:                               # all day, the ones under way counted too
                for i in _who(t):
                    uses[i] = uses.get(i, 0) + 1
            assert max(uses.values(), default=0) <= S.LATER_USES, (clock, k, uses)
            still = [i for t in d.open(k) for i in _who(t)]  # and no more than two of those still to be bet
            assert max((still.count(i) for i in still), default=0) <= S.MAX_USES, (clock, k, still)
        for t in d.tickets(later=True):
            seen.setdefault(str(_who(t)), clock)
            if seen[str(_who(t))] == clock:
                first = min(d.start[leg["sgpx_game"]] for leg in t["legs"])
                assert first >= _at(clock) + lead, (clock, _who(t))
                assert clock != "19:05" or first >= _at("20:00"), ("an hour to bet, not the 7:30 tips'", _who(t))
    new = d.tickets(later=True)
    assert len(new) == len(seen) == 12, ("two windows started with games left: two sets", len(new), len(seen))
    assert sorted({t["later"] for t in new}) == ["2030-12-17T00:00Z", "2030-12-17T01:00Z"]
    every = [str(_who(t)) for t in d.tickets()]
    assert len(set(every)) == len(every), "no ticket posted twice"


NINE = [("LAC", "CLE", "15:00"), ("MIL", "ATL", "15:00"), ("ORL", "IND", "15:30"), ("SAS", "CHA", "16:00"), ("DEN", "MIN", "17:00"),
        ("BKN", "SAC", "18:00"), ("LAL", "NOP", "20:00"), ("MIA", "OKC", "20:00"), ("NYK", "PHX", "21:00")]
SUNDAY = ([(f"A{i}", f"H{i}", "13:00") for i in range(7)] + [("B0", "J0", "16:05"), ("B1", "J1", "16:25"), ("B2", "J2", "16:25"),
                                                           ("C", "K", "20:20")])


def _late(sport, slate, clocks, last, picks=2):
    """{kind: how many new ones the build at ``last`` posts}, each game's report with ``picks`` picks of its own."""
    def few(leg):
        if int(leg["player"].split(" P")[1]) >= picks:
            leg["filler"] = True
    d = Day(sport, slate, change=few)
    for clock in clocks:
        d.build(clock)
    was = {k: len(d.day.get(k) or []) for k in ("props", "props2")}
    d.build(last)
    return {k: len(d.day.get(k) or []) - n for k, n in was.items()}


def test_the_last_games_are_not_short_because_started_parlays_used_up_their_best_legs():
    """The owner, 31 December 2026, 7:32 PM, an NBA night of nine with its 8, 8 and 9 PM games to play: "there is no new parlays
    being created for the later games in the day". Parlays already started had had each later game's two picks twice."""
    night = ("14:12", "15:04", "16:09", "16:35", "17:01", "17:45", "18:06")
    assert _late("nba", NINE, night, "18:32") == {"props": 2, "props2": 3}
    for sport, slate, before, last in (("nfl", SUNDAY, ("11:46", "13:10", "15:14"), "16:06"),
                                       ("cfb", SATURDAY, ("10:33", "12:10", "14:40"), "15:32")):
        got = _late(sport, slate, before, last)
        assert min(got.values()) >= 2, (sport, got)
        os.environ[S.REUSE_ENV] = "off"
        try:
            assert sum(_late(sport, slate, before, last).values()) < sum(got.values()), sport
        finally:
            os.environ.pop(S.REUSE_ENV)
    os.environ[S.REUSE_ENV] = "off"
    try:
        assert _late("nba", NINE, night, "18:32")["props"] == 0, "as it was that night"
    finally:
        os.environ.pop(S.REUSE_ENV)
    assert not any(S.reuses(x) for x in ("nhl", "cbb", "wnba", "mlb")), "the owner's three leagues first"


def test_a_leg_its_report_did_not_pick_is_never_taken():
    """But to keep a game on one (the next test)."""
    os.environ[S.COVER_ENV] = "off"
    try:
        d = Day("nba", TIPS, filler={"B1@J1", "C1@K1"})
        d.build("18:05")
        d.build("19:05")
        d.build("20:05")
        legs = {leg["sgpx_game"] for t in d.tickets(later=True) for leg in t["legs"]}
        assert legs and not legs & {"B1@J1", "C1@K1"}, legs
        none = Day("nba", TIPS, filler={f"{a}@{h}" for a, h, _t in TIPS})
        none.build("18:05")
        assert none.tickets(), "the day's first tickets are chosen as they always were"
        for clock in ("19:05", "20:05"):
            none.build(clock)
            assert not none.tickets(later=True), "nothing the reports picked: no ticket made up"
    finally:
        os.environ.pop(S.COVER_ENV)


def test_every_game_left_is_on_one_to_bet():
    """The owner, 31 December 2026: "we always have parlays and sgpx parlays for all games ... we need to have bets out". From
    the day's first start, a game with its picks up and another left beside it is on a ticket still to be bet at every
    build, though no report picked any leg of its own; and it is made of what its game posted, or it is not made."""
    def bare(sport, slate, looks):
        d = Day(sport, slate, filler={f"{a}@{h}" for a, h, _t in slate})
        out = []
        d.build("14:12" if sport == "nba" else "11:46")
        for clock in looks:
            d.build(clock)
            now, lead = _at(clock), dt.timedelta(minutes=(75 if sport == "nfl" else 90) - S.BUILD_GAP_MIN)
            left = {g for g, t in d.start.items() if t >= now + dt.timedelta(minutes=S.LATER_LEAD_MIN)}
            on = {leg["sgpx_game"] for e in d.entries for k in S.KINDS for t in e.get(k) or [] if not t.get("begun") for leg in t["legs"]}
            out += [(clock, g) for g in sorted(left - on) if len(left) > 1 and d.start[g] - now <= lead]
        mine = [t for t in d.tickets(later=True) if t["later"].endswith(S.COVER_MARK)]
        assert all(len(t["legs"]) == 2 and len({leg["sgpx_game"] for leg in t["legs"]}) == 2 for t in mine), mine
        return out, mine
    night = ("15:04", "15:35", "16:09", "16:50", "17:01", "17:20", "18:06", "18:50", "19:20", "19:44")
    sunday = ("13:10", "15:14", "15:50", "16:06")
    got, mine = bare("nba", NINE, night)
    assert got == [] and mine, got
    assert bare("nfl", SUNDAY, sunday)[0] == []
    os.environ[S.COVER_ENV] = "off"
    try:
        assert len(bare("nba", NINE, night)[0]) >= 5, "without it games stand with none"
    finally:
        os.environ.pop(S.COVER_ENV)


def test_a_leg_that_cannot_be_bet_now_is_never_taken():
    def new(clock="19:05", **kw):
        d = Day("nba", TIPS, **kw)
        d.build("18:05")
        d.build(clock)
        assert d.tickets(later=True), kw
        return {(leg["player"], leg["market"]) for t in d.tickets(later=True) for leg in t["legs"]}
    was = new()
    assert ("J2 P0", "points") in was, was
    # Ruled out since it posted.
    row = {"player": "J2 P0", "market": "points", "injury_status": "Out"}
    assert not {p for p, _m in new(board={"recommendations": [row]})} & {"J2 P0"}
    # The build has dropped his rows, as hockey's does at once: his game's own injury list names him.
    out = lambda status: {"B2@J2": {"nhl_tape": {"sides": {"J2": {"injuries": [
        {"player": "J2 P0", "status": status}]}}}}}
    assert ("J2 P0", "points") not in new(on_game=out("Out"))
    assert ("J2 P0", "points") in new(on_game=out("Day-To-Day")), "one who may play stays"
    # At a number the books have moved off (their rows quote 5.5): with one posted leg left at 4.5, it rides alone. (A
    # ticket one book has whole is chosen first anyway; this is a night short of those.)
    def rows(ok):
        return [{"player": f"{h} P{j}", "market": N.MARKETS[j], "line": 4.5, "side": "Over", "odds": -150,
                 "book": "DraftKings", "all_lines": [{"book": "DraftKings", "line": 4.5 if f"{h} P{j}" in ok else 5.5,
                                                      "over_odds": -150, "under_odds": 120}]}
                for _a, h, _t in TIPS for j in range(5)]
    posted = {f"{h} P{j}" for _a, h, t in TIPS if t != "21:30" for j in range(5)}
    assert len({p for p, _m in new(board={"recommendations": rows(posted)})} & posted) > 1
    assert {p for p, _m in new(board={"recommendations": rows({"J2 P0"})})} & posted == {"J2 P0"}
    # Taken down: no book quotes him at all, and the pull has his game's others.
    left = [r for r in rows(posted) if r["player"] != "J2 P0"]
    assert "J2 P0" not in {p for p, _m in new(board={"recommendations": left})}
    # Under the chance a report builds a leg to.
    assert not new(change=lambda leg: leg["player"] == "J2 P0" and leg.update(p=0.59)) & {("J2 P0", "points")}


def test_a_moved_line_is_the_same_bet():
    d = Day("nba", TIPS)
    d.build("18:05")
    d.build("19:05")
    d.change = lambda leg: leg.update(line=5.5)               # every game still to tip moves a point
    d.build("20:05")
    for k in ("props", "props2"):
        mine = [frozenset(leg["player"] for leg in t["legs"]) for t in d.day[k]]
        sets = [t for t in d.day[k] if not str(t.get("later") or "").endswith(S.COVER_MARK)]
        assert len(sets) == 9 and len(set(mine)) == len(mine), ("posted twice at two numbers", k, mine)
        assert max(sum(p in x for x in mine) for p in set().union(*mine)) <= S.LATER_USES, (k, mine)


def test_the_other_side_of_an_open_ticket_is_never_taken():
    # The day's first set keeps tickets open past the 5:30 start; every pick has since flipped.
    d = Day("cfb", [("C0", "K0", "20:45"), ("A0", "H0", "17:30"), ("A1", "H1", "18:10"), ("B0", "J0", "19:00"), ("B1", "J1", "19:00"),
                    ("B2", "J2", "19:00")])
    d.build("16:45")
    d.change = lambda leg: leg.update(side="Under")
    d.build("17:35")
    open_ = {(leg["player"], k) for k in S.KINDS for t in d.open(k) if not t.get("later") for leg in t["legs"]}
    new = {(leg["player"], k) for k in S.KINDS for t in d.open(k) if t.get("later") for leg in t["legs"]}
    assert open_ and new and not open_ & new, (open_ & new)


def test_the_fill_marks_the_legs_the_report_did_not_pick():
    was = GP.ticket
    GP.ticket = lambda sport, legs, game, memo=None: {"legs": legs, "joint": 0.4, "caveats": [], "links": []}
    try:
        leg = lambda n, pool, p: dict(N._leg(n, "H", "H", "A", n.lower(), p), pool=pool)      # noqa: E731
        picks = [leg("Own1", "edge", 0.7), leg("Own2", "edge", 0.68)]
        extra = [leg("Likely", "likely", 0.66), leg("Prop", "priced", 0.62)]
        made = GP.tickets_of("nba", {"away": "A", "home": "H"}, picks, extra=extra,
                             picks={GP._leg_id(x) for x in picks})
        marks = {x["player"]: bool(x.get("filler")) for t in made["threes"] for x in t["legs"]}
    finally:
        GP.ticket = was
    assert marks == {"Own1": False, "Own2": False, "Likely": False, "Prop": True}, marks
    assert "filler" in GP.LEG_KEYS, "kept when a posted ticket's legs are read back"
    src = (ROOT / "engine" / "gameparlays.py").read_text(encoding="utf-8")
    assert 'legs=[dict(slim(l), **({} if _leg_id(l) in first else {"filler": True}))' in src, "a stand-in scorer too"
    # …and still when the pairs are chosen again beside the ones posted last build.
    pick = dict(leg("Own1", "scorer", 0.5), market="anytime_td", side="Yes", line=None)
    fill = dict(leg("Next", "scorer", 0.4), market="anytime_td", side="Yes", line=None, stand_in="longer")
    pair = {"legs": [pick, fill], "joint": 0.2, "caveats": [], "links": []}
    x = {"scorers": []}
    GP._rechoose_scorers(x, {"scorers": [GP.ident(pair)]}, [pair], True)
    assert [bool(y.get("filler")) for y in x["scorers"][0]["legs"]] == [False, True], x["scorers"]


def test_one_window():
    # 7:00 and 7:30 tips are one window: at 7:02 the 7:30 games are combined.
    d = Day("nhl", [("A1", "H1", "19:00"), ("A2", "H2", "19:00"), ("A3", "H3", "19:30"), ("A4", "H4", "19:30"),
                    ("A5", "H5", "19:30")])
    assert not d.build("18:05"), "one window has no day set of its own"
    d.build("19:02")
    new = d.tickets(later=True)
    assert new and all(leg["sgpx_game"] in ("A3@H3", "A4@H4", "A5@H5") for t in new for leg in t["legs"]), new
    assert d.day["key"] == "day:2030-12-16" and d.day["label"] == "Monday"
    # A window still to start alone, after another's games: its own tickets are its window's, none of the day's.
    e = Day("nhl", [("A1", "H1", "19:00"), ("A2", "H2", "19:00"), ("B1", "J1", "21:00"), ("B2", "J2", "21:00")])
    e.build("18:05")
    e.build("19:35")
    assert not e.tickets(later=True)


def test_a_day_stops_at_nine_of_a_kind_where_the_owner_says_so():
    """New ones went up at every start with no end to it: 18 of a kind on one NBA Saturday (29 December 2026)."""
    from engine import parlayplan as PP
    env, default, _w = PP.RULES["late_cap"]
    assert default is False and S.LATER_DAY_MAX == 9, "off until the owner says so"
    slate = [(f"{w}{i}", f"{w}H{i}", t) for w, t in zip("ABCDEF", ("12:00", "14:00", "16:00", "18:00", "20:00", "22:00"))
             for i in range(3)]

    def most():
        d = Day("nba", slate)
        for clock in ("11:05", "12:05", "13:05", "14:05", "15:05", "16:05", "17:05", "18:05", "19:05", "20:05"):
            d.build(clock)
            notes.append(d.day.get("next_note"))
        return max(len(d.day.get(k) or []) for k in S.KINDS)
    notes: list = []
    assert most() > 9, "the day is long enough to pass nine"
    assert any(notes[-3:]), ("off, it goes on saying when the next ones come", notes)
    os.environ[env] = "on"
    try:
        notes.clear()
        assert most() == 9
        assert not any(notes[-3:]), ("no more promised once the day has all it will have", notes)
    finally:
        os.environ.pop(env, None)


def test_off_and_on_the_record():
    os.environ["QB_SGPX_LATER"] = "off"
    try:
        d = Day("nba", TIPS)
        d.build("18:05")
        d.build("19:05")
        assert not d.tickets(later=True), "switched off"
    finally:
        os.environ.pop("QB_SGPX_LATER", None)
    d.build("19:06")
    new = d.tickets(later=True)
    assert new, "and on again"
    from engine import ledger, parlayledger as PL
    conn = ledger.connect(Path(tempfile.mkdtemp()) / "l.db") if hasattr(ledger, "connect") else sqlite3.connect(":memory:")
    PL.ensure_schema(conn)
    games = [{"away": a, "home": h} for a, h, _t in TIPS]
    wrote = PL.log_sgpx(conn, {"slots": d.entries}, "nba", "2030-12-16", games)
    rows = conn.execute("SELECT source, fill, COUNT(*) FROM parlays WHERE source LIKE 'sgpx_day%' "
                        "GROUP BY source, fill ORDER BY source, fill").fetchall()
    assert wrote and [tuple(r) for r in rows] == [("sgpx_day2_props", None, 3), ("sgpx_day2_props", "later", 4),      # a set, and the one game with none
                                                  ("sgpx_day_props", None, 3), ("sgpx_day_props", "later", 3)], (
        [tuple(r) for r in rows])


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
