"""Fantasy 101: the game in a minute, at the top of the Fantasy room.

Ethan, 2026-10-27: "I don't know how fantasy works. I don't know how that
shit works." What these hold (js/fantasy.js ff101HTML):

  - the card opens the room on both of its paths (with the usage board and
    without it), above everything else;
  - it says the game (draft, a lineup a week, real stats are points, one
    opponent a week), the scoring, the week's rhythm and the words every
    tab uses, and where to start;
  - on a first visit it shows the four steps as pictures, one tap from the
    rest, and never opens by itself (29 December 2026: opened in full it was
    872 px, a phone's whole first screen, over every number of the week);
    then it is as the reader left it, decided once a page load, in a storage
    that may be refused.

    python3 tests/test_fantasy_101.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FANTASY = (ROOT / "web" / "js" / "fantasy.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "fantasy.css").read_text(encoding="utf-8")


def _fn(name):
    i = FANTASY.index(f"function {name}(")
    return FANTASY[i:FANTASY.index("\n}\n", i) + 3]


def _const(name):
    i = FANTASY.index(f"const {name} = ")
    return FANTASY[i:FANTASY.index(";\n", i) + 2]


def _card(stored, again=False):
    js = f"""
    const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
    const icon = (name) => `<svg data-i="${{name}}"></svg>`;
    let store = {json.dumps(stored)};
    const localStorage = {{ getItem: (k) => {{ if (store === "throws") throw new Error("denied"); return store; }},
                           setItem: (k, v) => {{ store = v; }} }};
    {_const("FF101_KEY")}
    {_const("FF101_TERMS")}
    {_const("FF101_STEPS")}
    let _ff101Now = null, _ff101New = false;
    {_fn("ff101Open")}
    {_fn("ff101HTML")}
    const first = ff101HTML();
    {"_ff101Now = null; _ff101New = false;" if again else ""}
    console.log(JSON.stringify({"ff101HTML()" if again else "first"}));"""
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_it_opens_the_room_on_both_paths():
    body = FANTASY[FANTASY.index("async function renderFantasy("):]
    body = body[:body.index("\n}\n")]
    assert body.count("ff101HTML()") == 2, "with the usage board and without it"
    assert "const _ffLead = `${ff101HTML()}" in body and "host.innerHTML = _ffLead + " in body
    assert body.count("ff101Bind(host);") == 2


def test_it_says_the_game_the_points_the_week_and_the_words():
    html = _card(None)
    text = re.sub(r"<[^>]+>", " ", html)
    for said in ("Draft a team.", "Start a lineup every week.", "Their real games are your points.",
                 "Beat one team a week.", "a point per catch", "Inactives come out 90 minutes before kickoff",
                 "Start here:", "FAAB", "Handcuff", "Floor / ceiling", "Q / D / Out / IR"):
        assert said in text, said


def test_a_first_visit_sees_four_pictures_then_the_card_is_as_the_reader_left_it():
    shut, opened = "<details class=\"card ff101\">", "<details class=\"card ff101\" open>"
    peek = lambda html: re.findall(r'data-i="([a-z]+)"></svg></i>([^<]+)<', html[:html.index("</summary>")])
    first = _card(None)
    assert shut in first, "a first visit does not open it: the week is what the page is for"
    assert [w for _, w in peek(first)] == ["Draft a team", "Start a lineup", "Real games are points", "Beat one team a week"], peek(first)
    app = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    paths = app[app.index("const ICON_PATHS"):app.index("\n};", app.index("const ICON_PATHS"))]
    for name, _ in peek(first):
        assert re.search(rf"^\s+{name}:", paths, re.M), (name, "no such icon")
    for stored in ("closed", "seen"):
        assert shut in _card(stored) and not peek(_card(stored)), stored
    assert shut in _card(None, again=True) and not peek(_card(None, again=True)), "seen once, one line"
    assert opened in _card("open") and not peek(_card("open")), "left open, it opens open"
    assert shut in _card("throws") and len(peek(_card("throws"))) == 4, "a refused storage still says what it is"
    assert "let _ff101Now = null, _ff101New = false;" in FANTASY, "decided once a page load: a redraw never shuts it"
    bind = _fn("ff101Bind")
    assert 'localStorage.setItem(FF101_KEY, d.open ? "open" : "closed")' in bind and "catch (e)" in bind
    assert "_ff101Now = d.open;" in bind


def test_its_styles_are_the_rooms():
    for cls in ("ff101", "ff101-k", "ff101-peek", "ff101-steps", "ff101-n", "ff101-week", "ff101-start", "ff101-words",
                "ff101-terms"):
        assert f".{cls}" in CSS, cls


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
    sys.exit(0)
