"""Two builds at once never write into each other's half-written file (30 December 2026).

Seven files a board's build keeps were written beside under one name for everybody ("reportkeep_nba.json.tmp"), so the
second build opened the first one's half and each wrote on. Two builds of one league started together tore the file that
holds what a posted game's report said 6 times in 100 pairs (basketball) and once in 70 (hockey), and a torn one is set
aside by the next build. The board itself had the same fault on 4 December (test_two_builds_of_one_board_both_publish).
Each writer now puts its text under a name of its own (engine/wholefile.put): 0 torn in 60 pairs of each league."""
import builtins
import io
import json
import os
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())

from engine import cfbteams, hoopsdown, ideas, ingest, reportlog      # noqa: E402
from engine.nba import window                                         # noqa: E402

LONG = "x" * 9000                          # the other build's text is the longer one: what is left of it shows


def _man(who):
    return {"AAA@BBB": {"kick": 1.0, "at": 1.0, "down": {who: 31.0}, "bare": {}, "priced": {}, "team": {who: "AAA"}}}


def _writers(d: Path) -> dict:
    """{what: (the file, a build's write of ``text`` into it)}"""
    keep, names, ids, down = d / "reportkeep_nba.json", d / "cfb_teams.json", d / "cfb_ids.json", d / "hoops_down.json"
    mins, key = d / "nba_minutes_window.json", d / "cfb_rekey.json"
    hoopsdown.path = lambda: str(down)
    window._path = lambda: str(mins)
    window.measure = lambda conn, sport, season: {"n": 1, "by": conn}
    window.choose = lambda m: "season"
    ingest._rekey_state_path = lambda: str(key)
    ingest.remap_cfb_team_keys = lambda conn, mapping: {"teams": len(conn) if len(conn) < 9 else conn}
    return {"the reports kept before the start": (keep, lambda t: reportlog._write(keep, {"games": {"g": t}})),
            "the night's ideas": (d / "ideas_nba.json", lambda t: ideas.write("nba", {"ideas": t}, d)),
            "the schools' names": (names, lambda t: cfbteams.remember({f"School {i}": t[:60] for i in range(len(t) // 60 + 1)}, str(names))),
            "the schools' numbers": (ids, lambda t: cfbteams.remember_ids({str(i): t[:6] for i in range(1, len(t) // 60 + 2)}, str(ids))),
            "the men a book took down": (down, lambda t: hoopsdown.note("nba", "2026-12-30", _man(t), now=1.0)),
            "the minutes window": (mins, lambda t: window.window_for(t, "nba", "2026-12-30")),
            "the schools' new keys": (key, lambda t: ingest.remap_cfb_team_keys_paced(t, {"1": "AAA"}, now=1e6))}


def _meet(write):
    """One build opens its half-written file; the other then writes the same file from start to end; the first goes on."""
    real, met = builtins.open, []

    def opened(file, mode="r", *a, **k):
        fh = real(file, mode, *a, **k)
        if "w" in mode and ".tmp" in str(file) and not met and threading.current_thread() is threading.main_thread():
            met.append(1)
            other = threading.Thread(target=write, args=(LONG,))
            other.start()
            other.join()
        return fh
    builtins.open = io.open = opened
    try:
        write("me")
    finally:
        builtins.open = io.open = real
    assert met, "the first build never wrote beside"


def test_the_file_is_whole_when_two_builds_write_it_together():
    d, torn = Path(tempfile.mkdtemp()), []
    for what, (path, write) in _writers(d).items():
        try:
            _meet(write)
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            torn.append(f"{what}: {type(exc).__name__}")
    assert not torn, torn
    assert not list(d.glob("*.tmp")), "a half was left behind"


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
