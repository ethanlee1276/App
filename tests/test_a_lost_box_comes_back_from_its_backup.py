"""The box is lost: everything only it held comes back from the nightly backup, by the steps the guide gives.

30 December 2026, the audit of what happens when something breaks. No restore had been tried on a whole data folder. On
a made-up one six things did not come back: every fit the numbers rest on (data/models), the forward tests' own book
(shadow.db), the key every phone's alerts are tied to (data/push), the key behind the unsubscribe link in every email
already sent (data/unsub.key), every finished report kept for good (data/built/report_archive), and the fighters' notes,
part of them typed by hand (data/ufc_dossiers.json). The steps below are the guide's own (docs/BACKUPS.md, "A whole new
box"), run as they are written there.

    python3 tests/test_a_lost_box_comes_back_from_its_backup.py
"""
from __future__ import annotations

import gzip
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ["QB_ENV_FILE"] = os.devnull                      # never this machine's own settings

from engine import accounts, webpush                                     # noqa: E402

T = __import__("test_backup_remote")
WHO, WORD = "reader@example.test", "a long enough password 7"
STORES = ("ledger", "zeno", "witness", "crowd", "memeledger", "kalshi_trades", "analytics", "shadow", "history")
FILES = {
    "models/calibration.json": b'{"nba": {"pts": 0.97}}',
    "models/prereg.json": b'{"since": "2026-12-09"}',
    "unsub.key": b"0123456789abcdef0123456789abcdef",
    "ufc_dossiers.json": b'{"A Fighter": {"reach": 74}}',
    "cache/line_history.jsonl": b'{"line": 20.5}\n',
    "cache/odds_budget.json": b'{"remaining": 60000}',
    "forecast_heads.jsonl": b'{"head": "aa"}\n',
    "feedstate/nba.json": b'{"seen": 1}',
    "built/report_archive/nba/2026-12-28/BOS@NYK.json.gz": gzip.compress(b'{"report": 1}'),
}
#: What the site makes again by itself, so the guide leaves it out: a board, a fetched table.
MADE_AGAIN = {"built/nba.json": b"{}", "cache/espn_nba.json": b"{}"}


def _fill(data):
    conn = accounts.connect(data / "accounts.db")
    assert accounts.create_user(conn, WHO, WORD, confirmed=True)[0] in (200, 201)
    conn.commit()
    conn.close()
    for name in STORES:
        db = sqlite3.connect(data / f"{name}.db")
        db.execute("CREATE TABLE kept (what)")
        db.execute("INSERT INTO kept VALUES (?)", (name,))
        db.commit()
        db.close()
    for name, body in {**FILES, **MADE_AGAIN}.items():
        (data / name).parent.mkdir(parents=True, exist_ok=True)
        (data / name).write_bytes(body)
    return webpush.keys(data / "push" / "vapid.json")


def _guide():
    text = (ROOT / "docs" / "BACKUPS.md").read_text(encoding="utf-8")
    part = text[text.index("## A whole new box"):]
    return re.search(r"```bash\n(.*?)```", part, re.S).group(1)


def _lose_the_box_and_bring_it_back():
    """(the new box's data folder, the old one's alerts key). The offsite copy is a folder; the rest is the guide's."""
    with T.Stub() as s:
        os.remove(os.path.join(s.tree, "data", "ledger.db"))
        key = _fill(Path(s.tree) / "data")
        for _night in range(2):                              # two nights on the offsite copy: the newest has to win
            got = s.run(remote=s.remote)
            assert got.returncode == 0, got.stdout[-400:] + got.stderr[-400:]
            stamp = re.search(r"accounts-(\w+)\.db\.gz", " ".join(os.listdir(s.backups))).group(1)
            if _night == 0:
                for f in os.listdir(s.backups):              # last night's copies hold something else
                    if f.endswith(".db.gz") and not f.startswith("accounts"):
                        with gzip.open(os.path.join(s.backups, f), "wb") as fh:
                            fh.write(b"an older night")
                    if stamp in f:
                        os.rename(os.path.join(s.backups, f), os.path.join(s.backups, f.replace(stamp, "20260101T040000Z")))
        new = Path(tempfile.mkdtemp(prefix="newbox"))
        shutil.copytree(ROOT / "deploy", new / "deploy")
        (new / "data").mkdir()
        steps = ('cd() { :; }\nsudo() { :; }\nrclone() { for a in "$@"; do d="$a"; done; cp "$OFFSITE"/* "$d"; }\n'
                 'set -e\n' + _guide())
        got = subprocess.run(["bash", "-c", steps], cwd=new, env={**os.environ, "OFFSITE": s.remote}, capture_output=True,
                             text=True, timeout=180)
        assert got.returncode == 0, got.stdout[-400:] + got.stderr[-600:]
        return new / "data", key


def test_everything_only_the_box_held_comes_back():
    data, key = _lose_the_box_and_bring_it_back()
    try:
        lost = [name for name, body in FILES.items() if not (data / name).exists() or (data / name).read_bytes() != body]
        for name in STORES:
            try:
                rows = sqlite3.connect(f"file:{data / (name + '.db')}?mode=ro", uri=True).execute("SELECT * FROM kept").fetchall()
            except sqlite3.Error:
                rows = []
            if rows != [(name,)]:
                lost.append(f"{name}.db")
        if not (data / "push" / "vapid.json").exists() or webpush.keys(data / "push" / "vapid.json") != key:
            lost.append("push/vapid.json")
        assert not lost, f"did not come back: {', '.join(lost)}"
        assert not [name for name in MADE_AGAIN if (data / name).exists()], "a table that is fetched again was backed up"
        conn = accounts.connect(data / "accounts.db")
        assert accounts.authenticate(conn, WHO, WORD)[0] == 200, "a member can sign in on the new box"
        conn.close()
    finally:
        shutil.rmtree(data.parent, ignore_errors=True)


def test_a_deploy_copies_the_small_keys_and_leaves_the_big_folders_to_the_night():
    with T.Stub() as s:
        _fill(Path(s.tree) / "data")
        os.environ["QB_BACKUP_HISTORY"] = "0"                # as deploy/deploy.sh runs it
        try:
            assert s.run(remote=s.remote).returncode == 0
        finally:
            os.environ.pop("QB_BACKUP_HISTORY")
        got = {re.sub(r"-20\d{6}T.*", "", f) for f in os.listdir(s.backups)}
        assert {"accounts", "ledger", "push", "unsub_key"} <= got and not {"models", "report_archive", "shadow"} & got, got


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
