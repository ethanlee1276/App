# Notes: every audit, 30 December 2026

Agent d_every ("can everybody use it, does a newcomer get it"). Started 06:44Z on 30 December. Work tree S/d_every, branch local/d-every, start 83baa930.
Tools (all in S/new/d_every): h.py = private copy of the site with a member's data of 27 December and its clock (one browser, no network);
ax1.py AUTH DEV THEME pages = axe-core 4.14.1 (axe/, from npm, scratch only) over pages; rows in axe_rows.jsonl, pictures in p/.

## A. Access: what was looked at
- 07:05Z axe on 22 pages, member, phone, dark (ax_m_phone_dark.txt): no "critical"; what it names: no h1 (all but Most Likely), <ol> whose <li> are links, label/visible-text mismatch
  on #mode-switch ("Simple"), #nav-acct, game cards; two scroll boxes a keyboard can't scroll; three empty table heads.
- read.py = what a screen reader meets (r/*.txt). FOUND: Home, Parlays, Live, Fantasy have NO heading at all; Record one; every title is <div class="section-title [page-title]">.
- route.py: FOUND: the tab's title never changes, nothing is said and focus stays in the menu after a page change; after Back focus is on <body>; no skip link (first Tab = logo, then 8 leagues, ~30 menu rows).
- con.py = contrast on the painted picture, screen by screen (con_*.txt). Dark, 10 pages, 2,682 pieces of text: 5 kinds below 4.5: the live badge on the tab bar (2.46), the count on a lit Live chip (1.70),
  off-season league buttons (3.43), the lit league button on a game page (3.99), the Record chart's money labels (4.04).
- dlg.py (dialogs by keyboard): "Bet it" sheet sound (focus in, Escape, back). FOUND: the Fantasy player card (.ffd-card, app.js ~21658) opens BEHIND the reader: focus stays on the page, Tab walks on under it.
- Home, a LIVE game's card is one button; its name is "Open the live play-by-play for Titans at Raiders, 3 picks": the score and the clock a glance gets are not said (app.js doorFacts ~8780). Same for a final.
- tap.py (thumbs, 10 pages): main controls 44; smallest standalone: "Why?" folds 33x17, chart "i" 18x18, the line slider 17 high. Footer links are words in a sentence (left on purpose, tests/test_touchtargets.py).
- gray.py (no colour at all): Live, Record, game report, player, standings all still say won/lost/needs in words or marks. Sound. To check: green/red names in a report (gr-name up/down).
- Holiday looks: code reads right (sign is role=status with words put in after, Escape closes, clock aria-hidden, nothing falls under reduced motion). To try in the browser.
### Worst first (part A)
 1 page change is silent, title never changes, focus lost  2 no headings on the main pages  3 no skip link  4 live card on Home hides its score
 5 Fantasy card out of the keyboard's reach  6 contrast: live badge, Live chip count, off-season leagues, some of the light theme  7 lists/scroll boxes/small targets
- DONE d8830cd8 (Fantasy card holds the keys), 38e7ddf8 (Home's live/final card says the score).
- 07:20Z mend 3: js/motion.js hearPage + one hook in app.js markPageTitles; game page and live page got a name (detail.js). Walked with route2-5.py: menu -> title, Back (browser, page's own button) -> the link that was left,
  redraw -> same button, typing kept, mouse/finger: no ring, scroll kept (675 -> 675, 753 -> 753). tests/test_a_page_says_where_you_are.py.
- DONE 59c342c0 mend 3 (names, headings, keys, skip). 43 browser test files pass.
- DONE 804ce0cf The small words that stand on a colour can be read, in both looks of the site
- DONE 0705d520 A live score is said as a sentence, and the small "Why?" and "i" have room for a thumb
- 07:40Z holiday looks in the browser (eve, xmas; with and without movement): sign said once (role=status), clock/pieces/lights aria-hidden, no canvas and no running animation under reduced motion, Escape sends the sign off, nothing takes the keys. Sound.
- DONE b87ba43d The buttons that buy the 6 months' and the yearly plan can be read again
- DONE fd2e5e4f With the letters twice as big, "Bet it" and a result's units stay on the screen
- DONE b4cdc03e The two tests that hold a settled row's columns read its new last one
- DONE 5557f053 What the sign-up, the log in and the checkout answer is said aloud, not only shown
- DONE b8d514d2 The search says what it found, and Enter goes to it
- DONE 244ec536 The game chat takes the keys when it opens on a phone, says what is written, and gives the keys back
- DONE c6b22085 A search engine reads the sign-up and the Record on our pages, not "17 boards failed to load"
- DONE f9bb7567 The sign-up's steps are said, and each new one takes the keys at its title
- DONE 375ef956 HELD FILE: choosing a team after the sign-up keeps your place in the list
- DONE 9fe50c63 HELD FILE: "Read a free sample report." no longer stands in the middle of a new account's first steps

## Part B, the newcomer (08:20 to 08:50Z)
- Chat commit: my function had taken the name of an existing one (chatSay), found by the older chat test; renamed.
- Search engine: with every address robots.txt forbids refused, the front page began "We could not reach the data for this page. 17 boards failed to load", the Record "Couldn't load the record". Mended (robots.txt lets five public answers through; the boards' line stays off the pages a stranger may open). After: front page 102 words, none of them an outage; Record 1,051 words.
- First screens: "This is a play" is the first thing a stranger reads; what the site is comes on the fourth screen. The owner's own design (from the Real app). For the owner.
- Sign-up steps walked by keys: my own 59c342c0 put the keys on whatever stood in the old button's place (Log in, Skip for now, Continue with the free account). Mended in f9bb7567; first screens are said.
- "Follow your teams": a tap at the bottom of 32 teams threw the list to its top (525 to 0). Mended (HELD account.js). The leagues' row the same.
- The sample link stood in the steps after the account is made. Mended (HELD sample-nfl.js).
- DONE 5e273412 The test that counts the places a live clock is said knows the one a listener hears
- DONE 28011ea0 A new free account can tap its way to the free Pick of the Day from the page it lands on
- DONE e35fd3ec SGPX, the take price, ROI and nine more words a newcomer met undefined are in the Glossary, and SGPX says what it is
