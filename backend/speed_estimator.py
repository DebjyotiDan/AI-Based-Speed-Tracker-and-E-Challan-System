"""
Speed estimation using the virtual-line crossing method.

Two horizontal lines (LINE_A above, LINE_B below) are placed in the frame.
When a tracked vehicle's bounding-box centre crosses LINE_A we record the
frame number.  When it subsequently crosses LINE_B we compute:

    speed_kmh = (real_distance_m / elapsed_seconds) * 3.6
"""

import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class SpeedEstimator:
    def __init__(
        self,
        line_a_y: int,
        line_b_y: int,
        real_distance_meters: float = 10.0,
        fps: float = 30.0,
    ):
        self.line_a_y = line_a_y
        self.line_b_y = line_b_y
        self.real_distance_meters = real_distance_meters
        self.fps = fps

        # {track_id: {"crossed_a": frame_no | None, "prev_y": int | None}}
        self._tracks: Dict[int, dict] = {}
        # {track_id: speed_kmh}  — populated once measurement is complete
        self._speeds: Dict[int, float] = {}

    # ------------------------------------------------------------------
    def update(self, track_id: int, center_y: int, frame_no: int) -> Optional[float]:
        """Call once per frame per tracked object. Returns km/h or None."""
        if track_id not in self._tracks:
            self._tracks[track_id] = {"crossed_a": None, "prev_y": None}

        state = self._tracks[track_id]
        prev_y = state["prev_y"]

        if prev_y is not None:
            # Check LINE_A crossing (either direction)
            if state["crossed_a"] is None:
                if _crossed(prev_y, center_y, self.line_a_y):
                    state["crossed_a"] = frame_no
                    logger.debug("Track %d crossed LINE_A at frame %d", track_id, frame_no)

            # Check LINE_B crossing after LINE_A
            elif track_id not in self._speeds:
                if _crossed(prev_y, center_y, self.line_b_y):
                    delta_frames = abs(frame_no - state["crossed_a"])
                    if delta_frames > 0:
                        elapsed = delta_frames / self.fps
                        speed = (self.real_distance_meters / elapsed) * 3.6
                        self._speeds[track_id] = round(speed, 2)
                        logger.info(
                            "Track %d speed=%.1f km/h (Δ%d frames)",
                            track_id, speed, delta_frames,
                        )

        state["prev_y"] = center_y
        return self._speeds.get(track_id)

    def get_speed(self, track_id: int) -> Optional[float]:
        return self._speeds.get(track_id)

    def reset_all(self):
        self._tracks.clear()
        self._speeds.clear()


# --------------- helpers -----------------------------------------------

def _crossed(prev_y: int, cur_y: int, line_y: int) -> bool:
    """True when the trajectory crosses line_y in either direction."""
    return (prev_y < line_y <= cur_y) or (prev_y > line_y >= cur_y)
