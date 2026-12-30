"""THE SIMPLIFIED VIEW'S FEED: every league's best parlays and picks, on one scrolling list.

Ethan, 7 December 2026: "We can have a mode called Kelly's Book Simplified View and Kelly's Book Advanced View.
Kind of think of Coinbase and Coinbase Advanced, how it's the same app but two different views ... How the site
looks right now can be the Kelly's Book Advanced View, and then we can add a more simplified view for the site,
which would be just being able to scroll up and down kind of like Instagram, and it will be a feed with the best
parlays and picks listed at the top, and then you can scroll down and look at it'll be all sports included. So we
could have the best NFL parlay and best NHL parlay in the same spot up top, and you scroll through kind of like a
feed to find the best picks and parlays."

WHAT IT READS. Each league's board as a member's page reads it (gate.board_source: the full private copy), at the
end of the refresh cycle (launch._write_simple_feed), after every board has had its turn, as the day's top pick
is. Nothing here prices or re-ranks inside a league: a league's parlays keep the order its Best Parlays page gives
them (engine/gameparlays.rank_parlays: tier, then our chance), and its picks the order its Most Likely board gives
them (engine/likelyboard.build: tier, the matchup, then our chance). One phone fetch of a few dozen kilobytes
instead of seven boards of megabytes each.

WHAT A LEAGUE PUTS ON THE FEED.
  * SGPX: its posted SGPX tickets still to play, best first (SGPX_PER_LEAGUE, `sgpx`), ahead of its report parlays.
  * Parlays: the posted report tickets still to play, the two-leg, three-leg and scorer-pair lists woven tier by
    tier (a Top two-leg, a Top three-leg, a Top scorer pair, then the next of each), so the best of each kind sits
    near the top rather than every two-leg ticket before the first three-leg one.
  * Picks: the Most Likely board's rows still to play that its page shows as picks: at its bar (MIN_PROB, or a
    touchdown the matchup backs), no heavier than its price cap (HEAVIEST_PRICE), not a reserve or a lean.
  A game under way or over leaves both lists (gameparlays.game_started), as it leaves every board.

THE FILE. web/data/simple_feed.json through gate.publish. `leagues` (each league's counts, its next game and when
its next parlays post) is free; `parlays` and `picks` are paid keys everywhere (gate.PAID_KEYS), so a reader
without a plan is told how many there are and sees none of them. The page (web/js/simple.js) weaves the lists
into one feed: each league's best parlay at the top, then each league's best pick, then the rest in rounds.

Never raises: a board it cannot read adds nothing and is named in `missing`.
"""
from __future__ import annotations

import datetime as dt

#: The leagues, in the order the site's league row lists them (web/index.html .sportbar).
LEAGUES = ("nfl", "cfb", "mlb", "nba", "cbb", "wnba", "nhl")
LABEL = {"nfl": "NFL", "cfb": "College football", "mlb": "MLB", "nba": "NBA", "cbb": "College basketball",
         "wnba": "WNBA", "nhl": "NHL"}
SHORT = {"nfl": "NFL", "cfb": "CFB", "mlb": "MLB", "nba": "NBA", "cbb": "NCAAB", "wnba": "WNBA", "nhl": "NHL"}
#: A league's parlays and picks on the feed, best first.
PARLAYS_PER_LEAGUE = 10
PICKS_PER_LEAGUE = 12
#: The Most Likely page's own bars (web/js/app.js LIKELY_MIN_PROB, LIKELY_HEAVIEST_PRICE): a row under either is
#: not on that page's list, so it is not on the feed.
MIN_PROB = 0.55
HEAVIEST_PRICE = -250
TIERS = ("top", "strong", "look")
PARLAY_TIER = {"top": "Top parlay", "strong": "Strong", "look": "Worth a look"}
PICK_TIER = {"top": "Top pick", "strong": "Strong", "look": "Worth a look"}
#: The kinds of ticket, woven in this order inside a tier.
KINDS = ("twos", "threes", "scorers")
#: A leg's or a pick's reasons kept, and the longest reason kept whole.
WHY_LINES = 2
WHY_CHARS = 180
#: A leg's fields the card draws (the ticket's own leg rows carry many more).
LEG_KEYS = ("player", "team", "opponent", "position", "market", "market_label", "side", "line", "odds", "book",
            "headshot", "bet_link", "bet_link_kind", "bet_links")
#: A pick's fields the card draws.
PICK_KEYS = ("player", "team", "opponent", "position", "market", "market_label", "side", "line", "odds", "book",
             "headshot", "kind", "lane", "pick_label", "matchup", "home", "away", "bet_link", "bet_link_kind",
             "bet_links", "game_date", "kickoff", "backed_note", "locked")


def _scorer_title(sport: str) -> str:
    return ("Touchdown pair" if sport in ("nfl", "cfb") else "Goal-scorer pair" if sport == "nhl"
            else "Scorer pair")


def _title(kind: str, sport: str) -> str:
    return {"twos": "Two-leg parlay", "threes": "Three-leg parlay"}.get(kind) or _scorer_title(sport)


def _num(x, default=None):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return default
    return v if v == v else default


def _why(lines) -> list:
    out = []
    for t in lines or []:
        s = str(t or "").strip()
        if not s:
            continue
        out.append(s if len(s) <= WHY_CHARS else s[:WHY_CHARS - 1].rstrip() + "…")
        if len(out) >= WHY_LINES:
            break
    return out


def _starts(g: dict) -> str | None:
    """A game's start as an ISO instant in UTC, or None."""
    from .gameparlays import game_start
    t = game_start(g or {})
    return t.strftime("%Y-%m-%dT%H:%M:%SZ") if t else None


def _games(board: dict) -> list:
    return [g for g in (board or {}).get("games") or [] if isinstance(g, dict) and g.get("away") and g.get("home")]


def _game_of(board: dict, away: str, home: str, date: str = "", kickoff: str = "") -> dict | None:
    same = [g for g in _games(board) if g.get("away") == away and g.get("home") == home]
    if len(same) > 1 and (date or kickoff):
        for g in same:
            if (not date or str(g.get("date") or "")[:10] == str(date)[:10]) and (not kickoff
                                                                                   or g.get("kickoff") == kickoff):
                return g
    return same[0] if same else None


def _started(g: dict | None, now) -> bool:
    """Under way or over: the board's live state or its own clock (gameparlays.game_started, which reads a clock
    only inside the in-play window), or simply past its start, however long ago (a board whose live state lags)."""
    if not g:
        return False
    from .gameparlays import game_start, game_started
    aware = now if now.tzinfo else now.replace(tzinfo=dt.timezone.utc)
    if game_started(g, aware.astimezone(dt.timezone.utc).replace(tzinfo=None)):
        return True
    t = game_start(g)
    return bool(t and t <= aware)


def _leg(l: dict) -> dict:
    out = {k: l[k] for k in LEG_KEYS if l.get(k) not in (None, "", [])}
    p, own = _num(l.get("p")), _num(l.get("p_own"))
    if p is not None:
        out["p"] = round(p, 4)
        # A ticket counts a leg at the lower of our chance and the book's (gameparlays `book_capped`): 69% on the ticket and
        # 73% on the same bet's own card, one after the other on this page (30 December 2026). The page says why.
        if own is not None:
            out["own"] = round(own, 4)
    why = _why(l.get("why") if isinstance(l.get("why"), list) else [l.get("why")])
    if why:
        out["why"] = why[:1]
    return out


def parlays(board: dict, sport: str, now=None) -> list:
    """The league's posted report tickets still to play, best first: each kind in its own ranked order, woven tier
    by tier (KINDS). Each card names its game, its legs, our chance of the whole ticket, its tier and the book that
    has it whole."""
    gp = (board or {}).get("game_parlays") or {}
    ranked = gp.get("ranked") or {}
    entries = gp.get("games") or []
    streams: dict = {}
    for kind in KINDS:
        rows = []
        for e in ranked.get(kind) or []:
            if not isinstance(e, dict):
                continue
            gi, i = e.get("gi"), e.get("i")
            x = entries[gi] if isinstance(gi, int) and 0 <= gi < len(entries) else None
            if not isinstance(x, dict) or f"{x.get('away')}@{x.get('home')}" != e.get("game"):
                x = next((y for y in entries if isinstance(y, dict)
                          and f"{y.get('away')}@{y.get('home')}" == e.get("game")), None)
            if not isinstance(x, dict) or x.get("kept"):
                continue
            tickets = x.get(kind) or []
            t = tickets[i] if isinstance(i, int) and 0 <= i < len(tickets) else None
            if not isinstance(t, dict) or len(t.get("legs") or []) < 2 or (t.get("one_book") or {}).get("gone"):
                continue
            g = _game_of(board, x.get("away"), x.get("home"), x.get("date") or "", x.get("kickoff") or "")
            if _started(g or x, now):
                continue
            tier = e.get("tier") if e.get("tier") in TIERS else "look"
            ob = t.get("one_book") or {}
            card = {"sport": sport, "kind": "parlay", "type": kind, "title": ("Three-leg touchdown parlay" if kind == "scorers" and len(t["legs"]) == 3
                                                                     else _title(kind, sport)), "tier": tier,
                    "tier_label": PARLAY_TIER[tier], "game": e.get("game"), "away": x.get("away"),
                    "home": x.get("home"), "date": (g or x).get("date"), "kickoff": (g or x).get("kickoff"),
                    "starts_at": _starts(g or x), "joint": round(_num(t.get("joint"), 0.0), 4),
                    "legs": [_leg(l) for l in t.get("legs") or [] if isinstance(l, dict)]}
            for k in ("take_words", "fair_words", "class"):
                if t.get(k):
                    card[k] = t[k]
            if ob.get("book"):
                card["book"] = ob["book"]
            if ob.get("words"):
                card["book_words"] = ob["words"]
            if t.get("mains"):
                card["mains"] = t["mains"]
            if x.get("posted_at"):                  # the page says what the injury report has said of its men since
                card["posted_at"] = x["posted_at"]
            card["id"] = f"{sport}:{kind}:{card['game']}:{(g or x).get('date') or ''}:{i}"
            rows.append(card)
        streams[kind] = rows
    out: list = []
    for tier in TIERS:
        lanes = [[c for c in streams.get(k) or [] if c["tier"] == tier] for k in KINDS]
        while any(lanes):
            for lane in lanes:
                if lane:
                    out.append(lane.pop(0))
    return out[:PARLAYS_PER_LEAGUE]


#: SGPX ON THE FEED (8 December 2026; Ethan: "for the simplified view, we should also be showing the same game parlay
#: X's as well ... those are clearly the ones that do the best with our record, is those and the other parlays. So we
#: want to prioritize those for the users"). Each league's posted SGPX tickets still to play, two-leg and three-leg,
#: props and scorers, ranked as the Best Parlays page ranks them (web/js/bestparlays.js bpSgpxRows: a ticket FanDuel or
#: DraftKings has whole first, then our chance of the whole ticket), one ticket once however many slots carry it. A
#: ticket leaves when its first game starts (no book takes a new bet on a game under way) or when a leg's number is on
#: no book now. They ride in `parlays` (paid), typed "sgpx", each leg with its game; the page leads each league with
#: its best one, ahead of its best report parlay (web/js/simple.js sfOrder).
SGPX_PER_LEAGUE = 6
SGPX_KINDS = ("props2", "props", "tds2", "tds")


def sgpx(board: dict, sport: str, now=None) -> list:
    """The league's posted SGPX tickets still to play, best first (see SGPX_PER_LEAGUE)."""
    from .odds import takes_main
    from .sgpx import title_of
    now = now or dt.datetime.now(dt.timezone.utc)
    ranked, seen = [], set()
    for e in ((board or {}).get("sgpx") or {}).get("slots") or []:
        if not isinstance(e, dict) or not e.get("posted_at"):
            continue
        for k in SGPX_KINDS:
            for i, t in enumerate(e.get(k) or []):
                legs = [l for l in (t or {}).get("legs") or [] if isinstance(l, dict)] if isinstance(t, dict) else []
                ob = (t.get("one_book") or {}) if isinstance(t, dict) else {}
                if len(legs) < 2 or ob.get("gone"):
                    continue
                key = tuple(sorted((str(l.get("player")), str(l.get("market")), str(l.get("side")).upper(),
                                    str(l.get("line"))) for l in legs))
                if key in seen:
                    continue
                games, starts, late = [], [], False
                for l in legs:
                    gk = str(l.get("sgpx_game") or "")
                    away, _, home = gk.partition("@")
                    g = _game_of(board, away, home) if away and home else None
                    if _started(g, now):
                        late = True
                        break
                    if gk and gk not in games:
                        games.append(gk)
                    at = _starts(g) if g else None
                    if at:
                        starts.append(at)
                if late:
                    continue
                seen.add(key)
                joint = round(_num(t.get("joint"), 0.0), 4)
                card = {"sport": sport, "kind": "parlay", "type": "sgpx", "sgpx_kind": k,
                        "title": title_of(k, bool(e.get("day")), sport), "tier": "sgpx", "tier_label": "SGPX",
                        "games": games, "starts_at": min(starts) if starts else None, "joint": joint,
                        "legs": [dict(_leg(l), **({"game": l["sgpx_game"]} if l.get("sgpx_game") else {}))
                                 for l in legs]}
                for f in ("take_words", "fair_words"):
                    if t.get(f):
                        card[f] = t[f]
                if ob.get("book"):
                    card["book"] = ob["book"]
                if ob.get("words"):
                    card["book_words"] = ob["words"]
                if t.get("mains"):
                    card["mains"] = t["mains"]
                card["posted_at"] = t.get("posted_at") or e["posted_at"]
                card["id"] = f"{sport}:sgpx:{e.get('key') or ''}:{k}:{i}"
                whole = bool(ob.get("book")) and takes_main(ob["book"])
                ranked.append(((0 if whole else 1, -joint), card))
    ranked.sort(key=lambda x: x[0])
    return [c for _, c in ranked][:SGPX_PER_LEAGUE]


def _pick_game(board: dict, r: dict) -> dict | None:
    """A Most Likely row's game on the board: its own clubs where it names them, else the player's club."""
    away, home = r.get("away"), r.get("home")
    date = str(r.get("game_date") or r.get("date") or "")
    if away and home:
        g = _game_of(board, away, home, date if len(date) == 10 else "")
        if g:
            return g
    team = r.get("team")
    if not team:
        return None
    games = [g for g in _games(board) if team in (g.get("home"), g.get("away"))]
    if len(games) > 1 and len(date) == 10:
        games = [g for g in games if str(g.get("date") or "")[:10] == date] or games
    return games[0] if games else None


def showable(r: dict) -> bool:
    """A Most Likely row its page lists as a pick: locked rows always (posted, kept as posted until the game),
    otherwise at the bar (or a touchdown the matchup backs), no heavier than the price cap, not a reserve or lean."""
    if not isinstance(r, dict) or not r.get("player"):
        return False
    if r.get("reserve") or r.get("ranked") is False:
        return False
    p = _num(r.get("model_prob"))
    if p is None:
        return False
    if r.get("locked"):
        return p >= MIN_PROB
    if p < MIN_PROB and not r.get("backed_note"):
        return False
    odds = _num(r.get("odds"))
    return odds is None or odds >= HEAVIEST_PRICE


def picks(board: dict, sport: str, now=None) -> list:
    """The league's Most Likely picks still to play, in the board's own order (tier, the matchup, our chance)."""
    lb = (board or {}).get("likely_board") or {}
    rows = lb.get("rows") if isinstance(lb, dict) and lb.get("rows") else (board or {}).get("most_likely") or []
    out: list = []
    seen: set = set()
    for r in rows:
        if not showable(r):
            continue
        g = _pick_game(board, r)
        if _started(g, now):
            continue
        key = (r.get("player"), r.get("market"), str(r.get("side") or "").lower(), r.get("line"))
        if key in seen:
            continue
        seen.add(key)
        tier = r.get("tier") if r.get("tier") in TIERS else "look"
        card = {"sport": sport, "kind": "pick", "tier": tier, "tier_label": PICK_TIER[tier],
                **{k: r[k] for k in PICK_KEYS if r.get(k) not in (None, "", [])},
                "p": round(_num(r.get("model_prob"), 0.0), 4)}
        if g:
            card.update({"game": f"{g['away']}@{g['home']}", "away": g["away"], "home": g["home"],
                         "date": g.get("date"), "kickoff": g.get("kickoff"), "starts_at": _starts(g)})
        why = _why(r.get("case_lines") or r.get("reasons") or [])
        if why:
            card["why"] = why
        card["id"] = f"{sport}:pick:{r.get('player')}:{r.get('market')}:{card.get('side', '')}:{r.get('line')}"
        out.append(card)
        if len(out) >= PICKS_PER_LEAGUE:
            break
    return out


#: THE OVER/UNDER PAGE'S STRONG PICKS ON THE FEED (8 December 2026; engine/overunder). Ethan: "new features needs
#: too use all of our data and wrap into everything". Its Strong tier only, at most OU_PER_LEAGUE a league, every
#: OU_EVERY-th card among the league's Most Likely picks. The page is written right after the feed, off the same
#: boards (launch._write_over_under), so the feed reads the copy before: a pick is shown only while its player still
#: has that market on this board and is not listed, and its game has not started. One the Most Likely list already
#: has for the player and market is not shown twice (the page never takes the side against it).
OU_PER_LEAGUE = 4
OU_EVERY = 3
OU_TIERS = ("strong",)
OU_TIER_LABEL = "Over/Under: Strong"


def ou_picks(board: dict, sport: str, page: dict | None, now=None, taken=()) -> list:
    """The Over/Under page's Strong picks for this league still to play (see OU_PER_LEAGUE), as feed cards."""
    from . import overunder as _ou                       # here, not at the top: overunder reads this module
    rows: dict = {}
    for r in (board or {}).get("recommendations") or []:
        if isinstance(r, dict) and r.get("player"):
            rows.setdefault((_ou._norm(r["player"]), str(r.get("market") or "").strip().lower()), r)
    have = {(_ou._norm(a), str(m or "").lower()) for a, m in taken}
    out: list = []
    for p in (page or {}).get("picks") or []:
        if not isinstance(p, dict) or p.get("sport") != sport or p.get("tier") not in OU_TIERS or not p.get("player"):
            continue
        key = (_ou._norm(p["player"]), str(p.get("market") or "").lower())
        row = rows.get(key)
        if key in have or row is None or str(row.get("injury_status") or "").strip():
            continue
        g = _game_of(board, p.get("away"), p.get("home"), str(p.get("date") or ""))
        if not g or _started(g, now):
            continue
        have.add(key)
        card = {"sport": sport, "kind": "overunder", "tier": "strong", "tier_label": OU_TIER_LABEL,
                **{k: p[k] for k in PICK_KEYS if p.get(k) not in (None, "", [])},
                "p": round(_num(p.get("p"), 0.0), 4),
                "game": f"{g['away']}@{g['home']}", "away": g["away"], "home": g["home"], "date": g.get("date"),
                "kickoff": g.get("kickoff"), "starts_at": _starts(g)}
        why = _why(p.get("why") or [])
        if why:
            card["why"] = why
        card["id"] = f"{sport}:ou:{p['player']}:{p.get('market')}:{p.get('side', '')}:{p.get('line')}"
        out.append(card)
        if len(out) >= OU_PER_LEAGUE:
            break
    return out


def weave(picks_: list, extra: list, every: int = OU_EVERY) -> list:
    """``extra`` among ``picks_``: every ``every``-th card, the rest after."""
    out, extra = [], list(extra)
    for c in picks_:
        out.append(c)
        if extra and len(out) % every == every - 1:
            out.append(extra.pop(0))
    return out + extra


def _next_game(board: dict, now) -> str | None:
    ahead = []
    for g in _games(board):
        if _started(g, now):
            continue
        t = _starts(g)
        if t:
            ahead.append(t)
    return min(ahead) if ahead else None


def build(boards: dict, now=None, overunder: dict | None = None) -> dict:
    """The feed from ``{sport: board}`` (a board None or not a dict is a league with nothing to say) and the Over/Under
    page's last copy (``overunder``: its Strong picks join each league's picks, see OU_PER_LEAGUE)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    out = {"generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "leagues": [], "parlays": [], "picks": [],
           "missing": [],
           # EVERY LEAGUE THE PASS WAS HANDED, whether anything came of it (see overunder.build): a league listed
           # below only once it has a parlay, a pick or a game still to come, so once its last game starts it drops
           # off, and without this the heartbeat reads that late hour as a board that never arrived.
           "weighed": [s for s in LEAGUES if s in boards]}
    for sport in LEAGUES:
        if sport not in boards:
            continue
        board = boards.get(sport)
        if not isinstance(board, dict) or not board:
            out["missing"].append(sport)
            continue
        try:
            sg = sgpx(board, sport, now)
            ps = sg + parlays(board, sport, now)
            ks = picks(board, sport, now)
            ou = ou_picks(board, sport, overunder, now, [(c.get("player"), c.get("market")) for c in ks]) \
                if overunder else []
            ks = weave(ks, ou)
        except Exception as exc:                             # noqa: BLE001 — one board must not cost the rest
            out["missing"].append(sport)
            out.setdefault("errors", {})[sport] = f"{type(exc).__name__}: {exc}"[:200]
            continue
        ranked = ((board.get("game_parlays") or {}).get("ranked") or {})
        league = {"sport": sport, "label": LABEL[sport], "short": SHORT[sport], "n_parlays": len(ps),
                  "n_picks": len(ks), "next_game": _next_game(board, now)}
        if sg:
            league["n_sgpx"] = len(sg)
        if ou:
            league["n_overunder"] = len(ou)
        if ranked.get("next_post"):
            league["next_post"] = ranked["next_post"]
            league["parlays_waiting"] = int((ranked.get("left_off") or {}).get("waiting") or 0)
        if ps or ks or league["next_game"]:
            out["leagues"].append(league)
        out["parlays"].extend(ps)
        out["picks"].extend(ks)
    if not out["missing"]:
        out.pop("missing")
    return out


def summary(feed: dict) -> str:
    """One line for the cycle's log: each league's parlays and picks."""
    parts = [f"{x['short']} {x['n_parlays']}+{x['n_picks']}" for x in (feed or {}).get("leagues") or []]
    miss = (feed or {}).get("missing") or []
    return ("simple feed: " + (", ".join(parts) or "nothing to show")
            + (f" (no board: {', '.join(miss)})" if miss else ""))


def census(feed: dict) -> dict:
    """The feed counted for the heartbeat: when it was written, each league's [parlays, picks], every league the
    pass was handed a board for, and the leagues whose board could not be read (with the error's name where building
    one raised). No picks, no names."""
    feed = feed or {}
    out = {"at": feed.get("generated_at"),
           "leagues": {x["sport"]: [x["n_parlays"], x["n_picks"]] for x in feed.get("leagues") or []}}
    if feed.get("weighed"):
        out["weighed"] = list(feed["weighed"])
    if feed.get("missing"):
        out["missing"] = list(feed["missing"])
    if feed.get("errors"):
        out["errors"] = {k: str(v).split(":", 1)[0] for k, v in feed["errors"].items()}
    return out
