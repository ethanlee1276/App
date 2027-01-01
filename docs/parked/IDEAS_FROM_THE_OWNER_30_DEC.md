# Three ideas the owner sent on 30 December 2026, for after the weekly reset

Not started. The owner's word: when usage is good (the reset is Monday, 4 January, 6:00 AM Eastern). They come from a
plan written in another chat from the public pages only, not the code or the member boards: check what already exists
first, and trust the code and the record over the plan's numbers. The link to the plan is in the main chat.

1. **March Madness.** A free bracket page ready for Selection Sunday, 14 March 2027, running the college basketball sims
   the site already has on the full field. Members get the game-by-game numbers. The plan says 76 teams this season, up
   from 68: check that before building the field. A fuller bracket spec is being written separately; wait for it.
2. **The NBA as the front page on 15 February 2027,** the day after the Super Bowl: the default tab, the welcome tour's
   examples and the free sample report, which the plan says all show the NFL now. Build it ahead, switch it on that day.
3. **Pick of the Day:** post one only when the model beats the price, skip the day otherwise, and keep the losing record
   on show. The plan read 65 and 59, down 10.6 units, on the public page. This changes which picks post, so: build it
   switched off, show what it would have done on the record, then ask the owner. Read it beside the owner's earlier word
   (the Pick of the Day comes from the likely picks) and the price-age rule already built and waiting (8e103c57).

## Later the same day: the bracket spec is written, and the order changed

"Send it but make sure it knows not too do anything and wait for usage too reset" (the owner). So nothing is built,
checked or read ahead before Monday, 4 January 2027, 6:00 AM Eastern. The link to the spec is in the main chat.

The order after the reset:
1. Step 1 of the spec, the 76-team repair, ahead of the NBA front page. The spec says engine/ncaarace.py assumes 68
   teams (FIELD) and the 2027 field is 76. Not checked here yet.
2. The NBA as the front page, ready for 15 February.
3. Step 2 of the spec, the filled bracket, with the title chances free. The game-by-game and the other round chances
   stay for members.
Idea 3, the Pick of the Day, still needs the owner's OK before it is switched on.

## Also for after the reset: a full audit of the site, with a ranked list of 20 things to build

Sent by the owner on 30 December. Not opened here yet: no building, checking or reading ahead before Monday, 4 January
2027, 6:00 AM Eastern. The link to the document is in the main chat. Its section "Ranked build list for Claude Code" has
the page, the problem, the change and the finish test for each item. The top of it:
1. Tonight's free pick and last night's graded parlay on the front page, win or lose
2. Open the first-visit tour on a real bet
3. Show the true record number first, never +0.0u
4. Chance, reason and payout on the free pick
5. The payout in dollars on every pick and ticket

NOT APPROVED, so not to be built: item 6 (the Simple feed and the Pick of the Day open to visitors) and item 19 (a free
parlay each day). The section of decisions only the owner can make is still open.

The order above stands (the 76 teams, the NBA front page, the bracket); this list fits around it. The document's file
names and its notes on the members' pages are best guesses: check them against the live code first.

## An idea only, not approved to build: the Sim Games in 3D

The owner asked about it and said to add it to this list: "3d simulations for the game simulations, and if you could
make that work and run smooth and fast on any device". It comes after March Madness and the NBA front page, and needs
the owner's go before anything is built.

- A new way to watch the one game each sim already shows (engine/simcourt, simdiamond, simrink, simfight and the rest);
  no new simulation, and the picks do not change.
- A court, field, rink or ring the reader can turn; simple figures in team colours with a number or a headshot; the
  ball or puck, the score, the clock and camera angles. Not the look of a video game.
- Loaded only when it is opened and drawn by the reader's own device, so the box does nothing more. The detail drops by
  itself when a device struggles, and one that cannot draw it keeps the page there is now.
- The sims say what happens, not where every player runs: the movement in between would be made up to fit, and the page
  has to say it is an illustration.
- One sport first, tried on real phones before the rest. Basketball: a small court, ten players, months of season left.
  Football last, with 22 players moving.

## Ideas only, asked for by the owner on 31 December: "cool ideas like that" and then "dive deeper"

None is approved to build. Each needs the owner's go, and a look at what is already there first (docs/IDEAS.md and
IDEAS_JUDGED.md hold earlier rounds). None changes a pick, a parlay or a price. No subscriptions or paid services, no
do-it-yourself parlay builder, no constant movement on the screen.

First round, "Yes add all of those":
- Clean up the three most-used pages: one big thing a screen, more empty space, the same style everywhere.
- Shot maps: where a player shoots from, hot and cold, beside their points pick (the NBA shot locations are stored).
- Bet story: a full-screen story tapped through: the pick, why, the matchup, the price.
- "Watch it hit": a short clip of a winning parlay's legs turning green, ready to post.
- A posted parlay in the sims: the simulated games fly by, each leg green or red, ending on how often it hit
  (docs/IDEAS.md scored "Watch the pick hit" low in December: weigh that).
- Slide the line: drag a player's number and the chance follows the finger.
- A live momentum wave (the live win chance is already there; the wave is the new part).
- Game night mode: one full screen for a TV or a tablet.
- Listen to the report, read out loud.
- A game's page in its two teams' colours.

Second round, the deeper ones:
1. A front page that changes with the day: last night in the morning, tonight in the afternoon, live at night, the
   recap late. One job a screen.
2. One room a game: the report, the sim, the parlays, the live game, the chat and the result in one place that moves
   from before to live to after.
3. Fewer doors: the 54 pages grouped behind about five.
4. Tap any number: where it came from, in one sentence and the three things that moved it most.
5. The life of a pick: posted, moved, news, closed, played, settled, on one line.
6. Why it lost: one honest sentence after each loss (minutes cut, a blowout, or just a miss).
7. Nights like this: the past games most like tonight's, and what the player did in them.
8. If they sit: before the news, what changes on tonight's picks if a doubtful star is out.
9. Your five: five of tonight's posted picks for this member, by their teams, their style and their stake.
10. See the chance: 100 dots with 62 lit, the same drawing everywhere.
11. Tonight as one picture: each game a lane by start time, each pick a dot that fills in as it settles.
12. One pick card everywhere, which grows open where it is.
13. The Sunday issue: the NFL slate as a magazine, a cover and pages to swipe, with a free cover page to share.
The order suggested: 3, 1 and 12 together as one redesign, shown as pictures first; then 2; then 4 and 6.

### The owner's answer to the second round: keep the main page's look

"remember we wanna keep the site user friendly and also I feel like our main page is already unique and doesn't look
like other site so maybe that is our high point idk"

So the main page is not redesigned: it is the model, and the other pages are brought up to it. This replaces the order
suggested above. Idea 1 shrinks to which part of the main page comes first at what hour, in its look of today, and only
if the owner wants it. Every idea here has one test before it is built: does it make the site easier to use? If it adds
a button or a page and takes none away, it waits.

Sorted by that test, and saved at the owner's word ("Ok save those"); still ideas only, each needs the owner's go:
- First: one pick card everywhere; fewer doors (nothing deleted); the chance as dots; tap any number (the explanation
  stays hidden until it is asked for).
- Wait, because they add more to the site: the Sunday issue, game night mode, the Sim Games in 3D.
- The start: one page, Parlays or Most Likely, drawn as a picture in the main page's style and shown to the owner
  before anything on the site changes.

## Approved, for after the reset: later SGPX parlays in the other leagues

The owner, 31 December: "make sure that is fix for ALL sports. NBA and NFL and CFB is the most important so fix those
three then mark the rest down for when usage resets". The three are done (engine/sgpx.py REUSE_SPORTS: the legs, and every game left on one to bet). Left: hockey,
college basketball, the WNBA and baseball. Add each to REUSE_SPORTS, replay a real day of it (each can be on more
parlays a day: hockey's scorers and a 40-game college Saturday first), and read how the three did by then.

## Third round, asked for on 31 December: better picks, more people, a faster and better site

The owner: "We just want to make the site better. We want better pics to go out ... brainstorm and put it on the list of
shit to do once our usage resets." Ideas only. Check what exists first; whatever changes which picks post is built
switched off, shown on the record, and asked. Nothing paid. Simpler, not busier; the main page keeps its look.

Better picks
1. A Monday report card: every league and kind of bet, what it won or lost, and what to raise, cut or leave, for the
   owner's yes or no.
2. New versions of a model run unseen beside the live one, and replace it only once they have beaten it on real games.
3. Judge a kind of pick by whether the price moved our way before the game, not only by wins: it tells sooner.
4. News speed: measure the minutes from an injury report to our picks changing, then cut them.
5. Learn from misses: sort each loss into minutes, role, blowout or bad luck, and fix only what repeats.

Never a gap
6. A gap alarm: a game near its start with no picks, no parlays or no SGPX tells the owner before a reader sees it.
7. A "something looks off" button that sends the page, the time and a picture.

More people
8. Free game preview pages made to be found in a search, each with one real pick and its result afterwards.
9. Last night's card, win or lose, ready to post each morning in one tap (extends the Social kit).
10. The first minute: a new visitor sees one real pick, why, and our true record before any sign-up.
11. See where visitors leave, counted on our own server with no names kept, and fix the worst page first.
12. Bring a friend: both get free days (the owner's call, it touches billing).

Runs better
13. Updates with no restart, so a fix can go up during games.
14. A private copy of the site to look at a change on before it is live.
15. Shorter test runs: about 30 to 45 minutes each now.
16. Loading time measured on readers' real phones, with a limit no page may pass.
17. A practice restore of the backups.

Feels better
18. The site opens where you left it: league, page, place on the page.
19. Every screen works with one thumb; the main buttons are in its reach.
20. Pages that never jump while they load.

Suggested start: 6, 1, 8, 13, 2.

The owner on the third round: "I like all of those. So save everything on the list ... but think deeper." (Liked, for the
list. Anything that changes which picks post, or billing, is still asked first.)

## Fourth round, deeper (31 December). Ideas only; check what exists first

Where better picks would really come from
1. The slow book. Our stored prices say which book moves last, by league and kind of bet. When the others have moved and
   one has not, that is the pick, and that is where to bet it. Test on the stored history first; stay in the odds budget.
2. The night as one portfolio. Add up what rides on each player, game and story across every pick and parlay, and cap it,
   so one bad game cannot sink a night. Later SGPX can now put one leg on four of a kind: start there.
3. Where the error is. Split each league's misses into playing time, rate and matchup, then work only on the largest.
4. Knowing when we do not know. A new team, a first start back, a backup quarterback: say "we know less here" and ask
   more of the pick before it posts.

Why people would come, and come back
5. One card at one time. The same hour every day, three picks, the same look; the next day at that hour, how they did.
6. Beat Qellys. A free public season: anyone calls our picks right or wrong, one table. No prizes. Builds on "You vs the
   model".
7. Every shared link shows its own pick and, later, its result in the picture the chat app draws.
8. A small live card other people can put on their own site or page, with a link back to us.

Why it would not break
9. The dress rehearsal. Replay a real past day, sped up, on a private copy before each update: every league, every start
   time, midnight and New Year. Both of 31 December's faults (no late SGPX, a date a day ahead) would show there.
10. One number, one place. Each figure worked out once and read by every page, and a nightly check that no two disagree.
11. A second source for everything that matters, used by itself when the first is late, and the page says so.

Keeping it simple
12. Every feature earns its place. Count what gets used; each season fold away what does not (the owner decides).

Suggested start: 9, then 1, then 2, then 5.

The owner on the fourth round: "I like those as well. Add those to the ideas."

## Fifth round (31 December): keeping people, and a big moment for every sport. Ideas only; check what exists first

The owner: "user retention, keeping users on the site, maybe scanning users' data to figure out like best time to send
notifications ... a March Madness feature ... and for playoffs for each sport".

Keeping people
1. Alerts at your time: learn from when a person opens the site and which alerts they tap; start from game times.
2. Only your teams, players and leagues, learned from what you open, and changeable by you.
3. An alert budget: a few a day at most, ranked; one never tapped goes quiet by itself.
4. Alerts worth opening: a leg's player ruled out, a better price on a saved pick, your parlay down to its last leg.
5. "While you were away": how your saved picks did, what changed, what is next, in one screen.
6. The first week: day 1 a pick and why, day 2 how it did, day 3 follow a team, day 7 your week.
7. Your own week every Monday: saved picks, best call, worst call.
8. Who is drifting: a regular who stops gets one useful message, not a stream. Count who returns after 1, 7, 30 days.
9. Between seasons: when a person's sport ends, show when it returns and the one they would like next.
Rules for all of it: off switch and "why am I getting this" on every alert, quiet hours, what we learned shown and
erasable, kept on our own server and never sold, no alert that urges a bet after a loss, no streak for betting.

A big moment for every sport (one event page built once, dressed for each)
10. March Madness: fill a bracket beside ours, live as games end; upset finder; each team's path; "who is still alive";
    a daily card of the day's games; conference tournaments the week before. Ready by Selection Sunday, 14 March.
11. NFL playoffs and the Super Bowl: a page a round; a Super Bowl hub with every prop by player and a party sheet of
    yes/no questions to play with friends, free.
12. College football playoff: the same page for the title game.
13. NBA and NHL playoffs: a page a series: chances after every game, what changed since the last one, who guards whom,
    the tired team, the goalie's run.
14. MLB October: starters lined up through the series, bullpens' rest, the chance after each game.
15. WNBA playoffs, and UFC big cards: a fight-week page. March Madness has a women's bracket too, if our data allows.
16. Trade deadlines and drafts: what a move changes for both teams' players, within minutes.
17. A year calendar of all of these, each with a date to be ready by, so none is rushed.

Suggested start: 17, then 11 (soonest), 10, then 1 with 3 and its rules.

The owner on the fifth round: "Yes, I like all those ideas. Add those to the list as well."

## Sixth round (31 December): fantasy legacy, what others have, what nobody seems to have. Ideas only

The owner: "connect your fantasy accounts and it'll show all your past fantasy leagues and scores and where you did good
and bad and your legacy score ... what other sports sites have ... that we're missing ... and also ideas that sites don't
have". Have already: Sleeper leagues read with no login; ESPN (public leagues) and Yahoo (their own consent page) readers
written 15 August (docs/FANTASY_PLATFORMS.md; check whether either has been run for real). No past-season history found in
the code. Others doing it: League Legacy (Yahoo, Sleeper). Never ask for another site's password or cookies.

Fantasy legacy
1. Your whole history: every league and season in one place: record, titles, playoff trips, points.
2. A legacy score from 0 to 100 with its parts shown: titles, finishes against league size, points against the league's
   average, seasons played. Luck kept apart.
3. Good and bad: best and worst draft picks, trades a season later, points left on the bench, waiver wins.
4. Lucky or good: your record had you played everyone every week.
5. Rivalries: head to head with each friend, biggest win, worst loss.
6. A league trophy room with all-time records, and one picture to send the group chat (one person brings ten).
7. What your habits cost you, used next season: "you draft quarterbacks two rounds early". Ties to the draft page.
Order: Sleeper first (each season names the one before it, to confirm), then Yahoo, then ESPN public leagues.

What others have
8. Bets arriving by themselves from the sportsbooks (Pikkit, Action Network's BetSync, Juice Reel). Ours are saved by
   hand or from a slip. Needs a paid go-between or a book login, so not now: first make the slip picture one tap.
9. A public page for each member's record, if they turn it on. 10. Following other members. 11. A group room for a few
   friends with its own table. 12. A real app in the stores (costs money; the owner's call).
Read docs/COMPETITIVE_RECIPE.md first and refresh its comparison: it dates from August.

What we have not seen elsewhere (two quick searches, not proof)
13. Fantasy and bets on one screen: the players you need tonight, and where a bet and your lineup pull apart.
14. "Should I still take it?" Any pick at the price you see now: yes, no, or wait for this number.
15. Your betting twin: what you are good and bad at from your own saved bets, and "skip these".
16. The argument: for each big pick, the best case against it, as strong as the case for.
17. Time machine: any past date as the board stood then, with how it ended.
18. A season of receipts: every pick's time and price locked when posted, so anybody can check nothing was changed.

Suggested start: 1 to 6 on Sleeper as one piece, before August's drafts; 14; 13.
