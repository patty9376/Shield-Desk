"""
screen_capture.py - Captures the primary monitor screenshot using `mss`.

Why mss?
  • Pure Python, cross-platform (Win/Mac/Linux)
  • Much faster than PIL.ImageGrab (no GDI round-trip on Windows)
  • Returns a numpy array directly – no disk I/O required

Usage:
    from core.screen_capture import grab_screen
    img_pil = grab_screen()          # returns PIL.Image
"""

import logging
import numpy as np
from PIL import Image

logger = logging.getLogger("shield_desk.screen_capture")

# Import mss lazily so the rest of the app still loads if mss isn't installed yet
try:
    import mss
    _MSS_AVAILABLE = True
except ImportError:
    _MSS_AVAILABLE = False
    logger.warning("mss not installed. Screen capture will return a placeholder image.")


def grab_screen(scale: float = 0.5) -> Image.Image:
    """
    Capture the primary monitor and return a downscaled PIL.Image (RGB).

    Parameters
    ----------
    scale : float
        Downscale factor applied before returning (default 0.5 → half resolution).
        Smaller images = faster AI inference with negligible accuracy loss.

    Returns
    -------
    PIL.Image  (RGB mode)
    """
    if not _MSS_AVAILABLE:
        # Return a small blank placeholder during development / testing
        return Image.new("RGB", (320, 240), color=(30, 30, 30))

    try:
        with mss.mss() as sct:
            # monitor index 1 = primary monitor; 0 = all monitors combined
            monitor = sct.monitors[1]
            raw = sct.grab(monitor)
            # mss returns BGRA; convert to RGB via numpy
            img_np = np.array(raw)[:, :, :3][..., ::-1]   # BGRA → RGB
            img = Image.fromarray(img_np, "RGB")

        if scale != 1.0:
            new_w = int(img.width * scale)
            new_h = int(img.height * scale)
            img = img.resize((new_w, new_h), Image.LANCZOS)

        return img

    except Exception as exc:
        logger.error("Screen capture failed: %s", exc)
        return Image.new("RGB", (320, 240), color=(30, 30, 30))


def get_active_window_title() -> str:
    """
    Return the title of the currently focused window.
    Cross-platform fallback chain: pygetwindow → Xlib → fallback string.
    """
    import sys

    # ── Windows ───────────────────────────────────────────────────────────────
    if sys.platform.startswith("win"):
        try:
            import ctypes
            hwnd = ctypes.windll.user32.GetForegroundWindow()
            length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(length + 1)
            ctypes.windll.user32.GetWindowTextW(hwnd, buf, length + 1)
            return buf.value or "Unknown"
        except Exception:
            pass

    # ── macOS ─────────────────────────────────────────────────────────────────
    if sys.platform == "darwin":
        try:
            from AppKit import NSWorkspace  # type: ignore
            app = NSWorkspace.sharedWorkspace().frontmostApplication()
            return app.localizedName() or "Unknown"
        except Exception:
            pass

    # ── Linux (X11) ───────────────────────────────────────────────────────────
    try:
        import subprocess
        result = subprocess.run(
            ["xdotool", "getactivewindow", "getwindowname"],
            capture_output=True, text=True, timeout=1,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass

    # ── pygetwindow fallback (Windows only, but try anyway) ───────────────────
    try:
        import pygetwindow as gw  # type: ignore
        wins = gw.getActiveWindow()
        if wins:
            return wins.title
    except Exception:
        pass

    return "Unknown"
