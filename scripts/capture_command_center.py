import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={'width': 1600, 'height': 1050})
        
        # 1. Capture Command Center Overview
        await page.goto('http://127.0.0.1:8765/command-center', wait_until='networkidle')
        await page.wait_for_timeout(2500)
        await page.screenshot(path='C:/Users/AJINKYA CHALKE/.gemini/antigravity/brain/a0e40249-1e76-41dd-a590-e33417a90dd7/command_center_overview.png')
        print('Captured command_center_overview.png')

        # 2. Scroll to Hotspot Map & Feed
        await page.evaluate('window.scrollTo(0, 600)')
        await page.wait_for_timeout(1500)
        await page.screenshot(path='C:/Users/AJINKYA CHALKE/.gemini/antigravity/brain/a0e40249-1e76-41dd-a590-e33417a90dd7/command_center_feed_and_map.png')
        print('Captured command_center_feed_and_map.png')

        # 3. Capture tgSherlock Overview with Command Center Nav
        await page.goto('http://127.0.0.1:8765/', wait_until='networkidle')
        await page.wait_for_timeout(2000)
        await page.screenshot(path='C:/Users/AJINKYA CHALKE/.gemini/antigravity/brain/a0e40249-1e76-41dd-a590-e33417a90dd7/tgsherlock_command_center_nav.png')
        print('Captured tgsherlock_command_center_nav.png')

        # 4. In tgSherlock, click the Command Center nav item in the sidebar
        try:
            links = await page.query_selector_all('nav a, nav button, aside a, aside button')
            for l in links:
                txt = await l.text_content()
                if 'Command Center' in txt:
                    await l.click()
                    await page.wait_for_timeout(2500)
                    await page.screenshot(path='C:/Users/AJINKYA CHALKE/.gemini/antigravity/brain/a0e40249-1e76-41dd-a590-e33417a90dd7/tgsherlock_embedded_command_center.png')
                    print('Captured tgsherlock_embedded_command_center.png')
                    break
        except Exception as e:
            print('Nav click error:', e)

        await browser.close()

if __name__ == '__main__':
    asyncio.run(main())
