"""PyInstaller release entrypoint for CNET WhatsApp Pro – Bulk Sender."""
import multiprocessing
import os
import sys

# Ensure frozen bundle root is on sys.path before importing local modules
if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    if sys._MEIPASS not in sys.path:
        sys.path.insert(0, sys._MEIPASS)

from main import main


if __name__ == "__main__":
    multiprocessing.freeze_support()
    os.environ.setdefault("QT_AUTO_SCREEN_SCALE_FACTOR", "1")
    main()
