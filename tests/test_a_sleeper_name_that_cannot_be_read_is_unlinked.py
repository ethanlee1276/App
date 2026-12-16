"""A Sleeper username the site can never look up is unlinked and named as the problem, not retried forever.

server.py forwards only allowlisted Sleeper paths, and a username there is letters, numbers and underscores
(`_SLEEPER_OK`). The Account form stored any text, so a display name with a space, or a period, went in. Since
2026-12-15 only a user Sleeper answers null for unlinks (a failing Sleeper keeps the link), so the 2026-12-16
review found such a name kept linked with "Sleeper didn't load. Your league is still linked. Reload the page in a
minute" on every visit, and nothing saying the name was the problem. An account with no league this season or last
read the same "reload in a minute", which no reload can fix.

Now both pages check the name against the server's rule, the Fantasy page unlinks one that fails and says why, and
an account with no league says that, with the way to the Account page. The Fantasy page's code runs in node against
a stand-in for /api/sleeper that applies server.py's own rule.
"""
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _src(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def _server_rule():
    src = _src("server.py")
    block = src[src.index("_SLEEPER_OK = re.compile("):src.index("def sleeper_path_ok(")]
    return "".join(re.findall(r'r"([^"]*)"', block))


HARNESS = r"""
const fs = require("fs");
const src = fs.readFileSync(process.argv[1], "utf8");
const cut = (a, b) => { const i = src.indexOf(a); return src.slice(i, src.indexOf(b, i)); };
const code = cut("async function sleeperGet(path) {", "\nasync function renderSleeperZone(")
  + cut("async function renderSleeperZone(d, errMsg) {", "\nfunction renderSleeperPanel(");
const name = src.includes("const SLEEPER_NAME = ") ? cut("const SLEEPER_NAME = ", "\n") : "";
const RULE = new RegExp(process.argv[2]);
const CASES = JSON.parse(process.argv[3]);
(async () => {
  const out = [];
  for (const c of CASES) {
    const store = { ff_user: c.username };
    const zone = { innerHTML: "" };
    const env = {
      document: { getElementById: (id) => (id === "sleeper-zone" ? zone : null) },
      localStorage: { getItem: (k) => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = v; },
                      removeItem: (k) => { delete store[k]; } },
      escapeHtml: (s) => String(s), icon: () => "",
      renderSleeperPanel: () => { zone.innerHTML = "PANEL"; }, renderLeagueDesk: () => {}, window: {},
      fetch: async (url) => {
        const path = url.replace("/api/sleeper/", "");
        let status = 200, body = [];
        if (c.down) { status = 502; body = { error: "Sleeper did not answer. Try again in a minute." }; }
        else if (!RULE.test(path)) { status = 404; body = { error: "unsupported sleeper path" }; }
        else if (path.startsWith("user/") && !path.includes("/leagues/")) body = c.users[decodeURIComponent(path.slice(5))] || null;
        else if (path.includes("/leagues/nfl/")) body = c.leagues[path.split("/").pop()] || [];
        return { ok: status === 200, status, json: async () => body };
      },
    };
    const fn = new Function(...Object.keys(env), name + "\n" + code + "\nreturn renderSleeperZone;")(...Object.values(env));
    await fn({}, undefined);
    out.push({ linked: store.ff_user || null, html: zone.innerHTML.replace(/\s+/g, " ").trim() });
  }
  process.stdout.write(JSON.stringify(out));
})();
"""

CASES = [
    {"username": "John Smith", "users": {}, "leagues": {}},
    {"username": "fan.name", "users": {}, "leagues": {}},
    {"username": "lapsed_fan", "users": {"lapsed_fan": {"user_id": "123"}}, "leagues": {}},
    {"username": "nobody_here", "users": {}, "leagues": {}},
    {"username": "real_fan", "users": {}, "leagues": {}, "down": True},
]


def _run(path=None):
    out = subprocess.run(["node", "-e", HARNESS, path or os.path.join(ROOT, "web", "js", "fantasy.js"),
                          _server_rule(), json.dumps(CASES)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


def test_a_name_the_server_cannot_read_is_unlinked_and_named():
    space, period, lapsed, nobody, down = _run()
    for got, name in ((space, "John Smith"), (period, "fan.name")):
        assert got["linked"] is None, got
        assert f"“{name}” isn’t a Sleeper username" in got["html"] and "Reconnect on the Account" in got["html"], got
        assert "Reload the page in a minute" not in got["html"], got
    assert nobody["linked"] is None and "No Sleeper user named" in nobody["html"], nobody


def test_an_account_with_no_league_keeps_its_link_and_is_not_told_to_reload():
    lapsed = _run()[2]
    assert lapsed["linked"] == "lapsed_fan", lapsed
    assert "No NFL league on lapsed_fan’s Sleeper account this season or last" in lapsed["html"], lapsed
    assert 'data-act="toAccount"' in lapsed["html"] and "Reload the page" not in lapsed["html"], lapsed


def test_a_sleeper_that_is_down_still_keeps_the_link():
    down = _run()[4]
    assert down["linked"] == "real_fan" and "Reload the page in a minute" in down["html"], down


def test_both_pages_check_the_name_by_the_server_s_rule():
    rule = re.search(r"user/(\[[^\]]+\]\{\d+,\d+\})", _server_rule()).group(1)
    assert f"const SLEEPER_NAME = /^{rule}$/;" in _src("web", "js", "fantasy.js")
    acct = _src("web", "js", "account.js")
    form = acct[acct.index("function renderFflSleeper("):acct.index("\nfunction ", acct.index("function renderFflSleeper(") + 10)]
    assert f"if (!/^{rule}$/.test(v)) return renderFflSleeper(" in form


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    if not shutil.which("node"):
        print("SKIP(node) the Sleeper zone in node — `apt install -y nodejs`")
        fns = [f for f in fns if "pages_check" in f.__name__]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
