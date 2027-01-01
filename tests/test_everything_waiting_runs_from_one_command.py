"""tools/waiting.sh: every waiting command in one, asked first, and nothing changed or spent on a no.

The owner, 1 January 2027: "I want every single thing that needs to be ran ... combine it into like one chunk". The box's
programs are stand-ins that write down how they were called."""
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "waiting.sh"
SECRET = "sk_test_notreal"


def _box(tmp, hour="15", uid="0"):
    bin_, repo = tmp / "bin", tmp / "repo"
    for d in (bin_, repo / "deploy", repo / "tools", repo / "data" / "logs", tmp / "clog"):
        d.mkdir(parents=True)
    log = tmp / "calls"
    log.write_text("")
    say = f'echo "$(basename "$0") $*" >> "{log}"\n'
    stubs = {"id": f"echo {uid}", "caddy": say, "systemctl": say, "curl": 'echo "404"', "nice": 'shift 2; exec "$@"',
             "runuser": 'shift 3; exec "$@"', "git": "echo abc1234",
             "date": f'case "$*" in *%H) echo {hour};; *) echo "01 Jan";; esac',
             "python3": f'echo "python3 $*" >> "{log}"\nfor i in $(seq 90); do echo "line $i"; done\n'
                        'echo "someone@example.com owes"'}
    for name, body in stubs.items():
        (bin_ / name).write_text("#!/bin/bash\n" + body + "\n")
        (bin_ / name).chmod(0o755)
    (repo / "deploy" / "Caddyfile").write_text("new\n")
    (repo / "deploy" / "setenv.sh").write_text("#!/bin/bash\n" + say)
    (repo / "deploy" / "setenv.sh").chmod(0o755)
    (repo / "tools" / "catchup.sh").write_text("echo offsite ok\n")
    (repo / "tools" / "waiting.sh").write_text(SCRIPT.read_text())
    (tmp / "caddyfile").write_text("old\n")
    (tmp / "env").write_text(f"STRIPE_SECRET_KEY={SECRET}\nODDS_API_KEY=abc\nQB_SITE_URL=https://example.com\n")
    env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "QB_REPO": str(repo), "QB_ENV_FILE": str(tmp / "env"),
           "QB_WAITING_OUT": str(tmp / "out"), "QB_CADDYFILE": str(tmp / "caddyfile"), "QB_CADDY_LOGS": str(tmp / "clog"),
           "QB_WAITING_PAUSE": "0"}

    def go(*args, answers=""):
        r = subprocess.run(["bash", str(repo / "tools" / "waiting.sh"), *args], input=answers, env=env, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        return r.returncode, r.stdout
    return go, log


def _finish(tmp):
    for _ in range(900):
        if (tmp / "out" / "now").read_text().strip() == "DONE":
            return
        time.sleep(0.1)
    raise AssertionError("never finished: " + (tmp / "out" / "log").read_text())


def test_yes_runs_everything_and_the_answer_is_short_and_private():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        go, log = _box(tmp)
        code, said = go(answers="y\ny\n")
        assert code == 0 and "--show" in said, said
        _finish(tmp)
        calls = log.read_text()
        assert (tmp / "caddyfile").read_text() == "new\n" and (tmp / "caddyfile.before-waiting").read_text() == "old\n"
        for want in ("caddy validate", "systemctl reload caddy", "--stripe-webhook", "setenv.sh QB_NBA_FIVES look",
                     "systemctl restart qellys", "engine.saferpast nfl --yes", "potdcheck.py", "engine.hoopsdown",
                     "engine.nbafives", "engine.seasonstage", "engine.cryptowallet --check", "crypto_build.py --check",
                     "chartfit.py 2023 2026", "--context-mode read", "engine.bugscan", "engine.contradictions --sport nfl"):
            assert want in calls, want
        shown = go("--show")[1]
        assert "ALL DONE" in shown and "@example.com" not in shown and SECRET not in shown + calls
        one = shown.split("=== qbseats")[1].split("===")[0]
        assert "line 90\n" in one and "line 20\n" not in one, "the last forty lines of each"
        assert len((tmp / "out" / "qbseats.txt").read_text().splitlines()) == 91, "and the whole of it kept"


def test_no_changes_nothing_and_spends_nothing():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        go, log = _box(tmp)
        go(answers="n\n\n")
        _finish(tmp)
        calls = log.read_text()
        assert (tmp / "caddyfile").read_text() == "old\n"
        for never in ("caddy ", "systemctl", "setenv", "stripe", "saferpast"):
            assert never not in calls, never
        assert "homecheck.py scoreboard" in calls, "the reads still run"


def test_it_keeps_clear_of_the_night_and_asks_for_sudo():
    for hour, uid, word in (("05", "0", "at night"), ("08", "0", "at night"), ("15", "1000", "sudo")):
        with tempfile.TemporaryDirectory() as t:
            go, log = _box(Path(t), hour, uid)
            code, said = go(answers="y\ny\n")
            assert code == 1 and word in said and log.read_text() == "", (hour, uid, said)


def test_every_check_it_names_is_there():
    text = SCRIPT.read_text()
    names = re.search(r'^CHECKS="(.*?)"', text, re.S | re.M).group(1).split()
    src = (ROOT / "homecheck.py").read_text(encoding="utf-8")
    assert len(names) > 30 and len(names) == len(set(names)), names
    assert not [n for n in names if f'"{n}"' not in src], [n for n in names if f'"{n}"' not in src]
    assert not re.search(r"^\s*rm\b|[;&|]\s*rm\b", text, re.M), "it never deletes"
    assert "sudo bash tools/waiting.sh" in (ROOT / "docs" / "RUN_NEXT.md").read_text(encoding="utf-8")


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
