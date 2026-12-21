"""Standalone, signed-out field guide."""
from pathlib import Path

PAGE = Path(__file__).resolve().parents[1] / "web" / "football-roof-weather.html"


def test_standalone_guide():
    html = PAGE.read_text(encoding="utf8")
    for label in ("Dome", "not pulled", "Retractable", "noindex", "width=device-width"):
        assert label in html
    for unwanted in ("<script", "/api/", "#weather", "#signup", "#paywall"):
        assert unwanted not in html


def test_first_party_sources():
    html = PAGE.read_text(encoding="utf8")
    assert "2017-10-22" in html and "www.colts.com/news/" in html
    assert "https://www.weather.gov/wrn/hourly-weather-graph" in html
    assert 'href="https://www.weather.gov/"' in html


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
