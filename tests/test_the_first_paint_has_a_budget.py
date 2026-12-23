"""The first visit has a byte budget, and the first screen is not left waiting.

Audit 2026-09-30, P1-11 / F-3 / O15 (roadmap #32). One 460 KB-gz script
plus a 152 KB-gz chart library loaded synchronously before the first paint;
the Home hero was `loading="lazy"`; fonts waited for the stylesheet; board
art and fonts carried no cache lifetime; 13 MB of unreferenced renders sat
under the web root; the venue art shipped as 150-510 KB JPEGs. Measured
2026-09-30 after this change: app.js trims to 453 KB gz and the boot path
(index + styles + visuals + app + teams) to ~580 KB, from ~730 KB.

Splitting the standalone views out of app.js — the rest of the audit's
<400 KB target — is the multi-day part of #32 and is not done here; this
budget is what stops the number growing back meanwhile.
"""

import gzip
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
WEB = ROOT / "web"
HTML = (WEB / "index.html").read_text()

#: KB, gzip -9 of the TRIMMED copy (engine/shrink), i.e. what a phone gets.
#: app.js was raised 2026-10-03 from 470 by the NHL team page and the Edge
#: Hunter panel (~1 KB). The first visit came DOWN the same day, 603 -> 590:
#: index.html is served without its comments now (29 -> 11 KB gz), and the
#: budget keeps the saving rather than spending it.
#: 472 -> 476 on 2026-10-04 by the pick page's case section (pickCaseHTML:
#: the facts sorted for the bet, the corners they see, the back-and-forth
#: script — ~2.5 KB), the change Ethan asked for that day.
#: 476 -> 477 on 2026-10-04 by Ethan's "do all of it" list: the research
#: box, the price-move alert, the why line on Most Likely rows and the
#: Record page's "This week" card (+0.6 KB gz together).
#: 477 -> 478 on 2026-10-06 by the Status page's Kalshi trader card
#: (kalshiCardHTML: mode, today's orders, record, the Pikkit link —
#: +0.37 KB gz; the file sat 0.14 KB under 477 before it).
#: 478 -> 479 on 2026-10-06 by the Verify page (renderVerify: the chain's
#: anchors with their OpenTimestamps proofs and each day's sealed picks —
#: +1.07 KB gz), Ethan's "do 2" the same evening.
#: 479 -> 480 on 2026-10-06 by Bet it and the Discord page (betItHTML on
#: the pick page, the Most Likely cards, the Edge rows and the Pick of the
#: Day; the site-posted channels and the latest #record posts). Told to Ethan.
#: 480 -> 485 on 2026-10-06 by the Feed (Ethan: "a social page where users
#: can make parlays and share them … a tail button … likes … comments … a
#: bio"): renderFeed, the post cards, the Tail box, comments and the
#: profile — +4.3 KB gz. Told to Ethan.
#: 485 -> 481 on 2026-10-07: the Feed moved out to js/social.js, loaded on
#: first use like the chart library (Ethan: "a full social feature …
#: profiles for users" — 13 KB gz that no first visit should carry). What
#: stays is the loader, the route and two icons. Told to Ethan.
#: 481 -> 483 on 2026-10-07 by the Bet it sheet (Ethan, from their phone, at
#: a black panel: "a box with … all the sportsbooks logos that we offer"):
#: the book table with each book's colours, the tile renderer and the
#: sheet that opens on its own layer — +1.35 KB gz. Told to Ethan.
#: 483 -> 484 on 2026-10-07 by the Watch button (Ethan: "link you to
#: whatever streaming service is hosting that game"): the table of where
#: each carrier streams and the button on the live card and the
#: play-by-play page — +1.2 KB gz. Told to Ethan.
#: 484 -> 485 on 2026-10-07 by the second Bet it/Watch pass (Ethan: "real
#: Sportsbook logos … whatever else u think to add"): the icon manifest
#: reader, the best-price and your-book tags, Watch before kickoff on the
#: game page — +0.3 KB gz. Told to Ethan.
#: 485 -> 486 on 2026-10-07 by Watch linking to the game itself (MLB.TV
#: and Gameday by gamePk, ESPN Gamecast by event id) and team search for
#: every league (Ethan: "all sports should be able to search teams") —
#: +0.3 KB gz. Told to Ethan.
#: 486 -> 487 on 2026-10-08 by the Gamecast's door (Ethan, with ESPN's
#: app on a live game: "I want the page to look like ESPN's app"): the
#: tab set, the loader and the hero's record and carrier — the rooms
#: themselves load on first use (js/gamecast.js, css/gamecast.css), so a
#: first visit carries none of them. +0.4 KB gz. Told to Ethan.
#: 487 -> 489 on 2026-10-09 by the lag fixes (Ethan: "the site feel super
#: laggy and not feeling snappy or quick", then "switching pages will also
#: take a couple seconds"): one settle pass per frame instead of four
#: whole-page observers, the league memory that redraws a sport at once,
#: the off-screen pages drawn when opened, the remembered date formatters
#: and the phone-sized renders' chooser — +2.0 KB gz of code that makes
#: every page cheaper to run. Told to Ethan.
#: 489 -> 490 on 2026-10-09 by the first-visit pass (Ethan: "now make the
#: first visit to a sport faster too … everything needs to be faster"):
#: the other leagues' light copies fetched while idle, the whole board
#: asked for alongside the light one, paid files shared and never asked
#: for twice — +1.0 KB gz. The dead-code sweep that would have paid for
#: it found 0.6 KB in three functions, two of them pinned. Told to Ethan.
#: 490 -> 492 on 2026-10-11 by the password work (Ethan: "put in your
#: password twice ... add an option for forget a password"): the second
#: password box and its match check, Enter-to-submit, the Forgot password
#: links, and the reset page's three states — +1.86 KB gz (489.61 ->
#: 491.47). Told to Ethan.
#: 492 -> 493 on 2026-10-12 by Ask's parlay grader (Ethan: "users can upload
#: a screenshot of there parlay and it will rank it"): the attach sheet's
#: upload row, the loader and the graded turn — +0.41 KB gz (491.996 ->
#: 492.407). The upload and the card load on first use (js/slip.js,
#: css/slip.css). Told to Ethan.
#: 493 -> 494 on 2026-10-13 by the profit calendar opening on this month
#: (Ethan: "the mlb profit calander isn't updating, it's stuck on
#: September"): the month we are in drawn even with nothing settled, and
#: the line saying whether its bets are waiting on results or none was
#: placed — +0.28 KB gz (492.892 -> 493.175). Told to Ethan.
#: 494 -> 495 on 2026-10-13 by the UFC card's line read (Ethan: "ufc is
#: missing stuff"): one line on the pick and pass cards saying where the
#: bout's line opened and where it is now, from the snapshots stored since
#: 2026-08-10 — +0.05 KB gz (493.983 -> 494.032), the file
#: having sat 17 bytes under 494. Told to Ethan.
#: 495 -> 496 on 2026-10-15 by the Toolbox and the report card (Ethan, of
#: sixteen ideas: "do every one for every sport"): the loader, the page's
#: door and the report card's slot in My Bets. The tools themselves load on
#: first use (js/extras.js, css/extras.css) — +0.31 KB gz (494.883 ->
#: 495.197). Told to Ethan.
#: 496 -> 497 on 2026-10-19 by the game report (Ethan: "I want a full layed
#: out detailed explanation for every nfl game just like how the report
#: is"): the loader, the stand-in line, the fallback to the old page when
#: it fails, and the game page stepping the scan and the plan's narrative
#: aside for it — +0.61 KB gz (495.502 -> 496.109). The report itself, 3 KB
#: gz with its styles, loads on first use (js/report.js, css/report.css);
#: drawn here it was +1.18. Told to Ethan.
#: 497 -> 498 on 2026-10-22 by fantasy reading the NFL board (Ethan: "make
#: sure we wrap that into it how it should be"): the loader, the week on
#: each lineup row, the dossier's hook and the full profile keeping its
#: "This week" block, which it used to drop — +0.64 KB gz (496.483 ->
#: 497.122). The room, the pickups and the notes load on first use
#: (js/fantasyweek.js, 5.6 KB gz); drawn here they were +3.5. Told to Ethan.
#: 498 -> 499 on 2026-10-23 by the iPhone Duo (Ethan: "Make app work
#: seamlessly with iPhone duo ... The big screen we can do a desktop sort of
#: view"): the open screen's shape, shared by the header, the phone test and
#: the drawer, and the block at the top of the screen kept in place across a
#: fold — +0.97 KB gz (497.965 -> 498.938). Told to Ethan.
#: 499 -> 500 on 2026-10-24 by every fold and flip (Ethan: "make it unique
#: for that phone"): the list beside its pick on a wide open screen, the
#: Fold's near-square inner screen as an open shape, and the split dropped
#: when the screen folds — +0.30 KB gz (498.938 -> 499.24). Told to Ethan.
#: 500 -> 460 on 2026-10-24 — DOWN, and kept down. Ethan's "build
#: everything" (docs/IDEAS.md, "split app.js further"): the Fantasy room
#: (draft kit, mock draft, cheat sheet, waivers, the calendar, the league
#: desks — 186 declarations, chosen by TypeScript's own reading of which
#: ones nothing outside Fantasy calls) moved to js/fantasy.js, loaded on
#: first use, as Rocket Radar did to js/memes.js. 493.6 -> 450.5 KB gz.
#: 460 -> 290 on 2026-10-24 — DOWN again, and kept down. Ethan's "keep going
#: and finish everything": the Record page (js/record.js), the game, pick
#: and play-by-play pages (js/detail.js), the account pages (js/account.js)
#: and the rest of the More menu (js/more.js) load on first use, each
#: chosen the same way and checked to run on top of app.js
#: (tests/test_app_loads.py). 450.5 -> 284.2 KB gz.
APP_JS_BUDGET_KB = 290
#: 590 -> 591 on 2026-10-04 by the NHL play-by-play rows and the Live tab's
#: NHL chip fix (+0.17 KB gz; the boot path sat 43 bytes under 590).
#: 591 -> 592 on 2026-10-04 by the same four (+0.27 KB gz on the boot path).
#: 592 -> 594 on 2026-10-06 by the Verify page: its section in index.html
#: and renderVerify in app.js, +1.2 KB gz on the boot path together.
#: 594 -> 595 on 2026-10-06 by Bet it and the Discord page: the same
#: JavaScript as the app.js bump above plus their styles. Told to Ethan.
#: 595 -> 596 on 2026-10-06 by the Bet it box (every book that has the bet,
#: Ethan: "a box that shows all the different sports books"). Told to Ethan.
#: 596 -> 601 on 2026-10-06 by the Feed: the JavaScript in the app.js bump
#: above plus its styles and its section (+4.6 KB gz). Told to Ethan.
#: 601 -> 596 on 2026-10-07: its JavaScript and styles now load on first
#: use (js/social.js, css/social.css). Told to Ethan.
#: 596 -> 597 on 2026-10-07 by one profile for the whole site (Ethan: "it
#: should all be one main profile"): the top-bar chip in the profile's
#: colour, the Account page as the profile, the streak board's name. +0.3
#: KB gz after Social's own icons moved out of app.js to pay for most of
#: it; the boot path sat 0.03 KB under 596 before. Told to Ethan.
#: 597 -> 599 on 2026-10-07 by the Bet it sheet: the app.js bump above
#: plus the sheet's and the tiles' styles (+1.1 KB gz all told). Told to Ethan.
#: 599 -> 600 on 2026-10-07 by the Watch button: the app.js bump above
#: plus its styles. Told to Ethan.
#: 600 -> 601 on 2026-10-07 by the same pass. Told to Ethan.
#: 601 -> 602 on 2026-10-07 by the app.js bump above (Watch to the game,
#: team search in every league). Told to Ethan.
#: 602 -> 603 on 2026-10-08 by the Gamecast's door: the app.js bump above
#: and the hero's two rules (the record, the carrier). The rooms' own
#: styles load with the module (css/gamecast.css). Told to Ethan.
#: 603 -> 605 on 2026-10-09 by the lag fixes: the app.js bump above
#: (+2.0 KB gz) and the head's connection hints for the picture hosts.
#: Told to Ethan.
#: 605 -> 606 on 2026-10-09 by the first-visit pass: the app.js bump
#: above. Told to Ethan.
#: 606 -> 608 on 2026-10-11 by the password work: the app.js bump above
#: plus the reset page's section and styles (605.87 -> 607.89 KB gz).
#: Told to Ethan.
#: 608 -> 609 on 2026-10-11 by the spots and the incentive tracker (Ethan:
#: "all of it"): the card's Spot, Milestone and Incentive lines with the
#: report's link, and the Milestone watch list (607.88 -> 608.20 KB gz).
#: Told to Ethan.
#: 609 -> 610 on 2026-10-12 by the lapse lock (Ethan: a failed payment or
#: a cancellation "should lock them too the paywall screen"): the open
#: tab's wall recheck and the paywall's lapse banner, after its sentence
#: moved to the server to pay for part of it (608.80 -> 609.18 KB gz).
#: Told to Ethan.
#: 610 -> 611 on 2026-10-13 by the profit calendars (Ethan: "the mlb profit
#: calander isn't updating, it's stuck on September", then "There should
#: be a profit calendar for both edge bets and most likely bets for all
#: sports"): this month drawn with its empty line, then the Edge bets |
#: Most Likely switch and its styles (609.37 -> 610.10 KB gz; app.js
#: 492.89 -> 493.60, inside its 494). Told to Ethan.
#: 611 -> 612 on 2026-10-14 by the fight card's Pick of the Day (Ethan, "do
#: 1-11", to "A Pick of the Day for the UFC card?": yes): the card drawn
#: under the UFC banner on a BET day, after two of the UFC page's empty
#: comment slots were folded away to pay for most of it (610.998 -> 611.007
#: KB gz, the boot path having sat 2 bytes under 611; app.js 494.489 ->
#: 494.498, inside its 495). Told to Ethan.
#: 612 -> 613 on 2026-10-15 by the Toolbox: the app.js bump above plus its
#: sidebar row and page section (611.803 -> 612.246 KB gz). Told to Ethan.
#: 613 -> 614 on 2026-10-19 by the game report: the app.js bump above
#: (612.551 -> 613.158 KB gz); its styles load with it (css/report.css).
#: Told to Ethan.
#: 614 -> 615 on 2026-10-22 by fantasy reading the NFL board: the app.js
#: bump above and the week's eight style lines (613.548 -> 614.263 KB gz).
#: Told to Ethan.
#: 615 -> 616 on 2026-10-23 by the bigger lines under every Most Likely pick
#: (Ethan: "If we know a player can do well we should be recommending the
#: higher line"): the fold's renderer, the guard that keeps a fold inside a
#: card from opening the pick, and its seven style rules — +0.59 KB gz
#: (614.606 -> 615.197). app.js stays inside its 498 (497.466 -> 497.965)
#: once the fold's footnote was cut to one line. Told to Ethan.
#: 616 -> 617 on 2026-10-23 by the iPhone Duo: the app.js bump above, the
#: open shell's overrides, the short front screen's and the header date's
#: (615.197 -> 616.506 KB gz). Told to Ethan.
#: 617 -> 618 on 2026-10-24 by every fold and flip: the app.js bump above and
#: the layouts for each shape — the list beside its pick, the panes at a
#: book-folded hinge, Flex Mode's deck, the cover glance and the narrowest
#: cover's card (616.506 -> 617.545 KB gz). Told to Ethan.
#: 618 -> 580 the same day, for the same split: the first visit is
#: 620 -> 570 KB gz.
#: 580 -> 405 the same evening, for the rooms split above: the first visit
#: is 570 -> 398.9 KB gz.
#: 405 -> 390 the same night, when each room's styles moved out of
#: styles.css with its code (css/record.css, detail, account, more):
#: styles.css 73.1 -> 56.6 KB gz, the first visit 398.9 -> 382.6.
#: 390 -> 391 on 2026-10-28, for two things Ethan asked for on the boards
#: the first page draws: each Most Likely tier in its colour, and the whole
#: pick card opening its pick. Twelve dead style rules came out to pay for
#: the first (399,341 B with 19 to spare); the second's listener does not
#: fit in what is left (399,421 B, 61 over). Told to Ethan.
#: 391 -> 392 the same evening, for the locks Ethan asked for on a free
#: account's menu ("show all these buttons locked too besides the ones a
#: free account can access"): the sheet's pills wear the sidebar's lock and
#: the tools and the board's tabs get one (400,456 B, 72 over 391; nothing
#: dead was left in styles.css to pay for it). Told to Ethan.
#: 392 -> 388 on 2026-10-29: the Market Scanner moved to js/more.js with
#: every helper only it uses (418 lines), and the budget keeps the saving
#: rather than spending it. Measured with the Scanner's new list of props a
#: book prices past the sharp book's fair (which alone was 315 B over the
#: old 392): 401,572 -> 395,689 B.
#: 388 -> 386 on 2026-10-29, DOWN again, for Ethan's "do all 3": the
#: Methodology and Verify pages moved to js/more.js (4.0 KB gz), which paid
#: for the Pick of the Day's board line on a NO BET day (+0.26 KB) and the
#: race page's menu row, section, stub and Features line (+0.34 KB) — the races themselves
#: load on first use (js/race.js, css/race.css). 397,297 -> 393,892 B, and
#: the budget keeps the rest of the saving.
#: 386 -> 381 on 2026-10-30, DOWN, in the audit: the Features page's list
#: (FEATURES, 13.6 KB of text) moved to js/more.js with the page that draws
#: it, which paid for the free Pick of the Day's page wiring and left the
#: first visit 394,149 -> 389,157 B; the budget keeps the saving.
#: 381 -> 382 on 2026-10-31, for three things Ethan asked for on boards the
#: first page draws ("those bets need to show up on the long shot page";
#: "update our current record on the site ... with the respected units"):
#: every first-scorer board's unpriced games with our top three and the price
#: that makes each a pick, one renderer for the NBA's first basket, and the
#: record's tiles for the picks we stake (390,941 B, 797 over 381). The
#: pre-rule Combined and Most Likely tiles stay for a record written before
#: the rule (176 B of it); nothing else on the first page is dead. Told to
#: Ethan.
#: 382 -> 374 on 2026-10-31, DOWN, for Ethan's "get rid of the parlay button
#: and the parlay feature" and "remove the high confidence button": Parlay
#: Mode, the + Parlay card buttons, the do-it-yourself slip and its dock, the
#: old screen's tickets and their share card, and High Confidence with its
#: Filters fold left the first page. The Parlays page that replaced them is
#: one small renderer (its Record section rides in js/record.js, loaded on
#: first use). 390,941 -> 382,110 B; the budget keeps the saving.
#: 374 -> 375 on 2026-11-01, for Ethan's "splitting the startups": the
#: board draws the page on screen first and the other pages' blocks after,
#: the venue pictures ask their screen size once, and the settle pass paints
#: the venue bands once (Home's first load at phone speed: 624 -> 273 ms of
#: blocked time). 164 B gz of code, 40 B over 374 (382,849 -> 383,013 B);
#: the two helpers the dependency map found unreferenced are both pinned by
#: tests as documented rules, so nothing dead was left to pay for it. Told
#: to Ethan.
#: 375 -> 376 on 2026-11-02, for Ethan's "after being on the site for a
#: while, the headshots will disappear": a face that has loaded is drawn
#: already up when the board redraws, and one that misses waits behind its
#: helmet and is asked for again (visuals.js FACES COME BACK). 1,135 B gz of
#: code in visuals.js, which draws every face on the first page
#: (383,228 -> 384,374 B, 374 over 375). It cannot load later: a face that
#: misses as the page opens is the case it exists for. Told to Ethan.
#: 376 -> 377 on 2026-11-05, for Ethan's 7pm NBA games that tipped at 7:10:
#: "They showed 7pm on the site but didn't start till around 7:10" — their
#: picks left the board at the printed time while the Live tab waited for
#: the tip. 767 B gz of code in app.js (freshTipState, tipTeams, tipWatch;
#: the kickoff parse moved, not added): 384,995 -> 385,762 B, 738 over 376.
#: It cannot load later: the first board drawn is the one it decides.
#: 377 -> 378 on 2026-11-05, for Ethan's iPhone Duo with the tab bar circled
#: halfway up Home, under "Sort: Start Time": "the menu bar is moving
#: around fix that". The sort's wheel, like the keyboard, carried the fixed
#: bar up the screen; the bar now steps aside while a picker or keyboard
#: is up and comes back at the foot (boot.js and styles.css, THE BAR AND
#: THE PICKER). 316 B gz, cut from 404 by reading each field's type as the
#: browser does and folding the rule into the strip's phone block:
#: 385,762 -> 386,078 B, 30 over 377. It cannot load later: the first
#: page drawn holds the sort. Told to Ethan.
#: 378 -> 379 on 2026-11-14, for Ethan's Live tab with 23 college games on
#: ("clicking the play feed button throws an error and glitches the
#: page") and the fixes that came with it: the league chips' handler kept
#: to the league chips, college's halves (halfPeriod), NCAAB for CBB on
#: every line (lgCode, which also folded eleven copies of the same
#: expression and paid for most of this), and a school below Division I
#: named by its own abbreviation, not "espn:<id>", on the live card and in
#: its plays. 387,072 -> 387,093 B, 21 over 378. It cannot load later: the
#: Live tab's cards are the first page drawn there. Told to Ethan.
#: 379 -> 380 on 2026-11-15, for Ethan's open Duo with the game chat bar
#: circled halfway up NE @ DET's game page: "fix how this game chat bar gets
#: stuck on the middle of the screen". Every pinned layer had ridden up as
#: one, and a field taken out of the page with the keyboard up tells nobody,
#: so nothing put them back. The screen's own viewport is now read after the
#: page moves, and a page still marked as typing, or a screen standing away
#: from the page, is settled (boot.js, THE PINNED LAYERS COME BACK TO THE
#: SCREEN). 276 B gz, folded into the picker's block (its field test, its
#: wrapper, one nudge for both): 388,037 -> 388,313 B, 217 over 379. It
#: cannot load later: the bars it puts back are on the first page drawn, and
#: the picker's nudge is now this one. Told to Ethan.
#: 380 -> 381 on 2026-11-15, for Ethan on a player's page opened from a name
#: in a game report: "There's no button to take me back to the previous page
#: I was on … there's a lot of pages that we lead to, but there's never a
#: back button". THE WAY BACK (app.js): the tap read before any handler moves
#: the page, the entry that carries where it came from, the one bar every
#: page a link opens wears, and the search's words coming back. 1,591 B gz:
#: 388,343 -> 389,955 B, 835 over 380. It cannot load later: the first tap
#: on the first page drawn is the one it has to read. Told to Ethan.
#: 381 -> 382 on 2026-11-15, for Ethan on the live NE @ DET page: "the
#: wording in the live play by play screen is confusing and doesnt make much
#: snese and is lacking detail of whats happening". THE PLAY AS ONE LINE
#: (app.js footballLine): who did what, where the pass went or the gap the
#: run took, who made the sack or broke up the pass, a flag's foul and who
#: drew it, and a kickoff's row under the side that kicked it. 1,154 B gz:
#: 389,963 -> 391,117 B, 973 over 381. It cannot load later: every play row
#: is drawn by playsHTML, which the Live tab's play feed and the
#: play-by-play page both use from the first page drawn. Told to Ethan.
#: 382 -> 383 on 2026-11-15, for the live NE @ DET page reading "On 1st & 5
#: from the NE 5": the feed gives goal to go its yards, so a row now says
#: "1st & Goal" when the line to gain is the goal line, and a kick's row
#: never calls a lone returner the kicker. The line composer was trimmed
#: for it (one branch for both kicks, the title's own word reused, no
#: filters the feed makes needless): 391,117 -> 391,171 B, 3 over 382.
#: It cannot load later: the same rows, playsHTML's. Told to Ethan.
#: 383 -> 384 on 2026-11-16, for Ethan on a finished Pacers at 76ers page:
#: "when a game is already over ... show ... if these props won or lost and
#: if the parlays won or lost and what legs won and lost". WHAT HAPPENED,
#: ON A FINISHED GAME (app.js pickResult and its ribbon, styles.css
#: .pr-res): every card that draws a pick wears its result once its game is
#: final, graded off the journal's numbers (engine/gameresults). 1,720 B gz:
#: 391,318 -> 393,038 B, 846 over 383. It cannot load later: the board's
#: cards for a game that has finished are on the first page drawn. Told to
#: Ethan.
#: 384 -> 385 on 2026-11-16, for Ethan: "we should have a page like the most
#: likely bets page but all game report parlays and bets". REPORT PICKS: its
#: page lives in a room (js/reportpicks.js, css/reportpicks.css, loaded when
#: opened), and what boots is only its door: the sidebar button and the
#: phone menu's copy of it, its empty section, the room stub and the page in
#: the views' lists (app.js), with the Tonight tab's rows and the Pick of
#: the Day wearing a finished game's result (deckPickRow) that went in the
#: same night. 256 B gz: 393,038 -> 393,294 B, 78 over 384. Told to Ethan.
#: 385 -> 386 on 2026-11-16, for Ethan: "when you click on a menu then leave
#: the app and come back, it closes the menu and doesn't save ur spot on the
#: page so fix that." YOUR PLACE OUTLASTS LEAVING THE APP (app.js foldsApply,
#: placeKeep, placeRestore): every fold the reader opens is remembered and put
#: back on every redraw with the scroll it took, and the place is written down
#: when the app is put away and gone back to after a reload. 1,322 B gz:
#: 393,466 -> 394,788 B, 548 over 385. It cannot load later: a reload's place
#: is put back on the first page drawn, and every redraw on every page reopens
#: its folds. Told to Ethan.
#: 386 -> 387 on 2026-11-17, for Ethan, circling the pick page a search card
#: had opened: "when you search a player it will just show there name and
#: headshot then the user had too click on there name and it will pull them
#: to the actual player page." A SEARCH LISTS NAMES (app.js searchListHTML,
#: searchRowHTML; styles.css .psr-*), and the player page's market card has
#: the pick page's Bet it and Ask (profileActsHTML, .prof-acts). The old
#: Profile and Roster rows went with it. 264 B gz: 395,528 B, 264 over 386.
#: It cannot load later: the list is drawn under the search box the moment a
#: letter is typed, and a list in a room would wait for that room first.
#: Told to Ethan.
#: 387 -> 388 on 2026-11-17: changing league on a player's page left the
#: address at #player/<name>, so a reload or a shared link opened that name
#: in the new league (app.js, the league buttons' handler: the hash goes back
#: to #players with ?sport=). 18 B gz: 396,296 B, 8 over 387. It cannot live
#: in the player page's room: the page's own watcher sees a board with no
#: page in it while a cold address is still being looked up, and would send
#: that address back to the list. Told to Ethan.
#: 388 -> 385 on 2026-11-18, DOWN, in walk 11: the Record page's verdict (its
#: tiles, the two books beneath it, the pooled line, the money split) and the
#: reliability diagram moved to js/record.js, the only file that draws them
#: (355 lines). That paid for a pick card's injury return said as a day
#: ("est. return Sun, Nov 29", not "expected back 2026-11-29") and left the
#: first visit 397,299 -> 393,654 B; the budget keeps the saving.
#: 385 -> 384 on 2026-11-18, DOWN, in walk 14: the profit calendar (its month
#: grid, its two books and their switch) moved to js/record.js, the only file
#: that draws it, with the fix that opens it on the book that has settled days.
#: The first visit went 393,732 -> 392,085 B; the budget keeps the saving,
#: rounded up to the kilobyte as the last one was.
#: 384 kept on 2026-11-19, TRIMMED UNDER IT rather than raised (Ethan, asked
#: whether to raise the first visit's budget or trim it, with 856 B left:
#: "probably trim it"): the Alerts page's watch list, its feed, the friends'
#: inbox, the fighter column and their helpers moved to js/more.js and a
#: pressure cell to js/detail.js, the only files that draw them. The first
#: visit went 392,360 -> 387,722 B, and the budget keeps the room (5.4 KB)
#: for what comes next.
#: 384 kept on 2026-11-24, TRIMMED UNDER IT again (steps ADT-ADY put a finished game's close and the board's
#: begun/decided words on the boot path, 115 B over): venueMark, teamStatsHTML and pmxHeroHTML moved to
#: js/more.js, the only file that draws them. The first visit went 393,331 -> 392,336 B.
#: 384 kept on 2026-11-25, TRIMMED UNDER IT again (steps AFK and AFN put a player page's waits and its charts'
#: hold on the boot path, 158 B over once compacted): teamLeadersHTML moved to js/more.js, the only file that
#: draws it. The first visit went 393,374 -> 393,189 B.
#: 384 kept on 2026-11-29, TRIMMED UNDER IT again (step AIW's "Priced above our number" tag on the Most Likely
#: list, 75 B over with 17 B left): the tag's words now travel with the row from engine/likelyboard, and pbpGroups
#: moved to js/detail.js, the only file that draws it. The first visit went 393,291 -> 392,787 B.
#: 384 kept on 2026-12-01, TRIMMED UNDER IT again (the Sim Games tab: its menu row, its page and its address, 101 B
#: over): opening a game's page is two lines on the boot path, and the rest of it (reading the league out of the
#: address, the tab's reset to the list) moved to js/simgame.js, the room that draws the page. The first visit
#: went 393,317 -> 393,191 B.
#: 384 kept on 2026-12-02, TRIMMED UNDER IT again (the installed app asking for a new version at every open and
#: after a fault, 326 B over): the game page's picks rail (pbpPropsHTML and its seven helpers) moved to
#: js/detail.js, the only file that draws it. The first visit went 393,542 -> 391,948 B.
#: 384 kept on 2026-12-07, TRIMMED UNDER IT again (the Simplified View's switch, its first-paint rules and the
#: menu's two views, with the tab rows' hold, 932 B over): the game page's park (pbpParkHTML) moved to
#: js/detail.js, the sign-in fields (acctFieldsHTML) to js/account.js and the price tape (pmTapeSVG) to js/more.js,
#: the only files that draw them. The first visit went 394,148 -> 393,131 B.
#: 384 kept on 2026-12-07 again, TRIMMED UNDER IT (the Over/Under page: its menu row, its page and the fourth button
#: on each Picks page's switch, 216 B over): the batted ball's tiles (pbpBattedHTML) and the park's facts
#: (pbpParkFactsHTML) moved to js/detail.js, the only file that draws them. The first visit went 393,432 -> 392,815 B.
#: 384 kept on 2026-12-08, TRIMMED UNDER IT again (the Live tab's read asked ahead and the tab rows' ground once
#: pinned, 152 B over): the runners on base (pbpBasesSVG) and the park photograph (pbpPhotoHTML) moved to js/detail.js,
#: the only file that draws them. The first visit went 393,368 -> 392,893 B.
#: 384 kept on 2026-12-08 again, TRIMMED UNDER IT (the main record's parts: everythingTotals and its tile on the
#: Record page, Home and the masthead, 524 B over): the play on the field (pbpPlaySVG) and the batted ball's flight
#: (pbpArcSVG) moved to js/detail.js, the only file that draws them. The first visit went 393,740 -> 392,609 B.
#: 384 kept on 2026-12-08 once more, TRIMMED UNDER IT (the December audit's thumb reach on a touch screen, the
#: signed-out desktop bar's fit and the page's floor at every width, 342 B over): three "why?" rules a later one
#: overrode went (its old padding and reach, and the retired dagger), the play's height up the field (pbpFieldY) and
#: the wind's words (pbpWindWord) moved to js/detail.js and the board's props for Ask (propsRows) to js/ask.js, the
#: only files that use them. The first visit went 393,558 -> 393,190 B.
#: 384 kept on 2026-12-09, TRIMMED UNDER IT (the Simplified View decided in js/boot.js before the first paint, 37 B
#: over): the header tuck's media query (HEADER_TUCK_MQ), unread since its code went on 7 December, went. The first
#: visit went 393,253 -> 393,210 B.
#: 384 kept on 2026-12-09 again, TRIMMED UNDER IT (the Live tab's every bet in the owner's order: its SGPX parlays and
#: long shots panels, 211 B over): the ball's spot on the football field (pbpFieldPosHTML) moved to js/detail.js, the
#: only file that draws it. The first visit went 393,427 -> 392,586 B.
#: 384 kept on 2026-12-09 a third time, ROOM MADE FOR EVERY PROP CARD'S CHART (the boards' cards draw the chart the
#: player page's market cards draw, with its line to move: app.js pickChart): the play-by-play's numbers only the game
#: page reads (PBP_FIELD, PBP_PLAY_HUE, PBP_BASES, PBP_WIND) moved to js/detail.js and the chat's room key (pfRoom) to
#: js/chat.js. The first visit went 392,772 -> 392,563 B.
#: 384 kept on 2026-12-14, TRIMMED UNDER IT (the open Duo's list pane wearing a phone's blocks, its chat a button
#: and its page clear of the strip, 485 B over): the Sleeper league's fetch and its two panels (sleeperGet,
#: renderSleeperZone, renderSleeperPanel) moved to js/fantasy.js, the only file that calls them. The first visit
#: went 393,701 -> 391,442 B.
#: 384 kept on 2026-12-23, TRIMMED UNDER IT (visits counted by who sent them and when somebody comes back, people by the
#: hour, and the opening question asked again when the server is busy, 838 B over): the ESPN half of the linked leagues
#: (renderFflEspn, espnConnectHTML, fflLinkedHTML) moved to js/account.js, the only file that draws it. The first visit
#: went 394,054 -> 393,157 B.
BOOT_BUDGET_KB = 384


def _gz_trimmed(rel: str) -> int:
    from engine import shrink
    text = (WEB / rel).read_text()
    if rel in shrink.FILES:
        text = shrink.trimmed(rel, text)
    return len(gzip.compress(text.encode(), 9))


def test_app_js_stays_inside_its_budget():
    kb = _gz_trimmed("js/app.js") / 1024
    assert kb <= APP_JS_BUDGET_KB, f"app.js is {kb:.0f} KB gz trimmed — over {APP_JS_BUDGET_KB}"


def test_the_boot_path_stays_inside_its_budget_and_carries_no_chart_library():
    scripts = re.findall(r'<script src="([^"]+)"', HTML)
    assert not any("apexcharts" in s or "echarts" in s for s in scripts), \
        "a chart library is back in the boot path"
    total = _gz_trimmed("index.html") + _gz_trimmed("css/styles.css")
    for s in scripts:
        rel = s.split("?")[0]
        total += _gz_trimmed(rel) if (WEB / rel).exists() else 0
    kb = total / 1024
    assert kb <= BOOT_BUDGET_KB, f"the first visit is {kb:.0f} KB gz — over {BOOT_BUDGET_KB}"


def test_apex_loads_on_first_use():
    vis = (WEB / "js" / "visuals.js").read_text()
    i = vis.index("function mountGlossCharts(")
    body = vis[i:vis.index("\n}\n", i)]
    assert "loadApex()" in body and 'querySelector("[data-gloss-curve]")' in body
    assert 's.src = "vendor/apexcharts.min.js"' in vis


def test_the_hero_is_eager_and_the_body_font_is_preloaded():
    app = (WEB / "js" / "app.js").read_text()
    for fn in ("potdBallArt", "potdVenueArt"):
        i = app.index(f"function {fn}(")
        body = app[i:app.index("\n}\n", i)]
        assert 'fetchpriority="high"' in body and 'loading="lazy"' not in body, fn
    # The UI face since the blend (2026-10-27): Inter, every weight in one file.
    assert '<link rel="preload" href="fonts/inter.woff2" as="font"' in HTML
    assert HTML.index('rel="preload"') < HTML.index('rel="stylesheet"')


def test_art_and_fonts_are_cached_and_the_inbox_is_not_served():
    caddy = (ROOT / "deploy" / "Caddyfile").read_text()
    assert '@img path /img/*' in caddy and 'header @img Cache-Control "public, max-age=604800"' in caddy
    assert 'header @fonts Cache-Control "public, max-age=31536000, immutable"' in caddy
    assert "@incoming path /img/venues/incoming/*" in caddy and "respond @incoming 404" in caddy


def test_every_venue_variant_has_its_webp_and_the_page_asks_for_it():
    variants = WEB / "img" / "venues" / "variants"
    jpgs = sorted(variants.glob("*.jpg"))
    assert jpgs
    for j in jpgs:
        w = j.with_suffix(".webp")
        assert w.exists(), f"{w.name} missing — venueSrc serves it, so the card would break"
        assert w.stat().st_size < j.stat().st_size
    app = (WEB / "js" / "app.js").read_text()
    # The whole arrow since 2026-10-09: it also picks the 800px phone copy
    # on a narrow screen (tests/test_the_site_feels_quick.py), so it is no
    # longer one line.
    line = app[app.index("const venueSrc = "):]
    line = line[:line.index("\n};\n")]
    assert '.jpg$/, "$1.webp")' in line
    assert '"$1@800.webp")' in line
    assert "_webp(done, out)" in (ROOT / "tools" / "venues_ingest.py").read_text(), \
        "the ingest must write the webp it serves"


if __name__ == "__main__":
    import inspect
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and inspect.isfunction(f)]
    for f in fns:
        f()
        print(f"  ok  {f.__name__}")
    print(f"\n{len(fns)} tests passed.")
