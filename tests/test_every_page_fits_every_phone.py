"""Every page fits every phone: the December audit's visual sweep, and the bug classes it pins for good.

8 December 2026, the audit's section 2 (docs/QELLYS_FULL_AUDIT_PROMPT.md): "Emulate devices, don't just set widths
... A check in Ethan's desktop Chrome on 8 Dec couldn't get the window below about 800 px, so nobody has checked the
phone shapes by hand. They have to be checked here." `python3 rendercheck.py --sweep OUTDIR --data DIR` opens every
page in every shape the brief names (phones upright and on their side, tablets both ways, desktops, the installed
app's safe areas), in both themes, signed out and as a member, and measures what a person would notice. The findings
are docs/VISUAL_AUDIT_2026-12.md. What is held here:
  * the matrix is the brief's: every viewport it lists, and every page;
  * the findings read as the brief's classes, worst first, and a page's game, club and player come from its own
    board (app.js gameId, slugify);
  * in a browser (QB_BROWSER_TESTS=1), on a member's board with the longest names in the league: no page is wider
    than a 320 px phone or a phone on its side, no table escapes its box, the tab bar covers nothing at the foot of a
    page, and the top bar's controls are a thumb wide (44 px) on a touch screen;
  * the nightly WebKit job runs the same sweep in the engine iPhones use.

Run directly: `python3 tests/test_every_page_fits_every_phone.py` (QB_BROWSER_TESTS=1 for the browser half)
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import rendercheck as RC  # noqa: E402

#: The brief's matrix, as it lists it (width, height).
BRIEF = {(320, 568), (360, 740), (375, 667), (390, 844), (393, 852), (414, 896), (430, 932),
         (568, 320), (667, 375), (844, 390), (932, 430),
         (768, 1024), (1024, 768), (820, 1180), (1180, 820), (1024, 1366), (1366, 1024),
         (1280, 800), (1440, 900), (1920, 1080), (2560, 1440)}


def test_the_matrix_is_the_briefs():
    shapes = {(w, h) for w, h, *_ in RC.SWEEP_DEVICES.values()}
    assert BRIEF <= shapes, sorted(BRIEF - shapes)
    for name, (w, h, touch, scale, insets, q) in RC.SWEEP_DEVICES.items():
        assert touch == (not name.startswith("desk-")), f"{name}: phones and tablets are touch screens"
    apps = [n for n, d in RC.SWEEP_DEVICES.items() if d[4]]
    assert apps and all(RC.SWEEP_DEVICES[n][5].startswith("app=ios") for n in apps), "the installed app, its safe areas"
    routes = set(RC.SWEEP_ROUTES)
    for want in ("nba-game", "nba-team", "nba-player", "nba-sim-games", "nba-most-likely", "nba-report-picks",
                 "nba-best-parlays", "record-overview", "record-reports", "record-parlays", "record-picks",
                 "record-sims", "record-more", "my-bets", "slip", "account", "sign-up", "reset", "more-sheet",
                 "owner-desk", "simple", "nhl-game", "nfl-game"):
        assert want in routes, want
    jobs = RC.sweep_jobs(devices=["phone-320", "desk-1440"], routes=["home"])
    assert len(jobs) == 2 * 2 * 2 and {j["theme"] for j in jobs} == {"dark", "light"}
    assert {j["auth"] for j in jobs} == {"visitor", "member"}


def test_the_findings_read_worst_first():
    rows = [
        {"route": "home", "device": "phone-320", "theme": "dark", "auth": "member", "overflow": 37,
         "wide": ["div.x → 357"], "small": [{"path": "button.y", "w": 30, "h": 30, "n": 2}], "cls": 0.05},
        {"route": "home", "device": "land-568", "theme": "dark", "auth": "member", "overflow": 0, "cls": 0.31,
         "foot": "a ends 20px under the bar"},
        {"route": "record-overview", "device": "phone-390", "theme": "light", "auth": "visitor", "overflow": 1,
         "tables": ["div.t > table"]},
    ]
    got = RC.sweep_findings(rows)
    keys = [(k, route) for k, _sev, _w, route, _where in got]
    assert keys[0] == ("overflow", "home") and ("tables", "record-overview") in keys and ("foot", "home") in keys
    assert ("overflow", "record-overview") not in keys, "a pixel of rounding is not overflow"
    assert keys.index(("cls", "home")) < keys.index(("small", "home")), "medium before low"
    sev = {(k, r): s for k, s, _w, r, _ in got}
    assert sev[("overflow", "home")] == "high" and sev[("small", "home")] == "low"


def test_a_pages_game_club_and_player_come_from_its_board():
    import _sweep_boards as SB
    with tempfile.TemporaryDirectory() as d:
        SB.write(d)
        got = RC._fill("game/{game}", "sport=nba", d)
        assert got.startswith("game/") and got.endswith("_BOS@ATL"), got
        assert RC._fill("team/nba/{team}", "sport=nba", d) == "team/nba/ATL"
        assert RC._fill("player/nba/{player}", "sport=nba", d) == "player/nba/kristaps-porzingis"
        assert RC._fill("game/{game}", "sport=nhl", d) is None, "no hockey board here: nothing to open"
        assert RC._fill("record", "", d) == "record"


def test_the_nightly_runs_the_sweep_in_webkit():
    wf = (ROOT / ".github" / "workflows" / "nightly.yml").read_text(encoding="utf-8")
    assert "--engine webkit" in wf and "rendercheck.py --sweep" in wf
    # in Playwright's own image, so the workflow installs nothing (tests/test_doctor.py: no pip install in it)
    steps = "\n".join(l for l in wf.splitlines() if not l.lstrip().startswith("#"))
    assert "image: mcr.microsoft.com/playwright/python:" in steps and "pip install" not in steps


#: Pages and shapes the browser half measures: the brief's worst classes (overflow at 320, phones on their side,
#: the tab bar, a thumb's width) on a member's board.
PINNED_ROUTES = ("home", "nba-tonight", "nba-most-likely", "nba-game", "record-overview", "account", "my-bets")
PINNED_DEVICES = ("phone-320", "phone-390", "land-568", "land-844")
#: The top bar's two doors on a phone, the one menu and the way home, by the target a finger gets (an invisible margin
#: past each box, styles.css). At 320 px too since 9 December 2026: the fresh freshness stamp gives way there, so no
#: control is shrunk (tests/test_the_phone_top_bar_gives_every_icon_a_thumb.py).
THUMB = ("button#menu-toggle", "a#brand-home")


def test_the_signed_out_desktop_bar_gives_way_and_the_page_holds_a_screen():
    # Signed out at 1280 px the bar ran 79 px past the screen ("Sign in" cut, the theme switch off the edge): Ask goes
    # to its mark alone while "Get picks" shows, 1280 to 1599 px (and on a tablet held upright, 761 to 900: the
    # name ran under it, tests/test_the_name_never_runs_under_a_button.py). And the page's floor holds at every width, not only
    # on phones (a layout shift of 0.13 to 0.42 at 768 px and up as the footer was pushed down).
    css = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
    i = css.index("@media (min-width: 1280px) and (max-width: 1599px), (min-width: 761px) and (max-width: 900px) {\n  .slate-meta:has(#nav-up:not([hidden])) .tb-ask > span")
    assert ".slate-meta:has(#nav-up:not([hidden])) .tb-ask { padding: 0 9px; }" in css[i:i + 300]
    assert "\nmain { min-height: calc(100svh - var(--topbar-h)); }" in css
    assert "@media (max-width: 760px) { main { min-height" not in css


def test_the_form_tiles_season_label_fits_the_smallest_phone():
    # "SEASON" was cut off in a player page's five form tiles at 320 px (docs/VISUAL_AUDIT_2026-12.md, Open): five
    # tiles share the row and the label never shrank. It now shrinks with its row (the tiles are a size container,
    # cqi) and only below its own size, so every wider screen draws it as before; measured 9 December: 41 px of label
    # in a 38 px tile at 9.4 px, fitting at 3.2cqi (8.4 px at 320), and the sweep's clipped check came back clean.
    css = (ROOT / "web" / "css" / "styles.css").read_text(encoding="utf-8")
    assert ".form-tile .k { font-size: min(var(--fs-2xs), 3.2cqi);" in css
    i = css.index(".form-tiles {")
    assert "container-type: inline-size;" in css[i:i + 200], "cqi needs the row to be the size container"


def test_in_a_browser_every_pinned_page_fits_and_the_top_bar_takes_a_thumb():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        import playwright.sync_api  # noqa: F401
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import json
    import _sweep_boards as SB
    with tempfile.TemporaryDirectory() as d:
        data = Path(d) / "data"
        SB.write(data)
        got = RC.sweep(str(Path(d) / "out"), str(data), list(PINNED_DEVICES), list(PINNED_ROUTES), ("dark",),
                       ("member",), jobs=2, shots=False)
        rows = json.loads((Path(d) / "out" / "sweep.json").read_text())
    assert got["pages"] == len(PINNED_ROUTES) * len(PINNED_DEVICES) == len(rows)
    bad = [(k, route, [w[0] for w in where], where[0][3]) for k, _s, _w, route, where in got["findings"]
           if k in ("crash", "overflow", "tables", "foot")]
    assert not bad, bad
    thin = [(r["route"], r["device"], s["path"], s["w"], s["h"]) for r in rows for s in r.get("small") or []
            if any(t in s["path"] for t in THUMB)]
    assert not thin, thin

if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
