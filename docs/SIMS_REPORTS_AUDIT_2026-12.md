# Sim Games and game reports: the audit (December 2026)

The audit's section 7 (docs/QELLYS_FULL_AUDIT_PROMPT.md). The sims' own living document is docs/SIM_DATA_AUDIT.md
(what each sim reads, what it could read, each measurement and VERSION bump with its graded result); this file is the
audit's view across it, and what this audit built.

## 7.1 SIM_DATA_AUDIT, where it stands

`engine/simrecord` grades every finished Sim Game: the final's PIT spread, each player line's 10-90 band coverage,
the win and total chances' Brier against the market, and the sims' picks. Where each sport stood on 8 December
(docs/SIM_DATA_AUDIT.md, "The order I would build next"):

| Sport | State | Waiting on |
|---|---|---|
| NFL | VERSION 32 live (third down's sack, catch and throw to the sticks, the league's); every miss measured since 2 December fixed as a VERSION bump, each graded before the next | 14 graded games: too few to tune more (the brief's own warning); the 6-12 third-down catch touchdown (42% against 52%) and the first half's field goal attempts (0.82 against 0.75) are measured and left until the record can tell |
| NBA | the defence by zone behind its held-out gate (engine/courtfit) | the zone verdicts on the heartbeat (`zones`); the total read at 500 games |
| College basketball | VERSION 8: who sits drawn each night (the low lean's likeliest cause) | its roles and tails at 40 games on version 8 |
| NHL | ice time's width learned (2.15): the ten games played on it since land 77.5% of real ice times inside the 10-90 range (54% before; eight in ten is right); goalie grading fixed; the defence map behind its gate (engine/rinkfit) | line matchups, measured weekly from 8 December (engine/nhlmatchups); saves' tails at 150 lines |
| MLB, WNBA | off season | spring |

The items "in our database already, not yet in the sims" are each listed there with why they wait (basketball's
passer pairs wait for lineups; football's team efficiency feeds the reports, not the sims).

## 7.2 The Smith-Njigba pattern (H5) and confluence (H6)

Built on 9 December: `homecheck.py signals` (engine/simsignature) reads every settled prop pick whose game's
pre-game sim was kept, and asks the owner's two questions:

* **The signature:** a pick on the sim's side of the line where the market's de-vigged fair favours the other side,
  by wins above price. The brief's signature also asks for the matchup read agreeing: the journal keeps no matchup
  read per pick, so the read tests the sim-against-market part alone and says so.
* **Confluence:** how many of the projection, the sim's median and the market's fair agree with the pick's side, 0
  to 3, by wins above price. The brief names seven reads; the journal keeps these three for every pick (the line's
  move, a sharp book and the prediction markets are not journaled per pick).

Both wait on the box's paste (docs/RUN_NEXT.md 00w). If the signature wins above price held out, it becomes a named
signal with weight on the board; if more agreement means more WAP, the count goes into Most Likely's tiers, the Pick
of the Day and the parlay legs, and onto the pick. If not, this file says so.

## 7.3 The reports

* **Each kind of read against its own baseline:** built before this audit. `engine/reportrecord` keeps every
  finished game's fact check by kind of read (matchups, breakout candidates, fades, starters, angles, offence against
  defence, the game's script), and `track_lines` gives the next report a sentence on how often each kind has been
  right; `base_rates` sets a player's "beats his average" read against the ordinary game (the NFL's measured
  2017-2025: 42.2% over, 56.6% under; the other leagues weekly, engine/basefit).
* **The report, its parlays and the sim never disagree inside one game:** built on 9 December. The board's self-check
  (engine/contradictions) now reads every report pick, every report ticket's leg and every SGPX leg beside the other
  makers (an over and an under that cannot both win is BOTH WAYS wherever it sits), and, with the kept sims, a report
  pick or leg whose game's sim puts the median well across its line (SIM AGAINST). `python3 -m engine.contradictions
  --sport nba` on the box. The board's own builders already keep a report's tickets on its picks' sides
  (gameparlays' `together` check and the refused-pairs table).
* **Each report says at the top how its kinds of read have done:** built 9 December. Every report opens on one line
  (engine/reportrecord.top_line, stamped with the section lines by `stamp_track`): who wins, the breakout
  candidates and fades against their average, and each other kind with ten or more graded, on the league's finished
  games this season, the ordinary game beside the candidates and fades; taken off while no kind has enough.

## The fix list

| # | Fix | Expected gain | Evidence | Cost |
|---|---|---|---|---|
| 1 | Read `homecheck.py signals`; promote the signature and the confluence count only if they win above price held out | a named signal the owner already trusts, measured | H5, H6 | low |
| 2 | Journal each pick's matchup read and the line's move at pick time, so the full signature and all seven reads can be measured going forward | H5 and H6 as the brief wrote them | the journal has three of seven | **done 9 December, in the shadow book (S6):** every Most Likely pick kept with its projection, price, matchup and script reads, graded, read by count; the line's move and the prediction markets are not on the row and stay out |
| 3 | Run `python3 -m engine.contradictions` for each league in the nightly checks, a SIM AGAINST or BOTH WAYS finding on the heartbeat | a disagreement is seen the day it appears | 7.3 | **done 9 December:** after every build, each board the checker reads (NFL, college football, NBA, WNBA, college basketball) carries `contradictions` on the heartbeat, each kind counted, the kept sims read beside the report's picks (launch._board_counts) |
| 4 | The sims' waiting reads, each at its sample (docs/SIM_DATA_AUDIT.md) | each sport's sims as the record says | 7.1 | per read |
