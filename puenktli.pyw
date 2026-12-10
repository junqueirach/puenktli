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

Run:   pythonw puenktli.pyw              (no console)
Test:  python  puenktli.pyw --preview 0  (show trip #0 now)
"""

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


HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(program_path()) if FROZEN else HERE  # the folder the user unzipped
# bundled read-only files (stops, icon, VERSION): in the app's _internal folder (PyInstaller
# sets sys._MEIPASS to it; the Nuitka build puts them there too), next to the script otherwise
BUNDLE = getattr(sys, "_MEIPASS", None) or (os.path.join(APP_DIR, "_internal") if FROZEN else HERE)
# personal files (settings, log): %APPDATA%\Pünktli on Windows, ~/.config/Pünktli on Linux
# for the packaged app; next to the script when run from source
if not FROZEN:
    USER_DIR = HERE
elif WINDOWS:
    USER_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Pünktli")
else:
    USER_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or
                            os.path.join(os.path.expanduser("~"), ".config"), "Pünktli")
os.makedirs(USER_DIR, exist_ok=True)
sys.path.insert(0, HERE)
import updater  # noqa: E402  (lives next to this file)

try:  # tray icon + icons need pystray/Pillow; without them Pünktli still runs
    import icons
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
CATEGORY_NAMES = {"B": "Bus ", "NFB": "Bus ", "BUS": "Bus ", "T": "Tram ", "NFT": "Tram ",
                  "TRAM": "Tram ", "BAT": "Boat ", "FUN": "Funicular "}

# ---- line badges (the line number in a coloured box, as on Swiss signage)
# VBZ (Zürich) tram colours: route_color / route_text_color in the ZVV GTFS published by
# Stadt Zürich (data.stadt-zuerich.ch, vbz_fahrplandaten_gtfs), identical in FP2026 and
# FP2027. Used only for lines the API says VBZ runs: tram 4 in Bern is another line.
VBZ_COLOURS = {
    ("Tram", "2"): ("#E20A16", "#FFFFFF"), ("Tram", "3"): ("#00892F", "#FFFFFF"),
    ("Tram", "4"): ("#11296F", "#FFFFFF"), ("Tram", "5"): ("#734522", "#FFFFFF"),
    ("Tram", "6"): ("#CA7D3C", "#FFFFFF"), ("Tram", "7"): ("#000000", "#FFFFFF"),
    ("Tram", "8"): ("#8AB51F", "#000000"), ("Tram", "9"): ("#11296F", "#FFFFFF"),
    ("Tram", "10"): ("#E12472", "#FFFFFF"), ("Tram", "11"): ("#00892F", "#FFFFFF"),
    ("Tram", "12"): ("#92D6E3", "#000000"), ("Tram", "13"): ("#FFCC00", "#000000"),
    ("Tram", "14"): ("#008DC5", "#FFFFFF"), ("Tram", "15"): ("#E20A16", "#FFFFFF"),
    ("Tram", "17"): ("#8E224D", "#FFFFFF"), ("Tram", "20"): ("#8E224D", "#FFFFFF"),
}
# How sbb.ch shows a line: a small blue tile with the vehicle (train, bus, tram, boat),
# then the line. Long-distance trains get SBB's product badge (red box, white text,
# "IR 36"; RE and night S-Bahn framed, in SBB's "negative" colours for dark backgrounds),
# an S-Bahn its number in a thin frame, a bus "B 485" in bold. Trams: the VBZ line colour (Zürich), else "T 7".
# The pictograms are Pünktli's own drawings, not SBB's icons.
LONG_DISTANCE = {"IC", "ICN", "IR", "EC", "ICE", "EN", "NJ", "TGV", "RJ", "RJX", "PE",
                 "CNL", "GEX", "BEX", "VAE", "RX", "OGV"}
SBB_RED = "#EB0000"
TILE = "#2D327D"  # SBB's dark blue for public-transport pictograms
MODES = {"B": "bus", "NFB": "bus", "BUS": "bus", "EV": "bus", "T": "tram", "NFT": "tram",
         "TRAM": "tram", "BAT": "boat", "FAE": "boat"}
MODE_LETTER = {"bus": "B", "tram": "T"}


def badge(category, number, operator=None):
    """(pictogram, text, box colour, text colour, frame colour) for one line. With no
    box and no frame the line is plain bold text."""
    cat, num = (category or "").strip().upper(), (number or "").strip()
    mode = MODES.get(cat, "train")
    if cat in LONG_DISTANCE:
        return ("train", line_name(cat, num).replace(cat, cat + " ", 1).strip(), SBB_RED,
                "#FFFFFF", None)
    if cat == "RE":
        return ("train", f"RE {num}".strip(), None, FG, FG)
    if cat == "SN":
        return ("train", f"SN{num}", None, "#FFDE15", "#FFDE15")
    if mode == "train":  # S-Bahn, regional trains: number in a thin frame
        return ("train", line_name(category, number), None, FG, FG)
    if mode == "tram" and (operator or "").split()[:1] == ["VBZ"] and ("Tram", num) in VBZ_COLOURS:
        return ("tram", num, *VBZ_COLOURS["Tram", num], None)
    if cat == "EV":
        return ("bus", "EV", None, FG, None)
    if mode in MODE_LETTER and num:
        return (mode, f"{MODE_LETTER[mode]} {num}", None, FG, None)
    return (mode, line_name(category, number).strip(), None, FG, None)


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


# ------------------------------------------------------------ stop search
def norm(s):
    s = unicodedata.normalize("NFKD", s.lower().replace("ß", "ss"))
    return "".join(c for c in s if not unicodedata.combining(c))


def tokens(s):
    return [t for t in re.split(r"[^a-z0-9]+", norm(s)) if t]


def load_stops():
    try:
        with open(STOPS_FILE, encoding="utf-8") as f:
            data = json.load(f)["stops"]
    except (OSError, ValueError, KeyError):
        log("stops database missing - run tools/build_stops.py")
        return []
    return [(s["name"], tokens(s["name"]), " ".join(tokens(s["name"]))) for s in data]


# official names abbreviate these ("..., Bahnhof N", "Bhf")
ALIASES = {"nord": "n", "sued": "s", "sud": "s", "ost": "o", "west": "w",
           "bhf": "bahnhof", "hbf": "hb", "zuerich": "zurich"}


def find_stops(stops, query, n=12):
    """Rank stop names for a typed query: accent/case-insensitive, tolerant of typos."""
    q = [ALIASES.get(t, t) for t in tokens(query)]
    if not q:
        return []
    hits = []
    for name, toks, joined in stops:
        total = 0
        for t in q:
            best = None
            for nt in toks:
                if nt.startswith(t):
                    best = 0
                    break
                if t in nt:
                    best = 1
                elif (best is None and len(t) >= 4 and nt[0] == t[0] and
                      SequenceMatcher(None, t, nt[:len(t)]).ratio() >= 0.75):
                    best = 2
            if best is None:
                break
            total += best
        else:
            hits.append((total, 0 if joined.startswith(q[0]) else 1, len(name), name))
    hits.sort()
    return [h[3] for h in hits[:n]]


# -------------------------------------------------------------------- API
def api_get(path, params):
    url = f"{API}/{path}?{urllib.parse.urlencode(params, doseq=True)}"
    req = urllib.request.Request(url, headers={"User-Agent": "puenktli"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def ptime(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z") if s else None


def short(name):
    return (name or "").replace("Zürich ", "")


def line_name(category, number):
    category, number = (category or "").strip(), (number or "").strip()
    if number.isdigit() and (number.startswith("0") or len(number) >= 4):
        number = ""  # a train's own number (EC 000019), not a line: group as "EC"
    if category in CATEGORY_NAMES:
        return CATEGORY_NAMES[category] + number
    return f"{category}{number}" or "?"


def departure_info(stop):
    """planned time, real (live) time, delay, has-live-data for an API 'stop' object."""
    planned = ptime(stop.get("departure"))
    live = ptime((stop.get("prognosis") or {}).get("departure"))
    if planned is None:
        return None
    delay = int((live - planned).total_seconds() // 60) if live else 0
    return planned, live or planned, delay, live is not None


def parse_connection(c):
    legs, first = [], None
    for s in c.get("sections") or []:
        j = s.get("journey")
        if not j:
            continue  # walking section
        if first is None:
            first = s["departure"]
        legs.append({"line": line_name(j.get("category"), j.get("number")),
                     "badge": badge(j.get("category"), j.get("number"), j.get("operator")),
                     "from": s["departure"]["station"].get("name") or "?",
                     "to": s["arrival"]["station"].get("name") or "?"})
    info = departure_info(first) if first else None
    if not info:
        return None
    planned, dep, delay, live = info
    to = c.get("to") or {}
    arr_planned = ptime(to.get("arrival"))
    arr = ptime((to.get("prognosis") or {}).get("arrival")) or arr_planned
    # A route option is identified by the FIRST vehicle you board and where you board
    # it ("S11: Zürich Stadelhofen"); whatever change follows is picked per departure.
    return {"sig": f"{legs[0]['line']}: {legs[0]['from']}",
            "path": " | ".join(f"{l['line']}: {l['from']} > {l['to']}" for l in legs),
            "lines": " › ".join(l["line"] for l in legs), "start": legs[0]["from"],
            "badges": [l["badge"] for l in legs],
            "via": ", ".join(short(l["from"]) for l in legs[1:]), "dest": "",
            "planned": planned, "dep": dep, "delay": delay, "live": live, "arr": arr,
            "arr_planned": arr_planned,
            "minutes": int((arr_planned - planned).total_seconds() // 60) if arr_planned else None,
            "transfers": len(legs) - 1}


def parse_board(d, stop_name):
    info = departure_info(d.get("stop") or {})
    if not info:
        return None
    planned, dep, delay, live = info
    line = line_name(d.get("category"), d.get("number"))
    return {"sig": f"{line} → {d.get('to')}", "path": "", "lines": line, "start": stop_name,
            "board": True,
            "badges": [badge(d.get("category"), d.get("number"), d.get("operator"))],
            "via": "",
            "dest": d.get("to") or "", "planned": planned, "dep": dep, "delay": delay,
            "live": live, "arr": None, "arr_planned": None, "minutes": None, "transfers": 0}


def fetch_trip(trip, times, limit, filtered=True, need=0):
    """All departures for a trip, for each start time, de-duplicated and sorted by real time.
    When one departure has several onward connections, the earliest arrival wins.
    filtered: a stop board asks only for the kinds of vehicle its ticked lines are.
    need: a stop board with ticks reads further ahead (up to 3 pages) until it has this
    many departures of its ticked lines at each stop, so a rare line still shows."""
    best = {}

    def add(p):
        if not p:
            return
        key = (p["start"] if p.get("board") else "", p["sig"], p["planned"])
        old = best.get(key)
        if old is None or (p["arr"] and old["arr"] and p["arr"] < old["arr"]):
            best[key] = p

    watch = set(trip.get("watch") or [])
    modes = board_transportations(watch) if filtered else []
    for when in times:
        if trip["mode"] == "board":
            for stop in trip["stops"]:
                at = when
                for _ in range(3 if need and watch else 1):
                    params = {"station": stop, "limit": limit,
                              "datetime": at.strftime("%Y-%m-%d %H:%M")}
                    if modes:
                        params["transportations[]"] = modes
                    data = api_get("stationboard", params)
                    name = (data.get("station") or {}).get("name") or stop
                    deps = data.get("stationboard") or []
                    for d in deps:
                        add(parse_board(d, name))
                    hits = sum(1 for p in best.values()
                               if p.get("start") == name and watch_keys(p) & watch)
                    last = ptime(((deps[-1] if deps else {}).get("stop") or {}).get("departure"))
                    if hits >= need or len(deps) < limit * 0.9 or last is None:
                        break
                    at = last.astimezone().replace(tzinfo=None)  # the next stretch
        else:
            data = api_get("connections", {"from": trip["from"], "to": trip["to"],
                                           "limit": min(limit, 16),
                                           "date": when.strftime("%Y-%m-%d"),
                                           "time": when.strftime("%H:%M")})
            for c in data.get("connections") or []:
                add(parse_connection(c))
    return sorted(best.values(), key=lambda p: p["dep"])


# ---- what a trip watches. Route: the first vehicle and where you board it ("S11: Zürich
# Altstetten"). Stop board, per stop: "Zürich HB | Bus 31" (any direction) or
# "Zürich HB | Bus 31 → Hegibachplatz" (one direction). 0.2.0 saved "Bus 31 → Hegibachplatz",
# which still matches, at any stop.
TRANSPORT = {"Bus": "bus", "Tram": "tram", "Boat": "ship", "Funicular": "cableway"}
TRAIN_CATS = {"S", "SN", "R", "RE", "IR", "IC", "EC", "ICE", "ICN", "IRE", "EN", "NJ", "TGV",
              "RJ", "RJX", "PE", "EXT", "RB", "D", "CNL", "GEX", "BEX", "VAE", "RX", "OGV"}


def tray_text(text):
    """Linux's X11 tray takes Latin-1 text only (no '–', '›' or '→'): swap those for
    plain ones there, so the tooltip never stops the app."""
    if WINDOWS:
        return text
    for a, b in (("–", "-"), ("—", "-"), ("›", ">"), ("→", "->"), ("…", "...")):
        text = text.replace(a, b)
    return text.encode("latin-1", "replace").decode("latin-1")


def line_key(stop, line, dest=None):
    return f"{stop} | {line}" + (f" → {dest}" if dest else "")


def watch_keys(c):
    """The ticks a departure answers to."""
    if not c.get("board"):
        return {c["sig"]}
    return {c["sig"], line_key(c["start"], c["lines"]), line_key(c["start"], c["lines"], c["dest"])}


def line_mode(line):
    """The API's kind of vehicle for a line name ("Bus 31" -> bus, "S11" -> train), or
    "other" when the category is not one Pünktli knows (a cable car code, say)."""
    first = line.split(" ")[0]
    if first in TRANSPORT:
        return TRANSPORT[first]
    return "train" if re.match(r"[A-Z]*", line).group(0) in TRAIN_CATS else "other"


def board_transportations(watch):
    """The kinds of vehicle a stop board's ticks need, for the API's filter: at a busy
    stop, asking only for buses reaches hours further ahead. Empty (no filter) when
    nothing is ticked or a tick is in the 0.2.0 form."""
    modes = set()
    for k in watch:
        if " | " not in k:
            return []
        modes.add(line_mode(k.split(" | ", 1)[1].split(" → ")[0]))
    if "other" in modes:  # not sure what the API calls it: no filter, so nothing is lost
        return []
    return sorted(modes)


def is_detour(c, items):
    """True when another option leaves no earlier, arrives no later and changes less
    often, by the timetable (e.g. Bus 80 to the stop where the same Bus 485 passes,
    next to the direct 485). Timetable times, so rows don't come and go with delays."""
    if c.get("arr_planned") is None or not c["transfers"]:
        return False
    return any(o is not c and o["transfers"] < c["transfers"] and
               o["planned"] >= c["planned"] and o.get("arr_planned") is not None and
               o["arr_planned"] <= c["arr_planned"] for o in items)


def drop_detours(items):
    """items without detours. A detour makes no sense, so it goes even when ticked."""
    return [c for c in items if not is_detour(c, items)]


def visible(items, trip):
    """The departures a trip lists: its ticked options (every option when none is
    ticked), only direct ones if the trip asks for that, and no detours. Detours are
    judged against every connection found, ticked or not: a faster or equally fast
    option with fewer changes always wins."""
    watch = set(trip.get("watch") or [])
    direct = trip.get("mode") == "route" and trip.get("direct")
    return [c for c in drop_detours(items) if (not watch or watch_keys(c) & watch) and
            (not direct or c["transfers"] == 0)]


def sig_text(sig):
    return sig.replace(" > ", " → ").replace(" | ", ",  then ")


# ------------------------------------------------------------ trip timing
def parse_hhmm(s):
    h, m = s.strip().split(":")
    return dtime(int(h), int(m))


def trip_window(trip, day):
    target = datetime.combine(day, parse_hhmm(trip["time"])).astimezone()
    return (target - timedelta(minutes=int(trip["before"])), target,
            target + timedelta(minutes=int(trip["after"])))


def leave_colour(minutes_left, walk, buffer):
    """green: time to spare · orange: leave within `buffer` min · red: leave now / run."""
    slack = minutes_left - walk
    if slack <= 0:
        return LATE
    if slack <= buffer:
        return WARN
    return OK


def trip_ready(t):
    return bool(t["stops"]) if t["mode"] == "board" else bool(t["from"] and t["to"])


def draw_pictogram(cv, mode, x, h):
    """The mode tile: a blue rounded square, h pixels high, at x, with the vehicle
    in white (bus, tram, train or boat). Returns its width."""
    u = h / 24.0  # drawn on a 24 x 24 grid
    P = lambda *v: [x + v[i] * u if i % 2 == 0 else v[i] * u for i in range(len(v))]  # noqa: E731
    rect = lambda *v, **kw: cv.create_rectangle(*P(*v), width=0, **kw)  # noqa: E731
    poly = lambda *v, **kw: cv.create_polygon(*P(*v), width=0, **kw)  # noqa: E731
    W, B = "#FFFFFF", TILE
    poly(3, 0, 21, 0, 24, 0, 24, 3, 24, 21, 24, 24, 21, 24, 3, 24, 0, 24, 0, 21, 0, 3, 0, 0,
         fill=B, smooth=True)
    if mode == "bus":  # front view
        poly(6, 4, 18, 4, 19, 5, 19, 18, 5, 18, 5, 5, fill=W)
        rect(6.5, 6.5, 17.5, 11.5, fill=B)               # windscreen
        rect(7, 14, 9, 15.5, fill=B)
        rect(15, 14, 17, 15.5, fill=B)                   # lights
        rect(6, 18, 9, 20.5, fill=W)
        rect(15, 18, 18, 20.5, fill=W)                   # wheels
    elif mode == "tram":
        rect(11.5, 2, 12.5, 5, fill=W)                   # pantograph
        rect(8.5, 2, 15.5, 3, fill=W)
        poly(7, 5, 17, 5, 18.5, 6.5, 18.5, 18.5, 5.5, 18.5, 5.5, 6.5, fill=W)
        rect(7, 7.5, 17, 12, fill=B)                     # window
        rect(8, 14.5, 10, 16, fill=B)
        rect(14, 14.5, 16, 16, fill=B)                   # lights
        poly(7, 18.5, 9, 18.5, 7.5, 21.5, 5.5, 21.5, fill=W)
        poly(15, 18.5, 17, 18.5, 18.5, 21.5, 16.5, 21.5, fill=W)
    elif mode == "boat":
        rect(8, 7, 15, 12, fill=W)                       # cabin
        poly(3, 12.5, 21, 12.5, 18, 17.5, 6, 17.5, fill=W)
        rect(3, 19.5, 21, 20.5, fill=W)                  # water
    else:  # train, front view
        poly(8, 3.5, 16, 3.5, 18.5, 6, 18.5, 17, 5.5, 17, 5.5, 6, fill=W)
        rect(7.5, 6, 16.5, 10.5, fill=B)                 # windscreen
        rect(7.5, 13, 9.5, 14.5, fill=B)
        rect(14.5, 13, 16.5, 14.5, fill=B)               # lights
        poly(7, 17, 9, 17, 6.5, 21.5, 4.5, 21.5, fill=W)
        poly(15, 17, 17, 17, 19.5, 21.5, 17.5, 21.5, fill=W)
    return round(24 * u)


# ================================================================ widget
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        first_run = not os.path.exists(CONFIG_FILE)
        self.cfg = load_config()
        if first_run:
            save_config(self.cfg)
        self.stops = load_stops()
        self.q = queue.Queue()
        self.preview = None          # (trip index, until)
        self.active_key = None
        self.items, self.err, self.updated, self.last_try = [], None, None, None
        self.fetching = False
        self.settings = None

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.94)
        self.configure(bg=BG)
        self.fonts = {k: tkfont.Font(self, family=f, size=s, weight=w)
                      for k, (f, s, w) in FONT_SPECS.items()}

        self.header = tk.Label(self, bg=BG, fg=DIM, font=self.fonts["head"], anchor="w")
        self.header.pack(fill="x", padx=(10, 26), pady=(6, 2))
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="x", padx=10)
        self.status = tk.Label(self, bg=BG, fg=DIM, font=self.fonts["status"], anchor="w")
        self.status.pack(fill="x", padx=10, pady=(0, 6))
        self.build_rows()
        self.bind_mouse(self)
        # minimise: to the tray (its icon brings the widget back), else to the taskbar
        self.min_btn = tk.Label(self, text="–", bg=BG, fg=DIM, cursor="hand2",
                                font=(UI_FONT, 12, "bold"))
        self.min_btn.place(relx=1.0, x=-7, y=1, anchor="ne")
        self.min_btn.bind("<Button-1>", lambda e: self.minimise())
        self.min_btn.bind("<Enter>", lambda e: self.min_btn.config(fg=FG))
        self.min_btn.bind("<Leave>", lambda e: self.min_btn.config(fg=DIM))

        corner = "size_nw_se" if WINDOWS else "bottom_right_corner"  # Linux has no size_*
        self.grip = tk.Label(self, text="◢", bg=BG, fg="#666", cursor=corner,
                             font=(UI_FONT, 9))
        self.grip.place(relx=1.0, rely=1.0, anchor="se")
        self.grip.bind("<Button-1>", self._resize_start)
        self.grip.bind("<B1-Motion>", self._resize)
        self.grip.bind("<ButtonRelease-1>", lambda e: self.save_geometry())
        self.place_window()
        try:  # icon for the settings / about windows
            if WINDOWS:
                self.iconbitmap(default=ICON_FILE)
            else:  # X11 takes no .ico
                self._icon = tk.PhotoImage(file=ICON_PNG)
                self.iconphoto(True, self._icon)
        except tk.TclError:
            pass
        if FROZEN:
            updater.cleanup_update(APP_DIR)

        self.tray, self.tray_state, self.shown = None, None, []
        if self.cfg.get("tray"):
            self.start_tray()
        if self.cfg.get("hidden") and self.tray:
            self.withdraw()

        if "--preview" in sys.argv:
            i = int(sys.argv[sys.argv.index("--preview") + 1])
            self.preview = (i, datetime.now().astimezone() + timedelta(minutes=30))
        self.poll_queue()
        self.tick()
        if first_run:
            self.after(300, self.open_settings)

    def report_callback_exception(self, exc, val, tb):
        log("".join(traceback.format_exception(exc, val, tb)))

    # ---- tray icon (next to the clock)
    def start_tray(self):
        if self.tray or pystray is None:
            return
        # pystray hands the icon to Windows as an .ico; load just those Pillow plugins
        # now, on the main thread, instead of Pillow's lazy "import every format"
        # (dozens of modules, very slow inside the .exe on antivirus-heavy PCs).
        from PIL import BmpImagePlugin, IcoImagePlugin, PngImagePlugin  # noqa: F401

        def call(f):  # pystray runs menu actions on its own thread: hand them to Tk
            return lambda icon=None, item=None: self.q.put((lambda r, e: f(), None, None))

        menu = pystray.Menu(
            pystray.MenuItem("Show / hide widget", call(self.toggle_widget), default=True),
            pystray.MenuItem("Trips & routes…", call(self.open_settings)),
            pystray.MenuItem("Refresh now", call(self.force_refresh)),
            pystray.MenuItem(f"About {APP_NAME}…", call(self.open_about)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", call(self.quit_app)))
        try:
            self.tray = pystray.Icon("puenktli", icons.app_icon(64), APP_NAME, menu)
        except Exception as ex:  # e.g. a Linux desktop without a tray: widget only
            log(f"no tray icon: {ex!r}")
            self.tray = None
            return
        self.tray_state = None
        threading.Thread(target=self.tray.run, daemon=True).start()

    def stop_tray(self):
        if self.tray:
            self.tray.stop()
            self.tray = None
        if self.state() == "withdrawn":  # never leave Pünktli invisible
            self.show_widget()

    def toggle_tray(self):
        self.cfg["tray"] = not self.cfg.get("tray")
        save_config(self.cfg)
        self.start_tray() if self.cfg["tray"] else self.stop_tray()

    def show_widget(self):
        self.deiconify()
        self.attributes("-topmost", True)
        self.cfg["hidden"] = False
        save_config(self.cfg)

    def toggle_widget(self):
        if self.state() == "withdrawn":
            self.show_widget()
        elif self.tray:
            self.withdraw()
            self.cfg["hidden"] = True
            save_config(self.cfg)

    def minimise(self):
        if self.tray:
            self.toggle_widget()  # hidden; a click on the tray icon shows it again
            return
        # no tray icon: to the taskbar. A borderless window can't minimise, so it gets
        # its frame back until it is restored.
        self.overrideredirect(False)
        self.iconify()
        self.after(500, lambda: self.bind("<Map>", self._restored))  # after its own remap

    def _restored(self, e):
        if e.widget is self and self.state() == "normal":
            self.unbind("<Map>")
            self.overrideredirect(True)
            self.attributes("-topmost", True)

    def update_tray(self, trip):
        """Between trips: the app icon. During a trip: minutes to the next departure,
        on a tile in the leave colour; hover text gives line, real time and delay."""
        if not self.tray:
            return
        if trip and self.shown:
            walk = int(trip["walk"])
            c, m = next((x for x in self.shown if x[1] - walk > 0), self.shown[0])
            colour = {LATE: "red", WARN: "orange", OK: "green"}[
                leave_colour(m, int(trip["walk"]), int(trip["buffer"]))]
            state = (str(min(m, 99)), colour)
            delay = (f" (sched. {c['planned']:%H:%M} {c['delay']:+d})"
                     if c["live"] and c["delay"] else "")
            title = f"{c['lines']} · {c['dep']:%H:%M}{delay} · in {m}'"
        else:
            state = None
            title = f"{APP_NAME} – {self.header.cget('text')}"
        if state != self.tray_state:
            self.tray_state = state
            self.tray.icon = icons.minutes_icon(*state) if state else icons.app_icon(64)
        title = tray_text(title)[:120]
        if self.tray.title != title:
            try:
                self.tray.title = title
            except Exception as ex:  # a tray backend that can't take the text
                log(f"tray title: {ex!r}")

    # ---- background work
    def run_bg(self, func, callback):
        def work():
            try:
                res, err = func(), None
            except Exception as ex:
                res, err = None, ex
                log(f"network/API error: {ex!r}")
            self.q.put((callback, res, err))
        threading.Thread(target=work, daemon=True).start()

    def poll_queue(self):
        self.after(100, self.poll_queue)
        while True:
            try:
                cb, res, err = self.q.get_nowait()
            except queue.Empty:
                return
            cb(res, err)

    # ---- layout
    def build_rows(self):
        for w in self.body.winfo_children():
            w.destroy()
        self.rows = []
        for _ in range(int(self.cfg.get("show", 3))):
            f = tk.Frame(self.body, bg=BG)
            top = tk.Frame(f, bg=BG)
            top.pack(fill="x")
            line = tk.Canvas(top, bg=BG, highlightthickness=0, width=1, height=1)
            line.pack(side="left")
            real = tk.Label(top, bg=BG, fg=FG, font=self.fonts["big"])
            real.pack(side="left", padx=(12, 0))
            mins = tk.Label(top, bg=BG, fg=FG, font=self.fonts["big"])
            mins.pack(side="right", padx=(16, 0))
            # small line: "sched. 17:31 +2 · stop · ..." with the delay in colour, next to
            # the scheduled time it belongs to (beside the real time it read as 17:33 + 2)
            low = tk.Frame(f, bg=BG)
            low.pack(fill="x")
            sched = tk.Label(low, bg=BG, fg=DIM, font=self.fonts["detail"])
            sched.pack(side="left")
            dly = tk.Label(low, bg=BG, fg=LATE, font=self.fonts["detail"])
            dly.pack(side="left")
            detail = tk.Label(low, bg=BG, fg=DIM, font=self.fonts["detail"], anchor="w")
            detail.pack(side="left", fill="x", expand=True)
            self.rows.append((f, line, real, sched, dly, mins, detail))
        self.bind_mouse(self.body)

    def draw_badges(self, cv, badges):
        """Each leg as a mode pictogram and its line (in a box where the line has a
        colour of its own), legs joined by a small '›'."""
        font = self.fonts["line"]
        h = font.metrics("linespace") + 2
        pad, r, x = max(4, h // 4), max(2, h // 8), 0
        cv.delete("all")
        for i, (mode, text, box, ink, frame) in enumerate(badges):
            if i:
                cv.create_text(x + pad, h / 2, text="›", fill=DIM, font=font, anchor="w")
                x += font.measure("›") + 2 * pad
            x += draw_pictogram(cv, mode, x, h) + max(2, h // 6)
            if box is None and frame is None:  # plain line number
                cv.create_text(x, h / 2, text=text, fill=ink, font=font, anchor="w")
                x += font.measure(text)
                continue
            w = font.measure(text) + 2 * pad
            if box is not None and frame is None and \
                    sum(int(box[k:k + 2], 16) for k in (1, 3, 5)) < 90:
                frame = "#5A5A5A"  # a black box would vanish on the dark widget
            pts = [x + r, 0, x + w - r, 0, x + w, 0, x + w, r, x + w, h - r, x + w, h,
                   x + w - r, h, x + r, h, x, h, x, h - r, x, r, x, 0]
            cv.create_polygon(pts, smooth=True, fill=box or "", outline=frame or box,
                              width=1)
            cv.create_text(x + w / 2, h / 2, text=text, fill=ink, font=font)
            x += w
        cv.config(width=x + 1, height=h + 1)

    def bind_mouse(self, w):
        if w in (getattr(self, "grip", None), getattr(self, "min_btn", None)):
            return
        w.bind("<Button-1>", self._drag_start)
        w.bind("<B1-Motion>", self._drag)
        w.bind("<ButtonRelease-1>", lambda e: self.save_geometry())
        w.bind("<Button-3>", self.popup)
        for c in w.winfo_children():
            self.bind_mouse(c)

    def _drag_start(self, e):
        self._dx, self._dy = e.x_root - self.winfo_x(), e.y_root - self.winfo_y()

    def _drag(self, e):
        self.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _resize_start(self, e):
        self._rs = (e.x_root, e.y_root, self.winfo_width(), self.winfo_height())

    def _resize(self, e):
        x0, y0, w0, h0 = self._rs
        w, h = max(200, w0 + e.x_root - x0), max(70, h0 + e.y_root - y0)
        self.geometry(f"{w}x{h}")
        self.scale_fonts(w)

    def scale_fonts(self, width):
        s = max(0.7, min(4.0, width / BASE_WIDTH))
        for k, f in self.fonts.items():
            f.configure(size=max(6, round(FONT_SPECS[k][1] * s)))

    def place_window(self):
        pos, size = self.cfg.get("position"), self.cfg.get("size")
        x, y = pos if pos else (self.winfo_screenwidth() - BASE_WIDTH - 40, 40)
        if size:
            self.geometry(f"{size[0]}x{size[1]}+{x}+{y}")
            self.scale_fonts(size[0])
        else:
            self.geometry(f"+{x}+{y}")

    def save_geometry(self):
        self.cfg["position"] = [self.winfo_x(), self.winfo_y()]
        if getattr(self, "_rs", None):
            self.cfg["size"] = [self.winfo_width(), self.winfo_height()]
            self._rs = None
        try:
            save_config(self.cfg)
        except OSError as ex:
            log(f"could not save config: {ex!r}")

    def reset_size(self):
        self.cfg["size"] = None
        self.geometry("")
        self.scale_fonts(BASE_WIDTH)
        save_config(self.cfg)

    # ---- menu
    def popup(self, e):
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Trips & routes…", command=self.open_settings)
        pv = tk.Menu(m, tearoff=0)
        for i, t in enumerate(self.cfg["trips"]):
            pv.add_command(label=t["name"], command=lambda i=i: self.start_preview(i))
        m.add_cascade(label="Show trip now (30 min)", menu=pv)
        if self.preview:
            m.add_command(label="Stop showing", command=self.stop_preview)
        m.add_command(label="Refresh now", command=self.force_refresh)
        m.add_command(label="Reset size", command=self.reset_size)
        if pystray is not None:
            m.add_separator()
            self._tray_var = tk.BooleanVar(value=bool(self.tray))
            m.add_checkbutton(label="Icon next to the clock", variable=self._tray_var,
                              command=self.toggle_tray)
            if self.tray:
                m.add_command(label="Hide widget (click the clock icon to show)",
                              command=self.toggle_widget)
        m.add_separator()
        m.add_command(label=f"About {APP_NAME}…", command=self.open_about)
        m.add_command(label="Quit", command=self.quit_app)
        m.tk_popup(e.x_root, e.y_root)

    def start_preview(self, i):
        self.preview = (i, datetime.now().astimezone() + timedelta(minutes=30))

    def stop_preview(self):
        self.preview = None

    def force_refresh(self):
        self.last_try = None

    def quit_app(self):
        if self.state() != "withdrawn":
            self.save_geometry()
        if self.tray:
            self.tray.stop()
            self.tray = None
        self.destroy()

    def open_settings(self):
        if self.settings and self.settings.winfo_exists():
            self.settings.lift()
        else:
            self.settings = Settings(self)

    def open_about(self):
        if getattr(self, "about", None) and self.about.winfo_exists():
            self.about.lift()
        else:
            self.about = About(self)

    def restart(self):
        if FROZEN:
            updater.launch_app(program_path())
        else:
            import subprocess
            subprocess.Popen([sys.executable, os.path.join(HERE, updater.MAIN_FILE)], cwd=HERE)
        self.quit_app()

    def apply_config(self, cfg):
        for k in ("position", "size", "tray", "hidden"):  # changed outside the settings window
            cfg[k] = self.cfg.get(k)
        self.cfg = cfg
        save_config(cfg)
        self.build_rows()
        self.active_key = None

    # ---- which trip is on now?
    def current_trip(self, now):
        trips = self.cfg["trips"]
        if self.preview:
            i, until = self.preview
            if now < until and i < len(trips):
                return i, trips[i], True
            self.preview = None
        for i, t in enumerate(trips):
            if now.weekday() not in t["days"] or not trip_ready(t):
                continue
            try:
                start, _, end = trip_window(t, now.date())
            except (ValueError, KeyError):
                continue
            if start <= now <= end:
                return i, t, False
        return None, None, False

    def next_trip(self, now):
        for d in range(8):
            day = (now + timedelta(days=d)).date()
            best = None
            for t in self.cfg["trips"]:
                if day.weekday() not in t["days"] or not trip_ready(t):
                    continue
                try:
                    start, target, _ = trip_window(t, day)
                except (ValueError, KeyError):
                    continue
                if start > now and (best is None or start < best[0]):
                    best = (start, target, t)
            if best:
                return best
        return None

    # ---- main loop
    def tick(self):
        self.after(1000, self.tick)
        now = datetime.now().astimezone()
        idx, trip, preview = self.current_trip(now)
        # no trip on now: show the next one's departures already, however far ahead
        upcoming = self.next_trip(now) if trip is None else None
        if trip:
            key = (idx, preview)
        elif upcoming:
            key = ("next", upcoming[2]["name"], upcoming[0])
        else:
            key = None
        if key != self.active_key:  # also when an upcoming trip goes live: fetch at once
            self.active_key = key
            self.items, self.err, self.updated, self.last_try = [], None, None, None
        source = trip or (upcoming and upcoming[2])
        # upcoming: reload slowly, but retry a failed load as quickly as a live trip
        interval = self.cfg["refresh_seconds"] if trip or self.err else UPCOMING_REFRESH
        if source and not self.fetching and (
                self.last_try is None or
                (datetime.now() - self.last_try).total_seconds() >= interval):
            self.fetching = True
            self.last_try = datetime.now()
            t = copy.deepcopy(source)
            limit = 100 if t["mode"] == "board" else 16
            if trip:
                # the API searches by *scheduled* time: one query from 30 min ago catches
                # very late vehicles (scheduled long ago, not yet gone); a second one from
                # now makes sure busy stops still list what is coming next
                now_ = datetime.now()
                times = [now_ - timedelta(minutes=30), now_]
            else:  # upcoming: what leaves from the moment the trip appears
                times = [upcoming[0].replace(tzinfo=None)]
            need = int(self.cfg.get("show", 3))
            self.run_bg(lambda: fetch_trip(t, times, limit, need=need),
                        lambda res, err, k=key: self.got(k, res, err))
        self.render(trip, preview, now, upcoming)
        self.update_tray(trip)

    def got(self, key, res, err):
        self.fetching = False
        if key != self.active_key:
            return
        if err is None:
            self.items, self.updated = res, datetime.now()
        self.err = err

    def render(self, trip, preview, now, upcoming=None):
        if trip is None and upcoming:
            start, target, trip = upcoming
        elif trip is None:
            self.shown = []
            for r in self.rows:
                r[0].pack_forget()
            nxt = self.next_trip(now)
            if nxt:
                start, target, t = nxt
                self.header.config(text=f"next: {t['name']} · {target:%a %H:%M}")
                self.status.config(text=f"appears at {start:%H:%M} · right-click for menu", fg=DIM)
            else:
                self.header.config(text="no trips planned")
                self.status.config(text="right-click › Trips & routes", fg=DIM)
            return

        walk, buffer = int(trip["walk"]), int(trip["buffer"])
        shown = []
        for c in visible(self.items, trip):
            m = int((c["dep"] - now).total_seconds() // 60)
            if m >= 0:  # still there; unreachable ones stay, in red, until they leave
                shown.append((c, m))
        red = [x for x in shown if x[1] - walk <= 0]
        shown = red[-1:] + [x for x in shown if x[1] - walk > 0]  # at most one red row
        self.shown = shown

        if upcoming:
            day = "" if target.date() == now.date() else f"{target:%a} "
            self.header.config(text=f"next: {trip['name']} · leave {day}{trip['time']}")
        else:
            self.header.config(text=f"{trip['name']} · leave {trip['time']}" +
                                    ("  (shown manually)" if preview else ""))
        for i, (f, line, real, sched, dly, mins, detail) in enumerate(self.rows):
            if i >= len(shown):
                f.pack_forget()
                continue
            c, m = shown[i]
            f.pack(fill="x", pady=(0, 4))
            self.draw_badges(line, c.get("badges") or [("train", c["lines"], None, FG, None)])
            # the REAL departure time is the headline, on its own: the delay is already in it
            real.config(text=f"{c['dep']:%H:%M}", fg=FG if c["live"] else DIM)
            # countdown colour answers "when do I leave?": walk time + safety buffer
            mins.config(text="now" if m <= 0 else f"in {m}'" if m < 100 else
                        f"in {m // 60}h{m % 60:02d}" if m < 24 * 60 else f"{c['dep']:%a}",
                        fg=leave_colour(m, walk, buffer))
            if not c["live"]:
                state = "timetable" if upcoming else "timetable only, no live data"
            elif c["delay"]:
                state = f"sched. {c['planned']:%H:%M} "
            else:
                state = "on time"
            sched.config(text=state)
            if c["live"] and c["delay"]:
                dly.config(text=f"{c['delay']:+d}", fg=LATE if c["delay"] > 0 else OK)
            else:
                dly.config(text="")
            bits = ["", short(c["start"])]
            if c["dest"]:
                bits.append(f"→ {short(c['dest'])}")
            if c["via"]:
                bits.append(f"via {c['via']}")
            if c["arr"]:
                bits.append(f"arr {c['arr']:%H:%M} ({int((c['arr'] - c['dep']).total_seconds() // 60)} min)")
            detail.config(text="  ·  ".join(bits))

        if self.err:
            self.status.config(text="offline – showing last data", fg=LATE)
        elif self.updated is None:
            self.status.config(text="loading…", fg=DIM)
        elif not shown:
            self.status.config(text="no matching departures right now", fg=WARN)
        elif upcoming:
            when = f"{start:%H:%M}" if start.date() == now.date() else f"{start:%a %H:%M}"
            self.status.config(text=f"coming up · checked {self.updated:%H:%M} · "
                                    f"every minute from {when}", fg=DIM)
        else:
            self.status.config(text=f"live data {self.updated:%H:%M:%S}", fg=DIM)


# ================================================================= about
ABOUT_TEXT = """Know when your bus really leaves.

Pünktli is a small always-on-top window for Swiss public transport. It shows the \
real, live departure time of your next bus, tram or train – not the timetable time \
with a delay tacked on – and counts down to the moment it actually leaves.

Pick your trips once and tick the routes or lines you care about. Pünktli lists your \
next trip's departures as soon as it starts, and updates them every minute shortly \
before you need to go.

Departure times are live predictions from the transport operators. Pünktli shows \
them as they come; it cannot make your bus punctual.

Not affiliated with SBB, ZVV or any transport company."""


class About(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title(f"About {APP_NAME}")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.after(800, lambda: self.attributes("-topmost", False))
        f = ttk.Frame(self, padding=16)
        f.pack(fill="both", expand=True)

        ttk.Label(f, text=APP_NAME, font=(STRONG[0], 18, STRONG[1])).pack(anchor="w")
        ttk.Label(f, text=f"Version {VERSION}", foreground="#666").pack(anchor="w")
        ttk.Label(f, text=ABOUT_TEXT, wraplength=420, justify="left").pack(anchor="w", pady=(10, 10))

        ttk.Label(f, text=f"Created by: {AUTHORS}").pack(anchor="w")
        self.link(f, f"Contact: {CONTACT}", f"mailto:{CONTACT}")
        ttk.Label(f, text="").pack()

        ttk.Label(f, text="Data sources", font=(UI_FONT, 9, "bold")).pack(anchor="w")
        self.link(f, "Live departures: transport.opendata.ch", "https://transport.opendata.ch")
        self.link(f, "Stops: opentransportdata.swiss (official service points)",
                  "https://opendata.swiss/en/dataset/service-point-v2")
        if "/" in GITHUB_REPO and not GITHUB_REPO.startswith("YOUR-"):
            self.link(f, f"Project page: github.com/{GITHUB_REPO}",
                      f"https://github.com/{GITHUB_REPO}")

        ttk.Separator(f).pack(fill="x", pady=12)
        row = ttk.Frame(f)
        row.pack(fill="x")
        self.check_btn = ttk.Button(row, text="Check for updates", command=self.check)
        self.check_btn.pack(side="left")
        self.install_btn = ttk.Button(row, text="Install and restart", command=self.install)
        self.status = ttk.Label(f, text="", foreground="#666", wraplength=420, justify="left")
        self.status.pack(anchor="w", pady=(8, 0))
        ttk.Button(f, text="Close", command=self.destroy).pack(anchor="e", pady=(12, 0))

    def link(self, parent, text, url):
        import webbrowser
        lab = ttk.Label(parent, text=text, foreground="#2a6fdb", cursor="hand2")
        lab.pack(anchor="w")
        lab.bind("<Button-1>", lambda e: webbrowser.open(url))

    def say(self, text):
        if self.winfo_exists():
            self.status.config(text=text)

    def check(self):
        if GITHUB_REPO.startswith("YOUR-"):
            self.say("Updates are not set up yet: GITHUB_REPO in puenktli.pyw "
                     "still points to a placeholder.")
            return
        self.check_btn.state(["disabled"])
        self.say("Checking GitHub…")
        if FROZEN:  # the .exe updates from the latest GitHub Release
            self.app.run_bg(lambda: updater.latest_release(GITHUB_REPO), self.checked)
        else:       # the script updates from the VERSION file on main
            self.app.run_bg(lambda: (updater.remote_version(GITHUB_REPO), None), self.checked)

    def checked(self, result, err):
        if not self.winfo_exists():
            return
        self.check_btn.state(["!disabled"])
        remote, self.download_url = result if result else (None, None)
        if err:
            if "404" in str(err) and FROZEN:
                self.say("No release has been published on GitHub yet.")
            else:
                self.say(f"Could not reach GitHub ({err}).")
        elif updater.parse_version(remote) > updater.parse_version(VERSION):
            self.say(f"Version {remote} is available (you have {VERSION}).")
            self.install_btn.pack(side="left", padx=8)
        else:
            self.say(f"You have the latest version ({VERSION}).")

    def install(self):
        if not messagebox.askyesno(APP_NAME, "Download the new version, install it and "
                                   "restart Pünktli?\nYour trips and settings are kept.",
                                   parent=self):
            return
        self.install_btn.state(["disabled"])
        self.check_btn.state(["disabled"])
        self.say("Downloading and installing…")
        if FROZEN:
            asset = self.download_url
            self.app.run_bg(lambda: updater.stage_update(asset, APP_DIR), self.installed)
        else:
            self.app.run_bg(lambda: updater.install(GITHUB_REPO, HERE), self.installed)

    def installed(self, backup, err):
        if err:
            self.say(f"Update failed: {err}\nYour current version was kept."
                     if FROZEN else
                     f"Update failed: {err}\nIf any files were already replaced, the "
                     f"previous version is in the .backup folder.")
            if self.winfo_exists():
                self.check_btn.state(["!disabled"])
            return
        if FROZEN:  # `backup` is the unpacked new version: let it swap itself in
            log(f"update staged in {backup}; handing over to the new version")
            self.say("Downloaded. Restarting with the new version…")
            updater.launch_app(os.path.join(backup, updater.EXE_NAME), "--apply-update",
                               APP_DIR, str(os.getpid()))
            self.app.after(500, self.app.quit_app)
            return
        log(f"updated; previous version backed up to {backup}")
        self.say("Installed. Restarting…")
        self.app.after(800, self.app.restart)


# ======================================================= autocomplete box
class StopEntry(ttk.Entry):
    """Entry with a dropdown of matching stops from the offline database."""

    def __init__(self, master, stops, variable, multi=False, **kw):
        super().__init__(master, textvariable=variable, **kw)
        self.stops, self.var, self.multi = stops, variable, multi
        self.pop = self.lb = None
        self.bind("<KeyRelease>", self.on_key)
        self.bind("<Down>", self.focus_list)
        self.bind("<Escape>", lambda e: self.hide())
        self.bind("<Return>", self.accept_first)
        self.bind("<FocusOut>", lambda e: self.after(250, self.maybe_hide))

    def part(self):
        text = self.var.get()
        return text.split(";")[-1].strip() if self.multi else text.strip()

    def on_key(self, e):
        if e.keysym in ("Down", "Up", "Return", "Escape", "Tab", "Shift_L", "Shift_R"):
            return
        q = self.part()
        matches = find_stops(self.stops, q) if len(q) >= 2 else []
        if matches:
            self.show(matches)
        else:
            self.hide()

    def show(self, matches):
        if self.pop is None:
            self.pop = tk.Toplevel(self)
            self.pop.overrideredirect(True)
            self.pop.attributes("-topmost", True)
            self.lb = tk.Listbox(self.pop, activestyle="dotbox", exportselection=False,
                                 font=(UI_FONT, 10))
            self.lb.pack(fill="both", expand=True)
            self.lb.bind("<ButtonRelease-1>", lambda e: self.pick_selected())
            self.lb.bind("<Return>", lambda e: self.pick_selected())
            self.lb.bind("<Escape>", lambda e: (self.hide(), self.focus_set()))
            self.lb.bind("<FocusOut>", lambda e: self.after(250, self.maybe_hide))
        self.lb.delete(0, "end")
        for m in matches:
            self.lb.insert("end", m)
        self.lb.configure(height=len(matches))
        self.pop.geometry(f"{max(self.winfo_width(), 280)}x{len(matches) * 21 + 4}"
                          f"+{self.winfo_rootx()}+{self.winfo_rooty() + self.winfo_height()}")
        self.pop.deiconify()

    def hide(self):
        if self.pop is not None:
            self.pop.destroy()
            self.pop = self.lb = None

    def maybe_hide(self):
        try:
            focus = self.focus_get()
        except (KeyError, tk.TclError):
            focus = None
        if focus not in (self, self.lb):
            self.hide()

    def focus_list(self, _):
        if self.lb is not None:
            self.lb.focus_set()
            self.lb.selection_set(0)
            self.lb.activate(0)
        return "break"

    def accept_first(self, _):
        if self.lb is not None and self.lb.size():
            self.pick(self.lb.get(0))
        return "break"

    def pick_selected(self):
        sel = self.lb.curselection() if self.lb is not None else ()
        if sel:
            self.pick(self.lb.get(sel[0]))

    def pick(self, name):
        if self.multi:
            parts = [p.strip() for p in self.var.get().split(";")][:-1] + [name]
            self.var.set("; ".join(p for p in parts if p))
        else:
            self.var.set(name)
        self.hide()
        self.focus_set()
        self.icursor("end")


# ============================================================== settings
def days_text(days):
    days = sorted(set(days))
    if not days:
        return "no days"
    if days == list(range(7)):
        return "every day"
    if days == list(range(5)):
        return "Mon–Fri"
    if days == [5, 6]:
        return "Sat–Sun"
    return ", ".join(DAYS[d] for d in days)


def line_sort(line):
    """Natural order: S2 before S12, Bus 31 before Bus 302."""
    m = re.match(r"(\D*)(\d*)(.*)", line)
    return (m.group(1), int(m.group(2) or 0), m.group(3))


MODE_TITLES = [("train", "Trains"), ("tram", "Trams"), ("bus", "Buses"), ("ship", "Boats"),
               ("cableway", "Cable cars & funiculars"), ("other", "Other")]


class ScrollList(ttk.Frame):
    """A fixed-height list that scrolls, for long lists of options."""

    def __init__(self, master, height=250):
        super().__init__(master)
        bg = ttk.Style().lookup("TFrame", "background") or "SystemButtonFace"
        self.canvas = tk.Canvas(self, height=height, highlightthickness=0, bg=bg)
        bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.item = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.item,
                                                                            width=e.width))
        self.canvas.configure(yscrollcommand=bar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        self.bind_all("<MouseWheel>", self._wheel, add="+")
        self.bind("<Destroy>", lambda e: e.widget is self and self.unbind_all("<MouseWheel>"))

    def _wheel(self, e):
        """Scroll when the pointer is anywhere over the list (also over its checkboxes)."""
        try:
            w = self.winfo_containing(e.x_root, e.y_root)
        except (KeyError, tk.TclError):
            return
        while w is not None and w is not self:
            w = w.master
        if w is self:
            self.canvas.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")

    def clear(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.canvas.yview_moveto(0)


class Settings(tk.Toplevel):
    """Trips & routes. Left: the trips, each with a one-line summary. Right, top to
    bottom: where (stops), when (days and time, said in a sentence), what to watch (a
    scrolling list, searched by itself once the stops are filled in), fine-tuning."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.cfg = copy.deepcopy(app.cfg)
        self.cur = None
        self.tick_vars = {}     # tick key -> BooleanVar
        self.line_dirs = {}     # stop board: line key -> its direction keys
        self.results = None     # (trip index, mode, start, end, departures) of the last search
        self._search_job = None
        self._loading = False
        self._searched = None
        self.cache = {}         # search key -> (mode, day, start, end, departures)
        self.names = {n for n, _, _ in app.stops}  # the stop list, to know a finished name
        self.title(f"{APP_NAME} – trips & routes")
        self.attributes("-topmost", True)
        self.after(800, lambda: self.attributes("-topmost", False))
        pad = dict(padx=6, pady=3)

        # ---- left: the trips
        left = ttk.Frame(self, padding=8)
        left.grid(row=0, column=0, sticky="ns")
        ttk.Label(left, text="Your trips", font=(UI_FONT, 10, "bold")).pack(anchor="w")
        self.lb = tk.Listbox(left, width=44, height=12, exportselection=False,
                             font=(UI_FONT, 9), activestyle="none")
        self.lb.pack(fill="y", expand=True, pady=(4, 0))
        self.lb.bind("<<ListboxSelect>>", self.on_select)
        b = ttk.Frame(left)
        b.pack(fill="x", pady=(6, 0))
        self.add_btn = ttk.Button(b, text="Add…", width=8, command=self.add_menu)
        self.add_btn.pack(side="left")
        ttk.Button(b, text="Remove", width=8, command=self.remove).pack(side="left", padx=4)
        ttk.Label(left, text="Between trips, Pünktli lists the next one\nto start.",
                  foreground="#666", justify="left").pack(anchor="w", pady=(8, 0))

        # ---- right: one trip
        form = ttk.Frame(self, padding=(4, 8, 8, 8))
        form.grid(row=0, column=1, sticky="nsew")
        self.columnconfigure(1, weight=1)
        self.vars = {k: tk.StringVar() for k in
                     ("name", "from", "to", "time", "before", "after", "walk", "buffer",
                      "filter")}
        self.mode = tk.StringVar(value="route")
        self.direct = tk.BooleanVar()
        self.dayvars = [tk.BooleanVar() for _ in DAYS]

        top = ttk.Frame(form)
        top.pack(fill="x")
        ttk.Label(top, text="Name").pack(side="left", padx=(6, 6))
        ttk.Entry(top, textvariable=self.vars["name"], width=28).pack(side="left")

        where = ttk.LabelFrame(form, text=" 1  Where ", padding=6)
        where.pack(fill="x", pady=(8, 0))
        kind = ttk.Frame(where)
        kind.grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Radiobutton(kind, text="Route from A to B", value="route", variable=self.mode,
                        command=self.mode_changed).pack(side="left")
        ttk.Radiobutton(kind, text="Lines at a stop", value="board", variable=self.mode,
                        command=self.mode_changed).pack(side="left", padx=(14, 0))
        self.from_label = ttk.Label(where)
        self.from_label.grid(row=1, column=0, sticky="w", **pad)
        self.from_entry = StopEntry(where, app.stops, self.vars["from"], width=46)
        self.from_entry.grid(row=1, column=1, sticky="w", **pad)
        self.to_label = ttk.Label(where, text="To")
        self.to_label.grid(row=2, column=0, sticky="w", **pad)
        self.to_entry = StopEntry(where, app.stops, self.vars["to"], width=46)
        self.to_entry.grid(row=2, column=1, sticky="w", **pad)
        self.swap_btn = ttk.Button(where, text="⇅ Swap", width=8, command=self.swap)
        self.swap_btn.grid(row=1, column=2, rowspan=2, sticky="w", padx=(0, 4))
        self.where_hint = ttk.Label(where, foreground="#666")
        self.where_hint.grid(row=3, column=1, columnspan=2, sticky="w", padx=6)

        when = ttk.LabelFrame(form, text=" 2  When ", padding=6)
        when.pack(fill="x", pady=(8, 0))
        row = ttk.Frame(when)
        row.pack(fill="x")
        ttk.Label(row, text="On").pack(side="left", padx=(6, 4))
        for d, v in zip(DAYS, self.dayvars):
            ttk.Checkbutton(row, text=d, variable=v, command=self.fields_changed).pack(
                side="left")
        ttk.Label(row, text="   leaving at").pack(side="left")
        ttk.Entry(row, textvariable=self.vars["time"], width=6).pack(side="left", padx=4)
        ttk.Label(row, text="(HH:MM)", foreground="#666").pack(side="left")
        self.when_text = ttk.Label(when, foreground="#444", wraplength=560, justify="left")
        self.when_text.pack(anchor="w", padx=6, pady=(6, 0))

        watch = ttk.LabelFrame(form, text=" 3  What to watch ", padding=6)
        watch.pack(fill="both", expand=True, pady=(8, 0))
        bar = ttk.Frame(watch)
        bar.pack(fill="x")
        ttk.Label(bar, text="Filter").pack(side="left", padx=(6, 4))
        ttk.Entry(bar, textvariable=self.vars["filter"], width=16).pack(side="left")
        self.direct_box = ttk.Checkbutton(bar, text="Direct connections only",
                                          variable=self.direct, command=self.direct_changed)
        self.direct_box.pack(side="left", padx=(14, 0))
        ttk.Button(bar, text="Search again", command=self.find).pack(side="right")
        self.info = ttk.Label(watch, foreground="#444", wraplength=560, justify="left")
        self.info.pack(anchor="w", padx=6, pady=(6, 4))
        small = self.winfo_screenheight() < 900  # e.g. 1366×768: keep Save on screen
        self.list = ScrollList(watch, height=150 if small else 230)
        self.list.pack(fill="both", expand=True)

        fine = ttk.LabelFrame(form, text=" Fine-tuning ", padding=6)
        fine.pack(fill="x", pady=(8, 0))
        for i, (k, label) in enumerate((("before", "Go live … min before"),
                                        ("after", "Stay live … min after"),
                                        ("walk", "Walk to the stop (min)"),
                                        ("buffer", "Orange … min before I must go"))):
            ttk.Label(fine, text=label).grid(row=i // 2, column=(i % 2) * 2, sticky="w", **pad)
            ttk.Entry(fine, textvariable=self.vars[k], width=5).grid(
                row=i // 2, column=(i % 2) * 2 + 1, sticky="w", padx=(0, 18), pady=3)

        bottom = ttk.Frame(self, padding=8)
        bottom.grid(row=1, column=0, columnspan=2, sticky="e")
        ttk.Button(bottom, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(bottom, text="Save", command=self.save).pack(side="right", padx=6)

        for k in ("time", "before", "after"):
            self.vars[k].trace_add("write", lambda *a: self.fields_changed())
        for k in ("from", "to"):
            self.vars[k].trace_add("write", lambda *a: self.stops_changed())
        self.vars["filter"].trace_add("write",
                                      lambda *a: None if self._loading else self.render_results())

        self.refresh_list()
        if self.cfg["trips"]:
            self.select(0)
        else:
            self.add("route")
        self.after(50, self.keep_on_screen)

    def keep_on_screen(self):
        """Windows may open it low on the screen, hiding Save: move it up if needed."""
        if not self.winfo_exists():
            return
        self.update_idletasks()
        h, w = self.winfo_height(), self.winfo_width()
        x = min(max(0, self.winfo_x()), max(0, self.winfo_screenwidth() - w))
        y = min(max(0, self.winfo_y()), max(0, self.winfo_screenheight() - h - 60))
        if (x, y) != (self.winfo_x(), self.winfo_y()):
            self.geometry(f"+{x}+{y}")

    # ---- the trip list
    def summary(self, t):
        board = t["mode"] == "board"
        where = ("; ".join(short(s) for s in t["stops"]) if board else
                 f"{short(t['from'])} → {short(t['to'])}") or "no stops yet"
        n = len(t.get("watch") or [])
        what = f"{n} ticked" if n else ("all lines" if board else "all options")
        warn = "  ⚠ never shows" if not t["days"] else ""
        return f"{t['name']} · {days_text(t['days'])} {t['time']} · {what}{warn}", where

    def refresh_list(self):
        self.lb.delete(0, "end")
        for t in self.cfg["trips"]:
            line, where = self.summary(t)
            self.lb.insert("end", line)
            self.lb.insert("end", "     " + where)
        for i, t in enumerate(self.cfg["trips"]):
            self.lb.itemconfig(2 * i + 1, foreground="#777", selectforeground="#ddd")
            if not t["days"]:
                self.lb.itemconfig(2 * i, foreground="#B00000")
        if self.cur is not None:
            self.lb.selection_set(2 * self.cur)

    def on_select(self, _):
        sel = self.lb.curselection()
        if not sel or sel[0] // 2 == self.cur:
            if self.cur is not None:  # keep the highlight on the trip's first line
                self.lb.selection_clear(0, "end")
                self.lb.selection_set(2 * self.cur)
            return
        self.commit()
        self.select(sel[0] // 2)

    def select(self, i):
        self.cur = i
        self.refresh_list()
        self.mode.set(self.cfg["trips"][i]["mode"])
        self.load_trip_fields()

    def add_menu(self):
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Route from A to B…", command=lambda: self.add("route"))
        m.add_command(label="Lines at a stop…", command=lambda: self.add("board"))
        m.tk_popup(self.add_btn.winfo_rootx(),
                   self.add_btn.winfo_rooty() + self.add_btn.winfo_height())

    def add(self, mode):
        self.commit()
        name = "New route" if mode == "route" else "New stop"
        self.cfg["trips"].append(dict(copy.deepcopy(NEW_TRIP), name=name, mode=mode))
        self.select(len(self.cfg["trips"]) - 1)

    def remove(self):
        if self.cur is None:
            return
        del self.cfg["trips"][self.cur]
        self.cur = None
        if self.cfg["trips"]:
            self.select(0)
        else:
            self.add("route")

    # ---- the form
    def load_trip_fields(self):
        t = self.cfg["trips"][self.cur]
        board = t["mode"] == "board"
        self.results, self.tick_vars, self.line_dirs = None, {}, {}  # nothing of the last trip
        self._loading = True
        self.vars["name"].set(t["name"])
        self.vars["from"].set("; ".join(t["stops"]) if board else t["from"])
        self.vars["to"].set(t["to"])
        for k in ("time", "before", "after", "walk", "buffer"):
            self.vars[k].set(str(t[k]))
        for d, var in enumerate(self.dayvars):
            var.set(d in t["days"])
        self.direct.set(bool(t.get("direct")))
        self.vars["filter"].set("")
        self._loading = False
        self.apply_mode_labels()
        self.show_saved()
        self.fields_changed()
        cached = self.cache.get(self.search_key())
        if cached is not None:  # searched before in this window: no new query
            self.results = (self.cur, *cached)
            self.render_results()
        elif self.stops_complete():
            self.find()

    def apply_mode_labels(self):
        board = self.mode.get() == "board"
        self.from_label.config(text="Stop" if board else "From")
        self.from_entry.multi = board
        self.where_hint.config(text="Several stops: separate them with ;" if board else "")
        for w in (self.to_label, self.to_entry):
            w.grid() if not board else w.grid_remove()
        self.swap_btn.state(["disabled"] if board else ["!disabled"])
        self.direct_box.state(["disabled"] if board else ["!disabled"])

    def form_trip(self):
        """The trip as the form shows it now (not saved yet)."""
        t = dict(self.cfg["trips"][self.cur])
        t["days"] = [i for i, v in enumerate(self.dayvars) if v.get()]
        for k in ("time", "before", "after"):
            t[k] = self.vars[k].get().strip()
        return t

    def fields_changed(self):
        """Say in words when the trip is live."""
        if self._loading or self.cur is None:
            return
        self.after_idle(self.update_summary)
        t = self.form_trip()
        try:
            t["before"], t["after"] = int(t["before"]), int(t["after"])
            start, _, end = trip_window(t, datetime.now().date())
        except (ValueError, KeyError):
            self.when_text.config(text="Leaving time: write it as 07:30.", foreground="#B00000")
            return
        if not t["days"]:
            self.when_text.config(text="No days ticked: this trip never shows.",
                                  foreground="#B00000")
            return
        self.when_text.config(
            foreground="#444",
            text=f"Live {days_text(t['days'])} {start:%H:%M}–{end:%H:%M}: departures update "
                 f"every minute. Before that, while it is the next trip, they are listed "
                 f"ahead and checked every 5 minutes.")
        self.schedule_search()

    def stops_changed(self):
        if not self._loading:
            self.schedule_search()

    def schedule_search(self, delay=900):
        """Search by itself once the stops are filled in (after typing stops for a bit)."""
        if self._search_job:
            self.after_cancel(self._search_job)
        self._search_job = self.after(delay, self._auto_search)

    def search_key(self):
        return (self.mode.get(), self.vars["from"].get().strip(),
                self.vars["to"].get().strip() if self.mode.get() == "route" else "",
                self.vars["time"].get().strip(), tuple(v.get() for v in self.dayvars),
                self.vars["before"].get().strip(), self.vars["after"].get().strip())

    def stops_complete(self):
        """Only whole stop names from the list (half-typed text never starts a search).
        Without a stop list, searching is left to the button."""
        if self.mode.get() == "board":
            parts = [p.strip() for p in self.vars["from"].get().split(";") if p.strip()]
        else:
            parts = [self.vars["from"].get().strip(), self.vars["to"].get().strip()]
        return bool(parts) and all(parts) and all(p in self.names for p in parts)

    def _auto_search(self):
        self._search_job = None
        if self.cur is None or not self.winfo_exists() or not self.stops_complete():
            return
        try:
            parse_hhmm(self.vars["time"].get())
        except ValueError:
            return
        key = self.search_key()
        if key in self.cache:  # back to something searched before: no new query
            self._searched = key
            self.commit()
            self.results = (self.cur, *self.cache[key])
            self.render_results()
        elif key != self._searched:
            self.find()

    def swap(self):
        """Origin <-> destination, e.g. turn the morning trip into the evening one."""
        a, b = self.vars["from"].get(), self.vars["to"].get()
        self.vars["from"].set(b)
        self.vars["to"].set(a)

    def direct_changed(self):
        self.render_results()

    def mode_changed(self):
        self.commit()
        self.load_trip_fields()

    def commit(self):
        if self.cur is None:
            return
        t = self.cfg["trips"][self.cur]
        t["name"] = self.vars["name"].get().strip() or "Trip"
        old_mode = t["mode"]
        t["mode"] = self.mode.get()
        text = self.vars["from"].get()
        before = (old_mode, t["from"], t["to"], list(t["stops"]))
        if t["mode"] == "board":
            t["stops"] = [s.strip() for s in text.split(";") if s.strip()]
        else:
            t["from"] = text.split(";")[0].strip()
            t["to"] = self.vars["to"].get().strip()
        t["time"] = self.vars["time"].get().strip()
        for k in ("before", "after", "walk", "buffer"):
            try:
                t[k] = max(0, int(self.vars[k].get()))
            except ValueError:
                pass
        t["days"] = [i for i, v in enumerate(self.dayvars) if v.get()]
        t["direct"] = bool(self.direct.get()) and t["mode"] == "route"
        if (t["mode"], t["from"], t["to"], t["stops"]) != before:
            # ticks belong to the old stops: they would hide everything now
            t["watch"], self.tick_vars, self.line_dirs = [], {}, {}
            return
        t["watch"] = self.ticked()

    def tick_var(self, value):
        """A tick; ticking it updates the trip's summary on the left at once."""
        v = tk.BooleanVar(value=value)
        v.trace_add("write", lambda *a: self.after_idle(self.update_summary))
        return v

    def update_summary(self):
        if self.cur is None or not self.winfo_exists():
            return
        t = dict(self.cfg["trips"][self.cur], watch=self.ticked(),
                 days=[i for i, v in enumerate(self.dayvars) if v.get()],
                 name=self.vars["name"].get().strip() or "Trip", time=self.vars["time"].get())
        line, _ = self.summary(t)
        i = 2 * self.cur
        self.lb.delete(i)
        self.lb.insert(i, line)
        self.lb.itemconfig(i, foreground="#B00000" if not t["days"] else "")
        self.lb.selection_clear(0, "end")
        self.lb.selection_set(i)

    def ticked(self):
        """The ticks to save. At a stop: a line with no direction ticked means every
        direction; with some ticked, just those."""
        done, watch = set(), []
        for lk, dirs in self.line_dirs.items():
            done.update([lk, *dirs])
            if self.tick_vars[lk].get():
                picked = [d for d in dirs if self.tick_vars[d].get()]
                watch += picked or [lk]
        watch += [k for k, v in self.tick_vars.items() if k not in done and v.get()]
        return watch

    # ---- what to watch
    def show_saved(self):
        """Before (or without) a search: the saved ticks, so they are kept."""
        self.list.clear()
        self.tick_vars, self.line_dirs = {}, {}
        for k in self.cfg["trips"][self.cur]["watch"]:
            self.tick_vars[k] = v = self.tick_var(value=True)
            ttk.Checkbutton(self.list.inner, text=k.replace(": ", " from "), variable=v).pack(
                anchor="w", pady=2)
        if not self.cfg["trips"][self.cur]["watch"]:
            self.info.config(text="Fill in the stops: the options are searched by themselves.")

    def find(self):
        if self.cur is None:
            return
        self.commit()
        t = copy.deepcopy(self.cfg["trips"][self.cur])
        try:
            parse_hhmm(t["time"])
        except ValueError:
            self.info.config(text="Write the leaving time as 07:30 to see what runs then.")
            return
        if not trip_ready(t):
            self.info.config(text="Fill in the stops: the options are searched by themselves.")
            return
        self._searched = key = self.search_key()
        today = datetime.now().date()
        day = next((today + timedelta(days=d) for d in range(7)
                    if not t["days"] or (today + timedelta(days=d)).weekday() in t["days"]), today)
        start, target, end = trip_window(t, day)
        self.info.config(text="Searching…")
        cur, mode = self.cur, t["mode"]
        if mode == "route":
            times, limit = [start, target], 16
        else:  # a long board from the start of the window, so rare lines turn up too
            times, limit = [start], 300
        self.app.run_bg(lambda: fetch_trip(t, times, limit, filtered=False),
                        lambda res, err: self.found(cur, mode, day, start, end, res, err, key))

    def found(self, cur, mode, day, start, end, res, err, key=None):
        if not self.winfo_exists() or cur != self.cur or mode != self.mode.get():
            return
        if err:
            busy = "429" in str(err)
            self.info.config(text="The timetable service is busy (too many requests). Press "
                                  "“Search again” in a minute." if busy else
                                  f"Could not search: {err}")
            return
        self.commit()  # keep what was ticked while searching
        self.cache[key] = (mode, day, start, end, res)
        self.results = (cur, mode, day, start, end, res)
        self.render_results()

    def render_results(self):
        if self.cur is None or not self.results or self.results[0] != self.cur:
            return
        self.cfg["trips"][self.cur]["watch"] = self.ticked() if self.tick_vars else \
            self.cfg["trips"][self.cur]["watch"]
        _, mode, day, start, end, res = self.results
        (self.render_route if mode == "route" else self.render_board)(day, start, end, res)

    def _filter_ok(self, *texts):
        f = norm(self.vars["filter"].get().strip())
        return not f or any(f in norm(x) for x in texts)

    def _leftovers(self, watched, found):
        missing = [k for k in watched if k not in found]
        if missing:
            ttk.Label(self.list.inner, text="Ticked earlier, not seen in this search:",
                      foreground="#666").pack(anchor="w", pady=(10, 2))
        for k in missing:
            self.tick_vars[k] = v = self.tick_var(value=True)
            ttk.Checkbutton(self.list.inner, text=k.replace(": ", " from "), variable=v).pack(
                anchor="w", padx=12, pady=2)

    def render_route(self, day, start, end, res):
        watched = list(self.cfg["trips"][self.cur]["watch"])
        in_window = [c for c in res if start <= c["planned"] <= end] or res
        if self.direct.get():
            in_window = [c for c in in_window if c["transfers"] == 0]
        groups = {}
        for c in drop_detours(in_window):
            g = groups.setdefault(c["sig"], dict(c, times=[], mins=[], paths=[]))
            g["times"].append(f"{c['planned']:%H:%M}")
            if c["minutes"] is not None:
                g["mins"].append(c["minutes"])
            if c["path"] and c["path"] not in g["paths"]:
                g["paths"].append(c["path"])
        self.list.clear()
        self.tick_vars, self.line_dirs = {}, {}
        shown = 0
        for g in sorted(groups.values(), key=lambda g: g["planned"]):
            visible = self._filter_ok(g["sig"], *g["paths"])  # the filter only hides
            shown += visible
            mins = g["mins"] or [0]
            dur = f"{min(mins)} min" if min(mins) == max(mins) else f"{min(mins)}–{max(mins)} min"
            ways = "\n".join("   " + ("direct" if "|" not in p else
                                      "then " + sig_text(p.split(" | ", 1)[1]))
                             for p in g["paths"])
            times = ", ".join(g["times"][:8]) + (" …" if len(g["times"]) > 8 else "")
            self.tick_vars[g["sig"]] = v = self.tick_var(value=g["sig"] in watched)
            cb = ttk.Checkbutton(self.list.inner, variable=v,
                                 text=f"{g['sig'].replace(': ', ' from ')}    journey {dur}\n"
                                      f"{ways}\nleaves {times}")
            if visible:
                cb.pack(anchor="w", pady=4)
        self._leftovers(watched, set(groups))
        n, k = len(groups), len([s for s in watched if s in groups])
        what = (f"Nothing ticked, so all {n} options are shown. Tick some to show only those."
                if not watched else f"Showing the {len(watched)} ticked option(s)"
                + (f" ({k} of the {n} found here)." if n else "."))
        self.info.config(text=f"{day:%a %d %b} {start:%H:%M}–{end:%H:%M}: {n} option(s) by the "
                              f"first vehicle you board. {what}"
                              + (f"  Filter: {shown} shown." if self.vars['filter'].get() else ""))

    def render_board(self, day, start, end, res):
        watched = list(self.cfg["trips"][self.cur]["watch"])
        old = {k for k in watched if " | " not in k}  # 0.2.0 ticks: "Bus 31 → Hegibach"
        stops = {}
        for c in res:
            dirs = stops.setdefault(c["start"], {}).setdefault(c["lines"], {})
            dirs.setdefault(c["dest"], []).append(f"{c['planned']:%H:%M}")
        self.list.clear()
        self.tick_vars, self.line_dirs = {}, {}
        found, n_lines = set(), 0
        for stop, lines in stops.items():
            ttk.Label(self.list.inner, text=f"At {stop}", font=(UI_FONT, 10, "bold")).pack(
                anchor="w", pady=(6, 0))
            for mode, title in MODE_TITLES:
                names = sorted((ln for ln in lines if line_mode(ln) == mode), key=line_sort)
                if not names:
                    continue
                visible = [ln for ln in names if self._filter_ok(ln, *lines[ln])]
                if visible:
                    ttk.Label(self.list.inner, text=title, foreground="#666").pack(
                        anchor="w", padx=8, pady=(4, 0))
                for ln in names:  # every line keeps its tick; the filter only hides rows
                    n_lines += ln in visible
                    self._line_row(stop, ln, lines[ln], watched, old, found, ln in visible)
        self._leftovers([k for k in watched if k not in found], found)
        total = sum(len(v) for v in stops.values())
        span = (f"{res[0]['planned']:%H:%M}–{res[-1]['planned']:%H:%M}" if res else "")
        if not watched:
            what = f"Nothing ticked, so all {total} lines are shown. Tick the ones you want."
        else:
            what = f"Showing only the ticked lines ({len(watched)} ticked)."
        self.info.config(text=f"{day:%a %d %b}, {span}: {total} line(s). {what} A ticked "
                              f"line shows its directions: tick one to narrow it down.")

    def _line_row(self, stop, ln, dirs, watched, old, found, visible=True):
        lk = line_key(stop, ln)
        dir_keys = {d: line_key(stop, ln, d) for d in dirs}
        old_hit = [d for d in dirs if f"{ln} → {d}" in old]
        on = lk in watched or any(dir_keys[d] in watched for d in dirs) or bool(old_hit)
        found.update([lk, *dir_keys.values(), *(f"{ln} → {d}" for d in old_hit)])
        row = ttk.Frame(self.list.inner)
        if visible:
            row.pack(fill="x", anchor="w", padx=14)
        self.tick_vars[lk] = v = self.tick_var(value=on)
        times = sorted(t for ts in dirs.values() for t in ts)
        sub = ttk.Frame(row)

        def toggle():
            sub.pack(anchor="w", padx=24) if v.get() else sub.pack_forget()
        ttk.Checkbutton(row, variable=v, command=toggle,
                        text=f"{ln}    {', '.join(times[:6])}{' …' if len(times) > 6 else ''}"
                        ).pack(anchor="w")
        for d in sorted(dirs):
            k = dir_keys[d]
            self.tick_vars[k] = dv = self.tick_var(value=k in watched or d in old_hit)
            ttk.Checkbutton(sub, variable=dv, text=f"→ {short(d)}   ({len(dirs[d])}×)").pack(
                anchor="w")
        self.line_dirs[lk] = list(dir_keys.values())
        toggle()

    def save(self):
        self.commit()
        for t in self.cfg["trips"]:
            try:
                parse_hhmm(t["time"])
            except ValueError:
                messagebox.showerror(APP_NAME,
                                     f"“{t['name']}”: time must look like 07:30", parent=self)
                return
            if not trip_ready(t):
                messagebox.showerror(APP_NAME,
                                     f"“{t['name']}”: fill in the stop(s)", parent=self)
                return
        never = [t["name"] for t in self.cfg["trips"] if not t["days"]]
        if never and not messagebox.askyesno(
                APP_NAME, "No days are ticked for: " + ", ".join(f"“{n}”" for n in never) +
                ". These never show.\n\nSave anyway?", parent=self):
            return
        self.app.apply_config(self.cfg)
        self.destroy()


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
