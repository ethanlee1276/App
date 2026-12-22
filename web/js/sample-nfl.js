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
        const anchor = plans ? heading?.closest('[role="region"]')
          : host.querySelector('[data-intro="next"], [data-intro="done"]') || heading;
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
        } else anchor.after(link);
      }
      new MutationObserver(showSample).observe(host, {childList: true});
      showSample();
    }
    return;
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
      count("view");
      trial.addEventListener("click", () => count("sample_trial_click"));
    }).catch(() => {});
})();
