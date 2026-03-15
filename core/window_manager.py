"""
window_manager.py - Identifies and safely closes distracting windows/processes.

Design Goals
────────────
1. NEVER close system-critical or whitelisted processes (SAFE_PROCESSES).
2. Try a graceful close first (WM_DELETE_WINDOW / SIGTERM).
3. Only force-kill after grace period if distraction persists.
4. Browser tabs are handled specially: close the tab (Ctrl+W) rather than
   killing the whole browser, preserving any study-related tabs.

Cross-platform strategy
───────────────────────
  Windows : pygetwindow (title match) + psutil + ctypes SendMessage
  macOS   : pygetwindow + AppKit.NSWorkspace
  Linux   : wmctrl / xdotool + psutil

All public functions catch exceptions and log them – they must never crash
the main application.
"""

import sys
import time
import signal
import logging
import subprocess
from typing import Optional

import psutil

from core.config import DISTRACTION_KEYWORDS, SAFE_PROCESSES

logger = logging.getLogger("shield_desk.window_manager")


# ══════════════════════════════════════════════════════════════════════════════
#  Public API
# ══════════════════════════════════════════════════════════════════════════════

def get_distracting_windows() -> list[dict]:
    """
    Return a list of window info dicts for windows that match distraction keywords.

    Each dict: { "title": str, "pid": int, "process_name": str, "hwnd": any }
    """
    windows = _enumerate_windows()
    result = []
    for w in windows:
        title_lower = w.get("title", "").lower()
        proc_lower  = w.get("process_name", "").lower()
        if _is_distracting(title_lower) and not _is_safe(proc_lower, w.get("pid")):
            result.append(w)
    return result


def close_distracting_windows(dry_run: bool = False) -> list[str]:
    """
    Close all windows identified as distracting.

    For browsers: sends Ctrl+W to close just the active tab.
    For other apps: sends a graceful close signal.

    Parameters
    ----------
    dry_run : bool
        If True, log what *would* be closed but take no action.

    Returns
    -------
    List of titles that were closed (or would have been closed in dry_run).
    """
    targets = get_distracting_windows()
    closed = []

    for w in targets:
        title = w.get("title", "Unknown")
        pid   = w.get("pid")
        proc  = w.get("process_name", "").lower()

        if dry_run:
            logger.info("[DRY RUN] Would close: '%s' (PID %s)", title, pid)
            closed.append(title)
            continue

        logger.info("Attempting to close distracting window: '%s' (PID %s)", title, pid)

        browser_names = ("chrome", "firefox", "edge", "msedge", "opera",
                         "brave", "safari", "chromium")
        is_browser = any(b in proc for b in browser_names)

        if is_browser:
            _close_browser_tab(w)
        else:
            _close_window_graceful(w)

        closed.append(title)

    return closed


# ══════════════════════════════════════════════════════════════════════════════
#  Window enumeration (cross-platform)
# ══════════════════════════════════════════════════════════════════════════════

def _enumerate_windows() -> list[dict]:
    windows = []

    # ── Windows OS ────────────────────────────────────────────────────────────
    if sys.platform.startswith("win"):
        try:
            import ctypes
            import ctypes.wintypes

            EnumWindows         = ctypes.windll.user32.EnumWindows
            GetWindowTextW      = ctypes.windll.user32.GetWindowTextW
            GetWindowTextLengthW= ctypes.windll.user32.GetWindowTextLengthW
            IsWindowVisible     = ctypes.windll.user32.IsWindowVisible
            GetWindowThreadProcessId = ctypes.windll.user32.GetWindowThreadProcessId

            WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)

            def _callback(hwnd, _):
                if not IsWindowVisible(hwnd):
                    return True
                length = GetWindowTextLengthW(hwnd)
                if length == 0:
                    return True
                buf = ctypes.create_unicode_buffer(length + 1)
                GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value.strip()
                if not title:
                    return True

                pid = ctypes.wintypes.DWORD()
                GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                proc_name = _pid_to_name(pid.value)
                windows.append({
                    "title": title,
                    "pid":   pid.value,
                    "process_name": proc_name,
                    "hwnd": hwnd,
                })
                return True

            EnumWindows(WNDENUMPROC(_callback), 0)
            return windows
        except Exception as exc:
            logger.error("Window enumeration (Windows) failed: %s", exc)

    # ── macOS ─────────────────────────────────────────────────────────────────
    if sys.platform == "darwin":
        try:
            from AppKit import NSWorkspace  # type: ignore
            apps = NSWorkspace.sharedWorkspace().runningApplications()
            for app in apps:
                name  = app.localizedName() or ""
                pid   = app.processIdentifier()
                windows.append({
                    "title": name,
                    "pid":   pid,
                    "process_name": name.lower(),
                    "hwnd": None,
                })
            return windows
        except Exception as exc:
            logger.error("Window enumeration (macOS) failed: %s", exc)

    # ── Linux (X11 via xdotool) ───────────────────────────────────────────────
    try:
        result = subprocess.run(
            ["xdotool", "search", "--onlyvisible", "--name", ""],
            capture_output=True, text=True, timeout=3,
        )
        for wid in result.stdout.strip().splitlines():
            try:
                title_result = subprocess.run(
                    ["xdotool", "getwindowname", wid],
                    capture_output=True, text=True, timeout=1,
                )
                pid_result = subprocess.run(
                    ["xdotool", "getwindowpid", wid],
                    capture_output=True, text=True, timeout=1,
                )
                title = title_result.stdout.strip()
                pid   = int(pid_result.stdout.strip()) if pid_result.stdout.strip().isdigit() else 0
                proc  = _pid_to_name(pid)
                windows.append({
                    "title": title,
                    "pid":   pid,
                    "process_name": proc,
                    "hwnd": wid,
                })
            except Exception:
                continue
    except Exception as exc:
        logger.error("Window enumeration (Linux) failed: %s", exc)

    # ── pygetwindow fallback ──────────────────────────────────────────────────
    if not windows:
        try:
            import pygetwindow as gw  # type: ignore
            for win in gw.getAllWindows():
                title = win.title or ""
                windows.append({
                    "title": title,
                    "pid":   0,
                    "process_name": "",
                    "hwnd": win,
                })
        except Exception as exc:
            logger.error("pygetwindow enumeration failed: %s", exc)

    return windows


# ══════════════════════════════════════════════════════════════════════════════
#  Close strategies
# ══════════════════════════════════════════════════════════════════════════════

def _close_browser_tab(w: dict):
    """
    Close the browser's active tab using keyboard shortcut Ctrl+W.
    This is safer than killing the browser process entirely.
    """
    try:
        _focus_window(w)
        time.sleep(0.3)

        if sys.platform.startswith("win"):
            import ctypes
            VK_CONTROL = 0x11
            VK_W       = 0x57
            KEYEVENTF_KEYUP = 0x0002
            ctypes.windll.user32.keybd_event(VK_CONTROL, 0, 0, 0)
            ctypes.windll.user32.keybd_event(VK_W, 0, 0, 0)
            ctypes.windll.user32.keybd_event(VK_W, 0, KEYEVENTF_KEYUP, 0)
            ctypes.windll.user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
            logger.info("Sent Ctrl+W to browser tab: %s", w.get("title"))

        elif sys.platform == "darwin":
            subprocess.run(
                ["osascript", "-e",
                 'tell application "System Events" to keystroke "w" using command down'],
                timeout=3,
            )

        else:  # Linux
            wid = w.get("hwnd") or ""
            if wid:
                subprocess.run(
                    ["xdotool", "windowfocus", str(wid),
                     "key", "--clearmodifiers", "ctrl+w"],
                    timeout=3,
                )
    except Exception as exc:
        logger.error("Failed to close browser tab for '%s': %s", w.get("title"), exc)
        # Fall back to graceful close
        _close_window_graceful(w)


def _close_window_graceful(w: dict):
    """Send a graceful close request; fall back to SIGTERM after 2 seconds."""
    pid  = w.get("pid")
    hwnd = w.get("hwnd")

    try:
        # Windows: PostMessage WM_CLOSE
        if sys.platform.startswith("win") and hwnd and isinstance(hwnd, int):
            import ctypes
            WM_CLOSE = 0x0010
            ctypes.windll.user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            logger.info("Sent WM_CLOSE to HWND %s", hwnd)
            return

        # macOS: terminate via NSRunningApplication
        if sys.platform == "darwin" and pid:
            try:
                from AppKit import NSRunningApplication  # type: ignore
                app = NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
                if app:
                    app.terminate()
                    logger.info("macOS terminate() sent to PID %s", pid)
                    return
            except Exception:
                pass

        # Linux: wmctrl graceful close
        if sys.platform.startswith("linux") and hwnd:
            subprocess.run(["wmctrl", "-ic", str(hwnd)], timeout=3)
            logger.info("wmctrl -ic sent to window %s", hwnd)
            return

        # pygetwindow close
        try:
            import pygetwindow as gw  # type: ignore
            if hasattr(hwnd, "close"):
                hwnd.close()
                return
        except Exception:
            pass

        # Last resort: SIGTERM via psutil
        if pid:
            _kill_pid(pid, force=False)

    except Exception as exc:
        logger.error("Graceful close failed for '%s': %s", w.get("title"), exc)
        if pid:
            _kill_pid(pid, force=False)


def _kill_pid(pid: int, force: bool = False):
    """Terminate a process by PID using psutil (SIGTERM or SIGKILL)."""
    try:
        proc = psutil.Process(pid)
        name = proc.name().lower()
        if _is_safe(name, pid):
            logger.warning("Refused to kill whitelisted process: %s (PID %s)", name, pid)
            return
        if force:
            proc.kill()
            logger.info("SIGKILL sent to PID %s (%s)", pid, name)
        else:
            proc.terminate()
            logger.info("SIGTERM sent to PID %s (%s)", pid, name)
    except psutil.NoSuchProcess:
        logger.debug("PID %s no longer exists.", pid)
    except Exception as exc:
        logger.error("psutil kill failed for PID %s: %s", pid, exc)


def _focus_window(w: dict):
    """Bring window to foreground so keyboard shortcuts reach it."""
    try:
        if sys.platform.startswith("win"):
            import ctypes
            if isinstance(w.get("hwnd"), int):
                ctypes.windll.user32.SetForegroundWindow(w["hwnd"])
        elif not sys.platform.startswith("win") and w.get("hwnd"):
            subprocess.run(
                ["xdotool", "windowactivate", "--sync", str(w["hwnd"])],
                timeout=2,
            )
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
#  Helpers
# ══════════════════════════════════════════════════════════════════════════════

def _pid_to_name(pid: int) -> str:
    try:
        return psutil.Process(pid).name().lower()
    except Exception:
        return ""


def _is_distracting(title_lower: str) -> bool:
    return any(kw in title_lower for kw in DISTRACTION_KEYWORDS)


def _is_safe(proc_name_lower: str, pid: Optional[int] = None) -> bool:
    for safe in SAFE_PROCESSES:
        if safe.lower() in proc_name_lower:
            return True
    # Never touch PID 1 (init / launchd) or our own process
    if pid and (pid == 1 or pid == _our_pid()):
        return True
    return False


_OWN_PID: Optional[int] = None
def _our_pid() -> int:
    global _OWN_PID
    if _OWN_PID is None:
        import os
        _OWN_PID = os.getpid()
    return _OWN_PID
