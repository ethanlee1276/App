"""The UFC Sim Game's inputs (engine/simfight), read off the UFC card and the fighter dossiers.

What a bout is fought from, and where each number comes from:

  * each man's numbers (data/ufc_dossiers.json, the card's own dossiers): significant strikes landed and absorbed a
    minute, striking defence, knockdowns per hundred landed, takedowns a fifteen with their accuracy and his takedown
    defence, control a fifteen, submission attempts a fifteen, the knockouts he has suffered (the last three fights'
    too), the times he has been finished, his third-round fade, his age and his style;
  * who wins: the card's two prices, the vig taken out (the moneyline); with no price, the model's own chance
    (engine/ufc/model.win_probability), said so on the page;
  * how: the board's method model (engine/ufc/model.method_conditionals, each man's KO, submission and decision mix
    given he wins: the division's finishes and his own), scaled to the market's chance, then where the card is
    (engine/ufc/environment: a 25-foot cage, altitude) as the board applies it;
  * the cage: 25 feet at the promotion's own facility, 30 in an arena (the card's venue).

A bout with no dossier for either man is not fought (the card's own rule: no dossier, no number), and its page says
so.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import re

from . import simgameboard as SB

#: Where a card's bout sits in the members' folder: one file a bout.
PREFIX = "ufc_sim_"


def _f(x, d=None):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return d
    return v if math.isfinite(v) else d


def slug(name) -> str:
    """A fighter's name as a file's part: letters and digits, upper case, sixteen at most."""
    return re.sub(r"[^A-Za-z0-9]", "", str(name or "")).upper()[:16]


def file_name(f: dict) -> str:
    date = re.sub(r"[^0-9-]", "", str(f.get("date") or ""))[:10]
    return f"{PREFIX}{date}_{slug(f.get('a'))}_{slug(f.get('b'))}.json"


def _et_date(commence: str) -> str:
    """The card's day as the site says it (Eastern): a Saturday-night bout after midnight UTC is still Saturday's."""
    try:
        t = dt.datetime.fromisoformat(str(commence).replace("Z", "+00:00"))
    except ValueError:
        return str(commence or "")[:10]
    if t.tzinfo is None:
        return t.date().isoformat()
    return (t.astimezone(dt.timezone.utc) - dt.timedelta(hours=5)).date().isoformat()


def board_fights(board: dict, now: dt.datetime | None = None) -> list:
    """The card's bouts: ``[{a, b, a_odds, b_odds, date, kickoff, division, venue, city, rounds, state}]``, soonest
    first (ufc_build's `sim_bouts`, every bout on the card with its two prices)."""
    out = []
    now = now or dt.datetime.now(dt.timezone.utc)
    for b in (board or {}).get("sim_bouts") or []:
        if not isinstance(b, dict) or not b.get("a") or not b.get("b"):
            continue
        kick = str(b.get("commence") or "")
        state = "pre"
        try:
            t = dt.datetime.fromisoformat(kick.replace("Z", "+00:00"))
            if t.tzinfo is not None and t <= now:
                state = "post"
        except ValueError:
            pass
        out.append({"a": str(b["a"]), "b": str(b["b"]), "a_odds": b.get("a_odds"), "b_odds": b.get("b_odds"),
                    "date": _et_date(kick) if kick else str((board or {}).get("event_date") or "")[:10],
                    "kickoff": kick, "division": str(b.get("division") or ""), "venue": str(b.get("venue") or ""),
                    "city": str(b.get("city") or ""), "rounds": int(_f(b.get("rounds"), 3) or 3), "state": state,
                    "title": bool(b.get("title"))})
    out.sort(key=lambda f: (f["kickoff"], f["a"]))
    return out


def dossiers(path=None) -> dict:
    """The card's dossiers, by the odds feed's normalised name (ufc_build's own lookup); ``path`` another store (a
    test's)."""
    from .ufc import fighters as UF
    from .sources.oddsapi import normalize_name
    return {normalize_name(k): v for k, v in UF.load(path).items()}


def _dossier(store: dict, name: str):
    from .sources.oddsapi import normalize_name
    return store.get(normalize_name(name))


def missing(f: dict, store: dict) -> list:
    """The men on a bout with no dossier (no dossier, no fight)."""
    return [n for n in (f["a"], f["b"]) if _dossier(store, n) is None]


def fight_inputs(f: dict, store: dict) -> dict | None:
    """Everything engine/simfight fights one bout from, or None without both dossiers."""
    from .ufc import environment as UE, model as UM
    da, db_ = _dossier(store, f["a"]), _dossier(store, f["b"])
    if da is None or db_ is None:
        return None
    p_a = None
    try:
        if f.get("a_odds") and f.get("b_odds"):
            from .nba.prob import devig
            p_a = devig(int(f["a_odds"]), int(f["b_odds"]))[0]
    except (TypeError, ValueError):
        p_a = None
    priced = p_a is not None
    if p_a is None:
        p_a = UM.win_probability(da, db_)[0]
    division = f.get("division") or da.get("division") or db_.get("division") or ""
    cond_a = UM.method_conditionals(da, db_, division)
    cond_b = UM.method_conditionals(db_, da, division)
    joint = UM.joint_method(p_a, cond_a, cond_b)
    joint = UE.apply_to_joint(joint, UE.distribution_shift(f.get("venue", ""), f.get("city", "")))
    cage = UE.cage_size(f.get("venue", "")) if f.get("venue") else {}
    keep = ("name", "age", "division", "archetype", "ufc_fights", "fights", "record", "slpm", "sapm", "str_def",
            "kd_per100", "td_per15", "td_acc", "tdd", "ctrl_per15", "sub_att_per15", "ko_losses", "ko_losses_last3",
            "times_finished", "r3_decay", "espn_id")
    return {"league": "ufc", "a": f["a"], "b": f["b"], "date": f.get("date"), "rounds": f.get("rounds") or 3,
            "division": division, "title": bool(f.get("title")),
            "cage_ft": _f((cage or {}).get("feet"), 30.0) or 30.0,
            "market": {"p_a": round(float(p_a), 4), "priced": priced},
            "method": {k: joint[k] for k in ("a_ko", "a_sub", "a_dec", "b_ko", "b_sub", "b_dec")},
            "fighters": {f["a"]: {k: da.get(k) for k in keep if da.get(k) is not None},
                         f["b"]: {k: db_.get(k) for k in keep if db_.get(k) is not None}}}


#: The market's chance to the step a bout is fought again for (a cent moves nothing the page shows).
MARKET_STEP = 0.02


def inputs_key(inputs: dict, version: int, trials: int) -> str:
    core = json.loads(json.dumps(inputs, default=str))
    mk = core.get("market") or {}
    if mk.get("p_a") is not None:
        mk["p_a"] = round(round(float(mk["p_a"]) / MARKET_STEP) * MARKET_STEP, 4)
    core["method"] = {k: round(float(v), 3) for k, v in (core.get("method") or {}).items()}
    blob = json.dumps({"v": version, "n": trials, "in": core}, sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def fight_props(board: dict, f: dict) -> list:
    """The board's own lines on this bout, to count across the fights: its pick (the market it chose) and every
    market the model priced on it (engine/ufc/markets: the moneyline, the distance, each man's method and finish),
    each once."""
    name = f"{f['a']} vs {f['b']}"
    seen, out = set(), []
    for row in list((board or {}).get("picks") or []) + list((board or {}).get("pass_list") or []):
        if not isinstance(row, dict) or row.get("fight") != name:
            continue
        rows = [row] if row.get("market") and row.get("selection") else []
        rows += [r for r in row.get("market_board") or [] if isinstance(r, dict)]
        for r in rows:
            key = (str(r.get("market")), str(r.get("selection")))
            if key in seen or not r.get("market") or not r.get("selection"):
                continue
            seen.add(key)
            out.append({"market": r.get("market"), "selection": r.get("selection"),
                        "p": _f(r.get("p", r.get("p_final"))), "posted": r is row and row.get("kind") == "pick"})
    return out


def props_key(props) -> str:
    """The board's markets on a bout, as a key: a bout whose markets change (a pick posts, a market is priced) is
    fought again once, to count them; their prices moving is not a change."""
    blob = json.dumps(sorted([str(p.get("market")), str(p.get("selection")), bool(p.get("posted"))]
                             for p in props or []))
    return hashlib.sha1(blob.encode()).hexdigest()[:8]


def faces(store: dict, f: dict) -> dict:
    """Each man's ESPN photo, by name, where his dossier keeps his id."""
    from .ufc import fighters as UF
    out = {}
    for n in (f["a"], f["b"]):
        d = _dossier(store, n)
        url = UF._face(d) if d else ""
        if url:
            out[n] = url
    return out


def kept_files(full_dir) -> list:
    return SB.kept_files(full_dir, "ufc")
