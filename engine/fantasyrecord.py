"""What the fantasy page told people each week, kept, and how it came out.

THE RECORD (2026-12-15). The owner: "we want to make sure that's all been recorded and we've been making the correct
selections, and if not, the model has been learning from itself." It had not been recorded. The week's file
(engine/fantasyweek.FILE) is rebuilt by every NFL build and written over in place, so every projection
the page showed for weeks 7 to 14 of 2026 is gone, and "were the start/sit calls right" could only be answered by
replaying today's code on past weeks (fantasyweekfit.py), which is not the same as grading what people were told.

So every build now also writes, for each player on the week's file, the projection the page is showing: one row per
(season, week, player, team) in history.db's ``fantasy_calls``, which the nightly backup already copies
(deploy/backup.sh). Each build replaces the rows of teams whose game has NOT kicked off and leaves the rest alone, so
the row a player keeps is the last one published before HIS kickoff: Thursday's players freeze on Thursday night,
Sunday's on Sunday, and nothing a build learns after a game starts can leak into the grade.

THE GRADE (`grade`). Once a week's box scores are in history.db (the daily NFL results ingest, engine/maintenance),
the kept rows are scored against what each player scored in PPR (``player_game_logs``, market ``fp_ppr``) with the
statistic the page already quotes for its backtest (fantasyweekfit.score): of every two players at one position in
one week, how often the projection had the higher scorer ahead, against his season average to date; and the miss
and the lean of each. Also how often a week landed inside the range the page showed, and how the chance to play
held up (of the players given under even odds to play, how many played). The grades go to the models directory
(STORE) for the page's "graded live" line (`measured_live`) and for ``python3 -m engine.fantasyrecord``.

THE SAME NUMBER AS THE BACKTEST, ON PURPOSE. Only players who played and had an earlier game that season are
scored for the ordering, exactly as fantasyweekfit does, so the live line and the 2023-2025 line can sit side by side.
Players who sat are counted separately (the availability block), because a season average cannot sit anybody.

QB_FANTASY_RECORD=off writes nothing.
"""
from __future__ import annotations

import datetime as _dt
import json
import math
import os

SWITCH = "QB_FANTASY_RECORD"
#: The grades, in the models directory (engine/modelstate).
STORE = "fantasy_record.json"
#: Positions scored for the ordering: the ones the backtest scores.
POSITIONS = ("QB", "RB", "WR", "TE")
#: A week's file with fewer skill players than this for each club on it is a broken build, not a week: it is not
#: recorded, so it cannot replace good rows. A full week carries 14 to 16 a club (400 to 500 in all), a playoff
#: round about 12. Until 2026-12-16 the floor was 100 for the whole file, which no round after the wild cards
#: reaches (the review that day measured 46 to 54 skill players on a conference round's file, 22 to 26 on a Super
#: Bowl's and 92 to 97 on a divisional round's), so three of the four playoff rounds would never have been kept.
MIN_PER_CLUB = 3
#: The page shows the live grade once it rests on this many scored player-weeks (about one week).
MIN_SHOWN = 150
#: A week is graded once every team recorded for it has box scores, or this many days after its last game.
GRADE_AFTER_DAYS = 3

SCHEMA = """
CREATE TABLE IF NOT EXISTS fantasy_calls (
    season INTEGER NOT NULL,
    week INTEGER NOT NULL,
    player TEXT NOT NULL,
    team TEXT NOT NULL,
    position TEXT,
    opponent TEXT,
    game_date TEXT,
    kickoff TEXT,
    expected REAL,
    ppr REAL,
    half REAL,
    standard REAL,
    play REAL,
    status TEXT,
    lo REAL,
    hi REAL,
    td_prob REAL,
    built_at TEXT,
    recorded_at TEXT,
    PRIMARY KEY (season, week, player, team)
);
"""

COLUMNS = ("season", "week", "player", "team", "position", "opponent", "game_date", "kickoff", "expected", "ppr",
           "half", "standard", "play", "status", "lo", "hi", "td_prob", "built_at", "recorded_at")


def on() -> bool:
    return os.environ.get(SWITCH, "").strip().lower() not in ("off", "0", "false", "no")


def ensure(conn) -> None:
    conn.executescript(SCHEMA)


def _clock(now=None) -> _dt.datetime:
    """``now`` as naive UTC, the way engine/losspatterns.minutes_until reads a clock."""
    if now is None:
        return _dt.datetime.now(_dt.timezone.utc).replace(tzinfo=None)
    if now.tzinfo is not None:
        return now.astimezone(_dt.timezone.utc).replace(tzinfo=None)
    return now


def _eastern_date(clock: _dt.datetime) -> str:
    """The Eastern calendar date at a naive-UTC instant (the schedule's dates are Eastern)."""
    try:
        from zoneinfo import ZoneInfo
        aware = clock.replace(tzinfo=_dt.timezone.utc).astimezone(ZoneInfo("America/New_York"))
    except Exception:                                         # noqa: BLE001 - no tz database: EST is near enough
        aware = clock - _dt.timedelta(hours=5)
    return aware.date().isoformat()


def kicked_off(game: dict, now=None) -> bool:
    """Has this team's game kicked off? Its own kickoff when the row has one (a bare "HH:MM" is the schedule's
    Eastern clock on the row's date, engine/fatigue.kickoff_instant); with no clock, from its day on."""
    from .fatigue import kickoff_instant
    from .losspatterns import minutes_until
    clock = _clock(now)
    game = game or {}
    date = str(game.get("date") or "").strip()
    stamp = str(game.get("kickoff") or "").strip()
    if stamp and len(stamp) <= 5:
        stamp = kickoff_instant(date, stamp) or ""
    if stamp:
        lead = minutes_until(stamp, clock)
        if lead is not None:
            return lead <= 0
    if date:
        return date[:10] <= _eastern_date(clock)
    return False


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _row(p: dict, season: int, week: int, game: dict, built_at: str, at: str) -> tuple:
    rng = p.get("range") if isinstance(p.get("range"), (list, tuple)) and len(p.get("range")) == 2 else (None, None)
    return (int(season), int(week), str(p["player"]), str(p["team"]), (p.get("position") or "").upper(),
            p.get("opponent") or (game or {}).get("opponent"), (game or {}).get("date"), (game or {}).get("kickoff"),
            _num(p.get("expected")), _num(p.get("ppr")), _num(p.get("half")), _num(p.get("standard")),
            _num(p.get("play")), p.get("status") or "", _num(rng[0]), _num(rng[1]), _num(p.get("td_prob")),
            built_at, at)


def record(conn, doc: dict, now=None) -> dict:
    """Keep this build's week: the rows of every team whose game has not kicked off are replaced by this file's,
    and the rows of teams already under way or done are left as they were before their kickoff.

    {"written": rows, "open": teams still to play, "frozen": teams kept as they were, "skipped": why not}."""
    out = {"written": 0, "open": 0, "frozen": 0, "skipped": ""}
    if not on():
        out["skipped"] = f"{SWITCH}=off"
        return out
    doc = doc or {}
    season, week = doc.get("season"), doc.get("week")
    if not season or not week:
        out["skipped"] = "the file names no season or week"
        return out
    players = [p for p in doc.get("players") or [] if isinstance(p, dict) and p.get("player") and p.get("team")]
    skill = sum(1 for p in players if (p.get("position") or "").upper() in POSITIONS)
    teams = doc.get("teams") or {}
    if skill < MIN_PER_CLUB * max(len(teams), 1):
        out["skipped"] = (f"only {skill} skill players on the file for {len(teams)} clubs, so the record keeps "
                          "what it had")
        return out
    clock = _clock(now)
    open_teams = sorted(t for t, g in teams.items() if not kicked_off(g, clock))
    out["open"], out["frozen"] = len(open_teams), len(teams) - len(open_teams)
    if not open_teams:
        return out
    built_at = str(doc.get("built_at") or "")
    at = clock.isoformat(timespec="seconds") + "Z"
    keep = set(open_teams)
    rows = [_row(p, season, week, teams.get(p["team"]), built_at, at) for p in players if p["team"] in keep]
    ensure(conn)
    marks = ",".join("?" * len(open_teams))
    with conn:
        conn.execute(f"DELETE FROM fantasy_calls WHERE season=? AND week=? AND team IN ({marks})",
                     (int(season), int(week), *open_teams))
        conn.executemany(f"INSERT OR REPLACE INTO fantasy_calls ({','.join(COLUMNS)}) "
                         f"VALUES ({','.join('?' * len(COLUMNS))})", rows)
    out["written"] = len(rows)
    return out


def say(got: dict) -> str:
    """One line for the build log."""
    if got.get("skipped"):
        return f"fantasy record: not written ({got['skipped']})"
    return (f"fantasy record: {got.get('written', 0)} player rows kept for the {got.get('open', 0)} teams still to "
            f"play; {got.get('frozen', 0)} teams frozen at their kickoff")


# ---- the grade --------------------------------------------------------------------------------------------------
def _spearman(xs, ys):
    n = len(xs)
    if n < 3:
        return None

    def ranks(v):
        order = sorted(range(n), key=lambda i: v[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2.0
            i = j + 1
        return r

    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    if sxx <= 0 or syy <= 0:
        return None
    return sxy / math.sqrt(sxx * syy)


def _pairs(xs, ys) -> tuple:
    """(right, called) over every pair with a strict order both ways (fantasyweekfit._pairs)."""
    right = called = 0
    n = len(xs)
    for i in range(n):
        for j in range(i + 1, n):
            if xs[i] == xs[j] or ys[i] == ys[j]:
                continue
            called += 1
            right += (xs[i] > xs[j]) == (ys[i] > ys[j])
    return right, called


def _t(diffs):
    n = len(diffs)
    if n < 2:
        return None
    m = sum(diffs) / n
    var = sum((d - m) ** 2 for d in diffs) / (n - 1)
    return m / math.sqrt(var / n) if var > 0 else None


def score(rows) -> dict:
    """fantasyweekfit.score's statistic, on rows (season, week, position, player, projection, season average,
    scored): per position, rank and pairs both ways, the miss and the lean, and the paired t of the weekly gain in
    pairs. Kept equal to fantasyweekfit.score by tests/test_fantasy_calls_are_kept_and_graded.py."""
    out = {}
    for pos in POSITIONS + ("ALL",):
        sel = [r for r in rows if pos == "ALL" or r[2] == pos]
        if not sel:
            continue
        groups: dict = {}
        for r in sel:
            groups.setdefault((r[0], r[1], r[2]), []).append(r)
        rk = {"week": [], "season": []}
        pr = {"week": [0, 0], "season": [0, 0]}
        gains = []
        for g in groups.values():
            proj, base, act = [x[4] for x in g], [x[5] for x in g], [x[6] for x in g]
            a, b = _spearman(proj, act), _spearman(base, act)
            if a is not None and b is not None:
                rk["week"].append(a)
                rk["season"].append(b)
            r1, c1 = _pairs(proj, act)
            r2, c2 = _pairs(base, act)
            pr["week"][0] += r1
            pr["week"][1] += c1
            pr["season"][0] += r2
            pr["season"][1] += c2
            if c1 and c2:
                gains.append(r1 / c1 - r2 / c2)
        n = len(sel)
        t = _t(gains)
        out[pos] = {
            "n": n, "weeks": len(groups),
            "rank_week": round(sum(rk["week"]) / len(rk["week"]), 4) if rk["week"] else None,
            "rank_season": round(sum(rk["season"]) / len(rk["season"]), 4) if rk["season"] else None,
            "pairs_week": round(pr["week"][0] / pr["week"][1], 4) if pr["week"][1] else None,
            "pairs_season": round(pr["season"][0] / pr["season"][1], 4) if pr["season"][1] else None,
            "pairs_gain_t": round(t, 2) if t is not None else None,
            "mae_week": round(sum(abs(x[6] - x[4]) for x in sel) / n, 3),
            "mae_season": round(sum(abs(x[6] - x[5]) for x in sel) / n, 3),
            "bias_week": round(sum(x[6] - x[4] for x in sel) / n, 3),
            "bias_season": round(sum(x[6] - x[5] for x in sel) / n, 3),
        }
    return out


def _norm(name: str) -> str:
    from .backtest import _norm as n
    return n(name or "")


def _canon(team: str) -> str:
    try:
        from .divisions import canonical
        return canonical("nfl", team) or team
    except Exception:                                         # noqa: BLE001
        return team


def _logs(conn, season: int, week: int) -> dict:
    """{normalised name: [(team, points)]} for one week's PPR box scores."""
    out: dict = {}
    for player, team, value in conn.execute(
            "SELECT player, team, value FROM player_game_logs WHERE sport='nfl' AND season=? AND period=? "
            "AND market='fp_ppr'", (int(season), f"{int(week):03d}")):
        v = _num(value)
        if player and v is not None:
            out.setdefault(_norm(player), []).append((_canon(team or ""), v))
    return out


def _before(conn, season: int, week: int) -> dict:
    """{normalised name: his PPR average over this season's earlier weeks}."""
    acc: dict = {}
    for player, value in conn.execute(
            "SELECT player, value FROM player_game_logs WHERE sport='nfl' AND season=? AND period<? "
            "AND market='fp_ppr'", (int(season), f"{int(week):03d}")):
        v = _num(value)
        if player and v is not None:
            acc.setdefault(_norm(player), []).append(v)
    return {k: sum(v) / len(v) for k, v in acc.items() if v}


def _scored(logs: dict, name: str, team: str):
    got = logs.get(_norm(name)) or []
    if len(got) == 1:
        return got[0][1]
    mine = [v for t, v in got if t == _canon(team)]
    return mine[0] if len(mine) == 1 else None


def grade_week(conn, season: int, week: int, now=None) -> dict | None:
    """One kept week against its box scores. None when nothing was kept for it; {"ready": False, ...} until its
    box scores are in (every recorded team's, or GRADE_AFTER_DAYS after its last game)."""
    ensure(conn)
    cols = "player, team, position, ppr, expected, play, lo, hi, status, game_date"
    calls = [dict(zip([c.strip() for c in cols.split(",")], r)) for r in conn.execute(
        f"SELECT {cols} FROM fantasy_calls WHERE season=? AND week=?", (int(season), int(week)))]
    skill = [c for c in calls if (c["position"] or "") in POSITIONS]
    if not skill:
        return None
    logs = _logs(conn, season, week)
    logged = {t for got in logs.values() for t, _v in got}
    called = {_canon(c["team"]) for c in skill}
    last = max((str(c["game_date"] or "")[:10] for c in skill), default="")
    late = bool(last) and _eastern_date(_clock(now)) >= (
        _dt.date.fromisoformat(last) + _dt.timedelta(days=GRADE_AFTER_DAYS)).isoformat()
    missing = sorted(called - logged)
    if not logs or (missing and not late):
        return {"season": int(season), "week": int(week), "ready": False, "teams_missing": missing}
    base = _before(conn, season, week)
    rows, cover, avail = [], {}, {"under_half": [0, 0], "half_to_ninety": [0, 0], "ninety_plus": [0, 0]}
    for c in skill:
        got = _scored(logs, c["player"], c["team"])
        play = _num(c["play"])
        band = None if play is None else ("under_half" if play < 0.5 else
                                          "half_to_ninety" if play < 0.9 else "ninety_plus")
        # Sat or played, read off the box scores: nflverse lists a player only once he records a stat, so a
        # name the season's box scores never carry (a fullback the ingest does not keep, a spelling that does
        # not join) says nothing either way and is left out rather than counted as a man who sat.
        known = got is not None or _norm(c["player"]) in base
        if band and known and _canon(c["team"]) in logged:
            avail[band][0] += 1
            avail[band][1] += got is not None
        if got is None:
            continue
        lo, hi = _num(c["lo"]), _num(c["hi"])
        if lo is not None and hi is not None:
            b = cover.setdefault(c["position"], [0, 0, 0])
            b[0 if got < lo else 2 if got > hi else 1] += 1
        avg = base.get(_norm(c["player"]))
        ppr = _num(c["ppr"])
        if avg is None or ppr is None:
            continue
        rows.append((int(season), int(week), c["position"], c["player"], ppr, round(avg, 3), got))
    return {"season": int(season), "week": int(week), "ready": True, "rows": rows,
            "range": cover, "availability": avail, "teams_missing": missing,
            "kept": len(skill), "scored": len(rows)}


def _range_shares(cover: dict) -> dict:
    out = {}
    for pos, (below, inside, above) in sorted(cover.items()):
        n = below + inside + above
        if n:
            out[pos] = {"n": n, "below": round(below / n, 4), "inside": round(inside / n, 4),
                        "above": round(above / n, 4)}
    return out


def _avail_shares(avail: dict) -> dict:
    return {k: {"n": n, "played": round(p / n, 4)} for k, (n, p) in avail.items() if n}


def grade(conn, season: int, now=None) -> dict:
    """Every kept week of a season that can be graded, and the season so far."""
    ensure(conn)
    weeks = [r[0] for r in conn.execute(
        "SELECT DISTINCT week FROM fantasy_calls WHERE season=? ORDER BY week", (int(season),))]
    out = {"graded_at": _clock(now).isoformat(timespec="seconds") + "Z", "season": int(season),
           "weeks": {}, "waiting": [], "season_to_date": None}
    rows, cover, avail = [], {}, {}
    for w in weeks:
        g = grade_week(conn, season, w, now=now)
        if not g:
            continue
        if not g.get("ready"):
            out["waiting"].append({"week": w, "teams_missing": g.get("teams_missing") or []})
            continue
        rows += g["rows"]
        for pos, b in g["range"].items():
            acc = cover.setdefault(pos, [0, 0, 0])
            for i in range(3):
                acc[i] += b[i]
        for k, (n, p) in g["availability"].items():
            acc = avail.setdefault(k, [0, 0])
            acc[0] += n
            acc[1] += p
        out["weeks"][str(w)] = {"score": score(g["rows"]), "range": _range_shares(g["range"]),
                                "availability": _avail_shares(g["availability"]),
                                "kept": g["kept"], "scored": g["scored"]}
    graded = sorted(int(w) for w in out["weeks"])
    if graded:
        out["season_to_date"] = {
            "weeks": f"{graded[0]}-{graded[-1]}" if len(graded) > 1 else str(graded[0]),
            "n_weeks": len(graded), "score": score(rows), "range": _range_shares(cover),
            "availability": _avail_shares(avail)}
    return out


def save(res: dict, path=None) -> str:
    from . import modelstate
    path = str(path or modelstate.path(STORE))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
    os.replace(tmp, path)
    return path


def load(path=None) -> dict:
    from . import modelstate
    try:
        with open(str(path or modelstate.path(STORE)), encoding="utf-8") as fh:
            got = json.load(fh)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def measured_live(season, path=None) -> dict | None:
    """The page's "graded live" line: this season's kept calls against what was scored, once they rest on
    MIN_SHOWN player-weeks. {season, weeks, n_weeks, score, range, availability, graded_at}."""
    got = load(path)
    s = got.get("season_to_date") or {}
    a = (s.get("score") or {}).get("ALL") or {}
    if not season or got.get("season") != int(season) or (a.get("n") or 0) < MIN_SHOWN:
        return None
    return {"season": got["season"], "graded_at": got.get("graded_at"), **s}


def run(conn, season: int, now=None, path=None) -> dict:
    """The daily chore: grade the season and save it. Returns the result."""
    res = grade(conn, season, now=now)
    save(res, path)
    return res


def summary(res: dict) -> str:
    """One line for the chores log."""
    s = res.get("season_to_date") or {}
    a = (s.get("score") or {}).get("ALL") or {}
    wait = ", ".join(str(x["week"]) for x in res.get("waiting") or [])
    if not a:
        return f"fantasy record: nothing graded yet for {res.get('season')}" + (f" (waiting: week {wait})"
                                                                                  if wait else "")
    return (f"fantasy record {res.get('season')}: weeks {s.get('weeks')}, {a.get('n')} player-weeks: pairs "
            f"{a.get('pairs_week')} vs season average {a.get('pairs_season')}, miss {a.get('mae_week')} vs "
            f"{a.get('mae_season')}" + (f" (waiting: week {wait})" if wait else ""))


def report(res: dict) -> list:
    """The table ``python3 -m engine.fantasyrecord`` prints."""
    lines = [summary(res)]
    for wk, g in sorted((res.get("weeks") or {}).items(), key=lambda kv: int(kv[0])):
        lines.append(f"  week {wk}: kept {g.get('kept')}, scored {g.get('scored')}")
        for pos in POSITIONS + ("ALL",):
            s = (g.get("score") or {}).get(pos)
            if s:
                lines.append(f"    {pos:<3} n {s['n']:>4}  pairs {s['pairs_week']} / {s['pairs_season']}  "
                             f"MAE {s['mae_week']} / {s['mae_season']}  bias {s['bias_week']} / {s['bias_season']}")
        rng = g.get("range") or {}
        if rng:
            lines.append("    inside the range: " + ", ".join(f"{p} {v['inside']:.0%} of {v['n']}"
                                                         for p, v in rng.items()))
        av = g.get("availability") or {}
        if av:
            lines.append("    played, by the chance we gave: " + ", ".join(
                f"{k.replace('_', ' ')} {v['played']:.0%} of {v['n']}" for k, v in av.items()))
    return lines


def main(argv=None) -> int:
    import argparse
    from . import db
    ap = argparse.ArgumentParser(description="Grade the fantasy page's kept weekly calls.")
    ap.add_argument("--season", type=int, default=None)
    ap.add_argument("--save", action="store_true", help="also write the grades the page reads")
    args = ap.parse_args(argv)
    today = _dt.date.today()
    season = args.season or (today.year if today.month >= 8 else today.year - 1)
    conn = db.connect()
    try:
        res = run(conn, season) if args.save else grade(conn, season)
    finally:
        conn.close()
    print("\n".join(report(res)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
