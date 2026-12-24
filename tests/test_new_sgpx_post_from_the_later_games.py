"""New SGPX day parlays post from the later games once earlier ones start (engine/sgpx.later_tickets, 24 December 2026).

The owner: "new parlays can replace them if there is later games in the day that can be parlayed with other later games
in the day", "fill with other game report parlays and picks just how we select the other parlays and picks, I don't
want too just force random parlays", and "some games picks will be posted while others won't be since it won't be close
enough too game time so figure that out too". What these hold, whole days replayed build by build:

  * a college Saturday: nothing new until every game of the next window has posted its picks, the page saying when;
    then a set of the day's size, numbered on, from games still to start, each across windows or marked; a posted one
    never changes;
  * a game still to post is waited for when its picks will be up in time, and gives its leg as built, said so and
    beside one that has posted, when they will not;
  * a night of staggered tips: one set a window started, never more than the day's size open, no ticket twice, a leg on
    no more open day tickets than the caps allow, none within LATER_LEAD_MIN of its start;
  * a leg its report did not pick (gameparlays "filler") is never taken, and where nothing else is left no ticket is;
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

    def __init__(self, sport, slate, filler=()):
        self.sport, self.slate, self.out, self.filler = sport, slate, N._out(), set(filler)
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
            return x
        N._game, GP.ticket = game, N._pair
        try:
            self.entries = N._build(self.sport, self.out, _at(clock), self.slate)
        finally:
            N._game, GP.ticket = was_game, was_ticket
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
        assert day["blocks"] == [{"type": "p", "text": day["next_note"] + "."}], day["blocks"]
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


def test_a_game_that_will_post_in_time_is_waited_for():
    # 5:30, 7:00 and 8:15 starts: the 8:15 game posts at 6:45, five minutes past the last a 7:00 ticket can go up, so it
    # is used as built; the 8:00 one posts at 6:30, in time, so no ticket takes it early.
    base = [("A0", "H0", "17:30"), ("A1", "H1", "17:30"), ("B0", "J0", "19:00"), ("B1", "J1", "19:00")]
    for clock, waits in (("20:15", False), ("20:00", True)):
        d = Day("cfb", base + [("C0", "K0", clock)])
        d.build("16:05")
        d.build("17:35")
        used = [leg for t in d.tickets(later=True) for leg in t["legs"] if leg.get("sgpx_early")]
        assert bool(used) != waits, (clock, len(used))
        for t in d.tickets(later=True):
            assert any(not leg.get("sgpx_early") for leg in t["legs"]), "always beside a game that has posted"
        d.build("18:35")
        fresh = [t for t in d.tickets(later=True) if {"C0@K0"} <= {leg["sgpx_game"] for leg in t["legs"]}]
        assert fresh, (clock, "once it has posted, or as built")
        if waits:
            assert not any(leg.get("sgpx_early") for t in fresh for leg in t["legs"]), "its own posted picks"


def test_waiting_is_judged_ticket_by_ticket():
    # The 8:30 game posts at 7:00: too late for a ticket starting at 7:00, in time for one starting at 7:30.
    d = Day("cfb", [("A0", "H0", "17:00"), ("A1", "H1", "17:00"), ("B0", "J0", "19:00"), ("B1", "J1", "19:30"),
                    ("C0", "K0", "20:30")])
    d.build("15:35")
    d.build("18:05")
    early = [t for t in d.tickets(later=True) if any(leg.get("sgpx_early") for leg in t["legs"])]
    assert early and all("B0@J0" in {leg["sgpx_game"] for leg in t["legs"]} for t in early), [_who(t) for t in early]


def test_new_ones_go_beside_the_ones_still_open():
    # One 5:30 game: the day's first set keeps a ticket with no leg of it, still open once it starts.
    a, b, c = ("A0", "H0", "17:30"), ("B0", "J0", "19:00"), ("C0", "K0", "20:45")
    for slate in ([a, b, c], [c, a, b, ("B1", "J1", "19:00"), ("B2", "J2", "19:00")]):
        d = Day("cfb", slate)
        d.build("16:05")
        d.build("17:35")
        assert [k for k in ("props", "props2") if {bool(t.get("later")) for t in d.open(k)} == {True, False}], (
            {k: [(bool(t.get("later")), _who(t)) for t in d.open(k)] for k in ("props", "props2")})
        for k in ("props", "props2"):
            mine = [set(map(tuple, _who(t))) for t in d.open(k)]
            assert all(len(x & y) <= S.MAX_SHARED for i, x in enumerate(mine) for y in mine[i + 1:]), (k, mine)
            uses = [sum(leg in x for x in mine) for leg in set().union(*mine)]
            assert max(uses) <= S.MAX_USES and len(mine) <= S.PER_KIND, (k, uses)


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
            for t in d.open(k):
                for i in _who(t):
                    uses[i] = uses.get(i, 0) + 1
            assert max(uses.values(), default=0) <= S.MAX_USES, (clock, k, uses)
        for t in d.tickets(later=True):
            seen.setdefault(str(_who(t)), clock)
            if seen[str(_who(t))] == clock:
                assert min(d.start[leg["sgpx_game"]] for leg in t["legs"]) >= _at(clock) + lead, (clock, _who(t))
    new = d.tickets(later=True)
    assert len(new) == len(seen) == 12, ("two windows started with games left: two sets", len(new), len(seen))
    assert sorted({t["later"] for t in new}) == ["2030-12-17T00:00Z", "2030-12-17T01:00Z"]
    every = [str(_who(t)) for t in d.tickets()]
    assert len(set(every)) == len(every), "no ticket posted twice"


def test_a_leg_its_report_did_not_pick_is_never_taken():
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
    assert wrote and [tuple(r) for r in rows] == [("sgpx_day2_props", None, 3), ("sgpx_day2_props", "later", 3),
                                                  ("sgpx_day_props", None, 3), ("sgpx_day_props", "later", 3)], (
        [tuple(r) for r in rows])


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
