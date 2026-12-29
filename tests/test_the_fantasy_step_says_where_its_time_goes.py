"""The fantasy step says where its time goes (fantasy_build.main's stage clock, engine/stageclock).

The fantasy page's step took 59.0 and 44.2 seconds of the round in the two health files of 28 December 2026, beside the
boards' stage tables, with nothing to say where: the build printed no stage clock. What these hold, on a whole build
made offline:

  * the build prints one line a stage, in the order it runs them, and the loop reads every one back;
  * its closing summary is still its last line, the one the loop reports, and a history with no season still builds;
  * the page is the page the stages were added to: the clock writes nothing on it.

Run directly: `python3 tests/test_the_fantasy_step_says_where_its_time_goes.py`
"""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import fantasy_build as B                                           # noqa: E402
from engine import db, gate, offseason, stageclock                  # noqa: E402
from engine.sources import nflverse                                 # noqa: E402
from engine.sources.fetch import DataUnavailable                    # noqa: E402

STAGES = ["players feed", "draft kit", "schedule + moves", "usage + buy and sell", "faces + team stamps", "camp watch",
          "the page", "publish"]


def _rows(weeks=6):
    """A made-up season: four clubs, a passer, two backs and three catchers each."""
    out = []
    for team, opp in (("AAA", "BBB"), ("BBB", "AAA"), ("CCC", "DDD"), ("DDD", "CCC")):
        for n, pos in enumerate(("QB", "RB", "RB", "WR", "WR", "TE")):
            for wk in range(1, weeks + 1):
                work = 3 + (n * 7 + wk * (n + 2) + ord(team[0])) % 11
                for market, value in (("targets", 0 if pos == "QB" else work), ("carries", work if pos == "RB" else 1),
                                      ("receptions", work // 2), ("air_yards", 8.5 * work),
                                      ("fp_ppr", 1.7 * work + n), ("xfp", 1.5 * work + 1), ("rz_tgt", work % 3)):
                    out.append({"sport": "nfl", "season": 2026, "period": f"{wk:03d}", "game_id": f"{team}{opp}{wk}",
                                "player": f"{chr(65 + n)}ndy {team.title()}{pos}{n}", "team": team, "opponent": opp,
                                "position": pos, "home": 1, "market": market, "value": float(value)})
    return out


def _build(rows=None):
    """One whole build offline: what it printed, and the page it was about to publish."""
    tmp = Path(tempfile.mkdtemp())
    conn = db.connect(str(tmp / "h.db"))
    db.upsert_player_logs(conn, _rows() if rows is None else rows)
    conn.commit()
    conn.close()
    page: dict = {}

    def no_schedule(*_a, **_k):
        raise DataUnavailable("not here")
    real = [(o, k, getattr(o, k)) for o, k in ((B, "connect"), (offseason, "load_sleeper_players"),
                                              (offseason, "load_trending"), (nflverse, "load_schedules"),
                                              (nflverse, "headshot_map"), (gate, "publish"))]
    clock, argv, said = dict(stageclock._STATE), sys.argv, io.StringIO()
    try:
        B.connect = lambda: db.connect(str(tmp / "h.db"))
        offseason.load_sleeper_players = offseason.load_trending = lambda *a, **k: None
        nflverse.load_schedules, nflverse.headshot_map = no_schedule, lambda *a, **k: {}
        gate.publish = lambda out, p, name: page.update(json.loads(json.dumps(out)))
        sys.argv = ["fantasy_build.py", "--out", str(tmp / "fantasy.json")]
        with contextlib.redirect_stdout(said):
            B.main()
    finally:
        sys.argv = argv
        stageclock._STATE.clear()
        stageclock._STATE.update(clock)
        for o, k, v in real:
            setattr(o, k, v)
    return said.getvalue().splitlines(), page


def test_the_build_prints_a_line_a_stage_and_its_summary_last():
    said, page = _build()
    assert list(stageclock.parse(said)) == STAGES, said
    assert sum("⏱" in ln and "›" not in ln for ln in said) == len(STAGES), "each stage once, or the loop adds them up"
    assert said[-1].startswith("Fantasy: season 2026, "), said[-1]
    assert len(page["usage"]) == 24 and page["draft_kit"]["board"], "a page with rows on it"
    assert not any("clock" in k or "stage" in k for k in page), sorted(page)


def test_a_history_with_no_season_still_builds():
    said, page = _build(rows=[])
    assert page["season"] is None and "ingest.py nfl" in page["note"]
    assert list(stageclock.parse(said)) == ["publish"], said


def test_the_clock_starts_before_the_first_read():
    src = (ROOT / "fantasy_build.py").read_text(encoding="utf-8")
    body = src[src.index("def main("):]
    order = ["_clock.start()", "conn = connect()"] + [f'_clock.mark("{s}")' for s in STAGES]
    at = [body.index(x) for x in order]
    assert at == sorted(at) and body.count("_clock.mark(") == len(STAGES), at


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
