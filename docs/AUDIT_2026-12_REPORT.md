# The December 2026 audit: the report (9 December, morning; the box's reads added that night)

The brief's "Reporting back" (docs/QELLYS_FULL_AUDIT_PROMPT.md): the numbers that went the wrong way first, then what
shipped, WAP and units by product and sport, what waits on a box command or on the owner's decision, and the single
next item. Every hypothesis, its pre-registered bar and its state is in docs/AUDIT_2026-12_PLAN.md; every box command
is in docs/RUN_NEXT.md (00v and 00w). A result that has not survived a held-out read is "not proven yet" here,
never "working". What is done and still open in each section, with every commit of the audit listed by section, is
in docs/AUDIT_2026-12_CHANGES.md.

Numbers: the Record's own export (web/data/record.json `product_lines`, written 11:41 PM ET on 8 December, read from
the live site). **+BE** is the hit rate less the price's break-even ("the price said", the posted price with the book's
margin in it), in points, with its 95% interval. The brief's WAP is the hit rate less the market's de-vigged fair
chance, which the public export does not carry: it is the box's scoreboard read (00v), and it runs a point or two
above +BE, the margin. A +BE clear below zero is a product losing to its prices.

## 0. The box's reads, 9 December night (the 00v to 00y paste)

The owner pasted every read in RUN_NEXT 00v to 00y that evening. Each is read here against the bar written before it
ran (docs/AUDIT_2026-12_PLAN.md has each one's full state). Four of them were measuring the wrong thing; their numbers
are withdrawn, the reads are fixed (pushed with gate 1301), and 00z runs them again. WAP is the hit rate less the
market's de-vigged fair, +BE less the posted price's break-even, both in points with a 95% interval.

**0.1 The scoreboard (00v).** What holds up, clear of zero: **Edge, staked**, the last 30 days, 790 picks at WAP
+5.6 ± 4.2 and +BE +5.0 ± 3.5, **+61.74u (ROI +10.4%)**; the whole record +BE +0.5 ± 1.9, +45.24u. The one board's
**Top pick** wins above the market's fair (30 days WAP +5.2 ± 4.5 on 1,518) but not above the vig (+BE +0.7 ± 2.4).
Going the wrong way, clear of zero over 30 days: the one board's **Strong** (+BE −2.0 ± 1.7 on 2,800, −8.05u) and
**Worth a look** (−2.3 ± 1.8 on 2,859, −10.29u), and the **Pick of the Day** (−22.7 ± 18.3 on 28, −11.45u). Across the
whole record, **Most Likely** sits under its prices (−0.8 ± 0.8 on 15,025, −17.03u), the NFL's (−2.5 ± 1.8) and
college football's (−3.3 ± 2.4) most of all; the NBA's is above (+0.9 ± 1.4, +18.27u). **Three-leg game tickets claim
more than they land**: 28.1% against 30.6% claimed on 2,467 (−77.26u at our take price), the NFL's most (21.3% against
30.9% on 497), where the NHL's land above (35.5% against 32.4%, +116.61u) and **two-leg tickets land above their
claim** (44.7% against 42.8%, +157.38u). The Long Shots: 11.9% landed against 16.5% said (1,019, +BE −2.0 ± 2.1).

**0.2 The registered tests.**

| ID | What it asks | The read | Verdict |
|---|---|---|---|
| H1 | Modest positive gaps on markets ranked 0.70+ win above price | Gap test, history: H1's own cell holds 3 picks. The NHL's 0 to +10 at AUC 0.60-0.70: WAP +12.4 ± 10.4 (83), positive in both halves. The NBA's −5 to 0: −27.6 ± 20.0 (24) | Not proven; the forward log (S2) decides |
| H2, S1 | A Likely Pick of the Day beats the POTD | Replay: better than the POTD on the same days in six of seven leagues by +BE (NBA +9.5 ± 13.8 against −13.4 ± 20.7; NHL +8.9 ± 13.2 against −36.4 ± 43.0; CFB +3.5 against −10.4), MLB the exception | Not proven (no interval clear); S1 reads at 120 settled (3 now) |
| H3 | Count shapes beat the normal at half-point lines | Tackles plus assists better in all ten seasons; receptions, carries, pass attempts and completions not | Holds for tackles plus assists only, in shadow (S5, 199 open) |
| H5 | The Smith-Njigba signature wins above price | 22 picks, WAP +4.1 ± 20.8, against +3.9 ± 4.2 for the rest | **No** |
| H6 | More reads agreeing, more WAP | Three agree +3.1 ± 4.4 (462), two +9.4 ± 12.8 (58) | **No** confluence signal |
| H8 | Re-tiering the one board helps Top and Strong | Forward 0 of 1,000. History leans its way in all three tiers (within less above: +1.0, +3.1, +3.5), none clear | Waiting; switches itself on if it passes |
| H9 | The Best Parlays Top tier over-claims | "67 of 150" counted the whole NFL season (week labels sorted after December) | Miscounted, **fixed**; 00z |
| H10 | The lock keeps what was posted | "Fails: 187 of 868" was all NFL week-labelled tickets; every other league 0 of 2,111 since the lock | **Withdrawn, fixed**; 00z |
| H11 | Shrinkage toward position priors prices better | 89 markets better in every judged season, 4 not (NFL snap share, WNBA minutes, NHL starts, MLB outs) | First half **holds** for the 89; the second half (at the real lines) is next |
| H12 to H15 | A residual learner, the sim's script chances, a blend with the fair, a close-movement model | All waiting on 300 forward rows. History, description: the sim adds nothing over ours; the blend's weight stays on ours in six of eight markets; the learner's log-loss is lower in three leagues but with fewer units | Waiting |
| H16 | Teammates' props lag injury news | NBA teammates' lines move a median +18 to +115 minutes after we see the filing (the market first on about a third); the NFL's yardage lines moved hours before we saw it | A window in the **NBA**; its second half (picks inside the window against after it) registered and built 10 December, read in 00z |
| H18 | Our team ratings beat the market's numbers | "17 of 36 clear" were basketball, hockey and baseball rated against the game row's 0.0, a placeholder. Football's real closes: the market wins every season | **Withdrawn, fixed**; 00z |
| H19 | One haircut prices the Long Shots better | NBA first basket: no (−0.0 se). MLB home runs: no (+1.0 se). First touchdowns: under 10 won | **No**; their pricing stays |
| H20, H21, H17 | Losing paths, one-story tickets, alt rungs | Nothing graded yet | Waiting |
| H22 | College and hockey SGPX over-claim | The record, in-sample: CBB 6 tickets 16.7% against 22.0% claimed, NHL 7 at 14.3% against 35.7% | Waiting on 60 forward |
| H23 | Picks against their own projection land worse | Forward 2 of 300. History: crossed +BE −3.6 ± 2.8 against −0.9 ± 0.5 | Waiting |
| FTN (00x) | FTN's charting moves a projection held out on 2026 | Only the interception-worthy rate on pass interceptions rose (+0.0194 ± 0.0089 AUC) and only in 1 of 3 fit seasons; every other number zero or negative | **No**; FTN stays on the charts, out of the projections |
| Altitude, crews | Section 10's candidates | Neither read a game: a basketball row keeps no spread or total | **Fixed**; 00z |

**0.3 What the paste found broken, fixed** (all in gate 1301; docs/AUDIT_2026-12_CHANGES.md lists the commits). The
NFL's week-dated tickets in H9, H10 and the scoreboard's parlay windows. The ratings, altitude and crews reads, which
now take the market from engine/gamemarket (the build tape's closes for every league but football, a total only for
hockey and baseball, whose 1½ lines are no margin). The Live tab's crash on an iPhone (it read the board before the
board had arrived). Hockey and baseball team pages, which printed the same 0.0 as a line with a record against the
spread. The grading check, which called 116 MLB picks "gradeable now" that the settler was holding: it now asks the
settler's own hold, a game that day with no final score, and names the game. Three box-written files the self-update
named as a .gitignore hole. And an empty college injury board, which read as "unreadable". The NFL build's one game
kept with no price (a later game's cached prices, 93 days old) is the build refusing a stale price as designed; that
game is bought fresh on its day.

**0.4 For the owner to decide.**

1. **The NBA's first-basket Long Shots** lose to their prices: 265 settled, 16 won (6.0%) against the price's 8.6%
   and our 11.1%, −7.85u, and H19 found no haircut that prices them better (with it, none would clear the bar). Recommended: stop posting them until a better
   model for the first basket is built and shadowed. MLB's home runs (15.2% against 17.5% priced) can wait for spring.
2. **The Pick of the Day** is the weakest product over 30 days; the likely-POTD rule (S1) beats it in the replay in six
   of seven leagues, and S1 switches itself on at 120 settled. Recommended: let S1's bar decide; nothing to do now.
3. **The one board's Strong and Worth a look tiers** lose to their prices; H8's re-tier is the registered remedy and
   switches itself on when its test passes. Nothing to do now.
4. **The MLB void** (00y): wait for 00z's grading line, which names the game holding each of the 116; those should grade.

**0.5 The single next item:** 00z, once this push is on the box.

## 1. The numbers that went the wrong way

| # | Product, league | Settled | Hit | We said | The price said | +BE | Units |
|---|---|---|---|---|---|---|---|
| 1 | Most Likely, NFL | 2,655 | 62.5% | 62.7% | 65.0% | **−2.5 ± 1.8** | **−19.33u** |
| 2 | Most Likely, CFB | 1,472 | 60.5% | 61.7% | 63.8% | **−3.3 ± 2.5** | **−8.14u** |
| 3 | Most Likely, NHL | 3,950 | 64.9% | 64.4% | 66.0% | −1.1 ± 1.5 | −6.05u (−5.70u at about 8 PM the same night) |
| 4 | Long Shots, NBA (first basket) | 263 | 5.7% | 11.1% | 8.5% | −2.8 ± 2.8 | −8.71u |
| 5 | Long Shots, MLB | 395 | 14.7% | 19.8% | 17.3% | −2.6 ± 3.5 | −5.07u |
| 6 | Pick of the Day, all leagues | 76 | 48.7% | | 54.1% | −5.4 | −6.64u (NBA 10-13 −4.28u, NHL 1-4 −3.26u, CFB 8-9 −1.30u, CBB 3-4 −1.19u) |
| 7 | Game report picks, CFB | 522 | 57.1% | 56.9% | 61.3% | −4.2 ± 4.2 | −3.46u |
| 8 | SGPX, CBB (at our take price) | 17 | 11.8% (2 of 17) | 31.0% | | | −8.78u |
| 9 | SGPX, NHL (at our take price) | 16 | 25.0% (4 of 16) | 41.6% | | | −6.75u |

**The night's late games, read again at 3:17 AM ET** (the Record's export of that hour): hockey's SGPX lost three more
(4 of 19, −9.75u, row 9), hockey's Most Likely 3,961 settled at −6.34u (+BE −1.2 ± 1.5, row 3), the NBA's long shots
270 at −8.35u (row 4); up, the NBA's Edge picks to +34.90u on 753 and its Most Likely down to +18.27u on 4,606. Every
other line in this report stood where it was.

What they say:
* **1 and 2 are clear of zero.** The NFL's and college football's Most Likely picks lose to their prices. Every
  league's audit found the same cause on the public record: the picks priced above our own chance lose, the rest
  break even or win (docs/MODEL_AUDIT_<SPORT>.md, fix 1 everywhere). That was read after the fact, so it is a
  hypothesis (H8), read forward by `homecheck.py withinfirst` before any pick moves.
* **4: the Long Shots claim twice what lands** (the NBA's first basket said 11.1%, landed 5.7%). H19 (`homecheck.py
  longshots`) reads whether a haircut fitted on the nights before each pick prices them better. The NFL's long shots
  are the one league up (+4.76u on 147).
* **6: the Pick of the Day is the weakest product** (priced off a sharp book's fair, the model's weakest skill). The
  Likely Pick of the Day runs beside it in shadow (S1): 2 won, 1 lost so far on the live heartbeat.
* **8 and 9: the SGPX tickets in college basketball and hockey hit far under what they claimed** (2 of 17 against
  31%; 4 of 16 against 42%), where the football SGPX hit over it (CFB 31.5% against 24.6% on 200; NFL 39.5% against
  28.7% on 81). Small samples, so registered as H22 before anything moves: read forward at 60 decided tickets on the
  box's scoreboard (00v), then those leagues' SGPX joint as independent legs in shadow first.

**The boards against themselves.** The heartbeat's new contradiction count (live since 12:08 AM ET) read, on its
first build: college basketball 12 picks whose own projection sits on the other side of their line and 5 laid at
minus money that our chance puts under even; the NBA 5 props carrying two chances for one bet and 4 under even; the
NFL 2 report reads arguing with a pick. Each is a thing a reader sees the site say against itself. The command that
names them is in 00w (step 1127), and whether the picks posted against their own projection also win less above
their price is H23, registered before its read was built (`crossed`, step 1128).

## 2. What is up (not proven yet: no interval clear of zero)

| Product, league | Settled | Hit | The price said | +BE | Units |
|---|---|---|---|---|---|
| Edge, NBA | 748 | 48.9% | 46.3% | +2.6 ± 3.6 | +34.56u |
| Edge, CFB | 302 | 57.3% | 52.3% | +4.9 ± 5.6 | +28.52u |
| Edge, NFL | 815 | 51.2% | 50.1% | +1.1 ± 3.4 | +11.48u |
| Most Likely, NBA | 4,574 | 64.8% | 63.8% | +1.0 ± 1.4 | +19.15u |
| Long Shots, NFL | 147 | 15.7% | 14.6% | +1.0 ± 5.9 | +4.76u |

The parlays and SGPX are graded at our own take price (our fair plus 5%), not a book's: their hit rates are real and
their units are not money. Hit rates: NBA game parlays 38.6% against 33.4% claimed (715), NHL 30.2% against 29.8%
(1,306), CFB 27.7% against 25.8% (509), NFL 28.7% against 27.7% (328); SGPX CFB 31.5% against 24.6% (200), NFL 39.5%
against 28.7% (81).

**Two reads that landed overnight, each against its bar written before it ran** (the box's Wednesday jobs, read off
the heartbeat at 06:52Z): hockey's shots on goal from every attempt are **adopted** (z 2.75 on 28,812 judged games,
843 skaters, bar 2.0), so the board reads the blend from this run on; hockey's line matchups are **measured, the case
not made** (a line meets the other side's same line 1.06 to 1.13 times chance on the top three lines and 1.82 on the
fourth, bar 2), so the Sim Games keep their units unpaired (docs/MODEL_AUDIT_NHL.md 4.3).

## 3. Wins above the price and units, by product and sport

Before is the brief's baseline (read off the live site at about 4:35 PM ET on 8 December), after is the export at
11:41 PM. **No change to how a pick is chosen went live in the audit:** every pick-side change is registered (H1 to
H23) and runs in shadow or waits on the box's read. The one refit, the NFL's teammate effects on re-fetched box
scores, moved 14 cells by at most 0.008, each inside its standard error (00849371), and the owner's two book rules
decide which book a ticket names, not which picks post. So what moved between the two reads is one evening's games, not the
audit. The brief's own read counted differently (the NHL's Most Likely book at −2.7u on about 4,200 rows, every
category in it); on the Record's product lines the NHL's Most Likely went from −5.70u at about 8 PM to −6.05u at
11:41 PM, and the rest moved by less than a unit or two.

| Product | League | Settled | Hit | We said | The price said | +BE (95%) | Units |
|---|---|---|---|---|---|---|---|
| Most Likely | NBA | 4,574 | 64.8% | 61.7% | 63.8% | +1.0 ± 1.4 | +19.15u |
| Most Likely | NHL | 3,950 | 64.9% | 64.4% | 66.0% | −1.1 ± 1.5 | −6.05u |
| Most Likely | NFL | 2,655 | 62.5% | 62.7% | 65.0% | −2.5 ± 1.8 | −19.33u |
| Most Likely | MLB | 1,900 | 64.2% | 62.3% | 64.0% | +0.2 ± 2.2 | +0.23u |
| Most Likely | CFB | 1,472 | 60.5% | 61.7% | 63.8% | −3.3 ± 2.5 | −8.14u |
| Most Likely | CBB | 148 | 64.9% | 58.6% | 63.6% | +1.3 ± 7.7 | +0.41u |
| Edge | MLB | 849 | 47.1% | 48.7% | 47.7% | −0.6 ± 3.4 | +1.17u |
| Edge | NFL | 815 | 51.2% | 51.2% | 50.1% | +1.1 ± 3.4 | +11.48u |
| Edge | NBA | 748 | 48.9% | 51.5% | 46.3% | +2.6 ± 3.6 | +34.56u |
| Edge | CFB | 302 | 57.3% | 53.2% | 52.3% | +4.9 ± 5.6 | +28.52u |
| Game report picks | NBA | 945 | 67.1% | 63.1% | 66.7% | +0.4 ± 3.0 | +0.41u |
| Game report picks | NHL | 825 | 66.2% | 66.8% | 67.5% | −1.3 ± 3.2 | −1.41u |
| Game report picks | CFB | 522 | 57.1% | 56.9% | 61.3% | −4.2 ± 4.2 | −3.46u |
| Game report picks | NFL | 256 | 61.7% | 60.6% | 63.6% | −1.9 ± 6.0 | −0.90u |
| Game report picks | CBB | 169 | 63.3% | 57.6% | 60.4% | +2.9 ± 7.3 | +0.90u |
| Pick of the Day | NBA | 23 | 43.5% | 55.8% | 54.1% | −10.6 ± 20.3 | −4.28u |
| Pick of the Day | CFB | 17 | 47.1% | 53.8% | 53.9% | −6.8 ± 23.7 | −1.30u |
| Pick of the Day | NFL | 13 | 61.5% | 54.3% | 54.7% | +6.9 ± 26.4 | +1.66u |
| Pick of the Day | MLB | 11 | 63.6% | 54.2% | 53.4% | +10.2 ± 28.4 | +1.73u |
| Pick of the Day | CBB | 7 | 42.9% | 54.9% | 53.3% | −10.5 ± 36.7 | −1.19u |
| Pick of the Day | NHL | 5 | 20.0% | 58.2% | 56.4% | (1 of 5) | −3.26u |
| Long Shots | MLB | 395 | 14.7% | 19.8% | 17.3% | −2.6 ± 3.5 | −5.07u |
| Long Shots | NBA | 263 | 5.7% | 11.1% | 8.5% | −2.8 ± 2.8 | −8.71u |
| Long Shots | NFL | 147 | 15.7% | 17.2% | 14.6% | +1.0 ± 5.9 | +4.76u |
| Long Shots | CFB | 71 | 4.2% | 8.2% | 6.7% | −2.5 ± 4.7 | −1.75u |
| Long Shots | NHL | 8 | 0 of 8 | 16.1% | 13.7% | | −0.80u |
| Over/Under | NHL | 91 | 62.6% | 61.2% | 62.8% | −0.1 ± 9.9 | +0.02u |
| Over/Under | NBA | 30 | 60.0% | 57.1% | 60.0% | 0.0 ± 17.5 | −0.06u |
| Over/Under | CBB | 11 | 45.5% | 53.7% | 57.1% | −11.7 ± 29.4 | −0.22u |
| Over/Under | NFL | 10 | 60.0% | 54.8% | 56.0% | +4.0 ± 30.4 | +0.04u |
| Fight picks | UFC | 46 | 39.1% | 42.7% | 35.6% | +3.5 ± 14.1 | +2.03u (one standard error ±2.29u) |
| Game parlays, take price | NHL | 1,306 | 30.2% | 29.8% | | | +109.97u, not money |
| Game parlays, take price | NBA | 715 | 38.6% | 33.4% | | | +158.26u, not money |
| Game parlays, take price | CFB | 509 | 27.7% | 25.8% | | | +75.82u, not money |
| Game parlays, take price | NFL | 328 | 28.7% | 27.7% | | | +29.99u, not money |
| Game parlays, take price | CBB | 109 | 32.1% | 31.0% | | | +11.21u, not money |
| SGPX, take price | CFB | 200 | 31.5% | 24.6% | | | +102.56u, not money |
| SGPX, take price | NFL | 81 | 39.5% | 28.7% | | | +35.98u, not money |
| SGPX, take price | CBB | 17 | 11.8% | 31.0% | | | −8.78u, not money |
| SGPX, take price | NHL | 16 | 25.0% | 41.6% | | | −6.75u, not money |
| SGPX, take price | NBA | 3 | 1 of 3 | 30.4% | | | −0.99u, not money |

Read again from the Record at 05:41 ET on 9 December, one more night (8 December's late games): the NHL's game
parlays −10.00u on 10 more tickets (+99.97u in all, take price, not money) and its SGPX −3.00u on 3 (−9.75u on 19);
the NBA's Most Likely −0.88u on 32 (+18.27u on 4,606) and the NHL's −0.29u on 11 (−6.34u on 3,961); the NHL's game
report picks −0.55u on 7. Up: the NBA's game parlays +6.70u on 6, its SGPX +5.38u on 3, its Long Shots +0.36u on 7,
its Edge +0.34u on 5, its game report picks +0.27u on 9; the Over/Under +0.07u on 34 NBA and +0.15u on 7 NHL. Every
other line stood where the table has it.

## 4. What shipped

Everything below is committed with its test and went through the full suite before it was pushed (gate 1273:
21,514 tests and 1,577 in the browser; gate 1274: 21,521). Live times are the heartbeat's own.

**Pushed and live overnight** (gates 1264 to 1271; 349469c3 at 03:15Z, a9ac207f 03:46Z, bcd8c28c 04:06Z,
8de7fc4c 04:28Z, e1affb9d 04:58Z):
* The FanDuel and DraftKings marks on the NBA parlays and SGPX fixed both ways (Your Way, a book's kinder number, the
  NBA's same-player-unders rule, ladders the pull doesn't buy), with no NBA prop dropped; the plans and sign-up pages
  name every product; the refusal log on the desk.
* Section 9: idea 1 (every Sim Game says how each pick loses, the two scripts it loses in most beyond its own
  average), idea 7 (a followed leg slipping away pushes once, saying why), idea 13 (the social kit on the desk: Pick
  of the Day, win and week posts in Night Form, a reel cover that never shows a pick, @Zenos_props, signed Zeno),
  and the Bet it sheet saying why a book won't take a ticket.
* Section 5.7: every sim builds one-story tickets in shadow (H21), graded beside the posted ones.
* Section 4.4: H3 for the NFL's counts, run here on ten held-out seasons: tackles plus assists price better on a
  negative binomial in all ten (held); receptions in nine of ten (not by the bar written before the run); carries
  mixed; attempts and completions stay on the normal. S5 prices tackles and receptions on both shapes in shadow.
* Section 7: every game report opens on how its kinds of read have done this season; the heartbeat counts each
  board's contradictions after every build; S6 keeps every Most Likely pick with its reads for the confluence test.
* Section 10: `altitude` and `crews`, the two candidates that need nothing new, as read-only box reads; each other
  candidate's terms written beside it.
* H19 (the Long Shots), H20 (a pick whose likeliest script loses it) and H21 (one-story tickets) registered before
  any data, each with its read built.

**Pushed from 06:06Z, live once the box restarts** (gates 1273 to 1275. The box's updater pulls every five minutes
but holds the restart while a board sweep or a weekly job runs, up to 70 minutes, and Wednesday's hockey jobs
started at 05:42Z. Gate 1272 stopped on a typography test that pinned the old text of the signed percent this
list changes; the test now reads it, 88dd8c0a. The plan's session note carries the hashes):
* Section 2's last automated checks, in the sweep for good: emoji and markup leaks (text and `::before`), faint marks
  (an icon or picture under 1.5:1 against its ground, the light theme's asset errors), the keyboard (no sign of
  focus, focus on something unseen, traps) and drift between pages (one class drawn two ways, a page off its shape's
  margin). Each with a planted page and its negative control. Findings: section 5 below.
* Two values that could print as "NaN%" and "undefined" now print in words (found by the new check on a fixture).
* The UFC page leads with its record line, and every product line under 100 settled says how far one standard
  error swings its units ("Not proven yet").
* Section 3: the silent-failure sweep run again (the kept-sim save now says when it fails, and the bug scan reads the
  sim build's log), the bug scan lists fit stores not refitted in 35 days, the season tables pinned.
* The NFL audit's referee row corrected (measured and refused on 7,340 games, not "untested").
* The Live tab no longer jumps as its panels are drawn again (0.09 to 0.11 on a phone before, 0.002 at most
  after): each redraw folds its long headings before it is painted, where the page's fold pass came a
  frame late.
* The NHL dashboard no longer jumps 1,100 px as it loads on a busy machine (0.33 to 0.49 at 1440 before, 0.004
  after): the home deck is drawn with the home again, not deferred with the Edge page's block (gate 1274).
* 200%, the brief's last unmeasured shape, in the sweep for good: a desktop zoomed whole (half the width, twice the
  density) and text alone doubled, with boxes cut at their foot read beside those cut at their side. Page zoom:
  nothing wider than its screen on any page. It found the open More sheet letting the keys and a screen reader walk
  into the page under its scrim, fixed (the page under it is inert while it is open). The keyboard walk now reads a
  date field's parts and a colour swatch's label as a reader meets them (gates 1274 and 1275).
* From the full sweep: the "Season" label fits a 320 phone, the Record's range buttons take the site's face, every
  signed percent prints a dash for a missing number, and the keyboard walk runs in Chromium only (WebKit skips links
  on Tab by default, which the nightly strict job would have read as a trap).
* Two more hypotheses registered before any read, from the numbers that went the wrong way: H22 (college
  basketball's and hockey's SGPX tickets land far under their claim) and H23 (the picks posted against their own
  projection, the boards' commonest contradiction), H23 with its read built (`crossed`).

**Pushed after 07:45Z** (gates 1277 to 1279, the brief's taste pass on a phone; live with the box's next restart):
* A game's Edge picks read "+NaN% EV" where a prop had no EV and "+-2.3% EV" for a held one below zero: the pill now
  signs its own number like every other signed percent (147647ed). A full-page read found it, not the sweep: the
  leak check wanted a space or a bracket before a value that never arrived, and a sign is neither; it now reads one
  after a sign too (00aaf28c), and a re-sweep at 390 and 1440 found no other.
* A Sim Game held sideways: the arena's Full screen button did not work. The court is drawn again at every play (and
  at every poll on a live game), and its own full screen left with it, 0.12 s after the press; an iPhone has no full
  screen for a page's element, so there it did nothing. Now the court fills the window over the page and holds
  through every redraw, basketball's and hockey's, on an iPhone too (d6b877a7): at 844 × 390 the whole floor
  778 × 326 where the page shows 718 × 301 under the top bar, and the rink whole where the page never shows it whole.
* The brief's "content hidden under the landscape keyboard", measured: every form field with an iPhone's keyboard
  taking the foot of a phone on its side stands in view, none under the top bar. The pass found Bet it and a player's
  peek letting the keys walk the page under their scrims, the More sheet's fault again: all three now hold the keys
  through one helper (f163171a, e6441c49), 4 bytes lighter on the first visit than the More sheet's fix alone; a
  player's game log, his charts and the level-up card use it too (b81d5a28, 1fd956be). The first visit's tour, the
  last sheet without it, holds them too (9b13a359, gate 1281).

**Pushed after 10:00Z** (gates 1280 to 1283; 1281 stopped on a test that still fed the board's old table, fixed):
* The settle pass waits when nothing it reads has moved (26ed37ce): of 220 sampled passes, 203 graded nothing and
  spent 26 to 75 s doing it. It grades when the date turns, a result lands, the journal moves, or every half hour,
  and each pass says which (`grade_why`). Live at 10:56Z: the first pass graded in 68.0 s, the next ones found
  "nothing new" and took 0.5 and 2.0 s. Two of the idle pass's other costs follow it: a fight pick is asked about
  from its card's day (308954c5; 17.5 s a pass looking up next Saturday's card), and the week's re-settle waits
  with the grade (9c467a64; 11.1 s).
* Hockey's ice time, read on the games played since its width was set: 77.5% of real lines inside the 10-90 range
  (9.4% under, 13.1% over), where 54% were (246889dc).
* Every cache without a time limit, swept: the fetchers carry theirs and the direct readers read what cannot go
  stale; nothing to fix (b1e57541).
* The football board stops carrying every priced player's logs (d68251b5): half of what a phone downloaded for it
  (65 of 133 KB gzipped on the live NFL board), sent again at every rebuild, read only by one player's card. A priced
  player's page asks for his own, with his club, and draws his other markets when they land; the board's parse at a
  4× slower CPU, 48.5 ms before and 9.7 after.
* Live at 12:04Z (8a750a34). The NFL board rebuilt at 12:08Z at 354 KB (1.47 MB before), 67 KB gzipped (133 KB); the
  served app.js and player page carry the club and the ask; the settle pass's re-settle took 0.0 s on its first
  idle passes (5 to 14 s before). The nightly code-health run pushed its own fix at 12:05Z (an empty board says
  which kind of empty it is; a browser sweep with no browser is red, b3e25f5d); merged here and gated with the rest.

**After 12:40Z** (gates 1286 and 1287): the afternoon's two scheduled checks, run early on the live site.
* The books on the FanDuel/DraftKings rule's first day: of the picks settled on 8 December, 64 of 93 NBA and 55 of
  90 NHL named one of the two, where 35% and 46% did the two days before. The journal keeps a pick as first posted,
  so the morning's postings, made before the rule went live at 15:54Z, kept their books. 9 December is the first day
  posted wholly under the rule: every pick settled on it should name FanDuel or DraftKings, read on 10 December.
* Every league with games carries its Sim Games final-score line on the heartbeat (the NFL, college football, the
  NHL, college basketball) but the NBA's: on its night off the pass found no board and returned before grading
  last night's games. It now grades them as a board with no priced games always did (9d58a179).
* College basketball's sit draw at 18 graded games of the 40 registered: the starters' minutes inside their range
  (the median 0.4 under the sims'), the bench's 2.15 over, and 16.0 minutes a team-game given to men who then sat
  (the replay left 11.7). Nothing moves before 40 (docs/SIM_DATA_AUDIT.md 2).

## 5. The visual sweep's new checks

The new checks' first full run (sweep H, about 05:00Z): every page at 320, 390, a phone on its side at 844, 768 and
1440, both themes, signed in and out, 740 pages. Nothing high (no page wider than its screen, no table past its box,
nothing under the tab bar, no crash, no keyboard trap). Faint marks: none in either theme, so the light theme's assets
are clean where measured. The keyboard: no trap and no focus on anything unseen on 148 desktop pages. Fixed from it:
the "Season" label cut off at 320; the Record's range buttons drawing in the browser's default face instead of Inter;
two more places a missing number could print "NaN%" or "undefined". Three of its first findings were the instrument
misreading the site (the sport logos the icon rules keep as illustration, a field the page focuses as it opens, the
crash note quoting its own error) and were corrected in it, each with a control in its test. For the eye, not fixed:
section titles in two sizes (11.5 px on the home and the boards, 13.5 px elsewhere) and the share button in two sizes.
Fixed after it, each traced with every shift's sources: the Live tab's shift as its panels are drawn again (0.09 to
0.11 on a phone, now 0.002), and the NHL dashboard's 1,100 px jump on a busy machine (0.33 to 0.49 at 1440, now
0.004: the home deck had been deferred with the Edge page's block since 1 November). At 200% (page zoom and text
zoom, 444 pages): page zoom holds everywhere; text zoom alone pushes the desktop top bar 361 px past the screen (its
fix is a container query in em, not shipped unattended because it contains the sticky bar every page wears) and
pans the sign-up wall 16 px on a phone. Still open, and the owner's: the signed-out shift as the paywall hides the
top bar (0.146 on every signed-out desktop page) and the sign-up wall's two at 200%. The light
theme's text contrast was measured too: every ink on every ground clears WCAG AA 4.5:1. The taste pass's two phone
questions, measured on a member's pages: a Sim Game held sideways never showed its court whole and its Full screen
did not hold (fixed, section 4); a game page reaches its jump row 1.6 screens down on a 390 phone and its Edge picks
3.9 (queued for the owner, section 7). The landscape keyboard: every form field in view above it; the pass found Bet
it and a player's peek letting the keys walk the page under them, fixed. All in docs/VISUAL_AUDIT_2026-12.md.

## 6. What waits on the box

Everything measured waits on one paste: docs/RUN_NEXT.md **00v** (four commands: `scoreboard`, `shadow`, `gaptest`,
`ranks`) and **00w** (nineteen read-only commands: `withinfirst`, `tickets`, `signals`, `blend`, `newslag`, `scripts`,
`shrink`, `residual`, `closes`, `ratings`, `altitude`, `crews`, `longshots`, `losepaths`, `stories`, `shapes`,
`crossed`, the bug scan and the boards' contradictions). Each is one line, read-only, seconds to a minute, and the
owner's desk shows them with a Copy button under "Commands waiting for you". Every measured claim in the plan reads
from them, and the fix lists go in the order their numbers give, H8 first.

## 7. What waits on the owner's decision

**Decided, 9 December (afternoon): yes to all eleven** ("I say yes to everything if you think everything improves
the site"). Where each stands at 15:50Z:

* H8: built to switch itself on the day its test passes (8dea3c22); waiting on 1,000 settled rows.
* S1 and S5: each switches when its test passes; S1 3 of 120 settled (2 won), S5 0 of 1,000. The switch's code is
  written the day each passes (S1 makes the Pick of the Day a player prop, so its card and page change with it).
* Section 10: FTN's charting is read already (since 28 September) and credited as FTN Data via nflverse; its test
  runs again with this season held out (RUN_NEXT 00x). College football's talent and recruiting run in the college
  build on the key we hold; their held-out read is written (973731a4, `homecheck.py talent`, H25), and reading the
  build for it found the prior as built at its 5% floor from week one, a September rating pooled with last season's
  games that its weight counts. The NBA's referees wait on `crews` (00w). The
  prediction markets' props wait on a listing read.
* Idea 2, the What-if Sim on the idle lane (NBA first): its first number is a box read now (`homecheck.py sits`,
  9cc45302: what the close does to a team the first night one of its top three sits); the games are built once it
  reads, as the NFL's if-he-sits game was built on the quarterback study.
* College basketball (the owner's report that evening): nothing broken, a thin supply. Every pick comes from a player
  prop priced both ways, the pull buys 8 games, and the books post college props through the day: 15 such props at
  7 AM, 55 at noon (12 Most Likely, 5 Edge). Every points prop is turned down for its market's rank; H24 (5bc470e6)
  lets college points onto Most Likely by itself once 150 decided rows from 10 December beat their prices
  (`homecheck.py livebar`). The board's new count of sides says the one-sided quotes are the books' (Fliff over only,
  Caesars partly; FanDuel both ways, 7 to 12 a game; DraftKings none at noon), and four schools the books spell
  otherwise (UMKC, Fort Wayne, Tenn-Martin, Cal Baptist) now resolve, so their games keep their lines (a55e2397).
  Read again at 1:25 PM ET: 12 Most Likely picks, 12 game parlays, 4 SGPX and 54 game reports on the board, and
  148 graded college Most Likely picks (96-52) and 169 report picks (107-62) on the record, picks every night since
  23 November. The "none" a reader meets is the 7 AM board (3 picks) and the game reports beyond the 8 bought games.
  Those games' pages promised prop prices that never came; they now say why there are none (11a88d3d), and a
  signed-out reader's locked props are called locked on every league's game pages, not missing (8429a3ef).
  More games a pull and an earlier evening pull are the owner's (credits and timing).
* H9: its new class check runs in shadow from 9 December (4420f8fc) and switches the page when its test passes.
* The five taste items: done (4f426081, 46c96372, 87a6807f, 4bc5cc78, 4be435c6; DESIGN_QUEUE has each one's numbers).
* MLB's per-rule switches: built (1fa60f37), every rule on unless named (QB_MLB_RULES_OFF); `homecheck.py mlbrules` says which earn their place on 2026's second half.
* The signed-out shift (b701d37d) and the sign-up wall at 200% (a8da5ecd): done.
* The desktop top bar at 200% text: waits on a WebKit check this session cannot run (its browser is Chromium; the
  nightly WebKit job reads only what is live).
* The 10 season-old MLB picks: voided once `homecheck.py grading` (RUN_NEXT 00y) says why they are open.

The list as it was put to the owner:

1. **H8, the one board re-tiered** (a pick priced above our chance read a tier down): the switch once `withinfirst`
   reads, at 1,000 settled Top pick and Strong rows from 9 December.
2. **The Likely Pick of the Day** (S1): switch once its 120 settled shadow picks show positive WAP and no fewer units
   than the Pick of the Day on the same league-days.
3. **Tackles plus assists on the negative binomial** (S5): switch once 1,000 settled rows show the count's log loss
   below the normal's.
4. **Section 10's fetches:** FTN's charting (CC-BY-SA 4.0 via nflverse: commercial use with credit, but its
   share-alike reaches what is published from it; FTN's full package is paid), collegefootballdata's recruiting and
   talent data (commercial use allowed on the free tier; built for next September), the NBA's referee assignments
   (ask the league first, and only if `crews` says yes), the prediction markets' player props (Kalshi's developer
   agreement limits reuse of its API: read it whole before a price is stored or shown). Each term was read by a web
   search on 9 December, not yet from the whole page: nflreadr's load_ftn_charting reference, collegefootballdata.com's
   terms, NBA.com's terms of use and Kalshi's Developer Agreement (docs/DATA_CANDIDATES_2026-12.md).
5. **Idea 2, What-if Sim:** needs the box's CPU for the "if X sits" games.
6. **The parlays' Top tier** (H9): the class check changes only after its read, in shadow first.
7. **Taste** (docs/DESIGN_QUEUE.md, five items, each measured and not acted on): a phone on its side spends its first
   screen on chrome (the hero could stand aside); a game page on a phone reaches its jump row 1.6 screens down, under
   the crowd and money panels, and its Edge picks 3.9 (the row could come straight under the lines); the top bar's
   icon row between 381 and 760 px; a section's title in one size (11.5 px at 800 on the home and the boards,
   13.5 px at 700 elsewhere); the share button in one size.
8. **MLB's rules behind a switch each** (its fix 6): an off-season job before spring.
9. **The signed-out layout shift** (0.146 on every signed-out desktop page, the last one on the site): about
   0.75 s in, the paywall hides the 64 px top bar and the page moves up. Two ways, both the paywall's look and so
   yours: keep the top bar on the wall, or hide it before the first paint for a reader the page remembers as
   signed out (a member on a new device would then see the bar appear late instead).
10. **The sign-up wall at 200%** (both one line, both on the paywall's own page): its members' table turned off the
    scroller every other table has (`.fl-twrap { overflow: visible }`), so at 200% text the wall pans 16 px on a phone;
    and the dock's "Create your free account" keeps the keys while it is slid away (`inert` while `.away`).
11. **The desktop top bar at 200% text alone** (Firefox's text-only zoom; page zoom is fine): the right-hand row runs
    361 px past a 1440 screen. A container query in em on the bar lets the freshness chips and the Ask pill's words
    give way only when the text is doubled; it puts layout containment on the sticky bar every page wears, so it waits
    for a WebKit check (the nightly job) rather than going out unattended.

## 8. The single next item

Run docs/RUN_NEXT.md 00v and 00w on the box and paste them back.

## Appendix: every box command, in one place

The same lines as docs/RUN_NEXT.md 00v (the first four) and 00w (the nineteen after), each read-only, in the order to run them. Paste back what each prints.

```
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py scoreboard > /tmp/scoreboard.txt 2>&1; echo "exit $?"; wc -l /tmp/scoreboard.txt; cat /tmp/scoreboard.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py shadow > /tmp/shadow.txt 2>&1; echo "exit $?"; cat /tmp/shadow.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py gaptest > /tmp/gaptest.txt 2>&1; echo "exit $?"; cat /tmp/gaptest.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py ranks > /tmp/ranks.txt 2>&1; echo "exit $?"; cat /tmp/ranks.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py withinfirst > /tmp/withinfirst.txt 2>&1; echo "exit $?"; cat /tmp/withinfirst.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py tickets > /tmp/tickets.txt 2>&1; echo "exit $?"; cat /tmp/tickets.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py signals > /tmp/signals.txt 2>&1; echo "exit $?"; cat /tmp/signals.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py blend > /tmp/blend.txt 2>&1; echo "exit $?"; cat /tmp/blend.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py newslag > /tmp/newslag.txt 2>&1; echo "exit $?"; cat /tmp/newslag.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py scripts > /tmp/scripts.txt 2>&1; echo "exit $?"; cat /tmp/scripts.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py shrink > /tmp/shrink.txt 2>&1; echo "exit $?"; cat /tmp/shrink.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py residual > /tmp/residual.txt 2>&1; echo "exit $?"; cat /tmp/residual.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py closes > /tmp/closes.txt 2>&1; echo "exit $?"; cat /tmp/closes.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py ratings > /tmp/ratings.txt 2>&1; echo "exit $?"; cat /tmp/ratings.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py altitude > /tmp/altitude.txt 2>&1; echo "exit $?"; cat /tmp/altitude.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py crews > /tmp/crews.txt 2>&1; echo "exit $?"; cat /tmp/crews.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py longshots > /tmp/longshots.txt 2>&1; echo "exit $?"; cat /tmp/longshots.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py losepaths > /tmp/losepaths.txt 2>&1; echo "exit $?"; cat /tmp/losepaths.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py stories > /tmp/stories.txt 2>&1; echo "exit $?"; cat /tmp/stories.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py shapes > /tmp/shapes.txt 2>&1; echo "exit $?"; cat /tmp/shapes.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 -m engine.bugscan --hours 24 > /tmp/bugscan.txt 2>&1; echo "exit $?"; cat /tmp/bugscan.txt
cd /srv/qellys && for lg in cbb nba nfl; do sudo -u qellys nice -n 19 python3 -m engine.contradictions --sport $lg --all; done > /tmp/contradictions.txt 2>&1; echo "exit $?"; cat /tmp/contradictions.txt
cd /srv/qellys && sudo -u qellys nice -n 19 python3 homecheck.py crossed > /tmp/crossed.txt 2>&1; echo "exit $?"; cat /tmp/crossed.txt
```
