"""The stale-calibration warning names the markets, and the store says which.

21 December 2026. The live check warned that college basketball's calibration
was refitted on 18 December while the oldest of its five markets was still the
fit of 29 November — and left it there. Which of the five it was decides where
to look, and the heartbeat already carried the fact that settles it: `cbb_count`
refits four of them (ast, fg3m, pts, pra) and `count_cbb.store.off_curve` was
empty, so every market a per-market refit touches was current and the stale one
was the fifth, which no per-market refit touches at all.

So `deepfit.temperature_ages` carries `by_market` — each market's own fit day,
an unstamped one as None — and the warning names the markets sitting on the
oldest day. A store without `by_market` reads as it did before.

Run directly: `python3 tests/test_the_live_check_names_the_stale_market.py`
"""
import datetime as dt
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import deepfit as DF                      # noqa: E402
from engine import livecheck as LC                    # noqa: E402

OK = []


def check(name, cond):
    assert cond, name
    OK.append(name)


def _cal(entries) -> str:
    """A calibration store on disk, as calibrate.py writes it."""
    d = Path(tempfile.mkdtemp()) / "cal.json"
    d.write_text(json.dumps(entries), encoding="utf-8")
    return str(d)


if __name__ == "__main__":                        # pragma: no cover
    # 1-4: the store's own per-market days.
    ages = DF.temperature_ages(_cal({
        "cbb:ast": {"fitted_at": "2026-12-18T04:00:00", "basis": "history"},
        "cbb:fg3m": {"fitted_at": "2026-12-15T04:00:00", "basis": "history"},
        "cbb:pts": {"fitted_at": "2026-12-18T04:00:00", "basis": "history"},
        "cbb:pra": {"fitted_at": "2026-12-15T04:00:00", "basis": "history"},
        "cbb:reb": {"fitted_at": "2026-11-29T04:00:00", "basis": "history"},
    }))
    check("every market is counted", ages["cbb"]["markets"] == 5)
    check("the oldest day is the fifth market's", ages["cbb"]["oldest"] == "2026-11-29")
    check("and by_market names each one's day",
          ages["cbb"]["by_market"] == {"ast": "2026-12-18", "fg3m": "2026-12-15", "pra": "2026-12-15",
                                       "pts": "2026-12-18", "reb": "2026-11-29"})
    check("a market the store never stamped is carried as None",
          DF.temperature_ages(_cal({"cbb:reb": {"basis": "history"}}))["cbb"]["by_market"] == {"reb": None})


    def _warning(temps):
        """The live check's weekly problems for a heartbeat carrying these ages."""
        hb = {"weekly": {"deepfit": {"running": False, "ended": "2026-12-19T01:00:00",
                                     "temperatures": temps}}}
        now = dt.datetime(2026, 12, 21, 12, 0).timestamp()
        said = LC._weekly(hb, now, {"season": ("cbb",), "expect": ""})
        return [p for p in said if "oldest of its" in p["what"]]


    TEMPS = {"cbb": {"markets": 5, "newest": "2026-12-18", "oldest": "2026-11-29", "undated": 0,
                     "by_market": {"ast": "2026-12-18", "fg3m": "2026-12-15", "pra": "2026-12-15",
                                   "pts": "2026-12-18", "reb": "2026-11-29"}}}

    # 5-7: the warning names the market on the oldest day, and only that one.
    got = _warning(TEMPS)
    check("the stale league is still warned about", len(got) == 1)
    check("and the warning names the market", "(reb)" in got[0]["what"])
    check("and names no market that is current",
          not any(f"{m}" in got[0]["what"].split("(")[-1] for m in ("ast", "fg3m", "pts", "pra")))

    # 8: two markets on the same old day are both named, in order.
    two = dict(TEMPS["cbb"], by_market=dict(TEMPS["cbb"]["by_market"], fg3m="2026-11-29"))
    check("two markets on that day are both named", "(fg3m, reb)" in _warning({"cbb": two})[0]["what"])

    # 9: a store from before the field still warns, without names.
    old = {k: v for k, v in TEMPS["cbb"].items() if k != "by_market"}
    said = _warning({"cbb": old})
    check("a store without by_market reads as it did before",
          len(said) == 1 and "(" not in said[0]["what"].split("days old")[1][:3])

    # 10: a league whose markets are all current is not warned about at all.
    fresh = {"cbb": {"markets": 2, "newest": "2026-12-20", "oldest": "2026-12-19", "undated": 0,
                     "by_market": {"ast": "2026-12-20", "reb": "2026-12-19"}}}
    check("a current league is not warned about", _warning(fresh) == [])

    print(f"{len(OK)} tests passed.")
