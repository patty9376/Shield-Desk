"""
config.py - Central configuration for Shield Desk.
Edit this file to tune timings, model paths, and distraction rules.
"""

import os

import sys

# ── Paths ──────────────────────────────────────────────────────────────────────
# When bundled with PyInstaller, sys._MEIPASS points to the temp folder
_MEI = getattr(sys, '_MEIPASS', None)

# Base directory for the source code / executable folder
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Assets are bundled INSIDE the EXE (or temp folder)
ASSETS_ROOT = _MEI if _MEI else BASE_DIR
ASSETS_DIR  = os.path.join(ASSETS_ROOT, "assets")
ALERT_SOUND = os.path.join(ASSETS_DIR, "alert.wav")

# Data/Models should stay in the permanent user folder (so DB isn't lost)
DATA_DIR    = os.path.join(BASE_DIR, "data")
MODELS_DIR  = os.path.join(BASE_DIR, "models")
DB_PATH     = os.path.join(DATA_DIR, "shield_desk.db")

# ── Screen capture ─────────────────────────────────────────────────────────────
CAPTURE_INTERVAL_SEC   = 15      # How often to grab a screenshot (seconds)
CAPTURE_SCALE          = 0.5     # Downscale factor before sending to AI (saves RAM)

# ── AI Vision ──────────────────────────────────────────────────────────────────
# Supported backends: "clip" | "moondream" | "florence2" | "mock"
# "clip"  = OpenAI CLIP zero-shot classifier (~600 MB, fast, no API key)
# "mock"  = rule-based classifier (no GPU needed, for testing)
AI_BACKEND = "clip"

# CLIP model ID (recommended — fast, lightweight, no API key needed)
CLIP_MODEL_ID = "openai/clip-vit-base-patch32"

# CLIP classification labels
CLIP_FOCUS_LABELS = [
    "a screenshot of someone coding or programming",
    "a screenshot of a text editor or IDE with code",
    "a screenshot of someone reading a document or PDF",
    "a screenshot of someone studying with notes or textbook",
    "a screenshot of a spreadsheet or data analysis",
    "a screenshot of a terminal or command line",
    "a screenshot of an educational lecture or tutorial",
    "a screenshot of someone writing an essay or report",
    "a screenshot of a research paper or academic article",
]
CLIP_DISTRACTION_LABELS = [
    "a screenshot of social media like Facebook, Instagram, or Twitter",
    "a screenshot of YouTube or a video streaming website",
    "a screenshot of Netflix or movie streaming",
    "a screenshot of a video game being played",
    "a screenshot of Reddit or online forum browsing",
    "a screenshot of online shopping website",
    "a screenshot of a chat or messaging app like Discord or WhatsApp",
    "a screenshot of TikTok or short video content",
]

# Moondream model ID (alternative — downloaded once via HuggingFace hub)
MOONDREAM_MODEL_ID = "vikhyatk/moondream2"
MOONDREAM_REVISION = "2024-08-26"          # older revision that doesn't need pyvips

# Florence-2 model ID (alternative, heavier but more accurate)
FLORENCE2_MODEL_ID = "microsoft/Florence-2-base"

# Confidence threshold: score >= this → "focused", else "distracted"
FOCUS_CONFIDENCE_THRESHOLD = 0.55

# ── Distraction logic ──────────────────────────────────────────────────────────
DISTRACTION_WARNING_SEC   = 120   # 2 minutes before intervention popup
DISTRACTION_CLOSE_SEC     = 180   # 3 minutes before auto-close distracting apps
CONSECUTIVE_FOCUS_NEEDED  = 2     # consecutive focused frames to clear distraction

# ── Keywords that classify a window/URL as distracting ────────────────────────
DISTRACTION_KEYWORDS = [
    # Social media
    "facebook", "instagram", "twitter", "tiktok", "snapchat", "reddit",
    "linkedin feed", "pinterest",
    # Video / streaming
    "youtube", "netflix", "twitch", "disneyplus", "hulu", "primevideo",
    "spotify", "soundcloud",
    # Games
    "steam", "epic games", "roblox", "minecraft", "valorant", "fortnite",
    "league of legends", "genshin",
    # Messaging (optional – comment out if you use these for study)
    "whatsapp", "telegram", "discord",
    # Misc
    "shopping", "amazon", "ebay", "9gag", "buzzfeed",
]

# Windows/process names that should NEVER be closed (safety whitelist)
SAFE_PROCESSES = [
    "explorer.exe",      # Windows file manager / taskbar
    "dwm.exe",           # Windows Desktop Window Manager
    "csrss.exe",         # Windows subsystem
    "winlogon.exe",
    "python.exe",        # Shield Desk itself
    "python3",
    "pythonw.exe",
    "code.exe",          # VS Code (study tool)
    "code",
    "pycharm64.exe",
    "pycharm",
    "idea64.exe",
    "zathura",           # PDF reader
    "evince",
    "okular",
    "acrobat",
]

# ── Audio ──────────────────────────────────────────────────────────────────────
ALERT_FREQUENCY_HZ   = 880    # Beep frequency for pygame.mixer fallback
ALERT_DURATION_MS    = 800    # Duration of beep

# ── UI ─────────────────────────────────────────────────────────────────────────
APP_TITLE  = "Shield Desk"
WIN_WIDTH  = 900
WIN_HEIGHT = 640
THEME      = "dark"   # "dark" | "light"
