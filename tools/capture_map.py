"""Print the web feature catalogue and a deny-by-default crop allowlist."""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.ui_capture import ROOMS


def array(js, key):
    # Read the existing literal lists without executing app code.
    data = js.split("const " + key + " = ")[1].split("\n];")[0] + "]"
    data = re.sub(r"^\s*//.*$", "", data, flags=re.M)
    return json.loads(re.sub(r",\s*\]", "]", data))


def build():
    def read(path):
        return (ROOT / path).read_text(encoding="utf8")
    html = read("web/index.html")
    more = read("web/js/more.js")
    groups = array(more, "FEATURES")
    views = sorted(set(re.findall(r'id="view-([\w-]+)"', html)))
    old = json.loads(read("docs/inventory-baseline.json"))["views"]
    boundaries = {
        "compare": "Start A or B? Empty chooser and scoring controls only",
        "injuries": "Injuries & News. Aggregate NFL designation tiles only",
        "audit": "Game reports. Single public NBA fact-check row only, no picks or report expansion",
        "crypto": "Crypto market. Aggregate tiles only, no holdings, outlook or recommendations",
    }
    return {
        "schema": 1, "source": "web/js/more.js FEATURES rendered at #features",
        "scope": "web catalogue, not entitlements or production verification",
        "capture_default": "blocked", "publish": False,
        "columns": ["display_label", "data-ftview or null"],
        "catalogue": {name: [[row[0], row[2] if len(row) > 2 else None] for row in rows]
                      for name, _, rows in groups},
        "store_app_exclusions": json.loads(more.split("const STORE_APP_ROWS = new Set(")[1].split(");")[0]),
        "shell_view_ids": views,
        "nav_data_view": sorted(set(re.findall(r'data-view="([\w-]+)"', html))),
        "nav_data_sport": sorted(set(re.findall(r'data-sport="([\w-]+)"', html))),
        "marketing_only": {
            "web/js/account.js WF_FEATURES": [x[1] for x in array(read("web/js/account.js"), "WF_FEATURES")],
            "web/js/app.js PLAN_FEATURES": array(read("web/js/app.js"), "PLAN_FEATURES")},
        "legacy_baseline": {"source": "docs/INVENTORY.md via docs/inventory-baseline.json",
                            "view_ids": old, "absent_from_shell": sorted(set(old) - set(views))},
        "sample_or_preview_only": sorted(p.name for p in (ROOT / "web").glob("*.html")
                                         if p.name.startswith(("sample-", "preview-", "og-card"))),
        "verified_local_fixture_crops": {
            key: {"route": ("/?sport=nba" if key == "audit" else "/") + "#" + room,
                  "selector": selector, "boundary": boundaries[key],
                  "modes": ["illustrative"] + (["approved_archive"] if key in ("audit", "crypto") else [])}
            for key, (room, selector, _, _) in ROOMS.items()},
    }


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=1))
