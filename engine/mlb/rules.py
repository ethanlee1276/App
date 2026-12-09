"""MLB betting rules.

Same discipline as the NFL engine, with baseball's own holds:
  * confidence and edge thresholds;
  * **lineup hold** — a hitter prop is suppressed until the player is in a
    posted lineup (the MLB analogue of the NFL injury hold);
  * postponement-risk warnings flow through from the weather engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..rules import RuleConfig, game_has_started, condition
from ..betting import Recommendation
from .models import MLBProp, MLBGame, HITTER_MARKETS
from .projection import MLBProjection


#: EACH RULE BEHIND ITS OWN SWITCH (the December audit's MLB fix #6, the off-season job; the owner's yes, 9 December
#: 2026). The brief's ablation (one rule off at a time, last season's second half held out: engine/mlb/ablate,
#: `homecheck.py mlbrules`) needs each rule to be switchable, and a rule the ablation says costs money is turned off
#: here, by name, without a deploy: QB_MLB_RULES_OFF="edge,juice". A rule switched off still records its check,
#: passed and marked so, and never blocks a pick. Every rule is on unless named.
RULE_KEYS = ("grade", "kelly", "pregame", "confidence", "edge", "juice", "book", "lineup")
OFF_ENV = "QB_MLB_RULES_OFF"


def rules_off() -> frozenset:
    """The rules switched off on this box (QB_MLB_RULES_OFF, comma-separated names from RULE_KEYS); empty by default.
    A name that is not a rule is ignored, so a typo switches nothing off."""
    import os
    raw = os.environ.get(OFF_ENV, "")
    return frozenset(k for k in (x.strip().lower() for x in raw.split(",")) if k in RULE_KEYS)


@dataclass
class MLBRuleDecision:
    recommend: bool
    warnings: list[str] = field(default_factory=list)
    #: Every condition, passed or failed — see engine/rules.RuleDecision
    #: for why the passes matter as much as the failures.
    checks: list[dict] = field(default_factory=list)


def apply_mlb_rules(rec: Recommendation, prop: MLBProp, game: MLBGame,
                    proj: MLBProjection,
                    config: RuleConfig | None = None, off=None) -> MLBRuleDecision:
    """Every rule's check on one prop, and whether it is a pick: a pick passes every rule switched on (``off``, the
    names switched off; the box's own QB_MLB_RULES_OFF when not given)."""
    config = config or RuleConfig()
    off = rules_off() if off is None else frozenset(off)
    warnings: list[str] = list(proj.warnings)
    checks: list[dict] = []
    recommend = True

    def check(key, label, passed, value, limit):
        """One rule's check: a rule switched off passes, says so, and blocks nothing."""
        if key in off:
            checks.append(condition(key, label, True, f"{value} (switched off)", limit))
            return True
        checks.append(condition(key, label, passed, value, limit))
        return passed

    if not check("grade", "Model grade", rec.grade != "Pass", rec.grade, "anything but Pass"):
        recommend = False
    # Kelly sizing it at zero means that AT THIS PRICE, with our own
    # probability, the bet is negative expectation. The grade and the stake
    # measure different things — the grade is how much we trust the read
    # (edge 40%, pitcher certainty 15%, lineup certainty 15%...), the stake
    # is whether the price is worth taking — and they can disagree, because
    # the edge bar compares us to the DE-VIGGED fair number while Kelly
    # compares us to the price actually on offer. A pick can beat fair by
    # 2% and still lose to the vig.
    #
    # Nothing checked this, so such a pick was flagged recommended, shown on
    # the board, and then skipped by the journal — landing in no bucket at
    # all. The board said "pick" and every other surface disagreed. A pick
    # we would not stake is not a pick; it is paper-tracked instead (see
    # ledger.log_priced_out).
    priced_out = (rec.stake_units or 0) <= 0 and rec.grade != "Pass"
    if not check("kelly", "Worth a stake at this price", not priced_out,
                 f"{(rec.stake_units or 0):.2f}u", "above 0.00u"):
        recommend = False
        warnings.append(
            f"Priced out — the read is a {rec.grade}, but at {rec.odds:+d} "
            f"Kelly sizes it at 0.00u: the book's number already matches "
            f"ours. Tracked on paper, never staked.")

    started = config.block_live_games and game_has_started(game)
    if not check("pregame", "Game not yet started", not started,
                 "started" if started else "not started", "pre-game only"):
        recommend = False
        warnings.append("Game already started — this is a pre-game model and "
                        "cannot price an in-play market")

    if not check("confidence", "Confidence", rec.confidence >= config.min_confidence,
                 f"{rec.confidence}/10", f"{config.min_confidence:g} or better"):
        recommend = False
        warnings.append(f"Below confidence threshold "
                        f"({rec.confidence} < {config.min_confidence})")

    if not check("edge", "Edge over the price", rec.edge >= config.min_edge,
                 f"{rec.edge:+.1%}", f"{config.min_edge:+.1%} or better"):
        recommend = False
        warnings.append(f"Edge too small ({rec.edge:+.1%})")

    if not check("juice", "Price worth laying", rec.odds >= config.max_juice,
                 f"{rec.odds:+d}", f"{config.max_juice:+d} or better"):
        recommend = False
        warnings.append(f"Too much juice ({rec.odds:+d}) — pays too little for the risk")

    # FANDUEL OR DRAFTKINGS (engine/odds.MAIN_BOOKS, 8 December 2026), as `engine.rules.apply_rules` holds it.
    if rec.has_market:
        from ..odds import takes_main, NOT_MAIN
        main = takes_main(rec.book)
        if not check("book", "Posted at FanDuel or DraftKings", main,
                     rec.book or "no book", "FanDuel or DraftKings"):
            recommend = False
            warnings.append(f"{NOT_MAIN[0].upper()}{NOT_MAIN[1:]} — {rec.book}'s price")

    # Lineup hold: no bet on a hitter who isn't in a confirmed lineup. A
    # PROJECTED lineup (last game's order, used so the board can price the
    # morning board) gives a hitter a real spot — the game-level flag is what
    # says nothing official has posted, so check it too or projected players
    # would sail through to the journal.
    if prop.market in HITTER_MARKETS:
        posted = bool(prop.lineup_spot != 0 and game.lineups_confirmed)
        # A pitcher prop has no batting order, so the hold is reported only
        # where it applies rather than as a condition nobody weighed.
        if not check("lineup", "In a posted lineup", posted,
                     f"batting {prop.lineup_spot}" if prop.lineup_spot else "not in the card", "confirmed card"):
            recommend = False
            warnings.append(f"{prop.player} not in a confirmed lineup — "
                            f"hold until the card is posted")

    return MLBRuleDecision(recommend=recommend, warnings=warnings,
                           checks=checks)
