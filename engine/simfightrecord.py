"""The UFC Sim Game's record: each bout's last simulation before the bell, graded once it is fought.

Ethan, 2026-12-01: "we need to add in a record for the simulated games and record all that data too, to see what we
get right and wrong and make sure our sims are learning to get better and more accurate". The other leagues' record
(engine/simrecord) grades a final score off the games table; a fight has no score and no club codes, so it has its own
store and its own grade, beside theirs (`sim_record/ufc/<day>_<A>_<B>.json.gz`, the fighters' names as the files name
them, engine/simfightboard.slug).

WHAT A FIGHT IS GRADED ON, once its result is in the stored fight histories (`ufc_fights`, engine/ufc/history; the
launcher reads an ungraded bout's two men fresh the day after, history.fill_results):

  * who won: the sim's chance for the winner (a Brier score beside the market's own, which the sim was anchored to),
    and whether the sim's favourite won;
  * how: the seven ways a fight ends (each man's knockout, submission and decision, and the draw), a Brier score over
    the seven and the chance the sim gave the way it ended;
  * when: the distance (a Brier score), the round of a finish, and the rounds lines (over 1.5, 2.5, ...);
  * each man's numbers against the spread of the 10,000: significant strikes landed and thrown, takedowns landed and
    tried, knockdowns and submission attempts (where ESPN tracked the bout);
  * the board's own markets on the bout (the moneyline, the distance, each man's method and finish), the share of
    the fights each came in against what happened.

A bout with no result GRADE_DAYS after its date (called off, or a new opponent took the place) is closed as not
fought and counts for nothing.
"""

from __future__ import annotations

import datetime as _dt
import re
from pathlib import Path

#: Beside the other leagues' (engine/simrecord.DIR).
DIR = "sim_record"
SPORT = "ufc"
#: The roll-up the Sim Games page reads (members'), beside the fights' own files.
RECORD_NAME = "ufc_simrecord.json"
#: A bout's result is looked for this many days; past it the bout is closed as not fought.
GRADE_DAYS = 14
#: The fights the page lists under the record, newest first.
PAGE_FIGHTS = 40
#: What the record keeps of a fight's file: its numbers, not the replays the page draws.
KEEP_KEYS = ("version", "trials", "a", "b", "rounds", "division", "title", "date", "kickoff", "market", "target",
             "p_a_win", "p_b_win", "p_draw", "method", "p_distance", "dec_kind", "finish_round", "rounds_ou",
             "median_end", "fighters", "levers", "props", "key", "built_at")
#: The ways a fight ends, as the sim's `method` shares name them.
WAYS = ("a_ko", "a_sub", "a_dec", "b_ko", "b_sub", "b_dec", "draw")
#: Each man's numbers the record grades, the sim's name and the stored history's.
STATS = (("sig", "ssl"), ("sig_att", "ssa"), ("td", "tdl"), ("td_att", "tda"), ("kd", "kd"), ("sub_att", "sm"))
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def slug(name) -> str:
    from .simfightboard import slug as _slug
    return _slug(name)


def path_for(where, day: str, a: str, b: str):
    if not _DAY.match(str(day or "")) or not slug(a) or not slug(b):
        return None
    return Path(where) / DIR / SPORT / f"{day}_{slug(a)}_{slug(b)}.json.gz"


def _read(path):
    from .simrecord import _read as read
    return read(path)


def _write(path, doc: dict) -> bool:
    from .simrecord import _write as write
    return write(path, doc)


def save_pregame(where, doc: dict, inputs: dict | None = None) -> bool:
    """A bout's simulation as it stands before the bell, kept for its grade (the last one before the bell is the one
    graded), its inputs beside it. Never raises, and says so when it cannot keep one (engine/simrecord._not_kept)."""
    from .simrecord import _not_kept
    try:
        p = path_for(where, str(doc.get("date") or ""), doc.get("a"), doc.get("b"))
        if p is None:
            return _not_kept("ufc", doc, "no date or fighter to file it under")
        return (_write(p, {"sim": {k: doc.get(k) for k in KEEP_KEYS if k in doc}, "inputs": inputs, "graded": None})
                or _not_kept("ufc", doc, "the write failed"))
    except Exception as exc:                                  # noqa: BLE001
        return _not_kept("ufc", doc, type(exc).__name__)


def _norm(name) -> str:
    from .sources.oddsapi import normalize_name
    return normalize_name(str(name or ""))


def same_man(x, y) -> bool:
    """One fighter under two spellings (the odds feed's and ESPN's): the same name once normalised, or the same last
    name with the same first letter."""
    a, b = _norm(x), _norm(y)
    if not a or not b:
        return False
    if a == b:
        return True
    pa, pb = a.split(), b.split()
    return len(pa) > 1 and len(pb) > 1 and pa[-1] == pb[-1] and pa[0][:1] == pb[0][:1]


def _secs(rnd, clock) -> float | None:
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", str(clock or "").strip())
    if not rnd or not m:
        return None
    return (int(rnd) - 1) * 300.0 + int(m.group(1)) * 60 + int(m.group(2))


def result_for(conn, sim: dict) -> dict | None:
    """The bout's result off the stored fight histories: either man's row of a bout within a day of the card's date
    against the other man. ``{"winner": 0 (red), 1 (blue) or -1 (a draw), "how": "ko"/"sub"/"dec"/"draw", "round",
    "end" (seconds into the fight), "lines": [red's, blue's] ({stat: n}, or None where ESPN kept no numbers)}``, or
    None while it is not in (a bout that reads as no winner and no decision is not in yet: ESPN's copy before the
    bell reads the same)."""
    try:
        day = _dt.date.fromisoformat(str(sim.get("date"))[:10])
    except ValueError:
        return None
    lo, hi = str(day - _dt.timedelta(days=1)), str(day + _dt.timedelta(days=1))
    names = (sim.get("a"), sim.get("b"))
    for side in (0, 1):
        me, other = names[side], names[1 - side]
        rows = conn.execute("SELECT fighter, date, opp, result, method, rnd, clock, secs, rounds, ssl, ssa, tdl, tda,"
                            " kd, sm, o_ssl, o_ssa, o_tdl, o_tda, o_kd, o_sm FROM ufc_fights WHERE fighter=? AND "
                            "date BETWEEN ? AND ? ORDER BY date", (me, lo, hi)).fetchall()
        for r in rows:
            r = dict(zip(("fighter", "date", "opp", "result", "method", "rnd", "clock", "secs", "rounds", "ssl", "ssa",
                          "tdl", "tda", "kd", "sm", "o_ssl", "o_ssa", "o_tdl", "o_tda", "o_kd", "o_sm"), tuple(r)))
            if r["opp"] and not same_man(r["opp"], other):
                continue
            method = str(r["method"] or "")
            if r["result"] not in ("W", "L") and not (r["result"] == "D" and method == "DEC"):
                continue
            how = "draw" if r["result"] == "D" else "ko" if method == "KO/TKO" else "sub" if method == "SUB" \
                else "dec" if method == "DEC" else None
            if how is None:
                continue
            winner = -1 if how == "draw" else side if r["result"] == "W" else 1 - side
            own = {k: r[col] for k, col in STATS} if r["ssl"] is not None else None
            opp = {k: r["o_" + col] for k, col in STATS} if r["o_ssl"] is not None else None
            lines = [own, opp] if side == 0 else [opp, own]
            # the stored length (ESPN's: the bell for a decision, the stoppage's round and clock for a finish)
            end = float(r["secs"]) if r["secs"] else _secs(r["rnd"], r["clock"])
            return {"winner": winner, "how": how, "round": int(r["rnd"]) if r["rnd"] else None,
                    "end": end, "lines": lines, "from": me}
    return None


def _outcome(leg: dict, res: dict, names: tuple):
    """1, 0 or None for one of the board's markets on what happened (engine/simfight.leg_outcome's rule)."""
    mk = str(leg.get("market") or "").lower()
    sel = str(leg.get("selection") or "")
    w, how = res["winner"], res["how"]
    went = how in ("dec", "draw")
    if mk == "distance":
        return 1 if went == (not sel.lower().startswith("doesn")) else 0
    side = 0 if sel.startswith(str(names[0])) else 1 if sel.startswith(str(names[1])) else None
    if side is None:
        return None
    if mk == "moneyline":
        return None if w < 0 else 1 if w == side else 0
    if mk == "method":
        said = sel[len(str(names[side])):].strip().lower()
        want = "ko" if "ko" in said else "sub" if "submission" in said else "dec"
        return 1 if w == side and how == want else 0
    if mk == "fighter_finish":
        return 1 if w == side and how in ("ko", "sub") else 0
    return None


def _r(x, k=4):
    return None if x is None else round(float(x), k)


def grade_fight(sim: dict, res: dict, key: str = "") -> dict:
    """One fought bout's grade (the module's doc)."""
    names = (sim.get("a"), sim.get("b"))
    pa, pb = float(sim.get("p_a_win") or 0.0), float(sim.get("p_b_win") or 0.0)
    w, how = res["winner"], res["how"]
    way = "draw" if w < 0 else f"{'ab'[w]}_{how}"
    shares = {k: float((sim.get("method") or {}).get(k) or 0.0) for k in WAYS}
    out = {"key": key, "date": sim.get("date"), "a": names[0], "b": names[1], "division": sim.get("division"),
           "rounds": sim.get("rounds"), "result": {"winner": w, "how": how, "round": res.get("round"),
                                                   "end": res.get("end")},
           "said": {"p_a_win": _r(pa), "p_b_win": _r(pb), "p_way": _r(shares.get(way)),
                    "p_distance": _r(sim.get("p_distance")),
                    "likeliest": max(WAYS, key=lambda k: shares[k]) if any(shares.values()) else None,
                    # each ending's share either man's way, to read the sims' knockouts, submissions and decisions
                    # against how often fights really end so
                    **{f"p_{h}": _r(shares[f"a_{h}"] + shares[f"b_{h}"]) for h in ("ko", "sub", "dec")}}}
    market_pa = (sim.get("market") or {}).get("p_a")
    if w >= 0:
        won_a = 1.0 if w == 0 else 0.0
        out["winner_right"] = (pa >= pb) == (w == 0)
        p_win = pa / (pa + pb) if pa + pb > 0 else 0.5
        out["brier"] = {"win": _r((p_win - won_a) ** 2),
                        "market": _r((float(market_pa) - won_a) ** 2) if market_pa is not None else None}
    else:
        out["winner_right"] = None
        out["brier"] = {"win": None, "market": None}
    out["brier"]["way"] = _r(sum((shares[k] - (1.0 if k == way else 0.0)) ** 2 for k in WAYS))
    went = 1.0 if how in ("dec", "draw") else 0.0
    if sim.get("p_distance") is not None:
        out["brier"]["distance"] = _r((float(sim["p_distance"]) - went) ** 2)
    # the rounds lines: over 1.5 is a fight still going 2:30 into the second
    end = res.get("end")
    if end is not None:
        lines = {}
        for line, p in (sim.get("rounds_ou") or {}).items():
            try:
                cut = float(line) * 300.0
            except ValueError:
                continue
            lines[line] = {"p": _r(p), "over": 1 if end > cut else 0}
        out["rounds_ou"] = lines
    if how in ("ko", "sub") and res.get("round"):
        fr = {int(r[0]): (float(r[1]), float(r[2])) for r in sim.get("finish_round") or [] if len(r) >= 3}
        got = fr.get(int(res["round"]))
        if got:
            out["said"]["p_round"] = _r(got[0] + got[1])
    # each man's numbers against the spread of the fights
    bands = []
    for i, f in enumerate(sim.get("fighters") or []):
        real = (res.get("lines") or [None, None])[i] if i < 2 else None
        if not real:
            continue
        for stat, _col in STATS:
            band = (f.get("lines") or {}).get(stat) or {}
            v = real.get(stat)
            if v is None or band.get("p10") is None:
                continue
            bands.append({"side": i, "stat": stat, "actual": int(v), "p10": band["p10"], "p50": band["p50"],
                          "p90": band["p90"], "mean": band.get("mean")})
    out["lines"] = bands if bands else None
    props = []
    for p in sim.get("props") or []:
        o = _outcome(p, res, names)
        if o is None:
            continue
        props.append({"market": p.get("market"), "selection": p.get("selection"), "hit": p.get("hit"),
                      "p": p.get("p"), "posted": bool(p.get("posted")), "result": float(o)})
    out["props"] = props
    return out


def grade_pass(conn, where, today=None) -> dict:
    """Every kept pregame simulation whose bout is fought, graded (and graded again, within GRADE_DAYS, when its
    numbers land after its result); a bout GRADE_DAYS gone with no result closed as not fought. Never raises on one
    bout."""
    today = today or _dt.date.today()
    counts = {"graded": 0, "waiting": 0, "closed": 0}
    base = Path(where) / DIR / SPORT
    for p in sorted(base.glob("*.json.gz")) if base.is_dir() else []:
        try:
            day = _dt.date.fromisoformat(p.name[:10])
        except ValueError:
            continue
        if day > today:
            continue
        doc = _read(p)
        if not doc or not isinstance(doc.get("sim"), dict):
            continue
        g = doc.get("graded")
        old = (today - day).days > GRADE_DAYS
        if g and (g.get("void") or g.get("lines") is not None or old):
            continue
        try:
            res = result_for(conn, doc["sim"])
        except Exception:                                     # noqa: BLE001
            continue
        if res is None:
            if g or not old:
                counts["waiting"] += 0 if g else 1
                continue
            doc["graded"] = {"key": p.name[:-8], "date": doc["sim"].get("date"), "void": "no result"}
            counts["closed"] += 1
        else:
            fresh = grade_fight(doc["sim"], res, key=p.name[:-8])
            if g and fresh.get("lines") is None:
                continue
            doc["graded"] = fresh
            counts["graded"] += 1
        doc["graded_at"] = _dt.datetime.now().isoformat(timespec="seconds")
        _write(p, doc)
    return counts


def owed(where, today=None) -> list:
    """The fighters of every kept bout that is over and not yet graded (its date passed, within GRADE_DAYS), for the
    launcher's fresh read of their newest fights (engine/ufc/history.fill_results): each bout's red corner, then its
    blue."""
    today = today or _dt.date.today()
    base = Path(where) / DIR / SPORT
    out = []
    for p in sorted(base.glob("*.json.gz"), reverse=True) if base.is_dir() else []:
        try:
            day = _dt.date.fromisoformat(p.name[:10])
        except ValueError:
            continue
        # from the day after the card (ESPN files a night's bouts under the next day's date in UTC)
        if day >= today or (today - day).days > GRADE_DAYS:
            continue
        doc = _read(p)
        if not doc or doc.get("graded") or not isinstance(doc.get("sim"), dict):
            continue
        for n in (doc["sim"].get("a"), doc["sim"].get("b")):
            if n and n not in out:
                out.append(n)
    return out


def rows(where) -> list:
    """Every graded bout's row (the fought ones), newest first."""
    base = Path(where) / DIR / SPORT
    out = []
    for p in sorted(base.glob("*.json.gz"), reverse=True) if base.is_dir() else []:
        doc = _read(p)
        g = (doc or {}).get("graded")
        if isinstance(g, dict) and not g.get("void"):
            out.append(g)
    return out


def _mean(xs):
    xs = [float(x) for x in xs if x is not None]
    return round(sum(xs) / len(xs), 4) if xs else None


def summary(got: list) -> dict:
    """The record rolled up: the winner, the seven ways, the distance, each man's numbers and the board's markets."""
    decided = [r for r in got if r.get("winner_right") is not None]
    out = {"fights": len(got), "winner": {"right": sum(1 for r in decided if r["winner_right"]), "of": len(decided)},
           "brier": {k: _mean([(r.get("brier") or {}).get(k) for r in got])
                     for k in ("win", "market", "way", "distance")},
           "said_way": _mean([(r.get("said") or {}).get("p_way") for r in got])}
    # how they ended against what the sims said: each way's share said and seen
    out["ways"] = {how: {"said": _mean([(r.get("said") or {}).get("p_" + how) for r in got]),
                         "seen": _mean([1.0 if (r.get("result") or {}).get("how") == how else 0.0 for r in got])}
                   for how in ("ko", "sub", "dec")}
    out["distance"] = {"said": _mean([(r.get("said") or {}).get("p_distance") for r in got]),
                       "went": _mean([1.0 if (r.get("result") or {}).get("how") in ("dec", "draw") else 0.0
                                      for r in got])}
    bands = [b for r in got for b in r.get("lines") or []]
    if bands:
        by: dict = {}
        for b in bands:
            s = by.setdefault(b["stat"], {"n": 0, "inside": 0, "below": 0, "above": 0, "miss": 0.0, "bias": 0.0})
            s["n"] += 1
            v = b["actual"]
            s["below" if v < b["p10"] else "above" if v > b["p90"] else "inside"] += 1
            s["miss"] += abs(v - b["p50"])
            s["bias"] += float(b.get("mean") if b.get("mean") is not None else b["p50"]) - v
        out["lines"] = {k: {"n": s["n"], "inside": round(s["inside"] / s["n"], 4),
                            "below": round(s["below"] / s["n"], 4), "above": round(s["above"] / s["n"], 4),
                            "median_miss": round(s["miss"] / s["n"], 2), "bias": round(s["bias"] / s["n"], 2)}
                        for k, s in sorted(by.items())}
    props = [p for r in got for p in r.get("props") or [] if p.get("result") in (0.0, 1.0)]
    if props:
        out["props"] = {"n": len(props), "won": _mean([p["result"] for p in props]),
                        "sim": _mean([p.get("hit") for p in props]), "ours": _mean([p.get("p") for p in props]),
                        "brier_sim": _mean([(float(p["hit"]) - p["result"]) ** 2 for p in props
                                            if p.get("hit") is not None]),
                        "brier_ours": _mean([(float(p["p"]) - p["result"]) ** 2 for p in props
                                             if p.get("p") is not None])}
    return out


def public_row(g: dict) -> dict:
    """A graded bout as the page lists it: the two men, the sim's chances and likeliest ending, and what happened."""
    said = g.get("said") or {}
    return {"date": g.get("date") if _DAY.match(str(g.get("date") or "")) else None, "a": g.get("a"), "b": g.get("b"),
            "p_a_win": said.get("p_a_win"), "p_b_win": said.get("p_b_win"), "likeliest": said.get("likeliest"),
            "p_way": said.get("p_way"), "result": g.get("result"), "winner_right": g.get("winner_right"),
            "brier": g.get("brier"),
            "inside": [sum(1 for b in g.get("lines") or [] if b["p10"] <= b["actual"] <= b["p90"]),
                       len(g.get("lines") or [])] if g.get("lines") else None}


def record_doc(where) -> dict:
    """The record the Sim Games page reads: the roll-up, and the newest bouts one line each."""
    got = rows(where)
    return {"league": SPORT, "built_at": _dt.datetime.now().isoformat(timespec="seconds"), "summary": summary(got),
            "fights": [public_row(g) for g in got[:PAGE_FIGHTS]]}
