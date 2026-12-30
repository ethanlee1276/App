"""The offsite leg of the backup, and the two ways it was silently off.

`QB_BACKUP_REMOTE` stayed unset for weeks and `--todo` said so every
time. Part of that is nobody getting round to it. Part of it is that the
only destination the script accepted was an rsync target, which means
"own a second machine" — the wrong shape for a few megabytes of
irreplaceable data, where the natural answer is object storage and rsync
cannot speak to it at all.

TWO BUGS FOUND WHILE WIRING IT UP, both of the same kind: a failure that
leaves a successful-looking run.

  * the pruning loop is a pipeline under `set -euo pipefail`, and when a
    database has no backups yet the glob matches nothing, `ls` exits
    non-zero, and the script ENDS THERE. Everything below it — including
    the offsite push — was skipped. The local snapshot was already
    written, so the run printed "backed up" and exited 0;

  * `--check` verified the local copies and said nothing about the
    remote, so a destination that had quietly stopped accepting writes
    looked identical to one that was working, from here, until the day
    the box died.

    python3 tests/test_backup_remote.py
"""

import gzip
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
SCRIPT = os.path.join(ROOT, "deploy", "backup.sh")


def _src():
    with open(SCRIPT, encoding="utf-8") as fh:
        return fh.read()


class Stub:
    """A tree of its own with a fake `rsync` on PATH, so the script's own
    logic is what gets exercised rather than the network — or whatever
    databases happen to be sitting on the machine running the test."""

    def __enter__(self):
        self.dir = tempfile.mkdtemp(prefix="qb-bk-")
        self.bin = os.path.join(self.dir, "bin")
        os.makedirs(self.bin)
        path = os.path.join(self.bin, "rsync")
        with open(path, "w", encoding="utf-8") as fh:
            # A TRAILING SLASH ON THE SOURCE MEANS "THE CONTENTS", which
            # is rsync's rule and the one the script relies on. The first
            # stub copied the directory itself, so files landed in
            # remote/backups/ and the test failed on the stub rather than
            # on the code it was pointed at.
            fh.write('#!/bin/sh\n'
                     'for a in "$@"; do d="$a"; done\n'
                     'mkdir -p "$d" 2>/dev/null\n'
                     'for a in "$@"; do\n'
                     '  case "$a" in -*) continue;; esac\n'
                     '  [ "$a" = "$d" ] && continue\n'
                     '  case "$a" in\n'
                     '    */) cp -r "$a". "$d" 2>/dev/null ;;\n'
                     '    *)  cp -r "$a" "$d" 2>/dev/null ;;\n'
                     '  esac\n'
                     'done\nexit 0\n')
        os.chmod(path, 0o755)
        self.backups = os.path.join(self.dir, "backups")
        self.remote = os.path.join(self.dir, "remote")
        os.makedirs(self.remote)

        # A TREE OF ITS OWN. `backup.sh` backs up `<its own parent>/data`
        # and there is no variable pointing that anywhere else, so running
        # the real script where it lives backed up whatever databases were
        # on the machine. `assert made` — "a .db.gz was written" — was
        # therefore asserting that the developer's own data/ledger.db
        # existed, which is a fact about the box, not about the script.
        #
        # It showed up as a test that failed once and then passed with
        # nothing changed: on a fresh clone there are no databases, another
        # test file creates data/ledger.db a few seconds into the run, and
        # with eight files going at once whether that landed before this
        # file ran was a coin toss. Red on the first run, green on the
        # second, and nothing to look at in between.
        #
        # So the script runs from a copy inside a tree we built. Its own
        # `cd "$(dirname "$0")/.."` makes that tree the ROOT it backs up,
        # and the fixture below is the only database it can reach.
        # accounts.db is deliberately ABSENT: one database present and one
        # missing is exactly the pipefail case this file exists for, and
        # here it is arranged rather than hoped for.
        self.tree = os.path.join(self.dir, "tree")
        os.makedirs(os.path.join(self.tree, "deploy"))
        os.makedirs(os.path.join(self.tree, "data"))
        self.script = os.path.join(self.tree, "deploy", "backup.sh")
        shutil.copy2(SCRIPT, self.script)     # copy2 keeps the mode bits
        pack = os.path.join(ROOT, "deploy", "historykeep.py")
        if os.path.exists(pack):
            shutil.copy2(pack, os.path.join(self.tree, "deploy"))
        # Named so that a restored backup proves which tree it came from —
        # see test_the_backup_is_taken_from_the_fixture_tree below.
        db = sqlite3.connect(os.path.join(self.tree, "data", "ledger.db"))
        db.execute("CREATE TABLE fixture_bets (id INTEGER PRIMARY KEY)")
        db.execute("INSERT INTO fixture_bets (id) VALUES (1)")
        db.commit()
        db.close()
        return self

    def __exit__(self, *a):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run(self, *args, remote=None, with_rsync=True):
        # A lock of its own: on the box's one (/tmp/qellys-backup.lock) two of these tests at once met, and one was skipped.
        env = dict(os.environ, QB_BACKUP_DIR=self.backups, QB_BACKUP_LOCK=os.path.join(self.tree, "backup.lock"))
        if remote is not None:
            env["QB_BACKUP_REMOTE"] = remote
        else:
            env.pop("QB_BACKUP_REMOTE", None)
        if with_rsync:
            env["PATH"] = self.bin + os.pathsep + env["PATH"]
        return subprocess.run(["bash", self.script, *args],
                              capture_output=True, text=True,
                              cwd=self.tree, env=env, timeout=180)


def test_the_offsite_push_is_reached_even_when_a_database_is_missing():
    """THE PIPEFAIL BUG. The run looked successful and skipped the only
    part that survives losing the box."""
    with Stub() as s:
        got = s.run(remote=s.remote)
        assert "syncing to" in got.stdout, (
            "the script never reached the offsite push:\n" + got.stdout)
        assert "offsite copy updated" in got.stdout
        landed = [f for f in os.listdir(s.remote) if f.endswith(".db.gz")]
        assert landed, "nothing actually arrived at the destination"


def test_the_prune_cannot_end_the_script():
    src = _src()
    prune = src[src.index("Keep the last N"):]
    prune = prune[:prune.index("push_remote")]
    assert "|| true" in prune, (
        "the pruning pipeline can exit non-zero under `set -e` again, "
        "which skips everything below it including the offsite push")


def test_check_fails_when_there_is_no_offsite_copy_at_all():
    """The state the site was in for weeks. `--check` said the backups
    were fine, and they were — on the same disk as the databases."""
    with Stub() as s:
        s.run(remote=s.remote)          # make a backup to check
        got = s.run("--check")          # …then check with no remote set
        assert got.returncode != 0, \
            "--check passed with every backup on the same disk as the data"
        assert "OFFSITE" in got.stdout


def test_check_passes_once_a_destination_is_configured():
    with Stub() as s:
        s.run(remote=s.remote)
        got = s.run("--check", remote=s.remote)
        assert "offsite" in got.stdout.lower()
        assert "OFFSITE: none" not in got.stdout


def test_object_storage_is_told_apart_from_a_machine():
    """`user@host:/path` and `b2:bucket/path` are both `something:path`.
    The `@` is the only thing that separates them, and picking the wrong
    tool means rsync trying to ssh to a host called `b2`."""
    src = _src()
    fn = src[src.index("remote_kind()"):]
    fn = fn[:fn.index("\n}")]
    assert '*"@"*' in fn, "the ssh form is no longer detected by its @"
    assert "rclone" in fn

    # Exercised, not just read.
    probe = ("bash", "-c",
             f'source <(sed -n "/^remote_kind()/,/^}}/p" {SCRIPT}); '
             'for r in "$@"; do echo "$r $(remote_kind "$r")"; done', "_",
             "user@host:/srv/backups", "b2:qellys/backups",
             "spaces:bucket/x", "/mnt/volume", "root@1.2.3.4:/b")
    got = subprocess.run(probe, capture_output=True, text=True, timeout=60)
    seen = dict(line.split() for line in got.stdout.split("\n") if line.strip())
    assert seen["user@host:/srv/backups"] == "rsync"
    assert seen["root@1.2.3.4:/b"] == "rsync"
    assert seen["b2:qellys/backups"] == "rclone"
    assert seen["spaces:bucket/x"] == "rclone"
    assert seen["/mnt/volume"] == "rsync"


def test_a_failed_upload_does_not_destroy_the_local_backup():
    """The snapshot on this disk is written and valid before the push
    happens. Exiting non-zero from the middle of a nightly cron is how
    you find out months later that the whole job stopped."""
    with Stub() as s:
        got = s.run(remote="nosuchuser@no.such.host.invalid:/x",
                    with_rsync=False)
        made = [f for f in os.listdir(s.backups) if f.endswith(".db.gz")]
        assert made, "the local backup was lost when the remote failed"


def test_a_full_bucket_deletes_first_and_says_how_full_it_is():
    """6 November: every night since late October the offsite copy failed
    with "403 storage_cap_exceeded", and a failed sync deletes nothing, so
    the bucket never got below its cap again. The sync now deletes what
    this box no longer keeps BEFORE it uploads (guarded by --max-delete),
    and a refusal for the cap prints what the bucket holds and what this
    box keeps."""
    with Stub() as s:
        log = os.path.join(s.dir, "rclone.log")
        path = os.path.join(s.bin, "rclone")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write('#!/bin/sh\n'
                     'echo "$@" >> "%s"\n'
                     'case "$1" in\n'
                     '  sync) echo "ERROR : x.db.gz: Failed to copy: failed to get upload URL: Cannot upload '
                     'files, storage cap exceeded. See the Caps & Alerts page to increase your cap. '
                     '(403 storage_cap_exceeded)" >&2; exit 1;;\n'
                     '  size) echo \'{"count":12,"bytes":9800000000}\'; exit 0;;\n'
                     'esac\nexit 0\n' % log)
        os.chmod(path, 0o755)
        got = s.run(remote="b2:qellys-backups/db")
        calls = open(log, encoding="utf-8").read().splitlines()
        sync = [c for c in calls if c.startswith("sync ")]
        assert sync and "--delete-before" in sync[0] and "--max-delete 250" in sync[0], calls
        assert sync[0].rstrip().endswith("b2:qellys-backups/db/"), sync[0]
        assert any(c.startswith("size --json --b2-versions") for c in calls), \
            "a deleted file is only hidden in B2 and still counts against the cap"
        out = got.stdout
        assert "FAILED: rclone could not sync. Backups are LOCAL ONLY." in out, out[-800:]
        assert "the bucket's storage cap is full: it holds 9.8 GB, old versions included; this box keeps" \
            in out, out[-800:]
        # Nothing paid (Ethan, 6 November): the free 10 GB, the lifecycle
        # rule, and fewer history copies before ever a bigger cap.
        assert "first 10 GB are free: keep the cap there" in out and "keep only the last version" in out
        assert "QB_BACKUP_KEEP_HISTORY=2" in out and "Raise the cap" not in out
        assert [f for f in os.listdir(s.backups) if f.endswith(".db.gz")], "the local backup stays"
        assert got.returncode == 0, "a down offsite leg never fails the nightly script"


def test_the_history_copies_kept_are_read_from_the_settings_file():
    """6 November, nothing paid: the way to stay inside Backblaze's free
    10 GB is fewer history copies, not a bigger cap, set the way the
    runbook sets everything (`setenv.sh QB_BACKUP_KEEP_HISTORY 2` writes
    /etc/qellys/env). The script read only the remote from that file; it
    reads the copies kept too, and the environment still wins."""
    with Stub() as s:
        os.makedirs(os.path.join(s.tree, "data", "cache"), exist_ok=True)
        with open(os.path.join(s.tree, "data", "cache", "odds_budget.json"), "w", encoding="utf-8") as fh:
            fh.write("{}")
        os.makedirs(s.backups, exist_ok=True)
        for i in range(3):
            old = os.path.join(s.backups, f"odds_budget_json-2026010{i}T000000Z.tar.gz")
            open(old, "wb").close()
            os.utime(old, (1_700_000_000 + i, 1_700_000_000 + i))
        envf = os.path.join(s.dir, "env")
        with open(envf, "w", encoding="utf-8") as fh:
            fh.write("QB_BACKUP_KEEP_HISTORY=1\n")
        saved = {k: os.environ.get(k) for k in ("QB_ENV_FILE", "QB_BACKUP_KEEP_HISTORY")}
        os.environ["QB_ENV_FILE"] = envf
        os.environ.pop("QB_BACKUP_KEEP_HISTORY", None)
        try:
            got = s.run(remote=s.remote)
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        kept = [f for f in os.listdir(s.backups) if f.startswith("odds_budget_json-")]
        assert len(kept) == 1, (kept, got.stdout[-600:])
        assert got.returncode == 0, got.stdout[-600:]


def test_a_missing_rclone_says_how_to_get_it():
    with Stub() as s:
        got = s.run("--test-remote", remote="b2:nowhere/x", with_rsync=False)
        if "rclone" in got.stdout and "not installed" in got.stdout:
            assert "apt install rclone" in got.stdout
        # If rclone IS installed here it will simply fail to reach b2,
        # which is also a correct outcome — the point is that neither
        # case is a stack trace.
        assert "Traceback" not in got.stdout + got.stderr


def test_test_remote_does_a_round_trip_rather_than_just_writing():
    """A write that appears to succeed and a file you can read back are
    different facts. The same reason `--check` restores a backup instead
    of checking the file exists."""
    src = _src()
    block = src[src.index('"--test-remote"'):src.index('if [[ "${1:-}" == "--check" ]]')]
    assert "read it back" in block or "read back" in block
    with Stub() as s:
        got = s.run("--test-remote", remote=s.remote)
        assert got.returncode == 0, got.stdout
        assert "ok —" in got.stdout
        # …and it cleaned up after itself.
        assert not [f for f in os.listdir(s.remote) if "probe" in f], \
            "the probe file was left at the destination"


def test_the_backup_is_taken_from_the_fixture_tree():
    """The proof that this file no longer reads the machine under it.

    `backup.sh` snapshots `<its own parent>/data/*.db`, so running the
    real script where it lives made every "a backup was written"
    assertion here really an assertion that this box happened to have a
    data/ledger.db. On a clone that has none — CI, a fresh checkout, the
    nightly — the file went red on the first run and green on the
    second, because another test file creates that database a few
    seconds in and the suite runs eight files at a time.

    Restoring the newest backup and finding the fixture's own table is
    what pins the tree under test to the one Stub built. If someone
    points the script back at the repo, this is the test that says so.
    """
    with Stub() as s:
        s.run(remote=s.remote)
        made = sorted(f for f in os.listdir(s.backups)
                      if f.startswith("ledger-") and f.endswith(".db.gz"))
        assert made, "no backup was written at all"
        restored = os.path.join(s.dir, "restored.db")
        with gzip.open(os.path.join(s.backups, made[-1]), "rb") as fh, \
                open(restored, "wb") as out:
            shutil.copyfileobj(fh, out)
        con = sqlite3.connect(restored)
        tables = {r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        con.close()
        assert "fixture_bets" in tables, (
            "the backup did not come from the fixture tree — tables: "
            f"{sorted(tables)}")
        # …and the database this file deliberately leaves out stayed out,
        # so the missing-database case is arranged rather than hoped for.
        assert not [f for f in os.listdir(s.backups)
                    if f.startswith("accounts-")], \
            "accounts.db is meant to be absent from the fixture tree"


def test_the_todo_reports_whether_backups_are_still_HAPPENING():
    """Configured and running are different facts.

    A nightly job stops for ordinary reasons — a full disk, a rotated
    key, a cron that was edited and lost — and every one of them is
    silent. `QB_BACKUP_REMOTE` being set says a destination exists, not
    that anything reached it last night. The only day anybody finds out
    is the day the backup is needed, which is the one day it cannot be
    fixed.
    """
    import time
    from engine import todo
    with tempfile.TemporaryDirectory() as d:
        env = {"QB_BACKUP_REMOTE": "b2:x/y"}
        os.environ["QB_BACKUP_DIR"] = d
        try:
            def state():
                return [i for i in todo.config_items(env)
                        if "backups running" in i.name][0]

            # Nothing has ever run.
            it = state()
            assert it.state == todo.TODO and "ever been written" in it.evidence

            # Two nights of silence is the threshold: one missed run is a
            # blip, two is a pattern.
            old_f = os.path.join(d, "ledger-old.db.gz")
            open(old_f, "w").close()
            stale = time.time() - 5 * 86400
            os.utime(old_f, (stale, stale))
            it = state()
            assert it.state == todo.TODO, "a 5-day-old backup read as fine"
            assert "5.0 days" in it.evidence
            assert "crontab" in (it.command or ""), \
                "it does not say where to look"

            # …and a fresh one is quiet.
            open(os.path.join(d, "ledger-new.db.gz"), "w").close()
            it = state()
            assert it.state == todo.DONE, it.evidence
            assert "h old" in it.evidence
        finally:
            os.environ.pop("QB_BACKUP_DIR", None)


def test_the_todo_still_names_the_setting():
    from engine import todo
    items = todo.config_items({"QB_BACKUP_REMOTE": ""})
    hit = [i for i in items if "BACKUP_REMOTE" in i.name]
    assert hit and hit[0].state == todo.TODO
    items = todo.config_items({"QB_BACKUP_REMOTE": "b2:x/y"})
    hit = [i for i in items if "BACKUP_REMOTE" in i.name]
    assert hit and hit[0].state == todo.DONE



def test_a_down_remote_does_not_fail_the_script():
    """push_remote is backup.sh's LAST command, so its return code was
    the script's exit status — and deploy.sh runs backup.sh under
    `set -e` as step 2, BEFORE the pull. A transient rclone outage was
    enough to kill every deploy at "backing up" having shipped nothing,
    with only a backup-sync error to explain it. The local snapshot is
    already written and verified by that point; the offsite leg says
    FAILED loudly and --verify reports an empty remote, which is the
    alarm path. Found in the 2026-08-24 six-day review."""
    src = open(os.path.join(ROOT, "deploy", "backup.sh"),
               encoding="utf-8").read()
    last = [ln.strip() for ln in src.splitlines()
            if ln.strip() and not ln.strip().startswith("#")][-1]
    assert last == "push_remote || true", (
        f"backup.sh ends with {last!r} — an offsite failure is the "
        f"script's exit code again, and deploy.sh dies on it")


# --- what is IN the backup, not just its shape -------------------------------
def _plant(stub, name, rows):
    """Write a backup of `ledger.db`'s shape holding `rows` fixture bets."""
    raw = os.path.join(stub.dir, f"planted-{name}.db")
    if os.path.exists(raw):
        os.unlink(raw)
    db = sqlite3.connect(raw)
    db.execute("CREATE TABLE fixture_bets (id INTEGER PRIMARY KEY)")
    for i in range(rows):
        db.execute("INSERT INTO fixture_bets (id) VALUES (?)", (i + 1,))
    db.commit()
    db.close()
    out = os.path.join(stub.backups, f"ledger-{name}.db.gz")
    os.makedirs(stub.backups, exist_ok=True)
    with open(raw, "rb") as fh, gzip.open(out, "wb") as gz:
        shutil.copyfileobj(fh, gz)
    return out


def _live_rows(stub, rows):
    """Set the fixture tree's live ledger.db to hold `rows` bets."""
    db = sqlite3.connect(os.path.join(stub.tree, "data", "ledger.db"))
    db.execute("DELETE FROM fixture_bets")
    for i in range(rows):
        db.execute("INSERT INTO fixture_bets (id) VALUES (?)", (i + 1,))
    db.commit()
    db.close()


def test_check_catches_a_backup_of_a_database_that_was_already_zeroed():
    """THE FAILURE THIS EXISTS FOR, and it used to pass.

    `--check` restored the newest backup, ran `integrity_check`, counted
    TABLES, and said ok. A zeroed database has a perfect schema and a
    clean integrity check, so a backup of one passed every gate. It was
    demonstrated on 2026-09-09 with five accounts in the live file and
    none in the backup: the output was `ok: accounts`.

    That is the worst shape a backup bug can take. The nightly job keeps
    faithfully snapshotting the empty file, the check keeps saying ok,
    and after KEEP nightlies every copy that still held the data has
    rotated out — so the alarm has to fire on the FIRST one."""
    with Stub() as s:
        _live_rows(s, 5)
        _plant(s, "20260909T040000Z", 0)
        r = s.run("--check", remote=s.remote)
        # The verdict on THIS database, not the exit code: Stub leaves
        # accounts.db out on purpose, so --check always exits non-zero
        # here for a reason that has nothing to do with the claim.
        assert "ok: ledger" not in r.stdout, (
            "a backup with no rows, of a database that has rows, passed:\n"
            + r.stdout)
        assert "EMPTY IN THE BACKUP" in r.stdout, r.stdout
        assert "fixture_bets" in r.stdout, \
            "the alarm does not name which table went missing"


def test_check_says_what_is_in_the_backup():
    """"3 table(s)" is not a fact anybody can act on. The counts are, and
    they are what makes the empty case visible at a glance rather than
    only when the comparison fires."""
    with Stub() as s:
        _live_rows(s, 3)
        _plant(s, "20260909T040000Z", 3)
        r = s.run("--check", remote=s.remote)
        assert "3 fixture_bets" in r.stdout, r.stdout
        assert "table(s)" not in r.stdout, \
            "still reporting the table count instead of the contents"


def test_a_backup_that_is_merely_OLDER_is_not_an_alarm():
    """THE FALSE ALARM THAT WOULD HAVE KILLED THIS CHECK. A backup is
    taken nightly and the live file keeps growing all day, so holding
    fewer rows is the normal case — every single night. A check that
    complained about it would be ignored within a week, and then the real
    one would be ignored with it."""
    with Stub() as s:
        _plant(s, "20260909T040000Z", 2)
        _live_rows(s, 500)                 # a busy day since the snapshot
        r = s.run("--check", remote=s.remote)
        assert "ok: ledger" in r.stdout, (
            "a normal overnight lag was reported as a problem:\n" + r.stdout)
        assert "EMPTY IN THE BACKUP" not in r.stdout


def test_a_table_that_is_empty_in_both_is_not_an_alarm():
    """A table nobody has written to yet — `sessions` on a quiet box — is
    empty in the live file and empty in the backup. That is agreement,
    not loss."""
    with Stub() as s:
        db = sqlite3.connect(os.path.join(s.tree, "data", "ledger.db"))
        db.execute("CREATE TABLE fixture_empty (id INTEGER PRIMARY KEY)")
        db.commit()
        db.close()
        s.run(remote=s.remote)             # a real backup of that state
        r = s.run("--check", remote=s.remote)
        assert "ok: ledger" in r.stdout, r.stdout
        assert "EMPTY IN THE BACKUP" not in r.stdout


def test_the_comparison_is_skipped_when_there_is_no_live_copy_to_compare_to():
    """Restoring onto a fresh box is a legitimate thing to do, and there
    the live file does not exist yet. Structure-only is the honest answer
    there — failing would make the check useless in exactly the situation
    it is most needed."""
    with Stub() as s:
        _plant(s, "20260909T040000Z", 4)
        os.unlink(os.path.join(s.tree, "data", "ledger.db"))
        r = s.run("--check", remote=s.remote)
        assert "ok: ledger" in r.stdout, r.stdout
        assert "no live copy here" in r.stdout, r.stdout
        assert "4 fixture_bets" in r.stdout, \
            "the counts should still be reported without a live copy"


# --- a history file too big for the disk (29 December 2026) -------------------
KEPT = {"odds_history": 7001, "injury_events": 12, "calibration_runs": 3}


def _history(stub, free_mb=6000):
    """A live history.db with the tables that cannot be fetched again and one
    that can, and a `df` that says how much room there is."""
    db = sqlite3.connect(os.path.join(stub.tree, "data", "history.db"))
    db.execute("CREATE TABLE odds_history (sport TEXT, taken_at TEXT, line REAL, over_odds INTEGER, "
               "PRIMARY KEY (sport, taken_at))")
    db.execute("CREATE TABLE injury_events (player TEXT PRIMARY KEY, first_seen TEXT)")
    db.execute("CREATE TABLE calibration_runs (ts TEXT PRIMARY KEY, bins TEXT)")
    db.execute("CREATE TABLE player_game_logs (player TEXT)")
    db.executemany("INSERT INTO odds_history VALUES (?,?,?,?)",
                   [("nfl", f"t{i}", i / 2, None if i % 7 == 0 else -110) for i in range(KEPT["odds_history"])])
    db.executemany("INSERT INTO injury_events VALUES (?,?)", [(f"José {i}", "x") for i in range(12)])
    db.executemany("INSERT INTO calibration_runs VALUES (?,?)", [(str(i), "[1]") for i in range(3)])
    db.execute("INSERT INTO player_game_logs VALUES ('read again by the ingest')")
    db.commit()
    db.close()
    path = os.path.join(stub.bin, "df")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(f"#!/bin/sh\necho head\necho disk 48000 {48000 - free_mb} {free_mb} 80% /\n")
    os.chmod(path, 0o755)
    os.environ["QB_BACKUP_MEASURE_MB"] = "0"           # measured like the big one it stands for
    os.remove(os.path.join(stub.tree, "data", "ledger.db"))     # it would be measured too


def _packed(stub):
    return sorted(f for f in os.listdir(stub.backups) if f.startswith("history-keep-"))


def test_history_too_big_to_copy_is_packed_and_restores_the_same_rows():
    with Stub() as s:
        try:
            _history(s)                                # 6,000 MB free of 48,000 leaves under 15%
            got = s.run(remote=s.remote)
            assert "SKIPPED: data/history.db" in got.stdout, got.stdout + got.stderr
            assert not [f for f in os.listdir(s.backups) if f.startswith("history-2")], "it was copied whole"
            made = _packed(s)
            assert len(made) == 1 and made[0].endswith(".jsonl.gz"), (got.stdout, os.listdir(s.backups))
            assert made[0] in os.listdir(s.remote), "the pack did not go offsite"
            tool = os.path.join(s.tree, "deploy", "historykeep.py")
            back = os.path.join(s.dir, "back.db")
            for _ in range(2):                         # twice is once
                r = subprocess.run([sys.executable, tool, "restore", os.path.join(s.backups, made[0]), back],
                                   capture_output=True, text=True)
                assert r.returncode == 0, r.stderr
            a, b = sqlite3.connect(os.path.join(s.tree, "data", "history.db")), sqlite3.connect(back)
            for t, n in KEPT.items():
                rows = a.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall()
                assert len(rows) == n and rows == b.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall(), t
            assert not b.execute("SELECT 1 FROM sqlite_master WHERE name='player_game_logs'").fetchone()
            a.close()
            b.close()
        finally:
            os.environ.pop("QB_BACKUP_MEASURE_MB", None)


def test_check_reads_the_pack_and_fails_without_one_or_with_an_old_one():
    with Stub() as s:
        try:
            _history(s)
            s.run(remote=s.remote)
            os.environ.pop("QB_BACKUP_MEASURE_MB")
            ok = s.run("--check", remote=s.remote)
            assert ok.returncode == 0 and "7001 odds_history" in ok.stdout, ok.stdout + ok.stderr
            pack = os.path.join(s.backups, _packed(s)[0])
            old = os.path.getmtime(pack) - 9 * 86400
            os.utime(pack, (old, old))
            late = s.run("--check", remote=s.remote)
            assert late.returncode != 0 and "STALE: the newest copy of history" in late.stdout, late.stdout
            whole = open(pack, "rb").read()
            with open(pack, "wb") as fh:               # cut off half way
                fh.write(whole[:len(whole) // 2])
            cut = s.run("--check", remote=s.remote)
            assert cut.returncode != 0 and "CORRUPT OR EMPTY" in cut.stdout, cut.stdout
            os.remove(pack)
            gone = s.run("--check", remote=s.remote)
            assert gone.returncode != 0 and "MISSING: no backup of history" in gone.stdout, gone.stdout
        finally:
            os.environ.pop("QB_BACKUP_MEASURE_MB", None)


def test_a_pack_is_whole_or_it_is_refused_and_the_newest_three_are_kept():
    import importlib.util
    spec = importlib.util.spec_from_file_location("historykeep_t", os.path.join(ROOT, "deploy", "historykeep.py"))
    HK = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(HK)
    with Stub() as s:
        try:
            _history(s)
            live, bad = os.path.join(s.tree, "data", "history.db"), os.path.join(s.dir, "bad.jsonl.gz")

            def write(lines):
                with gzip.open(bad, "wt", encoding="utf-8") as fh:
                    fh.write("\n".join(lines) + "\n")
            head = '{"table": "odds_history", "columns": ["sport", "taken_at"], "sql": "CREATE TABLE odds_history (sport, taken_at)"}'
            # A good gzip whose last line never came, one that says more than it holds, one with nothing in it.
            for lines in ([head, '["nfl", "t1"]'], [head, '["nfl", "t1"]', '{"end": {"odds_history": 2}}'], ['{"end": {}}']):
                write(lines)
                assert HK.check(bad)[0] is False, lines
            fresh = os.path.join(s.dir, "fresh.db")
            write([head, '["nfl", "t1"]'])
            try:
                HK.restore(bad, fresh)
                raise AssertionError("half a file was put back")
            except ValueError:
                assert not os.path.exists(fresh), "it was opened before it was read through"
            # Whole, and empty of what the live file holds.
            write([head, '{"end": {"odds_history": 0}}'])
            ok, said = HK.check(bad, live)
            assert not ok and "EMPTY IN THE BACKUP but not live: odds_history" in said, said
            os.makedirs(s.backups, exist_ok=True)
            for day in range(1, 6):
                p = os.path.join(s.backups, f"history-keep-2026010{day}T040000Z.jsonl.gz")
                open(p, "wb").close()
                os.utime(p, (day * 1000, day * 1000))
            got = s.run(remote=s.remote)
            kept = _packed(s)
            assert len(kept) == 3 and kept[:2] == ["history-keep-20260104T040000Z.jsonl.gz",
                                                   "history-keep-20260105T040000Z.jsonl.gz"], (kept, got.stdout)
        finally:
            os.environ.pop("QB_BACKUP_MEASURE_MB", None)


def test_the_big_one_is_last_so_a_run_cut_short_has_the_rest():
    src = open(os.path.join(ROOT, "deploy", "backup.sh"), encoding="utf-8").read()
    assert src.index('DBS+=("data/witness.db")') < src.index('DBS+=("data/${_n}.db")') < src.index('DBS+=("data/history.db")')


def test_a_disk_with_no_room_for_the_pack_says_so_and_the_rest_still_runs():
    with Stub() as s:
        try:
            _history(s, free_mb=900)
            got = s.run(remote=s.remote)
            assert "cannot be fetched again need 2048 MB free" in got.stdout and not _packed(s), got.stdout
            assert "offsite copy updated" in got.stdout
        finally:
            os.environ.pop("QB_BACKUP_MEASURE_MB", None)


def test_the_proof_and_the_small_stores_are_copied_nightly_and_not_at_a_deploy():
    names = ("witness", "crowd", "memeledger", "kalshi_trades", "analytics")
    with Stub() as s:
        for n in names:
            db = sqlite3.connect(os.path.join(s.tree, "data", f"{n}.db"))
            db.execute("CREATE TABLE t (x)")
            db.execute("INSERT INTO t VALUES (1)")
            db.commit()
            db.close()
        os.environ["QB_BACKUP_HISTORY"] = "0"          # as deploy/deploy.sh runs it
        try:
            s.run(remote=s.remote)
        finally:
            os.environ.pop("QB_BACKUP_HISTORY")
        assert not [f for f in os.listdir(s.backups) if f.startswith("witness-")]
        for day in range(1, 6):                        # five older copies of each
            for n in names:
                p = os.path.join(s.backups, f"{n}-2026010{day}T040000Z.db.gz")
                with gzip.open(p, "wb") as fh:
                    fh.write(b"x")
                os.utime(p, (day * 1000, day * 1000))
        s.run(remote=s.remote)
        kept = {n: len([f for f in os.listdir(s.backups) if f.startswith(n + "-")]) for n in names}
        assert kept == {"witness": 6, "crowd": 3, "memeledger": 3, "kalshi_trades": 3, "analytics": 3}, kept
        assert "witness" in s.run("--check", remote=s.remote).stdout


def test_the_owner_hears_when_the_odds_history_has_no_copy():
    from engine import owneralerts as OA
    from engine import ownerdesk as OD
    import time
    d = tempfile.mkdtemp()
    try:
        for n, days in (("accounts-20261229T040000Z.db.gz", 0.5), ("ledger-20261229T040000Z.db.gz", 0.5),
                        ("history-20261201T040000Z.db.gz", 28)):
            p = os.path.join(d, n)
            open(p, "wb").close()
            os.utime(p, (time.time() - days * 86400,) * 2)
        ask = lambda: [p["key"] for p in OA.problems({"backups": OD.backups(nightly=d, weekly=d)})]   # noqa: E731
        assert ask() == ["history"]
        open(os.path.join(d, "history-keep-20261229T040000Z.jsonl.gz"), "wb").close()
        assert ask() == []                             # the pack counts as its copy
        assert [p["key"] for p in OA.problems({"backups": {"dbs": {}, "no_history": True}})] == ["history"]
    finally:
        shutil.rmtree(d)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
