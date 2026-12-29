"""The NFL playoff race says "clinched", 100% and 0% only when it is PROVED (engine/clinch), and breaks ties by the
league's own steps (engine/nflrace).

The owner, 2026-12-28: "our NFL playoff race chart doesn't seem to be that correct. We're showing teams have a 100%
clinch chance when they actually don't, and they're still waiting on other games or it's not confirmed yet."

That afternoon the page had Seattle (10-5) at 100%. Nothing had been clinched: 9,999 of 10,000 seasons rounded up, and
the tiebreakers stopped at conference record, so Green Bay, level with Seattle in the cases that matter, was sent home
by our own rating. By the league's steps Seattle was in 94 times in 100. What these hold:

  * the league's real fields come out of the tiebreakers, seeds and byes (every one since 2002 was checked the same day:
    48 of 48, against 38 of 48 by the old steps);
  * a club that can still miss never reads 100%, and one that can still get in never reads 0%, on the whole page;
  * the proof is right: every way the last games of 2025 can go (win, loss and tie) lands where it says it can, and
    each end of its answer is a place some way really reaches;
  * a tie no step settles is tried every way, and a search that runs out says "not proved", never "clinched".

Run directly: `python3 tests/test_clinched_is_proved.py`
"""
import itertools
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import clinch as C                                    # noqa: E402
from engine import nflrace as R                                   # noqa: E402

CLUBS = R.league()
TEAMS = [t for t, _c, _d in CLUBS]
IX = {t: i for i, t in enumerate(TEAMS)}
CONF = [c for _t, c, _d in CLUBS]
DIV = [f"{c} {d}" for _t, c, d in CLUBS]
MEMBERS = defaultdict(list)
for _i, (_t, _c, _d) in enumerate(CLUBS):
    MEMBERS[(_c, _d)].append(_i)


def _games(season):
    out = []
    for line in (ROOT / "tests" / "fixtures" / "nfl_results.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith(str(season)):
            _s, week, away, home, a, h = line.split()
            out.append((int(week), home, away, None if h == "-" else int(h), None if a == "-" else int(a)))
    return out


def _rows(season):
    return [{"season": str(season), "game_type": "REG", "week": str(w), "gameday": "2026-12-27", "home_team": h,
             "away_team": a, "location": "Home", "home_score": "" if hs is None else str(hs),
             "away_score": "" if as_ is None else str(as_)} for w, h, a, hs, as_ in _games(season)]


def _table(season, left=0):
    """(the table with all but the last ``left`` games played, those games as (home, away))."""
    games = _games(season)
    tb = R._Table(len(TEAMS), CONF, DIV, [0.0] * len(TEAMS))
    cut = len(games) - left
    for _w, h, a, hs, as_ in games[:cut]:
        if hs is not None:
            tb.add(IX[h], IX[a], hs, as_)
    return tb, [(IX[h], IX[a]) for _w, h, a, _hs, _as in games[cut:]]


_BUILT = {}


def _today():
    """The race as the page has it, off the real table of 28 December 2026 and ratings read from its margins."""
    if not _BUILT:
        margin = defaultdict(list)
        for _w, h, a, hs, as_ in _games(2026):
            if hs is not None:
                m = max(-21, min(21, hs - as_)) - 1.5
                margin[h].append(m)
                margin[a].append(-m)
        ratings = {t: sum(v) / (len(v) + 4) for t, v in margin.items()}
        _BUILT.update(R.build(_rows(2026), ratings, "2026-12-28", season=2026, sims=3000, seed_=1))
    return _BUILT


def test_the_real_fields_come_out_of_the_tiebreakers():
    real = {(2021, "AFC"): ("TEN", ("KC", "PIT"), ("BUF", "NE"), ("CIN", "LV")),
            (2021, "NFC"): ("GB", ("TB", "PHI"), ("DAL", "SF"), ("LA", "ARI")),
            (2025, "AFC"): ("DEN", ("NE", "LAC"), ("JAX", "BUF"), ("PIT", "HOU")),
            (2025, "NFC"): ("SEA", ("CHI", "GB"), ("PHI", "SF"), ("CAR", "LA"))}
    for (season, conf), (bye, two, three, four) in real.items():
        s = [TEAMS[i] for i in R.seed(_table(season)[0], MEMBERS)[conf][0]]
        assert (s[0], (s[1], s[6]), (s[2], s[5]), (s[3], s[4])) == (bye, two, three, four), (season, conf, s)


def test_a_tie_game_is_one_of_the_ways():
    """9 January 2022, before the season's last game, Chargers at Raiders: a win for either put Pittsburgh in, and a tie
    alone would have put both of them in and Pittsburgh out."""
    base, left = _table(2021, left=1)
    race, pit = C.Race(base, left, MEMBERS, R.seed), IX["PIT"]
    assert left == [(IX["LV"], IX["LAC"])] and not race.settled(pit)["in"], race.settled(pit)
    for side in ("h", "a"):
        assert race.settled(pit, fixed={0: side})["in"], side
    assert race.settled(pit, fixed={0: "t"})["out"]


def test_a_club_clinched_on_strength_of_victory_reads_so_the_day_it_is():
    """29 December 2024, a week to play: Seattle at the Rams was still to come and Seattle could draw level, but no result
    left could close the gap in the records of the clubs the two had beaten, and the league crowned the Rams that night.
    Read as two ranges of their own, not as one gap, the two strengths overlapped and the Rams still read as racing."""
    base, left = _table(2024, left=16)
    race = C.Race(base, left, MEMBERS, R.seed)
    rams, seahawks = race.settled(IX["LA"]), race.settled(IX["SEA"])
    assert rams["in"] and rams["division"] and not rams["top"], rams
    assert seahawks["out"] and seahawks["no_division"], seahawks


def test_a_club_that_can_still_miss_is_not_a_hundred_percent():
    d = _today()
    ch, fact = d["chances"], d["settled"]
    clinched = {"BUF", "DEN", "JAX", "SF", "CHI", "DET", "CAR"}
    assert {t for t, f in fact.items() if f.get("in")} == clinched
    assert {t for t, c in ch.items() if c["playoffs"] == 1.0} == clinched
    assert {t for t, f in fact.items() if f.get("division")} == {"BUF", "JAX", "SF", "CAR"}
    for t in ("SEA", "KC", "CIN", "MIN"):
        assert 0.9 < ch[t]["playoffs"] < 1.0, (t, "10-5 on 28 December and not in yet", ch[t])
    assert 0.90 < ch["SEA"]["playoffs"] < 0.97, ("the Packers win that tie by the league's steps", ch["SEA"])
    for t in ("GB", "LA", "WAS", "CLE"):
        assert ch[t]["playoffs"] > 0, (t, "can still get in", ch[t])
    assert not any(f.get("top") for f in fact.values()), "no top seed was settled"
    out = {t for t, f in fact.items() if f.get("out")}
    assert out == {t for t, c in ch.items() if c["playoffs"] == 0.0} and len(out) == 14 and "GB" not in out, out


def test_nothing_on_the_page_reads_certain_that_is_not_proved():
    d = _today()
    for t, c in d["chances"].items():
        f = d["settled"][t]
        for key, yes, no in (("playoffs", "in", "out"), ("division", "division", "no_division"), ("bye", "top", "no_top"),
                             ("conference", "", "out"), ("title", "", "out")):
            assert (c[key] == 1.0) == bool(yes and f.get(yes)), (t, key, c[key], f)
            assert (c[key] == 0.0) == bool(f.get(no)), (t, key, c[key], f)
    # The same for a game that swings it: tonight's, the Giants at the Lions, settles nobody's place whichever way it goes.
    assert d["swing"], "Giants at Lions was the one game of the week left"
    for s in d["swing"]:
        for m in s["moves"]:
            assert 0 < m["if_home"] < 1 and 0 < m["if_away"] < 1, (s["away"], s["home"], m)


def test_a_seeds_own_chance_reads_a_hundred_only_when_the_club_is_locked_into_it():
    """The seven small cells of a club's row. Twelve runs of 2025's last weekend have Carolina fourth every time, and it
    could still finish elsewhere: a share of the runs alone would print 100 in its fourth cell."""
    rows, locked, never_moved = _rows(2025), 0, 0
    for r in rows[-16:]:
        r["home_score"] = r["away_score"] = ""
    d = R.build(rows, {}, "2026-01-02", season=2025, sims=12, seed_=1)
    for t, c in d["chances"].items():
        for seed, p in enumerate(c["seeds"], 1):
            sure = d["settled"][t].get("seed") == seed
            assert (p == 1.0) == sure, (t, seed, p, d["settled"][t])
            locked += sure
            never_moved += p == C.NEAR
    assert locked >= 1 and never_moved >= 1, ("both kinds are on that weekend's page", locked, never_moved)


def test_the_proof_is_what_every_way_the_last_games_can_go_says():
    """Seven games left in 2025: 2,187 ways. Each is seeded with the ratings drawn afresh, since a tie down to points
    can go either way."""
    base, left = _table(2025, left=7)
    race = C.Race(base, left, MEMBERS, R.seed)
    seen = defaultdict(set)
    rng = random.Random(5)
    for way in itertools.product("hat", repeat=len(left)):
        tb = base.copy()
        tb.net = [rng.random() for _ in TEAMS]
        for (h, a), r in zip(left, way):
            tb.draw(h, a) if r == "t" else tb.win(h, a) if r == "h" else tb.win(a, h)
        for c, (seeds, _divs, _out) in R.seed(tb, MEMBERS).items():
            for i in MEMBERS_OF[c]:
                seen[i].add(seeds.index(i) + 1 if i in seeds else C.OUT)
    for i, t in enumerate(TEAMS):
        for k in range(1, C.OUT + 1):
            worse, better = race.can(i, k, True), race.can(i, k, False)
            assert worse is (max(seen[i]) >= k), (t, "seed", k, "or lower", worse, sorted(seen[i]))
            assert better is (min(seen[i]) <= k), (t, "seed", k, "or higher", better, sorted(seen[i]))
        f = race.settled(i, min(seen[i]), max(seen[i]))
        assert f == dict(race.settled(i), seed=f["seed"]), (t, "what the runs have seen saves a question, never changes it")
        assert f["in"] == (C.OUT not in seen[i]) and f["out"] == (seen[i] == {C.OUT}), (t, f, seen[i])
        assert f["division"] == (max(seen[i]) <= 4) and f["top"] == (seen[i] == {1}), (t, f, seen[i])
        assert f["seed"] == (min(seen[i]) if len(seen[i]) == 1 and C.OUT not in seen[i] else None), (t, f, seen[i])


MEMBERS_OF = {c: [i for i in range(len(TEAMS)) if CONF[i] == c] for c in R.CONFERENCES}


def test_a_tie_no_step_settles_is_tried_every_way():
    """Which of two rivals takes their division can be what keeps a third club out: both are tried."""
    base, left = _table(2025)
    me, x, y = IX["BUF"], IX["MIA"], IX["NYJ"]

    def seed(tb, _members):
        tb.beat, tb.met = {}, {}                             # nothing between the two but the tie itself
        first = tb.level([x, y])[0]
        seeds = [i for i in MEMBERS_OF["AFC"] if i not in (me, x, y)][:6]
        return {"AFC": (seeds + ([me] if first == x else [y]), {}, [])}
    assert C.Race(base, left, MEMBERS, seed)._leaf(me, C.OUT, True, {}, [0] * 32, [0] * 32, [99]) is True, "can miss"
    assert C.Race(base, left, MEMBERS, seed)._leaf(me, 7, False, {}, [0] * 32, [0] * 32, [99]) is True, "can get in"


def test_a_search_that_runs_out_never_says_clinched():
    kept = C.NODES
    base, left = _table(2025, left=20)
    try:
        C.NODES = 0
        for i in range(len(TEAMS)):
            f = C.Race(base, left, MEMBERS, R.seed).settled(i)
            assert not any(f.values()), (TEAMS[i], f)
    finally:
        C.NODES = kept
    assert any(C.Race(base, left, MEMBERS, R.seed).settled(i)["in"] for i in range(len(TEAMS))), "with room, some are in"


def test_a_share_of_the_runs_is_never_a_certainty():
    assert C.shown(9999, 10000) == C.shown(10000, 10000) == C.NEAR < 1.0
    assert C.shown(0, 10000) == C.shown(1, 10000) == C.FAINT > 0.0
    assert C.shown(5000, 10000) == 0.5
    assert C.shown(9999, 10000, sure=True) == 1.0 and C.shown(1, 10000, never=True) == 0.0


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print("  ok ", fn.__name__)
    print(f"\n{len(fns)} tests passed.")
