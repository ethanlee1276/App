# What changes by the date, 31 December 2026 to 1 April 2027

Days are Eastern. The dates come from the code itself: `walk.py` beside this file asks every date rule for every day and prints each change.
"Tests" = the whole list of test files run with the clock moved: 1 January 11:00 (2,499 files), 11 January 11:00 (2,499), 14 March 11:00
(2,502, 23,623 tests), 1 April 11:00 (2,502, 23,688 tests). "Played" = the scratch site was built hour by hour on that day with made-up feeds
and its published files or pages were read. "By hand" = the site will not do it alone. A line without "By hand" needs nobody.

- **Thu 31 Dec**: last hours in which a new account becomes a founding fan. Played at 18:00 and 23:50; Home, Live, NFL, Record and Report Picks read. BY HAND: this branch must be live before midnight (05:00Z on 1 January), or the free Verify page lists every open NFL pick (f556e77e: 95 picks on 29 December).
- **Fri 1 Jan**: college quarterfinals; new accounts get no founding badge; "Your month" shows December (to 7 January). Mended for this day: the Verify page f556e77e, ESPN fantasy leagues ada528c1, rookies' college lines 3446604a, the injury report's history 1be435b8, college playoff numbers ba7bccb1, Ask's "last seven days" d828ab4e, the plans page e21ff226, the every-book chart 472242a4, the owner's two lists eda97724, the season's name when a date is missing 2e8113e2. Tests; played at 00:10.
- **Mon 4 Jan**: NFL week 17 is over, week 18 goes up. Played at 09:00; NFL, Record and Standings read.
- **Tue 5 Jan**: the NFL's pick card names Saturday, the next day somebody plays (c2e0ee02; it promised a Thursday). Members who sign in by phone start to be counted in the owner's "Who was here". BY HAND: members with an email address are counted only a week after they were told, and the mail goes when the owner turns on "tell_seen_days" on the desk.
- **Wed 6 Jan**: the ordinary bowls are over (last on 5 January); college shows the semifinals of the 14th, because an empty day looks up to 6 days ahead from the 8th on. On 6 and 7 January the college page is empty and says so.
- **Fri 8 Jan**: "Your month" turns to January. College's page goes on to 14 January although ESPN may list the Hula Bowl (9 January): e6790eef; the build was run on a made-up 8 January.
- **Sat 9, Sun 10 Jan**: NFL week 18, 16 games; the reports name teams with nothing left to play for. Played on both days: 16 games on each board, 331 picks open on the 9th, 307 of them settled by the 11th. BY HAND: a rest announced only on the radio or by a reporter is typed into data/nfl_rest_watch.json (empty today); ESPN's news is read by itself.
- **Mon 11 Jan**: the NFL's regular season is over: Standings says "Who is in" (db01664e). Tests; played at 11:00; NFL, Live, Record, Standings read. The odds plan calls it the playoffs from Tuesday 12 January.
- **Thu 14, Fri 15 Jan**: college semifinals. The nights are in the race page's own table. Not played on the scratch site.
- **Sat 16 to Mon 18 Jan**: NFL wild card round. Rounds go by name on Standings 866dc064, parlays 4847b832 and reports 3d731141; the bracket shows final scores df65b34e. Played on all three days and on the 19th.
- **Wed 20 Jan**: the yellow "our data isn't all in yet" bar would have come up on every NFL page and stayed to the end; it does not now (71191d21).
- **Thu 21 Jan**: college's hold on games with possible opt-outs ends (engine/cfb/model.december_window stops at 20 January). BY HAND, before the 25th: the title game is the only bowl or playoff game it does not cover, so its spread and total could post as full picks where every other one since 1 December was held. Whether that is wanted is a decision about picks: not changed.
- **Sat 23, Sun 24 Jan**: NFL divisional round, 4 games. Played on the 23rd at 11:00 and the 24th at 23:50.
- **Mon 25 Jan**: college title game. The race page is built until the 31st so the champion gets on it. BY HAND: look at the race page on the 26th; ESPN's own final could not be made up here.
- **Wed 27 Jan**: college football is out of season: its nightly builds rest and its page says the season is over (cfe33acc), not "check back closer to game time".
- **Sat 30 Jan**: the Senior Bowl stays off the college page and off Live (b19e7342, e6790eef). The build was run on this day with such a game listed: empty board.
- **Sun 31 Jan**: NFL conference championships, 2 games. Played at 11:00; NFL and Parlays read. Last day the college race page is built.
- **Mon 1 Feb**: college football's nightly results and player jobs stop until August (engine/maintenance); every game is graded by then. "Your month" shows January to the 7th. Played.
- **Fri 5, Sat 6 Feb**: NHL All-Star weekend: no league games. The hockey board takes only games of the season and the playoffs from the league's own list (nhl_build.py), so an All-Star game cannot get on it; the Live tab reads ESPN's list and would show one. Read in the code, not played.
- **Mon 8 to Thu 11 Feb**: every NBA report carries the trade deadline line ("is Thursday", "is tomorrow", "is today"); gone on the 12th. "Your month" turns to February on the 8th.
- **Sun 14 Feb**: the Super Bowl, 1 game. The card names SoFi Stadium (6a521d2e), the ticket says Super Bowl. Played at 11:00 and 23:00; NFL, Live, Standings, Parlays, Report Picks, Record read.
- **Mon 15 Feb**: no football at all. NFL pages say the season is over (bcb93e10), the NFL's builds rest, and a first visit opens on the NBA instead of the NFL. Played on the 15th and 16th; NFL, Most Likely, the race page read. One test would have gone red from this day: mended ee318a56.
- **Fri 19 to Wed 24 Feb**: NBA All-Star break. The All-Star sides on the 19th and 21st stay off the board (99924469). First games after it on Thursday the 25th.
- **Fri 19 Feb to Tue 23 Mar**: baseball's spring games do not count as a slate (7f39f0f8). BY HAND: if the lockout ends late, Opening Day in engine/oddsplan.py and engine/seasonstage.py (24 March) needs the new date.
- **Fri 26 Feb**: a second test would have gone red from this day: mended ee318a56.
- **Mon 1 Mar**: NHL trade deadline (nothing is claimed about it). Baseball's nightly results job starts. On a player's card the NFL weeks of 2026 begin to say their year ("'26 Wk 12"), on purpose. A third test: mended ee318a56.
- **Tue 2 to Sun 14 Mar**: college basketball's conference tournaments; the reports say what they do to minutes. Not played on the scratch site.
- **Wed 3 Mar**: baseball's builds wake, three weeks before Opening Day (f56a3236 moved the day by one).
- **Mon 8 Mar**: "Your month" turns to March.
- **Sun 14 Mar**: clocks go forward at 02:00, and Selection Sunday. Tests at 11:00 that day: nothing of the site's own was wrong by the hour; a fourth test was, mended ee318a56. BY HAND: read March Madness that evening: the page turns from our projected field to the real one when ESPN has it, and that cannot be tried from here.
- **Tue 16, Wed 17 Mar**: the First Four; college basketball counts as postseason from the 16th. First round the 18th and 19th, second the 20th and 21st, Sweet 16 the 25th and 26th, Elite Eight the 27th and 28th.
- **Wed 24 Mar**: Opening Day if the lockout ends in time: the baseball page, its button and its share of the odds come back by themselves.
- **Fri 26 Mar**: a first visit opens on baseball instead of the NBA (startSport in web/js/app.js and the same line in web/js/boot.js). BY HAND: if baseball is not being played, both lines must say so, or every new reader lands on an empty page.
- **Thu 1 Apr**: "Your month" shows March to the 7th. From the 2nd the NBA's reports name settled teams that sit their regulars.

The 1 April run finished at 02:23Z on 30 December: 2,502 files, 23,688 tests, one file red: test_a_dial_longer_than_a_run_finishes_over_two, which needs
a models folder this sandbox does not have and is red here at the real date too. The four tests mended for 14 March (ee318a56) pass on this day.
