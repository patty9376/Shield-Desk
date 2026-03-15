"""
Shield Desk - Offline AI-Powered Study Focus Tracker
Entry point: Initializes the application and launches the GUI.
"""

import sys
import os
import io
import logging
import importlib.util

# Fix 1: Force UTF-8 output on Windows (avoid CP1252 UnicodeEncodeError)
# reconfigure() is unreliable on some Windows Python builds/IDEs,
# so we use the safer io.TextIOWrapper approach instead.
if sys.platform.startswith("win"):
    try:
        sys.stdout = io.TextIOWrapper(
            sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True
        )
        sys.stderr = io.TextIOWrapper(
            sys.stderr.buffer, encoding="utf-8", errors="replace", line_buffering=True
        )
    except AttributeError:
        pass  # Running inside an IDE buffer that has no .buffer -- safe to ignore

# Fix 2: Add project root to sys.path so 'ui' and 'core' are importable
# Must happen BEFORE any local imports.
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Now it is safe to do local imports
from ui.app import ShieldDeskApp

# Logging setup (file + console)
LOG_PATH = os.path.join(PROJECT_ROOT, "data", "shield_desk.log")
os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("shield_desk.main")


def main():
    logger.info("=" * 40)
    logger.info("  Shield Desk Starting Up")
    logger.info("  Project root: %s", PROJECT_ROOT)
    logger.info("=" * 40)

    app = ShieldDeskApp()
    app.run()


if __name__ == "__main__":
    main()
