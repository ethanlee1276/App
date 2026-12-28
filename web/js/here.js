/* WHO'S ON NOW: this tab's page, for the site owner's view (engine/whoson,
   the Privacy Policy's §2.13). Ethan, 2026-11-01: "lets me see all active
   users ... and what page they are on."

   WHAT IT SAYS, and nothing else: which of our pages this tab shows (the
   page's own name), its league or the game's room on a game page, and a
   random number the tab made up for itself (kept in this tab's session
   storage, gone when the tab closes). It says so when the page changes and
   once a minute while the tab is in front of somebody, and that it is
   leaving when it closes. The server holds the latest for a couple of
   minutes, in memory, and never writes down which page. That a member was
   here today, from when to when, is engine/seendays' own (the same §2.13).

   THE OWNER'S OWN BROWSERS (28 December 2026: "I don't want the logons and
   all that to be tracking me"). The usage counts say nothing of whose they
   are, so the server cannot leave the owner out of them: a browser one of
   the owner's accounts is signed in on keeps a time (qb.own), and until
   then it says nothing to the counts at all (app.js anSend), signed in or
   out. Every visit signed in moves the time on, so a phone the owner used
   once counts again after OWN_DAYS. Signed in, it still says which page it
   has open: the server knows the account and leaves it out of the list.

   Loaded after the first screen (app.js), so it never costs a first paint. */
(function () {
  if (window._qbHere || typeof fetch !== "function") return;
  window._qbHere = true;
  const ROOM = /^(nfl|cfb|nba|wnba|nhl|mlb|cbb)$/;
  let tab = "";
  try { tab = sessionStorage.getItem("qb.tab") || ""; } catch (e) { tab = ""; }
  if (!/^[a-f0-9]{16}$/.test(tab)) {
    const bytes = new Uint8Array(8);
    (window.crypto || {}).getRandomValues ? crypto.getRandomValues(bytes)
      : bytes.forEach((_, i) => { bytes[i] = Math.floor(Math.random() * 256); });
    tab = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
    try { sessionStorage.setItem("qb.tab", tab); } catch (e) { /* this load's number, then */ }
  }
  const where = () => {
    const st = typeof state !== "undefined" ? state : {};
    const view = String(st.view || "recommended");
    const g = view === "pbp" && st.pbp;
    const league = String((g && g.league) || "").toLowerCase();
    const detail = g && ROOM.test(league) && /^[0-9]{1,14}$/.test(String(g.event || ""))
      ? `${league}_${g.event}` : String(st.sport || "").toLowerCase();
    return { view, detail: /^[a-z]{2,8}$|_/.test(detail) ? detail : "" };
  };
  const post = (body) => {
    try {
      fetch("/api/here", { method: "POST", credentials: "same-origin", keepalive: true,
        headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).catch(() => {});
    } catch (e) { /* never worth an error */ }
  };
  // Signed in, said once an hour like "here this hour" and kept beside it
  // (qb.on's third part, which the next hour's own word drops). Its own
  // word: whoever a video sends arrives signed out and joins a minute later.
  let inAt = "";
  const signedIn = () => {
    if (typeof acctSignedIn !== "function" || !_pwStatus || _pwStatus.analytics !== true || !acctSignedIn()) return;
    let on = "";
    try { on = localStorage.getItem(AN_ON_KEY) || ""; } catch (e) { on = ""; }
    const [h, d, was] = (on || _anOn).split("|");
    // Beside this hour's own word and never the last one's: the new hour's is a moment away.
    if (was || inAt === h || h !== new Date().toISOString().slice(0, 13)) return;
    inAt = h;
    try { localStorage.setItem(AN_ON_KEY, `${h}|${d}|in`); } catch (e) { /* this page's memory, then */ }
    anSend("person", "in");
  };
  // One of the owner's accounts: the desk is theirs to open (the server's `whoson`), or the founder's badge.
  const OWN_DAYS = 90;
  const me = () => (typeof _acctUser !== "undefined" && _acctUser && _acctUser.signed_in ? _acctUser : null);
  const ownBrowser = () => {
    const mine = !!(me() && (me().whoson || (me().profile || {}).founder));
    try {
      if (mine) localStorage.setItem("qb.own", String(Date.now() + OWN_DAYS * 864e5));
      return localStorage.getItem("qb.own") > Date.now();
    } catch (e) { return mine; }
  };
  let last = "";
  const tell = (force) => {
    if (document.visibilityState === "hidden") return;
    // The owner signed out on their own browser is no visitor either.
    if (ownBrowser() && !me()) return;
    // Still here as the hour turns: counted once in it (app.js anPerson).
    if (typeof anPerson === "function") { anPerson(); signedIn(); }
    const w = where();
    const key = `${w.view}|${w.detail}`;
    if (!force && key === last) return;
    last = key;
    post({ tab, view: w.view, detail: w.detail });
  };
  // A page changes on the hash; the router has moved by the next moment.
  addEventListener("hashchange", () => setTimeout(() => tell(false), 60));
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") tell(true); });
  setInterval(() => tell(true), 60000);
  // The sign-up stays on its page while it asks for their teams, so nothing above hears it: a look every five seconds,
  // which costs a read of this browser's own storage, and nobody who joins and leaves inside a minute is missed.
  setInterval(() => { if (document.visibilityState !== "hidden") signedIn(); }, 5000);
  addEventListener("pagehide", () => {
    const body = JSON.stringify({ tab, leave: true });
    try {
      if (navigator.sendBeacon && navigator.sendBeacon("/api/here", new Blob([body], { type: "application/json" }))) return;
    } catch (e) { /* the fetch below, then */ }
    post({ tab, leave: true });
  });
  tell(true);
})();
