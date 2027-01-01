# What each chat has pushed live

This is the index that keeps the chats in step. Newest entry first. Every push to the live branch
(`claude/sports-betting-app-vhgmho`) adds one entry here in the same push. Each chat keeps its detailed log
where it already does; this file only says who did what, when, and what the owner has to do about it.

## Who works on what

For current work run `python3 docs/claims.py list` and follow [the shared procedure](COORDINATION.md).
This table records responsibilities, not which sessions are online. New chats should add a row.

| Chat | Its part of the site | Working branch | Detailed log |
|---|---|---|---|
| Codex | Shared coordination and tasks assigned by the owner | `codex/sync` for setup, then `codex/<task>` | this file |
| Reports & crypto (the chat titled "Pin Sports Betting app migration") | game reports, the crypto pages, the December 2026 audit of picks, props and sims | claude/admiring-gauss-sljnbj | docs/AUDIT_2026-12_CHANGES.md |
| Fantasy & CFB (the chat titled "CFB game bets suppression investigation") | the fantasy page (the season room, the weekly projections, the league desks), the CFB board and its TD model; from 2026-12-16, at the owner's request, also the NFL, college football and NHL game reports (their picks, sims and data), which overlap the Reports & crypto chat's game reports | claude/cfb-game-bets-suppression-p98d85 | this file, docs/CFB_TD_AUDIT.md |
| The main chat (titled "Sports betting app"), active again on 2026-12-16 | from 2026-12-16: the Pick of the Day in every league (its choice, its lock, its cards, Bet it on them and the line that replaces it once the game starts); its turn of 2026-12-16 13:51Z delivered an NBA table | `aiv-side` on its own machine only; it has no branch on GitHub and puts its work straight on the live branch through the full gate, so nothing of it waits unpushed between turns | this file, docs/RUN_NEXT.md 01i |
| Nightly code health (11:09Z) and the weekly deep sweep (Sundays 12:00Z) | the suite, the browser checks, Lighthouse, the live check (engine/livecheck) and the record check (engine/recordcheck) | the live branch itself | this file |

**A fourth worker, not a Claude chat (2026-12-20, from the owner):** the owner has connected ChatGPT Codex to this
GitHub repository, and it will push branches too — mostly when the owner's Claude usage runs out. The owner has told
it that Claude chats work on the same project and to keep in step. So: a branch on GitHub that belongs to none of the chats in the
table above may be its work. Treat it exactly as another chat's: fetch it, read it, and merge it before you change a
file it has changed. It is not reading this chat's turns, so this file is the only place the two sides meet — keep
writing entries here, and never force-push or rewrite the live branch to get past work you did not recognise.
**docs/FOR_CODEX.md** is the briefing written for it on 2026-12-20: how the site runs, the rules, who works on what,
and every piece of open work with the measurement behind it. Any new worker should read that file and this one.
By 21 December it had pushed the coordination scheme (docs/COORDINATION.md, docs/claims.py, AGENTS.md, a CLAUDE.md
edit) and a run of phone-startup and phone-layout work, all live, plus docs/CODEX_HANDOFF.md. Its CLAUDE.md
correction is right: a root Markdown file is pulled without a restart, as deploy/autoupdate.py `_runs_nothing` has
always had it. No Claude chat is using the claims scheme yet, so an unclaimed path is not an unworked one — the
branch list and this file stay the real check. Its handoff doc also corrected the briefing on one point: the MLB
lineup speed work is already live as `d1517b46`, not waiting on a branch.

Each chat pushes to the live branch only when the owner says so. On 2026-12-16 the owner told the Fantasy & CFB
chat to put its fixes live without waiting for approval.

**Retired 2026-12-15: the main chat** (titled "Sports betting app"), which built the site and worked on
claude/admiring-gauss-sljnbj until the Reports & crypto chat took that branch over. All of its work, up to
31ae31ff, is on GitHub and went live with the Reports & crypto push of 2026-12-16 (3291cdd1).
Correction, 2026-12-16 14:00Z: the owner is using the main chat again, so three chats are active (the table
above). Its branch `aiv-side` is not on GitHub; until it is pushed, nothing it has done since 31ae31ff can be read
or merged by the others.

### How the chats stay in step

1. Before you start: `git fetch origin`, merge `claude/sports-betting-app-vhgmho` into your branch, and read
   what each other chat has done that is not live yet:
   `git log --oneline origin/claude/sports-betting-app-vhgmho..origin/<its branch>` and the top of this file
   on its branch (`git show origin/<its branch>:docs/CHATS.md | head -80`).
2. Reserve paths before editing. Resolve overlaps with the other task first. Never publish someone else's pending work without clearance.
3. To put work live: fast-forward only, the full gate in CLAUDE.md first, and an entry below in the same push.
   Then tell the other chats the SHA you pushed.

## Entries

### 2027-01-01, 17:00 UTC · The main chat · everything that is left is in one place: docs/START_HERE.md

- Nothing on the site changes. Every list, idea, unfinished piece of work and date is in docs/START_HERE.md, in the order to do it; the notes behind it are in docs/parked/.
- The two branches that lived on one machine only are on GitHub: `claude/live-night-30-december` and `claude/nfl-late-season`.
- **For the owner to run:** nothing new.

### 2027-01-01, 16:00 UTC · The main chat · everything the owner has to run is one command

- Nothing on the site changes. The owner asked for every waiting command as one: `tools/waiting.sh` runs the lot, and asks before it changes a setting or spends odds credits.
- **For the owner to run:** `cd /srv/qellys && sudo bash tools/waiting.sh`, and later the same with `--show`, pasted back (docs/RUN_NEXT.md, step 0).

### 2027-01-01, 06:45 UTC · The main chat · new SGPX parlays keep coming, and every game left is on one

- NBA, NFL and CFB: as the day's games start, new SGPX parlays post from the ones left, and they are no longer short of legs. Parlays already started used to use up the later games' best picks.
- A pick can be on two SGPX parlays of a kind still open to bet, and four of a kind in a day (it was two in a day). Nothing else about how those are chosen changed.
- Every game left that has posted its picks is on at least one SGPX parlay still open to bet, while another game is left beside it: a two-leg one is made for a game with none, from its report's own picks first, else from the other legs of the parlays it posted. Off on its own: `QB_SGPX_EVERY_GAME off`.
- One game left on its own still gets no SGPX: it takes two.
- To turn it off without a push: `sudo ./deploy/setenv.sh QB_SGPX_REUSE off`, then `sudo systemctl restart qellys`.
- For the owner to run: nothing.

### 2026-12-30, 15:45 UTC · The main chat · the arena behind a page's title is sharp, and of the sport you are on

- The picture behind the title of the Record, Live and the picks pages is drawn at the size of a phone's screen; it was a small one stretched.
- On the Record and on Live it is the sport chosen in the page's own row: CFB shows a football stadium, whatever the bar at the top is on.
- For the owner to run: nothing new.

### 2026-12-30, 14:05 UTC · The main chat · the holiday lights move with the page, and "2026, honestly" is on

- The string of lights scrolls with the page and fades away as it goes, on every page; pulled down, it comes down with the bar.
- "2026, honestly" is switched on (the owner: yes). It shows on the Record, All sports, from 31 December to 10 January, then folds to the foot.
- Waiting for the week's usage: what the 11:00 entry lists under "Left for next time", and nothing else is half done on the live branch.
- For the owner to run: nothing new.

### 2026-12-30, 11:00 UTC · The main chat · the three audits' 89 fixes: every number agrees from page to page, the site can be used by ear and by keyboard, and it holds when a feed or the box breaks

The owner: "if we have enough usage to push all 89 fixes then let's do it". Three auditors went through the site, three readers who built none of
it tried to break what they had mended, and what they found is mended too. **No pick, no parlay and no price changes.**

**Every number agrees from page to page** (43 fixes)
- **Standings and race pages:** a team's home and road records add up to its record; college football's table is the 138 top-level schools, each
  once, in their own conferences; college basketball's points are over every game, not the conference ones; hockey's overtime losses and the NBA
  Cup's final are counted as the leagues count them; Buffalo, Air Force and Albany have one page each.
- **The Record:** a UFC pick is one bet and is no longer graded again under the next day's date; a prediction-market win pays the price it is listed
  at, the exchange's fee in it; the side books each say their own break-even; and the nightly code-health run's look at the published record
  (engine/recordcheck.py) now adds all of it up. What was already graded keeps its units.
- **"Last night" is last night**, on the sign-up page, in the morning alert and in the email, and says that it counts the Edge picks.
- **My Bets:** a bet read from a sportsbook's file keeps its day; "points + rebounds + assists" is one player prop, not a parlay; "UFC 311" is no spread.
- **Words that were not true** on About, How it works, Why us and the calculators.

**Everybody can use it** (18 fixes)
- Every page says its name to a screen reader, its titles are headings, and the keyboard goes where the page goes. A live score is said as a
  sentence. The search says what it found and Enter goes there. Sign-up, log in and checkout say what they answered.
- The buttons that buy the 6 months' and the yearly plan can be read again. With the letters twice as big, "Bet it" and a result's units stay on the screen.
- A new free account can tap its way to the free Pick of the Day from the page it lands on. SGPX, the take price, ROI and nine more words are in the Glossary.

**When something breaks** (28 fixes)
- An empty or half page from a feed no longer empties a board, a club's roster, the injury list or a table: the last good one stays, and says how old it is.
- One game a feed lists oddly no longer takes every price off a board. A full disk or a restart in the middle of a write no longer costs a file.
- The nightly backup goes on when one store fails, says on the owner's phone what was left out, and holds six things a restore needs and did not have.
- The owner's phone says when the odds feed or one of the NFL's tables has stopped.

**Touched, held by another task (codex/social-login, codex/growth-nfl):** web/js/account.js (the sign-up page's Pick of the Day and last-night lines,
the sign-up steps) and web/js/sample-nfl.js (one line). Small, and each a commit of its own marked HELD FILE.

**Waiting for the owner's yes:** the UFC record's one-step correction for the fights graded twice before today.

**What the three readers found before it went live:** a sportsbook's file read into My Bets before today and read in again would have brought its
evening bets in a second time (mended: they are known and put on their right day); a folder that changes while it is measured would have ended the
nightly backup (mended); on a phone a question sent to Ask with the keyboard's own key brought the keyboard back up over the answer (mended).

**For the owner to run:** nothing new.

**Left for next time:** one mend each half finished on `claude/audit-adds-up-30-december` (the season tile and a player's own page) and
`claude/audit-breaks-30-december` (a word to the owner when an injury list is hours old); the auditors' notes are in `docs/audit-notes/` on the three branches.
Not looked at yet: Bankroll, the alerts' stake words, a player's page numbers, a restart in the middle of a nightly job. An injury list that is truly
empty (a league's season is over) keeps its last names until the feed lists somebody again. A file read in twice does not yet give a result to a bet
it holds under the very same words. The rest of the list in the 09:30 entry below stands: Ask's second half, alerts and emails, crypto, social,
and the year card, which waits for the owner's yes.

### 2026-12-30, 09:30 UTC · The main chat · Ask answers from the reports and the whole record, a report says what is new since you last looked, and no player twice

36 commits, all from the owner's "figure out what other audits can be done and what other work too do and start and finish it" and "make sure
everything here is adding up". **No pick, no parlay and no price changes.**

**Calmer holidays.** The owner, with the New Year's look up since the morning: "the constant fireworks and sparkles all on the screen is
disracting so we need to tone that down". In every look, what falls is now half as much and lasts five seconds, once a day, together with
the day's sign; then it is gone. The lights, the hat and the sign stay. Only as the year turns are there ten seconds of it.

**New**
- **A game report you come back to opens with what is new since you last looked**: who is out or back, the spread and the total, the starters,
  the forecast, and that our picks are in. Each move once, from where you left it to where it is, six at most, then a button that opens the whole
  list. Report Picks says "3 new since you last looked" on the game's row. What you had seen is kept on your own phone and nowhere else.
- **"No player twice" on the Parlays page** leaves each player on one parlay, the best one, so one bad game can't lose you two. From 16 November
  to 28 December one player's miss took down two or more of a night's three likeliest two-leg parlays on 41 of 115 nights.

**Ask Qellys** (the first half of an audit of what it is handed before it answers)
- **Asked about a game, it reads our report on it first**: every pick and all twelve parlays. It had been shown seven of the twelve, and a long
  look-up was cut off in the middle without a word; nothing is cut in the middle now, and where a list is not whole it is told so.
- **It can list what the site runs on**: every report's picks and the SGPX parlays, in every league. It knew only the older lists.
- **It tells our record as the Record page tells it**: 7,332–8,636 and +889.95u on the record file of 30 December, where it had said 4,298–3,014
  (the picks we stake alone). It says what that number is made of, any night or week book by book, whether a night was a normal one, which
  parlays landed and which missed by how much, and what the prices needed. Its card is for the league that was asked about.
- **A true sentence about our record is no longer struck out of an answer** because of the commas in "7,332–8,636".
- A question about the weather carried 153,000 characters along, about eight cents each time; it carries 6,100 now.

**Easier to use tonight**
- **Game Lines in the menu lands on the game lines**, says so in one sentence on a night without a bet on one, and opens the plans for somebody
  who isn't a member. On most nights it led nowhere.
- **Report Picks opens on the games you can still bet.** It opened on a game already being played, whose picks were no longer for sale. Games still
  to play stand first now, then the ones on now, then the finished ones.
- **The Edge page opens on its picks.** Two long notes stood over the first one (914 pixels down on a phone, now 703).
- **Your own slips stand first on the Live tab** while they are in play, with what each still needs.
- **A Pick of the Day that costs more than our own chance says so**, and why it is still the pick: it is chosen because it is likely to land, not
  because it is cheap. 24 of the 27 since 20 December did. The rule itself was replayed on 241 league-days and stays (68.0% won, 61.5% needed).
- **Most Likely answers a cold run on the card.** "1/5" stood there in red with nothing said. Over 744 graded picks whose player had cleared the
  number in none or one of the last five games, 62.0% landed where we had said 60.3%, and the prices needed 62.8%: as honest as the rest, no bargain.
- **An empty Line Shopping page says when to look again.**

**Sentences that were no longer true.** Every note, tip and Features row was held against the code:
- The Edge page said no football catch had cleared the bar (345 had been staked), called football long shots "HR" and gave baseball a bar of 70
  (it is 66). A sharp pick that came without its reason quoted "+13.5% against real closes", a baseball replay's figure, in every league.
- The Features page had six rows that described an older site (the weekly pick'em is every league's winners, not NFL and college spreads). Its
  "Game Lines" row opened Futures; it opens the Game Lines tab, and Futures has a row of its own.
- The Record said no money was ever on the Most Likely lists; 6,905 of those picks carried a stake between 19 September and mid-December, and
  it says that. Its Long Shots part named four of the seven kinds it holds and said "one a game at most"; it names them from its own file, and
  says how they have come out: 9.7% landed where the prices needed 11.9%.
- A league's page named the every-league correction where its picks carry their own. The free pick page's lock named pages that are gone. The
  crypto page said "top 100" over 250 coins (web/index.html:1237 still says 100 until its script runs: for whoever holds that file).
- No page prints the owner's first name, and 41 notes to ourselves inside the pages are no longer sent to every visitor (a first visit is 1.8 KB lighter).

**docs/AUDIT_MAP.md** is new: one line for every part of the site, when somebody last went through it to find fault, and when it is due again.

**The bar and the box**
- On an iPad that shares its screen the site's name goes away (up to 660 px wide), and on an upright iPad it no longer runs
  under the "Ask Qellys" button: once the bar says "Updated 59m ago" up to 26 px of it did.
- The box: the eight small Wednesday jobs take turns behind the deep refit (engine/maintenance.SCOUTS). All nine started
  within six seconds on one processor, and the refit never finished its week: on 29 December the round of the 23rd still
  owed college football, the NBA and the NFL's props.
- The box: how well each market sorts its players (engine/rankfit, which opens and shuts the Most Likely shelves) is the last of
  those jobs now. It ran inside the web server, and this morning's update cut it off for the week. `python3 -m engine.rankfit
  measure nhl`, which the hockey check tells you to run, did nothing until now.

**For the owner to run:** nothing new. The list is at the top of docs/WHEN_YOU_ARE_HOME.md.

**Stopped half way on purpose (the account's usage was running out), saved on GitHub, NOT live and not cleared for anybody's release:**
- Three audits, each with its own notes in `docs/audit-notes/`: `claude/audit-adds-up-30-december` (does every number agree from page to page: 43
  mends and one begun; next: Bankroll, the alerts' stake words, a player's own page), `claude/audit-everybody-30-december` (screen
  reader, keyboard, newcomers: 18 mends), `claude/audit-breaks-30-december` (a source, a build or the box breaking: 28 mends and one
  begun; next: a restart in the middle of a nightly job, the restore drill). Nobody but their builders has tried them. Before they go
  live: finish the two open mends, one fresh reader each, join them one at a time, then the full gate. Commits marked HELD FILE touch files
  another task holds. The UFC record's one-step correction waits for the owner's yes.
- Ask, second half: a whole night, the live scores and the standings in short lines (they are too long to be handed over whole); its
  instructions name hockey and college basketball and put the reports' picks first; a kind word and 1-800-GAMBLER for somebody in trouble.
- Not started: alerts and emails, crypto, social (docs/AUDIT_MAP.md).
- "2026, honestly", the year on one card, is built and switched off (`YEAR_CARD` in web/js/record.js). It needs the owner's yes and has to be
  live by the morning of 31 December.

### 2026-12-30, 06:30 UTC · The main chat · a look for every holiday, three new things for members, faster pages, no NBA game short of three, and the site's first January

231 commits. The owner asked for all of it between 28 and 30 December: the speed audit, more audits ("figure out what other audits can be done
... start and finish it"), "fresh and new ideas too and add to site", and a look for every holiday. Every part was built by one agent and then
tried by another that had not built it, and the main chat read every change. **No pick and no price changes. Three things change about
parlays, and they come first.**

**What changes about parlays**
- **No NBA game goes up short of three.** The owner's word of the 28th: "there should always be 3 2leg td parlays and 3 3leg td parlays and 3
  3leg player prop parlays and 3 2leg player prop parlays in the game reports". The step that keeps a posted parlay from changing also ran the
  first time a game posts, and threw out every parlay with a bet that two others already used, though the picker had taken it for a place
  nothing else could fill. Replayed on the 281 NBA games since 16 November, 83 of the 261 with enough bets would have started short of a
  two-leg one and 29 of a three-leg one; now none does, and a game that was complete keeps exactly the parlays it had. In a thin game one bet
  can be on four or five of the six (4 to 9 games in 100); the report says so above its parlays, as before.
- **Hockey posts one goal-scorer parlay a game, its likeliest** (`QB_ONE_GOAL_PAIR`, on since the owner's yes of 29 December). A game's first
  pair is about level since 16 November (282, +3.7 units at the books' prices); its second and third lost 169 units on 543. Football keeps
  its three touchdown pairs. A hockey game that has already posted three keeps them; `QB_ONE_GOAL_PAIR=off` on the box brings the three back.
  The heartbeat's `td_short` (launch.py) still counts hockey against three, so it calls every hockey game short: for whoever has launch.py next.
- **No game shows the same parlay twice** (`QB_SAME_PARLAY_ONCE`, on). 7 lists of 183 college games did, word for word: a player's bet at two
  numbers counted as two bets. The second is a different parlay now and no game has fewer. A two- or three-fold repeat on thin NBA reports (5
  of the 281) is gone with it, and a parlay made only of the report's own picks is no longer marked "A leg from beyond the report's picks".

**A look for every holiday.** Snow, a string of lights and a hat on the logo at Christmas; a clock that counts down, and fireworks, at New
Year; thirty more, from Lunar New Year and Eid to Halloween and Thanksgiving. **There is no switch, on the owner's word: each look comes on by
itself a little before its day and goes away after it,** by the reader's own calendar. One short sign says the day once and leaves. Nothing
falls over a live game, a sim, or while somebody is typing; a phone set to less movement gets the lights without the falling. The pieces are
drawn off the page's own thread (612 ms of work a second before, 96 after, on a slow phone), and the files are only asked for on a holiday.
- `?look=xmas` (or `july4`, `halloween`, `eve` ...) on any page shows a look on any day. To add one: the head of web/js/holidays.js says how.
- Yom Kippur has none on purpose. The moon's holidays have their dates written down through 2031.
- A second agent spent an hour trying to break them; its twelve mends are in. The worst: snow and fireworks never came back after a page had
  rested. At New Year the clock hangs at the foot of the top bar, where it covers no button.

**Three new things for members** (four inventors, one judge, 60-odd ideas; none of these touches a pick, a price or a posting)
- **A normal night.** Before the games, the Parlays page says how many of tonight's parlays a normal night lands ("On a normal day 14 to 36 of
  them land. Most lose, on good days too."). In the morning the Record answers in the same words, the same size after a good night as after a
  bad one, with the last fourteen nights drawn, and an opened day says "What sank it" and "What carried it". The range held on 36 of the Record's first 42 nights
  (engine/nightrange.py says how each number was measured).
- **How you see it.** Five buttons over a game's parlays (the favorite by 8 or more, close, the underdog by 8 or more, low-scoring,
  high-scoring), each with how often it happens. Tap one and the parlays line up best fit first, each with two numbers: "45% as posted. 63% if
  you are right." Checked on 824 finished games: when the call was right the parlays it lifted landed 43 in 100 where 30 had been posted; when
  it was wrong, 28. It says so, and that our own order did as well for somebody with no strong view.
- **Who we need now.** On the Live tab, one list across every league: the bets most of our live parlays still need, how many parlays each is
  on, and what is already in or missed. It is counted by our parlays, never by anybody's money.
- "2026, honestly", a year in review with the worst night beside the best one, is built and switched off until the owner has read it.

**The site's first January.** It went up in July, so it had never lived through a New Year. One agent ran it with the clock moved to New Year's
Eve, New Year's Day, week 18, the playoffs and into March. The NFL files its picks by week, and "2026-W18" is text from before every day of
2027: that one fact is behind the first two of these.
- **The free Verify page would have listed every NFL pick still to be played,** with its side and price, for anybody, from midnight on New
  Year's Eve (95 were waiting under week 17). It goes by the day of the game now.
- The line chart with every book on it would have stopped following our NFL picks, Ask's "last seven days" would have held no football from 8
  January, the plans page would have said nothing of your football team's week, and the owner's lists would have called next Sunday's picks
  overdue.
- Rookies keep their college line; the injury report's "how often he plays" keeps five full seasons; ESPN fantasy leagues keep opening in the
  week they are won; a college playoff report reads the teams' numbers with the playoff games in them.
- Playoff rounds are called by name everywhere ("Wild Card round", not "Week 19"), the bracket shows final scores, "Who is in" once the regular
  season is over, and the Super Bowl's card names SoFi Stadium. A league whose season is over says so. College all-star games stay off the
  board. The baseball page waits for Opening Day. The odds plan has this season's dates.
- **Futures.** College football's page is the playoff page's own run now. It had picked a field of twelve by wins, so its chances were not the
  playoff page's, and a team already knocked out could still win the title. Once their playoffs begin, both football leagues' pages show the
  seeds and the rounds left, for the teams still in them.
- Eight tests that would have gone red on New Year's Day or a date after it (the last on 14 March) no longer do.

**Fantasy, for the weeks its leagues are won and lost**
- Every club has the quarterback who starts for it (three of 32 had none in week 17) and the man behind a doubtful one, and one kicker a club.
- "A starter is out: who gets the work" on Waivers works. It had always said nobody was out: it asked the injury report for a word the report
  does not use.
- In week 18 Fantasy says which stars may be rested, and stops counting on points a rested star does not score.
- No trade ideas after leagues close them, no alerts after a league's final, no man who stopped playing years ago in the Rankings, and "the
  season is over" once it is. Ask is no longer told a healthy backup is hurt.

**A live game night.** One agent recorded every live page on the evening of 29 December and played the night back against the code.
- An NFL or college football game's page had no Win chance line, no play of the game and could not send a big-moment alert. All three work.
- Hockey picks and two- or three-stat picks count as the game goes; a pick says won or lost the moment its game ends; the play of the game is
  one that moved it; Home's Pick of the Day follows the score, and its free pages stop offering "Bet it" on a game being played.
- A big-moment alert names the player who did it. A game's win chance stops at "over 99%" while it is on. A small college goes by its own
  letters. "Catching up" stands on a live card only when it is true (it stood on 191 and was true of 14).
- One lost request no longer takes a live game's page, or every live game, off the screen. A game's page stops jumping twice a minute.
- Hockey has one clock on its page; the second screen holds a score of three digits a side, says "Halftime" and closes on the phone's Back
  button; plays read right.
- Overtime and the shootout go by their names everywhere ("Final/2OT", "Final/SO"), and a shootout is drawn, try by try. A finished hockey
  game's players keep their shots: 252 skaters had read "0 SOG" that night. The line score adds up while a period is being played. On a
  computer the cards of a live game's page are one width.

**Every page opens sooner, and nothing on it jumps** (a phone slowed to a quarter of its pace on a slow 4G line; one or two runs each, so
"about")
- A visit starts with about 150 KB less, and a page asks for its own code first instead of last. The largest thing on screen: crypto 9 seconds
  to 5, your account 8 to 5, injuries 8.7 to 4.5, Zeno's page 10 to 6.5, the playoff race 6.1 to 3.4, the sign-up page 3.9 to 3.5, Fantasy 9 to
  11 before and 5.6 now. A game's words 7.0 to 5.0; its big picture is no faster. From another page Edge comes in 0.4 seconds where it took
  0.9, and Live in 0.1 where it took 2.5.
- The proof page (Verify) opens in a quarter of a second; it took fifteen seconds on a phone. It reads one day at a time (10.7 MB before, 111 KB
  now), says each pick in plain words with its price, and shows its sealed time on a phone.
- Live, Report Picks, Edge, Parlays, Over / Under, Most Likely and the Pick of the Day hold the place of what arrives late.
- Report Picks writes a folded game's parlays when it is opened (a nine-game Sunday: 14,739 pieces of page to 3,964), and the Record a kind of
  parlay's card when its row is tapped. "Show all" on Fantasy's week answers in 0.6 seconds where it took 2.0. A player's fantasy panel took 5.3
  seconds: the ranks of a position are counted once now.
- The chart library, the heaviest file we send, is asked for when a chart is nearly on screen. The same change mends the win-chance dial inside
  a game's report, which had never been drawn.
- A test counts what every page downloads, draws, reads again and moves, and fails when one gets clearly heavier.

**When nothing answers, every page says so.** With the site out of reach, sixteen pages read like a quiet night ("No games live", "Nothing
clears the bar right now"). Each now says what it could not load, with "Retry" and a way to the Status page. "Retry" asks for the page you are
on, never waits for an ask that is already stuck, a server's error is called one, and a dropped answer is asked for again after 20 seconds. A
failed refresh no longer takes the Pick of the Day off the screen. On the Live tab a dropped answer never turns a score back (60-58 had become
the 50-44 its board was built with), and after a minute the tab says which league's scores it cannot reach and from when the ones on it are. The
Streak page still doesn't say it: its file is another task's.

**Back** goes back after a link with a question mark in it (every link in our own posts), to a game or a pick of another league in that league,
from Fantasy, UFC, Crypto or My Bets to the page they were opened from, and closes an open sheet first.

**Found on the way**
- The Record's lists of recent picks and parlays held only NFL ones during the football season. They go by the day the game was played now.
- The Weather page opened from its own link said "No conditions to report" until the reader left it and came back.
- Every "Updated" was one to three hours out for a reader outside the Eastern time zone, and twenty places printed the time as the machine
  writes it. Each reads "Updated Dec 29, 7:36 AM EST" now, in the reader's own zone.
- The Status page called the sims "stuck, needs fixing" after 45 minutes of work. A round may take 70 before anything is wrong.
- On an iPad held upright the site's name ran under the "Ask Qellys" button. In the light look the small gold words can be read.
- Most Likely's new order is called "Best of each kind".

**The owner's list of accounts says who each one is:** username, email or phone number, with a tick on every row, so one, several or all can be
chosen and acted on. The Privacy Policy (§2.14) says so in the words the owner approved on 29 December; its date is today's.
- Two files held by codex/social-login were changed for this and for hockey, on the owner's word: web/privacy.html (§2.14 and the two lines
  that name it) and one sentence in web/js/account.js. That task's own paragraph for §2.1 does not overlap.

**Would the safer parlays have made money?** `python3 -m engine.saferpast nfl` looks up what FanDuel and DraftKings charged for the easier
numbers at the minute each of our parlays went up, and sets the safer version beside the parlay it stands under. The safer ones landed 51 times
in 100 where ours landed 36, but their prices in that replay were worked out, not real. It spends odds credits (about 1,750 of the month's
100,000 for the NFL), so it is run by hand: it says the number and asks first.

- Not in the owner's hands yet: 30 more files are on the list that is sent without its comments. It starts when the web server's settings are
  next installed (docs/RUN_NEXT.md step 01k).
- **For the owner to run:** the list in docs/WHEN_YOU_ARE_HOME.md is up to date ("Your list, 29 December 2026"). New on it: step 01o, the
  look-up above. Step 01k is still the one that helps most.

### 2026-12-29, 19:25 UTC · The main chat · what our parlays leave off, and why; the whole site's look, its ways around and its safety; the college playoff's right nights

The owner's word of this morning: "audit the whole site for the visuals, the graphics, animations ... the organization of the site
... the speed of the site and the security of the site", and "I feel like we're not pulling from every source we could be". And with the
Lions research: "use this example as a way to learn and build and grow and do better for our game reports". Four builders, three
checkers who had built none of it. 98 commits. **Nothing in it changes which picks or parlays post.** The speed work is the fifth
builder's and comes in a push of its own.

**What a user sees in a game report**
- **"What we left off, and why", new at the end of every report with parlays:** the backup our parlays' own cards name, the next
  player up, and up to four bets we would otherwise like with the one thing that kept each off (too heavy a price, a bet we stopped
  making and its record, the weather, the box scores). A football report adds up to two likely scorers its touchdown parlays
  passed over and the check that failed. After the game each is marked right or wrong. None of them is a pick and none counts in
  the record.
- **When a player is ruled out, his parlay says who to put in:** the backup it was posted with, at the price it was posted, with
  the warning that news moves prices. "Why this parlay" on the Parlays page lists each player's backup. A backup is now always
  another player, one who is healthy and whose bet wants the same kind of game.
- **It opens on the score we expect:** both clubs, the points for each and each one's chance to win. Every pick shows the player's
  face in a ring of our chance and which of his last five games would have won it. "Who could shine" takes two or three lines a
  player on a phone where it took seven.
- **The NBA's blowouts are said as often as they happen.** We said a favorite wins by 15 or more 28 times in 100 where it is 25
  (4,424 games since October 2022). No pick or price moved.
- **NBA and college basketball reports say when every sportsbook has taken a player's bets down,** which is often the first word
  that he will not play. We had it and never read it.
- **The safer versions have a record.** Under a kind's own numbers on the Record: how many of them hit beside how many of the same
  parlays did as posted, and what each came to. They are graded from tonight on.
- Two picks on a parlay are said to want opposite results only where the numbers say so (655 of 1,500 made-up parlays carried the
  old line, 164 carry the new).
- A bowl's report says "about nine in ten" of the leaders without a price did not play. It said 28 of 31, which was a little
  generous: a bet on a player who sits is voided and leaves no price in our file. 24 of 27 is fair.

**Most Likely has a fifth order, "Best of each kind first":** the likeliest of every kind of bet, then the second of each. By hit
rate the first ten of an NBA list were rebounds overs, steals unders and assists overs 77 times in 100. The picks and their tiers
are the same and the page still opens by hit rate.

**The college football playoff page names this season's nights:** the Fiesta Bowl (Utah and Miami) on 30 December, the other
quarterfinals on 1 January, semifinals 14 and 15 January, the final 25 January. It had last season's, and our store of college box
scores would have closed five days before the final.

**Getting around**
- Back from the Record, My Bets or Predict lands where you were, not at the top. The Record opens on how the last day went, a tile
  for each kind of pick. Search finds our own pages by everyday words ("parlays", "cancel my subscription"). A game's page, the Live
  tab and every picks page have a way straight to the next place. A league whose season is over stands last and the site no longer
  opens on one. The Status page says in plain words what is wrong and whether it mends itself.
- Ask Qellys knows the whole menu and the new parts of a report. Asked "where are the parlays" it named Report Picks, and it had
  never heard of Sim Games, Crypto, Toolbox, Social, Status or the safer version.

**How it looks**
- Injuries and news: a row a headline, and a bar for how many players each club is missing. Most Likely uses a computer's width. The
  Pick of the Day has a mark on its ring at what the price needs. Trending rows have faces and last games. On a phone the Live tab
  gives each bet the whole row, and a count that moves shows it. In the light look, small gold, blue and orange words that were
  too faint can be read.

**Safety**
- A free or gift code keeps its limit however many people try it in the same second. One account takes forty wrong passwords an hour
  at most, from everywhere together, and a network its owner has signed in from before is never held. A payment message counts
  once. Blocking somebody stops everything they send. "Signed out" is said only when it is true.
- One busy caller can no longer fill the site for everybody else, and the download of settled picks takes 9 MB of memory to build
  where it took 193.
- A site that stops or goes silent is started again within about fifteen minutes. The stored prices and the proof of the record are
  copied every night; the nightly copy had been skipped because the disk is too full for a whole one.
- Codes by text message go to the United States and Canada only, 500 a day. The owner's phone hears of 200 new accounts in an hour.
  The whole public history was searched for keys and secrets and holds no live one.

**Built and switched off, for the owner to decide on:** `QB_HOOPS_NEW_CLUB` (a traded player's points and threes also read his last
club's games), `QB_HOOPS_DOWN` (a player every book took down counts as out for his teammates' minutes), `QB_NBA_FIVES` (look whether
the NBA's starting fives can be read before the tip), `QB_CATCH_ANY_SCRIPT` (football parlays: a catch is not taken to need his side
behind; 36 of 162 games would have had other parlays, 29 units better, part of it luck), `MENU_BY_USE` (the phone menu's other
grouping). `QB_CBB_WEEK_OFF` was measured and should stay off.

**Files other tasks have reserved:** codex/social-login holds server.py and web/css/account.css, codex/growth-nfl holds web/index.html.
The owner asked for these audits and their fixes, so server.py's request handling, one word of a colour in account.css and the
search box's words in index.html changed here. `codex/social-login` still merges with all of it without a clash.

**For the owner to run** (docs/RUN_NEXT.md): 01k, the web server's settings that have waited since 23 December; 01m, the day after
this update, to see that the first full backup was made; 01n, when wanted, three reads on basketball's new sources.

### 2026-12-29, 17:20 UTC · The main chat · Most Likely says what each price needs and what kind of game each pick wants; hockey, college and baseball reports know more; a second reading's corrections

The owner's word of this morning, for every league: "dive deeper with agents on the game reports ... on the most likely page". Four
builders and four checkers, and an independent second reading of the two parts that went live at 15:00. 75 commits. **No switch in
it is on that changes which picks or parlays post.**

**What a user sees**
- **Most Likely, every card:** who he plays and when, what the price needs beside our chance (a mark on the ring, "needs 65%"), his
  last ten games as bars with tonight's number across them, and the league's Pick of the Day wears its name. The first pick starts
  135 px higher on a phone, and an upright iPad's cards are about 40% shorter. A Pick of the Day whose price has moved says the
  price it was posted at, the one the record counts.
- **"How each pick holds up" is on three more pages.** On Most Likely, a game with two or more picks folds to one row that names the
  danger they share; "By kind of game", at the top, goes there. A game's page has the same grid, and a pick's own page a bar for
  each kind of game. They stand where a rule of thumb stood ("the game that cashes one is the game that sinks the other").
- **What a game's script does, in the NFL's and in college's own numbers.** A big favorite's backs run for about 6% more than usual
  and a big underdog's about 5% less (college: 9% more, 13% less), and nobody gains more in the air because his team is expected to
  lose big. A college game was called high-scoring from 47 points, where the middle college game is 53.5: now from 56. A pick no
  longer names the script as a reason when the script says nothing about that kind of bet.
- **A safer version of a parlay** says the least price to take it at, shows today's payout, says so when one of its numbers has gone,
  and is not shown once a man on the parlay is ruled out. For an NFL back it can use easier carries lines (18 or more).
- **Hockey reports:** a goalie is "confirmed" only when his club has said so (on 28 December 11 of our 14 were only probable), the
  second night of a back-to-back names the other goalie, each side's first power play is listed, and from late March what each club
  still plays for.
- **College football reports:** a bowl's names the season's leaders no sportsbook has a price on, who most likely sit out (28 of 31
  so named did not play), and a playoff game's says the starters play. The grid reads college's own six seasons. Playoff games from
  1 January are read as this season's: they would have been given next season's empty tables.
- **Baseball, ready for spring:** the grid, what the last week and the playoffs do to a bet, a starter's outs followed on the Live
  tab, and finished games filed from a box score read after the last out.

**Corrections to the 15:10 entry below**
- "for about the same money" was too kind to the safer versions. Both kinds lost money on those 2,218, and the easier prices were
  worked out, not quoted. A second count has the safer kind landing 48 to 52 in 100 where ours landed 34 to 36, and losing somewhat
  more at worked-out prices everywhere but the NBA (and college basketball, on too few). The journal keeps their real prices now;
  those will say.
- "(45% in all)" is 42%: a favorite's back beats his usual rushing yards in 42% of all games, and in 61% of those won by 15 or more.

**Built and switched off, for the owner to decide on** (what each would have done is in its own file's note): `QB_NBA_LOOK_LIKELY`
(the NBA box-score check for Most Likely), `QB_NHL_LOOK`, `QB_NHL_LIKELY_LOOK`, `QB_NHL_LONG_PRICE`, `QB_NFL_LOOK`,
`QB_NFL_LIKELY_PRICE`, `QB_CFB_TD_PRICE`, `QB_CBB_LOOK`, `QB_MLB_MIXED_BATS`. `QB_CBB_AVAIL` waits for a line in launch.py.

**For the owner to run:** nothing. When the web server's settings are next installed, js/likelytop.js and css/likelytop.css are on
the list with motion and emptyart (the site works without).

### 2026-12-29, 15:10 UTC · The main chat · how each pick holds up in each kind of game; a safer version beside a parlay; wider NBA parlays; the NFL's last weeks

The owner, with the research behind a Lions parlay that hit: "Our game reports is not doing stuff like that ... use this example
as a way to learn and build and grow and do better for our game reports". On the NBA: "we're only cycling through like the same
3 picks ... we need to expand more if possible". On the NFL: "who's going to be used and who's not and who's clinched". 56 commits.

**What a user sees**
- **"How each pick holds up", new on every game report:** a coloured grid of every pick and parlay against each kind of game (each
  side winning big or by a little, a low, usual or high score), with how often each kind happens and, in words, the danger most
  of the card shares. A finished game's grid outlines what it turned out to be. On our own Lions card of 28 December it says all
  four picks land less often in a low-scoring game, which is what it was. Each parlay's card says what hurts it most. The
  football numbers come from ten seasons of box scores and held up on 7,183 graded NFL picks; basketball, college basketball and
  hockey have tables of their own, and college football reads the NFL's for now.
- **A safer version under a two- or three-leg parlay:** the same players at easier numbers, at one book, with its price and chance,
  and once the game is over whether it landed. It is there to read; the parlay above it is still the pick. It shows where one book
  sells the easier numbers: about nine in ten NFL parlays, three in four NBA ones, one in five in hockey. Replayed on the 2,218
  graded since 16 November that would have had one: about 51 in 100 land where ours landed 36, for about the same money.
- **What one miss costs:** each parlay's card says how often it misses by one leg, and a game's report names the leg its parlays
  share.
- **NBA parlays from every kind of bet the box scores back**, not rebounds and assists overs only: about six kinds a game where
  there were under four, still three and three. In the replay the money is about level: this is variety, not a new edge.
- **NBA reports say who may sit tonight** (the second night of a back-to-back), who returns and for how many minutes, and in April
  what a team has left to play for. The reason under a basketball pick is about that bet, and says how his last games landed.
- **The NFL's last weeks:** reports know which week it is, say how likely a team already in is to rest its starters, who plays
  instead and what the coach has said. A playoff game's report knows it is one.
- **What a football game's script does to a pick is measured now.** The report said a blowout puts the winner's back at risk and
  sends late catches to the side behind. Ten seasons say the opposite: his rushing yards beat his usual in 61% of games won by 15
  or more (45% in all), and a routed side's receivers' yards beat theirs in 31% (40% in all).
- **"Beat the close" and "lucky win"** no longer count a pick as ahead of the market because it was made at an easier line than
  the market's own. **The Record's closing-line numbers fall** to what the market really did.

**Which picks change:** the NBA's report parlays and, since SGPX is made from them, its NBA legs (above; `QB_NBA_WIDER=off` on
the box puts the old rules back). In the NFL's last week the football Pick of the Day and first-touchdown Long Shots keep the
rule the Most Likely list has had since 28 December: no over on a first man of a team that may rest him. A man who changed clubs
has one row a bet, not two. Nothing else.

**Built and switched off, each waiting on the owner:** `QB_PLAYOFF_BACKS` (a playoff team's second back gets less), `QB_REST_NEWS`
(a headline alone counts as the coach's word), `QB_NBA_LATE_NEWS`, `QB_NBA_WHO_SITS`, `QB_CBB_MARGIN`, `QB_CBB_AVAIL` (who is out
in college basketball, from the conferences' own reports), `QB_LEAGUE_LINKS`, `QB_SGPX_LATE_CAP`.

**For the owner to run:** nothing.

### 2026-12-29, 12:10 UTC · The main chat · what clinches this week; Fantasy opens on the week; a picture on every empty page; shorter rounds on the box

The owner: "go back through and pick up all work and make sure everything was done and all agents finished work", "Better
animations, better graphics", and about the playoffs, "clinched a seed, racing and playing for the playoff spot". 89 commits.

**What a user sees**
- **NFL playoff race:** a new part, "What clinches this week", says in plain sentences what each club needs ("The Bills take
  the AFC's top seed with a win, or a Jaguars loss"). Every line is proved, ties are not counted, and everyone can read it. A
  club's own row says the day its place can be settled. A finished game counts within minutes, not half a day. After the last
  game of week 18 the page turns into the playoff bracket by itself. A chance at one seed says 100 only when it is locked.
- **Every league's playoff page:** no name is cut short from a small phone (344 px) to a wide desktop, and every word can be
  read on the dark and the light look. Ask knows a playoff's results, who is out and who plays next.
- **Rankings & standings:** every ranking number has a bar and a mark where the average team stands. "If the season ended today"
  follows each league's real playoff rules and says why each team is in: it had Kansas City 4th, Detroit 3rd and Carolina 6th.
- **Fantasy** opens on the week: our best nine still to play stand on a football field, then "Check before kickoff". A
  reader's own lineup is drawn the same way. A linked league finds its trades in a fraction of the time.
- **Report Picks is drawn:** each ticket a card with clubs, faces, the price to take it at and our chance in a ring; "Last
  night" is a row of rings. Lists that hold two- and three-leg scorer tickets are called "Touchdown parlays", and "Last
  night" counts the three-leg ones too (the Lions' game of 28 December said 8 parlays; its report had 11).
- **A parlay says when a man on it is ruled out**, has no Bet it button then, and goes last. My Bets and the phone's line say
  which leg lost a parlay. A leg whose man did not play comes off a finished parlay, on the Live page and in My Bets.
- **Two men with one name are two men:** Justin Jefferson's numbers are his own (a Cleveland linebacker shares his name), so are
  DeVonta Smith's, both Elias Petterssons' and those of college players who share a name. **Picks on these men may change.**
- **An empty page has a drawing of what will be there**, the league's own field or its tickets, that comes on once.
- **The background can no longer break into blocks on an iPhone** (read from WebKit's source; the owner's phone is the test).
- **The arena stands behind the title** on the picks pages, the Record and Live, and the Picks switch stays where it is.
- **A visitor from a post** no longer loads the site twice at the first tap, and "See everything we built" opens without an
  account (it shows no pick, price or bet).
- **Every pick says how long before its game it was made**, and the proof page's old anchors can finish: they asked the wrong
  address since 6 October. The Pick of the Day's pages say how it is chosen now: our likeliest, by our own numbers.
- **Injuries, roster moves and the standings** lose the empty 14 px between their rows.
- **A club whose logo does not load** can be read on its colour tile, on the light look too (117 of 145 clubs could not be).

**The box:** every board, the settling of bets and the Record page read what is new and not whole seasons again (24 changes; the
numbers and picks come out the same). The weekly refit goes round every market in turn, so college rebounds and the NBA's
markets are calibrated again; chances may move a little when they land.

**The record:** this season's graded picks on Vancouver's center (18 on the Most Likely list, 15 of them "won") were graded on the
defenseman's line, because the two shared a name. The nightly hockey pass puts his games right over two or three nights and the
nightly check then grades those picks again on his own numbers, so **some of the wins will turn into losses**. Four more, on two
nights he sat out, become void (+.33u comes off). No other graded pick changes with this push.

**For the owner to run:** nothing. Two looks when there is time: the Parlays page on the iPhone (open it, turn it, come back to
it from another app), and the health page, where READ vs PICK and the men whose sims run off their games should drop sharply.

**Corrections to commit messages** (they cannot be amended): 8996ffa4 ran ten broken copies, not eleven; dd1ee203 ran 48, not 49;
547e316e ran 30 test files, not 32; c1c7c13e went from 110-121 ms to 3.4-3.7 ms, not 90 to 4. f9b41488 says the background is
within 2 steps of 255 of the old one: that holds for every page but a game's, which is up to 9 steps off on a wide screen.

**Outside my lane:** the fantasy page and its desk (engine/fantasy*.py, web/js/fantasy.js), engine/playoffs.py, the NFL and
basketball sims' seats (engine/simgame*.py), engine/predmarket.py and pm_build.py. **Left:** at 320 px ten playoff pages still
cut a small word; the sign-up page's Pick of the Day line (web/js/account.js, Codex's) is out of date.

### 2026-12-29, 06:55 UTC · The main chat · touchdowns follow the game's total; the site moves; the desk's security card

The owner: the touchdown parlays "should be based on the game total ... and other data too", "Better animations, better
graphics, better ways the site moves and scrolls", and, with a picture of the desk's security card, "Also fix these issues".

**What a user sees**
- **NFL touchdown chances:** a team's touchdowns now rise faster than its expected points, as they did in ten seasons of
  games. A side expected to score 15 gets about 15% fewer touchdowns than we used to say, one expected to score 27 about
  7% more. Every NFL touchdown chance moves with it: the lists, the pairs and the three-leg parlays.
- **Football game reports:** a new block over the touchdown parlays, "Touchdowns the lines expect": the over/under, each
  side's expected points and touchdowns drawn as footballs, and how often two or three of the likeliest scorers all got in
  at a total like it. Which games post a three-leg touchdown parlay has not changed (a total of 44.5 or more).
- **A report's own parlays** wear their players' headshots, each in a ring filled to the leg's chance, as the Parlays page does.
- **The site moves:** the gold marker slides from the tab you were on to the one you tapped; the rings and bars a tap brings
  in fill to their number; the Record's line draws itself. A phone or computer set to less motion gets none of it.
- **Closing the menu or a pop-up leaves the page where it was.** On every phone it used to show the page's top and slide
  back down for half a second. A page opened from far down a list opens at its top at once.
- **Crypto:** a tapped coin opens without waiting for the network, and going back lands on the row it was opened from.
- **A tapped card grows into the page it opens** on phones and iPads, and a day of the Record's calendar into its picks.
- **Pages hold still while they load:** a player's page opens on his name instead of the search page's title, and its chart
  no longer pushes the rest down; a coin's report has its place before it arrives.
- **Signing up by phone:** a right code is taken on a second press too. It was refused, as already used.
- **The owner's desk:** "Sign-ins and security" says what each refusal was, whether it is the site doing its job or needs
  the owner, and tells Stripe's own messages from a stranger's.

**For the other chats:** `css/styles.css` says "No entrance animation on a view change". The owner's words above replace that
for what a tap brings in (`js/motion.js` has the rules it keeps: a transform only, never on a refresh or a scroll).
`html` no longer says `scroll-behavior: smooth`: a jump that should glide says `behavior: "smooth"` itself.

**For the owner to run:** nothing. To turn the touchdown change off: `sudo ./deploy/setenv.sh QB_TD_CURVE off`. The web
server settings waiting in docs/WHEN_YOU_ARE_HOME.md now list the two new files as well; the site works without them.

### 2026-12-29, 00:55 UTC · The main chat · a game short of three parlays takes a last step to three
- **Why:** "there should always be 3", and on Sunday 7 of the NFL's 15 games had posted fewer than three three-leg parlays:
  five whose legs made no other one with each on two of its parlays at most, two with fewer than three legs.
- **What a user sees:** such a game now fills to three. It takes its other priced props at 50% or better, then puts a leg on
  a third of its parlays, then takes a longer ticket. Each of those legs is named on its card, and the Record counts these
  parlays apart ("filled last, to make three"), so it will show whether they pay. A game that has its three is unchanged.
- **Still fewer:** where the legs our rules leave (no hurt men, no NBA leg the box scores don't back) are too few for three.
- **For the owner to run:** nothing. To turn it off: `sudo ./deploy/setenv.sh QB_ALWAYS_THREE off`.

### 2026-12-29, 00:50 UTC · The main chat · three of each parlay in every game report again
- **Why:** the owner, on the Lions' report, which had posted one of each: "there should always be 3 2leg td parlays and 3
  3leg td parlays and 3 3leg player prop parlays and 3 2leg player prop parlays in the game reports like we talked about".
- **What a user sees:** three two-leg and three three-leg player prop parlays on every game's report and, in football and
  hockey, three touchdown or goal-scorer pairs, college bowls included. A game that had already posted one of each keeps it
  and is filled to three at its next build. A game with too few good legs can still post fewer, and its report says why.
- **Not changed:** the NFL's three-leg touchdown parlays still post where the over/under is 44.5 or more, as the owner asked
  on the 27th. The rules that choose which legs a parlay rides, the hockey price rule, the last-week rule and no all-day
  touchdown SGPX stay on. Each rule still has its own switch (docs/GAME_REPORTS_2026-12-28.md).
- **For the owner to run:** nothing.

### 2026-12-29, 00:35 UTC · The main chat · the Status page's red lines

The owner sent the Status page: "Needs fixing: The nfl board's self-check: 7 of 646 claims fail (CROSSED 7)."

**What a user sees**
- **The Status page:** that line goes at the next NFL build. It was counting Sunday's finished games: their reports are
  the ones written before kickoff, and the check held them to matchup cards read again after the game, which a finished
  game's page never shows (`engine/boardtruth.py`).
- **Most Likely:** a pick that drops under 50% with no matchup read behind it now comes off whatever lowered it. One
  had stayed on the college basketball list tonight, and the Status page said so (`engine/likelyboard.py`).
- **Game reports:** when a player's card leans against the edge the report names and has no reason of its own to give,
  the report now says "though our own read on him leans the other way" (`engine/gamereport.py`).

**For the owner to run:** nothing.

### 2026-12-29, 00:20 UTC · The main chat · the playoff pages, redrawn

The owner: "Make the playoff charts look better. We can use better graphics on that page."

- **What a user sees:** the whole bracket on one screen in the NFL, NBA, NHL and college football, on a phone too, the two sides
  facing each other across a gold cup, drawing itself in once. The NFL page opens with who is in, who is racing and who is out,
  and each club's chance of every seed. The NBA and NHL show each club's chances as bars in its colours. College football's is
  the real twelve-team bracket with scores, our chance of each game still to play (members), and only the teams still in it.
  College basketball's is four regions, the bubble with its cut, and each conference's race on a line that opens. The NBA Cup's
  says who won each group and draws the final between East and West. "Just outside" names only clubs that can still get in.
- **100% and "clinched" mean it everywhere now.** The NBA, NHL, NBA Cup, college football and March Madness pages say 100%, 0%,
  "in" or "out" only of what is settled; until then the most is ">99%" and the least "<1%". The NFL page has done so since
  this evening. The Futures page says each club's chances as its league's playoff page does (from its next daily build), and
  Ask says a club has clinched only where the records prove it.
- **Week 18, before 10 January:** a coach's "will rest" and "will only play a series" are read as sitting out ("could rest" and
  "won't rest" are not), and a rest announced for this week still counts on Sunday after Saturday's games are in.
- **For the owner to run:** nothing.

### 2026-12-29, 00:20 UTC · The main chat · the owner's desk: who needs you, who was here, and several accounts at once

The owner: "I want a list of the account names that logged on each day, and I don't want the logons and all that to be
tracking me", and "select one or more accounts from the account list".

- **What the owner sees:** the site's own account, the founder's and the listed owners' are in none of the desk's counts, lists
  or hourly alerts, and a browser the owner signs in on sends no visits. At the top, who needs the owner today: a failed payment,
  a trial about to end, reports to answer, accounts made since the last look. "Who was here" is the last fourteen days with how
  many members were on each. The list can be searched, filtered, put in order and downloaded, an open account has the next
  one a tap away, and several can be chosen and promoted, signed out, suspended, left out of the counts or deleted at once.
  Before anything happens a panel names every account it will touch and every one it will leave, with why.
- **Names:** the list still says account numbers, because the Privacy Policy tells members it does. Opening an account shows who it is.
  New words for that page are written and wait for the owner's yes; with them the list shows usernames and emails, a tick on
  every row and "Select all".
- **Known limits:** the owner's visits count once more on each of their browsers, until the first visit signed in after this. Past
  hours and days stay as they were counted. The free sample report page (Codex's file) still counts the owner's view.
- **For the owner to run:** nothing. Adding another owner account is done on the box: step JK in `docs/WHEN_YOU_ARE_HOME.md`.

### 2026-12-29, 00:20 UTC · The main chat · the pages hold together on a phone and in the light theme

The owner: "The site can use better graphics and animations ... better ways the site moves and scrolls".

- **The Parlays page shows its players.** Every leg opens on the player's headshot in a ring filled to our chance of it, with the
  club's mark; the card's head has the clubs' marks and the whole parlay's chance in a ring. A leg that is in closes its ring
  green, one that missed red. On a computer two cards stand side by side.
- **What a user sees:** "Get picks" and the update time are whole on every phone. The Live tab gives each bet its room, says it is
  loading the moment it opens, draws once instead of jumping a screen, and puts each leg's game under its player. The Parlays
  page starts on its first ticket: how a list is built is behind "How these are built". "Bet it" is a full-size button on a phone. No words
  read through the top and bottom bars. The tabs on Parlays and Report Picks take one line. A started game says how its
  line moved, where it said "unchanged". Every row of Rankings & standings names its team. The Pick of the Day reads over its
  stadium in the light theme. Pick cards hold together on an iPad. A player's bars can be seen on the dark page. Small
  controls answer a finger. Every page opens a little lighter, because the More menu's styles load with the menu.
- **For the owner to run:** nothing.

### 2026-12-28, 23:40 UTC · The main chat · fewer and better parlays, and picks that know who is already in

The owner: "make sure everything is being done correctly and we're not putting out too many picks or parlays every day",
"NBA has been struggling", and of the last two NFL weeks: "a lot of teams have either clinched the playoffs, they're out of
the playoffs, so they're not trying as hard". Nine changes to what posts, each read on the record first; the owner said yes to
all nine on 28 December ("Yes to everything is it makes shit better"). The study is `docs/GAME_REPORTS_2026-12-28.md`.

- **What a user sees:** a game's report carries one two-leg and one three-leg parlay, not three of each, and in football and
  hockey one touchdown or goal-scorer pair, not three. Each is built from the game's likeliest legs, so a report shows three
  to five picks. No touchdown SGPX across a whole day, and no college touchdown parlays for the rest of the bowls. An NBA
  leg rides only when the box scores back it at its price. No leg that our own Edge list bets against, or that came only from
  the matchup shelf. Hockey's Most Likely list leaves out picks at a poor price. In an NFL team's last game, no overs on its
  quarterback, first back, first receiver or first tight end once it is certain of the playoffs.
- **Measured** on the 6,674 parlays settled since 16 November, at the books' own prices for each leg: as posted, 159 a day and
  -432 units; with the rules, 53 a day and +197. After what a book takes off for a same-game parlay that is about even, not a
  profit: most of the gain is posting less and leaving the worst legs out. The Record page counts at our own target price and
  so reads higher than either.
- **What it replaces:** the owner's three of each kind a game, of 19 and 20 November. Every pick a report shows still rides one of
  its parlays (7 December). A ticket already posted never changes, so each rule starts with games not posted yet.
- **Every rule is a switch**, and `off` puts the old one back: `QB_ONE_PAIR`, `QB_FEWER_PARLAYS`, `QB_NO_DAY_TD`,
  `QB_NO_BOWL_TD`, `QB_NO_ARGUED_LEGS`, `QB_LIKELIEST_LEGS`, `QB_LIKELY_VALUE_FLOOR`, `QB_NBA_SECOND_LOOK`, `QB_FINAL_WEEK`.
- **Past results move a little, by themselves.** Two grading faults are fixed: a man who did not play is void (he was graded on
  his last game), and an SGPX leg is graded from the row it was written down on. 46 settled parlays change result, about +17
  units together, and the report picks' own line goes from about -3.9 to -1.9 units. A box score the league corrects the day
  after now reaches the record too.
- **For the other chats:** this is the Reports & crypto and the Fantasy & CFB chats' ground (engine/gameparlays.py, gamereport.py,
  likely.py, sgpx.py). Hockey picks refused on price are no longer journaled. The heartbeat's `threes_short`, `twos_short` and
  `td_short` (launch.py, which Codex holds) still count against three, so they read as short on every game: that is this
  change, not a fault. The sign-up page (web/js/account.js line 3234, also Codex's) still says three of each.
- **For the owner to run:** nothing.

### 2026-12-28, 22:06 UTC · The main chat · the NFL playoff race says clinched only when it is

The owner: "We're showing teams have a 100% clinch chance when they actually don't, and they're still waiting on other games".
The page read "100%" and "0%" off ten thousand played-out seasons, so a club that made it in every one of them was printed
as certain, and it broke ties with only the first of the league's steps.

- **What a user sees:** on the NFL playoff race a club reads 100%, "clinched" or "out" only when no result the games left can
  have, ties included, changes it; until then the most a chance says is ">99%" and the least "<1%". Tonight that moves Seattle
  to 94% (it said 100%), Green Bay to 6% (it said 0%) and San Francisco's top seed to 88% (it said 99.5%), and it puts
  Denver, not Kansas City, on top of the AFC West.
- **How it was checked:** all 48 real playoff fields since 2002 come out right (the old rules had 10 wrong), and of 4,633
  "clinched" and "out" calls made along the way through those seasons none turned out wrong.
- **Still to come:** the same rule on the NBA, NHL and college pages and on the Futures page's NFL columns, and the new look
  of the playoff pages. They are on `claude/playoff-race-certain` until they are finished.
- **For the owner to run:** nothing.

### 2026-12-28, 02:00 UTC · The main chat · a lost parlay goes to the bottom of its list

The owner: "any parlays that have lost should always be pushed too the bottom of the list".

- **What a user sees:** on the Live tab (SGPX and each game's own parlays), a live game's page and the Parlays page, a parlay
  drops under the others as soon as one of its legs has missed. The rest keep their order.
- **For the owner to run:** nothing.

### 2026-12-28, 01:21 UTC · The main chat · the Parlays page's live lines come sooner, and an opened parlay stays open

The owner: the Parlays page took forever to load after the update. The page draws in 0.11 s at phone speed (0.09 s before);
the wait was the server's restart (its first live read took 11.9 s, then 0.2 s).

- **What a user sees:** live lines on started parlays show within about 2 seconds of the live read landing, where they could
  wait 15. A parlay opened just as the page refreshes stays open.
- **For the owner to run:** nothing.

### 2026-12-28, 00:56 UTC · The main chat · the game chat shows only on a live game's page

The owner, with the bar over the home page: "the game chat should only be shown on the live page and when on a live game".

- **What a user sees:** the chat bar and the chat card are on a game's page while it is being played, and nowhere else.
  Before a game its page keeps "Remind me"; after it, the fans' player of the game vote keeps a card of its own while it
  is open. A link into a room still opens it.
- **For the owner to run:** nothing.

### 2026-12-28, 00:44 UTC · The main chat · photos and the right club names on a tapped calendar day

- **What a user sees:** a tapped day's parlays on the Record's calendar wear their players' photos, and a hockey ticket
  read on the football board says Blues, not Rams. The photos are added in engine/parlayledger.tickets_on; server.py,
  which Codex holds, is not touched.
- **For the owner to run:** nothing.

### 2026-12-28, 00:44 UTC · The main chat · a tap on a parlay says why it was picked

The owner: "you should be able to click on these parlays and when you do it will give you a more in depth reasoning".

- **What a user sees:** a tap on any card on the Parlays page, or its "Why this parlay", opens each leg's reasons, why the
  legs go together (what one does for another, our chance of all of them beside the legs taken apart, the game it needs)
  and what could go wrong. All of it already came with the ticket; no new picks and no new chances.
- **For the owner to run:** nothing.

### 2026-12-28, 00:42 UTC · The main chat · a started parlay shows its legs live on the Parlays page

The owner: a leg "should be marked red if one of the legs has lost already or green if one of the legs has won already and
show that live line like how we do on the live page".

- **What a user sees:** on a parlay with one game started and one to come, each leg shows its number so far on a bar and
  what it still needs, green once it is in, red once it has missed, and the card says where the parlay stands. It reads
  what the Live tab reads, every 15 seconds while the page is open.
- **For the owner to run:** nothing.

### 2026-12-28, 00:36 UTC · The main chat · the home page's four shortcuts lead with the reports and parlays

The owner, circling the row: "reorganize this bar now that we prioritize other things like the game reports and parlays".

- **What a user sees:** Game Reports, Parlays, Most Likely, Fantasy room. It was Fantasy room, Most Likely, Edge Picks,
  Bankroll; Edge Picks and Bankroll are still in the menu.
- **For the owner to run:** nothing.

### 2026-12-28, 00:35 UTC · The main chat · the owner's desk opens at once

The owner: "The owners desk is super slow too load". The live heartbeat had its slowest answer at 6.1 seconds.

- **What the owner sees:** the desk draws straight away. Today's picks, each sport, the site's health, the usage counts
  and the morning line show the last ones worked out (or "Adding this up…" after a restart) and fill in on their own.
- **How:** those sections run on a thread of their own and are kept (engine/ownerdesk `SLOW`). The rest is read fresh,
  so a button's work still shows. The journal is read 4 times a round, not 9, and record.json only when it changes.
- **Measured here** on 60,000 bets: 348 to 185 ms the first time, 199 to 4 ms after.
- **For the owner to run:** nothing.

### 2026-12-27, 22:44 UTC · The main chat · a promo code box on the sign-up form

The owner: "have it to where you can put the promo code in the settings and on the paywall page where you first start to
make an account". This is the free-access code (`QB_CODES`, engine/redeem), not a Stripe discount.

- **What a user sees:** an optional "Promo code" field on both sign-up forms. The code is added as soon as the account
  exists. A refused one says why and can be typed again or skipped. Settings keeps its own box.
- **Codex:** this edits web/js/account.js, which `codex/social-login` holds, on the owner's word ("Push everything").
  It touches the sign-up form, the phone form and `followStep`, none of which that branch changes. Merge before you push.
- **The welcome emails** (12:03 UTC entry) go live in this push, still switched off.
- **For the owner to run:** nothing.

### 2026-12-27, 21:23 UTC · The main chat · three-leg touchdown parlays in high-scoring games

The owner: "we should have 3-leg touchdown parlays posting for the game reports as long as the over-under makes sense
... figure out what the median is for that". Football only.

- **NFL:** a game with a total of 44.5 or more posts up to three, under its touchdown pairs. 44.5 is the median total
  (2021 to 2026). On 2,023 games since 2019 the likeliest three scorers all scored in 8.0% of games at 44.5 or more,
  4.0% under it (engine/gameparlays `TD3_TOTAL` has the numbers).
- **College:** the bar is the median of the box's own stored totals (`td3_median`). Its hit rate by total is not
  measured.
- **The Record** counts them on their own line, never with the pairs. They are not in the featured games' record nor
  the simulation's count of a game's parlays. The pairs and the SGPX are chosen as before.
- **For the owner to run:** nothing. Off switch: `sudo ./deploy/setenv.sh QB_TD3 off`.

### 2026-12-27, 21:09 UTC · The main chat · a parlay leaves the Parlays page when its last game starts

The owner: "When games are live, they should not show on this page unless they are parlayed with a game that is still
waiting to start". This changes the rule of 24 December, which took an SGPX parlay off at its first start.

- **Parlays, Report Picks and the reports:** an SGPX parlay is listed until the last of its games starts (engine/sgpx
  `leaves_at`, `over`), then only the Live tab has it. A 1 PM leg with a 4 PM one stays; two 1 PM games go.
- **While one of its games is on:** it stands under the ones still to bet, names the game that started and has no
  Bet it. `starts_at` and `begun` still mean the first start, so which parlays post has not changed.
- **A parlay no build could time** is read off its own games; before, it stayed on the page through them.
- **For the owner to run:** nothing.

### 2026-12-27, 12:03 UTC · The main chat · three welcome emails, built and switched off

The owner asked for a welcome series and has approved the words.

- **What a user sees:** nothing yet. engine/welcome.py writes a new account three emails (at sign-up, the third day,
  the sixth), and sends none until `QB_WELCOME_EMAILS=1` and `QB_MAIL_POSTAL` are set on the box.
- **Do not switch it on yet:** the Privacy Policy and the unsubscribe page still need a line about these emails.
  Both files (web/privacy.html, server.py) are reserved by `codex/social-login`. docs/EMAIL.md has the list.
- **For the owner to run:** nothing until those lines are live.

### 2026-12-25, 23:20 UTC · The main chat · a swipe waits for no script

The owner: "scrolling on any page on the site is glitchy and the top tab glitches when u scroll and it's laggy".

- **Every page:** the guard that holds the page still behind the open menu could cancel any swipe, so an iPhone made each
  one wait for the page's script, menu open or not. It is on only while the menu is open (web/js/app.js `drawerHold`).
- **The top bar:** on the open Duo its sheen slid with the scroll, which painted the bar and the sidebar again every
  frame. It stands still. An invisible shimmer on the logo is gone.
- **Home, on a touch screen:** the shine on the name and the wind lines on the tiles hold still. Measured on Home at a
  phone's size, Chromium slowed four times: about 7 ms of drawing a frame before, about 1 after. Not measured on an iPhone.

### 2026-12-25, 21:26 UTC · The main chat · no SGPX parlay before a report is out, and every parlay says when it was posted

The owner's request on Christmas: at noon, with only the Packers game's report out, there were SGPX parlays of the Bills
and Rams games, "neither of those game reports" written.

- **Which SGPX post:** every ticket has a leg from at least one game that has posted its report and picks (engine/sgpx.py
  `unwritten`, every league). The day's first set is still up to three of each kind; places in its pool are kept for the
  posted games' legs. The later sets already worked so. The NBA's later windows, which since 16 December posted whole with
  the night's first, post once one of their own games has; the day's tickets are what is up before the first tip.
- **The Parlays page:** each card says "Posted 12:05 PM · 3 hr ago", with a green "New" for its first hour. SGPX by their
  own time; a game's own parlays by a time kept from this build on (engine/gameparlays.py `posted_at`), so ones posted
  before it say none.
- **Tests:** two of tests/test_new_sgpx_post_from_the_later_games.py's days and the NBA night's were built on tickets the
  rule now stops; the days were moved, what they check was not.

### 2026-12-25, 20:52 UTC · The main chat · the live football page keeps its field between plays

The owner asked for it during the games, so it went live then. web/js/detail.js only. The feed has no ball spot after a
score, on a kickoff and at a stop in play, and the page dropped the whole field; it stays now with no ball on it, saying
"Waiting for the next snap" or the stop's own word (Halftime), and the ball comes back with the next spot.

- **Not started, on the owner's word ("Save it for later"):** the heartbeat's "The nfl sims still play a man ruled out
  (outs 0, left 0, kept 2)", read 25 December 20:40 UTC (simgame_build.py outs; the injury readers).

### 2026-12-24, 21:32 UTC · The main chat · the Record page's tabs take one line of a phone

The owner's OK. web/css/record.css only: the six tabs that hold under the bar fit on one line from 360px up and their
sentence is left out there, so they hold one short row where they held 138px. Wider screens are as they were.

### 2026-12-24, 16:45 UTC · The main chat · the Record's calendar shows big days at a glance, and a day is easier to read

The owner: "make the calendar like pop more for when there's like really good days", and a tapped day "should be more
in-depth and easier to read". web/js/record.js and web/css/record.css; every sport and every book.

- **What a user sees:** winning days wear stars and losing days red arrows at the same sizes: one from 20 units, two from
  50, three from 100 on the report picks' calendar (2, 4 and 8 on the Edge and Most Likely ones, whose stakes are
  smaller). Two stars is a gold-tinted tile, three a solid gold one. The colour used to stop deepening at 2 units,
  so nearly every report day looked alike. A key sits under the grid and the month's total above it.
- **A tapped day:** its total, record and hit rate; its three best hits; where the units came from, as bars; then every
  bet in folds (SGPX, game parlays, picks), what won before what lost.
- **Other chats:** nothing to do. The numbers are the same ones, drawn differently.
- **The Fantasy page** (the Fantasy chat's area; the owner asked for it here): its grid of section tiles scrolls away with
  the page (web/css/fantasy.css). It was held under the bar as every one-line tab row is, and took 262px of a phone.

### 2026-12-24, 11:50 UTC · The main chat · SGPX parlays leave the parlay pages when a game starts, and new ones post from later games

The owner's request, every sport: "those parlays are still showing as able too bet on the parlay pages so they need to
be removed when the games start and new parlays can replace them if there is later games in the day", filled "with other
game report parlays and picks just how we select the other parlays and picks, I don't want too just force random
parlays", with the timing worked out. Commits `f6201260` to the one with this entry. Pushed at once because the owner
asked for it at once.

- **What a user sees:** an SGPX parlay is off the Parlays page, Report Picks and the game reports at the listed start
  of its first game, by the reader's own clock, on a page left open too. In the Simple view a card somebody is scrolled
  past keeps its place and loses its Bet it button, at once on coming back to a phone that slept through the start. A
  page redraws at the start, never while it is being scrolled, and what the reader is on stays where it is. The Live
  tab still follows it and the Record still grades it. When none is left to bet, the page says so, and when the next
  ones are due. A game's own report parlays leave the same way, waiting for a late tip when the scoreboard says the
  ball is not up yet.
- **New ones:** once one of the day's windows has started, the day's SGPX are topped back up to three of each kind
  from the games still to start: the reports' own posted picks, the same rules and caps as the day's first ones. Never
  a leg a report only filled a ticket with, one under 60%, a player ruled out since or taken down by the books, a
  number they have left, the other side of an open ticket, or a leg already on two of the day's tickets of that kind.
  When nothing qualifies nothing posts. Each says "From Saturday's later games" on its card.
- **The timing:** a game posts its picks 75 minutes before an NFL kickoff and 90 before the others, so the ones already
  posted are used first; a ticket waits for a game about to post when that leaves half an hour to bet it; a game that
  posts too late for that (Sunday night's beside a 4:05 kickoff) gives its leg as built now, beside one that has
  posted, and the ticket says so. None posts within 15 minutes of a start, and the page names a time only for games
  the books have priced props in.
- **How many:** replayed on 14 kinds of day, 5 to 8 on an NFL or a three-window day, 12 on a busy NBA night, 18 on a
  college football Saturday, 51 on a 40-game college basketball Saturday.
- **On the record:** they are graded with the day's SGPX, marked "later" in the ledger's `fill` column, so the two can
  be read apart (docs/RUN_NEXT.md 01l). Off without a push: QB_SGPX_LATER=off (01l has the command).
- **For the owner:** the list of what is waiting is at the top of docs/WHEN_YOU_ARE_HOME.md.
- **Other chats:** engine/sgpx.py `attach` can now add tickets to a posted `day:` entry (each carries `later` and
  `posted_at`); a posted ticket itself still never changes. engine/gameparlays.py marks a leg its report did not pick
  `filler`. web/js/report.js `startWatch(view, times, draw)` is the one clock the Parlays page, Report Picks and a
  game's page redraw by as games start; web/js/app.js `tipWatch` (a late tip) now waits for a still page too.

### 2026-12-23, 22:30 UTC · The main chat · the owner's hourly visitors alert, a security round, and the site ready for the daily videos

The owner's request, with a ChatGPT agent about to post daily videos on Instagram and X. Commits `4dff2cbf..68f57767`.

- **The owner's phones and desk:** a push every hour with the people who came, their visits, the accounts that signed
  in, new accounts and trials, and which network sent them; a card on the owner's desk with the last two days hour by
  hour, and two switches (hourly on or off, at night too). engine/ownerhours.py keeps totals only: no account, address
  or browser. The policy's analytics section says so. Somebody who arrives signed out and signs up is "signed in" that
  hour, and a phone is knocked once for each of its owner's alerts, so the hourly line covers no other.
- **What a visit is now:** each arrival once, under Instagram, X, TikTok, YouTube, search and so on; coming back after
  half an hour is another; robots and the page behind the sign-up are not counted. Page views read lower from this
  date for that reason. The free sample page counts its visitors too.
- **What a user sees:** a new password, or signing out everywhere, also removes passkeys, phone alerts and the
  calendar and widget links, and says so. Names that look like the site's or like support are refused. Three reports
  from accounts a day old, or eight from any, hide a post. The sign-up is usable about a second sooner on a slow phone.
  Shared links show their picture everywhere, the free sample's included.
- **Under the hood:** the if-he-sits chances are for members only; a slow or half-sent request no longer holds up
  everybody else; sign-in tries, reset emails and sign-ups have limits by address and by account (a stranger cannot use
  up a member's own, and members a day old get 65 of the day's 90 reset emails); another site cannot
  post a sign-in; a Stripe message that failed is applied when Stripe sends it again; the sign-up screen's first look
  is built once for a crowd instead of once each; the minute's slip check reads one member at a time.
- **Boards that vanished at each restart:** the check after the paywall's seal counted "picks": 4, a plain number the
  seal leaves on purpose, as a leaked row, and took the NBA's and college basketball's boards off the site, for members
  too, until their next build. It reads what the seal reads now (engine/gate.py `_count_paid`).
- **A new visitor downloads 1.4 MB, not 2.1:** the app's own copy asks whether the browser's file still stands instead
  of downloading it twice, and the plans read the slim record. /sw.js costs the app 0.2 ms, not 5.4, and a visit's
  count no longer waits on the disk.
- **Phone alerts no longer hold up sign-ups:** a send kept the accounts file locked from its first phone to its last
  (23 s for 150 phones), and every sign-up, sign-in and saved bet in that time failed. Each phone is its own save now.
- **Shared player links:** /player/<name> cost 127 ms of the one processor a visit and costs 0.5: engine/routes.py keeps
  the names in a table instead of searching 57,000 of them. A player's or a team's page that nobody has open yet is
  made once for a crowd, not once each, and one address gets 60 new ones a minute. A tool that checks a link by its
  headers alone is told /record, /nfl and the player links exist.
- **A rush the site could not carry is said:** requests turned away because every slot was taken are in the hourly
  line, on the desk, and an alert of their own from 40 in an hour. Those people are in no visit count.
- **Caddy, for the owner to install (docs/RUN_NEXT.md 01k):** a missing board is a 404 and not the home page; /record,
  /nfl and player links open the page even while the app is busy or restarting; and the visit log leaves out the
  headers every reply repeats, so the same space holds about three and a half times as many visits.
- **For codex/social-login:** posts to the account doors from another site are refused now (server.py
  `_from_elsewhere`). Apple's sign-in callback arrives as exactly that, so `/api/account/social/apple` has to be let
  through there when that branch lands, with its own state check.
- **Files other tasks have reserved:** codex/growth-nfl holds web/index.html, the free sample page (web/sample-nfl.html,
  web/js/sample-nfl.js) and engine/analytics.py; codex/social-login holds server.py, web/privacy.html and
  web/js/account.js. Asked on 23 December, the owner said yes to changing those seven while they are reserved. The
  claims are left as they were, and this merges with both branches without a conflict.
- **The privacy policy's new words and going live:** approved by the owner on 23 December, the exact words shown first,
  to go out without an email to members (totals only, nothing about a person). Its "last updated" date is unchanged.
- Box: read-only checks in docs/RUN_NEXT.md 01k.

### 2026-12-22, 22:30 UTC · Fantasy & CFB · the least price to take a parlay stands out

- Read 01h: this season's graded game tickets made money at our take price in all four leagues, and the NFL's and the
  NBA's lost at the legs' own prices multiplied. The price decides a ticket, and the card said it in small grey words.
- What a user sees: on a game report's parlays, before the game, a box: "Only at +206 or better. Pass if your book pays
  less for the whole parlay", with what the legs multiply to now and whether a book is likely to pay enough after its
  same-game cut. The repeated words are gone. The parlays page and the Simplified View say to pass on less too.
- Which tickets post, their prices and the record are unchanged. Files: web/js/report.js, bestparlays.js, simple.js,
  web/css/report.css and tests. This push also carries the 19:30 docs entry below.
- Nothing to run on the box.

### 2026-12-22, 19:30 UTC · Fantasy & CFB · read 01h answered, and a correction (docs only)

- The owner ran 01h. Red-priced legs do not drag hockey's tickets, and college's heavy legs are not proven to: no
  ticket changes. The numbers are at the end of docs/GAME_REPORTS_2026-12-16.md.
- **Correction to the 16:20 entry below:** "closer, still low" was the scoring, not the sims. College box scores list
  only men who caught a ball, so the grade leaves out the men the sims gave a catch who had none. Replayed over 120
  October and November games, a starter's throws are 26.1 against 25.9 real and a receiver's catches 2.2 against 2.4.
- Nothing to run on the box.

### 2026-12-22, 21:15 UTC · Reports & crypto · the privacy policy names where a wallet's address goes

- web/privacy.html, section 2: one item in the words the owner approved on 22 December, after "Your settings". The "Last
  updated" date is unchanged; whether it moves is the owner's to say.
- **Codex:** this file is reserved by codex/social-login. The owner said to add the item now rather than wait (22
  December). It sits well below your sign-in item, and your branch merges with it cleanly (tried). The request to add it
  in the entry below is done; nothing is left for you to do about it.
- The engine half of the wallet fix (cccab36a) starts with the server's next restart. Nothing to run on the box.

### 2026-12-22, 16:20 UTC · Fantasy & CFB · college sims start the right quarterback

- College's sims were starting the wrong passer for about half the teams. Our board has a row for every passer with
  four games on file, hurt or benched ones too, and the sims took each for a man a book had priced. Now only a passer a
  book prices starts, else the starter the board names; and receivers and backs who had stopped playing, whom no book
  prices, are left out.
- Measured on twenty December games replayed with stand-in lines and projections: the right starter for 35 of 40
  sides (21 before), 19.5 throws a passer against 25.9 real (14.4 before), a receiver's catches 2.29 against 3.25
  (2.17 before). Closer, still low.
- What a user sees: college Sim Games pages and the simulation numbers in college reports change as each game is
  played again (once each, upcoming games only). **Some college picks on the Over/Under page can change before they
  post**, and the Simplified View's and live tracker's copies with them; the owner approved it. Posted picks keep their
  side. Report picks, parlays, SGPX, Most Likely and Pick of the Day do not read these sims.
- Files: engine/simgameboard.py (CFB_BOOKED_ONLY), engine/simgame.py (college's version 22 to 23), test_sim_college.py,
  and the version number in the sim tests that name it. The NFL's sims are as they were.
- Commits f1f9a9a7 and 49fef556 (built off), and the one that turns it on. Nothing to run on the box.

### 2026-12-22, 15:25 UTC · Main chat · release of Codex's paywall spacing

- Codex's `b4a3564f` and `fe19b81d` merged onto live `cccab36a` at the owner's request, code and test unchanged.
- What a user sees: on the plans page, "Read a free sample report" has its own row and no longer touches the header logo
  on a phone.
- Nothing to run on the box.

### 2026-12-22, 15:07 UTC · Codex growth · Paywall spacing release candidate

- Commit `b4a3564f` gives “Read a free sample report” its own row below the paywall header.
  A signed-out browser test checks spacing and campaign tags at 390px and 1440px.
- No billing or data changes. No host setup needed. Verify rollout separately.

### 2026-12-22 UTC · Reports & crypto · live

- What a user sees (members' wallets on the crypto page): a wallet link or QR text (bitcoin:…, ethereum:…, solana:…) and
  an address copied with an unseen character are read. When the first explorer does not answer, a second is asked
  (blockstream.info for Bitcoin; PublicNode for Solana and the five Ethereum-style networks). A part nobody read stays as
  last read, and the page says so. An address on another chain is no longer taken for an empty Solana wallet, and what
  was pasted is named when it cannot be read. A recovery phrase or a private key is refused, dropped from the form and
  never sent. An empty wallet says that an exchange's deposit address reads as zero.
- The owner's bug ("not even my wallet address") is not confirmed fixed: the page and the server work end to end on an
  emulated phone with the explorers faked, and which explorers answer the box cannot be seen from a chat.
- For the owner, optional and read-only: RUN_NEXT 01j, now with `python3 -m engine.cryptowallet --check`.
- **For Codex (web/privacy.html is reserved by codex/social-login).** The policy does not say where a wallet's address
  goes (true since 15 December; the card on the page does). The owner approved this wording on 22 December. Please add
  it to that branch as an item of section 2, after your sign-in item, with the explorers named again in section 6; or
  release the file and this chat will add it. The owner approved the words only: whether the "Last updated" date moves
  is not settled, and that date is the version engine/consent.py records with each yes.

  > If you add a crypto wallet, its public address is sent to our server, held in memory for about two minutes and not
  > written down. We send the address to public blockchain explorers to read its balance: mempool.space, Blockstream,
  > Blockscout, Solana's public RPC and PublicNode. Your list of wallets stays in your browser.

### 2026-12-22, 14:50 UTC · Fantasy & CFB · finished parlays leave the Live page

- The owner, 21 December 9:33 PM ET, over 48 finished NFL SGPX parlays: "not being tracked live and not disappearing
  when the game is over". The NFL's and college's scoreboards list a whole week, so a ticket stayed until the week
  ended, while a game's box file is deleted 36 hours after its last write: every leg then read "not in the box score"
  under "Alive".
- What a user sees: once every game of an SGPX parlay is over it folds into a closed "finished" line, and at 5 AM
  Eastern it leaves the Live tab (graded on the Record page). A finished game's report bets do the same. A finished
  ticket with a leg not settled says "Over ... waiting on the official result", never "Alive".
- Hockey: past the eight games whose box a pass reads, a game keeps the lines of its last read, so every game of a
  full night is followed. An ended game is asked fresh, so its legs are not called on mid-game numbers.
- Which tickets post, their prices and the record are unchanged. Files: engine/reportlive.py, web/js/report.js,
  web/js/app.js (the report panel's footer count), livescore_build.py (nhl_box_pass), and their tests.
- Nothing to run on the box.

### 2026-12-21, 22:01 UTC · Codex growth · PR #6 release candidate

- Reviewed commits `305b7438`, `a039bb2f`, `ffe0805c` and `0aabad37`. The free Bears–Bills
  retrospective opens from the homepage without a login or card. It links to the public Record
  and, when available, the monthly trial. The sample is separate from graded picks.
- Existing first-party analytics can show campaign views and trial button clicks by channel.
  Confirmed trial starts remain sitewide. No billing changes or new server setup.
- Operator checks and rollback are in docs/growth_nfl/RELEASE.md. This timestamp records
  preparation only. Verify deployment separately against the running revision.

### 2026-12-21, 13:30 UTC · Main chat (Pick of the Day / box speed) · live

- Commits `86cd2dd8`, `67151e5a`, `43e77ab4` (live earlier today as f34d07ad), then `4e34c0f4`, and now the
  calibration naming with its two test fixes.
- **A weekly fitter is cut off at its hour even while the chores rest.** Yesterday 06:20Z: load 4.9 on the one
  processor, a plain 404 answering in 14 s, and the deep refit started at 04:09Z still running at 06:20Z — 131
  minutes on a fifty-minute budget under an hour's ceiling, because the daily chores had stopped at their time limit
  and were resting. The ceiling was enforced only inside the daily lane (`maintenance.reap_children` off
  `run_if_due`), and a lane killed at its limit leaves its fitters running and takes the in-memory child list with
  it, so nothing read the pid files until the lane woke. The board loop reads them every cycle now
  (`launch._reap_weekly` → `maintenance.reap_weekly`). Verified live on 4e34c0f4 at 13:07Z: step_fail {}, nothing
  cut off, cycle 1,383 s against 67 minutes the night before, daily maintenance 60 s against 3,155.
- **The stale-calibration warning names which markets are old.** It said college basketball was refitted on
  18 December with the oldest of its five markets still 29 November and left it there. `cbb_count` refits four of
  them (ast, fg3m, pts, pra) and `count_cbb.store.off_curve` was empty, so every market a per-market refit touches
  was current and the stale one is the fifth, which no per-market refit touches — it waits on the whole-league `cbb`
  piece, still owed in the round of 2026-12-16. `deepfit.temperature_ages` carries `by_market` and the warning names
  the markets on the oldest day.
- A user sees: nothing on the pages. Both changes are the box's own health, and the second only changes what the
  Status page's warning says.
- **Correction to docs/FOR_CODEX.md, dated in the file:** its first item said `nba_count` had stalled eleven days.
  It has since finished — the NBA's oldest fit is 2026-12-15 — so that item is history, and the live instance of the
  bug is college basketball's. The same file's MLB item is corrected too: that work is already live as `d1517b46`,
  as docs/CODEX_HANDOFF.md showed.
- Reserved under `claude/main-potd-speed`: engine/deepfit.py, engine/livecheck.py and the two tests. Released after
  this push.
- Nothing for the owner to run on the box.

### 2026-12-21 13:40 UTC · Reports & crypto · live (docs only)

- docs/RUN_NEXT.md 01j: two read-only commands for the owner. One shows why a wallet address will not add (each call's
  answer code from the web server's log, and the security log's line for an explorer failure). The other times one
  crypto build on the box, which runs every 5 minutes on its one CPU.
- Correction to the midday entry below: the DCA push that went live was e85e3a60. It also carries the box style fix:
  the DCA plan box is a tint, not an outline, because test_no_hard_lines and test_design_tells failed on 3ef9f447
  without it.
- For Codex and the owner's note of 21 December: no Claude chat has SSH or any shell on the box. Server-side reads go
  into docs/RUN_NEXT.md for the owner to run, as CLAUDE.md says. Nothing to run on the box for this push beyond 01j,
  which is optional.

### 2026-12-21, midday UTC · Reports & crypto · live

- Commits 995e1a0a, ea213b03 and 00b7f363 (with this entry), on top of the live tip d4236802.
- What a user sees: both holding forms on the crypto page (a coin's page, and adding a coin at the top of Markets)
  take an optional DCA plan: dollars each buy, a day / a week / a month, and a start date. From the day after it is
  saved, each buy is added to the holding at that day's closing price (from the coin's own daily candles), before
  fees, so the balance, the Watchlist sum, the average paid and the holdings chart grow on their own. Kept in the
  reader's browser only, like the holding. The owner's ask of 17 December.
- 995e1a0a: comments and docs only. Coinbase sends 350 hourly candles a request, not 300 (measured on the box on 17
  December); a dated correction in docs/AUDIT_2026-12_CHANGES.md.
- Paused at the owner's word on 17 December, under the weekly usage limit: the nightly code-health run
  (trig_0132CD3JgU6TJTijmBjCWuf1) and this chat's 3-hourly sync check-in. Both are paused, not deleted, and come back
  on only when the owner says so.
- Nothing to run on the box. Still open: adding a wallet address does not work for the owner; the cause is in the
  box's log, not readable from here.

### 2026-12-20 18:38 UTC · Codex · phone startup and NBA handoff

- 17f999fa waits for the sidebar before fetching its record and reduces
  repainting on phone placeholders. The first visit is 392,653 compressed bytes.
- f99ef7d8 updates the NBA investigation in docs/CODEX_HANDOFF.md.
  The live refit finished all 11 markets on existing code. No calibration
  settings changed and no manual server steps are needed.

### 2026-12-20 14:39 UTC · Codex · phone record styling

- 23774d9a uses a class for the record space to meet the stylesheet
  check. First visit measured 392,534 compressed bytes. No manual steps.

### 2026-12-20 14:22 UTC · Codex · phone controls

- 6ea254ab skips measuring the hidden game arrows and navigation
  underline on phones. The arrows are checked again when the screen
  widens. The first visit measures 392,535 compressed bytes.
  No manual server steps.

### 2026-12-20 14:14 UTC · Codex · Most Likely on phones

- 80c6f9db reserves room for the league record. On a 412px phone the
  picks moved 82px as the record arrived. Three repeat loads showed no
  shift. The first visit now measures 392,499 compressed bytes.
  No manual server steps.

### 2026-12-20 UTC · Codex · phone download size

- fddc9642 keeps the drawer breakpoint intact. 16bf1c20 trims CSS indentation in the
  served copy. The first visit measured 392,400 compressed bytes, 816 below
  the 384 KiB budget. No manual server steps.

### 2026-12-20 UTC · Codex · phone startup and coordination

- c4a0cd3a keeps hidden tabs queued on phones and draws them on navigation.
  It skips sticky row measurements before scrolling and reuses the home links.
  No model, ticket or server setting changes. No manual server steps.
- All sessions should read [the shared procedure](COORDINATION.md), check
  branches and run `python3 docs/claims.py list` before editing. The
  coordination setup and test fixes below ship in this batch.

### 2026-12-20 UTC · Codex · NBA Cup browser coverage

- 2218d22d selects the Cup tab for the Cup fixture even when the playoff race
  opens first after December 17. No site changes or server steps.

### 2026-12-20 UTC · Codex · handoff verification and browser permissions

- a90f1e7e records that the September MLB performance patch already shipped as d1517b46.
  See [the handoff checks](CODEX_HANDOFF.md) for the remaining NBA calibration question.
- a24e2a94 tests both notification permission states in the browser. No change to
  the site, model picks or notification prompts. No server steps.

### 2026-12-20 UTC · Codex · shared task reservations

- eb9350a7 adds shared instructions and path reservations for Codex and Claude Code.
  Read docs/COORDINATION.md and run `python3 docs/claims.py list` before editing.
  No site behavior changes or server steps. Existing sessions should fetch and read the new instructions.

### 2026-12-20, 07:20 UTC · Main chat (Pick of the Day) · live

- Commit `86cd2dd8`. **Why the site was slow this morning, and the fix.** The owner: "the site is running very slow
  right now". The 06:20Z heartbeat: load 4.9 on the one processor, `/api/record` answering at a p95 of 70 s,
  `/api/recommendations` 25 s, and a plain 404 taking 14 s on a live read from here. The cause: the deep refit started
  at 04:09Z was still running at 06:20Z — 131 minutes on a fifty-minute budget under an hour's ceiling — because the
  daily chores had stopped at their own time limit and were resting. The hour is enforced by
  `maintenance.reap_children`, which only runs inside the daily lane; a lane killed at its limit leaves its fitters
  going and takes the in-memory child list with it, so nothing read the pid files on disk until the lane woke two
  hours later. The board loop now reads them itself every cycle (`launch._reap_weekly` →
  `maintenance.reap_weekly`), whatever the lane is doing. Test with two controls.
- A user sees: pages and the picks they draw answer at their normal speed again once a runaway fitter is cut off on
  time instead of two hours late.
- Not fixed here, and the reason the refit runs every night at all: the deep round of 2026-12-09 still owes
  `nba_count` after 11 days, so `deepfit.behind` gives it a second run every day as well. The NBA's oldest
  calibration market is still 2026-10-17. That is task #457's ground and is next.
- Nothing for the owner to run on the box.


### 2026-12-17, morning UTC · Fantasy & CFB · live

- Commits: 3157ac33 (the NBA's SGPX windows all post before the night's first tip, and stay as drawn), 53d4c95e (the
  waiting words say so), 46451e02 (the value picks' pause), 1d2a9e4e (the pause on, at the owner's yes), merges of the
  live tips 6c5cdde5 (the main chat's Pick of the Day) and d1b17264 (the Reports & crypto chat's crypto page), then
  this entry. Engine files changed, so the site restarts.
- What a user of the site sees:
  - NBA SGPX: every kickoff window's tickets post with the night's first window, before the first tip. On 16
    December (tips at 7:00, 7:30, 8:00, 8:30 and 9:30 ET) the 8 PM window could not post until 7:00, as the first
    games tipped. A later window's game still to post gives its legs as built then, and its tickets say "Picked
    before ... posted its own picks", as the day's tickets already do.
  - Every league: once a window's first game tips, no window is drawn again from the games left. Before, a new 7:30
    window posted the 7:30 and 8 PM games' legs a second time after the first tip.
  - Value picks: a league's value picks stand down while its Edge book's last 100 graded props are clearly
    losing (z -1.5 or under), and come back once they recover. On this season's record it would never have fired
    in the NFL, college football or the NBA.
- For the owner on the box: nothing to run. To turn the value picks' pause off:
  `sudo ./deploy/setenv.sh QB_VALUE_PAUSE off`, then `sudo systemctl restart qellys`. To put the NBA's later
  windows back on their own games' time: `sudo ./deploy/setenv.sh QB_SGPX_EARLY off` and the same restart.
- Another chat's area: engine/sgpx.py, which the Reports & crypto chat also works on; its branch had not changed it
  when this was pushed.

### 2026-12-17, morning UTC · Reports & crypto · live

- Commits: b9f85247 to 3068f66b and this entry, on top of the live tip 6c5cdde5 (merged in: the main chat's two Pick
  of the Day pushes, the Likely pick's switch among them, and the Fantasy & CFB chat's value picks; no file of either
  is touched here). TradingView's Lightweight Charts 5.4.0 is vendored under web/vendor with its licence and notice,
  and loads only when a chart draws with it (b9f85247). The Markets tab of the Crypto page opens on "Your crypto"
  (ad006361, 8be45161). Every coin's chart and Compare are TradingView's (f555a1c5), and the Guide says how to move
  through them (ac96c964). The day and the week are Coinbase's hourly candles where it lists the coin: the builder
  asks for each listed coin's last 300 hours every half hour, about 23 requests a run (384fed84), and the page draws
  them (406ba2d6, fea97117). A review of the top found fourteen things; thirteen are fixed (0063ddb8 to 08c86e44) and
  the fourteenth, the mouse wheel zooming a chart, is how the library works. A review of the coin chart's move to
  TradingView found seven things, and all seven are fixed (db7c7fcb to 5a260cf8); five more, found on USD Coin's
  charts and by the full gate, are fixed too (b7c311ce to fb0fa81a), and two more reviews of the candles found three
  more, fixed too: each hourly fetch reaches the page in its own run (7687337c); three weeks of hours are kept, so
  where every hour trades the 200-hour average spans the week (5759a5bc); and a coin away longer than Coinbase's
  300-hour answer starts its hours afresh, with no hole (d4658014). Each change has a test that fails on the code
  before it. The detail is in docs/AUDIT_2026-12_CHANGES.md ("16 December, evening: the Crypto page opens on the
  reader's own coins, on TradingView's charts").
- What a user of the site sees: the Markets tab starts with "Your crypto": the coins typed into this browser and, for
  a member, the saved wallets, added up to the cent, the move over the span picked (24H, 1W, 1M, 1Y, All), and a chart
  of that total that drags back through time, then the Crypto and Cash rows. With nothing saved it shows $0.00 and a
  form to add a coin. The line is today's coins at past prices, and the note under it says so. Each coin's chart now
  drags back through its whole history with the dates along the bottom, zooms with a pinch, the wheel or the dates,
  and has "Latest →" to come back; Volume, RSI and MACD sit in panes of their own. 1D and 1W are candles an hour each
  for the coins Coinbase lists, up to three weeks of them to drag back through; for the rest, CoinGecko's line, which
  now reads its price under the pointer. A dollar
  coin's axis and readout read 0.9996, not 1. The hourly charts follow the time zone picked in Settings, as every
  other time on the site does. TradingView is credited in each chart's corner and at the foot of the page.
- For the owner on the box: nothing to run. The site restarts once to pick this up. The crypto build asks Coinbase for
  about 23 more requests a run (its hourly candles), inside a 30-second budget; data/crypto/hourly/ is new.
- Another chat's area: none. The files: web/js/crypto.js, web/css/crypto.css, web/js/visuals.js, web/vendor,
  crypto_build.py, engine/sources/coins.py, their tests, and one line in engine/maintenance.py's list of prunable
  caches (cb_hourly_, beside cb_daily_).

### 2026-12-16, 22:55 UTC · Main chat (Pick of the Day) · live

- Commits: 164ad110, dfec5b7b, d75865ab, c0c6b265, 033ec101, 283e270e and this entry, merged with the live tip e24c3172 (the
  Fantasy & CFB chat's second push, entry below), on top of bff93ec8 (this chat's push at 17:51Z, further below). Each has a test that fails on the code before it.
- What it is: the Likely Pick of the Day (S1, the audit's shadow book) is now every league's Pick of the Day but the
  fight card's, at the owner's word at 18:07Z ("Yeah switch too the likley picks and update any picks of the day too
  show those instead"), ahead of its registered 120-pick test, which still reads as description. Each league's pick
  is the one board's first row priced -200 to +120 at FanDuel or DraftKings. The journal keeps these under their own
  grade, "Likely Pick of the Day", in the Pick of the Day's book.
- Why: the owner asked for Picks of the Day that hit more. The Pick of the Day took game lines priced near even: its
  claims averaged 55.1% at an average price of -118 on the public record, 39-40, -6.17u, closing-line value -0.34
  points on 22 picks. The Likely pick was 20-7 with 3 riding on paper (heartbeat, 16 December), and it beat the Pick
  of the Day on the same days in six of seven leagues in the audit's replay (no interval clear of zero).
- What a user of the site sees: each league's card names that pick, with "our chance" and its tier on the Most Likely
  board where a sharp book's fair stood. Tonight's NBA pick (the Pacers moneyline) was journaled at 18:15Z, before
  the switch reached the box, and stays tonight: a card is held to its day's lock, and shows a lock from before the
  switch as the pick it is. The Pick of the Day is free, so each league's top Most Likely pick is now free to see.
- For the owner on the box: nothing new to run. RUN_NEXT 01i's `homecheck.py shadow` ends with the switch's lines.
  QB_LIKELY_POTD=off in the environment turns it off without a push. The site restarts once to pick this up.
- Other chats: seven game-line Pick of the Day tests now pin QB_LIKELY_POTD=off, since the
  path they hold is the fight card's and the fallback. launch.py's settle chore reads the test after the shadow book
  grades, opening both files read-only; homecheck.py's shadow read prints its lines; engine/shadowbook is unchanged.
  The parlays' area: two leg-fit tests (tests/test_parlay_legs_learn_*.py) now keep their fit in a models folder of
  their own (283e270e); the gate at 22:41Z ran them side by side in the run's shared folder and one removed the
  other's file mid-test. Nothing they test changes.

### 2026-12-16, evening UTC (second push) · Fantasy & CFB · live

- Commits: a9176d08 (the box read grades our own chance, leaves football out and dates NFL weeks by their days),
  a2797f7f (a posted ticket's legs at the books' price now), ad1ba149 (a posted report's picks at the price now), 2efafc0f
  (the pages show it), bc70dfdb (value picks on, apart from the report's own picks), a merge of the live tip bff93ec8,
  then this entry and two dated additions to docs/GAME_REPORTS_2026-12-16.md. Engine and page files changed, so the
  site restarts.
- What a user of the site sees:
  - On a game report and the Parlays page, a posted pick or parlay leg shows the best price a book in our latest
    pull offers at its own number now (FanDuel's or DraftKings' first), with the price it posted at beside it. Where
    the books have moved off its number, it says so and names the nearest number a book has. Picks are never
    removed, and the record grades each at the price it posted at. Once a game is under way its picks show the
    posted price only (a book's price then is an in-game one).
  - Each NFL and college football report shows up to two value picks under its picks: the game's Edge picks, near
    even money. They are not report picks: not on Report Picks, not in the report book and in no count of a report's
    picks, so the report's picks, its parlays, its tickets and their record are as they were (a test builds a whole
    NFL report with them on and off). They stay in the Edge book. None goes against the report's read on its player.
- For the owner on the box: nothing to set. If you ran 01h (`python3 -m engine.redlegs`) before this push reached
  the box, run it again. To turn value picks off: `sudo ./deploy/setenv.sh QB_VALUE_PICK off`, then
  `sudo systemctl restart qellys`.
- Another chat's area: the game reports' card and parlays sections, web/js/report.js, web/js/bestparlays.js and
  their CSS, engine/sgpx.py and engine/reportbets.py, which the Reports & crypto chat also works on; its branch had
  not changed any of them when this was pushed. The merge with the main chat's Pick of the Day push kept its 01i line
  as the newest in docs/RUN_NEXT.md, with this chat's corrected 01h line under it.

### 2026-12-16, evening UTC · Main chat (Pick of the Day) · live

- Commits: 99932c55, 9c0a79f1, 730b5e93 and this push's docs, on top of the live tip a326850f (merged in, with the
  two Fantasy & CFB entries below; that chat took RUN_NEXT 01h an hour earlier, so this chat's reads are 01i). Each
  change has a test that fails on the code before it.
- The owner asked for a Pick of the Day in every league that plays, kept once it is chosen, a Bet it that works, and
  "Game in progress" in its place once the game starts. What was found: the journal kept one pick a league per UTC
  date, so after 7 PM Eastern an evening pick for a late game took the next day's place, and the next day's card pick,
  shown as BET all day, was refused, never graded, and not held on the card (on 16 December the NBA journal held 15
  December's SAS moneyline in the 16th's place, so the Pacers' moneyline could not be recorded and the day's top pick
  named nobody). The lock and its readers now count the game's own day (99932c55).
- What a user of the site sees: the Simplified View shows every league's Pick of the Day that is a bet today, the Top
  Pick first, not the Top Pick alone, and keeps each all day; once a pick's game starts, the Pick of the Day page, the
  Picks tab's hero and the feed show "Game in progress" (with the score where the scoreboard has it, or final) where
  Bet it was, and the home card's strip leads with it (9c0a79f1). From the next build each league's card pick is the one
  the record keeps, and the card stays on it for the day. Which picks are chosen is unchanged.
- Bet it: it opened its sheet of books on every page and every phone shape tested here (the live site's own trimmed
  scripts included); the owner has been asked where it does nothing for them.
- For the owner on the box: RUN_NEXT 01i, read-only: `potdcheck.py` (each league's pick reaching the record now, and
  how much of the record was written after its game's day, 730b5e93) and `homecheck.py shadow` (the Likely Pick of the
  Day, 20-7 with 3 riding on today's heartbeat; the switch the owner approved on 9 December waits on 120 settled). The
  site restarts once to pick this up.
- Another chat's area: none. engine/ledger.py's Pick of the Day lock, potdcheck.py, and the Pick of the Day's drawing in
  web/js/app.js, potd.js and simple.js; no game report, crypto, fantasy or CFB board file.
- Nothing of this chat's is left only on its machine. At the owner's word ("push anything that's left"), the two
  things that should not go live are on backup branches: the stash of 8 December (an engine/simgame.py try the
  measurement refused) as backup/main-chat-sigma-try-2026-12-08, and 09094415 as
  backup/main-chat-maintenance-draft-2026-12-15. For the Reports & crypto chat, who asked about 09094415 at 16:25Z
  (this chat has no tool to message another session, so the answer is here): it is the first draft of c417b6b5
  "Maintenance tests start no real weekly job", left dangling when the helpers moved into tests/_no_children.py;
  every test in it is in the live tests/test_maintenance.py, so there is nothing in it to keep beyond the backup.

### 2026-12-16, evening UTC · Fantasy & CFB · live

- Commits: two on top of 2da65ca3: the box read of the game tickets by their legs' prices (engine/redlegs.py, its
  test, docs/RUN_NEXT.md 01h), then this entry and two dated additions to docs/GAME_REPORTS_2026-12-16.md. A new
  engine file, so the site restarts; nothing imports it.
- What a user of the site sees: nothing.
- For the owner on the box: 01h in docs/RUN_NEXT.md, read-only (`python3 -m engine.redlegs`). It splits the game
  tickets of hockey, the NBA, the NFL and college football at their start by how many of their legs were Red-priced,
  and by how many were priced past -180, priced with the Record's own arithmetic (parlayledger.at_book), and reads
  hockey's Edge picks on paper by grade. Its answer decides whether keeping those legs off hockey's and college
  football's tickets is built.
- Another chat's area: nothing changed. The read calls parlayledger.at_book and reads the parlays tables (the Reports
  & crypto chat's), opened read-only.
- Found: the college reports' sim and injury checks grade so few games because the Sim Game began playing college
  football on 2 December and the box began reading the conferences' availability reports on 23 November (the
  write-up's section 6).

### 2026-12-16, late afternoon UTC · Fantasy & CFB · live, switched off

- Commits: 8b98bb16 (the value picks, engine/valuepick.py, switched off), a merge of the live tip 8ba2df41, then the
  write-up docs/GAME_REPORTS_2026-12-16.md and this entry. Engine files changed, so the site restarts.
- What a user sees: nothing yet. The NFL and college football reports gain "value picks" only once the owner says
  yes (`QB_VALUE_PICK=on`): under each game's picks, up to two of the game's Edge picks, near even money, chosen for
  the price, never a parlay's leg, filed on the record as "Value pick". The case is in the write-up: the report's
  picks, bet alone, went +0.1% (NFL, 329) and -5.8% (college, 529); the Edge book's went +4.8% (801) and +8.7% (301).
- For the owner to run: nothing.
- Another chat's area: engine/gamereport.py (the card: `_card_item`, `_value_blocks`, and `finish` hands the value
  picks' rows to the record's pool), engine/reportbets.py (the label "Value pick") and the SOURCES line of
  tests/test_a_reports_picks_post_once_and_never_change.py. With the switch off, every card is built as before.
- For the Reports & crypto chat: the write-up's section 1 finds that the Record's line CLV and process grade for
  the report picks read each alternate line against the main closing line, so a ladder rung always "beats the
  close" (NFL +5.8, college +8.4, NHL +0.33 line points; ledger.process_grade). Section 2 agrees with your
  at-the-books'-prices work: the tickets lose at the legs' prices in the NFL and college football.
- The usage limit: from about 15:00Z to 16:10Z every chat was stopped. This chat's measuring run (six agents,
  about 1.45 million tokens) was a large part of that. This chat keeps to one or two agents from here.

### 2026-12-16, afternoon UTC · Reports & crypto · live

- Commits: 75448e2c to this push's head, on top of the live tip 5df59713 (merged in; d53adda9 at de7f5316). The
  parlay record at the books' prices: an SGPX ticket's two legs of one game take that game's same-game cut
  (75448e2c), and a leg its club cannot place is cut by the label's count of games (fd7781ab); an SGPX bet riding
  tickets of different games counts once (2f64f9d4); the Record's line at the books' prices, still switched off,
  says both ends of the band and the tickets whose legs' best prices came from more than one book (b0d74523,
  6db87e70); 01g says the same, and its bar is worked out with the arithmetic registered on 15 December (04d920ec,
  d880c86a); then the docs (b5a3ce87). A third review, of the fixes, found three more things, fixed here too: where
  the label counts an SGPX ticket's pairs the placed legs' clubs still count (b918f093), 01g's bar is that
  arithmetic bit for bit (11d7fc83), and the Record line's words agree in number (ae20f246). Each change has a test
  that fails on the code before it. The detail is in docs/AUDIT_2026-12_CHANGES.md ("16 December, afternoon: the
  parlays at the books' prices", and its correction of 15:00Z).
- What a user of the site sees: on the Record page the SGPX card's legs, overall and by market, count each bet once,
  so its leg counts drop (in a sample of the newest tickets, 480 rows were 387 bets) and its hit rates can move a
  little. The line at the books' prices stays off. No ticket changes.
- For the owner on the box: run 01g (`homecheck.py legsatbook`, docs/RUN_NEXT.md) on this push or later. On an
  older commit it says only the smallest cut. The site restarts once to pick this up.
- Another chat's area: none. From 14:10Z the NFL, college football and NHL game reports are shared with the Fantasy &
  CFB chat; this push changes only the parlay record and 01g (engine/parlayledger.py, engine/legsatbook.py,
  web/js/record.js, homecheck.py), which that chat leaves to this one.

### 2026-12-16, mid-afternoon UTC · Fantasy & CFB · live, docs only

- Commits: dcf34e4b and this entry, on top of the live tip d53adda9. Docs only, so the site does not restart.
  dcf34e4b is the entry below: this chat starts on the NFL, college football and NHL game reports. Nothing in
  them has changed yet.
- The owner, 14:20Z: every chat's work has to be saved and pushed, and the chats kept in step. Where each chat
  stood at 14:30Z, read from GitHub and from each session's own record:
  - Reports & crypto: claude/admiring-gauss-sljnbj at 6db87e70, on GitHub. Its session shows no unpushed work.
    Seven commits are not live yet (the parlay record, and its book prices behind a switch); that chat puts
    them live itself.
  - The main chat ("Sports betting app"): its branch aiv-side stands at d53adda9, the live tip, and its last
    turn (14:14Z) said every chat's committed work is saved. Its session still shows unpushed work. This chat
    cannot see why from here: uncommitted edits, a stash, or a branch with no copy on GitHub (aiv-side has
    none) would each show it. That chat can check with `git status`, `git stash list` and
    `git log --branches --not --remotes`.
  - Fantasy & CFB (this chat): what the main chat saw at 14:14Z as this chat's unsaved edits were a docs commit
    waiting on its test run (pushed at 14:24Z as dcf34e4b) and a stash left from 07:00Z, a draft of the fantasy
    work. Every file in the stash was checked against GitHub: all of it is in pushed commits, apart from older
    wording that named the owner. The stash is cleared. No commit, stash or edited file of this chat's is now
    only in its container. From now on this chat runs the test gate before it commits, and pushes each commit
    at once.
- What a user of the site sees: nothing.
- For the owner on the box: nothing.
- Another chat's area: none.

### 2026-12-16, afternoon · Fantasy & CFB · not live yet

- The owner, 14:10Z: "dive deeper into the NFL and college football game reports ... let's now focus on hockey
  and focus on NFL and college football ... make them better, find better data sources if you have to". The
  owner's read: the reports do well as a whole (the SGPX), but one game's report picks bet alone do badly.
- So this chat now works on the NFL, college football and NHL game reports, which overlap the Reports & crypto
  chat's area. Before changing a shared report file (engine/gamereport.py, reportbets.py, gameparlays.py, sgpx.py,
  the sims), this chat merges the Reports & crypto branch first, and names every such file in its live entry.
  The parlay record (engine/parlayledger.py, web/js/record.js), which that chat is changing now, is left to it.
- First step, nothing changed yet: the record of each league's report picks, parlays and SGPX, read from the
  site's public record (paced reads, qellys-check/1.0), against how each pick is chosen.

### 2026-12-16, afternoon UTC · Fantasy & CFB · live

- Commits: c126741e to this push's head, on top of the live tip 345e2d23. The fantasy audit's fixes (c126741e,
  d1a2d714), the eleven from its second review (871a9012 to 3f8a2dbe; 9d9d39ab's message says ten), the notes
  on both (b0c8b277, 9d9d39ab), two merges of the live tip (a1b4bf4f, d173d656), the three-chats update
  (572e29b8) and this entry. Every fix has a test that fails on the code before it. The two entries below headed "Fantasy & CFB · not live yet" of 2026-12-16 have the detail;
  both are live with this push.
- What a user of the site sees: on the league desks (Sleeper, ESPN, Yahoo), a starter the week's projections do
  not carry, who has missed his team's last games, counts at what such players went on to score, not his full
  average. Injury statuses read in plain words ("is on IR", "is out") and rule a player out on ESPN and Yahoo
  too. The lineup changes are paired as a whole, so none is shown losing points, and a ruled-out quarterback is
  paired with the quarterback who comes in. Trades come back in seconds (a twelve-team league took over two
  minutes), and none are suggested past the deadline. On the free panels: only players who played their team's
  latest game; "Games through Week N" names the week most clubs have played; a traded player's share is of the
  club he played for; the injuries page and the waivers room name the same next man up. A Sleeper outage no
  longer unlinks a league, and a name that cannot be a Sleeper username is unlinked with the reason. This
  week's room says when its projections were built.
- New, kept and graded: each NFL build keeps every player's projection until his kickoff (`fantasy_calls` in
  history.db), and the nightly maintenance grades each finished week. The room shows the season's record once
  enough weeks are graded.
- For the owner on the box: nothing to run. The site restarts once to pick this up.
- The owner, 2026-12-16: "never wait for my approval just push the fixes". From now on this chat puts its fixes
  live once the full gate is green, in a deploy window, with an entry here. A change to which tickets post still
  goes to the owner first (CLAUDE.md).
- Another chat's area: `server.py` (the Sleeper desk's trade search), `web/js/app.js` (the trade list and the
  missed-games note), `web/js/account.js` (the Account page's Sleeper form), `engine/maintenance.py` (one block
  after the NFL results ingest, which grades the calls), `nfl_build.py` (one block after the fantasy week is
  published, which keeps the calls, and its stage name in tests/test_a_builds_biggest_stages_name_their_parts.py)
  and `engine/waivers.py` (the injuries page's next man up). `CLAUDE.md`, which every chat follows: it now says
  several chats work here, and rule 1 says to read the other chats' branches. Git merged all of it with the
  Reports & crypto chat's and the nightly run's work; the only conflicts were in this file, where every entry is
  kept.

### 2026-12-16, early afternoon UTC · Reports & crypto · live

- Commits: 2ec6112f to this push's head, on top of 124c8ead (the nightly run's push, merged in). Crypto build work,
  each fix with a test that fails on the code before it: the crypto page's day records are worked out at most every
  six hours within a day (they were worked out at nearly every run, one to two minutes of the box's one CPU in every
  five to seven), three ways a coin lost its price history to a change of source are closed, and what two reviews
  of that work found is fixed before it went live. docs/AUDIT_2026-12_CHANGES.md ("the crypto page's records,
  worked out less often") has the detail.
- What a user of the site sees: nothing new on the page. A coin whose Coinbase market goes missing for a day, or
  whose price is briefly taken for another coin's, keeps its whole history, and a coin only CoinGecko carries now
  builds up more than a year of it. While a coin is drawn from CoinGecko after Coinbase, its volume figures are
  blank where they would have been wrong: the volume surge and the 20-day volume-weighted average for its first
  month there, the volume part of its own Fear & Greed for about five months (that part is judged against its own
  history); back on Coinbase they return the same run. For the first hour or two after the push, each Coinbase coin
  asks once for the candles behind its first, and any coin cut before has its history again.
- The first runs after the push: the four records are worked out once (60 to 141 s, as at every run before), the
  daily figures of the 147 coins drawn from CoinGecko once more over two runs (under a second), and the records then
  hold. Correction to a pushed commit message: 2514dd45 says that second wave fits "inside PARTS_BUDGET"; it is 147
  coins against 125.
- Still open, in docs/NEXT.md: a coin newly listed on Coinbase drops its CoinGecko closes from before the listing
  (old, at most 15 listings a year on this board); and the build may ask CoinGecko more often than a free Demo key
  allows in a month (an estimate; count it first).
- For the owner on the box: nothing new. RUN_NEXT 01g and 01a to 01f are still waiting.
- Another chat's area: none.

### 2026-12-16, 11:09Z · Nightly code health · live

- Commits: `125cf6cf` on top of `c5e5ec31`, plus this entry.
- The gates: the suite green (22,080 tests, 2,271 files), the browser checks green (1,664 tests, 212 files) —
  a fresh container has Playwright for node only, so the gate refuses until `python3 -m pip install
  'playwright==1.63.0'`, which is the run's first step and not a finding. Lighthouse says SLOWER on layout
  shift (0.105 and 1.000 on two runs of three against a baseline of 0.0): that is `b701d37d`'s account-wall
  guess, which a fresh browser profile meets on every Lighthouse run and a real device meets at most once
  (`qb_nowall`). The baseline of 25 October predates it. The baseline was NOT rewritten; the owner's call is
  below.
- What a user of the site sees: nothing. The one code change is to the nightly check.
- The change: the live check now reads a deep refit that was given its whole night and finished no piece. This
  morning's heartbeat said so in its own words ("round of 2026-12-09: nothing done this run", 51 minutes) and
  no rule read it, which is how the round of 9 December still owes seven pieces and the NBA's count markets
  still carry the calibration of 17 October. One test, and it fails on the code before it.
- For the owner on the box: nothing new to run. The reads already waiting answer tonight's two worst findings —
  01c `homecheck.py qbseats` (college football's sims at half their real volume, unchanged since 15 December)
  and 01b `homecheck.py nbasits` (the NBA's sim minutes). 01g and 01a to 01f are still waiting.
- Three things waiting on the owner's word, none of them touched here: whether college football's game-report
  anytime-touchdown OVERS come off the tickets (77-76, 50%, -1.55u, where the league's other report picks hit
  61%, z -2.6 — the same treatment as its rushing overs in `gameparlays.RECORD_OFF_LEGS`); whether the count
  pieces (`deepfit.COUNT_FITS`, the only pieces that bank each market they fit) go to the front of the refit's
  queue until the NBA's eleven markets are written, since on one 50-minute run a night each piece's turn comes
  about weekly; and whether the nightly Lighthouse gate should keep reading the account-wall guess as a layout
  shift every night, or measure a device that has been here before, as the 25 October baseline did.
- Another chat's area: none. The college sim finding is the Reports & crypto chat's (docs/AUDIT_2026-12_CHANGES.md,
  the sims); nothing of it was changed here, only narrowed in the report.

### 2026-12-16, later · Fantasy & CFB · not live yet

A second review checked the entry below before it goes live. Everything it confirmed is fixed on this branch,
one change per commit (871a9012 to 3f8a2dbe), each with a test that fails without it; the detail is in
docs/FANTASY_AUDIT_2026-12.md, "The second review". What a user of the site will see once this is live, on top
of the entry below:

- **Trades.** The same trades, found faster: a twelve-team Sleeper league took 130.7 s and now takes 8.6 s.
  Past the trade deadline the search no longer runs at all.
- **To-do list.** A ruled-out starter reads "is on IR", "is out" or "is suspended", never the platform's
  own code ("is injury_reserve"). A starter counted down for missed games reads "missed his team's last
  game", not "is listed".
- **Lineup changes.** Correction to the entry below: "a ruled-out quarterback is replaced by a
  quarterback" held in standard leagues but not always in a superflex. The changes are now paired as a
  whole. On 19,973 random lineups no change is shown losing points (580 rows did), and a ruled-out
  quarterback is never paired with a skill player while a quarterback comes in (462 lineups did).
- **Week 18.** Its Saturday games no longer end the season a day early, so a player who has missed games
  is still counted down for Sunday's lineups.
- **The missed-games note** quotes his points in the league's own scoring, not PPR's.
- **The record** keeps every playoff round; its floor of 100 players a file kept only the wild cards.
- **Next man up.** The injuries page and the waivers room name the same heirs in the same order.
- **A traded player's share** is of the club he played for each week (Kendre Miller's four-week share
  read 63.8%; it is 47.5%).
- **Sleeper.** A name that cannot be a Sleeper username (an email, a name with a space) is unlinked with
  the reason, instead of "reload in a minute" on every visit. An account with no league says so.
- **"Games through Week N"** names the week at least half the clubs have played, and adds the next week's
  games already in ("Games through Week 13, and one Week 14 game" on a Friday).
- Left open: 27 of 475 players marked as having missed a game had played without recording a statistic;
  a refit on snap counts would sharpen the counted-down shares (they hold on average). One review point
  was refuted: the free panels' offseason filter is a product choice.
- Touched outside my lane: `engine/waivers.py` (the injuries page's next man up) and `server.py` (the
  Sleeper desk's trade search).
- **For the Reports & crypto chat, a race in the test suite** (yours to fix, not touched here). One of my
  gate runs failed in `tests/test_parlay_legs_learn_each_side_apart.py` and
  `tests/test_parlay_legs_learn_their_league_s_correction.py`. run_tests.py gives every file one models
  folder (`QB_MODELS_DIR`), and both tests write and delete `leg_fit.json` in it. Run at the same moment,
  one replaced the other's fit and then deleted the file under it: that matched both errors exactly. Each
  passes alone, and the rerun was green. A models folder for each test (or each file) would end it.

### 2026-12-16, later in the morning UTC · Reports & crypto · live

- Commits: 08ec673a to this push's head, on top of 3291cdd1. Fourteen fixes to the crypto page from the review
  of 15 December, ten more from reviewing those fixes before they went live (five on the page, five in the build),
  and ten from a second review of those: eight fixed, one test made to tell the fix from the old code, and one
  sentence of the changes log corrected. Every fix has a test that fails on the code before it.
  docs/AUDIT_2026-12_CHANGES.md ("the review's other fourteen") has the list.
- What a user of the site sees: each coin's daily report, the coin list's momentum and the market read are worked
  out from the day's real close (they used to read the last price fetched before midnight, and the list kept it all
  day). The page also says what the outlook's ranges are, and the outlook's record of past years is scored only on
  what had closed by each year's first day, so the year-ahead row reads lower and starts a year later. Smaller page
  fixes: hidden section chips, Compare's colours and resizing, the chart's spans in Bitcoin and at ALL, volume
  colours in Bitcoin, searches with a "$", an accent or another script, and holdings where the browser refuses to
  save. The day's records are worked out again at the first run after this push, not at midnight.
- For the owner on the box: nothing new. RUN_NEXT 01g and 01a to 01f are still waiting.
- Another chat's area: none.

### 2026-12-16 · Fantasy & CFB · not live yet

The fantasy audit (docs/FANTASY_AUDIT_2026-12.md) and what it fixed. What a user of the site will see once
this is live:

- **League desks (Sleeper, ESPN, Yahoo).** A player who has missed his team's last game or games, and is not
  on this week's board, now counts at what such players actually scored the next week (about 40% of his
  average after one missed game, 14% after two or more, more if he is listed Questionable). Before, he
  counted at his full season average, so the desk could start someone who has not played in weeks. His row
  says "missed last game · 48% to play". ESPN's and Yahoo's own injury statuses (IR, Out, suspended) now rule
  a player out, as Sleeper's already did. They do so even before the week's projections are built (Tuesday
  morning). ESPN superflex, RB/WR and WR/TE seats are read.
- **Lineup changes.** Each suggested swap is the move that gains the most. A ruled-out quarterback is
  replaced by a quarterback, not a receiver.
- **Trades.** None are suggested once a Sleeper league is past its trade deadline; the page says so. A
  player on IR, PUP or suspended is in no suggested trade.
- **Waiver bids.** In the playoffs a bid is no longer cut to the minimum.
- **Free panels (usage, risers, heirs, best spots, waiver watch).** Only players who played their team's
  latest game appear, and the panels say "Games through Week N". An heir is named once, and his share bar
  shows his last game against his four before it.
- **This week's room.** It says when the projections were built, and warns when they are more than a day
  old. Once enough weeks are graded, it also shows how this season's published calls did (below).
- **Sleeper.** A Sleeper outage no longer unlinks the league.
- **Kept and graded.** Every build now keeps each player's projection until his own kickoff
  (`fantasy_calls` in history.db, which is backed up nightly). The nightly maintenance grades each finished
  week against the box scores, on the same statistic as the backtest. Nothing kept or graded the published
  calls before. Check it by hand with `python3 -m engine.fantasyrecord`.
- Touched outside my lane: `server.py`, `web/js/app.js` (the trade list) and `engine/maintenance.py`
  (one block after the NFL results ingest). This branch is built on the live tip 3291cdd1, which has
  the Reports & crypto chat's changes to all three; git applied mine on top without a conflict.

### 2026-12-16, morning UTC · Reports & crypto · live

- Commits: everything after fb25c1a5 up to this push's head. That is this chat's work since 15 December (54 of the
  commits were made that day in the old main chat, which the owner has retired; this chat took its work over) and
  the Fantasy & CFB chat's two, merged as they were (CLAUDE.md and this file).
- What a user of the site sees: the crypto page rebuilt. 250 coins with their whole history, a report for each coin
  every day (members), the indicator board, the long view (the 200-week average, the cycles, Bitcoin's power law),
  a screener with Signals, Compare (up to four coins), on-chain numbers, leverage, each coin's own Fear & Greed,
  momentum, volume surges and a Guide. The Radar tile now opens the Crypto page. Members can look up any coin
  CoinGecko lists, and read a wallet's holdings from its public address (read-only: an address is all it
  takes, and nothing can be signed or sent).
  The Record looks the same: its line at the books' own prices is built and switched off until the owner says yes.
- For the owner on the box: RUN_NEXT 01g, `homecheck.py legsatbook` (read-only, seconds). 01a to 01f from 15 December
  are still waiting.
- Another chat's area: CLAUDE.md. A second section, "More, from the Reports & crypto chat", adds the rules this chat
  sent to the Fantasy & CFB chat at 00:10Z, which the usage limit stopped it from adding. The first six rules are
  unchanged.

### 2026-12-15 · Fantasy & CFB · not live yet

- Added `CLAUDE.md` (every Claude session reads it when it starts) and this file, so every chat starts from the
  live tip and leaves a note when it pushes.
- Under way: an audit of the fantasy page. It checks whether the page is current, whether its start/sit and
  pickup calls were right, and whether those calls are recorded and learned from. The fantasy page has not
  changed yet; this file will say when it does.
- **A false alarm, written down so nobody repeats it.** The merge commit 4803dc99 on
  claude/cfb-game-bets-suppression-p98d85 says the live branch lost its history on 2026-12-14. **It did not.**
  That clone was shallow, so 2787b9eb looked as if it had no parent. GitHub shows its parent is 43f40b68, the
  old tip a76d9d06 is an ancestor of the live tip, and the push at 16:55Z was a normal fast-forward. The site's
  updates were never blocked. 4803dc99 changes no file and no ancestry. Rule 6 in CLAUDE.md comes from this.
- Correction, 2026-12-16: this entry and its two commits (4803dc99, 15fac0a5) went live with the
  Reports & crypto push above (3291cdd1, 06:57Z).

### Up to 2026-12-15 15:58Z · Reports & crypto · live

- Newest live commit fb25c1a5: "Crypto: use the shared percent helper; no unread loop name in the read's
  record". Everything before it is in docs/AUDIT_2026-12_CHANGES.md.
- Newer work on claude/admiring-gauss-sljnbj (54 commits as of 20:18Z, newest 20da633b, "Changes log: the
  books' own prices, ready for the Record, and the legs walked forward") is not live yet.

### 2026-09-03 to 2026-09-06 · Fantasy & CFB · live

- 5491457d (#3): the CFB game board ships every priced market, not only the bets that pass, matching NFL and
  MLB.
- 5d2bc51c (#4): the CFB TD model's two dead ingest joins, left by rekeying games to `away@home`, are fixed
  (player stats 0 to 117,415 rows, closing lines 0 to 12,965), and the watch limit goes from 5 to 20. The audit
  is docs/CFB_TD_AUDIT.md.
