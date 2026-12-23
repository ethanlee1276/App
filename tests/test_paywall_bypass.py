"""Every way somebody could read a paid board without paying, closed.

Ethan, 2026-08-20: *"we also have to make sure there is no way to bypass
this pay wall."*

THE ONE IDEA THIS RESTS ON. A paywall enforced by a check is only as good
as the number of places that remember to check. This one is not a check:
the file on the public path **is** the free version. `publish()` writes
the redacted copy to `web/data/` and the full copy to `data/built/`,
which is outside the web root and which the web server has no route to.
There is no full copy in the served tree to leak, so most of the bypasses
below cannot exist rather than being defended against.

The rest of this file walks the surface anyway, because "cannot exist" is
a claim and claims get stale. Each test names the attack.

    python3 tests/test_paywall_bypass.py
"""

import json
import os
import re
import sys
import tempfile
from _app import app_js  # noqa: E402  (app.js and the rooms it loads on first use)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def _env(**kw):
    old = {k: os.environ.get(k) for k in kw}
    for k, v in kw.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v

    def restore():
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return restore


def _public(tmp, name="recommendations.json"):
    """A public board path shaped like the real one: `<tmp>/web/data/<name>`.

    `publish` puts the private copy in the tree the public path belongs
    to — `<root>/web/data/x.json` gives `<root>/data/built` — and falls
    back to the module's own FULL_DIR for a path it cannot place. A flat
    `<tmp>/recommendations.json` is such a path, so these fixtures were
    writing their full copies into THIS CHECKOUT's `data/built/`, where
    `gate.board_source` reads them ahead of the real boards. The crash
    test below already built the tree properly and asserted against
    `<td>/data/built`; the two cheaper call sites did not.

    Found by the nightly sweep 2026-09-03: `board_source` on a working
    copy returned `BOARD` — three picks named A, B and C — under the
    name `recommendations.json`."""
    import os
    path = os.path.join(tmp, "web", "data", name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


BOARD = {
    "generated_at": "2026-08-20T12:00:00",
    "games": [{"id": "g1"}, {"id": "g2"}],
    "recommendations": [{"pick": "A"}, {"pick": "B"}, {"pick": "C"}],
    "game_bets": [{"pick": "D"}],
    "long_shots": [{"pick": "E"}],
}


# --- the attack that made this design ------------------------------------------
def test_curling_the_public_file_returns_no_picks():
    """`curl https://qellysbook.com/data/recommendations.json` is the first
    thing anybody tries, and the app never sees that request — the web
    server answers it off disk. So the answer has to already be free."""
    from engine import gate
    restore = _env(QB_PAYWALL="1")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            pub = _public(tmp)
            gate.publish(dict(BOARD), pub, "recommendations.json")
            on_disk = json.loads(open(pub).read())
        # THE KEY SURVIVES, THE ROWS DO NOT — and that is the design, not
        # a leak. `redact` empties a paid list rather than deleting it so
        # the page still parses and can render its own locked state; a
        # missing key would be a JSON shape the front end has never seen.
        # What matters is that no pick is readable.
        for paid in ("recommendations", "game_bets", "long_shots"):
            assert not on_disk.get(paid), \
                f"{paid} is readable on the public path: {on_disk.get(paid)!r}"
        blob = json.dumps(on_disk)
        for secret in ("\"A\"", "\"B\"", "\"C\"", "\"D\"", "\"E\""):
            assert secret not in blob, \
                f"a pick survived somewhere in the public payload: {secret}"
        # …and the free half is still there, or the gate broke the site.
        assert on_disk.get("games"), "tonight's slate went behind the paywall too"
        assert on_disk.get("locked"), "nothing tells the reader what was withheld"
    finally:
        restore()


def test_the_full_board_is_written_outside_the_web_root():
    """If FULL_DIR ever moved under web/, every protection here would be
    decoration and the file server would hand out the paid copy."""
    from engine import gate
    from pathlib import Path
    web = (Path(ROOT) / "web").resolve()
    assert not gate.FULL_DIR.resolve().is_relative_to(web), \
        f"the full board is inside the served tree: {gate.FULL_DIR}"


def test_the_full_copy_is_written_before_the_public_one():
    """A crash between the two writes must not leave the FULL board on the
    public path — the exact failure this module exists to prevent,
    arriving through the back door.

    PROVEN BY CRASHING IT, not by reading the source. The version this
    replaces asserted that the string "FULL_DIR.mkdir" appeared before
    the string "is public" inside publish(), and it broke on 2026-08-22
    when that local was renamed — the write order was never touched. A
    test that fails when you rename a variable is pinned to the spelling
    of the fix rather than to the thing being guaranteed.
    """
    import os as _os
    import tempfile
    from pathlib import Path
    from engine import gate as _gate

    restore = _env(QB_PAYWALL="1")
    real = _os.replace
    seen = []

    def crash(src, dst):
        seen.append(str(dst))
        if len(seen) == 2:                      # the public write
            raise RuntimeError("power cut between the two writes")
        return real(src, dst)

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        public = root / "web" / "data" / "recommendations.json"
        public.parent.mkdir(parents=True)
        board = {"date": "x", "games": [1], "recommendations": [1, 2, 3]}
        _os.replace = crash
        try:
            try:
                _gate.publish(board, public, public.name)
            except RuntimeError:
                pass
            else:
                raise AssertionError("the fixture never crashed")
        finally:
            _os.replace = real
            restore()

        assert not public.exists(), (
            "the crash left a board on the PUBLIC path — and since the "
            "full copy is written first, that board is the full one")
        full = root / "data" / "built" / "recommendations.json"
        assert full.is_file(), "the private copy was not written first"
        assert len(json.loads(full.read_text())["recommendations"]) == 3


# --- reaching for the private copy directly ------------------------------------
def test_the_board_api_refuses_a_path_that_climbs_out():
    """`/api/board/<name>` takes its name from the URL. A name that can
    walk up turns an entitlement check into an arbitrary file read."""
    from engine import gate
    for bad in ("../secrets.json", "..%2Fsecrets.json", "/etc/passwd",
                "sub/dir.json", ".hidden.json", "recommendations.json/../x.json",
                "", "recommendations.txt", "recommendations"):
        assert gate.full_board(bad) is None, f"accepted {bad!r}"


def test_the_static_server_cannot_be_walked_out_of_the_web_root():
    src = _read("server.py")
    body = src[src.index("def _static("):]
    body = body[:body.index("\n    def ")]
    assert "is_relative_to" in body and ".resolve()" in body, \
        "path traversal is not guarded on the static handler"


def test_the_board_api_checks_entitlement_before_it_answers():
    src = _read("server.py")
    body = src[src.index("def _api_board("):]
    body = body[:body.index("\n    def ")]
    assert body.index("_entitled(") < body.index("return self._send(200"), \
        "the payload is sent before anybody checks who is asking"
    assert "402" in body and "401" in body


# --- the client is not the thing deciding --------------------------------------
def test_the_wall_is_not_what_protects_anything():
    """The paywall VIEW is a shop. If it were the protection, editing one
    variable in a console would open the site. The comment saying so is
    load-bearing documentation and is checked, because the next person to
    touch this needs to know which half is the lock."""
    app = app_js()
    i = app.index("THE PRICING WALL")
    head = app[i:i + 1800]
    assert "curl" in head and "gate.py" in head, \
        "nothing in the wall's own source says where the real protection is"


def test_the_client_asks_the_server_whether_it_is_walled():
    app = app_js()
    fn = app[app.index("async function paywallCheck("):]
    fn = fn[:fn.index("\n}")]
    assert "/api/billing/status" in fn, \
        "the client decides for itself whether the wall is up"


def test_the_service_worker_never_caches_a_board():
    """An installed app holding yesterday's FULL board in a cache would be
    a copy of the paid product living on disk past the subscription."""
    sw = _read("web", "sw.js")
    fetch = sw[sw.index('addEventListener("fetch"'):]
    assert '"/data/"' in fetch and '"/api/"' in fetch
    assert fetch.index('"/data/"') < fetch.index("respondWith")


# --- the entitlement itself ----------------------------------------------------
def test_an_unknown_board_is_gated_not_published():
    """The failure directions are not symmetric: wrongly gating a free
    board is a visible annoyance, wrongly publishing a paid one gives the
    product away silently. A board nobody classified must land on the
    safe side."""
    from engine import gate
    assert not gate.is_free("something_nobody_listed.json")


def test_turning_the_flag_off_restores_the_old_site_exactly():
    """The switch has to be reversible in one step. If redaction leaked
    into the off path, a rollback would not be a rollback."""
    from engine import gate
    restore = _env(QB_PAYWALL=None)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            pub = _public(tmp)
            gate.publish(dict(BOARD), pub, "recommendations.json")
            on_disk = json.loads(open(pub).read())
        assert on_disk == BOARD, "the paywall being off is not a no-op"
    finally:
        restore()


def test_the_record_stays_free_on_purpose():
    """It is the evidence the subscription is sold on, and a proof nobody
    can read persuades nobody. This is a decision, not an oversight, so it
    is pinned as one."""
    from engine import gate
    assert gate.is_free("record.json")
    restore = _env(QB_PAYWALL="1")
    try:
        out = gate.redact({"overall": {"settled": 9}}, "record.json")
        assert out.get("overall"), "the record was redacted"
    finally:
        restore()


# --- the flag does not seal what is already written ----------------------------
# Found 2026-08-20 by running the real server with QB_PAYWALL=1 and curling
# the picks file: it returned all 293 recommendations. This is the gap
# between "the switch is on" and "the site is sealed", and it is the one
# that would have bitten on the day Ethan first turned it on.


def _boards(tmp, **files):
    """A board directory shaped like the real one: `<tmp>/web/data`.

    IT USED TO BE A FLAT `<tmp>`, and that is what leaked. `gate.seal`
    keeps a full copy of every board it strips, and it resolves where to
    put that copy from the public path — `<root>/web/data/x.json` gives
    `<root>/data/built`. A flat directory matches no root, so the
    fallback sent every full copy into THIS CHECKOUT's `data/built/`,
    where `gate.board_source` reads them in preference to the real
    boards. `BOARD` below was sitting in a working copy as
    `recommendations.json`, three picks named A, B and C, and every
    internal tool that opens a board through `board_source` was reading
    it.

    Nothing about the assertions changes: callers take the directory
    back from here and never spell it themselves."""
    import os
    data = os.path.join(tmp, "web", "data")
    os.makedirs(data, exist_ok=True)
    for name, doc in files.items():
        with open(os.path.join(data, name), "w") as fh:
            json.dump(doc, fh)
    return data


def test_turning_the_flag_on_does_not_touch_a_file_already_written():
    """The thing itself. `redact` runs inside `publish()`, so a board
    written while the paywall was off stays whole when it goes on. On the
    droplet a restart rebuilds most boards, which is exactly why nobody
    noticed: the site mostly seals itself by accident."""
    from engine import gate
    restore = _env(QB_PAYWALL="1")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            d = _boards(tmp, **{"recommendations.json": dict(BOARD)})
            still = gate.unsealed(d)
            assert still and still[0]["rows"] >= 5, \
                "a board written before the flag went on reads as sealed"
    finally:
        restore()


def test_a_paid_board_nested_one_level_down_is_stripped_too():
    """THE ATTACK: read the picks out of a container the stripper never
    looked inside.

    `redact` walked `payload.items()` and nothing else, so a paid key was
    only paid at the top of the file. `cfb_build` publishes
    `out["cfb"] = {"near_misses": …, "pass_list": …}` — both names are in
    PAID_KEYS — and the public `web/data/cfb.json` carried twenty refused
    game markets with price, edge, book and the model's own number on
    each, while the identical key names at the top of the same file were
    correctly emptied. The board looked locked, which is what kept it
    invisible.
    """
    from engine import gate

    payload = {
        "generated_at": "2026-09-03T12:00:00Z", "sport": "cfb",
        "game_bets": [{"pick_label": "TOL ML", "odds": -160}],
        "cfb": {
            "pass_list": [{"selection": "TOL -3.5", "odds": -110,
                           "edge": 0.031, "book": "dk", "p_model": 0.61}],
            "near_misses": [{"selection": "Over 52.5", "edge": 0.024}],
            "no_qualifying": True,
            "counts": {"priced": 24, "published": 0},
        },
        "team_recent": {"TOL": [{"pts": 31}]},
        "games": [{"home": "TOL", "away": "BGSU"}],
    }
    out = gate.redact(payload, "cfb.json")
    assert out["cfb"]["pass_list"] == [], "the nested pass list shipped whole"
    assert out["cfb"]["near_misses"] == []
    blob = json.dumps(out)
    for secret in ("-110", '"dk"', "0.031", "TOL -3.5", "Over 52.5"):
        assert secret not in blob, f"{secret} survived redaction"
    # The free half of the same container, and the free keys beside it,
    # are untouched — a stripper that took those would be its own bug.
    assert out["cfb"]["counts"] == {"priced": 24, "published": 0}
    assert out["cfb"]["no_qualifying"] is True
    assert out["team_recent"] == {"TOL": [{"pts": 31}]}
    assert out["games"] == [{"home": "TOL", "away": "BGSU"}]
    # …and the count of what was withheld stays honest, by path.
    assert out["locked"]["cfb.pass_list"] == 1
    assert out["locked"]["cfb.near_misses"] == 1
    assert out["locked"]["game_bets"] == 1, \
        "top-level keys keep their bare names for every existing reader"
    # The caller's copy is the FULL one and must not have been touched.
    assert payload["cfb"]["pass_list"], "redact mutated its argument"


def test_the_detector_can_see_a_nested_leak_too():
    """`unsealed()` says "with the paywall on this must be empty. If it
    is not, the product is public and nobody has noticed." It counted the
    top level only, so the board that WAS leaking read as clean — the
    same shape as the board lint reading the stripped public copy and
    reporting it fine. A stripper and a detector that disagree about
    where to look is worse than neither."""
    from engine import gate

    leaky = {"sport": "cfb",
             "game_bets": [{"a": 1}, {"b": 2}],
             "cfb": {"pass_list": [{"odds": -110}]}}
    assert gate._paid_rows(leaky, "cfb.json") == 3, \
        "the nested row is invisible to the detector"
    assert gate._paid_rows(gate.redact(leaky, "cfb.json"), "cfb.json") == 0


def test_sealing_a_sealed_board_keeps_its_disclosure_intact():
    """`seal()` promises it is "safe at any time, safe twice", so a
    sealed board comes back through `redact`. The `locked` block's keys
    are deliberately the paid key names, so a walk that descends into it
    empties the disclosure and re-reports it as `locked.game_bets`.

    `_paid_rows` records the hour this cost on 2026-08-20 when it read
    `locked` as content; recursion is a new way into the same room."""
    from engine import gate

    payload = {"sport": "cfb", "game_bets": [{"a": 1}, {"b": 2}],
               "cfb": {"pass_list": [{"odds": -110}]}}
    once = gate.redact(payload, "cfb.json")
    twice = gate.redact(once, "cfb.json")
    assert once["locked"] == {"game_bets": 2, "cfb.pass_list": 1}
    assert twice == once, "re-sealing changed a correctly sealed board"
    # A key made a paid one later is sealed over the sealed file at the next restart, and forgets nothing.
    later = gate.redact(dict(once, qb_scenarios=[{"p": 1}, {"p": 2}, {"p": 3}]), "cfb.json")
    assert later["locked"] == {"game_bets": 2, "cfb.pass_list": 1, "qb_scenarios": 3}, later["locked"]
    assert later["qb_scenarios"] == []


def test_redaction_does_not_descend_into_the_rows_of_free_keys():
    """Dicts only. A field inside a free board's rows that happens to
    share a name with a paid board is data, not a paywall breach, and
    emptying it would be over-reach dressed as safety."""
    from engine import gate

    payload = {"sport": "nfl",
               "games": [{"home": "DET", "correlation": 0.4, "picks": 3}],
               "recommendations": [{"player": "X"}]}
    out = gate.redact(payload, "recommendations.json")
    assert out["games"] == [{"home": "DET", "correlation": 0.4, "picks": 3}]
    assert out["recommendations"] == []


def test_seal_strips_them_and_says_how_many():
    from engine import gate
    restore = _env(QB_PAYWALL="1")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            d = _boards(tmp, **{"recommendations.json": dict(BOARD)})
            res = gate.seal(d, verbose=False)
            assert res["sealed"] and res["sealed"][0]["withheld"] == 5
            assert gate.unsealed(d) == []
            on_disk = json.loads(open(os.path.join(d, "recommendations.json")).read())
            for paid in ("recommendations", "game_bets", "long_shots"):
                assert not on_disk.get(paid)
            assert on_disk.get("games"), "the free half went too"
            assert on_disk.get("locked"), "nothing says what was withheld"
    finally:
        restore()


def test_sealing_twice_is_harmless():
    """It will be run by somebody who is not sure whether they ran it."""
    from engine import gate
    restore = _env(QB_PAYWALL="1")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            d = _boards(tmp, **{"recommendations.json": dict(BOARD)})
            gate.seal(d, verbose=False)
            first = open(os.path.join(d, "recommendations.json")).read()
            again = gate.seal(d, verbose=False)
            assert again["sealed"] == [], "a sealed board was sealed again"
            assert open(os.path.join(d, "recommendations.json")).read() == first
    finally:
        restore()


def test_a_seal_against_another_tree_writes_nothing_into_this_one():
    """THE FIXTURE WAS ENDING UP IN THE WORKING COPY.

    `seal` reads the directory it is handed and used to write its full
    copies to the module-global FULL_DIR — so sealing a temp tree kept
    that tree's private boards in THIS checkout's `data/built/`, which is
    where `gate.board_source` looks first. `BOARD` was sitting there as
    `recommendations.json`, and every internal tool that opens a board
    through `board_source` — `parlays.arbitrate_slate`, `parlaycheck.py`,
    `launch.py --odds-doctor`, all three named in `board_source`'s own
    docstring as the reason it exists — was reading three picks called A,
    B and C instead of a board.

    It survived because the two ends cancelled: whatever `seal` wrote,
    `full_board` read back out of the same global. They stop cancelling
    the moment a file is already there, because `seal` declines to
    overwrite an existing full copy — so the first fixture to land won,
    permanently, and every later reader got it.

    Found by the nightly sweep 2026-09-03."""
    from pathlib import Path
    from engine import gate
    leak = gate.FULL_DIR / "recommendations.json"
    was_there = leak.is_file()
    restore = _env(QB_PAYWALL="1")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            d = _boards(tmp, **{"recommendations.json": dict(BOARD)})
            gate.seal(d, verbose=False)
            kept = Path(tmp) / "data" / "built" / "recommendations.json"
            assert kept.is_file(), \
                "the subscribers' copy was not kept beside the tree it came from"
            assert len(json.loads(kept.read_text())["recommendations"]) == 3, \
                "the full copy kept is not the full board"
    finally:
        restore()
    assert leak.is_file() == was_there, \
        f"sealing a temp tree wrote into this checkout: {leak}"


def test_publishing_into_another_tree_writes_nothing_into_this_one():
    """The same defect from `publish`'s side. It has always resolved the
    private directory from the public path, so this only ever went wrong
    when a CALLER handed it a path with no tree around it — which the
    two cheap fixtures in this file did, and the crash test below did
    not."""
    from pathlib import Path
    from engine import gate
    leak = gate.FULL_DIR / "recommendations.json"
    was_there = leak.is_file()
    restore = _env(QB_PAYWALL="1")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            gate.publish(dict(BOARD), _public(tmp), "recommendations.json")
            assert (Path(tmp) / "data" / "built" / "recommendations.json").is_file()
    finally:
        restore()
    assert leak.is_file() == was_there, \
        f"publishing to a temp tree wrote into this checkout: {leak}"


def test_the_private_half_follows_the_tree_the_server_was_pointed_at():
    """Both ends have to move together or neither may move.

    `seal` writes the private copy and `full_board` reads it; if only the
    writer became tree-relative, a server told to serve a temp tree would
    write there and read here. QB_WEB_DIR is the variable `server.py`
    already uses to relocate the served tree, and NOTHING IN PRODUCTION
    SETS IT — with it unset this is the constant it replaces, asserted
    here so the production path is pinned and not merely believed."""
    import subprocess
    import sys as _sys
    from pathlib import Path
    prog = ("from engine import gate; print(gate.FULL_DIR)")

    env = dict(os.environ)
    env.pop("QB_WEB_DIR", None)
    plain = subprocess.run([_sys.executable, "-c", prog], cwd=ROOT, env=env,
                           capture_output=True, text=True)
    assert plain.returncode == 0, plain.stderr[-800:]
    assert plain.stdout.strip() == str(Path(ROOT) / "data" / "built"), \
        f"the production path moved: {plain.stdout.strip()}"

    env["QB_WEB_DIR"] = "/tmp/qb-not-a-real-tree/web"
    moved = subprocess.run([_sys.executable, "-c", prog], cwd=ROOT, env=env,
                           capture_output=True, text=True)
    assert moved.returncode == 0, moved.stderr[-800:]
    assert moved.stdout.strip() == "/tmp/qb-not-a-real-tree/data/built", \
        ("the reader did not follow the served tree, so a server on a "
         f"temp copy still reads this checkout: {moved.stdout.strip()}")


def test_seal_never_overwrites_the_subscribers_full_copy():
    """THE FOOTGUN AN EARLIER CUT HAD. `publish()` writes its input to
    data/built/ as the FULL copy, so handing it an already-stripped board
    destroys the subscribers' data in the name of protecting it. Seal
    keeps an existing full copy untouched and only writes one when there
    is none."""
    from engine import gate
    src = _read("engine", "gate.py")
    body = src[src.index("def seal("):src.index("def unsealed(")]
    # BELOW THE DOCSTRING. seal's own docstring explains at length why it
    # does not call publish(), and a naive substring check fails on the
    # explanation rather than on the mistake — the fifth time that shape
    # has bitten a test today.
    code = body.split('"""')[2] if body.count('"""') >= 2 else body
    assert "if not full_path.is_file():" in code, \
        "seal overwrites data/built unconditionally"
    assert "publish(" not in code, \
        "seal republishes rather than stripping, so a stale private copy goes live"


def test_the_exposure_count_ignores_the_disclosure_block():
    """An hour lost to this on 2026-08-20. `locked` is a disclosure —
    "3 picks were withheld" — and `redact` copies it through like any
    other key, so counting a re-redaction made a correctly sealed board
    read as still leaking."""
    from engine import gate
    restore = _env(QB_PAYWALL="1")
    try:
        sealed = gate.redact(dict(BOARD), "recommendations.json")
        assert sealed.get("locked"), "fixture is not exercising the case"
        assert gate._paid_rows(sealed, "recommendations.json") == 0, \
            "a sealed board is counted as exposed because of its own locked block"
    finally:
        restore()


def test_todo_shouts_when_boards_are_still_public():
    """The switch and the seal are two steps, and the second is invisible.
    `--todo` is where Ethan looks, so it is where this has to appear."""
    src = _read("engine", "todo.py")
    assert "unsealed(" in src, "--todo cannot see an unsealed board"
    i = src.index("unsealed(")
    assert "--seal" in src[i:i + 900], "it reports the problem without the fix"


def test_seal_refuses_politely_when_the_paywall_is_off():
    from engine import gate
    restore = _env(QB_PAYWALL=None)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            d = _boards(tmp, **{"recommendations.json": dict(BOARD)})
            res = gate.seal(d, verbose=False)
            assert res.get("off") and not res["sealed"]
            on_disk = json.loads(open(os.path.join(d, "recommendations.json")).read())
            assert on_disk == BOARD, "it stripped a board on a free site"
    finally:
        restore()


# --- checkout ------------------------------------------------------------------
# Ethan sent a competitor's checkout as the render, 2026-08-20. The layout
# is his; the card fields are the part that must never be copied.


def test_no_card_field_is_ever_served_by_us():
    """THE RULE THIS PAGE EXISTS UNDER. In the render those fields look
    like part of the page and are not — the Link badge and the card box
    are the processor's iframe on the processor's origin. A card number
    typed into a field this repo serves puts us inside PCI scope, and this
    codebase's standing rule is that card details never touch this
    server. So the payment block is a SLOT."""
    app = app_js()
    fn = app[app.index("function checkoutHTML("):]
    fn = fn[:fn.index("\nfunction renderCheckout(")]
    low = fn.lower()
    for bad in ("card number", "cardnumber", "cvc", "cvv", "expiry",
                "exp-month", "autocomplete=\"cc-", "type=\"tel\""):
        assert bad not in low, f"a card field appeared in our own markup: {bad!r}"
    # …AND THE PAGE HAS TO SAY WHOSE PAGE TAKES IT. This used to accept
    # "whoever the processor turns out to be", because there wasn't one.
    # There is now (Stripe, 2026-08-21), so the weaker wording is no
    # longer good enough: somebody about to be redirected off this site
    # to type a card should be told, on this page, where they are going.
    assert "Stripe" in fn, \
        "the payment block does not name the processor it hands off to"
    assert ("reaches this server" in fn or "never reach this server" in fn
            or "belongs to them" in fn), \
        "nothing tells the reader the card does not come here"


def test_the_checkout_asks_for_a_card_and_never_for_a_code():
    """RETIRED 2026-09-09, and the two tests this replaces were right for
    the world they were written in. Their premise — "the reason this page
    is worth having before the processor question is settled" — expired
    when Stripe went live: a comp code redeemed at checkout was the way in
    while there was no processor, and now there is one.

    Ethan, with the box circled in a screenshot: "removing where it lets
    you put the promo codes in on the actual site since you can only put
    them in on the stripe page." A DISCOUNT code goes in Stripe's own
    field on Stripe's page; this box only ever took a comp code, which is
    a different object, and having them share a label three inches above
    a Pay button is the confusion he hit.

    Comp codes are NOT gone — `codeBoxHTML` still renders on the account
    page, which is in WALL_OPEN, so a code already handed out still
    redeems. What is gone is being asked for one while paying."""
    app = app_js()
    body = app[app.index("function checkoutHTML("):]
    body = body[:body.index("\nfunction renderCheckout(")]
    for gone in ("co-codebox", "coTryCode", "coApplyFree", "_coCode",
                 "Nothing to pay", "less than this term"):
        assert gone not in body, \
            f"the checkout still carries the comp-code path: {gone}"
    assert 'data-act="coPay"' in body, "the checkout no longer offers to take a card"


def test_a_code_can_still_be_redeemed_somewhere_a_walled_visitor_can_reach():
    """The half of the removal that would be a silent break. Somebody
    holding a comp code sees the wall, and if the only redeem box lived
    behind it they could never get in — and nobody would find out until a
    friend of Ethan's could not use the code Ethan gave them."""
    app = app_js()
    fn = app[app.index("async function renderBilling("):]
    fn = fn[:fn.index("\n/* \"Have a code?\"")]
    assert "codeBoxHTML(" in fn, "the account page lost the redeem box too"
    order = app[app.index("const WALL_OPEN = ["):]
    order = order[:order.index("]")]
    assert '"account"' in order, \
        "the account page is behind the wall, so a code cannot be redeemed at all"


def test_the_total_is_derived_and_never_asserted():
    """The $0 on the checkout has to come from something. It used to
    depend on `covered` — whether a comp code reached the term — and now
    the only thing that zeroes it is the trial. Either way the property
    is the same one, and it is why this survived the code box: the total
    is DERIVED from what the reader owes today, not typed."""
    app = app_js()
    body = app[app.index("function checkoutHTML("):]
    body = body[:body.index("\nfunction renderCheckout(")]
    total = re.search(r"const total = ([^;]+);", body)
    assert total, "the total is no longer computed in checkoutHTML"
    assert "trial" in total.group(1), \
        "the total does not depend on whether a trial applies"
    assert "pl.price" in total.group(1), \
        "the total is not derived from the plan's price"


def test_the_buy_button_is_the_loudest_thing_on_the_page():
    """`.btn primary` was invented — there is no such rule in the
    stylesheet — so the buy button rendered as a thin outline while
    .btn.ghost's panel fill made "back to plans" the loudest control on a
    checkout. Measured in a browser; the hierarchy was exactly inverted."""
    css = _read("web", "css", "styles.css")
    i = css.index(".pw-buy, .co-go {")
    rule = css[i:css.index("}", i)]
    assert "var(--brand-solid)" in rule, "the buy button has no fill of its own"
    j = css.index(".co-back {")
    back = css[j:css.index("}", j)]
    assert "background: none" in back, "the way out is still styled as a call to action"


def test_the_pages_open_behind_the_wall_have_a_way_back():
    """A DEAD END, found on a phone.

    `body.walled` hides the sidebar, the topbar and the tab bar. Two
    pages stay reachable behind it on purpose — Record, because it is the
    evidence the subscription is sold on, and Account, because somebody
    who has already paid has to be able to sign in. Landing on either
    left the reader with no navigation of any kind. Ethan: "there is no
    back button to get back to the paywall page, so you are just stuck
    there and have to close the app."

    Every exemption in the hash guard therefore owes the reader a way
    out. This checks the exemptions and the escape hatch against each
    other, so adding a third exempt page without one fails here.
    """
    app = app_js()
    html = _read("web", "index.html")

    assert 'id="wall-back"' in html, "the escape hatch is gone from the page"
    # Back to the live games since 2026-10-25: the free tier's home, and a
    # way out of the plans page has to lead somewhere other than the plans.
    assert 'href="#live"' in html, "it no longer leads back to the free pages"

    # Shown by the ROUTER, which is the one place that knows the current
    # view — a page drawing its own would have to remember to.
    i = app.index('const back = document.getElementById("wall-back")')
    block = app[i:i + 420]
    assert 'classList.contains("walled")' in block, \
        "the back link is not gated on the wall being up"
    for hidden_on in ('"paywall"', '"checkout"'):
        assert hidden_on in block, \
            f"the back link shows on {hidden_on}, where it is nonsense"

    # AND THE TWO LISTS AGREE. WALL_OPEN names the pages that stay open;
    # the escape hatch has to cover all of them.
    #
    # It used to read the `want === "record"` comparisons out of the
    # hashchange guard, because that is where the exemptions lived. They
    # moved: the guard was losing a race against the router's deferred
    # view transition and let #recommended through, so the refusal is in
    # `_switchViewNow` now and the exemptions are a named list. See
    # tests/test_wall_routing.py.
    m = re.search(r"const WALL_OPEN = \[([^\]]*)\]", app)
    assert m, "the wall no longer names its exemptions — this test is blind"
    exempt = set(re.findall(r'"([a-z]+)"', m.group(1)))
    # The wall itself, and the pages the back link reaches.
    #
    # "streak" added 2026-08-24: the free game is the acquisition funnel
    # (roadmap #4 — "builds your user base before the paywall flips on"),
    # so it stays open by design. The back link reaches it through the
    # same `name !== "paywall" && name !== "checkout"` branch this test
    # pins above — confirmed by rendering the page with the wall class
    # on: #wall-back is visible there like on Record.
    # "messages" added 2026-08-25: the friends inbox is session-gated,
    # never entitlement-gated — a share carries a pick's NAME and never
    # its contents (engine/social.py's pointer rule), so the page leaks
    # nothing, and an invited friend reading what was sent is the
    # acquisition funnel working. Back link confirmed by the same
    # generic `name !== "paywall" && name !== "checkout"` branch.
    # "zeno" added 2026-09-21: Ethan's own sportsbook tickets, public like
    # the Record — a person's real bets are the proof, not the product,
    # and the page carries none of the model's picks. Back link reaches
    # it through the same generic `name !== "paywall" && name !==
    # "checkout"` branch as Record.
    # "feed" added 2026-10-06: the public feed of parlays people post.
    # Open because the SERVER locks every paid leg for a reader who has
    # not paid (engine/socialfeed.public_leg) and refuses them the tail;
    # the page itself carries no model output. Back link confirmed by
    # rendering it with the wall on: #wall-back shows, as on Record.
    # "reset" added 2026-10-11: the Forgot password page. Someone locked
    # out is signed out, so it must open behind the wall exactly as sign-up
    # does, and it carries no model output — a form and two messages. Back
    # link confirmed by rendering #reset and #reset/<token> with the wall
    # on: #wall-back shows, and the token route lands on #reset.
    # "tools" added 2026-10-15: the Toolbox. Its calculators are arithmetic
    # on prices the reader types; its sport tools read the board the reader
    # already has, so a walled reader's sealed board shows the college meter
    # as a membership line, never a number. Back link confirmed by rendering
    # #tools with body.walled set: #wall-back visible, five calculators drawn.
    # "live", "game", "pbp", "fantasy", "mybets" added 2026-10-25: THE FREE
    # TIER (Ethan: "users can at least use the live feature and the chat and
    # look at live stats ... for free"). Each carries the app's own chrome
    # behind the wall now — tab bar, sidebar, locked tabs marked — so the way
    # around is the chrome itself; #wall-back is kept for the wall's own
    # standalone screens and leads to #live. Every one was rendered with
    # body.walled set (tests/test_the_free_tier.py): the game page drops its
    # paid sections for a member lock, the Live tab's picks rail likewise.
    # "why", "about", "features", "methodology", "status", "alerts" added
    # 2026-10-28 (Ethan: "whatever you think makes the most sense"): the
    # pages that sell the plan and Status read only free files and show no
    # pick; Alerts' feed is empty on the server without a plan. Way back
    # confirmed by rendering each as a free account with body.walled set:
    # the tab bar is there with Live, and none is drawn as a wall screen.
    assert exempt <= {"paywall", "checkout", "record", "account", "discord",
                      "signup", "streak", "messages", "zeno", "feed", "reset",
                      "tools", "live", "game", "pbp", "fantasy", "mybets",
                      "why", "about", "features", "methodology", "status", "alerts",
                      # 2026-10-30: the Pick of the Day, free; a free Home
                      # lands on it with the tab bar (test_the_pick_of_the_day_is_free).
                      "potd",
                      # 2026-11-03: standings, rosters, injuries, weather, a
                      # team's page and the races. Way back confirmed by
                      # opening each as a free account in a browser: the tab
                      # bar there, no wall screen, no lock on its menu entry
                      # (test_the_free_side_opens_the_facts).
                      "standings", "rosters", "injuries", "weather", "team", "race",
                      # 2026-12-07: the Simplified View's feed. Its parlays and
                      # picks are paid keys on disk; a free reader sees the day's
                      # free Top Pick, each league's counts and the plans, with
                      # the bar's Advanced switch and Get picks as the way round
                      # (tests/test_the_simplified_view_feed.py, in a browser).
                      "simple",
                      # 2026-11-05 (Ethan: "do all of them"): the Lab, with
                      # its public summary only. Way back confirmed in a
                      # browser as a free account: the Lab drawn, not the plans
                      # (tests/test_the_lab_opens_to_free_accounts).
                      "lab"}, (
        f"a new page is exempt from the wall: {exempt}. Confirm the back "
        "link reaches it, then add it here.")


def test_the_wall_does_not_bounce_a_reader_out_of_checkout():
    """This used to be spelled `state.view === "checkout"` inside the
    hashchange guard, and that read was the bug: `state.view` is set by
    the last COMPLETED view transition, and the router defers through
    `startViewTransition`, so during a hashchange it names the page being
    left. The exemption is a name in WALL_OPEN now, checked against the
    page being GONE TO, which is the thing the question was always about.
    """
    app = app_js()
    m = re.search(r"const WALL_OPEN = \[([^\]]*)\]", app)
    assert m, "the wall no longer names its exemptions"
    exempt = set(re.findall(r'"([a-z]+)"', m.group(1)))
    assert "checkout" in exempt, \
        "changing the hash mid-purchase throws them back to the plans"
    assert "record" in exempt, \
        "the Record page is no longer exempt, and it is free by design"
    assert "account" in exempt, \
        "no way to sign in from the wall, which leaves it with no door"
    # And the refusal reads the DESTINATION, never the current view.
    #
    # This used to be spelled "no `state.view` appears before the
    # assignment", which is a proxy rather than the property — and on
    # 2026-08-23 it convicted an innocent read. `_switchViewNow` now
    # captures the view it is LEAVING, one line before that assignment, so
    # a detail page can hand the board back its scroll position on the way
    # out. That read is ABOUT the current view; it is the one kind that is
    # always correct. What must never happen is the WALL asking.
    body = app[app.index("function _switchViewNow("):]
    body = body[:body.index("\n}\n")]
    args = re.findall(r"wallBlocked\(([^)]*)\)", body)
    assert args, "nothing checks the wall on a view change"
    assert set(args) == {"name"}, (
        f"the wall is deciding from something other than the destination: "
        f"{sorted(set(args))}")
    # The only read of state.view before the assignment is the leaving
    # capture, and it is named so the next person does not have to guess.
    before = body[:body.index("state.view = name")]
    reads = [ln.strip() for ln in before.split("\n")
             if "state.view" in ln and not ln.strip().startswith("//")]
    assert reads == ["const leaving = state.view;"], (
        f"a new read of the current view crept in ahead of the switch: "
        f"{reads}")


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
