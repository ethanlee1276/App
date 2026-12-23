# Local Qellys Book component capture

From a clean checkout with Playwright and Chromium, choose a new private output path.

    python3 tools/ui_capture.py compare /tmp/compare-review --width 390
    python3 tools/ui_capture.py all /tmp/all-review
    QB_BROWSER_TESTS=1 python3 tests/test_ui_capture.py

The app runs on rendercheck's loopback server with its synthetic member status in a fresh
context. Only local static assets pass through. Browser API/data requests are answered
in memory, external requests, service workers and sockets are blocked. No profile,
storage export, cookie, key, account login or production connection is needed.
Screenshots use 2x pixels at 390×844 and 1440×844 CSS pixels. The CLI adds a visible
provenance strip inside each real component and writes a JSON sidecar including
UTC capture time, source, scope, kind, input and PNG hashes, app revision and route.
Keep that strip visible. Discard partial output after an error. Review pixels before use.

* compare opens #fantasy, This week, #ffc in fantasyweek.js. Empty chooser only.
* injuries opens #injuries, more.js summary tiles only. No individual health information.
* audit opens /?sport=nba#record and taps Game reports. Only the public rpFactRowHTML
  row is captured. No report expansion, recommendations, lines or ticket input.
* crypto opens #crypto, crypto.js cxMarketHTML global stats only. The phone's scrolling
  rail ends at the second tile in the crop. Check the font renders ↗ and ↘ on the host.

## Approved historical projections

Default examples are illustrative. Never cite their values as results. No live mode.
Only audit and crypto accept an explicitly authorized local JSON projection.

    python3 tools/ui_capture.py audit /tmp/archive-review --snapshot /private/approved.json

Exactly five keys: scope (audit or crypto), source (report_record?league=nba or crypto.json
respectively), as_of (ISO instant with offset), approved_public (true) and data.
This flag is an operator attestation. The CLI cannot authenticate the source.
Do not supply a raw archive or a board, even locally. Independently check the original
and permission first. For one final NBA row verified against league results, retain
date (YYYY-MM-DD), away and home (three-letter codes), scores [away, home], reads
[right, total], ratings and sim (right or wrong). For crypto retain only global.mcap,
vol, btc_dom, eth_dom and mcap_chg_24h as the five numeric keys inside data.
Fantasy and injuries are demonstration-only. Never send personal or paid data.

## What the crypto code measures

engine/sources/coins.py fetch_cb_daily and fetch_cg_daily feed crypto_build.py.
Coinbase daily candles are primary, with CoinGecko daily closes for unlisted coins.
data/crypto/daily/<id>.json holds rows [Unix UTC seconds, open, high, low, close, volume].
Use closed(store, now), which respects the last fetch across midnight. settled() uses
an extra day of lag for records. Public web/data/crypto/<id>.json has daily rows
and source. Never label a current partial candle a completed close.

engine/cryptooutlook.py combines six technical votes and Bitcoin's position against
its 200-day average. It estimates historical frequency of a higher close with
shrinkage to base rate. Outlook keys are as_of, price, score, btc_up and h keyed by
1, 7, 30 and 365 days. Each has p, base and n. Shorter horizons may have lo90,
lo50, mid, hi50 and hi90. engine/cryptoreport.py horizon_view requires positive
walk-forward skill, adequate history and at least a three percentage point gap
from base for an up/down lean. Annual never earns one. Overlapping windows are
dependent. data/crypto/outlook_log.jsonl stores d,c,t,x,h for prospective grading.
Outlooks and reports are member data and excluded. Public market tiles do not
establish a forecast, a validated edge or a trading recommendation.

## Feature catalogue for video planning

Regenerate with `python3 tools/capture_map.py > docs/capture-map.json`. Check the diff and
run the tests above. The JSON names the actual web view IDs. Each Features row pairs a
display label with its data-ftview target or null when it has no direct destination.
Do not fabricate a route from a title. Many rows share a destination. Navigation IDs
and sport switches are separate namespaces. Marketing labels do not prove access.

The web #features page (web/js/more.js FEATURES) supplied 94 rows in ten groups at
4dff2cbf. Its 62 buttons and 32 text rows matched the phone render in order. Store
app exclusions are listed separately. The welcome screen links here from account.js.
WF_FEATURES and PLAN_FEATURES are curated subsets. docs/INVENTORY.md is the older
redesign preservation baseline of 24 views, not the full 54 current shell sections.
Preview and sample HTML pages are not current events.

Only verified_local_fixture_crops keys are capture jobs. No full view is cleared by
its presence on the list. The audit score and crypto prices in illustrative images
are synthetic. Keep the visible strip and never use them as evidence of game results
or market moves. The capture tool requests a local symbol font for crypto arrows.
Verify those pixels on every rendering host. No automatic publication is authorized.
