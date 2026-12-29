"""When each sport is actually played — so "2021-2026" means something.

Every board here except the NFL had at most one season of history, and
that is the thing quietly limiting the whole system: team ratings firm up
with games, a prop backtest can only replay games it has, calibration
needs hundreds of graded results, and the college football variance fit
refuses to run under 400 games. All of those are downstream of "how far
back does the database go".

The obstacle was never the model, it was the shape of the command. Asking
someone to remember that the WNBA runs May to October and the NBA runs
October to June and college football crosses New Year's Eve — six times,
once per season, per sport — is a chore nobody finishes. So the season
windows live here and `--seasons 2021-2026` expands into the right date
ranges by itself.

**A season is labelled by the year it STARTS.** The 2021 NBA season means
October 2021 through June 2022, and the 2021 college football season ends
in January 2022. That matches how both sports name themselves and how the
NFL data already in this database is keyed, so one convention covers all
of them.

The windows are deliberately a little wider than the schedule: an extra
week either side costs a handful of cached requests that find nothing, and
a window that is too narrow silently drops a playoff round.
"""

from __future__ import annotations

import datetime as _dt

# (start month, start day, end month, end day, ends_next_year)
SEASON_WINDOWS = {
    # Late March through the World Series in early November.
    "mlb": (3, 1, 11, 15, False),
    # Preseason mid-October through the Finals in late June.
    "nba": (10, 1, 6, 30, True),
    # May through the Finals in October. The one league that is live while
    # the NBA is dark.
    "wnba": (4, 25, 10, 31, False),
    # Week 0 in late August through the national championship in January: the 25th in 2027, the latest it has been, and a
    # window that shut on the 20th would never have stored it, or graded a bet on it (29 December 2026).
    "cfb": (8, 15, 1, 31, True),
    # Kickoff in early September through the Super Bowl in February. The
    # NFL ingest is week-driven rather than date-driven, so this window is
    # not used to walk days — it is here so anything asking "has this
    # season started" gets the same answer for every sport.
    "nfl": (9, 1, 2, 20, True),
    # Opening night through the Stanley Cup Final in June. THE SEASON CAN
    # OPEN IN SEPTEMBER (FINALS2, 2026-11-19): the 2026-27 season, 84 games a
    # club and 1,344 in all, opened on 29 September, and with October as the
    # boundary its first eight games were filed under 2025 — fifteen clubs a
    # game short of the league's table all season. September is this season's;
    # its preseason games are never stored (engine/sources/nhldata.KEEP_TYPES),
    # and each stored game takes the season its own league id names
    # (nhldata.season_of_game).
    "nhl": (9, 20, 6, 30, True),
    # MEN'S COLLEGE BASKETBALL (2026-11-13, Ethan: "we need to add college
    # basketball"). Opening night in the first week of November through the
    # national championship game in the first week of April. Exhibitions in
    # late October are left out (no box score of one is a player's form),
    # and the window runs to mid-April so a late title game is never cut.
    "cbb": (11, 1, 4, 15, True),
}

# Sports whose day-by-day ingest is worth warning about before it starts.
# A basketball season is ~1,200 games and each one costs a box-score
# request; six of them is an afternoon, not a coffee break. A college
# basketball season is about 6,300 Division I games, five times that.
HEAVY = {"nba", "wnba", "nhl", "cbb"}


def window(sport: str, season: int) -> tuple[str, str]:
    """(start, end) ISO dates for one season of one sport."""
    if sport not in SEASON_WINDOWS:
        raise ValueError(f"no season window defined for {sport!r}")
    sm, sd, em, ed, next_year = SEASON_WINDOWS[sport]
    start = _dt.date(season, sm, sd)
    end = _dt.date(season + (1 if next_year else 0), em, ed)
    return start.isoformat(), end.isoformat()


def finished(sport: str, season: int, today: str | None = None) -> bool:
    """Has this season been played to its end (its window's last day before
    ``today``)? A season still being played is not, however many games it
    holds; a sport without a window has nothing to wait for.

    For the box's own checks that judge a rule season by season (nbarules,
    nbarates): a season in progress is shown and never judged, because a
    few weeks of it is not the sample its bar was written for (2026-11-14,
    the NBA's rotation rules switched off on three and a half weeks)."""
    if sport not in SEASON_WINDOWS:
        return True
    end = window(sport, int(season))[1]
    return (today or _dt.date.today().isoformat()) > end


def season_of(sport: str, date: str) -> int:
    """The season an ISO date belongs to, labelled by the year it STARTED.

    An NBA game in March 2022 belongs to the 2021 season. Keying it to 2022
    would split every season in half in the games table and quietly halve
    every team's sample. Sports whose season lives inside one calendar year
    are just the year.
    """
    year, month = int(date[:4]), int(date[5:7])
    win = SEASON_WINDOWS.get(sport)
    if not win or not win[4]:
        return year
    return year if month >= win[0] else year - 1


def recent_seasons(sport: str, date: str, back: int = 1) -> list[int]:
    """The season containing ``date`` plus ``back`` earlier ones.

    For live projections that want a player's last N games: early in a
    season those games run back into the previous one, so one season is not
    enough — but six is a different player. This is the bound that keeps a
    "recent form" query reading recent rows.
    """
    s = season_of(sport, date)
    return [s - i for i in range(back + 1)]


def parse_seasons(spec: str) -> list[int]:
    """'2021-2026' or '2021,2023' or '2024' → [years].

    Accepts both because both are what people type, and getting it wrong
    should not cost an hour of downloading the wrong decade.
    """
    out: list[int] = []
    for part in str(spec or "").replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, _, b = part.partition("-")
            lo, hi = int(a), int(b)
            if hi < lo:
                lo, hi = hi, lo
            out += list(range(lo, hi + 1))
        else:
            out.append(int(part))
    return sorted(set(out))


def dates_for(sport: str, seasons: list[int],
              stop_at_today: bool = True) -> list[str]:
    """Every ISO date across these seasons, oldest first.

    Future dates are dropped by default: a season in progress has no
    results past today, and walking into next June would spend a thousand
    requests confirming that nothing has happened yet.
    """
    today = _dt.date.today()
    days: list[str] = []
    for season in seasons:
        start, end = window(sport, season)
        day = _dt.date.fromisoformat(start)
        last = _dt.date.fromisoformat(end)
        if stop_at_today and last > today:
            last = today
        while day <= last:
            days.append(day.isoformat())
            day += _dt.timedelta(days=1)
    return days


def describe(sport: str, seasons: list[int], days: int) -> str:
    """A one-line honest estimate, printed before the work starts."""
    if not seasons:
        return "no seasons selected"
    span = (f"{seasons[0]}" if len(seasons) == 1
            else f"{seasons[0]}-{seasons[-1]}")
    note = ""
    if sport in HEAVY:
        note = ("  This one is slow: a season is over a thousand games and "
                "each needs its own box score. Expect a long run, leave it "
                "going, and re-run it any time — days already stored are "
                "skipped.")
    elif sport == "mlb":
        note = ("  Roughly a few requests per day of the season; re-runs skip "
                "days already stored.")
    return f"{sport.upper()} seasons {span} — {days:,} date(s) to walk.{note}"


# ---- the NBA's two season labels (NBA readiness, 2026-09-24) -----------------
#: The history tables and the columns that, with `season`, make a row's key.
_KEYED = {"games": ("sport", "period", "game_id"),
          "player_game_logs": ("sport", "period", "game_id", "player", "market")}


def relabel(conn, sport: str = "nba", apply: bool = False) -> dict:
    """Rows whose `season` is not the season their date belongs to.

    WHY THIS EXISTS. The NBA's nightly ingest (sources/nbadata) labelled a
    game with its CALENDAR year while the ESPN backfill and every query use
    the year the season STARTED (`season_of`) — so a March game went in as
    "2027" beside a season filed as "2026", outside the board's
    `season IN recent_seasons(...)`, and where both ingests had run the
    same day was stored twice. The ingest is fixed going forward; this
    finds what it already wrote.

    ``apply=False`` only counts. ``apply=True`` moves each such row to its
    season — or, when a correctly labelled twin already holds that key,
    deletes it as the duplicate it is. Idempotent: a second run finds
    nothing. Returns ``{table: {"wrong": n, "duplicates": n}}``.
    """
    out = {}
    for table, cols in _KEYED.items():
        rows = conn.execute(
            f"SELECT rowid, season, {', '.join(cols)} FROM {table} WHERE sport=?",
            (sport,)).fetchall()
        wrong = dup = 0
        for r in rows:
            period = str(r["period"] or "")
            if len(period) < 10 or period[4] != "-":
                continue
            want = season_of(sport, period)
            if int(r["season"] or 0) == want:
                continue
            wrong += 1
            twin = conn.execute(
                f"SELECT 1 FROM {table} WHERE season=? AND "
                + " AND ".join(f"{c}=?" for c in cols),
                (want, *[r[c] for c in cols])).fetchone()
            if twin:
                dup += 1
            if not apply:
                continue
            if twin:
                conn.execute(f"DELETE FROM {table} WHERE rowid=?", (r["rowid"],))
            else:
                conn.execute(f"UPDATE {table} SET season=? WHERE rowid=?", (want, r["rowid"]))
        out[table] = {"wrong": wrong, "duplicates": dup}
    if apply:
        conn.commit()
        if out.get("player_game_logs", {}).get("wrong"):
            # An UPDATE keeps a row's rowid and a delete can free one, so
            # the kept game-log reads of this sport are dropped
            # (engine/logcache.forget).
            from . import logcache
            logcache.forget(sport)
    return out


def main(argv=None) -> int:
    """python3 -m engine.seasons relabel nba [--apply]"""
    import argparse
    ap = argparse.ArgumentParser(description="Season labels in the history database.")
    ap.add_argument("cmd", choices=["relabel"])
    ap.add_argument("sport", nargs="?", default="nba")
    ap.add_argument("--apply", action="store_true", help="fix them (otherwise only count)")
    a = ap.parse_args(argv)
    from . import db
    res = relabel(db.connect(), a.sport, apply=a.apply)
    for table, n in res.items():
        verb = "fixed" if a.apply else "to fix"
        print(f"  {table}: {n['wrong']} {verb} ({n['duplicates']} of them duplicates of a correctly labelled row)")
    if not a.apply and any(n["wrong"] for n in res.values()):
        print("  Nothing was changed. Re-run with --apply to fix them.")
    return 0


if __name__ == "__main__":                                # python3 -m engine.seasons
    raise SystemExit(main())
