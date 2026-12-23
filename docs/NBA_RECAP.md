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
