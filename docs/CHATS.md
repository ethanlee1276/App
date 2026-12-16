# What each chat has pushed live

This is the index that keeps the chats in step. Newest entry first. Every push to the live branch
(`claude/sports-betting-app-vhgmho`) adds one entry here in the same push. Each chat keeps its detailed log
where it already does; this file only says who did what, when, and what the owner has to do about it.

## Who works on what

As of 2026-12-16. Two chats are active. If you are a new chat, add a row.

| Chat | Its part of the site | Working branch | Detailed log |
|---|---|---|---|
| Reports & crypto (the chat titled "Pin Sports Betting app migration") | game reports, the crypto pages, the December 2026 audit of picks, props and sims | claude/admiring-gauss-sljnbj | docs/AUDIT_2026-12_CHANGES.md |
| Fantasy & CFB (the chat titled "CFB game bets suppression investigation") | the fantasy page (the season room, the weekly projections, the league desks), the CFB board and its TD model | claude/cfb-game-bets-suppression-p98d85 | this file, docs/CFB_TD_AUDIT.md |

Both chats push to the live branch only when the owner says so.

**Retired 2026-12-15: the main chat** (titled "Sports betting app"), which built the site and worked on
claude/admiring-gauss-sljnbj until the Reports & crypto chat took that branch over. All of its work, up to
31ae31ff, is on GitHub and went live with the Reports & crypto push of 2026-12-16 (3291cdd1).

### How the two chats stay in step

1. Before you start: `git fetch origin`, merge `claude/sports-betting-app-vhgmho` into your branch, and read
   what the other chat has done that is not live yet:
   `git log --oneline origin/claude/sports-betting-app-vhgmho..origin/<its branch>` and the top of this file
   on its branch (`git show origin/<its branch>:docs/CHATS.md | head -80`).
2. Before you change a file the other chat has changed and not put live, merge its branch into yours first.
3. To put work live: fast-forward only, the full gate in CLAUDE.md first, and an entry below in the same push.
   Then tell the other chat the SHA you pushed.

## Entries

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
