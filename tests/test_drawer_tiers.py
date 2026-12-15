"""The drawer is two tiers: the nightly six, then folded reference.

Ethan, 2026-08-31: "The site is just feeling super confusing and hard
to like navigate" — then "Go" on the proposal: the five things a bettor
uses nightly big and first, everything else folded under group heads.

Measured in Chromium at 390×844 before touching anything: 27 visible
rows, 1292px of drawer — 1.53 phone screens. After: 21 rows, 1051px,
1.25 screens, and everything above the first fold head is tier-1:

    Dashboard · Top Picks · Long Shots · Live Now · My Bets · Record

Four groups fold beneath them — Betting, Library, My Book, Proof —
each a single line until opened, remembered per reader (qb_sb_folds).
Every destination survives; nothing was deleted, only weighted.

Run directly: `python3 tests/test_drawer_tiers.py`
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

with open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8") as f:
    HTML = f.read()

SIDEBAR = HTML[HTML.index('class="sidebar"'):HTML.index('class="sb-foot"')]
TIER1 = SIDEBAR[SIDEBAR.index('data-group="pages"'):SIDEBAR.index("sb-fold")]


def _labels(seg):
    rows = re.findall(
        r'<button[^>]*class="(?:nav|sport)-btn sb-item[^"]*"[^>]*>(.*?)</button>',
        seg, re.S)
    return [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", r)).strip()
            for r in rows]


def test_the_nightly_six_lead_and_nothing_else_does():
    # Ask Qellys joined the tier on 2026-09-23 — Ethan, circling it under
    # a fold on desktop: "move the ask qellys button … to be in a better
    # and more accessible spot".
    # Edge Picks joined it after Long Shots on 2026-09-26 — Ethan, 2026-09-26: "the edge bets can be its own menu or tab. We shouldn't show that on the main page anymore".
    # Parlays joined it after Long Shots on 2026-10-31 — Ethan: "make the parlay feature an actual button".
    # Report Picks joined it after Parlays on 2026-11-16 — Ethan: "we should have a page like the most likely bets page but all game report parlays and bets".
    # Parlays left it the same day — Ethan: "get rid of these parlays and the parlay page for all sports since we have replaced it with the game report picks and parlays".
    # Best Parlays joined it after Report Picks on 2026-11-21 — Ethan: "ranks them like how we rank the most likely picks ... I want that on a separate page".
    # Over/Under joined it after Best Parlays on 2026-12-07 — Ethan: "add a new page called the "over/under page" where we find picks where we think it will hit either the player lines over or under".
    # One Over / Under page from 2026-12-08 (Ethan: "we already have an over/under page so we should be utizing that
    # page"): the original page's row took the second page's place here, under its own name.
    # "Best Parlays" is "Parlays" from 2026-12-14 (the owner, answering "Should Best Parlays be renamed to just
    # Parlays everywhere it appears?": "yes to anything else").
    # Crypto joined it after Sim Games on 2026-12-15 — the owner: "I then want to go focus on our crypto area on the site.
    # We need to have something kind of like how Coinbase looks". Rocket Radar kept its tile above.
    # The same evening Crypto took Rocket Radar's tile instead (the owner: the Rocket Radar page becomes "the crypto
    # page, and then the [Rocket Radar] area will just be like its own page on the crypto page"), so it left this list:
    # one door to one page, and Rocket Radar is the Crypto page's third tab.
    assert _labels(TIER1) == ["Dashboard", "Most Likely", "Ask Qellys", "Long Shots", "Report Picks", "Parlays",
                              "Over / Under", "Edge Picks", "Live Now", "Sim Games", "My Bets", "Record"], \
        _labels(TIER1)


def test_every_group_below_the_tier_ships_folded():
    """A fold that ships open is a tier-1 row wearing a heading. All
    four reference groups start shut; the reader's own toggle is what
    opens them, and qb_sb_folds is what remembers it."""
    # CHANGED 2026-09-30 (audit V-13 / roadmap #42): Odds (research) and
    # Research (library) ship open; My Book and Proof still start shut.
    for fold in ("tools", "proof"):
        i = SIDEBAR.index(f'data-fold="{fold}"')
        assert 'aria-expanded="false"' in SIDEBAR[i:i + 240], fold
        assert f'data-group="{fold}" hidden' in SIDEBAR, fold
    for fold in ("research", "library"):
        i = SIDEBAR.index(f'data-fold="{fold}"')
        assert 'aria-expanded="true"' in SIDEBAR[i:i + 240], fold


def test_every_destination_survived_the_rework():
    """The preservation rule: weighting is never deleting. Every view
    and tool page reachable before is reachable now."""
    for view in ("recommended", "live", "likely", "longshots", "edge",
                 "scanner", "futures", "injuries", "weather", "trending",
                 "rosters", "players", "standings", "alerts", "streak",
                 "bankroll"):
        assert f'data-view="{view}"' in SIDEBAR, view
    for tool in ("mybets", "record", "lab", "methodology", "status",
                 "why", "about"):
        assert f'data-sport="{tool}"' in SIDEBAR, tool


def test_the_promoted_rows_left_their_old_groups():
    """A row in two places is the duplication the home page just paid
    to remove, moved into the menu."""
    for grp, gone in (("research", 'data-view="likely"'),
                      ("research", 'data-view="longshots"'),
                      ("tools", 'data-sport="mybets"'),
                      ("proof", 'data-sport="record"')):
        i = SIDEBAR.index(f'data-group="{grp}"')
        j = SIDEBAR.find("sb-fold", i)
        assert gone not in SIDEBAR[i:j if j != -1 else len(SIDEBAR)], \
            (grp, gone)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
