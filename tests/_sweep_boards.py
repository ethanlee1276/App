"""Board files for `rendercheck.py --sweep`, built here with no network: a member's NBA board on today's date with
long real names, every pick list filled and its game parlays built by the site's own builder.

The December audit's visual sweep (docs/VISUAL_AUDIT_2026-12.md) measures every page in every shape, and a page with
no data measures nothing: an empty board never overflows. This is what the permanent browser test
(tests/test_every_page_fits_every_phone.py) and the nightly WebKit job serve in place of web/data.

    python3 tests/_sweep_boards.py OUTDIR

Not a test module: `run_tests.py` collects `test_*.py`, so this is imported, never collected.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

#: Four games, the longest names in the league on each side, and the shapes that break layouts: a suffix, a hyphen,
#: an apostrophe, diacritics.
GAMES = (("BOS", "ATL"), ("OKC", "MIN"), ("NOP", "GSW"), ("MIL", "CHA"))
NAMES = {
    "BOS": ["Kristaps Porziņģis", "Jaylen Brown"], "ATL": ["Nickeil Alexander-Walker", "Jalen Johnson"],
    "OKC": ["Shai Gilgeous-Alexander", "Jalen Williams"], "MIN": ["Karl-Anthony Towns", "Anthony Edwards"],
    "NOP": ["Trey Murphy III", "Zion Williamson"], "GSW": ["Jimmy Butler III", "Brandin Podziemski"],
    "MIL": ["Giannis Antetokounmpo", "Kentavious Caldwell-Pope"], "CHA": ["Miles Bridges", "De'Anthony Melton"],
}
MARKETS = (("pts", "Points", 24.5), ("reb", "Rebounds", 8.5), ("ast", "Assists", 6.5),
           ("pra", "Pts + Reb + Ast", 36.5), ("fg3m", "Threes", 2.5), ("pts_reb", "Points + Rebounds", 30.5))
BOOKS = ("DraftKings", "FanDuel")


def _row(i: int, player: str, team: str, g: dict, day: str) -> dict:
    market, label, base = MARKETS[i % len(MARKETS)]
    side = "Over" if i % 4 else "Under"
    line = base + (i % 4)
    p = round(0.74 - (i % 9) * 0.015, 3)
    odds = (-125, -140, -160, -185, -210, -115, 105, -250)[i % 8]
    opp = g["away"] if team == g["home"] else g["home"]
    return {"player": player, "team": team, "opponent": opp, "home": g["home"], "away": g["away"], "position": "F",
            "market": market, "market_label": label, "side": side, "line": line, "odds": odds,
            "book": BOOKS[i % 2], "model_prob": p, "hit_prob": p, "implied_prob": round(p - 0.04, 3), "fair_prob": round(p - 0.04, 3),
            "edge": 0.04,
            "game_date": day, "kickoff": g["kickoff"], "confidence": 7.5 - (i % 5) * 0.4, "grade": "ABCDB"[i % 5],
            "tier": ("top", "strong", "look")[i % 3], "projection": line + (2 if side == "Over" else -2),
            "recommended": True, "bettable": True, "stake": 1.0, "units": 1.0, "kind": "prop", "lane": "prop",
            "reasons": [f"{player} has gone {side.lower()} {line} in 7 of his last 10 games, and the {opp} defence "
                        f"gives up the 4th-most {label.lower()} to his position this season"],
            "recent_values": [round(line + (k % 5 - 2) * 1.5) for k in range(10)],
            "all_lines": [{"book": b, "line": line, "over_odds": odds, "under_odds": -odds} for b in BOOKS]}


def nba(today: dt.date | None = None) -> dict:
    """The member's NBA board."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    day, nxt = today.isoformat(), (today + dt.timedelta(days=1)).isoformat()
    games = [{"date": day, "away": a, "home": h, "kickoff": f"{nxt}T0{k % 3}:30:00Z", "status": "scheduled",
              "spread": -4.5 + k, "total": 228.5 + 2 * k} for k, (a, h) in enumerate(GAMES)]
    rows, i = [], 0
    for g in games:
        for team in (g["away"], g["home"]):
            for player in NAMES[team]:
                rows.append(_row(i, player, team, g, day))
                i += 1
    board = {"sport": "nba", "generated_from": "live", "date": day,
             "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
             "games": games, "recommendations": rows, "most_likely": [dict(r) for r in rows],
             "likely_board": {"rows": [dict(r) for r in rows], "tiers": {"top": 6, "strong": 5, "look": 5},
                              "lanes": {"prop": len(rows)}},
             "long_shots": [], "player_stats": {}, "report_bets": [dict(r, game=f"{r['away']}@{r['home']}")
                                                                    for r in rows[:6]]}
    try:
        from engine import gameparlays as GP
        board["game_parlays"] = GP.build(board, "nba")
        GP.attach_ranked(board, "nba")
    except Exception:                                          # noqa: BLE001
        board["game_parlays"] = {"games": []}
    board.pop("locked", None)
    return board


def write(out_dir) -> list:
    """Write the board files into ``out_dir``; returns their names."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "nba.json").write_text(json.dumps(nba()), encoding="utf-8")
    return sorted(p.name for p in out.iterdir())


if __name__ == "__main__":
    print(write(sys.argv[1] if len(sys.argv) > 1 else "sweepdata"))
