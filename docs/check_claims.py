"""Run with python3 docs/check_claims.py. Uses a disposable local origin."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import claims


class Reservations(unittest.TestCase):
    def test_paths(self):
        state = {}
        claims.change(state, "claim", "one", ["web/a.js", "data/"])
        for path in ("web/./a.js", "web", "data/file", "/tmp", "../a", ".", "*"):
            with self.assertRaises(ValueError):
                claims.change(state, "claim", "two", [path])
        with self.assertRaises(ValueError):
            claims.change(state, "claim", "one", ["other"])
        claims.change(state, "claim", "two", ["web/b.js"])
        with self.assertRaises(ValueError):
            claims.change(state, "extend", "two", ["other", "web"])
        self.assertEqual(state["two"], ["web/b.js"])
        claims.change(state, "release", "one", [])
        claims.change(state, "extend", "two", ["data/file"])
        self.assertEqual(state, {"two": ["data/file", "web/b.js"]})

    def test_race(self):
        git = claims.git
        here = Path.cwd()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                os.chdir(tmp)
                git("init", "-q", "--bare", "remote")
                git("init", "-q", "client")
                os.chdir("client")
                git("remote", "add", "origin", "../remote")
                git("config", "user.name", "Test")
                git("config", "user.email", "test@localhost")
                git("config", "commit.gpgsign", "false")
                Path("local").write_text("staged")
                git("add", "local")
                branch = git("symbolic-ref", "HEAD")
                before = git("write-tree")
                claims.save(None, {}, "init")
                head, first = claims.load()
                other, second = claims.load()
                claims.change(first, "claim", "one", ["web"])
                claims.change(second, "claim", "two", ["web/a.js"])
                claims.save(head, first, "first")
                with self.assertRaises(subprocess.CalledProcessError):
                    claims.save(other, second, "stale")
                latest, state = claims.load()
                self.assertEqual(state, first)
                with self.assertRaises(ValueError):
                    claims.change(state, "claim", "two", ["web/a.js"])
                claims.change(state, "release", "one", [])
                claims.save(latest, state, "release")
                self.assertEqual(claims.load()[1], {})
                self.assertEqual(git("write-tree"), before)
                self.assertEqual(Path("local").read_text(), "staged")
                self.assertEqual(git("symbolic-ref", "HEAD"), branch)
            finally:
                os.chdir(here)


if __name__ == "__main__":
    unittest.main()
