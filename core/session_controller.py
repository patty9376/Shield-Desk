"""
session_controller.py - The brain of Shield Desk.

Responsibilities
────────────────
• Runs a background thread that periodically captures the screen,
  calls the AI classifier, updates state, and dispatches callbacks.
• Implements the 2-minute distraction rule:
    - 0 s     : distraction first detected  → play audio alert
    - 120 s   : still distracted            → trigger warning popup callback
    - 180 s   : still distracted            → close distracting windows
• Emits events to the GUI via thread-safe callbacks (never touches Tk/Qt directly).
• Persists data to SQLite after each frame and on session end.

Thread Safety
─────────────
All shared state is protected by threading.Lock.
GUI callbacks are always called from the MAIN thread via a `callback_scheduler`
function (e.g., Tk's `root.after(0, fn)`) that the GUI passes at construction.
"""

import time
import threading
import logging
from datetime import datetime
from typing import Callable, Optional

from core.config import (
    CAPTURE_INTERVAL_SEC,
    CAPTURE_SCALE,
    AI_BACKEND,
    FOCUS_CONFIDENCE_THRESHOLD,
    DISTRACTION_WARNING_SEC,
    DISTRACTION_CLOSE_SEC,
    CONSECUTIVE_FOCUS_NEEDED,
)
from core import database
from core.screen_capture import grab_screen, get_active_window_title
from core.ai_classifier import load_model, classify_screen
from core.audio_alert import play_alert
from core.window_manager import close_distracting_windows

logger = logging.getLogger("shield_desk.session_controller")


class SessionController:
    """
    Manages a single focus session lifecycle.

    Parameters
    ----------
    on_status_update : fn(data: dict)
        Called every capture cycle with live stats for the dashboard.
    on_distraction_alert : fn(reason: str)
        Called on first distraction detection.
    on_warning_popup : fn(seconds_distracted: int, closed_titles: list)
        Called when the 2-minute threshold is reached.
    callback_scheduler : fn(callback: Callable)
        Schedules a callable on the GUI main thread (e.g., root.after(0, cb)).
    """

    def __init__(
        self,
        on_status_update:     Callable[[dict], None],
        on_distraction_alert: Callable[[str], None],
        on_warning_popup:     Callable[[int, list], None],
        callback_scheduler:   Callable[[Callable], None],
    ):
        self._on_status_update     = on_status_update
        self._on_distraction_alert = on_distraction_alert
        self._on_warning_popup     = on_warning_popup
        self._schedule             = callback_scheduler

        # ── Session state ──────────────────────────────────────────────────────
        self._lock            = threading.Lock()
        self._session_id: Optional[int] = None
        self._session_active  = False

        # Timing
        self._session_start:  Optional[float] = None
        self._total_focused_sec: int = 0
        self._last_frame_time: Optional[float] = None

        # Distraction tracking
        self._distraction_start: Optional[float] = None  # when current streak began
        self._consecutive_focused: int = 0
        self._total_distractions: int  = 0
        self._warning_shown: bool      = False
        self._closed_shown:  bool      = False
        self._last_label: str          = "focused"

        # Threads
        self._capture_thread: Optional[threading.Thread] = None
        self._model_ready = threading.Event()

    # ══════════════════════════════════════════════════════════════════════════
    #  Public interface
    # ══════════════════════════════════════════════════════════════════════════

    def start_session(self):
        with self._lock:
            if self._session_active:
                logger.warning("Session already active – ignoring start().")
                return
            self._session_active     = True
            self._session_start      = time.time()
            self._total_focused_sec  = 0
            self._total_distractions = 0
            self._distraction_start  = None
            self._consecutive_focused = 0
            self._warning_shown      = False
            self._closed_shown       = False
            self._last_label         = "focused"

        database.init_db()
        self._session_id = database.start_session()
        logger.info("Session %d started.", self._session_id)

        # Load model in background – capture loop waits for it
        loader = threading.Thread(target=self._load_model_bg, daemon=True)
        loader.start()

        self._capture_thread = threading.Thread(
            target=self._capture_loop, daemon=True
        )
        self._capture_thread.start()

    def stop_session(self):
        with self._lock:
            if not self._session_active:
                return
            self._session_active = False

        if self._session_id:
            database.end_session(
                self._session_id,
                self._total_focused_sec,
                self._total_distractions,
            )
        logger.info("Session %d ended.", self._session_id)
        self._session_id = None
        self._model_ready.clear()

    def is_active(self) -> bool:
        return self._session_active

    def get_current_stats(self) -> dict:
        now = time.time()
        with self._lock:
            elapsed = int(now - self._session_start) if self._session_start else 0
            dist_sec = 0
            if self._distraction_start:
                dist_sec = int(now - self._distraction_start)
        return {
            "elapsed_sec":          elapsed,
            "total_focused_sec":    self._total_focused_sec,
            "total_distractions":   self._total_distractions,
            "current_distracted_sec": dist_sec,
            "current_label":        self._last_label,
            "model_ready":          self._model_ready.is_set(),
        }

    # ══════════════════════════════════════════════════════════════════════════
    #  Background threads
    # ══════════════════════════════════════════════════════════════════════════

    def _load_model_bg(self):
        import time as _t
        t0 = _t.time()
        loaded = load_model(AI_BACKEND)
        elapsed = _t.time() - t0
        logger.info("Model ready (%s) in %.1f seconds.", loaded, elapsed)
        self._model_ready.set()

    def _capture_loop(self):
        """
        Main background loop.  Runs every CAPTURE_INTERVAL_SEC seconds.

        ┌──────────────────────────────────────────────────────────────────┐
        │  LOOP ITERATION                                                  │
        │  1. Grab screenshot + active window title                        │
        │  2. Send to AI classifier                                        │
        │  3. Update focused/distracted state                              │
        │  4. Apply 2-minute rule actions                                  │
        │  5. Persist to DB                                                │
        │  6. Push stats to GUI via scheduler                              │
        └──────────────────────────────────────────────────────────────────┘
        """
        logger.info("Capture loop started. Waiting for model …")
        self._model_ready.wait()   # Block until AI weights are loaded
        logger.info("Capture loop running every %ds.", CAPTURE_INTERVAL_SEC)

        while True:
            with self._lock:
                if not self._session_active:
                    break

            loop_start = time.time()

            try:
                self._run_frame()
            except Exception as exc:
                logger.error("Frame error: %s", exc, exc_info=True)

            # Sleep for remainder of interval
            elapsed = time.time() - loop_start
            sleep_time = max(0.1, CAPTURE_INTERVAL_SEC - elapsed)
            time.sleep(sleep_time)

        logger.info("Capture loop exited.")

    # ══════════════════════════════════════════════════════════════════════════
    #  Core frame logic
    # ══════════════════════════════════════════════════════════════════════════

    def _run_frame(self):
        now          = time.time()
        image        = grab_screen(scale=CAPTURE_SCALE)
        window_title = get_active_window_title()

        result = classify_screen(image, window_title)
        label      = result["label"]          # "focused" | "distracted"
        confidence = result["confidence"]
        reason     = result["reason"]

        logger.debug("Frame: label=%s conf=%.2f win='%s' reason=%s",
                     label, confidence, window_title, reason)

        # ── Update focused time ───────────────────────────────────────────────
        with self._lock:
            frame_delta = now - (self._last_frame_time or now)
            self._last_frame_time = now

            if label == "focused":
                self._total_focused_sec += int(frame_delta)
                self._consecutive_focused += 1

                if self._consecutive_focused >= CONSECUTIVE_FOCUS_NEEDED:
                    # Clear distraction streak
                    self._distraction_start = None
                    self._warning_shown     = False
                    self._closed_shown      = False
            else:
                self._consecutive_focused = 0
                if self._distraction_start is None:
                    self._distraction_start  = now
                    self._total_distractions += 1

            self._last_label = label
            distracted_sec = int(now - self._distraction_start) if self._distraction_start else 0

        # ── Actions based on distraction duration ────────────────────────────
        if label == "distracted":
            self._handle_distraction(
                distracted_sec, window_title, result, label, confidence
            )

        # ── Persist event ────────────────────────────────────────────────────
        if label == "distracted" and self._session_id:
            action = self._last_action_taken(distracted_sec)
            database.log_distraction(
                self._session_id, window_title, label, confidence, action
            )

        # ── Push stats to GUI ─────────────────────────────────────────────────
        stats = self.get_current_stats()
        stats["window_title"] = window_title
        stats["ai_reason"]    = reason
        self._schedule(lambda s=stats: self._on_status_update(s))

    def _handle_distraction(
        self, distracted_sec: int, window_title: str,
        result: dict, label: str, confidence: float
    ):
        """Apply the 2-minute rule escalation ladder."""

        # Level 1: First detection → audio alert
        if distracted_sec < CAPTURE_INTERVAL_SEC * 2:
            logger.info("DISTRACTION DETECTED: '%s' (%.0fs)", window_title, distracted_sec)
            play_alert()
            self._schedule(lambda r=result["reason"]: self._on_distraction_alert(r))

        # Level 2: 2-minute threshold → warning popup
        elif distracted_sec >= DISTRACTION_WARNING_SEC and not self._warning_shown:
            logger.warning("2-MINUTE THRESHOLD: closing distracting windows for '%s'",
                           window_title)
            with self._lock:
                self._warning_shown = True

            # Close windows (in a thread so the loop isn't blocked)
            def _close_and_notify():
                closed = close_distracting_windows(dry_run=False)
                self._schedule(
                    lambda c=closed, s=distracted_sec:
                        self._on_warning_popup(s, c)
                )
            threading.Thread(target=_close_and_notify, daemon=True).start()

        # Level 3: 3-minute threshold → force close (repeat every interval)
        elif distracted_sec >= DISTRACTION_CLOSE_SEC and not self._closed_shown:
            logger.warning("3-MINUTE THRESHOLD: force-closing '%s'", window_title)
            with self._lock:
                self._closed_shown = True
            threading.Thread(
                target=lambda: close_distracting_windows(dry_run=False),
                daemon=True,
            ).start()

    def _last_action_taken(self, distracted_sec: int) -> str:
        if distracted_sec >= DISTRACTION_CLOSE_SEC:
            return "closed_app"
        if distracted_sec >= DISTRACTION_WARNING_SEC:
            return "popup"
        return "alert"
