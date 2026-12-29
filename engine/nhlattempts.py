"""Hockey's shots on goal read off every attempt (8 December 2026; the shots model's open step).

THE READ. The board prices a skater's shots on goal off his own shots on goal a minute over his newest games, shrunk
toward his position's rate by PRIOR_MINUTES (engine/nhl/model.skater_projection). His shots on goal are only the
attempts that reached the net. The box keeps every attempt of every game (engine/sources/nhlpbp -> nhl_shots: on
goal, a goal, missed or blocked), and a skater tries about twice as often as he puts one on net, so a rate read off
his attempts carries less of the dice: his attempts a minute read the same way (the same weights, his position's
attempts a minute as the prior), times the share of his attempts that reach the net, shrunk toward his position's
share by ``k`` attempts. A man who has been missing the net more than his position does is read back toward it. The
board's number is a blend: (1 - w) x the shots read + w x the attempts read.

WHETHER IT HELPS IS THE BOX'S TO SAY. Every Wednesday (engine/maintenance._run_deep_refit) ``fit`` walks every
skater's games of the newest two seasons forward, each game read only off the games before it and at his real ice
time that night, so only the read of his rate is judged, and scores each blend on its Poisson deviance against the
shots on goal his box score settled on. The blend and its shrink are chosen on the older half of the games and
judged on the newer half against the shots read alone, the skaters' own sums taken as one look each (a man's games
share his role). It is adopted only past ADOPT_Z standard errors on MIN_JUDGED games or more. ``adopted`` hands the
board the fit only then; the board reads attempts only then (nhl_build.build) and only for shots on goal. Nothing
here changes a number until the box has said yes.
"""

from __future__ import annotations

import datetime as _dt
import json
import math
import os
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIT_PATH = ROOT / "data" / "cache" / "nhl_attempts_fit.json"
#: An attempt that reached the net (nhl_shots.kind): a shot on goal or a goal.
ON_NET = ("goal", "sog")
#: The blends tried (the attempts read's weight) and the share's shrink, in attempts.
WEIGHTS = tuple(round(i / 10, 1) for i in range(11))
SHARE_KS = (60.0, 150.0, 400.0)
#: A game is judged once the skater has this many earlier games with his attempts on file.
MIN_PRIOR = 5
#: Adopted past this many standard errors on the newer half, on this many of its games or more.
ADOPT_Z = 2.0
MIN_JUDGED = 3000
#: The seasons a fit reads: the newest this many in nhl_shots.
SEASONS = 2


def _model():
    from .nhl import model as M
    return M


def counts(conn, since: str | None = None) -> dict:
    """``{(shooter, date): (attempts, on net)}`` off nhl_shots, every attempt of every game from ``since`` on (the
    shooter's name as the play-by-play gives it; empty names left out).

    ``+shooter`` keeps the count off the shooters' index: grouping by it, SQLite fetched every attempt of every
    season one man at a time (0.8 seconds against 0.17 for two of six seasons here, on the box's SQLite)."""
    q = ("SELECT shooter, date, COUNT(*), SUM(CASE WHEN kind IN ('goal', 'sog') THEN 1 ELSE 0 END) "
         "FROM nhl_shots WHERE +shooter != ''")
    args: list = []
    if since:
        q += " AND date >= ?"
        args.append(since)
    return {(r[0], r[1]): (int(r[2] or 0), int(r[3] or 0)) for r in conn.execute(q + " GROUP BY +shooter, date", args)}


def _stands_on(conn) -> list:
    """What `counts` is made from, in a few seeks: the highest rowid of nhl_shots (an attempt added or read again is
    filed above every other, engine/db.upsert_nhl_shots) and every shooter's name (an attempt handed to another man
    where it stands keeps its rowid)."""
    names = [r[0] for r in conn.execute(
        "WITH RECURSIVE n(who) AS (SELECT MIN(shooter) FROM nhl_shots WHERE shooter > '' UNION ALL "
        "SELECT (SELECT MIN(shooter) FROM nhl_shots WHERE shooter > n.who) FROM n WHERE n.who IS NOT NULL) "
        "SELECT who FROM n WHERE who IS NOT NULL")]
    return [conn.execute("SELECT MAX(rowid) FROM nhl_shots").fetchone()[0], names]


def attach(conn, players: dict) -> int:
    """Each skater's games (engine/nhl/model.player_games) take ``att`` and ``onnet`` where nhl_shots holds his
    attempts that night; a game with none on file is left as it is. Returns the games that took them.

    KEPT UNTIL AN ATTEMPT IS ADDED OR CHANGED (engine/logcache, 29 December 2026): the count was 26.5 and 19.1
    seconds of the hockey build on the box, every build, for attempts that arrive with a game's play-by-play."""
    from . import logcache
    since = min((g.get("date") or "" for p in players.values() for g in p.get("games") or []), default="")
    got = logcache.memo(conn, "nhl_attempts", "nhl", None, lambda: counts(conn, since or None), code=__file__,
                        extra=[since, *_stands_on(conn)])
    n = 0
    for name, p in players.items():
        if p.get("position") == "G":
            continue
        for g in p.get("games") or []:
            c = got.get((name, g.get("date")))
            if c is not None:
                g["att"], g["onnet"] = float(c[0]), float(c[1])
                n += 1
    return n


def _grp(position) -> str:
    return "D" if position == "D" else "F"


def priors(players: dict) -> dict:
    """``{grp: {"att": attempts a 60, "share": on net over attempts}, "ratio": the box scores' shots on goal over the
    play-by-play's on net}``, over every skater game with his attempts on file. The ratio carries the attempts read
    to the box score's count (the play-by-play drops the odd attempt it cannot place)."""
    tot: dict = {}
    sog = onnet = 0.0
    for p in players.values():
        if p.get("position") == "G":
            continue
        t = tot.setdefault(_grp(p.get("position")), [0.0, 0.0, 0.0])
        for g in p.get("games") or []:
            if g.get("att") is None or not g.get("toi"):
                continue
            t[0] += g["att"]
            t[1] += g["onnet"]
            t[2] += g["toi"]
            sog += g.get("sog", 0.0)
            onnet += g["onnet"]
    out = {grp: {"att": a / max(m, 1.0) * 60.0, "share": (o / a) if a else 0.5} for grp, (a, o, m) in tot.items()}
    out["ratio"] = (sog / onnet) if onnet else 1.0
    return out


def attempts_rate(games: list, grp: str, fit: dict) -> float | None:
    """His shots on goal a 60 read off his attempts (``games`` newest first, as skater_projection reads them): his
    attempts a minute by the model's own weights and shrink, times his on-net share shrunk by the fit's ``k``,
    carried to the box score's count. None under MIN_PRIOR games with attempts on file."""
    M = _model()
    pr = (fit.get("priors") or {}).get(grp) or {}
    if not pr:
        return None
    a = o = t = 0.0
    n = 0
    for i, g in enumerate(games):
        if g.get("att") is None or not g.get("toi"):
            continue
        w = M._w(i, M.RATE_HALF_LIFE)
        a += w * g["att"]
        o += w * g["onnet"]
        t += w * g["toi"]
        n += 1
    if n < MIN_PRIOR:
        return None
    pm = M.PRIOR_MINUTES
    att60 = (a + pr["att"] * pm / 60.0) / (t + pm) * 60.0
    k = float(fit.get("k") or SHARE_KS[1])
    share = (o + pr["share"] * k) / (a + k)
    return att60 * share * float((fit.get("priors") or {}).get("ratio") or 1.0)


def _logs(conn, since: str | None) -> dict:
    """Every skater's shots on goal and ice time a game from ``since`` on, newest first, as
    engine/nhl/model.player_games reads them but every game of the window (the board keeps its newest
    RECENT_GAMES; a walk forward needs them all)."""
    q = ("SELECT player, team, position, period, market, value FROM player_game_logs WHERE sport='nhl' "
         "AND market IN ('sog', 'toi')")
    args: list = []
    if since:
        q += " AND period >= ?"
        args.append(since)
    out: dict = {}
    for r in conn.execute(q, args):
        p = out.setdefault(r[0], {"team": r[1], "position": r[2], "games": {}})
        p["games"].setdefault(r[3], {"date": r[3]})[r[4]] = float(r[5] or 0)
    for p in out.values():
        p["games"] = sorted(p["games"].values(), key=lambda g: g["date"], reverse=True)
    return out


def _dev(y: float, mu: float) -> float:
    """A game's Poisson deviance."""
    mu = max(mu, 1e-9)
    return 2.0 * ((y * math.log(y / mu) if y > 0 else 0.0) - (y - mu))


def walk(players: dict, pri: dict) -> list:
    """Every judged game, oldest skater game first: ``(date, player, y, toi, shots read, attempts a 60, share's
    weighted on net, weighted attempts)``, each read only off the skater's earlier games with attempts on file and
    priced at his real ice time that night. The window and weights are the model's (RECENT_GAMES, RATE_HALF_LIFE)."""
    M = _model()
    d = 0.5 ** (1.0 / M.RATE_HALF_LIFE)
    tail = d ** M.RECENT_GAMES
    pm = M.PRIOR_MINUTES
    rows = []
    for name, p in players.items():
        if p.get("position") == "G":
            continue
        grp = _grp(p.get("position"))
        pr = pri.get(grp)
        if not pr:
            continue
        games = [g for g in reversed(p.get("games") or []) if g.get("att") is not None and g.get("toi")]
        # each sum over the games before this one, newest weighted 1 and the window capped as the model caps it
        s = a = o = t = 0.0
        p_sog = pr["sog"]
        for i, g in enumerate(games):
            if i >= MIN_PRIOR:
                r_sog = (s + p_sog * pm / 60.0) / (t + pm) * 60.0
                att60 = (a + pr["att"] * pm / 60.0) / (t + pm) * 60.0
                rows.append((g["date"], name, g.get("sog", 0.0), g["toi"], r_sog, att60, o, a, grp))
            s, a, o, t = d * s + g.get("sog", 0.0), d * a + g["att"], d * o + g["onnet"], d * t + g["toi"]
            if i >= M.RECENT_GAMES:
                old = games[i - M.RECENT_GAMES]
                s -= tail * old.get("sog", 0.0)
                a -= tail * old["att"]
                o -= tail * old["onnet"]
                t -= tail * old["toi"]
    rows.sort()
    return rows


def _score(rows: list, pri: dict, w: float, k: float) -> dict:
    """{player: summed deviance} for one blend and shrink."""
    out: dict = {}
    ratio = pri.get("ratio", 1.0)
    for _date, name, y, toi, r_sog, att60, o, a, grp in rows:
        share = (o + pri[grp]["share"] * k) / (a + k)
        rate = (1.0 - w) * r_sog + w * att60 * share * ratio
        out[name] = out.get(name, 0.0) + _dev(y, rate * toi / 60.0)
    return out


def fit(conn, today: str | None = None) -> dict:
    """The box's verdict (see the module's word): the blend chosen on the older half, judged on the newer."""
    M = _model()
    seasons = [r[0] for r in conn.execute(
        "SELECT DISTINCT season FROM nhl_shots WHERE season IS NOT NULL ORDER BY season DESC LIMIT ?", (SEASONS,))]
    out = {"fitted": today or _dt.date.today().isoformat(), "adopted": False, "seasons": seasons}
    if not seasons:
        return dict(out, why="no attempts on file")
    since = conn.execute("SELECT MIN(date) FROM nhl_shots WHERE season IN (%s)" % ",".join("?" * len(seasons)),
                         seasons).fetchone()[0]
    players = _logs(conn, since)
    joined = attach(conn, players)
    if not joined:
        return dict(out, why="no skater game matched its attempts")
    pri = priors(players)
    league = M.league_rates(players)
    for grp in ("F", "D"):
        if grp in pri:
            pri[grp]["sog"] = (league.get(grp) or {}).get("sog", 0.0)
    rows = walk(players, pri)
    if len(rows) < 2 * MIN_JUDGED:
        return dict(out, why=f"{len(rows)} judged games, under {2 * MIN_JUDGED}", games=len(rows))
    cut = rows[len(rows) // 2][0]
    early = [r for r in rows if r[0] < cut]
    late = [r for r in rows if r[0] >= cut]
    base_e = sum(_score(early, pri, 0.0, SHARE_KS[0]).values())
    best = (base_e, 0.0, SHARE_KS[1])
    for k in SHARE_KS:
        for w in WEIGHTS[1:]:
            tot = sum(_score(early, pri, w, k).values())
            if tot < best[0]:
                best = (tot, w, k)
    _, w, k = best
    base_l = _score(late, pri, 0.0, k)
    blend_l = _score(late, pri, w, k)
    diffs = [base_l[n] - blend_l[n] for n in base_l]
    gain = sum(diffs)
    sd = statistics.pstdev(diffs) if len(diffs) > 1 else 0.0
    z = gain / (sd * math.sqrt(len(diffs))) if sd > 0 else 0.0
    adopted = bool(w > 0 and len(late) >= MIN_JUDGED and z >= ADOPT_Z)
    fit_doc = dict(out, adopted=adopted, w=w, k=k, z=round(z, 2), games=len(rows), judged=len(late),
                   skaters=len(diffs), joined=joined, cut=cut,
                   deviance={"shots": round(sum(base_l.values()), 1), "blend": round(sum(blend_l.values()), 1)},
                   priors={g: {kk: round(v, 5) for kk, v in pri[g].items()} for g in ("F", "D") if g in pri}
                   | {"ratio": round(pri.get("ratio", 1.0), 5)})
    if not adopted:
        fit_doc["why"] = ("the shots read alone is as good" if w == 0 else
                          f"z {z:.2f} under {ADOPT_Z}" if len(late) >= MIN_JUDGED else
                          f"{len(late)} judged games, under {MIN_JUDGED}")
    return fit_doc


def save(doc: dict, path: Path | None = None) -> None:
    p = Path(path or FIT_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=1, sort_keys=True))
    os.replace(tmp, p)


def load(path: Path | None = None) -> dict | None:
    try:
        return json.loads(Path(path or FIT_PATH).read_text())
    except (OSError, ValueError):
        return None


def adopted(path: Path | None = None) -> dict | None:
    """The fit, where the box adopted it; None otherwise (the board reads no attempts)."""
    doc = load(path)
    return doc if doc and doc.get("adopted") and doc.get("w") and doc.get("priors") else None


def verdict(doc: dict) -> str:
    """The job's last line, the heartbeat's word on the week."""
    if doc.get("adopted"):
        return (f"nhl attempts: adopted, w {doc['w']} k {doc['k']:.0f}, z {doc['z']} on {doc['judged']} judged games "
                f"({doc['skaters']} skaters)")
    return f"nhl attempts: held ({doc.get('why', 'not measured')})" + (
        f", w {doc.get('w')} z {doc.get('z')} on {doc.get('judged')} judged games" if doc.get("judged") else "")


def main(argv=None) -> int:
    from .db import DEFAULT_DB, read_only
    try:
        conn = read_only(DEFAULT_DB)
    except Exception as exc:                              # noqa: BLE001
        print(f"nhl attempts: no history ({type(exc).__name__}: {exc})")
        return 0
    doc = fit(conn)
    save(doc)
    print(verdict(doc))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
