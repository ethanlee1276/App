"""The Status page's "Needs attention" list says what a member would notice (29 December 2026).

It was the check's own sentences: "Command '['/usr/bin/python3', 'pm_build.py', ...]' timed out after 180 seconds",
"look at launch._box_public". The owner reads it on a phone. Each row now says what a member would notice and whether it
mends itself, with the check's words folded under "Where to look"; the heartbeat carries what it always did, since the
nightly code check reads it there. And a league with no season is never "behind" in the page's first line.

    python3 tests/test_the_status_page_says_it_in_plain_words.py
"""
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import livecheck as L                                                             # noqa: E402

MORE = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
NODE = shutil.which("node") or "/opt/node22/bin/node"
NOW = 1798562000.0
STUBS = ("const escapeHtml = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');\n"
         "const pluralWord = (n, w, m) => n === 1 ? w : (m || w + 's');\n"
         "const plural = (n, w, m) => `${n} ${pluralWord(n, w, m)}`;\n"
         "const ageText = (s) => `${Math.round(s / 60)} min`;\n")


def _node(code):
    out = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _card(problems, boards=None):
    i, j = MORE.index("const LIVE_LEVEL = "), MORE.index("function buildsCardHTML(")
    hb = {"problems": problems, "boards": boards or {}}
    return _node(STUBS + MORE[i:j] + f"\nconsole.log(JSON.stringify(problemsCardHTML({json.dumps(hb)})));")


def _seen(card):
    """What stands on the page before anything is opened."""
    flat = re.sub(r"<details.*?</details>", " ", card, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", flat))).strip()


def _everything_wrong():
    """A heartbeat with something wrong in every part engine/livecheck reads, read by engine/livecheck itself."""
    pm = "Command '['/usr/bin/python3', 'pm_build.py', '--quiet']' timed out after 180 seconds"
    old = NOW - 5 * 3600
    a = {"at": "2026-12-29T11:33:20", "at_epoch": NOW, "cycle_p50_s": 600, "warming": True, "commit": "aaaaaaaa",
         "swept": "stopped early", "step_fail": {"predmarkets": pm, "standings": "HTTPError 502", "nba": pm},
         "step_s": {"rosters": 4000}, "disk_free_gb": 2.1, "box": {"cpus": 1, "load": [3, 3, 9]},
         "boards": {"predmarkets": {"ok": False, "at_epoch": NOW, "note": pm},
                    "nba": {"ok": False, "at_epoch": NOW, "note": pm}, "nfl": {"ok": True, "at_epoch": old},
                    "nhl": {"ok": True, "at_epoch": NOW, "status": "schedule unknown"},
                    "cfb": {"ok": True, "at_epoch": NOW, "status": "slate",
                            "truth": {"count": 2, "checked": 90, "by_check": {"FLOOR": 2}}}},
         "chores": {"daily": {"stuck": True, "step": "maintenance", "running_s": 9000},
                    "settle": {"killed": {"step": "autosettle"}}},
         "weekly": {"backupzip": {"exit": 1, "last": "No space left on device"},
                    "posspread": {"exit": 1, "last": "KeyError: 'x'"},
                    "deepfit": {"exit": 0, "ended": "2026-12-29T03:00:00",
                                "temperatures": {"nba": {"newest": "2026-10-17", "markets": 11}}}},
         "espn_doors": {"site.api.espn.com": {"status": 403}, "site.web.api.espn.com": {"status": 200}},
         "feeds": {"injuries": {"nfl": 6 * 86400}, "news": {"nba": 3 * 86400}},
         "simgame": {"error": "KeyError"}, "simgame_nba": {"zones": "unmeasured"},
         "simgame_cbb": {"off": {"players": 5}}, "simgame_nhl": {"outs": 1, "out_left": 1},
         "over_under": {"error": "KeyError"}, "simple_feed": {"error": "KeyError"}, "report_live": {"warm": False},
         "history_db": {"wal_mb": 9000}, "team_index": {"result": "failed"}, "kalshi": {"mode": "live", "stopped": "x"},
         "shadow": {"h9": {"open": 4}},
         "api": {"routes": {"/api/board": {"p95": 20000, "p50": 9000, "n": 90}}},
         "seasons": {"over": ["mlb", "wnba"]}}
    b = {"at_epoch": NOW - 7200, "disk_free_gb": 6.0,
         "espn_doors": {"site.api.espn.com": {"status": 403}}}
    return L.problems(a, now=NOW, expect="bbbbbbbb") + L.problems(b, now=NOW)


def test_every_problem_the_check_can_name_is_said_in_plain_words():
    found = _everything_wrong()
    fired = {p["part"].split(".")[0] for p in found}
    readers = {fn for fn in L.RULES.values() if fn not in (L._quiet, L._problems_part)}
    heard = {fn for k, fn in L.RULES.items() if k in fired} | ({L._loop} if "loop" in fired else set())
    assert readers == heard, ("this test breaks no part read by", readers - heard)
    for p in found:
        said = _seen(_card([p]))
        assert "{" not in said and "undefined" not in said and "NaN" not in said, (p, said)
        assert not re.search(r"\.py|launch\.|engine/|Command|heartbeat|p95|/api|\b(cbb|cfb|nfl|nba|nhl|predmarkets)\b|Error",
                             said), (p["what"], said)
        assert re.search(r"[a-z]\. \S.*\.$", said), ("a sentence and whether it mends itself", said)


def test_the_two_the_owner_sent_a_picture_of():
    pm = "Command '['/usr/bin/python3', 'pm_build.py']' timed out after 180 seconds"
    row = {"part": "step_fail", "level": "bad", "what": f"The predmarkets step failed: {pm}", "look": "launch.py"}
    card = _card([row], {"predmarkets": {"age_h": 0.67}})
    assert "The prediction markets page could not be updated; the last good copy is showing. It is tried again" in _seen(card)
    fold = html.unescape(card[card.index("Where to look"):])
    assert pm in fold and "look at launch.py" in fold, "the check's own words are one tap away"
    board = {"part": "boards.nba", "level": "bad", "what": f"The nba build failed and the page keeps its last good board: {pm}."}
    assert "The NBA page could not be updated for 40 minutes; the last good copy" in _seen(_card([board], {"nba": {"age_h": .67}}))
    # never the time limit's own seconds as how long it has been
    assert "180" not in _seen(_card([board]))


def test_leagues_that_share_a_sentence_share_a_row():
    rows = [{"part": f"simgame{x}", "level": "warn", "what": "The x sims: 4 players' lines run off their own games"}
            for x in ("", "_nba", "_cbb")]
    said = _seen(_card(rows))
    assert "NFL, NBA and college basketball" in said and said.count("To watch") == 1 and "1 thing to watch" in said


def test_a_part_nobody_gave_words_keeps_the_checks():
    assert "Something new broke." in _seen(_card([{"part": "brandnew", "level": "bad", "what": "Something new broke."}]))


def test_what_a_row_promises_is_what_the_box_does():
    """The checker, 29 December 2026: a job that runs once a week was said to run again overnight, a daily pass that also
    reads last night's games was said to leave tonight's picks alone, and a site that cannot name its version was said to
    be waiting for changes."""
    said = lambda part, what, level="warn": _seen(_card([{"part": part, "level": level, "what": what}]))
    once_a_week = said("weekly.posspread", "The posspread job exited with 1: KeyError.", "bad")
    assert "overnight" not in once_a_week and "last week’s" not in once_a_week and "a week away" in once_a_week, once_a_week
    assert "carries on overnight" in said("weekly.deepfit", "The deep refit's round of 2026-12-09 still owes nba after 20 days")
    assert "a week away" in said("weekly.backupzip", "The backupzip job exited with 1: No space left", "bad")
    daily = said("chores.daily", "The daily chores last finished 2.0 days ago.", "bad")
    assert "not affected" not in daily and "last night’s games" in daily, daily
    assert "are not on yet" in said("commit", "The box runs aaaaaaaa; the branch's head is bbbbbbbb. A push not taken")
    assert "not on yet" not in said("commit", "The heartbeat does not say which code is running.")
    unread = said("box", "This check could not read box: KeyError: 'load'")
    assert "busy" not in unread and "could not be read" in unread and "KeyError" not in unread, unread


def test_a_thing_to_watch_never_shares_a_row_with_one_that_is_broken():
    rows = [{"part": f"weekly.{j}", "level": lv, "what": f"The {j} job exited with 1: x."} for j, lv in (("a", "bad"), ("b", "warn"))]
    said = _seen(_card(rows))
    assert said.count("Needs fixing") == 1 and said.count("To watch") == 1, said


def test_a_failed_builds_reason_is_not_a_command():
    i, j = MORE.index("function buildNote("), MORE.index("function buildsCardHTML(")
    got = _node(MORE[i:j] + "\nconsole.log(JSON.stringify([\"Command '['/usr/bin/python3', 'nba_build.py']' timed out after 180 "
                "seconds\", \"Command '['/usr/bin/python3', 'nba_build.py']' returned 1\", \"\", \"no games came back\"].map(buildNote)));")
    assert got[0].startswith("took too long") and got[1].startswith("did not finish"), got
    assert got[2] == "kept the last good board" and got[3] == "no games came back", got


def _verdict(hb, ages_h):
    """The page's first line, with each file built this many hours ago."""
    i, j = MORE.index("const STATUS_BOARDS = ["), MORE.index("async function boardStamp(")
    k, m = MORE.index("const BUILD_LEAGUES"), MORE.index("async function renderStatus(")
    body = MORE[m:MORE.index("\n}\n", m) + 2]
    return _node(STUBS + MORE[i:j] + MORE[k:m] + body + f"""
const hb = {json.dumps(hb)}, ages = {json.dumps(ages_h)}, host = {{ innerHTML: "" }};
hb.at_epoch = Date.now() / 1000 - 60;
const document = {{ getElementById: (id) => id === "status-body" ? host : null }};
const state = {{ data: {{}}, sport: "nfl" }}, LEAGUE_LABEL = {{}}, safeHref = (x) => x, staleAfterMs = () => 900000;
const boardStamp = async (file) => ({{ file, at: Date.now() - (ages[file] || 0) * 3600000 }});
const boardFetch = async () => ({{ ok: true, json: async () => hb }});
renderStatus().then(() => console.log(JSON.stringify(/st-verdict[^>]*>([^<]*)/.exec(host.innerHTML)[1])));""")


def test_a_league_with_no_season_is_never_behind():
    resting = {"boards": {}, "seasons": {"over": ["mlb", "wnba"]}}            # the box has just restarted
    old = {"wnba.json": 40, "live_wnba.json": 40, "mlb_recommendations.json": 90, "live_mlb.json": 90}
    assert _verdict(resting, old) == "Everything is running and every board is current."
    # the board's own word still counts, and a league that is playing is still said
    assert _verdict({"boards": {"wnba": {"offseason": True}}}, {"wnba.json": 40}).startswith("Everything is running")
    assert "1 board is behind: NBA board" in _verdict(resting, dict(old, **{"nba.json": 5}))


if __name__ == "__main__":
    if not Path(NODE).exists():
        print("SKIP: no node")
        sys.exit(0)
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
