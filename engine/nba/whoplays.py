"""WHO SITS TONIGHT: an NBA regular's chance to miss the game, before anybody is named (29 December 2026).

The owner: "back to back games, who's going to be used and who's not". The injury report names a man hours before the
tip. This says in the morning who is likely to be on it, off the box scores alone.

MEASURED on every regular (20 minutes or more a game) who had played his club's last game, 2023-24 to 27 December 2026
(50,599 man-games, each season by a fit on the other three full ones):

  * he misses 6% of ordinary nights and 12% of second nights in a row. Three games in four nights without that second
    night adds nothing (6%), nor does a weak or a strong opponent;
  * MEN DIFFER. With his own second nights since last season read (`Who.rest`, shrunk to the league), and how often he
    misses other nights, whether he came back in the last three games, whether he left the last one early, and what the
    club still plays for, the score of the forecast (log loss) went from .2410 to .2278, .2866 to .2634, .2894 to .2670
    and .2334 to .2203: 4.6 to 6.8 standard errors in every season;
  * what it says is what happens: said 4 to 6%, sat 4.8 (13,650); 12 to 16, 15.0 (1,903); 20 to 25, 21.8 (729); 30 to
    40, 32.4 (377); over 40, 51.3 (199);
  * once the reports are out the rest of it falls away (`now`): of 176 regulars who sat in December, 34% were called out
    twelve hours before the tip, 57% six hours, 94% one hour before.

WHAT IT IS WORTH TO THE PICKS (`refuses`, off: ``QB_NBA_WHO_SITS``). On this season's settled NBA picks an over on a man
at 10% or more lost 155.7 units of 1,196 (13.0% a bet; the others 2.4%), worse in both halves (to 8 December and after),
and only 1 shuffle in 100 of the chances within the night did as badly. Bets the box scores back (engine/nba/secondlook)
too: 10.2% lost on 579 against .5% made. BUT the parlays ride only backed legs already, and theirs at 10% or more made
5.6 units of 106, the backed report picks lost .6 of 84: nothing there to turn off. AND IT LEANS ON HOW MUCH IS REMEMBERED:
with four seasons of each man's second nights behind him in place of two, a slightly better forecast (.2195 against
.2203 this season), the same rule turns away 838 overs that lost 62.4 (7.4%), not 1,195 that lost 154.
"""
from __future__ import annotations

import datetime as dt
import os
from math import exp, log

from . import stakes

ENV = "QB_NBA_WHO_SITS"
#: The fit, in the order of `Who.inputs`: on 2023-24, 2024-25 and 2025-26 (45,207 man-games).
W = (-.744, 1.67, .518, .735, .196, .349, .124, 1.484, 2.192, .898)
#: A game counts half after eight more in a man's usual minutes; the men asked about run this many.
HALF, REGULAR = .5 ** (1 / 8.), 20.
#: From here the report names him; from here (with the switch on) an over on him is turned away.
SAY, BAR = .15, .10
#: A first game back after ten games out or more: .77 of what he ran over his last ten (192 men who ran 24 minutes, .73 to
#: .80 in each of five seasons; after five to nine it is .85 of 301, the .84 of engine/hoops).
LONG = .77
#: The injury report's words for a man who may yet sit.
DOUBTS = ("questionable", "game-time decision", "gtd", "day-to-day", "day to day")


def on() -> bool:
    return str(os.environ.get(ENV, "off")).strip().lower() in ("on", "1", "true", "yes")


def _lg(p: float) -> float:
    return log(p / (1. - p))


class Man:
    __slots__ = ("name", "team", "m", "w", "n", "missed", "back", "spell", "last", "games")

    def __init__(self, name, team):
        self.name, self.team = name, team
        self.m = self.w = self.last = 0.
        self.n = self.missed = self.spell = self.games = 0
        self.back = 99

    @property
    def usual(self) -> float:
        return self.m / self.w if self.w else 0.


class Who:
    """The league's nights, oldest first (`night`), then `club` for a team tonight. ``self.rest[man]`` is
    [second nights he was fit for, of them missed, other games, of them missed]."""

    def __init__(self):
        self.men, self.clubs, self.rest = {}, {}, {}

    def season(self) -> None:
        self.men, self.clubs = {}, {}

    def second(self, team: str, date) -> bool:
        days = self.clubs.get(team) or []
        return bool(days) and (date - days[-1]).days == 1

    def night(self, date, played: dict) -> None:
        """``played``: {club: {man: (name, minutes)}} of one finished day."""
        for t, here in played.items():
            b2b = self.second(t, date)
            men = self.men.setdefault(t, {})
            for i, s in men.items():
                if s.n >= 3 and s.missed == 0 and s.usual >= REGULAR:
                    h = self.rest.setdefault(i, [0, 0, 0, 0])
                    h[0 if b2b else 2] += 1
                    h[1 if b2b else 3] += i not in here
            for i, (name, mins) in here.items():
                s = men.get(i) or men.setdefault(i, Man(name, t))
                s.back = 1 if s.missed >= 2 else min(99, s.back + 1)
                if s.missed >= 2:
                    s.spell = s.missed
                s.m, s.w, s.n, s.missed, s.last = s.m * HALF + mins, s.w * HALF + 1., s.n + 1, 0, mins
            for i, s in men.items():
                if i not in here:
                    s.missed += 1
            self.clubs.setdefault(t, []).append(date)

    def inputs(self, s: Man, who, b2b: bool, home: bool, state: str = "", left: int = 99) -> tuple:
        h = self.rest.get(who) or (0, 0, 0, 0)
        late = 0 < left <= stakes.LAST
        return (1., float(b2b), b2b * _lg((h[1] + .6) / (h[0] + 5.)), _lg((h[3] + 1.2) / (h[2] + 20.)),
                float(s.back <= 3), float(s.back <= 3 and b2b), float(b2b and not home),
                float(s.usual >= 24 and s.last < 20),
                (1. / left if late and state in ("locked", "top6", "playin") else 0.),
                float(late and state == "out"))

    def club(self, team: str, date, home: bool, state: str = "", left: int = 99) -> list:
        """[(the man, who, inputs, his chance to sit)] for the club's regulars who played its last game, most minutes
        first."""
        b2b, out = self.second(team, date), []
        for i, s in (self.men.get(team) or {}).items():
            if s.missed or s.n < 3 or s.usual < REGULAR:
                continue
            x = self.inputs(s, i, b2b, home, state, left)
            out.append((s, i, x, 1. / (1. + exp(-sum(a * b for a, b in zip(W, x))))))
        return sorted(out, key=lambda r: -r[0].usual)


def now(chance: float, kickoff, at=None) -> float:
    """``chance`` for a man no report has named yet, with the share of such news that is out by now taken off."""
    from .latenews import share_known
    s = share_known(kickoff, at)
    return chance * (1. - s) / (1. - chance * s)


def walked(conn, day: str) -> Who:
    """`Who` through last season's stored minutes and this one's before ``day``."""
    from .. import divisions
    from ..seasons import season_of
    from .secondlook import _name
    now_, who = season_of("nba", str(day)[:10]), Who()
    for season in (now_ - 1, now_):
        nights: dict = {}
        for date, team, player, value in conn.execute(
                "SELECT period, team, player, value FROM player_game_logs WHERE sport='nba' AND market='min'"
                " AND season=? AND period<?", (season, str(day)[:10])):
            t = divisions.canonical("nba", team)
            if float(value or 0.) > 0 and divisions.group_of("nba", t)[0]:
                nights.setdefault(str(date)[:10], {}).setdefault(t, {})[_name(player)] = (player, float(value))
        who.season()
        for d in sorted(nights):
            try:
                who.night(dt.date.fromisoformat(d), nights[d])
            except ValueError:
                continue
    return who


def standing(conn, who: Who, day: str) -> dict:
    """`stakes.standing` before ``day``, or {} until some club has its last ten games left. Counted here, off the same
    games as the standings page: that page counts every stored final, tonight's own and the Cup's among them."""
    if max((len(d) for d in who.clubs.values()), default=0) < stakes.GAMES - stakes.LAST:
        return {}
    from .. import divisions, standings
    from ..seasons import season_of
    rows: dict = {}
    for r, _past in standings._regular(conn, "nba", season_of("nba", str(day)[:10])):
        date, hs, as_ = str(r["period"])[:10], float(r["home_score"]), float(r["away_score"])
        if date >= str(day)[:10] or date == stakes.cup_final() or hs == as_:
            continue
        for t, won in ((r["home"], hs > as_), (r["away"], as_ > hs)):
            t = divisions.canonical("nba", t)
            if divisions.group_of("nba", t)[0]:
                s = rows.setdefault(t, {"team": t, "wins": 0, "games": 0})
                s["games"] += 1
                s["wins"] += won
    return stakes.standing(list(rows.values()), lambda t: divisions.group_of("nba", t)[0])


def _tonight(conn, day: str, games: list, now_at: dict | None = None):
    """(club, game, its standing, `Who.club`, who) for each club of ``games``. ``now_at`` is each man's club by the
    current rosters ({`secondlook._name`: club}): one traded since its last game is not its man any more."""
    from .. import divisions
    who = walked(conn, day)
    where, date = standing(conn, who, day), dt.date.fromisoformat(str(day)[:10])
    for g in games or []:
        for t in (g.get("away"), g.get("home")):
            club = divisions.canonical("nba", t) if t else ""
            if club:
                s = where.get(club) or {}
                men = who.club(club, date, t == g.get("home"), s.get("state", ""), s.get("left", 99))
                yield t, g, s, [r for r in men if divisions.canonical("nba", (now_at or {}).get(r[1]) or club) == club], who


def chances(conn, day: str, games: list, now_at: dict | None = None) -> dict:
    """{a man (`secondlook._name`): his chance to sit}, with nobody named yet: what `refuses` was measured on."""
    return {i: round(p, 3) for _t, _g, _s, men, _w in _tonight(conn, day, games, now_at) for _m, i, _x, p in men}


def refuses(row: dict | None, bet: dict) -> bool:
    """An over on a man whose chance to sit is `BAR` or more. Off by itself (see the docstring)."""
    return on() and float((row or {}).get("sit") or 0.) >= BAR and str(bet.get("side") or "").upper() == "OVER"


def report(conn, day: str, games: list, listed: dict | None = None, back: dict | None = None, at=None,
           now_at: dict | None = None) -> dict:
    """{"AWAY@HOME": {club: what tonight means for who plays}} for the game reports (engine/leaguereport.nba_who):

      ``may``   the regulars who may sit (`SAY` or more with the news so far taken off, `now`), at most two, none whom
                the injury report names: {"player", "chance", "second", "sat", "of", "away", "back", "missed", "last"}
      ``back``  who returns tonight: ``back`` is {club: [(player, usual minutes, games missed)]}, with the share of his
                usual minutes a first game back gives (engine/nba/minutes.back_multiplier; `LONG` after ten games out)
                and whether the injury report still doubts him ("maybe")
      ``state``, ``left``   what the club still plays for, in its last ten games
    """
    from .minutes import back_multiplier
    from .secondlook import _name
    listed = listed or {}
    named, out = {_name(n) for n in listed}, {}
    for t, g, s, men, who in _tonight(conn, day, games, now_at):
        may = []
        for m, i, x, p in men:
            p = now(p, g.get("kickoff"), at)
            if p >= SAY and i not in named:
                h = who.rest.get(i) or (0, 0, 0, 0)
                may.append({"player": m.name, "chance": round(p, 3),
                            "second": bool(x[1]), "sat": h[1] if x[1] else 0, "of": h[0] if x[1] else 0,
                            "away": h[1] + h[3],
                            "back": m.back if m.back <= 3 else 0, "missed": m.spell if m.back <= 3 else 0,
                            "last": int(m.last) if x[7] else 0})
        got = {"may": sorted(may, key=lambda r: -r["chance"])[:2],
               "back": [{"player": n, "missed": int(k), "usual": float(u),
                        "share": round(min(back_multiplier(k), LONG) if int(k) >= 10 else back_multiplier(k), 3),
                        "maybe": str((listed.get(n) or {}).get("status") or "").strip().lower() in DOUBTS}
                        for n, u, k in (back or {}).get(t) or []][:2]}
        if s.get("state") and 0 < s.get("left", 0) <= stakes.LAST:
            got.update(state=s["state"], left=s["left"])
        if got["may"] or got["back"] or got.get("state"):
            out.setdefault(f"{g['away']}@{g['home']}", {})[t] = got
    return out


#: A chance in words. Below the first the report does not name him.
ODDS = ((.17, "About a 1 in 6 chance"), (.22, "About a 1 in 5 chance"), (.29, "About a 1 in 4 chance"),
        (.40, "About a 1 in 3 chance"), (.60, "About an even chance"), (1.01, "A better than even chance"))
#: What a club still plays for with three games left or fewer, and the share of its regulars such clubs sat (the men who
#: run 28 minutes and had missed three at most, 2022-23 to 2025-26; `stakes`' table for the two rows together).
SAT = {"locked": .57, "top6": .39, "out": .36, "playin": .26, "climb": .09}
STANDS = {"locked": ("cannot move from the seed they hold", "cannot move from the seed it holds"),
          "top6": ("are sure of a top-six seed", "is sure of a top-six seed"),
          "out": ("cannot reach the play-in any more",) * 2,
          "playin": ("are sure of the play-in and can get no higher", "is sure of the play-in and can get no higher"),
          "climb": ("still have a top-six seed to play for", "still has a top-six seed to play for")}


def lines(club: str, are: str, got: dict) -> list:
    """What ``got`` (`report`, one club) says, in sentences: ``club`` its name in a sentence, ``are`` "are" or "is".
    No colon in them: the page sets the words before one in bold where they are short, as it does a heading."""
    out, state, left = [], (got or {}).get("state"), int((got or {}).get("left") or 0)
    if state in STANDS and left and (left <= 3 or state == "out"):
        what = STANDS[state][are == "is"]
        what += " in the last game of the season" if left == 1 else f" with {left} games left"
        if left > 3:
            then = "bench men on teams like that run about a quarter more minutes than usual"
        elif state == "climb":
            then = ("teams like that still play their regulars, and sat only "
                    f"{round(100 * SAT[state])}% of them this late")
        else:
            then = f"teams like that have sat {round(100 * SAT[state])}% of their regulars this late"
        out.append(f"{club[:1].upper()}{club[1:]} {what}. {then[:1].upper()}{then[1:]}.")
    for m in (got or {}).get("may") or []:
        if m["of"] >= 3 and m["sat"] >= .2 * m["of"]:
            why = f"he has missed {m['sat']} of his {m['of']} second nights of a back-to-back since last season"
        elif m["back"]:
            when = "last game" if m["back"] == 1 else f"{m['back']} games ago"
            why = f"he came back {when} after missing {m['missed']}"
        elif m["last"]:
            why = f"he played only {m['last']} minute{'' if m['last'] == 1 else 's'} in the last game"
        elif m["second"]:
            why = "it is the second night of a back-to-back"
        elif state in ("locked", "top6", "playin", "out"):
            why = "there is little left for the team to play for"
        else:
            why = f"he has dropped out of the lineup {m['away']} times since last season"
        word = next(w for top, w in ODDS if m["chance"] < top)
        out.append(f"{word} that {m['player']} sits for {club}. {why[:1].upper()}{why[1:]}.")
    for m in (got or {}).get("back") or []:
        less = round(100 * (1. - m["share"]))
        if m["missed"] >= 2 and less > 0:
            out.append(f"{m['player']} {'may' if m.get('maybe') else 'is set to'} return for {club} after missing {m['missed']} games. A first game "
                       f"back is usually about {less}% short of a man's minutes, near "
                       f"{round(m['usual'] * m['share'])} for him.")
    return out
