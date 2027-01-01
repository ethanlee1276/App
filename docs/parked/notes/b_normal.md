# b_normal: "A normal night" then "The year, honestly" (30 December 2026)
Worktree S/b_normal, branch local/b-normal. Started 00:46Z. Read COMMON5, BUILD_NEW, JUDGED, the four inventors' notes, judge/range.py, halves.py, year.py, facts.py.
00:57Z engine half committed (1f45280c): nightrange.py, parlayledger.fill_nights, ledger.report_calendar night. bench.py + prof2.py: 0.06 s added on 7,000 graded parlays / 20,002 legs (+300 open). control_engine.sh: 5 controls fail as they should. record.json for pictures: mkrecord.py -> record.json (real live file of 29 Dec + night from day files / results.db; 36 of 42 held on that rebuild because 13 Dec... see numbers).

## 01:10Z  Record page committed
- record.js/record.css: last night's sentence + 14-night strip, opened day's sentence + What sank it / What carried it.
- Controls: control_page.py + cases_record.json, all 8 fail as they should.
- Fixed on the way: class `.rn` was the matchup chart's (test_a_rooms_styles_are_its_own), now `.rn-card`; a void leg could be listed as carrying.
- Browser halves: use pwenv python (system python has no playwright). test_no_two_words_share_a_pixel's browser half needs web/data/record.json, not in this tree (not mine).
- Next: Parlays line (bestparlays.js), SITE_GUIDE sentence, then the year card (switch OFF).

## 30 December, second builder (from 01:50Z), item 4 "The year, honestly"
- 02:05Z: committed the day-by-day "needed" of the report picks (engine/ledger.report_calendar, All bets only: be_sum, be_n). Reason: the card's first line would have lost its "Needed" about 2 days into January.
- The card is written in web/js/record.js (end of file, YEAR_CARD = false) and web/css/record.css (.ry-*), test tests/test_the_year_is_told_with_its_losses.py (10 tests, 17 broken versions caught). Not committed yet at this line: next is the look at 320/390/669/desk and the proof that the page is the same with the switch off.
- Tools: shoty.py = shot.py with --year (switch on), --bets FILE (made-up My Bets), --pic FILE (the shared picture). mkcases_year.py + cases_year*.json, cases_need.json = the controls.
- data/record.json and data13/record.json now also carry be_sum/be_n a day, rebuilt from rr/results.db picks (65.83% over 5,164).
- 02:19Z f8f538fd: the card is committed, switched off (const YEAR_CARD = false in web/js/record.js). renderRecord hands both calendars over (`year`), because the keys the shell leaves out may be read there only. 18 broken versions fail, the browser half passes (320, 1280 on; 390 off).
- 02:27Z 13121bd4: line 2 says "mistook" ("took a number" is a bet here), line 3 says "about 15%" (the fit; the games at 14.8 points alone say 18%).
- 02:28Z dfe1f209: the 69 picks left out are "from a league whose model is being rebuilt", the page's own words.
- 02:29Z 19021747: the two runs of nights are joined by "and" (a phone printed "28. 8 nights").
- Line 2's numbers: live29/record.json (2026-12-29T06:36:01: good 9,273, flat 9,915, bad 749) and live29i/record.json (2026-12-29T13:46:11: good 5,413, flat 6,245, bad 3,817), pooled.likely.process, both 22,279 settled. 4,462 picks have no verdict any more (no price of their own at the close).
- Off is off: #record-body of 720483ba and of f8f538fd at 2026-12-31T15:00Z, 770,268 characters each, the same but for the chart's random id (tmp/n1.html, tmp/o1.html).
- Pictures for the owner in pics/: year_card_p390_dark, year_card_desk_dark, year_card_own_bets_made_up_p390_light, year_shared_picture, year_top_of_page_p390_dark, night_before_nhl_p390_dark, night_normal_27dec_p390_dark, night_bad_28dec_p390_dark, night_good_13dec_p390_dark, night_opened_day_28dec_p390_dark (faces are made up by the picture tool).
- 02:30Z: 263 tests that read the Record page's files run in new/b_normal/on (git archive of 19021747 with the switch ON), result in on.log.
- 02:34Z: with the switch ON, 263 of 263 tests that read the Record page's files pass (copy of 19021747, on_names.txt, on.log; the copy is removed again). Turning the card on is one word: const YEAR_CARD = true in web/js/record.js.
- 02:36Z: finished. Branch local/b-normal at 19021747, tree clean, nothing of mine running. Left for the owner: the yes to the card, and a look at its words.
