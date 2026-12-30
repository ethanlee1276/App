/* THE OWNER'S DESK — the business at a glance, for the site's own account
   (engine/ownerdesk). Ethan, 2026-11-02: "deep dive and add more features
   and tools the Qellys book owners account should have".

   What an owner checks first, on one page a phone can open: who is on right
   now, accounts (new, coming back), money (paying, trials, cancelling, the
   month's recurring revenue), today's picks by book and the record, the
   box's health (crashes, stale boards, the last update, the settle pass,
   odds credits, disk), the room (posts, chat, reports), the switches, and
   the two tools that change something for everybody: a notice across the
   top of every page (engine/sitenotice), and the reports queue — the feed's
   and the game chat's in one list, each with Hide / Keep it up / Restore.
   What needs the owner (a stale board on a game day, grading stopped, the
   disk filling…) heads the page, and engine/owneralerts pushes the same
   list to this account's phones.

   Who's on now is the desk's first card, under what needs the owner
   (Ethan, the same day: "The Who's on and owners page should be one page").
   It had its own page (js/whoson.js, 2026-11-01) and keeps its own, faster
   clock here — WHO'S ON NOW, below.

   Loaded the first time it opens (app.js roomCall). The server answers
   /api/owner/desk and /api/owner/whoson for the site's own account alone
   and, to anybody else, as if they did not exist. Who's on now names the
   members the Privacy Policy's notice has reached who left "Show me in Who's
   on now" on; the Accounts card says who each account is (28 December 2026,
   once the policy's §2.14 does); everything else on the page is a count or
   the business's own number. The desk is redrawn every OD_EVERY_MS while open.

   THE OWNER IS IN NONE OF IT (28 December 2026: "I don't want the logons and
   all that to be tracking me"): their own accounts are left out of every
   number (engine/siteowners own_ids) and listed under Yours alone, and the
   browsers they are signed in on send no count (js/here.js). An account's
   card marks another one as theirs, a test account say. */

const OD_EVERY_MS = 60000;
let _odTimer = null;
let _odBusy = false;
let _odLast = null;
const OD_HOURS = [[1, "1 hour"], [3, "3 hours"], [6, "6 hours"], [12, "12 hours"], [24, "1 day"], [48, "2 days"],
                  [72, "3 days"], [168, "1 week"]];
const OD_LEAGUES = { nfl: "NFL", cfb: "College", nba: "NBA", nhl: "NHL", mlb: "MLB", wnba: "WNBA", ufc: "UFC",
                     cbb: "NCAAB" };

const odN = (v) => (v == null || v === "" ? "—" : Number(v).toLocaleString());
const odMoney = (v) => (v == null ? "—" : `$${Math.round(Number(v)).toLocaleString()}`);
const odPct = (a, b) => (b ? `${Math.round((100 * a) / b)}%` : "—");
const odUnits = (u) => (u == null ? "—" : `${u > 0 ? "+" : u < 0 ? "−" : ""}${Math.abs(Number(u)).toFixed(2)}u`);
function odAgo(s) {
  if (s == null) return "—";
  s = Math.max(0, Math.round(s));
  return s < 90 ? `${s} s ago` : s < 5400 ? `${Math.round(s / 60)} min ago` : `${Math.round(s / 3600)} h ago`;
}
const odTile = (v, k, tone) => `<div class="od-tile${tone ? ` ${tone}` : ""}"><b>${v}</b><span>${k}</span></div>`;
const odRow = (k, v, tone) => `<li><span>${k}</span><b${tone ? ` class="${tone}"` : ""}>${v}</b></li>`;
const odCard = (title, body, more) => `<section class="od-card"><h2 class="od-h">${title}${more || ""}</h2>${body}</section>`;
const odErr = (sec) => (sec && sec.pending ? `<p class="od-note">Adding this up…</p>` : sec && sec.error ? `<p class="od-note">Could not read this part: ${escapeHtml(sec.error)}</p>` : "");

/* Signups a day for two weeks, as bars: today's on the right. */
function odBars(days) {
  const top = Math.max(1, ...days.map((d) => d.n || 0));
  return `<div class="od-bars" role="img" aria-label="${escapeAttr(`New accounts a day, last ${days.length} days: ${days.map((d) => d.n).join(", ")}`)}">${
    days.map((d) => `<i style="height:${Math.max(4, Math.round((100 * (d.n || 0)) / top))}%" title="${escapeAttr(`${d.day}: ${d.n}`)}"></i>`).join("")}</div>`;
}

function odNowHTML(now) {
  if (!now || now.error) return odErr(now);
  return `<div class="od-tiles">${odTile(odN(now.members), "Members on")}${odTile(odN(now.visitors), "Visitors")}${
    odTile(odN(now.pages), "Pages open")}</div>`;
}

/* WHO'S ON NOW (engine/whoson): everybody on the site this minute and the
   page each has open, named where a member may be (engine/whoson.nameable:
   the Privacy Policy's notice has reached them and they left "Show me in
   Who's on now" on) and a number on their page where not. Its own clock,
   WO_EVERY_MS, against the desk's minute: only this card is redrawn, so a
   notice being written or the hidden reports left open are never touched.
   Until its first answer the card shows the desk's own counts; an old
   #whoson link opens this page (app.js ownerRoute). */
const WO_EVERY_MS = 10000;
let _woTimer = null;
let _woBusy = false;
let _woLast = null;                 // the last answer, kept across the desk's redraws
let _woRefused = false;

/* Our own pages by their view names. The menu's own words where it has a
   button for the page, these where it does not or says it differently. */
const WO_PAGES = {
  recommended: "Home", likely: "Most Likely", longshots: "Long Shots", live: "Live", pbp: "Game",
  game: "Game bet", prop: "Prop", record: "Record", mybets: "My Bets", account: "Account",
  props: "Over / Under", edge: "Edge", parlays: "Parlays", potd: "Pick of the Day", ask: "Ask",
  feed: "Social", messages: "Messages", alerts: "Alerts", fantasy: "Fantasy", owner: "Owner desk",
  whoson: "Owner desk",             // a tab opened before the two were one page
};
const WO_LEAGUES = { nfl: "NFL", cfb: "College football", nba: "NBA", wnba: "WNBA", nhl: "NHL", mlb: "MLB",
  ufc: "UFC", polymarket: "Polymarket", fantasy: "Fantasy", cbb: "College basketball" };

function woPage(view) {
  if (WO_PAGES[view]) return WO_PAGES[view];
  const b = document.querySelector(`#sidebar button[data-view="${CSS.escape(view)}"]`);
  const t = b && (b.querySelector(".sb-label") || b).textContent.replace(/\s+/g, " ").trim();
  return t || (view.charAt(0).toUpperCase() + view.slice(1));
}

/* Where somebody is, in words: "KC @ DEN · live", "Most Likely · NFL". */
function woWhere(x) {
  const g = x.game;
  if (g && g.away && g.home) {
    const st = g.state === "live" ? "live" : g.state === "final" ? "final" : g.state === "pre" ? "before the game" : "";
    return `${escapeHtml(g.away)} @ ${escapeHtml(g.home)}${st ? ` <span class="od-mute">· ${st}</span>` : ""}`;
  }
  const lg = WO_LEAGUES[String(x.detail || "").split("_")[0]];
  return `${escapeHtml(woPage(x.view))}${lg ? ` <span class="od-mute">· ${escapeHtml(lg)}</span>` : ""}`;
}

function woAgo(s) {
  s = Math.max(0, Math.round(Number(s) || 0));
  if (s < 60) return `${s} s`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m} min`;
  return `${Math.floor(m / 60)} h ${m % 60} min`;
}

function woInitials(p) {
  const src = String(p.name || p.handle || "?").replace(/[^A-Za-z0-9 ]/g, " ").trim();
  return (src.split(/\s+/).slice(0, 2).map((w) => w[0]).join("") || "?").toUpperCase();
}

function woMemberHTML(m) {
  const c = Math.abs(Number(m.color) || 0) % 8;
  return `<li class="wo-row">
    <span class="wo-av wo-c${c}" aria-hidden="true">${escapeHtml(woInitials(m))}</span>
    <div class="wo-who">
      <div class="wo-name">${m.name ? `${escapeHtml(m.name)} ` : ""}<span class="wo-handle">${m.handle
        ? `@${escapeHtml(m.handle)}` : "no username yet"}</span></div>
      <div class="wo-where">${woWhere(m)}</div>
      <div class="wo-time">On this page ${woAgo(m.on_page_s)} · on the site ${woAgo(m.on_site_s)}${m.tabs > 1 ? ` · ${m.tabs} tabs` : ""}</div>
    </div>
    <span class="wo-seen" title="Last heard from">${woAgo(m.seen_s)} ago</span>
  </li>`;
}

function woPageHTML(p) {
  return `<tr><th scope="row">${woWhere(p)}</th><td>${p.members}</td><td>${p.visitors}</td></tr>`;
}

/* The card's inside from an answer: the counts, by name, every page open. */
function woHTML(d) {
  const at = typeof tzTime === "function" && d.at
    ? tzTime(d.at * 1000, { hour: "numeric", minute: "2-digit", second: "2-digit" }) : "";
  const named = (d.members || []).map(woMemberHTML).join("");
  const unnamed = d.unnamed_members
    ? `<p class="od-note">${d.unnamed_members} more member${d.unnamed_members === 1 ? "" : "s"} on, not shown by name:
        the Privacy Policy’s notice has not reached them yet, or they turned off “Show me in Who’s on now”.</p>` : "";
  const pages = (d.pages || []).map(woPageHTML).join("");
  return `<h2 class="od-h">Who’s on now${at ? ` <span class="od-mute wo-at">${escapeHtml(at)}</span>` : ""}</h2>
    <div class="od-tiles">${odTile(odN(d.members_total), "Members on")}${odTile(odN(d.visitors), "Visitors")}${
      odTile(odN((d.pages || []).length), "Pages open")}</div>
    <h3 class="wo-h">By name</h3>
    ${named ? `<ul class="wo-list">${named}</ul>` : `<p class="od-note">Nobody to show by name right now.</p>`}
    ${unnamed}
    <h3 class="wo-h">Every page open</h3>
    ${pages ? `<div class="tbl-scroll"><table class="od-tbl wo-tbl"><thead><tr><th scope="col">Page</th><th scope="col">Members</th>
      <th scope="col">Visitors</th></tr></thead><tbody>${pages}</tbody></table></div>`
      : `<p class="od-note">Nobody has a page open right now.</p>`}
    <p class="od-note">A tab counts while it has said where it is in the last ${Math.round((d.window_s || 150) / 60 * 10) / 10} minutes.
      The page is held in the server’s memory, never written down.</p>`;
}

/* The card's inside as it stands: the last answer, else the desk's counts. */
function odWhoInner(now) {
  if (_woLast) return woHTML(_woLast);
  return `<h2 class="od-h">Who’s on now</h2>${odNowHTML(now)}<p class="od-note">${_woRefused
    ? "The names and pages are only for the site’s own account."
    : "Asking who is on, and where…"}</p>`;
}

async function woFill() {
  if (_woBusy) return;
  _woBusy = true;
  try {
    const r = await fetch("/api/owner/whoson", { credentials: "same-origin", cache: "no-store" });
    if (r.status === 404 || r.status === 403 || r.status === 401) {
      _woLast = null;
      _woRefused = true;
    } else if (r.ok) {
      _woLast = await r.json();
      _woRefused = false;
    }
    const card = document.getElementById("od-who");
    if (card) card.innerHTML = odWhoInner(_odLast && _odLast.now);
  } catch (e) {
    /* The last answer stays up; the next tick asks again. */
  } finally {
    _woBusy = false;
  }
}

function woTick() {
  clearTimeout(_woTimer);
  _woTimer = setTimeout(() => {
    if (typeof state !== "undefined" && state.view !== "owner") return;
    if (document.visibilityState !== "hidden") woFill();
    woTick();
  }, WO_EVERY_MS);
}

/* WHO WAS HERE (engine/seendays). The owner, 28 December 2026: "I want a list
   of the account names that logged on each day". Fourteen days, today's the
   last, each with how many members were on the site; tap one for the names,
   the first and the last time. The owner's own accounts are in none of it.

   A member is named only once they were told (the Privacy Policy's §13): an
   account made after the change, or one a week after the email about it. The
   card says how many are waiting for that, shows the exact email, and sends
   it when the owner says so (ownerdesk PREFS tell_seen_days); nothing goes
   out before that. The days before the record are the count alone. */
let _odDay = "";                    // the day open; today's until another is tapped
let _odTellOpen = false;
let _odTellArmed = false;
let _odTellTimer = null;
const odDate = (day, o) => new Date(`${day}T12:00:00`).toLocaleDateString(undefined, o);
// The site's one clock, told Eastern like the day itself, wherever the desk is opened: a day's first and last time are inside it.
const odClock = (t) => tzTime(Number(t) * 1000, { hour: "numeric", minute: "2-digit", timeZone: "America/New_York" });
function odTellHTML(s) {
  const t = s.tell;
  if (!s.on) {
    return `<p class="od-note">A count alone for now: names start once the Privacy Policy says so (§2.13), for the accounts made from then on, and for
      the others a week after an email tells them.${_oa.acc && _oa.acc.list
        ? ` Today’s are in the list below, by ${_oa.acc.names ? "name" : "number"}: <button type="button" class="oa-link" data-od-today="today">Here today</button>.` : ""}</p>`;
  }
  if (!t || !(t.to_go || t.told)) return "";
  const since = odDate(t.since, { day: "numeric", month: "long", year: "numeric" });
  const n = (k) => `${odN(k)} account${k === 1 ? "" : "s"}`;
  const where = t.armed
    ? `<p class="od-note">${t.to_go ? `The email is going out: ${odN(t.told)} told, ${odN(t.to_go)} to go, at most ${odN(t.per_day)} a day between 10 AM and 8 PM Eastern.`
        : `All ${odN(t.told)} have been told.`} Each is named from a week after theirs.</p>`
    : `<p class="od-note">${n(t.to_go)} made before ${since} ${t.to_go === 1 ? "is" : "are"} counted without a name: the Privacy Policy promises
        an email before that changes.${t.told ? ` ${odN(t.told)} told so far.` : ""} Nothing is sent until you say so.</p>`;
  if (!t.to_go) return where;
  if (!t.mail && !t.armed) return `${where}<p class="od-note">The site’s own email is not set up on the box, so nothing can go yet.</p>`;
  const act = t.armed ? `<button type="button" class="btn" data-od-tell="0">Stop sending</button>`
    : `<button type="button" class="btn primary${_odTellArmed ? " oa-armed" : ""}" data-od-tell="1">${
        _odTellArmed ? `Tap again to email ${n(t.to_go)}` : `Send this email to ${n(t.to_go)}`}</button>`;
  return `${where}<details class="od-tell"${_odTellOpen ? " open" : ""}><summary>Read the email${t.armed ? "" : " first"}</summary>
    <div class="od-letter"><b>${escapeHtml(t.subject)}</b><p>${escapeHtml(t.text.trim())}</p></div>${act}</details>`;
}
function odSeenHTML(s) {
  const title = `<h2 class="od-h">Who was here</h2>`;
  const card = (body) => `<section class="od-card" id="od-seen" aria-label="Who was here">${title}${body}</section>`;
  if (!s || !s.days) return s ? card(odErr(s)) : "";
  const day = s.days.find((d) => d.day === _odDay) || s.days[s.days.length - 1];
  if (!day) return "";
  const strip = s.days.map((d) => `<button type="button" class="od-day${d === day ? " on" : ""}${d.partial ? " part" : ""}" data-od-day="${escapeAttr(d.day)}"
    aria-pressed="${d === day}" aria-label="${escapeAttr(`${odDate(d.day, { weekday: "long", day: "numeric", month: "long" })}: ${d.n} members`)}"><span>${
      odDate(d.day, { weekday: "short" })}</span><b>${odN(d.n)}</b><span>${odDate(d.day, { day: "numeric" })}</span></button>`).join("");
  const rows = day.who.map((p) => {
    const a = odClock(p.first), b = odClock(p.last);
    return `<li><button type="button" class="oa-link" data-oa-open="${Number(p.id) || 0}">${escapeHtml(p.handle ? `@${p.handle}` : p.who)}</button>${
      p.verified ? ` <span class="oa-v" aria-label="verified">✓</span>` : ""}<span class="od-when">${escapeHtml(a === b ? a : `${a} to ${b}`)}</span></li>`;
  }).join("");
  const more = day.more ? `<p class="od-note">${odN(day.more)} ${day.who.length ? "more " : ""}member${day.more === 1 ? "" : "s"} ${
    day.more === 1 ? "was" : "were"} here, counted without a name.</p>` : "";
  return card(`<div class="od-days">${strip}</div>
    <h3 class="wo-h">${odDate(day.day, { weekday: "long", day: "numeric", month: "long" })}: ${odN(day.n)} member${day.n === 1 ? "" : "s"}</h3>
    ${rows ? `<ul class="od-was">${rows}</ul>` : ""}${more || (rows ? "" : `<p class="od-note">Nobody.</p>`)}${
      day.partial ? `<p class="od-note">This day is what the site keeps anyway (joining, signing in, checking in, chatting), so it may have missed some.</p>` : ""}
    ${odTellHTML(s)}<p class="od-note">Your own accounts are in none of this. Kept ${odN(s.keep_days)} days. A member who turns off “Show me in Who’s on now”
      is a number here, never a name.</p>`);
}

/* EVERY ACCOUNT (engine/owneraccounts.listed). Ethan, 2026-11-05: "I should
   have a list of all accounts on the website in this section". And the owner,
   28 December 2026: "it just says account number 16, 15, 14. I want it to
   show the username or the email or whatever, so I can figure out exactly
   which account that is, because it's hard to have to click on every
   account". So each row says who it is first, then where its membership
   stands and when that ends, when it joined and when it was last here.

   It sits in the Accounts card near the top, under the search, which filters
   it as it is typed. The names wait for the Privacy Policy: while §2.14 still
   promises the list is by number alone, the server sends numbers (`names`
   false) and the rows say so. The owner's own accounts are under Yours and
   nowhere else. The first OD_LIST_SHOWN show; the rest fold away, and the
   fold, the filter and the order stay across the minute's redraw. */
const OD_LIST_SHOWN = 10;
let _odAllOpen = false;
const odSec = () => Date.now() / 1000;
const OD_WEEK_S = 7 * 86400;
let _odEt = null;
// The site's day (Eastern) a time falls on, as the server says it.
const odDayOf = (t) => (_odEt || (_odEt = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York", year: "numeric", month: "2-digit",
  day: "2-digit" }))).format(new Date(Number(t) * 1000));
const odPays = (a) => !!a.entitled && a.status === "active";
const odTrial = (a) => !!a.entitled && a.status === "trialing";
const odFails = (a) => a.status === "past_due" || a.status === "unpaid";
// Free by the owner's hand, a code or the comp list; an older server only says it is let in.
const odFree = (a) => !odPays(a) && !odTrial(a) && !odFails(a) && !!(a.free || a.comped || a.entitled);
// Here on the day it joined and no other, once that day is over.
const odOnce = (a) => odSec() - Number(a.joined) > 86400 && (!a.seen || a.days === 1);
// The last it was here: signing up is being here, until it comes back.
const odHere = (a) => Math.max(a.seen || 0, a.joined || 0);
/* The list's filters, by what the list already shows of each account. */
const OD_FILTERS = [["all", "All", () => true],
  ["new", "New", (a) => odIsNew(a)],
  ["today", "Here today", (a) => odDayOf(odHere(a)) === odDayOf(odSec())],
  ["paying", "Paying", odPays],
  ["trial", "On a trial", odTrial],
  ["ending", "Trial ends within 3 days", (a) => odTrial(a) && !!a.ends && a.ends - odSec() < 3 * 86400],
  ["failing", "Payment failed", odFails],
  ["quiet", "Paying but not here in a week", (a) => odPays(a) && odSec() - odHere(a) > OD_WEEK_S],
  ["free", "Free access", odFree],
  ["ended", "Plan ended", (a) => !a.entitled && !odFree(a) && ["canceled", "cancelled", "incomplete_expired"].includes(a.status)],
  ["never", "Never back", odOnce],
  ["suspended", "Suspended", (a) => !!a.suspended],
  ["mine", "Yours", (a) => !!a.own]];
let _odFilter = "all";
const OD_SORTS = [["new", "Newest first"], ["seen", "Last here"], ["name", "Name"], ["days", "Days here"], ["ends", "Trial ends"]];
let _odSort = "new";

/* SINCE YOUR LAST LOOK: an account made since then says New. This browser
   keeps when the desk was last open (`at`, moved while it is) and the look
   before that (`since`); opening it again within half an hour is the same
   look, so a reload never takes the marks off. */
const OD_LOOK_KEY = "qb.desk.look", OD_LOOK_GAP_S = 1800;
let _odSince = 0;
function odLook(opening) {
  const t = odSec();
  if (opening) {
    let was = {};
    try { was = JSON.parse(localStorage.getItem(OD_LOOK_KEY) || "{}") || {}; } catch (e) { was = {}; }
    _odSince = !was.at ? t - 86400 : t - was.at > OD_LOOK_GAP_S ? was.at : was.since || t - 86400;
  }
  try { localStorage.setItem(OD_LOOK_KEY, JSON.stringify({ at: t, since: _odSince })); } catch (e) { /* the last day's, then */ }
}
const odIsNew = (a) => !!_odSince && Number(a.joined) > _odSince;

// By the site's own days (Eastern), as the strip above has them: last night is yesterday, however few hours ago.
function odSeen(t) {
  if (!t) return "never back";
  const noon = (s) => Date.parse(`${odDayOf(s)}T12:00:00Z`), days = Math.round((noon(odSec()) - noon(t)) / 864e5);
  return days < 1 ? "here today" : days < 2 ? "here yesterday" : days < 30 ? `here ${days} days ago` : `last here ${oaSoon(t)}`;
}
/* Who an account is, in one line of text: its username, else its email or
   phone number, else (an older server, or the policy not changed yet) its
   number. */
const oaWho = (a) => (a.handle ? `@${a.handle}` : a.who || `Account #${Number(a.id) || 0}`);
// "3 Jan", with the year only when it is not this one.
function oaSoon(t) {
  if (!t) return "";
  const d = new Date(Number(t) * 1000);
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short",
    ...(d.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" }) });
}
/* Where its membership stands: the pill, and the words beside it. */
function oaPlan(a) {
  const ends = oaSoon(a.ends), plan = a.plan || "";
  if (odFails(a)) return ["Payment failed", "warn", plan];
  if (odTrial(a)) return ["On a trial", "", ends ? `${a.cancelling ? "cancelled, " : ""}ends ${ends}` : ""];
  if (odPays(a)) {
    return [a.cancelling ? "Paying, leaving" : "Paying", a.cancelling ? "warn" : "",
      [plan, ends ? `${a.cancelling ? "ends" : "renews"} ${ends}` : ""].filter(Boolean).join(", ")];
  }
  if (odFree(a)) return ["Free access", "", a.free ? `until ${oaSoon(a.free)}` : a.comped ? "on the comp list" : ""];
  if (["canceled", "cancelled", "incomplete_expired"].includes(a.status)) return ["Plan ended", "rest", ends ? `on ${ends}` : ""];
  return [(OA_STATUS[a.status] || ["No plan"])[0], "rest", ""];
}
/* One account's row: a tick to choose it, and the rest opens it. */
function odAcctRow(a, picking) {
  const id = Number(a.id) || 0, who = oaWho(a), on = picking && _oa.sel.has(id);
  const [word, tone, when] = oaPlan(a);
  const pill = (w, t) => `<span class="od-pill${t ? ` ${t}` : ""}">${escapeHtml(w)}</span>`;
  const also = [a.handle ? a.who : "", a.name && a.name.toLowerCase() !== String(a.handle || "").toLowerCase() ? a.name : ""]
    .filter(Boolean).map(escapeHtml).join(" · ");
  const said = [when, `joined ${oaSoon(a.joined)}`, odOnce(a) ? "never back" : odSeen(odHere(a)),
    a.days > 1 ? `${odN(a.days)} days here` : "", a.alerts ? "alerts on" : ""].filter(Boolean)
    .map((w) => `<span class="oa-bit">${escapeHtml(w)}</span>`).join(" · ");
  return `<li class="oa-row${on ? " on" : ""}">${picking && !a.own ? `<label class="oa-tick"><input type="checkbox" data-oa-pick="${id}"${
    on ? " checked" : ""} aria-label="${escapeAttr(`Choose ${who}`)}"></label>` : ""}<button type="button" class="oa-hit" data-oa-open="${id}">
    <span class="oa-hit-l"><span class="oa-hit-t"><b>${escapeHtml(who)}</b>${a.verified ? ` <span class="oa-v" title="Verified" aria-label="verified">✓</span>` : ""}${
      a.handle || a.who ? ` <span class="oa-num">#${id}</span>` : ""}${odIsNew(a) && !a.own ? ` <span class="od-new">New</span>` : ""}${
      a.own ? ` <span class="oa-num">yours</span>` : ""}</span>${also ? `<span class="oa-hit-w">${also}</span>` : ""}</span>
    <span class="oa-hit-s">${a.suspended ? `${pill("Suspended", "warn")} ` : ""}${pill(word, tone)} <span class="od-mute">${said}</span></span></button></li>`;
}

/* What the search, the filter and the order leave of the list. */
function oaMatches(a, q) {
  if (!q) return true;
  const t = q.toLowerCase().replace(/^@/, ""), digits = t.replace(/\D/g, "");
  if (/^#?\d+$/.test(t) && Number(t.replace("#", "")) === Number(a.id)) return true;
  return [a.handle, a.name, a.who].some((v) => String(v || "").toLowerCase().includes(t)) ||
    (!!a.phone && digits.length >= 3 && String(a.who || "").replace(/\D/g, "").includes(digits));
}
function oaSorted(list) {
  const far = 9e12, by = {
    seen: (x, y) => odHere(y) - odHere(x),
    name: (x, y) => oaWho(x).replace(/^@/, "").localeCompare(oaWho(y).replace(/^@/, ""), undefined, { sensitivity: "base", numeric: true }),
    days: (x, y) => (y.days || 0) - (x.days || 0) || odHere(y) - odHere(x),
    ends: (x, y) => (odTrial(x) ? x.ends || far : far) - (odTrial(y) ? y.ends || far : far),
  }[_odSort];
  return by ? list.slice().sort((x, y) => by(x, y) || (y.joined || 0) - (x.joined || 0)) : list;
}
/* The list, and beside it any account the server's own search found past its end. */
function oaAll() {
  const list = (_oa.acc && _oa.acc.list) || [], have = new Set(list.map((a) => a.id));
  return list.concat((_oa.more || []).filter((a) => !have.has(a.id)));
}
function oaShown() {
  const [, , pick] = OD_FILTERS.find((f) => f[0] === _odFilter) || OD_FILTERS[0];
  const q = _oa.acc && _oa.acc.names ? _oa.q : "";
  return oaSorted(oaAll().filter((a) => pick(a) && (_odFilter === "mine" || !a.own) && oaMatches(a, q)));
}

function odEveryHTML() {
  const a = _oa.acc || {};
  if (a.list_error) return `<p class="od-note">Could not list the accounts: ${escapeHtml(a.list_error)}</p>`;
  if (!_oa.acc) return "";
  const every = oaAll();
  if (!every.length) return `<p class="od-note">No accounts yet.</p>`;
  const names = !!a.names, list = oaShown(), theirs = every.filter((x) => !x.own), count = {};
  OD_FILTERS.forEach(([key, , fn]) => { count[key] = (key === "mine" ? every : theirs).filter(fn).length; });
  const chips = OD_FILTERS.map(([key, word]) => {
    // Every trial is three days long: while the two say the same, one of them is enough.
    const same = key === "ending" && count.ending === count.trial;
    return (count[key] && !same) || key === _odFilter || key === "all" ? `<button type="button" class="od-chip${key === _odFilter ? " on" : ""}" data-od-filter="${key}"
      aria-pressed="${key === _odFilter}">${word} <b>${odN(count[key])}</b></button>` : "";
  }).join("");
  const free = list.filter((x) => !x.own), all = free.length > 0 && free.every((x) => _oa.sel.has(x.id));
  const row = (x) => odAcctRow(x, names || _oa.known.has(x.id)), rest = list.slice(OD_LIST_SHOWN);
  const tools = `<div class="oa-tools">${names && free.length ? `<label class="oa-tick oa-tick-all"><input type="checkbox" data-oa-all="1"${all ? " checked" : ""}>
      <span>Select all ${odN(free.length)}</span></label>` : ""}<label class="oa-order"><span class="od-sr">Order</span><select id="oa-sort">${
      OD_SORTS.filter(([k]) => names || !["name", "days"].includes(k)).map(([k, w]) => `<option value="${k}"${k === _odSort ? " selected" : ""}>${w}</option>`).join("")}</select></label></div>`;
  const head = names && _oa.q ? `${odN(list.length)} match${list.length === 1 ? "es" : ""} “${escapeHtml(_oa.q)}”` : `Every account${_odSort === "new" ? ", newest first" : ""}`;
  return `<h3 class="wo-h">${head}</h3><div class="od-chips" role="group" aria-label="Show">${chips}</div>${tools}${
    list.length ? `<ul class="oa-hits">${list.slice(0, OD_LIST_SHOWN).map(row).join("")}</ul>`
      : `<p class="od-note">${names && _oa.q ? `No account matches “${escapeHtml(_oa.q)}”${_odFilter === "all" ? "" : " here: try All"}.` : "None of these."}</p>`}${
    rest.length ? `<details class="od-all"${_odAllOpen ? " open" : ""}><summary>The other ${odN(rest.length)}</summary><ul class="oa-hits">${
      rest.map(row).join("")}</ul></details>` : ""}${
    a.total + (a.own || 0) > every.length ? `<p class="od-note">The newest ${odN(every.length)} of ${odN(a.total + (a.own || 0))}; ${
      names ? "press Find to look through the rest." : "find any other with the search above."}</p>` : ""}
    <p class="od-note">${names ? _odFilter === "mine" ? "Your own accounts: in none of the desk’s numbers, and never among the ones you choose. Tap one to open it."
      : "Tap an account to open it. Tick some to do one thing to all of them."
      : "Tap one to open it, where its email and username show; the arrows there go through the rest. Choose the ones you want as you go, then do one thing to all of them from here. The list is by number alone while the Privacy Policy (§2.14) says it is."}</p>`;
}

/* SEVERAL AT ONCE (engine/owneraccounts.act_many). The owner, 28 December
   2026: "I also want to be able to select one or more accounts from the
   account list, so I can select them all and delete them all, or select a
   couple and delete them, or select a couple and promote them, or whatever".

   Ticks on the rows (never on the owner's own), a bar that stays at the foot
   of the screen while any are chosen, and a panel before anything happens
   that names every account it is about to touch and every one it will leave,
   with why. Deleting takes the words "delete" and how many. The server holds
   the same rules again and answers for each account; what it left is said. */
const OA_BATCH = 100;         // a request holds two thousand bytes
const oaNeedsStripe = "On a plan Stripe can still charge: cancel it on Stripe first";
/* What can be done: the bar's word, which of the chosen it is for, and why not the others. */
const OA_MANY = {
  grant: { can: () => true },
  verify: { can: (a) => !!a.handle && !a.verified, not: (a) => (a.verified ? "The badge is on already" : "No username yet, so nowhere to show a badge") },
  ungrant: { can: (a) => !!a.given, not: () => "No free access from the desk", word: "End free access", go: "End it", ask: (n) => `End free access for ${n}?`,
    says: "Their free access stops now. A plan they pay for is not touched." },
  unverify: { can: (a) => !!a.verified, not: () => "No badge", word: "Take badge off", go: "Take it off", ask: (n) => `Take the badge off ${n}?`, says: "" },
  signout: { can: () => true, word: "Sign out", go: "Sign them out", ask: (n) => `Sign ${n} out everywhere?`, says: "Every phone and computer they are signed in on. They can sign back in." },
  suspend: { can: (a) => !a.suspended && !a.charges, not: (a) => (a.suspended ? "Suspended already" : oaNeedsStripe), word: "Suspend", go: "Suspend", none: "suspended",
    ask: (n) => `Suspend ${n}?`, says: "Signed out everywhere, their phones’ alerts stopped, and kept out until you lift it." },
  unsuspend: { can: (a) => !!a.suspended, not: () => "Not suspended", word: "Lift suspension", go: "Lift it", ask: (n) => `Lift the suspension of ${n}?`, says: "They can sign in again." },
  mine: { can: () => true, word: "Not in my counts", go: "Leave them out", ask: (n) => `Leave ${n} out of your counts?`,
    says: "For your own test accounts: they move under Yours and are in none of the desk’s numbers. Nothing changes for the account itself." },
  delete: { can: (a) => !a.charges, not: () => oaNeedsStripe, word: "Delete", none: "deleted", ask: (n) => `Delete ${n}?`,
    says: "Everything goes: bets, posts, chat, settings and the membership record. It cannot be undone." },
};
const oaCount = (n) => `${odN(n)} account${n === 1 ? "" : "s"}`;
/* The ones ticked, each as a row that says who it is: the panel has to name
   everybody it is about to touch. While the list is by number alone, that is
   the accounts the owner has opened or found, and nobody else. */
function oaChosen() {
  const named = _oa.acc && _oa.acc.names ? oaAll() : [], have = new Set(named.map((a) => a.id));
  return named.concat([..._oa.known.values()].filter((a) => !have.has(a.id))).filter((a) => _oa.sel.has(a.id) && !a.own);
}
/* The names an action is about to touch, every one of them. */
function oaNamesHTML(list) {
  return `<ul class="oa-names">${list.map((a) => `<li><b>${escapeHtml(oaWho(a))}</b>${
    a.handle && a.who ? ` <span class="od-mute">${escapeHtml(a.who)}</span>` : ""}</li>`).join("")}</ul>`;
}
/* And the ones it leaves, together under each reason, so the button under them stays on the screen. */
function oaLeftHTML(list, why, head) {
  if (!list.length) return "";
  const by = new Map();
  list.forEach((a) => { const w = why(a); by.set(w, (by.get(w) || []).concat(oaWho(a))); });
  return `<p class="od-note">${head || (list.length === 1 ? "Left as it is:" : "Left as they are:")}</p><ul class="oa-names oa-left">${
    [...by].map(([w, who]) => `<li>${escapeHtml(who.join(", "))}<span class="oa-why">${escapeHtml(w)}</span></li>`).join("")}</ul>`;
}
function oaAskHTML(ask, chosen) {
  const cancel = `<button type="button" class="btn ghost" data-oa-cancel="1">Cancel</button>`;
  const go = (key, word, n, cls) => `<button type="button" class="btn ${cls || "primary"}" data-oa-go="${key}"${n && !_oa.busy ? "" : " disabled"}>${word}</button>`;
  if (ask === "promote") {
    const badge = chosen.filter(OA_MANY.verify.can), not = chosen.filter((a) => !OA_MANY.verify.can(a));
    return `<h4 class="oa-ask-h" id="oa-ask-h" tabindex="-1">Promote ${oaCount(chosen.length)}</h4>${oaNamesHTML(chosen)}
      <div class="oa-ask-r"><label for="oa-many-days" class="od-sr">How long</label><select id="oa-many-days">${OA_GRANTS.map(([d, w]) =>
        `<option value="${d}"${d === _oa.days ? " selected" : ""}>${w}</option>`).join("")}</select>${go("grant", `Give free access to ${odN(chosen.length)}`, chosen.length)}</div>
      <div class="oa-ask-r">${go("verify", `Give the verified badge to ${odN(badge.length)}`, badge.length)}${cancel}</div>${
        oaLeftHTML(not, OA_MANY.verify.not, "The badge is not for:")}
      <p class="od-note">Free access runs from today and replaces any they have from the desk. Making somebody another owner of this desk
        is done on the box, never from a button here: step JK in docs/WHEN_YOU_ARE_HOME.md has the line for it.</p>`;
  }
  const it = OA_MANY[ask], will = chosen.filter(it.can), wont = chosen.filter((a) => !it.can(a));
  const words = `delete ${will.length}`;
  return `<h4 class="oa-ask-h" id="oa-ask-h" tabindex="-1">${will.length ? it.ask(oaCount(will.length)) : `None of these can be ${it.none || "changed"}`}</h4>${will.length ? oaNamesHTML(will) : ""}${
    will.length && it.says ? `<p class="od-note">${it.says}</p>` : ""}${oaLeftHTML(wont, it.not)}
    ${ask === "delete" && will.length ? `<form id="oa-many-del" autocomplete="off"><label for="oa-many-typed" class="oa-lab">Type <b>${words}</b> to confirm</label>
      <input id="oa-many-typed" class="oa-input" type="text" autocapitalize="off" spellcheck="false" placeholder="${words}" value="${escapeAttr(_oa.typed || "")}">
      <div class="oa-ask-r"><button type="submit" class="btn oa-danger"${_oa.busy ? " disabled" : ""}>Delete ${oaCount(will.length)} for good</button>${cancel}</div></form>`
      : `<div class="oa-ask-r">${will.length ? go(ask, it.go, will.length, ask === "suspend" ? "oa-warn" : "") : ""}${cancel}</div>`}`;
}
function oaBarHTML() {
  const chosen = oaChosen();
  if (!chosen.length) return "";
  const any = (key) => chosen.some(OA_MANY[key].can);
  const b = (key, cls) => `<button type="button" class="btn${cls ? ` ${cls}` : ""}" data-oa-many="${key}">${OA_MANY[key].word}</button>`;
  const body = _oa.ask ? oaAskHTML(_oa.ask, chosen) : `<div class="oa-bar-b"><button type="button" class="btn primary" data-oa-many="promote">Promote</button>${
    b("signout")}${any("suspend") || !any("unsuspend") ? b("suspend") : ""}${any("unsuspend") ? b("unsuspend") : ""}${any("ungrant") ? b("ungrant") : ""}${
    any("unverify") ? b("unverify") : ""}${b("mine")}<button type="button" class="btn" data-oa-emails="1">Copy emails</button>${b("delete", "oa-red")}</div>`;
  return `<div class="oa-bar" id="oa-bar" role="group" aria-label="The accounts you chose">${_oa.ask ? ""
    : `<div class="oa-bar-h"><b role="status">${oaCount(chosen.length)} chosen</b><button type="button" class="oa-link" data-oa-none="1">Clear</button></div>`}${body}</div>`;
}
/* What came of it: how many it was done to, and each one it was not, with why. */
function oaOutHTML() {
  const o = _oa.out;
  if (!o) return "";
  return `<div class="oa-out" role="status"><div class="oa-bar-h"><b>${escapeHtml(o.said)}</b><button type="button" class="oa-link" data-oa-okay="1">Okay</button></div>${
    oaLeftHTML(o.left, (a) => a.error, o.left.length === 1 ? "Left as it was:" : "Left as they were:")}</div>`;
}

async function oaMany(action) {
  if (_oa.busy) return;
  const it = OA_MANY[action], will = oaChosen().filter(it.can), who = new Map(will.map((a) => [a.id, a]));
  if (!will.length) return;
  if (action === "delete" && String(_oa.typed || "").trim().toLowerCase().replace(/\s+/g, " ") !== `delete ${will.length}`) {
    if (typeof tfToast === "function") tfToast(`Type “delete ${will.length}” to confirm.`);
    return;
  }
  _oa.busy = true;
  oaListDraw();
  const left = [];
  let done = 0, stopped = "";
  const ids = will.map((a) => a.id);
  for (let i = 0; i < ids.length && !stopped; i += OA_BATCH) {
    const part = ids.slice(i, i + OA_BATCH);
    try {
      const r = await fetch("/api/owner/account", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: part, action, ...(action === "grant" ? { days: _oa.days } : {}), ...(action === "delete" ? { confirm: `delete ${part.length}` } : {}) }) });
      const got = await r.json().catch(() => ({}));
      if (!r.ok) { stopped = got.error || "That did not go through."; break; }
      done += Number(got.n) || 0;
      (got.results || []).filter((x) => !x.ok).forEach((x) => left.push({ ...(who.get(x.id) || { id: x.id }), error: x.error }));
    } catch (e) { stopped = "Could not reach the server."; }
  }
  _oa.busy = false;
  _oa.ask = "";
  _oa.typed = "";
  _oa.out = { said: `${OA_WORDS[action] || "Done"}: ${oaCount(done)}.${stopped ? ` Then it stopped: ${stopped}` : ""}`, left };
  if (!stopped) { _oa.sel.clear(); _oa.known.clear(); }      // what was known of them is from before it
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
  oaListDraw();
  if (_oa.list) oaFind(_oa.q); else oaFind("", true);        // the record under the list, and then the desk as it now stands
  odFill();
}

/* A tick moved: a panel that was open named somebody else, so it closes. */
function oaReady() {
  _oa.out = null;
  if (_oa.ask) oaUnask(); else oaPickDraw();
}
function oaUnask() {
  _oa.ask = "";
  _oa.typed = "";
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
  oaListDraw();
  odFill();                     // what waited while the panel was open
}
/* Show one of the filters, from its chip or from a line that counts them. */
function odShow(key) {
  _odFilter = OD_FILTERS.some((f) => f[0] === key) ? key : "all";
  _oa.card = null;
  oaListDraw();
}

/* Their emails, for a note to all of them: nothing is sent from here. */
function oaCopyEmails() {
  const chosen = oaChosen(), mail = chosen.filter((a) => a.who && !a.phone).map((a) => a.who), none = chosen.length - mail.length;
  const say = (w) => { if (typeof tfToast === "function") tfToast(w); };
  if (!mail.length) { say("They all signed up with a phone number."); return; }
  const done = () => say(`${odN(mail.length)} email${mail.length === 1 ? "" : "s"} copied${none ? `; ${odN(none)} signed up by phone and ${none === 1 ? "has" : "have"} none` : ""}.`);
  try {
    navigator.clipboard.writeText(mail.join(", ")).then(done, () => say("This browser would not copy them."));
  } catch (e) { say("This browser would not copy them."); }
}

function odAccountsHTML(a) {
  const title = "Accounts in numbers";
  if (!a || a.error) return odCard(title, odErr(a));
  const b1 = a.back_day1 || {}, b7 = a.back_week1 || {};
  return odCard(title, `<div class="od-tiles">${odTile(odN(a.total), "All accounts")}${odTile(odN(a.new_today), "New today")}${
    odTile(odN(a.new_7d), "New, 7 days")}</div>${odBars(a.signups || [])}
    <ul class="od-list">${odRow("New, last 30 days", odN(a.new_30d))}${odRow("Here today", odN(a.seen_today))}${
      odRow("Signed in, last 7 days", odN(a.seen_7d))}${odRow("Signed in, last 30 days", odN(a.seen_30d))}${
      odRow("Came back after their first day", `${odN(b1.back)} of ${odN(b1.of)} · ${odPct(b1.back, b1.of)}`)}${
      odRow("Came back after their first week", `${odN(b7.back)} of ${odN(b7.of)} · ${odPct(b7.back, b7.of)}`)}</ul>${
      a.own ? `<p class="od-note">Your own ${a.own === 1 ? "account is" : `${odN(a.own)} accounts are`} in none of these.</p>` : ""}`);
}

/* THE SECOND PASS (Ethan, 2026-11-05: "figure out what other features we can
   add to the owners desk"): each sport's books, the way from a visit to
   paying and the business day by day, how people use the site, the
   backups and the security log — counts and the business's own numbers,
   read by engine/ownerdesk. */
const odWL = (w, l, p) => `${odN(w || 0)}-${odN(l || 0)}${p ? `-${odN(p)}` : ""}`;
const odU = (u) => `<span class="${toneOf(u)}">${odUnits(u)}</span>`;
/* A row of bars, the newest on the right: any day-by-day count. */
function odBarsOf(rows, key, label, fmt) {
  const f = fmt || odN;
  const top = Math.max(1, ...rows.map((d) => Number(d[key]) || 0));
  return `<div class="od-bars" role="img" aria-label="${escapeAttr(`${label}: ${rows.map((d) => f(d[key])).join(", ")}`)}">${
    rows.map((d) => `<i style="height:${Math.max(4, Math.round((100 * (Number(d[key]) || 0)) / top))}%" title="${
      escapeAttr(`${d.day}: ${f(d[key])}`)}"></i>`).join("")}</div>`;
}

/* Two lines a cell, so four columns fit a phone: the record, then its units. */
function odSportRow(b, tag) {
  return `<tr><${tag} scope="row">${escapeHtml(b.book)}</${tag}><td>${odN(b.today)}${b.open ? `<br><span class="od-mute">${odN(b.open)} open</span>` : ""}</td>
    <td>${odWL(b.w7, b.l7)}<br>${odU(b.u7)}</td><td>${odWL(b.w30, b.l30, b.p30)}<br>${odU(b.u30)}${
      b.roi30 != null ? ` <span class="od-mute">${(b.roi30 * 100).toFixed(1)}%</span>` : ""}</td></tr>`;
}
function odSportsHTML(s) {
  if (!s || s.error) return odCard("Each sport", odErr(s));
  const list = s.sports || [];
  if (!list.length) return odCard("Each sport", `<p class="od-note">No picks journaled in the last 30 days.</p>`);
  const blocks = list.map((sp) => {
    const books = sp.books || [];
    const all = books.find((b) => b.book === "All") || {};
    const rows = books.filter((b) => b.book !== "All");
    const name = OD_LEAGUES[sp.sport] || String(sp.sport || "").toUpperCase();
    const pill = sp.playing ? (all.today ? `<span class="od-pill">plays today</span>`
      : `<span class="od-pill warn">plays today · nothing journaled yet</span>`) : "";
    return `<h3 class="wo-h od-sport">${escapeHtml(name)} ${pill}</h3>
      <div class="tbl-scroll"><table class="od-tbl od-sports"><thead><tr><th scope="col">Book</th><th scope="col">Today</th>
      <th scope="col">7 days</th><th scope="col">30 days</th></tr></thead><tbody>${rows.map((b) => odSportRow(b, "th")).join("")}</tbody>${
      rows.length > 1 ? `<tfoot>${odSportRow(all, "th")}</tfoot>` : ""}</table></div>${
      sp.last ? `<p class="od-note">Last pick journaled ${escapeHtml(String(sp.last).replace("T", " ").slice(0, 16))}.</p>` : ""}`;
  }).join("");
  return odCard("Each sport", `${blocks}<p class="od-note">By the site’s day: picks journaled today, then won-lost and units over the
    last 7 and 30 days (settled bets, each book’s own stakes, the percentage its return on them). A sport whose league plays today
    with nothing journaled is the one to look at. The public record since it began is on the Record page.</p>`,
    `<a class="od-more" href="#record">Record →</a>`);
}

/* The way to paying: the month's flow (engine/analytics' counts) beside the
   accounts and subscriptions themselves, and the business day by day. */
function odFlowHTML(m, u, a) {
  const f = (u && !u.error && u.flow) || {};
  const s = m.started_30d || {};
  const e = m.ended_trials || {};
  const step = (v, k) => `<li><b>${odN(v)}</b><span>${k}</span></li>`;
  return `<h3 class="wo-h">From a visit to paying, last 30 days</h3>
    <ol class="od-flow">${u && !u.error ? step(f.visit || 0, "visits") : ""}${step(a && !a.error ? a.new_30d : null, "accounts made")}${
      u && !u.error ? step(f.checkout_click || 0, "plan buttons tapped") : ""}${step(s.n, "subscriptions started")}${
      step(s.paying, "of them paying now")}</ol>
    <ul class="od-list">${odRow(`Trials that have ended, started the ${odN(e.days || 30)} days before`,
      `${odN(e.paying)} of ${odN(e.n)} paying · ${odPct(e.paying || 0, e.n)}`, e.n && !e.paying ? "warn" : "")}${
      u && !u.error ? odRow("Trials begun · trials turned paying", `${odN(f.trial_started || 0)} · ${odN(f.trial_converted || 0)}`) +
        odRow("Straight to paying · renewals · cancellations", `${odN(f.subscribed || 0)} · ${odN(f.renewed || 0)} · ${odN(f.canceled || 0)}`) : ""}</ul>`;
}
function odTrendHTML(t) {
  const days = (t && !t.error && t.days) || [];
  if (days.length < 2) {
    return `<p class="od-note">The business day by day starts today: each day’s paying members, trials and month’s revenue are
      kept from now on, and draw here from tomorrow.</p>`;
  }
  const a = days[0], z = days[days.length - 1];
  const d = (k) => { const v = (Number(z[k]) || 0) - (Number(a[k]) || 0); return v ? ` (${v > 0 ? "+" : "−"}${Math.abs(Math.round(v * 100) / 100).toLocaleString()})` : ""; };
  return `<h3 class="wo-h">Day by day, last ${odN(days.length)} days</h3>${odBarsOf(days, "paying", "Paying members a day")}
    <ul class="od-list">${odRow("Paying members", `${odN(a.paying)} → ${odN(z.paying)}${d("paying")}`)}${
      odRow("A month, recurring", `${odMoney(a.mrr)} → ${odMoney(z.mrr)}`)}${
      odRow("On a trial", `${odN(a.trialing)} → ${odN(z.trialing)}`)}${odRow("All accounts", `${odN(a.accounts)} → ${odN(z.accounts)}${d("accounts")}`)}${
      odRow("Signed in a day, on average", odN(Math.round(days.reduce((n, x) => n + (Number(x.seen) || 0), 0) / days.length)))}</ul>`;
}

/* How people use the site (engine/analytics: counts by day, page, source). */
const OD_SOURCES = { instagram: "Instagram", x: "X", tiktok: "TikTok", youtube: "YouTube",
  direct: "Typed in or a bookmark", search: "A search engine", social: "Other social media", referral: "Another site",
  campaign: "A campaign link", alert: "One of our alerts", unknown: "Not known" };
const OD_DID_SHOWN = 8;
function odUsageHTML(u) {
  if (!u || u.error) return odCard("How people use the site", odErr(u));
  if (!u.first) {
    return odCard("How people use the site", `<p class="od-note">${u.on ? "Counting has just begun: the first counts draw here within the day."
      : "The usage counts are switched off (QB_ANALYTICS), so there is nothing to draw."}</p>`);
  }
  const days = u.days || [];
  const sum = (k) => days.slice(-7).reduce((n, x) => n + (Number(x[k]) || 0), 0);
  const pages = (u.pages || []).map(([p, n]) => odRow(escapeHtml(p), odN(n))).join("");
  const src = (u.sources || []).map((x) => odRow(escapeHtml(OD_SOURCES[x.source] || x.source),
    `${odN(x.visits)}${x.checkout ? ` · ${odN(x.checkout)} plan taps (${odPct(x.checkout, x.visits)})` : ""}`)).join("");
  const conv = (u.checkout_from || []).map(([p, n]) => odRow(escapeHtml(p), odN(n))).join("");
  const al = u.alerts || {};
  const did = (u.did || []).slice(0, OD_DID_SHOWN).map((x) => odRow(escapeHtml(x.k), odN(x.n))).join("");
  return odCard("How people use the site", `<div class="od-tiles">${odTile(odN(sum("visits")), "Visits, 7 days")}${
    odTile(odN(sum("members")), "By members")}${odTile(odN(sum("views")), "Pages opened")}</div>
    ${odBarsOf(days, "visits", `Visits a day, last ${days.length} days`)}
    ${pages ? `<h3 class="wo-h">The pages opened most, 7 days</h3><ul class="od-list">${pages}</ul>` : ""}
    ${src ? `<h3 class="wo-h">Where visits came from, 7 days</h3><ul class="od-list">${src}</ul>` : ""}
    ${conv ? `<h3 class="wo-h">The page a plan button was tapped on</h3><ul class="od-list">${conv}</ul>` : ""}
    ${al.sent ? `<h3 class="wo-h">Alerts, 7 days</h3><ul class="od-list">${odRow("Reached phones", odN(al.sent))}${
      odRow("Visits from tapping one", `${odN(al.opened)} · ${odPct(al.opened || 0, al.sent)}`)}${
      (al.kinds || []).map(([k, n]) => odRow(escapeHtml(k), odN(n))).join("")}</ul>` : ""}
    ${did ? `<h3 class="wo-h">What readers did, 7 days</h3><ul class="od-list">${did}</ul>` : ""}
    <p class="od-note">Counts only, by the server’s day (UTC): no account, address or device in them (Privacy Policy §2.5).${
      u.on ? "" : " Counting is switched off now; these are the counts kept before."}</p>`);
}

/* The backups: deploy/backup.sh's nightly copies, its offsite leg, the weekly zip. */
const OD_DBS = { accounts: "Accounts", ledger: "The bet journal", zeno: "Zeno’s tickets", history: "Games and odds history" };
function odBackupsHTML(b) {
  if (!b || b.error) return odCard("Backups", odErr(b));
  if (!b.found && !b.weekly) return odCard("Backups", `<p class="od-note">No backups folder on this box to read.</p>`);
  const dbs = Object.entries(b.dbs || {}).map(([k, v]) => odRow(escapeHtml(OD_DBS[k] || k),
    `${v.age_h < 1 ? "under an hour" : `${odN(Math.round(v.age_h))} h`} old · ${v.mb} MB · ${odN(v.kept)} kept`,
    (k === "accounts" || k === "ledger") && v.age_h >= 36 ? "bad" : "")).join("");
  const run = b.run || null;
  const off = run ? ({ ok: ["reached the offsite copy", "good"], failed: ["did NOT reach the offsite copy", "bad"],
    none: ["no offsite copy is set up", "warn"] }[run.offsite] || [run.offsite || "—", ""]) : null;
  const w = b.weekly || null;
  return odCard("Backups", `<ul class="od-list">${dbs || odRow("Nightly copies", "none found", "warn")}${
    off ? odRow(`The last run, ${odN(Math.round(run.age_h))} h ago`, off[0], off[1]) : ""}${
    off && run.offsite === "failed" && run.why ? odRow("What it said", `<span class="od-mono">${escapeHtml(run.why)}</span>`, "") : ""}${
    w ? odRow("The weekly zip of the small files", `${w.age_d < 1 ? "today" : `${odN(Math.round(w.age_d))} days old`} · ${w.mb} MB`,
      w.age_d >= 9 ? "warn" : "") : ""}</ul>
    <p class="od-note">deploy/backup.sh copies the databases at 4am every night and sends them offsite; the weekly zip keeps the
      files the nightly does not. A copy of the accounts or the journal older than a day and a half, or a run that misses the
      offsite copy, is put under Needs you and sent to this account’s phones.${b.dir ? ` Read from <span class="od-mono">${escapeHtml(b.dir)}</span>.` : ""}</p>`);
}

/* Sign-ins and the security log (engine/seclog), as counts. */
function odSecurityHTML(s) {
  if (!s || s.error) return odCard("Sign-ins and security", odErr(s));
  // Under each refusal, what it was and how many of each this week, so a mistake turned away never reads as a fault.
  const what = (x) => {
    const why = (x.why || []).map((w) => `${escapeHtml(w.w)} (${odN(w.n)})`).join(" · ");
    return x.note || why ? `<small class="od-sec-why">${x.note ? escapeHtml(x.note) : ""}${why ? `<span>This week: ${why}</span>` : ""}</small>` : "";
  };
  const lines = (s.lines || []).map((x) => `<tr><th scope="row">${escapeHtml(x.k)}${what(x)}</th><td>${odN(x.day)}</td><td>${odN(x.week)}</td></tr>`).join("");
  const spray = (s.fails_hour || 0) >= 50;
  const needs = s.needs || [], st = s.stripe || {};
  const say = !lines ? "" : needs.length
    ? `<p class="od-sec-say warn"><b>Needs you:</b> ${escapeHtml(needs.join(", "))}.</p>`
    : `<p class="od-sec-say good"><b>Nothing here needs you.</b> Each refusal below is the site turning away a mistake or a stranger.</p>`;
  return odCard("Sign-ins and security", `${say}${lines ? `<div class="tbl-scroll"><table class="od-tbl od-sec"><thead><tr><th scope="col">What</th>
    <th scope="col">24 h</th><th scope="col">7 days</th></tr></thead><tbody>${lines}</tbody></table></div>`
    : `<p class="od-note">Nothing in the security log this week.</p>`}
    <ul class="od-list">${odRow("Failed sign-ins in the last hour", odN(s.fails_hour), spray ? "bad" : "")}${
      odRow("The day’s worst hour", odN(s.fails_worst_hour))}${
      odRow("Most from one network, 24 h", `${odN(s.fails_one_network)} (of ${odN(s.networks_failing)})`)}${
      odRow("The most on one account, 24 h", odN(s.fails_one_account), (s.fails_one_account || 0) >= 20 ? "warn" : "")}${
      st.ok_week == null ? "" : odRow("Stripe messages taken, 7 days", `${odN(st.ok_week)}${st.ok_last_h == null ? "" : ` · the last ${odAgo(st.ok_last_h * 3600)}`}`,
        st.needs && !st.ok_week ? "bad" : "")}${
      odRow("Stripe’s own messages failing their signature, 24 h", odN(s.stripe_bad_day), (s.stripe_bad_day || 0) >= 3 ? "bad" : "")}</ul>
    <p class="od-note">Counts from the security log — never the network or the account behind a line. Fifty failed sign-ins in an
      hour, or three of Stripe’s own messages failing their signature in a day, go under Needs you.</p>`);
}

/* ROUND TWO (Ethan, 2026-11-05: "Yes keep going"): who stays and what a paying
   member is worth, the emails sent and failed, the morning summary on the
   owner's phones and the desk's tables as spreadsheets. */
const odWeek = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" });
function odRetentionHTML(r) {
  if (!r || r.error) return odCard("Who stays", odErr(r));
  const weeks = (r.weeks || []).slice().reverse();
  const rows = weeks.map((w) => `<tr><th scope="row">${escapeHtml(odWeek(w.week))}</th><td>${odN(w.joined)}</td>
    <td>${w.joined ? `${odN(w.back)}<br><span class="od-mute">${odPct(w.back, w.joined)}</span>` : "—"}</td>
    <td>${w.joined ? `${odN(w.recent)}<br><span class="od-mute">${odPct(w.recent, w.joined)}</span>` : "—"}</td>
    <td>${w.joined ? odN(w.paying) : "—"}</td></tr>`).join("");
  const rate = r.monthly_cancel_rate;
  return odCard("Who stays", `<div class="tbl-scroll"><table class="od-tbl od-weeks"><thead><tr><th scope="col">Week of</th>
    <th scope="col">Joined</th><th scope="col">Came back</th><th scope="col">This week</th><th scope="col">Paying</th></tr></thead>
    <tbody>${rows}</tbody></table></div>
    <ul class="od-list">${odRow("A paying member, a month", r.arpu != null ? `$${Number(r.arpu).toFixed(2)}` : "—")}${
      odRow("Paid plans cancelled, last 90 days", odN(r.cancels_90d))}${
      odRow("Paying members who cancel, a month", rate != null ? `about ${(rate * 100).toFixed(1)}%` : "too few yet to say",
        rate != null && rate > 0.15 ? "warn" : "")}${
      odRow("What a paying member is worth", r.lifetime_value != null ? `about ${odMoney(r.lifetime_value)}` : "—")}</ul>
    <p class="od-note">Each week’s new accounts: how many came back after their first day, how many were here in the last seven
      days and how many pay now. A plan cancelled on its free trial counts as a trial, not a lost member. What a member is worth
      is a month’s revenue divided by the monthly rate of cancelling: an estimate, and a rough one until there are more paying
      months to read.</p>`);
}

/* The emails the site sent and the ones that failed (engine/mailer's log). */
function odMailHTML(m) {
  if (!m || m.error) return odCard("Emails", odErr(m));
  const kinds = (m.kinds || []).map((k) => `<tr><th scope="row">${escapeHtml(k.kind)}</th><td>${odN(k.sent_day)}</td>
    <td class="${k.failed_day ? "neg" : ""}">${odN(k.failed_day)}</td><td>${odN(k.sent_week)}</td>
    <td class="${k.failed_week ? "neg" : ""}">${odN(k.failed_week)}</td></tr>`).join("");
  const lf = m.last_fail || null;
  return odCard("Emails", `<div class="od-tiles">${odTile(odN(m.sent_day), "Sent, 24 h")}${
    odTile(odN(m.failed_day), "Failed, 24 h", m.failed_day ? "bad" : "good")}${odTile(odN(m.sent_week), "Sent, 7 days")}</div>
    ${m.configured ? "" : `<p class="od-live warn">Email is not set up on the box, so nothing can be sent (docs/EMAIL.md).</p>`}
    ${kinds ? `<div class="tbl-scroll"><table class="od-tbl"><thead><tr><th scope="col">What</th><th scope="col">Sent 24 h</th>
      <th scope="col">Failed</th><th scope="col">Sent 7 days</th><th scope="col">Failed</th></tr></thead><tbody>${kinds}</tbody></table></div>`
      : `<p class="od-note">No email sent or tried this week.</p>`}
    ${lf ? `<p class="od-note">The last failure, ${odN(Math.round(lf.ago_h))} h ago (${escapeHtml(lf.kind)}): <span class="od-mono">${escapeHtml(lf.why)}</span></p>` : ""}
    <p class="od-note">Counted as they go, by the part of the site that sent them, never the address or the words.${
      m.transport ? ` Sent through ${m.transport === "resend" ? "Resend" : "SMTP"}.` : ""}</p>`);
}

/* VISITORS, HOUR BY HOUR (engine/ownerhours; the owner, 23 December 2026: "I
   want to get a notification every hour knowing how many accounts have
   logged into the site per hour, how many visits"). The same rows the
   hour's push is written from: the day so far, the hour under way, a day of
   hours as bars with every number in the table under them, where the
   visits came from, and the two switches. An hour with no row (the site
   was down, or before it was counted) is a gap, never a nought. */
let _odHrsOpen = false;
function odHoursHTML(x, prefs) {
  const title = "Visitors, hour by hour";
  if (!x || x.error) return odCard(title, odErr(x));
  const p = prefs && !prefs.error ? prefs : {};
  const on = p.hourly !== false, night = p.hourly_night !== false;
  const t = x.today || {}, y = x.yesterday || {}, live = x.live, hours = x.hours || [];
  const kept = hours.filter((h) => !h.none);
  const last = kept[kept.length - 1];
  const top = Math.max(1, ...kept.map((h) => h.visits || 0));
  const say = (h) => (h.none ? `${h.span}: not counted` : `${h.span}: ${odN(h.visits)} visits, ${odN(h.people)} people, ${
    odN(h.members)} signed in`);
  const bars = kept.length ? `<div class="od-bars od-hrs" role="img" aria-label="${escapeAttr(
    `Visits an hour, last ${hours.length} hours. Every hour is in the table below.`)}">${hours.map((h) => (h.none
    ? `<i class="gap" title="${escapeAttr(say(h))}"></i>`
    : `<i style="height:${Math.max(4, Math.round((100 * (h.visits || 0)) / top))}%" title="${escapeAttr(say(h))}"></i>`)).join("")}</div>
    <p class="od-axis"><span>${escapeHtml(hours[0].span)}</span><span>busiest ${odN(top)}</span><span>${
      escapeHtml(hours[hours.length - 1].span)}</span></p>` : "";
  const row = (name, h) => `<tr><th scope="row">${escapeHtml(name)}</th><td>${odN(h.people)}</td><td>${odN(h.visits)}</td>
    <td>${odN(h.members)}</td><td>${odN(h.logins)}</td><td>${odN(h.accounts)}</td></tr>`;
  const table = kept.length || live ? `<details class="od-hrs-all"${_odHrsOpen ? " open" : ""}><summary>Every hour</summary>
    <div class="tbl-scroll"><table class="od-tbl"><thead><tr><th scope="col">Eastern</th><th scope="col">People</th>
      <th scope="col">Visits</th><th scope="col">Signed in</th><th scope="col">Log-ins</th><th scope="col">Joined</th></tr></thead>
      <tbody>${live ? row(`Since ${live.since}`, live) : ""}${kept.slice().reverse().map((h) => row(h.span, h)).join("")}</tbody></table></div>
    </details>` : "";
  const src = Object.entries(t.src || {}).filter(([k, v]) => k && v[0]).sort((a, b) => b[1][0] - a[1][0])
    .map(([k, v]) => odRow(escapeHtml(OD_SOURCES[k] || k), `${odN(v[0])}${v[1] ? ` · ${odN(v[1])} new` : ""}`)).join("");
  const sw = (key, isOn, off, turn) => `<button type="button" class="btn${isOn ? "" : " primary"}" data-od-pref="${key}"
    data-on="${isOn ? 1 : 0}" aria-pressed="${isOn}">${isOn ? off : turn}</button>`;
  return odCard(title, `${x.on ? "" : `<p class="od-live warn">The usage counts are switched off (QB_ANALYTICS), so visits and
      people stay at nought here. Log-ins and new accounts still count.</p>`}
    <div class="od-tiles four">${odTile(odN(t.fresh), "People today")}${odTile(odN(t.visits), "Visits today")}${
      odTile(odN(last ? last.people : null), last ? `People, ${escapeHtml(last.span)}` : "People, last hour")}${
      odTile(odN(live ? live.visits : null), live ? `Visits since ${escapeHtml(live.since)}` : "Visits this hour")}</div>
    ${x.yesterday_kept ? `<p class="od-note">Yesterday: ${odN(y.fresh)} people, ${odN(y.visits)} visits, ${odN(y.accounts)} new accounts${
      x.yesterday_kept < 24 ? ` (${odN(x.yesterday_kept)} of its hours were counted)` : ""}.</p>` : ""}
    ${t.busy ? `<p class="od-live warn">The site was too busy to answer ${odN(t.busy)} requests today. Those people saw a busy message and
      are in none of the counts here.</p>` : ""}
    ${bars || `<p class="od-note">The first full hour draws here once it ends.</p>`}
    ${table}${src ? `<h3 class="wo-h">Where today’s visits came from</h3><ul class="od-list">${src}</ul>` : ""}
    <div class="od-form-row">${sw("hourly", on, "Turn the hourly alert off", "Turn the hourly alert on")}${
      on ? sw("hourly_night", night, "Pause it overnight", "Send it overnight too") : ""}</div>
    ${on && !x.phone ? `<p class="od-live warn">No phone signed in to this account has alerts on, so the hourly line has nowhere to go.
      Open Alerts on your phone and turn on “Alerts on this phone”.</p>` : ""}
    <p class="od-note">${!on ? "Off: the hours are still kept here, and nothing goes to your phone."
      : night ? "Goes to this account’s phones a minute or two after every hour, day and night."
        : "Goes to this account’s phones after every hour outside your quiet hours; one line when they end says what the night brought."}
      A person is one browser, so somebody on a phone and a laptop is two. Signed in is everybody here with an account open; log-ins are the
      ones who logged in during that hour. Totals only: no account, address or device (Privacy Policy §2.5).</p>`);
}
// One of the desk's switches (engine/ownerdesk.set_prefs), then the desk redrawn as it now stands.
async function odPrefSet(key, on) {
  try {
    const r = await fetch("/api/owner/prefs", { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ [key]: on }) });
    const got = await r.json().catch(() => ({}));
    if (r.ok && _odLast) {
      _odLast.prefs = got.prefs || Object.assign({}, _odLast.prefs, { [key]: on });
      const host = document.getElementById("owner-body");
      if (host) host.innerHTML = odHTML(_odLast);
    }
  } catch (e) { /* the next minute's redraw says where it stands */ }
}

/* The morning summary (engine/owneralerts.morning_pass) and the downloads. */
const OD_EXPORTS = [["accounts", "Accounts"], ["days", "Day by day"], ["sports", "Each sport"], ["usage", "Usage"], ["retention", "Signup weeks"]];
function odMorningHTML(mo, prefs) {
  const on = !!(prefs && !prefs.error ? prefs.morning : mo && mo.on);
  const line = mo && !mo.error && mo.body
    ? `<p class="od-live${on ? "" : " warn"}"><b>${escapeHtml(mo.title || "")}</b><br>${escapeHtml(mo.body)}</p>` : odErr(mo);
  return odCard("Morning summary", `${line}
    <div class="od-form-row"><button type="button" class="btn${on ? "" : " primary"}" id="od-morning" data-on="${on ? 1 : 0}"
      aria-pressed="${on}">${on ? "Turn the morning summary off" : "Turn the morning summary on"}</button></div>
    <p class="od-note">${on ? `This line goes to this account’s phones a little after ${odN((mo && mo.hour) || 8)}am Eastern, once a
      day, and waits out your quiet hours.` : "Off: nothing goes out in the morning. A problem still reaches your phones."}</p>`);
}
// The commands waiting for the owner, off docs/RUN_NEXT.md, each with a copy
// button: the box is a terminal on a phone, and typing them is how mistakes happen.
let _odRunOpen = null;     // null until the owner folds or opens one; then the titles left open
function odRunNextHTML(r) {
  const title = "Commands waiting for you";
  if (!r || r.error) return odCard(title, odErr(r));
  if (!(r.items || []).length) return odCard(title, `<p class="od-note">Nothing waiting on the box.</p>`);
  const items = r.items.map((it, i) => {
    const open = _odRunOpen ? _odRunOpen.has(it.title) : i === 0;
    const cmds = (it.commands || []).map((c) => `<div class="od-cmd"><code>${escapeHtml(c)}</code>
      <button type="button" class="od-chip od-copy" data-od-copy="${escapeHtml(c)}">Copy</button></div>`).join("");
    return `<details class="od-run" data-title="${escapeHtml(it.title)}"${open ? " open" : ""}><summary>${escapeHtml(it.title)}</summary>${cmds}</details>`;
  }).join("");
  const shown = r.items.length < r.n ? `the first ${odN(r.items.length)} of ${odN(r.n)}` : odN(r.n);
  return odCard(title, `<p class="od-note">${shown} from docs/RUN_NEXT.md${r.updated ? `, last updated ${escapeHtml(r.updated)}` : ""}.
    Top to bottom, as the file has them; paste back anything that errors or looks off.</p>${items}`);
}

function odExportsHTML() {
  return odCard("Download the numbers", `<div class="od-chips">${OD_EXPORTS.map(([what, word]) =>
    `<a class="od-chip" href="/api/owner/export?what=${what}" download>${escapeHtml(word)}</a>`).join("")}</div>
    <p class="od-note">Each as a spreadsheet (CSV) of what the desk shows: counts and the business’s own numbers. Accounts is the list above, ${
      _oa.acc && _oa.acc.names ? "with emails and phone numbers: keep that file to yourself." : "by number alone while the list is."}</p>`);
}
function odMoneyHTML(m, u, a, t) {
  if (!m || m.error) return odCard("Money", odErr(m));
  const plans = Object.entries(m.by_plan || {}).map(([k, n]) => odRow(`On ${escapeHtml((m.plans || {})[k] || k)}`, odN(n))).join("");
  return odCard("Money", `<div class="od-tiles">${odTile(odN(m.paying), "Paying")}${odTile(odN(m.trialing), "On a trial")}${
    odTile(odMoney(m.mrr), "A month, recurring")}</div>
    <ul class="od-list">${plans}${odRow("New paying, last 7 days", odN(m.new_7d))}${odRow("Renewing in the next 7 days", odN(m.renewing_7d))}${
      odRow("Cancelling at the period's end", odN(m.cancelling), m.cancelling ? "warn" : "")}${
      odRow("Payment failing", odN(m.past_due), m.past_due ? "bad" : "")}${odRow("Lapsed, last 30 days", odN(m.lapsed_30d))}</ul>
    <p class="od-note">“A month, recurring” is every paying plan's price spread over its months: a yearly member counts a twelfth of the year.</p>
    ${odFlowHTML(m, u, a)}${odTrendHTML(t)}`);
}

function odPicksHTML(p) {
  if (!p || p.error) return odCard("Today's picks", odErr(p));
  const rows = (p.books || []).map((b) => `<tr><th scope="row">${escapeHtml(b.book)}</th><td>${b.n}</td><td>${b.won}-${b.lost}${b.push ? `-${b.push}` : ""}</td><td>${b.open}</td>
    <td class="${toneOf(b.units)}">${odUnits(b.units)}</td></tr>`).join("");
  const r = p.record || null;
  const rec = r ? `<ul class="od-list">${odRow(`The record${r.since ? ` since ${escapeHtml(r.since)}` : ""}`, `${odN(r.wins)}-${odN(r.losses)} · ${odUnits(r.units)}${
    r.roi != null ? ` · ${(r.roi * 100).toFixed(1)}% ROI` : ""}`)}${r.longshots ? odRow("Long Shots (their own record)",
    `${odN(r.longshots.wins)}-${odN(r.longshots.losses)} · ${odUnits(r.longshots.units)}`) : ""}${odRow("Open bets, every day", odN(p.open))}</ul>` : "";
  return odCard("Today's picks", `${rows ? `<div class="tbl-scroll"><table class="od-tbl"><thead><tr><th scope="col">Book</th><th scope="col">Picks</th>
    <th scope="col">W-L</th><th scope="col">Open</th><th scope="col">Units</th></tr></thead><tbody>${rows}</tbody></table></div>`
    : `<p class="od-note">Nothing on today's boards yet.</p>`}${rec}`, `<a class="od-more" href="#record">Record →</a>`);
}

/* TICKET PRICES — a book's price for a posted ticket (engine/ownerdesk.tickets; the December audit's real prices,
   docs/QELLYS_FULL_AUDIT_PROMPT.md sections 1.2 and 5). Every ticket is graded at our own take price until a book's
   is written down; the scoreboard keeps the two apart and the by-book tax table fills from these. The newest open
   tickets with no price, each with its legs and a price field; the latest priced ones with the tax the book took. */
const OD_BOOKS = [["fanduel", "FanDuel"], ["draftkings", "DraftKings"]];
const odAm = (v) => (v == null ? "—" : `${v > 0 ? "+" : ""}${v}`);
function odLegText(l) {
  const line = l.line == null ? "" : ` ${l.line}`;
  return `${escapeHtml(l.player || l.team || "")} ${escapeHtml(String(l.side || "").toLowerCase())}${escapeHtml(line)} ${
    escapeHtml(String(l.market || "").replace(/_/g, " "))}`;
}
function odTicketHTML(t) {
  const id = Number(t.id);
  const legs = (t.legs || []).map((l) => `<li>${odLegText(l)}${l.odds != null ? ` <span class="od-mute">${odAm(l.odds)}</span>` : ""}</li>`).join("");
  return `<li class="od-q"><div class="od-q-h"><b>${escapeHtml(String(t.sport || "").toUpperCase())} · ${escapeHtml(t.kind || "Parlay")}</b>
    <span>${escapeHtml(t.game || "")}${t.date ? ` · ${escapeHtml(t.date)}` : ""}</span>
    <span>our price ${odAm(t.take)}${t.chance != null ? ` · ${Math.round(100 * t.chance)}%` : ""}</span></div>
    <ol class="od-q-legs">${legs}</ol>
    <form class="od-form-row od-q-form" data-od-quote="${id}" autocomplete="off">
      <label for="od-qp-${id}" class="od-sr">The book’s price for this ticket</label>
      <input id="od-qp-${id}" name="price" inputmode="text" placeholder="+450" maxlength="7">
      <select name="book" aria-label="The book">${OD_BOOKS.map(([k, w]) => `<option value="${k}">${w}</option>`).join("")}</select>
      <button type="submit" class="btn">Save</button>
    </form>
    <div class="od-form-row od-q-refused">${OD_BOOKS.map(([k, w]) => `<button type="button" class="btn ghost" data-od-refused="${id}"
      data-od-book="${k}">${w} refused it</button>`).join("")}</div></li>`;
}
function odTicketsHTML(tk) {
  if (!tk) return "";
  if (tk.error) return odCard("Ticket prices", odErr(tk));
  const shown = (tk.open || []).length;
  const open = (tk.open || []).map(odTicketHTML).join("");
  const done = (tk.quoted || []).map((t) => odRow(`${escapeHtml(String(t.sport || "").toUpperCase())} · ${escapeHtml(t.kind || "Parlay")}${
    t.game ? ` · ${escapeHtml(t.game)}` : ""}`, `${escapeHtml((OD_BOOKS.find((b) => b[0] === t.book) || ["", t.book || ""])[1])} ${odAm(t.quoted)}${
    t.tax != null ? ` · tax ${(100 * t.tax).toFixed(1)}%` : ""}`)).join("");
  return odCard(`Ticket prices${tk.n_open ? ` <span class="od-count">${odN(tk.n_open)}</span>` : ""}`,
    `<p class="od-note">Every posted ticket is graded at our own price until a book’s is written down. Find one at FanDuel or DraftKings and type its price with the sign (+450).</p>
    ${open ? `<ul class="od-quotes" id="od-quotes">${open}</ul>${tk.n_open > shown ? `<p class="od-note">The newest ${shown} of ${odN(tk.n_open)} open.</p>` : ""}`
      : `<p class="od-note">No open ticket is waiting for a price.</p>`}
    ${done ? `<ul class="od-list">${done}</ul><p class="od-note">${odN(tk.n_quoted)} priced so far.</p>` : ""}`);
}

/* A BOOK REFUSED THIS TICKET (9 December 2026; engine/bookrefusals): a two-leg ticket's pair is screened at that book
   from the next build, so every ticket's mark says it (gameparlays.main_books); a longer ticket is kept, naming none. */
async function odRefused(b) {
  b.disabled = true;
  try {
    const r = await fetch("/api/owner/refused", { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: Number(b.dataset.odRefused), book: b.dataset.odBook }) });
    const got = await r.json().catch(() => ({}));
    if (typeof tfToast === "function") {
      tfToast(!r.ok ? (got.error || "That did not go through.")
        : got.pair ? `Kept: ${got.book} won’t take ${got.pair}. Every ticket says so from the next build.`
          : `Kept. A ${got.legs}-leg ticket can’t say which two legs ${got.book} refused: press it on a two-leg ticket to name the pair.`);
    }
  } catch (e) { /* the next press retries */ }
  b.disabled = false;
}

async function odQuote(f) {
  const btn = f.querySelector("button");
  const price = ((f.querySelector("[name=price]") || {}).value || "").trim();
  const book = (f.querySelector("[name=book]") || {}).value || "fanduel";
  if (!price) {
    if (typeof tfToast === "function") tfToast("Type the book’s price, with its sign (+450).");
    return;
  }
  if (btn) btn.disabled = true;
  try {
    const r = await fetch("/api/owner/quote", { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: Number(f.dataset.odQuote), price, book }) });
    const got = await r.json().catch(() => ({}));
    if (!r.ok) {
      if (btn) btn.disabled = false;
      if (typeof tfToast === "function") tfToast(got.error || "That did not go through.");
      return;
    }
    if (typeof tfToast === "function") {
      tfToast(got.boosted ? "Saved. It pays more than its legs do apart: a boost, or a typo?" : "Saved.");
    }
    if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
    odFill();
  } catch (e) {
    if (btn) btn.disabled = false;
  }
}

const OD_LANES = { harvest: "The closing-price harvest", slips: "Slip checks", other: "Other calls" };
function odHealthHTML(h) {
  if (!h || h.error) return odCard("The site's health", odErr(h));
  const stale = Object.entries(h.stale || {});
  // Each board's age; a league with no games on its scoreboard is resting, not late.
  const resting = new Set(h.resting || []);
  const boards = Object.entries(h.boards || {}).map(([k, v]) => `<span class="od-pill${resting.has(k) ? " rest" : v > 3 ? " warn" : ""}">${
    escapeHtml(OD_LEAGUES[k] || k)} ${resting.has(k) ? "resting" : v < 1 ? `${Math.round(v * 60)} min` : `${v} h`}</span>`).join("");
  const u = h.update || null;
  const o = h.odds || null;
  const crashes = (h.crash_top || []).map((c) => `<li class="od-mono">×${c.n} ${escapeHtml(c.m)}</li>`).join("");
  // The site's own record of what broke inside it (engine/bugscan.record_server).
  const own = (h.server_top || []).map((c) => `<li class="od-mono">×${c.n} ${escapeHtml(c.m)}${
    c.src ? ` · ${escapeHtml(c.src)}` : ""}</li>`).join("");
  return odCard("The site's health", `<div class="od-tiles${h.server_errors != null ? " four" : ""}">${odTile(odN(h.crashes), "Crashes, 24 h", h.crashes ? "warn" : "good")}${
    h.server_errors != null ? odTile(odN(h.server_errors), "Server errors, 24 h", h.server_errors ? "warn" : "good") : ""}${
    odTile(odN((h.builds_warned || []).length), "Builds warned", (h.builds_warned || []).length ? "warn" : "good")}${
    odTile(odN(stale.length), "Boards stale", stale.length ? "bad" : "good")}</div>
    ${boards ? `<div class="od-pills" aria-label="How old each board is">${boards}</div>` : ""}
    <ul class="od-list">${odRow("Last update", u ? `${u.ok === false ? "failed" : "ok"}${u.at ? ` · ${escapeHtml(String(u.at).replace("T", " "))}` : ""}` : "—", u && u.ok === false ? "bad" : "")}${
      odRow("Running version", escapeHtml(h.commit || (u && u.commit) || "—"))}${
      odRow("Bets last graded", odAgo(h.settled_ago_s))}${
      o ? odRow("Odds credits left this month", `${odN(o.remaining)} · ${odN(o.per_day)} a day for ${odN(o.days_left)} days`, o.remaining < 2000 ? "warn" : "") : ""}${
      Array.isArray(h.odds_by) ? h.odds_by.map((x) => odRow(`&nbsp;&nbsp;${escapeHtml(OD_LANES[x.lane] || OD_LEAGUES[x.lane] || x.lane)}`,
        `${odN(x.today)} today · ${odN(x.month)} this month`)).join("") : ""}${
      h.disk ? odRow("Disk", `${h.disk.free_gb} GB free · ${h.disk.used_pct}% used`, h.disk.used_pct > 90 ? "bad" : h.disk.used_pct > 80 ? "warn" : "") : ""}${
      (h.builds_warned || []).length ? odRow("Builds with warnings", escapeHtml(h.builds_warned.join(", ")), "warn") : ""}</ul>
    ${u && u.note ? `<p class="od-note od-mono">${escapeHtml(u.note)}</p>` : ""}
    ${crashes ? `<ul class="od-crash">${crashes}</ul>` : ""}
    ${own ? `<p class="od-note">Inside the site, the commonest:</p><ul class="od-crash">${own}</ul>` : ""}`);
}

/* THE WEEKLY JOBS (engine/ownerdesk.weekly): each one's last run, the deep
   refit's round, and the date each sport's Lab numbers are from. What the
   public heartbeat said in a line of JSON, on the phone in words. */
const OD_JOBS = { deepfit: "The deep refit", lab: "The Lab’s replay", boardlearn: "Board learning",
  inventionfit: "The inventions’ fit", bugscan: "The bug scan", backupzip: "The weekly zip",
  lineup: "The lineup check", posspread: "Position spreads", scouthist: "Scout history",
  basefit: "An ordinary game, by league", qblean: "Quarterbacks’ favorite targets", chemfit: "Quarterback and catcher pairs",
  nhlattempts: "Hockey shots off attempts", nhlmatchups: "Hockey line matchups", rankfit: "How well each market sorts" };
const OD_PIECES = { yardage_mixture: "yardage shapes", td_scale: "touchdown scale", touchdowns: "touchdowns",
  cfb_touchdowns: "college touchdowns", nfl_props: "NFL book-line props", ladder: "the grade ladder",
  nba_rules: "NBA rotation rules", nba_vacancy: "NBA minutes left open", nba_rates: "NBA rates", nba_spread: "NBA spread" };
const odPiece = (k) => escapeHtml(OD_PIECES[k] || OD_LEAGUES[k] || k);
// The box writes its jobs' times as its own wall clock (Eastern, no zone in
// the text): read them as written, never through the browser's zone.
const OD_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
function odWhen(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(String(iso || ""));
  if (!m) return iso ? escapeHtml(String(iso)) : "—";
  const h = Number(m[4]);
  return `${Number(m[3])} ${OD_MONTHS[Number(m[2]) - 1] || ""} ${h % 12 || 12}:${m[5]}${h >= 12 ? "pm" : "am"} ET`;
}
function odJobState(j) {
  const m = j.minutes == null ? null : Number(j.minutes);
  const took = m == null ? "" : m < 1 ? " in under a minute" : ` in ${odN(m)} min`;
  if (j.running) return [`running since ${odWhen(j.started)}`, "warn"];
  if (j.cut_off) return [`cut off after ${odN(m)} min`, "bad"];
  if (j.exit != null && Number(j.exit) !== 0) return [`failed (exit ${escapeHtml(String(j.exit))})`, "bad"];
  return [j.ended ? `finished${took}` : "—", j.ended ? "good" : "mute"];
}
function odWeeklyHTML(w, day) {
  const title = "Weekly jobs";
  if (!w || w.error) return odCard(title, odErr(w));
  const jobs = (w.jobs || []).map((j) => {
    const [state, tone] = odJobState(j);
    return `${odRow(`${escapeHtml(OD_JOBS[j.job] || j.job)} · ${odWhen(j.started)}`, state, tone)}${
      j.last ? `<li class="od-last"><span class="od-mono">${escapeHtml(j.last)}</span></li>` : ""}`;
  }).join("");
  const dp = w.deep || null;
  const deep = dp ? `<ul class="od-list">${odRow(`The deep refit’s round of ${escapeHtml(dp.round || "—")}`,
      (dp.left || []).length ? `${odN(dp.left.length)} still owed` : "complete", (dp.left || []).length ? "warn" : "good")}${
      (dp.done || []).length ? odRow("Done this round", dp.done.map(odPiece).join(", ")) : ""}${
      (dp.left || []).length ? odRow("Still owed", dp.left.map(odPiece).join(", ")) : ""}${
      (dp.resting || []).length ? odRow("At rest (out of season)", dp.resting.map(odPiece).join(", "), "mute") : ""}${
      (dp.part_way || []).length ? odRow("Part-way", escapeHtml(dp.part_way.join("; ")), "warn") : ""}</ul>` : "";
  const lab = w.lab || null;
  const today = day ? new Date(`${day}T12:00:00`) : new Date();
  const pills = lab ? (lab.sports || []).map((x) => {
    const age = x.replayed ? Math.round((today - new Date(`${x.replayed}T12:00:00`)) / 864e5) : null;
    // A sport at rest keeps its last replay until its season comes near.
    const late = !x.resting && (age == null || age > (lab.every_days || 7) + 1);
    return `<span class="od-pill${late ? " warn" : ""}">${escapeHtml(OD_LEAGUES[x.sport] || x.sport)} ${
      x.replayed ? odWeek(x.replayed) : "never"}${x.resting ? " · at rest" : ""}</span>`;
  }).join("") : "";
  return odCard(title, `<ul class="od-list">${jobs || odRow("No weekly job has run on this box yet", "—", "mute")}</ul>
    ${deep}${pills ? `<p class="od-note">The Lab’s numbers, the date each sport’s are from (replayed every
      ${odN(lab.every_days || 7)} days; amber is late):</p><div class="od-pills" aria-label="The Lab’s date per sport">${pills}</div>` : ""}
    <p class="od-note">Each runs beside the boards with an hour; one cut off picks up where it stopped on its next run.
      The last line is what the job printed last.</p>`);
}

function odRoomHTML(c) {
  if (!c || c.error) return odCard("The room", odErr(c));
  return odCard("The room", `<ul class="od-list">${odRow("Posts today", odN(c.posts_today))}${odRow("Comments today", odN(c.comments_today))}${
    odRow("Game-chat messages today", odN(c.chat_today))}${odRow("Reports waiting", odN(c.reports_open), c.reports_open ? "warn" : "")}${
    c.push_phones != null ? odRow("Phones with alerts on", odN(c.push_phones)) : ""}</ul>`, `<a class="od-more" href="#feed">Social →</a>`);
}

/* Reports to review: what readers flagged in the feed and the game chat, in
   one queue (engine/ownerdesk.reports). Three reports hide a thing on their
   own until somebody looks; Hide takes it down for everybody, Keep it up
   clears its reports, Restore puts a hidden one back. The words and the
   reasons, never who wrote or who reported. */
const OD_KIND = { post: "Post", comment: "Comment", message: "Game-chat message" };
let _odHidOpen = false;
function odRepHTML(it) {
  const btn = (hide, word, ghost) => `<button type="button" class="btn${ghost ? " ghost" : ""}" data-od-mod="${hide ? 1 : 0}" data-where="${
    escapeAttr(it.where)}" data-kind="${escapeAttr(it.kind)}" data-id="${Number(it.id) || 0}">${word}</button>`;
  const open = it.hidden ? "" : it.kind === "post" ? `<a class="od-more" href="#feed/post/${Number(it.id) || 0}">Open</a>`
    : it.game ? `<a class="od-more" href="#pbp/${escapeAttr(it.game)}">The game</a>` : "";
  const said = `${it.reports ? `${it.reports} report${it.reports === 1 ? "" : "s"}` : "hidden by hand"}${
    (it.reasons || []).length ? ` · ${escapeHtml(it.reasons.join(", "))}` : ""}`;
  return `<li class="od-rep${it.hidden ? " hid" : ""}"><div class="od-rep-t"><b>${OD_KIND[it.kind] || "Item"}</b><span>${said}</span></div>
    <p>${escapeHtml(it.text || "") || `<span class="od-mute">(no words)</span>`}</p>
    <div class="od-rep-acts">${it.hidden ? btn(false, "Restore", true) : `${btn(true, "Hide")}${btn(false, "Keep it up", true)}`}${open}</div></li>`;
}

function odReportsHTML(r) {
  if (!r || r.error) return odCard("Reports to review", odErr(r));
  const open = (r.open || []).map(odRepHTML).join("");
  const hid = (r.hidden || []).map(odRepHTML).join("");
  const more = (n, shown) => (n > shown ? `<p class="od-note">The ${shown} most reported of ${odN(n)}; the rest show as these clear.</p>` : "");
  return odCard(`Reports to review${r.open_n ? ` <span class="od-count">${odN(r.open_n)}</span>` : ""}`,
    `${open ? `<ul class="od-reps">${open}</ul>${more(r.open_n, (r.open || []).length)}`
      : `<p class="od-note">Nothing waiting. Three reports take a post, comment or chat message down on their own until you look at it here.</p>`}
    ${hid ? `<details class="od-hid"${_odHidOpen ? " open" : ""}><summary>Hidden from everybody · ${odN(r.hidden_n)}</summary><ul class="od-reps">${hid}</ul></details>` : ""}`);
}

async function odMod(b) {
  b.disabled = true;
  try {
    const r = await fetch("/api/owner/hide", { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ where: b.dataset.where, kind: b.dataset.kind, id: Number(b.dataset.id), hidden: b.dataset.odMod === "1" }) });
    const got = await r.json().catch(() => ({}));
    if (!r.ok) {
      b.disabled = false;
      if (typeof tfToast === "function") tfToast(got.error || "That did not go through.");
      return;
    }
    if (typeof tfToast === "function") tfToast(b.dataset.odMod === "1" ? "Hidden for everybody." : "Up, and its reports cleared.");
    odFill();
  } catch (e) {
    b.disabled = false;
  }
}

/* ACCOUNTS — find any account and act on it (engine/owneraccounts). Ethan,
   2026-11-02: "I also want more access and stuff to be able to do to
   people's accounts". The one card on the desk that names a member: search
   by email, username or account number; an account's card says how it signs
   in, where its membership stands (trial had or not, Stripe's customer
   linked), free access and suspension; and its buttons give or end free
   access, sign it out everywhere, suspend it or lift that, reset a username,
   or delete it (typing its email). Suspend and delete are refused while
   Stripe can still charge the account. Every action is written down: the
   account's own lines on its card, and the latest on the card with no
   account open. The card keeps its own state, so the desk's minute redraw
   leaves a search and an open account where they were. */
const OA_GRANTS = [[7, "7 days"], [30, "30 days"], [90, "90 days"], [180, "6 months"], [366, "A year"]];
const OA_WORDS = { grant: "Gave free access", ungrant: "Ended free access", signout: "Signed out everywhere",
  suspend: "Suspended", unsuspend: "Lifted the suspension", rename: "Reset the username", delete: "Deleted",
  verify: "Gave the verified badge", unverify: "Took the badge off", mine: "Left out of the counts", unmine: "Back in the counts" };
const OA_STATUS = { active: ["Paying", "good"], trialing: ["On a trial", "good"], past_due: ["Payment failed", "warn"],
  unpaid: ["Unpaid", "warn"], canceled: ["Cancelled", "rest"], none: ["No plan", "rest"], incomplete: ["Never finished", "rest"],
  paused: ["Paused", "rest"] };
const _oa = { q: "", list: null, card: null, recent: null, busy: false, said: "", armed: "",
  // The desk's list as last sent, what a search found past its end, the ones ticked, and the panel over the bar.
  acc: null, more: null, sel: new Set(), ask: "", days: 30, typed: "", out: null, at: null,
  // Who has been opened or found since the page loaded, as rows: by number alone, the only ones that can be chosen.
  known: new Map() };
let _oaArmTimer = null;

const oaDay = (t) => (t ? new Date(Number(t) * 1000).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "—");
function oaChip(st, entitled, suspended) {
  if (suspended) return `<span class="od-pill warn">Suspended</span>`;
  const [w, tone] = OA_STATUS[st] || [st || "No plan", "rest"];
  return `<span class="od-pill${tone === "good" ? "" : ` ${tone}`}">${escapeHtml(entitled && st === "none" ? "Free access" : w)}</span>`;
}

function oaLogHTML(rows, withWho) {
  if (!rows || !rows.length) return `<p class="od-note">Nothing done from the desk yet.</p>`;
  return `<ul class="oa-log">${rows.map((r) => `<li><b>${escapeHtml(OA_WORDS[r.action] || r.action)}</b>${
    withWho ? ` · ${r.gone ? `account ${Number(r.id) || 0} <span class="od-mute">(deleted)</span>`
      : `<button type="button" class="oa-link" data-oa-open="${Number(r.id) || 0}">${escapeHtml(r.who || `account ${r.id}`)}</button>`}` : ""}${
    r.detail ? ` <span class="od-mute">· ${escapeHtml(r.detail)}</span>` : ""}<span class="oa-log-at">${escapeHtml(oaDay(r.at))}</span></li>`).join("")}</ul>`;
}

function oaArmBtn(key, word, again, cls) {
  const armed = _oa.armed === key;
  return `<button type="button" class="btn${cls ? ` ${cls}` : ""}${armed ? " oa-armed" : ""}" data-oa-act="${key}" data-oa-arm="1">${
    armed ? again : word}</button>`;
}

/* Opened from the list, the next one is a tap away: the list as it is
   filtered and ordered now, so all the new ones, or everybody whose payment
   failed, can be looked through without going back each time. */
function oaStepHTML(id) {
  const list = _oa.list || oaShown(), at = list.findIndex((a) => Number(a.id) === Number(id));
  if (at < 0 || list.length < 2) return "";
  const go = (a, word, sign) => (a ? `<button type="button" class="oa-go" data-oa-open="${Number(a.id) || 0}" aria-label="${word}">${sign}</button>`
    : `<span class="oa-go off" aria-hidden="true">${sign}</span>`);
  return `<span class="oa-step">${go(list[at - 1], "The account before", "‹")}<span>${odN(at + 1)} of ${odN(list.length)}</span>${
    go(list[at + 1], "The next account", "›")}</span>`;
}
/* An account that is open, kept as a row of the list as well: who it is and what may be done to it. */
function oaSee(c) {
  const m = c.membership || {}, id = Number(c.id) || 0;
  _oa.card = c;
  _oa.known.set(id, { id, handle: c.handle || "", who: c.who || "", name: c.name || "", phone: !!c.phone_account, verified: !!c.verified,
    own: !!(c.own || c.site_account), suspended: !!c.suspended, charges: !!m.charges, given: !!c.grant });
}
/* Its tick, where who it is can be read, and the way to what the ones chosen
   are for. The bar itself waits in the list, so no button here is ever about
   anybody but the account that is open. */
function oaChooseHTML(c) {
  const id = Number(c.id) || 0, on = _oa.sel.has(id), n = oaChosen().length;
  if (c.own || c.site_account) return "";
  return `<div class="oa-choose" id="oa-choose"><label class="oa-tick oa-tick-all"><input type="checkbox" data-oa-pick="${id}"${on ? " checked" : ""}>
    <span>${on ? "Chosen" : "Choose it"}</span></label>${n ? `<button type="button" class="oa-link" data-oa-back="1">${oaCount(n)} chosen: do one thing to ${
    n === 1 ? "it" : "all of them"}</button>` : `<span class="od-mute">to do one thing to several at once</span>`}</div>`;
}
function oaCardHTML(c) {
  const m = c.membership || {};
  const [stWord] = OA_STATUS[m.status] || [m.status || "No plan"];
  const ends = m.period_end ? ` · ${m.cancel_at_end || m.status === "canceled" ? "ends" : "renews"} ${oaDay(m.period_end)}` : "";
  const plan = `${escapeHtml(m.entitled || m.status !== "none" ? stWord : "No plan")}${m.plan_name ? ` · ${escapeHtml(m.plan_name)}` : ""}${
    m.status === "none" ? "" : ends}`;
  const grant = c.grant ? `Until ${oaDay(c.grant)}` : "None";
  const codes = (c.codes && c.codes.codes || []).length ? `${c.codes.codes.length} redeemed${c.codes.active ? `, covered to ${oaDay(c.codes.granted_to)}` : ""}` : "None";
  const blocked = m.charges ? `<p class="od-note">Suspend and Delete wait until Stripe can no longer charge this account: cancel its subscription on Stripe first${
    c.stripe ? ` (<a href="${safeHref(c.stripe)}" target="_blank" rel="noopener">open the customer</a>)` : ""}.</p>` : "";
  const acts = [
    `<form class="oa-grant" id="oa-grant"><label for="oa-days" class="od-sr">How long</label><select id="oa-days">${
      OA_GRANTS.map(([d, w]) => `<option value="${d}"${d === 30 ? " selected" : ""}>${w}</option>`).join("")}</select>
      <button type="submit" class="btn">${c.grant ? "Change free access" : "Give free access"}</button></form>`,
    c.grant ? oaArmBtn("ungrant", "End free access", "Tap again to end it", "ghost") : "",
    oaArmBtn("signout", "Sign out everywhere", "Tap again to sign out", "ghost"),
    c.handle && !c.site_account ? (c.verified ? oaArmBtn("unverify", "Take the badge off", "Tap again to take it off", "ghost")
      : oaArmBtn("verify", "Give the verified badge", "Tap again to give it", "ghost")) : "",
    c.handle ? oaArmBtn("rename", "Reset username", `Tap again: @member${c.id}`, "ghost") : "",
    c.site_account ? "" : c.own ? oaArmBtn("unmine", "Count it again", "Tap again to count it", "ghost")
      : oaArmBtn("mine", "This one is mine", "Tap again: out of the counts", "ghost"),
    c.site_account ? "" : c.suspended ? oaArmBtn("unsuspend", "Lift the suspension", "Tap again to lift it", "ghost")
      : m.charges ? "" : oaArmBtn("suspend", "Suspend", "Tap again to suspend", "oa-warn"),
  ].filter(Boolean).join("");
  const del = c.site_account || m.charges ? "" : `<details class="oa-del"><summary>Delete this account…</summary>
    <form id="oa-delete" autocomplete="off"><p class="od-note">Everything goes: its bets, posts, chat, settings and membership record. It cannot be undone, and the same
      ${c.phone_account ? "number" : "address"} could sign up again — Suspend keeps them out instead.</p>
      <label for="oa-confirm" class="oa-lab">Type its ${c.phone_account ? "phone number" : "email"} to confirm</label>
      <input id="oa-confirm" class="oa-input" type="text" inputmode="${c.phone_account ? "tel" : "email"}" placeholder="${escapeAttr(c.who || "")}">
      <button type="submit" class="btn oa-danger">Delete for good</button></form></details>`;
  return `<div class="oa-top"><button type="button" class="oa-link" data-oa-back="1">← ${_oa.list ? "Results" : "All accounts"}</button>
      ${oaStepHTML(c.id)}</div>
    <h3 class="oa-name">${c.handle ? `@${escapeHtml(c.handle)}` : escapeHtml(c.who || "")} <span class="oa-num">#${Number(c.id) || 0}</span>${c.verified ? ` <span class="od-pill">Verified</span>` : ""} ${
      oaChip(m.status, m.entitled, !!c.suspended)}</h3>${oaChooseHTML(c)}
    <ul class="od-list">${odRow(c.phone_account ? "Phone" : "Email", escapeHtml(c.who || "—"))}${
      c.name ? odRow("Display name", escapeHtml(c.name)) : ""}${
      odRow("Joined", oaDay(c.joined))}${odRow("Last seen", c.seen ? oaDay(c.seen) : "Never")}${c.days ? odRow("Days here, at least", odN(c.days)) : ""}${
      odRow("Signs in with", escapeHtml((c.ways || []).join(", ") || "—"))}${
      odRow("Signed in on", `${odN(c.sessions)} device${c.sessions === 1 ? "" : "s"} · ${odN(c.phones)} phone${c.phones === 1 ? "" : "s"} with alerts`)}${
      odRow("Membership", plan, m.entitled ? "good" : "mute")}${
      odRow("Free trial", m.trial_used ? "Had it — no second trial" : "Never had one", m.trial_used ? "mute" : "")}${
      c.stripe ? odRow("Stripe", `<a href="${safeHref(c.stripe)}" target="_blank" rel="noopener">Open the customer</a>`) : ""}${
      odRow("Free access from the desk", grant, c.grant ? "good" : "mute")}${odRow("Codes", codes, "mute")}${
      c.comped ? odRow("Comp list", "On it — full access", "good") : ""}${
      c.own ? odRow("Yours", "In none of the desk’s numbers", "good") : ""}${
      c.suspended ? odRow("Suspended", `Since ${oaDay(c.suspended)}`, "warn") : ""}</ul>
    ${m.note ? `<p class="oa-says"><b>Its account page says</b> ${escapeHtml(m.note)}</p>` : ""}
    <div class="oa-acts">${acts}</div>${blocked}${del}
    <p class="od-note" id="oa-said" role="status">${escapeHtml(_oa.said || "")}</p>
    <h4 class="wo-h">What the desk has done to it</h4>${oaLogHTML(c.log, false)}`;
}

function oaInner() {
  const names = !!(_oa.acc && _oa.acc.names);
  return `<h2 class="od-h">Accounts</h2>
    <form class="oa-find" id="oa-find" role="search" autocomplete="off">
      <label for="oa-q" class="od-sr">Find an account</label>
      <input id="oa-q" class="oa-input" type="search" enterkeyhint="search" value="${escapeAttr(_oa.q)}" placeholder="${
        names ? "Name, email or number" : "Email, username or number"}">
      <button type="submit" class="btn">Find</button></form><div id="oa-every">${oaListInner()}</div>`;
}
/* Everything under the search: the account that is open, or the list with
   what was done lately and, while any are ticked, the bar. While the list
   is by number alone, a search is the server's and what it found shows. */
function oaListInner() {
  if (_oa.card) return oaCardHTML(_oa.card);
  const found = (_oa.acc && _oa.acc.names) || _oa.list == null ? ""
    : _oa.list.length ? `<ul class="oa-hits">${_oa.list.map((a) => odAcctRow(a, true)).join("")}</ul>`
      : `<p class="od-note">No account matches “${escapeHtml(_oa.q)}”.</p>`;
  return `${oaOutHTML()}<p class="od-note oa-said" id="oa-said" role="status">${escapeHtml(_oa.said || "")}</p>${found}${odEveryHTML()}
    <h4 class="wo-h">Done from the desk lately</h4>${_oa.recent ? oaLogHTML(_oa.recent, true) : `<p class="od-note">Loading…</p>`}${oaBarHTML()}`;
}

function oaDraw() {
  const host = document.getElementById("od-acct");
  if (host) host.innerHTML = oaInner();
}
// What is under the search and not the search itself, so a word being typed keeps its place.
function oaListDraw() {
  const host = document.getElementById("oa-every");
  if (host) { host.innerHTML = oaListInner(); oaSome(host); }
}
/* A tick: its row, "Select all" and the bar, and nothing else, so the list
   keeps its place and the keyboard keeps the box it is on. */
function oaPickDraw() {
  const host = document.getElementById("oa-every");
  if (!host) return;
  const open = document.getElementById("oa-choose");
  if (open) {                                  // an account is open: its own tick, and how many there are now
    open.outerHTML = oaChooseHTML(_oa.card);
    const box = document.querySelector("#oa-choose input");
    if (box) box.focus({ preventScroll: true });
    return;
  }
  host.querySelectorAll("[data-oa-pick]").forEach((el) => {
    el.checked = _oa.sel.has(Number(el.dataset.oaPick));
    el.closest(".oa-row").classList.toggle("on", el.checked);
  });
  oaSome(host);
  const bar = document.getElementById("oa-bar"), html = oaBarHTML();
  if (bar) bar.outerHTML = html;
  else {
    host.insertAdjacentHTML("beforeend", html);
    const now = document.getElementById("oa-bar");
    if (now) now.classList.add("in");          // it rises once, when the first is ticked
  }
}
// "Select all" is ticked when every one is, and half ticked when some are.
function oaSome(host) {
  const box = host.querySelector("[data-oa-all]");
  if (!box) return;
  const free = oaShown().filter((a) => !a.own), n = free.filter((a) => _oa.sel.has(a.id)).length;
  box.checked = n > 0 && n === free.length;
  box.indeterminate = n > 0 && n < free.length;
}

async function oaGet(qs) {
  const r = await fetch(`/api/owner/accounts${qs}`, { credentials: "same-origin", cache: "no-store" });
  const got = await r.json().catch(() => ({}));
  return { ok: r.ok, got };
}

async function oaFind(q, quiet) {
  if (!quiet) {
    _oa.q = String(q || "").trim();
    _oa.card = null;
    _oa.said = "";
  }
  const names = !!(_oa.acc && _oa.acc.names);
  try {
    const { ok, got } = await oaGet(_oa.q && !quiet ? `?q=${encodeURIComponent(_oa.q)}` : "");
    if (!ok) { _oa.said = got.error || "That did not go through."; oaDraw(); return; }
    if (!quiet && names) _oa.more = got.accounts || [];
    if (!quiet && !names) {
      _oa.list = _oa.q ? got.accounts || [] : null;
      (_oa.list || []).forEach((a) => _oa.known.set(a.id, a));
    }
    _oa.recent = got.recent || [];
  } catch (e) {
    _oa.said = "Could not reach the server.";
  }
  if (quiet) oaListDraw(); else oaDraw();
}

async function oaOpen(id) {
  _oa.said = "";
  _oa.armed = "";
  if (!_oa.card) _oa.at = window.scrollY;      // where the list was, for the way back
  try {
    const { ok, got } = await oaGet(`?id=${Number(id) || 0}`);
    if (!ok) { _oa.said = got.error || "That did not go through."; oaDraw(); return; }
    oaSee(got.card);
    _oa.armed = "";                            // a first tap made while it loaded was for the one before
  } catch (e) {
    _oa.said = "Could not reach the server.";
  }
  const went = document.activeElement && document.activeElement.className === "oa-go" ? document.activeElement.getAttribute("aria-label") : "";
  oaDraw();
  const go = went && document.querySelector(`.oa-go[aria-label="${went}"]`);
  if (go) go.focus({ preventScroll: true });
  const host = document.getElementById("od-acct");
  if (host && host.scrollIntoView) host.scrollIntoView({ block: "start", behavior: "smooth" });
}

async function oaAct(action, extra) {
  if (!_oa.card || _oa.busy) return;
  _oa.busy = true;
  _oa.armed = "";
  const id = _oa.card.id;
  try {
    const r = await fetch("/api/owner/account", { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id, action, ...(extra || {}) }) });
    const got = await r.json().catch(() => ({}));
    if (!r.ok) {
      _oa.said = got.error || "That did not go through.";
    } else if (got.deleted) {
      _oa.card = null;
      _oa.sel.delete(id);
      _oa.known.delete(id);
      _oa.list = _oa.list && _oa.list.filter((a) => a.id !== id);
      _oa.said = `Account #${id} is deleted.`;
      if (typeof tfToast === "function") tfToast("Deleted.");
      oaDraw();
      oaFind("", true);
      odFill();
      return;
    } else {
      if (got.card) oaSee(got.card);
      _oa.said = `${OA_WORDS[action] || "Done"}.`;
      if (_oa.list) _oa.list = _oa.list.map((a) => (a.id === id && got.card ? { ...a, handle: got.card.handle,
        suspended: !!got.card.suspended, status: (got.card.membership || {}).status, entitled: !!(got.card.membership || {}).entitled } : a));
      if (typeof tfToast === "function") tfToast(_oa.said);
      odFill();                                // the list behind it says the same when it is shown again
    }
  } catch (e) {
    _oa.said = "Could not reach the server.";
  } finally {
    _oa.busy = false;
  }
  oaDraw();
}

function odSwitchesHTML(sw, al) {
  if (!Array.isArray(sw)) return odCard("Switches", odErr(sw));
  // The desk's own alerts (engine/owneralerts) reach this account's phones.
  const n = al && !al.error ? Number(al.phones) || 0 : null;
  const mine = n == null ? "" : odRow("Problems pushed to this account's phones",
    n ? `On · ${odN(n)} phone${n === 1 ? "" : "s"}` : "No phone yet", n ? "good" : "warn");
  return odCard("Switches", `<ul class="od-list">${sw.map((s) => odRow(escapeHtml(s.name),
    `${s.on ? "On" : "Off"}${s.note ? ` · ${escapeHtml(s.note)}` : ""}`, s.on ? "good" : "mute")).join("")}${mine}</ul>${
    n === 0 ? `<p class="od-note">Sign in to this account on your phone and turn alerts on (the Alerts page): a stale board, grading stopped, the disk filling, a failed update or odds credits running low then reach you, once a day each.</p>` : ""}`);
}

/* What needs the owner now — the same list engine/owneralerts pushes to this
   account's phones, once a day each. Nothing to show when all is well. */
function odNeedsHTML(needs) {
  if (!Array.isArray(needs) || !needs.length) return "";
  return `<section class="od-card od-needs" aria-label="Needs you"><h2 class="od-h">Needs you</h2><ul class="od-need-list">${
    needs.map((p) => `<li><b>${escapeHtml(p.title || "")}</b><span>${escapeHtml(p.body || "")}</span></li>`).join("")}</ul></section>`;
}

/* WHO NEEDS YOU TODAY, out of the list the desk already has: a charge that
   did not go through, a trial in its last three days, a report nobody has
   answered, who joined since your last look. A line is there only when there
   is somebody in it, named as the list names them, with the number the list
   itself gives; a tap goes to them. Your own accounts are never in it. */
const OD_TODAY = ["failing", "ending", "reports", "new"];
function odTodayHTML(d) {
  const acc = _oa.acc || {}, theirs = oaAll().filter((a) => !a.own);
  const line = (key, n, word, who) => (n ? `<li><button type="button" class="od-ask" data-od-today="${key}"><b>${odN(n)}</b><span>${word}${
    who ? `<small>${who}</small>` : ""}</span></button></li>` : "");
  const lines = OD_TODAY.map((key) => {
    if (key === "reports") return line(key, d.reports && d.reports.open_n, "Reports to review", "");
    const [, word, pick] = OD_FILTERS.find((f) => f[0] === key), who = theirs.filter(pick);
    const said = acc.names ? who.slice(0, 3).map((a) => escapeHtml(oaWho(a))).join(", ") + (who.length > 3 ? ` and ${odN(who.length - 3)} more` : "") : "";
    return line(key, who.length, key === "new" ? "New since your last look" : word, said);
  }).join("");
  return lines ? `<section class="od-card" id="od-today" aria-label="Who needs you today"><h2 class="od-h">Who needs you today</h2><ul class="od-asks">${
    lines}</ul></section>` : "";
}

/* A desk of twenty cards is a long way down on a phone: every card by name
   across the top, read off the cards themselves, so a new one is there too.
   The two that say who needs you are the first thing under it already. */
function odJumpHTML(cards) {
  const names = [...cards.matchAll(/<section class="od-card[^>]*><h2 class="od-h">([^<]+)/g)].map((m) => m[1].trim());
  return `<nav class="od-jump" aria-label="Jump to a card">${names.map((w, i) => (/needs you/i.test(w) ? ""
    : `<button type="button" class="od-chip" data-od-jump="${i}">${w}</button>`)).join("")}</nav>`;
}
const odCards = () => [...document.getElementById("owner-body").querySelectorAll(".od-card")];
function odGoTo(card) {
  const behavior = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
  if (card === "top") window.scrollTo({ top: 0, behavior });
  else if (card && card.scrollIntoView) card.scrollIntoView({ block: "start", behavior });
}

/* The one tool that reaches everybody: a notice across the top of every page. */
function odNoticeHTML(n) {
  const on = n && n.text;
  const until = on && n.until ? (typeof tzTime === "function" ? tzTime(n.until * 1000, { weekday: "short", hour: "numeric", minute: "2-digit" }) : "") : "";
  return odCard("A notice to everybody", `${on ? `<div class="od-live ${escapeAttr(n.tone || "info")}"><b>Up now</b> ${escapeHtml(n.text)}${
    until ? ` <span class="od-mute">· until ${escapeHtml(until)}</span>` : ""}</div>` : `<p class="od-note">No notice up. Write one and it shows across the top of every page until it runs out or you take it down; anybody can close it for themselves.</p>`}
    <form class="od-form" id="od-notice" autocomplete="off">
      <label for="od-text" class="od-sr">The notice</label>
      <textarea id="od-text" maxlength="200" rows="2" placeholder="Tonight's picks are late — the odds feed is down."></textarea>
      <div class="od-form-row">
        <select id="od-hours" aria-label="How long it stays up">${OD_HOURS.map(([h, w]) => `<option value="${h}"${h === 24 ? " selected" : ""}>${w}</option>`).join("")}</select>
        <select id="od-tone" aria-label="How it looks"><option value="info">News</option><option value="warn">Heads up</option><option value="good">Good news</option></select>
        <button type="submit" class="btn">Put it up</button>
        ${on ? `<button type="button" class="btn ghost" id="od-clear">Take it down</button>` : ""}
      </div>
      <p class="od-note" id="od-said" role="status"></p>
    </form>`);
}

/* THE SOCIAL KIT (docs/IDEAS.md idea 13, 9 December 2026; the audit's section 9: "POTD cards, win cards and weekly
   recaps rendered in Night Form for Instagram (@Zenos_props, branded Qellys Book, signed as Zeno). Reel covers brand
   the series and never show the picks.")

   Pictures drawn on this phone and handed to its share sheet (app.js exportCard), in the cards' own Night Form (app.js
   cardFont, cardSerif, CARD_INK, CARD_BRAND, the plate's double frame): a league's Pick of the Day tonight, a pick that
   won on the record's latest night, and the record's week book by book, each a 4:5 post; and a reel cover, 9:16, that
   names the series and the date and never a pick, its words inside the square the grid crops a cover to. Every number
   is the record's own, at the price taken, dated; the week carries every book, the ones that lost too, units first
   (each book on its own: the Most Likely list sits inside the board's tiers, so they are never added up). Nothing is
   sent anywhere: the owner posts it. */
const SK_POST = [1080, 1350], SK_REEL = [1080, 1920];
const SK_HANDLE = "@Zenos_props";
const SK_SERIES = { potd: "Pick of the Day", wins: "Last night", week: "The week" };
const SK_CLAIM = "Journaled at the price taken · graded in public";
//: The week's books in the Record page's own words (js/record.js WK_BOOK).
const SK_BOOK = { "Most Likely": "Most Likely list", "The one board": "Most Likely board" };
let _sk = { kind: "", items: [], said: "" };

const skOdds = (o) => { const n = Number(o); return Number.isFinite(n) && n ? (n > 0 ? `+${n}` : `−${Math.abs(n)}`) : ""; };
const skU = (u) => `${u > 0 ? "+" : u < 0 ? "−" : ""}${Math.abs(Number(u) || 0).toFixed(2)}u`;
const skPct = (v) => (v == null ? "" : `${Math.round(Number(v) * 100)}%`);
const skLeague = (s) => OD_LEAGUES[s] || String(s || "").toUpperCase();
const skPlain = (html) => String(html == null ? "" : html).replace(/<[^>]*>/g, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
  .replace(/&quot;/g, "\"").replace(/&#39;/g, "'").replace(/&amp;/g, "&").replace(/\s+/g, " ").trim();
function skDay(iso, long) {
  const s = String(iso || ""), wk = /^\d{4}-W(\d{1,2})$/.exec(s);
  if (wk) return wk[1] > 18 ? nflWeek(wk[1]) : `Week ${Number(wk[1])}`;
  if (!/^\d{4}-\d{2}-\d{2}/.test(s)) return "";
  return new Date(`${s.slice(0, 10)}T12:00:00`).toLocaleDateString("en-US", long
    ? { weekday: "long", month: "long", day: "numeric" } : { month: "short", day: "numeric" });
}

/* A league's card from the day's top-pick file, as a picture's words; null for a card that is not a bet. */
function skPotdData(card, sport) {
  const pick = (card || {}).pick, call = String(((card || {}).verdict || {}).call || "bet");
  if (!pick || typeof pick !== "object" || String(pick.below_bar || "").trim() || call !== "bet") return null;
  const bet = skPlain(potdBetText(pick, sport, card.marks || null));
  const who = pick.player && !["moneyline", "spread", "team_total", "total"].includes(String(pick.market || ""))
    ? String(pick.player) : "";
  const facts = [];
  if (pick.fair_prob != null && pick.evidence !== "model") facts.push(["Fair", skPct(pick.fair_prob)]);
  if (pick.price_implied != null) facts.push(["Implied", skPct(pick.price_implied)]);
  const res = card.result;
  if (res && ["won", "lost", "push"].includes(res.status)) {
    facts.push(["Result", res.status === "push" ? "Push" : `${res.status === "won" ? "Won" : "Lost"} ${skU(res.units)}`,
                res.status === "won" ? "good" : res.status === "lost" ? "bad" : ""]);
  }
  return { series: "potd", eyebrow: [skLeague(sport), SK_SERIES.potd, skDay(card.date)].filter(Boolean).join(" · "),
           title: who || bet, pick: who && bet.startsWith(who) ? bet.slice(who.length).trim() : who ? bet : "",
           price: [skOdds(pick.odds), pick.book || ""].filter(Boolean).join(" · "), facts };
}

/* The won picks of the record's latest night (the edge board's and the Pick of the Day's), the biggest first; an NFL
   week stands for its night only when no dated night is there. */
function skWins(rec) {
  const rows = [...((rec || {}).recent || []), ...((rec || {}).potd_recent || [])]
    .filter((r) => r && r.status === "won" && r.player);
  const day = (r) => String(r.day || r.date || "");        // an NFL row's own day, beside the week it is filed under
  const dated = rows.filter((r) => /^\d{4}-\d{2}-\d{2}/.test(day(r)));
  const pool = dated.length ? dated : rows;
  const last = pool.map(day).sort().pop();
  const seen = new Set();
  return pool.filter((r) => day(r) === last)
    .filter((r) => { const k = `${r.sport}|${r.player}|${r.market}|${r.side}|${r.line}`; return !seen.has(k) && seen.add(k); })
    .sort((a, b) => (Number(b.pnl_units) || 0) - (Number(a.pnl_units) || 0)).slice(0, 8);
}
function skWinData(r) {
  // A team's bet in the Pick of the Day's own words (app.js potdBetText): the journal's "GB" or "CAR -2.5" is no name.
  const team = ["moneyline", "spread", "team_total", "total"].includes(String(r.market || ""));
  const side = String(r.side || "").toLowerCase();
  const pick = team ? "" : `${side === "over" ? "Over" : side === "under" ? "Under" : ""} ${r.line ?? ""} ${marketWord(r.market)}`;
  const graded = r.grade === "Pick of the Day" ? SK_SERIES.potd : "";
  return { series: "wins", eyebrow: [skLeague(r.sport), graded, skDay(r.day || r.date)].filter(Boolean).join(" · "),
           title: team ? skPlain(potdBetText({ ...r, market_label: marketWord(r.market) }, r.sport, null)) : String(r.player),
           pick: pick.replace(/\s+/g, " ").trim(), price: skOdds(r.odds), won: skU(r.pnl_units) };
}

/* The record's week (engine/recap), every book that settled a pick, the losing ones too. */
function skWeekData(rec) {
  const w = (rec || {}).weekly_recap || {};
  const books = (w.books || []).filter((b) => b && (b.w + b.l + (b.p || 0)) > 0).map((b) => ({
    name: SK_BOOK[b.book] || String(b.book || ""), units: Number(b.units) || 0,
    line: `${b.w}–${b.l}${b.p ? `–${b.p}` : ""}${b.hit != null ? ` · hit ${skPct(b.hit)}` : ""}${b.claimed != null
      ? ` · we said ${skPct(b.claimed)}` : ""}` }));
  if (!books.length || !w.from) return null;
  return { series: "week", eyebrow: `${SK_SERIES.week} · ${skDay(w.from)} – ${skDay(w.to)}`, title: SK_SERIES.week, books };
}

/* The plate, at any size: the stage's lamp, the double frame and its corner ticks (app.js cardStage, at 1200 x 630). */
function skStage(x, W, H) {
  x.fillStyle = "#0A0805";
  x.fillRect(0, 0, W, H);
  const glow = x.createRadialGradient(W * 0.3, H * 0.22, 40, W * 0.3, H * 0.22, H * 0.9);
  glow.addColorStop(0, "rgba(255,176,0,.14)");
  glow.addColorStop(1, "rgba(255,176,0,0)");
  x.fillStyle = glow;
  x.fillRect(0, 0, W, H);
  x.strokeStyle = "rgba(255,176,0,.22)";
  x.lineWidth = 2;
  x.strokeRect(1, 1, W - 2, H - 2);
  x.strokeStyle = "rgba(255,176,0,.5)";
  x.lineWidth = 1.5;
  x.strokeRect(22.5, 22.5, W - 45, H - 45);
  x.strokeStyle = "rgba(255,176,0,.8)";
  x.lineWidth = 2;
  [[22.5, 22.5, 1, 1], [W - 22.5, 22.5, -1, 1], [22.5, H - 22.5, 1, -1], [W - 22.5, H - 22.5, -1, -1]]
    .forEach(([cx, cy, dx, dy]) => { x.beginPath(); x.moveTo(cx + 20 * dx, cy); x.lineTo(cx, cy); x.lineTo(cx, cy + 20 * dy); x.stroke(); });
}

/* Words that always fit: smaller first, then cut with an ellipsis. */
function skText(x, text, at, size, font, maxW) {
  let s = String(text || ""), px = size[0];
  if (!s) return;
  x.font = font(px);
  while (px > size[1] && x.measureText(s).width > maxW) { px -= 2; x.font = font(px); }
  while (s.length > 1 && x.measureText(s).width > maxW) s = `${s.slice(0, -2).trimEnd()}…`;
  x.fillText(s, at[0], at[1]);
}

function skSign(x, W, y) {
  x.textAlign = "left";
  x.fillStyle = CARD_BRAND;
  skText(x, "— Zeno", [72, y], [58, 58], (px) => `italic ${cardSerif(px, 700)}`, W / 2 - 80);
  x.textAlign = "right";
  x.fillStyle = "rgba(232,228,217,.7)";
  skText(x, SK_HANDLE, [W - 72, y], [34, 26], (px) => cardFont(px, 600), W / 2 - 80);
}
function skFoot(x, W, H) {
  x.strokeStyle = "rgba(232,228,217,.12)";
  x.lineWidth = 1;
  x.beginPath();
  x.moveTo(72, H - 118.5);
  x.lineTo(W - 72, H - 118.5);
  x.stroke();
  x.textAlign = "left";
  x.fillStyle = "rgba(232,228,217,.45)";
  skText(x, SK_CLAIM, [72, H - 70], [24, 18], (px) => cardFont(px, 400), W - 144 - 300);
  x.textAlign = "right";
  x.fillStyle = "rgba(255,176,0,.85)";
  skText(x, "qellysbook.com", [W - 72, H - 70], [28, 22], (px) => cardFont(px, 600), 280);
}
function skMast(x, W, logo, y) {
  if (logo) x.drawImage(logo, 72, y - 62, 84, 84);
  x.textAlign = "left";
  x.letterSpacing = "8px";
  x.fillStyle = CARD_BRAND;
  skText(x, "QELLYS BOOK", [logo ? 178 : 72, y], [36, 28], (px) => cardFont(px, 800), W - 260);
  x.letterSpacing = "0px";
}

/* A 4:5 post: the Pick of the Day, a win, or the week. */
async function skPostCanvas(d) {
  const [W, H] = SK_POST;
  const c = document.createElement("canvas");
  c.width = W; c.height = H;
  const x = c.getContext("2d");
  if (!x) return null;
  try { if (document.fonts && document.fonts.ready) await document.fonts.ready; } catch (e) { /* the fallback draws */ }
  skStage(x, W, H);
  skMast(x, W, await _cardImage("logo-qb.png", false), 140);
  x.textAlign = "left";
  x.letterSpacing = "3px";
  x.fillStyle = "rgba(232,228,217,.55)";
  skText(x, d.eyebrow.toUpperCase(), [72, 250], [26, 20], (px) => cardFont(px, 600), W - 144);
  x.letterSpacing = "0px";
  x.fillStyle = "#F4F0E6";
  skText(x, d.title, [72, 370], [96, 52], (px) => cardSerif(px, 700), W - 144);
  x.fillStyle = CARD_BRAND;
  x.fillRect(74, 402, 96, 4);
  if (d.series === "week") {
    d.books.slice(0, 5).forEach((b, i) => {
      const y = 520 + i * 128;
      x.textAlign = "left";
      x.fillStyle = CARD_INK;
      skText(x, b.name, [72, y], [40, 28], (px) => cardFont(px, 700), W - 144 - 330);
      x.fillStyle = "rgba(232,228,217,.55)";
      skText(x, b.line, [72, y + 44], [26, 20], (px) => cardFont(px, 500), W - 144 - 330);
      x.textAlign = "right";
      x.fillStyle = b.units > 0 ? CARD_GOOD : b.units < 0 ? CARD_BAD : CARD_INK;
      skText(x, skU(b.units), [W - 72, y + 22], [64, 40], (px) => cardFont(px, 800), 320);
    });
  } else {
    x.textAlign = "left";
    x.fillStyle = CARD_BRAND;
    skText(x, d.pick, [72, 500], [62, 34], (px) => cardFont(px, 700), W - 144);
    if (d.price) {
      x.font = cardFont(40, 700);
      const pw = Math.min(W - 144, x.measureText(d.price).width + 64);
      _cardRR(x, 72, 548, pw, 70, 35);
      x.fillStyle = "rgba(255,176,0,.1)";
      x.fill();
      x.strokeStyle = "rgba(255,176,0,.45)";
      x.lineWidth = 1.5;
      x.stroke();
      x.fillStyle = CARD_INK;
      skText(x, d.price, [104, 597], [40, 28], (px) => cardFont(px, 700), pw - 64);
    }
    if (d.won) {
      x.fillStyle = CARD_GOOD;
      skText(x, "WON", [72, 820], [150, 150], (px) => cardSerif(px, 700), W - 144);
      skText(x, `${d.won} at the price taken`, [72, 900], [44, 30], (px) => cardFont(px, 700), W - 144);
    }
    (d.facts || []).filter(([, v]) => v).slice(0, 3).forEach(([k, v, tone], i) => {
      const fx = 72 + i * 320;
      x.textAlign = "left";
      x.letterSpacing = "2.5px";
      x.fillStyle = "rgba(232,228,217,.42)";
      skText(x, k.toUpperCase(), [fx, 740], [24, 20], (px) => cardFont(px, 600), 290);
      x.letterSpacing = "0px";
      x.fillStyle = tone === "good" ? CARD_GOOD : tone === "bad" ? CARD_BAD : CARD_INK;
      skText(x, v, [fx, 800], [52, 32], (px) => cardFont(px, 700), 290);
    });
  }
  skSign(x, W, H - 190);
  skFoot(x, W, H);
  return c;
}

/* A 9:16 reel cover: the series and the date, never a pick; its words inside the middle square the grid shows. */
async function skReelCanvas(series, day) {
  const [W, H] = SK_REEL;
  const c = document.createElement("canvas");
  c.width = W; c.height = H;
  const x = c.getContext("2d");
  if (!x) return null;
  try { if (document.fonts && document.fonts.ready) await document.fonts.ready; } catch (e) { /* the fallback draws */ }
  skStage(x, W, H);
  const logo = await _cardImage("logo-qb.png", false);
  if (logo) x.drawImage(logo, W / 2 - 66, 520, 132, 132);
  x.textAlign = "center";
  x.letterSpacing = "10px";
  x.fillStyle = CARD_BRAND;
  skText(x, "QELLYS BOOK", [W / 2, 760], [44, 32], (px) => cardFont(px, 800), W - 200);
  x.letterSpacing = "0px";
  x.fillStyle = "#F4F0E6";
  skText(x, SK_SERIES[series] || SK_SERIES.potd, [W / 2, 990], [132, 72], (px) => cardSerif(px, 700), W - 200);
  x.fillStyle = CARD_BRAND;
  x.fillRect(W / 2 - 60, 1040, 120, 4);
  x.fillStyle = CARD_INK;
  skText(x, day, [W / 2, 1140], [46, 32], (px) => cardFont(px, 600), W - 200);
  x.fillStyle = CARD_BRAND;
  skText(x, "with Zeno", [W / 2, 1290], [60, 44], (px) => `italic ${cardSerif(px, 700)}`, W - 200);
  x.fillStyle = "rgba(232,228,217,.7)";
  skText(x, SK_HANDLE, [W / 2, 1370], [38, 28], (px) => cardFont(px, 600), W - 200);
  x.fillStyle = "rgba(255,176,0,.85)";
  skText(x, "qellysbook.com", [W / 2, H - 120], [32, 24], (px) => cardFont(px, 600), W - 200);
  return c;
}

function odKitHTML() {
  const choose = _sk.items.length ? `<div class="od-chips" aria-label="Choose one">${_sk.items.map((it, i) =>
    `<button type="button" class="od-chip" data-sk-pick="${i}">${escapeHtml(it.label)}</button>`).join("")}</div>` : "";
  return odCard("Social kit", `<div class="od-chips">
      <button type="button" class="od-chip" data-sk="potd">Pick of the Day post</button>
      <button type="button" class="od-chip" data-sk="wins">A win from the latest night</button>
      <button type="button" class="od-chip" data-sk="week">The week</button>
      ${Object.entries(SK_SERIES).map(([k, v]) => `<button type="button" class="od-chip" data-sk="reel" data-sk-series="${k
        }">Reel cover: ${escapeHtml(v)}</button>`).join("")}</div>${choose}
    ${_sk.said ? `<p class="od-note" role="status">${escapeHtml(_sk.said)}</p>` : ""}
    <p class="od-note">Instagram posts (4:5) and reel covers (9:16) in the cards’ own look, drawn on this phone and handed to
      its share sheet, branded Qellys Book and signed Zeno, ${SK_HANDLE}. Every number is the record’s, at the price taken,
      with its date; the week shows every book, the ones that lost too. A reel cover names the series, never a pick.</p>`);
}
function skRedraw(said) {
  _sk.said = said || "";
  const host = document.getElementById("owner-body");
  if (host && _odLast) host.innerHTML = odHTML(_odLast);
}
async function skRecord() {
  const res = await (typeof boardFetch === "function" ? boardFetch : fetch)("data/record.json", { cache: "no-cache" });
  const rec = res.ok ? await res.json() : {};
  if (rec && rec.market_words) _marketWords = rec.market_words;
  return rec || {};
}
async function skExport(canvas, name) {
  if (!canvas) return skRedraw("That picture could not be drawn.");
  exportCard(canvas, `${name}-qellysbook.png`, () => {});
}
/* A reel cover needs nothing fetched and is drawn on the tap. The posts read the record or the day's picks first and
   list what they can draw: a phone opens its share sheet only on a fresh tap, and a fetch can outlast the first. */
async function skAsk(b) {
  const kind = b.dataset.sk;
  try {
    if (kind === "reel") {
      const day = skDay(new Date().toLocaleDateString("en-CA"), true);
      return skExport(await skReelCanvas(b.dataset.skSeries, day), `reel-${b.dataset.skSeries}`);
    }
    _sk = { kind, items: [], said: "Reading…" };
    skRedraw(_sk.said);
    let items = [];
    if (kind === "potd") {
      const res = await paidFetch("day_top_pick.json");
      const top = res.ok ? await res.json() : {};
      items = Object.entries((top && top.leagues) || {}).map(([s, card]) => ({ s, d: skPotdData(card, s) }))
        .filter((it) => it.d).map((it) => ({ label: `${skLeague(it.s)}: ${it.d.title}`, d: it.d, name: `potd-${it.s}` }));
    } else {
      const rec = await skRecord();
      const wk = kind === "week" ? skWeekData(rec) : null;
      items = kind === "week" ? (wk ? [{ label: wk.eyebrow, d: wk, name: "the-week" }] : [])
        : skWins(rec).map((r) => ({ label: `${skLeague(r.sport)}: ${r.player} ${skU(r.pnl_units)}`, d: skWinData(r),
                                    name: `win-${r.sport}` }));
    }
    const none = { potd: "No league has a Pick of the Day that is a bet right now.",
                   week: "The record has no week to draw yet.", wins: "No settled win on the record's latest night." };
    _sk = { kind, items, said: items.length ? "Tap one to draw it." : none[kind] || "" };
    return skRedraw(_sk.said);
  } catch (e) {
    _sk = { kind, items: [], said: "" };
    return skRedraw("The kit could not read what it needs. Try again in a minute.");
  }
}
document.addEventListener("click", async (e) => {
  const t = e.target && e.target.closest ? e.target : null;
  const ask = t && t.closest("[data-sk]");
  if (ask) { skAsk(ask); return; }
  const one = t && t.closest("[data-sk-pick]");
  const it = one && _sk.items[Number(one.dataset.skPick)];
  if (it) skExport(await skPostCanvas(it.d), it.name);
});

function odHTML(d) {
  if (d.accounts && d.accounts.list) _oa.acc = d.accounts;      // the Accounts card's list (a section still being added up keeps the last)
  // Reports waiting go near the top; with none they sit beside the room.
  const waiting = !!(d.reports && d.reports.open_n);
  const reps = odReportsHTML(d.reports);
  const cards = `${odNeedsHTML(d.needs)}${odTodayHTML(d)}<section class="od-card od-who" id="od-who" aria-label="Who’s on now">${odWhoInner(d.now)}</section>
    ${odSeenHTML(d.seen)}${odHoursHTML(d.hours, d.prefs)}
    <section class="od-card od-acct" id="od-acct" aria-label="Accounts">${oaInner()}</section>
    ${odNoticeHTML(d.notice)}${waiting ? reps : ""}${odPicksHTML(d.picks)}${odTicketsHTML(d.tickets)}${odSportsHTML(d.sports)}${
      odMoneyHTML(d.money, d.usage, d.accounts, d.trend)}${odUsageHTML(d.usage)}${odRetentionHTML(d.retention)}${
      odAccountsHTML(d.accounts)}
    ${odHealthHTML(d.health)}${odWeeklyHTML(d.weekly, d.day)}${odBackupsHTML(d.health && d.health.backups)}${odSecurityHTML(d.health && d.health.security)}${
      odMailHTML(d.health && d.health.mail)}${odRoomHTML(d.community)}${waiting ? "" : reps}${
      odMorningHTML(d.morning, d.prefs)}${odRunNextHTML(d.run_next)}${odExportsHTML()}${odKitHTML()}${odSwitchesHTML(d.switches, d.alerts)}`;
  return `${odJumpHTML(cards)}${cards}
    <p class="od-foot">Only this account can open this page. Your own accounts, and the phones and computers you are signed in on, are in
      none of its counts. Who’s on now names only the members the Privacy Policy’s notice has reached who left “Show me in Who’s on now”
      on. ${_oa.acc && _oa.acc.names ? "Accounts names everybody who has an account, for support, the Terms and looking after memberships, and shows the rest of an account when you open it;"
        : "Accounts shows who an account is one at a time, for support and the Terms; the list of every account names each by its number alone, and"} everything else here is a count or the business’s own number.</p>
    <button type="button" class="od-chip od-top" data-od-jump="top">Back to the top</button>`;
}

function odSeenDraw() {
  const card = document.getElementById("od-seen");
  if (!card || !_odLast) return;
  // A keyboard stays where it was: on the day, or on the button that asks twice.
  const was = card.contains(document.activeElement) ? document.activeElement.dataset : {};
  card.outerHTML = odSeenHTML(_odLast.seen);
  const back = was.odDay ? `[data-od-day="${was.odDay}"]` : was.odTell ? "[data-od-tell]" : "";
  const el = back && document.querySelector(back);
  if (el) el.focus({ preventScroll: true });
}

const OD_SOON_MS = 2000;
let _odSoon = 0;
let _odAgain = false;

async function odFill() {
  const host = document.getElementById("owner-body");
  if (!host) return;
  if (_odBusy) { _odAgain = true; return; }     // asked for before something just done: read it again after
  // Never redraw over the names an action is about to touch: what was read is what is done.
  if ((_oa.ask || _oa.busy) && _odLast) return;
  // Never redraw over a notice being written, or a search or delete being typed.
  const typing = document.activeElement && document.activeElement.closest &&
    document.activeElement.closest("#od-notice, #od-acct form, #od-acct details[open], #od-quotes form");
  if (typing && _odLast) return;
  _odBusy = true;
  try {
    const r = await fetch("/api/owner/desk", { credentials: "same-origin", cache: "no-store" });
    if (r.status === 404 || r.status === 403 || r.status === 401) {
      host.innerHTML = `<p class="empty">This page is only for the site’s own account.</p>`;
      return;
    }
    const d = await r.json();
    if ((_oa.ask || _oa.busy) && _odLast) return;             // opened while this was on its way
    _odLast = d;
    odLook();
    // The slow cards are on their way (engine/ownerdesk SLOW): ask again in a moment, not in a minute.
    clearTimeout(_odSoon);
    if (d.again) _odSoon = setTimeout(() => { if (state.view === "owner" && document.visibilityState !== "hidden") odFill(); }, OD_SOON_MS);
    host.innerHTML = odHTML(d);
    oaSome(host);
    const sub = document.getElementById("owner-sub");
    if (sub && typeof tzTime === "function") {
      sub.textContent = `updated ${tzTime((d.at || Date.now() / 1000) * 1000, { hour: "numeric", minute: "2-digit" })}`;
    }
  } catch (e) {
    if (!host.querySelector(".od-tiles")) host.innerHTML = `<p class="empty">Could not reach the server. Trying again.</p>`;
  } finally {
    _odBusy = false;
    if (_odAgain) { _odAgain = false; odFill(); }
  }
}

async function odNotice(body) {
  const said = document.getElementById("od-said");
  try {
    const r = await fetch("/api/owner/notice", { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const got = await r.json().catch(() => ({}));
    if (!r.ok) { if (said) said.textContent = got.error || "That did not go through."; return; }
    if (_odLast) _odLast.notice = got.notice || null;
    if (window.qbNotice) qbNotice(got.notice || null);
    else if (got.notice && typeof loadRoom === "function") loadRoom("js/notice.js", "css/notice.css").then(() => window.qbNotice && qbNotice(got.notice));
    document.activeElement && document.activeElement.blur && document.activeElement.blur();
    const host = document.getElementById("owner-body");
    if (host && _odLast) host.innerHTML = odHTML(_odLast);
  } catch (e) {
    if (said) said.textContent = "Could not reach the server.";
  }
}

document.addEventListener("submit", (e) => {
  const f = e.target;
  if (f && f.dataset && f.dataset.odQuote) {
    e.preventDefault();
    odQuote(f);
    return;
  }
  if (f && f.id === "oa-find") {
    e.preventDefault();
    oaFind((document.getElementById("oa-q") || {}).value || "");
    return;
  }
  if (f && f.id === "oa-grant") {
    e.preventDefault();
    oaAct("grant", { days: Number((document.getElementById("oa-days") || {}).value || 30) });
    return;
  }
  if (f && f.id === "oa-delete") {
    e.preventDefault();
    const typed = ((document.getElementById("oa-confirm") || {}).value || "").trim();
    if (!typed) { _oa.said = "Type the account’s email (or phone number) to delete it."; oaDraw(); return; }
    oaAct("delete", { confirm: typed });
    return;
  }
  if (f && f.id === "oa-many-del") { e.preventDefault(); oaMany("delete"); return; }
  if (!e.target || e.target.id !== "od-notice") return;
  e.preventDefault();
  const text = (document.getElementById("od-text") || {}).value || "";
  if (!text.trim()) { const s = document.getElementById("od-said"); if (s) s.textContent = "Write the notice first."; return; }
  odNotice({ text, hours: Number((document.getElementById("od-hours") || {}).value || 24),
             tone: (document.getElementById("od-tone") || {}).value || "info" });
});
document.addEventListener("click", (e) => {
  const t = e.target && e.target.closest ? e.target : null;
  const refused = t && t.closest("[data-od-refused]");
  if (refused && !refused.disabled) { odRefused(refused); return; }
  const open = t && t.closest("[data-oa-open]");
  if (open) { oaOpen(open.dataset.oaOpen); return; }
  if (t && t.closest("[data-oa-back]")) {
    _oa.card = null; _oa.said = ""; _oa.armed = "";
    oaDraw();
    if (_oa.at != null) window.scrollTo(0, _oa.at);
    _oa.at = null;
    // Opened from another card, the list is further down: with some chosen, what to do with them is what was asked for.
    const bar = document.getElementById("oa-bar"), at = bar && bar.getBoundingClientRect();
    if (at && (at.top > window.innerHeight || at.bottom < 0)) odGoTo(document.getElementById("od-acct"));
    if (!_oa.recent) oaFind("", true);
    return;
  }
  const many = t && t.closest("[data-oa-many]");
  if (many) {
    _oa.ask = many.dataset.oaMany; _oa.typed = ""; _oa.out = null;
    oaListDraw();
    const h = document.getElementById("oa-ask-h");
    if (h) h.focus({ preventScroll: true });
    return;
  }
  const go = t && t.closest("[data-oa-go]");
  if (go && !go.disabled) { oaMany(go.dataset.oaGo); return; }
  if (t && t.closest("[data-oa-cancel]")) { oaUnask(); return; }
  if (t && t.closest("[data-oa-none]")) { _oa.sel.clear(); oaUnask(); return; }
  if (t && t.closest("[data-oa-okay]")) { _oa.out = null; oaListDraw(); return; }
  if (t && t.closest("[data-oa-emails]")) { oaCopyEmails(); return; }
  const act = t && t.closest("[data-oa-act]");
  if (act && !act.disabled) {
    // Two taps: the first arms the button for a few seconds, the second acts.
    const key = act.dataset.oaAct;
    if (_oa.armed !== key) {
      _oa.armed = key;
      oaDraw();
      clearTimeout(_oaArmTimer);
      _oaArmTimer = setTimeout(() => { if (_oa.armed === key) { _oa.armed = ""; oaDraw(); } }, 4000);
      return;
    }
    oaAct(key);
    return;
  }
  const jump = t && t.closest("[data-od-jump]");
  if (jump) {
    odGoTo(jump.dataset.odJump === "top" ? "top" : odCards()[Number(jump.dataset.odJump)]);
    return;
  }
  const ask = t && t.closest("[data-od-today]");
  if (ask) {
    const key = ask.dataset.odToday;
    if (key === "reports") { odGoTo(odCards().find((c) => /^\s*Reports to review/.test(c.textContent))); return; }
    _oa.q = "";
    _oa.list = null;
    odShow(key);
    oaDraw();
    odGoTo(document.getElementById("od-acct"));
    return;
  }
  const dayOf = t && t.closest("[data-od-day]");
  if (dayOf) { _odDay = dayOf.dataset.odDay; odSeenDraw(); return; }
  const tell = t && t.closest("[data-od-tell]");
  if (tell) {
    // Emails to members: two taps to start, one to stop.
    const on = tell.dataset.odTell === "1";
    clearTimeout(_odTellTimer);
    if (on && !_odTellArmed) {
      _odTellArmed = true;
      odSeenDraw();
      _odTellTimer = setTimeout(() => { _odTellArmed = false; odSeenDraw(); }, 5000);
      return;
    }
    _odTellArmed = false;
    odPrefSet("tell_seen_days", on).then(() => odFill());
    return;
  }
  const chip = t && t.closest("[data-od-filter]");
  if (chip) { odShow(chip.dataset.odFilter || "all"); return; }
  const cp = t && t.closest("[data-od-copy]");
  if (cp) {
    const done = (word) => { cp.textContent = word; setTimeout(() => { cp.textContent = "Copy"; }, 1600); };
    try {
      navigator.clipboard.writeText(cp.dataset.odCopy).then(() => done("Copied"), () => done("Select it"));
    } catch (err) { done("Select it"); }
    return;
  }
  const mor = t && t.closest("#od-morning");
  if (mor) { odPrefSet("morning", mor.dataset.on !== "1"); return; }
  const pref = t && t.closest("[data-od-pref]");
  if (pref) { odPrefSet(pref.dataset.odPref, pref.dataset.on !== "1"); return; }
  if (e.target && e.target.id === "od-clear") odNotice({ clear: true });
  const b = e.target && e.target.closest && e.target.closest("[data-od-mod]");
  if (b && !b.disabled) odMod(b);
});
// The panel closes on Escape, as it does on Cancel.
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && _oa.ask && !_oa.busy && typeof state !== "undefined" && state.view === "owner") oaUnask(); });
document.addEventListener("change", (e) => {
  const el = e.target;
  if (!el || !el.dataset) return;
  if (el.dataset.oaPick) {
    const id = Number(el.dataset.oaPick);
    if (el.checked) _oa.sel.add(id); else _oa.sel.delete(id);
    oaReady();
    return;
  }
  if (el.dataset.oaAll) {
    oaShown().filter((a) => !a.own).forEach((a) => { if (el.checked) _oa.sel.add(a.id); else _oa.sel.delete(a.id); });
    oaReady();
    return;
  }
  if (el.id === "oa-sort") {
    _odSort = el.value;
    oaListDraw();
    const now = document.getElementById("oa-sort");
    if (now) now.focus({ preventScroll: true });
    return;
  }
  if (el.id === "oa-many-days") _oa.days = Number(el.value) || 30;
});
document.addEventListener("input", (e) => {
  const el = e.target;
  if (!el) return;
  if (el.id === "oa-many-typed") { _oa.typed = el.value; return; }
  // By name, the list answers as it is typed; by number, the server is asked when Find is pressed.
  if (el.id !== "oa-q" || !(_oa.acc && _oa.acc.names)) return;
  _oa.q = el.value.trim();
  _oa.card = null;
  _oa.said = "";
  oaListDraw();
});
// The hidden reports and the rest of the accounts stay open across the minute's redraw.
document.addEventListener("toggle", (e) => {
  if (e.target && e.target.classList && e.target.classList.contains("od-hid")) _odHidOpen = e.target.open;
  if (e.target && e.target.classList && e.target.classList.contains("od-all")) _odAllOpen = e.target.open;
  if (e.target && e.target.classList && e.target.classList.contains("od-tell")) _odTellOpen = e.target.open;
  if (e.target && e.target.classList && e.target.classList.contains("od-hrs-all")) _odHrsOpen = e.target.open;
  if (e.target && e.target.classList && e.target.classList.contains("od-run")) {
    if (!_odRunOpen) {           // the first toggle starts from what is open on the page now
      _odRunOpen = new Set();
      document.querySelectorAll("details.od-run[open]").forEach((d) => _odRunOpen.add(d.dataset.title));
    }
    if (e.target.open) _odRunOpen.add(e.target.dataset.title); else _odRunOpen.delete(e.target.dataset.title);
  }
}, true);

function odTick() {
  clearTimeout(_odTimer);
  _odTimer = setTimeout(() => {
    if (typeof state !== "undefined" && state.view !== "owner") return;
    if (document.visibilityState !== "hidden") odFill();
    odTick();
  }, OD_EVERY_MS);
}

function renderOwner() {
  const host = document.getElementById("owner-body");
  if (!host) return;
  if (!host.firstChild) host.innerHTML = `<p class="empty">Opening the desk…</p>`;
  odLook(true);
  odFill();
  odTick();
  woFill();
  woTick();
  if (!_oa.recent && !_oa.card) oaFind("", true);
}
