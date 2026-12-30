"""The NHL matchup scan: a tale of the tape for every game and a read on
every key player — who could shine, who could struggle.

Ethan, 2026-10-03: "dive deeper into looking at what features we have for
NFL and implement them into NHL ... I know we could use the who could do
good and who could struggle and all that." The NFL and MLB scans write
`scan_reads` rows the page already draws (the dashboard's two lists, the
game page's reads, the one Most Likely board's matchup check), so this
writes the same shape: {player, team, opp, pos, read, label, pro, con,
notes, lean, headshot, usage}.

SHOT QUALITY (engine/nhl/xg.py): where our expected-goals model has the
shots, the tape adds each side's 5-on-5 expected goals for and against, a
skater's read weighs the chances the opponent allows and the opposing
starter's goals saved above expected (over his save rate), and a note
says when a shooter's goals run hot or cold against what his shots were
worth — the regression a price may not have caught. A top power-play
unit skater facing a team that concedes plenty of power play gets a
reason for; one facing a disciplined team, a reason against.

WHAT A READ COUNTS, in Scalpy NHL 1.0's order (the starting goalie first,
then the opponent's 5-on-5 process as our box scores carry it, then the
game's expected goals, then rest and role). It never moves our number —
the projection already carries the opponent's shots, the goalie and the
expected goals; the read picks the SIDE the Most Likely board leans to,
exactly as the NFL's does.
"""
from __future__ import annotations

from . import model as M

#: What each read is called, as the football and baseball scans say it (since step AHZ: "spot" is a good read the
#: defence did not carry, its own list on the report).
LABELS = {"breakout": "Breakout candidate", "good": "Good matchup", "neutral": "Neutral",
          "tough": "Tough matchup", "avoid": "Avoid"}
#: The markets a skater's read leans; a starter's leans his saves.
SKATER_LEANS = ["sog", "points", "assists", "goals", "anytime_goal"]
GOALIE_LEANS = ["saves"]
#: A rank in the top or bottom this many of the league is worth a reason.
RANK_EDGE = 8
#: A goalie this far off the league save rate (regressed) is worth a reason.
SV_EDGE = 0.006
#: Expected regulation goals for a team that counts as a high / low night.
HIGH_XG, LOW_XG = 3.3, 2.5
#: An opponent conceding this much more (or less) power play than average
#: is worth a reason for a top-unit skater.
PP_EDGE = 0.15
#: A starter this many goals above or below expected is worth a reason.
GSAX_EDGE = 3.0
#: A skater counts as "key" for a read: the team's top this many by ice time.
KEY_SKATERS = 9




def gsax_words(gsax, games=None) -> str:
    """A goalie's goals saved above expected without its sign (Ethan,
    2026-11-15: "the wording in these reports are confusing"): +4.2 is
    "has stopped 4.2 more goals than expected over the last 18 games",
    −3.4 is "has let in 3.4 more goals than expected …". The games it
    covers (engine/nhl/xg.board_summaries: his newest model.XG_WINDOW, 40,
    or all he has) are said when known (step AHR: "lately" said no
    number); "lately" without them."""
    x = round(float(gsax), 1)
    try:
        n = int(games or 0)
    except (TypeError, ValueError):
        n = 0
    when = f"over the last {n} games" if n > 1 else "in the last game" if n == 1 else "lately"
    if x == 0:
        return f"has stopped about as many goals as expected {when}"
    return (f"has stopped {x:.1f} more goals than expected {when}" if x > 0
            else f"has let in {abs(x):.1f} more goals than expected {when}")

def _label(pro: list, con: list, breakout: bool, fam: dict | None = None,
           featured: bool = False) -> tuple[str, str]:
    """ONE VOTE A FAMILY (engine/readlogic, 2026-11-14): the shots a
    defence allows and the chances it allows are one reason — the defence
    — not two; and a skater who shoots three times a night, or a starter
    in net, is never "avoid"."""
    from ..readlogic import ladder, score as _score
    key = ladder(_score(pro, con, fam), featured=featured, breakout_ok=breakout,
                 good_at=2, breakout_at=3)
    return key, LABELS[key]


def _ranks(teams: dict, key: str, high_is_more: bool = True) -> dict:
    """{team: 1..N}, 1 = the most of ``key``."""
    vals = [(t, v[key]) for t, v in teams.items() if v.get(key) is not None]
    vals.sort(key=lambda kv: -kv[1] if high_is_more else kv[1])
    return {t: i + 1 for i, (t, _v) in enumerate(vals)}


#: SPECIAL TEAMS (7 December 2026): a power-play leader is said with at least this many power-play points in his
#: team's newest games, and no more than this many leaders a side.
PP_LEADER_POINTS, PP_LEADERS = 2, 3


def special_teams(pp: dict | None) -> dict:
    """{team: {"ppg": power-play goals a game, "pkga": power-play goals allowed a game, "games"}} over each team's
    newest games (engine.nhl.xg.power_play's window, 20), from the play-by-play's goals: its power play and its
    penalty kill, as a report says them. A team without games is left out."""
    out = {}
    for t, v in (pp or {}).items():
        n = int((v or {}).get("games") or 0)
        if n and v.get("pk_goals") is not None:
            out[t] = {"ppg": v.get("pp_goals", 0) / n, "pkga": v["pk_goals"] / n, "games": n}
    return out


def pp_leaders(pp_team: dict | None, dressed: set | None = None) -> list:
    """[[name, power-play points], ...]: a team's PP_LEADERS skaters with the most power-play points in its newest
    games (at least PP_LEADER_POINTS), anyone not dressed tonight left out."""
    rows = [(n, int(p.get("pp_points") or 0)) for n, p in ((pp_team or {}).get("players") or {}).items()
            if int(p.get("pp_points") or 0) >= PP_LEADER_POINTS and (dressed is None or n in dressed)]
    rows.sort(key=lambda r: (-r[1], r[0]))
    return [[n, k] for n, k in rows[:PP_LEADERS]]


def pp_first(pp_team: dict | None, dressed: set | None = None) -> list:
    """The five likeliest on a team's first power play tonight, of the men who dress: by their power-play points and a
    fifth of their tries in its newest games (engine/nhl/xg.power_play's own order). [] with fewer than five.

    HOW OFTEN IT IS RIGHT (29 December 2026), against the league's shift charts, the five who then had the most
    power-play ice: 77% of the men over 6,009 club-nights (76, 77, 77 and 80% by season from 2023-24), so about four of
    the five. The last three games' ice time itself names 83%, but that is a chart a game more to fetch."""
    from .xg import PP_UNIT
    rows = [(float(p.get("pp_points") or 0) + float(p.get("pp_iff") or 0) / 5., n)
            for n, p in ((pp_team or {}).get("players") or {}).items() if dressed is None or n in dressed]
    got = [n for score, n in sorted(rows, key=lambda r: (-r[0], r[1])) if score > 0][:PP_UNIT]
    return got if len(got) == PP_UNIT else []


def tape(home: str, away: str, teams: dict, ctx: dict, pp: dict | None = None,
         dressed: set | None = None) -> dict:
    """The game's tale of the tape: each side's goals and shots for and
    against a game with their league ranks, the probable starters, rest,
    and the expected goals — the free half of the scan. ``pp`` (engine.nhl.xg.power_play) adds each side's special
    teams: its power-play goals and its kill's goals allowed a game, ranked, and its power-play points leaders among
    the ``dressed``."""
    n = len(teams) or 32
    rk = {k: _ranks(teams, k, hi) for k, hi in (("gf", True), ("ga", False),
                                                ("sog_for", True), ("sog_against", False),
                                                ("xgf_ev", True), ("xga_ev", False))}
    st = special_teams(pp)
    rk.update({k: _ranks(st, k, hi) for k, hi in (("ppg", True), ("pkga", False))})
    sides = {}
    for t in (away, home):
        prof, c = teams.get(t) or {}, ctx.get(t) or {}
        mine = st.get(t) or {}
        sides[t] = {
            "gf": prof.get("gf"), "ga": prof.get("ga"), "sog_for": prof.get("sog_for"),
            "sog_against": prof.get("sog_against"),
            "xgf_ev": round(prof["xgf_ev"], 2) if prof.get("xgf_ev") is not None else None,
            "xga_ev": round(prof["xga_ev"], 2) if prof.get("xga_ev") is not None else None,
            "starter_gsax": c.get("gsax"), "starter_gsax_games": c.get("gsax_games"),
            "ranks": {k: rk[k].get(t) for k in rk if rk[k] or k in ("gf", "ga", "sog_for", "sog_against")},
            "starter": c.get("starter"), "starter_sv": c.get("sv"), "starter_share": c.get("starter_share"),
            "starter_sure": bool(c.get("starter_sure")), "starter_source": c.get("starter_source") or "",
            "b2b": bool(c.get("b2b")),
            # Who starts instead when the probable starter started last
            # night (measured: his team's other goalie, 78% of those nights).
            "likely_backup": c.get("likely_backup") or None,
            "likely_backup_rate": c.get("likely_backup_rate"),
            "xg": round(c["xg"], 2) if c.get("xg") is not None else None,
            "season_weight": prof.get("season_weight"), "gp_season": prof.get("gp_season"),
            **({"ppg": round(mine["ppg"], 2), "pkga": round(mine["pkga"], 2), "pp_games": mine["games"],
                "pp_leaders": pp_leaders((pp or {}).get(t), dressed),
                "pp_first": pp_first((pp or {}).get(t), dressed)} if mine else {}),
        }
    # THE LEAGUE'S OWN GAME (7 December 2026): each team's goals and shots for a game, averaged over every team, so
    # the report can set tonight's total and shot volume against the league's average game (leaguereport.nhl_script)
    league = {}
    for k in ("gf", "sog_for"):
        vs = [float(v[k]) for v in teams.values() if isinstance(v, dict) and v.get(k) is not None]
        if vs:
            league[k] = round(sum(vs) / len(vs), 3)
    return {"sides": sides, "teams": n, "league": league, **({"pp_teams": len(st)} if st else {})}


def read_skater(name: str, p: dict, team: str, opp: str, teams: dict, ctx: dict, league: dict,
                headshot: str = "", xp: dict | None = None, pp: dict | None = None) -> dict:
    """One skater's read against tonight's opponent. ``xp`` is his
    engine.nhl.xg player summary, when the shot model has him."""
    from .. import readlogic as RL
    pro, con, notes = [], [], []
    fam: dict = {}

    def said(lst, text, family):
        lst.append(text)
        fam[text] = family
    me, them = ctx.get(team) or {}, ctx.get(opp) or {}
    shots_rank = _ranks(teams, "sog_against", high_is_more=True).get(opp)
    ga_rank = _ranks(teams, "ga", high_is_more=True).get(opp)
    xga_rank = _ranks(teams, "xga_ev", high_is_more=True).get(opp)
    # THE NUMBER BESIDE THE RANK (step AHO; Ethan, on a football fade that named a rank and no count: "you're not
    # going into specifics"): every hockey reason says how many, a game.
    if shots_rank and shots_rank <= RANK_EDGE:
        said(pro, f"{opp} gives up {_most(shots_rank, 'most')} shots{_pg(teams, opp, 'sog_against') or ' a game'}",
             RL.DEFENSE)
    elif shots_rank and shots_rank > len(teams) - RANK_EDGE:
        said(con, f"{opp} allows {_most(len(teams) - shots_rank + 1, 'fewest')} shots"
                  f"{_pg(teams, opp, 'sog_against') or ' a game'}", RL.DEFENSE)
    if xga_rank and xga_rank <= RANK_EDGE:
        said(pro, f"{opp} gives up {_most(xga_rank, 'most')} 5-on-5 chances "
                  f"({_pg(teams, opp, 'xga_ev', '', 2, ' ')}expected goals against a game)", RL.DEFENSE)
    elif xga_rank and xga_rank > len(teams) - RANK_EDGE:
        said(con, f"{opp} allows {_most(len(teams) - xga_rank + 1, 'fewest')} 5-on-5 chances "
                  f"({_pg(teams, opp, 'xga_ev', '', 2, ' ')}expected goals against a game)", RL.DEFENSE)
    sv, lsv = them.get("sv"), league.get("sv", M.LEAGUE_SV)
    gsax = them.get("gsax")
    if them.get("starter") and them.get("starter_sure") and gsax is not None:
        if gsax <= -GSAX_EDGE:
            said(pro, f"Faces {them['starter']}, who {gsax_words(gsax, them.get('gsax_games'))}", RL.GOALIE)
        elif gsax >= GSAX_EDGE:
            said(con, f"Faces {them['starter']}, who {gsax_words(gsax, them.get('gsax_games'))}", RL.GOALIE)
    elif them.get("starter") and them.get("starter_sure") and sv is not None:
        if sv <= lsv - SV_EDGE:
            said(pro, f"Faces {them['starter']}, .{round(sv * 1000):03d} save rate — below the league", RL.GOALIE)
        elif sv >= lsv + SV_EDGE:
            said(con, f"Faces {them['starter']}, .{round(sv * 1000):03d} save rate — among the better starters",
                 RL.GOALIE)
    elif ga_rank and ga_rank <= RANK_EDGE:
        said(pro, f"{opp} allows {_most(ga_rank, 'most')} goals{_pg(teams, opp, 'ga') or ' a game'}", RL.GOALIE)
    xg = me.get("xg")
    if xg is not None and xg >= HIGH_XG:
        said(pro, f"{team} is expected to score {xg:.1f} — a high-event night", RL.POINTS)
    elif xg is not None and xg <= LOW_XG:
        said(con, f"{team} is expected to score only {xg:.1f}", RL.POINTS)
    games = [g for g in (p.get("games") or []) if g.get("toi", 0) > 0]
    t5 = [g["toi"] for g in games[:5]]
    t15 = [g["toi"] for g in games[5:15]]
    if len(t5) == 5 and len(t15) >= 5:
        move = sum(t5) / 5 / (sum(t15) / len(t15)) - 1
        if move >= 0.10:
            said(pro, f"Ice time up {move:.0%} over the last five games", RL.ROLE)
        elif move <= -0.10:
            said(con, f"Ice time down {abs(move):.0%} over the last five games", RL.ROLE)
    if them.get("b2b") and not me.get("b2b"):
        said(pro, f"{opp} is on the second night of a back-to-back", RL.SCHEDULE)
    elif me.get("b2b") and not them.get("b2b"):
        said(con, f"{team} is on the second night of a back-to-back", RL.SCHEDULE)
    sog = [g.get("sog", 0.0) for g in games[:10]]
    ppg = sum(g.get("ppg", 0.0) for g in games[:20])
    ratio = M.opp_pp_ratio(teams, opp)
    if pp and pp.get("unit"):
        notes.append(f"Power-play unit {pp['unit']}: {pp['pp_points']} power-play point(s) lately")
        if pp["unit"] == 1 and ratio is not None and ratio >= 1 + PP_EDGE:
            said(pro, f"Top power-play unit, and {opp} concedes {ratio - 1:.0%} more power-play chances than average",
                 RL.SPECIAL_TEAMS)
        elif pp["unit"] == 1 and ratio is not None and ratio <= 1 - PP_EDGE:
            said(con, f"{opp} concedes {1 - ratio:.0%} fewer power-play chances than average", RL.SPECIAL_TEAMS)
    elif ppg >= 3:
        notes.append(f"{int(ppg)} power-play goals in the last 20 — on the top unit")
    if len(sog) >= 5:
        n = len(sog)                                  # five to ten games: the second average says how many it is of
        notes.append(f"{sum(sog[:5]) / 5:.1f} shots a game over the last five"
                     + (f", {sum(sog) / n:.1f} over the last {'ten' if n == 10 else n}" if n > 5 else ""))
    if xp and xp.get("iff"):
        luck = xp["goals"] - xp["ixg"]
        notes.append(f"{xp['ixg']:.1f} expected goals, {xp['goals']} scored over the last {xp['games']}"
                     + (f" — finishing {'hot, due to cool' if luck > 0 else 'cold, due to warm'}"
                        if abs(luck) >= M.LUCK_GOALS else ""))
    volume = len(sog) >= 5 and sum(sog) / len(sog) >= 3.0
    top_pp = bool(pp and pp.get("unit") == 1)
    key, label = _label(pro, con, volume, fam, featured=volume or top_pp)
    toi = sum(t5) / len(t5) if t5 else None
    # A SPOT, NOT A MATCHUP (readlogic.mark_spot): a read the opponent did not carry says so.
    return RL.mark_spot({"player": name, "team": team, "opp": opp, "pos": p.get("position") or "",
                         "read": key, "label": label, "pro": pro, "con": con, "notes": notes,
                         "lean": list(SKATER_LEANS), "headshot": headshot,
                         "usage": {"toi": round(toi, 1) if toi else None}}, fam)


def read_goalie(name: str, team: str, opp: str, teams: dict, ctx: dict, headshot: str = "") -> dict:
    """The probable starter's read: how many shots he should see, and
    whether the game stays close enough for them to count."""
    from .. import readlogic as RL
    pro, con, notes = [], [], []
    fam: dict = {}

    def said(lst, text, family):
        lst.append(text)
        fam[text] = family
    me, them = ctx.get(team) or {}, ctx.get(opp) or {}
    shots_rank = _ranks(teams, "sog_for", high_is_more=True).get(opp)
    # The shots he should face are ONE question — how many come at him —
    # whether it is asked of their attack or of his own team's defence.
    if shots_rank and shots_rank <= RANK_EDGE:
        # THE WORD "SHOTS" EITHER WAY (step AHY): with no count to say, this read "BOS shoots the 11th-fewest a game".
        said(pro, f"{opp} takes {_most(shots_rank, 'most')} shots{_pg(teams, opp, 'sog_for') or ' a game'}",
             RL.DEFENSE)
    elif shots_rank and shots_rank > len(teams) - RANK_EDGE:
        few = _most(len(teams) - shots_rank + 1, 'fewest')
        said(con, f"{opp} takes {few} shots{_pg(teams, opp, 'sog_for') or ' a game'}", RL.DEFENSE)
    allow_rank = _ranks(teams, "sog_against", high_is_more=True).get(team)
    if allow_rank and allow_rank <= RANK_EDGE:
        said(pro, f"{team} gives up {_most(allow_rank, 'most')} shots{_pg(teams, team, 'sog_against')} — busy night "
                  f"in net", RL.DEFENSE)
    elif allow_rank and allow_rank > len(teams) - RANK_EDGE:
        said(con, f"{team} allows {_most(len(teams) - allow_rank + 1, 'fewest')} shots"
                  f"{_pg(teams, team, 'sog_against')}", RL.DEFENSE)
    if me.get("xg") is not None and them.get("xg") is not None and them["xg"] - me["xg"] >= 1.0:
        said(con, "A lopsided game — the goalie can be pulled and the script changes", RL.BLOWOUT)
    if not me.get("starter_sure"):
        said(con, "Starter not settled — the back-to-back or a split crease", RL.ROLE)
    notes.append(f"Started {me.get('starter_share', 0):.0%} of {team}'s last {M.STARTER_WINDOW}")
    if me.get("gsax") is not None:
        w = gsax_words(me["gsax"], me.get("gsax_games"))
        notes.append(w[:1].upper() + w[1:])
    key, label = _label(pro, con, False, fam, featured=bool(me.get("starter_sure")))
    return RL.mark_spot({"player": name, "team": team, "opp": opp, "pos": "G", "read": key, "label": label,
                         "pro": pro, "con": con, "notes": notes, "lean": list(GOALIE_LEANS), "headshot": headshot,
                         "usage": {"starter_share": me.get("starter_share")}}, fam)


def scan(games: list[dict], players: dict, teams: dict, ctx: dict, league: dict,
         assets: dict | None = None, key_players: set | None = None, out_players: set | None = None,
         xg_players: dict | None = None, pp: dict | None = None) -> dict:
    """{"reads": {away@home: {"players": [...]}}, "tapes": {away@home: tape}}.

    ``key_players``: anyone with a priced prop gets a read whatever his ice
    time. ``out_players``: ruled out (the injury report, or every book took
    his props down) — no read for them."""
    assets = assets or {}
    key_players = key_players or set()
    out_players = out_players or set()
    reads, tapes = {}, {}
    for g in games:
        home, away = g["home"], g["away"]
        k = f"{away}@{home}"
        dressed = {n for n, p in players.items() if p.get("team") in (home, away) and n not in out_players}
        tapes[k] = tape(home, away, teams, ctx, pp=pp, dressed=dressed)
        rows = []
        for team, opp in ((away, home), (home, away)):
            skaters = [(n, p) for n, p in players.items() if p["team"] == team and p["position"] != "G"
                       and n not in out_players]
            skaters.sort(key=lambda np: -sum(x.get("toi", 0) for x in np[1]["games"][:10]))
            chosen = {n for n, _p in skaters[:KEY_SKATERS]} | {n for n, _p in skaters if n in key_players}
            for n, p in skaters:
                if n in chosen:
                    rows.append(read_skater(n, p, team, opp, teams, ctx, league,
                                            (assets.get(n) or {}).get("headshot", ""),
                                            xp=(xg_players or {}).get(n),
                                            pp=(((pp or {}).get(team) or {}).get("players") or {}).get(n)))
            starter = (ctx.get(team) or {}).get("starter")
            if starter and starter not in out_players:
                rows.append(read_goalie(starter, team, opp, teams, ctx,
                                        (assets.get(starter) or {}).get("headshot", "")))
        rows.sort(key=lambda x: (list(LABELS).index(x["read"]), -len(x["pro"])))
        if rows:
            reads[k] = {"players": rows}
    return {"reads": reads, "tapes": tapes}


def _ord(n: int) -> str:
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _pg(teams: dict, t: str, key: str, before: str = " (", digits: int = 1, after: str = " a game)") -> str:
    """" (33.1 a game)": a team's number a game beside its rank (step AHO); "" without one."""
    v = ((teams or {}).get(t) or {}).get(key)
    if not isinstance(v, (int, float)):
        return ""
    return f"{before}{v:.{digits}f}{after}"


def _most(rank: int, word: str) -> str:
    """"the most" for first, "the 4th-most" after — same for "fewest"."""
    return f"the {word}" if rank == 1 else f"the {_ord(rank)}-{word}"
