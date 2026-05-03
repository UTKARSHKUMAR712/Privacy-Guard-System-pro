"""
controls.py
-----------
Interactive keyboard-driven control functions for sensitivity, resolution,
alert URL, and custom app management.
Called from the main loop via keyboard shortcuts.
"""

import os
from camera_manager import RESOLUTION_MAP, RESOLUTION_LABELS
from logger_setup import setup_logger

logger = setup_logger()


SENSITIVITY_GUIDE = """
  Sensitivity scale: 1 (hair-trigger) -> 10 (needs big movement)

  1  - extremely sensitive  blur=3x3   catches finger twitch / pixel flicker
  2  - very high            blur=5x5
  3  - high                 blur=7x7
  4  - default (balanced)   blur=9x9   recommended for most use-cases
  5  - medium               blur=11x11
  6  - medium-low           blur=13x13
  7  - low                  blur=15x15
  8  - requires clear motion blur=17x17
  9  - requires big motion   blur=19x19
  10 - almost never fires   blur=21x21 only large body movement
"""


def adjust_sensitivity(config: dict) -> int:
    """Interactive prompt to update motion_sensitivity in config."""
    current = config.get("motion_sensitivity", 4)
    # Remap legacy large values for display
    if current > 10:
        current = max(1, min(10, round(current / 500)))
    print(f"\nSensitivity Control")
    print(f"  Current sensitivity: {current}")
    print(SENSITIVITY_GUIDE)

    while True:
        raw = input("  Enter new sensitivity (1-10) or Enter to cancel: ").strip()
        if not raw:
            print("  Cancelled.")
            return current
        try:
            value = int(raw)
            if 1 <= value <= 10:
                config["motion_sensitivity"] = value
                logger.info(f"Sensitivity updated -> {value}")
                print(f"  OK Sensitivity set to {value}")
                return value
            print("  Please enter a value between 1 and 10.")
        except ValueError:
            print("  Not a valid number.")


def change_resolution(camera_manager, config: dict) -> bool:
    """Interactive prompt to change camera resolution."""
    print("\nResolution / Quality")
    for key, label in RESOLUTION_LABELS.items():
        print(f"  {key} -> {label}")

    while True:
        raw = input("  Select option (1/2/3) or Enter to cancel: ").strip()
        if not raw:
            print("  Cancelled.")
            return False
        if raw in RESOLUTION_MAP:
            success = camera_manager.set_resolution(raw)
            if success:
                print(f"  OK Resolution changed to {config['resolution']}")
            return success
        print("  Invalid option. Choose 1, 2, or 3.")


def manage_custom_apps(config: dict, save_fn=None) -> None:
    """
    Add or remove custom apps from target_applications / force_close_list.

    When adding:
      1. Friendly display name  (e.g. Red Dead Redemption 2)
      2. exe name OR full path  (e.g. RDR2.exe  OR  C:\\...\\RDR2.exe)
      3. Action type: [T]arget (minimize) or [F]orce-close (kill)

    Full paths stored in custom_app_entries for precise proc.exe() matching.
    """
    targets: list       = config.setdefault("target_applications", [])
    force_list: list    = config.setdefault("force_close_list", [])
    entries: list[dict] = config.setdefault("custom_app_entries", [])

    # ── Display ──────────────────────────────────────────────────────────
    print("\nApp Manager")

    print("\n  Built-in target apps (minimize on motion):")
    builtin_targets = [t for t in targets
                       if t.lower() not in [e["exe"].lower() for e in entries]]
    for i, app in enumerate(builtin_targets, 1):
        print(f"    {i:2d}. {app}")

    print("\n  Force-close apps (killed immediately on motion):")
    builtin_force = [f for f in force_list
                     if f.lower() not in [e["exe"].lower() for e in entries
                                          if e.get("action") == "force"]]
    for i, app in enumerate(builtin_force, 1):
        print(f"    {i:2d}. {app}")

    print("\n  Custom / path-aware apps:")
    if entries:
        for i, e in enumerate(entries, 1):
            action_tag = "[FORCE-CLOSE]" if e.get("action") == "force" else "[minimize]"
            path_str   = f"\n       path: {e['path']}" if e.get("path") else ""
            print(f"    {i:2d}. {action_tag}  {e['name']}  ({e['exe']}){path_str}")
    else:
        print("    (none yet)")

    print("\n  Options:  [A] Add   [R] Remove   [Enter] Cancel")
    choice = input("  Your choice: ").strip().upper()

    # ── ADD ──────────────────────────────────────────────────────────────
    if choice == "A":
        # 1. Display name
        display_name = input(
            "  App display name (e.g. Red Dead Redemption 2): "
        ).strip()
        if not display_name:
            print("  Cancelled.")
            return

        # 2. exe or full path
        print("  Enter the .exe name  OR  paste the full path:")
        print(r"  e.g. RDR2.exe  OR  C:\Program Files (x86)\Steam\...\RDR2.exe")
        raw_path = input("  Exe / Path: ").strip().strip('"')
        if not raw_path:
            print("  Cancelled.")
            return

        if os.sep in raw_path or "/" in raw_path:
            exe_name  = os.path.basename(raw_path).lower()
            full_path = raw_path
        else:
            exe_name  = raw_path.lower()
            full_path = ""

        if not exe_name.endswith(".exe"):
            exe_name += ".exe"

        # 3. Action type
        print("  What should happen when motion is detected?")
        print("    [T] Target  — minimize window  (default)")
        print("    [F] Force   — kill process immediately")
        act_raw = input("  Action [T/F]: ").strip().upper()
        action = "force" if act_raw == "F" else "target"

        # Duplicate check
        all_exes = [t.lower() for t in targets] + [f.lower() for f in force_list]
        if exe_name in all_exes:
            print(f"  '{exe_name}' is already registered.")
            # Update path if missing
            for e in entries:
                if e["exe"].lower() == exe_name and not e.get("path") and full_path:
                    e["path"] = full_path
                    print(f"  Updated path for '{exe_name}'.")
                    if save_fn:
                        save_fn(config)
            return

        # Register
        if action == "force":
            force_list.append(exe_name)
        else:
            targets.append(exe_name)

        entries.append({
            "name":   display_name,
            "exe":    exe_name,
            "path":   full_path,
            "action": action,
        })

        logger.info(
            f"Custom app added -> name='{display_name}'  exe='{exe_name}'"
            f"  action={action}" + (f"  path='{full_path}'" if full_path else "")
        )
        tag = "force-close" if action == "force" else "minimize"
        print(f"  OK '{display_name}' ({exe_name}) added as [{tag}].")

    # ── REMOVE ───────────────────────────────────────────────────────────
    elif choice == "R":
        if not entries:
            print("  No custom apps to remove. Edit config.json for built-ins.")
            return

        raw = input("  Enter number from Custom list or exe name: ").strip()
        if not raw:
            print("  Cancelled.")
            return

        def _do_remove(entry: dict):
            exe_lower = entry["exe"].lower()
            entries.remove(entry)
            targets[:]    = [t for t in targets    if t.lower() != exe_lower]
            force_list[:] = [f for f in force_list if f.lower() != exe_lower]
            logger.info(f"Custom app removed: {entry['name']} ({exe_lower})")
            print(f"  OK '{entry['name']}' ({exe_lower}) removed.")

        if raw.isdigit():
            idx = int(raw) - 1
            if 0 <= idx < len(entries):
                _do_remove(entries[idx])
            else:
                print("  Invalid number.")
        else:
            if not raw.endswith(".exe"):
                raw += ".exe"
            matched = [e for e in entries if e["exe"].lower() == raw.lower()]
            if matched:
                _do_remove(matched[0])
            else:
                print(f"  '{raw}' not found in custom list.")
    else:
        print("  Cancelled.")
        return

    if save_fn:
        save_fn(config)
