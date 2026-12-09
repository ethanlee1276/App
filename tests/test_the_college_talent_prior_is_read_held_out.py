"""College football's recruiting prior, read held out (engine/talentheld; H25, registered 9 December 2026).

Section 10's candidate, the owner's yes: "recruiting and talent composites move the preseason and early-season team
ratings toward the results", tested by the held-out margin error in weeks 1 to 4 of 2022 to 2025, with and without
them. The college build already blends the prior in (cfb_build.attach_talent), but its weight counts a rating's games
and a September rating is pooled with last season's, so it sits at its floor; `homecheck.py talent` reads three arms on
the box: without the prior, the prior as built, and the prior as talent.py specifies it (a quarter at the start,
decaying by this season's games). Every number a date projects is built from the games before it and the seasons
before its own.

    python3 tests/test_the_college_talent_prior_is_read_held_out.py
"""
import datetime as dt
import json
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db, talentheld as TH                                   # noqa: E402
from engine.cfb import talent as T                                         # noqa: E402

TEAMS = [f"T{i:02d}" for i in range(20)]
SEASONS = range(2017, 2023)


class Source:
    """attach_talent's inputs, from the fixture's own composites: talent only (the other three come back empty)."""

    def __init__(self, talent, broken=()):
        self.talent, self.broken, self.calls = talent, set(broken), []

    def get(self, kind, year):
        self.calls.append((kind, year))
        if kind in self.broken:
            raise RuntimeError("feed down")
        return dict(self.talent.get(year, {})) if kind == "talent" else {}


def _world(seed=7, late_score=None):
    """Six seasons of twenty teams, twelve Saturdays each from the last one in August: a season's strength is eight
    points a standard deviation of that season's own talent, drawn fresh each year, so last season's results say
    nothing of this one and the composite says nearly all of it. The rows keep no week number, as the mirror's do.
    2022 adds a "week 0" game the Saturday before (read with week one), a week-2 game the table holds twice (the next
    day's copy) and a December bowl ESPN numbers week 1 (never read)."""
    rng = random.Random(seed)
    c = db.connect(Path(tempfile.mkdtemp()) / "history.db")
    talent = {}
    for season in SEASONS:
        z = {t: rng.gauss(0, 1) for t in TEAMS}
        talent[season] = {t: round(500 + 100 * v, 3) for t, v in z.items()}
        start = dt.date(season, 8, 28)
        start += dt.timedelta(days=(5 - start.weekday()) % 7)        # week one's Saturday
        if season == 2022:
            zero = (start - dt.timedelta(days=7)).isoformat()
            margin = 8 * (z['T00'] - z['T01']) + 2.5
            c.execute("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score, "
                      "extra, date) VALUES ('cfb', 2022, ?, 'zero', 'T00', 'T01', ?, ?, ?, ?)",
                      (zero, max(0, round(28 + margin / 2)), max(0, round(28 - margin / 2)),
                       json.dumps({"neutral": True}), zero))
        for week in range(1, 13):
            day = (start + dt.timedelta(days=7 * (week - 1))).isoformat()
            order = TEAMS[:]
            rng.shuffle(order)
            for i in range(0, 20, 2):
                home, away = order[i], order[i + 1]
                margin = 8 * (z[home] - z[away]) + 2.5 + rng.gauss(0, 6)
                hs, as_ = max(0, round(28 + margin / 2)), max(0, round(28 - margin / 2))
                if late_score is not None and season == 2022 and week == 10 and i == 0:
                    hs, as_ = late_score
                c.execute("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score, "
                          "extra, date) VALUES ('cfb', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                          (season, day, f"{season}-{week}-{i}", home, away, hs, as_,
                           json.dumps({"home_name": home, "away_name": away}), day))
                if season == 2022 and week == 2 and i == 0:
                    nxt = (dt.date.fromisoformat(day) + dt.timedelta(days=1)).isoformat()
                    c.execute("INSERT INTO games (sport, season, period, game_id, home, away, home_score, "
                              "away_score, extra, date) VALUES ('cfb', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                              (season, nxt, f"{away}@{home}", home, away, hs, as_,
                               json.dumps({"week": 2}), nxt))
        if season == 2022:
            c.execute("INSERT INTO games (sport, season, period, game_id, home, away, home_score, away_score, "
                      "extra, date) VALUES ('cfb', 2022, '2022-12-20', 'bowl', 'T00', 'T01', 30, 20, ?, "
                      "'2022-12-20')", (json.dumps({"week": 1, "neutral": True}),))
    c.commit()
    return c, talent


def test_only_the_opening_weeks_are_read_once_each():
    c, talent = _world()
    got = TH.walk(c, Source(talent), seasons=(2022,))
    rows = got["rows"]
    dates = sorted({r["date"] for r in rows})
    # Week 0 (27 August) and weeks 1-4 (3 to 24 September), by the calendar: no week number is stored.
    assert dates == ["2022-08-27", "2022-09-03", "2022-09-10", "2022-09-17", "2022-09-24"], dates    # no bowl
    assert len(rows) == 41, len(rows)                    # ten games a week, week 0's one, the week-2 copy read once
    assert all(r["prior_sides"] == 2 for r in rows)
    assert [(r["home"], r["away"]) for r in rows if r["date"] == "2022-08-27"] == [("T00", "T01")]
    s = got["seasons"][2022]
    assert s["window"] == ("2022-08-27", "2022-09-26"), s["window"]      # through the Monday after week 4
    assert s["fit_years"] == [2018, 2019, 2020, 2021] and s["fit"].fitted, s
    assert s["missing"] == ["blue", "returning", "portal"], s["missing"]


def test_week_one_is_the_first_busy_saturday():
    def row(day):
        return {"period": day}
    rows = ([row("2025-08-23")] * 4 + [row("2025-08-28")] * 6 + [row("2025-08-30")] * 50 + [row("2025-09-06")] * 60
            + [row("2025-10-04")] * 64 + [row("2025-12-20")] * 2)
    assert TH.opening_window(rows) == (dt.date(2025, 8, 23), dt.date(2025, 9, 22))
    # A thin Saturday is not week one's, however early: four games against a busiest Saturday of sixty-four.
    assert TH.opening_window([row("2025-08-23")] * 4 + [row("2025-10-04")] * 64)[0] == dt.date(2025, 8, 23)
    assert TH.opening_window([row("2025-08-23")] * 4 + [row("2025-10-04")] * 64)[1] == dt.date(2025, 10, 27)
    assert TH.opening_window([]) is None and TH.opening_window([row("2025-08-28")]) is None      # no Saturday
    assert not TH.opening(row("2025-12-20"), TH.opening_window(rows))                            # a bowl
    assert TH.opening(row("2025-09-22"), TH.opening_window(rows))                                # week 4's Monday


def test_a_later_score_moves_nothing_an_earlier_date_projected():
    a, talent = _world()
    b, _ = _world(late_score=(70, 0))                     # week 10 of 2022, a game after every date read
    ra = TH.walk(a, Source(talent), seasons=(2022,))["rows"]
    rb = TH.walk(b, Source(talent), seasons=(2022,))["rows"]
    assert len(ra) == len(rb) == 41
    for x, y in zip(ra, rb):
        for arm in TH.ARMS:
            assert x[arm] == y[arm], (arm, x, y)


def test_the_prior_as_specified_beats_last_seasons_results_where_talent_is_the_season():
    c, talent = _world()
    rows = TH.walk(c, Source(talent), seasons=(2022,))["rows"]
    s = TH.summarize(rows)
    a, b, sp = s["without"]["mae"], s["as_built"]["mae"], s["as_specified"]["mae"]
    # The built blend carries the floor (a pooled rating's twelve-plus games), so it barely moves; the specified one
    # carries a quarter at the start and wins clearly.
    assert sp < b < a, (a, b, sp)
    assert a - b < 0.25 * (a - sp), (a, b, sp)
    assert s["as_specified"]["diff"][0] < 0 and s["as_specified"]["diff"][2] == 41


def test_the_specified_weight_is_a_quarter_then_the_schedule():
    assert TH.spec_weight(0) == T.PRIOR_START == 0.25
    assert TH.spec_weight(3) == T.prior_weight(3) == 0.19
    assert TH.spec_weight(20) == T.PRIOR_FLOOR
    # Returning production shades it as prior_weight shades its own: more back keeps it longer.
    assert TH.spec_weight(0, 0.8) > TH.spec_weight(0) > TH.spec_weight(0, 0.2)
    assert abs(TH.spec_weight(0, 0.8) / TH.spec_weight(0) - T.prior_weight(1, 0.8) / T.prior_weight(1)) < 1e-3


def test_the_interval_is_clustered_by_date():
    mean, half, n = TH.clustered([("d1", 1.0), ("d1", 1.0), ("d2", -1.0), ("d2", -1.0)])
    # Two dates, their sums of residuals +2 and -2: (2 / 1) * (4 + 4) / 4 ** 2 = 1, so the half-width is 1.96.
    assert (mean, n) == (0.0, 4) and abs(half - 1.96) < 1e-9, half
    assert TH.clustered([]) == (None, None, 0)
    assert TH.clustered([("d1", 2.0)])[1] is None        # one date: no interval


def test_the_verdict_is_the_registered_bar():
    def s(mean, half):
        return {"as_specified": {"diff": (mean, half, 100)}}
    assert TH.verdict(s(-0.5, 0.2), {2022: s(-0.4, 0.3)}, "as_specified").startswith("EARNS")
    assert TH.verdict(s(-0.5, 0.6), {}, "as_specified") == "does not: the interval spans zero"
    assert TH.verdict(s(0.5, 0.2), {}, "as_specified").startswith("does not: error UP")
    assert "worse in 2023" in TH.verdict(s(-0.5, 0.2), {2023: s(0.4, 0.3)}, "as_specified")
    assert TH.verdict({}, {}, "as_built") == "no read (too few games)"


def test_the_report_says_each_arm_and_a_feed_down_is_named():
    c, talent = _world()
    out = "\n".join(TH.report(c, Source(talent), seasons=(2022,)))
    for words in ("H25, registered 2026-12-09", "games read: 41", "without the prior", "the prior as built",
                  "the prior as specified", "VERDICT, the prior as built", "VERDICT, the prior as specified",
                  "fitted on 80 team-seasons", "the owner's word, next September"):
        assert words in out, (words, out)
    down = "\n".join(TH.report(c, Source(talent, broken={"talent"}), seasons=(2022,)))
    assert "no prior: the composite came back empty" in down, down
    assert "no opening games" in "\n".join(TH.report(c, Source(talent), seasons=(2016,)))


def test_homecheck_runs_it_by_name_only():
    import homecheck
    fn, desc, auto = homecheck.CHECKS["talent"]
    assert fn is homecheck.talent and auto is False and "H25" in desc
    src = (ROOT / "homecheck.py").read_text()
    assert "engine import talentheld" in src or "from engine import talentheld" in src


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
