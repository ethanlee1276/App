"""Game scripts, for a reader without a plan: how many there are, not that there are no games (30 December 2026).

The free copy of the Fantasy file leaves the game scripts out and says how many (engine/gate, `locked`). The room never read
that: with 16 games on the week a reader without a plan was told "No upcoming NFL games with posted spreads and totals in the
DB yet". What this holds: the count of what is held and the way to the plans; no word of a lock where nothing is held; and
the cards alone for a member.

    python3 tests/test_the_game_scripts_say_they_are_for_members.py
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gate                                                   # noqa: E402

PAGE = (ROOT / "web" / "js" / "fantasy.js").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _fn(name, page):
    start = page.index(f"function {name}(")
    return page[start:page.index("\n}\n", start) + 3]


def _drawn(doc):
    """The room for this file, drawn as the page draws it: the same call, the page's own lock card and empty line."""
    call = "ffScriptsHTML(scriptCards, Number((d.locked || {}).scripts) || 0)"
    assert "${" + call + "}" in PAGE, "the room is drawn by it"
    js = ("const icon = () => '', escapeHtml = (s) => String(s);\n" + _fn("panelEmpty", APP) + _fn("memberLockHTML", APP)
          + _fn("ffScriptsHTML", PAGE) + f"const d = {json.dumps(doc)}, scriptCards = (d.scripts || []).map((s) => "
          "`<article>${s.home}</article>`).join('');\n" + f"console.log(JSON.stringify({call}));")
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-900:]
    return json.loads(r.stdout)


def _free(doc):
    return gate.redact(doc, "fantasy.json")


def test_a_reader_without_a_plan_is_told_how_many_there_are():
    free = _free({"season": 2026, "scripts": [{"home": "KC"}, {"home": "BUF"}]})
    assert not free.get("scripts") and free["locked"]["scripts"] == 2, free
    room = _drawn(free)
    assert "2 game scripts are for members" in room and 'data-view="paywall"' in room
    assert "No NFL games" not in room and "KC" not in room
    assert "1 game script is for members" in _drawn(_free({"scripts": [{"home": "KC"}]}))


def test_with_no_games_nothing_is_said_to_be_locked():
    for doc in ({"scripts": []}, _free({"scripts": []})):
        room = _drawn(doc)
        assert "No NFL games with a point spread and a total right now" in room and "for members" not in room, room


def test_a_member_sees_the_cards_alone():
    room = _drawn({"scripts": [{"home": "KC"}]})
    assert room == '<div class="cards wide"><article>KC</article></div>', room


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("ok", name); n += 1
    print(f"{n} tests passed.")
