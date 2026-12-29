"""WHO THE SPORTSBOOKS TOOK DOWN, IN BASKETBALL (29 December 2026).

    python3 -m engine.hoopsdown          # how often such a man really sat, off the box's own games (reads only)

A sportsbook that takes every bet on a man off its board has usually heard something. The odds reader has marked such men
on every league's games since 26 September (engine/pricedplayers, `Game.pulled_players`): football's and hockey's reports
say so, and basketball's build only left such a man out of its matchup reads, without a word. In college basketball it is the only word there is on who sits: ESPN's
college injury list named nobody on 23 November and nobody on 29 December.

WHAT IT DOES
  * A man who runs `REGULAR` minutes or more, priced in an earlier look at the odds and by no book in the newest one
    before the tip, and on no injury list: the report says so, reads nobody as "could shine" on him (the house rule for
    every league, engine/availability), and the changes log carries it.
  * It keeps who was taken down, who has no price though `TEAM_PRICED` of his team-mates do, and who was priced
    (`note`), so that `read` can say how often each really sat. The second kind is kept and not said: college
    football's bowls showed it to be a sign (engine/cfb/bowls), and nobody has measured it for basketball.
  * ``QB_HOOPS_DOWN=on`` also gives a man taken down to the board as out: his team-mates' minutes then move as they do
    for any man ruled out. OFF until `read` has shown what such a man does and the owner says so.

It asks nobody for anything: the prices are the ones the build has just read. Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import time

from . import feedstate as _feedstate
from .pricedplayers import _same

ENV = "QB_HOOPS_DOWN"
LEAGUES = ("nba", "cbb")
#: Minutes a game over his last ten that make a man worth a line, and how many of a team's men must have a price before
#: one without is worth keeping (the bar college football's bowls use).
REGULAR, TEAM_PRICED = 15.0, 4
KEEP_DAYS = 120
STATUS = "Out"
WHY = "every sportsbook took this player's bets down"


def on() -> bool:
    return os.environ.get(ENV, "off").strip().lower() in ("on", "1", "true", "yes")


def path() -> str:
    return _feedstate.path("hoops_down.json")


def _stamp(kickoff) -> float | None:
    try:
        t = _dt.datetime.fromisoformat(str(kickoff or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=_dt.timezone.utc)).timestamp()


def regulars(hist: dict, team: str) -> dict:
    """{name: minutes a game over his last ten} of the club's men who run `REGULAR` or more and played its last game."""
    mine = {n: h for n, h in (hist or {}).items() if h.get("team") == team and h.get("dates")}
    last = max((h["dates"][0] for h in mine.values()), default="")
    out = {}
    for n, h in mine.items():
        mins = [float(m) for m in (h.get("minutes") or [])[:10] if m is not None]
        if h["dates"][0] == last and mins and sum(mins) / len(mins) >= REGULAR:
            out[n] = round(sum(mins) / len(mins), 1)
    return out


def tonight(games: list, hist: dict, listed: dict) -> dict:
    """{"AWY@HOM": {"kick", "at", "down": {name: min}, "bare": {...}, "priced": {...}, "team": {name: club}}} for each game
    whose newest look at the prices came before its tip. ``games`` the slate's (engine/models.Game), ``hist`` the
    build's player history, ``listed`` the men some injury list names, who are left out of the first two."""
    out: dict = {}
    for g in games or []:
        names, at = getattr(g, "priced_players", None), getattr(g, "priced_at", None)
        kick = _stamp(getattr(g, "kickoff", ""))
        if not names or not at or (kick is not None and at >= kick):
            continue
        have = {_same(n) for n in names}
        gone = {_same(n) for n in getattr(g, "pulled_players", None) or []}
        row = {"kick": kick, "at": float(at), "down": {}, "bare": {}, "priced": {}, "team": {}}
        for team in (g.away, g.home):
            men = regulars(hist, team)
            up = sum(1 for n, h in (hist or {}).items() if h.get("team") == team and _same(n) in have)
            for n, m in men.items():
                k = "priced" if _same(n) in have else "down" if _same(n) in gone else "bare"
                if k != "priced" and (n in listed or up < TEAM_PRICED):
                    continue
                row[k][n], row["team"][n] = m, team
        out[f"{g.away}@{g.home}"] = row
    return out


def overlay(injuries: dict, found: dict) -> dict:
    """``injuries`` (nba_build.hoops_injuries) with the men taken down added as out, for the build to read when `on`."""
    from .sources.oddsapi import normalize_name
    out = dict(injuries or {})
    for row in (found or {}).values():
        for n in row["down"]:
            out.setdefault(normalize_name(n), {"player": n, "status": STATUS, "injury": WHY})
    return out


def _load() -> dict:
    try:
        with open(path()) as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def note(league: str, day: str, found: dict, now: float | None = None) -> int:
    """Keep tonight's: each man's first and last time in each state, so a price that came back is known for one. Answers
    how many games are kept for the day."""
    if not found:
        return 0
    now = time.time() if now is None else now
    data = _load()
    days = data.setdefault(league, {})
    kept = days.setdefault(day, {})
    for game, row in found.items():
        g = kept.setdefault(game, {"men": {}})
        g["kick"] = row["kick"]
        for state in ("down", "bare", "priced"):
            for n, m in row[state].items():
                r = g["men"].setdefault(n, {"team": row["team"][n], "min": m})
                r[state] = [r.get(state, [row["at"]])[0], row["at"]]
                r["now"] = state
    floor = (_dt.datetime.fromtimestamp(now, _dt.timezone.utc).date() - _dt.timedelta(days=KEEP_DAYS)).isoformat()
    for d in [d for d in days if d < floor]:
        del days[d]
    os.makedirs(os.path.dirname(path()) or ".", exist_ok=True)
    tmp = path() + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(data, fh, separators=(",", ":"))
    os.replace(tmp, path())
    return len(kept)


def words(names: list, read: bool = True) -> str:
    """The report's line on the men taken down; "" for none. ``read``: the injury list answered this build; when it did
    not, a man it names may be here, and the line must not say it is silent about him."""
    names = [n for n in names or [] if n]
    if not names:
        return ""
    who = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    one = len(names) == 1
    return (f"Every sportsbook we read has taken its bets on {who} down since an earlier look, and "
            f"{'no injury report says why' if read else 'we could not read the injury report'}. That can be the first sign {'a player' if one else 'players'} will not play, so check "
            f"before you bet on {'this one' if one else 'them'} or the teammates")


# ═══ what such men did ═══════════════════════════════════════════════════════════════
def grade(data: dict, played: dict, league: str, lead_s: float = 0.0) -> dict:
    """{state: [men, sat]} over the kept games whose box is in: ``played`` {(day, team): {name key: minutes}}. A man
    counts in the state he held ``lead_s`` seconds before the tip."""
    out = {s: [0, 0] for s in ("down", "bare", "priced")}
    for day, games in (data.get(league) or {}).items():
        for g in games.values():
            for n, r in (g.get("men") or {}).items():
                box = played.get((day, r.get("team")))
                if not box:
                    continue
                cut = (g["kick"] - lead_s) if g.get("kick") else None
                held = [(r[s][0], s) for s in out if s in r and (cut is None or r[s][0] <= cut)]
                if not held:
                    continue
                s = max(held)[1]
                out[s][0] += 1
                out[s][1] += not box.get(_same(n))
    return out


def read(conn, league: str) -> list:
    """The lines `python3 -m engine.hoopsdown` prints for one league."""
    data = _load()
    days = sorted(data.get(league) or {})
    if not days:
        return [f"{league.upper()}: nothing kept yet"]
    played: dict = {}
    for team, day, name, v in conn.execute(
            "SELECT team, period, player, value FROM player_game_logs WHERE sport=? AND market='min' AND period>=? "
            "AND period<=?", (league, days[0], days[-1])):
        if v:
            played.setdefault((day, team), {})[_same(name)] = float(v)
    lines = [f"{league.upper()}: kept since {days[0]}, {len(days)} days"]
    for lead, said in ((0, "at the tip"), (90 * 60, "90 minutes before")):
        got = grade(data, played, league, lead)
        lines.append(f"  {said}: " + "; ".join(
            f"{what} {n} men, {sat} did not play ({100 * sat / n:.0f} in 100)" if n else f"{what} none"
            for what, (n, sat) in (("taken down", got["down"]), ("no price though team-mates have one", got["bare"]),
                                   ("priced", got["priced"]))))
    return lines


def main() -> int:
    import sqlite3
    from .db import DEFAULT_DB
    conn = sqlite3.connect(f"file:{DEFAULT_DB}?mode=ro", uri=True)
    for league in LEAGUES:
        print("\n".join(read(conn, league)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
