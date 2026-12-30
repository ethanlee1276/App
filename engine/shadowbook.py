"""The audit's shadow book: two logs that run beside the products and change nothing they show (the December audit's
brief, docs/QELLYS_FULL_AUDIT_PROMPT.md section 1.2; both rules were written down in docs/AUDIT_2026-12_PLAN.md,
"Shadow logs, pre-registered", before either log wrote a row).

ITS OWN FILE, NOT THE JOURNAL. ``shadow.db`` beside the journal (``ledger.DEFAULT_DB``'s folder, so a test that moves
the journal moves this too), holding the journal's own ``bets`` table (`ledger.connect`), so the journal's settle pass
grades it unchanged and nothing the site shows, stakes or fits can read it. That last part is the reason for the file:
the calibration fit (engine/journalfit) and the conformal intervals (engine/conformal) read every settled row of the
journal whatever its category, and a few hundred rows a night that the board turned down would have moved both.

* THE GAP LOG (category ``gap``; the brief's 4.6 gap test and 4.7's unmeasured markets, read going forward). Every
  player prop a build offered the Most Likely board (its ``recommendations``) at a FanDuel or DraftKings price, whose
  side we give at least GAP_MIN_OURS and whose gap to the market's fair chance for that side is within GAP_MAX, once
  per prop and day, at its first sighting before its game. A row keeps our chance (``hit_prob``: the number
  `likely.from_prop` starts from), the gap (``edge``: our chance less the fair), its bucket (``grade``), the market's
  measured ranking AUC then (``confidence``) and what the board did with the prop (``evidence``: SHOWN, PASSED or
  UNRANKED). The fair is the field's de-vigged over (``fair_consensus``), as every journal row keeps it; where the
  card had no field, the bet book's own de-vigged chance stands in, stored the same way and said in ``evidence``.
* THE LIKELY PICK OF THE DAY (category ``potd_likely``; the brief's section 6). Each league's first row on the one
  board (engine/likelyboard, in the board's own order: tier, then the matchup's strength, then our chance — so the
  pick with the most checks agreeing comes first) priced POTD_MIN_ODDS..POTD_MAX_ODDS at FanDuel or DraftKings,
  before its game, for a game on the day it is chosen, on a day the league names a pick (`potd.off_day`). One a
  league a day: the first build that finds one names the day's, as the Pick of the Day's own journal lock does. It is
  written by the Most Likely journal's own writer (`ledger.log_most_likely`), so its shapes grade like that book's,
  at STAKE_UNITS (the Pick of the Day's unit).

Graded by `ledger.settle_from_history` on this file, at most every SETTLE_EVERY_S (`settle_due`, its own chore
beside the journal's settle pass in `launch._run_autosettle`). Read with `homecheck.py shadow` (`report`), beside a backtest of the Likely Pick of the Day
on the journal's own Most Likely history (`backtest`). QB_SHADOW_BOOK=off writes nothing; no reader sees a difference
either way.
"""
from __future__ import annotations

import datetime as _dt
import os
from pathlib import Path

SWITCH = "QB_SHADOW_BOOK"
PATH_ENV = "QB_SHADOW_DB"
FILE_NAME = "shadow.db"

GAP_CATEGORY = "gap"
POTD_CATEGORY = "potd_likely"
#: S4, the alt rung (H17, method 7; docs/AUDIT_2026-12_PLAN.md "Shadow logs, pre-registered").
ALT_CATEGORY = "altrung"
#: S5, the count shape (H3; docs/AUDIT_2026-12_PLAN.md "Shadow logs, pre-registered", 9 December 2026): the NFL's
#: tackles plus assists (held in ten seasons) and receptions (nine of ten) priced on a negative binomial of the board's
#: own mean and width beside the normal the board prices them on.
SHAPE_CATEGORY = "shape"
SHAPE_MARKETS = ("tackles_ast", "receptions")
SHAPE_SPORTS = ("nfl",)
#: The S5 test's sample: settled tackles plus assists rows.
SHAPE_READ_AT = 1000
#: S6, the reads (docs/SIMS_REPORTS_AUDIT_2026-12.md fix #2; H6 as the brief wrote it; registered 9 December 2026):
#: each Most Likely pick's independent reads at pick time, so the confluence count can be read forward with more than
#: the three reads the journal keeps. A read is +1 where it leans to the pick's side, -1 against, 0 even.
READS_CATEGORY = "reads"
#: AN EASIER NUMBER ON A BACK'S CARRIES (29 December 2026): the ladder is bought to be read, not picked from
#: (sources.oddsapi.WATCHED_LADDERS). Each back's over at the number the safer version of a parlay would take, once a
#: week at its first sighting, with the chance that version says. No pick reads it. The replay of such steps on every
#: market of ours landed 82.1 in 100 where the prices said 84.5 (engine/saferlines); carries alone were never read.
CARRY_CATEGORY = "carryrung"
CARRY_MARKET = "rush_att"
#: What it is read at: a season's backs give about 30 a week, and 300 puts two points either side on an 80% leg.
CARRY_READ_AT = 300
#: A defence allowing this much more (or less) per game than the league leans the matchup read.
MATCHUP_LEAN = 0.03
#: A script's tilt on the projection this far from even leans the script read (engine/gamescript.for_prop).
SCRIPT_LEAN = 0.005
#: The price's own chance this far past even leans the market read.
MARKET_LEAN = 0.02
#: The S6 test's sample: settled rows, every league pooled.
READS_AT = 2000
POTD_GRADE = "Likely POTD"

#: The gap test's four buckets (the brief's 4.6), our chance less the market's fair, in points of chance. A row past
#: either end is out of the test and out of the log.
GAP_BUCKETS = ((-0.10, -0.05, "-10 to -5"), (-0.05, 0.0, "-5 to 0"), (0.0, 0.05, "0 to +5"), (0.05, 0.10, "+5 to +10"))
GAP_MAX = 0.10
#: The Most Likely board's question is the side we think likelier; its own floor is likely.MIN_PROB (0.55), so this
#: keeps the five points under it, where a bar's selection would show.
GAP_MIN_OURS = 0.50
SHOWN, PASSED, UNRANKED = "shown", "passed over", "unranked"
BOOK_FAIR = "fair=book"

#: The Likely Pick of the Day's starting band (the brief's section 6: "start the band at -200 to +120").
POTD_MIN_ODDS = -200
POTD_MAX_ODDS = 120
STAKE_UNITS = 1.0

SETTLE_EVERY_S = 3 * 3600
#: The shadow file's own config key for its last grade.
STATE_KEY = "shadow_settled_at"


def on() -> bool:
    return os.environ.get(SWITCH, "").strip().lower() not in ("off", "0", "false", "no")


def path() -> Path:
    got = os.environ.get(PATH_ENV, "").strip()
    if got:
        return Path(got)
    from . import ledger
    return Path(ledger.DEFAULT_DB).parent / FILE_NAME


def connect(where=None):
    from . import ledger
    return ledger.connect(where or path())


def real_journal() -> bool:
    """Is `ledger.connect` the journal's own? A test that hands a build a stand-in journal (a patched
    `ledger.connect` returning its own connection) gets no shadow book: writing beside a stand-in would land in the
    checkout's data folder, or into the stand-in itself, and closing it would close the test's journal."""
    from . import ledger
    return getattr(ledger.connect, "__module__", None) == ledger.__name__


def _clock(now=None) -> _dt.datetime:
    """``now`` as the journal's helpers read a clock: naive UTC (`losspatterns.minutes_until`); the wall clock when
    not given."""
    if now is None:
        return _dt.datetime.now(_dt.timezone.utc).replace(tzinfo=None)
    if now.tzinfo is not None:
        return now.astimezone(_dt.timezone.utc).replace(tzinfo=None)
    return now


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def bucket(gap) -> str | None:
    """The gap test's bucket for ``gap`` (a fraction), or None past GAP_MAX either way."""
    g = _num(gap)
    if g is None:
        return None
    g = round(g, 6)
    for lo, hi, label in GAP_BUCKETS:
        if lo <= g < hi or (hi == GAP_MAX and g == hi):
            return label
    return None


def ours(row: dict):
    """Our chance of the row's side, as `likely.from_prop` reads it: the model's own read (``raw_prob``) on a card
    priced off a sharp book, whose ``hit_prob`` is that book's fair; else ``hit_prob``."""
    if row.get("sharp_anchored") and row.get("raw_prob") is not None:
        return _num(row.get("raw_prob"))
    return _num(row.get("hit_prob"))


def fair_over(row: dict):
    """``(the market's fair chance of the OVER, from the field)``: the row's ``fair_consensus`` (the field's de-vigged
    over), else the bet book's de-vigged chance of the row's side turned to the over's, on a card not priced off a sharp
    book (whose ``fair_prob`` is the soft price's raw implied). ``(None, False)`` when neither is there; the flag says
    the book's stood in."""
    fc = _num(row.get("fair_consensus"))
    if fc is not None and 0.0 < fc < 1.0:
        return fc, False
    if row.get("sharp_anchored"):
        return None, False
    fp = _num(row.get("fair_prob"))
    if fp is None or not 0.0 < fp < 1.0:
        return None, False
    return (1.0 - fp if str(row.get("side") or "").upper() == "UNDER" else fp), True


def _is_main(book) -> bool:
    from .odds import takes_main
    b = str(book or "").strip().lower()
    return bool(b) and b != "proxy" and takes_main(book)


def _shown_keys(result: dict) -> set:
    keys = set()
    for r in list(result.get("most_likely") or []) + list((result.get("likely_board") or {}).get("rows") or []):
        if isinstance(r, dict) and r.get("player"):
            keys.add((str(r["player"]), str(r.get("market") or "")))
    return keys


def gap_rows(result: dict, sport: str, now=None) -> list:
    """The gap log's rows from one build: ``[{"row", "ours", "fair_over", "book_fair", "gap", "bucket", "auc",
    "status"}]`` — see the module's docstring for which props count."""
    from . import ledger, likely
    now = _clock(now)
    shown = _shown_keys(result)
    kick = ledger._kickoff_map(result)
    aucs: dict = {}
    out = []
    # THE MARKETS ON TRIAL (engine/livebar.TRIAL, 14 December 2026) come in beside the board's rows (``trial_rows``):
    # the build keeps them off the board, and this log is their test's one instrument.
    for r in list(result.get("recommendations") or []) + list(result.get("trial_rows") or []):
        if not isinstance(r, dict) or not r.get("player"):
            continue
        market = str(r.get("market") or "")
        if not market or market in ledger.GAME_MARKETS or market in ledger.LONGSHOT_MARKETS:
            continue
        side = str(r.get("side") or "").upper()
        if side not in ("OVER", "UNDER") or r.get("has_market") is False or not _is_main(r.get("book")):
            continue
        try:
            odds = int(r.get("odds"))
            float(r.get("line"))
        except (TypeError, ValueError):
            continue
        if abs(odds) < 100:
            continue
        p = ours(r)
        fo, book_fair = fair_over(r)
        if p is None or fo is None or p < GAP_MIN_OURS:
            continue
        gap = p - (1.0 - fo if side == "UNDER" else fo)
        label = bucket(gap)
        if label is None or ledger.in_play_reason(r, kick, now=now, strict=True):
            continue
        if market not in aucs:
            aucs[market] = likely.rank_auc(sport, market)
        auc = aucs[market]
        # the board's own rank bar (likely.rankable: measured at the bar, or admitted by H24's forward record; and since
        # 14 December one side alone, likely.side_ranks, where H24's sided test has admitted it)
        status = (SHOWN if (str(r["player"]), market) in shown
                  else PASSED if likely.side_ranks(market, sport, side) else UNRANKED)
        out.append({"row": r, "ours": p, "fair_over": fo, "book_fair": book_fair, "gap": gap, "bucket": label,
                    "auc": auc, "status": status})
    return out


def log_gaps(sconn, result: dict, sport: str, now=None) -> int:
    """Write one build's gap rows to the shadow book, each prop once a day (its first sighting). Returns rows written."""
    from . import ledger
    now = _clock(now)
    date = str(result.get("date") or "")
    kick = ledger._kickoff_map(result)
    stamp = _clock().isoformat(timespec="seconds")
    n = 0
    for g in gap_rows(result, sport, now=now):
        r = g["row"]
        market = str(r["market"])
        row_date = date if sport == "nfl" else (str(r.get("game_date") or "").strip() or date)
        if sconn.execute("SELECT 1 FROM bets WHERE sport=? AND date=? AND player=? AND market=? AND category=? "
                         "LIMIT 1", (sport, row_date, r["player"], market, GAP_CATEGORY)).fetchone():
            continue
        cur = sconn.execute(
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, side, line, book, odds, "
            "projection, hit_prob, edge, confidence, grade, stake_units, stake_dollars, lead_min, status, category, "
            "evidence, raw_prob, fair_consensus, consensus_books) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', ?, ?, ?, ?, ?)",
            (ledger.game_day_for(r, date), stamp, sport, row_date, r["player"], market,
             str(r.get("side")).upper(), float(r["line"]), r.get("book", ""), int(r["odds"]), r.get("projection"),
             round(g["ours"], 4), round(g["gap"], 4), None if g["auc"] is None else round(float(g["auc"]), 4),
             g["bucket"], STAKE_UNITS, 0.0, ledger._lead_min(r, kick, now=now), GAP_CATEGORY,
             g["status"] + (f"; {BOOK_FAIR}" if g["book_fair"] else ""), _num(r.get("hit_prob")),
             round(g["fair_over"], 4), r.get("consensus_books") or 0))
        ledger._stamp_team(sconn, cur, r)
        n += cur.rowcount
    sconn.commit()
    return n


def alt_rows(result: dict, sport: str, now=None) -> list:
    """S4's rows from one build: for each prop pick on the Most Likely board with bigger lines (likely.bigger_lines:
    the rungs further out on its side at a main book, each priced by our curve, each with the rung's own de-vigged
    chance, ``fair``), the one rung where our chance stands furthest above the rung's own, when that is above zero,
    before its game: ``[{"row", "rung", "gap"}]``."""
    from . import ledger
    now = _clock(now)
    kick = ledger._kickoff_map(result)
    seen, out = set(), []
    rows = list(result.get("most_likely") or []) + list((result.get("likely_board") or {}).get("rows") or [])
    for r in rows:
        if not isinstance(r, dict) or not r.get("player"):
            continue
        side = str(r.get("side") or "").upper()
        key = (str(r["player"]), str(r.get("market") or ""), side)
        if key in seen or side not in ("OVER", "UNDER"):
            continue
        best = None
        for b in r.get("bigger_lines") or []:
            if not isinstance(b, dict) or not _is_main(b.get("book")):
                continue
            p, f, line = _num(b.get("prob")), _num(b.get("fair")), _num(b.get("line"))
            try:
                odds = int(b.get("odds"))
            except (TypeError, ValueError):
                continue
            if p is None or f is None or line is None or abs(odds) < 100:
                continue
            if p - f > 0 and (best is None or p - f > best[0]):
                best = (p - f, b)
        if best is None or ledger.in_play_reason(r, kick, now=now, strict=True):
            continue
        seen.add(key)
        out.append({"row": r, "rung": best[1], "gap": best[0]})
    return out


def log_alts(sconn, result: dict, sport: str, now=None) -> int:
    """Write one build's S4 rungs, each prop once a day (its first sighting). Returns rows written."""
    from . import ledger
    now = _clock(now)
    date = str(result.get("date") or "")
    kick = ledger._kickoff_map(result)
    stamp = _clock().isoformat(timespec="seconds")
    n = 0
    for a in alt_rows(result, sport, now=now):
        r, b = a["row"], a["rung"]
        market, side = str(r["market"]), str(r.get("side")).upper()
        row_date = date if sport == "nfl" else (str(r.get("game_date") or "").strip() or date)
        if sconn.execute("SELECT 1 FROM bets WHERE sport=? AND date=? AND player=? AND market=? AND category=? "
                         "LIMIT 1", (sport, row_date, r["player"], market, ALT_CATEGORY)).fetchone():
            continue
        fair = float(b["fair"])
        cur = sconn.execute(
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, side, line, book, odds, "
            "projection, hit_prob, edge, grade, stake_units, stake_dollars, lead_min, status, category, evidence, "
            "fair_consensus) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', ?, ?, ?)",
            (ledger.game_day_for(r, date), stamp, sport, row_date, r["player"], market, side, float(b["line"]),
             b.get("book", ""), int(b["odds"]), r.get("projection"), round(float(b["prob"]), 4), round(a["gap"], 4),
             "alt rung", STAKE_UNITS, 0.0, ledger._lead_min(r, kick, now=now), ALT_CATEGORY,
             f"pick {r.get('line')} at {r.get('odds')}", round(1.0 - fair if side == "UNDER" else fair, 4)))
        ledger._stamp_team(sconn, cur, r)
        n += cur.rowcount
    sconn.commit()
    return n


def _old_price(r: dict, now) -> bool:
    """Is the price a reader can take on this row past the freshness bar (likelypotd.FRESH_PRICE_ONLY)? A pick already
    up is asked about today's price at its number (likely's ``now_priced_at``), not the one it went up at."""
    from . import potd
    from .sources import oddsapi
    at = r.get("now_priced_at") if r.get("locked") else None
    if at is None:
        return not r.get("locked") and potd._price_is_stale(r)
    try:
        pulled = _dt.datetime.fromisoformat(str(at).replace("Z", "+00:00"))
    except ValueError:
        return False
    if pulled.tzinfo:
        pulled = pulled.astimezone(_dt.timezone.utc).replace(tzinfo=None)
    return not oddsapi.price_is_current((now - pulled).total_seconds(), oddsapi._max_prop_price_age())


def likely_pick(result: dict, sport: str, now=None) -> tuple:
    """``(row, "")`` — the Likely Pick of the Day on this build's one board — or ``(None, why there is none)``."""
    from . import ledger, likelypotd, potd
    now = _clock(now)
    today = potd.slate_day(now)
    if potd.off_day(sport, today):
        return None, "not a day this league names a pick"
    rows = [r for r in (result.get("likely_board") or {}).get("rows") or [] if isinstance(r, dict)]
    if not rows:
        return None, "the one board is empty"
    from . import stakes
    kick, final = ledger._kickoff_map(result), stakes.of_board(result) if sport == "nfl" else {}
    fresh_only, old = likelypotd.fresh_price_only(), 0
    for r in rows:
        if final and stakes.no_over(final, r):                 # posted before his team was in: it stays up, and is not today's
            continue
        try:
            odds = int(r.get("odds"))
        except (TypeError, ValueError):
            continue
        if not POTD_MIN_ODDS <= odds <= POTD_MAX_ODDS or abs(odds) < 100 or not _is_main(r.get("book")):
            continue
        if r.get("reserve") or r.get("tier") not in ("top", "strong", "look") or r.get("model_prob") is None:
            continue
        day = potd._row_day(r)
        if len(day) == 10 and day[4] == "-" and day != today:
            continue
        if potd._started(r, now) or ledger.in_play_reason(r, kick, now=now, strict=True):
            continue
        if fresh_only and _old_price(r, now):
            old += 1
            continue
        return r, ""
    if old:
        return None, "our newest prices are more than six hours old, and the pick goes up when fresh ones come in"
    return None, f"nothing on the one board at {POTD_MIN_ODDS}..+{POTD_MAX_ODDS} at FanDuel or DraftKings"


def log_likely_pick(sconn, result: dict, sport: str, now=None) -> int:
    """Write the day's Likely Pick of the Day if this league has none yet today. Returns rows written (0 or 1)."""
    from . import ledger, potd
    now = _clock(now)
    pick, _why = likely_pick(result, sport, now)
    if pick is None:
        return 0
    today = potd.slate_day(now)
    if sconn.execute("SELECT 1 FROM bets WHERE category=? AND sport=? AND game_day=? LIMIT 1",
                     (POTD_CATEGORY, sport, today)).fetchone():
        return 0
    row = dict(pick)
    row.setdefault("game_date", today)
    return ledger.log_most_likely(
        sconn, {"sport": sport, "date": result.get("date") or "", "games": result.get("games") or [],
                "most_likely": [row]},
        flat_stake=STAKE_UNITS, depth=None, category=POTD_CATEGORY, grade_label=POTD_GRADE, clock=now) or 0


def shape_rows(result: dict, sport: str, now=None) -> list:
    """S5's rows from one build: every prop the board priced (its ``recommendations``) in SHAPE_MARKETS with a
    projection, a width and a half-point line, before its game: ``[{"row", "normal", "count"}]``, each chance the raw
    one (before the board's calibration) for the row's own side, the count's a negative binomial of the same mean and
    width (engine/shapeheld)."""
    if sport not in SHAPE_SPORTS:
        return []
    from . import ledger
    from .shapeheld import p_over_count, p_over_normal
    now = _clock(now)
    kick = ledger._kickoff_map(result)
    out, seen = [], set()
    for r in result.get("recommendations") or []:
        if not isinstance(r, dict) or r.get("market") not in SHAPE_MARKETS or not r.get("player"):
            continue
        side = str(r.get("side") or "").upper()
        mu, sd, line = _num(r.get("projection")), _num(r.get("proj_std")), _num(r.get("line"))
        if side not in ("OVER", "UNDER") or not mu or not sd or line is None or line != int(line) + 0.5:
            continue
        key = (str(r["player"]), str(r["market"]))
        if key in seen or ledger.in_play_reason(r, kick, now=now, strict=True):
            continue
        seen.add(key)
        n_over, c_over = p_over_normal(line, mu, sd * sd), p_over_count(line, mu, sd * sd)
        out.append({"row": r, "normal": n_over if side == "OVER" else 1.0 - n_over,
                    "count": c_over if side == "OVER" else 1.0 - c_over})
    return out


def log_shapes(sconn, result: dict, sport: str, now=None) -> int:
    """Write one build's S5 rows, each prop once a day (its first sighting): ``hit_prob`` the board's own chance,
    ``edge`` the normal's raw chance, ``confidence`` the count's, for the row's side. Returns rows written."""
    from . import ledger
    now = _clock(now)
    date = str(result.get("date") or "")
    kick = ledger._kickoff_map(result)
    stamp = _clock().isoformat(timespec="seconds")
    n = 0
    for x in shape_rows(result, sport, now=now):
        r = x["row"]
        if sconn.execute("SELECT 1 FROM bets WHERE sport=? AND date=? AND player=? AND market=? AND category=? "
                         "LIMIT 1", (sport, date, r["player"], r["market"], SHAPE_CATEGORY)).fetchone():
            continue
        try:
            odds = int(r.get("odds"))
        except (TypeError, ValueError):
            odds = 0
        cur = sconn.execute(
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, side, line, book, odds, "
            "projection, hit_prob, edge, confidence, grade, stake_units, stake_dollars, lead_min, status, category, "
            "evidence) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', ?, ?)",
            (ledger.game_day_for(r, date), stamp, sport, date, r["player"], r["market"], str(r["side"]).upper(),
             float(r["line"]), r.get("book", ""), odds, r.get("projection"), _num(r.get("hit_prob")),
             round(x["normal"], 4), round(x["count"], 4), "count shape", STAKE_UNITS, 0.0,
             ledger._lead_min(r, kick, now=now), SHAPE_CATEGORY, f"sd {r.get('proj_std')}"))
        ledger._stamp_team(sconn, cur, r)
        n += cur.rowcount
    sconn.commit()
    return n


def reads_of(row: dict) -> dict:
    """A Most Likely row's reads for its own side: ``{"proj", "market", "matchup", "script"}``, each +1 toward the
    side, -1 against, 0 even; a read the row does not carry is left out. The projection against the line; the price's
    own chance for the side (``implied_prob``); what the defence allows per game against the league (``matchup_card``);
    the game script's tilt on this market's projection (``game_script.tilt``)."""
    side = str(row.get("side") or "").upper()
    if side not in ("OVER", "UNDER"):
        return {}
    sign = 1 if side == "OVER" else -1

    def lean(x, even, band):
        return 0 if abs(x - even) < band else (1 if (x - even) * sign > 0 else -1)

    out = {}
    proj, line = _num(row.get("projection")), _num(row.get("line"))
    if proj is not None and line is not None:
        out["proj"] = lean(proj, line, 1e-9)
    imp = _num(row.get("implied_prob"))
    if imp is not None and 0.0 < imp < 1.0:
        out["market"] = 0 if abs(imp - 0.5) < MARKET_LEAN else (1 if imp > 0.5 else -1)
    card = row.get("matchup_card") if isinstance(row.get("matchup_card"), dict) else {}
    pg, lg = _num(card.get("per_game")), _num(card.get("league"))
    if pg is not None and lg:
        out["matchup"] = lean(pg / lg, 1.0, MATCHUP_LEAN)
    gs = row.get("game_script") if isinstance(row.get("game_script"), dict) else {}
    tilt = _num(gs.get("tilt"))
    if tilt is not None:
        out["script"] = lean(tilt, 1.0, SCRIPT_LEAN)
    return out


def log_reads(sconn, result: dict, sport: str, now=None) -> int:
    """Write one build's S6 rows: each Most Likely pick (the list and the one board), once a prop a day at its first
    sighting, before its game: ``hit_prob`` our chance (``model_prob``), ``confidence`` the price's own chance for the
    side, ``edge`` how many reads lean its way, ``evidence`` every read. Returns rows written."""
    import json as _json
    from . import ledger
    now = _clock(now)
    date = str(result.get("date") or "")
    kick = ledger._kickoff_map(result)
    stamp = _clock().isoformat(timespec="seconds")
    n, seen = 0, set()
    rows = list(result.get("most_likely") or []) + list((result.get("likely_board") or {}).get("rows") or [])
    for r in rows:
        if not isinstance(r, dict) or not r.get("player") or r.get("kind") == "game":
            continue
        side = str(r.get("side") or "").upper()
        key = (str(r["player"]), str(r.get("market") or ""), side)
        if key in seen or side not in ("OVER", "UNDER") or ledger.in_play_reason(r, kick, now=now, strict=True):
            continue
        seen.add(key)
        reads = reads_of(r)
        row_date = date if sport == "nfl" else (str(r.get("game_date") or "").strip() or date)
        if not reads or sconn.execute("SELECT 1 FROM bets WHERE sport=? AND date=? AND player=? AND market=? AND "
                                      "category=? LIMIT 1", (sport, row_date, r["player"], r.get("market"),
                                                              READS_CATEGORY)).fetchone():
            continue
        try:
            odds = int(r.get("odds"))
        except (TypeError, ValueError):
            odds = 0
        cur = sconn.execute(
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, side, line, book, odds, "
            "projection, hit_prob, edge, confidence, grade, stake_units, stake_dollars, lead_min, status, category, "
            "evidence) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'open', ?, ?)",
            (ledger.game_day_for(r, date), stamp, sport, row_date, r["player"], r.get("market"), side,
             _num(r.get("line")), r.get("book", ""), odds, r.get("projection"),
             _num(r.get("model_prob") if r.get("model_prob") is not None else r.get("hit_prob")),
             sum(1 for v in reads.values() if v > 0), _num(r.get("implied_prob")), "reads", STAKE_UNITS, 0.0,
             ledger._lead_min(r, kick, now=now), READS_CATEGORY, _json.dumps(reads, sort_keys=True)))
        ledger._stamp_team(sconn, cur, r)
        n += cur.rowcount
    sconn.commit()
    return n


def carry_rows(result: dict, sport: str, now=None) -> list:
    """Each back's over at the easier number a safer parlay would take (engine/saferlines), before his game:
    ``[{"row", "book", "line", "odds", "p"}]``, at the main book that pays most for it."""
    from . import ledger, saferlines
    from .parlays import book_key
    now = _clock(now)
    kick = ledger._kickoff_map(result)
    best: dict = {}
    for r in result.get("recommendations") or []:
        if (not isinstance(r, dict) or r.get("market") != CARRY_MARKET or not r.get("alt_lines") or not r.get("player")
                or ledger.in_play_reason(r, kick, now=now, strict=True)):
            continue
        p = ours(r)
        quotes = [(float(q["line"]), str(q.get("book") or ""), int(q["over_odds"]))
                  for q in (r.get("all_lines") or []) + r["alt_lines"]
                  if isinstance(q, dict) and _num(q.get("line")) is not None and abs(_num(q.get("over_odds")) or 0) >= 100
                  and _is_main(q.get("book"))]
        if p is None or not quotes:
            continue
        over = str(r.get("side") or "").upper() == "OVER"
        leg = {"line": r.get("line"), "side": "OVER", "p": p if over else 1.0 - p, "odds": r.get("odds") if over else None}
        for name in sorted({q[1] for q in quotes}):
            got = saferlines._easier(leg, book_key(name), quotes)
            if got and (r["player"] not in best or got["odds"] > best[r["player"]]["odds"]):
                best[r["player"]] = {"row": r, "book": name, "line": got["line"], "odds": got["odds"], "p": got["p"]}
    return list(best.values())


def log_carries(sconn, result: dict, sport: str, now=None) -> int:
    """Write one build's easier carries, each back once a slate (his first sighting). Returns rows written."""
    from . import ledger
    now = _clock(now)
    date = str(result.get("date") or "")
    kick = ledger._kickoff_map(result)
    stamp = _clock().isoformat(timespec="seconds")
    n = 0
    for c in carry_rows(result, sport, now=now) if sport == "nfl" else ():
        r = c["row"]
        if sconn.execute("SELECT 1 FROM bets WHERE sport=? AND date=? AND player=? AND category=? LIMIT 1",
                         (sport, date, r["player"], CARRY_CATEGORY)).fetchone():
            continue
        cur = sconn.execute(
            "INSERT OR IGNORE INTO bets (game_day, ts, sport, date, player, market, side, line, book, odds, "
            "projection, hit_prob, grade, stake_units, stake_dollars, lead_min, status, category, evidence) "
            "VALUES (?,?,?,?,?,?,'OVER',?,?,?,?,?,?,?,?,?, 'open', ?, ?)",
            (ledger.game_day_for(r, date), stamp, sport, date, r["player"], CARRY_MARKET, float(c["line"]), c["book"],
             int(c["odds"]), r.get("projection"), c["p"], "easier carries", STAKE_UNITS, 0.0,
             ledger._lead_min(r, kick, now=now), CARRY_CATEGORY, f"main line {r.get('line')}"))
        ledger._stamp_team(sconn, cur, r)
        n += cur.rowcount
    sconn.commit()
    return n


def journal(result: dict, sport: str, date: str = "", now=None) -> dict:
    """Both logs for one build, in their own file. Never raises: a shadow log must not cost a board its journal.
    ``date`` is the slate's label, as the build journals it (the payload's own when not given).
    ``{"gap": n, "potd": n}``, or ``{"off": True}``, or ``{"error": "..."}``."""
    if not on():
        return {"off": True}
    if not real_journal():
        return {"off": True, "why": "the journal is a stand-in"}
    try:
        if date:
            result = dict(result, date=date)
        sconn = connect()
        try:
            got = {"gap": log_gaps(sconn, result, sport, now=now),
                   "potd": log_likely_pick(sconn, result, sport, now=now),
                   "alt": log_alts(sconn, result, sport, now=now),
                   "shape": log_shapes(sconn, result, sport, now=now),
                   "reads": log_reads(sconn, result, sport, now=now),
                   **({"carries": log_carries(sconn, result, sport, now=now)} if sport == "nfl" else {})}
        finally:
            sconn.close()
        return got
    except Exception as exc:                                  # noqa: BLE001
        return {"error": f"{type(exc).__name__}: {exc}"[:200]}


def say(got: dict) -> str:
    """One line for a build's log, or "" when there is nothing to say."""
    if got.get("error"):
        return f"⚠️  shadow book skipped: {got['error']}"
    if any(got.get(k) for k in ("gap", "potd", "alt", "shape", "reads", "carries")):
        return (f"Shadow book: {got.get('gap', 0)} gap row(s)"
                + (f", {got['alt']} alt rung(s)" if got.get("alt") else "")
                + (f", {got['shape']} count-shape row(s)" if got.get("shape") else "")
                + (f", {got['reads']} pick(s) with their reads" if got.get("reads") else "")
                + (f", {got['carries']} easier carries" if got.get("carries") else "")
                + (", the Likely Pick of the Day" if got.get("potd") else "") + " on paper (engine/shadowbook).")
    return ""


def settle_due(now: float | None = None, force: bool = False, hconn=None):
    """Grade the shadow book's open rows with the journal's own settle pass, at most every SETTLE_EVERY_S (the last
    run is kept in the shadow file's own config). Rows graded, or None when not due, switched off, never written, or
    the journal is a stand-in. Its own chore beside the journal's settle pass (launch._run_autosettle), never inside
    it, so the journal's pass and its timings are exactly what they were."""
    if not on() or not real_journal():
        return None
    where = path()
    if not where.exists():
        return None
    import time
    from . import ledger
    t = time.time() if now is None else float(now)
    sconn = connect(where)
    try:
        last = _num(ledger.get_cfg(sconn, STATE_KEY))
        if not force and last is not None and t - last < SETTLE_EVERY_S:
            return None
        # Stamped before the pass, so one that fails waits its turn rather than retrying every cycle.
        ledger.set_cfg(sconn, STATE_KEY, t)
        own_h = hconn is None
        if own_h:
            from . import db
            hconn = db.connect()
        try:
            with ledger.name_index():
                graded = ledger.settle_from_history(sconn, hconn)
        finally:
            if own_h:
                hconn.close()
            ledger.take_grade_parts()
        # H24 (engine/livebar): a market under the rank bar admitted by its own forward record, read on this file's
        # fresh grades, here and not in the journal's pass; a decided verdict is kept and never read again.
        try:
            from . import livebar
            livebar.refresh(sconn)
        except Exception as exc:                             # noqa: BLE001
            print(f"  ⚠️ H24's live bar not read ({type(exc).__name__}: {exc}); the rank bar stands as it was")
        return graded
    finally:
        sconn.close()


def heartbeat(where=None) -> dict | None:
    """The public heartbeat's ``shadow`` line, counts only: ``{category: {status: n}, "graded_at": epoch}`` for the
    two logs, read-only; None when the file is not there yet. So whether the box is writing and grading the shadow
    book is a glance, not a box command."""
    import sqlite3
    p = Path(where) if where else path()
    if not p.exists():
        return None
    conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        out: dict = {}
        for cat, status, n in conn.execute("SELECT category, status, COUNT(*) FROM bets WHERE category IN "
                                           "(?, ?, ?, ?, ?, ?) GROUP BY category, status",
                                           (GAP_CATEGORY, POTD_CATEGORY, ALT_CATEGORY, SHAPE_CATEGORY,
                                            READS_CATEGORY, CARRY_CATEGORY)):
            out.setdefault(cat, {})[status] = int(n)
        try:
            row = conn.execute("SELECT value FROM config WHERE key=?", (STATE_KEY,)).fetchone()
        except sqlite3.Error:
            row = None
        out["graded_at"] = None if not row or _num(row[0]) is None else int(_num(row[0]))
        # H24'S STATE (engine/livebar), read on this file's grade: where each registered market's test stands, in its
        # own words ("waiting: 12 of 150 decided rows"), beside the counts it is read from. Only once it has been read.
        try:
            from . import livebar
            kept = livebar.load()
            if kept:
                out["h24"] = {k: str(v.get("words") or v.get("state") or "") for k, v in kept.items()
                              if isinstance(v, dict)}
        except Exception:                                    # noqa: BLE001 — the heartbeat never fails for a read
            pass
        return out
    finally:
        conn.close()


# ── the read (homecheck.py shadow) ──────────────────────────────────────────────────────────────────────────────

AUC_BANDS = ((0.70, None, "AUC 0.70+"), (0.60, 0.70, "AUC 0.60-0.70"), (None, 0.60, "under 0.60 or none"))


def _auc_band(auc) -> str:
    a = _num(auc)
    for lo, hi, label in AUC_BANDS:
        if (lo is None or (a is not None and a >= lo)) and (hi is None or a is None or a < hi):
            return label
    return AUC_BANDS[-1][2]


def _line(label: str, s: dict) -> str:
    from .scoreboard import bets_line
    return bets_line(label, s)


def _settled(conn, category: str) -> list:
    return conn.execute("SELECT * FROM bets WHERE category=? AND status IN ('won','lost','push') ORDER BY id",
                        (category,)).fetchall()


def gap_report(sconn) -> list:
    """The gap log by league: each bucket, each bucket by what the board did, and the positive buckets by the
    market's AUC."""
    from .scoreboard import summarize
    rows = _settled(sconn, GAP_CATEGORY)
    opened = sconn.execute("SELECT COUNT(*) FROM bets WHERE category=? AND status='open'",
                           (GAP_CATEGORY,)).fetchone()[0]
    out = ["", "GAP LOG (shadow book, category gap): our chance less the market's fair, the brief's 4.6 buckets",
           f"  settled {len(rows)}, open {opened}"]
    if not rows:
        return out + ["  nothing settled yet"]
    for sport in sorted({str(r["sport"]) for r in rows}):
        mine = [r for r in rows if r["sport"] == sport]
        out.append(f"  {sport.upper()}")
        for _lo, _hi, label in GAP_BUCKETS:
            part = [r for r in mine if r["grade"] == label]
            s = summarize(part)
            if not s["n"]:
                continue
            out.append(_line(f"    {label}", s))
            for status in (SHOWN, PASSED, UNRANKED):
                sub = [r for r in part if str(r["evidence"] or "").split(";")[0].strip() == status]
                ss = summarize(sub)
                if ss["n"]:
                    out.append(_line(f"      {status}", ss))
        for _lo, _hi, band in AUC_BANDS:
            pos = [r for r in mine if r["grade"] in ("0 to +5", "+5 to +10") and _auc_band(r["confidence"]) == band]
            s = summarize(pos)
            if s["n"]:
                out.append(_line(f"    0 to +10, {band}", s))
    return out


def alt_report(sconn) -> list:
    """S4 by league: the rungs' record, and beside it what the market's own rung price said (WAP is the hit rate less
    the rung's fair); H17 reads it at 300 settled, every league pooled."""
    from .scoreboard import summarize
    rows = _settled(sconn, ALT_CATEGORY)
    opened = sconn.execute("SELECT COUNT(*) FROM bets WHERE category=? AND status='open'",
                           (ALT_CATEGORY,)).fetchone()[0]
    out = ["", "ALT RUNG (shadow book, category altrung; H17): the rung where our curve stands furthest above the "
           "rung's own price", f"  settled {len(rows)} of the 300 H17 reads at, open {opened}"]
    if not rows:
        return out + ["  nothing settled yet"]
    out.append(_line("  every league", summarize(rows)))
    for sport in sorted({str(r["sport"]) for r in rows}):
        out.append(_line(f"  {sport.upper()}", summarize([r for r in rows if r["sport"] == sport])))
    return out


def carry_report(sconn) -> list:
    """The easier carries: how often they landed beside what the price needed and what we said."""
    from .scoreboard import summarize
    rows = _settled(sconn, CARRY_CATEGORY)
    out = ["", "EASIER CARRIES (shadow book, category carryrung): a back's over at the number a safer parlay takes",
           f"  settled {len(rows)} of the {CARRY_READ_AT} they are read at"]
    if not rows:
        return out + ["  nothing settled yet"]
    said = [float(r["hit_prob"]) for r in rows if r["hit_prob"] is not None]
    if said:
        out.append(f"  we said {100 * sum(said) / len(said):.1f} in 100")
    return out + [_line("  every back", summarize(rows))]


def shape_report(sconn) -> list:
    """S5 by market: the settled rows' log loss for the row's side on the board's own chance, the normal's raw one and
    the count's; H3's live half reads the count against the normal at SHAPE_READ_AT settled tackles plus assists."""
    import math
    rows = [r for r in _settled(sconn, SHAPE_CATEGORY) if r["status"] in ("won", "lost")]
    opened = sconn.execute("SELECT COUNT(*) FROM bets WHERE category=? AND status='open'",
                           (SHAPE_CATEGORY,)).fetchone()[0]
    out = ["", "COUNT SHAPE (shadow book, category shape; H3): the NFL's tackles plus assists and receptions, the board's "
           "own chance, the normal's raw one and a negative binomial's of the same mean and width, by log loss",
           f"  settled {len(rows)}, open {opened}; the test reads at {SHAPE_READ_AT} settled tackles plus assists"]

    def ll(p, won):
        p = min(max(float(p), 1e-6), 1.0 - 1e-6)
        return -math.log(p if won else 1.0 - p)

    for market in SHAPE_MARKETS:
        mine = [r for r in rows if r["market"] == market and r["edge"] is not None and r["confidence"] is not None]
        if not mine:
            out.append(f"  {market}: nothing settled yet")
            continue
        won = [r["status"] == "won" for r in mine]
        d = [ll(r["edge"], w) - ll(r["confidence"], w) for r, w in zip(mine, won)]
        n = len(d)
        mean = sum(d) / n
        se = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1) / n) if n > 1 else 0.0
        board = [r for r in mine if r["hit_prob"] is not None]
        bl = (sum(ll(r["hit_prob"], r["status"] == "won") for r in board) / len(board)) if board else None
        out.append(f"  {market}: n {n} · log loss the board {bl:.4f} · the normal "
                   f"{sum(ll(r['edge'], w) for r, w in zip(mine, won)) / n:.4f} · the count "
                   f"{sum(ll(r['confidence'], w) for r, w in zip(mine, won)) / n:.4f} · the normal less the count "
                   f"{1000 * mean:+.2f} ({1000 * (mean - 1.96 * se):+.2f} to {1000 * (mean + 1.96 * se):+.2f}) x1000"
                   if bl is not None else f"  {market}: n {n}")
        if market == "tackles_ast":
            if n < SHAPE_READ_AT:
                out.append(f"  THE TEST: not proven yet: {n} settled, under {SHAPE_READ_AT}")
            elif mean - 1.96 * se > 0:
                out.append("  THE TEST: holds: the count prices the board's own tackles better than its normal; refit "
                           "its calibration on the count and switch, the owner's call")
            else:
                out.append("  THE TEST: no: not better live; the normal stays")
    return out


def reads_report(sconn) -> list:
    """S6: the settled picks by how many of their reads leaned their way, each count's hit against what we said and
    what the price said (its own chance, margin in); the test at READS_AT settled, every league pooled: three or more
    reads its way against one or none, the price-adjusted hit's difference with its 95% interval."""
    import math
    rows = [r for r in _settled(sconn, READS_CATEGORY) if r["status"] in ("won", "lost") and r["confidence"]]
    opened = sconn.execute("SELECT COUNT(*) FROM bets WHERE category=? AND status='open'",
                           (READS_CATEGORY,)).fetchone()[0]
    out = ["", "READS (shadow book, category reads; H6 as the brief wrote it): each Most Likely pick by how many of its "
           "reads leaned its way (the projection against the line, the price, the matchup, the game script)",
           f"  settled {len(rows)}, open {opened}; the test reads at {READS_AT}"]
    if not rows:
        return out + ["  nothing settled yet"]

    def side(rs):
        n = len(rs)
        won = sum(r["status"] == "won" for r in rs)
        gaps = [(1.0 if r["status"] == "won" else 0.0) - float(r["confidence"]) for r in rs]
        mean = sum(gaps) / n
        var = sum((g - mean) ** 2 for g in gaps) / (n - 1) if n > 1 else 0.0
        said = sum(float(r["hit_prob"] or 0) for r in rs) / n
        return n, won / n, said, sum(float(r["confidence"]) for r in rs) / n, mean, var

    for k in sorted({int(r["edge"] or 0) for r in rows}):
        n, hit, said, price, gap, _ = side([r for r in rows if int(r["edge"] or 0) == k])
        out.append(f"  {k} reads its way: n {n} · hit {100 * hit:.1f}% · we said {100 * said:.1f}% · the price "
                   f"{100 * price:.1f}% · hit less the price {100 * gap:+.1f} pts")
    hi = [r for r in rows if int(r["edge"] or 0) >= 3]
    lo = [r for r in rows if int(r["edge"] or 0) <= 1]
    if len(rows) < READS_AT or len(hi) < 2 or len(lo) < 2:
        return out + [f"  THE TEST: not proven yet: {len(rows)} settled, under {READS_AT}" if len(rows) < READS_AT
                      else "  THE TEST: not proven yet: too few at three reads or one"]
    a, b = side(hi), side(lo)
    d = a[4] - b[4]
    se = math.sqrt(a[5] / a[0] + b[5] / b[0])
    lo_ci, hi_ci = d - 1.96 * se, d + 1.96 * se
    out.append(f"  three or more against one or none: {100 * d:+.1f} pts ({100 * lo_ci:+.1f} to {100 * hi_ci:+.1f})")
    out.append("  THE TEST: " + ("holds: the picks with more reads their way beat their price by more; the count "
                                 "joins Most Likely's tiers in shadow first, the owner's call" if lo_ci > 0 else
                                 "no: more reads their way did not beat the price by more; the count stays a note"))
    return out


def potd_report(sconn, mconn=None) -> list:
    """The Likely Pick of the Day by league, beside the Pick of the Day on the same days (from the journal)."""
    from .scoreboard import summarize
    from .ledger import day_expr
    rows = _settled(sconn, POTD_CATEGORY)
    out = ["", f"LIKELY PICK OF THE DAY (shadow book, category {POTD_CATEGORY}; {POTD_MIN_ODDS}..+{POTD_MAX_ODDS} at "
               "FanDuel or DraftKings, one unit)"]
    if not rows:
        return out + ["  nothing settled yet"]
    for sport in sorted({str(r["sport"]) for r in rows}):
        mine = [r for r in rows if r["sport"] == sport]
        out.append(_line(f"  {sport.upper()} likely ({len(mine)} days)", summarize(mine)))
        if mconn is not None:
            days = sorted({str(r["game_day"] or "") for r in mine if r["game_day"]})
            if days:
                marks = ",".join("?" * len(days))
                cur = mconn.execute(f"SELECT * FROM bets WHERE category='potd' AND lower(sport)=? "
                                    f"AND status IN ('won','lost','push') AND {day_expr()} IN ({marks})",
                                    (sport, *days))
                out.append(_line(f"  {sport.upper()} the POTD, same days", summarize(cur.fetchall())))
    return out


#: The one board's tiers, best first, as the journal's ``board`` book grades them; a Most Likely row comes after.
_TIER_RANK = {"Top pick": 0, "Strong": 1, "Worth a look": 2}


def backtest(mconn) -> list:
    """The Likely Pick of the Day's rule replayed on the journal's own Most Likely history: for each league and game
    day, the settled ``board`` and Most Likely rows priced in the band at FanDuel or DraftKings, best tier first, then
    our chance, then the earliest journaled; the first of them is the day's pick. Beside it, the Pick of the Day on
    the same days and on all of its own. A replay of the day's best row, not of the first build that named one: the
    matchup's strength is not journaled, and a row journaled late in the day competes with the morning's."""
    from .odds import is_main_book
    from .scoreboard import summarize
    from .ledger import day_expr
    out = ["", f"LIKELY PICK OF THE DAY, REPLAYED ON THE JOURNAL ({POTD_MIN_ODDS}..+{POTD_MAX_ODDS}, FanDuel or "
               "DraftKings; best tier, then our chance)"]
    have = {r[1] for r in mconn.execute("PRAGMA table_info(bets)")}
    if "game_day" not in have:
        return out + ["  the journal has no game_day column"]
    day = day_expr()
    rows = mconn.execute(
        f"SELECT *, {day} AS dday FROM bets WHERE category IN ('board','likely','likely_live') "
        f"AND status IN ('won','lost','push') AND odds BETWEEN ? AND ? AND odds NOT BETWEEN -99 AND 99",
        (POTD_MIN_ODDS, POTD_MAX_ODDS)).fetchall()
    best: dict = {}
    for r in rows:
        if not is_main_book(r["book"]):
            continue
        key = (str(r["sport"]).lower(), str(r["dday"] or ""))
        rank = (_TIER_RANK.get(str(r["grade"] or ""), 3) if r["category"] == "board" else 3,
                -float(r["hit_prob"] or 0.0), str(r["ts"] or ""), r["id"])
        if key[1] and (key not in best or rank < best[key][0]):
            best[key] = (rank, r)
    if not best:
        return out + ["  no settled Most Likely row in the band"]
    for sport in sorted({k[0] for k in best}):
        picks = [v[1] for k, v in best.items() if k[0] == sport]
        days = sorted({k[1] for k in best if k[0] == sport})
        out.append(_line(f"  {sport.upper()} replayed ({len(days)} days)", summarize(picks)))
        marks = ",".join("?" * len(days))
        same = mconn.execute(f"SELECT * FROM bets WHERE category='potd' AND lower(sport)=? "
                             f"AND status IN ('won','lost','push') AND {day} IN ({marks})", (sport, *days)).fetchall()
        out.append(_line(f"  {sport.upper()} the POTD, same days", summarize(same)))
        every = mconn.execute("SELECT * FROM bets WHERE category='potd' AND lower(sport)=? "
                              "AND status IN ('won','lost','push')", (sport,)).fetchall()
        out.append(_line(f"  {sport.upper()} the POTD, all its days", summarize(every)))
    return out


def report(sconn=None, mconn=None) -> list:
    """`homecheck.py shadow`: the gap log, the Likely Pick of the Day beside the Pick of the Day, and the replay."""
    out = []
    if sconn is not None:
        out += gap_report(sconn) + alt_report(sconn) + carry_report(sconn) + shape_report(sconn) + reads_report(sconn) + potd_report(sconn, mconn)
    else:
        out += ["", f"SHADOW BOOK: {path()} is not there yet (the boards write it from this push on)"]
    if mconn is not None:
        out += backtest(mconn)
    return out
