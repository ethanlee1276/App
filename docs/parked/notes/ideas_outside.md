# Key "outside": what the good apps elsewhere do, bent to our strength (30 December 2026, 00:00Z to 00:25Z)

Read only: nothing in the repo or in w_join was changed. 38 of the 40 allowed page reads were used (all 200s), the last at 00:23:28Z.
My scripts and fetched files are beside this one: outside_*.py, outside_get.sh, outside_data/.

## What was measured
* A normal night (outside_nights.py, outside_ties.py), from /api/record/day for 19 nights, 9 to 28 December (none on the 24th):
  3,800 settled parlays, 1,153 came in, our chances said 1,139. Since 16 November (record.json, game_parlay_record): 2,210 of 7,162, said 2,125.
  Because parlays share players, a night swings 1.6 to 2.1 times as much as separate bets would. With the shared players alone 13 of 19 nights
  fall in an "8 nights in 10" range; it has to be about 1.2 times wider for 15 of 19. Check on all 44 nights before any word is shown.
  Ranges at 1.2: 28 Dec 25 of 160, said 46, usual 29-62 (cold, about 1 in 18). 27 Dec 103 of 362, said 110, 85-136. 26 Dec 78 of 307, said 86, 63-109.
  14 Dec 31 of 180, said 57, 40-74 (cold). 13 Dec 114 of 261, said 78, 57-98 (lucky). Tonight's 201: about 60, 42 to 78 (my estimate).
* The same by league (outside_league.py), as Report Picks shows one league: 33 league nights with 40 parlays or more, 25 inside the wider range (76%). Football on 27 Dec:
  14 of 120 came in, said 35, usual 20-51, -78.5 units (cold), while the NBA had 48 of 122 (said 41) and the NHL 41 of 120 (said 34) the same day.
  Football swings most: its legs in one game move together, so the range has to be fitted with that before football's words are switched on.
* The misses that sank a night (outside_sank.py): five misses sank 45 of 135 on 28 Dec; over 19 nights a night's five busiest misses sank 678 of 2,647 (26%).
* Games like this one at the half (outside_half.py): the repo's own test game with invented players, 4,000 plays with the real engine in 4.1 s.
  Before: home wins 69%. Away 14 Home 10 at the half: 362 plays within 3 of the gap and 5 of the total, home won 46%. Away 3 Home 20: 217, home 96%.
  Two small numbers a play to save (the half-time score), about 27 KB of text a game before compression.
* When it lands (outside_land.py, engine/proplive's own arithmetic): of the times Nabers gets 5 catches at our 28 Dec chance, 24% are in by the half and 64%
  by the end of the third; McCarthy's 190 yards 8% by the half; the three together are almost never in before the fourth quarter.
* Shared players across a night (outside_share.py). The per-game sentence is ALREADY THERE since 29 December (report.js sharedLegs, bestparlays.js
  bpSharedHTML), so that idea was dropped and only the morning half (which misses sank the night) kept, inside idea 1.
* The side by side (Giants at Lions, 28 Dec): our pair Gibbs and Nabers to score 27%, take +290; their legs multiplied pay +228. An invented friend's three
  (the same two and St. Brown): about 13% by our own pairs, needs about +685, the legs multiplied pay +541.

* What changes after the afternoon read (outside_moved.py; tonight's public boards at 3:41 PM and 7:12 PM ET): 8 of 9 NBA games moved (7 spreads and 5 totals by a point or
  more, 3 prices to win by 3 points of chance or more); hockey 1 of 11. Philadelphia at Sacramento (10 PM): Jaylen Brown questionable at 3:45, out at 4:15 PM; the Kings from
  9.5 to 8.5 point underdogs; the total from 229.5 to 227.5. The report's own box counts only from its last rewrite (watch_at), so a reader who comes back never sees this.

## The ideas, best first
1. A normal night. 2. New since you read it. 3. Games like this one. 4. When it lands. 5. Theirs, then ours. 6. Listen to the report.
Bold: gift a report.

## Where each was seen
* Normal range beside today: Apple Weather "Averages" https://www.cultofmac.com/how-to/see-past-weather-iphone ; an app that asks only "is today normal"
  https://apps.apple.com/app/id6759072640 ; poker's expected line https://www.pokerskill.com/poker-glossary/variance/ ; "Checking our work" https://projects.fivethirtyeight.com/checking-our-work
* Same position before: Lichess opening explorer https://lichess.org/blog/Vs0xMTAAAD4We4Ey/opening-explorer ; Stokastic "Ask the Sims" (search results only, the site did not open
  from here) https://www.stokastic.com/articles/prediction-markets/simulation-betting-101-ask-the-sims
* When it arrives: Flighty's arrival forecast https://www.going.com/guides/flighty-review ; election night hour by hour https://projects.fivethirtyeight.com/when-will-we-know-who-won-2024-election/
* Your move, then the best move: Chess.com Game Review https://support.chess.com/en/articles/8584089-what-is-game-review ; slip checkers that grade only: https://apps.apple.com/app/id6747610423 , https://apps.apple.com/app/id6742766677
* Read to me: Yahoo's audio digest https://www.axios.com/2025/12/09/yahoo-ai-audio-daily-digest ; ESPN SportsCenter For You https://espnpressroom.com/feature/chris-fowler-us-open-sportscenter-for-you/
* New since you read it: Google Docs marks what changed since your last visit https://support.google.com/docs/answer/190843 ; Circa's news app gave only what was new in a story you follow
  https://thenextweb.com/news/circa-refocuses-bite-sized-news-app-around-daily-brief-catchups-wire-story-updates
* The year added up (left out, see below): Spotify Wrapped https://9to5mac.com/2026/12/02/spotify-wrapped-2026/ ; DraftKings' most-bet list https://www.covers.com/industry/draftkings-reveals-most-bet-teams-and-players-and-largest-upsets-of-2025-dec-30-2025
* Gift one article: https://thenewyorktimeshelpcenter.helpjuice.com/360060848652-Gift-Articles-for-New-York-Times-Subscribers ; Flighty live sharing https://www.imore.com/flight-tracker-flighty-adds-live-flight-location-sharing

## Looked at and left out
"Our 2026", a year page for New Year's Eve: 7,162 parlays came to +665 units at the price we say to take and -563 at the legs' own book prices multiplied, so its first number
would be one almost nobody could have got; a question for the owner, and one day to answer it.
First week on pretend money (needs "I placed it" first; Schwab paperMoney https://www.schwab.com/trading/thinkorswim/paper-trading); shared players per game (there since 29 December);
"previously, our history with him" (there); a list of what to put on the TV (no channel data).
