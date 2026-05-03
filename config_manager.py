"""
config_manager.py
-----------------
Load and save the JSON configuration file.
Merges loaded values with safe defaults so missing keys never crash the system.
"""

import json
import os
from logger_setup import setup_logger

logger = setup_logger()

CONFIG_PATH = "config.json"

DEFAULTS: dict = {
    "camera_index": None,
    "motion_sensitivity": 4,
    "cooldown": 5,
    "resolution": "640x480",
    "show_camera_feed": True,
    "test_mode": False,
    "alert_url": "https://www.youtube.com/watch?v=_j5IMd5oc9s",
    "alert_url_enabled": True,
    "protected_processes": [
        "explorer.exe", "winlogon.exe", "csrss.exe",
        "wininit.exe", "services.exe", "lsass.exe",
        "dwm.exe", "svchost.exe", "system", "registry",
        "python.exe", "pythonw.exe", "privacy_guard.py"
    ],
    "target_applications": [
        "chrome.exe", "firefox.exe", "msedge.exe", "notepad.exe",
        "calc.exe", "mspaint.exe", "winword.exe", "excel.exe",
        "powerpnt.exe", "outlook.exe", "teams.exe", "discord.exe",
        "spotify.exe", "vlc.exe", "steam.exe", "code.exe",
        "whatsapp.exe", "telegram.exe", "zoom.exe", "brave.exe"
    ],
    "force_close_list": [
        "brave.exe", "iw5sp.exe", "AC4BFSP.exe"
    ],
}


def load_config(path: str = CONFIG_PATH) -> dict:
    """Load config from JSON file and merge with defaults."""
    config = DEFAULTS.copy()

    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            config.update(loaded)
            logger.info(f"Config loaded from {path}")
        except (json.JSONDecodeError, OSError) as e:
            logger.warning(f"Could not load config ({e}). Using defaults.")
    else:
        logger.info(f"Config file not found at '{path}'. Using defaults.")
        save_config(config, path)   # Write defaults for first run

    return config


def save_config(config: dict, path: str = CONFIG_PATH):
    """Persist current config back to JSON file."""
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4)
        logger.debug(f"Config saved to {path}")
    except OSError as e:
        logger.error(f"Failed to save config: {e}")
