# Claude Code and Codex handoff

GitHub is the shared record. Chat history, local edits and SSH sessions are private.
Use one checkout and one unique working branch per task. Never share a server checkout.

## Before editing and whenever a session resumes

1. Fetch with `git fetch origin`. Read the latest CLAUDE.md and docs/CHATS.md
   on `origin/claude/sports-betting-app-vhgmho` (live). Check for a shallow
   clone as described in CLAUDE.md. Start from live or merge live into your
   existing task branch, preserving local edits.
2. Run `python3 docs/claims.py list`. Check other branches too, including tasks
   that predate claims. For each relevant remote branch use
   `git log --oneline origin/claude/sports-betting-app-vhgmho..origin/BRANCH`
   and `git diff --name-only origin/claude/sports-betting-app-vhgmho...origin/BRANCH`.
   Look for shared behavior as well as shared paths. If work overlaps, coordinate
   or defer that part. Do not merge pending work for convenience.
3. From the repository root reserve literal, case-correct paths. Use the branch
   name as the task ID, with a unique suffix for a concurrent session. Example commands
   for a hypothetical task, run at the relevant step only.

   ```sh
   python3 docs/claims.py claim codex/board-123 web/board.js
   python3 docs/claims.py extend codex/board-123 tests/test_board.py
   ```

   A directory covers its descendants. Extend your own claim before adding scope.
   The shared docs/CHATS.md release entry is exempt from reservation. Merge
   concurrent entries by retaining both. A failed command means stop and list
   again. Never override another claim. Check the branch and contact the owner
   about abandoned work. Claims persist across interruptions.
4. Push progress to your own branch. Mark unfinished commits WIP. Keep secrets,
   private details and server access information out of GitHub.

## Publishing

Only publish authorized changes. Follow CLAUDE.md for timing and both test
commands. Add a UTC entry to docs/CHATS.md with the work commits, user-visible
effect and any server steps. Fetch and recheck claims, the live tip and the
complete outgoing diff before publishing. If live moved, merge it, review and
repeat both checks. Push the tested commit with a normal fast-forward push
to the explicit live ref. On rejection, fetch and repeat. Never force a push.
Verify the remote SHA. A GitHub push alone does not verify server deployment.

After publishing or explicitly cancelling your own task, run e.g.
`python3 docs/claims.py release codex/board-123`. Keep a claim for paused work.
A new session should read the log even if no claims are active.

## How reservations work

The independent coord/work branch contains only claims.json. Never merge it into
code. The helper writes a commit based on the exact snapshot it checked and
pushes without force. Git rejects a competing update, including a simultaneous
claim for the same path. This is voluntary coordination. It cannot block direct
code pushes, offline work or behavioral conflicts across different files.
Run `python3 docs/check_claims.py` for the local race and path tests.
