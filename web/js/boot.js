/* Decided BEFORE first paint, or the full masthead renders and then
   collapses — a 790px jump on every load. A file rather than an inline
   <script> since the site audit (2026-09-24, M-4): the content policy
   refuses inline script, and this is loaded in <head>, blocking, exactly
   where the inline block ran. */
try {
  if (localStorage.getItem("qb-seen-intro"))
    document.documentElement.classList.add("intro-seen");
} catch (e) {}

/* THE FIRST SCREEN DOES NOT JUMP (2026-10-24, measured on a mid phone: the
   page moved 0.42 of a screen while it loaded — Google calls 0.1 good).
   Until app.js has drawn the real page, the markup's placeholder board is
   kept invisible and a quiet shimmer holds its place, the way an app's
   launch screen does; app.js lifts `booting` the frame after it draws.
   styles.css reveals the page on its own after a few seconds, so a script
   that never arrives can never leave it blank. */
document.documentElement.classList.add("booting");
/* THE SIMPLIFIED VIEW BEFORE FIRST PAINT (the December audit's sweep): app.js applies the view once it runs, so on a
   desktop the sidebar drew and then stepped aside, a layout shift of 0.28 on every Simple visit. A link's ?mode= wins,
   as app.js adoptViewMode reads it, then the choice kept on this device (qb_mode). On <html>, there being no body yet;
   app.js applyViewMode keeps the two in step. */
try {
  const m = new URLSearchParams(location.search).get("mode");
  if (m ? m === "simple" : localStorage.getItem("qb_mode") === "simple")
    document.documentElement.classList.add("simple-mode");
} catch (e) {}
/* THE SIGN-UP BEFORE FIRST PAINT (9 December 2026, the owner's yes): a device that has never signed in here
   (qb_acct_v1) nor chosen to look around first (qb_welcome_v1) lands on the sign-up unless its link names a page
   open without an account, and the wall's swap 0.75 s in hid the top bar: the whole page moved 64 px (CLS 0.146 on
   every signed-out desktop page). The wall's classes go on <html> from the first paint; app.js hands them to <body>
   the moment the server has answered (its boot's paywallCheck), and takes them off for anyone it does not wall. A
   site whose account wall is off (gate.account_wall, QB_ACCOUNT_WALL=0) is remembered (qb_nowall), and the guess
   stops: at most one late top bar a device, where it would otherwise be every visit's. */
try {
  if (!localStorage.getItem("qb_acct_v1") && !localStorage.getItem("qb_welcome_v1") && !localStorage.getItem("qb_nowall")
      && !/[?&]paid\b/.test(location.search) && !/^#(account|record|features|friend)\b/.test(location.hash))
{
    document.documentElement.classList.add("walled", "on-wall");
    /* The sign-up's own two files, asked for now and not once app.js has run and the server has answered: usable at
       3.8 s where it was 4.7 s on a slow phone line (23 December 2026, five runs each way). */
    [["style", "css/account.css"], ["script", "js/account.js"]].forEach(function (f) {
      var l = document.createElement("link");
      l.rel = "preload"; l.as = f[0]; l.href = f[1];
      document.head.appendChild(l);
    });
    window.QB_ROOM_FIRST = 2;      // the sign-up reads no board (2: a guess, which app.js takes back): see THE PAGE'S OWN CODE FIRST below
  }
} catch (e) {}
/* An iPhone Home Screen app (Safari's own standalone flag): it wears the
   iOS capsule tab bar, like the store's iOS build (styles.css). */
if (navigator.standalone === true) document.documentElement.classList.add("ios-home");

/* THE STORE APP (Ethan, 2026-10-24: "do both from my call ... we just need
   it to work with the app store"). The same site runs in the Play build (a
   Trusted Web Activity started at ?app=play, which Chrome also announces
   with an android-app:// referrer) and the iOS shell (Capacitor, its user
   agent ending "QellysApp/<version> (ios)"). In there the page leaves out
   what a store reviewer reads as facilitating wagering — the Bet it and
   Tail it sportsbook links (Play's gambling policy; Apple 5.3.4) — or as
   someone else's property — league logos and player photos (Apple 5.2.1,
   4.1) — and the meme-coin page. Our own drawn helmets, caps and team-
   colour marks stand in, the same art every photo already falls back to.
   The website keeps all of it. ?app=web forgets the app on this phone.

   The Android app shares Chrome's storage with the browser, so a stored
   "play" counts only in an app window: a Chrome tab on the same phone is
   the website. Checkout: Apple's US storefront allows the link out to buy
   (3.1.1(a)); Play needs the US external-links enrolment first
   (docs/APP_STORES.md), so the Play build sells nothing until it is on. */
var QB_STORE_APP = "";
var QB_STORE_CHECKOUT = { ios: true, play: false };
try {
  var qbQ = (location.search.match(/[?&]app=([a-z]+)/) || [])[1] || "";
  var qbUA = navigator.userAgent || "";
  var qbGot = /^(play|ios)$/.test(qbQ) ? qbQ
    : (document.referrer || "").indexOf("android-app://com.qellysbook.app") === 0 ? "play"
    : /QellysApp\/[\d.]+ \(ios\)/.test(qbUA) ? "ios" : "";
  if (qbQ === "web") localStorage.removeItem("qb-store-app");
  else if (qbGot) localStorage.setItem("qb-store-app", qbGot);
  else qbGot = localStorage.getItem("qb-store-app") || "";
  if (qbGot === "play" && qbQ !== "play"
      && !matchMedia("(display-mode: standalone), (display-mode: fullscreen), (display-mode: minimal-ui)").matches)
    qbGot = "";
  QB_STORE_APP = qbGot;
  if (qbGot) {
    document.documentElement.classList.add("store-app", "store-" + qbGot);
    if (!QB_STORE_CHECKOUT[qbGot]) document.documentElement.classList.add("store-nobuy");
  }
} catch (e) {}

/* THE SCREEN'S LAST STRIP (Ethan, 2026-10-28, from their iPhone: "Fix this
   black bar": the menu and its shade stopping 62pt above the bottom of the
   screen over a bare strip). iOS 26 can open a Home Screen app with its
   page a status bar shorter than the screen until it settles (innerHeight
   = the screen less the status bar), and everything pinned to the bottom
   stops that far up. On an iPhone, where the app always fills the screen,
   the shortfall is measured and handed to styles.css as --vgap, which the
   layers pinned to the bottom reach down by. It is measured again on every
   resize, and once iOS catches up it is gone; while one stands it is also
   checked every second, so a settle that fires no event still takes it
   away. A shortfall over 100px is no status bar (the keyboard, a pinch
   zoom) and is left alone. The iOS build
   is known by its own user agent here, not the remembered QB_STORE_APP: a
   Safari tab that once opened ?app=ios remembers that too, and a tab's own
   bars are no shortfall. */
try {
  (function () {
    var ua = navigator.userAgent || "";
    if (!/iPhone/.test(ua) || !(navigator.standalone === true || /QellysApp\/[\d.]+ \(ios\)/.test(ua))) return;
    var root = document.documentElement, last = -1, poll = 0;
    function vgap() {
      var s = window.screen;
      var full = innerWidth < innerHeight ? Math.max(s.width, s.height) : Math.min(s.width, s.height);
      var gap = Math.round(full - innerHeight);
      if (!(gap > 0 && gap <= 100)) gap = 0;
      if (gap === last) return;
      last = gap;
      if (gap) root.style.setProperty("--vgap", gap + "px");
      else root.style.removeProperty("--vgap");
      clearInterval(poll);
      if (gap) poll = setInterval(vgap, 1000);
    }
    vgap();
    addEventListener("resize", vgap);
    addEventListener("orientationchange", vgap);
    addEventListener("pageshow", vgap);
    addEventListener("load", vgap);
    if (window.visualViewport) visualViewport.addEventListener("resize", vgap);
  })();
} catch (e) {}

/* THE BAR AND THE PICKER (Ethan, 2026-11-05, their iPhone Duo at 7:11 with the
   tab bar circled halfway up the Home page, right under "Sort: Start Time":
   "the menu bar is moving around fix that"). That sort is a <select>, and an
   iPhone opens its wheel, like the keyboard, from the foot of the screen
   without shrinking the page: it scrolls the page to keep the field in view,
   the fixed tab bar rides up on what is left, over the page, and it can stay
   up there after the wheel goes, until the page next moves. A phone app
   takes its tab bar away while a picker or a keyboard is up, and so does
   this page (html.field-up, styles.css "THE BAR AND THE PICKER"; the game
   chat's bar too, chat.css). When the field lets go and none other has taken
   it, the page is moved a pixel and back (QB_SETTLE), which hands the bar
   back to the screen's foot. iPhone only: an Android keyboard does not carry
   the page's fixed layers up with it.

   THE PINNED LAYERS COME BACK TO THE SCREEN (Ethan, 2026-11-15, their open Duo
   on NE @ DET's game page, the game chat bar circled halfway up the screen
   over "Where the money is going": "fix how this game chat bar gets stuck on
   the middle of the screen"). Every pinned layer had moved as one: the top
   bar off the top, the sidebar's dots and the chat bar about 500 points up.
   They came back once the page moved. A field taken out of the page while
   it has the keyboard tells nobody: the game chat closed, or redrew its box
   after a send, with the box in focus, so no focusout came and nothing put
   them back (chat.js now lets go of its box first). The net under every
   such case is the screen's own viewport (window.visualViewport), read 250ms
   after the page or the screen last moves and when the app comes back to
   the front: with no field up and no pinch zoom, a page still marked as
   typing, or a screen standing away from the page, is settled. QB_SETTLE
   moves the page a pixel and back a frame later, which hands every pinned
   layer to the screen again, at most once in 600ms so it can never chase
   itself. iPhones and iPads (an iPad says Macintosh, with a touch screen);
   nothing anywhere else.

   THE BAR STAYS ON THE SCREEN'S FOOT AS YOU SCROLL (Ethan, 2026-11-17, two
   screenshots from their iPhone Duo with the tab bar circled halfway up over
   the picks, once beside DraftKings and once on its own: "fix how this bar
   will move when I scroll"). The bar was not alone either time: the page's
   gold light ended in a straight edge just under it, so every pinned layer
   stood a keyboard's height up the screen. That is an iPhone still drawing
   the page above a keyboard that has gone (another app's counts: in Split
   View iOS hands every app on the screen the keyboard's place). Its pinned
   layers then hold to the foot of that short screen while the page scrolls
   down and come back to the real foot as it scrolls up, which is the bar
   moving as you scroll; and a nudge cannot clear a keyboard iOS still
   believes in. So the layers are held to the screen itself: with no field
   of the page's up and no pinch zoom, every pinned layer is moved back by
   however far the screen stands from the viewport they are pinned to
   (visualViewport.offsetTop, 0 whenever all is well), with html.vv-held on
   (styles.css, THE BAR STAYS ON THE SCREEN'S FOOT). It is read again every
   frame the page or the screen moves, so it lets go the moment iOS puts
   the viewport back. The nudge is kept for a
   screen that stands away on its own; with the screen still short by a
   keyboard it would only move the page under the reader's thumb. The
   installed app only (the Home Screen app, the iOS build): a Safari tab's
   own bars move its viewport on purpose. */
var QB_SETTLE = function () {};
try {
  (function () {
    var ua = navigator.userAgent || "", iphone = /iPhone|iPod/.test(ua);
    if (!iphone && !/iPad/.test(ua) && !(/Macintosh/.test(ua) && navigator.maxTouchPoints > 1)) return;
    var root = document.documentElement, vv = window.visualViewport, wait = 0, last = 0;
    /* A field is whatever brings up the wheel or the keyboard: its type as
       the browser reads it ("select-one", "textarea", an unknown type read
       as "text"), or a block that edits like a text box. */
    function field(el) {
      return !!el && (/^(text(area)?|search|email|url|tel|number|password|date(time-local)?|month|week|time|select-(one|multiple))$/.test(el.type) ||
        el.isContentEditable === true);
    }
    QB_SETTLE = function () {
      if (Date.now() - last < 600) return;
      last = Date.now();
      var y = scrollY;
      scrollTo({ top: y ? y - 1 : 1, behavior: "instant" });
      requestAnimationFrame(function () { scrollTo({ top: y, behavior: "instant" }); });
    };
    function on(e) {
      if (!field(e.target)) return;
      clearTimeout(wait);
      if (e.type === "focusin") return root.classList.add("field-up");
      wait = setTimeout(function () {
        if (field(document.activeElement)) return;
        root.classList.remove("field-up");
        QB_SETTLE();
      }, 350);
    }
    if (iphone) {
      document.addEventListener("focusin", on, true);
      document.addEventListener("focusout", on, true);
    }
    function check() {
      clearTimeout(wait);
      wait = setTimeout(function () {
        if (field(document.activeElement) || Math.abs(vv.scale - 1) > 0.01) return;
        var stale = root.classList.contains("field-up");
        root.classList.remove("field-up");
        if (stale || (Math.abs(vv.offsetTop) >= 1 && innerHeight - vv.height < 40)) QB_SETTLE();
      }, 250);
    }
    /* The layers are moved one by one, inline, as the screen moves: a
       variable on the page's root would restyle every element on the page
       each frame (23ms a frame on a 6,000-element board, measured, against
       2 for the layers). The root's copy (--vv-y, the stylesheet's rule)
       catches up once the screen has been still for 300ms, for a layer drawn
       after the hold began and the strip under the clock, which no inline
       style reaches, and for a room's own layers (a game's wash and its
       second screen, the plans' docks), which a room's sheet moves and
       nothing outside the room may name (tests/test_a_rooms_styles_are_its_own.py).
       Keep LAYERS the stylesheet's list. */
    var LAYERS = ".tabbar, .riding-tray, .gch-fab, .gch-sheet, .kr-notes, .kr-up, .tf-toast, .crash-note, #ptr, " +
      ".a2hs, .ambient, .amb-club, .topbar, .sidebar, .sb-grip, #scrim, .more-scrim, .more-sheet, .betit-sheet, " +
      "#ffd-overlay, #pk-overlay, #tour-overlay, #cc-overlay, #gl-overlay";
    var app = navigator.standalone === true || /QellysApp\/[\d.]+ \(ios\)/.test(ua);
    var held = 0, kept = 0, frame = 0, rest = 0, layers = [];
    function keep() {
      if (kept === held) return;
      kept = held;
      if (held) root.style.setProperty("--vv-y", held + "px");
      else root.style.removeProperty("--vv-y");
    }
    /* ONLY A SCREEN SHORT BY A KEYBOARD (Ethan, 2026-12-07, a screen recording
       of the Picks page from the installed app: the top bar and the tab bar
       riding up and down together as the page scrolled, the bar over the clock
       one moment and halfway up the picks the next: "look how glitchy is is too
       scroll and how everything moves around"). An iPhone also lets the screen
       stand away from the viewport the layers are pinned to for a moment while
       the page scrolls or bounces, at its full height, and the hold followed
       every such moment, carrying every pinned layer with the page. The hold is
       for a keyboard iOS still believes in, which leaves the screen short by
       its height: only then are the layers moved, and a full-height screen that
       stands away is left to settle by itself (the nudge, once it is still). */
    var SHORT_BY = 100;
    function hold() {
      frame = 0;
      var dy = field(document.activeElement) || Math.abs(vv.scale - 1) > 0.01 || innerHeight - vv.height < SHORT_BY ? 0 :
        Math.round(vv.offsetTop);
      if (dy === held) return;
      if (!held) layers = document.querySelectorAll(LAYERS);
      for (var i = 0, t = dy ? "0 " + dy + "px" : ""; i < layers.length; i++) layers[i].style.translate = t;
      if (!held !== !dy) root.classList.toggle("vv-held", dy !== 0);
      held = dy;
      clearTimeout(rest);
      rest = setTimeout(keep, 300);
    }
    function soon() { if (app && !frame) frame = requestAnimationFrame(hold); }
    function moved() { check(); soon(); }
    if (vv) {
      vv.addEventListener("resize", moved);
      vv.addEventListener("scroll", moved);
      addEventListener("scroll", moved, { passive: true });
      addEventListener("pageshow", moved);
      document.addEventListener("visibilitychange", function () { if (!document.hidden) moved(); });
      // A field taking the keyboard lets go at once (the page's own keyboard is
      // the field's to place things around); one letting go reads it again.
      if (app) {
        document.addEventListener("focusin", soon, true);
        document.addEventListener("focusout", soon, true);
      }
    }
  })();
} catch (e) {}

/* THE SIDEBAR SLID AWAY, before the first paint (app.js sidebarSlide;
   styles.css "THE SIDEBAR SLIDES AWAY"): only where it stands beside the
   page does the class do anything. */
try {
  if (localStorage.getItem("qb_sb_hidden") === "1") document.documentElement.classList.add("sb-hidden");
} catch (e) {}

/* THE IPHONE DUO'S SIDE STRIP (Ethan, 2026-10-29, his closed iPhone Duo
   with the tab bar circled and an arrow to the black strip beside the
   clock: "move this bar ... to the right side ... only for the iPhone
   Duo"). An app built with the iOS 27.1 SDK reaches the screen's edge, and
   the strip beside the clock and camera comes to the page as a safe-area
   inset on that side alone (84pt, by developers' reports), where the
   system stands its own bars on end under the clock. When one side's inset
   is a strip that wide and the other side has none, the bar moves into it:
   html.side-rail (and side-rail-left when the strip is on the left, as in
   Split View), its width in --strip-w (styles.css). An iPhone on its side
   insets both sides alike and keeps its bar at the foot; an app built with
   an older SDK is never given the strip, so nothing moves there. Measured
   again whenever the window changes: the Duo opens and closes. */
try {
  (function () {
    var root = document.documentElement, probe = null, last = "";
    function rail() {
      if (!document.body) return;
      if (!probe) {
        probe = document.createElement("div");
        probe.setAttribute("aria-hidden", "true");
        probe.style.cssText = "position:fixed;top:0;left:0;width:0;height:0;visibility:hidden;pointer-events:none;"
          + "padding-left:env(safe-area-inset-left,0px);padding-right:env(safe-area-inset-right,0px)";
        document.body.appendChild(probe);
        // Read the insets after layout, including when a fold changes them
        // without resizing the viewport. Padding changes the border box.
        if (typeof ResizeObserver === "function") {
          try {
            new ResizeObserver(measure).observe(probe, { box: "border-box" });
            return;
          } catch (e) { /* older browsers can still measure on resize */ }
        }
      }
      // Rotating can move a strip to the other side with no size change.
      measure();
    }
    function measure() {
      var cs = getComputedStyle(probe);
      var l = parseFloat(cs.paddingLeft) || 0, r = parseFloat(cs.paddingRight) || 0;
      var side = r >= 60 && l <= 16 ? "right" : l >= 60 && r <= 16 ? "left" : "";
      var key = side + (side ? Math.round(side === "right" ? r : l) : "");
      if (key === last) return;
      last = key;
      root.classList.toggle("side-rail", !!side);
      root.classList.toggle("side-rail-left", side === "left");
      if (side) root.style.setProperty("--strip-w", Math.round(side === "right" ? r : l) + "px");
      else root.style.removeProperty("--strip-w");
    }
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", rail);
    else rail();
    addEventListener("resize", rail);
    addEventListener("orientationchange", rail);
    addEventListener("pageshow", rail);
  })();
} catch (e) {}

/* The net under the art rule. visuals.js asks for no league logo or player
   photo in the app, but a picture can arrive by a road it does not cover
   (a board's own image field, a chart's photo). Any <img> from another
   host is taken out the moment it lands, before it paints, and the drawn
   mark beneath it shows — exactly what a photo that fails to load does. */
if (QB_STORE_APP && window.MutationObserver) {
  (function () {
    function foreign(img) {
      var s = img.getAttribute("src") || "";
      if (!s || /^(data:|blob:)/.test(s)) return false;
      try { return new URL(s, location.href).origin !== location.origin; } catch (e) { return true; }
    }
    function check(n) {
      if (n.nodeType !== 1) return;
      if (n.tagName === "IMG") { if (foreign(n)) n.remove(); return; }
      if (n.getElementsByTagName) {
        var imgs = n.getElementsByTagName("img");
        for (var i = imgs.length - 1; i >= 0; i--) if (foreign(imgs[i])) imgs[i].remove();
      }
    }
    new MutationObserver(function (rs) {
      for (var i = 0; i < rs.length; i++) {
        var r = rs[i];
        if (r.type === "attributes") check(r.target);
        else for (var j = 0; j < r.addedNodes.length; j++) check(r.addedNodes[j]);
      }
    }).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["src"] });
  })();
}

/* THE PICKS ASKED FOR WITH THE PAGE (2026-10-25, Lighthouse on a slow phone
   network). The board's light copy (engine/lightboard) was asked for only
   once app.js had arrived and run, so the picks landed a download after the
   page. The league this visit opens is known now (app.js startSport's
   rules: ?sport=, the kept league, the season), so its light copy is asked
   for here and app.js's paidFetch takes this answer instead of asking
   again. Only at the site's root: a clean path names its own league and
   page, and a wrong guess would cost a download nothing uses. */
var QB_EARLY_BOARD = null;
try {
  (function () {
    if (!window.fetch || !/^\/(index\.html)?$/.test(location.pathname) || /[?&]static\b/.test(location.search)) return;
    /* THE SIMPLIFIED VIEW'S FEED, ASKED FOR WITH THE PAGE (8 December 2026; Ethan: "the simple page takes a while to
       load"). A reader in that view opens on the feed (app.js initialView), not on a league's board, so the feed is
       asked for here instead, and its page's code and styles with it (js/simple.js, css/simple.css, which app.js
       would only ask for once it had run). The view is this address's ?mode= or the one the reader keeps. */
    function soon(name) {
      [["js/" + name + ".js", "script"], ["css/" + name + ".css", "style"]].forEach(function (f) {
        var l = document.createElement("link");
        l.rel = "preload"; l.href = f[0]; l.as = f[1];
        document.head.appendChild(l);
      });
    }
    var mode = (location.search.match(/[?&]mode=([a-z]+)/) || [])[1] || "";
    if (!mode) { try { mode = localStorage.getItem("qb_mode") || ""; } catch (e) {} }
    var hash = String(location.hash || "").replace("#", "");
    if (mode === "simple" && (!hash || hash === "recommended" || hash === "simple")) {
      var feedName = "simple_feed.json";
      var feed = fetch("/api/board/" + feedName);
      feed.catch(function () {});
      QB_EARLY_BOARD = { name: feedName, ask: feed };
      soon("simple");
      return;
    }
    /* THE PAGE'S OWN CODE FIRST (29 December 2026). A link to a page with a file of its own (a game, the Record, the
       crypto page) got that file only once app.js had run, behind a board, the record and two pictures: on a slow
       phone Zeno's page came 6.5 s in and Fantasy 8.5. The file is asked for with the page. FREE is the pages that read
       no league's board: theirs is not asked for here, and app.js leaves it until the page has drawn (boardAfterFeed).
       A name is the page's, a file's where they differ. */
    var FREE = { zeno: "more", injuries: "more", standings: "more", rosters: "more", alerts: "more", features: "more",
                 methodology: "more", crypto: "crypto", record: "record", account: "account", fantasy: "fantasy", race: "race" };
    var ROOM = { game: "detail", prop: "detail", pbp: "detail", team: "more", player: "playerpage", sim: "simgame",
                 reportpicks: "reportpicks", bestparlays: "bestparlays", potd: "potd", props: "overunder" };
    var page = hash.split("/")[0];
    if (window.QB_ROOM_FIRST) return;
    if (FREE[page]) { window.QB_ROOM_FIRST = 1; return soon(FREE[page]); }
    if (ROOM[page]) soon(ROOM[page]);
    var light = { nfl: "recommendations_picks.json", mlb: "mlb_recommendations_picks.json", nba: "nba_picks.json",
                  wnba: "wnba_picks.json", cfb: "cfb_picks.json", nhl: "nhl_picks.json",
                  cbb: "cbb_picks.json" };
    var sport = (location.search.match(/[?&]sport=([a-z]+)/) || [])[1];
    if (!light[sport]) {
      var kept = null;
      try { kept = localStorage.getItem("qb.sport"); } catch (e) {}
      var d = new Date(), md = (d.getMonth() + 1) * 100 + d.getDate();
      sport = light[kept] ? kept : md >= 901 || md < 215 ? "nfl" : md < 326 ? "nba" : "mlb";
    }
    var name = light[sport];
    var ask = fetch("/api/board/" + name);
    ask.catch(function () {});
    QB_EARLY_BOARD = { name: name, ask: ask };
  })();
} catch (e) {}
