"""The owner's own accounts are in none of the desk's numbers, and their browsers say nothing to the usage counts.

The owner, 28 December 2026: "I don't want the logons and all that to be tracking me. So I don't want it to track the
[site's own] account, and I don't want it to track my personal founder's account ... because that spews the data between
just me and other people that have actually been logging on". engine/siteowners own_ids. These hold:

  * whose accounts they are: the listed owners, the verified site account, the founder's, and any the owner marks on the
    desk; a mark comes off again, the others cannot be unmarked;
  * the same site with the owner in and out of it gives the same desk: accounts, sign-ups a day, who came back, money,
    who stays, the morning line, the room, the days kept, who is on now and the security log;
  * the hourly line counts no log-in, account or trial of the owner's, whichever way they signed in;
  * a wrong password on the owner's account still counts: that is somebody at the owner's door;
  * the mark is in the record of what the desk did, in Download my data and in What we keep, and dies with the account;
  * in the browser: one the owner is signed in on keeps a time, and until it has passed sends no usage count, signed in
    or out, and no page to "who is on" once signed out; anybody else's sends what it always did.

Run directly: `python3 tests/test_the_owners_own_accounts_stay_out.py`
"""
import datetime as dt
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_TMP = Path(tempfile.mkdtemp())

from engine import accounts as A                                  # noqa: E402
from engine import billing as B                                   # noqa: E402
from engine import ownerdesk as OD                                # noqa: E402
from engine import owneraccounts as OA                            # noqa: E402
from engine import ownerhours as OH                               # noqa: E402
from engine import seclog as SL                                   # noqa: E402
from engine import siteowners as SO                               # noqa: E402
from engine import socialfeed as SF                               # noqa: E402
from engine import whoson as W                                    # noqa: E402
from engine import yourdata as YD                                 # noqa: E402

A.DB_PATH = _TMP / "accounts.db"
OD.PREFS_PATH = _TMP / "owner_desk.json"
READ = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")   # noqa: E731
PASS = "correct horse battery"
NOW = OD.midnight(time.time()) + 15 * 3600                      # 3pm on the site's day
DAY = 86400


def _db():
    conn = A.connect(str(Path(tempfile.mkdtemp(dir=_TMP)) / "a.db"))
    B.init(conn)
    OA.init(conn)
    SO.init(conn)
    SF.ensure_tables(conn)
    return conn


def _user(conn, email, made=NOW - 3600, seen=NOW - 60, handle=None):
    uid = int(A.create_user(conn, email, PASS, confirmed=True)[1]["id"])
    conn.execute("UPDATE users SET created_at = ?, last_seen = ? WHERE id = ?", (made, seen, uid))
    conn.commit()
    if handle:
        assert SF.profile_set(conn, uid, handle, "")[0] == 200
    return uid


def _sub(conn, uid, status="active", started=NOW - 1800, end=NOW + 5 * DAY):
    conn.execute("INSERT INTO subscriptions (user_id, customer_id, subscription_id, status, period_end, updated_at, plan, "
                 "cancel_at_end, started_at) VALUES (?,?,?,?,?,?,'monthly',0,?)",
                 (uid, f"cus_{uid}", f"sub_{uid}", status, end, NOW, started))
    conn.commit()


def _owners(conn):
    """Four accounts of the owner's, each theirs in a different way."""
    listed = _user(conn, "listed@example.com")
    assert SO.add(conn, "listed@example.com")[0]
    site = _user(conn, "site@example.com")
    assert SF.claim(conn, "site@example.com", "Qellys_Book", name="Qellys Book")[0] == 200
    boss = _user(conn, "boss@example.com", handle="TheBoss")
    assert SF.crown(conn, "boss@example.com")[0] == 200
    test = _user(conn, "tester@example.com", handle="JustTesting")
    assert OA.act(conn, test, "mine", now=NOW)[0] == 200
    return {"listed": listed, "site": site, "boss": boss, "test": test}


def test_whose_accounts_are_the_owners_and_a_mark_comes_off():
    conn = _db()
    fan = _user(conn, "fan@example.com", handle="courtside")
    mine = _owners(conn)
    assert SO.own_ids(conn) == set(mine.values()), SO.own_ids(conn)
    assert SO.fixed_ids(conn) == {mine["listed"], mine["site"], mine["boss"]}
    code, said = OA.act(conn, mine["test"], "mine")
    assert code == 409 and "already" in said["error"], said
    for who in ("listed", "site", "boss"):
        for action in ("mine", "unmine"):
            code, said = OA.act(conn, mine[who], action)
            assert code == 409 and "never in the desk" in said["error"], (who, action, said)
    assert OA.act(conn, fan, "unmine")[0] == 409, "it was never left out"
    card = OA.card(conn, mine["test"])
    assert card["own"] is True and card["site_account"] is False
    assert OA.card(conn, mine["boss"])["site_account"] is True and OA.card(conn, fan)["own"] is False
    # On the test's own clock: read by the real one, the two lines swapped places in any run before 3pm Eastern.
    code, out = OA.act(conn, mine["test"], "unmine", now=NOW + 60)
    assert code == 200 and out["card"]["own"] is False and mine["test"] not in SO.own_ids(conn)
    assert [r["action"] for r in OA.card(conn, mine["test"])["log"]] == ["unmine", "mine"], "each written down"
    # The founder's account can be neither suspended nor deleted from the desk, like the site's.
    for action, args in (("suspend", {}), ("delete", {"confirm": "boss@example.com"})):
        assert OA.act(conn, mine["boss"], action, args)[0] == 409, action
    assert SO.but(set()) == "" and SO.but({3, 1}) == " AND id NOT IN (1,3)"
    conn.close()


def test_the_same_desk_with_the_owner_in_the_site_and_out_of_it():
    """Two sites with the same members, one with the owner's four accounts using it too: every count reads the same."""
    said = []
    for owner_too in (False, True):
        conn = _db()
        for i, (made, seen) in enumerate(((NOW - 3600, NOW - 60), (NOW - 3 * DAY, NOW - DAY), (NOW - 20 * DAY, NOW - 20 * DAY),
                                          (NOW - 20 * 3600, NOW - 3600))):
            uid = _user(conn, f"m{i}@example.com", made=made, seen=seen, handle=f"member_{i}x")
            if i < 2:
                _sub(conn, uid)
        if owner_too:
            for who, uid in _owners(conn).items():
                _sub(conn, uid)
                conn.execute("INSERT INTO feed_posts (user_id, sport, legs, created_at) VALUES (?,?,?,?)", (uid, "nfl", "[]", NOW - 60))
                conn.execute("UPDATE users SET created_at = ? WHERE id = ?", (NOW - (20 if who == "site" else 5) * 3600, uid))
            conn.commit()
        conn.execute("INSERT INTO feed_posts (user_id, sport, legs, created_at) VALUES (1, 'nfl', '[]', ?)", (NOW - 60,))
        conn.commit()
        acc = OD.accounts(conn, NOW)
        acc.pop("list")
        left_out = acc.pop("own", None)
        days = OD.trend(conn, NOW)
        for r in days:
            r.pop("at", None)
        said.append({"accounts": acc, "money": OD.money(conn, NOW), "stays": OD.retention(conn, NOW), "days": days,
                     "morning": OD.morning(conn, sqlite3.connect(":memory:"), NOW)["body"], "room": OD.community(conn, NOW)})
        conn.close()
    without, with_owner = said
    for part in without:
        assert without[part] == with_owner[part], (part, without[part], with_owner[part])
    assert left_out == 4, "said on the card, so nobody wonders where they went"
    assert without["accounts"]["total"] == 4 and without["money"]["paying"] == 2 and without["room"]["posts_today"] == 1, \
        "the members themselves are all there"


def test_days_already_kept_with_the_owner_in_them_read_without():
    """`desk_days` written before 28 December 2026 counted everybody; an account can be marked at any time."""
    conn = _db()
    _user(conn, "fan@example.com", made=NOW - 9 * DAY)
    mine = _user(conn, "own@example.com", made=NOW - 2 * DAY)
    OD._days_table(conn)
    for k in (3, 2, 1):
        conn.execute(f"INSERT INTO desk_days (day, at, {', '.join(OD._DAY_COLS)}) VALUES (?, ?{', ?' * len(OD._DAY_COLS)})",
                     (OD._day(NOW - k * DAY), NOW, *[{"accounts": 1 if k == 3 else 2, "new": 1 if k == 2 else 0}.get(c, 0)
                                                     for c in OD._DAY_COLS]))
    conn.commit()
    row = lambda: [(d["accounts"], d["new"]) for d in OD.trend(conn, NOW)]   # noqa: E731
    assert row() == [(1, 0), (2, 1), (2, 0), (2, 0)], row()
    assert OA.act(conn, mine, "mine", now=NOW)[0] == 200
    assert row() == [(1, 0), (1, 0), (1, 0), (1, 0)], row()
    conn.close()


def test_who_is_on_now_never_shows_the_owner():
    conn = _db()
    W.clear()
    fan = _user(conn, "fan@example.com", handle="courtside")
    mine = _owners(conn)
    try:
        for i, uid in enumerate([fan, None, *mine.values()]):
            assert W.beat(f"{i:016x}", uid, "likely" if uid in (fan, None) else "owner", "nfl", now=NOW - 5)
        snap = W.snapshot(conn, now=NOW, data_dir=_TMP)
        assert (snap["members_total"], snap["visitors"]) == (1, 1) and [m["handle"] for m in snap["members"]] == ["courtside"], snap
        assert [(p["view"], p["members"], p["visitors"]) for p in snap["pages"]] == [("likely", 1, 1)], snap["pages"]
        assert OD.right_now(conn, NOW) == {"members": 1, "visitors": 1, "pages": 1}
    finally:
        W.clear()
        conn.close()


def _line(ts, kind, outcome="ok", email=None):
    line = {"ts": dt.datetime.fromtimestamp(ts, dt.timezone.utc).isoformat(timespec="seconds"), "kind": kind,
            "outcome": outcome, "net": "198.51.100.0/24"}
    return json.dumps(dict(line, who=SL.who_tag(email)) if email else line)


def _signed_in(conn, uid, ts):
    A.start_session(conn, uid)
    conn.execute("UPDATE sessions SET created_at = ? WHERE id = (SELECT MAX(rowid) FROM sessions)"
                 if "id" in {r[1] for r in conn.execute("PRAGMA table_info(sessions)")} else
                 "UPDATE sessions SET created_at = ? WHERE rowid = (SELECT MAX(rowid) FROM sessions)", (ts,))
    conn.commit()


def test_an_owners_sign_in_moves_no_count_whichever_way_they_came_in():
    conn = _db()
    fan = _user(conn, "fan@example.com", made=NOW - 9 * DAY)
    boss = _user(conn, "boss@example.com", made=NOW - 9 * DAY, handle="TheBoss")
    SF.crown(conn, "boss@example.com")
    test = int(A.create_phone_user(conn, "+15555550123", confirmed=True)[1]["id"])
    conn.execute("UPDATE users SET created_at = ? WHERE id = ?", (NOW - 9 * DAY, test))
    assert OA.act(conn, test, "mine", now=NOW)[0] == 200
    log = _TMP / "security_own.jsonl"
    t = NOW - 600
    # The fan and the owner each sign in by password and by passkey; a fan and the owner's test phone by a texted code.
    lines = [_line(t, "login", email="fan@example.com"), _line(t + 1, "login", email="boss@example.com"),
             _line(t + 2, "passkey_login"), _line(t + 3, "passkey_login"), _line(t + 4, "phone_verify"), _line(t + 5, "phone_verify"),
             _line(t + 6, "login", "fail", email="boss@example.com")]
    log.write_text("\n".join(lines) + "\n")
    for uid, ts in ((fan, t), (boss, t + 1), (fan, t + 2), (boss, t + 3), (test, t + 5)):
        _signed_in(conn, uid, ts)
    got = {(x["kind"], x["outcome"]): x["day"] for x in OD.security(NOW, log, conn)["lines"]}
    assert got == {("login", "ok"): 1, ("passkey_login", "ok"): 1, ("phone_verify", "ok"): 1, ("login", "fail"): 1}, got
    assert OH.logins(NOW - 3600, NOW, log, conn) == 3, "the hour's own count of log-ins"
    # Only the owner was on: nothing went up, and no kind is listed with a nought.
    only = _TMP / "security_only.jsonl"
    only.write_text("\n".join((lines[1], lines[3], lines[5])) + "\n")
    conn.execute("DELETE FROM sessions WHERE user_id = ?", (fan,))
    conn.commit()
    assert OD.security(NOW, only, conn)["lines"] == [] and OH.logins(NOW - 3600, NOW, only, conn) == 0
    # A passkey line that ever says whose it was is told by that alone, and the card still draws.
    tagged = _TMP / "security_tagged.jsonl"
    tagged.write_text(_line(t + 3, "passkey_login", email="boss@example.com") + "\n")
    assert OD.security(NOW, tagged, conn)["lines"] == []
    conn.close()


def test_the_hourly_line_counts_none_of_the_owners_accounts_or_trials():
    conn = _db()
    a, b = NOW - 3600, NOW
    fan = _user(conn, "fan@example.com", made=NOW - 1800)
    mine = _owners(conn)
    for uid in (fan, *mine.values()):
        conn.execute("UPDATE users SET created_at = ? WHERE id = ?", (NOW - 1800, uid))
        _sub(conn, uid, "trialing", started=NOW - 1200)
    conn.commit()
    got = OH._rest(conn, a, b, _TMP / "none.jsonl")
    assert (got["accounts"], got["trials"], got["logins"]) == (1, 1, 0), got
    conn.close()


def test_the_mark_is_the_accounts_to_see_and_dies_with_it():
    conn = _db()
    uid = _user(conn, "tester@example.com")
    assert OA.act(conn, uid, "mine", now=NOW)[0] == 200
    out = A.export_user(conn, uid)
    assert out["marked_as_the_sites_own_since"] == NOW
    assert "mine" in [r["action"] for r in out["actions_the_site_took_on_your_account"]]
    items = [i["what"] for g in YD.summary(conn, uid) for i in g["items"]]
    assert "the site's own account (left out of its counts)" in items, items
    assert "Other" not in [g["title"] for g in YD.summary(conn, uid)], "every table it is in has its words"
    conn.execute("PRAGMA foreign_keys = OFF")
    A.delete_user(conn, uid)
    conn.commit()
    assert conn.execute("SELECT COUNT(*) FROM own_accounts").fetchone()[0] == 0, "named in the delete, not left to a cascade"
    conn.close()


# --- the browser ------------------------------------------------------------------
def _browser(steps):
    """js/here.js as a page runs it, with app.js's own counting functions; every request it makes, by address."""
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return None
    app = READ("web", "js", "app.js")
    an = app[app.index("const AN_QUEUE_MAX"):app.index("// A tap on a marked link (data-an=")]
    fns = app[app.index("function anSend("):app.index("/* ============================================================\n   ACCOUNTS — one name")]
    day = app[app.index("function etToday("):]
    js = """
    const store = {}; let blocked = false, now = Date.UTC(2026, 11, 28, 20, 0);
    const localStorage = { getItem: (k) => { if (blocked) throw new Error("no"); return k in store ? store[k] : null; },
                           setItem: (k, v) => { if (blocked) throw new Error("no"); store[k] = String(v); } };
    const sessionStorage = { getItem: () => null, setItem() {} };
    const RealDate = Date; class FakeDate extends RealDate { constructor(...a) { super(...(a.length ? a : [now])); } static now() { return now; } }
    globalThis.Date = FakeDate; globalThis.window = globalThis;
    const location = { search: "", hostname: "qellysbook.com" };
    const heard = {}; const addEventListener = (k, f) => { heard[k] = f; };
    const document = { referrer: "", visibilityState: "visible", addEventListener: (k, f) => { heard[k] = f; } };
    Object.defineProperty(globalThis, "navigator", { value: { userAgent: "" }, configurable: true });
    const setInterval = () => 0, setTimeout = (f) => f();
    const history = {}; let _pwStatus = { analytics: true }; const state = { view: "home", sport: "nfl" };
    let _acctUser = null; const acctSignedIn = () => !!(_acctUser && _acctUser.signed_in);
    const sent = []; const fetch = (u, o) => { const b = JSON.parse(o.body); sent.push(b.e ? `${u} ${b.e}:${b.page}` : `${u} ${b.view}`); return Promise.resolve(); };
    const said = () => sent.splice(0).sort();
    """ + day[:day.index("\n}\n") + 3] + an + fns + READ("web", "js", "here.js") + """
    const look = (as) => { _acctUser = as; heard.visibilitychange(); track("view", "record"); return said(); };
    said();
    const later = (days, h = 0) => { now += days * 864e5 + h * 36e5; };
    """ + "\nconst out = (() => {" + steps + "})();\nconsole.log(JSON.stringify(out));"
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def test_a_browser_the_owner_uses_sends_no_count_signed_in_or_out():
    for who in ('{ signed_in: true, whoson: true }', '{ signed_in: true, profile: { founder: true } }'):
        got = _browser(f"""
          const r = [], me = {who};
          later(0, 1); r.push(look(null));                   // before they sign in, nobody can know it is them
          later(0, 1); r.push(look(me));
          later(0, 1); r.push(look(null));                   // signed out, on the same phone
          r.push(Math.round((Number(store["qb.own"]) - now) / 864e5));
          later(89); r.push(look(null));
          later(2); r.push(look(null));                      // a phone they used once, three months on
          return r;""")
        if got is None:
            return
        assert got[0] == ["/api/event person:hour", "/api/event view:record", "/api/here home"], got[0]
        assert got[1] == ["/api/here home"], "signed in, the server knows the account and leaves it out (whoson.snapshot)"
        assert got[2] == [] and got[3] == 90 and got[4] == [], got
        assert got[5] == ["/api/event person:new", "/api/event view:record", "/api/here home"], got[5]


def test_a_members_browser_and_a_visitors_send_what_they_always_did():
    got = _browser("""
      const r = []; later(0, 1); r.push(look(null)); later(0, 1); r.push(look({ signed_in: true, profile: { handle: "courtside" } }));
      later(0, 1); r.push(look(null)); r.push(store["qb.own"] === undefined); return r;""")
    if got is None:
        return
    assert got[0] == ["/api/event person:hour", "/api/event view:record", "/api/here home"], got
    assert got[1] == ["/api/event person:hour", "/api/event person:in", "/api/event view:record", "/api/here home"], got
    assert got[2] == ["/api/event person:hour", "/api/event view:record", "/api/here home"] and got[3] is True, got


def test_the_desk_says_so():
    js = READ("web", "js", "owner.js")
    for want in ('oaArmBtn("mine", "This one is mine"', 'oaArmBtn("unmine", "Count it again"', "in none of these.",
                 "are in\n      none of its counts."):
        assert want in js, want
    assert "own_ids" in READ("engine", "ownerdesk.py") and "own_ids" in READ("engine", "whoson.py") and \
        "own_ids" in READ("engine", "ownerhours.py")


if __name__ == "__main__":
    try:
        fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
        for fn in fns:
            fn(); print(f"  ok  {fn.__name__}")
        print(f"\n{len(fns)} tests passed.")
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
