"""One game script, said one way, everywhere it is said.

Ethan, 2026-09-02: "One thing I'm noticing is conflicting data with our
most likely page and the fantasy game script page. Example is lions vs
saint, ur showing it to be a heavy RB running game for the lions but then
recommending Goffs over passing yards. Also we should b showing the game
script under the player props too."

The numbers never disagreed — every page reads the same nflverse spread
and total — but three pages said them in three vocabularies. The Fantasy
page named an ARCHETYPE ("Favorite runs, dog throws", as it was called
until 2026-12-29); the Most Likely
page said "favoured by 7 — +7% TD equity for a RB"; the prop card, when
it said anything, said "7.0-pt favorite — leading script leans pass
volume down (×0.97)". Read together that is one fact — Detroit is a
touchdown favourite in a high-total game, so the model expects them to
lead, lean on the run late, and throw a little less — and a Goff over
that survives it is a Goff over that survives it: the projection has
ALREADY taken the script out, and what is left is the matchup and the
line. Nothing on the prop card said so.

So this module is the single description, built from the spread and the
total, and every page carries the same one:

* `describe(spread, total, home, away)` — the archetype the Fantasy page
  has always used (`ARCHETYPES` lives here now; `engine.fantasy` imports
  it), both implied totals, the favourite, and the confidence sentence.
* `for_team(...)` — the same, seen from one sideline: this team's role,
  its implied points, and the lean the script gives it.
* `for_prop(game, team, market, position)` — what the PROJECTION did
  about it for this market, in the constants the projection actually
  uses (`engine.matchup.SCRIPT_MARKETS`, empty since the pass tilt was
  measured and retired on 2026-10-12 as the rush tilt was before it;
  `touchdowns.script_td_multiplier`'s slopes for a touchdown), so the card
  cannot claim an adjustment the model did not make.

WHAT THE SPREAD REALLY DOES, MEASURED (29 December 2026). Until then the
words here were the old saying: the favorite runs, the underdog throws and
its receivers get garbage-time targets. Half of it is wrong. Every man's
game against what he usually did before it, next to every other man's that
season (NFL 2015-2026, 44,480 man-games; college 2021-2025, 52,218), where
the books made one side a favorite of 6.5 points or more:

                                   NFL            college
    favorite's backs, rushing      +6.0% +/-2.1    +8.9% +/-1.4
    favorite's passing yards       +0.1% +/-1.1    +3.9% +/-1.0
    underdog's backs, rushing      -5.3% +/-2.2   -12.8% +/-1.4
    underdog's receivers, yards    -3.6% +/-1.5    -5.1% +/-1.1
    underdog's pass attempts       -0.7% +/-1.4     0.0% +/-1.1

The first and the second half of each league's seasons say the same. In a
close game with a high total both passing games do a little better (NFL
catches +2.6%, passing yards +2.0%; college +3.1% and +2.0%), and college's
backs do too (+4.4%). In a close game with a low total nothing moves by
more than about 3%. The books' lines carry all of it already, so these are
words about the game, never a reason a number is wrong.
"""

from __future__ import annotations

from .statmath import clamp

#: (total band, spread band) → (name, what it does to the players in it).
#: The Fantasy page's table since 2026-08; its words are the measured ones
#: since 2026-12-29 (the note at the top).
ARCHETYPES = {
    ("high", "close"): ("Everyone eats", "High total, close spread: the most touchdowns to go around, and both "
                        "passing games do a little better than usual."),
    ("high", "big"): ("Favorite runs", "High total, big spread: the favorite's backs run for more than usual. The "
                      "underdog's get less, and so do its receivers: a team that falls behind doesn't throw more."),
    ("low", "big"): ("Floor, no ceiling", "Low total, big spread: the favorite's backs still run for more than "
                     "usual, and everyone on the underdog gets a little less."),
    ("low", "close"): ("Nobody's good", "Low total, close spread: fewer touchdowns for both teams. Yards and "
                       "catches come out about as usual."),
}

#: At or above: a "high" total, by league, about one game in three. NFL 47:
#: 34% of 3,130 regular-season games since 2015. College 56: 36% of 4,590
#: since 2021. College was read at the NFL's 47 until 2026-12-29, which made
#: 82% of its games high-scoring (their middle total is 53.5).
HIGH_TOTALS = {"nfl": 47.0, "cfb": 56.0}
HIGH_TOTAL = HIGH_TOTALS["nfl"]
BIG_SPREAD = 6.5           # at or above: a "big" spread
PICKEM = 1.0               # under this the script has no favourite
#: How often a favorite of seven or more wins, in a hundred: NFL 79.8 of
#: 878 games since 2015, college 85.9 of 2,847 since 2021.
BIG_FAVORITE_WINS = {"nfl": 79, "cfb": 86}

#: What a big favorite's game does to each side, in percent of what a man
#: usually does (the table at the top): the favorite's backs' rushing yards,
#: the underdog's backs', the underdog's receivers' yards, and the words for
#: the favorite's passing.
MOVES = {"nfl": (6, 5, 4, "its passing stays about the same"),
         "cfb": (9, 13, 5, "its passing gains a little too")}


def high_total(sport: str = "nfl") -> float:
    """The league's own cut for a high total."""
    return HIGH_TOTALS.get(str(sport or "nfl").lower(), HIGH_TOTAL)


def confidence(spread_abs: float, sport: str = "nfl") -> str:
    """How sure the number is about who leads."""
    if spread_abs >= 7:
        return f"high — favorites this size win ~{BIG_FAVORITE_WINS.get(sport, BIG_FAVORITE_WINS['nfl'])}%"
    if spread_abs >= 3:
        return "moderate"
    return "coin flip — don't project a script off this"


def describe(spread: float, total: float, home: str = "", away: str = "", sport: str = "nfl") -> dict | None:
    """The game's script from its number. ``spread`` is the HOME number,
    negative when the home side is favoured; ``total`` the game total.
    None when there is no line to read."""
    try:
        spread = float(spread)
        total = float(total)
    except (TypeError, ValueError):
        return None
    if total <= 0:
        return None
    home_imp = total / 2.0 - spread / 2.0
    away_imp = total - home_imp
    size = abs(spread)
    key = ("high" if total >= high_total(sport) else "low",
           "big" if size >= BIG_SPREAD else "close")
    name, read = ARCHETYPES[key]
    favorite = "" if size < PICKEM else (home if spread < 0 else away)
    return {
        "spread": spread, "total": total, "home": home, "away": away,
        "home_implied": round(home_imp, 1), "away_implied": round(away_imp, 1),
        "favorite": favorite, "confidence": confidence(size, sport),
        "archetype": name, "read": read,
    }


def for_team(spread: float, total: float, home: str, away: str, team: str, sport: str = "nfl") -> dict | None:
    """The same script from one sideline. ``lean`` is what it does to THIS
    side's players, worded to follow "DET is …" as well as to stand alone;
    engine/gameplan.script_sign reads the same words for their direction."""
    d = describe(spread, total, home, away, sport)
    if d is None:
        return None
    is_home = team == home
    team_spread = spread if is_home else -spread          # negative = favoured
    size = abs(team_spread)
    role = ("pick'em" if size < PICKEM
            else "favorite" if team_spread < 0 else "underdog")
    # What the archetype means for THIS side, in one clause.
    high = float(total) >= high_total(sport)
    if role == "pick'em":
        lean = "in a game with no favorite, so the lines don't say who leads"
    elif size >= BIG_SPREAD:
        run_up, run_down, catch_down, passing = MOVES.get(sport, MOVES["nfl"])
        lean = (f"usually ahead late: its backs run for about {run_up}% more than usual, and {passing}"
                if role == "favorite" else
                f"usually behind late: its backs run for about {run_down}% less than usual, its receivers "
                f"gain about {catch_down}% less, and it doesn't throw more")
    else:
        # A close game does the same to both sides, so both read the same;
        # the role beside the lean says who is favored. A LOW TOTAL IS NOT A
        # SHOOTOUT: "Nobody's good" once fell through to "favored in a
        # shootout — everyone eats", at 41.5. It says so plainly, and backs
        # no side (gameplan.script_sign: 0).
        lean = ("in a high-scoring, close game: its passing game does a little better than usual" if high
                else "in a low-scoring, close game: its yards and catches come out about as usual")
    d.update({"team": team, "opponent": away if is_home else home,
              "is_home": is_home, "team_spread": team_spread, "role": role,
              "team_implied": d["home_implied"] if is_home else d["away_implied"],
              "opp_implied": d["away_implied"] if is_home else d["home_implied"],
              "lean": lean})
    return d


#: How much of the script the projection layer actually applies, by
#: market — these are the projection's own constants, imported so the
#: card and the model cannot drift apart.
def projection_tilt(team_spread: float, market: str, position: str = "", sport: str = "nfl") -> tuple[float, str]:
    """``(multiplier, sentence)`` for what the projection did about the
    script on this market. 1.0 with the reason when it did nothing."""
    from .matchup import SCRIPT_COEF_PASS, SCRIPT_CLAMP, SCRIPT_MARKETS
    m = (market or "").lower()
    pos = (position or "").upper()
    if m in SCRIPT_MARKETS:
        mult = clamp(1.0 + SCRIPT_COEF_PASS * team_spread, *SCRIPT_CLAMP)
        what = "passing volume" if m == "pass_yds" else "target volume"
        if abs(mult - 1.0) < 0.005:
            return 1.0, f"the projection leaves {what} where it was — the spread is too small to move it"
        return mult, (f"the projection already tilts {what} "
                      f"{'down' if mult < 1 else 'up'} ×{mult:.2f} for a "
                      f"{'leading' if team_spread < 0 else 'trailing'} script")
    if sport == "cfb" and m != "anytime_td":
        return 1.0, "no script tilt is applied: our college number reads the player and the defense, not the spread"
    # MEASURED AND RETIRED 2026-10-12 (the note on matchup.SCRIPT_COEF_PASS):
    # on his form, his last season and the defence, the spread adds nothing.
    if m in ("pass_yds", "pass_att", "pass_cmp"):
        return 1.0, ("no script tilt is applied — measured: once the player's form, last season and the "
                     "defense are counted, an underdog quarterback does not throw for more")
    if m in ("rec_yds", "receptions"):
        return 1.0, ("no script tilt is applied — measured: once the player's form, last season and the "
                     "defense are counted, the spread adds nothing to the targets")
    if m == "rush_yds":
        # Measured again 2026-12-29: matchup.evaluate_matchup's note.
        return 1.0, ("no script tilt is applied — measured: once the back's form and the defense are counted, "
                     "the spread adds nothing to his yards")
    if m == "anytime_td":
        lead = -team_spread
        if pos == "RB":
            mult = clamp(1.0 + 0.010 * lead, 0.88, 1.12)
        elif pos in ("WR", "TE"):
            mult = clamp(1.0 - 0.004 * lead, 0.95, 1.05)
        else:
            return 1.0, "the touchdown model lets a quarterback's rushing role carry itself — no script term"
        if abs(mult - 1.0) < 0.02 or abs(lead) < 3.0:
            return 1.0, "the touchdown model applies no script term at a spread this small"
        return mult, (f"the touchdown model gives a {pos} {(mult - 1) * 100:+.0f}% "
                      f"TD equity for a {abs(lead):.0f}-point "
                      f"{'favorite' if lead > 0 else 'underdog'}")
    return 1.0, "no script term applies to this market"


def for_prop(game, team: str, market: str, position: str = "", sport: str = "nfl") -> dict | None:
    """The script a prop card shows — the shared description plus what the
    projection did about it for this market. ``game`` is the slate's
    Game (spread = home number, total)."""
    if game is None:
        return None
    d = for_team(getattr(game, "spread", None), getattr(game, "total", None),
                 getattr(game, "home", ""), getattr(game, "away", ""), team, sport)
    if d is None:
        return None
    mult, applied = projection_tilt(d["team_spread"], market, position, sport)
    fav = d["favorite"]
    spread_abs = abs(d["spread"])
    line = f"{fav} by {spread_abs:g}" if fav else "pick'em"
    role = d["role"]
    by = "" if role == "pick'em" else f" by {abs(d['team_spread']):g}"
    implied = d["team_implied"]
    summary = (f"{d['archetype']}. {d['team']} {role}{by}, implied "
               f"{implied:g} points — {d['lean']}; {applied}.")
    d.update({"tilt": round(mult, 3), "applied": applied,
              "line": f"{line} at {d['total']:g}", "summary": summary})
    return d
