"""Two hockey players with one name, each with his own lines (29 December 2026).

    python3 -m engine.nhlnames            # the stored games still under the one name; writes nothing
    python3 -m engine.nhlnames --apply    # give each man his own lines in them

Vancouver has two Elias Petterssons, a center and a defenseman. Every table here files a game under the player's name,
and a box score lists the defensemen after the forwards, so on each night both dressed the defenseman's line replaced
the center's: 62 of the center's 74 games last season and all 27 of this one. The books quote the center, and his
props stood on a man with 0.15 points a game in place of his own 0.93.

ONE OF THEM GOES BY A NAME OF HIS OWN (`OWN_NAME`), by the league's player id, wherever an id becomes a name: the box
score, the shots, the shifts, the live rink, the rosters and the photos. The injury board has no league id, so it is
told by name and position (`by_position`). The man the books quote keeps the plain name. The night's roster read says
when the league has a new pair (nhldata.refresh_rosters, "shared"): give one of them a line here.

THE GAMES STORED BEFORE put themselves right: the night's hockey pass (engine/maintenance) runs `split`, and the
command is for looking. A game whose row under the plain name stands at the other man's position is read again from
its box score (the copy on disk, or the league's), both men's lines are stored, and its shots and assists are named
again from its play-by-play. A game put right is not found again, so each is read once. A box that will not load is
left as it was and tried again the next night.
"""

from __future__ import annotations

import argparse
import json
import sys

#: {the league's player id: the name his rows are kept under}, the plain name with his position after it.
OWN_NAME = {
    "8483678": "Elias Pettersson (D)",        # Vancouver's defenseman; the center is 8480012
}
#: {(the plain name, his position): his own name}, for a feed with no league id.
AT_POSITION = {(own.rsplit(" (", 1)[0], own.rsplit("(", 1)[1].rstrip(")")): own for own in OWN_NAME.values()}
#: The most stored games one night reads again, newest first (each is a box score and a play-by-play).
NIGHTLY = 60


def own_name(pid, name: str) -> str:
    """The name this player's rows are kept under: a name of his own where two men share one, else ``name``."""
    return OWN_NAME.get(str(pid or ""), name)


def by_position(name: str, position) -> str:
    """`own_name` for a feed with no league id: the plain name at the other man's position is the other man."""
    return AT_POSITION.get((name, str(position or "").upper()), name)


def namesakes(name: str) -> list[str]:
    """The other men of this plain name, each under his own: none for a name one man has to himself."""
    return [own for (plain, _position), own in AT_POSITION.items() if plain == name]


def found(conn) -> list[dict]:
    """``[{season, period, team, plain, own}]``, newest first: the stored games whose row under the plain name stands
    at the other man's position, so the other man's line is filed as his."""
    out = []
    for (plain, position), own in AT_POSITION.items():
        for season, period, team in conn.execute(
                "SELECT DISTINCT season, period, team FROM player_game_logs WHERE sport='nhl' AND player=? "
                "AND position=?", (plain, position)):
            out.append({"season": int(season), "period": str(period), "team": team, "plain": plain, "own": own})
    return sorted(out, key=lambda g: g["period"], reverse=True)


def _league_id(conn, g: dict) -> str:
    """The league's id of a stored game, "" where its row carries none."""
    row = conn.execute("SELECT extra FROM games WHERE sport='nhl' AND season=? AND period=? AND ? IN (home, away)",
                       (g["season"], g["period"], g["team"])).fetchone()
    try:
        return str((json.loads(row[0] or "{}") or {}).get("nhl_id") or "") if row else ""
    except (TypeError, ValueError, AttributeError):
        return ""


def split(conn, limit: int = NIGHTLY, fetch_box=None, fetch_pbp=None, fetch_person=None) -> dict:
    """Give each man his own lines in the stored games `found` names. Returns {"games", "lines", "shots", "left",
    "skipped"}: a game whose box, or a man's full name, will not load is skipped with its rows as they were."""
    from . import db
    from .sources import nhldata, nhlpbp
    from .sources.fetch import DataUnavailable
    fetch_box = fetch_box or (lambda gid: nhldata.fetch_boxscore(gid, ttl=nhldata.FINAL_BOX_TTL))
    fetch_pbp = fetch_pbp or (lambda gid: nhlpbp.fetch_pbp(gid, ttl=nhlpbp.FINAL_TTL))
    todo = found(conn)
    out: dict = {"games": 0, "lines": 0, "shots": 0, "left": 0, "skipped": []}
    # A stored shot carries its shooter's id, so his own are named without reading anything.
    for pid, own in OWN_NAME.items():
        out["shots"] += conn.execute("UPDATE nhl_shots SET shooter=? WHERE shooter=? AND shooter_id=?",
                                     (own, own.rsplit(" (", 1)[0], pid)).rowcount
    conn.commit()
    for g in todo[:limit]:
        gid = _league_id(conn, g)
        try:
            if not gid:
                raise DataUnavailable("no league id on file")
            players = nhldata.parse_boxscore(fetch_box(gid))
            short = {p["short"] for p in players if own_name(p["pid"], "") == g["own"]}
            men = [p for p in players if p["short"] in short]
            names = nhldata.full_names(conn, {p["pid"] for p in men}, fetch=fetch_person or nhldata.fetch_player)
            if not men or any(p["pid"] not in names for p in men):
                raise DataUnavailable("a player's name would not load" if men else "he is not in its box score")
        except DataUnavailable as exc:
            out["skipped"].append(f"{g['period']} {g['team']}: {exc}")
            continue
        rows = [r for r in nhldata.log_rows(men, names, g["period"], g["season"])
                if r["player"] in (g["plain"], g["own"])]
        conn.execute("DELETE FROM player_game_logs WHERE sport='nhl' AND season=? AND period=? AND player=?",
                     (g["season"], g["period"], g["plain"]))
        out["lines"] += db.upsert_player_logs(conn, rows)
        # Its goals name who set them up, so they are named again from the play-by-play.
        nhlpbp.ingest_game(conn, gid, g["period"], g["season"], fetch=fetch_pbp)
        out["games"] += 1
    out["left"] = len(todo) - out["games"]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m engine.nhlnames",
                                 description="Give two NHL players with one name their own lines in the games stored "
                                             "before they were told apart.")
    ap.add_argument("--apply", action="store_true", help="write them (without it, nothing is written)")
    ap.add_argument("--limit", type=int, default=NIGHTLY, help=f"games to read again (default {NIGHTLY})")
    a = ap.parse_args(argv)
    from . import db
    conn = db.connect()
    try:
        todo = found(conn)
        print(f"NHL: {len(todo)} stored game(s) with one man's line under the other's name"
              + (f", {todo[-1]['period']} to {todo[0]['period']}" if todo else ""))
        if a.apply and todo:
            got = split(conn, a.limit)
            print(f"  {got['games']} game(s) put right, {got['lines']} line(s) stored, {got['left']} left")
            for line in got["skipped"][:10]:
                print(f"  skipped {line}")
        elif todo:
            print("\nNothing written. The night puts them right itself; --apply does it now.")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
