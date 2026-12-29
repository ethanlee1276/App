/* THE COLOURS CHANGE WITHOUT A SNAP (WASHFADE1, 2026-11-17; a room of its own, fetched after the first paint:
   app.js; Ethan: "make transitions smooth. Like when
   the colors switch from somebody's personal team colors they have set ... to when they go to a team
   page and it switches to the team's colors, make that transition smooth and not some like quick, like
   glitchy switch"). Three things paint the screen's colours: the layer under every page (.ambient, or
   a game page's own wash), the bar, and the strip under the clock in the installed app. Whenever what
   one of them paints changes (your colours to a club's on its page, one player's page to the next's, a
   game's two clubs, the theme, the setting) a copy of what it painted a moment ago is laid over it and
   faded away: opacity alone, so the phone's compositor does it and nothing is repainted per frame.
   <html>, <body> and the game page's view are watched, so it is every change and no page asks for it;
   the look is read once a frame at most, before that frame is painted. Nothing fades for a reader who
   asked for less motion, on a page nobody is looking at, or while the app is first drawing itself. */
const WF_MS = 420;
const WF_PROPS = ["backgroundImage", "backgroundColor", "backgroundSize", "backgroundPosition", "backgroundRepeat"];
let _wfLook = null, _wfFrame = 0, _wfTimer = 0;
//: The layer under the page in view: a game page's own wash while it is drawn (detail.js marks it
//: data-wash; its classes are that room's own), else the site's.
function wfBackdrop() {
  const own = document.querySelector("[data-wash]");
  return own && own.getClientRects().length ? own : document.querySelector(".ambient");
}
function wfRead(el, pseudo) {
  if (!el) return null;
  const cs = getComputedStyle(el, pseudo || null);
  // The strip is the installed app's alone: no such box, nothing to fade.
  if (pseudo && (!cs.content || cs.content === "none" || cs.content === "normal")) return null;
  const look = {};
  WF_PROPS.forEach((k) => { look[k] = cs[k]; });
  return look;
}
const wfLooks = () => ({ back: wfRead(wfBackdrop()), bar: wfRead(document.querySelector(".topbar")),
                         strip: wfRead(document.body, "::before") });
const wfSame = (a, b) => (!a && !b) || (!!a && !!b && a.backgroundImage === b.backgroundImage
  && a.backgroundColor === b.backgroundColor);
const wfStill = () => document.visibilityState !== "visible"
  || !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
//: The copy of one surface as it looked, put where it covers that surface and nothing above it.
function wfCopy(cls, place) {
  let el = document.querySelector(`.wf-copy.${cls}`);
  if (!el) {
    el = document.createElement("div");
    el.className = `wf-copy ${cls}`;
    el.setAttribute("aria-hidden", "true");
  }
  place(el);
  return el;
}
function wfFade(from, to) {
  const jobs = [];
  const back = wfBackdrop(), bar = document.querySelector(".topbar");
  if (from.back && back && !wfSame(from.back, to.back)) {
    jobs.push([wfCopy("wf-back", (el) => { if (back.nextElementSibling !== el) back.insertAdjacentElement("afterend", el); }), from.back]);
  }
  if (from.bar && bar && !wfSame(from.bar, to.bar)) {
    jobs.push([wfCopy("wf-bar", (el) => { if (bar.firstElementChild !== el) bar.insertAdjacentElement("afterbegin", el); }), from.bar]);
  }
  if (from.strip && to.strip && !wfSame(from.strip, to.strip)) {
    jobs.push([wfCopy("wf-strip", (el) => { if (el.parentNode !== document.body) document.body.appendChild(el); }), from.strip]);
  }
  if (!jobs.length) return;
  jobs.forEach(([el, look]) => {
    WF_PROPS.forEach((k) => { el.style[k] = look[k]; });
    el.style.transition = "none";
    el.style.opacity = "1";
    el.hidden = false;
  });
  void jobs[0][0].offsetWidth;                    // the copy is on screen, whole, before it starts to go
  jobs.forEach(([el]) => { el.style.transition = `opacity ${WF_MS}ms ease`; el.style.opacity = "0"; });
  clearTimeout(_wfTimer);
  _wfTimer = setTimeout(() => document.querySelectorAll(".wf-copy").forEach((el) => { el.hidden = true; }), WF_MS + 80);
}
function wfCheck() {
  _wfFrame = 0;
  const now = wfLooks();
  if (_wfLook && !wfStill()) wfFade(_wfLook, now);
  _wfLook = now;
}
/* THE LIGHT IS PAINTED AGAIN WHEN THE SCREEN HAS CHANGED (29 December 2026; the picture washfade.css tells of). The
   page over the light is cut into squares too, and an iPhone can leave some of those as they were when it is opened,
   turned or woken. So once the screen has a new width, or the reader is back from another app, and the page has been
   still a moment (app.js whenStill), the light's layer is taken out and made again, and the page over it is painted
   whole, once. The second is asked for by writing where the body's background starts, its own corner, in the other
   of two ways (0px, 0%): nothing moves, and WebKit repaints every square when the body's own look changes. */
const WF_SETTLE_MS = 700;
let _wfWide = 0, _wfAgain = 0;
function wfRepaint() {
  if (document.visibilityState !== "visible") return;         // the return to the page asks again
  const lights = [...document.querySelectorAll(".ambient, .amb-club, [data-wash]")];
  lights.forEach((el) => { el.style.display = "none"; });
  void document.body.offsetWidth;                             // gone, before it is made again
  lights.forEach((el) => { el.style.removeProperty("display"); });
  const own = document.body.style;
  own.backgroundPosition = own.backgroundPosition === "0px 0px" ? "0% 0%" : "0px 0px";
}
function wfRepaintSoon() {
  clearTimeout(_wfAgain);
  _wfAgain = setTimeout(() => {
    if (typeof whenStill === "function") whenStill("wf-repaint", wfRepaint); else wfRepaint();
  }, WF_SETTLE_MS);
}
function wfWatch() {
  if (_wfLook || typeof MutationObserver === "undefined" || !document.body) return;
  _wfLook = wfLooks();
  const soon = () => { if (!_wfFrame) _wfFrame = requestAnimationFrame(wfCheck); };
  const mo = new MutationObserver(soon);
  const watch = { attributes: true, attributeFilter: ["class", "style", "data-theme"] };
  [document.documentElement, document.body, document.getElementById("view-pbp")].forEach((el) => el && mo.observe(el, watch));
  // Back from another app or tab: what is painted now is the look, with nothing to fade from.
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") { _wfLook = wfLooks(); wfRepaintSoon(); }
  });
  window.addEventListener("pageshow", (e) => { if (e.persisted) wfRepaintSoon(); });
  // A new width is a phone opened, closed or turned; a height alone is the browser's own bar coming and going.
  _wfWide = window.innerWidth;
  window.addEventListener("resize", () => {
    if (window.innerWidth === _wfWide) return;
    _wfWide = window.innerWidth;
    wfRepaintSoon();
  });
}

/* The rest of the site's movement (the marker that glides between tabs, the bars that fill) comes with it. */
if (typeof loadRoom === "function" && !window.QB_STALE) {
  loadRoom("js/motion.js", "css/motion.css");
  // …and the drawings for a page with nothing on it yet.
  loadRoom("js/emptyart.js", "css/emptyart.css");
}

wfWatch();
