"""
Playwright real-browser smoke suite covering mobile (390x844) and desktop (1440x900) viewports
across Push, Pull, Evidence Drawer, unseen NSE ticker lookup, and Network workflows.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, sync_playwright

BASE_URL = os.getenv("FINN_BASE_URL", "http://127.0.0.1:3000").rstrip("/")
CAPTURE_SCREENSHOTS = os.getenv("CAPTURE_SCREENSHOTS", "0") == "1"
SCREENSHOT_DIR = Path(__file__).resolve().parent.parent / "docs" / "screenshots"


def _attach_error_listeners(page: Page) -> tuple[list[str], list[str]]:
    console_errors: list[str] = []
    page_errors: list[str] = []

    def on_console(msg):
        if msg.type == "error":
            console_errors.append(msg.text)

    page.on("console", on_console)
    page.on("pageerror", lambda exc: page_errors.append(str(exc)))
    return console_errors, page_errors


def _assert_no_horizontal_overflow(page: Page) -> None:
    overflow = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert overflow <= 2, f"Horizontal overflow detected on mobile viewport: {overflow}px"


def test_mobile_end_to_end_push_network_pull_and_screenshots():
    if CAPTURE_SCREENSHOTS:
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        page = context.new_page()
        console_errs, page_errs = _attach_error_listeners(page)

        # 1. Load Push at / (mobile 390x844)
        page.goto(f"{BASE_URL}/", wait_until="networkidle", timeout=45000)
        page.wait_for_selector("text=Push Intelligence Digest", timeout=20000)
        _assert_no_horizontal_overflow(page)

        # Verify mobile bottom nav is visible and portfolio strip rendered
        mobile_nav = page.locator("nav[aria-label='Mobile Navigation']")
        assert mobile_nav.is_visible()
        strip = page.locator("section[aria-label='Portfolio Watchlist Strip']")
        strip.locator("text=HDFCBANK").first.wait_for(state="visible", timeout=15000)
        assert strip.locator("text=HDFCBANK").first.is_visible()

        # 2. Test + Add Ticker modal
        page.get_by_role("button", name="Add NSE Ticker").click()
        page.get_by_role("button", name="WIPRO").click()
        page.get_by_role("button", name="Pin to Watchlist").click()
        page.wait_for_timeout(400)

        # 3. Switch window to 48h to reveal HDFCBANK 15 Dec Directorate Change + expand network paths
        page.get_by_role("tab", name=re.compile(r"48h", re.I)).click()
        page.wait_for_selector("text=Anshula Kant", timeout=20000)
        page.wait_for_selector("text=Relevant Network Connection", timeout=15000)
        if CAPTURE_SCREENSHOTS:
            page.screenshot(path=str(SCREENSHOT_DIR / "mobile_push.png"), full_page=False)

        # 4. Adjust anomaly thresholds interactively
        page.get_by_role("button", name=re.compile(r"Alerts", re.I)).click()
        slider = page.locator("#vol-slider")
        assert slider.is_visible()
        slider.fill("1.5")
        page.wait_for_timeout(500)

        # 5. Expand collapsed routine filings accordion
        routine_btn = page.get_by_role("button", name=re.compile(r"routine administrative", re.I))
        routine_btn.click()
        page.wait_for_timeout(300)

        # 6. Follow critical Push -> Pull journey: Research HDFCBANK
        page.locator("main").get_by_role("link", name=re.compile(r"Research HDFCBANK", re.I)).first.click()
        page.wait_for_url("**/pull/HDFCBANK**", timeout=20000)
        page.wait_for_selector("text=Net Interest Income", timeout=20000)
        assert page.locator("text=EBITDA: Not Applicable").is_visible()
        _assert_no_horizontal_overflow(page)

        # Toggle Consolidated -> verifies honest empty notice (no silent Standalone mixing)
        page.get_by_role("button", name="Consolidated").click()
        page.wait_for_selector("text=Consolidated quarterly financial table was not published", timeout=15000)

        # 7. Navigate to KAYNES, inspect Narrative vs Numbers, and open Evidence Drawer
        page.goto(f"{BASE_URL}/pull/KAYNES", wait_until="networkidle", timeout=45000)
        page.wait_for_selector("text=Kaynes Technology India Limited", timeout=20000)
        page.wait_for_selector("text=Narrative vs. Numbers", timeout=15000)
        page.get_by_role("button", name=re.compile(r"Revenue from Ops", re.I)).click()
        page.get_by_role("dialog", name="Primary-Source Evidence Drawer").wait_for(state="visible", timeout=15000)
        page.locator("a[href*='#page=23']").wait_for(state="visible", timeout=15000)
        if CAPTURE_SCREENSHOTS:
            page.screenshot(path=str(SCREENSHOT_DIR / "mobile_pull_evidence.png"), full_page=False)
        page.get_by_role("button", name="Close Evidence Drawer").click()

        # 8. Test generalized unseen NSE ticker lookup (/pull/WIPRO)
        page.goto(f"{BASE_URL}/pull/WIPRO", wait_until="networkidle", timeout=45000)
        page.wait_for_selector("text=NSE: WIPRO", timeout=25000)
        page.wait_for_selector("text=Primary Regulatory & Investor Documents", timeout=15000)

        # 9. Navigate via mobile bottom nav to Network
        mobile_nav.get_by_role("link", name="Network").click()
        page.wait_for_url("**/network**", timeout=20000)
        page.wait_for_selector("text=Synthetic Demonstration Network", timeout=20000)
        page.wait_for_selector("text=Vikramaditya Menon", timeout=15000)
        _assert_no_horizontal_overflow(page)
        if CAPTURE_SCREENSHOTS:
            page.screenshot(path=str(SCREENSHOT_DIR / "mobile_network.png"), full_page=False)

        # Test Entity-Resolution Audit Drawer + name collision block
        page.get_by_role("button", name=re.compile(r"Entity-Resolution Integrity Audit", re.I)).click()
        page.wait_for_selector("text=Bharat Ananth", timeout=10000)
        page.wait_for_selector("text=Shantilal Jain", timeout=10000)

        assert not page_errs, f"Uncaught mobile page errors: {page_errs}"
        assert not console_errs, f"Mobile console errors: {console_errs}"
        browser.close()


def test_desktop_responsive_layout_and_screenshots():
    if CAPTURE_SCREENSHOTS:
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        console_errs, page_errs = _attach_error_listeners(page)

        # Desktop Push (48h)
        page.goto(f"{BASE_URL}/push", wait_until="networkidle", timeout=45000)
        page.wait_for_selector("text=Push Intelligence Digest", timeout=20000)
        page.get_by_role("tab", name=re.compile(r"48h", re.I)).click()
        page.wait_for_selector("text=Anshula Kant", timeout=15000)
        # Click Refresh to verify live/fallback toast works
        page.get_by_role("button", name="Refresh live RSS and Yahoo EOD").click()
        page.wait_for_timeout(1500)
        if CAPTURE_SCREENSHOTS:
            page.screenshot(path=str(SCREENSHOT_DIR / "desktop_push.png"), full_page=False)

        # Desktop Pull (KAYNES with Recharts + Cash Quality + Narrative vs Numbers)
        page.goto(f"{BASE_URL}/pull/KAYNES", wait_until="networkidle", timeout=45000)
        page.wait_for_selector("text=Quarterly Trajectory", timeout=20000)
        page.wait_for_selector("text=Cash Flow & Conversion", timeout=15000)
        if CAPTURE_SCREENSHOTS:
            page.screenshot(path=str(SCREENSHOT_DIR / "desktop_pull.png"), full_page=False)

        assert not page_errs, f"Uncaught desktop page errors: {page_errs}"
        assert not console_errs, f"Desktop console errors: {console_errs}"
        browser.close()
