"""TONIGHT'S STARTING FIVES, LOOKED FOR BEFORE THE TIP (29 December 2026). Off: ``QB_NBA_FIVES=look``.

    python3 -m engine.nbafives           # read now the games that tip within the window, print what the page says, then
                                         # how the fives kept so far compare with who really started

Every NBA team names its five half an hour before the tip, and the site never hears it: the box scores it reads after a
game say who started, and nobody has looked whether the same page says so before one. IT IS WORTH HEARING: knowing the
five outright takes 5.5 to 6.0% off the squared error of the minutes and 0.9 to 1.2% off the points, each season held out
(engine/nba/starters, 4 November); one man in eleven does not do tonight what he did last time.

THIS IS THE LOOK, AND ONLY THE LOOK. While it is on, a build that runs in the `WINDOW_MIN` minutes before a game asks
ESPN's page for that game once (the page the site already reads after it, kept under a name of its own so the box score's
copy is never the early one) and keeps the first and the last five it named for each club, with the time. No number, no
pick and no word on the site reads it. What it must show before anything does (`read`): that the page names a five before
the tip at all, how many minutes before, and that they are the men who started.

A page that cannot be read, or that says nothing yet, is counted and costs the build nothing. Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import time

from . import feedstate as _feedstate
from .pricedplayers import _same

ENV = "QB_NBA_FIVES"
#: Asked from this many minutes before the tip, and no more often than `EVERY_S` a game.
WINDOW_MIN, EVERY_S = 75, 240
KEEP_DAYS, TIMEOUT_S = 60, 15


def on() -> bool:
    return os.environ.get(ENV, "off").strip().lower() in ("look", "on", "1", "true", "yes")


def path() -> str:
    return _feedstate.path("nba_fives.json")


def fives(page) -> dict:
    """{club: [the men the page marks as starting]} wherever in the page a club's athletes are listed; a club with any
    number but five is left out."""
    from .divisions import canonical
    out: dict = {}

    def walk(x, club):
        if isinstance(x, dict):
            t = x.get("team")
            if isinstance(t, dict) and t.get("abbreviation"):
                club = canonical("nba", str(t["abbreviation"]).strip())
            who = x.get("athlete")
            if club and x.get("starter") is True and isinstance(who, dict) and who.get("displayName"):
                men = out.setdefault(club, [])
                if who["displayName"] not in men:
                    men.append(who["displayName"])
            for v in x.values():
                walk(v, club)
        elif isinstance(x, list):
            for v in x:
                walk(v, club)
    walk(page, "")
    return {t: m for t, m in out.items() if len(m) == 5}


def _load() -> dict:
    try:
        with open(path()) as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(d: dict) -> None:
    os.makedirs(os.path.dirname(path()) or ".", exist_ok=True)
    tmp = path() + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(d, fh, separators=(",", ":"))
    os.replace(tmp, path())


def _page(game_id: str) -> dict:
    from .sources import espnhoops as E
    from .sources.fetch import fetch_espn_text, fetch_text
    return json.loads(fetch_espn_text(f"{E._base('nba')}/summary?event={game_id}", f"fives_nba_{game_id}.json", ttl=60,
                                      user_agent=E.OUR_AGENT,
                                      fetch=lambda *a, **k: fetch_text(*a, timeout=TIMEOUT_S, **k)))


def _slate(day: str) -> list:
    from .sources import espnhoops
    return espnhoops.load_day(day, league="nba")


def look(day: str, now: float | None = None, slate=None, page=None) -> dict:
    """One look at the games of ``day`` that tip within the window. Answers {"asked", "named", "failed"}."""
    now = time.time() if now is None else now
    data, said = _load(), {"asked": 0, "named": 0, "failed": 0}
    kept = data.setdefault(day, {})
    for g in (slate or _slate)(day):
        try:
            tip = _dt.datetime.fromisoformat(str(g.get("kickoff") or "").replace("Z", "+00:00")).timestamp()
        except ValueError:
            continue
        if not g.get("game_id") or not 0 < tip - now <= WINDOW_MIN * 60:
            continue
        r = kept.setdefault(f"{g['away']}@{g['home']}", {"tip": tip, "looks": 0, "failed": 0, "first": {}, "last": {}})
        if now - r.get("at", 0) < EVERY_S:
            continue
        r["tip"], r["at"] = tip, now
        said["asked"] += 1
        try:
            got = fives((page or _page)(str(g["game_id"])))
        except Exception as exc:                             # noqa: BLE001 - counted, and said by `read`
            r["failed"], r["why"] = r["failed"] + 1, type(exc).__name__
            said["failed"] += 1
            continue
        r["looks"] += 1
        for t, men in got.items():
            r["first"].setdefault(t, [now, men])
            r["last"][t] = [now, men]
        said["named"] += len(got)
    floor = (_dt.date.fromisoformat(day) - _dt.timedelta(days=KEEP_DAYS)).isoformat()
    for d in [d for d in data if d < floor or not data[d]]:
        del data[d]
    if said["asked"]:
        _save(data)
    return said


def read(conn) -> list:
    """What the kept looks amount to, against the men the box scores say started."""
    from .divisions import canonical
    data = _load()
    if not data:
        return ["no look kept yet"]
    looks = failed = clubs = named = right = whole = 0
    before = []
    for day, games in sorted(data.items()):
        began: dict = {}
        for t, n in conn.execute("SELECT team, player FROM player_game_logs WHERE sport='nba' AND market='min' AND period=? "
                                 "AND position='S'", (day,)):
            began.setdefault(canonical("nba", t), set()).add(_same(n))
        for g in games.values():
            looks, failed, clubs = looks + g["looks"], failed + g["failed"], clubs + 2 * bool(g["looks"])
            named += len(g["last"])
            before += [(g["tip"] - at) / 60 for at, _m in g["first"].values()]
            for t, (_at, men) in g["last"].items():
                if len(began.get(t) or ()) == 5:
                    whole += 1
                    right += len({_same(m) for m in men} & began[t])
    before.sort()
    out = [f"{len(data)} days, {looks} pages read, {failed} could not be read; a five was named before the tip for {named} of "
           f"{clubs} clubs"]
    if before:
        out.append(f"  first seen {before[len(before) // 2]:.0f} minutes before the tip in the middle case")
    if whole:
        out.append(f"  against who started: {right} of {5 * whole} men right, {whole} clubs whose game is on file")
    return out


def main() -> int:
    import sqlite3
    from .db import DEFAULT_DB
    from .slateday import baseball_day
    day = baseball_day()
    said = look(day)
    print(f"{day}: asked about {said['asked']} game(s) that tip within {WINDOW_MIN} minutes, {said['failed']} could not be read, "
          f"{said['named']} club(s) had a five named")
    for game, r in (_load().get(day) or {}).items():
        print(f"  {game}: " + ("; ".join(f"{t} {', '.join(m)}" for t, (_a, m) in r["last"].items())
                                or r.get("why") or "no five on the page yet"))
    print("\n".join(read(sqlite3.connect(f"file:{DEFAULT_DB}?mode=ro", uri=True))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
