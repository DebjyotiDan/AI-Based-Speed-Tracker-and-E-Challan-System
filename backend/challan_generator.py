"""
Challan (traffic-fine notice) generator.
Creates a challan record dict and optionally saves a JPEG snapshot.
"""

import os
import uuid
import logging
from datetime import datetime
from typing import Optional

import cv2
import numpy as np

from config import FINE_TIERS, SPEED_LIMIT_KMH, SNAPSHOTS_DIR

logger = logging.getLogger(__name__)


# ── helpers ──────────────────────────────────────────────────────────────────

def _get_fine(speed: float) -> float:
    for lo, hi, fine in FINE_TIERS:
        if lo <= speed < hi:
            return float(fine)
    return float(FINE_TIERS[-1][2])


def _save_snapshot(frame: np.ndarray, track_id: int) -> Optional[str]:
    try:
        os.makedirs(SNAPSHOTS_DIR, exist_ok=True)
        fname = f"snap_{track_id}_{uuid.uuid4().hex[:6]}.jpg"
        fpath = os.path.join(SNAPSHOTS_DIR, fname)
        cv2.imwrite(fpath, frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        return fname
    except Exception as exc:
        logger.warning("Snapshot save failed: %s", exc)
        return None


def _try_ocr(frame: np.ndarray, bbox: list) -> str:
    """Best-effort OCR — returns 'UNKNOWN' if easyocr is missing/fails."""
    try:
        import easyocr  # optional heavy dependency
        x1, y1, x2, y2 = map(int, bbox)
        # crop lower 35 % of the bounding box (typical plate position)
        y_plate = y1 + int((y2 - y1) * 0.65)
        crop = frame[y_plate:y2, x1:x2]
        if crop.size == 0:
            return "UNKNOWN"
        reader = easyocr.Reader(["en"], gpu=False, verbose=False)
        results = reader.readtext(crop)
        if results:
            best = max(results, key=lambda r: r[2])
            text = best[1].upper().replace(" ", "")
            if len(text) >= 4:
                return text
    except ImportError:
        pass
    except Exception as exc:
        logger.debug("OCR error: %s", exc)
    return "UNKNOWN"


# ── public API ────────────────────────────────────────────────────────────────

def build_challan(
    *,
    track_id: int,
    vehicle_type: str,
    speed: float,
    frame: Optional[np.ndarray] = None,
    bbox: Optional[list] = None,
    video_source: str = "uploaded_video",
) -> dict:
    """Return a dict that can be inserted directly into the DB as a Challan row."""
    challan_id = (
        f"ECH-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    )
    plate = _try_ocr(frame, bbox) if (frame is not None and bbox is not None) else "UNKNOWN"
    snapshot = _save_snapshot(frame, track_id) if frame is not None else None

    return {
        "challan_id": challan_id,
        "track_id": track_id,
        "vehicle_type": vehicle_type,
        "license_plate": plate,
        "detected_speed": round(speed, 2),
        "speed_limit": float(SPEED_LIMIT_KMH),
        "fine_amount": _get_fine(speed),
        "timestamp": datetime.utcnow(),
        "snapshot_path": snapshot,
        "video_source": video_source,
        "status": "issued",
        "location": "Main Road, Speed Camera 1",
    }
