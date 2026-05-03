"""
motion_detector.py
------------------
Frame-difference-based motion detection engine.

SENSITIVITY DESIGN
------------------
The single `motion_sensitivity` value (1–10) now drives ALL detection
parameters as a unified scale, so changing it actually feels different:

  sensitivity=1  (hair-trigger)
    blur   : 3x3   — almost no smoothing, catches pixel flicker
    px_thr : 8     — reacts to very subtle brightness changes
    min_area: 30   — even tiny contours count
    score_thr: 200

  sensitivity=5  (balanced default)
    blur   : 9x9
    px_thr : 16
    min_area: 300
    score_thr: 2000

  sensitivity=10 (needs big movement)
    blur   : 21x21
    px_thr : 30
    min_area: 1500
    score_thr: 12000

ROI RULE: prev_gray and processed MUST be built from the same source
(both masked or both full). Mixing them creates a massive false diff in
the zero-padded regions outside the ROI on every single frame.
"""

import time
import cv2
import numpy as np
from logger_setup import setup_logger

logger = setup_logger()

# Sensitivity range exposed to user
SENS_MIN = 1
SENS_MAX = 10
SENS_DEFAULT = 4


def _lerp(a: float, b: float, t: float) -> float:
    """Linear interpolation: t=0 -> a, t=1 -> b."""
    return a + (b - a) * max(0.0, min(1.0, t))


def _sens_params(sensitivity: int) -> dict:
    """
    Map a sensitivity value (1-10) to concrete detection parameters.
    Lower value = more sensitive = catches smaller movements.
    """
    t = (sensitivity - SENS_MIN) / max(1, SENS_MAX - SENS_MIN)   # 0.0 .. 1.0

    # Blur kernel (odd integers only)
    blur_raw = _lerp(3, 21, t)
    blur_k   = max(3, int(blur_raw) | 1)   # force odd

    # Per-pixel difference threshold (higher = ignores subtle changes)
    px_thr = int(_lerp(7, 30, t))

    # Minimum contour area to count as 'significant'
    min_area = int(_lerp(20, 2000, t))

    # Score threshold (sum of significant contour areas)
    score_thr = int(_lerp(150, 14000, t))

    return {
        "blur_k":    blur_k,
        "px_thr":    px_thr,
        "min_area":  min_area,
        "score_thr": score_thr,
    }


class MotionDetector:
    """
    Detects motion between consecutive frames using:
      grayscale -> gaussian blur -> frame diff -> threshold -> contours

    All pipeline parameters scale together with `motion_sensitivity` (1-10).
    """

    def __init__(self, config: dict):
        self.config = config
        self.prev_gray: np.ndarray | None = None
        self.last_trigger_time: float = 0.0
        self.detection_count: int = 0
        self._warmup_frames: int = 0

    # ------------------------------------------------------------------
    def _preprocess(self, frame: np.ndarray, blur_k: int) -> np.ndarray:
        """Convert frame to blurred grayscale. blur_k must be odd."""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        return cv2.GaussianBlur(gray, (blur_k, blur_k), 0)

    # ------------------------------------------------------------------
    def detect(self, frame: np.ndarray,
               roi_masked: np.ndarray | None = None) -> tuple[bool, float, list]:
        """
        Analyze frame for motion.

        Args:
            frame      -- original full frame
            roi_masked -- pre-masked frame (zeros outside ROI); if provided,
                          detection runs ONLY inside the ROI zone.

        Returns:
            motion_triggered (bool)
            motion_score    (float)  -- raw weighted pixel-change score
            contours        (list)   -- significant contours in frame coords
        """
        sensitivity = self.config.get("motion_sensitivity", SENS_DEFAULT)
        # Accept legacy large values (500-5000) and remap them gracefully
        if sensitivity > SENS_MAX:
            sensitivity = max(SENS_MIN, min(SENS_MAX,
                             round(sensitivity / 500)))   # 500->1, 5000->10

        p = _sens_params(sensitivity)

        # Always use the same source for prev_gray and current
        detect_frame = roi_masked if roi_masked is not None else frame
        processed    = self._preprocess(detect_frame, p["blur_k"])

        # --- Warmup / first-frame init --------------------------------
        if self.prev_gray is None or self._warmup_frames > 0:
            self.prev_gray = processed
            if self._warmup_frames > 0:
                self._warmup_frames -= 1
            return False, 0.0, []

        # --- Compute difference ----------------------------------------
        diff = cv2.absdiff(self.prev_gray, processed)
        self.prev_gray = processed          # update ref from SAME source

        _, thresh = cv2.threshold(diff, p["px_thr"], 255, cv2.THRESH_BINARY)

        # Dilate — tighter kernel at high sensitivity, wider at low
        dil_k  = max(3, p["blur_k"] // 2 * 2 - 1)   # 3..9, odd
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (dil_k, dil_k))
        thresh = cv2.dilate(thresh, kernel, iterations=2)

        # --- Find contours ---------------------------------------------
        contours, _ = cv2.findContours(
            thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        significant  = [c for c in contours if cv2.contourArea(c) >= p["min_area"]]
        motion_score = sum(cv2.contourArea(c) for c in significant)

        motion_detected = motion_score >= p["score_thr"]

        # --- Apply cooldown -------------------------------------------
        now      = time.time()
        cooldown = self.config.get("cooldown", 5)
        trigger  = False

        if motion_detected and (now - self.last_trigger_time) >= cooldown:
            self.last_trigger_time = now
            self.detection_count  += 1
            trigger = True
            logger.info(
                f"Motion triggered! sens={sensitivity} score={motion_score:.0f} "
                f"(thr={p['score_thr']}) | Count={self.detection_count}"
            )

        return trigger, motion_score, significant

    # ------------------------------------------------------------------
    def reset_prev_frame(self, warmup: int = 8):
        """
        Reset reference frame.
        warmup: frames to skip so camera can stabilise (avoids ROI-set false trigger).
        """
        self.prev_gray     = None
        self._warmup_frames = warmup

    # ------------------------------------------------------------------
    def cooldown_remaining(self) -> float:
        """Seconds until next trigger is allowed."""
        elapsed   = time.time() - self.last_trigger_time
        remaining = self.config.get("cooldown", 5) - elapsed
        return max(0.0, remaining)
