<div align="center">

<img src="assets/puenktli.png" alt="Pünktli icon: a bus inside a countdown ring" width="96">

# Pünktli

**Know when your bus/train/tram *really* leaves.**

A tiny always-on-top desktop window for Swiss public transport that shows the
**real, live departure time** of your next bus, tram or train, and tells you when to leave.

[![Download](https://img.shields.io/github/v/release/junqueirach/puenktli?label=download&color=EB0000)](https://github.com/junqueirach/puenktli/releases/latest)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-0078D6)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Data](https://img.shields.io/badge/data-transport.opendata.ch-red)
[![Release build](https://github.com/junqueirach/puenktli/actions/workflows/release.yml/badge.svg)](https://github.com/junqueirach/puenktli/actions/workflows/release.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

<img src="docs/widget-mixed.png" alt="Pünktli at Zürich Oerlikon: Tram 10 at 14:09 (scheduled 14:08, +1), Bus 768 at 14:11 (+1) and IC 1 at 14:16 (+1), with countdowns of 5, 7 and 12 minutes" width="413">

<sub>A tram, a bus and a train at Zürich Oerlikon: the big time is the real one, the delay sits with the timetable time below.</sub>

</div>

---

## Why Pünktli?

Because my bus is **always late** (thank you traffic jams). And I'd rather
not freeze to death at the bus stop waiting for it.

Timetable apps show you **`18:09 +11`**: the scheduled time, with the delay tacked on.
You still have to do the maths, open the app again, and guess when to really walk out
the door. And you need to keep updating it to see real time info.

I wanted a **small window in the corner of my screen** that just tells me the truth:

> **`18:20`** · *in 7'*: the time the bus is actually predicted to leave, and how long
> until then.

So now I keep working until Pünktli turns orange, then leave. I get to the stop just
before the bus, not ten minutes before it in the cold. ❄️🚌

Pünktli always shows your next trip's departures, goes live shortly before your
commute, counts down to the *real* departure, and moves on to the next trip
afterwards. The scheduled time is still there, but only as a footnote.

## Features

- ⏱️ **Real departure time first.** Live predictions from the operators; the timetable time sits below it with the delay in red: `sched. 14:08 +1`.
- 🚦 **Tells you when to leave.** The countdown uses your walking time: 🟢 time to spare · 🟠 leave soon · 🔴 leave now (or run).
- 🕒 **Lives next to the clock.** A tray icon shows the minutes left in the same colours; hover it for the line, real time and delay. Hide the widget completely if you like.
- 🗺️ **Route trips (A → B).** Options are grouped by the first vehicle you board, e.g. *Tram 9*, *S11* or *Bus 31*. Pünktli picks the fastest change for each departure and shows the journey time. Detours are left out, and *Direct connections only* keeps the ones without a change.
- 🚏 **Lines at a stop.** A stop's timetable cut down to the lines you pick, and if you like to some of their directions, at one or more stops. Handy at big stations with dozens of lines.
- 🧭 **Settings that explain themselves.** Each trip has a one-line summary; the options are searched as soon as the stops are filled in; a sentence says when the trip is live and what will be shown.
- ⇅ **Swap button.** Turn the morning trip into the evening one in one click.
- 📅 **Always ready.** Your next trip's departures are listed as soon as Pünktli starts; from *N* minutes before your leave time they update every minute, on the days you choose.
- 🚦 **Lines as on the timetable.** A small mode tile (train, bus, tram, boat) and the line as sbb.ch shows it: `S11` framed, `B 485`, `IR 36` in red. Zürich trams in their VBZ line colours.
- 🔎 **Offline stop autocomplete** for all 2,600+ stops in Canton Zürich. Tolerates typos and missing umlauts (`buelach`, `oerlikon nord`).
- ↘️ **Resizable.** Drag the corner and the text scales with it. Drag anywhere else to move it.
- ➖ **Minimise to the tray.** The **–** button hides the widget; click the tray icon to bring it back.
- 🐧 **Windows and Linux.** A ready-to-run download for each; or run it from source with Python.
- 🔄 **Self-updating.** *About → Check for updates* installs new versions in one click.

## Screenshots

| Route trip (A → B) | Lines at a stop |
|:---:|:---:|
| <img src="docs/widget-route.png" width="345" alt="Route trip in the widget: S2, S16, and S7 then IR 36 to Zürich Flughafen"> | <img src="docs/widget-board.png" width="345" alt="Trams at Zürich Bellevue: Tram 9, 15 and 5 with delays"> |

**Choosing what to watch** (here: Tram 4 at Zürich Bellevue, only towards Rehalp):

<img src="docs/settings.png" width="640" alt="Trips and routes settings: Tram 4 at Zürich, Bellevue ticked, narrowed to the direction Rehalp">

## What's new in 0.3.1

- **Lines at a stop:** pick lines, then optionally their directions, at one or more stops.
- **A clearer settings window:** sections *Where · When · What to watch · Fine-tuning*,
  automatic search, a filter for long lists, and a summary for each trip.
- **Always something to see:** the next trip's departures are listed as soon as Pünktli
  starts, not only shortly before you leave.
- **Lines look like on sbb.ch**, with a tile for the kind of vehicle; Zürich trams in
  their VBZ colours.
- **The delay goes with the scheduled time** (`sched. 18:09 +11`), so the big time is
  always the real one.
- **No more detours:** an option with a change is dropped when a direct one is as fast;
  *Direct connections only* for routes.
- **Minimise button**, and the widget can live in the tray only.
- **Tidier code:** the app is split into one file per part (`app/`), to make the
  next revisions easier.
- **Linux build**, and the Windows app is now compiled with Nuitka instead of
  PyInstaller, whose exes antivirus scanners often flag by mistake.

Your 0.2.0 settings keep working: ticked lines are taken over.

## Getting started (Windows)

> On Linux? See [Getting started (Linux)](#getting-started-linux).

1. Download **`Puenktli-<version>-windows.zip`** from the
   [latest release](https://github.com/junqueirach/puenktli/releases/latest).
2. Unzip it into a folder of your own, e.g. `Documents\Pünktli`. Avoid `Program Files`,
   because Pünktli needs to be able to update its own folder.
3. Double-click **`Puenktli\Puenktli.exe`**. On first start the **Trips & routes**
   window opens so you can set up your commute.

> **"Windows protected your PC"?** Pünktli isn't code-signed, so SmartScreen may warn
> the first time. Click **More info → Run anyway**.
>
> **Checked on VirusTotal:** every release's `Puenktli.exe` is scanned before it is
> published. 0.3.1: [0 of 56 security vendors](https://www.virustotal.com/gui/file/b4494471b54e8636eccc8a8c29214f887f56a165623c10b317d098fb57e16e77)
> flagged it. The release notes list the SHA-256 of every download.
>
> **Tray icon hidden?** Windows 11 puts new icons under the **^** arrow next to the
> clock. Drag the red Pünktli icon from there onto the taskbar once.
>
> **Start with Windows:** press `Win + R`, type `shell:startup`, and put a shortcut to
> `Puenktli.exe` in the folder that opens.

## Getting started (Linux)

1. Download **`Puenktli-<version>-linux-x64.tar.gz`** and its `.sha256` from the
   [latest release](https://github.com/junqueirach/puenktli/releases/latest)
   (built on Ubuntu 22.04; runs on glibc 2.35 and newer).
2. Check and unpack it into a folder of your own:
   ```bash
   sha256sum -c Puenktli-*-linux-x64.tar.gz.sha256
   tar xzf Puenktli-*-linux-x64.tar.gz -C ~/Applications   # or any folder you own
   ~/Applications/Puenktli/Puenktli
   ```
3. Settings are kept in `~/.config/Pünktli/`.

> **Tray icon:** GNOME needs the *AppIndicator and KStatusNotifierItem Support*
> extension; without a tray the widget still works on its own.
> The Linux build is new in 0.3.1 and hasn't been tried on a real desktop yet:
> reports from X11 and Wayland (XWayland) are welcome.

<details>
<summary><b>Run from source instead</b></summary>

Install **Python 3.10 or newer** from [python.org](https://www.python.org/downloads/), then:

```bash
git clone https://github.com/junqueirach/puenktli.git
cd puenktli
pip install -r requirements.txt   # optional: tray icon (pystray, Pillow)
pythonw puenktli.pyw              # Linux: python3 puenktli.pyw
```

On Linux, install Tk first: `sudo apt install python3-tk`. Without the optional
packages, everything works except the tray icon.

A copy run from source keeps its settings and log in the `local/` folder next to
`puenktli.pyw`. The code itself is in `app/`, one file per part; see
[Project structure](#project-structure).

</details>

## How to use it

### Set up a trip

Right-click the widget (or the tray icon) → **Trips & routes…**

On the left are your trips, each with a one-line summary (*To work · Mon–Fri 07:30 ·
2 ticked*). A trip with no days ticked is shown in red, because it never appears.
**Add…** asks which kind you want:

- **Route from A to B**: the journey planner's connections between two stops.
- **Lines at a stop**: the departures of the lines you pick at one or more stops. This
  is a stop's timetable, cut down to what you need. It helps at big stations with
  dozens of lines.

Then fill in the four sections on the right:

| Section | What goes in it |
|---|---|
| **1 Where** | *From* and *To* (**⇅ Swap** exchanges them), or the stop(s): start typing and pick from the list. Several stops are separated by `;`, e.g. a station and the bus stop in front of it. |
| **2 When** | The days, and the time you want to leave, e.g. `07:30`. A sentence below says when the trip is live: *Live Mon–Fri 07:00–07:45*. |
| **3 What to watch** | Searched by itself as soon as the stops are filled in. Tick what you want; with nothing ticked, everything is shown, and the text above the list says so. A **filter** box narrows long lists. |
| **Fine-tuning** | *Go live … min before* (30) and *Stay live … min after* (15) the leaving time; *Walk to the stop* in minutes; *Orange … min before I must go* (3). |

**Routes** are listed by the first vehicle you board (e.g. *S11 from Zürich
Stadelhofen · journey 16 min · direct*, or *S15 · then S8 from Zürich HB*).
**Direct connections only** keeps the ones without a change. Detours are always left
out, even if ticked: an option with a change is dropped when another one leaves no
earlier and arrives no later with fewer changes (e.g. *Bus 80, then Bus 485* next to
the direct *Bus 485*).

**Lines at a stop** are grouped by kind (trains, trams, buses, boats) and listed with
their next departures. Tick a line to see all its departures. A ticked line shows its
directions: tick one or more of those to keep only them.

Changing the stops clears the ticks, because they belong to the old stops. Press
**Save** at the end.

> **Tip:** between trips, Pünktli lists the next trip to start. Remove trips you don't
> use, or tick what you want in each one.

### Reading the widget

<img src="docs/widget-row.png" width="365" alt="One row: S16, 13:42, in 12 minutes; below: sched. 13:41 +1, Stadelhofen, arr 13:59 (17 min)">

- **`S16`**: the line, as sbb.ch shows it, after a tile for the kind of vehicle.
  Changes are joined by `›`:

  <img src="docs/badges.png" width="420" alt="Line badges: tram 4 in its VBZ colour, bus B 31, S11 framed, IR 36 in red, boat, and S7 then IR 36">

- **`13:42`**: the real predicted departure, delay included (grey if there is no live data).
- **`sched. 13:41 +1`**: the timetable time and the delay, in red (green if early).
- **`in 12'`**: minutes until it actually leaves, coloured by when *you* must go. With a
  4-minute walk and a 3-minute warning:

  | Countdown | Colour | Meaning |
  |---|---|---|
  | more than 7' | 🟢 green | time to spare |
  | 5'–7' | 🟠 orange | get ready, leave soon |
  | 4' or less | 🔴 red | leave now, or run |

- The rest of the small line shows the stop, any change, and the arrival time with the journey length.

At most one red departure is listed, so the ones you can still catch stay visible.

### The tray icon

| Between trips | During a trip |
|:---:|:---:|
| <img src="assets/puenktli.png" width="48" alt="App icon"> | <img src="assets/tray-example.png" width="48" alt="Tray icon showing 7 minutes"> |
| the app icon | minutes until the next departure you can catch, in the leave colour |

Left-click shows or hides the widget; right-click opens the menu. The **–** in the
widget's top-right corner hides it to the tray too (or to the taskbar when the tray
icon is off). Hovering shows
e.g. *Tram 9 · 07:31 (sched. 07:28 +3) · in 7'*.

### Right-click menu

| Item | Action |
|---|---|
| Trips & routes… | Edit your trips |
| Show trip now (30 min) | Show a trip live immediately, outside its usual time |
| Refresh now | Reload live data |
| Reset size | Back to the default size |
| Icon next to the clock | Turn the tray icon on or off |
| Hide widget | Keep only the tray icon (click it to bring the widget back) |
| About Pünktli… | Version, credits and **Check for updates** |
| Quit | Close Pünktli |

## Updates

Right-click → **About Pünktli…** → **Check for updates**. If a newer release exists,
**Install and restart** downloads it, checks it, swaps it in and restarts. If anything
goes wrong, the previous version is put back. Your settings are never touched.

<details>
<summary><b>For maintainers: publishing an update</b></summary>

1. Commit your changes and raise the number in `VERSION` (e.g. `0.2.0` → `0.3.0`).
2. Push to `main`, then push a matching tag: `git tag v0.3.0 && git push origin v0.3.0`.
3. The **Release** workflow builds the Windows app (Nuitka) and the Linux app
   (PyInstaller) on GitHub, checks that each one starts, and attaches
   `Puenktli-<version>-windows.zip`, `Puenktli-<version>-linux-x64.tar.gz` and their
   `.sha256` checksums to a **draft** release for that tag. The draft's notes list the
   SHA-256 of both archives and of `Puenktli.exe`.
4. Upload `Puenktli.exe` to [VirusTotal](https://www.virustotal.com), add its score to
   the notes, and publish the release. Installed copies only see published releases.

Each app updates from the latest release's archive for its system and refuses a
download whose SHA-256 doesn't match. Copies run from source compare `VERSION` on `main`.
To build locally instead: `python tools/build_exe.py`. The repository must stay public.

</details>

## Stop database

`data/stops.json` holds every public-transport stop in **Canton Zürich**, taken from the
official Swiss service-point list (ATLAS). Rebuild it, or add other cantons, with:

```bash
python tools/build_stops.py            # Canton Zürich
python tools/build_stops.py ZH AG SZ   # several cantons
```

Stops that aren't in the list can still be typed in by hand. Pünktli works anywhere in Switzerland.

## Configuration

Settings live in `%APPDATA%\Pünktli\config.json` for the Windows app,
`~/.config/Pünktli/config.json` for the Linux app, or in the `local/` folder when run
from source. Besides your trips, it holds:

| Key | Default | Meaning |
|---|---|---|
| `show` | `3` | Number of departures listed |
| `refresh_seconds` | `60` | How often live data is reloaded while a trip is live (between trips: every 5 minutes) |
| `tray` | `true` | Icon next to the clock |
| `hidden` | `false` | Widget hidden, tray icon only |
| `position`, `size` | – | Remembered window position and size |

Errors are written to `app.log` in the same folder.

## Privacy

Pünktli has no account, no tracking and no analytics. It only talks to:

- **transport.opendata.ch**, for departures and connections of your next trip;
- **github.com**, only when you click *Check for updates*.

## Project structure

```
puenktli.pyw          starts the app (run this)
app/                  the app, one file per part:
  base.py               where it runs, its files, constants, settings and log
  lines.py              line names, badges and vehicle pictograms
  stops.py              offline stop list and stop search
  transit.py            timetable API, and what a trip shows and when
  widget.py             the always-on-top window and the tray icon
  settings.py           the Trips & routes window
  about.py              the About window and the update check
  updater.py            self-update from GitHub releases
  icons.py              draws the app and tray icons
local/                your settings and log when run from source (not in git)
VERSION               current version number
assets/               icon files
data/stops.json       offline stop list for autocomplete
tools/build_stops.py  rebuilds the stop list from official data
tools/build_exe.py    builds the app and its release archive (Windows: Nuitka, Linux: PyInstaller)
tests/                unit tests (python -m unittest discover tests)
.github/workflows/    CI: tests on every push; builds and attaches release files on each v* tag
docs/                 screenshots
REVISIONS.md          what changed in each revision, and what's still open
build/, dist/         made by tools/build_exe.py (not in git); dist/Puenktli/ is the built app
```

## Known limitations

- Developed and used daily on **Windows**. The Linux build (new in 0.3.1) is checked by CI under a virtual display only; macOS hasn't been tried.
- Only one trip is shown at a time. If two trip windows overlap, the first one in the list wins.
- The journey planner may skip a departure when another option leaves later but arrives earlier.
- Live predictions are only as good as the operators' data; some departures are timetable-only.
- The Windows app is a folder (about 40 MB unzipped). A single-file exe started far too slowly on PCs with strict antivirus.

## Data sources & credits

- Live departures and connections: [transport.opendata.ch](https://transport.opendata.ch), a free
  Swiss public transport API by Opendata.ch. Please keep `refresh_seconds` reasonable.
- Stop list: [opentransportdata.swiss service points](https://opendata.swiss/en/dataset/service-point-v2),
  the official Swiss open data for public transport.

Pünktli is an independent project and is not affiliated with SBB, ZVV or any transport company.

## Third-party software

The Windows app is compiled with [Nuitka](https://nuitka.net) (AGPL 3.0 with the
Nuitka Runtime Library Exception, which lets compiled programs keep their own licence);
the Linux app is packaged with [PyInstaller](https://pyinstaller.org) (GPL 2.0 or later,
with an exception that allows distributing apps built with it). Both bundle Python (PSF License),
Tcl/Tk (BSD-style), [pystray](https://github.com/moses-palmer/pystray) (LGPL 3.0) and
[Pillow](https://python-pillow.org) (MIT-CMU).

Line colours of Zürich trams are taken from the ZVV timetable data published by
Stadt Zürich (open data). The vehicle pictograms are Pünktli's own drawings.

## License

[MIT](LICENSE) © 2026 Luiz Junqueira. Free to use, change and share.

## Authors

Created by **Luiz Junqueira & Claude AI**.
Contact: [junqueira.ch@gmail.com](mailto:junqueira.ch@gmail.com)

---

<div align="center"><sub>Made in Canton Zürich, for everyone whose bus is never quite <i>pünktlich</i>.</sub></div>
