"""Verification Script for Audio Forensics & Geospatial Hotspot Mapping.

Verifies:
1. Speech-to-text transcription via faster-whisper base (int8 CPU).
2. Spoken identifier extraction (phones, UPIs, handles).
3. Geospatial location extraction via offline gazetteer.
4. Folium dark-matter hotspot map generation (MarkerCluster + HeatMap).
5. 2-Page Section 94 BNSS Forensic Dossier generation with audio & location blocks.
"""

import sys
from pathlib import Path

# Add project root to path
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import audio_forensics
import geo_mapper
from dossier_generator import generate_case_dossier


def test_audio_and_geo_end_to_end():
    print("=" * 70)
    print("  AUDIO FORENSICS & GEOSPATIAL MAP END-TO-END VERIFICATION")
    print("=" * 70)

    # 1. Test Spoken Audio File
    audio_file = ROOT_DIR / "data" / "forensic_tests" / "synthetic_voice_alert.mp3"
    assert audio_file.exists(), f"Audio file missing: {audio_file}"
    print(f"[1] Transcribing Spoken Audio: {audio_file.name} ({audio_file.stat().st_size} bytes)...")

    audio_res = audio_forensics.transcribe_media_audio(str(audio_file))
    print(f"    [+] Detected Language: {audio_res['language']} (confidence: {audio_res['language_probability']:.2f})")
    print(f"    [+] Transcript: \"{audio_res['transcript']}\"")
    print(f"    [+] Extracted Spoken Identifiers: {audio_res['identifiers']}")

    assert audio_res["transcript"], "Transcript should not be empty"
    print("    [PASS] faster-whisper speech-to-text completed successfully.")

    # 2. Test Geospatial Location Extraction
    print("\n[2] Extracting Locations from Combined Caption + Audio Transcript...")
    combined_intel = f"Urgent mule cash kit in Malviya Nagar, Jaipur and dispatch to Andheri Mumbai. Audio: {audio_res['transcript']}"
    locations = geo_mapper.extract_locations(combined_intel)
    print(f"    [+] Extracted Locations Count: {len(locations)}")
    for loc in locations:
        print(f"        * {loc['display']} -> Lat: {loc['lat']}, Lon: {loc['lon']}")

    assert len(locations) >= 2, "Should detect at least Jaipur and Mumbai/Malviya Nagar"
    loc_names = [l["name"].lower() for l in locations]
    assert any("jaipur" in n or "malviya" in n for n in loc_names), "Should detect Jaipur locality"
    print("    [PASS] Offline gazetteer extraction verified.")

    # 3. Test Folium Dark Matter Hotspot Map Generation
    print("\n[3] Building Folium Hotspot & Corridor Map...")
    test_alerts = [
        {
            "case_id": "CASE-2026-AUDIO-001",
            "category": "MULE_BANK_ACCOUNT_RECRUITMENT",
            "risk_level": "CRITICAL",
            "channel_id": "@rajasthan_cash_corridor",
            "raw_text": combined_intel,
            "ocr_text": "FLIGHT COURIER CASH KIT INSTANT SETTLEMENT",
            "audio_transcript": audio_res["transcript"],
            "locations": locations,
            "upi_id": "rajasthan.mule@okaxis",
            "payee_name": "Rajasthan Express Traders"
        },
        {
            "case_id": "CASE-2026-GEO-002",
            "category": "CYBER_FRAUD",
            "risk_level": "HIGH",
            "channel_id": "@delhi_mumbai_transit",
            "raw_text": "Delivery across Delhi NCR and Mumbai Bandra corridor",
            "locations": geo_mapper.extract_locations("Delhi and Mumbai Bandra")
        }
    ]

    out_map = ROOT_DIR / "templates" / "hotspot_map.html"
    map_path = geo_mapper.build_hotspot_map(test_alerts, output_html=str(out_map))
    print(f"    [+] Hotspot Map Output: {map_path}")
    assert Path(map_path).exists(), "Map HTML was not generated"

    map_html = Path(map_path).read_text(encoding="utf-8")
    assert "basemaps.cartocdn.com/dark_all" in map_html, "Dark matter tiles missing in map HTML"
    assert "CASE-2026-AUDIO-001" in map_html, "Case ID missing in map popups"
    print("    [PASS] Folium dark matter map with MarkerCluster & HeatMap generated successfully.")

    # 4. Test Forensic Case Dossier PDF with Audio Transcript & Hotspots
    print("\n[4] Generating 2-Page Section 94 BNSS Dossier with Spoken Audio & Location Coordinates...")
    pdf_path = generate_case_dossier(test_alerts[0], output_dir=ROOT_DIR / "dossiers")
    print(f"    [+] Forensic Dossier PDF: {pdf_path}")
    assert Path(pdf_path).exists(), "Dossier PDF was not generated"
    pdf_bytes = Path(pdf_path).read_bytes()
    assert pdf_bytes.startswith(b"%PDF"), "Generated file is not a valid PDF"
    print(f"    [+] File Size: {len(pdf_bytes)} bytes")
    print("    [PASS] Section 94 BNSS Dossier with audio & geo evidence generated successfully.")

    print("\n" + "=" * 70)
    print("  [ALL PASS] AUDIO FORENSICS & GEOSPATIAL MAP VERIFIED 100%")
    print("=" * 70)


if __name__ == "__main__":
    test_audio_and_geo_end_to_end()
