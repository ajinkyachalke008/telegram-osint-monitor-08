"""Capture Live Screenshots of OSINT Monitor 08 Dashboards."""
import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ARTIFACT_DIR = Path(r"C:\Users\AJINKYA CHALKE\.gemini\antigravity\brain\a0e40249-1e76-41dd-a590-e33417a90dd7")
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

def capture_dashboards():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        # 1. Main OSINT Monitor 08 Home
        print("Navigating to http://localhost:8501 ...")
        try:
            page.goto("http://localhost:8501", timeout=15000, wait_until="networkidle")
            time.sleep(3)
            out1 = ARTIFACT_DIR / "main_osint_monitor_08_home.png"
            page.screenshot(path=str(out1), full_page=False)
            print(f"[+] Saved: {out1}")
        except Exception as e:
            print(f"[-] Failed http://localhost:8501: {e}")

        # 2. Live Alerts with Visual Forensics
        print("Navigating to http://localhost:8501/Live_Alerts ...")
        try:
            page.goto("http://localhost:8501/Live_Alerts", timeout=15000, wait_until="networkidle")
            time.sleep(3)
            out2 = ARTIFACT_DIR / "main_osint_monitor_08_live_alerts.png"
            page.screenshot(path=str(out2), full_page=False)
            print(f"[+] Saved: {out2}")
        except Exception as e:
            print(f"[-] Failed http://localhost:8501/Live_Alerts: {e}")

        # 3. TGSherlock Live Telegram Dashboard
        print("Navigating to http://localhost:8765 ...")
        try:
            page.goto("http://localhost:8765", timeout=15000, wait_until="networkidle")
            time.sleep(3)
            out3 = ARTIFACT_DIR / "tgsherlock_live_telegram_view.png"
            page.screenshot(path=str(out3), full_page=False)
            print(f"[+] Saved: {out3}")
        except Exception as e:
            print(f"[-] Failed http://localhost:8765: {e}")

        browser.close()
        print("[SUCCESS] All screenshots captured!")

if __name__ == "__main__":
    capture_dashboards()
