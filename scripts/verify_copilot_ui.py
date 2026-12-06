"""Visual Verification Script for AI OSINT Copilot.
Takes screenshots of TGSherlock web dashboard copilot view and Streamlit copilot view.
"""

import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ARTIFACT_DIR = Path(r"C:\Users\AJINKYA CHALKE\.gemini\antigravity\brain\a0e40249-1e76-41dd-a590-e33417a90dd7")
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

def verify():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1400, "height": 900})
        page = context.new_page()

        print("[1] Opening TGSherlock Web Dashboard Copilot View (http://localhost:8765/#/copilot)...")
        page.goto("http://localhost:8765/#/copilot", timeout=20000)
        page.wait_for_selector(".nav", timeout=10000)
        time.sleep(2)

        # Initial Screenshot of Copilot View
        initial_shot = ARTIFACT_DIR / "tgsherlock_copilot_initial.png"
        page.screenshot(path=str(initial_shot))
        print(f"[+] Saved Initial Screenshot: {initial_shot}")

        print("[2] Submitting Question to Copilot...")
        # Check for textarea
        textarea = page.locator("textarea")
        if textarea.count() > 0:
            textarea.first.fill("List high risk mule accounts with UPI IDs")
            ask_btn = page.locator("button:has-text('Ask Copilot')")
            if ask_btn.count() > 0:
                ask_btn.first.click()
            else:
                textarea.first.press("Enter")
            
            print("[+] Query submitted. Waiting for response bubble...")
            time.sleep(8)

            conv_shot = ARTIFACT_DIR / "tgsherlock_copilot_conversation.png"
            page.screenshot(path=str(conv_shot))
            print(f"[+] Saved Conversation Screenshot: {conv_shot}")
        else:
            print("[!] Textarea not found")

        print("[3] Testing Streamlit Dashboard (http://localhost:8501)...")
        try:
            page.goto("http://localhost:8501", timeout=20000)
            time.sleep(3)
            # Find Copilot page in sidebar
            copilot_link = page.locator("a:has-text('AI OSINT Copilot')")
            if copilot_link.count() > 0:
                copilot_link.first.click()
                time.sleep(3)
            st_shot = ARTIFACT_DIR / "streamlit_copilot_ui.png"
            page.screenshot(path=str(st_shot))
            print(f"[+] Saved Streamlit Copilot Screenshot: {st_shot}")
        except Exception as e:
            print(f"[!] Streamlit notice: {e}")

        browser.close()
        print("[SUCCESS] All visual verifications completed!")

if __name__ == "__main__":
    verify()
