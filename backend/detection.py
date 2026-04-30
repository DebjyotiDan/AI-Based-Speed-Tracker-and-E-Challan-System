"""
YOLO-based vehicle detection + tracking + speed estimation pipeline.

Exports
-------
process_video()         – process an uploaded video file (blocking)
camera_frame_generator()– MJPEG generator for a live camera source
"""

import os
import logging
from datetime import datetime
from typing import Callable, Dict, Generator, Optional, Set

import cv2
import numpy as np
from ultralytics import YOLO

from config import (
    MODEL_PATH,
    CONFIDENCE_THRESHOLD,
    VEHICLE_CLASS_IDS,
    COCO_TO_LABEL,
    LINE_A_RATIO,
    LINE_B_RATIO,
    REAL_DISTANCE_METERS,
    SPEED_LIMIT_KMH,
    FRAME_SKIP,
)
from speed_estimator import SpeedEstimator
from challan_generator import build_challan

logger = logging.getLogger(__name__)

# Colour palette for bounding boxes (BGR)
_COLOURS: Dict[str, tuple] = {
    "Car":        (0,   200, 255),
    "Truck":      (255, 165,   0),
    "Bus":        ( 50, 205,  50),
    "Motorcycle": (238, 130, 238),
    "Bicycle":    (255,  99,  71),
}
_VIOLATION_COLOUR = (0, 0, 255)


# ── singleton model loader ────────────────────────────────────────────────────

_model: Optional[YOLO] = None


def _get_model() -> YOLO:
    global _model
    if _model is None:
        logger.info("Loading YOLO model: %s", MODEL_PATH)
        _model = YOLO(MODEL_PATH)
    return _model


# ── annotation helper ─────────────────────────────────────────────────────────

def _annotate(
    frame: np.ndarray,
    detections: list,
    line_a_y: int,
    line_b_y: int,
    speed_map: Dict[int, float],
    violated: Set[int],
) -> np.ndarray:
    h, w = frame.shape[:2]

    # Virtual reference lines
    cv2.line(frame, (0, line_a_y), (w, line_a_y), (0, 255, 255), 2)
    cv2.line(frame, (0, line_b_y), (w, line_b_y), (0, 255, 0),   2)
    cv2.putText(frame, "LINE A", (10, line_a_y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)
    cv2.putText(frame, "LINE B", (10, line_b_y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0),   2)

    # Speed-limit badge (top-right)
    cv2.rectangle(frame, (w - 175, 8), (w - 8, 68), (20, 20, 20), -1)
    cv2.putText(frame, "Speed Limit",      (w - 165, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 180, 180), 1)
    cv2.putText(frame, f"{int(SPEED_LIMIT_KMH)} km/h", (w - 155, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 210, 100), 2)

    for det in detections:
        x1, y1, x2, y2 = det["bbox"]
        tid   = det["track_id"]
        vtype = det["vehicle_type"]
        speed = speed_map.get(tid)

        is_violator = tid in violated
        colour = _VIOLATION_COLOUR if is_violator else _COLOURS.get(vtype, (200, 200, 200))

        cv2.rectangle(frame, (x1, y1), (x2, y2), colour, 2)

        speed_str = f"{speed:.0f} km/h" if speed is not None else "-- km/h"
        label     = f"{'[!] ' if is_violator else ''}#{tid} {vtype} {speed_str}"

        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
        cv2.rectangle(frame, (x1, y1 - th - 8), (x1 + tw + 4, y1), colour, -1)
        cv2.putText(frame, label, (x1 + 2, y1 - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1)

    # Timestamp overlay
    ts = datetime.now().strftime("%Y-%m-%d  %H:%M:%S")
    cv2.putText(frame, ts, (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1)

    return frame


# ── video processing ──────────────────────────────────────────────────────────

def process_video(
    video_path: str,
    job_id: str,
    on_progress: Optional[Callable] = None,
    on_challan:  Optional[Callable] = None,
) -> dict:
    """
    Process *video_path* end-to-end.

    Callbacks
    ---------
    on_progress(job_id, processed, total, n_vehicles, n_challans)
    on_challan(challan_dict)   – called once per violation track
    """
    model = _get_model()
    cap   = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    fps          = float(cap.get(cv2.CAP_PROP_FPS) or 30)
    fh           = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    line_a_y = int(fh * LINE_A_RATIO)
    line_b_y = int(fh * LINE_B_RATIO)

    estimator = SpeedEstimator(
        line_a_y=line_a_y,
        line_b_y=line_b_y,
        real_distance_meters=REAL_DISTANCE_METERS,
        fps=fps,
    )

    vehicles_seen:   Set[int]         = set()
    challans_issued: Dict[int, dict]  = {}
    speed_map:       Dict[int, float] = {}
    violated:        Set[int]         = set()

    frame_no  = 0
    processed = 0

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frame_no += 1

            if frame_no % FRAME_SKIP != 0:
                continue
            processed += 1

            # ── YOLO tracking ──────────────────────────────────────────
            try:
                results = model.track(
                    frame,
                    persist=True,
                    conf=CONFIDENCE_THRESHOLD,
                    classes=VEHICLE_CLASS_IDS,
                    verbose=False,
                )
            except Exception as exc:
                logger.warning("Detection error frame %d: %s", frame_no, exc)
                continue

            if results is None or results[0].boxes is None:
                continue

            for box in results[0].boxes:
                if box.id is None:
                    continue

                tid      = int(box.id.item())
                cls_name = model.names[int(box.cls.item())]
                vtype    = COCO_TO_LABEL.get(cls_name, cls_name)
                bbox     = box.xyxy[0].cpu().numpy().astype(int).tolist()
                x1, y1, x2, y2 = bbox
                center_y = (y1 + y2) // 2

                vehicles_seen.add(tid)

                speed = estimator.update(tid, center_y, frame_no)
                if speed is not None:
                    speed_map[tid] = speed

                # Issue challan (once per track)
                if (
                    tid not in challans_issued
                    and tid in speed_map
                    and speed_map[tid] > SPEED_LIMIT_KMH
                ):
                    violated.add(tid)
                    challan = build_challan(
                        track_id=tid,
                        vehicle_type=vtype,
                        speed=speed_map[tid],
                        frame=frame.copy(),
                        bbox=bbox,
                        video_source=os.path.basename(video_path),
                    )
                    challans_issued[tid] = challan
                    logger.info("Challan %s  %.1f km/h", challan["challan_id"], speed_map[tid])
                    if on_challan:
                        on_challan(challan)

            # Progress update every 50 processed frames
            if processed % 50 == 0 and on_progress:
                on_progress(
                    job_id, processed,
                    max(total_frames // FRAME_SKIP, 1),
                    len(vehicles_seen), len(challans_issued),
                )
    finally:
        cap.release()

    # Final progress
    if on_progress:
        on_progress(
            job_id, processed,
            max(total_frames // FRAME_SKIP, 1),
            len(vehicles_seen), len(challans_issued),
        )

    return {
        "total_frames":     total_frames,
        "processed_frames": processed,
        "vehicles_detected": len(vehicles_seen),
        "challans_issued":  len(challans_issued),
        "challans":         list(challans_issued.values()),
    }


# ── live camera MJPEG generator ───────────────────────────────────────────────

def camera_frame_generator(source: int = 0) -> Generator[bytes, None, None]:
    """Yields multipart JPEG frames with YOLO detections overlaid."""
    model = _get_model()
    cap   = cv2.VideoCapture(source)
    if not cap.isOpened():
        logger.error("Cannot open camera source: %s", source)
        return

    fh  = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 480)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30)

    line_a_y = int(fh * LINE_A_RATIO)
    line_b_y = int(fh * LINE_B_RATIO)

    estimator = SpeedEstimator(line_a_y, line_b_y, REAL_DISTANCE_METERS, fps)
    speed_map: Dict[int, float] = {}
    violated:  Set[int]         = set()
    frame_no  = 0

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frame_no += 1
            detections = []

            try:
                results = model.track(
                    frame,
                    persist=True,
                    conf=CONFIDENCE_THRESHOLD,
                    classes=VEHICLE_CLASS_IDS,
                    verbose=False,
                )
                if results and results[0].boxes is not None:
                    for box in results[0].boxes:
                        if box.id is None:
                            continue
                        tid      = int(box.id.item())
                        cls_name = model.names[int(box.cls.item())]
                        vtype    = COCO_TO_LABEL.get(cls_name, cls_name)
                        bbox     = box.xyxy[0].cpu().numpy().astype(int).tolist()
                        x1, y1, x2, y2 = bbox
                        center_y = (y1 + y2) // 2

                        sp = estimator.update(tid, center_y, frame_no)
                        if sp is not None:
                            speed_map[tid] = sp
                            if sp > SPEED_LIMIT_KMH:
                                violated.add(tid)

                        detections.append({"track_id": tid, "vehicle_type": vtype, "bbox": bbox})
            except Exception as exc:
                logger.debug("Camera frame error: %s", exc)

            annotated = _annotate(frame, detections, line_a_y, line_b_y, speed_map, violated)
            _, buf = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 75])
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buf.tobytes() + b"\r\n"
    finally:
        cap.release()
