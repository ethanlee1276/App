"""One store that cannot be read, or a file written to while it is packed, costs the nightly backup itself and no more.

30 December 2026, the audit of what happens when something breaks. deploy/backup.sh runs under `set -e`: with one small
store unreadable, or one line added to the line history while tar packed it (the app adds to it all night), the run
ended there. Every store after it went uncopied, nothing reached the offsite copy, and nobody was told: the accounts
are copied first, so the newest copy on the box looked fresh, and the note the owner's phone reads was the night
before's.

    python3 tests/test_one_bad_store_never_stops_the_backup.py
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import owneralerts, ownerdesk                                # noqa: E402

T = __import__("test_backup_remote")
STORES = ("accounts", "crowd", "witness", "analytics")


def _fill(s, unreadable=""):
    for name in STORES:
        path = os.path.join(s.tree, "data", f"{name}.db")
        db = sqlite3.connect(path)
        db.execute("CREATE TABLE t (x)")
        db.commit()
        db.close()
        if name == unreadable:
            Path(path).write_bytes(b"not a database at all" * 400)
    (Path(s.tree) / "data" / "cache").mkdir()
    (Path(s.tree) / "data" / "cache" / "line_history.jsonl").write_text('{"line": 20.5}\n')


def _tool(s, name, script):
    path = os.path.join(s.bin, name)
    Path(path).write_text("#!/bin/sh\n" + script)
    os.chmod(path, 0o755)


def _names(folder):
    return sorted({f.split("-20")[0] for f in os.listdir(folder) if f.endswith(".gz")})


def _note(s):
    return json.loads(Path(s.backups, "last_run.json").read_text())


def test_a_store_that_cannot_be_read_costs_itself_and_the_note_says_which():
    for bad in ("crowd", "accounts"):
        with T.Stub() as s:
            _fill(s, unreadable=bad)
            got = s.run(remote=s.remote)
            want = sorted({*STORES, "ledger", "line_history_jsonl"} - {bad})
            assert _names(s.backups) == want and _names(s.remote) == want, (bad, _names(s.remote), got.stdout[-300:])
            assert (_note(s)["offsite"], _note(s)["missed"]) == ("ok", f"{bad}.db"), _note(s)
            assert got.returncode == 1 and f"NOT BACKED UP THIS RUN: {bad}.db" in got.stdout, (got.returncode, got.stdout[-300:])


def test_a_file_written_to_while_it_is_packed_is_kept_and_a_failed_pack_is_said():
    tar = shutil.which("tar")
    for code, kept, missed in ((1, True, ""), (2, False, "line_history.jsonl")):
        with T.Stub() as s:
            _fill(s)
            _tool(s, "tar", f'{tar} "$@" || exit $?\ncase "$1" in -c*) exit {code};; esac\n')    # tar's own codes
            got = s.run(remote=s.remote)
            assert ("line_history_jsonl" in _names(s.remote)) is kept, (code, _names(s.remote))
            assert "analytics" in _names(s.remote) and _note(s)["missed"] == missed, (code, _note(s))
            assert got.returncode == (1 if missed else 0), (code, got.returncode)


def test_a_folder_that_changes_while_it_is_measured_does_not_end_the_run():
    du = shutil.which("du")
    for count in (f'{du} "$@"\nexit 1\n', "exit 1\n"):        # one file gone as it counted; nothing counted at all
        with T.Stub() as s:
            _fill(s)
            _tool(s, "du", count)
            got = s.run(remote=s.remote)
            assert got.returncode == 0 and _note(s)["missed"] == "", (got.returncode, got.stdout[-300:], got.stderr[-300:])
            assert {"line_history_jsonl", "analytics"} <= set(_names(s.remote)), _names(s.remote)


def test_a_restart_in_the_middle_leaves_no_broken_copy_that_passes_for_the_newest():
    with T.Stub() as s:
        _fill(s)
        _tool(s, "gzip", 'for a in "$@"; do f="$a"; done\nprintf half > "$f.gz"\nkill -9 $PPID\n')
        s.run(remote=s.remote)
        assert not [f for f in os.listdir(s.backups) if f.endswith(".db.gz")], os.listdir(s.backups)
        os.remove(os.path.join(s.bin, "gzip"))
        assert s.run(remote=s.remote).returncode == 0
        assert not [f for f in os.listdir(s.backups) if "partial" in f], os.listdir(s.backups)
        assert "accounts" in _names(s.remote) and "accounts" in s.run("--check", remote=s.remote).stdout


def test_the_owners_phone_says_what_was_left_out_and_when_no_run_finishes():
    fresh = {"accounts": {"age_h": 5.0}, "ledger": {"age_h": 5.0}, "history": {"age_h": 5.0}}

    def says(run):
        got = owneralerts.problems({"backups": {"dbs": fresh, "run": run, "weekly": {"age_d": 1.0}}}, now=1_798_000_000.0)
        return {p["key"]: p["title"] for p in got if p["key"].startswith(("backup", "offsite"))}
    assert says({"age_h": 5.0, "offsite": "ok"}) == {}
    assert says({"age_h": 5.0, "offsite": "ok", "missed": "crowd.db"}) == \
        {"backup-missed": "Last night's backup left out crowd.db"}
    assert says({"age_h": 53.0, "offsite": "ok"}) == {"backup-cut": "No backup has finished for 53 hours"}
    with T.Stub() as s:                                    # …and the desk reads it from the script's own note
        _fill(s, unreadable="crowd")
        s.run(remote=s.remote)
        assert ownerdesk.backups(nightly=Path(s.backups), weekly=Path(s.dir))["run"]["missed"] == "crowd.db"


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print(f"{n} tests passed.")
