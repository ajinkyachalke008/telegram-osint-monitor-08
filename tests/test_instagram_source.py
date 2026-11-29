"""Unit and integration tests for Instagram Source integration.

Verifies:
- Submodule availability and license preservation
- CSV and JSON parser accuracy and formula injection defense
- Isolated SQLite database operations and batch idempotency
- Localhost-only service controller configuration
- Streamlit Page 11 rendering
"""
import sys
import hashlib
from pathlib import Path
import pytest

from instagram_source.parser import (
    parse_instagram_monitor_csv,
    parse_meta_export_json,
    sanitize_cell_value,
    parse_timestamp_iso,
    categorize_event_type,
)
from instagram_source.storage import InstagramStorage
from instagram_source.service_controller import (
    get_service_status,
    DEFAULT_HOST,
    DEFAULT_PORT,
    SUBMODULE_PATH,
    SCRIPT_PATH,
)


def test_submodule_and_license_preserved():
    """Verify submodule exists and contains original GPL-3.0 LICENSE."""
    assert SUBMODULE_PATH.exists(), "Submodule directory must exist"
    assert SCRIPT_PATH.exists(), "instagram_monitor.py must exist in submodule"
    license_file = SUBMODULE_PATH / "LICENSE"
    assert license_file.exists(), "Original LICENSE file must be preserved"
    content = license_file.read_text(encoding="utf-8")
    assert "GNU GENERAL PUBLIC LICENSE" in content, "Must preserve original GNU GPL license text"


def test_localhost_service_binding():
    """Verify service controller binds strictly to localhost."""
    assert DEFAULT_HOST == "127.0.0.1", "Service must bind strictly to 127.0.0.1 (localhost)"
    assert DEFAULT_PORT == 8000
    status = get_service_status()
    assert status["host"] == "127.0.0.1"
    assert "url" in status and "http://127.0.0.1:" in status["url"]


def test_csv_parser_valid_records():
    """Test parsing standard Instagram Monitor activity CSV."""
    csv_data = """Date,Type,Old,New
2026-11-20 10:15:22,New Post,,"Sim cards available"
2026-11-20 11:42:05,Bio Changed,"Old bio","New bio with phone"
2026-11-20 14:05:30,Followers Count,1420,1580
"""
    records, summary = parse_instagram_monitor_csv(csv_data, target_account="test_seller", source_filename="activity.csv")
    assert summary["total_parsed"] == 3
    assert len(records) == 3
    assert records[0]["event_type"] == "New Post"
    assert records[0]["category"] == "CONTENT_POST"
    assert records[1]["event_type"] == "Bio Changed"
    assert records[1]["category"] == "PROFILE_UPDATE"
    assert records[2]["event_type"] == "Followers Count"
    assert records[2]["category"] == "PROFILE_METRIC"
    assert records[0]["target_account"] == "test_seller"


def test_formula_injection_defense():
    """Verify formula injection characters (=, +, -, @) are sanitized."""
    assert sanitize_cell_value("=cmd|'/C calc'!A0") == "cmd|'/C calc'!A0"
    assert sanitize_cell_value("+12345") == "12345"
    assert sanitize_cell_value("-500") == "500"
    assert sanitize_cell_value("@fast_deals") == "fast_deals"
    assert sanitize_cell_value("Normal text") == "Normal text"


def test_malformed_csv_handling():
    """Verify malformed CSV with missing columns is safely rejected."""
    bad_csv = "RandomCol1,RandomCol2\nVal1,Val2"
    records, summary = parse_instagram_monitor_csv(bad_csv)
    assert len(records) == 0
    assert "error" in summary


def test_meta_json_export_parser():
    """Test parsing official Meta Instagram JSON export format."""
    json_data = """[
        {"title": "Exclusive offer on bulk SIM cards", "creation_timestamp": 1795175722},
        {"title": "Second post item", "creation_timestamp": 1795179999}
    ]"""
    records, summary = parse_meta_export_json(json_data, target_account="meta_account")
    assert summary["total_parsed"] == 2
    assert records[0]["category"] == "CONTENT_POST"
    assert "Exclusive offer" in records[0]["new_value"]


def test_isolated_storage_crud_and_idempotency(tmp_path):
    """Verify isolated database operations, deduplication, and KPI calculation."""
    db_file = tmp_path / "test_instagram.db"
    store = InstagramStorage(db_path=db_file)

    sample_records = [
        {
            "event_id": "IG-EV-001",
            "target_account": "seller_one",
            "event_type": "New Post",
            "category": "CONTENT_POST",
            "timestamp_utc": "2026-11-20T10:15:22Z",
            "old_value": "",
            "new_value": "New post caption",
            "raw_content": "New post caption",
            "validation_status": "VALID",
        },
        {
            "event_id": "IG-EV-002",
            "target_account": "seller_one",
            "event_type": "Followers Count",
            "category": "PROFILE_METRIC",
            "timestamp_utc": "2026-11-20T14:05:30Z",
            "old_value": "100",
            "new_value": "150",
            "raw_content": "Follower shift",
            "validation_status": "VALID",
        }
    ]

    file_sha = hashlib.sha256(b"dummy_content").hexdigest()
    inserted, is_dup, msg = store.import_records(
        records=sample_records,
        filename="test.csv",
        file_sha256=file_sha,
        target_account="seller_one",
    )
    assert inserted == 2
    assert not is_dup

    # Test idempotency (re-import identical hash)
    re_inserted, is_dup_2, msg_2 = store.import_records(
        records=sample_records,
        filename="test.csv",
        file_sha256=file_sha,
        target_account="seller_one",
    )
    assert re_inserted == 0
    assert is_dup_2
    assert "Idempotency notice" in msg_2

    # Verify KPIs
    kpis = store.get_kpis()
    assert kpis["total_events"] == 2
    assert kpis["total_accounts"] == 1
    assert kpis["total_content_items"] == 1
    assert kpis["total_network_changes"] == 1

    # Verify query methods
    events = store.get_events()
    assert len(events) == 2
    timeline = store.get_timeline()
    assert len(timeline) >= 1
    batches = store.get_batches()
    assert len(batches) == 1


def test_page_11_rendering():
    """Verify Page 11 compiles and initializes via Streamlit AppTest without exceptions."""
    from streamlit.testing.v1 import AppTest
    page_file = str(Path("dashboard/pages/11_📸_Instagram_Intelligence.py").resolve())
    at = AppTest.from_file(page_file, default_timeout=15.0)
    at.run()
    assert not at.exception, f"Page 11 raised exceptions: {[e.value for e in at.exception]}"
