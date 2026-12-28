"""The desk does one thing to several accounts at once, names every one of them first, and never touches the owner's own.

The owner, 28 December 2026: "I also want to be able to select one or more accounts from the account list, so I can select
them all and delete them all, or select a couple and delete them, or select a couple and promote them, or whatever".
engine/owneraccounts act_many(), web/js/owner.js SEVERAL AT ONCE. These hold:

  * free access, the badge, signing out, suspending, lifting, leaving out of the counts and deleting, to a list of
    accounts, with an answer for each and a line in the record for each it was done to;
  * the owner's own accounts (listed, the site's, the founder's, marked) are refused every one of them, whatever is sent,
    and the rest of the list still goes through;
  * an account Stripe can still charge is neither suspended nor deleted, alone or in a list;
  * deleting takes the words "delete N", N the number of accounts named: anything else deletes nobody;
  * a list that is empty, too long or not account numbers does nothing at all; one named twice is one account;
  * one account that fails leaves the others done and is said;
  * the door answers the owner and nobody else, and a hundred accounts fit in one request;
  * the page: a tick on each row but the owner's own, "Select all" of what is shown, a panel naming every account it is
    about to touch and every one it will leave with why, a hundred to a request, and what the server left alone said after;
  * while the list is by number alone, an account is chosen where it says who it is, opened or found, and nowhere else: the
    panel still names every one of them;
  * in a browser: the ticks, the panel, the words typed and the accounts gone, with the owner's still there; and the same
    by number alone, from one opened account to the next.

Run directly: `python3 tests/test_several_accounts_at_once.py` (QB_BROWSER_TESTS=1 for the browser check).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_TMP = Path(tempfile.mkdtemp())

from engine import accounts as A                                  # noqa: E402
from engine import billing as B                                   # noqa: E402
from engine import ownerdesk as OD                                # noqa: E402
from engine import owneraccounts as OA                            # noqa: E402
from engine import siteowners as SO                               # noqa: E402
from engine import socialfeed as SF                               # noqa: E402

A.DB_PATH = _TMP / "accounts.db"
OD.PREFS_PATH = _TMP / "owner_desk.json"
OA.POLICY = _TMP / "privacy.html"
OA.POLICY.write_text("<p>The same page lists every account by who it is, newest first.</p>", encoding="utf-8")
READ = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")   # noqa: E731
PASS = "correct horse battery"
NOW = time.time()
DAY = 86400


def _db():
    conn = A.connect(str(Path(tempfile.mkdtemp(dir=_TMP)) / "a.db"))
    B.init(conn)
    OA.init(conn)
    SO.init(conn)
    SF.ensure_tables(conn)
    return conn


def _user(conn, email, handle=None, made=NOW - 5 * DAY):
    uid = int(A.create_user(conn, email, PASS, confirmed=True)[1]["id"])
    conn.execute("UPDATE users SET created_at = ?, last_seen = ? WHERE id = ?", (made, NOW - 60, uid))
    conn.commit()
    if handle:
        assert SF.profile_set(conn, uid, handle, "")[0] == 200
    return uid


def _sub(conn, uid, status="active", leaving=0):
    conn.execute("INSERT INTO subscriptions (user_id, customer_id, subscription_id, status, period_end, updated_at, plan, "
                 "cancel_at_end, started_at) VALUES (?,?,?,?,?,?,'monthly',?,?)",
                 (uid, f"cus_{uid}", f"sub_{uid}", status, NOW + 9 * DAY, NOW, leaving, NOW - DAY))
    conn.commit()


def _owners(conn):
    """Four accounts of the owner's, each theirs in a different way."""
    listed = _user(conn, "listed@example.com", "ListedOwner")
    assert SO.add(conn, "listed@example.com")[0]
    site = _user(conn, "site@example.com")
    assert SF.claim(conn, "site@example.com", "Qellys_Book", name="Qellys Book")[0] == 200
    boss = _user(conn, "boss@example.com", "TheBoss")
    assert SF.crown(conn, "boss@example.com")[0] == 200
    test = _user(conn, "tester@example.com", "JustTesting")
    assert OA.act(conn, test, "mine")[0] == 200
    return [listed, site, boss, test]


def _there(conn, ids):
    return [i for i in ids if conn.execute("SELECT 1 FROM users WHERE id = ?", (i,)).fetchone()]


def _ok(out):
    return [r["id"] for r in out["results"] if r["ok"]]


def _dump(conn, ids):
    """Everything the actions could change of these accounts."""
    marks = ",".join("?" * len(ids))
    return {t: [tuple(r) for r in conn.execute(f"SELECT * FROM {t} WHERE {'id' if t == 'users' else 'user_id'} IN ({marks}) ORDER BY 1", ids)]
            for t in ("users", "feed_profiles", "sessions", "owner_grants", "own_accounts", "subscriptions")}


def test_each_thing_to_several_with_an_answer_for_each():
    conn = _db()
    a, b, c = _user(conn, "a@example.com", "fan_a"), _user(conn, "b@example.com", "fan_b"), _user(conn, "c@example.com")
    for u in (a, b, c):
        A.start_session(conn, u)
    code, out = OA.act(conn, [a, b, c], "grant", {"days": 30}, now=NOW)
    assert code == 200 and out["done"] == "grant" and out["n"] == 3 and _ok(out) == [a, b, c], out
    assert all(OA.granted(conn, u, NOW) and OA.granted(conn, u, NOW) > NOW + 28 * DAY for u in (a, b, c))
    code, out = OA.act(conn, [a, b, c], "verify")
    assert code == 200 and _ok(out) == [a, b] and "no username" in out["results"][2]["error"], out
    assert SF.profile_of(conn, a)["verified"] and SF.profile_of(conn, b)["verified"]
    assert OA.act(conn, [a], "verify")[1]["results"][0]["ok"] is False, "it has the badge already, and says so"
    assert _ok(OA.act(conn, [b, c], "unverify")[1]) == [b] and not SF.profile_of(conn, b)["verified"] and SF.profile_of(conn, a)["verified"]
    assert _ok(OA.act(conn, [a, b], "ungrant")[1]) == [a, b] and not OA.granted(conn, a, NOW) and OA.granted(conn, c, NOW)
    sessions = lambda: conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]      # noqa: E731
    assert sessions() == 3 and _ok(OA.act(conn, [a, b], "signout")[1]) == [a, b] and sessions() == 1
    assert _ok(OA.act(conn, [a, b], "suspend")[1]) == [a, b] and OA.card(conn, a)["suspended"] and not OA.card(conn, c)["suspended"]
    code, out = OA.act(conn, [a, b, c], "unsuspend")
    assert _ok(out) == [a, b] and out["results"][2]["error"], out
    assert _ok(OA.act(conn, [c], "mine")[1]) == [c] and c in SO.own_ids(conn)
    # Each it was done to has its own line, and nothing is written for the ones it was not.
    assert [r["action"] for r in OA.card(conn, b)["log"]] == ["unsuspend", "suspend", "signout", "ungrant", "unverify", "verify", "grant"]
    assert [r["action"] for r in OA.card(conn, c)["log"]] == ["mine", "grant"]
    for action in ("rename", "unmine", "nonsense", ""):
        assert OA.act(conn, [a, b], action)[0] == 400, action


def test_the_owners_own_are_never_touched_whatever_is_sent():
    conn = _db()
    mine = _owners(conn)
    for action in OA.MANY:
        fan = _user(conn, f"{action}@example.com", f"fan_{action}")
        if action == "unverify":
            SF.set_verified(conn, f"fan_{action}", True)
        if action == "unsuspend":
            OA.act(conn, fan, "suspend")
        if action == "ungrant":
            OA.act(conn, fan, "grant", {"days": 7})
        for u in mine:
            A.start_session(conn, u)
        before = _dump(conn, mine)
        code, out = OA.act(conn, mine + [fan], action, {"days": 30, "confirm": "delete 5"})
        assert code == 200 and _ok(out) == [fan], (action, out)
        assert all(r["error"] == "One of your own accounts: left as it is." for r in out["results"][:4]), (action, out)
        assert _dump(conn, mine) == before, f"{action} changed one of the owner's own"
    assert _there(conn, mine) == mine


def test_an_account_stripe_can_charge_is_neither_suspended_nor_deleted():
    conn = _db()
    pays, trial, late = _user(conn, "pays@example.com"), _user(conn, "trial@example.com"), _user(conn, "late@example.com")
    gone, leaving, free = _user(conn, "gone@example.com"), _user(conn, "leaving@example.com"), _user(conn, "free@example.com")
    _sub(conn, pays), _sub(conn, trial, "trialing"), _sub(conn, late, "past_due"), _sub(conn, gone, "canceled"), _sub(conn, leaving, leaving=1)
    every = [pays, trial, late, gone, leaving, free]
    for action in ("suspend", "delete"):
        one = {u: OA.charges(B.status_for(conn, u)) for u in every}
        code, out = OA.act(conn, every, action, {"confirm": "delete 6"})
        assert code == 200, out
        assert {r["id"]: r["ok"] for r in out["results"]} == {u: not one[u] for u in every}, (action, out, one)
        assert one[pays] and one[trial] and not one[free] and not one[gone], one
        assert all("Stripe" in r["error"] for r in out["results"] if not r["ok"]), out
    assert _there(conn, every) == [u for u in every if OA.charges(B.status_for(conn, u))], "only what Stripe cannot charge is gone"


def test_deleting_takes_the_words_and_the_number():
    conn = _db()
    ids = [_user(conn, f"fan{i}@example.com") for i in range(4)]
    for said in ("", None, "delete", "4", "delete 3", "delete 5", "DELETE FOUR", "yes", "fan0@example.com", "delete 04", "delete 4 now"):
        code, out = OA.act(conn, ids, "delete", {"confirm": said})
        assert code == 400 and "delete 4" in out["error"], (said, code, out)
        assert _there(conn, ids) == ids, said
    assert OA.act(conn, ids, "delete")[0] == 400 and _there(conn, ids) == ids, "with nothing typed at all"
    code, out = OA.act(conn, [ids[0], ids[0], str(ids[1])], "delete", {"confirm": " Delete  2 "})
    assert code == 200 and out["n"] == 2 and _ok(out) == ids[:2], "named twice is one account"
    assert _there(conn, ids) == ids[2:]
    assert OA.act(conn, [ids[2]], "delete", {"confirm": "fan2@example.com"})[0] == 400, "a list of one is still a list"
    assert OA.act(conn, [ids[2]], "delete", {"confirm": "delete 1"})[0] == 200
    assert OA.act(conn, ids[3], "delete", {"confirm": "delete 1"})[0] == 400, "and one on its own card still takes its email"
    assert _there(conn, ids) == ids[3:]
    # The record keeps each by its number, as one deleted from its card is kept.
    rows = [r for r in OA.recent(conn) if r["action"] == "delete"]
    assert sorted(r["id"] for r in rows) == ids[:3] and all(r["gone"] for r in rows), rows


def test_a_list_that_is_no_list_of_accounts_does_nothing():
    conn = _db()
    fan = _user(conn, "fan@example.com")
    for bad in ([], [fan, "x"], [fan, None], [fan, 1.5], [fan, True], [fan, -1], [[fan]], [{"id": fan}], ["²"], [f"{fan};"]):
        code, out = OA.act(conn, bad, "suspend")
        assert code == 400 and out["error"], (bad, out)
        assert not OA.card(conn, fan)["suspended"], bad
    assert OA.act(conn, list(range(1, 202)), "signout")[0] == 400, "two hundred at most"
    code, out = OA.act(conn, [fan, 98765], "suspend")
    assert code == 200 and _ok(out) == [fan] and out["results"][1]["id"] == 98765 and out["results"][1]["error"], out


def test_one_that_fails_leaves_the_others_done():
    conn = _db()
    a, b, c = (_user(conn, f"{x}@example.com", f"fan_{x}") for x in "abc")
    real = A.delete_user

    def broken(cn, uid, *more, **kw):
        if int(uid) == b:
            cn.execute("DELETE FROM feed_profiles WHERE user_id = ?", (b,))
            raise RuntimeError("disk full")
        return real(cn, uid, *more, **kw)
    A.delete_user = broken
    try:
        code, out = OA.act(conn, [a, b, c], "delete", {"confirm": "delete 3"})
    finally:
        A.delete_user = real
    assert code == 200 and _ok(out) == [a, c] and "RuntimeError" in out["results"][1]["error"], out
    assert _there(conn, [a, b, c]) == [b] and SF.profile_of(conn, b)["handle"] == "fan_b", "half a delete is taken back"


def _serve():
    import server
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}"


def _call(base, path, body=None, cookie=""):
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                 method="GET" if body is None else "POST",
                                 headers={"Content-Type": "application/json", **({"Cookie": cookie} if cookie else {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, None


def test_the_door_is_the_owners_and_a_hundred_fit_in_one_request():
    conn = A.connect()
    B.init(conn), OA.init(conn), SO.init(conn), SF.ensure_tables(conn)
    owner = _user(conn, "door-owner@example.com", "DoorOwner")
    assert SO.add(conn, "door-owner@example.com")[0]
    fans = [_user(conn, f"door{i}@example.com") for i in range(5)]
    httpd, base = _serve()
    try:
        for who in ("", f"qb_session={A.start_session(conn, fans[4])}"):
            code, _ = _call(base, "/api/owner/account", {"id": fans[:4], "action": "delete", "confirm": "delete 4"}, who)
            assert code == 404 and _there(conn, fans) == fans, "no such page for anybody else"
        me = f"qb_session={A.start_session(conn, owner)}"
        # Seven-figure account numbers, a hundred of them, are inside the two thousand bytes the door reads.
        body = {"id": [1000000 + i for i in range(98)] + fans[:2], "action": "delete", "confirm": "delete 100"}
        assert len(json.dumps(body)) < 2000
        code, out = _call(base, "/api/owner/account", body, me)
        assert code == 200 and out["n"] == 2 and len(out["results"]) == 100 and _there(conn, fans) == fans[2:], out
        code, out = _call(base, "/api/owner/account", {"id": [fans[2], owner], "action": "suspend"}, me)
        assert code == 200 and _ok(out) == [fans[2]] and "your own" in out["results"][1]["error"], out
        assert _call(base, "/api/owner/account", {"id": fans[2:4], "action": "delete", "confirm": "delete"}, me)[0] == 400
        assert _there(conn, fans) == fans[2:]
    finally:
        httpd.shutdown()


STUBS = """
  const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const escapeAttr = escapeHtml; const safeHref = escapeHtml; const toneOf = () => ""; const tzTime = () => "3:00 PM";
  const toasts = []; const tfToast = (w) => toasts.push(w);
  const document = { addEventListener() {}, getElementById() { return null; }, activeElement: null };
"""


def _node(code):
    node = shutil.which("node")
    if not node:
        return None
    fd, path = tempfile.mkstemp(suffix=".js")
    with os.fdopen(fd, "w") as fh:
        fh.write(STUBS + READ("web", "js", "owner.js") + "\nconst OUT = [];\n(async () => {\n" + code +
                 "\nprocess.stdout.write(JSON.stringify(OUT));\n})();")
    try:
        out = subprocess.run([node, path], capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(path)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def _row(i, **kw):
    base = {"id": i, "who": f"fan{i}@example.com", "phone": False, "handle": f"fan_{i}", "name": "", "color": 0, "verified": False,
            "own": False, "joined": NOW - i * DAY, "seen": NOW - 60, "days": 3, "suspended": False, "status": "none", "entitled": False,
            "plan": "", "ends": None, "cancelling": False, "charges": False, "free": None, "given": False, "comped": False, "alerts": False}
    return dict(base, **kw)


ROWS = [_row(1), _row(2, handle="", who="plain@example.com"), _row(3, status="active", entitled=True, charges=True),
        _row(4, verified=True), _row(5, suspended=True), _row(6, given=True, free=NOW + 9 * DAY),
        _row(7, handle="", who="(555) 555-0123", phone=True), _row(8, own=True, handle="TheBoss", who="boss@example.com")]
ACC = {"total": 7, "own": 1, "names": True, "list": ROWS}


def test_the_page_ticks_names_and_leaves_alone():
    got = _node(f"""
      _oa.acc = {json.dumps(ACC)};
      OUT.push(odEveryHTML(), oaBarHTML());
      ROW = [1, 2, 3, 4, 5, 6, 7, 8]; ROW.forEach((i) => _oa.sel.add(i));
      OUT.push(oaBarHTML());
      const ask = {{}}; ["promote", "delete", "suspend", "unsuspend", "ungrant", "unverify", "signout", "mine"].forEach((k) => {{ _oa.ask = k; ask[k] = oaBarHTML(); }});
      OUT.push(ask);
      _oa.sel.clear(); _oa.sel.add(3); _oa.ask = "delete"; OUT.push(oaBarHTML());
      _oa.acc = {{ ..._oa.acc, names: false }}; _oa.ask = ""; OUT.push(odEveryHTML() + oaBarHTML());
    """.replace("ROW = [", "const ROW = ["))
    if got is None:
        return
    html, none, bar, ask, only, unnamed = got
    assert html.count("data-oa-pick=") == 7 and 'data-oa-pick="8"' not in html and "Select all 7" in html
    assert 'aria-label="Choose @fan_1"' in html and none == "", "no bar until one is ticked"
    assert "7 accounts chosen" in bar, "one of the owner's own is never among them, ticked or not"
    for word in ("Promote", "Sign out", "Suspend", "Lift suspension", "End free access", "Take badge off", "Not in my counts",
                 "Copy emails", "Delete"):
        assert f">{word}</button>" in bar, word
    names = lambda h: h[h.index('<ul class="oa-names">'):h.index("</ul>")] if '<ul class="oa-names">' in h else ""      # noqa: E731
    who = {1: "@fan_1", 2: "plain@example.com", 3: "@fan_3", 4: "@fan_4", 5: "@fan_5", 6: "@fan_6", 7: "(555) 555-0123"}
    touched = {"promote": set(who), "delete": {1, 2, 4, 5, 6, 7}, "suspend": {1, 2, 4, 6, 7}, "unsuspend": {5}, "ungrant": {6},
               "unverify": {4}, "signout": set(who), "mine": set(who)}
    for key, ids in touched.items():
        assert {i for i, w in who.items() if f"<b>{w}</b>" in names(ask[key])} == ids, key
        assert "TheBoss" not in ask[key] and "boss@example.com" not in ask[key], key
        left = [who[i] for i in who if i not in ids]
        assert all(w in ask[key] for w in left) and ("oa-left" in ask[key]) == bool(left or key == "promote"), (key, "each left alone is named too")
    assert "<b>@fan_1</b>" in ask["delete"] and "fan1@example.com" in ask["delete"], "with its email beside its username"
    assert "Type <b>delete 6</b> to confirm" in ask["delete"] and "On a plan Stripe can still charge" in ask["delete"]
    assert "Give free access to 7" in ask["promote"] and "Give the verified badge to 4" in ask["promote"]
    assert "No username yet, so nowhere to show a badge" in ask["promote"] and "The badge is on already" in ask["promote"]
    assert "another owner of this desk is done on the box" in " ".join(ask["promote"].split()) and "step JK in docs/WHEN_YOU_ARE_HOME.md" in ask["promote"]
    assert "python3 -m engine.siteowners add" in READ("docs", "WHEN_YOU_ARE_HOME.md") and "python3 " not in ask["promote"], "the page is served to everybody"
    assert "None of these can be deleted" in only and "for good" not in only and "<form" not in only
    assert "data-oa-pick" not in unnamed and "oa-bar" not in unnamed, "nobody is chosen by a number alone"


def test_by_number_alone_only_who_was_opened_or_found_can_be_chosen():
    bare = [{k: r[k] for k in ("id", "joined", "seen", "suspended", "status", "entitled", "own")} for r in ROWS]
    card = lambda i, **kw: {"id": i, "who": f"fan{i}@example.com", "handle": f"fan_{i}", "name": "", "verified": False, "own": False,      # noqa: E731
                            "membership": {"status": "none", "charges": False}, "log": [], **kw}
    got = _node(f"""
      _oa.acc = {json.dumps(dict(ACC, names=False, list=bare))};
      [1, 2, 3, 4, 8].forEach((i) => _oa.sel.add(i)); OUT.push(odEveryHTML() + oaBarHTML()); _oa.sel.clear();
      oaSee({json.dumps(card(1))}); const first = oaListInner(); _oa.sel.add(1); OUT.push(first, oaListInner());
      oaSee({json.dumps(card(8, own=True))}); OUT.push(oaListInner()); _oa.sel.add(8);
      oaSee({json.dumps(card(3, membership={"status": "active", "entitled": True, "charges": True}))}); _oa.sel.add(3); _oa.sel.add(5); OUT.push(oaListInner());
      _oa.card = null; OUT.push(oaListInner());
      _oa.ask = "delete"; OUT.push(oaBarHTML()); _oa.ask = "";
      const asked = [], posted = [];
      globalThis.fetch = async (url, o) => {{ if (o && o.method === "POST") {{ posted.push(JSON.parse(o.body)); return {{ ok: true, json: async () => ({{ n: 1, results: [] }}) }}; }}
        asked.push(url); return {{ ok: true, json: async () => ({{ accounts: {json.dumps([_row(6)])}, recent: [] }}) }}; }};
      await oaFind("fan_6"); OUT.push(oaListInner()); _oa.sel.clear(); _oa.sel.add(6); OUT.push(oaBarHTML());
      asked.length = 0; _oa.ask = "delete"; _oa.typed = "delete 1"; await oaMany("delete"); await new Promise((r) => setTimeout(r, 5));
      OUT.push(posted, asked[0], [..._oa.sel], [..._oa.known.keys()]);
    """)
    if got is None:
        return
    never, opened, chosen, mine, third, lst, ask, found, one, posted, asked, left, after = got
    assert "data-oa-pick" not in never and "oa-bar" not in never and "Select all" not in never, "nobody is chosen by a number alone"
    assert 'data-oa-pick="1">' in opened and "Choose it" in opened and "to do one thing to several at once" in opened
    assert 'data-oa-pick="1" checked>' in chosen and "1 account chosen: do one thing to it</button>" in " ".join(chosen.split())
    assert 'id="oa-bar"' not in opened + chosen + third, "no button on an open account is about anybody else"
    assert "data-oa-pick" not in mine and "data-oa-back" in mine, "the owner's own are never chosen"
    assert "2 accounts chosen: do one thing to all of them" in " ".join(third.split()), "not the owner's, nor one never opened"
    assert sorted(set(re.findall(r'data-oa-pick="(\d+)"', lst))) == ["1", "3"] and "2 accounts chosen" in lst and "@fan_1" not in lst, "the list stays by number"
    assert "<b>@fan_1</b>" in ask and "fan1@example.com" in ask and "Delete 1 account?" in ask and "@fan_3" in ask and "Stripe can still charge" in ask
    assert "#5" not in ask and "@fan_8" not in ask
    assert 'data-oa-pick="6"' in found and "@fan_6" in found and "1 account chosen" in one, "one that was found says who it is"
    assert posted == [{"id": [6], "action": "delete", "confirm": "delete 1"}] and asked == "/api/owner/accounts?q=fan_6", "and what was found is asked for again"
    assert left == [] and after == [6], "nobody is still chosen, and what was known of the others is from before it"


def test_the_page_sends_a_hundred_at_a_time_and_says_what_was_left():
    rows = [_row(i) for i in range(1, 151)]
    got = _node(f"""
      _oa.acc = {json.dumps({"total": 150, "own": 0, "names": True, "list": rows})};
      const sent = [];
      let answer = (b) => ({{ ok: true, json: async () => ({{ done: b.action, n: b.id.length - (b.id.includes(7) ? 1 : 0),
        results: b.id.map((id) => (id === 7 ? {{ id, ok: false, error: "On a plan Stripe can still charge." }} : {{ id, ok: true }})) }}) }});
      globalThis.fetch = async (url, o) => {{ if (o && o.method === "POST") {{ sent.push([url, o.headers, JSON.parse(o.body), o.body.length]); return answer(JSON.parse(o.body)); }}
        return {{ ok: true, json: async () => ({{}}) }}; }};
      rows = _oa.acc.list; rows.forEach((a) => _oa.sel.add(a.id));
      _oa.ask = "delete"; _oa.typed = "delete 149"; await oaMany("delete");
      OUT.push([sent.length, toasts.slice(), _oa.sel.size]);
      _oa.typed = " Delete 150 "; await oaMany("delete");
      OUT.push(sent.map((s) => [s[0], s[1]["Content-Type"], s[2].id.length, s[2].confirm, s[2].action, s[3]]), _oa.out, _oa.sel.size, oaOutHTML());
      sent.length = 0; rows.slice(0, 3).forEach((a) => _oa.sel.add(a.id)); _oa.days = 90; _oa.ask = "promote"; await oaMany("grant");
      OUT.push(sent.map((s) => s[2]));
      // The second hundred is refused: the first is said, and everybody stays ticked to try again.
      sent.length = 0; rows.forEach((a) => _oa.sel.add(a.id)); const good = answer;
      answer = (b) => (sent.length > 1 ? {{ ok: false, json: async () => ({{ error: "Too fast." }}) }} : good(b));
      await oaMany("signout"); OUT.push([sent.length, _oa.out.said, _oa.sel.size]);
    """.replace("      rows = _oa.acc.list;", "      const rows = _oa.acc.list;"))
    if got is None:
        return
    refused, sent, out, chosen, said, grant, half = got
    assert refused[0] == 0 and "delete 150" in refused[1][0] and refused[2] == 150, "the wrong number typed sends nothing"
    assert [s[:5] for s in sent] == [["/api/owner/account", "application/json", 100, "delete 100", "delete"],
                                     ["/api/owner/account", "application/json", 50, "delete 50", "delete"]], sent
    assert all(s[5] < 2000 for s in sent)
    assert out["said"] == "Deleted: 149 accounts." and [x["id"] for x in out["left"]] == [7] and chosen == 0, out
    assert "@fan_7" in said and "Stripe can still charge" in said
    assert grant == [{"id": [1, 2, 3], "action": "grant", "days": 90}], grant
    assert half[0] == 2 and "Then it stopped: Too fast." in half[1] and half[2] == 150, half


def test_the_emails_are_copied_and_a_phone_account_has_none():
    got = _node(f"""
      _oa.acc = {json.dumps(ACC)};
      let text = null; Object.defineProperty(globalThis, "navigator", {{ configurable: true, value: {{ clipboard: {{ writeText: async (t) => {{ text = t; }} }} }} }});
      [1, 2, 7, 8].forEach((i) => _oa.sel.add(i)); oaCopyEmails(); await new Promise((r) => setTimeout(r, 5));
      OUT.push(text, toasts);
    """)
    if got is None:
        return
    assert got[0] == "fan1@example.com, plain@example.com" and got[1] == ["2 emails copied; 1 signed up by phone and has none."], got


def test_in_a_browser_the_ticked_are_deleted_and_the_rest_are_not():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    conn = A.connect()
    B.init(conn), OA.init(conn), SO.init(conn), SF.ensure_tables(conn)
    owner = _user(conn, "browser-owner@example.com", "BrowserOwner")
    assert SO.add(conn, "browser-owner@example.com")[0]
    keep, go1, go2 = _user(conn, "keep@example.com", "keep_me"), _user(conn, "go1@example.com", "goes_one"), _user(conn, "go2@example.com")
    pays = _user(conn, "pays-b@example.com", "pays_b")
    _sub(conn, pays)
    httpd, base = _serve()
    errors = []
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, color_scheme="dark")
            ctx.add_cookies([{"name": "qb_session", "value": A.start_session(conn, owner), "url": base}])
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
            page.goto(f"{base}/#owner")
            page.wait_for_selector(f'[data-oa-pick="{go1}"]')
            assert not page.query_selector(f'[data-oa-pick="{owner}"]') and "BrowserOwner" not in page.inner_text("#oa-every .oa-hits")
            # Typing finds, and the field keeps its place while the list under it changes.
            page.click("#oa-q")
            page.keyboard.type("goes_")
            assert page.evaluate("[document.activeElement.id, document.querySelectorAll('.oa-row').length]") == ["oa-q", 1]
            page.fill("#oa-q", "")
            for u in (go1, go2, pays):
                page.check(f'[data-oa-pick="{u}"]')
            assert page.inner_text("#oa-bar .oa-bar-h b") == "3 accounts chosen"
            page.click('[data-oa-many="delete"]')
            said = page.inner_text("#oa-bar")
            assert "Delete 2 accounts?" in said and "@goes_one" in said and "go2@example.com" in said and "@keep_me" not in said, said
            assert "@pays_b" in said and "Stripe can still charge" in said, said
            box = page.evaluate("""() => { const b = document.querySelector('#oa-many-del [type=submit]').getBoundingClientRect(),
              t = document.querySelector('.tabbar').getBoundingClientRect(); return [b.bottom, t.top, b.right, innerWidth]; }""")
            assert box[0] <= box[1] and box[2] <= box[3], ("the button is on the screen, clear of the phone's own bar", box)
            page.click("#oa-many-del [type=submit]")
            assert _there(conn, [go1, go2]) == [go1, go2], "nothing typed, nobody deleted"
            page.fill("#oa-many-typed", "delete 2")
            page.click("#oa-many-del [type=submit]")
            page.wait_for_selector(".oa-out")
            assert "Deleted: 2 accounts." in page.inner_text(".oa-out")
            page.wait_for_selector(f'[data-oa-pick="{go1}"]', state="detached")
            assert _there(conn, [owner, keep, go1, go2, pays]) == [owner, keep, pays]
            # Promoting one: the badge, on the row when the list comes back.
            page.check(f'[data-oa-pick="{keep}"]')
            page.click('[data-oa-many="promote"]')
            page.click('[data-oa-go="verify"]')
            page.wait_for_selector(f'[data-oa-open="{keep}"] .oa-v')
            assert SF.profile_of(conn, keep)["verified"]
            br.close()
    finally:
        httpd.shutdown()
    assert not errors, errors


def test_in_a_browser_by_number_alone_from_one_account_to_the_next():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    conn = A.connect()
    B.init(conn), OA.init(conn), SO.init(conn), SF.ensure_tables(conn)
    owner = _user(conn, "number-owner@example.com", "NumberOwner")
    assert SO.add(conn, "number-owner@example.com")[0]
    stays, second, first = (_user(conn, f"{x}@example.com", x, made=NOW - DAY + i) for i, x in enumerate(("num_stays", "num_second", "num_first")))
    names, OA.POLICY = OA.POLICY, _TMP / "by_number.html"
    OA.POLICY.write_text("<p>The same page lists every account by its number alone, newest first.</p>", encoding="utf-8")
    httpd, base = _serve()
    errors = []
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, color_scheme="dark")
            ctx.add_cookies([{"name": "qb_session", "value": A.start_session(conn, owner), "url": base}])
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
            page.goto(f"{base}/#owner")
            page.wait_for_selector(f'[data-oa-open="{first}"]')
            assert not page.query_selector("[data-oa-pick]") and "num_first" not in page.inner_text("#oa-every .oa-hits"), "numbers, and nothing to tick"
            page.click(f'[data-oa-open="{first}"]')
            for uid, who in ((first, "@num_first"), (second, "@num_second")):
                page.wait_for_selector(f'#oa-choose [data-oa-pick="{uid}"]')
                assert who in page.inner_text(".oa-name")
                page.check(f'#oa-choose [data-oa-pick="{uid}"]')
                assert page.evaluate("document.activeElement.dataset.oaPick") == str(uid) and not page.query_selector("#oa-bar")
                page.click('[aria-label="The next account"]')
            page.wait_for_selector(f'#oa-choose [data-oa-pick="{stays}"]')
            assert not page.is_checked(f'[data-oa-pick="{stays}"]')
            page.click("#oa-choose .oa-link")
            assert page.inner_text("#oa-bar .oa-bar-h b") == "2 accounts chosen"
            page.click('[data-oa-many="delete"]')
            said = page.inner_text("#oa-bar")
            assert "Delete 2 accounts?" in said and "@num_first" in said and "num_second@example.com" in said and "num_stays" not in said, said
            page.fill("#oa-many-typed", "delete 2")
            page.click("#oa-many-del [type=submit]")
            page.wait_for_selector(".oa-out")
            page.wait_for_selector(f'[data-oa-open="{first}"]', state="detached")
            assert _there(conn, [owner, stays, second, first]) == [owner, stays]
            br.close()
    finally:
        OA.POLICY = names
        httpd.shutdown()
    assert not errors, errors


if __name__ == "__main__":
    try:
        for name, fn in sorted(globals().items()):
            if name.startswith("test_") and callable(fn):
                fn(); print(f"  ok  {name}")
        print(f"\n{sum(1 for n in globals() if n.startswith('test_'))} tests passed.")
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
