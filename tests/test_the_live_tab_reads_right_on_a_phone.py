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
import json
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


def test_on_a_phone_the_standing_goes_under_the_bet():
    """29 December 2026: the bet had about 150 of 350 px on a 390 px phone and broke over four lines."""
    block = CSS[CSS.index("\n.lv-sub {"):]
    block = block[:block.index("\n}\n")]
    assert "@media (max-width: 560px)" in block and ".rec-row.line:has(> .lv-st) { flex-wrap: wrap; }" in block, block
    assert "flex: 1 0 100%" in block and "text-align: left" in block and ".lv-sub { display: inline;" in block, block


def test_a_bets_number_ticks_when_it_moves():
    """The count so far, its landing and its miss carry one key and the number, and an under's climb is bad news; every
    draw of the panel looks for what moved (visuals.js mountLiveTicks)."""
    i = APP.index("  const tick = (r) => ` data-tick=")
    fn = APP[i:APP.index("  /* The live win-probability chart on the bet's own row", i)]
    js = ("const escapeHtml=(s)=>String(s), escapeAttr=(s)=>String(s), icon=()=>'', plural=(n)=>n, whenLabel=()=>'';\nconst ml=()=>false;\n" + fn
          + "\nconst b={category:'report',player:'A',market:'rec',side:'OVER',line:3.5,phase:'live',game:{}};\nconst g=(x)=>{"
          "const h=statusBits({...b,...x}); return [(h.match(/data-tick=\"([^\"]*)\"/)||[])[1],(h.match(/data-tick-v=\"([^\"]*)\"/)||[])[1],"
          "h.includes('invert'),h.replace(/<[^>]+>/g,' ').replace(/\\s+/g,' ').trim()]};\n"
          "console.log(JSON.stringify([g({status:'tracking',current:3}),g({status:'cleared',current:4}),"
          "g({status:'busted',current:4,side:'UNDER'}),g({status:'upcoming'})]));")
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr[-600:]
    on, won, lost, soon = json.loads(out.stdout)
    assert on[:3] == ["report,A,rec,OVER,3.5", "3", False] and on[3].startswith("3 so far"), on
    assert won[:2] == [on[0], "4"] and "CLEARED 4 so far" in won[3], ("one key across the landing", won)
    assert lost[1:3] == ["4", True] and lost[3].startswith("BUSTED 4 already"), lost
    assert soon[0] is None, soon
    assert '\n  if (typeof mountLiveTicks === "function") mountLiveTicks(host);' in _fn("renderLivePicks"), "every panel's rows, not a report's alone"


def test_the_bets_bar_has_its_track_in_both_looks():
    bar = APP[APP.index("  const progressBar = (r) => {"):]
    bar = bar[:bar.index("\n  };")]
    assert "background:var(--fill-hover)" in bar and "rgba(255,255,255" not in bar, "white on white in the light look"


def test_the_bets_wait_for_the_scoreboard_above_them():
    assert ("if (!host.firstElementChild && (renderLivePicks.hold || (above && !above.firstElementChild))) return;"
            in _fn("renderLivePicks")), "nor are they drawn first when the tab is opened from another page"
    board = _fn("renderLiveBoard")
    assert "renderLivePicks.hold = true; setTimeout(bets, 2500);" in board, "they never wait on it for good"
    # The wait is drawn first (the page's name and a card that says so), then the scoreboard in one of its three shapes (the
    # scores did not load, nobody is playing, the games), and the bets with each of those.
    drawn = [m.end() for m in re.finditer(r"host\.innerHTML = `\s*<div class=\"section-title\">Live now", board)]
    bets = [m.start() for m in re.finditer(r"bets\(\);", board)]
    assert len(drawn) == 4 and len(bets) == 3, (drawn, bets)
    assert drawn[0] < board.index("await fetchAllLive()") < drawn[1], "the wait has its words before the feeds are asked"
    assert drawn[1] < bets[0] < drawn[2] < bets[1] < drawn[3] < bets[2]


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
