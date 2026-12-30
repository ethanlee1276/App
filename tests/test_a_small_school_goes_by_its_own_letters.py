"""A school ESPN gives no code of its own is never called by ESPN's number.

Seen on 29 December 2026 on SUNY ESF at Le Moyne, one of 22 such games among the 77 on college basketball's board: the
school is keyed "espn:131649", so its tile on every page read "esp", and the second screen and the game chat printed
"espn:131649" over its score. The live file carries its letters (`away_abbr`, "ESF") and the board's table its entry
(`abbr`, `nick`, `id`).

    python3 tests/test_a_small_school_goes_by_its_own_letters.py
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "web" / "js"
VISUALS, DETAIL, CHAT = ((JS / f).read_text(encoding="utf-8") for f in ("visuals.js", "detail.js", "chat.js"))
#: The board's entry for each, as recorded (cbb.json `teams`), a college football one with no `abbr`, and an NBA club.
TABLE = {"espn:131649": {"name": "SUNY ESF Mighty Oaks", "nick": "SUNY ESF", "abbr": "ESF", "primary": "", "id": "131649"},
         "LEM": {"name": "Le Moyne Dolphins", "nick": "Le Moyne", "abbr": "LEM", "primary": "", "id": "2330"},
         "espn:127991": {"name": "Roosevelt Lakers", "nick": "Roosevelt", "primary": "#000000", "id": "127991"},
         "CHI": {"name": "Chicago Bulls", "nick": "Bulls", "primary": "#ce1141", "secondary": "#000000"}}
DOC = {"home": "LEM", "away": "espn:131649", "away_abbr": "ESF", "home_name": "Le Moyne Dolphins", "event_id": "401919792",
       "live": {"state": "live", "home_score": 33, "away_score": 14, "period": "H1", "clock": "10:43"},
       "plays": [{"event": "Layup", "wp": 20.0, "wpa": 0, "at": f"2026-12-30T00:0{i}:00Z"} for i in range(5)]}


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 3]


def _node(js):
    node = shutil.which("node")
    if not node:
        return None
    prog = """const escapeHtml = (s) => String(s), escapeAttr = escapeHtml, icon = () => "", tvDelay = () => 0;
      const WP_W = 320, WP_H = 110, PBP_ACT = { list: [] }; const storeArt = () => false;
      const scoreShown = () => true, state = {}, PBP_FOOTBALL = new Set(), liveWords = (sport, g) => ({ plays: g.plays, say: null });\n""" + js
    out = subprocess.run([node, "-"], input=prog, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout.strip())


def test_its_tile_wears_its_own_letters():
    fns = "".join(_fn(VISUALS, n) for n in ("team", "shade", "idealText", "logoUrl", "teamMark"))
    top = VISUALS[VISUALS.index("const DEFAULT_TEAM"):]
    top = top[:top.index("\n")] + "\n" + VISUALS[VISUALS.index("const ESPN_LEAGUE"):VISUALS.index("function logoUrl(")]
    got = _node(top + fns + f"""
      const T = {json.dumps(TABLE)};
      console.log(JSON.stringify(["espn:131649", "LEM", "espn:127991", "CHI", "espn:9"].map((k) => teamMark(k, 20, T, k === "CHI" ? "nba" : "cbb"))));""")
    if got is None:
        print("      (skipped: no node)")
        return
    letters = [re.search(r">([^<]*)</text>", g)[1] for g in got]
    assert letters == ["ESF", "LEM", "Roo", "CHI", ""], letters
    assert 'aria-label="ESF"' in got[0] and 'aria-label="CHI"' in got[3]
    assert "/ncaa/500/131649.png" in got[0], "its logo is asked for by its number, where ESPN has one"
    assert not any("esp" in x for x in letters)


def test_the_second_screen_the_chance_and_the_card_for_a_reader_who_comes_back_say_its_letters():
    names = ("pbpBigHTML", "pbpBigSaid", "pbpWinRows", "pbpWinIsOurs", "pbpWinChartHTML", "awayRows", "awayWp", "awayWords", "awayCardHTML")
    got = _node(f"const PBP_BIG = {{ d: {json.dumps(DOC)} }};\n" + "".join(_fn(DETAIL, n) for n in names) + """
      console.log(JSON.stringify([pbpBigHTML(), pbpWinChartHTML(PBP_BIG.d, "cbb"),
        awayCardHTML(PBP_BIG.d, "cbb", { t: Date.parse("2026-12-30T00:01:30Z"), wp: 60, a: 3, h: 9 })]));""")
    if got is None:
        return
    assert "<span>ESF</span>" in got[0] and "ESF 80% to win" in got[0], got[0]
    assert "ESF 80% now" in got[1] and 'data-away="ESF"' in got[1], got[1][:500]
    assert "LEM 60% → ESF 80%" in got[2], got[2][:500]
    assert "espn:" not in "".join(got)


def test_the_chat_says_its_letters_too():
    code = re.sub(r"/\*[\s\S]*?\*/", "", CHAT)
    for old in ("chEsc(d.away)", "chEsc(d.home)", 'btn("away", d.away)', "${CH.d.away} at", "`${CH.d.away} ${sa}"):
        assert old not in code, old
    assert "${side(d.away, d.away_abbr, false)}" in code and "chEsc(says || abbr || \"\")" in code


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print(f"  ok  {name}")
    print(f"{n} tests passed.")
