"""The Smith-Njigba signature and confluence, read off the journal's settled picks and the Sim Games kept before each
game (the December audit's section 7; H5 and H6 in docs/AUDIT_2026-12_PLAN.md).

The owner's example (docs/QELLYS_FULL_AUDIT_PROMPT.md): "we predicted that Jaxon Smith-Njigba was going to go under on
his receptions last night, and we were able to use a combination of game sims and stuff." Two questions follow, and
both are answered here from what the box already keeps, nothing new fetched:

  * H5, THE SIGNATURE. A pick whose side is the Sim Game's (the sim's median on that side of the line) where the
    market favours the other side (its fair chance of the over, de-vigged at pick time, ``fair_consensus``, under
    half for an over, over half for an under): does it win above price? The brief's signature also asks for the
    matchup read agreeing; the journal does not keep a pick's matchup read, so this reads the sim-against-market
    part, and says so.
  * H6, CONFLUENCE. For every pick, how many of three independent reads agree with its side: the board's projection
    against the line (``projection``), the sim's median, and the market's fair chance (over half on the pick's
    side). Does more agreement mean more wins above price? (The brief names seven reads; the journal keeps these
    three for every pick. The line's move, a sharp book and the prediction markets are not journaled per pick.)

Each pick's sim is its game's pre-game file (engine/simrecord.save_pregame: ``<dir>/sim_record/<sport>/<day>_<AWAY>_
<HOME>.json.gz``), found by the pick's day and its club; the player's line for the pick's market is its ``p50``.

Both are read on history (the earlier half of the dates chooses nothing: there is nothing to tune; the later half is
printed beside the whole as the hold-out) and forward from REGISTERED. Read-only; standard library only;
`python3 homecheck.py signals` prints it on the box.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

REGISTERED = "2026-12-09"
#: The journal's products read: Most Likely (both halves and the one board), the reports, Edge, Over/Under, the
#: Pick of the Day.
CATEGORIES = ("likely", "likely_live", "board", "report", "main", "overunder", "potd")
#: A market's line in the sim's players (simrecord grade_players: ``lines``), where its name differs.
STAT = {"strikeouts": "strikeouts_pitched"}
SPORTS = ("nfl", "cfb", "nba", "cbb", "nhl", "mlb", "wnba")


def _sim_dir(where=None) -> Path:
    if where is not None:
        return Path(where)
    from . import gate, simrecord
    return Path(gate.FULL_DIR) / simrecord.DIR


def _load(path: Path):
    try:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError):
        return None
    return (doc or {}).get("sim") if isinstance(doc, dict) else None


class Sims:
    """The kept pre-game sims, found by day and club and read once each."""

    def __init__(self, where=None, sport: str = ""):
        self.base = _sim_dir(where)
        #: The league a caller reads one board of (engine/contradictions), for a pick that does not say its own.
        self.sport = sport
        self._files: dict = {}
        self._docs: dict = {}

    def _day_files(self, sport: str, day: str) -> list:
        k = (sport, day)
        if k not in self._files:
            d = self.base / sport
            self._files[k] = sorted(d.glob(f"{day}_*.json.gz")) if d.is_dir() else []
        return self._files[k]

    def find(self, sport: str, day: str, team: str):
        """The sim of ``team``'s game on ``day`` (a doubleheader's first), or None."""
        team = str(team or "").upper()
        if not team or not day:
            return None
        for p in self._day_files(sport, day):
            parts = p.name[:-len(".json.gz")].split("_")
            if len(parts) >= 3 and team in (parts[1].upper(), parts[2].upper()):
                if p not in self._docs:
                    self._docs[p] = _load(p)
                return self._docs[p]
        return None


def _norm(name) -> str:
    from .sources.oddsapi import normalize_name
    try:
        return normalize_name(str(name or ""))
    except Exception:                                         # noqa: BLE001
        return str(name or "").strip().lower()


def sim_lines(sim: dict, player: str, market: str) -> dict | None:
    """The sim's range of ``player``'s ``market`` (its ``lines`` entry: p10, p50, p90, mean), or None."""
    want = _norm(player)
    stat = STAT.get(market, market)
    for p in (sim or {}).get("players") or []:
        if _norm(p.get("name")) == want:
            q = (p.get("lines") or {}).get(stat)
            return q if isinstance(q, dict) else None
    return None


def sim_median(sim: dict, player: str, market: str):
    """The sim's median of ``player``'s ``market`` (its ``lines`` p50), or None."""
    q = sim_lines(sim, player, market)
    if q and q.get("p50") is not None:
        try:
            return float(q["p50"])
        except (TypeError, ValueError):
            return None
    return None


def _side_of(value, line) -> str | None:
    try:
        v, ln = float(value), float(line)
    except (TypeError, ValueError):
        return None
    return "OVER" if v > ln else "UNDER" if v < ln else None


def market_side(fair_over) -> str | None:
    """The side the market favours: its fair chance of the over above half, the over; below, the under."""
    try:
        f = float(fair_over)
    except (TypeError, ValueError):
        return None
    if not 0.0 < f < 1.0 or f == 0.5:
        return None
    return "OVER" if f > 0.5 else "UNDER"


def picks(conn, sims: Sims) -> list:
    """Every settled prop pick of CATEGORIES, as dicts, with its sim's median (``sim_p50``) where its game's sim is
    kept, and its reads: ``sim_side``, ``market_side``, ``proj_side``, ``signature`` and ``agree`` (0 to 3)."""
    from .ledger import day_expr
    cols = {r[1] for r in conn.execute("PRAGMA table_info(bets)")}
    want = ["sport", "status", "odds", "hit_prob", "pnl_units", "stake_units", "side", "line", "closing_line",
            "fair_consensus", "closing_fair", "market", "player", "team", "projection", "category"]
    sel = ", ".join(c if c in cols else f"NULL AS {c}" for c in want)
    cur = conn.execute(f"SELECT {sel}, {day_expr()} AS day FROM bets WHERE status IN ('won','lost','push') "
                       f"AND category IN ({','.join('?' * len(CATEGORIES))}) AND upper(side) IN ('OVER','UNDER')",
                       CATEGORIES)
    names = [d[0] for d in cur.description]
    out = []
    for row in cur.fetchall():
        r = dict(zip(names, tuple(row)))
        sport = str(r.get("sport") or "").lower()
        if sport not in SPORTS:
            continue
        side = str(r.get("side") or "").upper()
        sim = sims.find(sport, str(r.get("day") or "")[:10], r.get("team"))
        med = sim_median(sim, r.get("player"), str(r.get("market") or "")) if sim else None
        r["sim_p50"] = med
        r["sim_side"] = _side_of(med, r.get("line")) if med is not None else None
        r["market_side"] = market_side(r.get("fair_consensus"))
        r["proj_side"] = _side_of(r.get("projection"), r.get("line"))
        r["signature"] = bool(r["sim_side"] and r["market_side"] and r["sim_side"] == side
                              and r["market_side"] != side)
        r["agree"] = sum(1 for s in (r["proj_side"], r["sim_side"], r["market_side"]) if s == side)
        r["reads"] = sum(1 for s in (r["proj_side"], r["sim_side"], r["market_side"]) if s is not None)
        out.append(r)
    return out


def _later_half(rows: list) -> tuple:
    hist = sorted((r for r in rows if str(r.get("day") or "") < REGISTERED), key=lambda r: str(r.get("day") or ""))
    if not hist:
        return [], None
    cut = str(hist[len(hist) // 2].get("day") or "")
    return [r for r in hist if str(r.get("day") or "") >= cut], cut


def report(conn, where=None) -> list:
    from .scoreboard import bets_line, summarize
    rows = picks(conn, Sims(where))
    with_sim = [r for r in rows if r["sim_p50"] is not None]
    out = [f"SIGNALS (H5 and H6, registered {REGISTERED}): the Smith-Njigba signature (the sim's side against the "
           "market's) and confluence (projection, sim, market agreeing), on settled prop picks. WAP: hit less the "
           "market's fair; +BE: less the price's break-even; ±95%.",
           f"  {len(rows):,} settled prop picks; {len(with_sim):,} with their game's sim kept "
           f"({len(with_sim) / len(rows):.0%})." if rows else "  no settled prop picks",
           "  The brief's signature also asks for the matchup read agreeing: the journal keeps no matchup read per "
           "pick, so this is the sim-against-market part alone."]
    later, cut = _later_half(rows)
    fwd = [r for r in rows if str(r.get("day") or "") >= REGISTERED]
    for head, part in (("every settled pick", rows), (f"history's later half, from {cut}", later),
                       (f"forward, from {REGISTERED}", fwd)):
        if not part:
            continue
        out.append(f"== {head}")
        sig = [r for r in part if r["signature"]]
        rest = [r for r in part if r["sim_side"] and r["market_side"] and not r["signature"]]
        out.append("  " + bets_line("H5 the signature (sim's side, market's other)", summarize(sig)))
        out.append("  " + bets_line("    the rest with both reads", summarize(rest)))
        for k in (0, 1, 2, 3):
            grp = [r for r in part if r["reads"] == 3 and r["agree"] == k]
            if grp:
                out.append("  " + bets_line(f"H6 {k} of 3 reads agree", summarize(grp)))
    by_sport = {}
    for r in with_sim:
        by_sport.setdefault(r["sport"], []).append(r)
    for sp, part in sorted(by_sport.items()):
        sig = [r for r in part if r["signature"]]
        s = summarize(sig)
        if s.get("n"):
            out.append(f"  {sp}: " + bets_line("the signature", s))
    return out
