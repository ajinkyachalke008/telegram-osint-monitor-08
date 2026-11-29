"""Visual Payment & Image Forensics (OCR + UPI QR Decoder) Module.

Extracts hidden phone numbers, UPI IDs, crypto wallets, and Telegram/WhatsApp redirects
from downloaded images, advertisements, and QR codes.
Features:
- Windows CPU multi-threading hang protection (OMP_NUM_THREADS = 1)
- Resilient QR decoder with QReader and automatic cv2.QRCodeDetector fallback
- EasyOCR offline neural text recognition
- Deep extraction and normalization for Indian financial & cybercrime identifiers
"""
import os
os.environ["OMP_NUM_THREADS"] = "1"

import re
import urllib.parse
from pathlib import Path
from typing import Dict, Any, List, Optional, Union

import cv2
import numpy as np
from PIL import Image

# ----------------- GLOBAL ENGINE INITIALIZATION -----------------

# Initialize QReader with fallback
_qreader = None
try:
    from qreader import QReader
    _qreader = QReader(model_size='s', min_confidence=0.5)
except Exception:
    _qreader = None

_cv2_qr_detector = cv2.QRCodeDetector()
_cv2_aruco_detector = cv2.QRCodeDetectorAruco() if hasattr(cv2, 'QRCodeDetectorAruco') else None

# Initialize EasyOCR Reader globally
_easyocr_reader = None
try:
    import easyocr
    _easyocr_reader = easyocr.Reader(['en'], gpu=False, verbose=False)
except Exception:
    _easyocr_reader = None


# ----------------- REGEX PATTERNS -----------------

RE_UPI = re.compile(
    r"[a-zA-Z0-9.\-_]{2,256}@(?:okicici|oksbi|okhdfcbank|okaxis|ybl|ibl|axl|paytm|upi|apl|fbl|icici|sbi|hdfcbank|axisbank|kotak|indus|yesbank|federal|pnb|bob|boi|cbin|unionbank|canara|idbi)\b",
    re.IGNORECASE,
)

RE_PHONE = re.compile(r"(?<!\w)(?:\+91[\-\s]?)?[6-9]\d{9}\b")

RE_HANDLE = re.compile(r"(?:t\.me/|telegram\.me/|wa\.me/|(?<![a-zA-Z0-9._%+-])@)([a-zA-Z0-9_]{5,32})\b")

RE_CRYPTO = re.compile(r"\b(?:0x[a-fA-F0-9]{40}|T[A-Za-z1-9]{33}|[a-km-zA-HJ-NP-Z1-9]{25,34})\b")

# Known UPI domains to avoid mistaking as telegram handles
KNOWN_UPI_DOMAINS = {
    "okicici", "oksbi", "okhdfcbank", "okaxis", "ybl", "ibl", "axl", "paytm", "upi",
    "apl", "fbl", "icici", "sbi", "hdfcbank", "axisbank", "kotak", "indus", "yesbank",
    "federal", "pnb", "bob", "boi", "cbin", "unionbank", "canara", "idbi"
}


# ----------------- CORE FORENSIC FUNCTIONS -----------------

def parse_upi_uri(qr_payload: str) -> Dict[str, Any]:
    """
    Parse a UPI payment URI (e.g. upi://pay?pa=...&pn=...) to extract payment identifiers.
    """
    if not qr_payload:
        return {}
    
    clean_payload = qr_payload.strip()
    if not clean_payload.lower().startswith("upi://pay"):
        return {}

    parsed = urllib.parse.urlparse(clean_payload)
    qs = urllib.parse.parse_qs(parsed.query)

    pa = qs.get("pa", [None])[0]
    pn = qs.get("pn", [None])[0]
    am = qs.get("am", [None])[0]
    cu = qs.get("cu", [None])[0]
    mc = qs.get("mc", [None])[0]
    tr = qs.get("tr", [None])[0]

    res = {}
    if pa:
        res["upi_id"] = pa.strip()
    if pn:
        res["payee_name"] = pn.strip()
    if am:
        res["amount"] = am.strip()
    if cu:
        res["currency"] = cu.strip()
    if mc:
        res["merchant_code"] = mc.strip()
    if tr:
        res["transaction_ref"] = tr.strip()

    return res


def decode_qr_codes(image_bgr: np.ndarray, image_rgb: np.ndarray) -> List[Dict[str, Any]]:
    """
    Decode all QR codes in an image using QReader and OpenCV fallbacks.
    """
    decoded_payloads: set = set()

    # 1. Attempt QReader (YOLOv8 + ZBar pipeline)
    if _qreader is not None:
        try:
            qreader_res = _qreader.detect_and_decode(image=image_rgb)
            if qreader_res:
                for p in qreader_res:
                    if p and str(p).strip():
                        decoded_payloads.add(str(p).strip())
        except Exception:
            # Fall back if libzbar-64.dll missing or runtime error
            pass

    # 2. Attempt OpenCV ArUco detector (State-of-the-Art in OpenCV 4.7+)
    if _cv2_aruco_detector is not None:
        try:
            ok, multi_payloads, _, _ = _cv2_aruco_detector.detectAndDecodeMulti(image_bgr)
            if ok and multi_payloads:
                for p in multi_payloads:
                    if p and str(p).strip():
                        decoded_payloads.add(str(p).strip())
        except Exception:
            pass
        if not decoded_payloads:
            try:
                single_p, _, _ = _cv2_aruco_detector.detectAndDecode(image_bgr)
                if single_p and str(single_p).strip():
                    decoded_payloads.add(str(single_p).strip())
            except Exception:
                pass

    # 3. Attempt OpenCV Multi-QR detector
    if not decoded_payloads:
        try:
            ok, multi_payloads, _, _ = _cv2_qr_detector.detectAndDecodeMulti(image_bgr)
            if ok and multi_payloads:
                for p in multi_payloads:
                    if p and str(p).strip():
                        decoded_payloads.add(str(p).strip())
        except Exception:
            pass

    # 4. Attempt OpenCV Single-QR detector
    if not decoded_payloads:
        try:
            single_p, _, _ = _cv2_qr_detector.detectAndDecode(image_bgr)
            if single_p and str(single_p).strip():
                decoded_payloads.add(str(single_p).strip())
        except Exception:
            pass

    # 4. Attempt Contour-based sub-region QR cropping (for composite flyers)
    if not decoded_payloads:
        try:
            gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
            thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
            contours, _ = cv2.findContours(thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            h_img, w_img = gray.shape
            for cnt in contours:
                x, y, w, h = cv2.boundingRect(cnt)
                if w > 40 and h > 40 and 0.75 <= w / float(h) <= 1.33:
                    pad = 12
                    x0, y0 = max(0, x - pad), max(0, y - pad)
                    x1, y1 = min(w_img, x + w + pad), min(h_img, y + h + pad)
                    crop = image_bgr[y0:y1, x0:x1]
                    c_p, _, _ = _cv2_qr_detector.detectAndDecode(crop)
                    if c_p and str(c_p).strip():
                        decoded_payloads.add(str(c_p).strip())
                        break
        except Exception:
            pass

    qr_results = []
    for payload in sorted(list(decoded_payloads)):
        upi_details = parse_upi_uri(payload)
        qr_results.append({
            "payload": payload,
            "upi_details": upi_details,
        })

    return qr_results


def analyze_image(image_path: Union[str, Path]) -> Dict[str, Any]:
    """
    Hardened QR + OCR Forensics Engine.
    
    1. Decodes all QR codes in the image (payload + parsed UPI details).
    2. Runs EasyOCR to extract all text from the image.
    3. Runs regex extraction across both QR payloads and OCR text for:
       - Indian UPI IDs
       - Indian Phone Numbers
       - Telegram/WhatsApp handles & links
       - Crypto Wallets
    4. Returns structured forensic dictionary.
    """
    img_p = Path(image_path)
    if not img_p.exists():
        return {
            "image_path": str(image_path),
            "qr_codes": [],
            "ocr_text": "",
            "identifiers": {
                "upi_ids": [],
                "phone_numbers": [],
                "telegram_handles": [],
                "crypto_wallets": [],
                "upi_id": [],
                "phone_in": [],
                "telegram_handle": [],
                "crypto_wallet": [],
            },
            "error": f"Image file not found: {image_path}"
        }

    # Load image safely using Pillow then numpy to handle wide format variety
    try:
        pil_img = Image.open(str(img_p)).convert("RGB")
        image_rgb = np.array(pil_img)
        image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
    except Exception as e:
        return {
            "image_path": str(image_path),
            "qr_codes": [],
            "ocr_text": "",
            "identifiers": {
                "upi_ids": [],
                "phone_numbers": [],
                "telegram_handles": [],
                "crypto_wallets": [],
                "upi_id": [],
                "phone_in": [],
                "telegram_handle": [],
                "crypto_wallet": [],
            },
            "error": f"Failed to load image: {str(e)}"
        }

    # 1. Decode QR Codes
    qr_results = decode_qr_codes(image_bgr, image_rgb)

    # 2. Run EasyOCR
    ocr_lines = []
    if _easyocr_reader is not None:
        try:
            ocr_lines = _easyocr_reader.readtext(image_rgb, detail=0)
        except Exception:
            pass
    full_ocr_text = " ".join(ocr_lines).strip() if ocr_lines else ""

    # 3. Regex Extraction Across QR Payloads & OCR Text
    search_corpus_parts = [full_ocr_text]
    for qr in qr_results:
        search_corpus_parts.append(qr.get("payload", ""))
        upi_det = qr.get("upi_details", {})
        if upi_det.get("upi_id"):
            search_corpus_parts.append(upi_det["upi_id"])
        if upi_det.get("payee_name"):
            search_corpus_parts.append(upi_det["payee_name"])

    combined_corpus = " ".join(search_corpus_parts)

    upi_matches = set(m.lower() for m in RE_UPI.findall(combined_corpus))
    phone_matches = set(m.strip() for m in RE_PHONE.findall(combined_corpus))
    crypto_matches = set(m.strip() for m in RE_CRYPTO.findall(combined_corpus))

    # Also include UPI IDs explicitly found in parsed QR URIs
    for qr in qr_results:
        u_id = qr.get("upi_details", {}).get("upi_id")
        if u_id:
            upi_matches.add(u_id.lower())

    # Telegram / WhatsApp handles
    handle_matches = set()
    for h in RE_HANDLE.findall(combined_corpus):
        h_clean = h.strip().lower()
        if h_clean not in KNOWN_UPI_DOMAINS and len(h_clean) >= 3:
            handle_matches.add(h.strip())

    extracted_dict = {
        "upi_ids": sorted(list(upi_matches)),
        "phone_numbers": sorted(list(phone_matches)),
        "telegram_handles": sorted(list(handle_matches)),
        "crypto_wallets": sorted(list(crypto_matches)),
        # Conveniences for singular/plural mapping
        "upi_id": sorted(list(upi_matches)),
        "phone_in": sorted(list(phone_matches)),
        "telegram_handle": sorted(list(handle_matches)),
        "crypto_wallet": sorted(list(crypto_matches)),
    }

    return {
        "image_path": str(image_path),
        "qr_codes": qr_results,
        "ocr_text": full_ocr_text,
        "identifiers": extracted_dict,
    }
