# mlb builder log
- 29 Dec: Retrosheet through chadwickbureau has event files 2015-2026 INCLUDING the whole 2026 season (2,429 games). Downloaded to
  raw/YYYY; chadwick 0.11.0 compiled in cw/; `cwdaily` gives every player's box for every game: dYYYY.csv (12 seasons, 811k rows).
- season1.py: last season by market off receipts.csv (13,062 distinct picks). Total bases under 1.5 won in both halves
  (+4.2%, +5.2%, n 1,785); hits under .5 plus money +6.7% (840); strikeouts overs lost (90, -23%); HR long shots -20% (n 2,868,
  the after-5-Sep plus is a single absurd price).
- DONE item 6: kinds of game (kinds.py, kinds2.py, kinds3.py, rec.py). Held out 2024-26 within .06; home/away and order make no
  difference; own record 9,358 picks .5764 -> .5615. rec.pkl = last season's picks joined to Retrosheet (only 3 of 11,054 graded otherwise).
- DONE item 2a: dry run (slate.py, filldb.py, run.py, day.sh in S/new/mlb; copy of the repo in sim/) of 15 Aug 2026 moved to today. Report, picks,
  parlays, SGPX (3+3), Most Likely (68), POTD none, light board all build. 3-legs short in 5/15 -> unrelated.py, off, commit 2.
  Correlations corr.py; replay mix.py. HR parlays replay hrpar.py: HR singles -16.0% +-4.3 (n2795), 2-leg -5.6% +-16.5 (n1008).
- DONE item 2b: finals box read fresh (fulllines.final_box).
- DONE item 3 measured, NOT shipped: secondlook_not_shipped.py (sl.py walks, slfit.py fits, votes3.py, parl.py). Beats slot-average on 2024-26 for every
  market, but loses to the price on our record (.6691 v .6596 v ours .6607), "6 short" was -98u in version 1, -28u in version 2 (placebo .19),
  and as a leg filter it makes parlays worse (3-leg +174.5u -> +144.1 at -.06, +52.5 at -.03, -13.6 at 0). Flat.
- Item 4 measured (season4/5.py, post.py, oct.py): clinched clubs' last week starters 18+ outs -15/-18 pts, playoffs 15+ outs -10/-20, last week all -4..-10,
  eliminated last week -6..-9; bats cold games 1-10 (TB2+ -1.3..-3.0). Our record: too few starter bets there to say. -> words only: engine/mlb/stakes.py.
- DONE item 4: 5e6fc4bd stakes.py words.
- Two-bases-or-more pairs through the site's own maker (pow.py): 280 tickets +14.6% +-15.8 (halves +50.7u/-9.8u), FD/DK 40 +33.9% +-48.3; HR pairs 999 -4.1% +-17.8.
  Singles behind them -2.1% +-5.5, so not an edge. NOT built; owner question.
- Grading of the dry-run slate OK: 419 singles, 83 game tickets, 6 SGPX, none left open (grade.py).
- Live tab: outs bets had no number (fixed). SGPX slot vanishing in the live dry run was my moved kickoffs, not the site.
- UMPIRES (ump.py): site factor (shrink 8 games) deserves only 10-25% of its size; worse than none in K and runs, both periods; best shrink 250-400 games. Fix behind switch.
- ENV (env.py), share each site multiplier deserves (21-23 / 24-26): park hits .81/.79 ok; park TOTAL BASES .43/.40 (counted twice, worse than none);
  park HR .73/.59; weather TB 1.67/1.71, HR 1.74/1.87 (heat: HR +9.5% per 10F, site 4.5%; TB +4.5%, site 2.25%); wind about right. Next: replay on record.
- Replay of those corrections on last season's record (envrec.py, 6,459 hits+TB picks): no help. Slope beyond our number -1.48+-.70 (should be +1.2); picks it would drop 309: +12.3u;
  against us by 2%+ 1,744 +1.7% vs for us 1,844 -0.5%. Not shipped as a pick change. Only honest words about umpires considered.
- Catcher (catch.py), not read by the site: worth about 1% on strikeouts either way; deviance -.0004 (3 seasons, shrink 2000-4000), both periods. Real, too small to build.
- Umpire-only replay on record: 376 picks the site's umpire number put over the price went +23.3u +6.2%+-5.3, so the record does NOT back the change. Not shipped.
- Done 5 commits, head d5362fc6; large scratch deleted (rebuild with get.sh).
