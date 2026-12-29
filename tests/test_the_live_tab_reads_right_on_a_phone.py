"""The Live tab on a phone: every bet has room for its words, nothing jumps, no score before the start.

28 December 2026, measured on saved boards of a Sunday with 36 bets riding:
- a bet's standing ("4 so far, over 3.5 is locked") was kept on one line, and the bet beside it was left a column 19 px
  wide at 390 px and none at 360: one letter to a line. It is 130 and 112 px now;
- the bets were drawn before the games above them had landed, then pushed down a screen (layout shift 0.618 on a
  phone's connection, 0.176 on a desk). They are drawn together now: 0 and 0.002;
- a game that had not started read "0–0 · Scheduled";
- on a parlay's leg, the game's name dropped to the far left, under the face (the owner's picture). It lines up under
  the player's name.
CONTROL: every test here fails on the code before it."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
REPORT = (ROOT / "web" / "css" / "report.css").read_text(encoding="utf-8")


def _fn(name):
    i = APP.index(f"function {name}(")
    return APP[i:APP.index("\n}\n", i)]


def test_a_bets_standing_wraps_before_the_bet_does():
    assert '<span class="lv-st">${statusBits(r)}</span>' in APP
    rule = re.search(r"\n\.lv-st \{([^}]*)\}", CSS).group(1)
    assert "max-width: 40%" in rule and "nowrap" not in rule, rule


def test_the_bets_wait_for_the_scoreboard_above_them():
    assert ("if (!host.firstElementChild && (renderLivePicks.hold || (above && !above.firstElementChild))) return;"
            in _fn("renderLivePicks")), "nor are they drawn first when the tab is opened from another page"
    board = _fn("renderLiveBoard")
    assert "renderLivePicks.hold = true; setTimeout(bets, 2500);" in board, "they never wait on it for good"
    # The wait is drawn first (the page's name and a card that says so), then the scoreboard in one of its two shapes, and
    # the bets with either of those.
    drawn = [m.end() for m in re.finditer(r"host\.innerHTML = `\s*<div class=\"section-title\">Live now", board)]
    assert len(drawn) == 3 and board.count("bets();") == 2, (drawn, board.count("bets();"))
    assert drawn[0] < board.index("await fetchAllLive()") < drawn[1], "the wait has its words before the feeds are asked"
    assert drawn[1] < board.index("bets();") < drawn[2] < board.rindex("bets();")


def test_no_score_before_the_start():
    i = APP.index("  const gameLine = (g) => {")
    fn = APP[i:APP.index("\n  };\n", i) + 5]
    js = ("const escapeHtml=(s)=>String(s), teamName=(t)=>t;\n" + fn + "\n"
          "const g=(state,h,a,period)=>gameLine({home:'NYJ',away:'NE',state,home_score:h,away_score:a,period});\n"
          "console.log(JSON.stringify([g('scheduled',0,0,'Scheduled'),g('live',7,3,'Q2'),g('final',20,17,'Final'),g('live',0,0,'Q1')]));")
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=20)
    assert out.stdout.strip() == '["NE @ NYJ","NE 3–7 NYJ · Q2","NE 17–20 NYJ · Final","NE 0–0 NYJ · Q1"]', out.stdout + out.stderr


def test_a_legs_game_lines_up_under_the_name():
    head = re.search(r"\n\.grl-leg-h \{([^}]*)\}", REPORT).group(1)
    who = re.search(r"\n\.grl-leg-h > \.gr-parlay-who \{([^}]*)\}", REPORT).group(1)
    row = re.search(r"\n\.grl-leg-m \{([^}]*)\}", REPORT).group(1)
    assert "padding-left: 30px" in head and "margin-left: -30px" in who and "0 0 30px" in row, (head, who, row)


if __name__ == "__main__":
    ran = fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            ran += 1
            try:
                fn()
            except (AssertionError, ValueError, AttributeError) as e:
                fails += 1
                print("FAIL", name, str(e)[:160])
    print(f"{ran} tests, {fails} failed" if fails else f"{ran} tests passed.")
    raise SystemExit(1 if fails else 0)
