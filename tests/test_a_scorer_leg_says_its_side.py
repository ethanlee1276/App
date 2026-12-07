"""A scorer leg says its side and its line, everywhere it is said (7 December 2026).

Ethan, with an Islanders–Avalanche report beside DraftKings: "we are not using the correct lines for nhl games it
seems like ... Look the the lines we give for the goal scorer compared too what the books are offering". The
report's two-leg parlay said "Bo Horvat to score a goal −230 FanDuel 75%" where the books had him to score at
+170. The line was the book's: −230 was FanDuel's price on Horvat NOT scoring (his under 0.5 goals), and 75% our
chance of that (0.29 goals expected: 25% to score). Every place that worded a scorer leg ignored its side:

  * engine/gameparlays.score_words says a scorer leg by its side and line: a no or an under is "not to score a
    goal", a line past one says its number ("to score 2+ goals", "under 1.5 goals"); pick_words (the report's
    card, its backups, the shared-leg note, the Live tab's report bets) says it so;
  * the pages say it the same way: the report's parlay cards (js/report.js), the Record's report parlays and
    picks (js/record.js), the game page's record (js/detail.js), Best Parlays, Report Picks, a settled ticket,
    the bet sheet's head (js/app.js: "Anytime TD" for every anytime market, a hockey scorer's too), and the sim
    pages' picks and parlays (js/simgame.js, js/simrink.js: a no counts as an under there too).

    python3 tests/test_a_scorer_leg_says_its_side.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gameparlays as GP                                  # noqa: E402

JS = ROOT / "web" / "js"


def _src(name):
    return (JS / name).read_text(encoding="utf-8")


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 3]


def _const(src, name):
    i = src.index(f"const {name} =")
    return src[i:src.index(";\n", i) + 2]


HORVAT = {"player": "Bo Horvat", "team": "NYI", "market": "goals", "side": "UNDER", "line": 0.5, "odds": -230,
          "book": "FanDuel", "p": 0.75}


def test_the_engine_says_a_scorer_leg_by_its_side_and_line():
    w = GP.pick_words
    assert w(HORVAT) == "Bo Horvat not to score a goal"
    assert w({**HORVAT, "side": "OVER"}) == "Bo Horvat to score a goal"
    assert w({**HORVAT, "market": "anytime_goal", "side": "No", "line": None}) == "Bo Horvat not to score a goal"
    assert w({**HORVAT, "market": "anytime_goal", "side": "Yes", "line": None}) == "Bo Horvat to score a goal"
    assert w({**HORVAT, "side": "OVER", "line": 1.5}) == "Bo Horvat to score 2+ goals"
    assert w({**HORVAT, "side": "UNDER", "line": 1.5}) == "Bo Horvat under 1.5 goals"
    td = {"player": "Cam Skattebo", "market": "anytime_td"}
    assert w(td) == "Cam Skattebo to score a touchdown", "no side is the yes, as before"
    assert w({**td, "side": "UNDER", "line": 0.5}) == "Cam Skattebo not to score a touchdown"
    assert w({"player": "Malik Nabers", "market": "receptions", "side": "OVER", "line": 4.5,
              "market_label": "Receptions"}) == "Malik Nabers over 4.5 receptions", "other markets as they were"


def test_the_card_its_backups_and_the_shared_leg_note_say_the_no():
    lehkonen = {**HORVAT, "player": "Artturi Lehkonen", "team": "COL", "odds": -250, "p": 0.73}
    t = {"joint": 0.52, "independent": 0.52, "fair_words": "−108", "take_words": "+100",
         "legs": [HORVAT, {"player": "Gabriel Landeskog", "team": "COL", "market": "assists", "side": "UNDER",
                           "line": 0.5, "odds": -218, "book": "BetMGM", "p": 0.70}],
         "backups": [{"for": "Bo Horvat", "leg": lehkonen}]}
    c = GP.card(t, 3, "two", "nhl")
    assert c["legs"][0]["pick"] == "Bo Horvat not to score a goal", c["legs"][0]
    assert c["legs"][0]["price"] == "-230 FanDuel", c["legs"][0]                 # the page draws a true minus
    assert c["legs"][0]["bet"]["side"] == "under", "graded as his no"
    assert c["backups"] == ["If Bo Horvat is out or that number moves: Artturi Lehkonen not to score a goal "
                            "(-250, 73%)"], c["backups"]
    src = (ROOT / "engine" / "gamereport.py").read_text(encoding="utf-8")
    assert "need {pick_words(seats[0][1])} ({p:.0%})" in src, "the shared-leg note says the leg as the card does"


# ---- the pages ------------------------------------------------------------------------------------
STUBS = """
const escapeHtml = (s) => String(s == null ? "" : s);
const teamName = (s) => String(s || "");
const marketWord = (m) => ({ assists: "Assists", receptions: "Receptions" })[m] || String(m || "");
const icon = (k) => `[${k}]`;
const MINUS = "\\u2212";
const RES_GAME_MARKETS = new Set(["moneyline", "total", "spread", "team_total"]);
"""

LEGS = [HORVAT, {**HORVAT, "side": "OVER"}, {**HORVAT, "market": "anytime_goal", "side": "NO", "line": None},
        {**HORVAT, "side": "OVER", "line": 1.5}, {**HORVAT, "side": "UNDER", "line": 1.5},
        {"player": "Cam Skattebo", "market": "anytime_td", "side": "YES"},
        {"player": "Cam Skattebo", "market": "anytime_td", "side": "NO"}]
WANT = ["Bo Horvat not to score a goal", "Bo Horvat to score a goal", "Bo Horvat not to score a goal",
        "Bo Horvat to score 2+ goals", "Bo Horvat under 1.5 goals", "Cam Skattebo to score a touchdown",
        "Cam Skattebo not to score a touchdown"]


def _node(js):
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no Node)")
        return None
    out = subprocess.run([node, "-e", STUBS + js], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def _run(defs, call):
    return _node(defs + f"\nconst LEGS = {json.dumps(LEGS)};\n"
                 f"process.stdout.write(JSON.stringify(LEGS.map((l) => {call})));")


def test_the_reports_parlay_cards_say_the_no():
    src = _src("report.js")
    i = src.index("  const SCORE = {")
    got = _run(src[i:src.index("\n  function oddsWords(", i)], "pickWords(l)")
    if got is not None:
        assert got == WANT, got


def test_the_record_says_the_no_on_its_report_parlays_and_picks():
    src = _src("record.js")
    defs = (_const(src, "GP_SCORE") + _const(src, "GP_SCORE_UNIT") + _fn(src, "gpScoreWords")
            + _fn(src, "rpPickWords") + _fn(src, "gpLegsHTML"))
    got = _run(defs, "rpPickWords(l)")
    if got is None:
        return
    assert got == WANT, got
    html = _run(defs, "gpLegsHTML([{ ...l, status: 'won', actual: 0 }])")
    assert "Bo Horvat not to score a goal" in html[0] and "didn’t score" in html[0], html[0]


def test_the_game_page_best_parlays_report_picks_and_a_settled_ticket_say_the_no():
    det = _src("detail.js")
    got = _run(_const(det, "GPR_SCORE") + _fn(det, "gprPickWords"), "gprPickWords(l)")
    if got is None:
        return
    assert got == WANT, got
    bp = _src("bestparlays.js")
    got = _run(_const(bp, "BP_SCORE") + _fn(bp, "bpLegParts"), "bpLegParts(l).join(' ')")
    assert got == WANT, got
    rp = _src("reportpicks.js")
    got = _run(_const(rp, "RP_SCORE") + _const(rp, "RP_WORDS") + _fn(rp, "rpBetWords"), "rpBetWords(l, true)")
    assert got == WANT, got
    st = _src("settled.js")
    defs = (_const(st, "SETTLED_SCORE") + _const(st, "settledNum") + _const(st, "settledGameBet")
            + _fn(st, "settledBetWords"))
    got = _run(defs, "settledBetWords(l)")
    assert got == ["Bo Horvat · Not to score", "Bo Horvat · To score a goal", "Bo Horvat · Not to score",
                   "Bo Horvat · To score 2+ goals", "Bo Horvat · Under 1.5 goals",
                   "Cam Skattebo · To score a touchdown", "Cam Skattebo · Not to score"], got


def test_the_bet_sheet_head_says_a_goal_and_a_no():
    got = _run(_fn(_src("app.js"), "betWords"), "betWords(l)")
    if got is None:
        return
    assert got[2] == "Bo Horvat · No goal", got
    assert got[5:] == ["Cam Skattebo · Anytime TD", "Cam Skattebo · No TD"], got
    got = _node(_fn(_src("app.js"), "betWords")
                + "process.stdout.write(JSON.stringify(betWords({player: 'Bo Horvat', market: 'anytime_goal', "
                  "side: 'Yes'})));")
    assert got == "Bo Horvat · Anytime goal", got


def test_the_sim_pages_count_and_say_a_no_as_an_under():
    for name, word in (("simgame.js", "TD"), ("simrink.js", "goal")):
        src = _src(name)
        assert src.count('/^(under|no)$/i.test(String(r.side || "").trim())') == 1, name
        assert src.count('down = side === "under" || side === "no"') == 1, name
        assert "const legDown = (l) => /^(under|no)$/i.test(" in src, name
        assert f'"No {word}"' in src and f'legDown(l) ? "no {word}"' in src, name
        assert 'String(r.side || "").toLowerCase() === "under";' not in src, f"{name}: a no read as a yes"
    for name in ("simcourt.js", "simdiamond.js"):                   # a baseball home run's no is an under too
        src = _src(name)
        assert src.count('/^(under|no)$/i.test(String(r.side || "").trim())') == 1, name
        assert src.count('/^(under|no)$/i.test(String(l.side || "").trim())') == 1, name
        assert 'side === "under" || side === "no" ? "Under" : "Over"' in src, name
        assert 'String(r.side || "").toLowerCase() === "under";' not in src, f"{name}: a no read as a yes"
    sim = (ROOT / "engine" / "simgameboard.py").read_text(encoding="utf-8")
    assert '.upper().startswith(("U", "NO"))' in sim, "the posted number reads a no as an under"


def test_the_rink_follows_a_no_goal_pick_through_the_game():
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no Node)")
        return
    sim = {"roster": [["Bo Horvat", 0, "C"], ["Artturi Lehkonen", 1, "L"]],
           "props": [{"player": "Bo Horvat", "market": "anytime_goal", "side": "NO", "line": 0.5},
                     {"player": "Artturi Lehkonen", "market": "goals", "side": "UNDER", "line": 0.5}]}
    prog = ("global.window = global; global.document = {};\n" + _src("simrink.js") + "\n"
            "const [S, X] = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            "const T_ = { P: new Map(Object.entries(X).map(([k, v]) => [Number(k), v])) };\n"
            "const T = window.QBSimRink._test;\n"
            "process.stdout.write(JSON.stringify({mid: T.picksNowHTML(S, T_, false),"
            " end: T.picksNowHTML(S, T_, true)}));")
    stats = {"0": {"g": 0, "sog": 2}, "1": {"g": 1, "sog": 4}}
    r = subprocess.run([node, "-e", prog], input=json.dumps([sim, stats]), capture_output=True, text=True,
                       timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    got = json.loads(r.stdout)
    # his no is open while the game is, and won at the final with no goal; Lehkonen's under lost when he scored
    assert '"sg-bx-row sg-pk"><small>NO GOAL</small><b>Bo Horvat</b><span>0</span>' in got["mid"], got["mid"]
    assert 'sg-pk hit"><small>NO GOAL</small><b>Bo Horvat</b><span>0 ✓' in got["end"], got["end"]
    assert 'sg-pk miss"><small>UNDER 0.5 GOALS</small><b>Artturi Lehkonen</b><span>1 ✗' in got["mid"], got["mid"]


if __name__ == "__main__":
    import inspect
    fails = ran = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                import traceback
                traceback.print_exc(limit=6)
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
