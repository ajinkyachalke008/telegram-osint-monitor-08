import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

ARTIFACT_DIR = Path(r"C:\Users\AJINKYA CHALKE\.gemini\antigravity\brain\a0e40249-1e76-41dd-a590-e33417a90dd7")

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1440, "height": 900})
        page = await context.new_page()

        # 1. tgSherlock Audio Forensics Live Feed
        print("Navigating to tgSherlock Audio Forensics...")
        await page.goto("http://localhost:8765/#audio_forensics", wait_until="domcontentloaded")
        await page.wait_for_selector("#audioCardsContainer .card")
        await asyncio.sleep(1)
        
        shot1 = ARTIFACT_DIR / "tgsherlock_audio_forensics_live_feed.png"
        await page.screenshot(path=str(shot1), full_page=False)
        print(f"Captured: {shot1}")

        # 2. tgSherlock Audio Forensics Search: @tradewithakashgarg
        print("Filtering by @tradewithakashgarg...")
        await page.fill("#audioSearchInput", "tradewithakashgarg")
        await page.click("#audioSearchBtn")
        await asyncio.sleep(1)
        await page.wait_for_selector("#audioCardsContainer .card")
        await asyncio.sleep(1)
        
        shot2 = ARTIFACT_DIR / "tgsherlock_audio_forensics_channel_search.png"
        await page.screenshot(path=str(shot2), full_page=False)
        print(f"Captured: {shot2}")

        # 3. Streamlit Audio Forensics Page
        print("Navigating to Streamlit Audio Forensics...")
        await page.goto("http://localhost:8501/Audio_Forensics", wait_until="domcontentloaded")
        await asyncio.sleep(3)

        shot3 = ARTIFACT_DIR / "streamlit_audio_forensics_telegram_tab.png"
        await page.screenshot(path=str(shot3), full_page=False)
        print(f"Captured: {shot3}")

        await browser.close()
        print("All screenshots captured successfully.")

if __name__ == "__main__":
    asyncio.run(main())
