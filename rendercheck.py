#!/usr/bin/env python3
"""Does the site still LOOK like the renders — and if not, which part moved?

Ethan, 2026-08-18, with the four render images: "i really love the
graphics and layouts of these renders so i wanna follow that pixel for
pixel." Every screen in that pack shipped over the two days that followed
and `docs/RENDER_SPEC.md` writes down what each one is.

**Prose cannot fail.** The spec says the Prediction Markets page is a
two-column layout with a sticky detail panel, and the Fantasy Calendar is
three columns. Nothing stopped a refactor from making either of them one
column — the test suite would stay green, because no test knew. That is
the gap this closes: the spec's structural claims become measurements,
taken from a real browser at the widths the renders were drawn at.

    python3 rendercheck.py                 # 1280 and 390
    python3 rendercheck.py --width 1280
    python3 rendercheck.py --shots out/    # + screenshots and a contact sheet

THE THIRD VERDICT IS THE WHOLE DESIGN. A layout can be absent for two
completely different reasons, and a tool that confuses them is one nobody
runs twice:

    the layout was REMOVED        → DRIFT, someone should look
    the board has NO DATA today   → not a finding at all

The site already distinguishes these itself: a screen with nothing to show
draws `.empty-slate` or `.loading` rather than a broken half-layout. So a
screen whose structure is missing *and* whose honest-empty state is
showing reports `no data`, and the run says how many screens that was.

**And "no data" has to be provable, or it becomes the bug.** A nav click
that silently lands on the wrong screen would find someone else's empty
state and file a clean "no data" for a page never visited — the cry-wolf
failure inverted, and worse, because it reads as reassurance. Every screen
therefore names a `proof` element that exists whether or not the board has
anything on it. No proof, no verdict: that is a nav failure and says so.
Which matters, because a machine with no schedule cache — a laptop, this
container — can skip most of the pack. **Coverage is part of the result**:
the number that means something is how many screens were actually
MEASURED, and the honest place to run this is the droplet.

WRITING A CHECK ON AN EMPTY BOARD WRITES A CHECK ABOUT EMPTINESS. Both
of the first two false alarms this tool produced were mine, and both had
the same cause: the machine I authored them on had no data, so the number
I saw was the number I pinned.

    four stat tiles       counted 4 where one tab had data,
                          12 on a fed board with three
    one condition row     counted 1 where there were no alerts,
                          6 on a board with six

Neither was drift. Both were a check measuring today's data instead of
the design. The defences, in order of how much they help:

  * name the thing the claim is about (`.pm-tiles`, not every `.stats`
    on the page) rather than reaching for it positionally;
  * for anything that REPEATS, use `each` — the count is a fact about
    tonight, the one-per-row relationship is the design;
  * and read a `n == 1` on a repeating element as a smell, not a check.

WHAT IT DOES NOT DO. It does not diff pixels against the render images.
Those live in the chat of 2026-08-18; a cloud session cannot persist them,
which is why `RENDER_SPEC.md` exists as prose in the first place. `--shots`
writes a contact sheet with an empty slot beside each screen so the images
can be dropped in and compared by eye — the comparison stays Ethan's, the
structure is mine.

Read-only. It serves `web/` on a scratch port, drives Chromium, and writes
nothing except what `--shots` asks for.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"

#: Widths the render pack was drawn at: a desktop and a phone. Both, by
#: default — half the render notes are about what the phone stacks, and a
#: desktop-only check would have passed every one of them.
WIDTHS = (1280, 390)


# --- the spec, as measurements ----------------------------------------------
# Each screen: (name, [nav clicks], present-selector, [checks], widths)
#
#   name     what RENDER_SPEC.md calls it
#   url      the page to load. Defaults to index.html; the 404 and
#            maintenance screens are standalone pages with no shell and no
#            way in from the app, so they name their own.
#   clicks   selectors to click in order to reach it from a cold load
#   proof    an element that exists on this screen whether or not it has
#            data — the container, not the content. Its absence means the
#            nav went somewhere else, and no other verdict is trustworthy.
#   present  the element that proves the screen's LAYOUT mounted. Missing,
#            with proof present and an honest-empty state showing = "no
#            data" rather than drift.
#   checks   (id, sentence, selector, op, want, widths[, needs]) — the
#            sentence is what the spec claims, in the spec's own words
#            where it can be, and `widths` is which widths the claim
#            applies at. A three-column grid is not a claim about a phone,
#            so the width list lives on the CHECK rather than on the
#            screen.
#
#            `needs` is the optional precondition: a selector that must be
#            on the page for the claim to MEAN anything. The pricing cards
#            only render once subscriptions are switched on, and a check
#            that fails for that reason is reporting a business decision
#            as a design regression. With `needs` the claim stays written
#            down, reads as "off" rather than broken, and starts holding
#            by itself the day the feature turns on.
#
# `op` is one of:
#   n     count of matching elements
#   cols  number of grid tracks on the first match
#   pos   computed `position` of the first match
#   above the first match of `selector` sits above the first match of `want`
#   each  count(selector) == count(`want` selector), and both non-zero —
#         for a claim about a REPEATING element ("every row carries the
#         condition that fired it"). A fixed number cannot express that:
#         the count is however many rows there are today.
SCREENS = [
    ("Prediction Markets",
     ['[data-sport="intel"]'],
     "#intel-body",
     ".pm-layout",
     [("two-column", "left the market table, right a sticky detail panel",
       ".pm-layout", "cols", 2, (1280,)),
      ("sticky-detail", "the detail panel is sticky, not a second scroll",
       ".pm-detail", "pos", "sticky", (1280,)),
      ("chip-row", "category chip row above the table",
       ".pm-cats", "n", 1, (1280, 390)),
      # Scoped to the screen: `.stats` is the shared tile strip and every
      # board has one. Four is the render's count and they draw with
      # zeros on an empty feed, so this is a layout claim rather than a
      # data one — it holds on a machine that cannot reach Kalshi.
      # SCOPED TO THE BOARD'S OWN STRIP. `.stats` is shared, and this
      # page has three of them once it has data — board, flow, proof. The
      # first version counted `#intel-body .stats > *` and pinned 4,
      # because the machine it was written on had data for exactly one of
      # the three. Ethan's first fed run counted 12 and called it drift.
      ("four-tiles", "four stat tiles: tracked, priced, average gap, volume",
       ".pm-tiles > *", "n", 4, (1280, 390)),
      ("phone-stack", "phone: detail stacks ABOVE the table",
       ".pm-detail", "above", ".pm-layout > :first-child", (390,))],
     ),
    ("Fantasy Calendar",
     ['[data-sport="fantasy"]', '[data-subnav="fantasy"] [data-subtab="days"]'],
     '[data-subgroup="days"]',
     ".ffcal-layout",
     # TWO columns at 1280, and that was a MEASURED decision, not drift:
     # at 1280 the three-column grid left each calendar day 44.3px beside
     # the sidebar and the face overlapped the score by ten pixels — see
     # the @media (max-width: 1500px) comment in styles.css, September
     # 2026 board. The CSS was fixed and this claim was not, so the
     # instrument spent a run flagging the repair as the regression. The
     # three-column layout still exists; it needs the width it was drawn
     # for, and no standard sweep width is that wide, so the column claim
     # here is the two-column one a 1280 reader actually gets.
     [("two-column", "calendar+summary+cards / sticky panel (3-col needs >1500px)",
       ".ffcal-layout", "cols", 2, (1280,)),
      ("month-grid", "month grid card with dot/star day markers",
       ".ffcal-month", "n", 1, (1280, 390)),
      ("legend", "legend (Elite/Top/Good day)",
       ".ffcal-legend", "n", 1, (1280, 390))],
     ),
    ("Dashboard",
     [],
     "#view-recommended",
     ".qt-row",
     [("quick-tools", "Quick Tools row of four doors above the perf grid",
       ".qt-row", "cols", 4, (1280,)),
      ("perf-grid", "the performance grid it sits above",
       ".perf-grid", "n", 1, (1280, 390))],
     ),
    # 12 in the pack. The summary strip already existed as the My Bets
    # tiles; the render's dense table shipped as a Cards/Table switch over
    # the same rows.
    ("Bet Tracker",
     ['[data-sport="mybets"]'],
     "#mybets-body",
     ".mbc-views",
     [("view-switch", "Cards/Table view switch over the same filtered rows",
       ".mbc-views > *", "n", 2, (1280, 390)),
      ("filter-chips", "the filter chips above the rows",
       ".mbc-chips", "n", 1, (1280,))],
     ),
    # 14 in the pack. The render's per-row toggle and "Create New Alert"
    # never cross — this page is a digest of three feeds we already hold,
    # and a switch that turns nothing on is a lie you can click.
    ("Alerts Center",
     ['[data-view="alerts"]'],
     "#alerts-body",
     ".al-cats",
     [("filter-chips", "filter chips with counts over the rows",
       ".al-cats", "n", 1, (1280, 390)),
      # `each`, not a number. The claim is that EVERY row carries its
      # condition, and how many rows exist is a fact about today's feeds.
      # Pinned as 1 it passed on an empty board and failed on a real one
      # with six alerts — the check measuring the data instead of the
      # design.
      ("condition-rows", "every row carries the CONDITION that fired it",
       ".al-c", "each", ".al-row", (1280, 390))],
     ),
    # 8/9 in the pack. The compact dossier card opens statically; the
    # FULL profile is an upgrade that arrives when /api/players/fantasy
    # answers, so every claim about it is gated on `.ffd-full`. Against a
    # plain file server those read "not in force" rather than broken —
    # which is the truth: this screen needs the app server, not just the
    # web directory.
    ("Player Profile",
     ['[data-sport="fantasy"]', ".dl-row, .dk-row, [onclick*='openFfDossier']"],
     "#ffd-overlay",
     ".ffd-card",
     [("opens", "the dossier opens over the page",
       "#ffd-overlay.open", "n", 1, (1280, 390)),
      # Selectors read off the rendered profile, not guessed from a grep:
      # the hero is `.ffp-head` and the tiles are `.ffp-tile` inside
      # `.ffp-tiles`, each carrying its own `.ffp-rank`.
      ("hero", "photo left; name + pos · team · number",
       ".ffp-head", "n", 1, (1280,), ".ffd-full"),
      ("season-tiles", "season-stats card, each tile with a league rank",
       ".ffp-tile", "each", ".ffp-rank", (1280,), ".ffd-full"),
      ("projection", "the projection tile with its confidence dots",
       ".ffp-proj", "n", 1, (1280,), ".ffd-full"),
      ("overview-grid", "one scrolling overview grid, not a tab strip",
       ".ffp-grid", "n", 1, (1280,), ".ffd-full")],
     ),
    # 23 in the pack. A standalone page: it skips `.shell` deliberately —
    # there is no sidebar to reserve room for — so the check is that it
    # STAYS standalone as well as that it draws.
    ("404",
     [], "body", ".stub",
     [("no-shell", "it skips the shell — no sidebar to reserve",
       ".shell", "n", 0, (1280, 390)),
      ("wordmark", "the brand mark links home",
       ".stub-brand", "n", 1, (1280, 390)),
      ("quick-links", "quick links back into the board",
       ".stub-links a", "n", 4, (1280,)),
      ("one-cta", "one brand CTA, not a wall of choices",
       ".stub-cta", "n", 1, (1280, 390))],
     "404.html"),
    # 24 in the pack. It quotes no ETA — it says what is true and when to
    # go look at the machine — so it has a note the 404 does not.
    ("Maintenance",
     [], "body", ".stub",
     [("no-shell", "it skips the shell too",
       ".shell", "n", 0, (1280, 390)),
      ("wordmark", "the brand mark links home",
       ".stub-brand", "n", 1, (1280, 390)),
      ("one-cta", "one CTA back to the board",
       ".stub-cta", "n", 1, (1280, 390)),
      ("the-note", "the honest note: nothing settled is touched",
       ".stub-note", "n", 1, (1280, 390))],
     "maintenance.html"),
    # Reached through the account nav item rather than a sport chip — it
    # is not a board. The first cut clicked the My Bets chip, landed on a
    # different screen, found ITS empty state and filed a tidy "no data"
    # for a page it had never opened. That is the bug `proof` exists for,
    # and it was in this file before the file was an hour old.
    ("Sign-in & Pricing",
     ["#nav-acct"],
     "#account-body",
     ".acct-hero",
     [("hero", "wordmark + tagline hero over the sign-in card",
       ".acct-hero", "n", 1, (1280, 390)),
      # Subscriptions are not switched on yet (docs/BILLING.md), so the
      # slot shows a note instead of the cards. The claim is still the
      # claim; it is simply not in force.
      ("two-plans", "TWO cards, not three — there is one real plan",
       ".plan-grid > *", "n", 2, (1280,), ".plan-grid")],
     ),
]

#: The site's own two ways of saying "nothing to show here yet". A screen
#: whose layout is missing while one of these is on the page has no data;
#: it has not lost its layout.
EMPTY_MARKS = (".empty-slate", ".loading")


_JS = r"""
import { chromium } from 'playwright';
const PORT = process.argv[2];
const PLAN = JSON.parse(process.argv[3]);
const WIDTH = Number(process.argv[4]);
const SHOTS = process.argv[5] || "";
const EMPTY = JSON.parse(process.argv[6]);

// FINDING THE BROWSER IS PART OF THE CHECK — same lesson --sweep paid for.
// Playwright's default resolution wants a headless-shell build under its
// own versioned directory; this project's container puts Chromium
// somewhere else entirely. Each candidate is tried and the LAST failure
// is re-thrown, so the message names the path actually attempted.
// CONTAINER FLAGS, not superstition. Without --disable-dev-shm-usage
// Chromium puts its shared buffers in /dev/shm and dies with "Page
// crashed" on the first navigation when that fill; --no-sandbox is
// required where the process cannot create user namespaces, which is
// most containers. Both were paid for here: the run that produced this
// comment crashed on page one, twice in a row.
const ARGS = ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'];
// Long enough for the chart animations to finish before a screenshot —
// see the comment at the screenshot call.
const ANIM_SETTLE_MS = 900;
let b = null, lastErr = null;
for (const path of [process.env.CHROMIUM_PATH, '/opt/pw-browsers/chromium',
                    '/opt/pw-browsers/chromium-1194/chrome-linux/chrome', undefined]) {
  if (path === null) continue;
  try { b = await chromium.launch({ executablePath: path || undefined, args: ARGS }); break; }
  catch (e) { lastErr = e; }
}
if (!b) throw lastErr;

for (const s of PLAN) {
  const out = { name: s.name, width: WIDTH, nav: true, proof: false,
                present: false, empty: false, settled: true, checks: [],
                errs: [] };
  const p = await b.newPage({ viewport: { width: WIDTH, height: 1200 } });
  p.on('pageerror', e => out.errs.push(e.message.slice(0, 140)));
  try {
    // `domcontentloaded`, NOT `networkidle`. The real app handler serves
    // live endpoints the board polls on a timer, so the network never goes
    // idle and goto times out at 30s on a page that rendered fine in two.
    // The settle-wait below is what actually decides when to measure.
    await p.goto(`http://127.0.0.1:${PORT}/${s.url}`, { waitUntil: 'domcontentloaded' });
    await p.waitForTimeout(1200);
    for (const c of s.clicks) {
      const hit = await p.evaluate((sel) => {
        const e = document.querySelector(sel);
        if (!e) return false;
        e.click();
        return true;
      }, c);
      if (!hit) { out.nav = false; out.missing_nav = c; break; }
      await p.waitForTimeout(1400);
    }
    if (out.nav) {
      // WAIT FOR THE SCREEN TO SETTLE, do not sleep and hope. A fixed
      // pause raced under load — the suite running this alongside
      // everything else reported "Prediction Markets: layout gone" once,
      // on a page whose layout was fine and merely slower to arrive. A
      // check that fires at random is worse than no check, because the
      // first false alarm is what teaches you to skip the real one.
      //
      // Settled = the layout is up, or the screen has said it has nothing
      // to draw. Either answer is a real answer; only "neither, yet" is
      // worth waiting on.
      //
      // SCOPED TO THIS SCREEN, exactly like the measurement below. The
      // first version waited on a page-wide `document.querySelector` for
      // the empty marks, which resolved the moment ANY view in the shell
      // had an empty state — including one belonging to a different
      // screen still in the DOM. Under suite load that fired before this
      // screen had drawn, and the scoped measure then found neither a
      // layout nor an empty state and called it "layout gone". A waiter
      // that asks a wider question than the check it guards does not
      // guard it.
      try {
        await p.waitForFunction(([proof, present, empties]) => {
          const root = document.querySelector(proof);
          if (!root) return false;
          return !!document.querySelector(present)
            || empties.some((e) => root.querySelector(e));
        }, [s.proof, s.present, EMPTY], { timeout: 10000 });
      } catch (e) {
        // Neither arrived inside the window. That is NOT drift: a slow
        // machine and a deleted layout look identical from here, and
        // guessing between them is how a check earns its first false
        // alarm. It is measured anyway and reported as inconclusive.
        out.settled = false;
      }
      const m = await p.evaluate(([proof, present, checks, empties]) => {
        // The empty state has to be INSIDE this screen. Anywhere on the
        // page is not the same claim: the shell keeps other views in the
        // DOM, and one of them being empty says nothing about this one.
        const root = document.querySelector(proof);
        const r = { proof: !!root,
                    present: !!document.querySelector(present),
                    empty: !!root && empties.some((e) => root.querySelector(e)),
                    got: {} };
        for (const [id, , sel, op, want, needs] of checks) {
          if (needs && !document.querySelector(needs)) { r.got[id] = "|off"; continue; }
          const els = document.querySelectorAll(sel);
          const e = els[0];
          if (op === "n") r.got[id] = els.length;
          else if (!e) r.got[id] = null;
          else if (op === "cols") {
            const t = getComputedStyle(e).gridTemplateColumns;
            r.got[id] = t === "none" ? 0 : t.split(" ").length;
          } else if (op === "pos") r.got[id] = getComputedStyle(e).position;
          else if (op === "each") {
            // NOTHING TO REPEAT IS NOT A BROKEN REPEAT. The Alerts page
            // says so itself — "a quiet page means a quiet slate, not a
            // broken one" — and a check that called a quiet night a
            // regression is the exact cry-wolf failure the no-data
            // verdict exists to prevent. Zero rows is zero rows.
            const n = els.length, m = document.querySelectorAll(want).length;
            r.got[id] = m === 0 ? "|none"
                      : n === m ? "|each-ok"
                      : `${n} of ${m}`;
          }
          else if (op === "above") {
            const o = document.querySelector(want);
            r.got[id] = o ? (e.getBoundingClientRect().top
                             <= o.getBoundingClientRect().top) : null;
          }
        }
        return r;
      }, [s.proof, s.present, s.checks, EMPTY]);
      Object.assign(out, m);
      if (SHOTS) {
        // A CHART THAT IS STILL DRAWING IS NOT THE CHART. ECharts eases
        // its lines in over `animationDuration: 500` (visuals.js), and a
        // screenshot taken inside that window catches a line that stops
        // halfway across an empty plot. That picture cost real time
        // once: the price tape's data was verified correct while three
        // screenshots of it disagreed, and the disagreement was the
        // clock. Measured on the tape — 4 of 10 sampled points painted at
        // 80ms, 6 at 250ms, all 10 by 500ms. The contact sheet exists to
        // be compared against the renders by eye, so it waits.
        // ANIM_SETTLE_MS is pinned above visuals.js's duration by
        // tests/test_price_tape.py.
        await p.waitForTimeout(ANIM_SETTLE_MS);
        const f = `${SHOTS}/${s.slug}-${WIDTH}.png`;
        await p.screenshot({ path: f, fullPage: true });
        out.shot = f;
      }
    }
  } catch (e) {
    const msg = String(e);
    out.errs.push(msg.slice(0, 140));
    // A DEAD BROWSER IS NOT SITE DRIFT. Once Chromium crashes every
    // remaining screen fails identically with "browser has been closed",
    // and a report of twelve regressions from one infrastructure fault is
    // a report nobody can act on. Say what happened once and stop.
    if (/Page crashed|browser has been closed|Target page/.test(msg)) {
      out.crashed = true;
      console.log(JSON.stringify(out));
      try { await p.close(); } catch (e2) {}
      break;
    }
  }
  console.log(JSON.stringify(out));
  await p.close();
}
await b.close();
"""


def _slug(name: str) -> str:
    out = "".join(c if c.isalnum() else "-" for c in name.lower())
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-")


def _plan(width: int) -> list[dict]:
    """The screens that have anything to say at this width."""
    out = []
    for row in SCREENS:
        name, clicks, proof, present, checks = row[:5]
        url = row[5] if len(row) > 5 else "index.html"
        keep = [c for c in checks if width in c[5]]
        if not keep:
            continue
        out.append({"name": name, "slug": _slug(name), "clicks": clicks,
                    "url": url, "proof": proof, "present": present,
                    "checks": [[c[0], c[1], c[2], c[3], c[4],
                                c[6] if len(c) > 6 else ""] for c in keep]})
    return out


def _serve() -> tuple[ThreadingHTTPServer, int]:
    """A quiet server on whatever port the OS hands out.

    Port 0 rather than a fixed number, for the reason --sweep records: two
    runs at once, or one left half-finished, must not fail on "address
    already in use".
    """
    # THE REAL HANDLER, not a file server. Several render-spec screens are
    # not static: the Player Profile is an upgrade that arrives when
    # /api/players/fantasy answers, so against `python3 -m http.server`
    # every claim about it reads "not in force" forever — a check that can
    # never run is not a check. `launch.py --check`'s sweep already reuses
    # this handler for the same reason; production runs the identical one.
    #
    # It degrades rather than fails: if server.py cannot be imported (a
    # missing optional dependency, a half-installed checkout) the plain
    # file server still measures every static screen, and the API-gated
    # claims go back to reading "not in force" — which is then true.
    try:
        from server import Handler as _AppHandler

        class Handler(_AppHandler):
            def log_message(self, *a, **kw):
                pass
    except Exception:                                          # noqa: BLE001
        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *a, **kw):
                super().__init__(*a, directory=str(WEB), **kw)

            def log_message(self, *a, **kw):
                pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    srv.live_mode = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def _have_node() -> bool:
    try:
        r = subprocess.run(
            ["node", "-e", "import('playwright').then(()=>0,()=>process.exit(1))"],
            capture_output=True, cwd=str(ROOT), timeout=30)
        return r.returncode == 0
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return False


def run(width: int, port: int, shots: str = "") -> list[dict]:
    plan = _plan(width)
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False,
                                     dir=str(ROOT)) as fh:
        fh.write(_JS)
        script = fh.name
    try:
        proc = subprocess.run(
            ["node", script, str(port), json.dumps(plan), str(width),
             shots, json.dumps(list(EMPTY_MARKS))],
            cwd=str(ROOT), capture_output=True, text=True, timeout=300)
    finally:
        Path(script).unlink(missing_ok=True)
    rows = []
    for line in proc.stdout.splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    if not rows:
        # THE LAST LINE IS THE LEAST USEFUL ONE. A node crash dump ends
        # with its own version banner, so taking stderr's tail reports
        # "Node.js v22" and throws away the message above it.
        noise = ("at ", "^", "node:internal", "Node.js v", "triggerUncaught")
        said = [ln.strip() for ln in (proc.stderr or "").splitlines()
                if ln.strip() and not ln.strip().startswith(noise)]
        raise RuntimeError(said[0] if said else "no output on stderr either")
    return rows


def verdicts(rows: list[dict]) -> dict:
    """Fold the raw measurements into the three verdicts, per check."""
    spec = {row[0]: {c[0]: c for c in row[4]} for row in SCREENS}
    # `unreachable` IS NOT `drift`, and folding them together made this
    # harness lie in one direction. Drift means "we got to the screen and
    # the layout was not what the spec says". A nav miss means "we never
    # got there" — and on a machine with no fantasy build there is no
    # Calendar sub-tab and no draft row to click, so two screens are
    # unreachable for a reason that has nothing to do with their layout.
    # Reported apart, and counted, because coverage is part of a sweep's
    # result: a run that reached three screens and liked all three is not
    # the same finding as one that reached twenty-three.
    out = {"measured": 0, "nodata": 0, "off": 0, "slow": 0,
           "crashed": False, "drift": [], "unreachable": [], "lines": []}
    for r in rows:
        head = f"{r['name']} @ {r['width']}"
        if r.get("crashed"):
            # Infrastructure, not the site. Reported once, loudly, and
            # never as a claim about a layout.
            out["crashed"] = True
            out["lines"].append(
                ("crash", head, f"the BROWSER died here — {r['errs'][0]}. "
                                f"Nothing after this was measured."))
            continue
        if r.get("errs"):
            out["drift"].append(f"{head}: page error")
            out["lines"].append(("drift", head,
                                 f"the page threw — {r['errs'][0]}"))
        if not r.get("nav"):
            out["lines"].append(
                ("nav", head, f"no way in — {r.get('missing_nav')} is not on "
                              f"the page"))
            out["unreachable"].append(f"{head}: {r.get('missing_nav')}")
            continue
        if not r.get("settled") and not r.get("present"):
            # Slow machine or deleted layout — indistinguishable from
            # here, so say so rather than pick one.
            out["slow"] += 1
            out["lines"].append(
                ("slow", head, "the screen had drawn neither its layout nor "
                               "an empty state when the clock ran out — "
                               "inconclusive, not a finding"))
            continue
        if not r.get("proof"):
            # No verdict is trustworthy from here. The nav reported
            # success — every selector was found and clicked — and the
            # screen still is not the one on the page.
            out["drift"].append(f"{head}: wrong screen")
            out["lines"].append(
                ("drift", head, "the nav clicked through but this screen "
                                "never mounted — nothing below it can be "
                                "believed"))
            continue
        if not r.get("present"):
            if r.get("empty"):
                out["nodata"] += 1
                out["lines"].append(
                    ("nodata", head, "no data on this board — the screen is "
                                     "drawing its honest empty state"))
            else:
                out["drift"].append(f"{head}: layout gone")
                out["lines"].append(
                    ("drift", head, "the layout is gone, and nothing says the "
                                    "board is empty"))
            continue
        out["measured"] += 1
        for cid, got in (r.get("got") or {}).items():
            c = spec[r["name"]][cid]
            say, sel, op, want = c[1], c[2], c[3], c[4]
            if got == "|off":
                out["off"] += 1
                out["lines"].append(
                    ("off", head, f"{say} — not in force yet "
                                  f"({c[6]} is not on the page)"))
                continue
            if op == "each" and got == "|none":
                out["nodata"] += 1
                out["lines"].append(
                    ("nodata", head, f"{say} — nothing on this board to "
                                     f"repeat over ({want} is empty)"))
                continue
            if op == "each":
                ok = got == "|each-ok"
                got = "one per row" if ok else got
                want = "one per row"
            else:
                ok = (got == want) if op != "above" else (got is True)
            out["lines"].append(
                ("ok" if ok else "drift", head,
                 f"{say} — {sel} {op}={got}" + ("" if ok else f", want {want}")))
            if not ok:
                out["drift"].append(f"{head}: {cid}")
    return out


CONTACT_HEAD = """<!doctype html><meta charset="utf-8">
<title>Qellys — render contact sheet</title>
<style>
 body{background:#0b0b12;color:#e8e8f0;font:14px/1.5 system-ui,sans-serif;margin:0;padding:24px}
 h1{font-size:20px;margin:0 0 4px} p.sub{color:#a0a0b8;margin:0 0 24px}
 .pair{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:0 0 32px}
 .pair h2{grid-column:1/-1;font-size:15px;margin:0;color:#c4b5fd}
 figure{margin:0} figcaption{color:#a0a0b8;font-size:12px;margin:0 0 6px}
 img{max-width:100%;border:1px solid #2a2a3a;border-radius:8px;display:block}
 .slot{border:1px dashed #3a3a52;border-radius:8px;min-height:220px;
       display:grid;place-items:center;color:#6b6b85;font-size:12px;
       text-align:center;padding:16px}
</style>
<h1>Render contact sheet</h1>
<p class="sub">Left: what the site draws now. Right: drop the matching
render image in beside it. Nothing here is a diff — the comparison is
yours; the structure checks are in <code>rendercheck.py</code>.</p>
"""


def contact_sheet(rows: list[dict], out_dir: Path) -> Path:
    """One page, each screen beside an empty slot for its render image.

    Deliberately NOT a pixel diff. The render images live in a chat, not
    in the repo, so the honest tool is one that puts our screen next to
    where theirs goes and lets a person look.
    """
    parts, found = [CONTACT_HEAD], 0
    for r in rows:
        if not r.get("shot"):
            continue
        rel = Path(r["shot"]).name
        # The render image, if it has been dropped in. Named for the
        # screenshot beside it so there is nothing to configure: run once,
        # read the filename off the empty slot, save the render under it,
        # run again and the pair is there.
        want = f"render-{Path(rel).stem}.png"
        theirs = (f'<img src="{want}" alt="the render for {r["name"]}">'
                  if (out_dir / want).exists() else
                  f'<div class="slot">drop the render image here and name it'
                  f'<br><code>{want}</code></div>')
        found += (out_dir / want).exists()
        parts.append(
            f'<div class="pair"><h2>{r["name"]} — {r["width"]}px</h2>'
            f'<figure><figcaption>ours</figcaption>'
            f'<img src="{rel}" alt="{r["name"]} at {r["width"]}px"></figure>'
            f'<figure><figcaption>the render</figcaption>{theirs}</figure>'
            f'</div>')
    path = out_dir / "contact.html"
    path.write_text("".join(parts), encoding="utf-8")
    contact_sheet.found = found
    return path


# --- the December audit's sweep: every page, every shape ----------------------
# docs/QELLYS_FULL_AUDIT_PROMPT.md section 2. The spec check above asks whether a
# layout is still the one the renders drew; this asks whether any page breaks on
# any device the site meets: run with --sweep OUTDIR. Devices are emulated, not
# just sized (touch, mobile viewport, the installed app's safe areas), in both
# themes, signed out and as a member, with reduced motion where asked. Each page
# is measured where a person would notice: a page wider than the screen, a
# control too small for a thumb, text cut off, a table that escapes its box, an
# image that failed, the tab bar over the last of the page, layout shift as data
# lands, and every error the page threw. Read-only; writes only OUTDIR.
#
# Chromium only here: this container may not install WebKit (the Playwright it
# has must keep its own Chromium), so the WebKit pass runs where it can be
# installed (.github/workflows/nightly.yml's webkit job, `--engine webkit`).

#: name: (width, height, touch, scale, safe-area insets, query)
SWEEP_DEVICES = {
    "phone-320": (320, 568, True, 2, None, ""),
    "phone-360": (360, 740, True, 3, None, ""),
    "phone-375": (375, 667, True, 2, None, ""),
    "phone-390": (390, 844, True, 3, None, ""),
    "phone-393": (393, 852, True, 3, None, ""),
    "phone-414": (414, 896, True, 2, None, ""),
    "phone-430": (430, 932, True, 3, None, ""),
    "land-568": (568, 320, True, 2, None, ""),
    "land-667": (667, 375, True, 2, None, ""),
    "land-844": (844, 390, True, 3, None, ""),
    "land-932": (932, 430, True, 3, None, ""),
    "tab-768": (768, 1024, True, 2, None, ""),
    "tab-1024-wide": (1024, 768, True, 2, None, ""),
    "tab-820": (820, 1180, True, 2, None, ""),
    "tab-1180-wide": (1180, 820, True, 2, None, ""),
    "tab-1024": (1024, 1366, True, 2, None, ""),
    "tab-1366-wide": (1366, 1024, True, 2, None, ""),
    "desk-1280": (1280, 800, False, 1, None, ""),
    "desk-1440": (1440, 900, False, 1, None, ""),
    "desk-1920": (1920, 1080, False, 1, None, ""),
    "desk-2560": (2560, 1440, False, 1, None, ""),
    # 200% PAGE ZOOM on a desktop (the brief's "200% text zoom", its page-zoom half): the page laid out at half the width
    # in CSS pixels and twice the density, the way a desktop browser zooms; a mouse, not a finger (9 December 2026).
    "desk-zoom-1280": (640, 400, False, 2, None, ""),
    "desk-zoom-1440": (720, 450, False, 2, None, ""),
    "desk-zoom-1920": (960, 540, False, 2, None, ""),
    # The installed app (standalone, the iPhone's notch and home bar), upright and on its side.
    "app-390": (390, 844, True, 3, {"top": 59, "left": 0, "bottom": 34, "right": 0}, "app=ios&"),
    "app-land-844": (844, 390, True, 3, {"top": 0, "left": 59, "bottom": 21, "right": 59}, "app=ios&"),
}

#: name: (query, hash, selectors clicked in order once the view settles). A hash's {game}, {team} and {player} are
#: filled from the --data folder's board for the route's league (`_fill`): its first game, that game's home club,
#: and its first pick's player, as the app writes them (app.js gameId, slugify).
SWEEP_ROUTES = {
    "home": ("", "", ()),
    "nba-board": ("sport=nba", "recommended", ()),
    "nba-most-likely": ("sport=nba", "likely", ()),
    "nba-report-picks": ("sport=nba", "reportpicks", ()),
    "nba-best-parlays": ("sport=nba", "bestparlays", ()),
    "nba-long-shots": ("sport=nba", "longshots", ()),
    "nba-potd": ("sport=nba", "potd", ()),
    "nba-live": ("sport=nba", "live", ()),
    "nba-sim-games": ("sport=nba", "sim", ()),
    "nba-tonight": ("sport=nba", "tonight", ()),
    "nba-edge": ("sport=nba", "edge", ()),
    "nba-sim-game": ("sport=nba", "sim", ("a.sgl-card",)),
    "nba-game": ("sport=nba", "game/{game}", ()),
    "nba-team": ("sport=nba", "team/nba/{team}", ()),
    "nba-player": ("sport=nba", "player/nba/{player}", ()),
    "nhl-board": ("sport=nhl", "recommended", ()),
    "nhl-most-likely": ("sport=nhl", "likely", ()),
    "nhl-game": ("sport=nhl", "game/{game}", ()),
    "nhl-sim-game": ("sport=nhl", "sim", ("a.sgl-card",)),
    "nfl-board": ("sport=nfl", "recommended", ()),
    "nfl-game": ("sport=nfl", "game/{game}", ()),
    "nfl-player": ("sport=nfl", "player/nfl/{player}", ()),
    "nfl-sim-game": ("sport=nfl", "sim", ("a.sgl-card",)),
    "record-overview": ("", "record", ('[data-subtab="receipts"]',)),
    "record-reports": ("", "record", ('[data-subtab="reports"]',)),
    "record-parlays": ("", "record", ('[data-subtab="parlays"]',)),
    "record-picks": ("", "record", ('[data-subtab="picks"]',)),
    "record-sims": ("", "record", ('[data-subtab="sims"]',)),
    "record-more": ("", "record", ('[data-subtab="more"]',)),
    "my-bets": ("", "mybets", ()),
    "slip": ("sport=nba", "recommended", ('.tp-add, [data-add-bet], .betit',)),
    "account": ("", "account", ()),
    "sign-up": ("", "signup", ()),
    "reset": ("", "reset", ()),
    "more-sheet": ("sport=nba", "recommended", ("#menu-toggle",)),
    "owner-desk": ("", "owner", ()),
    "simple": ("mode=simple&sport=nba", "", ()),
}

SWEEP_INIT = r"""(() => {
  try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem('qb_intro_v1', '1');
        localStorage.setItem('qb.tour', 'done'); } catch (e) {}
  window.__cls = 0;
  try { new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; })
          .observe({type: 'layout-shift', buffered: true}); } catch (e) {}
})();"""

SWEEP_JS = r"""(touch) => {
  const de = document.documentElement, vw = de.clientWidth, vh = innerHeight;
  const vis = (el) => el.checkVisibility ? el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}) : true;
  const tag = (el) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
    [...el.classList].slice(0, 2).map((c) => '.' + c).join('');
  const path = (el) => { const p = []; for (let e = el; e && e !== document.body && p.length < 3; e = e.parentElement) p.unshift(tag(e));
    return p.join(' > '); };
  const clips = (el) => { for (let e = el.parentElement; e && e !== document.body && e !== de; e = e.parentElement) {
    const s = getComputedStyle(e); if (s.overflowX !== 'visible' || s.position === 'fixed') return true; } return false; };
  const out = {overflow: 0, wide: [], small: [], clipped: [], tables: [], images: [], cls: Math.round((window.__cls || 0) * 1000) / 1000,
               view: (window.state && state.view) || '', walled: document.body.classList.contains('walled')};
  out.overflow = Math.max(de.scrollWidth, document.body.scrollWidth) - vw;
  const all = [...document.body.querySelectorAll('*')];
  if (out.overflow > 1) for (const el of all) {
    if (out.wide.length >= 6) break;
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
    if (r.right > vw + 1 && !clips(el) && vis(el)) out.wide.push(path(el) + ' → ' + Math.round(r.right));
  }
  if (touch) {
    const seen = new Map();
    // THE TARGET A FINGER GETS: a control drawn small can reach past its box (an invisible pseudo-element), and one
    // drawn big can be covered. Four probes 21 px out from its middle must all land on it. One below the fold is
    // brought to the middle of the screen first (instantly, and put back after), so its reach is measured, not guessed.
    const reaches = (el) => { const q = el.getBoundingClientRect(), cx = q.left + q.width / 2, cy = q.top + q.height / 2;
      const probes = [[cx - 21, cy], [cx + 21, cy], [cx, cy - 21], [cx, cy + 21]];
      return probes.every(([x, y]) => x >= 0 && y >= 0 && x < innerWidth && y < innerHeight)
        && probes.every(([x, y]) => { const hit = document.elementFromPoint(x, y); return hit && el.contains(hit); }); };
    const scrolled = new Map(), sx = scrollX, sy = scrollY;
    const brought = (el) => { for (let e = el.parentElement; e && e !== de; e = e.parentElement)
        if (!scrolled.has(e) && (e.scrollTop || e.scrollLeft || e.scrollHeight > e.clientHeight || e.scrollWidth > e.clientWidth)) scrolled.set(e, [e.scrollLeft, e.scrollTop]);
      el.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'}); return reaches(el); };
    for (const el of document.querySelectorAll('a[href], button, [role="button"], [role="tab"], input:not([type="hidden"]), select, summary')) {
      if (!vis(el)) continue;
      const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
      if (r.width >= 44 && r.height >= 44) continue;
      if (reaches(el) || brought(el)) continue;
      const s = getComputedStyle(el);
      if (el.tagName === 'A' && s.display === 'inline') {
        const host = el.parentElement; if (host && (host.textContent || '').trim().length > (el.textContent || '').trim().length + 12) continue;
      }
      if (el.disabled || s.pointerEvents === 'none') continue;
      const k = path(el); const was = seen.get(k);
      if (!was) seen.set(k, {path: k, n: 1, w: Math.round(r.width), h: Math.round(r.height), text: (el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 24)});
      else { was.n += 1; was.w = Math.min(was.w, Math.round(r.width)); was.h = Math.min(was.h, Math.round(r.height)); }
    }
    for (const [e, [l, t]] of scrolled) e.scrollTo({left: l, top: t, behavior: 'instant'});
    scrollTo({left: sx, top: sy, behavior: 'instant'});
    out.small = [...seen.values()].sort((a, b) => b.n - a.n).slice(0, 25);
  }
  for (const el of all) {
    if (out.clipped.length >= 10) break;
    if (el.children.length || !(el.textContent || '').trim()) continue;
    const s = getComputedStyle(el);
    if (el.clientWidth <= 2 || el.clientHeight <= 2 || (s.clip && s.clip !== 'auto') || s.clipPath.startsWith('inset(50%')) continue;
    if ((s.overflowX === 'hidden' || s.overflowX === 'clip') && s.textOverflow !== 'ellipsis' && el.scrollWidth > el.clientWidth + 2 && vis(el))
      out.clipped.push(path(el) + ' "' + el.textContent.trim().slice(0, 30) + '"');
    // Cut at the foot: a box of fixed height whose own text runs past it (9 December 2026, for 200% text). A line
    // clamp folds on purpose and ends in its own ellipsis.
    else if ((s.overflowY === 'hidden' || s.overflowY === 'clip') && (s.webkitLineClamp || 'none') === 'none'
             && el.scrollHeight > el.clientHeight + 2 && vis(el))
      out.clipped.push(path(el) + ' (foot) "' + el.textContent.trim().slice(0, 30) + '"');
  }
  for (const t of document.querySelectorAll('table')) {
    if (!vis(t)) continue; const r = t.getBoundingClientRect();
    if (r.right > vw + 1 && !clips(t)) out.tables.push(path(t));
  }
  for (const im of document.images) {
    if (im.complete && im.naturalWidth === 0 && im.getAttribute('src') && vis(im)) out.images.push(im.getAttribute('src').slice(0, 80));
  }
  // LEAKS (docs/DESIGN_QUEUE.md's two rules): a colour emoji in the page's text or in a ::before or ::after's content
  // (Night Form draws its marks; it never prints an emoji), markup printed as text (an icon handed to escapeHtml), and
  // a value that never arrived ("undefined", "NaN", "[object Object]"). Text nodes AND the pseudo-elements: walking the
  // text alone is how 758 leaks once rendered through a sweep that came back clean.
  const EMOJI = /\p{Emoji_Presentation}|\p{Extended_Pictographic}️/u;
  // THE SPORT LOGOS ARE ILLUSTRATION, as tests/test_icons.py rules ("the sport logos and the large empty-state
  // glyphs are illustration, not status marks"): set aside, with anything inside an empty state's picture.
  const LOGOS = /[\u{1F3C8}\u26BE\u{1F3C0}\u{1F3D2}\u{1F94A}\u{1F3C6}\u{1F4C8}\u{1FA99}\u{1F916}]\uFE0F?/gu;
  const marks = (t) => t.replace(LOGOS, '');
  const MARKUP = /<\/?(svg|span|div|path|b|i|a|br|em|strong|small|img)\b[^>]*>|&(amp|lt|gt|quot|nbsp|#\d+);/i;
  // A sign or a multiplier before it is still nothing arrived ("+NaN% EV" on a game's Edge picks, 9 December 2026).
  const VOID = /(^|[\s(:$+\-−×\/])(undefined|NaN|\[object Object\]|Infinity)($|[\s),.%x×])/;
  out.leaks = [];
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = tw.nextNode(); n && out.leaks.length < 12; n = tw.nextNode()) {
    const t = n.nodeValue, el = n.parentElement;
    if (!t || !t.trim() || !el || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEXTAREA', 'TEMPLATE'].includes(el.tagName)) continue;
    if (el.closest('.crash-note')) continue;        // the page's own apology quoting its error, already an error above
    const kind = EMOJI.test(marks(t)) && !el.closest('.es-icon') ? 'emoji' : MARKUP.test(t) ? 'markup' : VOID.test(t) ? 'void' : '';
    if (kind && vis(el)) out.leaks.push(`${kind} ${path(el)} "${t.trim().slice(0, 40)}"`);
  }
  for (const el of all) {
    if (out.leaks.length >= 12) break;
    for (const ps of ['::before', '::after']) {
      const c = getComputedStyle(el, ps).content;
      if (c && c !== 'none' && c !== 'normal' && EMOJI.test(marks(c)) && vis(el)) out.leaks.push(`emoji ${path(el)}${ps} ${c.slice(0, 24)}`);
    }
  }
  // FAINT MARKS (the brief's "light-theme asset errors"): an icon or a picture so close to the colour of the ground
  // under it that it vanishes, as a white mark made for the dark theme does on paper. WCAG's ratio between the mark's
  // paint and the first solid ground behind it (an inline icon's fills and strokes, a masked icon's paint, a picture's
  // own pixels); under 1.5 nobody sees it. A mark over a picture or a gradient is not judged. Colours go through a
  // canvas, so oklch(), color-mix() and every other way the stylesheet writes one come out as sRGB.
  const cv = document.createElement('canvas'); cv.width = cv.height = 1;
  const cx = cv.getContext('2d', {willReadFrequently: true}), memo = new Map();
  const rgba = (s) => {
    if (!s || s === 'none' || s === 'transparent') return [0, 0, 0, 0];
    if (memo.has(s)) return memo.get(s);
    cx.fillStyle = 'rgb(1, 2, 3)'; cx.fillStyle = s;
    let v = null;
    if (cx.fillStyle !== '#010203' || /^rgb\(\s*1,\s*2,\s*3\s*\)$/.test(s)) {
      cx.clearRect(0, 0, 1, 1); cx.fillRect(0, 0, 1, 1); const d = cx.getImageData(0, 0, 1, 1).data;
      v = [d[0], d[1], d[2], d[3] / 255];
    }
    memo.set(s, v); return v;
  };
  const over = (a, b) => [0, 1, 2].map((i) => a[i] * a[3] + b[i] * (1 - a[3])).concat([1]);
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const ground = (el) => {
    const tints = [];
    for (let e = el; e; e = e.parentElement) {
      const s = getComputedStyle(e);
      if (s.backgroundImage && s.backgroundImage !== 'none') return null;
      const c = rgba(s.backgroundColor);
      if (c && c[3] > 0.01) { if (c[3] >= 0.99) return tints.reduceRight((g, t) => over(t, g), c); tints.push(c); }
    }
    return tints.reduceRight((g, t) => over(t, g), [255, 255, 255, 1]);
  };
  const fade = (el) => { let o = 1; for (let e = el; e && e !== document.body; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity) || 0; return o; };
  const sized = (el) => { const r = el.getBoundingClientRect(); return r.width >= 8 && r.height >= 8; };
  out.faint = [];
  const faint = (el, why) => { if (out.faint.length < 10) out.faint.push(`${path(el)} ${why}`); };
  for (const svg of document.querySelectorAll('svg')) {
    if (out.faint.length >= 10) break;
    if (svg.parentElement && svg.parentElement.closest('svg') || !sized(svg) || !vis(svg)) continue;
    const g = ground(svg.parentElement); if (!g) continue;
    const o = fade(svg), inks = [];
    for (const sh of svg.querySelectorAll('path, circle, rect, ellipse, line, polyline, polygon, text, use')) {
      const s = getComputedStyle(sh);
      if (s.display === 'none' || s.visibility === 'hidden') continue;
      for (const [k, ko] of [['fill', 'fillOpacity'], ['stroke', 'strokeOpacity']]) {
        const v = s[k]; if (!v || v === 'none' || v.startsWith('url(')) continue;
        if (k === 'stroke' && !(parseFloat(s.strokeWidth) > 0)) continue;
        const c = rgba(v); if (c) inks.push([c[0], c[1], c[2], c[3] * o * (parseFloat(s.opacity) || 0) * (parseFloat(s[ko]) || 0)]);
      }
    }
    const best = Math.max(0, ...inks.map((c) => ratio(over(c, g), g)));
    if (inks.length && best < 1.5) faint(svg, `icon ${best.toFixed(2)}:1`);
  }
  for (const el of all) {
    if (out.faint.length >= 10) break;
    // AN ICON drawn through a mask (its paint is its background colour): a picture for a mask, icon-sized. A container
    // faded at its edge by a gradient mask is not a mark.
    const s = getComputedStyle(el), m = s.maskImage || s.webkitMaskImage, q = el.getBoundingClientRect();
    if (!m || !m.includes('url(') || q.width > 96 || q.height > 96 || !sized(el) || !vis(el)) continue;
    const g = ground(el.parentElement), c = rgba(s.backgroundColor); if (!g || !c || c[3] === 0) continue;
    const r = ratio(over([c[0], c[1], c[2], c[3] * fade(el)], g), g);
    if (r < 1.5) faint(el, `masked icon ${r.toFixed(2)}:1`);
  }
  const pc = document.createElement('canvas'); pc.width = pc.height = 32;
  const px = pc.getContext('2d', {willReadFrequently: true});
  for (const im of document.images) {
    if (out.faint.length >= 10) break;
    if (!im.complete || !im.naturalWidth || !sized(im) || !vis(im)) continue;
    const g = ground(im.parentElement); if (!g) continue;
    let d;
    try { px.clearRect(0, 0, 32, 32); px.drawImage(im, 0, 0, 32, 32); d = px.getImageData(0, 0, 32, 32).data; } catch (e) { continue; }
    let solid = 0, near = 0;
    const o = fade(im);
    for (let i = 0; i < d.length; i += 4) {
      if (d[i + 3] < 128) continue;
      solid += 1;
      if (ratio(over([d[i], d[i + 1], d[i + 2], (d[i + 3] / 255) * o], g), g) < 1.5) near += 1;
    }
    if (solid >= 20 && near / solid >= 0.9) faint(im, `picture ${Math.round(100 * near / solid)}% of it the ground's colour (${(im.getAttribute('src') || '').slice(0, 50)})`);
  }
  // DRIFT (the brief's "spacing, radius, type and button styles drifting between pages"): each control, heading and
  // boxed surface at rest by its classes and how it is drawn, its colour aside; and the page's side margins.
  // sweep_drift() sets the pages side by side: one class drawn two ways is drift. A control in its selected state
  // (active, on, aria-pressed and the like) is drawn apart on purpose, so it is left out.
  const SELECTED = '.active, .on, .selected, .current, [aria-pressed="true"], [aria-selected="true"], [aria-checked="true"], [aria-current]:not([aria-current="false"])';
  const kind = (el) => el.matches(SELECTED) ? '' : el.tagName.toLowerCase() + [...el.classList].sort().map((c) => '.' + c).join('');
  const fam = (s) => s.fontFamily.split(',')[0].replace(/["']/g, '').trim();
  const drawn = {control: {}, heading: {}, surface: {}};
  const note = (m, k, v) => { if (k) (m[k] = m[k] || {})[v] = 1; };
  for (const el of document.querySelectorAll('button, a.btn, [role="button"], [role="tab"], input[type="submit"], .chip')) {
    if (Object.keys(drawn.control).length >= 120 || !vis(el)) continue;
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
    const s = getComputedStyle(el);
    note(drawn.control, kind(el), [fam(s), s.fontSize, s.fontWeight, s.textTransform, s.letterSpacing, s.borderTopLeftRadius,
                                   s.paddingTop, s.paddingLeft].join(' '));
  }
  for (const el of document.querySelectorAll('h1, h2, h3, h4, .section-title')) {
    if (!vis(el)) continue; const s = getComputedStyle(el);
    note(drawn.heading, kind(el), [fam(s), s.fontSize, s.fontWeight, s.textTransform, s.letterSpacing].join(' '));
  }
  for (const el of document.querySelectorAll('.card, .tile, .metric, .panel, section, article')) {
    if (Object.keys(drawn.surface).length >= 80 || !vis(el)) continue;
    const s = getComputedStyle(el), r = el.getBoundingClientRect(), rr = parseFloat(s.borderTopLeftRadius) || 0;
    if (r.width < 24 || r.height < 24 || rr >= r.height / 2 - 1) continue;
    if (!((rgba(s.backgroundColor) || [0, 0, 0, 0])[3] > 0 || parseFloat(s.borderTopWidth) > 0 || s.boxShadow !== 'none')) continue;
    note(drawn.surface, kind(el), `radius ${s.borderTopLeftRadius}`);
  }
  out.drawn = Object.fromEntries(Object.entries(drawn).map(([k, m]) => [k, Object.fromEntries(Object.entries(m).map(([c, v]) => [c, Object.keys(v)]))]));
  const view = document.querySelector('.view.active') || document.querySelector('main') || document.body;
  let gl = Infinity, gr = Infinity;
  for (const el of view.querySelectorAll('h1, h2, h3, p, .card, .section-title, table')) {
    const r = el.getBoundingClientRect(); if (r.width < 40 || r.height < 1 || r.width > vw * 0.98 || !vis(el)) continue;
    gl = Math.min(gl, r.left); gr = Math.min(gr, vw - r.right);
  }
  out.gutter = Number.isFinite(gl) ? [Math.round(gl), Math.round(gr)] : null;
  return out;
}"""

#: At the foot of the page: does the tab bar (or anything held at the bottom) cover the last of the content?
SWEEP_FOOT = r"""async () => {
  // INSTANTLY: the site scrolls smoothly (scroll-behavior), and a measure taken mid-glide reads the last of the page
  // under the bar when it is about to clear it.
  const ends = () => { window.scrollTo({top: document.documentElement.scrollHeight, behavior: 'instant'});
    for (const el of document.querySelectorAll('.view.active, .view.active *, main, main *, #more-sheet, #more-sheet *')) {
      const s = getComputedStyle(el);
      if ((s.overflowY === 'auto' || s.overflowY === 'scroll') && el.scrollHeight > el.clientHeight + 1)
        el.scrollTo({top: el.scrollHeight, behavior: 'instant'});
    } };
  ends();
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  ends();
  await new Promise((r) => setTimeout(r, 250));
  const vh = innerHeight;
  const held = [...document.body.querySelectorAll('*')].filter((el) => {
    const s = getComputedStyle(el); if (s.position !== 'fixed' || s.visibility === 'hidden' || s.display === 'none') return false;
    const r = el.getBoundingClientRect(); return r.height > 20 && r.height < vh / 3 && r.bottom >= vh - 2 && r.width > innerWidth / 2;
  });
  if (!held.length) return {foot: ''};
  const top = Math.min(...held.map((el) => el.getBoundingClientRect().top));
  // An open sheet is the page a reader is on; the view under it cannot be scrolled.
  const view = document.querySelector('body.more-open #more-sheet') || document.querySelector('.view.active')
    || document.querySelector('main') || document.body;
  const vis = (el) => el.checkVisibility ? el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}) : true;
  const items = [...view.querySelectorAll('a[href], button, p, li, td, h2, h3')].filter((el) => {
    const r = el.getBoundingClientRect();
    return r.height > 0 && r.width > 0 && r.top < vh && !held.some((h) => h.contains(el)) && vis(el);
  });
  if (!items.length) return {foot: ''};
  const last = items.reduce((a, b) => (b.getBoundingClientRect().bottom > a.getBoundingClientRect().bottom ? b : a));
  const r = last.getBoundingClientRect(), lb = r.bottom;
  if (lb <= top + 2) return {foot: ''};
  // UNDER IT, NOT BESIDE IT: a sheet drawn over the bar (the More sheet) holds its last row above the bar's top and
  // still in reach. Asked at the row's middle, in the strip below the bar's top: the row itself answers, or the bar.
  const x = Math.min(innerWidth - 1, Math.max(0, r.left + r.width / 2)), y = Math.min(vh - 1, (Math.max(r.top, top) + lb) / 2);
  const hit = document.elementFromPoint(x, y);
  if (hit && last.contains(hit)) return {foot: ''};
  return {foot: `${last.tagName.toLowerCase()} ends ${Math.round(lb - top)}px under the bar`};
}"""

#: THE KEYBOARD (the brief's "invisible focus states and keyboard traps"). Before the first key: every element a key can
#: reach, with how it looks unfocused (its own paint, its ::before and ::after, its parent's), kept by element. Then
#: Tab, one key at a time (`_keys`): the focused element must look different from its unfocused self (a ring, a
#: shadow, a fill, an underline), must be something a reader can see, and Tab must move on. Transitions are finished
#: before each look, so a ring that fades in is read at its end.
SWEEP_KEYS_PREP = r"""() => {
  const look = (el) => {
    const p = (s) => [s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 1 ? `${s.outlineStyle} ${s.outlineWidth} ${s.outlineColor} ${s.outlineOffset}` : '-',
      s.boxShadow, s.backgroundColor, s.backgroundImage, s.borderTopColor, s.borderBottomColor, s.borderLeftColor,
      s.borderBottomWidth, s.color, s.textDecorationLine, s.textDecorationColor, s.filter, s.opacity, s.transform].join('|');
    const pe = (ps) => { const s = getComputedStyle(el, ps); return s.content && s.content !== 'none' ? p(s) : ''; };
    return [p(getComputedStyle(el)), pe('::before'), pe('::after'), el.parentElement ? p(getComputedStyle(el.parentElement)) : ''].join('#');
  };
  window.__qbLook = look;
  // INSTANTLY: the site scrolls smoothly, and a control read mid-glide would read as off the screen when the browser
  // is on its way to it (the foot check's lesson). Inline, so it beats the stylesheet.
  document.documentElement.style.scrollBehavior = 'auto'; document.body.style.scrollBehavior = 'auto';
  // UNFOCUSED FIRST: a page that focuses its own field as it opens (the sign-in, the reset) would have that field's
  // ring kept as its resting look, and the walk would then call the ring no sign of focus (the first full sweep did).
  if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
  for (const a of document.getAnimations()) { try { a.finish(); } catch (e) {} }
  window.__qbWas = new WeakMap();
  const sel = 'a[href], button, input:not([type="hidden"]), select, textarea, summary, iframe, [tabindex], [contenteditable="true"]';
  // REACH: what Tab can land on, a radio group once (Tab enters a group at one of its buttons).
  let reach = 0; const groups = new Set();
  // A control drawn by its label (the input faded out) is reached as its label, and its label's look is its look; a
  // field with parts (a date's month, day, year and picker) takes a Tab for each, so the walk is that much longer.
  const shown = (e) => (!e.checkVisibility || e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}));
  let extra = 0;
  for (const el of document.querySelectorAll(sel)) {
    window.__qbWas.set(el, look(el));
    const lab = el.labels && el.labels[0];
    if (lab) window.__qbWas.set(lab, look(lab));
    const face = shown(el) ? el : lab && shown(lab) ? lab : null;
    const r = (face || el).getBoundingClientRect();
    if (el.type === 'radio' && el.name) { if (groups.has(el.form + el.name)) continue; groups.add(el.form + el.name); }
    if (el.tabIndex >= 0 && !el.disabled && !el.closest('[inert]') && r.width >= 1 && r.height >= 1 && face) {
      reach += 1;
      if (el.tagName === 'INPUT' && /^(date|time|datetime-local|month|week)$/.test(el.type)) extra += 4;
    }
  }
  if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
  return {reach, extra};
}"""

SWEEP_KEYS_STEP = r"""() => {
  for (const a of document.getAnimations()) { try { a.finish(); } catch (e) {} }
  let el = document.activeElement;
  while (el && el.shadowRoot && el.shadowRoot.activeElement) el = el.shadowRoot.activeElement;
  if (!el || el === document.body || el === document.documentElement) return {at: ''};
  const tag = (e) => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + [...e.classList].slice(0, 2).map((c) => '.' + c).join('');
  const path = []; for (let e = el; e && e !== document.body && path.length < 3; e = e.parentElement) path.unshift(tag(e));
  if (!window.__qbIds) { window.__qbIds = new WeakMap(); window.__qbNext = 0; }
  let id = window.__qbIds.get(el); if (id === undefined) { id = window.__qbNext++; window.__qbIds.set(el, id); }
  // ON THE SCREEN once the browser has brought it there: a scroller that glides is finished here; a control parked
  // off the page (left: -9999px) or clipped away stays where it is, and that is the finding.
  const onScreen = () => { const r = el.getBoundingClientRect();
    return r.width >= 1 && r.height >= 1 && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth; };
  if (!onScreen()) el.scrollIntoView({block: 'nearest', inline: 'nearest', behavior: 'instant'});
  const shown = (e) => (!e.checkVisibility || e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}));
  let seen = onScreen() && shown(el);
  // A RADIO OR A BOX DRAWN BY ITS LABEL (the input itself faded out, the label its face, as the account's colour
  // swatches are): it is seen where its label is (9 December 2026, the first walk at a zoomed desktop).
  const lab = !seen && el.labels && el.labels[0];
  if (lab) { const r = lab.getBoundingClientRect();
    seen = r.width >= 1 && r.height >= 1 && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth
      && shown(lab); }
  // Its sign of focus is its label's too: a ring on an input no one can see is no sign.
  const face = lab && seen ? lab : el, wasFace = window.__qbWas && window.__qbWas.get(face);
  const frame = el.tagName === 'IFRAME';
  // A FIELD WITH PARTS (a date's month, day and year, then its picker) takes a Tab for each, and the browser draws the
  // picker's own ring inside the field, where no style of the page can be read: a part is not judged for its ring.
  const parts = el.tagName === 'INPUT' && /^(date|time|datetime-local|month|week)$/.test(el.type);
  return {at: path.join(' > '), id, frame, seen, parts,
          ring: wasFace === undefined || frame || (parts && !el.matches(':focus')) ? null
            : wasFace !== window.__qbLook(face),
          modal: !!document.querySelector('dialog[open], [aria-modal="true"]:not([hidden])')};
}"""

#: Keys pressed on a page: enough to cross the top bar, the league row and the first screen of a page.
SWEEP_KEYS = 40
#: The most Tabs one field may hold for its parts: a time and date's six (month, day, year, hour, minute, the half of
#: the day) and its picker.
KEYS_PARTS = 8


def keys_verdict(steps: list, reach: int) -> dict:
    """What the Tab walk found: controls with no sign of focus, focus on something no one can see, and a trap (Tab
    stuck on one control, or circling a few while the page has more and no dialog is open). A dialog keeps the keys
    inside it on purpose, and a frame's own controls all read as the frame, so neither is judged for a trap."""
    unringed, unseen, trap = [], [], ""
    first: dict = {}
    run = 0
    for i, s in enumerate(steps):
        at = s.get("at")
        if not at:                      # the page itself: a lap is complete, start counting again
            first.clear()
            run = 0
            continue
        if s.get("ring") is False and at not in unringed:
            unringed.append(at)
        if s.get("seen") is False and at not in unseen:
            unseen.append(at)
        sid = s.get("id")
        run = run + 1 if i >= 1 and steps[i - 1].get("at") and steps[i - 1].get("id") == sid else 0
        # A field with parts takes a Tab for each of them (KEYS_PARTS at most): no trap, and no circle.
        if s.get("parts") and 0 < run < KEYS_PARTS:
            continue
        if not (trap or s.get("modal") or s.get("frame")):
            if run and reach > 1:
                trap = f"Tab stays on {at}"
            elif sid in first:
                circle = {steps[j].get("id") for j in range(first[sid], i) if steps[j].get("at")}
                if len(circle) < reach:
                    trap = (f"Tab circles {len(circle)} control(s) from {at} and never reaches the other "
                            f"{reach - len(circle)}")
        first.setdefault(sid, i)
    return {"focus": unringed[:8], "unseen_focus": unseen[:8], "trap": trap}


def _keys(page, presses: int = SWEEP_KEYS) -> dict:
    """Walk the page with the Tab key and judge it (keys_verdict)."""
    got = page.evaluate(SWEEP_KEYS_PREP)
    reach, extra = int(got.get("reach") or 0), int(got.get("extra") or 0)
    if not reach:
        return {"focus": [], "unseen_focus": [], "trap": "", "keys": 0}
    steps = []
    for _ in range(min(presses, reach + extra + 3)):
        page.keyboard.press("Tab")
        steps.append(page.evaluate(SWEEP_KEYS_STEP))
    return dict(keys_verdict(steps, reach), keys=len(steps))


SWEEP_MEMBER = {"paywall": True, "entitled": True, "signed_in": True, "email": "member@example.com",
                "plan": "monthly", "status": "active"}
SWEEP_VISITOR = {"paywall": True, "entitled": False, "signed_in": False}
SWEEP_DESK = {"at": 0, "now": {"members": 3, "visitors": 7, "pages": 4},
              "accounts": {"total": 120, "new_today": 4, "signups": [], "list": []},
              "money": {"paying": 31, "trialing": 6, "mrr": 742.5, "by_plan": {}, "plans": {}},
              "picks": {"open": 14, "books": [{"book": "Edge", "n": 5, "won": 2, "lost": 1, "push": 0, "open": 2,
                                               "units": 0.85}]},
              "tickets": {"open": [{"id": 41, "sport": "nba", "kind": "SGPX", "game": "BOS @ NYK", "date": "2026-12-08",
                                    "take": 450, "chance": 0.22,
                                    "legs": [{"player": "Shai Gilgeous-Alexander", "market": "pts_reb_ast",
                                              "side": "OVER", "line": 41.5, "odds": -115}]}],
                          "n_open": 1, "quoted": [], "n_quoted": 0},
              "health": {}, "community": {}, "switches": [], "notice": None, "reports": {"open": [], "hidden": []}}


SWEEP_BOARDS = {"nba": "nba.json", "nhl": "nhl.json", "nfl": "recommendations.json", "cbb": "cbb.json",
                "wnba": "wnba.json", "mlb": "mlb_recommendations.json", "cfb": "cfb.json"}


def _fill(hsh: str, query: str, data_dir) -> str | None:
    """The hash with its placeholders filled from the data folder, or None when the board has nothing to fill them."""
    import re as _re
    import unicodedata
    if "{" not in hsh:
        return hsh
    sport = (dict(kv.split("=", 1) for kv in query.split("&") if "=" in kv).get("sport") or "nba")
    try:
        board = json.loads((Path(data_dir) / SWEEP_BOARDS[sport]).read_text())
    except (OSError, ValueError, KeyError, TypeError):
        return None
    games = [g for g in board.get("games") or [] if isinstance(g, dict) and g.get("away") and g.get("home")]
    picks = [r for r in (board.get("recommendations") or []) + (board.get("most_likely") or [])
             if isinstance(r, dict) and r.get("player")]
    if not games or ("{player}" in hsh and not picks):
        return None
    g = games[0]
    gid = f"{g.get('date') or ''}_{g['away']}@{g['home']}" + (f"_G{g['game_number']}" if (g.get("game_number") or 1) > 1
                                                             else "")
    name = picks[0]["player"] if picks else ""
    slug = _re.sub(r"[^A-Za-z0-9]+", "-", unicodedata.normalize("NFD", name).encode("ascii", "ignore")
                   .decode()).strip("-").lower()
    return hsh.replace("{game}", gid).replace("{team}", g["home"]).replace("{player}", slug)


def sweep_jobs(devices=None, routes=None, themes=("dark", "light"), auths=("visitor", "member"),
               motions=("no-preference",), texts=(1,)) -> list:
    """Every (route, device, theme, auth, motion, text zoom) the sweep will open, in a stable order. A job at the
    page's own text size carries no ``text`` key, as before."""
    return [{"route": r, "device": d, "theme": th, "auth": a, "motion": m, **({"text": t} if t != 1 else {})}
            for r in (routes or list(SWEEP_ROUTES)) for d in (devices or list(SWEEP_DEVICES))
            for th in themes for a in auths for m in motions for t in texts]


def _sweep_page(browser, port, job, data_dir=None, shots=None, engine: str = "chromium") -> dict:
    """Open one page in one shape and measure it."""
    import re as _re
    w, h, touch, scale, insets, q = SWEEP_DEVICES[job["device"]]
    query, hsh, clicks = SWEEP_ROUTES[job["route"]]
    base = f"http://127.0.0.1:{port}"
    hsh = _fill(hsh, query, data_dir)
    if hsh is None:
        return dict(job, errors=[], failed=[], missing="no board in the data folder to open it from")
    # WebKit has no mobile-viewport switch in Playwright (`is_mobile` is Chromium's and Firefox's); touch it has.
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=scale,
                              **({} if engine == "webkit" else {"is_mobile": touch}), has_touch=touch,
                              reduced_motion=job["motion"], service_workers="block")
    page = ctx.new_page()
    row = dict(job, errors=[], failed=[], engine=engine)
    page.on("pageerror", lambda e: row["errors"].append(str(e)[:200]))
    page.on("console", lambda m: (m.type == "error" and not m.text.startswith("Failed to load resource")
                                  and row["errors"].append(("console: " + m.text)[:200])))
    page.on("response", lambda r: (r.status >= 400 and r.url.startswith(base) and "/api/" not in r.url
                                   and not (data_dir and "/data/" in r.url)
                                   and row["failed"].append(f"{r.status} {r.url[len(base):][:80]}")))
    try:
        if insets and engine == "chromium":
            ctx.new_cdp_session(page).send("Emulation.setSafeAreaInsetsOverride", {"insets": insets})
        page.add_init_script(SWEEP_INIT)
        member = job["auth"] == "member"
        status = json.dumps(SWEEP_MEMBER if member else SWEEP_VISITOR)
        me = json.dumps({"signed_in": True, "email": "member@example.com", "handle": "Member", "name": "Member"}
                        if member else {"signed_in": False})
        data = Path(data_dir) if data_dir else None

        def payload(name):
            # A BOARD'S LIGHT COPY (engine/lightboard): the app asks for `<board>_picks.json` first and draws from it;
            # a folder holding only the full board serves the copy the server would, cut by the same code. Before
            # this the sweep answered it with an empty board, so a member's board pages were measured empty.
            if not data:
                return None
            p = data / name
            if p.exists():
                return p.read_text()
            from engine import lightboard as _lb
            tail = _lb.SUFFIX + ".json"
            full = data / (name[:-len(tail)] + ".json") if name.endswith(tail) else None
            if full is not None and full.exists():
                try:
                    return json.dumps(_lb.light(json.loads(full.read_text())))
                except (ValueError, TypeError):
                    return None
            return None

        def api(route):
            path = route.request.url[len(base):].split("?")[0]
            if path.startswith("/api/billing/status"):
                return route.fulfill(status=200, content_type="application/json", body=status)
            if path.startswith("/api/account/me"):
                return route.fulfill(status=200, content_type="application/json", body=me)
            if path.startswith("/api/owner/desk"):
                return route.fulfill(status=200, content_type="application/json", body=json.dumps(SWEEP_DESK))
            # The Live tab's report and SGPX bets (engine/reportlive's answer), from the folder when it holds one.
            if path.startswith("/api/report_live") and payload("report_live.json") is not None:
                return route.fulfill(status=200, content_type="application/json", body=payload("report_live.json"))
            name = path.rsplit("/", 1)[-1]
            body = payload(name) if path.startswith("/api/board/") else None
            # A MEMBER'S BOARD, as the app asks for it (app.js SPORT_META `api`): /api/recommendations for football,
            # /api/<league>/recommendations for the rest, the league's full board. Answered "{}" before this, so every
            # member's board page was measured on an empty board.
            lg = _re.fullmatch(r"/api/(?:(\w+)/)?recommendations", path)
            if body is None and lg:
                body = payload(SWEEP_BOARDS.get(lg.group(1) or "nfl", ""))
            if body is not None:
                return route.fulfill(status=200, content_type="application/json", body=body)
            return route.fulfill(status=200, content_type="application/json", body="{}")

        def board(route):
            name = route.request.url[len(base):].split("?")[0].rsplit("/", 1)[-1]
            body = payload(name)
            if body is not None:
                return route.fulfill(status=200, content_type="application/json", body=body)
            return route.continue_()

        page.route(lambda u: not u.startswith(base + "/"), lambda r: r.abort())
        page.route(_re.compile(r".*/api/.*"), api)
        page.route(_re.compile(r".*/data/[^/]+\.json.*"), board)
        sep = "&" if (q or query) else ""
        page.goto(f"{base}/index.html?{q}{query}{sep}theme={job['theme']}" + (f"#{hsh}" if hsh else ""),
                  wait_until="load", timeout=30000)
        page.wait_for_function("() => typeof switchView === 'function'", timeout=20000)
        page.wait_for_timeout(1800)
        for sel in clicks:
            el = next((e for e in page.query_selector_all(sel) if e.is_visible()), None)
            if el is None:
                row["missing"] = sel
                break
            el.click(timeout=5000)
            page.wait_for_timeout(1200)
        if job.get("text", 1) != 1:
            page.evaluate(SWEEP_TEXT_ZOOM, job["text"])
            page.wait_for_timeout(400)
            page.evaluate("window.__cls = 0")      # the zoom's own reflow is not the page's shift
        row.update(page.evaluate(SWEEP_JS, touch))
        if shots:
            # A page at 200% text keeps its own shots beside the page's, so neither overwrites the other.
            slot = Path(shots) / (job["route"] + (f"@text{int(job['text'] * 100)}" if job.get("text", 1) != 1 else ""))
            slot.mkdir(parents=True, exist_ok=True)
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(path=str(slot / f"{job['device']}-{job['theme']}-{job['auth']}.jpg"), type="jpeg",
                            quality=55, scale="css")
        row.update(page.evaluate(SWEEP_FOOT))
        # THE KEYBOARD, a desktop's reader, in Chromium: WebKit skips links on Tab unless the Mac is told otherwise
        # (Safari's "Press Tab to highlight each item"), so a WebKit walk would read every page as a trap and turn the
        # nightly strict job red for a setting.
        if not touch and engine == "chromium":
            row.update(_keys(page))
    except Exception as exc:                                   # noqa: BLE001
        row["crash"] = f"{type(exc).__name__}: {exc}"[:200]
    finally:
        ctx.close()
    return row


def _sweep_worker(arg) -> list:
    jobs, data_dir, shots, engine = arg
    from playwright.sync_api import sync_playwright
    srv, port = _serve()
    rows = []
    try:
        with sync_playwright() as pw:
            browser = (pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
                       if engine == "chromium" else getattr(pw, engine).launch())
            try:
                for job in jobs:
                    rows.append(_sweep_page(browser, port, job, data_dir, shots, engine))
            finally:
                browser.close()
    finally:
        srv.shutdown()
    return rows


#: TEXT ZOOM (the brief's "200% text zoom", its text-only half: Firefox's "Zoom text only", Android's text scaling): every
#: element's font size times the factor, every size read from the page as drawn before any is written, so each is its
#: own drawn size times the factor however it was inherited; widths, heights and px line heights stay, as they do
#: in a browser's text zoom. Applied once the page has settled, then measured as any page is.
SWEEP_TEXT_ZOOM = r"""(k) => {
  const els = [document.documentElement, ...document.querySelectorAll('body, body *')];
  const sizes = els.map((el) => parseFloat(getComputedStyle(el).fontSize) || 0);
  els.forEach((el, i) => { if (sizes[i]) el.style.setProperty('font-size', (sizes[i] * k) + 'px', 'important'); });
  return els.length;
}"""


#: What counts as a finding, and how bad: (key, severity, words).
SWEEP_FINDINGS = (
    ("crash", "high", "the page could not be measured"),
    ("overflow", "high", "the page is wider than the screen"),
    ("tables", "high", "a table runs past the screen with no scroller of its own"),
    ("foot", "high", "the tab bar covers the last of the page"),
    ("trap", "high", "the keyboard is trapped: Tab stays put or circles a few controls"),
    ("images", "medium", "an image failed to load"),
    ("errors", "medium", "the page threw an error"),
    ("failed", "medium", "a file the page asked for is missing"),
    ("clipped", "medium", "text is cut off with no ellipsis"),
    ("focus", "medium", "a control shows no sign of focus when the keyboard reaches it"),
    ("unseen_focus", "medium", "the keyboard's focus lands on something no one can see"),
    ("leaks", "medium", "an emoji, markup or a value that never arrived is printed on the page"),
    ("faint", "medium", "an icon or picture is nearly the colour of its ground (under 1.5:1)"),
    ("cls", "medium", "the layout shifts as data lands (CLS over 0.1)"),
    ("small", "low", "a control smaller than 44 x 44 on a touch screen"),
    ("missing", "info", "the way in was not on this page (no data for it here)"),
)


def sweep_findings(rows: list) -> list:
    """``[(key, severity, words, route, [(device, theme, auth, detail)])]``, worst first."""
    order = {k: i for i, (k, _s, _w) in enumerate(SWEEP_FINDINGS)}
    found: dict = {}
    for r in rows:
        for key, sev, words in SWEEP_FINDINGS:
            v = r.get(key)
            if key == "overflow":
                hit = (v or 0) > 1
                detail = f"{v}px; {'; '.join(r.get('wide') or [])}"
            elif key == "cls":
                hit = (v or 0) > 0.1
                detail = str(v)
            elif key == "small":
                hit = bool(v)
                detail = "; ".join(f"{s['path']} {s['w']}x{s['h']} ×{s['n']}" for s in (v or [])[:4])
            else:
                hit = bool(v)
                detail = v if isinstance(v, str) else "; ".join(map(str, (v or [])[:3]))
            if hit:
                dev = r["device"] + (f" text {int(r['text'] * 100)}%" if r.get("text", 1) != 1 else "")
                found.setdefault((key, r["route"]), []).append((dev, r["theme"], r["auth"], detail))
    out = []
    for (key, route), where in found.items():
        sev, words = next((s, w) for k, s, w in SWEEP_FINDINGS if k == key)
        out.append((key, sev, words, route, where))
    out.sort(key=lambda f: (order[f[0]], f[3]))
    return out


#: A page whose side margin is off its shape's usual one by more than this many pixels is drift (sweep_drift).
DRIFT_PX = 4


def sweep_drift(rows: list) -> list:
    """``[(what, key, [(way, [routes]), ...], [devices])]``: one class (a control, a heading or a surface) drawn more
    than one way across the pages at one shape, and each shape's pages whose side margin is not its pages' usual one.
    A list for the eye, not a failure: a deliberate variant reads as drift until it has a class of its own."""
    # A page read at 200% text had every size written over it (SWEEP_TEXT_ZOOM): it says nothing about how the site
    # draws a class or holds its margins, so it is left out of both.
    rows = [r for r in rows if r.get("text", 1) == 1]
    by: dict = {}
    for r in rows:
        for what, m in (r.get("drawn") or {}).items():
            for key, ways in (m or {}).items():
                for way in ways:
                    by.setdefault((what, key, r.get("device")), {}).setdefault(way, set()).add(r["route"])
    merged: dict = {}
    for (what, key, dev), ways in by.items():
        if len(ways) > 1:
            sig = tuple(sorted((w, tuple(sorted(rs))) for w, rs in ways.items()))
            merged.setdefault((what, key, sig), []).append(dev)
    out = [(what, key, [(w, list(rs)) for w, rs in sig], sorted(devs)) for (what, key, sig), devs in merged.items()]
    # MARGINS BY SHAPE AND BY WHO IS LOOKING: signed out, most pages are the sign-up wall, and its centred card would
    # set the "usual" margin every member's page is then measured against.
    gut: dict = {}
    for r in rows:
        if r.get("gutter"):
            gut.setdefault((r.get("device"), r.get("auth") or "member"), {}).setdefault(
                tuple(r["gutter"]), set()).add(r["route"])
    for (dev, auth), m in gut.items():
        usual = max(m, key=lambda g: (len(m[g]), g))
        for g, rs in m.items():
            if abs(g[0] - usual[0]) > DRIFT_PX or abs(g[1] - usual[1]) > DRIFT_PX:
                out.append(("margin", f"{dev} ({auth}), usually {usual[0]}/{usual[1]} px",
                            [(f"{g[0]}/{g[1]} px", sorted(rs))], [dev]))
    out.sort(key=lambda d: (d[0] != "margin", -len(d[3]), d[0], d[1]))
    return out


def sweep(out_dir: str, data_dir=None, devices=None, routes=None, themes=("dark", "light"),
          auths=("visitor", "member"), motions=("no-preference",), jobs: int = 3, shots: bool = True,
          engine: str = "chromium", texts=(1,)) -> dict:
    """Run the matrix in ``jobs`` browsers at once; write OUTDIR/sweep.json and OUTDIR/sweep.md."""
    from concurrent.futures import ProcessPoolExecutor
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    plan = sweep_jobs(devices, routes, themes, auths, motions, texts)
    n = max(1, int(jobs))
    chunks = [plan[i::n] for i in range(n)]
    shots_dir = str(out / "shots") if shots else None
    rows: list = []
    with ProcessPoolExecutor(max_workers=n) as ex:
        for got in ex.map(_sweep_worker, [(c, data_dir, shots_dir, engine) for c in chunks if c]):
            rows += got
    (out / "sweep.json").write_text(json.dumps(rows, indent=1))
    found = sweep_findings(rows)
    lines = [f"# Sweep ({engine}): {len(rows)} pages measured", ""]
    for _key, sev, words, route, where in found:
        lines.append(f"- **{sev}** · {route} · {words} · {len(where)} shape(s): "
                     + "; ".join(f"{d}/{th}/{a}" for d, th, a, _ in where[:6])
                     + (" …" if len(where) > 6 else "") + f" — {where[0][3]}")
    drift = sweep_drift(rows)
    lines += ["", f"## Drift between pages: {len(drift)}", ""]
    for what, key, ways, devs in drift[:80]:
        lines.append(f"- {what} `{key}` · {', '.join(devs[:4])}{' …' if len(devs) > 4 else ''}: "
                     + " | ".join(f"{w} on {', '.join(rs[:5])}{' …' if len(rs) > 5 else ''}" for w, rs in ways[:4]))
    (out / "sweep.md").write_text("\n".join(lines) + "\n")
    if shots_dir:
        sweep_sheets(shots_dir, str(out / "sheets"))
    return {"pages": len(rows), "findings": found, "drift": drift}


#: A CONTACT SHEET FOR EACH PAGE (the brief's "a contact sheet for each page"): its shots side by side, these shapes
#: in this order where the sweep shot them (else every shape it shot), each scaled to one height and cut at the top
#: screen's worth. One JPEG a page, theme and sign-in.
SHEET_DEVICES = ("phone-320", "phone-390", "land-844", "tab-768", "desk-1440")
SHEET_H = 420


def sweep_sheets(shots_dir: str, out_dir: str, devices=SHEET_DEVICES, height: int = SHEET_H) -> list:
    """Write OUTDIR/<page>__<theme>-<auth>.jpg for each page's shots; [] without Pillow (the sheets are a convenience,
    never the measure). Returns the files written."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return []
    src, out = Path(shots_dir), Path(out_dir)
    if not src.is_dir():
        return []
    out.mkdir(parents=True, exist_ok=True)
    made = []
    for page in sorted(p for p in src.iterdir() if p.is_dir()):
        groups: dict = {}
        for f in sorted(page.glob("*.jpg")):
            dev = next((d for d in SWEEP_DEVICES if f.stem.startswith(d + "-")), None)
            if dev:
                groups.setdefault(f.stem[len(dev) + 1:], {})[dev] = f
        for variant, by in sorted(groups.items()):
            order = [d for d in devices if d in by] or sorted(by)
            tiles = []
            for d in order:
                with Image.open(by[d]) as im:
                    w, h = im.size
                    vw, vh = SWEEP_DEVICES[d][0], SWEEP_DEVICES[d][1]
                    top = im.crop((0, 0, w, min(h, int(w * vh / vw))))            # the first screen
                    scale = height / top.size[1]
                    tiles.append((d, top.resize((max(1, int(top.size[0] * scale)), height))))
            gap, label = 12, 18
            sheet = Image.new("RGB", (sum(t.size[0] for _, t in tiles) + gap * (len(tiles) + 1), height + label + gap * 2),
                              (16, 16, 18))
            draw, x = ImageDraw.Draw(sheet), gap
            for d, t in tiles:
                sheet.paste(t, (x, gap + label))
                draw.text((x, gap - 2), d, fill=(220, 200, 150))
                x += t.size[0] + gap
            path = out / f"{page.name}__{variant}.jpg"
            sheet.save(path, quality=72, optimize=True)
            made.append(str(path))
    return made


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--width", type=int, action="append",
                    help="only this width (repeatable); default 1280 and 390")
    ap.add_argument("--shots", default="",
                    help="write screenshots + a contact sheet into this dir")
    ap.add_argument("--sweep", default="",
                    help="the December audit's sweep: every page in every shape, findings into this dir")
    ap.add_argument("--data", default="", help="--sweep: a folder of board files served in place of web/data")
    ap.add_argument("--devices", default="", help="--sweep: comma list of SWEEP_DEVICES (default all)")
    ap.add_argument("--routes", default="", help="--sweep: comma list of SWEEP_ROUTES (default all)")
    ap.add_argument("--themes", default="dark,light")
    ap.add_argument("--auths", default="visitor,member")
    ap.add_argument("--motion", default="no-preference", help="--sweep: no-preference, reduce, or both")
    ap.add_argument("--text", default="1", help="--sweep: text zoom factors, e.g. 1,2 (2 is the brief's 200%% text)")
    ap.add_argument("--jobs", type=int, default=3, help="--sweep: browsers at once")
    ap.add_argument("--engine", default="chromium", choices=("chromium", "webkit", "firefox"),
                    help="--sweep: the browser engine (iPhones render with WebKit)")
    ap.add_argument("--no-shots", action="store_true", help="--sweep: measure only, no screenshots")
    ap.add_argument("--strict", action="store_true", help="--sweep: exit 2 on any high-severity finding")
    a = ap.parse_args(argv)
    if a.sweep:
        motions = ("no-preference", "reduce") if a.motion == "both" else (a.motion,)
        got = sweep(a.sweep, a.data or None, [d for d in a.devices.split(",") if d] or None,
                    [r for r in a.routes.split(",") if r] or None, tuple(a.themes.split(",")),
                    tuple(a.auths.split(",")), motions, a.jobs, not a.no_shots, a.engine,
                    tuple(float(t) for t in a.text.split(",") if t))
        print(f"\n  {got['pages']} pages measured; {len(got['findings'])} finding(s): {a.sweep}/sweep.md\n")
        high = [f for f in got["findings"] if f[1] == "high"]
        return 2 if (a.strict and high) else 0
    widths = a.width or list(WIDTHS)

    if not _have_node():
        print("\n  rendercheck needs Node and Playwright.")
        print("    npm install playwright && npx playwright install chromium")
        return 1

    shots_dir = None
    if a.shots:
        shots_dir = Path(a.shots).resolve()
        shots_dir.mkdir(parents=True, exist_ok=True)

    print("\n  DOES IT STILL LOOK LIKE THE RENDERS?")
    print("  docs/RENDER_SPEC.md, measured in a real browser. Three "
          "verdicts:\n  the claim holds, the claim broke, or this board has "
          "no data to draw.")

    srv, port = _serve()
    all_rows = []
    try:
        for w in widths:
            try:
                all_rows += run(w, port, str(shots_dir) if shots_dir else "")
            except RuntimeError as exc:
                print(f"\n  {w}px: the browser said nothing — {exc}")
                if "Executable doesn't exist" in str(exc):
                    print("    Point CHROMIUM_PATH at a Chromium, or run "
                          "`npx playwright install chromium`.")
                return 1
    finally:
        srv.shutdown()

    v = verdicts(all_rows)
    mark = {"ok": "  ✅", "drift": "  ❌", "nodata": "  · ", "off": "  · ",
            "slow": "  ⏳", "nav": "  ❌", "crash": "  💥"}
    last = None
    for kind, head, say in v["lines"]:
        if head != last:
            print(f"\n  {head}")
            last = head
        print(f"{mark[kind]} {say}")

    checked = len({(r["name"], r["width"]) for r in all_rows})
    print(f"\n  {v['measured']} of {checked} screen-widths measured; "
          f"{v['nodata']} skipped for want of data"
          + (f"; {v['off']} claim(s) not in force yet" if v["off"] else "")
          + (f"; {v['slow']} inconclusive (too slow to settle)"
             if v["slow"] else "") + ".")
    if v["nodata"]:
        print("  A skipped screen is not a pass. Run this on the droplet, "
              "where the boards are fed.")
    if v["crashed"]:
        print("\n  THE BROWSER CRASHED — this run says nothing about the "
              "site.")
        print("  Check DISK first (`df -h /`): a full filesystem is what "
              "caused this the")
        print("  one time it happened here — Chromium cannot write its "
              "profile and dies")
        print("  on the first navigation. Then memory, then /dev/shm. "
              "Re-run before")
        print("  reading anything into it.")
        return 1
    # UNREACHABLE FIRST, because it bounds everything below it. A screen
    # the sweep could not open is a screen it has said nothing about, and
    # a clean drift line under twenty unreachable screens is a clean bill
    # of health for three of them.
    if v["unreachable"]:
        print(f"\n  UNREACHABLE: {len(v['unreachable'])} — no way in from "
              "this machine's data — "
              + ", ".join(v["unreachable"][:4])
              + (" …" if len(v["unreachable"]) > 4 else ""))
        print("  Not drift: the layout was never seen, so nothing is "
              "claimed about it.")
    if v["drift"]:
        print(f"\n  DRIFT: {len(v['drift'])} — "
              + ", ".join(v["drift"][:6])
              + (" …" if len(v["drift"]) > 6 else ""))
    else:
        print("\n  No drift in anything that could be measured.")

    if shots_dir:
        page = contact_sheet(all_rows, shots_dir)
        n = getattr(contact_sheet, "found", 0)
        print(f"\n  Contact sheet: {page}")
        if n:
            print(f"  {n} render image(s) paired. The rest have empty slots "
                  f"naming the file they want.")
        else:
            print("  Every slot is empty — each one names the filename to "
                  "save its render as. Save them there and run this again.")
    print()
    return 2 if v["drift"] else 0


if __name__ == "__main__":
    sys.exit(main())
