# Free NFL report release

Review only until the owner authorizes release. The article is an editorial retrospective.
It makes no claim that this was a posted pick. The pregame comparison comes from the
[Bills preview](https://www.buffalobills.com/news/bills-vs-bears-breakdown-what-advanced-stats-say-about-the-primetime-week-15-matchup).
The [NFL gamebook](https://static.www.nfl.com/image/upload/v1797755120/gamecenter/ac603d57-4feb-11f1-abca-2c54536568a9.pdf)
has the scoring summary on PDF pages 1–2, individual stats on 3 and team totals on 4.

## Confirm the trigger before authorizing a push

At the reviewed base 4b327d0f, deploy/README.md describes Cloudflare DNS and optional
proxying. The two GitHub workflows run tests and health checks. No Pages/Workers deploy
trigger was found in the tree or in GitHub commit statuses. Dashboard-only settings
and actual host state are unknown. Check the domain's DNS origin, Workers routes and
Workers & Pages project build settings, production branch and deploy hooks in Cloudflare.
If any intercepts this route, verify its origin and rollback process before release.
Do not create a second deployment or assume that closing a PR rolls back a release.

On the authorized host check these read-only commands against the expected droplet.

    cd /srv/qellys
    git status --short --branch
    git rev-parse HEAD
    systemctl is-active qellys-update.timer
    systemctl list-timers qellys-update.timer
    sudo grep '^QB_UPDATE_REQUIRE=' /etc/qellys/env

The timer runs deploy/autoupdate.py every five minutes. It follows the checked-out
branch with a fast-forward pull, rebuilds the trimmed shell and may defer restarts.
Confirm the live branch below, a clean tree and the expected revision. Default mode
accepts a branch head. Tag mode requires a deploy-* tag at that exact SHA. Signed mode
requires a commit the host can verify. Follow the operator's existing signing/tag
procedure for both release and rollback. Do not bypass a gate.

## Release after approval

Use a clean separate release checkout during the window in CLAUDE.md. Confirm PR 6 CI
is green, and that the outgoing diff contains only the reviewed work and release log.
Record the before and release SHAs in the operator log. A push to live can deploy.

    git fetch origin
    live=claude/sports-betting-app-vhgmho
    before=$(git rev-parse "origin/$live")
    git switch -c "release/free-report-$before" "$before"
    git fetch origin refs/heads/codex/growth-nfl
    git merge --no-ff --no-commit FETCH_HEAD

Stop for conflicts or an unexpected PR head. Add the UTC release entry to docs/CHATS.md
with reviewed work SHAs, visible changes and host steps. Leave other entries intact.

    git add docs/CHATS.md
    git commit -m "Release the public NFL retrospective and campaign counts"
    release=$(git rev-parse HEAD)
    git diff --check "$before" HEAD
    git diff --stat "$before" HEAD
    python3 run_tests.py && QB_BROWSER_TESTS=1 python3 run_tests.py --browser
    python3 docs/claims.py list
    git ls-remote origin "refs/heads/$live"

Both gates must pass. Stop and integrate and retest if live moved. Only after final
approval push the tested merge commit and compare the returned SHA with release.

    git push origin "HEAD:refs/heads/$live"
    git ls-remote origin "refs/heads/$live"

Verify host HEAD and journalctl -u qellys-update.service -n 40 after the timer runs.
Check the app service and public behavior below before releasing the growth claim.

## Smoke checks

Use paced public GETs with User-Agent qellys-check/1.0. Use a signed-out browser
at phone and desktop widths. No payment or account creation is needed.

- Check / and /sample-nfl.html return 200. Confirm the article heading in the HTML
  to catch an app-shell fallback. Confirm the static home anchor and the welcome,
  post-Skip and plans CTAs. No login or card is required to read.
- Check /robots.txt and /sitemap.xml. The sample must be allowed and listed once.
  Check no noindex meta or X-Robots-Tag at the edge. Canonical must be
  https://qellysbook.com/sample-nfl.html even with tags. Check both source links.
- Test these query strings on / and directly on /sample-nfl.html.
  Follow Record, go back and follow plans. Confirm the same tags precede the hash.
  Confirm normal signup, login and member access using authorized test sessions.
  Check trial eligibility and terms against billing status without submitting a card.

      ?utm_source=instagram&utm_medium=social&utm_campaign=nfl_sample
      ?utm_source=newsletter&utm_medium=email&utm_campaign=nfl_sample
      ?utm_source=partner&utm_medium=referral&utm_campaign=nfl_sample

- With existing analytics enabled, check /api/event responses and run
  python3 -m engine.analytics report 7 in the app environment. Check the NFL sample
  table for views and trial button clicks. These are event counts, including repeats.
  With analytics off expect no sample events. Do not turn it on as part of this release.
  Check stale HTML and JS at the edge if the host is current but the content differs.

## Measurement boundary

Only the three listed source buckets on nfl_sample enter the campaign table. No raw
tags, account identifiers or referral URLs are added to analytics. Counts require
JavaScript and a successful billing status response. A trial click opens plans.
engine/billing.py records trial_started only on a billing state transition, with
no page or source. Starts are sitewide. There is no visitor join or per-channel
trial conversion rate. Use billing records for payment and renewal truth. Attaching
a channel to a confirmed trial would require separately reviewed consent, retention
and billing integration. This release does none of that.

## Rollback

With approval, start from current live, using the recorded merge SHA as release.
Check first parent is the recorded before SHA. Revert only this merge, preserve later
commits and restore the prior log entries plus a dated rollback entry in docs/CHATS.md.

    git fetch origin "refs/heads/$live"
    git switch -c "rollback/free-report-$release" FETCH_HEAD
    git revert --no-commit -m 1 "$release"
    git restore --source=HEAD --staged --worktree docs/CHATS.md

Stop on conflicts. After adding the rollback entry run the same review and gates.

    git add docs/CHATS.md
    git commit -m "Revert free report release"
    git diff --check HEAD^ HEAD
    python3 run_tests.py && QB_BROWSER_TESTS=1 python3 run_tests.py --browser

After gates and approval repeat the explicit live push, remote and host SHA checks
and smoke checks. Verify the sample CTA and sitemap entry disappeared, and the old
report body is no longer served. A 200 shell fallback alone proves nothing.
