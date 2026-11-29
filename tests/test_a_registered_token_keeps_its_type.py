"""A custom property registered with `@property` has a TYPE, everywhere.

Found by the nightly sweep, 2026-11-29. styles.css registers one token:

    @property --pc { syntax: "<number>"; inherits: false; initial-value: 0; }

which the Record ring needs, because an unregistered property snaps instead
of transitioning (sweepRings, docs/VISUAL_REDESIGN.md). Registration is
global: it applies to `--pc` on every element on the page, not only inside
the rule that wanted it.

Two later pages then used `--pc` for a COLOUR — the game page's power-play
chip (detail.css `.gp-sb-chip`, written by detail.js gpChipHTML) and the
rink's power-play badge (rinkcast.css `.rc-ppbadge`). A colour does not
match `<number>`, so the declaration was invalid at computed-value time and
the property fell back to the registration's initial value, `0`. Not to the
`var()` fallback beside it, and not to unset: a registered property with an
initial value is never guaranteed-invalid, so `var(--pc, var(--text-mute))`
could not help either. `color-mix(in oklab, 0 70%, #111)` is not a colour,
so the whole `background` was dropped and both badges rendered with NO
background — the chip white-on-page, the badge a bare word where a coloured
pill belonged. Checked in Chromium before the fix: both computed
`rgba(0, 0, 0, 0)`.

Nothing failed. The markup was exactly what the page test asserted, because
that test reads the HTML string and the loss happens in the cascade. That is
why this file checks the computed value and not the markup.

Run directly: `python3 tests/test_a_registered_token_keeps_its_type.py`
(with the browser half: `QB_BROWSER_TESTS=1 python3 tests/...`)
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

#: Directories under web/ that are not ours to police.
SKIP = ("vendor", "data")
#: What each registered syntax accepts, as a literal in a stylesheet or a
#: script. Only the syntaxes we actually register need an entry; an
#: unknown one fails loudly below rather than passing unchecked.
LITERAL = {"<number>": re.compile(r"^-?(?:\d+\.?\d*|\.\d+)$")}


def _ours(*exts):
    out = []
    for base, dirs, files in os.walk(os.path.join(ROOT, "web")):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for name in sorted(files):
            if name.endswith(exts):
                path = os.path.join(base, name)
                rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
                out.append((rel, open(path, encoding="utf-8").read()))
    return out


def _decomment(css):
    """Comments out, line numbers intact — a failure here names a line you
    can open, which a naive strip quietly shifts."""
    return re.sub(r"/\*.*?\*/",
                  lambda m: "\n" * m.group(0).count("\n"), css, flags=re.S)


def registrations():
    """Every `@property` we register, as {name: syntax}, found by walking.

    Enumerated, never named: a second registration must be checked by this
    file the day it lands, not the day someone remembers this file exists.
    """
    found = {}
    for rel, text in _ours(".css", ".html"):
        for m in re.finditer(r"@property\s+(--[\w-]+)\s*\{([^}]*)\}", _decomment(text)):
            syn = re.search(r"syntax\s*:\s*[\"']([^\"']+)[\"']", m.group(2))
            assert syn, f"{rel}: @property {m.group(1)} with no syntax"
            found[m.group(1)] = syn.group(1).strip()
    return found


def test_there_is_at_least_one_registration_to_check():
    """If the walk stops finding registrations, every test below passes on an
    empty set — green and blind, the failure mode this repo keeps meeting."""
    regs = registrations()
    assert regs, "no @property found; the walk has stopped reading the stylesheets"
    assert regs.get("--pc") == "<number>", \
        f"the ring's token is no longer a registered number: {regs}"
    for name, syn in regs.items():
        assert syn in LITERAL, \
            f"@property {name} registers {syn!r}, which this file cannot check yet"


def test_every_stylesheet_write_of_a_registered_token_matches_its_syntax():
    """The CSS half: a rule that hands a registered token another type."""
    regs = registrations()
    bad = []
    for rel, text in _ours(".css", ".html"):
        css = _decomment(text)
        for name, syn in regs.items():
            for m in re.finditer(re.escape(name) + r"\s*:\s*([^;{}]+)", css):
                val = m.group(1).strip()
                if val.startswith("syntax") or "initial-value" in val:
                    continue                      # inside the @property block
                if LITERAL[syn].match(val):
                    continue
                line = css[:m.start()].count("\n") + 1
                bad.append(f"{rel}:{line} {name}: {val} (registered {syn})")
    assert not bad, ("a registered token is handed a value of another type; it "
                     "falls back to the registration's initial value, not to "
                     f"your var() fallback: {bad}")


def test_every_script_write_of_a_registered_token_matches_its_syntax():
    """The script half: the same mistake, written inline on an element.

    `style="--pc:#fdb927"` is how it arrived, so an inline write counts.
    A `setProperty` handed a variable cannot be read here; it is listed so
    that the count is visible rather than silently skipped."""
    regs = registrations()
    bad, deferred = [], []
    for rel, text in _ours(".js"):
        for name, syn in regs.items():
            esc = re.escape(name)
            for m in re.finditer(esc + r"\s*:\s*([^;\"'`}]+)", text):
                val = m.group(1).strip()
                if LITERAL[syn].match(val):
                    continue
                line = text[:m.start()].count("\n") + 1
                bad.append(f"{rel}:{line} {name}: {val} (registered {syn})")
            for m in re.finditer(r"setProperty\(\s*[\"']" + esc + r"[\"']\s*,\s*([^)]+)\)", text):
                deferred.append(f"{rel}: setProperty({name}, {m.group(1).strip()})")
    assert not bad, ("a script writes a registered token a value of another "
                     f"type: {bad}")
    assert deferred, "the ring's setProperty writes have gone; is the sweep still there?"


def test_a_number_token_is_never_read_as_a_colour():
    """Belt and braces, from the other end: whatever writes it, a token
    registered as a number cannot be the colour in a colour function. This
    is the assertion that would have caught the chip even if the colour had
    arrived from somewhere this file does not read."""
    numbers = [n for n, syn in registrations().items() if syn == "<number>"]
    funcs = ("color-mix(", "rgb(", "rgba(", "hsl(", "hsla(", "oklab(",
             "oklch(", "lab(", "lch(", "color(")
    bad = []
    for rel, text in _ours(".css", ".html"):
        css = _decomment(text)
        # Declaration by declaration, not by matching nested parentheses: the
        # first draft of this read `color-mix(…)` with a regex that allowed
        # one level of nesting, and `color-mix(in oklab, var(--pc, var(…)) …)`
        # is two. It passed against the very bug it was written for.
        for m in re.finditer(r"([\w-]+)\s*:\s*([^;{}]+)", css):
            val = m.group(2)
            if not any(f in val.replace(" ", "") for f in funcs):
                continue
            for name in numbers:
                if re.search(r"var\(\s*" + re.escape(name) + r"\b", val):
                    line = css[:m.start()].count("\n") + 1
                    bad.append(f"{rel}:{line} {m.group(1)}: reads {name} as a colour")
    assert not bad, f"a number is being asked to be a colour: {bad}"


def test_the_badges_token_is_the_one_its_script_writes():
    """The rename that fixed this had to land in four files at once. Rename
    the CSS alone and the chip loses its colour again, with no browser
    needed to see it: so hold the two halves together offline.

    The names are written out here on purpose. This is the one pairing in
    the repo where a stylesheet and a script have to agree on a token that
    nothing else can default for them."""
    pairs = (("web/css/detail.css", "web/js/detail.js", "--gp-chip-c"),
             ("web/css/rinkcast.css", "web/js/rinkcast.js", "--rc-pp-c"))
    for sheet, script, token in pairs:
        css = open(os.path.join(ROOT, *sheet.split("/")), encoding="utf-8").read()
        js = open(os.path.join(ROOT, *script.split("/")), encoding="utf-8").read()
        assert f"var({token}" in css, f"{sheet} no longer reads {token}"
        assert f"{token}:" in js, \
            f"{script} no longer writes {token}, which {sheet} reads"


def test_in_a_browser_both_power_play_badges_paint_their_colour():
    """The symptom itself, measured where it happened: the computed
    background of the game page's chip and the rink's badge.

    Three stylesheets, no server and no fixture — the cascade is the whole
    subject, so the smallest page that reproduces it is the honest test.
    The badges' own pages are checked in test_the_nhl_live_page.py; what
    that file cannot see is the computed value, which is this one's job."""
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    sheets = "".join(
        f"<style>{open(os.path.join(ROOT, 'web', 'css', n), encoding='utf-8').read()}</style>"
        for n in ("styles.css", "detail.css", "rinkcast.css"))
    page = f"""<!doctype html><html><head><meta charset="utf-8">{sheets}</head>
    <body style="background:#0C0B0A;--ch:#FFB81C;--ca:#1CD760">
      <span class="gp-sb-chip" id="chip" style="--gp-chip-c:#fdb927">PP BOS 1:40</span>
      <span class="gp-sb-chip" id="plain">no colour handed</span>
      <div class="rc-ppbadge" id="badge" style="--rc-pp-c:var(--ch)">BOS power play</div>
      <span class="hd-ring" id="ring" style="--pc:42"><i>42%</i></span>
    </body></html>"""
    kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
    if os.path.exists("/opt/pw-browsers/chromium"):
        kw["executable_path"] = "/opt/pw-browsers/chromium"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**kw)
        try:
            p = browser.new_page()
            p.set_content(page)
            p.wait_for_timeout(200)
            paint = {i: p.evaluate(
                f"getComputedStyle(document.getElementById('{i}')).backgroundColor")
                for i in ("chip", "plain", "badge")}
            ring = p.evaluate("getComputedStyle(document.getElementById('ring')).backgroundImage")
        finally:
            browser.close()
    for who, got in paint.items():
        assert got and "rgba(0, 0, 0, 0)" not in got, \
            (f"{who} has no background: {got!r} — a colour handed to a token "
             "registered as a number computes to its initial value")
    # …and the registration still does the job it was added for.
    assert "conic-gradient" in ring and "42%" in ring, ring


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
