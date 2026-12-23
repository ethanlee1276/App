// One visible load and, after 15 continuous visible seconds, one engaged visit.
(() => {
  "use strict";
  if (navigator.globalPrivacyControl || navigator.doNotTrack === "1") return;
  const match = /^\/recap-nba-(00[0-9]{8})\.html$/.exec(location.pathname);
  if (!match) return;
  const campaign = "nba_" + match[1];
  const query = new URLSearchParams(location.search);
  const channels = ["instagram", "tiktok", "youtube", "threads", "x"];
  const source = query.get("utm_source");
  const tagged = query.getAll("utm_source").length === 1 && channels.includes(source)
    && query.getAll("utm_medium").length === 1 && query.getAll("utm_campaign").length === 1
    && query.get("utm_medium") === "organic_social"
    && query.get("utm_campaign") === campaign;
  const options = {credentials: "omit", referrerPolicy: "no-referrer", cache: "no-store"};
  function count(e) {
    fetch("/api/event", {...options, method: "POST", keepalive: true,
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({e, page: campaign + "_" + (tagged ? source : "direct")})
    }).catch(() => {});
  }
  fetch("/api/billing/status", options).then(r => r.ok ? r.json() : null).then(status => {
    if (status?.analytics !== true) return;
    let viewed = false, timer;
    function visible() {
      clearTimeout(timer);
      if (document.visibilityState !== "visible") return;
      if (!viewed) count("report_view");
      viewed = true;
      timer = setTimeout(() => {
        if (document.visibilityState !== "visible") return;
        document.removeEventListener("visibilitychange", visible);
        count("engaged_visit");
      }, 15000);
    }
    document.addEventListener("visibilitychange", visible);
    visible();
  }).catch(() => {});
})();
