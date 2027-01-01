# fast: log
- srv.py (9531): the site as served (trimmed, gzip) with the member boards of 27 Dec (S/wf_pages). load.py: cold open, slow 4G, CPU 4x. base.json = before.
- Live box still runs an OLD Caddyfile: files added since ~8 Dec (crypto, simgame, simple, overunder, motion, emptyart, likelytop) go out WITH comments; missing /data/x answers the home page.
- record_head.json 1.24 MB / 218 KB gz on every visit: by_sport 103 KB, parlays 20, pooled 22. tracing what is read (trace.py)

## All 19 commits, oldest first (29 Dec 2026)
- 99e17d65 Every page starts with 150 KB less to download: the short record holds only what the pages read
- ac086c11 Live tab: the games come first and the bets no longer jump 530 pixels down as they land
- 711ed707 A page brings its own code first: Zeno, Fantasy, crypto, the Record, an account and a game open seconds sooner
- 80da6c65 Picks stay where they were drawn: what lands late on eight pages has its place held
- 8539d51d Fantasy stands 3 seconds sooner on a phone: read once and drawn once
- 9bd17d94 Report Picks opens lighter and nothing on it moves: a folded game's parlays are drawn as it is opened
- 4db0d8b4 The Record opens lighter: a kind of parlay's card is written when its row is tapped
- 1a499b86 Every visit carries 5 KB less: the league desk comes with the pages that draw it
- 1afe5c4f Opening Live or Edge from another page answers at once: each page draws its own bets, once
- 2443e492 From Fantasy, Crypto or your account to another page, that page opens straight away, not Home first
- 3086b0b6 "Show all" on Fantasy's week answers the tap three times sooner, and says "421 players", not "playerss"
- 05bf795f "Open the game and its report" glides to the report and stays there: it no longer jumps down the screen on the way
- 7eaaa20c The two kept places on a phone sit in the part of the style sheet their names are allowed in
- 35ad722f A test counts what every page downloads, draws, reads again and moves, and fails when one gets clearly heavier
- e071c7fc The sign-up page's numbers are ready sooner: its newest graded pick is found in 4 ms, not 60
- a056aa7a The Record and the injury report ask for their files at once, and say so when nothing answers
- da747a52 An NFL player's fantasy panel opens sooner: the position's ranks are counted once, not for every player
- b23b5623 A game page is 40 KB lighter, and every league's play tracker lighter too, once the web server's settings are installed
- ee2e578b Retry works on every page, and one dropped connection no longer leaves a page empty for the whole visit
- Correction to ee2e578b's message: Retry redrew 12 pages; the Lab, the race and Futures asked again, but their files are not on the test server.
- No held file, no switch. Merge notes: deploy/Caddyfile @trimmed line and engine/shrink.FILES grew together.
