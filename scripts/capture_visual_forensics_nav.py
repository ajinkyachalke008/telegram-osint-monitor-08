"""Capture Visual Payment & Image Forensics in TGSherlock Overview Navigation."""
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ARTIFACT_DIR = Path(r"C:\Users\AJINKYA CHALKE\.gemini\antigravity\brain\a0e40249-1e76-41dd-a590-e33417a90dd7")
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        print("[1] Loading http://localhost:8765/#/dashboard ...")
        page.goto("http://localhost:8765/#/dashboard", wait_until="networkidle")
        time.sleep(2)

        out1 = ARTIFACT_DIR / "tgsherlock_overview_with_visual_forensics.png"
        page.screenshot(path=str(out1))
        print(f"[+] Saved dashboard overview: {out1}")

        print("[2] Clicking Visual Payment & Image Forensics in sidebar ...")
        # Click the nav button with text 'Visual Payment & Image Forensics'
        page.click("button:has-text('Visual Payment & Image Forensics')")
        time.sleep(2)

        out2 = ARTIFACT_DIR / "tgsherlock_visual_forensics_workbench.png"
        page.screenshot(path=str(out2))
        print(f"[+] Saved visual forensics workbench: {out2}")

        print("[3] Running interactive forensics scan ...")
        # Click the Run Deep Forensics Analysis button
        page.click("button:has-text('Run Deep Forensics Analysis')")
        
        # Wait up to 25 seconds for results to appear
        page.wait_for_selector("#vfResultBox .chip", timeout=25000)
        time.sleep(2)

        out3 = ARTIFACT_DIR / "tgsherlock_visual_forensics_scanned.png"
        page.screenshot(path=str(out3))
        print(f"[+] Saved visual forensics scanned results: {out3}")

        browser.close()

if __name__ == "__main__":
    main()
