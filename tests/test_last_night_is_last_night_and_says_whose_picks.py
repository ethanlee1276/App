""""Last night" is last night, and the line says whose picks it counts (30 December 2026).

The morning alert, the nightly email, the phone widget and the sign-up page share one line (engine/digest.last_night).
At 06:33 UTC on 30 December the sign-up page said "Last night 11–13, −1.3u": that was the 28th's line, the 29th still
being graded, while the Record's own "Last night" was the 29th. And the line is the Edge picks' alone, 17 of the 189
picks and none of the 352 report bets graded for that day, under words that say the night's.

* the alert and the email name the night: "Last night’s" for yesterday, its own day ("Sunday’s") for an older one;
* they, the board's strip and the feed page say "Edge picks", and the line counts exactly the books the Record calls so;
* the widget and the sign-up page, which print "Last night", get the line only when it was last night.

CONTROL: on the code before it every test fails."""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import digest as D, gate, ledger as L, moments, pushalerts as PA, widgetfeed as WF     # noqa: E402

TODAY = dt.date(2026, 12, 30)


def _web(day):
    web = Path(tempfile.mkdtemp())
    (web / "data").mkdir()
    (web / "data" / "feed.json").write_text(json.dumps({"events": [
        {"kind": "settle_recap", "sport": "nba", "date": day, "w": 8, "l": 7, "p": 0, "net_u": -0.45}]}))
    (web / "data" / "record_head.json").write_text(json.dumps({"overall": {"settled": 3, "wins": 2, "losses": 1}}))
    return web


def _said(day):
    """(the alert's title, the email's subject, the widget's line) on the morning of 30 December."""
    web, real = _web(day), gate.board_source
    gate.board_source = lambda p: p
    try:
        (alert,) = [m for m in PA.due({}, web=web, today=TODAY) if m["kind"] == "settled"]
        return alert["title"], D.nightly(web=web, token="t", today=TODAY)["subject"], WF.build(web, today=TODAY)["last_night"]
    finally:
        gate.board_source = real
        shutil.rmtree(web, ignore_errors=True)


def test_yesterdays_line_is_last_nights():
    alert, mail, widget = _said("2026-12-29")
    assert alert == "Last night’s Edge picks: 8–7, −0.5u" and mail == "Last night’s Edge picks: 8-7, -0.45u", (alert, mail)
    assert widget and widget["date"] == "2026-12-29"


def test_an_older_line_says_its_own_day_and_never_last_night():
    alert, mail, widget = _said("2026-12-27")                 # a football Sunday, its last prop graded on the Tuesday
    assert alert == "Sunday’s Edge picks: 8–7, −0.5u" and mail == "Sunday’s Edge picks: 8-7, -0.45u", (alert, mail)
    assert widget is None, "the widget and the sign-up page print \"Last night\" over whatever they are handed"


def test_the_line_is_the_edge_picks_the_record_counts():
    conn = L.connect(":memory:")
    for i, cat in enumerate(("main", "paper", "likely", "likely_live", "gamereport", "longshot", "overunder")):
        conn.execute("INSERT INTO bets (ts,sport,date,player,market,side,line,odds,status,category,stake_units,pnl_units)"
                     " VALUES ('t','nba','2026-12-29',?,'pts','OVER',20.5,-110,'won',?,1,0.91)", (f"P{i}", cat))
    conn.commit()
    got = moments.last_graded_night(conn, TODAY.isoformat(), "nba")
    edge = [p for p in L.pnl_curve(conn, sport="nba", category=L.EDGE_BOOKS) if p["date"] == "2026-12-29"][0]
    assert (got["w"], got["l"]) == (edge["w"], edge["l"]) == (2, 0), (got, edge)


def test_the_pages_say_edge_picks_too():
    app = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    at = app.index("async function renderDayCard(")
    assert 'href="#record">Edge picks ${icon("check", 11)}</a>' in app[at:at + 4200], "the board's strip"
    more = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
    at = more.index('case "settle_recap": return {')
    row = more[at:more.index("};", at) + 1]
    assert "last night" not in re.sub(r"//.*", "", row), row
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return
    js = ("const lgCode = (s) => s.toUpperCase(), formatGameDate = () => 'Sun, Dec 27';\nconst f = (e) => { switch ('settle_recap') { "
          + row + "; } };\nconsole.log(JSON.stringify(f({sport: 'nfl', date: '2026-12-27', w: 40, l: 53, net_u: -3.61})));")
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    assert json.loads(out.stdout)["title"] == "NFL Edge picks, Sun, Dec 27: 40-53 · -3.61u", out.stdout


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
