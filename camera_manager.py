"""
camera_manager.py
-----------------
Handles camera detection, selection, initialization, and resolution control.
Uses CAP_DSHOW backend (Windows) for ultra-low latency.
"""

import cv2
from logger_setup import setup_logger

logger = setup_logger()

# Try to import pygrabber for named camera listing (optional)
try:
    from pygrabber.dshow_graph import FilterGraph
    PYGRABBER_AVAILABLE = True
except ImportError:
    PYGRABBER_AVAILABLE = False
    logger.warning("pygrabber not available — camera names will not be shown.")

RESOLUTION_MAP = {
    "1": (320, 240),
    "2": (640, 480),
    "3": (1280, 720),
}

RESOLUTION_LABELS = {
    "1": "320x240 (fastest)",
    "2": "640x480 (balanced)",
    "3": "1280x720 (high quality)",
}


def list_cameras() -> list[dict]:
    """
    Detect all available cameras with index and name.
    Returns a list of dicts: [{"index": int, "name": str}, ...]
    """
    camera_names = []

    if PYGRABBER_AVAILABLE:
        try:
            graph = FilterGraph()
            camera_names = graph.get_input_devices()
        except Exception as e:
            logger.debug(f"pygrabber device list failed: {e}")

    available = []
    for i in range(8):  # Probe first 8 indices
        cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
        if cap.isOpened():
            name = camera_names[i] if i < len(camera_names) else f"Camera {i}"
            available.append({"index": i, "name": name})
            cap.release()

    return available


def prompt_camera_selection(cameras: list[dict]) -> int:
    """Print camera list and prompt user to pick one. Returns selected index."""
    if not cameras:
        logger.error("No cameras detected!")
        raise RuntimeError("No cameras detected. Check your webcam connection.")

    print("\n=== Available Cameras ===")
    for cam in cameras:
        print(f"  [{cam['index']}] {cam['name']}")
    print("=========================")

    while True:
        try:
            choice = int(input("Select camera index: ").strip())
            indices = [c["index"] for c in cameras]
            if choice in indices:
                return choice
            print(f"  Invalid choice. Pick from {indices}")
        except ValueError:
            print("  Please enter a number.")


class CameraManager:
    """Manages camera lifecycle: open, configure, read frames, change resolution."""

    def __init__(self, config: dict):
        self.config = config
        self.cap: cv2.VideoCapture | None = None
        self.current_index: int = -1
        self.width: int = 640
        self.height: int = 480
        self.last_latency_ms: float = 0.0   # Camera grab+retrieve round-trip (ms)

    # ------------------------------------------------------------------
    def initialize(self, camera_index: int) -> bool:
        """Open and configure the camera. Returns True on success."""
        self.release()

        logger.info(f"Opening camera index {camera_index} ...")
        cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)

        if not cap.isOpened():
            logger.error(f"Failed to open camera {camera_index}")
            return False

        # Parse resolution from config string like "640x480"
        try:
            w, h = [int(v) for v in self.config.get("resolution", "640x480").split("x")]
        except ValueError:
            w, h = 640, 480

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        cap.set(cv2.CAP_PROP_FPS, 30)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)   # Critical for low latency

        self.width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.cap = cap
        self.current_index = camera_index

        # Warm up: discard first 5 frames
        for _ in range(5):
            cap.read()

        logger.info(f"Camera {camera_index} ready — {self.width}x{self.height} @ 30fps")
        return True

    # ------------------------------------------------------------------
    def read_frame(self):
        """
        Grab the LATEST frame (no buffering).
        Measures and stores grab+retrieve latency in self.last_latency_ms.
        Returns (True, frame) or (False, None).
        """
        import time as _time
        if self.cap is None or not self.cap.isOpened():
            return False, None

        # Time the full grab+retrieve cycle — this IS the camera latency
        t0 = _time.perf_counter()
        self.cap.grab()
        ret, frame = self.cap.retrieve()
        self.last_latency_ms = (_time.perf_counter() - t0) * 1000.0
        return ret, frame

    # ------------------------------------------------------------------
    def set_resolution(self, choice: str) -> bool:
        """Apply a preset resolution. choice: '1', '2', or '3'."""
        if choice not in RESOLUTION_MAP:
            print(f"  Invalid choice. Options: {list(RESOLUTION_MAP.keys())}")
            return False

        w, h = RESOLUTION_MAP[choice]
        if self.cap and self.cap.isOpened():
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
            self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        self.config["resolution"] = f"{w}x{h}"
        logger.info(f"Resolution changed to {self.width}x{self.height}")
        return True

    # ------------------------------------------------------------------
    def release(self):
        """Release camera resource."""
        if self.cap:
            self.cap.release()
            self.cap = None
            logger.info("Camera released.")

    # ------------------------------------------------------------------
    @property
    def is_open(self) -> bool:
        return self.cap is not None and self.cap.isOpened()
