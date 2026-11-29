"""Background Continuous Ingestion Worker Process.

Coordinates ingestion from:
1. Live TGSherlock SQLite database (when Telegram account is active)
2. TGQ Preview Watchlist Poller (for public broadcast channels)
Runs text normalization, identifier extraction, threat scoring,
evidence hash-chaining, and alert generation.
"""
import logging
import sys
import time
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.db import Database
from core.models import PostRecord, IdentifierRecord, AlertRecord, now_utc_iso
from core.normalizer import normalize_text
from ingestion.adapters import TGSherlockAdapter, TGQPreviewAdapter
from addons.extractors import extract_all_entities
from addons.scorer import RuleScorer
from addons.evidence import build_chained_evidence_block
from discovery.finder import WATCHLIST_FILE

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("ingestion.worker")


class IngestionWorker:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or Database()
        self.tg_adapter = TGSherlockAdapter()
        self.tgq_adapter = TGQPreviewAdapter()
        self.scorer = RuleScorer()

    def process_and_persist_post(self, post: PostRecord) -> bool:
        """Run normalization, visual forensics, extraction, scoring, hash-chaining, and persistence."""
        post.normalized_text = normalize_text(post.raw_text)

        # Baseline text extraction
        extracted = extract_all_entities(post.normalized_text, channel_handle=post.channel_id)
        caption_upis = set(u.lower() for u in extracted.get("upis", []))
        caption_phones = set(extracted.get("phones", []))
        caption_handles = set(
            h.lower().lstrip('@') for h in (extracted.get("usernames", []) + extracted.get("tme_links", []))
        )

        # Visual Payment & Image Forensics (QR + OCR)
        visual_data = None
        has_hidden_qr = False
        has_ocr_evasion = False
        tags: List[str] = []

        if post.media_path and Path(str(post.media_path)).exists():
            try:
                from visual_forensics import analyze_image
                visual_data = analyze_image(str(post.media_path))
                qr_codes = visual_data.get("qr_codes", [])
                ocr_text = visual_data.get("ocr_text", "")
                vis_ids = visual_data.get("identifiers", {})

                for qr in qr_codes:
                    if "upi://" in qr.get("payload", "").lower():
                        has_hidden_qr = True
                        break

                vis_upis = set(u.lower() for u in vis_ids.get("upi_ids", []))
                vis_phones = set(vis_ids.get("phone_numbers", []))
                vis_handles = set(h.lower().lstrip('@') for h in vis_ids.get("telegram_handles", []))

                new_upis = vis_upis - caption_upis
                new_phones = vis_phones - caption_phones
                new_handles = vis_handles - caption_handles

                if has_hidden_qr or new_upis:
                    tags.append("HIDDEN_VISUAL_PAYMENT")

                if new_phones or new_handles or (new_upis and not has_hidden_qr):
                    has_ocr_evasion = True
                    tags.append("OCR_EVASION_DETECTED")
                elif ocr_text and (new_phones or new_handles):
                    has_ocr_evasion = True
                    tags.append("OCR_EVASION_DETECTED")

                if ocr_text:
                    post.normalized_text = f"{post.normalized_text} [OCR]: {ocr_text}".strip()

                for u in vis_ids.get("upi_ids", []):
                    if u not in extracted["upis"]:
                        extracted["upis"].append(u)
                        extracted["all_flat"].append({
                            "value": u,
                            "type": "UPI (QR)" if has_hidden_qr else "UPI (OCR)",
                            "source": post.channel_id
                        })
                for p in vis_ids.get("phone_numbers", []):
                    if p not in extracted["phones"]:
                        extracted["phones"].append(p)
                        extracted["all_flat"].append({
                            "value": p,
                            "type": "Phone (OCR)",
                            "source": post.channel_id
                        })
                for h in vis_ids.get("telegram_handles", []):
                    if h not in extracted["usernames"]:
                        extracted["usernames"].append(h)
                        extracted["all_flat"].append({
                            "value": f"@{h}" if not h.startswith("@") else h,
                            "type": "Username (OCR)",
                            "source": post.channel_id
                        })
            except Exception as e:
                log.warning("Visual Forensics failed for %s: %s", post.media_path, e)

        # Audio Forensics for video/audio reels and voice notes
        audio_data = None
        has_audio_evasion = False
        audio_transcript = ""
        audio_language = "none"

        if post.media_path and Path(str(post.media_path)).exists():
            med_suffix = Path(str(post.media_path)).suffix.lower()
            if med_suffix in {".mp4", ".mov", ".ogg", ".mp3", ".wav", ".m4a"}:
                try:
                    from audio_forensics import transcribe_media_audio
                    audio_data = transcribe_media_audio(str(post.media_path))
                    audio_transcript = audio_data.get("transcript", "")
                    audio_language = audio_data.get("language", "none")
                    aud_ids = audio_data.get("identifiers", {})

                    aud_upis = set(u.lower() for u in aud_ids.get("upi_ids", []))
                    aud_phones = set(aud_ids.get("phone_numbers", []))
                    aud_handles = set(h.lower().lstrip('@') for h in aud_ids.get("telegram_handles", []))

                    new_aud_upis = aud_upis - caption_upis
                    new_aud_phones = aud_phones - caption_phones
                    new_aud_handles = aud_handles - caption_handles

                    if new_aud_upis or new_aud_phones or new_aud_handles:
                        has_audio_evasion = True
                        tags.append("SPOKEN_AUDIO_EVASION")

                    if audio_transcript:
                        post.normalized_text = f"{post.normalized_text} [Audio]: {audio_transcript}".strip()

                    for u in aud_ids.get("upi_ids", []):
                        if u not in extracted["upis"]:
                            extracted["upis"].append(u)
                            extracted["all_flat"].append({
                                "value": u,
                                "type": "UPI (Spoken Audio)",
                                "source": post.channel_id
                            })
                    for p in aud_ids.get("phone_numbers", []):
                        if p not in extracted["phones"]:
                            extracted["phones"].append(p)
                            extracted["all_flat"].append({
                                "value": p,
                                "type": "Phone (Spoken Audio)",
                                "source": post.channel_id
                            })
                    for h in aud_ids.get("telegram_handles", []):
                        if h not in extracted["usernames"]:
                            extracted["usernames"].append(h)
                            extracted["all_flat"].append({
                                "value": f"@{h}" if not h.startswith("@") else h,
                                "type": "Username (Spoken Audio)",
                                "source": post.channel_id
                            })
                except Exception as e:
                    log.warning("Audio Forensics failed for %s: %s", post.media_path, e)

        # Geospatial Location Extraction
        try:
            from geo_mapper import extract_locations
            extracted_locs = extract_locations(post.normalized_text)
        except Exception:
            extracted_locs = []

        score_res = self.scorer.score(post.normalized_text, identifiers=extracted)
        post.category = score_res.primary_category or "Clean"
        if has_hidden_qr or has_ocr_evasion or has_audio_evasion:
            post.risk_level = "CRITICAL"
            is_actionable = True
        else:
            post.risk_level = score_res.risk_level
            is_actionable = score_res.is_actionable
        post.threat_score = score_res.total_score

        # 1. Idempotent Post Insertion
        inserted = self.db.insert_post(post)
        if not inserted:
            return False  # Already processed

        # 2. Persist & Link Identifiers (excluding channel's own handle)
        channel_slug = post.channel_id.strip().lower().lstrip('@')
        if "t.me/" in channel_slug:
            channel_slug = channel_slug.split("t.me/")[-1].strip("/@")

        for ent in extracted.get("all_flat", []):
            val = ent["value"]
            etype = ent["type"]
            val_clean = str(val).strip().lower().lstrip('@')
            if "t.me/" in val_clean:
                val_clean = val_clean.split("t.me/")[-1].strip("/@")

            # Guard: Never treat the channel's own handle as a seller identifier
            if etype in ("Username", "TelegramLink") and val_clean == channel_slug:
                continue

            ident_id = f"{etype.lower()}:{val}"
            self.db.upsert_identifier(
                IdentifierRecord(
                    identifier_id=ident_id,
                    type=etype,
                    raw_value=val,
                    normalized_value=val,
                    first_seen=post.timestamp_utc,
                    last_seen=post.timestamp_utc
                ),
                channel_id=post.channel_id
            )
            self.db.link_post_identifier(post.post_uid, ident_id)
            self.db.upsert_edge(post.channel_id, ident_id, "mentions")

        # 3. Hash Chained Evidence
        ev_block = build_chained_evidence_block(
            self.db, post.post_uid, post.channel_id, post.message_id, post.timestamp_utc, post.raw_text,
            visual_forensics=visual_data, tags=tags, audio_forensics=audio_data, locations=extracted_locs
        )
        self.db.record_evidence_block(ev_block)

        # 4. Create Alert if Actionable
        if is_actionable:
            alert = AlertRecord(
                alert_id=f"ALT-{ev_block.current_hash[:10].upper()}",
                post_uid=post.post_uid,
                category=post.category,
                risk_level=post.risk_level,
                threat_score=post.threat_score,
                matched_terms=score_res.matched_terms + tags,
                status="new"
            )
            self.db.create_alert(alert)
            log.warning("🚨 [LIVE ALERT - %s] %s in %s (UPIs: %s, Phones: %s)",
                        post.risk_level, post.category, post.channel_id,
                        extracted.get("upis"), extracted.get("phones"))
        return True

    def process_raw_post(
        self,
        platform: str,
        channel_id: str,
        message_id: str,
        timestamp_utc: str,
        raw_text: str,
        ingestion_source: str = "IMPORTED"
    ) -> bool:
        """Construct PostRecord from raw fields and process through pipeline."""
        post = PostRecord(
            platform=platform or "imported",
            channel_id=channel_id or "uploaded_channel",
            message_id=str(message_id),
            timestamp_utc=timestamp_utc or now_utc_iso(),
            raw_text=raw_text,
            ingestion_source=ingestion_source
        )
        return self.process_and_persist_post(post)

    def poll_tgsherlock_live(self):
        """Poll incoming messages from local TGSherlock DB."""
        posts = self.tg_adapter.read_recent_posts(limit=50)
        new_count = sum(1 for p in posts if self.process_and_persist_post(p))
        if new_count > 0:
            log.info("Ingested %d new live posts from TGSherlock", new_count)

    def poll_watchlist_preview(self):
        """Poll preview posts from watchlist.csv."""
        if not WATCHLIST_FILE.exists():
            return
        import csv
        top_channels = []
        with open(WATCHLIST_FILE, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for r in reader:
                ch = r.get("channel")
                if ch:
                    top_channels.append(ch)
                if len(top_channels) >= 5:
                    break

        for ch in top_channels:
            posts = self.tgq_adapter.fetch_channel_posts(ch, limit=15)
            new_count = sum(1 for p in posts if self.process_and_persist_post(p))
            if new_count > 0:
                log.info("Ingested %d new posts from watchlist preview @%s", new_count, ch)
            time.sleep(1.0)

    def run_loop(self, poll_interval: int = 15):
        log.info("Starting OSINT Live Ingestion Worker (interval: %ds)...", poll_interval)
        while True:
            try:
                self.poll_tgsherlock_live()
                self.poll_watchlist_preview()
            except Exception as exc:
                log.error("Worker error during poll cycle: %s", exc)
            time.sleep(poll_interval)


# Alias for backward-compatibility
PipelineWorker = IngestionWorker



if __name__ == "__main__":
    worker = IngestionWorker()
    worker.run_loop(poll_interval=15)
