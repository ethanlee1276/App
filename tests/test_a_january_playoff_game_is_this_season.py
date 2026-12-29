"""The college playoff's last rounds are played in January: the build reads the season that began in August.

The build asked every read for the calendar year. On 1 January that is a season with no games in it, so every touchdown
scorer read as a man on last season's role, and the talent and transfer layers were next year's. This runs the real
main() on a quarter-final's date with the network stubbed and writes down which season each read was asked for.

Run directly: ``python3 tests/test_a_january_playoff_game_is_this_season.py``
"""
import json
import os
import sys
import tempfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

import cfb_build                                           # noqa: E402
from engine import teamrates                               # noqa: E402
from engine.cfb import qbchange, tds                       # noqa: E402
from engine.sources import cfbdata                         # noqa: E402
from engine.sources.fetch import DataUnavailable           # noqa: E402

GAME = {"competitions": [{"competitors": [
    {"homeAway": "home", "team": {"abbreviation": "BAMA", "displayName": "Alabama", "id": "333"}},
    {"homeAway": "away", "team": {"abbreviation": "UGA", "displayName": "Georgia", "id": "61"}}]}]}


def _asked(date: str) -> dict:
    """{read: the season it was asked for} on one build of ``date``."""
    asked = {}

    def spy(module, name, at):
        real = getattr(module, name)

        def run(*a, **k):
            asked[name] = k.get("season", a[at] if len(a) > at else None)
            return real(*a, **k)
        return module, name, run

    def dark(*_a, **_k):
        raise DataUnavailable("stubbed off")

    def write(out, path):
        with open(path, "w") as f:
            json.dump(out, f)

    db = __import__("engine.db", fromlist=["db"])
    patches = [
        (urllib.request, "urlopen", dark),
        (cfbdata, "fetch_scoreboard", lambda d, ttl=None: {"events": [GAME] if str(d)[:10] == date else []}),
        (cfbdata, "fetch_teams", dark), (cfbdata, "fetch_conferences", lambda *a, **k: {}),
        (cfb_build, "connect", lambda: db.connect(":memory:")), (cfb_build, "_write", write),
        spy(teamrates, "ratings_for_season", 2), spy(teamrates, "adjusted_ratings_for_season", 2),
        spy(cfb_build, "attach_talent", 2), spy(qbchange, "passers", 1), spy(tds, "build_cfb_td_longshots", 3)]
    saved = [(m, n, getattr(m, n)) for m, n, _ in patches]
    argv = sys.argv
    sys.argv = ["cfb_build.py", date, "--cached-odds", "--out", os.path.join(tempfile.mkdtemp(), "cfb.json")]
    try:
        for m, n, v in patches:
            setattr(m, n, v)
        cfb_build.main()
    finally:
        sys.argv = argv
        for m, n, v in saved:
            setattr(m, n, v)
    return asked


def test_a_quarter_final_on_new_years_day_reads_the_season_it_ends():
    asked = _asked("2027-01-01")
    assert len(asked) == 5, asked
    assert set(asked.values()) == {2026}, asked


def test_a_saturday_in_october_reads_the_same_year_as_before():
    assert set(_asked("2026-10-10").values()) == {2026}


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
