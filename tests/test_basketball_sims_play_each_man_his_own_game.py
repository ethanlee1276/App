"""Basketball's Sim Game plays each man his own game, and the game shown reads like the typical lines
(engine/simcourt, engine/simcourtboard; the NBA's, college basketball's and the WNBA's).

Ethan, 2026-12-02: "dial in the nba simulations more ... A lot of the final scores and shit we come up with for nba
isn't even bettable bc it's so wonky".

Replayed on real 2025-26 nights (each club as of that morning, the men who did not play left out), the engine's own
share-out of shots came out flat: a 19-point scorer played to 10 and a 5-point reserve to 9, and the game shown was
matched on six lines, so the rest of its box score sat 4 points from the typical lines. What is held here:
  * a man the board does not price carries his own points, rebounds, assists and threes a minute into the game
    (`_per_min`, from OWN_MIN minutes on file), a priced man keeps the board's, and a man with too few minutes keeps
    neither;
  * the engine turns those rates into his line at his minutes tonight and the calibration pulls him to it, as it
    pulls a priced man to the board's: the scorer scores like himself;
  * the game shown is matched on every rotation man's points, and on his rebounds and assists where they are his game;
  * the engine's version moved, so every kept game is played again and the learned ranges start over.

Run directly: `python3 tests/test_basketball_sims_play_each_man_his_own_game.py`
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))


def _court():
    from engine import simcourt as C, simcourtboard as CB
    T = __import__("test_sim_basketball")
    return C, CB, T


def test_a_man_the_board_does_not_price_carries_his_own_rates():
    _, CB, _ = _court()
    assert CB.RATES_VERSION >= 3, "the kept rates are read again for their points and threes a minute"
    rates = {"HOM": {"Scorer": {"min": 30.0, "minutes": 600.0, "pts": 0.9, "fg3m": 0.1, "ast": 0.1, "oreb": 0.02,
                                "dreb": 0.13, "games": 20, "missed": 0},
                     "Priced": {"min": 32.0, "minutes": 640.0, "pts": 0.7, "fg3m": 0.05, "ast": 0.2, "oreb": 0.03,
                                "dreb": 0.2, "games": 20, "missed": 0},
                     "Call-up": {"min": 8.0, "minutes": 24.0, "pts": 0.5, "fg3m": 0.0, "ast": 0.05, "oreb": 0.01,
                                 "dreb": 0.1, "games": 3, "missed": 0}}}
    proj = {"HOM": {"Priced": {"pts": 24.5, "min": 33.0}}}
    t = CB.team_inputs("HOM", {"home": "HOM", "away": "AWY"}, rates, proj, set())
    assert t["proj"]["Priced"] == {"pts": 24.5, "min": 33.0}, "a priced man keeps the board's line"
    per = t["proj"]["Scorer"]["_per_min"]
    assert per == {"pts": 0.9, "reb": 0.15, "ast": 0.1, "fg3m": 0.1}, per
    assert "Call-up" not in t["proj"], f"under {CB.OWN_MIN} minutes on file his rates say too little"


def test_the_rates_row_carries_points_and_threes_a_minute():
    _, CB, _ = _court()
    games = [{"date": f"2099-01-{d:02d}", "game_id": str(d), "team": "HOM", "starter": True, "min": 30.0,
              "pts": 27.0, "fga": 20.0, "fgm": 10.0, "fta": 6.0, "ftm": 5.0, "fg3a": 6.0, "fg3m": 3.0, "tov": 3.0,
              "ast": 4.0, "oreb": 1.0, "reb": 6.0, "stl": 1.0, "blk": 0.0} for d in range(1, 11)]
    rates = CB.player_rates(None, ["HOM"], (2099,), games_by_player={"Scorer": {"team": "HOM", "games": games}},
                            shots=[])
    row = rates["HOM"]["Scorer"]
    assert row["pts"] == 0.9 and row["fg3m"] == 0.1, row


def test_the_engine_plays_an_unpriced_scorer_to_his_own_line():
    C, _, T = _court()

    def scorer_points(with_rates):
        inputs = T._inputs()
        team = inputs["teams"]["HOM"]
        # a bench scorer: a reserve's minutes, a starter's appetite for the ball
        if with_rates:
            team["proj"] = {"HOM G6": {"_per_min": {"pts": 1.0}}}
        out = C.run(inputs, trials=600, date="2099-01-01", cal_trials=400)
        row = next(p for p in out["players"] if p["name"] == "HOM G6")
        return row["lines"]["pts"]["mean"], row["lines"]["min"]["mean"]
    flat, mins = scorer_points(False)
    own, mins_own = scorer_points(True)
    assert own > flat + 4, (flat, own)
    assert abs(own - mins_own) < 0.2 * mins_own + 2, f"a point a minute at {mins_own:.1f} minutes, played {own:.1f}"


def test_the_game_shown_is_matched_on_every_rotation_line():
    C, _, T = _court()
    m = C.Match(T._inputs())
    runs = C.simulate(m, 300, C.base_seed(m.home, m.away, "2099-01-01"))
    keys = C._key_players(m, runs)
    rotation = [p for o in (0, 1) for p in m.side_players[o] if (C._avg(runs, p, C.MIN) or 0) / 60.0 >= C.KEY_MIN]
    assert len(rotation) >= 14, "both sides' rotations"
    assert {(p, C.PTS) for p in rotation} <= set(keys), "every rotation man's points"
    for p, s in keys:
        if s == C.REB:
            assert C._avg(runs, p, C.REB) >= C.KEY_REB
        if s == C.AST:
            assert C._avg(runs, p, C.AST) >= C.KEY_AST
    assert any(s == C.REB for _, s in keys) and any(s == C.AST for _, s in keys)
    # 2 for this change; 3 since 3 December (tests/test_basketball_sims_rotate_like_a_real_night.py)
    assert C.VERSION >= 2, "the kept games are played again by the new engine, and the learned ranges start over"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
