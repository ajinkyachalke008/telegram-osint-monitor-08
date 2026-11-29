"""Standalone Verification Script for Visual Payment & Image Forensics.

Synthesizes a test flyer containing:
- A UPI payment QR code (`upi://pay?pa=muleacc99@okicici&pn=Vikram%20Enterprises`)
- Text overlay: `"Cash Kit Ready Call +91 9876543210 TG: @fast_kit_india"`

Executes `analyze_image()` and asserts extraction of:
1. UPI ID: muleacc99@okicici
2. Payee Name: Vikram Enterprises
3. Indian Phone Number: +91 9876543210 (or 9876543210)
4. Telegram Handle: fast_kit_india
"""
import os
import json
from pathlib import Path
import qrcode
from PIL import Image, ImageDraw, ImageFont

from visual_forensics import analyze_image, parse_upi_uri


def test_visual_forensics_synthetic_flyer(tmp_path=None):
    if tmp_path is None:
        output_dir = Path("data/forensic_tests")
        output_dir.mkdir(parents=True, exist_ok=True)
        img_path = output_dir / "synthetic_mule_flyer.png"
    else:
        img_path = Path(tmp_path) / "synthetic_mule_flyer.png"

    # 1. Generate QR code
    qr = qrcode.QRCode(box_size=7, border=2)
    qr_payload = "upi://pay?pa=muleacc99@okicici&pn=Vikram%20Enterprises"
    qr.add_data(qr_payload)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")

    # 2. Generate composite flyer with sharp text
    flyer_w, flyer_h = 900, 600
    flyer = Image.new("RGB", (flyer_w, flyer_h), color=(255, 255, 255))
    draw = ImageDraw.Draw(flyer)

    try:
        font_large = ImageFont.truetype("arial.ttf", 26)
        font_sub = ImageFont.truetype("arial.ttf", 20)
    except Exception:
        font_large = ImageFont.load_default()
        font_sub = ImageFont.load_default()

    # Draw header & contact text
    draw.text((40, 40), "Cash Kit Ready Call +91 9876543210 TG: @fast_kit_india", fill=(0, 0, 0), font=font_large)
    draw.text((40, 85), "Scan Below For Instant Payment Verification", fill=(40, 40, 40), font=font_sub)

    # Paste QR code onto flyer
    flyer.paste(qr_img, (40, 140))

    flyer.save(str(img_path))
    print(f"[+] Saved synthetic flyer to: {img_path}")

    # 3. Run Visual Forensics Analysis
    result = analyze_image(str(img_path))
    print("\n--- VISUAL FORENSICS ANALYSIS OUTPUT ---")
    print(json.dumps(result, indent=2))
    print("----------------------------------------\n")

    # 4. Assertions
    qr_codes = result.get("qr_codes", [])
    assert len(qr_codes) >= 1, "Expected at least 1 decoded QR code"
    primary_qr = qr_codes[0]
    assert primary_qr["payload"] == qr_payload, f"Expected {qr_payload}, got {primary_qr['payload']}"

    upi_details = primary_qr.get("upi_details", {})
    assert upi_details.get("upi_id") == "muleacc99@okicici", f"Expected muleacc99@okicici, got {upi_details.get('upi_id')}"
    assert upi_details.get("payee_name") == "Vikram Enterprises", f"Expected Vikram Enterprises, got {upi_details.get('payee_name')}"

    identifiers = result.get("identifiers", {})
    assert "muleacc99@okicici" in identifiers.get("upi_ids", []), f"UPI ID missing in identifiers: {identifiers}"

    # Verify phone number extracted
    phones = identifiers.get("phone_numbers", [])
    assert any("9876543210" in p for p in phones), f"Phone 9876543210 missing in: {phones}"

    # Verify telegram handle extracted
    handles = identifiers.get("telegram_handles", [])
    assert any("fast_kit_india" in h.lower() for h in handles), f"Handle fast_kit_india missing in: {handles}"

    print("[SUCCESS] All assertions passed! Visual Forensics verified.")
    return result


if __name__ == "__main__":
    test_visual_forensics_synthetic_flyer()
