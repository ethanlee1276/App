import sys

import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import analytics, billing


class Growth(unittest.TestCase):
    def test_public_report(self):
        root = Path(__file__).resolve().parents[1]
        web = root / "web"
        html = (web / "sample-nfl.html").read_text(encoding="utf8")
        for word in ("Editorial retrospective", "391", "34–28", "21+", "1-800-GAMBLER",
                     "/#record", "/#paywall", "canonical", "buffalobills.com/news/",
                     "static.www.nfl.com/", "js/sample-nfl.js"):
            self.assertIn(word, html)
        for word in ("Fixture", "noindex", "Visitors at Home"):
            self.assertNotIn(word, html)
        self.assertIn("https://qellysbook.com/sample-nfl.html", (web / "sitemap.xml").read_text())
        self.assertIn("js/sample-nfl.js", (web / "index.html").read_text(encoding="utf8"))
        self.assertEqual((billing.TRIAL_DAYS, billing.TRIAL_PLAN,
                          billing.PLANS["monthly"]["cents"]), (3, "monthly", 2500))
        self.assertIn("sample_trial_click", analytics.CLIENT_EVENTS)
        self.assertNotIn("trial_started", analytics.CLIENT_EVENTS)

if __name__ == "__main__":
    unittest.main()
