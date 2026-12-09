"""Four college basketball schools resolve by the books' names, and an alias never peels into a school's own name
(9 December 2026).

The board's new odds_drops (the dropped events by name) named them on its first build: "UMKC Kangaroos" (ESPN's Kansas
City), "Fort Wayne Mastodons" (Purdue Fort Wayne), "Tenn-Martin Skyhawks" (UT Martin) and "Cal Baptist Lancers"
(California Baptist). Each of their games dropped out of the night's lines and the props pull, Utah's and Xavier's home
games among them. And the alias path used to peel a swapped name back word by word: "kansas city kangaroos" would have
ended at "kansas", Kansas, on a night it plays. A swapped name now stops at ESPN's spelling of the school.

    python3 tests/test_four_college_schools_resolve_by_the_books_names.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.sources import cfbdata as C                       # noqa: E402

LOOKUP = {"kansas city": "UMKC", "kansas city roos": "UMKC", "purdue fort wayne": "PFW",
          "ut martin": "UTM", "ut martin skyhawks": "UTM", "california baptist": "CBU",
          "kansas": "KU", "utah": "UTAH", "xavier": "XAV", "eastern illinois": "EIU", "north alabama": "UNA"}


def test_the_four_resolve():
    assert C.resolve_team("UMKC Kangaroos", LOOKUP) == "UMKC"
    assert C.resolve_team("Fort Wayne Mastodons", LOOKUP) == "PFW"
    assert C.resolve_team("Tenn-Martin Skyhawks", LOOKUP) == "UTM"
    assert C.resolve_team("Cal Baptist Lancers", LOOKUP) == "CBU"
    # their opponents resolved before and still do
    assert C.resolve_team("Utah Utes", LOOKUP) == "UTAH" and C.resolve_team("Xavier Musketeers", LOOKUP) == "XAV"


def test_control_an_alias_never_lands_on_another_school():
    no_umkc = {k: v for k, v in LOOKUP.items() if v != "UMKC"}
    assert C.resolve_team("UMKC Kangaroos", no_umkc) == "", "not Kansas: a miss stays a counted miss"
    no_cbu = {k: v for k, v in LOOKUP.items() if v != "CBU"}
    assert C.resolve_team("Cal Baptist Lancers", {**no_cbu, "california": "CAL"}) == "", "not Cal"
    # the older aliases are held to the same: "southern miss" never peels to Southern
    assert C.resolve_team("Southern Mississippi Golden Eagles", {"southern": "SOU"}) == ""
    assert C.resolve_team("Southern Mississippi Golden Eagles", {"southern miss": "USM", "southern": "SOU"}) == "USM"


def test_espns_own_spelling_still_wins_first():
    assert C.resolve_team("Kansas Jayhawks", LOOKUP) == "KU"
    assert C.resolve_team("UT Martin Skyhawks", LOOKUP) == "UTM"
    assert C.resolve_team("Purdue Fort Wayne Mastodons", LOOKUP) == "PFW"


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
