"""Double-doubles and triple-doubles: the NBA's second Long Shots market (7 December 2026).

Ethan: "Also we can implement long shots for NBA by doing if we think anyone that game will get a triple double or
double double. Obv we won't use picks that's -400 or -100, but like +300 and up."

THE RESEARCH (tools/nba_doubles_study.py over ESPN's box scores, regular seasons 2021-22 to 2024-25). Every setting
was fitted on the three seasons before the last and scored on the last, 23,506 player-games it never saw (8.9% of
them a double-double, 0.61% a triple-double). The projection there is the board's own shape, his per-minute rate
over his earlier games times his minutes, and four readers turn it into a chance:

    reader                          double-double log loss   triple-double log loss
    each stat on its own                    0.21489                 0.02429
    his games, by their minutes             0.20447                 0.02356
    his games, by their stat lines          0.20540 (0.75)          0.02307 (0.75)
    the two read half and half              0.20419                 0.02315

Reading the stats as unrelated says a double-double is rarer than it is: its 25-35% calls came in 39%, its 35-50%
calls 54%, because a night of big minutes lifts all three stats at once. Half and half is the reader the training
seasons chose (the best triple-double read there, within a hair of the best double-double one), and on the held-out
season it is honest where the long shots live: double-doubles said 7.2% came in 7.7%, 12.4% came in 12.6%, 22.3%
came in 23.4% and 29.3% came in 30.9%.

THE MODEL:
  * TONIGHT'S PROJECTION for his points, rebounds and assists is the board's own (the prop chain's number: minutes,
    matchup, the injury report, who steps up); steals and blocks are the board's where it priced them, else his own
    recent average;
  * THE SHAPE AROUND IT IS HIS: his last twenty games (this season's at full weight, last season's at half, each game
    back DECAY of the one after it), read two ways and blended half and half:
      - BY MINUTES: each game's minutes, scaled to his average, set every stat's mean at once;
      - BY LINE: each game's own stat line, scaled to tonight's projection, pulled LAM of the way toward it;
    each stat drawn around that mean on a count curve whose spread the training seasons chose (negative binomial
    sizes in SIZE_MIN and SIZE_LINE, None for Poisson; steals and blocks read on their own at SIZE_REST);
  * A DOUBLE-DOUBLE is two of points, rebounds, assists, steals and blocks at 10 or more; a triple-double three.

A PICK is a price inside ODDS (+300 and longer: Ethan's floor; past +2500 our number cannot separate a real chance
from noise). Our chance is pulled SHRINK of the way back to the market's (the books' own two-way fair where one quotes
both sides, else the price itself), as every prop board pulls a raw read toward the market; the pulled chance must
clear MIN_EV at the best price a reader can take, and the raw chance must sit within MAX_GAP of the market's (a bigger
gap is read as our error: a minutes cap or a role the box scores have not shown yet). A man the injury report rules
out or lists doubtful is never a pick. One market a player (his triple-double holds his double-double), PER_GAME a
game, LIMIT on the board, ranked by expected return, never by price. Each is journaled on paper at STAKE like the
other long shots and graded off his box score (engine/ledger: two, or three, of the five at 10 or more).

THE PRICES ARE BOUGHT NEAR TIP (oddsapi.LATE_HOURS): the two markets ride a game's pulls in its last six hours only,
when the books have posted them and the injury report has settled, and at about one pull a game they move no league's
funding in the month's plan (oddsbudget.EVENT_CREDITS). OUR NUMBERS BEFORE THE PRICES: until then a game lists its
likeliest by our numbers, each with the shortest price that would make him a pick (`need_odds`). Never a pick and
never journaled.

Standard library only.
"""
from __future__ import annotations

import math

MARKETS = ("double_double", "triple_double")
LABELS = {"double_double": "Double-Double", "triple_double": "Triple-Double"}
GRADE = "Long Shot"
#: How many of the five a market needs at 10 or more.
NEED = {"double_double": 2, "triple_double": 3}
STATS = ("pts", "reb", "ast", "stl", "blk")
STAT_WORDS = {"pts": "points", "reb": "rebounds", "ast": "assists", "stl": "steals", "blk": "blocks"}
#: The first three are read through his games; steals and blocks on their own (a 10 is rare).
MIX = 3
THRESH = 10
#: His games read: the newest GAMES, each one back DECAY of the one after it, last season's at LAST_W; MIN_GAMES of
#: this season's before he is read at all.
GAMES = 20
DECAY = 0.95
LAST_W = 0.5
MIN_GAMES = 5
#: The line reader's pull toward tonight's projection, and the count curves' sizes (None: Poisson), as the training
#: seasons chose them (tools/nba_doubles_study.py).
LAM = 0.75
SIZE_MIN = (5.0, 40.0, 20.0)
SIZE_LINE = (12.0, None, None)
SIZE_REST = 5.0
#: The price window (American odds), the pull toward the market, the widest gap from it a pick may claim, the
#: expected return a pick needs at the best price a reader can take, and the least chance we call a pick at all.
ODDS = (300, 2500)
SHRINK = 0.5
MAX_GAP = 0.10
MIN_EV = 0.10
MIN_PROB = 0.04
#: Picks a game and on the board; our likeliest unpriced a game; the paper stake.
PER_GAME = 2
LIMIT = 8
OURS_PER_GAME = 3
STAKE = 0.1
#: A chance past this is not a long shot (no book prices him at +300), so the unpriced list leaves him off it.
OURS_MAX = 0.40
#: The rows listed beside the picks, and each game's rows kept for its game report.
ROWS_SHOWN = 16
BY_GAME_ROWS = 6
GAME_KEYS = ("player", "team", "market", "market_label", "prob", "raw_prob", "odds", "book", "ev", "need_odds",
             "carry")


# --- the count curves -------------------------------------------------------------------------------------------
def _coef(r: float) -> list:
    return [math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1)) for k in range(THRESH)]


_COEF: dict = {}


def tail(mu: float, r: float | None) -> float:
    """P(X >= 10) for a count with mean ``mu``: negative binomial of size ``r``, or Poisson (None)."""
    mu = max(float(mu or 0.0), 1e-9)
    if r is None:
        term = math.exp(-mu)
        cdf = term
        for k in range(1, THRESH):
            term *= mu / k
            cdf += term
        return min(1.0, max(0.0, 1.0 - cdf))
    c = _COEF.get(r)
    if c is None:
        c = _COEF[r] = _coef(r)
    p = r / (r + mu)
    q = 1.0 - p
    base = p ** r
    cdf, qk = 0.0, 1.0
    for k in range(THRESH):
        cdf += c[k] * base * qk
        qk *= q
    return min(1.0, max(0.0, 1.0 - cdf))


def at_least(ps: list, k: int) -> float:
    """P(at least ``k`` of independent events with chances ``ps``)."""
    dist = [1.0] + [0.0] * len(ps)
    for p in ps:
        for j in range(len(ps), 0, -1):
            dist[j] = dist[j] * (1.0 - p) + dist[j - 1] * p
        dist[0] *= (1.0 - p)
    return sum(dist[k:])


# --- his games ---------------------------------------------------------------------------------------------------
def games_of(h: dict, season_of=None, season: int | None = None) -> list:
    """[(weight, minutes, {stat: value})] for his newest GAMES played, newest first, from the board's history entry
    (nba_build.player_history: aligned lists, newest first). Last season's at LAST_W when ``season_of`` names it."""
    if not isinstance(h, dict):
        return []
    mins = list(h.get("minutes") or [])
    dates = list(h.get("dates") or [])
    cols = {s: list(h.get(s) or []) for s in STATS}
    out = []
    a = 0
    for i, m in enumerate(mins):
        try:
            m = float(m or 0.0)
        except (TypeError, ValueError):
            continue
        if m <= 0:
            continue
        line = {}
        for s in STATS:
            col = cols[s]
            try:
                line[s] = float(col[i]) if i < len(col) and col[i] is not None else 0.0
            except (TypeError, ValueError):
                line[s] = 0.0
        w = DECAY ** a
        if season_of is not None and season is not None and i < len(dates):
            try:
                if season_of(dates[i]) < season:
                    w *= LAST_W
            except Exception:                                   # noqa: BLE001
                pass
        out.append((w, m, line))
        a += 1
        if len(out) >= GAMES:
            break
    return out


def this_season_games(h: dict, season_of, season: int) -> int:
    n = 0
    for i, d in enumerate(h.get("dates") or []):
        mins = h.get("minutes") or []
        try:
            if i < len(mins) and float(mins[i] or 0) > 0 and season_of(d) >= season:
                n += 1
        except Exception:                                       # noqa: BLE001
            continue
    return n


def chances(proj: dict, games: list) -> dict | None:
    """{"double_double", "triple_double": our chance; "by_minutes"/"by_line": each reader's pair; "tens": each
    stat's chance of 10+ at tonight's projection} from tonight's projection ``proj`` ({stat: mean}) and his games
    (`games_of`). None with no game to read."""
    if not games:
        return None
    sw = sum(w for w, _m, _x in games)
    if sw <= 0:
        return None
    mbar = sum(w * m for w, m, _x in games) / sw
    xbar = {s: sum(w * x[s] for w, _m, x in games) / sw for s in STATS}
    mu = {}
    for s in STATS:
        v = proj.get(s)
        try:
            mu[s] = max(0.0, float(v)) if v is not None else xbar[s]
        except (TypeError, ValueError):
            mu[s] = xbar[s]
    rest = [tail(mu[s], SIZE_REST) for s in STATS[MIX:]]
    by_min = {"double_double": 0.0, "triple_double": 0.0}
    by_line = {"double_double": 0.0, "triple_double": 0.0}
    for w, m, x in games:
        scale = m / mbar if mbar > 0 else 1.0
        pm = [tail(mu[s] * scale, SIZE_MIN[i]) for i, s in enumerate(STATS[:MIX])] + rest
        pl = []
        for i, s in enumerate(STATS[:MIX]):
            shaped = x[s] * (mu[s] / xbar[s]) if xbar[s] > 1e-9 else mu[s]
            pl.append(tail(max(0.0, mu[s] + LAM * (shaped - mu[s])), SIZE_LINE[i]))
        pl += rest
        for mk in MARKETS:
            by_min[mk] += w * at_least(pm, NEED[mk])
            by_line[mk] += w * at_least(pl, NEED[mk])
    out = {"by_minutes": {k: v / sw for k, v in by_min.items()}, "by_line": {k: v / sw for k, v in by_line.items()},
           "tens": {s: tail(mu[s], SIZE_MIN[i] if i < MIX else SIZE_REST) for i, s in enumerate(STATS)},
           "proj": {s: round(mu[s], 1) for s in STATS}}
    for mk in MARKETS:
        out[mk] = 0.5 * (out["by_minutes"][mk] + out["by_line"][mk])
    return out


def carry(tens: dict, market: str) -> list:
    """The stats most likely to carry his double (or triple): the top two (three) by their chance of 10+."""
    order = sorted(STATS, key=lambda s: -float((tens or {}).get(s) or 0.0))
    return order[:NEED.get(market, 2)]


# --- prices ------------------------------------------------------------------------------------------------------
def _decimal(odds: int) -> float:
    o = int(odds)
    return 1.0 + (o / 100.0 if o > 0 else 100.0 / -o)


def implied(odds: int) -> float:
    return 1.0 / _decimal(odds)


def expected_return(prob: float, odds: int) -> float:
    return float(prob) * _decimal(int(odds)) - 1.0


def fair_odds(prob: float) -> int | None:
    p = float(prob or 0.0)
    if not 0.0 < p < 1.0:
        return None
    d = 1.0 / p
    return int(round((d - 1.0) * 100.0)) if d >= 2.0 else int(round(-100.0 / (d - 1.0)))


def need_odds(prob: float) -> int | None:
    """The shortest price that makes our raw chance ``prob`` a pick when no fair is known (the pull halfway to the
    price's own chance clearing MIN_EV is our chance clearing twice it), never shorter than the window's floor. None
    when nothing inside ODDS would do it."""
    p = float(prob or 0.0)
    if p < MIN_PROB or p >= 1.0:
        return None
    d = (1.0 + MIN_EV / SHRINK) / p
    am = max(int(math.ceil(round((d - 1.0) * 100.0, 6))) if d >= 2.0 else ODDS[0], ODDS[0])
    return am if am <= ODDS[1] else None


def best_price(quotes: list) -> dict | None:
    """The best Yes price a reader can take across books (oddsapi.best_scorer_price: no corrupt price, no sharp
    reference book where another quoted it)."""
    from .sources.oddsapi import best_scorer_price
    return best_scorer_price(quotes or [])


def fair_yes(quotes: list) -> float | None:
    """The market's own chance: the median over books quoting both sides of the Yes price's share of the pair
    (the hold taken out); None when no book quotes both."""
    vals = []
    for q in quotes or []:
        try:
            y, n = int(q.get("yes_odds")), int(q.get("no_odds"))
        except (TypeError, ValueError):
            continue
        if abs(y) < 100 or abs(n) < 100:
            continue
        iy, i_n = implied(y), implied(n)
        if iy + i_n <= 0:
            continue
        vals.append(iy / (iy + i_n))
    if not vals:
        return None
    vals.sort()
    k = len(vals)
    return vals[k // 2] if k % 2 else 0.5 * (vals[k // 2 - 1] + vals[k // 2])


# --- the board ---------------------------------------------------------------------------------------------------
def _norm(name: str) -> str:
    from .sources.oddsapi import normalize_name
    return normalize_name(name or "")


def _loose(name: str) -> tuple:
    parts = _norm(name).split()
    return (parts[0][:1], parts[-1]) if len(parts) >= 2 else ("", _norm(name))


def projections(recs: list) -> dict:
    """{player: {"team", "opponent", "position", "headshot", "minutes", stat: projection}} from the board's prop
    rows (every projected market, priced or not)."""
    out: dict = {}
    for r in recs or []:
        if not isinstance(r, dict) or not r.get("player"):
            continue
        mk = r.get("market")
        if mk not in STATS:
            continue
        p = out.setdefault(r["player"], {"team": r.get("team") or "", "opponent": r.get("opponent") or "",
                                          "position": r.get("position") or "", "headshot": r.get("headshot") or ""})
        try:
            p[mk] = float(r.get("projection"))
        except (TypeError, ValueError):
            pass
        if r.get("proj_minutes") is not None and p.get("minutes") is None:
            try:
                p["minutes"] = float(r["proj_minutes"])
            except (TypeError, ValueError):
                pass
        if not p.get("headshot") and r.get("headshot"):
            p["headshot"] = r["headshot"]
    return out


def _games_by_team(games: list) -> dict:
    out = {}
    for g in games or []:
        for t in (g.get("home"), g.get("away")):
            if t:
                out[t] = g
    return out


def _posts_of(against: dict | None, player: str) -> list:
    """His rows in engine/overunder.posts' map, keyed by its own name key."""
    if not against:
        return []
    from .overunder import _norm as _ou_norm
    return against.get(_ou_norm(player)) or []


def held_by(posts: list, team: str, cy: list) -> str:
    """The words of a posted under on one of the stats that would carry his double, or "" (engine/overunder.posts'
    rows: a part under while its double is picked is the clash the Over/Under page refuses too)."""
    from .overunder import parts
    for p in posts or []:
        if not isinstance(p, dict) or p.get("side") != "under":
            continue
        if p.get("team") and team and p["team"] != team:
            continue
        if parts(p.get("market")) & set(cy):
            return str(p.get("words") or "")
    return ""


def board(quotes: dict, games: list, recs: list, hist: dict, date: str = "", out=None, tagged=None,
          season: int | None = None, season_of=None, against: dict | None = None) -> dict:
    """{"rows": every priced player (our chance, the price's, the expected return), likeliest first; "picks": the
    value picks (`pick`); "games": games priced; "quoted": rows; "by_game": each game's rows for its report; "ours":
    each unpriced game's likeliest by our numbers, with the price that would make each a pick; "ours_games"; "why":
    the reader's line when nothing is priced; "window", "min_ev"}.

    ``quotes`` is oddsapi's `doubles` ({"name|market": {"player", "market", "home", "away", "quotes"}}); ``games``
    the board's games (home, away, date, kickoff); ``recs`` the board's prop rows (`projections`); ``hist`` the
    board's player history (nba_build.player_history); ``out`` the normalised names ruled out or doubtful tonight
    (never read, never a pick); ``tagged`` {normalised name: status} for the men listed but expected to play;
    ``against`` the sides already posted on each player (engine/overunder.posts): a posted under on a stat that
    would carry his double holds it off the picks (`held_by`), so no page says both."""
    proj = projections(recs)
    out_n = {(_norm(n)) for n in (out or ())}
    tagged = {(_norm(k)): v for k, v in (tagged or {}).items()}
    by_team = _games_by_team(games)
    by_norm = {_norm(p): p for p in proj}
    by_loose: dict = {}
    for p, d in proj.items():
        by_loose.setdefault((_loose(p), d.get("team")), []).append(p)
    cache: dict = {}

    def read(player: str):
        if player in cache:
            return cache[player]
        d = proj.get(player) or {}
        h = (hist or {}).get(player)
        got = None
        if h and (season is None or season_of is None or this_season_games(h, season_of, season) >= MIN_GAMES):
            got = chances({s: d.get(s) for s in STATS}, games_of(h, season_of, season))
        cache[player] = got
        return got

    rows, priced_games = [], set()
    for q in (quotes or {}).values():
        if not isinstance(q, dict) or q.get("market") not in MARKETS:
            continue
        name = q.get("player") or ""
        player = by_norm.get(_norm(name))
        if player is None:
            cands = [p for (lk, t), ps in by_loose.items() if lk == _loose(name)
                     and t in (q.get("home"), q.get("away")) for p in ps]
            player = cands[0] if len(cands) == 1 else None
        if player is None:
            continue
        d = proj[player]
        team = d.get("team") or ""
        if team not in (q.get("home"), q.get("away")):
            continue                                            # a price from another game is no price of his
        if _norm(player) in out_n:
            continue
        ch = read(player)
        if not ch:
            continue
        best = best_price(q.get("quotes") or [])
        if not best:
            continue
        try:
            odds = int(best["yes_odds"])
        except (KeyError, TypeError, ValueError):
            continue
        mk = q["market"]
        raw = float(ch[mk])
        fair = fair_yes(q.get("quotes") or [])
        anchor = fair if fair is not None else implied(odds)
        prob = anchor + SHRINK * (raw - anchor)
        imp, ev = implied(odds), expected_return(prob, odds)
        g = by_team.get(team) or {}
        home, away = g.get("home") or q.get("home") or "", g.get("away") or q.get("away") or ""
        game = f"{away}@{home}" if home and away else ""
        priced_games.add(game)
        cy = carry(ch["tens"], mk)
        status = tagged.get(_norm(player))
        held = held_by(_posts_of(against, player), team, cy)
        rows.append({
            "player": player, "team": team, "opponent": d.get("opponent") or (away if team == home else home),
            "position": d.get("position") or "", "headshot": d.get("headshot") or "",
            "market": mk, "market_label": LABELS[mk], "side": "YES", "line": 0.5, "game": game,
            "matchup": f"{away} @ {home}" if game else "", "game_date": g.get("date") or date,
            "game_kickoff": g.get("kickoff") or "", "odds": odds, "book": best.get("book", ""),
            "prob": round(prob, 4), "model_prob": round(prob, 4), "raw_prob": round(raw, 4),
            "fair_prob": round(fair, 4) if fair is not None else None, "implied": round(imp, 4),
            "implied_prob": round(imp, 4), "ev": round(ev, 4), "ev_per_unit": round(ev, 4),
            "fair_odds": fair_odds(raw), "need_odds": need_odds(raw), "priced": True,
            "credible": abs(raw - anchor) <= MAX_GAP, "status": status or "", "held_by": held,
            "by_minutes": round(ch["by_minutes"][mk], 4), "by_line": round(ch["by_line"][mk], 4),
            "proj": ch["proj"], "tens": {s: round(v, 4) for s, v in ch["tens"].items()}, "carry": cy,
            "expected_opportunities": " / ".join(f"{ch['proj'][s]:.1f}" for s in ("pts", "reb", "ast")),
            "primary_reason": _lead(mk, raw, ch, cy),
            "reasons": _reasons(mk, raw, prob, fair, imp, ev, ch, cy, status)})
    rows.sort(key=lambda r: (-r["raw_prob"], r["player"], r["market"]))
    picks = pick([dict(r) for r in rows])
    for r in picks:
        r["grade"] = GRADE
        r["edge"] = round(r["prob"] - r["implied"], 4)
        r["stake_units"] = STAKE
    picked = {(r["player"], r["market"]) for r in picks}
    by_game: dict = {}
    for r in rows:
        g = r.get("game") or ""
        if g and len(by_game.setdefault(g, [])) < BY_GAME_ROWS:
            by_game[g].append({**{k: r[k] for k in GAME_KEYS if r.get(k) not in (None, "")},
                               "pick": (r["player"], r["market"]) in picked})
    ours, ours_games = _ours(proj, read, {r["player"] for r in rows}, priced_games, by_team, out_n, date)
    res = {"rows": rows[:ROWS_SHOWN], "picks": picks, "games": len(priced_games - {""}), "quoted": len(rows),
           "by_game": by_game, "ours": ours, "ours_games": ours_games, "window": list(ODDS), "min_ev": MIN_EV,
           "label": "Double-doubles and triple-doubles"}
    if not rows:
        res["why"] = ("No double-double or triple-double prices are on file for tonight's games yet; we buy them in "
                      "the six hours before tip, when the books have posted them. Below, who could get there by our "
                      "numbers and the price that would make each one a pick.")
    return res


def _lead(mk: str, raw: float, ch: dict, cy: list) -> str:
    proj = ch["proj"]
    line = " · ".join(f"{proj[s]:.1f} {s}" for s in ("pts", "reb", "ast"))
    return f"{raw:.0%} to record a {LABELS[mk].lower()} by our numbers · projected {line}"


def _reasons(mk, raw, prob, fair, imp, ev, ch, cy, status) -> list:
    tens = ch["tens"]
    said = [f"Most likely through {' and '.join(STAT_WORDS[s] for s in cy)}: "
            + ", ".join(f"{STAT_WORDS[s]} 10+ {tens[s]:.0%}" for s in cy) + " at tonight's projection.",
            f"Read on his last games two ways: by their minutes {ch['by_minutes'][mk]:.1%}, by their stat lines "
            f"{ch['by_line'][mk]:.1%} — measured on a season the model never saw (said 22%, came in 23%).",
            f"Our chance {raw:.1%}, pulled halfway to the market's "
            + (f"({fair:.1%}, the hold taken out)" if fair is not None else f"({imp:.1%} in the price)")
            + f": {prob:.1%} against {imp:.1%} in the price ({ev:+.0%} expected return)."]
    if status:
        said.append(f"Listed {status} on the injury report: the pick stands only if he plays, and a book voids the "
                    f"bet if he does not.")
    return said


def pick(rows: list, per_game: int = PER_GAME, limit: int = LIMIT) -> list:
    """The value picks: inside ODDS, our raw chance at least MIN_PROB and within MAX_GAP of the market's, the
    pulled chance clearing MIN_EV at the price; one market a player, PER_GAME a game, LIMIT in all, by expected
    return."""
    cands = []
    for r in rows:
        try:
            odds, p, raw = int(r["odds"]), float(r["prob"]), float(r["raw_prob"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (ODDS[0] <= odds <= ODDS[1]) or raw < MIN_PROB or not r.get("credible", True) or r.get("held_by"):
            continue
        if expected_return(p, odds) < MIN_EV:
            continue
        # FanDuel's or DraftKings' price, or no pick (engine/odds.MAIN_BOOKS, 8 December 2026).
        from .odds import takes_main
        if not takes_main(r.get("book")):
            continue
        cands.append(r)
    cands.sort(key=lambda r: (-expected_return(float(r["prob"]), int(r["odds"])), -float(r["raw_prob"]),
                              r["player"]))
    out, seen, who = [], {}, set()
    for r in cands:
        g = r.get("game") or ""
        if seen.get(g, 0) >= per_game or (r["player"], r.get("team")) in who:
            continue
        seen[g] = seen.get(g, 0) + 1
        who.add((r["player"], r.get("team")))
        out.append(r)
        if len(out) >= limit:
            break
    return out


def _ours(proj: dict, read, priced: set, priced_games: set, by_team: dict, out_n: set, date: str) -> tuple:
    """Each unpriced game's likeliest by our numbers — a double-double list and a triple-double list — with the
    price that would make each a pick. Never a pick: a pick needs a price."""
    per: dict = {}
    for player, d in proj.items():
        if player in priced or _norm(player) in out_n:
            continue
        g = by_team.get(d.get("team") or "")
        if not g:
            continue
        game = f"{g.get('away')}@{g.get('home')}"
        if game in priced_games:
            continue
        ch = read(player)
        if not ch:
            continue
        for mk in MARKETS:
            p = float(ch[mk])
            if p < MIN_PROB or p > OURS_MAX:
                continue
            per.setdefault(game, []).append({
                "player": player, "team": d.get("team") or "", "opponent": d.get("opponent") or "",
                "headshot": d.get("headshot") or "", "market": mk, "market_label": LABELS[mk], "game": game,
                "matchup": f"{g.get('away')} @ {g.get('home')}", "game_date": g.get("date") or date,
                "game_kickoff": g.get("kickoff") or "", "prob": round(p, 4),
                "carry": carry(ch["tens"], mk), "proj": ch["proj"],
                "fair_odds": fair_odds(p), "need_odds": need_odds(p), "priced": False})
    rows, n = [], 0
    for game in sorted(per, key=lambda k: (str((per[k][0] or {}).get("game_kickoff") or ""), k)):
        top = sorted(per[game], key=lambda r: (-r["prob"], r["player"]))[:OURS_PER_GAME]
        if top:
            n += 1
            rows.extend(top)
    return rows, n


def report(b: dict) -> str:
    """The build log's line."""
    if not b.get("quoted"):
        return (f"  Double-doubles: no prices on this pull; our likeliest listed unpriced for "
                f"{b.get('ours_games', 0)} game(s)")
    return (f"  Double-doubles: {b['quoted']} priced row(s) across {b['games']} game(s); {len(b['picks'])} pick(s) "
            f"at +{ODDS[0]} or longer our chance puts {MIN_EV:.0%}+ above the price")


# --- grading -----------------------------------------------------------------------------------------------------
def tens_count(line: dict) -> int:
    """How many of the five he finished at 10 or more."""
    n = 0
    for s in STATS:
        try:
            if float((line or {}).get(s) or 0.0) >= THRESH:
                n += 1
        except (TypeError, ValueError):
            continue
    return n


def recorded(line: dict, market: str) -> bool:
    return tens_count(line) >= NEED.get(market, 9)
