"""
Pünktli - a small always-on-top window that shows the REAL
(live, delay-adjusted) departure time of your next bus / tram / train.

Data: transport.opendata.ch (free, no key) - covers all Swiss public transport.

Two kinds of trip:
  * Route      - origin -> destination; every connection the journey planner
                 finds (bus, tram, train, nearby stops included).
  * Departures - the departure board of one or more stops.

Tick the routes / lines you care about; the widget goes live from N minutes
before your leave time (and lists the next trip's departures before that). Drag to move, drag the corner grip to resize,
right-click for the menu.

The code is in app/ (see app/__init__.py).

Run:   pythonw puenktli.pyw              (no console)
Test:  python  puenktli.pyw --preview 0  (show trip #0 now)
"""

import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.base import APP_DIR, FROZEN, WINDOWS, log, updater  # noqa: E402
from app.widget import App  # noqa: E402


if __name__ == "__main__":
    if FROZEN and "--apply-update" in sys.argv:  # we are the freshly downloaded version
        i = sys.argv.index("--apply-update")
        try:
            updater.apply_update(APP_DIR, sys.argv[i + 1], sys.argv[i + 2])
        except Exception:
            log("update failed, previous version restored: " + traceback.format_exc())
        sys.exit(0)
    if WINDOWS:
        try:  # crisp text and correct positions on scaled (HiDPI) displays
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    App().mainloop()
