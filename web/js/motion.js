/* THE SITE MOVES UNDER YOUR FINGER (29 December 2026; the owner: "Better animations, better graphics, better ways the
   site moves and scrolls"). A room of its own, fetched after the first paint by js/washfade.js, so no first visit
   waits on it. Two things, and both only ever answer the reader's own tap:

   THE MARKER GLIDES. In a strip of tabs the chosen one's fill used to go out in one place and come on in another. It
   now travels: a copy of the fill starts where the old choice stood and comes to rest under the new one, beneath the
   words. The strip may be drawn afresh by the tap (most lists here are), so the new choice is looked for on the frames
   after it. The dot under the phone bar's icon travels the same way, whatever opened the page.

   BARS AND RINGS FILL, AND THE RECORD'S LINE DRAWS ITSELF. What a tap brings on to the screen fills to its number
   once, and the Record's chart is drawn from its first day to its last. Never on a live refresh, never while the page
   is being scrolled, and never below the fold: a phone repaints nothing it was not asked for.

   Transform alone, but for a ring's stroke (44 px across) and the chart's own edge. A reader who asked for less motion
   gets none. */
const MV_MS = 260, MV_FILL_MS = 620, MV_LINE_MS = 900, MV_OPEN_MS = 2500, MV_WAIT_FRAMES = 30;
const MV_EASE = "cubic-bezier(.3, .75, .2, 1)";
const MV_CHOSEN = '.active, .on, [aria-selected="true"], [aria-pressed="true"], [aria-current="page"]';
//: What fills, and how: "x" grows from its left edge, "ring" is a stroke of its own share of 100, "line" is drawn
//: from left to right. The Record marks its own two (data-mv-line, data-mv-bar): its classes are its sheet's alone
//: (tests/test_a_rooms_styles_are_its_own.py).
const MV_FILLS = [[".bp-ring > circle + circle", "ring"], [".gr-ring > circle + circle", "ring"], [".gr-winner-bar > i", "x"], ["[data-mv-bar] > i", "x"],
                  [".rb-bar > i", "x"], [".mk-prog > i", "x"], [".mk-svbar > i", "x"], [".ffp-mbar > i", "x"], [".cp-bar > i", "x"],
                  ["[data-mv-line] > svg", "line"]];
const mvStill = () => document.visibilityState !== "visible"
  || !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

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
  const bare = look.image === "none" && /^(transparent|rgba\([^)]*,\s*0\))$/.test(look.color);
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
let _mvOpen = 0, _mvSeen = new Map(), _mvWatch = null, _mvShut = 0;
function mvFill() {
  const now = performance.now();
  if (now > _mvOpen || mvStill()) return;
  const page = document.querySelector(".view.active") || document.body;
  const foot = window.innerHeight;
  for (const [sel, how] of MV_FILLS) {
    const all = page.querySelectorAll(sel);
    for (let i = 0; i < all.length; i++) {
      const el = all[i];
      if (el._mv) continue;
      const box = el.getBoundingClientRect();
      if (box.top > foot) break;                                   // the rest of this kind is below the fold
      el._mv = 1;
      if (!box.width || box.bottom < 0) continue;
      const key = `${sel}|${i}`, began = _mvSeen.get(key);
      if (began != null && now - began > (how === "line" ? MV_LINE_MS : MV_FILL_MS)) continue;     // drawn again: it has filled already
      if (began == null) _mvSeen.set(key, now);
      const run = el.animate(how === "ring" ? [{ strokeDasharray: "0 100" }, { strokeDasharray: getComputedStyle(el).strokeDasharray }]
        : how === "line" ? [{ clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0 0 0)" }]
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
  const main = document.querySelector("main") || document.body;
  main.querySelectorAll(MV_FILLS.map((f) => f[0]).join(",")).forEach((el) => { el._mv = 1; });   // what is there already stays
  if (!_mvWatch) {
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
  document.addEventListener("click", onTap, true);
  document.addEventListener("keydown", (e) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") onTap(e); }, true);
  // The reader's own scroll, not the page's: a page opened from half way down is put back at its top by the app.
  ["wheel", "touchmove"].forEach((k) => window.addEventListener(k, mvHush, { passive: true }));
  mvBar();
}
mvStart();
