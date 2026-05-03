"""
action_manager.py
-----------------
Handles process detection, window minimization, and force-close logic
when motion is detected.

Uses:
  psutil    — process enumeration
  pygetwindow — window handle + minimize
"""

import psutil
import time
import webbrowser
import subprocess
import ctypes
import ctypes.wintypes
from logger_setup import setup_logger

logger = setup_logger()

# Optional: pygetwindow for minimize support
try:
    import pygetwindow as gw
    PYGETWINDOW_AVAILABLE = True
except ImportError:
    PYGETWINDOW_AVAILABLE = False
    logger.warning("pygetwindow not available — minimize will be skipped.")


class ActionManager:
    """
    Executes protection actions when motion is detected:
      • force_close_list    → terminate process immediately
      • target_applications → minimize window
      • protected_processes → never touch
    After actions, optionally opens an alert URL in the default browser.
    """

    def __init__(self, config: dict):
        self.config = config

    # ------------------------------------------------------------------
    def _normalize(self, name: str) -> str:
        return name.lower().strip()

    # ------------------------------------------------------------------
    def _is_protected(self, proc_name: str) -> bool:
        protected = [self._normalize(p) for p in self.config.get("protected_processes", [])]
        return self._normalize(proc_name) in protected

    def _is_force_close(self, proc_name: str) -> bool:
        force_list = [self._normalize(p) for p in self.config.get("force_close_list", [])]
        return self._normalize(proc_name) in force_list

    def _is_target(self, proc_name: str) -> bool:
        targets = [self._normalize(p) for p in self.config.get("target_applications", [])]
        return self._normalize(proc_name) in targets

    # ------------------------------------------------------------------
    def _minimize_by_name(self, proc_name: str):
        """Attempt to minimize all windows matching process name."""
        if not PYGETWINDOW_AVAILABLE:
            return

        # Strip .exe for title matching
        base = proc_name.replace(".exe", "").lower()

        try:
            windows = gw.getAllWindows()
            for win in windows:
                if base in win.title.lower() and win.isVisible:
                    try:
                        win.minimize()
                        logger.info(f"  Minimized window: '{win.title}'")
                    except Exception as e:
                        logger.debug(f"  Could not minimize '{win.title}': {e}")
        except Exception as e:
            logger.debug(f"  Window enumeration failed for {proc_name}: {e}")

    # ------------------------------------------------------------------
    def _terminate_process(self, proc: psutil.Process, proc_name: str):
        """
        NUCLEAR KILL — uses every available method to guarantee termination.

        Layer 1: Kill all child processes first (prevents respawn)
        Layer 2: psutil .kill() (SIGKILL equivalent)
        Layer 3: taskkill /F /T via subprocess (Windows native, bypasses ACL)
        Layer 4: Win32 TerminateProcess via ctypes (hardest possible kill)

        All layers fire without delay — no waiting, no mercy.
        """
        pid = proc.pid
        logger.info(f"  KILL [{proc_name}] PID={pid} — launching nuclear kill")

        # -- Layer 1: Kill children first --------------------------------
        try:
            children = proc.children(recursive=True)
            for child in children:
                try:
                    child.kill()
                    logger.debug(f"    Killed child PID={child.pid}")
                except Exception:
                    pass
        except Exception:
            pass

        # -- Layer 2: psutil SIGKILL ------------------------------------
        try:
            proc.kill()
        except Exception as e:
            logger.debug(f"    psutil.kill failed: {e}")

        # -- Layer 3: taskkill /F /T (Windows built-in, most reliable) --
        try:
            subprocess.Popen(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except Exception as e:
            logger.debug(f"    taskkill failed: {e}")

        # -- Layer 4: Win32 TerminateProcess via ctypes ------------------
        try:
            PROCESS_TERMINATE = 0x0001
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.OpenProcess(PROCESS_TERMINATE, False, pid)
            if handle:
                kernel32.TerminateProcess(handle, 1)
                kernel32.CloseHandle(handle)
        except Exception as e:
            logger.debug(f"    ctypes TerminateProcess failed: {e}")

        # -- Also kill by name as final sweep ---------------------------
        try:
            subprocess.Popen(
                ["taskkill", "/F", "/T", "/IM", proc_name],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except Exception:
            pass

        logger.info(f"  KILLED: {proc_name} (PID {pid}) — all layers fired")

    # ------------------------------------------------------------------
    def execute_actions(self) -> dict:
        """
        Iterate all running processes and apply configured actions.
        Returns summary: {closed: [...], minimized: [...], skipped: int}
        """
        summary = {"closed": [], "minimized": [], "skipped": 0}

        for proc in psutil.process_iter(["name", "pid"]):
            try:
                proc_name = proc.info["name"] or ""
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

            if self._is_protected(proc_name):
                summary["skipped"] += 1
                continue

            if self._is_force_close(proc_name):
                logger.info(f"ACTION → Force-close: {proc_name}")
                self._terminate_process(proc, proc_name)
                summary["closed"].append(proc_name)

            elif self._is_target(proc_name):
                logger.info(f"ACTION → Minimize: {proc_name}")
                self._minimize_by_name(proc_name)
                summary["minimized"].append(proc_name)

        if summary["closed"] or summary["minimized"]:
            logger.info(
                f"Action summary — Closed: {summary['closed']} | "
                f"Minimized: {summary['minimized']}"
            )
        return summary

    # ------------------------------------------------------------------
    def open_alert_url(self):
        """
        Open the configured alert_url specifically in Microsoft Edge.
        A brief sleep ensures apps are fully closed/minimized first.
        Does nothing if alert_url is empty or disabled.
        """
        url: str = self.config.get("alert_url", "").strip()
        if not url:
            return
        if not self.config.get("alert_url_enabled", True):
            logger.info("Alert URL is disabled — skipping.")
            return

        # Small delay so force-closed apps don't steal focus
        time.sleep(0.8)
        logger.info(f"Opening alert URL in Microsoft Edge: {url}")
        try:
            subprocess.Popen(["start", "msedge", url], shell=True)
        except Exception as e:
            logger.error(f"Failed to open alert URL in Edge: {e}")
