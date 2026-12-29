"""The lineup's note on a man who has missed games quotes his points under the league's own scoring.

A man the week's board does not carry, who missed his club's last game, counts at a measured share of his average
(engine/fantasyweek.ABSENT_SHARE), and his lineup row says so: "He missed his team's last game, so he counts at N
points". Until 2026-12-16 N was the week's `expected`, which is PPR, so a half-PPR league read 7.9 beside a row
scored 6.71, and a standard one 7.9 beside 5.53. The 2026-12-16 review of the desks found it. Now the row's own
number is quoted (web/js/app.js hands it to QBWeek.seat).
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import fantasy_lineup as FL                       # noqa: E402
from engine import fantasyweek as FW                          # noqa: E402


def _src(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def _row(scoring):
    """A receiver averaging 20 PPR points on 6 catches who missed his club's last game, in a lineup under
    ``scoring``."""
    means = {"Gone Receiver": {"position": "WR", "fp_ppr": 20.0, "receptions": 6.0, "_games": 9, "_missed": 1}}
    means = FW.with_week(means, {}, ["Gone Receiver"])
    L = FL.lineup([{"player": "Gone Receiver", "position": "WR"}], ["WR"], scoring, means)
    return L["starters"][0]


def _seat(week, points):
    harness = ("global.window = {}; global.escapeHtml = (x) => String(x == null ? '' : x);"
               "global.escapeAttr = global.escapeHtml;"
               f"eval(require('fs').readFileSync({json.dumps(os.path.join(ROOT, 'web', 'js', 'fantasyweek.js'))}, 'utf8'));"
               f"process.stdout.write(JSON.stringify(window.QBWeek.seat({json.dumps(week)}, {json.dumps(points)})));")
    out = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def test_the_note_quotes_the_row_s_own_points_in_every_league():
    for scoring, want in (({}, 7.9), ({"rec": 0.5}, 6.71), ({"rec": 0.0}, 5.53)):
        row = _row(scoring)
        assert row["points"] == want and row["week"]["expected"] == 7.9, (scoring, row["points"], row["week"])
        why = _seat(row["week"], row["points"])["why"]
        assert f"so he counts at {want} points" in why, (scoring, why)


def test_the_desk_hands_the_row_s_points_to_the_note():
    assert "W.seat(s.week, s.points)" in _src("web", "js", "fantasy.js")


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    if not shutil.which("node"):
        print("SKIP(node) the note rendered — `apt install -y nodejs`")
        fns = [f for f in fns if "every_league" not in f.__name__]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
