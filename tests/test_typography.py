"""The type and layout rules that a phone finds first.

Written after checking the new typography on a 320-414px screen with a
real browser. Everything asserted here is a defect that measurement found
and reading did not — including two I introduced myself in the same pass,
which is the argument for the file existing.

None of this replaces the Playwright audits; it catches the same faults at
source level, where they are cheap, so a stylesheet edit cannot quietly
reintroduce one between browser runs.
"""

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# NODE IS REQUIRED BY ONE ASSERTION HERE and is not a runtime dependency of
# the site. It shells out to `node -e` to run the real regex against real
# strings, which is the point — but the production droplet has no Node, and
# there it did not even fail cleanly: it raised FileNotFoundError from
# subprocess, so deploy.sh reported a stack trace rather than a reason.
#
# THE FIRST FIX FOR THAT WAS TOO BIG. It printed a SKIP line and raised
# SystemExit at import, which is the whole-file convention — right for
# test_venue_ingest.py, where every assertion needs Pillow, and wrong
# here, where exactly one assertion needs node. The droplet is the box
# with no Node that runs the deploy gate, and that gate silently stopped
# checking the fonts are shipped, the theme toggle clears the touch
# floor, and — the expensive one — that no CSS comment reopens. The
# stylesheet is 700 KB and a reopened comment eats the rule under it
# without a symptom; that check existing only on machines that happen to
# have Node is the same as it not existing.
#
# So the gate is per-test now, which is what the rest of the repo already
# does (test_mybets.py, test_phone_feel.py, test_routes.py): the one
# assertion that shells out returns early, every other check in the file
# runs everywhere, and the test count says which of the two happened.
# `apt install -y nodejs` on any box you want the full set on.
import shutil as _shutil                                     # noqa: E402

NODE = _shutil.which("node")


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


CSS = _read("web", "css", "styles.css")
JS = _read("web", "js", "app.js")


def _strip_comments(css):
    return re.sub(r"/\*.*?\*/", " ", css, flags=re.S)


# Build output and third-party code. web/data/ is gitignored, so it exists
# on the laptop and not in a fresh clone — walking it would make a
# check's verdict depend on which machine ran it, which is the bug class
# this suite has been bitten by three times. web/vendor/ is shipped as
# downloaded; a comment in apexcharts.css is not a comment anyone here
# wrote, and a version bump should not be able to fail a hygiene test
# about Ethan's own editing.
_CSS_WALK_SKIP = ("data", "vendor")


# --- the font files themselves ----------------------------------------------
def test_every_font_the_css_asks_for_is_actually_in_the_repo():
    """A missing woff2 is invisible on a laptop that has a similar system
    face and obvious on a phone that does not. It also breaks the promise
    the file opens with: that this renders with the network unplugged."""
    refs = set(re.findall(r'url\("\.\./fonts/([^"]+)"', CSS))
    assert refs, "no self-hosted fonts referenced at all"
    for name in refs:
        path = os.path.join(ROOT, "web", "fonts", name)
        assert os.path.exists(path), f"{name} is referenced but not shipped"
        assert os.path.getsize(path) > 4000, f"{name} looks truncated"


def _font_refs_everywhere():
    """Every file that can name a font file, not just the stylesheet.

    This used to read styles.css alone, which was true right up until the
    Night Form prototype landed with its own @font-face block and five new
    faces. The rule it enforces — shipping a font is a claim that something
    uses it — is unchanged; the search just has to cover everywhere a claim
    can be made, or it starts reporting live fonts as dead weight.

    It skips the same two directories the CSS walk does, for the same
    reason: every build writes .js into web/data/, so a walk that reads it
    reads a different set of files on the laptop than in a fresh clone.
    Neither directory names a font today, which is why this costs nothing
    — but "nothing references this font" is a claim that must not depend on
    whether a build has run."""
    refs = set()
    for base, dirs, files in os.walk(os.path.join(ROOT, "web")):
        dirs[:] = [d for d in dirs if d not in _CSS_WALK_SKIP]
        for name in files:
            if not name.endswith((".css", ".html", ".js")):
                continue
            with open(os.path.join(base, name), encoding="utf-8") as fh:
                refs |= set(re.findall(r'url\("(?:\.\./)?fonts/([^"]+)"', fh.read()))
    return refs


def test_no_font_file_ships_that_nothing_can_match():
    """The italic serif sat here declared and unreachable: no element on
    any page was ever Instrument Serif AND italic, so the face never
    downloaded and the file was pure repo weight. Shipping a font is a
    claim that something uses it."""
    refs = _font_refs_everywhere()
    on_disk = {f for f in os.listdir(os.path.join(ROOT, "web", "fonts"))
               if f.endswith(".woff2")}
    assert on_disk == refs, (
        f"unreferenced font files: {sorted(on_disk - refs)}; "
        f"referenced but missing: {sorted(refs - on_disk)}")


def test_the_prototype_self_hosts_its_faces_like_the_rest_of_the_site():
    """The redesign brings three new families. Loading them from a CDN
    would break the promise the stylesheet opens with — that this renders
    with the network unplugged — and would be invisible on a laptop that
    has already cached them."""
    page = _read("web", "preview-nightform.html")
    assert "fonts.googleapis" not in page and "fonts.gstatic" not in page, \
        "the prototype is fetching fonts from a CDN"
    for family in ("Bodoni Moda", "Archivo Narrow", "IBM Plex Mono"):
        assert f'font-family:"{family}"' in page, f"{family} is not declared"


def test_the_header_comment_still_describes_what_ships():
    n = len(set(re.findall(r'url\("\.\./fonts/([^"]+)"', CSS)))
    words = {2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six",
             7: "Seven", 8: "Eight"}[n]
    assert f"{words} files" in CSS, \
        f"{n} font files ship but the note at the top says otherwise"


# --- the comment that ate a rule --------------------------------------------
def _delimiter_faults(css):
    """Walk one block of CSS and report where its comments stop matching.

    Returns (stray '*/' line numbers, is-a-comment-left-open), both counted
    from the first line of the block."""
    depth = i = 0
    line = 1
    stray = []
    while i < len(css):
        if css.startswith("/*", i) and not depth:
            depth, i = 1, i + 2
            continue
        if css.startswith("*/", i):
            if not depth:
                stray.append(line)
            depth, i = 0, i + 2
            continue
        if css[i] == "\n":
            line += 1
        i += 1
    return stray, bool(depth)


def _css_everywhere():
    """Every block a CSS comment can be opened in, not just the stylesheet.

    This is the same widening `_font_refs_everywhere` needed, for the same
    reason and against the same page: the balance check below read
    styles.css alone, which was true until pages started carrying their own
    <style> blocks. preview-nightform.html now holds twenty comments in
    nineteen kilobytes of CSS that nothing was counting. A comment that
    reopens there eats the rule under it exactly as it would in the
    stylesheet, and an inline block gets less proofreading, not more.

    Then it happened a third time, in the other direction: widening to
    inline blocks still left the list of STYLESHEETS hardcoded to
    styles.css, so social.css shipped — 560 lines, 22 comments — with
    nothing counting its delimiters. The lesson the second widening was
    supposed to teach is that this function may not name files. It
    enumerates: every stylesheet under web/, every inline block, found by
    walking.

    Line numbers are offset back to the containing file so a failure names
    a line you can actually open."""
    blocks = []
    for base, dirs, files in os.walk(os.path.join(ROOT, "web")):
        dirs[:] = [d for d in dirs if d not in _CSS_WALK_SKIP]
        for name in sorted(files):
            if not name.endswith((".css", ".html")):
                continue
            path = os.path.join(base, name)
            with open(path, encoding="utf-8") as fh:
                txt = fh.read()
            rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
            if name.endswith(".css"):
                blocks.append((rel, txt, 0))
                continue
            for m in re.finditer(r"<style[^>]*>(.*?)</style>", txt, re.S):
                blocks.append((rel, m.group(1), txt[:m.start(1)].count("\n")))
    # And a fourth time, found by the nightly sweep on 2026-11-29: not every
    # page we serve lives under web/. server.py renders the unsubscribe page
    # itself — plain HTML with its own <style>, the one page that has to work
    # inside a mail client's browser — and the walk above could not see it.
    # Same rule as before: enumerate (every .py we ship at the top level),
    # never name.
    for name in sorted(os.listdir(ROOT)):
        if not name.endswith(".py"):
            continue
        path = os.path.join(ROOT, name)
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as fh:
            txt = fh.read()
        for m in re.finditer(r"<style[^>]*>(.*?)</style>", txt, re.S):
            blocks.append((name, m.group(1), txt[:m.start(1)].count("\n")))
    return blocks


def test_comments_are_balanced():
    """Twice in one sitting I appended a paragraph to an existing comment
    and left the original `*/` in the middle of it. The tail then parses as
    a SELECTOR, swallowing the rule underneath — and the page still looked
    right on a phone, because the fallback happened to be one column. A
    stylesheet cannot tell you it lost a rule, so count the delimiters."""
    for label, css, line0 in _css_everywhere():
        stray, unclosed = _delimiter_faults(css)
        assert not stray, (
            f"{label}: stray '*/' (comment reopened?) at lines "
            f"{[n + line0 for n in stray]}")
        assert not unclosed, \
            f"{label}: a comment is never closed; everything after it is dead"


def test_the_balance_check_reads_the_inline_style_blocks_too():
    """The check above is only as good as the list of places it looks, and
    that list is a walk that silently returns whatever it finds. If a page
    stops matching the <style> pattern — or the walk quietly returns just
    the stylesheet again — the balance test still passes, green and blind.
    Pin the pages that carry their own CSS."""
    found = {label for label, _css, _line0 in _css_everywhere()}
    for page in ("web/og-card.html", "web/preview-nightform.html", "server.py"):
        assert page in found, f"{page} carries a <style> block nothing checks"


def test_the_balance_check_reads_every_stylesheet_we_wrote():
    """The gap the walk above closed, pinned so it cannot reopen.

    social.css landed as the second stylesheet in web/css/ and the balance
    check did not read it, because the check's list of stylesheets was the
    literal `styles.css` rather than a search. Nothing failed — that is the
    whole problem with this bug: an uncounted comment has no symptom until a
    rule quietly stops applying.

    So assert the enumeration, not a list: every .css under web/ that we
    wrote is in the set, and the only ones excluded are the two directories
    excluded on purpose."""
    found = {label for label, _css, _line0 in _css_everywhere()}
    ours = set()
    for base, dirs, files in os.walk(os.path.join(ROOT, "web")):
        dirs[:] = [d for d in dirs if d not in _CSS_WALK_SKIP]
        for name in files:
            if name.endswith(".css"):
                rel = os.path.relpath(os.path.join(base, name), ROOT)
                ours.add(rel.replace(os.sep, "/"))
    assert "web/css/styles.css" in ours and "web/css/social.css" in ours, \
        "the walk stopped finding the stylesheets it is named for"
    assert ours <= found, f"stylesheets nothing checks: {sorted(ours - found)}"


def test_this_file_does_not_bow_out_whole_when_node_is_missing():
    """The reason the balance check above stopped running on the droplet
    for a while, pinned so it cannot happen twice.

    One assertion here shells out to node. Gating the whole MODULE on that
    — a SKIP line and SystemExit at import — takes every other check in
    the file with it, on the one box that has no Node and runs the deploy
    gate. The coverage that disappears is not the node assertion; it is
    the CSS comment balance over 700 KB of stylesheet, which has no
    symptom when it breaks.

    So: no module-level bail-out. A missing optional binary may skip the
    assertions that need it and nothing else."""
    own = _read("tests", "test_typography.py")
    head = own[:own.index("\ndef ")]      # everything before the first def
    # Comments only, not code: the paragraph above explains the bad gate by
    # name, so a naive substring search finds its own explanation.
    code = "\n".join(l for l in head.splitlines()
                     if not l.lstrip().startswith("#"))
    assert "SystemExit" not in code, \
        "this file is bowing out whole again; gate the node assertion instead"
    assert "0 tests passed" not in code, \
        "a whole-file SKIP here hides the CSS balance check, not just node"

    # …and the gate that replaced it is genuinely inside the one test.
    sign = own[own.index("def test_the_sign_regex_cannot_eat"):]
    sign = sign[:sign.index("\ndef ")]
    assert "if not NODE:" in sign, "the node gate has left its test"


def test_a_reopened_comment_is_actually_caught():
    """The scanner is the thing being trusted, so make it fail on demand —
    otherwise a refactor that quietly stops counting reads as all-clear."""
    stray, unclosed = _delimiter_faults("a{color:red}\n/* note */ and more */\n")
    assert stray == [2] and not unclosed
    assert _delimiter_faults("/* never closed\n.rule{x:y}\n")[1]
    assert _delimiter_faults("/* fine */\n.rule{x:y}\n") == ([], False)


# --- the true minus ----------------------------------------------------------
APP = open(os.path.join(ROOT, "web", "js", "app.js"), encoding="utf-8").read()


def test_signed_numbers_use_a_real_minus_not_a_hyphen():
    """Measured in this site's own subset files, so this is not taste:

        Archivo Narrow   + advance 479   - advance 273   − advance 479
        IBM Plex Mono    + ink 476       - ink 290       − ink 476

    The hyphen is 43% narrower than the plus in Archivo, so a column of
    +3.5 over -3.5 does not line up. This board is almost entirely ±odds
    and ±percentages, which makes it the highest-frequency glyph pair on
    the site."""
    assert 'const MINUS = "\u2212"' in APP or "const MINUS = \"−\"" in APP
    # A real number ends in trueMinus; one that never arrived prints the dash, not "NaN%" (9 December 2026, the
    # sweep's leak check found it on a fixture).
    signed = re.search(r"const signedPct = \(x\) => (.*);", APP)
    assert signed and "trueMinus(" in signed.group(1), "signedPct must end in trueMinus"
    assert 'x == null || isNaN(x) ? "—"' in signed.group(1)
    # Since 2026-09-30 it routes through oddsTxt (audit V-3) and still ends
    # in trueMinus on both paths.
    assert "const american = (o) => (typeof oddsTxt" in APP and "trueMinus(oddsTxt(o))" in APP


def test_the_sign_regex_cannot_eat_a_date_or_a_score():
    """The bug the first cut shipped: every hyphen in `2026-08-07` is
    followed by a digit, so a rule that only looked ahead turned a date in
    a numeric cell into `2026−08−07`. A sign has nothing but whitespace, a
    delimiter, or the start of the string in front of it."""
    m = re.search(r"const RE_SIGN = /(.*?)/g;", APP)
    assert m, "RE_SIGN must stay a named constant"
    pattern = m.group(1)
    assert "^|[^" in pattern, "the rule has to constrain what PRECEDES the sign"

    if not NODE:
        return          # node-less box: the source-level half above still ran

    import subprocess
    probe = subprocess.run(
        # Raw: the JS below contains \w, \d and \u2212, and Python was
        # trying to interpret them as ITS escapes. \u2212 happened to mean
        # the same thing in both languages, \w and \d are not Python
        # escapes at all, and 3.12 started warning that a future release
        # will make them an error. node parses every one of them itself.
        [NODE, "-e", r"""
const s = process.argv[1];
const MINUS = "\u2212";
const RE_SIGN = /(^|[^\w])-(?=[\d.])/g;
const f = (x) => String(x).replace(RE_SIGN, `$1${MINUS}`);
const cases = {"-110":"\u2212110", "2026-08-07":"2026-08-07",
               "W 12-7":"W 12-7", "3-5 units":"3-5 units",
               "(-0.5)":"(\u22120.5)", "Smith-Jones":"Smith-Jones",
               "+3.5 / -3.5":"+3.5 / \u22123.5"};
for (const [k, want] of Object.entries(cases)) {
  if (f(k) !== want) { console.log("FAIL " + k + " -> " + f(k)); process.exit(1); }
}
console.log("ok");
"""], capture_output=True, text=True)
    assert probe.returncode == 0, probe.stdout + probe.stderr
    assert "ok" in probe.stdout


def test_the_substitution_is_scoped_to_columns_not_prose():
    """The manual's rule is that tabular figures matter where numbers
    STACK. In running prose the same figures read as mechanical and a
    hyphen is correct, so this must never touch body copy."""
    assert "const NUM_SEL =" in APP
    sel = re.search(r"const NUM_SEL = \"(.*?)\";", APP).group(1)
    for want in ("td.num", ".tile .v"):
        assert want in sel, want
    assert " p," not in sel and not sel.strip().startswith("p")


def test_it_walks_text_nodes_only():
    """An attribute or a nested element's markup is none of its business —
    rewriting those would corrupt a title or a style value."""
    fn = APP[APP.index("function applyTrueMinus("):]
    fn = fn[:fn.index("\n}")]
    assert "nodeType !== 3" in fn
    assert "childNodes" in fn


def test_the_observer_cannot_chase_its_own_writes():
    """U+2212 does not match RE_SIGN, so a pass over converted text is a
    no-op and the observer converges. Said in the source because the
    alternative — an observer that retriggers forever — is a hang."""
    assert "onvergent by construction" in APP or "cannot chase its own" in APP
    fn = APP[APP.index("function watchNumbers("):]
    assert "addedNodes" in fn[:900], "process added nodes, not the whole tree"


def test_visible_copy_uses_a_typographic_apostrophe():
    """The manual's type-crimes checklist: straight quotes are the tell.
    Scoped to COPY — comments keep the straight form so the source stays
    greppable, and nothing in the repo is worth curling a comment for."""
    import re as _re
    src = APP
    # blank comments, then look for letter-apostrophe-letter in what's left
    nocom = _re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"),
                    src, flags=_re.S)
    nocom = _re.sub(r"(?<!:)//[^\n]*", "", nocom)
    straight = _re.findall(r"\w'\w", nocom)
    assert not straight, f"{len(straight)} straight apostrophes left in copy"
    assert len(_re.findall(r"\w\u2019\w", src)) > 100


def test_the_html_copy_is_curled_in_text_and_display_attributes():
    """A title= or data-hint= is read by a person the same as a text node."""
    import re as _re
    html = open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read()
    # HTML comments are source, not copy \u2014 same rule as the JS side. The
    # five left in this file are layout notes nobody reads in a browser,
    # and curling them would only make them harder to grep for.
    visible = _re.sub(r"<!--.*?-->", "", html, flags=_re.S)
    assert not _re.findall(r"\w'\w", visible)
    assert _re.findall(r"\w\u2019\w", visible)


def test_a_copy_guard_compares_words_not_glyphs():
    """test_preservation's honesty pins fired when the copy was curled —
    the sentences were intact and only the glyph moved. A guard that
    hardcodes one form breaks on the next pass through the copy in
    whichever direction it goes."""
    src = open(os.path.join(ROOT, "tests", "test_preservation.py"),
               encoding="utf-8").read()
    fn = src[src.index("def test_the_honesty_copy_is_present_verbatim("):]
    fn = fn[:fn.index("\n\n\n")]
    assert "replace(" in fn and "u2019" in fn.replace("\\u2019", "u2019")


# --- widows and orphans ------------------------------------------------------
def test_headings_balance_and_body_gets_pretty():
    """A widow in display type is the loudest amateur tell on a page that
    is otherwise set carefully."""
    assert "text-wrap: balance" in CSS
    assert "text-wrap: pretty" in CSS
    bal = CSS[CSS.index("text-wrap: balance") - 200:CSS.index("text-wrap: balance")]
    assert "h1, h2, h3" in bal


def test_no_dead_slashed_zero_declaration():
    """The manual calls slashed-zero non-negotiable for data, and for THESE
    subset files it would do nothing: no font here ships a `zero` feature,
    and IBM Plex Mono — which is what numbers are actually set in — already
    draws a marked zero by default (3 contours against O's 2). A
    declaration that cannot fire is decoration that looks like craft."""
    # Declarations only. The first cut asserted against the raw stylesheet
    # and went red the moment a COMMENT explained why the rule was refused
    # — the test was matching its own reasoning. Strip comments first, the
    # same repair test_overhead.py's _decls_only() needed for the same
    # reason.
    decls = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    assert "slashed-zero" not in decls

# --- grid blowout -----------------------------------------------------------
PHONE_PX = 320


def test_no_grid_track_has_a_floor_wider_than_a_small_phone():
    """minmax(340px, 1fr) is a FLOOR, not a preference: in a 296px column
    the track stays 340px and overflows, and .card's overflow:hidden then
    cuts the text off rather than letting it scroll. Measured at 320px it
    chopped 44px off every Polymarket and Fantasy card. min(Npx, 100%)
    lets the floor collapse to the container, which costs nothing at any
    width where the floor already fit."""
    bad = []
    for m in re.finditer(r"minmax\(\s*(min\(\s*)?(\d+)px", _strip_comments(CSS)):
        guarded, px = m.group(1), int(m.group(2))
        if px > PHONE_PX and not guarded:
            ln = _strip_comments(CSS)[:m.start()].count("\n") + 1
            bad.append((ln, px))
    assert not bad, f"unguarded grid floors wider than a phone: {bad}"


def test_the_five_up_form_tiles_share_the_row_instead_of_fighting_for_it():
    """A bare 1fr is minmax(AUTO, 1fr), so the track with the longest label
    grows and the last tile leaves the card."""
    assert "repeat(5, minmax(0, 1fr))" in CSS


def test_the_metric_rows_drop_to_two_up_on_a_small_phone():
    """Four columns inside a 320px card leave 33px of usable label width.
    "chances" is one unbreakable word about 45px wide, so it ran straight
    out of the card."""
    block = CSS[CSS.index("@media (max-width: 420px)"):]
    block = block[:block.index("\n}\n")]
    assert ".card.longshot .metrics" in block and "repeat(2, 1fr)" in block


# --- flex blowout, and the fix that was worse than the bug ------------------
def test_a_card_head_with_only_a_title_can_still_shrink():
    """My first pass pinned `.card-head > :last-child` to flex:0 0 auto to
    stop a status chip being clipped. Most card heads hold ONE child, which
    is both first and last — so that child stopped shrinking entirely and
    went 830px wide inside a 258px head. The guard has to name a trailing
    SIBLING, not a last child."""
    assert ".card-head > :last-child:not(:first-child) { flex: 0 0 auto; }" in CSS
    assert ".card-head > * { min-width: 0; }" in CSS


def test_a_card_head_wraps_rather_than_pushing_the_chip_off():
    head = re.search(r"\.card-head \{[^}]*\}", CSS).group(0)
    assert "flex-wrap: wrap" in head


# --- the display face has a floor, and it is kept ---------------------------
def test_the_serif_is_not_used_below_its_stated_floor():
    """The file states the rule — never below ~17px — and then one column
    heading used it at 14px. A browser sweep found it; this keeps the rule
    and the stylesheet from disagreeing again."""
    assert "never used below ~17px" in CSS
    trend = re.search(r"\.trend-col h3 \{[^}]*\}", CSS).group(0)
    # The size is asserted through the ramp, not as a literal. This pinned
    # "font-size: 14px" and failed the moment that declaration became
    # var(--fs-lg) — while the rule it exists to protect (a heading under
    # the serif's floor must be on the sans) was never in danger.
    step = re.search(r"font-size: var\(--fs-([0-9a-z]+)\)", trend).group(1)
    size = float(re.search(rf"--fs-{step}: *([0-9.]+)px", CSS).group(1))
    assert size < 17, f"{size}px is at or above the serif's stated floor"
    assert "font-family: var(--font-sans)" in trend, \
        "a sub-17px heading is back on the display face"


def test_no_rule_asks_the_display_face_for_a_weight_it_does_not_have():
    """A weight the face does not ship is SYNTHESISED — the browser smears
    the outline — and it is worst at masthead size on a phone.

    This used to hardcode 400, because Instrument Serif shipped 400 only.
    Bodoni Moda ships 700 and 900 here, so the constant was wrong the
    moment the face changed while the RULE stayed exactly right. Derive the
    allowed set from the @font-face declarations instead: then adding a
    weight to the masthead without shipping the file fails, and swapping
    the family again does not need this test edited."""
    # The display face may be an alias of the UI face (the blend, 2026-10-27).
    m = re.search(r'--font-display:\s*"([^"]+)"', CSS) or re.search(r'--font-sans:\s*"([^"]+)"', CSS)
    fam = m.group(1)
    have = {int(w) for w in re.findall(
        rf'font-family:\s*"{re.escape(fam)}";[^}}]*?font-weight:\s*(\d+)', CSS, re.S)}
    assert have, f"{fam} is the display face but ships no @font-face"
    for m in re.finditer(r"\.brand h1 \{[^}]*\}", CSS):
        want = re.search(r"font-weight:\s*(\d+)", m.group(0))
        assert want, "the masthead sets no weight, so it inherits one"
        assert int(want.group(1)) in have, (
            f"the masthead asks {fam} for {want.group(1)}; "
            f"only {sorted(have)} ship — the rest are synthesised")


# --- where the URL and the page can disagree --------------------------------
def test_the_header_label_is_refreshed_wherever_the_view_changes():
    """syncMenuLabel was wired to the tap handlers only, so the phone's
    back-swipe re-rendered the page and left the header naming the tab you
    had just left — the one line whose whole job is saying where you are.
    switchView is the single place the highlight moves, so it belongs
    there."""
    fn = JS[JS.index("function switchView("):JS.index("function initialView(")]
    assert "syncMenuLabel();" in fn


def test_an_empty_hash_is_a_destination_and_not_a_no_op():
    """The first tab tap pushes on top of the bare URL, so backing all the
    way out lands on "/" — where the handler returned early and left the
    last tab on screen with the address bar claiming the board."""
    # The handler that opens pages; the one-line handler above it only notes the last hash (29 December 2026).
    fn = JS[JS.index('window.addEventListener("hashchange", () => {\n'):]
    fn = fn[:fn.index("\n  });")]
    assert 'switchView("recommended")' in fn
    empty = fn[fn.index("    if (!h) {\n"):]
    assert "exitStandaloneMode(true);\n      switchView(home);" in empty[:empty.index("    }\n")], \
        "backing out of Polymarket would leave standalone chrome behind"
    assert "if (!h || h === state.view) return;" not in fn, \
        "the empty hash is being swallowed again"




# --- the theme toggle sat on top of the menu bar ----------------------------
def test_the_theme_toggle_is_not_positioned_over_the_menu_bar():
    """Three separate defects in the OLD phone bar came from absolutely
    positioning the toggle over other chrome. The NEW LOOK bar
    (2026-08-11) keeps it a plain flex child of .slate-meta — so what
    must survive is: no absolute/fixed positioning anywhere near it, and
    the control at or above the 40px touch floor (test_typography's
    other half used to shrink it to 36 and grow a 44px reach back; the
    new bar never shrinks it)."""
    css = _strip_comments(CSS)
    for body in re.findall(r"#theme-toggle\s*\{([^}]*)\}", css) +                 re.findall(r"\.theme-toggle\s*\{([^}]*)\}", css):
        pos = re.search(r"position\s*:\s*([a-z-]+)", body)
        if pos:
            assert pos.group(1) in ("static", "relative"), \
                f"the toggle is `position: {pos.group(1)}` again"
    m = re.search(r"\.theme-toggle \{[^}]*width: *([0-9]+)px", CSS)
    assert m and int(m.group(1)) >= 40, "theme toggle under the touch floor"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
