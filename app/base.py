"""Where Pünktli runs and keeps its files, its constants, settings and log."""

import copy
import json
import os
import queue
import re
import sys
import threading
import tkinter as tk
import traceback
import unicodedata
import urllib.parse
import urllib.request
from datetime import datetime, time as dtime, timedelta
from difflib import SequenceMatcher
from tkinter import font as tkfont
from tkinter import messagebox, ttk

# running as the packaged app: PyInstaller sets sys.frozen, Nuitka defines __compiled__
FROZEN = bool(getattr(sys, "frozen", False) or "__compiled__" in globals())
WINDOWS = sys.platform == "win32"


def program_path():
    """The running program's own file. In a Nuitka build sys.executable names a
    python.exe that doesn't exist, so ask the operating system instead."""
    if WINDOWS:
        import ctypes
        buf = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.kernel32.GetModuleFileNameW(None, buf, len(buf)):
            return buf.value
    if "__compiled__" in globals():
        return os.path.realpath(sys.argv[0])
    return os.path.realpath(sys.executable)


HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # the project folder
APP_DIR = os.path.dirname(program_path()) if FROZEN else HERE  # the folder the user unzipped
# bundled read-only files (stops, icon, VERSION): in the app's _internal folder (PyInstaller
# sets sys._MEIPASS to it; the Nuitka build puts them there too), next to the script otherwise
BUNDLE = getattr(sys, "_MEIPASS", None) or (os.path.join(APP_DIR, "_internal") if FROZEN else HERE)
# personal files (settings, log): %APPDATA%\Pünktli on Windows, ~/.config/Pünktli on Linux
# for the packaged app; in the project's local/ folder when run from source
if not FROZEN:
    USER_DIR = os.path.join(HERE, "local")
elif WINDOWS:
    USER_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Pünktli")
else:
    USER_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or
                            os.path.join(os.path.expanduser("~"), ".config"), "Pünktli")
os.makedirs(USER_DIR, exist_ok=True)
if not FROZEN:  # before 0.3.1 a source copy kept these next to puenktli.pyw
    for _f in ("config.json", "app.log"):
        if os.path.exists(os.path.join(HERE, _f)) and not os.path.exists(os.path.join(USER_DIR, _f)):
            os.replace(os.path.join(HERE, _f), os.path.join(USER_DIR, _f))

from . import updater  # noqa: E402

try:  # tray icon + icons need pystray/Pillow; without them Pünktli still runs
    from . import icons
    import pystray
except Exception:  # not installed, or (Linux) no tray backend / display it can use
    icons = pystray = None

APP_NAME = "Pünktli"
VERSION = updater.local_version(BUNDLE)
GITHUB_REPO = "junqueirach/puenktli"
AUTHORS = "Luiz Junqueira & Claude AI"
CONTACT = "junqueira.ch@gmail.com"
CONFIG_FILE = os.path.join(USER_DIR, "config.json")
STOPS_FILE = os.path.join(BUNDLE, "data", "stops.json")
ICON_FILE = os.path.join(BUNDLE, "assets", "puenktli.ico")
ICON_PNG = os.path.join(BUNDLE, "assets", "puenktli.png")
LOG_FILE = os.path.join(USER_DIR, "app.log")
API = "https://transport.opendata.ch/v1"
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
UPCOMING_REFRESH = 300   # between trips: reload the next trip's departures this often (s)

BG, FG, DIM, WARN, LATE, OK = "#1e1e1e", "#f0f0f0", "#8a8a8a", "#ffb02e", "#ff5c5c", "#7bd88f"
BASE_WIDTH = 330
# Segoe UI on Windows, DejaVu Sans (on nearly every Linux desktop) elsewhere
UI_FONT = "Segoe UI" if WINDOWS else "DejaVu Sans"
STRONG = ("Segoe UI Semibold", "normal") if WINDOWS else ("DejaVu Sans", "bold")
FONT_SPECS = {"head": (UI_FONT, 9, "normal"), "line": (STRONG[0], 12, STRONG[1]),
              "big": (STRONG[0], 15, STRONG[1]), "detail": (UI_FONT, 8, "normal"),
              "status": (UI_FONT, 8, "normal")}


NEW_TRIP = {"name": "New trip", "mode": "route", "from": "", "to": "", "stops": [],
            "time": "08:00", "before": 30, "after": 15, "walk": 0, "buffer": 3,
            "days": [0, 1, 2, 3, 4], "watch": [], "direct": False}


DEFAULT_CONFIG = {
    "show": 3,               # departures listed in the widget
    "refresh_seconds": 60,   # live-data reload interval while a trip is shown
    "position": None,
    "size": None,
    "tray": True,            # icon next to the clock (needs pystray + Pillow)
    "hidden": False,         # widget hidden, tray only
    "trips": [dict(NEW_TRIP, name="Example", **{"from": "Zürich HB", "to": "Zürich Flughafen"})],
}


def log(msg):
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")
    except OSError:
        pass


# ----------------------------------------------------------------- config
def load_config():
    try:
        with open(CONFIG_FILE, encoding="utf-8-sig") as f:  # -sig: tolerate Notepad's BOM
            cfg = json.load(f)
    except (OSError, ValueError):
        return copy.deepcopy(DEFAULT_CONFIG)
    for k, v in DEFAULT_CONFIG.items():
        cfg.setdefault(k, [] if k == "trips" else v)
    for t in cfg["trips"]:
        for k, v in NEW_TRIP.items():
            t.setdefault(k, copy.deepcopy(v))
        if t["mode"] == "route":  # v0.1: ticks were whole routes; now the first vehicle
            t["watch"] = list(dict.fromkeys(w.split(" | ")[0].split(" > ")[0]
                                            for w in t["watch"]))
    return cfg


def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
