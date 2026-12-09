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
* **The checks the first sweeps had not run** (9 December, early morning; the brief's list in full): *leaks*, a colour
  emoji in the text or in a `::before` or `::after`'s content, markup printed as text, a value that never arrived
  ("undefined", "NaN", "[object Object]"), the sport logos and an empty state's picture set aside as tests/test_icons.py
  rules them illustration; *faint marks*, an inline icon, a masked icon or a picture whose paint stands under 1.5:1
  against the first solid ground behind it (the light theme's asset errors), colours read through a canvas so oklch()
  and color-mix() come out as sRGB; *the keyboard*, on a desktop in Chromium, every control's resting look kept and Tab
  pressed up to 40 times: no sign of focus, focus on something no one can see once the browser brings it there, and a
  trap (Tab stuck, or circling a few controls while the page holds more and no dialog is open); *drift*, each
  control, heading and boxed surface at rest by its classes and how it is drawn (never colour), and each page's side
  margins, set side by side across the pages at one shape (`sweep_drift`, its own list in sweep.md). Each check is
  proven on a planted page beside its negative control (tests/test_the_sweep_sees_leaks_and_faint_marks.py,
  test_the_keyboard_always_shows_where_it_is.py, test_the_sweep_sets_pages_side_by_side.py).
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

**Sweep H, 9 December (about 05:00Z), the new checks' first full run:** every page at 320, 390, 844 on its side, 768
and 1440, both themes, signed in and out: 740 pages in 13.6 minutes. No high finding (nothing wider than its screen, no
table past its box, nothing under the tab bar, no crash, no keyboard trap). What the new checks found:
* *Faint marks:* none, in either theme. The light theme's assets are seen against their ground everywhere measured.
* *Keyboard* (148 desktop pages): no trap and no focus on anything unseen. One control "with no sign of focus" (the
  reset page's email field) was the instrument: the page focuses that field as it opens, so its ring had been kept as
  its resting look. The walk now blurs the page's own focus first (fcb29e8a); clean on the re-run.
* *Leaks:* the 🏀 beside every game line and on the Simplified view are the sport logos, which the site's rules keep
  as illustration: set aside (fcb29e8a). "EV / unit NaN%" on an Edge card and "proj undefined" on an NFL player's pick
  came from fixture rows without `ev_per_unit` or `projection` (engine/betting.py writes both on every row): every
  signed percent and that projection now print a dash for a missing number (60044f7d), as an Edge row's "no price" and
  a long shot's opportunity tile already do (f6817890). My Bets' crash note quotes the sweep's own `{}` account answer
  (a known instrument limit, below) and is left to the error check.
* *Drift* (the list for the eye): the Record's range buttons drew in the browser's default face, not Inter, the one
  control on the site that did (fixed, 5c9804d0); the section titles are 11.5 px and heavier on the home and the boards
  and 13.5 px everywhere else; the share button is 11.5 px on a player's page and 13.5 px on a game's; Bet it comes in
  three sizes by where it sits (a row, a parlay, a player's card), which reads as deliberate. Margins compared by shape
  and by sign-in from fca3ebd4 (the sign-up wall had set the "usual" margin every member page was measured against).
* *Clipped:* "SEASON" in a player page's form tiles at 320, fixed (7afc6653): the label shrinks with its row below its
  own size; clean on the re-run.

**200%, 9 December (about 06:15Z to 06:35Z), the brief's last unmeasured shape** ("the installed (standalone) PWA and
200% text zoom"; the installed app was in the matrix, 200% was not). Two halves, now in the sweep for good
(40c2944f, tests/test_the_sweep_reads_pages_at_200_percent.py): *page zoom*, a desktop at 200% as a browser lays it
out (desk-zoom-1280, -1440, -1920: half the CSS width, twice the density, a mouse); and *text zoom* (`--text 2`,
Firefox's "Zoom text only" and Android's text scaling), every drawn font size doubled in boxes that keep their sizes,
with the clipped-text check now reading a box cut at its foot beside one cut at its side.
* *Page zoom* (222 pages, every page at the three zoomed desktops, signed in and out): no page wider than its screen,
  no table past its box, nothing clipped. The keyboard walk reached deeper than at full width (no sidebar spending
  the keys) and found the one real problem of the night's walks: with the phone's More sheet open, Tab and a screen
  reader's swipe walked on into the page under its scrim. Fixed: the open sheet holds the keys and the page under
  it is inert (6447a074, tests/test_the_more_sheet_holds_the_keys.py). Two findings were the instrument: My Bets'
  date field read as a trap (Chromium's date field takes a Tab for its month, day and year, then its picker, whose
  ring the browser draws inside the field) and the account's colour swatches as focus on nothing (each a radio
  faded out inside the label that is its face); the walk now reads both as a reader meets them (8f569012,
  tests/test_the_keyboard_walk_reads_a_date_field_and_a_swatch.py), and a re-sweep of those pages is clean. The
  signed-out shifts there are the paywall's swap (Open). On the sign-up wall, the dock's "Create your free account"
  takes the keys while it is slid away (Open).
* *Text at 200%* (222 pages at 390, 768 and 1440): phones and tablets hold, signed in (no page wider than its
  screen). Two pages of findings, both Open: on a desktop the top bar runs 361 px past the screen (439 signed out)
  with the account and theme buttons off it: the league tabs grow from 473 to 732 px and every item in the bar's
  right-hand row but the search field is set not to shrink; and the sign-up wall pans 16 px on a phone, its members'
  table having turned off the scroller every other table has. Page zoom, the way most readers reach 200%, keeps every
  control on the screen; text zoom alone is a narrower case. The "SEASON" tile label at 200% text is the instrument
  (its size is a container's share, which text zoom does not double; the sweep's emulation writes over it).

**The landscape keyboard, 9 December (about 08:20Z), the brief's "content hidden under the landscape keyboard"**:
every field of the form pages focused with an iPhone's keyboard taking the foot of a phone on its side (the screen
left: 844 × 220 and 667 × 205; an iPhone's user agent, so the page takes its tab bar away while a field is up, as it
does there): sign-up, reset and account signed out, account, My Bets and the slip as a member. Every field stood in
view above the keyboard, none under the top bar. Two readings were the instrument (a member's 96 px bio box read by
its centre, where a keyboard keeps the caret, at its top, in view; My Bets' fields under the sweep's own crash note).
The slip's reading, the board's sort menu under an open Bet it sheet, led to the sheet letting the keys walk the page
under it (Fixed, 9).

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
| 4 | The Live tab jumped as its panels were drawn again: CLS 0.15 to 0.37 on a member's phones and a tablet (the first sweep with a live read) | The Live tab, a member's, as a board, the scoreboard or the report read lands | medium | Traced with every shift's sources (9 December): the page folds a long heading's line behind "why?" in its settle pass on the next frame, and a redraw that came in a frame's own turn was painted unfolded first, each heading 132 px then 21, the panels under it moving up 110 px. renderLivePicks now folds its own panel before it returns (04ad1243, tests/test_the_live_tab_folds_its_headings_as_it_draws.py, with a control that shows a late fold moving the page) | With the read held back 0.4 to 0.9 s on an idle machine: 0.090 to 0.107 on a phone, 0.046 on a tablet, 0.015 to 0.019 on a desktop before; 0.002 at most on every shape and both themes after |
| 5 | The NHL dashboard jumped 1,100 px as it loaded: CLS 0.35 to 0.49 at 1440, member and signed out, and only on a busy machine; a member's home 0.12 at 1440 the same way | The home, a desktop, the NHL most (its probation notice sits where the deck lands) | medium | Traced under a gate's load with every shift's sources (9 December): the home was painted with its zones in the board's rooms, then the deck adopted them a task later and stood above the notice. The deck was drawn from the Edge page's block, which a load on Home defers (SU1, 1 November); it is now Home's own block, drawn before the grouping (56c97847, tests/test_the_home_lays_its_deck_before_it_is_painted.py, which holds the deferred blocks back 400 ms: the old code shifts 0.330 there) | The NHL dashboard at 1440 on the same busy machine: 0.332 and 0.353 before, 0.004 and 0.004 after; the NBA and NFL homes 0.002 before and after, every shape 0 to 0.004 |
| 6 | With the phone's More sheet open, Tab and a screen reader's swipe walked on into the page under its scrim (the game cards, the picks) | The More sheet, wherever it opens (phones, tablets, a desktop zoomed to 200%) | medium | Found by the keyboard walk's first run at 200% page zoom (9 December). While the sheet is open, everything beside it and its scrim is inert and the sheet is aria-modal; the keys start on its first button and come back to where they were on closing (6447a074, tests/test_the_more_sheet_holds_the_keys.py, which fails on the old code at the first Tab) | Sixteen Tabs stay in the sheet; Escape closes it with nothing left inert |
| 7 | The Edge picks' EV pill read "+NaN% EV" where a prop had no EV, and "+-2.3% EV" for a held prop below zero | A game page's Edge picks and the Edge page's "Show all analyzed props anyway", every shape | medium | Found by a full-page read of a game at 390 (9 December), not by the sweep (its own mistake is below). The pill printed a "+" before whatever it was given; it now goes through signedPct like every other signed percent: a real minus, and a dash for a number that never arrived (147647ed, tests/test_the_edge_rows_read_like_the_book.py) | The widened leak check finds the old pill on a game page and nothing on the new one |
| 8 | The arena's Full screen did not hold, and held sideways the court was never seen whole. On a Sim Game full screen left 0.12 s after the press (the court is drawn again at every play), on a live game at the next poll; on an iPhone the button did nothing (no full screen for a page's element). In the page at 844 × 390 the floor stands 718 × 301 under a 64 px top bar, the score 220 px above it; at 667 × 375 the bars leave 245 px for a 257 px floor; hockey's rink stands 386 px where 326 show | Sim Games and live games, basketball (NBA, college, WNBA) and hockey; every shape, an iPhone held sideways most | medium | The press marks the arena's host, which is never drawn again, and the arena fills the window over the page, the whole floor or rink as large as the window lets it stand above its views; the browser's full screen, where it has one, is the whole document's, never drawn again either. Out by the same button, Escape, the browser's own way or another page (js/hoopscast.js and js/rinkcast.js `BIG`, their stylesheets; tests/test_the_arena_fills_the_window_and_holds.py, whose control shows the old way losing full screen at the poll's redraw). Shots at 844 × 390: docs/visual_audit/nba-sim-game-sideways__before.jpg and __after.jpg | Full view, whole and its way out on screen: the floor 778 × 326 and the rink 590 × 318 at 844 × 390, 667 × 279 and 563 × 303 at 667 × 375; held through every redraw; a desktop's document full screen, the floor 1,280 wide |
| 9 | With Bet it or a player's peek open, the keys stayed on what opened it and Tab walked on through the page under the scrim (the next card's door, its views, the next Bet it), never reaching a book | Every board's Bet it sheet and a player's peek (a name on a board), every shape, with a keyboard or a screen reader | medium | Found by the landscape-keyboard pass below, on a member's board (9 December): the More sheet's fault (6) again; each called itself a modal dialog. All three sheets now go through one helper, keysHold (js/app.js): everything beside the sheet inert, the keys started in it (Bet it's on its close button, so an Enter sends nobody to a book) and given back on closing to where they were (tests/test_the_bet_it_sheet_holds_the_keys.py and tests/test_a_players_peek_holds_the_keys.py, each with a control that walks the page). A player's game log, his charts and the level-up card started the keys inside but let Tab past their last control into the page and never handed the keys back on closing: they call the same helper (b81d5a28, 1fd956be; tests/test_a_players_log_and_charts_hold_the_keys.py, tests/test_the_level_up_card_holds_the_keys.py). The first visit's tour, the last sheet without it, started the keys on each step's button but let Tab past "Never show again" into the page: it holds them the same way from the moment it opens (9b13a359, tests/test_the_first_visits_tour_holds_the_keys.py, whose control walks the page) | The real board's probe after: the close, then the books, every Tab in the sheet; the three sheets of the first visit 4 bytes lighter than the More sheet's fix alone; the log and the charts load with their own files; the tour's eight Tabs stay in it, Escape gives the keys back to what opened it, and the first visit stayed inside its budget (393,204 of 393,216 bytes with the tour's hold) |

### The instrument's own mistakes, fixed in it

* **"+NaN% EV" passed by on every sweep.** The leak pattern wanted a space, a bracket, a colon or a dollar before a
  value that never arrived, and a sign is none of those. A plus, a minus (both kinds), a multiplication sign or a slash
  before it and an x after it now count; a word that merely contains the letters (Nana, BANANA) still does not
  (00aaf28c, tests/test_the_sweep_sees_leaks_and_faint_marks.py). Re-swept at 390 and 1440, signed in and out: the
  game page's pills (Fixed, 7) were the only ones.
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
| CLS 0.14 to 0.16 signed out on the home, the board and Best Parlays; in sweep H, 0.146 on every page signed out at 1440, and 1.0 with the More sheet open (also at 768 and 320 in the light theme) | desktop, and the More sheet | The paywall swap hides the top bar and the shell moves 64 px. Holding the bar's room risks flashing the paywall at a member before their plan is read; needs the plan read before first paint. Traced 9 December: about 0.75 s in, the wall hides the 64 px top bar and the whole shell moves up (0.146 on a desktop; up to 1.0 on a tablet with the More sheet open, by timing). Every signed-out shift left on the site is this one. The owner's decision: it changes how the paywall shows |
| Top bar icons reach 36 px sideways under 381 px (44 from 381 up) | the smallest phones | Six controls and the mark share 320 px, the icons 2 px apart. A wider row means the freshness stamp gives way first (DESIGN_QUEUE) |
| The calendar's day cells (35 × 46 at 320), the league buttons (38 wide at 320), the tablet's Ask pill (118 × 36) | phones, tablets | A seven-column calendar and eight flush league columns at 320; the pill clips its own sheen, so it keeps its box |
| CLS 1.0 on the NBA board signed out at 844 and 1440 | phone on its side, desktop | The paywall's swap for a signed-out reader (the same cause as the 0.14 rows above, the whole page this time); not reproduced outside the sweep's device emulation |
| The top bar at 200% text on a desktop: 361 px past the screen at 1440 (439 signed out), the account and theme buttons off it | desktop, Firefox's text-only zoom | The league tabs grow 473 → 732 px and every item in the bar's right-hand row but the search field is pinned at its size (`.slate-meta > * { flex-shrink: 0 }` from 1280 up). Media queries in px cannot see text zoom; a container query in em on the bar can (`@container (max-width: 79em)` would fire at 1440 only when the text is doubled, never at 1280 at its own size), letting the freshness chips and the Ask pill's words give way. Not shipped unattended: it puts layout containment on the sticky bar every page wears, which WebKit could not be checked for here. Page zoom at 200% keeps every control on the screen |
| The sign-up wall pans 16 px on a phone at 200% text | phones, signed out | Its members' table sets `.fl-twrap { overflow: visible }`, turning off the scroller its `rank-scroll` class gives every other table, and at 200% the table is 452 px. One line (`overflow-x: auto`) on the paywall's own page: the owner's |
| On the sign-up wall, the dock's "Create your free account" takes the keys while slid away (`.fsu-dock.away`) | desktops zoomed to 200%, signed out | The dock slides off when its card is in view but stays in the tab order; `inert` while away would take it out. The paywall's own page: the owner's |
| /img/books/manifest.json missing on the slip | every shape | The book logos' list is built on the box (the sweep serves the repository's web/ folder); the slip draws its tiles without it. To confirm on the box |
| WebKit | iPhones | Not installable in this container; the nightly job runs the same sweep in WebKit, red on a high finding. Its first result comes with the next nightly |
| Contrast | both themes | contrast.py (APCA) on the dark theme, re-run 9 December: every text pair clears the large or bold UI bar (Lc 45), body text clears 75. The win and loss colours (--good Lc 56 to 59, --bad 50 to 54) carry small bold chips (the tier chips, the new FanDuel and DraftKings marks, 11 px), under APCA's guidance for text that size. The light theme, measured the same morning with `contrast.py --light` (the palette it reads was there since September; this row had said otherwise): every ink on every ground clears WCAG AA 4.5:1, the closest --brand on --panel-3 at 4.69:1 |
| The Live tab's "more" note toggles under each panel (17 px tall) | tablets | The note's own toggle; the "why?" reach rule covers its other uses. Low |

### Taste (DESIGN_QUEUE)

**All five done, 9 December afternoon (the owner's yes to every taste item).** Each is ticked in docs/DESIGN_QUEUE.md
with its before and after, measured on the sweep's member boards, and each has a browser test with a control:

* Section titles: the home deck's head (which the one board lives inside) wears the house's 13.5 px at 700, as Edge, a
  game, Live and Most Likely do (12 px at 800 on a phone before). 4f426081.
* The share button: a player's page draws the site's button, as a game's does (11.5 px with a 4 px pad before).
  46c96372.
* The phone top bar: under 381 px a fresh freshness stamp gives way and the icon row's gap is 10, so every control
  owns the sweep's four probes at 320, 360 and 375 (the way home, the inbox and the account button missed before). A
  stale or failing stamp stays and the controls shrink around it. **The same measure found a fault on bigger phones:**
  the icon row clips its overflow, and where the stamp sits on one line (414 and 760 px) the row was 34 tall, so every
  icon's reach was cut to 34 up and down; the row now holds 5 px above and below its icons. 87a6807f.
* A phone on its side: a short screen of any width wears the board's phone layout, the art stands aside, and the
  legend and "Showing 16 picks" step aside. Most Likely's first pick 847 → 370 px at 844 × 390, 849 → 371 at 932 ×
  430. 4bc5cc78.
* A game page on a phone: the jump row comes straight after the hero and the markets' panels after it, in a card of
  their own: the row 1,176 → 670 px at 390 × 844 on a game with both panels. 4be435c6.

**One more fix that afternoon, found measuring the new chart:** the Edge page jumped 0.26 on a throttled desktop as its
board landed, two loads in three, with the new chart and the old alike. Its six placeholder cards stood in the grid
(#cards) while its picks land in the box above (#best-bets, after the record), so the box landing pushed 936 px of
placeholders off the screen. The box holds them now: 0.0008 to 0.0012 in three loads, 0.0047 on a phone (99c948fd).

The list as it was found:

* **Section titles in two sizes** (the drift check, 9 December): 11.5 px at weight 800 on the home and the boards,
  13.5 px at 700 on Edge, a game, Live, Most Likely and tonight's picks. One of them is the house style.
* **The share button in two sizes:** 11.5 px on a player's page, 13.5 px on a game's.

* **A phone on its side spends its first screen on chrome.** At 844 × 390 the top bar, the league row, the hero
  image and the page's chips fill the first screen of Most Likely and tonight's picks before the first pick shows
  (docs/visual_audit/nba-most-likely__dark-member.jpg, the third frame). The hero could stand aside on a short
  landscape screen. A Sim Game held sideways has its arena's full view now (Fixed, 8).
* **A game page on a phone reaches its jump row 1.6 screens down.** At 390 × 844, a member's NBA game: the score and
  its lines take 659 px, the crowd (242 px) and Where the money is going (336) follow, the jump row starts at 1,330 px,
  and the matchup scan (1,737 px) stands between it and the Edge picks at 3,328 px (3.9 screens). The row is the
  books' event-page segments, which they keep at the top; on a phone it could come straight under the lines.
* **The top bar's icon row** at 381 to 760 px: the freshness stamp could give way first so each icon gets a 44 px box.

### Contact sheets

docs/visual_audit/: each page's first screen at 320, 390, 844 (a phone on its side), 768 and 1440, as a member in the
dark theme, from sweep G (`rendercheck.py --sweep` writes one for every page it shoots, OUTDIR/sheets): the home,
tonight's picks, a game, Most Likely, Best Parlays, the Record, the Simplified view and the NHL dashboard.
