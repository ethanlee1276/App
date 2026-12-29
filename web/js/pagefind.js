/* THE SEARCH FINDS OUR OWN PAGES (29 December 2026). The one search box looked up players and teams only: "parlays",
   "bankroll" or "cancel" answered "No NFL players match". Each page here carries what it is for in a line and the
   words people use for it. A page in the side menu takes its name from the menu's own button and opens by pressing it,
   so the two never say different things, and a page the menu hides (another league's, a switched-off one) is not
   offered. Loaded with the first letter searched (app.js renderTeamHits). */
const PGF_MAX = 3;
//: What people type around the word that matters.
const PGF_FILLER = new Set(("a an and are at can do does find for get go how i in is it list me my of on or our "
  + "page pages see show tab the to view want what whats when where which who with you your").split(" "));
//: [where it is (the side menu's button, or "#address"), its name when the menu has none, what it is for, its words]
const PGF_PAGES = [
  ["view:recommended", "Home", "Today's games and where to start", "home dashboard main start today tonight games schedule slate board"],
  ["view:likely", "", "The picks most likely to hit, by our numbers", "most likely picks best picks safest props player props likeliest today's picks tonight's picks bets locks"],
  ["view:reportpicks", "", "Every bet from our game reports, game by game", "report picks game reports reports breakdown preview matchup analysis write up best bets"],
  ["view:bestparlays", "", "Every parlay from our game reports, best first", "parlays parlay same game parlay sgp two leg three leg tickets touchdown parlay accumulator"],
  ["#reportpicks", "SGPX", "Our strongest picks from different games, on Report Picks", "sgpx cross game parlay multi game parlay"],
  ["view:props", "", "Every player line we call, over or under", "over under overs unders player lines totals prop lines"],
  ["view:longshots", "", "Bigger prices, smaller chances", "long shots longshots touchdown scorer anytime td home runs first basket goal scorers"],
  ["view:edge", "", "Where our number beats the book's price", "edge picks edge value ev plus ev expected value model picks"],
  ["#potd", "Pick of the Day", "One pick in every league, free", "pick of the day potd free pick daily pick top pick"],
  ["view:live", "", "Games on now, and our bets as they play", "live now scores scoreboard in play box score play by play tracker"],
  ["sport:record", "", "Every pick we posted, won or lost", "record results history wins losses won lost profit units roi last night yesterday how did we do track record"],
  ["sport:mybets", "", "The bets you logged and how they went", "my bets my tickets my picks bet slip betslip tracker log a bet sync open bets"],
  ["view:sim", "", "Each game played 10,000 times", "sim games simulation simulator simulated projected score predictions"],
  ["view:ask", "", "Ask about a player, a game or a bet", "ask qellys chat question help assistant ai bot"],
  ["subtab:gamebets", "", "Moneyline, spread and total for every game", "game lines moneyline money line spread spreads point spread odds totals"],
  ["view:scanner", "", "Every book's price, side by side", "line shopping best price best odds compare books sportsbooks fanduel draftkings arbitrage arb middle"],
  ["view:futures", "", "Titles, awards and season prices", "futures championship super bowl winner mvp awards outrights world series stanley cup"],
  ["view:race", "", "Who is in, who is out and what decides it", "playoff race playoffs bracket seeds seeding clinch wild card standings playoff picture"],
  ["view:injuries", "", "Who is out, who is in and the latest news", "injuries injury report inactives out questionable news lineups starters headlines tonight today"],
  ["view:weather", "", "Wind, rain and roofs for tonight's games", "weather wind rain snow roof temperature forecast"],
  ["view:trending", "", "Who is climbing and who is falling", "trending hot cold streaks form movers players"],
  ["view:rosters", "", "Every team's players", "rosters roster squad depth chart team players"],
  ["view:standings", "", "Team records and where each side ranks", "rankings standings power rankings defense rankings offense rankings team stats"],
  ["view:tools", "", "Calculators for odds, parlays and bet size", "toolbox tools calculator odds converter parlay calculator kelly hedge no vig"],
  ["view:alerts", "", "Tell me when a player, team or price moves", "alerts notifications notify push reminders watch"],
  ["view:streak", "", "One free pick a day, how long can you go", "streak contest game leaderboard free to play"],
  ["view:bankroll", "", "Your money, your unit size and how it is going", "bankroll unit size staking money management budget"],
  ["sport:fantasy", "", "Drafts, starts, waivers and trades", "fantasy draft start sit waivers trade sleeper lineup"],
  ["sport:crypto", "", "Coins, charts and what moved", "crypto bitcoin ethereum coins rocket radar memecoins"],
  ["sport:intel", "", "Prediction markets and where the money is", "predict prediction markets polymarket kalshi whales"],
  ["sport:lab", "", "What we tested and what the numbers said", "lab experiments tests calibration research"],
  ["view:zeno", "", "Zeno's own picks and record", "zeno zenos picks capper"],
  ["view:feed", "", "Posts, profiles and tails", "social feed posts friends follow profiles tail community discord"],
  ["sport:methodology", "", "How each number is made", "methodology method how it works model explained math what's new changelog updates"],
  ["sport:status", "", "What is up to date and what is late", "status down broken not working updating late outage"],
  ["sport:why", "", "What we do that others don't", "why us compare"],
  ["sport:features", "", "Everything on the site, in one list", "features everything guide tour what is here"],
  ["sport:about", "", "Who we are and how to reach us", "about contact support email help"],
  ["#account", "Your account", "Your plan, your card, your password and settings", "account settings profile plan subscription subscribe unsubscribe free trial billing cancel refund payment card password username log out sign out sign in login delete my account theme dark mode light mode"],
  ["#messages", "Messages", "Your friends and what they sent", "messages inbox dm friends chat"],
  ["#simple", "Simple view", "Every league's best picks and parlays on one list", "simple view simplified easy best right now"],
];
//: The side menu's button for a page, or null when it has none there or the menu hides it.
function pgfButton(ref) {
  const b = document.querySelector(moreSelector(ref));
  return b && !b.hidden ? b : null;
}
function pageHits(q) {
  const typed = searchNorm(String(q || "").replace(/['’]/g, "")).split(" ").filter(Boolean);
  const words = typed.filter((w) => !PGF_FILLER.has(w));
  if (words.join("").length < 3) return [];
  const hits = [];
  PGF_PAGES.forEach(([ref, title, says, said]) => {
    const btn = ref[0] === "#" ? null : pgfButton(ref);
    if (ref[0] !== "#" && !btn) return;
    const name = title || morePillLabel(btn);
    const own = searchNorm(name.replace(/['’]/g, "")).split(" ");
    const all = new Set([...own, ...searchNorm(said.replace(/['’]/g, "")).split(" ")]);
    // Every word typed starts a word of the page's, or is one with an s on it.
    const has = (list, w) => list.some((x) => x.startsWith(w) || (x.length > 3 && w === `${x}s`));
    if (!words.every((w) => has([...all], w))) return;
    const inName = words.filter((w) => has(own, w)).length;
    // The phrase as typed counts for more than its words apart: "best parlay" is not "best price … parlay calculator".
    const phrase = ` ${searchNorm(said)} `.includes(` ${words.join(" ")}`) ? 1 : 0;
    const whole = words.every((w) => [...all].includes(w)) ? 1 : 0;
    hits.push({ ref, name, says, rank: inName * 4 + phrase * 2 + whole });
  });
  return hits.sort((a, b) => b.rank - a.rank).slice(0, PGF_MAX);
}
function pageHitsDraw(q) {
  const under = document.getElementById("team-hits");
  if (!under) return;
  let host = document.getElementById("page-hits");
  if (!host) {
    host = document.createElement("div");
    host.id = "page-hits"; host.className = "pgf-hits";
    under.after(host);
    host.addEventListener("click", (e) => {
      const row = e.target.closest(".pgf-row");
      if (!row) return;
      const btn = row.dataset.ref[0] === "#" ? null : pgfButton(row.dataset.ref);
      if (btn) btn.click(); else location.hash = row.dataset.ref;
    });
  }
  const hits = pageHits(q);
  host.hidden = !hits.length;
  host.innerHTML = hits.length ? `<div class="section-title minor">${hits.length === 1 ? "A page" : "Pages"}</div>
    ${hits.map((h) => `<button type="button" class="pgf-row" data-ref="${escapeAttr(h.ref)}"><b>${escapeHtml(h.name)}</b><span>${
      escapeHtml(h.says)}</span></button>`).join("")}` : "";
}
