"""A failure that reads as an ordinary empty result.

This repository keeps finding the same bug wearing different clothes.
The rankings section returned "" for a month. `lineledger.record`
returned 0 both when it threw and when there was nothing to write, and
two builds wrapped it in `except Exception: pass`. The Live tab could
not tell "nothing on" from "the feed failed". On 2026-09-15 the day's
top-pick writer raised NameError on every cycle for three commits and
printed a warning nobody read.

WHAT THEY SHARE is not the exception. It is that the VALUE RETURNED ON
FAILURE is a value the caller sees on ordinary quiet days: `{}`, `0`,
`""`, `(0, 0)`. So the broken state and the calm state are the same
state, and nothing downstream can tell them apart — least of all a
person glancing at a page.

THE FIX IS NEVER TO STOP SWALLOWING. Settling must not break because
CLV bookkeeping did; a board must not go dark because its telemetry
could not write. The fix is that the swallow SAYS SO, which costs one
line and turns an invisible outage into a visible one.

This file holds the two that a sweep of `engine/` on 2026-09-15 found
still silent. The sweep itself: every function whose whole body sits
under a bare `except Exception`, cross-referenced against whether any
test calls it.

Run directly: `python3 tests/test_silent_failures.py`
"""

import contextlib
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import coverage, db, ledger, linemoves            # noqa: E402


def _blow_up(*_a, **_k):
    raise RuntimeError("the source is gone")


def _say(fn):
    """Run `fn` with stdout captured. Returns (value, printed)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        value = fn()
    return value, buf.getvalue()


# ── CLV, the metric the Pick of the Day is judged on ────────────────

def test_a_dead_clv_source_says_so_instead_of_reading_as_no_data():
    """`_snapshot_closes` returns {} on failure, which is exactly what it
    returns before any snapshot has accrued. CLV is the verdict metric
    for the Pick of the Day (docs/PICK_OF_THE_DAY.md §7), so its source
    going dark is the last thing that should be inferred from silence."""
    orig = linemoves.stream_history
    linemoves.stream_history = _blow_up
    try:
        value, said = _say(ledger._snapshot_closes)
    finally:
        linemoves.stream_history = orig
    assert value == {}, "it must still return empty — settling cannot break"
    assert said.strip(), "the failure was silent"
    assert "RuntimeError" in said, said
    assert "CLV" in said, said


def test_the_clv_source_says_nothing_when_it_works():
    """A warning printed on the happy path is a warning people learn to
    scroll past, which is how the next real one gets missed."""
    orig = linemoves.stream_history
    linemoves.stream_history = lambda *a, **k: iter(())
    try:
        _value, said = _say(ledger._snapshot_closes)
    finally:
        linemoves.stream_history = orig
    assert not said.strip(), f"it complained on a clean run: {said!r}"


def test_settling_still_survives_a_dead_clv_source():
    """THE TRADE-OFF THIS KEEPS. The swallow is correct — the fix was
    never to remove it. If this starts raising, a corrupt history file
    stops every bet on the site from settling."""
    orig = linemoves.stream_history
    linemoves.stream_history = _blow_up
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            ledger._snapshot_closes()      # must not raise
    finally:
        linemoves.stream_history = orig


# ── coverage reporting ──────────────────────────────────────────────

def test_an_unreadable_coverage_query_is_not_reported_as_an_early_season():
    """(0, 0) is a real and common state — no settled props yet. A broken
    query returning it would look like April rather than like a bug, and
    the coverage report would keep saying the reassuring thing."""
    orig = ledger.connect
    ledger.connect = _blow_up
    try:
        value, said = _say(lambda: coverage._settled_props_with_close("nfl"))
    finally:
        ledger.connect = orig
    assert value == (0, 0), "it must still return a pair"
    assert "nfl" in said and "RuntimeError" in said, said


def test_the_coverage_query_is_quiet_when_the_answer_is_honestly_zero():
    """A sport with nothing settled yet is not a failure and must not
    print like one."""
    value, said = _say(lambda: coverage._settled_props_with_close("nfl"))
    assert isinstance(value, tuple) and len(value) == 2, value
    assert not said.strip(), f"it complained on a working query: {said!r}"


# ── the shape itself ────────────────────────────────────────────────

def test_no_new_whole_body_swallower_arrives_unnoticed():
    """THE SWEEP, KEPT. Every function in `engine/` whose whole body sits
    under a bare `except Exception` is a candidate for this bug. The ones
    below are the ones that have been looked at and judged — either they
    name their failure now, or the value they return on failure is not
    one a quiet day produces.

    A new name appearing here is not automatically wrong. It is a
    prompt: decide which of the two it is, then add it."""
    import ast
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    judged = {
        # gamereport._leg_rows (3 December, the picks are the parlays' legs): a failure falls back to the
        # board's picks and prints why; a quiet day returns its legs or [].
        "_leg_rows",
        # names its failure (this file holds them)
        "_snapshot_closes", "_settled_props_with_close",
        # THE PLAYOFF PICTURE (engine/pipeline._playoff_picture, 28 December 2026): a failed read prints its line in the
        # build log and leaves its error's name on the board's picture (``unread``); a quiet day's has every club in it.
        "_playoff_picture",
        # THE INACTIVES WATCH'S ONE READ (engine/inactiveswatch._get, step ACH): a failed read returns the
        # error's own name as its status ("URLError", "HTTP 404"), kept on the feed and published beside its
        # counts; a quiet read returns "ok", so the two never look alike.
        "_get",
        # THE AVAILABILITY PROBE'S ONE READ (engine/cfbavailprobe._get_as, decision 20): the same contract — a failed
        # read returns its error's name as its status ("HTTP 403", "URLError"), kept on the page's record in the
        # published file; a quiet read returns "ok".
        "_get_as",
        # THE REPORTS' SGPX SECTION (engine/gamereport._sgpx, step ACI): it returns nothing either way, and a
        # failure prints its own line in the build log ("the SGPX parlays not added to the reports"), the
        # reports kept as they were.
        "_sgpx",
        # THE PLAYERS' GAMES CLUB BY CLUB (engine/reunion.stints, step ACK): {} on a failure, as on a history with
        # no games, so a failure prints its own line in the build log; the report says nothing either way.
        "stints",
        # WHO STEPS UP (engine/stepup.report_blocks, step AEC): [] on a failure, as on a game with nobody out, so a
        # failure prints its own line in the build log ("who steps up not read"); the report keeps its injury lines.
        "report_blocks",
        # THE CARD'S OTHER TEAM (engine/gamereport._balance_card, step AEH): the card as built on a failure, so a
        # failure prints its own line in the build log ("card's other team not read") and the card loses no pick.
        "_balance_card",
        # A PLAYER'S SEAT BY OUR RECORD (engine/gamereport._record_seated, 15 December 2026): the card's own order on
        # a failure, as on a card where no seat moves, so a failure prints its own line in the build log ("the card's
        # record-backed seats not read") and the card seats every pick it would have on our chance alone.
        "_record_seated",
        # ITS SEATS ON THE BOX (engine/gamereport.record_seat_report, homecheck ``seats``): a line that says the seats
        # could not be read, which no board that reads produces.
        "record_seat_report",
        # A FORWARD TEST'S PASS FOR A BENCHED LEG (engine/gameparlays.forward_admitted, 15 December 2026): False on a
        # failure, as on a day no test has passed, so the bench holds (the safe side) and the failure prints its own
        # line ("a forward test's verdict could not be read for the parlay legs"), kept in FORWARD_ERROR.
        "forward_admitted",
        # HARSH WEATHER OVER A LEG (engine/gameparlays.harsh_over, 15 December 2026): None on a failure, as on a fair
        # day, so every leg rides as before (the build's own side) and the failure prints its own line ("a game's
        # weather could not be read for the parlay legs"), kept in WEATHER_ERROR.
        "harsh_over",
        # WHAT ONE GAME REALLY COSTS (engine/oddsbudget.event_bills, step AEM): {} on a failure, as on a day with no
        # game calls, so a failure prints its own line ("the odds bill was not read"); the heartbeat carries {}.
        "event_bills",
        # A COLLEGE GAME AT ITS BILL (engine/oddsbudget.measured_price, step AER): None on a failure, as on a week of
        # fewer than twenty calls, so the table price stands either way (the safe side); a failure prints its line.
        "measured_price",
        # A CHART'S NAME LIST READ AGAIN BEHIND THE ONE IN HAND (engine/db._folded_read_behind, step AGW): it returns
        # nothing either way and the list in hand answers meanwhile, so the first failure in a process prints its
        # own line in the service's log ("a chart's name list not read again behind the one in hand").
        "_folded_read_behind",
        # A ROSTER FILE READ AGAIN BEHIND THE PAGE (engine/rosterfile._read_behind, step AHF): it returns nothing either
        # way and the rosters in hand answer meanwhile, so the first failure in a process prints its own line in the
        # service's log ("a roster file not read again behind the page").
        "_read_behind",
        # THE EXPORT'S SAMPLER (engine/stacksample.Sampler._run, 2026-11-08),
        # caught by this sweep the day it was written: it returns None either
        # way, and a failure sets ``error``, which the settle pass puts on its
        # phases as export_parts_error beside the empty answer.
        "_run",
        # THE PARLAY LEGS' LEARNED CORRECTION ON FILE (engine/legfit.fits,
        # 2026-11-16): {} is also the quiet day before the first fit, so a
        # file it cannot read is printed once and kept in legfit.ERROR.
        "fits",
        # THE PARLAYS' CARRIED PICKS (engine/gameparlays.mark_unlisted, 2026-11-21),
        # caught by this sweep the hour it was written: a board it cannot read
        # marks no leg, which is also the quiet day with no pick carried, so the
        # failure prints once a process, is kept in UNLISTED_ERROR and rides the
        # build's counts (unlisted_error), which no quiet day does.
        "mark_unlisted",
        # WHY A PARLAY LEG'S NUMBER HAS NO BOOK (engine/gameparlays.leg_gap, 2026-11-21):
        # None is the leg a book quotes, so a failure returns {"why": "error"}, its
        # own count on the heartbeat (one_book_gaps), which no quoted leg reads as.
        "leg_gap",
        # THE BEST PARLAYS' RANKING (engine/gameparlays.rank_parlays, 2026-11-21),
        # caught by this sweep the hour it was written: empty lists are also the
        # quiet day with no parlays, so a failure prints once a process, is kept in
        # RANK_ERROR and rides the ranking itself (`error`), which the Best Parlays
        # page says out loud ("the ranking did not build") and no quiet day carries.
        "rank_parlays",
        # THE LOCK ON A GAME'S POSTED PARLAYS (engine/gameparlays.hold_posted, step
        # ABB, 2026-11-21), judged when step ABG's leg cap grew its guarded body
        # (2026-11-22): 0 is also a game with nothing posted, so a failure prints
        # "a game's posted parlays not held (<error>)" into the build's log, which
        # no quiet build does.
        "hold_posted",
        # A GAME'S TICKETS SET AS POSTED BEFORE ITS REPORT IS WRITTEN (engine/gameparlays.
        # as_posted, step ABH, 2026-11-22), caught by this sweep the hour it was written:
        # None either way, and the board's own pass after the reports (report_only,
        # post_late) still sets what it posts; a failure prints "a game's parlays not
        # set as posted before its report (<error>)" into the build's log, which no
        # quiet build does.
        "as_posted",
        # THE NBA'S PARLAYS FROM EVERY KIND THE BOX SCORES BACK (engine/nba/wider.choose_wider,
        # 29 December 2026): 0 is also a night with no second look or a game too thin, so a
        # failure prints "the NBA's wider parlays not chosen for <game> (<error>): posted as
        # without them", which no quiet build does; the game's own parlays stand either way.
        "choose_wider",
        # A REPORT'S PICKS ON THEIR POST TIME (engine/gamereport.picks_timeline, step ABQ,
        # 2026-11-22), caught by this sweep the hour it was written: on a fault the sections
        # stand as this build made them (the picks as before the step, never a blank report),
        # and it prints "the picks' post time not applied for <game> (<error>)" into the
        # build's log, which no quiet build does.
        "picks_timeline",
        # A PART OF A REPORT WRITTEN ONCE ITS PICKS HAVE POSTED (engine/gamereport._once_posted, 29 December 2026: how they
        # hold up in each kind of game, what we left off and why): the sections stand without it, as they do before the
        # picks post, so a failure prints "how its picks hold up not written for <game> (<error>)" (or "what its parlays
        # left off not written …") into the build's log, which no quiet build does.
        "_once_posted",
        # A STARTER'S NEWEST INJURY WORD (engine/qbscenario.attach_news, step ABS, 2026-11-22):
        # on a fault the scenarios stand without it (the report says his status, as on a day
        # ESPN files no blurb), and it prints "the starters' newest injury word not read
        # (<error>)" into the build's log, which no quiet build does.
        "attach_news",
        # A GAME'S REBUILD FROM ITS REPORT'S PICKS (engine/gamereport._parlays_from_picks,
        # 2026-11-19): None either way, but a failure prints, is kept on the game's
        # entry (rebuild_error) and the heartbeat counts it (threes_short_why), which
        # no quiet day does — a game left without its tickets says why.
        "_parlays_from_picks",
        # ONE VERDICT A PLAYER (engine/gamereport.one_verdict, 7 December 2026), caught by this sweep the hour it
        # was written: 0 is also a report whose sections already agree, so a failure prints "one verdict a player
        # not settled for <game> (<error>)" into the build's log, which no quiet build does; the report stands as
        # built before the step (its reads as written, never a blank one).
        "one_verdict",
        # prints "Pick of the Day lock not applied (<error>)" and returns
        # the card unchanged — the build's own choice, not a blank card
        # (the sweep caught it when its lookup grew a loop, 2026-09-29)
        "relock_potd",
        # already names the ACTUAL reason in its own return value
        "_week_day_for", "_reason", "_with_records", "_hypothesis_lab_block",
        # telemetry whose caller reports the miss (lineledger.record_note)
        "_write", "record", "log_decision", "log_spend", "series",
        "code_version", "_journal", "record_top_pick_claim", "top_pick_line",
        # THE SECURITY LOG (engine/seclog.event, audit E-5): a lost log line
        # must never cost the request it describes. It returns None either
        # way, so there is no value for a quiet day to be confused with.
        "event",
        # THE MAIL LOG (engine/mailer.note_send, 2026-11-05), caught by this
        # sweep the hour it was written. A lost line must never cost the
        # email; but a missing line reads on the owner's desk like a quiet
        # day, so the first failure in a process prints "mail log not
        # written (<error>)" to the service's log, which no quiet day does.
        "note_send",
        # A KEPT CHART REBUILT BEHIND ITS ANSWER (engine/charts._behind, step AFM, 2026-11-25), caught by this
        # sweep the hour it was written: None either way, and a failure leaves the kept chart answering, which
        # looks like a chart nothing changed in; so the first failure in a process prints "a chart not rebuilt
        # behind its kept answer (<error>)" into the service's log, which no quiet day does.
        "_behind",
        # THE KEPT GAME-LOG READS' NOTES (engine/logcache._note, 2026-11-09),
        # caught by this sweep the hour it was written, the shape of the mail
        # log: a lost note must never cost the read it describes, and the
        # first failure in a process prints "kept game-log read not noted
        # (<error>)" into the build's log, which no quiet build does.
        "_note",
        # THE PLAYER PAGES' RANK REBUILD (engine/playerpage._rebuild_ranks,
        # 2026-11-16), caught by this sweep the hour it was written: a failure
        # leaves the old table answering, which reads like a quiet night's
        # ranks, so the first failure in a process prints "player page ranks
        # not rebuilt ..." to the service's log, which no quiet night does.
        "_rebuild_ranks",
        # THE SEARCH'S NAME LISTS, REBUILT BEHIND THE ANSWER
        # (engine/statlogs._rebuild_names, 2026-11-16). A failure leaves the
        # old list answering, which reads like a quiet day's names, so the
        # first one in a process prints "the <league> name list was not
        # rebuilt (<error>)" to the service's log; a quiet day prints nothing.
        "_rebuild_names",
        # THE LOGS' COUNTS (engine/logcache.generations, 2026-11-09), caught
        # by this sweep when it learned to check its triggers. Its failure is
        # None, which sends the caller to the row count: a slower key, never a
        # wrong one, and the read's note on the heartbeat then shows `rows`
        # where a counted read shows `gens`, so the fallback is never silent.
        "generations",
        # THE SITE'S OWN ERROR RECORD (engine/bugscan.record_server,
        # 2026-11-05), caught by this sweep the hour it was written, the
        # same shape as the mail log: a lost line must never cost the
        # request it describes, and the first failure in a process prints
        # "server error record not written (<error>)" to the service's log.
        "record_server",
        # THE JOURNAL'S DROP DIARY (ledger._insert_bet, audit A2-5): the
        # INSERT itself runs outside the guard and raises as it always did;
        # only the note about a refused re-quote is swallowed, and the
        # cursor it returns is the insert's own either way.
        "_insert_bet",
        # THE TOUCHDOWN TEAM-TOTAL FIT (engine/deepfit, 2026-10-04): its
        # failure is a "⚠️ touchdown team-total fit skipped: <error>" log
        # line, which no quiet week prints.
        "refit_td_scale",
        # THE LIVE TAB'S TRACKER (engine/livepicks, 2026-10-04): a failure
        # is written onto the board as `live_picks_error` and returned as
        # "tracker error: …"; a lock is raised to its caller, which retries.
        "_attach_tracker_once",
        # THE SAME-BOOK CLOSE (ledger, 2026-10-04): on failure the bet keeps
        # the close it already had, and the run prints "same-book close
        # skipped, older close kept: <error>" once.
        "_same_book_close",
        # THE ONE-CLUB BAR IN FORCE (engine/gameparlays.side_bar, 2026-11-16),
        # caught by this sweep the hour it was written. Its failure is the
        # defaults, which a quiet day before the first fit also gives, so a
        # missing file alone is quiet and any other failure prints "the
        # one-club bar's fit could not be read (<error>)" once a process and
        # sets SIDE_BAR_ERROR, which the build log's line says beside the bar.
        "side_bar",
        # THE LINK WEIGHT IN FORCE (engine/gameparlays.link_weight, 2026-11-19,
        # PARLAYWIN1), judged the same way: its failure is LINK_WEIGHT_DEFAULT,
        # which a quiet day before the first fit also gives, so a missing file
        # is quiet and any other failure prints "the parlay legs' link weight
        # could not be read (<error>)" once a process and sets LINK_ERROR, which
        # each board's parlay counts carry beside the weight.
        "link_weight",
        # A FAR PULL COUNTED (engine/oddsbudget.mark_far_pull, 2026-11-19,
        # EARLYPROPS1): it returns nothing either way, and a failure to write
        # the count prints "the far pull not counted (<error>)"; the cost of
        # one is a third far pull that day, which the pacer still meters.
        "mark_far_pull",
        # network/IO wrappers whose empty return IS the documented answer
        "_post", "_get_json", "settle_open",
        # THE STAKING BREAKER, added 2026-09-19 and caught by this sweep
        # on the day it was written. It returns "run" when it cannot read
        # the journal, which IS a value a quiet day produces — so it
        # carries `readable: False` and a `why` naming the error, and
        # every caller that prints it says the check could not run. The
        # choice not to fail closed is argued on `live_verdict` itself:
        # stopping the bets Ethan asked for because a query threw is a
        # surprise they did not agree to.
        "live_verdict",
        # ZENO'S RECORD, 2026-09-21, caught by this sweep the hour it was
        # written. Its empty block IS what a quiet day produces — no
        # tickets yet — so the failure block now carries `error` naming
        # the exception, the export prints a warning line, and both pages
        # draw "could not be read" rather than "nothing here yet". Never
        # fails the export: one person's tickets must not take the
        # model's record down with them.
        "block_or_empty",
        # ASK'S LOOKUPS, 2026-09-23, caught by this sweep the hour the
        # bettor's lookups landed. Its failure is `{"error": "the lookup
        # failed (<exception>)"}`, which no quiet day produces — a quiet
        # day answers `found: False` with a note — and the model is told
        # to pass an error on as one. A lookup must never fail the whole
        # question, so it does not raise.
        "run_tool",
        # THE ONE BOARD ON EVERY SPORT, 2026-09-26 (engine/likelyboard
        # .attach), caught by this sweep the hour it was written. Its
        # failure is the build-log line "one Most Likely board skipped:
        # <exception>", which no quiet day produces — a quiet day returns
        # the board's counts — and every build prints it. The page then
        # draws the older Most Likely shelves, which is the right fallback:
        # a board that fails must never take the picks down with it.
        "attach",
        # THE KALSHI TRADER'S `check` (engine/kalshitrade._cmd_check,
        # 2026-10-06): a quiet day prints "ok — connected; balance $…"
        # and returns 0; a failure prints "FAILED — <exception>" and
        # returns 2, so the two never read alike. It is the command that
        # proves the key before any money moves, and it must say why not.
        "_cmd_check",
        # THE HOMETOWN TABLE (engine/hometown.refresh, 2026-10-11), caught
        # by this sweep the hour it was written. Its failure returns {} and
        # logs "hometown: not rebuilt (<exception>)"; a quiet week returns
        # the built table with its counts, so the two never read alike. The
        # weekly replay calls it and must still replay when it fails — the
        # last saved table stays in place.
        "refresh",
        # THE GAME LINES' CLOSE (ledger._line_opens_ro, 2026-10-15), caught
        # by this sweep the hour it was written. Its None on failure IS what
        # a quiet day returns (no board has written its lines yet), so the
        # failure prints "game-line closes skipped, the board's lines
        # unreadable: <error>"; the quiet day prints nothing. The settle
        # must still grade every bet when it fails.
        "_line_opens_ro",
        # THE BUILD'S STAGE CLOCK (engine/stageclock.mark, 2026-10-17),
        # caught by this sweep the hour it was written. Nothing reads the
        # seconds it returns; its output is the printed line, and a failure
        # leaves that stage's line out, which reads as "it did not finish",
        # never as a quiet stage. A timer must never cost the build it times.
        "mark",
        # THE REPORTS' CHANGE LOG (engine/reportlog.update, 2026-10-20),
        # caught by this sweep the hour it was written. Its {} on failure IS
        # what a slate with no games returns, so the failure prints "what
        # changed not kept (<error>)"; a quiet slate prints nothing. A log
        # that cannot be kept must never cost the build its reports.
        "update",
        # THE PUBLIC BETTING PERCENTAGES (engine/splits.attach_to_board,
        # 2026-10-24), caught by this sweep the hour it was written. A
        # failure returns "Public betting unavailable (<error>)" and leaves
        # no key on the board; a quiet day says "off" (no key) or "N of M
        # game(s)". The three never read alike, and a feed must never cost
        # the build its board.
        "attach_to_board",
        # TONIGHT IN FANTASY POINTS (engine/fantasy_daily.build, 2026-10-27),
        # caught by this sweep the hour it was written. A failure returns
        # "Fantasy tonight (NBA) skipped: <error>"; a quiet night says "no
        # priced players" and a built one "N players, top …". The three
        # never read alike, and a side file must never cost the build its
        # board.
        "build",
        # THE WEEKLY JOBS' STATUS FILE (engine/maintenance._record_job,
        # 2026-11-03): a lost status line must never cost the reap it
        # describes, and it returns None either way, so there is no value
        # for a quiet day to be confused with. The reap's own journal lines
        # still print.
        "_record_job",
        # THE LONG SHOTS FACES (engine/boardfaces, 2026-11-04), caught by
        # this sweep the hour they were written. `fill`'s 0 is also what a
        # board whose rows all have faces answers, and `stored_faces`'s {}
        # what a sport with no stored photos answers, so each failure
        # prints its own "⚠️ Long Shots faces …" line naming the sport and
        # the error; a quiet board prints nothing
        # (tests/test_long_shots_wear_their_faces). A photo must never
        # cost the build its board.
        "fill", "stored_faces",
        # THE RECORD'S FACES (engine/boardfaces.record_faces, step AIT,
        # 28 November 2026), caught by this sweep the hour they were written.
        # Its 0 is also what a record whose rows all have faces answers, so a
        # failure prints "record faces skipped (<sport>, <error>)"; a quiet
        # record prints nothing (tests/test_the_record_wears_its_players_faces).
        # A photo must never cost a page its record.
        "record_faces",
        # EVERY BOARD'S FACES (engine/boardfaces.fill_all, 9 December 2026), caught by this sweep the hour it was
        # written. Its zeros are also what a board whose bets all have faces answers, so a failure prints "board
        # faces skipped (<sport>, <error>)"; a quiet board prints nothing
        # (tests/test_every_pick_and_leg_wears_its_face). A photo must never cost a board its publish.
        "fill_all",
        # H8 ON THE BOARD (engine/withinfirst.apply, 9 December 2026), caught by this sweep the hour it was written.
        # Its 0 is also what a board with no pick priced above our number answers, so a failure prints "H8 tiers not
        # applied (<error>)" and leaves the board as built (tests/test_h8_switches_itself_on_when_its_test_passes).
        "apply",
        # engine/maintenance: a held deep refit or Lab run that cannot be
        # started prints "⚠️  held weekly jobs not started: <error>" in the
        # chores' log; a day with nothing held prints nothing
        # (tests/test_the_deploy_waits_for_a_weekly_job). A weekly job must
        # never cost the chores their day.
        "launch_held",
        # COLLEGE BASKETBALL'S KEPT TEAM CARDS (engine/cbbteams.remember_cards,
        # 2026-11-13), caught by this sweep the day it was written. Its 0 is
        # also a night of schools already known, so a failure prints
        # "college basketball team cards not kept (<error>)" in the build's
        # log; a card that cannot be kept must never cost the board.
        "remember_cards",
        # THE POLYMARKET PROBE'S REQUESTS (engine/sources/polysports.probe,
        # 2026-11-13): a request that fails prints as its own line, status
        # "error" and the reason; the failure is the answer it was run to see.
        "_venue_answer",
        # THE COLLEGE BASKETBALL PROBE'S ROWS (engine/sources/cbbespn.probe,
        # 2026-11-13): a request that fails is a row of its own, status
        # "error" and the error's text, printed by `ingest.py cbb --probe` —
        # the failure is the answer, and no answered request looks like it.
        "_row",
        # THE REPORT'S ANGLES (engine/angles.for_game, 2026-11-14), caught by
        # this sweep the day they were written. Its [] is also a game with
        # nothing to say, so a failure prints "angles not read for AWAY@HOME
        # (<error>)" in the build's log; the angles found before it stand,
        # and a failure must never cost the report its other sections.
        "for_game",
        # THE REPORTS KEPT FROM BEFORE EACH START (engine/reportkeep.hold,
        # 2026-11-16), caught by this sweep the hour it was written. Its
        # (reports as built, 0) is also a slate with no game started yet, so
        # a failure prints "reports as written before the start not kept
        # (<error>)" in the build's log; a quiet slate prints nothing. A file
        # that cannot be kept must never cost the build its reports.
        "hold",
        # THE GRADED FINALS, KEPT FOR GOOD (engine/reportarchive.save,
        # 2026-11-16), caught by this sweep the hour it was written. Its 0 is
        # also a build with no graded final or nothing changed, so a failure
        # prints "finished reports not archived (<error>)" in the build's log;
        # a quiet build prints nothing. An archive that cannot be written
        # must never cost the build its board.
        "save",
        # HOW EACH KIND OF READ HAS DONE, SAID ON THE NEXT REPORT
        # (engine/reportrecord.stamp_track, 2026-11-16), caught by this sweep
        # the hour it was written. Its 0 is also a league with too few graded
        # reads to say, so a failure prints "the reads' record not said on the
        # reports (<error>)" in the build's log; a quiet league prints nothing.
        # A record that cannot be read must never cost the build its reports.
        "stamp_track",
    }

    def broad(h):
        return h.type is None or (isinstance(h.type, ast.Name)
                                  and h.type.id == "Exception")

    found = set()
    for dirpath, dirnames, files in os.walk(os.path.join(root, "engine")):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for f in files:
            if not f.endswith(".py"):
                continue
            try:
                tree = ast.parse(open(os.path.join(dirpath, f)).read())
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.FunctionDef):
                    continue
                for t in ast.walk(node):
                    if not isinstance(t, ast.Try) or not any(
                            broad(h) for h in t.handlers):
                        continue
                    span = t.end_lineno - t.lineno
                    fspan = (node.end_lineno - node.lineno) or 1
                    if span / fspan > 0.7 and fspan > 8:
                        found.add(node.name)
                    break
    assert len(found) > 5, f"the sweep stopped finding anything: {found}"
    assert not (found - judged), (
        f"new whole-body swallower(s): {sorted(found - judged)} — decide "
        f"whether the value returned on failure is one a QUIET DAY also "
        f"produces. If it is, make the failure say so and add the name here.")


# ── the pragma whose result was thrown away ─────────────────────────

def test_a_journal_mode_that_is_not_wal_is_said_out_loud():
    """`PRAGMA journal_mode=WAL` is a REQUEST, not a command: it returns
    the mode the database ended up in, and comes back "delete" — with no
    exception at all — when another connection holds the file. The old
    body ran it under a bare `except: pass` and ignored the row, so a box
    that never entered WAL was indistinguishable from one that did.

    It is the difference between a slow cycle and four builds a cycle
    dying on "database is locked", which is where the droplet was on
    2026-09-15."""
    assert db.journal_warning("delete"), "a rollback journal said nothing"
    assert "database is locked" in db.journal_warning("delete")
    assert "WAL" in db.journal_warning("delete")


def test_the_two_healthy_answers_stay_quiet():
    """A warning that fires on every connection is a warning nobody
    reads. `:memory:` reports "memory" and can never be WAL; that is not
    a fault and must not print."""
    assert db.journal_warning("wal") == ""
    assert db.journal_warning("WAL") == "", "the check is case-sensitive"
    assert db.journal_warning("memory") == ""


def test_tune_reports_the_mode_actually_in_force():
    """Behavioural, over both real shapes, so the reader of `tune` is not
    taking the pragma's word for it from a docstring."""
    import tempfile
    assert db.tune(db.connect(":memory:")) == "memory"
    path = os.path.join(tempfile.mkdtemp(), "x.db")
    assert db.tune(db.connect(path)) == "wal"


def test_a_bad_mode_prints_once_and_not_once_per_connection():
    """`connect()` is called from every build, every tool and every
    request path. The fix for an invisible outage must not be a visible
    flood."""
    conn = db.connect(":memory:")
    real, printed = conn.execute, []

    class _Rollback:
        """A connection that answers the pragma the way a locked file
        does: a row, no exception, the wrong mode."""
        def execute(self, sql, *a):
            if "journal_mode" in sql:
                class _Cur:
                    def fetchone(self_):
                        return ("delete",)
                return _Cur()
            return real(sql, *a)

    was = db._JOURNAL_WARNED
    try:
        db._JOURNAL_WARNED = False
        for _ in range(3):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                assert db.tune(_Rollback()) == "delete"
            printed.append(buf.getvalue())
    finally:
        db._JOURNAL_WARNED = was
    assert printed[0].strip(), "the first connection said nothing"
    assert printed[1] == "" and printed[2] == "", printed


if __name__ == "__main__":
    fails = ran = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); ran += 1; print(f"  ok  {name}")
            except AssertionError as exc:
                fails += 1; print(f"  FAIL {name}: {exc}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1; print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
