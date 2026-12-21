"""Check the public sample, its entry points and the advertised trial."""
import sys
import tempfile
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
sys.path.insert(0, str(ROOT))
from engine import analytics, billing


def test_public_report():
    html = (WEB / "sample-nfl.html").read_text(encoding="utf8")
    for word in ("Editorial retrospective", "391", "34–28", "21+", "1-800-GAMBLER",
                 "/#record", "/#paywall", "canonical", "buffalobills.com/news/",
                 "static.www.nfl.com/", "js/sample-nfl.js"):
        assert word in html, word
    for word in ("Fixture", "noindex", "Visitors at Home"):
        assert word not in html, word
    assert "https://qellysbook.com/sample-nfl.html" in (WEB / "sitemap.xml").read_text(encoding="utf8")
    assert "js/sample-nfl.js" in (WEB / "index.html").read_text(encoding="utf8")


def test_trial_terms_and_event_ownership():
    assert (billing.TRIAL_DAYS, billing.TRIAL_PLAN, billing.PLANS["monthly"]["cents"]) == (3, "monthly", 2500)
    assert "sample_trial_click" in analytics.CLIENT_EVENTS
    assert "trial_started" not in analytics.CLIENT_EVENTS



def test_static_discovery():
    home = (WEB / "index.html").read_text(encoding="utf8")
    assert 'href="/sample-nfl.html"' in home
    assert 'No login or card required' in (WEB / "sample-nfl.html").read_text(encoding="utf8")
    robots = (WEB / "robots.txt").read_text()
    assert "Allow: /" in robots and "sample-nfl" not in robots
    assert "Sitemap: https://qellysbook.com/sitemap.xml" in robots


def test_campaign_totals_keep_billing_separate():
    with tempfile.TemporaryDirectory() as tmp, patch.object(analytics, "enabled", return_value=True):
        db = Path(tmp) / "counts.db"
        for event in ("view", "view", "sample_trial_click"):
            assert analytics.record(event, "sample_nfl_instagram", "campaign", path=db)
        assert analytics.record("trial_started", path=db)
        assert analytics.record("view", "sample_nfl_other", "direct", path=db)
        with patch.object(analytics, "accounts_summary", return_value=[]):
            report = analytics.report(path=db)
        assert "instagram 2 1" in " ".join(report.split())
        assert "other 1 0" not in " ".join(report.split())
        assert "Sitewide trial starts (unattributed)  1" in report


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
