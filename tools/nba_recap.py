"""Build one local review file from NBA LiveData and a kept Qellys report. No network."""
import argparse
import datetime as dt
import gzip
import json
from pathlib import Path
import re
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import reportarchive, reportrecord
from engine.sources.nbadata import parse_schedule_day

ET = ZoneInfo("America/Detroit")
TEAMS = set("ATL BOS BKN CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK OKC ORL PHI PHX POR SAC SAS TOR UTA WAS".split())


def require(ok):
    if not ok:
        raise ValueError("Missing, ambiguous or inconsistent final or audit")


def instant(value):
    stamp = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(stamp.tzinfo is not None)
    return stamp.astimezone(ET)


def number(n, cap=300):
    require(type(n) is int and 0 <= n <= cap)
    return n


def project(bundle, doc, now):
    """Project only typed facts. Never serialize an archive, prose, team names or tickets."""
    g = bundle["box"]["game"]
    yesterday = (now.astimezone(ET).date() - dt.timedelta(days=1)).isoformat()
    slate = parse_schedule_day(bundle["schedule"], yesterday)
    games = [r for r in slate if r["game_id"] == g["gameId"] or
             (r["away"], r["home"]) == (doc["away"], doc["home"])]
    require(len(games) == 1)
    game = games[0]
    require(game["status"] == 3 and game["game_id"] == g["gameId"])
    tip = instant(game["kickoff"])
    day = tip.date().isoformat()
    require(day == (now.astimezone(ET).date() - dt.timedelta(days=1)).isoformat())
    verified = instant(bundle["verified_at"])
    require(tip < verified <= now and now - verified <= dt.timedelta(hours=6))
    gid = g["gameId"]
    require(re.fullmatch(r"00[245][0-9]{7}", gid) and g["gameStatus"] == 3)
    teams = [g[k] for k in ("awayTeam", "homeTeam")]
    a, h = [t["teamTricode"] for t in teams]
    require(a in TEAMS and h in TEAMS and a != h)
    require((doc["sport"], doc["date"], doc["away"], doc["home"]) == ("nba", day, a, h))
    require(instant(doc["kickoff"]) == tip)
    rep = doc["report"]
    require(rep.get("kept") and rep["graded"]["status"] == "graded")
    require((rep["away"], rep["home"], rep["date"][:10]) == (a, h, day))
    row = reportrecord.row_of(doc)
    scores = [number(t["score"]) for t in teams]
    require(scores[0] != scores[1] and scores == [row["final"]["away"], row["final"]["home"]])
    require((game["away"], game["home"]) == (a, h))
    require(scores == [game["away_score"], game["home_score"]])
    shots = []
    for team in teams:
        stats = team["statistics"]
        made, attempts = [number(stats[k]) for k in ("threePointersMade", "threePointersAttempted")]
        require(made <= attempts and made * 3 <= team["score"])
        shots.append([made, attempts])
    gr = rep["graded"]
    right, total = number(gr["right"]), number(gr["graded"])
    require(right <= total and total > 0 and row["reads"] == [right, total])
    require(type(gr["call"]["right"]) is bool)
    winner = a if scores[0] > scores[1] else h
    checks = []
    for key in ("call", "ratings", "sim"):
        require(gr[key]["team"] in (a, h))
        hit = row["call"]["right"] if key == "call" else row[key] == "right"
        require(hit == (gr[key]["team"] == winner))
        checks.append("right" if hit else "wrong")
    return dict(id=gid, date=day, verified=verified.isoformat(timespec="minutes"),
                teams=[a, h], scores=scores, threes=shots, reads=[right, total], checks=checks)


def render(f):
    # Private helper accepts only project() output or reviewed public facts in the editorial build.
    gid, day = f["id"], f["date"]
    a, h = f["teams"]
    x, y = f["scores"]
    (am, att), (hm, htt) = f["threes"]
    right, total = f["reads"]
    call, rating, sim = f["checks"]
    link = f"https://www.nba.com/game/{a.lower()}-vs-{h.lower()}-{gid}"
    css = (ROOT / "web/recap-nba-0041500407.html").read_text().split("<style>")[1].split("</style>")[0]
    mark = '<meta name="robots" content="noindex">'
    label = "Review only"
    margin = 3 * abs(am - hm)
    leader = a if am > hm else h
    angle = (f"{leader} scored {margin} more points from three" if margin else "Both teams matched each other from three")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>{a} {x}, {h} {y} · {day} | Qellys Book NBA recap</title>
{mark}
<style>{css}</style>
</head>
<body>
<main>
<header><img src="/logo-qb.png" alt="" width="34" height="34">Qellys Book <span>{label}</span></header>
<section>
<small><time datetime="{day}">{dt.date.fromisoformat(day):%B %d, %Y}</time> · Detroit time</small>
<h2>NBA · Final</h2>
<div class="score">{a} <b>{x}</b></div>
<div class="score">{h} <b>{y}</b></div>
</section>
<article>
<h1>{angle}</h1>
<p>{a} made {am} of {att} threes. {h} made {hm} of {htt}. The final margin was {abs(x-y)} points.</p>
<section>
<h2>Qellys Book · Pregame report audit</h2>
<p><strong>{right} of {total} reads right</strong></p>
<p>Game call · {call}<br>Team ratings · {rating}<br>Simulation · {sim}</p>
<small>These three checks are separate from the graded reads. This audit covers one game.</small>
</section>
</article>
<footer>
<h2>Official NBA sources</h2>
<a href="{link}">Game summary</a>
<a href="{link}/box-score">Box score</a>
<a href="{link}/play-by-play">Play-by-play</a>
<p>Game {gid} · Source checked <time datetime="{f['verified']}">{instant(f['verified']):%b %d, %Y at %I:%M %p ET}</time></p>
<p>Corrections · Original edition. Changes will be dated here.</p>
<a href="/privacy.html">Privacy</a>
</footer>
</main>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("built", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    now = dt.datetime.now(ET)
    bundle = json.loads(args.bundle.read_text())
    g = bundle["box"]["game"]
    day = (now.date() - dt.timedelta(days=1)).isoformat()
    a, h = g["awayTeam"]["teamTricode"], g["homeTeam"]["teamTricode"]
    require(a in TEAMS and h in TEAMS)
    path = reportarchive.path_for(args.built, "nba", day, a, h)
    with gzip.open(path, "rt") as stream:
        facts = project(bundle, json.load(stream), now)
    out = args.out.resolve()
    require(not out.is_relative_to(ROOT / "web"))
    html = render(facts)
    with (out / ("review-" + facts["id"] + ".html")).open("x", encoding="utf8") as fp:
        fp.write(html)


if __name__ == "__main__":
    main()
