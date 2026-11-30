"""Basketball's combos read tonight's defence through their parts; college walks its own (step AJT, 30 Nov 2026).

Points + rebounds + assists and the two-stat combos had no Matchup step: each part's defence was measured to reach a
player, the sum's never was. Now each part's multiplier (its factor at its league's transfer) is weighted by the
player's own recent mix of the parts. On five seasons of ESPN's box scores, each held out, closer in every season,
every combo and every league. College basketball's transfer is its own walk (points 0.93, rebounds the whole lean),
its threes read the tries and its overtime games count at regulation; the WNBA's points take the whole lean.

    python3 tests/test_a_combo_reads_the_defence_through_its_parts.py
"""
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import nba_build as B                                             # noqa: E402
from engine import hoopsdvp as H                                  # noqa: E402
from engine.nba.pipeline import project                         # noqa: E402

RATING = {"MIA": {"pts": {"pg": 120.0, "league": 110.0, "rank": 2, "of": 30, "games": 20, "factor": 1.08},
                  "reb": {"pg": 40.0, "league": 44.0, "rank": 28, "of": 30, "games": 20, "factor": 0.90},
                  "ast": {"pg": 27.0, "league": 26.0, "rank": 9, "of": 30, "games": 20, "factor": 1.04}}}


def test_a_combo_weighs_each_parts_defence_by_his_own_mix():
    scorer = {"pts": 30.0, "reb": 5.0, "ast": 5.0}
    big = {"pts": 10.0, "reb": 14.0, "ast": 2.0}
    m1, note = H.projection_mult("nba", RATING, "MIA", "pra", mix=scorer)
    assert m1 == round((30 * 1.08 + 5 * 0.90 + 5 * 1.04) / 40, 4) and m1 > 1.0
    assert "points +8%, rebounds -10%, assists +4%" in note and "his own mix" not in note
    assert "weighted by this player's own mix" in note and "on the projection" in note
    m2, _ = H.projection_mult("nba", RATING, "MIA", "pra", mix=big)
    assert m2 < 1.0, "a rebounder's combo leans on the rebounds this defence keeps from him"
    m3, _ = H.projection_mult("nba", RATING, "MIA", "pts_reb", mix=big)
    assert m3 == round((10 * 1.08 + 14 * 0.90) / 24, 4)
    # Each part at its league's transfer: college's points reach at 0.93.
    m4, _ = H.projection_mult("cbb", RATING, "MIA", "pts_ast", mix=scorer)
    assert m4 == round((30 * (1 + 0.93 * 0.08) + 5 * 1.04) / 35, 4)


def test_no_mix_or_a_missing_part_reads_nothing_and_the_switch_turns_it_off():
    scorer = {"pts": 30.0, "reb": 5.0, "ast": 5.0}
    assert H.projection_mult("nba", RATING, "MIA", "pra") == (1.0, ""), "no mix, no read"
    thin = {"MIA": {k: v for k, v in RATING["MIA"].items() if k != "ast"}}
    assert H.projection_mult("nba", thin, "MIA", "pra", mix=scorer) == (1.0, "")
    assert H.projection_mult("nba", RATING, "BOS", "pra", mix=scorer) == (1.0, "")
    assert H.projection_mult("mlb", RATING, "MIA", "pra", mix=scorer) == (1.0, "")
    even = {"MIA": {m: dict(r, factor=1.0) for m, r in RATING["MIA"].items()}}
    assert H.projection_mult("nba", even, "MIA", "pra", mix=scorer) == (1.0, "")
    old = os.environ.get(H.COMBO_ENV)
    try:
        os.environ[H.COMBO_ENV] = "off"
        assert H.projection_mult("nba", RATING, "MIA", "pra", mix=scorer) == (1.0, "")
        assert not H.reads("nba", "pra") and H.reads("nba", "pts")
    finally:
        if old is None:
            os.environ.pop(H.COMBO_ENV, None)
        else:
            os.environ[H.COMBO_ENV] = old
    assert H.reads("nba", "pra") and H.reads("wnba", "pra") and H.reads("cbb", "reb_ast")
    assert not H.reads("wnba", "stl") and not H.reads("nhl", "pra")


def test_his_mix_is_his_newest_twenty_at_the_recency_weights():
    hist = {"pts": [20.0] * 5 + [10.0] * 5 + [0.0] * 10 + [99.0] * 5, "reb": [4.0] * 25, "ast": [2.0] * 25}
    mix = H.part_mix(hist, "pra")
    assert abs(mix["pts"] - (0.6 * 5 * 20 + 0.25 * 5 * 10) / 5.75) < 1e-9, "the 21st game on is not read"
    assert mix["reb"] == 4.0 and mix["ast"] == 2.0
    assert H.part_mix(hist, "pts") is None and H.part_mix(None, "pra") is None
    assert H.part_mix({"pts": [1.0], "reb": [1.0]}, "pra") is None, "a part with no games reads nothing"
    assert set(H.part_mix(hist, "reb_ast")) == {"reb", "ast"}


def _prop(**kw):
    p = {"player": "A Starter", "team": "BOS", "opponent": "NYK", "market": "pra", "line": 30.5, "over_odds": -110,
         "under_odds": -110, "book": "FanDuel", "minutes": [34.0] * 8, "values": [30.0] * 8, "is_starter": True,
         "spread": -3.0, "is_favorite": True, "rest": "1day"}
    p.update(kw)
    return p


def test_the_projection_multiplies_it_in_and_the_chain_shows_the_step():
    flat = project(_prop())
    read = project(_prop(dvp_mult=1.05, dvp_note="Matchup: NYK — points +6%"))
    assert read["projection"] > flat["projection"]
    keys = [st.get("key") for st in (read["chain"].get("steps") or [])]
    assert "matchup" in keys
    keys0 = [st.get("key") for st in (flat["chain"].get("steps") or [])]
    assert "matchup" in keys0, "a combo the defence reads shows its step even when tonight's is even"
    build = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert "_mix = _dvp0.part_mix(h, prop.market)" in build
    assert "_dvp0.projection_mult(args.league, _dvp_rating, _opp, prop.market, mix=_mix)" in build


def test_college_walks_its_own_and_reads_the_tries_at_the_whole_lean():
    assert H.TRANSFER["cbb"]["pts"] == 0.93 and H.TRANSFER["cbb"]["reb"] == 1.0
    assert H.TRANSFER["wnba"]["pts"] == 1.0
    assert H.TRIES_TRANSFER == {"nba": 1.0, "cbb": 1.0}
    tried = {"TRY": {"fg3m": {"pg": 7.0, "league": 7.5, "rank": 200, "of": 360, "games": 12, "factor": 1.10,
                              "tries_pg": 26.0, "league_tries": 23.0, "tries_rank": 5}}}
    made = {"TRY": {"fg3m": dict(tried["TRY"]["fg3m"])}}
    made["TRY"]["fg3m"].pop("tries_pg")
    assert H.projection_mult("cbb", tried, "TRY", "fg3m")[0] == 1.10, "the tries at the whole lean"
    assert H.projection_mult("cbb", made, "TRY", "fg3m")[0] == round(1 + 0.89 * 0.10, 4), "the makes at 0.89"


def test_a_college_overtime_counts_at_forty_minutes():
    assert B.regulation_share(200.0, "cbb") == 1.0
    assert abs(B.regulation_share(225.0, "cbb") - 40 / 45) < 1e-9, "one overtime"
    assert abs(B.regulation_share(250.0, "cbb") - 40 / 50) < 1e-9, "two"
    assert B.regulation_share(210.0, "cbb") == 1.0, "a rounding of the box, not an overtime"
    assert B.regulation_share(400.0, "cbb") == 1.0, "two clubs under one code on one day is not one game"
    assert abs(B.regulation_share(265.0) - 48 / 53) < 1e-9 and B.regulation_share(480.0) == 1.0
    assert "wnba" not in B.REGULATION, "the WNBA's overtime read one season worse"
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT, "
                 "team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL)")
    for i, day in enumerate(["2026-11-20", "2026-11-22", "2026-11-24", "2026-11-26"]):
        ot = day == "2026-11-24"
        for k in range(10):
            mins = (30.0 if k < 5 else 10.0) * (45 / 40 if ot else 1.0)       # 200 a regulation college game
            conn.execute("INSERT INTO player_game_logs VALUES ('cbb', 2027, ?, ?, ?, 'DUKE', 'UNC', ?, 1, 'min', ?)",
                         (day, f"g{i}", f"Devil {k}", "S" if k < 5 else "B", mins))
            conn.execute("INSERT INTO player_game_logs VALUES ('cbb', 2027, ?, ?, ?, 'DUKE', 'UNC', 'S', 1, 'pts', 9)",
                         (day, f"g{i}", f"Devil {k}"))
    h = B.player_history(conn, {"DUKE"}, "cbb", seasons=[2027])["Devil 0"]
    assert h["dates"][1] == "2026-11-24" and round(h["minutes"][1], 2) == 33.75
    assert h["minutes_regulation"][1] == 30.0 and h["minutes_regulation"][0] == 30.0


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
