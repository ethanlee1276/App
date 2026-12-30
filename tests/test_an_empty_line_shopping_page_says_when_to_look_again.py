"""An empty Line Shopping page says when the books are read next (web/js/more.js scanNext; 30 December 2026).

It said nothing was out of line and left the reader to guess when to come back. The hours it names are the ones each
league's prices are bought at on a day it plays, Eastern, printed in the reader's own zone; football is bought the day
before too. What these hold: the page's hours and leagues are the odds plan's own (engine/oddsbudget); a read still to come
before the night's last start is named; after the last one nothing is promised; and a league with no game today is told the
day its next games are.

CONTROL: the page before fails each test here; so do the hours of another league, a read after the last start, a game that
has started taken for the next one, and a day that turns at midnight."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import oddsbudget as OB, slateday  # noqa: E402

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
MORE = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
LEAGUES = ["nfl", "cfb", "nba", "cbb", "nhl", "mlb", "wnba"]


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 3]


def _line(src, start):
    i = src.index(start)
    return src[i:src.index(";\n", i) + 2]


def _node(js):
    out = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True, text=True, timeout=60,
                         env={"TZ": "America/New_York", "PATH": __import__("os").environ.get("PATH", "")})
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def said(cases):
    """[(sport, now, [starts])] -> the sentence each one adds."""
    parts = "\n".join([_fn(APP, "gameStartMs"), _fn(APP, "zonedInstant"), _fn(APP, "etToday"), _fn(APP, "formatGameDate"),
                       _line(APP, "const LEAGUE_LABEL = {"), _line(APP, "const lgCode = "), _line(MORE, "const SCAN_HOURS = {"),
                       _line(MORE, "const SCAN_HOURS_ELSE = "), _line(MORE, "const SCAN_DAY_BEFORE = "), _fn(MORE, "scanNext")])
    return _node(parts + """
const tzTime = (t) => new Date(t).toLocaleTimeString("en-US", { timeZone: "America/New_York", hour: "numeric", minute: "2-digit" });
const cases = """ + json.dumps(cases) + """;
console.log(JSON.stringify(cases.map(([s, now, starts]) =>
  scanNext({ games: starts.map((k) => ({ kickoff: k })) }, s, Date.parse(now)).replace(/\\s+/g, " ").trim())));""")


def test_the_hours_are_the_odds_plans_own():
    got = _node("\n".join(_line(MORE, x) for x in ("const SCAN_HOURS = {", "const SCAN_HOURS_ELSE = ", "const SCAN_DAY_BEFORE = "))
                + f"console.log(JSON.stringify([{json.dumps(LEAGUES)}.map((s) => SCAN_HOURS[s] || SCAN_HOURS_ELSE), SCAN_DAY_BEFORE]));")
    assert got[0] == [list(OB.SPORT_TOUCHPOINTS.get(s, OB.TOUCHPOINTS)) for s in LEAGUES], got[0]
    assert sorted(got[1]) == sorted(OB.DAY_BEFORE_LEAGUES), got[1]
    assert slateday.ROLL_HOUR == 5 and "t - 5 * 3600e3" in _fn(MORE, "scanNext"), "a game day turns when the engine's does"
    assert OB.TOUCHPOINT_TZ == "America/New_York"


def test_the_next_read_is_named_while_there_is_one_before_the_last_start():
    night = ["2026-12-30T23:00:00Z", "2026-12-31T00:30:00Z", "2026-12-31T03:00:00Z"]          # 6:00, 7:30 and 10:00 PM Eastern
    got = said([["nba", "2026-12-30T15:10:00Z", night],                                       # 10:10 AM
                ["nba", "2026-12-30T17:20:00Z", night],                                       # 12:20 PM: noon has gone, 3 PM is not its hour
                ["mlb", "2026-12-30T17:20:00Z", night],                                       # ... and is baseball's
                ["nba", "2026-12-30T23:40:00Z", night],                                       # 6:40 PM: the last read has gone
                ["nhl", "2026-12-30T21:00:00Z", ["2026-12-30T22:00:00Z"]],                    # 4 PM, one game at 5: 6 PM is after it
                ["cbb", "2026-12-31T05:20:00Z", ["2026-12-31T05:00:00Z", "2026-12-31T06:00:00Z"]]])    # 12:20 AM, still that night
    assert got == ["We read the books again around 12:00 PM.", "We read the books again around 6:00 PM.",
                   "We read the books again around 3:00 PM.", "", "", ""], got


def test_a_day_off_is_told_when_the_next_games_are():
    got = said([["nba", "2026-12-31T20:00:00Z", ["2027-01-02T00:30:00Z", "2027-01-03T00:00:00Z"]],
                ["nfl", "2026-12-29T20:00:00Z", ["2027-01-01T01:15:00Z"]],
                ["nhl", "2026-12-30T03:30:00Z", ["2026-12-30T00:00:00Z", "2026-12-31T00:00:00Z"]],       # tonight's has started
                ["nfl", "2026-12-29T20:00:00Z", []]])
    assert got == ["The next NBA games are Fri, Jan 1. Their prices come in from around 7:00 AM that day.",
                   "The next NFL games are Thu, Dec 31. Their prices come in from the day before.",
                   "The next NHL games are Wed, Dec 30. Their prices come in from around 7:00 AM that day.", ""], got


def test_the_empty_page_says_it_and_a_page_with_rows_does_not():
    body = _fn(MORE, "renderScanner")
    quiet = body[body.index('<div class="hd-quiet lv-quiet">'):body.index('${boardEmptyDoors("scanner")}')]
    assert re.search(r"and they last minutes\.\$\{scanNext\(d, state\.sport, Date\.now\(\)\)\}</div>$", quiet.strip()), quiet[-200:]
    assert body.count("scanNext(") == 1


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            f()
            n += 1
            print("ok  ", k)
    print(f"{n} tests passed.")
