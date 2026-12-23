# NBA archive handoff

The standalone HTML is an editorial edition. It has no dependency on member feeds or account state.
The public NBA game ID is the permanent key. The June 19, 2016 evening game in Oakland was
also June 19 in America/Detroit. Use the scheduled instant converted to America/Detroit
for future games, never the date of a UTC export.

Check the linked NBA box score, play log and Irving article together with
[the league's James stat line](https://www.nba.com/watch/video/cavaliers-vs-warriors-game-7).
The 3:46 interval uses the league article's rounded clocks (4:39 minus 0:53).
Before release recheck Final, both teams, game ID, clocks, score and player totals.
Hold an inconsistent edition. For corrections update the original URL, visible verification
time and dated correction note with the prior and corrected values and official source.
Withdraw disputed claims until verified. Re-run checks and follow the owner’s release process.
No automatic feed or footage is included.

## Campaign links after release only

Use /recap-nba-0041500407.html with one of these query strings.

    ?utm_source=instagram&utm_medium=organic_social&utm_campaign=nba_0041500407
    ?utm_source=youtube&utm_medium=organic_social&utm_campaign=nba_0041500407
    ?utm_source=tiktok&utm_medium=organic_social&utm_campaign=nba_0041500407
    ?utm_source=threads&utm_medium=organic_social&utm_campaign=nba_0041500407

No platform is connected by this page. Use no individual identifiers.
When the existing analytics switch is enabled, engine.analytics.report() shows
report_view (first visible load) and engaged_visit (15 uninterrupted seconds visible)
by nba_0041500407_<channel> under reader actions. Direct includes unrecognized or
ambiguous tags. Both calls omit credentials and referrer. GPC or DNT suppresses both.
Counts are best effort, per document, UTC daily totals. Reloads can count again.
They measure tagged traffic, never distinct people, verified conversions or billing.

Run QB_BROWSER_TESTS=1 python3 tests/test_nba_recap.py in a Playwright environment.
The test uses local temporary databases and does not need production credentials.

## Previous Detroit date · local review only

The Dec 22, 2026 edition is a hand-checked article, not a running feed.
NBA game 0022600421, [NBA summary and AP game account](https://www.nba.com/game/det-vs-okc-0022600421)
corroborate the two finals, three-point makes and attempts, Jenkins points and
108–106 sequence. The 7:57 p.m. stamp, 6/11 and three separate verdicts came
from the owner's authorized walkthrough of Record → Game reports → Read the report.
The actual private archive was unavailable in this checkout. Reconcile it before release.
Never copy the picks, lines, injury names, prose, player forecasts or member UI.
Use one of instagram, youtube, threads, tiktok or x for utm_source. Example after release:

    /recap-nba-0022600421.html?utm_source=x&utm_medium=organic_social&utm_campaign=nba_0022600421

### On an authorized host with a read-only source mount

1. nba_build.py calls leaguereport.attach. The final grading in gamereport
   uses reportgrade and reportfacts. reportarchive.save writes under the full
   board directory, normally data/built/report_archive/nba/YYYY-MM-DD/AWAY@HOME.json.gz.
   For this example the filename is DET@OKC.json.gz. Never move this directory into web.
2. After grading, provide one local UTF-8 JSON bundle per game. The top-level
   schedule field is the NBA schedule object used by engine.sources.nbadata.parse_schedule_day,
   box is the official LiveData boxscore object with game.gameId, gameStatus,
   awayTeam and homeTeam (teamTricode, score and statistics.threePointersMade and
   threePointersAttempted). verified_at is the trusted collector's timezone-aware ISO
   verification timestamp for both inputs, within six hours. Only use approved
   official data. The offline command cannot authenticate a user-supplied file.
3. Run from the checkout, with an existing empty private output directory:

       python3 tools/nba_recap.py /private/game.json data/built /private/review

   It selects yesterday in America/Detroit from the schedule, requires one matching
   ID and matchup, matching tip and scores, two explicit finals, and a kept, graded
   report. reportrecord.row_of supplies aggregate reads and verdicts. Only the approved
   numeric facts, team codes, dates, ID and three verdicts enter the review template.
   An exception means hold that game. Missing or ambiguous games are never guessed.
   The output is noindex and has no tracking. Review files cannot overwrite an
   earlier edition. Use a separate directory to compare corrections.
4. Before promotion, check source timestamps, play sequence and corrections,
   write original analysis, register the exact game ID in analytics.clean,
   add the canonical URL and shared script as in the Dec 22 edition, test and
   follow the normal release process. No scheduler, production mount, feed
   credentials, public JSON endpoint or auto-publisher is configured here.
