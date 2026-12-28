"""THE OVER/UNDER PAGE: every player line on every board, a side on each, and a pick where everything we have agrees.

Ethan, 7 December 2026: "add a new page called the "over/under page" where we find picks where we think it will hit
either the player lines over or under. For example is st browns receptions at 7, we would either pick if we think the
under or over will hit. We will do that for every sport and use all of our data to find those picks including the most
likely picks data and sim games data and game reports data specifically is most important ... Also make sure it
doesn't conflict other information as in if we recomend st brown over 6 receptions in a game report we shouldn't be
taking his under on the over/under page. And also for that over/under page, we need too be selecting picks and props
not just based off of the book line, but also on the matchup and all of that data. I can see u always just selecting
the side that is a higher chance too hit but that's not always the case".

WHAT IT READS. Each league's board as a member's page reads it (gate.board_source, the full private copy), at the end
of the refresh cycle beside the Simplified View's feed (launch._write_over_under), and each game's kept Sim Games file
(gate.FULL_DIR). Every priced player line on the board (its `recommendations` rows: each evaluable prop at the book's
line, both sides priced in `all_lines`) is read six ways, each a lean from -1 (all under) to +1 (all over):

  * OUR NUMBER, the board's chance at the line (`model_prob`/`hit_prob` on the row's side) and its projection;
  * THE SIM GAMES, how often the player went over this very line in the game's 10,000 simulated games (the kept
    file's `legs`, every priced prop the game played, decided games only);
  * THE GAME REPORT'S READ on the player (the matchup scan's breakout candidate, good or tough matchup, fade), where
    the read points at this market and the report did not settle it as mixed (gamereport.one_verdict);
  * THE MATCHUP, what tonight's defence gives up in this stat to the player's position and where that ranks (the
    row's `matchup_card`: the NFL's defence-versus-position card, basketball's per-game table);
  * RECENT FORM, the share of the last ten games over the line (pushes left out);
  * THE GAME SCRIPT, the player's team's points the lines expect tonight against the slate's average side, for the
    stats that grow with scoring.

The book's price is NOT a vote. It is shown beside every pick (the chance the price asks for, and whether our number
clears it), and a pick heavier than the Most Likely page's cap (-250) is not made; but the side is chosen by what the
data says about the player, not by which side the book made the favourite.

ONE SIDE A PLAYER, WHEREVER WE SAID IT. Everything we posted on the player first: the game report's bets (its card,
its reads' picks, its breakout candidates and fades), its reads themselves, the Most Likely board, the Edge board's
picks, the matchup picks, and this page's own earlier picks (a posted side never flips). A side that clashes with any
of them is not open: the same stat the other way at any line, or a part over while the whole it belongs to is under
(points over and points + rebounds + assists under; receiving yards over and rushing + receiving yards under; a
player's catches and his receiving yards read as one stat). Where the posts disagree with each other, the line gets
no pick at all.

THE PICK. The side the weighted reads lean (WEIGHT: our number most, the sims and the report next), or the side our
posts fixed, is a pick when MIN_FOR reads or more lean it (our number among them when it leans), they hold MIN_SHARE of
the weight that leans either way, no read argues hard the other way (VETO), our number on the side is at least
MIN_OURS (a coin flip at worst, never a side our number is against), and a book prices it no heavier than the cap.
Strong: STRONG_FOR reads or more, STRONG_SHARE of the weight, and our number at the Most Likely bar. Every other line
keeps its lean on the page's full list, marked for what stopped it (split reads, too few reads, a listed player, no
price), so a reader can see the call on every line and why it is not a pick.

A listed player (any injury designation) is held, as the Most Likely board holds him (likely.admissible): never a
pick until the inactives confirm him. A game under way or over leaves the page (simplefeed._started).

THE FILE. web/data/over_under.json through gate.publish: each league's counts are free; `picks` (a paid key
everywhere) and `lines` (gate.PAID_KEYS_BY_FILE) are members'. Never raises: a board it cannot read adds nothing and is
named in `missing`.
"""
from __future__ import annotations

import base64
import datetime as dt
import json
from pathlib import Path

from . import simplefeed as SF

LEAGUES = SF.LEAGUES
LABEL, SHORT = SF.LABEL, SF.SHORT

#: The reads that vote, as the page names them, and how much each counts.
SIGNALS = ("ours", "sims", "read", "matchup", "form", "script")
SIGNAL_LABEL = {"ours": "Our number", "sims": "Sim games", "read": "Game report", "matchup": "Matchup",
                "form": "Recent form", "script": "Game script"}
WEIGHT = {"ours": 2.0, "sims": 1.5, "read": 1.25, "matchup": 1.0, "form": 1.0, "script": 0.5}
#: A read leans a side at this far from nothing (-1 all under, +1 all over)…
VOTE_MIN = 0.2
#: …and argues hard enough at this to stop a pick the other way.
VETO = 0.6
#: A pick: reads on its side, their share of the leaning weight, our number on its side, and the price cap.
MIN_FOR = 3
MIN_SHARE = 0.70
MIN_OURS = 0.48
HEAVIEST_PRICE = SF.HEAVIEST_PRICE
#: Strong: more reads, nearly all the weight, our number at the Most Likely bar.
STRONG_FOR = 4
STRONG_SHARE = 0.85
STRONG_OURS = SF.MIN_PROB
TIERS = ("strong", "solid")
#: What stopped a line short of a pick, by kind: a side the reads lean but cannot post yet (LEAN), reads that disagree
#: with each other or with our number (SPLIT), a listed player (HELD). The full list shows each line's status.
LEAN_STOPS = ("too few reads", "no price on this side", f"heavier than {SF.HEAVIEST_PRICE}",
              "not on FanDuel or DraftKings")
STATUS_WORDS = {"pick": "Pick", "lean": "Lean", "split": "Split", "held": "Held"}
TIER_LABEL = {"strong": "Strong", "solid": "Solid"}
PICKS_PER_LEAGUE = 40
LINES_PER_LEAGUE = 200
#: How far a lean reaches: our number or the sims at 65% over is a full lean over; eight of the last ten over is; a
#: side expected to score 8% more than the slate's average side is.
OURS_SCALE = 0.15
SIMS_SCALE = 0.15
FORM_SCALE = 0.30
FORM_GAMES = 10
FORM_MIN = 5
SCRIPT_SCALE = 0.08
SCRIPT_MIN_SIDES = 4
#: …and says nothing under this: a side expected to score 3% more than the average is inside the lines' own noise.
SCRIPT_MIN_REL = 0.04
#: A read on the player: a breakout candidate or a fade is a full lean, a good or tough matchup most of one.
READ_LEAN = {"breakout": 1.0, "good": 0.7, "tough": -0.7, "avoid": -1.0}
READ_WORDS = {"breakout": "breakout candidate", "good": "good matchup", "tough": "tough matchup", "avoid": "fade"}
#: A matchup card read off last season alone counts this much of a lean.
LAST_SEASON_MATCHUP = 0.7
#: Yes-or-no markets and game lines: not a player's over or under.
SKIP_MARKETS = frozenset({"anytime_td", "first_td", "last_td", "anytime_goal", "first_goal", "first_basket",
                          "double_double", "triple_double", "moneyline", "spread", "total", "h2h", "spreads",
                          "totals", "team_total", "method", "to_win"})
#: The stats that grow with the team's scoring (the game script's lean).
SCRIPT_MARKETS = frozenset({"pass_yds", "pass_cmp", "pass_td", "pass_tds", "receptions", "rec_yds", "rush_yds",
                            "rush_rec_yds", "pass_rush_yds", "pts", "reb", "ast", "fg3m", "pra", "pts_reb", "pts_ast",
                            "reb_ast", "points", "goals", "assists", "sog", "hits", "total_bases", "runs", "rbis",
                            "hits_runs_rbis"})
SCORE_WORD = {"nfl": "points", "cfb": "points", "nba": "points", "cbb": "points", "wnba": "points", "nhl": "goals",
              "mlb": "runs"}
#: WHAT EACH MARKET COUNTS, for the rule that keeps two of a player's lines from pointing opposite ways: the same
#: parts is the same stat (a receiver's catches and his receiving yards), fewer parts a piece of a bigger sum (points
#: inside points + rebounds + assists). A market not named here is its own stat.
PARTS = {
    "pass_yds": ("pass",), "pass_att": ("pass",), "pass_cmp": ("pass",), "pass_td": ("pass",), "pass_tds": ("pass",),
    "longest_pass": ("pass",), "pass_int": ("int",),
    "rush_yds": ("rush",), "rush_att": ("rush",), "longest_rush": ("rush",),
    "receptions": ("rec",), "rec_yds": ("rec",), "longest_rec": ("rec",),
    "rush_rec_yds": ("rush", "rec"), "pass_rush_yds": ("pass", "rush"),
    "kick_pts": ("kick",), "fg_made": ("kick",),
    "tackles_ast": ("tackles",), "tackles_solo": ("tackles",),
    # A point's three makings since 14 December 2026: two-point makes, threes, and free throws ("ft"), so field goals
    # made sit inside points as threes do, and free throws made too (the NBA's markets on trial). Every pair of the
    # markets before them relates as it did: "ft" joins each market holding points, and none of them alone.
    "pts": ("pts2", "fg3", "ft"), "fg3m": ("fg3",), "reb": ("reb",), "ast": ("ast",),
    "pra": ("pts2", "fg3", "ft", "reb", "ast"), "pts_reb": ("pts2", "fg3", "ft", "reb"),
    "pts_ast": ("pts2", "fg3", "ft", "ast"),
    "reb_ast": ("reb", "ast"), "stl": ("stl",), "blk": ("blk",), "stocks": ("stl", "blk"), "tov": ("tov",),
    "fgm": ("pts2", "fg3"), "ftm": ("ft",), "stl_blk": ("stl", "blk"),
    "goals": ("goals",), "assists": ("assists",), "points": ("goals", "assists"), "sog": ("sog",),
    "shots": ("sog",), "blocks": ("blocks",), "saves": ("saves",),
    "hits": ("h",), "home_runs": ("xb",), "total_bases": ("h", "xb"), "runs": ("r",), "rbis": ("rbi",),
    "hits_runs_rbis": ("h", "r", "rbi"), "strikeouts": ("k",), "outs": ("outs",),
}
#: Where a post was made, as the page says it, in the order a reader meets them.
WHERE_WORDS = {"report": "Game report", "read": "Game report read", "likely": "Most Likely", "edge": "Edge board",
               "matchup": "Matchup picks", "parlay": "Game report parlay", "overunder": "This page, earlier",
               "longshot": "Long Shots"}
#: Each game's posted tickets (engine/gameparlays): its three-leg and two-leg parlays and its scorer pairs, the legs
#: the Best Parlays and SGPX pages take theirs from.
PARLAY_LISTS = ("threes", "twos", "scorers")
#: The stats' words, for a double-double pick's post (engine/nbadoubles).
CARRY_WORDS = {"pts": "points", "reb": "rebounds", "ast": "assists", "stl": "steals", "blk": "blocks"}
#: A long shot's market as the lines it is over on: an NHL goal scorer (engine/nhl/scorers) on his goals, an MLB home
#: run on his home runs, hits, runs and RBIs (a home run is all four). A sum holding one (points, total bases) is shut
#: by `clash`.
LONGSHOT_STATS = {"anytime_goal": ("goals",), "home_runs": ("home_runs", "hits", "runs", "rbis")}
#: A pick's fields kept from its board row.
ROW_KEYS = ("player", "team", "opponent", "position", "headshot", "market", "market_label", "projection")


def _num(x, default=None):
    return SF._num(x, default)


def side_of(x) -> str | None:
    s = str(x or "").strip().lower()
    return "over" if s in ("over", "o", "yes") else "under" if s in ("under", "u", "no") else None


def _norm(name) -> str:
    from .gameresults import norm
    return norm(name)


def _clamp(x: float) -> float:
    return max(-1.0, min(1.0, x))


def parts(market) -> frozenset:
    m = str(market or "").strip().lower()
    return frozenset(PARTS.get(m) or (m,))


def clash(m1, s1, m2, s2) -> bool:
    """Do two of a player's lines point opposite ways? The same stat on opposite sides, or a part over while a sum
    that holds it is under (a part under and the sum over can both come in, and are left alone)."""
    if not s1 or not s2 or s1 == s2:
        return False
    a, b = parts(m1), parts(m2)
    if a == b:
        return True
    if a < b:
        return s1 == "over"
    if b < a:
        return s2 == "over"
    return False


def _line(x) -> float | None:
    v = _num(x)
    return None if v is None else round(v, 2)


def p_over(row: dict) -> float | None:
    """Our number for the over at the row's line: the row's chance on its own side, turned round for an under."""
    p = _num(row.get("model_prob"), _num(row.get("hit_prob")))
    s = side_of(row.get("side"))
    if p is None or s is None or not 0.0 <= p <= 1.0:
        return None
    return p if s == "over" else 1.0 - p


def price(row: dict, side: str) -> tuple:
    """(odds, book) the best price on ``side`` at the row's own line across its books; the row's own price where no
    quote names the side. (None, None) with no price at all.

    FANDUEL'S OR DRAFTKINGS' WHEREVER EITHER QUOTES IT (engine/odds.MAIN_BOOKS, 8 December 2026), as every shop
    takes it, and never the sharp reference while a book that takes the bet quotes it: this took the longest price
    among every book on the row, the sharp one included."""
    from .odds import is_sharp_book, main_first
    line = _line(row.get("line"))
    key = "over_odds" if side == "over" else "under_odds"
    quotes = []
    for q in row.get("all_lines") or []:
        if not isinstance(q, dict) or _line(q.get("line")) != line:
            continue
        o = _num(q.get(key))
        if o is None or o == 0 or -100 < o < 100:
            continue
        quotes.append((int(o), str(q.get("book") or "")))
    quotes = [x for x in quotes if not is_sharp_book(x[1])] or quotes
    best, book = None, None
    for o, b in main_first(quotes, book=lambda x: x[1]):
        if best is None or o > best:
            best, book = o, b
    if best is None and side_of(row.get("side")) == side:
        o = _num(row.get("odds"))
        if o is not None and o != 0 and not -100 < o < 100:
            best, book = int(o), row.get("book") or ""
    return best, book


def implied(odds) -> float | None:
    from .odds import implied_or_none
    return implied_or_none(odds)


# --- the sims ---------------------------------------------------------------------------------------------------

_SIM_CACHE: dict = {}


def sim_shares(doc: dict | None) -> dict:
    """{(player, market, line): (share over, games decided)} off a kept Sim Games file's ``legs`` (every priced prop
    the game played: ``[player, team, market, line, over bits, push bits]``), pushes left out. {} without them."""
    out: dict = {}
    if not isinstance(doc, dict):
        return out
    try:
        n = int(doc.get("trials") or 0)
    except (TypeError, ValueError):
        return out
    if n <= 0:
        return out
    for row in doc.get("legs") or []:
        try:
            player, market, line, over, push = row[0], row[2], _line(row[3]), row[4], row[5]
            if not player or not market or line is None:
                continue
            o = bin(int.from_bytes(base64.b64decode(over), "little")).count("1") if over else 0
            p = bin(int.from_bytes(base64.b64decode(push), "little")).count("1") if push else 0
        except (TypeError, ValueError, IndexError):
            continue
        decided = n - p
        if decided > 0:
            out.setdefault((_norm(player), str(market).lower(), line), (round(o / decided, 4), decided))
    return out


def game_sims(game: dict, sport: str, full_dir) -> dict:
    """The game's kept Sim Games shares (`sim_shares`), read once a file and again only when it changes."""
    if not game or full_dir is None:
        return {}
    from .simgameboard import file_name
    path = Path(full_dir) / file_name(game, sport)
    try:
        st = path.stat()
    except OSError:
        return {}
    stamp = (st.st_mtime_ns, st.st_size)
    hit = _SIM_CACHE.get(str(path))
    if hit and hit[0] == stamp:
        return hit[1]
    try:
        shares = sim_shares(json.loads(path.read_text()))
    except (OSError, ValueError):
        shares = {}
    _SIM_CACHE[str(path)] = (stamp, shares)
    return shares


# --- what we posted ---------------------------------------------------------------------------------------------

def _words(side: str, line, label: str) -> str:
    ln = _num(line)
    return f"{side.title()}{f' {ln:g}' if ln is not None else ''}{f' {label}' if label else ''}"


def posts(board: dict, sport: str, prev: dict | None = None) -> dict:
    """{player: [{"team", "market", "side", "line", "where", "words"}]}: every side we posted on a player — the game
    reports' bets, reads and parlay legs, the Most Likely board, the Edge board's picks, the matchup picks, the Long
    Shots, and this page's own earlier picks (``prev``, the last file) still to play."""
    out: dict = {}

    def put(r, where, side=None, market=None, line=None, words=None):
        if not isinstance(r, dict) or not r.get("player"):
            return
        mk = str(market or r.get("market") or "").strip().lower()
        s = side or side_of(r.get("side"))
        if not mk or mk in SKIP_MARKETS or s is None:
            return
        ln = r.get("line") if line is None else line
        label = r.get("market_label") or mk
        out.setdefault(_norm(r["player"]), []).append({
            "team": str(r.get("team") or ""), "market": mk, "side": s, "line": _line(ln), "where": where,
            "words": f"{WHERE_WORDS[where]}: {words or _words(s, ln, label)}"})

    for r in board.get("report_bets") or []:
        if isinstance(r, dict) and r.get("kind") != "game":
            put(r, "report")
    lb = board.get("likely_board") or {}
    likely = lb.get("rows") if isinstance(lb, dict) and lb.get("rows") else board.get("most_likely") or []
    for r in likely:
        if SF.showable(r):
            put(r, "likely")
    for r in board.get("recommendations") or []:
        if isinstance(r, dict) and r.get("recommended"):
            put(r, "edge")
    for g in board.get("matchup_picks") or []:
        for r in (g or {}).get("props") or [] if isinstance(g, dict) else []:
            put(r, "matchup")
    for game in (board.get("scan_reads") or {}).values():
        for x in (game or {}).get("players") or [] if isinstance(game, dict) else []:
            if not isinstance(x, dict) or x.get("mixed"):
                continue
            lean = READ_LEAN.get(x.get("read"))
            if not lean:
                continue
            s = "over" if lean > 0 else "under"
            for mk in x.get("lean") or []:
                put(x, "read", side=s, market=mk, line=None,
                    words=f"{READ_WORDS[x['read']]} ({s} on {str(mk).replace('_', ' ')})")
    # A DOUBLE-DOUBLE (TRIPLE-DOUBLE) PICK IS AN OVER ON THE STATS THAT CARRY IT (engine/nbadoubles): ten or more in
    # each, so the under on any of them is shut here, as every other post shuts its other side.
    for r in (board.get("doubles") or {}).get("picks") or []:
        if isinstance(r, dict):
            through = " and ".join(CARRY_WORDS.get(c, c) for c in r.get("carry") or [])
            for st in r.get("carry") or []:
                put(r, "longshot", side="over", market=st, line=9.5,
                    words=f"{str(r.get('market_label') or 'double-double').lower()} through {through}")
    # …AND SO IS EVERY OTHER LONG SHOT WE POST (LONGSHOT_STATS): the board's goal scorers, then its Long Shots list.
    shots = list((board.get("goal_scorers") or {}).get("picks") or []) + list(board.get("long_shots") or [])
    seen = set()
    for r in shots:
        if not isinstance(r, dict) or side_of(r.get("side") or "over") != "over":
            continue
        key = (_norm(r.get("player")), str(r.get("market") or "").strip().lower())
        if key in seen:
            continue
        seen.add(key)
        for st in LONGSHOT_STATS.get(str(r.get("market") or "").strip().lower()) or ():
            put(r, "longshot", side="over", market=st, line=0.5,
                words=str(r.get("market_label") or r.get("market") or "").replace("_", " ").lower())
    # EVERY LEG OF A PARLAY WE POSTED (PARLAY_LISTS): a game report's parlay leg is a side we said as much as its
    # picks are. A scorer leg is its goals (home runs) line: a yes is over on each stat that carries it, a no is under
    # the one it names.
    legs_seen = set()
    for x in (board.get("game_parlays") or {}).get("games") or []:
        for k in PARLAY_LISTS if isinstance(x, dict) else ():
            for t in x.get(k) or []:
                for leg in (t.get("legs") or []) if isinstance(t, dict) else []:
                    if not isinstance(leg, dict) or leg.get("_game_leg") or not leg.get("player"):
                        continue
                    mk, s = str(leg.get("market") or "").strip().lower(), side_of(leg.get("side") or "over")
                    key = (_norm(leg["player"]), mk, s, _line(leg.get("line")))
                    if s is None or key in legs_seen:
                        continue
                    legs_seen.add(key)
                    if mk in LONGSHOT_STATS:
                        for st in LONGSHOT_STATS[mk] if s == "over" else LONGSHOT_STATS[mk][:1]:
                            put(leg, "parlay", side=s, market=st, line=0.5, words=leg_words(leg))
                    else:
                        put(leg, "parlay", words=leg_words(leg))
    for p in (prev or {}).get("picks") or []:
        if isinstance(p, dict) and p.get("sport") == sport:
            put(p, "overunder")
    return out


def leg_words(leg: dict) -> str:
    """A parlay leg as its card says it, without the player's name ("over 4.5 receptions", "not to score a goal")."""
    from .gameparlays import pick_words
    who, said = str(leg.get("player") or ""), pick_words(leg)
    return said[len(who):].strip() if who and said.startswith(who) else said


def open_sides(said: list, team: str, market: str) -> tuple:
    """(the sides still open on this player's ``market``, the posts that fixed them): a side clashing with any post
    is shut; a post on another club's player of the same name is not his."""
    shut: dict = {"over": [], "under": []}
    for p in said or []:
        if p.get("team") and team and p["team"] != team:
            continue
        for s in ("over", "under"):
            if clash(market, s, p["market"], p["side"]):
                shut[s].append(p)
    sides = tuple(s for s in ("over", "under") if not shut[s])
    fixed = shut["under"] if sides == ("over",) else shut["over"] if sides == ("under",) else []
    return sides, fixed


# --- the reads --------------------------------------------------------------------------------------------------

def _pct(p: float) -> str:
    return f"{round(p * 100):d}%"


def lean_ours(row: dict) -> dict | None:
    po = p_over(row)
    if po is None:
        return None
    lean = _clamp((po - 0.5) / OURS_SCALE)
    s = "over" if po >= 0.5 else "under"
    proj = _num(row.get("projection"))
    text = f"{_pct(po if s == 'over' else 1.0 - po)} to go {s} by our number"
    if proj is not None:
        text += f" (projected {proj:g})"
    return {"key": "ours", "lean": lean, "text": text}


def lean_sims(row: dict, shares: dict) -> dict | None:
    got = shares.get((_norm(row.get("player")), str(row.get("market") or "").lower(), _line(row.get("line"))))
    if not got:
        return None
    share, n = got
    s = "over" if share >= 0.5 else "under"
    return {"key": "sims", "lean": _clamp((share - 0.5) / SIMS_SCALE),
            "text": f"{s.title()} in {_pct(share if s == 'over' else 1.0 - share)} of {n:,} sim games"}


def lean_read(row: dict, reads: dict) -> dict | None:
    x = reads.get(_norm(row.get("player")))
    if not isinstance(x, dict) or x.get("mixed"):
        return None
    team = str(row.get("team") or "")
    if x.get("team") and team and str(x["team"]) != team:
        return None
    lean = READ_LEAN.get(x.get("read"))
    if not lean or str(row.get("market") or "").lower() not in [str(m).lower() for m in x.get("lean") or []]:
        return None
    return {"key": "read", "lean": lean, "text": f"The game report reads a {READ_WORDS[x['read']]}"}


def lean_matchup(row: dict) -> dict | None:
    card = row.get("matchup_card")
    if not isinstance(card, dict):
        return None
    try:
        rank, of = int(card.get("rank")), int(card.get("of"))
    except (TypeError, ValueError):
        return None
    if of < 2 or not 1 <= rank <= of:
        return None
    lean = 1.0 - 2.0 * (rank - 1) / (of - 1)
    if card.get("last_season"):
        lean *= LAST_SEASON_MATCHUP
    text = str(card.get("text") or "").strip() or f"{card.get('opponent', '')} rank {rank} of {of}"
    return {"key": "matchup", "lean": _clamp(lean), "text": text}


def lean_form(row: dict) -> dict | None:
    line = _num(row.get("line"))
    vals = [v for v in (_num(x) for x in (row.get("recent_values") or [])[:FORM_GAMES]) if v is not None]
    if line is None:
        return None
    over = sum(1 for v in vals if v > line)
    under = sum(1 for v in vals if v < line)
    n = over + under
    if n < FORM_MIN:
        return None
    share = over / n
    s, k = ("over", over) if share >= 0.5 else ("under", under)
    return {"key": "form", "lean": _clamp((share - 0.5) / FORM_SCALE),
            "text": f"{s.title()} {line:g} in {k} of the last {len(vals)} games"}


def team_totals(board: dict) -> dict:
    """{(game key, team): the points the lines expect the side to score} for every game with a total."""
    out: dict = {}
    for g in SF._games(board):
        total, spread = _num(g.get("total")), _num(g.get("spread"), 0.0)
        if total is None or total <= 0:
            continue
        key = f"{g['away']}@{g['home']}"
        out[(key, g["home"])] = total / 2.0 - spread / 2.0
        out[(key, g["away"])] = total / 2.0 + spread / 2.0
    return out


def lean_script(row: dict, game_key: str, totals: dict, sport: str) -> dict | None:
    if str(row.get("market") or "").lower() not in SCRIPT_MARKETS or len(totals) < SCRIPT_MIN_SIDES:
        return None
    team = str(row.get("team") or "")
    mine = totals.get((game_key, team))
    if mine is None:
        return None
    avg = sum(totals.values()) / len(totals)
    if avg <= 0:
        return None
    rel = mine / avg - 1.0
    if abs(rel) < SCRIPT_MIN_REL:
        return None
    word = SCORE_WORD.get(sport, "points")
    return {"key": "script", "lean": _clamp(rel / SCRIPT_SCALE),
            "text": (f"{team} expected to score {mine:.1f} {word}, {abs(rel):.0%} "
                     f"{'more' if rel >= 0 else 'fewer'} than the average side tonight")}


# --- the call ---------------------------------------------------------------------------------------------------

def judge(sigs: list, sides: tuple) -> dict:
    """The side the reads lean among the open ``sides`` and how they stand on it: ``side`` (None: no lean, or the
    lean is shut), ``for``/``against`` (reads leaning each way), ``share`` (the side's share of the leaning weight),
    ``veto`` (a read arguing hard the other way) and ``score`` (the weighted lean, + over)."""
    voting = [s for s in sigs if abs(s["lean"]) >= VOTE_MIN]
    score = sum(WEIGHT[s["key"]] * s["lean"] for s in voting)
    if len(sides) == 1:
        side = sides[0]
    elif not sides or not voting or score == 0:
        side = None
    else:
        side = "over" if score > 0 else "under"
    out = {"side": side, "score": round(score, 3), "for": 0, "against": 0, "share": 0.0, "veto": False}
    if side is None:
        return out
    sign = 1.0 if side == "over" else -1.0
    w_for = sum(WEIGHT[s["key"]] for s in voting if s["lean"] * sign > 0)
    w_all = sum(WEIGHT[s["key"]] for s in voting)
    out.update({"for": sum(1 for s in voting if s["lean"] * sign > 0),
                "against": sum(1 for s in voting if s["lean"] * sign < 0),
                "share": round(w_for / w_all, 3) if w_all else 0.0,
                "veto": any(s["lean"] * sign <= -VETO for s in voting)})
    return out


def _stop(j: dict, p_side: float | None, odds, book: str = "") -> str:
    """Why a line with a side is not a pick ("" when it is one)."""
    if j["side"] is None:
        return "split"
    if j["veto"]:
        return "a read argues hard the other way"
    if p_side is None or p_side < MIN_OURS:
        return "our number is against it"
    if j["for"] < MIN_FOR:
        return "too few reads"
    if j["share"] < MIN_SHARE:
        return "the reads split"
    if odds is None:
        return "no price on this side"
    if odds < HEAVIEST_PRICE:
        return f"heavier than {HEAVIEST_PRICE}"
    from .odds import takes_main, NOT_MAIN
    if not takes_main(book):
        return NOT_MAIN
    return ""


def status(side, why_not: str) -> str:
    """A line's place on the full list: a pick, a lean (a side short of a pick), split, or held (a listed player)."""
    if not why_not:
        return "pick"
    if why_not.startswith("listed "):
        return "held"
    return "lean" if side and why_not in LEAN_STOPS else "split"


def _tier(j: dict, p_side: float) -> str:
    return ("strong" if j["for"] >= STRONG_FOR and j["share"] >= STRONG_SHARE and p_side >= STRONG_OURS
            else "solid")


def _signal_rows(sigs: list, side: str) -> list:
    """Each read as a card lists it, in SIGNALS order: its label, its lean, the side it leans (None: too faint to
    vote) and whether it agrees with ``side``. The card's "for" counts the ones that agree, of the ones with a side,
    off these same reads (`judge`)."""
    sign = 1.0 if side == "over" else -1.0
    return [dict(s, label=SIGNAL_LABEL[s["key"]], lean=round(s["lean"], 3),
                 side=("over" if s["lean"] > 0 else "under") if abs(s["lean"]) >= VOTE_MIN else None,
                 agrees=s["lean"] * sign >= VOTE_MIN)
            for s in sorted(sigs, key=lambda s: SIGNALS.index(s["key"]))]


def _why_rows(sigs: list, side: str) -> list:
    """The three strongest reads on ``side``, in words."""
    sign = 1.0 if side == "over" else -1.0
    return [s["text"] for s in sorted((s for s in sigs if s["lean"] * sign >= VOTE_MIN),
                                      key=lambda s: -WEIGHT[s["key"]] * abs(s["lean"]))][:3]


def pick_id(sport: str, game: str, date, player, market, line) -> str:
    ln = _line(line)
    return f"{sport}:{game}:{str(date or '')[:10]}:{_norm(player)}:{market}:{'' if ln is None else f'{ln:g}'}"


def league(board: dict, sport: str, now=None, full_dir=None, prev: dict | None = None) -> dict:
    """One league's lines and picks: {"picks": [...], "lines": [...], "pulled": [...], "games": n, "n_lines": n}.
    A pick the last file posted keeps its side (`posts` reads it as a post) and stays on the page until its game
    starts, at today's chance where its line still hangs (``locked``, ``since`` saying what moved); it comes off only
    when the player is listed or another of our posts now takes the other side (``pulled``, with why)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    said = posts(board, sport, prev)
    before = {p.get("id"): p for p in (prev or {}).get("picks") or [] if isinstance(p, dict) and p.get("id")}
    totals = team_totals(board)
    reads_by_game: dict = {}
    for key, game in (board.get("scan_reads") or {}).items():
        if isinstance(game, dict):
            reads_by_game[key] = {_norm(x.get("player")): x for x in game.get("players") or []
                                  if isinstance(x, dict) and x.get("player")}
    sims_by_game: dict = {}
    picks, lines, seen, games, rows = [], [], set(), set(), {}
    # Each line's reads and our over chance this pass, by its id: a pick the last file posted is shown with these,
    # on its own side (`carry`).
    reads_now: dict = {}
    for r in board.get("recommendations") or []:
        if not isinstance(r, dict) or not r.get("player"):
            continue
        market = str(r.get("market") or "").strip().lower()
        line = _line(r.get("line"))
        if not market or market in SKIP_MARKETS or line is None:
            continue
        rows.setdefault((_norm(r["player"]), market), r)
        k = (_norm(r["player"]), market, line)
        if k in seen:
            continue
        g = SF._pick_game(board, r)
        if not g or SF._started(g, now):
            continue
        seen.add(k)
        game_key = f"{g['away']}@{g['home']}"
        games.add(game_key)
        if game_key not in sims_by_game:
            sims_by_game[game_key] = game_sims(g, sport, full_dir)
        sigs = [s for s in (lean_ours(r), lean_sims(r, sims_by_game[game_key]),
                            lean_read(r, reads_by_game.get(game_key) or {}), lean_matchup(r), lean_form(r),
                            lean_script(r, game_key, totals, sport)) if s]
        team = str(r.get("team") or "")
        sides, fixed = open_sides(said.get(_norm(r["player"])) or [], team, market)
        # A first man of a club already in, in its last game: his under alone (engine/stakes, 28 December 2026).
        if r.get("no_over"):
            sides = tuple(s for s in sides if s != "over")
        j = judge(sigs, sides)
        po = p_over(r)
        side = j["side"]
        p_side = None if po is None or side is None else (po if side == "over" else 1.0 - po)
        odds, book = price(r, side) if side else (None, None)
        held = str(r.get("injury_status") or "").strip()
        why_not = (f"listed {held}" if held else "our posts disagree" if not sides else
                   _stop(j, p_side, odds, book or ""))
        pid = pick_id(sport, game_key, g.get("date"), r["player"], market, line)
        reads_now[pid] = (sigs, po)
        lines.append({"sport": sport, "game": game_key, "player": r["player"], "team": team, "market": market,
                      "market_label": r.get("market_label") or market, "line": line, "side": side,
                      "p": None if p_side is None else round(p_side, 4), "for": j["for"], "against": j["against"],
                      "status": status(side, why_not), "id": pid,
                      **({"why_not": why_not} if why_not else {}),
                      # what fixed the side, where a post did (a split under a post says which post held it)
                      **({"fixed_by": [p["words"] for p in fixed if p["where"] != "overunder"][:2]}
                         if fixed and any(p["where"] != "overunder" for p in fixed) else {})})
        if why_not:
            continue
        card = {"id": pid, "sport": sport, "kind": "overunder", "game": game_key, "away": g["away"],
                "home": g["home"], "date": g.get("date"), "kickoff": g.get("kickoff"), "starts_at": SF._starts(g),
                **{f: r[f] for f in ROW_KEYS if r.get(f) not in (None, "", [])},
                "line": line, "side": side, "odds": odds, "book": book, "p": round(p_side, 4),
                "price_p": None if implied(odds) is None else round(implied(odds), 4),
                "tier": _tier(j, p_side), "for": j["for"], "against": j["against"], "share": j["share"],
                "signals": _signal_rows(sigs, side),
                "posted": [p["words"] for p in fixed if p["where"] != "overunder"][:4]}
        card["tier_label"] = TIER_LABEL[card["tier"]]
        card["priced_past"] = card["price_p"] is not None and card["price_p"] > p_side
        old = before.get(pid)
        card["posted_at"] = (old or {}).get("posted_at") or now.strftime("%Y-%m-%dT%H:%M:%SZ")
        card["why"] = _why_rows(sigs, side)
        picks.append(card)
    carried, pulled = carry(board, sport, now, prev, picks, lines, rows, said, reads_now)
    picks += carried
    picks.sort(key=lambda c: (TIERS.index(c["tier"]), -c["for"], -c["share"], -(c.get("p") or 0.0)))
    rank = {"pick": 0, "lean": 1, "split": 2, "held": 3}
    lines.sort(key=lambda x: (x["game"], rank[x["status"]], -(x["p"] or 0.0)))
    return {"picks": picks[:PICKS_PER_LEAGUE], "lines": lines[:LINES_PER_LEAGUE], "pulled": pulled,
            "games": len(games), "n_lines": len(lines)}


def carry(board: dict, sport: str, now, prev: dict | None, picks: list, lines: list, rows: dict,
          said: dict, reads_now: dict | None = None) -> tuple:
    """The last file's picks this pass did not post again, kept on their sides until their games start
    (``locked``; ``since``: what moved), or pulled when the player is listed or another post now takes the other
    side. Returns (carried picks, pulled); the last file's pulled still to play stay pulled."""
    picked = {(_norm(c["player"]), c["market"]) for c in picks}
    line_at = {x["id"]: x for x in lines}
    carried, pulled = [], []
    for old in (prev or {}).get("picks") or []:
        if not isinstance(old, dict) or old.get("sport") != sport or not old.get("player"):
            continue
        key = (_norm(old["player"]), str(old.get("market") or ""))
        if key in picked:
            continue
        g = SF._game_of(board, old.get("away"), old.get("home"), str(old.get("date") or ""),
                        str(old.get("kickoff") or ""))
        if g is None or SF._started(g, now):
            continue
        row = rows.get(key) or {}
        held = str(row.get("injury_status") or "").strip()
        others = [p for p in said.get(key[0]) or [] if p["where"] != "overunder"]
        sides, _fixed = open_sides(others, str(old.get("team") or ""), key[1])
        why = (f"listed {held}" if held else
               "our other posts now disagree with each other" if not sides else
               f"another of our posts now takes the {sides[0]}" if old.get("side") not in sides else "")
        if why:
            pulled.append({k: old.get(k) for k in ("id", "sport", "game", "player", "team", "market", "market_label",
                                                   "line", "side", "odds", "book", "starts_at")} | {"why": why})
            continue
        card = dict(old, locked=True)
        cur = line_at.get(old.get("id"))
        side = str(old.get("side") or "")
        sigs, po = (reads_now or {}).get(old.get("id")) or (None, None)
        if cur is not None and sigs is not None and side in ("over", "under"):
            # TODAY'S READS, COUNTED ON THE PICK'S OWN SIDE (9 December 2026). The count was this pass's and the
            # reads listed under it the posting's, so a card could say "6 of 5 reads on the over": the pass found
            # six reads leaning over, the card still listed the five it was posted with. The count, the share, the
            # list and the reasons now come off the same reads, each on the side the pick holds, and so does our
            # number.
            j = judge(sigs, (side,))
            card.update({"for": j["for"], "against": j["against"], "share": j["share"],
                         "signals": _signal_rows(sigs, side), "why": _why_rows(sigs, side)})
            if po is not None:
                card["p"] = round(po if side == "over" else 1.0 - po, 4)
                card["priced_past"] = card.get("price_p") is not None and card["price_p"] > card["p"]
            card["since"] = cur.get("why_not") or ""
            cur.update({"status": "pick", "locked": True, "side": side, "p": card.get("p"),
                        "for": card["for"], "against": card["against"]})
        elif cur is not None:
            card["since"] = cur.get("why_not") or ""
            cur.update(status="pick", locked=True)
        else:
            card["since"] = "the book has moved this line"
        picked.add(key)
        carried.append(card)
    for old in (prev or {}).get("pulled") or []:
        if not isinstance(old, dict) or old.get("sport") != sport:
            continue
        away, _, home = str(old.get("game") or "").partition("@")
        g = SF._game_of(board, away, home)
        if g is None or SF._started(g, now) or any(p.get("id") == old.get("id") for p in pulled):
            continue
        pulled.append(old)
    return carried, pulled


def build(boards: dict, now=None, full_dir=None, prev: dict | None = None) -> dict:
    """The page from ``{sport: board}`` (a board None or not a dict is a league with nothing to say), the members'
    folder the Sim Games files are kept in, and the last file (``prev``: its picks stay on their sides)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    out = {"generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "leagues": [], "picks": [], "lines": [],
           "pulled": [], "missing": [],
           # EVERY LEAGUE THE PASS WAS HANDED, whether anything came of it: without this a league weighed and found
           # empty and a league whose board never arrived look identical on the heartbeat (see `leagues` below).
           "weighed": [s for s in LEAGUES if s in boards]}
    for sport in LEAGUES:
        if sport not in boards:
            continue
        board = boards.get(sport)
        if not isinstance(board, dict) or not board:
            out["missing"].append(sport)
            continue
        try:
            got = league(board, sport, now, full_dir, prev)
        except Exception as exc:                             # noqa: BLE001 — one board must not cost the rest
            out["missing"].append(sport)
            out.setdefault("errors", {})[sport] = f"{type(exc).__name__}: {exc}"[:200]
            continue
        # A LEAGUE WAITING ON ITS PRICES IS STILL ON THE PAGE (10 December 2026): a board carries its whole slate
        # hours before a book quotes one player line — college basketball's and hockey's land through the afternoon,
        # long after the 06:00 build — and dropping the league here cost two things. The reader's empty tab lost the
        # one sentence it was written to say, because `renderProps` reads `lg.next_game` off this list and no league
        # with nothing to show was ever in it ("The next game starts … Its lines land here, read and called, as the
        # board prices them."). And the heartbeat could not tell a league weighed and empty from one whose board
        # never reached the page, so the nightly live check read every quiet morning as "the Over/Under page has no
        # cbb, nhl board in it" — the report that cries wolf is the one Ethan stops reading. The Simplified View's
        # feed has listed a league on its next game since it was written (simplefeed.build); this page does the same.
        nxt = SF._next_game(board, now)
        if got["picks"] or got["lines"] or nxt:
            out["leagues"].append({"sport": sport, "label": LABEL[sport], "short": SHORT[sport],
                                   "n_picks": len(got["picks"]), "n_lines": got["n_lines"],
                                   "n_strong": sum(1 for p in got["picks"] if p["tier"] == "strong"),
                                   "games": got["games"], "next_game": nxt,
                                   # the board's own day, the key its book settles on (a week label in the NFL)
                                   "board_date": str(board.get("date") or "")})
        out["picks"].extend(got["picks"])
        out["lines"].extend(got["lines"])
        out["pulled"].extend(got["pulled"])
    if not out["missing"]:
        out.pop("missing")
    return out


def summary(page: dict) -> str:
    """One line for the cycle's log: each league's picks of its lines."""
    parts_ = [f"{x['short']} {x['n_picks']}/{x['n_lines']}" for x in (page or {}).get("leagues") or []]
    miss = (page or {}).get("missing") or []
    return ("over/under: " + (", ".join(parts_) or "nothing to show")
            + (f" (no board: {', '.join(miss)})" if miss else ""))


def census(page: dict) -> dict:
    """The page counted for the heartbeat: when it was written, each league's [picks, lines], every league the pass
    was handed a board for, and the leagues whose board could not be read. No picks, no names."""
    page = page or {}
    out = {"at": page.get("generated_at"),
           "leagues": {x["sport"]: [x["n_picks"], x["n_lines"]] for x in page.get("leagues") or []}}
    if page.get("weighed"):
        out["weighed"] = list(page["weighed"])
    if page.get("missing"):
        out["missing"] = list(page["missing"])
    if page.get("errors"):
        out["errors"] = {k: str(v).split(":", 1)[0] for k, v in page["errors"].items()}
    return out


# --- the record ---------------------------------------------------------------------------------------------------
#: THE PAGE'S OWN BOOK on the Record page (7 December 2026; Ethan: "new features needs too use all of our data and
#: wrap into everything"): every pick the page posts, journaled the Most Likely way under its own name, a flat 0.1
#: unit on paper, graded off the box score like the rest. A lens on picks other books may hold too, so it is in no
#: headline and no other book's total; the Record page draws it on its own, by tier.
CATEGORY = "overunder"
GRADE_WORDS = {"strong": "Over/Under: Strong", "solid": "Over/Under: Solid"}


def journal(conn, page: dict) -> int:
    """Every pick on the page journaled under CATEGORY (ledger.log_most_likely: one row a pick, a game under way
    passed by, a pick needs a real price), each league on its own and each tier under its own label. Returns rows
    written."""
    from . import ledger
    picks = [p for p in (page or {}).get("picks") or [] if isinstance(p, dict) and p.get("player")]
    # THE NFL SETTLES ON ITS WEEK (ledger.log_most_likely: a football row is dated by the board's week label, every
    # other league's by its game's day), so each league's rows carry its board's own day as the book's date.
    on = {x.get("sport"): x.get("board_date") for x in (page or {}).get("leagues") or [] if isinstance(x, dict)}
    n = 0
    for sport in sorted({str(p.get("sport") or "") for p in picks} - {""}):
        mine = [p for p in picks if p.get("sport") == sport]
        games, seen = [], set()
        for p in mine:
            k = (p.get("away"), p.get("home"), p.get("date"))
            if p.get("home") and p.get("away") and k not in seen:
                seen.add(k)
                games.append({"home": p["home"], "away": p["away"], "date": p.get("date"),
                              "kickoff": p.get("kickoff")})
        for tier, label in GRADE_WORDS.items():
            rows = [{"player": p["player"], "team": p.get("team"), "market": p.get("market"),
                     "side": str(p.get("side") or "").upper(), "line": p.get("line"), "odds": p.get("odds"),
                     "book": p.get("book") or "", "model_prob": p.get("p"), "hit_prob": p.get("p"),
                     "projection": p.get("projection"), "game_date": p.get("date"),
                     "game_kickoff": p.get("kickoff"), "game": p.get("game")}
                    for p in mine if p.get("tier") == tier]
            if rows:
                n += ledger.log_most_likely(conn, {"sport": sport,
                                                   "date": on.get(sport) or rows[0].get("game_date") or "",
                                                   "games": games, "most_likely": rows},
                                            depth=None, category=CATEGORY, grade_label=label)
    return n
