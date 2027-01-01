"""Capture the 3 RoleGuard demo screenshots (Step 3.5) using Playwright.

Outputs:
  - assets/demo_allow.png
  - assets/demo_block_scope.png
  - assets/demo_block_spoof.png

Usage:
  pip install playwright && playwright install chromium
  python demo_app/capture_screenshots.py
"""

from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
DEMO_HTML = REPO_ROOT / "demo_app" / "index.html"
ASSETS_DIR = REPO_ROOT / "assets"

SCENES = [
    ("allow", "demo_allow.png"),
    ("block_scope", "demo_block_scope.png"),
    ("block_spoof", "demo_block_spoof.png"),
]


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    base_url = DEMO_HTML.as_uri()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 760})
        for scene, filename in SCENES:
            page.goto(f"{base_url}?scene={scene}", wait_until="load")
            page.wait_for_timeout(200)
            out_path = ASSETS_DIR / filename
            page.screenshot(path=str(out_path), full_page=True)
            print(f"Saved {out_path}")
        browser.close()


if __name__ == "__main__":
    main()
