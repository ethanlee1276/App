# Game Report Parlay review queue

This offline adapter makes a single Instagram storyboard. It never publishes or fetches media.
Run the example through the real command with `python3 tests/test_report_reels.py`.
The test constructs a tiny database with the repository schema and an invented event stream
inside a temporary directory. The test's run function shows the complete input contract.

## Operator inputs

On an authorized production host, from the checkout, use an existing private queue directory
outside the web tree. Keep that directory fixed across runs. Feed one nominated leg at a time.

    python3 tools/report_reels.py /private/final.json --queue /private/drafts
    python3 tools/report_reels.py /private/final.json --queue /private/drafts --rights /private/license.json

Use one command per candidate. Missing rights produces a blocked text draft. Invalid evidence
or an existing draft exits nonzero. For local testing only, add `--fixture-db PATH` and use
environment `fixture`. Fixture and production queues have distinct filenames.

Production reads only data/ledger.db in SQLite read-only mode. An independent operator
must first approve the exact SHA-256 digests of the final normalized JSON and optional rights
file in /etc/qellys/reel_approvals.json under arrays `official_final_feeds` and `licenses`.
Keep the file read-only to this process. Never approve demo, replay or backtest inputs.
These digests attest to reviewed files. They cannot independently establish ownership or
the authenticity of an upstream feed. No production approvals ship here.

The approved adapter must supply environment production, origin official, provider,
approved/complete/final true, sport, ISO game day, game AWAY@HOME, game_id and full schedule
with matching team codes, day and sport. Include full roster with exact ledger names,
teams and stable player IDs. Bind ticket and leg numbers to the ledger's current settled_ts.
Use player_id, market, label, final integer box_total, provider revision and grade_revision
from the same verified final snapshot. Reconcile corrections before approval. Use one event
per potential credit for that player and market in official chronological order, seq from 1,
unique id, game_id, player_id, market, revision, period, clock and final decision confirmed
or overturned. For baseball supply half-inning as period and untimed as clock.

Supported overs are NFL/CFB receptions, NBA/CBB ast, NHL sog and MLB hits. Use canonical
labels such as 6+, over 5.5 or over 6.0. A tie is a push and has no winning crossing.
Only game_two and game_three with fully decided legs qualify. Omit adjusted or quoted
tickets, score pairs, SGPX and void legs. The one-unit result is the ledger's tracked
take-price result. A successful leg can appear on a losing ticket. Never treat this
selected sample as the sport's overall record or describe the crossing as a ticket win.

## Review boundary

Rights JSON must match environment, game_id and event_id. Supply owner, license_id,
asset_ref (opaque cleared asset ID), approved true, platform instagram, commercial_organic
true, timezone-aware expires, geography worldwide and edit_scope trim_crop_caption_brand.
Narrower rights need a separate review. No broadcast links or credentials.

Read only production-reels.sqlite, table drafts, manifest JSON. One sport/game day and
one sport/game/event topic can each be reserved once. A fresh queue loses that history.
The frames are copy for a branded vertical edit. Every manifest has publish false.
A future consumer must revalidate current ledger, event revision, rights, expiry and asset
identity immediately before rendering and again before posting. Quarantine stale drafts
and require review on corrections. Never automatically resubmit a duplicate or switch
to a different queue. Keep Threads and Discord disabled. No publisher, scheduler, clip
download, video rendering or production feed connector is included.

## Local diagram preview

Only the synthetic sixth-reception storyboard from the CLI test is supported. The
fixture timestamp is the generation time, independent of the fictional game date.
Generate it in a private scratch directory from the checkout with these commands.

    review=$(mktemp -d)
    python3 -c 'import json,runpy; print(json.dumps(runpy.run_path("tests/test_report_reels.py")["run"]()))' > "$review/story.json"
    python3 tools/render_report_reel.py "$review/story.json" --out "$review" --dry-run
    python3 tools/render_report_reel.py "$review/story.json" --out "$review"

Dry run validates the exact storyboard, including the provider revision, labels and
blocked clip field, without any media dependency. After 24 hours regenerate the fixture.
Rendering needs optional local FFmpeg with drawtext and libx264. The 12-second silent
720×1280 diagram uses only generated colors, type and shapes. The output is hard-linked
into place without replacement. Every frame carries a fixture warning. No production
manifest, external media, footage license or URL is accepted. The file is for review
only. An exported MP4 cannot technically prevent someone manually uploading a copy.

## Once-configured daily intake (proposed, disabled)

1. Obtain permission for commercial use of the authoritative statistics. Configure
   an approved provider identity, sport and market allowlist, schedule and roster IDs,
   game timezone, finality delay and correction window on an authorized host.
2. Run a separate trusted verifier under an existing scheduler after grading. It must
   authenticate the source, verify game completeness and final revisions against the
   official box and latest ledger settlement, and reject uncertain mappings. Preserve
   the signed source evidence and immutable normalized bytes. Select candidates in
   stable order independent of result, including losses.
3. Only after explicit authorization of that verifier, let its separate privileged
   process atomically refresh the existing digest registry for verified snapshots.
   Keep licenses separately approved. The CLI continues checking each exact digest
   and has no authority to approve files. Until configured, manual approvals remain.
4. Use one persistent, backed-up queue per environment. Reconcile recent revisions
   before each run. On a correction revoke the old digest, quarantine the draft by
   topic in the downstream review system and stop reuse. Keep its dedupe reservation.
   A reviewed supersession process is still required. Never silently replace a draft.
5. Alert the operator on exceptions only. No daily human file review would be needed
   for unchanged verified sources after this setup. Production rendering and distribution
   remain disabled and would need fresh approval and revalidation at each handoff.
