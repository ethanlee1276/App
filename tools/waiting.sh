#!/usr/bin/env bash
# Everything that waits for the owner on the box, in one command (the owner, 1 January 2027: "I want every single thing
# that needs to be ran. If you can combine it into like one chunk of code I can run").
#
#   cd /srv/qellys && sudo bash tools/waiting.sh          asks two questions, then works by itself
#   cd /srv/qellys && sudo bash tools/waiting.sh --show   what it found, to paste back
#
# The steps are docs/RUN_NEXT.md's, by their numbers. It asks before anything that changes a setting and before anything
# that spends odds credits; the rest only reads, and nothing is ever deleted. It runs on after the window is closed, one
# step at a time, behind the site: lowest priority, and the first to go if memory runs out. An email address never
# reaches the answer.
set -u

REPO="${QB_REPO:-/srv/qellys}"
ENVF="${QB_ENV_FILE:-/etc/qellys/env}"
OUT="${QB_WAITING_OUT:-/var/tmp/qellys-waiting}"
CADDY="${QB_CADDYFILE:-/etc/caddy/Caddyfile}"
CLOGS="${QB_CADDY_LOGS:-/var/log/caddy}"
SITE=https://qellysbook.com
KEEP=40          # lines of each step that go into the answer; the whole of it stays in $OUT

# homecheck.py's reads: the December ones never pasted back (01a to 01g, 00z), then the audit's, whose tests count games from
# 9 December on and were last read that day.
CHECKS="paidaccess seats nbasits qbseats wetpicks threes legsatbook shadow
ratings altitude crews tickets grading newslag livebar sits mlbrules talent
withinfirst signals blend scripts shrink residual closes longshots losepaths stories shapes crossed
scoreboard gaptest ranks"

[ "$(id -u)" = 0 ] || { echo "Put sudo in front: cd $REPO && sudo bash tools/waiting.sh"; exit 1; }

show() {
  [ -f "$OUT/answer.txt" ] || { echo "Nothing yet. Start it with: cd $REPO && sudo bash tools/waiting.sh"; exit 0; }
  cat "$OUT/answer.txt"
  if [ "$(cat "$OUT/now" 2>/dev/null)" = DONE ]; then echo "ALL DONE. Copy everything above and paste it into the chat."
  else echo "STILL WORKING, now on: $(cat "$OUT/now" 2>/dev/null). Ask again later with --show."; fi
}

mask() { sed -E 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/[email]/g'; }

# step NAME MINUTES COMMAND...: run it, keep the whole output, put its last lines in the answer. One that fails stops nothing.
step() {
  local name="$1" mins="$2"; shift 2
  echo "$name" > "$OUT/now"
  local t0=$SECONDS
  timeout "$((mins * 60))" "$@" > "$OUT/$name.txt" 2>&1 < /dev/null
  local code=$?
  { echo "=== $name (exit $code, $((SECONDS - t0))s, $(wc -l < "$OUT/$name.txt") lines)"
    tail -n "$KEEP" "$OUT/$name.txt" | cut -c1-400 | mask; echo; } >> "$OUT/answer.txt"
}

asq() { runuser -u qellys -- nice -n 19 "$@"; }
secret() { sed -n "s/^$1=//p" "$ENVF" | tail -1 | sed -E "s/^[\"'](.*)[\"']\$/\1/"; }

caddy_settings() {
  if cmp -s "$REPO/deploy/Caddyfile" "$CADDY"; then echo "already installed"; else
    caddy validate --config "$REPO/deploy/Caddyfile" --adapter caddyfile || { echo "NOT installed: the check failed"; return 1; }
    cp -p "$CADDY" "$CADDY.before-waiting" && cp "$REPO/deploy/Caddyfile" "$CADDY" || { echo "NOT installed"; return 1; }
    if ! systemctl reload caddy; then
      cp -p "$CADDY.before-waiting" "$CADDY"; systemctl reload caddy; echo "NOT installed: put back as it was"; return 1
    fi
    echo "installed; the old one is $CADDY.before-waiting"; sleep "${QB_WAITING_PAUSE:-5}"
  fi
  curl -s -o /dev/null -w "a board that is not there answers %{http_code} (404 is right)\n" --max-time 20 "$SITE/data/no-such-board.json"
}
stripe_events() {
  export STRIPE_SECRET_KEY QB_SITE_URL
  STRIPE_SECRET_KEY="$(secret STRIPE_SECRET_KEY)"; QB_SITE_URL="$(secret QB_SITE_URL)"
  asq python3 launch.py --stripe-webhook
}
nba_fives() {
  if grep -q '^QB_NBA_FIVES=' "$ENVF"; then echo "already set"; return 0; fi
  QB_ENV_FILE="$ENVF" ./deploy/setenv.sh QB_NBA_FIVES look && systemctl restart qellys && echo "on, and the site restarted"
}
backup() {
  df -h / | tail -1
  ls -lt /var/backups/qellys 2>/dev/null | grep -m1 history-keep || echo "no packed odds history in the backups"
  nice -n 19 bash tools/catchup.sh KO
}
wallet_calls() {
  cat "$CLOGS/qellys.log.1" "$CLOGS/qellys.log" 2>/dev/null | grep '"/api/crypto/wallet' | python3 -c 'import sys,json
for l in sys.stdin:
    try: d=json.loads(l)
    except ValueError: continue
    print(int(d.get("ts",0)), d.get("status"), (d.get("request") or {}).get("method"))' | tail -20
  grep '"crypto_wallet"' data/logs/security.jsonl | tail -10
  asq python3 -m engine.cryptowallet --check
}
visitors() {
  asq python3 -c 'import sqlite3, time
from engine import accounts as A, socialfeed as F
c = sqlite3.connect("file:%s?mode=ro" % A.DB_PATH, uri=True); c.row_factory = sqlite3.Row
for r in c.execute("SELECT * FROM desk_hours ORDER BY hour DESC LIMIT 12"):
    d = dict(r); print(time.strftime("%d %b %H:%MZ", time.gmtime(d["hour"])), {k: d[k] for k in d if k not in ("hour", "since", "until")})
print("names that read like the site or its support (say which are not yours):")
for h, n in c.execute("SELECT handle, display_name FROM feed_profiles"):
    if F._reserved(h) or (n and F._reserved(n)): print(h, "|", n)'
}
later_sgpx() {
  asq python3 -c 'import sqlite3
from collections import defaultdict
from engine import ledger
c = sqlite3.connect("file:%s?mode=ro" % ledger.DEFAULT_DB, uri=True)
n = defaultdict(lambda: [0, 0, 0, 0.0])
for sport, fill, status, units in c.execute("SELECT sport, fill, status, pnl_units FROM parlays WHERE source LIKE ? AND ts >= ?", ("sgpx_day%", "2026-12-24")):
    x = n[sport, "later" if fill == "later" else "first"]
    x[{"won": 1, "lost": 2}.get(status, 0)] += 1; x[3] += units or 0
for (sport, which), x in sorted(n.items()): print("%-5s %-5s won %3d  lost %3d  open or void %3d  %+.2fu" % (sport, which, x[1], x[2], x[0], x[3]))
if not n: print("none on the record yet")'
}
contradictions() { local lg; for lg in cbb nba nfl; do asq python3 -m engine.contradictions --sport "$lg" --all; done; }
crypto_cost() { time asq python3 crypto_build.py --check | tail -3; }
safer_past() { export ODDS_API_KEY; ODDS_API_KEY="$(secret ODDS_API_KEY)"; asq python3 -m engine.saferpast nfl --yes; }
backtests() {   # the pass-rate read against 2025's real picks (00u), about half an hour each
  echo "AS TODAY"; asq python3 backtest.py 2025 --weeks 4-17 --real-lines | tail -18
  echo "WITH THE READ"; asq python3 backtest.py 2025 --weeks 4-17 --real-lines --team-context --context-mode read | tail -18
}

# `timeout` runs programs, not this file's functions: each comes back in here by its name.
own() { step "$1" "$2" bash "$OUT/run.sh" --fn "$1"; }
check() { local name="$1" mins="$2"; shift 2; step "$name" "$mins" runuser -u qellys -- nice -n 19 python3 "$@"; }

work() {
  cd "$REPO" || exit 1
  echo 1000 > /proc/self/oom_score_adj 2>/dev/null      # short of memory, this goes before the site does
  echo "Everything that waited, $(date -u '+%d %b %Y %H:%M') UTC, on $(git -c safe.directory='*' rev-parse --short HEAD 2>/dev/null)" > "$OUT/answer.txt"
  if [ "$1" = y ]; then own caddy_settings 5; own stripe_events 5; own nba_fives 5
  else echo "=== the three settings: not changed, you said no" >> "$OUT/answer.txt"; fi
  own backup 10; own visitors 10; own wallet_calls 10; own later_sgpx 10; own crypto_cost 10
  check potdcheck 10 potdcheck.py
  check hoopsdown 10 -m engine.hoopsdown
  check nbafives 10 -m engine.nbafives
  check seasonstage 10 -m engine.seasonstage
  local c; for c in $CHECKS; do check "$c" 20 homecheck.py "$c"; done
  check bugscan 20 -m engine.bugscan --hours 24
  own contradictions 20
  check chartfit 30 chartfit.py 2023 2026
  if [ "$2" = y ]; then own safer_past 30
  else echo "=== safer parlays' past prices: not bought, you said no" >> "$OUT/answer.txt"; fi
  own backtests 120
  echo DONE > "$OUT/now"
}

case "${1:-}" in
  --show) show; exit 0 ;;
  --fn) cd "$REPO" && "$2"; exit $? ;;
  --work) work "$2" "$3"; exit 0 ;;
  "") ;;
  *) echo "Use it alone, or with --show"; exit 1 ;;
esac

# Started late at night it would run into the nightly backup and the models' refit (about 04:00 to 08:00 UTC).
h=$((10#$(date -u +%H)))
if [ "$h" -ge 1 ] && [ "$h" -lt 9 ]; then
  echo "The box does its own heavy work at night. Start this between 4 AM and 8 PM Eastern. Nothing was run."; exit 1
fi
if pgrep -f "$OUT/run.sh --work" > /dev/null; then echo "It is already running."; show; exit 0; fi

echo "1) Three settings to change: the web server's new settings (checked first, the old ones kept), Stripe also telling"
echo "   us about chargebacks, and the NBA's starting fives looked up before the tip. The site restarts once."
read -rp "   Change them? y or n: " a
echo "2) What the books charged for safer NFL parlays: about 1,750 of the month's 100,000 odds credits."
read -rp "   Spend them? y or n: " b
case "${a:-}" in [Yy]*) a=y ;; *) a=n ;; esac
case "${b:-}" in [Yy]*) b=y ;; *) b=n ;; esac

mkdir -p "$OUT" && chmod 700 "$OUT" && cp "$0" "$OUT/run.sh" || exit 1   # a copy: an update of the site must not change it under way
echo starting > "$OUT/now"; echo "Just started." > "$OUT/answer.txt"
setsid nohup bash "$OUT/run.sh" --work "$a" "$b" > "$OUT/log" 2>&1 < /dev/null &
echo
echo "Started. It works by itself, for two hours or more; you can close this window."
echo "Then run this and paste back everything it prints:"
echo "  cd $REPO && sudo bash tools/waiting.sh --show"
