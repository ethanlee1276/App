# The December 2026 visual audit

The audit's section 2 (docs/QELLYS_FULL_AUDIT_PROMPT.md): every screen, in every shape a reader meets it, measured
rather than looked at. This file is the record; the instrument stays in the repo and runs again whenever it is asked.

## The instrument

`python3 rendercheck.py --sweep OUTDIR --data DIR` (rendercheck.py's sweep half, beside its render-spec check).

* **Devices are emulated, not sized.** Phones and tablets run as touch screens with a mobile viewport and their real
  pixel density, so `(hover: none)`, `(pointer: coarse)` and touch behaviour run as they do on the device. The brief's
  21 shapes (`SWEEP_DEVICES`): phones upright at 320×568, 360×740, 375×667, 390×844, 393×852, 414×896 and 430×932;
  phones on their side at 568×320, 667×375, 844×390 and 932×430; tablets both ways at 768×1024, 820×1180 and
  1024×1366; desktops at 1280×800, 1440×900, 1920×1080 and 2560×1440. Two more: the installed app upright and on its
  side, with the iPhone's notch and home bar (`?app=ios`, the safe areas set through the browser).
* **Both themes, signed out and as a member, reduced motion on request** (`--motion both`).
* **Every page** (`SWEEP_ROUTES`): the home, the NBA's board, tonight's picks, Most Likely, Edge, Report Picks, Best
  Parlays/SGPX, Long Shots, Pick of the Day, Live, Sim Games and a Sim Game, a game, a club and a player page; the
  hockey and football boards, games and Sim Games; the Record's six tabs; My Bets and the slip; account, sign-up and
  reset; the More sheet, the owner's desk and the Simple view. A game, club or player is opened from the board's own
  first game and pick, as the app writes their addresses.
* **What it measures on each page:** a page wider than the screen (and what sticks out); a control under 44×44 on a
  touch screen, by the target a finger gets (four probes 21 px out from its middle must land on it, so an invisible
  margin past a small box counts and a covered big one does not; inline links in a sentence are exempt, as WCAG
  2.5.8 and tests/test_touchtargets.py exempt them); text cut off with no ellipsis; a table past the screen with no
  scroller of its own; an image that failed; layout shift as data lands (CLS past 0.1); the tab bar over the last of
  the page; every error the page threw and every file it asked for and did not get.
* **The data.** A member's NBA board on the night's real schedule with the longest names in the league
  (tests/_sweep_boards.py builds one with no network for the permanent test and the nightly WebKit job), the live
  public hockey board and record, the live files. Not reachable here: the members' Sim Game files and the
  members-only boards of the other leagues; those pages are measured on what a member's NBA board and the public
  files give, and the rows say "no board in the data folder to open it from" where nothing could be opened.
* **WebKit.** iPhones render with WebKit. This container may not install it (its Playwright must keep its own
  Chromium), so the same sweep runs in WebKit every night in GitHub Actions (`.github/workflows/nightly.yml`, job
  `webkit`, `--engine webkit --strict`, in Playwright's own container image so the workflow installs nothing), red on
  a high finding.

## Pinned for good

tests/test_every_page_fits_every_phone.py: the matrix is the brief's; in a browser, on the fixture member board, no
pinned page is wider than a 320 px phone, a 390 px phone or a phone on its side (568 and 844 wide), no table escapes,
the tab bar covers nothing at the foot of a page, and the top bar's menu and way home take a thumb.

## Findings

Sweeps on 8 and 9 December, Chromium, on the live public files and a member's boards: **A** every page at every
shape, dark, as a member (851 pages); **B** five shapes in the light theme (148); **C** every shape signed out (230);
**D** the flagged pages again after the instrument's first fixes (20); **E** every page at five shapes, signed in and
out, after the fixes (370). Then **G**, the same 370 pages once the instrument served a member's boards as the site
does (below: before it, every member's board page was measured empty). Severity is the instrument's: high for a
crash, a page wider than the screen, a table past its box or the tab bar over the last of a page; medium for errors,
failed files, clipped text and layout shift; low for a small target.

**Sweep G, the one to read** (every page at 320, 390, 844 on its side, 768 and 1440; member and signed out; real
boards): no page wider than its screen, no table past its box, nothing under the tab bar, no crash. Two labels
clipped (below), one file missing on the slip (below), and the layout shifts listed under Open.

### What was clean everywhere

No page wider than any phone or tablet, upright or on its side, in either theme; no table past its box; no clipped
text; no broken image; no file asked for and not there. The phone shapes nobody could check by hand (a desktop Chrome
would not narrow past about 800 px) hold.

### Fixed

| # | Finding | Where | Severity | Fix | After |
|---|---|---|---|---|---|
| 1 | Signed out on a desktop, the top bar ran 79 px past the screen: "Sign in" cut and the theme switch off the edge | A game page and the Record, 1280 wide; a game page at 1440 (29 px) | high | Between 1280 and 1599 px, while the back arrow shows, the Ask pill drops its words (`.slate-meta:has(#nav-up:not([hidden]))`, styles.css) | 0 px past the screen at both widths |
| 2 | The page jumped as its data landed: CLS 0.13 to 0.42 on most desktop and tablet pages | The board, tonight, Best Parlays, the Record, account, sign-up, the Simple view; tablets and desktops | medium | The shell's `main` had a floor only on phones, so the footer rose under an empty view and dropped as it filled; the floor (`min-height: calc(100svh - var(--topbar-h))`) now holds at every width | Under 0.1 on all but the two below |
| 3 | Controls under 44 × 44 on a touch screen | Tab rows (31 px), the Record's windows and filters (30) and scopes (42), the league chips (33), search scopes (28), settings segments (30), the drawer's rows on a phone on its side (38), folded lists' heads (18), 37 to 40 px buttons, the top bar's icons (34; 30 under 381 px), its menu (40) and way home (35 × 38), chip rows (24 to 32), Bet it on a feed card (23), the verified link (18), a section's door (24) | low | On a touch screen only, so a mouse's rows stay dense: 44 px rows where a row can grow, and an invisible reach past the box where it cannot (up and down where there is room, sideways only into half the gap, so no control takes a neighbour's tap). Paid for inside the first visit's 384 KB: three dead "why?" rules went and three functions only one page uses moved to that page's file (tests/test_the_first_paint_has_a_budget.py) | Pinned: the top bar's menu and way home take a thumb at 320, 390, 568 and 844 (tests/test_every_page_fits_every_phone.py) |

### The instrument's own mistakes, fixed in it

* **The tab bar "covering" the foot of account, sign-up, the desk and three Record tabs** (A, B: 8 to 221 px). The
  site scrolls smoothly, and the check read the page mid-glide. It now scrolls instantly; all cleared.
* **The More sheet's last row "under the tab bar"** (A, D: 42 px). The sheet draws above the bar; the row is in
  full view and takes a tap. The check now asks which element is on top at that spot.
* **A control below the fold judged by its box alone.** Its invisible reach was never seen (the "why?" toggle reaches
  44 px and read as 21). The check now brings each small control to the middle of the screen, probes it and puts
  the page back.
* **"Cannot read properties of undefined (reading 'tail')" on My Bets** (A, B). The sweep answers every account call
  with `{}`; the server always sends the record's `all`. Not a reader's bug.
* **A member's boards were never served** (A to F). The app reads a member's board from `/api/<league>/recommendations`
  and draws first from its light copy (`<board>_picks.json`, engine/lightboard); the sweep answered both with an
  empty object, so every member board page (tonight, Most Likely, the board, a game, a player) was measured on
  "Nothing clears the bar right now", and a game's address found no game. It now serves each league's board and
  cuts its light copy with the server's own code; sweep G is the first with real boards on every member page.

### Open (on the list, not fixed tonight)

| Finding | Where | Why not yet |
|---|---|---|
| CLS 0.14 to 0.16 signed out on the home, the board and Best Parlays | desktop | The paywall swap hides the top bar and the shell moves 64 px. Holding the bar's room risks flashing the paywall at a member before their plan is read; needs the plan read before first paint |
| CLS 0.12 on a member's home at 1440 | desktop | The home's head sections insert above a subgroup as they land; needs skeletons of their height |
| Top bar icons reach 36 px sideways under 381 px (44 from 381 up) | the smallest phones | Six controls and the mark share 320 px, the icons 2 px apart. A wider row means the freshness stamp gives way first (DESIGN_QUEUE) |
| The calendar's day cells (35 × 46 at 320), the league buttons (38 wide at 320), the tablet's Ask pill (118 × 36) | phones, tablets | A seven-column calendar and eight flush league columns at 320; the pill clips its own sheen, so it keeps its box |
| A large layout shift on the NHL dashboard at 1440 (0.48, member and signed out) | desktop | The league's probation notice and the block under it draw, then go, in the first 400 ms (the board carries `probation: true`); the dashboard's first and second draws disagree about it. Needs the first draw to wait for the same fact |
| CLS 1.0 on the NBA board signed out at 844 and 1440 | phone on its side, desktop | The paywall's swap for a signed-out reader (the same cause as the 0.14 rows above, the whole page this time); not reproduced outside the sweep's device emulation |
| "SEASON" clipped in a player page's form tiles at 320 | the smallest phones | Five tiles share 288 px and the label does not shrink; a shorter label or four tiles at 320. Cosmetic, in the first visit's stylesheet with 6 B of its budget to spare |
| /img/books/manifest.json missing on the slip | every shape | The book logos' list is built on the box (the sweep serves the repository's web/ folder); the slip draws its tiles without it. To confirm on the box |
| WebKit | iPhones | Not installable in this container; the nightly job runs the same sweep in WebKit, red on a high finding. Its first result comes with the next nightly |
| Contrast | both themes | contrast.py (APCA) measures the dark theme only, re-run 9 December: every text pair clears the large or bold UI bar (Lc 45), body text clears 75. The win and loss colours (--good Lc 56 to 59, --bad 50 to 54) carry small bold chips (the tier chips, the new FanDuel and DraftKings marks, 11 px), under APCA's guidance for text that size. The light theme is not measured by it: the tool needs its palette |
| Focus and keyboard, emoji leaks, light-theme assets, spacing drift | everywhere | Not yet measured: the next checks the sweep takes on |
| CLS 0.15 to 0.37 on the Live tab, a member's, when the report read lands (9 December, the first sweep with a live read: rendercheck serves report_live.json from its folder) | phones, a tablet in the light theme | The tab draws the journal's rows at once and redraws its report and SGPX panels when the read arrives, pushing the panels below. The read is asked ahead of the tab (reportLiveAhead), so a member who opens Live from another page rarely sees it; one who lands on Live does. Needs the report panel's frame held to the read's last height, or the panels below held until the read or a second |
| The Live tab's "more" note toggles under each panel (17 px tall) | tablets | The note's own toggle; the "why?" reach rule covers its other uses. Low |

### Taste (DESIGN_QUEUE)

* **A phone on its side spends its first screen on chrome.** At 844 × 390 the top bar, the league row, the hero
  image and the page's chips fill the first screen of Most Likely and tonight's picks before the first pick shows
  (docs/visual_audit/nba-most-likely__dark-member.jpg, the third frame). The hero could stand aside on a short
  landscape screen, as the brief asks for a Sim Game held sideways.
* **The top bar's icon row** at 381 to 760 px: the freshness stamp could give way first so each icon gets a 44 px box.

### Contact sheets

docs/visual_audit/: each page's first screen at 320, 390, 844 (a phone on its side), 768 and 1440, as a member in the
dark theme, from sweep G (`rendercheck.py --sweep` writes one for every page it shoots, OUTDIR/sheets): the home,
tonight's picks, a game, Most Likely, Best Parlays, the Record, the Simplified view and the NHL dashboard.
