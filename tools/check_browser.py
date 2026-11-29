"""Browser verification against a running local Streamlit server."""
import argparse
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8501")
args = parser.parse_args()
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 1500}, device_scale_factor=1)
    page.goto(args.url, wait_until="networkidle")
    page.get_by_role("heading", name="Make something worth a second look.").wait_for()
    expect(page.get_by_alt_text("Poster preview: Hawaii escape")).to_have_count(0)
    page.get_by_text("Example", exact=True).click()
    page.get_by_alt_text("Poster preview: Hawaii escape").wait_for()
    page.screenshot(path=str(ROOT / "assets/interface-preview.png"), full_page=True)
    with page.expect_download() as download:
        page.get_by_role("button", name="Download PNG", exact=True).click()
    assert download.value.suggested_filename == "poster.png"
    assert page.get_by_role("button", name="Download SVG", exact=True).is_disabled()
    page.get_by_role("tab", name="Image library", exact=True).click()
    page.get_by_role("button", name="Load cloud images", exact=True).click()
    page.get_by_text("All 68 cloud images are ready", exact=True).wait_for(timeout=120000)
    expect(page.get_by_role("img", name="Cloud library image:", exact=False)).to_have_count(12)
    page.screenshot(path=str(ROOT / "assets/cloud-library-preview.png"), full_page=True)
    page.get_by_role("tab", name="Poster preview", exact=True).click()
    page.get_by_text("Upload", exact=True).click()
    page.get_by_test_id("stFileUploader").locator('input[type="file"]').set_input_files(str(ROOT / "assets/example_poster.png"))
    page.get_by_alt_text("Poster preview: example_poster").wait_for()
    page.get_by_text("Generate", exact=True).click()
    assert page.get_by_role("checkbox", name="Use shared cloud images", exact=True).is_checked()
    page.get_by_role("button", name="Generate poster", exact=True).click()
    page.get_by_text("Please provide", exact=False).wait_for()
    assert page.get_by_test_id("stException").count() == 0
    page.get_by_text("Example", exact=True).click()
    page.get_by_role("button", name="Show example poster", exact=True).click()
    page.get_by_alt_text("Poster preview: Hawaii escape").wait_for()
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Mobile horizontal overflow"
    page.screenshot(path=str(ROOT / "assets/interface-mobile.png"), full_page=True)
    browser.close()
print("Browser checks passed: preview, cloud library, default cloud generation, PNG download, upload, validation, and mobile layout.")
