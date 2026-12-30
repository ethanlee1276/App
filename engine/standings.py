"""Standings: the league's own numbers, with our own count as the backup.

The page asks "what are the standings", and only the league can answer
that — so `from_feed` is the primary path and `compute` is the fallback.
Ethan, 2026-08-12: "This is not live or real data at all." He was looking
at MLB clubs carrying TIES (70-69-1, 66-68-4) in a sport that has none,
because a half-ingested season counted differently from the league and
nothing on the page said so.

`compute` still earns its place, and is what runs when a feed is
unreachable:

* **It cannot disagree with the rest of the site.** The team ratings, the
  settlement and the standings all read the same games, so a record on the
  standings page and a record in a matchup card are the same fact.
* **It is honest about partial data.** A season half-ingested shows the
  games it has and says how many, rather than presenting an incomplete
  table as the league's actual standings.
* **It works for every sport at once**, including the ones with no free
  standings feed.

Whichever path ran, the payload says which in `source`, and the page
prints it. A number that came from counting our rows must never wear the
authority of the league's own table.

Ties are handled per sport rather than generically: the NFL plays them and
counts them as half a win, MLB and basketball do not have them at all —
so in those sports an equal-score row is an unfinished or unscored game,
and is skipped rather than recorded as a tie nobody played. The sort is
the *display* order — division leaders and seeds — and it is deliberately
NOT presented as the league's official tiebreaker, which involves
head-to-head, common opponents and conference records that a
half-ingested season cannot reproduce. Saying "our order" is better than
quietly being wrong about theirs.
"""

from __future__ import annotations

import datetime as _dt
import json
from dataclasses import dataclass, field, asdict

from . import divisions
from .cfbteams import site_code
from .seasons import season_of

# Points/runs per game are worth showing; the label differs by sport and
# so does what a bettor reads it for.
SCORE_LABEL = {"nfl": "PF/PA", "cfb": "PF/PA",
               "nba": "PPG", "wnba": "PPG", "mlb": "R/RA", "nhl": "GF/GA", "cbb": "PPG"}

#: Leagues that actually play ties. Everywhere else an equal-score row is
#: a game that did not finish (suspended, postponed) or one whose score we
#: never got — counting it as a tie is how baseball ended up with 70-69-1.
TIES_EXIST = {"nfl", "cfb"}

#: Hockey has no ties but an overtime/shootout loss is its own column and
#: worth a point. The league's feed carries it; it rides in ``ties`` so the
#: win percentage below is hockey's points percentage exactly
#: ((2W + OTL) / 2GP = (W + OTL/2) / GP). Our own count (``compute``)
#: cannot tell an overtime loss from a regulation one and stays W-L.
OTL_SPORTS = {"nhl"}


@dataclass
class Record:
    team: str
    conference: str = ""
    division: str = ""
    wins: int = 0
    losses: int = 0
    ties: int = 0
    points_for: float = 0.0
    points_against: float = 0.0
    home_wins: int = 0
    home_losses: int = 0
    away_wins: int = 0
    away_losses: int = 0
    home_ties: int = 0                  # as `ties`: hockey's overtime losses
    away_ties: int = 0
    streak: int = 0                     # + wins, - losses
    #: Hockey's first tiebreaker after points: wins inside sixty minutes.
    #: Counted for a points league only (`_row` drops it elsewhere).
    reg_wins: int = 0
    last10: list = field(default_factory=list)   # newest last, "W"/"L"/"T"
    #: A feed's own last-ten record ("6-4"). Set only when the league
    #: publishes it; the ordered run above is ours and cannot be derived
    #: from a season total, so without either the page shows a dash rather
    #: than the 0-0 an empty list would otherwise render as.
    last10_text: str = ""
    results: list = field(default_factory=list)  # ordered W/L/T

    @property
    def games(self) -> int:
        return self.wins + self.losses + self.ties

    @property
    def pct(self) -> float:
        """Win percentage, counting a tie as half a win (NFL convention)."""
        n = self.games
        return round((self.wins + 0.5 * self.ties) / n, 4) if n else 0.0

    @property
    def diff(self) -> float:
        return round(self.points_for - self.points_against, 1)


#: Leagues whose games table can hold one game more than once: college
#: football's three writers (engine/cfbdedupe, each fixed where it writes; its
#: --apply removes the copies they left). A pair of schools never plays twice
#: in two days, so until it has run, one pair's rows a day or less apart are
#: one game. Live, 18 November 2026: Utah 19-0 and Ohio State 16-7 in
#: November, 1,122 games counted where about 700 were played.
COPIES = ("cfb",)


def _day(period):
    try:
        return _dt.date.fromisoformat(str(period)[:10])
    except (TypeError, ValueError):
        return None


#: …AND A GAME FILED UNDER A DATE OUTSIDE ITS OWN SEASON IS NO GAME OF IT (22 November 2026). Ohio State's
#: 14 November win over Northwestern sat a second time as 31 January 1993, in the 2026 season, where no copy
#: of it is a day away: its schedule listed twelve games and its player pages counted it. A college season
#: runs from its summer to the February after (the bowls); a row dated outside that is dropped. A row with
#: no date (a week number) or no season stays.
def _in_its_season(r) -> bool:
    d = _day(_get(r, "period"))
    try:
        season = int(_get(r, "season"))
    except (TypeError, ValueError):
        return True
    if d is None:
        return True
    return _dt.date(season, 7, 1) <= d <= _dt.date(season + 1, 2, 28)


def club(sport: str, team) -> str:
    """The one code a table keeps a team under: the league's own, and in college football the site's."""
    t = divisions.canonical(sport, team)
    return site_code(t) if sport == "cfb" else t


def _get(r, key):
    try:
        return r[key]
    except (IndexError, KeyError, TypeError):
        return None


def once(sport: str, rows, name=None) -> list:
    """``rows`` with a game filed more than once counted once, in a COPIES
    league (any other league's rows come back as they are). Each row reads
    by name: period, home, away and, when the query has it, game_id. The copy
    kept is never a provisional box copy ("-box"), then the schedule's
    away@home row, then the earliest (cfbdedupe's choices). ``name`` turns a
    stored team into its canonical code."""
    rows = list(rows)
    if sport not in COPIES:
        return rows
    rows = [r for r in rows if _in_its_season(r)]
    canon = name or (lambda t: club(sport, t))

    def gid(r):
        try:
            return str(r["game_id"] or "")
        except (IndexError, KeyError):
            return ""
    pairs: dict = {}
    for i, r in enumerate(rows):
        pairs.setdefault(frozenset((canon(r["home"]), canon(r["away"]))), []).append(i)
    keep = set()
    for idx in pairs.values():
        idx.sort(key=lambda i: str(rows[i]["period"] or ""))
        group, start = [], None
        for i in idx + [None]:
            d = _day(rows[i]["period"]) if i is not None else None
            if group and (i is None or d is None or start is None or (d - start).days > 1):
                keep.add(min(group, key=lambda j: (gid(rows[j]).endswith("-box"), "@" not in gid(rows[j]),
                                                   str(rows[j]["period"] or ""))))
                group = []
            if i is None:
                break
            if not group:
                start = d
            group.append(i)
    return _one_side_once([r for i, r in enumerate(rows) if i in keep], canon, gid)


def _one_side_once(rows: list, canon, gid) -> list:
    """…AND ONE GAME FILED UNDER TWO CODES FOR ONE SIDE (2026-11-18).
    Western Michigan at Buffalo on 3 October sat as "WMU@BUF" and
    "WMU@BUFF", the same 20-17: the pair above never met, and Western
    Michigan's page said 9-3 for 8-3 (Air Force sits as "AF" and "AFA",
    Albany as "ALB" and "UALB"). A football team plays once in two days, so
    two finals with the same team on the same side, a day or less apart and
    the same score, are one game; the copy kept is chosen as above. Rows
    without both scores are left as they are."""
    def score(r, k):
        try:
            v = r[k]
        except (IndexError, KeyError):
            return None
        try:
            return None if v is None or v == "" else float(v)
        except (TypeError, ValueError):
            return None

    rank = lambda j: (gid(rows[j]).endswith("-box"), "@" not in gid(rows[j]),   # noqa: E731
                      str(rows[j]["period"] or ""))
    drop: set = set()
    seen: dict = {}
    for i in sorted(range(len(rows)), key=lambda k: str(rows[k]["period"] or "")):
        d = _day(rows[i]["period"])
        hs, aw = score(rows[i], "home_score"), score(rows[i], "away_score")
        if d is None or hs is None or aw is None:
            continue
        for side in ("home", "away"):
            key = (side, canon(rows[i][side]), hs, aw)
            prev = seen.get(key)
            if prev and prev[0] not in drop and i not in drop and (d - prev[1]).days <= 1:
                drop.add(max(prev[0], i, key=rank))
            if i not in drop:
                seen[key] = (i, d)
    return [r for k, r in enumerate(rows) if k not in drop]


def _finished(conn, sport: str, seasons: list[int] | None):
    q = ("SELECT season, period, home, away, home_score, away_score, extra, game_id "
         "FROM games WHERE sport=? AND home_score IS NOT NULL "
         "AND away_score IS NOT NULL")
    args: list = [sport]
    if seasons:
        q += " AND season IN (%s)" % ",".join("?" * len(seasons))
        args += list(seasons)
    return once(sport, conn.execute(q + " ORDER BY period", args).fetchall())


#: How a hockey game ended (engine/sources/nhldata stores the API's
#: periodDescriptor.periodType as `ended_in`). A loss in either is the
#: NHL's third column — an overtime loss, worth one point — and not a loss.
PAST_REGULATION = ("OT", "SO")
#: The NHL API's game type for a playoff game. Hockey is not in
#: playoffs.POSTSEASON (its first playoff day moves every spring), so the
#: stored type is what keeps a Cup run out of the regular-season table.
NHL_PLAYOFF_TYPE = 3


def _hockey(r) -> tuple[int | None, str]:
    """(game type, how it ended) from a stored hockey row — (None, "")
    when the row carries neither, which counts it as a regulation game."""
    try:
        ex = json.loads(r["extra"] or "{}")
    except (TypeError, ValueError, IndexError, KeyError):
        return None, ""
    if not isinstance(ex, dict):
        return None, ""
    try:
        kind = int(ex.get("type")) if ex.get("type") is not None else None
    except (TypeError, ValueError):
        kind = None
    return kind, str(ex.get("ended_in") or "").upper()


def _regular(conn, sport: str, season: int):
    """The regular season's finished rows, each with whether it went past
    regulation — the one filter the table and every reader of its games
    share. No postseason (playoffs.POSTSEASON's dates or weeks), no
    hockey playoff game (its stored type) and no NBA Cup final (nbacup.FINALS:
    the league counts it in neither club's record)."""
    from .nbacup import FINALS
    from .playoffs import is_postseason
    cup = FINALS.get(int(season)) if sport == "nba" else None
    for r in _finished(conn, sport, [season]):
        if is_postseason(sport, season, r["period"]) or (cup and str(r["period"])[:10] == cup):
            continue
        kind, ended = _hockey(r) if sport in OTL_SPORTS else (None, "")
        if kind == NHL_PLAYOFF_TYPE:
            continue
        yield r, ended in PAST_REGULATION


def season_games(conn, sport: str, season: int) -> list[dict]:
    """The games the table counts, one dict each, names canonical: for a
    reader that needs who beat whom (a head-to-head tiebreaker), not only
    the totals. A row with equal scores in a sport without ties is left
    out, as the table leaves it out."""
    out = []
    for r, past in _regular(conn, sport, season):
        hs, as_ = float(r["home_score"]), float(r["away_score"])
        if hs == as_ and sport not in TIES_EXIST:
            continue
        out.append({"home": club(sport, r["home"]),
                    "away": club(sport, r["away"]),
                    "home_score": hs, "away_score": as_, "past_regulation": past})
    return out


def team_rows(table: dict):
    """Every team row of a standings payload, in table order.

    THE ONE READER OF THE SHAPE `_grouped` WRITES. The season simulation
    read `group["rows"]` from August to November 2026 while this module has
    always written `group["teams"]` — so every league's projection started
    each club at 0-0 and played out only the games left, and nothing
    failed, because an empty table is a valid table. A caller iterates
    this instead of the dict.
    """
    for group in (table or {}).get("groups") or []:
        yield from group.get("teams") or []


def compute(conn, sport: str, season: int | None = None,
            today: str | None = None, conferences: dict | None = None
            ) -> dict:
    """Standings for one season of one sport.

    ``conferences`` is an optional ``{team: conference}`` override, which
    is how college football gets its groups — 134 programs realigning
    every summer is not a static fact, so it rides in with the slate
    instead of living in a table that is wrong by September.
    """
    day = today or _dt.date.today().isoformat()
    season = season if season is not None else season_of(sport, day)
    # REGULAR SEASON ONLY. The games table holds postseason results too,
    # and counting them here is not a rounding error — it showed a 14-3
    # team as 17-4, gave nearly every club a one-game losing streak (the
    # last thing most teams do is lose a playoff game), and rewarded the
    # deepest run with the best "regular season" record. Standings and a
    # bracket are two different questions about the same rows.
    # Each row with whether it went past regulation, read once: an
    # overtime or shootout loss is the NHL's third column (the slot `ties`
    # holds for a points league, as `from_feed` fills it) — a point banked,
    # not a loss. Counted as a loss, a club's points came up short by every
    # one it took past regulation.
    rows = list(_regular(conn, sport, season))

    table: dict[str, Record] = {}

    def _rec(name: str) -> Record:
        key = club(sport, name)
        if key not in table:
            conf, div = divisions.group_of(sport, key)
            if conferences:
                conf = conferences.get(key) or conferences.get(name) or conf
            table[key] = Record(team=key, conference=conf, division=div)
        return table[key]

    skipped_unfinished = 0
    for r, past_regulation in rows:
        hs, as_ = float(r["home_score"]), float(r["away_score"])
        # In a sport with no ties, equal scores mean the row is not a
        # finished game — a suspension, a postponement, or a score we
        # never received. It is not half a result, so it is not counted:
        # letting it through inflated games played, moved every pct and
        # diff, and put a .504 club on top of a division.
        if hs == as_ and sport not in TIES_EXIST:
            skipped_unfinished += 1
            continue
        home, away = _rec(r["home"]), _rec(r["away"])
        for me, _opp, mine, theirs, at_home in (
                (home, away, hs, as_, True), (away, home, as_, hs, False)):
            me.points_for += mine
            me.points_against += theirs
            if mine > theirs:
                me.wins += 1
                me.home_wins += at_home
                me.away_wins += (not at_home)
                me.reg_wins += not past_regulation
                outcome = "W"
            elif mine < theirs and past_regulation:
                me.ties += 1
                me.home_ties += at_home
                me.away_ties += (not at_home)
                outcome = "T"
            elif mine < theirs:
                me.losses += 1
                me.home_losses += at_home
                me.away_losses += (not at_home)
                outcome = "L"
            else:
                me.ties += 1
                me.home_ties += at_home
                me.away_ties += (not at_home)
                outcome = "T"
            me.results.append(outcome)

    for rec in table.values():
        rec.last10 = rec.results[-10:]
        # A streak is the current run only, and a tie ENDS one rather than
        # extending it — "W4" through a tie would be a claim about form
        # that the results do not support. Hockey's "T" is an overtime loss:
        # a run of its own, as the league counts it (Tampa Bay read "—" on the
        # race page and L1 on Standings, 30 December 2026).
        run, last = 0, ""
        for ch in reversed(rec.results):
            if (ch == "T" and sport not in OTL_SPORTS) or (last and ch != last):
                break
            last, run = ch, run + 1
        rec.streak = run if last == "W" else -run if last else 0

    return {
        "sport": sport,
        "season": season,
        "games_counted": len(rows) - skipped_unfinished,
        "unfinished_skipped": skipped_unfinished,
        # WHERE THESE NUMBERS CAME FROM, said in the payload so the page
        # can say it too: counted from the games we have ingested, which
        # is not the same claim as the league's own table.
        "source": "computed",
        "groups": _grouped(sport, table),
        "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "score_label": SCORE_LABEL.get(sport, "PF/PA"),
        # Said out loud on the page. Our order is win percentage and point
        # differential; a league's real tiebreakers run through head-to-head
        # and common opponents, which a partially-ingested season cannot
        # reproduce. Claiming to be the official order would be the kind of
        # small lie that is only found when it matters.
        "order_note": ("ordered by win % then point differential — our own "
                       "order, not the league's official tiebreakers"),
    }


def from_feed(sport: str, rows: list[dict], season: int,
              conferences: dict | None = None) -> dict:
    """The league's own standings, in the shape the page already renders.

    Takes parsed rows from `engine.sources.leaguestandings` and keeps only
    the NUMBERS from them. Grouping still comes from `engine.divisions`
    and the order from `_sort_key`, so the page cannot disagree with
    itself about which division a club is in, and a feed reorganizing its
    envelope cannot silently reorganize the league.

    `last10` is left empty: neither feed publishes the ordered run, and a
    label invented from a season record would be a number nobody measured.
    """
    table: dict[str, Record] = {}
    for r in rows:
        key = club(sport, r.get("team") or "")
        if not key:
            continue
        conf, div = divisions.group_of(sport, key)
        if conferences:
            conf = conferences.get(key) or conf
        rec = Record(team=key, conference=conf, division=div)
        rec.wins = int(r.get("wins") or 0)
        rec.losses = int(r.get("losses") or 0)
        rec.ties = int(r.get("ties") or 0) if sport in TIES_EXIST | OTL_SPORTS else 0
        rec.points_for = float(r.get("points_for") or 0.0)
        rec.points_against = float(r.get("points_against") or 0.0)
        rec.home_wins = int(r.get("home_wins") or 0)
        rec.home_losses = int(r.get("home_losses") or 0)
        rec.away_wins = int(r.get("away_wins") or 0)
        rec.away_losses = int(r.get("away_losses") or 0)
        rec.home_ties, rec.away_ties = int(r.get("home_ties") or 0), int(r.get("away_ties") or 0)
        rec.streak = int(r.get("streak") or 0)
        rec.last10_text = str(r.get("last10") or "")
        table[key] = rec

    return {
        "sport": sport,
        "season": season,
        "games_counted": sum(r.games for r in table.values()) // 2,
        "unfinished_skipped": 0,
        "source": "league",
        "groups": _grouped(sport, table),
        "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "score_label": SCORE_LABEL.get(sport, "PF/PA"),
        "order_note": ("the league's own records, grouped by our division "
                       "table and ordered by win % then run/point "
                       "differential — not the league's official tiebreakers"),
    }


#: What a row takes from our own count of the season (`with_own_points`).
OWN = ("points_for", "points_against", "diff", "pf_per_game", "pa_per_game", "streak", "streak_label", "last10",
       "last10_label")


def with_own_points(table: dict, ours: dict) -> dict:
    """A COLLEGE TABLE FILES THE POINTS AND THE STREAK OF THE CONFERENCE GAMES ONLY, beside the overall record
    (`leaguestandings.parse_espn`; 30 December 2026: 218 of 365 schools had played no conference game and read DIFF 0
    and 0.0/0.0 a game, and Virginia, 13-1, read 5.3/4.6: one night's 74-65 over fourteen games). Our own finals gave
    364 of the 365 the league's record that day, so a school whose record they match takes its points, its streak and
    its last ten from them. One they do not match has none of the three, and the page prints a dash."""
    mine = {t["team"]: t for t in team_rows(ours)}
    for group in table.get("groups") or []:
        for t in group["teams"]:
            o = mine.get(t["team"]) or {}
            same = o.get("record") == t["record"]
            t.update({k: o[k] if same else None for k in OWN})
            if not same:
                t.update(streak=0, streak_label="—", last10=[], last10_label="—")
        _ranked(group["teams"])
    table["order_note"] = f"{table.get('order_note') or ''}; points, streaks and last ten off the finals we hold"
    return table


#: The conferences on file make a map of the FBS from this many schools (136 in ten of them, 30 December 2026); a bowl
#: night's slate alone names six. An independent is known by half a season: a small school visits once, three times at most.
FBS_KNOWN, HALF_SEASON = 100, 6
INDEPENDENTS = "Independents"


def fbs_only(table: dict, confs: dict) -> dict:
    """COLLEGE FOOTBALL'S TABLE IS THE FBS, IN ITS CONFERENCES (30 December 2026). The league's table has answered with
    no teams all season, so this is our own count of every game on file, and it listed 240 schools under one heading:
    104 of them visitors from the level below with a game or two, ranked among the rest ("fewest points allowed":
    Montana St first, on one game). ``confs`` is `standings_build.cfb_conferences`; under FBS_KNOWN schools of it the
    table stands as it came."""
    from .cfprace import G6, INDEPENDENTS as NO_CONFERENCE, P4
    own = {club("cfb", t): INDEPENDENTS if c == NO_CONFERENCE else c for t, c in (confs or {}).items()
           if c in P4 + G6 + (NO_CONFERENCE,)}
    if len(own) < FBS_KNOWN:
        return table
    groups: dict = {}
    for t in team_rows(table):
        conf = own.get(t["team"]) or (INDEPENDENTS if t["games"] >= HALF_SEASON else "")
        if conf:
            groups.setdefault(conf, []).append({**t, "conference": conf})
    table["groups"] = [{"conference": c, "division": "", "label": c, "teams": _ranked(ts)}
                       for c, ts in sorted(groups.items())]
    return table


def _ranked(teams: list) -> list:
    """A group's rows in the table's order (`_sort_key`), each with its place."""
    teams.sort(key=lambda t: (-t["pct"], -(t["diff"] or 0), -t["wins"], t["team"]))
    for i, t in enumerate(teams, 1):
        t["rank"] = i
    return teams


def zero_table(sport: str, season: int) -> dict:
    """Every club in the league's alignment at 0-0 — the honest table for
    a season that has opened with no game finished yet. Built through
    `from_feed` so it is the same shape as the league's own table."""
    rows = [{"team": t} for t in divisions.MAPS.get(sport, {})]
    out = from_feed(sport, rows, season)
    out["source"] = "alignment"
    out["order_note"] = "no game finished yet — every club 0-0, in the league's divisions"
    return out


def _sort_key(r: Record):
    return (-r.pct, -r.diff, -r.wins, r.team)


def _grouped(sport: str, table: dict[str, Record]) -> list[dict]:
    """Conference → division → sorted teams, with sensible fallbacks."""
    buckets: dict[tuple, list] = {}
    for rec in table.values():
        buckets.setdefault((rec.conference or "League", rec.division or ""),
                           []).append(rec)

    out = []
    for (conf, div), recs in sorted(buckets.items()):
        recs.sort(key=_sort_key)
        out.append({
            "conference": conf, "division": div,
            "label": f"{conf} {div}".strip(),
            "teams": [_row(sport, i + 1, r) for i, r in enumerate(recs)],
        })
    return out


def _wlt(sport: str, w: int, l: int, t: int) -> str:
    """"8-6", and "8-6-1" with a tie in it; hockey's third number is always there."""
    return f"{w}-{l}" + (f"-{t}" if t or sport in OTL_SPORTS else "")


def _row(sport: str, rank: int, r: Record) -> dict:
    d = asdict(r)
    n = max(1, r.games)
    d.update({
        "rank": rank, "games": r.games, "pct": r.pct, "diff": r.diff,
        "pf_per_game": round(r.points_for / n, 1),
        "pa_per_game": round(r.points_against / n, 1),
        "record": _wlt(sport, r.wins, r.losses, r.ties),
        "home": _wlt(sport, r.home_wins, r.home_losses, r.home_ties),
        "away": _wlt(sport, r.away_wins, r.away_losses, r.away_ties),
        "streak_label": ("—" if not r.streak else
                         f"{'W' if r.streak > 0 else 'L'}{abs(r.streak)}"),
        "last10_label": (
            r.last10_text if r.last10_text
            else _wlt(sport, *(r.last10.count(k) for k in "WLT")) if r.last10
            else "—"),
    })
    if sport in OTL_SPORTS:
        d["otl"] = r.ties
        d["points"] = 2 * r.wins + r.ties
    else:
        d.pop("reg_wins", None)
    d.pop("results", None)              # ordering detail, not page content
    return d


#: Sports whose pages carry the offense/defense unit rankings. Ethan,
#: 2026-09-02: "For nfl and cfb on the rankings page, we should have a
#: section ranking the current ranking for teams defense and offense."
UNIT_RANKING_SPORTS = ("nfl", "cfb")


def unit_rankings(table: dict) -> dict | None:
    """Scoring offense and scoring defense, ranked league-wide.

    Built from the SAME rows the standings table shows — points per game
    scored (offense, high is good) and allowed (defense, low is good) —
    so the two sections can never disagree with the table above them.
    Labeled "scoring" honestly: we hold league-wide points, not yardage,
    and a section called "offense rankings" built on points alone should
    say which measure it means. None for other sports, thin seasons, and
    the preseason wait — an unplayed season has no rankings to claim.
    """
    if table.get("sport") not in UNIT_RANKING_SPORTS:
        return None
    rows = [t for t in team_rows(table) if t.get("games")]
    if len(rows) < 4:
        return None

    def entries(ordered, key):
        return [{"rank": i + 1, "team": t["team"], "value": t[key],
                 "games": t["games"], "record": t["record"]}
                for i, t in enumerate(ordered)]

    off = sorted(rows, key=lambda t: (-t["pf_per_game"], t["team"]))
    dfn = sorted(rows, key=lambda t: (t["pa_per_game"], t["team"]))
    return {"measure": "points per game",
            "offense": entries(off, "pf_per_game"),
            "defense": entries(dfn, "pa_per_game")}


#: WHO IS IN IF THE SEASON ENDED TODAY: (division winners seeded first, places in all) a conference. 29 December 2026:
#: every league took its conference's first eight by record, so the NFL's page put Kansas City 4th and Carolina 7th
#: when a division winner is never below 4th, and named an eighth club for a field of seven. The NHL's places are its
#: divisions' (NHL_PLACES), the WNBA's eight come off one table. A college league has no entry: its playoff takes teams
#: off a ranking, not off these tables, and has its own page.
PLACES = {"nfl": (4, 7), "mlb": (3, 6), "nba": (0, 10), "wnba": (0, 8)}
NHL_PLACES = (3, 2)              # the first of each division, then wild cards
NBA_STRAIGHT_IN = 6


def _race_places(standings: dict, race: dict | None) -> dict:
    """{conference: [(seed, team, why)]} off the league's race file ("today": the league's own tiebreakers), or {} when
    it is another season's, or names a club this table does not."""
    if not isinstance(race, dict) or race.get("season") != standings.get("season"):
        return {}
    known, out = {t["team"] for t in team_rows(standings)}, {}
    for conf, block in (race["today"].items() if isinstance(race.get("today"), dict) else ()):
        if not isinstance(block, dict):
            return {}
        seats = ([s for d in block["divisions"].values() for s in d] + (block.get("wild_cards") or [])
                 if isinstance(block.get("divisions"), dict) else block.get("seeds") or [])
        out[conf] = [(s.get("seed"), s.get("team"), "" if s.get("why") == "In" else s.get("why") or "") for s in seats]
        if not out[conf] or any(team not in known for _n, team, _w in out[conf]):
            return {}
    return out


def conference_seeds(standings: dict, race: dict | None = None) -> list[dict]:
    """Who would be in, and in what place, if the season ended today.

    Explicitly a PROJECTION off our own table, never presented as a
    clinched bracket — see `engine.playoffs`, which only ever draws a real
    one from games that were actually played.

    ``race`` is the league's playoff race file (web/data/<league>_race.json):
    its order is used where it has one, so this page and the race page name
    the same clubs. Without it a tie goes by the table's own order.
    """
    sport = standings.get("sport") or ""
    if sport not in PLACES and sport != "nhl":
        return []
    rows = {t["team"]: t for t in team_rows(standings)}
    places = _race_places(standings, race)
    if not places:
        key = lambda t: (-t["points"], -t["pct"], -t["diff"]) if sport == "nhl" else (-t["pct"], -t["diff"])  # noqa: E731
        confs: dict[str, list] = {}
        for grp in standings.get("groups", []):
            confs.setdefault("League" if sport == "wnba" else grp["conference"], []).append(grp)
        for conf, groups in sorted(confs.items()):
            if sport == "nhl":
                top = [(i, t["team"], f"{g['division']} {i}") for g in groups
                       for i, t in enumerate(sorted(g["teams"], key=key)[:NHL_PLACES[0]], 1)]
                last = NHL_PLACES[1]
            else:
                lead = [(sorted(g["teams"], key=key)[0], g["label"]) for g in groups if g["teams"]] if PLACES[sport][0] else []
                lead = sorted(lead, key=lambda x: key(x[0]))[:PLACES[sport][0]]
                top = [(i, t["team"], f"{label} leader") for i, (t, label) in enumerate(lead, 1)]
                last = PLACES[sport][1] - len(top)
            taken = {team for _n, team, _w in top}
            rest = sorted((t for g in groups for t in g["teams"] if t["team"] not in taken), key=key)[:last]
            for i, t in enumerate(rest, 1):
                n = i if sport == "nhl" else len(top) + i
                top_why = {"nhl": f"Wild card {i}", "nba": "" if n <= NBA_STRAIGHT_IN else "Play-in", "wnba": ""}
                places.setdefault(conf, []).append((n, t["team"], top_why.get(sport, "Wild card")))
            places[conf] = top + places.get(conf, [])
    return [{"conference": conf, "seeds": [{**rows[team], "seed": n, "why": why} for n, team, why in seats]}
            for conf, seats in sorted(places.items())]
