"""Drive the running UI in the system Chrome: a smoke test that also saves the README screenshots.

Needs the model service (8000), the API (8080) and `npm start` (4200) running.
.venv/bin/pip install -r scripts/requirements.txt
.venv/bin/python -m scripts.screenshots
"""
import sys

from playwright.sync_api import expect, sync_playwright

from db.common import ROOT, env

BASE = "http://localhost:4200"
OUT = ROOT / "docs" / "img"


def main():
    cfg = env()
    OUT.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto(BASE)
        page.get_by_label("Username").fill("viewer")
        page.get_by_label("Password").fill(cfg["VIEWER_PASSWORD"])
        page.get_by_role("button", name="Sign in").click()
        expect(page.locator("tbody tr button").first).to_be_visible(timeout=20000)
        # short sections are a pixel long at country zoom, so count paths rather than test visibility
        expect(page.locator("path.leaflet-interactive")).not_to_have_count(0)
        page.wait_for_load_state("networkidle")
        page.screenshot(path=OUT / "bottlenecks.png")

        page.locator("tbody tr button").first.click()
        expect(page.locator(".bar-row").first).to_be_visible(timeout=20000)
        expect(page.locator(".sentence")).to_contain_text("minutes on average", timeout=20000)
        expect(page.locator("svg.days rect")).not_to_have_count(0)
        page.locator(".card", has=page.locator(".sentence")).screenshot(path=OUT / "section_card.png")

        page.get_by_role("link", name="Summary").click()
        expect(page.locator("#zones tbody tr")).not_to_have_count(0, timeout=20000)
        expect(page.locator("#months .bar-row")).to_have_count(13)
        page.screenshot(path=OUT / "summary.png")
        page.get_by_role("button", name="Show card").first.click()
        expect(page.locator("#concentration .sentence")).to_be_visible(timeout=20000)

        page.get_by_role("link", name="Train forecast").click()
        page.get_by_label("Train number or name").fill("12951")
        page.get_by_role("button", name="Search").click()
        page.get_by_role("button", name="12951").click()
        page.get_by_label("Last stop passed").select_option(index=1)
        page.get_by_label("Delay there (min)").fill("25")
        page.get_by_role("button", name="Forecast").click()
        expect(page.locator(".forecast")).to_contain_text("P50", timeout=20000)
        expect(page.locator(".forecast")).to_contain_text("From the model")
        page.screenshot(path=OUT / "forecast.png")
        browser.close()

    if errors:
        print("browser console errors:", *errors, sep="\n  ")
        sys.exit(1)
    print("UI smoke test passed; screenshots in docs/img/")


if __name__ == "__main__":
    main()
