/* THE SITE MOVES UNDER YOUR FINGER (29 December 2026; the owner: "Better animations, better graphics, better ways the
   site moves and scrolls"). A room of its own, fetched after the first paint by js/washfade.js, so no first visit
   waits on it. Three things, and all only ever answer the reader's own tap:

   THE MARKER GLIDES. In a strip of tabs the chosen one's fill used to go out in one place and come on in another. It
   now travels: a copy of the fill starts where the old choice stood and comes to rest under the new one, beneath the
   words. The strip may be drawn afresh by the tap (most lists here are), so the new choice is looked for on the frames
   after it. The dot under the phone bar's icon travels the same way, whatever opened the page.

   BARS AND RINGS FILL, AND THE RECORD'S LINE DRAWS ITSELF. What a tap brings on to the screen fills to its number
   once, and the Record's chart is drawn from its first day to its last. Never on a live refresh, never while the page
   is being scrolled, and never below the fold: a phone repaints nothing it was not asked for.

   WHAT A TAP OPENS GROWS OUT OF WHAT WAS TAPPED. On a phone and an iPad a card or a row that opens its page sends one
   flat plate from its own place out to the edges of the screen, thinning as it goes, and the page is there under it from
   the first frame. One colour, no picture of either page and no round corner: a phone draws such a plate without keeping
   a picture of it, and a page-sized picture is what it cannot hold (app.js switchView). A computer has its own change of
   page. A day of the Record's calendar opens its picks the same way, in its own panel.

   Transform and opacity alone, but for a ring's stroke (44 px across) and the chart's own edge. A reader who asked for
   less motion gets none. */
const MV_MS = 260, MV_GROW_MS = 300, MV_FILL_MS = 620, MV_LINE_MS = 900, MV_OPEN_MS = 2500, MV_WAIT_FRAMES = 30;
const MV_EASE = "cubic-bezier(.3, .75, .2, 1)";
const MV_CHOSEN = '.active, .on, [aria-selected="true"], [aria-pressed="true"], [aria-current="page"]';
//: What fills, and how: "x" grows from its left edge, "y" stands up from its foot, "ring" is a stroke of its own share of 100, "line" is drawn
//: from left to right. The Record marks its own two (data-mv-line, data-mv-bar): its classes are its sheet's alone
//: (tests/test_a_rooms_styles_are_its_own.py).
const MV_FILLS = [[".bp-ring > circle + circle", "ring"], [".gr-ring > circle + circle", "ring"], [".rpk-ring > circle + circle", "ring"],
                  [".gr-winner-bar > i", "x"], [".gr-glance-bar > i", "x"], [".gr-heat-often > i", "y"], ["[data-mv-bar] > i", "x"],
                  [".rb-bar > i", "x"], [".mk-prog > i", "x"], [".mk-svbar > i", "x"], [".ffp-mbar > i", "x"], [".cp-bar > i", "x"],
                  ["[data-mv-line] > svg", "line"]];
const MV_CLEAR = /^(transparent|rgba\([^)]*,\s*0\))$/;          // a colour that paints nothing
const mvStill = () => document.visibilityState !== "visible"
  || !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

/* ---- a link to another of our pages stays on the page ---- */
/* A visitor from a post arrives with the post's mark in the address (?utm_source=...), and index.html says every link
   starts from "/": "#record" was then another document to the browser, so the first tap loaded the whole site again and
   the mark was gone, and with it which post brought them (app.js anSource). Only while the address has a query, and only
   a plain tap nobody else has answered. */
if (typeof window !== "undefined" && window.addEventListener) window.addEventListener("click", (e) => {
  if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || !location.search) return;
  const a = e.target && e.target.closest ? e.target.closest('a[href^="#"]') : null;
  if (!a || a.target || a.hasAttribute("download")) return;
  e.preventDefault();
  location.hash = a.getAttribute("href");
});

/* ---- the marker ---- */
//: The strip a tap landed in: a row of like buttons with exactly one chosen, else null (a set of separate
//: on-off chips is not a strip, and neither is a lone button).
function mvStrip(row, tag) {
  if (!row || !row.children) return null;
  const like = [...row.children].filter((x) => x.tagName === tag && !x.hidden);
  const on = like.filter((x) => x.matches(MV_CHOSEN));
  return like.length > 1 && on.length === 1 ? { row, tag, on: on[0], at: like.indexOf(on[0]) } : null;
}
//: Where a tab sits inside its strip, by layout: a press that shrinks it for a moment does not count.
function mvPlace(row, el) {
  const own = el.offsetParent === row;
  return { x: el.offsetLeft - (own ? 0 : row.offsetLeft + row.clientLeft), w: el.offsetWidth,
           y: el.offsetTop - (own ? 0 : row.offsetTop + row.clientTop), h: el.offsetHeight };
}
//: The same strip after the tap: itself; the one like it on the page the tap opened (the picks pages carry a switch
//: each); or, drawn afresh, by its place among its like under the nearest thing with a name.
function mvAgain(s) {
  if (s.row.isConnected && s.row.getClientRects().length) return s.row;
  if (s.row.isConnected) return s.kind ? document.querySelector(`.view.active .${CSS.escape(s.kind)}`) : null;
  const home = (s.home && document.getElementById(s.home)) || document.body;
  return s.kind ? home.getElementsByClassName(s.kind)[s.nth] || null : null;
}
function mvNote(tab) {
  const s = mvStrip(tab.parentElement, tab.tagName);
  if (!s || s.on === tab) return null;
  const named = s.row.parentElement && s.row.parentElement.closest("[id]");
  s.home = named ? named.id : "";
  s.kind = s.row.classList[0] || "";
  s.nth = s.kind ? [...(named || document.body).getElementsByClassName(s.kind)].indexOf(s.row) : 0;
  s.from = mvPlace(s.row, s.on);
  return s;
}
let _mvEnd = null, _mvTurn = 0;
function mvGlide(row, to, from, gone) {
  if (_mvEnd) _mvEnd();
  const at = mvPlace(row, to);
  if (!at.w || !from.w || (at.x === from.x && at.y === from.y)) return null;
  to.style.setProperty("transition-property", "color", "important");   // its fill as it will be; its words change with the glide
  const cs = getComputedStyle(to);
  const look = { image: cs.backgroundImage, color: cs.backgroundColor, radius: cs.borderRadius, shadow: cs.boxShadow };
  const bare = look.image === "none" && MV_CLEAR.test(look.color);
  const done = () => requestAnimationFrame(() => { to.style.removeProperty("transition-property"); if (!to.getAttribute("style")) to.removeAttribute("style"); });
  if (bare) { done(); return null; }                               // a choice said by its words alone has nothing to send
  const mark = document.createElement("i");
  mark.className = "mv-mark";
  mark.setAttribute("aria-hidden", "true");
  Object.assign(mark.style, { left: `${at.x}px`, top: `${at.y}px`, width: `${at.w}px`, height: `${at.h}px`,
    backgroundImage: look.image, backgroundColor: look.color, borderRadius: look.radius, boxShadow: look.shadow });
  row.classList.add("mv-row");
  if (getComputedStyle(row).position === "static") row.classList.add("mv-held");
  to.style.setProperty("background", "none", "important");
  to.style.setProperty("box-shadow", "none", "important");
  row.appendChild(mark);
  const run = mark.animate([{ transform: `translate(${from.x - at.x}px, ${from.y - at.y}px) scale(${from.w / at.w}, ${from.h / at.h})` },
                            { transform: "none" }], { duration: MV_MS, easing: MV_EASE });
  if (gone) run.currentTime = gone;
  _mvEnd = () => {
    _mvEnd = null;
    run.onfinish = run.oncancel = null;
    run.cancel();
    mark.remove();
    row.classList.remove("mv-row", "mv-held");
    to.style.removeProperty("background");
    to.style.removeProperty("box-shadow");
    void getComputedStyle(to).backgroundColor;                     // its own fill is there at once, not faded in again
    done();
  };
  run.onfinish = run.oncancel = () => { if (_mvEnd) _mvEnd(); };
  return mark;
}
//: After a tap: the frame the strip shows another choice, the marker sets off from where the last one stood. A page that
//: draws the strip a second time half way (the playoff race, Players) takes the marker with it: it carries on in the new one.
function mvFollow(s) {
  const turn = ++_mvTurn;
  let left = MV_WAIT_FRAMES, began = 0, mark = null;
  const look = () => {
    const gone = began ? performance.now() - began : 0;
    if (turn !== _mvTurn || gone >= MV_MS) return;
    if (!mark || !mark.isConnected) {
      if (--left <= 0) return;
      const now = mvStrip(mvAgain(s), s.tag);
      if (now && now.at !== s.at) {
        mark = mvGlide(now.row, now.on, s.from, gone);
        if (!mark) return;
        began = began || performance.now();
      }
    }
    requestAnimationFrame(look);
  };
  requestAnimationFrame(look);
}

/* ---- what a tap opens ---- */
//: The box under the finger: the first thing around it that is a row, a link, a button or a surface of its own and as big
//: as a card or a row is. A small button is none: what it opens did not come out of it. A day is its own box.
function mvBox(el) {
  const day = el.closest("[data-mv-from]");
  for (let p = day || el; p && p !== document.body && p.tagName !== "MAIN"; p = p.parentElement) {
    const r = p.getBoundingClientRect();
    if (r.height > innerHeight * .7) return null;                  // the page's own part, not a thing on it
    if (!day && (r.width < innerWidth * .4 || r.height < 40)) continue;
    const cs = getComputedStyle(p);
    if (day || p.matches("tr, li, a, button, [role='button']") || cs.backgroundImage !== "none" || !MV_CLEAR.test(cs.backgroundColor))
      return { x: r.left, y: r.top, w: r.width, h: r.height, color: cs.backgroundColor };
  }
  return null;
}
//: The plate, from that box to the screen's edges; or, in the day's own colour, to those of the panel `into`: beside it,
//: not in it, for the panel is drawn again when its rows come, and it scrolls with it.
function mvGrow(box, into) {
  document.querySelectorAll(".mv-plate").forEach((p) => p.remove());
  const to = into ? into.getBoundingClientRect() : { left: 0, top: 0, width: innerWidth, height: innerHeight };
  if (!to.width || !to.height) return;
  const plate = document.createElement("i");
  plate.className = into ? "mv-plate in" : "mv-plate";
  plate.setAttribute("aria-hidden", "true");
  if (into) Object.assign(plate.style, { left: `${into.offsetLeft}px`, top: `${into.offsetTop}px`, width: `${to.width}px`,
    height: `${to.height}px`, backgroundColor: box.color });
  ((into && into.offsetParent) || document.body).appendChild(plate);
  const run = plate.animate([
    { transform: `translate(${box.x - to.left}px, ${box.y - to.top}px) scale(${box.w / to.width}, ${box.h / to.height})`, opacity: .9 },
    { transform: "none", opacity: 0 }], { duration: MV_GROW_MS, easing: MV_EASE });
  run.onfinish = run.oncancel = () => plate.remove();
}
//: After a tap on such a box: its page is open the frame the address names another (a league or a filter is kept behind the
//: "?", and opens nothing); a day's panel is open once it has a height.
function mvOpened(tap, box) {
  const turn = ++_mvTurn, was = location.hash, day = tap.closest("[data-mv-from]");
  let left = MV_WAIT_FRAMES;
  const look = () => {
    if (turn !== _mvTurn) return;
    const into = day && document.getElementById(day.dataset.mvFrom);
    if (into ? into.offsetHeight : location.hash !== was) return mvGrow(box, into);
    if (--left > 0) requestAnimationFrame(look);
  };
  requestAnimationFrame(look);
}

/* ---- the phone bar's dot ---- */
function mvBar() {
  const bar = document.getElementById("tabbar");
  if (!bar || typeof MutationObserver === "undefined") return;
  const lit = () => bar.querySelector(".tb-item.active:not(.tb-center):not(.nav-locked)");
  let was = lit();
  new MutationObserver(() => {
    const now = lit();
    if (now === was) return;
    const old = was;
    was = now;
    if (!old || !now || mvStill() || !now.offsetWidth || typeof now.animate !== "function") return;
    const dx = old.offsetLeft + old.offsetWidth / 2 - now.offsetLeft - now.offsetWidth / 2;
    now.animate([{ transform: `translateX(${dx}px)` }, { transform: "none" }],
                { duration: MV_MS, easing: MV_EASE, pseudoElement: "::after" });
  }).observe(bar, { subtree: true, attributes: true, attributeFilter: ["class"] });
}

/* ---- bars and rings ---- */
//: What the tap brought in: the elements added since it. A bar outside them was there before and stays as it is. (Every bar
//: on every page used to be marked at each tap: 12 ms of a tap by the tenth page, 50 on a slow phone, 29 December 2026.)
let _mvOpen = 0, _mvSeen = new Map(), _mvWatch = null, _mvShut = 0, _mvNew = new WeakSet();
const mvIsNew = (el) => { for (let n = el; n; n = n.parentElement) if (_mvNew.has(n)) return true; return false; };
function mvBrought(changes) {
  const moved = new Set();                                           // taken from its place first: an old piece put elsewhere
  for (const c of changes || []) {
    for (const n of c.removedNodes) if (!_mvNew.has(n)) moved.add(n);
    for (const n of c.addedNodes) if (n.nodeType === 1 && !moved.has(n)) _mvNew.add(n);
  }
}
function mvFill(changes) {
  mvBrought(changes);
  const now = performance.now();
  if (now > _mvOpen || mvStill()) return;
  const page = document.querySelector(".view.active") || document.body;
  const foot = window.innerHeight;
  for (const [sel, how] of MV_FILLS) {
    const all = page.querySelectorAll(sel);
    for (let i = 0; i < all.length; i++) {
      const el = all[i];
      if (el._mv || !mvIsNew(el)) continue;
      const box = el.getBoundingClientRect();
      if (box.top > foot) break;                                   // the rest of this kind is below the fold
      el._mv = 1;
      if (!box.width || box.bottom < 0) continue;
      const key = `${sel}|${i}`, began = _mvSeen.get(key);
      if (began != null && now - began > (how === "line" ? MV_LINE_MS : MV_FILL_MS)) continue;     // drawn again: it has filled already
      if (began == null) _mvSeen.set(key, now);
      const run = el.animate(how === "ring" ? [{ strokeDasharray: "0 100" }, { strokeDasharray: getComputedStyle(el).strokeDasharray }]
        : how === "line" ? [{ clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0 0 0)" }]
        : how === "y" ? [{ transform: "scaleY(0)", transformOrigin: "50% 100%" }, { transform: "none", transformOrigin: "50% 100%" }]
        : [{ transform: "scaleX(0)", transformOrigin: "0 50%" }, { transform: "none", transformOrigin: "0 50%" }],
        { duration: how === "line" ? MV_LINE_MS : MV_FILL_MS, easing: how === "line" ? "ease-out" : MV_EASE });
      if (began != null) run.currentTime = now - began;            // drawn again half way: it carries on
    }
  }
}
//: A tap opens the door for what it brings in, for as long as a page takes to arrive; a scroll shuts it.
function mvAsk() {
  _mvOpen = performance.now() + MV_OPEN_MS;
  _mvSeen = new Map();
  _mvNew = new WeakSet();                                            // what is there already stays
  const main = document.querySelector("main") || document.body;
  if (_mvWatch) _mvWatch.takeRecords();
  else {
    _mvWatch = new MutationObserver(mvFill);
    _mvWatch.observe(main, { childList: true, subtree: true });
  }
  clearTimeout(_mvShut);
  _mvShut = setTimeout(mvHush, MV_OPEN_MS);
}
function mvHush() {
  _mvOpen = 0;
  if (_mvWatch) { _mvWatch.disconnect(); _mvWatch = null; }
}

function mvStart() {
  if (typeof Element === "undefined" || typeof Element.prototype.animate !== "function") return;
  let mine = false;                                                // a tap on a strip, being answered now
  const onTap = (e) => {
    const tab = e.target && e.target.closest ? e.target.closest("button, a") : null;
    // What the page presses while it answers that tap is not the reader's: a league on Players presses the league bar
    // too, and the marker belongs to the row under the finger.
    if (mine || !tab || mvStill()) return;
    const s = tab.parentElement ? mvNote(tab) : null;
    mvAsk();
    if (!s) return;
    mine = true;
    setTimeout(() => { mine = false; }, 0);
    mvFollow(s);
  };
  // A box that opens its page, on a screen that is touched; a day of the calendar on any.
  document.addEventListener("click", (e) => {
    const el = e.target && e.target.closest ? e.target : null;
    if (mine || !el || !el.closest("main") || mvStill()) return;
    if (!el.closest("[data-mv-from]") && !matchMedia("(pointer: coarse)").matches) return;
    const box = mvBox(el);
    if (box) mvOpened(el, box);
  }, true);
  document.addEventListener("click", onTap, true);
  document.addEventListener("keydown", (e) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") onTap(e); }, true);
  // The reader's own scroll, not the page's: a page opened from half way down is put back at its top by the app.
  ["wheel", "touchmove"].forEach((k) => window.addEventListener(k, mvHush, { passive: true }));
  mvBar();
}
mvStart();

/* ---- where you are, for whoever hears the page or walks it with the keys ---- */
/* 30 December 2026, the access audit. Home, Parlays, Live and Fantasy had not one heading between them; every page was
   called "Qellys Book · multi-sport betting model"; and a link in the menu changed the page without a word: the keys
   stayed in the menu, up to forty presses from what had just opened, and after a Back they stood on nothing. So:
   THE TITLES ARE HEADINGS. They are drawn as plain boxes (.section-title); a page's own name is the first heading.
   THE PAGE IS NAMED, in its tab and as a region, after its own title. The front page, and an address the server named
   itself (engine/routes.py), keep the name they came with.
   THE KEYS GO WITH THE PAGE: to its title when it opens (which is what a screen reader then says), to the thing that was
   left when the way back is taken, and to the same thing again when a live refresh has drawn it anew.
   THE FIRST TAB SKIPS THE MENU.
   No picture changes, and somebody typing, or in a sheet that holds the keys, keeps them. app.js markPageTitles calls
   hearPage for every page it has drawn on. tests/test_a_page_says_where_you_are.py. */
const WH_LEAD = 'h1, h2, [role="heading"][aria-level="1"], .qt-brand-t > b, .section-title.page-title';
const WH_FRONT = ["recommended", "simple", "signup"], WH_WAIT_MS = 1500;
const WH_NAMES = { account: "Your account", messages: "Messages", paywall: "Plans", checkout: "Checkout", reset: "New password" };
const _whServed = typeof document !== "undefined" ? document.title : "";
let _whFirst = null, _whAt = null, _whWant = null, _whLast = null, _whTimer = 0, _whWide = 0, _whBackAt = -WH_WAIT_MS;
const _whLeft = {};
const whView = () => document.querySelector(".view.active");
//: Two players, or two games, are two pages of one view, and so are the sign-up's steps, each with its own title; a tab or
//: a filter on one is not.
const whKey = (view) => (/-(players|team|game|pbp|prop)$/.test(view.id) ? location.hash.split("?")[0].split("/").slice(0, 3).join("/")
  : view.id === "view-signup" ? whLeads(view).slice(0, 1).map(whWords).concat(view.id).join() : view.id);
//: A title's own words: not the line under it, not the buttons in it.
const whWords = (t) => t.dataset.pageName || [...t.childNodes].map((n) => (n.nodeType === 3 ? n.data
  : n.nodeType === 1 && !n.matches(".sub, button, svg, [aria-hidden]") ? n.textContent : "")).join(" ").replace(/\s+/g, " ").trim();
function whTitle(view, lead) {
  const id = view.id.slice(5), nav = document.querySelector(`.nav-btn[data-view="${id}"]`);
  const routed = document.querySelector('meta[name="qb-route"]');
  const name = WH_FRONT.includes(id) ? "" : WH_NAMES[id] || (lead && whWords(lead)) || (nav && nav.textContent.replace(/\s+/g, " ").trim())
    || { game: "The game", pbp: "The game", prop: "The pick" }[id] || "";
  if (name && view.getAttribute("aria-label") !== name) view.setAttribute("aria-label", name);
  if (routed && whKey(view) === _whFirst) return _whServed;
  return name ? `${name} · Qellys Book` : routed ? "Qellys Book" : _whServed;
}
//: The titles that show: a player's page keeps the search's own, unseen, above his name.
const whLeads = (view) => [...view.querySelectorAll(WH_LEAD)].filter((t) => view !== whView() || t.getClientRects().length);
function hearPage(view) {
  const lead = whLeads(view)[0];
  view.querySelectorAll(".section-title, .qt-brand-t > b").forEach((t) => {
    if (t.matches("summary, button, a, label, h1, h2, h3, h4") || t.closest("summary, button, a") || t.querySelector("h1, h2, h3, h4")) return;
    const level = t === lead ? "1" : t.matches(".minor, .subhead") ? "3" : "2";
    if (t.getAttribute("aria-level") === level) return;
    t.setAttribute("role", "heading");
    t.setAttribute("aria-level", level);
  });
  whAnswers(view);
  if (view !== whView()) return;
  whStep(view);
  clearTimeout(_whWide);
  _whWide = setTimeout(whWide, 500, view);
  whArrive(view);
  const title = whTitle(view, lead);
  if (document.title !== title) document.title = title;
  // What the keys stood on was drawn again: the same thing in its new drawing. Not a box to type in on a phone, where
  // the keyboard would come back up over the answer just asked for.
  const was = _whLast, now = document.activeElement;
  if (was && was.key === _whAt && !was.el.isConnected && (!now || now === document.body)
    && !(was.el.matches("input, textarea, select") && !matchMedia("(pointer: fine)").matches)) whPut([whAgain(view, was)]);
}
//: What a form with a password answers under its button ("That email already has an account") is said as well as shown.
//: The account page's own note is the time of the last sync: that one stays quiet.
function whAnswers(view) {
  view.querySelectorAll(".acct-note:not([role])").forEach((n) => {
    if ((n.closest(".card") || n.parentElement.parentElement || view).querySelector('input[type="password"]')) n.setAttribute("role", "status");
  });
}
//: The first screens a stranger meets are drawn in place of one another under one title: each one's words are said.
let _whStep = "";
function whStep(view) {
  const said = view.querySelector("[data-intro]") ? [...view.querySelectorAll("p")].filter((p) => !p.closest("[aria-hidden]")) : [];
  const step = said.length ? `${said[0].textContent}. ${said[said.length - 1].textContent}` : "";
  if (step && _whStep && step !== _whStep) whSay(step);
  _whStep = step;
}
//: A table wider than its box, with nothing in it to stand on, takes the keys itself: the arrows then move it.
function whWide(view) {
  view.querySelectorAll(".rank-scroll").forEach((box) => {
    if (box.hasAttribute("tabindex") || box.scrollWidth <= box.clientWidth + 1) return;
    if (box.querySelector("a, button, input, select, summary, [tabindex]")) return;
    box.tabIndex = 0;
    box.setAttribute("role", "group");
    box.setAttribute("aria-label", "A wide table: the arrow keys move it");
  });
}
//: The page under the reader's eyes is another one than before: the keys are due in it.
function whArrive(view) {
  const key = whKey(view);
  if (key === _whAt) { if (_whWant) whGo(view); return; }
  const first = _whAt === null;
  _whAt = key;
  if (first) { _whFirst = key; return; }                             // a page that has just loaded is read from its top
  _whWant = { from: document.activeElement, till: performance.now() + WH_WAIT_MS,
    back: performance.now() - _whBackAt < WH_WAIT_MS && _whLeft[key] };
  const later = () => { const v = whView(); if (v) whGo(v); };
  clearTimeout(_whTimer);
  _whTimer = setTimeout(() => { later(); _whTimer = setTimeout(later, WH_WAIT_MS); }, 60);
}
function whGo(view) {
  const w = _whWant, now = document.activeElement;
  if (!w) return;
  const kept = now && now !== document.body && (now !== w.from || view.contains(now) || now.matches("input, textarea, select, [contenteditable]"));
  if (kept || view.closest("[inert]")) { _whWant = null; return; }
  const leads = whLeads(view);
  if (!leads.length && !w.back && performance.now() < w.till) return;   // its title is still on the way
  _whWant = null;
  whPut([w.back && whAgain(view, w.back), ...leads, view]);
}
//: The first of these that takes the keys has them.
function whPut(list) {
  for (const el of list) {
    if (!el) continue;
    if (el.tabIndex < 0 && !el.hasAttribute("tabindex")) { el.tabIndex = -1; el.style.outline = "none"; }
    el.focus({ preventScroll: true });
    if (document.activeElement === el) return;
  }
}
//: A thing on a page that may be drawn again: itself, else the one in the same place among its like.
function whNote(view, el) {
  const sel = el.id ? `#${CSS.escape(el.id)}` : el.tagName.toLowerCase() + (el.classList[0] ? `.${CSS.escape(el.classList[0])}` : "");
  return { key: _whAt, el, sel, nth: [...view.querySelectorAll(sel)].indexOf(el) };
}
const whAgain = (view, was) => (was.el.isConnected ? was.el : view.querySelectorAll(was.sel)[was.nth] || null);
//: THE SEARCH. What it finds is drawn on the page below, without a word, and from the bar's own box it was some forty
//: presses of Tab away. Once the typing stops the first thing found is said, and Enter goes to it.
const WH_BOXES = "#nav-search-input, #player-search";
let _whSaid = null, _whHunt = 0;
function whSay(words) { if (_whSaid) _whSaid.textContent = words; }
function whFound() {
  const box = document.getElementById("player-search"), v = whView();
  return (box && v && v.contains(box) && [...v.querySelectorAll("a[href], button")].find((b) =>
    b.getClientRects().length && box.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING)) || null;
}
function whHunt(box, tries) {
  clearTimeout(_whHunt);
  if (!box.value.trim()) { whSay(""); return; }
  _whHunt = setTimeout(() => {
    const hit = whFound();
    if (!hit && tries > 1) { whHunt(box, tries - 1); return; }        // the longer list is still on its way
    whSay(hit ? `First found: ${(hit.getAttribute("aria-label") || hit.innerText).replace(/[›\s]+/g, " ").trim()}. Enter goes to it.` : "Nothing found.");
  }, 1000);
}
function whStart() {
  if (typeof MutationObserver === "undefined" || !document.body) return;
  const views = [...document.querySelectorAll(".view")];
  views.forEach(hearPage);
  const turned = new MutationObserver(() => { const v = whView(); if (v && whKey(v) !== _whAt) hearPage(v); });
  views.forEach((v) => turned.observe(v, { attributes: true, attributeFilter: ["class"] }));
  document.addEventListener("focusin", (e) => {
    const v = whView(), el = e.target;
    _whLast = v && el !== v && v.contains(el) && whKey(v) === _whAt ? _whLeft[_whAt] = whNote(v, el) : null;
  });
  // The way back: the browser's own (a link's new step has no state yet), a page's Back button, or Escape.
  const back = () => { _whBackAt = performance.now(); };
  window.addEventListener("popstate", (e) => { if (e.state) back(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") back(); }, true);
  document.addEventListener("click", (e) => {
    if (e.target.closest && e.target.closest('[data-way-back], button[id$="-back"], button[aria-label^="Back"]')) back();
  }, true);
  const skip = document.createElement("button");
  skip.type = "button";
  skip.className = "hp-skip";
  skip.textContent = "Skip to the page";
  skip.addEventListener("click", () => { const v = whView(); if (v) whPut([...whLeads(v), v]); });
  _whSaid = document.createElement("p");
  _whSaid.className = "hp-said";
  _whSaid.setAttribute("role", "status");
  (document.querySelector(".topbar") || document.body).prepend(skip);
  document.body.append(_whSaid);                                      // not in the bar: the sign-up has none
  document.addEventListener("input", (e) => { if (e.target.matches && e.target.matches(WH_BOXES)) whHunt(e.target, 3); });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || e.isComposing || !e.target.matches || !e.target.matches(WH_BOXES) || !e.target.value.trim()) return;
    const hit = whFound();
    if (hit) { e.preventDefault(); hit.focus(); }
  });
}
whStart();
