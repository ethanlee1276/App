"""Core data structures shared across the engine.

These are intentionally plain dataclasses with no behaviour so that they can
be constructed just as easily from the bundled sample slate as from a live
nflverse / odds-feed loader later on.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# --- Positions we model props for -------------------------------------------
QB = "QB"
RB = "RB"
WR = "WR"
TE = "TE"

# --- Prop markets -----------------------------------------------------------
PASS_YDS = "pass_yds"
RUSH_YDS = "rush_yds"
REC_YDS = "rec_yds"
RECEPTIONS = "receptions"
ANYTIME_TD = "anytime_td"        # scores a touchdown (rushing or receiving)
#: PASSING touchdowns — the quarterback's own market, and a different
#: question from ANYTIME_TD, which pays the man who scores rather than
#: the man who throws it (`ingest.nfl_td_rows` says so where it excludes
#: passing TDs from the anytime rows). Ethan, 2026-09-10: "when we search
#: a QB, we are not showing passing touchdown stats at all, and we also
#: don't display that as a pick in the edge bets or most likely bets".
PASS_TD = "pass_td"
#: THE VOLUME MARKETS THE OTHER AI BETS AND THE SITE DID NOT CARRY. Ethan,
#: 2026-09-27: "we dont have a market for interceptions, QB over or under
#: rushing yards, or some other stuff that the ai recommends". Measured
#: first (marketfit.py, walk-forward on 2021-2025 box scores, held-out
#: 2025): pass attempts rank at 0.707, completions 0.696, carries 0.632,
#: a quarterback's rushing yards 0.616 — every one clears
#: likely.MIN_RANK_AUC in the same harness that scores catches at 0.619.
#: Interceptions measured 0.540 (0.568 with the opponent's rate): a coin,
#: so they stay off — a market the model cannot sort is a market it
#: cannot honestly price.
PASS_ATT = "pass_att"
PASS_CMP = "pass_cmp"
RUSH_ATT = "rush_att"
#: INTERCEPTIONS THROWN, 2026-10-05 (Ethan: "implement picks for QB
#: interceptions"). The count was a coin twice over (0.540 NFL, 0.494
#: college); what ranks is his RATE PER ATTEMPT times the attempts he is
#: projected to throw, times the defence's own takeaway rate — college
#: 0.611 ± 0.014 in the harness. Built from that shape (engine/passint),
#: priced Poisson, Tier 3 on the edge board, and on Most Likely only
#: where the league's own walk clears the floor.
PASS_INT = "pass_int"
#: FIVE MARKETS THE BOOKS HANG AND THE NFL BOARD NEVER ASKED FOR, added
#: 2026-10-10 (Ethan: "Yes add all of them"). Measured first, in
#: marketfit.py's walk-forward on the cached 2021-2025 box scores, held-out
#: 2025, each game projected from earlier games only and scored against a
#: trailing-average line: field goals 0.700 ± 0.027, a quarterback's
#: passing + rushing yards 0.683 ± 0.023, kicking points 0.673 ± 0.023, a
#: back's rushing + receiving yards 0.629 ± 0.023, a defender's tackles +
#: assists 0.621 ± 0.008. Every one clears likely.MIN_RANK_AUC in the
#: harness that scores catches at 0.618. NFL only: college has no kicking
#: or tackle columns in its play feed.
PASS_RUSH_YDS = "pass_rush_yds"        # passing + rushing + receiving yards (the book's own sum)
RUSH_REC_YDS = "rush_rec_yds"          # rushing + receiving yards
KICK_PTS = "kick_pts"                  # 3 a field goal, 1 an extra point
FG_MADE = "fg_made"                    # field goals made
TACKLES_AST = "tackles_ast"            # solo tackles + assists

# Human labels for the markets, used in the UI and explanations.
MARKET_LABELS = {
    PASS_YDS: "Passing Yards",
    RUSH_YDS: "Rushing Yards",
    REC_YDS: "Receiving Yards",
    RECEPTIONS: "Receptions",
    ANYTIME_TD: "Anytime TD",
    PASS_TD: "Passing TDs",
    PASS_ATT: "Pass Attempts",
    PASS_CMP: "Completions",
    # "Carries" on purpose: the player page already draws a Carries chip
    # from the usage rows and dedupes chips BY LABEL (engine/statlogs).
    RUSH_ATT: "Carries",
    # "Interceptions" on purpose, the stat chip's own word (engine/statlogs).
    PASS_INT: "Interceptions",
    PASS_RUSH_YDS: "Pass + Rush Yards",
    RUSH_REC_YDS: "Rush + Rec Yards",
    KICK_PTS: "Kicking Points",
    FG_MADE: "Field Goals Made",
    TACKLES_AST: "Tackles + Assists",
}


@dataclass
class GameLog:
    """A single player's production in one past game (most recent first)."""

    week: int
    opponent: str
    value: float          # the stat value for the market in question
    home: bool = True
    # True when this game was CARRIED IN from the previous season, because
    # the current one has not produced enough games yet. Its ``week`` is
    # that season's week, so it must never be compared with a current-season
    # week — see engine/carry.py, and reset.apply_to_slate which excludes
    # carried games from the post-reset window for exactly that reason.
    prior: bool = False
    # His share of the offence's snaps that game (0-1) when the snap-count
    # feed knows it, and whether the game was PARTIAL — under half his own
    # usual share, a game he left hurt (engine/sources/nflverse.stamp_snaps).
    # Kept IN the blend on purpose: measured 2022-2025, a projection with
    # the partial game in lands exactly half of later outcomes above it
    # (.50) and without it runs high (.46; the very next game .38) — a
    # game a player left hurt predicts a quieter stretch. The flag is for
    # the page, so a 0 reads as "left after 19 snaps", not as a game.
    snaps: Optional[float] = None
    partial: bool = False


@dataclass
class DefenseProfile:
    """How a defense performs, used by the matchup analyzer.

    Numbers are expressed as multipliers relative to league average where a
    value > 1.0 means the defense gives up *more* than average (good for the
    offense) and < 1.0 means it is stingy.
    """

    team: str
    vs_qb: float = 1.0          # passing yards allowed vs league avg
    vs_wr1: float = 1.0
    vs_wr2: float = 1.0
    vs_slot: float = 1.0
    vs_te: float = 1.0
    vs_rb_rush: float = 1.0     # rush yards allowed vs league avg
    vs_rb_recv: float = 1.0
    pressure_rate: float = 0.22  # share of dropbacks pressured
    rush_rank: int = 16          # 1 = toughest vs run, 32 = weakest
    pass_rank: int = 16
    #: engine/defensevs.ratings for this defence — what it gives up per game
    #: to each position, ranked and shrunk. Empty where nothing was measured,
    #: and then the matchup falls back to the vs_* numbers above.
    ratings: dict = field(default_factory=dict)
    #: The defence as a reader names it, where its code is not a name
    #: (college: "espn:333" is Alabama). Empty = the code reads fine.
    label: str = ""


@dataclass
class Weather:
    """Game-day weather. A dome sets ``dome=True`` and other fields are ignored.

    ``measured`` is the field that stops the defaults above from posing as
    facts. nflverse fills a schedule row's temp and wind only AFTER the
    game is played, so every outdoor game on a forward board arrives
    blank and takes 60°F / 6 mph — and the card printed "60° · 6mph" for
    it, the journal recorded 6.0 as the wind this bet was made in, and
    the 25-mph deep-passing warning could never fire because the number
    was a constant three times below its own threshold. None of that was
    a measurement. The defaults stay (the pricing paths need a number to
    arithmetic on, and a mild day is the right prior), but everything
    that SHOWS or JOURNALS the number checks this first.

    A dome is measured: climate control is a fact about the building.
    """

    dome: bool = False
    temp_f: float = 65.0
    wind_mph: float = 5.0
    wind_dir: str = ""           # compass, e.g. "NW" (not in the nflverse feed)
    precip_chance: float = 0.0   # 0..1
    rain: bool = False
    snow: bool = False
    measured: bool = False
    #: A FORECAST, not a reading. The wind effects were measured on the wind
    #: the game book reports; a forecast takes the measured cut of its own
    #: range instead (engine/weather.WIND_FORECAST), and the card shows the
    #: forecast's own number.
    forecast: bool = False
    #: A RETRACTABLE ROOF the schedule has not called yet (engine/nflwx
    #: .attach): read as closed, with ``dome`` set, and said so on the card
    #: rather than called a dome.
    retractable: bool = False
    #: Whose forecast it is when not the boards' usual one: "met-norway"
    #: for a game abroad (engine/sources/metno), credited on the page.
    source: str = ""
    #: HOW HARD, NOT ONLY HOW LIKELY (15 December 2026; the owner: "seeing
    #: how hard it's actually raining or wind"). The forecast's liquid
    #: precipitation over the kickoff hour in inches, and its strongest
    #: gust in mph; None where the source gave none. Shown on the game's
    #: report; a heavy rate makes a wet game harsh (engine/weather.harsh).
    precip_in: float | None = None
    gust_mph: float | None = None


@dataclass
class Injury:
    """A single injury relevant to a game.

    ``status`` is one of: OUT, DOUBTFUL, QUESTIONABLE, IR, GTD (game-time).
    ``role`` describes what the player does so the engine can reason about
    knock-on effects (e.g. an OUT elite CB helps the opposing WR).
    """

    player: str
    team: str
    position: str
    role: str          # e.g. "elite_cb", "LT", "slot_cb", "dt", "wr1"
    status: str


@dataclass
class Team:
    abbr: str
    name: str
    defense: DefenseProfile
    proe: float = 0.0            # pass-rate over expected (game-script proxy)
    plays_per_game: float = 63.0


@dataclass
class SportsbookLine:
    """A prop line at one book. ``odds`` is American (e.g. -115, +100)."""

    book: str
    line: float
    over_odds: int = -110
    under_odds: int = -110
    # When the book last moved this market, as the odds feed stamps it
    # (ISO 8601, UTC). "" when the source has no stamp. Printed beside
    # each price on the books strip (audit V-23): one pull time for the
    # whole board hides a book that has not updated in hours.
    updated: str = ""


@dataclass
class Prop:
    """A single prop market for a player, with lines across books."""

    player: str
    team: str
    opponent: str
    position: str
    market: str
    logs: list[GameLog]
    career_avg: float
    vs_opponent_avg: Optional[float]     # historical avg vs this opponent
    lines: list[SportsbookLine]
    # role used for injury matchup reasoning (e.g. "wr1", "slot", "rb1")
    usage_role: str = "starter"
    #: The sharp reference book's own two-sided quotes for this prop, kept
    #: apart from `lines` (which is shopped, and must never shop a book
    #: nobody here can bet). `betting.evaluate_prop` prices a soft quote
    #: against the sharp pair at the same line when one exists — see
    #: `sources.oddsapi.parse_event_sharp_lines`. Empty means the sharp
    #: book did not quote it, and the model card prices as it always has.
    sharp_lines: list = field(default_factory=list)
    #: THE ALTERNATE LADDER, kept apart from `lines` for the opposite
    #: reason `sharp_lines` is: these ARE bettable, but they must never
    #: be shopped as the main line. `odds.best_over_line` takes the
    #: lowest line on the board, and a ladder of alternates would hand
    #: every card its cheapest rung as "the line". `lines` stays the
    #: book's main number; this is every other number the same books
    #: hang for the same stat, each with its own price, and the Most
    #: Likely board picks its rung from here (see `likely.from_prop`).
    #: `alt_sharp_lines` is the sharp book's pairs on those rungs.
    #: Ethan, 2026-09-07: "whatever gives us props and picks every
    #: single day".
    alt_lines: list = field(default_factory=list)
    alt_sharp_lines: list = field(default_factory=list)
    # official headshot URL when a data source provides one (nflverse
    # weekly stats carry headshot_url); the UI falls back to an SVG avatar
    headshot: str = ""
    # A THIN SAMPLE'S ANCHOR (engine/carry.thin_for): the rate a one- or
    # two-game log is pulled toward, how many games stand behind it, and
    # the k in n/(n+k). build_projection hands them to compute_form. Off
    # (None) for every prop that has a real sample.
    form_prior: Optional[float] = None
    form_prior_n: int = 0
    form_prior_games: float = 0.0
    #: Which anchor that is: "thin" (the position's typical number, weeks
    #: 2-3) or "season" (his own last season, week 4 on —
    #: engine/carry.SEASON_PRIOR_GAMES). The pick page says which.
    form_prior_kind: str = ""
    #: COMPANION LOGS AND ANCHORS for a market whose number is built from
    #: another stat of his (engine/passint, 2026-10-05): interceptions
    #: ride on ``{"pass_att": [GameLog…] paired game for game with
    #: ``logs``, "league_int_rate": the league's picks per attempt}``.
    #: A football prop whose matchup reads his schedule carries
    #: ``"schedule"``: the defences his games this season faced, rated on
    #: tonight's table, which the matchup divides out (engine/defensevs
    #: .schedule: an NFL passer's yards, step ALC; college rushing and
    #: receiving, step ALD). Empty for every other market, and then
    #: build_projection prices exactly as before.
    aux: dict = field(default_factory=dict)


@dataclass
class LiveStatus:
    """Live game state, shared by both sports. ``state`` is scheduled | live |
    final. Populated by a live-scores adapter (ESPN for NFL, MLB Stats API for
    MLB) or provided in a slate for illustration."""

    state: str = "scheduled"
    home_score: Optional[int] = None
    away_score: Optional[int] = None
    period: str = ""             # "Q3", "Top 5th", "HALFTIME", "F/10"
    clock: str = ""              # "10:32" (NFL) or "" (MLB)
    detail: str = ""             # freeform, e.g. "2nd & 7 at DEN 45"
    # WHY THE CLOCK IS NOT RUNNING, when it is not: "Delayed — Lightning",
    # "Halftime", "Suspended", "End of 3rd". Empty while play is live.
    # ESPN keeps `state: "in"` through a weather delay, so without this a
    # card kept drawing the last down and distance for an hour as if the
    # ball were about to be snapped (Ethan, 2026-09-21, an NFL game
    # "just sat there thinking it was in the middle of a play").
    hold: str = ""
    start_time: str = ""         # ISO or human, for scheduled games
    outs: Optional[int] = None            # MLB: 0-2
    bases: Optional[list] = None          # MLB: occupied bases, e.g. [2] or [1, 3]
    # The count. Parsed by `livestats.game_state` since it was written and
    # never carried this far, so the board could say "2 outs" and not
    # "3-2, two down" — which is the half of the situation that changes
    # what the next pitch is.
    balls: Optional[int] = None           # MLB: 0-3
    strikes: Optional[int] = None         # MLB: 0-2
    # Football field position, so the card art can put the ball where the
    # ball is. `detail` already carried "2nd & 7 at DEN 45" as prose; a
    # drawing needs a number.
    #
    # THE CONVENTION, stated once here because every consumer depends on
    # it: `yard_line` is 0-100 measured from the HOME team's own goal
    # line, so 0 is home's end zone, 50 is midfield, 100 is the away end
    # zone. That is NOT how anyone says it out loud ("the DEN 45" is
    # ambiguous until you know whose 45), and it is not how the feed
    # states it either — the parse resolves the side and converts. It is
    # what the art needs: the field is drawn left-to-right with the home
    # end zone on the left, so x is a straight function of this number.
    yard_line: Optional[float] = None     # NFL/CFB: 0-100 from home's goal
    possession: str = ""                  # NFL/CFB: team abbr with the ball
    # WHERE IT IS ON (Ethan, 2026-10-07: "a 'watch' button … whatever
    # streaming service is hosting that game"). `tv` is the national
    # television and streaming carriers the feed names, in its order;
    # `tv_local` the home- and away-market ones. Names as the feed spells
    # them ("CBS", "Prime Video", "Peacock"); the page maps a name to the
    # service that streams it. None when the feed said nothing, which is
    # a different fact from an empty list.
    tv: Optional[list] = None
    tv_local: Optional[list] = None
    # EACH SIDE'S TIMEOUTS LEFT (Ethan, 2026-11-16: "Add so we can see how
    # many timeouts each team has"): {"home": n, "away": n}, football only,
    # from the scoreboard's situation block while the game is on. None when
    # the feed did not give both, which the page draws as nothing at all.
    timeouts: Optional[dict] = None


def live_to_dict(live) -> Optional[dict]:
    """Serialize a LiveStatus for the pipeline JSON (None stays None)."""
    if live is None:
        return None
    return {
        "state": live.state,
        "home_score": live.home_score,
        "away_score": live.away_score,
        "period": live.period,
        "clock": live.clock,
        "detail": live.detail,
        "start_time": live.start_time,
        "outs": live.outs,
        "bases": live.bases,
        "balls": live.balls,
        "strikes": live.strikes,
        "yard_line": live.yard_line,
        "tv": live.tv,
        "tv_local": live.tv_local,
        "possession": live.possession,
    }


@dataclass
class Game:
    home: str
    away: str
    weather: Weather
    injuries: list[Injury] = field(default_factory=list)
    date: str = ""               # game date, YYYY-MM-DD
    kickoff: str = ""            # kickoff time (nflverse "HH:MM" ET, or ISO)
    spread: float = 0.0          # home spread; negative = home favored
    total: float = 44.0
    #: WHETHER THE TWO NUMBERS ABOVE ARE FACTS OR PLACEHOLDERS, and this
    #: is the `Weather.measured` lesson on the game lines.
    #:
    #: nflverse fills `total_line` and `spread_line` only AFTER a game is
    #: played, exactly as it does temp and wind — so every game on a
    #: FORWARD board arrives without them and takes the defaults above.
    #: 44.0 is a plausible NFL total and 0.0 is a legitimate pick'em, so
    #: neither is a sentinel: nothing downstream could tell a real 44
    #: from a missing one.
    #:
    #: Two guards were written to ask exactly that question and could not:
    #:
    #:   pipeline._td_board   `if not g.total` — 44.0 is truthy, so the
    #:                        "no line" branch never fired and the
    #:                        touchdown board priced every unposted game
    #:                        off an implied 22.0 points a side
    #:   matchup             `if coef and game.total` — same, and with
    #:                        TOTAL_BASELINE at 44.6 the fabricated 44.0
    #:                        is not even neutral: it applied a silent
    #:                        +0.6% to every rushing projection, under
    #:                        the 2% threshold that would have printed a
    #:                        reason saying so
    #:
    #: Ethan, 2026-09-03: "make sure we are using real numbers and lines
    #: for the sports books. Getting the wrong numbers can fuck our picks
    #: bad."
    #:
    #: The defaults stay, because the arithmetic paths need a number and
    #: a mid-range total is the right prior. Everything that treats the
    #: number as the MARKET's opinion checks this first.
    total_measured: bool = False
    spread_measured: bool = False

    #: THE ONE QUESTION, asked in one place. A number is the market's if
    #: the source said so OR if a book's two prices are sitting on it —
    #: attached odds ARE the evidence, and requiring the flag on top of
    #: them would refuse every path that builds a priced game directly
    #: (the backtests and half the fixtures do exactly that).
    @property
    def total_is_posted(self) -> bool:
        return bool(self.total_measured
                    or (self.total_over_odds and self.total_under_odds))

    @property
    def spread_is_posted(self) -> bool:
        return bool(self.spread_measured
                    or (self.spread_home_odds and self.spread_away_odds))
    roof: str = ""               # dome | closed | outdoors | open (raw nflverse)
    surface: str = "grass"       # grass | fieldturf | ... (drives stadium color)
    live: Optional[LiveStatus] = None
    # Schedule circumstance (engine/fatigue.py). Days since each team last
    # played — 4 is a Thursday short week, 13+ is off a bye — plus whether
    # the game is at a neutral site, which for the NFL means an
    # international trip. 0 = not known (a slate built without schedule
    # rows), which the fatigue layer reads as "say nothing".
    home_rest: int = 0
    away_rest: int = 0
    neutral_site: bool = False
    #: A playoff game by the schedule's own word (engine/playoffbacks).
    playoff: bool = False
    #: The schedule's stadium name — how a neutral site (Rio, London,
    #: Munich) finds its own weather (engine/nflwx.venue_coords).
    venue: str = ""
    # Moneyline: American odds per side (0 = not offered) and a team strength
    # rating in net points/game vs league average (0 = average). Drives the
    # game-level moneyline model in engine/gamebets.py.
    home_ml: int = 0
    away_ml: int = 0
    #: WHICH BOOK is posting each of those prices. The price we publish is
    #: the best across the books we request, and for three weeks it was
    #: published as "best" — a number a reader could not check against
    #: anything. Ethan, 2026-09-08: "I don't want you too stop working
    #: until we display the right lines and prices the books show." A
    #: price with a book's name on it is a price they can open their phone and
    #: verify; a price without one is a claim.
    home_ml_book: str = ""
    away_ml_book: str = ""
    #: …AND THE SAME FOR THE OTHER TWO GAME MARKETS. The moneyline was
    #: what Ethan reported, so it was named first; the spread and the
    #: total were still publishing a shopped price under no name at all,
    #: which is the identical defect one market over. Keyed by side: the
    #: spread by team abbreviation (a spread card is one team's), the
    #: total by over/under. Empty when no book posted that side AT THE
    #: PUBLISHED LINE — the parsers fall back to -110 there, and a made-up
    #: price must not be given a real book's name.
    home_spread_book: str = ""
    away_spread_book: str = ""
    total_over_book: str = ""
    total_under_book: str = ""
    #: P(home) implied by the market, de-vigged from REAL two-sided pairs
    #: — the median across the books that quote both sides, not the
    #: shopped pair we publish as the price. 0.0 = not computed, and the
    #: pricer then de-vigs the shopped pair exactly as it always did.
    #: See `oddsapi.consensus_h2h_fair` for what the difference is worth,
    #: measured.
    home_ml_fair: float = 0.0
    # The sharp reference book's own two-sided prices (0 = not quoted) — the
    # fair-value anchor, never a price to take.
    sharp_home_ml: int = 0
    sharp_away_ml: int = 0
    sharp_total: float = 0.0
    sharp_total_over_odds: int = 0
    sharp_total_under_odds: int = 0
    sharp_spread: float = 0.0
    sharp_spread_home_odds: int = 0
    sharp_spread_away_odds: int = 0
    #: HOW OLD THE PAYLOAD THAT PRICED THIS GAME WAS, in seconds, at the
    #: moment its markets were attached — and which pull it came from
    #: ("event", the per-event props payload; "board", the cheap
    #: whole-slate game-lines pull). None and "" when nothing priced it.
    #:
    #: Ethan, 2026-09-08, third report of wrong moneylines: "We need to
    #: find the problem with that because it continues to happen ... this
    #: could be our issue with not showing picks and shit bc we are
    #: pulling the wrong lines." The problem was that a price carried no
    #: age at all. `oddsapi._request` serves a cached payload at ANY age
    #: by design — that is the free tier's whole point — so a price from
    #: a pull days ago and a price from four minutes ago arrived in the
    #: same field, looked identical to every reader, and the board-level
    #: `priced_at` stamp dates the last PULL rather than the payload each
    #: game was actually filled from. There was no fact anywhere that
    #: could tell an old price from a wrong one.
    price_age_s: float | None = None
    priced_from: str = ""
    #: The same for the PLAYERS' prices in this game, which come off the event's own payload
    #: (`oddsapi.player_price_stamp`): the stamp above is the whole-slate pull's as soon as that one is newer.
    props_age_s: float | None = None
    #: True when the price is OLDER than the freshness ceiling but still
    #: inside the show ceiling — a real quote that may have moved. The
    #: row goes on the page carrying its age; nothing may present it as a
    #: current recommendation. See `oddsapi.MAX_GAME_PRICE_SHOW_AGE` for
    #: why showing-and-labelling beats refusing.
    price_stale: bool = False
    #: Players the books priced in the previous pull and have since taken
    #: down, before kickoff (engine/pricedplayers) — Zay Flowers,
    #: 2026-09-26. The matchup scan gives them no read and says so.
    pulled_players: list = field(default_factory=list)
    #: Every player a book had a price on in the newest look, and when that look was (engine/hoopsdown).
    priced_players: list = field(default_factory=list)
    priced_at: float | None = None
    home_rating: float = 0.0
    away_rating: float = 0.0
    # Offense/defense split (points scored / allowed vs league baseline) for the
    # totals model, and the book prices for the total (O/U) and the spread.
    home_off: float = 0.0
    home_def: float = 0.0
    away_off: float = 0.0
    away_def: float = 0.0
    # 0 = NOT OFFERED, the same convention `home_ml` above already uses
    # and the reason it is the only game market that never had this bug.
    #
    # These defaulted to -110, which is indistinguishable from a book
    # actually quoting -110. A game whose total no book had posted was
    # therefore priced against a fabricated price beside `total`'s own
    # fabricated 44.0 — and `has_market`, the flag
    # `ledger.journal_skip_reason` uses to refuse a proxy-priced bet, was
    # never set on a game bet at all, so nothing downstream could tell.
    total_over_odds: int = 0
    total_under_odds: int = 0
    spread_home_odds: int = 0
    spread_away_odds: int = 0
