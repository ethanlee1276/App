"""Reserve repository paths across checkouts. See docs/COORDINATION.md."""
import argparse
import json
from pathlib import PurePosixPath
import re
import subprocess
import sys

REF = "refs/heads/coord/work"


def git(*args, data=None):
    return subprocess.run(["git", *args], input=data, stdout=subprocess.PIPE,
                          text=True, check=True).stdout.strip()


def load():
    # Pin the advertised SHA even when another process fetches concurrently.
    head = git("ls-remote", "--exit-code", "origin", REF).split()[0]
    git("fetch", "-q", "--no-tags", "origin", REF)
    return head, json.loads(git("show", head + ":claims.json"))


def save(head, claims, summary):
    # Plumbing keeps the worktree and staging area untouched.
    body = json.dumps(claims, indent=2, sort_keys=True) + "\n"
    blob = git("hash-object", "-w", "--stdin", data=body)
    tree = git("mktree", data=f"100644 blob {blob}\tclaims.json\n")
    parent = ["-p", head] if head else []
    commit = git("commit-tree", tree, *parent, "-m", summary + " [skip ci]")
    # Concurrent writers produce sibling commits. Only one can fast-forward.
    git("push", "origin", commit + ":" + REF)


def change(claims, action, task, paths):
    if not re.fullmatch(r"[a-z0-9][a-z0-9._/-]*", task):
        raise ValueError("Use a unique lowercase task name, e.g. codex/board-123.")
    if action == "release":
        if task not in claims or paths:
            raise ValueError("Release needs one existing task name and no paths.")
        del claims[task]
        return
    if action == "claim" and task in claims:
        raise ValueError("Task already exists. Pick a unique name.")
    if action == "extend" and task not in claims:
        raise ValueError("Claim the task first.")
    if not paths:
        raise ValueError("Supply at least one path.")
    requested = set()
    for raw in paths:
        path = PurePosixPath(raw)
        if (path.is_absolute() or not path.parts or ".." in path.parts
                or ".git" in path.parts or any(c in raw for c in "*?[]\\\n\r")):
            raise ValueError("Use literal repository-relative files or directories.")
        for owner, held in claims.items():
            if owner == task:
                continue
            for other in map(PurePosixPath, held):
                if path == other or path in other.parents or other in path.parents:
                    raise ValueError(f"{path} overlaps {other} held by {owner}.")
        requested.add(str(path))
    claims[task] = sorted(requested.union(claims.get(task, [])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["list", "claim", "extend", "release"])
    parser.add_argument("task", nargs="?")
    parser.add_argument("paths", nargs="*")
    args = parser.parse_args()
    head, claims = load()
    if args.action == "list":
        print(json.dumps(claims, indent=2, sort_keys=True))
        return
    if not args.task:
        parser.error("Supply the task name.")
    change(claims, args.action, args.task, args.paths)
    save(head, claims, args.action + " " + args.task)
    print("Published", args.action, args.task)


if __name__ == "__main__":
    try:
        main()
    except ValueError as exc:
        sys.exit(str(exc))
    except subprocess.CalledProcessError:
        sys.exit("Git failed. Check access and list claims again before continuing.")
