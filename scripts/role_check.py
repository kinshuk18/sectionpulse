"""Sign in through the running full app as VIEWER and as CONTROLLER, and check what each may do.

Needs the compose stack (docker compose up -d --build web) and .env. Prints PASS or FAIL lines.
.venv/bin/python -m scripts.role_check [http://localhost:4200]

VIEWER: the ranking loads; the refresh button is not shown; POST /api/admin/refresh with its token is 403.
CONTROLLER: the refresh button is shown and the refresh call answers 204.
No console errors in either session.
"""
import json
import os
import sys

from playwright.sync_api import expect, sync_playwright

from db.common import env


def session(browser, base: str, user: str, password: str) -> tuple:
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/login")
    page.get_by_label("Username").fill(user)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("button", name="Sign out")).to_be_visible(timeout=30000)
    page.get_by_role("navigation").get_by_role("link", name="Map").click()
    expect(page.locator("tbody tr button").first).to_be_visible(timeout=60000)
    stored = page.evaluate("Object.values(sessionStorage).find(v => v.includes('token'))")
    token = json.loads(stored)["token"]
    return page, token, errors


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4200"
    cfg = env()
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("UI_REVIEW_CHROME") or None)

        page, token, errors = session(browser, base, "viewer", cfg["VIEWER_PASSWORD"])
        results.append(("VIEWER sees the ranking", True))
        results.append(("VIEWER has no refresh button",
                        page.get_by_role("button", name="Refresh ranking data").count() == 0))
        status = page.request.post(base + "/api/admin/refresh", headers={"Authorization": f"Bearer {token}"}).status
        results.append((f"VIEWER refresh blocked (HTTP {status})", status == 403))
        results.append((f"VIEWER console errors: {errors or 'none'}", not errors))
        page.close()

        page, token, errors = session(browser, base, "controller", cfg["CONTROLLER_PASSWORD"])
        results.append(("CONTROLLER has the refresh button",
                        page.get_by_role("button", name="Refresh ranking data").count() == 1))
        status = page.request.post(base + "/api/admin/refresh", headers={"Authorization": f"Bearer {token}"},
                                   timeout=120000).status
        results.append((f"CONTROLLER refresh allowed (HTTP {status})", status == 204))
        results.append((f"CONTROLLER console errors: {errors or 'none'}", not errors))
        browser.close()

    for name, ok in results:
        print(("PASS " if ok else "FAIL ") + name)
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    sys.exit(main())
