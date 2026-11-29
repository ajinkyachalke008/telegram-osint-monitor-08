"""Standalone Instant Verification Script for 1-Click Forensic Case Dossier & Bank Freeze Notice Generator."""
import os
from pathlib import Path
from dossier_generator import generate_case_dossier, resolve_psp_entity

def test_generate_dossier_standalone():
    mock_alert = {
        "case_id": "CASE-2026-MULE-009",
        "alert_id": "ALT-88F931AC4D",
        "risk_level": "CRITICAL",
        "category": "MULE_BANK_ACCOUNT_RECRUITMENT",
        "platform": "Telegram",
        "channel_id": "@fast_kit_india",
        "timestamp_utc": "2026-11-29 04:15:00 UTC",
        "raw_text": (
            "Cash Kit Ready for immediate dispatch. Complete ATM card, NetBanking login, "
            "and pre-activated SIM. Advance payment Rs 5,000 via UPI QR. "
            "Contact admin @fast_kit_india or WhatsApp +91 9876543210."
        ),
        "ocr_text": (
            "CASH KIT READY - INSTANT SETTLEMENT "
            "Call / WhatsApp: +91 9876543210 | Telegram: @fast_kit_india "
            "Scan UPI QR below to transfer token advance (Rs 5,000) "
            "UPI ID: vikram.enterprises@okicici Payee Name: Vikram Enterprises"
        ),
        "media_path": "data/forensic_tests/synthetic_mule_flyer.png",
        "qr_codes": [
            {
                "payload": "upi://pay?pa=vikram.enterprises@okicici&pn=Vikram%20Enterprises&am=5000",
                "upi_details": {
                    "upi_id": "vikram.enterprises@okicici",
                    "payee_name": "Vikram Enterprises",
                    "amount": "5000"
                }
            }
        ],
        "identifiers": {
            "upi_ids": ["vikram.enterprises@okicici"],
            "phone_numbers": ["+91 9876543210"],
            "telegram_handles": ["@fast_kit_india"],
            "crypto_wallets": ["0x71C8364762029B8c857723910f54516E49E0A349"]
        },
        "sha256_hash": "a1b2c3d4e5f67890123456789abcdef0123456789abcdef0123456789abcdef0"
    }

    # Test PSP resolver
    psp = resolve_psp_entity("vikram.enterprises@okicici")
    print(f"[+] PSP Resolved for vikram.enterprises@okicici: {psp}")
    assert "ICICI Bank" in psp, f"Expected ICICI Bank in {psp}"

    # Generate 2-Page Dossier PDF
    output_pdf = generate_case_dossier(mock_alert, output_dir="dossiers")
    pdf_path = Path(output_pdf)

    print(f"\n[SUCCESS] Forensic Case Dossier PDF generated successfully!")
    print(f"[+] Output File Path: {pdf_path.resolve()}")
    print(f"[+] File Size: {pdf_path.stat().st_size} bytes")

    assert pdf_path.exists(), "PDF file was not created"
    assert pdf_path.stat().st_size > 1000, "PDF file is unexpectedly small"

    # Verify exactly 2 pages generated
    raw_pdf = pdf_path.read_bytes()
    import re
    counts = re.findall(rb'/Count\s+(\d+)', raw_pdf)
    if counts:
        page_count = int(counts[0])
        print(f"[+] Total Verified Pages in PDF Structure: {page_count}")
        assert page_count == 2, f"Expected exactly 2 pages, got {page_count}"

    return str(pdf_path.resolve())

if __name__ == "__main__":
    test_generate_dossier_standalone()
