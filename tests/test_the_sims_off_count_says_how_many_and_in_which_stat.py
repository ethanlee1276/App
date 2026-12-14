"""The heartbeat's count of men the sims run off says how many in all and in which stat (14 December 2026).

The owner asked to find where the sims run off real players in every sport, after a Lions passer the sims ran six
times a game. The first live reading had hockey and college basketball at twelve men each, which is OFF_KEEP's cap:
the heartbeat could not say how many more there were, or in which stat, without the members' record. These hold
(engine/simrecord, engine/livecheck):

  * the record names OFF_KEEP men at most, but keeps how many it found (`players_off_n`) and each stat's split
    (`players_off_by_stat`: ``low`` = the sims' line under the real one, ``high`` = over it);
  * `off_counts` gives the heartbeat the full count and the split, never a name;
  * the live check names the stats with the most men, under and over;
  * a summary written before this (no count, no split) still reads as it did.

Run directly: `python3 tests/test_the_sims_off_count_says_how_many_and_in_which_stat.py`
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import livecheck as LC     # noqa: E402
from engine import simrecord as SR     # noqa: E402


def _line(name, stat, sim, real):
    return {"name": name, "side": 1, "pos": "F", "stat": stat, "p10": max(0.0, sim - 2), "p50": sim,
            "p90": sim + 2, "mean": sim, "actual": float(real)}


def _games(n_low=14, n_high=3):
    """Four graded games. `n_low` skaters whose sims give them 12 minutes of ice where they play 18; `n_high` whose
    sims give them 4 shots where they take one; one skater the sims read right."""
    out = []
    for i in range(4):
        players = [_line(f"Low Skater {k}", "toi", 12.0, 18.0 + (i % 2) * 0.5) for k in range(n_low)]
        players += [_line(f"High Shooter {k}", "sog", 4.0, 1.0 + (i % 2)) for k in range(n_high)]
        players.append(_line("Right Skater", "toi", 17.0, 17.0 + (i % 2) * 0.5))
        out.append({"key": f"g{i}", "date": f"2026-12-{i + 1:02d}", "final": {"away": 2, "home": 3},
                    "winner": True, "brier": {"win": 0.2, "cover": None, "over": None},
                    "err": {"margin": 1.0, "total": -1.0, "typical_margin": None, "typical_total": None},
                    "pit": {"margin": None, "total": None}, "sim": {"median": {}}, "players": players})
    return out


def test_the_record_keeps_how_many_it_found_past_the_twelve_it_names():
    s = SR.summary(_games(), "nhl")
    assert len(s["players_off"]) == SR.OFF_KEEP, len(s["players_off"])
    assert s["players_off_n"] == 17, s["players_off_n"]
    assert s["players_off_by_stat"] == {"sog": {"low": 0, "high": 3}, "toi": {"low": 14, "high": 0}}, \
        s["players_off_by_stat"]
    assert "Right Skater" not in repr(s["players_off"])
    assert SR.players_off(_games()) == s["players_off"], "the named list is the same twelve"


def test_the_heartbeat_gets_the_full_count_and_the_split_and_no_name():
    counts = SR.off_counts(SR.summary(_games(), "nhl"))
    assert counts["players"] == 17, counts
    assert counts["by_stat"] == {"sog": {"low": 0, "high": 3}, "toi": {"low": 14, "high": 0}}, counts
    assert "Skater" not in repr(counts) and "Shooter" not in repr(counts)


def test_a_summary_from_before_reads_as_it_did():
    old = {"players_off": [{"name": "A", "stat": "toi", "lean": 5.0}] * 3}
    assert SR.off_counts(old) == {"players": 3}, SR.off_counts(old)


def test_the_live_check_names_the_stats_with_the_most_men():
    off = SR.off_counts(SR.summary(_games(), "nhl"))
    hb = {"simgame_nhl": {"result": "played", "at": "2026-12-14T10:00:00", "off": off}}
    ctx = {"season": {"nhl"}, "slated": {"nhl"}}
    got = [p for p in LC._sims(hb, None, ctx) if "run off" in p["what"]]
    assert len(got) == 1, got
    what = got[0]["what"]
    assert "17 players' lines run off their own games" in what, what
    assert "(toi: 14 under, 0 over; sog: 0 under, 3 over)" in what, what


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
