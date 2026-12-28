# Accounts, passwords, and money

Ethan, 2026-08-15:

> *"I need you to go into our docs and shit where it say we will never
> store passwords and we will never take money because that is not true.
> we will be storing user information and passwords and logins and we
> will be accepting money for people to use the website once it is
> complete. we need to make a feature where you can make an account on
> our website with email and password so we can store peoples bets and
> fantasy leauges and search history or anything like that."*

This page is the corrected record. Where an older doc said the site would
never take a login or never take money, that is superseded here.

---

## What changed, and what did not

The repo had two separate rules that kept getting quoted as one sentence.
They came apart on 2026-08-15.

| | Before | Now |
|---|---|---|
| Our own login | name + optional numeric PIN, no email | **email + password** |
| Somebody else's login (DraftKings, ESPN) | never asked for | **still never asked for** |
| Charging for the site | "never holds money" | **will charge for access** |
| Taking wagers | never | **still never** |

**The rule that survived is the narrower one, and it is the one worth
keeping.** We can scope, rotate, expire and delete a Qellys password. We
can do none of those to your DraftKings password, and an ESPN session
cookie grants full account access with no way to limit it. That asymmetry
is the whole argument, and it is unaffected by us having accounts of our
own. Yahoo works because OAuth2 gives a revocable, scoped token instead
of a password — see `docs/FANTASY_PLATFORMS.md`.

The money rule came apart the same way. Charging a subscription is
ordinary software business. Accepting a **wager** is a licensed activity
in most US states. The old docs banned both under one heading, which is
how a business decision ended up looking like it had been settled by a
design review. Subscription billing is planned; the bet slip, the
deposit and the balance chip are still out.

---

## "Storing passwords" — what is actually on disk

What goes in `data/accounts.db` is a **scrypt verifier**, not a password.

```
scrypt$16384$8$1$<16-byte salt, hex>$<32-byte hash, hex>
```

It is a one-way function of the password. Nobody holding that file — not
me, not Ethan, not whoever ends up with a copy — can read a password out
of it. That is not a hedge on the instruction; it is what storing a
password correctly means, and every service you have an account with does
it this way. A service that could show you your own password would be
telling you it had failed to.

The visible consequence: **this app can never email anyone their password
back.** It can only let them set a new one. If that ever needs to change,
the thing to add is a reset flow, not plaintext storage.

Four decisions worth arguing with later:

* **scrypt, not PBKDF2.** The old PIN store used PBKDF2-SHA256 at 60k
  iterations — fine against a CPU, weak against a GPU farm. scrypt is
  memory-hard: 16MB per guess is nothing once and ruinous a billion
  times. The parameters live inside the stored string, so they can be
  raised later without invalidating anyone's existing password.
* **Session tokens are hashed at rest too.** This is the one people skip.
  A token stored in the clear is a live session for anyone who reads the
  database. We store its sha256 and compare in constant time.
* **A failed login costs the same time whether or not the email exists.**
  Otherwise the response clock is an account-enumeration oracle. A
  missing user is checked against a dummy verifier so the work matches.
  Measured: 0.042s either way.
* **Length beats character classes.** Ten characters minimum, plus a
  check against the obvious ones. Demanding a symbol and a digit produces
  `Password1!` on a sticky note, which is worse by every measure anyone
  has managed to take.

---

## What an account holds

Four sections, synced across every device you sign in on:

| Section | What it is |
|---|---|
| `mybets` | your own bet log, merged by signature so a device race can never lose one |
| `fantasy` | league links, draft id, pasted rankings |
| `bankroll` | bankroll and unit size |
| `search` | recent player searches — new with accounts |

The merge is **shared with the old PIN store** rather than reimplemented:
union by bet signature, tombstones for deletions, and a graded bet is
never un-settled by a stale pending copy from another device. Two
implementations of "never lose a logged bet" is one too many.

Search history is the one section that records what somebody was
*thinking* rather than what they did, so it says on the page that it is
kept, and it has its own Clear button.

## Giving it back

* **Download my data** — `GET /api/account/export`, everything we hold,
  as JSON. Deliberately excludes the verifier and session tokens: an
  export is a file people mail around, and it should not carry the two
  secrets that would let somebody else be them.
* **Delete my account** — removes the account, every section, every
  session **and the billing row**, in one transaction. Requires the
  password again, because it cannot be undone.
* **Change password** — signs out every other device. A password change
  is usually an answer to "somebody else may have this", and leaving
  those sessions alive answers it with nothing.

Two details on deletion that are easy to get wrong:

**Every table is named in the DELETE**, even though `subscriptions`,
`sessions` and `user_data` all carry `ON DELETE CASCADE`. The cascade
works — but only on a connection that ran `PRAGMA foreign_keys=ON`, which
is per-connection and **off by default in SQLite**. `connect()` sets it,
so today the two agree; the day a maintenance script opens the file
without it, the difference is a `subscriptions` row outliving its account,
and that row holds a Stripe `customer_id` — a pointer to a real person's
name and card sitting in our database after they asked to be forgotten.
A promise that depends on a pragma being set is not a promise.

**Backups outlive deletion, and the privacy page says so.** `accounts.db`
is in the weekly backup (it has to be — one failed disk otherwise erases
the records of every user who did *not* ask to be deleted), and six weekly
archives are kept, so a deleted account can persist in an offline zip for
about six weeks. Those archives are never read to serve the site and age
out on their own. The honest phrasing, which is what `web/privacy.html`
uses: *from the site, yes; from the last few backups, not yet.* A test
pins the six-week figure to `BACKUP_KEEP × BACKUP_EVERY_DAYS`, so
changing the retention fails the suite instead of silently making the
published policy false.

---

## The endpoints

| Method | Path | |
|---|---|---|
| POST | `/api/account/signup` | `{email, password}` → session cookie |
| POST | `/api/account/login` | same |
| POST | `/api/account/logout` | ends the session server-side |
| GET | `/api/account/me` | `{signed_in, email}` |
| GET | `/api/account/data` | stored sections |
| POST | `/api/account/data` | `{sections}` → merged sections |
| POST | `/api/account/password` | `{old, new}` |
| POST | `/api/account/forgot` | `{email}` → the same answer for every address |
| POST | `/api/account/reset` | `{token, password}` → session cookie |
| POST | `/api/account/delete` | `{password}` |
| GET | `/api/account/export` | everything, as JSON |

### A forgotten password (2026-10-11)

The verifier is one-way, so nothing can be sent back; "Forgot password?"
replaces the password. `forgot` mints a one-hour, one-use token
(`engine/accounts.start_reset`), stores **only its sha256** in
`password_resets`, and emails `QB_SITE_URL/#reset/<token>`. The link is
built from the site's own address, never from the request's `Host`
header (a forged one would mail the token to the attacker's domain), and
the token rides in the fragment, which no browser sends to any server.
The page takes it out of the address bar as soon as it reads it.

`forgot` answers every address the same way, at the same speed: the
lookup and the send run on a background thread after the reply. At most
three links an hour go to one address. `reset` checks the token, applies
the usual password rules (a weak password does not spend the link), then
in one transaction writes the new verifier, ends every session, deletes
every other link for the account, and signs this browser in. Changing the
password or deleting the account also deletes outstanding links.

The relay is Resend over HTTPS (DigitalOcean blocks the SMTP ports), from
noreply@qellysbook.com with replies to qellysbook@gmail.com, or the site's
Gmail if SMTP is ever unblocked (docs/EMAIL.md, runbook step 26); at most
90 reset emails go out a day.
With no mail relay configured, `forgot` sends nothing and says so, and the
page tells the reader to write to qellysbook@gmail.com from the address on
the account. The owner then runs
`python3 -m engine.accounts reset-link <email>` and emails that link to
the account's own address.

Sign-up asks for the password twice, and the page checks the two boxes
match before anything is sent.

The session cookie is `HttpOnly` (page scripts cannot read it, so an
injected script cannot steal it either), `SameSite=Lax` (another site
cannot ride it) and `Secure` **when the request arrived over HTTPS**.
That last one is conditional on purpose: setting it unconditionally would
make sign-in silently impossible over a plain-HTTP LAN address, and never
setting it would let the cookie ride a plaintext request when there *is*
a TLS front.

Wrong passwords are throttled: 8 failures per address buys a 15-minute
lockout, held in memory. It is there to slow a live guesser, and a
restart clearing it is not the threat being defended against.

---

## Before real users: two things that are not optional

**1. TLS — now enforced rather than only documented.** `server.py` is a
stdlib `http.server` speaking plain HTTP. Over a LAN that was fine for a
PIN; it is **not** fine for real passwords, because scrypt does nothing
about this. Hashing protects the password *at rest*. A password typed
into a plain-HTTP page has already crossed the network readable before it
reaches the hash, and anyone on that Wi-Fi has it — for this site and for
wherever else it was reused.

So the server refuses it. `signup`, `login`, `password` and `delete` are
rejected when the connection is cleartext **and** the browser is on
another machine:

| | |
|---|---|
| loopback over HTTP | **allowed** — nothing crosses a network |
| **over a Tailscale tailnet** | **allowed** — see below |
| another machine, no TLS | **refused**, with the fix named |
| `X-Forwarded-Proto: https` | **allowed** |

**`http://` over a tailnet is not cleartext.** Tailscale is WireGuard:
packets are encrypted device-to-device before they touch any network, so
the scheme in the address bar describes the last inch rather than the
wire. Ethan reaches the site at `http://100.87.149.86:8000` from their
phone, and refusing that would be refusing a genuinely private link —
worse than useless in practice, because the way round it is
`QB_ALLOW_INSECURE_LOGIN=1`, which switches the check off *everywhere*
including the coffee shop.

The check requires **both ends** to be in Tailscale's range
(`100.64.0.0/10`, or `fd7a:115c:a1e0::/48` for IPv6). That range is RFC
6598 shared space — Tailscale uses it and so do some ISPs for
carrier-grade NAT — so a client address alone proves nothing; requiring
our own socket for the connection to be a tailnet address too means the
packet arrived on the tailnet interface, which a CGNAT'd public path does
not do. The limit, stated rather than hidden: a network that really did
put both machines inside `100.64.0.0/10` would read as a tailnet here.
That is narrow — home LANs are `192.168`/`10.x` and CGNAT sits upstream
of the router — and a far smaller hole than the blanket override.

The session cookie still does **not** get the `Secure` flag over a
tailnet, and that is correct: browsers reject `Secure` cookies on
`http://`, so setting it would silently break sign-in. `Secure` follows
TLS, which is a different question from whether the link is private.

Reads and syncs are *not* blocked — that would break a phone on the LAN
for no gain, and a session cookie is a smaller and shorter-lived exposure
than a reused password.

The fix is `tailscale serve --bg 8000`, which prints an HTTPS URL that
works from anywhere; any reverse proxy also does. The cookie code notices
on its own and adds `Secure` once that is true.

`QB_ALLOW_INSECURE_LOGIN=1` overrides the refusal for someone who has
read this and decided the network is theirs. An environment variable
rather than a settings toggle, so it takes a decision rather than a
mis-tap — and note that **it removes the refusal, not the risk**: the
page still says the connection is not private, because it still is not.
`/api/account/me` reports `insecure` (a fact about the wire) separately
from `allowed` (our policy), so the page can never claim a private
connection because somebody set a variable.

**2. Payments go through a processor.** When subscription billing lands
it should be Stripe Checkout or equivalent — card numbers never touch
this server, so we never come near PCI scope. Do not build a card form.

Two more that are cheap and worth doing when there are real users: a
password-reset flow (needs an email sender, which this app does not have
yet), and a privacy note saying plainly what is stored — bets, leagues,
searches — since "search history" is the kind of thing people reasonably
want told to them rather than discovered.

---

## The owner's hand on an account (2026-11-02)

Ethan: "I also want more access and stuff to be able to do to people's
accounts." The Owner desk's Accounts card (`js/owner.js` ACCOUNTS,
`engine/owneraccounts.py`, server `/api/owner/accounts` and
`/api/owner/account`, behind `_site_door`) finds an account by email,
username or number and acts on it:

| Action | What it does |
|---|---|
| Give free access | 1 to 366 days from now (`owner_grants`); `_entitled` and the billing status let it in, like a redeemed code |
| End free access | deletes that row |
| Sign out everywhere | `end_all_sessions` |
| Suspend | `users.suspended_at`; sessions ended, phones unlinked, `session_user` answers None, and every way in (password, reset link, passkey, texted code) answers `SUSPENDED_MSG` |
| Lift the suspension | clears it |
| Reset username | `member<number>`, display name and bio cleared |
| Give the verified badge / Take the badge off | `feed_profiles.verified`; an account with no username has nowhere to show one |
| This one is mine / Count it again | `own_accounts`: left out of every number on the desk and listed under "Yours" alone, or back with the rest |
| Delete | `delete_user`, after the account's email (or a phone account's number) is typed |

Suspend and Delete are refused while Stripe can still charge the account
(open there and not set to cancel, the member's own Delete rule), and for the
site's own account. Every action is a row in `owner_actions` (kept a year, by
account number; not deleted with the account, because a deletion is one of
the things it records), shown on the account's card and on the desk, and in
the member's Download my data while the account lives. A POST is JSON only.
Privacy Policy §2.14.

**The owner is in none of the numbers (2026-12-28).** `siteowners.own_ids` is
the one list every count on the desk leaves out: the listed owners, the
verified site account, the founder's, and whatever is marked "This one is
mine". The usage counts name nobody, so the server cannot leave the owner out
of them; instead a browser one of those accounts is signed in on keeps a time
(`qb.own`, 90 days, moved on by every signed-in visit) and sends no count
until it has passed (`js/here.js`, `js/app.js` anSend). An account marked by
hand is left out of the desk, but its browser still counts as a visit unless
an owner's account has been signed in on it too: the server does not tell the
page about the mark.

**The list says who (2026-12-28).** "It just says account number 16, 15, 14.
I want it to show the username or the email or whatever." The Accounts card
lists every account newest first (`owneraccounts.listed`): the username, the
email or phone number and the account number, the badge, the plan and when it
ends, free access, alerts, when it joined, was last here, and on how many days
(`engine/seendays.py`, from dates the site keeps already). "Last here" is the
latest of its sign-ins, check-ins, chats and `users.last_seen`, which alone
moves once in twenty hours, and "here today" is the site's own day, the same
people here, in the numbers and in "Who was here". It is searched as
the owner types, filtered (new, here today, paying, on a trial, trial ending,
payment failed, paying but not here in a week, free access, plan ended, never back,
suspended, the owner's own) and ordered. "New" is since the owner's last look,
kept in that browser. An open account has the one before and the one after a tap
away, through the list as it is filtered and ordered, names or no names.
"Download the numbers" has the same list as a spreadsheet, where nothing a
member typed can run as a formula. **The names wait for the words:** while
`web/privacy.html` §2.14 says "by its number alone", `names_ready()` is False
and the server sends numbers only, so the list and the policy change together
whichever is deployed first.

**Several at once (2026-12-28).** "I also want to be able to select one or
more accounts from the account list." A tick on each row, "Select all" of what
is shown, and a bar at the foot of the screen: promote (free access or the
badge), end free access, take the badge off, sign out, suspend, lift, leave out
of the counts, copy their emails, delete. `act` takes a list of numbers and
hands it to `act_many`: 1 to 200 (the page sends a hundred at a time, inside
the 2,000 bytes the door reads), by the same rules as one, with an answer for
each. What holds it back, in the server and not only on the page:

- the owner's own accounts (`own_ids`, marked ones too) are refused everything;
- an account Stripe can still charge is neither suspended nor deleted;
- deleting takes the words "delete N", N the number of accounts in the request;
- one that fails is rolled back and said, and the rest are still done.

The page names every account an action will touch, and every one it will leave
with why, before the button that does it. While the list is by number alone it
has no ticks of its own: an account is chosen where it says who it is, on its
own page or among the ones a search found, and the arrows lead from one to the
next. An open account never shows the bar, so no button there is about others. Making somebody another owner is not
one of the actions: `python3 -m engine.siteowners add their@email` on the box.
The page says so in words and never prints the command, because its files are
served to everybody (tests/test_no_operator_copy.py).

**Who was here, day by day (2026-12-28).** "I want a list of the account names
that logged on each day." The desk's second card is fourteen days, each with
how many members were on the site; tap one for the names, the first and the
last time (`engine/seendays.py`). A tab already says once a minute that it is
open (Who's on now); that a member was here is noted in memory and written
down by the minute's pass (`pushmine.run_once`), never which page:

| | |
|---|---|
| `seen_days` | a day, a member, the first and the last time; 90 days; deleted with the account, in Download my data and "What we keep" |
| `seen_counts` | a day and how many members in all; names nobody; never goes down |

The policy's §13 promises members an email before a change like this one, so:

- nothing is written until `web/privacy.html` names `seen_days`
  (`policy_ready`, read every minute: no switch and no restart);
- by name only an account made from the midnight after that day
  (`words_since`), one emailed about it a week ago or more, or a phone sign-in
  a week after it was posted; everybody else is in the day's number;
- a member who turns off "Show me in Who's on now" is a number too: off the
  card at once, their days deleted within the hour;
- the owner's own accounts are in neither table, and are not emailed.

**The email** (`policynotice.SEENDAYS`) is never sent by itself. The card shows
it word for word and has the button: two taps start it (`tell_seen_days` in the
desk's prefs), one stops it. It goes out like the others, 60 a day between 10 AM
and 8 PM Eastern, and never while the policy does not say what it says. The days
before the record are counts from what is kept anyway, marked as such.

**The top of the desk (2026-12-28).** "Who needs you today" is a line each,
only when somebody is in it, for a payment that failed, a trial in its last
three days, reports nobody has answered and accounts made since the owner's
last look; a tap shows exactly those people in the list. Above it, every card
on the desk by name, to jump to: the row is read off the cards, so a new card
is in it by itself.

## Where the code is

| | |
|---|---|
| `engine/accounts.py` | verifier, sessions, storage, export/delete |
| `server.py` | `_account_get` / `_account_post`, cookie handling, the shared merge |
| `web/js/app.js` | the card, sign-in/out, sync, search capture |
| `tests/test_useraccounts.py` | the security properties, pinned |
| `tests/test_accounts.py` | the older PIN store, still live |

The old name+PIN profiles under `data/profiles/` **keep working**. Nobody's
existing book disappears the day they make an account; the device shows
both cards until it has been moved over.
