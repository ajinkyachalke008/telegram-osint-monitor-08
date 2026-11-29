"""Capture Scrolled Results Inspector for Visual Payment & Image Forensics."""
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ARTIFACT_DIR = Path(r"C:\Users\AJINKYA CHALKE\.gemini\antigravity\brain\a0e40249-1e76-41dd-a590-e33417a90dd7")
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1480, "height": 1000})
        page = context.new_page()

        print("[1] Loading http://localhost:8765/#/visual_forensics ...")
        page.goto("http://localhost:8765/#/visual_forensics", wait_until="networkidle")
        time.sleep(2)

        # Wait for auto-scan of initial sample
        try:
            page.wait_for_selector("#vfResultBox .card", timeout=25000)
            time.sleep(2)
        except Exception as e:
            print(f"Warning: {e}")

        # Scroll to resultBox
        result_el = page.query_selector("#vfResultBox")
        if result_el:
            result_el.scroll_into_view_if_needed()
            time.sleep(1)

        out1 = ARTIFACT_DIR / "tgsherlock_visual_forensics_results_inspector.png"
        page.screenshot(path=str(out1), full_page=False)
        print(f"[+] Saved results inspector: {out1}")

        # Also capture full page view
        out2 = ARTIFACT_DIR / "tgsherlock_visual_forensics_fullpage.png"
        page.screenshot(path=str(out2), full_page=True)
        print(f"[+] Saved full page view: {out2}")

        browser.close()

if __name__ == "__main__":
    main()
