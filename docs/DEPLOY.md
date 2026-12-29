# Pushing to the website — the exact order

Ethan, 2026-08-20: *"put in exact steps and order how i push everything
to the website."*

Asked twice now, so this is the one page that answers it end to end. It is
short on purpose. `deploy/README.md` is 540 lines about how to BUILD the
droplet — a job done once — and this is the job done every day.

---

## The short version

**Almost always, this is the whole thing:**

```bash
ssh qellys
cd /srv/qellys
./deploy/deploy.sh --no-tests
```

Then force-quit the app on your phone and reopen it.

(`qellys` is an `~/.ssh/config` alias — §2 sets it up. Until you have it,
`ssh root@qellysbook.com`.)

If you did not change any code yourself, you do not need step 0 below and
you do not need to touch the laptop at all. Claude pushes to GitHub; the
droplet pulls from GitHub. The laptop is not in that path.

---

## The full order, every step

### 0. Only if YOU changed files on the laptop

Skip this entirely if the work came from Claude — it is already on GitHub.

```bash
cd ~/App
git status                       # look at what you changed
git add -A
git commit -m "what you changed"
git push -u origin claude/sports-betting-app-vhgmho
```

### 1. Check the branch is green

Open GitHub → the repo → **Actions**. The newest run on
`claude/sports-betting-app-vhgmho` should have a green tick.

This is the release gate, and it is why step 3 can skip the suite.
Running the tests on the droplet takes about an hour on two vCPUs; the
tick costs nothing and tests the same code on three Python versions.

**Red tick?** Do not deploy. Tell Claude, with the name of the failing
job.

### 2. Get onto the box

```bash
ssh root@qellysbook.com
cd /srv/qellys
```

**Not `ubuntu-s-1vcpu-1gb-nyc1`.** That is the droplet's NAME in the
DigitalOcean dashboard, not a hostname — nothing resolves it, and the
`cd` on the next line then runs on your laptop instead, which is the
confusing part. The domain is an A record straight to the droplet
(143.198.169.53), so the domain works as the ssh host.

Better, once: put this in `~/.ssh/config` on the laptop.

```
Host qellys
    HostName qellysbook.com
    User root
```

Then it is `ssh qellys` for ever, and it keeps working if the IP ever
changes.

### 3. Deploy

```bash
./deploy/deploy.sh --no-tests
```

What that one command does, in order, so nothing is a surprise:

1. backs up both databases;
2. prints the SHA it is currently on, and the one-line command to roll
   back to it;
3. `git pull --ff-only` — **it pulls for you. Do not run `git pull`
   yourself**;
4. restarts the service;
5. waits until the site answers, then prints the SHA it landed on.

The restart runs a full `refresh_all()`, so every board rebuilds by
itself. **There is no second command.** No separate build step, no
migration to run.

### 4. Read the last line

It prints the short SHA it ended on. Compare it to what Claude said the
deploy should land on.

* **Same SHA it printed at the START** — the pull brought nothing. Nearly
  always the checkout is on the wrong branch:
  `git rev-parse --abbrev-ref HEAD` will say which.
* **`--ff-only` refused** — the box has local commits or edits. Nothing
  restarted and the old code is still serving, which is the safe outcome.
  **Do not force it.** That is a tell-Claude moment.

### 5. Look at it

* On the laptop: **Cmd-Shift-R** once before judging anything visual.
* On the phone: force-quit the app and reopen. It checks for a new shell
  by itself now, but a force-quit is instant.

---

## The explainer: the one thing this project installs

Everything else here is the standard library. The plain-English
explainer on the prop page (engine/explainer.py) talks to the model
through the official `anthropic` Python package, and the service's
python is `/usr/bin/python3`, so it is installed for the box, once:

```bash
# The droplet image ships without pip (2026-09-05: "No module named pip"),
# so pip itself comes first.
sudo apt update && sudo apt install -y python3-pip
# Ubuntu 24.04 refuses to touch the system python without
# --break-system-packages, and then refuses to REMOVE apt's own copy of
# typing_extensions ("RECORD file not found ... installed by debian",
# 2026-09-05 on the box). --ignore-installed lays pip's newer copies
# under /usr/local, which python reads first, and leaves apt's alone.
# PINNED, WITH HASHES (audit 2026-09-30, E-6): requirements.txt names the
# exact SDK and every package it pulls in, and pip refuses any file whose
# bytes do not match. `python3 launch.py --todo` says if the box drifts.
cd /srv/qellys && sudo python3 -m pip install --break-system-packages --ignore-installed --require-hashes -r requirements.txt
# Must print a version AS THE SERVICE USER, or the service will not see it:
sudo -u qellys python3 -c "import anthropic; print(anthropic.__version__)"
```

Then the two values it reads, into /etc/qellys/env the usual way (the
model id is the exact string Claude gave you in chat; the key is from
console.anthropic.com):

```bash
sudo ./deploy/setenv.sh QB_EXPLAIN_MODEL <model id>
sudo ./deploy/setenv.sh ANTHROPIC_API_KEY          # prompts, reads silently
sudo systemctl restart qellys
```

Until both are set the button on the prop page says "The explainer is
not switched on for this site yet" — nothing breaks, nothing spends.
Answers are cached per build in data/explain_cache.json, so a pick
costs one call per rebuild however many people tap it.

## Ask Qellys rides on the same key

The Ask page (engine/askbot.py, POST /api/ask) uses the same package and
the same ANTHROPIC_API_KEY — nothing new to install. Until the key is
set the page says "Ask isn't switched on for this site yet".

- **Model:** Claude Sonnet 5 at low effort by default (turned down from
  Opus on 2026-09-23). Set `QB_ASK_MODEL` to change it, e.g.
  `sudo ./deploy/setenv.sh QB_ASK_MODEL claude-haiku-4-5` for the cheapest,
  or `claude-opus-5` for the most careful. It no longer follows
  QB_EXPLAIN_MODEL.
- **Cost:** an opening question is answered once per board build and then
  served from data/ask_cache.json for free; the night's summary rides in
  the prompt cache. Every call and cache hit is logged by day with an
  estimated dollar figure:

  ```bash
  sudo -u qellys python3 -m engine.askbot usage      # last 7 days
  sudo -u qellys python3 -m engine.askbot usage 30
  ```
- **What it can answer:** any league, whichever tab is open. Every
  league's board rides along, and the model can look things up in
  data/history.db, the same database the Teams and Players pages read:
  two teams' past meetings, a team's seasons and latest results, any
  player's latest games or his games against one team, a whole league's
  table (best or worst defense, offense, standings, covers, overs) and a
  season's stat leaders. It also reads tonight's slate, our picks and
  parlays, each book's price and the line moves, a player's hit rate
  against a line, a team's betting splits (home, away, favorite,
  underdog), the injury board, schedules, the live scoreboard (never
  cached), the futures simulation, our record by window with the settled
  bets themselves, and it does odds arithmetic with a calculator rather
  than in its head. A question that
  needs a lookup costs one more round (at most 3 rounds, 6 lookups);
  the usage report counts them in its `lookups` column. It can only
  answer from seasons that database holds.
- **Every feed the site pulls (2026-09-23).** Ethan: *"make sure the AI
  chat is pulling live data and all that shit that we usually access and
  have keys for."* It also reads the league's own standings (with the
  projected seeds and each team's close-game record), rosters and depth
  charts with recent signings, the news headlines, the book report card,
  Kalshi and Polymarket prices, the live market feed (edges appearing and
  dying, line moves), our open bets live, the day's top pick across every
  league, NFL play-by-play efficiency (EPA, pass rate over expected,
  pace), the fantasy desk, the UFC card live, a player's injury history,
  each pick's line since it opened, and MLB starters, parks and umpires.
  Every question also carries when each board was built, so it can say
  how fresh a number is. The live ones (scores, the market feed, our live
  bets, prediction markets, news) are never served from the answer cache.
- **Fantasy (2026-09-23, Ethan: "users should be able too ask the Qellys
  chat about fantasy questions too").** Two lookups beside the fantasy
  desk: `fantasy_points` (start/sit — up to six players' projected points
  this week in PPR, half-PPR or standard, from the NFL board's own
  projections plus expected touchdowns, with the season average, the
  week-to-week swing and the matchup line) and `defense_vs_position`
  (what every defence gives up per game to QBs, RBs, WRs or TEs, from the
  stored game logs). The prompt says start/sit advice is welcome and is
  not a bet; the rule against telling anyone to bet stands.
- **Keys:** Ask spends none. The odds feed, CFBD and Kalshi are pulled by
  the refresher on its own schedule and budget, and Ask reads what the
  refresher wrote, so a busy chat can't burn the Odds API quota.
- **Web search (2026-09-23, Ethan: "Yeah add it").** When our data has
  nothing on a question (breaking news, a trade, an injury update, a
  league we don't store) Ask searches the web through the same
  ANTHROPIC_API_KEY; there is no other key. Odds, lines, picks,
  probabilities and our record still come only from our data. The pages it
  used show under the answer as links, and a web answer is never served
  from the cache. FanDuel's and DraftKings' sites are left out of it.
  - **Cost:** $10 per 1,000 searches plus the tokens the results add. At
    most 3 searches per call and **300 a day** across the site; the usage
    report has a `searches` column and folds a cent a search into `~usd`.
  - **Change the daily cap, or turn it off:**

    ```bash
    sudo ./deploy/setenv.sh QB_ASK_WEB_DAILY 100   # or 0 for off
    sudo systemctl restart qellys
    ```
  - If an admin has switched web search off in the Claude Console
    (Settings → Privacy), Ask answers without it and logs one line saying
    so; turn it back on there and restart the service.
- **Limits:** subscribers only, 8 questions a minute per IP
  (server.RATE_ASK_PER_MIN).

## Analytics: built, switched off until you say yes

Your product audit's item 14: where subscribers come from, which page
converts them, how many open the Record, who comes back after a day and
after a week. `engine/analytics.py` counts that as daily totals only (no
cookie, no id, no IP, no URL), and it is **off**: while off the page sends
nothing and the server stores nothing, so the Privacy Policy's "We run no
analytics" stays true.

Turning it on changes what the policy has to say, so the two go together.
You approved the wording on 2026-09-30 and `web/privacy.html` carries it
(§1, §2.1, §2.5). The policy ships first; once that deploy is live:

```bash
sudo ./deploy/setenv.sh QB_ANALYTICS 1
sudo systemctl restart qellys
```

Then, any time:

```bash
sudo -u qellys python3 -m engine.analytics report       # last 7 days
sudo -u qellys python3 -m engine.analytics report 30
```

## The account wall: on with the paywall

Signed out, the site opens on the sign-up (Real's first screen); the plans,
the Record, Log in, a reset and checkout stay open, and a shared link opens
once the account exists (`engine/gate.account_wall`, app.js `ACCOUNT_OPEN`).
It follows `QB_PAYWALL` unless told otherwise:

```bash
sudo ./deploy/setenv.sh QB_ACCOUNT_WALL 0     # strangers may look around first
sudo ./deploy/setenv.sh --unset QB_ACCOUNT_WALL   # back to following the paywall
sudo systemctl restart qellys
```

## When you are home and want the chores list

```bash
cd ~/App && python3 launch.py --todo
```

Reads your real database, ledger and environment and prints what is
actually outstanding, with the command for each. This is a laptop thing
and has nothing to do with deploying.

---

## Going live with Stripe, and turning the paywall on

Both are one job, done once, and the ordering is not optional — see
**`docs/GOLIVE.md`**, which is every command in order with nothing else
in it. This page is for the deploy you do every day.

---

## If something looks wrong after a deploy

**Roll back.** `deploy.sh` printed the exact command at the start, with
the old SHA already filled in. It looks like:

```bash
git checkout <old-sha> && ./deploy/deploy.sh --no-tests
```

That is always safe and always fast. Diagnose afterwards, not while the
site is down.

Useful while you are there:

```bash
sudo systemctl status qellys                    # is it even running
sudo journalctl -u qellys --since "10 min ago"  # what it said
sudo journalctl -u qellys --since "10 min ago" | grep -i "error\|traceback"
```

---

## Behind Cloudflare

Cloudflare went in front of the live site on 2026-08-21, which added a hop
the address logic had not accounted for:

    browser → Cloudflare → Caddy → the app

**Run this once, and after any Cloudflare change:**

```
sudo /srv/qellys/deploy/cfips.sh
sudo systemctl restart qellys
```

### Why it matters

`deploy/Caddyfile` replaces `X-Forwarded-For` with the peer Caddy saw.
Before Cloudflare that was the browser. After Cloudflare it is a Cloudflare
edge server — so every visitor in a city arrived as the same handful of
addresses, and `rate_ok` buckets by caller. That is **300 API calls and 20
sign-ins a minute shared by all of them**, not each. A quiet site never
notices; a site that has just been posted to Instagram starts handing 429s
to paying customers, and the 429 says "slow down".

Cloudflare sends the real address in `CF-Connecting-IP`. That header is
believed only when the machine that spoke to our proxy was genuinely
Cloudflare, checked against their published ranges — which is what
`cfips.sh` installs. Any client can set that header, so believing it on
sight would let anyone pick their own rate-limit bucket, or fill somebody
else's.

**Without the list nothing breaks and nothing is exposed** — the app falls
back to the forwarded hop, exactly as before. It just cannot tell your
visitors apart. `engine/cfips.py` has the long version.

```
./deploy/cfips.sh --check      # what is installed, and how old
```

Cloudflare's ranges change rarely but they do change. Weekly refresh:

```
0 5 * * 1 /srv/qellys/deploy/cfips.sh >/dev/null 2>&1
```

### Turning it back on, step by step (2026-10-10)

The proxy was found OFF on 2026-10-09 (no `cf-ray` header, `server` was
Caddy). Ethan wants the site faster above all; with the proxy on, the TLS
handshake happens at a Cloudflare server near the reader instead of on the
droplet, and the board art and fonts are served from that nearby server.
The app already handles the extra hop (`engine/cfips.py`, the weekly
`qellys-cfips.timer`, installed 2026-10-01).

Dashboard labels move around; the search box at the top of the Cloudflare
dashboard finds any setting below by its name.

**0. Baseline, from your laptop (not the box), before changing anything:**

```
curl -o /dev/null -s -w "connect %{time_connect}s  tls %{time_appconnect}s  first byte %{time_starttransfer}s  total %{time_total}s\n" https://qellysbook.com/
```

Run it three times and keep the numbers.

**1. SSL/TLS → Overview → encryption mode: Full (strict).** Do this FIRST.
On "Flexible" Cloudflare talks plain HTTP to Caddy, Caddy redirects to
HTTPS, and every page loops ("too many redirects"). Strict means
Cloudflare checks Caddy's real certificate.

**2. SSL/TLS → Edge Certificates:**
- Always Use HTTPS: **Off.** Caddy already redirects to HTTPS, and Caddy
  renews its own certificate over plain HTTP; Cloudflare redirecting
  first can get in the way of that renewal.
- Minimum TLS Version: 1.2. TLS 1.3: On.
- HTTP Strict Transport Security: leave Cloudflare's **off**; Caddy sends it.

**3. Caching → Configuration:**
- Browser Cache TTL: **Respect Existing Headers.** This one matters most.
  Any other value overrides the Caddyfile's `no-cache` on the app's code,
  and phones keep an old app.js after a deploy (the iOS bug of 2026-08-17).
- Caching Level: Standard.
- Always Online: **Off.** It shows an old copy when the box is down, and
  an old copy of an odds site shows old prices.

**4. Caching → Tiered Cache → Smart Tiered Caching: On.**

**5. Caching → Cache Rules → Create rule.** Name it `Never cache the API`.
"Custom filter expression": Field **URI Path**, Operator **starts with**,
Value **/api/**. Then: Cache eligibility **Bypass cache**. Deploy.
Cloudflare does not cache the API by default; this makes sure a signed-in
reader's answer can never be stored and handed to someone else.

A second rule, `Keep the boards a minute`: Field **URI Path**, Operator
**starts with**, Value **/data/**. Cache eligibility **Eligible for cache**;
Edge TTL **Use cache-control header if present, bypass cache if not**;
Browser TTL **Respect origin**. Deploy. Cloudflare does not keep a `.json`
file by itself, so without this every reader's copy of the record (2.2 MB, 355
KB packed, 29 December 2026) is packed again by the box's one processor. The
site already says how long each file is good for: a minute for the boards,
and "ask again" for the live scores, which this rule obeys. Nothing under
`/data/` holds a paid pick; those are answered by `/api/`, which rule 5 never
stores.

**6. Speed → Settings (it may say Optimization):**
- HTTP/2: On. HTTP/3 (with QUIC): On. 0-RTT: Off.
- Early Hints: On.
- Rocket Loader: **Off.** It rewrites the page's scripts and the site's
  security policy blocks the rewritten ones: a blank page.
- If it offers Web Analytics / Real User Measurements "automatic setup",
  decline: it injects a script the security policy blocks.

**7. Security:**
- Bots → Bot Fight Mode: **Off** (it blocks the Stripe webhook; below).
- Email Address Obfuscation (Scrape Shield): **Off** (it rewrites pages).
- Leave the Security Level and the free managed rules as they are.

**8. DNS → Records:** edit `qellysbook.com` (type A) and switch Proxy
status to **Proxied** (the orange cloud), Save; the same for `www`, and
for an AAAA record if there is one. Do not touch MX or TXT records (email).
Proxied records take about five minutes.

**9. On the box:**

```
sudo /srv/qellys/deploy/cfips.sh && sudo systemctl restart qellys
/srv/qellys/deploy/cfips.sh --check
systemctl list-timers qellys-cfips.timer
```

`--check` should say about 22 ranges and 0.0 days old; the timer should show
a next run.

**10. Checks, from your laptop:**

```
curl -sI https://qellysbook.com/ | grep -iE "^server|cf-ray"
curl -sI https://qellysbook.com/fonts/archivo-narrow.woff2 | grep -i cf-cache-status
curl -sI https://qellysbook.com/fonts/archivo-narrow.woff2 | grep -i cf-cache-status
curl -s -o /dev/null -D - https://qellysbook.com/api/cfb/recommendations | grep -i cf-cache-status
```

- `server: cloudflare` and a `cf-ray` line: the proxy is on.
- The font: `MISS` the first time, `HIT` the second: art and fonts come
  from Cloudflare now.
- The API: `DYNAMIC` or `BYPASS`, never `HIT`.
- A board, asked twice within the minute: `HIT` the second time:
  `curl -s -o /dev/null -D - https://qellysbook.com/data/record.json | grep -i cf-cache-status`
- Then step 0's timing line again, three times, and compare.
- Stripe → Developers → Webhooks → the endpoint → Send test webhook: `200`.
- On your phone: sign in, open Live during a game, ask Ask Qellys one
  question.

**11. A month later, the certificate renewed:** on the box,

```
echo | openssl s_client -connect 127.0.0.1:443 -servername qellysbook.com 2>/dev/null | openssl x509 -noout -enddate
sudo journalctl -u caddy --since "-45 days" --no-pager | grep -iE "certificate obtained|could not get certificate" | tail -5
```

The date should keep moving forward (Caddy renews about 30 days before it
runs out). If the journal says "could not get certificate", tell me.

**If anything goes wrong:** DNS → set both records back to **DNS only**
(grey). The site is back to direct within about five minutes; nothing on
the box needs undoing. What the symptoms mean:
- "Too many redirects": step 1 is not Full (strict).
- Error 525 or 526: Cloudflare cannot verify Caddy's certificate. Go grey
  and send me the step 11 output.
- A blank page or dead buttons: Rocket Loader or Email Obfuscation is on.
- The Stripe test webhook fails: Bot Fight Mode is on.
- Long Ask Qellys answers cut off with error 524: Cloudflare's free plan
  stops waiting after 100 seconds. Tell me if you see it.

### Bot Fight Mode and the Stripe webhook

Bot Fight Mode challenges traffic that does not look like a browser. A
Stripe webhook is a POST from a datacentre, which is exactly that shape,
and **on the free plan Bot Fight Mode cannot be scoped to skip a path**.

Check it, do not assume it:

> Stripe → Developers → Webhooks → your endpoint → **Send test webhook**.
> A delivery that is not `200` means Cloudflare is eating it.

If it is being eaten, the fix is a WAF rule that skips
`/api/billing/webhook`, or turning Bot Fight Mode off.

**Either way a blocked webhook no longer costs a sale.** The browser comes
back from Checkout carrying the Checkout Session id, and
`/api/billing/confirm` asks Stripe directly whether that session was paid
— see `engine/billing.reconcile_session`. Nothing has to be delivered to
us for a customer to get in. The webhook is still what keeps the status
correct afterwards (renewals, cancellations, failed cards), so it is worth
fixing regardless.

### Lock the origin

Cloudflare only protects what goes through it. Do this only after every check
in step 10 has passed, with `cfips.sh --check` saying about 22 ranges, and
with nobody mid-game. Keep your ssh window open; ssh itself is never touched.

**1. Look at what is open now** (reads only). Note how 80 and 443 are
written, because step 4 removes exactly those lines:

```
sudo ufw status numbered
```

**2. Let every Cloudflare range in**, both ports. This adds and removes
nothing else:

```
grep -oE '^[0-9a-fA-F.:]+/[0-9]+' /etc/qellys/cloudflare-ips.txt | while read -r r; do sudo ufw allow proto tcp from "$r" to any port 80,443; done
```

**3. Open the site on your phone, off the wifi.** It must load.

**4. Take away the two open doors.** Until this step the ones above lock
nothing, because the old rules still let everybody in. Use the words step 1
showed; these are the usual ones, and "Could not delete" means yours are
written another way:

```
sudo ufw delete allow 80/tcp
sudo ufw delete allow 443/tcp
```

**5. Check again**: the phone loads the site, and Stripe's test webhook still
answers `200`.

**The way back**, at any moment, is one line:

```
sudo ufw allow 80/tcp && sudo ufw allow 443/tcp
```

If you ever switch the proxy off (grey cloud), run the way back FIRST: with
the doors locked and no Cloudflare in front, nobody can reach the site. When
Cloudflare's ranges change, run step 2 again after `cfips.sh`.

---

## When it gets busy

The app serves at most `QB_MAX_INFLIGHT` requests at once (default 64) and
answers `503` with a `Retry-After` beyond that.

`ThreadingHTTPServer` starts a thread per connection and has no ceiling of
its own. On a 1GB droplet a burst walks the box into swap and then into
the OOM killer, and what dies is the whole process — every signed-in
session with it, and usually the headroom you would have needed to ssh in
and fix it. A ceiling turns that into the failure anybody would choose:
a few callers retry, everyone already being served finishes.

Raise it if the box is bigger:

```
sudo ./deploy/setenv.sh QB_MAX_INFLIGHT 128
sudo systemctl restart qellys
```

Caddy serves every static file, so the only things reaching Python are API
calls. Per signed-in visitor that is roughly one account sync a minute
plus a status check per page load — the boards themselves come off disk
through Caddy with a minute of cache in front of them.
