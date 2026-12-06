"""Reel & Voice-Note Audio Forensics Engine.

Transcribes audio/video media (.mp4, .mov, .ogg, .mp3, .wav, .m4a) using
CPU-quantized faster-whisper and extracts actionable cyber/financial identifiers
(Indian UPI IDs, phone numbers, and Telegram/WhatsApp handles) from spoken speech.
"""

import os
import re
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional

# Set OpenMP thread limit strictly to 1 before any CTranslate2 / PyTorch imports
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

# Compatibility shim for PyAV 14+ with faster-whisper
try:
    import av
    _orig_av_open = av.open
    def _safe_av_open(*args, **kwargs):
        kwargs.pop("metadata_errors", None)
        return _orig_av_open(*args, **kwargs)
    av.open = _safe_av_open
except Exception:
    pass

log = logging.getLogger("tgsherlock.audio_forensics")

SUPPORTED_EXTENSIONS = {".mp4", ".mov", ".ogg", ".mp3", ".wav", ".m4a"}

# Global Lazy Singleton for WhisperModel
_whisper_model = None

# Regex patterns for spoken entity extraction
UPI_REGEX = re.compile(
    r"\b[a-zA-Z0-9.\-_]{2,256}@(okicici|ibl|oksbi|okhdfcbank|pthdfc|okaxis|axl|apl|ybl|ptyes|paytm|upi|[a-zA-Z]{2,64})\b",
    re.IGNORECASE
)
PHONE_REGEX = re.compile(r"(?:\+91[\-\s]?)?[6-9]\d{9}\b")
HANDLE_REGEX = re.compile(r"(?:@|t\.me/)([a-zA-Z0-9_]{4,32})\b")


def get_whisper_model():
    """Lazy initialization of the faster-whisper base model on CPU with int8 quantization."""
    global _whisper_model
    if _whisper_model is None:
        try:
            from faster_whisper import WhisperModel
            log.info("Loading faster-whisper base model (device=cpu, compute_type=int8)...")
            _whisper_model = WhisperModel("base", device="cpu", compute_type="int8")
            log.info("faster-whisper model successfully loaded.")
        except Exception as e:
            log.warning("Could not initialize WhisperModel: %s. Audio transcription will fallback to text analyzer.", e)
            _whisper_model = None
    return _whisper_model


def extract_audio_identifiers(transcript: str) -> Dict[str, List[str]]:
    """Extract actionable financial and telecom identifiers from spoken transcript."""
    if not transcript:
        return {"upi_ids": [], "phone_numbers": [], "telegram_handles": []}

    clean_text = transcript.replace("\n", " ")

    # 1. UPI VPAs
    upis = set()
    for m in UPI_REGEX.finditer(clean_text):
        upis.add(m.group(0).strip())

    # 2. Indian Phone Numbers
    phones = set()
    for m in PHONE_REGEX.finditer(clean_text):
        raw_p = re.sub(r"[^\d+]", "", m.group(0))
        if len(raw_p) >= 10:
            phones.add(raw_p)

    # 3. Telegram Handles (excluding standard UPI PSP suffixes)
    psp_suffixes = {"okicici", "ibl", "oksbi", "okhdfcbank", "pthdfc", "okaxis", "axl", "apl", "ybl", "ptyes", "paytm", "upi"}
    handles = set()
    for m in HANDLE_REGEX.finditer(clean_text):
        h = m.group(1).strip()
        if not h.isdigit() and len(h) >= 4 and h.lower() not in psp_suffixes:
            handles.add(f"@{h}" if not h.startswith("@") else h)

    return {
        "upi_ids": sorted(list(upis)),
        "phone_numbers": sorted(list(phones)),
        "telegram_handles": sorted(list(handles))
    }


def transcribe_media_audio(media_path: str) -> Dict[str, Any]:
    """
    Transcribe speech from audio or video media and extract spoken identifiers.
    
    Supports: .mp4, .mov, .ogg, .mp3, .wav, .m4a
    Returns:
    {
        "media_path": str,
        "language": str,
        "language_probability": float,
        "transcript": str,
        "identifiers": {
            "upi_ids": [...],
            "phone_numbers": [...],
            "telegram_handles": [...]
        },
        "duration_sec": float
    }
    """
    default_res = {
        "media_path": str(media_path),
        "language": "none",
        "language_probability": 0.0,
        "transcript": "",
        "identifiers": {"upi_ids": [], "phone_numbers": [], "telegram_handles": []},
        "duration_sec": 0.0
    }

    if not media_path:
        return default_res

    p = Path(media_path)
    if not p.is_file():
        log.warning("Audio forensics: Media file not found: %s", media_path)
        return default_res

    if p.suffix.lower() not in SUPPORTED_EXTENSIONS:
        log.debug("Audio forensics: Unsupported file extension: %s", p.suffix)
        return default_res

    model = get_whisper_model()
    if model is None:
        log.warning("WhisperModel unavailable; returning empty audio transcription.")
        return default_res

    try:
        # First attempt with vad_filter=True, fallback to vad_filter=False if onnxruntime is absent
        try:
            segments, info = model.transcribe(str(p), beam_size=3, vad_filter=True)
        except Exception as vad_err:
            log.debug("VAD filter attempt notice: %s. Retrying without VAD filter...", vad_err)
            segments, info = model.transcribe(str(p), beam_size=3, vad_filter=False)

        transcript_parts = []
        for segment in segments:
            text = (segment.text or "").strip()
            if text:
                transcript_parts.append(text)

        full_transcript = " ".join(transcript_parts).strip()
        identifiers = extract_audio_identifiers(full_transcript)

        return {
            "media_path": str(p),
            "language": getattr(info, "language", "unknown") or "unknown",
            "language_probability": float(getattr(info, "language_probability", 0.0) or 0.0),
            "transcript": full_transcript,
            "identifiers": identifiers,
            "duration_sec": float(getattr(info, "duration", 0.0) or 0.0)
        }

    except Exception as exc:
        log.warning("Failed to transcribe media %s: %s", media_path, exc)
        return default_res
