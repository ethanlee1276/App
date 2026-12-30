"""Odds request budgeting — poll as fast as the plan safely allows.

Refreshing odds is the one expensive thing this app does. A full MLB slate costs
roughly one request per game per refresh, so naive "poll every 90 seconds"
spends ~640 requests an hour — and The Odds API's free tier is **500 per
month**. Left unchecked, an evening of live tracking silently burns the whole
allowance and the board goes stale with no explanation.

So instead of a fixed interval, this module answers a different question:
*given what's left and how long it has to last, how often can we afford to
refresh right now?* It

* records the ``x-requests-remaining`` header the API returns on every call,
  so the budget tracks the real account rather than a guess;
* spreads what remains over the days left in the billing month, holding back a
  reserve so the quota never hits zero mid-evening;
* spends the daily allowance only on games worth refreshing — in-play and
  starting soon — because a game tomorrow doesn't need a new price every minute.

Scores are deliberately *not* budgeted: the MLB and ESPN feeds are free and
unlimited, so live scores can refresh far more often than odds. Keeping the two
on separate cadences is what makes live tracking affordable.

Standard library only.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import time
from dataclasses import dataclass, asdict, field
from pathlib import Path

from . import wholefile

STATE_PATH = Path(__file__).parent.parent / "data" / "cache" / "odds_budget.json"

# Never spend below this many CREDITS — leaves real room for manual pricing
# and the end of the month. (Was 25 back when a refresh cost a handful of
# credits; a full-slate pull bills ~60-120, so 25 was no reserve at all.)
RESERVE = 500
# Assume a free plan until the API tells us otherwise.
ASSUMED_MONTHLY = 500

# The API bills per MARKET per region, not per request: one event-odds call
# asking for ~7 markets costs ~7 credits, not 1. The pacer once counted
# "requests" while the meter counted credits — an invisible 4-8x overspend
# that burned 19k of a 20k plan in a day. Every affordability estimate now
# multiplies the event count by this.
#
# THE GENERIC PRICE, and since 2026-09-07 not every league's. The NFL's
# event call asks for twelve markets — the four player markets, the
# anytime-TD market, three game markets, and the four alternate ladders
# (`oddsapi.ALT_ODDS_TO_MARKET`) Ethan chose over a thinner pull:
# "whatever gives us props and picks every single day". Metering that
# pull at eight would authorise two thirds of what gets spent, the exact
# failure this constant exists to end; metering baseball at twelve would
# refuse pulls the month can afford. So the price is per league:
# `credits_per_event(sport)` below, this constant for any league not
# listed there.
CREDITS_PER_EVENT = 8

#: Leagues whose event call costs more than the generic eight. College
#: is not here because it states its own price outright
#: (cfb_build.CREDITS_PER_EVENT, passed as ``credits``).
#: NFL: four main lines, four alternate ladders, the scorer market and
#: the game markets. This went to thirteen on 2026-09-10 when
#: `player_pass_tds` joined the request, and back to twelve the same
#: afternoon when that key was rolled back — see the incident note in
#: `sources.oddsapi`. The rule the number follows is unchanged: one
#: credit per market per region per event, so this counts what the
#: request actually asks for and nothing it does not.
#: Thirteen again since 2026-09-15: the key is back on the request,
#: behind `oddsapi.fetch_event_odds`'s drop-and-retry guard.
#: Baseball: five player markets, three ladders (2026-09-15, see
#: `oddsapi.MLB_ALT_ODDS_TO_MARKET`) and the three game markets.
#: Hoops: five player markets, five ladders (`oddsapi.HOOPS_ALT_ODDS_TO_MARKET`)
#: and the three game markets. The NBA's is sixteen since 2026-10-13: points
#: + rebounds, points + assists and rebounds + assists (`oddsapi.
#: NBA_ODDS_TO_MARKET`; Ethan's call in runbook H). The WNBA's stays thirteen.
#: Sixteen since 2026-09-27: pass attempts, completions and carries joined
#: the request (`oddsapi.VOLUME_ODDS_KEYS`), measured before bought.
#: Seventeen since 2026-10-05: interceptions thrown
#: (`oddsapi.PASS_INT_ODDS_KEY`, engine/passint).
#: Twenty-two since 2026-10-10: pass + rush yards, rush + rec yards,
#: kicking points, field goals and tackles + assists
#: (`oddsapi.NEW_PROP_ODDS_KEYS`), measured before bought.
#: Twenty-five since 2026-10-12: the alternate ladders for pass attempts,
#: completions and rush + rec yards (`oddsapi.NFL_ALT_ODDS_KEYS`; Ethan,
#: asked whether to buy them: "yes").
#: The NBA's is nineteen since 2026-10-14: steals, blocks and turnovers
#: (`oddsapi.HOOPS_COUNT_ODDS_TO_MARKET`; Ethan: "Do 1-7 and the ones we
#: download but don't use"). The WNBA's stays thirteen.
#: UFC's is ONE (2026-10-21, the month's plan): `ufc_build` asks each
#: fight for the head-to-head market alone, off the free events list, and
#: was metered at the generic eight — a card priced at eight times its cost
#: against a slice of the day sized for the real one.
#: The NFL's is twenty-six since 2026-10-31: the first-touchdown market
#: (`oddsapi.FIRST_TD_ODDS_TO_MARKET`; Ethan: "I only want our long shot
#: picks to be stuff like ... first touchdown score for NFL").
#: The NBA's is twenty since 2026-10-31: the first-basket market
#: (`oddsapi.FIRST_BASKET_ODDS_TO_MARKET`; Ethan: "first basket score for NBA").
#: The NBA's double-double and triple-double markets (2026-12-07, `oddsapi.DOUBLES_ODDS_TO_MARKET`; Ethan: "long
#: shots for NBA ... triple double or double double ... +300 and up") are not in that twenty: they ride only a game's
#: pulls inside its last six hours (`oddsapi.LATE_HOURS`), about one pull a game, two credits on it. Averaged over the
#: day's pulls that is half a credit a game, and the month's plan at 20.5 funds every league as at 20 (measured on
#: December to March); at 22 on every pull December's college basketball would have fallen to 88% of its plan.
#: The NBA's three markets on trial (2026-12-14, `oddsapi.HOOPS_TRIAL_ODDS_TO_MARKET`: field goals made, free throws
#: made, steals + blocks) ride the same near-tip pulls and are not in the twenty either: up to three credits on about
#: one pull a game, billed only where a book posted them, against a measured bill of 19.6 a call (the heartbeat's
#: `odds_bill`, 14 December: 746 credits on 38 NBA calls, the doubles included). Read the bill again after their first
#: week; a market FanDuel and DraftKings do not post goes, as a failed one does (`livebar.failed`).
#: College basketball's is thirteen (2026-11-13): the WNBA's request — five
#: player markets, their five ladders and the three game markets — under
#: the NCAA's key (`oddsapi.SPORT_CONFIG["cbb"]`). A college night is 60 to
#: 150 games; the pull buys only the count `affordable_events` pays for, the
#: games the books are likeliest to have priced first (`cbbteams.priority`).
#: The NFL's is twenty-seven since 2026-12-29: the ladder on a back's carries (`oddsapi.NFL_ALT_ODDS_KEYS`). One credit a
#: game a call: 17 NFL calls in the 24 hours to that morning (the heartbeat's `odds_bill`, 433 credits), so 17 more, and
#: about 600 in a full month of the plan's NFL money (engine/oddsplan, about 19,000 of the 100,000).
EVENT_CREDITS = {"nfl": 27, "mlb": 11, "nba": 20, "wnba": 13, "nhl": 12, "ufc": 1, "cbb": 13}


#: A GAME PRICED AT WHAT THE FEED BILLS FOR IT (step AER, 25 November 2026). The odds feed bills a game-by-game call
#: for the markets the books have posted, not the ones asked for: on the heartbeat's first `odds_bill` (24 November,
#: 7:10 PM ET) college basketball's last 30 calls billed 271 credits where its 13 a game said 390, 8 for half of them
#: and 3 for a game with no player prop posted. Priced at 13, its pulls were planned and metered at about half again
#: what they cost, which is the room Ethan's decision A asked for ("A, yes more"). A league named here is priced at the
#: average its last MEASURED_DAYS days of billed calls came to (rounded up, from MEASURED_MIN_CALLS of them), never
#: above its table price; with fewer calls, at the table, as before.
MEASURED_LEAGUES = frozenset({"cbb"})
MEASURED_DAYS = 7
MEASURED_MIN_CALLS = 20
#: How long one read of the ledger answers for a league's measured price, in one process.
MEASURED_EVERY_S = 600
_MEASURED: dict = {}


def measured_price(sport: str | None, rows: list | None = None, now: float | None = None) -> int | None:
    """The average credits the API billed this league's game-by-game calls over the last MEASURED_DAYS days, rounded
    up; None with fewer than MEASURED_MIN_CALLS of them. Never raises."""
    try:
        now = time.time() if now is None else float(now)
        got = event_bills(rows, since=now - MEASURED_DAYS * 86400).get(budget_sport(sport)) or {}
        calls = int(got.get("calls") or 0)
        if calls < MEASURED_MIN_CALLS:
            return None
        return max(1, -(-int(got.get("billed") or 0) // calls))
    except Exception as exc:                                 # noqa: BLE001
        # None is also a quiet week's answer (the table price either way), so a failure says so in the log.
        print(f"  ⚠️  {budget_sport(sport) or sport} measured price not read ({type(exc).__name__}: {exc})")
        return None


def credits_per_event(sport: str | None = None) -> int:
    """What ONE event-scoped call costs this league, in credits: its table price, or for a league priced at its bill
    (MEASURED_LEAGUES) the measured one when it is lower (`measured_price`, read again every MEASURED_EVERY_S)."""
    league = budget_sport(sport)
    table = int(EVENT_CREDITS.get(league, CREDITS_PER_EVENT))
    if league not in MEASURED_LEAGUES:
        return table
    now = time.time()
    hit = _MEASURED.get(league)
    if hit is None or now - hit[0] >= MEASURED_EVERY_S:
        hit = (now, measured_price(league, now=now))
        _MEASURED[league] = hit
    return table if hit[1] is None else min(table, int(hit[1]))
# Live pricing may plan to spend only this share of what's left this month;
# the rest stays for harvests, probes, and just-in-case.
LIVE_SHARE = 0.5
# Hard floor between paid refreshes no matter how much quota remains — with
# cached prices persisting on the board, more frequent re-pricing buys
# almost nothing.
MIN_REFRESH_GAP = 15 * 60
# Starvation mode: when the daily allowance can't cover a single refresh but
# the month's balance still can, allow one paid pull this often to seed the
# cache with the day's real prices.
SPARSE_INTERVAL = 12 * 3600


@dataclass
class BudgetState:
    # The POOL, not one plan. With more than one key attached this is the sum
    # of what every unspent key has left — the pacer is deciding whether the
    # operation can afford a pull, and the operation can afford it if any key
    # can pay for it.
    remaining: int = ASSUMED_MONTHLY
    used: int = 0
    last_refresh_ts: float = 0.0
    last_seen_iso: str = ""
    # Which touchpoint each sport has already been served today, as
    # "YYYY-MM-DD:HH" in the touchpoint zone. Per sport, because a slate
    # each is the point — MLB taking the noon window must not spend NFL's.
    sport_touchpoint: dict = field(default_factory=dict)
    # Set when an AUTHORIZED paid pull never got an API response (network
    # blip, host down): a short cooldown before retrying, instead of
    # counting a pull that spent nothing as the day's spend.
    retry_after_ts: float = 0.0
    # THE SAME COOLDOWN, PER SPORT. The single flag above paused EVERY
    # lane: the UFC lane was authorised each cycle, found no card in the
    # events list, bought nothing, and the quota stamp did not move — so
    # "never reached the API" was armed for five minutes, every five
    # minutes, and NFL, college and baseball were each told to wait on a
    # fight that was not happening (droplet, 2026-09-14). A lane's failed
    # attempt now pauses that lane; the field above is kept for callers
    # that pace without a sport.
    retry_after: dict = field(default_factory=dict)
    # Per-sport refresh stamps. The single global clock starved NFL: the
    # launcher checks MLB first each cycle, MLB's pull reset the clock, and
    # NFL's "waited" never grew past a cycle — so once football starts, the
    # NFL board would never get a paid pull of its own. The credit BUDGET
    # stays shared (it's one API plan); only the pacing clock splits.
    sport_last_refresh: dict = field(default_factory=dict)
    # Per-key quota, keyed by a short fingerprint rather than the key itself —
    # this file is not a place to write a secret, even a gitignored one.
    # {fingerprint: {"remaining": int, "used": int, "spent_ts": float}}
    keys: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    def retry_ts(self, sport: str | None) -> float:
        """When this lane may try a paid pull again (0 = now)."""
        if sport is None:
            return self.retry_after_ts
        return float(self.retry_after.get(sport, 0.0))

    def sport_ts(self, sport: str | None) -> float:
        """The pacing stamp for one sport (global clock when sport unknown)."""
        if sport is None:
            return self.last_refresh_ts
        return float(self.sport_last_refresh.get(sport, 0.0))


def load(path: Path | str | None = None) -> BudgetState:
    path = Path(path or STATE_PATH)
    if not path.is_file():
        return BudgetState()
    try:
        raw = json.loads(path.read_text())
        per_sport = {}
        for k, v in (raw.get("sport_last_refresh") or {}).items():
            try:
                per_sport[str(k)] = float(v)
            except (TypeError, ValueError):
                continue
        touch = {}
        for k, v in (raw.get("sport_touchpoint") or {}).items():
            if isinstance(v, str):
                touch[str(k)] = v
        legacy = float(raw.get("last_refresh_ts", 0.0))
        if not per_sport and legacy > 0:
            # Upgrading a pre-split state file: every paid pull to date was
            # MLB's (NFL was the starved sport — that's why this exists), so
            # the legacy clock is MLB's clock. Without this seed MLB would
            # double-pull the moment the upgrade lands.
            per_sport = {"mlb": legacy}
        state = BudgetState(
            remaining=int(raw.get("remaining", ASSUMED_MONTHLY)),
            used=int(raw.get("used", 0)),
            last_refresh_ts=legacy,
            last_seen_iso=str(raw.get("last_seen_iso", "")),
            retry_after_ts=float(raw.get("retry_after_ts", 0.0)),
            retry_after={str(k): float(v) for k, v in
                         (raw.get("retry_after") or {}).items()
                         if isinstance(v, (int, float))},
            sport_last_refresh=per_sport,
            sport_touchpoint=touch,
            keys={str(k): dict(v) for k, v in (raw.get("keys") or {}).items()
                  if isinstance(v, dict)},
        )
        # The headline is DERIVED, so re-derive it on every read. The
        # stored number is whatever the last paid pull summed; after a key
        # rotation it keeps a dead key's ghost in the pool until some pull
        # happens to rewrite it — and the pacer spends against this number.
        if state.keys:
            state.remaining = _pool_remaining(state)
        return state
    except (ValueError, OSError, TypeError):
        return BudgetState()


def save(state: BudgetState, path: Path | str | None = None) -> None:
    path = Path(path or STATE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    wholefile.put(path, json.dumps(state.to_dict(), indent=2))


# --- the spend ledger --------------------------------------------------------
# "What burned twenty thousand credits?" should be a question with an answer,
# not an archaeology exercise. Ethan's plan emptied and the only evidence was
# a cumulative counter and a directory of cache files with useful timestamps
# and no prices on them. Every paid call appends one line here instead.
SPEND_LOG = STATE_PATH.parent / "odds_spend.jsonl"

#: Every authorisation verdict the launcher reaches, whether it printed
#: it or not. Ethan's box, 2026-09-05: college bought 63 board pulls and
#: zero player-quote pulls on its biggest Saturday, and NOTHING said why
#: — the refresh loop runs quiet, so the reasons were never printed, and
#: the journal held only web requests. A budget that can decline all day
#: has to leave a record a person can read back the next morning.
DECISIONS_LOG = STATE_PATH.parent / "odds_decisions.jsonl"
DECISIONS_KEEP = 4000

# What one call costs, by kind. The API bills per market per region, so a live
# event call asking for eight markets is eight credits. Historical calls are
# billed at a large multiple — harvest_odds.py's own note says a full-market
# historical call has MEASURED at 35-40, which is where the money went.
CREDIT_COST = {"live_event": 8, "live_board": 8, "live_events": 1,
               "hist_event": 38, "hist_events": 10}

#: THE HARVEST'S OWN KINDS — `/historical/` calls, named by
#: `oddsapi._classify`. They buy CLOSING lines for games that are already
#: over, so a bet can be graded against the number it should have got.
#:
#: WHY THEY ARE NAMED HERE. The day's ceiling in `should_refresh` paces
#: the board pull: "the ceiling never blocks the day's FIRST pull; it
#: stops the second, third and fortieth." It metered that promise against
#: every credit the league spent, and the harvest is not a board pull —
#: it spends without asking this ceiling and then counts against it. One
#: lane writing to a meter it never reads.
#:
#: Measured on the droplet, 2026-09-10, baseball:
#:
#:     ceiling                  136 credits (9.3% of the day)
#:     hist_event  ×9           225
#:     hist_events ×1            10
#:     live_* (the board)         0
#:     board pulls authorised     0 in 24h, against 235 holds
#:     "today's odds budget is spent for this slate (235 of 136
#:      credits; a pull costs 48)"
#:
#: The harvest alone was 173% of the day's allowance, so the board pull —
#: 48 credits, affordable twice over — was refused before it ever asked.
#: For sixty-five hours, which is past the 48h show ceiling, so every one
#: of the 290 props fell back to a proxy line and BOTH boards emptied.
#: Ethan, that evening: "We haven't been getting any edge bets or most
#: likely bets for mlb for a while now."
#:
#: Football never noticed: its ceiling is four times baseball's and its
#: harvest is small, so the same rule has been broken all season for the
#: one league that could not absorb it.
#:
#: EXCLUDED BY NAME, NOT BY A POSITIVE LIST, so a kind added later counts
#: against the ceiling until somebody decides otherwise. That errs toward
#: under-spending, which is the direction this module already prefers.
#:
#: THE MONTH'S GUARD IS UNTOUCHED. `RESERVE` and the balance refusal above
#: still bound every credit; this only stops one lane's spend from
#: silently disabling another's.
HARVEST_KINDS = frozenset({"hist_event", "hist_events", "hist_board"})

#: THE SLIP LANE IS NOT THE BOARD'S EITHER. An uploaded parlay slip buys a
#: fresh price for its own legs (`slipodds`, "slip_event") — and the first
#: build counted those credits against the league's daily ceiling, so a
#: busy afternoon of uploads could refuse that league's next board pull.
#: Ethan, 2026-10-14: "make it so it doesn't run through our budget". So
#: the ceiling skips the lane, and the lane spends only what the month can
#: spare (`spare_credits`) under its own small daily cap. The ledger still
#: writes every credit; a report about a league's spend still counts them.
SLIP_KINDS = frozenset({"slip_event"})


def log_spend(kind: str, sport: str = "", credits: int | None = None,
              detail: str = "", path: Path | str | None = None, **extra) -> None:
    """Append one paid call to the ledger. Never raises — accounting must not
    be able to break a fetch. ``extra`` rides on the row (the request path
    adds `est`, `billed` and `used`: see `billing_check`)."""
    try:
        f = Path(path or SPEND_LOG)
        f.parent.mkdir(parents=True, exist_ok=True)
        row = {"ts": time.time(),
               "iso": _dt.datetime.now().isoformat(timespec="seconds"),
               "kind": kind, "sport": sport,
               "credits": int(credits if credits is not None
                              else CREDIT_COST.get(kind, 1)),
               "detail": detail[:120]}
        row.update({k: v for k, v in extra.items() if v is not None})
        with f.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
    except Exception:
        pass


def billing_check(rows: list | None = None, since: float | None = None) -> dict:
    """What the API billed beside what this module priced the same calls
    at — the ledger rows that carry both (every live call from 2026-10-30,
    when the request path began booking `x-requests-last`).

    ``{"calls", "billed", "est", "by_kind": {kind: [calls, billed, est]}}``.
    Billed over est is how far every price here (`EVENT_CREDITS`, the
    plan's tables, the harvest's cap) is from the API's: 1.0 when they
    agree. The month's numbers said ~1.8 (99,400 used, ~55,000 booked).
    """
    rows = read_spend() if rows is None else rows
    out = {"calls": 0, "billed": 0, "est": 0, "by_kind": {}}
    for r in rows:
        if not r.get("billed") or "est" not in r:
            continue
        if since is not None and float(r.get("ts", 0) or 0) < since:
            continue
        try:
            billed, est = int(r.get("credits", 0) or 0), int(r.get("est", 0) or 0)
        except (TypeError, ValueError):
            continue
        out["calls"] += 1
        out["billed"] += billed
        out["est"] += est
        k = out["by_kind"].setdefault(str(r.get("kind", "") or "?"), [0, 0, 0])
        k[0], k[1], k[2] = k[0] + 1, k[1] + billed, k[2] + est
    return out


def bill_line(check: dict, span: str = "last 24h") -> str:
    """The check in one line for the plan's report ("" with nothing billed)."""
    if not check.get("calls"):
        return ""
    est, billed = int(check.get("est", 0)), int(check.get("billed", 0))
    ratio = f" ({billed / est:.1f}×)" if est > 0 else ""
    return (f"  the API's own bill, {span}: {billed:,} credits for {check['calls']} "
            f"call(s) we priced at {est:,}{ratio}")


#: THE ODDS FEED'S OWN BILL FOR A GAME, BY LEAGUE (step AEM, 24 November 2026), for the heartbeat
#: (launch._odds_bill_public, "odds_bill"). Ethan's decision A that day, "yes more" college games priced, turns on
#: what one more game really costs, and our price table (`EVENT_CREDITS`) is a model of it: the API states each
#: call's cost (`x-requests-last`, booked on the ledger since 30 October), and whether a game the books post no
#: player prop on bills as much as one they do is on the ledger alone. The game-by-game calls only.
EVENT_KINDS = frozenset({"live_event"})


def event_bills(rows: list | None = None, since: float | None = None) -> dict:
    """{league: {"calls", "billed", "est", "each": {credits: calls}}}: each league's game-by-game calls that carry
    the API's own bill (`billing_check`'s rows), the credits it billed, what we priced them at, and how many calls
    billed each amount. Counts only; never raises, {} with none."""
    try:
        rows = read_spend() if rows is None else rows
        out: dict = {}
        for r in rows:
            if not isinstance(r, dict) or not r.get("billed") or "est" not in r or r.get("kind") not in EVENT_KINDS:
                continue
            if since is not None and float(r.get("ts", 0) or 0) < since:
                continue
            try:
                billed, est = int(r.get("credits", 0) or 0), int(r.get("est", 0) or 0)
            except (TypeError, ValueError):
                continue
            s = out.setdefault(budget_sport(str(r.get("sport") or "")) or "?",
                               {"calls": 0, "billed": 0, "est": 0, "each": {}})
            s["calls"] += 1
            s["billed"] += billed
            s["est"] += est
            s["each"][str(billed)] = s["each"].get(str(billed), 0) + 1
        return out
    except Exception as exc:                                 # noqa: BLE001
        # {} is a quiet day's answer too (no game calls), so a failure says so in the log.
        print(f"  ⚠️  the odds bill was not read ({type(exc).__name__}: {exc})")
        return {}


def read_spend(path: Path | str | None = None) -> list[dict]:
    rows = []
    f = Path(path or SPEND_LOG)
    if not f.is_file():
        return rows
    for line in f.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


_TODAY_CACHE: dict = {}


def budget_sport(sport: str | None) -> str:
    """The sport whose MONEY a pacing lane spends.

    A lane is not always a sport. The cheap game-lines tiers pace on their
    own clocks ("nfl_lines", "cfb_lines") so a three-credit pull cannot
    reset the clock a hundred-credit one is waiting on — but they spend the
    same sport's budget, and the ledger records them under the sport,
    because that is whose money it is.
    """
    s = str(sport or "")
    return s.split("_", 1)[0] if s.endswith("_lines") else s


def spent_today(now: float | None = None,
                path: Path | str | None = None,
                sport: str | None = None,
                exclude: frozenset | set | None = None) -> int:
    """Credits already spent today, from the ledger every paid call writes.

    ``sport`` NARROWS IT TO ONE LEAGUE'S SPEND, and omitting it where a
    per-sport budget is being checked is a bug with a name.

    ``exclude`` DROPS WHOLE LANES from the total — see HARVEST_KINDS. A
    report about what a league spent wants every credit; the ceiling that
    paces the board pull wants the credits that ceiling actually governs.
    Omitting it keeps the whole-ledger answer, which is what every caller
    but that one ceiling wants.

    The cap compares this against `daily_allowance` times the sport's
    SHARE — one league's slice of the day. Summing every league's spend
    against one league's slice meant the first sport to pull each morning
    ate the whole board's ceiling: the launcher runs MLB first, MLB spends
    ~128 credits, and NFL and college were then metered at 128-against-26
    and declined for the rest of the day, every day. Ethan, 2026-09-03:
    "we still do not show any cfb props or best bets or anything and there
    is games today."

    The numerator and the denominator have to describe the same thing.

    THE CEILING THE PACER NEVER HAD. `daily_allowance` only ever derived a
    CADENCE — `should_refresh` compared elapsed time against a gap and
    nothing anywhere compared the day's spend against the day's budget. So
    the three things that shorten the gap all spent ON TOP of the
    allowance rather than within it:

        PRIME_BURST = 3.0        x3 share inside the pre-game window
        active_hours compressed  14h -> hours-left-in-window, up to ~7x
        guaranteed touchpoints   bypass the gap entirely

    Measured on the droplet 2026-09-03: an authorised 1,280 credits/day
    against 6,859 actually spent, and a 72,225 balance projecting to run
    out on 13 September — Week 1 Sunday, the largest slate of the year,
    with the failure mode being hours-stale prices on the games people
    bet. Ethan's call, same day: a hard daily cap.

    Cached on (mtime, size) so a cycle that asks six times reads once.
    """
    now = now if now is not None else time.time()
    day = _dt.date.fromtimestamp(now).isoformat()
    want = budget_sport(sport)
    f = Path(path or SPEND_LOG)
    try:
        stamp = (f.stat().st_mtime, f.stat().st_size)
    except OSError:
        return 0                      # no ledger yet: nothing spent
    # …AND THE KINDS ARE PART OF THE KEY. Two callers now ask two
    # different questions of the same ledger — "what did this league
    # spend" and "what did its PACED lanes spend" — and a cache keyed on
    # the league alone would answer the second with the first, which is
    # the bug this parameter exists to fix, reintroduced one layer down.
    skip = frozenset(exclude or ())
    key = (day, want, skip)
    hit = _TODAY_CACHE.get(key)
    if hit and hit[0] == stamp:
        return hit[1]
    total = 0
    for r in read_spend(f):
        if str(r.get("iso", ""))[:10] != day:
            continue
        if skip and str(r.get("kind", "") or "") in skip:
            continue
        got = str(r.get("sport", "") or "")
        # UNATTRIBUTED SPEND COUNTS AGAINST EVERYONE, not against nobody.
        #
        # `_classify` reads the league off the cache filename and some
        # calls carry none — the key-ring probe writes `ring_test.json`,
        # and any future call named without a league token will do the
        # same. Filtering those out of every league's total would have
        # made the cap quietly weaker the more of them there were, and a
        # ledger of nothing but unattributed rows would switch the ceiling
        # off altogether while every test still passed.
        #
        # The money left the account; we only failed to learn whose. So it
        # is charged to whoever asks. That errs toward under-spending,
        # which is the correct direction for a guard whose failure mode is
        # an empty plan mid-season.
        if want and got and got != want:
            continue
        try:
            total += int(r.get("credits", 0) or 0)
        except (TypeError, ValueError):
            continue
    # Keyed by (day, sport): the same cycle asks for several leagues and
    # each needs its own answer. Only today's keys are ever wanted, so the
    # map is cleared whenever the day moves on.
    for k in [k for k in _TODAY_CACHE if k[0] != day]:
        _TODAY_CACHE.pop(k, None)
    _TODAY_CACHE[key] = (stamp, total)
    return total


def spend_by_day(rows: list[dict] | None = None,
                 path: Path | str | None = None) -> dict:
    """{date: {kind: [calls, credits]}} — the answer to "what spent it"."""
    out: dict = {}
    for r in (rows if rows is not None else read_spend(path)):
        day = str(r.get("iso", ""))[:10] or "?"
        kind = r.get("kind", "?")
        cell = out.setdefault(day, {}).setdefault(kind, [0, 0])
        cell[0] += 1
        cell[1] += int(r.get("credits", 0))
    return out


# --- the key ring ------------------------------------------------------------
def fingerprint(key: str) -> str:
    """A short, stable, non-reversible id for a key.

    The state file lives in a gitignored cache directory, which is not the
    same as being a safe place to write a secret. A fingerprint is enough to
    tell two keys apart and useless to anyone who reads it.
    """
    import hashlib
    return hashlib.sha256((key or "").encode("utf-8")).hexdigest()[:8]


# EVERY function here resolves STATE_PATH at CALL time, not in the
# signature. A default argument binds once, when the function is defined, so
# `path=STATE_PATH` cannot be redirected by reassigning the module attribute
# — which is exactly how a test (and a caller wanting a different state file)
# would try to redirect it, and it would silently keep writing to the real
# one. The same trap cost a whole test file its meaning earlier in this
# project; it is not a hypothetical.
#
# It was still live in nine signatures until the nightly sweep of
# 2026-10-12 measured where the suite writes: `load`, `save`,
# `record_quota`, `mark_refreshed`, `paid_pull_result`, `should_refresh`,
# `reset`, `key_report` and `summary` all bound it at definition, so
# test_odds_keyring.py — which sets `B.STATE_PATH` to a tempfile and then
# drives a full `_request` — wrote its fake quota into the REAL
# data/cache/odds_budget.json on whatever box ran the suite. The test
# still passed, because the half it ASSERTS (`key_is_spent(key, p)`) takes
# the path explicitly; only the half it WRITES escaped. That is the shape
# this trap always takes, and why the rule is the whole module now and not
# three functions. test_oddsbudget_paths.py pins it.
def key_state(key: str, path: Path | str | None = None) -> dict:
    return load(path or STATE_PATH).keys.get(fingerprint(key), {})


def key_is_spent(key: str, path: Path | str | None = None) -> bool:
    """True when this key has nothing left.

    A key that has never been used is NOT spent — unknown is not zero, and
    treating it as zero would refuse to try a key that might be full.
    """
    st = key_state(key, path or STATE_PATH)
    if st.get("spent_ts"):
        return True
    rem = st.get("remaining")
    return rem is not None and int(rem) <= 0


def mark_key_spent(key: str, path: Path | str | None = None) -> BudgetState:
    """Record that the API refused this key for want of credits."""
    path = path or STATE_PATH
    state = load(path)
    fp = fingerprint(key)
    entry = dict(state.keys.get(fp, {}))
    entry.update(remaining=0, spent_ts=time.time())
    state.keys[fp] = entry
    state.remaining = _pool_remaining(state)
    save(state, path)
    return state


def _pool_remaining(state: BudgetState) -> int:
    """What the whole ring has left.

    Keys we have never called contribute nothing to the sum — counting an
    unmeasured key as a full plan would let the pacer spend against credits
    that may not exist. The ring is still TRIED in full; only the arithmetic
    is conservative.

    And only keys in the CURRENT ring count at all. A rotated or re-typed
    key gets a new fingerprint, and the old fingerprint's last measurement
    sits in this state file forever — summing it counted a dead plan's
    ghost as live credits, which is how a drained 20k key plus a real ~19k
    balance read as "38,314 left". When the ring cannot be read (no keys in
    the environment), every stored key counts, because refusing to answer
    would zero the pacer for no reason.
    """
    try:
        from .sources.oddsapi import api_keys
        active = {fingerprint(k) for k in api_keys()}
    except Exception:                              # noqa: BLE001
        active = set()
    entries = state.keys
    if active:
        entries = {fp: v for fp, v in entries.items() if fp in active}
    known = [int(v.get("remaining", 0)) for v in entries.values()
             if v.get("remaining") is not None]
    return max(0, sum(known)) if known else state.remaining


def pool_remaining(path: Path | str | None = None) -> int:
    """The ring's live balance, recomputed at READ time.

    The stored headline is whatever the last paid pull computed — a reader
    consulting it after a key rotation repeats the stale sum until the next
    pull happens to rewrite it. Anything REPORTING a balance (the doctor,
    the audit) should ask this instead of ``state.remaining``.
    """
    return _pool_remaining(load(path or STATE_PATH))


def record_quota(remaining, used=None, path: Path | str | None = None,
                 key: str | None = None) -> BudgetState:
    """Store the quota the API just reported. Non-numeric values are ignored."""
    state = load(path)
    if key:
        fp = fingerprint(key)
        entry = dict(state.keys.get(fp, {}))
        try:
            entry["remaining"] = int(remaining)
            if int(remaining) > 0:
                entry.pop("spent_ts", None)
        except (TypeError, ValueError):
            pass
        try:
            entry["used"] = int(used)
        except (TypeError, ValueError):
            pass
        state.keys[fp] = entry
        save(state, path)
        state = load(path)
    try:
        state.remaining = int(remaining)
    except (TypeError, ValueError):
        return state
    try:
        state.used = int(used)
    except (TypeError, ValueError):
        pass
    # With a ring attached, the headline balance is the POOL. One key
    # reporting zero must not read as "the operation is out of credits" while
    # a second key sits untouched — that is the whole point of the ring, and
    # the pacer only ever looks at this number.
    if state.keys:
        state.remaining = _pool_remaining(state)
    state.last_seen_iso = _dt.datetime.now().isoformat(timespec="seconds")
    save(state, path)
    return state


def _claim_touchpoint(state: "BudgetState", sport: str | None,
                      ts: float) -> None:
    """Mark the touchpoint this pull sits in as served.

    Whatever authorised the pull claims the window — a pull the pre-game
    burst paid for still satisfies the 6pm touchpoint, because the point of
    a touchpoint is a fresh board at that hour, not a second purchase of
    prices the app already has.
    """
    stamp = touchpoint_due(state, sport, ts)
    if stamp:
        state.sport_touchpoint[sport or "_all"] = stamp
        # Keep the ledger from growing a row per sport per day forever.
        today = stamp.split(":")[0]
        for k in [k for k, v in state.sport_touchpoint.items()
                  if not str(v).startswith(today)]:
            state.sport_touchpoint.pop(k, None)


def mark_refreshed(ts: float | None = None, path: Path | str | None = None,
                   sport: str | None = None) -> None:
    state = load(path)
    t = ts if ts is not None else time.time()
    state.last_refresh_ts = t
    if sport:
        state.sport_last_refresh[sport] = t
    _claim_touchpoint(state, sport, t)
    save(state, path)


# How soon a paid pull that never reached the API may be retried. Short,
# because nothing was spent — but not every 60s cycle, so a dead host
# isn't hammered with 30s-timeout requests.
FAILED_PULL_RETRY_S = 5 * 60

#: A pull that landed but bought less than a real one costs waits this
#: long before the lane asks again. It asked every cycle before
#: 2026-09-25 (~9 minutes on the droplet): three credits a time, all day.
SHORT_PULL_RETRY_S = 60 * 60


def log_decision(lane: str | None, ok: bool, reason: str, credits: int | None = None,
                 path: Path | str | None = None, now: float | None = None,
                 **extra) -> None:
    """Append one verdict to the decisions ledger. Never raises."""
    try:
        f = Path(path or DECISIONS_LOG)
        t = now if now is not None else time.time()
        row = {"ts": round(t, 3), "iso": _dt.datetime.fromtimestamp(t).strftime("%Y-%m-%dT%H:%M:%S"),
               "lane": str(lane or "_all"), "ok": bool(ok), "reason": str(reason)[:300]}
        if credits is not None:
            row["credits"] = int(credits)
        row.update({k: v for k, v in extra.items() if v is not None})
        f.parent.mkdir(parents=True, exist_ok=True)
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        # Bounded: the loop reaches this several times a minute, all day.
        if f.stat().st_size > 1_500_000:
            lines = f.read_text(encoding="utf-8").splitlines()[-DECISIONS_KEEP:]
            wholefile.put(f, "\n".join(lines) + "\n")
    except Exception:                                        # noqa: BLE001
        pass


def decisions(path: Path | str | None = None, since: float | None = None,
              lane: str | None = None) -> list[dict]:
    """The ledger, oldest first, optionally since a time and for one lane."""
    f = Path(path or DECISIONS_LOG)
    out = []
    try:
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if since is not None and float(row.get("ts", 0)) < since:
                continue
            if lane is not None and row.get("lane") != lane:
                continue
            out.append(row)
    except OSError:
        pass
    return out


def paid_pull_result(before_seen_iso: str, path: Path | str | None = None,
                     now: float | None = None,
                     sport: str | None = None,
                     bought_enough: bool = True) -> bool:
    """Called after a paid pull ATTEMPT; returns whether it actually landed.

    "Landed" means the API answered — the quota stamp advanced past what it
    was before the attempt. Only then does the refresh clock stamp: a pull
    that never reached the API spent nothing, and counting it (the old
    behaviour stamped at authorization time) burned the day's one sparse
    pull on a network blip and stranded the board on stale prices for
    12 hours. Measured live on 2026-07-27: the 4:29pm window pull was
    authorized and stamped, no credits moved, and the next attempt was
    scheduled for 4:29am. A failed attempt now sets a short retry cooldown
    instead.
    """
    now = now if now is not None else time.time()
    state = load(path)
    landed = bool(state.last_seen_iso) and state.last_seen_iso != before_seen_iso
    if landed:
        if sport:
            state.retry_after.pop(sport, None)
        else:
            state.retry_after_ts = 0.0
        # A PULL THAT BOUGHT NOTHING DOES NOT RESET THE CLOCK. "Landed"
        # is the quota stamp moving, and the cheap board request inside
        # the same build moves it — so college's 6pm "full pull" on
        # 2026-09-05, which found every game kicked off and bought no
        # player quotes at all, stamped the clock the next full pull
        # waits on and claimed the touchpoint. The caller measures what
        # the build actually spent; below its expectation the sport's
        # clock and touchpoint are left alone, so the next cycle asks
        # again.
        #
        # BUT IT DOES WAIT BEFORE ASKING AGAIN. "Next cycle" was every
        # ~9 minutes, and each ask bought the three-credit lines again:
        # the droplet's journal, 2026-09-25, all day. An hour's cooldown
        # on the lane's own retry clock, not the refresh clock.
        if not bought_enough:
            if sport:
                state.retry_after[sport] = now + SHORT_PULL_RETRY_S
            save(state, path)
            return landed
        state.last_refresh_ts = now
        if sport:
            state.sport_last_refresh[sport] = now
        # The claim belongs HERE as much as in mark_refreshed: production
        # confirms its pulls through this function, so a touchpoint claimed
        # only there would never be claimed at all in the live app — and an
        # unclaimed window re-authorises every MIN_REFRESH_GAP for the whole
        # grace period, which is eight paid pulls where one was intended.
        _claim_touchpoint(state, sport, now)
    elif sport:
        state.retry_after[sport] = now + FAILED_PULL_RETRY_S
    else:
        state.retry_after_ts = now + FAILED_PULL_RETRY_S
    save(state, path)
    return landed


def days_left_in_month(today: _dt.date | None = None) -> int:
    """Days remaining in the billing month, counting today (never below 1)."""
    today = today or _dt.date.today()
    if today.month == 12:
        first_next = _dt.date(today.year + 1, 1, 1)
    else:
        first_next = _dt.date(today.year, today.month + 1, 1)
    return max(1, (first_next - today).days)


def daily_allowance(state: BudgetState | None = None,
                    today: _dt.date | None = None) -> int:
    """How many CREDITS live pricing may spend today.

    Only ``LIVE_SHARE`` of what's left (after the reserve) is on the table —
    "consume everything by month-end" is how a fresh plan dies in a day."""
    state = state or load()
    spendable = max(0, state.remaining - RESERVE) * LIVE_SHARE
    return int(spendable / days_left_in_month(today))


#: The full days whose spend `spare_credits` takes as the month's pace.
SPARE_DAYS = 7


def spare_credits(today: _dt.date | None = None, days: int = SPARE_DAYS,
                  path: Path | str | None = None,
                  state_path: Path | str | None = None) -> int:
    """Credits the month can spare: what the ring has left, less RESERVE,
    less what the rest of the month will spend at the last ``days`` full
    days' pace (every lane's credits, the slip lane's own included).

    Only a lane that must never cost the board anything asks this — the
    slip lane (SLIP_KINDS). Whatever it buys comes out of credits the
    month would otherwise end with, so the board's pace to month end is
    the same with it or without it.

    Errs toward nothing. Today is left out of the pace (half a day would
    understate it), and the rest of the month counts today as a whole day.
    A ledger younger than ``days`` is averaged over the days it covers; no
    ledger, or none before today, is no pace to judge by, and spares
    nothing.
    """
    today = today or _dt.date.today()
    rows = read_spend(path)
    first = min((str(r.get("iso", ""))[:10] for r in rows if r.get("iso")), default="")
    window = [(today - _dt.timedelta(days=i)).isoformat() for i in range(1, max(1, days) + 1)]
    covered = [d for d in window if first and d >= first]
    if not covered:
        return 0
    by_day = spend_by_day(rows)
    spent = sum(cell[1] for d in covered for cell in by_day.get(d, {}).values())
    pace = spent / len(covered)
    left = pool_remaining(state_path) - RESERVE - pace * days_left_in_month(today)
    return max(0, int(left))


def refresh_credits(requests_per_refresh: int,
                    credits: int | None = None) -> int:
    """What one refresh costs, in credits.

    TWO UNITS MEET HERE AND ONLY ONE OF THEM IS OBVIOUS.
    ``requests_per_refresh`` is an EVENT count — games + 1 — and the credit
    cost is that times ``CREDITS_PER_EVENT``, because a per-event pull is
    billed per market and our event payload asks for eight. That is the
    right arithmetic for the pull it was written for and the wrong
    arithmetic for any pull billed some other way.

    A board-level pull is billed some other way: one request, three
    markets, three credits for the WHOLE slate however many games are on
    it. Passing that 3 through the event-count parameter would meter it at
    24 — an eightfold over-estimate of a pull that exists precisely
    because it is cheap, which is how a cheap tier gets declined for being
    expensive. Such callers pass ``credits`` and say the number outright.
    """
    if credits is not None:
        return max(1, int(credits))
    return max(1, int(requests_per_refresh)) * CREDITS_PER_EVENT


def min_seconds_between(requests_per_refresh: int,
                        state: BudgetState | None = None,
                        today: _dt.date | None = None,
                        active_hours: float = 14.0,
                        share: float = 1.0,
                        credits: int | None = None) -> float:
    """Smallest safe gap between odds refreshes, in seconds.

    ``requests_per_refresh`` is an EVENT count (games + 1); the credit cost is
    that times ``CREDITS_PER_EVENT``, because the meter bills per market.
    A caller whose pull is NOT billed that way passes ``credits`` instead
    (see `refresh_credits`). The daily allowance is spread over the hours a
    slate is actually live rather than the full 24, and the gap never drops
    below ``MIN_REFRESH_GAP`` — cached prices carry the board between
    pulls. Returns ``float('inf')`` when there is nothing left to spend.
    """
    state = state or load()
    per_refresh = refresh_credits(requests_per_refresh, credits)
    # ``share`` is this sport's slice of the day's allowance — 0.5 when two
    # slates are live at once (Sep/Oct), so the sports can't jointly spend
    # double what the month can afford.
    allowance = int(daily_allowance(state, today) * share)
    if allowance < per_refresh:
        return float("inf")
    refreshes_today = allowance / per_refresh
    return max(MIN_REFRESH_GAP, (active_hours * 3600.0) / refreshes_today)


# When the budget believes it's exhausted, still allow one probe this often.
# A monthly reset or a replacement key both restore the quota silently, and
# without a probe the budgeter would refuse to call and so never find out.
PROBE_INTERVAL = 6 * 3600

# --- Time-aware pacing -------------------------------------------------
# A credit is not worth the same all day — but NOT for the reason this
# comment used to give. It claimed books post MLB props close to first
# pitch and "a pull at noon buys proxy lines and silence". That is false,
# and Ethan caught it on 2026-08-26: "when I look at FanDuel at 6am,
# there is batter props already posted." A morning pull buys a real
# board.
#
# What is actually true: a LATE credit is worth more than an early one,
# because lineups confirm near first pitch (a hitter pick cannot be
# journaled before that), stale-line windows open as books re-price at
# different speeds, and picks settle against numbers close to the close.
# So off-peak spending is stretched — stretched, not stopped — and on a
# day too poor to afford even one ordinary refresh the single sparse
# pull is HELD for that window rather than fired on a 12-hour timer that
# knows nothing about baseball.
#
# THE COST OF THAT LAST RULE, stated plainly because it is the one place
# the pacing can still empty a morning board: in starvation mode there is
# no morning pull at all. On a funded day the ordinary cadence prices the
# morning (~1.1h between pulls at a healthy balance), which is what
# "player props all day" needs.
# --- The close ---------------------------------------------------------
# THE ONE PRICE THAT CANNOT BE SKIPPED. Every settled bet is graded
# against the number the market closed at: closing-line value is the only
# evidence about the PROCESS that arrives before the results do, and a
# bet with no stored close cannot be graded at all — not by
# `ledger.clv_coverage`, not by `clvboard`, not by the calibration walk.
#
# Ethan, 2026-09-07, setting the data plan: "stop letting the 500-credit
# reserve skip the close."
#
# He is describing a real refusal. Below RESERVE this module authorises
# nothing but a six-hourly recovery probe, and the daily ceiling refuses
# on its own account — so at the end of a billing month, or on a thin
# plan, the last pull before kickoff is exactly the pull that does not
# happen, and that week's bets settle ungradeable. The reserve is doing
# its job for ORDINARY pricing and the wrong job for this one pull.
#
# So the exemption is deliberately narrow, and each bound is load-bearing:
#
#   * only inside CLOSE_WINDOW_S of the next kickoff — a "close" an hour
#     out is just an ordinary refresh wearing the word;
#   * only for a CHEAP pull. The board endpoint bills three credits for a
#     whole slate; the event endpoint bills eight PER GAME (136 for a
#     sixteen-game Sunday). Letting the expensive one through this door
#     would drain the reserve it is carved out of, which is the 19k-in-a-
#     day failure CREDITS_PER_EVENT exists to prevent;
#   * once per window per sport, enforced by the sport's own refresh clock
#     rather than by new state: the pull stamps the clock inside the
#     window, so the second ask no longer qualifies;
#   * never below CLOSE_FLOOR, so the account can never be spent to zero
#     by this path;
#   * and MIN_REFRESH_GAP still applies, exactly as it does to the
#     touchpoint override.
#
# A staggered slate gets one close per wave (1pm, 4pm, 8pm), which is
# right: each wave has its own closing number.
CLOSE_WINDOW_S = 30 * 60
CLOSE_MAX_CREDITS = 8
CLOSE_FLOOR = 50

PRIME_BEFORE_S = 3.5 * 3600      # window opens this long before first pitch
# 2.5h until 2026-09-07; 3.5h so the burst is already running when the
# readiness pull below fires at three hours out.

# --- the readiness pull --------------------------------------------------------
# Ethan, 2026-09-07: "props and picks every single day ready for every
# game at least 3 hours before ... i want to make sure we are ready for
# NFL game days and can look any time at nfl and cfb and have up to date
# information."
#
# The pacer spends where a credit buys the most, and on a thin day that
# can be nowhere in particular: the ordinary cadence stretched past the
# window, the day's ceiling already reached by a morning pull, and the
# board going into kickoff on prices from noon. This is the floor under
# that. Once the next kickoff is within READY_BEFORE_S, a league in
# READY_SPORTS that has not pulled since the window opened gets one pull
# through the day's ceiling and the ordinary gap — the same shape as the
# closing window, and deliberately NOT the same door: this pull is the
# full event pull, and it never spends the reserve. One per window per
# sport, enforced by the sport's own clock, so a staggered Sunday gets
# one per wave (1pm, 4pm, 8pm).
READY_BEFORE_S = 3 * 3600
READY_SPORTS = ("nfl", "cfb")

# --- the inactives pull ---------------------------------------------------------
# Ethan, 2026-09-27, 12pm on a Sunday, with the books open beside the site:
# "Garrett Wilson … his line shot up to like 80 yards … because other
# people were ruled out, but yet we're still displaying 50 yards at minus
# 250 when they now have 50 yards at minus 386 … we need to make sure
# everything's getting updated right at like twelve, twelve thirty."
#
# The readiness pull fired at 10:16 for the 1pm wave; the next two fell to
# the day's ceiling (672 of 808 credits, a pull costs 272), and the noon
# touchpoint sits BELOW the ceiling check, so it never got its turn. NFL
# inactive lists post 90 minutes before kickoff and the books re-hang
# every affected prop within minutes — the most informative prices of the
# day, and the day's budget was spent before they existed.
#
# So a second football door, the same shape as the readiness pull: once the
# next kickoff is within INACTIVES_BEFORE_S, a league in INACTIVES_SPORTS
# that has not pulled since the window opened gets one full pull through
# the day's ceiling and the ordinary gap. Never the reserve, once per wave
# (1pm, 4pm, the night game), NFL only — college posts no inactive list.
INACTIVES_BEFORE_S = 80 * 60
INACTIVES_SPORTS = ("nfl",)
#: NFL IS ALWAYS IN THE BUDGET (Ethan, 2026-10-04: "as ive said before nfl
#: is most important so we need NFL in the budget at all times"). On a day
#: with an NFL kickoff inside the next 24 hours, the day's ceiling for NFL
#: is never below this many full pulls, whatever the shares say. The box
#: that morning: "today's odds budget is spent for this slate (331 of 528
#: credits; a pull costs 272)" at 10:57 on a Sunday, because college —
#: weighted for its one game day a week — still claimed the largest slice
#: of a day it does not play. The month's RESERVE and the fifteen-minute
#: floor still bind; this only lifts the day's ceiling.
PRIORITY_PULLS = {"nfl": 6}
PRIORITY_HORIZON_S = 24 * 3600
PRIME_AFTER_LAST_S = 4 * 3600    # and covers the last game into play
OFFPEAK_STRETCH = 4              # off-peak refresh gaps widen by this factor
# A flat 1/31st-of-the-balance-per-day is the wrong shape for how this is
# used. Most days nobody bets, and those days' credits are not lost — they
# are still in `remaining`, which is what the daily figure is computed from.
# But the divisor cannot tell a day with fifteen games from a Tuesday in
# February, so a real slate got the same allowance as an empty one: ~314
# credits against a 128-credit refresh, i.e. two pulls, spread so thin the
# second landed after first pitch.
#
# Inside the pre-game window a slate may spend this multiple of the flat
# daily rate. It is a BURST, not a raise: the balance still has to cover it,
# the reserve is still untouchable, and off-peak hours keep the flat rate,
# so a quiet week accumulates the credits a busy Saturday spends.
PRIME_BURST = 3.0

# --- guaranteed touchpoints ---------------------------------------------------
# Ethan, 2026-08-22, with real traffic on the site for the first time:
# "Today's books prices are not being pulled enough … a window at 7am, a
# window at noon, and maybe a window at 3? Then one more at 6 or 7."
#
# The pacer above is built to spend a credit where a credit buys the most,
# and it is right that a 7am pull buys worse PRICES than a 5:45pm one —
# books have not posted, lineups are not confirmed. What it could not
# know, because until this week nobody was looking, is that a board
# showing yesterday's numbers at 8am costs something too. That cost is not
# measured in credits and it lands on somebody who has paid.
#
# So: a floor, not a replacement. At each touchpoint the day's first paid
# pull for a sport is allowed through even though off-peak pacing would
# have held it — provided the balance covers it and the reserve is
# untouched. Everything else is unchanged: the pre-game burst still fires,
# the reserve is still a floor, and a quiet day still banks its credits.
#
# LOCAL HOURS, AND LOCAL MEANS EASTERN. The droplet runs UTC — its backups
# stamp 13:09Z while the clock on the desk says 9:09am — so a naive "7"
# here would fire at 3am and nobody would notice until the morning board
# was stale anyway. The zone is explicit and configurable for that reason.
TOUCHPOINT_TZ = "America/New_York"
TOUCHPOINTS = (7, 12, 15, 18)
# How long after the hour a missed touchpoint stays claimable. The refresh
# loop ticks on a timer and a build can be mid-flight when the hour turns;
# without this, a touchpoint missed by ninety seconds is missed for good.
TOUCHPOINT_GRACE_S = 2 * 3600


#: THE LEAGUES WHOSE PAID WINDOWS ARE NOT THE DEFAULT FOUR (2026-10-21, the
#: month's plan, engine/oddsplan). Basketball and hockey tip in the evening
#: and their props post through the day, and the plan funds three prop
#: pulls a slate: a 7am pull bought a thin board and took the slot the
#: pre-tip pull needed. Noon and 6pm, with the pre-game window's opening
#: between them — and these leagues do not burst (`PRIME_BURST`), which
#: would spend a three-pull day by five o'clock and leave the 6pm window,
#: the one after the injury reports, at the day's ceiling. Keyed by LANE,
#: so the three-credit lines lanes ("nba_board_lines") keep the four.
#: QB_ODDS_WINDOWS, when set, moves every lane's windows, these included.
#:
#: EVERY LEAGUE BUYS AT 7AM ON A GAME DAY (Ethan, 2026-11-11, 8:40am, the
#: NBA board showing no Edge and no Most Likely: "We should start pulling
#: odds around 7am est every day", and then: "that should be for all
#: sports ... if there's games that day ... a lot of people look early in
#: the morning"). Noon was these three leagues' first paid pull of the day,
#: so their boards had nothing priced for the morning; the football leagues,
#: baseball and UFC already opened at 7am (TOUCHPOINTS). They buy at 7am
#: now too, only on a day they play (`tonight_games`), and the month's plan
#: funds the extra pull (engine/oddsplan.PULLS: four a game day), so the
#: 7am pull does not take the 6pm pull's place under the day's ceiling. The
#: 7am board is thinner than noon's (not every book has posted its props
#: yet); noon and 6pm still re-price it.
SPORT_TOUCHPOINTS = {"nba": (7, 12, 18), "nhl": (7, 12, 18), "wnba": (7, 12, 18),
                     # College basketball, the same three windows on a game
                     # day (2026-11-13).
                     "cbb": (7, 12, 18)}


def _touchpoints(sport: str | None = None) -> tuple:
    raw = os.environ.get("QB_ODDS_WINDOWS", "").strip()
    if not raw:
        return SPORT_TOUCHPOINTS.get(sport or "", TOUCHPOINTS)
    out = []
    for part in raw.replace(",", " ").split():
        try:
            h = int(part)
        except ValueError:
            continue
        if 0 <= h <= 23:
            out.append(h)
    return tuple(sorted(set(out))) or TOUCHPOINTS


def _local(now: float):
    """`now` as a datetime in the touchpoint zone.

    Falls back to the machine's own clock if the zone database is missing
    — a wrong hour is better than a refresh loop that dies on an import.
    """
    zone = os.environ.get("QB_ODDS_TZ", "").strip() or TOUCHPOINT_TZ
    try:
        from zoneinfo import ZoneInfo
        return _dt.datetime.fromtimestamp(now, ZoneInfo(zone))
    except Exception:                                        # noqa: BLE001
        return _dt.datetime.fromtimestamp(now)


def _hour_label(now: float) -> str:
    """"7am" / "12pm" — spelled out rather than strftime'd, because the
    "%-I" that produces it is a glibc extension and this string ends up in
    front of a paying customer."""
    h = _local(now).hour
    return f"{(h % 12) or 12}{'am' if h < 12 else 'pm'}"


#: A LEAGUE BUYS PRICES ONLY ON A NIGHT IT PLAYS. Ethan, 2026-10-30, with
#: October's credits all but gone: "tonight's games come first. We need to
#: make up a system of just recognizing what sport has what games live that
#: night and pulling credits just for those sports ... if just NFL has a
#: game that night, we just need to pull NFL and so forth." The NFL had
#: spent 661 credits on a Friday pricing a game two days away while the
#: NBA, playing that night, had nothing to rank.
#:
#: TONIGHT IS THE SLATE BEING PLAYED: the baseball day (engine/slateday),
#: which rolls at 5 AM Eastern, as the daily boards do — a west-coast game
#: past midnight is still tonight's, and a 7am pull is for the evening
#: ahead.
def slate_day(ts: float) -> str:
    """The slate (ISO date) that a moment belongs to — `ts` in Eastern,
    rolled at 5 AM."""
    from .slateday import baseball_day
    return baseball_day(_local(ts))


def tonight_games(kickoffs, now: float | None = None) -> int | None:
    """How many of ``kickoffs`` (epochs) are on tonight's slate.

    None when not one kickoff time is known: a board whose times cannot be
    read is not a night off, and the caller then paces as it did before
    (the free UFC events list's "unknown reads as yes", for the same
    reason). Zero is a fact — the board has its games, and none tonight.
    """
    known = [k for k in (kickoffs or [])
             if isinstance(k, (int, float)) and not isinstance(k, bool)]
    if not known:
        return None
    day = slate_day(time.time() if now is None else now)
    return sum(1 for k in known if slate_day(k) == day)


def tonight_ends(now: float | None = None) -> float:
    """The epoch tonight's slate hands over to the next one (5 AM Eastern):
    a game kicking off before it is tonight's. A paid pull on a board that
    holds the week prices the games before this and reads the rest from
    the cache (`launch._tonight_args`)."""
    from .slateday import ROLL_HOUR
    t = _local(time.time() if now is None else now)
    roll = t.replace(hour=ROLL_HOUR, minute=0, second=0, microsecond=0)
    if t >= roll:
        # Wall-clock arithmetic on an aware time: 5 AM tomorrow, across a
        # clock change too.
        roll = roll + _dt.timedelta(days=1)
    return roll.timestamp()


#: THE DAY BEFORE. Ethan, 2026-11-07, a Saturday: "its saturday and we are
#: not showing any nfl picks for sunday ... we need to be show picks a day
#: before games". The tonight rule above bought a league's prices only on a
#: night it played, so all of Saturday the NFL board carried Thursday's
#: prices for Sunday and posted nothing until Sunday morning. The two weekly
#: boards, whose books post their lines days ahead, now also price TOMORROW's
#: slate. Tonight's games still come first: the month's plan funds tonight's
#: leagues as before, and a day-before slate draws its own DAY_BEFORE_PULLS
#: pulls, never more than DAY_BEFORE_SHARE_CAP of the day (`launch.
#: _odds_affordable`). Two days ahead is still nothing: the Friday that
#: priced Sunday (30 October, 661 credits) stays dark. The daily boards keep
#: tonight alone; their props post on the day.
DAY_BEFORE_LEAGUES = ("nfl", "cfb")
DAY_BEFORE_PULLS = 2
DAY_BEFORE_SHARE_CAP = 0.25

#: SATURDAY'S COLLEGE SLATE FROM FRIDAY (Ethan, 21 November: "9. Yes" to
#: building Saturday's college reports on Friday). The day-before rule above
#: brings a slate its own pulls only on a day with no game of the league's
#: tonight, and a college Friday nearly always has one, so Saturday's sixty
#: games waited for Saturday's own pulls: at 5 AM on 21 November no college
#: report had a parlay, and at 9:20 AM 33 of 58 games still had no prop
#: priced. On the day before a Saturday slate, college's tomorrow brings its
#: DAY_BEFORE_PULLS pulls ON TOP of tonight's share, at most DAY_BEFORE_SHARE_CAP
#: more of the day's allowance (`launch._odds_affordable`), so Friday's pulls
#: buy Saturday's games too (each pull up to cfb_build.PLAYER_EVENT_CAP of them,
#: the most-watched first). Only before a Saturday: a weeknight's college games
#: are priced on their own day as before. `QB_CFB_FRIDAY=off` turns it off.
DAY_BEFORE_ON_TOP = ("cfb",)


def day_before_saturday(sport: str | None, now: float | None = None) -> bool:
    """Is tomorrow's slate a Saturday, for a league that buys it on top of tonight's
    (DAY_BEFORE_ON_TOP)? False off its switch."""
    import os
    if budget_sport(sport) not in DAY_BEFORE_ON_TOP or os.environ.get("QB_CFB_FRIDAY", "").strip().lower() == "off":
        return False
    day = _dt.date.fromisoformat(slate_day(time.time() if now is None else now))
    return (day + _dt.timedelta(days=1)).weekday() == 5

#: THREE DAYS AHEAD, THE NFL'S (EARLYPROPS1). Ethan, 2026-11-19, asked whether
#: to buy Sunday's NFL props from Thursday: "Yes ... That means buying
#: Sunday's props 2 to 3 days early. Yes to all that. I want parlays for today
#: and for the games this weekend on Sunday, and obviously Thursday night."
#: The NFL's board also buys the slates up to FAR_DAYS days after tonight's:
#: Sunday's from Thursday, Monday night's from Friday, the next Thursday's from
#: Monday, so their reports carry picks and parlays days before. The day
#: before keeps its own rule above. The far slates ride at most FAR_PULLS of
#: the league's paid pulls a day, FAR_GAP_S apart (`far_pull_due`), at their
#: own share of the day (FAR_SHARE_CAP at most), and every other pull stays
#: tonight's and tomorrow's: a Thursday's refreshes of the night's one game
#: would otherwise buy Sunday's dozen each time (26 credits a game). The far
#: pulls of the day are kept in FAR_PATH (`mark_far_pull`).
FAR_DAYS = {"nfl": 3}
FAR_PULLS = 2
FAR_GAP_S = 6 * 3600
FAR_SHARE_CAP = 0.25
FAR_PATH = STATE_PATH.with_name("odds_far.json")


def far_days(sport: str | None) -> int:
    """How many days after tonight's a league's board buys (FAR_DAYS); 0 for
    a league that buys tonight's and tomorrow's at most."""
    return int(FAR_DAYS.get(budget_sport(sport), 0) or 0)


def buy_ahead_days(sport: str | None) -> int:
    """How many days before its game a league's props are first bought: a
    far league's FAR_DAYS, a day-before league's one, a daily league's none."""
    s = budget_sport(sport)
    return far_days(s) or (1 if s in DAY_BEFORE_LEAGUES else 0)


def far_window_ends(now: float | None = None, days: int = 3) -> float:
    """The end of the slate ``days`` after tonight's: `tonight_ends` that many
    days later on the wall clock (5 AM Eastern), as `pick_window_ends` is one."""
    from .slateday import ROLL_HOUR
    t = _local(time.time() if now is None else now)
    roll = t.replace(hour=ROLL_HOUR, minute=0, second=0, microsecond=0)
    if t >= roll:
        roll = roll + _dt.timedelta(days=1)
    return (roll + _dt.timedelta(days=max(0, int(days)))).timestamp()


def far_games(kickoffs, sport: str | None, now: float | None = None) -> int | None:
    """How many of ``kickoffs`` (epochs) are on the slates after tomorrow's,
    up to the league's FAR_DAYS ahead; 0 for a league that buys none that
    far, None when not one kickoff time is known (as `tonight_games`)."""
    known = [k for k in (kickoffs or [])
             if isinstance(k, (int, float)) and not isinstance(k, bool)]
    if not known:
        return None
    days = far_days(sport)
    if days < 2:
        return 0
    day = _dt.date.fromisoformat(slate_day(time.time() if now is None else now))
    far = {(day + _dt.timedelta(days=i)).isoformat() for i in range(2, days + 1)}
    return sum(1 for k in known if slate_day(k) in far)


def _far_state(path=None) -> dict:
    try:
        x = json.loads(Path(path or FAR_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return x if isinstance(x, dict) else {}


def far_pull_due(sport: str | None, kickoffs, now: float | None = None, path=None) -> bool:
    """Should this paid pull carry the far slates too: the league buys that
    far (FAR_DAYS), the board holds a game there, and today's far pulls are
    fewer than FAR_PULLS, the last FAR_GAP_S ago or more."""
    if far_days(sport) < 2:
        return False
    now = time.time() if now is None else now
    if not far_games(kickoffs, sport, now):
        return False
    st = _far_state(path).get(budget_sport(sport)) or {}
    n = int(st.get("n") or 0) if st.get("day") == slate_day(now) else 0
    try:
        last = float(st.get("at") or 0.0)
    except (TypeError, ValueError):
        last = 0.0
    return n < FAR_PULLS and now - last >= FAR_GAP_S


def mark_far_pull(sport: str | None, now: float | None = None, path=None) -> None:
    """A far pull landed: counted against today's FAR_PULLS. Never raises."""
    try:
        now = time.time() if now is None else now
        f = Path(path or FAR_PATH)
        state = _far_state(f)
        key, today = budget_sport(sport), slate_day(now)
        st = state.get(key) or {}
        n = int(st.get("n") or 0) if st.get("day") == today else 0
        state[key] = {"day": today, "n": n + 1, "at": round(now, 3)}
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f.name + ".tmp")
        tmp.write_text(json.dumps(state, sort_keys=True), encoding="utf-8")
        tmp.replace(f)
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the far pull not counted ({type(exc).__name__}: {exc})")


def tomorrow_games(kickoffs, now: float | None = None) -> int | None:
    """How many of ``kickoffs`` (epochs) are on TOMORROW's slate (the slate
    after tonight's, by the same 5 AM Eastern roll). None when not one
    kickoff time is known, as `tonight_games`."""
    known = [k for k in (kickoffs or [])
             if isinstance(k, (int, float)) and not isinstance(k, bool)]
    if not known:
        return None
    day = _dt.date.fromisoformat(slate_day(time.time() if now is None else now))
    nxt = (day + _dt.timedelta(days=1)).isoformat()
    return sum(1 for k in known if slate_day(k) == nxt)


def pick_window_ends(now: float | None = None) -> float:
    """The end of tomorrow's slate: `tonight_ends` a day later, on the wall
    clock (5 AM Eastern the morning after tomorrow, across a clock change
    too). A paid pull on a day-before board prices the games before it."""
    from .slateday import ROLL_HOUR
    t = _local(time.time() if now is None else now)
    roll = t.replace(hour=ROLL_HOUR, minute=0, second=0, microsecond=0)
    if t >= roll:
        roll = roll + _dt.timedelta(days=1)
    return (roll + _dt.timedelta(days=1)).timestamp()


def touchpoint_due(state: "BudgetState", sport: str | None, now: float):
    """The touchpoint this sport still owes, or None.

    A touchpoint is owed from its hour until TOUCHPOINT_GRACE_S after it,
    and only once — the stamp is the local date and hour, so a second pull
    in the same window goes back through ordinary pacing.
    """
    local = _local(now)
    hours = [h for h in _touchpoints(sport) if h <= local.hour]
    if not hours:
        return None
    hour = max(hours)
    opened = local.replace(hour=hour, minute=0, second=0, microsecond=0)
    if (local - opened).total_seconds() > TOUCHPOINT_GRACE_S:
        return None                       # the window has closed for today
    stamp = f"{local.date().isoformat()}:{hour:02d}"
    if state.sport_touchpoint.get(sport or "_all") == stamp:
        return None                       # already served
    return stamp


def next_touchpoint(sport: str | None, now: float):
    """When this sport's next touchpoint opens later today, else None.

    For the hold message only (2026-11-14): the box's 9:20am log read "next
    odds refresh in 41892s" for college, a pull at nine at night, while its
    noon window was two and a half hours off and owed. The ordinary gap is
    stretched off-peak; a touchpoint overrides it, and the message now says
    so."""
    local = _local(now)
    later = [h for h in sorted(_touchpoints(sport)) if h > local.hour]
    if not later:
        return None
    return local.replace(hour=later[0], minute=0, second=0, microsecond=0).timestamp()


# --- how much of the slate to price ------------------------------------------
# Background cycles pass --active-odds, which prices only games inside a
# six-hour window. That was written for a 500-credit free plan, where a
# full slate was most of a month.
#
# MEASURED 2026-08-22, on a 15-game Saturday with 68,663 credits in hand:
# the day's allowance was 3,408 credits, a full-slate pull costs 128, and
# the six-hour window cut that to 32. It was saving 96 credits — 2.8% of
# the day — and the price was a board showing 710 props and no book price
# on any of them at midday, because at 11am ET a six-hour window reaches
# the 1:35 games and nothing else. That is the "prices are not being
# pulled enough" Ethan opened with.
#
# Worse, the pacer was already CHARGING for the whole slate: the cost it
# hands should_refresh is games+1 for every game on the board. So the
# narrow window did not buy extra pulls — it under-spent an allowance
# already reserved and left the evening unpriced anyway.
#
# So the window is now a poverty measure rather than a default. It stays
# for the plan it was designed for.
WIDE_PULL_MARGIN = 8


def wide_pull_affordable(requests_per_refresh: int,
                         state: "BudgetState | None" = None,
                         today: _dt.date | None = None,
                         share: float = 1.0,
                         per_event: int | None = None) -> bool:
    """Can today afford to price the WHOLE slate rather than a window?

    True when the day's allowance covers ``WIDE_PULL_MARGIN`` full-slate
    pulls. Below that the six-hour window earns its keep again, which is
    what a smaller plan or a nearly spent month looks like.
    """
    state = state or load()
    per_refresh = max(1, int(requests_per_refresh)) * int(per_event or CREDITS_PER_EVENT)
    allowance = int(daily_allowance(state, today) * share)
    return allowance >= per_refresh * WIDE_PULL_MARGIN


def affordable_events(credits_per_event: int, share: float = 1.0,
                      state: "BudgetState | None" = None,
                      today: _dt.date | None = None,
                      pulls_per_day: int | None = None) -> int:
    """How many EVENT-SCOPED calls ONE pull may make, at a known price.

    THE QUESTION `wide_pull_affordable` CANNOT ANSWER. That one is a
    yes/no about a whole slate charged at the flat `CREDITS_PER_EVENT`;
    this is a HOW MANY, at the caller's real per-event price, and it
    exists because a college Saturday is the case where the answer is
    neither "all of them" nor "none".

    Sixty games times five player markets is three hundred credits a
    pull against a plan measured in thousands a month — so the honest
    move is not to skip the board and not to drain it, it is to buy the
    games most worth buying and SAY SO. `cfb_build.attach_player_quotes`
    orders by attention tier and takes this many.

    ``pulls_per_day`` defaults to the number of TOUCHPOINTS, which is
    the pacer's own answer to "how many paid pulls does a sport get in a
    day" — four, at 7/12/15/18 Eastern, and configurable by the same
    env var. Dividing the day's slice by them is what stops the first
    pull of the morning spending the whole day.
    """
    state = state or load()
    per_event = max(1, int(credits_per_event))
    pulls = pulls_per_day if pulls_per_day is not None else len(_touchpoints())
    pulls = max(1, int(pulls))
    slice_ = int(daily_allowance(state, today) * max(0.0, float(share)))
    return max(0, slice_ // pulls // per_event)


def prime_window(kickoffs, now: float):
    """Where ``now`` sits relative to the slate's high-value window.

    Returns True inside the window, False outside it, None when kickoff
    times are unknown (callers then behave exactly as before)."""
    ks = [k for k in (kickoffs or [])
          if isinstance(k, (int, float)) and now - 12 * 3600 < k < now + 36 * 3600]
    if not ks:
        return None
    return min(ks) - PRIME_BEFORE_S <= now <= max(ks) + PRIME_AFTER_LAST_S


def slate_is_far(kickoffs, now: float) -> bool:
    """Kickoff times ARE known, and none is inside the window's horizon
    (`prime_window`: twelve hours back, thirty-six ahead) — an off-peak
    day, not an unknown one.

    `prime_window` answers None for both, and None means "behave as before
    kickoff times existed": no off-peak stretch. Right for a board with no
    times on it; wrong for a week-long board whose next game is days away.
    The NFL's game-lines lane is three credits, so its gap sits on the
    fifteen-minute floor — and from Tuesday morning to Wednesday morning,
    and again on Friday, nothing on the board was within thirty-six hours,
    so it re-priced the week's lines every fifteen minutes all day: ~96
    pulls, ~290 credits, on days nobody can bet a game. College's Sunday
    did the same. Found planning the month (2026-10-21, engine/oddsplan).
    """
    known = [k for k in (kickoffs or []) if isinstance(k, (int, float))]
    return bool(known) and prime_window(known, now) is None


def inactives_window(kickoffs, now: float):
    """When the inactives window for the NEXT kickoff opened, else None —
    `ready_window`'s shape, INACTIVES_BEFORE_S out."""
    ks = [k for k in (kickoffs or [])
          if isinstance(k, (int, float)) and k >= now]
    if not ks:
        return None
    opened = min(ks) - INACTIVES_BEFORE_S
    return opened if opened <= now else None


def ready_window(kickoffs, now: float):
    """When the readiness window for the NEXT kickoff opened, else None.

    Same shape as `closing_window`: the nearest kickoff still ahead is
    the one to be ready for; a window not yet open answers None."""
    ks = [k for k in (kickoffs or [])
          if isinstance(k, (int, float)) and k >= now]
    if not ks:
        return None
    opened = min(ks) - READY_BEFORE_S
    return opened if opened <= now else None


def closing_window(kickoffs, now: float):
    """When the closing window for the NEXT kickoff opened, else None.

    The nearest kickoff still ahead of ``now`` is the one whose close is
    about to be set. A slate whose games have all started has no close
    left to buy, and a kickoff further out than the window has not
    reached one yet — both answer None, and the caller then paces
    exactly as it did before.
    """
    ks = [k for k in (kickoffs or [])
          if isinstance(k, (int, float)) and k >= now]
    if not ks:
        return None
    opened = min(ks) - CLOSE_WINDOW_S
    return opened if opened <= now else None


def _fmt_clock(ts: float) -> str:
    return _dt.datetime.fromtimestamp(ts).strftime("%H:%M")


def _window_hours_left(kickoffs, now: float) -> float:
    """Hours from now to the end of tonight's pre-game window.

    Shrinks as the evening goes on, which is the point: the same remaining
    allowance concentrates into the time that is left, so a slate does not
    finish the night with credits it saved for hours that no longer exist.
    """
    ks = [k for k in (kickoffs or [])
          if isinstance(k, (int, float)) and now - 12 * 3600 < k < now + 36 * 3600]
    if not ks:
        return 14.0
    return max(0.0, (max(ks) + PRIME_AFTER_LAST_S - now)) / 3600.0


#: The dearest pull the staleness override will authorise, in credits.
#: The whole-slate game-lines call is three (`launch.BOARD_ODDS_COST`);
#: the per-event prop pull is twelve a GAME and is not what this is for.
#: Same shape and the same number as CLOSE_MAX_CREDITS, and for the same
#: reason: an override that can authorise an expensive pull is not an
#: override, it is a hole in the budget.
STALE_MAX_CREDITS = 8


def should_refresh(requests_per_refresh: int, now: float | None = None,
                   path: Path | str | None = None,
                   kickoffs=None, sport: str | None = None,
                   share: float = 1.0, credits: int | None = None,
                   prices_stale: bool = False,
                   **kw) -> tuple[bool, str]:
    """Is an odds refresh affordable right now? Returns ``(ok, reason)``.

    ``sport`` selects that sport's own pacing clock (each slate holds its
    pull for its own pre-game window); ``share`` is its slice of the daily
    allowance when several slates are live. Omitting both keeps the legacy
    single-clock behaviour.

    ``prices_stale`` says the prices this pull would replace are past
    `oddsapi.MAX_GAME_PRICE_AGE` — old enough that the board is now
    REFUSING to show them (2026-09-08). That turns the pull from an
    ordinary refresh into the thing standing between the reader and an
    empty shelf, so it overrides the ordinary cadence the way the close
    and the readiness pull already do. Ethan, the same day: "I don't want
    you too stop working until we display the right lines and prices the
    books show." A ceiling that only blanks the board is half the job;
    the other half is going and buying the price.
    """
    now = now if now is not None else time.time()
    state = load(path)
    # A CLOCK THAT RAN AHEAD AND WAS PUT RIGHT left stamps in the future, and no league bought a price until that hour
    # came (30 December 2026): a last pull more than six hours from now (how long a price is current) is no last pull,
    # and no wait is longer than the longest.
    ahead = now + 6 * 3600
    state.sport_last_refresh = {k: v for k, v in state.sport_last_refresh.items() if v <= ahead}
    state.last_refresh_ts = state.last_refresh_ts if state.last_refresh_ts <= ahead else 0.0
    retry_at = state.retry_ts(sport)
    if retry_at and now < retry_at <= now + max(FAILED_PULL_RETRY_S, SHORT_PULL_RETRY_S):
        return False, (f"last paid pull never reached the odds API or "
                       f"bought short — retrying ~{_fmt_clock(retry_at)}")
    window = prime_window(kickoffs, now)
    # THE CLOSE, and whether this ask is the one pull that buys it. Every
    # bound is checked here so the three refusals below can each ask one
    # question. See CLOSE_WINDOW_S for why each bound exists.
    opened = closing_window(kickoffs, now)
    close_cost = refresh_credits(requests_per_refresh, credits)
    closing = bool(opened is not None
                   and close_cost <= CLOSE_MAX_CREDITS
                   and state.sport_ts(sport) < opened
                   and now - state.sport_ts(sport) >= MIN_REFRESH_GAP
                   and state.remaining - close_cost >= CLOSE_FLOOR)
    close_why = (f"closing window — buying the last price before "
                 f"{_fmt_clock(min(k for k in kickoffs if isinstance(k, (int, float)) and k >= now))} "
                 f"at {close_cost} credit(s), the number every bet on it "
                 f"is graded against ({state.remaining} left this month)"
                 if closing else "")
    # THE READINESS PULL — see READY_BEFORE_S. Once per window per
    # sport, behind the fifteen-minute floor. It NEVER reaches the
    # reserve, and not by a term of its own: the two branches it can
    # open are the day's ceiling and the ordinary gap, and both sit
    # below the reserve refusal and the starvation rule, which a month
    # that cannot afford the pull never gets past. A reserve term here
    # would be a rule announced twice and enforced once.
    r_opened = (ready_window(kickoffs, now)
                if budget_sport(sport) in READY_SPORTS else None)
    ready = bool(r_opened is not None and not closing
                 and state.sport_ts(sport) < r_opened
                 and now - state.sport_ts(sport) >= MIN_REFRESH_GAP)
    ready_why = (f"readiness pull — pricing the slate at least "
                 f"{READY_BEFORE_S // 3600}h before "
                 f"{_fmt_clock(min(k for k in kickoffs if isinstance(k, (int, float)) and k >= now))} "
                 f"at {close_cost} credit(s) ({state.remaining} left this month)"
                 if ready else "")
    # THE INACTIVES PULL rides the readiness pull's door (see
    # INACTIVES_BEFORE_S): same bounds, its own window and its own reason.
    i_opened = (inactives_window(kickoffs, now)
                if budget_sport(sport) in INACTIVES_SPORTS else None)
    if (not ready and not closing and i_opened is not None
            and state.sport_ts(sport) < i_opened
            and now - state.sport_ts(sport) >= MIN_REFRESH_GAP):
        ready = True
        ready_why = (f"inactives pull — re-pricing the slate after the inactive "
                     f"lists, before "
                     f"{_fmt_clock(min(k for k in kickoffs if isinstance(k, (int, float)) and k >= now))} "
                     f"at {close_cost} credit(s) ({state.remaining} left this month)")
    # THE STALENESS PULL. The prices on disk are past the age ceiling, so
    # the board is refusing to show them; this pull is what replaces an
    # empty shelf with a real number. Bounded exactly like the close:
    # cheap, behind the fifteen-minute floor, never below the reserve
    # (the branches below refuse before it can reach them).
    stale = bool(prices_stale and not closing and not ready
                 and close_cost <= STALE_MAX_CREDITS
                 and now - state.sport_ts(sport) >= MIN_REFRESH_GAP)
    stale_why = (f"the prices on disk are past the age ceiling and the board "
                 f"is refusing to show them — buying a current one at "
                 f"{close_cost} credit(s) ({state.remaining} left this month)"
                 if stale else "")
    # THE DAY'S BUDGET IS SET BEFORE THE BURST, and that is the whole
    # point of the cap: PRIME_BURST and the touchpoints redistribute the
    # day's credits toward the window, they do not add to them.
    # NFL'S FLOOR (PRIORITY_PULLS), applied to its SHARE so the cadence,
    # the starvation rule and the day's ceiling all see the same slice: on
    # a day with an NFL kickoff inside PRIORITY_HORIZON_S, NFL's slice of
    # the day covers at least that many full pulls.
    floor_pulls = PRIORITY_PULLS.get(budget_sport(sport) if sport else "", 0)
    if floor_pulls and any(isinstance(k, (int, float)) and now <= k <= now + PRIORITY_HORIZON_S
                           for k in (kickoffs or [])):
        allowance = daily_allowance(state, kw.get("today") or _dt.date.fromtimestamp(now))
        need = floor_pulls * close_cost
        if allowance > 0:
            share = max(share, min(1.0, need / allowance))
    base_share = share
    if state.remaining <= RESERVE:
        # …except for the close. A month spent down to its reserve still
        # has to record the number its open bets are settled against, or
        # the week grades as "no closing line" and teaches nothing.
        if closing:
            return True, close_why
        # The staleness pull is NOT excepted here, and that is deliberate:
        # a month at its reserve showing no price is the honest state of
        # a plan with nothing left to spend, and the board says so.
        if now - state.last_refresh_ts >= PROBE_INTERVAL:
            return True, ("odds quota looked exhausted — probing once in case the "
                          "plan reset or the key changed")
        return False, (f"odds quota nearly exhausted ({state.remaining} left) — "
                       f"holding a reserve; scores still update free")
    # The date matters (days-left divides the allowance), so it must come
    # from the SAME clock as ``now`` — mixing an injected ``now`` with the
    # real date.today() made the sparse/ordinary decision flip with the
    # wall calendar, which is untestable and once meant a test that passed
    # on the 28th failed on the 29th.
    kw.setdefault("today", _dt.date.fromtimestamp(now))
    # Spread the day's allowance over the hours that HAVE prices, not over
    # a nominal 14-hour day. This is the whole bug behind an empty 5pm
    # board: 15 games cost 128 credits a refresh, a fresh month divides the
    # balance by 31 days, and the resulting ~314/day buys 2.45 refreshes —
    # spread across 14 hours that is one every 5.7 HOURS. The pacer pulled
    # at 12:37, and the next slot landed after first pitch. Every credit was
    # spent, none of it where the prices were, and the board showed "629
    # props with no book price" an hour before the games.
    #
    # Inside the window the same 2.45 refreshes are spread over the window
    # instead, which is the only stretch where a pull buys a real board.
    if window is True:
        kw.setdefault("active_hours", max(1.0, _window_hours_left(kickoffs, now)))
        # Not for a league on its own windows (SPORT_TOUCHPOINTS): those
        # are its schedule, and the burst would spend them early.
        if sport not in SPORT_TOUCHPOINTS:
            share = share * PRIME_BURST
    gap = min_seconds_between(requests_per_refresh, state, share=share,
                              credits=credits, **kw)
    waited = now - state.sport_ts(sport)
    # Ahead of the ordinary cadence AND ahead of starvation mode: a
    # twelve-hour sparse timer is no answer to a board that is refusing
    # to show a price right now.
    if stale:
        return True, stale_why
    if gap == float("inf"):
        # Starvation mode: the daily allowance can't cover even one refresh,
        # but the month's spendable balance can. Allow a sparse pull so the
        # cache still gets seeded with today's real prices — cached re-reads
        # carry the board the rest of the day for free.
        per_refresh = refresh_credits(requests_per_refresh, credits)
        if state.remaining - RESERVE >= per_refresh and waited >= SPARSE_INTERVAL:
            if window is False:
                # The day's one affordable pull is too precious to fire at
                # noon. NOT because prices don't exist yet — Ethan,
                # 2026-08-26: "when I look at FanDuel at 6am, there is
                # batter props already posted" — but because on a day that
                # can afford exactly one pull, the near-pitch numbers are
                # the ones picks are journaled and settled against, and a
                # 6am pull leaves the whole evening stale. Funded days
                # pull through the morning on the ordinary cadence.
                # Same numeric filter as prime_window: a stray non-numeric
                # kickoff must not crash the refresh cycle's thread.
                opens = min(k for k in kickoffs
                            if isinstance(k, (int, float))
                            and now - 12 * 3600 < k < now + 36 * 3600) - PRIME_BEFORE_S
                when = (f"opens ~{_fmt_clock(opens)}" if opens > now
                        else "closed for tonight — resumes with tomorrow's slate")
                # SAID AS WHAT IT IS (2026-10-03): the box printed "quota
                # very low (89172 credits)" — the month was fine; what was
                # small was this league's SHARE of today's allowance.
                return False, (f"this league's share of today's budget covers one "
                               f"paid pull ({state.remaining} credits left this "
                               f"month) — holding it for the pre-game window ({when})")
            return True, (f"this league's share of today's budget is under one "
                          f"pull ({state.remaining} credits left this month) — "
                          f"sparse mode: one paid pull per "
                          f"{SPARSE_INTERVAL // 3600}h, cached prices in between")
        return False, (f"odds budget spent for today ({state.remaining} credits "
                       f"left this month; cached prices keep the board filled)")
    # THE HARD DAILY CEILING. Everything below this line — the ordinary
    # cadence, the burst, and the guaranteed touchpoint override — spends
    # inside the day's budget or does not spend. See `spent_today` for
    # what this cost before it existed.
    #
    # DELIBERATELY BELOW THE STARVATION BRANCH. That path is the one
    # affordable pull on a day too poor for the ordinary cadence, held for
    # the pre-game window; capping it would take away the safety net that
    # keeps a board from going a whole day without a real price, which is
    # the opposite of what this is for.
    #
    # `base_share`, not `share`: inside the window `share` has already been
    # multiplied by PRIME_BURST, and metering the day against a bursted
    # budget would reintroduce the bug one level down.
    # FLOORED AT ONE PULL, and this is not a loophole — it is the case
    # the burst exists for. On a thin month the flat allowance can be
    # smaller than a single refresh (5,000 credits left over 31 days is
    # 72, against a 15-game pull at 128), and the pre-game burst is what
    # made that day's one pull affordable. Metering against the unfloored
    # allowance refused it and left the board on yesterday's numbers
    # through first pitch — which is the failure
    # tests/test_prime_window_pacing.py was written about.
    #
    # So the ceiling never blocks the day's FIRST pull; it stops the
    # second, third and fortieth. The month's own RESERVE is still the
    # backstop above, and the starvation branch already applies the same
    # rule ("one paid pull if the month can afford it") one level up.
    per_refresh = refresh_credits(requests_per_refresh, credits)
    budget = max(int(daily_allowance(state, kw.get("today")) * base_share),
                 per_refresh)
    # METERED AGAINST THE LANES THIS CEILING PACES — see HARVEST_KINDS
    # for the sixty-five hours of empty baseball boards that came of
    # metering it against every credit the league spent, and SLIP_KINDS
    # for the uploads that were never the board's to pay for.
    already = spent_today(now, sport=sport, exclude=HARVEST_KINDS | SLIP_KINDS)
    # …and the close is not refused by the day's ceiling either: the
    # ceiling paces ORDINARY refreshes, and this is the one pull whose
    # value does not come back tomorrow.
    if already + per_refresh > budget and closing:
        return True, close_why
    # …nor is the readiness pull: a day whose ceiling was reached by a
    # morning pull still has to price the slate before it kicks off.
    if already + per_refresh > budget and ready:
        return True, ready_why
    # …nor is the staleness pull, for the same reason as both: the day's
    # ceiling paces ORDINARY refreshes, and a board that is refusing to
    # show its prices is not in the ordinary case.
    if already + per_refresh > budget and stale:
        return True, stale_why
    if already + per_refresh > budget:
        return False, (f"today's odds budget is spent for this slate "
                       f"({already} of {budget} credits; a pull costs "
                       f"{per_refresh}) — cached prices keep the board filled")
    far = slate_is_far(kickoffs, now)
    if window is False or far:
        # Ordinary pacing, off-peak: stretch the gap so most of the day's
        # refreshes land where the prices are.
        gap = gap * OFFPEAK_STRETCH
    if waited < gap:
        # …unless a touchpoint is owed. This is the ONE override, and it
        # buys a board that is current when somebody opens the site in the
        # morning rather than one that is optimally priced at 6pm and
        # yesterday's at 8am. It is a floor under the schedule, not a
        # raise: the reserve stays untouchable, the 15-minute hard gap
        # still applies, the starvation branch above is reached first when
        # the day cannot afford a pull at all, and the window is claimed by
        # the pull that lands so it fires once.
        if closing:
            return True, close_why
        if ready:
            return True, ready_why
        # The fourth cost site, priced like the other three: a caller
        # that stated its price in credits was being metered here at the
        # generic per-event price, which for the NFL's twelve-market
        # call under-charged the touchpoint pull by a third.
        per_refresh = refresh_credits(requests_per_refresh, credits)
        if (touchpoint_due(state, sport, now)
                and waited >= MIN_REFRESH_GAP
                and state.remaining - RESERVE >= per_refresh):
            return True, (f"{_hour_label(now)} refresh window "
                          f"({state.remaining} credits left this month)")
        why = ("off-peak — saving the odds budget for the pre-game window"
               if window is False else
               "off-peak — no game on this board inside 36h" if far else
               f"budgeting {state.remaining} credits to month end")
        # A touchpoint sooner than the stretched gap buys first: say when.
        tp = next_touchpoint(sport, now) if not far else None
        sooner = (f"; the {_hour_label(tp)} window comes first, in {int(tp - now)}s"
                  if tp is not None and tp - now < gap - waited else "")
        return False, f"next odds refresh in {int(gap - waited)}s ({why}){sooner}"
    return True, f"refreshing odds ({state.remaining} credits left this month)"


def reset(path: Path | str | None = None) -> BudgetState:
    """Forget the recorded quota — use after swapping in a new key.

    The stored balance belongs to whichever key produced it, so a replacement
    key starts from a clean slate and re-learns its real allowance on the next
    call rather than inheriting the old key's exhausted state.
    """
    state = BudgetState()
    save(state, path)
    return state


def is_measured(state: BudgetState | None = None) -> bool:
    """Have we ever seen a real quota figure from the API?

    Until an actual request comes back, the numbers here are an assumed free
    plan — worth saying out loud, because an assumed 500 looks identical to a
    confirmed 500 and would be trusted the same way.
    """
    state = state or load()
    return bool(state.last_seen_iso)


def key_report(path: Path | str | None = None) -> list[str]:
    """One line per key on the ring: what it has, and whether it counts.

    The pool is a SUM, so "19,999 left" is the same sentence whether that
    is one 20k plan or a 100k plan with 80k already gone — and after a
    top-up or a rotation the two are easy to confuse. Naming each key and
    saying out loud which ones the pool is actually counting turns "why
    does it think I'm poor" into a question with a visible answer.
    """
    state = load(path)
    try:
        from .sources.oddsapi import api_keys
        ring = [fingerprint(k) for k in api_keys()]
    except Exception:                                        # noqa: BLE001
        ring = []
    out = []
    for i, fp in enumerate(ring, 1):
        entry = state.keys.get(fp)
        if entry is None:
            out.append(f"key {i} ({fp}): attached, never used — its balance "
                       f"is unknown, so the pacer counts it as nothing until "
                       f"the first call reads the meter")
            continue
        rem = entry.get("remaining")
        used = entry.get("used")
        spent = " · REFUSED for want of credits" if entry.get("spent_ts") else ""
        out.append(f"key {i} ({fp}): {rem} left, {used} used{spent}")
    if not ring:
        # No readable ring means _pool_remaining falls back to counting
        # every stored key, so nothing here is "not counted" — the shell
        # simply cannot see which keys are current.
        for fp in sorted(state.keys):
            rem = state.keys[fp].get("remaining")
            out.append(f"key {fp}: {rem} left (last measured)")
        out.append("no ODDS_API_KEY in this shell, so the ring can't be "
                   "checked — run this on the server to see which keys are live")
        return out
    for fp in sorted(set(state.keys) - set(ring)):
        rem = state.keys[fp].get("remaining")
        out.append(f"key {fp}: {rem} left, but NOT on the ring — a rotated or "
                   f"retyped key. Not counted.")
    return out


def summary(path: Path | str | None = None) -> str:
    state = load(path)
    if not is_measured(state):
        return (f"Odds quota: not yet measured — assuming a free plan "
                f"({ASSUMED_MONTHLY}/month, ~{daily_allowance(state)} today). "
                f"The real figure is read from the API on the next odds call.")
    return (f"Odds quota: {_pool_remaining(state)} left, {state.used} used "
            f"(as of {state.last_seen_iso}) "
            f"· ~{daily_allowance(state)} affordable today")
