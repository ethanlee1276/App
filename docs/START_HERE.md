# Start here: everything that is left, in the order to do it

The one place to pick the work up. Written 1 January 2027; the owner's usage resets Monday 4 January, 6:00 AM Eastern. Start
when the owner says "start", not before. The owner, 1 January: "make sure nothing is lost. Everything is together, and you know
exactly where to go once usage resets, and you know exactly what to start working on in order."

Tick a line off here when it is done (with the commit), and add new work here, nowhere else. Rules that bind all of it:
CLAUDE.md. Words of the owner that still bind: nothing paid; the main page keeps its look; no random parlays; any change to which
picks post is built switched off, shown on the record, then asked; no do-it-yourself parlay builder; nothing constant on screen.

## First hour
- [ ] `git fetch`, read the top of docs/CHATS.md, `python3 docs/claims.py list`; look at what Codex and the nightly runs pushed.
- [ ] Ask for, and read, the paste of `sudo bash tools/waiting.sh --show`. What each read decides: docs/RUN_NEXT.md, by its number.
- [ ] How the new SGPX did for the NBA, NFL and CFB since 1 January: won, lost, and any game left with none.

## 1. Started and not finished
- [ ] SGPX for hockey, college basketball, the WNBA and baseball: add each to `REUSE_SPORTS` in engine/sgpx.py, a real day replayed first.
- [ ] Commit 775e84b4 on `claude/live-night-30-december` (a game page goes blank when one answer is lost): its test is not live. See whether
      web/js/detail.js does it another way; if not, bring it in. Everything else on that branch is live by its title.
- [ ] `claude/audit-adds-up-30-december` and `claude/audit-breaks-30-december`: one half-written mend each (their top WIP commits). Next in
      the first: Bankroll, the alerts' stake words, a player's own page. In the second: a restart in the middle of a nightly job, the restore drill.
- [ ] Ask, second half: a whole night, live scores and standings in short lines; hockey and college basketball named; the reports' picks
      first; a kind word and 1-800-GAMBLER for somebody in trouble.
- [ ] The cut-off icon by the logo on phones in the side-bar layout. The Home Screen widget's record (parked/AFTER_THE_JOIN.md).
- [ ] Three audits not started: alerts and emails, crypto, social (parked/BRIEF_*.md; docs/AUDIT_MAP.md).
- [ ] The older parked items, each with what it waits for: parked/PARKED.md. Finished file claims released.
- [ ] Re-reads that were waiting for more games: touchdown parlays on the game total; the NBA's variety; one goal-scorer parlay a hockey
      game; the deep refit's dates on the heartbeat; one finished hockey game and the first shootout on the Live tab.

## 2. With a date
| By | What |
|---|---|
| now | NFL week 18: what teams play for. The NFL playoffs, a page a round |
| 16 January | the "Playoff race" label |
| 21 January | the rule for the college title game of 25 January |
| before the Super Bowl, 14 February | the Super Bowl page |
| 15 February | the NBA as the front page |
| 19 February | all-star games on the Live tab |
| 14 March | March Madness: first the 76-team repair (engine/ncaarace.py `FIELD`), then the bracket page |
| August | the fantasy legacy page, before the drafts |

More dates: parked/notes/calendar_2027.md.

## 3. Ask the owner, one question at a time
- [ ] `QB_NBA_LOOK_LIKELY` first. Then the other switches built and off: QB_PLAYOFF_BACKS, QB_REST_NEWS, QB_CFB_TD_PRICE, QB_NHL_LOOK,
      QB_NHL_LIKELY_LOOK, QB_NHL_LONG_PRICE, QB_NFL_LOOK, QB_CBB_LOOK, QB_CBB_AVAIL, QB_MLB_MIXED_BATS, QB_HOOPS_NEW_CLUB,
      QB_CBB_WEEK_OFF, QB_CATCH_ANY_SCRIPT, QB_SGPX_LATE_CAP, QB_POTD_FRESH_PRICE.
- [ ] The UFC record's one-step correction (4827383a). The Pick of the Day only when it beats the price. The ready words still waiting.
- [ ] Friends bringing friends (free days), a bigger server, an app in the stores: money or billing, so the owner's call.

## 4. New ideas the owner liked, in the order suggested
All of them, with the owner's words: parked/IDEAS_FROM_THE_OWNER_30_DEC.md. Items 6 and 19 of its list of 20 are NOT approved.
1. [ ] A dress rehearsal on a past day before each update; the gap alarm; updates with no restart; a private copy to look at.
2. [ ] Better picks: the Monday report card, the slow sportsbook, the night as one bet slip, new models tried unseen.
3. [ ] People: the list of 20, free game previews, one card at one time, "Should I still take it?".
4. [ ] Alerts at each person's time with a daily limit, and the rules written beside them.
5. [ ] One event page dressed for each sport's playoffs.
6. [ ] The look: one pick card everywhere, fewer doors, the chance as dots. One page as a picture first.
7. [ ] The rest of the six rounds. The Sim Games in 3D last.

## What the owner does
One command and a short list by hand: the top of docs/WHEN_YOU_ARE_HOME.md.

## Where everything else is
- parked/notes/: what each helper of 29 and 30 December found, and what it left. The security review's own log is kept out of
  this public repository; the owner has a copy.
- Older backlogs: docs/NEXT.md, docs/IDEAS.md, docs/DESIGN_QUEUE.md, docs/AUDIT_2026-12_PLAN.md, docs/FOR_CODEX.md.
- Branches with work that is not live: `claude/cfb-game-bets-suppression-p98d85` (notes only; that chat reads its NBA rebound test
  from 2 January), `claude/ignore-crypto-data` (held: the owner said not to push it), and Codex's own `codex/*`, which are Codex's to finish.
