"""Keep a Streamlit Community Cloud app awake.

Community Cloud hibernates an app after 12 hours without a visitor. A plain
HTTP request does not count (the app only wakes over a websocket), so this
opens the page in a real headless browser, clicks "Yes, get this app back up!"
if the app is asleep, and waits until the dashboard has actually rendered.

Usage: python keepalive.py <app-url>
"""
import sys
import time

from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

WAKE_BUTTON = "button:has-text('get this app back up')"
APP_READY = "[data-testid='stApp']"
BOOT_TIMEOUT_MS = 5 * 60 * 1000


def main(url: str) -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=90_000)
        time.sleep(5)  # the sleep page renders a moment after load

        if page.locator(WAKE_BUTTON).count():
            print("App was asleep, clicking wake button")
            page.locator(WAKE_BUTTON).first.click()

        deadline = time.time() + BOOT_TIMEOUT_MS / 1000
        while time.time() < deadline:
            asleep = page.locator(WAKE_BUTTON).count() > 0
            # Community Cloud serves the app inside an iframe on *.streamlit.app
            ready = page.locator(APP_READY).count() > 0 or any(
                f.locator(APP_READY).count() > 0 for f in page.frames[1:]
            )
            if ready and not asleep:
                time.sleep(15)  # hold the websocket so it registers as a visit
                print("App is up")
                browser.close()
                return 0
            time.sleep(5)

        page.screenshot(path="keepalive-failure.png")
        print("App did not come up within 5 minutes", file=sys.stderr)
        browser.close()
        return 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
