/* Double-doubles and triple-doubles (engine/nbadoubles, 7 December 2026), the NBA's second Long Shots market:
   loaded by the Long Shots page when the NBA board carries one (app.js renderLongShots) and drawn under the first
   basket's board, in its rows. The picks themselves ride the page's own cards above it (`long_shots`); this is every
   priced player by our chance against the book's, then each unpriced game's likeliest with the price that would
   make each a pick. Ethan, 2026-12-07: "if we think anyone that game will get a triple double or double double ...
   like +300 and up". */
function dblCarry(r) {
  const words = { pts: "points", reb: "rebounds", ast: "assists", stl: "steals", blk: "blocks" };
  const c = (r.carry || []).map((s) => words[s] || s);
  return c.length ? `through ${c.slice(0, -1).join(", ")}${c.length > 1 ? " and " : ""}${c[c.length - 1]}` : "";
}

function dblPct(p) {
  return p == null || !isFinite(Number(p)) ? "—" : `${(Number(p) * 100).toFixed(0)}%`;
}

function dblRowHTML(r, i) {
  const ev = r.ev != null && isFinite(Number(r.ev)) ? Number(r.ev) : null;
  const evTxt = ev == null ? "EV —" : `${ev > 0 ? "+" : ""}${(ev * 100).toFixed(0)}% EV`;
  const proj = r.proj || {};
  const line = ["pts", "reb", "ast"].map((s) => proj[s] != null ? `${Number(proj[s]).toFixed(1)} ${s}` : "")
    .filter(Boolean).join(" · ");
  return `<div class="ls-row drow hd-row hd-edge">
    <span class="hd-rank">${i + 1}</span>
    <span class="pick-id">${playerAvatar(r.player, r.team, { size: 30, headshot: r.headshot })}</span>
    <span class="hd-what"><b>${escapeHtml(r.player)}</b>
      <span>${escapeHtml(r.market_label)} · ${escapeHtml(teamName(r.team))} vs ${escapeHtml(teamName(r.opponent))}
        · ${dblPct(r.raw_prob)} by our numbers ${escapeHtml(dblCarry(r))}${line ? ` · projected ${escapeHtml(line)}` : ""}${
        r.status ? ` · listed ${escapeHtml(r.status)}` : ""}</span></span>
    <span class="hd-state"><span class="hd-num"><span class="hd-o">${oddsTxt(r.odds)}</span>
      <span class="hd-p flat">ours ${dblPct(r.prob)} · market ${dblPct(r.fair_prob != null ? r.fair_prob : r.implied_prob)}</span></span>
      <span class="hd-vs">${evTxt} at this price${r.odds < 300 ? " · under +300, never a pick" : ""}</span></span></div>`;
}

function dblOursHTML(rows) {
  rows = (rows || []).filter((r) => !rowStarted(r));
  if (!rows.length) return "";
  const games = [];
  rows.forEach((r) => {
    let g = games.find((x) => x.k === r.game);
    if (!g) games.push(g = { k: r.game, r, rows: [] });
    g.rows.push(r);
  });
  const row = (r) => `<div class="ls-row drow hd-row hd-edge">
    <span class="pick-id">${playerAvatar(r.player, r.team, { size: 30, headshot: r.headshot })}</span>
    <span class="hd-what"><b>${escapeHtml(r.player)}</b>
      <span>${escapeHtml(r.market_label)} · ${escapeHtml(teamName(r.team))} · ${dblPct(r.prob)} by our numbers
        ${escapeHtml(dblCarry(r))}</span></span>
    <span class="hd-state"><span class="hd-num"><span class="hd-o">${r.need_odds ? `${oddsTxt(r.need_odds)} or longer` : "—"}</span>
      <span class="hd-p flat">${r.need_odds ? "the price that makes it a pick" : "no price we take makes it one"}</span></span></span></div>`;
  return `<div class="section-title">Not priced yet
    <span class="sub">— who could get there by our numbers, and the price that would make each a pick.</span></div>
    ${foldRowsHTML(games.map((g) => `<div class="card" style="padding:0"><div class="mp-head">${escapeHtml(g.r.matchup || g.k)}
      <span class="mini">${escapeHtml(whenLabel(g.r.game_date, g.r.game_kickoff))}</span></div>${g.rows.map(row).join("")}</div>`),
      { after: 4, what: "games" })}`;
}

function renderDoubles() {
  const host = document.getElementById("ls-doubles");
  const b = (state.data || {}).doubles;
  if (!host || !b) return;
  const rows = (b.rows || []).filter((r) => !rowStarted(r));
  const n = (b.picks || []).filter((r) => !rowStarted(r)).length;
  const win = (b.window || []).length === 2 ? `+${b.window[0]} to +${b.window[1]}` : "+300 and longer";
  host.innerHTML = `<div class="section-title">Double-doubles and triple-doubles
      <span class="sub">— ${escapeHtml(win)}, our chance against the price. ${n
        ? `${n} ${pluralWord(n, "pick")} on the cards above.` : "No price beats our chance by 10% yet."}
      Our chance is pulled halfway to the market’s before it is judged. Tracked on paper.</span></div>
    ${rows.length ? `<div class="card" style="padding:0">${rows.map(dblRowHTML).join("")}</div>`
      : `<div class="ls-note">${escapeHtml(b.why || "Double-double prices post on game day.")}</div>`}
    ${dblOursHTML(b.ours)}`;
}
window.renderDoubles = renderDoubles;
