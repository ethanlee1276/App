"""An NFL playoff week is called by its round, never "Week 19" (30 December 2026).

The NFL's picks and tickets are filed by week, and the playoffs are weeks 19 to 22 there. The game log, the carry chart
and the schedule already said "Wild Card"; a graded parlay's row, a pick with no game day, the owner's social cards ("NFL,
Pick of the Day, Week 22" on Super Bowl Sunday), the role chart and the "our data isn't all in yet" line did not. The site
opened after last season's playoffs, so nobody had seen it.

Run directly: `python3 tests/test_a_playoff_week_goes_by_its_round.py`.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "web" / "js"
APP, REC, OWNER, ROLE = ((JS / f).read_text(encoding="utf-8") for f in ("app.js", "record.js", "owner.js", "chart-role.js"))
ROUNDS = ["Wild Card round", "Divisional round", "Conference championship", "Super Bowl"]


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 3]


def _line(src, start):
    return next(x for x in src.splitlines() if x.strip().startswith(start))


def _node(body):
    if not shutil.which("node"):
        return None
    path = os.path.join(tempfile.mkdtemp(), "w.js")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(body)
    out = subprocess.run(["node", path], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout.strip())


def test_a_ticket_a_pick_and_the_owners_card_name_the_round():
    got = _node("const formatGameDate = () => '';\n" + _line(APP, "const nflWeek = ") + "\n" + _fn(REC, "gpDay") + _fn(REC, "recDay")
                + _fn(OWNER, "skDay") + """
      const wks = ["2026-W01", "2026-W18", "2026-W19", "2026-W20", "2026-W21", "2026-W22"];
      console.log(JSON.stringify({ gp: wks.map(gpDay), rec: wks.map(recDay), card: wks.map((w) => skDay(w)) }));""")
    if got is None:
        return
    assert got["gp"] == got["card"] == ["Week 1", "Week 18"] + ROUNDS, got
    assert got["rec"] == ["NFL week 1", "NFL week 18"] + [f"NFL {r}" for r in ROUNDS], got["rec"]


def test_the_late_data_line_names_the_round():
    got = _node("const escapeHtml = String, icon = () => '', formatGameDate = String, DATA_TABLE_WORDS = {};\n"
                + _line(APP, "const nflWeek = ") + "\n" + _fn(APP, "dataBehindHTML") + """
      const say = (played, has) => dataBehindHTML({ played, tables: { "player stats": has }, behind: ["player stats"] })
        .replace(/<[^>]+>/g, "").replace(/\\s+/g, " ").trim();
      console.log(JSON.stringify([say(18, 17), say(19, 18), say(20, 19), say(22, 21)]));""")
    if got is None:
        return
    assert got[0].startswith("Week 18 is played,") and "player stats through week 17." in got[0] and "without week 18 in" in got[0], got[0]
    assert got[1].startswith("The Wild Card round is played,") and "through week 18." in got[1], got[1]
    assert "through the Wild Card round." in got[2] and "without the Divisional round in" in got[2], got[2]
    assert got[3].startswith("The Super Bowl is played,") and not re.search(r"[Ww]eek (19|2\d)", " ".join(got)), got


def test_the_role_chart_tags_a_playoff_game():
    got = _node(_line(ROLE, "const weekTag = ") + "\nconsole.log(JSON.stringify([1, 18, 19, 20, 21, 22].map(weekTag)));")
    assert got in (None, ["W1", "W18", "WC", "DIV", "CONF", "SB"]), got
    assert ROLE.count('d.sport === "nfl" && g.week ? weekTag(g.week)') == 2, "the heading and the axis"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
