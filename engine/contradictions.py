"""Does the board contradict itself? — every NFL board read across all its parts.

    python3 -m engine.contradictions                 # the published NFL board
    python3 -m engine.contradictions --sport cfb
    python3 -m engine.contradictions --sport nba     # or wnba
    python3 -m engine.contradictions --file path/to/board.json

Ethan, 2026-10-06: "I feel like we have a lot of contradictions in our
picks and the data and what we are saying so we need to check all of
that now."

One board is several makers: the Edge picks, the Most Likely list, the one
board, each game's plan (plays that fit, plays to avoid), the matchup
picks and the player reads. Each is checked on its own elsewhere
(engine/boardlint). Nothing checked them AGAINST EACH OTHER, which is
where a reader sees a contradiction: an over on one board and an under on
another, a play listed to avoid that another board posts, one prop with
two different chances, a reason printed under a pick that argues the
other way.

Every check is a question a reader would ask, and each finding names the
rows. A finding is not always a bug — an over at one line and an under at
a higher line is a window, not a contradiction, and is not flagged — but
every one is a thing the page says that a reader cannot square.

Reads the private board copy (gate.board_source), as boardlint does: the
public copy has the picks stripped and would read clean.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: The boards it reads. Basketball joined 2026-10-20, when the NBA board
#: grew the same makers (player reads leaning Most Likely, matchup picks
#: beside the Edge picks and the one board) and so the same ways to argue
#: with itself.
FILES = {"nfl": "recommendations.json", "cfb": "cfb.json", "nba": "nba.json", "wnba": "wnba.json",
         "cbb": "cbb.json"}

#: Two chances for the same prop, side and line, further apart than this,
#: are two numbers for one bet.
PROB_GAP = 0.05
#: A projection this far off the Edge row's for the same prop is a second
#: number for one player.
PROJ_GAP = 0.05
#: An under on a count line this small, projected this little above it, is
#: the count's skew, not a contradiction (check 5).
SKEW_LINE, SKEW_GAP = 4.5, 0.5
#: Statuses that mean he is not playing (or not expected to): football's,
#: then the basketball injury report's own words (nba_build.OUT_STATUSES).
OUT = {"OUT", "IR", "DOUBTFUL", "SUSPENDED", "PUP", "NFI",
       "SUSPENSION", "INJURED RESERVE", "OUT FOR SEASON", "INACTIVE", "NOT WITH TEAM"}


def _side(v) -> str:
    s = str(v or "").strip().lower()
    return "over" if s in ("over", "yes") else "under" if s in ("under", "no") else s


def _f(v):
    try:
        return None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None


def _p(r: dict):
    return _f(r.get("model_prob") if r.get("model_prob") is not None else r.get("hit_prob"))


#: How a report's card and a ticket say that a pick goes against our read on its player (gameparlays.
#: read_against_words: "... goes against this report's tough matchup for Diggs", "our report's" on an SGPX ticket).
SAID_AGAINST = " goes against "


def _said_on_ticket(leg: dict, t: dict) -> bool:
    """Does the ticket say that this leg of it goes against our read on the player?"""
    from .gameparlays import pick_words
    words = pick_words(leg) + SAID_AGAINST
    return any(str(c).startswith(words) for c in t.get("caveats") or [])


def _said_on_cards(d: dict) -> set:
    """{(game, pick)}: each report pick whose card says that it goes against our read on the player
    (gamereport.card_why), by the report's game and the pick's key (reportbets.key)."""
    from .reportbets import key
    out = set()
    for r in d.get("game_reports") or []:
        for s in (r.get("sections") or []) if isinstance(r, dict) else []:
            for b in (s.get("blocks") or []) if isinstance(s, dict) else []:
                for it in (b.get("items") or []) if isinstance(b, dict) else []:
                    if isinstance(it, dict) and isinstance(it.get("bet"), dict) and any(
                            SAID_AGAINST in str(w) for w in it.get("why") or []):
                        out.add((r.get("game") or f"{r.get('away')}@{r.get('home')}", key(it["bet"])))
    return out


def under_way(d: dict, now: _dt.datetime) -> set:
    """The board's games that have started ("AWAY@HOME"): a report, its picks and its tickets are then the ones from
    before the start (engine/reportkeep), beside reads the board has made again since."""
    from .reportkeep import started
    stamp = now.isoformat(timespec="seconds")
    kept = list(d.get("game_reports") or []) + list((d.get("game_parlays") or {}).get("games") or [])
    return {f"{g.get('away')}@{g.get('home')}" for g in d.get("games") or [] if started(g, stamp)} | {
        f"{x.get('away')}@{x.get('home')}" for x in kept if isinstance(x, dict) and x.get("kept")}


def entries(d: dict) -> list[dict]:
    """Every posted player pick on the board, from every maker, in one shape:
    {board, player, team, market, side, line, prob, projection, row}, a report's pick and a ticket's leg with its game
    ("AWAY@HOME") and whether the page says there that it goes against our read (``said``)."""
    out = []

    def add(board, r, prob=None, game="", said=False):
        if not isinstance(r, dict) or not r.get("player") or r.get("kind") == "game":
            return
        out.append({"board": board, "player": r.get("player"), "team": r.get("team"),
                    "market": r.get("market"), "side": _side(r.get("side")), "line": _f(r.get("line")),
                    "prob": _p(r) if prob is None else prob, "projection": _f(r.get("projection")),
                    "row": r, "game": game, "said": said})

    for r in d.get("recommendations") or []:
        if r.get("recommended"):
            add("Edge", r)
    for r in d.get("most_likely") or []:
        add("Most Likely", r)
    for r in ((d.get("likely_board") or {}).get("rows")) or []:
        add("One board", r)
    for m in d.get("matchup_picks") or []:
        for r in (m.get("td") or []) + (m.get("props") or []):
            add("Matchup picks", r)
    for p in d.get("game_plans") or []:
        for st in p.get("steps") or []:
            if st.get("key") == "fits":
                for r in st.get("rows") or []:
                    add("Plays that fit", r)
    # THE GAME REPORTS, THEIR PARLAYS AND THE SGPX TICKETS (the December audit's section 7: "Make contradictions.py
    # check that the report's picks, its parlays and the sim never disagree inside one game"). A leg's chance can be
    # held to the book's by design (gameparlays book_capped), so a leg carries no chance here: it is checked for its
    # side, its line and its player, never for a second number.
    from .reportbets import key
    cards = _said_on_cards(d)
    for r in d.get("report_bets") or []:
        if isinstance(r, dict):
            game = r.get("game") or f"{r.get('away')}@{r.get('home')}"
            add("Report picks", r, game=game, said=(game, key(r)) in cards)
    for g in ((d.get("game_parlays") or {}).get("games")) or []:
        if not isinstance(g, dict):
            continue
        for kind in ("twos", "threes", "scorers"):
            for t in g.get(kind) or []:
                for leg in (t or {}).get("legs") or []:
                    add("Report parlays", dict(leg, game_away=g.get("away"), game_home=g.get("home")),
                        game=f"{g.get('away')}@{g.get('home')}", said=_said_on_ticket(leg, t))
    for e in ((d.get("sgpx") or {}).get("slots")) or []:
        if not isinstance(e, dict) or not e.get("posted_at"):
            continue
        for kind in ("props", "tds", "props2", "tds2"):
            for t in e.get(kind) or []:
                for leg in (t or {}).get("legs") or []:
                    add("SGPX", leg, game=str(leg.get("sgpx_game") or ""), said=_said_on_ticket(leg, t))
    return out


#: The makers whose picks a game's sim is held against (`sim_against`).
SIM_BOARDS = ("Report picks", "Report parlays", "SGPX")
#: How far across the line the sim's median must sit to call it a disagreement: a tenth of the line, and at least
#: SIM_FLOOR (a count's median sits on a whole number; one under a 4.5 line is not an argument).
SIM_GAP = 0.10
SIM_FLOOR = 1.0


def sim_against(es: list, sims, day: str) -> list:
    """``[(entry, median)]``: a report pick, report parlay leg or SGPX leg whose game's kept sim (engine/simsignature
    Sims, by the board's day and the pick's club) puts the player's median on the other side of the line by more than
    SIM_GAP of the line and SIM_FLOOR."""
    from .simsignature import sim_median
    out = []
    for e in es:
        if e["board"] not in SIM_BOARDS or e["line"] is None or e["side"] not in ("over", "under") \
                or e["market"] in ("anytime_td", "anytime_goal"):
            continue
        # The pick's own game day where it says one (a football week's board is dated by its week), else the board's.
        own = str(e["row"].get("game_date") or e["row"].get("kickoff") or "")[:10]
        sim = sims.find(str(e["row"].get("sport") or "") or sims.sport, own if len(own) == 10 else day,
                        e.get("team")) if sims else None
        med = sim_median(sim, e["player"], str(e["market"] or "")) if sim else None
        if med is None:
            continue
        gap = max(SIM_GAP * abs(e["line"]), SIM_FLOOR)
        if (e["side"] == "over" and med <= e["line"] - gap) or (e["side"] == "under" and med >= e["line"] + gap):
            out.append((e, med))
    return out


def avoid_rows(d: dict) -> list[dict]:
    rows = []
    for p in d.get("game_plans") or []:
        for st in p.get("steps") or []:
            if st.get("key") == "avoid":
                rows += [r for r in st.get("rows") or [] if isinstance(r, dict)]
    return rows


def reads(d: dict) -> list[dict]:
    return [x for g in (d.get("scan_reads") or {}).values() for x in (g or {}).get("players") or []
            if isinstance(x, dict)]


# ─── the sign of a sentence ────────────────────────────────────────────────

def text_sign(t: str, market: str = "") -> int:
    """+1 when a reason argues for the OVER, -1 for the UNDER, 0 neither or
    unknown. Only the phrasings this site prints are read; anything else
    is 0, so the check can miss a contradiction but never invent one. A
    line that already says it is against the pick is 0."""
    s = str(t or "")
    low = s.lower()
    if low.startswith("against it") or "argues the other way" in low:
        return 0
    if low.startswith("script:"):
        from .gameplan import script_sign
        return script_sign(s[len("script:"):], market)
    if "soft matchup" in low or "favorable" in low or "favourable" in low:
        return 1
    if "tough matchup" in low or "tough defensive" in low:
        return -1
    if re.search(r"\b(gives up|forces|allows?) the \d+(st|nd|rd|th)-most\b", low):
        return 1
    if re.search(r"\b(gives up|forces|allows?) the \d+(st|nd|rd|th)-fewest\b", low):
        return -1
    if re.search(r"^only \d+% of the", low):
        return -1
    return 0


def _why_lines(e: dict) -> list[str]:
    r = e["row"]
    if e["board"] == "One board":
        return list(r.get("case_lines") or [])
    if e["board"] == "Plays that fit":
        return list(r.get("why") or [])
    if e["board"] == "Matchup picks":
        return list(r.get("matchup_lines") or [])
    if e["board"] == "Most Likely":
        return list(r.get("bold_why") or [])
    return []


def _desc(e: dict) -> str:
    line = "" if e["line"] is None else f" {e['line']:g}"
    pct = "" if e["prob"] is None else f" ({e['prob']:.0%})"
    return f"{e['board']}: {e['side']}{line} {e['market']}{pct}"


def _started(r: dict, now: _dt.datetime) -> bool:
    k = str(r.get("kickoff") or r.get("game_kickoff") or "")
    if not re.search(r"(Z|[+-]\d{2}:?\d{2})$", k):
        return r.get("live") is True
    try:
        t = _dt.datetime.fromisoformat(k.replace("Z", "+00:00"))
    except ValueError:
        return False
    return t <= now


def scan(d: dict, now: _dt.datetime | None = None, sims=None) -> list[dict]:
    """[{"kind", "player", "text"}] — every contradiction the board carries; with ``sims`` (engine/simsignature.Sims,
    its ``sport`` set), the game reports' picks and parlays and the SGPX legs against their games' kept sims too."""
    now = now or _dt.datetime.now(_dt.timezone.utc)
    found: list[dict] = []

    def flag(kind, player, text):
        found.append({"kind": kind, "player": player or "", "text": text})

    es = entries(d)
    by_prop: dict = defaultdict(list)
    for e in es:
        by_prop[(e["player"], e["market"])].append(e)

    for (player, market), group in by_prop.items():
        overs = [e for e in group if e["side"] == "over"]
        unders = [e for e in group if e["side"] == "under"]
        # 1. AN OVER AND AN UNDER THAT CANNOT BOTH WIN. Over 70.5 with
        #    under 89.5 is a window; over 89.5 with under 70.5 is the
        #    board arguing with itself (and over and under at one line is
        #    the plainest case of it).
        for o in overs:
            for u in unders:
                if o["line"] is None or u["line"] is None or o["line"] >= u["line"]:
                    flag("BOTH WAYS", player, f"{_desc(o)} vs {_desc(u)}")
        # 2. ONE BET, TWO CHANCES.
        same: dict = defaultdict(list)
        for e in group:
            if e["prob"] is not None:
                same[(e["side"], e["line"])].append(e)
        for (_s, _l), xs in same.items():
            boards = {}
            for x in xs:
                boards.setdefault(x["board"], x)
            vals = list(boards.values())
            if len(vals) > 1:
                hi = max(vals, key=lambda x: x["prob"])
                lo = min(vals, key=lambda x: x["prob"])
                if hi["prob"] - lo["prob"] > PROB_GAP:
                    flag("TWO NUMBERS", player, f"{_desc(hi)} vs {_desc(lo)} — one bet, two chances")
        # 3. ONE PLAYER, TWO PROJECTIONS (Edge row against any other).
        edge = next((e for e in group if e["board"] == "Edge" and e["projection"]), None)
        for e in group:
            if edge and e is not edge and e["projection"] and edge["projection"] > 0 and \
                    abs(e["projection"] / edge["projection"] - 1.0) > PROJ_GAP:
                flag("TWO PROJECTIONS", player,
                     f"Edge projects {edge['projection']:.1f}, {e['board']} {e['projection']:.1f} for {market}")

    for e in es:
        p, line, proj = e["prob"], e["line"], e["projection"]
        # 4. A PICK OUR OWN NUMBER SAYS IS LESS LIKELY THAN NOT.
        # A plus-money price is a bet under even by design (the value is
        # the payout), so only a pick laid at minus money is held to it.
        plus = (_f(e["row"].get("odds")) or 0) > 0
        if p is not None and p < 0.5 and e["market"] != "anytime_td" and not plus:
            flag("UNDER 50%", e["player"], f"{_desc(e)} — posted on a side our chance puts under even")
        # 5. THE PROJECTION ON THE OTHER SIDE OF THE LINE FROM THE PICK.
        #    A small count's mean sits above its median, so an under at 2.5
        #    shots on a 2.6 projection is a 52% under, not a contradiction —
        #    the NHL board's self-check read 32 of those on 2026-11-14 with
        #    no pick under even. Only an under within SKEW_GAP of a small
        #    line (SKEW_LINE) is spared; an over below the line never is.
        if proj is not None and line is not None and e["market"] != "anytime_td":
            if e["side"] == "over" and proj < line:
                flag("PROJECTION", e["player"], f"{_desc(e)} with a projection of {proj:.1f}, under the line")
            if e["side"] == "under" and proj > line and not (line <= SKEW_LINE and proj - line <= SKEW_GAP):
                flag("PROJECTION", e["player"], f"{_desc(e)} with a projection of {proj:.1f}, over the line")
        # 6. A REASON PRINTED UNDER THE PICK THAT ARGUES THE OTHER WAY.
        want = 1 if e["side"] == "over" else -1
        for t in _why_lines(e):
            if text_sign(t, e["market"]) == -want:
                flag("REASON AGAINST", e["player"], f"{_desc(e)} lists “{t}” as a reason")
        # 7. A PICK ON A MAN WHO IS NOT PLAYING, OR A GAME ALREADY GOING.
        st = str(e["row"].get("injury_status") or "").upper()
        if st in OUT:
            flag("NOT PLAYING", e["player"], f"{_desc(e)} — listed {st}")
        # A game report's bets, its parlays and the SGPX tickets keep a started game's as they stood before the
        # start (engine/reportkeep), on purpose: only the boards that post fresh are held to the clock.
        if _started(e["row"], now) and e["board"] not in SIM_BOARDS:
            flag("STARTED", e["player"], f"{_desc(e)} — its game has kicked off")

    # 8. A PLAY THE PLAN SAYS TO AVOID, POSTED ELSEWHERE.
    for a in avoid_rows(d):
        k = (a.get("player"), a.get("market"))
        for e in by_prop.get(k, []):
            if e["row"].get("avoid_warning"):
                continue                        # kept, and its card says so (Ethan, 2026-10-06)
            if e["side"] == _side(a.get("side") or "over"):
                flag("AVOID vs PICK", a.get("player"),
                     f"Plays to avoid: {_side(a.get('side') or 'over')} {a.get('market')} — {a.get('why') or ''} "
                     f"| but {_desc(e)}")

    # 9. THE READ AGAINST THE PICKS. A could-shine read with an under on
    #    the same player (or a could-struggle read with an over), on any
    #    board, where the pick's own card or ticket does not already say so.
    #
    #    EACH BET ONCE, AND NONE FROM BEFORE A START (29 December 2026). The NFL's count read 27 on a Monday with one
    #    game left to play: a bet was counted again for its card and for every ticket it rode, cards and tickets that
    #    say it were counted too, and so were a started game's, kept from before the start (`under_way`). What is left
    #    is a bet to look at.
    from .gamescan import _NO_LEAN_MARKETS, LEAN_SIDE
    begun, against = under_way(d, now), {}
    for x in reads(d):
        want = LEAN_SIDE.get(x.get("read"))
        if not want:
            continue
        # A read leans no touchdown and no interception (gamescan.leans_from_reads), so nothing goes against it there.
        markets = set(x.get("lean") or []) - set(_NO_LEAN_MARKETS)
        for e in es:
            if e["player"] != x.get("player") or e["market"] not in markets or not e["side"] or e["side"] == want:
                continue
            if x.get("team") and e["team"] and x["team"] != e["team"]:
                continue                        # another club's man with his name
            if e["row"].get("matchup_warning") or e["said"]:
                continue                        # kept, and its card or its ticket says so (the owner, 6 October 2026)
            if e["game"] in begun:
                continue
            bet = (e["player"], x.get("team"), e["market"], e["side"], e["line"])
            against.setdefault(bet, (x, want, []))[2].append(e)
    for x, want, where in against.values():
        flag("READ vs PICK", where[0]["player"], f"read “{x.get('label')}” ({want}s) but {_desc(where[0])}"
             + (f" ({len(where)} places on the board)" if len(where) > 1 else ""))

    # 10. THE GAME'S OWN SIM AGAINST A REPORT PICK, A REPORT PARLAY'S LEG OR AN SGPX LEG.
    if sims is not None:
        for e, med in sim_against(es, sims, str(d.get("date") or "")[:10]):
            flag("SIM AGAINST", e["player"], f"{_desc(e)} — the game's sim puts his median at {med:g}")
    return found


def report(found: list[dict], limit: int = 12) -> list[str]:
    if not found:
        return ["No contradictions found."]
    by: dict = defaultdict(list)
    for f in found:
        by[f["kind"]].append(f)
    out = [f"{len(found)} contradiction(s) across {len(by)} kind(s)", ""]
    for kind in sorted(by, key=lambda k: -len(by[k])):
        xs = by[kind]
        out.append(f"{kind}  ({len(xs)})")
        seen = set()
        for f in xs:
            key = (f["player"], f["text"])
            if key in seen:
                continue
            seen.add(key)
            if len(seen) > limit:
                out.append(f"    … {len(xs) - limit} more")
                break
            out.append(f"    {f['player']}: {f['text']}")
        out.append("")
    return out


def _load(sport: str, file: str | None) -> dict:
    path = Path(file) if file else ROOT / "web" / "data" / FILES[sport]
    if not file:
        try:
            from . import gate
            path = Path(gate.board_source(path))
        except Exception:                                    # noqa: BLE001
            pass
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Read a board for contradictions between its parts")
    ap.add_argument("--sport", default="nfl", choices=sorted(FILES))
    ap.add_argument("--file", default=None)
    ap.add_argument("--all", action="store_true", help="every finding, not twelve a kind")
    a = ap.parse_args(argv)
    try:
        d = _load(a.sport, a.file)
    except (OSError, ValueError) as exc:
        print(f"no board to read: {exc}", file=sys.stderr)
        return 2
    print(f"{a.sport.upper()} board built {d.get('built_at') or d.get('generated_at') or '?'}")
    sims = None
    try:
        from .simsignature import Sims
        sims = Sims()
        sims.sport = "nfl" if a.sport == "nfl" else a.sport
    except Exception:                                        # noqa: BLE001
        sims = None
    for ln in report(scan(d, sims=sims), limit=10**6 if a.all else 12):
        print(ln)
    return 0


if __name__ == "__main__":
    sys.exit(main())
