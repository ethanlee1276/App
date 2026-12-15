"""A passer's snow is his receivers' (engine/weather.SNOW_PASSER, 15 December 2026).

A quarterback's 22 snow starts are too few for the weather fit to measure alone, so it left his yards and completions
untouched in snow while his pass catchers measured x0.834 and x0.805: the same throws, cut on one side of the ball.
His yards are their yards, so his cut is theirs at their share of a team's receiving (wide receivers and tight ends
85.9% of the yards and 79.0% of the catches, 2023-2024) and none on the backs' (never measured in snow). Whole teams
did worse in snow (x0.795 passing yards, 42 team-games 2016-2026). These hold:

  * a passer's yards and completions take SNOW_PASSER's cut at the snow's chance, as every snow cut is taken;
  * the numbers are the receivers' measured cuts at those shares;
  * the weather fit's own tables (`shipped`) never carry it, and rain is as it was.

Run directly: `python3 tests/test_a_passers_snow_is_his_receivers.py`
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import weather as W               # noqa: E402
from engine.models import Weather             # noqa: E402


def test_a_passer_s_snow_is_his_receivers():
    snow = Weather(temp_f=28.0, wind_mph=3.0, precip_chance=1.0, snow=True, measured=True)
    qb = W.evaluate_weather(snow, "QB").multipliers
    assert abs(qb["pass_yds"] - 0.857) < 1e-9 and abs(qb["pass_cmp"] - 0.845) < 1e-9, qb
    assert abs(0.859 * W.SNOW[("rec_yds", "WRTE")] + 0.141 - W.SNOW_PASSER[("pass_yds", "QB")]) < 0.001
    assert abs(0.790 * W.SNOW[("receptions", "WRTE")] + 0.210 - W.SNOW_PASSER[("pass_cmp", "QB")]) < 0.001
    assert ("pass_yds", "QB") not in W.shipped()["snow"], "derived, never what the fit ships"
    rain = W.evaluate_weather(Weather(temp_f=50.0, wind_mph=3.0, precip_chance=1.0, rain=True, measured=True), "QB")
    assert abs(rain.multipliers["pass_yds"] - W.RAIN[("pass_yds", "QB")]) < 1e-9, "rain as before"



def test_at_a_chance_it_takes_that_share_of_the_cut():
    half = W.evaluate_weather(Weather(temp_f=28.0, wind_mph=3.0, precip_chance=0.5, snow=True, measured=True), "QB")
    assert abs(half.multipliers["pass_yds"] - (1 - 0.5 * (1 - 0.857))) < 1e-9, half.multipliers
    assert any(r.startswith("Snow 50% likely") and "passing yards" in r for r in half.reasons), half.reasons


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
