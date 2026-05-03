"""
roi.py
------
Region of Interest (ROI) selection, masking, and overlay drawing.

The ROI is a rectangle the user draws interactively on the live feed.
Motion detection runs ONLY inside that rectangle — everything outside
is ignored completely.

Usage:
  [Z]  → open interactive ROI selector (drag a rectangle, press Enter)
  [X]  → clear ROI (return to full-frame detection)

ROI is stored in config as [x, y, w, h] or null (full frame).
"""

import cv2
import numpy as np

# Visual style
ROI_COLOR        = (0, 220, 80)     # bright green  (BGR)
ROI_COLOR_LABEL  = (0, 220, 80)
ROI_CORNER_LEN   = 18               # length of corner tick marks (px)
ROI_BORDER_W     = 2


def config_to_roi(config: dict) -> tuple | None:
    """
    Read ROI from config dict.
    Returns (x, y, w, h) tuple or None if not set / invalid.
    """
    raw = config.get("roi")
    if not raw or len(raw) != 4:
        return None
    x, y, w, h = raw
    if w <= 0 or h <= 0:
        return None
    return (int(x), int(y), int(w), int(h))


def roi_to_config(roi: tuple | None) -> list | None:
    """Convert ROI tuple to JSON-serialisable list (or None)."""
    if roi is None:
        return None
    return list(roi)


def select_roi_interactive(frame: np.ndarray) -> tuple | None:
    """
    Opens a selection window.  User drags a rectangle, then:
      • Press  Enter / Space  → confirm
      • Press  C              → cancel (returns None)

    Returns (x, y, w, h) or None if cancelled / zero size.
    """
    title = "Draw ROI  |  Enter=confirm   C=cancel"

    # cv2.selectROI freezes until user confirms — perfect for our use case
    r = cv2.selectROI(title, frame, showCrosshair=True, fromCenter=False)
    cv2.destroyWindow(title)

    x, y, w, h = r
    if w == 0 or h == 0:
        return None
    return (int(x), int(y), int(w), int(h))


def apply_roi_mask(frame: np.ndarray, roi: tuple | None) -> np.ndarray:
    """
    Return a frame-sized array where pixels OUTSIDE the ROI are zeroed.
    Motion detection on this masked frame naturally ignores outer areas.

    At roi=None the original frame is returned unchanged (zero overhead).
    """
    if roi is None:
        return frame

    x, y, w, h = roi
    masked = np.zeros_like(frame)
    masked[y : y + h, x : x + w] = frame[y : y + h, x : x + w]
    return masked


def draw_roi_overlay(frame: np.ndarray, roi: tuple | None) -> None:
    """
    Draw the ROI rectangle + corner ticks + label on frame (in-place).
    Does nothing when roi is None.
    """
    if roi is None:
        return

    x, y, w, h = roi
    x2, y2 = x + w, y + h

    # Thin dashed-style border (draw full rect at low alpha, then solid corners)
    overlay = frame.copy()
    cv2.rectangle(overlay, (x, y), (x2, y2), ROI_COLOR, 1)
    cv2.addWeighted(overlay, 0.5, frame, 0.5, 0, frame)

    # Bold corner L-ticks
    cl = min(ROI_CORNER_LEN, w // 3, h // 3)
    corners = [
        ((x,  y),  ( cl,  0), ( 0,  cl)),   # top-left
        ((x2, y),  (-cl,  0), ( 0,  cl)),   # top-right
        ((x,  y2), ( cl,  0), ( 0, -cl)),   # bottom-left
        ((x2, y2), (-cl,  0), ( 0, -cl)),   # bottom-right
    ]
    for (px, py), (dx1, dy1), (dx2, dy2) in corners:
        cv2.line(frame, (px, py), (px + dx1, py + dy1), ROI_COLOR, ROI_BORDER_W + 1)
        cv2.line(frame, (px, py), (px + dx2, py + dy2), ROI_COLOR, ROI_BORDER_W + 1)

    # Label badge inside top-left corner
    lx, ly = x + 4, y + 16
    (tw, th), _ = cv2.getTextSize("ZONE", cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)
    cv2.rectangle(frame, (lx - 2, ly - th - 2), (lx + tw + 2, ly + 2),
                  (0, 0, 0), -1)
    cv2.putText(frame, "ZONE", (lx, ly), cv2.FONT_HERSHEY_SIMPLEX,
                0.42, ROI_COLOR, 1, cv2.LINE_AA)


def draw_roi_badge(frame: np.ndarray, roi: tuple | None) -> None:
    """
    Small top-right status badge: 'ROI ON' or 'ROI OFF'.
    Sits below the Ping badge.
    """
    w_f = frame.shape[1]
    active = roi is not None
    color  = (0, 220, 80) if active else (100, 100, 100)
    text   = "ROI  ON" if active else "ROI OFF"

    # dark panel
    overlay = frame.copy()
    cv2.rectangle(overlay, (w_f - 115, 72), (w_f - 8, 92), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.45, frame, 0.55, 0, frame)

    cv2.putText(frame, text, (w_f - 110, 88),
                cv2.FONT_HERSHEY_SIMPLEX, 0.50, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(frame, text, (w_f - 110, 88),
                cv2.FONT_HERSHEY_SIMPLEX, 0.50, color,   1, cv2.LINE_AA)

    # dot indicator
    dot_color = (0, 220, 80) if active else (80, 80, 80)
    cv2.circle(frame, (w_f - 12, 82), 5, dot_color, -1)
