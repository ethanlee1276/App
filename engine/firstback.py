"""A player's first game back after missing two or more of the club's games hurt: a back's carries and a
quarterback's passing come in under form (step AJK, 29 November 2026).

Ethan, 29 November 2026: "create new ideas that could help select better picks, better touchdown picks, better
player prop picks". The board priced a player's first game back from an injury as if the games missed had never
happened: the form reads the games played, and those were played healthy.

WHAT WAS MEASURED, before anything was built (firstbackfit.py, every NFL starter's game 2017-2026 from the fourth
game of the season, on the board's base: form, last season where engine/carry pulls it, the defence step, and the
questionable-tag cut engine/playinghurt takes, so a returning player still listed is not cut twice for one thing):

  * A starter's first game back after missing two or more of the club's games, on the club's weekly injury report
    in at least one of them, came in under the base by more than ordinary games did (pooled, MEASURED: first game
    back against ordinary games). A back's carries 0.834 of the base against 0.996; a quarterback's pass attempts
    0.821 against 0.985, completions 0.784 against 0.981 and passing yards 0.756 against 0.978.
  * The cut each market takes (MULT) is what a first game back adds to the average game: sized by the house's
    one-standard-error rule on three of 2022-2025 against what all the games made of the base there (the level the
    board's calibration answers), and scored on the fourth. No held-out season got worse in a market it reaches
    (carries' and completions' 2022 folds and attempts' 2024 chose no cut), and the unseen seasons (2017-2021, 2026)
    went the other way no more than twice (the bar allows two). It is smaller than the gap because a single game
    swings far more than the gap.
  * Left alone: catches (0.865 against 0.963; most of the gap is the questionable tag a returning player usually
    carries, which engine/playinghurt already takes, and what is left sized ×0.99 with three of four folds choosing
    no cut), receiving yards (0.878 against 0.959, the 2024 fold worse), a back's rushing yards (0.826 against
    0.986, nothing the rule would size), the second game back (nothing in any market) and players under a starter's
    workload (FLOOR, the population measured). Touchdowns ran about a fifth under an ordinary
    game (0.572 of the form against 0.729) and the rule sized no cut in any season, so the touchdown model says it
    on the row (``td_note``) and keeps its chance.
  * OUR OWN PICKS, 2026: 22 graded NFL picks were on a player back from missing two or more games (Most Likely
    overs 10-5 where we said 63%, Edge picks 1-1). Too few to judge either way.

WHAT IT DOES: the NFL build puts on each game, for both clubs, the weeks each club has played this season and the
weeks each player was on its injury report (``stamp``, from the season's weekly reports the board already reads).
In the projection's lineup step (engine/projection, outside the hand-tuned cap, beside the quarterback change, a
teammate out and a questionable tag played through) a starter's first game back takes MULT off the measured market,
with a reason line on the card. Off without a deploy: ``sudo ./deploy/setenv.sh QB_FIRST_BACK off``.

Standard library only.
"""
from __future__ import annotations

#: The multiplier each measured market takes (firstbackfit.py: 1 + the cut fitted on 2022-2025, against the average game).
MULT = {"rush_att": 0.95, "pass_att": 0.96, "pass_cmp": 0.94, "pass_yds": 0.90}
#: What the fit found, said on the card: actual over the base, pooled 2017-2026, first game back against ordinary.
MEASURED = {"rush_att": (0.834, 0.996), "pass_att": (0.821, 0.985), "pass_cmp": (0.784, 0.981),
            "pass_yds": (0.756, 0.978), "anytime_td": (0.572, 0.729)}
_BACKS = frozenset({"RB", "HB", "FB"})
_CATCHERS = frozenset({"WR", "TE"}) | _BACKS
#: The positions each market reaches, as the fit read them.
POSITIONS = {"receptions": _CATCHERS, "rec_yds": _CATCHERS, "rush_att": _BACKS, "rush_yds": _BACKS,
             "pass_att": frozenset({"QB"}), "pass_cmp": frozenset({"QB"}), "pass_yds": frozenset({"QB"}),
             "anytime_td": _CATCHERS}
#: A starter's workload, the population measured: the form (before the defence step) at least this.
FLOOR = {"receptions": 3.0, "rec_yds": 35.0, "rush_att": 10.0, "rush_yds": 40.0, "pass_att": 25.0,
         "pass_cmp": 16.0, "pass_yds": 180.0, "anytime_td": 0.3}
#: Two or more of the club's games missed (a bye is not a game), after three games played this season.
MIN_MISSED = 2
MIN_GAMES = 3
#: Off without a deploy: ``sudo ./deploy/setenv.sh QB_FIRST_BACK off``.
HOLD_ENV = "QB_FIRST_BACK"
#: The words a market takes on the card.
WORDS = {"receptions": "catches", "rec_yds": "receiving yards", "rush_att": "carries", "rush_yds": "rushing yards",
         "pass_att": "pass attempts", "pass_cmp": "completions", "pass_yds": "passing yards",
         "anytime_td": "touchdowns"}


def on() -> bool:
    """The cut is on unless QB_FIRST_BACK says off."""
    import os
    return os.environ.get(HOLD_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def _team(t) -> str:
    from .playinghurt import _team as fold
    return fold(t)


def _name(n) -> str:
    from .playinghurt import _name as fold
    return fold(n)


def listed_weeks(rows, before_week: int) -> dict:
    """``{(club, folded name): {weeks}}``: every regular-season week before ``before_week`` a player was on the
    club's weekly injury report with a game status (nflverse's ``report_status``: out, doubtful, questionable)."""
    out: dict = {}
    for r in rows or []:
        if str(r.get("game_type") or "REG") != "REG" or not str(r.get("report_status") or "").strip():
            continue
        try:
            wk = int(float(r.get("week") or 0))
        except (TypeError, ValueError):
            continue
        name = r.get("full_name") or r.get("player_name") or r.get("player_display_name") or ""
        if 0 < wk < int(before_week) and name:
            out.setdefault((_team(r.get("team")), _name(name)), set()).add(wk)
    return out


def club_weeks(props) -> dict:
    """``{club: {weeks}}``: the weeks this season a club's players have box-score games, off the board's own logs,
    so a week the feed has not posted yet is never a game missed."""
    out: dict = {}
    for club, _name_, weeks in _played(props):
        out.setdefault(club, set()).update(weeks)
    return out


def _played(props):
    """(club, folded name, {weeks}) for each prop: the weeks this season its logs say the player played."""
    for p in props or []:
        weeks = {int(g.week) for g in getattr(p, "logs", None) or [] if not getattr(g, "prior", False)}
        yield _team(getattr(p, "team", "")), _name(getattr(p, "player", "")), weeks


def stamp(slate, rows, before_week: int) -> dict:
    """Put on each game, for both clubs, the weeks the club has played and the weeks each player was listed
    (``game.first_back``); returns ``{club: [players in a first game back]}`` for the build's log. A club's weeks
    are the box scores' weeks, kept to the weeks its snap counts say it played when the lineup knows them (a
    traded player's old club's week is not this club's game)."""
    listed = listed_weeks(rows, before_week)
    weeks = club_weeks(getattr(slate, "props", None))
    by_club: dict = {}
    for (club, name), wks in listed.items():
        by_club.setdefault(club, {})[name] = sorted(wks)
    # Every game each player played, off all the player's props: a row read on fewer games (the touchdown model's
    # backfield-partner window, engine/tdpartner.chance_prop) must never look like a game missed.
    played: dict = {}
    for club, name, wks in _played(getattr(slate, "props", None)):
        played.setdefault(club, {}).setdefault(name, set()).update(wks)
    for g in getattr(slate, "games", None) or []:
        lineup = getattr(g, "lineup", None) or {}
        g.first_back = {}
        for t in (g.home, g.away):
            have = set(weeks.get(_team(t)) or ())
            snaps = set((lineup.get(t) or {}).get("weeks") or ())
            if snaps:
                have &= snaps
            g.first_back[t] = {"weeks": sorted(have), "listed": by_club.get(_team(t)) or {},
                               "played": {n: sorted(w) for n, w in (played.get(_team(t)) or {}).items()}}
    out: dict = {}
    for p in getattr(slate, "props", None) or []:
        g = next((x for x in slate.games if p.team in (x.home, x.away) and p.opponent in (x.home, x.away)), None)
        if g is not None and missed(p, g):
            out.setdefault(p.team, set()).add(p.player)
    return {t: sorted(v) for t, v in out.items()}


def _played_and_gone(prop, game) -> tuple:
    """(the weeks the player played this season, the club's weeks after the last of them): the prop's own logs and
    every other prop's of the player's, as the build stamped them."""
    info = (getattr(game, "first_back", None) or {}).get(getattr(prop, "team", "")) or {}
    weeks = info.get("weeks") or []
    played = sorted({int(g.week) for g in (getattr(prop, "logs", None) or []) if not getattr(g, "prior", False)}
                    | set((info.get("played") or {}).get(_name(getattr(prop, "player", ""))) or ()))
    return played, ([w for w in weeks if w > played[-1]] if played and weeks else [])


def games_missed(prop, game) -> list:
    """The club's games before tonight after the player's last game this season, listed or not (engine/snapfall
    leaves a game back after MIN_MISSED of them to this module). [] on a game the NFL build never stamped."""
    return _played_and_gone(prop, game)[1]


def missed(prop, game) -> list:
    """The club's games the player missed before tonight (every week the club played after the player's last game
    this season, the prop's own logs and every other prop's of the player's, as the build stamped them) when
    tonight is a first game back: MIN_MISSED or more of them, the player on the club's injury report in one at
    least, MIN_GAMES played before. [] otherwise, and on a game the NFL build never stamped."""
    played, gone = _played_and_gone(prop, game)
    if len(played) < MIN_GAMES or len(gone) < MIN_MISSED:
        return []
    info = (getattr(game, "first_back", None) or {}).get(getattr(prop, "team", "")) or {}
    listed = set((info.get("listed") or {}).get(_name(getattr(prop, "player", ""))) or ())
    return gone if listed & set(gone) else []


def _why(prop, market: str, gone: list, mult: float) -> str:
    back, plain = MEASURED[market]
    gap = round((1 - back / plain) * 100)
    who = getattr(prop, "player", "") or "The player"
    many = f"{len(gone)} games" if len(gone) != 2 else "two games"
    return (f"First game back: {who} missed the club's last {many} on its injury report, and since 2017 starters in "
            f"a first game back came in about {gap}% under their usual {WORDS[market]} (measured) (×{mult:.2f})")


def effect(prop, game, sport: str = "nfl", form: float | None = None) -> tuple:
    """(multiplier, reason) for one prop: MULT for an NFL starter's measured market in a first game back (``form``
    is the projection's form, before the defence step, read against FLOOR), else (1.0, "")."""
    market = getattr(prop, "market", "")
    mult = MULT.get(market)
    if str(sport or "nfl") != "nfl" or not on() or mult is None:
        return 1.0, ""
    if str(getattr(prop, "position", "") or "").upper() not in POSITIONS[market]:
        return 1.0, ""
    if form is None or float(form) < FLOOR[market]:
        return 1.0, ""
    gone = missed(prop, game)
    return (mult, _why(prop, market, gone, mult)) if gone else (1.0, "")


def td_note(prop, game) -> str:
    """The touchdown row's caveat for a receiver, tight end or back who scores like a starter (this season's
    touchdown form at least FLOOR) in a first game back: measured, too noisy to price, so said and not in the chance.
    "" otherwise."""
    if not on() or str(getattr(prop, "position", "") or "").upper() not in POSITIONS["anytime_td"]:
        return ""
    now = [g for g in (getattr(prop, "logs", None) or []) if not getattr(g, "prior", False)]
    if len(now) < MIN_GAMES:
        return ""
    from .form import compute_form
    vals = [float(g.value) for g in now]
    if compute_form(now, sum(vals) / len(vals), None).mean < FLOOR["anytime_td"]:
        return ""
    gone = missed(prop, game)
    if not gone:
        return ""
    back, plain = MEASURED["anytime_td"]
    who = getattr(prop, "player", "") or "The player"
    many = f"{len(gone)} games" if len(gone) != 2 else "two games"
    return (f"First game back: {who} missed the club's last {many} on its injury report. Since 2017 starters in a "
            f"first game back scored about {round((1 - back / plain) * 100)}% fewer touchdowns than in an ordinary "
            f"game, too noisy to price, so it is not in this chance")
