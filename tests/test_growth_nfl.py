import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import analytics, billing


class Growth(unittest.TestCase):
    def test_review_only(self):
        from docs.growth_nfl.preview import render
        root = Path(__file__).resolve().parents[1]
        self.assertFalse((root / "web/sample-nfl.html").exists())
        html = render()
        for word in ("noindex", "Miss", "Win", "21+", "1-800-GAMBLER",
                     "/#record", "/#paywall", "canonical", "Fixture"):
            self.assertIn(word, html)
        self.assertEqual((billing.TRIAL_DAYS, billing.TRIAL_PLAN,
                          billing.PLANS["monthly"]["cents"]), (3, "monthly", 2500))
        self.assertIn("sample_trial_click", analytics.CLIENT_EVENTS)
        self.assertNotIn("trial_started", analytics.CLIENT_EVENTS)

    def test_preview_copy(self):
        from docs.growth_nfl.preview import build
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "web"
            build(dest)
            self.assertIn('/sample.js', (dest / "index.html").read_text())
            self.assertIn('Read a free sample report.', (dest / "sample.js").read_text())
            self.assertNotIn("sample-nfl", (dest / "sitemap.xml").read_text())


if __name__ == "__main__":
    unittest.main()
