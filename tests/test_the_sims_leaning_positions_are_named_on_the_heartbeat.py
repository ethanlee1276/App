"""The heartbeat names which positions' stats the sims lean off, in numbers, never a man (14 December 2026).

College football's first reading on the heartbeat was "9 position stats lean off the real ones", and only the
members' record said which. The owner found the Lions' sims running their passer six times a game. A miss like that
reads, position by position, as a quarterback's carries simulated far above the real ones. These hold
(engine/simrecord.off_counts, engine/livecheck._sims):

  * each leaning position stat goes up as ``roles_by``: ``{stat: {position: [lines, simulated, real]}}``, the
    averages its lean is read from, and only the ones past the lean bar;
  * no name ever goes up;
  * the live check names the three that lean furthest, by their share of the line.

Run directly: `python3 tests/test_the_sims_leaning_positions_are_named_on_the_heartbeat.py`
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import livecheck as LC     # noqa: E402
from engine import simrecord as SR     # noqa: E402


def _line(name, pos, stat, sim, real):
    return {"name": name, "side": 1, "pos": pos, "stat": stat, "p10": max(0.0, sim - 2), "p50": sim,
            "p90": sim + 2, "mean": sim, "actual": float(real)}


def _games(n=24):
    """Passers simulated at six carries who take two, backs read right, and receivers' targets simulated at four
    where they see seven."""
    out = []
    for i in range(n):
        out.append({"key": f"g{i}", "date": f"2026-11-{i % 28 + 1:02d}", "final": {"away": 20, "home": 24},
                    "winner": True, "brier": {"win": 0.2, "cover": None, "over": None},
                    "err": {"margin": 1.0, "total": -2.0, "typical_margin": None, "typical_total": None},
                    "pit": {"margin": None, "total": None}, "sim": {"median": {}},
                    "players": [_line(f"Passer {i % 3}", "QB", "rush_att", 6.0, 2 + i % 2),
                                _line(f"Back {i % 3}", "RB", "rush_att", 16.0, 15 + i % 3),
                                _line(f"Wideout {i % 4}", "WR", "targets", 4.0, 7 + i % 2)]})
    return out


def test_each_leaning_position_stat_goes_up_with_its_averages_and_no_name():
    counts = SR.off_counts(SR.summary(_games(), "nfl"))
    assert counts["roles"] == 2, counts
    assert counts["roles_by"] == {"rush_att": {"QB": [24, 6.0, 2.5]}, "targets": {"WR": [24, 4.0, 7.5]}}, \
        counts["roles_by"]
    assert "RB" not in repr(counts["roles_by"]), "a position read right is not listed"
    for word in ("Passer", "Back", "Wideout"):
        assert word not in repr(counts), word


def test_the_live_check_names_the_furthest_first():
    off = SR.off_counts(SR.summary(_games(), "nfl"))
    hb = {"simgame": {"result": "played", "at": "2026-12-14T10:00:00", "off": off}}
    ctx = {"season": {"nfl"}, "slated": {"nfl"}}
    got = [p for p in LC._sims(hb, None, ctx) if "lean off the real ones" in p["what"]]
    assert len(got) == 1, got
    what = got[0]["what"]
    assert "2 position stats lean off the real ones (QB rush_att: sims 6, real 2.5 over 24 lines; " \
           "WR targets: sims 4, real 7.5 over 24 lines)" in what, what


def test_a_heartbeat_from_before_reads_as_it_did():
    hb = {"simgame": {"result": "played", "at": "2026-12-14T10:00:00", "off": {"roles": 3}}}
    got = [p for p in LC._sims(hb, None, {"season": {"nfl"}, "slated": {"nfl"}}) if "lean off" in p["what"]]
    assert len(got) == 1 and got[0]["what"].endswith("3 position stats lean off the real ones "
                                                     "(the Sim Games record names them)."), got


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
