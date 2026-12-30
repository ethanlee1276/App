"""The win chance is never 100% while the game is on, and after the end the card says who won.

Seen on 29 December 2026 on Bethune-Cookman at Cincinnati: with 41 seconds to play the game page's card said "CIN 100%
now" (the feed had 99.9), and it went on saying "now" after the final. A bet's own row on the Live tab already says
">99%" and "<1%" (app.js winProb); the game page's win chance, its bars, the card for a reader who comes back and the
second screen say it the same way now, and a finished game's card says who won.

    python3 tests/test_the_win_chance_is_never_a_hundred_while_it_is_played.py
"""
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DETAIL = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")
#: The last plays of that game as recorded: the home side's chance after each, and when it was.
PLAYS = [{"event": "Jump Shot", "wp": w, "wpa": 0, "rating": 0.1, "at": f"2026-12-30T00:0{i}:10Z"}
         for i, w in enumerate((99.7, 99.8, 99.9, 99.9, 99.9))]
LIVE = {"home": "CIN", "away": "BCU", "home_abbr": "CIN", "away_abbr": "BCU", "event_id": "401921752", "plays": PLAYS,
        "live": {"state": "live", "home_score": 92, "away_score": 59, "period": "H2", "clock": "0:41"}}
FINAL = dict(LIVE, live={"state": "final", "home_score": 94, "away_score": 59})


def _fn(name):
    i = DETAIL.index(f"function {name}(")
    return DETAIL[i:DETAIL.index("\n}\n", i) + 3]


def _drawn(js):
    node = shutil.which("node")
    if not node:
        return None
    names = ("pbpWinRows", "pbpWinIsOurs", "pbpWinChartHTML", "pbpModelWinProbHTML", "awayRows", "awayWp", "awayWords", "awayCardHTML")
    prog = """const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
      const escapeAttr = escapeHtml, WP_W = 320, WP_H = 110, icon = () => "";\n""" + "".join(_fn(n) for n in names) + f"""
      const LIVE = {json.dumps(LIVE)}, FINAL = {json.dumps(FINAL)};
      console.log(JSON.stringify((() => {{ {js} }})()));"""
    out = subprocess.run([node, "-"], input=prog, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip())


def test_while_it_is_played_the_card_stops_at_over_99():
    got = _drawn("""return [pbpWinChartHTML(LIVE, "cbb"), pbpWinChartHTML({ ...LIVE, plays: LIVE.plays.map((p) => ({ ...p, wp: 71.2 })) }, "cbb")];""")
    if got is None:
        print("      (skipped: no node)")
        return
    assert "CIN &gt;99% now" in got[0] and "100%" not in got[0], got[0][:400]
    assert "CIN 71% now" in got[1], got[1][:300]


def test_after_the_end_it_says_who_won():
    got = _drawn("""return [pbpWinChartHTML(FINAL, "cbb"),
      pbpWinChartHTML({ ...FINAL, live: { state: "final", home_score: 20, away_score: 24 } }, "nfl"),
      pbpWinChartHTML({ ...FINAL, live: { state: "final", home_score: 20, away_score: 20 } }, "nfl"),
      pbpWinChartHTML({ ...FINAL, live: { state: "final" } }, "nfl")];""")
    if got is None:
        return
    assert ">CIN won</span>" in got[0] and ">BCU won</span>" in got[1], [g[:200] for g in got[:2]]
    assert not any("now" in g or " won" in g.replace("CIN won", "").replace("BCU won", "") for g in got), got
    assert 'class="mini"></span>' in got[2] and 'class="mini"></span>' in got[3], "a tie, or no score, names nobody"


def test_the_bars_and_the_card_for_a_reader_who_comes_back_say_it_the_same_way():
    got = _drawn("""return [pbpModelWinProbHTML({ live: { win_prob: { home: "CIN", away: "BCU", home_win_prob: 0.9991, away_win_prob: 0.0009, basis: "" } } }),
      awayCardHTML(LIVE, "cbb", { t: Date.parse("2026-12-30T00:01:00Z"), wp: 88, a: 50, h: 60 }),
      awayCardHTML(FINAL, "cbb", { t: Date.parse("2026-12-30T00:01:00Z"), wp: 88, a: 50, h: 60 })];""")
    if got is None:
        return
    assert "<b>&gt;99%</b>" in got[0] and "<b>&lt;1%</b>" in got[0] and "100%" not in got[0], got[0]
    assert "CIN 88% → CIN &gt;99%" in got[1], got[1][:500]
    assert "Win chance" not in got[2] and "<b>59–94</b>" in got[2], "after the end the score says it"
    big = DETAIL[DETAIL.index('class="pbp-big-wp"'):][:220]
    assert 'Math.abs(wp - 50) >= 49.5 ? "&gt;99"' in big and '${wp != null && lv.state !== "final" ? `<p class="pbp-big-wp">' in DETAIL, big


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print(f"  ok  {name}")
    print(f"{n} tests passed.")
