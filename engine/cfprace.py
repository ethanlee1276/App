"""The College Football Playoff race, played out from our game model.

Ethan, 2026-10-29, to "a College Football Playoff race: each contender's
chances from our game model and remaining schedule, the bracket if it
started today, and which Saturday games swing it": "do all 3".

THE 2026-27 FORMAT, as the CFP Management Committee kept it for this season
(twelve teams; expansion is still being argued over for 2027):

  * the four Power Four champions — ACC, Big Ten, Big 12, SEC — automatic,
    wherever they are ranked;
  * the highest-ranked team from the Group of Six — the American,
    Conference USA, the MAC, the Mountain West, the Pac-12 and the Sun Belt
    — automatic, champion or not (the 2024-25 rule gave five bids to the
    highest-ranked champions; this one does not ask for a title);
  * Notre Dame, when it finishes in the top twelve;
  * the rest at large, the highest-ranked left;
  * seeded 1-12 straight off the final ranking. Seeds 1-4 sit out the first
    round, which is played on the campuses of seeds 5-8 (5 v 12, 6 v 11,
    7 v 10, 8 v 9), Dec 18-19; the quarterfinals and on are neutral.

WHAT IS OURS AND WHAT IS NOT. Every game left is one draw at the win chance
the college board prices with — the same opponent-adjusted ratings, talent
prior, home field and margin spread (`cfb_build`, `engine.cfb.ratings`).
The conference title games are played between the two best conference
records in each draw (ties to the better rating: the conferences' own
tiebreakers are not modelled, and a two-team head-to-head is the commonest
one they would apply — stated, not hidden). What is NOT ours is the
committee, and nobody's model has it: the final ranking in each draw is a
STAND-IN — a team's rating plus `WIN_POINTS` for every win above what an
elite team would expect against the same schedule, plus `CHAMP_POINTS` for a
title. Those two weights are assumptions, written down here, not a fit to
past committees; the page says so.

THE BRACKET IF IT STARTED TODAY IS NOT OURS AT ALL: it is the current poll —
the committee's own ranking from its first release (Nov 3, 2026), the AP
Top 25 before it — with today's conference leaders standing in for the
champions. Free, like the poll it is read from. The chances, the schedules
priced game by game and the swing games are the model's, and paid
(gate.PAID_KEYS_BY_FILE).

AFTER SELECTION DAY, THE BRACKET (2026-11-03; Ethan, on the audit's "College
Football Playoff bracket after selection day: the twelve seeds, every round,
our line, results": "do all of them"). On the Sunday after the title weekend
the committee releases its final ranking: the twelve are then the four Power
Four champions off the title games, the Group of Six's highest-ranked team,
Notre Dame in its top twelve and the rest at large, seeded straight off that
ranking (`select_field`). It is computed once, from a ranking dated selection
day or later, and kept (data/cfp_selection_{season}.json) — the polls after
the bowls are not the committee's. From then the page is the bracket: the
first round at the higher seed, the quarterfinals and on in the bowls, every
result read off the scoreboard by the two sides in it, the champion — facts,
and free — with our line on each game still to play (`bracket_lines`) and
each team's chance to reach each round and win it all (`chances`), paid.

THE FUTURES PAGE IS THIS RUN TOO (30 December 2026; `futures_payload`), as
college basketball's is its own race's. It had a run of its own, which filled
a field of six by wins alone and played that, whoever the committee had named:
a team outside the twelve could stand at 100% for the playoff, a team in it at
far less, and one already beaten could still win the title.

PURE BELOW `publish`: games, ratings and a clock in, a payload out — tested
without a network (tests/test_the_playoff_race.py, tests/test_the_cfp_bracket.py,
tests/test_college_footballs_futures_are_its_playoffs.py).
"""

from __future__ import annotations

import datetime as _dt
import math
import random
from collections import Counter, defaultdict

from .clinch import shown

P4 = ("ACC", "Big Ten", "Big 12", "SEC")
G6 = ("American", "Conference USA", "MAC", "Mountain West", "Pac-12", "Sun Belt")
INDEPENDENTS = "FBS Independents"
NOTRE_DAME = "ND"
FIELD = 12
BYES = 4
#: The first round, by seed: the higher seed hosts.
FIRST_ROUND = ((5, 12), (6, 11), (7, 10), (8, 9))
#: Each bye seed meets this first-round game's winner in the quarterfinals.
QUARTERS = ((1, 3), (2, 2), (3, 1), (4, 0))       # (seed, index into FIRST_ROUND)
#: The semifinals, by quarterfinal: 1 with 4's side, 2 with 3's side.
SEMIS = ((0, 3), (1, 2))

#: THE COMMITTEE, STOOD IN FOR (see the module note). Rating points a win
#: above an elite team's expected record is worth, and a conference title.
WIN_POINTS = 8.0
CHAMP_POINTS = 4.0
#: "Elite" is the rating of the team this many places from the top of FBS —
#: a playoff-calibre side, the yardstick strength of record is measured by.
ELITE_RANK = 12
#: An opponent the ratings have never seen: an FCS visitor, nearly always.
UNRATED = -20.0
SIMS = 6000
#: A team is listed as a contender at this chance or better, or when ranked.
MIN_SHOWN = 0.005
SHOWN = 30
SWING_SHOWN = 8
#: A move smaller than this, or a game with fewer draws than this on its
#: short side, is a finite run's noise (see the swing note in `build`).
SWING_FLOOR = 0.03
SWING_MIN_SIMS = 150
#: The playoff's nights, 2026-27: the first round on the campuses of seeds
#: 5-8, the quarterfinals in the New Year's bowls, the semifinals, and the
#: title game. As the playoff's own office set them on 3 February 2026 (the Fiesta Bowl the night of 30 December, three on
#: New Year's Day; the Orange and Sugar Bowls; Las Vegas). This table had last year's shape until 29 December 2026, so the
#: bracket had no game for the Fiesta Bowl the day before it and named wrong nights for the rest.
PLAYOFF_NIGHTS = {"first_round": ("2026-12-18", "2026-12-19"),
                  "quarterfinals": ("2026-12-30", "2027-01-01"),
                  "semifinals": ("2027-01-14", "2027-01-15"),
                  "final": ("2027-01-25",)}
#: The race page is built until this day of the year after its season: some days past the title game, so its result and
#: the champion reach the page.
PLAYOFF_END = (1, 31)
#: How long a playoff night still to come is cached: its games' nights and
#: bowls change rarely, and only once the round before is played.
SCHEDULE_TTL = 6 * 3600


def ccg_start(season: int) -> _dt.date:
    """The Thursday the conference title weekend begins: the first in
    December (Dec 3, 2026; the games are the Friday and Saturday)."""
    d = _dt.date(int(season), 12, 1)
    return d + _dt.timedelta(days=(3 - d.weekday()) % 7)


def selection_day(season: int) -> _dt.date:
    """The Sunday the committee releases its final ranking and the twelve:
    the day after the title weekend (Dec 6, 2026)."""
    return ccg_start(season) + _dt.timedelta(days=3)


def season_of(day: _dt.date) -> int:
    """The season a date belongs to: January's playoff is the season before's."""
    return day.year if day.month >= 7 else day.year - 1


def _phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def win_prob(net_home: float, net_away: float, hfa: float, sd: float,
             neutral: bool = False) -> float:
    """P(home wins) — `cfb_build`'s own: a normal CDF over the projected
    margin, college football's fitted spread, clamped as the board clamps."""
    margin = (net_home - net_away) + (0.0 if neutral else hfa)
    return min(0.98, max(0.02, _phi(margin / max(sd, 1e-6))))


def _net(ratings: dict, team: str) -> float:
    r = ratings.get(team)
    if r is None:
        return UNRATED
    v = getattr(r, "net", r)
    try:
        return float(v)
    except (TypeError, ValueError):
        return UNRATED


def team_conferences(games: list) -> dict:
    """{team: conference}, the commonest label each team's own side carries."""
    seen: dict = defaultdict(Counter)
    for g in games:
        for side in ("home", "away"):
            t, c = g.get(side), str(g.get(f"{side}_conference") or "").strip()
            if t and c:
                seen[t][c] += 1
    return {t: c.most_common(1)[0][0] for t, c in seen.items()}


def _fbs(conf: str) -> bool:
    return conf in P4 or conf in G6 or conf == INDEPENDENTS


def _record(w: int, l: int) -> str:
    return f"{w}-{l}"


def current_ranks(games: list, today: str) -> dict:
    """{team: rank} off the scoreboard, when the poll feed could not be
    read: each team's rank on its next game (the current poll), or on its
    latest one when it has none left."""
    nxt: dict = {}
    last: dict = {}
    for g in sorted(games, key=lambda x: str(x.get("date") or "")):
        for side in ("home", "away"):
            t, r = g.get(side), g.get(f"{side}_rank")
            if not t or not isinstance(r, int) or not 1 <= r <= 25:
                continue
            if str(g.get("date") or "") >= today and t not in nxt:
                nxt[t] = r
            last[t] = r
    out = dict(last)
    out.update(nxt)
    return out


def _split(games: list, season: int) -> tuple:
    """(played, remaining, title games) for one season's regular slate."""
    cut = ccg_start(season).isoformat()
    played, left, titles = [], [], []
    for g in games:
        if g.get("season_type") not in (None, 2):
            continue
        if not g.get("home") or not g.get("away"):
            continue
        day = str(g.get("date") or "")
        done = g.get("completed") and g.get("home_score") is not None \
            and g.get("away_score") is not None
        if day >= cut:
            titles.append(g)
        elif done:
            played.append(g)
        elif g.get("state") != "final":
            left.append(g)
    return played, left, titles


def build(games: list, ratings: dict, hfa: float, sd: float, today: str,
          ranks: dict | None = None, poll: dict | None = None,
          teams: dict | None = None, sims: int = SIMS, seed=None, selection: list | None = None) -> dict:
    """The race: the bracket if it started today, every contender's chances,
    their games left at our price, and the coming games that move it most.
    With ``selection`` — the twelve selection day named (`select_field`) —
    the bracket itself, every result in, our line and each team's chances."""
    rng = random.Random(seed)
    seasons = [g.get("season") for g in games if isinstance(g.get("season"), int)]
    season = Counter(seasons).most_common(1)[0][0] if seasons else int(today[:4])
    confs = team_conferences(games)
    played, left, titles = _split(games, season)
    fbs = sorted(t for t, c in confs.items() if _fbs(c))
    idx = {t: i for i, t in enumerate(fbs)}
    n = len(fbs)
    net = [_net(ratings, t) for t in fbs]
    conf_of = [confs[t] for t in fbs]

    # The season so far.
    w0, l0, cw0, cl0 = [0] * n, [0] * n, [0] * n, [0] * n
    for g in played:
        hw = float(g["home_score"]) > float(g["away_score"])
        same = g.get("conference_game") and confs.get(g["home"]) == confs.get(g["away"])
        for side, won in (("home", hw), ("away", not hw)):
            i = idx.get(g[side])
            if i is None:
                continue
            (w0 if won else l0)[i] += 1
            if same:
                (cw0 if won else cl0)[i] += 1

    # A TEAM'S RECORD IS PRINTED WITH ITS TITLE GAME IN, once that is final (30 December 2026: The twelve had Georgia
    # 12-1 and the SEC's table under it 11-1, with the Standings page at 12-1). The simulation adds the title games
    # itself, so what it starts from stays the season without them.
    won, lost = _records(games, season)
    whole = [(won[t], lost[t]) for t in fbs]

    # What an elite team would win against each schedule — the yardstick.
    elite = sorted(net, reverse=True)[ELITE_RANK - 1] if n >= ELITE_RANK else 0.0
    elite_w = [0.0] * n

    def opp_net(t):
        i = idx.get(t)
        return net[i] if i is not None else _net(ratings, t)
    for g in played + left:
        neutral = bool(g.get("neutral_site"))
        for side, other, sign in (("home", "away", 1), ("away", "home", -1)):
            i = idx.get(g[side])
            if i is None:
                continue
            m = (elite - opp_net(g[other])) + (0.0 if neutral else sign * hfa)
            elite_w[i] += min(0.98, max(0.02, _phi(m / max(sd, 1e-6))))

    # The games left, at our price.
    rem = []
    for g in left:
        h, a = g["home"], g["away"]
        p = win_prob(opp_net(h), opp_net(a), hfa, sd, bool(g.get("neutral_site")))
        same = bool(g.get("conference_game")) and confs.get(h) == confs.get(a) \
            and confs.get(h) in P4 + G6
        rem.append((idx.get(h), idx.get(a), p, same, g))

    # A title game ESPN has already set (both sides real, same conference).
    set_titles = {c: (idx[g["home"]], idx[g["away"]], g) for c, g in title_games(titles, confs).items()
                  if g["home"] in idx and g["away"] in idx}
    members = defaultdict(list)
    for i, c in enumerate(conf_of):
        if c in P4 + G6:
            members[c].append(i)
    # What is settled about a conference: its champion, or the two who can still be. A Power Four champion is in.
    crowned = {c: h if float(g["home_score"]) > float(g["away_score"]) else a
               for c, (h, a, g) in set_titles.items() if _final(g)}

    def takes_conf(i):
        """(sure to win its conference, unable to)."""
        c = conf_of[i]
        if c in crowned:
            return crowned[c] == i, crowned[c] != i
        return False, c not in members or (c in set_titles and i not in set_titles[c][:2])

    # Which coming games are watched for swing: today through the Saturday.
    d0 = _dt.date.fromisoformat(today[:10])
    sat = d0 + _dt.timedelta(days=(5 - d0.weekday()) % 7)
    swing_ix = [k for k, r in enumerate(rem)
                if today <= str(r[4].get("date") or "") <= sat.isoformat()
                and r[0] is not None and r[1] is not None]

    inn = [0] * n
    bye = [0] * n
    champ = [0] * n
    title = [0] * n
    won_out = [0] * n
    in_if_out = [0] * n
    seed_sum = [0] * n
    sw_n = {k: [0, 0] for k in swing_ix}
    sw_in = {k: (defaultdict(int), defaultdict(int)) for k in swing_ix}
    nd = idx.get(NOTRE_DAME)
    cands = [i for i in range(n) if conf_of[i] in P4 + G6 or conf_of[i] == INDEPENDENTS]

    for _ in range(sims):
        w, l = w0[:], l0[:]
        cw, cl = cw0[:], cl0[:]
        lost_left = [0] * n
        outcome = {}
        for k, (hi, ai, p, same, _g) in enumerate(rem):
            hw = rng.random() < p
            outcome[k] = hw
            for i, won in ((hi, hw), (ai, not hw)):
                if i is None:
                    continue
                if won:
                    w[i] += 1
                    if same:
                        cw[i] += 1
                else:
                    l[i] += 1
                    lost_left[i] += 1
                    if same:
                        cl[i] += 1
        bonus = [0.0] * n
        extra = [0.0] * n
        champs = {}
        for c, ms in members.items():
            if c in set_titles:
                a, b, _g = set_titles[c]
            else:
                top = sorted(ms, key=lambda i: (cl[i], -cw[i], -net[i], rng.random()))
                if len(top) < 2:
                    continue
                a, b = top[0], top[1]
            pa = win_prob(net[a], net[b], hfa, sd, neutral=True)
            win = a if rng.random() < pa else b
            win = crowned.get(c, win)               # a title game played has its champion
            lose = b if win == a else a
            w[win] += 1
            l[lose] += 1
            for i, o in ((a, b), (b, a)):
                extra[i] += min(0.98, max(0.02, _phi((elite - net[o]) / max(sd, 1e-6))))
            champs[c] = win
            bonus[win] = CHAMP_POINTS
            champ[win] += 1
        score = {i: WIN_POINTS * (w[i] - elite_w[i] - extra[i]) + net[i] + bonus[i]
                 for i in cands}
        order = sorted(cands, key=lambda i: -score[i])
        place = {i: r for r, i in enumerate(order)}
        field = {champs[c] for c in P4 if c in champs}
        g6 = next((i for i in order if conf_of[i] in G6), None)
        if g6 is not None:
            field.add(g6)
        if nd is not None and nd in place and place[nd] < FIELD:
            field.add(nd)
        for i in order:
            if len(field) >= FIELD:
                break
            field.add(i)
        seeds = sorted(field, key=lambda i: place[i])
        for s, i in enumerate(seeds, 1):
            inn[i] += 1
            seed_sum[i] += s
            if s <= BYES:
                bye[i] += 1
        for i in range(n):
            if lost_left[i] == 0:
                won_out[i] += 1
                if i in field:
                    in_if_out[i] += 1
        # The bracket, played: the first round at the higher seed, then neutral.
        if len(seeds) == FIELD:
            fr = []
            for hs, as_ in FIRST_ROUND:
                h, a = seeds[hs - 1], seeds[as_ - 1]
                fr.append(h if rng.random() < win_prob(net[h], net[a], hfa, sd) else a)
            qf = []
            for s, j in QUARTERS:
                h, a = seeds[s - 1], fr[j]
                qf.append(h if rng.random() < win_prob(net[h], net[a], hfa, sd, True) else a)
            sf = []
            for x, y in SEMIS:
                h, a = qf[x], qf[y]
                sf.append(h if rng.random() < win_prob(net[h], net[a], hfa, sd, True) else a)
            h, a = sf
            title[h if rng.random() < win_prob(net[h], net[a], hfa, sd, True) else a] += 1
        for k in swing_ix:
            r = 0 if outcome[k] else 1
            sw_n[k][r] += 1
            bucket = sw_in[k][r]
            for i in field:
                bucket[i] += 1

    def name(t):
        info = (teams or {}).get(t) or {}
        return info.get("nick") or info.get("name") or t

    ranks = ranks or {}
    chances, remaining, rows = {}, {}, []
    for i, t in enumerate(fbs):
        p_in = inn[i] / sims
        if p_in < MIN_SHOWN and t not in ranks:
            continue
        sched = []
        for hi, ai, p, _same, g in rem:
            if i not in (hi, ai):
                continue
            home = i == hi
            sched.append({"date": str(g.get("date") or ""), "opp": g["away"] if home else g["home"],
                          "home": home, "neutral": bool(g.get("neutral_site")),
                          "p": shown(p if home else 1.0 - p, 1)})
        win_out = 1.0
        for s in sched:
            win_out *= s["p"]
        exp_w = w0[i] + sum(s["p"] for s in sched)
        # 100% and 0% are kept for what is settled; the twelve are the committee's to name, so until it has, only a
        # Power Four champion is in for certain, and nobody is out for certain.
        took, lost = takes_conf(i)
        safe = took and conf_of[i] in P4
        chances[t] = {
            "playoff": shown(inn[i], sims, safe), "bye": shown(bye[i], sims),
            "conf": shown(champ[i], sims, took, lost), "title": shown(title[i], sims),
            "win_out": shown(win_out, 1, not sched),
            "in_if_win_out": (shown(in_if_out[i], won_out[i], safe) if won_out[i] else None),
            "seed": round(seed_sum[i] / inn[i], 1) if inn[i] else None,
            "proj": [round(exp_w, 1), round(w0[i] + l0[i] + len(sched) - exp_w, 1)],
        }
        remaining[t] = sched
        rows.append({"team": t, "name": name(t), "conference": conf_of[i],
                     "record": _record(*whole[i]), "conf_record": _record(cw0[i], cl0[i]),
                     "rank": ranks.get(t), "_p": p_in})
    rows.sort(key=lambda r: (-r["_p"], r["rank"] or 99))
    rows = rows[:SHOWN]
    listed = {r["team"] for r in rows}
    for r in rows:
        r.pop("_p")
    chances = {t: v for t, v in chances.items() if t in listed}
    remaining = {t: v for t, v in remaining.items() if t in listed}

    # HOW MUCH A GAME MOVES THE FIELD, as the expected change it makes:
    # each team's odds if the home side wins against if it loses, weighted
    # by how likely the game is to go either way (2·p·(1−p)) — a 97% lock
    # whose upset would wreck a contender is a big "if" and a small swing.
    # Moves under SWING_FLOOR and games too lopsided to have SWING_MIN_SIMS
    # draws on the short side are noise from a finite run, not a finding.
    swing = []
    for k in swing_ix:
        hi, ai, p, _same, g = rem[k]
        nh, na = sw_n[k]
        if min(nh, na) < SWING_MIN_SIMS:
            continue
        moves = []
        total = 0.0
        for i in set(sw_in[k][0]) | set(sw_in[k][1]):
            a, b = sw_in[k][0].get(i, 0) / nh, sw_in[k][1].get(i, 0) / na
            if abs(a - b) < SWING_FLOOR:
                continue
            total += 2.0 * p * (1.0 - p) * abs(a - b)
            moves.append({"team": fbs[i], "if_home": shown(a, 1), "if_away": shown(b, 1)})
        if not moves:
            continue                     # it moves nobody: not a swing game
        moves.sort(key=lambda m: -abs(m["if_home"] - m["if_away"]))
        swing.append({"date": str(g.get("date") or ""), "home": fbs[hi], "away": fbs[ai],
                      "home_name": name(fbs[hi]), "away_name": name(fbs[ai]),
                      "neutral": bool(g.get("neutral_site")), "p_home": shown(p, 1),
                      "swing": round(total, 3), "moves": moves[:4]})
    swing.sort(key=lambda s: -s["swing"])

    out = {
        "sport": "cfb", "season": season, "date": today, "sims": sims,
        "poll": poll or {"name": "the poll on the scoreboard", "kind": "scoreboard"},
        "format": {"field": FIELD, "byes": BYES, "auto": list(P4) + ["Group of Six"],
                   "first_round": [list(x) for x in FIRST_ROUND]},
        "today": bracket_today(fbs, conf_of, whole, cw0, cl0, net, ranks, name),
        "teams": rows,
        "standings": standings(fbs, conf_of, w0, l0, cw0, cl0, ranks, name, whole),
        # In no conference table: the Standings page keeps them in its own (standings_build.cfb_conferences).
        "independents": [t for t in fbs if confs[t] == INDEPENDENTS],
        # Each conference's champion, once its title game is final: a fact.
        "champions": {c: fbs[i] for c, i in sorted(crowned.items())},
        "games_left": len(rem),
        "assumptions": {"win_points": WIN_POINTS, "champ_points": CHAMP_POINTS,
                        "elite_rank": ELITE_RANK, "home_field": round(hfa, 2),
                        "margin_sd": round(sd, 2)},
        # THE MODEL'S HALF — paid (gate.PAID_KEYS_BY_FILE["cfp_race.json"]).
        "chances": chances,
        "remaining": remaining,
        "swing": swing[:SWING_SHOWN],
        "bracket": None,
        "bracket_lines": {},
    }
    if selection:
        # SELECTION DAY HAS BEEN: the bracket, and the model's half is the
        # playoff's — our line on each game left, each team's chances.
        br = playoff_bracket(selection, playoff_games(games, season))
        out["bracket"] = br
        out["bracket_lines"], out["chances"] = playoff_odds(br, opp_net, hfa, sd, sims, rng)
        out["remaining"], out["swing"] = {}, []
    return out


def _final(g: dict) -> bool:
    return bool(g.get("completed")) and g.get("home_score") is not None and g.get("away_score") is not None


def title_games(titles: list, confs: dict) -> dict:
    """{conference: its title game} among the title weekend's games: two
    sides of one conference meeting then. The scoreboard flags NONE of them a
    conference game (all 53 of 2021, 2022 and 2024 to 2026 read
    conferenceCompetition false). Asking for that flag here is what left the
    2026 playoff page on "if it started today" three weeks into the playoff:
    no champion was ever crowned, so no field was ever named (2026-12-28). A
    game that weekend that IS flagged is a regular one made up late (USC at
    California in 2021, Akron at Buffalo in 2022), unless it is billed as the
    championship."""
    out: dict = {}
    for g in titles:
        c = confs.get(g["home"])
        if c not in P4 + G6 or confs.get(g["away"]) != c:
            continue
        if g.get("conference_game") and "championship" not in str(g.get("notes") or "").lower():
            continue
        out[c] = g
    return out


def champions(games: list, season: int) -> dict:
    """{conference: champion} off the title games that are final."""
    return {c: g["home"] if float(g["home_score"]) > float(g["away_score"]) else g["away"]
            for c, g in title_games(_split(games, season)[2], team_conferences(games)).items() if _final(g)}


def _records(games: list, season: int) -> tuple:
    """(wins, losses) by team, the regular season and the title games in."""
    played, _left, titles = _split(games, season)
    w, l = Counter(), Counter()
    for g in played + [t for t in titles if _final(t)]:
        hw = float(g["home_score"]) > float(g["away_score"])
        w[g["home"] if hw else g["away"]] += 1
        l[g["away"] if hw else g["home"]] += 1
    return w, l


def as_listed(seeds: list, games: list, season: int, ranks: dict | None = None, teams: dict | None = None) -> list:
    """The twelve with the first round's visitors as the scoreboard lists
    them. The committee's list stops at 25, so when no Group of Six side is on
    it the twelfth place is this module's guess (in 2026 the committee took
    Boise State); once the four games on the campuses of seeds 5 to 8 are
    listed, the visitor each names is the field."""
    team = {s["seed"]: s["team"] for s in seeds}
    guest = {g["home"]: g["away"] for g in games
             if g.get("season_type") == 3 and not g.get("neutral_site") and g.get("home") and g.get("away")
             and str(g.get("date") or "")[:10] in PLAYOFF_NIGHTS["first_round"]}
    want = {lo: guest[team[hi]] for hi, lo in FIRST_ROUND if guest.get(team.get(hi))}
    if all(team.get(n) == t for n, t in want.items()):
        return seeds
    confs, (w, l), rows = team_conferences(games), _records(games, season), {s["team"]: s for s in seeds}
    out = []
    for s in seeds:
        t = want.get(s["seed"], s["team"])
        if t == s["team"]:
            out.append(s)
            continue
        info = (teams or {}).get(t) or {}
        old = rows.get(t) or {}
        out.append({"seed": s["seed"], "team": t, "name": old.get("name") or info.get("nick") or info.get("name") or t,
                    "rank": old.get("rank") or (ranks or {}).get(t), "record": _record(w[t], l[t]),
                    "conference": confs.get(t, ""),
                    "bid": old.get("bid") or ("Group of Six's best" if confs.get(t) in G6 else "at large")})
    return out


def select_field(games: list, ranks: dict, season: int, teams: dict | None = None) -> list | None:
    """The twelve on selection day, or None while a Power Four champion is
    still to be crowned: the four champions, the Group of Six's
    highest-ranked team, Notre Dame in the top twelve, the rest at large,
    seeded 1-12 straight off the committee's final ranking. Each seed
    ``{seed, team, name, rank, record, conference, bid}``."""
    confs = team_conferences(games)
    champs = champions(games, season)
    if any(c not in champs for c in P4):
        return None
    w, l = _records(games, season)

    def rk(t):
        return ranks.get(t) or 99

    def name(t):
        info = (teams or {}).get(t) or {}
        return info.get("nick") or info.get("name") or t
    fbs = [t for t, c in confs.items() if _fbs(c)]
    pool = sorted(fbs, key=lambda t: (rk(t), -(w[t] - l[t]), t))
    field, why = [], {}
    for c in P4:
        field.append(champs[c])
        why[champs[c]] = f"{c} champion"
    g6 = next((t for t in pool if confs.get(t) in G6), None)
    if g6 is not None and g6 not in field:
        field.append(g6)
        why[g6] = "Group of Six's best"
    if NOTRE_DAME in fbs and rk(NOTRE_DAME) <= FIELD and NOTRE_DAME not in field:
        field.append(NOTRE_DAME)
        why[NOTRE_DAME] = "Notre Dame, top 12"
    for t in pool:
        if len(field) >= FIELD:
            break
        if t not in field and ranks.get(t):
            field.append(t)
            why.setdefault(t, "at large")
    if len(field) < FIELD:
        return None
    seeds = sorted(field, key=lambda t: (rk(t), -(w[t] - l[t]), t))
    return [{"seed": s, "team": t, "name": name(t), "rank": ranks.get(t), "record": _record(w[t], l[t]),
             "conference": confs.get(t, ""), "bid": why.get(t, "at large")} for s, t in enumerate(seeds, 1)]


def playoff_games(games: list, season: int) -> dict:
    """The games after selection day, by the two sides in each: ``{pair:
    {date, home, away, done, home_score, away_score, winner, bowl}}``. Two
    playoff teams meet after selection day only in the playoff."""
    lo = selection_day(season).isoformat()
    out = {}
    for g in games:
        day = str(g.get("date") or "")[:10]
        if day <= lo or not g.get("home") or not g.get("away"):
            continue
        done = _final(g)
        notes = str(g.get("notes") or "")
        bowl = notes.split(" at the ")[-1].split(" Presented by ")[0] if " at the " in notes else ""
        out[frozenset((g["home"], g["away"]))] = {
            "date": day, "home": g["home"], "away": g["away"], "done": done,
            "home_score": g.get("home_score") if done else None, "away_score": g.get("away_score") if done else None,
            "winner": ((g["home"] if float(g["home_score"]) > float(g["away_score"]) else g["away"]) if done else None),
            "bowl": bowl}
    return out


def playoff_bracket(seeds: list, post: dict) -> dict:
    """Every round from the twelve: the first round at the higher seed, each
    bye seed against its first-round game's winner, the semifinals and the
    title game in the bowls, each result ``post`` holds, and the champion."""
    team = {s["seed"]: s["team"] for s in seeds}
    seed_of = {s["team"]: s["seed"] for s in seeds}

    def game(gid, rnd, a, b, neutral, frm):
        if a and b and seed_of[b] < seed_of[a]:
            a, b = b, a
        known = post.get(frozenset((a, b))) if a and b else None
        g = {"id": gid, "round": rnd, "home": a, "away": b, "home_seed": seed_of.get(a), "away_seed": seed_of.get(b),
             "neutral": neutral, "date": (known or {}).get("date", ""), "bowl": (known or {}).get("bowl", ""),
             "done": bool(known and known["done"]), "home_score": None, "away_score": None, "winner": None,
             "from": frm}
        if known and known["done"]:
            flip = known["home"] != a
            g["home_score"] = known["away_score"] if flip else known["home_score"]
            g["away_score"] = known["home_score"] if flip else known["away_score"]
            g["winner"] = known["winner"]
        return g
    fr = [game(f"fr{k + 1}", "first_round", team[a], team[b], False, [])
          for k, (a, b) in enumerate(FIRST_ROUND)]
    qf = [game(f"qf{k + 1}", "quarterfinals", team[s], fr[j]["winner"], True, [fr[j]["id"]])
          for k, (s, j) in enumerate(QUARTERS)]
    sf = [game(f"sf{k + 1}", "semifinals", qf[x]["winner"], qf[y]["winner"], True, [qf[x]["id"], qf[y]["id"]])
          for k, (x, y) in enumerate(SEMIS)]
    fin = game("final", "final", sf[0]["winner"], sf[1]["winner"], True, ["sf1", "sf2"])
    return {"set": True, "seeds": seeds, "nights": {k: list(v) for k, v in PLAYOFF_NIGHTS.items()},
            "first_round": fr, "quarterfinals": qf, "semifinals": sf, "final": fin, "champion": fin["winner"]}


def playoff_odds(br: dict, net_of, hfa: float, sd: float, sims: int, rng) -> tuple:
    """Our line on each game still to play, and each team's chance to reach
    each round and win it, every result in kept."""
    lines = {}
    for rnd in ("first_round", "quarterfinals", "semifinals"):
        for g in br[rnd]:
            if g["home"] and g["away"] and not g["done"]:
                lines[g["id"]] = {"p_home": shown(win_prob(net_of(g["home"]), net_of(g["away"]), hfa, sd,
                                                           g["neutral"]), 1)}
    fin = br["final"]
    if fin["home"] and fin["away"] and not fin["done"]:
        lines["final"] = {"p_home": shown(win_prob(net_of(fin["home"]), net_of(fin["away"]), hfa, sd, True), 1)}
    reach = defaultdict(lambda: Counter())

    def play(g, a, b):
        if g["done"]:
            return g["winner"]
        p = win_prob(net_of(a), net_of(b), hfa, sd, g["neutral"])
        return a if rng.random() < p else b
    teams = [s["team"] for s in br["seeds"]]
    for _ in range(sims):
        fw = [play(g, g["home"], g["away"]) for g in br["first_round"]]
        qw = []
        for k, (s, j) in enumerate(QUARTERS):
            g = br["quarterfinals"][k]
            a, b = g["home"], fw[j]
            reach[a]["quarterfinals"] += 1
            reach[b]["quarterfinals"] += 1
            qw.append(play(g, a, b))
        sw = []
        for k, (x, y) in enumerate(SEMIS):
            a, b = qw[x], qw[y]
            reach[a]["semifinals"] += 1
            reach[b]["semifinals"] += 1
            g = br["semifinals"][k]
            sw.append(g["winner"] if g["done"] else play({"done": False, "neutral": True}, a, b))
        for t in sw:
            reach[t]["final"] += 1
        fin = br["final"]
        champ = fin["winner"] if fin["done"] else play({"done": False, "neutral": True}, sw[0], sw[1])
        reach[champ]["title"] += 1
    # 100% for a round a team has reached, 0% for one it can no longer reach; a round every run saw it reach, or none
    # did, with the game still to play, is neither.
    there = {"quarterfinals": {t for g in br["quarterfinals"] for t in (g["home"], g["away"]) if t},
             "semifinals": {t for g in br["semifinals"] for t in (g["home"], g["away"]) if t},
             "final": {t for t in (br["final"]["home"], br["final"]["away"]) if t},
             "title": {br["champion"]} - {None}}
    beaten = {t for g in br["first_round"] + br["quarterfinals"] + br["semifinals"] + [br["final"]] if g["done"]
              for t in (g["home"], g["away"]) if t != g["winner"]}
    chances = {t: {k: shown(reach[t][k], sims, t in there[k], t in beaten and t not in there[k]) for k in there}
               for t in teams}
    return lines, chances


def _leaders(fbs, conf_of, cw0, cl0, net, ranks, conf):
    ms = [i for i, c in enumerate(conf_of) if c == conf]
    return sorted(ms, key=lambda i: (cl0[i], -cw0[i], ranks.get(fbs[i], 99), -net[i]))


def bracket_today(fbs, conf_of, whole, cw0, cl0, net, ranks, name) -> dict:
    """The field if the season ended now: the poll as the ranking, today's
    conference leaders as the champions, the 2026 rules as the selection."""
    def rk(i):
        return ranks.get(fbs[i]) or 99
    pool = sorted(range(len(fbs)), key=lambda i: (rk(i), -net[i]))
    field, why = [], {}
    for c in P4:
        top = _leaders(fbs, conf_of, cw0, cl0, net, ranks, c)
        if top:
            field.append(top[0])
            why[top[0]] = f"{c} leader"
    g6 = next((i for i in pool if conf_of[i] in G6), None)
    if g6 is not None and g6 not in field:
        field.append(g6)
        why[g6] = "Group of Six's best"
    nd = fbs.index(NOTRE_DAME) if NOTRE_DAME in fbs else None
    if nd is not None and rk(nd) <= FIELD and nd not in field:
        field.append(nd)
        why[nd] = "Notre Dame, top 12"
    for i in pool:
        if len(field) >= FIELD:
            break
        if i not in field:
            field.append(i)
            why.setdefault(i, "at large")
    seeds = sorted(field, key=lambda i: (rk(i), -net[i]))
    out = [{"seed": s, "team": fbs[i], "name": name(fbs[i]), "rank": ranks.get(fbs[i]),
            "record": _record(*whole[i]), "conference": conf_of[i], "bid": why.get(i, "at large")}
           for s, i in enumerate(seeds, 1)]
    out_next = [i for i in pool if i not in field and ranks.get(fbs[i])][:4]
    return {"seeds": out,
            "first_four_out": [{"team": fbs[i], "name": name(fbs[i]), "rank": ranks.get(fbs[i]),
                                "record": _record(*whole[i])} for i in out_next]}


def standings(fbs, conf_of, w0, l0, cw0, cl0, ranks, name, whole) -> dict:
    """Each Power Four and Group of Six conference, by conference record. ``whole`` is each team's record with its
    conference's title game in, which is what the page prints; a title game is in no conference record."""
    out = {}
    for c in P4 + G6:
        ms = [i for i, x in enumerate(conf_of) if x == c]
        ms.sort(key=lambda i: (cl0[i], -cw0[i], l0[i], -w0[i], ranks.get(fbs[i], 99)))
        if ms:
            out[c] = [{"team": fbs[i], "name": name(fbs[i]), "rank": ranks.get(fbs[i]),
                       "conf": _record(cw0[i], cl0[i]), "all": _record(*whole[i])} for i in ms]
    return out


def load_season(season: int, today: _dt.date) -> list:
    """The season's FBS slate off the scoreboard cache, each day on the
    lifetime it needs: settled days on the day the futures board already
    keeps them, the last three days and today on half an hour so a result
    lands within the hour, the weeks to come on six hours (a schedule moves
    rarely, and the college build runs every cycle)."""
    from .sources import cfbdata
    lo = _dt.date(int(season), 8, 20)
    hi = ccg_start(season) + _dt.timedelta(days=3)
    near = max(lo, today - _dt.timedelta(days=3))
    games = []
    spans = ((lo, near - _dt.timedelta(days=1), 24 * 3600),
             (near, min(hi, today), 30 * 60),
             (max(near, today + _dt.timedelta(days=1)), hi, 6 * 3600))
    for a, b, ttl in spans:
        if a <= b:
            games += cfbdata.load_range(a.isoformat(), b.isoformat(), ttl=ttl)
    return games


def load_postseason(season: int, today: _dt.date) -> list:
    """The days after selection day that have come, off the scoreboard: the
    last three on half an hour so a result lands within the hour, the rest
    on a day's cache. And, from selection day, the playoff nights still to
    come on SCHEDULE_TTL: once the scoreboard lists a game, its night and
    its bowl show on the bracket before it is played (a game still to play
    is never a result, and `_split` leaves the postseason out of the race)."""
    from .sources import cfbdata
    lo = selection_day(season) + _dt.timedelta(days=1)
    end = _dt.date(season + 1, *PLAYOFF_END)
    hi = min(today, end)
    games = []
    if lo <= hi:
        near = max(lo, today - _dt.timedelta(days=3))
        for a, b, ttl in ((lo, near - _dt.timedelta(days=1), 24 * 3600), (near, hi, 30 * 60)):
            if a <= b:
                games += cfbdata.load_range(a.isoformat(), b.isoformat(), ttl=ttl)
    if today >= selection_day(season):
        for night in sorted({n for ns in PLAYOFF_NIGHTS.values() for n in ns}):
            if today < _dt.date.fromisoformat(night) <= end:
                games += cfbdata.load_range(night, night, ttl=SCHEDULE_TTL)
    return games


#: Where selection day's twelve are kept: the polls after the bowls are not
#: the committee's, so the field is computed once and read back after.
SELECTION_FILE = "data/cfp_selection_{season}.json"


def selected(season: int, day: _dt.date, games: list, ranks: dict, poll: dict | None,
             teams: dict | None = None, path: str | None = None) -> list | None:
    """The twelve, once selection day has come: read back when kept;
    otherwise named from a committee ranking dated selection day or later
    with all four Power Four champions crowned, and kept. None before."""
    import json
    import os
    from pathlib import Path
    if day < selection_day(season):
        return None
    p = Path(path or Path(__file__).resolve().parents[1] / SELECTION_FILE.format(season=season))
    kept = None
    try:
        got = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(got, dict) and len(got.get("seeds") or []) == FIELD:
            kept = got
    except (OSError, ValueError):
        pass
    poll = poll or {}
    if kept is None:
        if poll.get("kind") != "cfp" or str(poll.get("date") or "") < selection_day(season).isoformat():
            return None
        named = select_field(games, ranks or {}, season, teams)
        if not named:
            return None
        kept = {"season": season, "ranking": poll.get("name"), "ranking_date": poll.get("date"), "seeds": None}
    else:
        named = kept["seeds"]
    # The games themselves have the last word on who is in (as_listed), also
    # on a field kept before the scoreboard had them.
    field = as_listed(named, games, season, ranks, teams)
    if field != kept["seeds"]:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(kept, seeds=field), indent=1), encoding="utf-8")
        os.replace(tmp, p)
    return field


def publish(ratings: dict, fit, day: _dt.date, teams: dict | None = None,
            out_path: str = "web/data/cfp_race.json") -> str:
    """Build the race off the board's own ratings and write it through the
    gate. Returns the build-log line. In season only: before the first
    Saturday of September or after the title weekend there is no race."""
    from pathlib import Path
    from . import gate
    from .sources import cfbdata
    season = season_of(day)
    if not (_dt.date(season, 9, 1) <= day <= _dt.date(season + 1, *PLAYOFF_END)):
        return "playoff race: out of season, not built"
    games = load_season(season, day) + load_postseason(season, day)
    # Each school under the code its name and logo are kept by, the poll's too.
    from .cfbteams import site_code
    games = [{**g, "home": site_code(g.get("home")), "away": site_code(g.get("away"))} for g in games]
    if not games:
        return "playoff race: no games read off the scoreboard, not built"
    poll = None
    ranks = None
    try:
        poll = cfbdata.parse_rankings(cfbdata.fetch_rankings())
        ranks = {site_code(t): n for t, n in (poll.pop("ranks", None) or {}).items()} or None
    except Exception:                                         # noqa: BLE001
        poll = None
    if not ranks:
        ranks = current_ranks(games, day.isoformat())
        poll = {"name": "the poll on the scoreboard", "kind": "scoreboard"}
    twelve = selected(season, day, games, ranks, poll, teams)
    # PLAYED OUT AGAIN ONLY WHEN SOMETHING IT READS HAS MOVED (engine/
    # racecache): a score, a game left, the poll, a rating, the day.
    from . import racecache
    p = Path(out_path)
    inputs = racecache.key("cfb", SIMS, day.isoformat(), games, ratings, float(fit.home_field),
                           float(fit.margin_sd), ranks, poll, teams, twelve,
                           racecache.source_of(__file__))
    held = racecache.kept(p, inputs)
    if held:
        return (f"playoff race: no score, poll or rating has moved since "
                f"{str(held['generated_at'])[:16].replace('T', ' ')} — kept")
    out = build(games, ratings, float(fit.home_field), float(fit.margin_sd),
                day.isoformat(), ranks=ranks, poll=poll, teams=teams, selection=twelve)
    out["inputs"] = inputs
    out["generated_at"] = _dt.datetime.now().isoformat(timespec="seconds")
    p.parent.mkdir(parents=True, exist_ok=True)
    gate.publish(out, p, p.name)
    # The Futures page beside it, off the same run, so the two never say two numbers for one chance. Prices already kept
    # only (a build never spends), and never at the race's expense.
    try:
        fut = write_futures(out, p.with_name("futures_cfb.json"), full_names(teams))
    except Exception as exc:                                  # noqa: BLE001
        fut = f"futures not written ({type(exc).__name__}: {exc})"
    if out.get("bracket"):
        br = out["bracket"]
        return (f"playoff bracket: {sum(g['done'] for g in bracket_games(br))} of 11 games played"
                + (f" — {br['champion']} the champion" if br.get("champion") else "") + f"; {fut}")
    top = ", ".join(f"{r['team']} {out['chances'][r['team']]['playoff']:.0%}"
                    for r in out["teams"][:4] if r["team"] in out["chances"])
    return (f"playoff race: {len(out['teams'])} contenders over {out['games_left']} "
            f"games left ({out['poll'].get('name')}) — {top}; {fut}")


# --- the Futures page, off the same run -----------------------------------------------------------
#: What the page says of itself. "Not from reading a price" and the rest is every futures page's (futures_build.DOCTRINE).
FUTURES_DOCTRINE = (
    "Every number here is the playoff page's own: the rest of the college season played out thousands of times, the "
    "twelve named and the bracket played, not from reading a price. Futures are the market a book posts earliest and "
    "revisits least, which is where the edge argument comes from — and the market least likely to hold a sure thing, "
    "because the horizon is months and the stake is tied up for all of it.")
RACE_HOW = (
    "Each game left is one draw at the win chance the college board prices with: ratings adjusted for every opponent, "
    "and home field off a neutral site. The two best conference records meet for each conference's title. The twelve are "
    "the four big conferences' champions, the best team of the other six, Notre Dame if it is in the top twelve, and the "
    "rest by our stand-in for the committee, which no model has. Assumed, and worth knowing: ratings hold for the rest "
    "of the season, with no injuries, and every game is independent.")
BRACKET_HOW = (
    "The twelve are named, so only the bracket is left. Each game still to play is one draw at our win chance, the first "
    "round at the higher seed and the rest on neutral fields, and every result so far is kept: 100% and 0% are only for "
    "what has happened. Assumed, and worth knowing: ratings hold through the playoff, with no injuries.")
#: Rows the page lists while the season is on.
FUTURES_ROWS = 25
ROUNDS = ("first_round", "quarterfinals", "semifinals")


def bracket_games(br: dict) -> list:
    """The playoff's eleven games, first round to final."""
    return [g for rnd in ROUNDS for g in br[rnd]] + [br["final"]]


def full_names(teams: dict | None) -> dict:
    """{a school's whole name, as a book writes it: its code}, off the board's own teams."""
    return {i["name"]: t for t, i in (teams or {}).items() if isinstance(i, dict) and i.get("name")}


def win_band(ps: list) -> tuple:
    """(10th, 90th percentile) of how many of these games are won, each its own draw: worked out, not played out."""
    dist = [1.0]
    for p in ps:
        dist = [(dist[k] * (1.0 - p) if k < len(dist) else 0.0) + (dist[k - 1] * p if k else 0.0)
                for k in range(len(dist) + 1)]

    def at(q):
        return next((k for k in range(len(dist)) if sum(dist[:k + 1]) >= q - 1e-9), len(dist) - 1)
    return at(0.10), at(0.90)


def _wl(record) -> tuple:
    w, l = (int(x) for x in str(record or "0-0").split("-")[:2])
    return w, l


def futures_payload(race: dict, prices: dict | None = None, price_note: str = "") -> dict:
    """The Futures page's shape (futuresdata.project's) off a race: every contender's record, projected wins with a
    band, and its chances; from selection day the twelve, each one's chance to reach each round left and win it."""
    from .cfb.talent import prior_weight
    from .futures import rounds_left
    prices, ch, br = prices or {}, race.get("chances") or {}, race.get("bracket") or {}
    champs, sims = race.get("champions") or {}, int(race.get("sims") or 0)
    rows, share = [], 0.0

    def row(r, w, l, **chance):
        conf = r.get("conference") or ""
        return {"team": r["team"], "name": r.get("name") or r["team"],
                "conference": "Independent" if conf == INDEPENDENTS else conf, "wins": w, "losses": l,
                "p_division": None, **chance}                 # college football has no divisions

    if br.get("set"):
        done = [g for g in bracket_games(br) if g["done"]]
        for s in br["seeds"]:
            t, c, (w, l) = s["team"], ch.get(s["team"]) or {}, _wl(s.get("record"))
            w += sum(g["winner"] == t for g in done)
            l += sum(t in (g["home"], g["away"]) and g["winner"] != t for g in done)
            rows.append(row(s, w, l, seed=s["seed"], p_playoffs=1.0, p_semifinals=c.get("semifinals"),
                            p_conference=(float(champs[s["conference"]] == t) if s.get("conference") in champs else None),
                            p_final=c.get("final"), p_title=c.get("title") or 0.0))
        rows.sort(key=lambda r: (-r["p_title"], -(r["p_final"] or 0), -(r["p_semifinals"] or 0), r["seed"]))
        won = next((s["name"] for s in br["seeds"] if s["team"] == br.get("champion")), "")
        left = sum(not g["done"] for g in bracket_games(br))
        # Those still in it, as the playoff page lists them; with a champion, all twelve and how far each one went.
        still = [r for r in rows if won or r["p_title"]]
        said = {**rounds_left(still, [("Semis", "p_semifinals"), ("Final", "p_final")]), "how": BRACKET_HOW,
                "sub": (f"the {race.get('season')} season is over: {won} won the title." if won else
                        f"each team’s chance to get there, over {sims:,} simulated playoffs.")}
        shown_rows = len(still)
    else:
        table = [sum(_wl(r.get("all"))) for t in (race.get("standings") or {}).values() for r in t]
        share = prior_weight(round(sum(table) / len(table))) if table else 0.0
        for r in race.get("teams") or []:
            c = ch.get(r["team"])
            if not c:
                continue
            w, l = _wl(r.get("record"))
            lo, hi = win_band([float(g["p"]) for g in (race.get("remaining") or {}).get(r["team"]) or []])
            rows.append(row(r, w, l, proj_wins=float(c["proj"][0]), proj_wins_lo=w + lo, proj_wins_hi=w + hi,
                            p_playoffs=c["playoff"], p_conference=c["conf"], p_title=c["title"]))
        rows.sort(key=lambda r: (-r["p_title"], -r["p_playoffs"], -(r["p_conference"] or 0), r["team"]))
        # The games on the schedule, and the title games with a champion still to come.
        left = int(race.get("games_left") or 0) + sum(c in P4 + G6 and c not in champs for c in race.get("standings") or {})
        # The playoff first: a phone has room for one of the two.
        said = {"labels": {"div": "Playoff", "po": "Conf title"},
                "columns": {"div": "p_playoffs", "po": "p_conference"}, "how": RACE_HOW}
        shown_rows = FUTURES_ROWS
    for r in rows:
        p = prices.get(r["team"])
        if p:
            r.update(title_odds=p["odds"], title_book=p["book"], title_implied=p["implied"],
                     title_edge_pts=round((r["p_title"] - p["implied"]) * 100, 1))
    out = {"sport": "cfb", "season": race.get("season"), "teams": rows, "trials": sims, "fixtures_remaining": left,
           "champion": br.get("champion"), "prior_share": round(share, 2),
           "note": ("no team has played enough yet: every rating here is last season’s and what each roster brings back"
                    if share >= 0.5 else ""),
           "priced": len([r for r in rows if r.get("title_odds") is not None]), "rows_shown": shown_rows,
           "doctrine": FUTURES_DOCTRINE, "season_totals": [], "race_built": race.get("generated_at"),
           "generated_at": _dt.datetime.now().isoformat(timespec="seconds"), **said}
    out["labels"]["group"] = "Conf"
    if price_note and not out["priced"]:
        out["price_note"] = price_note
    return out


def title_prices(names: dict, cache_only: bool = True) -> tuple:
    """(``{team: {"odds", "book", "implied"}}``, why it is empty): the national title's best price per school, matched by
    whole name, never guessed (`oddsapi.parse_outrights`). Kept prices only unless asked: a build never spends."""
    try:
        from .sources import oddsapi
        payload, _ = oddsapi.fetch_outrights("cfb", cache_only=cache_only)
        got = oddsapi.parse_outrights(payload, names)
    except Exception as exc:                                  # noqa: BLE001
        return {}, f"{type(exc).__name__}: {exc}"
    if got:
        return got, ""
    return {}, ("no title prices kept yet — futures_build.py cfb --odds pulls them" if cache_only
                else "the futures market answered with no prices for college football")


def write_futures(race: dict, path, names: dict | None = None) -> str:
    """futures_cfb.json off ``race``, through the gate (paid whole). Returns the build log's part."""
    from pathlib import Path
    from . import gate
    prices, why = title_prices(names or {})
    out = futures_payload(race, prices, why)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    gate.publish(out, path, path.name)
    return f"futures: {len(out['teams'])} team(s), {out['priced']} priced"


def futures_from_race(race_path: str = "web/data/cfp_race.json", live_odds: bool = False,
                      today: _dt.date | None = None) -> dict | None:
    """The Futures payload off the race last built (its full copy), for futures_build.py; with ``live_odds`` the
    one-credit title pull. None when there is no race of the season ``today`` belongs to."""
    import json
    from pathlib import Path
    from . import gate
    try:
        race = json.loads(Path(gate.board_source(Path(race_path))).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not race.get("chances") or race.get("season") != season_of(today or _dt.date.today()):
        return None
    names = full_names((gate.full_board("cfb.json") or {}).get("teams"))
    prices, why = title_prices(names, cache_only=not live_odds)
    return futures_payload(race, prices, why)
