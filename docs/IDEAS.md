# Ideas — what this site could add next

Ethan, 2026-08-20: *"think of more ideas to add to th website."*

Written as a working list, not a wish list. Every entry says what it is,
**what it would be built from**, and what it costs — because the ideas
that die here are the ones that need data we do not have, and it is
cheaper to find that out in a document than in a branch.

Ordered by *value per unit of work*, not by size.

---

## 2026-12-09: the December audit's ideas (docs/QELLYS_FULL_AUDIT_PROMPT.md, section 9), scored

Each scored value (1 to 5: how much it helps a member win or trust the site) over work (1 to 5), checked first against
what the site already has. Ideas that touch picks are built behind flags and measured before they move one.

| # | Idea | Already in the site | Built from | Value | Work | Score | Next |
|---|---|---|---|---|---|---|---|
| 9 | Beat-the-close receipts | **Built:** the Record's settled rows say "closed" with the closing price where captured, and a CLV chip, "beat close" on a loss that beat it | ledger `closing_odds`, `clv`, `process` | 3 | 1 | done | none |
| 5 | Confluence meter | the reads are on each pick; no count | H6 (`homecheck.py signals`) | 4 | 2 | 2.0 once H6 holds | waits on H6's read |
| 12 | Ask the record | **Built 9 December:** Ask's `our_record` cuts the settled picks by rest (a back-to-back's second night, one day off, two or more), side, price band and book, narrowed by market and side (ledger.record_split, fixed buckets, never a query of Ask's own). Home and away is not journaled per pick | askbot, the journal | 4 | 2 | 2.0 | done; home and away once the journal keeps it |
| 4 | Safer line | **Built 9 December:** every Edge prop pick shows "Safer:" the same player's same side at a number that wins whenever the pick's does, off the Most Likely board (its likeliest line under its price cap, our chance there), the one nearest 75% at -200 or shorter and 65% or more (js/app.js saferLineOf); shown, never staked or journaled | the Most Likely board's rows | 3 | 2 | 1.5 | done; read whether members take it (the Bet it taps) once the Edge page logs them |
| 11 | What the model learned this week | **Built 9 December:** What's new opens with "This week in the models": the seven days to the log's newest entry, how often the numbers moved and in which league, what was fixed, refused and shipped, and each model change by its title (js/more.js weekNoteHTML), written from the entries alone | the change log | 3 | 2 | 1.5 | done; the record's week beside it once the scoreboard's weekly read is pasted |
| 6 | Live parlay sweat and hedge helper | **Already built (found 9 December, checking before building):** a followed slip on the Live tab carries the sweat meter, the hedge plan on the deciding leg (stake and hedge price typed in, both outcomes and the lock printed) and the cash-out check against our live chance for the rest (engine/slipgrade.hedge, cashout; js/slip.js hedgeHTML, cashoutHTML). The site's own journaled parlays on the sweat view show their live joint | sweat, slipgrade | 4 | 3 | done | none: the score above was written before it was found |
| 1 | How this loses | **Built 9 December:** under each of the board's picks on every football, basketball and hockey Sim Game, the two game scripts it loses in most beyond its own average (who leads at the half, or after the first period, and by how much; over or under the total), each with how often it comes up and how often the pick loses in it, counted off the same 10,000 games as its share (engine/losepaths; js/simgame.js losesHTML). Ranked by the losses beyond the pick's average, not the plain count, which named the game's commonest script for every pick | the sims' own games | 5 | 4 | done | the filter: H20 (`homecheck.py losepaths`) reads whether a pick whose game's likeliest script loses it lands below the rest; shadow first, the owner's call |
| 7 | Live alerts that matter | **Built 9 December:** beside big moments, kickoffs, finals, lineup pushes and "Close:" (a leg all but won), a followed ticket's leg we had at half or better before its game and a quarter or less now pushes "Slipping:" once a ticket, saying "a blowout late, so the starters' minutes are in doubt" where the margin and the clock say so (engine/slipwatch SLIP_CHANCE, BLOWOUT; pushmine.bet_slipping), to the phones that asked for their bets | slipwatch, proplive | 3 | 3 | 1.0 | a goalie pulled, named, once the live feed says it |
| 10 | Your edge map | **Built 9 December:** "You vs the model" ends with Your edge map, each league and market a member has three settled calls or more in, by stance, from every settled call (engine/tailfade.edge_map, js/app.js tfMapHTML) | the member's own calls | 3 | 3 | 1.0 | the feed leading with a member's best rows, once enough members have them |
| 13 | Social kit for the owner | **Built 9 December:** the owner's desk carries a Social kit: a league's Pick of the Day, a win from the record's latest night (biggest first) and the record's week book by book (every book that settled, the losing ones too, units first, never added up), each a 4:5 Instagram post, and a 9:16 reel cover that names the series and the date and never a pick, its words inside the square the grid shows; in the cards' Night Form, branded Qellys Book, signed Zeno, @Zenos_props, drawn on the phone and handed to its share sheet (js/owner.js skPostCanvas, skReelCanvas; app.js exportCard) | og-card, the record, the day's top pick | 3 | 3 | done | read on the owner's phone which he posts; a story frame (9:16 with the pick) only if he asks |
| 2 | What-if Sim | the sims and the scenario engines (qbscenario, the NBA's vacancy) | simgame, qbscenario, engine/nba/vacancy | 4 | 5 | 0.8 | precompute "if X sits" for each game's top three players first |
| 8 | Bet now or wait | the line history and CLV | H15 (close movement) | 3 | 4 | 0.75 | waits on H15 |
| 3 | Watch the pick hit | | the sims' plays | 2 | 4 | 0.5 | |
| 14 | Found while doing the work | the Live tab carries every bet in the owner's order (built 9 December); a member's slip prices its posted ticket (built 9 December) | | | | | |

---

## 2026-11-14: knowing what a user bet elsewhere — what is possible, and what is not

Ethan: *"I want to see if we can track what apps they use on their phone
and what they do on the apps ... say if a user went on DraftKings and
placed a bet on college football without checking Kelly's book. In return,
we could then send them a notification about college football."*

The goal is right and worth building toward: **catch a user betting a sport
they did not check here, and bring them back to it.** What is written down
here is the line between the version that is possible and the version that
is not, so it does not get re-opened later by someone who has not seen it.

**NOT POSSIBLE, and not a matter of effort.** An app cannot see what a
person does inside another app. iOS and Android sandbox every app from
every other — our app has no API, private or public, that reports "this
phone opened DraftKings" or "this phone placed a bet there." The only ways
to get that signal are the ones a malware vendor uses: a VPN or "root
certificate" that decrypts the phone's traffic, an accessibility-service
keylogger, or a jailbroken device. Each is a store-ban and, for betting
data, a privacy-law violation (GDPR, CCPA, and the state gambling
regulators we would need a licence from). We will not build, buy, or
integrate any of them, and this entry exists so the idea is not re-attempted
in that form. Covertly watching what a person bets elsewhere is surveillance,
not a feature.

**POSSIBLE, and genuinely useful — with the user's own consent, which is
the whole product, not a formality.** Three buildable paths, best value
first:

1. **Bet-slip share-in (ships on what we already have).** We already
   register as an iOS/Android share target and parse a shared slip
   (`web/sw.js`, the share-a-slip work of 2026-10-24). Add: when a user
   shares a DraftKings/FanDuel slip *into* our app, read the sport off it,
   and if they never opened our board for that sport this week, offer "want
   our read on college football next time?" — opt-in, from a slip they
   chose to hand us. No tracking; the user brings the data. *A day on top
   of the existing share target.*

2. **Sportsbook account link (OAuth where it exists, else manual).** A few
   books expose a read-only bet-history API or a "connect your account"
   OAuth; most do not. Where one exists, a user who links it (their choice,
   revocable) lets us see *their own* graded bets, which also sharpens their
   Record page. The nudge — "you bet three college games last week and
   checked our board for none of them" — then runs off data they handed us
   about themselves. *Scoped per book; start with one that has an API.*

3. **"What did you bet this week?" the user fills in.** The least
   technical and the most honest: a weekly one-tap check-in where the user
   logs what they bet and where. It feeds the same nudge and the same
   Record page, and it needs no integration at all. Low effort, and it is
   the fallback every serious money-management app (the ones Action Network
   and others ship) actually relies on, because the covert version does not
   exist for them either.

**The rule for all three:** the user turns it on, sees exactly what we
read, and can turn it off and delete it. That is not a tax on the feature —
it is the only version of the feature that ships, keeps us in the stores,
and keeps a gambling-adjacent product on the right side of the regulator we
will answer to.

## 2026-10-27 (later): sweat it, find it, keep coming back — round three

Ethan: *"think of more ideas and build them all too."* Every idea on the
list before this one is built (runbook FI to FM). This round, chosen for what
a bettor does next on this site and what would bring them back tomorrow, each
built from data the site already holds:

1. **What has to happen.** **BUILT** (runbook FO). Under each live leg of a saved ticket on the Live
   tab: "Needs 79 more · on pace for 262" (an under: "Can give up 78 more"),
   from his number so far and how much of the game is left; Ask reads the
   same when you attach your bets. Built from: engine/sliplive's `current`
   and `share_left`. Small.
2. **Streaks.** **BUILT** (runbook FO). "🔥 5 straight" on a prop row when he has cleared tonight's
   number in each of his last four or more games (Outlier's streaks). Built
   from: the games the hit-rate chips count. Small.
3. **Our parlay, in your slip.** **BUILT** (runbook FO). Each of the engine's parlay tickets gets
   "Load into my slip": the legs land in the slip in one tap, priced and
   ready to send or copy. Built from: the slip and the tickets on the board.
   Small.
4. **The line's path.** **BUILT** (runbook FO). Ask's price card draws the line since it opened as a
   small chart, not only "262.5 at open, 259.5 now". Built from: line_shop's
   `line_since_open`. Small.
5. **Ask about your teams.** **BUILT** (runbook FO). The paperclip offers "My teams and players"
   (the ones you follow): "What's on for my teams tonight?" is answered for
   your teams. Built from: settings `teams` and your player watches. Small.
6. **Your stake, filled in.** **BUILT** (runbook FO). Track it starts at your unit times our stake
   for the pick when you have set a bankroll. Built from: the Bankroll page's
   unit and the pick's `stake_units`. Small.
7. **What brings you here?** **BUILT** (runbook FO). One tap on the sign-up page (Live games, our
   picks, fantasy, tracking my bets) and a new account lands there. Small.
8. **Keyboard shortcuts on a computer.** **BUILT** (runbook FO). `/` search, `a` Ask, `1`–`7` the
   leagues, `?` the list. Small.
9. **Your week, by push.** **BUILT** (runbook FO). Monday morning, for an account whose phone gets
   its bets: last week's record, what it made or lost, and the best win, off
   the My Bets the account already keeps. Built from: the account's My Bets
   copy and engine/pushmine. Small to medium.

---

## 2026-10-27: act on what you read, and the lights on — next, ranked

Ethan: *"think of any other ideas where we should be looking at and do it as
well"*, then *"we can use more colors ... animations and glowing shit."*
Looked at for it: FanDuel's AceAI (adds to the slip, keeps context), Action
Network's Playbook (pre-filled slip, line compare), Rithmm, Gambly (line-move
alerts), RotoBot (fantasy and betting), Outlier and Linemate (L5/L10 hit
rates), PrizePicks, Underdog, Sleeper, Apple Sports. Built today: Ask shows
its work (runbook FH); an Ask answer you can act on, add to slip, track it
(followed live, settled off the box score, "your bet is on" by push) and
watch (FI); every league its own colour, glow and motion (FJ). Next, best
value per unit of work first:

1. **Ask reads your open bets, when you attach them.** BUILT 2026-10-27
   (runbook FK). "How's my parlay
   looking?" with the box's numbers: the paperclip offers My open bets, and
   only what is attached goes with the question. AceAI knows your bets
   because it is the book; this works for every book. Built from: My Bets
   (the page's own copy) + engine/sliplive. Small to medium.
2. **Ask from anywhere.** BUILT 2026-10-27 (FK) on the fantasy player card,
   the one door that had none (the prop page's Ask was already there). An Ask door on every player row (fantasy rows,
   Over/Under, Most Likely) with the right question filled in ("Should I
   start Gibbs this week?"). Built from: the prop page's Ask attach, which
   already exists. Small.
3. **A price watch.** BUILT 2026-10-27 (runbook FM), from Ask's price
   card. "Tell me if this moves past −120" from Ask's price
   card or a prop page: Action's Line Watcher, Gambly's alert. Watches are
   player, team or edge today; a price is a fourth shape the feed's
   line_move events already answer. Medium.
4. **A win celebration.** BUILT 2026-10-27 (runbook FL). Confetti and the payout when a tracked bet
   settles a win on the Live tab or in My Bets (Underdog, Robinhood). Built
   from: slip.js settleOne and the stadiums' fireworks. Small.
5. **Team colours on every game card.** BUILT 2026-10-27 (FL), on the
   board's game cards. The two teams' colours along a game
   card's top edge and its scoreboard (Apple Sports). Built from: the team
   colour table applyTeamColors reads. Small to medium.
6. **Hit-rate chips on every prop row.** BUILT 2026-10-27 (FL), on the Edge
   rows, Most Likely and Over/Under. L5, L10 and the season against the
   line as three chips on the Over/Under list (Outlier, Linemate). Built
   from: the logs every prop row already carries. Small.
7. **Numbers that tick.** BUILT 2026-10-27 (FL) for a saved ticket on the
   Live tab; the live scores already did. Live scores, the record's units and a ticket's
   standing roll to their new value rather than swapping (count-ups exist
   for the record's first draw). Small.
8. **Your starters on tonight's board.** BUILT 2026-10-27 (FM), on the
   linked league's desk. On the fantasy My team tab, the
   starters with props tonight, our side and chance for members, a count
   for free accounts. Built from: the linked roster + the board. Medium.

---

## 2026-10-25 (later): the way in and the way up — next, ranked

Ethan: *"go deeper on the free paid wall ... look at other apps ... we can
show our paid features on the sign up site."* Built today (runbook EM): an
account to use the site, the sign-up showing tonight's locked picks, Free
beside Member, the last graded pick, the plans and the trial's days; the
offer once after a new account's teams; Get picks in the top bar, a members
strip on Live, locked tabs that say what they hold. Next, best value per
unit of work first:

1. **The trial reminder the timeline implies.** BUILT 2026-10-26 (step
   198, engine/trialnote): one email about a day before the charge — when,
   what, and Manage billing → Cancel — and the same line on Live while the
   trial runs. No push: the phone's permission was given for games, not
   for billing.
2. **Win-back on a lapse.** BUILT 2026-10-26 (step 199, account.js
   pwSinceHTML): the plans page's lapse notice carries the Record curve's
   numbers since the plan ended, win or lose, once five have graded.
3. **"What brings you here?"** BUILT 2026-10-27 (round three, runbook FO):
   one tap before the form, Sleeper's first question — Live games, our
   picks, fantasy, tracking my bets — and the landing follows it.
4. **True social proof.** BUILT 2026-10-26 (step 200, engine/firstlook
   proof): accounts made this week and pages in game rooms right now under
   the first screen's promise, each left off under its floor (25 / 10).
5. **Picks on your teams, as a count.** The offer and the Live strip say
   "4 of tonight's picks are on teams you follow" — the private board
   against the account's watches, a count and never a pick. Small; your
   call, since a count by team says a little more than a count by league.
6. **Yearly at month two.** BUILT 2026-10-28, OFF until runbook FY: a
   monthly member past their second bill (Stripe's own start date, kept
   from the subscription updates) sees "Save $75 a year" once on Settings →
   Plan; the switch is Stripe's portal confirming it
   (subscription_update_confirm). On when Ethan allows plan switching in
   Stripe's customer portal and sets QB_YEARLY_OFFER=1.
   engine/billing.yearly_offer / open_yearly_switch, js/account.js
   yearlyOfferHTML.
7. **Not today? Keep the door open.** BUILT 2026-10-26 (step 201,
   account.js pwLaterHTML): under the plans page's two cards, signed in,
   where alerts work — with its own Turn off.
8. **Passkeys.** BUILT 2026-10-28 (step 235, runbook GA): Settings →
   Passkeys adds one (Face ID, Touch ID, a fingerprint, Windows Hello) to
   a signed-in account, and "Sign in with a passkey" on the sign-in card
   uses it: no password and no text. Every check of the WebAuthn spec on
   the server, the P-256 and RSA signatures in plain Python (the box has
   no crypto package), our challenge once in three minutes, the person
   verified, a count that moved on. Not inside the iPhone app yet: its
   web view needs Apple's passkey entitlement for the site first.
   engine/passkeys, server.py _passkey, js/account.js pkHTML.
9. **Gift a month.** BUILT 2026-10-28, OFF until runbook FZ: Settings →
   Gift a month, $25 once on Stripe's Checkout, a code like GIFT-7KQ2-M9XR
   to send, redeemed in the Redeem a code box for a month from that day.
   Minted only on Stripe's word (the signed webhook, or the buyer's return
   trip read back from Stripe), one session one code, and never a plan for
   the buyer (the subscription return check now refuses one-time and gift
   sessions). engine/gifts, js/account.js giftHTML. On when
   STRIPE_PRICE_GIFT names a one-time $25 price.
10. **One free pick a day — your call.** A random one of tonight's (never
    the best), opened for free accounts 15 minutes before its game, the
    way most pick apps let a stranger taste the product. It makes a paid
    pick visible without paying, which the site has never done.

---

## 2026-10-25: the live game as a place to be — next, ranked

Ethan: *"keep diving deeper into that ideas ... think of things that I
haven't told you and that I haven't thought of."* Built today: your players
live on one strip, on the iPhone widget and the lock screen; big-moment
alerts; Call it on every live game (at-bats, drives, baskets, shots); your
ticket in the game's chat; the chat out of the corner and rebuilt; while
you were away; the game in 30 seconds. What comes next, best value per unit
of work first, each with what it is built from:

1. **Spoiler guard for TV delay — BUILT 2026-10-25 (runbook EL).** "Watching
   on TV? Delay" holds the game page and its chat back 10, 30 or 60
   seconds. The push alerts are the box's and are not held; holding them
   would need the delay on the account, read by engine/pushmine.
2. **The house posts the moment.** BUILT 2026-10-26 (step 202,
   engine/housepost): a play rated 8+ goes into its game's chat from the
   site's own account, on the play's thread, six a game at most.
3. **Call it ladders and badges.** BUILT 2026-10-26 (step 203): This week
   and Season ladders on the Call it card (ten graded calls to stand on
   one), a flame from three in a row beside a handle in the chats, and a
   share at every five in a row.
4. **The room against the math.** BUILT 2026-10-28 (runbook FS): the
   who-wins vote charted through the game against the live win chance,
   dashed in sky on the game page's win-chance chart, and "the room had
   CIN at 30% when the math had them at 70%" where they were furthest
   apart. engine/gamechat chat_vote_marks, a mark a minute at most;
   js/detail.js pbpRoomLine.
5. **What has to happen.** BUILT 2026-10-27 (round three, runbook FO):
   under each live leg of a saved ticket, one sentence from the box: "Chase
   needs 14 more yards; he's at 9.7 a catch tonight." Free (box facts); the
   chance stays the membership's.
6. **Recap by push.** BUILT 2026-10-26 (step 204, engine/finals): the
   final, the play of the game and the best line (the page's own words),
   on a new "Final scores of games I follow" switch.
7. **Your fantasy lineup, live.** BUILT 2026-10-28 (runbook FU): with a
   Sleeper league linked on the device, the Live tab opens on the matchup
   as it stands (points, projected finals, the win chance; the desk's
   `live=1` answer, once a minute while a game is on), and the starters'
   lines join the Your players strip with their fantasy points so far,
   looked up by name and never kept (engine/yourplayers `lineup`, js/chat.js
   ffLiveLoad). Sleeper only, as the desk's live matchup is (engine/fantasy_live).
8. **Watch-party rooms.** BUILT 2026-10-28 (runbook FW): a fourth tab in
   the game chat, Watch party: start one, Invite sends a link that opens
   the game with the party on (app.js openPbpHash hands it to the chat),
   and its messages are its members' alone, under the room's own rules.
   engine/gamechat party_create / party_join / party_view, chat_msgs.party;
   js/chat.js chatPartyHTML.
9. **Spoiler-free later.** BUILT 2026-10-28 (runbook FT): "Watching
   later? Hide the score" on a game's page saves it for later on the
   device for up to 36 hours: its page is a veil with "Show the game",
   and the game cards, the photo's board, the Live tab's card and feed,
   the home deck, both game pages (no score, no bases, no chat), the Your
   players strip and the bet slip show no score for it. A tracked bet on
   it keeps its ticket and moves with the clock, but its number, verdict
   and live chance wait (app.js spoilRow). js/detail.js pbpSpoilHTML,
   app.js spoiledG. Phone alerts come from the box and are not held.
10. **Crew watch.** BUILT 2026-10-28 for the NFL (runbook FX): on a live
    or finished NFL game's page, the flags thrown so far (every play the
    file marks a penalty on), the pace once a quarter is played, and the
    referee's games' average beside the league's (engine/nflrefs, on the
    board's game), with the report's caveat. js/detail.js pbpCrewHTML. And
    baseball's plate umpire, live (pbpUmpHTML): every called pitch the
    league's tracking located, against the rulebook zone with the batter's
    own top and bottom, the misses and whom they went against. No season
    norm beside it: nothing here keeps a season of an umpire's calls.
11. **Trivia in the stoppages.** BUILT 2026-10-28 (runbook FV): at a
    timeout, the two-minute warning, the clock run out, a held scoreboard
    (halftime, the end of a period) or between innings, one question off
    the two teams' season logs on the game page, above Call it: who leads
    a team in a stat, or who has the most of four across both, answered
    once by a free account, then the right name and the room's split.
    engine/trivia (stoppage, bank, ask, answer), js/detail.js
    pbpTriviaHTML; on the game's card rather than in the chat's stream,
    where four buttons and a split read better than replies.

---

## 2026-10-24: from other apps, for the stores — ranked

Ethan: *"think like an app developer, think like a website developer ...
look at other apps and look how they function and run and look at cool ideas
and tools that can make our app better."* Looked at: Apple Sports (praised
for restraint and speed; its standouts are widgets and Live Activities),
Action Network (line alerts — "Line Watcher" — and automatic bet import),
and what an installed web app can do now. Built today from this list: the
app-icon badge, the share-a-slip target, push alerts, the first screen that
holds still, Liquid Glass on the Duo. The rest, best value first:

**Run better**

1. **Shell from the cache, data from the network.** The service worker
   fetches the app's own code network-first, so an installed app on a weak
   signal waits for the network before it shows anything. Store apps open
   instantly from what they have and update behind. The boards and prices
   stay network-only (sw.js's first two rules); only the code would come
   from the cache, refreshed in the background, renamed on every deploy by
   the VERSION hash already there. *Half a day; the biggest felt speed-up
   left for the store app.*
   **BUILT 2026-10-24** (sw.js `appMode`, register-sw.js): an installed app
   keeps every file of the version and opens from it with no signal; a tab
   keeps the shell only. tests/test_the_app_opens_offline.py.
2. **Split app.js further.** Measured today: evaluating it is a ~270 ms
   freeze at phone speed, on every first visit. Rocket Radar moved out
   today (~7 KB gz). Next, by size: the Fantasy room (draft kit, mock draft,
   usage: ~20 KB gz), the account and paywall pages, the team pages — each
   loaded the first time it opens, as the Feed and the Toolbox already are.
   Target: under 400 KB gz. *A day or two; tests read the moved code.*
   **BUILT 2026-10-24, first cut**: the Fantasy room (186 functions, 4,412
   lines) and its styles moved to fantasy.js/fantasy.css, the meme pages'
   styles to memes.css: app.js 494 → 451 KB gz, a first visit 620 → 570.
   Under 400 still wants the account pages and team pages next.
   **BUILT IN FULL the same night**: the Record page, the game, pick and
   play-by-play pages, the account pages and the More menu's rarer pages
   each load the first time they open (record.js, detail.js, account.js,
   more.js; app.js loadRoom, with a reload rather than a mix of versions
   when a new one is out): app.js 451 → 284 KB gz, a first visit 570 → 399.
   tests/test_a_room_loads_when_its_page_opens.py.
3. **The first game's stadium photo** is the largest thing on the first
   screen and lands last (3.3 s on a slow phone). Preload it as soon as the
   board says which it is, or paint a 1 KB blurred copy first. *An hour.*
   **BUILT 2026-10-24**: the first card's photo is `fetchpriority="high"`,
   the rest lazy.
4. **Style recalculation** is the next cost after the script (0.6 s at
   phone speed): the stylesheet is 463 KB before trimming. Split the lazy
   pages' styles out the way gamecast.css is, and drop selectors that match
   nothing (Chromium's coverage tool lists them). *A day.*
   **PART BUILT 2026-10-24**: 336 rules moved out with the Fantasy and meme
   pages. Dropping unmatched selectors is still open.
   **BUILT 2026-10-25**: each room's styles moved out with its code
   (css/record.css, detail, account, more): styles.css 73 → 57 KB gz, a
   first visit 399 → 383 KB gz. Unmatched selectors: none to drop. The only
   ones that matched nothing were the chart library's own classes and
   colour classes built at run time. tests/test_a_rooms_styles_are_its_own.py
   keeps each room's sheet to classes only that room draws.
5. **Brotli** instead of gzip for the trimmed files: ~15% fewer bytes. Caddy
   needs a plugin for it, or the files pre-compressed at build. *An hour on
   the box.*
   **BUILT 2026-10-24, as zstd** (stock Caddy has no Brotli; zstd beats
   gzip and Caddy encodes it itself): `encode zstd gzip`, and level-9 gzip
   twins written beside the trimmed files (engine/shrink) and served
   pre-compressed. Live once the Caddyfile is installed (runbook DN).

**Look**

6. **Liquid Glass for the iOS app itself**: a floating capsule tab bar (iOS
   26's own look) and glass sheets for the More and Bet panels — the Duo's
   material, carried to every iPhone in the store app. *Half a day.*
   **BUILT 2026-10-24**: the iOS build and an iPhone Home Screen app float
   the tab bar as a glass capsule; the More and Bet sheets are glass on
   touch screens. No blur. tests/test_the_iphone_app_wears_its_own_glass.py.
7. **A lock-screen-style "riding" pill.** The riding tray (bets on games in
   progress) as a Dynamic-Island-shaped pill pinned under the bar, live
   score inside. *Half a day.*
   **BUILT 2026-10-24**: a centred night-glass pill above the bar, its dot
   breathing for readers who allow motion. The real lock-screen version is
   item 11.
8. **Team colours for "my team".** Pick a club in settings; its colours tint
   the bar, the glass rim and the Live disc. *Half a day.*
   **BUILT 2026-10-24**: Settings → Team colours (off by default): the bar's
   edge, the Live disc and the lit tab, the team you follow in this league.

**Features other apps have**

9. **Watches by push** (Action's Line Watcher). The Alerts page already
   matches player, team and edge watches against the feed
   (engine/alerts.py), and phones can now be knocked. A watch that fires
   becomes an alert for the member who set it. *A day; paid members only,
   the feed is a paid file.*
   **BUILT 2026-10-24** (engine/pushmine): the member's own words and a
   count, never the pick; members only; quiet hours held.
10. **Your own bets by push**: your game is starting, your bet just settled.
    Needs My Bets kept on the server for signed-in members (the account sync
    exists). *A day.*
    **BUILT 2026-10-24** for saved parlays (the slip watch already grades
    them every minute): on, last leg, settled. A bet logged by hand has no
    games to follow.
11. **iPhone widgets and Live Activities** (Apple Sports' two best things):
    tonight's top pick and the record on the Home Screen; a bet's game on the
    lock screen. Native code (WidgetKit, ActivityKit) in the iOS shell, fed by
    the same APNs key. *Several days, on the Mac; after the app is accepted.*
    **BOX HALF BUILT 2026-10-24**: /api/widget (engine/widgetfeed) and Live
    Activity updates from the slip watch (engine/webpush.apns_live). The
    Swift is written in deploy/ios/native, not compiled here; the Mac steps
    are in deploy/ios/README.md.
12. **Calendar**: an .ics feed of the games you have picks on. *Two hours.*
    **BUILT 2026-10-24** (engine/calfeed): Settings → Calendar, your teams'
    games and your open parlays' games; the address is the key.
13. **The record offline**: record.json and My Bets readable with no signal
    (read-only, dated). *Two hours.*
    **BUILT 2026-10-24**: the Record page's copy is kept for no signal and
    says when it was kept; My Bets was already on the phone.

**Tools for building and testing**

14. **Real devices.** Nothing here can run Xcode, Instruments or TestFlight:
    those need a Mac and the Apple Developer Program, and they are worth it
    once you have both — TestFlight for a beta group, Instruments for the
    iPhone's own frame timings. For Android, Play's internal testing track
    and Firebase Test Lab's free tier run the TWA on real phones. Until then
    the nightly run opens every page in Chromium on five screen shapes and
    measures the first screen at phone speed.
    **WRITTEN UP 2026-10-24** in docs/APP_STORES.md, "Testing on real
    phones".
15. **Lighthouse in the nightly run**, beside the probe added today, so a
    slower night shows up as a number rather than a feeling. *An hour.*
    **BUILT 2026-10-24** (tools/lighthouse_check.py, the nightly run):
    baseline 67 on Lighthouse's phone setting.
    **2026-10-25**: accessibility, best practices and SEO are scored in the
    same runs, and the audit that night fixed what they found (the closed
    drawer reachable by keyboard, a skipped heading level, five pages whose
    name an element also had, so a link scrolled past the page's top; a
    page that shifted as it loaded). The new baseline: performance 81,
    largest paint 4.9 s, blocked 97 ms, shift 0, accessibility 100, SEO 100.


## The rule this list is filtered through

A feature earns a place only if its numbers can be **derived from
something we already hold or can legitimately fetch**. Anything whose
centre is a number somebody would have to invent belongs in the last
section, and stays there until the data exists.

That rule already killed three obvious ones: a "trade acceptance
percentage" (no proposal has ever been logged, so there is nothing to
fit), a "confidence score" on a projection (nothing fits it), and an
opposing-defence panel inside a draft (there is no opponent).

---

## 1. Auction values — SHIPPED 2026-08-26

**What:** a dollar figure per player for auction and salary-cap leagues,
which are a large minority of drafts and got nothing from the kit.

**Built from:** VORP, which we already compute. The standard construction
is real arithmetic, not a guess: total budget across the league, minus one
dollar per roster slot, divided across the sum of positive VORP. Every
term is ours.

**Cost:** small. One function in `fantasy_draft.py`, a column on the
board, a budget input on the page.

**Why it is first:** draft season is now, it is the only format the kit
cannot serve at all, and nothing has to be invented.

**SHIPPED**, as `engine/auction.py` and the draft kit's Snake/Auction
switch: a budget input, dollars in place of the VORP column on the
overall board and in the tier cards, and a bar showing where the room's
money goes by position.

Two things the estimate above did not see, both found by running it:

* **The baseline could not be borrowed.** Reusing the kit's VORP priced
  the top pick at $136 of a $200 budget, because the snake board
  measures against the best free STARTER — right for a snake, where you
  stream the wire, and wrong for an auction, where every bench spot in
  the room is bought. Auction values are priced against the last man
  DRAFTED (QB18 / RB54 / WR66 / TE18 in a standard twelve-team room),
  which is a whole module rather than the one function this entry
  predicted. The top of the sheet now lands around 30% of a manager's
  budget and a test refuses anything outside 15–45%.
* **The sheet has to balance.** Rounding each row on its own drifts, and
  values totalling more than the league can spend are wrong by however
  much they overshoot — you find that out in the last three rounds, with
  a roster you cannot fill. Whole dollars are handed out by largest
  remainder, so the priced players plus a dollar for every remaining
  roster spot come to exactly the money in the room.

What it deliberately does NOT do is predict what a player will GO for.
We have never logged an auction, so there is nothing to fit an inflation
curve to, and the panel says so.

---

## 2. Waiver-wire and streamer board — SHIPPED 2026-08-26

**What:** every week, who to add and who to start from the free-agent
pool — the question a manager asks fourteen times a season versus once at
the draft.

**Built from:** `fantasy_lineup.per_game` for the pool, the injury board
for who just lost a job, `preseason.camp_report`'s depth-chart diffing
(already written, already tracking daily) for who just won one, and the
game scripts for the matchup. All four exist.

**Cost:** medium. Mostly assembly.

**Why:** the draft kit is a two-week product. This is the one that keeps
somebody coming back every Tuesday from September to December.

**SHIPPED**, as `engine/waivers` and the Fantasy page's Waivers tab: the
two role-change lists (jobs vacated by an Out/Doubtful/IR skill player,
ranked by the share the beneficiary already holds; and the biggest
share JUMPS against a four-week baseline). The Sleeper add/drop pulse
moved in beside them — market attention and our own signal, same
question of two sources, and they frequently disagree.

DELIBERATELY NOT CLAIMED: availability. Without league sync (idea #7)
"free agent" is a guess with a number beside it, so the board measures
role change and says plainly that it cannot see your league. A test
pins the refusal.

THE STREAMER HALF SHIPPED THE SAME DAY: `waivers.streamers` joins the
usage rows to `fantasy.game_scripts` and ranks each position by share x
the market's implied team total, tilted by pass-rate over expectation.
It is a ranking of SPOTS and says so — there is no per-week points
model here, and dressing the number as one would be the invented
precision this project refuses.

QUARTERBACKS ARE NAMED-ABSENT rather than quietly missing: every share
in this data is targets or carries, which a QB has neither of, so his
row would score ~0 and rank last — an absent measurement reading as an
opinion. Streaming a QB is nearly pure team environment and needs a
depth chart to say who starts; guessing that is how a board recommends
a backup.

---

## 3. "What changed since you last looked" — ALREADY BUILT (noted 2026-08-26)

**What:** a single strip at the top of the board naming what moved since
the reader's last visit — lines that moved past a threshold, picks that
appeared or disappeared, players newly ruled out.

**Built from:** `odds_history` and `engine/linetape.py`, both live. The
reader's last-visit timestamp is a `localStorage` value.

**Cost:** small.

**Why:** the site currently answers "what is true now" and never "what is
different". Returning readers re-read the whole board to find the two rows
that changed.

**THIS SHIPPED and the entry went stale.** It is `freshBannerHTML` in
web/js/app.js — the last-visit clock in `localStorage` (`qb_seen_ms`),
the feed's events filtered to that gap, and a strip reading "Since you
last looked (2h ago): 3 edges appeared, 2 prices moved." It has company:
`applyFreshPulses` flashes the individual rows whose side, line, odds or
projection moved since the last poll, and the welcome-back banner names
bets that settled while you were away. Left on the list, it was two
hours from being built a second time — which is the cost of a roadmap
that does not get read back against the code.

---

## 4. Bet-slip export — SHIPPED 2026-08-26

**What:** a copyable summary of the picks a reader wants to place, so
they can key them into their own book without re-reading the board.

**Built from:** the recommended board.

**Constraint, and it is absolute:** this site takes no wagers. Not a
slip, not a "Place Bet", not a balance, no "To Win" figure. This is text
to copy, and the tests that forbid a betting interface stay exactly as
they are. If that line feels thin, do not build it.

**Cost:** small. **Value:** removes the most obvious friction between
reading a pick and acting on it.

**SHIPPED**, on both surfaces: the picks card and the parlay slip each
carry "Copy as text". The line held — no stake enters either export, so
no payout can be derived from one, which is a stronger promise than
forbidding the words; a test asserts the absence structurally.

ONE REFUSAL THE PLAN DID NOT ANTICIPATE: a leg priced off our own proxy
baseline copies as "no book price yet", and a parlay containing one
shows NO combined price. Text that leaves the site and lands next to a
real betting slip is the last place a placeholder should wear the shape
of a real number.

---

## 5. A public model-versus-market scoreboard — SHIPPED 2026-08-26

**What:** one page answering "does this thing beat the closing line",
cut by sport and market, with the sample size beside every number.

**Built from:** the CLV work already in the ledger and `engine/coverage.py`.

**Cost:** medium, mostly presentation of numbers that exist.

**Why:** it is the single most persuasive thing a paid product can show,
and it is persuasive precisely because it can come out badly.

**SHIPPED** as `engine/clvboard` + the Record page's "Model vs market"
room. Three rules make it worth trusting, and all three are about
declining to flatter:

* the SAMPLE SIZE rides beside every number (closes/settled per row);
* below `ledger.CLV_MIN_N` the row still SHOWS its average and refuses
  to CALL it — hiding a number until it looks good is the failure this
  page exists to refuse, so `ready` is a separate field from the value;
* a market with settled picks and NO stored closes gets a row saying it
  cannot be graded. That silent absence is precisely how the touchdown
  board hid a broken harvest for its whole life (found and fixed the
  same day, and it now shows here as 0-of-N until closes accrue).

It has its own three-column grid rather than the record board's
`.rb-row`, which is built for five and hides its CLV column on phones —
borrowing it put the verdict in the wrong slot and then made it
invisible exactly where it matters most.

---

## 6. Alerts that fire on a condition — SHIPPED 2026-08-27

**What:** "tell me when a line I care about moves past X", delivered to
the phone.

**Built from:** the Routines infrastructure and the push path already
wired for the nightly summary.

**Cost:** medium — the condition language is the hard part; keep it to
three shapes rather than building a query builder nobody uses.

**SHIPPED**, as `engine/alerts.py` plus a Watching card at the head of
the Alerts page and a count on the nav. Three shapes, exactly as
insisted: a player, a team, or an edge size.

**The shapes were not a language problem.** The entry expected the
condition grammar to be the hard part and it was not, because the shapes
are not free — each has to be answerable off a field `engine/feed.py`
already publishes, or a watch would be re-deriving what the board
already decided. That constraint picked the three. The team shape needed
one new field on the event (the digest held the row's team and dropped
it on the way out); the other two were already there.

**Matching is stateless and happens on read.** A watch is a filter over
the published feed, not a subscription that has to be delivered — so
nothing fired is stored, a watch added at noon applies to the whole
window immediately, one deleted stops mattering the same second, and the
alert list can never drift from the feed it came from.

**The trap was the edge shape.** An `edge_died` event is the moment an
edge stopped existing, and firing "6% edge" on it would be a
notification about the opposite of what was asked for. Two tests hold
that line.

**Delivery is honest rather than promised.** The push half of the
original entry is not possible here — see the Web Push refusal below —
and the page has always said it is not a push service. What a watch buys
is the count on the nav before you open anything, and your three rows
above the two hundred that are not yours. Email is the next honest step:
the nightly digest already runs and already has a mailer.

---

## 7. Head-to-head league sync — SHIPPED 2026-08-27

**What:** read the reader's actual league — their roster, their
opponent's, the standings — and answer start/sit against the team they
are actually playing this week.

**Built from:** the Sleeper public API, already fetched daily.

**Cost:** medium-large.

**Note:** Sleeper only. ESPN and Yahoo need session cookies or an OAuth
app, and this repo does not take credentials.

**SHIPPED**, as `engine/fantasy_h2h.py` plus a head-to-head panel and a
standings table on the League Desk. The desk answered every question
against the FIELD before this; a head-to-head league is one game against
one roster, and which start is right depends on the scoreboard as much
as on the projection.

The estimate said medium-large and the shape was the surprise. Reading
the league was the easy half — Sleeper's own `matchups/{week}` board
names the opponent and `settings.leg` names the week, so nothing had to
be guessed from a calendar. The half worth building was the UNIT: the
answer is a MARGIN with a spread around it, not two totals, and the
spread had to be measured. `fantasy_lineup.per_game` now carries `_sd`,
each player's own week-to-week standard deviation, with his position's
pooled spread standing in for anyone too thin to have one — a rookie
with two identical games would otherwise report certainty.

What falls out for free is the part worth reading: ranking bench swaps
by their effect on WIN PROBABILITY rather than on points reproduces the
advice every fantasy column gives — favourites want floors, underdogs
want ceilings — without anybody writing that rule down. The same roster
gets opposite advice at +12 and −12, and nothing in the module knows the
words favourite or underdog. Two tests run exactly that.

Two things in it are approximations rather than counts, and the panel
says both: the margin is treated as normally distributed, and the two
lineups as independent. When your quarterback is throwing to their
receiver they are not — and this app measures fantasy correlation
nowhere, so it is flagged rather than fudged.

---

## 8. A "why is this board empty" panel, everywhere — DONE 2026-08-26

**What:** every empty state names the reason and the fix.

**Built from:** the status fields already emitted (`odds_status`,
`injury_status` shipped 2026-08-20).

**Cost:** small, spread thin.

**Why:** an empty board and a broken board look identical today on most
pages, and the difference is the whole trust question.

**DONE.** `engine/census` gives NFL and CFB the funnel MLB and the hoops
boards already had — the two that were missing it, with a football
season opening. The football census counts the FIRST failing gate off
each row's own `checks` list (engine/rules.condition) rather than
recomputing the thresholds the way MLB's older one must, so it cannot
drift from the decision it explains, and an unnamed new gate renders as
itself instead of vanishing. CFB's board is game bets, whose rejections
carry a written reason rather than a checks list, so it buckets those
sentences through the same digit-stripping the hoops board wrote —
which now lives in `census.reason_key` and is CALLED by hoops rather
than copied.

---

## Skew-aware yardage distributions — the measured upstream fix, 2026-08-25

The first deep NFL calibration (81,000 settled games walked forward)
measured a bias ladder that is really a skewness ladder: passing yards
unbiased, receptions −0.28, receiving yards −0.56, rushing yards −0.98 —
a stated 50% landing at 27%. The cause is structural: `prob_over` prices
every market with a symmetric normal centred on the projection's MEAN,
and yardage-per-game is right-skewed — one 45-yard breakaway drags a
season mean above the median game, so most games land under it. The more
boom-driven the stat, the bigger the bias, which is exactly the ladder
the fit found. The same wound showed from a second angle the same day:
formfit's rushing dial pinned to its grid edge wanting maximum recent
lean, with its own warning that wanting more than the family allows
means a problem upstream.

**What holds the line today:** the calibration layer, which is the
designed absorber for exactly this and now carries the correction per
market, refit nightly. It is honest but blunt — one intercept per
market cannot vary with where the line sits relative to the mean, and
the symmetric tails still feed `proj_low`/`proj_high` and the sim lab's
redraw.

**The real fix:** price yardage markets on a right-skewed family
(lognormal, or an empirical quantile map fitted from the same logs the
calibration used — the data is already in history.db). **Built from:**
`engine/statmath.prob_over` grows a per-market family switch;
`logwalk`'s walk-forward is the free judge of whether it beats
normal+intercept out of sample. **Cost:** medium, and it is a
MODEL_ERAS entry when it ships — every claim on three markets moves.
Not a pre-Week-1 change; the calibration is the right risk this week.

---

## CFB closing lines — CLOSED 2026-08-26

The season-readiness audit made the nightly closing-odds harvest
journal-driven (engine/maintenance._harvest_targets): any night MLB or
NFL bets journal, their closes are harvested for exactly the markets
bet, and CLV + process grades accrue. CFB WAS the deliberate exception,
and the blocker was a TEAM MAP, not the API: the odds-history parsers
key every price through `SPORT_CONFIG[sport]["teams"]`, and CFB's map is
built at run time from the ESPN feed inside cfb_build — 134 schools is
the kind of table that rots on paper, so it was never hardcoded. A
harvest would have stored school names no settle pass could join.

DONE, and the fix was the one written here: `engine/cfbteams` persists
every name cfb_build resolves to `data/feedstate/cfb_teams.json`
(accumulating across builds, so the table grows into the season rather
than shrinking to whichever dozen schools played that night),
`oddshistory.teams_for` reads it PER CALL so a long-running process
cannot hold the empty map it booted with, and "cfb" is in
`_HARVEST_SPORTS` behind `_cfb_map_ready()` — no map, no spend.

TWO THINGS THE PLAN DID NOT SEE, both found while building it:

* **The free closes were never taken.** `engine/lineledger` writes game
  lines to `odds_history` on every build at zero credit cost, using the
  board's OWN abbreviations — so it never needed the name map at all.
  MLB and NFL had called it since it was written; cfb_build never did.
  Its moneyline/spread/total bets had therefore been settling with no
  close available even on days a harvest ran. That is now the primary
  CFB close path, and the paid harvest is the top-up for player markets.
* **`resolve_market_keys` dropped the scorer markets**, so a
  journal-driven harvest on any night an anytime-TD pick was journaled
  asked for a market key named `anytime_td` — which the API does not
  have. NFL was affected too and had been since the TD board shipped:
  the touchdown board has never had a closing line. Fixed by inverting
  the same scorer map the live parsers use.

---

## Web push — measured and refused, 2026-08-26; shipped without a payload, 2026-10-24

**2026-10-24: it shipped** (engine/webpush, engine/pushalerts, sw.js), for
the app stores — Ethan's call, the native feature iOS review asks for. The
refusal below was right about a push that CARRIES its words: those must be
ECDH-agreed and AES-GCM-encrypted to the browser. This push carries none.
The box signs an empty request (VAPID: one ES256 signature) and the phone's
service worker asks the site what to say over the site's own HTTPS. So of
the three primitives only the signature is needed; it is written out in
plain Python (RFC 6979 deterministic nonce, the RFC's own vector in the
tests, cross-checked against the `cryptography` package) and the box uses
`cryptography` instead whenever it has a working copy. What the key guards
is small — it can send our subscribers an empty knock — and it signs only on
the background cycle, never on a request a stranger can time.

The original entry, as written:


Roadmap #8 asked for it ("an edge alert that hits a lock screen") and it
is the one delivery mechanic that did NOT ship with the others, on
purpose rather than by omission. The Web Push protocol (RFC 8291/8292)
requires P-256 ECDH key agreement and AES-128-GCM payload encryption
plus ES256-signed VAPID tokens. **The Python standard library has none
of those primitives**, and this repo is stdlib-only by doctrine — the
alternatives are adding a crypto dependency (a decision bigger than one
feature) or hand-rolling elliptic-curve cryptography, which is the
single worst category of code to write yourself on a site that holds
accounts. What shipped instead covers most of the distance: the feed is
the alert stream, the return banner says what happened while you were
gone, and the PWA install keeps the site one tap away. If push is ever
worth a dependency, `pywebpush` + a `push_subs` table beside the
accounts is a two-day build on top of the feed that already exists —
the events are the hard part, and they are done.

---

## Referees — measured and refused, 2026-10-17

The officials were a data source the site had never read, and nflverse's
games file names every NFL game's referee. `refcheck.py` asked the only
question that decides whether they are worth wiring: does a referee's past
predict a game's total against the CLOSING total, or its margin against the
closing spread, in a season his estimate never saw? On 7,340 games (2015 to
week 4 of 2026): no. Held-out correlation −0.02 on totals and −0.01 on
margins at every shrink tried, and worse than predicting nothing in 8 to 10
of 11 seasons. The closing number already has whatever a crew does. Not
wired; nflverse fills the referee only after the game in any case. NBA and
NHL crews wait on closing totals the box has only just started keeping
(engine/lineopen); the same script shape answers them when there is a season.

## Team volume from the line — measured, small, recorded 2026-10-17

The loss autopsy names usage/volume the step most often wrong, so
`volumecheck.py` asked how much of an NFL team's volume the line knows
before kickoff. On 4,316 team-games (2016-2025), held out by season:
adding the line's implied team points and the spread to a team's own and
its opponent's recent volume cuts the error 0.5-1.5% (dropbacks better in
6 of 7 seasons, carries 7 of 7). Each implied point is about +0.4
dropbacks and −0.2 carries; each point of favour −0.2 dropbacks, +0.26
carries. The floor is high (about eight dropbacks a game whatever is
known), so the volume the autopsy blames is mostly the player's share, not
the team's total. Not wired: the projection's script step already carries
the spread's part, and a 1% gain counted twice is worse than none.

## In-game live win probability — SHIPPED 2026-09-09

**This entry used to be three lines below, under "needs data we do not
have": "Needs play-by-play at a latency we do not have."** That was true
on 2026-08-20 and stopped being true on 2026-09-05, when #136 put fast
live scores on NFL, CFB, NBA and WNBA, #137 put MLB play-by-play on the
same clock, and #138 landed football drives off verified ESPN shapes.
The blocker was retired by other work and nobody came back to the list —
which is the ordinary way a list rots, and the reason this note replaces
the entry rather than quietly deleting it.

**What it is built from:** `engine/livewp.py`, and nothing new. The
remaining margin is Normal(mu, sd) with `mu` the pregame expected home
margin times the fraction of the game still to play, and `sd` the
sport's own `gamebets.MARGIN_SD` times the square root of that fraction.
P(home) is the normal CDF of the current margin plus that mean over that
SD. The SD is the same constant the pregame moneyline is priced from, so
this is the game model read from later in the evening rather than a
second opinion with its own numbers to drift.

**What it costs:** nothing per game. No fetch, no credits, no store — it
is arithmetic over the score, the clock and a line already on the card.

**What it cannot do, and says so on every row.** No possession, no down,
no distance, no timeouts. Three points up with the ball and forty
seconds left is a win; three up having just punted is a coin flip; this
prints the same number for both. `possession_blind` marks that window
(one score, under five minutes) and the row carries the sentence.

**Football and baseball only, for now.** `gamebets.MARGIN_SD` has a
measured final-margin SD for those and none for the hoops boards, and
`_sd` refuses rather than borrowing another league's variance. The
regulation clock for NBA and WNBA is in the table already; measure their
margin SD and both turn on with no change to the module.

**Not a price.** Nothing bets or journals off it. The day it becomes an
input to a stake it needs the measurement against real in-game closes
that it has never had — the same bar in `docs/THE_INFORMATION_TEST.md`
that every other new input had to clear.

---

## Ideas that need data we do not have

Kept so they are not re-proposed every month.

* **Trade acceptance probability.** Needs a corpus of proposed and
  accepted trades. `log_proposal` writes one; ask again after a season.
* **A confidence score on a projection.** Nothing fits it. The floor and
  ceiling on the draft card are the honest version.
* **Ownership and leverage for DFS.** Needs contest ownership data, which
  is paid and licence-restricted.
* **Beat-writer and news sentiment.** Needs a text corpus and a fitted
  model; without both it is a vibe with a number printed on it.

---

## Where the real constraint is

Not ideas. Nearly everything above is assembly of things already built.
The binding constraints are the ones no branch fixes: Phase 0 in
`docs/LAUNCH.md`, the Paddle verification, and the Michigan question.
Those gate *charging money*, not shipping features, and they are named in
`docs/NEXT.md` and `docs/WHEN_HOME.md`.

## Hold journal for the other one-sided markets — CLOSED 2026-08-26

engine/holdwatch measures the one-sided hold for NFL anytime-TD by
journaling the whole quoted board and settling it against the weekly TD
rows. MLB home_runs and CFB anytime-TD are the same Yes-only shape and
still price off the assumed 6% (`longshots.ONE_SIDED_HOLD`). Joining
them was mechanical, and DONE: mlb_build journals the home-run board,
cfb_build journals the TD field, and `maintenance.HOLD_MARKETS` settles
and refits all three nightly. Each market fits its OWN hold — a
touchdown book and a home-run book do not price the same juice.

TWO SHAPES THE PLAN ASSUMED AWAY, both found on the way:

* **The journal was NFL-shaped.** It stored an INTEGER `week` and
  formatted it "%03d" to join — so no MLB or CFB quote, whose stat rows
  are keyed by DATE, could ever have settled. `period` is TEXT now and
  holds exactly what `player_game_logs.period` holds. The old table was
  a day old and had never settled a row, so it is dropped and recreated
  rather than carried.
* **CFB's board is not a slate.** Its TD pull returns quotes keyed by
  player, never Props, so `record_quotes` reaches the same journal by
  the other door — and those keys are NORMALIZED names, which is why
  settle now normalizes the stat side too.

The nightly settle also moved OUT of the NFL-season guard it was written
inside: baseball settles from April, and a pass that only ran Aug–Feb
would have binned a summer of quotes.
