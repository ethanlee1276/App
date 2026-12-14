"""THE RECORD'S OWN CHECK: where the picks run off what we said they would do (14 December 2026).

The owner: "It still feels like the nightly checks aren't doing much and the weekly checks aren't doing much ... Any
other thing the audit might have missed, we can dive deeper in and fix and make shit better." The nightly read the
code and the box's heartbeat (engine/livecheck): whether each job ran, never whether the picks it made were any good.
On 14 December, by hand off the public record, the NBA's reports' rebounds-plus-assists unders had gone 15-26 and
their steals unders at 1.5 hit 62.9% where the price asked 68.3% (116), the NBA's points had been off every ticket
for four days after the record released their bench, and nothing scheduled had said a word of any of it. This reads
the same public files the site publishes and says so, part by part, in the shape engine/livecheck's problems take:

  * `likely_sides`: a Most Likely book's market and side whose picks hit far from the chance we gave them
    (record.json likely_by_sport ... by_market ... sides): too high is the one that costs, too low leaves wins on
    the table;
  * `report_sides`: a game report market and side whose picks hit far under the league's other report picks
    (report_by_sport ... by_market_side); one already answered (`HANDLED`) is a note at the count it had then, and
    the picks graded since are read on their own;
  * `parlay_legs`: a market whose game parlay legs hit far under the chance the tickets were priced on
    (game_parlay_record ... markets);
  * `bench`: a market the record's stake plan released whose picks the tickets still count as benched (the
    heartbeat's boards.<sport>.pick_fates beside record.json staked.plan), the 14 December bug.

"Far" is a z of DRIFT_Z or more on DRIFT_MIN_N picks or more (a binomial's own spread at the chance it is read
against): a week's noise on a small market says nothing, and a report that cries wolf nightly teaches the owner to
skim it. Every finding names where to look.

    python3 -m engine.recordcheck                     # the live site's record.json and heartbeat
    python3 -m engine.recordcheck --file record.json --heartbeat heartbeat.json
    python3 -m engine.recordcheck --json

Read-only: two GETs of public files (User-Agent qellys-check/1.0), nothing else.
"""
from __future__ import annotations

import json
import math
import sys

RECORD_URL = "https://qellysbook.com/data/record.json"
HEARTBEAT_URL = "https://qellysbook.com/data/heartbeat.json"
AGENT = "qellys-check/1.0"
BAD, WARN, NOTE = "bad", "warn", "note"
#: A finding needs this many graded picks and a gap this many of its own spreads wide.
DRIFT_MIN_N = 60
DRIFT_Z = 2.5
#: A report market and side is read beside its league's other report picks from this many, and is bad past
#: REPORT_BAD_Z (a side priced at 57% against the rest at 67% sits about 1.4 under them on 41 picks by its price alone).
REPORT_MIN_N = 25
REPORT_BAD_Z = 3.0
#: A market's parlay legs, from this many graded.
LEGS_MIN_N = 40
#: WHAT THE RECORD HAS ALREADY BEEN ANSWERED ON. The record keeps one count a report market and side since mid-November,
#: so a side taken off the tickets would read bad every night until its old picks aged out, and a check that cries wolf
#: nightly is skimmed. Each is held at its count the day the fix went in: while the count stands it is a note, and the
#: picks graded after it are read on their own, by the same bars as any side (`report_sides`).
HANDLED = {"report.nba.reb_ast|UNDER": {"w": 15, "l": 26, "since": "2026-12-14",
                                        "by": "kept off every ticket (gameparlays.RECORD_OFF_LEGS)"}}
_REPORT_LOOK = "engine/gameparlays (RECORD_OFF_LEGS, off_parlays) and gamereport._card_doubted"


def _problem(part: str, level: str, what: str, look: str = "") -> dict:
    return {"part": part, "level": level, "what": what, **({"look": look} if look else {})}


def _z(hit: float, p: float, n: int) -> float:
    p = min(max(float(p), 0.01), 0.99)
    return (float(hit) - p) / math.sqrt(p * (1.0 - p) / n)


def _share(x) -> float | None:
    """A rate as a share (0.6, not 60)."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v / 100.0 if v > 1.0 else v


def likely_sides(record: dict) -> list:
    out = []
    for sport, book in sorted((record.get("likely_by_sport") or {}).items()):
        for market, row in sorted(((book or {}).get("by_market") or {}).items()):
            for side, s in sorted(((row or {}).get("sides") or {}).items()):
                n = int((s or {}).get("n") or 0)
                said, hit = _share((s or {}).get("claimed")), _share((s or {}).get("actual"))
                if n < DRIFT_MIN_N or said is None or hit is None:
                    continue
                z = _z(hit, said, n)
                if abs(z) < DRIFT_Z:
                    continue
                how = ("our chance is too high: it costs" if z < 0 else
                       "our chance is too low: the board passes on wins")
                out.append(_problem(f"likely.{sport}.{market}.{side}", WARN if z > 0 else BAD,
                                    f"{sport.upper()} Most Likely {market} {side.lower()}s hit {hit:.1%} where we said "
                                    f"{said:.1%} ({n} picks, z {z:+.1f}): {how}.",
                                    "the league's calibration (calibrate.py; the box's weekly refit) and "
                                    "engine/legfit's side cells"))
    return out


def report_sides(record: dict) -> list:
    out = []
    for sport, book in sorted((record.get("report_by_sport") or {}).items()):
        rows = {k: v for k, v in ((book or {}).get("by_market_side") or {}).items() if isinstance(v, dict)}
        w_all = sum(int(v.get("w") or 0) for v in rows.values())
        l_all = sum(int(v.get("l") or 0) for v in rows.values())
        for key, v in sorted(rows.items()):
            w, l = int(v.get("w") or 0), int(v.get("l") or 0)
            market, _, side = key.partition("|")
            part = f"report.{sport}.{key}"
            rest_w, rest_n = w_all - w, w_all + l_all - (w + l)
            done = HANDLED.get(part)
            if done and w >= int(done["w"]) and l >= int(done["l"]):
                # answered already: its old picks are a note, the ones graded since are read on their own
                w, l = w - int(done["w"]), l - int(done["l"])
                said = (f"{sport.upper()} game report {market} {side.lower()}s, {done['w']}-{done['l']} when they were "
                        f"{done['by']} on {done['since']}")
                if not _report_gap(out, part, sport, market, side, w, l, rest_w, rest_n, v, since=done["since"]):
                    out.append(_problem(part, NOTE, said + (f"; {w}-{l} graded since." if w + l else
                                                            "; none graded since.")))
                continue
            _report_gap(out, part, sport, market, side, w, l, rest_w, rest_n, v)
    return out


def _report_gap(out: list, part: str, sport: str, market: str, side: str, w: int, l: int, rest_w: int, rest_n: int,
                v: dict, since: str | None = None) -> bool:
    """A report side's picks far under the league's other report picks, added to ``out``; True when it was."""
    n = w + l
    if n < REPORT_MIN_N or rest_n < REPORT_MIN_N * 4:
        return False
    p_rest = rest_w / rest_n
    z = _z(w / n, p_rest, n)
    if z > -DRIFT_Z:
        return False
    # read beside the league's other report picks, not its own price (the book keeps none): a side priced lower than
    # the rest is expected some way under them, so only a wide gap is bad
    went = (f"went {w}-{l} since {since} ({w / n:.0%})" if since else
            f"went {w}-{l} ({w / n:.0%}, {float(v.get('net_u') or 0):+.2f}u)")
    out.append(_problem(part, BAD if z <= -REPORT_BAD_Z else WARN,
                        f"{sport.upper()} game report {market} {side.lower()}s {went} where the league's other report "
                        f"picks hit {p_rest:.0%} (z {z:+.1f}).", _REPORT_LOOK))
    return True


def parlay_legs(record: dict) -> list:
    out = []
    for sport, kinds in sorted((record.get("game_parlay_record") or {}).items()):
        acc: dict = {}
        for kind in ("three", "two"):
            for m in ((kinds or {}).get(kind) or {}).get("markets") or []:
                try:
                    g, won, ch = int(m.get("graded") or 0), int(m.get("won") or 0), float(m.get("chance") or 0)
                except (TypeError, ValueError):
                    continue
                a = acc.setdefault(str(m.get("market") or ""), [0, 0, 0.0])
                a[0] += g
                a[1] += won
                a[2] += ch * g
        for market, (g, won, chg) in sorted(acc.items()):
            if g < LEGS_MIN_N or not market:
                continue
            said, hit = chg / g, won / g
            z = _z(hit, said, g)
            if z > -DRIFT_Z:
                continue
            out.append(_problem(f"legs.{sport}.{market}", BAD,
                                f"{sport.upper()} game parlay {market} legs hit {won} of {g} ({hit:.0%}) where the "
                                f"tickets were priced on {said:.0%} (z {z:+.1f}).",
                                "engine/legfit (the league's and the market's shift) and engine/gameparlays"))
    return out


def bench(record: dict, heartbeat: dict | None) -> list:
    out = []
    plan = ((record.get("staked") or {}).get("plan") or {})
    boards = ((heartbeat or {}).get("boards") or {})
    for sport, p in sorted(plan.items()):
        marks = (p or {}).get("benched_markets") or {}
        if not marks:
            continue
        held = [m for m, b in marks.items() if not (b or {}).get("released")]
        fates = ((boards.get(sport) or {}).get("pick_fates") or {})
        n = int(fates.get("benched") or 0)
        if n and not held:
            freed = ", ".join(f"{m} (released {b.get('released')})" for m, b in sorted(marks.items()))
            out.append(_problem(f"bench.{sport}", BAD,
                                f"{sport.upper()}: the record's stake plan has released every benched market "
                                f"({freed}), but the board still counts {n} report "
                                f"pick{'s' if n != 1 else ''} benched.",
                                "engine/gameparlays.stake_plan and every stakeplan.market_benched read"))
    return out


CHECKS = (bench, report_sides, parlay_legs, likely_sides)


def check(record: dict, heartbeat: dict | None = None) -> list:
    """Every finding, the bad ones first. Never raises: a check that cannot read its part says so."""
    out = []
    for fn in CHECKS:
        try:
            out += fn(record, heartbeat) if fn is bench else fn(record)
        except Exception as exc:                                    # noqa: BLE001
            out.append(_problem(fn.__name__, WARN, f"could not read the record ({type(exc).__name__}: {exc})",
                                "engine/recordcheck"))
    return sorted(out, key=lambda p: ({BAD: 0, WARN: 1}.get(p["level"], 2), p["part"]))


def _get(url: str) -> dict:
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:            # noqa: S310 — a fixed public https address
        return json.loads(r.read().decode("utf-8"))


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    def arg(name):
        return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None
    rec_path, hb_path = arg("--file"), arg("--heartbeat")
    record = json.load(open(rec_path, encoding="utf-8")) if rec_path else _get(RECORD_URL)
    heartbeat = (json.load(open(hb_path, encoding="utf-8")) if hb_path else
                 (None if rec_path else _get(HEARTBEAT_URL)))
    found = check(record, heartbeat)
    if "--json" in argv:
        print(json.dumps(found, indent=1))
    else:
        if not [p for p in found if p["level"] != NOTE]:
            print("The record: nothing runs off what we said.")
        for p in found:
            mark = {BAD: "❌", WARN: "⚠️ "}.get(p["level"], "✓ ")
            print(f"  {mark} {p['what']}" + (f"\n      look: {p['look']}" if p.get("look") else ""))
    return 1 if any(p["level"] == BAD for p in found) else 0


if __name__ == "__main__":
    sys.exit(main())
