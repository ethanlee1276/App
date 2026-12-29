"""Grade football props the night the game ends, off the box score
already on screen.

Ethan, Tuesday 2026-09-15: "I still see some edge bets not graded from
last nights nfl games." Monday's game had been final for hours.

WHY THEY WERE OPEN. A football prop grades from `player_game_logs`, and
the only writer of an NFL stat line was nflverse's weekly file — which
publishes overnight, the morning after — and for college the Monday
backfill (`ingest.ingest_cfb_player_history`). So every Sunday and
Monday prop sat open until the next morning at best, and Saturday's
college props until Monday, while the play-by-play page had every
player's final line twelve seconds after the whistle, off ESPN's game
summary, through parsers this project already trusts for the live
tracker (`livepicks._box_rows`).

WHAT THIS DOES. For every finished game a league still has an open prop
on, fetch that game's summary, run it through the same parsers, and
file the rows into `player_game_logs` under the keys the settler
already reads — the bet's season and week (NFL) or the schedule's
period (college) — so `ledger.settle_from_history` grades them on the
same pass. Nothing about the grading changes; only when the evidence
arrives.

PROVISIONAL, AND MARKED AS SUCH. The rows carry a ``-box`` suffix on
their game id. When the official file lands — nflverse's weekly stats,
the college backfill — the official rows for that game replace them:
this pass deletes the provisional rows the moment official ones exist
for the game and never fetches a game that has them. Two sources for
one game would hand the settler two rows per player, and its duplicate
rule voids a bet whose rows disagree — so there is never more than one
source per game on disk. A grade made off a box score that the official
file later corrects is re-graded by `ledger.resettle_mismatches`, the
pass built for exactly that.

GUARDS. Only games with a stored FINAL score (the finals ingest runs
first; a box score is never read for a game in play). Only games with
an open prop in that league. Only the last ten days. One feed failure
costs that game, not the pass.
"""

from __future__ import annotations

import datetime as _dt
import sqlite3 as _sqlite3

#: The mark on a provisional row's game id.
BOX_SUFFIX = "-box"
#: How far back a finished game may be to be worth a summary fetch.
LOOKBACK_DAYS = 10
#: EVERY PROP OPENS THE PASS, not a list of six (2026-10-13). Ethan:
#: "bets are taking way too long to settle … It should not take a day."
#: This read `market IN (pass_yds, pass_td, rush_yds, rec_yds, receptions,
#: anytime_td)` — the board as it stood on 2026-09-15 — so a week whose
#: open props were attempts, completions, carries, interceptions or any of
#: the five markets of 2026-10-10 never fetched a box score at all, and
#: those bets waited for the official file the next morning. A game market
#: grades from the score and a desk ticket or a fight from elsewhere
#: (`ledger.GRADED_ELSEWHERE`); everything else on the bet is a prop.


def _open_periods(lconn, league: str) -> dict:
    """``{(season, period): n}`` of open props, keyed the way the
    settler keys them: NFL by the week label's season and week, college
    by the bet's own date."""
    from .ledger import _NFL_WEEK_DATE, GAME_MARKETS, GRADED_ELSEWHERE
    gm = ",".join("?" * len(GAME_MARKETS))
    ge = ",".join("?" * len(GRADED_ELSEWHERE))
    out: dict = {}
    for r in lconn.execute(
            f"SELECT date, game_day FROM bets WHERE status='open' AND sport=? "
            f"AND market NOT IN ({gm}) AND COALESCE(category, '') NOT IN ({ge})",
            (league, *GAME_MARKETS, *GRADED_ELSEWHERE)):
        m = _NFL_WEEK_DATE.match(r["date"] or "")
        if league == "nfl" and m:
            key = (int(m.group(1)), f"{int(m.group(2)):03d}")
        else:
            key = (None, str(r["date"] or ""))
        out[key] = out.get(key, 0) + 1
    return out


def finished_games_with_open_props(lconn, hconn, league: str,
                                   today: _dt.date | None = None) -> list:
    """Games rows with a final score whose (season, period) still has an
    open prop in this league, inside the lookback."""
    today = today or _dt.date.today()
    floor = (today - _dt.timedelta(days=LOOKBACK_DAYS)).isoformat()
    wanted = _open_periods(lconn, league)
    if not wanted:
        return []
    if league != "nfl":
        # A COLLEGE GAME'S PERIOD IS ITS UTC DATE, and the bet's date is
        # the Eastern game day, so a Saturday-night kickoff is filed one
        # day later than the prop on it (Hawaii-UNLV, 2026-09-05 ET, is
        # the games row dated 09-06). Match a day either side.
        wide: dict = {}
        for (_s, day), n in wanted.items():
            try:
                d = _dt.date.fromisoformat(day)
            except ValueError:
                wide[(None, day)] = n
                continue
            for off in (-1, 0, 1):
                wide[(None, (d + _dt.timedelta(days=off)).isoformat())] = n
        wanted = wide
    out = []
    for g in hconn.execute(
            "SELECT season, period, game_id, home, away, date, extra FROM games "
            "WHERE sport=? AND home_score IS NOT NULL AND away_score IS NOT NULL "
            "ORDER BY COALESCE(date, period)", (league,)):
        # THE LOOKBACK, JUDGED ON WHATEVER DATE THE ROW CARRIES. This
        # read `COALESCE(date, '') >= floor` in SQL, and `games.date` is
        # NULL on every row the finals writer and the older ingests
        # filed — the whole college table on the droplet, and any NFL
        # week the finals scored without a date. Every such game was
        # silently outside the lookback, so the box score was never
        # fetched, no provisional row was ever written, and Sunday's
        # props waited for the official file the same-night settle exists
        # to beat (Ethan, 2026-09-14: 16 Sunday rows still open at 9pm
        # Monday, zero `-box` rows on disk). A dated row is judged on its
        # date; a college row's period IS its date; an NFL row with
        # neither is admitted on its week being open, which `wanted`
        # already requires.
        when = g["date"] or (str(g["period"]) if league != "nfl" else None)
        if when and str(when) < floor:
            continue
        key = ((int(g["season"]), str(g["period"])) if league == "nfl"
               else (None, str(g["period"])))
        if key in wanted:
            out.append(dict(g))
    if league != "nfl":
        # ONE COLLEGE GAME ONCE. The games table can hold one game under its
        # ESPN id and away@home, and a night game on two days; each row here
        # filed its own provisional copy of the same box score (Barkate's
        # Notre Dame game: three). The earliest row of a pair stands for it.
        seen, kept = {}, []
        for g in out:
            k = (str(g["home"]), str(g["away"]))
            days = set(_days_around(g["period"]))
            if any(k == sk and str(sp) in days for sk, sp in seen.items()):
                continue
            seen[k] = g["period"]
            kept.append(g)
        out = kept
    return out


def _official_ids(league: str, g: dict) -> list:
    period = str(g["period"])
    if league == "nfl":
        return [f"{g['home']}-{period}", f"{g['away']}-{period}"]
    return [str(g["game_id"])]


def _season_terms(league: str, g: dict) -> tuple:
    """``(sql, args)``: the seasons a game's rows are filed under, so a
    lookup of them is the table's primary key's (sport, season, period,
    game_id).

    EVERY SETTLE PASS WALKED EVERY STORED COLLEGE SEASON, ONCE A GAME
    (2026-11-08). The official-rows check asked for a game by sport, day and
    id, and no index on the history file starts (sport, period): the primary
    key puts the season second, and every other index the market. So each
    finished college game on an open prop's day read the sport's whole
    stored history, 39.3 of the box-score pull's 43.4 seconds at 20:52 on
    Saturday 7 November, every five minutes. The NFL's ids (a team and its
    week) repeat every season, so it asks for the game's own, as it always
    did; any other league's id is its game's alone, and a season label can
    sit a year either side of the game's (a January bowl), so those three.
    A game row with no season asks as before."""
    if league == "nfl":
        return " AND season=?", [int(g["season"])]
    try:
        s = int(g["season"])
    except (KeyError, TypeError, ValueError):
        return "", []
    return " AND season IN (?, ?, ?)", [s - 1, s, s + 1]


def _days_around(period: str) -> list:
    """A college game's period and a day either side: the schedule files a
    night game under its Eastern day and the results mirror under its UTC
    one (Hawaii-UNLV, 09-05 and 09-06), so its rows can sit on either."""
    try:
        d = _dt.date.fromisoformat(str(period)[:10])
    except ValueError:
        return [str(period)]
    return [(d + _dt.timedelta(days=k)).isoformat() for k in (-1, 0, 1)]


def _college_game_terms(g: dict) -> tuple:
    """``(sql, args)`` for a college game's rows by its two teams over its
    days, whatever id each writer keyed them under."""
    days = _days_around(g["period"])
    pair = [str(g["home"]), str(g["away"])]
    return ((f" AND period IN ({','.join('?' * len(days))}) AND team IN (?,?) AND opponent IN (?,?)"),
            [*days, *pair, *pair])


def _by_teams(league: str, g: dict) -> bool:
    """A college game whose two teams are known is found by them; a caller
    that passes only an id is answered as before."""
    return league != "nfl" and bool(g.get("home")) and bool(g.get("away"))


def has_official_rows(hconn, league: str, g: dict) -> bool:
    if _by_teams(league, g):
        # COLLEGE'S OFFICIAL ROWS CARRY ESPN'S NUMBER (Ethan's catch-up run,
        # 2026-11-14: Cooper Barkate's Miami games each filed as
        # "401858249" beside "MIA@CLEM-box" and "401858249-box", all kept).
        # The play file keys a game by ESPN's id; the schedule rows this
        # settle walks are keyed away@home, so asking for the official rows
        # by the schedule's own id found none, and no provisional college
        # row was ever purged. The game is found by its two teams over its
        # days instead, under any id that is not a provisional one.
        terms, targs = _season_terms(league, g)
        gt, gargs = _college_game_terms(g)
        if hconn.execute(
                f"SELECT 1 FROM player_game_logs WHERE sport=?{terms}{gt} "
                f"AND game_id NOT LIKE '%{BOX_SUFFIX}' LIMIT 1",
                (league, *targs, *gargs)).fetchone() is not None:
            return True
        # …AND BY THE GAME'S ESPN NUMBER, WHATEVER CODE EACH WRITER GAVE A SCHOOL (step AJP, 30 November 2026).
        # Air Force at New Mexico on 27 November: the play file filed Air Force as "AF", the schedule and its box
        # copy as "AFA", so the two teams never met here, nothing was purged, and the heartbeat's college census
        # counted the game twice ("his school under another code", 107 rows). Both writers key the game by the
        # same number: "401864546" and "401864546-box". One school must still be in common (New Mexico there), so
        # a schedule row carrying another game's number never settles this one.
        nt, nargs = _number_terms(league, g)
        pair = [str(g["home"]), str(g["away"])]
        return bool(nt) and hconn.execute(
            f"SELECT 1 FROM player_game_logs WHERE sport=?{terms}{nt} AND (team IN (?,?) OR opponent IN (?,?)) "
            f"LIMIT 1", (league, *targs, *nargs, *pair, *pair)).fetchone() is not None
    ids = _official_ids(league, g)
    marks = ",".join("?" * len(ids))
    terms, targs = _season_terms(league, g)
    q = (f"SELECT 1 FROM player_game_logs WHERE sport=?{terms} AND period=? "
         f"AND game_id IN ({marks})")
    args: list = [league, *targs, str(g["period"]), *ids]
    return hconn.execute(q + " LIMIT 1", args).fetchone() is not None


def purge_provisional(hconn, league: str, g: dict) -> int:
    """Remove a game's provisional rows once its official ones are filed.
    They were written under the game's own season (`cfb_rows`, `nfl_rows`),
    so the same lookup as `has_official_rows` finds every one — for college,
    by the two teams over the game's days, every provisional id at once."""
    terms, targs = _season_terms(league, g)
    if _by_teams(league, g):
        gt, gargs = _college_game_terms(g)
        cur = hconn.execute(
            f"DELETE FROM player_game_logs WHERE sport=?{terms}{gt} "
            f"AND game_id LIKE '%{BOX_SUFFIX}'", (league, *targs, *gargs))
        n = cur.rowcount or 0
        # …and every copy under the game's ESPN number, whatever codes it carries (step AJP).
        nt, nargs = _number_terms(league, g, BOX_SUFFIX)
        if nt:
            cur = hconn.execute(f"DELETE FROM player_game_logs WHERE sport=?{terms}{nt}", (league, *targs, *nargs))
            n += cur.rowcount or 0
        return n
    ids = [i + BOX_SUFFIX for i in _official_ids(league, g)]
    marks = ",".join("?" * len(ids))
    cur = hconn.execute(
        f"DELETE FROM player_game_logs WHERE sport=?{terms} AND period=? "
        f"AND game_id IN ({marks})", (league, *targs, str(g["period"]), *ids))
    return cur.rowcount or 0


#: THE LEAGUES THAT GRADE ON THE BOX SCORE (2026-11-14). Ethan, answering
#: RUN_NEXT 00e — "grade college on ESPN's box score, the one the books settle
#: on?" — "1. yes". His cleanup run (engine/cfbdedupe) found 4,406 box copies
#: in 2026 that differed from the play file's row, some of them above it
#: (A'Marion Peterson: 5 carries in the box, 4 in the play file), which no
#: mid-game copy can be: the two sources count differently. So a final box
#: score's numbers are kept (`keep_box_values`, the history file's
#: ``box_values``), the play file's rows for the same game take them when it
#: lands (`apply_box_values`), and again after every play-file backfill
#: (engine/ingest.ingest_cfb_player_history), so a re-pull never puts the play
#: file's number back and a bet graded on the box score stands. A box row the
#: play file has no row for (another spelling of the name) leaves the play
#: file's alone. The NFL keeps grading on nflverse's file.
BOX_GRADES = ("cfb",)


#: THE RE-APPLY LEAVES ITS NOTE IN THE HISTORY FILE (29 December 2026). Every kept number was to be put back once a
#: day, and the day it was last done was kept in this module's memory; every settle pass is a process of its own, so
#: the note was always empty and all of it ran every pass, every five minutes. In the heartbeat of 28 December that
#: was 43.8 of the college box-score pull's 48.4 seconds, with 4.4 more listing the provisional games: nothing to put
#: back, and the history file's write lock held throughout. The note is now an `ingest_log` row of this kind, written
#: after the work and in its transaction. It holds what the work was made from (`_box_state`), so a pass where none of
#: that moved does nothing, and one where a row, a kept number or this code moved does it again at once.
REAPPLY_KIND = "box_reapply"


def _box_state(hconn, league: str) -> dict | None:
    """What putting a box-graded league's kept numbers in place is made from, as it stands: this code, the league's
    count of game-log changes (`logcache.generations`), and its kept numbers (how many, and their highest rowid, which
    every INSERT OR REPLACE raises). ``top`` is the logs' highest rowid, for `_carry_box_note`. None when the changes
    cannot be counted (a history file without the triggers): the caller then does the work, as it always did."""
    from . import logcache
    gens = logcache.generations(hconn, league, None)
    if gens is None:
        return None
    kept = hconn.execute("SELECT COUNT(*), MAX(rowid) FROM box_values WHERE sport=?", (league,)).fetchone()
    top = hconn.execute("SELECT MAX(rowid) FROM player_game_logs").fetchone()[0]
    return {"code": logcache.code_hash(__file__), "epoch": gens[0], "gens": {str(s): n for s, n in gens[1]},
            "kept": [int(kept[0] or 0), int(kept[1] or 0)], "top": int(top or 0)}


def _box_note(hconn, league: str) -> dict:
    """The league's note (REAPPLY_KIND), {} when there is none or it cannot be read."""
    import json as _json
    row = hconn.execute("SELECT detail FROM ingest_log WHERE sport=? AND kind=? ORDER BY id DESC LIMIT 1",
                        (league, REAPPLY_KIND)).fetchone()
    try:
        got = _json.loads(row[0]) if row else {}
    except (TypeError, ValueError):
        got = {}
    return got if isinstance(got, dict) else {}


def _keep_box_note(hconn, league: str, day: str, applied: int) -> None:
    """Every provisional game with official rows is settled and every kept number is in place, as of now: note what
    that was made from. One note a league; it commits, with the work it speaks for."""
    import json as _json
    from . import db as _db
    state = _box_state(hconn, league)
    if state is None:
        return
    hconn.execute("DELETE FROM ingest_log WHERE sport=? AND kind=?", (league, REAPPLY_KIND))
    _db.log_ingest(hconn, league, REAPPLY_KIND, _json.dumps({**state, "day": day}, sort_keys=True), applied)


#: What the note must match for the kept numbers to be where it left them, the logs' changes apart.
_BOX_KEYS = ("code", "epoch", "kept")


def _box_in_place(hconn, league: str, day: str) -> bool:
    """Has nothing the note speaks for moved since? A pass about an earlier day than the note's looks further back
    than it did (LOOKBACK_DAYS), so it does the work."""
    was = _box_note(hconn, league)
    if not was or str(was.get("day") or "9999") > day:
        return False
    now = _box_state(hconn, league)
    return now is not None and was.get("gens") == now["gens"] and all(was.get(k) == now[k] for k in _BOX_KEYS)


def _carry_box_note(hconn, league: str, day: str) -> bool:
    """The box copies this pass has just filed, counted into the note, when they are all that moved since it.

    THE NIGHT'S OWN BOX SCORES DO NOT WAKE THE RE-APPLY. On a college Saturday nearly every pass files a finished
    game's rows, and each would have had the next pass put the whole season's numbers back again. Those rows end in
    BOX_SUFFIX, no kept number is ever written onto one (`apply_box_values`), and a pass that filed a game beside its
    official rows does not ask for this. A row filed goes in above every rowid there was and counts one change, so when the changes since
    the note are exactly the league's rows above its ``top``, and every one of them is a copy, nothing else moved; a
    row taken away, changed in place or written twice makes the two counts differ, and the next pass does the work."""
    ours = not hconn.in_transaction
    if ours:
        hconn.execute("BEGIN IMMEDIATE")                       # nobody writes between the count and the note
    try:
        was, now = _box_note(hconn, league), _box_state(hconn, league)
        same = bool(was) and now is not None and all(was.get(k) == now[k] for k in _BOX_KEYS)
        if same:
            before = was.get("gens") or {}
            moved = sum(n - int(before.get(s) or 0) for s, n in now["gens"].items())
            filed, copies = hconn.execute(
                f"SELECT COUNT(*), COALESCE(SUM(game_id LIKE '%{BOX_SUFFIX}'), 0) FROM player_game_logs "
                f"WHERE rowid > ? AND +sport=?", (int(was.get("top") or 0), league)).fetchone()
            same = moved == filed == copies
        if same and moved:
            _keep_box_note(hconn, league, day, 0)
    finally:
        if ours and hconn.in_transaction:
            hconn.rollback()                                   # nothing was written
    return same


def keep_box_values(hconn, league: str, g: dict) -> int:
    """Keep the box score's numbers for a box-graded league's game (BOX_GRADES)
    off its provisional rows on file. Returns the numbers kept."""
    if league not in BOX_GRADES or not _by_teams(league, g):
        return 0
    terms, targs = _season_terms(league, g)
    gt, gargs = _college_game_terms(g)
    rows = hconn.execute(
        f"SELECT season, period, player, team, market, value FROM player_game_logs "
        f"WHERE sport=?{terms}{gt} AND game_id LIKE '%{BOX_SUFFIX}' AND value IS NOT NULL",
        (league, *targs, *gargs)).fetchall()
    hconn.executemany(
        "INSERT OR REPLACE INTO box_values (sport, season, period, home, away, player, team, market, value) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        [(league, int(r[0]), str(r[1]), str(g["home"]), str(g["away"]), r[2], r[3], r[4], float(r[5]))
         for r in rows])
    return len(rows)


def apply_box_values(hconn, league: str, g: dict | None = None, seasons=None) -> dict:
    """The play file's rows take the kept box-score numbers (BOX_GRADES): one
    game's (``g``) or every kept game of ``seasons``. ``{"applied": rows
    changed, "unmatched": box numbers with no play-file row to take them}``."""
    out = {"applied": 0, "unmatched": 0}
    if league not in BOX_GRADES:
        return out
    q = "SELECT season, period, home, away, player, team, market, value FROM box_values WHERE sport=?"
    args: list = [league]
    if g is not None:
        days = _days_around(g["period"])
        q += f" AND home=? AND away=? AND period IN ({','.join('?' * len(days))})"
        args += [str(g["home"]), str(g["away"]), *days]
    elif seasons:
        q += f" AND season IN ({','.join('?' * len(list(seasons)))})"
        args += [int(x) for x in seasons]
    for season, period, home, away, player, team, market, value in hconn.execute(q, args).fetchall():
        game = {"season": season, "period": period, "home": home, "away": away}
        terms, targs = _season_terms(league, game)
        days = _days_around(period)
        # By the row's own key (idx_logs_lookup: sport, market, player,
        # season, period), never a scan of the day's games.
        where = (f"sport=? AND market=? AND player=?{terms} AND period IN ({','.join('?' * len(days))}) "
                 f"AND team=? AND opponent IN (?,?) AND game_id NOT LIKE '%{BOX_SUFFIX}'")
        wargs = [league, market, player, *targs, *days, team, home, away]
        cur = hconn.execute(f"UPDATE player_game_logs SET value=? WHERE {where} AND "
                            f"(value IS NULL OR value != ?)", (float(value), *wargs, float(value)))
        if cur.rowcount:
            out["applied"] += cur.rowcount
        elif hconn.execute(f"SELECT 1 FROM player_game_logs WHERE {where} LIMIT 1", wargs).fetchone() is None:
            placed = _place_box_value(hconn, league, terms, targs, days, home, away, player, team, market, value)
            if placed:
                out["applied"] += placed
            else:
                out["unmatched"] += 1
    return out


def _place_box_value(hconn, league: str, terms: str, targs: list, days: list, home, away,
                     player, team, market, value) -> int:
    """A box-score number with no play-file row on its player's side.

    WHAT THE BOX SAID IS NOT DROPPED (2026-11-16). The provisional rows are
    purged once a game's official ones land, and the box's numbers survive
    only through the play file's rows they are written onto: one for the
    same player ON THE SAME SIDE. Jeremiah Smith's line against NU on the
    14th (11 catches, 117 yards, a touchdown) had none: the play file holds
    him for that game under NU, with nothing caught. While Ohio State's
    play-file rows sat under ESPN's number the purge never ran; once they
    were re-keyed to OSU (step TT) it did, and the box line went with the
    copies, from his log and his season's totals.

    Now his row filed under the other side of the same game, his name and
    the market, takes the box's number and the box's side: a college game is
    graded on the box score (RUN_NEXT 00e). Where the play file has no row of
    his name in the game at all, nothing is written, as before: that is
    likelier another spelling of a name it holds than a missing player, and
    a row under each would be two players. Returns the rows changed."""
    other = str(away) if str(team) == str(home) else str(home)
    is_home = 1 if str(team) == str(home) else 0
    marks = ",".join("?" * len(days))
    cur = hconn.execute(
        f"UPDATE player_game_logs SET value=?, team=?, opponent=?, home=? "
        f"WHERE sport=? AND market=? AND player=?{terms} AND period IN ({marks}) "
        f"AND team=? AND opponent=? AND game_id NOT LIKE '%{BOX_SUFFIX}'",
        (float(value), str(team), other, is_home, league, market, player, *targs, *days, other, str(team)))
    return cur.rowcount or 0


def provisional_games(hconn, league: str, today: _dt.date | None = None) -> list:
    """Every game inside the lookback with provisional rows still on file,
    as games rows ({season, period, home, away}) — open props or not."""
    today = today or _dt.date.today()
    floor = (today - _dt.timedelta(days=LOOKBACK_DAYS)).isoformat()
    seasons = sorted({today.year - 1, today.year, today.year + 1})
    marks = ",".join("?" * len(seasons))
    seen: dict = {}
    out = []
    for r in hconn.execute(
            f"SELECT DISTINCT season, period, team, opponent, home, game_id FROM player_game_logs "
            f"WHERE sport=? AND season IN ({marks}) AND period >= ? AND game_id LIKE '%{BOX_SUFFIX}'",
            (league, *seasons, floor)).fetchall():
        home, away = (r[2], r[3]) if r[4] else (r[3], r[2])
        k = (str(r[1]), str(home), str(away))
        if not home or not away:
            continue
        if k in seen:
            # Its provisional ids too, so the game is found by its ESPN number as well as its teams (step AJP).
            if str(r[5]) not in seen[k]["box_ids"]:
                seen[k]["box_ids"].append(str(r[5]))
            continue
        seen[k] = {"season": r[0], "period": str(r[1]), "home": str(home), "away": str(away),
                   "box_ids": [str(r[5])]}
        out.append(seen[k])
    return out


def settle_box_copies(hconn, league: str, today: _dt.date | None = None) -> dict:
    """Every recent game of a box-graded league (BOX_GRADES) whose official rows are on file, settled
    (`settle_provisional`): its box numbers kept and placed on the official rows, its provisional rows gone.
    Fetches nothing and does not commit. ``{"purged", "kept", "applied", "unmatched"}``.

    THE NIGHT THE PLAY FILE LANDS, OPEN PROPS OR NOT (step AJP, 30 November 2026). The settle pass runs this only
    while the league has an open prop on a recent day (maintenance's box-score pull), and a college game's props
    settle the night it ends, off its box score: in a week with no college game, a game's box copy stayed beside the
    play file's rows until the next college prop opened. The nightly chores now run it too, right after the play
    file is pulled (maintenance.run_cfb_box_copies)."""
    out = {"purged": 0, "kept": 0, "applied": 0, "unmatched": 0}
    if league not in BOX_GRADES:
        return out
    for g in provisional_games(hconn, league, today=today):
        if has_official_rows(hconn, league, g):
            got = settle_provisional(hconn, league, g)
            for k in out:
                out[k] += got[k]
    return out


def settle_provisional(hconn, league: str, g: dict) -> dict:
    """A game whose official rows have landed: a box-graded league keeps its
    box score's numbers and the official rows take them; then its provisional
    rows go. ``{"purged", "kept", "applied", "unmatched"}``."""
    kept = keep_box_values(hconn, league, g)
    got = apply_box_values(hconn, league, _official_codes(hconn, league, g)) if kept \
        else {"applied": 0, "unmatched": 0}
    return {"purged": purge_provisional(hconn, league, g), "kept": kept, **got}


def _espn_ids(league: str, g: dict) -> list:
    """The ESPN numbers a college game's rows can sit under: its provisional rows' ids without their mark
    (`provisional_games`), and the schedule row's own (`_event_id`). The play file keys a game by that number and
    the box copy by the number and the mark, whatever code either gave a school (step AJP). [] for the NFL, whose
    ids are a team and its week."""
    if league == "nfl":
        return []
    ids = {str(x)[:-len(BOX_SUFFIX)] for x in g.get("box_ids") or () if str(x).endswith(BOX_SUFFIX)}
    eid = _event_id(league, g, {})
    if eid:
        ids.add(eid)
    return sorted(i for i in ids if i.isdigit())


def _number_terms(league: str, g: dict, suffix: str = "") -> tuple:
    """``(sql, args)`` for a college game's rows under its ESPN number over its days (step AJP): the play file's
    with ``suffix`` "", its box copy's with BOX_SUFFIX. By the primary key (sport, season, period, game_id), as
    every lookup here is (`_season_terms`). ``("", [])`` when the game has no number."""
    ids = [i + suffix for i in _espn_ids(league, g)]
    if not ids:
        return "", []
    days = _days_around(g["period"])
    return (f" AND period IN ({','.join('?' * len(days))}) AND game_id IN ({','.join('?' * len(ids))})",
            [*days, *ids])


def _official_codes(hconn, league: str, g: dict) -> dict:
    """``g`` in its official rows' codes, with the game's kept box numbers moved onto them (step AJP).

    A box number reaches the play file's row of the same player only where the two agree on his school's code, so
    a game whose play file and schedule spell one school two ways ("AF" and "AFA") kept its box numbers and applied
    none. Read off the official rows under the game's ESPN number: where exactly one code differs on each side,
    that school's kept numbers take the official code (box_values) and ``g`` comes back in it. Anything else, or no
    official rows by the number, returns ``g`` as it is."""
    nt, nargs = _number_terms(league, g)
    if not nt or not _by_teams(league, g):
        return g
    terms, targs = _season_terms(league, g)
    # +team: off the club index, which walks every college row (ledger._nfl_week_files).
    codes = {str(c) for row in hconn.execute(
        f"SELECT DISTINCT +team, opponent FROM player_game_logs WHERE sport=?{terms}{nt}",
        (league, *targs, *nargs)).fetchall() for c in row if c}
    box = {str(g["home"]), str(g["away"])}
    only_box, only_official = box - codes, codes - box
    if len(only_box) != 1 or len(only_official) != 1:
        return g
    old, new = next(iter(only_box)), next(iter(only_official))
    to = lambda t: new if str(t) == old else str(t)                       # noqa: E731
    days = _days_around(g["period"])
    hconn.execute(
        f"UPDATE OR REPLACE box_values SET home=?, away=?, team=CASE WHEN team=? THEN ? ELSE team END "
        f"WHERE sport=? AND home=? AND away=? AND period IN ({','.join('?' * len(days))})",
        (to(g["home"]), to(g["away"]), old, new, league, str(g["home"]), str(g["away"]), *days))
    return {**g, "home": to(g["home"]), "away": to(g["away"])}


#: THE MARKETS THE SHARED PARSER DOES NOT WRITE (2026-10-13). The box
#: parser (`nflpreseason.parse_boxscore`) was built for the offence and the
#: preseason scan: yards, catches, carries, touchdowns, the quarterback's
#: line. Seven board markets had no same-night row and waited for the
#: official file — rush attempts (stored as `carries`), the two yardage
#: sums of 2026-10-10, a kicker's points and field goals, a defender's
#: tackles, and a quarterback's anytime touchdown when he never carried or
#: caught the ball. They are derived here, in settlement only, so the
#: preseason table the shared parser feeds is untouched.
#:
#: THE RULE FOR A SUM: a player in any of the three offensive blocks
#: played, and a block he is missing from is a zero in it — ESPN lists a
#: rusher for every carry and a receiver for every catch, so absence from
#: the rushing block IS zero rushing yards. A player in none of them is not
#: written: he may have sat, and that is `ledger._absent_player_verdict`'s
#: question, answered off the official snap file.
OFFENCE_BLOCKS = ("pass_yds", "pass_td", "pass_att", "rush_yds", "carries",
                  "rec_yds", "receptions")
#: The yardage sums, exactly as `nflverse.STAT_SUMS` adds them up.
YARD_SUMS = {"pass_rush_yds": ("pass_yds", "rush_yds", "rec_yds"),
             "rush_rec_yds": ("rush_yds", "rec_yds")}


def _made(cell) -> float | None:
    """"2/3" → 2.0, the makes half of a made/attempted cell."""
    head = str(cell or "").split("/")[0].strip()
    try:
        return float(head)
    except ValueError:
        return None


def _tried(cell) -> float | None:
    """"2/3" → 3.0, the attempts half of a made/attempted cell."""
    parts = str(cell or "").split("/")
    return _num(parts[1]) if len(parts) == 2 else None


def _num(cell) -> float | None:
    try:
        return float(str(cell).strip())
    except (TypeError, ValueError):
        return None


#: A defender's box columns by ESPN's label, under the markets the weekly
#: file's rows use (engine/ingest.NFL_DEFENSE_MARKETS), so the night's line
#: and the morning's agree on every column the player page draws.
DEFENSIVE_LABELS = {"TOT": "tackles_ast", "SOLO": "tackles_solo", "SACKS": "def_sacks", "TFL": "def_tfl",
                    "PD": "def_pd", "QB HTS": "def_qb_hits", "TD": "def_td"}


def special_rows(payload: dict) -> list:
    """``[{player, team, position, market, value}]`` for the kicking,
    defensive and interceptions blocks: a kicker's field goals and extra
    points made and tried, the longest field goal made and the points (3 a
    field goal, 1 an extra point, the book's and nflverse's sum); a
    defender's tackles plus assists (ESPN's TOT, solo and assisted
    together) and the rest of the line (DEFENSIVE_LABELS), and the
    interceptions. A kicker's tries ride with the makes (2026-11-17): the
    makes alone put a night's field goals over no attempts, and the season's
    percentage read 100 until the morning file. Columns are read by label,
    never by position; a block whose labels are missing gives nothing
    rather than a wrong number."""
    from .sources.nflpreseason import _abbr
    out = []
    for side in ((payload or {}).get("boxscore") or {}).get("players") or []:
        team = _abbr(((side.get("team") or {}).get("abbreviation") or ""))
        for block in side.get("statistics") or []:
            kind = str(block.get("name") or "").lower()
            if kind not in ("kicking", "defensive", "interceptions"):
                continue
            cols = {str(x).upper(): i for i, x in enumerate(block.get("labels") or [])}
            for ath in block.get("athletes") or []:
                who = ath.get("athlete") or {}
                name = who.get("displayName") or who.get("shortName") or ""
                stats = ath.get("stats") or []
                if not name:
                    continue
                cell = lambda lab: stats[cols[lab]] if lab in cols and cols[lab] < len(stats) else None  # noqa: E731
                pos = "K" if kind == "kicking" else "DEF"
                got: dict = {}
                if kind == "kicking":
                    fg, xp = _made(cell("FG")), _made(cell("XP"))
                    pts = _num(cell("PTS"))
                    if pts is None and fg is not None and xp is not None:
                        pts = 3 * fg + xp
                    long_ = _num(cell("LONG"))
                    got = {"fg_made": fg, "fg_att": _tried(cell("FG")), "xp_made": xp,
                           "xp_att": _tried(cell("XP")), "kick_pts": pts,
                           # a long only off a make, as the weekly file stores it
                           "fg_long": long_ if fg and long_ else None}
                elif kind == "defensive":
                    got = {market: _num(cell(lab)) for lab, market in DEFENSIVE_LABELS.items()}
                else:
                    got = {"def_int": _num(cell("INT"))}
                out.extend({"player": name, "team": team, "position": pos, "market": m, "value": v}
                           for m, v in got.items() if v is not None)
    return out


def derived_rows(rows: list) -> list:
    """The board markets the shared parser leaves out, from its own rows:
    rush attempts, the yardage sums, and a zero anytime touchdown for a
    player who played and never carried or caught it. Never a second row
    for a market a player already has."""
    have = {(r["player"], r["market"]) for r in rows}
    by_player: dict = {}
    for r in rows:
        by_player.setdefault((r["player"], r["team"]), {})[r["market"]] = r
    out = []

    def add(seed, market, value):
        if (seed["player"], market) in have:
            return
        have.add((seed["player"], market))
        out.append({**seed, "market": market, "value": float(value)})

    for (_name, _team), mk in by_player.items():
        if not any(m in mk for m in OFFENCE_BLOCKS):
            continue
        seed = next(iter(mk.values()))
        if "carries" in mk:
            add(seed, "rush_att", mk["carries"]["value"])
        for market, parts in YARD_SUMS.items():
            add(seed, market, sum(mk[p]["value"] for p in parts if p in mk))
        add(seed, "anytime_td", 0.0)
    return out


def nfl_rows(payload: dict, g: dict) -> list:
    """The NFL summary → provisional log rows keyed like nflverse's."""
    from .sources.nflpreseason import parse_boxscore
    period = str(g["period"])
    try:
        week = int(period)
    except ValueError:
        week = None
    rows = parse_boxscore(payload, {"home": g["home"], "away": g["away"],
                                    "season": int(g["season"]), "week": week,
                                    "game_id": g["game_id"]})
    rows = rows + derived_rows(rows)
    for r in special_rows(payload):
        opp = g["away"] if r["team"] == g["home"] else g["home"]
        rows.append({**r, "opponent": opp, "home": 1 if r["team"] == g["home"] else 0})
    out = []
    for r in rows:
        if r["team"] not in (g["home"], g["away"]):
            continue
        out.append({"sport": "nfl", "season": int(g["season"]), "period": period,
                    "game_id": f"{r['team']}-{period}{BOX_SUFFIX}",
                    "player": r["player"], "team": r["team"],
                    "opponent": r["opponent"], "position": r.get("position", ""),
                    "home": r.get("home", 0), "market": r["market"],
                    "value": float(r["value"])})
    return out


def cfb_rows(payload: dict, g: dict) -> list:
    """The college summary → provisional rows keyed like the backfill's:
    the schedule's period and game id, team keys resolved the way the
    college board resolves them."""
    from .sources.cfbdata import parse_summary, _team_key
    keys: dict = {}
    for block in ((payload or {}).get("boxscore") or {}).get("players") or []:
        team = (block or {}).get("team") if isinstance(block, dict) else None
        if isinstance(team, dict):
            abbr = (team.get("abbreviation") or "").strip()
            if abbr:
                keys[abbr] = _team_key(team)
    sides = {g["home"], g["away"]}
    out = []
    for r in parse_summary(payload):
        team = keys.get(r["team"], r["team"])
        if team not in sides:
            continue
        opp = g["away"] if team == g["home"] else g["home"]
        for market, value in (r.get("stats") or {}).items():
            out.append({"sport": "cfb", "season": int(g["season"]),
                        "period": str(g["period"]),
                        "game_id": f"{g['game_id']}{BOX_SUFFIX}",
                        "player": r["player"], "team": team, "opponent": opp,
                        "position": r.get("position", ""),
                        "home": 1 if team == g["home"] else 0,
                        "market": market, "value": float(value)})
    return out


def _event_id(league: str, g: dict, ids: dict) -> str:
    """The ESPN event to fetch: the schedule's own id when it kept one,
    else the scoreboard's row for the pair."""
    import json as _json
    try:
        extra = _json.loads(g.get("extra") or "{}") or {}
    except (ValueError, TypeError):
        extra = {}
    eid = str(extra.get("espn_game_id") or "").strip()
    if not eid and league == "cfb" and str(g.get("game_id") or "").isdigit():
        eid = str(g["game_id"])
    return eid or str(ids.get((g["away"], g["home"])) or "")


#: A FINISHED GAME'S BOX SCORE, read again at most this often (2026-11-07).
#: The summary's cache lives four seconds (espnplays.LIVE_TTL, for the live
#: board), so every five-minute settle pass downloaded every finished game's
#: summary again for as long as a prop on it waited, often until the next
#: morning's official file: a college Saturday's finished games, every pass,
#: all evening, and twice as many of them once every conference's games
#: reached the board. A copy that says the game is over is kept half an
#: hour (late stat corrections still land within it, and the official file
#: replaces these rows anyway); a copy taken while it was being played is
#: never kept.
FINAL_SUMMARY_TTL_S = 1800


def summary_final(payload) -> bool:
    """Does an ESPN summary say its game is over?"""
    try:
        comp = (((payload or {}).get("header") or {}).get("competitions") or [{}])[0] or {}
        stype = (comp.get("status") or {}).get("type") or {}
    except (AttributeError, IndexError, TypeError):
        return False
    return bool(stype.get("completed")) or stype.get("state") == "post"


def _final_summary(fetch_summary, league: str, eid: str):
    """The game's summary, a copy that already says it is over taken for up
    to FINAL_SUMMARY_TTL_S, else a fresh one. A fetcher that takes no
    ``ttl`` is asked plainly."""
    try:
        payload = fetch_summary(league, eid, ttl=FINAL_SUMMARY_TTL_S)
    except TypeError:
        return fetch_summary(league, eid)
    if summary_final(payload):
        return payload
    return fetch_summary(league, eid, ttl=0)


def ingest_for_open(lconn, hconn, league: str, log=print,
                    fetch_rows=None, fetch_summary=None,
                    today: _dt.date | None = None) -> dict:
    """File provisional stat lines for every finished game this league
    has an open prop on. Returns ``{games, rows, purged, skipped}``, and
    ``unchanged``: the games whose rows were on file as they stand, which
    are not written again (`on_file`)."""
    from . import db as _db
    res: dict = {"games": 0, "rows": 0, "purged": 0, "skipped": []}
    # EVERY RECENT GAME WITH PROVISIONAL ROWS, OPEN PROPS OR NOT (2026-11-14).
    # The provisional rows went only from a game whose day still had an open
    # prop. A college game's props settle the same night off the box score,
    # and the play file lands days later, so its provisional rows stayed
    # beside the official ones: Ethan's cleanup removed 130,078 such rows.
    # And the box score's numbers are the ones college grades on (BOX_GRADES).
    box = {"kept": 0, "applied": 0, "unmatched": 0}
    day = (today or _dt.date.today()).isoformat()
    if league in BOX_GRADES and not _box_in_place(hconn, league, day):
        # Something moved. From here to the note nobody else writes the file (the work below takes this lock at its
        # first write anyway), so the note speaks for exactly what was read.
        ours = not hconn.in_transaction
        if ours:
            hconn.execute("BEGIN IMMEDIATE")
        try:
            got = settle_box_copies(hconn, league, today=today)
            res["purged"] += got["purged"]
            for k in box:
                box[k] += got[k]
            # EVERY KEPT BOX NUMBER AGAIN, WHENEVER A ROW MOVED (2026-11-16;
            # the note since 2026-12-29, REAPPLY_KIND). Until then only a
            # play-file backfill re-applied them, weekly in season, so a box
            # line lost between two backfills (Jeremiah Smith's 14 November,
            # step TT) stayed lost for a week. Idempotent: a number already
            # in place changes nothing. `apply_box_values` counts its own
            # unmatched lines; only what moved is said here.
            box["applied"] += apply_box_values(hconn, league)["applied"]
            _keep_box_note(hconn, league, day, box["applied"])
        except Exception:
            if ours:
                hconn.rollback()                 # never leave the file's one write lock behind (the caller says why)
            raise
        if any(box.values()):
            res["box_values"] = box
        hconn.commit()
        if res["purged"] or box["applied"]:
            from . import logcache
            logcache.forget(league)
    games = finished_games_with_open_props(lconn, hconn, league, today=today)
    if not games:
        return res
    need_ids = []
    for g in games:
        if has_official_rows(hconn, league, g):
            got = settle_provisional(hconn, league, g)
            res["purged"] += got["purged"]
            continue
        need_ids.append(g)
    # END THE PURGE'S TRANSACTION NOW, WHATEVER IT REMOVED (2026-11-03).
    # A DELETE takes the history file's write lock even when it matches
    # nothing, and this committed only when a row went. So once the
    # official file had replaced a game's provisional rows, every later
    # settle pass (one every five minutes while a prop on that game stayed
    # open) took the lock here and kept it: through the box-score fetches
    # below and the rest of the pass, minutes at a time, since nothing
    # after this commits the history connection. The college board, which
    # stores results as it builds, failed on "database is locked" behind
    # it from 07:56 that morning.
    hconn.commit()
    if res["purged"]:
        # A delete can free a rowid the next row takes back, so the kept
        # game-log reads of this league are dropped (engine/logcache.forget).
        from . import logcache
        logcache.forget(league)
    if not need_ids:
        return res
    ids: dict = {}
    if fetch_rows is None:
        from .sources.livescores import fetch_rows as _fr
        fetch_rows = lambda lg: _fr(lg, ttl=30)          # noqa: E731
    if fetch_summary is None:
        from .sources.espnplays import fetch_summary as _fs
        fetch_summary = _fs
    if any(not _event_id(league, g, {}) for g in need_ids):
        try:
            ids = {(r["away"], r["home"]): r["event_id"] for r in fetch_rows(league)}
        except Exception as exc:                          # noqa: BLE001
            res["skipped"].append(f"{league} scoreboard unreachable: {exc}")
    beside = False                                             # a copy filed next to its game's official rows
    for g in need_ids:
        eid = _event_id(league, g, ids)
        if not eid:
            res["skipped"].append(f"{league} {g['away']}@{g['home']}: no event id")
            continue
        try:
            payload = _final_summary(fetch_summary, league, eid)
            # NEVER A BOX SCORE TAKEN WHILE IT WAS PLAYED (2026-11-14). The
            # fresh read above can come back as the stale copy: on a network
            # failure `fetch.fetch_text` returns the cached file, and the live
            # board writes that same file (espn_{league}_live_{event}.json)
            # every few seconds while the game is on. Cooper Barkate's Notre
            # Dame game was filed from two such copies, 75 and 92 receiving
            # yards, against the play file's 144, and graded on them. A copy
            # that does not say its game is over is left for a later pass.
            if not summary_final(payload):
                res["skipped"].append(f"{league} {g['away']}@{g['home']}: the summary does not say the "
                                      "game is over yet — a box score read mid-game is never filed")
                continue
            # A COLLEGE COPY UNDER ITS ESPN NUMBER, WHATEVER THE ROW'S KEY (step
            # AHV, 26 November 2026). The nightly rekey (ingest.
            # remap_cfb_game_ids) renames a game's row from ESPN's number to
            # away@home, so a box score filed before it under "401864545-box"
            # was filed again after it under "UTEP@AFA-box": Adam Hrynciw's 20
            # November game, twice, on the heartbeat's count of the 25th. The
            # event read is the same game either way.
            rows = nfl_rows(payload, g) if league == "nfl" else cfb_rows(payload, {**dict(g), "game_id": eid})
        except Exception as exc:                          # noqa: BLE001
            res["skipped"].append(f"{league} {g['away']}@{g['home']}: {exc}")
            continue
        if not rows:
            res["skipped"].append(f"{league} {g['away']}@{g['home']}: summary "
                                  "carried no stat lines")
            continue
        # One row a key, the last, as the table keeps them (db.last_per_key):
        # a name on both sides of the game was two rows the check could never
        # find on file, so the game was written again every pass.
        rows = _db.last_per_key(rows)
        if on_file(hconn, rows):
            res["unchanged"] = res.get("unchanged", 0) + 1
            continue
        res["rows"] += _db.upsert_player_logs(hconn, rows)
        res["games"] += 1
        # ONE SCHOOL UNDER TWO CODES (29 December 2026, the same split as step AJP's: the play file's AF, the
        # schedule's AFA). The schedule's row carries no ESPN number, so the look at the top of this pass could not
        # see that the play file is in; the number is known here. The note must not say all is in place then: the
        # next pass takes the copy away and puts its numbers on the official row.
        beside = beside or has_official_rows(hconn, league, {**dict(g), "box_ids": [f"{eid}{BOX_SUFFIX}"]})
    hconn.commit()
    if res["games"] and not beside and league in BOX_GRADES:
        try:
            _carry_box_note(hconn, league, day)
        except _sqlite3.OperationalError as exc:
            res["skipped"].append(f"{league}: the box scores just filed not counted into the note ({exc}); the next "
                                  "pass puts every kept number back once more")
    return res


#: The columns a provisional row carries beyond its key (db.LOG_COLS).
_ROW_VALUES = ("team", "opponent", "position", "home", "value")


def _norm_row(r) -> tuple:
    def _num(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return v
    return (str(r["team"] or ""), str(r["opponent"] or ""), str(r["position"] or ""),
            _num(r["home"]), _num(r["value"]))


def on_file(hconn, rows: list) -> bool:
    """Is every one of these provisional rows already on file exactly as it
    stands? Then writing them again changes nothing.

    EVERY PASS REWROTE EVERY FINISHED GAME (2026-11-08). The settle pass,
    every five minutes, filed each finished game's box score again for as
    long as a prop on its day waited: about sixty college games on a
    Saturday, some 150 rows each, every one an INSERT OR REPLACE (a delete
    and an insert, every index touched) on the history file, holding its
    write lock, while the summaries had not changed in hours. That was 66 of
    the pass's 71 ingest seconds. One read of the game's rows answers it;
    a row that differs, or is missing, writes the game as before (a write
    never removed a row the summary no longer carries, so a row on file
    that is not among these changes nothing)."""
    if not rows:
        return False
    first = rows[0]
    ids = sorted({str(r["game_id"]) for r in rows})
    marks = ",".join("?" * len(ids))
    try:
        cur = hconn.execute(
            f"SELECT game_id, player, market, team, opponent, position, home, value "
            f"FROM player_game_logs WHERE sport=? AND season=? AND period=? "
            f"AND game_id IN ({marks})",
            (first["sport"], int(first["season"]), str(first["period"]), *ids))
        have = {(str(x[0]), x[1], x[2]): _norm_row({"team": x[3], "opponent": x[4],
                                                     "position": x[5], "home": x[6],
                                                     "value": x[7]})
                for x in cur.fetchall()}
    except Exception:                                      # noqa: BLE001
        return False
    for r in rows:
        if (r["sport"], int(r["season"]), str(r["period"])) != (
                first["sport"], int(first["season"]), str(first["period"])):
            return False
        if have.get((str(r["game_id"]), r["player"], r["market"])) != _norm_row(r):
            return False
    return True
