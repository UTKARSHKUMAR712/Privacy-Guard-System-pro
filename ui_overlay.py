"""
ui_overlay.py
-------------
All OpenCV drawing helpers for the camera feed overlay.
Draws status text, bounding boxes, FPS counter, and test-mode contours.
"""

import cv2
import numpy as np
import time


# ── Colour palette ────────────────────────────────────────────────────────────
GREEN   = (0,   220,  80)
RED     = (0,   60,  220)
YELLOW  = (0,  200,  220)
CYAN    = (220, 200,   0)
WHITE   = (255, 255, 255)
BLACK   = (0,     0,   0)
ORANGE  = (0,   140,  255)
ALPHA   = 0.45            # Panel transparency


def _draw_panel(frame: np.ndarray, x: int, y: int, w: int, h: int,
                color: tuple = (20, 20, 20)):
    """Draw a semi-transparent dark rectangle as a text panel background."""
    overlay = frame.copy()
    cv2.rectangle(overlay, (x, y), (x + w, y + h), color, -1)
    cv2.addWeighted(overlay, ALPHA, frame, 1 - ALPHA, 0, frame)


def _put(frame, text, pos, color=WHITE, scale=0.55, thickness=1):
    cv2.putText(frame, text, pos, cv2.FONT_HERSHEY_SIMPLEX, scale,
                BLACK, thickness + 2, cv2.LINE_AA)            # shadow
    cv2.putText(frame, text, pos, cv2.FONT_HERSHEY_SIMPLEX, scale,
                color, thickness, cv2.LINE_AA)


# ── Public API ────────────────────────────────────────────────────────────────

def draw_status_panel(
    frame: np.ndarray,
    motion_detected: bool,
    motion_score: float,
    detection_count: int,
    start_time: float,
    resolution: str,
    sensitivity: int,
    fps: float,
    cooldown_remaining: float,
    roi_active: bool = False,
):
    """Draw top-left status HUD."""
    h_f, w_f = frame.shape[:2]
    panel_w, panel_h = 260, 195
    _draw_panel(frame, 8, 8, panel_w, panel_h)

    uptime = time.time() - start_time
    mins, secs = divmod(int(uptime), 60)
    hrs, mins  = divmod(mins, 60)
    uptime_str = f"{hrs:02d}:{mins:02d}:{secs:02d}"

    status_txt   = "** MOTION DETECTED **" if motion_detected else "MONITORING"
    status_color = RED if motion_detected else GREEN

    roi_color = GREEN if roi_active else (120, 120, 120)
    roi_str   = "ACTIVE" if roi_active else "off (full frame)"

    # Remap legacy sensitivity values for display
    s = sensitivity if sensitivity <= 10 else max(1, min(10, round(sensitivity / 500)))
    if s <= 3:
        sens_color = GREEN
    elif s <= 6:
        sens_color = YELLOW
    else:
        sens_color = RED
    sens_str = f"{s}/10"

    lines = [
        (status_txt,                          status_color, 0.52),
        (f"Score  : {motion_score:.0f}",      YELLOW,       0.48),
        (f"Count  : {detection_count}",        CYAN,         0.48),
        (f"Uptime : {uptime_str}",             WHITE,        0.48),
        (f"Res    : {resolution}",             WHITE,        0.48),
        (f"Sens   : {sens_str}",               sens_color,   0.48),
        (f"FPS    : {fps:.1f}",                WHITE,        0.48),
        (f"ROI    : {roi_str}",                roi_color,    0.48),
    ]
    if cooldown_remaining > 0:
        lines.append((f"Cooldown: {cooldown_remaining:.1f}s", YELLOW, 0.46))

    y = 30
    for text, color, scale in lines:
        _put(frame, text, (16, y), color, scale)
        y += 21


def draw_keybinds(frame: np.ndarray):
    """Draw bottom-left keybind reference panel."""
    h_f = frame.shape[0]
    line1 = "[Q]Quit [C]Cam [S]Sens [R]Res [T]Test [H]Hide"
    line2 = "[A]Apps [U]AlertURL  [Z]SetROI  [X]ClearROI"
    panel_h = 38
    _draw_panel(frame, 8, h_f - panel_h - 6, 400, panel_h + 4)
    _put(frame, line1, (14, h_f - 24), CYAN,  0.40)
    _put(frame, line2, (14, h_f -  7), GREEN, 0.38)



def draw_bounding_boxes(frame: np.ndarray, contours: list):
    """Draw green bounding rectangles around significant motion contours."""
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        cv2.rectangle(frame, (x, y), (x + w, y + h), GREEN, 2)


def draw_test_mode_contours(frame: np.ndarray, contours: list):
    """Fill contours with a semi-transparent colour in test mode."""
    if not contours:
        return
    overlay = frame.copy()
    cv2.drawContours(overlay, contours, -1, (0, 255, 150), -1)
    cv2.addWeighted(overlay, 0.3, frame, 0.7, 0, frame)
    cv2.drawContours(frame, contours, -1, GREEN, 2)
    _put(frame, "TEST MODE", (frame.shape[1] - 130, 28), YELLOW, 0.6, 2)


def draw_motion_flash(frame: np.ndarray):
    """Draw a red border flash when motion is triggered."""
    h, w = frame.shape[:2]
    cv2.rectangle(frame, (0, 0), (w - 1, h - 1), RED, 4)


def draw_fps(frame: np.ndarray, fps: float):
    """Draw FPS badge top-right."""
    w = frame.shape[1]
    _draw_panel(frame, w - 90, 8, 82, 26)
    _put(frame, f"FPS {fps:.1f}", (w - 85, 28), CYAN, 0.55)


