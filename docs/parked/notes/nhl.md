# nhl builder log (29 Dec, start 15:00Z)
- Data: 5 seasons (2022-23..2026-27) box, goalie, shots, PP minutes from shift charts -> dl/g_YYYY.pkl (get.sh, prep.py); walk1.py -> dl/rows.pkl; fit1.py feature tests, 3 folds.
- Flat as projection inputs (3 seasons, each held out): 3-in-4 nights, games in 6, trip length, men out, opponent's penalties, goalie's back-to-back, goalie new, team attempts, empty-net points. Works: PP minutes (assists z 4.2/3.3/2.2, points 3.8/2.4/1.6, goals 2.2/1.4/1.2), shot quality (goals 3.6/1.7/3.4, points 3.6/2.4/2.7, assists 3.2/2.2/1.7), own b2b -7%, opp b2b +4%.
- votes1.py/rec1.py: fitted (2024-26 fit, 2026-27 never seen) + plain number, votes at the price, first and only version so far: report picks 2 votes n370 71.6/67.3 +24.3u (+4.5% to 8 Dec, +10.4% after); 1 vote n437 -12.5u; 0 votes n702 -10.7u (-6.5% then +2.9%). Most Likely 2 votes n1281 68.1/65.3 +55.2u (+3.4, +9.3); 0 votes n2214 64.0/66.6 -83.5u (-3.3,-4.9). Goal scorers: no use (2 votes worse).
- fitted goal chance is honest 5% to 43% on 2026-27 (6/6 15/15 25/24 34/34 43/43 said/hit).
- rec2.py: beside the price AND the site's own chance, the fitted number earns weight in both halves on 8,785 settled hockey prop bets (z 2.1, 3.2; all 3.7); the site's own chance earns z 0.3; plain adds nothing beside fitted. Placebo (1000 shuffles same day/market/side): 2-vote units as good in 0.6% report, 0.0% likely, 0.9% every.
  by fitted chance minus need, every prop: below -2.5pts early 1632 -72.7u, late 1193 -102.5u; -2.5..0 early -32.4 late -28.1; above 0 early 2417 +73.5u, late 1384 +26.1u.
- Saves (saves1.py): fitted saves number reads honestly (56/48.. 78/73 a bit high at 20.5) but separates nothing on 398 settled saves (z 0.5, site z -0.8). FLAT; look says nothing on saves.
- Ablation (abl.py): PP points + shot quality off the box's own nhl_shots table does as well as shift-chart PP minutes: every prop z 1.3/4.0, below -2.5pts -62/-117u, above 0 +39/+40u; box score alone weaker (0.9/2.9; -48/-90; +24/+1).
- Shipped module engine/nhl/secondlook.py (fit2.py writes its constants; tables.py walks it as the box would, last season + this one; rec3/rec4/rec5 replay). RULE: refuse where fitted chance is >2.5 pts under need.
  report picks refused n517 64.4/67.8 -25.0u (-7.5% then -2.7%), kept n994 +25.5u (-0.4, +6.6); placebo .088.
  Most Likely refused n1721 63.3/66.5 -81.3u (-2.3, -11.0), kept n3233 +42.2u; placebo .0015
  every prop priced refused n2646 60.6/63.7 -137.5u (-1.9, -9.9), kept n6166 +15.0u; fitted>=need n4113 +112.4u (+2.4,+3.4). placebo .004, day-clustered z -2.8
  tickets: twos with 2 refused legs n76 35.5% -24% both halves; threes no separation (one refused leg +15%).
  Most Likely with the 28 Dec fair-price rule: dear & refused n1416 -85.1u (-3.2,-12.1); dear & kept by look n1401 +5.1u (-0.7,+3.2); fair n2137 +41.1u. => let the look free the dear ones it backs.

## Goal scorers (item 2), 29 Dec
- Look v price v ours on 1,090 priced scorers: log loss look .622/.580, ours .6255/.5808, price .6205/.579: price best. Weights all: price 2.00 z2.9, ours -1.23 z-1.7, look .49 z1.0.
- Pairs: posted 440 11.1% -19% | 364 12.1% -19%; likeliest by look -25/-7; best value by look -32/-31; likeliest by price -26/-10; team-mates only -16/-6 (521, se 12); opposite only -39/-20; every pair -28/-33. Nothing beats posted by its error: FLAT. Longer leg +250 or more: 81 pairs 4 hit.
- Long shots at +400+: 99, 6.1 v 13.4 needed, -49.2u at 1u (-49.7% se 20.4), all from 7 Dec on so one half only. The 102 men got minutes (14.6 v 14.7) and shots (1.38 v 1.45) as said, scored .088 v .177 (shot quality .181): part luck.
- Built QB_NHL_LONG_PRICE (off).

## Season stakes (item 3), 29 Dec: 4 full seasons (2022-23..2025-26)
- who is certain in/out by points (proof, no ties), minutes vs a line fitted on the other seasons: last game first men (F 17.5+, D 21+) .953/.958 on clubs in, .935/.950 out; fourth line 1.147 / 1.091; 2-3 left first men .973/.987, D low 1.128; from 4 left 0.98-1.03 = flat. Held-out sq err of minutes last 3 games: 6.65>6.45, 6.59>6.71, 6.51>5.96, 6.69>6.02 (3 of 4 seasons).
- SITS (played one of last 3): first men on clubs in: last game 29.0% of 317 (15,26,33,39 by season), 2-3 left 13.7% of 511, 4-6 7.0%, 7-10 4.5; out 4.0-6.8; race 3.4-4.8; far 3.4 (36,471).
- First goalie starts (one with 11+ of last 20): race rested 66%; second night 35%; in, last game 42% (36), 2-3 66%.
- Per-minute rates move nowhere. Holiday break first night back 6.23 goals (56 games, se .28) v 5.99: flat. After 7+ days 5.59 (49, se .33) flat. 3 in 4 nights 2.91 for 3.07 ag; trip 4th+ 2.81/3.19 v 2.91/3.12 flat. Traded men March: .96 of minutes (195).

## Goalies and power play (items 4, 5)
- start1.py, 10,132 club-nights: man with most of last ten starts takes 56.1%; b2b after he started 9.5%, the other 80.6% (1,110); rested 6/7/8/9 of ten 58/70/72/73%; naming the other man on those nights lifts the right name 56.1 -> 63.9%.
- 28 Dec live board: 11 of 14 "confirmed" goalies were source "probable".
- pp1.py, 6,009 club-nights: results last 20 games name 77.3% of the real first five (76/77/77/80), last 3 games' shift ice 82.7%.
- Two seasons walk in 3.0 s here. All builder commits: 7b3d6add..0ccc2345.
