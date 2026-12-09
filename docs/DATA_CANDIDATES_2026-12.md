# Data we could add (December 2026)

The audit's section 10 (docs/QELLYS_FULL_AUDIT_PROMPT.md). Before anything is ingested: what docs/INVENTORY.md and
docs/DATA_SOURCES.md say we already read, the source's terms written down, the owner's yes for anything paid, and one
hypothesis with one held-out test. Nothing below has been fetched by this audit.

| Candidate | Already read? | Terms to check | The one hypothesis | Its held-out test | Needs |
|---|---|---|---|---|---|
| FTN's NFL charting via nflverse (play-action, motion, blitzers, catchable targets, drops) | No. nflverse's play-by-play and participation are read; the FTN charting files are not | nflverse publishes them with FTN's own licence terms beside them: read them before any use on a paid product | Catchable-target and drop rates make the receivers' catch and yardage projections better | Held-out log-loss at the real lines on receptions and receiving yards, by season, 2022 on | the licence read; the owner's yes if it restricts commercial use |
| collegefootballdata's PPA, havoc, returning production, talent composite and recruiting | Partly: CFBD's play-by-play and stats on the key we hold (free tier) | the free tier's own terms and rate limits; attribution | Recruiting and talent composites move the preseason and early-season team ratings toward the results (the owner wants recruiting and high-school data in the college model) | Held-out margin error in weeks 1 to 4 of 2022 to 2025, with and without them | nothing paid; off season now, built for next September |
| Referee and umpire assignments not yet read | Partly: the NFL's referee before kickoff (Football Zebras' post, read sentence by sentence), the NBA's crews after the fact (`game_officials`), baseball's plate umpire in the ABS era (engine/mlb/umpires) | each source's terms | An NBA crew's foul rate moves free throws and the pace enough to price | Held-out log-loss on free-throw-heavy props and totals with the crew's measured rate; needs tonight's assignments, posted the morning of the game | the NBA's assignment page read (a new fetch): its terms |
| Travel distance and altitude | Mostly: basketball's and hockey's rest and travel (back-to-backs, games in 4 and 6 nights, miles, time zones, built 8 December); altitude in the NFL's kicking (engine/kickphysics) | none new | Denver's and Utah's altitude lowers visitors' second-half efficiency in the NBA beyond rest | Held-out second-half total error at the two arenas, 2021 to 2026. **Its full-game half built 9 December:** `homecheck.py altitude` (engine/altituderead), the visitor's points against the market's implied at the two arenas and elsewhere, by the visitor's rest, the earlier seasons judged on the later; the table keeps no quarter scores, so the halves wait on keeping them, and only if this half shows an effect | nothing |
| Prediction-market props | Partly: Polymarket's and Kalshi's public APIs feed the prediction desk; their game markets anchor some sims; no player props are read | each market's API terms; Kalshi's are per market | A prediction market's player-prop price, where one exists, adds to the books' fair (method 4's stack) | Held-out log-loss against the close with and without it, on the props both quote | which props they list; volume |
| Any other free, terms-clean feed | | | One hypothesis and one held-out test each, written here first | | |

## The rule

A source enters a board only through its held-out test, in shadow first, and the source's terms are written in
docs/DATA_SOURCES.md beside it before the first fetch. Anything paid waits on the owner's yes, with its price.
