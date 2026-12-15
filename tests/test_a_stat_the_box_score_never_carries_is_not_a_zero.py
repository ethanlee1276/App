"""A stat the game's box score does not carry is not a zero (15 December 2026).

College football's box scores carry no targets. The record graded every college receiver "0 targets", and the live
check read the sims as leaning off the real ones: "RB targets: sims 1.08, real 0 over 52 lines; TE targets: sims
1.64, real 0 over 28 lines; WR targets: sims 3.39, real 0 over 71 lines" on the public heartbeat, 14 December. Those
false zeros also fed the learned ranges (engine/simfit). These hold (engine/simrecord):

  * a stat no line in the game's box score carries is not graded (`grade_players`);
  * a man without a stat other lines in his game carry still grades a zero, as before;
  * lines graded before (every one a zero while the sims put the stat at one or more a line: `uncarried`) leave the
    record's bands, its leans by position, its men off, its page and the learned ranges;
  * a stat the sims themselves keep near zero (a power-play goal) is never read as uncarried, however many zeros.

Run directly: `python3 tests/test_a_stat_the_box_score_never_carries_is_not_a_zero.py`
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import simfit as SF        # noqa: E402
from engine import simrecord as SR     # noqa: E402


def _q(mid):
    return {"p10": max(0.0, mid - 2), "p50": mid, "p90": mid + 2, "mean": mid}


def _sim(league="cfb"):
    return {"league": league, "players": [
        {"name": "Wide Out", "side": 1, "pos": "WR",
         "lines": {"targets": _q(6.0), "receptions": _q(4.0), "rec_yds": _q(50.0)}},
        {"name": "Slot Man", "side": 1, "pos": "WR",
         "lines": {"targets": _q(3.0), "receptions": _q(2.0), "rec_yds": _q(20.0)}},
        {"name": "Run Back", "side": 0, "pos": "RB",
         "lines": {"rush_att": _q(15.0), "rush_yds": _q(70.0), "targets": _q(2.0), "receptions": _q(1.0)}}]}


def test_a_game_whose_box_carries_no_targets_grades_no_targets():
    # a college box score: catches and yards, never a target
    lines = {SR.name_key("Wide Out"): {"receptions": 5.0, "rec_yds": 61.0},
             SR.name_key("Slot Man"): {"receptions": 1.0, "rec_yds": 9.0},
             SR.name_key("Run Back"): {"rush_att": 18.0, "rush_yds": 88.0}}
    rows, _tds = SR.grade_players(_sim("cfb"), lines)
    stats = sorted({r["stat"] for r in rows})
    assert "targets" not in stats, stats
    assert stats == ["rec_yds", "receptions", "rush_att", "rush_yds"], stats
    # the back caught nothing: his catches are a zero, since the game's box carries catches
    back = [r for r in rows if r["name"] == "Run Back" and r["stat"] == "receptions"]
    assert len(back) == 1 and back[0]["actual"] == 0.0, back


def test_a_man_without_a_stat_his_game_carries_still_grades_a_zero():
    # a box that carries targets (the NFL's): the man with none on his line was not thrown at
    lines = {SR.name_key("Wide Out"): {"targets": 8.0, "receptions": 5.0, "rec_yds": 61.0},
             SR.name_key("Slot Man"): {"receptions": 0.0, "rec_yds": 0.0},
             SR.name_key("Run Back"): {"rush_att": 18.0, "rush_yds": 88.0}}
    rows, _tds = SR.grade_players(_sim("nfl"), lines)
    got = {(r["name"], r["stat"]): r["actual"] for r in rows if r["stat"] == "targets"}
    assert got == {("Wide Out", "targets"): 8.0, ("Slot Man", "targets"): 0.0, ("Run Back", "targets"): 0.0}, got


def _line(name, pos, stat, sim, real):
    return {"name": name, "side": 1, "pos": pos, "stat": stat, "p10": max(0.0, sim - 2), "p50": sim,
            "p90": sim + 2, "mean": sim, "actual": float(real)}


def _games(n=24, day0=dt.date(2026, 11, 1)):
    """College games graded before: receivers' targets simulated at 3.4 and 1.1 and stored as real zeros, their
    catches simulated at two where they make four (a real lean), the backs' carries read right."""
    out = []
    for i in range(n):
        out.append({"key": f"g{i}", "date": str(day0 + dt.timedelta(days=i)), "away": "AWY", "home": "HOM",
                    "final": {"away": 20, "home": 24}, "winner": True,
                    "brier": {"win": 0.2, "cover": None, "over": None},
                    "err": {"margin": 1.0, "total": -2.0, "typical_margin": None, "typical_total": None},
                    "pit": {"margin": None, "total": None}, "sim": {"median": {}},
                    "players": [_line(f"Wideout {i % 4}", "WR", "targets", 3.4, 0),
                                _line(f"Back {i % 3}", "RB", "targets", 1.1, 0),
                                _line(f"Wideout {i % 4}", "WR", "receptions", 2.0, 4 + i % 2),
                                _line(f"Back {i % 3}", "RB", "rush_att", 16.0, 15 + i % 3)]})
    return out


def test_lines_graded_before_leave_the_bands_the_leans_and_the_men_off():
    doc = SR.summary(_games(), "cfb")
    assert "targets" not in (doc.get("players") or {}), doc.get("players")
    assert "receptions" in doc["players"] and "rush_att" in doc["players"], doc["players"]
    roles = doc.get("lean_by_role") or {}
    assert "targets" not in roles, roles
    assert "WR" in (roles.get("receptions") or {}), roles
    off = doc.get("players_off") or []
    assert not [x for x in off if x.get("stat") == "targets"], off
    counts = SR.off_counts(doc)
    assert "targets" not in (counts.get("roles_by") or {}), counts
    assert "receptions" in (counts.get("roles_by") or {}), counts


def test_a_stat_the_sims_keep_near_zero_is_never_read_as_uncarried():
    rare = [_line(f"Skater {i}", "C", "ppg", 0.1, 0) for i in range(200)]
    assert SR.uncarried(rare) == set(), "a power-play goal is rare in the sims too"
    few = [_line(f"Wideout {i}", "WR", "targets", 3.4, 0) for i in range(SR.ROLE_MIN_N - 1)]
    assert SR.uncarried(few) == set(), "too few lines to say"
    one = few + [_line("Wideout x", "WR", "targets", 3.4, 2)]
    assert SR.uncarried(one) == set(), "one real target and the stat is carried"
    enough = few + [_line("Wideout y", "WR", "targets", 3.4, 0)]
    assert SR.uncarried(enough) == {"targets"}
    assert SR.uncarried([None, "x", {"stat": "targets", "actual": "n/a"}]) == set()


def test_the_page_shows_no_band_for_an_uncarried_stat():
    games = _games()
    newest = sorted(games, key=lambda r: r["date"], reverse=True)
    today = dt.date.fromisoformat(newest[0]["date"])
    real_rows = SR.rows
    SR.rows = lambda where, league="nfl": newest
    try:
        doc = SR.record_doc("/nonexistent", "cfb", today=today)
    finally:
        SR.rows = real_rows
    first = doc["games"][0]
    stats = {ln[2] for ln in first.get("lines") or []}
    assert stats == {"receptions", "rush_att"}, first.get("lines")
    assert first["inside"][1] == 2, first["inside"]


def test_the_learned_ranges_skip_an_uncarried_stat():
    got = SF.fit_league(_games(60), "cfb")
    stats = got.get("stats") or {}
    assert "targets" not in stats, sorted(stats)
    assert "receptions" in stats and "rush_att" in stats, sorted(stats)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
