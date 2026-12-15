"""Which league you are looking at is not a place you can go.

Ethan, 2026-09-10, on the whole site rather than one page:

    "the sidebar on the left, I feel like could use a little more
    organization … it just needs to make sense how it's organized and
    not feel so cluttered bunch of just random shit thrown everywhere."

Measured before anything moved. Below 900px `.sidebar` is
`position: fixed; transform: translateX(-102%)` — a drawer — so on every
phone, changing league cost a hamburger tap first. That is the
most-changed control on a site covering six leagues, parked behind a
door. And the column put `NFL` and `Long Shots` at the same weight while
they answer different questions: one changes what the page is ABOUT, the
other changes which page you are on.

So the chips left for a strip at the top of `<main>`, where the board
they scope can see them, and the sidebar became a list of places only.

The two failures this file exists to catch are both ones the move
actually produced on the way here:

  * the destinations went out with the chips (Top Picks, Long Shots and
    My Bets had no sidebar row at all for one edit), and
  * five `document.querySelector(".sb-chips …")` call sites kept pointing
    at a container that no longer existed — swipe-to-switch, the games
    filter, the cross-sport door and the standings jump, all silently
    dead, none of them throwing.
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _app import styles_css  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*parts):
    return open(os.path.join(HERE, *parts), encoding="utf-8").read()


HTML = _read("web", "index.html")
CSS = styles_css()   # styles.css and the rooms' sheets (the Record page's chips are in css/record.css)
APP = _read("web", "js", "app.js")


def _nocomments_html(src):
    return re.sub(r"<!--.*?-->", " ", src, flags=re.S)


def _nocomments_js(src):
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", " ", src)


def _rule(css, selector):
    """The declarations of the first rule for this exact selector, with
    the stylesheet's prose stripped first — half the arguments in that
    file quote the declarations they replaced."""
    css = re.sub(r"/\*.*?\*/", " ", css, flags=re.S)
    i = css.index(selector + " {")
    return css[i + len(selector) + 2:css.index("}", i)]


def _sidebar():
    body = _nocomments_html(HTML)
    i = body.index('<aside class="sidebar"')
    return body[i:body.index("</aside>", i)]


def _strip():
    body = _nocomments_html(HTML)
    i = body.index('<div class="sportbar"')
    return body[i:body.index("</div>", body.index('class="sportbar-in"'))]


def _sports(block):
    return re.findall(r'data-sport="([a-z]+)"', block)


# The NHL joined 2026-10-03, after the WNBA.
LEAGUES = ["nfl", "cfb", "mlb", "nba", "cbb", "wnba", "nhl", "ufc"]
# The third tile was Rocket Radar's (memes) until 15 December 2026, when it became the Crypto tile and Rocket Radar the
# Crypto page's third tab (the owner: Rocket Radar "its own page on the crypto page").
MARKETS = ["intel", "fantasy", "crypto"]


def test_the_league_chips_are_out_of_the_drawer():
    """The whole point of the move. A chip inside `<aside>` is a chip
    behind a hamburger tap on every phone."""
    assert not re.search(r'data-kind="league"', _sidebar()), \
        "a league chip is back inside the sidebar"


def test_the_strip_carries_every_league_and_only_leagues():
    """It shipped with nine chips — the six leagues plus PREDICT, FNTSY
    and MEMES — and nine do not fit 390px, so it wrapped to two rows of
    11.5px type. Ethan, 2026-09-10: "They're too small and located."

    The three passengers are not leagues, and they are what forced the
    second row, the separator and the type size. They are drawer rows
    now; the strip answers one question."""
    got = _sports(_strip())
    assert got == LEAGUES, f"the strip is not the leagues in order: {got}"
    for code in MARKETS:
        assert code not in got, f"{code} is back in the league strip"


def test_the_three_that_are_not_leagues_kept_a_home():
    """The preservation rule: a reorganisation may move things and may
    not lose them. Every one of them is reachable from the drawer."""
    bar = _sidebar()
    for code in MARKETS:
        assert f'data-sport="{code}"' in bar, \
            f"{code} left the strip and landed nowhere"


def test_they_lead_the_drawer_rather_than_hiding_in_a_fold():
    """They spent half a day in a folded "Beyond the book" group. Ethan:
    "The predict, fantasy, and Memes buttons should be at the top of the
    three bar menu I think. We dont want features like that hidden from
    the user."

    Nothing folds them and nothing ships them hidden — a whole product
    behind two taps is what a features page exists to argue against."""
    body = _nocomments_html(HTML)
    i = body.index('<div class="sb-apps"')
    grp = body[i:body.index("</div>", i)]
    for code in MARKETS:
        assert f'data-sport="{code}"' in grp, f"{code} does not lead the drawer"
    # `aria-hidden` on the icons is not the [hidden] attribute; matching
    # the bare substring caught the svg and failed a passing page.
    assert not re.search(r'(?<!aria-)\bhidden\b', grp), \
        "a product ships hidden"
    assert "sb-fold" not in grp and 'data-fold' not in body[i - 400:i], \
        "they are behind a fold again"


def test_nothing_in_the_drawer_folds_them_away_from_anywhere():
    """The fold they were in is gone, not merely bypassed — a heading
    with nothing under it is a tap that does nothing."""
    assert 'data-group="beyond"' not in HTML
    assert 'data-fold="beyond"' not in HTML


def test_they_lead_it_ahead_of_the_nav_column():
    """`#sport-switch` is the nav column proper, and its own comment says
    what is left in it is "one kind of thing: places you can go." These
    are three separate products, so they sit above it rather than in
    it."""
    body = _nocomments_html(HTML)
    assert body.index('<div class="sb-apps"') < body.index('id="sport-switch"')
    assert body.index('class="sb-greet"') < body.index('<div class="sb-apps"'), \
        "they are above the greeting rather than under it"


def test_they_are_buttons_rather_than_three_more_menu_rows():
    """The other half of what Ethan asked for — "Maybe we keep them and
    buttons too" — and the arithmetic that lets them lead at all: three
    `.sb-item` rows is ~120px of drawer before Dashboard, one 3-up grid
    of tiles is ~64px."""
    body = _nocomments_html(HTML)
    i = body.index('<div class="sb-apps"')
    grp = body[i:body.index("</div>", i)]
    # The container's own class is `sb-apps`, so a bare "sb-app" count
    # includes it and comes back one high.
    assert grp.count("sport-btn sb-app") == len(MARKETS), \
        "a product is not wearing the tile treatment"
    assert "sb-item" not in grp, "they are plain menu rows again"
    rule = _rule(CSS, ".sb-apps")
    assert "grid-template-columns: repeat(3" in rule, \
        "the tiles are not a 3-up row"


def test_the_leading_tiles_switch_the_sport_rather_than_the_view():
    """`sport-btn` + `data-kind="tool"`, the same handle My Bets and
    Record use in the column below — these change `state.sport`, and a
    `nav-btn` would be wired to a router that has no view by that
    name."""
    body = _nocomments_html(HTML)
    i = body.index('<div class="sb-apps"')
    grp = body[i:body.index("</div>", i)]
    for code in MARKETS:
        j = grp.index(f'data-sport="{code}"')
        assert "sport-btn" in grp[max(0, j - 200):j]
        assert 'data-kind="tool"' in grp[j:j + 120]


def test_the_strip_sits_inside_main_above_the_content_it_scopes():
    """Not between `</aside>` and `<main>`: `.shell` is a two-column
    grid, and a third child there becomes a third TRACK — main drops to
    a second row and the whole site renders under the strip. That is
    what the first version of this did."""
    body = _nocomments_html(HTML)
    assert body.index("<main>") < body.index('<div class="sportbar"'), \
        "the strip is a grid child of .shell, not a child of main"
    assert body.index('<div class="sportbar"') < body.index('<section class="view active"'), \
        "the strip is drawn below the board it scopes"


def test_the_strip_wraps_and_never_scrolls():
    """Nine chips do not fit 390px. A sideways-scrolling strip is the
    draggable bar Ethan caught on 2026-08-18 — it parks wherever the
    finger leaves it with half a chip clipped at the edge. Two rows on a
    phone is the correct answer; a hidden chip is not."""
    r = _rule(CSS, ".sportbar-in")
    assert "flex-wrap: wrap" in r, "the strip stopped wrapping"
    assert "overflow" not in r, "the strip took an overflow rule"
    assert "overflow" not in _rule(CSS, ".sportbar"), \
        "the strip's outer box took an overflow rule"
    assert "white-space: nowrap" not in r


def test_the_group_separator_left_with_the_group_it_separated():
    """It divided the six leagues from the three markets. With the markets
    in the drawer it has nothing on its far side, and a separator with
    nothing beyond it is a tick mark against the margin — which is
    exactly what it had already become at 390px."""
    assert "sportbar-sep" not in _nocomments_html(HTML), \
        "the strip still draws a separator"
    css = re.sub(r"/\*.*?\*/", " ", CSS, flags=re.S)
    assert ".sportbar-sep" not in css, \
        "the stylesheet still styles a separator nothing renders"


def test_the_label_is_big_enough_to_read_and_hit():
    """The other half of "they're too small". Nine chips across a phone
    forced `--fs-xs` (11.5px); six do not."""
    r = _rule(CSS, ".sportbar-in .sport-btn")
    m = re.search(r"font-size:\s*var\((--fs-[0-9a-z]+)\)", r)
    assert m, "the chip label is off the type ramp — tests/test_type_ramp " \
        "holds every absolute size to a token"
    px = float(re.search(rf"{m.group(1)}: *([0-9.]+)px", CSS).group(1))
    assert px >= 13, f"the strip label is back down to {px}px"


def test_the_sidebar_kept_every_destination():
    """The chips and the destinations were adjacent in the markup, and
    one over-wide deletion took both — Dashboard, Top Picks, Long Shots,
    Live Now, My Bets and Record all left the column together, leaving
    three of them reachable from nowhere but the phone tab bar."""
    bar = _sidebar()
    for view in ("recommended", "likely", "longshots", "live"):
        assert f'data-view="{view}"' in bar, f"{view} lost its sidebar row"
    for tool in ("mybets", "record"):
        assert f'data-sport="{tool}"' in bar, f"{tool} lost its sidebar row"


def test_nothing_still_reaches_for_the_container_that_moved():
    """`.sb-chips` was the sidebar's chip grid. Every selector naming it
    now matches nothing, and `querySelector` returning null is not an
    error — the feature just stops happening."""
    assert "sb-chips" not in APP, "app.js still looks for the old container"
    assert "sb-chips" not in CSS, "the stylesheet still styles the old container"
    assert "sb-chips" not in HTML


def test_every_chip_lookup_names_the_strip():
    """Five call sites reach for a chip by sport and click it: the
    cross-sport door on a board card, the games-page sport filter, the
    live-game door, the swipe target and the list the swipe chooses
    from. All five must find a real element."""
    js = _nocomments_js(APP)
    hits = re.findall(r'\.([a-z-]+) \.sport-btn\[data-sport', js)
    assert hits, "no chip lookup survives at all"
    for container in hits:
        assert container == "sportbar-in", \
            f"a chip lookup still points at .{container}"
    assert len(hits) >= 4, f"only {len(hits)} chip lookups left"


def test_the_wall_hides_the_strip_too():
    """`body.walled` hid the sidebar, and the chips used to be inside it.
    In `<main>` they are not covered by that rule — the stylesheet's own
    argument for hiding the topbar says why: "a person who has never
    signed in has no use for … a sport switcher"."""
    css = re.sub(r"/\*.*?\*/", " ", CSS, flags=re.S)
    # The pricing wall is one of the wall's own screens since the free tier
    # (2026-10-25); a free reader on Live keeps the switcher, because the
    # live games are sorted by it.
    assert ".walled.on-wall .sportbar { display: none !important; }" in css, \
        "the sport switcher renders on the pricing wall"


def test_the_strip_is_chrome_and_the_page_keeps_the_pills():
    """Ethan, 2026-09-10, on the Record page on their phone: "it looks
    like the record page buttons and our actual sports buttons at the
    top are together, but they're not and that's confusing … that looks
    very sloppy and just bunched together."

    THE TEST THAT USED TO LIVE HERE EXPLAINED THE CAUSE IN ITS OWN
    DOCSTRING. These chips were given `.rec-scope`'s fill, hairline and
    brand-gradient active state deliberately — "so the site has one
    selected-pill look and not two". That was right while they lived in
    the SIDEBAR, a different region of the screen. It became wrong the
    moment they moved directly above a page body, because the Record
    page's own scope chips are pills too: two wrapped rows of them, with
    a gold-filled NFL among them. Two racks of the same object, stacked,
    both saying NFL, meaning two different things.

    So the contract inverted, and the way to hold an inverted contract
    is to assert the two APART rather than to assert each alone. A
    change that makes the strip look like a page control again fails
    here even if it looks perfectly reasonable on its own line."""
    strip = _rule(CSS, ".sportbar-in .sport-btn")
    active = _rule(CSS, ".sportbar-in .sport-btn.active")
    page = _rule(CSS, ".rec-scope")
    page_on = _rule(CSS, ".rec-scope.active")

    # The page's chips are still pills — that is the thing being
    # differed FROM, so it is asserted rather than assumed.
    assert "border-radius" in page and "background:" in page, page
    assert "background: var(--grad-brand)" in page_on, page_on

    # And the strip is not one: no fill, no box, no radius.
    assert "background: none" in strip, strip
    assert "border: 0" in strip, strip
    assert "border-radius: 0" in strip, strip
    assert "var(--panel)" not in strip, "the strip wears the pill's fill again"

    # The selected league is a word in its colour. It had a rule under it
    # until "No hard lines" (2026-10-27): now no rule, and THE BLEND lays
    # the league's own tint and light behind it (tests/test_no_hard_lines).
    assert "var(--grad-brand)" not in active, \
        "the strip wears the page's selected-pill fill again"
    assert "color: var(--gold)" in active, active
    assert "border-bottom-color: transparent" in active, active

    # The band belongs to the header, not to the top of the page.
    bar = _rule(CSS, ".sportbar")
    assert "background: var(--topbar-bg)" in bar, bar
    assert "border-bottom:" in bar, bar


def test_losing_the_box_did_not_lose_the_tap_target():
    """44px is the tap size. It used to fall out of the chip's padding
    and fill; with both gone it has to be asked for."""
    i = CSS.index(".sportbar-in .sport-btn { min-height: 44px")
    media = CSS.rindex("@media", 0, i)
    assert "max-width" in CSS[media:media + 40], CSS[media:media + 60]


def test_the_strip_does_not_follow_the_page_down():
    """Ethan, 2026-09-10: "this bar follows the page when you scroll."

    It shipped `position: sticky; top: var(--topbar-h)` on the argument
    that the league label should stay with the board it labels. On a
    phone the strip wraps to TWO ROWS, so sticky pinned about 90px of
    chrome beneath an already-fixed topbar and every card scrolled past
    half-drawn behind it. The topbar is the one fixed thing; this is
    board furniture and it scrolls with the board."""
    i = CSS.index(".sportbar {")
    rule = CSS[i:CSS.index("}", i)]
    assert "position:" not in rule, f"the strip is positioned again: {rule.strip()!r}"
    assert "top:" not in rule, rule
    # Still a band — a ground and the rule under it stay, so removing
    # the stick does not turn it into floating text. WHICH ground moved
    # on 2026-09-10 (page to header, see the chrome test above) and the
    # contract here was never which one: it is that there IS one.
    assert "background: var(--" in rule, rule
    assert "border-bottom:" in rule, rule


if __name__ == "__main__":
    fails = ran = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            ran += 1
            try:
                fn()
            except AssertionError as e:
                fails += 1
                print(f"FAIL {name}: {e}")
            except Exception as e:
                fails += 1
                print(f"ERROR {name}: {type(e).__name__}: {e}")
    print(f"\n{ran - fails} of {ran} tests passed.")
    sys.exit(1 if fails else 0)
