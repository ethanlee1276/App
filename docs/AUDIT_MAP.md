# What has been audited, when, and what comes next

The owner, 29 December 2026: "figure out what other audits can be done and what other work too do and start and finish it". This is the
map: one line for every part of the site, when somebody last went through it to find fault, where that is written down, and when it is due
again. **Whoever finishes an audit changes its line in the same push.** An audit is one reader looking for what is wrong; a second reader,
who built none of it, then tries to break the mends.

| Part | Last gone through | Where it is written | Due again |
|---|---|---|---|
| Each league's picks, reports and parlays against the record | 28 and 29 December | docs/GAME_REPORTS_2026-12-28.md | after 500 more graded report picks in a league |
| Settled bets against the public box scores (21,889 rows graded again) | 28 December | docs/GAME_REPORTS_2026-12-28.md | monthly |
| Each league's model | 9 December | docs/MODEL_AUDIT_*.md | before a league's season starts, and at mid-season |
| Sim Games | 9 and 14 December | docs/SIMS_REPORTS_AUDIT_2026-12.md, docs/SIM_DATA_AUDIT.md | at 500 graded games in a league |
| Pick of the Day | 16 December; its rule replayed again 30 December, kept | docs/POTD_AUDIT_2026-12.md, docs/PICK_OF_THE_DAY.md | end of January |
| Data sources: what we read, what we could | 29 December | docs/DATA_CANDIDATES_2026-12.md, docs/DATA_SOURCES.md | when a league's season starts |
| What each club still plays for, and the season's dates | 29 December | engine/stakes.py, engine/seasonstage.py | when a league's playoffs start |
| The turn of the year (the site run with its clock moved to March) | 30 December | docs/CHATS.md, 30 December | the week before the Super Bowl, and when baseball starts |
| A live game night (every live page recorded and played back) | 30 December | docs/CHATS.md, 30 December | the first night of the NFL playoffs; baseball's opening week |
| Fantasy | 30 December | docs/CHATS.md, docs/FANTASY_AUDIT_2026-12.md | August |
| Holiday looks | 30 December | docs/CHATS.md, the head of web/js/holidays.js | 2028: the moon's dates of 2028 to 2031 have no second source yet |
| How it looks and moves | 29 December | docs/CHATS.md, docs/VISUAL_AUDIT_2026-12.md | after a redesign |
| Where everything is (menus, search, Back) | 29 and 30 December | docs/CHATS.md | when a page is added |
| Speed | 29 and 30 December | docs/CHATS.md, docs/SPEED_2026-12.md | monthly, on a slow phone |
| Security | 29 December | docs/CHATS.md (what may be public) | monthly, and with every new way in |
| Billing | 15 December | docs/BILLING.md | with every change of price or plan |
| Pages when nothing answers | 30 December | docs/CHATS.md | with every new page |
| Does every number and every sentence agree from page to page | begun 30 December, 43 mends, not finished | branch `claude/audit-adds-up-30-december` | finish it, then a second reader |
| Can everybody use it (screen reader, keyboard, poor sight), and does a newcomer get it | 30 December, 18 mends, no second reader yet | branch `claude/audit-everybody-30-december` | a second reader |
| What the engine does when a source, a build or the box breaks | begun 30 December, 28 mends, not finished | branch `claude/audit-breaks-30-december` | finish it, then a second reader |
| Ask Qellys: what it is handed for a hundred real questions | begun 30 December: games, picks, parlays and the record are mended | the head of engine/askbot.py, docs/CHATS.md | its long lists and its instructions, then a second reader |
| Every alert, text and email the site sends | never as one job | docs/EMAIL.md | now |
| Crypto | built 16 to 22 December, never read by a second pair of eyes | docs/IDEAS.md, docs/NEXT.md | now |
| Social | 7 October | docs/SOCIAL_AUDIT.md | overdue |
