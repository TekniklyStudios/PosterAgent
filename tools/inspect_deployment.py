"""Read the deployed UI without printing credential values."""
import argparse
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="https://posteragent.streamlit.app/")
args = parser.parse_args()
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 1100})
    page.on("pageerror", lambda error: print("Browser error:", str(error)[:500], flush=True))
    page.on("requestfailed", lambda request: print("Failed resource:", request.url.split("?")[0], request.failure, flush=True))
    page.goto(args.url, wait_until="domcontentloaded", timeout=90000)
    app_frame = None
    for attempt in range(25):
        for frame in page.frames:
            if frame.get_by_role("heading", name="Make something worth a second look.").is_visible():
                app_frame = frame
                break
        if app_frame is not None:
            break
        page.wait_for_timeout(1000)
    if app_frame is None:
        for frame in page.frames:
            print("Frame:", frame.url.split("?")[0], flush=True)
            print("Deployment state:", frame.locator("body").inner_text()[:8000], flush=True)
        raise RuntimeError("Deployment did not render the app")
    print("Initial page:", app_frame.locator("body").inner_text()[:13000], flush=True)
    app_frame.get_by_text("Generate", exact=True).click()
    app_frame.get_by_role("button", name="Generate poster", exact=True).wait_for()
    app_frame.get_by_text("Source library & API settings", exact=True).click()
    app_frame.locator('input[type="password"]').first.wait_for()
    print("Generation UI:", app_frame.locator("body").inner_text()[:13000], flush=True)
    populated = app_frame.locator('input[type="password"]').evaluate_all("elements => elements.map(element => element.value.length > 0)")
    print("Credential inputs populated:", populated, flush=True)
    print("Preview version:", app_frame.locator('[data-preview-version="2"]').count(), flush=True)
    browser.close()
