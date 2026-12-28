"""Walk through the running app in a browser and save screenshots for the README.

Start the app first, then run: python scripts/capture_screenshots.py [url]
Needs Playwright with a Chromium-based browser.
"""

import io
import os
import sys
from pathlib import Path

import pypdfium2
from make_specimen_bill import LABELLED, make_pdf
from playwright.sync_api import Page, expect, sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501"
OUTPUT = Path(__file__).resolve().parents[1] / "screenshots"
WAIT = 120_000


def open_page(page: Page, name: str) -> None:
    page.locator("[data-testid=stSidebarNavLink]", has_text=name).click()
    expect(page.locator("h1")).to_have_text(name, timeout=WAIT)
    settle(page)


def settle(page: Page) -> None:
    page.wait_for_timeout(800)
    expect(page.get_by_test_id("stStatusWidget")).to_have_count(0, timeout=WAIT)
    page.wait_for_timeout(1200)
    if page.get_by_test_id("stException").count():
        raise SystemExit(f"The app showed an error: {page.get_by_test_id('stException').first.inner_text()}")


def shot(page: Page, name: str) -> None:
    page.mouse.move(5, 5)
    page.screenshot(path=OUTPUT / f"{name}.png")
    print("saved", name)


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    buffer = io.BytesIO()
    pypdfium2.PdfDocument(make_pdf(LABELLED))[0].render(scale=2).to_pil().convert("RGB").save(buffer, "JPEG", quality=85)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get("CHROME_PATH"), args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1360, "height": 1000})
        page.goto(URL, timeout=WAIT)
        expect(page.locator("h1")).to_be_visible(timeout=WAIT)
        settle(page)
        shot(page, "home")

        # Photo of a specimen bill, through OCR, to a saved record.
        page.get_by_role("button", name="Add a bill").click()
        expect(page.locator("h1")).to_have_text("Bill Analyzer", timeout=WAIT)
        page.locator("input[type=file]").set_input_files({"name": "specimen.jpg", "mimeType": "image/jpeg", "buffer": buffer.getvalue()})
        expect(page.get_by_text("Check what was read")).to_be_visible(timeout=WAIT)
        settle(page)
        page.get_by_text("Check what was read").scroll_into_view_if_needed()
        shot(page, "bill_analyzer")
        page.get_by_role("button", name="Save bill").click()
        expect(page.get_by_text("Bill saved: 246 units")).to_be_visible(timeout=WAIT)

        page.get_by_role("button", name="Clear my data").click()
        settle(page)
        page.locator("[data-testid=stSidebarNavLink]", has_text="Home").click()
        page.get_by_role("button", name="Explore a sample household").click()
        expect(page.locator("h1")).to_have_text("Consumption Dashboard", timeout=WAIT)
        settle(page)
        shot(page, "dashboard")
        page.get_by_role("button", name="Prepare PDF report").click()
        expect(page.get_by_role("button", name="Download PDF report")).to_be_visible(timeout=WAIT)

        open_page(page, "Tariff")
        page.get_by_label("Rate per unit").fill("7.00")
        page.get_by_label("Fixed charge a month").fill("100")
        page.get_by_label("Fixed charge a month").press("Enter")
        settle(page)
        page.get_by_role("button", name="Save tariff").click()
        expect(page.get_by_text("Tariff saved")).to_be_visible(timeout=WAIT)
        settle(page)
        shot(page, "tariff")

        for title, name in [("Bill Prediction", "prediction"), ("Anomaly Detection", "anomalies"), ("Historical Comparison", "comparison")]:
            open_page(page, title)
            shot(page, name)
        open_page(page, "Appliance Estimator")
        page.get_by_role("button", name="Fill with example appliances").click()
        settle(page)
        shot(page, "appliances")
        open_page(page, "Energy Recommendations")
        shot(page, "recommendations")
        page.locator("[data-testid=stSidebarNavLink]", has_text="About").click()
        expect(page.locator("h1")).to_have_text("About GridWise", timeout=WAIT)
        settle(page)
        shot(page, "about")
        page.close()

        phone = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        phone.goto(URL, timeout=WAIT)
        phone.get_by_role("button", name="Explore a sample household").click(timeout=WAIT)
        expect(phone.locator("h1")).to_have_text("Consumption Dashboard", timeout=WAIT)
        settle(phone)
        shot(phone, "phone_dashboard")
        browser.close()


if __name__ == "__main__":
    main()
