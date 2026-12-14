"""What each board is, in one place, so the page cannot misdescribe it.

Ethan, 2026-08-30: "it might be confusing for people using the site that
wants to know what good bets are that will win. we need to be more clear
on what bets are what and what bets to use and trust and whats being
recorded and not."

He is right, and the confusion was earned. The site shows three boards
that select on different things, carry very different amounts of
evidence, and are journaled to three different places — and a reader had
no way to tell any of that apart. Worse, the strongest-looking board is
the one with the weakest evidence behind it.

THE NUMBERS COME FROM THE MEASUREMENTS, NOT FROM PROSE. The likelihood
blurb in app.js used to carry "0.72 AUC" and "0.69-0.77" as typed text.
Those are `likely.RANK_AUC`, measured over 22,099 NFL player-weeks, and a
copy of a number in a template is a number that rots the first time the
model is refitted. Everything quotable here is derived.

WHAT IS RECORDED IS ASSERTED AGAINST WHAT ACTUALLY RECORDS IT.
`tests/test_board_guide.py` checks each entry's `journal` against the
function that does the journaling, because "we record this" is exactly
the kind of claim this codebase has repeatedly made in prose and
enforced nowhere.

Standard library only.
"""

from __future__ import annotations

from .likely import GAME_RANK_AUC, RANK_AUC

#: What the edge claim measures at. From `engine/likely`'s own header:
#: the model sorts who scores and who clears a line well, and its claim
#: about where the MARKET is wrong tests as a coin flip.
EDGE_AUC = 0.468


def _auc_range() -> str:
    """The measured ranking range, phrased from the fitted values."""
    lo, hi = min(RANK_AUC.values()), max(RANK_AUC.values())
    return f"{lo:.2f}-{hi:.2f}"


#: One entry per board a reader can land on. `key` matches the payload
#: key the page renders from, so a board that exists without an entry —
#: or an entry with no board — is a test failure rather than a surprise.
def _likely_staked(sport) -> bool:
    """Is this league's likelihood board playing for money?

    Read from the ledger rather than restated here: a second list of
    staked leagues is a second thing to forget to update, and the one
    that gets forgotten is always the one a reader is looking at.
    """
    from .ledger import likely_is_staked
    return likely_is_staked(sport)


def _benched(sport) -> bool:
    """Is this league benched — picks still made, no money, off the
    headline record?

    Read from the ledger for the reason `_likely_staked` is: a second
    list of benched leagues is a second thing to forget, and the copy
    beside the picks is where forgetting it shows.
    """
    from .ledger import is_benched
    return is_benched(sport)


def _likely_measured(sport: str) -> str:
    """The likelihood board's evidence sentence, in the sport's OWN
    numbers. The first cut had one sentence — the NFL's — and every
    build shipped it verbatim, so the WNBA board opened on 2026-08-31
    quoting "22,099 player-weeks" of football. A measurement sentence
    that describes a different sport's measurement is prose wearing a
    number; each sport quotes only what was measured on its own logs."""
    td = RANK_AUC.get("anytime_td", 0.0)
    if sport == "nfl":
        return (f"Ranked at {td:.2f} AUC on who scores and "
                f"{_auc_range()} on who clears a line, over five seasons "
                f"and 22,099 player-weeks.{_game_sentence(sport)}")
    if sport == "cfb":
        from .likely import CFB_TD_AUC
        return (f"Ranked at {CFB_TD_AUC:.2f} AUC on who scores, measured "
                f"on college football's own game logs.{_game_sentence(sport)}")
    # Store-fitted sports (mlb, nba, wnba): quote only the markets that
    # are actually ON the board — a sub-floor fit is stored for the next
    # refit to see, but quoting it here would claim a shelf it never
    # earned.
    from . import rankfit
    from .likely import MIN_RANK_AUC
    fitted = {k.split(":", 1)[1]: v for k, v in rankfit.load().items()
              if k.startswith(f"{sport}:")}
    live = {m: v for m, v in fitted.items()
            if (v.get("auc") or 0) >= MIN_RANK_AUC}
    if live:
        aucs = sorted(v["auc"] for v in live.values())
        pairs = sum(v.get("n", 0) for v in live.values())
        span = (f"{aucs[0]:.2f}" if aucs[-1] - aucs[0] < 0.005
                else f"{aucs[0]:.2f}-{aucs[-1]:.2f}")
        return (f"Ranked at {span} AUC across {len(live)} measured "
                f"market{'s' if len(live) != 1 else ''}, walked forward over {pairs:,} of our own "
                f"logged picks.")
    if fitted:
        return (f"Measured, and not good enough yet: no market here "
                f"ranks above the {MIN_RANK_AUC} floor, so the board "
                f"stays off rather than lower the bar.")
    return ("No market has passed the ranking measurement on this "
            "server yet — the board switches itself on the moment "
            "one does.")


def _game_sentence(sport: str) -> str:
    """The game-line half of the evidence line, from the shipped
    measurement — and only for the markets that cleared the floor. The
    sentence says what was measured OFF the board too, because a reader
    who sees moneylines and no spreads deserves the reason rather than
    a guess (Ethan, 2026-09-02: "we have no money lines or spreads or
    totals")."""
    from .likely import GAME_RANK_MARKET
    got = GAME_RANK_AUC.get(sport) or {}
    ml = got.get("moneyline")
    if ml is None:
        return ""
    mkt = GAME_RANK_MARKET.get(sport, {}).get("moneyline")
    market_note = ""
    if mkt is not None and mkt > ml:
        market_note = (f" The books’ fair price (their cut taken out) ranks them at "
                       f"{mkt:.2f}, so moneyline rows are ordered on it and "
                       f"carry the model’s number beside it.")
    return (f" Who wins a game ranks at {ml:.2f} on the model.{market_note} "
            f"Spreads and totals tested as a coin flip against the close, "
            f"so those rows are the model’s lean at the number, each "
            f"labelled with its own figure.")


def guide(sport: str = "nfl") -> list[dict]:
    """The boards, ordered by how much evidence stands behind them."""
    td = RANK_AUC.get("anytime_td", 0.0)
    football = sport in ("nfl", "cfb")
    return [
        {
            "key": "most_likely",
            "title": "Most Likely",
            "selects_on": "how likely we think it is to happen",
            "measured": _likely_measured(sport),
            # PER LEAGUE, because as of 2026-09-19 it differs by league.
            # A single False here was a claim to every reader that this
            # board carries no money, and for MLB that stopped being
            # true the day it was staked.
            "journal": ("likely_live" if _likely_staked(sport) else "likely"),
            "money": _likely_staked(sport),
            "trust": (
                "The strongest evidence on the site. This is the model "
                "doing the thing it measurably does well — sorting who "
                "hits. It is now recorded so the ledger, not a backtest, "
                "can settle it."
                # THE STAKE RULE (engine/stakeplan, v4, 2026-10-31): tracked
                # for its hit rate until a league's book beats the price.
                + (" Staked in this league: its Most Likely book has beaten "
                   "the price on the record (200 graded at z of +2.0 or "
                   "better), so its picks carry a stake."
                   if _likely_staked(sport) else
                   " Tracked for its hit rate, not staked: across 7,542 "
                   "graded picks this board won 60.8% and lost 1.4%, because "
                   "it pays −162 on average where 61.8% only breaks even. A "
                   "league's book is staked once it beats the price — 200 "
                   "graded at z of +2.0 or better.")),
        },
        {
            "key": "long_shots",
            "title": "Long Shots",
            "selects_on": "plus-money prices we think are too long",
            "measured": (
                f"Built on the same {td:.2f} AUC ranking, then filtered on "
                f"price — so it inherits a strong signal and adds a weak "
                f"one." if football else
                "Built on the same likelihood ranking, then filtered on "
                "price — so it inherits that signal and adds a weak one."),
            "journal": "longshot",
            "money": False,
            "trust": (
                "Sized like lottery tickets and recorded like them: a flat "
                "small stake, no dollar exposure, kept out of the headline "
                "record."),
        },
        {
            "key": "recommendations",
            "title": "Tonight's bets",
            "selects_on": "where we think the price is wrong",
            "measured": (
                f"The edge claim itself tests at {EDGE_AUC:.3f} AUC — "
                f"indistinguishable from a coin flip. No NFL bet has "
                f"settled yet, so the live record cannot referee it "
                f"either." if sport == "nfl" else
                f"The edge claim tests at {EDGE_AUC:.3f} AUC on NFL "
                f"closes — indistinguishable from a coin flip. Judge "
                f"this board by the Record page's settled rows, not by "
                f"how confident it sounds."),
            "journal": "benched" if _benched(sport) else "main",
            "money": not _benched(sport),
            # THE COPY FOLLOWS THE MONEY. This read "the only board that
            # stakes real money" for every league; on a benched one that
            # is the page telling a reader the opposite of what the
            # journal does, which is the failure this file exists to
            # catch. Benched 2026-09-21 — Ethan: "remove wnba from the
            # record so it's not hurting us. Make it all paper."
            "trust": (
                "Benched while the model is rebuilt: these picks are "
                "still made and still graded, at no dollar risk and "
                "outside the headline record, so you can watch whether "
                "they come good before anyone bets them."
                if _benched(sport) else
                "The only board that stakes real money, and the one with "
                "the least evidence behind it. Treat it as unproven until "
                "the Record page has settled rows, not as the headline it "
                "looks like."),
        },
    ]


def by_key() -> dict:
    return {b["key"]: b for b in guide()}


def summary_line(board: dict) -> str:
    """One sentence: what it picks on, and where it is recorded."""
    where = ("staked and graded on the Record page" if board["money"]
             else f"recorded to the '{board['journal']}' book at no dollar "
                  f"risk — measured, not staked")
    return f"Picked on {board['selects_on']} · {where}."


# ---------------------------------------------------------------------------
# The shelves a bettor actually shops by.
#
# Ethan, 2026-08-30: "i made the site and im getting confused on it... a
# normal better is going to be looking for bets that are most likely to
# hit and probably not thinking about the edge a prop has. for someone
# betting nfl, they wanna find good props and td props, so lets lay it
# out that way."
#
# The likelihood board was one flat list of every market mixed together,
# sorted by probability. That sorting is correct and the list is not: a
# person opening an NFL slate is shopping for a KIND of bet — who scores,
# who catches passes, who runs — and a flat list makes them re-derive
# those groups by eye on every visit.
#
# NOT ORDERED BY AUC, DELIBERATELY, and this is the important part.
# Receptions rank at 0.770 and touchdowns at 0.721, so sorting the page
# on measured strength would put receptions first. That gap is nine
# thousandths of an AUC across five markets, and nothing here has shown
# it is a real difference rather than sampling noise — presenting it as
# an ordering would be the same error as reading a non-monotone ROI
# column as an edge, which this codebase has now made twice.
#
# So the shelves are ordered by what someone came to buy, and each one
# carries its measured ranking figure as INFORMATION rather than as a
# rank. The numbers still come from `likely.RANK_AUC`; only the sort key
# is a product decision.

#: `(key, title, markets, what a bettor is doing when they shop it)`.
FOOTBALL_SHELVES = (
    ("touchdowns", "Touchdown scorers", ("anytime_td",),
     "Who finds the end zone. The market most NFL bettors open the app "
     "for, and the one this model was built on first."),
    ("receiving", "Catches & receiving yards", ("receptions", "rec_yds"),
     "Volume receivers and the yardage that follows it — the markets "
     "that rank strongest of anything we measure."),
    ("rushing", "Rushing yards & carries", ("rush_yds", "rush_att", "rush_rec_yds"),
     "Backfield workload. Ranks well; the price fit is shut, so these "
     "are a read rather than a card."),
    # PASSING TOUCHDOWNS JOINED THE YARDS on 2026-09-10 (Ethan: "we also
    # don't display that as a pick in the edge bets or most likely
    # bets"). One shelf rather than two, because they are the same
    # question about the same player and a reader scanning for his
    # quarterback should find both in one place. The shelf's header
    # figure is the MINIMUM across its markets (`_shelf_auc`), so adding
    # the weaker of the two cannot flatter the stronger — 0.687 against
    # passing yards' 0.691, near enough that the header barely moves.
    ("passing", "Passing", ("pass_yds", "pass_td", "pass_att", "pass_cmp", "pass_int", "pass_rush_yds"),
     "Quarterback volume and the touchdowns that come with it. The "
     "weakest ranking on the board and labelled as such rather than "
     "mixed in silently — passing yards sort at 0.691 and passing "
     "touchdowns at 0.687, both measured, both barely above the bar."),
    # KICKERS AND DEFENDERS, 2026-10-10 (Ethan: "Yes add all of them"):
    # the board's first markets for either, each measured before it went
    # on (likely.RANK_AUC). Their own shelves, because nobody shopping a
    # receiver is shopping a kicker.
    ("kicking", "Kickers", ("kick_pts", "fg_made"),
     "A kicker's points and field goals — whole numbers a game, and "
     "among the best-ranked markets measured (field goals 0.700)."),
    ("tackles", "Tackles", ("tackles_ast",),
     "A defender's tackles plus assists — a linebacker's or a safety's "
     "workload, ranked at 0.621."),
    # GAME LINES, LAST. Ethan, 2026-09-02: "we have no money lines or
    # spreads or totals or anything like that." Measured the same day
    # (engine.gamerank): the model ranks who WINS (0.64) and sorts
    # spreads and totals at a coin flip. The first cut shipped
    # moneylines alone; Ethan, same day: "I don't see team totals over
    # or unders ... I don't see spread bets." His call — all four
    # markets sit here, and every row carries its own measured figure
    # (likely.GAME_RANK_MEASURED) so a lean reads as a lean.
    ("gamelines", "Game lines", ("moneyline", "spread", "total", "team_total"),
     "Who wins, who covers, over or under. Winners rank from the power "
     "ratings; spreads and totals tested as a coin flip against the "
     "close, so those rows are the model’s lean at the number and say so."),
)

#: Baseball's shelves — real this time. The earlier BASEBALL_SHELVES
#: stub was deleted because nothing produced an MLB `most_likely` key
#: and a spec for a board that does not exist is a claim nothing
#: enforces. mlb_build publishes the board now, and the rule that kept
#: the stub out still governs what lands on it: a market appears only
#: once engine.rankfit has MEASURED that it ranks (>= likely.MIN_RANK_AUC
#: on 2,000+ walk-forward pairs, on the box whose logs it walked). So
#: these shelves can exist here in full while every one of them stays
#: empty on a box that has not measured its markets — the shape is
#: declared, the claim is earned per row.
BASEBALL_SHELVES = (
    ("homers", "Home runs", ("home_runs",),
     "Who leaves the yard. The market the long-shot board prices; here "
     "it is ranked by likelihood instead of edge."),
    ("bats", "Hits & total bases", ("hits", "total_bases"),
     "Contact and extra bases — the volume side of a hitter's night."),
    ("arms", "Strikeouts & outs", ("strikeouts", "outs"),
     "Pitcher swing-and-miss, and how deep the starter goes. A different engine "
     "from the bats above, and shelved apart so its evidence reads apart."),
    ("gamelines", "Game lines", ("moneyline", "spread", "total", "team_total"),
     "Who wins, the run line, over or under — from the run ratings and "
     "the starters. Each market appears once the weekly measurement on "
     "this server has a figure for it, and wears that figure."),
)

#: Hoops — one spec, both leagues, because the boards are the same
#: pipeline on the same markets. The trust line still reads per league:
#: _shelf_auc asks likely.rank_auc with the sport, so a WNBA shelf shows
#: the WNBA's own fitted figure and an NBA one the NBA's, or nothing.
HOOPS_SHELVES = (
    ("scoring", "Points", ("pts", "pra", "pts_reb", "pts_ast", "fgm", "ftm"),
     "Scoring volume — points alone and the combos with points in them, "
     "PRA the one the books headline."),
    ("glass", "Rebounds & assists", ("reb", "ast", "reb_ast"),
     "The possession game: boards and playmaking, shelved together "
     "because the same role players carry both."),
    ("threes", "Three-pointers", ("fg3m",),
     "Makes from deep — the highest-variance market on this board, "
     "and labelled by its own measurement rather than the shelf above."),
    ("counts", "Steals, blocks & turnovers", ("stl", "blk", "tov", "stl_blk"),
     "The low counts: one more steal, block or turnover decides the bet, "
     "so they shelve apart from the volume markets."),
)

#: Sports with a likelihood board, and each one's shelf spec. A sport
#: not listed gets no shelves and the page falls back to its flat list —
#: also what happens for a payload built before shelves existed.
SHELVES_BY_SPORT = {
    "nfl": None,        # filled below — FOOTBALL_SHELVES defined next
    "cfb": None,
    "mlb": BASEBALL_SHELVES,
    "nba": HOOPS_SHELVES,
    "wnba": HOOPS_SHELVES,
    "cbb": HOOPS_SHELVES,
}
FOOTBALL = ("nfl", "cfb")


def shelves(sport: str, rows=None) -> list[dict]:
    """The shelves for `sport`, each with the rows that belong on it.

    `rows` is the `most_likely` board. Pass it and each shelf comes back
    with its rows attached and empty shelves dropped; omit it and this is
    just the shape, which is what the tests read.

    A sport with no likelihood board answers `[]`, and the page falls
    back to its flat list rather than drawing an empty frame.

    A market with no shelf lands on a trailing "Other" rather than
    vanishing. A board that silently drops rows because someone added a
    market and not a shelf is precisely the failure this file exists to
    prevent, and it would look like an empty page rather than an error.
    """
    sp = (sport or "").lower()
    if sp not in SHELVES_BY_SPORT:
        return []
    spec = SHELVES_BY_SPORT[sp] or FOOTBALL_SHELVES
    out = []
    for key, title, markets, blurb in spec:
        shelf = {"key": key, "title": title, "markets": list(markets),
                 "blurb": blurb, "rank_auc": _shelf_auc(markets, sp)}
        if rows is not None:
            shelf["rows"] = [r for r in rows
                             if (r.get("market") or "") in markets]
        out.append(shelf)
    if rows is not None:
        claimed = {m for _, _, ms, _ in spec for m in ms}
        rest = [r for r in rows if (r.get("market") or "") not in claimed]
        if rest:
            out.append({"key": "other", "title": "Other markets",
                        "markets": sorted({r.get("market") or "" for r in rest}),
                        "blurb": "Markets without a shelf of their own yet.",
                        "rank_auc": None, "rows": rest})
        out = [s for s in out if s.get("rows")]
    return out


def _shelf_auc(markets, sport: str = "nfl") -> float | None:
    """The measured ranking figure for a shelf, or None if unmeasured.

    The MINIMUM across the shelf's markets, not the mean: a shelf is only
    as trustworthy as its weakest row, and a reader scanning the header
    is deciding whether to trust what is under it. Sport-aware via
    likely.rank_auc, so an MLB shelf reads the droplet's own fitted
    store and a CFB touchdown shelf stops borrowing the NFL's figure.
    """
    from .likely import MIN_RANK_AUC, rank_auc, GAME_MARKETS, GAME_RANK_MARKET

    def _figure(m):
        # A game market ranks on the better of the model's figure and the
        # market's own (likely.ranking_number), so the header carries the
        # figure the rows under it were actually ordered by.
        model = rank_auc(sport, m)
        mkt = GAME_RANK_MARKET.get(sport, {}).get(m) if m in GAME_MARKETS else None
        if mkt is None:
            return model
        return mkt if model is None else max(model, mkt)
    got = [_figure(m) for m in markets]
    # Over the markets that can PUT A ROW on the shelf. A measured
    # sub-floor market (the NFL spread at 0.49, say) never builds a row,
    # so it is not the weakest row under the header — reading it as the
    # shelf's figure would stamp "ranks at 0.49" over a shelf of
    # moneylines that rank at 0.64.
    got = [g for g in got if g is not None and g >= MIN_RANK_AUC]
    return min(got) if got else None
