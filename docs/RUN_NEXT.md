# Commands waiting for you

Every command waiting to be run on the box, in one place, so a day of
building doesn't leave them scattered. Each says when. `ssh` in first, run
them top to bottom, and paste back anything that prints an error or looks
off. When one is done it moves to docs/WHEN_YOU_ARE_HOME.md's history, where
every command already lives (the letters below are its steps).

The owner's desk shows this same list on your phone, under **Commands
waiting for you**: each step folded under its heading, each command with a
Copy button.

## 0. Everything that waits, in one command (1 January 2027)

This is the whole list: every read below that was never pasted back, the three settings, and the one look-up that spends odds
credits. It asks two questions (type `y` or `n`), then works by itself for two hours or more, one thing at a time behind the
site; you can close the window. Start it between 4 AM and 8 PM Eastern.

```bash
cd /srv/qellys && sudo bash tools/waiting.sh
```

Later, this prints what it found. Paste all of it into the chat once its last line says ALL DONE:

```bash
cd /srv/qellys && sudo bash tools/waiting.sh --show
```

It changes three things, only on your `y`: the web server's new settings (01k; checked first, the old ones kept beside them),
Stripe telling us about chargebacks (01f), and the NBA's starting fives looked up before the tip (01n). The site restarts once.
On your second `y` it spends about 1,750 of the month's 100,000 odds credits (01o). Everything else only reads: 01a to 01g,
01i to 01n, 00u to 00z. Not in it: 01h (done), and anything marked done or no longer needed.

## Pick up here (7 December 2026)

1 January (newest): EVERYTHING WAITING IS NOW ONE COMMAND, in the section above. What only you can do by hand is at the top of docs/WHEN_YOU_ARE_HOME.md.

30 December (09:30Z, newest): NOTHING NEW TO RUN. For whoever picks the work up: what is left (Ask's second half, the year card, two half-finished mends) is the last part of that day's 11:00 and 09:30 entries in docs/CHATS.md.

24 December: YOUR LIST IS AT THE TOP OF docs/WHEN_YOU_ARE_HOME.md, in order. New here: 01l, one read-only command for a few days from now (how the SGPX parlays built from later games are doing) and the switch that turns them off. Still waiting, and first: 01k, the web server's new settings (one write) and its two reads.

21 December (13:30Z, newest): TWO READ-ONLY COMMANDS, 01j, any time. The first prints why adding a wallet address fails for you: every wallet call's answer code from the web server's own log, and the security log's line for each one the explorers failed. The second times one crypto build on the box, which runs every five minutes on the one CPU while the sports builds are already short of it. Neither changes anything. No chat has a shell on the box; only you can run these.

16 December (18:30Z, newest): THE PICK OF THE DAY IS NOW THE LIKELY PICK in every league but the fight card, at your word ("Yeah switch too the likley picks"): each league's first pick on the Most Likely board priced -200 to +120 at FanDuel or DraftKings, its card saying our chance and its tier. Tonight's NBA pick, the Pacers moneyline, was recorded at 18:15Z before the switch reached the box, so it stays tonight (a pick stays once it is made); the NBA's is a Likely pick from tomorrow. The record keeps the new picks under their own grade, "Likely Pick of the Day". `homecheck.py shadow` in 01i ends with the switch's lines. To turn it off without waiting for a push: QB_LIKELY_POTD=off in the site's environment, then a restart (a one-time step that writes; tell the main chat first).

16 December (evening): TWO READ-ONLY COMMANDS, 01i, once the Pick of the Day push is on the box. The first, `potdcheck.py`, says whether each league's Pick of the Day reaches the record now that its lock counts the game's own day (until today it counted UTC dates, so an evening pick took the next day's place and the next day's card pick was never recorded), and ends with how much of the record was written after its game's day. The second, `homecheck.py shadow`, is where the Likely Pick of the Day stands: you approved switching to it on 9 December once 120 of its shadow picks are settled with a win rate above its prices and no fewer units than the Pick of the Day (20-7 with 3 riding on the heartbeat this afternoon). The 01i section below has the detail.

16 December (17:30Z): ONE MORE READ-ONLY COMMAND, 01h, once this chat's evening push is on the box: `python3 -m engine.redlegs`. Each league's game tickets split by the legs that lost as singles (hockey's Red-priced ones, college football's priced past -180), at our take price and at the legs' own prices, and hockey's Edge picks on paper by grade. It says whether keeping those legs off the tickets is worth building. It changes nothing. Corrected at 18:10Z before it ran (01h says how): if you ran it before that push was on the box, run it again.

16 December (afternoon): 01g WAITS FOR THE AFTERNOON'S PUSH (commit 6db87e70 or later). Run on an older commit it says only the smallest cut a book takes on legs of one game, and takes no cut on an SGPX ticket that holds two legs of one game. From this push it says both ends of the cut, and how many tickets took their legs' best prices from more than one book. The verdict is still the BAR line's, worked out exactly as registered on 15 December. The 01g section below has the detail.

15 December (20:30Z, newest): ONE MORE READ-ONLY COMMAND, 01g, once the 16 December push is on the box: `homecheck.py legsatbook`. Our game parlays and SGPX count their units at our take price, which sits above what a book pays for the same legs: on the record of 15 December the tickets came to +662 units at the take price and -122 at the legs' own book quotes multiplied. This read asks which legs earn their place at a book's price, and whether tickets made only of those would have paid, judged a day at a time on the days before. It changes no ticket; what it says goes to you before anything does.

15 December (15:10Z, newest): TWO MORE, 01f, once the billing push is on the box (commit a735daa7 or later). The first is read-only: `homecheck.py paidaccess` lists every account let into the paid side now and why, the ones the new billing rules drop to free (a paid row nothing from Stripe has confirmed in two days past its date, Stripe saying it has no such subscription, paid collection paused, a chargeback), and the free access you have given (codes, your grants, the comp list) apart. The second is a ONE-TIME SETUP STEP, not a read: `launch.py --stripe-webhook` tells Stripe to send the two chargeback events too. It changes only which events Stripe sends; the signing secret stays the same.

15 December (14:00Z): ONE MORE READ-ONLY COMMAND, 01e, with the others: `homecheck.py threes`. After this morning's refit the NBA board still keeps almost every threes prop off: our over sits about 40 points above the market's, so the board's 12-point check skips them. That gap is our number for how many threes a man makes, not the curve around it. This read puts our number beside what each man made on every settled threes pick, so we know how far off it runs and where. Read-only, seconds.

15 December (03:00Z, newest): ONE MORE READ-ONLY COMMAND, 01d, with the others: `homecheck.py wetpicks`. You said we kept recommending passing yards in games that were pouring. From the morning's push the game reports say how hard it will rain and gust, and in harsh weather (rain with wind or cold, or snow) passing and receiving overs ride none of the game's parlays or SGPX. This read looks back: every NFL report pick and parlay leg we graded, by the weather its game was actually played in, and what the tickets carrying a passing or receiving over through the rain did.

15 December (02:30Z, newest): ONE MORE READ-ONLY COMMAND, 01c, with 01a and 01b: `homecheck.py qbseats`. College football's sims gave its quarterbacks about half their real throws (12.4 attempts a game against 23.6, on the 23 graded lines so far). The engine itself plays a starter at his team's full volume, so the read says which it is: the sims seating the wrong man to start, or the volume handed in. Bowl games start this week; nothing in the college sims moves until it is read.

15 December (02:00Z): ONE MORE READ-ONLY COMMAND, 01b, with 01a once the morning's push is on the box: `homecheck.py nbasits`. The NBA's sims give about 13 minutes a side to men who then sit, and leave the bench men who play about 3 short. College's fix for the same leak (its sit draw) is replayed on the NBA's own graded games first, and the read says FOR or AGAINST by a bar written before it ran. Nothing changes in the NBA's sims until it says FOR.

15 December (01:00Z, newest): ONE READ-ONLY COMMAND, 01a, once the morning's push is on the box (commit a4e7b1c3 or later): `homecheck.py seats`. The NFL's parlays never carried a yards leg: a report card seats one pick a player, and a pass catcher's catches took his seat on our chance alone. From this push a player's seat goes to the pick our record backs. The read prints each NFL market's record and every seat it moves on the built board, so we see what it does before Thursday's game posts, and what it would do in every other league.

9 December (23:50Z, newest): YOUR 00v TO 00y PASTE, READ, AND ONE READ-ONLY RUN, 00z, once this push is on the box.
Every line was read against the bar written before it ran (docs/AUDIT_2026-12_REPORT.md, section 0). Four reads
were measuring the wrong thing and are fixed: the ratings and altitude reads compared our numbers with a 0.0 that
basketball's, hockey's and baseball's game rows keep where a spread would go (so "17 of 36 clear" is withdrawn), the
crews read found no basketball total on those rows, and the NFL's tickets, dated by week ("2026-W14"), sorted after
every December date, so H9 and H10 counted the whole NFL season as forward (H10's "fails: 187 of 868" was all of
them; every other league reads 0 of 2,111 since the lock). The bug scan's one crash (the Live tab on an iPhone) is
fixed, the .gitignore hole is closed, and an empty college injury board no longer reads as "unreadable". The 116 MLB
picks the grading check called "gradeable now" were not: their lines are on file and the settler grades every open
pick on every pass, so it is holding them, and the check never asked its hold (a game that day with no final score).
It asks now and names each game; the MLB void waits on that, since a pick whose line is on file should grade, not
void. The one college football pick from 6 November has its repair printed beside it in the check; that one is yours
whenever, and it touches only that day.

9 December (19:00Z): ONE MORE READ-ONLY COMMAND, in 00w: `homecheck.py talent` (step 1132), college
football's recruiting prior read held out on 2022 to 2025's first four weeks (section 10's candidate, your yes),
written now rather than next September. Reading the build for it turned up that the prior, as built, carries its 5%
floor from the first week, since a September rating is pooled with last season's games and the weight counts them;
the read measures that blend, the one talent.py specifies (a quarter at the start) and none, against the bar
registered before it runs (H25). Nothing changes on the site; any change waits for your word next September.
College basketball, read again at 1:25 PM ET: its board carried 12 Most Likely picks, 12 game parlays, 4 SGPX
and 54 game reports, and the record holds 148 graded college Most Likely picks (96-52) and 169 report picks
(107-62); 8 December alone posted 14 Most Likely, 21 report picks, 20 parlays and 17 SGPX. Only the 8 bought games
can carry prop picks, so most college game reports carry none; that count is the month's plan.

9 December (17:30Z): THREE MORE READ-ONLY COMMANDS, all in 00w: `homecheck.py livebar` (step 1129),
`homecheck.py sits` (step 1130) and `homecheck.py mlbrules` (step 1131: each MLB rule switched off alone on
2026's second half; every rule now has a switch, all on unless you name one in QB_MLB_RULES_OFF). College basketball, which you said gets no picks: nothing is broken, the supply is
thin. Every pick there comes from a player prop the books price both ways; the pull buys 8 games; at 7 AM the books
had 15 such props (3 Most Likely picks), at noon 55 (12 Most Likely, 5 Edge), and every college points prop is turned
down for its market's rank. H24 now puts college points on Most Likely by itself once their own record at the books'
prices beats break-even over 150 decided rows from 10 December (livebar shows where it stands). The board also counts
each bought game's props quoted on one side and on both, by book: Fliff quotes college props over only, FanDuel both
ways (7 to 12 a game), DraftKings had none at noon. Four schools the books spell otherwise (UMKC, Fort Wayne,
Tenn-Martin, Cal Baptist) now resolve, so their games keep their lines. `sits` is the What-if Sim's first number: what the
close does to a team the first night one of its top three sits; the games are built once it reads.

9 December (15:50Z): ONE MORE READ-ONLY COMMAND, 00y: why the season's ten open MLB picks are still open, before you void them. 00v, 00w and 00x stand as below. Your eleven yeses, as built:
H8 and H9 switch themselves on when their tests pass (`homecheck.py withinfirst` and `homecheck.py tickets` in 00w
now also say each switch's state, and the heartbeat's learn verdicts show "H8 tiers" and "H9 class"). S1 and S5
switch when theirs pass (S1 3 of 120 settled). The five taste items are on the site: section titles in one size, the
share button in one size, every control on a small phone's top bar a thumb wide (and no icon's reach clipped on the
bigger phones), a phone on its side opening on the picks, and a game page on a phone opening on its section row.
The signed-out jump and the sign-up wall at 200% went out earlier. The desktop top bar at 200% text waits on a
WebKit check. Nothing new to paste for any of them.

9 December (15:30Z): ONE MORE READ-ONLY COMMAND, 00x: FTN's charting tested again with this season held
out (you approved it this afternoon). 00v and 00w stand as below. New on the site, nothing to run: every pick and
parlay leg on every board wears its player's photo (the heartbeat counts the ones still without), a kept Over/Under
pick counts the reads it lists, the morning alert and the nightly email carry the night's game parlays and SGPX, the
Sim Games record counts our final and each sim game but never the six likeliest scores, and every prop card on the
boards draws the new chart with its line to move.

9 December (13:10Z, newest): NOTHING NEW TO RUN; 00v and 00w stand as below, and they are still the single next
item. New on the site, nothing to run: a league with no board (the NBA on its nights off) still grades last night's
Sim Games and keeps its record on the heartbeat. Read from the live site, nothing to run: of the picks settled on
8 December, the rule's first day, 64 of 93 NBA and 55 of 90 NHL were at FanDuel or DraftKings (35% and 46% the two
days before). The journal keeps a pick as first posted, so the morning's postings, made before the rule went live
at 15:54Z, kept their books. 9 December is the first day posted wholly under the rule, read on 10 December.

9 December (11:00Z): NOTHING NEW TO RUN; 00v and 00w stand as below. New on the site, nothing to run: the
settle pass waits when nothing it reads has moved (each pass says why in the heartbeat, chores.settle.phases.grade_why:
203 of 220 sampled passes had graded nothing, 26 to 75 s each); the football board a phone downloads leaves out every
priced player's logs, half its bytes, and his page asks for his own; the first visit's tour holds the keys like every
sheet. Hockey's ice time read on the games since its width was set: 77.5% of real lines inside the range (54% before).

9 December (05:25Z): THREE MORE READ-ONLY COMMANDS in 00w, the bug scan (`python3 -m engine.bugscan --hours
24`: every fit store not refitted in 35 days, and the sim build's warnings) and the boards against themselves
(`engine.contradictions` for college basketball, the NBA and the NFL: the picks the heartbeat counts as contradicting
the board's own numbers), and `crossed` (H23: whether the picks posted against their own projection win less above
their price). 00w is nineteen read-only commands (counted 9 December, 05:24Z: sixteen before tonight); run them with 00v and paste them back. New on the site, nothing to run: the UFC page leads with its record
line and says how far one standard error swings it on 46 fights, and every product line under 100 settled says the
same ("Not proven yet: ... one standard error is ±Xu"). The visual sweep now also reads emoji and markup leaks, faint
icons in the light theme, the keyboard's focus and traps, and drift between pages (docs/VISUAL_AUDIT_2026-12.md).
The night's report, leading with what went the wrong way: docs/AUDIT_2026-12_REPORT.md.

9 December (early morning, newest): THREE MORE READ-ONLY COMMANDS in 00w. Two are section 10's data candidates on
what we already keep: `altitude` (NBA visitors at Denver and Utah against the market's number, by the visitor's
rest) and `crews` (whether a basketball crew's past tells the market's total anything; refcheck.py found the NFL's
do not). The third is `longshots` (H19): the NBA's first-basket picks said 11.2% and landed 5.7% over 261, so it
reads whether a haircut fitted on the nights before each pick prices the Long Shots better. And `losepaths` (H20)
reads whether a pick whose game's likeliest script loses it is weak (weekly; not proven before 300 graded), and
`stories` (H21) reads the sims' one-story tickets against the posted ones (weekly), and `shapes` (H3) the NFL's
counts on a negative binomial (it held for tackles plus assists here). 00w is now eighteen read-only commands; run them with 00v and paste them back. Only a yes from `crews` would make
the morning referee assignments worth a fetch. New on the site, nothing to run: a followed ticket's leg slipping
away pushes once, saying why; the Bet it sheet says why FanDuel or DraftKings won't take a ticket; and the desk has
a Social kit: Instagram posts (a league's Pick of the Day, a win from the latest night, the week book by book) and
reel covers that never show a pick, branded Qellys Book and signed Zeno, drawn on your phone for its share sheet.
Every Sim Game also says, under each of our picks, the game scripts it loses in most ("Loses most when SEA lead
by 14 or more at the half ... about 1 in 6 games, and it loses 70% of those").

9 December (early morning): FIVE MORE READ-ONLY COMMANDS in 00w, the audit's methods: `scripts` (the sims' own
chance at each pick's line against ours, H13), `shrink` (each stat's stabilisation point, H11), `residual` (a small
learner on what our chance misses, H12), `closes` (which picks the price moves toward by the close, H15) and `ratings`
(team ratings against the market's spread and total, H18). Run them with the rest of 00w and paste them back; none
changes a pick. New on the site, nothing to run: a "Safer:" line under each Edge pick (the same player's easier number
off the Most Likely board), "This week in the models" atop What's new, and a member's edge map on "You vs the model".
And the FanDuel and DraftKings marks on every parlay now say what each book takes,
not only what it hangs at our exact number: a ticket of NBA overs is "✓ FanDuel · Your Way" (Your Way sets each
leg's number; it can't set an NBA under since the league's October memo), a leg at the book's own easier number is
taken and said under the legs, a ladder we don't buy is "?" instead of ✗, and no book takes two unders on one
player. The tickets that rise first are the ones FanDuel or DraftKings take by those marks; no NBA prop is dropped.
If a book refuses a ticket marked ✓, press "FanDuel refused" or "DraftKings refused" on it in the desk's
Ticket prices card: a two-leg ticket's pair is screened at that book from the next build (a longer ticket is kept, and
names its pair once pressed on a two-leg one). Nothing to run.

9 December (late night, latest): NOTHING NEW TO RUN. Every product page (Most Likely, Edge, Report Picks, Over/Under,
Pick of the Day, Long Shots, Best Parlays) now leads with its own line from the Record's numbers: hit, what we said,
what the price said, units, and "Losing over this sample." where it is. It fills in after the next export writes
`product_lines` (engine/ledger.product_lines). The one thing the audit waits on is still the paste of 00v and 00w
below: every measured claim in docs/AUDIT_2026-12_PLAN.md reads from it. 00w now has two more read-only commands,
`blend` (our chance against the market's, per market) and `newslag` (how fast teammates' lines move after news).
The shadow book also keeps a fourth log from this push, S4 (the alt rung where our curve stands furthest above
the rung's own price, H17); `homecheck.py shadow` in 00v prints it beside the others. Nothing new to run.

9 December (night): THREE MORE READ-ONLY COMMANDS, section 00w: every league's Most Likely picks priced
above our own chance, read a tier down (H8), the game reports' tickets by tier and by version (H9, H10), and the
Smith-Njigba signature and confluence (H5, H6). Paste them back with the 00v files; run them again weekly.

8 December (night, latest): THE AUDIT'S SCOREBOARD, SHADOW BOOK, GAP TEST AND RANKS, FOUR COMMANDS
(docs/QELLYS_FULL_AUDIT_PROMPT.md sections 1, 4.6 and 4.7; the plan is docs/AUDIT_2026-12_PLAN.md). Once this push is
on the box, run section 00v below and paste the four files back; nothing in the audit is tuned before they are read. From this push on every board also writes the audit's
shadow book (data/shadow.db, engine/shadowbook): the gap log and a Likely Pick of the Day, on paper in their own file,
graded every three hours by the same settle pass. Nothing a reader sees changes; QB_SHADOW_BOOK=off stops it.
The desk has a new card, Ticket prices (under Today's picks): the newest open tickets with no book's price, each
with its legs. Price one at FanDuel or DraftKings and type the number with its sign (+450); the scoreboard then reads
that ticket at the book's price instead of ours. Nothing to run.

8 December (evening, latest): HOCKEY'S LINE MATCHUPS ARE MEASURED (engine/nhlmatchups, every Wednesday off
the shift charts the box keeps thirty days). Read weekly.nhlmatchups.last after Wednesday's run: a line
meeting the other side's same line well past chance (2 or more) is the case for the sims pairing units
(docs/SIM_DATA_AUDIT.md 2). Nothing to run.

8 December (evening, latest): HOCKEY'S SHOTS ON GOAL READ OFF EVERY ATTEMPT (engine/nhlattempts). Every
Wednesday the box fits it on its own nhl_shots (the newest two seasons; the blend of the shots read and the
attempts read chosen on the older half of the games and judged on the newer, ADOPT_Z 2.0); the board reads
attempts only once data/cache/nhl_attempts_fit.json says adopted, and only for shots on goal. Read the
heartbeat's weekly.nhlattempts.last after Wednesday's run ('adopted, w .. z ..' or 'held (..)'). Nothing to run.

8 December (evening, latest): COLLEGE BASKETBALL'S NEXT VERSION, after version 8's read at 40 games: the free
throws' level (league-rate drawers get 15.9 a side, the league's 19.4) and the night's whistle (WHISTLE['cbb']
near 0.16) together, one replay for both (docs/SIM_DATA_AUDIT.md 2g).

8 December (evening, latest): NFL SIMS GO FOR TWO AS THE LEAGUE HAS SINCE 2024 (VERSION 30, engine/simgame
TWO_CHART). Each kept NFL game plays again at VERSION 30 on the next sim pass; college's stay at 22. Read the
Sim Games record's finals by three and six on games graded from it (the suite's match: 14.0% and 6.65%, the
league's 14.4% and 6.7%). Nothing to run on the box.

8 December (evening, later): THE SIMPLE PAGE OPENS FASTER (Ethan: "the simple page takes a while to load").
It waited in a row: js/simple.js, then simple_feed.json, then day_top_pick.json, while app.js loaded and
drew a league board the view never shows. boot.js now asks for the feed (QB_EARLY_BOARD, name simple_feed.json)
and preloads js/simple.js and css/simple.css when the reader's view is Simple (?mode= or qb_mode);
switchView starts the Top Pick as the view opens; renderSimple asks for both at once; and the board's load()
waits for the feed's first draw (qb:simple-drawn) or 4 s (app.js boardAfterFeed). Nothing to run on the box.

8 December (evening): THE REPORT PICKS CALENDAR COUNTS ITS PARLAYS (Ethan, with a screenshot of it: "make sure
the units from the sgp and sgpx are being put on the calander too, not just the specific picks").
ledger.report_calendar adds parlayledger.ticket_calendar to each day: each game's parlays and the SGPX
tickets, counted as their cards count them, a unit a ticket, on the day of the ticket's last game (its legs'
paper rows' game day, else the day it was journaled). Each day says what the picks, the game parlays and the
SGPX added (``parts``), and a tapped day lists the tickets beside the picks (server._record_day,
parlayledger.tickets_on; record.js recCalDayBodyHTML, gpSettledTicketHTML). The main record's parts
(everything_parts) put each ticket on the same day.

8 December (late afternoon, later): SGPX REACHES BASKETBALL, HOCKEY AND BASEBALL. 41db32ba opened engine/sgpx
to every league, but only football's report step (gamereport.attach) called it; the NBA's, college
basketball's, the WNBA's, hockey's and baseball's reports are built by leaguereport.attach, so the NBA and NHL
boards rebuilt at 16:06Z and 16:08Z carried no "sgpx" at all. leaguereport.attach now calls gamereport._sgpx
after its games' parlays settle, and the Live tab names a hockey ticket in hockey's words. Read tonight's NHL
board after the deploy: a 7 PM window of two games or more should post its tickets once those games post.

8 December (late afternoon): THE MAIN RECORD HOLDS THE GAME REPORTS AND SGPX (Ethan: "make sure all the game
reports records and roi and all that shit is wrapped into the main record and also all the sgpx records is wrapped
into the main record too"). The Record page's lead tile, Home's and the masthead's running ROI are the record the
page led with (the picks we stake; a league staking nothing, its Most Likely) plus three parts the export ships
overall and per league (ledger.everything_parts): the report picks no headline book holds at a stake
(ledger.REPORT_OWN, a virtual book in books_sql: a card pick is a Most Likely pick too and counts once, there),
every game's parlays and the SGPX tickets (parlayledger.ticket_totals: the cards' own count, at_start, won or
lost, one unit a ticket). The page sums them (app.js everythingTotals) and names each part's units on the tile;
the picks we stake follow on their own tile; a window cuts each part from its days (record.js
recEverythingCut). On the live file at 15:41Z the parts read: game parlays 2,862 tickets +357.4u, SGPX 281
+138.5u, the report book 2,634 picks -3.5u before the each-pick-once cut. Read the tile after the next export.

8 December (evening): FANDUEL AND DRAFTKINGS ON EVERY BOARD (Ethan: "the main books everyone uses is FanDuel and draft
kings and a lot of the bets u recommend were not on there"; 974 of the last 2,000 graded bets, 49%, were priced at
either). Every shop takes their quote wherever either has the bet (odds.main_first; main_number for the boards that
price "the most-quoted number", basketball's and hockey's, whose Unders now name their own book), and no board
recommends a price neither posts (odds.NOT_MAIN): Most Likely, football's and baseball's rules (the "book" check),
basketball's gate, hockey's Edge props and game lines, the game lines' cards, the long shots, the NBA doubles, the one
board's pooled picks, the Over/Under page and the Pick of the Day (1be0950c, 15db25c4, bf97d256, ec86dcb6). Parlays
only another book has whole still post, ranked last: Ethan may want them gone. Steals and blocks unders never share a
ticket (parlays.NO_UNDER_PAIR), live with 1231 (3c7f3482, 14:13Z); the live check from here read 0 bad and 4 to
watch (load 3.2 on one processor, 6.7 GB free, ESPN's api host 403 with the web host answering, the restart warming).
College basketball's record read finals [160, 1, 2, 69] after the every-score count; the other leagues' fill on their
next record pass.

8 December (afternoon, later): the scheduled checks read the live site (engine/livecheck, every heartbeat part has a
rule in RULES and tests/test_the_live_check_reads_every_part.py fails on a part with none); the box writes the same
list into its heartbeat (`problems`) beside each feed's age (`feeds`), and the Status page leads with both. The
nightly and weekly triggers' prompts were rewritten to match docs/ROUTINES.md (the nightly: whole suite, every browser
file, Lighthouse, the live check, fix in code). Left for the box, said to Ethan: the data disk had 6.7 GB free at
12:55Z with history.db at 10.7 GB (6.5 GB on 1 November) and deploy/backup.sh keeping three compressed history copies
(QB_BACKUP_KEEP_HISTORY=2 in /etc/qellys/env, or a larger disk); the one-processor box runs at load 3, so the deep
refit's round of 2 December still owed nfl, cfb, nba, cbb and nfl_props on the 8th (fifty minutes a night, college
basketball's fitters longer than that); a round four days behind now gets a second niced run between 10:00 and 16:00
(maintenance.maybe_deep_catchup, 37384e8f): read the heartbeat's weekly.deepfit round the next days. GitHub's `tests`
workflow had been red on Python 3.9 since 3 December (statistics.correlation, a timing read): fixed in 76c56ca3. Gate
1226 and 1228 failed on the timing test only (test_every_answer_says_where_its_time_went): it spins by its own
processor time now (2334a42a).

8 December (afternoon): ESPN's JSON readers ask site.web.api when site.api refuses (engine/sources/fetch.py
fetch_json; the Injuries & News boards had been six days old), the NHL's starting goalies send no agent of ours (never
read before), live with 1227 (87f44f46). The final score tracker now checks every score a game showed, not only our
final (Ethan, on COL at NYI: our final 4-2 missed, the defensive battle's 2-1 was the final): engine/simrecord `every`
(game_scores, called_by, _every_score), public rows' `called`/`near`, the heartbeat's simgame_* `score.finals` [games,
our final exact, any score exact, any close]; the Sim Games record, the Final scores tab (the index now carries each
game's `shown` and `likely`) and the Record page lead with it (tests/test_every_final_score_we_showed_counts.py).

8 December (morning), after the heartbeat's sim record was read: hockey's ice time landed outside its 10-90 range 54%
of the time on 1,332 real lines (26% under, 28% over) with its learned width stuck at the 1.25 cap, so a stat no
price reads may now go to 2.5 (engine/simfit SHOWN_ONLY, SHOWN_BOUNDS; tests/test_sim_fit.py): read simgame_nhl's
`learned.widths.toi` and `tails.toi` after the next record pass (the NHL games replay once on the new key). Goalies'
saves (55 lines, 20% under and 24% over) move by themselves at 150 lines, inside the old bounds. College
basketball's graded lines run LOW, not narrow (minutes 1.6% under the range and 15.8% over on 246 lines, points 3.3%
and 11.8%, rebounds 0.8% and 12.2%, 12 games): read it again at 40 games before building anything; if it holds,
split the box's simrecord rows by role (starter, rotation) to see whether the board's minutes or the engine's
rotation is low. Hockey reports now say each club's rest and trip as basketball's do (nhl_build's schedule_spots off
the players' logs, engine/nba/schedspots ARENAS["nhl"]; tests/test_hockey_reports_say_rest_and_travel.py), and both
leagues' facts say a club's days off as they were (the "1day" bucket read "on one day off" three nights after a game).
Later on 8 December: the NFL's VERSION 27 (fourth and long in its own half: GO_LONG, GO_SCORE refitted; live with
1220) and VERSION 28 (both goal lines: GO_GOAL and OWN_END; the plain catch's body, PLAIN_FROM; each offence's day,
DAY_SD 0.04): docs/SIM_DATA_AUDIT.md 2b. Measure a finals change on twelve seed blocks (72,000 games; scratch
go2/big.sh and bigsum.py), each price's own spread, and with the route charts on (ROUTES=1) as a real game plays: three
blocks move 0.1 either way, and the suite without charts ran 0.13 wider than a real game. The sim record now also
counts the minutes the sims gave basketball men who sat (simfit `unplayed`, beside `roles`): read both on
simgame_cbb's `learned` at 40 games to place college basketball's low lean.
Then VERSION 29 (fourth down from 30 to 40 out, GO_MID) and SCRIPT's first-half far-behind cell recentred (gate 1223);
the shared tempo (PACE_SD 0.05) measured and held (2b). The Sim Games' maps (basketball's defence by zone, hockey's
defence map) had never been measured: their daily start was asked only at the morning's chores, which a waiting
updater skipped; engine/maintenance.maybe_sim_maps now asks every cycle (gate 1223). Check the heartbeat's
`zones` on simgame_nba and simgame_cbb leave "unmeasured" the day after it is live. Hockey's ice-time width read
2.15 at 11:33Z (the cap was 1.25): its tails should come in near 10% each way on games graded from now.


Ethan's standing ask: keep making every sport's sims more accurate, driven by real player stats and the books' lines
(not video-game ratings), and never play a man who is out.

THE MAIN BOOKS ARE FANDUEL AND DRAFTKINGS (Ethan, 8 December 2026: "make sure too remember that the main books
everyone uses is FanDuel and draft kings and a lot of the bets u recommend were not on there"). Every price to take is
theirs wherever either quotes the bet (engine/odds.MAIN_BOOKS, main_first in every shop and the game lines' parsers;
main_number where a board prices "the most-quoted number"); every board refuses to recommend a price neither posts
(odds.NOT_MAIN: Most Likely, each sport's Edge gate or rules, the long shots, the NBA doubles, the one board's pooled
picks); a parlay names a main book first and a ticket only another book has whole ranks last. Anything new that names
a book or a price follows it (tests/test_fanduel_and_draftkings_first.py).
And a steals under never shares a ticket with a blocks under (parlays.NO_UNDER_PAIR).

Live on 7 December: 226b64e0 since 14:08Z (gate 1160 all green): the weekly measurements take turns (engine/
inventionfit runs its jobs least recently "ok" first) and a never-measured Sim Games map (basketball zones, hockey
rink map) is measured alone on any other day (engine/maintenance `_run_sim_maps`, once a day: `simmaps_attempted`);
the basketball sims measure how far finals land from their closing lines once a day (engine/simclose, `closes` on
simgame_nba / simgame_cbb / simgame_wnba). College basketball's first read (14:16Z, 2026 season, 360 games): the
margin 12.28 about the closing spread, kurtosis 2.81, 10.6% of finals 20 or more off; the total 16.2. Earlier that
morning: football's scoreboard and summaries ask ESPN's web host when site.api refuses (fetch_espn_text), a league
waiting its turn in the sim lane still grades its finished games every half hour (simgame_build --record-only; the
NFL record 13 by then), and two builds of one board publish through their own temp files.

Pushed after gate 1161 (876fbdc9, 14:38Z; check the heartbeat's commit): the NFL sims' VERSION 21. Next push:
college's VERSION 22, its backs leaving 5% of their games (SKILL_EXIT["cfb"], measured off its play-level stats: a
twelve-carry back at a fifth of his carries 1.5%, its sims' 0.3%; its receivers' short games already the league's or
more, none added).
  * Fourth down by the score (GO_SCORE): GO_TABLE's log-odds shifted by the time and the lead, fitted on the league's
    8,765 fourth downs (2024-26) and once more on the sims' own. The side behind in the second half had punted where
    the league's goes for it: snaps against the final margin +0.28 -> +0.15 (the league's +0.10), the side behind by
    9+ in the second half 6.20 snaps a drive and 23.7% touchdowns (6.46 and 25.6%; it was 5.82 and 20.5%).
  * The soft shell (LEAD_SHELL): a side behind by 9+ from the third quarter throws against it (third downs 35.2%,
    the league's 37.9%). The box against a lead (LEAD_BOX) is measured and off: it narrowed the margins past the
    league's (12.44 against 12.54).
  * Receivers and backs leave early (SKILL_EXIT 2.5% and 3.5% a game, by position: Match.exits), a back's runs going
    to the other backs, never the passer; the calibration hands each man back what his exits cost (_exit_keep); the
    NFL's own swings narrower beside them (SKILL_SWING) so the spreads stay the league's.
  tests/test_the_nfl_sims_go_for_it_by_the_score.py, tests/test_football_sims_lose_a_receiver_now_and_then.py;
  docs/SIM_DATA_AUDIT.md 2b and 2k have the measurements. Scratch scripts: $SP/ideas/drives (league.py, sims.py,
  lstate.py, sstate.py, fourth.py, gofit.py, keys.py) and $SP/ideas/hold2 (measure.py, stail.py, ltail.py, kcheck.py).

Reads first: the heartbeat's commit (d9de24f8 or later once gate 1185 pushes) and every NFL game replayed at VERSION
25; the hockey games with a scorer pick played again to count it (simgame_nhl `why` carries "picks"); the zones /
rinkmap verdicts after the first daily measure.

The sim work next, in order (docs/SIM_DATA_AUDIT.md has each one's measurement):
  1. NBA (2f): decided on 7 December (engine/simcourt RUBBER_CAPS: the pull stops at a 14-point lead; margin sd
     13.46 against the closes' 13.36 on 229 games). Left: the NBA total spreads 18.9 against the closes' 17.65;
     read again at 500 games (the heartbeat's simgame_nba `closes`).
  2. NFL drives (2b's rest): a plain catch stopped at the line as the league's are (VERSION 26, 7 December;
     docs/SIM_DATA_AUDIT.md 2b): drives a side 10.60 (the league's 10.34), touchdown drives 22.7% (23.6%),
     20-yard plays 3.44 (3.53). Left: the plain body's four to nine yards (37% against 41%), college's own
     plain-catch fit from its play-level stats, and margins of three (13.2% against about 14.5% at these
     prices).
  3. NFL late game (audit 2c): the catch to the sticks and the drill's catches are in (VERSION 25, 7 December);
     left: a side behind 4-8's late drives end on downs more than the league's (33% against 25-34%), and the
     late timeouts by the league's chart (held back twice: margins of seven rose).
  4. College football's receivers' short games: CLOSED 8 December. Read by the size of a man's mean, the sims are
     the league's (5-6 catches a game 3.8% against 4.4%, 4-5 0.9% against 0.7%); the pooled gap was the suite's
     receivers sitting at 5-6, where one catch is already a fifth (docs/SIM_DATA_AUDIT.md, 2k). The NFL's read
     the same way matches too. Nothing to build.
  5. Hockey's line matchups from the shift charts (a matchup matrix and each unit's defence; simrink's attempt rates
     read the attacking unit only).
  6. The engines faster, the same games to the bit (#275).
Measured and refused (do not redo): a college passer's own day, an NBA shooter's own night (2j), the NBA rotation
by the score (2i), the NFL pace narrowing (2h, deferred), the box against an NFL lead (LEAD_BOX, 7 December).

Ethan's open answers: AIX (the Record side-split pull: yes or no), step 1105 Question 3 (NBA parlays filled from the
board's picks), and the Top Picks price rule. Waiting on others: hockey shots from every attempt needs the
play-by-play files.

Last updated 2026-12-07 (late evening), after the Sim Games record's tiles began to say what the sims expected of the average miss on a team's score and of one of the games shown landing close (simgame.score_expect, kept as "score_exp"; SHOWN_KEY -shown4 plays every kept file once more; games graded before it kept only their eight commonest finals, so their tiles fill from 7 December's games on), and after the NFL sims' runs and sacks began to take the league's seconds (RUN_S, SACK_S: the NFL's VERSION 24, college's 22 kept; 61.2 snaps and 10.8 drives a side, the league's 60.5 and 10.3; RUNOFF 27.5 tried and kept at 27; the fourth quarter's timeouts measured again and held back, docs/SIM_DATA_AUDIT.md 2b). Before it, the same evening, after the Sim Games began to say one typical score everywhere: the typical game's own final on the list's card, every game page and the record, a football typical game ending on one of the finals the sims often end on (simgame.TYPICAL_COMMON), every engine keeping its own odds on each score it shows (score_odds) and the record's final score tracker saying beside each count what the sims expected it to come to (SHOWN_KEY -shown3 plays every kept file once more); after the NBA's and college basketball's finals began to spread about the price as each league's closes do (college's own pace and lighter lead pull, the NBA's pull stopped at a 14-point lead: engine/simcourt league_version 7; the NBA's total, 18.9 against the closes' 17.65, waits on 500 games, docs/SIM_DATA_AUDIT.md 2f); and after the NFL sims began to call third and fourth down by the distance as the league does (LATE_LEAN, the NFL's VERSION 23, college's 22 kept; 2b's drives and fourth and long still open). College receivers' short games were read again and left as they are (2k). Before it, the same day, after the NFL sims began to go for it on fourth down by the score (GO_SCORE), the side behind 9+ in the second half to throw against the soft shell (LEAD_SHELL), and receivers and backs to leave games early (SKILL_EXIT, SKILL_SWING, the calibration's hand-back _exit_keep: the NFL's VERSION 21, college's 20 kept), and the basketball sims to measure how far finals land from their closes (engine/simclose). Before it, 2026-12-03, after the football sims' starting passer began to leave early (hurt or benched at a time drawn through the game, QB_EXIT; sat down late in a game going away, QB_PULL; his side's second passer in on a worse day, BACKUP_DAY: the NFL's VERSION 19, college's 20) and every sport's sim out list began to read a status that names a reserve list anywhere (Puka Nacua read "on a reserve list" and still played in the Rams' sim). Before it: the NBA and college basketball sims drew each side's night from deep and on the glass (SIDE_NIGHT: the NBA's 0.06 and 0.095, college's 0.08 and 0.065): a side's share of its tries from three now moves 0.058-0.059 from game to game (the league's 0.059; it was 0.052) and its share of the rebounds 0.049-0.050 (0.050-0.051; it was 0.046), college's 0.070-0.071 and 0.058-0.059 (about 0.071 and 0.059), a side's points as they were, the WNBA as it was (engine/simcourt league_version 6; tests/test_basketball_sims_draw_each_sides_night.py). Before it: the college football sims drew their own scoring air and each offence's own day (CFB_ENV_SD and CFB_DAY_SD, 0.03 each): its games' margin and total now spread 14.5 and 14.9 about the price (they spread 14.2 and 14.5; college's about the market, read off a season fit that lands the NFL's within a third of a point of its closes, 14.5 and 15.0), the NFL as it was (engine/simgame league_version: college's 19; tests/test_college_football_sims_draw_their_own_air_and_day.py). Before it: the NBA and college basketball sims' side behind fouled late as the league's does: from 40 seconds at four to six down (70% a possession) and seldom past that, where it fouled every possession from a minute at any lead of 4-10, so a side's free throws spread 2.34 times their mean (the NBA's 1.97; it was 2.76), a 7-10 winner shoots 1.1 more than its usual (8.3 on late fouls before; the league's 1.3) and margins of 4-6 come as often a point as 1-3 (they came a quarter less), the WNBA as it was (engine/simcourt LATE_FOUL, LATE_FOUL_BEFORE, league_version 5; tests/test_basketball_sims_foul_late_like_the_league.py). Before it: the college basketball sims drew each man's night in the passing lanes too: a 26-minute man's share of his side's assists moves 0.25-0.26 night to night (the league's 0.249; it was 0.15-0.19), his assists spreading 1.12 times their mean (1.02 before), with no side's night drawn (a college side's 0.160 carries the home stat crew's hand and the schedule's spread), the WNBA as it was and every kept college game played again (engine/simcourt NIGHT, college's 0.26, league_version cbb 4; tests/test_basketball_sims_pass_like_a_real_night.py). Before it: the NBA sims drew each man's night in the passing lanes and his side's: a man's share of his side's assists moves 0.20 night to night and a side's assisted share 0.07 (the league's 0.203 and 0.072; they were 0.174 and nothing), a rotation man's assists spreading 1.13-1.16 times their mean (the league's 1.15-1.16; it was 1.06-1.08), the WNBA as it was (engine/simcourt NIGHT, the NBA's 0.15 and 0.07, league_version; tests/test_basketball_sims_pass_like_a_real_night.py). Before it: the hockey sims rode the bench by the score: a coach's top lines play more of a close third period and his fourth line more of a rout, as the league's do (a top line 1.02-1.10 of its usual ice time in one-goal games and 0.93 in wins by three or more, the fourth line 0.95-0.96 and 1.06), so a skater's ice time by the final margin takes the league's shape (a miss of 0.008; it was 0.021) (engine/simrink BENCH_CLOSE, BENCH_AHEAD, BENCH_BEHIND, VERSION 3; tests/test_hockey_sims_ride_the_bench_by_the_score.py). Before it: the NFL sims met the league's soft defence late: from five minutes to two in the fourth a side behind by a score gains the league's yards a catch (11.6, the league's 11.8-12.0; it was 10.3-10.6) and its drives from 3-5 minutes out score a touchdown 33% of the time (the league's 43%; it was 29%), college keeping its own pass-call table (engine/simgame PREVENT_YDS, SCRIPT_CFB, VERSION 18; tests/test_the_nfl_sims_meet_the_soft_defence_late.py). Before it: the NFL sims gave each offence a day of its own and both offences the game's scoring air, sized to the league's spread about the closing lines: a side's points 9.07 (the league's 9.06; it was 8.8), the two sides together +0.035 (+0.04; +0.02), the total 13.06 (13.08; 12.6) and the margin 12.61 (12.54; 12.3), and the pass call by quarter and score fitted again (every cell within 0.021 of the league's; ahead by 17 or more in the first half it had thrown 59-62% against 54%) (engine/simgame ENV_SD, DAY_SD, SCRIPT, VERSION 17; tests/test_the_nfl_sims_share_the_games_scoring_air.py). Before it: the NFL sims kicked and kept the half's clock as the league does: field goals by the league's own curve (40-49 yards 83.5%, the league's 79-81%; it was 87%), the long kick past 55 yards a chance, the half's last two minutes timed by the league's timeout calls and out-of-bounds rates (a snap 12.4 seconds, the league's 12.8; it was 9.4), and every gap between snaps the league's (a foul 47.6 seconds, it was 67.2), so a side runs 61.8 snaps (60.0; the league's 61.9) (engine/simgame FG_C, KICK_RANGE, HALF_TO_OFF, HALF_TO_DEF, HALF_TO_LAG, OOB_CATCH, OOB_RUN, PEN_RO, OOB_RO_CUT, INC_S, RUNOFF 27, VERSION 16; tests/test_the_nfl_sims_kick_and_keep_the_clock_like_the_league.py). Before it: the NFL sims played overtime by the league's rule since 2025: a side level once the other has had the ball kicks the winning field goal in range, the opening touchdown is kicked and an answering touchdown gets its try (a point behind, for two), so overtime ends by three 54% of the time (it was 43%; the league's 48%) and by six 18% (29%; 11%) (engine/simgame OT_TWO, VERSION 15; tests/test_the_nfl_sims_play_overtime_like_the_league.py). Before it: the NFL sims went for two by the league's chart: 2.2% of the time in the first half, then by the quarter and the lead after the six, so the third quarter goes for two 7.5-9.4% of the time (it was 4%) and the final margins land on one, six, seven and ten nearer the league's (engine/simgame TWO_FIRST, TWO_ELSE, TWO_CHART, VERSION 14; tests/test_the_nfl_sims_end_close_games_like_the_league.py). Before it: the NFL sims ended close games as the league's do: the league's own fourth-down calls in the last five minutes, a side ahead running into the late box, level or a field goal behind playing for the kick, a side out of timeouts spiking the ball, the two-minute drill's picks, so a margin of three comes 12.5-13.5% of the time (the league's 15%; it was 11.1-11.7%) (engine/simgame LATE_CALL, BOX_BRK, BOX_STUFF, BOX_MU, DRILL_CLOCK, DRILL_FGD, DRILL_LEAN, SPIKE_BY, SPIKE_RO, HURRY_ODDS, HURRY_INT, HURRY_LATE_LEAN, VERSION 13; tests/test_the_nfl_sims_end_close_games_like_the_league.py). Before it: the NFL sims took the league's tempo by the score: a side behind snaps sooner and a side ahead later all through the second half, the hurry of the last minutes at the league's pace and waiting on two timeouts but in the game's last two minutes, a side behind by a score with two to five minutes left huddling (engine/simgame TEMPO_SHIFT, HURRY_RO, HURRY_SPREAD, HURRY_TO, MILK_RO, RUNOFF 26, VERSION 12; tests/test_the_nfl_sims_keep_the_leagues_tempo_by_the_score.py). Before it: the NFL sims tied a game's players together as the league does: the run-or-pass call by quarter and score, the lead back rested in a blowout and each back's part of the runs drawn each game (engine/simgame SCRIPT, REST_LEAD, BACK_SD, VERSION 11; tests/test_the_nfl_sims_tie_their_players_like_the_league.py). Before it: the NFL sims caught throws into the end zone as the league does, apart from the short ones, and stopped catches short of the goal (engine/simgame EZ_ODDS, SHORT_ODDS, YAC_STOP, YAC_STOP_PLAIN, ODDS_GOAL 1.55, VERSION 10; tests/test_the_nfl_sims_score_near_the_goal_like_the_league.py). Before it: the NFL sims ran the ball as the league does: stuffs, short yardage met at the line, runs near the goal stopped short, a better back's breaks (engine/simgame run_shape, STUFF_SHARE, LINE_STOP, GOAL_STOP, STUFF_NEAR, RUN_FIELD, VERSION 9; tests/test_the_nfl_sims_run_like_the_league.py). Before it: the NFL sims took the league's pace, each side's game plan and each receiver's part of the throws (engine/simgame PACE_SD 0.1, PLAN_SD, TGT_SD_LO and TGT_SD_HI, the typical game matched on field goals, VERSION 8; tests/test_the_nfl_sims_keep_the_leagues_pace.py). Before it: the hockey sims took the night's run of play (engine/simrink TERR_SD, VERSION 2; tests/test_hockey_sims_carry_the_nights_run_of_play.py). Before it: the NFL sims took each route's own depth and caught deep balls less often (engine/simroutes DEPTH_SKEW, CATCH_DEPTH, SHAPE_P and `_shape`, engine/simgame `_depth_table` and `_shape_table`, VERSION 7; tests/test_the_nfl_sims_throw_deep_like_the_league.py). Before it: the basketball sims' rotation started swinging each man's share of the floor by his role (engine/simcourt nightly_swing, JIT_SD_LO, JIT_SD_HI, JIT_FULL, JIT_RANGE, VERSION 3; tests/test_basketball_sims_rotate_like_a_real_night.py). Before it: the NFL sims took the league's long plays and fourth-down calls (engine/simgame BREAK_SCALE and BREAK_ALPHA, YAC_ALPHA, CATCH_SIGMA and CATCH_SPLICE, GO_TABLE, CFB_GO 1.3, VERSION 6; tests/test_the_nfl_sims_break_long_plays_and_go_for_it.py). Before it: the live scoreboards learned when ESPN goes quiet (fetch.STALE_SERVED and copy_age, livescores.LAST_READ and copy_only, livescore_build's `feed` block, ESPN_STALE_S, ESPN_RETRY_S, the NHL's own feed and BALLDONTLIE laid over a quiet copy; tests/test_live_scores_carry_on_when_espn_goes_quiet.py). Before it: the sims took the posted number toward the book's line and each kind its own average (engine/simgameboard.posted and SIM_POSTED, the NBA rows' sim_raw_prob, simgame.kind_average, the viewers' kindCount and kindAvgHTML; tests/test_the_sims_take_the_books_lines_and_each_kinds_average.py). Before it: the NFL sims got the league's fouls (engine/simgame PENALTY_RATE 0.077, PENALTY_CUM, PEN_KINDS, DPI_YARDS, pen_keep, RUNOFF 28.5, VERSION 5; college football unchanged; tests/test_the_nfl_sims_call_the_leagues_fouls.py). Before it: the sim lane got its own clock (launch.SIM_CLOCK_S, `_sim_clock`, `_sim_lane_held`: a run within the minute while a league has games left; tests/test_the_sim_lane_keeps_its_own_clock.py). Before it: hockey's defence map was built behind a held-out gate (engine/rinkfit, ideagate's "rinkmap" gate, the Thursday inventions job, simrinkboard rmap, simrink _map_spots; the heartbeat's simgame_nhl "zones" says what the hockey sims play under; tests/test_hockey_defence_map.py). Before it: basketball's defence by zone was built behind a held-out gate (engine/courtfit, ideagate's "zones" gate, the Thursday inventions job, simcourtboard dzone, simcourt's fold; the heartbeat's simgame_nba/cbb "zones" says what the sims play under; tests/test_basketball_defence_by_zone.py). Before it: every sim's tail kinds began showing a score a book lists (engine/simgame tail_cut, tail_kinds and aim_pool: the outer fifth, the game a sixth reach, each word's own reach; every engine's kinds carry an aim and the file a cut, said on every viewer's tab; simgame_build SHOWN_KEY plays every kept file once more from the same seeds; tests/test_sim_games_shown_are_bettable.py). Before it: the sim lane began giving a league with more than four games left the long pass (launch.SIM_MANY_LEFT 15 -> 4: an NBA game is about nine minutes of the clock under the builds). Before it: basketball's sims began playing each man the board does not price to his own rates a minute and matching the game shown on every rotation line (engine/simcourtboard team_inputs _per_min, engine/simcourt _key_players, VERSION 2; docs/SIM_DATA_AUDIT.md for what every sim reads and what to add next). Before it: the sims stopped playing a man ruled out (engine/simgameboard ruled_out and players_path, simgame_build outs_of and its tier-0 "out" replay, launch._sim_out_pending ahead of _sim_can_wait, the basketball and hockey absence rule, js/simgame.js checkOutNow; tests/test_sims_never_play_a_man_ruled_out.py) and the game page's picks rail moved to js/detail.js for the first visit's budget. Before it: the installed app began looking for a new version at every open and at once after a page fails (js/register-sw.js QB_FRESH and QB_RELOAD, js/app.js crashNote and freshReload). Before it: a game pick's page began showing what the sims say (js/simgame.js pickSims, from js/detail.js renderGameBetPage: the pick's count across the game's simulations, the game shown that fits it, and a link that opens the Sim Game on that game, #sim/<league>/<game>/<kind>), and a football favourite's moneyline was measured against its own spread at the close (mlspreadfit.py: cheaper +0.35%, dearer -4.32%, 1.4 standard errors, nothing changed). Before it: the sim lane began playing tonight's games first (launch._sim_can_wait: a league whose soonest game left is a day or more off waits while another has one within 12 h, and is read every 3 h all the same) and the heartbeat began giving the box's cores and load (box). Before it: a basketball slate's rates began being kept between sim passes (simgame_build.kept_rates: simrates_{league}.json stamped by the logs' and shots' newest rowid and the day, 6 h; read_parts.teams_read). Before it: the football viewer's kind tabs began working on the Sim Games page (js/simgame.js build keeps the heading it was built under; the page's viewer is bare). Before it: the sim lane began giving a league with a big slate left a longer pass (launch._sim_budget: more than 15 games left, 900 s instead of 300 s; simgame_build notes read_parts and budget; engine/simcourt binds its substitution numbers once a game, output identical). Before it: the football sims began playing in their kickoff forecast and every sim page began naming who its sims leave out (engine/simgame.kick_weather and weather_of: the wind on field goals and extra points, measured on 2016-2025 kicks held out by season, cold, rain and snow refused; engine/simgame.board_weather: every throw at the board's completions factor and designed runs at its backs' carries factor, in for dropbacks with the snaps held, each at the forecast's chance; engine/simgameboard.weather_input and injury_note; js/simgame.js turfOf, startWeather, conditionsNote, wxPlayWords, wxTagOf on the list cards; simgame_build WEATHER_MOVE). Before it: a sim pass began playing the unplayed before the changed (simgame_build.tier_of: a new game, posted parlays or a change in its last call first; other changes next; drift, then games under way). Before it: the parlay builder began offering a shown game in which every leg came in (engine/simgame.ShownLines and mark_shown: each replay's own verdict a prop, read before simfit.widen, in all four engines; js/simgame.js watchKinds / watchSlipHTML / watchKind). Before it: the parlay builder began saying which leg sank a parlay (js/simgame.js buildCount's rest and only, sinkerOf: at three legs or more each leg's share of the games the rest came in without it, and the leg that was the only miss in the most games). Before it: every league's Sim Game began telling the game it shows in brief (js/simgame.js, simcourt.js, simrink.js, simdiamond.js, simfight.js recapOf / recapBlock: a closed details.sg-recap under the field with the final, the go-ahead-for-good score and its clock, the comeback and the lead changes, the leaders off the game's own box; a fight's method, round and time or cards, strikes, takedowns and control). Before it: a sim pass began playing the unplayed and the changed first and holding what only drifted (simgame_build.changed / need / order: a new game, posted parlays, a new engine, a change the page would show or a new pick, soonest first; drift once DRIFT_S old or LAST_CALL_S from the start, oldest file first; a game under way last; heartbeat held and why). Before it: the basketball, hockey and baseball Sim Games began following a player as the football one does (js/simcourt.js, simrink.js, simdiamond.js: a floor, ice, lineup or mound row follows its man, data-scr-follow / data-srk-follow / data-sdm-follow; "Next: <name>" jumps to his next play, touchOf; each start button clears on a step; before the tip or between whistles the list holds who comes on next, nextOn) and the followed row's mark moved onto the brand shadow token (inset 3px 0 0 var(--brand)). Before it: the football Sim Game began following a player (js/simgame.js: a live box row follows its man, data-sg-follow; "Next touch" jumps to his next play, touchOf) and its start button began clearing on a jump, a step or the scrubber (startGone). Before it: the sim record began scoring our picks stat by stat and side by side (engine/simrecord summary props.by_market / by_side: n, won, the sims' Brier and ours on the same scored picks; js/simgame.js byStatHTML lists the stats with five or more). Before it: the Sim Games list began saying how many of the games still to start are simulated so far (js/simgame.js decorate, #sgl-progress) and no viewer's not-yet line promised a game "within the hour" any more (simgame, simcourt, simrink, simdiamond, simfight). Before it: a Sim Game page began saying when its sims were played on an older line (js/simgame.js movedNote: the file's spread or total half a point or more from the board's, the game not started; hidden while an if-he-sits version is shown). Before it: the Sim Game's parlay builder began listing the game's own lines beside the props (engine/simgame.game_leg_bits: the home side to win, to cover and the over, a bit a game off the same games; every engine writes them as "game_legs"; js/simgame.js withGameLegs puts them after the props, so the engine's pairs keep their indexes, and saves them as engine/slipgrade's own game legs). Before it: a Sim Game pass began counting its time budget from the end of its read and always playing its first game (simgame_build.spent; college basketball's read, niced below the builds, had taken 311 s against the lane's 300 s budget, so none of its games had been played). Before it: every league's Sim Game began following our posted picks through the game on the field (each viewer's picksNowHTML: js/simgame.js, simcourt.js, simrink.js, simdiamond.js; the number so far against the line, won or lost as the shown game settles it), and the Sim Game began playing an NFL game a second time as if its questionable starting quarterback sits (engine/simgameboard.sits_inputs: the backup starts, the receivers move by engine/qbchange.EFFECT and his lean, the team's line moves by SITS_POINTS, 3 points behind a downgrade and none behind a backup as good, measured by tools/qb_sits_study.py on 2016-2025 closing lines; simgame_build plays it after every game as nfl_simsits_*, the index lists it on its game, js/simgame.js showSits switches the viewer; heartbeat simgame: sits, sits_left, sits_files; the game report's if-he-sits section and the Sim Games list say a version exists), and the heartbeat's simgame notes began carrying the record's headline scores (score: the sims' Brier beside ours on the same graded picks, posted parlays and linked pairs; engine/simrecord.scores). Before it: the Sim record began grading the parlay builder's linked pairs (engine/simgame.pair_legs spells out each pair's legs, simgame_build writes "pair_legs" on every file and the record keeps it; engine/simrecord grade_game adds "linked" (both legs in, a pushed or ungraded leg no result) and summary "linked" (n, both, together, apart and each one's score); js/simgame.js recordHTML says it), a built parlay began saving to My Bets, and step 1105's Question 1 was withdrawn (the 25% side pull it asked about is step AJB's, engine/sidepull, live since 29 November on Ethan's yes). Before it: the sims' learning began counting each stat's misses by side (engine/simfit fit_league adds below and above, the shares under the 10th and over the 90th as shown; note adds "tails" {stat: [lines, below, above]} to the heartbeat's "learned"; public carries them and js/simgame.js learnedHTML says them; the parlay builder opens on the game's best-linked pairs, engine/simgame.leg_pairs writing "pairs" [[i, side, j, side, together, apart]] in every engine's file, and its search reads a club or a stat; a built parlay saves to My Bets as a slip (js/simgame.js slipEntry, the tracker's own markets, a scorer's leg yes or no), followed on the Live tab; nothing to run). Before it: every Sim Game page gained a parlay builder (engine/simgame.bits and leg_bits: each priced prop on the game, simgameboard.game_legs (recommendations, then football's td_field; once each player/market/line; MAX_LEGS 120), as a bit a game for the over and one for a push, the file's "legs"; every engine's run() takes legs; simgame_build keys every file on LEGS_KEY so each game is played once more from its same seeds; the record keeps no legs; js/simgame.js builderHTML, buildCount, buildSlipHTML under the viewer; server.py's members' file cache now keeps at most 96 files, oldest out first, as every Sim Game is a file of its own; nothing to run). Before it: the Sim Games record began showing our posted parlays (engine/simrecord.summary parlays adds scored, brier_sim, brier_ours and brier_apart, and props adds scored so the sims and our number are always scored on the same picks; record_doc adds "picks" [player, market, side, line, ours, sims, result, kind] and "parlays" [kind, n, ours, sims, apart, result] to graded games whose pages are still kept; a graded pick keeps its kind; js/simgame.js recordHTML's parlays tiles and gradedPicksHTML on a finished game's page; nothing to run) and step 1105's first question gained the Record's projection check by side. Before it: the Sim Games record began scoring the sims' chances on our graded picks against our own number's (js/simgame.js recordHTML reads summary.props brier_sim and brier_ours, and says our number beside the sims' on the picks tile; nothing to run) and step 1105 gained its third question (the NBA's parlays built from Most Likely board picks, 26 of 56 three-leg for +42.6 units; a check-in on 16 December). Before it: a finished game's Sim Game page began listing each graded player's real line against the sims' range (engine/simrecord.record_doc adds "lines", [name, side, stat, p10, p50, p90, real] for the band stats, to graded games whose pages are still kept, LINE_DAYS = simgame_build.KEEP_DAYS; js/simgame.js gradedPlayersHTML under "How this sim did"; nothing to run). Before it: this week's Record read (Most Likely priced within our number made +12.3 units and above it lost 24.4, within ahead in all six leagues; the AIX groups again off /api/record/bets, with the Record's projection check by side backing the 29 November suggestion (NFL yardage Unders and college passing yards); the NFL cap's first week not measurable on the lists read; NBA rebound overs watched, not benched: nothing changes; nothing to run) and the college basketball starters' minutes check (1.3% of starter games at 39+ in regulation, no rest rule; nothing to run). Before it: the sims learn from their record (engine/simfit: each league's per-stat player-range width fitted off the graded rows, read on the range as the engine played it, 80th percentile of |z| over z90, pulled toward 1 by SHRINK 400 lines, MIN_N 150, BOUNDS 0.85-1.25, STEP 0.025; applied by stretching Runs.lines about each array's median after the replays and before the players' lines, props and parlays; simrecord keeps each sim's "fit", simgame_build.record_pass fits and saves simfit_<league>.json beside the pass counts and keys each game on it, an older engine's fit never applied; js/simgame.js says "What the sims learned"). Before it: the WNBA Sim Game (engine/simcourt plays the WNBA by its rules, Rules WNBA: four ten-minute quarters, the NBA's fouls and bonus, the league's numbers checked on a stand-in slate; engine/simcourtboard league "wnba" reads the WNBA's logs alone, no shot table, each player's twos and threes made off her box scores as box_fg; simgame_build --league wnba off web/data/wnba.json, launch SIM_LEAGUES gains wnba and the heartbeat simgame_wnba, skipped while the board rests). Before it: the MLB Sim Game (engine/simdiamond plays each priced game plate appearance by plate appearance off mlb_pa/mlb_pitches/mlb_bat_games, engine/simdiamondboard reads the MLB board, web/data/mlb_recommendations.json; simgame_build --league mlb, launch SIM_LEAGUES gains mlb and the heartbeat simgame_mlb; engine/simrecord grades MLB on what the logs keep: hits, total_bases, home_runs, pa, outs, strikeouts as strikeouts_pitched, home-run chances; a doubleheader's later game is its own file and grade, _G<n>; js/simdiamond.js plays it pitch by pitch on the live page's ballpark, detail.js gpBaseballKit and js/gamecast.js; MLB is resting, so its first pass with games is opening day) and the NBA/NHL engine speedups (identical games, digest-checked). The sim lane before it: the Sim Game moved off the sweep onto a lane of its own (launch.refresh_simgame is the sim lane's one step, `_kick_sim` from the board loop beside the chores: every league's pass in turn, a league not read for an hour first, then the one whose soonest game left starts first, then again for the leagues with games left, for up to half an hour a run; each pass niced to 17 below the builds and first for the OOM killer, simgame_build --lane; one lane at a time across a restart, a lock in data/cache; the heartbeat's simgame_* say next, new, moved and cpu_s, chores.sim the lane), and before that the Sim Game took on the UFC (engine/simfight fights each bout in five-second steps — the spot, each man's strikes to the head, body and legs, knockdowns and the stoppage, takedowns, control, submission attempts, sweeps, the late fade, three judges a round — calibrated to the devigged moneyline and the method model in the card's own cage; engine/simfightboard reads the card's sim_bouts and the dossiers; simgame_build --league ufc; engine/simfightrecord grades off ufc_fights, the launcher reading an ungraded bout's two men fresh the day after (history.fill_results, espnmma.fight_log fresh_days); simgame_ufc on the heartbeat; js/simfight.js the octagon; tests/test_sim_fight.py), and before that the Sim Game took on college basketball (engine/simcourt plays it by college's rules off a Rules object — two 20-minute halves, the 30-second clock, five fouls out, the one-and-one from a half's seventh team foul and two shots from its tenth, a half's fouls into overtime — the NBA's output byte-identical; engine/simcourtboard reads college's logs, cbb_shots, halves and the tape's per-48 pace as a 40-minute game's; simgame_build --league cbb with a longer budget, the record, simgame_cbb on the heartbeat, the page on the live court; tests/test_sim_college_basketball.py), and before that the Sim Game took on the NBA (engine/simcourt plays every priced game 10,000 times possession by possession: each side's rotation by its players' own minutes and when their shots come, each try from the shooter's own zones and spots, the fouls, the bonus and the free throws, the boards, the late-game fouling and overtime, anchored to the moneyline, the markets' total and the board's projections, minutes too; engine/simcourtboard reads the board and the history; its own files, index, record and heartbeat counts, simgame_nba; the page plays it on the live court, js/simcourt.js; a replay now always plays the game the 10,000 counted; nothing to run), after the Sim Game took on the NHL (engine/simrink plays every priced game 10,000 times shift by shift and shot by shot: the lines and pairs on their own shift clocks, each shooter's own spots priced by the fitted expected-goals model, goalies by goals saved above expected, the power play and the kill off each club's own units, the pulled goalie, three on three and the shootout, anchored to the moneyline, the markets' total, the tape's shots and the board's projections; engine/simrinkboard reads the board and the history; its own files, index, record and heartbeat counts, simgame_nhl; the page plays it on the live rink, js/simrink.js; nothing to run), after the Sim Game's pass began counting out-of-date files toward its time (a slate re-plays in a few passes after an engine change, not one game a pass; nothing to run), after the Sim Game took on college football (its own rules: overtime from the 25 with tries for two from the second and a shootout from the third, touchbacks at the 25, the college kick curve, a sack as the passer's carry, the chains' clock stop; the 2025 play file's numbers; the route chart's targets, each side's pace, the board's pulled players and expected passer; its own files, index, record and heartbeat line "simgame_cfb"; NFL sims byte-for-byte unchanged, still VERSION 4; nothing to run), after the Sim Game began reading who's guarding who (each wide receiver against the corners on the side he is thrown to, the game report's corners off the board's scan, half the shrunk difference, the corner credited most often with the breakup, pick or stop; every play names its defender; a table on each game page; the record keeps the matchups; VERSION 4 plays every game again once; nothing to run), after the Sim Game learned from its record's backtest and the league's play-by-play (the clock at the league's pace, an out receiver's throws kept by his room, a passer's kneels and scrambles read out of his carries and his own carries kept, kneels where the league kneels, tackles shared and kick cover as the play-by-play has them, the 2025 kickoff, catch rates against each position's, red-zone looks by position; still VERSION 3; nothing to run), after the Sim Game began running routes and reading each matchup's sacks and picks (engine/simroutes off the route chart's targets table and the passing table; VERSION 3 plays every game again once; the record keeps each throw's route and air yards), after the sim count was measured (10,000 kept, the calibration's games moved into its last round, CAL_SHAPE; nothing to run), after the Sim Game began keeping a record (engine/simrecord: each game's last pregame sim and its inputs kept for good under the members' folder's sim_record/, graded once its final and box score are in; the build writes nfl_simrecord.json for the Sim Games page and notes graded/record on the heartbeat; nothing to run), after the Sim Game gained a full box score with its defenders credited (engine/simgame credit_defense, simgameboard.defenders; VERSION 2 plays every game again once; nothing to run), after the Sim Game moved to a page of its own (Sim Games in the menu, #sim and /sim/<game>; the build writes nfl_simindex.json beside the games for its list; nothing to run), after the Sim Game began following the ball (on a phone it starts zoomed in, and a button switches to the whole field; nothing to run), after the Sim Game began counting each game's posted parlays across its 10,000 games (the game is played once more when they post; nothing to run), after the Sim Game's field was redrawn like the live field's (the names fit their end zones, the posts stand at their real size; nothing to run), after the Sim Game began playing every NFL game 10,000 times and showing the typical one on its page (step 1103: nothing to run; SIM_GAME=off undoes it; the week fills in over the first few sweeps), after round thirty-one was refused (college basketball's first ten games of a season; nothing to run), after NBA points and assists began reading a man's first ten games of a season (step ALG: nothing to run; NBA_EARLY_SEASON=off undoes it), after round twenty-nine was refused and written up (college's own starter news, NBA rookies growing through a season; nothing to run), after college threes began reading each defence's tries against the offenses it faced (step ALF: nothing to run; CBB_THREES_FACED=off undoes it), after round twenty-seven was refused and written up (five more defence reads: NFL recency, a quarterback's rushing matchup, NFL and NBA defences against the offenses faced, hockey's opponent reads; nothing to run), after college rushing defences began reading against the offenses they faced (step ALE: nothing to run; CFB_DEFENSE_FACED=off undoes it), after rounds twenty-four to twenty-six were refused and written up (the NFL schedule read by position and for a passer's volume, FCS sides as soft defences, college football's total against his own games, the NFL touchdown record against his own team: nothing to run), after college football's rushing yards, receiving yards and catches began reading tonight's defence against the defences each player's games this season faced and the NBA's base schedule was refused at every part strength (step ALD: nothing to run; CFB_MATCHUP_SCHEDULE=off undoes it), after a quarterback's passing yards began reading tonight's defence against the defences his games this season faced (step ALC: nothing to run; NFL_MATCHUP_SCHEDULE=off undoes it), after college points, assists and points + rebounds + assists began reading tonight's total against their own games' totals (step ALB: nothing to run; CBB_TOTAL_OWN_GAMES=off undoes it), after college assists and threes stopped taking the blowout minutes cut and college football blowouts and the NBA's blowout curve were left as they are (step ALA: nothing to run; CBB_BLOWOUT_SKIP=off undoes it), after round nineteen's teammate-absence checks were refused (college vacancy, hockey ice time and per-minute shares, goalie saves against a short-handed opponent; the NBA's vacancy read held: nothing to run), after round eighteen's settings checks were refused (college return minutes, college rest, the bench cut, hockey save reads: nothing to run), after hockey goalie saves began reading the rink's shot count and a player's own home split was refused (step AKZ: nothing to run; NHL_RINK_SAVES=off undoes it), after college points began reading the arena and each defense's schedule and the threes and NBA arena reads were refused (step AKY: nothing to run; CBB_ARENA=off and CBB_DEFENSE_FACED=off undo it), after college assists and rebounds began reading the arena's stat crew and round sixteen's other scorekeeping reads were refused (step AKX: nothing to run; CBB_ARENA=off undoes it), after hockey's blocked shots began reading the rink's scorekeeping (step AKW: nothing to run; NHL_RINK_BLOCKS=off undoes it), after hockey's assists and points began reading the team's shooting luck and round sixteen's other reads were refused (step AKV: nothing to run; NHL_TEAM_SHOOTING=off undoes it), after college rushing yards and pass attempts began reading home and road and bowl games and players who changed teams were measured and refused (step AKU: nothing to run; CFB_HOME_STEP=off undoes it), after football's passing and receiving yards began reading home and road (step AKT: nothing to run; NFL_HOME_STEP=off undoes it), after football's yards a target and a carry began reading against the player's position and rounds fourteen and fifteen's other reads were refused (step AKS: nothing to run; NFL_BRIDGE_EFF_PRIOR=off undoes it), after hockey's assists and points began shrinking toward skaters at their ice time and round thirteen's other reads were refused (step AKR: nothing to run; NHL_TOI_BAND_PRIOR=off undoes it), after football's curves and the Record split by side and line were measured (step AKQ: nothing to run, nothing changes), after tonight's other reads were judged again on the new curves and college's PRA joined the count curve (step AKP: nothing to run, nothing else changes), after points and the combos were measured on the count curve near its narrowest, to go on with the tighter count curves (step AKO: nothing to run, the same two switches), after the count curves were measured tighter around our number, to go on by themselves once each league's next weekly refit fits its calibration on them (step AKN: nothing to run, two switches the box throws), after the skewed points curve was held because it lost at the spreads the live board really prices with, and tonight's other steps held there (step AKM: nothing to run, one switch changed), after each new step was judged at the main line and kept only where it helps there (step AKL: nothing to run, two switches changed), after the NBA's points were set to ride a skewed curve (step AKK, held by AKM), after round ten's last measurements were written up (step AKJ: nothing to run, nothing changes), after round ten's later measurements were written up (step AKI: nothing to run, nothing changes), after a long break stopped taking points off (step AKH: nothing to run, one switch), after a basketball player's minutes began reading his newest games most (step AKG: nothing to run, one switch), after a college base's schedule began being weighed as his rate is (step AKF: nothing to run), after college basketball began reading its own older games (step AKE: nothing to run, one switch), after a basketball player's rate began leaning to his newest games (step AKD: nothing to run, one switch), after a sitting regular's NBA teammates began reading fewer steals and blocks (step AKC: nothing to run, one switch), after a sitting regular's assists began going to the NBA teammates who play (step AKB: nothing to run, one switch), after a college player's last-season games began reading a year on (step AKA: nothing to run, one switch) and a goalie's own team's shots allowed began being pulled toward the league (step AJZ: nothing to run, one switch), after a sitting regular's points began going to the teammates who play (step AJY: nothing to run, one switch), after a goalie's saves began reading the fewer shots a side faces at home (step AJX: nothing to run, AJW's switch), after a hockey skater's number began reading home ice (step AJW: nothing to run, one switch), after basketball began reading home court (step AJV: nothing to run, one switch), after a college player's base began reading back to an average schedule (step AJU: nothing to run, one switch), after basketball's combos began reading tonight's defense through their parts, college basketball took its own defense numbers, its threes from the tries and its overtime at regulation, and the WNBA's points the whole lean (step AJT: nothing to run, three switches), after an NBA overtime game began counting at regulation length in the minutes base (step AJS: nothing to run, one switch), after the NBA began reading a defense's threes from the three-point tries it allows and an eighth round of my own ideas was measured (step AJR: nothing to run, one switch), after a seventh round of my own ideas was measured and nothing else changed (step AJQ: nothing to run), after a college game whose two feeds spell a school two ways began to be found by its ESPN number and its box copy settled every night (step AJP: nothing to run), after a sixth round of my own ideas was measured and nothing else changed (step AJO: nothing to run), after every league's near-miss props began riding on paper in the looser-gates book (step AJN: nothing to run), after a fifth round of my own ideas was measured and nothing else changed (step AJM: nothing to run), after a player's snap share moving was measured and left to the teammate step (step AJL: nothing to run), after a starter's first game back from missing two or more games hurt began being priced under form (step AJK: nothing to run; QB_FIRST_BACK off undoes it), after NBA Most Likely picks on an alternate line began riding on paper for games from 1 December (step AJJ: nothing to run; QB_ALT_LINE_PAPER off undoes it), after Edge unders began carrying a bigger stake than overs for games from 1 December (step AJI: nothing to run; QB_SIDE_TILT off undoes it), after a fourth round of my own ideas was measured and nothing else changed (step AJH: nothing to run), after an NFL or NBA Edge pick on a side Most Likely also took began riding on paper (step AJG: nothing to run; QB_SHARED_BENCH off undoes it), after a third round of my own ideas was measured and nothing else changed (step AJF: nothing to run), after a receiver or back who plays through a questionable tag began being priced under form (step AJE: nothing to run), after a carries pick against a back's snap share that just jumped began being held on the NFL's Most Likely board (step AJD: nothing to run), after a short offensive line began being said on every card and report, with a hold on our picks waiting on you (step AJC: one question for you in WHEN_YOU_ARE_HOME), after our chance began being pulled toward even for NFL yardage unders and college passing yards, and Most Likely began staking only what covers its price in every league but the NBA (step AJB: nothing to run), after the game-script read was measured again and nothing added (step AJA: nothing to run), after Best Parlays began opening on one list of every kind (step AIZ: nothing to run), after a freezing game began wearing a red line (step AIY: nothing to run), after the Record began showing each market's over and under apart, with the pull-toward-the-line test read (step AIX: one question for you in WHEN_YOU_ARE_HOME), after Most Likely began marking a pick whose price needs more than our chance (step AIW: nothing to run), after an NFL report's angles moved below "Who's guarding who" (step AIV: nothing to run), after you ran the spread closes, the routing file and college football's copies (0000 items 1, 2 and 5: done), after an SGPX window began posting before its first kickoff even when a later game in it is still waiting on its reports (step AIU: nothing to run), after the Record's finished picks and parlays began showing the players' faces (step AIT: nothing to run), after the pass-or-run read began reading game script and starting at week 4, with a switched-off pick layer waiting on one comparison (step AIS: 00u, optional), after the record began splitting how far our number runs by the side we picked (step AIR: nothing to run), after the NFL reports began saying how often each team throws, our read of it for the game, and checking that read after it (step AIQ: nothing to run), after SGPX tickets began coming in two legs as well and Best Parlays began ranking each size (step AIP: nothing to run), after bad weather began showing in red at the top of the game page and the report (step AIO: nothing to run), after the record began keeping how far our number runs from what happened, by market (step AIN: nothing to run), after the game report picks got a profit calendar of their own on the Record page (step AIM: nothing to run), after every league's record came to say what an ordinary game does, measured weekly (step AIL: nothing to run), after the angles were measured and the report says what they are worth (step AIK: nothing to run; one question for you in WHEN_YOU_ARE_HOME), after "Who we think wins" stopped saying the call follows a price where none was posted (step AIJ: nothing to run), after the blowout watch came to be said once (step AII: nothing to run), after a corner came to be said one way and a missing starter as a sentence (step AIH: nothing to run), after a back moving up for a lead back out a while took the measured carries lift and a touchdown row's counts became the real ones (step AIG: nothing to run), after each defense's corners became one table in the game report (step AIF: nothing to run), after the game report took its touchdown board, its shared-ticket lines and a back's touchdown chance with the backfield partner back from your Bears at Lions research (step AIE: nothing to run), after the Record page and the boards began saying their counts and markets in words (step AID: nothing to run), after no pick could be posted as near certain on any path (step AIC: nothing to run), after our reads' record began saying what an ordinary game does (step AIB: nothing to run), after a parlay leg or pick against the report's own read began saying so with our number (step AIA: nothing to run), after a key player in a good spot began to be named on a list of its own (step AHZ: nothing to run), after the game reports began saying it in a member's words in every league (step AHY: nothing to run), after a backup's carries began taking the measured teammate step and the next back up began getting a read (step AHX: nothing to run), after the game reports began naming who steps up when receivers sit and our numbers began lifting the room left (step AHW: nothing to run), after college football stopped filing a night game under its UTC day, a college play began counting for the side with the ball, and the copies cleanup learned one game under another code (step AHV: section 00t, two commands), after each league's bold-pick test began showing on the heartbeat, held or not (step AHU: nothing to run), after the heartbeat began counting the games kept short of their parlays (step AHT: nothing to run), after a finished college basketball game began keeping its player reads (step AHS: nothing to run), after the rest of the game reports began saying the numbers behind their ranks (step AHR: nothing to run), after college football's reads and reports began saying what each defense gives up to the player's position (step AHQ: nothing to run), after hockey's reads began saying the number beside the rank (step AHP: nothing to run), after every football read began saying what the defense gives up to the player's own position, measured before it was counted (step AHO: nothing to run), after the settle pass's catch-up was spread thinner (step AHN: nothing to run), after the box's own start began setting what server.py's did (step AHM: nothing to run), after the settle pass stopped asking about unplaceable week-labelled rows every pass (step AHL: nothing to run), after a baseball hitter's page started reading the season's starters once (step AHK: nothing to run), after kept answers started surviving a restart (step AHJ: nothing to run), after a team page started reading its league's list of teams once (step AHI: nothing to run), after the settle pass started saying where its prep went (step AHH: nothing to run), after a page's big reads became one step of the database and the server's threads started taking short turns (step AHG: nothing to run), after a changed roster started being read behind the page (step AHF: nothing to run), after the player search started saying where its time went (step AHC: nothing to run), after a player's market logs started being kept as the game log is (step AHB: nothing to run), after a team's page started being kept as a player's page is (step AHA: nothing to run), after the sign-up screen's newest graded pick started being read alone (step AGZ: nothing to run), after every market card's Season tile started showing the season the page shows (step AGY: nothing to run), after a player not priced tonight started getting their page drawn before their market cards (step AGX: nothing to run), after a chart's list of names started growing by new rows and surviving a restart (step AGW: nothing to run), after a player's game log started being kept as his page is (step AGV: nothing to run), after the sign-up screen's last build started answering after an update (step AGU: nothing to run), after a rewritten roster started re-indexing its names from memory (step AGT: nothing to run), after tonight's pick count started being written beside each board (step AGS: nothing to run), after a name a chart doesn't hold started costing a lookup, not the whole table (step AGR: nothing to run), after the sign-up screen's rebuild started saying which of its reads is slow (step AGQ: nothing to run), after the Record's bet list started being read once per change to the record (step AGP: nothing to run), after the carry, route, passing and kicking charts started reading the player's own rows too (step AGO: nothing to run), after the role chart started reading the player's own rows, not the league's (step AGN: nothing to run), after a roster rewritten the same started being read once (step AGM: nothing to run), after a basketball shot chart started reading the league's zones off their index (step AGL: nothing to run), after every answer started saying whether it waited behind other work or on the disk (step AGK: nothing to run), after a chart built before an update started answering at once after it (step AGJ: nothing to run), after every role chart started saying where its time goes (step AGI: nothing to run), after the role chart started reading its team's games alone and the first look stopped re-reading every board each minute (steps AGG and AGH: nothing to run), after the chemistry measurement's last line started fitting the heartbeat (step AGF: nothing to run), after an update stopped emptying the league places on player pages (step AGE: nothing to run), after a player's page started reading only the games it looks up (step AGD: nothing to run), after a player's recent games started being asked straight off and the league places got a fifth try (steps AGB and AGC: nothing to run), after the nightly WNBA re-read started picking the days missing their shooting (step AGA: nothing to run), after the role chart's list started saying "1 number" (step AFZ: nothing to run), after the hit tracker's and the save map's switches started naming what they count (step AFY: nothing to run), after a basketball season card's pills started saying a game's average as one (step AFX: nothing to run), after a receiver's game log and tables started leading with Receiving (step AFW: nothing to run), after a past season's league places started saying "that season" (step AFV: nothing to run), after a player's page stopped waiting for a league table to be built (step AFU: nothing to run), after a player's recent games started being asked with the page's own numbers (step AFT: nothing to run), after a player's page started sharing one search between its draws (step AFS: nothing to run), after the nightly pass started counting each league's bold picks that match the board's (step AFR: nothing to run), after a kept player page or chart past its time started waiting for a game of that player's that just came in (step AFQ: nothing to run), after a college player's page started finding them on the roster by name (step AFP: nothing to run), after the league ranks on a player's page started surviving a restart (step AFO: nothing to run), after a player's page started getting its own numbers before its cards' charts, and the player's games once (step AFN: nothing to run), after a player's page, its charts and the sign-up screen's numbers started answering from the server's kept copy while a fresh one builds (step AFM: nothing to run), after every API answer started saying how long it took and how much of that was its own work (step AFL: nothing to run), after a player's page stopped waiting on the injury file, the search box's pause and Home before it asks for the player's numbers, and its answer started saying where the server's time went (step AFK: nothing to run), after a college game report started counting each game once, as the cards do (step AFJ: nothing to run), after every league's Season tile started averaging this season's games only (step AFI: nothing to run), after an NFL card started writing last season's weeks with their year, as the head-to-head does (step AFH: nothing to run), after the nightly chores started counting college football's stored copies of a game for the heartbeat (step AFG: nothing to run), after a name two players share started reading each one's own games on his card and game log, the NFL's two Byron Youngs (step AFF: nothing to run), after every market card on a player page started wearing the same row of form tiles, the ones with no line tonight too (step AFD: nothing to run), after college football's market cards, head-to-head and prop model started counting each game once, as the game log already did (step AFE: nothing to run), after a ticket's one-book line started saying its prices are the book's prices now, beside the legs' posted prices (step AFC: nothing to run), after Best Parlays' "Open the game and its report" and Report Picks' "Open the report" buttons started opening the game and its report, which they never had (step AFB: nothing to run), after every league's form tiles started reading to one decimal like the NFL's, hockey's having printed sixteen (step AFA: nothing to run), after the game reports started saying what the first measurement of our basketball ratings against the closing line found, no edge yet over 151 games (step AEZ: nothing to run), after every market card on a player page got a slider to move the line, read his games against it and see what the books pay there (step AEY: nothing to run), after the NFL's carries Edge picks were benched from stakes and parlays (40-46, -6.7 units; step AEX: nothing to run), after game reports started saying each fact one way in every section (steps AEV and AEW: nothing to run), after the nightly check started measuring college basketball's and the NBA's team ratings against the closing line (step AEU: nothing to run), after college basketball's game reports and slip checker started reading the college ratings the Race page fits, adjusted for every opponent (step AET: nothing to run), after the game logs got an index on the team, built once by the cycle at 4 AM Eastern (step AES: nothing to run), after college basketball started buying player prices for 8 games a pull, priced at what the odds feed bills (step AER, decision A: nothing to run), after the boards' freshness check started finding the newest day of stats in a few seeks (step AEQ: nothing to run), after the comps started reading only this season's rows on a game night (step AEP: nothing to run), after three slow reads of the game logs started reading only the season they need, the college basketball board's biggest game-night costs (step AEO: nothing to run), after college football's Saturday pulls started pricing more games for the same credits, a game priced in the last two and a half hours giving its place to one still waiting (step AEN: nothing to run), after every college basketball game still to tip started getting a game report and the heartbeat started carrying the odds feed's own bill for each league's games, with your decisions A, B and C recorded (step AEM: nothing to run), after the list of what is still waiting was put in one place at the top (section 0000), after college football's reports started saying who steps up when a receiver, tight end or back is out (step AEK: nothing to run), after "Who we think wins" started naming the teams in its reasons (step AEJ: nothing to run), after a night's college basketball box scores started reading this season's rows alone, so the board stops running past its ten minutes on game nights (step AEI: nothing to run), after a game report started speaking for both teams: each team's best read in the big-day line, a sentence for a team with no favorable matchup, and the other team's pick on a one-team card when it is as good (step AEH: nothing to run), after the Record started grading the chance we show over the last 14 days and offensive-line absences were measured (step AEG: nothing to run), after a Most Likely pick stopped being put on the record after its game (step AEF: nothing to run), after the football boards' bolder-than-the-books picks started going on paper by their own record and short weeks were measured (step AEE: nothing to run), after games off the usual days started being checked to fire on their own day and every league's reports started saying a neutral site (step AED: nothing to run), after the NFL reports started saying who steps up when receivers or backs are out and every pick started keeping the teammate lift it was priced with (step AEC: nothing to run), after a report's picks started backing one side of a game (step AEB: nothing to run), after every finished game's report started listing the parlays the Record counts (step AEA: nothing to run), after college basketball's Home started keeping its night's picks past the last tip (step ADZ: nothing to run), after the top picks started saying when they are under way or decided (step ADY: nothing to run), after the Home tab's locked reads started looking like its locked picks and a finished game stopped promising a line (step ADX: nothing to run), after a finished college basketball game started keeping its Matchup scan and Team shapes (step ADW: nothing to run), after CFBD's school names started finding every school (step ADV: nothing to run), after college football's games started carrying their moneylines (step ADU: nothing to run), after a road favourite's line started being stored the right way round and every finished game started naming its close (step ADT: one command, 00s), after the college board started naming its week and its scan started saying what CFBD answered (step ADS: nothing to run), after college football's and college basketball's game pages started drawing the Team shapes radar (step ADR: nothing to run), after the NBA's, the WNBA's and hockey's game pages started drawing the Team shapes radar (step ADQ: nothing to run), after every college football game page got a Matchup scan from our own box scores (step ADP: nothing to run), after college football's injuries started coming from the schools' own reports, on since the Big 12's first live report read right (step ADO: nothing to run), after a six-year-old injury line came off the college page and an older filing started saying its year (step ADN: nothing to run), after baseball's live cards started saying each at-bat as the game page does (step ADM: nothing to run), after the Play feed started titling every sport's play as football's (step ADL: nothing to run), after the Live tab's basketball and hockey cards started saying their plays as sentences, like football's (step ADK: nothing to run), after every league's spread started saying who gives the points (step ADJ: nothing to run), after hockey's live rows started saying the shot (step ADI: nothing to run), after college basketball's live plays started reading in words (step ADH: nothing to run), after the box started mapping the vendor's older app for the Playoff's and college basketball's reports (step ADG: nothing to run), after the availability check held up on the season's reports and college's posts got ready to wait for both schools' game-day reports (step ADF: nothing to run), after the availability reader started reading each report's last word and each past week as its own filing, on the reports' own clock (step ADE: nothing to run), after the box's availability reader started asking the vendor's own public calls for the reports (step ADD: nothing to run), after the box started reading the four conferences' availability reports itself, kept off picks until its reading is checked (step ADC: nothing to run), after the box found the conferences' availability reports in one vendor's public embed and college injuries got the rule that lays each school's own filing over ESPN's board (step ADB: nothing to run), after decision 20 was answered yes and the box started mapping the conferences' availability reports (step ADA: nothing to run), after a read our own pick bets against stopped being listed as a breakout candidate or a fade (step ACZ: nothing to run), and decision 20 was asked, after every league's verdicts started saying "spot" when the opponent didn't decide them (step ACY: nothing to run), after the NBA's Most Likely chances started saying what agreeing picks win, and decision 19 was answered (step ACX: nothing to run), after a game report's matchup verdicts stopped arguing with the defense numbers beside them (step ACW: nothing to run), after a season's averages started reading only the games that have each number (step ACV: nothing to run), after the inactives watcher started keeping ESPN's game roster's flags over time (step ACU: nothing to run), after ESPN's injury board started being asked for packed pages (step ACT: nothing to run), after an SGPX ticket started naming its games one way (step ACS: nothing to run), after every team page's roster started saying height and weight the NFL's way (step ACR: nothing to run), after a sub-tab just tapped on a phone stopped going dark (step ACQ: nothing to run), after the inactives watcher started asking ESPN's board fresh every minute (step ACP: nothing to run), after college football started getting SGPX tickets too, and decision 19 was asked (step ACO: nothing to run), after SGPX tickets started being followed live (step ACN: nothing to run), after SGPX started posting day-wide tickets too, one book first, beside the game report picks (step ACM: nothing to run), after the chemistry measurement started running on the box every Wednesday with a returning-starter and a red-zone test (step ACL: nothing to run), after receivers and backs back with a club they played for started being read against their games there (step ACK: nothing to run), after a quarterback back with a club he played for started being read against his games there (step ACJ: one optional command, 00r), after SGPX parlays started joining our best picks from different games (step ACI: nothing to run), after the NFL's inactives started being read fresher and timed against ESPN's other feeds (step ACH: nothing to run), after a three-leg ticket got one name on every page (step ACG: nothing to run), after a game the NFL moved started taking ESPN's kickoff time (step ACF: nothing to run), after the WNBA's nightly re-read of its older box scores started with this season (step ACE: nothing to run), after baseball's team pages started reading their season once and keeping it (step ACD: nothing to run), after a settled parlay started reading like a betting app's settled list, each leg green or red (step ACC: nothing to run), after an NFL game's picks started waiting for both teams' inactives (step ACB: nothing to run), after a questionable player not on his club's inactives list started being priced as playing (step ACA: nothing to run), after a new starting quarterback's measured lean between his targets started moving them (step ABZ: nothing to run), after a listed player's newest word started showing everywhere the site lists him (step ABY: nothing to run), after every WNBA club got its whole team page under either of its codes (step ABX: nothing to run), after the Injuries page started saying the NBA's own word under "Day-To-Day" (step ABW: nothing to run), after the night started keeping the basketball history to its leagues' own games (step ABV: nothing to run; 00j is no longer needed), after the NBA's reports started saying the league's own word under ESPN's "Day-To-Day" (step ABU: nothing to run), after a listed player's newest word started reaching his game's page (step ABT: nothing to run), after a questionable starting quarterback's game started getting both versions of its report (step ABS: nothing to run), after the Picks pages started sharing one switch between Most Likely, Report Picks and Best Parlays (step ABR: nothing to run), after a game report's picks started posting once, with its parlays, and never changing (step ABQ: nothing to run), after the nightly run started reading the WNBA's older box scores again with every column (step ABO: nothing to run; 00i is done by the night now), after hockey's and college basketball's Record pages started reading like the NFL's (step ABN: nothing to run), after baseball's game page and play files started working like every other league's (step ABM: nothing to run), after a finished game started reading Final on its page in every league (step ABL: nothing to run), after every league's player page started reading like the NFL's (step ABK: nothing to run), after a game short of its parlays started saying why in one plain sentence (step ABJ: nothing to run), after a game page stopped printing NaN degrees for a game with no weather (step ABI: nothing to run), after each game report started saying exactly what the board posts (step ABH: nothing to run), after an NBA leg started riding at most two of a game's six parlays (step ABG: nothing to run), after a game's parlay post time started reading in the reader's own zone (step ABF: nothing to run), after the heartbeat started counting the NFL's capped picks (step ABE: nothing to run), after each game's parlays started posting 90 minutes before it starts and never changing after (step ABD: nothing to run), after Report Picks started opening Best Parlays from the top of the day (step ABC: nothing to run), after a game's posted parlays stopped changing and the Record started showing every parlay we posted (step ABB: nothing to run), after Best Parlays' Top tier started filling again in the NFL, college football and the NBA (step ABA: nothing to run), after hockey's live game page started drawing the win chance line like every sport's (step AAZ: nothing to run), after football kickoff times started reading in the reader's own time zone (step AAY: nothing to run), after the Record started grading Best Parlays by tier (step AAX: nothing to run), after college football's Thursday-night games became featured games (step AAW: nothing to run), after the NFL's quarterback pass attempts were benched and its far-over Most Likely picks capped (step AAV: nothing to run), after the parlay record started keeping each leg's own line's chance (step AAU: nothing to run), after each parlay leg and card pick started being held to its own line's chance (step AAT: nothing to run), after the Live tab started following the game reports' own picks (step AAS: nothing to run), after the NBA's tickets kept their classes under the book cap (step AAR: nothing to run), after a quarterback's pass-attempt over came off football's parlays (step AAQ: nothing to run), after football's touchdown pairs started taking two scorers at our touchdown rule first (step AAP: nothing to run), after each report's card started putting the picks the record backs first (step AAO: nothing to run), after two cleanups of the game page's code and fantasy points back on football's game page (step AAN: nothing to run), after the parlays' legs started needing the book to agree (step AAM: nothing to run), after every report parlay was ranked on its own page (step AAL: nothing to run), after baseball's live page joined the one game page (step AAK: nothing to run), after your nine answers were built (step AAJ: nothing to run), after every sport's live game page became the NFL's page (step AAI: nothing to run), after touchdown picks and moneylines came out of the player-prop parlays (step AAH: nothing to run), after the heartbeat began counting why a parlay leg has no book at its number (step AAG: nothing to run), after an under's sportsbook price stopped being lost to its book's ladder (step AAF: nothing to run), after a parlay began saying when a leg's number is on no book now (step AAE: nothing to run), after the one-book line began reading the pick rows and each leg's own book (step AAD: nothing to run), after the read of why college basketball had no props on Friday (step AAC, 00q: one read-only command), after every parlay began saying Safe, Balanced or Pop and NBA and NHL picks began showing a Green, Yellow or Red price (step AAB: nothing to run), after every league's game reports began posting three two-leg parlays (step AAA: nothing to run), after your v3.1 instructions went in beside the board's own logic (step ZZ: nothing to run), after a college price with one side quoted stopped counting as the market agreeing (step ZY: nothing to run), after a college football prop stopped being shown above its own price (step ZX: nothing to run), after basketball's tickets began saying their size and a read's chance began showing grey (step ZW: nothing to run), after a matchup read's own pick began carrying the can't-price flag (step ZV: nothing to run), after a read on the picks card began saying why once, without a tier, and the pick census began counting reads (step ZU: nothing to run), after basketball began posting three two-leg parlays a game and report picks on markets we cannot price began saying they are reads, not bets (step ZT: nothing to run), after the heartbeat began saying why a short game stopped and why a report pick has no real book (step ZS: nothing to run), after every game began posting three three-leg parlays and three scorer pairs, its two-leg player-prop parlays retired (step ZR: nothing to run), after a game's posted parlays began staying posted until a leg breaks, instead of being picked again every build (step ZQ: nothing to run), after finished games began listing only the parlays each report carried at kickoff, never every version the board posted (step ZP: nothing to run), after the pick count began saying which picks wait on their game's props (step ZO: nothing to run), after three small fixes (a live game's menu, a leg's market word, Ask's pass-on and started tickets; step ZN: nothing to run), after Report Picks began leading with the likeliest tickets of the day (step ZM: nothing to run), after the pick count said why each refused report pick was refused (step ZL: nothing to run), after the game reports were confirmed a member's, all of it, with the drive simulation they quote cut from the public NFL file (step ZK: nothing to run), after the Live tab and every live game's page began following the game reports' parlays leg by leg (step ZJ: nothing to run), after the game report's folded titles began saying their answers ("Who we think wins · Lions 60%") and the wording pass took the jargon off the lines a reader meets most (step ZI: nothing to run), after the parlay cards began drawing each ticket's chance as a bar with a face on every leg, and a tip-off's day began following your clock (step ZH: nothing to run), after report picks began being journaled by where their report shows them, so the record splits the card's picks from the matchup reads (step ZG: nothing to run), after a game's page began wearing its two clubs' colours and the parlay cards began saying each thing once (step ZF: nothing to run), after Report Picks began opening with the last slate's reports summed in one card, and Ask Qellys learned the rebuilt parlays' record (step ZE: nothing to run), after the heartbeat began counting what became of each report pick as a parlay leg, and the finished-games list and Ask began saying the Record counts one set a game (step ZD: nothing to run), after a game short of picks a parlay can use began taking our Most Likely picks for it (step ZC: nothing to run), after the legs' pull toward the books began learning from today's legs, not the retired ones (step ZB: nothing to run), after the heartbeat began saying why a game is short of the report's own picks, with the legs' correction in force (step ZA: nothing to run), after a report's own picks stopped being crowded out of its parlays by the game's other props (step YZ: nothing to run), after a Sunday game whose props are bought began saying why it is short rather than that its props are still to come (step YY: nothing to run), after two unders from one game began sharing a ticket, so a report's strongest picks reach its parlays (step YX: nothing to run), after the NFL began buying Sunday's props from Thursday, three days ahead on two pulls a day (step YW: nothing to run), after Lions games, Thursday nights and Monday nights became featured games, each report going deeper and the three keeping a record of their own (step YV: nothing to run), after every three-leg ticket began carrying two of the report's picks at least, a short game adding one other prop at most (step YU: nothing to run), after longer tickets went back to one in seven and each card began saying its chance once (step YT: nothing to run), after the Record page began saying how the rebuilt parlays do, apart (step YS: nothing to run), after the parlays began being built to win: honest chances, the report's own picks, no losing markets (step YR: nothing to run), after a game whose props are still to be bought began saying when, even with a stray prop on file (step YQ: nothing to run), after a game short of two three-leg parlays began filling from any three props at 50% that fit (step YP: nothing to run), after every game's report began showing its parlays section, one with no props yet saying when they come (step YO: nothing to run), after games short of two three-leg parlays began filling with legs down to 50% (step YN: nothing to run), after the first visit was trimmed to 387,722 bytes under its 384 KB budget (step YM: nothing to run), after college basketball players began showing their real positions (step YL: nothing to run), after the Record page began saying the Most Likely record once (step YK: nothing to run), after the parlay record began counting one set a game, the one each report carried at its start (step YJ: nothing to run), after a league's final standings table began staying up through its offseason (step YI: nothing to run), after three-leg parlays came back on every game report, two at least and three at most (step YH: nothing to run), after the sixteenth walk was put right: the race's counts, the alerts' watch line, every league in the strategy lab and hockey on the prediction desk (step YG: nothing to run), after hockey's opening week went back to its own season and the goalie starts started marking themselves (step YF: nothing to run), after the fifteenth walk was put right and the hockey starts got a repair (step YE: 00p, two commands), after the fourteenth walk was put right (step YD: nothing to run), after the thirteenth walk was put right (step YC: nothing to run), after the eleventh walk was put right and the basketball history's preseason got a way out (step YB: 00o, two commands), after basketball's Under pressure started reading the board's last prices (step YA: nothing to run), after college basketball started ranking among Division I only (step XZ: nothing to run), after a game's page started saying what it has once (step XY: nothing to run), after the chat's Big plays tab started keeping your place (step XX: nothing to run), after the game chat stopped redrawing itself and showed its faces on a phone (step XW: nothing to run), after the team page started reading its games by key (step XV: nothing to run), after the team page's slow read got named (step XU: nothing to run), after a slow team page started saying so (step XT: nothing to run), after a doubleheader kept its second game's parlays (step XS: nothing to run), after a benched parlay got said benched and a started game stopped building parlays (step XR: nothing to run), after defense got one spelling (step XQ: nothing to run), after no pick says certain (step XP: nothing to run), after hockey's race started playing each game once (step XO: nothing to run), after each count on a page started counting what it says (step XN: nothing to run), after team pages started reading their own games (step XM: nothing to run), after a small school's name started reading once (step XL: nothing to run), after the record's curve started ending on its last day and dates started reading as days (step XK: nothing to run), after the injuries page started speaking each league's words and its headlines stopped carrying sportsbook offers (step XJ: nothing to run), after the seventh walk's findings were put right, the college race's poll among them (step XI: nothing to run), after sentences started naming college basketball in words (step XH: nothing to run), after hockey goalies started being measured on every chance they faced and a locked futures board started saying so (step XG: nothing to run), after the Streak, hockey's Tonight, the paywall, college basketball's Record page and Zeno's page stopped saying things that were not so (step XF: nothing to run), after every page that lists the leagues started listing all eight, and My Bets, the Lab, Line Shopping and the Status page's UFC row stopped saying things that were not so (step XE: nothing to run), after the parlay record's legs by market started counting each bet once (step XD: nothing to run), after a roster move the feed takes back stopped showing as two (step XC: nothing to run), after a college football game filed twice started counting once in the standings (step XB: nothing to run), after the UFC tab started telling a visitor what is locked (step XA: nothing to run), after three pages stopped saying what is not so (step WZ: nothing to run), after a college basketball team started going by its school (step WY: nothing to run), after college and WNBA pace started being said per 40 minutes (step WX: nothing to run), after a finished game's page started saying each thing once (step WW: nothing to run), after every finished game started getting its final (step WV: nothing to run), after a search started naming each thing once (step WU: nothing to run), after quarterback completions and NBA points went on the bench (step WT: nothing to run), after a game's parlays started leading with its two strongest picks (step WS: nothing to run), after a team's page started saying only what is true (step WR: nothing to run), after the Record page started saying each thing once (step WQ: nothing to run), after the player page started saying each thing once (step WP: nothing to run), after an NFL game started being home or away on the cards (step WO: nothing to run), after a league's projections started following its results and a waiting season started saying when it opens (step WN: nothing to run), after a team's page started wearing its club's colours and every colour change started fading (step WM: nothing to run), after a game that ends after its board has moved on started being fact-checked (step WL: nothing to run), after the welcome page started showing the game report and everything else (step WK: nothing to run), after a game with fewer than four parlays started saying why under them (step WJ: nothing to run), after a parlay that took a team to win started being graded on the game (step WI: nothing to run; 00n is optional), after each game's parlays started being made of its report's own picks (step WH: nothing to run; 00n is optional), after the tab bar started staying on the screen's foot as you scroll (step WG: nothing to run), after a college quarterback got a passing chart (step WF: nothing to run), after every fighter's page started getting the fights, the face and the facts (step WE: nothing to run; 00m is optional), after a fighter's face and facts started being kept with the fighter (step WD: nothing to run), after the 2026 MLB season started filling its whole box-score lines by itself (step WC: nothing to run; 00l is now optional), after Ask started reading baseball's whole box-score line (step WB: nothing to run), after a football player's market chips became the roles they play (step WA: nothing to run), after the last game's card started showing what the player did in it (step VZ: nothing to run), after a baseball player's splits started reading as totals and a hitter's by the starter's hand (step VY: nothing to run), after a fighter with no tracked fight got a face and ESPN's facts (step VX: nothing to run), after the player page started drawing the player's charts again and its tables' pinned column went solid (step VW: nothing to run), after the watch card started naming the report's bets a move touches (step VV: nothing to run), after MLB player pages started carrying the whole batting and pitching line (step VU: one command, section 00l), after every fighter got a full page (step VT: nothing to run), after the NFL's three-leg parlays went on paper while they hit under 25% (step VS: nothing to run), after a tapped pick started opening the player's page (step VR: nothing to run), after the game reports started keeping watch on the injury report and the news (step VQ: nothing to run), after a goal started flashing on the live hockey score (step VP: nothing to run), after college basketball's usage chart started naming its season across two years (step VO: nothing to run), after hockey's link preview was given its command (step VK: one command, section 00k), after hockey's open bets started following the live scoreboard and hockey joined the streak game (step VN: nothing to run), after a player's game with no stats started saying so and a season with none played started showing the last one (step VM: nothing to run), after the Lab started replaying hockey and Ask started reading hockey's scores and team names (step VL: nothing to run), after hockey got its own address and a place on every league list (step VK: nothing to run), after How our reports did started naming every college game (step VJ: nothing to run), after the NBA's and the WNBA's nightly stopped storing All-Star and exhibition games and a cleanup was written for the ones stored (step VI: two commands, section 00j), after a one-time WNBA shooting fill was written (step VH: optional, one command, any time; section 00i), after an NFL playoff game started being named by its round on the player page and in the Game Log (step VG: nothing to run), after a WNBA player's page started heading with minutes where it had an empty FG% (step VF: nothing to run), after changing league on a player's page started taking the address back to the list (step VE: nothing to run), after a player's page stopped borrowing a stranger whose one word of name is close (college's Cooper Flagg had drawn TJ Cope's; step VD: nothing to run), after a player's page started keeping solid cards when a phone asks for more contrast (step VC: nothing to run), after the last notes that called you "he" started saying "they" (the privacy page and the what's-new feed stopped calling players "he" too; step VB: nothing to run), after a player's page started wearing the club's colours like the live page (step VA: nothing to run), after the Players search box started giving an example from its own league (step UZ: nothing to run), after a player page with no numbers started saying why on its Overview (step UY: nothing to run), after the player card's chart started colouring an under pick's own wins (step UX: nothing to run), after the code's comments and docs stopped calling you and Zeno "he" (step UW: nothing to run), after the sim lab started shading and counting an under pick's own side (step UV: nothing to run), after the notes the board writes stopped calling every player "he" (the NBA's notes are the WNBA's too; step UU: nothing to run), after the rest of the site stopped calling every player "he" (the start/sit call says SIT where it said BENCH HIM; step UT: nothing to run), after the charts stopped calling every player "he" (a WNBA shot chart said "where he shoots"; step US: nothing to run), after NFL players whose names end in Jr., Sr. or II got their roster photos back (the photo list spells them without the suffix; step UR: nothing to run), after the Players search started listing names, a name opening the player's page, and that page's market card dropping its door to the pick page for Bet it and Ask (step UQ: nothing to run), after a sweep of the live player pages: a roster name opens only that player (Anthony Richardson Sr.'s page had shown Anthony Gould's), a "Jr." in the roster finds the box scores' spelling, and an empty page says why (step UP: nothing to run), after a player with no games stopped showing a near name's (a punter's page drew a safety's tackles; step UO: nothing to run), after a skater with no goal yet stopped having an empty page, hockey pages gained +/- and penalty minutes and basketball pages 3P% and FT% (step UN: nothing to run), after kickers' and defenders' pages started showing their numbers (field goals, extra points, tackles, sacks, interceptions), college kickers' field goals with them, and a punter's or lineman's page saying why it has none (step UM: nothing to run), after the rest of the site's wording stopped calling players "he" (step UL: nothing to run), after the Playoff race page gained the NBA's and the NHL's playoffs as brackets (the NBA's play-in, the NHL's wild cards), off the same simulation as the Futures page, which now plays each league's own format, and the NHL's Futures and Playoff race tabs opened (step UK: nothing to run), after a command run by hand as the site's user started keeping the paywall it cannot read (step UJ: nothing to run), after every league's season outlook started counting the games already played, the NHL's in W-L-OT and points and members-only like the rest (step UI: nothing to run), after the prop cards' scouting notes stopped calling players "he" (step UH: nothing to run), after every league's parlay legs learned a second correction, a shift that can move legs the books agreed with, learned only from legs built the current way, so football's legs are recalibrated by this week's results (step UG: nothing to run), after the teams you follow started lighting up on every bracket, the NFL's race saying first where each stands (step UF: nothing to run), after the game reports stopped calling players "he" and "his" (step UE: nothing to run), after the NBA Cup's knockouts and the College Football Playoff started drawing as the same bracket as the NFL's race (step UD: nothing to run), after Ask Qellys learned to read any game's report, a finished game's fact check and how each of its picks and parlays did, the reports' record and the playoff races (step UC: nothing to run), after the playoff race page started drawing the NFL's and college football's fields as brackets, the AFC and the NFC mirrored across the Super Bowl on a computer and swiping by round on a phone (step UB: nothing to run), after every finished game on How our reports did started showing its report picks and parlays with a check or an X, each parlay's legs marked too, the settled ones free and the list drawn 20 games at a time (step UA: nothing to run), after your own team's colours could dress the whole site: Settings → Team colours is Off, Bar or Whole site, every page then on your team's two colours as a live game's page is on its clubs', with a Whose colours row and a Wear these colours button on every team's page (step TZ: nothing to run), after a player's game log started opening on a band in the club's colours with the player's photo, on the club's colour wash, every game with the other club's logo and a green or red result (step TY: nothing to run), after every page started sitting on a soft gold light from the top of the screen, a player's or a team's page in its club's colour, and a team's header became the player page's band in the club's colours (step TX: nothing to run), after each league's parlay legs started learning how far to pull their chances toward the books', checked on the newest legs before it is used (step TW: nothing to run), after the two-leg parlays' record and the old parlay screen left the Record page, their tickets kept in the journal, and the record export stopped pairing our past picks for them (step TV: nothing to run), after a finished game's page started saying if its report was right, in color: one verdict (mostly right, half right or mostly wrong), a row for each thing it said and each kind of bet, what it got right and wrong by name, and the picks and parlays off the record when the page no longer holds them (step TU: nothing to run), after Ohio State stopped being drawn as Ohio State Newark (two schools share "OSU" in ESPN's teams feed and the later one won), its "espn:194" history set to be re-keyed to OSU and its roster fetched again (step TT: nothing to run), after the player search started reading a player off the player index instead of every line the player ever logged, which cost an NHL, MLB or college basketball search 15 to 25 seconds on the box, stopped waiting for a league's new name list or roster, started listing a college player at the school, and a player's page stopped wearing a namesake's school and position (step TS: nothing to run), after a game parlay started taking a priced prop only when our own pick rules stand behind its number, the cause of football's legs claiming 10 to 30 points more than they hit, with the Record page counting each leg once beside the books' chance and grading each leg on its own line (step TR: nothing to run), after the Parlays page left every league, the game report picks and parlays taking its place (step TQ: nothing to run), after the NFL search stopped listing the play file's short names ("J.Brissett") as second players (step TP: nothing to run), after the player search started answering in well under a second, once the typing pauses, with no near spellings beside the name typed (step TO: nothing to run), after a name typed on the Players page started finding that player even when tonight's board prices a near name (step TN: nothing to run), after college football's player pages read a game filed more than once as one game, and two read-only counts to see why the copies came back (step TM: 00h below), after every player got a full page of their own with ESPN's menus: a header in the club's colours, then Overview (the season's four numbers with their league ranks, the previous game, splits, the last five games, the latest news, tonight's markets), News, Stats, Bio, Splits and Game Log, in every league we keep box scores for (step TL: nothing to run), after every player's page got a game log: his season a line a game, with the result and the score, the league's own columns, the season's totals and averages, in every league we keep box scores for (step TK: nothing to run), after Report Picks opened in three tabs: today's picks game by game (each a card folded to its line, with how a finished game's picks and tickets went), its own Record, and How our reports did (step TJ: nothing to run), after Monday's check-in read the night's refit, the first measured paper holds and college's prop census (steps RX, RO, PL: nothing to run), after the Record page's "The Game Report Picks and Parlays" took the place of Report bets and Parlays for this game: every pick the game reports post, by kind (player props, touchdown or goal-scorer picks, game bets), and their parlays and pairs leg by leg, for every league (step TI: nothing to run), after an open section and your place on the page started outlasting leaving the app: a redraw, a new version's reload or the phone closing the page keeps the sections you opened and your scroll (step TH: nothing to run), after each league's Record page started keeping its game parlays' record: the three-leg parlays and the touchdown or scorer pairs, tickets and legs that hit against the chance we gave them, legs by market, the tickets that missed by a single leg and the newest tickets leg by leg, with one table of every league on All (step TG: nothing to run), after the reports' record went on the free Record page, every graded section of a game report started opening on how its kind of read has done, a finished prop started saying our number beside his, and the Record page started counting how often our number beat the line (step TF: nothing to run), after "How our reports did" started showing how sure each call was and how often it held, band by band, for the call and for our ratings' own pick (step TE: nothing to run), after every finished game's report started checking its own facts: the lines against the final, our ratings' and the simulation's picks, how the game would go, the injury report and who it missed, touchdown chances, a player's minutes beside his grade, and the best calls and biggest misses, with every finished game's check listed on the Report Picks page under "How our reports did" (step TD: nothing to run), after every finished game's graded report started being saved for good, so an old game's page shows it from the team's schedule (step TC: nothing to run), after a finished game started keeping its parlays and picks, and its report started grading every read and every offense against defense call against the box score (step TB: nothing to run), after a started game's report started keeping the picks it made before the game, so every finished game has our picks to grade (step TA: nothing to run), after a finished game's first touchdown and first basket long shots, and its report picks, started showing how they did (step SZ: nothing to run), after every bet and parlay the game reports post got its own Report bets section on the Record page under each sport and its own Report Picks page, game by game (step SY: one optional Caddy command), after the NFL board, the one board without them, started getting its finished games' results (step SX: nothing to run), after each football report's go-to scorer read started saying on a finished game whether he scored (step SW: nothing to run), after the Tonight tab's rows and the Pick of the Day card started saying how a finished game's picks did (step SV: nothing to run), after every finished UFC fight started saying on its card how it ended and whether our bet won, and its fight report whether the call was right (step SU: nothing to run), after a finished game started showing how everything turned out: the final and how our picks, parlays and call did at the top of its page, every pick card’s result with the real number, the report’s picks, read picks, parlay legs, tickets and call marked, and the Parlays page’s tickets, in every league, from the record’s own grades (step ST: nothing to run), after every UFC fight got a written report folded under its card on the UFC tab, laid out like the game reports: who we think wins and why, the fighters side by side, how it ends, weigh-ins and the venue, our bet and what kills it (step SS: nothing to run), after the bar a one-team parlay or touchdown pair has to clear started being set by our own record of how one-team tickets hit against their chance, inside fixed limits, the defaults until 30 of each are graded (step SR: nothing to run), after a touchdown started flashing on the live football score, at the top and in the bar when you scroll, only for one you see happen (step SQ: nothing to run), after every game report’s call started showing our own ratings’ pick beside it, tagged unproven with the measured reason (step SP: nothing to run), after the touchdown rule’s switch to each player’s measured share of his team’s red-zone work was turned on, right after Sunday night’s kickoff, so Monday night’s board is the first to read it (step SG: nothing to run), after every league’s game report started saying who we think wins: the team and its chance, the numbers behind it, and the case for each side from the report’s own data, with an upset flagged when more of it points to the underdog (step SO: nothing to run; whether to show our ratings’ own pick beside it is yours), after each game’s parlays and touchdown pairs started taking both sides unless one team’s case is clearly stronger, each one-team ticket saying why (step SN: nothing to run; the 4-point bar is yours to change), after the live football score started showing each team’s timeouts left, three bars a side, up top and in the bar when you scroll (step SM: nothing to run), after the field under the live football score became a 3D field, with the posts standing where a field’s do (step SL: nothing to run), after every play list started putting the newest play on top, inside each football drive too (step SK: nothing to run), after the strip of games on the live page, the scoreboard pictures, the second screen and the game chat stopped showing 0–0 for a game that hasn’t started (step SJ: nothing to run), after the live football page dropped its stadium picture, leaving the strip under the score as its one field (step SI: nothing to run), after the heartbeat started naming each kind of pick on paper (step SH: nothing to run), after the touchdown rule got its switch to each player’s measured share of his team’s red-zone work, on from Sunday night’s kickoff (step SG: nothing to run), after the live game page lost the field in its Last play card and started reading top to bottom: the score, the play right now, your bets, Call it and the chat, then the tabs (step SF: nothing to run), after the basketball and hockey reports started saying each team’s form, its last ten and its record where it plays tonight, and baseball’s from opening day (step SE: nothing to run), after the basketball report’s pace started reading per 48 minutes, as its tape does, with college’s averages said as Division I’s (step SB, corrected: nothing to run), after each pick on the card started saying the main way it loses (step SD: nothing to run), after the hockey reports started saying the lines and the last meeting (step SC: nothing to run), after the basketball reports started saying what the absences change, how the game should go and the last meeting (step SB: nothing to run), after every league’s report started listing breakout candidates and fades the way your research did: the case in numbers, the pick and the main way it loses (step SA: nothing to run), after the red zone started saying each player’s season beside his last six games (step RZ: nothing to run), after your spring MLB and NBA research picks got a grading command for the box (step RY: one read-only command, 00g), after Sunday’s check-in notes on the refit’s round, the learners’ verdicts and the paper holds (steps LX, PQ, RO: nothing to run), after the night’s refit started running a check fixed in its code first and spending the time it has left on the next piece that fits, so the NBA’s rotation and rates checks run tonight (step RX: nothing to run), after the likeliest scorer started saying why in our data — our chance beside his price’s, his touchdowns this season, his carries and targets inside the 20 with his share, and the touchdowns this defense gives up to his position, never “Lions’s” (step RW: nothing to run), after the game report’s red zone started saying the real counts — each player’s carries and targets inside the 20 in his last games from the play-by-play (inside the 5 and the 10 too), a game, his share of his team’s, and about how many against this defense, with the team’s plays this game the same way (step RV: nothing to run), after every live football play started saying who did what — the drive card’s sentence opens on the down and the spot and ends on what changed (“On 3rd & 9 from the DET 44, Jared Goff throws deep right to Jameson Williams for a 56-yard touchdown. Lions 7, Patriots 3.”), the rows read like captions with the foul and the man flagged, where a pass went, the gap a run took and who made the sack, and kickoffs are drawn from the kicking side’s 35 (step RU: nothing to run), after the live football page stopped saying things twice — no drive chart while the game is on, the drive card headed by the last play with the down and the spot left to the field at the top (and now under the clock when you scroll), no second win chance, no second “Ball on” strip, and on a desktop our picks beside the Play-By-Play tab instead of a second list of the plays — and every shotgun snap got its players' names back (ESPN's “(Shotgun)” in front had hidden them) (step RT: nothing to run), after every game parlay and touchdown pair got a Bet it button — the whole ticket on one slip where the book's links carry every leg (FanDuel), leg by leg where they carry one each, and every leg now linked to the books that hold it, and a gate's refusal no longer shown as a reason on a Most Likely card or a parlay leg (step RS: nothing to run), after every league's game report started opening on our picks for the game, built like your research chats' final card — each pick best first with its price, our chance, its fair price and the most to pay, how often he cleared the number, the matchup and role behind it, and how its kind has hit on our board and in your hand-researched picks (catch overs 25 of 30), then the parlay (step RR: nothing to run), after every page a link opens got a Back at its top naming the page it returns to — a player, a team, the search and the rest, back to the same spot on the page and the search's words — and the angles started saying each club right, "the Lions give up" and "The Patriots run on 55% of their red-zone plays", the play-by-play's short names in full (step RQ: nothing to run), after the game reports started opening on the short version alone, every other section folded to its title, with the units drawn as a chart of rank bars (step RP: nothing to run), after the kinds of pick our record says we oversell started going on paper on their own — recorded and graded, not posted, until 30 of them run honest — from today every league's Most Likely picks 15+ points above the books' price (the 76%/36% you said yes to), and the matchup picks started following the board's corrected number (your QC paste's five flags; step RO: nothing to run), after the game reports' numbers were colored green and red: every rank in a sentence (the league's top third green, its bottom third red), what each defense gives up, results, goalie form, rest and the red zone's averages, with the key at the top saying green is good for the team it's about (step RN: nothing to run), after the game page above the report was put in plain words: the money note and its time in ET, where the line opened and which way it moved, and every weather line as a sentence (step RM: nothing to run), after the game reports were made to read at a glance: every player with a read colored wherever he's named, the tables' ranks and the injury words colored, each line's lead-in in bold and one color key at the top (step RL: nothing to run), after the game chat bar was kept at the foot of the screen: the chat lets go of its typing box before closing or redrawing it, and every pinned bar is put back whenever the screen and the page disagree (step RK: nothing to run), after the game reports started coloring each player who gets the ball by his matchup, green for a breakout candidate or a favorable matchup and red for an unfavorable one (step RJ: nothing to run), after your NFL Bet checking method was built into how Most Likely picks are chosen and into the game reports: your avoid rules cap a pick at Worth a look and say which, your touchdown rule on every touchdown pick and pair, your four scripts and each team's touchdown chances in the reports (step RI: nothing to run; 00f's two decisions done), after the Record page's UFC tab started showing UFC's own fight picks and "This week" started following the tab you're on (step RH: nothing to run), after the game reports were rewritten in plain words, the red-zone lines you circled first (step RG: nothing to run), after your NFL Bet checking project was read end to end (step RF: two decisions under 00f), after the picks audit started saying why each priced scorer is no touchdown-pair leg (step RE: re-run 00d's command), after a total moving against the money started being said (step RD: nothing to run), after the picks audit started printing the picks behind each count and judging a kickoff at the board's build (step RC: re-run 00d's command after tonight's boards), after college started grading on ESPN's box score, the play file's rows taking its numbers and a game's box copy going the moment the play file lands (step RB: nothing to run; 00e answered yes), after a lead back stopped reading "avoid" (step RA: nothing to run), after a read's pick started needing our number at 55% and a price that does not argue, the NFL's under 60% held back and said so (step QZ: nothing to run), after 00e's decision came back, because your cleanup run showed box-score copies higher than the play file, which no mid-game copy can be (step QY: one decision under 00e, nothing to run), after every matchup read started getting its pick on its side, an over for a breakout or good matchup and an under for a tough one, whenever our number there is at least even (step QX: nothing to run), after each game's touchdown pairs started being chosen on our research (the matchup, his usage and red-zone work, the breakout and good-matchup reads, the game script) instead of the prices alone (step QW: nothing to run), after tackle, sack and kicking props stopped appearing on any parlay (step QV: nothing to run), after a game's parlays started drawing on the Most Likely rows its seats dropped too, each prop's likeliest number on its ladder (step QU: nothing to run), after the money split and the prediction-market flow feed started reading Polymarket's trade tape off its Data API v2, since v1 has answered 410 Gone from 2 November (step QT: nothing to run), after a game's parlays started drawing on every prop the board prices at a named book, inside the -250 cap, so a game can reach its four tickets (step QS: nothing to run), after college basketball's odds line stopped calling Sunday's games drops (step QR: nothing to run), after the same-night settle stopped filing a box score read mid-game, the cause of Barkate's 75- and 92-yard copies (step QQ: nothing to run; 00e's decision is withdrawn), after a game's parlays started pairing legs that want opposite leads, priced as unrelated, so a back and his team's receiver can share a ticket the way your own reports pair them (step QP: nothing to run), after the heartbeat started saying why the game-line calibration held each fit, so basketball's and hockey's 0.0-second fits read as "no game-line model of its own here" (step QO: nothing to run), after the money split started asking Polymarket's trade tape compressed and naming each venue's refusal (step QN: nothing to run), after the NFL's, MLB's and the NHL's game bets started obeying the record's closures and stopped shelves, as the props always have (step QM: nothing to run), after college basketball started buying player prices first for the games where both sides are ranked or in a power conference, the games the books post props on (step QL: nothing to run), after a college player who left started being read at his new school only, and last season's graduates stopped being placed on their old team's board (step QK: nothing to run), after college games started being filed once and a cleanup was written for the copies already stored (step QJ: item 00e), after college reads stopped counting a player's own team against him and stopped calling a receiver a quarterback (step QI: nothing to run), after a started college game started keeping its pregame line (step QH: nothing to run), after the heartbeat started counting each league's parlays and reports (step QG: nothing to run), after a matchup read started needing as many reasons to lean tough as to lean good, and one more against a featured player, so one stingy defense no longer makes a workhorse like Duke's Nate Sheppard "unfavorable" (step QF: nothing to run), after college's odds line started counting the night's games it does not buy apart from real drops, and the noon pull's result was written under PL (step QE: nothing to run), after the Pick of the Day page started showing each pick's real logo and names — college's leagues their sport's ball instead of a dead "NCAA" image, a college pick its school's logo, "Rice Moneyline" instead of "RICE ML Moneyline", the best bet's face, and no card for a league whose season is over (step QD: nothing to run), after a read-only audit was written of the posted picks against the matchup reads in every league (step QC: item 00d), after an NFL rematch's report started saying what each side's key players did the first time they met that season, and what has changed since — a different quarterback, the players now on a reserve list, the other team's field (step QB: nothing to run), after a player's report card started showing his season game by game and how often it clears the board's numbers (step QA: nothing to run), after every NFL report started opening on its angles — a defence's leaks to the top receiver, the tight end, a running quarterback against its blitz, and the red-zone scorer (step PZ: nothing to run), after the report's facts started being this season's — reserve lists read off the roster, a defender spelled two ways matched, ESPN's stale questionable tags dropped once a club files, this season's charting first (step PY: nothing to run), after every game started getting four three-leg parlays and three touchdown pairs, in its report and on the Parlays page, every one graded on the record (step PX: nothing to run), after every league's matchup read started counting each factor once, never calling a featured player one to avoid, and saying when a tough matchup is still the go-to scorer's (step PW: nothing to run), after the game reports stopped naming a ruled-out player as one to watch and started marking a questionable one, in every sport (step PV: nothing to run), and a read-only check was written for why a college football player's game is listed twice (step PU: item 00c), after every basketball board started saying what the books posted for each game it bought props for (step PT: nothing to run), after the record started being able to ask about a basketball player's minutes and a skater's ice time (step PS: nothing to run), after the record started being able to ask about a basketball or hockey back-to-back (step PR: nothing to run), after college's two seasons of box scores landed (00a: two things left), after the heartbeat started saying what each learner concluded for each league (step PQ: nothing to run), after the basketball and hockey boards started applying the selection haircut their own records learned, and two learners stopped un-correcting claims nothing had corrected (step PP: nothing to run), after Saturday's check read the box (steps OS, LX, OX, PD, PH, PJ and PL: nothing to run), after the NBA's own checks started judging only seasons that have ended, so the rotation rules a few weeks of this season switched off are judged again tonight (step PM: nothing to run), after Polymarket's college pages started answering, asked for a compressed page (step PN: nothing to run), after the title prices command started passing the box's key and the pacer's hold started naming its sooner window (step PO: one command in 00a), after college's board was found pricing no player props (step PL: one read-only command in 00a), after the Lab started drawing again for members (it threw on every visit since 28 August; step PK: nothing to run), after college basketball got its own address (qellysbook.com/cbb; its link preview waits on one Caddy command, step PJ in 00a) and the odds plan started counting its live lane, after college's Parlays page started building two-leg tickets from college's own picks, every one tracked while college is on probation (step PI: nothing to run), after college's cards started carrying the scout's flags measured on college's own five seasons (step PH: nothing to run), after a school below Division I started being named by its abbreviation instead of its "espn:" key on the live cards and game pages (step PG: nothing to run), after the Live tab's Play feed stopped throwing when tapped, college's plays started reading their halves, and the feed started showing faces (step PF: nothing to run), after the eight leagues started sharing one row on every phone, the folded Duo's included (step PE: nothing to run), after the NCAA race started waiting for the whole season's schedule before it plays out (step PD: nothing to run), after a game abroad started reading MET Norway's forecast where the NWS has none, credited on the page (step PC: one read-only command, item 8b), after college basketball got its title futures, the race's own title chances beside the books' prices (step PB: one command, one credit, item 00a), after college basketball got its NCAA tournament race, the NBA Cup's page for college: the field if the season ended today, the bubble, every conference's race and our chances, then the bracket from Selection Sunday (step PA: one read-only command, item 00a), after college started asking Polymarket four ways until one answers (step OZ: nothing to run), after Polymarket started answering college's requests with HTTP 406 and a read-only probe was written to see why (step OY: one read-only command, item 00a), after college's checklist against the NBA was written and Polymarket was asked for college's prices in smaller pages (step OX: nothing to run), after college started reading a player's shooting and his rebounds the NBA's way (step OW: nothing to run), after college basketball got the NBA's shot chart and matchup view on its own court (step OV: nothing to run), after college basketball's numbers were measured on five college seasons and its standings were fixed on the box's first table (step OU: nothing to run), after men's college basketball joined the site with everything the NBA has, and the NBA standings stopped showing last season (step OT: three box commands, item 00a), after the game-line calibration started seeking its closes by market instead of walking every quote its league stored (step OS: nothing to run), after a retractable roof the schedule has not called started being read as closed instead of open air (step OR: nothing to run), after rain and wind started reaching a quarterback's completions and a kicker's points, and a pick's weather line started being marked by its own market (step OQ: nothing to run), after the report started saying why a matchup card reads against the edge it names (step OP: nothing to run), after the board's self-check started counting a report and a matchup card that point opposite ways (step OO: nothing to run), after the report started giving this season's rank beside the two-season blend where they sit far apart, "the Giants' run defense (30th; 13th this season alone)" (step ON: nothing to run), after a stingy defence's rank started being said as the fewest, "the 3rd-fewest" and not "the 30th-most" (step OM: nothing to run), after a running quarterback's legs went on his matchup card (step OL:
nothing to run), after a player's matchup card started saying what the matchup says,
the weather counted and his own share not (step OK: nothing to run), after the game-line
calibration started saying where its time goes
(step OJ: nothing to run) and Thursday's check read the 7am boards, the refit's fourth night
and the slowest learner (steps OI, LX and OG: nothing to run),
after every league started buying its prices at 7am ET on a game day
(step OI: nothing to run), after the NBA started buying its prices at 7am ET (step OH: nothing to run),
after the heartbeat started keeping the last learning pass and the last export
(step OG: nothing to run) and the weekly refit's third night finished the NFL (step LX: nothing to run),
after the settle pass started naming which learner and which half of the
parlay record took its time (step OF: nothing to run), after the NFL usage maps and the join audit started being kept
between builds (step OE: nothing to run), after a college prop whose game is not final yet started waiting
without its team looked up (step OD: nothing to run), after the usage ripple started splitting each season by team once
(step OC: nothing to run), after the matchup scan's charting and tracking tables started
being kept until their files change (step OB: nothing to run), after the matchup scan's usage started coming from the slate's
two seasons (step OA: nothing to run), after a board with nothing to bet stopped reading the bet links
and the slate and the college waits started naming their parts (step NZ: nothing to run),
after the usage ripple started reading the slate's two seasons
(step NY: nothing to run), after the game reports' player form started being kept (step NX:
nothing to run), after the NFL pricing stage's preparation started naming its
parts (step NW: nothing to run), after the game reports started naming their parts (step NV:
nothing to run), after Tuesday's deep refit run was written up (step LX: nothing
to run), after a college box score stopped being written again every five minutes (step
NU: nothing to run), after the fantasy week's season means started being kept (step NT:
nothing to run), after the attention journal started running beside
the NFL and college builds (step NS: nothing to run), after the NFL build's last two unexplained stages started naming
their parts (step NR: nothing to run), after a push started reaching the site within minutes even at
midnight (step NQ: nothing to run), after the NFL slate started reading last season once (step NP: nothing
to run), after the play simulator's read of the game logs started being kept (step
NO: nothing to run), after grading started reading its snapshot rows at half the cost (step
NN: nothing new to run; LQ checks it), after the play simulator started counting its pairs in one step (step
NM: nothing to run), after the play simulator stopped reading college logs it could not use
(step NL: nothing to run), after the readings' journals started saying their seconds apart (step
NK: nothing to run), after the seal step started walking each chain once a cycle (step
NJ: nothing to run), after the play simulator started keeping each team's games between
builds (step NI: nothing to run), after the UFC build started reading only the card's two weeks of line
history (step NH: nothing to run), after college's touchdown board started blending a returner toward last
season as documented (step NG: nothing to run), after two more NBA stages started naming their parts (step NF: nothing
to run), after three more NFL stages started naming their parts (step NE: nothing
to run), after the attention reading started reading only its month and asking
Wikipedia less (step ND: nothing to run), after the UFC step started saying where its time goes
(step NC: nothing to run), after the boards' player stats started being kept between builds of the
same slate (step NB: nothing to run), after the NBA board's four slow reads started being kept until what they
read changes (step NA: nothing to run), after college started reading a finished game's closing lines once
(step MZ: nothing to run), after the prediction-markets build stopped recounting the whole
Polymarket tape every ten minutes (step MY: nothing to run), after the NBA's tuning fit started being kept until a night's box
scores land (step MX: nothing to run), after the play simulator started doing each sum once (step MW:
nothing to run), after college's game-log reads and every board's comps started being
kept until their rows change (step MV: nothing to run), after the prediction-markets build started putting its steps on the
heartbeat (step MU: nothing to run), after the roster files started being rebuilt every half hour
instead of every sweep (step MT: nothing to run), after college's four slow stages started
naming their parts on the heartbeat (step MS: nothing to run), after the first night with the faster dial was read back
(step LX: college's dial fitted three markets and part of a fourth in 19 minutes;
the NFL's was not due; nothing to run), after the bet-slip links stopped normalising the same names
for every row and the private board copy moved to the fast encoder (step MR: nothing
to run), after the history file started counting its own game-log
changes for the kept reads' key (step MQ: nothing to run), after every board's publish started naming its steps on
the heartbeat (step MP: nothing to run), after the kept game-log reads started holding between
builds (a box score written again unchanged is left where it is) and the
heartbeat started saying whether each one was served (step MO: nothing to run),
after the NHL board's player games and every sport's
fantasy season means started being kept until their rows change, and the
write stage started naming its parts (step MN: nothing to run), after a bet
logged in the evening started keeping its
Eastern day in My Bets (step MM: nothing to run), after the NBA and NHL builds started putting their
stage times on the heartbeat (step ML: nothing to run), after the grading
read was measured on the box
(step LV: 82.8 seconds before, 15 to 20 after; nothing to run) and 29 MLB
bets were found still open after the season (step MK: one read-only check,
added to the combined line below), after the college build started reading its
closing lines once for the two weeks of results, and looking for
ESPN-numbered schools at most hourly (step MJ: nothing to run), after the
prop tape started reading only the watched players' prices and each pick's line chart only its own snapshots
(step MI: nothing to run), after the NFL build's prices, pipeline and
tracker stages started printing the seconds of each job inside them
(step MH: nothing to run), after the matchup scan started printing the
seconds of each table it reads, shown on the heartbeat under its own name
(step MG: nothing to run), after each player's last ten games started being
looked up through the index instead of found by walking the history file
(step MF: nothing to run), after the comparisons on every prop card started
counting their similar past games without walking every one (step ME:
nothing to run), after the depth charts started being read once
per file instead of on every NFL build (step MD: nothing to run), after
every board started being written with
the fast JSON encoder, its browser copy made once (step MC: nothing to
run), after the NFL build's pricing and readings
stages started naming their parts on the heartbeat (step MB: nothing to
run), after the first-touchdown board started reading
every team's history in one pass instead of one walk of the table per
team (step MA: nothing to run), after the playoff races (NFL, college, NBA Cup)
started being played out again only when a score, a game left, a rating or
the day has moved (step LZ: nothing to run), after each board build started putting its stage
times on the heartbeat, and a build killed at its limit started keeping
its log (step LY: nothing to run), after the deep refit's recency dial started
computing only the chance it scores, two and a half times as fast, and the
heartbeat started showing where each dial market stands (step LX: nothing
to run), after the box-score pull started asking for a
game by its season, not walking every stored college season per game
(step LW: nothing to run; one read-only check in the combined line), after
grading's read of the odds snapshots
started at the first row it needs, through a day index the file now keeps
(step LV: nothing to run; one read-only check in the combined line), after
the two-leg backtest started pairing only
the days whose picks changed (step LU: nothing to run), after the record
export stopped re-mining the loss
patterns and parsing every past grade each time (step LT: nothing to run),
after a finished game's box score already on file
stopped being written again every pass (step LS: nothing to run), after
every NBA pick started carrying the
market's fair price and every NFL bet its fair close (step LR: nothing to
run; one read-only check in the combined line, and an optional repair of
past NFL bets, your call), after grading started reading the odds snapshots
once, from the recent part (step LQ: nothing to run; one read-only check
in the combined line), after the record export started saying which of
its sections took its time (step LP: nothing to run), after the settle
pass's ingest started
saying which league's pull took its time, and a finished game's box score
started being read half-hourly instead of every pass (step LO: nothing to
run), after the absent-player rule's last
slow read (a teamless college prop's school) started being read once a
pass (step LN: nothing to run), after every college game started
reaching the board, not the first 25 ESPN hands back (step LM: one
read-only check in the run below), after Sunday's NFL picks started
posting on Saturday (the NFL's and college's boards buy tomorrow's slate
the day before; step LL: one read-only check in the run below), after the
Record page's information
test started giving the same numbers in a fifth of the time (step LK:
nothing to run), after every open bet's own lookups
stopped rereading the day (step LJ: nothing to run), after the grading
step's two biggest
reads were cut to the open bets' own lines and days (step LI: nothing to
run), after the settle pass's grading step
started saying which of its parts took the time (step LH: nothing to run),
after the settle pass started reading
each day's stat file once a pass, regrading the last week (the nightly
chores still regrade everything) and writing the record every ten minutes
(its first timed pass: 1,119 seconds; step LG: nothing to run), after the
settle pass started refitting
its learners at most hourly and saying where its time goes on the heartbeat
(it ran 571 seconds every five minutes on a game day; step LF: nothing to
run), after the weather desk's spread got its
fit from the desk's own record (step LE: item 1h, one read-only check, JR2),
after the Lab's NFL replay started reading its closing lines once and
inside its own half hour (step LD: item 1f, nothing to run), after a league
at rest started keeping
its board six hours instead of rebuilding it every sweep (MLB's empty slate
took about three minutes of every one; step LC: nothing to run), after the
refit's four runs in one day
were traced to the two chores lanes writing their whole copies of one state
file over each other (step LB, item 1g: fixed, nothing to run); before that,
2026-11-07 (afternoon), after your catch-up paste: the close
lines are all written (item 1p done: your NFL write had nothing left to
change, the writes went in on 6 November's evening, and the four dry runs
found nothing either), the offsite backup still meets Backblaze's cap (item
0b: the bucket holds 11.1 GB with old versions, the box keeps 5.8 GB; one
setting in Backblaze), and the weekly jobs had been running at the lowest
priority on the box, an eighth of the CPU beside a board build, which is why
every big fitter was cut off at 45 minutes (step LA, item 1g: fixed, nothing
to run, JQ JQ2 JP JP2 tomorrow morning). Before that, 2026-11-07, after
leagues out of season started sitting out
the weekly refit and the Lab's replay (MLB and the WNBA in November; step
KZ, item 1g: nothing to run, JQ and JQ2 after tonight's refit), and after a
weekly job's minutes started ending at its own last line (the refit's "107
minutes" was the restart after it noticing it gone); on 2026-11-06 (night),
after your evening paste (the NFL's close
lines with the copies out: right, A.J. Brown back to his own 64.5, so the
write is next in item 1p; the weather moved to the National Weather
Service, item 9 done), after leagues out of season went grey in the league
row at your word (nothing to run), after your afternoon paste (the notices
and emails right, 18 GB free, the NFL and college close lines written),
after the NFL's write showed two receivers on one man's quotes and that
was fixed (step KX: item 1p, both to run again), after the weather began
moving to the National Weather Service at your word (step KY: item 9),
after the weather feed's terms were
put to you (item 9), after college's own rain got a free
read-only check (step KW: item 1w, parked since), after the weekly refit's round started
finishing what it begins and the Lab and the refit started taking turns on
the box's one CPU (step KV: item 1g, nothing new to run), and after nothing
on this list asks you to pay for anything (you, 6 November; item 0b: the
offsite backup stays inside Backblaze's free 10 GB), after rain and a green
quarterback were measured for
the lead back at your word during Ravens-Jaguars (step KU: item 1v, one
read-only check), after your 6 November catch-up (what it showed and
what changed for it: Start here, below; step KT), and on 2026-11-05 after
NBA player tracking was built for research at your word, a probe, a two-hour fetch into a research database and a held-out
test (steps KR and KS: item 1u), after the Lab opened to free accounts with its
public summary, at your word on the seven pages (step KQ: nothing to run;
its live check is in Start here), after a Start here section put every waiting check in one
run, after the licensed scores feed and its timer were built and
left asleep until you choose to get a key (step KP: item 8, your call), after
your desk's three alerts: the backup now says why its
offsite copy failed (step KO: item 0b, one read-only check after the next
04:00 UTC run), the Lab's run fits its hour (item 1f, nothing to run), and
the refit's alert reads each sport's real last fit (item 1g, nothing to
run), after Rocket Radar's record started following
every call by its own price lookup, counted from 6 November (nothing to
run; the Meme Coins page's record says so), after the weekly refit's walks got faster, its
recency dial started keeping each market it fits, and the NFL and college
fits started learning on the model's raw chance (item 1g, nothing new to
run), after MLB's travel and rest got its first read off
the box, on five seasons of game logs (item 1t: nothing held; the command is
unchanged and now reads 2018 on), after the owner's desk got a Weekly jobs
card, after the Lab's MLB replay started fitting its run
too (item 1f, nothing new to run), after the weekly refit started resuming inside a
sport and the Lab's NFL replay started fitting its run (items 1f and 1g,
nothing new to run), after MLB's travel and rest got a read-only
measurement (step KN: item 1t), after the WNBA's spread was measured on its own
six seasons and set to follow the NBA's switch (step KM: item 1s, one
read-only check), after the owner's desk started listing this file's
commands with a Copy button, after hockey's games started getting the crowd's
price and the WNBA started reading three minutes pieces its own six
seasons measured (step KL: item 1r, one read-only check after an NHL
build), after the NHL model was measured on three seasons
of box scores and back-to-backs started counting on both sides (step KK:
item 1q, one read-only check), after closing lines started coming from the
sportsbooks' number, never an exchange's ladder rung (step KJ: item 1p, a
dry run, then a write), after NBA first basket started reading which
team scores first by tonight's two jumpers (step KI: item 1o, one read-only
check after a night or two), after it started sharing each
team's first basket among tonight's likely five, and a probe asks whether
the box can read the confirmed five (step KH: item 1n, one read-only
command half an hour before a tip), after the NBA board started reading who starts
tonight before the tip (step KG: nothing to run, item 1m shows the box's
own verdict once the weekly refit has run it), and on 2026-11-04 after
the NBA's alternate lines got their own
correction (step KF: nothing to run, item 1l shows it once the weekly refit
has fitted it), every NBA rate started reading past a
player's last twenty games, checked on the box's seasons every week by
itself (step KD: nothing to run, item 1k), the NBA's three waiting checks started
running themselves in the weekly refit (step KC: items 1j and 1k need
nothing from you now), the NBA's graded record started grading the
scout's flags and the NBA build started keeping each game's spread and
total (step KB: nothing to run, item 1k), a deploy learned to wait for the weekly jobs
instead of killing them (step KA: items 1f and 1g), the NBA board learned to read the rotation
(a man's first games back, a role that jumped, a regular's return) and a
scout started naming the spots that still go wrong (step JZ: item 1k), the
NBA lab put points and threes on shot
volume and left a better spread waiting for one check (step JY: item 1j),
NBA Most Likely came back on the page and
the plan started saying where the month's credits went (step JW: item
00), and Long Shots got its faces back (step JX: item 00), and on 2026-11-03 after Most Likely learned by market and side too
(step JV: item 1h2), Caesars got its backup-book test (step JU:
item 1i), the weekly backup zip was fixed and a cleanup
written for after tonight's backup (step JT: item 0), Fliff took the tenth
book's slot (step JS: item 1b), the weather desk was paused while a
read-only check finds why its calls lost (step JR: item 1h), the models'
weekly refit learned to finish
in pieces and reach the NFL again (step JQ: item 1g), the college board
learned to build through a
busy history file and the college rosters file was cut from 13.3 MB to 5.6
MB (nothing to run for either; item 1f's command shows the board), the Lab
learned to finish in pieces and the
heartbeat started saying why a weekly job or a build failed (step JP: item
1f), the NBA Cup and the College Football Playoff got their brackets (step
JO: item 1e), the standings, rosters, injuries,
weather and races opened to free accounts (nothing to run), today's free
pick started travelling — an alert you turn on, the sign-up and the plans, a
share card (step JN: item 1d) — and the NFL got its playoff race (step JM:
item 1c). On 2 November the
odds feed was cut to ten books (step JL: item 1b) and you ran JK, JJ and JI
(Done, below).
Earlier that day the Owner desk was locked to the accounts you list
(step JK); a failed payment got one day's grace before access pauses, and
Terms §5.7 was rewritten to say so, with the email it needs (step JJ); a
cancelled trial lost its access, one trial per person, a failed charge
started telling the member, and the Owner desk got its account tools (step
JI). Before that, Who's on now became the desk's first card (step JH). Done:

- **JK:** your two accounts are on the Owner desk's list, and nobody else
  opens it (`python3 -m engine.siteowners list` shows who is on it).
- **JJ:** you armed the notices,
  `QB_POLICY_NOTICE 2026-10-29,2026-11-01,2026-11-02`, and restarted the
  site at 21:58 UTC. 29 October's had gone to all 14 accounts with an
  address; 1 and 2 November's had 14 each to go. They send between 10:00
  and 20:00 Eastern, 60 a day at most, so both should finish that evening;
  item 1 checks.
- **JI:** every line as it should be — the Terms dated 2 November, the
  policy's owner-tools and one-trial sections, the Accounts card, the trial
  rule from 2 November 00:00 Eastern, and the failed-charge notice in the
  billing sweep.
- **The trimmed files:** you put in the new Caddy config at 22:05 UTC, and
  the Owner desk's and the notice bar's files are served trimmed. Its
  "Unnecessary header_up" warnings are expected (the Caddyfile says why).

- **The outage:** the weekly backup check filled the disk at 04:32 UTC and
  left its copy behind. You deleted the leftovers, restarted the site
  (back at 11:19 UTC) and fixed Backblaze's cap. The check, the pre-repair
  copies and the low-disk warning are fixed in the code (step JG), and
  item 0 below sees what's left.

- **JD, second run:** JE's same-game rule made things worse (+8.99u over 418
  tickets with it, +12.80u over 511 without), so it's off. What held in both
  runs: same-game pairs lost 9.5% over 213 and two-game pairs made 11.1% over
  298. Every pair that makes sense posts again, but money now rides only on
  two-game parlays; same-game ones are always tracked (step JF). Item 2 runs
  the study once more on the new rule.
- **JD, first run:** Edge parlays made +3.4% over 162, +15.2% since 10-15.
  It read only football's games; fixed for the second run.
- **IZ:** the restated record is on the site. 1,405 staked, 769–636,
  +23.03u, +3.2% ROI, 7,557 tracked.
- **JB:** college's price test can't run yet. Only 8 of 2,087 college picks
  had the market's chance at pick time, so the cap stays off. No setenv.
- **JA study:** the board's team chance beat a coin, the home rate and the
  tip records alone on games it never saw.
- **IX:** showed Duke's lead back at 52% with no receivers anywhere. That's
  fixed (step JC), and item 3 checks it.

## 0000. Start here, 29 November: what is still waiting, in order

Everything below this section is older; this is the short list that still needs you, checked against the live site
on 24 November. Run them top to bottom and paste back what each says it prints. Items 1, 2 and 5 you ran on 29
November; what each printed is kept under it.

**1. Done 29 November: the Record's spread closes (step ADT, section 00s).** The dry run and the write both said 10
rows rewritten (college basketball 1, baseball 8, the NBA 1), after a backup in
`data/backups/pre-repair-spread-closes-20261129-121048`.

**2. Done 29 November: the front door's routing file (step VK, section 00k).** It printed "Valid configuration",
reloaded, and the count printed 1; qellysbook.com/nhl now unfurls as the hockey page.

**3. The offsite backup (steps KT, KO, section 0b), if the desk's Backups card says the offsite copy failed.** Not a
command first: in Backblaze, the bucket's Lifecycle Settings, "Keep only the last version of the file", and leave the
cap at the free 10 GB. Then, after the next 04:00 UTC backup, read-only; its first line should say `'offsite': 'ok'`:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh KO 2>&1 | tee /tmp/ko.txt
```

**4. No longer needed (29 November): why college basketball had no props on Friday 20 November (step AAC, section
00q).** It fed the question of pricing more college games, which the heartbeat's own bill settled on 24 November
(step AEM), and college basketball now buys 8 games a pull (step AER).

**5. Done 29 November: college football's copies of a game, removed again (step AHV, section 00t).** It removed 46,843
rows (this season's share: 31,058 player rows and 402 game rows). Where a box score and the play-by-play file
disagreed (413 times), the play file's row was kept, as decided: the box copies were older or mid-game.

**6. No longer needed (29 November): the older checks never pasted back.** What they read is on the heartbeat now
(the odds bill, the weekly jobs, the chores, college football's copies) or was settled since: the licensed scores
feed you said no to, college football's copies you removed today.

**Not a command: alerts on your phone (section 1).** If the desk's Switches card does not say "On · 1 phone": sign in
to one of your two listed accounts on your phone and turn alerts on (the Alerts page).

**Your decisions, answered 24 November** (step AEM): "Decisions: A, yes more B, we always want every sport posting
props and bets and game reports at all times for every games so we learn and dial in and calibrate and all that shit
too make our picks better. C, like u said not a problem."

- **B:** every college basketball game still to tip now gets a game report (built, step AEM; nothing to run). The
  NFL cap stays and those picks stay posted and graded. The 1 December check still measures week 13.
- **C:** no licensed scores feed.
- **A, done (step AER):** college basketball buys player prices for 8 games a pull instead of 5, each priced at what
  the feed bills (about 10 a game), funded in full every month; college football's Saturday pulls reach more
  games for the same credits (step AEN).
- **A, more college games priced: the cost, worked out.** By the plan's own price table, 10 college basketball games a
  pull instead of 5 is about 6,000 more credits a month and 15 games about 12,100 more; December's plan has about
  1,800 left over after every league's target. So the real question is where the credits come from: another league's
  pulls, or a bigger odds plan. Measured that evening (the heartbeat's `odds_bill`): the feed bills for the markets
  the books have posted, so a college basketball game costs about 9 credits, not 13: 10 games a pull would need about
  11,700 a month, about 2,000 more than the plan holds for it now, not 6,000. Step AEM in WHEN_YOU_ARE_HOME has both
  sets of numbers.

## 000. Start here: every waiting check in one run (7 November)

Tomorrow morning, after the night's refit and Lab (they start after
midnight Eastern), their own logs, the first nights at their full share of
the CPU (step LA). Paste it back:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JQ JQ2 JP JP2 2>&1 | tee /tmp/weekly.txt
```

Everything below that only reads, in one go (a few minutes; it writes
nothing). Paste the whole file back:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JW JT KO JL IQ JM JN JO JP JP2 JQ JQ2 JR JR2 KF KG KI KL IX IU IT JA IP LL LM LR LV LW LQ KP MK 2>&1 | tee /tmp/now.txt
```

The long ones, on a quiet evening (about an hour together; still
read-only): Caesars as a backup sharp book, the NHL lab and the WNBA's
spread on the box's own games:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JU KK KM 2>&1 | tee /tmp/long.txt
```

**Your 7 November catch-up, and what changed for it:**

- **The college box scores (step LW):** of the box-score pull's 43 seconds
  a pass, 39 were one question per finished college game (are its official
  stat lines in?) that walked every stored college season to answer. It
  now asks by the game's season. LW, in the run above, prints the ingest's
  seconds from the heartbeat.
- **Grading's snapshot read starts where it needs to (step LV):** after the
  one-read change (LQ) the read still began 14 days before the first open
  bet's day, 83 of the grade's 90 seconds on Saturday night. A small index
  beside the snapshot file now says where each game day's first row is, and
  the read starts there (less two days for the copy check). The index
  builds itself over the first hour or two; LV, in the run above, prints the
  heartbeat's numbers for it, and LQ checks every close against the whole
  file.
- **Every college game on the board (step LM):** ESPN's college scoreboard
  hands back about 25 games whatever we ask for, so a Saturday showed 25
  (no Michigan and Michigan State), and the playoff race's standings missed
  games all season. A long answer is now filled in from each FBS
  conference's own scoreboard. LM, in the run above, asks for 7 November
  again and shows the board's count.
- **Sunday's NFL picks on Saturday (step LL):** the tonight rule bought a
  league's prices only on a night it played, so Saturday's NFL board showed
  no price on Sunday's games and no picks. The NFL's and college's boards
  now buy tomorrow's slate the day before (tonight's games still first; with
  nothing tonight, two pulls and at most a quarter of the day). LL, in the
  run above, shows the pulls and the board's priced games.
- **The close lines (item 1p): all written, nothing left.** Your NFL write
  changed nothing: 7,486 already right is the evening dry run's 7,075
  plus its 407 rewrites and 4 copies, so the writes had gone in that
  evening (the four journal backups from 20:10 to 20:31 on 6 November).
  College, MLB, the WNBA and the NBA dry runs found nothing to change and
  no copies. A.J. Brown's 64.5 is in.
- **The offsite backup (item 0b):** still `403 storage_cap_exceeded`. The
  bucket holds 11.1 GB counting old versions; the box keeps 5.8 GB. The one
  fix is a setting in Backblaze, free: the bucket's Lifecycle Settings,
  "Keep only the last version of the file". The cap stays at 10 GB.
- **MLB's board, rebuilt every sweep for an empty slate (step LC):** about
  three minutes of every twenty; a league at rest keeps its board six hours
  now, so the refit and the Lab get that CPU too.
- **The refit's four runs in one day (item 1g, step LB):** two chores lanes
  wrote their whole copies of one state file over each other, undoing
  "the refit started today"; each writes only what it changed now.
- **The weekly refit (item 1g, step LA):** every big fitter was cut off at
  its 45 minutes, the NFL's and college's dials, MLB's without one setting
  scored, the NBA's player memory and spread check. Here the NFL's dial
  scores a market in 77 seconds in 46 MB, so it was neither the work nor
  the memory: the weekly jobs ran at niceness 19, an eighth of the CPU
  beside a board build, where every child is meant to run at 10. Fixed;
  they run at 10 now. The "107 minutes" was the site noticing late (the fix
  before this one).
- **The Lab (item 1f):** the NFL's numbers are still from 29 September; last
  night it replayed UFC and MLB. The NFL had run out of hour on 5 November,
  before it had a limit of its own, and a sport that runs out goes to the
  back of the next night's line (step LD). With MLB and the WNBA at rest the
  NFL is the only sport it owes tonight, now at the same full share, and its
  replay reads its closing lines once, inside its own half hour, and starts
  a week only with time left for one. JP2 shows its own log tomorrow.
- **The weather desk (item 1h, step LE):** its spread is now fitted from its
  own record, each logged forecast beside the bracket that won its day.
  JR2, in the run above, prints the fit and saves nothing. Still paused.
- **Everything else read right:** the credits on pace (15% used, 22% of
  the month gone), all ten books answering, the bill at 0.9 of our
  estimate, the races, the free pick, hockey's crowd prices, the opening
  tips (88% agree), the weather desk still paused (its paper calls since
  the pause 30-67), ESPN's scores 5.2 s ahead of BALLDONTLIE's.

**Your 6 November evening paste, and what changed for it:**

- **The NFL's close lines, with the copies out (item 1p):** right; write it.
  407 rewrites at the books' own numbers, 4 `COPIED`, 2 `CLEARED`. A.J.
  Brown's two week-1 closes go from 62.0 back to 64.5, his own books three
  hours before the Wednesday opener he played for New England. I had told
  you his 62.0 would stay; that was backwards. The 62.0 was Amon-Ra St.
  Brown's Sunday quotes, handed to A.J. Brown's prop four days after his
  game, and the check gave them back to St. Brown. Docs, comments and the
  public changelog now tell it the right way round, with a test on the real
  case. The write and the rest of the sports are in item 1p.
- **The weather (item 9):** done. `SWITCH` on 33 of 33 stadiums (within
  2.0°F and 1.6 mph of Open-Meteo at the middle, rain chance level), the
  setting is in, and the heartbeat shows the restart that picked it up.
  KY is out of the run above.

**Your 6 November afternoon paste, and what changed for it:**

- **The notices and emails (JH):** `1`, `1`, `True`, all three notices 14
  told and 0 to go, `1`; both emails read right. Only the phone half of
  item 1 is left.
- **The old history copy, squeezed (item 0):** 18 GB free (63% used, from
  14 GB). Tonight's backup has the room to copy history.db again; JT in the
  run above shows its line.
- **The NFL and college close lines, written (item 1p):** but the NFL's
  dry run had A.J. Brown and Amon-Ra St. Brown, in different games, on the
  same four books at the same four numbers, both closing at 62.0. I told
  you to write if the books sat around 62.0; two players sharing one list
  was the real sign, and I missed it. One player's prices had been copied
  under the other's name in Week 1 (they share a first initial and a
  surname). Fixed (step KX): no close reads a copy, the repairs read the
  day the player played, and a close that was a copy is re-read or
  cleared. Both to run again, dry run first; MLB's and the WNBA's for the
  first time, and the NBA's dry run (item 1p).
- **The weather (item 9):** you said move it to the NWS. One read-only
  check (KY, in the run above), then one setting on its `SWITCH`. KU and
  KW are parked: both read Open-Meteo's history, and the NWS keeps none.

**The weekly refit, read off the heartbeat (step KV, item 1g):** last night
four hour-long jobs (the Lab, the refit, board learning, the bug scan)
started within 70 minutes of each other on the box's one CPU, and each stops
itself on its own clock, so the refit spent its 45 minutes in the NFL's
recency dial and kept nothing; on a machine to itself that takes about five
minutes. The Lab and the refit now take turns, an unfinished round carries
over instead of starting again each Wednesday, and a dial that keeps
nothing in two full runs is set aside. Nothing new to run; JQ in the run
above shows it. The Lab itself published last night: its public summary is
dated 6 November, with MLB, the NFL, college, the NBA and the WNBA on it.
One NFL dial market alone turned out longer than a run on the box; the dial
now keeps each setting as it scores it and resumes (item 1g).

**Rain and a green quarterback, measured (step KU, item 1v), your question
from Thursday night:** rain makes teams run more (their backs' carries
+6.9%, nine seasons of ten), and a back keeps his share, so his carries go
up; his yards do not reliably follow (per carry he gains less in rain most
seasons). The board now raises a back's carries in rain at the forecast's
chance and leaves his rushing yards alone. A third-string quarterback's
team runs 5% more, but on the quarterback's own runs; the lead back's
carries move +1%, so nothing changes there except the card. And rain
games went about 2.2 points a team under the close: KU asks whether the
forecast knew.

**What your 6 November run showed, and what changed for it (step KT):**

- **The NFL and college close-line writes were refused** ("the copy needs
  7.1 GB and 14.3 GB is free"). Every journal repair copied history.db as
  well as the journal, though none of them writes history.db. They copy
  the journal alone now (20 MB), so both writes can run (item 1p). The
  dry run also names the books behind each sampled rewrite, and how far
  the closes move in each market, so you can check a rewrite like A.J.
  Brown's and Amon-Ra St. Brown's (both to 62.0 in week 1) before writing.
- **The disk:** 14 GB free. The NBA write's history copy (6.7 GB) is
  what took it, and it keeps the nightly backup from copying history.db
  (that needs about 17 GB free). One command shrinks it in place (item 0).
- **The offsite copy:** Backblaze refused the upload, `403
  storage_cap_exceeded`. A failed sync deleted nothing, so the bucket
  could never get back under its cap. It now deletes what the box no
  longer keeps before it uploads, and when the cap refuses it says how
  full the bucket is (old versions included) against what the box keeps.
  The cap stays at Backblaze's free 10 GB (item 0b).
- **The deep refit** finished yardage, and the NBA's rates and rules
  checks, then stopped with nine pieces left. The NBA's teammate-out
  check was started on a ten-minute guess with half an hour left and
  cut off every run, and the NBA's own fits waited on it all week (their
  alternate-line correction still reads 17 October, KF). Each piece now
  starts only with its own time left, and one that runs the most a run
  can give without finishing is set aside for the round, so what waits
  on it goes ahead (item 1g).
- **Hockey's crowd prices:** Kalshi's NHL spreads and totals are real (29
  games), and so are the NBA's; both are wired in now (item 1r).
- **NBA player tracking:** stats.nba.com refused the box at once (403).
  Nothing tries again another way; it is parked (item 1u).
- **The latency report** said "no BALLDONTLIE key on this box". Run by
  hand, the shell cannot see the service's settings; the report now reads
  the watcher's own note instead (item 8).
- **The weather desk** stays paused: the day fix is in, and the calls it
  would have made since the pause went 9-27 (won 25%, claimed 49%). Its
  spread was a first guess (item 1h).

**Done 6 November (nothing more to run):** the notices (all three, 14
told, 0 to go: item 1); Long Shots' faces (22 of 22); the Lab's free
version (live); MLB travel and rest (nothing held: item 1t); the parlay
study (the rule holds: item 2); Most Likely by market and side (both
leagues pass at the maker level; the by-market split did not beat it).

One that has its moment: any NBA night, about 30 minutes before the
first tip (item 1n):

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh KH 2>&1 | tee /tmp/kh.txt
```

Nothing left that writes: item 1p's close lines are all written (7 November). Not commands: the Backblaze setting (item 0b) and alerts on your phone (item 1).

**Done 5 November:** item 0's cleanup (20 GB free now), item 1p's NBA
close lines (1,537 re-read at the sportsbooks' number), and item 8's key
(the timer is on; its report is in the run above as KP).

**Your answers, 5 November, kept so nothing is asked twice:**

- The weather (6 November): move it to the National Weather Service (item 9,
  step KY).
- Nothing paid (6 November): no subscriptions, plans or upgrades. Nothing on
  this list asks you to buy anything; the offsite backup stays inside
  Backblaze's free 10 GB and the scores timer on BALLDONTLIE's free plan.
  One free feed has a catch (Open-Meteo's weather: free for non-commercial
  use by its terms), and its free way out is item 9.
- The seven pages a free account could not open: all open (six since 28
  October, the Lab on 5 November with its summary; step KQ).
- NBA player tracking: built for research (item 1u; steps KR and KS).
- The yearly offer and Gift a month (step HJ): not now. Both stay off.
- Phone sign-in through Twilio (step EC): not yet, until the money
  supports it.
- Retire the free-year code: no, it stays.
- SharpAPI's Pro plan for the betting splits (step DK): no.
- The legal items (the postal address in the Privacy Policy, a lawyer's
  read of both pages; docs/LAUNCH.md): not yet.

## 00a. Done: the NCAA race on last season, and the title prices (steps PA, PO)

Done by 15 November. The public race reads last season for 365 schools
(`prior.schools`), and college's Futures page carries the title prices
beside our chances (63 priced). Nothing left to run here. The commands
stay below for the record.

Done on 14 November, with what each showed written under its step in
docs/WHEN_YOU_ARE_HOME.md: the six read-only checks (OT, OY, PA, PC, PJ,
PL), college's Caddy command (qellysbook.com/cbb answers with its own title
now) and the two seasons of college box scores (finished about 15:05 UTC:
6,765 games and 1,911,896 player-log rows new; college now holds 7,138
games, 2,030,000 rows, seasons 2025-2026). College's props were waiting on
that last one (step PL).

Read-only, once the college build has run after it: the NCAA race reading
last season (`last season read for` should name about 360 schools, not 0;
step PA):

```
cd /srv/qellys && sudo -u qellys python3 -c "import json; d=json.load(open('data/built/ncaa_race.json')); t=d['today']; print(d['generated_at'], d['played'], 'played', d['games_left'], 'left', d['sims'], 'seasons; last season read for', d.get('prior')); print('1 seeds:', [r['name'] for r in t['field'] if r.get('seed') == 1]); print('last four in:', [r['name'] for r in t.get('last_four_in', [])]); print('title:', sorted(((round(c['title'], 3), k) for k, c in d['chances'].items()), reverse=True)[:6])"
```

And the national title's prices beside our chances on college's Futures
page, one Odds API credit. The first try printed "No Odds API key": the key
is in the box's settings file, which only root can read, so the command
passes it in now (step PO):

```
cd /srv/qellys && sudo -u qellys env $(sudo grep -E '^ODDS_API_KEY' /etc/qellys/env | xargs) python3 futures_build.py cbb --odds
```

Or the race check through the catch-up:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh PA 2>&1 | tee /tmp/pa.txt
```

## 01o. Once the 29 December speed update is on the box: do safer parlays make money? (it reads, and spends about 1,750 odds credits after asking)

Under each game's parlays the reports show a safer version: the same players at easier numbers, the way the research you
bet the Lions game with asks for less. Played back since mid-November it landed 51 times in 100 where ours landed 36. What
nobody knows is whether it makes money, because the box never kept those easier numbers' prices. The odds feed sells past
prices, so this looks up what FanDuel and DraftKings really charged at the minute each parlay went up, and says how the
safer ones would have done beside ours. It changes no pick and no record. About 1,750 of the month's 100,000 credits for
the NFL: it says the number and waits for a `y` before it spends any, and a second run costs nothing. Paste back what it
prints:

```bash
cd /srv/qellys && sudo -u qellys env $(sudo grep -E '^ODDS_API_KEY' /etc/qellys/env | xargs) nice -n 19 python3 -m engine.saferpast nfl
```

`cfb` in place of `nfl` is about 1,780 credits, `nba` 6,160 and `nhl` 7,760. `--dry-run` at the end says the cost and spends
nothing.

## 01n. From the evening after the 29 December update: basketball's two new readers (all read-only but one line)

Two things basketball's builds can now see and nobody has measured on the box yet.

**Players every sportsbook has taken down.** A regular whose bets all disappear before a game is often about to be ruled
out. The reports say so now, and the box keeps who it was. After a week or so this says how often such a player really sat:

```bash
cd /srv/qellys && nice -n 19 python3 -m engine.hoopsdown
```

**The NBA's starting fives before the tip.** Knowing them was worth 5.5 to 6.0% of the miss on minutes in our own test.
Whether ESPN's page names them early enough is the open question. The first line below WRITES one setting: from then on an
NBA build asks that page once for each game that tips within 75 minutes and keeps what it named. No pick reads it. The
second only reads, best about 30 minutes before a tip and again a week later. `sudo ./deploy/setenv.sh QB_NBA_FIVES off`
stops it.

```bash
cd /srv/qellys && sudo ./deploy/setenv.sh QB_NBA_FIVES look
cd /srv/qellys && nice -n 19 python3 -m engine.nbafives
```

Where every league's season stands today, and the next dates that change who plays (read-only):

```bash
cd /srv/qellys && nice -n 19 python3 -m engine.seasonstage
```

## 01m. The night after the 29 December security push: did the backup keep everything (read-only)

The odds history had outgrown the free disk (11.8 GB, 9.4 GB free), so its nightly copy was skipped. From this push the
parts of it that cannot be fetched again are packed small and kept every night, with the proof of the record and four
small stores. Run it any time after 04:30Z the next day; it changes nothing. The first line is the disk's free room,
the second the packed odds history (good is a date of last night and a few hundred MB at most; "No such file" means it
did not run). The rest is step KO: `'offsite': 'ok'` means last night's copies also left the box, and `'failed'` says
why. Without that every copy sits on the one disk.

```bash
cd /srv/qellys && df -h / | tail -1 && (sudo ls -lt /var/backups/qellys | grep -m1 history-keep || echo "No such file"); nice -n 19 bash tools/catchup.sh KO
```

## 01l. A few days after 24 December: how the SGPX parlays from later games are doing (read-only), and their off switch

Since 24 December an SGPX parlay leaves the parlay pages when its first game starts, and new ones post from the games
later that day, chosen from the reports' own picks as the day's first ones are. This prints, league by league, the day's first tickets beside the
later ones: how many are settled, won and lost, and the units. It opens the record for reading only. Paste it back.

```bash
cd /srv/qellys && sudo -u qellys python3 -c 'import sqlite3
from collections import defaultdict
from engine import ledger
c = sqlite3.connect("file:%s?mode=ro" % ledger.DEFAULT_DB, uri=True)
n = defaultdict(lambda: [0, 0, 0, 0.0])
for sport, fill, status, units in c.execute("SELECT sport, fill, status, pnl_units FROM parlays WHERE source LIKE ? AND ts >= ?", ("sgpx_day%", "2026-12-24")):
    x = n[sport, "later" if fill == "later" else "first"]
    x[{"won": 1, "lost": 2}.get(status, 0)] += 1; x[3] += units or 0
for (sport, which), x in sorted(n.items()): print("%-5s %-5s won %3d  lost %3d  open or void %3d  %+.2fu" % (sport, which, x[1], x[2], x[0], x[3]))
if not n: print("none on the record yet")'
```

**Only if you want them off, and this one writes:** no new SGPX parlays from later games after this. The ones already
up stay until their first game starts, and the day's first ones post as always. The site restarts once.

```bash
cd /srv/qellys && sudo ./deploy/setenv.sh QB_SGPX_LATER off && sudo systemctl restart qellys
```

To turn them back on: `sudo ./deploy/setenv.sh --unset QB_SGPX_LATER`, then the same restart.

## 01k. Once the 23 December evening push is on the box: the visitors' hours, the names already taken (both read-only), and the web server's new settings (one write)

The first two open the accounts file for reading only and print no email address.

The first prints the last twelve hours the desk keeps, one a line: the hour (UTC), visits, people, accounts that
signed in, new accounts. A line comes every hour even when nobody was counted: if every line says 0 visits while people
are using the site, the counting is off (`QB_ANALYTICS=1` in the box's environment turns it on; the desk's hourly card
says so too). No line at all an hour and a few minutes after the push means the hourly job is not running: tell the chat.

```bash
cd /srv/qellys && sudo -u qellys python3 -c 'import sqlite3, time
from engine import accounts as A
c = sqlite3.connect("file:%s?mode=ro" % A.DB_PATH, uri=True); c.row_factory = sqlite3.Row
for r in c.execute("SELECT * FROM desk_hours ORDER BY hour DESC LIMIT 12"):
    d = dict(r); print(time.strftime("%d %b %H:%MZ", time.gmtime(d["hour"])), {k: d[k] for k in d if k not in ("hour", "since", "until")})'
```

The second lists the names on profiles that the new rules would refuse, because they read like the site or its
support: the username, then the display name. Tell the chat which ones are not yours. It changes none of them, and
whoever has one keeps it.

```bash
cd /srv/qellys && sudo -u qellys python3 -c 'import sqlite3
from engine import accounts as A, socialfeed as F
c = sqlite3.connect("file:%s?mode=ro" % A.DB_PATH, uri=True)
for h, n in c.execute("SELECT handle, display_name FROM feed_profiles"):
    if F._reserved(h) or (n and F._reserved(n)): print(h, "|", n)'
```

**One time, and this one writes:** the web server's settings changed (a missing board answers 404; /record, /nfl and
player links open the page even while the app is busy; the visit log leaves out the headers every reply repeats). A push does not install them. This checks the file first and changes
nothing if the check fails; the site stays up through the reload.

```bash
cd /srv/qellys && sudo caddy validate --config deploy/Caddyfile --adapter caddyfile && sudo cp deploy/Caddyfile /etc/caddy/Caddyfile && sudo systemctl reload caddy
```

## 01j. Any time: why a wallet address will not add, and what one crypto build costs the box (read-only)

The first command lists the answer code of every wallet call in the web server's log, newest last. It prints no
address (the address is posted in the body and never logged), and then the security log's lines for the calls the
explorers failed.
What the codes mean:
- 401: not signed in.
- 402: signed in, but the account is not a member.
- 400: the page did not take the address as Bitcoin, Ethereum-style or Solana.
- 429: too many tries in a minute.
- 503: the explorers' budget was spent; try again in a minute.
- 502: the explorer did not answer. The security log line names the chain and the error.

```bash
sudo sh -c 'cat /var/log/caddy/qellys.log.1 /var/log/caddy/qellys.log 2>/dev/null' | grep '"/api/crypto/wallet' | python3 -c 'import sys,json
for l in sys.stdin:
    try: d=json.loads(l)
    except ValueError: continue
    print(int(d.get("ts",0)), d.get("status"), (d.get("request") or {}).get("method"))' | tail -20
sudo -u qellys grep '"crypto_wallet"' /srv/qellys/data/logs/security.jsonl | tail -10
```

Once the 22 December wallet push is on the box, this third command is the quickest answer: it asks each explorer the
wallets are read from one question about an address everybody knows, and prints which of them answer this box. It
writes nothing.

```bash
cd /srv/qellys && sudo -u qellys python3 -m engine.cryptowallet --check
```

The second times one crypto build and writes nothing to the site (`--check`). It makes one build's usual calls to
CoinGecko and Coinbase, so run it at most once. In the output, "real" is the wall time, and "user" plus "sys" is the
CPU it took from the box. The build runs every 300 seconds, so the CPU seconds divided by 300 is the share of the one
CPU the crypto page keeps using.

```bash
cd /srv/qellys && time sudo -u qellys python3 crypto_build.py --check | tail -3
```

## 01i. Once the 16 December Pick of the Day push is on the box: is every league's pick reaching the record, and the Likely Pick of the Day

Two reads, both read-only, nothing fetched, seconds. Paste back /tmp/01i.txt:

```
cd /srv/qellys && { sudo -u qellys python3 potdcheck.py; sudo -u qellys nice -n 19 python3 homecheck.py shadow; } > /tmp/01i.txt 2>&1; echo "exit $?" >> /tmp/01i.txt; cat /tmp/01i.txt
```

* **potdcheck.py**: one line a league for its journal and one for its card. After this push, a card that says BET should
  read "recorded today" once the league's board has built again before its game. Until this push the journal kept one pick
  a league per UTC date, so after 7 PM Eastern an evening pick for a late game took the next day's place and the next
  day's card pick could not be recorded (on 16 December the NBA journal held 15 December's SAS moneyline in the 16th's
  place, and the card's Pacers moneyline was refused). The new last lines split each league's record by when its picks
  were written: on the game's own day, and after it. The second group is the picks the old lock let in late.
* **homecheck.py shadow**: the audit's shadow book. Its Likely Pick of the Day (S1) is each league's first pick on the
  Most Likely board priced -200 to +120 at FanDuel or DraftKings, one a league a day, on paper. You approved switching
  the Pick of the Day to it on 9 December once its test passes at 120 settled picks (a win rate above its prices, and no
  fewer units than the Pick of the Day on the same days). The heartbeat this afternoon had it at 20 won, 7 lost, 3
  riding; this read says the units, the win rate against the prices, and the same days' Pick of the Day beside it.
* **The switch** (engine/likelypotd, added the same day): on since 18:30Z by your word, every league but the fight
  card. The shadow read ends with "THE LIKELY PICK OF THE DAY AS THE PICK OF THE DAY": that it is on by your switch,
  and the registered test read as description ("waiting: N of 120 settled Likely picks" until there are 120; once
  the Pick of the Day is the Likely pick, the same-days comparison is the pick against itself). The record keeps the
  Likely picks under their own grade, so the Pick of the Day's record shows the two eras apart.

## 01h. Once the 16 December evening push is on the box: the tickets with and without the legs that lost as singles

**DONE, 22 December 2026: the owner ran it. Nothing changes on the tickets; the answer is at the end of
docs/GAME_REPORTS_2026-12-16.md. No need to run it again.**

A game report's picks are its tickets' legs, and two kinds of leg lost as single bets all season. Hockey's
Red-priced picks (the price needs more than our own chance by over 2 points): the report's, 16 November to 15
December, 380 picks at -4.6% a bet, the Green ones 426 at +4.6%. And college football's props other than touchdowns
priced past -180 (-181 to -250): every college book lost on them (the board 670 at -8.2%, the report 192 at -13.2%;
since 3 December college's ticket legs carry no touchdowns). What those legs do to
the tickets the public record cannot say, because it does not list each ticket's legs; the journal on the box does.
This read splits the tickets each hockey, NBA, NFL and college football report carried at its game's start by how many
of each kind of leg they held (none, one, two or more), priced with the Record's own arithmetic: at our take price, at
the legs' own prices multiplied, and after a book's same-game cut at both ends of the band, with the legs' prices
month by month. It ends with hockey's Edge picks on paper, by grade. Read-only (it opens the journal read-only),
nothing fetched, changes no ticket, seconds. If it says "No module named engine.redlegs", the push is not on the box
yet. Paste back /tmp/01h.txt:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 -m engine.redlegs > /tmp/01h.txt 2>&1; echo "exit $?" >> /tmp/01h.txt; cat /tmp/01h.txt
```

What it decides: whether keeping Red-priced legs off hockey's tickets, or legs priced past -180 off college football's
before the bowls, is worth building (switched off, replayed, then put to you), and whether hockey's Edge picks could
join its reports as value picks, as the NFL's and college football's can (docs/GAME_REPORTS_2026-12-16.md).

Corrected before it ran (16 December, 18:10Z). A review found its Red split graded each leg on the journal's final
chance, which in football and the NBA is held to the book's own (so nearly every leg would have read Red) and in
every league carries the record's learned correction. It now grades our own chance, as the cards do, splits by Red in
hockey and the NBA only (football's numbers are tied to the books' prices), and dates the NFL's week-labelled tickets
by their day. If you ran it before the corrected push was on the box, run it again: the command is the same, and its
Red lines now say "our own chance".

## 01g. Once the 16 December push is on the box: the parlay legs at their books' own prices, walked forward

Our game parlays and SGPX count their units at our take price: our fair price for the whole ticket, plus 5%. That
price sits above what a book pays for the same legs. On the record of 15 December the tickets came to +662 units at
the take price, -122 at each leg's own book quote multiplied, and -374 after the smallest cut a book takes for legs
from one game. A ticket pays at a book where its legs do, so this read asks it of the legs. First every leg we graded,
each bet once, beside what its own quote paid as a single, by league, market and side. Then the tickets walked forward
a day at a time, each leg judged only on the legs graded before that day: the tickets whose legs were all beating
their prices against the rest, at the books' prices, against a bar written before it runs (money after the cut, and
more than two standard errors ahead of the rest). Read-only, nothing fetched, changes no ticket, seconds. Paste back
/tmp/01g.txt:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py legsatbook > /tmp/01g.txt 2>&1; echo "exit $?" >> /tmp/01g.txt; cat /tmp/01g.txt
```

16 December (afternoon): run it once the afternoon's push is on the box (commit 6db87e70 or later). From that
push the read says each side twice: after the smallest cut a book takes on legs of one game (4% on two, 12% on three
or more) and after the largest (15% and 30%). Neither cut is measured; they are the two ends of what books are said
to take. It also says how many of each side's tickets took their legs' best prices from more than one book, since
no one book offered those tickets at that price. It ends on three lines:

* **BAR**: the test registered on 15 December, worked out exactly as registered (after the smallest cut, none on
  the SGPX). Its verdict is the read's verdict.
* Said beside it, not the bar: the same test with an SGPX ticket's two legs of one game cut as one game's legs. The
  builder allows two a game, and 69 of the record's 223 newest SGPX tickets held such a pair.
* Said beside it, not the bar: the same test after the largest cut.

The -374 above was worked out before the SGPX pairs were cut; on the record of 16 December the tickets came to
-354.1u after the smallest cut and -866.1u after the largest, both still a few units too kind on the SGPX
(docs/AUDIT_2026-12_CHANGES.md, 16 December, afternoon).

16 December (15:00Z), the same push: the BAR line repeats 15 December's arithmetic bit for bit, so a ticket left with
one leg standing is cut as two legs there, as that day's arithmetic did. The line beside it carries both of 16
December's corrections: an SGPX ticket's legs of one game cut, and a lone leg paid as a single.

## 01f. Once the billing push is on the box (a735daa7 or later): who has paid access, and Stripe's chargeback events

You asked that nobody who stopped paying keeps the paid side. From this push a paid row whose paid-through date is two
days gone with nothing from Stripe since (or with no date or Stripe id to read one from, and nothing from Stripe in
two days) drops to free until Stripe says otherwise; so does a subscription Stripe says it has no record of, one whose
payment collection is paused, and an account with a payment disputed at its bank. A paying member is never dropped by
a late word: the site asks Stripe again at once, at most once a minute an account. This read lists who is in now and
why, the accounts these rules drop and the reason for each, and the free access you have given (codes, your grants,
the comp list) apart. Accounts by number and a masked address. Read-only, nothing fetched, seconds. Paste back
/tmp/01f.txt:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py paidaccess > /tmp/01f.txt 2>&1; echo "exit $?" >> /tmp/01f.txt; cat /tmp/01f.txt
```

Then the ONE-TIME SETUP STEP (it writes to Stripe, not a read): Stripe only sends the events its webhook endpoint is
subscribed to, and ours was made before the two chargeback events were listed. This brings the endpoint's event list
up to date in place; the signing secret and the URL stay as they are. It prints "its events brought up to date (7
subscribed); the signing secret is unchanged":

```
cd /srv/qellys && sudo -u qellys env $(sudo grep -E '^(STRIPE_SECRET_KEY|QB_SITE_URL)=' /etc/qellys/env | xargs) python3 launch.py --stripe-webhook
```

## 01e. Once the 15 December push is on the box: the NBA's threes, our number against the makes

The NBA's count markets were refitted on the narrower curve overnight (15 December), and the board still keeps almost
every threes prop off: on the 8:30 AM ET board the 12-point check skipped 21 of them, our over on average 39.7 points
above the market's (22.2 on the 14th). A curve that narrow puts an over 1.5 at about 54% for a man we make 1.8 threes;
85% takes about 3.0. So the gap is our number for his threes, not the curve. This reads every settled NBA threes pick
in the bet journal, each once: our number beside what he made, overs and unders apart, by how high we put him and
before and after the narrower curve, with what we said beside what hit. Read-only, nothing fetched, seconds. Paste
back /tmp/01e.txt:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py threes > /tmp/01e.txt 2>&1; echo "exit $?" >> /tmp/01e.txt; cat /tmp/01e.txt
```

## 01d. Once the 15 December push is on the box: our NFL picks by the weather they were played in

Every NFL report pick and every leg of a game's parlays and SGPX tickets the record graded, put in the weather its
game was played in: under a roof, fair, windy and dry, rain, harsh rain (with 15 mph or more, or at 40°F or
colder) and snow, read off the schedule's wind and temperature and the game book's kickoff sky in the play-by-play
the box already keeps. Passing and receiving overs (the markets the new guard keeps off harsh games' parlays) are
shown apart from their unders and from everything else, each with its record and what we said; then the tickets
that carried such an over through rain or snow against the rest, and the wet games we had picks in. Read-only,
nothing fetched, seconds. Paste back /tmp/01d.txt:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py wetpicks > /tmp/01d.txt 2>&1; echo "exit $?" >> /tmp/01d.txt; cat /tmp/01d.txt
```

## 01c. Once the 15 December push is on the box: who the football sims seat to throw, against who threw

College football's Sim Games record reads its quarterbacks at about half their real throws: 12.4 attempts a game
simulated against 23.6 real (and completions, yards and carries the same way), over the 23 lines graded so far. The
engine plays a seated starter at his team's full volume, so either the sims seated the wrong man to start or the
volume handed to them was low. This lists every graded college game (and the NFL's beside it, as a control), a side
at a time: who the sims seated to start and as the second passer, what they were handed, each man who really
threw with the sims' number beside his, and each college side's last eight games as the sims read them. Read-only,
seconds. Paste back /tmp/01c.txt:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py qbseats > /tmp/01c.txt 2>&1; echo "exit $?" >> /tmp/01c.txt; cat /tmp/01c.txt
```

## 01b. Once the 15 December push is on the box: college's sit draw replayed on the NBA's graded games

The NBA's sims gave 13.3 minutes a side to men who then sat and left its bench men who played 3.0 minutes short
(the Sim Games record, 14 December). College's sit draw fixed that leak there. Before the NBA draws anything, this
replays the rule on every graded NBA game the box keeps, with what each was really played from (the board's priced
minutes, every other man's own, each man's share of his club's games that morning) against the box scores. It
prints the minutes to men who sat and the bench men's miss, now and under the draw, and FOR or AGAINST by the bar
written before it ran. Read-only, seconds. Paste back /tmp/01b.txt:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py nbasits > /tmp/01b.txt 2>&1; echo "exit $?" >> /tmp/01b.txt; cat /tmp/01b.txt
```

## 01a. Once the 15 December push is on the box (commit a4e7b1c3 or later): the NFL card seats the record moves

The NFL's report cards seat one pick a player, and its tickets and SGPX are built from those picks. To 14 December
none of the 914 graded NFL legs was receiving or rushing yards: a pass catcher's catches took his seat on our chance
alone. Now his seat goes to the pick our record backs (engine/gamereport.record_backed; switch QB_RECORD_SEAT). This
prints, league by league, the record each market and side carries on the one board (settled, hit against what we
said) and every player whose seat it moves, with both chances: in force in the NFL, and what it would move in the
NBA, hockey and college, so a league joins on its own numbers. Read-only, seconds. Paste back /tmp/01a.txt:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py seats > /tmp/01a.txt 2>&1; echo "exit $?" >> /tmp/01a.txt; cat /tmp/01a.txt
```

Later the same night (15 December, 04:00Z): the seat rule is now in force in the NBA and college football too (commit 0d7e2154), so the read prints "in force" for those leagues as well, and hockey and college basketball still read "would move".

## 00z. Once this push is on the box (the heartbeat's commit 0a0486ee or later): the corrected reads, and the four 00w left unpasted (step 1133)

Your 00v to 00y paste was read line by line (docs/AUDIT_2026-12_REPORT.md section 0). Five reads come back here:
`ratings` (H18) and `altitude` now judge against the market's real close, the build tape's last price before the
start, never the game row's placeholder; `crews` reads the tape's closing total and says how many games have a crew
and how many a close; `tickets` (H9, H10) dates each NFL ticket by its calendar day; and `grading` names the game
with no final score that holds each stuck pick. `newslag` (H16) prints its second half under the first: the NBA's
teammate picks posted inside the window after an injury filing, against those after the line moved (the test reads
forward from 10 December; history prints beside it). Then the four in 00w that were not in the paste: `livebar`
(H24's college points), `sits` (the What-if Sim's first number), `mlbrules` (each MLB rule switched off alone) and
`talent` (H25, the recruiting prior). All read-only; one run, a few minutes. Paste back /tmp/00z.txt:

```
cd /srv/qellys && for c in ratings altitude crews tickets grading newslag livebar sits mlbrules talent; do echo "== $c"; sudo -u qellys nice -n 19 python3 homecheck.py $c; echo "exit $?"; done > /tmp/00z.txt 2>&1; cat /tmp/00z.txt
```

## 00y. Any time: why the season's last open MLB picks are still open (step 1114), before you void them

The Record still shows ten MLB picks open from the season, and the settle pass's void lap reads them on every pass.
You said yes to voiding them on 9 December, once their reason is read: a pick that cannot settle should say so, not
sit open. This prints every open bet in every league with the reason the journal gives (ledger.why_open: a game not
yet ingested, a player with no line, a feed that stopped). Paste it back and the void is one line, written for exactly
the picks it names. Read-only, seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py grading > /tmp/grading.txt 2>&1; echo "exit $?"; cat /tmp/grading.txt
```

## 00x. Any time: FTN's charting tested again, this season held out (step 1113)

You approved FTN's charting on 9 December ("the ftn charting we use it's been approved"). It has been read since 28
September (engine/sources/ftn, by way of nflverse, credited "FTN Data via nflverse" where a chart quotes it), and
chartfit.py, its information test, found that none of its nineteen numbers moved a projection held out on 2025. The
one with a steady direction was a passer's play-action rate on his passing yards, +0.005 ± 0.005 AUC, the first to
re-test. This runs the same test with 2023-2025 fitted and this season to date held out. A number ships only if the
held-out gain is two standard errors from zero and up in at least three fit seasons. Nothing on the site changes;
paste it back. Read-only (it reads the cached charting and play-by-play files), a few minutes:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 chartfit.py 2023 2026 > /tmp/chartfit.txt 2>&1; echo "exit $?"; tail -40 /tmp/chartfit.txt
```

## 00w. Any time after this push, and again each week: the one board re-tiered (step 1110, H8)

Every league's model audit (docs/MODEL_AUDIT_<SPORT>.md) found the same thing on the public record: the Most
Likely picks priced above our own chance lose, the rest break even or win. That was read after the fact, so it
is registered as a hypothesis first (H8, docs/AUDIT_2026-12_PLAN.md) and tested on picks from 9 December on.
This prints each tier of the one board as it is and as it would be with every "Priced above our number" pick
one tier down (nothing leaves the list), the test's state, and history's later half beside it. Nothing on the
board changes: the switch is your call once the test reads. Read-only, seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py withinfirst > /tmp/withinfirst.txt 2>&1; echo "exit $?"; cat /tmp/withinfirst.txt
```

And the game reports' tickets (step 1111, H9 and H10, docs/PARLAY_AUDIT_2026-12.md): each Best Parlays tier's hits
against what we said, and the tickets kept at the start against the versions replaced before it, before and since the
lock of 21 November (a posted ticket stays as posted). The public record says the Top tier claims the most and hits
the least (tested on games from 9 December on), and the replaced three-leg versions lost, almost all before the lock
(the read checks the lock holds). Read-only, seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py tickets > /tmp/tickets.txt 2>&1; echo "exit $?"; cat /tmp/tickets.txt
```

And the Smith-Njigba signature and confluence (step 1112, H5 and H6): every settled prop pick whose game's Sim Game
was kept before it, read for whether it followed the sim against the market (the receptions under you named) and for
how many of the projection, the sim and the market agreed with it, each by wins above price. Read-only; a minute or
two (it opens each kept sim once):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py signals > /tmp/signals.txt 2>&1; echo "exit $?"; cat /tmp/signals.txt
```

And our chance blended with the market's fair (step 1113, H14's first half, method 4 of docs/METHODS_2026-12.md): for
each league and market, the weight between our chance and the market's fair price at pick time that predicted the
one board's history best, judged on the picks from 9 December on, with the closing price beside it. It reads whether
the market should pull our number where the two part, the cheapest answer to the priced-above losses. Nothing on the
board changes. Read-only, seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py blend > /tmp/blend.txt 2>&1; echo "exit $?"; cat /tmp/blend.txt
```

And the news lag clock for teammates (step 1114, H16's first half, method 6): after each OUT or DOUBTFUL filing we
saw, how long until each teammate's line moved half a point, per league and market, and how often the market moved
before we saw the news. engine/injurylag already times a player's own line; this times the lines his absence moves.
Read-only, on the results database; a few minutes (one indexed read a teammate a filing):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py newslag > /tmp/newslag.txt 2>&1; echo "exit $?"; cat /tmp/newslag.txt
```

And the sims' own chance at each pick's line (step 1115, H13's first half, method 3): a Sim Game plays each game ten
thousand times, every script in (a blowout, a close game), so its share of games over a player's line is the
script-conditional chance the board's projection doesn't price. This reads it off each kept pre-game sim (its p10,
p50 and p90) for every settled over/under pick, and asks per league whether a stack of it with our chance predicts
better than either alone, for the markets a script moves (rushing, receiving, basketball's minutes-driven stats,
hockey's shots and saves) against the rest. Nothing on the board changes. Read-only; a minute or two (it opens each
kept sim once):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py scripts > /tmp/scripts.txt 2>&1; echo "exit $?"; cat /tmp/scripts.txt
```

And each stat's stabilisation point (step 1116, H11's first half, method 1): after k games of a season, how much
should a player's own average count against his position's? This finds, per league and stat, the number of games K at
which his own average earns half the weight, fitted on earlier seasons, and checks whether the shrunk rate predicts
his next game better than his own average in the seasons the fit never saw, most of all in his first few games.
Read-only, on the results database; a few minutes (one sorted pass a league over its last four seasons):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py shrink > /tmp/shrink.txt 2>&1; echo "exit $?"; cat /tmp/shrink.txt
```

And a small learner on what our chance misses (step 1117, H12's first half, method 2): per league, one regression on
the settled picks' own reads (our chance, the market's fair, how far the projection sits past the line, the posted
price, the side), fitted before 9 December and judged on the picks since. Its coefficients say what our number
misses: a weight on ours under 1 means we are too sure; a weight on the market's above 0 means it carries what we
don't. Nothing on the board changes. Read-only; a few minutes (a fit per league):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py residual > /tmp/residual.txt 2>&1; echo "exit $?"; cat /tmp/residual.txt
```

And which picks the price moves toward before the close (step 1118, H15's first half, method 5): per league, a model
of "the closing price on our side was shorter than the one we took", from what each pick knew when it posted (how far
our chance sat from the market's, the market's own, the hours to the start, the side, the vig we paid), fitted before
9 December and judged after. It prints how well it sorts the moves (AUC) and, for the third it rates likeliest, the
average CLV and wins above price. If it can tell, the next step is timing posts by it (bettiming). Read-only, seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py closes > /tmp/closes.txt 2>&1; echo "exit $?"; cat /tmp/closes.txt
```

And team ratings against the market's game lines (step 1119, H18's first half, method 8): every league's played games
in date order build one rating per team for the margin and one pace for the total, each earned against the opponents
actually played and weighted to the recent games. The question is not whether they predict the score (they will) but
whether they know anything the closing spread and total don't: the market's number plus a share of ours, the share
fitted on earlier seasons, against the market's alone. Read-only, on the results database; a minute or two:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py ratings > /tmp/ratings.txt 2>&1; echo "exit $?"; cat /tmp/ratings.txt
```

And the first data candidate that needs nothing new (step 1120, section 10): do NBA visitors at Denver and Utah score
less than the spread and total say, beyond being on the second night of a back-to-back? The earlier seasons' effect
is judged on the later ones; if the market already prices the altitude, it reads zero and nothing is built. Read-only,
on the results database; seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py altitude > /tmp/altitude.txt 2>&1; echo "exit $?"; cat /tmp/altitude.txt
```

And the referee candidate on what we already keep (step 1121, section 10): refcheck.py found the NFL's referees tell
the closing total nothing (7,340 games). This asks basketball's crews the same, from the officials the ingest keeps
for every final since October against each game's total, crew against crew on the same night so a drift in the
whole league is never credited to a crew. Only a yes would make the morning assignments worth fetching. Read-only, on the results database; seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py crews > /tmp/crews.txt 2>&1; echo "exit $?"; cat /tmp/crews.txt
```

And the Long Shots' claim against what landed (step 1122, H19): the NBA's first-basket picks said 11.2% and landed
5.7% over 261 on the public record. This reads every sport's and market's settled Long Shots, fits one haircut
per pick on the nights before it, and says whether it prices them better beyond noise. Only a hold would put it
in the Long Shots' pricing, shadowed first. Read-only, on the bet journal; seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py longshots > /tmp/longshots.txt 2>&1; echo "exit $?"; cat /tmp/longshots.txt
```

And H20, how a pick loses as a filter (step 1123): every Sim Game now says under each pick the game scripts it
loses in most, and marks a pick whose game's likeliest script is a losing one for it. This reads the graded
sims' marked picks against the rest; it says "not proven yet" until 300 marked picks are graded (games from
9 December on), so run it weekly. Read-only, over the kept sims; seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py losepaths > /tmp/losepaths.txt 2>&1; echo "exit $?"; cat /tmp/losepaths.txt
```

And H21, one-story tickets (step 1124, the audit's 5.7): every sim now also builds, in shadow, a two-leg and a
three-leg ticket whose legs win together in its game's likeliest script, kept with the pre-game sim and graded
beside the posted tickets. This reads them against the posted tickets of their length; "not proven yet" until
150 are graded a length, so weekly. Read-only, over the kept sims; seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py stories > /tmp/stories.txt 2>&1; echo "exit $?"; cat /tmp/stories.txt
```

And H3, the NFL's counts (step 1125): run in the build environment on 2016 to 2026 already (tackles plus assists
better on a negative binomial in all ten judged seasons; receptions in nine). This runs it on the box's own
cached seasons so the two can be compared; read-only, seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py shapes > /tmp/shapes.txt 2>&1; echo "exit $?"; cat /tmp/shapes.txt
```

And the bug scan's two new lines (step 1126, the audit's section 3): every fit store in data/models not rewritten in
35 days, oldest first ("FIT STORES NOT REWRITTEN IN 35 DAYS"), and the sim build's own warnings, which it had never
read (a pregame sim the box could not keep now says so there). Read-only (without --mail it sends nothing), seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 -m engine.bugscan --hours 24 > /tmp/bugscan.txt 2>&1; echo "exit $?"; cat /tmp/bugscan.txt
```

And the boards against themselves (step 1127): the heartbeat's new count read, on the first build after it went live
(12:08 AM ET, 9 December), college basketball 12 picks whose own projection sits on the other side of their line and 5
laid at minus money that our chance puts under even, the NBA 5 props carrying two chances (one bet, two numbers) and 4
under even, the NFL 2 report reads arguing with a pick. This names every one of them, by league. Read-only, seconds:

```
cd /srv/qellys && for lg in cbb nba nfl; do sudo -u qellys nice -n 19 python3 -m engine.contradictions --sport $lg --all; done > /tmp/contradictions.txt 2>&1; echo "exit $?"; cat /tmp/contradictions.txt
```

And whether those picks do worse (step 1128, H23): every settled pick whose own projection sits on the other side of
its line against the rest, by how often each beats its price's break-even, forward from 9 December (the test, at 300
decided crossed picks) and the history by league and category as description. Read-only, seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py crossed > /tmp/crossed.txt 2>&1; echo "exit $?"; cat /tmp/crossed.txt
```

And H24 (step 1129): college basketball's points rows that the Most Likely rank bar refuses and that clear every
other bar, read from the shadow book's gap log forward from 10 December against their prices' break-even, with the
switch's kept verdict. It reads itself on the shadow book's own grade every three hours and, at 150 decided rows with
an interval clear of zero, opens the market on the board from the next build; this only shows where it stands.
Read-only, seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py livebar > /tmp/livebar.txt 2>&1; echo "exit $?"; cat /tmp/livebar.txt
```

And the What-if Sim's first number (step 1130; idea 2, your yes): before a basketball game can be played again without
one of its top three, its line has to move by what the market does when such a man sits, as the NFL's if-he-sits game
moves by the 3 points a quarterback's backup costs. This reads it on the tape: a team's implied points on the first
night one of its top three sits, by his place in the three, against a control and the opponent's move, for the NBA,
college and the WNBA. Read-only, seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py sits > /tmp/sits.txt 2>&1; echo "exit $?"; cat /tmp/sits.txt
```

And MLB's rules, each switched off alone (step 1131; the audit's MLB fix #6, your yes: the off-season job). Every rule
in engine/mlb/rules.py has a name and a switch now, and this replays the second half of 2026 at the real book lines
the box harvested, one unit a pick, the rules as written beside each one set aside: what each rule refused and what
those picks would have done. Nothing switches itself; a rule that costs money is turned off by name
(QB_MLB_RULES_OFF="edge,juice", in the service's environment). Read-only, a few minutes (one walk a market):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py mlbrules > /tmp/mlbrules.txt 2>&1; echo "exit $?"; cat /tmp/mlbrules.txt
```

And college football's recruiting prior, held out (step 1132, H25; section 10's candidate, your yes, written now
rather than next September). Before every date of 2022 to 2025's first four weeks it rebuilds the ratings from the
games before it, as the build does, and projects each game's margin three ways: without the prior, with it as the
build blends it, and with it as talent.py specifies. The build's weight counts a rating's games, and a September
rating is pooled with last season's, so as built it carries its 5% floor from week one; as specified it carries a
quarter at the start. Each arm earns its place only with its error below the ratings' alone, the interval clear of
zero, and no season worse. It uses the box's CollegeFootballData key, as the build does, and its cache. Nothing
changes on the site; any change is your call next September. Read-only, a few minutes:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py talent > /tmp/talent.txt 2>&1; echo "exit $?"; cat /tmp/talent.txt
```

## 00v. Once this push is on the box: the audit's scoreboard, shadow book, gap test and ranks (steps 1106-1109)

The December audit (docs/QELLYS_FULL_AUDIT_PROMPT.md section 1) starts from one table, and nothing is tuned before
it is read. Read-only, about a minute, and long: every league, three windows (7 days, 30 days, the record) and every
product. Paste back the whole file.

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py scoreboard > /tmp/scoreboard.txt 2>&1; echo "exit $?"; wc -l /tmp/scoreboard.txt; cat /tmp/scoreboard.txt
```

Each product line reads hit, we said, the market's fair chance at pick time and WAP (hit less fair, the brief's wins
above price) with its 95% interval, the posted price's break-even and +BE (hit less break-even, which is what the
Record's "the price said" is: a hit rate equal to it is about break-even, one equal to fair loses the vig), units,
ROI and CLV, then the same by price band. Each kind of ticket reads its hits, its legs, what independent legs would
have hit, the joint we claimed, and its units split between a book's quote and our take price (not money).

Then the shadow book (step 1107): the Likely Pick of the Day replayed on the journal's Most Likely history, beside
the Pick of the Day, which is what section 6 reads first. Its other two parts (the gap log and the Likely Pick of the
Day going forward, engine/shadowbook) fill from this push on; run it again in a week for those. Read-only, seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py shadow > /tmp/shadow.txt 2>&1; echo "exit $?"; cat /tmp/shadow.txt
```

And the gap test on the history (step 1108, section 4.6): the Most Likely picks by our chance less the market's fair,
in the brief's four buckets, by the market's measured AUC and by market, each league held out by date (the earlier
half picks what looks like a lever, the later half judges it). Read-only, seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py gaptest > /tmp/gaptest.txt 2>&1; echo "exit $?"; cat /tmp/gaptest.txt
```

And which markets the Most Likely board will not rank, and why (step 1109, section 4.7): every market each league's
board would rank, with this box's measured ranking AUC and its pairs, or "never measured here", beside tonight's
funnel for it. The census now says "this market ranks under the bar" where a market was measured and failed, and
keeps "no measured ranking for this market yet" for one never measured. Read-only, seconds:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py ranks > /tmp/ranks.txt 2>&1; echo "exit $?"; cat /tmp/ranks.txt
```

## 00u. Optional, any time: the pass-rate read against our real picks (step AIS)

The game reports' pass-or-run read (how often each team throws in this game) passed every test on the play-by-play,
and on top of a player's own form, what the defense allows the position and the line it made completions and wide
receivers' catches closer in every season 2022-2025. The last team-tendency layer looked good the same way and made
the live picks worse (engine/teamcontext: MAE 23.09 to 23.28, ROI +13.5% to +1.0% over 2,626 props), so before this
one prices anything it has to beat today's model over 2025's real props, week by week from the weeks before each.
These two runs replay 2025 weeks 4 to 17 with the closing lines we harvested: the first as the picks are priced
today, the second with the read on completions and wide receivers' catches. Each takes about half an hour on the box
and writes nothing; paste back the last 40 lines of each.

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 backtest.py 2025 --weeks 4-17 --real-lines \
    > /tmp/bt_base.txt 2>&1
cd /srv/qellys && sudo -u qellys nice -n 19 python3 backtest.py 2025 --weeks 4-17 --real-lines \
    --team-context --context-mode read > /tmp/bt_read.txt 2>&1
tail -40 /tmp/bt_base.txt; tail -40 /tmp/bt_read.txt
```

If the read is better on the book-priced props for those two markets (error and return), I switch it on for the live
board and say what moved; if not, it stays in the reports only.

## 00t. Once this push is on the box: college football's copies of a game, removed again (step AHV)

The 14 November cleanup (00e) removed 130,078 copies. The nightly count found 25,028 back on 25 November, and the
biggest kind, 17,401 rows, was a night game filed on two days under the same ESPN number: A'Marion Peterson's UTSA at
Texas on 19 and 20 September. The cause: one of our two college schedule feeds dated a game by its UTC day, so a
Saturday night kickoff landed on Sunday. That was the only row that named the game's ESPN number, which the nightly
play file joins its stat lines through, so every night game was filed again under Sunday, beside the Saturday rows the
cleanup kept. Fixed in this push: that feed now dates a game on its Eastern day, the join takes the game's earliest
day, and the box-score backfill reads each game once. The cleanup also learned one game filed with one school under
another code (BUF and BUFF): 1,300 rows on 25 November. It still leaves two rows for one name on the two teams of a
game, or on two different teams, because those can be two different players.

The same push fixes a bigger fault in how the play file is read. The feed files some plays (a sack, a pass broken
up, an interception, some plain incompletions) under the defending school, and that row names the other side's
quarterback and receiver. We read those plays as the defence's, and since a stat row's key holds no school, the
phantom line and the real one wrote the same row, and whichever came last stood. Measured on the feed's own files
with our parser, the table kept 8,165 of 2026's 9,271 college touchdowns and 61,923 of its 87,963 pass attempts.
A'Marion Peterson's three touchdowns against South Florida were stored as 0. 2025 lost 280 of 6,370 touchdowns, 2023
225 of 8,876. A play now counts for the school its players are on, by the season's roster. Nothing to run for that: the
next nightly pull rewrites this season's rows, and the nightly reads the four seasons before it again, one a night
and the newest first (2025 first, 2022 on the fourth night). The heartbeat's `cfb_copies.reread` says which are done.

Run these once the heartbeat's commit is at or after this push. The first only counts and writes nothing; paste back
what it prints. For 2026 the row counts by kind should come close to the nightly count's (18,711 under the same two
teams, 1,300 with one side under another code). The second removes them. The official row stays.

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 -m engine.cfbdedupe
cd /srv/qellys && sudo -u qellys nice -n 19 python3 -m engine.cfbdedupe --apply
```

The heartbeat's `cfb_copies` shows the result the next morning. `since` counts the copies of games played since 14
November, which can only have been filed since. It should read close to nothing.

## 00s. Any time: the Record's spread closes read again (step ADT)

Every board but the NFL's stored a road favourite's line on the wrong side of zero, and each settled spread bet on
such a game banked its close there: the Record showed baseball's run lines at an average closing-line value of +2.0
runs and the NBA's picks of the day at −6.0 points. The stored lines are mended on the first board build after this
deploy; the closes already banked are read again here, by the settle's own function, and only a close that differs
is rewritten. The first line is a dry run (paste back what it prints); the second writes, after the usual backup.
The Record picks it up on its next export.

```
cd /srv/qellys && sudo -u qellys python3 launch.py --repair-spread-closes
cd /srv/qellys && sudo -u qellys python3 launch.py --repair-spread-closes --apply
```

## 00r. Optional, today before 8 PM ET: Kirk Cousins's Vikings years on tonight's report (step ACJ)

The quarterback history the box reads for a new starter now keeps each one's games club by club (step ACJ), and the
nightly run rebuilds it once tonight (it was only rebuilt on Wednesdays). Tonight Kirk Cousins starts for the
Vikings in Kyler Murray's place. To have his Vikings starts on tonight's report before the 8:20 PM ET kickoff,
instead of from Monday's builds, run this on the box. It reads every season of play-by-play the box keeps, niced
below the site, so give it a while; the next NFL build reads what it writes. Nothing to paste back.

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 -m engine.qblean
```

## 00q. Any time: why college basketball had no props on Friday (step AAC)

College basketball posted no pick and no parlay on Friday 20 November. Its public board says why as far as it can:
the five games it bought were pulled at 2:30pm Eastern, eight or nine books answered for each, and none had a
standard player market up, only the alternate ladders ("15+ points"). A prop needs a standard over/under line to be
priced, so all 1,090 props it built had no real price. No later pull landed: the builds at 6:55pm and 7:06pm still
read the 2:30pm prices, with tips at 7:30 and 8:00. Two things only the box can say, and this prints both (read-
only, seconds; paste it back): the pacer's college decisions over the last day, which says whether the 6pm pull was
held and why; and, for each of the last eight cached college pulls, every player market with its count of over
prices, under prices and books, which says whether those ladders are quoted one way only:

```
cd /srv/qellys && sudo -u qellys python3 -c "
import glob, json, os, time
from engine import oddsbudget as ob
for r in ob.decisions(since=time.time() - 30 * 3600, lane='cbb')[-25:]: print(r['iso'], 'bought' if r['ok'] else 'held', r.get('credits'), r['reason'][:170])
for f in sorted(glob.glob('data/cache/odds_event_cbb_*.json'), key=os.path.getmtime)[-8:]:
    d = json.load(open(f)); n = {}
    for b in d.get('bookmakers') or []:
        for m in b.get('markets') or []:
            if str(m.get('key') or '').startswith('player_'):
                c = n.setdefault(m['key'], [0, 0, set()]); c[2].add(b.get('key'))
                for o in m.get('outcomes') or []: c[0 if str(o.get('name')).lower() == 'over' else 1] += 1
    print(time.strftime('%m-%d %H:%M', time.localtime(os.path.getmtime(f))), d.get('away_team'), '@', d.get('home_team'), {k: (v[0], v[1], len(v[2])) for k, v in sorted(n.items())})
"
```

## 00p. Optional, only to look: the hockey starts the box scores left out (step YE; the night does it since YF)

Seconds each, on the box alone (no network). In many of this season's stored NHL games neither of a side's goalies
carries the box score's starter flag: Connor Hellebuyck's page reads GS 0 beside seven games, Andrei Vasilevskiy's
351 saves six starts. The goalie model counts those flags to name each club's probable starter and backup, so with
starts missing it reads an older run of them (for a goalie who changed clubs, another club's). The first lists each
game side with no starter named and the goalie it would mark, the one longest in net, and writes nothing; paste back
its summary line. The second marks them. The box reader names a starter the same way from now on, and since
step YF the night marks this season's itself before it reads the owed days, so after the next nightly the first
prints 0 game sides; nothing here needs running:

```
cd /srv/qellys && sudo -u qellys python3 -m engine.nhlstarts --season 2026
```

```
cd /srv/qellys && sudo -u qellys python3 -m engine.nhlstarts --season 2026 --apply
```

## 00o. Any time: the preseason games out of the basketball history (step YB)

The first a few minutes (it reads ESPN's scoreboard for each stored season's first weeks), the second seconds. Every
NBA season stored before 24 September holds its preseason (four or five games a club; the Cavaliers' 2025–26 row read
61-43 over 104 games), and so does the WNBA's 2026 season: starters on half minutes in every season average, form
window, hit rate and learner. The first lists them by the scoreboard's own season type and writes nothing; paste
back its summary lines. The second moves them to the preseason tables (kept, out of every reader's way):

```
cd /srv/qellys && sudo -u qellys python3 -m engine.hoopspreseason
```

```
cd /srv/qellys && sudo -u qellys python3 -m engine.hoopspreseason --apply
```

## 00n. Optional, after tomorrow's nightly: the game parlays still waiting (steps WH, WI)

Read-only, seconds. Each game's parlays are now made of its report's own picks. A ticket's leg with no row of its
own grades from the same bet settled in our other pick lists (a team to win from the final score, a prop on its own
line from the player's real number), and voids only when nothing holds it, once the rest of the ticket has graded.
This lists every game parlay still open two days after its game and what each leg waits on ("open": its row has
not graded; "no row": nothing to grade it from), with a count of each at the end. After the nightly it should be a
short list or none. Paste back the last line, or the whole list if it is short:

```
cd /srv/qellys && sudo -u qellys python3 -m engine.parlayledger waiting
```

## 00m. Optional, any time: every fighter's page gets the fights, the face and the facts at once (step WE)

Nothing needs running: the nightly chores now read every fighter with a
dossier by themselves, the deepest records first, about 30 a night (fifteen
minutes at most), so every fighter page has a photo, ESPN's facts (height,
reach, stance) and the fight history within a week or two. This does it at
once instead: about half a minute a fighter the first time (ESPN's free public
pages), so a few hundred fighters is a couple of hours; it prints a line every
ten fighters and can be stopped and run again. It only adds to the fight
history: no dossier and no bet changes. Paste back the last line.

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 -m engine.ufc.history --all
```

## 00l. Optional, any time: the 2026 MLB season's whole box-score lines at once (steps VU, WC)

Nothing needs running: the nightly chores now read the 2026 season's box scores
by themselves, about 200 games a night, newest first, so the MLB pages are whole
within about twelve nights. This does it at once instead: about 25 minutes,
about 2,430 free MLB requests (a box score a game), none of them cached. It adds
only what the history lacks, and nothing the record graded changes. Paste back
the last line. If it names box scores it could not read, the nightly picks those
days up, or run it again.

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 -m engine.mlb.fulllines --season 2026
```

## 00k. Any time: hockey's address gets its own link preview (step VK)

Seconds. qellysbook.com/nhl already opens the NHL board (the app reads the
address itself), but a pasted /nhl link still unfurls as the general site card
until the front door's routing file is reinstalled; the automatic update cannot
do that part, as it has no sudo. It validates first and leaves the running file
alone if the new one does not pass. The same reinstall lets the front door serve
the trimmed copies of the colour fade's two files (step WN) and the Best Parlays
page's two (step AAL); until then the full copies are served and nothing is
missing. The second line should print 1:

```
cd /srv/qellys && sudo caddy validate --config deploy/Caddyfile --adapter caddyfile && sudo cp deploy/Caddyfile /etc/caddy/Caddyfile && sudo systemctl reload caddy
```

```
sudo grep -c ' /nhl ' /etc/caddy/Caddyfile
```

## 00j. Nothing to run now: the All-Star, exhibition and preseason games out of the basketball history (step VI; the night does it since ABV)

The nightly run now takes the stored All-Star and exhibition games out once a week and moves each stored season's preseason out, a few seasons a night, so neither command below is needed. Kept for the record:

Seconds each. Every WNBA All-Star Game since 2023, the NBA's All-Star games
(2025's tournament, 2026's World, Stars and Stripes) and preseason exhibitions
against national teams (Nigeria, Puerto Rico) were stored as games of the season
and counted in players' averages, form and hit rates. The first lists what was stored (writes nothing); paste it back. Then
the second removes them, unless the list names a real club:

```
cd /srv/qellys && sudo -u qellys python3 -m engine.hoopsexhibitions
```

```
cd /srv/qellys && sudo -u qellys python3 -m engine.hoopsexhibitions --apply
```

## 00i. Nothing to run now: the WNBA pages' shooting numbers (step VH; the night does it since ABO)

The nightly run now reads every stored WNBA day filed before the box kept every column (2024 to 2026), forty days a night, so this is no longer needed. Kept for the record:

A few minutes, about 300 free ESPN requests. The 2026 WNBA season was filed before
the box scores kept shots, so WNBA pages have no FG%, 3P% or FT%. This re-reads
each 2026 WNBA game day and adds the missing columns; nothing is removed. Paste back
the last line:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 -c "from engine import db; from engine.sources import espnhoops as h; c = db.connect(); days = [r[0] for r in c.execute(\"SELECT DISTINCT period FROM games WHERE sport='wnba' AND season=2026 ORDER BY period\")]; n = sum(h.ingest_day(c, d, league='wnba').get('player_logs', 0) for d in days); c.commit(); print(len(days), 'days re-read,', n, 'player lines written')"
```

## 00h. Any time: college football's copies of a game are back (step TM)

Read-only, seconds. The first counts college player rows filed more than once
for one game (Arch Manning's Texas at Oklahoma sits there twice, Jeremiah
Smith has 7 same-day copies); the second says whether the college team map
knows Ohio State's (194) and Texas's (251) ESPN numbers. Paste both back:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 -m engine.cfbdedupe --season 2026
```

```
cd /srv/qellys && sudo -u qellys python3 -c "from engine import cfbteams; m = cfbteams.load_ids(); print(len(m), m.get('194'), m.get('251'))"
```

## 00g. Any time: grade your spring MLB and NBA research picks (step RY)

Read-only, a few seconds, once this push is on the box (the heartbeat's commit at or after it). It grades the 39 legs your spring chats named
(31 March to 21 July) against the box's own box scores. Paste back the
whole output, or at least the last line (`SPRING_GRADES ...`):

```
cd /srv/qellys && sudo -u qellys python3 tools/grade_spring_research.py
```

## 00f. Done: the two decisions from your NFL Bet checking project (steps RF, RI)

**Done, 15 November** (step RI), as recommended: the touchdown pairs keep their floor and say whether both scorers are 40% or better, every touchdown pick on the board answers to your touchdown rule, and your slate-log rules decide how high a pick can go while the record measures them. Nothing to run.

1. **Touchdown pairs and your touchdown rule.** Your instructions ask 45%
   for an anytime-TD leg, or 40% with 6% EV. The site's pairs take scorers
   from 25% (NFL) and 30% (college), with the research case behind each.
   Raising the floor to 40% would leave most games without a pair. My
   recommendation: keep the floor, and mark a pair whose two scorers are both
   40% or better. Or raise the floor to 40%.
2. **The slate log's rules from losses.** Receptions are modeled off the
   3-game target average. A reception over outside the top two target
   earners needs 15% of the targets, or 5 a game. QB rush-attempt unders stay
   off main cards. My recommendation: test each on our graded record (the
   hypothesis lab) and adopt only what holds. Or adopt them as written.

## 00e. Done: college's duplicate stat rows are removed (step QJ), and college grades on the box score (step RB)

Two commands; paste both back. The first only counts:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 -m engine.cfbdedupe
```

The second removes them (the official row stays, the copies go):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 -m engine.cfbdedupe --apply
```

Done, 14 November: it removed 130,078 rows. One decision comes with it
(step QY), and I was wrong to withdraw it under QQ. In 2026 your run found
4,406 box-score copies that differ from the play file's row, and some are
higher. A'Marion Peterson: 5 carries in the box against 4 in the play file,
and 51 rushing yards against 43. A copy taken mid-game can't be higher than
the final, so most of these are the two sources counting differently.
(Barkate's 75 and 92 against 144 were a mid-game read, fixed in QQ.)

**Decided, 14 November: yes** (step RB). College grades on ESPN's box score,
the one the books settle on: the play file's rows take the box score's
numbers when it lands, and again after every backfill. Nothing to run.

## 00d. Any time: the posted picks against the matchup reads (step QC)

One read-only command; paste it back. Run it again after tonight's boards
(step RC): it now prints the picks behind each count, and judges a kickoff
at the board's build instead of when you run it. Every league's private board, read
three ways: the self-check's count, every could-struggle read on a key
player with its reasons (go-to scorers first), and every go-to scorer with
no touchdown pick on any board, with why. Each finding becomes a rule
change, never a hand-edited pick:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh QC 2>&1 | tee /tmp/qc.txt
```

## 00c. Any time: why a college football player's game shows twice (step PU)

One read-only command; paste it back. Cooper Barkate's report listed Notre
Dame on both 7 and 8 November — one game stored under two dates, which
inflates his totals and can void a bet. This dumps his stored rows and
sizes it across college football, so the fix lands on the real cause:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh PU 2>&1 | tee /tmp/pu.txt
```

## 00. First, when you're home: NBA Most Likely is back, and where the credits went (step JW)

**NBA Most Likely.** The board had the picks the whole time (92 this
morning, journaled and graded every day: 1,087 settled at 65.7%). The page
hid every one. NBA picks carry no raw model number, the page read that
empty number as 0%, and it hid them as broken. Fixed in the page; nothing
to run. Once the box has this commit, open the NBA page and Most Likely.
If the board ever has picks the page can't show, the empty box now says
so instead of "nothing priced".

**Credits.** Nothing ran away. 100,000 a month is 3,333 a day, and the plan
spends nearly all of it on purpose (left-over credits expire). This month
opened with a college Saturday, an NFL Sunday (the dearest day, about 5,250
for the NFL alone) and a Monday night. About 10,000 by the 4th is on the
plan; its table allowed about 12,500 for those days. Read-only, it prints
the plan with a new "this month so far" line, then every day since the
renewal by sport:

```
cd /srv/qellys && sudo -u qellys python3 -m engine.oddsplan --month
```

Or both checks in one go:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JW 2>&1 | tee /tmp/jw.txt
```

Paste it back. "on its pace ✓" is what to expect; "AHEAD" means the day
lines show where.

**Long Shots faces (step JX).** Every Long Shots card drew initials since it
became first-scorer picks: the first-scorer price list has no photo. Each
build now gives those rows the photo the player's other props carry, or the
sport's stored one. Nothing to run; after the next NBA build this says how
many first-basket rows have a face:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JX 2>&1 | tee /tmp/jx.txt
```

## 0. Any time now: shrink the NBA write's history copy, so the nightly backs up history.db again (steps KT, JT)

**Done 6 November (afternoon):** you squeezed it; `df` read 18 GB free (63%
used). Tonight's backup has the room to copy history.db again; JT in Start
here shows its line in the morning.

**6 November:** 14 GB free (72% used). The NBA close-line write of 5
November copied history.db (6.7 GB) into
`data/backups/pre-repair-close-lines-20261105-222817/` before it wrote
the journal, which it never needed: the repair writes only the journal,
and repairs copy the journal alone from this push (step KT). That copy
is the newest copy of history.db on the box, so it is kept, but it costs
the nightly its room: the nightly copies history.db only with about 17
GB free (the raw copy, its gzip, and 15% of the disk left after), so it
has skipped history.db every night (`SKIPPED: data/history.db is ...`).
This squeezes the copy in place to about 1.7 GB, a few minutes; the
next night's log should say `backed up: data/history.db`, and the
squeezed copy clears itself a week after two newer repair copies exist
(the NFL's and college's writes, item 1p):

```
sudo -u qellys nice -n 19 gzip -1 /srv/qellys/data/backups/pre-repair-close-lines-20261105-222817/history.db
df -h / | tail -1
```

Paste back the `df` line. The next morning, JT (in Start here) shows the
nightly's line.

**Done 5 November:** you ran the cleanup; the disk had 20 GB free (58%
used) until the NBA write's copy.

You fixed Backblaze's cap and lifecycle and deleted the October 15
leftover. Why there's been no weekly zip since 8 October: the 15 October
run was cut off at the chores' one-hour limit while copying history.db,
its leftovers stayed, and the next two runs refused for lack of room
without clearing them. Fixed (step JT): it clears its own leftovers first
and leaves history.db to the nightly backup, which keeps three copies and
sends them offsite. Read-only first; the backup log should end with
`offsite copy updated`:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JT 2>&1 | tee /tmp/jt.txt
```

Then, **only if it says `offsite copy updated`**, the cleanup. These are
copies something newer covers (step JT says what each one is):

```
sudo rm -f /srv/qellys/data/backups/.scratch-*.db
sudo rm -f /srv/qellys/data/backups/pre-repair-closes-20261006-225314/history.db
sudo rm -f /srv/qellys/data/backups/backup_2026-09-20.zip /srv/qellys/data/backups/backup_2026-09-27.zip
df -h / | tail -1
```

Paste back both. Right now the nightly skips history.db because the disk
is too full for its copy; after this, the next night's log should say
`backed up: data/history.db`.

## 0b. The Backblaze cap, then after the next 04:00 UTC backup: does the offsite copy land? (steps KT, KO)

**7 November, your KO:** still `403 storage_cap_exceeded`, and now with
both figures: the bucket holds 11.1 GB, old versions included, and this box
keeps 5.8 GB. So it is the old versions: set the bucket's Lifecycle
Settings to "Keep only the last version of the file" (below), leave the cap
at the free 10 GB, and the box's 5.8 GB fits once they clear, a day or two.
No setting on the box is needed (QB_BACKUP_KEEP_HISTORY is only for a box
figure above about 8 GB).

**6 November, your KO run said why:** `Cannot upload files, storage cap
exceeded ... (403 storage_cap_exceeded)`. Every night since late October
the upload met the cap, and a sync that fails deletes nothing, so the
copies this box had already dropped stayed in the bucket and it never got
back under the cap. From this push the sync deletes those first, at most
250 files a night (`--max-delete`, so an emptied folder here can never
empty the bucket), and when the cap still refuses, the log says how much
the bucket holds, old versions included, against what this box keeps
(about 5 GB by the last listing: three nightly history copies of 1.7 GB
each and the small databases; the log prints the exact figures).

**In Backblaze (not a command), and nothing paid:** under the bucket's
Lifecycle Settings, "Keep only the last version of the file": a file the
sync deletes is only hidden in B2, and it counts against the cap until the
lifecycle rule removes it, a day later. Leave the storage cap at the free
10 GB (Caps & Alerts); the box keeps about 5 GB. If the next KO still says
`'failed'`, its last lines give both figures: a bucket far above the box's
5 GB is old versions the lifecycle rule has not cleared yet (a day or two),
and a box figure above about 8 GB means keeping two history copies instead
of three, never a bigger cap (the nightly reads this from the settings file
since step KV):

```
cd /srv/qellys && sudo ./deploy/setenv.sh QB_BACKUP_KEEP_HISTORY 2
```

Then the read-only check after the next 04:00 UTC run (KO, also in Start
here); its first line should say `'offsite': 'ok'`.

Your desk said at 12:34 on 5 November that last night's backup did not
reach the offsite copy. The copies on the box were made; the upload to
Backblaze failed, and the reason was only in the backup log, where the JT
check never printed it. The backup now keeps the tool's last error line in
its note, the desk's Backups card shows it under **What it said**, and the
alert on your phone quotes it. The 04:00 UTC run after this push is the
first to keep it. Read-only, any time after that run:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh KO 2>&1 | tee /tmp/ko.txt
```

Its first line is the note (`'offsite': 'ok'`, or `'failed'` with its
`'why'`), then the offsite part of the last run's log. Step KO in the
runbook says what each usual reason means (the cap, an expired key, a
missing bucket, a dropped connection) and what to change. Paste it back
either way. Until then item 0's cleanup waits: it needs a night that ends
`offsite copy updated`.

## 1. Alerts on your phone (steps JH, JJ)

**Done 6 November (afternoon):** the check read `1`, `1`, `True`, all three
notices 14 told and 0 to go, and `1`, and both emails read right. Only the
phone half below is left (not a command).

**Done 6 November:** all three notices went out: 29 October's, 1
November's and 2 November's each read 14 told, 0 to go, and the page,
the policy and the trimmed files all checked (`1`, `1`, `True`, `1`).
Only the phone half is left, below; it is not a command.

The notices you armed (JJ, Done above) go out from the push loop between
10:00 and 20:00 Eastern. Who's on now names a member a week after theirs
reached them, and the new Terms §5.7 takes effect for an existing account
30 days after its email. An hour after the restart (or tomorrow after
11:00 Eastern), both 1 and 2 November's should read 14 told, 0 to go:

```
cd /srv/qellys && sudo -u qellys python3 -m engine.policynotice status
```

If both still read 0 told inside those hours, the restart didn't take:
run `sudo systemctl restart qellys` once more.

Not a command: on your phone, sign in to one of your two listed accounts
and turn alerts on (the Alerts page). The Owner desk then pushes
every listed account's phones when the site needs you — a board that hasn't rebuilt on
a day its league plays, grading stopped, the disk filling, a failed update,
odds credits running low — once a day each, held through your quiet hours.
The desk's Switches card says "On · 1 phone" once it's set.

Then the read-only check (`1`, `1`, `True`, the notices' counts, `1`), and
the two emails as a member gets them:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JH 2>&1 | tee /tmp/jh.txt
cd /srv/qellys && sudo -u qellys python3 -m engine.policynotice preview 2026-11-01
cd /srv/qellys && sudo -u qellys python3 -m engine.policynotice preview 2026-11-02
```

## 1b. Tomorrow evening, a day after this push: which books answered, and the bill (steps JS, JL, IQ)

You, 2026-11-02: "cut the books to 10". The feed bills every ten books a
call names as one region, so seventeen made every call cost double. Now
it's DraftKings, FanDuel, BetMGM, Caesars, Fanatics, Hard Rock, BetRivers,
theScore Bet, Fliff and Pinnacle (the sharp reference). Your JL run
showed theScore Bet answers as `espnbet` and its second key never did, so
that slot is Fliff's (you, 2026-11-03: "fliff"; step JS). Nothing to run:
it takes effect when the site restarts with the new code. A day on, this
shows which books answered (Fliff should be among them), and the plan's
"API's own bill" line, which should read about 1.0× now:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JL IQ 2>&1 | tee /tmp/jl.txt
```

## 1c. After the next NFL build: the NFL playoff race (step JM)

The NFL now has a race page (the Playoff race row on its menu). The next
NFL build writes it; this shows the week, the games left, when it was built
and each conference's seven if the season ended today:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JM 2>&1 | tee /tmp/jm.txt
```

## 1d. An hour after this push: today's free pick travels (step JN)

The Pick of the Day page has a switch at the top, "Today's pick, as an
alert" (also in Alerts), off until a reader turns it on: once a day, when
the pick is up, the phone hears the league and the pick's record — never
the pick on a lock screen. The sign-up and the plans now show today's free
pick, and every pick on the page has a Share card button. Nothing to run;
this shows the page has the switch, how many phones asked for the alert
and whether today's went, and today's free pick as the sign-up reads it:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JN 2>&1 | tee /tmp/jn.txt
```

Not a command: turn the switch on on your own phone to see the alert
arrive with tomorrow's pick.

## 1e. After the next NBA build, and again from 7 December: the two brackets (step JO)

The NBA Cup's page now draws the knockout bracket (the bracket if group
play ended today until 27 November), and from selection day, 6 December,
college's race page becomes the playoff bracket. Nothing to run; this
shows the Cup's eight and, once the committee has named them, the twelve:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JO 2>&1 | tee /tmp/jo.txt
```

Before 6 December the college line reads `False [] None` — that's right.

## 1f. The day after tomorrow: the Lab's first pieces, and why (step JP)

**7 November, your JP:** the Lab's NFL numbers are still from 29 September;
last night it replayed UFC and then MLB for most of its hour. The NFL had
gone to the back of the line after running out of hour on 5 November, before
it had a limit of its own (step LD). Three changes since: MLB and the WNBA
are at rest (step KZ), so tonight the NFL is the only sport it owes; the Lab
now runs at the same share of the CPU as a board build instead of an eighth
of it (step LA); and the NFL replay reads its closing lines once, inside its
own 30 minutes, and starts a week only with time left for one (step LD). Its
own log and the day it last started each sport, tomorrow morning (JP2, with
the refit's JQ2):

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JQ JQ2 JP JP2 2>&1 | tee /tmp/weekly.txt
```

**6 November, your JP run:** the run it showed (`'cut_off': True`, 99
minutes, still on the NFL) was 5 November's, which started before the
evening's fix gave the run its 50 minutes. The page still reads 29
September. Tonight's run is the first under the new rules; the JP check
in Start here shows it, and the first line should say `'cut_off': False`
with the sports it published.

**Update, 5 November, evening, the whole run (nothing for you to paste):**
your desk said the Lab's numbers were 37 days old in six sports. MLB and
the NFL had limits of their own; nothing kept the run as a whole inside
its hour, and the NBA and WNBA had no limit at all. The run now has 50
minutes. The first sport always starts; after it, a sport starts only with
six minutes left, and each is handed what is left less five minutes for
its game lines and its publish, never more than its own limit. The NBA and
WNBA stop between markets at the pace the market before took (25 minutes
at most), and a market not reached keeps last week's numbers on the page,
dated. A sport not started is not counted as tried, so it is first in the
next run, and the run's last line names it (`lab: stopped at the run's
time limit (N min left): ... first in the next run`). The check below is
the same: each night now publishes the sports that fit in its hour, and
the rest go first the night after.

**Update, 5 November (read off the public heartbeat, nothing for you to
paste):** last night's run was cut off after 99 minutes, still on its
first sport (`lab: replaying nfl (1 of 6)`), so nothing published again.
The NFL's walk rebuilt a full slate for each of twelve weeks. It now
skips the weeks not played yet, takes the newest weeks first, and stops at
30 minutes with the weeks it reached, so the NFL publishes and the run
moves on. The check below is the same; its first line should stop saying
`'cut_off': True` in `nfl`.

**Wednesday's run was killed by my pushes, not by the hour** (step KA): it
was 85 minutes into MLB, the first sport, when a push restarted the site at
16:59 UTC. MLB goes to the back of tomorrow's line, so the other five
sports go first and publish as they finish. A push no longer stops a job
in progress. Still, MLB alone ran past 85 minutes, so when its turn comes
it will likely be cut off at the hour; the check below says so, and that
is the line to paste.

**Update, 5 November, MLB too (nothing for you to paste):** MLB's replay
walked every stored season for three markets. It now walks the latest
two, starts a market only while the time left covers it at the pace of
the market before, and stops at 30 minutes. A market it didn't reach
keeps last week's numbers on the page, dated, and the run's log names
it (`lab: mlb stopped at the run's time limit: ...`). Each sport's line
now says how long it took (`lab: mlb replayed in N min`).

The Lab's page has been stamped 29 September since then: its run built every
sport and published only at the end, and was cut off each night at the
hour. It now publishes each sport as it finishes, and the heartbeat carries
each weekly job's outcome. Nothing to run; tomorrow's chores start it. This
shows the Lab's outcome, any failing board's note, and each sport's date:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JP 2>&1 | tee /tmp/jp.txt
```

If the first line says `'cut_off': True` with a sport in `last`, that sport
alone outgrows the hour — paste it and I will cut its replay down.

The second line lists any board whose last build failed, and where. It
should be `{}`. From 07:56 on 3 November the college board failed every
build with `database is locked`, waiting to store last week's results. The
holder was the settle pass, which runs every five minutes: once the
official NFL file for Monday night landed, each pass locked the history
file and kept it for minutes. It now lets go before it fetches anything,
a locked write is tried again, and a lock costs the college build only
that refresh (its log says `CFB results not stored this build`). If `cfb`
shows up there again, paste the line.

## 1g. Thursday: the models' weekly refit reaches the NFL (step JQ)

**7 November (afternoon), your catch-up (step LA):** every big fitter was
cut off at its 45 minutes: the NFL's and college's recency dials on 6
November, MLB's on 7 November without one of its 21 settings scored, the
NBA's player memory and its spread check (both set aside for the round).
Here the NFL's dial scores a market in 77 seconds, one replay in 46 MB, so
neither the work nor the memory was the reason. The weekly jobs ran at
niceness 19: every child the site starts is meant to run at 10, level with
the board builds, but the nicing added 10 rather than setting it, and the
weekly jobs are started by the chores process, itself a child at 10. At 19
the kernel gives them a weight of 15 against a build's 110, and the boards'
sweeps run nearly end to end. Fixed: every child runs at 10, so a weekly job
has about four times the CPU it had beside a build, and the server still
goes first. Nothing to run. Tomorrow morning, the night's logs:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JQ JQ2 JP JP2 2>&1 | tee /tmp/weekly.txt
```

Right looks like the dial naming its settings as it scores them (`setting
+0.3 scored — 5 of 21 kept`) and a piece finishing; the Lab's log naming
the NFL replayed.

**7 November (evening), why the refit ran four times that day (step LB):**
your JQ had four pieces each begun as the first of its own run on 7
November, about three hours of fitting where the refit starts once a day.
The daily pass and the settle pass both keep the chores' state file, and
each wrote back the whole copy it had loaded minutes before: a settle pass
spanning the daily pass's "refit started today" put the old file back, and
the next sweep started the refit again. Each lane now writes only what it
changed. Nothing to run; in tomorrow's JQ the pieces dated 8 November should
be one run's worth.

**7 November, read off the heartbeat:** last night's run (from 05:02) went
to the NBA: its recency dial done, its player memory set aside as too long
for a run, its temperatures cut off. The heartbeat gave it 107 minutes, and
the bug scan beside it 38; neither was its own. Each was when the site
noticed the job gone: the refit's after the restart that followed it (the
updater waits for a weekly job, then restarts), the bug scan's a cycle
late. From this push a weekly job ends at its log's last line, so the desk
and the heartbeat show its own time. The NFL is still first in line, and its dial still
carries the 25 August fit for most markets. Two changes since (step KZ): MLB
and the WNBA, their seasons over, are out of the round, so the NFL, college
and the NBA share the nights; and the Lab stops replaying them weekly.
Nothing to run. After tonight's run (about 05:00 UTC), its own log says what
it left out and what it ran:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JQ JQ2 2>&1 | tee /tmp/jq.txt
```

**6 November, evening, read off the heartbeat:** last night the jobs did
take turns (the Lab 00:20 to 01:52, the refit 02:16 to 03:21), and the
refit still gave the NFL's recency dial its 45 minutes and kept nothing.
The dial's small market, passing yards (3,187 predictions), was refitted on
6 November; the three big ones (receiving yards, receptions, rushing yards,
about 26,000 each) still carry their 25 August fit. Each is 21 replays of
the whole history, and one alone outgrew a run: a copy of the logs does a
market in 77 seconds, the box took more than 45 minutes, so something on
the box (most likely its memory) slows it more than 35 times. Now the dial
keeps each of its 21 settings the moment it is scored, and a cut-off run
resumes at the next one, after scoring the default setting again to check
nothing it reads has changed (if anything has, it starts that market
afresh), so the dial it ends on is the one an uninterrupted run would fit.
The refit's log says how many settings each run scored and the clock time
of the last (the `JQ2` block in Start here), which shows how long one takes
on the box. Nothing new to run.

**6 November, afternoon, read off the heartbeat (step KV):** the night's run
ended `nothing done this run ... part-way: nfl (recency dial cut off after
45 min)`. The Lab, the refit, board learning and the bug scan had started
within 70 minutes on the box's one CPU, each on its own 50-minute clock, so
the refit had a fraction of the machine; on a copy of the NFL's 2022-26 logs
the dial fits a market in 77 seconds. And each Wednesday began a new round
whatever the last one owed, so the NFL, whose turn comes about once a week,
lost its progress every week. Now the Lab and the refit take turns (the
second waits for the first, the same day), a round runs to its end before
the next begins, and a dial that keeps nothing in two full runs is set aside
so the NFL's other two fitters still run. Nothing new to run; JQ shows the
round (`carries on`, `stall 1 of 2`, `recency dial set aside`).

**6 November, your JQ run, and the fix (step KT):** 5 November's run took
53 minutes and finished yardage; the round had also finished the NBA's
rates (11 minutes) and rules (30 minutes), the touchdowns and their scale,
and college's touchdowns. Nine pieces were left: `nfl, cfb, nba_vacancy,
nba_spread, nba, mlb, wnba, nfl_props, ladder`. The NBA's teammate-out
check (`nba_vacancy`) replays the same games as the rules but was started
on a ten-minute guess with half an hour left, so it was cut off and owed
again every run, and the NBA's own fits waited on it all week (their
alternate-line correction still reads 17 October in KF). Now:

- each piece starts only with its own time left (its last full run, or
  the most it has already run without finishing), except the first of a
  run, which always starts;
- a piece that runs the most a run can give (45 minutes) and still does
  not finish is set aside for the round: its last result stands, what
  waits on it goes ahead, and the round's last line ends `set aside as
  too long for a run: ...`. A fitter inside a sport is set aside the
  same way, and the sport's other fitters go on.

Nothing new to run. The JQ check in Start here now also prints the
refit's own log (its last 40 lines, the `JQ2` block), which says what
each run did and where its time went.

**Update, 5 November, late (nothing for you to paste):** your desk said
"The deep refit has no finished college football fit on record", and the
same for the NFL, MLB, the NBA and the WNBA. The round's file only knows
the fits finished since the round began on 4 November; the fits before it
are in the models' own files, each stamped with when it was fitted. The
desk now reads those too: a sport's last fit is the older of its recency
dial's newest and its player memory's newest (a run cut off between the
two does not pass for a finished one). So the alert now says how old each
sport's fit really is, `The deep refit has not fitted the NFL in N days`,
and it goes away as the round reaches each sport.

**Update, 5 November, evening:** why the NFL kept running out of time, and
two fixes, with nothing new to run. Replayed here on four NFL seasons, a
market's walk asked the disk about six of the models' settings files on
every game (125,000 asks), and asked whether the temperature curve could
only name one side four times a game, 51 checks each. Each is now asked
once a walk: the same numbers to the last digit on five markets, the
whole recency dial in 257 s here instead of 388, and the walks that price
with the temperatures on (the Lab's, the rank fit's, the board's own) two
to three times faster. The dial also writes each market
the moment it is fitted, so a run that runs out of time keeps what it did
and the next run of the round starts at the next market; the refit's line
says `N market(s) fitted earlier this round, kept`. The NFL's book-line
replay (the round's `nfl_props` piece and the Lab's NFL replay) spent three
quarters of its time reading one 49 MB coverage file again for each
defence; it reads it once a season now, every number the same, two weeks
of games in 6 s here instead of 40. The NFL board's builds read it once too.

The same replay found the NFL and college fits learning on the wrong
number: the walk handed them the chance after it had been shrunk toward
the betting line, while the board applies the correction before that.
Fitted on 2022-24 and judged on 2025, the right way beat the old way on
all four NFL markets, and the old way did worse than no correction at all
on three (`docs/ALL_SPORTS_AUDIT_2026-11-05.md`, NFL and college). Fixed
in the walk; it takes effect as each piece of the round refits: college's
temperatures, and the NFL's and college's recency dial and player memory.
On the replay the dial stopped pinning itself at the edge (rushing yards
+0.8, receiving +0.4, both +1.0 before). Nothing to run; the JQ check
below shows the new fitted dates once the round reaches them.

**Update, 5 November (read off the public heartbeat):** this morning's run
took 68 minutes and finished nothing: `round of 2026-11-04: nothing done
this run; left for the next: nfl, cfb, ...`. A sport's three fitters were
one piece, so a run cut off in the second threw the first one's work
away, and the NFL's three together outgrow a run. Each fitter is now
written down as it ends, the next run starts at the first one not done,
and the run's last line names the one the time ran out in (`part-way: nfl
(recency dial done; player memory cut off after 45 min)`), so the
heartbeat says where the time goes without a command. The check below is
the same.

**Wednesday's round was killed two minutes in by my push at 17:30 UTC**
(step KA), on its first piece of twelve (`yardage_mixture`); the NFL's fits
still read 25 August. The round carries over: tomorrow's chores continue it,
and a push no longer stops it part-way. The check below is the same.

The weekly deep refit, which re-learns each sport from its whole history,
was cut off at the hour every Wednesday since 2 September, inside MLB, so
the NFL's deep fits stopped in late August. It now runs as a round of
pieces, NFL first, continued day by day until done. Nothing to run;
tomorrow's chores begin it. On Thursday this shows the job's last line, the
round (what is done, what is left) and the fitted dates:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JQ 2>&1 | tee /tmp/jq.txt
```

If the first line says `'cut_off': True`, paste it: one piece outgrew the
budget on its own and needs cutting down.

## 1h. Any time after this push: the weather desk is paused, and why it lost (step JR)

You, 2026-11-03: "1, yes" to hiding the weather picks. Its calls claimed
about 86% and won about half. It now makes no calls: the page says it is
paused, and it keeps grading the calls it would have made, out of sight.
One cause is fixed already (it priced some evening markets against the
next day's forecast). Read-only, about a minute: the first line should say
`paused:` with the reason and `weather rows: 0`; the rest says whether the
wrong day was the whole story or the same-day forecasts were too sure:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JR 2>&1 | tee /tmp/jr.txt
```

Paste it back. Its last section fills as the shadow calls settle; in a week
or two it says whether the desk can come back.

**6 November, your JR run:** 3,552 of 3,696 forecasts had priced the
wrong day, and the bets placed a day late went 3-540 while claiming 81%.
That is fixed. But the calls on the right day lost too: those for the
same day won 35% while claiming 60%, and the ones the desk would have
made since the pause went 9-27 (won 25%, claimed 49%; 57 still to
settle). So the day was not the whole story: its forecast spread
(`SIGMA_BY_LEAD`: 2°F for the same day, 3°F a day ahead) was a first
guess and is far too sure. It stays paused. The next step is to fit the
spread and any warm or cold lean from its own 3,696 logged forecasts,
the way the module's notes always meant to; that is a read-only
measurement first, on your word.

**7 November (evening): the measurement is built (step LE).** Each logged
forecast beside the bracket that won its day (Kalshi's own results, free),
one spread per lead and one lean, judged on the newest third of the days
against the old numbers. Read-only, a minute; it saves nothing:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JR2 2>&1 | tee /tmp/jr2.txt
```

So the measure for coming back starts now, the service also refits once a
day and the paused desk grades the calls it would make with the fit, out of
sight (nothing reaches a member; JR's audit shows those calls as they
settle). If you would rather it waited for your word, `QB_WX_FIT=0` in the
service's settings turns that off. **Your call, later:** when JR shows the
calls made since the fit winning about what they claim over a hundred or
so, say "un-pause the weather desk"; until then it stays paused.

## 1h2. Any time after this push: Most Likely learns by market and side (step JV)

You, 2026-11-03: "2, yes". A market that over-claims inside an honest side
(college receiving-yards unders, NFL tight-end unders) is now its own group
in the record's correction, kept only when it beats the old grouping on
games it wasn't fitted on. It refits by itself every night; this shows what
it would keep today, saving nothing:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JV 2>&1 | tee /tmp/jv.txt
```

Each league ends with a "by market too" line: `kept` or `not kept: the
maker level stands`.

## 1i. A quiet evening: Caesars tried as a backup sharp book (step JU)

You, 2026-11-03: "5, yes". Pinnacle's prop prices were never stored, so
this tries every stored book in Pinnacle's place on every stored pre-game
prop price with a result, and grades the bets each would have made.
Caesars has to make money in that role, call results better than the other
books' average, and beat every other book at it. Read-only, a few minutes:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JU 2>&1 | tee /tmp/ju.txt
```

Paste it back. Each sport ends with `holds` or `does not hold` and why.
Nothing changes on the boards either way; a `holds` comes back to you.

## 1j. Nothing to run any more: the NBA's two changes, replayed on the box (step JY)

The box runs this itself now, every week, inside the deep refit (step KC):
the spread's verdict is filed, the NBA's refit fits on it, and only then
is the spread switched on. The heartbeat's `nba_switches` says where it
stands. The command below is still there for a read whenever you want one.

You, 2026-11-04: "work on the nba most likely and edge bets ... find and
invent more tools and data". Two full seasons of the NBA's own play-by-play,
every idea fitted on one season and judged on the next (docs/NBA_LAB.md).
One change is on now: points and threes read a player's shot volume at his
long-run percentages, not his hot or cold streak (threes 1.68% closer,
points 0.99%). The other, a spread that follows the projection, is off
until this check says so: replayed through the board on two seasons, it
called 18,600 points overs 86% that hit 85%, where today's spread, before
its calibration, calls them 74%. Read-only, it replays every stored NBA game six
times and writes nothing; perhaps half an hour:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JY 2>&1 | tee /tmp/jy.txt
```

Paste it back. It ends with `shooting: projections closer in N of 5
markets` and either `spread: ready for the refit` or `spread: not yet` and
why. If ready, step JY has the refit and then the switch, in that order.

Also fixed, nothing to run: the NBA's corrections leaned to the over on
rebounds, assists and threes (about 4 points, worse than none) because the
weekly refit practised on whole-number lines where those push. It practises
on half points now; Wednesday's refit picks it up.

## 1k. Nothing to run any more: the teammate-out minutes, and the rotation's three rules (step JZ)

The box runs these itself now, every week, right before the NBA's refit
(step KC): the teammate-out minutes switch on when their held-out test
holds on the box's own seasons, and the rotation's rules stay on unless
those seasons say otherwise. The commands below are still there for a read.

You, 2026-11-04: "I want to make sure we're all ready to go for NBA ...
picking the right bets, reading the right scripts, picking the right
models". The minutes model is measured now (back-to-backs and blowouts stop
cutting minutes they don't), three new rules read the rotation (his first
games back play light, a minutes jump mostly holds, a regular's return
takes minutes back), and a scout puts the six spots that still go wrong
after our number on the cards. All in the code; nothing to switch on. Two
read-only checks on the box's own seasons, a few minutes:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JZ 2>&1 | tee /tmp/jz.txt
```

Paste it back. The first part should end `HOLDS — the board fills the slot
at k ...`; if it does, switch the teammate-out minutes on (one file; the
lab's two seasons say k 0.30):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 nbavacancy.py --heldout --save
```

The second part should end `HOLDS — the board keeps all three.` If it says
`DOES NOT HOLD`, step JZ has the one line that turns the three off.

Nothing to run for the next part (step KB): the board learning that grades
the NFL's flags on our own picks now grades the NBA's too, every few hours
by itself.

Nothing to run for this one either (step KD): rebounds, assists, steals,
blocks and turnovers now read past a player's last twenty games (steals
4.5% closer on two held-out seasons, blocks 2.7-4.0%, turnovers 3.3%,
rebounds 2.0-3.2%, assists 1.6-2.4%), on from the next build, and the
weekly refit checks it on the box's own seasons and turns it off if they
disagree. For a read by hand, `bash tools/catchup.sh KD`. Record page → What it learned → NBA shows each flag once fifteen
graded picks carry one; a flag moves a number only once the record proves
it on games the fit never saw.

## 1l. After the NBA's piece of the weekly refit: the alternate lines' own correction (step KF)

Nothing to run first. Most Likely's NBA alternate lines (15+, 20+, 25+
points) were priced with a correction measured near the main line, which
undersold them: on two seasons replayed, lines it called 72-86% landed
about 90%. They get their own correction now, fitted at the alternate
lines by the weekly refit (item 1g's round fits it with the NBA). Once
that round has done the NBA, this lists the NBA's corrections; the new
ones end `@ladder`, one for each market, beside the market's own:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh KF 2>&1 | tee /tmp/kf.txt
```

If no line ends `@ladder` after the round has done the NBA, paste it back.

## 1m. After the NBA's piece of the weekly refit: who starts tonight, the box's own verdict (step KG)

Nothing to run first. The NBA board now reads who is likely to start
before the tip (the injury report on each club's last starting five, a
regular coming back who started before he sat, each man's own starts
lately) and moves his minutes for it; it is on from this push. The weekly
refit's NBA check (`nbarules.py --save`, item 1g's round) re-measures it on
the box's own seasons and files its own verdict. Once that round has done
the NBA, this prints the switch, the verdict, when and why:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh KG 2>&1 | tee /tmp/kg.txt
```

`starters on ready ...` is what it should say. If it says `off` or
`not yet`, paste it back with JZ's table (item 1k), which shows the rule's
own column, `the starting five`, season by season.

## 1n. Any NBA night, about 30 minutes before the first tip: can the box read the confirmed five? (step KH)

Read-only, under two minutes, stores nothing. The biggest NBA gain left is
tonight's confirmed starting five (5.5-6.0% off the minutes error), and
neither ESPN's game summary nor the league's daily lineups file answers
from where I build. This asks both from the box:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh KH 2>&1 | tee /tmp/kh.txt
```

Paste back what it prints. Also from this push, nothing to run: NBA first
basket now shares each team's first basket among tonight's likely starting
five by opening shots per start (step KH's first paragraph).

## 1o. After a night or two: NBA first basket's opening tips (step KI)

Nothing to run first: the nightly now keeps every final's opening jump
ball and reads back the older ones, and first basket's which-team-scores-
first reads tonight's two jumpers once any are stored. Read-only, a few
seconds:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh KI 2>&1 | tee /tmp/ki.txt
```

`read by tip` with an agreement near 0.88 is right; paste it back either
way.

## 1p. Done 7 November: the closes re-read, with the copies out (steps KX, KJ, KT)

**Done 7 November: nothing left to write.** Your NFL write found 7,486 of
8,007 already right, 0 to change: the evening's writes had gone in on 6
November (the journal backups from 20:10 to 20:31). The dry runs: college
2,869 right, MLB 9,141 right (2,111 kept), the WNBA 1,846 right (534 kept),
the NBA 3,408 right (103 kept), and every one 0 rewritten, 0 copied, 0
cleared. Kept means no close was found today and the old one stays.

**6 November (evening), your NFL dry run: right, write it.** 8,007 settled
bets: 7,075 already right, 407 rewritten at the books' own numbers, 4
`COPIED`, 2 `CLEARED`. A.J. Brown's two week-1 closes go from 62.0 back to
64.5: he played the Wednesday opener for New England, and 64.5 is his own
books three hours before it. The 62.0 was St. Brown's Sunday quotes, handed
to his prop four days after his game. (Below, this item first said A.J.
Brown's 62.0 would stay. That was backwards, and the check got it right.)
The NFL's write, then the rest in order:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport nfl --apply 2>&1 | tail -12
```

College, MLB, the WNBA and the NBA as below, each dry run first.

**6 November (afternoon), before that:**

**6 November (afternoon), your writes:** the NFL (8,007 settled bets: 3,844
rewritten, 81 filled) and college (5,631: 1,490 rewritten) are written. But
the NFL's dry run had A.J. Brown and Amon-Ra St. Brown, in different games,
on the same four books at the same four numbers, both closing at 62.0
(St. Brown's had been 78.5). I told you to write if the books sat around
62.0, and the real sign was two players sharing one list; that was my
miss. From 22 August to 15 September the odds pull could copy one player's
prices under another's name when the two shared a first initial and a
surname and the second man's own were missing from the pull, and the
write read the copy as his close. Fixed (step KX): no close reads a copy,
the repairs read the day the player played (as settling does), and a close
that was a copy is re-read from the player's own quotes (`COPIED`) or
cleared when he has none (`CLEARED`). Grades and money never move. The
NFL's again, dry run first:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport nfl > /tmp/closelines.txt 2>&1; echo "exit $?"; head -100 /tmp/closelines.txt
```

The two new lines count the copies, and the list under them names each
one's left-out read and whose name it was filed under too. (This first said
A.J. Brown's 62.0 would stay as his own quotes; it was St. Brown's, and the
dry run put A.J. Brown back to his own 64.5: see above.) If a rewrite reads
odd (a close as far from its line as the line itself), paste it back
instead of writing. Otherwise the write, and college's the same way:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport nfl --apply 2>&1 | tail -12
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport cfb > /tmp/closelines.txt 2>&1; echo "exit $?"; head -100 /tmp/closelines.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport cfb --apply 2>&1 | tail -12
```

MLB and the WNBA played through the same weeks and were never re-read; the
same two steps each, after those (MLB's journal is the biggest, a few
minutes):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport mlb > /tmp/closelines.txt 2>&1; echo "exit $?"; head -100 /tmp/closelines.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport mlb --apply 2>&1 | tail -12
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport wnba > /tmp/closelines.txt 2>&1; echo "exit $?"; head -100 /tmp/closelines.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport wnba --apply 2>&1 | tail -12
```

The NBA's re-read of 5 November came before this check. Its season began
after 15 September, so a copy there could only be two men in one game (a
pair like OKC's Jalen and Jaylin Williams). Its dry run says whether any
was; if its `COPIED` and `CLEARED` lines both read 0 there is nothing to
write, otherwise the write:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport nba > /tmp/closelines.txt 2>&1; echo "exit $?"; head -100 /tmp/closelines.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport nba --apply 2>&1 | tail -12
```

**Before, 6 November (morning):**

**6 November:** both writes were refused, rightly, by the disk check:
every journal repair also copied history.db (7.1 GB), though none writes
it. From this push they copy the journal alone (20 MB), so they fit.
Your dry runs: the NFL would fill 79 closes and rewrite 3,844 of 7,937
(3,496 already right), college would rewrite 1,490 of 5,522 (1,150
right). The rest were game lines and bets with no close, which the
summary now counts on lines of their own. Before writing, the dry run
again: each sampled rewrite now names the books behind its new close,
and each market says how many it rewrites and the middle move. Look at
week 1's A.J. Brown and Amon-Ra St. Brown (both to 62.0): the books named
under them should show 62.0 or two books either side of it. Paste the
NFL's back if they do not:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport nfl > /tmp/closelines.txt 2>&1; echo "exit $?"; head -80 /tmp/closelines.txt
```

If they read right, the write (it backs up the journal first, and never
touches a grade), then college's dry run and write:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport nfl --apply 2>&1 | tail -12
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport cfb > /tmp/closelines.txt 2>&1; echo "exit $?"; head -80 /tmp/closelines.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport cfb --apply 2>&1 | tail -12
```

**Done for the NBA, 5 November:** 3,166 settled bets read, 1,411 already
right, 1,537 re-read at the sportsbooks' number, 103 kept; written, and
the record picks it up at the next settle.

Closing lines now come from the sportsbooks' number, never an exchange's
ladder rung: 1,062 of 2,537 settled NBA picks had a close 3 or more off
their own line. The picks settled before today keep their old close until
this re-reads them. First the dry run, read-only, a few minutes:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport nba > /tmp/closelines.txt 2>&1; echo "exit $?"; head -40 /tmp/closelines.txt
```

Paste back what it prints. Once I've read it, or if its OVERWRITTEN lines
read like `19.5 -> 9.5`, the write (it backs up both databases first, and
never touches a grade):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 launch.py --repair-close-lines --sport nba --apply 2>&1 | tail -12
```

The same two with `--sport nfl` and `--sport cfb` re-read football's.

## 1w. Parked: college's own rain (step KW)

**Parked 6 November (step KY):** it reads Open-Meteo's archive of past
weather, and you moved the weather to the National Weather Service, which
keeps no history. Nothing to run. If you want it back, the free way is
NOAA's own station records (public domain); say so and I'll move it there.


College reads the NFL's rain step (a back's carries ×1.069 at the
forecast's chance) and was never measured on its own games. This asks
college's 2022-2025 games the NFL's question the NFL's way, for free: the
college mirror's kickoffs and venues, the venues' places from the
college-data feed the box already reads, and Open-Meteo's archive of the
weather at kickoff (one request per venue per season, no key). Read-only,
about 10 minutes (it is also last in the long run above):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 wxfit.py --college
```

Paste it back. The last line says `AGREES` or `NOT ENOUGH` (nothing
changes), or `DIFFERS` / `CONTRADICTS` (college gets its own step, or drops
the NFL's, each as its own change after I read it).

## 1v. Parked: rain against the closing total (step KU)

**Parked 6 November (step KY):** it reads Open-Meteo's archive of past
forecasts, and the NWS keeps none. Nothing to run. The rain step for a
back's carries is live and stays: it was measured on the league's own
game-day weather, not Open-Meteo's.


You, during Ravens-Jaguars: "with that rain, I feel like it pushes more
towards his over than his under ... I feel like that would prompt their
star running back doing better than worse." Measured on 2016-2026
(`docs/WEATHER_AND_QB_2026-11-06.md`):

- **Rain:** teams run more, their backs' carries ×1.069 (140 team-games,
  nine seasons of ten), and the lead back keeps his share. Per carry he
  gains less in rain in most seasons, so his yards do not reliably go up.
  **Changed:** a back's carries take the rain step at the forecast's
  chance; his rushing yards are left alone, and the card says why.
- **A green quarterback** (under 50 passes before): the team runs 5% more
  and throws 6% less, but on the quarterback's own runs; the lead back's
  carries +1%, yards +3%, inside the noise. **Changed:** only a back's QB
  card, which now says so.
- **The closing total:** rain games went 2.2 points a team further under
  the close than dry ones, ten seasons of eleven, and the board's totals
  use no weather. That is the sky at kickoff, though. This asks the
  forecast (Open-Meteo's archive, 2022-2025, about 110 small requests;
  it writes nothing):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 wxfit.py --totals
```

Paste it back. `UNDER-PRICED: ...` means the board's totals get a rain
step, as its own change; `priced: ...` means the close already knows.

## 1u. Parked: NBA player tracking (steps KR, KS)

**6 November, your KR run:** `stats.nba.com refused the request (403)
(after 0 s)`. The league turned the box away on its first request,
before anything was stored, the way it turns away many data-centre
addresses. Nothing here tries again another way: no other headers, no
other address. A refusal is the league's answer, and the board never
read this research. So it is parked, and nothing is left to run. The
probe now also says what the refusal's page said, if you ever run it
again. The other way in would be a paid feed, and you want nothing paid
(6 November), so it stays parked for good.

What follows is the plan as it stood, kept for the record:

You said "do it" to the league's player tracking (potential assists,
passes, touches, drives, rebound chances). It is built for research only:
nothing on the site reads it. First, does the league answer the box at all
(one request, stores nothing; it refuses many cloud servers, and then this
item ends here):

```
cd /srv/qellys && sudo -u qellys python3 -m engine.nba.tracking --probe
```

If it says `ok`: the fetch, a little under two hours, one request every 4
to 6 seconds, into `data/research/nba_tracking.db` only. It stops itself at
120 minutes or at the league's first refusal; run it again and it resumes:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 -m engine.nba.tracking --backfill --minutes 120
```

What is stored (read-only):

```
cd /srv/qellys && sudo -u qellys python3 -m engine.nba.tracking --status
```

Once it is all stored, the held-out test (read-only, a few minutes): for
assists, rebounds and points, the board's number with and without his
tracking, each fitted on one season and judged on the other:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 nbatrackcheck.py
```

Paste back the probe, the fetch's last line, the status and the test. A
market that ends `MEASURES on every season judged` is worth a separate
change to read it on the board, and that is your call on NBA.com's terms
(personal, non-commercial use); if none does, the research copy can be
deleted and nothing else changes.

## 1t. Done: MLB travel and rest, measured (step KN)

**Done 6 November:** your run read 19,345 games, 2018 to 2026, and every
one of the ten came out `too small to use`. The two closest were the
same side in all eight seasons but short of two standard errors: 1,500+
miles without a day off (4.6% fewer runs scored, z −1.7) and the first
home game after a 6+ game road trip (2.5% more runs allowed, z +1.7),
the same two the Retrosheet logs pointed to. The market's closing totals
already sit near both. Nothing is built; the check can run again next
spring with 2026's games in.

The MLB spec's travel and rest engine was never built: a day game after a
night game, time zones, long trips, getaway days, a long run without a day
off, doubleheaders. This read-only check measures each of them on MLB's own
schedule, 2018 to 2025 (2020 left out), against a runs model, and against
the box's stored closing totals (about a minute):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 mlbtravelcheck.py
```

The last block says, for each one, `holds — worth building` or `too small
to use`. Paste it all back; whatever holds goes into the MLB board before
Opening Day.

**Update, 5 November (nothing new for you to paste):** I ran the same check
myself on five seasons of Retrosheet's game logs (2018, 2019, 2021 to
2023). Nothing cleared the bar, the day game after a night game included
(1% fewer runs allowed, inside the noise). The two closest, the same side
in all five seasons but short of two standard errors: 1,500+ miles without
a day off (5.8% fewer runs scored) and the first home game after a long
road trip (3% more runs allowed). The box's run adds 2024 and 2025 and the
market part, so those are the two lines to read. It now also skips games
scheduled for seven innings: 2021's seven-inning doubleheaders had made
the second game of a doubleheader look like it held.

## 1s. Any time after this push: the WNBA's spread, on the box's own games (step KM)

The WNBA's props were priced with one spread per stat, the same relative
width for a bench line and a star line. The NBA's fix was measured on six
WNBA seasons and was better in every season held out for points,
rebounds, assists, PRA and the combos. It goes on with the NBA's spread
switch, by itself. This read-only check replays the box's own WNBA games
with it off and on (a few minutes):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 nbalabcheck.py --league wnba
```

The last line should read `wnba spread: ready for the refit — ...`, as it
did on a copy built from the lab's six seasons. Paste it back if it says
`not yet`.

## 1r. After the next NHL build: hockey's crowd prices (step KL)

No hockey game ever had a Polymarket or Kalshi price. The NHL board asked
for one, but neither reader listed the league. Both do now. This
read-only check says which of Kalshi's NHL spread and total markets are
real, and whether the board's census found games:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 crowdprobe.py nhl nba wnba
cd /srv/qellys && sudo -u qellys python3 -c "import json; from engine import gate; d = json.load(open(gate.board_source('web/data/nhl.json'))); print(d.get('crowd_census'), d.get('polymarket_tags'))"
```

Paste it back; I wire in the series that are real.

**Done 6 November:** your probe found Kalshi's `KXNHLSPREAD` (29 games,
134 markets, "Pittsburgh wins by over 1.5 goals") and `KXNHLTOTAL` (29,
261, "Over 5.5 goals scored") real, and the NBA's two as well (8 games,
264 and 232); the WNBA's are empty until May. Both leagues are wired in
now, by the rule the football ones follow: only the board's own spread
and total, never a neighbouring one. The census then read Kalshi on 9 of
11 hockey games and Polymarket on all 11; after the next NHL build its
`kalshi_spread` and `kalshi_total` should read above zero too (the KL
check in Start here).

## 1q. Any time after this push: the NHL lab, on the box's own games (step KK)

The NHL model's constants were measured for the first time, on three
seasons of box scores. Its rates and ice time now read different
memories, team strength is believed more slowly, and back-to-backs count
on both sides. The card also names the backup goalie the night after a
starter played. This one read-only check replays the box's own stored
NHL games, this season's included, which the lab never had (a few
minutes):

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 nhllabcheck.py
```

Its last five lines should read like `skaters: the shipped constants
better in 5 of 5 markets`, `back-to-backs: ... in 10 of 10`, `game lines:
better after`, `saves: better after ..., squared z 1.0..., level 1.00...`
and `goalies: backup named right 80% ...`. Paste it back if any of them
reads the other way.

## 2. Done: the parlay study once more (steps JF, JD)

**Done 6 November: the rule holds.** Two-game parlays made money where
same-game ones lost: NFL Most Likely two-game +41.0% over 23 (same-game
−4.1% over 40), college Most Likely two-game +1.7% over 62 (same-game
−7.2% over 56), MLB Edge two-game +5.8% over 85 (same-game 0 for 14). The
journal agrees: Most Likely two-game 24-16 (+10.57u), same-game 14-17
(−3.41u). Money stays on two-game parlays only; nothing to run.

Read-only, about 3 minutes. Section 1 is the board's rule now (every pair
that makes sense, two of each kind a day); section 4 shows JE's lift rule
beside it. The header's commit should be this push's or later:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JD 2>&1 | tee /tmp/jd.txt
```

## 3. Any time now, after a college build: receivers are back (steps JC, IX)

The college board rebuilds through the evening. After the next build, each
game's top three should include receivers, and nobody's chance should be
above 0.30:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh IX 2>&1 | tee /tmp/ix.txt
```

## 4. Any time now: the NFL's first touchdown, and what the tightening held (steps IU, IT)

Sunday morning's odds pull buys the first-touchdown prices (November's
budget is fresh). IU shows the board, each pick next to our chance and the
price, and any game still unpriced with our top three. IT shows what the
tightening held back and why (the 60% bar, a scout caution, a tight end's
under, and a receiving-yards under):

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh IU IT 2>&1 | tee /tmp/sunday.txt
```

## 5. Any evening now, after the NBA build: first basket on Long Shots (step JA)

Tonight's NBA board had no prices at all: "matched 0 props across 0
events", with October's budget spent. November's budget buys them, first
basket included. This shows the board, and how many of its picks have
graded:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh JA 2>&1 | tee /tmp/ja.txt
```

## 6. Any time now: the new month, and the real bill (steps IP, IQ)

After the reset, the first odds pull reads the new balance and the plan
re-plans November from it. These show the plan with tonight's line, which
leagues were held for having no game, and which were allowed to buy. They
also show what the API billed against what we estimated (about 2.0× means
the 17 books double every call):

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh IP IQ 2>&1 | tee /tmp/nov1.txt
```

## 7. The next college game day (Nov 7), after its build: college's first touchdown, priced (step IX)

With November's budget the pull buys first-touchdown prices. The same
check shows the picks against our chance, and the next morning how many
finished games had their first scorer marked:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh IX 2>&1 | tee /tmp/ix.txt
```

## 8. Your call, any time: a licensed scores feed, timed against ESPN's (step KP)

**6 November, your KP run** said `nothing recorded yet (no BALLDONTLIE key
on this box, so the watcher is asleep)`, on a box whose service has the
key. The report is run by hand, and that shell cannot see the service's
settings, so it guessed. The watcher, which runs inside the service, now
leaves a note each time it looks (`data/cache/feedlatency/watcher.json`),
and the report's first line reads it: when it last looked, which leagues
were on, how often it reads and at what limit, or that it is not
running. It had nothing to record yet in any case: your run was at 7:02
p.m. Eastern, before the night's first tip, and the watcher records only
while an NBA or NFL game is live. KP in Start here shows the first night.

**Done 5 November:** you set the key and restarted; the timer is on. It is
BALLDONTLIE's free plan, and stays on it: nothing here needs a paid one. The
free plan answers the games endpoint at 5 requests a minute, and the timer
now paces itself to that by itself. Only the report is left, after a night
of NBA games (KP, also in the Start here run):

Every league's live scores but MLB's come from ESPN's public scoreboard,
which nobody licensed to us. BALLDONTLIE sells the NBA's, the NFL's and
MLB's under a key. The client and a timer that reads both feeds side by
side during NBA and NFL games are built and asleep; nothing a member sees
changes. **Only if you want to try it**: sign up at app.balldontlie.io,
then (the key is typed at the prompt, and the probe never prints it):

```
cd /srv/qellys && sudo ./deploy/setenv.sh BALLDONTLIE_API_KEY
cd /srv/qellys && sudo -u qellys env $(sudo grep -E '^BALLDONTLIE_API_KEY=' /etc/qellys/env | xargs) python3 -m engine.sources.balldontlie --probe
cd /srv/qellys && sudo systemctl restart qellys
```

Paste the probe back. After a night of NBA games or an NFL Sunday:

```
cd /srv/qellys && nice -n 19 bash tools/catchup.sh KP 2>&1 | tee /tmp/kp.txt
```

Each league says `collecting` until 200 score changes, then whether the
licensed feed is as fast or faster. A league moves onto it only on that
verdict, and only as its own change.

## 8b. Built 14 November: a forecast for games abroad (free; steps OQ, PC)

**You, 13 November: "Yes if free."** It is: MET Norway's worldwide forecast,
no key, commercial use with a credit. Where the NWS has no forecast, the
boards now read MET's in the same hourly table, and the site credits
"Weather data from MET Norway" wherever one of its readings shows. One
read-only check, what MET answers the box for each venue abroad (step PC):

```
cd /srv/qellys && sudo -u qellys python3 -m engine.sources.metno
```

Paste it back. Every venue should print a temperature, a wind and a rain
chance; a "no reading" names the venue it missed. What it was:

Sunday's Patriots–Lions game in Munich reads "no forecast pulled", so the
weather is left out of its props. The NWS, which the boards read since
step KY, covers the US only, and nothing falls back to Open-Meteo (its free
use is non-commercial). Norway's weather service (MET Norway) publishes a
worldwide forecast that is free, needs no key, and allows commercial use as
long as the site credits it ("Weather data from MET Norway") and names
itself in each request. If you want it: say yes, and it gets built for the
games the NWS cannot answer (London, Munich, Madrid, Mexico City and the
rest), behind one read-only command on the box that shows its reading for
each venue before any board uses it. Nothing to pay. If not, games abroad
keep "no forecast pulled", as now.

## 9. Done 6 November: the weather moved to the National Weather Service (step KY)

**6 November (evening), your run:** the compare said `SWITCH`. The NWS
answered for 33 of 33 stadiums and sat within 2.0°F and 1.6 mph of
Open-Meteo at the middle (+1.2°F and -0.1 mph on average, rain chance level).
You set `QB_WEATHER_SOURCE nws` and restarted the service; its heartbeat
shows the restart. Nothing left to run. What it was:

**You, 6 November: "move the weather to the NWS".** Built: the college, NFL
and MLB boards can read the National Weather Service's hourly forecast (US
government, public domain, free, no key, commercial use allowed), in the
same table they read today. One setting chooses, and it stays on Open-Meteo
until the box's own side-by-side check agrees. The check is read-only and in
Start here (KY); on its own:

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 wxsource.py --compare
```

Its last line says `SWITCH` or `CHECK`. On `SWITCH`:

```
cd /srv/qellys && sudo ./deploy/setenv.sh QB_WEATHER_SOURCE nws
cd /srv/qellys && sudo systemctl restart qellys
```

On `CHECK`, paste it back. Games abroad (London, Munich, Mexico City) then
show "weather not pulled": the NWS is US only, and nothing falls back to
Open-Meteo. KU and KW, which read Open-Meteo's history, are parked (items
1v, 1w).

**What was asked (6 November), kept for the record:**


Nothing here costs anything today, and nothing breaks. But one free source
comes with a catch you should know about, because you said nothing paid:
Open-Meteo, which the college and MLB boards read for each game's
forecast (and the weather studies, KU and KW, read for past games), says
on its own pages that its free API is for non-commercial use, and its
commercial use is a paid plan. A site that sells memberships is commercial.

The free way out, if you want one: the National Weather Service's own
forecast (api.weather.gov), which is the US government's, public domain,
free with no key, and allows commercial use. Every college venue and every
MLB park but Toronto's is in the US, and Toronto's is roofed. Say "move the
weather to the NWS" and I'll build it, measured against what the boards
read today before anything a member sees changes. Or keep Open-Meteo as it
is, alongside the other feed terms you parked for later (docs/LAUNCH.md
0.2, where it is now listed).
