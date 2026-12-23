"""Synthetic local inputs only. No archive content or feeds required."""
import datetime as dt
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import nba_recap as rec


def inputs(now):
    day = now.date() - dt.timedelta(days=1)
    tip = dt.datetime.combine(day, dt.time(20), rec.ET).astimezone(dt.timezone.utc).isoformat()
    away = dict(teamTricode="ATL", score=90, statistics=dict(threePointersMade=8, threePointersAttempted=20))
    home = dict(teamTricode="BOS", score=99, statistics=dict(threePointersMade=10, threePointersAttempted=30))
    game = dict(gameId="0029900123", gameStatus=3, gameDateEst=str(day), gameDateTimeUTC=tip,
                awayTeam=away, homeTeam=home)
    bundle = dict(verified_at=now.isoformat(), box=dict(game=game),
                  schedule=dict(leagueSchedule=dict(gameDates=[dict(games=[game])])))
    grade = dict(status="graded", right=1, graded=4, call=dict(team="ATL", right=False),
                 ratings=dict(team="BOS", status="right"), sim=dict(team="ATL", status="wrong"))
    doc = dict(sport="nba", date=str(day), kickoff=tip, away="ATL", home="BOS",
               final=dict(away=90, home=99), picks=["SECRET"],
               report=dict(date=str(day), away="ATL", home="BOS", kept="SECRET", graded=grade,
                           sections=[dict(key="private", text="SECRET")]))
    return bundle, doc


def test_fail_closed():
    now = rec.instant("2026-03-09T00:30:00-04:00")
    for bad in ("pending", "missing", "score", "wrong", "stale", "ambiguous", "other", "ungraded", "yesterday"):
        b, d = inputs(now)
        if bad == "pending":
            b["box"]["game"]["gameStatus"] = 2
        elif bad == "missing":
            d["report"]["kept"] = ""
        elif bad == "score":
            d["final"]["home"] = 98
        elif bad == "wrong":
            d["report"]["graded"]["sim"]["status"] = "right"
        elif bad == "stale":
            b["verified_at"] = "2026-03-08T15:00:00Z"
        elif bad == "ambiguous":
            b["schedule"]["leagueSchedule"]["gameDates"] *= 2
        elif bad == "other":
            d["sport"] = "wnba"
        elif bad == "ungraded":
            d["report"]["graded"]["status"] = "pending"
        else:
            b, d = inputs(now - dt.timedelta(days=1))
        try:
            rec.project(b, d, now)
        except ValueError:
            continue
        raise AssertionError(bad)
    assert rec.project(*inputs(now), now)["date"] == "2026-03-08"


def test_cli_review_only():
    b, d = inputs(dt.datetime.now(rec.ET))
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        path = rec.reportarchive.path_for(base, "nba", d["date"], "ATL", "BOS")
        path.parent.mkdir(parents=True)
        with gzip.open(path, "wt") as stream:
            json.dump(d, stream)
        src = base / "input.json"
        src.write_text(json.dumps(b))
        cmd = [sys.executable, str(ROOT / "tools/nba_recap.py"), str(src), tmp, tmp]
        subprocess.run(cmd, check=True)
        page = base / "review-0029900123.html"
        html = page.read_text()
        assert "Review only" in html and "noindex" in html and "1 of 4" in html
        assert all(k not in html for k in ("SECRET", "picks", "<script", "canonical"))
        assert subprocess.run(cmd, capture_output=True).returncode != 0 and page.read_text() == html


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
