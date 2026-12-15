# Read this before you change anything

More than one Claude chat works on this repo at the same time, and the owner moves between them. Every chat
should be able to say what is live, what changed and what is still waiting, without the owner re-explaining it.

1. **Start from the live tip.** `claude/sports-betting-app-vhgmho` is the site: the droplet pulls it every
   5 minutes with `git pull --ff-only` (deploy/autoupdate.py, deploy/qellys-update.timer), so a push there is
   live within about 5 minutes. Before you edit, `git fetch origin` and merge that branch into yours.
2. **Read the log first.** The top of `docs/CHATS.md` says what each chat pushed live, newest first, and which
   chat owns which part of the site. Detailed logs stay where they are (docs/AUDIT_2026-12_CHANGES.md and the
   other audit docs).
3. **Write the log when you push live.** In the same push, add one entry at the top of `docs/CHATS.md`: the
   date (UTC), which chat, the commits, what a user of the site will see, and anything the owner must run on
   the box.
4. **Fast-forward only on the live branch.** Never force-push, delete or recreate it, and never amend or rebase
   a commit that is already pushed. If a push is refused because the branch moved: fetch, `git merge
   --no-edit`, run the suite, push again. `python3 run_tests.py` must print "All green" before any push there.
5. **Stay in your lane.** If you have to touch another chat's area, say so in your log entry.
6. **Check the clone before you trust its history.** Cloud clones are often shallow. A shallow clone shows its
   oldest commit with no parent, and `git log`, `rev-list` and `merge-base` then give wrong answers. If
   `git rev-parse --is-shallow-repository` prints `true`, run `git fetch --unshallow origin` before you draw
   any conclusion from history. On 2026-12-15 a shallow clone made a normal commit look like a rewritten
   history; docs/CHATS.md has the details.
