"""Offline, review-only Game Report Parlay storyboard. See docs/REPORT_REELS.md."""
import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
from contextlib import closing

ROOT = Path(__file__).resolve().parents[1]
MARKETS = {"nfl": "receptions", "cfb": "receptions", "nba": "ast",
           "cbb": "ast", "nhl": "sog", "mlb": "hits"}
LABEL = {"receptions": "receptions", "ast": "assists", "sog": "shots on goal", "hits": "hits"}


def require(ok):
    if not ok:
        raise ValueError("unverified input")


def token(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,100}", value))
    return value


def one(rows):
    item, = rows
    return item


def cleared(rights, feed, event, now):
    if rights is None:
        return None
    require(rights["game_id"] == feed["game_id"] and rights["event_id"] == event["id"])
    require(rights["platform"] == "instagram" and rights["commercial_organic"] is True)
    require(rights["geography"] == "worldwide" and rights["edit_scope"] == "trim_crop_caption_brand")
    require(rights["approved"] is True and rights["environment"] == feed["environment"])
    require(isinstance(rights["owner"], str) and rights["owner"].strip())
    token(rights["asset_ref"])
    token(rights["license_id"])
    require(dt.datetime.fromisoformat(rights["expires"].replace("Z", "+00:00")) > now)
    return {k: rights[k] for k in ("owner", "asset_ref", "license_id", "platform",
                                  "commercial_organic", "expires", "geography", "edit_scope")}


def resolve(db, f, rights, now):
    sport, day, game = f["sport"], f["day"], f["game"]
    market = MARKETS[sport]
    require(dt.date.fromisoformat(day) <= now.date() and f["market"] == market)
    require(f["final"] is True and f["complete"] is True and f["approved"] is True)
    require(f["origin"] == "official" and f["revision"] == f["grade_revision"])
    for key in ("provider", "revision", "game_id", "player_id"):
        token(f[key])
    match = one(g for g in f["schedule"] if (g["sport"], g["day"], g["game"]) == (sport, day, game))
    require(match["id"] == f["game_id"] and one(g for g in f["schedule"] if g["id"] == match["id"]) == match)
    away, home = game.split("@")
    require(away != home and token(away) and token(home))
    p = one(db.execute("""SELECT * FROM parlays WHERE id=? AND sport=? AND grade=?
        AND source IN ('game_two','game_three') AND parlay_type='same_game'
        AND qualified=1 AND at_start=1 AND status IN ('won','lost') AND settled_ts IS NOT NULL
        AND stake_units=0 AND notional_units=1 AND quoted_dec IS NULL""",
                       (f["ticket"], sport, game)))
    require(p["settled_ts"] == f["settled_ts"] and p["settled_ts"])
    legs = list(db.execute("SELECT * FROM parlay_legs WHERE parlay_id=?", (p["id"],)))
    require(len(legs) == p["n_legs"] == (2 if p["source"] == "game_two" else 3))
    for leg in legs:
        require(leg["team"] in (away, home) and leg["status"] in ("won", "lost"))
        require(leg["actual"] is not None and math.isfinite(leg["actual"]))
        row = one(db.execute("""SELECT game_day FROM bets WHERE category='parlay_leg'
            AND sport=? AND date=? AND player=? AND market=?""",
                             (sport, p["date"], leg["player"], leg["market"])))
        require(row["game_day"] == day)
    wins = sum(l["status"] == "won" for l in legs)
    losses = len(legs) - wins
    require((wins, losses, 0) == (p["legs_won"], p["legs_lost"], p["legs_void"]))
    require(p["status"] == ("lost" if losses else "won"))
    price = p["assumed_dec"]
    require(math.isfinite(price) and price > 1 and p["pnl_units"] == (-1 if losses else round(price - 1, 4)))
    leg = one(l for l in legs if l["leg_no"] == f["leg"])
    require(one(l for l in legs if l["player"] == leg["player"] and l["market"] == market) == leg)
    require(leg["market"] == market and leg["side"] == "OVER" and leg["status"] == "won")
    player = one(x for x in f["roster"] if x["name"] == leg["player"] and x["team"] == leg["team"])
    require(player["id"] == f["player_id"] and one(x for x in f["roster"] if x["id"] == player["id"]) == player)
    line = leg["line"]
    require(line >= 0 and float(2 * line).is_integer())
    threshold = math.floor(line) + 1
    labels = {f"over {line:.1f}"}
    if line % 1:
        labels.add(f"{threshold}+")
    require(f["label"] in labels)
    require(type(f["box_total"]) is int and isinstance(f["events"], list))
    # Final provider snapshot, one row per distinct potential credit, including reversals.
    credits, seen = [], set()
    for seq, e in enumerate(f["events"], 1):
        require(e["seq"] == seq and token(e["id"]) not in seen)
        seen.add(e["id"])
        require(all(e[k] == f[k] for k in ("game_id", "player_id", "market", "revision")))
        require(e["decision"] in ("confirmed", "overturned"))
        if e["decision"] == "confirmed":
            credits.append(e)
    require(len(credits) == leg["actual"] == f["box_total"] and len(credits) >= threshold)
    event = credits[threshold - 1]
    token(event["period"])
    require(re.fullmatch(r"\d{1,2}:[0-5]\d", event["clock"]) if sport != "mlb"
            else event["clock"] == "untimed")
    clip = cleared(rights, f, event, now)
    result = {k: f[k] for k in ("environment", "sport", "day", "game", "game_id", "provider",
                                 "revision", "ticket", "leg", "market", "player_id", "settled_ts")}
    reason = f"{player['name']} reached {threshold} {LABEL[market]} (over {line:g})."
    return dict(result, brand="Qellys Book", platform="instagram", publish=False,
                topic=f"{sport}/{f['game_id']}/{event['id']}", event_id=event["id"],
                period=event["period"], clock=event["clock"], reason=reason, leg_grade="won",
                ticket_grade=p["status"], wins=int(not losses), losses=int(bool(losses)),
                take_decimal=price, net_units=p["pnl_units"], notional_units=1,
                clip=clip, footage="review_only" if clip else "blocked",
                frames=[f"Qellys Book · {sport.upper()} · {game}", reason,
                        f"Game Report Parlay {p['status']} · {p['pnl_units']:+g} tracked units · 21+ · Bet responsibly"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feed", type=Path)
    parser.add_argument("--rights", type=Path)
    parser.add_argument("--fixture-db", type=Path)
    parser.add_argument("--queue", type=Path, required=True)
    args = parser.parse_args()
    mode = "fixture" if args.fixture_db else "production"
    path = args.fixture_db or ROOT / "data/ledger.db"
    raw = args.feed.read_bytes()
    license_bytes = args.rights.read_bytes() if args.rights else b""
    if mode == "production":
        # Provisioned separately by the trusted operator, never by a feed.
        registry = json.loads((Path("/etc/qellys/reel_approvals.json")).read_text(encoding="utf8"))
        require(isinstance(registry["official_final_feeds"], list))
        require(hashlib.sha256(raw).hexdigest() in registry["official_final_feeds"])
        if args.rights:
            require(isinstance(registry["licenses"], list))
            require(hashlib.sha256(license_bytes).hexdigest() in registry["licenses"])
    f = json.loads(raw)
    require(f["environment"] == mode)
    rights = json.loads(license_bytes) if args.rights else None
    require(not args.rights or isinstance(rights, dict))
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        draft = resolve(db, f, rights, dt.datetime.now(dt.timezone.utc))
        if mode == "fixture":
            draft["generated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    # Store drafts and deduplicate atomically. Never open a supplied ledger as a queue.
    queue = args.queue / (mode + "-reels.sqlite")
    require(not queue.is_symlink() and (not queue.exists() or not queue.samefile(path)))
    payload = json.dumps(draft, ensure_ascii=False)
    with closing(sqlite3.connect(queue)) as out, out:
        out.execute("""CREATE TABLE IF NOT EXISTS drafts (
            sport TEXT, day TEXT, topic TEXT UNIQUE, manifest TEXT, PRIMARY KEY(sport,day))""")
        out.execute("INSERT INTO drafts VALUES(?,?,?,?)", (f["sport"], f["day"], draft["topic"], payload))
    print(payload)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError, AttributeError, OSError, sqlite3.Error, OverflowError):
        sys.exit("Blocked: invalid evidence, duplicate draft, or unavailable storage.")
