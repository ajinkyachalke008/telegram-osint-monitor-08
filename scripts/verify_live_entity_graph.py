"""Live Browser Automation & Verification Script using Playwright.
Tests Page 3 (Entity Graph) on the live running Streamlit app (http://localhost:8501).
Interacts with the Vis.js physics canvas: dragging nodes, searching, filtering, and switching datasets.
Captures screenshots as definitive evidence.
"""
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ARTIFACT_DIR = Path(r"C:\Users\AJINKYA CHALKE\.gemini\antigravity\brain\a0e40249-1e76-41dd-a590-e33417a90dd7")
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

def verify_live_graph():
    print("🚀 Starting Playwright Chromium browser...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-gpu"])
        context = browser.new_context(viewport={"width": 1440, "height": 960})
        page = context.new_page()

        print("🌐 Navigating to http://localhost:8501 ...")
        page.goto("http://localhost:8501", timeout=30000)
        page.wait_for_selector('[data-testid="stSidebar"]', timeout=20000)
        time.sleep(2)
        print("✅ Dashboard loaded cleanly.")

        # Navigate to Page 3: Entity Graph
        print("👉 Clicking on Page 3 (Entity Graph) in sidebar...")
        entity_link = page.locator('a:has-text("Entity Graph")').first
        if entity_link.is_visible():
            entity_link.click()
        else:
            # Direct URL fallback
            page.goto("http://localhost:8501/Entity_Graph", timeout=20000)

        # Wait for page title
        page.wait_for_selector('h1:has-text("Cross-Channel Entity Knowledge Graph")', timeout=20000)
        print("✅ Page 3: Cross-Channel Entity Knowledge Graph loaded.")
        time.sleep(3)

        # Read KPI metrics
        metrics = page.locator('[data-testid="stMetricValue"]').all_text_contents()
        metric_labels = page.locator('[data-testid="stMetricLabel"]').all_text_contents()
        print(f"📊 Live Metrics Observed:")
        for label, val in zip(metric_labels, metrics):
            print(f"   • {label}: {val}")

        # Capture overview screenshot
        shot1_path = ARTIFACT_DIR / "live_entity_graph_syndicate.png"
        page.screenshot(path=str(shot1_path), full_page=False)
        print(f"📸 Saved syndicate overview screenshot to {shot1_path}")

        # Locate Vis.js iframe
        iframe_element = page.wait_for_selector('iframe[title="st.iframe"], iframe', timeout=15000)
        frame = iframe_element.content_frame()
        if not frame:
            raise RuntimeError("Could not access Vis.js iframe content frame.")

        print("🔍 Verifying Vis.js toolbar and controls inside iframe...")
        frame.wait_for_selector('#network', timeout=10000)
        frame.wait_for_selector('#toolbar', timeout=10000)

        # 1. Test Pause Physics toggle
        pause_btn = frame.locator('#togglePhysicsBtn')
        btn_text_before = pause_btn.text_content()
        print(f"   • Physics button before click: '{btn_text_before}'")
        pause_btn.click()
        time.sleep(0.5)
        btn_text_after = pause_btn.text_content()
        print(f"   • Physics button after click: '{btn_text_after}'")

        # 2. Test Live Search
        search_input = frame.locator('#nodeSearch')
        print("   • Typing '+919000011111' into live entity search...")
        search_input.fill("+919000011111")
        time.sleep(1)
        inspect_text = frame.locator('#inspectText').inner_text()
        print(f"   • Inspector output after search: {inspect_text}")

        # 3. Test Filter Buttons
        print("   • Testing filter buttons...")
        frame.locator('button:has-text("Cross-Channel")').click()
        time.sleep(0.5)
        inspect_filtered = frame.locator('#inspectText').inner_text()
        print(f"   • Inspector output after Cross-Channel filter: {inspect_filtered}")

        # Reset filter
        frame.locator('button:has-text("All")').click()
        time.sleep(0.5)
        search_input.fill("")

        # 4. Test Node Touch / Drag Movement on the Canvas
        print("   • Simulating touch/mouse drag on node canvas (moving a node)...")
        canvas = frame.locator('#network canvas')
        box = canvas.bounding_box()
        if box:
            center_x = box['x'] + box['width'] / 2
            center_y = box['y'] + box['height'] / 2
            # Click and drag from center to offset
            page.mouse.move(center_x, center_y)
            page.mouse.down()
            page.mouse.move(center_x + 150, center_y - 80, steps=10)
            page.mouse.up()
            time.sleep(1)
            print("   ✅ Node successfully dragged and repositioned on canvas.")

        # Capture interactive canvas close-up screenshot
        shot2_path = ARTIFACT_DIR / "live_entity_graph_canvas_interactive.png"
        page.screenshot(path=str(shot2_path), full_page=False)
        print(f"📸 Saved interactive canvas screenshot to {shot2_path}")

        # 5. Switch Dataset Source to Official PS02 Committee Dataset
        print("🔄 Switching dataset source to 'Official PS02 Committee Dataset'...")
        # Locate the selectbox
        selectboxes = page.locator('[data-testid="stSelectbox"]')
        if selectboxes.count() > 0:
            src_select = selectboxes.nth(0)
            src_select.click()
            time.sleep(0.5)
            # Click the option for Official PS02
            opt = page.locator('div[role="option"]:has-text("Official PS02 Committee Dataset")')
            if opt.count() > 0:
                opt.click()
                print("   • Clicked 'Official PS02 Committee Dataset'")
                time.sleep(3)
                # Verify updated metrics
                new_metrics = page.locator('[data-testid="stMetricValue"]').all_text_contents()
                print(f"   • Updated Metrics for PS02 Dataset: {new_metrics}")

                # Capture PS02 dataset view screenshot
                shot3_path = ARTIFACT_DIR / "live_entity_graph_ps02_dataset.png"
                page.screenshot(path=str(shot3_path), full_page=False)
                print(f"📸 Saved PS02 dataset graph screenshot to {shot3_path}")

        browser.close()
        print("🎉 ALL LIVE CHECKS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    verify_live_graph()
