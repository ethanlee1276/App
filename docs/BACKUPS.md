# Backups — getting a copy off the box

These cannot be rebuilt if the droplet dies:

| | |
|---|---|
| `data/accounts.db` | other people's accounts, and who has paid |
| `data/ledger.db` | the bet journal and the public record — the evidence the whole positioning rests on |
| `data/zeno.db` | the owner's own tickets |
| `data/witness.db` | the outside proof that each pick was written down before its game |
| four tables of `data/history.db` | every sportsbook price we stored, when each injury was first seen, how honest the odds were run by run, and the crews |
| `data/crowd.db`, `memeledger.db`, `kalshi_trades.db`, `analytics.db` | smaller records nothing else keeps |
| `data/shadow.db` | the tests that run beside the site before a switch is turned on |
| `data/models/` | every fit the numbers rest on. They are made on the box now, over weeks of nights |
| `data/push/`, `data/unsub.key` | the key every phone's alerts are tied to, and the one behind the unsubscribe link in every email already sent |
| `data/built/report_archive/` | the finished reports, kept for good |
| `data/ufc_dossiers.json` | the fighters' notes, part of them typed by hand |

Everything else is made again by the site. The keys in `/etc/qellys/env` are in
no backup: see "What is not backed up".

`./deploy/backup.sh` copies them nightly. It keeps 14 of the first four and
3 of the rest, on the same disk as the databases, and sends the folder to the
offsite copy once one is set (below). The disk alone survives a mistake and
not a dead server, and the dead server is what you are buying insurance
against.

`history.db` is copied whole while the disk has room for it. It outgrew that
in December 2026 (11.8 GB, with 9.4 GB free), so on those nights only the four
tables that cannot be fetched again are packed, as
`history-keep-….jsonl.gz` (`deploy/historykeep.py`).

---

## Pick a destination

`QB_BACKUP_REMOTE` takes three shapes. The script tells them apart by
whether there is an `@` in it.

| Shape | Tool | When |
|---|---|---|
| `b2:qellys-backups/db` | rclone | **object storage — recommended** |
| `root@other-box:/srv/backups` | rsync over ssh | you own a second machine |
| `/mnt/volume/backups` | rsync | an attached volume on this droplet |

**Use object storage, and not on DigitalOcean.** The whole point is
surviving the loss of the box, and "the box" includes losing access to
the account the box is in. A DigitalOcean Space is one billing problem
away from being as gone as the droplet.

**Backblaze B2 is free at this size.** The two databases compress to a
couple of megabytes; B2's free tier is 10 GB. It is a different company,
a different login and a different bill, which is the property you want.

---

## Backblaze B2, start to finish

### 1. Make the bucket

🌐 **Browser:**

1. Sign up at **backblaze.com** → B2 Cloud Storage
2. **Buckets** → **Create a Bucket**
   - name: `qellys-backups` (must be globally unique — add digits if taken)
   - files: **Private**
   - encryption: **Enable** (server-side, free)
   - object lock: off
3. **App Keys** → **Add a New Application Key**
   - name: `qellys-droplet`
   - allow access to: **just `qellys-backups`**, not all buckets
   - access: **Read and Write**
4. Copy the **keyID** and the **applicationKey**. **The key is shown
   once.** If you lose it, delete the key and make another.

Restricting the key to one bucket matters: this key lives on a web
server, and a key that can only write one backup bucket is a much smaller
problem if that server is ever compromised.

### 2. Install rclone

🖥️ **Droplet:**

```bash
apt update && apt install -y rclone
```

### 3. Configure it

🖥️ **Droplet** — paste this **exactly as it is**. There is nothing to
substitute; it asks you for the two values.

```bash
read -p "keyID: " KID; read -rsp "applicationKey: " KEY; echo; \
  rclone config update b2 account "$KID" key "$KEY" 2>/dev/null || \
  rclone config create b2 b2 account "$KID" key "$KEY"
```

The applicationKey is not echoed as you paste it. That is deliberate — it
keeps the key out of `~/.bash_history`.

> **Why it is written this way.** The obvious version of this line has
> `YOUR_KEY_ID` and `YOUR_APP_KEY` in it, and a command with placeholders
> in it gets pasted with the placeholders still in it — which writes a
> config full of the words `YOUR_KEY_ID` and fails later with
> `401 bad_auth_token`, an error that says nothing about the cause. It
> has happened here twice. Commands on this page ask rather than tell.

Check it can see the bucket:

```bash
rclone lsd b2:
```

You should see `qellys-backups`. If you get `401 bad_auth_token`, the
values did not land — run the block above again.

### 4. Point the backup at it

🖥️ **Droplet:**

```bash
cd /srv/qellys
sudo ./deploy/setenv.sh QB_BACKUP_REMOTE b2:qellys-backups/db
```

### 5. Prove it works

**This is the step that separates "configured" from "working".**

```bash
QB_BACKUP_REMOTE=b2:qellys-backups/db ./deploy/backup.sh --test-remote
```

It writes a file, reads it back, compares it and deletes it. You want:

```
  ok — wrote a file, read it back, and it matched.
```

Then run a real backup and confirm it lands:

```bash
QB_BACKUP_REMOTE=b2:qellys-backups/db ./deploy/backup.sh
rclone ls b2:qellys-backups/db
```

### 6. Make it nightly

🖥️ **Droplet:**

```bash
crontab -e
```

Add:

```
0 4 * * *  cd /srv/qellys && QB_BACKUP_REMOTE=b2:qellys-backups/db ./deploy/backup.sh >> /var/log/qellys-backup.log 2>&1
```

Cron does not read `/etc/qellys/env`, which is why the variable is on the
line.

---

## Checking on it

🖥️ **Droplet:**

```bash
cd /srv/qellys && ./deploy/backup.sh --check
```

It restores the newest copy of each database into a scratch file, asks
SQLite whether it is intact, reports how old it is, and looks at the
offsite copy. It **fails** if there is no offsite destination at all, if
a backup is corrupt, if the newest one is more than 48 hours old, or if
the newest copy of the odds history is more than eight days old —
which is how you find out the nightly job stopped.

A backup nobody has restored is a hope. This restores one every time.

---

## Restoring, when it comes to that

```bash
cd /srv/qellys
sudo systemctl stop qellys

# from the offsite copy
rclone copy b2:qellys-backups/db/accounts-20260821T040000Z.db.gz /tmp/
rm -f data/accounts.db-wal data/accounts.db-shm     # the old file's own notes
gunzip -c /tmp/accounts-20260821T040000Z.db.gz > data/accounts.db

sudo systemctl start qellys
```

Same for the others. The packed odds history goes back into a new or an
existing `history.db`, adding only the rows it lacks:

```bash
python3 deploy/historykeep.py restore /tmp/history-keep-20261229T040000Z.jsonl.gz data/history.db
```

Stop the service first — restoring under a running
writer gets you a file neither version agrees with.

## A whole new box

The box is gone and only the offsite copy is left. In order:

1. Set the new box up as `deploy/README.md` says, down to the service, and put
   your keys back in `/etc/qellys/env` from your own copy of them.
2. Install rclone and give it the bucket's key (steps 2 and 3 of "Backblaze B2"
   above).
3. Put the data back. The newest night wins. A test runs these lines as they
   stand on a made-up data folder (`tests/test_a_lost_box_comes_back_from_its_backup.py`):

```bash
cd /srv/qellys
sudo systemctl stop qellys
R=$(mktemp -d)                                    # the last two nights: a few GB, most of it the odds history
rclone copy --max-age 48h b2:qellys-backups/db "$R"
for f in "$R"/*.db.gz; do n=$(basename "$f"); n=${n%-20*}; rm -f data/$n.db-wal data/$n.db-shm; gunzip -c "$f" > data/$n.db; done
for f in "$R"/*.tar.gz; do tar -xzf "$f"; done
for f in "$R"/history-keep-*.jsonl.gz; do if [ -e "$f" ]; then python3 deploy/historykeep.py restore "$f" data/history.db; fi; done
rm -rf "$R"
sudo chown -R qellys:qellys data
sudo systemctl start qellys
```

4. `python3 launch.py --check` says what is there. Everyone's account, the
   record, the fits and the phones' alerts are as they were at 4am. If the odds
   history came back packed, the games and player logs around it are read again
   with `ingest.py` ("Seeding a new box" in `deploy/README.md`), which takes
   hours; until then the boards say less.
5. Point the domain at the new address, run `./deploy/backup.sh` once, and make
   it nightly again (step 6 above).

---

## What is not backed up, and why

* **The rest of `data/history.db`** when the disk cannot hold a whole
  copy: games and player logs, which `ingest.py` reads again.
* **`/etc/qellys/env`** — the keys themselves (payments, email, odds,
  alerts). A backup that held them would hand them to whoever reads it. Keep a
  copy of that file in your password manager: without it the box comes back
  and can take no payment and send no email.
* **`web/data/*.json`** — rebuilds from the pipeline on the next run.
* **Stripe** — holds its own records. If the box is lost, subscriptions
  keep billing and keep their history; what is lost on our side is the
  mapping from a Stripe customer to an account, which is in
  `accounts.db`. That is one of the two reasons it is on this list.

---

## The one thing this does not solve

An encrypted-at-rest copy in someone else's bucket is still a copy of
your users' email addresses. Passwords are scrypt hashes and card details
were never here, so the exposure is bounded — but if you want it sealed,
`rclone` has a `crypt` remote that encrypts client-side before upload.

It is deliberately not set up here, because a client-side key is one more
thing that can be lost, and a backup you cannot decrypt is worse than one
you never made. Do it when there is somewhere safe for the key to live.
