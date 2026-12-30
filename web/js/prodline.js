/* EACH PRODUCT'S OWN LINE, IN THE RECORD'S LANGUAGE (9 December 2026; the December audit's section 11,
   docs/QELLYS_FULL_AUDIT_PROMPT.md: "Every product's page leads with its own line in the Record's language ('hit X% ·
   we said Y% · the price said Z%'), plus units", "Parlay and SGPX units carry the 'graded at our take price' label",
   and "When a product is losing over a meaningful sample, its page says so plainly and points to what is working").

   One line under a product page's head for the league in view, from the record's `product_lines` (engine/ledger
   product_lines: the Record page's own numbers, in the slim copy app.js loadRecordOnce reads): its hit rate, the
   chance we gave its picks, the price's break-even, its units and how many settled. Best Parlays carries two, the
   game parlays and the SGPX, the Record page's two families, each "at our take price". A product down over PL_MIN
   settled says so and names the league's products that are up at the prices they were posted at (a take-price
   family is not named there: its units are not a book's). One under PL_MIN says how far one standard error moves its
   units ("Not proven yet"), the UFC page's fight picks among them. Loaded the first time a product page opens (app.js
   prodLine), never on the first visit. */
(function () {
  const PL_MIN = 100;
  //: The products each page leads with, in order.
  const PL_VIEWS = { likely: ["likely"], edge: ["edge"], reportpicks: ["report"], props: ["overunder"],
                     potd: ["potd"], longshots: ["longshots"], bestparlays: ["parlays", "sgpx"], ufc: ["ufc"] };
  const PL_NAME = { likely: "Most Likely", edge: "Edge", report: "Game report picks", overunder: "Over/Under",
                    potd: "Pick of the Day", longshots: "Long shots", parlays: "Game parlays", sgpx: "SGPX parlays",
                    ufc: "Fight picks" };

  // A product's line in a league: {settled, win_rate, said, breakeven, net_units[, take]}, or null.
  function block(rec, product, sport) {
    const lines = (rec && rec.product_lines) || {};
    return (lines[product] || {})[sport] || null;
  }
  const pct = (x) => `${(100 * Number(x)).toFixed(1)}%`;
  function units(u) {
    const r = Math.round(Number(u || 0) * 100) / 100;
    return `${r > 0 ? "+" : r < 0 ? "−" : ""}${Math.abs(r).toFixed(2)}u`;
  }
  function esc(s) { return typeof escapeHtml === "function" ? escapeHtml(s) : String(s); }

  // The line's words for a product in a league, "" when it has nothing settled.
  function lineHTML(rec, product, sport) {
    const b = block(rec, product, sport);
    if (!b || !b.settled) return "";
    const lg = typeof lgCode === "function" ? lgCode(sport) : String(sport).toUpperCase();
    const said = b.said != null ? ` · we said ${pct(b.said)}` : "";
    const price = b.breakeven != null ? ` · the price said ${pct(b.breakeven)}` : "";
    let html = `<b>${esc(PL_NAME[product])}, ${esc(lg)}:</b> hit ${pct(b.win_rate || 0)}${said}${price} · ${
      units(b.net_units)}${b.take ? " at our take price" : ""} on ${Number(b.settled).toLocaleString()} settled.`;
    // NOT PROVEN YET: under PL_MIN settled, how far one standard error moves the units (each pick a win at the rate
    // it hit, paid at the price's break-even, at its average stake), so a small sample's units read as what they are.
    if (b.settled < PL_MIN && b.breakeven && !b.take) {
      const w = Number(b.win_rate) || 0, stake = b.staked ? Number(b.staked) / b.settled : 1;
      const se = Math.sqrt(b.settled * w * (1 - w)) * stake / Number(b.breakeven);
      html += ` Not proven yet: on ${Number(b.settled).toLocaleString()} settled, one standard error is ±${se.toFixed(2)}u.`;
    }
    if (b.settled >= PL_MIN && Number(b.net_units) < 0) {
      const up = Object.keys(PL_NAME).filter((k) => k !== product)
        .map((k) => [k, block(rec, k, sport)])
        .filter(([, x]) => x && !x.take && x.settled >= PL_MIN && Number(x.net_units) > 0);
      html += ` <span style="color:var(--bad)">Losing over this sample.</span>${up.length ? ` Up in the ${esc(lg)}: ${
        up.map(([k, x]) => `${esc(PL_NAME[k])} ${units(x.net_units)}`).join(", ")}.` : ""}`;
    }
    // What the count holds, where it is not one a bet (the fight picks': ledger._each_fight_once, 30 December 2026).
    return b.note ? `${html} ${esc(b.note)}` : html;
  }

  // WHERE A BET GOES FROM HERE (29 December 2026). Each of these pages ended at its last card, while its picks go on to
  // the Live tab and then the Record: one line at the foot says so and goes there, to the Record's own tab for the page.
  const PL_NEXT = { likely: "picks", props: "picks", reportpicks: "reports", bestparlays: "parlays", edge: "receipts",
                    longshots: "more" };
  function nextHTML(view) {
    if (!PL_NEXT[view]) return "";
    return `Once a game starts, follow its ${view === "bestparlays" ? "parlays" : "picks"} on <a href="#live">the Live tab</a>. `
      + `How the finished ones did is on <a href="#record" data-rec-tab="${PL_NEXT[view]}">the Record</a>.`;
  }
  function foot(view, sec) {
    let el = sec.querySelector(":scope > .prodnext");
    if (!el) {
      if (!nextHTML(view)) return;
      el = document.createElement("p");
      el.className = "board-legend prodline prodnext";
      el.innerHTML = nextHTML(view);
      el.addEventListener("click", (e) => {
        const a = e.target.closest("[data-rec-tab]");
        if (a) _subtab.record = a.dataset.recTab;
      });
    }
    if (sec.lastElementChild !== el) sec.append(el);
  }

  // Draw the open page's lines under its head (app.js prodLine calls it each time a product page is shown or drawn).
  window.prodLineFill = async function (view) {
    const products = PL_VIEWS[view];
    const sec = typeof document !== "undefined" ? document.getElementById(`view-${view}`) : null;
    // Most Likely's cards wear the price on the ring and the last ten games (js/likelytop.js), fetched with this line.
    if (view === "likely" && typeof loadRoom === "function") loadRoom("js/likelytop.js", "css/likelytop.css");
    if (sec) foot(view, sec);
    if (!products || !sec || typeof loadRecordOnce !== "function") return;
    let rec = null;
    try { rec = await loadRecordOnce(); } catch (e) { if (view !== "likely") return; }
    if (state.view !== view) return;
    let html = products.map((p) => lineHTML(rec, p, p === "ufc" ? "ufc" : state.sport)).filter(Boolean).join("<br>");
    let el = sec.querySelector(":scope > .prodline:not(.prodnext)");
    // Keep the space and the explanation when the new league has no line.
    if (view === "likely" && el) {
      if (!el.dataset.fallback) el.dataset.fallback = el.innerHTML;
      if (!html) html = el.dataset.fallback;
    }
    if (!html) { if (el) el.remove(); return; }
    if (!el) {
      el = document.createElement("p");
      el.className = "board-legend prodline";
      const head = sec.querySelector(":scope > .picks-head, :scope > .section-title");
      if (head) head.after(el); else sec.prepend(el);
    }
    if (el.innerHTML !== html) el.innerHTML = html;
  };
  window.QBProdLine = { block, lineHTML, nextHTML, PL_VIEWS };
})();
