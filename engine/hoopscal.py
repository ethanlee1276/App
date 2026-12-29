"""Basketball's team ratings, measured against the closing line (step AEU, 25 November 2026).

Ethan, 24 November 2026: "we always want every sport posting props and bets and game reports at all times for
every games so we learn and dial in and calibrate". Every game report shows our team ratings' own chance beside
the price's, "unproven". Football's and baseball's game-line models are graded against their closes
(engine/gamecal); basketball's never were: gamecal's model is points for and against over a scoring baseline,
which no basketball league registered, and basketball's closes are on the tape (engine/lineledger), not the
schedule.

This measures the ratings each report reads, as they stood before each game:

  * college basketball: engine/cbbratings fitted on every game played before the day, each on its own floor (the
    race's kept day files carry the neutral site; the games table where no day was kept), last season's ratings
    as the prior, as engine/ncaarace fits them for the reports (step AET);
  * the NBA and the WNBA: engine/futuresdata.blended_ratings' formula on the games before the day, each team's
    average margin this season (engine/teamrates' shrink) beside last season's;

against each game's last price taken before it started: the sharp book's (engine/lineledger.SHARP_BOOK) where it
quoted, the shopped field's otherwise. The observations are gamecal's own shapes, so gamecal fits, holds and
adopts them as it does every league's: a spread's (model margin less the market's, actual margin less the
market's), a moneyline's (the log-odds gap, the market's log-odds, the home side won). Nothing of ours projects a
basketball total, so a total is refused by name.

Standard library only.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import math
import os
import time

#: The leagues measured here.
LEAGUES = ("cbb", "nba", "wnba")
#: Why a basketball total is not measured, in gamecal's held words (a reason starting "no ").
NO_TOTAL = "no basketball total model of ours to measure"

_LAST_SQL = ("SELECT event_id, home, away, player, line, over_odds, MAX(taken_at) FROM odds_history{hint} "
             "WHERE sport=? AND market=? AND book=? AND commence_time IS NOT NULL AND taken_at < commence_time "
             "GROUP BY event_id, player")


def _last_prices(conn, sport: str, market: str, book: str, keep: bool) -> list:
    """``[(event, home, away, side, line, odds, when)]``: each side's last price before its game started, in the
    order of the event and the side. With ``keep``, off the rows kept from the last look and the ones filed since
    (engine/keptcloses) where the file is the box's own."""
    import sqlite3
    if keep:
        from . import keptcloses as K
        rows = K.rows(conn, K.BEFORE_START, sport, market, book)
        if rows is not None:
            rows.sort(key=lambda r: tuple((v is not None, v or "") for v in (r[K.EVENT], r[K.PLAYER])))
            return [(r[K.EVENT], r[K.HOME], r[K.AWAY], r[K.PLAYER], r[K.LINE], r[K.OVER], r[K.TAKEN]) for r in rows]
    try:
        return conn.execute(_LAST_SQL.format(hint=" INDEXED BY idx_odds_hist_lookup"),
                            (sport, market, book)).fetchall()
    except sqlite3.OperationalError as exc:
        if "no such index" not in str(exc):
            raise
        return conn.execute(_LAST_SQL.format(hint=""), (sport, market, book)).fetchall()


def pregame_closes(conn, sport: str, keep: bool = False) -> dict:
    """``{(date, home, away): {"spread": the home side's number, "ml": (home odds, away odds)}}``: each game's
    last price taken before it started, the sharp book's where it quoted, else the shopped field's. A price with
    no start on its row is not read: nothing says it was taken before the tip. ``keep`` is the hourly fit's
    (`_last_prices`); a read made by hand reads the tape and writes nothing."""
    from .lineledger import BEST_BOOK, SHARP_BOOK
    out: dict = {}
    for book in (BEST_BOOK, SHARP_BOOK):                  # the sharp book second: its numbers stand where it has them
        for market in ("spread", "moneyline"):
            pairs: dict = {}
            for event_id, home, away, player, line, odds, _taken in _last_prices(conn, sport, market, book, keep):
                key = (str(event_id or "")[:10], home, away)
                if market == "spread":
                    if player == home and line is not None:
                        out.setdefault(key, {})["spread"] = float(line)
                elif odds:
                    pairs.setdefault(key, {})[player] = int(odds)
            for key, pair in pairs.items():
                h, a = pair.get(key[1]), pair.get(key[2])
                if h and a:
                    out.setdefault(key, {})["ml"] = (h, a)
    return out


def _season_of(sport: str, day: str) -> int:
    from .seasons import season_of
    return int(season_of(sport, day))


def _table_games(conn, sport: str, season: int) -> list:
    return [{"date": str(p)[:10], "home": h, "away": a, "home_score": float(hs), "away_score": float(as_),
             "neutral": False}
            for p, h, a, hs, as_ in conn.execute(
                "SELECT period, home, away, home_score, away_score FROM games WHERE sport=? AND season=? "
                "AND home_score IS NOT NULL AND away_score IS NOT NULL", (sport, season))]


def college_games(conn, season: int, days=None) -> list:
    """The season's played college games, each on its own floor: the race's kept day where it kept one (it
    carries the neutral site), the games table's for a day it never kept (read at the home team's floor).
    ``days`` are the dates to read, the games table's own by default."""
    from . import ncaarace as NR
    table = _table_games(conn, "cbb", season)
    by_day: dict = {}
    for g in table:
        by_day.setdefault(g["date"], []).append(g)
    out = []
    for day in sorted(set(days) if days is not None else by_day):
        kept = NR._kept_day(day)
        rows = [r for r in (kept or []) if NR._played(r)]
        if rows:
            out += [{"date": day, "home": r["home"], "away": r["away"], "home_score": float(r["home_score"]),
                     "away_score": float(r["away_score"]), "neutral": bool(r.get("neutral"))} for r in rows]
        else:
            out += by_day.get(day, [])
    return out


#: Where each morning's college ratings are kept, and what the last refresh made of them ("fitted", "kept"), for the
#: heartbeat through engine/gamecal.LAST.
MORNINGS_FILE = "hoopscal_mornings.json"
MORNINGS: dict = {}


class _Mornings:
    """College basketball's ratings as they stood each morning, kept against the games they were fitted on.

    THE SAME MORNINGS, FITTED AGAIN (29 December 2026). Each refresh fitted the ratings afresh for every morning
    since the tape began, up to once an hour on a college night, though a morning's ratings come from the games
    before it and those are played: the college spread's fit was 197.6, 140.0, 81.7 and 153.4 seconds of four passes
    on the box on 28 December, a few seconds for each of about thirty mornings and one more every day. Each morning's
    is kept now under a digest of what it was made from: the prior, every game before it in order (score and floor
    included), and the morning the passes started from. A game added, corrected or moved to a neutral floor is a new
    digest for every morning after it, and those are fitted again; so is everything when the code that fits them
    changes, or the file cannot be read. Only the box's own history file is kept (engine/logcache.enabled_for)."""

    def __init__(self, conn):
        from . import cbbratings, logcache, ncaarace
        self.on = logcache.enabled_for(conn)
        self.code = logcache.code_hash((__file__, cbbratings.__file__, ncaarace.__file__)) if self.on else ""
        self.had, self.used = {}, {}
        if self.on:
            with contextlib.suppress(OSError, ValueError, AttributeError):
                with open(self._path(), encoding="utf-8") as fh:
                    kept = json.load(fh)
                if kept.get("code") == self.code and isinstance(kept.get("fits"), dict):
                    self.had = kept["fits"]

    @staticmethod
    def _path() -> str:
        from . import feedstate
        return feedstate.path(MORNINGS_FILE)

    def of(self, key: str, fit) -> dict:
        """The ratings kept under ``key``, or ``fit()``."""
        got = self.used.get(key) or self.had.get(key)
        MORNINGS["kept" if got else "fitted"] = MORNINGS.get("kept" if got else "fitted", 0) + 1
        if not got:
            got = fit()
        self.used[key] = got
        return got

    def save(self) -> None:
        """The mornings this walk read, for the next one: none it did not."""
        if not self.on or set(self.used) == set(self.had):
            return
        path = self._path()
        tmp = f"{path}.{os.getpid()}.tmp"
        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"code": self.code, "fits": self.used}, fh)
            os.replace(tmp, path)
        except OSError:             # not kept: the next refresh fits them again, as every one did
            with contextlib.suppress(OSError):
                os.unlink(tmp)


def _said(games: list) -> str:
    """What the ratings read of each game, in order."""
    return repr([(g["home"], g["away"], g["home_score"], g["away_score"], bool(g["neutral"])) for g in games])


def _digest(*parts) -> str:
    return hashlib.sha1("|".join(parts).encode()).hexdigest()


def _college_walk(conn, season: int, closes: dict, mornings: _Mornings | None = None) -> list:
    """``[(game, close, margin, p_home)]`` for every game with a close, the ratings fitted on the days before."""
    from . import cbbratings as CR
    from .ncaarace import prior_ratings
    mornings = mornings or _Mornings(conn)
    games = college_games(conn, season)
    began = _digest("prior", _said(_table_games(conn, "cbb", season - 1)))
    prior = mornings.of(began, lambda: prior_ratings(conn, season))
    played = hashlib.sha1(began.encode())
    out, ratings, before, last = [], None, [], began
    for day in sorted({g["date"] for g in games}):
        todays = [g for g in games if g["date"] == day]
        quoted = [(g, closes.get((day, g["home"], g["away"]))) for g in todays]
        quoted = [(g, q) for g, q in quoted if q]
        if quoted and before:
            last = _digest(last, played.hexdigest())
            ratings = mornings.of(last, lambda: CR.adjusted(before, prior=prior, init=ratings))
            for g, q in quoted:
                h, a = g["home"], g["away"]
                if any(CR.is_division_one(t) and t not in ratings for t in (h, a)):
                    continue
                rh, ra = CR.rating_of(ratings, h), CR.rating_of(ratings, a)
                margin = rh - ra + (0.0 if g["neutral"] else CR.HCA)
                out.append((g, q, margin, CR.win_prob(rh, ra, g["neutral"])))
        before += todays
        played.update(_said(todays).encode())
    return out


def _blend(games: list, prior: dict, sport: str) -> dict:
    """engine/futuresdata.blended_ratings' numbers on ``games``: each team's average margin (engine/teamrates'
    shrink, n / (n + 6)) weighted by the season's games against PRIOR_GAMES, last season's, decayed, beside it."""
    from .futuresdata import PRIOR_DECAY, PRIOR_GAMES
    agg: dict = {}
    for g in games:
        m = g["home_score"] - g["away_score"]
        for t, s in ((g["home"], m), (g["away"], -m)):
            a = agg.setdefault(t, [0.0, 0])
            a[0] += s
            a[1] += 1
    this = {t: (tot / n) * (n / (n + 6.0)) for t, (tot, n) in agg.items() if n}
    played = sum(n for _t, n in agg.values()) // 2
    k = PRIOR_GAMES.get(sport, 10)
    w = played / (played + k) if (played + k) else 0.0
    return {t: w * this.get(t, 0.0) + (1.0 - w) * prior.get(t, 0.0) * PRIOR_DECAY for t in set(this) | set(prior)}


def _pro_walk(conn, sport: str, season: int, closes: dict) -> list:
    """The NBA's or the WNBA's, as `_college_walk`."""
    from . import futures as F
    from .teamrates import compute_team_ratings
    games = _table_games(conn, sport, season)
    prior = {t: r.net for t, r in compute_team_ratings(conn, sport, seasons=[season - 1]).items()}
    out, before = [], []
    for day in sorted({g["date"] for g in games}):
        todays = [g for g in games if g["date"] == day]
        quoted = [(g, closes.get((day, g["home"], g["away"]))) for g in todays]
        quoted = [(g, q) for g, q in quoted if q]
        if quoted:
            ratings = _blend(before, prior, sport)
            for g, q in quoted:
                rh, ra = ratings.get(g["home"]), ratings.get(g["away"])
                if rh is None or ra is None:
                    continue
                out.append((g, q, rh - ra + F.HOME_EDGE.get(sport, 2.0), F.win_prob(sport, rh, ra, False)))
        before += todays
    return out


#: The last walk, by what it read (`_fingerprint`): gamecal asks for the spread's and the moneyline's in turn.
_LAST: dict = {}


def _fingerprint(conn, sport: str) -> tuple:
    """What a walk reads, counted: the connection, the league's game-line prices on the tape and its finals."""
    tape = conn.execute("SELECT COUNT(*), MAX(taken_at) FROM odds_history WHERE sport=? "
                        "AND market IN ('spread','moneyline')", (sport,)).fetchone()
    games = conn.execute("SELECT COUNT(*), MAX(period) FROM games WHERE sport=? AND home_score IS NOT NULL",
                         (sport,)).fetchone()
    return (id(conn), sport, tuple(tape), tuple(games))


def walk(conn, sport: str) -> list:
    """``[(game, close, model margin, model's home chance)]``: every played game of every season the tape
    has a close for, our ratings as they stood the morning of it."""
    key = _fingerprint(conn, sport)
    if _LAST.get("key") == key:
        return _LAST["rows"]
    from .gamecal import _timed
    t0 = time.monotonic()
    closes = pregame_closes(conn, sport, keep=True)
    _timed("basketball closes", t0)
    t0 = time.monotonic()
    seasons = sorted({_season_of(sport, d) for d, _h, _a in closes})
    out = []
    mornings = _Mornings(conn) if sport == "cbb" else None
    for season in seasons:
        out += (_college_walk(conn, season, closes, mornings) if sport == "cbb" else
                _pro_walk(conn, sport, season, closes))
    if mornings:
        mornings.save()
    _timed("basketball ratings", t0)
    _LAST.clear()
    _LAST.update(key=key, rows=out)
    return out


def _logit(p: float) -> float:
    p = min(max(float(p), 1e-6), 1.0 - 1e-6)
    return math.log(p / (1.0 - p))


def observations(conn, sport: str, market: str) -> list:
    """gamecal's shapes for one basketball market: a spread's ``[(model − market, actual − market)]`` in
    points of the home margin, a moneyline's ``[(log-odds gap, market log-odds, home won)]``. A total raises
    (NO_TOTAL): nothing of ours projects one."""
    from .odds import devig_two_way
    if market == "total":
        raise ValueError(NO_TOTAL)
    out = []
    for g, q, margin, p_home in walk(conn, sport):
        actual = g["home_score"] - g["away_score"]
        if market == "spread":
            if q.get("spread") is None:
                continue
            s = float(q["spread"])
            out.append((margin + s, actual + s))
        elif q.get("ml") and actual != 0:
            fair_home, _ = devig_two_way(int(q["ml"][0]), int(q["ml"][1]))
            if 0.0 < fair_home < 1.0:
                out.append((_logit(p_home) - _logit(fair_home), _logit(fair_home), 1.0 if actual > 0 else 0.0))
    return out
