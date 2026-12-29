"""College football's "How each pick holds up" reads college football's own numbers (engine/scriptodds.CFB_STEPS).

Measured on six seasons and on 6,909 of our own graded college props (the module says how). Held here: the parts that
beat the NFL's both ways round are college's, the rest are the NFL's untouched, the quarterback's runs turn the college
way (a sack counts as his run there), and a high college total is likelier to land low than high.

Run directly: ``python3 tests/test_college_football_has_its_own_numbers_for_how_a_pick_holds_up.py``
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import scriptodds as K                         # noqa: E402

GAME = {"home": "ORE", "away": "OSU", "spread": -4.5, "total": 52.5}


def _pick(sport, market, pos, team="OSU", p=.6):
    sh = K.shares(sport, GAME)
    return sh, K.pick(sport, {"market": market, "side": "OVER", "line": 9.5, "team": team, "position": pos}, p, sh)


def test_a_college_quarterbacks_runs_rise_when_his_team_loses_and_an_nfl_ones_fall():
    college, pro = K.steps("cfb", "rush_att", 8.5, "QB")[0], K.steps("nfl", "rush_att", 8.5, "QB")[0]
    assert college[3] > 0 > college[0] and college[4] > college[5], college
    assert pro[3] < 0 and pro[4] < 0, pro
    yards = K.steps("cfb", "rush_yds", 30.5, "QB")[0]
    assert yards[0] > 0 > yards[5], yards


def test_a_college_back_sits_once_the_rout_is_won():
    runs = K.steps("cfb", "rush_att", 14.5, "RB")[0]
    assert runs[1] > runs[2] > runs[0] > 0, runs


def test_only_the_parts_that_beat_the_nfls_both_ways_are_replaced():
    changed = [(k, i) for k in K.CFB_STEPS for i in (0, 1) if K.CFB_STEPS[k][i] != K.FOOTBALL_STEPS[k][i]]
    assert len(changed) == 18, changed
    assert set(K.CFB_STEPS) == set(K.FOOTBALL_STEPS), "a market fell out of college's table"
    for k in (("WT", "receptions"), ("QB", "pass_att"), ("QB", "pass_cmp"), ("QB", "pass_yds"), ("RB", "receptions"),
              ("K", "kick_pts"), ("LB", "tackles_ast")):
        assert K.CFB_STEPS[k] == K.FOOTBALL_STEPS[k], k


def test_every_number_is_near_nothing_on_average():
    """Each half of a line is measured round his own usual, so no part may lean one way."""
    often = (.20, .14, .17, .16, .13, .20)
    for (who, m), (margins, totals) in K.CFB_STEPS.items():
        assert len(margins) == 6 and len(totals) == 3
        assert abs(sum(a * b for a, b in zip(margins, often))) < .2, (who, m, margins)


def test_how_often_a_college_total_lands_far_off_goes_with_the_total():
    low = {t: K.shares("cfb", dict(GAME, total=t))["total"] for t in (44.5, 48.5, 54.5, 63.5)}
    assert low[63.5][0] > .30 > low[54.5][0] > low[44.5][0], low
    assert low[63.5][0] > low[63.5][2] and low[44.5][2] > low[44.5][0], low
    for v in low.values():
        assert abs(sum(v) - 1.0) < 1e-9
    none = K.shares("cfb", {"home": "ORE", "away": "OSU", "spread": -4.5})["total"]
    assert abs(none[0] - .261) < 1e-9 and abs(none[2] - .261) < 1e-9, none
    assert K.shares("nfl", dict(GAME, total=63.5))["total"][0] == .219, "the NFL's does not move with its total"


def test_a_margin_lands_from_its_spread_as_college_margins_do():
    """539 favorites of 12 to 16: won by 15 or more 47.3% of the time, lost 16.9%. 873 of 5 to 9: the underdog won by 15 or
    more 6.1% of the time, which the wider curve used before put at 10%."""
    big = K.shares("cfb", {"home": "ORE", "away": "OSU", "spread": -14.0, "total": 52.5})["margin"]
    assert abs(big[0] - .473) < .03 and abs(sum(big[3:]) - .169) < .03, big
    small = K.shares("cfb", {"home": "ORE", "away": "OSU", "spread": -6.7, "total": 52.5})["margin"]
    assert small[-1] < .09, small


def test_a_pick_still_averages_back_to_its_own_chance():
    for market, pos in (("rush_att", "QB"), ("rush_yds", "RB"), ("rec_yds", "WR")):
        sh, got = _pick("cfb", market, pos)
        for axis in ("margin", "total"):
            assert abs(sum(a * w for a, w in zip(got[axis], sh[axis])) - .6) < 1e-6, (market, axis, got)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
