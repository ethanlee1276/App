"""The light behind the page is painted small and stretched, and painted again when the screen has changed (LIGHTWHOLE1).

The owner, 27 December 2026, a picture from their open iPhone: the Parlays page in their team's colours, the wash
stopping dead halfway across and the rest of the screen the page's plain black. An iPhone paints a large layer in
squares of 512 dots; a square it loses while the screen changes size (the phone opened, turned, or woken) shows the
page's plain ground. The edge in that picture stands 474 points across the page, one square at the scale the open
phone draws the page at (1.08, measured on the row of chips and the pinned row in the same picture).

So the layer is a sixth of the screen each way, inside one square on every iPhone and iPad, and the phone stretches it
(css/washfade.css); and when the screen has a new width or the reader comes back from another app, the layer is made
again and the page over it painted whole, once (js/washfade.js). The picture has to stay the one the site's rules say.
"""
import base64
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT))

WEB = ROOT / "web"
CSS = (WEB / "css" / "washfade.css").read_text(encoding="utf-8")
JS = (WEB / "js" / "washfade.js").read_text(encoding="utf-8")
SQUARE = 512                                 # WebKit's kDefaultTileSize (TileController.h)

#: Every screen the site is opened on that paints in squares: width, height, dots a point. Upright; a turned one is the
#: same two numbers. The iPhones of iOS 26 and 27, the Duo folded and open, the iPads.
SCREENS = [(375, 667, 2), (375, 812, 3), (390, 844, 3), (393, 852, 3), (402, 874, 3), (414, 896, 2), (420, 912, 3),
           (428, 926, 3), (430, 932, 3), (440, 956, 3), (382, 580, 3), (669, 951, 2), (677, 962, 2),
           (744, 1133, 2), (768, 1024, 2), (810, 1080, 2), (820, 1180, 2), (834, 1194, 2), (834, 1210, 2),
           (1024, 1366, 2), (1032, 1376, 2)]


def _rule(css, sel):
    at = css.index(sel + " {")
    return css[at:css.index("}", at) + 1]


BOX = ".ambient, .amb-club, [data-wash], .wf-copy.wf-back"
PICTURE = ".ambient::before, .amb-club::before, [data-wash]::before, .wf-copy.wf-back::before"


def _numbers():
    box = _rule(CSS, BOX)
    part = float(re.search(r"width: calc\(100% / ([\d.]+)\)", box).group(1))
    assert f"height: calc(100% / {part:g})" in box, "the same share both ways"
    return part, float(re.search(r"transform: scale\(([\d.]+)\)", box).group(1))


def test_the_layer_fits_in_one_square_on_every_phone_and_ipad():
    """One square cannot be half lost: either the light is there or it is not."""
    part, _ = _numbers()
    most = max(math.ceil(max(w, h) / part * d) for w, h, d in SCREENS)
    assert most <= SQUARE, (most, "the layer is cut again")
    assert most == 478, (most, "washfade.css says 478 at the most")
    # As the page draws it without this (the whole screen, and at the dots of the screen): nine squares and more.
    assert min(max(w, h) * d for w, h, d in SCREENS) > SQUARE


def test_the_edge_of_the_painting_falls_off_the_screen():
    """Where a sixth of the screen is not a whole number of dots the last dot is part ground, and a stretch blurs it
    into the one before it: a dark line down the right edge. Stretched a hundredth further, that dot is past the edge."""
    part, stretch = _numbers()
    assert 1.0 < stretch / part <= 1.0101, "and no further: the bar draws the same picture at its own size"
    for w, h, d in SCREENS:
        for side in (w, h):
            dots = side * d / part
            if abs(dots - round(dots)) < 1e-9:
                continue                                     # a whole number: the painting ends with the layer
            clean = (math.ceil(dots) - 1.5) * stretch / d    # where the dot before the last one is at its full strength
            assert clean >= side - 0.1, (w, h, d, side, round(clean, 2))


def test_the_picture_is_the_one_the_layers_own_rules_say():
    """The light, a club's light, a game's wash and the copy that fades away are all made this way, and none of their
    colours is written twice: the painting takes whatever its layer's background is."""
    part, _ = _numbers()
    box, pic = _rule(CSS, BOX), _rule(CSS, PICTURE)
    assert "transform-origin: 0 0" in box and "transform-origin: 0 0" in pic
    assert "visibility: hidden" in box and "visibility: visible" in pic, "the small box paints nothing itself"
    assert "background: inherit" in pic and 'content: ""' in pic
    assert f"width: {part * 100:g}%; height: {part * 100:g}%" in pic and f"transform: scale(calc(1 / {part:g}))" in pic
    # Nothing else that is fixed behind the page is left out.
    behind = set()
    for f in sorted((WEB / "css").glob("*.css")):
        css = re.sub(r"/\*.*?\*/", "", f.read_text(encoding="utf-8"), flags=re.S)
        for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            if "position: fixed" in body and re.search(r"z-index:\s*-1\b", body):
                behind.update(s.strip() for s in sel.split(","))
    assert behind == {".ambient", ".amb-club", "#view-pbp.gp-on > .gp-wash", ".wf-copy"}, behind
    assert 'class="gp-wash" data-wash' in (WEB / "js" / "detail.js").read_text(encoding="utf-8")


NODE = r"""
const src = SRC;
let clock = 0, timers = [], on = {}, still = [];
const setTimeout = (fn, ms) => { timers.push({ at: clock + ms, fn, id: timers.length + 1 }); return timers.length; };
const clearTimeout = (id) => { timers = timers.map((t, i) => (i + 1 === id ? { ...t, off: true } : t)); };
const run = (ms) => { clock += ms; timers.filter((t) => !t.off && t.at <= clock).forEach((t) => { t.off = true; t.fn(); }); };
const seen = [];
const layer = (name) => ({ name, style: { set display(v) { seen.push(`${name} ${v}`); },
  removeProperty(p) { seen.push(`${name} back`); } } });
const layers = [layer("light"), layer("club")];
const window = { innerWidth: 390, addEventListener: (k, fn) => { (on[k] = on[k] || []).push(fn); } };
const document = { visibilityState: "visible", documentElement: {}, getElementById: () => null,
  body: { style: { backgroundPosition: "" }, get offsetWidth() { seen.push("laid out"); return 390; } },
  querySelectorAll: () => layers, addEventListener: (k, fn) => { (on[k] = on[k] || []).push(fn); } };
class MutationObserver { observe() {} }
const requestAnimationFrame = () => 1;
const whenStill = (key, fn) => { still.push(key); fn(); };
const wfLooks = () => ({});
let _wfLook = null, _wfFrame = 0;
eval(src);
wfWatch();
const fire = (k, e) => (on[k] || []).forEach((fn) => fn(e || {}));
const out = {};
const take = (name) => { out[name] = [seen.splice(0), document.body.style.backgroundPosition, still.splice(0)]; };
run(5000); take("opened");
fire("resize"); run(5000); take("same width");
window.innerWidth = 877; fire("resize"); run(300); window.innerWidth = 951; fire("resize"); run(600); take("still turning");
run(200); take("a new width");
document.visibilityState = "hidden"; fire("visibilitychange"); run(5000); take("away");
window.innerWidth = 390; fire("resize"); run(5000); take("closed while away");
document.visibilityState = "visible"; fire("visibilitychange"); run(5000); take("back");
fire("pageshow", { persisted: false }); run(5000); take("a fresh page");
fire("pageshow", { persisted: true }); run(5000); take("back by the arrow");
console.log(JSON.stringify(out));
"""


def _cut(name):
    """A function of washfade.js, whole."""
    at = JS.index(f"function {name}(")
    depth, i = 0, JS.index("{", at)
    while True:
        depth += {"{": 1, "}": -1}.get(JS[i], 0)
        i += 1
        if not depth:
            return JS[at:i]


def test_it_is_made_again_once_when_the_screen_has_changed_and_not_otherwise():
    consts = "\n".join(re.findall(r"^(?:const WF_SETTLE_MS|let _wfWide).*$", JS, flags=re.M)).replace("const ", "var ").replace("let ", "var ")
    src = consts + "\n" + "\n".join(_cut(n) for n in ("wfRepaint", "wfRepaintSoon", "wfWatch"))
    got = subprocess.run(["node", "-e", NODE.replace("SRC", json.dumps(src))], capture_output=True, text=True)
    assert got.returncode == 0, got.stderr[-600:]
    out = json.loads(got.stdout)
    made = ["light none", "club none", "laid out", "light back", "club back"]
    nothing = lambda k, at: out[k] == [[], at, []]                                         # noqa: E731
    assert nothing("opened", "") and nothing("same width", ""), "a page that only stands there is left alone"
    assert nothing("still turning", ""), "one width after another is one change, and it is not over"
    assert out["a new width"] == [made, "0px 0px", ["wf-repaint"]], out["a new width"]
    assert nothing("away", "0px 0px"), "nobody is looking"
    assert out["closed while away"][0] == [] and out["closed while away"][1] == "0px 0px", out["closed while away"]
    assert out["back"][:2] == [made, "0% 0%"], ("the body's own corner, written the other way", out["back"])
    assert nothing("a fresh page", "0% 0%")
    assert out["back by the arrow"][:2] == [made, "0px 0px"], out["back by the arrow"]


#: What the browser does with two pictures of the page: the furthest any dot is from its twin, and the mean.
COMPARE = """async ([a, b]) => { const px = async (s) => { const i = new Image(); i.src = 'data:image/png;base64,' + s; await i.decode();
  const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const g = c.getContext('2d'); g.drawImage(i, 0, 0);
  return g.getImageData(0, 0, i.width, i.height).data; };
  const p = await px(a), q = await px(b); let most = 0, sum = 0; for (let i = 0; i < p.length; i++) { const d = Math.abs(p[i] - q[i]);
  if (d > most) most = d; sum += d; } return [most, sum / p.length, p.length === q.length]; }"""
#: Only what is behind the page, and that layer the size of the screen, as it was painted before.
ONLY = "body *:not(.ambient):not(.amb-club) { visibility: hidden !important; } body::before { display: none !important; }"
WHOLE = (".ambient, .amb-club { width: auto !important; height: auto !important; transform: none !important; visibility: visible !important; }"
         " .ambient::before, .amb-club::before { display: none !important; }")
LOOKS = {"gold": "", "paper": "r.dataset.theme = 'light';",
         "team": "r.dataset.theme = 'dark'; r.classList.add('team-wash'); r.style.setProperty('--tw-1', '#0076B6'); r.style.setProperty('--tw-2', '#5a6a72');",
         "club": "r.classList.remove('team-wash'); document.querySelector('.shell').insertAdjacentHTML('afterbegin', '<div class=\"amb-club\" style=\"--amb-c:#FB4F14\"></div>');"}


def test_in_a_browser_the_picture_is_the_same_and_comes_back_after_the_phone_is_opened():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    srv, port = rendercheck._serve()
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            ctx = browser.new_context(viewport={"width": 393, "height": 660}, is_mobile=True, has_touch=True, service_workers="block",
                                      color_scheme="dark", bypass_csp=True)
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.add_init_script("try { ['qb-seen-intro', 'qb_intro_v1'].forEach((k) => localStorage.setItem(k, '1'));"
                                 " localStorage.setItem('qb.tour', 'done'); localStorage.setItem('ge-theme', 'dark'); } catch (e) {}")
            page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
            page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
            page.goto(f"http://127.0.0.1:{port}/index.html#recommended", wait_until="load")
            for _ in range(80):
                if page.evaluate("typeof _wfLook !== 'undefined' && !!_wfLook"):
                    break
                page.wait_for_timeout(100)
            box = page.evaluate("(() => { const e = document.querySelector('.ambient'), r = e.getBoundingClientRect(); return"
                                " [e.offsetWidth, e.offsetHeight, r.left, r.top, r.right, r.bottom, document.documentElement.scrollWidth - innerWidth]; })()")
            assert box[0] <= 66 and box[1] <= 110, (box, "the layer itself is a sixth of the screen")
            assert box[2] == 0 and box[3] == 0 and 393 < box[4] < 399 and 660 < box[5] < 668, (box, "and lies over all of it")
            assert box[6] <= 0, "nothing to scroll sideways"
            page.evaluate("window.lay = (css) => { let e = document.getElementById('t-lay'); if (!e) { e = document.createElement('style');"
                          " e.id = 't-lay'; document.head.appendChild(e); } e.textContent = css; }")
            for look, js in LOOKS.items():
                page.evaluate("(js) => { const r = document.documentElement; eval(js); }", js)
                page.wait_for_timeout(560)                   # the old look has faded
                page.evaluate("(css) => lay(css)", ONLY)
                small = page.screenshot()
                page.evaluate("(css) => lay(css)", ONLY + WHOLE)
                whole = page.screenshot()
                page.evaluate("lay('')")
                far = page.evaluate(COMPARE, [base64.b64encode(small).decode(), base64.b64encode(whole).decode()])
                assert far[2] and far[0] <= 4 and far[1] < 1, (look, far, "steps of 255, at the most and on average")
            # The phone is opened: the layer goes and comes back once, a moment later, and nothing on the page moves.
            page.evaluate("""() => { window.t = []; const n = document.querySelector('.ambient');
                new MutationObserver((l) => l.forEach(() => t.push(n.style.display))).observe(n, { attributes: true, attributeFilter: ['style'] }); }""")
            page.set_viewport_size({"width": 393, "height": 560})
            page.wait_for_timeout(1000)
            assert page.evaluate("[t.length, document.body.style.backgroundPosition]") == [0, ""], "only its height: Safari's bar"
            page.set_viewport_size({"width": 877, "height": 617})
            for _ in range(60):
                if page.evaluate("t.length > 0"):
                    break
                page.wait_for_timeout(100)
            after = page.evaluate("""() => [document.body.style.backgroundPosition, getComputedStyle(document.querySelector('.ambient')).display,
                document.querySelector('.ambient').offsetWidth, scrollY]""")
            assert after[0] == "0px 0px" and after[1] == "block" and after[2] == 146 and after[3] == 0, after
            page.wait_for_timeout(1200)
            assert page.evaluate("document.body.style.backgroundPosition") == "0px 0px", "once"
            assert not errors, errors[:2]
            browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as exc:                                    # noqa: BLE001
            import traceback
            fails += 1
            print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=4)
    print(f"\n{len(tests) - fails} tests passed." if not fails else f"\n{fails} failed.")
    sys.exit(1 if fails else 0)
