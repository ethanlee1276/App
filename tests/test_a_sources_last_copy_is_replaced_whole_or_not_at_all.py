"""A feed's last good copy is swapped for the new one whole, or stays as it was.

30 December 2026, the audit of what happens when something breaks. The copy kept on the disk is what every reader
answers with when a feed fails. `fetch_text` has written beside it and swapped since 1 October, when a full disk cut
nflverse's schedule short and the NFL board stood still for ten hours; the JSON readers (ESPN, the NHL, the NBA, the
standings, the weather, the coins) still wrote straight over it. A full disk or a restart in the middle of a write cost
the copy, and the disk's error came up in the caller of a page the feed had just answered. College football's data
service kept a page before it knew the page was JSON, and the fight feed's half a file stopped every read for three days.

Run directly: `python3 tests/test_a_sources_last_copy_is_replaced_whole_or_not_at_all.py`
"""
import io
import json
import os
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("CFBD_API_KEY", "k")

from engine.sources import cfbd, espnmma, fetch as F, onchain, solrpc     # noqa: E402

OLD, NEW = {"v": "the last good one", "pad": "x" * 400}, {"v": "tonight's", "pad": "y" * 400}
URL = "https://feed.example/x"
MODS = (F, cfbd, espnmma, onchain, solrpc)

#: Every reader that keeps a copy: its name, and how it is asked for the page called ``n``.
READERS = {
    "fetch_text": lambda n: json.loads(F.fetch_text(URL, n, ttl=60)),
    "fetch_json": lambda n: F.fetch_json(URL, n, ttl=60),
    "cfbd": lambda n: cfbd._get("/x", {}, n, ttl=60),
    "espnmma": lambda n: espnmma._get_json(URL, n, ttl=60),
    "onchain": lambda n: onchain._post_json(URL, {}, n, ttl=60),
}


class _Site:
    """The feed answers ``body``; ``disk`` breaks a write part way (an exception raised after half is on the disk)."""

    def __init__(self, body, disk=None, had=OLD):
        self.body, self.disk, self.had = body, disk, had

    def __enter__(self):
        self.dir = Path(tempfile.mkdtemp())
        self.was = urllib.request.urlopen, [m.CACHE_DIR for m in MODS], Path.write_text, espnmma.FETCH_PAUSE_S
        urllib.request.urlopen = lambda req, timeout=None: io.BytesIO(self.body)
        for m in MODS:
            m.CACHE_DIR = self.dir
        espnmma.FETCH_PAUSE_S = 0
        self.path = self.dir / "page.json"
        if self.had is not None:
            self.path.write_text(json.dumps(self.had) if isinstance(self.had, dict) else self.had, encoding="utf-8")
            old = time.time() - 3600
            os.utime(self.path, (old, old))
        real, disk = Path.write_text, self.disk
        if disk is not None:
            def cut(p, text, *a, **k):
                real(p, text[:len(text) // 2], *a, **k)
                raise disk
            Path.write_text = cut
        return self

    def __exit__(self, *a):
        urllib.request.urlopen, dirs, Path.write_text, espnmma.FETCH_PAUSE_S = self.was
        for m, d in zip(MODS, dirs):
            m.CACHE_DIR = d

    def copy(self):
        return json.loads(self.path.read_text(encoding="utf-8"))


def test_a_full_disk_costs_neither_the_answer_nor_the_copy():
    for name, ask in READERS.items():
        with _Site(json.dumps(NEW).encode(), disk=OSError(28, "No space left on device")) as s:
            assert ask("page.json") == NEW, (name, "the feed answered, and the caller did not get it")
            assert s.copy() == OLD, (name, "the last good copy is gone")
            assert [p.name for p in s.dir.iterdir()] == ["page.json"], (name, "left a cut file behind")


def test_a_restart_in_the_middle_of_a_write_leaves_the_copy():
    for name, ask in READERS.items():
        with _Site(json.dumps(NEW).encode(), disk=KeyboardInterrupt()) as s:
            try:
                ask("page.json")
            except KeyboardInterrupt:
                pass
            assert s.copy() == OLD, (name, "the last good copy is gone")


def test_a_page_that_is_not_json_is_never_kept():
    for name in ("fetch_json", "cfbd", "espnmma", "onchain"):
        for body in (b"<!DOCTYPE html><html>busy</html>", b"", b'{"v": "ton'):
            with _Site(body) as s:
                try:
                    READERS[name]("page.json")
                except RuntimeError:
                    pass
                assert s.copy() == OLD, (name, body)


def test_half_a_file_from_before_is_asked_for_again():
    for name in ("fetch_json", "cfbd", "espnmma", "onchain"):
        with _Site(json.dumps(NEW).encode(), had='{"v": "the la') as s:
            now = time.time()
            os.utime(s.path, (now, now))                          # still inside its time: this is what a reader opens
            assert READERS[name]("page.json") == NEW and s.copy() == NEW, name


def test_what_a_cut_write_left_is_cleared_after_a_day():
    d = Path(tempfile.mkdtemp())
    for name, age in (("page.json.123.7f.tmp", 2 * 86400), ("new.json.124.7f.tmp", 60), ("games.csv", 9 * 86400)):
        (d / name).write_text("x")
        os.utime(d / name, (time.time() - age,) * 2)
    assert F.prune_ephemeral(d, force=True)["removed"] == 1
    assert sorted(p.name for p in d.iterdir()) == ["games.csv", "new.json.124.7f.tmp"]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
