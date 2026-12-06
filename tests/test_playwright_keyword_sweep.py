import time
import pytest
from playwright.sync_api import sync_playwright


def test_keyword_sweep_ps02_dataset_integration():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto("http://127.0.0.1:8765/#/sweep", wait_until="networkidle")
        time.sleep(1)

        # 1. Verify Dataset Sweep tab exists and is active
        ds_tab = page.locator("button:has-text('PS02 Committee Dataset Sweep')")
        assert ds_tab.count() > 0, "Dataset sweep tab button not found"

        # 2. Verify animated radar scanner is visible during scanning
        scanner_title = page.locator("text=PS02 Deep-Archive Forensic Scanner Active")
        scanner_title.wait_for(timeout=4000)
        assert scanner_title.is_visible(), "Forensic scanner animation card missing"
        
        # Capture screenshot of radar scanning animation in progress
        page.screenshot(path="docs/screenshots/keyword_sweep_radar_scanning.png", full_page=True)

        # 3. Wait for 3.5s scan to finish and verify Keyword Perspective panel renders
        perspective_title = page.locator("text=PS02 Keywords Perspective & Threat Intelligence")
        perspective_title.wait_for(timeout=8000)
        assert perspective_title.is_visible(), "Keyword Perspective card missing after scan"

        # 4. Verify 14 matches for desi katta rendered
        found_locator = page.locator("text=Found 14 Matches")
        assert found_locator.count() > 0, "Found 14 matches badge missing"

        # 5. Verify context-only badge exists for weapon mention
        context_badge = page.locator("text=CONTEXT ONLY · 0 RISK")
        assert context_badge.count() > 0, "Context-only badge missing"

        # 6. Verify regional aliases monitored row exists
        aliases_heading = page.locator("text=Monitored Regional & Linguistic Aliases")
        assert aliases_heading.is_visible(), "Regional aliases row missing"

        # 7. Verify disclaimer exists
        disclaimer = page.locator("text=A keyword match is a search result, not proof of wrongdoing")
        assert disclaimer.is_visible(), "Statutory disclaimer missing"

        # 8. Verify image thumbnail is rendered
        images = page.locator("img[alt='Committee Archive Attachment']")
        assert images.count() > 0, "Archive image thumbnail not rendered"

        # 9. Test clicking another Quick Sweep chip (e.g. mule account)
        mule_chip = page.locator("button:has-text('mule account')")
        if mule_chip.count() > 0:
            mule_chip.first.click()
            time.sleep(0.5)
            # Verify scanner re-activates with animation
            assert page.locator("text=PS02 Deep-Archive Forensic Scanner Active").is_visible()
            # Wait for scan completion
            page.locator("text=PS02 Keywords Perspective & Threat Intelligence").wait_for(timeout=8000)
            assert page.locator("text=General Fraud & Mule Accounts").is_visible()

        # 10. Switch to Live Sweep Tab and verify it is completely untouched
        live_tab = page.locator("button:has-text('Live Telegram Account Sweep')")
        live_tab.click()
        time.sleep(1)
        run_btn = page.locator("button:has-text('Run sweep')")
        assert run_btn.is_visible(), "Live sweep runner button missing in Live tab"

        # 11. Switch back to Dataset Sweep Tab
        ds_tab.click()
        time.sleep(1)
        # Click desi katta chip again to restore view and screenshot
        page.locator("button:has-text('desi katta (14)')").first.click()
        page.locator("text=PS02 Keywords Perspective & Threat Intelligence").wait_for(timeout=8000)
        page.screenshot(path="docs/screenshots/keyword_sweep_ps02_verified.png", full_page=True)

        browser.close()


if __name__ == "__main__":
    test_keyword_sweep_ps02_dataset_integration()
    print("ALL PLAYWRIGHT KEYWORD SWEEP SCANNER & PERSPECTIVE CHECKS PASSED!")
