"""THE LINKS BETWEEN A PARLAY'S LEGS LEARN FROM THE RECORD (29 December 2026).

A passer's yards and his receiver's catches hit together more often than two unrelated legs. A parlay's chance counts
such a link at the weight the record gives it (engine/gameparlays.link_weight), and that weight was 0 and could never be
anything else: the nightly fit read the parlays whose posted chance had counted a link, and at 0 none ever does. It reads
the pairs of legs themselves now, each league apart, and moves only when they say so.
"""
from __future__ import annotations

import json
import os
import random
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_CACHE_DIR", tempfile.mkdtemp())

from engine import gameparlays as GP          # noqa: E402
from engine import modelstate                 # noqa: E402
from engine import parlayledger as PL         # noqa: E402
from engine import parlayplan                 # noqa: E402

SWITCH = parlayplan.RULES["league_links"][0] if "league_links" in parlayplan.RULES else "QB_LEAGUE_LINKS"


class _Models:
    """A models directory of its own, and the switch as asked."""

    def __init__(self, switch=""):
        self.switch = switch

    def __enter__(self):
        self.was = {k: os.environ.get(k) for k in (modelstate.ENV_VAR, SWITCH)}
        os.environ[modelstate.ENV_VAR] = tempfile.mkdtemp()
        os.environ[SWITCH] = self.switch
        GP._LINK.clear()
        return self

    def __exit__(self, *exc):
        for k, v in self.was.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        GP._LINK.clear()


def _record(both, n=400, sport="nfl", copies=1, clubs="AA"):
    """``n`` games, each with one parlay of a passer's yards and his receiver's catches, each hitting 60 times in 100
    and both together ``both`` of the time; the parlay's chance is the legs' alone, as it has been since 19 November.
    ``clubs``: whose men they are ("AB": one from each side)."""
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    PL.ensure_schema(c)
    one = .60 - both
    counts = [round(n * both), round(n * one), round(n * one)]
    fates = ([(1, 1)] * counts[0] + [(1, 0)] * counts[1] + [(0, 1)] * counts[2] + [(0, 0)] * (n - sum(counts)))
    random.Random(1).shuffle(fates)
    for g, fate in enumerate(fates):
        for k in range(copies):
            cur = c.execute(
                "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, grade, source, status, modeled_joint,"
                " independent_joint) VALUES ('2026-12-01', ?, ?, ?, 'same_game', 2, ?, 'game_two', ?, .36, .36)",
                (sport, f"2026-W{g % 17}", f"k{g}-{k}", f"A{g}@B{g}", "won" if all(fate) else "lost"))
            for i, (player, market, line, hit) in enumerate((("Passer", "pass_yds", 230.5, fate[0]),
                                                             ("Receiver", "receptions", 4.5, fate[1]))):
                c.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, p_final, status)"
                          " VALUES (?,?,?,?,?,'OVER',?,.60,?)",
                          (cur.lastrowid, i, player, f"{clubs[i]}{g}", market, line, "won" if hit else "lost"))
    c.commit()
    return c


def _legs():
    return [{"player": "Passer", "team": "A", "market": "pass_yds", "side": "OVER", "line": 230.5, "p": .6, "odds": -150},
            {"player": "Receiver", "team": "A", "market": "receptions", "side": "OVER", "line": 4.5, "p": .6, "odds": -150}]


def test_legs_that_hit_together_lift_the_link_from_a_record_that_counted_none():
    with _Models("on"):
        assert GP.link_weight("nfl") == 0.0
        said = GP.link_pairs(_record(.36, n=100))[0][2] + .36              # what the whole link says for the pair
        got = GP.fit_link_weight(_record(round(said, 2)))
        nfl = (got.get("leagues") or {}).get("nfl") or {}
        assert nfl.get("fitted") and .85 < nfl["measured"] < 1.15 and .5 < nfl["weight"] < 1, nfl
        assert GP.link_weight("nfl") == nfl["weight"], "what the night writes is what the next build reads"
        t = GP.ticket("nfl", _legs(), {"home": "A", "away": "B"})
        assert .36 < t["joint"] < said and t["independent"] == .36, t["joint"]


def test_it_stays_at_nothing_when_the_record_shows_nothing():
    with _Models("on"):
        for both in (.36, .30):                                            # unrelated, and pulling apart
            got = GP.fit_link_weight(_record(both))["leagues"]["nfl"]
            assert got["fitted"] and got["weight"] == 0.0, (both, got)
        # The legs are luckier than we said, and still unrelated: luck in the legs is not a link.
        lucky = _record(.36)
        lucky.execute("UPDATE parlay_legs SET p_final = .52")
        got = GP.fit_link_weight(lucky)["leagues"]["nfl"]
        assert got["weight"] <= .05, got
        few = GP.fit_link_weight(_record(.45, n=GP.LINK_MIN_PAIRS - 20))["leagues"]["nfl"]
        assert few["weight"] == 0.0 and not few["fitted"] and "waiting on the record" in few["why"], few


def test_a_pair_on_three_parlays_is_one_pair():
    one, three = GP.link_pairs(_record(.45, n=120)), GP.link_pairs(_record(.45, n=120, copies=3))
    assert len(one) == len(three) == 120, (len(one), len(three))


def test_two_men_on_opposite_sides_of_a_game_are_a_pair():
    """A leg journals its own club and not its opponent: read without the game's two clubs, such a pair was two men of two
    games, and seven linked pairs in ten were left out (2,285 read of 7,445, 16 November to 27 December)."""
    across = GP.link_pairs(_record(.45, n=120, clubs="AB"))
    assert len(across) == 120, len(across)
    a, b = dict(_legs()[0], home="B", away="A"), dict(_legs()[1], team="B", home="B", away="A")
    want = GP.pair_link("nfl", a, b, {"home": "B", "away": "A"})[1]
    from engine import parlays as P
    assert want > 0 and abs(across[0][2] - (P.joint_two(.6, .6, want) - .36)) < 1e-9, "the link the parlay itself is given"


def test_each_league_is_read_apart():
    c = _record(.46)
    for row in _record(.30, sport="cfb").iterdump():
        if row.startswith('INSERT INTO "parlays"'):
            c.execute(row.replace("VALUES(", "VALUES(10000+", 1))
        elif row.startswith('INSERT INTO "parlay_legs"'):
            head, rest = row.split("VALUES(", 1)
            a, b, tail = rest.split(",", 2)
            c.execute(f"{head}VALUES(10000+{a},10000+{b},{tail}")
    with _Models("on"):
        got = GP.fit_link_weight(c)
        assert set(got["leagues"]) == {"nfl", "cfb"} and got["leagues"]["nfl"]["n"] == got["leagues"]["cfb"]["n"] == 400
        assert GP.link_weight("nfl") > .4 and GP.link_weight("cfb") == 0.0 and GP.link_weight("nba") == 0.0
        assert GP.link_weights() == {"nfl": got["leagues"]["nfl"]["weight"], "cfb": 0.0}


def test_nothing_posted_changes_until_the_owner_turns_it_on():
    assert parlayplan.RULES["league_links"][1] is False
    with _Models():
        GP.fit_link_weight(_record(.46))
        assert GP.link_weights()["nfl"] > .4, "the night still learns it"
        assert GP.link_weight("nfl") == 0.0 and GP.ticket("nfl", _legs(), {"home": "A", "away": "B"})["joint"] == .36
        with open(modelstate.path(GP.LINK_FILE), encoding="utf-8") as f:
            assert json.load(f)["leagues"]["nfl"]["n"] == 400
    m = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    assert "gameparlays.fit_link_weight(lconn)" in m, "fitted nightly with the one-club bar"


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
