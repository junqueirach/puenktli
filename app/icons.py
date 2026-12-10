"""
Pünktli icon drawing (needs Pillow).

- app_icon(size)              the app icon: a bus inside a countdown ring, red & white
- minutes_icon(text, colour)  the tray icon during a trip: minutes left on a coloured tile
- save_ico(path)              writes a multi-size Windows .ico

Shapes are designed on a 100 x 100 grid and drawn 4x larger, then scaled down,
for smooth edges at every size.
"""

import os

from PIL import Image, ImageDraw, ImageFont

RED, WHITE, TRACK = "#EB0000", "#FFFFFF", "#F26B6B"
TRAY_COLOURS = {"green": "#1E8E3E", "orange": "#E07800", "red": "#EB0000"}
SS = 4  # supersampling factor


def _canvas(size):
    img = Image.new("RGBA", (size * SS, size * SS), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img), size * SS / 100.0


def _finish(img, size):
    return img.resize((size, size), Image.LANCZOS)


def app_icon(size=256):
    img, d, k = _canvas(size)
    s = lambda *v: [x * k for x in v]  # noqa: E731  grid units -> pixels

    d.rounded_rectangle(s(0, 0, 100, 100), radius=22 * k, fill=RED)
    # countdown ring: faint track, then 3/4 white arc with round ends
    d.ellipse(s(12, 12, 88, 88), outline=TRACK, width=round(8 * k))
    d.arc(s(12, 12, 88, 88), start=-90, end=180, fill=WHITE, width=round(8 * k))
    for cx, cy in ((50, 16), (16, 50)):
        d.ellipse(s(cx - 4, cy - 4, cx + 4, cy + 4), fill=WHITE)
    # bus front
    d.rounded_rectangle(s(36, 31, 64, 66), radius=6 * k, fill=WHITE)
    d.rounded_rectangle(s(40, 35, 60, 48), radius=2 * k, fill=RED)
    for cx in (42, 58):
        d.ellipse(s(cx - 2.5, 55.5, cx + 2.5, 60.5), fill=RED)
    d.rounded_rectangle(s(39, 65, 45, 70), radius=1 * k, fill=WHITE)
    d.rounded_rectangle(s(55, 65, 61, 70), radius=1 * k, fill=WHITE)
    return _finish(img, size)


def _bold_font(px):
    for name in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            continue
    return ImageFont.load_default(size=px)


def minutes_icon(text, colour="red", size=64):
    """Tile in the leave colour with the minutes left written on it."""
    img, d, k = _canvas(size)
    d.rounded_rectangle([0, 0, 100 * k, 100 * k], radius=22 * k,
                        fill=TRAY_COLOURS.get(colour, colour))
    px = round((78 if len(text) <= 1 else 64 if len(text) == 2 else 46) * k)
    font = _bold_font(px)
    box = d.textbbox((0, 0), text, font=font)
    w, h = box[2] - box[0], box[3] - box[1]
    d.text(((100 * k - w) / 2 - box[0], (100 * k - h) / 2 - box[1]), text,
           font=font, fill=WHITE)
    return _finish(img, size)


def save_ico(path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    big = app_icon(256)
    big.save(path, sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40),
                          (48, 48), (64, 64), (128, 128), (256, 256)])
    return path


if __name__ == "__main__":  # python -m app.icons  -> regenerates assets/
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # the project
    print(save_ico(os.path.join(here, "assets", "puenktli.ico")))
    app_icon(512).save(os.path.join(here, "assets", "puenktli.png"))
    minutes_icon("7", "orange", 256).save(os.path.join(here, "assets", "tray-example.png"))
