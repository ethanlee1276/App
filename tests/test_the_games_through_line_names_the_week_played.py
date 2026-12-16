"""The free panels' "Games through Week N" names the week the clubs have played, not Thursday's.

The usage, waivers and streamer panels say which week of games they read. Until 2026-12-16 that was the latest week
of any row on the board, and NFL stats are pulled nightly and on game days, so from Thursday night to Sunday
afternoon the line named a week only Thursday's two clubs had played. The 2026-12-16 review rebuilt Friday of Week
14 on 2026's logs: "Games through Week 14" over 52 rows from Week 13, 5 from Week 12 and 3 from the Thursday game.
Now the week is the latest one at least half the clubs have played, and the next week's games already in are
counted: on the same logs, "Games through Week 13, and one Week 14 game".
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import fantasy as F                               # noqa: E402

CLUBS = ["KC", "BUF", "PHI", "DET", "BAL", "SF", "LAR", "GB", "HOU", "PIT", "MIN", "TB", "WAS", "DEN", "LAC", "SEA",
         "CIN", "MIA", "DAL", "ATL", "NO", "IND", "JAX", "ARI", "CHI", "NYJ", "NYG", "LV", "NE", "CLE", "TEN", "CAR"]


def _data(last):
    """`_weekly`'s club totals for clubs whose latest game is the week given."""
    return {"players": {}, "teams": {(c, f"{w:03d}"): {"targets": 30.0} for c, w in last.items()}}


def test_thursday_s_game_does_not_name_the_week():
    friday = {c: 13 for c in CLUBS}
    friday.update({"MIN": 14, "NE": 14, "ARI": 12, "DAL": 12})
    assert F.games_through(_data(friday)) == {"week": 13, "ahead": 1}
    saturday = dict(friday, **{"KC": 14, "LV": 14, "PHI": 14, "WAS": 14})
    assert F.games_through(_data(saturday)) == {"week": 13, "ahead": 3}


def test_once_the_week_is_played_it_is_the_week():
    sunday = {c: 14 for c in CLUBS}
    sunday.update({"ARI": 13, "DAL": 13, "CHI": 13, "GB": 13})       # four clubs on a bye
    assert F.games_through(_data(sunday)) == {"week": 14, "ahead": 0}
    assert F.games_through(_data({})) == {"week": None, "ahead": 0}


def test_the_build_writes_it_and_the_page_says_it():
    with open(os.path.join(ROOT, "fantasy_build.py"), encoding="utf-8") as fh:
        build = fh.read()
    assert '"usage_through_week": through["week"],' in build and '"usage_games_ahead": through["ahead"],' in build
    if not shutil.which("node"):
        return
    with open(os.path.join(ROOT, "web", "js", "fantasy.js"), encoding="utf-8") as fh:
        page = fh.read()
    fn = page[page.index("function ffThroughHTML(d) {"):]
    fn = fn[:fn.index("\n}\n") + 2]
    harness = ("const escapeHtml = (x) => String(x == null ? '' : x);\n" + fn
               + "\nprocess.stdout.write(JSON.stringify([ffThroughHTML({usage_through_week: 13, usage_games_ahead: 1}),"
                 " ffThroughHTML({usage_through_week: 13, usage_games_ahead: 3}),"
                 " ffThroughHTML({usage_through_week: 14, usage_games_ahead: 0})]));")
    out = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    one, three, none = [" ".join(x.split()) for x in json.loads(out.stdout)]
    assert "Games through Week 13, and one Week 14 game." in one, one
    assert "Games through Week 13, and 3 Week 14 games." in three, three
    assert "Games through Week 14. A player" in none, none


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
