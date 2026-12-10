"""How a line looks: its name, its kind of vehicle, its badge and pictogram."""

from .base import *  # noqa: F401,F403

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


def line_name(category, number):
    category, number = (category or "").strip(), (number or "").strip()
    if number.isdigit() and (number.startswith("0") or len(number) >= 4):
        number = ""  # a train's own number (EC 000019), not a line: group as "EC"
    if category in CATEGORY_NAMES:
        return CATEGORY_NAMES[category] + number
    return f"{category}{number}" or "?"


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


TRANSPORT = {"Bus": "bus", "Tram": "tram", "Boat": "ship", "Funicular": "cableway"}


TRAIN_CATS = {"S", "SN", "R", "RE", "IR", "IC", "EC", "ICE", "ICN", "IRE", "EN", "NJ", "TGV",
              "RJ", "RJX", "PE", "EXT", "RB", "D", "CNL", "GEX", "BEX", "VAE", "RX", "OGV"}


def line_mode(line):
    """The API's kind of vehicle for a line name ("Bus 31" -> bus, "S11" -> train), or
    "other" when the category is not one Pünktli knows (a cable car code, say)."""
    first = line.split(" ")[0]
    if first in TRANSPORT:
        return TRANSPORT[first]
    return "train" if re.match(r"[A-Z]*", line).group(0) in TRAIN_CATS else "other"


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
