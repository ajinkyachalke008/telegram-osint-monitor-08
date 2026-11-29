"""Unit and Integration Tests for Visual Payment & Image Forensics.

Tests:
1. UPI URI parser correctness and parameter extraction.
2. Hardened image analysis (QR decoding + EasyOCR + regex extraction).
3. Media ingestion pipeline (DataImporter.process_record) with risk escalation and tagging.
4. Cryptographic chain-of-custody evidence sealing covering visual evidence.
5. Entity link graph node & edge generation from visual forensics findings.
"""
import os
import sys
import json
import pytest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import qrcode
from PIL import Image, ImageDraw, ImageFont

from visual_forensics import parse_upi_uri, analyze_image
from addons.importer import DataImporter
from addons.evidence import verify_evidence_record
from link_analyzer import build_entity_graph


@pytest.fixture(scope="module")
def sample_flyer_image(tmp_path_factory):
    """Generate a realistic test flyer image containing a UPI QR code and text."""
    temp_dir = tmp_path_factory.mktemp("forensic_images")
    img_path = temp_dir / "mule_advert_flyer.png"

    # 1. QR code
    qr = qrcode.QRCode(box_size=7, border=2)
    qr.add_data("upi://pay?pa=muleacc99@okicici&pn=Vikram%20Enterprises")
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")

    # 2. Flyer canvas
    flyer = Image.new("RGB", (900, 600), color=(255, 255, 255))
    draw = ImageDraw.Draw(flyer)

    try:
        font_large = ImageFont.truetype("arial.ttf", 26)
        font_sub = ImageFont.truetype("arial.ttf", 20)
    except Exception:
        font_large = ImageFont.load_default()
        font_sub = ImageFont.load_default()

    draw.text((40, 40), "Cash Kit Ready Call +91 9876543210 TG: @fast_kit_india", fill=(0, 0, 0), font=font_large)
    draw.text((40, 85), "Scan Below For Instant Payment Verification", fill=(40, 40, 40), font=font_sub)
    flyer.paste(qr_img, (40, 140))

    flyer.save(str(img_path))
    return str(img_path)


def test_parse_upi_uri_valid():
    """Verify UPI payment URI parsing extracts pa and pn correctly."""
    uri = "upi://pay?pa=muleacc99@okicici&pn=Vikram%20Enterprises&am=5000&cu=INR"
    details = parse_upi_uri(uri)
    assert details["upi_id"] == "muleacc99@okicici"
    assert details["payee_name"] == "Vikram Enterprises"
    assert details["amount"] == "5000"
    assert details["currency"] == "INR"


def test_parse_upi_uri_invalid():
    """Verify invalid or non-UPI strings return empty dict."""
    assert parse_upi_uri("https://example.com") == {}
    assert parse_upi_uri("") == {}
    assert parse_upi_uri("not_a_uri") == {}


def test_analyze_image_synthetic_flyer(sample_flyer_image):
    """Verify analyze_image extracts QR codes, OCR text, and regex identifiers."""
    res = analyze_image(sample_flyer_image)
    assert res["image_path"] == sample_flyer_image
    assert len(res["qr_codes"]) >= 1

    primary_qr = res["qr_codes"][0]
    assert "upi://pay?pa=muleacc99@okicici" in primary_qr["payload"]
    assert primary_qr["upi_details"]["upi_id"] == "muleacc99@okicici"
    assert primary_qr["upi_details"]["payee_name"] == "Vikram Enterprises"

    identifiers = res["identifiers"]
    assert "muleacc99@okicici" in identifiers["upi_ids"]
    assert any("9876543210" in p for p in identifiers["phone_numbers"])
    assert any("fast_kit_india" in h for h in identifiers["telegram_handles"])


def test_importer_media_risk_escalation_and_evidence(sample_flyer_image):
    """Verify DataImporter escalates risk to CRITICAL, tags evasion, and seals visual evidence."""
    importer = DataImporter()
    raw_record = {
        "platform": "Instagram",
        "source": "suspicious_seller_hub",
        "post_id": 99901,
        "timestamp": "2026-11-28T12:00:00Z",
        "text": "Special deals available today.",  # Caption lacks phone/UPI to simulate visual evasion
        "image_path": sample_flyer_image,
    }

    result = importer.process_record(raw_record)

    # 1. Risk escalation to CRITICAL
    assert result["risk_level"] == "CRITICAL"
    assert result["is_actionable"] is True

    # 2. Tags applied
    assert "HIDDEN_VISUAL_PAYMENT" in result["tags"]
    assert "OCR_EVASION_DETECTED" in result["tags"]

    # 3. Identifiers merged
    flat_values = [e["value"] for e in result["extracted"]["all_flat"]]
    assert "muleacc99@okicici" in flat_values
    assert any("9876543210" in str(v) for v in flat_values)

    # 4. Cryptographic integrity of visual evidence
    evidence = result["evidence"]
    assert "visual_evidence" in evidence["core"]
    assert evidence["core"]["visual_evidence"]["qr_payload"] == "upi://pay?pa=muleacc99@okicici&pn=Vikram%20Enterprises"
    assert evidence["core"]["visual_evidence"]["payee_name"] == "Vikram Enterprises"

    is_valid, msg = verify_evidence_record(evidence)
    assert is_valid is True, f"Evidence verification failed: {msg}"


def test_entity_graph_visual_forensics_nodes(sample_flyer_image):
    """Verify build_entity_graph adds QR and OCR visual nodes and edges."""
    importer = DataImporter()
    raw_record = {
        "platform": "Instagram",
        "source": "mule_nexus_channel",
        "post_id": 1002,
        "timestamp": "2026-11-28T14:00:00Z",
        "text": "Contact for bulk verified accounts.",
        "image_path": sample_flyer_image,
    }
    processed = importer.process_record(raw_record)

    G = build_entity_graph([processed])

    # Check UPI QR node
    qr_node_id = "id_muleacc99@okicici"
    assert G.has_node(qr_node_id), f"Graph missing QR node: {qr_node_id}"
    assert G.nodes[qr_node_id]["node_type"] == "UPI (QR)"
    assert "muleacc99@okicici" in G.nodes[qr_node_id]["value"]

    # Check edge relation
    post_node_id = "post_mule_nexus_channel_1002"
    assert G.has_edge(post_node_id, qr_node_id)
    edge_data = G.get_edge_data(post_node_id, qr_node_id)
    assert edge_data["relation"] in ("decodes_qr_payment", "identifies")
