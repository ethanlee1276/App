# nbalegs running log (29 Dec 2026)
12:05Z started. Gate on: light work only. Read COMMON3, NBA_LEGS, rr/final/nba.md, judge/PLAN.md, secondlook.py, legs_for, from_report, tickets_of, likeliest_first, _card_rows.
12:10Z findings so far (scripts in this folder):
- walk.py: D.pkl/F.pkl = the live look walked over 2022-23..now, each man-game's inputs + ~40 new candidate inputs (26 s). props.py: P.pkl = every settled prop once, votes by the live look, price band. kinds.py -> out_kinds.txt.
- fitm.py -> out_fitm.txt: item 4. No new input moves the error by more than ~0.1% on an unseen season (minutes MAE 4.6935 -> 4.687; deviance z's up to +5 but sizes 0.0005). FLAT for means.
- pairs.py -> out_pairs.txt: KEY. gameparlays.pair_link refuses any NBA ticket with an over and an under ("needs a fast game / a slow game"). 155,864 same-team and 175,595 other-team pairs since 2023-24: phi of overs landing together is within +-.016 for every pair of reb/ast/3s/stl/blk, max .036 (points x a teammate's assists). So no clash. This rule is why unders have no partner once steals and blocks unders were taken off (14-15 Dec).
- Legs mix: 16 Nov-13 Dec reb O 33, ast O 25, stl U 19, blk U 5.5, others; 14-27 Dec reb O 52, ast O 33 : RECORD_OFF_LEGS (stl U, blk U, reb_ast U, fg3m O off on 14/15 Dec) did it.
- closing_line based "easier/harder" steps are contaminated by later line moves (CLV); use price bands instead.
12:12Z replay.py (site's own tickets_of + likeliest_first on the graded pool, since 16 Nov): AS POSTED 1,550 two/three-leg NBA tickets 33.2/37.3 -176.0u; replay of the 15 Dec rules 1,650 33.4/37.8 -201.4u (so the replay is faithful); tonight's rules (look on) 1,442 33.8/32.4 +56.2u (A +126.2, B -70.0; 26% of games short of six).
r2.py wider pool (look 1+ votes; steals/blocks/reb+ast unders and near-even legs in; points-family overs out; an over and an under may share a ticket) x 5 orderings: +75 to +147u, A +96..112, B -31..+35, kinds a game 4.7-6.0 against 3.7. W3 (likeliest + mix costs) chosen as the plain one: 1,626 tickets 36.0/33.3 +131.2 (A +104.8, B +26.4).
12:20Z r3.py -> out_r3.txt. W3 before 16 Nov (174 games, nothing posted then): 903 tickets 40.0/32.2 +233.0u against tonight's rules +95.7u.
Pieces (since 16 Nov, W3 = +131.2, A +104.8 B +26.4): without the look -30.3 (B -132); points-family overs in +100.0; without stl/blk unders +144.3 (A +128 B +16) = they neither help nor hurt; without reb+ast unders +63.0; without 3s overs +132.7 (same); one-play legs in +96.1; FD/DK only +79.5 on 1,285; 60% legs only +147.0 on 1,387 (fewer full games); two votes only +105.8.
Placebo: votes shuffled within day+market+side, 40 times: all -42 sd 54, best +52 (real +131: 3.2 sd). Order at random within the pool: A 122, B -17 (sd 34/36): the ORDER adds nothing measurable, the POOL does the work.
12:25Z repeat.py -> out_repeat.txt. Item 5 = LUCK. Report picks once a night 2,159: after 2+ straight losses at the same man/market/side 94 picks 63.8/67.3 -4.8% (se 8.0), all others -4.4%; every settled prop (12,548): after 2 losses 777 58.3/58.7 -0.4%, after 3: 219 -9.7% (se 6.2), after 4+: 82 +15.8% (se 9.8). Shuffled night order: any list real -1.1% vs -0.2% sd 1.8; report -4.8 vs -0.7 sd 5.6. Box scores: after 3 straight unders the next residual is -0.001 (reb), -0.024 (ast) of a sd. No rule.
12:30Z Built engine/nba/wider.py + two hooks in gameparlays (legs_for, from_report). r7.py replays through the module: 1,538 tickets 34.1/32.7 +43.5u (A +86.0, B -42.5), against r4's sketch +169: the difference is ONLY tie-breaks and parlays.relate's teammate rules => a single chooser's total is worth +-60-80u of luck. So r9.py: 30 random orders of each POOL through one chooser (luck out), per ticket at the legs' prices:
  no look, 15 Dec rules -9.9% (A +1.0 B -21.0); in force tonight -1.3% (A +8.6 B -9.8); points overs out +10.2% (A +20.5 B +1.1, n 1,153); over+under together +5.2% (A +13.1 B -2.0, n 1,296); steals U back +3.8% (n 1,454); reb+ast U back = module +1.9% (A +5.4 B -1.6, n 1,537); blocks U back too +4.1%; module's kinds without the look -5.7%.
  => the look and leaving points overs off are what pays; the extra kinds are level (variety for free), not extra money.
12:45Z COMMIT 1 wider.py (QB_NBA_WIDER, off). r12.py (live path incl. fallback): 1,634 tickets 35.1/33.0 +75.2 (A +97.4 B -22.2), 2-leg +61.4, 3-leg +13.8; after 10/15% cut -136.7; kinds 5.73/game, ≤2 kinds 1% of games (24% posted), twins 4% (48% posted), short 6%. Votes shuffled -37 sd 50, best +57. r10/r11/r13 paired random orders: module less tonight +6.5 (se 5.0; A +2.7 B +10.6); points overs off alone +7.6 (se 3.3; A +8.2 B +7.0); every added kind level (-2 to -6 +-3.5 against points-off alone).
12:33Z COMMIT 2 beb79508: legwords.py (item 6): the reason fits the bet; last games on every basketball card. 7 tests, 6 fail on old code. 84 basketball/report test files pass, and the NBA/parlay ones again with QB_NBA_WIDER=on.
Item 1 table (funnel.py -> out_funnel.txt), graded pool since 16 Nov at prices a leg may have; columns are what is LEFT after each rule:
    tonight tickets with an over and an under 21 of 1369
    wider 875 of 1634
                 in  our>=50  look  1play  recordoff  tonight  w:recordoff  w:ptsover  wider
    reb O      1681     1623   565    517        517      417          517        517    391
    pts O      1060      641   254    254        254      120          254          0     16
    ast O      1034     1018   519    519        519      444          519        519    420
    reb_ast U   673      597   499    499          0        0          499        499    321
    pra O       542      345   128    128        128       52          128          0      5
    stl U       537      533   340    340          0        0          340        340    302
    pts_reb O   534      313   122    122        122       45          122          0      7
    reb U       527      462   372    372        372      227          372        372    236
    pts_ast O   477      309   137    137        137       46          137          0      8
    ast U       440      406   304    304        304      195          304        304    228
    reb_ast O   263      239   173    173        173       99          173        173    108
    blk U       259      255   169    120          0        0          120        120    114
    fg3m O      247      245    66     26          0        0            0          0      0
    pts U       151      106    88     88         88       36           88         88     42
    fg3m U      141      140    90     90         90       63           90         90     79
    pts_reb U   139       82    68     68         68       20           68         68     28
    pra U       124       74    68     68         68       18           68         68     21
    stl O       123      123    34     34         34       33           34         34     32
    pts_ast U   115       84    71     71         71       23           71         71     32
    blk O        39       39    23     23         23       19           23         23     23
    all        9106     7634  4090   3953       2968     1857         3927       3286   2413
  Read: the look takes 7,634 -> 4,090; one-play 137; the 14/15 Dec record list takes 985 more, all unders on steals (340), reb+ast (499), blocks (120) and 26 threes overs; then only 21 of 1,369 tickets hold an over and an under (the script rule) and the unders left ride about half as often as the overs. Wider: 875 of 1,634 tickets hold both.
Item 4 VERDICT flat. spread.py: the four inputs that helped in both unseen seasons, together: deviance better by 0.00-0.09%; nothing to build. The look's chances at the usual lines are level (reb, ast, stl, blk, 3s within ~1 point, slopes .98-1.08) except points overs, said ~2 low (43.7 said, 46.4 happened in three seasons, 43.6/45.2 this one). skew.py: a bell-curve share of .4 gains +0.9 of 1000 (se .24) on 2025-26 and nothing this season (-0.09, se .35). skew2.py: it would back 226 more points overs, 48.7/53.8, -21.8u. Thrown away.
12:45Z big files deleted; done.
