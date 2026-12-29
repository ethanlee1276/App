"""The game report: every NFL game written out top to bottom, the way a reader reads it.

Ethan, 2026-10-19, of the outside research reports they had been pasting in
all season (Bucs @ Cowboys, Bills @ Rams and the rest): "I want our board
too kinda look like that when you click on a game. I want a full layed out
detailed explanation for every nfl game just like how the report is. Obv
keep out the prop picks but everything else it valuable information too
have typed out so the user can just read it."

WHAT IT IS. One report per game, built at the end of the NFL build from
what the board already holds, in the outside reports' order:

  short       The short version: the line, where the edges are, the soft
              spots, who could shine, who is out, the schedule, the sim
  changes     What changed since the report was first written: the line,
              the injury report, the forecast, the reads (engine/reportlog)
  facts       Kickoff, venue, records and recent results, head coaches,
              coordinator changes, rest, division
  meetings    When they last met: the scores, and the lines they were
              played at
  market      The spread, total and moneyline, what they imply, where they
              opened, the prediction markets and their money, our sim
  rankings    Both offenses against the other defense, rank by rank, and
              this season's scoreboard numbers
  identity    How each team plays: run rate, play action, motion, the
              target tree and the backfield; the coverage, the blitz, the box
  injuries    Who is out or questionable and what it opens; pulled props,
              a starting line down, a quarterback change, a traded player
  matchups    Who's guarding who: a verdict on every key player, the soft
              corner, and where each defense leaks and where it holds
  angles      The angles: where each defense has leaked to the players this
              offense has (context, measured not to predict a game: step AIK)
  trenches    Pass rush against protection; the run game against the front
  redzone     Touchdown rates both ways, trips, and who gets the chances
  context     Coaching and the schedule: rest, travel, body clock, prime
              time, division rematch, surface, altitude, the standings
  scripts     How the game could go: the script and the simulator's spread
              of outcomes
  watch       Players to watch: who could shine and who could struggle
  weather     Weather and venue
  before      Before kickoff: what to confirm and what would change this

WHAT IT IS NOT. No prop picks, as asked: no line, no price and no
probability on any player — not the scan's microscope, not the game plan's
plays, not a read's leaning markets. Three exceptions, each Ethan's own ask:
each game's parlays (`sec_parlays`, 2026-11-14), each read's own pick on its
side beside the read (`read_pick`, 2026-11-14: "it would not make any sense
to make players favoitable and breakout canidates and not give them
props"), and each team's touchdown chances ranked with their prices
(`td_chance_lines`, 2026-11-15: build his NFL Bet checking reports' way into
these — their reports rank who can score, with the chance and the price, next
to what the defense allows the position). The game
lines and the drive simulator's shares are the game's, and the report
says the simulator is a simulation, not a pick.

EVERY NUMBER IS THE BOARD'S. Nothing here is fetched or estimated: a
section whose inputs are missing is left out, and a sentence whose number
is missing is not written. The scan's units, corners, scheme, charting,
rush, red zone and season numbers (engine/gamescan); the reads and their
usage (`scan_reads`, paid); the game plan's script (`game_plans`); the
drive simulator (`g["sim"]`, engine/drivesim); the crowd and the money
(`g["crowd"]`, `g["money"]`); the opener (`g["line_open"]`); rest and
travel (`fatigue`); the standings (`playoff_picture`); recent results
(`team_recent`); quarterback changes (`qb_changes`); the defense-vs-
position ratings the props were priced against (the slate's
`defense.ratings`, passed in as ``allowed``); and the head coaches and
division from nflverse's cached schedule (engine/spots).

AND WHAT THE BOARD DOES NOT CARRY (Ethan, 2026-10-20: "I want you too
do all of it besides D"), read once per build by engine/reportdata and
this build's ideas file (engine/ideas): every key player's season and
last three games with his red-zone work (the game logs); the teams' last
meetings with the lines they were played at (the schedule file); the
practice report and how often a questionable man plays
(engine/practice); the role changes the detector sees (engine/
rolechange); the kicking air (engine/kickphysics); and the tempo,
turnovers and coaching calls off play-by-play (gamescan.season_numbers).

IT IS PAID. The reads are the paid half of the scan, so the reports ride
under their own top-level key, `game_reports`, on engine/gate.PAID_KEYS —
the paywall's strip does not descend into the rows of `games`.

Standard library only. Never raises out of `attach`.
"""
from __future__ import annotations

import copy

import argparse
import datetime as _dt
import json
import re as _re
import sys
from pathlib import Path

#: The board key the reports ride under (engine/gate.PAID_KEYS).
KEY = "game_reports"

#: Reading speed for the "about N minutes" line.
WORDS_A_MINUTE = 230

#: A rank gap this wide or wider is an edge — engine/gamescan's own bar
#: (max(EDGE_GAP, 30% of the league)), so the report and the scan agree.
EDGE_SHARE = 0.3

#: Who counts as a key player for the verdicts: the starting quarterback,
#: a back with this share of the carries, a receiver with this share of
#: the targets (engine/gamescan.key_players' floors).
KEY_CARRY_SHARE, KEY_TARGET_SHARE = 0.25, 0.12

#: A target tree lists receivers with this share or more; a backfield,
#: backs with this share of the carries or more.
TREE_SHARE, BACKFIELD_SHARE = 0.10, 0.10

#: WHO GETS THE BALL, IN COLOUR (Ethan, 2026-11-15, circling DET's "who gets
#: the ball thrown to him" line: "when we talk about player that get the
#: ball, we can make the letters of there name green or red depending on in
#: they are a breakout or favorite candidate or a unfavorable matchup"). A
#: named player's tone and words, from his matchup read in this game
#: (engine/gamescan.READS); js/report.js colours the name and opens his page.
NAME_TONE = {"breakout": ("up", "Breakout candidate"), "good": ("up", "Favorable matchup"),
             "neutral": ("", "Neutral matchup"), "tough": ("down", "Unfavorable matchup"),
             "avoid": ("down", "Unfavorable matchup — avoid")}

#: Where a defense leaks or holds against a position: a rank this close
#: to either end of the league (rank 1 gives up the most).
FUNNEL_RANKS = 6

#: The verdict words, from the scan's read (engine/gamescan.READS).
VERDICT = {"breakout": ("favorable", "FAVORABLE — breakout candidate"),
           "good": ("favorable", "FAVORABLE"),
           "neutral": ("neutral", "NEUTRAL"),
           "tough": ("unfavorable", "UNFAVORABLE"),
           "avoid": ("unfavorable", "UNFAVORABLE — avoid")}
#: A SPOT, NOT A MATCHUP (step ACW, 23 November 2026). A read the defence he faces had no vote in (the wind, the
#: points the lines expect, a teammate out: gamescan's ``spot``) says so, where its card's title reads "vs CIN's
#: coverage": the Commanders' tight end was UNFAVORABLE "vs CIN's coverage" on a 9 mph wind alone, beside the
#: Bengals giving up the 2nd-most yards to tight ends. And a read that pointed against what the defence gives up to
#: his own position is said as mixed (gamescan's ``mixed``).
VERDICT_SPOT = {"good": ("favorable", "FAVORABLE SPOT"), "tough": ("unfavorable", "TOUGH SPOT"),
                "avoid": ("unfavorable", "TOUGH SPOT — avoid")}
NAME_TONE_SPOT = {"good": ("up", "Favorable spot"), "tough": ("down", "Tough spot"),
                  "avoid": ("down", "Tough spot — avoid")}
MIXED_LABEL = ("neutral", "NEUTRAL — MIXED")


def verdict_of(r: dict) -> tuple:
    """(tone, label) for a read's card: a spot's and a mixed read's own words (VERDICT_SPOT, MIXED_LABEL)."""
    read = str((r or {}).get("read") or "")
    if (r or {}).get("mixed"):
        return MIXED_LABEL
    if (r or {}).get("spot") and read in VERDICT_SPOT:
        return VERDICT_SPOT[read]
    return VERDICT.get(read, ("neutral", "NEUTRAL"))


def tone_of(r: dict) -> tuple:
    """(tone, words) for a named player (NAME_TONE), a spot's own words (NAME_TONE_SPOT)."""
    read = str((r or {}).get("read") or "")
    if (r or {}).get("mixed"):
        return "", "Neutral matchup — the numbers point both ways"
    if (r or {}).get("spot") and read in NAME_TONE_SPOT:
        return NAME_TONE_SPOT[read]
    return NAME_TONE.get(read, ("", ""))


def mixed_line(r: dict) -> str:
    """The card's first line for a mixed read: both numbers, plainly — the
    defense's own number against the verdict (step ACW), or the read's first
    reason against our own pick the other way (matchpicks.settle_other_side,
    step ACZ)."""
    if not (r or {}).get("mixed"):
        return ""
    other = str(r.get("mixed_with") or "").split(" · ")[0].strip()
    if isinstance(r.get("mixed_pick"), dict):
        other = f"our number takes {_pick_words(r['mixed_pick'])}"
    return (f"The numbers point both ways: {r['mixed']}" + (f", but {other[:1].lower() + other[1:]}" if other else "")
            + " — so neither way")

#: Inactives post this long before kickoff.
INACTIVES_BEFORE_MIN = 90

#: The officials line, once: what refcheck.py measured (2026-10-17).
OFFICIALS = ("Officials: the referee is named late in the week. We tested 7,340 games, and the referee "
             "told us nothing the closing line didn't already, so the crew isn't part of this report.")

#: The rankings tables' rows: (unit, label, how the value prints). Short
#: labels — four columns have to fit a phone — with the long meanings in
#: the table's note (UNIT_NOTE).
UNIT_ROWS = (
    ("overall", "EPA a play", "epa"),
    ("passing", "Pass EPA", "epa"),
    ("rushing", "Rush EPA", "epa"),
    ("success", "Success rate", "pct"),
    ("explosive", "Big-play rate", "pct1"),
    ("pressure", "Pressure", "pct"),
    ("ypc", "Yards a carry", "num1"),
    ("third_down", "3rd-down rate", "pct"),
    ("redzone", "Red-zone TD%", "pct"),
    ("short", "Short throws", "num1"),
    ("mid", "Mid throws", "num1"),
    ("deep", "Deep throws", "num1"),
    # College's own (engine/gamescan.CFB_UNITS; the NFL has none of them).
    ("havoc", "Havoc rate", "pct1"),
    ("line", "Line yards", "num1"),
    ("stuff", "Stuff rate", "pct"),
)
CFB_UNIT_NOTE = ("EPA is expected points added a play (CFBD's PPA). Havoc is the share of plays that end in "
                 "a tackle for a loss, a sack, a takeaway or a pass defended; line yards credit the blockers "
                 "for a run's first yards; the stuff rate is runs stopped at or behind the line. Each cell shows "
                 "the number and its rank (1st is best). The Edge column names the side with a clear advantage.")
UNIT_NOTE = ("EPA is expected points added a play. Pressure is the rate the offense allows and the "
             "defense gets home. Throws are yards a target: short under 10 air yards, mid 10–19, "
             "deep 20+. Each cell shows the number and its rank (1st is best). The Edge column names the "
             "side with a clear advantage.")

#: This season's counting numbers (gamescan.season_numbers): (key, label,
#: how it prints).
NUMBER_ROWS = (
    ("pts_for", "Points a game", "num1"),
    ("pts_against", "Points allowed", "num1"),
    ("third_off", "3rd-down rate", "pct"),
    ("third_def", "3rd-down rate allowed", "pct"),
    ("rz_off", "Red-zone TD%", "pct"),
    ("rz_def", "Red-zone TD% allowed", "pct"),
    ("rush_allowed", "Rush yards allowed", "num1"),
    ("ypc_allowed", "Yards a carry allowed", "num1"),
    ("sacks", "Sacks a game", "num1"),
    ("run_rate", "Run rate", "pct"),
    ("giveaways", "Giveaways a game", "num1"),
    ("takeaways", "Takeaways a game", "num1"),
    ("to_margin", "Turnover margin", "signed0"),
)

#: Who a player's form line counts as (his position on the read).
FORM_GROUPS = {"QB": "qb", "RB": "rb", "FB": "rb", "WR": "rec", "TE": "rec"}

#: A form line says a player is running hot or cold when his last three
#: games' main number sits this far from the rest of his season (a share
#: of it, and at least the yards beside it), with two or more other games.
FORM_TREND_SHARE = 0.25
FORM_TREND_YDS = {"qb": 40.0, "rb": 15.0, "rec": 15.0}

#: The ideas file's sections the report reads (engine/ideas).
IDEAS = ("practice", "role", "kicks")

#: The defense-vs-position stats a funnel reads (engine/defensevs.STATS),
#: grouped by who they are about.
FUNNEL_GROUPS = (
    ("wide receivers", ("wr_rec_yds", "wr_rec", "wr_td")),
    ("tight ends", ("te_rec_yds", "te_rec", "te_td")),
    ("running backs on the ground", ("rb_rush_yds", "rb_td")),
    ("running backs as receivers", ("rb_rec_yds", "rb_rec")),
    ("quarterbacks passing", ("qb_pass_yds", "qb_pass_td")),
    ("quarterbacks running", ("qb_rush_yds",)),
)
FUNNEL_WORDS = {"wr_rec_yds": "receiving yards", "wr_rec": "catches", "wr_td": "touchdowns",
                "te_rec_yds": "receiving yards", "te_rec": "catches", "te_td": "touchdowns",
                "rb_rush_yds": "rushing yards", "rb_td": "touchdowns",
                "rb_rec_yds": "receiving yards", "rb_rec": "catches",
                "qb_pass_yds": "passing yards", "qb_pass_td": "passing touchdowns",
                "qb_rush_yds": "rushing yards"}

#: Who a funnel's yards go to, said after "gives up the most … to". The stat word already says rushing or
#: receiving (step AHY, 26 November 2026): "the third-fewest rushing yards to running backs on the ground" said it
#: twice, and the backs' touchdowns count the ones they catch too (defensevs.STATS "rb_td"), so "touchdowns to
#: running backs on the ground" was wrong.
FUNNEL_TO = {"running backs on the ground": "running backs", "running backs as receivers": "running backs",
             "quarterbacks passing": "quarterbacks", "quarterbacks running": "quarterbacks"}

SHELL_WORDS = {"COVER_0": "Cover 0", "COVER_1": "Cover 1", "COVER_2": "Cover 2",
               "COVER_3": "Cover 3", "COVER_4": "Cover 4 (quarters)", "COVER_6": "Cover 6",
               "2_MAN": "two-man", "COVER_9": "Cover 9", "PREVENT": "prevent"}


# --- small words ----------------------------------------------------------------------
def _ord(n) -> str:
    n = int(n)
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _f(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def _num(x, nd: int = 1) -> str:
    """12.0 → "12", 3.40 → "3.4": a figure as a person writes it."""
    v = _f(x)
    if v is None:
        return ""
    s = f"{v + 0.0 if round(v, nd) else 0.0:.{nd}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def _pct(x, nd: int = 0) -> str:
    v = _f(x)
    if v is None:
        return ""
    return f"{v * 100 if round(v * 100, nd) else 0.0:.{nd}f}%"


def a_pct(x, nd: int = 0) -> str:
    """"a 60%", "an 85%" — the article a percentage is read with (eight,
    eleven, eighteen and the eighties take "an")."""
    s = _pct(x, nd)
    return f"{'an' if s.startswith('8') or s.split('%')[0] in ('11', '18') else 'a'} {s}"


def _minus(s: str) -> str:
    """The true minus sign, the way the site prints a negative (trueMinus)."""
    return str(s).replace("-", "\u2212")


def _signed(x, nd: int = 2) -> str:
    """+0.19 / −0.18, and 0.00 for a figure that rounds to nothing: a sign
    on zero ("−0.00", "+0.00") reads as a fault."""
    v = _f(x)
    if v is None:
        return ""
    s = f"{v:+.{nd}f}"
    return s[1:] if float(s) == 0 else _minus(s)


def _fmt(x, how: str) -> str:
    """A table cell's figure: fixed decimals, so a column lines up."""
    v = _f(x)
    if v is None:
        return ""
    return {"epa": lambda: _signed(v, 2), "pct": lambda: _pct(v),
            "pct1": lambda: _pct(v, 1), "num1": lambda: f"{v:.1f}",
            "signed0": lambda: _signed(v, 0)}[how]()


def _odds(x) -> str:
    v = _f(x)
    if v is None or v == 0:
        return ""
    return _minus(f"{int(round(v)):+d}")


#: The heaviest price a pick is ever worth taking at (the board's cap;
#: Ethan's method: "Never recommend a leg worse than -250").
TAKE_CAP = -250


#: A PICK ON A MARKET WE CAN RANK BUT NOT PRICE (ZT; Ethan, 20 November 2026: "label the yardage
#: picks"). NFL rushing and receiving yards are shut (calibrate.SHUT_MARKETS: our number ranks who gets
#: the yards and has not beaten the book's line), as is any market whose fit ran off its range
#: (calibrate.is_reliable). The board still shows the likeliest number there; the report says what it is,
#: in the Most Likely page's words for the same row, and the record passes it by (reportbets.journal).
READ_ONLY = "A market we can rank but not price yet, so it isn't counted on the record"


def read_only(r) -> bool:
    """A player pick on a market we can rank but not price (READ_ONLY): the row's own flag, which the Most
    Likely board and the matchup picks set from calibrate.is_reliable. Never a game bet."""
    return isinstance(r, dict) and r.get("bettable") is False and r.get("kind") != "game"


def take_at(prob) -> str:
    """The price a pick is worth taking at — "−163 or better" — from our
    chance (its fair price), never heavier than TAKE_CAP: the method's
    "maximum playable price" on every pick (Ethan's NFL Bet checking
    project, rule 21). "" without a chance."""
    p = _f(prob)
    if p is None or not 0.0 < p < 1.0:
        return ""
    fair = -100.0 * p / (1.0 - p) if p >= 0.5 else 100.0 * (1.0 - p) / p
    return f"{_odds(max(fair, TAKE_CAP))} or better"


def _implied(x):
    """American odds → the chance they imply, vig included."""
    v = _f(x)
    if v is None or v == 0:
        return None
    return (-v) / (-v + 100.0) if v < 0 else 100.0 / (v + 100.0)


def _join(items, last: str = "and") -> str:
    items = [str(i) for i in items if i]
    if len(items) <= 1:
        return items[0] if items else ""
    return f"{', '.join(items[:-1])} {last} {items[-1]}"


def _plural(n, one: str, many: str | None = None) -> str:
    return f"{_num(n, 1)} {one if float(n) == 1 else (many or one + 's')}"


def _sentence(text: str) -> str:
    text = str(text or "").strip()
    if not text:
        return ""
    return text if text[-1] in ".!?" else text + "."


def _team_names() -> dict:
    """{abbr: nickname} off the Odds API's full names ("Detroit Lions" →
    "Lions"); {} when that table cannot be read — the abbreviation stands."""
    try:
        from .sources.oddsapi import TEAM_ABBR
    except Exception:                                        # noqa: BLE001
        return {}
    return {abbr: full.rsplit(" ", 1)[-1] for full, abbr in TEAM_ABBR.items()}


# --- the context every section reads --------------------------------------------------
def _season_of(result: dict, g: dict | None = None) -> int:
    """The NFL season a board is for: its date ("2026-W7"), else the game's
    (a January game belongs to the season before)."""
    for d in (str((result or {}).get("date") or ""), str((g or {}).get("date") or "")):
        try:
            y = int(d[:4])
        except ValueError:
            continue
        return y - 1 if "-W" not in d and d[5:7] in ("01", "02") else y
    return _dt.date.today().year


def _week_of(result: dict) -> int | None:
    """The NFL week a board is for, off its date ("2026-W07"); None when
    the date is a day (a mid-week rebuild reads every week played)."""
    d = str((result or {}).get("date") or "")
    try:
        return int(d.split("-W", 1)[1]) if "-W" in d else None
    except ValueError:
        return None


class Ctx:
    """One game and everything on the board about it."""

    def __init__(self, g: dict, result: dict, allowed: dict | None = None,
                 sched=None, staff: dict | None = None, names: dict | None = None,
                 form: dict | None = None, meetings: list | None = None, ideas: dict | None = None,
                 sport: str = "nfl", meta: dict | None = None, changes: dict | None = None,
                 grades: dict | None = None, angles: dict | None = None, conn=None):
        self.g = g
        # The build's history connection, for what only the database knows
        # (our team ratings' own chance, `ratings_chance`); None in a test.
        self.conn = conn
        # Which of our ratings that chance came from, where the model says
        # (engine/slipgame: "adjusted" for college basketball's own, step AET).
        self.ratings_kind = None
        # This season's leak tables (engine/angles.nfl_tables), the NFL's.
        self.angle_tables = angles or {}
        # Our grades (engine/grades), the NFL's: {kind: {(team, name): grade}}.
        self.grades = grades or {}
        self.sport = sport
        # What a game is scored in: "point(s)", "run(s)", "goal(s)".
        self.score_word = {"mlb": "run", "nhl": "goal"}.get(sport, "point")
        self.score_words = self.score_word + "s"
        # What moved since the report was first written (engine/reportlog).
        self.changes = changes
        # What the build knows about the game and the board leaves off
        # (college: neutral site, conference game, week).
        self.meta = meta or {}
        self.form = form or {}
        self.meetings = meetings or []
        self.ideas = ideas or {}
        self.season = _season_of(result, g)
        self.result = result or {}
        self.away, self.home = str(g.get("away") or ""), str(g.get("home") or "")
        self.teams = (self.away, self.home)
        # Ethan's featured games (engine/featured): a Lions game, a Thursday
        # night, a Monday night — [] for every other game.
        from .featured import of_game
        self.featured = of_game(g, sport)
        self.opp = {self.away: self.home, self.home: self.away}
        self.scan = g.get("scan") or {}
        self.units = self.scan.get("units") or {}
        reads = (self.result.get("scan_reads") or {}).get(f"{self.away}@{self.home}") or {}
        self.reads = [r for r in reads.get("players") or [] if isinstance(r, dict)]
        # Our pass-or-run read of each side (engine/passrun), the paid half's.
        self.passrun_reads = reads.get("passrun") if isinstance(reads.get("passrun"), dict) else {}
        self.plan = next((p for p in self.result.get("game_plans") or []
                          if isinstance(p, dict) and p.get("away") == self.away
                          and p.get("home") == self.home), None) or {}
        self.allowed = allowed or {}
        self.sched = sched
        self.staff = staff or {}
        # A league's own names (step AHY): built with none, a college game's IND read "the Colts" off the NFL's.
        self.names = names if names is not None else (_team_names() if sport in ("nfl", "", None) else {})
        n_teams = int((self.scan.get("method") or {}).get("teams") or self.scan.get("n_teams") or 32)
        self.n_teams = n_teams
        try:
            from .gamescan import EDGE_GAP
        except Exception:                                    # noqa: BLE001
            EDGE_GAP = 10
        self.gap_bar = max(EDGE_GAP, round(n_teams * EDGE_SHARE))
        self.sched_row = self._sched_row()
        # WHO MAY NOT PLAY (engine/availability, 2026-11-14; Ethan: an injured
        # player was still "could have a big day", in every sport). A man
        # ruled out or doubtful has no read on the page; a questionable one,
        # or one with no line in his team's last game, keeps his read,
        # marked, and stays out of the short version.
        try:
            from .availability import annotate
            self.reads = annotate(self)
        except Exception:                                    # noqa: BLE001
            pass

    def name(self, team: str) -> str:
        return self.names.get(team, team)

    def poss(self, team: str) -> str:
        """The team's possessive: most nicknames are plural ("Lions'")."""
        n = self.name(team)
        return f"{n}'" if n.endswith("s") else f"{n}'s"

    def unit(self, team: str, side: str, unit: str) -> dict:
        return ((self.units.get(team) or {}).get(side) or {}).get(unit) or {}

    def rank(self, team: str, side: str, unit: str):
        return self.unit(team, side, unit).get("rank")

    def reads_for(self, team: str) -> list:
        return [r for r in self.reads if r.get("team") == team]

    def _sched_row(self):
        if self.sched is None:
            return None
        try:
            day = self.g.get("date")
            return (self.sched.game(home=self.home, away=self.away, day=day)
                    or self.sched.playoff_game(self.home, self.away, day))
        except Exception:                                    # noqa: BLE001
            return None


def _usage(r: dict) -> dict:
    return r.get("usage") or {}


def _is_key(r: dict) -> bool:
    pos = str(r.get("pos") or "").upper()
    u = _usage(r)
    if pos == "QB":
        return (u.get("snap_pct") or 0) >= 0.5
    if pos in ("RB", "FB"):
        return (u.get("carry_share") or 0) >= KEY_CARRY_SHARE
    if pos in ("WR", "TE"):
        return (u.get("tgt_share") or 0) >= KEY_TARGET_SHARE
    return False


def _volume(r: dict) -> float:
    u = _usage(r)
    return max(float(u.get("tgt_share") or 0), float(u.get("carry_share") or 0),
               1.0 if str(r.get("pos") or "").upper() == "QB" else 0.0)


def _caught(u: dict) -> tuple:
    """("targets", per game) — or ("catches", per game) where the share is
    of the catches (college logs no targets: engine/gamescan.cfb_usage)."""
    if u.get("share_of") == "catches":
        return "catches", u.get("rec_pg")
    return "targets", u.get("targets_pg")


def _role_line(r: dict) -> str:
    """"31% of the targets (10.8 a game)" — his work, in one phrase."""
    u = _usage(r)
    pos = str(r.get("pos") or "").upper()
    word, per = _caught(u)
    if pos in ("RB", "FB") and u.get("carry_share"):
        bits = [f"{_pct(u['carry_share'])} of the carries ({_num(u.get('carries_pg'))} a game)"]
        if (u.get("tgt_share") or 0) >= 0.08:
            bits.append(f"{_pct(u['tgt_share'])} of the {word}")
        return ", ".join(bits)
    if pos in ("WR", "TE") and u.get("tgt_share"):
        return f"{_pct(u['tgt_share'])} of the {word} ({_num(per)} a game)"
    if pos == "QB":
        # A QUARTERBACK'S WORK, his legs with it when he runs (Ethan,
        # 2026-11-12: "we should have QB rushing yards in the matchup report
        # as well"; engine/gamescan.QB_RUNS_CARRIES).
        from .gamescan import QB_RUNS_CARRIES, QB_RUNS_YDS
        bits = [f"{_num(u['attempts_pg'])} pass attempts a game"] if u.get("attempts_pg") else []
        cpg, ypg = float(u.get("carries_pg") or 0), float(u.get("rush_yds_pg") or 0)
        if cpg >= QB_RUNS_CARRIES or ypg >= QB_RUNS_YDS:
            bits.append(f"{_num(cpg)} carries for {_num(ypg, 0)} rushing yards a game")
        return ", ".join(bits)
    return ""


# --- a player's form (engine/reportdata.player_form) ---------------------------------
#: nflverse's week numbers past the regular season, by its length.
PLAYOFF_WEEKS = {19: "wild-card round", 20: "divisional round", 21: "conference title game",
                 22: "Super Bowl"}


def _n(x) -> int:
    return int(round(float(x or 0)))


def _count(n, one: str, many: str | None = None) -> str:
    n = _n(n)
    return f"{n:,} {one if n == 1 else (many or one + 's')}"


def day_label(day: str, season: int, current: int) -> str:
    """College's games go by their date: "Oct. 18", or "Jan. 20, 2026"
    for a game of another season (a bowl in January belongs to the one
    before it)."""
    try:
        d = _dt.date.fromisoformat(str(day)[:10])
    except ValueError:
        return str(day)
    return f"{d.strftime('%b')}. {d.day}" + ("" if int(season) == int(current) else f", {d.year}")


def week_label(season: int, week: int, current: int) -> str:
    """"Wk 5" this season; "2025 wk 13" or "2025 wild-card round" before."""
    reg = 18 if int(season) >= 2021 else 17
    if int(week) > reg:
        name = PLAYOFF_WEEKS.get(int(week) + (1 if reg == 17 else 0), "playoffs")
        return f"{season} {name}"
    return f"Wk {week}" if int(season) == int(current) else f"{season} wk {week}"


def form_game(group: str, g: dict) -> str:
    """One game's line, in a box score's words."""
    s = g.get("s") or {}
    bits = []
    if group == "qb":
        if s.get("pass_att") and "pass_cmp" in s:
            bits.append(f"{_n(s.get('pass_cmp'))} of {_n(s['pass_att'])}, {_count(s.get('pass_yds'), 'yd')}")
        else:
            bits.append(f"{_count(s.get('pass_att'), 'attempt')}, {_count(s.get('pass_yds'), 'yd')}"
                        if s.get("pass_att") else _count(s.get("pass_yds"), "yd"))
        bits.append(f"{_n(s.get('pass_td'))} TD" + (f", {_n(s.get('pass_int'))} INT" if "pass_int" in s else ""))
        if (s.get("rush_yds") or 0) >= 15 or s.get("rush_td"):
            car = s.get("rush_att") if s.get("rush_att") is not None else s.get("carries")
            bits.append((f"{_count(car, 'carry', 'carries')} for " if car else "")
                        + f"{_count(s.get('rush_yds'), 'rush yd')}"
                        + (f", {_n(s['rush_td'])} rush TD" if s.get("rush_td") else ""))
        return ", ".join(bits)
    if group == "rb":
        run = f"{_count(s.get('rush_att'), 'carry', 'carries')}, {_count(s.get('rush_yds'), 'yd')}"
        if s.get("rush_td"):
            run += f", {_n(s['rush_td'])} TD"
        out = run
        if s.get("receptions") or s.get("targets"):
            out += (f"; {_count(s.get('receptions'), 'catch', 'catches')}, {_count(s.get('rec_yds'), 'yd')}"
                    + (f", {_n(s['rec_td'])} TD" if s.get("rec_td") else ""))
        return out
    out = (f"{_count(s.get('receptions'), 'catch', 'catches')}"
           + (f" on {_count(s.get('targets'), 'target')}" if "targets" in s else "")
           + f", {_count(s.get('rec_yds'), 'yd')}")
    if s.get("rec_td"):
        out += f", {_n(s['rec_td'])} TD"
    return out


def form_season(group: str, t: dict) -> str:
    """A season's totals: "5 games: 98 carries, 512 yds (5.2 a carry) ..."."""
    s, n = t.get("s") or {}, int(t.get("games") or 0)
    if not n:
        return ""
    head = f"{_count(n, 'game')}: "
    if group == "qb":
        bits = [f"{_count(s.get('pass_yds'), 'yd')} ({_num((s.get('pass_yds') or 0) / n, 0)} a game)"]
        if s.get("pass_att") and "pass_cmp" in s:
            bits.append(f"{_pct((s.get('pass_cmp') or 0) / s['pass_att'])} completed")
        bits.append(f"{_n(s.get('pass_td'))} TD" + (f", {_n(s.get('pass_int'))} INT" if "pass_int" in s else ""))
        if (s.get("rush_yds") or 0) >= 50 or (s.get("rush_td") or 0) >= 2:
            car = s.get("rush_att") if s.get("rush_att") is not None else s.get("carries")
            bits.append((f"{_count(car, 'carry', 'carries')} for " if car else "")
                        + f"{_count(s.get('rush_yds'), 'rushing yd')}"
                        + (f" ({_num(s['rush_yds'] / n, 0)} a game)" if n else "")
                        + (f", {_n(s['rush_td'])} rushing TD" if s.get("rush_td") else ""))
        return head + ", ".join(bits)
    if group == "rb":
        out = f"{_count(s.get('rush_att'), 'carry', 'carries')}, {_count(s.get('rush_yds'), 'yd')}"
        if s.get("rush_att"):
            out += f" ({_num(s['rush_yds'] / s['rush_att'], 1)} a carry)"
        if s.get("rush_td"):
            out += f", {_n(s['rush_td'])} TD"
        if s.get("receptions"):
            out += (f"; {_count(s['receptions'], 'catch', 'catches')}, {_count(s.get('rec_yds'), 'yd')}"
                    + (f", {_n(s['rec_td'])} TD" if s.get("rec_td") else ""))
        return head + out
    out = (f"{_count(s.get('receptions'), 'catch', 'catches')}"
           + (f" on {_count(s.get('targets'), 'target')}" if "targets" in s else "")
           + f", {_count(s.get('rec_yds'), 'yd')} ({_num((s.get('rec_yds') or 0) / n, 0)} a game)")
    if s.get("rec_td"):
        out += f", {_n(s['rec_td'])} TD"
    return head + out


def _main_yds(group: str, s: dict) -> float:
    if group == "qb":
        return float(s.get("pass_yds") or 0)
    if group == "rb":
        return float(s.get("rush_yds") or 0) + float(s.get("rec_yds") or 0)
    return float(s.get("rec_yds") or 0)


MAIN_WORDS = {"qb": "passing yards", "rb": "yards from scrimmage", "rec": "receiving yards"}

#: A quarterback's red-zone carries are said from this many: two sneaks
#: are not a role.
QB_RZ_CARRIES = 4


def form_trend(group: str, f: dict, season: int) -> str:
    """"112 receiving yards a game over his last 3, up from 64 in his other
    3" — only when the gap clears FORM_TREND_SHARE and the yards."""
    t = f.get("season") or {}
    last = [g for g in f.get("games") or [] if g.get("season") == season]
    n_all = int(t.get("games") or 0)
    if len(last) < 3 or n_all - len(last) < 2:
        return ""
    recent = sum(_main_yds(group, g.get("s") or {}) for g in last) / len(last)
    total = _main_yds(group, t.get("s") or {})
    rest = (total - recent * len(last)) / (n_all - len(last))
    gap = recent - rest
    if abs(gap) < FORM_TREND_YDS[group] or abs(gap) < FORM_TREND_SHARE * max(rest, 1.0):
        return ""
    return (f"{_num(recent, 0)} {MAIN_WORDS[group]} a game over the last {len(last)}, "
            f"{'up' if gap > 0 else 'down'} from {_num(rest, 0)} in the other {n_all - len(last)}")


def form_rz(group: str, rz: dict) -> str:
    """His work inside the 20 this season, and his share of his team's."""
    if not rz:
        return ""
    team = rz.get("team") or ""
    bits = []
    car, tgt = _n(rz.get("rz_car")), _n(rz.get("rz_tgt"))
    if car >= {"rb": 1, "qb": QB_RZ_CARRIES}.get(group, 2):
        share = car / rz["team_rz_car"] if rz.get("team_rz_car") else None
        bits.append(f"{_count(car, 'carry', 'carries')} inside the 20 ({_n(rz.get('i5_car'))} inside the 5)"
                    + (f" — {_pct(share)} of {team}'s" if share else ""))
    if tgt and group != "qb":
        share = tgt / rz["team_rz_tgt"] if rz.get("team_rz_tgt") else None
        bits.append(f"{_count(tgt, 'target')} inside the 20 ({_n(rz.get('i10_tgt'))} inside the 10)"
                    + (f" — {_pct(share)} of {team}'s" if share else ""))
    rec = _n(rz.get("rz_rec"))
    if rec and group != "qb":
        share = rec / rz["team_rz_rec"] if rz.get("team_rz_rec") else None
        bits.append(f"{_count(rec, 'catch', 'catches')} inside the 20"
                    + (f" — {_pct(share)} of {team}'s" if share else ""))
    if not bits:
        caught = "catches" if "rz_rec" in rz else "targets"
        return f"No carries or {caught} inside the 20 this season" if group in ("rb", "rec") else ""
    return "; ".join(bits)


#: A board market and the logged numbers it settles on (a touchdown is
#: either kind).
HIT_MARKETS = {"receptions": ("receptions",), "rec_yds": ("rec_yds",), "rush_yds": ("rush_yds",),
               "rush_att": ("rush_att",), "pass_yds": ("pass_yds",), "pass_cmp": ("pass_cmp",),
               "pass_att": ("pass_att",), "pass_td": ("pass_td",), "anytime_td": ("rec_td", "rush_td"),
               "rush_rec_yds": ("rush_yds", "rec_yds"), "pass_rush_yds": ("pass_yds", "rush_yds")}
HIT_WORDS = {"receptions": "catches", "rec_yds": "receiving yards", "rush_yds": "rushing yards",
             "rush_att": "carries", "pass_yds": "passing yards", "pass_cmp": "completions",
             "pass_att": "pass attempts", "pass_td": "passing touchdowns", "anytime_td": "a touchdown",
             "rush_rec_yds": "rushing and receiving yards", "pass_rush_yds": "passing and rushing yards"}
#: His last games a hit line counts beside the season.
HIT_RECENT = 5


def _board_lines(c: "Ctx", player: str) -> list:
    """(market, side, line) for each number the board posts on him: its Most
    Likely picks and its Edge picks, once each."""
    out, seen = [], set()
    for k in ("most_likely", "recommendations"):
        for row in c.result.get(k) or []:
            if not isinstance(row, dict) or row.get("player") != player:
                continue
            if k == "recommendations" and not row.get("recommended"):
                continue
            mk, line = row.get("market"), row.get("line")
            side = str(row.get("side") or "").upper()
            side = "OVER" if side in ("YES", "Y") else side
            if mk not in HIT_MARKETS or line is None or side not in ("OVER", "UNDER"):
                continue
            key = (mk, side, float(line))
            if key not in seen:
                seen.add(key)
                out.append(key)
    return out


def hit_lines(c: "Ctx", r: dict) -> list:
    """"Over 46.5 receiving yards: 5 of 8 games this season, 4 of his last
    5" — for each number the board posts on him, how often his own games
    cleared it (Ethan's reports: "SBR has him over 46.5 in 62% of games")."""
    log = (c.form.get(r.get("player")) or {}).get("log") or []
    if len(log) < 3:
        return []
    out = []
    for mk, side, line in _board_lines(c, r.get("player")):
        vals = [sum(float((g.get("s") or {}).get(m) or 0.0) for m in HIT_MARKETS[mk]) for g in log]
        hit = [(v > line) if side == "OVER" else (v < line) for v in vals]
        recent = hit[:HIT_RECENT]
        what = ("Scored" if mk == "anytime_td" and side == "OVER" else
                f"{'Over' if side == 'OVER' else 'Under'} {line:g} {HIT_WORDS[mk]}")
        out.append(f"{what}: {sum(hit)} of {len(hit)} games this season"
                   + (f", {sum(recent)} of the last {len(recent)}" if len(hit) > len(recent) else ""))
    return out


def season_log(group: str, log: list) -> str:
    """His season game by game, newest first: "Wk 9 PHI 5-43 (8) · Wk 7 HOU
    7-111" — catches-yards (targets) for a receiver, carries-yards for a
    back, completions/attempts-yards for a quarterback."""
    bits = []
    for g in log[:10]:
        s, wk = g.get("s") or {}, g.get("wk")
        head = (f"Wk {wk}" if isinstance(wk, int) else str(wk or "")[5:]) + (f" {g['opp']}" if g.get("opp") else "")
        if group == "qb":
            line = f"{_n(s.get('pass_cmp'))}/{_n(s.get('pass_att'))}-{_n(s.get('pass_yds'))}"
            if (s.get("rush_yds") or 0) >= 15:
                line += f", {_n(s.get('rush_yds'))} rush"
        elif group == "rb":
            line = f"{_n(s.get('rush_att'))}-{_n(s.get('rush_yds'))}"
            if s.get("receptions"):
                line += f", {_n(s.get('receptions'))}-{_n(s.get('rec_yds'))} rec"
        else:
            line = f"{_n(s.get('receptions'))}-{_n(s.get('rec_yds'))}" + (
                f" ({_n(s.get('targets'))})" if s.get("targets") is not None else "")
        td = _n(s.get("rec_td")) + _n(s.get("rush_td")) + (_n(s.get("pass_td")) if group == "qb" else 0)
        bits.append(f"{head} {line}" + (f", {td} TD" if td else ""))
    return " · ".join(bits)


def form_lines(c: "Ctx", r: dict) -> list:
    """[[label, [lines]]] for the player's card: this season (or last,
    when he has not played in this one), his last three games, a trend
    when there is one, and his red-zone work. [] without his logs."""
    f = c.form.get(r.get("player")) or {}
    group = FORM_GROUPS.get(str(r.get("pos") or "").upper())
    if not f or not group:
        return []
    out = []
    if f.get("season"):
        line = form_season(group, f["season"])
        if line:
            out.append(["This season", [line]])
    elif f.get("last_season"):
        line = form_season(group, f["last_season"])
        if line:
            out.append(["Last season", [line + " — none yet this season"]])
    games = []
    for g in f.get("games") or []:
        opp = g.get("opp") or ""
        when = (week_label(g["season"], g["week"], c.season) if g.get("week") is not None
                else day_label(g.get("day"), g["season"], c.season))
        # College's school codes read poorly; its opponents go by name.
        opp = c.name(opp) if opp and c.sport != "nfl" else opp
        games.append(f"{when} {'at' if g.get('where') == 'away' else 'vs'} {opp}: "
                     f"{form_game(group, g)}".replace(" vs :", ":"))
    if games:
        out.append([f"Last {len(games)}", games])
    trend = form_trend(group, f, c.season)
    if trend:
        out.append(["Lately", [trend]])
    # OUR GRADE (engine/grades): his season against his position's, from
    # free numbers — where the research docs quoted PFF's.
    from .grades import of as _grade_of, words as _grade_words
    graded = _grade_words(_grade_of(c.grades, r.get("team"), r.get("player"), r.get("pos")))
    if graded:
        out.append(["Our grade", [graded]])
    if (f.get("season") or {}).get("games", 0) >= 2:
        rz = form_rz(group, f.get("rz") or {})
        if rz:
            out.append(["Red zone", [rz]])
    # HIS SEASON GAME BY GAME, and how often it clears the board's numbers.
    log = f.get("log") or []
    if len(log) > len(f.get("games") or []):
        line = season_log(group, log)
        if line:
            out.append(["Game log", [line]])
    hits = hit_lines(c, r)
    if hits:
        out.append(["At the board's numbers", hits])
    return out


# --- the sections ---------------------------------------------------------------------
def _p(text):
    text = _sentence(text)
    return {"type": "p", "text": text} if text else None


def _list(items):
    items = [_sentence(i) for i in items if i]
    return {"type": "list", "items": items} if items else None


def _claimed_list(pairs):
    """A list whose lines carry what a finished game grades them by
    (engine/reportgrade): ``pairs`` is [(line, claim or None)], and the block
    keeps `claims`, one a line, beside its items — a line and its claim are
    dropped together, so the two never fall out of step."""
    kept = [(_sentence(t), cl) for t, cl in pairs or [] if t]
    if not kept:
        return None
    out = {"type": "list", "items": [t for t, _cl in kept]}
    if any(cl for _t, cl in kept):
        out["claims"] = [cl for _t, cl in kept]
    return out


def name_tones(c: "Ctx", team: str, players) -> dict:
    """{name: {"tone": "up" | "down" | "", "label": words}} for each of
    ``players`` (names, or rows with a "player") who has a read for
    ``team`` in this game (NAME_TONE). A player ruled out or doubtful has
    no read on the page (engine/availability), so his name stays plain."""
    from .availability import _key
    reads = {_key(r.get("player")): r for r in c.reads_for(team) if r.get("player")}
    out = {}
    for p in players or []:
        name = str((p.get("player") if isinstance(p, dict) else p) or "")
        r = reads.get(_key(name)) if name else None
        tone, label = tone_of(r) if r else ("", "")
        if label:
            out[name] = {"tone": tone, "label": label}
    return out


def _h(text):
    return {"type": "h", "text": text} if text else None


#: A listing's status as a sentence says it (step AEC): the feeds' short codes read as words, never "— ir".
STATUS_WORDS = {"ir": "on injured reserve", "pup": "on the PUP list", "nfi": "on the non-football injury list",
                "susp": "suspended", "o": "out", "d": "doubtful", "q": "questionable"}


def status_words(status) -> str:
    """"on injured reserve" for "IR"; any other status as it is, in lower case."""
    s = str(status or "").strip().lower()
    return STATUS_WORDS.get(s, s)


def is_neutral(c) -> bool:
    """A game at a neutral site, however its league's board says it: football's ``neutral_site``, basketball's
    ``neutral`` (nba_build: college's tournaments and showcases), on the game or in the build's meta. College
    basketball's reports read only football's key, so a Maui or Bahamas game was "at home" for its listed home side
    (step AED, 24 November 2026)."""
    g, meta = getattr(c, "g", None) or {}, getattr(c, "meta", None) or {}
    return bool(g.get("neutral_site") or g.get("neutral") or meta.get("neutral_site") or meta.get("neutral"))


def _section(key: str, title: str, blocks) -> dict | None:
    blocks = [b for b in blocks if b]
    return {"key": key, "title": title, "blocks": blocks} if blocks else None


def kickoff_words(date: str, kickoff: str) -> str:
    """"Sunday, Oct. 25, 4:25 PM ET" from the board's date and ET kickoff —
    or from a UTC stamp, which is how college's feed writes a kickoff."""
    if "T" in str(kickoff or ""):
        try:
            from .sources.cfbdata import to_eastern
            et = to_eastern(str(kickoff))
        except Exception:                                    # noqa: BLE001
            et = None
        if et is None:
            kickoff = ""
        else:
            date, kickoff = et.date().isoformat(), f"{et.hour:02d}:{et.minute:02d}"
    try:
        d = _dt.date.fromisoformat(str(date)[:10])
    except ValueError:
        return ""
    day = f"{d.strftime('%A')}, {d.strftime('%b')}. {d.day}"
    try:
        hh, mm = (int(x) for x in str(kickoff).split(":")[:2])
    except ValueError:
        return day
    return f"{day}, {_clock(hh, mm)} ET"


def _clock(hh: int, mm: int) -> str:
    return f"{(hh % 12) or 12}:{mm:02d} {'PM' if hh >= 12 else 'AM'}"


#: Baseball's and hockey's spread is a fixed line a run or a goal and a
#: half wide, not the expected margin: said by its name, and no team
#: totals are read off it.
FIXED_LINES = {"mlb": "run line", "nhl": "puck line"}


def line_words(c: Ctx) -> str:
    """"DET by 3 at home, total 52.5" — the favorite, the margin, the total;
    "PHI −1.5 on the run line, total 9.5" where the spread is a fixed line."""
    g = c.g
    sp, tot = _f(g.get("spread")), _f(g.get("total"))
    bits = []
    fixed = FIXED_LINES.get(c.sport)
    if sp is not None and fixed:
        if sp:
            fav = c.home if sp < 0 else c.away
            bits.append(f"{fav} −{_num(abs(sp))} on the {fixed}")
    elif sp is not None:
        if sp == 0:
            bits.append("a pick'em")
        else:
            fav = c.home if sp < 0 else c.away
            where = (" (neutral site)" if is_neutral(c) else
                     " at home" if fav == c.home else " on the road")
            bits.append(f"{fav} by {_num(abs(sp))}{where}")
    if tot is not None:
        bits.append(f"total {_num(tot)}")
    return ", ".join(bits)


def implied_points(c: Ctx) -> dict:
    """{team: points the spread and total imply}, or {} — and {} where the
    spread is a fixed line (FIXED_LINES), which implies no margin."""
    sp, tot = _f(c.g.get("spread")), _f(c.g.get("total"))
    if sp is None or tot is None or c.sport in FIXED_LINES:
        return {}
    return {c.home: (tot - sp) / 2.0, c.away: (tot + sp) / 2.0}


def ml_chances(c: Ctx) -> dict:
    """{team: the moneyline's chance with the vig taken out}, or {}."""
    ph, pa = _implied(c.g.get("home_ml")), _implied(c.g.get("away_ml"))
    if ph is None or pa is None or ph + pa <= 0:
        return {}
    return {c.home: ph / (ph + pa), c.away: pa / (ph + pa)}


def _edges(c: Ctx) -> list:
    return [e for e in c.scan.get("edges") or [] if isinstance(e, dict)]


def edge_words(c: Ctx, e: dict) -> str:
    """"GB's passing game (4th) against DET's pass defense (22nd) — edge GB"."""
    unit = e.get("unit")
    off_w, def_w = {
        "passing": ("passing game", "pass defense"), "rushing": ("run game", "run defense"),
        "explosive": ("big-play offense", "big-play defense"),
        "pressure": ("pass protection", "pass rush"), "overall": ("offense", "defense"),
    }.get(unit, (e.get("label") or unit or "offense", "defense"))
    off, dfn = e.get("off"), e.get("def")
    gap = e.get("gap") or 0
    who = off if gap > 0 else dfn
    return (f"{off}'s {off_w} ({_ord(e['off_rank'])}) against {dfn}'s {def_w} "
            f"({_ord(e['def_rank'])}) — edge {who}")


def sec_facts(c: Ctx) -> dict | None:
    g = c.g
    items = []
    when = kickoff_words(g.get("date"), g.get("kickoff"))
    if when:
        items.append(f"Kickoff: {when}")
    rec = ((c.result.get("playoff_picture") or {}).get("teams") or {})

    def record(t):
        r = rec.get(t) or {}
        if r.get("wins") is None or r.get("losses") is None:
            return ""
        s = f"{int(r['wins'])}-{int(r['losses'])}"
        return s + (f"-{int(r['ties'])}" if r.get("ties") else "")
    ra, rh = record(c.away), record(c.home)
    neutral = is_neutral(c)

    def ranked(t, side):
        rank = g.get(f"{side}_rank")
        return f"No. {int(rank)} {c.name(t)}" if isinstance(rank, (int, float)) and 0 < rank <= 25 else c.name(t)
    items.append(f"{ranked(c.away, 'away')}{f' ({ra})' if ra else ''} at {ranked(c.home, 'home')}"
                 f"{f' ({rh})' if rh else ''}" + (" — a neutral site" if neutral else ""))
    if (c.sched_row or {}).get("round"):
        from .spots import ROUNDS
        items.append({"SB": "The Super Bowl: the winner is the champion"}.get(
            c.sched_row["round"], f"Playoffs, {ROUNDS[c.sched_row['round']]}: the loser's season is over"))
    st = g.get("stadium") or {}
    venue = st.get("name") or g.get("venue") or ""
    if venue and c.sport == "cfb":
        items.append(f"Venue: {venue}" + (" — indoors" if g.get("indoor") else ""))
        venue = ""
    if venue:
        roof = {"dome": "a fixed dome", "closed": "roof closed", "open": "roof open",
                "retractable": "a retractable roof", "outdoors": "outdoors"}.get(
            str(g.get("roof") or st.get("roof") or "").lower(), "")
        # Abroad the schedule carries the home team's own surface, not the
        # ground's (nflverse), so the report says nothing rather than that.
        surface = "" if st.get("abroad") else str(g.get("surface") or st.get("surface") or "").replace("_", " ")
        alt = _f(st.get("altitude_ft"))
        bits = [b for b in (roof, surface and f"{surface} surface",
                            alt and alt >= 1000 and f"{int(alt):,} feet up") if b]
        items.append(f"Venue: {venue}" + (f" — {', '.join(bits)}" if bits else ""))
    recent = c.result.get("team_recent") or {}
    for t in c.teams:
        games = [x for x in recent.get(t) or [] if isinstance(x, dict)][:3]
        res = [f"{'W' if x.get('won') else 'L' if x.get('won') is False else 'T'} "
               f"{_num(x.get('scored'), 0)}-{_num(x.get('allowed'), 0)} "
               f"{'vs' if x.get('home') else 'at'} {x.get('opponent')}"
               for x in games if x.get("scored") is not None and x.get("allowed") is not None]
        if res:
            span = "last game" if len(res) == 1 else f"last {len(res)} games"
            items.append(f"{c.name(t)}' {span}: {'; '.join(res)}"
                         if c.name(t).endswith("s") else f"{c.name(t)}'s {span}: {'; '.join(res)}")
    coaches = []
    if c.sched_row is not None:
        try:
            from .spots import head_coach
            coaches = [(t, head_coach(c.sched, c.sched_row, t, c.staff)) for t in c.teams]
        except Exception:                                    # noqa: BLE001
            coaches = []
    named = [f"{c.name(t)}: {who}" for t, who in coaches if who]
    if named:
        items.append(f"Head coaches — {'; '.join(named)}")
    for t in c.teams:
        ch = (c.units.get(t) or {}).get("changed") or {}
        said = [w for side in ("off", "def") for w in ch.get(side) or []]
        if said:
            items.append(f"{c.name(t)}: {_join(sorted(set(said)))}")
    if c.sched_row is not None and c.sched_row.get("div"):
        items.append("A division game")
    hc, ac = str(g.get("home_conference") or ""), str(g.get("away_conference") or "")
    if c.meta.get("conference_game"):
        items.append(f"A {hc} game" if hc and hc == ac else "A conference game")
    elif hc and ac and hc != ac:
        items.append(f"Non-conference: {c.name(c.away)} ({ac}) against {c.name(c.home)} ({hc})")
    return _section("facts", "Game facts", [_list(items)])


def _rank_word(cell: dict, most: str, least: str) -> str:
    """"the most" for 1st, "3rd-most" in the top half, "4th-fewest" in the
    bottom half — a rank read from the near end."""
    try:
        r, of = int(cell.get("rank")), int(cell.get("of") or 0)
    except (TypeError, ValueError):
        return ""
    if of and r > (of + 1) // 2:
        r = of - r + 1
        return f"the {least}" if r == 1 else f"{_ord(r)}-{least}"
    return f"the {most}" if r == 1 else f"{_ord(r)}-{most}"


def meeting_line(m: dict) -> str:
    """"2025 week 13 at DET: GB won 31-24 · DET −2.5, GB covered · total 48.5, over"."""
    if m.get("round"):
        when = f"{m['season']} {m['round']}"
    elif m.get("week") is None and m.get("day"):
        try:
            d = _dt.date.fromisoformat(str(m["day"])[:10])
            when = f"{d.strftime('%b')}. {d.day}, {d.year}"
        except ValueError:
            when = str(m["day"])
    else:
        when = f"{m['season']} week {m['week']}"
    where = " (neutral site)" if m.get("neutral") else f" at {m['home']}"
    hs, as_ = _n(m.get("hs")), _n(m.get("as"))
    w = m.get("winner")
    if w:
        ws, ls = (hs, as_) if w == m["home"] else (as_, hs)
        score = f"{w} won {ws}-{ls}"
    else:
        score = f"tied {hs}-{as_}"
    bits = [f"{when}{where}: {score}"]
    sp = _f(m.get("spread_home"))
    if sp is not None:
        line = "a pick'em" if sp == 0 else f"{m['home'] if sp < 0 else m['away']} {_minus('-' + _num(abs(sp)))}"
        cov = m.get("covered")
        bits.append(line + (", a push" if cov == "push" else f", {cov} covered" if cov else ""))
    if _f(m.get("total")) is not None and m.get("ou"):
        bits.append(f"total {_num(m['total'])}, {'a push' if m['ou'] == 'push' else m['ou']}")
    return " · ".join(bits)


def sec_meetings(c: Ctx) -> dict | None:
    """When they last met (engine/reportdata.meetings): who won, who
    covered and whether it went over, at the lines it closed at."""
    ms = c.meetings
    if not ms:
        return None
    n = len(ms)
    wins = {t: sum(1 for m in ms if m.get("winner") == t) for t in c.teams}
    lead = max(c.teams, key=lambda t: wins[t])
    other = c.opp[lead]
    if n == 1:
        # ONE MEETING, SAID AS ONE (25 November 2026): "NE has won 1 of the
        # last 1 meeting; against the spread NE is 1-0; 0 went over the total
        # and 1 under".
        m = ms[0]
        head = (f"{m['winner']} won the last meeting" if m.get("winner") in c.teams
                else "The last meeting had no winner")
        if m.get("covered") in c.teams:
            head += f"; {m['covered']} covered"
        elif m.get("covered") == "push":
            head += "; the spread was a push"
        if m.get("ou") in ("over", "under"):
            head += f"; it went {m['ou']} the total"
        elif m.get("ou") == "push":
            head += "; the total was a push"
        ms_lined = []
    elif wins[lead] == wins[other]:
        head = f"The last {_plural(n, 'meeting')} are split {wins[lead]}-{wins[other]}"
        ms_lined = ms
    else:
        head = f"{lead} has won {wins[lead]} of the last {_plural(n, 'meeting')}"
        ms_lined = ms
    lined = [m for m in ms_lined if m.get("covered")]
    if lined:
        cov = {t: sum(1 for m in lined if m["covered"] == t) for t in c.teams}
        push = sum(1 for m in lined if m["covered"] == "push")
        best = max(c.teams, key=lambda t: cov[t])
        head += (f"; against the spread {best} is {cov[best]}-{cov[c.opp[best]]}"
                 + (f"-{push}" if push else ""))
    totals = [m for m in ms_lined if m.get("ou")]
    if totals:
        ov = sum(1 for m in totals if m["ou"] == "over")
        un = sum(1 for m in totals if m["ou"] == "under")
        head += f"; {ov} went over the total and {un} under"
    blocks = [_p(head), _list(meeting_line(m) for m in ms)]
    blocks += rematch_blocks(c, ms[0])
    # College's meetings are the history database's games (reportdata
    # .meetings_db), never nflverse's file — the note says whose they are.
    src = "nflverse's schedule file" if c.sport == "nfl" else "the games in our history database"
    blocks.append({"type": "note", "text": "Each line is the closing spread and total the game was played at "
                                           f"({src}); the newest meeting first."})
    return _section("meetings", "When they last met", blocks)


#: A rematch's box: this many of the board's key players a side.
REMATCH_N = 4


def rematch_blocks(c: Ctx, m: dict) -> list:
    """A same-season rematch (Ethan's Commanders–Giants report: "Week 5: 27-27
    OT tie. Winston threw 33/54 for 326 ... Nabers went 11-121-1 on 20
    targets ... What changed: McCarthy replaces Winston ... WAS lost McLaurin,
    Brown and Croskey-Merritt to IR ... The game moves to MetLife"): what the
    board's own players did in it, off their logs, and what has changed
    since — a quarterback who is not the one who played it, the men now on
    a reserve list, the other team's field."""
    if not m or c.sport != "nfl" or m.get("week") is None or int(m.get("season") or 0) != int(c.season or 0):
        return []
    wk = int(m["week"])
    lines, played_qb = [], {}
    for t in c.teams:
        mine = []
        for r in c.reads:
            if r.get("team") != t:
                continue
            log = (c.form.get(r.get("player")) or {}).get("log") or []
            g = next((x for x in log if x.get("wk") == wk), None)
            if not g:
                continue
            group = FORM_GROUPS.get(str(r.get("pos") or "").upper())
            if not group:
                continue
            mine.append((_volume(r), f"{r.get('player')} {form_game(group, {'s': g.get('s') or {}})}"))
        mine.sort(key=lambda x: -x[0])
        if mine:
            lines.append(f"{c.name(t)}: " + "; ".join(x[1] for x in mine[:REMATCH_N]))
    for r in c.reads:
        if str(r.get("pos") or "").upper() != "QB":
            continue
        log = (c.form.get(r.get("player")) or {}).get("log") or []
        played_qb[r.get("team")] = any(x.get("wk") == wk and (x.get("s") or {}).get("pass_att") for x in log)
    out = []
    if lines:
        out += [_h(f"When they met in week {wk}"), _list(lines)]
    changed = []
    for t in c.teams:
        qb = next((r.get("player") for r in c.reads if r.get("team") == t
                   and str(r.get("pos") or "").upper() == "QB"), None)
        if qb and played_qb.get(t) is False:
            # THE TEAM'S OWN GRAMMAR (step AHY): "starts for Lions", "Lions is without", "Lions's field".
            changed.append(f"{qb} starts for {team_np(c, t)} and did not throw a pass in that game")
        res = [x.get("player") for x in (c.scan.get("reserve") or {}).get(t) or [] if x.get("player")]
        if res:
            changed.append(f"{cap(team_np(c, t))} {team_be(c, t)} without {_join(res)}, on a reserve list now — "
                           f"check whether {'that player' if len(res) == 1 else 'they'} played in the first meeting")
    if m.get("home") and m["home"] != c.home and not m.get("neutral"):
        changed.append(f"The game moves to {team_owner(c, c.home)} field — the first was at "
                       f"{team_owner(c, m['home'])}")
    if changed:
        out += [_h("What has changed since"), _list(changed)]
    return out


def sec_market(c: Ctx) -> dict | None:
    g = c.g
    out = []
    lw = line_words(c)
    pts = implied_points(c)
    if lw:
        s = f"The line: {lw}"
        if pts:
            s += (f". That puts {c.home} at about {_num(pts[c.home])} {c.score_words} and "
                  f"{c.away} at about {_num(pts[c.away])}")
        out.append(_p(s))
    ml = ml_chances(c)
    if ml:
        fav = max(ml, key=ml.get)
        dog = c.opp[fav]
        out.append(_p(f"Moneyline: {fav} {_odds(g.get('home_ml' if fav == c.home else 'away_ml'))}, "
                      f"{dog} {_odds(g.get('home_ml' if dog == c.home else 'away_ml'))} — "
                      f"take out the book's cut and that gives {fav} {a_pct(ml[fav])} chance to win"))
    lo = g.get("line_open") or {}
    moves = []
    if lo:
        o_sp, mv = _f(lo.get("spread_home")), _f(lo.get("spread_move"))
        if o_sp is not None:
            opened = (f"{c.home} {_minus(_num(o_sp))}" if o_sp < 0 else f"{c.away} {_minus(_num(-o_sp))}"
                      if o_sp > 0 else "a pick'em")
            what = FIXED_LINES.get(c.sport, "spread")
            if mv:
                toward = c.home if mv < 0 else c.away
                moves.append(f"The {what} opened at {opened} and has moved {_num(abs(mv))} "
                             f"{c.score_word if abs(mv) == 1 else c.score_words} toward {toward}")
            else:
                moves.append(f"The {what} opened at {opened} and has not moved")
        o_tot, tmv = _f(lo.get("total")), _f(lo.get("total_move"))
        if o_tot is not None:
            moves.append(f"The total opened at {_num(o_tot)}" +
                         (f" and is {'up' if tmv > 0 else 'down'} {_num(abs(tmv))}" if tmv else
                          " and has not moved"))
        am = lo.get("against_money")
        if isinstance(am, dict) and am.get("toward") and am.get("money_on"):
            to = c.home if am["toward"] == "home" else c.away
            on = c.home if am["money_on"] == "home" else c.away
            moves.append(f"The line moved toward {to} while {_pct(am.get('money_share'))} of the "
                         f"prediction-market money sat on {on} — a move against the money")
        # THE TOTAL AGAINST THE MONEY (engine/lineopen.total_against_money):
        # Ethan's Commanders–Giants read, 43.5 to 40.5 with 70% on the over.
        ta = lo.get("total_against_money")
        if isinstance(ta, dict) and ta.get("toward") and ta.get("money_on"):
            moves.append(f"The total moved {_num(abs(_f(ta.get('delta')) or 0))} toward the {ta['toward']} while "
                         f"{_pct(ta.get('money_share'))} of the prediction-market money sat on the "
                         f"{ta['money_on']} — a move against the money, which often means the bigger bettors "
                         f"are on the {ta['toward']}")
    out.append(_list(moves))
    cr = g.get("crowd") or {}
    crowd = []
    venues = [(v, cr.get(k)) for v, k in (("Kalshi", "kalshi"), ("Polymarket", "polymarket"))
              if _f(cr.get(k)) is not None]
    if venues:
        crowd.append(f"Prediction markets give {c.home} " + _join(
            f"{a_pct(p)} chance on {v}" for v, p in venues))
    if _f(cr.get("books")) is not None and _f(cr.get("gap_pts")) is not None:
        gap = float(cr["gap_pts"])
        if abs(gap) >= 1:
            crowd.append(f"That is {_num(abs(gap))} points {'higher' if gap > 0 else 'lower'} on "
                         f"{c.home} than the sportsbooks ({_pct(cr['books'])})")
        else:
            crowd.append(f"The sportsbooks agree ({c.home} {_pct(cr['books'])})")
    for venue, key, what in (("Kalshi", "kalshi_home_cover", "covering"),
                             ("Polymarket", "poly_home_cover", "covering")):
        if _f(cr.get(key)) is not None:
            crowd.append(f"{venue} has {c.home} {what} at {_pct(cr[key])}")
    for venue, key in (("Kalshi", "kalshi_over"), ("Polymarket", "poly_over")):
        if _f(cr.get(key)) is not None:
            crowd.append(f"{venue} has the over at {_pct(cr[key])}")
    out.append(_list(crowd))
    money = g.get("money") or {}
    split = []
    for mk, word in (("ml", "moneyline"), ("spread", "spread"), ("total", "total")):
        s = money.get(mk)
        if not isinstance(s, dict):
            continue
        if mk == "total":
            a, b, an, bn = s.get("over"), s.get("under"), "the over", "the under"
        else:
            a, b, an, bn = s.get("home"), s.get("away"), c.home, c.away
        if _f(a) is None or _f(b) is None:
            continue
        side, share = (an, a) if float(a) >= float(b) else (bn, b)
        split.append(f"{_pct(share)} of the {word} money is on {side}"
                     + (f" (${int(round(float(s['usd']))):,} traded)" if _f(s.get("usd")) else ""))
    if split:
        venues_w = _join(money.get("venues") or []) or "the prediction markets"
        out.append(_p(f"On {venues_w}, {_join(split)}"))
    # THE SPORTSBOOK'S PUBLIC SPLITS (engine/splits; Ethan's D, 2026-10-24).
    from .splits import words as _split_words
    public = _split_words(((c.result.get("betting_splits") or {}).get(f"{c.away}@{c.home}")) or {},
                          c.home, c.away)
    if public:
        out.append(_p(public))
    sim = g.get("sim") or {}
    if _f(sim.get("p_home_win")) is not None:
        ph = float(sim["p_home_win"])
        # the lines the games were played at (the Sim Games' own, when the board's have moved since)
        sp = _f(sim.get("spread")) if _f(sim.get("spread")) is not None else _f(g.get("spread"))
        tot = _f(sim.get("total")) if _f(sim.get("total")) is not None else _f(g.get("total"))
        bits = [f"{c.home} won {_pct(ph)}"]
        if _f(sim.get("cover")) is not None and sp is not None and sp != 0:
            bits.append(f"covered {'−' if sp < 0 else '+'}{_num(abs(sp))} in {_pct(sim['cover'])}"
                        + (f" (a push in {_pct(sim['cover_push'])})"
                           if (_f(sim.get('cover_push')) or 0) >= 0.02 else ""))
        if _f(sim.get("over")) is not None and tot is not None:
            bits.append(f"the game went over {_num(tot)} in {_pct(sim['over'])}")
        times = f" {int(sim['trials']):,} times" if sim.get("trials") else ""
        out.append(_p(f"We simulated this game{times}, {sim_how(sim)}, from these lines and {sim_from(sim)}: "
                      f"{_join(bits)}. That's a simulation, not a pick"))
    if lw and not ml and not lo and not cr and not money:
        out.append(_p("No sportsbook moneyline was on the board for this game when it was built"))
    return _section("market", "The market", out)


def _rank_cell(u: dict, how: str) -> str:
    if not u or u.get("rank") is None:
        return "—"
    v = _fmt(u.get("value"), how)
    return f"{v} · {_ord(u['rank'])}" if v else _ord(u["rank"])


def _table_for(c: Ctx, off: str, dfn: str) -> dict | None:
    rows = []
    for unit, label, how in UNIT_ROWS:
        o, d = c.unit(off, "off", unit), c.unit(dfn, "def", unit)
        if o.get("rank") is None and d.get("rank") is None:
            continue
        edge = "—"
        if o.get("rank") is not None and d.get("rank") is not None:
            gap = int(d["rank"]) - int(o["rank"])
            edge = off if gap >= c.gap_bar else dfn if -gap >= c.gap_bar else "—"
        rows.append([label, _rank_cell(o, how), _rank_cell(d, how), edge])
    if not rows:
        return None
    return {"type": "table", "title": f"{c.name(off)} offense vs {c.name(dfn)} defense",
            "head": ["", f"{off} off", f"{dfn} def", "Edge"], "rows": rows, "rank_of": c.n_teams}


#: THE UNITS AT A GLANCE (2026-11-15; Ethan: "it still feels all cluttered
#: and hard to digest everything. maybe we can do charts too"): the rows the
#: edge is read on, as bars, before the tables that hold every number.
CHART_UNITS = ("passing", "rushing", "pressure", "redzone")


def _edge_chart(c: Ctx) -> dict | None:
    """Each offense against the defense it faces, unit by unit, as ranks a
    chart draws (js/report.js "matchbars"): longer is better, 1st longest."""
    labels = {u: label for u, label, _ in UNIT_ROWS}
    sides = []
    for off, dfn in ((c.away, c.home), (c.home, c.away)):
        rows = []
        for unit in CHART_UNITS:
            o, d = c.rank(off, "off", unit), c.rank(dfn, "def", unit)
            if o is None or d is None:
                continue
            gap = int(d) - int(o)
            edge = off if gap >= c.gap_bar else dfn if -gap >= c.gap_bar else ""
            rows.append({"label": labels.get(unit, unit), "off": int(o), "def": int(d), "edge": edge})
        if rows:
            sides.append({"off": off, "def": dfn, "rows": rows})
    if not sides:
        return None
    return {"type": "matchbars", "rank_of": c.n_teams, "sides": sides,
            "note": "Each bar is a rank: the longer it is, the better the unit, 1st the longest."}


def sec_rankings(c: Ctx) -> dict | None:
    # The season's own numbers stand without the unit ranks.
    blocks = [_table_for(c, c.away, c.home), _table_for(c, c.home, c.away)] if c.units else []
    for b in blocks:
        if b:
            b["fold"] = True               # every number, one tap under the chart
    chart = _edge_chart(c) if c.units else None
    if chart:
        blocks.insert(0, chart)
    if any(blocks):
        blocks.append({"type": "note", "text": CFB_UNIT_NOTE if c.sport == "cfb" else UNIT_NOTE})
    nums = c.scan.get("numbers") or {}
    if all(nums.get(t) for t in c.teams):
        rows = []
        for key, label, how in NUMBER_ROWS:
            a, h = (nums[c.away].get(key) or {}), (nums[c.home].get(key) or {})
            if _f(a.get("value")) is None and _f(h.get("value")) is None:
                continue
            cell = (lambda x: "—" if _f(x.get("value")) is None else
                    _fmt(x["value"], how) + (f" · {_ord(x['rank'])}" if x.get("rank") else ""))
            rows.append([label, cell(a), cell(h)])
        if rows:
            played = _join(f"{_plural(nums[t]['games'], 'game')} for {t}" for t in c.teams
                           if nums[t].get("games"))
            blocks.append({"type": "table", "title": "This season's numbers",
                           "head": ["", c.away, c.home], "rows": rows, "rank_of": c.n_teams,
                           "note": (f"Through {played}. " if played else "")
                                   + "Each rank is against the whole league; 1st is best."})
    u0 = c.units.get(c.home) or c.units.get(c.away) or {}
    if u0.get("blend") is not None and u0.get("games"):
        w = float(u0["blend"])
        adjusted = (c.scan.get("method") or {}).get("opponent_adjusted", c.sport != "cfb")
        blocks.append(_p(("The ranks are adjusted for the opponents each team has faced. " if adjusted else
                          f"The ranks are against all {c.n_teams} teams, not adjusted for opponents. ")
                         + f"After {_plural(u0['games'], 'game')}, each rank mixes {_pct(w)} this season with "
                         f"{_pct(1 - w)} last season, the blend that predicted best when we tested it. An edge "
                         f"means the two sides are {c.gap_bar} or more ranks apart"))
    edges = _edges(c)
    if edges:
        said = [edge_words(c, e) for e in edges[:4]]
        blocks.append(_p("The biggest gaps: " + "; ".join(said)))
    return _section("rankings", "How the units rank", blocks)


def tempo_line(c: Ctx, t: str) -> str:
    """Plays a game, seconds a snap and pass rate over expected, ranked
    (engine/gamescan.season_numbers off team_weeks)."""
    n = (c.scan.get("numbers") or {}).get(t) or {}
    bits = []
    pg, pc, pr = n.get("plays_pg") or {}, n.get("pace") or {}, n.get("proe") or {}
    if _f(pg.get("value")) is not None:
        bits.append(f"runs {_num(pg['value'])} plays a game"
                    + (f" ({_rank_word(pg, 'most', 'fewest')})" if pg.get("rank") else ""))
    if _f(pc.get("value")) is not None:
        bits.append(f"snaps it every {_num(pc['value'])} seconds with the game in the balance"
                    + (f" ({_rank_word(pc, 'quickest', 'slowest')})" if pc.get("rank") else ""))
    if _f(pr.get("value")) is not None:
        v = float(pr["value"])
        bits.append(f"throws on {_pct(abs(v), 1)} {'more' if v >= 0 else 'fewer'} of its plays than the "
                    f"down, distance and score call for"
                    + (f" ({_rank_word(pr, 'most', 'fewest')} in the league)" if pr.get("rank") else ""))
    return f"Tempo: {t} {_join(bits)}" if bits else ""


def sec_identity(c: Ctx) -> dict | None:
    blocks = []
    nums = c.scan.get("numbers") or {}
    ch = c.scan.get("charting") or {}
    ch_off, ch_def = ch.get("offense") or {}, ch.get("defense") or {}
    scheme = c.scan.get("scheme") or {}
    season_ch, weeks = ch.get("season"), ch.get("weeks")
    sch_season = c.scan.get("scheme_season")
    for t in c.teams:
        lines = []
        tempo = tempo_line(c, t)
        if tempo:
            lines.append(tempo)
        rr = _f(((nums.get(t) or {}).get("run_rate") or {}).get("value"))
        o = ch_off.get(t) or {}
        style = []
        if rr is not None:
            style.append(f"runs the ball on {_pct(rr)} of plays")
        uses = []
        for key, words in (("play_action_rate", "play action on {} of dropbacks"),
                           ("motion_rate", "pre-snap motion on {} of plays"),
                           ("screen_rate", "screens on {} of plays"),
                           ("rpo_rate", "run-pass options on {} of plays"),
                           ("no_huddle_rate", "no huddle on {} of plays")):
            if _f(o.get(key)) is not None:
                uses.append(words.format(_pct(o[key])))
        if uses:
            uses[0] = "uses " + uses[0]
        style += uses
        if style:
            lines.append(f"On offense {t} {_join(style)}" +
                         (f" (charted, weeks 1–{weeks} of {season_ch})" if season_ch and weeks and o else ""))
        mine = c.reads_for(t)
        tree = sorted((r for r in mine if str(r.get("pos") or "").upper() in ("WR", "TE", "RB")
                       and (_usage(r).get("tgt_share") or 0) >= TREE_SHARE),
                      key=lambda r: -(_usage(r).get("tgt_share") or 0))
        if tree:
            word = _caught(_usage(tree[0]))[0]
            lines.append(("Who catches it: " if word == "catches" else "Who gets the targets: ")
                         + "; ".join(f"{r['player']} ({r.get('pos')}) {_pct(_usage(r)['tgt_share'])} of the "
                                     f"{word}" + (f", {_num(_caught(_usage(r))[1])} a game"
                                                  if _f(_caught(_usage(r))[1]) is not None else "")
                                     for r in tree[:5]))
        backs = sorted((r for r in mine if str(r.get("pos") or "").upper() in ("RB", "FB", "QB")
                        and (_usage(r).get("carry_share") or 0) >= BACKFIELD_SHARE),
                       key=lambda r: -(_usage(r).get("carry_share") or 0))
        if backs:
            lines.append("Who carries it: " + "; ".join(
                f"{r['player']} ({r.get('pos')}) {_pct(_usage(r)['carry_share'])} of the carries"
                + (f", {_num(_usage(r).get('carries_pg'))} a game" if _f(_usage(r).get("carries_pg")) is not None
                   else "") for r in backs[:3]))
        d = scheme.get(t) or {}
        cov = []
        if _f(d.get("zone")) is not None and _f(d.get("man")) is not None:
            cov.append(f"plays zone {_pct(d['zone'])} of the time and man {_pct(d['man'])}")
        shells = sorted(((k, v) for k, v in (d.get("shells") or {}).items() if _f(v)),
                        key=lambda kv: -kv[1])[:3]
        if shells:
            cov.append("most often in " + _join(f"{SHELL_WORDS.get(k, k.replace('_', ' ').title())} "
                                                f"({_pct(v)})" for k, v in shells))
        if _f(d.get("mofo")) is not None:
            cov.append(f"shows two deep safeties on {_pct(d['mofo'])} of snaps")
        if _f(d.get("blitz")) is not None:
            cov.append(f"blitzes {_pct(d['blitz'])}")
        if _f(d.get("pressure")) is not None:
            cov.append(f"gets pressure on {_pct(d['pressure'])} of dropbacks")
        # THIS SEASON FIRST (2026-11-14). The coverage table is the newest
        # season the participation data has (2025 on 14 November), and it
        # was said first and plain: "NYG blitzes 30%" beside this season's
        # charting of 40%. Ethan: "I feel like we're not pulling the most
        # recent data". This season's charting leads; last season's shells
        # say they are last season's.
        dd = ch_def.get(t) or {}
        now, box = [], []
        if _f(dd.get("blitz_rate")) is not None:
            now.append(f"blitzes on {_pct(dd['blitz_rate'])} of dropbacks")
        if _f(dd.get("heavy_box_rate")) is not None:
            box.append(f"8 or more defenders near the line on {_pct(dd['heavy_box_rate'])} of runs")
        if _f(dd.get("light_box_rate")) is not None:
            box.append(f"6 or fewer on {_pct(dd['light_box_rate'])}")
        if box:
            now.append(("against the run it puts " if now else "puts ") + _join(box))
        if now:
            lines.append(f"This season {t} " + "; ".join(now) +
                         (f" (charted, weeks 1–{weeks})" if weeks else ""))
        if cov:
            old = bool(sch_season and c.season and int(sch_season) < int(c.season))
            if old and _f(dd.get("blitz_rate")) is not None:
                cov = [x for x in cov if not x.startswith("blitzes ")]
            lines.append((f"Last season ({sch_season}) {t} " + _join(cov).replace("plays zone", "played zone")
                          .replace("shows two deep", "showed two deep").replace("gets pressure", "got pressure")
                          .replace("blitzes", "blitzed")
                          + " — this season's coverage numbers come out after the season")
                         if old else
                         f"On defense {t} {_join(cov)}" + (f" ({sch_season} charting)" if sch_season else ""))
        if lines:
            blocks += [_h(c.name(t)), _list(lines)]
    return _section("identity", "How each team plays", blocks)


# --- pass or run (step AIQ, 27 November 2026) -----------------------------------------------------------------------
#: Ethan: "we need to make sure we are judging and recording and playing off the % of times teams pass vs run ...
#: also go deeper on that on who they run and pass More against and what style of defense". Each team's pass rate,
#: the games it threw most and least, the lean of the defense it meets, and our read of how often it throws here,
#: which a finished game checks (engine/reportfacts.passrun_check). engine/passrun holds what was measured.
def _score_words(w: dict) -> str:
    """"a 24–31 loss", "a 27–10 win", "a 20–20 tie" from a week's row; "" without its score."""
    mine, theirs = _f(w.get("for")), _f(w.get("against"))
    if mine is None or theirs is None:
        return ""
    how = "win" if mine > theirs else "loss" if mine < theirs else "tie"
    return f"a {_num(mine, 0)}–{_num(theirs, 0)} {how}"


def passrun_history(c: Ctx, t: str, row: dict) -> str:
    """"DEN threw most against KC (68%, a 17–31 loss) and least against LV (45%, a 31–10 win)": who a team threw
    and ran most against this season, each game with its score, since the score sets much of it."""
    weeks = [w for w in row.get("weeks") or [] if _f(w.get("rate")) is not None]
    if len(weeks) < 3:
        return ""
    k = 2 if len(weeks) >= 6 else 1
    hi = sorted(weeks, key=lambda w: -w["rate"])[:k]
    lo = sorted(weeks, key=lambda w: w["rate"])[:k]

    def said(w):
        sc = _score_words(w)
        return f"{w['opp']} ({_pct(w['rate'])}" + (f", {sc})" if sc else ")")
    return f"{t} threw most against {_join([said(w) for w in hi])}, and least against {_join([said(w) for w in lo])}"


def passrun_read(c: Ctx, t: str, row: dict) -> dict | None:
    """Our read of how often ``t`` throws here: the paid half's (`scan_reads`), else the row's own."""
    r = (getattr(c, "passrun_reads", None) or {}).get(t) or (row or {}).get("read")
    return r if isinstance(r, dict) and r.get("said") else None


def passrun_read_words(c: Ctx, t: str, row: dict, them: dict, league) -> str:
    """The paragraph for one offense: its rate, our read here and why."""
    from . import passrun as PR
    rate = _f(row.get("rate"))
    if rate is None:
        return ""
    o = c.opp[t]
    head = f"{t} throws on {_pct(rate)} of its plays" + (
        f" ({_rank_word(row, 'most', 'fewest')} in the league)" if row.get("rank") and row.get("of") else "")
    lean, lg = _f(them.get("lean")), _f(league)
    lean_words = ""
    if lean is not None:
        pts = abs(lean) * 100
        cell = {"rank": them.get("lean_rank"), "of": them.get("lean_of")}
        where = _rank_word(cell, "most toward the pass", "most toward the run") if cell["rank"] and cell["of"] else ""
        lean_words = (f"offenses have thrown about as often as usual against {o}" if round(pts) == 0 else
                      f"offenses have thrown {_num(pts, 0)} {'point' if round(pts) == 1 else 'points'} "
                      f"{'more' if lean > 0 else 'less'} often than usual against {o}") + \
            f" ({_plural(them.get('lean_games') or 0, 'game')}" + (f", {where} of any defense)" if where else ")")
    r = passrun_read(c, t, row)
    lean_line = _sentence(lean_words[0].upper() + lean_words[1:]) if lean_words else ""
    if not r:
        return _sentence(head) + (" " + lean_line if lean_line else "")
    said = {"more": "more than its usual", "less": "less than its usual", "usual": "close to its usual"}[r["said"]]
    # WHY, each part of the read that moves it a point or more (engine/passrun's model): the team's rate coming
    # back toward the league's, its pass rate over expected, and from week 9 the defense's lean.
    model = r.get("model") or "lean"
    k = PR.EARLY if model == "early" else PR.LATE if model == "late" else {"own": PR.OWN, "lean": PR.LEAN}
    why = []
    if lg is not None and abs((1 - k["own"]) * (rate - lg)) >= 0.01:
        why.append(f"a few games' rate is mostly the score, so its {_pct(rate)} counts for little this early"
                   if model == "early" else
                   f"a rate {'above' if rate > lg else 'below'} the league's {_pct(lg)} tends to come back part of "
                   f"the way")
    proe, rel = _f(r.get("proe")), _f(r.get("proe_rel"))
    if proe is not None and rel is not None and abs(k.get("proe", 0.0) * rel) >= 0.01:
        # Against the league's, as the read takes it: the tempo line's own figure is against the play-by-play's
        # expectation, which the whole league sits under or over by a point or two in a season.
        pts = abs(rel) * 100
        why.append(f"it throws {_num(pts, 0)} {'point' if round(pts) == 1 else 'points'} "
                   f"{'more' if rel > 0 else 'less'} than the league does on the same downs, distances and scores")
    in_read = model in ("late", "lean") and lean_words
    if in_read:
        why.append(lean_words)
    out = _sentence(head) + " " + _sentence(f"Our read for this game: about {_pct(r['expect'])}, {said}")
    if why:
        out += " " + _sentence("Why: " + "; ".join(why))
    if lean_line and not in_read:
        out += " " + lean_line
    return out


def passrun_note(c: Ctx, any_read: bool, week) -> str:
    from . import passrun as PR
    m = PR.MEASURED
    if not any_read:
        if int(_f(week) or 0) >= PR.FROM_WEEK:
            return ("No read of how often each team throws for this game: it needs each team's pass rate over "
                    "expected, which the play-by-play has not given us yet.")
        return (f"Our read of how often each team throws starts at week {PR.FROM_WEEK}: before that a team has too "
                f"few games for a rate.")
    (e_lo, e_hi), (l_lo, l_hi) = m["side_early"], m["side_late"]
    return (f"How this is read: a team's own pass rate this season and its pass rate over expected (how much more "
            f"or less it throws than the down, distance and score call for, its tendency with the game script taken "
            f"out), with the line; from week {PR.LEAN_FROM}, also about {_num(PR.LATE['lean'], 1)} of the lean of "
            f"the defense it meets (how much more or less often offenses have thrown against it than they do "
            f"elsewhere). Held out a season at a time, the read was closer than a team's own rate and the line in "
            f"every season {m['seasons']}, before week {PR.LEAN_FROM} and after, and in {m['older_agree'][0]} of "
            f"the {m['older_agree'][1]} seasons before. When it sat 2 points or more from a team's own rate, the "
            f"game landed on that side {_pct(e_lo)} to {_pct(e_hi)} of the time in weeks {PR.FROM_WEEK} to "
            f"{PR.LEAN_FROM - 1} and {_pct(l_lo)} to {_pct(l_hi)} from week {PR.LEAN_FROM}. A game's pass rate "
            f"swings with the score (a team behind throws more), which is why each game above carries its score. "
            f"A defense's style (its blitz rate and how many it puts in the box) and its run-against-pass strength "
            f"added nothing beyond the lean, and a team's own red-zone rate and its split against a style did not "
            f"carry to its next game. It does not move a player's number yet: against a player's own form, what "
            f"the defense allows the position and the line, this read made completions, targets and catches closer "
            f"in every season {m['seasons']} (not yards or carries), and it is being checked against our real picks "
            f"first, because an earlier team-tendency layer made them worse by counting the team's habits twice.")


def sec_passrun(c: Ctx) -> dict | None:
    pr = c.scan.get("passrun") or {}
    teams = pr.get("teams") or {}
    if c.sport not in ("nfl", "", None) or not teams:
        return None
    from . import passrun as PR
    blocks, hist, any_read = [], [], False
    for t in c.teams:
        row = teams.get(t) or {}
        text = passrun_read_words(c, t, row, teams.get(c.opp[t]) or {}, pr.get("league"))
        para = _p(text)
        r = passrun_read(c, t, row)
        if para and r:
            claim = PR.claim(c.season, pr.get("week"), t, r)
            if claim:
                para["claim"] = claim
            any_read = True
        blocks.append(para)
        hist.append(passrun_history(c, t, row))
    blocks.append(_list(hist))
    if any(b for b in blocks):
        blocks.append({"type": "note", "text": passrun_note(c, any_read, pr.get("week"))})
    return _section("passrun", "Pass or run", blocks)


def injury_claim(player, team, status, pos=None) -> dict | None:
    """What a finished game checks an injury line by (engine/reportfacts):
    whether the man listed played."""
    if not player or not team or not str(status or "").strip():
        return None
    return {"kind": "injury", "player": str(player), "team": str(team), "status": str(status).strip().lower(),
            **({"pos": str(pos)} if pos else {})}


# --- a listed player's newest word, in the report (step ABY, 22 November 2026) -------------------------------------
#: Ethan, the Sunday afternoon: "Baker Mayfield's foot/right thumb is slated to play in Sunday's game against
#: Detroit Lions, Ian Rapoport of NFL Network reports. But he's still labeled as questionable on ESPN ... clearly
#: that information is being conveyed and we're not reporting it ... reporting it in our game reports and every
#: other spot where we report injuries." ESPN's board files a blurb with each designation; each listed player's
#: line in a report now says which way his newest blurb leans for this game, and who reported it.
WORDS_TTL_S = 300
_WORDS: dict = {}


def _word_index(sport: str) -> dict:
    """{(club, normalized name): ESPN board row} for a league, off the board's own cache file (written by the
    league's build, which reads the board first), kept WORDS_TTL_S; {} when there is none, and when it cannot be
    read (said in the build's log)."""
    import time as _t
    hit = _WORDS.get(sport)
    if hit and _t.time() - hit[0] < WORDS_TTL_S:
        return hit[1]
    idx: dict = {}
    try:
        import json as _json
        from .sources import espninjuries as _E
        from . import reportwatch as _rw
        # The board as its build last fetched it (its ten-minute cache): a report asks nothing of the network.
        path = _E._cache_file(sport)
        if sport in _E.LEAGUES and path.exists():
            table = _rw.team_table(sport, [])
            for r in _E.current_rows(_E.parse_injuries(_json.loads(path.read_text(encoding="utf-8")))):
                code = _rw.code_of(r.get("team") or "", table)
                if code and r.get("player"):
                    idx[(code, _rw._norm(r["player"]))] = r
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the injury board's newest words not read for {sport} ({type(exc).__name__}: {exc})")
    _WORDS[sport] = (_t.time(), idx)
    return idx


def _report_day(c: Ctx) -> str | None:
    """The game's weekday, Eastern ("Sunday"), or None."""
    from zoneinfo import ZoneInfo
    from .gameparlays import game_start
    t = game_start(c.g)
    return t.astimezone(ZoneInfo("America/New_York")).strftime("%A") if t else None


#: A lean in the report's words.
LEAN_WORDS = {"in": "expected to play", "out": "expected to miss the game"}


def newest_word(c: Ctx, team, player, designations: bool = True) -> str:
    """"the newest word: expected to play, per Ian Rapoport of NFL Network" for a listed player whose newest blurb
    leans for this game (engine/sources/espninjuries.newest_word); under ESPN's bare "Day-To-Day", the league's own
    word ("the newest word: listed questionable for the game"), unless ``designations`` is off; "" otherwise."""
    from .sources.espninjuries import newest_word as _newest
    from . import reportwatch as _rw
    r = _word_index(c.sport).get((team, _rw._norm(player)))
    w = _newest(r) if r else None
    if not w or (w["day"] and _report_day(c) and w["day"] != _report_day(c)):
        return ""
    if w["word"] in LEAN_WORDS:
        said = LEAN_WORDS[w["word"]]
    elif designations:
        said = f"listed {w['word']} for the game"
    else:
        return ""
    return f"the newest word: {said}" + (f", per {w['by']}" if w.get("by") else "")


def _bowl_blocks(c: Ctx) -> list:
    """A COLLEGE BOWL OR PLAYOFF GAME (engine/cfb/bowls): which of the season's leaders no sportsbook has a price on. A
    playoff game's line is the same for both teams, so it is said once."""
    if c.sport != "cfb":
        return []
    from .cfb.bowls import KEY as at, say
    bowl, out = c.result.get(at) or {}, []
    for t in c.teams:
        r = bowl.get(t) or {}
        if r.get("kind") == "playoff":
            return [_h("Who plays"), _list(say(r))]
        if say(r):
            out += [_h(f"{c.name(t)}: who plays in this bowl"), _list(say(r))]
    return out


def sec_injuries(c: Ctx) -> dict | None:
    blocks = []
    rows = [r for r in c.scan.get("injuries") or [] if isinstance(r, dict)]
    status = c.result.get("injury_status") or {}
    for t in c.teams:
        mine = [r for r in rows if r.get("team") == t]
        if mine:
            blocks += [_h(c.name(t)), _claimed_list(
                (f"{r.get('player')} ({r.get('position') or '—'}) — active: not on "
                 f"{'the ' if c.sport == 'nfl' else ''}{c.name(t)}{chr(39) if c.name(t).endswith('s') else chr(39) + 's'} "
                 f"inactives list (was {str(r['cleared']).lower()})" if r.get("cleared") else
                 f"{r.get('player')} ({r.get('position') or '—'}) — {status_words(r.get('status'))}"
                 + (f"; {newest_word(c, t, r.get('player'))}" if newest_word(c, t, r.get("player")) else "")
                 + (f". {r['opens'][0].upper()}{r['opens'][1:]}" if r.get("opens") else ""),
                 injury_claim(r.get("player"), t, r.get("status"), r.get("position")))
                for r in mine)]
    # ITS LAST GAME, AND IT IS ALREADY IN (engine/lastgame): how likely its first men are to sit, and who plays then.
    from .lastgame import say as _last_say
    for t in c.teams:
        last = (c.result.get("last_game") or {}).get(t)
        if last:
            blocks += [_h(f"{c.name(t)}: do the starters play?"), _list(_last_say(last, f"The {c.name(t)}"))]
    blocks += _bowl_blocks(c)
    # ON A RESERVE LIST (the roster's own status, engine/gamescan
    # .reserve_rows): the men the weekly report never lists, with what they
    # took with them — Ethan's reports open on them ("Terry McLaurin, IR —
    # removes the WR1").
    for t in c.teams:
        res = [r for r in (c.scan.get("reserve") or {}).get(t) or [] if isinstance(r, dict)]
        if res:
            # A SENTENCE, NOT A LABEL (step AHY): "Packers without, for the season or a while: …".
            blocks.append(_p(f"On {team_owner(c, t)} reserve list, out for the season or a while: " + "; ".join(
                f"{r['player']}" + (f" ({r['position']})" if r.get("position") else "")
                + f" — {r['status']}; {r['what']} this season" for r in res)))
    # THE STARTING LINE, ONLY WHERE IT ADDS (step AHY): every lineman this names is in the injury list above, and
    # "Packers' offensive line: Zach Tom (RT) is out" sat under "Zach Tom (T) — out" saying it twice. Two or more
    # starters out is its own fact (`line_sentence`): said then, with their spots.
    lines = c.scan.get("line_out") or {}
    for t in c.teams:
        if len(lines.get(t) or []) >= 2:
            n = len(lines[t])
            blocks.append(_p(f"{cap(_COUNT_WORDS.get(n, str(n)))} of {team_owner(c, t)} starting offensive linemen "
                             f"are out: {_join(lines[t])}"))
    # WHO STEPS UP (engine/stepup, step AEC): where an absent receiver's or back's work went in this season's games
    # without him, which picks our numbers raise for it, and each teammate named, graded after the game.
    from .stepup import report_blocks as _stepup
    blocks += _stepup(c)
    blocks += practice_blocks(c)
    pulled = [p for p in c.scan.get("pulled") or [] if p]
    if pulled:
        # WHO "THEM" WAS (step AHY): "so we treat them as out until the props come back" read as the props.
        who = "that player" if len(pulled) == 1 else "those players"
        blocks.append(_p(f"Every sportsbook has pulled its props on {_join(pulled)}, so we count {who} as out "
                         "until the props come back"))
    for q in c.result.get("qb_changes") or []:
        if isinstance(q, dict) and q.get("team") in c.teams and q.get("headline"):
            text = q["headline"]
            if q.get("detail"):
                text += f". {q['detail']}"
            if q.get("volume"):
                text += f". {q['volume']}"
            if q.get("lean"):
                text += f". {q['lean']}"
            if q.get("reunion"):
                # Back with a club he played for (engine/qblean.reunion, step ACJ).
                text += f". {q['reunion']}"
            blocks.append(_p(text))
    resets = (c.result.get("sample_resets") or {})
    for bucket in ("reset", "held"):
        for who, r in (resets.get(bucket) or {}).items():
            det = str((r or {}).get("detail") or "")
            if any(f"joined {t} " in det + " " for t in c.teams):
                blocks.append(_p(f"{who} {det} (week {r.get('week')}) — the games before the move "
                                 f"count for less"))
    # BACK WITH A CLUB HE PLAYED FOR (engine/reunion, step ACK): the game's men with a prop, their old games there.
    for line in _reunion_lines(c):
        blocks.append(_p(line))
    if not blocks:
        if status.get("applied") or status.get("asked") or status.get("total"):
            blocks.append(_p("Neither team lists a starter or a featured player as out or "
                             "questionable"))
        else:
            blocks.append(_p("The injury report was not read for this build — check "
                             + ("the inactives" if c.sport == "nfl" else "the injury news") + " before kickoff"))
    return _section("injuries", "Injuries and availability", blocks)


# --- if the starter plays, and if he sits (ABS) ---------------------------------------------------
#: IF HE PLAYS, AND IF HE SITS (step ABS, 22 November 2026; engine/qbscenario). Ethan: "we should have a game report
#: ready for if Baker Mayfield is in and one if he's not in ... users are going to want to see that and know that
#: before the game starts." A starting quarterback listed questionable, or a game-time decision, is priced both
#: ways by the build; this section says both, open under our picks: who starts if he sits, what that has done, and
#: how each of his team's numbers moves.
SWING_SHOW = 6
#: A move smaller than this, in chance, is not one.
SWING_MIN = 0.01
SWING_STATUS = {"QUESTIONABLE": "questionable", "GTD": "a game-time decision"}


def sec_swing(c: Ctx) -> dict | None:
    from .qbscenario import for_game
    from .gameparlays import pick_words
    scen = for_game(c.result, c.teams)
    if not scen:
        return None
    blocks = []
    # BY NAME (step AHY): "If he sits", "the newest word on him", "45% if he sits": the section names its
    # quarterback, the last name where a line repeats it.
    for sc in scen:
        team, who = sc.get("team"), str(sc.get("starter") or "")
        last = _last_name(who) or "the starter"
        rep = str(sc.get("replacement") or "the backup")
        status = SWING_STATUS.get(str(sc.get("status") or "").upper(), "questionable")
        when = ("the inactives come out 90 minutes before kickoff, and our picks post 75 minutes before it, after them"
                if c.sport == "nfl" else f"our picks post 90 minutes before kickoff, from the newest news on {last}")
        if len(scen) > 1:
            blocks.append(_h(f"{who}, {c.name(team)}"))
        club = c.name(team)
        own = ("the " if c.sport == "nfl" else "") + club + ("'" if club.endswith("s") else "'s")
        blocks.append(_p(f"{who}, {own} starting quarterback, is {status}: {when}, from whichever version "
                         f"holds then"))
        news = sc.get("news") or {}
        if news.get("text"):
            try:
                import datetime as _dtm
                from .gameparlays import _et_clock
                at = _dtm.datetime.fromisoformat(str(news.get("posted")).replace("Z", "+00:00"))
                stamp = _et_clock(at)
            except (TypeError, ValueError):
                stamp = ""
            line = f"The newest word on {last}, posted at {stamp}: {news['text']}" if stamp else \
                f"The newest word on {last}: {news['text']}"
            blocks.append(dict(_p(line), post_at=news.get("posted")) if stamp else _p(line))
        tier = str(sc.get("tier") or "")
        if c.sport == "nfl" and tier == "downgrade":
            effect = (f"If {last} sits, {rep} starts, a step down by what each has thrown; behind a step down like that, "
                      f"receivers have caught about 9% fewer passes for about 10% fewer yards (measured on the "
                      f"2022 to 2025 seasons)")
        elif tier == "similar":
            effect = (f"If {last} sits, {rep} starts, a backup who has thrown about as well: nothing we measured moves "
                      f"behind a change like that")
        else:
            effect = f"If {last} sits, {rep} starts"
        blocks.append(_p(effect))
        if sc.get("lean"):
            # The backup's own lean between his targets (engine/qblean, step ABZ), in the sits version's numbers.
            from .qblean import words as _lean_words
            lw = _lean_words({"replacement": rep, "lean": sc["lean"]}, f"the {club}" if c.sport == "nfl" else club)
            if lw:
                blocks.append(_p(lw))
        moved = [r for r in sc.get("rows") or [] if abs(float(r.get("sits", 0)) - float(r.get("plays", 0))) >= SWING_MIN]
        if moved:
            blocks.append(_list(
                f"{pick_words({'player': r['player'], 'market': r['market'], 'side': 'OVER', 'line': r['line']})}: "
                f"{_pct(r['plays'])} if {last} plays, {_pct(r['sits'])} if {last} sits" for r in moved[:SWING_SHOW]))
        else:
            blocks.append(_p("None of the team's priced numbers moves by a point either way"))
    if c.sport == "nfl":
        # THE SIM GAME PLAYS IT BOTH WAYS (2026-12-02, engine/simgameboard.sits_inputs): said where the two versions are
        blocks.append(_p("The Sim Game plays this game both ways, and its page has a switch between the two once the "
                         "second version is played"))
    title = (f"If {_last_name(scen[0].get('starter')) or 'the starter'} plays, and if not" if len(scen) == 1
             else "If the starters play, and if not")
    return _section("swing", title, blocks)


#: Name suffixes a last name is not.
_SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "v"}


#: The words a family name starts with ("St. Brown", "Van Noy"), never a first name ("Van Jefferson").
_PARTICLES = {"st.", "st", "van", "von", "de", "del", "della", "da", "di", "du", "la", "le", "ten", "ter"}


def _last_name(name) -> str:
    """"Goff" for "Jared Goff", "Penix" for "Michael Penix Jr.", "St. Brown" for "Amon-Ra St. Brown"; "" for no
    name."""
    words = [w for w in str(name or "").split() if w]
    while len(words) > 1 and words[-1].lower() in _SUFFIXES:
        words.pop()
    if len(words) > 2 and words[-2].lower() in _PARTICLES:
        return f"{words[-2]} {words[-1]}"
    return words[-1] if words else ""


#: How a listed player practised, in words (engine/practice.PRACTICE).
PRACTICE_WORDS = {"DNP": ("did not practice", "who did not practice"),
                  "Limited": ("limited", "who were limited in practice"),
                  "Full": ("full", "who practiced fully")}


def practice_line(x: dict, held: bool) -> str:
    """One listed player: the designation, the last practice, how often
    players listed the same way have played, and — once it has beaten the
    league's number on held-out seasons — the club's own record."""
    head = (f"{x.get('player')} ({x.get('team')}"
            + (f", {str(x['injury']).lower()}" if x.get("injury") else "")
            + f") — {str(x.get('designation') or '').lower()}")
    pw = PRACTICE_WORDS.get(x.get("practice"))
    if pw:
        head += f"; last practice of the week: {pw[0]}"
    out = [head]
    lg = _f(x.get("league"))
    if lg is not None:
        who = f"Players listed {str(x.get('designation') or '').lower()}" + (f" {pw[1]}" if pw else "")
        s = f"{who} have played {_pct(lg)} of the time"
        if x.get("n"):
            s += f" ({_n(x['n']):,} listings)"
        if _f(x.get("ratio")) is not None:
            s += f", taking {_pct(x['ratio'])} of their usual snaps when they did"
        out.append(s)
    if held and _f(x.get("club")) is not None:
        out.append(f"With {x.get('team')}'s own record of who it lists and who plays folded in: {_pct(x['club'])}")
    return ". ".join(out)


def practice_blocks(c: Ctx) -> list:
    """The week's practice report for the players this report names
    (engine/practice, by way of the ideas file); everyone else listed
    questionable or doubtful is named in one line."""
    v = c.ideas.get("practice") or {}
    rows = [x for x in v.get("rows") or [] if isinstance(x, dict) and x.get("player")]
    if not rows:
        return []
    named = {r.get("player") for r in c.reads} | {
        r.get("player") for r in c.scan.get("injuries") or [] if isinstance(r, dict)}
    held = bool((v.get("held_out") or {}).get("holds"))
    lines = [practice_line(x, held) + (f". {cap(newest_word(c, x.get('team'), x['player']))}"
                                        if newest_word(c, x.get("team"), x["player"]) else "")
             for x in rows if x["player"] in named]
    rest = [f"{x['player']} ({x.get('team')}, {str(x.get('designation') or '').lower()})"
            for x in rows if x["player"] not in named]
    if rest:
        lines.append("Also listed: " + (_join(rest) if len(rest) <= 12 else
                                        f"{', '.join(rest[:12])} and {len(rest) - 12} more"))
    return [_h("The practice report"), _list(lines)] if lines else []


def _corner_line(cn: dict, grade: dict | None = None) -> str:
    """"left cornerback D.J. Reed — 126.5 passer rating allowed on 28 targets, ...": the spot in words, as the
    short version and the corners' table say it (step AIH), never "(LCB)"."""
    from .gamescan import corner_spot
    bits = [f"{corner_spot(cn.get('spot'))} {cn.get('name')}"]
    if cn.get("targets"):
        bits.append(f"{_num(cn.get('rating'))} passer rating allowed on {_plural(cn['targets'], 'target')}"
                    + (f", {_num(cn.get('yds_per_tgt'))} yards a target" if cn.get("yds_per_tgt") else "")
                    + (f", {_plural(cn['td'], 'touchdown')}" if cn.get("td") else ""))
    if grade:
        bits.append(f"our coverage grade {grade['grade']} of 100 ({grade['n']} defenders ranked)")
    if cn.get("status"):
        bits.append(str(cn["status"]).lower())
    if cn.get("next_man_up"):
        bits.append("next man up")
    return " — ".join(bits)


def _spot_label(spot) -> str:
    """A corner's depth-chart spot for the corners' table (step AIF): "Left cornerback", the words every other line
    uses (gamescan.corner_spot, step AIH), capitalised."""
    from .gamescan import corner_spot
    w = corner_spot(spot)
    return w[:1].upper() + w[1:]


def missing_corners_line(dfn: str, room: dict) -> str:
    """"DET is without right cornerback Terrion Arnold (out) in the secondary; Rock Ya-Sin starts at right
    cornerback." From 19 October to step AIH this line joined the scan's records as they were and printed them
    ("DET is without {'name': ..., 'spot': 'RCB', 'status': 'Out'} in the secondary") whenever a starting corner
    was ruled out. "" when no one is missing."""
    from .gamescan import corner_spot, status_said
    fill = {cn.get("spot"): cn.get("name") for cn in (room or {}).get("corners") or []
            if isinstance(cn, dict) and cn.get("next_man_up") and cn.get("name")}
    gone, subs = [], []
    for m in (room or {}).get("missing") or []:
        if isinstance(m, str) and m.strip():
            gone.append(m.strip())
        elif isinstance(m, dict) and m.get("name"):
            spot = corner_spot(m.get("spot"))
            gone.append(f"{spot} {m['name']}" + (f" ({status_said(m['status'])})" if m.get("status") else ""))
            if fill.get(m.get("spot")):
                subs.append(f"{fill[m.get('spot')]} starts at {spot}")
    if not gone:
        return ""
    return f"{dfn} is without {_join(gone)} in the secondary" + (f"; {_join(subs)}" if subs else "")


def corners_table(c: Ctx, dfn: str, room: dict, soft: str | None = None) -> dict | None:
    """THE SECONDARY, AS A TABLE (step AIF, 27 November 2026). Ethan's own Bears at Lions research laid its
    matchup map out as one row a defender: the corner, how often each is thrown at, and what each allows a target
    ("Kyler Gordon OUT → Clark Phillips III plays nickel"). The report said ``dfn``'s corners in one long sentence
    ("DET's other corners: A (LCB) — 92.3 passer rating allowed on 40 targets, 7.1 yards a target — …; B …"). Each
    starter the depth chart lines up (left, right, nickel) on a row: targets, yards a target, passer rating allowed
    and touchdowns this season, our grade where we grade coverage, and what else to know (the soft spot, next man
    up, a listing). None with no corner named."""
    from .grades import coverage_of as _cov_grade
    from .gamescan import MIN_TARGETS, SOFT_RATING
    corners = [cn for cn in (room or {}).get("corners") or [] if isinstance(cn, dict) and cn.get("name")]
    if not corners:
        return None
    graded = {cn["name"]: _cov_grade(c.grades, dfn, cn["name"]) for cn in corners} if c.grades else {}
    with_grade = any(graded.values())
    rows = []
    for cn in corners:
        t = int(cn.get("targets") or 0)
        note = []
        if soft and cn["name"] == soft:
            note.append("soft spot")
        if cn.get("next_man_up"):
            note.append("next man up")
        if cn.get("status"):
            note.append(str(cn["status"]).lower())
        g = graded.get(cn["name"])
        rows.append([cn["name"], _spot_label(cn.get("spot")),
                     str(t), _num(cn.get("yds_per_tgt")) if t and cn.get("yds_per_tgt") is not None else "—",
                     _num(cn.get("rating")) if t and cn.get("rating") is not None else "—", str(int(cn.get("td") or 0)),
                     *([f"{g['grade']} of 100" if g else "—"] if with_grade else []), ", ".join(note) or "—"])
    note = (f"This season, on the passes thrown at each corner, from Pro Football Reference's charting. The soft "
            f"spot is the starter with the highest passer rating allowed, on {MIN_TARGETS} or more targets, when it "
            f"is {_num(SOFT_RATING)} or more.")
    if with_grade:
        ranked = max(int((g or {}).get("n") or 0) for g in graded.values())
        note += f" Our grade is out of 100, ranked against the {ranked} defenders we grade in coverage."
    return {"type": "table", "title": f"{c.name(dfn)} corners",
            "head": ["Corner", "Spot", "Targets", "Yards a target", "Passer rating", "TDs",
                     *(["Our grade"] if with_grade else []), "Note"],
            "rows": rows, "note": note}


def funnel_lines(c: Ctx, dfn: str) -> list:
    """Where ``dfn`` leaks and where it holds, by position, off the defense-vs-position ratings: a back's and a
    quarterback's are the ones their props are priced against; a receiver's and a tight end's are priced against
    the defense's passing yards overall (engine/defensevs.MODEL_STAT), and the lines say so (step ACW)."""
    r = c.allowed.get(dfn) or {}
    if not r:
        return []
    leaks, holds = [], []
    for group, stats in FUNNEL_GROUPS:
        soft, hard = [], []
        for s in stats:
            x = r.get(s) or {}
            rank, of, pg = x.get("rank"), x.get("of"), _f(x.get("pg"))
            if rank is None or not of or pg is None:
                continue
            per = _num(pg, 2 if s.endswith("_td") else 1)
            if int(rank) <= FUNNEL_RANKS:
                soft.append(f"the {_ord(rank)}-most {FUNNEL_WORDS[s]} ({per} a game)")
            elif int(rank) > int(of) - FUNNEL_RANKS:
                hard.append(f"the {_ord(int(of) - int(rank) + 1)}-fewest {FUNNEL_WORDS[s]} ({per} a game)")
        if soft:
            leaks.append(f"{_join(soft)} to {FUNNEL_TO.get(group, group)}")
        if hard:
            holds.append(f"{_join(hard)} to {FUNNEL_TO.get(group, group)}")
    # IN A SENTENCE (Ethan, 2026-11-15): "Where DET's defense leaks: tight
    # ends — the 1st-most receiving yards (109 a game) (over 5 games)" is
    # "DET's defense is weakest against … it gives up the most receiving
    # yards to tight ends (109 a game)".
    out = []
    games = next((x.get("games") for x in r.values() if isinstance(x, dict) and x.get("games")), None)
    over = f", over {_plural(games, 'game')}" if games else ""
    if leaks:
        out.append(f"Where {dfn}'s defense is weakest{over}: it gives up {'; '.join(leaks)}")
    if holds:
        out.append(f"Where it's strongest: it gives up {'; '.join(holds)}")
    # WHICH NUMBER THE CATCHERS' PROJECTIONS READ (step ACW): a funnel to receivers or tight ends is where the
    # yards went, not what predicts the next game, and a reader set it against the matchup verdicts.
    catchers = any(f"to {g}" in line for line in out for g in ("wide receivers", "tight ends"))
    py = r.get("qb_pass_yds") or {}
    # The NFL's alone: college's catchers' numbers read their own position's (defensevs.MODEL_STAT_CFB).
    nfl = getattr(c, "sport", "nfl") in ("nfl", None, "")
    if nfl and catchers and py.get("rank") and py.get("of") and _f(py.get("pg")) is not None:
        rk, of = int(py["rank"]), int(py["of"])
        where = (f"the {_ord(rk)}-most of {of}" if rk <= (of + 1) / 2 else f"the {_ord(of - rk + 1)}-fewest of {of}")
        # Re-measured in step AHO (engine/gamescan.POSITION_STATS): the overall number split catchers' games at
        # least as well as the position's own, and counting both split them less.
        out.append(f"Our receiver and tight end reads count the passing yards {dfn} allows overall "
                   f"({_num(_f(py['pg']), 0)} a game, {where}) and show what it allows each position beside it: "
                   f"over 2022-2025 the overall number split their games at least as well as the position's own, "
                   f"and counting both split them less")
    return out


def _why(r: dict) -> list:
    """A read's reasons, the pick-free ones: what it says for and against
    him, then the scheme, charting and tracking notes about him. His share
    of the work is on his line already, and the corner's numbers are in the
    coverage lines under the verdicts, so neither is said again here."""
    role = bool(_role_line(r))
    why = [str(x) for x in (r.get("pro") or []) + (r.get("con") or []) if x
           and not (role and any(w in str(x) for w in ("of the carries", "of the targets", "of the catches")))]
    for n in r.get("notes") or []:
        s = str(n)
        if s.startswith(("Usage is ", "Last season: ")) or "passer rating on" in s:
            continue
        # The charting and tracking notes (engine/gamescan.charting_notes),
        # by their plain heads since 2026-11-15 and their old ones.
        if "against man" in s or "against zone" in s or "box" in s or "near the line" in s \
                or s.startswith(("Player tracking:", "Charting:", "Tracking:", "Charted:", "On the ground:")):
            why.append(s)
    seen, out = set(), []
    for w in why:
        if w not in seen:
            seen.add(w)
            out.append(w)
    return out


def _shared(whys: list) -> set:
    """Reasons two or more of one offense's players carry — said once for
    the group instead of under every name."""
    seen: dict = {}
    for why in whys:
        for w in set(why):
            seen[w] = seen.get(w, 0) + 1
    return {w for w, n in seen.items() if n >= 2}


def sec_matchups(c: Ctx) -> dict | None:
    blocks = []
    cov = c.scan.get("coverage") or {}
    for off in c.teams:
        dfn = c.opp[off]
        sub = []
        keys = sorted((r for r in c.reads_for(off) if _is_key(r)), key=lambda r: -_volume(r))
        whys = [_why(r) for r in keys]
        # A spot card says what made it a spot on the card itself (step AHZ), so its reason is not one to share.
        common = _shared([[w for w in why if w not in (r.get("spot_why") or [])] for r, why in zip(keys, whys)])
        if common:
            order = [w for why in whys for w in why]
            said = sorted(common, key=order.index)
            text = "; ".join(said)
            if text.split(" ")[0] in ("The", "Only", "A", "An", "His", "He", "Their", "They", "Takes", "In", "Not", "Holds"):
                text = text[:1].lower() + text[1:]
            sub.append(_p(f"True for every {off} player below: {text}"))
        items = []
        for r, why in zip(keys, whys):
            tone, label = verdict_of(r)
            # A spot or a mixed read says what the defence itself says, first (step ACW). A SPOT SAYS WHAT MADE IT ONE
            # (step AHZ; Ethan, on Bears at Lions: Amon-Ra St. Brown's FAVORABLE SPOT card opened on "CHI gives up 234
            # passing yards a game — the 15th-fewest of 32", which reads as no edge): the game's reason first, then
            # the defence's own number as what it is.
            # A MAN HIS TEAM MAY REST (engine/availability.REST): said before his matchup is.
            first = [r.get("availability_note") or ""] if r.get("availability") == "may_rest" else []
            first += [mixed_line(r)] if r.get("mixed") else []
            if r.get("spot") and not r.get("mixed") and tone in ("favorable", "unfavorable"):
                said_why = [w for w in r.get("spot_why") or [] if w]
                if said_why:
                    first.append(f"{'Favorable' if tone == 'favorable' else 'Tough'} because of the game, not the "
                                 f"defense: " + "; ".join(w[:1].lower() + w[1:] if w.split(" ")[0] in (
                                     "The", "A", "An", "Wind", "Rain", "Snow") else w for w in said_why))
                if r.get("defense_line"):
                    first.append(f"The defense itself: {r['defense_line']} — the number our projection reads for "
                                 f"this matchup")
            elif r.get("mixed") and r.get("defense_line"):
                first.append(f"{r['defense_line']} — the number our projection reads for this matchup")
            scorer = scorer_words(c, r, lead=True) if _go_to(r) else ""
            if scorer and tone == "unfavorable":
                # Duke's back at Miami (engine/readlogic rule 3): the yards
                # are tough, the touchdowns still go through him — said as
                # the card says it, never as UNFAVORABLE first.
                tone, label = "neutral", "TOUGH FOR YARDS — STILL THE GO-TO SCORER"
            pos = str(r.get("pos") or "").upper()
            against = {"QB": f"{dfn}'s pass defense", "RB": f"{dfn}'s run defense",
                       "FB": f"{dfn}'s run defense"}.get(pos, f"{dfn}'s coverage")
            items.append({"player": r.get("player"), "team": off, "pos": pos,
                          "headshot": r.get("headshot") or "", "verdict": tone, "label": label,
                          # The stats the read leans on: what a finished game
                          # grades it by (engine/reportgrade).
                          **({"lean": list(r.get("lean") or [])} if r.get("lean") else {}),
                          "title": f"{r.get('player')} vs {against}", "role": _role_line(r),
                          "why": ([_sentence(cap(scorer))] if scorer else [])
                          + [_sentence(cap(w)) for w in first if w]
                          + [_sentence(w) for w in why if w not in common
                             and not (r.get("spot") and w in (r.get("spot_why") or []))][:4]
                          # What the defence gives up to his own position, in every stat his bets are on (step
                          # AHO): shown, never counted (engine/gamescan.POSITION_STATS).
                          + ([_sentence(r["vs_position"])] if r.get("vs_position") else []),
                          "form": form_lines(c, r),
                          # His pick on the read's side (`read_pick`), and the
                          # pick itself, graded on a finished game's page.
                          **({"pick": read_pick(r)} if read_pick(r) else {}),
                          **({"bet": _read_bet(r)} if read_pick(r) and _read_bet(r) else {}),
                          # The go-to scorer's touchdown, so a finished game's
                          # card says whether the read was right.
                          **({"scorer_bet": _bet_of({"player": r.get("player"), "team": off,
                                                     "market": "anytime_td", "side": "yes", "line": None})}
                             if scorer else {})})
        if items:
            sub.append({"type": "verdicts", "items": items})
        room = cov.get(dfn) or {}
        corners = [cn for cn in room.get("corners") or [] if isinstance(cn, dict) and cn.get("name")]
        notes = []
        from .grades import coverage_of as _cov_grade

        def _cg(cn, team=dfn):
            return _cov_grade(c.grades, team, cn.get("name") or "")
        w = None
        if room.get("weakest"):
            w = next((cn for cn in corners if cn.get("name") == room["weakest"]), None)
            if w and w.get("targets"):
                notes.append(f"The soft spot in {dfn}'s coverage: {_corner_line(w, _cg(w))}")
            else:
                w = None
        # The soft spot is said once (2026-11-15), as the headline; every corner, the soft spot too, is a row of
        # the corners' table (step AIF), not another long sentence.
        if room.get("missing"):
            notes.append(missing_corners_line(dfn, room))
        notes += funnel_lines(c, dfn)
        sub.append(_list(notes))
        sub.append(corners_table(c, dfn, room, w.get("name") if w else None))
        sub = [b for b in sub if b]
        if sub:
            blocks += [_h(f"{c.name(off)} offense vs {c.name(dfn)} defense")] + sub
    if c.grades and blocks:
        from .grades import NOTE as _grade_note
        blocks.append(_p(_grade_note))
    return _section("matchups", "Who's guarding who", blocks)


def sec_trenches(c: Ctx) -> dict | None:
    blocks = []
    rush = c.scan.get("rush") or {}
    nums = c.scan.get("numbers") or {}
    lines_out = c.scan.get("line_out") or {}
    for off in c.teams:
        dfn = c.opp[off]
        # Each line beside what a finished game grades it by (`_claimed_list`):
        # the run game's edge is the box score's to answer; the pass rush's is
        # not (no sacks are stored), so it claims nothing.
        lines: list = []
        po, pd = c.rank(off, "off", "pressure"), c.rank(dfn, "def", "pressure")
        if po is not None and pd is not None:
            gap = int(pd) - int(po)
            who = off if gap >= c.gap_bar else dfn if -gap >= c.gap_bar else None
            # The rates beside the ranks (step AHR): how often each side's pressure lands.
            vo, vd = _f(c.unit(off, "off", "pressure").get("value")), _f(c.unit(dfn, "def", "pressure").get("value"))
            rates = vo is not None and vd is not None and 0 <= vo <= 1 and 0 <= vd <= 1
            head = ((f"{off}'s pass protection ranks {_ord(po)} (pressure on {_pct(vo)} of dropbacks) against "
                     f"{dfn}'s pass rush ({_ord(pd)}, pressure on {_pct(vd)})") if rates else
                    f"{off}'s pass protection ranks {_ord(po)} against {dfn}'s pass rush ({_ord(pd)})")
            lines.append((head + (f" — edge {who}" if who else " — close to even"), None))
        rushers = [x for x in rush.get(dfn) or [] if isinstance(x, dict) and x.get("name")]
        if rushers:
            lines.append((f"{dfn}'s pass rush is led by " + _join(
                f"{x['name']} ({_plural(x.get('pressures') or 0, 'pressure')}, "
                f"{_plural(x.get('sacks') or 0, 'sack')}{', ' + str(x['status']).lower() if x.get('status') else ''})"
                for x in rushers), None))
        sk = (nums.get(dfn) or {}).get("sacks") or {}
        if _f(sk.get("value")) is not None:
            lines.append((f"{dfn} averages {_num(sk['value'])} sacks a game"
                          + (f" ({_ord(sk['rank'])})" if sk.get("rank") else ""), None))
        if lines_out.get(off):
            lines.append((f"{off} is without {_join(lines_out[off])} up front", None))
        ro, rd = c.unit(off, "off", "rushing"), c.unit(dfn, "def", "rushing")
        if ro.get("rank") is not None and rd.get("rank") is not None:
            ypc_o, ypc_d = c.unit(off, "off", "ypc"), c.unit(dfn, "def", "ypc")
            s = f"{off}'s run game ranks {_ord(ro['rank'])}"
            if _f(ypc_o.get("value")) is not None:
                s += f" ({float(ypc_o['value']):.1f} yards a carry)"
            s += f" against {dfn}'s run defense ({_ord(rd['rank'])}"
            if _f(ypc_d.get("value")) is not None:
                s += f", allowing {float(ypc_d['value']):.1f} a carry"
            s += ")"
            gap = int(rd["rank"]) - int(ro["rank"])
            who = off if gap >= c.gap_bar else dfn if -gap >= c.gap_bar else None
            # The edge's side, read on the night: the offense's rushing yards
            # against its own average — over it for the offense's edge, under
            # it for the defense's.
            lines.append((s + (f" — edge {who}" if who else ""),
                          {"kind": "team", "team": off, "opp": dfn, "stat": "rush_yds",
                           "favors": "more" if who == off else "less"} if who else None))
        lines += [(x, None) for x in _college_front(c, off, dfn)]
        if lines:
            blocks += [_h(f"{c.name(off)} up front"), _claimed_list(lines)]
    return _section("trenches", "In the trenches", blocks)


def _college_front(c: Ctx, off: str, dfn: str) -> list:
    """College's line play (engine/gamescan.CFB_UNITS): havoc, line yards
    and the stuff rate, each side's rank against the other's."""
    # IN PLAIN WORDS (2026-11-15): "MIA's runs stuffed at the line rank
    # 70th against IU's stuff rate (7th)" is "MIA ranks 70th at keeping its
    # runs from being stuffed at the line; IU's defense ranks 7th at
    # stuffing them".
    out = []
    for unit, said_off, said_def in (
            ("line", "{off} ranks {o} in line yards (how much its blockers give each run)",
             "{dfn}'s run front ranks {d}"),
            ("stuff", "{off} ranks {o} at keeping its runs from being stuffed at or behind the line",
             "{dfn}'s defense ranks {d} at stuffing them"),
            ("havoc", "{off} ranks {o} at avoiding havoc plays (tackles for a loss, sacks, takeaways and "
                      "passes defended)", "{dfn}'s defense ranks {d} at making them")):
        o, d = c.unit(off, "off", unit), c.unit(dfn, "def", unit)
        if o.get("rank") is None or d.get("rank") is None:
            continue
        gap = int(d["rank"]) - int(o["rank"])
        who = off if gap >= c.gap_bar else dfn if -gap >= c.gap_bar else None
        out.append(said_off.format(off=off, o=_ord(o["rank"])) + "; "
                   + said_def.format(dfn=dfn, d=_ord(d["rank"])) + (f" — edge {who}" if who else ""))
    return out


def _place(rank, of, good: str = "best", bad: str = "worst") -> str:
    """"the best", "the 8th-best", "the 10th-worst" — a rank of ``of`` read
    from its near end, 1st the best. Ethan, 2026-11-14, circling "(23rd of 32,
    1st the stingiest)" on the red-zone lines: "the wording in these reports
    are confusing and doesn't make sense or is hard to read"."""
    try:
        r, n = int(rank), int(of)
    except (TypeError, ValueError):
        return ""
    if n and r > (n + 1) // 2:
        r = n - r + 1
        return f"the {bad}" if r == 1 else f"the {_ord(r)}-{bad}"
    return f"the {good}" if r == 1 else f"the {_ord(r)}-{good}"


#: Within this of the league, a number is "about average" — never "0% below".
AVERAGE_BAND = 0.05


def _than_average(rel, more: str = "more", fewer: str = "fewer", who: str = "team") -> str:
    """"20% fewer than an average team", "about average"."""
    if rel is None:
        return ""
    if abs(rel) < AVERAGE_BAND:
        return "about average"
    return f"{_pct(abs(rel))} {more if rel > 0 else fewer} than an average {who}"


def _than_marks(marks: dict, offense: str, rel_o, defense: str, rel_d) -> None:
    """The red zone's "than average" in its colour (2026-11-15, Ethan: "if
    it's good, then green, if it's bad, then red"): more for an offense is
    green, more allowed by a defense red; "about average" stays plain."""
    for words, rel, up in ((offense, rel_o, True), (defense, rel_d, False)):
        if words and words != "about average" and rel is not None:
            marks[words] = "up" if (rel > 0) == up else "down"


#: WHO CAN SCORE, RANKED (Ethan's NFL Bet checking chats: "line up in order
#: who has the best touchdown chances on each team", and "I want to know that
#: next to the Dolphins tight end on the chart … like where each defense
#: lacks in red zone defense"). A scorer's usage backs him at this share of
#: his team's red-zone chances; the matchup backs him when the defense gives
#: up touchdowns to his position at TD_FUNNEL_RANK or worse.
TD_USAGE_SHARE = 0.30
TD_FUNNEL_RANK = 10
TD_LIST = 4
_TD_STAT = {"RB": "rb_td", "FB": "rb_td", "WR": "wr_td", "TE": "te_td"}
_TD_WORD = {"RB": "running backs", "FB": "running backs", "WR": "receivers", "TE": "tight ends"}
#: The positions whose touchdowns allowed back a scorer (step AHO, measured): in the NFL running backs only
#: (engine/gamescan.POSITION_STATS); in college, backs and receivers, the two that predicted in every held-out
#: season (defensevs.TRANSFER_CFB).
TD_FUNNEL_POS = ("RB", "FB")
TD_FUNNEL_POS_BY = {"cfb": ("RB", "FB", "WR")}


def _per_game(x: dict) -> str:
    """" (1.7 a game)": a defensevs rating's number a game, "" without one (step AHO: the rank and the number)."""
    pg = _f((x or {}).get("pg"))
    return "" if pg is None else f" ({pg:.1f} a game)" if pg < 10 else f" ({pg:.0f} a game)"


def td_chance_lines(c: Ctx, off: str) -> list:
    """``off``'s scorers by our touchdown chance: the price (and whether it is
    past the −250 limit), his share of the red-zone chances, what the defense
    gives up to his position, whether usage and matchup both back him, and
    the touchdown rule (likelyboard.td_rule)."""
    return [t for t, _cl in td_chance_pairs(c, off)]


def td_chance_pairs(c: Ctx, off: str) -> list:
    """`td_chance_lines`, each line with what a finished game checks it by
    (engine/reportfacts): whether he scored, against the chance we gave."""
    dfn = c.opp[off]
    ro = (c.scan.get("redzone") or {}).get(off) or {}
    team_rz = _f(ro.get("off"))
    allowed = c.allowed.get(dfn) or {}
    rows = []
    for r in c.reads_for(off):
        td = r.get("td") or {}
        p = _f(td.get("model_prob"))
        if p is None or p <= 0:
            continue
        pos = str(r.get("pos") or "").upper()
        odds = _f(td.get("odds"))
        bits = [f"{_pct(p)} to score" + (f", at {_odds(odds)}" + (" (past the −250 limit)" if odds < TAKE_CAP else "")
                                         if odds is not None else "")]
        # THE BACKFIELD PARTNER BACK (engine/tdpartner, step AIE; Ethan's "Swift scored in only 2 of the 5 games
        # both were active"): the chance above was read over the games both played, and the line says so.
        pb = td.get("partner") or {}
        if pb.get("kind") == "out" and pb.get("partner") and pb.get("lift"):
            # The back ahead out a while (engine/tdpartner.stepped_up, step AIG): the measured carries lift.
            bits.append(f"{pb['partner']} has been out since before {off}'s last game, so this counts about "
                        f"{round((float(pb['lift']) - 1.0) * 100)}% more carries, what a back moving up in this spot "
                        f"has run")
        elif pb.get("partner") and pb.get("games"):
            bits.append(f"{pb['partner']} is back from missing {pb.get('missed')} of the last {pb.get('window')}, "
                        f"so this reads only the {pb['games']} games both played")
        # The rule's share (likelyboard.td_rule: his expected chances this week
        # against his team's plays inside the 20), so "backs him" and "meets
        # our touchdown rule" say what the board decided. Not printed: the
        # counts above these lines give his real share (rz_usage_lines).
        share = None
        if _f(td.get("rz_chances")) and team_rz:
            share = min(1.0, float(td["rz_chances"]) / team_rz)
        x = allowed.get(_TD_STAT.get(pos, "")) or {}
        funnel = None
        if x.get("rank") and x.get("of"):
            rank, of = int(x["rank"]), int(x["of"])
            # Only where it predicted (step AHO): touchdowns allowed to running backs did, held out (defensevs
            # MODEL_STAT); to receivers and tight ends they split nothing in 2022-2025, so they are said, with
            # the number, and never "back" a pick.
            funnel = rank <= TD_FUNNEL_RANK and pos in TD_FUNNEL_POS_BY.get(getattr(c, "sport", "nfl"), TD_FUNNEL_POS)
            bits.append(f"{dfn} allows {_place(rank, of, 'most', 'fewest')} touchdowns to {_TD_WORD.get(pos, 'the position')}"
                        + _per_game(x))
        usage = share is not None and share >= TD_USAGE_SHARE
        # THE TOUCHDOWN MATCHUP, SAID AS ONE (2026-11-15): his name wears
        # his whole matchup read's colour, which can differ from what this
        # defense gives up in touchdowns to his position.
        if usage and funnel:
            bits.append("the red-zone role and the touchdown matchup both back it")
        elif usage:
            bits.append("the red-zone role backs it")
        elif funnel:
            bits.append("the touchdown matchup backs it")
        meets = p >= 0.45 or (p >= 0.40 and usage)
        if meets:
            bits.append("meets our touchdown rule")
        rows.append((p, f"{r.get('player')} ({pos or '—'}): " + "; ".join(bits),
                     {"kind": "td", "player": r.get("player"), "team": off, "pos": pos, "p": round(p, 3)}))
    rows.sort(key=lambda x: -x[0])
    return [(t, cl) for _p, t, cl in rows[:TD_LIST]]


#: The touchdown board's books beside the best price (step AIE): the two Ethan's own rules read ("your FD/DK rule").
TD_BOARD_BOOKS = ("FanDuel", "DraftKings")
#: Scorers on the board, both teams together: Ethan's research ranks nine for a game.
TD_BOARD_ROWS = 10
#: Book names that are our own placeholders, never a book a price was posted at.
NOT_A_BOOK = ("proxy", "best", "?")
TD_BOARD_NOTE = ("Ours is our chance the player scores; fair is that chance as a price, so a price shorter than "
                 "fair asks for more than our number. The best price is the best any book posts, with the book; "
                 "FanDuel's and DraftKings' are beside it, and a dash means that book posts no price. Our picks "
                 "take no price past −250.")
#: The board's Sims column, said when the game's own sims are on file (engine/simgameboard.football_scorer_shares).
TD_BOARD_SIMS = (" Sims is how often the player scored a touchdown, running or catching, in the {n:,} games our "
                 "simulator played this game snap by snap: a second opinion, not the number our picks are made from.")


def _better_price(a, b) -> bool:
    """American price ``a`` pays more than ``b``."""
    dec = lambda o: 1.0 + (o / 100.0 if o > 0 else 100.0 / -o)                       # noqa: E731
    return dec(a) > dec(b)


def td_board_table(c: Ctx) -> dict | None:
    """THE TOUCHDOWN BOARD, AS A TABLE (step AIE, 27 November 2026). Ethan, sending his own Bears at Lions research,
    which won: "U need to be doing shit like this for our game reports ... learn from these reports and structure
    better". Its board ranks every scorer on one row each: our number, the fair price, the best price and where,
    and FanDuel's and DraftKings' beside it, which is how it read "Gibbs is −270 at FanDuel and DraftKings, −250 at
    BetMGM" at a glance. The report said each scorer in a sentence with one price. Both teams, by our chance; None
    with fewer than two priced. The sentences above it stay: they say why, and a finished game grades them. Since 7
    December a Sims column beside ours says how often each scored in the game's own sims, running or catching
    (engine/simgameboard.football_scorer_shares), as hockey's goal-scorer board does; without them, no column."""
    from .twoleg import american
    # the game's own sims (engine/simgameboard.football_scorer_shares): how often each scored in the games played
    sim = c.g.get("sim") or {}
    shares, trials = sim.get("scorers") or {}, int(_f(sim.get("trials")) or 0)
    sims = (lambda name: _f(shares.get(str(name))) if trials and isinstance(shares, dict) else None)  # noqa: E731
    rows = []
    for off in c.teams:
        for r in c.reads_for(off):
            td = r.get("td") or {}
            p = _f(td.get("model_prob"))
            if p is None or not 0 < p < 1 or not r.get("player"):
                continue
            books = {}
            for b, o in (td.get("books") or {}).items():
                try:
                    books[str(b)] = int(o)
                except (TypeError, ValueError):
                    continue
            best_book, best = str(td.get("book") or ""), _f(td.get("odds"))
            if best_book.lower() in NOT_A_BOOK:
                # Our own placeholder: a proxy line is no price at all; "best" names no one book.
                best_book, best = "", (None if best_book.lower() == "proxy" else best)
            if best is not None and -100 < best < 100:
                best = None
            for b, o in books.items():
                if best is None or _better_price(o, best):
                    best_book, best = b, o
            if best is None:
                continue
            low = {b.lower().replace(" ", ""): o for b, o in books.items()}
            each = [_odds(low.get(b.lower())) or "—" for b in TD_BOARD_BOOKS]
            pos = str(r.get("pos") or "").upper()
            rows.append((p, sims(r["player"]),
                         [f"{r['player']} ({off}{' ' + pos if pos else ''})", _pct(p), _odds(american(1.0 / p)),
                          f"{_odds(best)}{' ' + best_book if best_book else ''}"
                          + (" (past −250)" if best < TAKE_CAP else ""), *each]))
    if len(rows) < 2:
        return None
    rows.sort(key=lambda x: -x[0])
    shown = rows[:TD_BOARD_ROWS]
    with_sims = any(v is not None for _p, v, _cells in shown)
    head = ["Scorer", "Ours"] + (["Sims"] if with_sims else []) + ["Fair", "Best price", *TD_BOARD_BOOKS]
    return {"type": "table", "title": "The touchdown board", "head": head,
            "rows": [cells[:2] + ([_pct(v) if v is not None else "—"] if with_sims else []) + cells[2:]
                     for _p, v, cells in shown],
            "note": TD_BOARD_NOTE + (TD_BOARD_SIMS.format(n=trials) if with_sims else "")}


#: Players listed under "Who gets the ball inside the 20".
RZ_LIST = 4
#: How far a defence's red-zone plays allowed may move his chances this game
#: (touchdowns.RZ_SCALE_CLAMP's bounds).
RZ_FACTOR_CLAMP = (0.6, 1.4)


def rz_factor(rel) -> float | None:
    """A defence's red-zone plays allowed against an average one's
    ("15% fewer" → 0.85), clamped; None when unknown."""
    v = _f(rel)
    if v is None:
        return None
    lo, hi = RZ_FACTOR_CLAMP
    return max(lo, min(hi, 1.0 + v))


def _rz_counts(td: dict) -> tuple:
    """(words, games, a game) for his red-zone work as the play-by-play
    counted it (the touchdown row's ``goal_line``): "14 carries (5 inside
    the 5) and 2 targets (1 inside the 10)" over his last games. (None, 0,
    None) when nothing was counted."""
    gl = (td or {}).get("goal_line") or {}
    try:
        n = int(gl.get("games") or 0)
        car, tgt = int(gl.get("rz_car") or 0), int(gl.get("rz_tgt") or 0)
        i5, i10 = int(gl.get("i5_car") or 0), int(gl.get("i10_tgt") or 0)
    except (TypeError, ValueError):
        return None, 0, None
    if n <= 0 or car + tgt <= 0:
        return None, 0, None
    bits = []
    if car:
        bits.append(f"{car} carr{'y' if car == 1 else 'ies'}" + (f" ({i5} inside the 5)" if i5 else ""))
    if tgt:
        bits.append(f"{tgt} target{'' if tgt == 1 else 's'}" + (f" ({i10} inside the 10)" if i10 else ""))
    return " and ".join(bits), n, (car + tgt) / n


def _rz_season(td: dict, detail: bool = True) -> str:
    """His whole season's red-zone counts, said beside his last games (Ethan,
    2026-11-15: "add season total beside"): "21 carries (8 inside the 5) and
    3 targets in his 9 games this season"; without the inside-the-5 and
    inside-the-10 counts when ``detail`` is off (a line already inside
    brackets). "" when the season is no longer than the games counted, or
    was not read."""
    s = ((td or {}).get("goal_line") or {}).get("season") or {}
    try:
        n = int(s.get("games") or 0)
        car, tgt = int(s.get("rz_car") or 0), int(s.get("rz_tgt") or 0)
        i5, i10 = int(s.get("i5_car") or 0), int(s.get("i10_tgt") or 0)
    except (TypeError, ValueError):
        return ""
    if n <= 0 or car + tgt <= 0:
        return ""
    bits = []
    if car:
        bits.append(f"{car} carr{'y' if car == 1 else 'ies'}" + (f" ({i5} inside the 5)" if i5 and detail else ""))
    if tgt:
        bits.append(f"{tgt} target{'' if tgt == 1 else 's'}" + (f" ({i10} inside the 10)" if i10 and detail else ""))
    return f"{' and '.join(bits)} in {n} games this season"


def rz_usage_lines(c: Ctx, off: str, factor) -> list:
    """WHO GETS THE BALL INSIDE THE 20, AS COUNTS (Ethan, 2026-11-15,
    circling "carries and targets a game there, by our numbers": "we should
    be going of the actual factual numbers and not 'our numbers'. The point
    is so the user knows how many redzone touches and targets each player
    gets and how many they should get based off the match up for the game
    and offense and defense"). Each player's carries and targets inside the
    20 in his last games, from the play-by-play (engine/nflusage
    .red_zone_usage, his last RZ_WEEKS games), a game, his share of his
    team's, and what his rate comes to against this defence: times how many
    plays inside the 20 it allows against an average defence (``factor``).
    NFL: the counts are the play-by-play's. Empty where none were measured."""
    dfn = c.opp[off]
    rows = []
    for r in c.reads_for(off):
        td = r.get("td") or {}
        words, n, per = _rz_counts(td)
        if not words or not r.get("player"):
            continue
        share = _f(td.get("rz_share"))
        pos = str(r.get("pos") or "").upper()
        season = _rz_season(td)
        text = (f"{r['player']}{f' ({pos})' if pos else ''}: {words}"
                + f" in the last {n} game{'' if n == 1 else 's'} — {_num(per)} a game"
                + (f", {_pct(share)} of {off}'s" if share else "")
                + (f"; {season}" if season else "")
                + (f". Against {dfn}: about {_num(per * factor)} this game" if factor else "") + ".")
        rows.append((per, text))
    rows.sort(key=lambda x: -x[0])
    return [t for _p, t in rows[:RZ_LIST]]


def sec_redzone(c: Ctx) -> dict | None:
    """THE RED ZONE, IN PLAIN WORDS (2026-11-14). Ethan circled two of these
    lines — "(23rd of 32, 1st the stingiest)" and "(0% below the league)" — and
    wrote that the reports' wording "doesn't make sense or is hard to read". A
    rank is said from its near end ("the 10th-worst rate"), a number near the
    league is "about average", and the red zone is "inside the 20"."""
    nums = c.scan.get("numbers") or {}
    rz = c.scan.get("redzone") or {}
    lines, marks, usage = [], {}, {}
    for off in c.teams:
        dfn = c.opp[off]
        o, d = (nums.get(off) or {}).get("rz_off") or {}, (nums.get(dfn) or {}).get("rz_def") or {}
        if _f(o.get("value")) is not None and _f(d.get("value")) is not None:
            of = o.get("of") or c.n_teams
            po = _place(o.get("rank"), of) if o.get("rank") else ""
            pd = _place(d.get("rank"), d.get("of") or of) if d.get("rank") else ""
            lines.append(f"{off} scores a touchdown on {_pct(o['value'])} of its trips inside the 20"
                         + (f" ({po} rate in the league)" if po else "")
                         + f". {dfn}'s defense gives up a touchdown on {_pct(d['value'])} of them"
                         + (f" ({pd})" if pd else "") + ".")
        ro, rd = rz.get(off) or {}, rz.get(dfn) or {}
        if ro.get("what") and _f(ro.get("off")) is not None and _f(rd.get("def")) is not None:
            # College's: drives that reach the opponent's 40, raw.
            rel_o, rel_d = _f(ro.get("off_rel")), _f(rd.get("def_rel"))
            vo, vd = _than_average(rel_o), _than_average(rel_d, who="defense")
            _than_marks(marks, vo, rel_o, vd, rel_d)
            lines.append(f"{off} gets about {_num(ro['off'])} drives a game to the opponent's 40"
                         + (f" ({vo})" if vo else "")
                         + f"; {dfn}'s defense allows about {_num(rd['def'])}" + (f" ({vd})" if vd else "") + ".")
        elif _f(ro.get("off")) is not None and _f(rd.get("def")) is not None:
            rel_o, rel_d = _f(ro.get("off_rel")), _f(rd.get("def_rel"))
            vo, vd = _than_average(rel_o), _than_average(rel_d, who="defense")
            _than_marks(marks, vo, rel_o, vd, rel_d)
            factor = rz_factor(rel_d)
            lines.append(f"{off} runs about {_num(ro['off'])} plays a game inside the opponent's 20"
                         + (f" ({vo})" if vo else "")
                         + f"; {dfn}'s defense allows about {_num(rd['def'])}" + (f" ({vd})" if vd else "")
                         + ". Both are adjusted for the teams they've played."
                         + (f" This game: about {_num(float(ro['off']) * factor)} for {off}." if factor else ""))
            usage[off] = rz_usage_lines(c, off, factor)
        if not usage.get(off):
            # College (and an NFL player with no play-by-play rows): his
            # red-zone carries and catches a game, as his usage has them.
            chances = sorted(((r.get("player"), _f((r.get("td") or {}).get("rz_before")))
                              for r in c.reads_for(off)), key=lambda x: -(x[1] or 0))
            chances = [(p, v) for p, v in chances if p and v and v >= 0.3][:3]
            if chances:
                lines.append(f"Who gets {off}'s chances inside the 20: "
                             + ", ".join(f"{p} (about {_num(v)} a game)" for p, v in chances)
                             + " — red-zone carries and catches.")
    blocks = [_list(lines)] if lines else []
    if blocks and marks:
        blocks[0]["marks"] = marks
    for off in c.teams:
        if usage.get(off):
            blocks += [_h(f"Who gets the ball inside the 20 for {team_np(c, off)}"), _list(usage[off])]
        scorers = td_chance_pairs(c, off)
        if scorers:
            blocks += [_h(f"Who can score for {team_np(c, off)}"), _claimed_list(scorers)]
    board = td_board_table(c)
    if board:
        blocks.append(board)
    if not blocks:
        return None
    return _section("redzone", "Red zone", blocks)


#: The schedule notes' own heads (engine/fatigue.state_for), as the team's
#: sentence: "DET: Off a bye: 14 days…" read as two labels in a row.
REST_HEADS = (("Off a bye: ", "{t} comes off a bye: "), ("Short week: ", "{t} is on a short week: "),
              ("Rest edge: ", "{t} has the rest edge: "), ("Rest deficit: ", "{t} is short on rest: "),
              ("Body clock: ", "{t}'s body clock: "), ("Neutral site: ", "Neutral site: "))


def rest_words(t: str, opp, note: str) -> str:
    """"Off a bye: 14 days of rest and two weeks to prepare" for DET →
    "DET comes off a bye: 14 days of rest and two weeks to prepare";
    "the opponent's 7" names the opponent. A note with no known head is
    "DET: …" as before."""
    n = str(note or "")
    if opp:
        n = n.replace("the opponent's", f"{opp}'s")
    for head, said in REST_HEADS:
        if n.startswith(head):
            return said.format(t=t) + n[len(head):]
    return f"{t}: {n}"


def sec_context(c: Ctx) -> dict | None:
    lines = []
    fat = (c.result.get("fatigue") or {}).get("teams") or {}
    for t in c.teams:
        f = fat.get(t) or {}
        # The side with less rest says "Rest deficit", the other "Rest
        # edge" — the same fact twice; the edge is kept.
        notes = [str(n) for n in f.get("notes") or [] if n and not str(n).startswith("Rest deficit")]
        # A BYE AND ITS REST EDGE ARE ONE FACT (step AHY): "DET comes off a bye: 14 days of rest and two weeks to
        # prepare" sat over "DET has the rest edge: 14 days to GB's 7".
        bye = next((n for n in notes if n.startswith("Off a bye: ")), None)
        edge = next((n for n in notes if n.startswith("Rest edge: ")), None)
        m = _re.match(r"Rest edge: (\d+) days to the opponent's (\d+)$", edge or "")
        if bye and m:
            notes = [f"Off a bye: {m.group(1)} days of rest to the opponent's {m.group(2)}, and two weeks to "
                     f"prepare"] + [n for n in notes if n not in (bye, edge)]
        if f.get("rest_days") and f.get("rest_band") not in (None, "", "normal week") \
                and not any("days" in n for n in notes):
            notes.insert(0, f"{f['rest_days']} days of rest ({f['rest_band']})")
        for n in notes:
            line = rest_words(t, c.opp.get(t), n)
            if line not in lines:
                lines.append(line)
    spots = {}
    if c.sched_row is not None:
        try:
            from .spots import game_spots
            spots = {t: game_spots(c.sched, c.sched_row, t, c.staff) for t in c.teams}
        except Exception:                                    # noqa: BLE001
            spots = {}
    said_prime = said_rematch = False
    pp = ((c.result.get("playoff_picture") or {}).get("teams") or {})
    for t in c.teams:
        s = spots.get(t) or {}
        if s.get("primetime") and not said_prime:
            lines.append(f"Prime time: {s['primetime']}")
            said_prime = True
        if s.get("div_rematch") and not said_rematch:
            lines.append("Division rivals: the " + s["div_rematch"].split(" meeting")[0] + " meeting this season")
            said_rematch = True
        if s.get("long_trip") and not is_neutral(c):
            lines.append(f"{t} travels {s['long_trip']}")
        if s.get("new_coach"):
            lines.append(f"{t} plays {s['new_coach']}")
        if s.get("altitude"):
            lines.append(f"{t} plays {s['altitude']}")
        if s.get("surface_switch"):
            lines.append(f"{t} plays on {s['surface_switch']}")
        # WHO IS IN AND WHO IS OUT, ONCE (29 December 2026): the schedule's facts said "BUF has clinched its division"
        # and the picture, two lines on, "BUF: clinched — division". The picture's is said, which reads the proofs of
        # the playoff page too; the schedule's where the board has no picture of the club.
        r = pp.get(t) or {}
        if not r.get("status") and s.get("late_season"):
            lines.append(_sentence(s["late_season"]))
        elif str(r.get("status") or "").startswith("clinched") and t not in (c.result.get("last_game") or {}):
            lines.append(f"The {c.name(t)} have {r['status']}")
        elif r.get("status") == "eliminated":
            lines.append(f"The {c.name(t)} are out of the playoff race")
        if r.get("note"):
            lines.append(f"{t}: {r['note']}")
    from .playoffbacks import say as _second_say
    second = _second_say((c.result.get("playoff_picture") or {}).get("second_backs") or {}, c.teams, c.name)
    if second:
        lines.append(second)
    calls = tendency_lines(c)
    blocks = [_list(lines)]
    if calls:
        blocks += [_h("How the coaches call it"), _list(calls),
                   {"type": "note", "text": "Fourth downs count at 2 yards or fewer to go, past the team's own "
                                            "30, with its win chance between 10% and 90%; pass rates leave out "
                                            "the last two minutes of each half. From this season's "
                                            "play-by-play."}]
    return _section("context", "Coaching and the schedule", blocks)


def tendency_lines(c: Ctx) -> list:
    """Each team's calls this season (engine/gamescan.season_numbers'
    counts): fourth-and-short, two-point tries, and how often it passes
    two scores up and two scores down."""
    out = []
    for t in c.teams:
        n = (c.scan.get("numbers") or {}).get(t) or {}
        k = n.get("counts") or {}
        if not k.get("weeks"):
            continue
        bits = []
        if k.get("go4_opps"):
            r = n.get("go4_rate") or {}
            bits.append(f"went for it on {k.get('go4_att', 0)} of {_count(k['go4_opps'], 'fourth-and-short')}"
                        + (f" ({_rank_word(r, 'most', 'least')} often)" if r.get("rank") else "")
                        + (f" and converted {k.get('go4_conv', 0)}" if k.get("go4_att") else ""))
        else:
            bits.append("has not faced a fourth-and-short in the balance")
        tries = int(k.get("two_pt_att") or 0)
        bits.append(f"tried {_count(tries, 'two-point conversion')} ({k.get('two_pt_conv', 0)} good)"
                    if tries else "has not tried a two-point conversion")
        lp, tp = n.get("lead_pass") or {}, n.get("trail_pass") or {}
        if _f(lp.get("value")) is not None:
            bits.append(f"passes on {_pct(lp['value'])} of plays up by 8 or more")
        if _f(tp.get("value")) is not None:
            bits.append(f"on {_pct(tp['value'])} down by 8 or more")
        out.append(f"{t} {_join(bits)}")
    return out


#: The simulator's six margin buckets (engine/drivesim.summary), home − away.
SIM_BUCKETS = (("home", 15, None), ("home", 8, 14), ("home", 1, 7),
               ("away", 1, 7), ("away", 8, 14), ("away", 15, None))


#: The game plan's script names (engine/gamescript.ARCHETYPES) in a
#: reader's words — the names stay in gamescript, where the fantasy page
#: shows them and gameplan.script_sign reads its leans.
SCRIPT_WORDS = {"everyone eats": "a high-scoring, close game, good for both offenses",
                "favorite runs, dog throws": "a high-scoring game with a clear favorite: the favorite "
                                             "runs the ball, the underdog throws",
                "floor, no ceiling": "a low-scoring game with a clear favorite",
                "nobody's good": "a low-scoring, close game"}

#: What one side's script says (gamescript.for_team's lean), plainly.
SCRIPT_LEANS = {"favored in a shootout — everyone eats": "favored in a high-scoring game that's good "
                                                         "for both offenses",
                "leads late and runs the clock — run volume up, pass volume a little down":
                    "expected to lead late and run out the clock: more runs, a few fewer passes",
                "expected to trail and throw — pass volume up, the run shelved":
                    "expected to trail and throw: more passes, fewer runs",
                "close game, both offenses stay in it": "in a close game where both offenses stay in it",
                "no favorite — the number says nothing about who leads":
                    "in a game with no favorite, so the line doesn't say who leads"}


def script_words(name) -> str:
    """"Everyone eats" → "a high-scoring, close game, good for both offenses";
    a name with no plain version is said as it is, lower-cased."""
    n = str(name or "").strip()
    return SCRIPT_WORDS.get(n.lower(), n[:1].lower() + n[1:])


def script_lean_words(line: str) -> str:
    """A game-plan line with its script lean said plainly: "DET favored in
    a shootout — everyone eats." → "DET favored in a high-scoring game
    that's good for both offenses."."""
    out = str(line or "")
    for old, new in SCRIPT_LEANS.items():
        out = out.replace(old, new)
    return out


def confidence_words(conf) -> str:
    """" (moderate confidence)"; the high band's own sentence ("high —
    favorites this size win ~79%") read "(high — favorites this size win
    ~79% confidence)" — it is " (high confidence: favorites this size win
    about 79% of the time)"; the coin flip says not to lean on it."""
    s = str(conf or "").strip()
    if not s:
        return ""
    if s.startswith("high"):
        import re
        m = re.search(r"(\d+)%", s)
        return (f" (high confidence: favorites this size win about {m.group(1)}% of the time)" if m
                else " (high confidence)")
    if s.startswith("coin flip"):
        return " (a coin flip, so don't lean on it)"
    return f" ({s} confidence)"


#: ETHAN'S FOUR SCRIPTS (his NFL Bet checking method, rule 6: "Build several
#: realistic scripts before choosing props … Then determine whether the prop
#: survives multiple realistic scripts. Prefer props that can hit under
#: multiple scripts"), each a share of the simulator's games: A the favorite
#: by 8–14, B the underdog wins, C the favorite by 1–7, D the favorite by 15+.
SCRIPT_KEYS = ("A", "B", "C", "D")


def script_shares(c: Ctx) -> tuple | None:
    """(favorite, underdog, {A: share, …}) off the simulator, or None."""
    hist = (c.g.get("sim") or {}).get("margin_hist") or []
    if len(hist) != len(SIM_BUCKETS):
        return None
    try:
        by = {(side, lo): float(p) for (side, lo, _hi), p in zip(SIM_BUCKETS, hist)}
    except (TypeError, ValueError):
        return None
    home_win = by[("home", 15)] + by[("home", 8)] + by[("home", 1)]
    fav, dog = (c.home, c.away) if home_win >= 0.5 else (c.away, c.home)
    f = "home" if fav == c.home else "away"
    d = "away" if f == "home" else "home"
    return fav, dog, {"A": by[(f, 8)], "B": by[(d, 1)] + by[(d, 8)] + by[(d, 15)], "C": by[(f, 1)],
                      "D": by[(f, 15)]}


def script_blocks(c: Ctx) -> list:
    """The four scripts with their shares and who each one feeds.

    WHO GAINS, MEASURED (29 December 2026, engine/scriptodds: every man's own games of 2015 to 2026 against what he usually
    did). What stood here was a rule of thumb, and half of it was backwards. A favorite's back is not "at risk on overs"
    in a blowout: his rushing yards beat his usual in 61% of games won by 15 or more, 45% in all (2,777). The side behind
    gets no garbage-time catches: its receivers' yards beat their usual in 31% of games lost by 15 or more, 40% in all
    (5,327). And nobody throws more in a rout: an attempts over lands in 26% of them, 61% of losses by a score. The list
    of picks that "hold up in the most scripts" went with it: it was built on the same rule, and it named the report's
    picks before they had posted. How each pick holds up is a section of its own now, for every league (`sec_kinds`)."""
    got = script_shares(c)
    if not got:
        return []
    fav, dog, share = got
    mine = {t: c.reads_for(t) for t in c.teams}

    def lead_back(t):
        backs = [r for r in mine[t] if str(r.get("pos") or "").upper() in ("RB", "FB")
                 and (_usage(r).get("carry_share") or 0) > 0]
        return max(backs, key=lambda r: _usage(r).get("carry_share") or 0).get("player") if backs else ""

    def target(t):
        rec = [r for r in mine[t] if (_usage(r).get("tgt_share") or 0) > 0]
        return max(rec, key=lambda r: _usage(r).get("tgt_share") or 0).get("player") if rec else ""

    def qb(t):
        q = [r for r in mine[t] if str(r.get("pos") or "").upper() == "QB"]
        return q[0].get("player") if q else ""
    fb, ft, fq = lead_back(fav), target(fav), qb(fav)
    db, dt, dq = lead_back(dog), target(dog), qb(dog)

    def trail(back, passer, team):
        """The side behind: its passer throws more, its back runs less."""
        return (f"{team} throws more" + (f" ({passer})" if passer else "")
                + " and runs less" + (f" ({back})" if back else ""))
    # EACH SCRIPT SAYS ITS OWN MARGIN (step AHY, 26 November 2026). Script C read "a close game (21% of the
    # simulated games)" two lines under "45% are decided by 8 points or fewer": it counts only the favorite's
    # close wins, B every underdog win (it read "GB leads"), D only the favorite's blowouts. Said as the table
    # above says them and as the finished game's check does (reportfacts.SCRIPT_SAID), short enough that the
    # page still sets the lead-in in bold (report.js `named`, 60 characters).
    who = {
        "A": (f"{fav} by 8 to 14", f"{fb or fav + chr(8217) + 's lead back'} gets the most carries of all, and "
              + trail(db, dq, dog)),
        "B": (f"{dog} wins", f"{db or dog + chr(8217) + 's lead back'} gets more carries, and " + trail(fb, fq, fav)),
        "C": (f"{fav} by 1 to 7", "the best kind for passing and catching on both sides"
              + (f": {_join([p for p in (fq, dq, ft, dt) if p])} all do a little better than usual"
                 if sum(bool(p) for p in (fq, dq, ft, dt)) > 1 else "")),
        "D": (f"{fav} by 15 or more", f"{fb or fav + chr(8217) + 's lead back'}{chr(8217)}s best kind for yards and "
              f"touchdowns, while every {dog} over does worse"
              + (f", {dt}{chr(8217)}s catches and yards too" if dt else ", its receivers too")),
    }
    lines = [f"Script {k}, {who[k][0]} ({_pct(share[k])} of the simulated games): {who[k][1]}"
             for k in SCRIPT_KEYS]
    return [_h("Four scripts"), _list(lines)]


def script_claim(sc: dict) -> dict | None:
    """What a finished game checks the lines' script by (engine/reportfacts):
    the two halves of its name, high- or low-scoring and close or a clear
    favorite, at engine/gamescript's own cuts."""
    from .gamescript import ARCHETYPES, BIG_SPREAD, HIGH_TOTAL
    name = str((sc or {}).get("archetype") or "").strip().lower()
    key = next((k for k, (n, _r) in ARCHETYPES.items() if n.lower() == name), None)
    if not key:
        return None
    return {"kind": "script", "scoring": key[0], "shape": key[1], "cut": HIGH_TOTAL, "big": BIG_SPREAD,
            "fav": str(sc.get("favorite") or "")}


def sec_scripts(c: Ctx) -> dict | None:
    blocks = []
    sc = (c.plan.get("script") or {})
    step = next((s for s in c.plan.get("steps") or [] if isinstance(s, dict) and s.get("key") == "line"), {})
    if sc.get("archetype"):
        para = _p(f"How the lines say this game is likeliest to go: {script_words(sc['archetype'])}"
                  + confidence_words(sc.get("confidence")))
        claim = script_claim(sc)
        if para and claim:
            para["claim"] = claim
        blocks.append(para)
    plan_lines = [script_lean_words(str(x)) for x in step.get("lines") or [] if x][1:]
    if plan_lines:
        blocks.append(_list(plan_lines))
    sim = c.g.get("sim") or {}
    hist = sim.get("margin_hist") or []
    if len(hist) == len(SIM_BUCKETS):
        rows = []
        for (side, lo, hi), p in zip(SIM_BUCKETS, hist):
            team = c.home if side == "home" else c.away
            span = f"{lo}+" if hi is None else f"{lo}–{hi}"
            rows.append([f"{team} by {span}", _pct(p)])
        blocks.append({"type": "table", "title": "How the simulated games ended",
                       "head": ["Result", "Share"], "rows": rows,
                       "note": (f"{int(sim.get('trials') or 0):,} games played {sim_how(sim)} from the "
                                f"lines and {sim_from(sim)}. A simulation, not a pick."
                                if sim.get("trials") else "A simulation, not a pick.")})
    bits = []
    if _f(sim.get("one_score")) is not None:
        bits.append(f"{_pct(sim['one_score'])} are decided by 8 points or fewer")
    if _f(sim.get("blowout")) is not None:
        bits.append(f"{_pct(sim['blowout'])} by 14 or more")
    if bits:
        blocks.append(_p(f"Of the simulated games, {_join(bits)}"))
    # ETHAN'S FOUR SCRIPTS (`script_blocks`).
    blocks += script_blocks(c)
    return _section("scripts", "How the game could go", blocks)


def _pick_words(p: dict) -> str:
    """"Over 4.5 receptions (−110, 62%)" — one board row as a read's card says it."""
    side = str(p.get("side") or "").strip().lower()
    side = "Over" if side in ("over", "yes") else "Under" if side in ("under", "no") else side.capitalize()
    line = _f(p.get("line"))
    what = str(p.get("market_label") or p.get("market") or "").replace("_", " ").lower()
    bits = [b for b in (_odds(p.get("odds")), _pct(p.get("model_prob"))) if b]
    return " ".join(x for x in (side, f"{line:g}" if line is not None else "", what) if x) + (
        f" ({', '.join(bits)})" if bits else "")


def read_pick(r: dict) -> str:
    """WHAT THE BOARD DID WITH THIS READ, in one line (Ethan, 2026-11-14: "it
    would not make any sense to make players favoitable and breakout
    canidates and not give them props and some for players we thinnk will do
    bad, it doesnt make sense to not take the unders"): his Most Likely pick
    on the read's side (engine/gamescan.stamp_picks), else his matchup pick
    there (engine/matchpicks.stamp_reads — every read the data backs has
    one) with the one board's word on it, else the list's pick the other
    way, else why the data does not back a bet on the read — never a forced
    pick (Ethan: "we wanna make sure we are not forcing picks and bets").
    "" when none of his props is priced."""
    if not isinstance(r, dict):
        return ""
    # A read, not a bet (READ_ONLY): the number with no price to take it at.
    rank_only = "a market we can rank but not price yet"
    if r.get("pick"):
        if read_only(r["pick"]):
            return f"A read, not a bet: {_pick_words(r['pick'])} — {rank_only}"
        take = take_at(r["pick"].get("model_prob"))
        return f"Most Likely pick: {_pick_words(r['pick'])}" + (f" — take it at {take}" if take else "")
    mp = r.get("matchup_pick")
    if isinstance(mp, dict) and mp:
        # Held back by the one board (the NFL's 60%: Ethan, "hold them
        # back"), and said so (engine/likelyboard._read_picks_follow_the_board).
        if mp.get("held_note"):
            why = str(mp["held_note"])
            why = why[len("held back:"):].strip() if why.lower().startswith("held back:") else why
            return f"Matchup pick, held back: {_pick_words(mp)} — {why}"
        if read_only(mp):
            return f"A read, not a bet: {_pick_words(mp)} — {rank_only}"
        tier = f" ({mp['tier_label']})" if mp.get("tier_label") else ""
        take = take_at(mp.get("model_prob"))
        return f"Matchup pick{tier}: {_pick_words(mp)}" + (f" — take it at {take}" if take else "")
    if r.get("pick_other_side"):
        return (f"Our Most Likely pick on this player goes the other way: {_pick_words(r['pick_other_side'])} — "
                f"our number disagrees with this read")
    # NO FORCED PICK (engine/matchpicks.not_backed): why the data does not
    # back a bet on the read.
    if (r.get("read_no_pick") or {}).get("why"):
        return f"No pick: {r['read_no_pick']['why']}"
    best = ((r.get("no_pick") or {}).get("best")) or {}
    p = _f(best.get("model_prob"))
    if p is not None and p < 0.5:
        return (f"No pick: our number disagrees with this read — the likeliest "
                f"{'over' if str(best.get('side')).lower() == 'over' else 'under'} is {_pick_words(best)}")
    return ""


def sec_watch(c: Ctx) -> dict | None:
    """THE RESEARCH'S BREAKOUT CANDIDATES AND FADES (engine/breakouts;
    Ethan, 2026-11-15: "finding breakout ... that research is already done
    for me for each game, for every sport"). Each player's case as his
    research reports wrote it: every measured reason (his role, the
    defense's leak to him, the game), his work, his form, his pick on the
    read's side and the main way it loses, the strongest case first. A fade
    is a featured role who is not his team's go-to scorer (a go-to scorer's
    touchdowns go through him whatever the yards say: readlogic rule 3)."""
    from .breakouts import blocks as _lists
    blocks = _lists(c.reads, pick_fn=read_pick, role_fn=_role_line,
                    # A key player's season is on his card under "Who's
                    # guarding who" already; the rest carry theirs here.
                    form_fn=lambda r: None if _is_key(r) else form_lines(c, r),
                    fade_ok=lambda r: _is_key(r) and not _go_to(r), vol=_volume, head_fn=_h,
                    # Every key player with a good read is named (step AHZ).
                    key_fn=_is_key)
    blocks += even_blocks(c, blocks)
    blocks += no_play_blocks(c)
    blocks += role_blocks(c)
    return _section("watch", "Players to watch", blocks)


def even_blocks(c: Ctx, blocks: list) -> list:
    """THE KEY PLAYERS WITH NO EDGE EITHER WAY, NAMED (step AHZ; Ethan, 26 November: "Not mentioning key players at all
    makes it seem like they are a bad bet"). A key player (the report's matchup cards) whose read leans neither way is
    on no list above; one sentence names them, team by team, so a reader never takes silence for a fade."""
    listed = {str(it.get("player") or "") for b in blocks if b.get("type") == "verdicts" for it in b.get("items") or []}
    by_team: dict = {}
    for r in c.reads:
        if _is_key(r) and r.get("read") == "neutral" and str(r.get("player") or "") not in listed \
                and not r.get("availability"):
            by_team.setdefault(r.get("team"), []).append(r)
    parts, n = [], 0
    for t in c.teams:
        mine = sorted(by_team.get(t) or [], key=lambda r: -_volume(r))
        if mine:
            n += len(mine)
            parts.append(f"{team_owner(c, t)} " + _join([f"{r.get('player')}"
                                                          + (f" ({pos_word(c, r.get('pos'))})"
                                                             if pos_word(c, r.get("pos")) else "")
                                                          for r in mine]))
    if not parts:
        return []
    # The matchup's word, not "our numbers": a pick on the same player (a touchdown, say) is our projection's, and the
    # line said "our numbers lean neither way" beside it (step AIA).
    said = ("the matchup leans neither way for these players, so they are neither breakout candidates nor fades. Each "
            "one's case is under Who's guarding who; a pick on any of them comes from our projection, not the matchup"
            if n > 1 else
            "the matchup leans neither way, so the read is neither a breakout nor a fade. The case is under Who's "
            "guarding who; a pick on this player comes from our projection, not the matchup")
    return [_h("No edge either way"), _p(cap("; ".join(parts)) + ": " + said)]


#: How many of the closest candidates a game with no qualifying play names.
CLOSEST_N = 3


def no_play_blocks(c: Ctx) -> list:
    """NEVER FORCE A BET (Ethan's NFL Bet checking method, rule 26: "If
    nothing clears the thresholds: No qualifying plays at current lines.
    Then list: closest candidates, current line, required line movement").
    A game whose reads carry no posted pick says so, then names the closest
    — each read's likeliest number on its side — with the price it would
    need. Nothing when a pick stands or no read was priced."""
    posted = [r for r in c.reads if r.get("pick") or ((r.get("matchup_pick") or {}) and
                                                     not (r.get("matchup_pick") or {}).get("held_note"))]
    if posted or not c.reads:
        return []
    near = []
    for r in c.reads:
        best = (r.get("no_pick") or {}).get("best") or {}
        p = _f(best.get("model_prob"))
        if p is None or not best.get("market"):
            continue
        take = take_at(p)
        near.append((p, f"{r.get('player')}: {_pick_words(best)}"
                        + (f" — worth it at {take}" if take and p >= 0.5 else " — our number is under even")))
    if not near:
        return []
    near.sort(key=lambda x: -x[0])
    return [_h("No qualifying plays at current lines"),
            _p("No pick in this game clears the bar at today's prices. Below are the closest, with the "
               "price each would need"),
            _list(t for _p, t in near[:CLOSEST_N])]


def role_blocks(c: Ctx) -> list:
    """The role changes the detector sees in this game (engine/rolechange,
    by way of the ideas file): his share before the change and since."""
    rows = ((c.ideas.get("role") or {}).get("rows")) or []
    lines = []
    for x in rows[:6]:
        before, after = _f(x.get("before")), _f(x.get("after"))
        n = int(x.get("games_ago") or 0)
        if before is None or after is None or not n:
            continue
        word = "up" if after > before else "down"
        lines.append(f"{x.get('player')} ({x.get('team')}): {str(x.get('label') or '').lower()} {word} to "
                     f"{_pct(after)} over the last {_plural(n, 'game')}, from {_pct(before)} before — the "
                     f"detector is {_pct(x.get('changed'))} sure the change is real")
    if not lines:
        return []
    held = any(x.get("holds") for x in rows)
    note = ("The detector reads each player's weekly share for a break in it. "
            + ("It beat the four-week average on held-out seasons, so the board reads it."
               if held else "It has not yet beaten the four-week average on held-out seasons, so "
                            "this is a reading — nothing on the board moves on it."))
    return [_h("Roles on the move"), _list(lines), {"type": "note", "text": note}]


def _indoors(g: dict) -> bool:
    """A game under a roof: the weather is not its story."""
    w = g.get("weather") or {}
    return bool(w.get("dome") or g.get("indoor") or str(g.get("roof") or "").lower() in ("dome", "closed"))


def _air_words(w: dict, *, where: bool = True) -> list:
    """["38°F", "wind 14 mph from the NW"] from a forecast, each only when it is known."""
    bits = []
    if _f(w.get("temp_f")) is not None:
        bits.append(f"{_num(w['temp_f'], 0)}°F")
    if _f(w.get("wind_mph")) is not None:
        bits.append(f"wind {_num(w['wind_mph'], 0)} mph"
                    + (f" from the {w['wind_dir']}" if where and w.get("wind_dir") else ""))
    return bits


def sec_weather(c: Ctx) -> dict | None:
    g = c.g
    w = g.get("weather") or {}
    cond = g.get("conditions") or {}
    st = g.get("stadium") or {}
    lines = []
    indoors = _indoors(g)
    if indoors:
        lines.append(st.get("plays") or "Indoors — no weather")
    elif w.get("forecast"):
        # A forecast only: the build's placeholder (measured False) and
        # today's conditions are never the game's (engine/weather, #92).
        bits = _air_words(w)
        if _f(w.get("gust_mph")) is not None and _f(w.get("wind_mph")) is not None \
                and float(w["gust_mph"]) >= float(w["wind_mph"]) + 5:
            bits.append(f"gusts to {_num(w['gust_mph'], 0)} mph")
        if _f(w.get("precip_chance")) is not None and w["precip_chance"] > 0:
            bits.append(f"{_pct(w['precip_chance'])} chance of rain")
        if _f(w.get("precip_in")) is not None and float(w["precip_in"]) >= 0.01:
            # how hard (15 December 2026): the game's hardest hour, in the words the National Weather Service uses
            amt = float(w["precip_in"])
            how = "heavy" if amt >= 0.30 else "moderate" if amt >= 0.10 else "light"
            bits.append(f"{how} at its hardest, about {amt:.2f} in. an hour")
        if w.get("snow"):
            bits.append("snow")
        elif w.get("rain"):
            bits.append("rain")
        if bits:
            lines.append("Forecast for kickoff: " + ", ".join(bits))
    if not indoors and st.get("plays"):
        lines.append(st["plays"])
    if not indoors:
        # HARSH WEATHER, SAID WHERE IT ACTS (engine/gameparlays.harsh_over, 15 December 2026)
        from . import gameparlays as _gp
        hard = _gp.harsh_over(getattr(c, "sport", ""), {"market": "pass_yds", "side": "Over"}, w)
        if hard:
            lines.append(f"Harsh weather ({hard}): passing and receiving overs here ride none of the game's parlays "
                         "and give their card seat to the player's other pick. In games like this a team's passing "
                         "came in under 70% of what the weather cut expects a quarter to a third of the time, "
                         "against about one in seven in fair weather")
    for why in cond.get("why") or []:
        # Indoors is said once (the venue's own line), never twice.
        if why and why not in lines and not (indoors and ("dome" in str(why).lower() or "indoor" in str(why).lower())):
            lines.append(str(why))
    lines += kick_lines(c)
    return _section("weather", "Weather and venue", [_list(lines)])


def kick_lines(c: Ctx) -> list:
    """The kicking air (engine/kickphysics.conditions): said for an outdoor
    game with a real forecast, or for any game a thousand feet up — an
    indoor game at sea level kicks in the air every other one does."""
    k = c.ideas.get("kicks") or {}
    dev = _f(k.get("density_dev"))
    if dev is None:
        return []
    w = c.g.get("weather") or {}
    alt = _f(k.get("altitude_ft")) or 0.0
    if not ((not k.get("dome") and w.get("forecast")) or alt >= 1000):
        return []
    where = ["indoors"] if k.get("dome") else (
        [f"{_num(k['temp_f'], 0)}°F"] if _f(k.get("temp_f")) is not None else [])
    if alt >= 1000:
        where.append(f"{int(alt):,} feet up")
    if abs(dev) < 0.02:
        feel = "close to sea-level air, so kicks fly about as they do anywhere"
    elif dev < 0:
        feel = (f"{_pct(abs(dev))} thinner than air at sea level, so kicks carry "
                f"{'noticeably ' if dev <= -0.08 else ''}farther")
    else:
        feel = (f"{_pct(dev)} denser than air at sea level, so kicks die "
                f"{'noticeably ' if dev >= 0.08 else ''}sooner")
    out = [f"Kicking air ({', '.join(where)}): {feel}" if where else f"Kicking air: {feel}"]
    if _f(k.get("plays_like_50")) is not None:
        out.append(f"A 50-yard try here plays like a {_num(k['plays_like_50'])}-yarder at sea level")
    wp = k.get("wind_parts") or {}
    if _f(wp.get("along")) is not None and _f(wp.get("across")) is not None:
        out.append(f"The wind runs about {_num(abs(wp['along']), 0)} mph along the field and "
                   f"{_num(abs(wp['across']), 0)} mph across it")
    return out


def sec_before(c: Ctx) -> dict | None:
    lines = []
    g = c.g
    try:
        if c.sport != "nfl":
            raise ValueError("no inactives list")
        hh, mm = (int(x) for x in str(g.get("kickoff") or "").split(":")[:2])
        t = _dt.datetime(2000, 1, 1, hh, mm) - _dt.timedelta(minutes=INACTIVES_BEFORE_MIN)
        lines.append(f"The inactive list comes out about {_clock(t.hour, t.minute)} ET, "
                     f"{INACTIVES_BEFORE_MIN} minutes before kickoff")
    except ValueError:
        pass
    for r in c.scan.get("injuries") or []:
        if isinstance(r, dict) and str(r.get("status") or "").upper() == "QUESTIONABLE":
            lines.append(f"{r.get('player')} ({r.get('team')}) is questionable"
                         + (f". {r['opens'][0].upper()}{r['opens'][1:]}" if r.get("opens") else ""))
    w = g.get("weather") or {}
    if w.get("forecast") and not w.get("dome"):
        lines.append("The forecast can still change; we use the forecast for kickoff, not today's weather")
    games = [((c.units.get(t) or {}).get("games")) for t in c.teams]
    # College's `games` is plays over 70 (gamescan.cfb_ratings, `basis`),
    # so it is said as plays on file, never as games played.
    by_plays = any((c.units.get(t) or {}).get("basis") == "plays" for t in c.teams)
    if any(n is not None and n < 4 for n in games):
        lines.append("Small sample: " + _join((f"{t} has about {_plural(n, 'game')} of plays on file" if by_plays
                                                else f"{t} has played {_plural(n, 'game')}")
                                               for t, n in zip(c.teams, games) if n is not None)
                     + " this season, so last season counts for more in every rank")
    if g.get("price_stale"):
        lines.append("The game lines on this page are older than the build — check the price "
                     "before you trust the market section")
    behind = (c.result.get("data_freshness") or {}).get("behind") or []
    if behind:
        lines.append(f"Not yet updated for the last week played: {_join(str(b) for b in behind)}")
    if c.sport == "nfl":
        # THE REFEREE ONCE HE IS NAMED (engine/nflrefs; Ethan's D, 2026-10-24),
        # with his games beside the league's and the measured caveat.
        from .nflrefs import words as _ref_words
        lines.append(_ref_words(g.get("officials") or {}) or OFFICIALS)
    return _section("before", "Before kickoff", [_list(lines)])


#: How many of each the report's own text lists (engine/reportwatch keeps
#: more, and the page's live card shows what lands after the build).
NEWS_IN_REPORT, UPDATES_IN_REPORT = 6, 8
_WATCH: dict = {"mtime": None, "doc": {}}


def _watch_doc() -> dict:
    """The watch file (engine/reportwatch), read again only when it changes:
    every game's report in a build reads the same look."""
    from . import reportwatch
    try:
        mtime = reportwatch.WATCH_PATH.stat().st_mtime
    except OSError:
        return {}
    if _WATCH["mtime"] != mtime:
        _WATCH.update(mtime=mtime, doc=reportwatch.read())
    return _WATCH["doc"]


def update_words(c: Ctx, u: dict) -> str:
    """One injury report move in words: "Rashee Rice, the Chiefs' wide
    receiver: questionable to out (knee)"."""
    team = u.get("team") or ""
    club = c.name(team) if team else ""
    own = (club + ("'" if club.endswith("s") else "'s")) if club else ""
    pos = (POS_WORDS.get(c.sport) or {}).get(str(u.get("pos") or "").upper(), "")
    who = f"{u.get('player')}" + (f", the {own} {pos}" if own and pos else f" ({club})" if club else "")
    was, now = str(u.get("from") or "").lower(), str(u.get("to") or "").lower()
    move = f"{was} to {now}" if was else f"newly listed as {now}"
    if now == "active":
        move = f"cleared to play (was {was})" if was else "cleared to play"
    what = f" ({str(u['injury']).lower()})" if u.get("injury") and now != "active" else ""
    if u.get("word") in ("in", "out"):
        # His newest word, the designation unchanged (engine/reportwatch.lean, step ABT).
        move = f"{now}{what}, now expected to {'play' if u['word'] == 'in' else 'miss the game'}" + \
            (f", per {u['by']}" if u.get("by") else "")
        what = ""
    elif u.get("word") in ("probable", "questionable", "doubtful", "game-time decision"):
        # Under ESPN's bare "Day-To-Day", the league's own word for the game (step ABU).
        move = f"{now}{what}, now listed {u['word']} for the game" + (f", per {u['by']}" if u.get("by") else "")
        what = ""
    seen = et_words(u.get("at"))
    return f"{who}: {move}{what}" + (f", seen {seen} ET" if seen else "")


def et_words(stamp) -> str:
    """"Tue 2:15 PM" (Eastern) from a UTC stamp, or "" for none."""
    from zoneinfo import ZoneInfo
    try:
        t = _dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return ""
    if t.tzinfo is None:
        t = t.replace(tzinfo=_dt.timezone.utc)
    t = t.astimezone(ZoneInfo("America/New_York"))
    return f"{t.strftime('%a')} {(t.hour % 12) or 12}:{t.minute:02d} {'PM' if t.hour >= 12 else 'AM'}"


def sec_news(c: Ctx) -> dict | None:
    """LATEST NEWS AND INJURY MOVES (2026-11-17; Ethan: "make sure the game
    reports keep a constant watch and update on nfl news and injuries"): what
    the watch (engine/reportwatch, every five minutes) saw on the injury
    report and in the news about the two clubs. The page's live card at the
    top adds whatever lands after this build."""
    from .reportwatch import for_game
    w = for_game(_watch_doc(), c.sport, c.away, c.home)
    updates = [u for u in w.get("updates") or [] if isinstance(u, dict)][:UPDATES_IN_REPORT]
    news = [n for n in w.get("news") or [] if isinstance(n, dict) and n.get("title")][:NEWS_IN_REPORT]
    if not updates and not news:
        return None
    blocks = []
    if updates:
        blocks += [_h("On the injury report"), _list([update_words(c, u) for u in updates])]
    if news:
        blocks += [_h("In the news"), {"type": "headlines", "items": [
            {"headline": n["title"], "href": n.get("link") or "", "source": n.get("source") or "",
             "at": n.get("at") or "", "flag": n.get("flag") or ""} for n in news]}]
    blocks.append({"type": "note", "text": "Watched every five minutes: the injury report's moves and the news "
                                           "about both teams, newest first. Headlines open on their publishers' sites"})
    return _section("news", "Latest news and injury moves", blocks)


def sec_changes(c: Ctx) -> dict | None:
    """What changed since the report was first written, newest first
    (engine/reportlog). Nothing on the report's first build; one line when
    it has been rewritten and nothing a reader would call a change moved."""
    ch = c.changes or {}
    if not ch.get("first"):
        return None
    from .reportlog import when_words
    first = when_words(ch["first"])
    entries = [e for e in ch.get("entries") or [] if isinstance(e, dict) and e.get("changes")]
    if not entries:
        if ch.get("at") in (None, ch["first"]):
            return None
        return _section("changes", "What changed", [_p(
            f"Nothing has moved since we first wrote this report ({first} ET): the line, the injury "
            "report, the forecast and the reads are where they were")])
    blocks = [_p(f"What has moved since we first wrote this report ({first} ET), newest first")]
    for e in reversed(entries):
        blocks += [_h(f"{when_words(e.get('at'))} ET"), _list(e["changes"])]
    return _section("changes", "What changed", blocks)


# --- the short version, said in sentences ---------------------------------------------
# Ethan, 2026-10-22, at the Patriots–Bears short version on their phone: "we
# need to be more descriptive in the wording. It's very blunt." It read like
# a wire slip — "CHI by 3 at home, total 50.5", "Out: T.J. Edwards (CHI
# LB)", "Last meeting: 2024 week 10 at CHI: NE won 19-3 · CHI −6.5, NE
# covered". Each line is a sentence now: the teams by name, a position in
# words, and what the number means. The facts are the same facts, from the
# same places; nothing is said that the sections below do not hold, and a
# player still never carries a line, a price or a chance.

#: A position in words, per league.
_GRIDIRON_POS = {
    "QB": "quarterback", "RB": "running back", "HB": "running back", "FB": "fullback",
    "WR": "wide receiver", "TE": "tight end", "T": "tackle", "OT": "tackle", "LT": "left tackle",
    "RT": "right tackle", "G": "guard", "OG": "guard", "LG": "left guard", "RG": "right guard",
    "C": "center", "OL": "offensive lineman", "DE": "defensive end", "DT": "defensive tackle",
    "NT": "nose tackle", "DL": "defensive lineman", "EDGE": "edge rusher", "LB": "linebacker",
    "ILB": "inside linebacker", "OLB": "outside linebacker", "MLB": "middle linebacker",
    "CB": "cornerback", "LCB": "left cornerback", "RCB": "right cornerback", "NB": "nickel back",
    "NCB": "nickel back", "SCB": "slot cornerback", "DB": "defensive back", "S": "safety",
    "FS": "free safety", "SS": "strong safety", "K": "kicker", "P": "punter", "LS": "long snapper"}
POS_WORDS = {
    "nfl": _GRIDIRON_POS, "cfb": _GRIDIRON_POS,
    "nba": {"G": "guard", "F": "forward", "C": "center", "PG": "point guard", "SG": "shooting guard",
            "SF": "small forward", "PF": "power forward", "G-F": "guard", "F-G": "forward",
            "F-C": "forward", "C-F": "center"},
    "nhl": {"C": "center", "LW": "left wing", "RW": "right wing", "W": "wing", "F": "forward",
            "D": "defenseman", "G": "goalie"},
    "mlb": {"SP": "starting pitcher", "RP": "reliever", "P": "pitcher", "C": "catcher",
            "1B": "first baseman", "2B": "second baseman", "3B": "third baseman", "SS": "shortstop",
            "LF": "left fielder", "CF": "center fielder", "RF": "right fielder", "OF": "outfielder",
            "DH": "designated hitter", "IF": "infielder", "UT": "utility man"},
}
POS_WORDS["wnba"] = POS_WORDS["nba"]
POS_WORDS["cbb"] = POS_WORDS["nba"]

#: The verbs a scan's reason puts right after a team's code, and the form
#: a club's plural nickname takes: "GB gives up" → "the Packers give up".
#: A word not listed is left as written, so a noun is never bent.
_CLUB_VERBS = {"is": "are", "has": "have", "was": "were", "does": "do", "allows": "allow",
               "gives": "give", "shoots": "shoot", "concedes": "concede", "blitzes": "blitz",
               "stuffs": "stuff", "strikes": "strike", "starts": "start", "stacks": "stack",
               "ranks": "rank", "misses": "miss", "leans": "lean", "hits": "hit", "scores": "score",
               "plays": "play", "runs": "run", "throws": "throw", "takes": "take", "holds": "hold",
               "leads": "lead", "faces": "face", "averages": "average", "comes": "come",
               "turns": "turn", "wins": "win", "loses": "lose", "passes": "pass", "rushes": "rush",
               "sits": "sit", "gets": "get", "sees": "see", "uses": "use", "lets": "let",
               "leaks": "leak", "keeps": "keep", "needs": "need", "travels": "travel", "goes": "go"}


#: Ranks a reader says in words (AP style: first through ninth).
_ORDINAL_WORDS = {2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh",
                  8: "eighth", 9: "ninth"}


def pos_word(c: Ctx, pos, n: int = 1) -> str:
    """"running back", or "running backs" for two; "" for a code the
    league's table does not hold."""
    w = POS_WORDS.get(c.sport, _GRIDIRON_POS).get(str(pos or "").upper().strip(), "")
    if not w or n == 1:
        return w
    if w.endswith("man"):
        return w[:-3] + "men"
    return w[:-1] + "ies" if w.endswith("y") and w[-2] not in "aeiou" else w + "s"


#: Club names that are places, said without "the" (the NHL's Utah side
#: before it took a nickname: leaguereport.team_names).
PLACE_NAMES = {"Utah"}
#: Nicknames plural in use though not in spelling.
PLURAL_NAMES = {"Red Sox", "White Sox"}


def _the(c: Ctx, t: str) -> bool:
    """A club goes by its nickname with "the" ("the Lions", "the Heat"); a
    college by its school ("Indiana", and in basketball "Duke has", never
    "the Duke have"); a code with no name stands alone."""
    return c.sport not in ("cfb", "cbb") and c.name(t) != t and c.name(t) not in PLACE_NAMES


def _many(c: Ctx, t: str) -> bool:
    """Whether the team takes a plural verb: "the Lions are", but "the Heat
    is" and "Indiana is" — a nickname that is not plural in form is said
    the way it is spelled."""
    n = c.name(t)
    return _the(c, t) and (n.endswith("s") or n in PLURAL_NAMES)


def team_np(c: Ctx, t: str) -> str:
    """"the Lions", "the Heat", "Indiana", or the code where no name is known."""
    return f"the {c.name(t)}" if _the(c, t) else c.name(t)


def team_owner(c: Ctx, t: str) -> str:
    """"the Lions'", "the Heat's", "Indiana's"."""
    return f"the {c.poss(t)}" if _the(c, t) else c.poss(t)


def team_be(c: Ctx, t: str, plural: str = "are", singular: str = "is") -> str:
    return plural if _many(c, t) else singular


def cap(text: str) -> str:
    text = str(text or "")
    return text[:1].upper() + text[1:]


def _an(word: str) -> str:
    """"a 126.5" / "an 80.4" / "an 11": the article a number is read with."""
    w = str(word)
    return f"{'an' if w.startswith('8') or w.split('.')[0] in ('11', '18') else 'a'} {w}"


def named(c: Ctx, text: str) -> str:
    """A scan sentence with each team's code said as the team: "GB gives up
    the 2nd-most" → "the Packers give up the second-most"; "DET's defense"
    → "the Lions' defense"; "MIA's defense" → "the Heat's defense"; a
    college's code becomes its school. A verb after the code turns plural
    only for a plural nickname; a word not in `_CLUB_VERBS` is never bent."""
    import re
    out = str(text or "")
    for t in c.teams:
        if not t or c.name(t) == t:
            continue
        np_, own = team_np(c, t), team_owner(c, t)
        out = re.sub(rf"\b{re.escape(t)}'s\b", own, out)
        if _many(c, t):
            def verb(m, np_=np_):
                return f"{np_} {m.group(1) or ''}{_CLUB_VERBS[m.group(2)]}"
            out = re.sub(rf"\b{re.escape(t)} ((?:[a-z]+ly )?)({'|'.join(_CLUB_VERBS)})\b", verb, out)
        out = re.sub(rf"\b{re.escape(t)}\b", np_, out)
    # "the 1st-most" is "the most" said aloud, and "the 6th-most" is "the
    # sixth-most": first to ninth in words, as a reader says them.
    out = re.sub(r"\bthe 1st-(most|fewest|best|worst|highest|lowest)\b", r"the \1", out)
    return re.sub(r"\bthe ([2-9])(?:nd|rd|th)-", lambda m: f"the {_ORDINAL_WORDS[int(m.group(1))]}-", out)


def _known_names(c: Ctx) -> set:
    """Every name this game's report can open a reason on: the players in
    the reads, the injury report, the corners, the starting pitchers and
    the goalies, and the two teams."""
    if getattr(c, "_known", None) is None:
        names = {r.get("player") for r in c.reads}
        names |= {r.get("player") for r in c.scan.get("injuries") or [] if isinstance(r, dict)}
        for room in (c.scan.get("coverage") or {}).values():
            names |= {cn.get("name") for cn in (room or {}).get("corners") or [] if isinstance(cn, dict)}
        for p in ((c.g.get("pitchers") or {}).values()):
            if isinstance(p, dict):
                names.add(p.get("name"))
        for tape in ("mlb_tape", "nhl_tape"):
            for side in ((c.g.get(tape) or {}).get("sides") or {}).values():
                st = (side or {}).get("starter")
                names.add(st.get("name") if isinstance(st, dict) else st)
        # And the teams themselves: a college's reason opens on its school.
        names |= {c.name(t) for t in c.teams}
        # …and an NFL team's place (step AHY): "detroit gives up the fourth-most catches to tight ends".
        if c.sport in ("nfl", "", None):
            try:
                from .sources.oddsapi import TEAM_ABBR
                for full, abbr in TEAM_ABBR.items():
                    if abbr in c.teams:
                        names |= {full, full.rsplit(" ", 1)[0]}
            except Exception:                                # noqa: BLE001
                pass
        c._known = {str(n) for n in names if n}
    return c._known


def _clause(text: str, names=()) -> str:
    """A reason as the end of a sentence: no full stop, and its first
    letter small — "Takes 69% of the carries" → "takes 69% …", "A soft
    corner" → "a soft corner", "Faces Jeremy Swayman" → "faces …" — unless
    it opens on a code ("CHC strikes out") or on a player the report names
    ("Zack Wheeler holds righties …")."""
    t = str(text or "").strip().rstrip(".")
    words = t.split()
    if not words or not t[0].isupper() or (words[0].isupper() and len(words[0]) > 1):
        return t
    if any(t.startswith(n) for n in names or ()):
        return t
    return t[0].lower() + t[1:]


def _slate_spot(c: Ctx) -> str:
    """Where this game's total sits among the board's: "the highest total
    on the board", "the third-lowest total on the board" — only at either
    end of a board of six games or more, where it says something."""
    tot = _f(c.g.get("total"))
    totals = [v for v in (_f((x or {}).get("total")) for x in c.result.get("games") or []
                          if isinstance(x, dict)) if v is not None]
    if tot is None or len(totals) < 6:
        return ""
    for n, end in ((sum(1 for v in totals if v > tot), "highest"), (sum(1 for v in totals if v < tot), "lowest")):
        if n <= 2:
            return f"the {('', 'second-', 'third-')[n]}{end} total on the board"
    return ""


def market_sentence(c: Ctx) -> str:
    """The line as a reader says it: who is favored and by how much, the
    total and the score it points to, and the moneyline's chance with the
    book's cut taken out. Baseball and hockey lead with the moneyline —
    their spread is a fixed line a run or a goal and a half wide."""
    g = c.g
    sp, tot = _f(g.get("spread")), _f(g.get("total"))
    ml = ml_chances(c)
    unit = c.score_words
    fixed = FIXED_LINES.get(c.sport)
    spot = _slate_spot(c)
    total = (f"the total is {_num(tot)}" + (f" {unit}" if fixed else "")
             + (f", {spot}" if spot else "")) if tot is not None else ""
    if fixed:
        out, fav = [], None
        if ml:
            fav = max(ml, key=ml.get)
            out.append(_sentence(f"{cap(team_np(c, fav))} {team_be(c, fav)} the moneyline favorite"
                                 f"{'s' if _many(c, fav) else ''}, with {_an(_pct(ml[fav]))} chance to win "
                                 "once the book's cut is taken out"))
        rest = []
        if sp:
            rl = c.home if sp < 0 else c.away
            who = ("they" if _many(c, rl) else "it") if rl == fav else team_np(c, rl)
            rest.append(f"{who} {team_be(c, rl)} −{_num(abs(sp))} on the {fixed}")
        if total:
            rest.append(total)
        if rest:
            out.append(_sentence(cap(", and ".join(rest))))
        return " ".join(out)
    first = ""
    if sp is not None and sp == 0:
        first = "The books have this one as a pick'em"
    elif sp is not None:
        fav = c.home if sp < 0 else c.away
        where = (" at a neutral site" if is_neutral(c) else
                 " at home" if fav == c.home else " on the road")
        size = f"{_num(abs(sp))}-point favorite"
        first = (f"{cap(team_np(c, fav))} {team_be(c, fav)} "
                 f"{size + 's' if _many(c, fav) else _an(size)}{where}")
    parts = [x for x in (first, total) if x]
    if not parts:
        return ""
    s = (", and ".join(parts) if first else cap(total))
    pts = implied_points(c)
    if pts:
        # THE SAME FIGURES THE VERDICT AND THE MARKET SAY (25 November 2026).
        # These were whole points, theirs a decimal: "about Vanderbilt 74"
        # here and "about 73.5" two sections on, the same number read two
        # ways in one report (and 72.5 read as 72, Python's rounding).
        hi = max(c.teams, key=lambda t: pts[t])
        lo = c.opp[hi]
        s += (f", which works out to about {c.name(hi)} {_num(pts[hi])}, {c.name(lo)} {_num(pts[lo])}"
              if _num(pts[hi]) != _num(pts[lo]) else f", about {_num(pts[hi])} {unit} each")
    s = _sentence(s)
    if ml:
        fav = max(ml, key=ml.get)
        s += (f" Take out the book's cut and the moneyline gives {team_np(c, fav)} "
              f"{_an(_pct(ml[fav]))} chance to win.")
    return s


def edge_sentence(c: Ctx, e: dict, first: bool = True) -> str:
    """One edge from the scan, said with what it means on the field. The
    first one says what the ranks are out of; the rest do not repeat it.

    THIS SEASON ALONE, where it sits far from the rank the edge stands on
    (engine/gamescan.now_said): "the Giants' run defense (30th; 13th this
    season alone)". The blend still decides the edge, as measured."""
    from .gamescan import now_said
    off, dfn = str(e.get("off") or ""), str(e.get("def") or "")
    try:
        ranks = {"off": int(e["off_rank"]), "def": int(e["def_rank"])}
    except (KeyError, TypeError, ValueError):
        return named(c, edge_words(c, e))

    def now_of(side):
        return now_said(ranks[side], e.get(f"{side}_now"), c.n_teams)

    def inner(side, w=""):
        """For inside the parentheses: "30th in the league; 13th this season alone"."""
        now = now_of(side)
        return f"{_ord(ranks[side])}{w}" + (f"; {_ord(now)} this season alone" if now else "")

    def bare(side):
        """For running text: "30th (13th this season alone)"."""
        now = now_of(side)
        return _ord(ranks[side]) + (f" ({_ord(now)} this season alone)" if now else "")

    where = (" in the country" if c.sport == "cfb" else " in the league") if first else ""
    ro_w, rd_w, ro, rd = inner("off", where), inner("def", where), inner("off"), inner("def")
    O, D, On, Dn = team_owner(c, off), team_owner(c, dfn), team_np(c, off), team_np(c, dfn)
    ahead = (e.get("gap") or 0) > 0
    unit = e.get("unit")
    if unit == "passing":
        return (f"{O} passing game ({ro_w}) faces {D} pass defense ({rd}), an edge for {On} through "
                "the air" if ahead else
                f"{D} pass defense ({rd_w}) should slow down {O} passing game ({ro})")
    if unit == "rushing":
        return (f"{O} run game ({ro_w}) faces {D} run defense ({rd}), so there is room to run for {On}"
                if ahead else
                f"{D} run defense ({rd_w}) should hold {O} run game ({ro}) in check")
    if unit == "explosive":
        return (f"{O} big plays ({ro_w}) meet a {c.name(dfn) if _the(c, dfn) else dfn} defense that gives "
                f"them up ({rd}), so {On} should find some chunk plays" if ahead else
                f"{D} defense limits big plays ({rd_w}) and {O} offense ranks {bare('off')} at making them, so "
                f"expect few chunk plays from {On}")
    if unit == "pressure":
        return (f"{O} pass protection ({ro_w}) faces {D} pass rush ({rd}), so {O} quarterback should "
                "have time to throw" if ahead else
                f"{D} pass rush ({rd_w}) faces {O} pass protection ({ro}), so expect pressure on {O} "
                "quarterback")
    if unit == "overall":
        return (f"{O} offense ({ro_w}) faces {D} defense ({rd}), an edge for {On}" if ahead else
                f"{D} defense ({rd_w}) faces {O} offense ({ro}), an edge for {Dn}")
    return named(c, edge_words(c, e))


def edge_though(c: Ctx, e: dict):
    """(clause, [players]) when a card on the edge's offence reads against
    it (engine/gamescan.crossing_reads), else None: the counted reason of
    the most-used such card, said after the edge — "so there is room to run
    for the Chiefs, though the Falcons give up the 6th-fewest rushing yards
    to running backs (68 a game)". Ethan, 12 November 2026, on the
    Commanders at the Giants: "room to run" over an UNFAVORABLE back, with
    nothing saying why, "doesn't make any sense". A card crossing the edge
    is said beside it, never left to contradict it; one with no reason of
    its own to give is said to lean the other way."""
    from .gamescan import crossing_reads
    up = (e.get("gap") or 0) > 0
    against = sorted(crossing_reads(e, c.reads), key=lambda r: -_volume(r))
    for r in against:
        why = _best_reason(c, r, "down" if up else "up")
        if why:
            return _with_name(r.get("player"), why), [r.get("player") for r in against]
    if against and against[0].get("player"):
        return f"our own read on {against[0]['player']} leans the other way", [r.get("player") for r in against]
    return None


def _with_name(player, why: str) -> str:
    """A player's reason that says "his" without saying who — "though only 4
    catches in his last 2 games" (the edge's caveat, 2026-11-14) — names him:
    "though Matthew Golden has only 4 catches in his last 2 games"."""
    import re
    if not player or not why or str(player).split()[-1] in why or not re.search(r"\b(his|he|him|their|they|them)\b", why, re.I):
        return why
    w = why[0].lower() + why[1:]
    if w.startswith("only "):
        return f"{player} has {w}"
    return f"for {player}, {w}"


#: A reason about a player's own position (engine/gamescan's defense-against-position lines), by his position: it
#: says more about him than a team-wide one, and keeps a quarterback, a receiver and a tight end of one club from all
#: reading "the Lions give up the fourth-most passing yards" (step AEH).
OWN_POSITION_WORDS = {"WR": "to wide receivers", "TE": "to tight ends", "RB": "to running backs",
                      "FB": "to running backs", "QB": "to quarterbacks"}


def _best_reason(c: Ctx, r: dict, tone: str) -> str:
    """The one reason a short line gives for a player: one about his own
    position first, then a matchup over his workload, and either over the
    game's line, which every player in the game shares."""
    pool = [str(x) for x in (r.get("pro") if tone == "up" else r.get("con")) or [] if x]
    if not pool:
        return ""
    own = OWN_POSITION_WORDS.get(str(r.get("pos") or "").upper())

    def rank(x):
        low = x.lower()
        if own and own in low:
            return 0
        return (1 if any(w in low for w in ("most", "fewest", "allow", "give", "concede", "faces", "against"))
                else 3 if low.startswith("the lines expect") else 2)
    best = short_reason(sorted(pool, key=rank)[0])
    return _clause(named(c, best + _own_yards_clause(c, r, best)), _known_names(c))


#: A catcher's own position's receiving yards allowed (engine/defensevs): (stat, words) by position.
_OWN_YARDS = {"WR": ("wr_rec_yds", "wide receivers"), "TE": ("te_rec_yds", "tight ends")}


def _own_yards_clause(c: Ctx, r: dict, reason: str) -> str:
    """", and 47 receiving yards a game to tight ends (the 15th-fewest)": what the defence gives up to a receiver's
    or tight end's own position, beside a reason that reads its pass defence overall (step AHO; Ethan, on "the Rams
    give up the second-fewest passing yards" under Tucker Kraft: "you're not going into specifics about how many
    passing yards they give up to tight ends"). "" for any other reason, player or league without the number."""
    pos = str((r or {}).get("pos") or "").upper()
    stat, words = _OWN_YARDS.get(pos, ("", ""))
    if not stat or "passing yards" not in reason or OWN_POSITION_WORDS.get(pos, "~") in reason:
        return ""
    dfn = (getattr(c, "opp", None) or {}).get(str(r.get("team") or ""), "")
    x = ((getattr(c, "allowed", None) or {}).get(dfn) or {}).get(stat) or {}
    pg = _f(x.get("pg"))
    if pg is None or not x.get("rank") or not x.get("of"):
        return ""
    return f", and {pg:.0f} receiving yards a game to {words} ({_place(x['rank'], x['of'], 'most', 'fewest')})"


def short_reason(text: str) -> str:
    """A scan reason as the short version says it: the fact without the
    model's footnotes. "Kyle Monangai (RB) is out — 36% of the carries
    (12.7 a game) to go around; not enough games without him to measure
    who takes them · our projection counts it: +10% rushing yards" (the
    Patriots–Bears short version, 2026-10-22) → "with Kyle Monangai out,
    36% of the carries (12.7 a game) are up for grabs". The footnotes stay
    on the player's card below."""
    import re
    s = str(text or "").split(" · ")[0].split("; not enough games")[0].strip()
    m = re.match(r"^(.+?) \([A-Z]+\) is out — (.+) to go around$", s)
    return f"with {m.group(1)} out, {m.group(2)} are up for grabs" if m else s


def player_clause(c: Ctx, r: dict, tone: str, tag: bool = True) -> str:
    """"Jahmyr Gibbs, the Lions' running back and a breakout candidate —
    the Packers give up the second-most touchdowns to running backs"."""
    t = str(r.get("team") or "")
    pw = pos_word(c, r.get("pos"))
    who = f"{r.get('player')}" + (f", {team_owner(c, t)} {pw}" if pw and t else
                                   f" of {team_np(c, t)}" if t else "")
    if tag and r.get("read") == "breakout":
        who += " and a breakout candidate" if pw and t else ", a breakout candidate"
    why = _best_reason(c, r, tone)
    return f"{who} — {why}" if why else who


def _go_to(r: dict) -> bool:
    """His team's go-to scorer (engine/readlogic.mark_scorers)."""
    return bool(((r or {}).get("scoring") or {}).get("go_to"))


def season_tds(c: Ctx, r: dict) -> tuple:
    """(touchdowns, rushing, receiving, games) this season, off his logs —
    (None, None, None, None) without them."""
    t = ((c.form.get(r.get("player")) or {}).get("season")) or {}
    st, n = t.get("s") or {}, int(t.get("games") or 0)
    if not n:
        return None, None, None, None
    rush, rec = _n(st.get("rush_td")), _n(st.get("rec_td"))
    return rush + rec, rush, rec, n


def scorer_words(c: Ctx, r: dict, lead: bool = False) -> str:
    """WHY HE IS THE LIKELIEST SCORER, IN OUR DATA (Ethan, 2026-11-15,
    circling "Lions's likeliest scorer by our touchdown numbers (64%), with
    Lions expected to score about 26": "wanna make sure we are displaying
    who's likely to score based off our data and the matchup and all that
    shit and not just the books lines").

    He is his team's best touchdown chance by our touchdown model
    (readlogic.mark_scorers; engine/touchdowns): his share of the work, his
    red-zone touches, his own touchdowns and what this defense gives up to
    his position, on the points the game's lines expect his team to score.
    No player's price is in it. The line used to show only the chance and
    that team total; now it says our chance beside his price's, then the
    evidence:

    "64% to score by our numbers (his price, −175, says 64%): 11
    touchdowns in 8 games this season (9 rushing, 2 receiving); 14 carries
    (5 inside the 5) and 2 targets inside the 20 in his last 6 games, 36%
    of the Lions' red-zone work; the Patriots give up the eighth-most
    touchdowns to running backs".

    ``lead`` opens on "the Lions' likeliest scorer — " for a card that does
    not say it already. "" for any other read."""
    s = (r or {}).get("scoring") or {}
    if not s.get("go_to"):
        return ""
    td = r.get("td") or {}
    t = str(r.get("team") or "")
    dfn = (getattr(c, "opp", None) or {}).get(t, "")
    p = _f(s.get("prob"))
    head = f"{_pct(p)} to score by our numbers" if p is not None else "the likeliest to score by our numbers"
    odds = _f(td.get("odds"))
    book = _implied(odds)
    if odds and book is not None:
        head += f" (the price, {_odds(odds)}, says {_pct(book)})"
    parts = []
    tds, rush, rec, n = season_tds(c, r)
    if tds:
        split = ([f"{rush} rushing"] if rush else []) + ([f"{rec} receiving"] if rec else [])
        parts.append(f"{_count(tds, 'touchdown')} in {_count(n, 'game')} this season"
                     + (f" ({', '.join(split)})" if len(split) == 2 else ""))
    words, games, _per = _rz_counts(td)
    if words:
        share = _f(td.get("rz_share"))
        season = _rz_season(td, detail=False)
        parts.append(f"{words} inside the 20 in the last {_count(games, 'game')}"
                     + (f" ({season})" if season else "")
                     + (f", {_pct(share)} of {team_owner(c, t)} red-zone work" if share else ""))
    pos = str(r.get("pos") or "").upper()
    x = ((getattr(c, "allowed", None) or {}).get(dfn) or {}).get(_TD_STAT.get(pos, "")) or {}
    if dfn and x.get("rank") and x.get("of"):
        parts.append(f"{team_np(c, dfn)} {team_be(c, dfn, 'give', 'gives')} up "
                     f"{_place(x['rank'], x['of'], 'most', 'fewest')} touchdowns to {_TD_WORD.get(pos, 'the position')}"
                     + _per_game(x))
    text = head + (": " + "; ".join(parts) if parts else "")
    return f"{team_owner(c, t)} likeliest scorer — {text}" if lead else text


def scorer_sentence(c: Ctx) -> str:
    """The short version's touchdown read: each side's go-to scorer, with
    why. "" when neither side has one."""
    bits = []
    for t in c.teams:
        r = next((x for x in c.reads if x.get("team") == t and _go_to(x)), None)
        if not r:
            continue
        pw = pos_word(c, r.get("pos"))
        words = scorer_words(c, r)
        bits.append(f"{r.get('player')}" + (f", {team_owner(c, t)} {pw}" if pw else "")
                    + (f" — {words}" if words else ""))
    if not bits:
        return ""
    return _sentence("Likeliest to score: " + ". ".join([bits[0]] + [cap(b) for b in bits[1:]]))


#: BOTH TEAMS IN THE BIG-DAY LINE (step AEH; Ethan, 24 November, on a Bears-Lions report that named three Bears, each
#: for the same reason, and no Lion: "A team like the lions is still a highs scoring team so too have data and shit
#: then say nothing about the lions in the report doesn't make sense"). Each team's best read takes a seat before the
#: rest fill in by strength (breakouts.team_balanced); players of one team who share a reason are named together, the
#: reason said once (`_clauses`); a player's own-position reason goes before a team-wide one (`_best_reason`); and a
#: football team with no favorable read is still said, by who its offense runs through and the points the lines
#: expect it to score (`quiet_team_line`), with no matchup claimed for it.
def shine_lines(c: Ctx, reads: list, shine_n: int = 3, struggle_n: int = 2, key_only: bool = False) -> list:
    """Who could have a big day and who could have a hard one, each with
    the reason that says why; both teams (step AEH, above)."""
    from .breakouts import team_balanced
    out = []
    # A man who may sit is never the game's headline (engine/availability):
    # his card says why, in Players to watch.
    reads = [r for r in reads if not r.get("availability")]
    shine = [r for r in reads if r.get("read") in ("breakout", "good")]
    # The matchups first, a spot after (step ACW: the wind or the lines are every player's in the game).
    shine.sort(key=lambda r: (r.get("read") != "breakout", bool(r.get("spot")), -_volume(r), -len(r.get("pro") or [])))
    out += _big_day_lines(c, shine, reads, shine_n)
    # A go-to scorer is not a man to have a hard day (engine/readlogic rule
    # 3): his card says the yards are tough and the touchdowns still his.
    struggle = [r for r in reads if r.get("read") in ("tough", "avoid") and (not key_only or _is_key(r))
                and not _go_to(r)]
    struggle.sort(key=lambda r: (r.get("read") != "avoid", bool(r.get("spot")), -_volume(r), -len(r.get("con") or [])))
    if struggle:
        out.append("Who could have a hard day: " + _clauses(c, team_balanced(struggle, struggle_n, c.teams), "down"))
    return out


def _big_day_lines(c: Ctx, shine: list, reads: list, shine_n: int) -> list:
    """The big-day line, each team's best seated (breakouts.team_balanced), then a sentence for each team with no
    favorable read (`quiet_team_line`); [] without a favorable read. Notes both for the heartbeat (`lift_both`)."""
    from .breakouts import PER_TEAM, team_balanced
    if not shine:
        return []
    # TWO A TEAM WHEN BOTH HAVE ONE (step AHZ; Ethan, on Bears at Lions: the Lions' top target, FAVORABLE SPOT under
    # Who's guarding who, was left off this line while a third Bear's seat would have been free): each team's best two,
    # no more; a team alone with good reads keeps the line's three.
    teams_with = [t for t in c.teams if any(r.get("team") == t for r in shine)]
    if len(teams_with) > 1:
        seated = [r for t in teams_with for r in [x for x in shine if x.get("team") == t][:PER_TEAM]]
        order = {id(r): i for i, r in enumerate(shine)}
        seated.sort(key=lambda r: order[id(r)])
    else:
        seated = team_balanced(shine, shine_n, c.teams)
    out = ["Who could have a big day: " + _clauses(c, seated, "up")]
    for t in c.teams:
        if not _has_favorable(c, t, shine):
            out += [x for x in [quiet_team_line(c, t, reads)] if x]
    _both_note(c, big_day_teams=len({r.get("team") for r in seated if r.get("team")}), quiet=len(out) - 1)
    return out


def _clauses(c: Ctx, rows: list, tone: str) -> str:
    """The players of a big-day (or hard-day) line, best first, each with his reason; players of one team who share
    a reason named together, the reason said once: "the Bears' Caleb Williams (quarterback, a breakout candidate)
    and Rome Odunze (wide receiver) — the Lions give up the fourth-most passing yards (253 a game)"."""
    groups: list = []
    for r in rows:
        why = _best_reason(c, r, tone)
        g = next((g for g in groups if why and g[2] == why and g[0] == r.get("team")), None)
        if g is not None:
            g[1].append(r)
        else:
            groups.append([r.get("team"), [r], why])
    parts = []
    for t, rs, why in groups:
        if len(rs) == 1:
            parts.append(player_clause(c, rs[0], tone))
            continue
        names = []
        for r in rs:
            tags = [w for w in (pos_word(c, r.get("pos")),
                                "a breakout candidate" if r.get("read") == "breakout" else "") if w]
            names.append(f"{r.get('player')}" + (f" ({', '.join(tags)})" if tags else ""))
        parts.append(f"{team_owner(c, t)} {_join(names)}" + (f" — {why}" if why else ""))
    return ". ".join([parts[0]] + [cap(x) for x in parts[1:]]) if parts else ""


#: The leagues whose players' share of the work the report can say (`_share_words`: football's carries, targets and
#: catches; basketball's plays used on the floor, engine/nba/scan's usage rate).
QUIET_TEAM_SPORTS = ("nfl", "cfb", "nba", "wnba", "cbb")


def _has_favorable(c: Ctx, t: str, shine=()) -> bool:
    """Whether any read of the team's leans its way, a breakout candidate the line leaves to its own list (the NBA's)
    and a man who may sit included: a team with one never reads "no player with a favorable matchup"."""
    pool = list(getattr(c, "reads", None) or []) + list(shine or [])
    return any(isinstance(r, dict) and r.get("team") == t and r.get("read") in ("breakout", "good") for r in pool)
#: BOTH TEAMS, COUNTED (step AEH): the board key the heartbeat reads (launch._board_counts), and each report's
#: working note of it, lifted off before the board is written (`lift_both`). The reports are paid, so the heartbeat
#: is where anyone can see the lines fire.
BOTH_KEY, BOTH_NOTE = "both_teams", "_both"


def _both_note(c, **counts) -> None:
    """Notes on the report's context what step AEH did for it (`lift_both` counts them)."""
    c._both_counts = {**(getattr(c, "_both_counts", None) or {}), **counts}


def lift_both(result: dict) -> dict:
    """``result["both_teams"]``: of the board's reports, how many have a big-day line ("big_day"), how many seat both
    teams in it ("big_day_both"), how many say a team with no favorable matchup ("quiet"), and how many cards seated
    the other team's pick ("seated"); each report's note lifted off. Counts only; the key is dropped when all are
    none. Never raises."""
    got = {"big_day": 0, "big_day_both": 0, "quiet": 0, "seated": 0}
    try:
        for r in result.get(KEY) or []:
            note = r.pop(BOTH_NOTE, None) if isinstance(r, dict) else None
            if not isinstance(note, dict):
                continue
            n = int(note.get("big_day_teams") or 0)
            got["big_day"] += n >= 1
            got["big_day_both"] += n >= 2
            got["quiet"] += int(note.get("quiet") or 0) >= 1
            got["seated"] += bool(note.get("seated"))
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ both teams not counted ({type(exc).__name__}: {exc})")
    if any(got.values()):
        result[BOTH_KEY] = got
    else:
        result.pop(BOTH_KEY, None)
    return got


def quiet_team_line(c: Ctx, t: str, reads: list) -> str:
    """A TEAM WITH NO FAVORABLE MATCHUP STILL HAS AN OFFENSE (step AEH): who it runs through, by his share of the
    work, and the points the lines expect it to score. "No Lion has a favorable matchup by our numbers, but their
    offense still runs through Amon-Ra St. Brown (28% of the targets) and Jahmyr Gibbs (55% of the carries), and the
    lines expect them to score about 26." No matchup is claimed; a player the scan reads as tough is not named. ""
    for a league whose work it cannot say, or a team with no one to name."""
    if str(getattr(c, "sport", "") or "") not in QUIET_TEAM_SPORTS:
        return ""
    # NOT WHERE ITS STARTERS MAY REST (engine/lastgame): the walk through week 18 read "their offense still runs through
    # DJ Moore and Ty Johnson (6% of the carries)", the first back being the one who sits.
    if any(r.get("team") == t and r.get("availability") == "may_rest" for r in getattr(c, "reads", None) or []):
        return ""
    mine = [r for r in reads or [] if isinstance(r, dict) and r.get("team") == t and r.get("player")
            and r.get("read") not in ("tough", "avoid") and _share_words(r)]
    mine.sort(key=lambda r: -_work_share(r))
    who = [f"{r.get('player')} ({_share_words(r)})" for r in mine[:2]]
    if not who:
        return ""
    pts = implied_points(c).get(t)
    line = (f"{cap(team_np(c, t))} {team_be(c, t, 'have', 'has')} no player with a favorable matchup by our "
            f"numbers, but {team_be(c, t, 'their', 'its')} offense still runs through {_join(who)}")
    if pts is not None:
        line += f", and the lines expect {team_be(c, t, 'them', 'it')} to score about {_n(pts)}"
    return _sentence(line)


def _share_words(r: dict) -> str:
    """"55% of the carries", "28% of the targets" (or "of the catches", college's count): a skill player's share of
    his team's work, the one number `quiet_team_line` names him by; "27% of the team's plays while on the floor" for a
    basketball player's usage rate over the last five games; "" for a quarterback or a player with none."""
    u, pos = _usage(r), str(r.get("pos") or "").upper()
    if pos in ("RB", "FB") and u.get("carry_share"):
        return f"{_pct(u['carry_share'])} of the carries"
    if pos in ("WR", "TE", "RB", "FB") and u.get("tgt_share"):
        return f"{_pct(u['tgt_share'])} of the {_caught(u)[0]}"
    if u.get("usg"):
        return f"{_pct(u['usg'])} of the team's plays while on the floor"
    return ""


def _work_share(r: dict) -> float:
    """The share `_share_words` says, as a number, to put the busiest first."""
    u = _usage(r)
    pos = str(r.get("pos") or "").upper()
    if pos in ("RB", "FB", "WR", "TE"):
        return max(float(u.get("carry_share") or 0), float(u.get("tgt_share") or 0))
    return float(u.get("usg") or 0)


def absent_sentence(c: Ctx, rows: list, per_team: int = 5) -> str:
    """Who is out, team by team, in positions a reader says: "The Bears are
    without linebacker T.J. Edwards and defensive ends Dayo Odeyingbo and
    Montez Sweat; the Patriots are missing cornerback Carlton Davis III."
    A doubtful player is said as doubtful, never as out."""
    parts = []
    for t in c.teams:
        mine = [r for r in rows if r.get("team") == t][:per_team]
        if not mine:
            continue
        gone = [r for r in mine if "DOUBT" not in str(r.get("status") or "").upper()]
        maybe = [r for r in mine if "DOUBT" in str(r.get("status") or "").upper()]

        def grouped(rs):
            order, by = [], {}
            for r in rs:
                k = str(r.get("position") or "").upper()
                if k not in by:
                    order.append(k)
                by.setdefault(k, []).append(str(r.get("player") or ""))
            out = []
            for k in order:
                names = by[k]
                w = pos_word(c, k, len(names))
                out.append(f"{w} {_join(names)}" if w else _join(names))
            return _join(out)
        bits = []
        if gone:
            verb = "without" if not parts else "missing"
            bits.append(f"{team_np(c, t)} {team_be(c, t)} {verb} {grouped(gone)}")
        if maybe:
            n = len(maybe)
            bits.append(f"{grouped(maybe)} {'is' if n == 1 else 'are'} doubtful"
                        + ("" if gone else f" for {team_np(c, t)}"))
        parts.append(", and ".join(bits))
    return _sentence(cap("; ".join(parts))) if parts else ""


def stepup_sentence(c: Ctx) -> str:
    """WHO STEPS UP, in the short version (step AHW). Ethan, 26 November, after Packers at Rams with Puka Nacua and
    Davante Adams on injured reserve: "when there is alot of players out ... we dont ... say anything about them
    or how there usage could step up in the game reports". The injury section's "Who steps up" block
    (engine/stepup.report_blocks) had it, below everything else; the short version said only who was out.

    For each team with that block: who is out and the share of the work they leave, who took it in this season's
    games without them (each one's number then, beside his number with them playing), and which picks our numbers
    raise for it, by the lift each was measured with. Nothing new is counted here: it says what the block found."""
    found = getattr(c, "stepup", None) or {}
    parts = []
    for t in c.teams:
        got = found.get(t) or {}
        bits = []
        for f in got.get("found") or []:
            kind = f.get("kind") or "targets"
            outs = [n for n, _p, _s in f.get("out") or []]
            share = f.get("vacated") or 0.0
            weeks = f.get("weeks") or []
            named = f.get("named") or []
            if not outs or not named:
                continue
            gone = _join(outs)
            n_games = int(f.get("games") or len(weeks))
            said_when = f.get("when") or (f"week {weeks[0]}" if len(weeks) == 1 else "")
            whom = gone if len(outs) == 1 else "them"
            if n_games == 1:
                when = f"in {said_when}, the one game this season without {whom}" if said_when else \
                    f"in the one game this season without {whom}"
                per = ""
            else:
                when = f"in the {n_games} games this season without {whom}"
                per = " a game"
            # WHAT EACH NUMBER COUNTS (step AHY): "(4 targets, 81 yards; 2.9 a game otherwise)" left the reader to
            # work out that 2.9 was targets, and with whom.
            plays = f"when {gone} plays" if len(outs) == 1 else "when they play"
            who = []
            for n in named:
                one = f"{n['player']} ({_num(n['per_game'])} {kind}{per}"
                if n.get("yards"):
                    one += f" for {_num(n['yards'])} yards{per}"
                if n.get("with") is not None:
                    one += f"; {_num(n['with'])} {kind} a game {plays}"
                who.append(one + ")")
            bits.append(f"{gone} {'is' if len(outs) == 1 else 'are'} out ({share:.0%} of the {kind} this season); "
                        f"{when}, the {kind} went to " + _join(who))
        if not bits:
            continue
        s = f"Who steps up for {team_np(c, t)}: " + "; and ".join(bits)
        lift = got.get("lift") or {}
        if lift:
            from .stepup import lift_bits as _bits
            by_mk: dict = {}
            for player, mk in sorted(lift.items()):
                by_mk.setdefault(tuple(sorted(mk.items())), []).append(player)
            said = []
            for mk, players in by_mk.items():
                owners = _join([p + ("'" if p.endswith("s") else "'s") for p in players])
                said.append(f"{owners} {_bits(dict(mk))}")
            s += "; our numbers raise " + "; and ".join(said) + " for it"
        parts.append(_sentence(s))
    return " ".join(parts)


#: Small counts as a reader says them.
_COUNT_WORDS = {2: "two", 3: "three", 4: "four", 5: "five"}


def line_sentence(c: Ctx) -> str:
    """"Two of the Patriots' starting offensive linemen are out (Alijah
    Vera-Tucker and Ben Brown), and they face the Bears' pass rush, which
    ranks 6th."

    Said when two or more of a team's starting linemen are out (the scan's
    `line_out`: the depth chart's starters and the ones the snap counts
    say started lately). The unit ranks above are season-long and cannot
    see a line that lost two starters this week, and that was the matchup
    all four of Ethan's Patriots–Bears research docs led with, 2026-10-22.
    Nothing is said here about what it does to the players: measured over
    2022-2025 (oloutfit.py), a line missing starters held no effect on their
    numbers in every season, and its quarterbacks were sacked less, not more.

    WHAT THE RECORD SAYS OF THE TEAM (step AJC, 29 November 2026): where
    the board counts two or more of a team's five starting linemen out and
    the other team's line is not short (engine/olhealth, the board's
    ``short_lines``), the sentence goes on to the closing lines' record for
    teams in that spot, and whether our picks act on it."""
    from . import olhealth as _olh
    lines = c.scan.get("line_out") or {}
    short = c.result.get("short_lines") or {}
    status = {str(r.get("player") or ""): str(r.get("status") or "").upper()
              for r in c.scan.get("injuries") or [] if isinstance(r, dict)}
    said = []
    for t in c.teams:
        names = [str(x).rsplit(" (", 1)[0] for x in lines.get(t) or [] if x]
        if len(names) < 2 and len(short.get(t) or []) >= 2:
            names = [str(x) for x in short[t]]
        if len(names) < 2:
            continue
        maybe = any(status.get(n) == "DOUBTFUL" for n in names)
        s = (f"{cap(_COUNT_WORDS.get(len(names), str(len(names))))} of {team_owner(c, t)} starting offensive "
             f"linemen are {'out or doubtful' if maybe else 'out'} ({_join(names)})")
        rush = c.rank(c.opp[t], "def", "pressure")
        if rush:
            s += (f", and {'they face' if _many(c, t) else 'it faces'} {team_owner(c, c.opp[t])} pass rush, "
                  f"which ranks {_ord(rush)}")
        said.append(_sentence(s))
        if _olh.backs_short(t, c.teams[1], c.teams[0], short):
            said.append(_olh.record_words())
    return " ".join(said)


#: How a rest band reads for the rested side (engine/fatigue.rest_band).
REST_WORDS = {"off a bye": "come in off their bye", "extra days": "come in with extra rest"}


def rest_sentence(c: Ctx) -> str:
    """"The Lions come in off their bye: 14 days since their last game to
    the Packers' 7" — the side with more rest, how, and the gap."""
    fat = (c.result.get("fatigue") or {}).get("teams") or {}
    ra, rh = (fat.get(c.away) or {}).get("rest_days"), (fat.get(c.home) or {}).get("rest_days")
    if not ra or not rh or ra == rh:
        return ""
    more = c.away if ra > rh else c.home
    less = c.opp[more]
    band = (fat.get(more) or {}).get("rest_band")
    club = _many(c, more)
    lead = {"off a bye": "come in off their bye" if club else "comes in off its bye",
            "extra days": "come in with extra rest" if club else "comes in with extra rest"}.get(
        band, "come in better rested" if club else "comes in better rested")
    s = (f"{cap(team_np(c, more))} {lead}: {max(ra, rh)} days since {'their' if club else 'its'} last game "
         f"to {team_owner(c, less)} {min(ra, rh)}")
    if (fat.get(less) or {}).get("rest_band") == "short week":
        s += f", and {team_np(c, less)} {team_be(c, less)} on a short week"
    return _sentence(s)


def meeting_sentence(c: Ctx, m: dict) -> str:
    """The last meeting, told: who won, where, as favorite or underdog,
    whether it covered, and how the total went."""
    if m.get("round"):
        when = f"the {m['season']} {m['round']}"
    elif m.get("week") is None and m.get("day"):
        try:
            d = _dt.date.fromisoformat(str(m["day"])[:10])
            when = f"{d.strftime('%b')}. {d.day}, {d.year}"
        except ValueError:
            when = str(m["day"])
    else:
        when = f"week {m['week']} of {m['season']}"
    hs, as_ = _n(m.get("hs")), _n(m.get("as"))
    w = m.get("winner")
    if not w:
        s = f"The last time they met ({when}), they tied {hs}-{as_}"
    else:
        ws, ls = (hs, as_) if w == m.get("home") else (as_, hs)
        where = (" at a neutral site" if m.get("neutral") else
                 " at home" if w == m.get("home") else " on the road")
        s = f"The last time they met ({when}), {team_np(c, w)} won {ws}-{ls}{where}"
        sp = _f(m.get("spread_home"))
        if sp:
            fav = m.get("home") if sp < 0 else m.get("away")
            size = f"{_num(abs(sp))}-point"
            role = "favorite" if w == fav else "underdog"
            s += f" as {size} {role}s" if _many(c, w) else f" as {_an(size)} {role}"
            cov = m.get("covered")
            if w == fav and cov == "push":
                s += ", winning by exactly the spread"
            elif w == fav and cov and cov != w:
                s += ", but did not cover"
    tot, ou = _f(m.get("total")), m.get("ou")
    if tot is not None and ou:
        both = hs + as_
        s += ("; the " + _plural(both, "point") + (f" landed right on the {_num(tot)} total" if ou == "push" else
                                                   f" went {ou} the {_num(tot)} total"))
    return _sentence(s)


def turnover_sentence(c: Ctx) -> str:
    """Each side's turnover margin and rank, and where that sits in the
    league when it is near either end."""
    nums = c.scan.get("numbers") or {}
    rows = [(t, (nums.get(t) or {}).get("to_margin") or {}) for t in c.teams]
    if not all(_f(m.get("value")) is not None for _t, m in rows):
        return ""
    where = "the country" if c.sport == "cfb" else "the league"

    def end(m):
        try:
            r = int(m.get("rank"))
        except (TypeError, ValueError):
            return ""
        return "near the top" if r <= 5 else "near the bottom" if r > c.n_teams - 5 else ""
    (ta, ma), (tb, mb) = rows
    va, vb = _signed(ma["value"], 0), _signed(mb["value"], 0)
    rk = lambda m: f" ({_ord(m['rank'])})" if m.get("rank") else ""         # noqa: E731
    ea, eb = end(ma), end(mb)
    if va == vb and rk(ma) == rk(mb):
        s = (f"In turnover margin this season, {team_np(c, ta)} and {team_np(c, tb)} are both {va}{rk(ma)}"
             + (f", {ea} of {where}" if ea else ""))
    elif ea and ea == eb:
        s = (f"In turnover margin this season, {team_np(c, ta)} {team_be(c, ta)} {va}{rk(ma)} and "
             f"{team_np(c, tb)} {vb}{rk(mb)}, both {ea} of {where}")
    else:
        def one(t, v, m, e, verb=True):
            r = f" ({_ord(m['rank'])}{', ' + e + ' of ' + where if e else ''})" if m.get("rank") else ""
            return f"{team_np(c, t)}{' ' + team_be(c, t) if verb else ''} {v}{r}"
        s = f"In turnover margin this season, {one(ta, va, ma, ea)} and {one(tb, vb, mb, eb, verb=False)}"
    return _sentence(s)


#: How each league's Sim Games play a game, in the words their own pages use (js/simgame.js and its rooms).
SIM_HOW = {"nfl": "play by play", "cfb": "play by play", "nba": "possession by possession",
           "wnba": "possession by possession", "cbb": "possession by possession", "nhl": "shift by shift",
           "mlb": "pitch by pitch"}


def sim_how(sim: dict | None) -> str:
    """How our simulation played the game, as every section says it: the Sim Games' own (engine/simgameboard
    .report_sim, ``source`` "simgame", in its league's words) or the drive simulator's drives."""
    sim = sim or {}
    if sim.get("source") != "simgame":
        return "drive by drive"
    return SIM_HOW.get(str(sim.get("league") or "nfl"), "play by play")


def sim_from(sim: dict | None) -> str:
    """What our simulation played the game from, beside the lines: the players (the Sim Games) or the teams'
    numbers (the drive simulator)."""
    return "both teams' players" if (sim or {}).get("source") == "simgame" else "both teams' numbers"


def sim_sentence(c: Ctx) -> str:
    sim = c.g.get("sim") or {}
    if _f(sim.get("p_home_win")) is None:
        return ""
    ph = float(sim["p_home_win"])
    lead = c.home if ph >= 0.5 else c.away
    runs = f" {int(sim['trials']):,} times" if _f(sim.get("trials")) else ""
    s = (f"Our simulator, which plays the game out {sim_how(sim)}{runs}, has {team_np(c, lead)} winning "
         f"{_pct(max(ph, 1 - ph))} of the time")
    bits = []
    if _f(sim.get("one_score")) is not None:
        bits.append(f"{_pct(sim['one_score'])} of the games are decided by 8 points or fewer")
    if _f(sim.get("blowout")) is not None:
        bits.append(f"{_pct(sim['blowout'])} by 14 or more")
    if bits:
        s += "; " + ", and ".join(bits)
    return _sentence(s)


def sec_short(c: Ctx, built: dict) -> dict | None:
    """The short version, written last from what the sections found — in
    sentences (see the note above `POS_WORDS`)."""
    items = []
    s = market_sentence(c)
    if s:
        items.append(s)
    # A TEAM THAT MAY REST ITS STARTERS IS THE GAME'S FIRST FACT (engine/lastgame), before any man's matchup.
    from .lastgame import short as _rest_short
    items += [_sentence(x) for t in c.teams for x in [_rest_short(
        (c.result.get("last_game") or {}).get(t) or {"chance": 0.0}, f"The {c.name(t)}")] if x]
    # …AND SO IS A BOWL ONE OF ITS LEADERS IS MOST LIKELY NOT PLAYING (engine/cfb/bowls).
    if c.sport == "cfb":
        from .cfb.bowls import KEY as _bowl_key, short as _bowl_short
        items += [_sentence(x) for t in c.teams
                  for x in [_bowl_short((c.result.get(_bowl_key) or {}).get(t), c.name(t))] if x]
    edges = _edges(c)
    crossed = []
    if edges:
        said = []
        for i, e in enumerate(edges[:3]):
            s = edge_sentence(c, e, first=(i == 0))
            why = edge_though(c, e)
            if why:
                s += f", though {why[0]}"
                crossed.append({"unit": e.get("unit"), "off": e.get("off"), "players": why[1]})
            said.append(s)
        items.append("Where the matchup tilts: " + ". ".join([said[0]] + [cap(x) for x in said[1:]]))
    cov = c.scan.get("coverage") or {}
    soft, n_soft = [], 0
    from .gamescan import MIN_TARGETS, SOFT_RATING
    for t in c.teams:
        room = cov.get(t) or {}
        # EVERY STARTER PAST THE BAR, the worst first (the scan's `weakest`
        # is the first), and one who may sit says so. Ethan's Patriots–Bears
        # research, 2026-10-22, went at Jaylon Johnson (22 of 28 for 412
        # yards, a 131 rating) while this named only Tyrique Stevenson (139
        # on 17) and never said Stevenson was questionable.
        bad = sorted((cn for cn in room.get("corners") or []
                      if (cn.get("targets") or 0) >= MIN_TARGETS and _f(cn.get("rating")) is not None
                      and float(cn["rating"]) >= SOFT_RATING), key=lambda cn: -float(cn["rating"]))[:2]
        for i, w in enumerate(bad):
            spot = pos_word(c, w.get("spot")) or "corner"
            maybe = " (questionable)" if str(w.get("status") or "").upper() == "QUESTIONABLE" else ""
            if i == 0:
                soft.append(f"{team_owner(c, t)} {spot} {w['name']}{maybe} has allowed "
                            f"{_an(_num(w['rating']))} passer rating on {_plural(w['targets'], 'target')}")
            else:
                soft[-1] += f", and {spot} {w['name']}{maybe} {_an(_num(w['rating']))} on {_num(w['targets'])}"
            n_soft += 1
    if soft:
        items.append(_sentence(cap(f"The softest spot{'s' if n_soft > 1 else ''} in coverage: "
                                   + "; ".join(soft)))
                     + " A perfect passer rating is 158.3, so the receivers who line up across from "
                     + ("those spots" if n_soft > 1 else "that spot") + " have the easier matchup.")
    items += shine_lines(c, c.reads, key_only=True)
    scorers = scorer_sentence(c)
    if scorers:
        items.append(scorers)
    par = parlay_sentence(c)
    if par:
        items.append(par)
    outs = [r for r in c.scan.get("injuries") or [] if isinstance(r, dict)
            and str(r.get("status") or "").upper() not in ("QUESTIONABLE", "")]
    gone = absent_sentence(c, outs)
    if gone:
        items.append(gone)
    # Who takes their work (engine/stepup's block, step AHW): right after who is out.
    steps = stepup_sentence(c)
    if steps:
        items.append(steps)
    line = line_sentence(c)
    if line:
        items.append(line)
    for q in c.result.get("qb_changes") or []:
        if isinstance(q, dict) and q.get("team") in c.teams and q.get("headline"):
            items.append(_sentence(cap(named(c, q["headline"]))))
    rest = rest_sentence(c)
    if rest:
        items.append(rest)
    if c.meetings:
        items.append(meeting_sentence(c, c.meetings[0]))
    to = turnover_sentence(c)
    if to:
        items.append(to)
    sim = sim_sentence(c)
    if sim:
        items.append(sim)
    sec = _section("short", "The short version", [_list(items)])
    if sec and crossed:
        # What engine/boardtruth reads before it counts a crossing (CROSSED):
        # each edge whose crossing cards the sentence answered.
        sec["crossed"] = crossed
    return sec


# --- the card: the research's answer, first ------------------------------------------
#: THE CARD (Ethan, 2026-11-15: "it's just so much more easier to go do my own
#: research than go looking at our app. And the point of our app is to not
#: have me go do the research because it's already done for me on the app").
#: His research chats answered a game with a card: the picks ranked best to
#: worst, each with its book and price, the modeled hit rate, the fair price
#: and the most he would pay, how often the player cleared the number, the
#: matchup and the role behind it — then the parlay. The report said all of
#: that, but across ten sections, and the picks themselves sat under the
#: report on the game page. This is the card, built from the board's own
#: posted picks for the game and opened above everything else.
#:
#: The most picks a card ranks: a research card named three to six.
CARD_MAX = 4
#: A FEATURED GAME'S CARD GOES DEEPER (FEATURED1, 2026-11-19; engine/featured):
#: Ethan's Lions games, Thursday nights and Monday nights, "dialed in
#: completely". The research card's own top end, six picks: the game's report
#: covers more of it, and its parlays have more of its own picks to be built
#: from (tonight's Thursday game had no three-leg ticket because its four
#: picks clashed with one another).
CARD_MAX_FEATURED = 6
#: EVERY GAME'S CARD GOES AS DEEP AS A FEATURED ONE (15 December 2026; the owner: "I feel like every NFL game should get
#: the feature treatment because we're just kind of limiting all the other games ... go hard on Sundays too on all
#: games ... every other sport should also get the featured treatment where they all get a deeper research ... and
#: bigger reports"). The research a report reads (its sims, matchups, injuries, weather) was already the same for
#: every game; what a featured game had was the deeper card, CARD_MAX_FEATURED picks against CARD_MAX, so its report
#: covered more of the game and its parlays had more of its own picks to be built from. Every game in every league
#: now ranks that deep. The seats past CARD_MAX go to bets the record trusts only: a doubted pick (`_card_doubted`:
#: the record's weak legs, a quarterback's pass-attempt over, a pick far above the book's chance) or a harsh-weather
#: passing or receiving over, and a read, can still take one of the first CARD_MAX seats where a game has too few
#: bets, as before, never a deeper one. Before this a featured card filled its deeper seats with them as well.
#: Read first on the NFL's featured record (/api/report_record, 15 December): the deeper cards' games did no worse than
#: the rest. Their picks hit 55 of 85 (64.7%) against the rest's 155 of 238 (65.1%), and their tickets went 34-68 at
#: +28.51u (+28% a ticket) against 110-228 at +63.85u (+19%). The weak spot was Thursday's and Monday's three-leg
#: tickets, 3-21. Featured games keep their badge and their own record. Switch: QB_CARD_DEEP=off (featured games
#: alone, as before).
CARD_DEEP_ENV = "QB_CARD_DEEP"


def card_deep_on() -> bool:
    """Every game's card as deep as a featured one's (QB_CARD_DEEP=off: featured games alone, as before)."""
    import os as _os
    return _os.environ.get(CARD_DEEP_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


#: The project's price gate: never a leg worse than this (NFL Bet checking §0).
CARD_PRICE_GATE = -250
#: The closest picks a card with nothing to post names, and what they need.
CARD_CLOSEST = 2


def _card_side(r: dict) -> str:
    s = str(r.get("side") or "").strip().upper()
    return "OVER" if s in ("OVER", "YES") else "UNDER" if s in ("UNDER", "NO") else s


def _card_in_game(c: Ctx, r: dict) -> bool:
    teams = set(c.teams)
    if r.get("kind") == "game":
        return {r.get("home"), r.get("away")} == teams or {r.get("team"), r.get("opponent")} == teams
    return r.get("team") in teams and (not r.get("opponent") or r.get("opponent") in teams)


def _reunion_lines(c: Ctx) -> list:
    """engine/reunion's lines for this game's men with a prop on the board (NFL; the build's history connection).
    [] when there is none, or the history cannot be read."""
    if c.sport != "nfl" or c.conn is None or not c.season:
        return []
    try:
        from . import reunion
        from .qbchange import club_words
        seen, players = set(), []
        for r in _card_pool(c):
            who, team = str(r.get("player") or ""), str(r.get("team") or "")
            if who and team in c.teams and (who, team) not in seen:
                seen.add((who, team))
                players.append((who, team))
        return reunion.lines_for(c.conn, players, int(c.season), club_words)
    except Exception:                                        # noqa: BLE001 — words only: a history that will not read says nothing
        return []


def _card_pool(c: Ctx, key: str = "rows") -> list:
    """The one board's rows for this game (its order is best to worst: tier,
    then how hard the matchup backs it, then our chance), or its held-back
    picks; the Most Likely list where a league has no one board."""
    board = c.result.get("likely_board") or {}
    if board.get("rows") is not None or key == "held":
        pool = board.get(key) or []
    else:
        pool = sorted((x for x in c.result.get("most_likely") or [] if isinstance(x, dict)),
                      key=lambda x: -float(x.get("model_prob") or 0))
    return [r for r in pool if isinstance(r, dict) and _card_in_game(c, r) and r.get("model_prob") is not None
            and (key == "held" or r.get("tier") != "held")]


#: THE CARD PUTS THE PICKS THE RECORD BACKS FIRST (step AAO, 21 November 2026; Ethan:
#: "making good picks ... look at all the data"). On the record of every settled Most
#: Likely pick (the public day records, read 21 November), an NFL pick whose chance sat
#: more than CARD_BOOK_GAP over the book's own fair chance hit 45% (92 picks, where we
#: said 75%) and 53% since (45, where we said 87%), while every other NFL pick hit 58%
#: both times; and an NBA prop one play settles (gameparlays.ONE_PLAY_LEGS) hit 62% as a
#: single (361, -7.6% at its prices) where every other NBA pick hit 65% (+3.3%). So on a
#: report's card those go behind every other bet (reads stay last): a game shows them
#: only when it has nothing better. College football's hit what the rest did (57% and
#: 55%), so its card is left as it is. Switch: QB_CARD_DOUBT=off.
CARD_BOOK_GAP = 0.10
CARD_DOUBT_SPORTS = ("nfl",)


def _card_doubted(sport: str, r: dict) -> bool:
    """A bet the card puts behind the rest (CARD_BOOK_GAP, step AAO). Never raises."""
    import os as _os
    if not isinstance(r, dict) or _os.environ.get("QB_CARD_DOUBT", "on").strip().lower() in ("off", "0", "no", "false"):
        return False
    from . import gameparlays as _gp
    from .twoleg import _fair_line_of
    # Each reader below never raises (one_play_leg, qb_volume_leg, book_fair, _fair_line_of, _f).
    # A quarterback's pass-attempt over goes behind too (gameparlays.QB_VOLUME_LEGS, step AAQ).
    # An NBA under on rebounds plus assists too (gameparlays.RECORD_OFF_LEGS, 14 December 2026).
    if _gp.one_play_leg(sport, r) or _gp.qb_volume_leg(sport, r) or _gp.record_off_leg(sport, r):
        return True
    if str(sport or "").lower() not in CARD_DOUBT_SPORTS:
        return False
    p = _f(r.get("model_prob"))
    # The book's chance at the pick's OWN line (twoleg._fair_line_of, step AAT): a ladder rung's
    # `fair_prob` is its main line's, which read every -250 rung as far over a -110 book.
    fair = _gp.book_fair({"fair_line": _fair_line_of(r), "odds": r.get("odds")})
    return p is not None and fair is not None and p - fair > CARD_BOOK_GAP


#: A PLAYER'S SEAT GOES TO THE PICK OUR RECORD BACKS (15 December 2026; the owner, 14 December: "add more markets
#: ... if we know they're going to win, like how our other shit is winning ... the game report parlays, the same game
#: parlays ... that's where all the profit is coming from"). A card seats one pick a player, and its order (tier, then
#: the matchup's backing, then our chance) gave a pass catcher's seat to his receptions over ahead of his
#: receiving-yards over on our chance alone. A receptions ladder steps a catch at a time, so its last rung inside the
#: -250 gate (CARD_PRICE_GATE) sits near the gate; a yards ladder steps ten yards, so its last rung inside sits
#: lighter, at a lower chance (Christian Watson, 14 December: 3.5 catches at -250, our 61.7%, took the seat from 59.5
#: yards at -204, our 60.3%). To 14 December the NFL's reports picked receptions 124 times and receiving yards 6, and
#: of the 914 graded legs on every NFL ticket built from those picks (three-leg, two-leg, scorers, SGPX) not one was
#: receiving or rushing yards. On the Record the Most Likely list's receiving-yards overs hit 67.2% of 509 where we
#: said 65.8%, its receptions overs 64.4% of 410 where we said 65.6%, and the loose shadow book went 67-40 (+18%) on
#: receiving yards, 38-42 (+4%) on receptions. Now, in the NFL, among a player's prop picks of the tier and matchup
#: backing his first one has, the one whose chance stands highest once moved toward what its kind has hit on our
#: record (`record_backed`: the row's own `record_seen`, the one board's record check by market, side and chance
#: band, shrunk by RECORD_SEAT_K, never more than RECORD_SEAT_MAX) takes his seat, in his first one's place; the
#: other stays on the board. Nothing is added to or taken off the board, and no market is ruled in or out: the record
#: chooses which of a player's picks sits, so a market that hits where we say competes with one that hits under it.
#: Switch: QB_RECORD_SEAT=off.
#: …AND IN THE NBA AND COLLEGE FOOTBALL (15 December 2026; the owner: "we should add those if it makes money and see
#: what other markets all other sports are missing and if they make money then add them to the game report bets and
#: parlays"). The public record (read 15 December) shows each league's winning markets that the cards' seats keep out:
#: college football's receiving-yards overs hit 65.4% on the Most Likely book (123-65, +0.28u) where its receptions
#: overs hit 61.4% (121-76, -2.30u), yet the receptions rode 335 legs and the yards 4; the NBA's rebounds-plus-assists
#: overs went 98-56 (+3.82u at 0.1u a pick) and sat on 9 report cards, its blocks overs 31-11 (+2.21u), its threes
#: unders 240-131 (+3.07u). Hockey and college basketball show no winning market the cards keep out (hockey's points
#: overs win on the board and lose on the reports, 78-46), so they keep chance alone until their own read says more.
RECORD_SEAT_SPORTS = ("nfl", "nba", "cfb")
RECORD_SEAT_ENV = "QB_RECORD_SEAT"
#: A record cell of n settled picks moves our chance by n / (n + RECORD_SEAT_K) of its gap (hit less claimed).
RECORD_SEAT_K = 100
#: …and by no more than this either way: a gap wider than the record check's own miss (likelyboard.RECORD_MISS)
#: already moves a pick's tier, which comes first.
RECORD_SEAT_MAX = 0.05


def record_seat_on(sport) -> bool:
    """The record-backed seat's switch, in its leagues (RECORD_SEAT_SPORTS; QB_RECORD_SEAT=off: chance alone)."""
    import os as _os
    return (str(sport or "").lower() in RECORD_SEAT_SPORTS
            and _os.environ.get(RECORD_SEAT_ENV, "on").strip().lower() not in ("off", "0", "no", "false"))


def record_backed(r: dict):
    """A pick's chance moved toward what its kind has hit on our record (RECORD_SEAT_K, RECORD_SEAT_MAX): the row's
    own ``record_seen`` (the one board's record check: its market, side and chance band). Our chance where the
    record has not spoken (fewer settled than it needs), None where the row carries none. Never raises."""
    p = _f((r or {}).get("model_prob")) if isinstance(r, dict) else None
    if p is None:
        return None
    seen = r.get("record_seen")
    if not isinstance(seen, dict):
        return p
    try:
        n, need = int(seen.get("n") or 0), int(seen.get("need") or 0)
        rate, claimed = _f(seen.get("rate")), _f(seen.get("claimed"))
    except (TypeError, ValueError):
        return p
    if n <= 0 or n < need or rate is None or claimed is None:
        return p
    move = (rate - claimed) * n / (n + RECORD_SEAT_K)
    return p + max(-RECORD_SEAT_MAX, min(RECORD_SEAT_MAX, move))


def _record_seated(bets: list) -> list:
    """``bets`` in the card's order with each player's seat taken by `record_backed`'s pick among his prop picks of
    the tier and matchup backing his first one has, in his first one's place; every other row where it was. A
    player's first row that is no prop (a touchdown scorer, a game's line) keeps his seat. Never raises."""
    try:
        first: dict = {}
        mates: dict = {}
        for i, r in enumerate(bets):
            who = str(r.get("player") or "") if isinstance(r, dict) else ""
            if not who or game_side(r) is not None:
                continue
            if who not in first:
                first[who] = i
                mates[who] = [i] if str(r.get("lane") or "prop") == "prop" else []
                continue
            f = bets[first[who]]
            if (mates[who] and str(r.get("lane") or "prop") == "prop"
                    and str(r.get("tier") or "") == str(f.get("tier") or "")
                    and r.get("matchup_strength") == f.get("matchup_strength")):
                mates[who].append(i)
        out = list(bets)
        for idx in mates.values():
            if len(idx) < 2:
                continue
            score = {i: record_backed(bets[i]) for i in idx}
            best = max(idx, key=lambda i: (score[i] if score[i] is not None else -1.0, -i))
            if best != idx[0]:
                out[idx[0]], out[best] = bets[best], bets[idx[0]]
        return out
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the card's record-backed seats not read ({type(exc).__name__}: {exc}); the card's order stands")
        return bets


def record_seat_report(board: dict, sport: str = "nfl") -> list:
    """What the record-backed seat reads on a built board (homecheck ``seats``): each market and side's record cell
    the one board's prop rows carry (settled, hit, said), and each player whose seat the record moves, his first pick
    and the one that sits. Read-only; lines to print. Never raises."""
    try:
        rows = [r for r in ((board or {}).get("likely_board") or {}).get("rows") or []
                if isinstance(r, dict) and r.get("model_prob") is not None and r.get("tier") != "held"]
        cells: dict = {}
        for r in rows:
            seen = r.get("record_seen") or {}
            if str(r.get("lane") or "prop") == "prop" and seen.get("n"):
                k = (str(r.get("market") or ""), str(r.get("side") or "").upper(), seen.get("claimed"), seen.get("rate"))
                cells.setdefault(k, [int(seen.get("n") or 0), int(seen.get("need") or 0), 0])[2] += 1
        on = record_seat_on(sport)
        out = [f"  {'in force' if on else 'NOT in force (what it would move)'} for {sport}; {len(rows)} rows on the "
               "one board"]
        out.append("  the record the seats read (market, side: settled, hit vs said, rows carrying it):")
        for (m, sd, claimed, rate), (n, need, k) in sorted(cells.items()):
            said = f"hit {rate:.1%} vs said {claimed:.1%} ({rate - claimed:+.1%})" if rate is not None else \
                f"too short ({n} of {need})"
            out.append(f"    {m:14s} {sd:5s} n {n:5d}  {said}  rows {k}")
        games: dict = {}
        for r in rows:
            games.setdefault(frozenset((str(r.get("team") or ""), str(r.get("opponent") or ""))), []).append(r)
        moved = 0
        for key in sorted(games, key=lambda g: sorted(g)):
            # As the card reads them (`_card_rows`): the bets the record does not doubt, no read.
            got = [r for r in games[key] if not read_only(r) and not _card_doubted(sport, r)]
            after = _record_seated(got)
            firsts: dict = {}
            for before_r, after_r in zip(got, after):
                if before_r is not after_r:
                    who = str(before_r.get("player") or "")
                    if who and who not in firsts and str(after_r.get("player") or "") == who:
                        firsts[who] = (before_r, after_r)
            for who, (a, b) in firsts.items():
                moved += 1
                out.append(f"    {who}: {a.get('market')} {a.get('side')} {a.get('line')} our {float(a['model_prob']):.1%} "
                           f"(backed {record_backed(a):.1%}) -> {b.get('market')} {b.get('side')} {b.get('line')} "
                           f"our {float(b['model_prob']):.1%} (backed {record_backed(b):.1%})")
        out.insert(2 + len(cells), f"  seats the record {'moves' if on else 'would move'} on this board: {moved}")
        return out
    except Exception as exc:                                 # noqa: BLE001
        return [f"  the seats could not be read ({type(exc).__name__}: {exc})"]


def _card_rows(c: Ctx) -> list:
    """The card's picks: one a player, at most CARD_MAX_FEATURED in every game since 15 December (CARD_DEEP; with
    QB_CARD_DEEP=off a featured game's alone, the rest CARD_MAX), best first, every bet ahead of any read (READ_ONLY): a
    market we cannot price never takes a bet's place on the card, and so on
    the record (ZT: 19 of the NFL's 47 report picks on 20 November were reads).
    A bet the record doubts (`_card_doubted`, step AAO) goes behind the other bets, and so does a passing or
    receiving over in harsh weather (engine/gameparlays.harsh_over, 15 December 2026); past CARD_MAX seats only a bet
    the record trusts sits.
    In the NFL, the NBA and college football a player's seat goes to his pick our record backs (`_record_seated`)."""
    from . import gameparlays as _gp
    deep = card_deep_on()
    most = CARD_MAX_FEATURED if (deep or c.featured) else CARD_MAX
    pool = _card_pool(c)
    out, seen, sides = [], set(), {}
    bets = [r for r in pool if not read_only(r)]
    wx = (getattr(c, "g", None) or {}).get("weather")
    doubted = [r for r in bets if _card_doubted(getattr(c, "sport", ""), r)
               or _gp.harsh_over(getattr(c, "sport", ""), r, wx)]
    kept = [r for r in bets if r not in doubted]
    if record_seat_on(getattr(c, "sport", "")):
        kept = _record_seated(kept)
    trusted = {id(r) for r in kept}
    ordered = kept + doubted + [r for r in pool if read_only(r)]
    for r in ordered:
        if deep and len(out) >= CARD_MAX and id(r) not in trusted:
            # A seat past the standard card's goes to a bet the record trusts (CARD_DEEP): never a doubted pick or a read.
            continue
        who = str(r.get("player") or "")
        if not who or who in seen:
            continue
        gs = game_side(r)
        if gs is not None:
            what, side = gs
            if sides.get(what, side) != side:
                # The other side of a line the card already takes (step AEB): never both.
                continue
            sides[what] = side
        seen.add(who)
        out.append(r)
        if len(out) == most:
            break
    return _balance_card(c, out, ordered, doubted)


#: THE CARD SEATS THE OTHER TEAM'S PICK WHEN IT IS AS GOOD (step AEH, 24 November 2026; Ethan: "make sure all game
#: reports and bets included not always just favore the favored team", and decision 19: "All I want is picks that win
#: the most"). When every player pick on a card is one team's, the other team's best pick takes the card's last player
#: seat if it sits in the same tier as the pick it replaces and our chance for it is at least as high: the card loses
#: nothing by the chance it shows, and a game with two offenses is not read as one. The card's order is otherwise
#: kept, because it is right more often than not: on every finished game's report picks that day, the team with more
#: of its game's picks hit 65.9% (440 of 668) and the other team 60.9% (151 of 248), +5.0 points ± 3.6. A doubted
#: pick (`_card_doubted`) or a read never takes the seat.
def _balance_card(c: Ctx, out: list, ordered: list, doubted: list) -> list:
    """The card's picks with the other team seated when its pick is as good (step AEH), in the card's own order.
    Never raises."""
    try:
        teams = set(getattr(c, "teams", ()) or ())
        players = [r for r in out if game_side(r) is None and r.get("team") in teams and not read_only(r)]
        if len(players) < 2 or len({r.get("team") for r in players}) != 1:
            return out
        drop = players[-1]
        have, tier, floor = drop.get("team"), str(drop.get("tier") or ""), _f(drop.get("model_prob"))
        names = {str(r.get("player") or "") for r in out}
        other = next((r for r in ordered if r.get("team") in teams and r.get("team") != have
                      and game_side(r) is None and not read_only(r) and not any(r is d for d in doubted)
                      and str(r.get("tier") or "") == tier and floor is not None
                      and (_f(r.get("model_prob")) or 0.0) >= floor
                      and str(r.get("player") or "") and str(r.get("player")) not in names), None)
        if other is None:
            return out
        _both_note(c, seated=1)
        keep = [r for r in out if r is not drop] + [other]
        order = {id(r): i for i, r in enumerate(ordered)}
        return sorted(keep, key=lambda r: order.get(id(r), len(order)))
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ card's other team not read ({type(exc).__name__}: {exc}); the card stands as built")
        return out


#: ONE SIDE OF A GAME ON A CARD (step AEB, 24 November 2026). On the record of How our reports did, five finished
#: games' reports carried both sides of one spread: the Vikings at the 49ers both "49ers −3" (won) and "Vikings
#: +3.5" (lost), Eastern Michigan at Western Michigan both sides of 14.5, and three more college games. Those
#: came before 22 November, when every version of a card was journaled and a line that moved during the week
#: left both sides on the record (a report's picks post once since step ABQ); but nothing kept one card from
#: holding both. A card now backs one club across the moneyline and the spread, one side of the total and one
#: side of each club's team total: the first in its order, which is best first. Every league's card (leaguereport
#: builds its reports through `finish`).
GAME_SIDE_MARKETS = ("moneyline", "spread", "total", "team_total")


def game_side(r: dict):
    """(what a game row bets on, the side it takes): a moneyline or a spread backs a club ("club", the club), a
    total a side ("total", "over"), a team total a side of one club's number; None for a player's pick."""
    if not isinstance(r, dict):
        return None
    m = str(r.get("bet_type") or r.get("market") or "").lower()
    if r.get("kind") != "game" and m not in GAME_SIDE_MARKETS:
        return None
    if m in ("moneyline", "spread"):
        club = str(r.get("team") or "")
        return ("club", club) if club else None
    side = str(r.get("side") or "").lower()
    side = {"yes": "over", "no": "under", "o": "over", "u": "under"}.get(side, side)
    if not side:
        return None
    return (f"team_total|{r.get('team') or ''}", side) if m == "team_total" else (m, side)


# --- a report's picks post with its parlays, then never change (ABQ) ------------------------------
#: A REPORT'S PICKS POST ONCE, WITH ITS PARLAYS, AND NEVER CHANGE (step ABQ, 22 November 2026). Ethan, the
#: Sunday morning: "let's also work on not throwing a million different picks into one game report and keep
#: switching picks and stuff like that, like the issue we had last night for NBA ... So we need to figure out
#: the timeline for that". Every build chose a report's picks afresh, and the report book journals a pick the
#: first time any version shows it (engine/reportbets), so a game piled up picks through the day (Saturday
#: night's seven NBA reports: 50 graded singles) and a reader saw different ones on each visit. Now a game's
#: picks follow its parlays' timeline (engine/gameparlays.post_lead: 75 minutes before an NFL kickoff, just
#: after its inactives; 90 elsewhere). Before the post time the report gives its whole analysis, says when its
#: picks post, and nothing in it is a pick: no card, no pick on a read, nothing journaled. At the post time its
#: card and the picks its reads carry post once, built from the newest injury news, lineups and lines, and from
#: then until the start the report shows them exactly as posted (each kept report, engine/reportkeep; every
#: other section still updates). So a game posts its picks once, and those are the ones the Record counts.
#: A start that cannot be read posts as built, as before. Off without a deploy:
#: ``sudo ./deploy/setenv.sh QB_REPORT_PICKS_POST off``.
PICKS_POST_ENV = "QB_REPORT_PICKS_POST"
#: The board's working key for each game's picks as it posted them (`posted_picks_from`; never published).
PICKS_POSTED_KEY = "_gr_posted_picks"
#: Sections whose items never carry a pick of the report's own (the parlays post on their own clock).
PICKS_NOT_IN = ("parlays",)


def picks_post_on() -> bool:
    """The picks' post time's switch (QB_REPORT_PICKS_POST=off: a report shows its picks as each build makes them)."""
    import os as _os
    return _os.environ.get(PICKS_POST_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def picks_wait(sport: str, g: dict, now=None, ready=None) -> dict | None:
    """``{"post_at", "text"}`` while a game's picks are still to post; None once they post, with the switch
    off, or when its start cannot be read. Never raises."""
    if not picks_post_on() or not isinstance(g, dict):
        return None
    try:
        import datetime as _dtm
        from . import gameparlays
        start = gameparlays.game_start(g)
        if start is None:
            return None
        now = now or _dtm.datetime.now(_dtm.timezone.utc)
        lead = gameparlays.post_lead(sport)
        due, at, waiting = gameparlays.post_due(start, sport, now, ready)
        if due:
            return None
        words = gameparlays._et_clock(at)
    except Exception:                                        # noqa: BLE001
        return None
    if waiting:
        # Both teams' inactives not yet on the board (engine/gameparlays.post_due, step ACB).
        return {"post_at": at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "text": (f"Our picks for this game post once {gameparlays.wait_words(sport)}, "
                         f"{('at ' + words) if words else 'before it starts'} at the latest, with its parlays, built "
                         "then from the newest injury news, lineups and lines; once posted they never change, and "
                         "they are the ones the Record counts")}
    return {"post_at": at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "text": (f"Our picks for this game post {('at ' + words) if words else 'before it starts'}, about {lead} "
                     "minutes before the start, with its parlays, built then from the newest injury news, lineups "
                     "and lines; once posted they never change, and they are the ones the Record counts")}


def _has_pick(s: dict) -> bool:
    return any(isinstance(it, dict) and (it.get("bet") or it.get("pick"))
               for b in s.get("blocks") or [] if isinstance(b, dict) for it in b.get("items") or [])


def posted_picks_from(kept_file) -> dict:
    """{game key: {"card": section, "sections": {key: section}, "at": iso}}: each game still to play whose last
    kept report had posted its picks (its card carries ``posted_at``), read from the file engine/reportkeep
    keeps. {} with no file; never raises."""
    try:
        from .reportlog import read
        games = read(kept_file).get("games")
    except Exception:                                        # noqa: BLE001
        return {}
    out: dict = {}
    for k, rec in (games.items() if isinstance(games, dict) else ()):
        rep = rec.get("report") if isinstance(rec, dict) else None
        secs = [x for x in (rep or {}).get("sections") or [] if isinstance(x, dict) and x.get("key")]
        card = next((x for x in secs if x.get("key") == "card"), None)
        if not card or not card.get("posted_at"):
            continue
        out[k] = {"card": card, "at": card["posted_at"],
                  "sections": {x["key"]: x for x in secs if x.get("key") != "card" and x.get("posted_at")}}
    return out


#: A POSTED PICK AT THE BOOK'S PRICE NOW (16 December 2026; the owner: "We will take the picks at the price we get
#: them then never remove the picks and just update the prices for the user"). Once a game's picks post, its card is
#: the one it posted, as posted (`picks_timeline`), prices and all, while the books move. Each pick on it now also
#: says the best price a book in the latest pull lists at its own number and side (gameparlays.price_now, as its
#: tickets' legs do): ``now_price`` in the card's words ("FanDuel −220"), or ``now_gone`` where the books have moved
#: off its number. The page shows the price now first and the one it posted at beside it. The pick itself, its
#: ``price`` and its ``bet`` are as posted: the record journals each pick once, at the price it posted at
#: (engine/reportbets.journal), and nothing here writes to it.
CARD_NOW_KEYS = ("now_price", "now_gone")


def price_card_now(c: Ctx, sections: list) -> int:
    """Each pick on a posted card (its picks blocks, the value picks' too) at the book's price now: ``now_price`` or
    ``now_gone`` (CARD_NOW_KEYS), written afresh each build, so an earlier pull's price is never said as today's; a
    read, a game bet and a pick the pull cannot speak for say nothing new. Returns the picks priced now; never
    raises."""
    try:
        from .gameparlays import carried_picks, now_words, price_now, quote_index
        index = quote_index(getattr(c, "result", None) or {})
        carried = carried_picks(getattr(c, "result", None) or {})
    except Exception:                                        # noqa: BLE001
        index, carried = {}, {}
    n = 0
    for s in sections or []:
        if not isinstance(s, dict) or s.get("key") != "card":
            continue
        for b in s.get("blocks") or []:
            if not isinstance(b, dict) or b.get("type") != "picks":
                continue
            for it in b.get("items") or []:
                if not isinstance(it, dict):
                    continue
                for k in CARD_NOW_KEYS:
                    it.pop(k, None)
                bet = it.get("bet") if isinstance(it.get("bet"), dict) else None
                if not bet or bet.get("game") or bet.get("read_only") or it.get("read_only") or not index:
                    continue
                try:
                    now = price_now(bet, index, carried)
                    if not now:
                        continue
                    if now.get("gone"):
                        leg = dict(bet, now_listed=False, now_near=list(now["near"]) if now.get("near") else None)
                        it["now_gone"] = now_words(leg, _odds_word)["now_gone"]
                        continue
                    it["now_price"] = " ".join(x for x in (str(now["book"] or ""), _odds_word(now["odds"])) if x)
                    n += 1
                except Exception:                            # noqa: BLE001
                    continue
    return n


def picks_timeline(c: Ctx, sections: list, now=None) -> list:
    """The report's sections on its picks' timeline (step ABQ): before the post time its card says when its picks
    post and no other section carries one; once posted, the card and every section that posted a pick are the
    ones the game posted, as posted; at the post time, this build's picks, marked as posted (``posted_at``).
    A game already started is kept whole by engine/reportkeep. Never raises: on a fault the sections stand."""
    try:
        from .gameparlays import inactives_ready as _ready
        from .reportlog import game_key
        # Posted already: as posted, whatever the clock says now (step ACF: a kickoff the scoreboard moves later
        # takes no posted pick off the report).
        kept = (((c.result or {}).get(PICKS_POSTED_KEY) or {}).get(game_key(c.g)) or {}) if picks_post_on() else {}
        wait = None if kept.get("card") else picks_wait(
            getattr(c, "sport", ""), c.g, now=now, ready=_ready(getattr(c, "result", None), c.g, getattr(c, "sport", "")))
        if wait:
            out = []
            for s in sections:
                if s.get("key") == "card":
                    out.append(_section("card", "Our picks for this game",
                                        [dict(_p(wait["text"]), post_at=wait["post_at"])]))
                    continue
                if s.get("key") not in PICKS_NOT_IN:
                    for b in s.get("blocks") or []:
                        for it in (b.get("items") or []) if isinstance(b, dict) else []:
                            if isinstance(it, dict):
                                it.pop("pick", None)
                                it.pop("bet", None)
                out.append(s)
            return [x for x in out if x]
        if not picks_post_on():
            return sections
        if kept.get("card"):
            held = dict(kept.get("sections") or {}, card=kept["card"])
            out = [copy.deepcopy(held[s.get("key")]) if s.get("key") in held else s for s in sections]
            # A posted section this build did not write (a read that went quiet) still shows what it posted.
            have = {s.get("key") for s in out}
            out += [copy.deepcopy(v) for k2, v in held.items() if k2 not in have]
            # …each posted pick at the book's price now, the price it posted at kept (`price_card_now`).
            price_card_now(c, out)
            return out
        import datetime as _dtm
        stamp = (now or _dtm.datetime.now(_dtm.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for s in sections:
            if s.get("key") == "card" or (s.get("key") not in PICKS_NOT_IN and _has_pick(s)):
                s["posted_at"] = stamp
        return sections
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the picks' post time not applied for {getattr(c, 'away', '')}@{getattr(c, 'home', '')} ({exc})")
        return sections


def _american(p: float) -> int | None:
    if not 0.0 < p < 1.0:
        return None
    return int(round(-100.0 * p / (1.0 - p))) if p >= 0.5 else int(round(100.0 * (1.0 - p) / p))


def _odds_word(o) -> str:
    try:
        o = int(float(o))
    except (TypeError, ValueError):
        return ""
    return f"+{o}" if o > 0 else str(o).replace("-", "−")


def card_numbers(r: dict) -> str:
    """"Our chance 74% · fair −285 · play to −250": the modeled hit rate, its
    fair price, and the most to pay for it — the fair price, or the project's
    price gate where the fair price is past it."""
    p = _f(r.get("model_prob"))
    if p is None:
        return ""
    fair = _american(p)
    if fair is None or read_only(r):
        # A read has no fair price to pay to (READ_ONLY): our number ranks it and cannot price it.
        return f"Our chance {_pct(p)}"
    play = max(fair, CARD_PRICE_GATE) if fair < 0 else fair
    to = f"play to {_odds_word(play)}" + (" or better" if play > 0 else "")
    return f"Our chance {_pct(p)} · fair {_odds_word(fair)} · {to}"


def card_form(c: Ctx, r: dict) -> str:
    """"Over 6.5 in 7 of 10 games this season, 4 of the last 5 (last 5: 8, 9,
    6, 7, 11)" — his own games against this number, newest first."""
    if r.get("kind") == "game" or r.get("line") is None:
        return ""
    mk, side = str(r.get("market") or ""), _card_side(r)
    log = (c.form.get(r.get("player")) or {}).get("log") or []
    if not log:
        from .nba import legwords
        return legwords.recent(r, side)                      # basketball: off the board's row ("" for another league's bet)
    keys = HIT_MARKETS.get(mk)
    if keys is None:
        keys = (mk,)
        log = [g for g in log if mk in (g.get("s") or {})]
    if len(log) < 3 or side not in ("OVER", "UNDER"):
        return ""
    try:
        line = float(r["line"])
    except (TypeError, ValueError):
        return ""
    vals = [sum(float((g.get("s") or {}).get(k) or 0.0) for k in keys) for g in log]
    hit = [(v > line) if side == "OVER" else (v < line) for v in vals]
    recent = hit[:HIT_RECENT]
    what = ("Scored" if mk == "anytime_td" and side == "OVER" else
            f"{'Over' if side == 'OVER' else 'Under'} {line:g}")
    out = f"{what} in {sum(hit)} of {len(hit)} games this season"
    if len(hit) > len(recent):
        out += f", {sum(recent)} of the last {len(recent)}"
    if mk != "anytime_td":
        out += f" (last {len(vals[:HIT_RECENT])}: {', '.join(_num(v, 0) for v in vals[:HIT_RECENT])})"
    return out


#: The markets a read never leans (engine/gamescan._NO_LEAN_MARKETS): touchdowns ride their own research.
_NO_LEAN = ("anytime_td", "pass_td", "pass_int")


#: The markets each angle's "points to" names (engine/angles): a card says an angle only on a pick in one of them.
ANGLE_MARKETS = {"catches and yards": ("receptions", "rec_yds"),
                 "catches, yards and a touchdown": ("receptions", "rec_yds", "anytime_td"),
                 "rushing yards": ("rush_yds",), "a touchdown": ("anytime_td",)}


def card_why(c: Ctx, r: dict, angles: dict) -> list:
    """The matchup and the role behind the pick, as the research said them:
    the defence's leak to the player (engine/angles), the read's reasons on
    this pick's side, the share of the work, and what capped the pick if
    anything did."""
    from .nba.legwords import PARTS, own                     # a basketball bet's reasons are about its own stat
    out = []
    a = angles.get(r.get("player"))
    # AN ANGLE ONLY ON ITS OWN SIDE (step AIK, 27 November 2026): the card put the player's angle first on any pick
    # of the player's, so an under could open on "this defense leaks yards to top receivers". An angle is said on an
    # over (or a yes) in a market it points to; a bare text, as before, still reads on an over.
    text, points = (a if isinstance(a, tuple) else (a, None)) if a else (None, None)
    if text and _card_side(r) == "OVER" and (points is None or r.get("market") in ANGLE_MARKETS.get(points, ())):
        out.append(text)
    side = _card_side(r)
    rd = next((x for x in c.reads if x.get("player") == r.get("player")), None)
    if rd:
        lean = "OVER" if rd.get("read") in ("good", "breakout") else "UNDER" if rd.get("read") in ("tough", "avoid") else ""
        # A basketball read that leans nowhere can still hold a reason about this very bet (the other side allows the
        # fewest rebounds, on a rebounds under): said, as its parlay leg says it.
        if lean == side or (not lean and str(r.get("market") or "").lower() in PARTS):
            reasons = own(r.get("market"), rd.get("pro") if side == "OVER" else rd.get("con"))
            out += [str(x) for x in reasons[:2]]
        elif lean and side in ("OVER", "UNDER") and not rd.get("mixed") and r.get("market") in (rd.get("lean") or ()) \
                and r.get("market") not in _NO_LEAN:
            # A PICK AGAINST ITS PLAYER'S READ SAYS SO FIRST (step AIA), as its parlay leg does: the read a card
            # above calls favorable, and this pick the other way, with our number.
            from .gameparlays import read_against_words
            leg = {"player": r.get("player"), "market": r.get("market"), "market_label": r.get("market_label"),
                   "side": side, "line": r.get("line"), "projection": r.get("projection"),
                   "p": r.get("model_prob") if r.get("model_prob") is not None else r.get("hit_prob"),
                   "read_against": {"read": rd.get("read"), "label": rd.get("label")}}
            said = read_against_words(leg, own=True)
            if said:
                out.insert(0, said)
        role = _role_line(rd)
        if role:
            out.append(f"Role: {role}")
    if r.get("method_note"):
        out.append(str(r["method_note"]))
    seen, keep = set(), []
    for x in out:
        if x not in seen:
            seen.add(x)
            keep.append(x)
    keep = keep[:4]
    # THE MAIN WAY IT LOSES (2026-11-15): the research's final card gave each
    # pick "the reasoning and the main way each one loses". His read's
    # strongest reason against this side, when the scan found one.
    if rd and side in ("OVER", "UNDER"):
        against = rd.get("con") if side == "OVER" else rd.get("pro")
        first = next((str(x) for x in own(r.get("market"), against)), "")
        if first:
            keep.append(f"The main way it loses: {first}")
    return keep


def card_kind(c: Ctx, r: dict) -> str:
    """How picks of this kind have hit: on our board (the board's record at
    this chance, likelyboard.record_seen), and in our hand-researched picks
    (engine/researchrecord) — side by side, so the kinds that have earned the
    trust show it."""
    from .researchrecord import line as research_line
    bits = []
    seen = r.get("record_seen") or {}
    if seen.get("rate") is not None:
        bits.append(f"{_pct(seen['rate'])} of {_num(seen['n'], 0)} on our board at this chance "
                    f"(we said {_pct(seen.get('claimed'))})")
    elif seen.get("n"):
        bits.append(f"{_num(seen['n'], 0)} settled on our board at this chance, too few to say")
    res = research_line(c.sport, r.get("market"), r.get("side")) if r.get("kind") != "game" else ""
    if res:
        bits.append(res)
    if not bits:
        return ""
    label = str(r.get("market_label") or r.get("market") or "").lower()
    side = _card_side(r)
    kind = (f"{label} {side.lower()}s" if side in ("OVER", "UNDER") and r.get("market") != "anytime_td"
            else "touchdown picks" if r.get("market") == "anytime_td" else label)
    return f"{cap(kind)}: " + "; ".join(bits)


#: A ticket list's name on the short version, by the block's kind; the scorer pair's is the league's own word.
CARD_PARLAY_WORDS = {"three": "The parlay", "two": "The two-leg parlay"}


def _card_parlay(built: dict, sport: str = "") -> list:
    """The game's first three-leg ticket, first two-leg ticket and first scorer pair, one line each."""
    pair = "The touchdown pair" if sport in ("nfl", "cfb") else "The scorer pair"
    out = []
    for b in (built.get("parlays") or {}).get("blocks") or []:
        if b.get("type") != "parlays" or not b.get("items") or b.get("kind") == "scorers3":
            continue
        t = b["items"][0]
        legs = " + ".join(str(l.get("pick") or "") for l in t.get("legs") or [] if l.get("pick"))
        parts = str(t.get("price_line") or "").split(" · ")
        price = "; ".join(p for p in parts if p == parts[0] or p.startswith("take it at"))
        head = CARD_PARLAY_WORDS.get(b.get("kind"), pair)
        if legs:
            out.append(f"{head}: {legs}" + (f" — {price}" if price else ""))
    return out


def _bet_of(r):
    from .gameresults import bet_of
    return bet_of(r)


def _read_bet(r):
    from .gameresults import read_bet
    return read_bet(r)


#: THE PICKS ARE THE PARLAYS' LEGS (3 December 2026; Ethan, on MEM@PHI of 1 December, its picks 0 of 4 while two of its
#: three three-leg tickets won: "get rid of 'Picks' in the game reports. We only want the parlays bc the parlays picks
#: ARE the picks ... make the 'picks' in the game report just all the props we use for the 2 and 3 leg parlays. Change
#: that for all sports"). Once a game's tickets are built and posted (`_parlays_from_picks`, gameparlays.as_posted),
#: its card is each distinct leg of its three- and two-leg tickets in the order they ride them, and the report
#: journals those as its picks and nothing else (a read still says its lean; it is not a pick). A game with no
#: ticket posts no pick. The tickets are still built from the report's own picks (the first `sec_card`).
#: Off without a deploy: ``sudo ./deploy/setenv.sh QB_PICKS_ARE_LEGS off``.
PICKS_ARE_LEGS_ENV = "QB_PICKS_ARE_LEGS"
#: The game's ticket lists whose legs are its picks (its touchdown pairs are not).
PICKS_ARE_LEGS = ("threes", "twos")


def picks_are_legs_on() -> bool:
    import os as _os
    return _os.environ.get(PICKS_ARE_LEGS_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def _leg_rows(c: Ctx) -> list | None:
    """The card's rows when its picks are its tickets' legs (PICKS_ARE_LEGS): each distinct leg of the game's
    three- and two-leg tickets, as the board's row for it where the board has one (its words, numbers and grade),
    else the leg itself with its chance as ours. None with the switch off or when the tickets cannot be read."""
    if not picks_are_legs_on():
        return None
    try:
        from . import gameparlays, reportbets
        from .gameresults import bet_of
        x = gameparlays.for_game(c.result, c.home, c.away)
        # Before its post time a game's tickets are held (gameparlays.hold_until_post: ``post_at``, its lists
        # emptied) and its picks shown as none (`picks_timeline`): the board's picks stand in, unshown, as before.
        if not isinstance(x, dict) or x.get("post_at"):
            return None
        lb = c.result.get("likely_board") or {}
        by: dict = {}
        for r in [*(lb.get("rows") or []), *(c.result.get("most_likely") or []),
                  *(c.result.get("recommendations") or [])]:
            b = bet_of(r) if isinstance(r, dict) and r.get("model_prob") is not None else None
            if b:
                by.setdefault(reportbets.key(b), r)
        out, seen = [], set()
        for kind in PICKS_ARE_LEGS:
            for t in x.get(kind) or []:
                for leg in (t.get("legs") or []) if isinstance(t, dict) else []:
                    if not isinstance(leg, dict):
                        continue
                    row = dict(leg) if leg.get("model_prob") is not None else dict(leg, model_prob=leg.get("p"))
                    b = bet_of(row)
                    k = reportbets.key(b) if b else None
                    if k is None or k in seen or row.get("model_prob") is None:
                        continue
                    seen.add(k)
                    out.append(by.get(k) or row)
        return out
    except Exception as exc:                                 # noqa: BLE001
        # Not a quiet day's answer: the card falls back to the board's picks, and says why here.
        print(f"  ⚠️ the parlays' legs not read as the picks for {c.away}@{c.home} ({exc})")
        return None


def _card_item(c: Ctx, i: int, r: dict, angles: dict) -> dict:
    """One pick on the card as the page draws it: its rank, the pick in words, its book and price, our chance, its
    numbers, form and why, and the bet the page and the record grade it by."""
    from .gameparlays import pick_words
    leg = dict(r, _game_leg=r.get("kind") == "game")
    return {"rank": i, "player": r.get("player") if r.get("kind") != "game" else "",
            # A read wears no tier: "Top pick" beside "Read, not a bet" said two things at once.
            "team": r.get("team") or "", "tier": "" if read_only(r) else str(r.get("tier_label") or ""),
            "pick": pick_words(leg),
            "price": " ".join(x for x in (str(r.get("book") or ""), _odds_word(r.get("odds"))) if x),
            "chance": round(float(r["model_prob"]), 4), "numbers": card_numbers(r),
            "form": card_form(c, r), "why": card_why(c, r, angles), "kind": card_kind(c, r),
            # A read, not a bet, said on the pick (READ_ONLY).
            **({"read_only": READ_ONLY} if read_only(r) else {}),
            # Green, Yellow or Red: the price against our number, where the league
            # grades it (engine/pricegrade; the board stamps its rows).
            **({"price_grade": {k: r["price_grade"].get(k) for k in ("grade", "label", "words")}}
               if isinstance(r.get("price_grade"), dict) and not read_only(r) else {}),
            # Graded on the page once the game is over (engine/gameresults).
            **({"bet": _bet_of(r)} if _bet_of(r) else {})}


#: What the card says over the game's value picks (engine/valuepick) and under them.
VALUE_HEAD = "Value picks: chosen for the price, not parlay legs"
VALUE_NOTE = ("Each value pick is one of this game's Edge picks: near even money, taken because our number beats the "
              "price, and a bet on its own, never a parlay's leg. Each is recorded in the Edge book, apart from this "
              "report's own picks.")


def read_leans(c: Ctx) -> dict:
    """{player: the sides the report's matchup reads on him lean} ("over" for a breakout candidate or a good spot,
    "under" for a tough spot or a fade; matchpicks.LEAN_SIDE), a read `one_verdict` settled to neutral leaning none.
    Never raises: {} on a fault."""
    try:
        from .matchpicks import LEAN_SIDE
        out: dict = {}
        for x in getattr(c, "reads", None) or []:
            side = LEAN_SIDE.get(x.get("read")) if isinstance(x, dict) and not x.get("mixed") else None
            if side and x.get("player"):
                out.setdefault(str(x["player"]), set()).add(side)
        return out
    except Exception:                                        # noqa: BLE001
        return {}


def _value_blocks(c: Ctx, value: list, angles: dict) -> list:
    """The card's value picks (engine/valuepick) under its picks: a heading, the picks and a note; [] with none."""
    if not value:
        return []
    from .valuepick import GROUP
    return [_h(VALUE_HEAD),
            {"type": "picks", "group": GROUP,
             "items": [dict(_card_item(c, i, r, angles), group=GROUP) for i, r in enumerate(value, 1)]},
            {"type": "note", "text": VALUE_NOTE}]


def sec_card(c: Ctx, built: dict, legs: bool = False) -> dict | None:
    """OUR PICKS FOR THIS GAME — the research card (see CARD_MAX): the board's
    posted picks for the game, best first, each with its book and price, our
    chance, its fair price and the most to pay, how often he has cleared the
    number, the matchup and role behind it, and how picks of its kind have
    hit; then the game's parlay. A game with nothing that clears says so and
    names the closest picks and what held them back. None when the board has
    nothing on the game at all."""
    from .gameparlays import pick_words
    angles = {}
    try:
        from .angles import for_game
        for a in for_game(c, c.angle_tables) if c.angle_tables else []:
            if a.get("tone") == "up" and a.get("player") not in angles:
                angles[a["player"]] = (_sentence(a["text"])[:-1], a.get("points_to"))
    except Exception:                                        # noqa: BLE001
        angles = {}
    # The posted tickets' legs (PICKS_ARE_LEGS) on the report as it posts; the board's best picks while its
    # tickets are built from them.
    rows = _leg_rows(c) if legs else None
    card = _card_rows(c) if rows is None else rows
    items = [_card_item(c, i, r, angles) for i, r in enumerate(card, 1)]
    # THE GAME'S VALUE PICKS (engine/valuepick, on since the owner's yes of 16 December 2026): its Edge picks, chosen
    # for their price, under the picks and apart from them; never on a player the card seats, and never against the
    # report's read on its player (ONE VERDICT A PLAYER: `finish` settles the reads before this card is written). On
    # the report's own card only (``legs``, the one `finish` posts): the card the tickets are built from
    # (`_parlays_from_picks`) never carries one, so a value pick is never a parlay's leg; and no report bet
    # (reportbets.NOT_BETS), so the report's own picks and their record are as they were.
    from . import valuepick
    value = valuepick.for_game(c.result, c.teams, c.sport, seated=[r.get("player") for r in card],
                               leans=read_leans(c)) \
        if legs and items and valuepick.on(getattr(c, "sport", "")) else []
    blocks = []
    if items:
        blocks.append({"type": "picks", "items": items})
    else:
        held = _card_pool(c, "held")[:CARD_CLOSEST]
        if not held:
            return None
        blocks.append(_p("No pick on this game clears our bars at the current lines"))
        blocks.append(_h("Closest, and what holds each back"))
        blocks.append(_list(f"{pick_words(dict(r, _game_leg=r.get('kind') == 'game'))} "
                            f"({_pct(r.get('model_prob'))}): {str(r.get('held_note') or '').replace('held back: ', '')}"
                            for r in held))
    par = _card_parlay(built, c.sport)
    if par:
        blocks.append(_list(par))
    if rows is not None and items:
        blocks.append({"type": "note", "text": (
            "Our picks are the legs of this game's two- and three-leg parlays, each once, in the order the parlays "
            "ride them. Play to is the most to pay for one — its fair price at our chance, never past −250. "
            "Every pick is graded on the record.")})
        blocks += _value_blocks(c, value, angles)
        return dict(_section("card", "Our picks for this game", blocks), legs=True)
    blocks.append({"type": "note", "text": (
        "Ranked best to worst: the board's tier, then how hard the matchup backs the pick, then our chance"
        + ("; every bet comes before a read. " if any(it.get("read_only") for it in items) else ". ") +
        "Play to is the most to pay for it — its fair price at our chance, never past −250. "
        "Every pick is graded on the record." + (" A read is graded on this page only."
                                                 if any(it.get("read_only") for it in items) else ""))})
    blocks += _value_blocks(c, value, angles)
    return _section("card", "Our picks for this game", blocks)


def sec_angles(c: Ctx) -> dict | None:
    """THE ANGLES (engine/angles; Ethan, 2026-11-14: "it looks at the
    player's defense and offense and tries to find good matchups ... it's
    very hard to find that information if we are giving it"). Where each
    defence leaks to the players this offence has — the top receiver, the
    tight end, the quarterback's legs against the blitz, the red-zone
    scorer — each with its number, its rank and the market it points at,
    after Who's guarding who (step AIV; first after the short version until
    then)."""
    from .angles import for_game
    rows = for_game(c, c.angle_tables)
    if not rows:
        return None
    up = [r for r in rows if r.get("tone") == "up"]
    down = [r for r in rows if r.get("tone") == "down"]

    def claim(r):
        """The stat the angle points to, graded on a finished game: the
        player's number against his own average (engine/reportgrade)."""
        to = str(r.get("points_to") or "").lower()
        stat = ("anytime_td" if to == "a touchdown" else "rush_yds" if "rushing" in to else
                "pass_yds" if str(r.get("pos") or "").upper() == "QB" and "passing" in to else "rec_yds")
        return {"kind": "player", "player": r.get("player"), "team": r.get("team"), "pos": r.get("pos") or "",
                "stat": stat, "favors": "more" if r.get("tone") == "up" else "less"}
    blocks = []
    if up:
        blocks += [_h("Where to look"), _claimed_list((f"{_sentence(r['text'])[:-1]} → {r['points_to']}", claim(r))
                                                      for r in up)]
    if down:
        blocks += [_h("Where to be careful"),
                   _claimed_list((f"{_sentence(r['text'])[:-1]} → {r['points_to']}", claim(r)) for r in down)]
    # WHAT THEY ARE WORTH, MEASURED (step AIK): rebuilt week by week over 2022-2025 (engine/angles' MEASURED).
    blocks.append({"type": "note", "text": ANGLES_NOTE})
    return _section("angles", "The angles", blocks)


#: The angles' note (step AIK, 27 November 2026), from the replay in engine/angles' MEASURED.
ANGLES_NOTE = ("This season's games, from the box scores and the charting. Measured over the 2022–2025 seasons, "
               "rebuilt week by week from the games before each, these spots have not predicted a player's game: a "
               "player in a \"where to look\" spot beat their own average 40% of the time, about what any player in "
               "the same role does (43%). So they say where a defense has given up the most, not who will have a big "
               "game, and none of them moves our numbers.")


def _game_parlays(c: Ctx) -> dict | None:
    from .gameparlays import for_game
    return for_game(c.result, c.home, c.away)


#: How many shared-leg sentences one kind of ticket gets (step AIE): the most-shared legs first.
SHARED_NOTES = 2


def _leg_key(leg: dict) -> tuple:
    return (str(leg.get("player") or ""), str(leg.get("market") or ""), str(leg.get("side") or "").lower(),
            str(leg.get("line")))


def shared_leg_notes(tickets: list, heads: list) -> list:
    """HOW THE TICKETS PLAY TOGETHER (step AIE, 27 November 2026; Ethan's own Bears at Lions research: "Swift is on
    both tickets, so they win together. Both win 11% of the time, at least one wins 37%, and neither wins 63%").
    For each leg on two or more of one kind's tickets that share nothing else: how often all of them cash and how
    often at least one does, off each ticket's own chance and the shared leg's, taking the other legs as unrelated
    once the shared one is in (given it, each ticket's rest comes in at its chance over the shared leg's), and that
    the shared leg missing loses every one. ``heads``: the tickets' names, in order."""
    from .gameparlays import pick_words
    on: dict = {}
    for i, t in enumerate(tickets or []):
        for leg in (t or {}).get("legs") or []:
            on.setdefault(_leg_key(leg), []).append((i, leg))
    notes = []
    for _key, seats in sorted(on.items(), key=lambda kv: -len(kv[1])):
        if len(seats) < 2 or len(notes) >= SHARED_NOTES:
            continue
        idx = [i for i, _l in seats]
        legs_of = [{_leg_key(l) for l in tickets[i].get("legs") or []} for i in idx]
        if any(len(a & b) > 1 for n, a in enumerate(legs_of) for b in legs_of[n + 1:]):
            continue                                   # they share more than this leg: the arithmetic is not this
        p = _f(seats[0][1].get("p"))
        joints = [_f(tickets[i].get("joint")) for i in idx]
        if not p or p <= 0 or any(j is None or j <= 0 for j in joints):
            continue
        rest = [min(1.0, j / p) for j in joints]
        every = p
        none_of_rest = 1.0
        for q in rest:
            every *= q
            none_of_rest *= 1.0 - q
        some = p * (1.0 - none_of_rest)
        n = len(idx)
        who = _join([heads[i] for i in idx])
        notes.append(f"{who} {'both' if n == 2 else 'all'} need {pick_words(seats[0][1])} ({p:.0%}): "
                     f"{'both' if n == 2 else f'all {n}'} cash about {every:.0%} of the time and at least one "
                     f"about {some:.0%}, and a game without it loses {'both' if n == 2 else 'every one'}")
    return notes


def sec_parlays(c: Ctx) -> dict | None:
    """THE PARLAYS FOR THIS GAME (engine/gameparlays; Ethan, 2026-11-14:
    "for each game ... make 4 3-leg parlays ... and 3 2-leg touchdown
    parlays ... do the same shit that the report's doing"; 2026-11-20: "i want
    3 3 leg player prop parlays and 3 2 leg td prop parlays"; the same evening:
    "we want 3 two-leg parlays for each game report as well"; 28 December 2026,
    a few hours after it went to one of each: "there should always be 3 2leg td
    parlays and 3 3leg td parlays and 3 3leg player prop parlays and 3 2leg
    player prop parlays"). Three three-leg tickets, three two-leg tickets and
    three scorer pairs a game (engine/parlayplan; no pairs in basketball, whose
    books post no scorer), each with its price to take it, the script it needs,
    its backups and caveats — and the record's word on same-game parlays."""
    from .gameparlays import card, numbered, scorer_split
    from .saferlines import NOTE as SAFER_NOTE
    gp = _game_parlays(c)
    # A word over several; one alone is named by its own card (28 December: the same words twice, one under the other).
    over = lambda items, word: [_h(f"{word}s")] if len(items) > 1 else []    # noqa: E731
    if not gp:
        return None
    if gp.get("no_props") and not any(gp.get(k) for k in ("threes", "twos", "scorers")):
        # No prop priced in this game yet (THREELEG3): when its props are
        # bought, said once, where its tickets will be.
        return _section("parlays", "Parlays for this game", [_p(f"No parlays yet: {gp.get('props_note') or ''}")])
    if gp.get("post_at") and gp.get("post_note") and not any(gp.get(k) for k in ("threes", "twos", "scorers")):
        # NOT POSTED YET (step ABD, said by the report since step ABH): when this game's parlays post, once.
        # ``post_at`` lets the page say the time in the reader's own zone (js/report.js postNote).
        return _section("parlays", "Parlays for this game",
                        [dict(_p(gp["post_note"]), post_at=gp["post_at"])])
    blocks = []
    threes = [card(t, i, "three", c.sport) for i, t in numbered(gp.get("threes"))]
    if threes:
        blocks += over(threes, "Three-leg parlay") + [{"type": "parlays", "kind": "three", "items": threes}]
        # HOW THEY PLAY TOGETHER (step AIE): a leg on two or more of them.
        blocks += [_p(n) for n in shared_leg_notes(gp.get("threes") or [], [x["title"] for x in threes])]
        if gp.get("threes_note"):
            # Fewer than three: why, under the ones it made (gameparlays._report_note).
            blocks.append(_p(gp["threes_note"]))
    elif gp.get("threes_paper"):
        # On paper (a game from before 19 November, when a league's three-leg tickets could be held).
        blocks += [_h("Three-leg parlays"), _p(gp.get("threes_note") or "")]
    elif gp.get("threes_note"):
        blocks.append(_p(f"No three-leg parlay: {gp['threes_note']}"))
    # THE TWO-LEG PARLAYS (basketball's since ZT, every league's since 20 November).
    twos = [card(t, i, "two", c.sport) for i, t in numbered(gp.get("twos"))]
    if twos:
        blocks += over(twos, "Two-leg parlay") + [{"type": "parlays", "kind": "two", "items": twos}]
        blocks += [_p(n) for n in shared_leg_notes(gp.get("twos") or [], [x["title"] for x in twos])]
        if gp.get("twos_note"):
            blocks.append(_p(gp["twos_note"]))
    elif gp.get("twos_note"):
        blocks.append(_p(f"No two-leg parlay: {gp['twos_note']}"))
    # Under both: what a safer version is, and how the two have compared (engine/saferlines), once.
    if any(x.get("safer") for x in threes + twos):
        blocks.append({"type": "note", "text": SAFER_NOTE})
    duos, trios = scorer_split(gp.get("scorers"))
    # WHAT THE GAME'S TOTAL SAYS (29 December, gameparlays.td_outlook), above its touchdown parlays.
    outlook = gp.get("td_outlook")
    if outlook and (duos or trios):
        blocks += [_h("Touchdowns the lines expect"), dict(outlook, type="tdline", sport=c.sport)]
    pairs = [card(t, i, "scorers", c.sport) for i, t in numbered(duos)]
    if pairs:
        blocks += over(pairs, "Touchdown pair" if c.sport in ("nfl", "cfb") else "Scorer pair")
        blocks += [{"type": "parlays", "kind": "scorers", "items": pairs}]
        blocks += [_p(n) for n in shared_leg_notes(duos, [x["title"] for x in pairs])]
        if gp.get("scorers_note"):
            # Fewer than three: why, under the ones it made.
            blocks.append(_p(gp["scorers_note"]))
    elif gp.get("scorers_note"):
        blocks.append(_p(gp["scorers_note"]))
    if trios:
        three = [card(t, i, "scorers", c.sport) for i, t in numbered(trios)]
        blocks += over(three, "Three-leg touchdown parlay")
        blocks += [_p("Long shots, posted only when a game's total is high enough for this many touchdowns: "
                      "they miss far more often than they hit, so keep the bet small."),
                   {"type": "parlays", "kind": "scorers3", "items": three}]
        blocks += [_p(n) for n in shared_leg_notes(trios, [x["title"] for x in three])]
    if not blocks:
        return None
    note = ((c.result.get("game_parlays") or {}).get("note") or "")
    if note:
        blocks.append({"type": "note", "text": note})
    return _section("parlays", "Parlays for this game", blocks)


def parlay_sentence(c: Ctx) -> str:
    """The short version's parlay lines: the likeliest three-leg ticket, the
    likeliest two-leg one and the best scorer pair (football's
    on our research, TDSGP2; hockey's the likeliest; one with a stand-in
    scorer last), each with its price to take it."""
    from .gameparlays import RESEARCH_SPORTS, pick_words, scorer_rank, scorer_split
    gp = _game_parlays(c)
    if not gp:
        return ""
    bits = []
    likeliest = lambda x: -float(x.get("joint") or 0)                               # noqa: E731
    for key, word, rank in (("threes", "Best three-leg parlay", likeliest),
                            ("twos", "Best two-leg parlay", likeliest),
                            ("scorers", "Best touchdown pair" if c.sport in ("nfl", "cfb") else "Best scorer pair",
                             scorer_rank(c.sport in RESEARCH_SPORTS))):
        # Wherever it sits: a game's posted tickets keep their places (gameparlays.choose).
        t = min(scorer_split(gp.get(key))[0] if key == "scorers" else gp.get(key) or [], key=rank, default=None)
        if t:
            bits.append(f"{word}: {' + '.join(pick_words(l) for l in t['legs'])} — {float(t['joint']):.0%} by our "
                        f"numbers, take it at {t['take_words']} or better")
    return _sentence(". ".join(bits)) if bits else ""


#: THE ANGLES SIT AFTER WHO'S GUARDING WHO (step AIV; Ethan's answer, 29 November 2026: "1, B"). They opened every
#: NFL report from his Commanders at Giants research (2026-11-14); measured over 2022-2025 they don't predict a
#: player's game (step AIK: "where to look" right 39.9% of 2,431 against 42.8% for every player in the role), so the
#: matchup reads, which do carry a signal, come first and the angles follow them as context.
SECTIONS = (sec_swing, sec_facts, sec_meetings, sec_market, sec_rankings, sec_identity, sec_passrun,
            sec_injuries, sec_matchups, sec_angles, sec_trenches, sec_redzone, sec_context, sec_scripts, sec_watch,
            sec_parlays, sec_weather, sec_before)


def _words(sections) -> int:
    n = 0

    def count(x):
        nonlocal n
        if isinstance(x, str):
            n += len(x.split())
        elif isinstance(x, dict):
            for k, v in x.items():
                if k not in ("type", "headshot", "verdict", "tone", "key", "names", "marks", "rank_of", "rank_skip"):
                    count(v)
        elif isinstance(x, list):
            for v in x:
                count(v)
    count(sections)
    return n


def build(g: dict, result: dict, *, allowed: dict | None = None, sched=None,
          staff: dict | None = None, names: dict | None = None, form: dict | None = None,
          meetings: list | None = None, ideas: dict | None = None, sport: str = "nfl",
          meta: dict | None = None, changes: dict | None = None,
          grades: dict | None = None, angles: dict | None = None, conn=None) -> dict | None:
    """One game's report, or None for a row with no teams."""
    if not isinstance(g, dict) or not g.get("away") or not g.get("home"):
        return None
    c = Ctx(g, result, allowed=allowed, sched=sched, staff=staff, names=names,
            form=form, meetings=meetings, ideas=ideas, sport=sport, meta=meta, changes=changes,
            grades=grades, angles=angles, conn=conn)
    return finish(c, SECTIONS, sec_short)


#: The keys whose strings are names, codes or flags — never a sentence, so
#: `plain` leaves them as they are.
PLAIN_SKIP = frozenset(("type", "kind", "key", "player", "team", "headshot", "pos", "verdict", "tone",
                        "status", "href", "url", "id", "logo", "color", "side", "market", "game", "slug",
                        "names", "marks", "rank_of", "rank_skip",
                        # A publisher's headline is shown as the publisher wrote it (sec_news).
                        "headline", "source", "at", "flag",
                        # What a finished game is graded by and on (engine/reportgrade,
                        # engine/reportfacts).
                        "lean", "claims", "claim", "grade", "grades", "graded", "kept", "expect", "sim"))


def plain(text: str) -> str:
    """ONE REPORT, PLAIN WORDS (Ethan, 2026-11-15: "the wording in these
    reports are confusing and doesn't make sense or is hard to read").
    Whatever a section or a league's report wrote, the reader gets:

      * "the 1st-most" as "the most", and "the 6th-most" as "the
        sixth-most" — first to ninth in words, as a reader says them;
      * "(0% above the league)" as "(about average)";
      * "(109 a game) (over 5 games)" as "(109 a game, over 5 games)";
      * no ", a game" left behind by a missing number, and no double
        spaces."""
    import re
    s = str(text)
    s = re.sub(r"\bthe 1st-(most|fewest|best|worst|highest|lowest|stingiest)\b", r"the \1", s)
    s = re.sub(r"\bthe ([2-9])(?:nd|rd|th)-", lambda m: f"the {_ORDINAL_WORDS[int(m.group(1))]}-", s)
    s = re.sub(r"\(0(?:\.0)?% (?:above|below|more than|fewer than|less than)[^()]*\)", "(about average)", s)
    s = re.sub(r"\(([^()]*\ba game)\) \((over [^()]*\bgames?)\)", r"(\1, \2)", s)
    s = re.sub(r",\s{2,}a game\b", "", s)
    return re.sub(r"(?<=\S) {2,}(?=\S)", " ", s)


def plain_all(x, key: str = ""):
    """`plain` over every sentence in a report's sections — not over the
    keys that hold names and codes (PLAIN_SKIP)."""
    if isinstance(x, str):
        return x if key in PLAIN_SKIP else plain(x)
    if isinstance(x, list):
        return [plain_all(v, key) for v in x]
    if isinstance(x, dict):
        return {k: (v if k in PLAIN_SKIP else plain_all(v, k)) for k, v in x.items()}
    return x


#: Keys that hold codes, flags or the passes' own marks, never words a reader
#: sees with a name in them.
_NOT_TEXT = frozenset(("type", "kind", "key", "headshot", "verdict", "tone", "status", "names", "marks",
                       "href", "url", "id", "logo", "color", "side", "market", "game", "slug", "rank_of",
                       "rank_skip", "lean", "claims", "claim", "grade", "grades", "graded", "kept", "expect",
                       "sim", "headline", "source", "at", "flag"))


def _texts(x, key: str = "") -> list:
    """Every string a block shows (its items, cells, titles, card words,
    a card's player), for the passes below."""
    if isinstance(x, str):
        return [] if key in _NOT_TEXT else [x]
    if isinstance(x, list):
        return [t for v in x for t in _texts(v, key)]
    if isinstance(x, dict):
        return [t for k, v in x.items() if k not in _NOT_TEXT for t in _texts(v, k)]
    return []


def color_names(c: Ctx, sections: list) -> list:
    """WHO'S WHO, IN COLOUR, THE WHOLE WAY DOWN (Ethan, 2026-11-15: "Make the
    game report less confusing too I liked the names colored it made it
    easier to read"). The colours began on the lines that say who gets the
    ball; now every block that names a player with a read in this game
    carries his tone (NAME_TONE, `names`), so js/report.js colours him the
    same wherever the report says him: green for a breakout candidate or a
    favorable matchup, red for an unfavorable one, plain for a neutral one.
    A player ruled out or doubtful has no read on the page
    (engine/availability), so he is never coloured. Every league's report."""
    tones: dict = {}
    for t in c.teams:
        for name, v in name_tones(c, t, c.reads_for(t)).items():
            tones.setdefault(name, v)
    for sec in sections:
        for b in sec.get("blocks") or []:
            if not isinstance(b, dict):
                continue
            texts = _texts(b)
            said = {n: v for n, v in tones.items() if any(n in x for x in texts)}
            if said:
                b["names"] = said
    return sections


#: How many teams a rank in a report's sentences is out of, where the board
#: carries no scan of its own (the football boards' is ``Ctx.n_teams``): the
#: page colours a rank by its third of the league (js/report.js).
TEXT_RANK_OF = {"mlb": 30, "nba": 30, "wnba": 15, "cbb": 365, "nhl": 32}

#: The injury words, coloured where the injury list says them (`marks`):
#: out and doubtful in red, questionable in amber.
STATUS_TONE = {"out": "down", "doubtful": "down", "questionable": "warn"}


def mark_statuses(sections: list) -> list:
    """The status word on each injury line in its colour (2026-11-15) —
    the lists of the injuries section only, where every "out" is one."""
    import re
    for sec in sections:
        if sec.get("key") != "injuries":
            continue
        for b in sec.get("blocks") or []:
            if not isinstance(b, dict) or b.get("type") != "list":
                continue
            texts = _texts(b)
            marks = {w: t for w, t in STATUS_TONE.items() if any(re.search(rf"\b{w}\b", x) for x in texts)}
            if marks:
                b["marks"] = marks
    return sections


# --- who we think wins -----------------------------------------------------------------------
#: WHO WE THINK WINS (Ethan, 2026-11-16: "I also wanna add in the game report
#: section who we think will win based off the data and match up and our game
#: report and offense and defense and all that"). The call and its chance come
#: from the sharpest number the board holds: the books' moneyline with their
#: cut taken out (`ml_chances`), else the spread on the sport's own win curve
#: (gamebets.spread_win_prob), else our drive-by-drive simulation of the game.
#: Not our team ratings alone: every way the database allows, their
#: disagreements with the NFL close were measured to carry nothing (the
#: rating's moneyline slope against the close is −0.06 ± 0.14, engine/pipeline
#: NFL_MODEL_GAME_RECOMMENDATIONS, docs/NFL_MONEYLINE_ARITHMETIC.md), and
#: baseball's model-alone moneylines measured −12.4%. So a call that followed
#: them against the price would be noise said with confidence. What the
#: report's own data gives is the WHY: each offense against the other defense
#: (the matchup scan's edges), the records, the last few games, the record at
#: home and on the road, who is out. It is said for both sides, and when more
#: of it points at the underdog than the favorite, the report says so: the case
#: for an upset. Every league's report (`finish`).
VERDICT_WORDS = ((0.75, "A clear favorite"), (0.62, "Favored"), (0.55, "A lean"), (0.0, "A coin flip"))
#: The last games read for each side's form, and the fewest that say anything.
VERDICT_FORM_N, VERDICT_FORM_MIN = 5, 3
#: Two records this far apart in winning share count as a point for the better one.
VERDICT_RECORD_GAP = 0.15
#: The most reasons said for the pick, and for the other side.
VERDICT_WHY, VERDICT_CASE = 4, 3
#: A gap between two starters' expected ERAs, two goalies' goals saved above
#: expected, worth saying; a basketball absence that counts (minutes a game).
VERDICT_XERA_GAP, VERDICT_GSAX_GAP, VERDICT_ROTATION_MPG = 0.75, 4.0, 20.0


def win_chances(c: Ctx) -> tuple:
    """({team: chance to win}, where it came from: "market", "spread" or "sim"),
    or ({}, "") when the board holds no number for the game."""
    ml = ml_chances(c)
    if ml:
        return ml, "market"
    sp = _f(c.g.get("spread"))
    if sp is not None and c.sport not in FIXED_LINES:
        try:
            from .gamebets import spread_win_prob
            ph = spread_win_prob(c.sport, sp)
        except Exception:                                    # noqa: BLE001
            ph = None
        if ph is not None:
            return {c.home: ph, c.away: 1.0 - ph}, "spread"
    sim = c.g.get("sim") or {}
    if _f(sim.get("p_home_win")) is not None:
        ph = float(sim["p_home_win"])
        return {c.home: ph, c.away: 1.0 - ph}, "sim"
    return {}, ""


def _recent_form(c: Ctx) -> dict:
    """{team: {"n", "w", "l", "margin"}} over each side's last VERDICT_FORM_N
    games: the league report's form where it has one (basketball's, hockey's),
    else the board's recent results (football's and baseball's)."""
    f = c.meta.get("form") or c.g.get("form")
    if isinstance(f, dict) and any(isinstance(f.get(t), dict) for t in c.teams):
        return {t: f[t] for t in c.teams if isinstance(f.get(t), dict) and f[t].get("n")}
    out = {}
    for t in c.teams:
        games = [x for x in (c.result.get("team_recent") or {}).get(t) or []
                 if isinstance(x, dict) and _f(x.get("scored")) is not None and _f(x.get("allowed")) is not None]
        games = games[:VERDICT_FORM_N]
        if len(games) >= VERDICT_FORM_MIN:
            w = sum(1 for x in games if float(x["scored"]) > float(x["allowed"]))
            l = sum(1 for x in games if float(x["scored"]) < float(x["allowed"]))
            out[t] = {"n": len(games), "w": w, "l": l,
                      "margin": sum(float(x["scored"]) - float(x["allowed"]) for x in games) / len(games)}
    return out


def verdict_evidence(c: Ctx) -> dict:
    """{team: [sentence]}: what in this report points to each side winning,
    the strongest first."""
    out = {t: [] for t in c.teams}
    # Each offense against the other defense: the scan's edges, the widest first. Said with the teams' names, as
    # every other reason in the list is (step AEJ, 24 November 2026: "CHI's run game (9th) against NE's run defense
    # (22nd)" sat over "The Patriots are without Carlton Davis III").
    for e in sorted(_edges(c), key=lambda e: -abs(float(e.get("gap") or 0))):
        gap = float(e.get("gap") or 0)
        who = e.get("off") if gap > 0 else e.get("def")
        if gap and who in out:
            out[who].append(cap(named(c, edge_words(c, e).rsplit(" — edge ", 1)[0])))
    # The records (football's table).
    rec = ((c.result.get("playoff_picture") or {}).get("teams") or {})

    def share(t):
        r = rec.get(t) or {}
        w, l, d = r.get("wins"), r.get("losses"), r.get("ties") or 0
        if w is None or l is None or not (w + l + d):
            return None, ""
        return (w + d / 2) / (w + l + d), f"{int(w)}-{int(l)}" + (f"-{int(d)}" if d else "")
    (sa, ra), (sh, rh) = share(c.away), share(c.home)
    if sa is not None and sh is not None and abs(sa - sh) >= VERDICT_RECORD_GAP:
        best = c.away if sa > sh else c.home
        out[best].append(f"{cap(team_np(c, best))} {team_be(c, best)} {ra if best == c.away else rh}, "
                         f"{team_np(c, c.opp[best])} {rh if best == c.away else ra}")
    # The last few games.
    form = _recent_form(c)
    if len(form) == 2:
        a, h = form[c.away], form[c.home]
        ma, mh = _f(a.get("margin")) or 0.0, _f(h.get("margin")) or 0.0
        if abs(ma - mh) >= 3.0 * (0.25 if c.sport in ("mlb", "nhl") else 1.0):
            best = c.away if ma > mh else c.home
            fb, fo = form[best], form[c.opp[best]]
            mb = _f(fb.get("margin")) or 0.0
            out[best].append(f"{cap(team_np(c, best))} {team_be(c, best, 'have', 'has')} won {int(fb['w'])} of "
                             f"{'their' if _many(c, best) else 'its'} last {int(fb['n'])} "
                             f"({'outscoring' if mb >= 0 else 'outscored by'} teams by {_num(abs(mb))} "
                             f"{c.score_words} a game); {team_np(c, c.opp[best])} {int(fo['w'])} of {int(fo['n'])}")
    # Home and road (the league report's form, where it carries them).
    for t in c.teams:
        f = form.get(t) or {}
        vw, vl = f.get("venue_w"), f.get("venue_l")
        if vw is None or vl is None or (vw + vl) < VERDICT_FORM_MIN:
            continue
        where = "at home" if t == c.home else "on the road"
        if vw / (vw + vl) >= 0.65:
            out[t].append(f"{cap(team_np(c, t))} {team_be(c, t)} {int(vw)}-{int(vl)} {where} this season")
        elif vw / (vw + vl) <= 0.35:
            out[c.opp[t]].append(f"{cap(team_np(c, t))} {team_be(c, t)} {int(vw)}-{int(vl)} {where} this season")
    # THE OTHER LEAGUES' OWN FACTS (engine/leaguereport): baseball's starting
    # pitchers, hockey's goalies, basketball's absences.
    try:
        from . import leaguereport as LR
    except Exception:                                        # noqa: BLE001
        LR = None
    if LR is not None and c.sport == "mlb":
        sp = {t: LR._starter(c, t) for t in c.teams}
        xs = {t: _f(sp[t].get("xera")) for t in c.teams}
        if all(xs[t] is not None for t in c.teams) and abs(xs[c.away] - xs[c.home]) >= VERDICT_XERA_GAP:
            best = min(c.teams, key=lambda t: xs[t])
            other = c.opp[best]
            out[best].append(f"The starters: {sp[best]['name']} ({best}, expected ERA {xs[best]:.2f}) against "
                             f"{sp[other]['name']} ({other}, {xs[other]:.2f})")
    if LR is not None and c.sport == "nhl":
        gs = {t: LR._goalie(c, t) for t in c.teams}
        ga = {t: _f(gs[t].get("starter_gsax")) for t in c.teams}
        if all(gs[t].get("starter") and ga[t] is not None for t in c.teams) and \
                abs(ga[c.away] - ga[c.home]) >= VERDICT_GSAX_GAP:
            best = max(c.teams, key=lambda t: ga[t])
            other = c.opp[best]
            # THE IN NET SECTION'S OWN WORDS (25 November 2026): this said "has
            # saved 4.2 goals more than expected" where every other section
            # said "has stopped 4.2 more goals than expected lately".
            from .nhl.scan import gsax_words
            out[best].append(f"In net: {gs[best]['starter']} ({best}) "
                             f"{gsax_words(ga[best], gs[best].get('starter_gsax_games'))}; "
                             f"{gs[other]['starter']} ({other}) "
                             f"{gsax_words(ga[other], gs[other].get('starter_gsax_games'))}")
    for t in c.teams:
        gone = [x for x in ((c.meta.get("absences") or {}).get(t) or {}).get("out") or []
                if isinstance(x, dict) and x.get("player") and (_f(x.get("mpg")) or 0) >= VERDICT_ROTATION_MPG]
        if gone:
            out[c.opp[t]].append(f"{cap(team_np(c, t))} {team_be(c, t)} without " + _join(
                [f"{x['player']} ({_num(x['mpg'], 0)} minutes" + (f", {_num(x['ppg'])} points" if x.get("ppg") else "")
                 + " a game)" for x in gone[:VERDICT_NAMES_OUT]] + _more_out(len(gone))))
    # Who is out: a starter or featured player ruled out or doubtful counts
    # for the other side, a quarterback first.
    rows = [r for r in c.scan.get("injuries") or [] if isinstance(r, dict) and r.get("team") in out
            and str(r.get("status") or "").upper() in ("OUT", "DOUBTFUL")]
    for t in c.teams:
        mine = sorted((r for r in rows if r.get("team") == t), key=lambda r: str(r.get("position") or "") != "QB")
        if mine:
            # IN THE SHORT VERSION'S WORDS (step AHY, 26 November 2026): this read "The Packers are without Zach Tom
            # (T), out", "without" and "out" both, and "without X (WR), doubtful" for a player who may yet play.
            # It says the positions as the short version does, and a doubtful player as doubtful.
            line = absent_sentence(c, mine[:VERDICT_NAMES_OUT], per_team=VERDICT_NAMES_OUT).rstrip(".")
            more, rest = _more_out(len(mine)), mine[VERDICT_NAMES_OUT:]
            if more:
                doubt = ["DOUBT" in str(r.get("status") or "").upper() for r in rest]
                state = "doubtful" if all(doubt) else "out or doubtful" if any(doubt) else "out"
                line += f", and {more[0]} {'is' if len(rest) == 1 else 'are'} {state}"
            out[c.opp[t]].append(line)
    return out


#: The players a case names as out; the rest are counted (25 November 2026: a
#: case that named three of the Bears' four starters out read as all of them,
#: beside a short version and an injury list that named the fourth).
VERDICT_NAMES_OUT = 3


def _more_out(n: int) -> list:
    """``["one more"]`` and the like for the players past VERDICT_NAMES_OUT, or []."""
    more = int(n) - VERDICT_NAMES_OUT
    if more <= 0:
        return []
    return [f"{_MORE_WORDS.get(more, more)} more"]


_MORE_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}


#: OUR TEAM RATINGS' OWN CHANCE, BESIDE THE CALL (Ethan, 2026-11-16, asked
#: whether to show our own ratings' pick next to the call anyway: "Yes"). It
#: is shown, never followed, and always says why it is unproven, as far as
#: that is measured: the NFL's from docs/NFL_MONEYLINE_ARITHMETIC.md (the
#: ratings' slope against the close, -0.06 +/- 0.14 over 1,181 games),
#: baseball's from its ratings-alone moneylines; every other league says
#: what engine/gamecal has measured of it, or that nothing has been.
VERDICT_RATINGS_WHY = {
    "nfl": "where they've disagreed with the closing line, they've told us nothing the line didn't already",
    "mlb": "bets on them alone against the price lost 12.4%",
}
#: The note under a call that shows the ratings beside it: why the call is
#: the price's is said on the ratings' own line, so the note does not repeat it.
VERDICT_NOTE_RATED = ("The call follows the price. "
                      "The reasons above are this report's own data, for each side.")
#: The note under a call with no price to follow (step AIJ, 27 November 2026): the chance is our simulation's, and
#: until then the note said "the call follows the price" under "(no price was posted)".
VERDICT_NOTE_SIM = ("No price was posted for this game, so the chance to win is our simulation's, not the books'. "
                    "The reasons above are this report's own data, for each side.")


#: What a league's ratings were measured on before any closing line graded
#: them, by the kind the model names (engine/slipgame `ratings`).
RATINGS_FITTED_ON = {
    ("cbb", "adjusted"): ("they were fitted on four seasons of college results (15,945 games) and haven't "
                          "been measured against the price yet"),
}


#: The ratings engine/hoopscal measures against the close, where a league
#: reads more than one kind: a measurement says nothing of the other kind.
MEASURED_KIND = {"cbb": "adjusted"}


def ratings_why(sport: str, kind: str | None = None) -> str:
    """Why our ratings' own chance is unproven in this league, in words.
    ``kind`` is which ratings the chance came from (`Ctx.ratings_kind`)."""
    if sport in VERDICT_RATINGS_WHY:
        return VERDICT_RATINGS_WHY[sport]
    if sport in MEASURED_KIND and kind != MEASURED_KIND[sport]:
        return RATINGS_FITTED_ON.get((sport, kind), "they haven't been measured against the price yet")
    try:
        from .gamecal import MIN_N, measured, measured_so_far
        e = measured(sport, "moneyline")
        if e is None:
            return held_why(sport, kind, measured_so_far(sport, "moneyline"), MIN_N)
        shrink, n = float(e["shrink"]), int(e["n"])
    except Exception:                                        # noqa: BLE001
        return RATINGS_FITTED_ON.get((sport, kind), "they haven't been measured against the price yet")
    if shrink <= 0.02:
        return f"over {n:,} graded games, their disagreements with the closing line told us nothing the line didn't"
    return f"{shrink:.0%} of a disagreement with the closing line has held up, over {n:,} graded games"


def held_why(sport: str, kind: str | None, so_far: dict | None, min_n: int) -> str:
    """A measurement against the closing line that has not earned adoption (step AEZ, 25 November 2026), said as
    far as it goes. College basketball's and the NBA's ratings were first graded against their closes that night
    (engine/hoopscal): 151 games each, where the report still said they "haven't been measured". A measured
    fraction is named only where it clears twice its own error; else it has not shown it carries anything."""
    if not so_far:
        return RATINGS_FITTED_ON.get((sport, kind), "they haven't been measured against the price yet")
    n, slope, se = int(so_far["n"]), float(so_far["slope"]), float(so_far["se"])
    settle = "too few to settle it" if n < min_n else "not yet tight enough to settle it"
    if slope - 2.0 * se > 0:
        return (f"about {slope:.0%} of a disagreement with the closing line has held up over {n:,} graded games "
                f"so far, {settle}")
    return (f"over {n:,} graded games so far, {settle}, their disagreements with the closing line haven't shown "
            "they carry anything")


def ratings_chance(c: Ctx) -> float | None:
    """The home side's chance by our team ratings alone, or None where they
    cannot be read: the slip checker's model (engine/slipgame.model), each
    league's ratings, baseball's with tonight's starters and hockey's
    expected goals. A build that already knows it puts it in the game's
    meta ({"ratings": {"p_home": ...}}); else the build's connection reads it."""
    known = c.meta.get("ratings")
    p = _f(known.get("p_home")) if isinstance(known, dict) else None
    if p is None and getattr(c, "conn", None) is not None:
        try:
            from . import slipgame
            g = {"neutral": is_neutral(c)}
            if c.sport == "mlb":
                from . import leaguereport as LR
                g["pitchers"] = {("home" if t == c.home else "away"): LR._starter(c, t) for t in c.teams}
            m = slipgame.model(c.conn, c.sport, c.home, c.away, g,
                               today=str(c.g.get("date") or "")[:10] or None)
            p = _f(m.get("p_home")) if isinstance(m, dict) else None
            c.ratings_kind = m.get("ratings") if isinstance(m, dict) and p is not None else None
        except Exception:                                    # noqa: BLE001
            p = None
    return p if p is not None and 0.0 < p < 1.0 else None


def sec_verdict(c: Ctx) -> dict | None:
    """Who we think wins (see VERDICT_WORDS): the call, the numbers behind it,
    and the report's case for each side."""
    ch, src = win_chances(c)
    if not ch:
        return None
    fav = max(ch, key=ch.get)
    dog, p = c.opp[fav], float(ch[fav])
    word = next(w for bar, w in VERDICT_WORDS if p >= bar)
    blocks: list = [{"type": "winner", "team": fav, "other": dog, "name": c.name(fav), "other_name": c.name(dog),
                     "chance": round(p, 3), "word": word, "source": src}]
    # WHAT A FINISHED GAME CHECKS THE NUMBERS BY (engine/reportfacts): the
    # lines as the report read them, and the simulation's own call.
    sp_now, tot_now = _f(c.g.get("spread")), _f(c.g.get("total"))
    if sp_now is not None or tot_now is not None:
        blocks[0]["expect"] = {k: v for k, v in (
            ("spread", sp_now), ("total", tot_now),
            ("fixed", 1 if c.sport in FIXED_LINES else None)) if v is not None}
    nums = []
    where = {"market": "the books' moneyline with their cut taken out — the sharpest number on the board",
             "spread": "the spread, on the league's own win curve (no moneyline was posted)",
             "sim": "our simulation of the game (no price was posted)"}[src]
    nums.append(f"{cap(team_np(c, fav))} to win, {a_pct(p)} chance by {where}")
    rp_home = ratings_chance(c)
    if rp_home is not None:
        rfav = c.home if rp_home >= 0.5 else c.away
        rp = rp_home if rfav == c.home else 1.0 - rp_home
        even = round(rp, 2) <= 0.5
        blocks[0]["ratings"] = {"team": rfav, "name": c.name(rfav), "chance": round(rp, 3),
                                "same": even or rfav == fav, "even": even}
        said = ("an even game" if even else f"{team_np(c, rfav)} {_pct(rp)}"
                + ("" if rfav == fav else ", the other side from the price"))
        from .lastgame import short as _rest_short
        may = [c.name(t) for t in c.teams if _rest_short((c.result.get("last_game") or {}).get(t) or {"chance": 0.0}, "x")]
        nums.append(f"Our team ratings alone: {said}. "
                    + (f"They count on the {_join(may)}' starters, who may be rested. " if may else "")
                    + f"Unproven: {ratings_why(c.sport, c.ratings_kind)}")
    sim = c.g.get("sim") or {}
    if _f(sim.get("p_home_win")) is not None:
        ph_sim = float(sim["p_home_win"])
        sim_fav = c.home if ph_sim >= 0.5 else c.away
        blocks[0]["sim"] = {k: v for k, v in (
            ("team", sim_fav), ("chance", round(ph_sim if sim_fav == c.home else 1.0 - ph_sim, 3)),
            ("hist", [round(float(x), 4) for x in sim.get("margin_hist") or []
                      if _f(x) is not None] if len(sim.get("margin_hist") or []) == len(SIM_BUCKETS) else None))
            if v is not None}
    if src != "sim" and _f(sim.get("p_home_win")) is not None:
        ps = float(sim["p_home_win"]) if fav == c.home else 1.0 - float(sim["p_home_win"])
        times = f" {int(sim['trials']):,} times" if sim.get("trials") else ""
        nums.append(f"Our simulation of the game, {sim_how(sim)}{',' if times else ''}{times}: "
                    f"{team_np(c, fav)} {_pct(ps)}")
    cr = c.g.get("crowd") or {}
    venues = [(v, cr.get(k)) for v, k in (("Kalshi", "kalshi"), ("Polymarket", "polymarket")) if _f(cr.get(k)) is not None]
    if venues:
        nums.append("Prediction markets: " + _join(
            f"{v} {_pct(float(x) if fav == c.home else 1.0 - float(x))}" for v, x in venues))
    pts = implied_points(c)
    if pts:
        nums.append(f"The lines expect about {c.name(fav)} {_num(pts[fav])}, {c.name(dog)} {_num(pts[dog])}")
    blocks.append(_list(nums))
    ev = verdict_evidence(c)
    why, case = ev[fav][:VERDICT_WHY], ev[dog][:VERDICT_CASE]
    if why:
        blocks += [_h(f"Why {team_np(c, fav)}"), _list(why)]
    if case:
        blocks += [_h(f"The case for {team_np(c, dog)}"), _list(case)]
    # What the call follows (step AIJ): the price, or with none posted, our simulation's number.
    past = "our simulation's number" if src == "sim" else "the price"
    if len(ev[dog]) > len(ev[fav]):
        blocks.append(_p(f"More of this report points to {team_np(c, dog)} than to {team_np(c, fav)} "
                         f"({len(ev[dog])} reasons to {len(ev[fav])}): the case for an upset, against {past}"))
    elif not why and not case:
        blocks.append(_p(f"Nothing in the matchup, the records or the injury report tilts this one past {past}"))
    note = (VERDICT_NOTE_SIM if src == "sim" else VERDICT_NOTE_RATED if "ratings" in blocks[0]
            else VERDICT_NOTE.get(c.sport, VERDICT_NOTE[""]))
    # A NOTE ENDS AS A SENTENCE (step AHY): the short one read "... so the call follows the price" with no stop.
    blocks.append({"type": "note", "text": note if (why or case) else _sentence(note.split(". The reasons above")[0])})
    return _section("verdict", "Who we think wins", blocks)


#: Why the chance is the price's, said only as far as it is measured. IN PLAIN WORDS (step AHY, 26 November 2026):
#: these read "The chance is the price's, not our team ratings': ... the disagreement has carried nothing", and
#: ended without a stop.
VERDICT_NOTE = {
    "nfl": ("The chance to win comes from the betting price, not from our team ratings: where our NFL ratings "
            "disagree with the closing line, they have told us nothing the line didn't already (measured on every "
            "season we hold), so the call follows the price. The reasons above are this report's own data, for "
            "each side."),
    "mlb": ("The chance to win comes from the betting price, not from our team ratings: bets on our baseball "
            "ratings alone against the price lost 12.4%, so the call follows the price. The reasons above are this "
            "report's own data, for each side."),
    # Not "the sharpest number on the board" again (step AIJ): the line above the note says so already.
    "": ("The chance to win comes from the betting price, not from a number of ours. The reasons above are this "
         "report's own data, for each side."),
}


def _posted_before(result: dict, sport: str, out) -> None:
    """Each game's tickets as the last build posted them, for this build's
    reports to post again while each still holds (engine/gameparlays
    `posted_from`, ZQ): read from the file engine/reportkeep wrote at the end
    of the last report stage, before `keep_started` writes this build's. With
    no ``out`` none are read; never raises."""
    if not out:
        return
    try:
        from . import gameparlays, reportkeep
        from .gate import _full_dir_for
        result[gameparlays.POSTED_KEY] = gameparlays.posted_from(reportkeep.path_for(sport, _full_dir_for(out)))
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the parlays posted last build not read ({exc})")
    # …and each game's picks as it posted them (step ABQ), from the same file.
    try:
        from . import reportkeep
        from .gate import _full_dir_for
        result[PICKS_POSTED_KEY] = posted_picks_from(reportkeep.path_for(sport, _full_dir_for(out)))
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the picks posted last build not read ({exc})")


def _report_only(result: dict) -> None:
    """engine/gameparlays.report_only, never raising past the reports; then the post time (step ABD,
    `gameparlays.post_late`): a game still more than its lead from its start posts no parlay yet, before
    `keep_started` keeps what each game posted."""
    try:
        from . import gameparlays
        gameparlays.report_only(result)
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the parlays of games without a report not cleared ({exc})")
    try:
        from . import gameparlays
        gameparlays.post_late(result)
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the parlays' post time not read ({exc})")


def _sgpx(result: dict, reports: list, sport: str, out, now=None) -> None:
    """engine/sgpx.attach, then each report of a game in a slot with SGPX tickets gets its "SGPX parlays"
    section, after the game's own parlays. Never raises past the reports."""
    try:
        from . import sgpx
        line = sgpx.attach(result, sport, out, now=now)
        if line:
            print(f"  {line}")
        for r in reports:
            secs = [s for s in r.get("sections") or [] if not (isinstance(s, dict) and s.get("key") == sgpx.KEY)]
            sec = sgpx.section(sgpx.for_game(result, f"{r.get('away')}@{r.get('home')}"))
            if sec:
                at = next((i + 1 for i, s in enumerate(secs) if isinstance(s, dict) and s.get("key") == "parlays"),
                          len(secs))
                secs.insert(at, sec)
            r["sections"] = secs
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the SGPX parlays not added to the reports ({type(exc).__name__}: {exc})")


def deep_seat_keys(rows, picks) -> set:
    """The picks (engine/gameparlays._pick_key) only a deeper card's seats past CARD_MAX gave the report: ``rows``
    are the card's (`_card_rows`, best first), ``picks`` the report's bets (reportbets.bets_of, with ``sources``).
    A pick the report also shows as a read, a breakout or a fade is the report's whatever its seat, and is left
    out. Their tickets read apart on the record (gameparlays.mark_deep). Never raises."""
    try:
        from .gameparlays import _pick_key
        only_card = {_pick_key(b) for b in picks or []
                     if isinstance(b, dict) and list(b.get("sources") or []) == ["card"]}
        deeper = [r for r in list(rows or [])[CARD_MAX:] if isinstance(r, dict)]
        return {k for k in (_pick_key(r) for r in deeper) if k in only_card}
    except Exception:                                        # noqa: BLE001
        return set()


def _parlays_from_picks(c: Ctx, built: dict) -> None:
    """The game's three-leg tickets rebuilt from the picks this report shows
    (engine/gameparlays.from_report): its card's, read here the way the card
    will show them, and every pick the sections written so far carry. Never
    raises: a report whose picks cannot be read keeps the board's tickets
    until `gameparlays.report_only` clears them."""
    try:
        from . import gameparlays, reportbets
        written = [s for s in built.values() if s]
        try:
            card = sec_card(c, {k: v for k, v in built.items() if v})
        except Exception:                                    # noqa: BLE001
            card = None
        rows = _card_rows(c)
        picks = reportbets.bets_of(([card] if card else []) + written, reportbets.pool(rows, c.reads))
        x = gameparlays.from_report(c.result, c.sport, c.g, picks, deep=deep_seat_keys(rows, picks))
        # …and as the board will post them, before this report writes them (step ABH): the tickets the game
        # posted stand (the lock), and a game still before its post time says when they post.
        gameparlays.as_posted(c.result, c.sport, x)
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the parlays not built from the report's picks for {c.away}@{c.home} ({exc})")
        # Kept on the game's entry (the private board), so the heartbeat can say a
        # game was short because its rebuild failed, not for want of props.
        try:
            from . import gameparlays
            x = gameparlays.for_game(c.result, c.home, c.away)
            if isinstance(x, dict):
                x["rebuild_error"] = f"{type(exc).__name__}: {exc}"[:200]
        except Exception:                                    # noqa: BLE001
            pass


#: A FOLDED SECTION'S ANSWER, SAID BESIDE ITS TITLE (20 November 2026; Ethan:
#: "go through the game report page and make any additions ... anything that
#: would help"). The report reads with our picks and the short version open
#: and every other section folded to its title (js/report.js OPEN_SECTIONS):
#: the titles are its contents. A title says what a section is about, not what
#: it found, so "Who we think wins" kept its answer a tap away. Where a
#: section's finding fits in a few words the title now carries it ("Who we
#: think wins · Lions 60%", "The market · DET by 3 at home, total 52.5",
#: "Injuries and availability · 2 listed, 1 out"), read off the section's own
#: blocks: every league's report says them (`finish`), and a hint cannot
#: disagree with the section under it. The page hides it once the fold is open.
#: What the tables were measured on, said under the grid.
KIND_FROM = {"nfl": "Measured on ten NFL seasons, then checked on 7,183 of this season's own picks",
             "cfb": "Measured on ten seasons of NFL games: college football's own are not measured yet",
             "nba": "Measured on five NBA seasons, then checked on 12,442 of this season's own picks",
             "cbb": "Measured on the 1,398 college games played so far this season",
             "nhl": "Measured on three NHL seasons, then checked on 8,295 of this season's own picks"}


def sec_kinds(c: Ctx, sections: list) -> dict | None:
    """HOW EACH PICK HOLDS UP (29 December 2026, engine/scriptodds; the owner's own research on NYG at DET, whose legs
    each said what kills them: "use this example as a way to learn and build and grow and do better for our game
    reports"). Each of the report's picks as posted, then each of its parlays: how often it lands if the favorite wins
    big, by a little or not at all, and in a low-scoring and a high-scoring game, and which of those the whole card hangs
    on. Every league with a table. None before its picks have posted, so it names none early."""
    from . import scriptodds as K
    if not K.on():
        return None
    sh = K.shares(c.sport, c.g)
    card = next((s for s in sections if s.get("key") == "card"), None)
    if not sh or not card:
        return None
    from .valuepick import GROUP
    roles, cols, rows = K.minutes_of(c.result), K.columns(c.sport, sh), []
    for b in card.get("blocks") or []:
        # The report's own picks: a value pick beside them is a bet of the Edge book's, on its own and no parlay's leg.
        if not isinstance(b, dict) or b.get("type") != "picks" or b.get("group") == GROUP:
            continue
        for it in b.get("items") or []:
            bet = it.get("bet") if isinstance(it, dict) else None
            if not isinstance(bet, dict) or bet.get("game") or it.get("read_only") or _f(it.get("chance")) is None:
                continue
            got = K.pick(c.sport, K.with_role(bet, roles), it["chance"], sh)
            if got:
                rows.append((str(it.get("pick") or ""), float(it["chance"]), K.cells(got)))
    if not rows:
        return None
    n, usual = len(rows), [i for i, x in enumerate(cols) if x["share"] >= K.RARE] or list(range(len(cols)))

    def ends(cells: list) -> tuple:
        """The kinds of game it does worst and best in, by their columns."""
        return min(usual, key=lambda i: cells[i]), max(usual, key=lambda i: cells[i])

    def then(i: int) -> str:
        """"in a low-scoring game", "with DET winning by 15 or more"."""
        w = cols[i]["words"]
        return f"in {w}" if w.startswith("a ") else f"with {w}"

    def swing(cells: list) -> str:
        lo, hi = ends(cells)
        return f"{_pct(cells[hi])} {then(hi)}, {_pct(cells[lo])} {then(lo)}"
    # WHAT THEY SHARE FIRST: the one kind of game that takes something off most of the card. Our three picks on NYG at
    # DET all wanted points, on four tickets of five, and the report never said so (17-10, all of them lost).
    lines, hint = [], "no one danger"
    if n > 1:
        hurt = {i: [r for r in rows if K.falls(r[2][i], r[1])] for i in usual}
        # The kind that hurts the most of them; between two that hurt as many, the one that costs more over a season.
        worst = max(usual, key=lambda i: (len(hurt[i]), cols[i]["share"] * sum(r[1] - r[2][i] for r in hurt[i])))
        k = len(hurt[worst])
        if k > 1 and k * 2 > n:
            off = sum(r[1] - r[2][worst] for r in hurt[worst]) / k
            hint = f"the danger: {cols[worst]['words']}"
            lines.append(f"The danger: {cols[worst]['words']}. {'Both' if k == n == 2 else f'All {k}' if k == n else f'{k} of the {n}'} "
                         f"picks land less often then, by about {max(1, round(100 * off))} in 100, and it happens about "
                         f"{_pct(cols[worst]['share'])} of the time")
        else:
            lines.append("No one danger: what hurts one pick here leaves most of the others alone")
        calm = min(rows, key=lambda r: r[1] - min(r[2][i] for i in usual))
        lines.append(f"Holds up best: {calm[0]}, never under {_pct(min(calm[2][i] for i in usual))} in any of them")
        wild = max(rows, key=lambda r: max(r[2][i] for i in usual) - min(r[2][i] for i in usual))
        if wild is not calm:
            lines.append(f"Swings the most: {wild[0]}, {swing(wild[2])}")
    else:
        lines.append(f"{rows[0][0]}: {swing(rows[0][2])}")
        hint = f"worst {then(ends(rows[0][2])[0])}" if K.falls(min(rows[0][2][i] for i in usual), rows[0][1]) else ""
    m, total = len(sh["margin"]), _f(c.g.get("total"))
    cut = K.TOTAL_CUT.get(c.sport)
    heat = {"groups": [[sh["fav"], m // 2], [sh["dog"], m // 2], [cols[m]["group"], len(cols) - m]],
            "sub": [x["short"] for x in cols], "often": [round(x["share"], 3) for x in cols],
            "fav": sh["fav"], "dog": sh["dog"],
            # Where the kinds part, so a finished game's page can mark the one it was (js/report.js heatWas).
            "cuts": list(K.MARGIN_CUTS[c.sport]),
            "low": K.GOALS_LOW if cut is None else total - cut if total is not None else None,
            "high": K.GOALS_HIGH if cut is None else total + cut if total is not None else None}
    heads = [f"{x['group']} {x['short']}" if i < m or cut is None else f"{x['short']}-scoring" for i, x in enumerate(cols)]

    def grid(title: str, first: str, rs: list, **more) -> dict:
        """A table with ``heat``: the page draws it as a coloured grid (js/report.js heatHTML), and the copied text says
        ``said``, a line a row, in place of ten columns."""
        return {"type": "table", "sport": c.sport, "title": title, "head": [first, "Our chance"] + heads,
                "rows": [[name, _pct(p)] + [_pct(v) for v in cells] for name, p, cells in rs],
                "heat": dict(heat, tone=[[K.tone(v, p) for v in cells] for _name, p, cells in rs],
                             said=[f"{name}, {_pct(p)}: {swing(cells)}" for name, p, cells in rs]), **more}
    note = ". ".join(x for x in (
        "How often each lands in each kind of game, and under each heading how often that game happens here",
        f"Low-scoring is {cut} points or more under the total, high-scoring {cut} or more over" if cut else "",
        KIND_FROM.get(c.sport)) if x) + "."
    blocks = [_list(lines), grid("", "Pick", rows, note=note)]
    parlays = [(str(t.get("title") or ""), float(t.get("joint") or 0), t["kinds"])
               for s in sections if s.get("key") == "parlays" for b in s.get("blocks") or []
               if isinstance(b, dict) and b.get("type") == "parlays"
               for t in b.get("items") or [] if isinstance(t, dict) and len(t.get("kinds") or []) == len(cols)]
    if parlays:
        blocks.append(grid("Each parlay, the same way", "Parlay", parlays, fold=True))
    return dict(_section("kinds", "How each pick holds up", blocks), **({"hint": hint} if hint else {}))


def with_kinds(c: Ctx, sections: list) -> list:
    """The report's sections with `sec_kinds` after who we think wins (or the card), finished as the others are. Never
    raises: a report it cannot read stands without one."""
    try:
        got = sec_kinds(c, sections)
        if not got:
            return sections
        got = plain_all([got])
        color_names(c, got)
        at = max((i for i, s in enumerate(sections) if s.get("key") in ("card", "verdict")), default=-1) + 1
        return sections[:at] + got + sections[at:]
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ how its picks hold up not written for {getattr(c, 'away', '')}@{getattr(c, 'home', '')} "
              f"({type(exc).__name__}: {exc})")
        return sections


def section_hint(c: Ctx, s: dict) -> str:
    key, blocks = s.get("key"), [b for b in s.get("blocks") or [] if isinstance(b, dict)]
    if key == "verdict":
        w = next((b for b in blocks if b.get("type") == "winner"), None)
        # Rounded the page's way (Math.round), so the title and the bar under it say one number.
        return f"{w.get('name') or w.get('team')} {int(100 * float(w.get('chance') or 0) + 0.5)}%" if w else ""
    if key == "market":
        return line_words(c)
    if key == "rankings":
        # The chart's own edges, counted a club: "GB 3 edges, DET 3".
        won = [r.get("edge") for b in blocks if b.get("type") == "matchbars"
               for sd in b.get("sides") or [] for r in sd.get("rows") or [] if r.get("edge")]
        by = sorted(((won.count(t), t) for t in dict.fromkeys(won)), key=lambda x: -x[0])
        return ", ".join(f"{t} {_plural(n, 'edge')}" if i == 0 else f"{t} {n}" for i, (n, t) in enumerate(by))
    if key == "injuries":
        listed = [cl for b in blocks for cl in b.get("claims") or [] if isinstance(cl, dict) and cl.get("kind") == "injury"]
        out = sum(1 for cl in listed if cl.get("status") == "out")
        if not listed:
            return ""
        return f"{out} out" if out == len(listed) else f"{len(listed)} listed" + (f", {out} out" if out else "")
    if key == "parlays":
        n = sum(len(b.get("items") or []) for b in blocks if b.get("type") == "parlays")
        return _plural(n, "ticket") if n else ""
    if key == "watch":
        from .breakouts import CANDIDATES_HEAD, FADES_HEAD, SPOTS_HEAD
        said = {CANDIDATES_HEAD: "breakout", SPOTS_HEAD: "good spot", FADES_HEAD: "fade"}
        return ", ".join(_plural(len(b.get("items") or []), said[h["text"]]) for h, b in zip(blocks, blocks[1:])
                         if h.get("type") == "h" and h.get("text") in said and b.get("type") == "verdicts" and b.get("items"))
    if key == "passrun":
        # Our read of each side's pass rate, else its rate: "DEN throws about 59%, PIT about 64%".
        teams = (c.scan.get("passrun") or {}).get("teams") or {}
        bits = []
        for t in c.teams:
            row = teams.get(t) or {}
            r = passrun_read(c, t, row)
            v = (r or {}).get("expect") if r else row.get("rate")
            if _f(v) is not None:
                bits.append(f"{t} {'throws ' if not bits else ''}{'about ' if r else ''}{_pct(v)}")
        return ", ".join(bits)
    if key == "weather":
        w = c.g.get("weather") or {}
        return "Indoors" if _indoors(c.g) else ", ".join(_air_words(w, where=False)) if w.get("forecast") else ""
    return ""


#: ONE VERDICT A PLAYER (7 December 2026; Ethan: "We have a lot of data in the game reports that'll say one person
#: will do good, and then somewhere else will say it'll do bad, or the top picks for the game will be different").
#: A report spoke for a player from two places: its matchup read (the defense's number against his position, his
#: role, his form: "Breakout candidate", "Fade") and its picks, the board's numbers (its card holds the board's best
#: pick a player, the one Most Likely board). Step ACZ settled a read whose only pick from us went the other way; a
#: read that ALSO carried a pick on its own side (its matchup pick, or a Most Likely pick on another of his markets)
#: stayed a breakout candidate beside a card taking his under, and the parlays, built from every pick the report
#: shows, could take both. Now the card's pick is the report's verdict on him: a read leaning against it is mixed
#: (neutral, its reason and the card's pick said side by side, gamereport.mixed_line), loses the picks on its own side
#: so no ticket and no list can take them, and leaves the breakout and fade lists and the big-day line. With no card
#: pick on him, a read whose Most Likely pick the other way is at least as likely as its own side's follows that one.
#: Every league (each one's report is written through `finish`). Switch: QB_ONE_VERDICT=off.
ONE_VERDICT_KEYS = ("player", "team", "market", "market_label", "side", "line", "odds", "book", "model_prob")


def one_verdict_on() -> bool:
    import os as _os
    return _os.environ.get("QB_ONE_VERDICT", "on").strip().lower() not in ("off", "0", "no", "false")


def one_verdict(c: Ctx) -> int:
    """Settle every read against the report's own pick on the same player (ONE VERDICT A PLAYER). Returns the reads
    settled. Never raises: on a fault the reads stand as they were."""
    if not one_verdict_on():
        return 0
    try:
        from .gameresults import norm
        from .matchpicks import LEAN_SIDE
        card: dict = {}
        for r in _card_rows(c):
            if game_side(r) is not None or not r.get("player"):
                continue
            side = _card_side(r).lower()
            if side in ("over", "under"):
                card.setdefault((norm(r.get("player")), str(r.get("team") or "")), r)
        n = 0
        for x in getattr(c, "reads", None) or []:
            side = LEAN_SIDE.get(x.get("read"))
            if not side or x.get("mixed"):
                continue
            theirs = card.get((norm(x.get("player")), str(x.get("team") or "")))
            if theirs is not None and _card_side(theirs).lower() == side:
                continue
            if theirs is None:
                # No card pick on him: our Most Likely pick the other way, when it is at least as likely as the pick
                # on the read's own side (with none on its side, step ACZ settled it already).
                other, mine = x.get("pick_other_side"), x.get("pick") or x.get("matchup_pick")
                if not isinstance(other, dict) or not isinstance(mine, dict) \
                        or (_f(other.get("model_prob")) or 0.0) < (_f(mine.get("model_prob")) or 0.0):
                    continue
                theirs = other
            lead = [str(t) for t in (x.get("pro") if side == "over" else x.get("con")) or [] if t]
            x["mixed"] = lead[0] if lead else f"the matchup read leans the {side}"
            x["mixed_pick"] = {k: theirs.get(k) for k in ONE_VERDICT_KEYS if theirs.get(k) is not None}
            x["mixed_was"] = x.get("read")
            x["read"], x["label"] = "neutral", "Neutral"
            x.pop("spot", None)
            x["drivers"] = []
            # The picks on the read's own side go with it: no list, no card line and no ticket can take them now.
            x.pop("pick", None)
            x.pop("matchup_pick", None)
            n += 1
        return n
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ one verdict a player not settled for {getattr(c, 'away', '')}@{getattr(c, 'home', '')} ({exc})")
        return 0


#: ONE ORDER FOR EVERY LEAGUE'S REPORT (7 December 2026; Ethan: "the game report pages ... look different between
#: sports, so we need to fix that"). Each league's sections are still written in its own order (a later one may read
#: what an earlier one found) and shown in the NFL's, the report he calls dialed in: the facts, the last meeting, the
#: line, how the teams rank and play (basketball's tape and who carries each side, hockey's tape, goalies and lines,
#: baseball's pitching), who is out, the matchups, how the game could go, the players to watch, the parlays, the
#: weather, then what to check before the start. A section the order does not name keeps its place after these.
REPORT_ORDER = ("swing", "facts", "meetings", "market", "rankings", "tape", "pitching", "identity", "carry", "goalies",
                "lines", "passrun", "injuries", "absences", "matchups", "defense", "angles", "trenches", "redzone",
                "context", "script", "scripts", "watch", "scorers", "doubles", "parlays", "weather", "before")


def report_order(built: dict) -> dict:
    """``built`` (section key: section) in REPORT_ORDER, the unnamed after in their own order."""
    rank = {k: i for i, k in enumerate(REPORT_ORDER)}
    return {k: built[k] for k in sorted(built, key=lambda k: rank.get(k, len(REPORT_ORDER)))}


def finish(c: Ctx, sections_fns, short_fn) -> dict:
    """The report: every section that has something to say, the short
    version written last from what they found and put first, what changed
    under it. Shared by every league's report (engine/leaguereport).

    THE PARLAYS LAST, FROM THE PICKS (GPLEGS1, engine/gameparlays.from_report):
    every other section is written first, so the report's own picks are known
    (its card, its reads, its breakout candidates and fades), and the game's
    three-leg tickets are built from those picks alone before the parlays
    section, the card's parlay line and the short version say them.

    ONE VERDICT A PLAYER first (`one_verdict`): every read agrees with the
    report's own pick on its player before any section says him."""
    one_verdict(c)
    built = {}
    for fn in sections_fns:
        if fn is sec_parlays:
            built["parlays"] = None                      # its place, written below
            continue
        s = fn(c)
        if s:
            built[s["key"]] = s
    if "parlays" in built:
        _parlays_from_picks(c, built)
        built["parlays"] = sec_parlays(c)
        built = {k: v for k, v in built.items() if v}
    built = report_order(built)
    short = short_fn(c, built)
    moved = sec_changes(c)
    # The watch's news and injury moves, under what changed (sec_news).
    try:
        latest = sec_news(c)
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the news not read for {c.away}@{c.home} ({exc})")
        latest = None
    # The research's answer first (sec_card), then the short version.
    try:
        card = sec_card(c, built, legs=True)
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the card not built for {c.away}@{c.home} ({exc})")
        card = None
    # WHO WE THINK WINS, right under our picks (which lead, the research's
    # answer first), in every league's report (`sec_verdict`).
    try:
        verdict = sec_verdict(c)
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ who wins not built for {c.away}@{c.home} ({exc})")
        verdict = None
    sections = plain_all([x for x in (card, verdict, short, moved, latest) if x] + list(built.values()))
    words = _words(sections)
    for sec in sections:
        hint = section_hint(c, sec)
        if hint:
            sec["hint"] = hint
    color_names(c, sections)
    mark_statuses(sections)
    # ITS PICKS POST WITH ITS PARLAYS, THEN NEVER CHANGE (`picks_timeline`, step ABQ): before the post time
    # nothing in the report is a pick; after it, the picks it posted stand as posted.
    sections = picks_timeline(c, sections)
    # …and how each of them holds up in each kind of game, once they have posted (`sec_kinds`).
    sections = with_kinds(c, sections)
    # EVERY BET THE REPORT SHOWS (engine/reportbets), matched to the board
    # row it came from, for the board's Report Picks list and the record's
    # report book; lifted off the report by the attach step.
    try:
        from . import reportbets
        # The picks are the tickets' legs (PICKS_ARE_LEGS): only a legs card's are the report's bets then (a
        # card posted before keeps the picks it posted with, its reads' among them).
        legs_card = next((x for x in sections if x.get("key") == "card" and x.get("legs")), None)
        # (The card's value picks are no report bet: reportbets.NOT_BETS.)
        bets = reportbets.bets_of(sections if legs_card is None else [legs_card],
                                  reportbets.pool(_card_rows(c) + ((_leg_rows(c) or []) if legs_card else []),
                                                  c.reads))
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the report's bets not listed for {c.away}@{c.home} ({exc})")
        bets = []
    g = c.g
    return {"game": f"{c.away}@{c.home}", "away": c.away, "home": c.home, "sport": c.sport,
            **({"_bets": bets} if bets else {}),
            **({BOTH_NOTE: dict(c._both_counts)} if getattr(c, "_both_counts", None) else {}),
            "date": g.get("date") or "", "kickoff": g.get("kickoff") or "",
            "title": f"{c.name(c.away)} at {c.name(c.home)}",
            # What Share says beside the link: the kickoff and the line —
            # public facts only (js/report.js teaser).
            "when": kickoff_words(g.get("date") or "", g.get("kickoff") or ""),
            "line": line_words(c),
            "built_at": c.result.get("built_at") or "",
            # The watch's look this report read (sec_news): the page's card shows what came after it.
            "watch_at": (_watch_doc() or {}).get("generated_at") or "",
            "words": words, "minutes": max(1, round(words / WORDS_A_MINUTE)),
            # The league's size, for the page to colour a rank in a sentence
            # ("the Patriots' big plays (3rd in the league)") by its third.
            "rank_of": TEXT_RANK_OF.get(c.sport) or c.n_teams,
            # NO FEATURED BADGE (15 December 2026; the owner: "we don't need to have the featured badge so every
            # single sport and every single game for the game reports is getting the featured treatment. Since the
            # featured treatment ... is just going to be the normal treatment for all game reports"). A featured
            # game's report said so at its top from 19 November (FEATURED1); every game's card goes as deep since
            # 1bcc9762 (card_deep_on), so none does. Their own record stays (engine/featured.record).
            "sections": sections}


def ideas_for(data: dict | None, home: str, away: str) -> dict:
    """The ideas file's per-game views the report reads (IDEAS), each
    role row marked with whether its detector has held out."""
    out: dict = {}
    secs = (data or {}).get("sections") or {}
    try:
        from .ideas import _section_fns
    except Exception:                                        # noqa: BLE001
        return out
    for name in IDEAS:
        sec = secs.get(name)
        if not sec:
            continue
        try:
            fn = _section_fns(name)[2]
            v = fn(sec, home, away) if fn else None
        except Exception:                                    # noqa: BLE001
            v = None
        if v:
            out[name] = v
    for x in (out.get("role") or {}).get("rows") or []:
        rd = (((secs.get("role") or {}).get("players") or {}).get(x.get("player")) or {}).get("reads") or {}
        x["holds"] = bool(((rd.get(x.get("share")) or {}).get("verdict") or {}).get("holds"))
    return out


def report_players(result: dict) -> dict:
    """{player: team} for every read on the board — whose form is read."""
    out: dict = {}
    for rd in (result.get("scan_reads") or {}).values():
        for r in (rd or {}).get("players") or []:
            if isinstance(r, dict) and r.get("player") and r.get("team"):
                out.setdefault(r["player"], r["team"])
    return out


def college_names(result: dict) -> dict:
    """{key: the school's short name} off the college board's own team
    table (cfb_build's ``teams``: ESPN's shortDisplayName as ``nick``)."""
    out = {}
    for abbr, meta in ((result or {}).get("teams") or {}).items():
        if isinstance(meta, dict):
            out[abbr] = meta.get("nick") or meta.get("name") or abbr
    return out


def _lift_bets(result: dict) -> str:
    """Every report's bets onto the board (engine/reportbets.attach), as the
    tail of the build log's line: "; 41 report bets". Never raises: a board
    without the list still has its reports."""
    try:
        from . import reportbets
        n = reportbets.attach(result)
    except Exception as exc:                                 # noqa: BLE001
        for r in result.get(KEY) or []:
            if isinstance(r, dict):
                r.pop("_bets", None)
        return f"; ⚠️ report bets not listed ({type(exc).__name__}: {exc})"
    return f"; {n} report bet{'' if n == 1 else 's'}" if n else ""


def attach(result: dict, *, allowed: dict | None = None, season: int | None = None,
           conn=None, ideas: dict | None = None, sport: str = "nfl", meta: dict | None = None,
           out=None, at: str | None = None) -> str:
    """``result["game_reports"]``: one report for every game on the board.
    ``conn`` reads the game logs and, for college, the meetings (the
    history database when none is given); ``ideas`` is this build's ideas
    file (engine/ideas.LAST when none is given; the NFL's only); ``meta``
    is {"AWAY@HOME": what the build knows of a game and the board leaves
    off} (college's neutral site and conference game). ``out`` is the
    board's public path: what changed is kept beside its private copy
    (engine/reportlog), stamped ``at`` (now, Eastern, when none is given);
    with no ``out`` nothing is kept and no report has the section. One
    line for the build log; never raises.

    ITS PARTS ON THE STAGE CLOCK (2026-11-10), as the "game reports" stage:
    3.0 seconds of the NFL build at 01:19 on 10 November and 11.1 at 02:00,
    one number either way, while the stages beside it held still."""
    import time as _time
    from . import stageclock as _clock
    _t = _time.monotonic()
    own = False
    try:
        sched = staff = None
        season = season or _season_of(result)
        if sport == "nfl":
            try:
                from . import spots
                sched = spots.load_schedule()
                staff = spots.staff_for(season, (season or 1) - 1) if season else {}
            except Exception:                                # noqa: BLE001
                sched, staff = None, {}
        names = _team_names() if sport == "nfl" else college_names(result)
        _t = _clock.lap("game reports", "schedule + staff", _t)
        try:
            if conn is None:
                from .db import connect
                conn, own = connect(), True
        except Exception:                                    # noqa: BLE001
            conn = None
        form = {}
        try:
            from . import reportdata
            form = reportdata.player_form(conn, season, report_players(result), sport=sport)
        except Exception:                                    # noqa: BLE001
            form = {}
        _t = _clock.lap("game reports", "player form", _t)
        # OUR GRADES (engine/grades; Ethan's D, 2026-10-24), the NFL's, over
        # the weeks before this board's — never a reason a report fails.
        grades = {}
        if sport == "nfl" and season:
            try:
                from . import grades as _grades
                grades = _grades.table(season, before_week=_week_of(result))
            except Exception:                                # noqa: BLE001
                grades = {}
        _t = _clock.lap("game reports", "grades", _t)
        # THE ANGLES' TABLES (engine/angles): this season's leaks by
        # defence, read once off the game logs.
        angle_tables = {}
        if sport == "nfl" and season and conn is not None:
            try:
                from . import angles as _angles
                angle_tables = _angles.nfl_tables(conn, season, before_week=_week_of(result))
            except Exception as exc:                         # noqa: BLE001
                # {} is also a season with no games logged yet, so the
                # failure says so; the reports still build without them.
                print(f"  ⚠️ the angles' tables not read ({exc})")
                angle_tables = {}
        _t = _clock.lap("game reports", "angles", _t)
        if ideas is None and sport == "nfl":
            try:
                from . import ideas as _ideas
                ideas = _ideas.LAST.get("nfl") or {}
            except Exception:                                # noqa: BLE001
                ideas = {}
        _kp = None
        if sport == "nfl":
            # College's stadium altitudes are not kept (kickphysics reads the
            # NFL's table, whose codes some schools share), so its kicking
            # air is not written.
            try:
                from . import kickphysics as _kp
                kfit, kbears = _kp.load("nfl"), _kp.bearings()
            except Exception:                                # noqa: BLE001
                _kp = None
        _t = _clock.lap("game reports", "ideas + kicking fit", _t)
        prepared = []
        for g in result.get("games") or []:
            if not isinstance(g, dict):
                continue
            home, away = str(g.get("home") or ""), str(g.get("away") or "")
            # No game is marked featured on the board's own row since 15 December 2026 (the report's badge above,
            # and the game cards' and Report Picks' "Featured" tags with it); a mark an older build left is taken off.
            g.pop("featured", None)
            extra = ideas_for(ideas, home, away) if sport == "nfl" else {}
            if _kp is not None:
                try:
                    k = _kp.conditions(g, kfit, kbears)
                    if k:
                        extra["kicks"] = k
                except Exception:                            # noqa: BLE001
                    pass
            try:
                from . import reportdata as _rd
                met = (_rd.meetings(home, away, before=g.get("date") or "") if sport == "nfl" else
                       _rd.meetings_db(conn, sport, home, away, before=g.get("date") or ""))
            except Exception:                                # noqa: BLE001
                met = []
            prepared.append((g, extra, met))
        _t = _clock.lap("game reports", "meetings + kicking air", _t)
        logged = log_changes(result, [(g, extra, None) for g, extra, _met in prepared], sport, out, at)
        _t = _clock.lap("game reports", "what changed", _t)
        # The parlays each game posted last build, posted again while they hold (ZQ).
        _posted_before(result, sport, out)
        reports = []
        for g, extra, met in prepared:
            home, away = str(g.get("home") or ""), str(g.get("away") or "")
            r = build(g, result, allowed=allowed, sched=sched, staff=staff, names=names,
                      form=form, meetings=met, ideas=extra, sport=sport,
                      meta=(meta or {}).get(f"{away}@{home}"),
                      changes=logged.get(f"{away}@{home}|{str(g.get('date') or '')[:10]}"),
                      grades=grades, angles=angle_tables, conn=conn)
            if r:
                reports.append(r)
        _t = _clock.lap("game reports", "reports", _t)
        # A GAME NO REPORT REBUILT POSTS NO THREE-LEG TICKET (GPLEGS1): its legs
        # would be no report's picks (engine/gameparlays.report_only).
        _report_only(result)
        # SGPX (engine/sgpx, step ACI): each kickoff slot's tickets across its games, once every game in it posted.
        _sgpx(result, reports, sport, out)
        # HOW THESE READS HAVE DONE (engine/reportrecord): each graded section opens
        # with its kind of read's record so far, before a started game's is kept.
        stamp_track(reports, sport, out)
        reports, kept = keep_started(result, reports, sport, out, at, conn)
        result[KEY] = reports
        # WHO STEPS UP, COUNTED (engine/stepup, step AEC): the heartbeat's check that the block fires.
        from . import stepup as _stepup
        su = _stepup.census(reports, result) if sport in ("nfl", "cfb") else {}
        if su:
            result[_stepup.CENSUS_KEY] = su
        else:
            result.pop(_stepup.CENSUS_KEY, None)
        n_bets = _lift_bets(result)
        lift_both(result)
        if not reports:
            return "Game reports: no games on the board"
        return summary(reports, logged, out) + f"; form for {len(form)} player(s)" + kept + n_bets
    except Exception as exc:                                 # noqa: BLE001
        result.pop(KEY, None)
        return f"⚠️  Game reports skipped ({type(exc).__name__}: {exc})"
    finally:
        if own and conn is not None:
            try:
                conn.close()
            except Exception:                                # noqa: BLE001
                pass


def log_changes(result: dict, prepared: list, sport: str, out, at: str | None) -> dict:
    """WHAT CHANGED (engine/reportlog): this build's snapshot of every game
    (``prepared``: [(game, extra, more)] — ``more`` the league's own facts,
    a starter or an injury list the board does not carry), against the one
    kept beside the private board. {} with no ``out``; never raises."""
    if not out:
        return {}
    try:
        from . import reportlog as _log
        from .gate import _full_dir_for
        snaps = {_log.game_key(g): (_log.facts(g, result, extra, is_key=_is_key, more=more),
                                    str(g.get("home") or ""), str(g.get("away") or ""))
                 for g, extra, more in prepared if g.get("home") and g.get("away")}
        return _log.update(_log.path_for(sport, _full_dir_for(out)), snaps, at or _log.now_et())
    except Exception:                                        # noqa: BLE001
        return {}


def stamp_track(reports: list, sport: str, out) -> int:
    """Each graded section of each report, opening with how its kind of read
    has done on finished games so far (engine/reportrecord.stamp_track); only
    with ``out`` (a build), whose archive the record is read from."""
    if not out:
        return 0
    from . import reportrecord
    from .gate import _full_dir_for
    return reportrecord.stamp_track(reports, _full_dir_for(out), sport)


def keep_started(result: dict, reports: list, sport: str, out, at: str | None, conn=None) -> tuple[list, str]:
    """A STARTED GAME'S REPORT IS THE ONE IT HAD BEFORE IT STARTED
    (engine/reportkeep): the board takes a game's picks down at its start,
    so a report written again after it would have none to grade. The kept
    file sits beside the private board, as what changed does. → (the
    reports, the build log's tail: "; 3 started games kept as written
    before the start"). With no ``out`` nothing is kept and the reports are
    as built; never raises."""
    if not out:
        return reports, _grade_finals(result, reports, sport, conn)
    try:
        from . import reportkeep as _keep
        from .gate import _full_dir_for
        reports, n = _keep.hold(result, reports, _keep.path_for(sport, _full_dir_for(out)), at)
    except Exception as exc:                                 # noqa: BLE001
        return reports, f"; ⚠️ reports before the start not kept ({type(exc).__name__}: {exc})"
    graded = _grade_finals(result, reports, sport, conn, out)
    # HOW ITS PICKS AND PARLAYS DID (engine/reportoutcome, 2026-11-16): each
    # final's picks and tickets off the record, read again every build, so a
    # game whose page no longer holds them still says how they went.
    from . import reportoutcome
    reportoutcome.attach(result, reports, sport)
    # KEPT FOR GOOD (engine/reportarchive): each graded final, for its page
    # after the board has moved on.
    from . import reportarchive
    n_arch = reportarchive.save(result, reports, sport, out)
    # A FINAL THE BOARD NO LONGER HOLDS (`_archive_departed`): graded off the
    # history's final from the report kept before its start.
    n_late = _archive_departed(result, sport, out, conn)
    # A started game the file had lost, rebuilt from its archive, and one written as built for want of either
    # (step AEA): said, never silent.
    restored, lost = int(_keep.LAST.get("restored") or 0), int(_keep.LAST.get("lost") or 0)
    return reports, ((f"; {n} started game{'' if n == 1 else 's'} kept as written before the start"
                      if n else "")
                     + (f" ({restored} read back from the archive)" if restored else "")
                     + (f"; {lost} under way written as built, no report kept from before its start"
                        if lost else "") + graded
                     + (f"; {n_arch} finished report{'' if n_arch == 1 else 's'} archived" if n_arch else "")
                     + (f"; {n_late} more archived after leaving the board" if n_late else ""))


def _archive_departed(result: dict, sport: str, out, conn) -> int:
    """A GAME THAT ENDED AFTER ITS BOARD MOVED ON IS STILL GRADED (CFBFACT1,
    2026-11-17). A finished report is graded and archived off the board's own
    game (`_grade_finals`, reportarchive.save), so a final the board no longer
    held was never checked: college football's board is a day's, and moves to
    its next slate at midnight Eastern while Saturday's late games are still
    being played; any league's game whose box score lands after its board has
    moved had the same end. Live on 17 November, How our reports did held 14
    NFL games, 12 of college basketball, 8 of the NBA and none of college
    football.

    The report kept before the start (engine/reportkeep: it stays a day past
    its date once off the board), its tickets and picks with it, is graded
    against the history's own final (the `games` row the settle grades bets
    on: written for a completed game only) and archived the same way, once its
    box score is in; a box not in yet is tried again next build. The NFL's
    board is its week's and holds every final until the week turns, so it is
    left to that. Returns the reports archived; never raises."""
    if not out or conn is None or str(sport or "").lower() == "nfl":
        return 0
    try:
        import copy
        from . import reportarchive, reportgrade, reportkeep, reportoutcome
        from .gate import _full_dir_for
        from .reportlog import game_key, read
        where = _full_dir_for(out)
        kept = read(reportkeep.path_for(sport, where)).get("games")
        if not isinstance(kept, dict) or not kept:
            return 0
        on_board = {game_key(g) for g in (result or {}).get("games") or [] if isinstance(g, dict)}
        n = 0
        for key, rec in kept.items():
            if key in on_board or not isinstance(rec, dict) or not isinstance(rec.get("report"), dict):
                continue
            pair, _, day = key.rpartition("|")
            away, _, home = pair.partition("@")
            if len(day) != 10 or not away or not home:
                continue
            done = ((reportarchive.load(sport, day, away, home, where=where) or {}).get("report") or {}).get("graded")
            if isinstance(done, dict) and done.get("status") == "graded" \
                    and done.get("version") == reportgrade.GRADE_VERSION:
                continue
            row = conn.execute("SELECT home_score, away_score FROM games WHERE sport=? AND period=? AND home=? "
                               "AND away=? AND home_score IS NOT NULL AND away_score IS NOT NULL",
                               (sport, day, home, away)).fetchone()
            if row is None:
                continue
            r = copy.deepcopy(rec["report"])
            g = {"home": home, "away": away, "date": day, "kickoff": r.get("kickoff") or "",
                 "live": {"state": "final", "home_score": row[0], "away_score": row[1]}}
            if (reportgrade.grade(r, g, conn, sport, day) or {}).get("status") != "graded":
                continue
            board = {"date": day, "games": [g]}
            if isinstance(rec.get("parlays"), dict) and rec["parlays"]:
                board["game_parlays"] = {"games": [rec["parlays"]]}
            if isinstance(rec.get("picks"), dict) and rec["picks"]:
                board[reportkeep.KEPT_PICKS] = {f"{away}@{home}": rec["picks"]}
            reportoutcome.attach(board, [r], sport)
            n += reportarchive.save(board, [r], sport, out)
        return n
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ finals off the board not archived ({type(exc).__name__}: {exc})")
        return 0


def _grade_finals(result: dict, reports: list, sport: str, conn, out=None) -> str:
    """WAS THE REPORT RIGHT (engine/reportgrade): every finished game's report
    read against its box score, in place. The build log's tail: "; 4
    finished reports graded". Never raises.

    GRADED ONCE (2026-11-16): a final graded on its box score does not change,
    and grading every final again on every build cost the NFL build 21 seconds
    on the morning it shipped (14 finals, its report stage 5s to 26s). With
    ``out``, a final whose graded report is archived (engine/reportarchive) at
    this grading's version is read back from there, its bets kept."""
    if conn is None:
        return ""
    try:
        from . import reportgrade
        games = {f"{g.get('away')}@{g.get('home')}|{str(g.get('date') or '')[:10]}": g
                 for g in (result or {}).get("games") or [] if isinstance(g, dict)}
        n = 0
        for r in reports or []:
            g = games.get(f"{r.get('away')}@{r.get('home')}|{str(r.get('date') or '')[:10]}")
            if not g:
                continue
            if out and _graded_from_archive(r, g, sport, out, conn):
                n += 1
                continue
            if reportgrade.grade(r, g, conn, sport, str((result or {}).get("date") or "")):
                n += 1
    except Exception as exc:                                 # noqa: BLE001
        return f"; ⚠️ finished reports not graded ({type(exc).__name__}: {exc})"
    return f"; {n} finished report{'' if n == 1 else 's'} graded" if n else ""


def _graded_from_archive(r: dict, g: dict, sport: str, out, conn=None) -> bool:
    """A finished game's report, as graded and archived (engine/reportarchive),
    in place of ``r`` — its bets kept, for the board's Report Picks list — when
    the archive holds one graded on the box score at this grading's version."""
    if str((g.get("live") or {}).get("state") or "") != "final":
        return False
    from . import reportarchive, reportgrade
    from .gate import _full_dir_for
    doc = reportarchive.load(sport, str(g.get("date") or "")[:10], g.get("away"), g.get("home"),
                             where=_full_dir_for(out))
    rep = (doc or {}).get("report")
    graded = (rep or {}).get("graded") or {}
    if graded.get("status") != "graded" or graded.get("version") != reportgrade.GRADE_VERSION:
        return False
    # A pass-or-run read waits on the play-by-play, which lands after the box score: graded again once it is in.
    from .reportfacts import passrun_due
    if conn is not None and passrun_due(rep, conn):
        return False
    bets = r.get("_bets")
    r.clear()
    r.update(rep)
    if bets:
        r["_bets"] = bets
    return True


def summary(reports: list, logged: dict, out) -> str:
    """The build log's line for a league's reports."""
    words = sum(r["words"] for r in reports)
    moved = sum(1 for v in logged.values()
                if v.get("entries") and v["entries"][-1].get("at") == v.get("at"))
    each = max(1, round(words / max(1, len(reports)) / WORDS_A_MINUTE))
    return (f"Game reports: {len(reports)} game(s), {words:,} words "
            f"(about {each} minute{'s' if each != 1 else ''} each)"
            + (f"; what changed: {moved} game(s) moved since the last build, "
               f"{len(logged)} tracked" if out else ""))


# --- reading one back -----------------------------------------------------------------
def to_text(report: dict) -> str:
    """The report as plain text — what the box prints and the tests read."""
    when = report.get("when") or f"{report.get('date')} {report.get('kickoff')} ET"
    out = [f"{report.get('title')} — {report.get('game')} · {when} · about {report.get('minutes')} min"]
    for s in report.get("sections") or []:
        out += ["", s["title"].upper()]
        for b in s.get("blocks") or []:
            t = b.get("type")
            if t in ("p", "note", "tdline"):
                out.append(b["text"])
            elif t == "track":
                out.append(f"[{b['text']}]")
            elif t == "h":
                out.append(f"— {b['text']} —")
            elif t == "list":
                out += [f"  • {i}" for i in b["items"]]
            elif t == "table" and b.get("heat"):
                # How each pick holds up (`sec_kinds`): a line a row, not ten columns.
                out += ([f"  [{b['title']}]"] if b.get("title") else []) + [f"  • {x}" for x in b["heat"].get("said") or []]
                if b.get("note"):
                    out.append(f"  ({b['note']})")
            elif t == "table":
                out.append(f"  [{b.get('title') or ''}]")
                widths = [max(len(str(r[i])) for r in [b["head"]] + b["rows"]) for i in range(len(b["head"]))]
                for r in [b["head"]] + b["rows"]:
                    out.append("  " + "  ".join(str(x).ljust(w) for x, w in zip(r, widths)))
                if b.get("note"):
                    out.append(f"  ({b['note']})")
            elif t == "winner":
                out.append(f"  {b.get('word')}: {b.get('name') or b.get('team')} — "
                           f"{round(float(b.get('chance') or 0) * 100)}% to win")
                r = b.get("ratings")
                if isinstance(r, dict) and r.get("chance") is not None:
                    out.append("  Our ratings alone (unproven): " + ("an even game" if r.get("even") else
                               f"{r.get('name') or r.get('team')} {round(float(r['chance']) * 100)}%"))
            elif t == "verdicts":
                for v in b["items"]:
                    out.append(f"  • {v['title']}" + (f" = {v['label']}" if v.get("label") else "")
                               + (f" [{v['status']}]" if v.get("status") else "")
                               + (f" — {v['role']}" if v.get("role") else ""))
                    out += [f"      - {w}" for w in v.get("why") or []]
                    if v.get("pick"):
                        out.append(f"      {v['pick']}")
                    out += _form_text(v)
            elif t == "players":
                for v in b["items"]:
                    who = " ".join(str(x) for x in (v.get("team"), v.get("pos")) if x)
                    out.append(f"  • {v['player']}" + (f" ({who})" if who else "")
                               + (f" — {v['label']}" if v.get("label") else "")
                               + (f" [{v['status']}]" if v.get("status") else "")
                               + (f": {v['text']}" if v.get("text") else ""))
                    if v.get("pick"):
                        out.append(f"      {v['pick']}")
                    out += _form_text(v)
            elif t == "picks":
                for v in b["items"]:
                    out.append(f"  {v['rank']}. {v['pick']}" + (f" — {v['price']}" if v.get("price") else "")
                               + (f" [{v['tier']}]" if v.get("tier") else ""))
                    out += [f"      {x}" for x in (v.get("numbers"), v.get("form")) if x]
                    out += [f"      - {w}" for w in v.get("why") or []]
                    if v.get("kind"):
                        out.append(f"      {v['kind']}")
            elif t == "parlays":
                for v in b["items"]:
                    out.append(f"  • {v['title']}: {v.get('price_line') or ''}")
                    for leg in v.get("legs") or []:
                        out.append(f"      - {leg['pick']}" + (f" ({leg['price']})" if leg.get("price") else "")
                                   + (f", {float(leg['chance']):.0%}" if leg.get("chance") else "")
                                   + (f", our research score {leg['research']} of {leg.get('research_of')}"
                                      if leg.get("research") is not None else ""))
                        out += [f"          · {w}" for w in leg.get("why") or []]
                    if v.get("script"):
                        out.append(f"      {v['script']}")
                    if v.get("rule_note"):
                        out.append(f"      {v['rule_note']}")
                    from .saferlines import text as safer_text
                    out += [f"      {x}" for x in safer_text(v.get("safer"))]
                    out += [f"      Backup: {x}" for x in backup_lines(v.get("backups"), len(v.get("legs") or []))]
                    out += [f"      Caveat: {x}" for x in v.get("caveats") or []]
    return "\n".join(out)


def backup_lines(backups, n_legs: int) -> list:
    """A ticket's backups as the page says them (report.js `backupLines`, step AHY): one stand-in named for every
    leg it covers, once — "If any leg is out or its number moves: …" — not three lines saying the same."""
    sep = " is out or that number moves: "
    order, by = [], {}
    for x in backups or []:
        line = str(x)
        i = line.find(sep)
        who = line[3:i] if i > 3 and line.startswith("If ") else ""
        leg = line[i + len(sep):] if who else line
        if leg not in by:
            order.append(leg)
            by[leg] = []
        if who:
            by[leg].append(who)
    out = []
    for leg in order:
        who = by[leg]
        out.append(leg if not who else f"If {who[0]}{sep}{leg}" if len(who) == 1 else
                   f"If any leg is out or its number moves: {leg}" if len(who) == n_legs and n_legs > 2 else
                   f"If {', '.join(who[:-1])} or {who[-1]}{sep}{leg}")
    return out


def _form_text(v: dict) -> list:
    out = []
    for label, lines in v.get("form") or []:
        out.append(f"      · {label}: {' | '.join(lines)}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Print the game reports from the NFL board.")
    ap.add_argument("--board", default="web/data/recommendations.json",
                    help="the board's public path; the full copy beside it is read")
    ap.add_argument("--game", default="", help="a team on the game (e.g. DET); default: a list")
    args = ap.parse_args(argv)
    try:
        from .gate import board_source
        path = board_source(args.board)
    except Exception:                                        # noqa: BLE001
        path = Path(args.board)
    try:
        board = json.loads(Path(path).read_text())
    except (OSError, ValueError) as exc:
        print(f"Could not read {path}: {exc}")
        return 1
    reports = board.get(KEY) or []
    if not reports:
        print(f"No game reports on {path} — the board predates them or the build skipped them.")
        return 1
    team = args.game.upper()
    if not team:
        for r in reports:
            print(f"{r['game']:10} {r['date']} {r['kickoff']}  {len(r['sections'])} sections, "
                  f"{r['words']:,} words")
        return 0
    hit = [r for r in reports if team in (r.get("away"), r.get("home"))]
    if not hit:
        print(f"No report for {team} on this board.")
        return 1
    for r in hit:
        print(to_text(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
