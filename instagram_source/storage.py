"""Isolated SQLite Storage for Instagram OSINT Activity Records.

Maintains strict separation from operational Telegram and PS02 participant databases.
Persists imported batches, deduplicates by file SHA-256, and serves analytical views.
"""
import sqlite3
import threading
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime, timezone

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_DIR = PROJECT_ROOT / "data" / "instagram"
DB_PATH = DB_DIR / "instagram_intel.db"


class InstagramStorage:
    """Manages isolated local SQLite ledger for Instagram intelligence events."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path) if db_path else DB_PATH
        self._lock = threading.RLock()
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_db(self):
        with self._lock, self._get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS instagram_batches (
                    batch_id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    file_sha256 TEXT NOT NULL,
                    target_account TEXT NOT NULL,
                    imported_at_utc TEXT NOT NULL,
                    record_count INTEGER NOT NULL,
                    source_type TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS instagram_events (
                    event_id TEXT PRIMARY KEY,
                    batch_id TEXT NOT NULL,
                    target_account TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    category TEXT NOT NULL,
                    timestamp_utc TEXT NOT NULL,
                    old_value TEXT,
                    new_value TEXT,
                    raw_content TEXT,
                    validation_status TEXT NOT NULL,
                    FOREIGN KEY(batch_id) REFERENCES instagram_batches(batch_id)
                );

                CREATE INDEX IF NOT EXISTS idx_ig_events_account ON instagram_events(target_account);
                CREATE INDEX IF NOT EXISTS idx_ig_events_time ON instagram_events(timestamp_utc);
                CREATE INDEX IF NOT EXISTS idx_ig_events_cat ON instagram_events(category);
                CREATE INDEX IF NOT EXISTS idx_ig_batches_hash ON instagram_batches(file_sha256);
            """)
            conn.commit()

    def import_records(
        self,
        records: List[Dict[str, Any]],
        filename: str,
        file_sha256: str,
        target_account: str,
        source_type: str = "Instagram Monitor CSV"
    ) -> Tuple[int, bool, str]:
        """
        Imports parsed records into the isolated database.
        Idempotent: Re-importing identical file content is safely detected and skipped.
        """
        if not records:
            return 0, False, "No valid records provided for import."

        with self._lock, self._get_conn() as conn:
            # Check for existing identical batch
            existing = conn.execute(
                "SELECT batch_id, record_count FROM instagram_batches WHERE file_sha256 = ?",
                (file_sha256,)
            ).fetchone()

            if existing:
                return 0, True, f"Idempotency notice: File has already been imported in batch {existing['batch_id']} ({existing['record_count']} records)."

            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            batch_id = f"IG-BATCH-{file_sha256[:8].upper()}-{int(datetime.now().timestamp())}"

            # Insert batch record
            conn.execute(
                """
                INSERT INTO instagram_batches (batch_id, filename, file_sha256, target_account, imported_at_utc, record_count, source_type)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (batch_id, filename, file_sha256, target_account, now_iso, len(records), source_type)
            )

            # Insert event records (upsert / ignore duplicates)
            inserted = 0
            for r in records:
                try:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO instagram_events (
                            event_id, batch_id, target_account, event_type, category,
                            timestamp_utc, old_value, new_value, raw_content, validation_status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            r["event_id"],
                            batch_id,
                            r["target_account"],
                            r["event_type"],
                            r["category"],
                            r["timestamp_utc"],
                            r.get("old_value", ""),
                            r.get("new_value", ""),
                            r.get("raw_content", ""),
                            r.get("validation_status", "VALID"),
                        )
                    )
                    inserted += 1
                except Exception:
                    continue

            conn.commit()
            return inserted, False, f"Successfully imported {inserted} events into batch {batch_id}."

    def get_kpis(self) -> Dict[str, Any]:
        """Calculates executive KPI metrics across all imported Instagram records."""
        with self._lock, self._get_conn() as conn:
            tot_events = conn.execute("SELECT count(*) FROM instagram_events").fetchone()[0]
            tot_accounts = conn.execute("SELECT count(DISTINCT target_account) FROM instagram_events").fetchone()[0]
            tot_content = conn.execute("SELECT count(*) FROM instagram_events WHERE category IN ('CONTENT_POST', 'STORY_ITEM')").fetchone()[0]
            tot_network = conn.execute("SELECT count(*) FROM instagram_events WHERE category IN ('NETWORK_RELATION', 'PROFILE_METRIC')").fetchone()[0]
            tot_batches = conn.execute("SELECT count(*) FROM instagram_batches").fetchone()[0]

            return {
                "total_events": tot_events,
                "total_accounts": tot_accounts,
                "total_content_items": tot_content,
                "total_network_changes": tot_network,
                "total_import_batches": tot_batches,
            }

    def get_monitored_accounts(self) -> List[str]:
        """Returns list of distinct target accounts in the ledger."""
        with self._lock, self._get_conn() as conn:
            rows = conn.execute("SELECT DISTINCT target_account FROM instagram_events ORDER BY target_account ASC").fetchall()
            return [r[0] for r in rows]

    def get_timeline(self, target_account: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns chronological distribution of events grouped by date."""
        query = """
            SELECT substr(timestamp_utc, 1, 10) as event_date, category, count(*) as count
            FROM instagram_events
        """
        params = []
        if target_account and target_account != "All Accounts":
            query += " WHERE target_account = ?"
            params.append(target_account)
        query += " GROUP BY event_date, category ORDER BY event_date ASC"

        with self._lock, self._get_conn() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def get_category_distribution(self, target_account: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns category breakdown counts."""
        query = "SELECT category, count(*) as count FROM instagram_events"
        params = []
        if target_account and target_account != "All Accounts":
            query += " WHERE target_account = ?"
            params.append(target_account)
        query += " GROUP BY category ORDER BY count DESC"

        with self._lock, self._get_conn() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def get_events(
        self,
        target_account: Optional[str] = None,
        category: Optional[str] = None,
        limit: int = 200
    ) -> List[Dict[str, Any]]:
        """Retrieves individual events with optional filtering."""
        query = "SELECT * FROM instagram_events WHERE 1=1"
        params = []
        if target_account and target_account != "All Accounts":
            query += " AND target_account = ?"
            params.append(target_account)
        if category and category != "All Categories":
            query += " AND category = ?"
            params.append(category)
        query += " ORDER BY timestamp_utc DESC LIMIT ?"
        params.append(limit)

        with self._lock, self._get_conn() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def get_batches(self) -> List[Dict[str, Any]]:
        """Retrieves import history batches."""
        with self._lock, self._get_conn() as conn:
            rows = conn.execute("SELECT * FROM instagram_batches ORDER BY imported_at_utc DESC").fetchall()
            return [dict(r) for r in rows]
