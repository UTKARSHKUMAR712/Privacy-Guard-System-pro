"""
privacy_guard.py
----------------
PrivacyGuardSystem — main orchestrator.

Run this file to start the system:
    python privacy_guard.py

Required packages (install once):
    pip install opencv-python psutil pygetwindow pyautogui pygrabber comtypes
"""

import time
import cv2

from config_manager   import load_config, save_config
from camera_manager   import CameraManager, list_cameras, prompt_camera_selection
from motion_detector  import MotionDetector
from action_manager   import ActionManager
from controls         import adjust_sensitivity, change_resolution, manage_custom_apps
from roi              import (config_to_roi, roi_to_config,
                              select_roi_interactive, apply_roi_mask,
                              draw_roi_overlay, draw_roi_badge)
from logger_setup     import setup_logger
import ui_overlay as ui

logger = setup_logger()

WINDOW_NAME = "Privacy Guard — Live Feed"


class PrivacyGuardSystem:
    """
    Central controller that wires together:
      CameraManager + MotionDetector + ActionManager + UI
    """

    def __init__(self):
        self.config          = load_config()
        self.camera          = CameraManager(self.config)
        self.detector        = MotionDetector(self.config)
        self.actions         = ActionManager(self.config)
        self.start_time      = time.time()

        # FPS tracking
        self._fps_start      = time.time()
        self._fps_count      = 0
        self.current_fps     = 0.0

        # State flags
        self.running         = False
        self.motion_flash    = False          # Triggers red border flash
        self._flash_until    = 0.0

    # ──────────────────────────────────────────────────────────────────
    def _setup_camera(self, force_prompt: bool = False) -> bool:
        """Detect cameras, let user pick, initialise."""
        cameras = list_cameras()
        if not cameras:
            logger.error("No cameras found. Exiting.")
            return False

        index = self.config.get("camera_index")

        if index is None or force_prompt:
            index = prompt_camera_selection(cameras)
            self.config["camera_index"] = index
            save_config(self.config)

        if not self.camera.initialize(index):
            logger.warning("Failed with saved index — prompting again.")
            index = prompt_camera_selection(cameras)
            self.config["camera_index"] = index
            save_config(self.config)
            if not self.camera.initialize(index):
                logger.error("Camera init failed.")
                return False

        self.detector.reset_prev_frame()
        return True

    # ──────────────────────────────────────────────────────────────────
    def _update_fps(self):
        self._fps_count += 1
        elapsed = time.time() - self._fps_start
        if elapsed >= 1.0:
            self.current_fps = self._fps_count / elapsed
            self._fps_count  = 0
            self._fps_start  = time.time()

    # ──────────────────────────────────────────────────────────────────
    def _handle_key(self, key: int) -> str:
        """
        Process keyboard input.
        Returns action string: 'quit' | 'change_camera' | '' | ...
        """
        if key == ord('q'):
            return 'quit'

        if key == ord('c'):
            return 'change_camera'

        if key == ord('s'):
            # Sensitivity: pause stream briefly for CLI input
            cv2.destroyWindow(WINDOW_NAME)
            adjust_sensitivity(self.config)
            return 'reopen_window'

        if key == ord('r'):
            cv2.destroyWindow(WINDOW_NAME)
            change_resolution(self.camera, self.config)
            save_config(self.config)
            self.detector.reset_prev_frame()
            return 'reopen_window'

        if key == ord('t'):
            self.config["test_mode"] = not self.config.get("test_mode", False)
            state = "ON" if self.config["test_mode"] else "OFF"
            logger.info(f"Test mode: {state}")

        if key == ord('h'):
            self.config["show_camera_feed"] = not self.config.get("show_camera_feed", True)
            if not self.config["show_camera_feed"]:
                cv2.destroyWindow(WINDOW_NAME)
                logger.info("Camera feed hidden. Press 'h' in console to restore.")

        if key == ord('a'):
            # Custom app manager — pauses stream for CLI interaction
            cv2.destroyWindow(WINDOW_NAME)
            manage_custom_apps(self.config, save_fn=save_config)
            return 'reopen_window'

        if key == ord('u'):
            # Toggle alert URL on/off without editing config.json manually
            current = self.config.get("alert_url_enabled", True)
            self.config["alert_url_enabled"] = not current
            state = "ENABLED" if self.config["alert_url_enabled"] else "DISABLED"
            save_config(self.config)
            logger.info(f"Alert URL {state}")
            print(f"  Alert URL is now {state}")

        # ── ROI controls ──────────────────────────────────────────────
        if key == ord('z'):
            _, snap = self.camera.read_frame()
            if snap is not None:
                roi = select_roi_interactive(snap)
                if roi:
                    self.config["roi"] = roi_to_config(roi)
                    self.detector.reset_prev_frame()
                    save_config(self.config)
                    logger.info(f"ROI set: {roi}")
                    print(f"  ROI set to {roi}")
                else:
                    print("  ROI selection cancelled.")
            return 'reopen_window'

        if key == ord('x'):
            self.config["roi"] = None
            self.detector.reset_prev_frame()
            save_config(self.config)
            logger.info("ROI cleared — full frame detection.")
            print("  ROI cleared.")

        return ''

    # ──────────────────────────────────────────────────────────────────
    def _process_frame(self, frame):
        """Apply ROI mask, run detection + action, draw overlays."""
        roi        = config_to_roi(self.config)
        roi_masked = apply_roi_mask(frame, roi) if roi else None

        triggered, score, contours = self.detector.detect(
            frame, roi_masked=roi_masked
        )

        if triggered:
            logger.warning(f"MOTION DETECTED — score={score:.0f}")
            self.actions.execute_actions()
            self.actions.open_alert_url()
            self._flash_until = time.time() + 1.0

        now = time.time()

        # ── Draw overlays ──────────────────────────────────────────────
        test_mode = self.config.get("test_mode", False)
        show_feed = self.config.get("show_camera_feed", True)

        if show_feed:
            draw_roi_overlay(frame, roi)

            if test_mode:
                ui.draw_test_mode_contours(frame, contours)
            else:
                ui.draw_bounding_boxes(frame, contours)

            if now < self._flash_until:
                ui.draw_motion_flash(frame)

            ui.draw_status_panel(
                frame,
                motion_detected    = score >= self.config.get("motion_sensitivity", 1500),
                motion_score       = score,
                detection_count    = self.detector.detection_count,
                start_time         = self.start_time,
                resolution         = self.config.get("resolution", "640x480"),
                sensitivity        = self.config.get("motion_sensitivity", 1500),
                fps                = self.current_fps,
                cooldown_remaining = self.detector.cooldown_remaining(),
                roi_active         = roi is not None,
            )
            ui.draw_keybinds(frame)
            ui.draw_fps(frame, self.current_fps)
            draw_roi_badge(frame, roi)

        return frame



    # ──────────────────────────────────────────────────────────────────
    def run(self):
        """Main loop — entry point."""
        logger.info("=" * 50)
        logger.info("  Privacy Guard System  Starting Up")
        logger.info("=" * 50)

        if not self._setup_camera():
            return

        self.running = True
        logger.info("System active. Press 'h' in feed window for keybinds.")

        while self.running:
            ret, frame = self.camera.read_frame()

            if not ret or frame is None:
                logger.warning("Frame read failed — retrying...")
                time.sleep(0.05)
                continue

            self._update_fps()
            frame = self._process_frame(frame)

            show_feed = self.config.get("show_camera_feed", True)
            if show_feed:
                cv2.imshow(WINDOW_NAME, frame)

            # waitKey(1) — critical for low-latency loop
            key = cv2.waitKey(1) & 0xFF

            action = self._handle_key(key)
            if action == 'quit':
                break
            elif action == 'change_camera':
                self.camera.release()
                if not self._setup_camera(force_prompt=True):
                    break
            elif action == 'reopen_window':
                pass   # Window will re-appear on next imshow

        self._shutdown()

    # ──────────────────────────────────────────────────────────────────
    def _shutdown(self):
        logger.info("Shutting down Privacy Guard System...")
        self.running = False
        self.camera.release()
        cv2.destroyAllWindows()
        save_config(self.config)
        logger.info("Goodbye.")


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("""
╔══════════════════════════════════════════╗
║        PRIVACY GUARD SYSTEM v1.1         ║
║  Real-time Motion Detection & Protection ║
╚══════════════════════════════════════════╝
Keybinds (press in camera window):
  [Q] Quit        [C] Change camera
  [S] Sensitivity  [R] Resolution
  [T] Test mode   [H] Hide/show feed
  [A] Manage apps  [U] Toggle alert URL
""")
    system = PrivacyGuardSystem()
    system.run()

