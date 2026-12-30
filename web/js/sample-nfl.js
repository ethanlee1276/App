(() => {
  const incoming = new URLSearchParams(location.search);
  const tags = new URLSearchParams();
  for (const key of ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"]) {
    const value = incoming.get(key);
    if (value && /^[a-z0-9_-]{1,64}$/i.test(value)) tags.set(key, value);
  }
  const query = tags.toString() ? "?" + tags : "";
  if (location.pathname !== "/sample-nfl.html") {
    const footer = document.getElementById("sample-report-link");
    if (footer) footer.search = query;
    for (const host of document.querySelectorAll("#view-signup, #view-paywall")) {
      function showSample() {
        // Use the intro actions and page headings. Account owns its layout classes.
        const heading = host.querySelector("h1");
        const plans = host.id === "view-paywall";
        // Not once the account is made: it stood between "Follow your teams" and its own sentence, a way out mid-step.
        const anchor = plans ? heading?.closest('[role="region"]')
          : host.querySelector('[data-intro="next"], [data-intro="done"]') || (host.querySelector(".acct-email") && heading);
        if (!anchor || host.querySelector(".sample-link")) return;
        const link = document.createElement("a");
        link.className = "btn ghost sample-link";
        link.href = "/sample-nfl.html" + query;
        link.textContent = "Read a free sample report.";
        if (plans) {
          const row = document.createElement("div");
          row.style.cssText = "display:flex;justify-content:center;padding:16px 0 12px";
          row.append(link);
          anchor.before(row);
        } else {
          link.style.cssText = "display:flex;align-items:center;justify-content:center;text-decoration:none";
          anchor.after(link);
        }
      }
      new MutationObserver(showSample).observe(host, {childList: true});
      showSample();
    }
    return;
  }
  // Where they came from, as app.js anSource says it, for the visit alone.
  function cameFrom() {
    const named = {instagram: "instagram", ig: "instagram", x: "x", twitter: "x", tiktok: "tiktok", youtube: "youtube"};
    const utm = (incoming.get("utm_source") || "").toLowerCase();
    if (Object.hasOwn(named, utm)) return named[utm];
    if (!utm && incoming.get("utm_medium") === "social") return "social";
    if (utm || incoming.get("utm_campaign")) return "campaign";
    const nets = [[/(^|\.)instagram\.com$|^com\.instagram\.android$/, "instagram"],
      [/(^|\.)(t\.co|x\.com|twitter\.com)$|^com\.twitter\.android$/, "x"], [/(^|\.)tiktok\.com$|musically$/, "tiktok"],
      [/(^|\.)(youtube\.com|youtu\.be)$|android\.youtube$/, "youtube"],
      [/^(mail|inbox|outlook)\./, "referral"], [/google\.|bing\.com$|duckduckgo\.com$|search\.yahoo\.com$/, "search"],
      [/(facebook|fb|reddit|discord|snapchat|threads|linkedin)\.(com|net)$|barcelona$/, "social"]];
    let host = "";
    try { host = new URL(document.referrer).hostname.replace(/^www\./, ""); } catch (e) { /* none was sent */ }
    if (host && host !== location.hostname.replace(/^www\./, "")) return (nets.find(([re]) => re.test(host)) || [0, "referral"])[1];
    const ua = navigator.userAgent || "";
    if (/\bInstagram\b/.test(ua) || (incoming.has("igsh"))) return "instagram";
    if (/\bTwitter/.test(ua) || incoming.has("twclid")) return "x";
    if (/\b(musical_ly|BytedanceWebview|TikTok)/.test(ua) || incoming.has("ttclid")) return "tiktok";
    return incoming.has("fbclid") ? "social" : "direct";
  }
  // One visit a tab and one person an hour a browser, on the keys app.js
  // keeps (anVisit, anPerson), so going on into the site is not a second.
  function arrived() {
    if (document.visibilityState === "hidden") {
      document.addEventListener("visibilitychange", arrived, {once: true});
      return;
    }
    const src = cameFrom();
    const send = (e, page) => fetch("/api/event", {method: "POST", keepalive: true, referrerPolicy: "no-referrer",
      headers: {"Content-Type": "application/json"}, body: JSON.stringify({e, page, src})}).catch(() => {});
    try {
      if (!sessionStorage.getItem("qb.visit")) send("visit", "sample_nfl");
      sessionStorage.setItem("qb.visit", "1");
      const hour = new Date().toISOString().slice(0, 13);
      const day = new Intl.DateTimeFormat("en-CA", {timeZone: "America/New_York"}).format(new Date());
      const was = (localStorage.getItem("qb.on") || "").split("|");
      if (was[0] !== hour) {
        localStorage.setItem("qb.on", hour + "|" + day);
        send("person", was[1] === day ? "hour" : "new");
      }
    } catch (e) { send("visit", "sample_nfl"); }
  }
  const trial = document.getElementById("trial");
  for (const link of [trial, document.getElementById("record")]) link.search = query;
  fetch("/api/billing/status", {cache: "no-store", referrerPolicy: "no-referrer"})
    .then(r => r.ok ? r.json() : null).then(status => {
      if (!status) return;
      const monthly = (status.plans || []).find(p => p.id === "monthly");
      if (monthly && monthly.ready && monthly.cents === 2500 && status.trial_days === 3 &&
          status.trial_plan === "monthly" && !status.signed_in) {
        document.getElementById("offer").hidden = false;
      }
      if (status.analytics !== true) return;
      const source = tags.get("utm_campaign") === "nfl_sample" ? tags.get("utm_source") : null;
      const channel = ["instagram", "newsletter", "partner"].includes(source) ? source : "other";
      function count(e) {
        fetch("/api/event", {method: "POST", keepalive: true, referrerPolicy: "no-referrer",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({e, page: "sample_nfl_" + channel,
            src: tags.has("utm_source") || tags.has("utm_campaign") ? "campaign" : "direct"})
        }).catch(() => {});
      }
      arrived();
      count("view");
      trial.addEventListener("click", () => count("sample_trial_click"));
    }).catch(() => {});
})();
