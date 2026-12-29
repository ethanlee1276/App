"""A strange body gets an answer, never a dropped connection.

29 December 2026, the security review: a field of the wrong kind, a number no
database holds or a body nested thousands deep raised inside the handler, so
the caller got nothing and the journal got a traceback. Each is now read as
"not a value" and answered like any other mistake.

Run directly: `python3 tests/test_a_strange_body_gets_an_answer.py`
"""
import io
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["QB_ACCOUNTS_DB"] = os.path.join(tempfile.mkdtemp(), "accounts.db")

import server as S                                          # noqa: E402

ODD = [{}, [1], "x", 1e999, 10 ** 40, None, True, "-3"]


class Door(S.Handler):
    def __init__(self, raw=b""):
        self.said, self.path, self.client_address = [], "/", ("127.0.0.1", 1)
        self.headers, self.rfile = {"Content-Length": str(len(raw))}, io.BytesIO(raw)

    def _send(self, code, body, *a, **k):
        self.said.append(code)

    def _account(self, conn):
        return {"id": self.uid} if getattr(self, "uid", 0) else None


def test_an_id_of_any_kind_is_a_number_the_database_can_hold():
    got = [S._int(v) for v in ODD]
    assert got == [0, 0, 0, 0, 0, 0, 1, -3], got
    assert S._int("41") == 41 and S._int(2 ** 63 - 1) == 2 ** 63 - 1


def test_every_social_door_answers_a_field_of_the_wrong_kind():
    A = S._acct()
    conn = A.connect()
    code, out = A.create_user(conn, "one@example.com", "correct horse battery", confirmed=True)
    assert code == 200, out
    conn.close()
    src = open(os.path.join(ROOT, "server.py"), encoding="utf-8").read()
    i = src.index("    def _social_post(self")
    import re
    paths = sorted(set(re.findall(r'path == "([\w/-]+)"', src[i:src.index("\n    def ", i + 10)])) | {"seen"})
    assert len(paths) >= 8, paths
    for path in paths:
        for odd in ODD:
            d = Door()
            d.uid = int(out["id"])
            d._social_post(path, {k: odd for k in ("to", "id", "friend")})
            assert len(d.said) == 1 and d.said[0] < 500, (path, odd, d.said)


def test_half_an_emoji_is_left_out_and_the_rest_stands():
    whole, half = "nice \U0001F525 pick", "nice \ud83d"
    import json
    assert S._said(json.dumps({"t": whole}).encode()) == {"t": whole}
    assert S._said(json.dumps({"t": half, "n": [1, half]}).encode()) == {"t": "nice ", "n": [1, "nice "]}
    assert S._said(b'{"t":"nice \\uD83D"}') == {"t": "nice "}                       # written in capitals, as some phones do
    assert S._said(b'{"t":"a \\\\ud83d b"}') == {"t": "a \\ud83d b"}                # typed out, it is only text
    # And the doors take it: a wrong password is a wrong password.
    raw = json.dumps({"email": "one@example.com", "password": "wrong horse \ud83d"}).encode()
    d = Door(raw)
    d.path, d.close_connection = "/api/account/login", False
    d.headers.update({"X-Forwarded-Proto": "https"})
    d.do_POST()
    assert d.said == [403], d.said                   # its own words for "that is not the password"


def test_a_body_nested_thousands_deep_is_a_bad_body():
    from engine import activity as ACT, analytics as AN, whoson as W
    was = AN.enabled, ACT.enabled, W.policy_ready, S.json
    AN.enabled = ACT.enabled = W.policy_ready = lambda *a: True

    class TooDeep:                                           # how deep the parser goes is the Python's own; this is past it
        dumps = staticmethod(was[3].dumps)

        @staticmethod
        def loads(raw):
            raise RecursionError("maximum recursion depth exceeded")
    try:
        S.json = TooDeep
        for name in ("_event", "_activity", "_here"):
            deep = Door(b"[" * 900)
            getattr(deep, name)()
            assert deep.said == [204], (name, deep.said)
    finally:
        AN.enabled, ACT.enabled, W.policy_ready, S.json = was


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
