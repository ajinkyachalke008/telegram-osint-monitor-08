"""Activity Export Parser for Instagram Monitor & Authorized Meta Exports.

Extracts, validates, and normalizes activity logs into an explicit source-event model.
Protects against CSV formula injection and enforces timestamp standardization.
"""
import csv
import json
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional

# Formula injection prefixes to sanitize
INJECTION_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_cell_value(val: Any) -> str:
    """Strips formula injection characters and trims whitespace."""
    if val is None:
        return ""
    s = str(val).strip()
    # Strip leading quote used by Instagram Monitor to escape formula injection
    if s.startswith("'") and len(s) > 1 and s[1] in INJECTION_PREFIXES:
        s = s[1:]
    # Strip formula trigger characters if placed at the start
    while s and s[0] in INJECTION_PREFIXES:
        s = s[1:].strip()
    return s


def parse_timestamp_iso(ts_str: Any) -> Optional[str]:
    """Parses various timestamp strings into strict ISO-8601 UTC with 'Z' suffix."""
    if not ts_str:
        return None
    s = str(ts_str).strip()
    if s.startswith("'"):
        s = s[1:].strip()
    if not s:
        return None

    # Check Unix timestamp integer
    if s.isdigit():
        try:
            dt = datetime.fromtimestamp(int(s), tz=timezone.utc)
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        except Exception:
            pass

    formats = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%d-%m-%Y %H:%M:%S",
        "%d/%m/%Y %H:%M:%S",
    ]
    for fmt in formats:
        try:
            dt = datetime.strptime(s, fmt)
            return dt.replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            continue

    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return None


def categorize_event_type(event_type: str) -> str:
    """Classifies an Instagram Monitor event type into a high-level forensic category."""
    low = (event_type or "").lower()
    if any(k in low for k in ("count", "metric", "stat")):
        return "PROFILE_METRIC"
    if any(k in low for k in ("post", "reel", "media", "caption")):
        return "CONTENT_POST"
    if any(k in low for k in ("story", "highlight")):
        return "STORY_ITEM"
    if any(k in low for k in ("bio", "name", "profile picture", "visibility", "website")):
        return "PROFILE_UPDATE"
    if any(k in low for k in ("follower", "following", "churn", "unfollow")):
        return "NETWORK_RELATION"
    return "GENERAL_ACTIVITY"


def generate_event_id(account: str, timestamp_utc: str, event_type: str, old_v: str, new_v: str) -> str:
    """Generates a deterministic unique ID for an Instagram event."""
    raw = f"{account}:{timestamp_utc}:{event_type}:{old_v}:{new_v}".encode("utf-8")
    h = hashlib.sha256(raw).hexdigest()[:12]
    return f"IG-EV-{h.upper()}"


def parse_instagram_monitor_csv(
    content_or_path: Any,
    target_account: Optional[str] = None,
    source_filename: str = "activity.csv"
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Parses an Instagram Monitor CSV activity log.
    Expected Header: ['Date', 'Type', 'Old', 'New']
    """
    if isinstance(content_or_path, (str, Path)) and Path(str(content_or_path)).exists():
        text = Path(str(content_or_path)).read_text(encoding="utf-8", errors="replace")
        source_filename = Path(str(content_or_path)).name
    else:
        text = str(content_or_path)

    account_name = target_account or "unknown_account"
    # Auto-infer account name from filename if formatted as <basename>_<username>.csv
    if not target_account and "_" in source_filename and source_filename.endswith(".csv"):
        base = source_filename[:-4]
        inferred = base.split("_")[-1]
        if inferred and not inferred.isdigit():
            account_name = inferred

    lines = text.splitlines()
    if not lines:
        return [], {"error": "File is empty"}

    reader = csv.DictReader(lines)
    fieldnames = [f.strip() for f in (reader.fieldnames or [])]
    expected_fields = {"Date", "Type", "Old", "New"}

    if not expected_fields.issubset(set(fieldnames)):
        return [], {
            "error": f"Invalid CSV schema. Expected columns: {list(expected_fields)}, got: {fieldnames}"
        }

    records = []
    malformed_count = 0

    for idx, row in enumerate(reader, start=1):
        raw_date = row.get("Date", "")
        raw_type = row.get("Type", "")
        raw_old = row.get("Old", "")
        raw_new = row.get("New", "")

        ts_utc = parse_timestamp_iso(raw_date)
        clean_type = sanitize_cell_value(raw_type)
        clean_old = sanitize_cell_value(raw_old)
        clean_new = sanitize_cell_value(raw_new)

        if not ts_utc or not clean_type:
            malformed_count += 1
            continue

        category = categorize_event_type(clean_type)
        event_id = generate_event_id(account_name, ts_utc, clean_type, clean_old, clean_new)

        records.append({
            "event_id": event_id,
            "target_account": account_name,
            "event_type": clean_type,
            "category": category,
            "timestamp_utc": ts_utc,
            "old_value": clean_old,
            "new_value": clean_new,
            "raw_content": f"[{clean_type}] Old: {clean_old} | New: {clean_new}",
            "source_file": source_filename,
            "validation_status": "VALID",
        })

    summary = {
        "total_parsed": len(records),
        "malformed_skipped": malformed_count,
        "account": account_name,
        "format": "Instagram Monitor Activity CSV",
    }
    return records, summary


def parse_meta_export_json(
    content_or_path: Any,
    target_account: Optional[str] = None,
    source_filename: str = "export.json"
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Parses official Meta Instagram Data Download JSON files (e.g. posts_1.json).
    """
    if isinstance(content_or_path, (str, Path)) and Path(str(content_or_path)).exists():
        text = Path(str(content_or_path)).read_text(encoding="utf-8", errors="replace")
        source_filename = Path(str(content_or_path)).name
    else:
        text = str(content_or_path)

    try:
        data = json.loads(text)
    except Exception as e:
        return [], {"error": f"Invalid JSON syntax: {e}"}

    account_name = target_account or "authorized_account"
    records = []

    # Format A: list of post items
    items = data if isinstance(data, list) else data.get("items", data.get("posts", []))
    for it in items:
        if not isinstance(it, dict):
            continue
        ts_raw = it.get("creation_timestamp") or it.get("timestamp") or it.get("taken_at")
        ts_utc = parse_timestamp_iso(ts_raw) or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        raw_caption = it.get("title")
        if not raw_caption:
            c_val = it.get("caption")
            if isinstance(c_val, dict):
                raw_caption = c_val.get("text", "")
            elif c_val is not None:
                raw_caption = str(c_val)
            else:
                raw_caption = ""
        clean_cap = sanitize_cell_value(raw_caption)

        event_id = generate_event_id(account_name, ts_utc, "New Post", "", clean_cap)
        records.append({
            "event_id": event_id,
            "target_account": account_name,
            "event_type": "New Post",
            "category": "CONTENT_POST",
            "timestamp_utc": ts_utc,
            "old_value": "",
            "new_value": clean_cap,
            "raw_content": clean_cap,
            "source_file": source_filename,
            "validation_status": "VALID",
        })

    summary = {
        "total_parsed": len(records),
        "account": account_name,
        "format": "Meta Authorized JSON Export",
    }
    return records, summary
