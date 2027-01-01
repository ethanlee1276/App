# NFL late season: running log
- 12:08Z fixed: engine/restwatch read every week as 0 on the site (period "017", code wanted "2026-W17"): no rest flag,
  week-tagged announced rest never counted. Also playoff games counted into W-L and "remaining". Warning now last game only.
- ctl.sh REV test files... = control runner.
- 12:20Z done: engine/lastgame (rest chance, who plays), report section, Fantasy mark-down, clinch said once, first TD long shot rule, engine/restnews (switch QB_REST_NEWS off).
- NEXT: walk a week-18 board; playoffs study; projection switch; clubs with nothing left; sources.
- Playoffs study (post.py..post4.py, w18form.py) 2015-25, 131 games: RB2 yards -25% (d -5.9, t -4.6; adj for opp -25% se 6; held-out by season rmse 20.43->19.25 t2.4; both halves), carries -16% (4.21->4.13 t1.4); RB3 -28% se 13; QB runs +12-16% (rmse 2.70->2.67, t.6), QB att +4-6%; RB1 yards -12% raw but -5% se 4 with opp in, not held out; WR/TE flat; totals under 51.9% n131; home 54%. over at his usual: RB2 yds 37.8 vs 48.5.
- week-18 cut game in form (rested WR/TE): got 49.0 yds, proj 38.9 with, 45.6 without; rmse 32.7->30.1 n30 t1.3; backs worse without (n7).
- 12:50Z walked wk 17, 18 (parlays+sgpx+potd with SOON=1), wild card (19), Super Bowl (22). Fixed: doubled rows, plan words, posted note, POTD rule, playoffs in the report schedule, SB venue. playoffbacks switch QB_PLAYOFF_BACKS off. NEXT: rest shares into projections (switch), item 4 study, sources, browser half, clean up.
- item 4 done: dead.py/dead2.py flat everywhere (young men, new QB, interim coach, first man missing, snaps jumped) in wks 13-18 2017-25. und.py: rule holds even where rest chance <.25 (39.2% overs n623 v 50.7% the 4 weeks before).
- sources: IR returners measured flat (irback2.py): listed only .76 carries n55, back off IR .97 n10 / catches 1.00 n30; no change. NEXT: ask space fix, browser half, cleanup, report
- 13:20Z all done, 17 commits, tree clean; reporting
