"""
audio_alert.py - Cross-platform audio alerts for Shield Desk.

Priority chain
──────────────
1. Play the WAV file at ALERT_SOUND path (if it exists) via pygame.mixer
2. Generate a synthetic beep via pygame.sndarray
3. Platform beep fallbacks (winsound / macOS say / Linux paplay/beep)
4. Silent fail with log warning – never crash the main app

All functions are non-blocking: they launch the sound in a daemon thread.
"""

import logging
import threading
import sys
import os

from core.config import ALERT_SOUND, ALERT_FREQUENCY_HZ, ALERT_DURATION_MS

logger = logging.getLogger("shield_desk.audio_alert")

_pygame_ok = False

def _init_pygame():
    global _pygame_ok
    if _pygame_ok:
        return True
    try:
        import pygame
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        _pygame_ok = True
        logger.debug("pygame.mixer initialised.")
    except Exception as exc:
        logger.warning("pygame.mixer init failed: %s", exc)
    return _pygame_ok


def play_alert():
    """Trigger the distraction alert sound (non-blocking)."""
    thread = threading.Thread(target=_play_impl, daemon=True)
    thread.start()


def _play_impl():
    # ── Option 1: WAV file via pygame ─────────────────────────────────────────
    if os.path.isfile(ALERT_SOUND) and _init_pygame():
        try:
            import pygame
            sound = pygame.mixer.Sound(ALERT_SOUND)
            sound.play()
            # Block this daemon thread until sound finishes
            while pygame.mixer.get_busy():
                import time; time.sleep(0.05)
            return
        except Exception as exc:
            logger.warning("pygame WAV playback failed: %s", exc)

    # ── Option 2: Synthetic beep via pygame.sndarray ──────────────────────────
    if _init_pygame():
        try:
            import pygame
            import numpy as np

            sample_rate = 44100
            duration_s  = ALERT_DURATION_MS / 1000.0
            t = np.linspace(0, duration_s, int(sample_rate * duration_s), endpoint=False)
            mono = (np.sin(2 * np.pi * ALERT_FREQUENCY_HZ * t) * 32767).astype(np.int16)
            # Stereo: duplicate mono channel into (samples, 2)
            stereo = np.column_stack([mono, mono])
            sound = pygame.sndarray.make_sound(stereo)
            sound.play()
            while pygame.mixer.get_busy():
                import time; time.sleep(0.05)
            return
        except Exception as exc:
            logger.warning("pygame sndarray beep failed: %s", exc)

    # ── Option 3: Platform-native beeps ───────────────────────────────────────
    _platform_beep()


def _platform_beep():
    try:
        if sys.platform.startswith("win"):
            import winsound
            winsound.Beep(ALERT_FREQUENCY_HZ, ALERT_DURATION_MS)

        elif sys.platform == "darwin":
            import subprocess
            subprocess.run(["afplay", "/System/Library/Sounds/Basso.aiff"],
                           timeout=3, capture_output=True)

        else:  # Linux
            # Try paplay with a system sound
            import subprocess
            sounds = [
                "/usr/share/sounds/alsa/Front_Center.wav",
                "/usr/share/sounds/freedesktop/stereo/bell.oga",
            ]
            for s in sounds:
                if os.path.isfile(s):
                    subprocess.run(["paplay", s], timeout=3, capture_output=True)
                    return
            # Final fallback: terminal bell
            print("\a", end="", flush=True)

    except Exception as exc:
        logger.warning("Platform beep failed: %s", exc)
