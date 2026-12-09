"""H3: the NFL's counts on a negative binomial against the board's normal, held out by season (the audit's 4.4).

9 December 2026. `python3 homecheck.py shapes` (engine/shapeheld) reads nflverse's weekly player stats: each player's
game after his third, his projection the mean of his games before it, the spread fitted on earlier seasons, the same
mean and spread in both shapes, scored at the three half-point lines around the projection. Run here on 2016 to 2026
the same day: tackles plus assists held in all ten judged seasons; receptions in nine of ten (2024 +3.0, interval
-0.2 to +6.2), so not by the bar written before the run; carries mixed; attempts and completions the normal's.
What is held:
  * the negative binomial's and the Poisson's tails are the counts' own (summed by hand);
  * the variance is fitted on earlier seasons only, and a count that is a negative binomial is found so held out,
    one that is far under-dispersed is not;
  * the read writes nothing and is its own command.

Run directly: `python3 tests/test_count_shapes_are_read_against_the_normal.py`
"""
from __future__ import annotations

import math
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import homecheck  # noqa: E402
from engine import shapeheld as SH  # noqa: E402


def test_the_count_tails_are_the_counts_own():
    mu, var = 4.0, 7.0
    r = mu * mu / (var - mu)
    p = r / (r + mu)
    pmf = [math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1)) * p ** r * (1 - p) ** k for k in range(60)]
    for line in (0.5, 2.5, 4.5, 7.5):
        want = sum(pmf[k] for k in range(int(line) + 1, 60))
        assert abs(SH.p_over_count(line, mu, var) - want) < 1e-9, line
    want = 1 - sum(math.exp(-3.0) * 3.0 ** k / math.factorial(k) for k in range(3))
    assert abs(SH.p_over_count(2.5, 3.0, 2.0) - want) < 1e-12, "a Poisson where the variance is not above the mean"
    assert abs(SH.p_over_normal(4.5, 4.5, 2.0) - 0.5) < 1e-12


def _season_csv(d, season, draw, n_players=900, weeks=17, seed=1):
    rnd = random.Random(seed + season)
    rows = ["player_id,season,week,season_type,receptions,carries,attempts,completions,def_tackles_solo,def_tackle_assists"]
    for i in range(n_players):
        rate = rnd.uniform(1.5, 3.0)
        for w in range(1, weeks + 1):
            x = draw(rnd, rate)
            rows.append(f"P{i},{season},{w},REG,{x},0,0,0,0,0")
        rows.append(f"P{i},{season},19,POST,99,0,0,0,0,0")     # a playoff game is never read
    (Path(d) / f"player_stats_{season}.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")


def _negbin(rnd, mu, k=12.0):
    lam = rnd.gammavariate(k, mu / k)                 # a gamma-Poisson mixture: variance mu + mu^2/k
    x, t = 0, rnd.expovariate(1.0)
    while t < lam:
        x += 1
        t += rnd.expovariate(1.0)
    return x


def test_an_overdispersed_count_is_found_held_out_and_a_tight_one_is_not():
    d = tempfile.mkdtemp()
    for s in (2021, 2022, 2023):
        _season_csv(d, s, _negbin)
    seasons = SH.load([d])
    assert sorted(seasons) == [2021, 2022, 2023] and all(r["week"] <= 18 for r in seasons[2022])
    js = SH.judge(seasons, "receptions")
    assert [j["season"] for j in js] == [2022, 2023], "the first season only fits"
    assert SH.verdict(js).startswith("holds"), js
    tight = tempfile.mkdtemp()
    for s in (2021, 2022, 2023):
        _season_csv(tight, s, lambda rnd, mu: max(0, round(rnd.gauss(mu * 3, 0.6))))
    assert not SH.verdict(SH.judge(SH.load([tight]), "receptions")).startswith("holds")


def test_its_own_command_and_read_only():
    assert "shapes" in homecheck.CHECKS and homecheck.CHECKS["shapes"][2] is False
    assert any("fewer than two seasons" in x for x in homecheck.shapes(where=tempfile.mkdtemp()))
    src = (ROOT / "engine" / "shapeheld.py").read_text(encoding="utf-8")
    for word in ("INSERT", "UPDATE ", "DELETE", "write_text", ".commit(", "open(\"w"):
        assert word not in src, word


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
            import traceback
            traceback.print_exc()
    print(f"\n{len(fns) - fails} tests passed." if not fails else f"\n{fails} of {len(fns)} failed.")
    sys.exit(1 if fails else 0)
