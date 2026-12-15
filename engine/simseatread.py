"""WHO THE FOOTBALL SIMS SEATED TO THROW, AGAINST WHO THREW (15 December 2026).

College football's record reads its passers' throws at about half the real ones: 12.39 attempts a line simulated
against 23.61 real over 23 lines (the heartbeat's ``roles_by``, 14 December 2026), completions 6.86 against 14.17,
yards 92 against 164, carries 6.33 against 9.84. The engine plays a seated starter at his side's own volume (the
college fixture's 30 attempts a game came back 28.1 and 28.6, tests/test_sim_college), so the gap is in who the
inputs seated to throw or the volume they handed his side. Bowl games start this week. This read lists every graded
game on file (its kept inputs, its simulation's lines, the box score off the history database) and says, a side at a
time:

  * the starter and the second passer the inputs seated, the attempts, carries and pace they handed the side, and
    the board's own projection of the starter's attempts (none where the board priced no passing for him);
  * each man who threw in the box score: his attempts beside the sims' and the seat he had (``start``, ``second``,
    ``other`` for another of the sims' seats, ``none`` for a man the sims never seated);
  * the side's throws: the inputs', the sims' and the box score's.

Then the lines summed by seat, and how many sides' real starters (the side's most attempts) the sims seated to start.
For college, each side's last LOOKBACK logged games before the sim's day too (engine/simgameboard.team_logs, as the
board reads them): each game's team attempts and carries and who threw most, so a volume handed in short shows where
it went (a game split across two days' files, a game with no passing line). Read-only: every query a SELECT, the
record's files read, nothing written. The NFL reads the same way (a control).
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

SEATS = ("start", "second", "other", "none")
#: The sides listed one by one, newest first (the sums read them all).
SHOW_SIDES = 40


def _key(name) -> str:
    from .simrecord import name_key
    return name_key(name)


def docs(where, league: str = "cfb") -> list:
    """Every kept game record of the league with its inputs: [(day, away, home, sim, inputs)], oldest first."""
    from .simrecord import DIR, _sport
    d = Path(where) / DIR / _sport(league)
    out = []
    for p in sorted(d.glob("*.json.gz")) if d.exists() else ():
        try:
            with gzip.open(p, "rt", encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError, EOFError):
            continue
        if not isinstance(doc, dict):
            continue
        sim, inputs = doc.get("sim") or {}, doc.get("inputs")
        if not isinstance(sim, dict) or not isinstance(inputs, dict) or not inputs.get("teams"):
            continue
        day = str(sim.get("date") or "")[:10]
        away, home = str(sim.get("away") or inputs.get("away") or ""), str(sim.get("home") or inputs.get("home") or "")
        if day and away and home:
            out.append((day, away, home, sim, inputs))
    return out


def passers(conn, final: dict, home: str, away: str, league: str = "cfb") -> dict:
    """``{team: {name_key: (name, attempts)}}``: every man with a passing line in the game's box score, the official
    rows when there are any (as engine/simrecord.lines_for reads them)."""
    if league == "cfb":
        import datetime as dt
        day = dt.date.fromisoformat(str(final.get("date") or final["period"])[:10])
        days = [str(day + dt.timedelta(days=k)) for k in (-1, 0, 1)]
        rows = conn.execute("SELECT player, team, value, game_id FROM player_game_logs WHERE sport='cfb' AND season=? "
                            "AND period IN (?,?,?) AND team IN (?,?) AND opponent IN (?,?) AND market='pass_att'",
                            (final["season"], *days, home, away, home, away)).fetchall()
    else:
        rows = conn.execute("SELECT player, team, value, game_id FROM player_game_logs WHERE sport='nfl' AND season=? "
                            "AND CAST(period AS INTEGER)=? AND team IN (?,?) AND opponent IN (?,?) AND market='pass_att'",
                            (final["season"], int(final["period"]), home, away, home, away)).fetchall()
    official = any(not str(g or "").endswith("-box") for _p, _t, _v, g in rows)
    out: dict = {}
    for player, team, value, gid in rows:
        if official and str(gid or "").endswith("-box"):
            continue
        out.setdefault(str(team), {})[_key(player)] = (str(player), float(value or 0.0))
    return out


def logs_before(conn, code: str, day: str, league: str = "cfb") -> list:
    """College's: the side's last playsim.LOOKBACK logged games before ``day``, as the board's team profile reads
    them: [(day, team attempts, team carries, [(passer, attempts), ...])], oldest first, each game's passers most
    attempts first (a man whose name two feeds spell two ways shows twice). [] for another league or no logs."""
    if league != "cfb":
        return []
    from . import playsim
    from . import simgameboard as SB
    y, m = int(day[:4]), int(day[5:7])
    season = y if m > 2 else y - 1
    games = ((SB.team_logs(conn, [code], (season - 1, season), "cfb").get(code) or {}).get("games") or [])
    cut = int(day.replace("-", ""))
    out = []
    for _s, w, g in [x for x in games if int(x[1]) < cut][-playsim.LOOKBACK:]:
        pa = sum(float(st.get("pass_att", 0.0) or 0.0) for st in g.values())
        ra = sum(float(st.get("rush_att", 0.0) or 0.0) for st in g.values())
        threw = sorted(((n, round(float(st.get("pass_att", 0.0) or 0.0), 1)) for n, st in g.items()
                        if float(st.get("pass_att", 0.0) or 0.0) > 0), key=lambda t: (-t[1], t[0]))
        out.append((f"{str(w)[4:6]}-{str(w)[6:8]}", round(pa, 1), round(ra, 1), threw))
    return out


def _sim_att(p: dict):
    q = (p.get("lines") or {}).get("pass_att")
    if not isinstance(q, dict):
        return None
    v = q.get("mean") if q.get("mean") is not None else q.get("p50")
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def side(code: str, o: int, sim: dict, inputs: dict, box: dict) -> dict:
    """One side's seats, volume and passers (see the module's words). ``o``: the side's index in the simulation
    (0 the visitors, 1 the hosts, as engine/simgame.Match seats them)."""
    t = ((inputs.get("teams") or {}).get(code)) or {}
    qb, qb2 = str(t.get("qb") or ""), str(t.get("qb2") or "")
    seated: dict = {}
    for p in sim.get("players") or []:
        if not isinstance(p, dict) or p.get("side") != o or not p.get("name"):
            continue
        seated.setdefault(_key(p["name"]), p)
    proj = ((inputs.get("proj") or {}).get(code) or {}).get(qb) or {}

    def seat_of(k: str) -> str:
        if k == _key(qb):
            return "start"
        p = seated.get(k)
        if p is None:
            return "none"
        if k == _key(qb2) or str(p.get("name")) == f"{code} backup QB":
            return "second"
        return "other"

    throwers = []
    for k, (name, att) in sorted(box.items(), key=lambda kv: -kv[1][1]):
        p = seated.get(k)
        throwers.append({"name": name, "real": att, "seat": seat_of(k), "sim": _sim_att(p) if p else None})
    start = seated.get(_key(qb))
    team_sim = sum(v for v in (_sim_att(p) for p in seated.values()) if v is not None)

    def num(v):
        try:
            return None if v is None else float(v)
        except (TypeError, ValueError):
            return None

    return {"team": code, "qb": qb, "qb2": qb2 or None, "pa": num(t.get("pass_att")), "ra": num(t.get("rush_att")),
            "tempo": num(t.get("tempo")), "proj_att": num(proj.get("pass_att")), "proj_yds": num(proj.get("pass_yds")),
            "start_sim": _sim_att(start) if start else None, "start_real": (box.get(_key(qb)) or (None, 0.0))[1],
            "team_sim": round(team_sim, 2), "team_real": round(sum(a for _n, a in box.values()), 2),
            "throwers": throwers, "real_starter_seat": throwers[0]["seat"] if throwers and throwers[0]["real"] > 0
            else None}


def read(conn, where, league: str = "cfb") -> dict:
    """Every graded game on file, a side at a time (see the module's words)."""
    from .simrecord import final_for
    res = {"games": 0, "no_final": 0, "no_box": 0, "sides": []}
    for day, away, home, sim, inputs in docs(where, league):
        final = final_for(conn, sim, league)
        if not final:
            res["no_final"] += 1
            continue
        box = passers(conn, final, home, away, league)
        if not box:
            res["no_box"] += 1
            continue
        res["games"] += 1
        for o, code in enumerate((away, home)):
            got = side(code, o, sim, inputs, box.get(code) or {})
            got["day"] = day
            got["logs"] = logs_before(conn, code, day, league)
            res["sides"].append(got)
    return res


def _avg(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def _f(v, nd=1) -> str:
    return "-" if v is None else f"{v:.{nd}f}"


def summary(res: dict) -> dict:
    """The lines summed by seat, the real starters' seats and the sides' volumes."""
    by = {s: [] for s in SEATS}
    for sd in res.get("sides") or []:
        for t in sd["throwers"]:
            by[t["seat"]].append(t)
    seats = {s: {"n": len(v), "sim": _avg([t["sim"] for t in v]), "real": _avg([t["real"] for t in v])}
             for s, v in by.items()}
    real_start = {s: 0 for s in SEATS}
    for sd in res.get("sides") or []:
        if sd.get("real_starter_seat"):
            real_start[sd["real_starter_seat"]] += 1
    sides = res.get("sides") or []
    logged = [g[1] for s in sides for g in s.get("logs") or []]
    return {"seats": seats, "real_start": real_start,
            "volume": {"inputs": _avg([s["pa"] for s in sides]), "sims": _avg([s["team_sim"] for s in sides]),
                       # a side whose box holds no passing line yet says nothing of its volume
                       "box": _avg([s["team_real"] for s in sides if s["team_real"] > 0]), "logs": _avg(logged),
                       "logs_empty": sum(1 for a in logged if a <= 0)},
            "starters_sat": sum(1 for s in sides if s["start_real"] <= 0),
            "priced": sum(1 for s in sides if s["proj_att"] is not None or s["proj_yds"] is not None)}


def reading(res: dict) -> str:
    """Where the gap lives, in a line."""
    sides = res.get("sides") or []
    if not sides:
        return "no graded game to read"
    s = summary(res)
    n = len(sides)
    seated_right = s["real_start"]["start"]
    vol = s["volume"]
    parts = []
    if seated_right < 0.9 * sum(s["real_start"].values()):
        parts.append(f"the seat: {sum(s['real_start'].values()) - seated_right} of {sum(s['real_start'].values())} "
                     f"sides' real starters were not seated to start")
    if vol["inputs"] and vol["box"] and vol["inputs"] < 0.85 * vol["box"]:
        parts.append(f"the volume handed in: {vol['inputs']:.1f} attempts a side against the box's {vol['box']:.1f}")
    if vol["sims"] and vol["inputs"] and vol["sims"] < 0.85 * vol["inputs"]:
        parts.append(f"the sims' own volume: {vol['sims']:.1f} attempts a side against the {vol['inputs']:.1f} handed in")
    if not parts:
        return f"neither the seat nor the volume ({n} sides): read the starters' lines one by one"
    return "the gap is " + "; and ".join(parts)


def report(conn, where, league: str = "cfb") -> list:
    """The read as lines to print. Never raises."""
    try:
        res = read(conn, where, league)
        s = summary(res)
    except Exception as exc:                                  # noqa: BLE001
        return [f"  the read could not be made ({type(exc).__name__}: {exc})"]
    sides = res["sides"]
    out = [f"  {res['games']} graded games read, {len(sides)} sides (left out: {res['no_final']} with no final yet, "
           f"{res['no_box']} with no passing line in the box yet)"]
    if not sides:
        return out
    vol = s["volume"]
    out.append(f"  a side's throws: the inputs {_f(vol['inputs'])}, the sims {_f(vol['sims'])}, "
               f"the box {_f(vol['box'])} (attempts a side)")
    if vol.get("logs") is not None:
        out.append(f"  the logged games before each sim (as the board's profile reads them): {_f(vol['logs'])} "
                   f"attempts a game, {vol['logs_empty']} game(s) with no passing line")
    rs = s["real_start"]
    out.append(f"  the side's real starter (most attempts) seated: to start {rs['start']}, as the second passer "
               f"{rs['second']}, in another seat {rs['other']}, never {rs['none']}")
    out.append(f"  seated starters who threw no pass: {s['starters_sat']} of {len(sides)}; sides whose starter the "
               f"board priced: {s['priced']}")
    out.append("  every man who threw, by the seat the sims gave him:")
    for seat in SEATS:
        v = s["seats"][seat]
        if v["n"]:
            out.append(f"    {seat:<7} {v['n']:>3} lines: sims {_f(v['sim'])}, real {_f(v['real'])} attempts")
    out.append("  READING: " + reading(res))
    out.append(f"  the sides, newest first (at most {SHOW_SIDES}):")
    for sd in list(reversed(sides))[:SHOW_SIDES]:
        out.append(f"    {sd['day']} {sd['team']}: seated {sd['qb'] or '-'} (start; sims {_f(sd['start_sim'])}, real "
                   f"{_f(sd['start_real'], 0)}), second {sd['qb2'] or 'a stand-in'}; inputs {_f(sd['pa'])} att, "
                   f"{_f(sd['ra'])} runs, pace {_f(sd['tempo'], 2)}; board {_f(sd['proj_att'])} att / "
                   f"{_f(sd['proj_yds'])} yds; side sims {_f(sd['team_sim'])}, box {_f(sd['team_real'], 0)}")
        for t in sd["throwers"]:
            out.append(f"        threw: {t['name']} {_f(t['real'], 0)} (seat {t['seat']}, sims {_f(t['sim'])})")
        if sd.get("logs"):
            out.append("        logs before: " + "; ".join(
                f"{d} {_f(pa, 0)}/{_f(ra, 0)} " + (", ".join(f"{n} {_f(a, 0)}" for n, a in threw) or "-")
                for d, pa, ra, threw in sd["logs"]))
    return out
