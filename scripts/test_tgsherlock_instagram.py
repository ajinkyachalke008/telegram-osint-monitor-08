from playwright.sync_api import sync_playwright
import time
import sys

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 960})
    page.goto("http://127.0.0.1:8765/#/dashboard", timeout=20000)
    page.wait_for_selector(".brand", timeout=10000)
    time.sleep(1)

    print("Title:", page.title())
    nav_btn = page.locator('.nav-btn:has-text("Instagram Intelligence")').first
    print("Nav button count:", nav_btn.count())

    if nav_btn.count() > 0:
        nav_btn.click()
        time.sleep(3)
        shot_path = r"C:\Users\AJINKYA CHALKE\.gemini\antigravity\brain\a0e40249-1e76-41dd-a590-e33417a90dd7\tgsherlock_instagram_view.png"
        page.screenshot(path=shot_path)
        print("Successfully saved screenshot to:", shot_path)
    else:
        print("Instagram button not found!")

    browser.close()
