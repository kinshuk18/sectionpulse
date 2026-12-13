"""UI review pass: screenshots of every tab at 1440 px and 390 px, plus checks.

Checks console errors, failed requests, links that do not answer, and elements wider than the page.
Run against the demo build or the live site:

    python scripts/ui_review.py http://127.0.0.1:4310/ docs/img
    python scripts/ui_review.py https://kinshuk18.github.io/sectionpulse/ /tmp/live
"""

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGES = [("home", "#/"), ("map", "#/map"), ("summary", "#/summary"), ("forecast", "#/train")]
# text that only the right page shows: a hash-only change returns before Angular has drawn it
EXPECT = {"home": "How to read each tab", "map": "Where do trains lose time?", "summary": "Top 20 stretches",
          "forecast": "Forecasts against what happened"}
WIDTHS = {"desktop": (1440, 900), "phone": (390, 844)}

OVERFLOW_JS = """() => {
  const w = document.documentElement.clientWidth, out = [];
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width && r.right > w + 1 && !el.closest('.scroll, table, .leaflet-container')) {
      out.push(el.tagName.toLowerCase() + '.' + el.className + ' right=' + Math.round(r.right));
    }
  }
  return out.slice(0, 10);
}"""


def main(base: str, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    with sync_playwright() as p:
        # UI_REVIEW_CHROME: an already installed Chromium, when the Playwright build does not match
        browser = p.chromium.launch(executable_path=os.environ.get("UI_REVIEW_CHROME") or None)
        for size, (w, h) in WIDTHS.items():
            page = browser.new_page(viewport={"width": w, "height": h})
            page.on("console", lambda m, s=size: m.type == "error" and problems.append(f"[{s}] console: {m.text}"))
            page.on("pageerror", lambda e, s=size: problems.append(f"[{s}] page error: {e}"))
            page.on("requestfailed", lambda r, s=size: problems.append(f"[{s}] failed: {r.url}"))
            page.on(
                "response",
                lambda r, s=size: r.status >= 400 and "basemaps" not in r.url and problems.append(f"[{s}] {r.status}: {r.url}"),
            )
            for name, hash_ in PAGES:
                page.goto(base + hash_)
                page.get_by_text(EXPECT[name], exact=True).first.wait_for(timeout=20000)
                page.wait_for_load_state("networkidle")
                if name == "map":
                    page.locator("table button.link").first.click()  # open the first stretch
                    page.wait_for_timeout(800)
                    page.evaluate("window.scrollTo(0, 0)")
                    page.wait_for_timeout(2500)  # basemap tiles
                if name == "summary":
                    page.get_by_role("button", name="Show card").first.click()
                    page.wait_for_load_state("networkidle")
                for o in page.evaluate(OVERFLOW_JS):
                    problems.append(f"[{size}] {name} overflow: {o}")
                page.screenshot(path=str(out / f"{name}-{size}.png"), full_page=(name != "map"))
                if name == "home":
                    for href in page.eval_on_selector_all("main a[href^='http']", "a => a.map(x => x.href)"):
                        status = page.request.get(href).status
                        if status >= 400:
                            problems.append(f"broken link {href}: {status}")
            page.close()
        browser.close()
    for line in problems:
        print(line)
    print(f"{len(problems)} problems; screenshots in {out}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], Path(sys.argv[2])))
