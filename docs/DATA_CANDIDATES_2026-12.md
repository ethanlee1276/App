# Data we could add (December 2026)

The audit's section 10 (docs/QELLYS_FULL_AUDIT_PROMPT.md). Before anything is ingested: what docs/INVENTORY.md and
docs/DATA_SOURCES.md say we already read, the source's terms written down, the owner's yes for anything paid, and one
hypothesis with one held-out test. Nothing below has been fetched by this audit.

| Candidate | Already read? | Terms to check | The one hypothesis | Its held-out test | Needs |
|---|---|---|---|---|---|
| FTN's NFL charting via nflverse (play-action, motion, blitzers, catchable targets, drops) | **Yes, since 28 September** (corrected 9 December: this row said no). engine/sources/ftn reads it each week; the matchup scan, the carry and pass charts and the reads quote it, credited "FTN Data via nflverse" | CC-BY-SA 4.0 per the nflreadr reference: commercial use with that credit, and its share-alike reaches what we publish adapted from it. **The owner approved it, 9 December**: "the ftn charting we use it's been approved" | Catchable-target and drop rates make the receivers' catch and yardage projections better | chartfit.py, walk-forward and held out: on 2025 none of its nineteen numbers cleared (the play-action rate on passing yards closest, +0.005 ± 0.005 AUC), so no projection reads it. Read again with this season held out: RUN_NEXT 00x | the 00x paste |
| collegefootballdata's PPA, havoc, returning production, talent composite and recruiting | Partly: CFBD's play-by-play and stats on the key we hold (free tier) | the free tier's own terms and rate limits; attribution | Recruiting and talent composites move the preseason and early-season team ratings toward the results (the owner wants recruiting and high-school data in the college model) | Held-out margin error in weeks 1 to 4 of 2022 to 2025, with and without them | nothing paid; off season now, built for next September. **The read is written (9 December, the owner's yes):** `homecheck.py talent` (engine/talentheld, H25) reads weeks 1 to 4 of 2022 to 2025 without the prior, with it as the build blends it and with it as talent.py specifies; reading the build for it found the as-built weight at its 5% floor from week one (a September rating pooled with last season's games, which the weight counts). **Terms read 9 December (search):** collegefootballdata.com's terms (Rad Sports Analytics LLC, effective 12 August 2026) allow commercial use on any tier, which sets only the quota. Credit is appreciated, not required ("Data provided by CollegeFootballData.com."), and one account may not dodge a quota with others. A third-party summary adds no resale of the raw data and no key in a page's code; we keep it on the server already |
| Referee and umpire assignments not yet read | Partly: the NFL's referee before kickoff (Football Zebras' post, read sentence by sentence), the NBA's crews after the fact (`game_officials`), baseball's plate umpire in the ABS era (engine/mlb/umpires) | each source's terms | An NBA crew's foul rate moves free throws and the pace enough to price | Held-out log-loss on free-throw-heavy props and totals with the crew's measured rate; needs tonight's assignments, posted the morning of the game | the NBA's assignment page read (a new fetch): its terms. **Terms searched 9 December:** NBA.com's Terms of Use govern the league's sites, and nothing found allows automated or commercial reuse of the assignments: read nba.com/termsofuse whole and ask the league before any fetch, and only if `crews` says yes. **Asked first on what we keep, 9 December:** `homecheck.py crews` (engine/crewread), each official's past excess over the league's recent miss on the total, walk-forward a night at a time and summed over the crew, judged on the later half against the league's level alone and crew against crew on the same night (refcheck.py's NFL answer was no); the fetch only on a yes. **First run, 9 December night (00w): no game read, corrected before any verdict.** It took the total off the game row, which a basketball row never holds, so all three leagues read "0 games with a crew and a total". It reads the build tape's closing total now (09cb3184) and says how many games have a crew and how many a close; 00z runs it again |
| Travel distance and altitude | Mostly: basketball's and hockey's rest and travel (back-to-backs, games in 4 and 6 nights, miles, time zones, built 8 December); altitude in the NFL's kicking (engine/kickphysics) | none new | Denver's and Utah's altitude lowers visitors' second-half efficiency in the NBA beyond rest | Held-out second-half total error at the two arenas, 2021 to 2026. **Its full-game half built 9 December:** `homecheck.py altitude` (engine/altituderead), the visitor's points against the market's implied at the two arenas and elsewhere, by the visitor's rest, the earlier seasons judged on the later; the table keeps no quarter scores, so the halves wait on keeping them, and only if this half shows an effect. **First run, 9 December night (00w): no game read, corrected before any verdict.** A basketball row keeps no spread or total (0.0 and empty are the ingest's placeholders), so it found "no nba game with a spread and a total". It reads the build tape's closes now (201a9ddc), which hold the seasons the builds ran, not 2021 on: the earlier-against-later split waits for a second season of closes, and 00z says how many games it has | nothing |
| Prediction-market props | Partly: Polymarket's and Kalshi's public APIs feed the prediction desk; their game markets anchor some sims; no player props are read | each market's API terms; Kalshi's are per market | A prediction market's player-prop price, where one exists, adds to the books' fair (method 4's stack) | Held-out log-loss against the close with and without it, on the props both quote | which props they list; volume. **Terms searched 9 December:** Kalshi's Developer Agreement forbids sublicensing its API and keeps Kalshi's rights in the API and its derivative works. No clause on redistributing market data turned up: read the whole agreement before a prop price is stored or shown. Polymarket's are not read yet |
| Any other free, terms-clean feed | | | One hypothesis and one held-out test each, written here first | | |

## The rule

A source enters a board only through its held-out test, in shadow first, and the source's terms are written in
docs/DATA_SOURCES.md beside it before the first fetch. Anything paid waits on the owner's yes, with its price.

## 29 December 2026: what we download and never read

Looked for by name in every reader and build. "Measured" is held out: fitted on other seasons, judged on one never seen.

| League | Field, in an answer we already fetch | What it could tell a pick | Who would read it | Verdict |
|---|---|---|---|---|
| NBA, college | who every sportsbook took down (`Game.pulled_players`, the odds reader's own mark) | a man who will not play, before a report says so | the report; the board when switched on | **Built 29 December** (engine/hoopsdown): said in the report, the board's use off (`QB_HOOPS_DOWN`) |
| NBA, college | his shots for his last club (in our own game logs, dropped when he moves) | his points and threes in his first weeks at the new one | engine/nba/shooting | **Built, off** (`QB_HOOPS_NEW_CLUB`): points 1.7% and 1.3% closer, threes 1.5% and 1.2%, every season |
| NBA | the starters on ESPN's game page before the tip | tonight's five, worth 5.5 to 6.0% of the minutes' error | engine/nba/starters | **A look, off** (`QB_NBA_FIVES=look`): nobody has seen whether the page has them in time |
| NBA | why a man did not play (`reason`, `notPlayingReason`, `notPlayingDescription`: rest, injury management, illness) | who sits on second nights | engine/nba/whoplays | Measured, flat: log loss .2219, .2576, .2638, .2204 to .2218, .2573, .2635, .2205 (70,128 man-games) |
| NBA, college | fouls (`foulsPersonal`; ESPN's PF) | a short night that was foul trouble, not a smaller role | engine/nba/minutes | Measured, no: NBA worse in every season (0.05 to 0.21%), college +0.07, +0.03, +0.08, +0.15, -0.14% |
| NBA, college | the other club's injured (its list is read, and only for its own men) | a softer defence tonight | engine/hoopsdvp | Measured, small: points +0.10% at best and -0.18% at worst, assists in college +0.06 to +0.12%; a man facing a club without 50 minutes of its regulars scores 3% more in the NBA, which the game's total should carry |
| NBA | fouls drawn, plus/minus, points in the paint, on the break and on second chances, his shots blocked | little beyond the shot places already read | none | Not measured |
| NBA, NHL | the league's own scratches and referees in the game page (`scratches`, `referees`, `headCoach`) | a man out half an hour before the start | the report | Not measured: when they appear is not known |
| NHL | shifts, giveaways, takeaways, face-offs, penalty minutes | his role | engine/nhl/secondlook | Measured on 103,003 man-games against a plain read, not the board's: shots 0.09 to 0.12%, blocks 0.17 to 0.23%, hits 0.01 to 0.18%. Too small to build |
| NFL | `racr`, `pacr`, `receiving_epa`, snaps by unit (`st_pct`) | role and form | engine/role | Not measured; two weeks of the season are left |
| College football | `secondLevelYards` and its kind in the team stats | how a run game breaks long | engine/cfb/model | Not measured; five playoff games are left |
| MLB | bat speed, sprint speed, `roofType`, the 40-man | hits and steals | engine/mlb | Off season, and a lockout since the start of December |

ALSO FOUND ON THE WAY, in games already stored: college's rest table was the NBA's and took 4% of a man's minutes after a
week off he does not lose (`QB_CBB_WEEK_OFF`, off); a first-year college man reads right (within 1% from February);
expected touchdowns beside a man's own (ffopportunity, below) read NFL touchdowns 0.20 to 1.27% closer in five seasons and
yards and catches by a third of a percent, which is flat.

## 29 December 2026: what is out there

Searched, not fetched. "Terms not read" means their page could not be opened from the build session, so nothing is built.

| League | Source | What it holds, how fresh | Terms, in a line | The box can reach it |
|---|---|---|---|---|
| All | [sportsdataverse-data](https://github.com/sportsdataverse/sportsdataverse-data) | box scores and play-by-play of the NBA, college, hockey and football, a day behind | CC BY 4.0, read: commercial use with credit | Yes, GitHub |
| NFL | [nflverse-data](https://github.com/nflverse/nflverse-data) | play-by-play, snaps, charting, injuries, daily | Creative Commons, read; FTN's part share-alike | Yes, in use |
| NFL | [ffopportunity](https://github.com/ffverse/ffopportunity) | expected catches, yards and touchdowns by play, weekly | data CC BY-SA 4.0, read: credit, and what we adapt from it is shared alike | Yes, GitHub |
| College basketball | [CollegeBasketballData](https://collegebasketballdata.com) | line-ups on the floor, substitutions, plays | [the terms](https://collegefootballdata.com/terms) are the football site's, one company; as reported, every tier has the same commercial rights; 1,000 calls a month free, paid from about $1 | Its football sister is in use; whether our key works there is not known |
| College basketball | the conferences' availability reports | who is out, the evening before and on the day | public pages, one vendor's data call, as football's | Built, waiting for one look (engine/cbbavail) |
| NBA | the league's own injury report and referee page | statuses through the day; crews in the morning | [NBA.com's terms](https://www.nba.com/termsofuse), as reported: nothing on the site may be reused for a public or commercial purpose | Do not build |
| NBA, NHL, NFL, MLB | [BALLDONTLIE](https://www.balldontlie.io) | live box scores, injuries; line-ups on the dearer plan | $9.99 or $39.99 a league a month; terms not read | A client is built (engine/sources/balldontlie); our key is the free plan |
| NBA, NHL | [SportsDataIO](https://sportsdata.io) | confirmed line-ups and goalies by hand, the freshest found | a commercial licence is by quote; terms not read | Unknown |
| NBA, NHL | RotoWire's feed | confirmed line-ups 60 to 90 minutes before | sold through partners; terms not read | Unknown |
| NHL | MoneyPuck, Natural Stat Trick, Daily Faceoff | shot quality, lines, power-play units | terms not found by search | Do not build until read |
| All | Bluesky's [public reads](https://docs.bsky.app/docs/advanced-guides/rate-limits) | beat writers' posts, by the minute | made for public use, limits "generous"; its terms on commercial use were not found, and no list of writers is proved | Unknown |
| All | [The Odds API's exchange and pick'em regions](https://the-odds-api.com/sports-odds-data/bookmaker-apis.html) | Kalshi, Polymarket, Novig, ProphetX; PrizePicks' lines | on our plan; each region costs a pull's credits again | In use for the books |
| Outdoor games | [Open-Meteo](https://open-meteo.com/en/pricing) paid | the hourly weather we read free today | free only for non-commercial use, as reported; the paid plan was $29 a month at launch | In use; the National Weather Service is the free way out (runbook KY) |

## For the box, when the owner wants them

    sudo ./deploy/setenv.sh QB_NBA_FIVES look     # writes one setting: start looking for the NBA's fives
    python3 -m engine.nbafives                    # reads only: best run 30 minutes before a tip, and again a week later
    python3 -m engine.hoopsdown                   # reads only: how often men taken down by every book really sat
    python3 -m engine.seasonstage                 # reads only: where every league's season is today
