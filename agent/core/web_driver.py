"""
web_driver.py — Playwright-based browser automation layer.

Why this file exists:
Pure GUI clicks inside web browsers can fail due to sub-pixel rendering differences,
scroll shifts, or dynamic DOM elements. BrowserAutomation provides a dual-mode engine
allowing web tasks to use Playwright for direct DOM manipulation while keeping
OS-level xdotool as a robust fallback.
"""

from typing import Optional

try:
    from playwright.sync_api import sync_playwright
    HAS_PLAYWRIGHT = True
except ImportError:
    HAS_PLAYWRIGHT = False


class BrowserAutomation:
    """Manages browser automation inside the sandbox display."""

    def __init__(self, display: str = ":1"):
        self.display = display
        self.playwright = None
        self.browser = None
        self.page = None

    def start(self, headless: bool = False) -> bool:
        """Starts Playwright and launches Chromium inside active display :1."""
        if not HAS_PLAYWRIGHT:
            print("[BrowserAutomation] Playwright is not installed.")
            return False

        try:
            self.playwright = sync_playwright().start()
            self.browser = self.playwright.chromium.launch(
                headless=headless,
                args=[f"--display={self.display}", "--no-sandbox"],
            )
            self.page = self.browser.new_page()
            return True
        except Exception as e:
            print(f"[BrowserAutomation] Failed to launch Chromium: {e}")
            return False

    def goto(self, url: str, timeout: int = 5000) -> bool:
        """Navigates to specified URL."""
        if not self.page:
            return False
        try:
            self.page.goto(url, timeout=timeout)
            return True
        except Exception as e:
            print(f"[BrowserAutomation] goto failed for {url}: {e}")
            return False

    def navigate(self, url: str, timeout: int = 5000) -> bool:
        """Alias for goto."""
        return self.goto(url, timeout=timeout)

    def click_selector(self, selector: str, timeout: int = 3000) -> bool:
        """Attempts to click a DOM element directly."""
        if not self.page:
            return False
        try:
            self.page.click(selector, timeout=timeout)
            return True
        except Exception as e:
            print(f"[BrowserAutomation] click_selector failed for {selector}: {e}")
            return False

    def try_dom_click(self, selector: str, timeout: int = 1500) -> bool:
        """Attempts direct DOM element interaction."""
        return self.click_selector(selector, timeout=timeout)

    def fill_input(self, selector: str, text: str, timeout: int = 3000) -> bool:
        """Attempts to fill an input field directly."""
        if not self.page:
            return False
        try:
            self.page.fill(selector, text, timeout=timeout)
            return True
        except Exception as e:
            print(f"[BrowserAutomation] fill_input failed for {selector}: {e}")
            return False

    def get_text(self, selector: str, timeout: int = 3000) -> Optional[str]:
        """Reads text content of a DOM selector."""
        if not self.page:
            return None
        try:
            return self.page.text_content(selector, timeout=timeout)
        except Exception:
            return None

    def close(self):
        """Closes browser and stops Playwright."""
        try:
            if self.page:
                self.page.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
        except Exception:
            pass
        finally:
            self.page = None
            self.browser = None
            self.playwright = None


# Alias matching PlaywrightDriver
PlaywrightDriver = BrowserAutomation

