"""THE PER-MINUTE RATE LEANS TO HIS NEWEST GAMES (step AKD, 30 November 2026).

A player's rate a minute summed his last twenty games flat: a game three weeks back counted as much as last night's.
On five NBA seasons of ESPN's box scores (2022-2026), each held out, against the board's own rates (points and threes
rebuilt from his shot volume at his long-run percentages; rebounds, assists, steals and blocks read past the twenty
with his older games and his role's league rate), weighting the twenty's games ``0.5 ** (i / half_life)`` (``i``
games back among the games he played, newest first; the twenty's minutes keep their weight beside the older games) was
closer in every season: points 0.23% to 0.55% of the squared error, assists 0.41% to 0.81%, rebounds 0.09% to 0.36%,
threes 0.13% to 0.22% (half-life 10 games, chosen on the other seasons every time), blocks 0.04% to 0.10% and steals
0.00% to 0.03% (half-life 20). Turnovers were worse in 2022 and stay flat. College basketball, against its own board
the same way: points 0.14% to 1.07%, rebounds 0.19% to 0.53%, assists 0.26% to 0.57% (half-life 10 every time); its
threes were worse in 2022 and stay flat. The WNBA's flat rate was worse in 2022 with it, so it reads as before.

Every reader of the twenty takes the same weights: the projection's own rate (`pipeline._rate_per_min`), the
shooting read's shot volume (`shooting.bundle`) and the rates read's twenty (`rates.bundle`), so each one's
rebuilt-over-raw multiplier swaps like for like. Off without a deploy: ``sudo ./deploy/setenv.sh
HOOPS_RATE_RECENCY off``.
"""

from __future__ import annotations

import os

#: Each league's half-life in games, per stat; a stat not named reads its twenty flat.
#: JUDGED AT THE MAIN LINE, EACH LEAGUE AND STAT ON ITS OWN (step AKL, 1 December 2026). The half-lives were first
#: chosen on the squared error. Judged where a pick lives -- the chance of clearing a half point under his recent
#: average, each version with its own calibration fitted on the other seasons, every player-game of five seasons
#: walked through the board's own projection, the minutes decay (AKG) on beside it -- the lean read the NBA's points
#: worse in every season (0.05% to 0.09% of the Brier score), its rebounds a hair worse in 2022 and its assists a hair
#: worse in 2024, and college's rebounds and assists a hair worse in 2022; it read the NBA's threes closer in every
#: season (0.09% to 0.18%), its blocks (0.02% to 0.07%) and college's points (0.05% to 0.19%); its steals were a hair
#: worse in 2022. So the lean stays only where it helps the line: the NBA's threes and blocks, and college's points.
#: Everything else reads its twenty flat again, and a combo whose parts no longer share a half-life reads flat.
HALF_LIFE = {"nba": {"fg3m": 10.0, "blk": 20.0},
             "cbb": {"pts": 10.0}}
ENV = "HOOPS_RATE_RECENCY"
#: A combo reads its parts' half-life when they share one (they do: 10).
PARTS = {"pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"),
         "reb_ast": ("reb", "ast")}


def on() -> bool:
    """The rate leans to his newest games (step AKD) unless the switch says off."""
    return os.environ.get(ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def half_life(league: str | None, stat: str | None) -> float | None:
    """The half-life in games this league's ``stat`` reads its twenty at, or None (flat): an unmeasured league or
    stat, a combo whose parts differ, or the switch off."""
    table = HALF_LIFE.get(str(league or "").lower())
    if not table or not stat or not on():
        return None
    hls = {table.get(p) for p in PARTS.get(stat, (stat,))}
    if None in hls or len(hls) != 1:
        return None
    return hls.pop()


def _played(m) -> bool:
    try:
        return float(m) > 0
    except (TypeError, ValueError):
        return False


def weights(minutes, hl: float | None) -> list[float]:
    """A weight per game, newest first: ``0.5 ** (i / hl)`` with ``i`` counting only the games he played; 0.0 for a
    game he did not. All 1.0 for the played games when ``hl`` is None."""
    out, i = [], 0
    for m in minutes or []:
        if _played(m):
            out.append(0.5 ** (i / hl) if hl else 1.0)
            i += 1
        else:
            out.append(0.0)
    return out
