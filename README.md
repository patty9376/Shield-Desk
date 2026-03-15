# 🛡 Shield Desk — Offline AI Study Focus Tracker

A completely offline, AI-powered desktop application that monitors your screen,
tracks focus time, and intervenes when you get distracted — all without sending
a single byte to the cloud.

---

## Table of Contents

1. [System Architecture](#1-system-architecture)
2. [Tech Stack Deep Dive](#2-tech-stack-deep-dive)
3. [Project Structure](#3-project-structure)
4. [Installation](#4-installation)
5. [Running Shield Desk](#5-running-shield-desk)
6. [The Distraction Logic Loop (2-Minute Rule)](#6-the-distraction-logic-loop)
7. [How All Modules Connect](#7-how-all-modules-connect)
8. [Configuring Shield Desk](#8-configuring-shield-desk)
9. [Choosing Your AI Backend](#9-choosing-your-ai-backend)
10. [Cross-Platform Window Closing](#10-cross-platform-window-closing)
11. [Extending Shield Desk](#11-extending-shield-desk)

---

## 1. System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         MAIN THREAD (Tkinter GUI)                           │
│  app.py                                                                     │
│  ┌────────────┐  start/stop   ┌───────────────────────────────────────┐    │
│  │ Dashboard  │ ─────────────▶│        SessionController              │    │
│  │ Sidebar    │               │  (orchestrates all background work)   │    │
│  │ Stats      │◀── callbacks ─│                                       │    │
│  └────────────┘  (after_idle) └───────────────────────────────────────┘    │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ spawns
          ┌────────────────────────────┼────────────────────────────┐
          ▼                            ▼                            ▼
  ┌───────────────┐          ┌──────────────────┐        ┌──────────────────┐
  │  Model Loader │          │  Capture Loop    │        │  Window Closer   │
  │  Thread       │          │  Thread          │        │  Thread          │
  │               │          │  (every 15s)     │        │  (on demand)     │
  │  Loads AI     │          │  1. grab_screen()│        │  close_windows() │
  │  weights once │ signals  │  2. classify()   │        │                  │
  │  → sets Event │─────────▶│  3. update state │        └──────────────────┘
  └───────────────┘ ready    │  4. DB write     │
                             │  5. GUI callback │
                             └──────────────────┘
                                       │
                    ┌──────────────────┼──────────────────┐
                    ▼                  ▼                   ▼
           ┌──────────────┐  ┌──────────────────┐  ┌────────────────┐
           │ screen_       │  │  ai_classifier   │  │  audio_alert   │
           │ capture.py   │  │  .py             │  │  .py           │
           │  mss + PIL   │  │  Moondream2 /    │  │  pygame /      │
           └──────────────┘  │  Florence-2 /    │  │  winsound      │
                             │  Mock            │  └────────────────┘
                             └──────────────────┘
                                       │
                             ┌──────────────────┐
                             │  window_manager  │
                             │  .py             │
                             │  psutil +        │
                             │  pygetwindow +   │
                             │  ctypes/xdotool  │
                             └──────────────────┘
```

### Thread Safety Model

The GUI runs entirely on the **main thread** (Tkinter requirement).
All analysis work runs on **daemon background threads** so they auto-stop
when the app exits. Communication back to the GUI uses Tk's `root.after_idle(fn)`,
which queues a callback onto the main event loop — the only safe way to update
Tk widgets from a background thread.

Shared mutable state inside `SessionController` is protected by a single
`threading.Lock`.

---

## 2. Tech Stack Deep Dive

| Layer | Library | Why This Choice |
|---|---|---|
| **GUI** | `tkinter` + `customtkinter` | Ships with Python; no install on Win/Mac. customtkinter adds modern dark-theme widgets. |
| **Screen Capture** | `mss` | 5–10× faster than `PIL.ImageGrab`. Direct numpy array output. No disk I/O. |
| **AI Vision (primary)** | `Moondream2` via HuggingFace | ~1.8 GB, runs on CPU in <2s per frame. Accepts a VQA prompt like "Is this person studying?" |
| **AI Vision (alt)** | `Florence-2-base` via HuggingFace | ~700 MB, image captioning-based. Lighter but needs caption→label post-processing. |
| **AI Vision (fallback)** | Keyword + colour heuristic | Zero dependencies. Useful for testing without downloading weights. |
| **Window Management** | `psutil` + `ctypes` + `pygetwindow` + `xdotool` | psutil for PID/process name lookup; ctypes for Win32 API (WM_CLOSE); xdotool for X11 Linux. |
| **Audio** | `pygame.mixer` → `winsound` → `afplay` | Layered fallback ensures sound works on all OSes. |
| **Database** | `sqlite3` (stdlib) | Zero-dependency persistence. Works offline. Stores sessions + events. |

### Why Moondream2?

Moondream2 is a **1.86B parameter vision-language model** specifically
designed to run on consumer CPUs. It supports Visual Question Answering (VQA):

```python
enc_image = model.encode_image(pil_image)
answer = model.query(enc_image, "Is this person studying? Answer yes or no.")["answer"]
```

On a modern CPU (no GPU), inference takes **1–3 seconds** per screenshot —
perfectly acceptable given our 15-second capture interval.

**Model is downloaded ONCE and cached in `~/.cache/huggingface/`.
After that it works completely offline.**

---

## 3. Project Structure

```
shield_desk/
├── main.py                  # Entry point
├── download_model.py        # One-time model download script
├── requirements.txt
│
├── core/
│   ├── config.py            # All tunable constants
│   ├── database.py          # SQLite layer (sessions + events)
│   ├── screen_capture.py    # mss screenshot + active window title
│   ├── ai_classifier.py     # Moondream / Florence-2 / Mock inference
│   ├── audio_alert.py       # Cross-platform sound alerts
│   ├── window_manager.py    # Enumerate + close distracting windows
│   └── session_controller.py# Main logic loop + 2-minute rule
│
├── ui/
│   └── app.py               # Tkinter dashboard GUI
│
├── data/                    # Auto-created at runtime
│   ├── shield_desk.db       # SQLite database
│   └── shield_desk.log      # Application log
│
├── models/                  # (Optional) local model storage
└── assets/
    └── alert.wav            # (Optional) custom alert sound
```

---

## 4. Installation

### Prerequisites

- Python 3.10+ (3.12 recommended)
- pip

### Step 1 — Clone / download the project

```bash
git clone https://github.com/yourname/shield-desk.git
cd shield-desk
```

### Step 2 — Install dependencies

```bash
pip install -r requirements.txt
```

**Linux only** — install system packages for window management:

```bash
sudo apt install python3-tk xdotool wmctrl
```

**macOS only** — for native window management:

```bash
pip install pyobjc-framework-AppKit
```

### Step 3 — Download the AI model (once, requires internet)

```bash
# Recommended: Moondream2 (~1.8 GB)
python download_model.py

# Alternative: Florence-2 (~700 MB)
python download_model.py --backend florence2
```

After this step, the model is cached locally and Shield Desk works **100% offline**.

---

## 5. Running Shield Desk

```bash
python main.py
```

The GUI launches. Click **▶ Start Session** to begin a focus session.

---

## 6. The Distraction Logic Loop

This is the heart of Shield Desk. Here's the exact flow:

```
Every 15 seconds (CAPTURE_INTERVAL_SEC):
│
├─ 1. Capture screenshot (mss)
├─ 2. Get active window title (ctypes/xdotool)
│
├─ 3. AI Classification
│   ├─ FAST PATH: Does window title contain a distraction keyword?
│   │              → Immediately label "distracted" (confidence 0.95)
│   └─ SLOW PATH: Send image to Moondream2
│                  → Returns "yes" (focused) or "no" (distracted)
│
├─ 4. Update State
│   ├─ If FOCUSED:
│   │   ├─ Add frame_delta to total_focused_sec
│   │   ├─ Increment consecutive_focused counter
│   │   └─ If consecutive_focused >= 2 → CLEAR distraction streak
│   │
│   └─ If DISTRACTED:
│       ├─ Reset consecutive_focused to 0
│       ├─ If distraction_start is None:
│       │   ├─ Set distraction_start = now
│       │   └─ Increment total_distractions
│       └─ Calculate distracted_sec = now - distraction_start
│
└─ 5. Apply 2-Minute Rule
    │
    ├─ distracted_sec < 30s:
    │   └─ Play audio alert 🔔
    │       (call play_alert() in daemon thread)
    │
    ├─ distracted_sec >= 120s (2 min) AND warning not yet shown:
    │   ├─ Set warning_shown = True
    │   ├─ Enumerate all windows (ctypes/xdotool)
    │   ├─ Filter to distraction-keyword matches
    │   ├─ For browsers → send Ctrl+W (close tab only)
    │   ├─ For other apps → send WM_CLOSE / SIGTERM
    │   └─ Show warning popup in GUI ⚠️
    │
    └─ distracted_sec >= 180s (3 min) AND close not yet done:
        └─ Force-close any remaining distracting windows 🚫
```

### Why Close Tabs Instead of the Whole Browser?

Closing a browser process would destroy ALL tabs — including your study
materials. Shield Desk's `window_manager.py` detects when the distracting
window belongs to a browser process (Chrome, Firefox, Edge, etc.) and instead
sends **Ctrl+W** to close only the active tab. This is done by:

1. Focusing the distracting window (`SetForegroundWindow` / `xdotool windowactivate`)
2. Sending the keyboard shortcut (`keybd_event` / `xdotool key ctrl+w`)

### Safety Whitelist

`SAFE_PROCESSES` in `config.py` lists processes that will **never** be touched:

```python
SAFE_PROCESSES = [
    "explorer.exe",   # Windows taskbar
    "python.exe",     # Shield Desk itself
    "code.exe",       # VS Code
    "pycharm64.exe",  # PyCharm
    ...
]
```

Add any application you use for studying to this list.

---

## 7. How All Modules Connect

```
main.py
  └─ creates ShieldDeskApp (ui/app.py)
        │
        └─ creates SessionController (core/session_controller.py)
              │  passes 3 callbacks + callback_scheduler
              │
              ├─ start_session()
              │   ├─ database.start_session() → session_id
              │   ├─ Thread: load_model() (ai_classifier.py)
              │   │    └─ Downloads/loads Moondream2 weights
              │   │    └─ Sets model_ready Event
              │   │
              │   └─ Thread: _capture_loop()
              │        └─ waits for model_ready Event
              │        └─ every 15s:
              │             ├─ screen_capture.grab_screen()
              │             ├─ screen_capture.get_active_window_title()
              │             ├─ ai_classifier.classify_screen(img, title)
              │             ├─ Updates internal state (Lock protected)
              │             ├─ if distracted: audio_alert.play_alert()
              │             ├─ if 2min:  window_manager.close_distracting_windows()
              │             ├─ database.log_distraction(...)
              │             └─ root.after_idle(→ app._on_status_update(stats))
              │
              └─ stop_session()
                   └─ database.end_session(focused_sec, distraction_count)
```

---

## 8. Configuring Shield Desk

Edit `core/config.py` to tune the application:

```python
# How often to analyse the screen (seconds)
CAPTURE_INTERVAL_SEC = 15   # Reduce to 10 for more responsive detection

# When to show the warning popup
DISTRACTION_WARNING_SEC = 120   # 2 minutes

# When to auto-close distracting windows
DISTRACTION_CLOSE_SEC = 180     # 3 minutes

# AI backend: "moondream" | "florence2" | "mock"
AI_BACKEND = "moondream"

# Add sites/apps you consider distracting
DISTRACTION_KEYWORDS = [
    "youtube", "netflix", "facebook", "reddit", ...
]

# Apps Shield Desk will NEVER close
SAFE_PROCESSES = [
    "code.exe", "python.exe", ...
]
```

---

## 9. Choosing Your AI Backend

### Option A: Moondream2 (Recommended)

**Best for:** CPU-only machines, fast inference, accurate VQA

```python
AI_BACKEND = "moondream"
```

- Size: ~1.8 GB
- Inference: 1–3s on CPU (i5/i7), <0.5s on GPU
- Method: Direct VQA ("Is this studying? yes/no")
- Accuracy: High — understands visual context

### Option B: Florence-2-base

**Best for:** Machines with limited RAM, need for captions

```python
AI_BACKEND = "florence2"
```

- Size: ~700 MB
- Inference: 2–5s on CPU
- Method: Generate image caption → classify caption with keywords
- Accuracy: Good — caption-based, less direct than VQA

### Option C: Mock (Development/Testing)

**Best for:** Testing the UI and logic without downloading models

```python
AI_BACKEND = "mock"
```

- Size: 0 MB
- Inference: Instant
- Method: Window title keywords + colour variance heuristic
- Accuracy: Basic — suitable for development only

---

## 10. Cross-Platform Window Closing

| Platform | Window Enumeration | Graceful Close | Browser Tab |
|---|---|---|---|
| **Windows** | `ctypes.EnumWindows` | `PostMessageW(WM_CLOSE)` | `keybd_event(Ctrl+W)` |
| **macOS** | `AppKit.NSWorkspace` | `NSRunningApplication.terminate()` | `osascript keystroke "w"` |
| **Linux** | `xdotool search` | `wmctrl -ic <wid>` | `xdotool key ctrl+w` |
| **Fallback** | `pygetwindow` | `psutil.Process.terminate()` | `pygetwindow.close()` |

### psutil Role

`psutil` is used for:
- **PID → process name** lookup (to check the safety whitelist)
- **SIGTERM / SIGKILL** as the last-resort close method
- Works identically on Windows, macOS, and Linux

---

## 11. Extending Shield Desk

### Add a new distraction category

```python
# core/config.py
DISTRACTION_KEYWORDS.append("chess.com")
```

### Change the alert sound

Drop a WAV file at `assets/alert.wav` and it will be used automatically.

### Add a Pomodoro timer

In `session_controller.py`, track elapsed time in 25-minute intervals
and fire a `on_pomodoro_break` callback to the GUI.

### Use a custom AI model

Implement a new backend function in `ai_classifier.py`:

```python
def _classify_mymodel(image, window_title):
    # your inference code here
    return {"label": "focused", "confidence": 0.9, "reason": "..."}
```

Then add it to the `classify_screen()` dispatcher.

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `ModuleNotFoundError: tkinter` | `sudo apt install python3-tk` (Linux) |
| `mss` capture is black | Run as the logged-in user, not root/sudo |
| Model loading takes forever | First run downloads ~1.8 GB; subsequent runs are instant |
| Audio not working | Install `pygame`: `pip install pygame` |
| Windows not closing on Linux | Install `xdotool wmctrl`: `sudo apt install xdotool wmctrl` |
| `pygetwindow` not finding windows | Normal on Linux – the xdotool path is preferred |

---

*Shield Desk — stay locked in.* 🛡
