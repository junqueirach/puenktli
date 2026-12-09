<div align="center">

<img src="assets/puenktli.png" alt="Pünktli icon: a bus inside a countdown ring" width="96">

# Pünktli

**Know when your bus/train/tram *really* leaves.**

A tiny always-on-top desktop window for Swiss public transport that shows the
**real, live departure time** of your next bus, tram or train, and tells you when to leave.

[![Download](https://img.shields.io/github/v/release/junqueirach/puenktli?label=download&color=EB0000)](https://github.com/junqueirach/puenktli/releases/latest)
![Platform](https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white)
![Data](https://img.shields.io/badge/data-transport.opendata.ch-red)
[![Release build](https://github.com/junqueirach/puenktli/actions/workflows/release.yml/badge.svg)](https://github.com/junqueirach/puenktli/actions/workflows/release.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

<img src="docs/widget-board.png" alt="Pünktli showing live tram departures at Zürich Bellevue" width="370">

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

Pünktli appears by itself shortly before your commute, counts down to the *real*
departure, and goes away again afterwards. The scheduled time is still there, but
only as a footnote.

## Features

- ⏱️ **Real departure time first.** Live predictions from the operators; the delay sits next to it as a small red `+11`.
- 🚦 **Tells you when to leave.** The countdown uses your walking time: 🟢 time to spare · 🟠 leave soon · 🔴 leave now (or run).
- 🕒 **Lives next to the clock.** A tray icon shows the minutes left in the same colours; hover it for the line, real time and delay. Hide the widget completely if you like.
- 🗺️ **Route trips (A → B).** Options are grouped by the first vehicle you board, e.g. *Tram 9*, *S11* or *Bus 31*. Pünktli picks the fastest change for each departure and shows the journey time.
- 🚏 **Departure-board trips.** The next departures at one or more stops you pick.
- ⇅ **Swap button.** Turn the morning trip into the evening one in one click.
- 📅 **Shows up on its own.** From *N* minutes before your leave time, on the days you choose.
- 🔎 **Offline stop autocomplete** for all 2,600+ stops in Canton Zürich. Tolerates typos and missing umlauts (`buelach`, `oerlikon nord`).
- ↘️ **Resizable.** Drag the corner and the text scales with it. Drag anywhere else to move it.
- 🔄 **Self-updating.** *About → Check for updates* installs new versions in one click.

## Screenshots

| Route trip | Choosing what to watch |
|:---:|:---:|
| <img src="docs/widget-route.png" width="330" alt="Route trip in the widget"> | <img src="docs/settings.png" width="460" alt="Trips and routes settings"> |

## Getting started (Windows)

1. Download **`Puenktli-<version>-windows.zip`** from the
   [latest release](https://github.com/junqueirach/puenktli/releases/latest).
2. Unzip it into a folder of your own, e.g. `Documents\Pünktli`. Avoid `Program Files`,
   because Pünktli needs to be able to update its own folder.
3. Double-click **`Puenktli\Puenktli.exe`**. On first start the **Trips & routes**
   window opens so you can set up your commute.

> **"Windows protected your PC"?** Pünktli isn't code-signed, so SmartScreen may warn
> the first time. Click **More info → Run anyway**.
>
> **Tray icon hidden?** Windows 11 puts new icons under the **^** arrow next to the
> clock. Drag the red Pünktli icon from there onto the taskbar once.
>
> **Start with Windows:** press `Win + R`, type `shell:startup`, and put a shortcut to
> `Puenktli.exe` in the folder that opens.

<details>
<summary><b>Run from source instead</b></summary>

Install **Python 3.9 or newer** from [python.org](https://www.python.org/downloads/), then:

```bash
git clone https://github.com/junqueirach/puenktli.git
cd puenktli
pip install -r requirements.txt   # optional: tray icon (pystray, Pillow)
pythonw puenktli.pyw
```

Without the optional packages, everything works except the tray icon.

</details>

## How to use it

### Set up a trip

Right-click the widget (or the tray icon) → **Trips & routes…**

| Field | What it means |
|---|---|
| **Show** | *Routes from A to B* (journey planner) or *Departures at stop(s)* (departure board) |
| **From / To** | Start typing and pick a stop from the list. **⇅ Swap** exchanges them. For a departure board, list several stops separated by `;` (e.g. a train station and the bus stop in front of it). |
| **I want to leave at** | Your usual departure time, e.g. `07:30` |
| **Start showing … min before** | When the widget wakes up (default 30) |
| **Keep showing … min after** | When it goes back to sleep (default 15) |
| **Walk to the stop** | Minutes you need to reach the stop |
| **Orange warning … min before I must go** | How early the countdown turns orange (default 3) |
| **Days** | Which weekdays the trip applies to |

Then press **Find options**. For a route, Pünktli lists each first vehicle you can
board (e.g. *S11 from Zürich Stadelhofen · journey 16 min · direct*, or
*S15 · journey 31 min · then S8 from Zürich HB*) with the departure times in that
window. Tick the ones you want to watch; if nothing is ticked, everything is shown.
Press **Save**.

Add as many trips as you like, e.g. *To work* in the morning and *Home* in the evening.

### Reading the widget

```
Bus 33    18:20 +11               in 9'
sched. 18:09 · Bahnhof Wiedikon · arr 18:37 (17 min)
```

- **`18:20`**: the real predicted departure (grey if there is no live data). **`+11`** is the delay.
- **`in 9'`**: minutes until it actually leaves, coloured by when *you* must go. With a
  4-minute walk and a 3-minute warning:

  | Countdown | Colour | Meaning |
  |---|---|---|
  | more than 7' | 🟢 green | time to spare |
  | 5'–7' | 🟠 orange | get ready, leave soon |
  | 4' or less | 🔴 red | leave now, or run |

- The small line shows the scheduled time, the stop, any change, and the arrival time with the journey length.

At most one red departure is listed, so the ones you can still catch stay visible.

### The tray icon

| Between trips | During a trip |
|:---:|:---:|
| <img src="assets/puenktli.png" width="48" alt="App icon"> | <img src="assets/tray-example.png" width="48" alt="Tray icon showing 7 minutes"> |
| the app icon | minutes until the next departure you can catch, in the leave colour |

Left-click shows or hides the widget; right-click opens the menu. Hovering shows
e.g. *Tram 9 · 07:31 (+3) · in 7'*.

### Right-click menu

| Item | Action |
|---|---|
| Trips & routes… | Edit your trips |
| Show trip now (30 min) | Show a trip immediately, outside its usual time |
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
3. The **Release** workflow builds the Windows app on GitHub, checks that it starts,
   and attaches `Puenktli-<version>-windows.zip` plus its `.sha256` checksum to the
   release for that tag. Review the release notes and publish it.

The Windows app updates from the latest release's zip and refuses a download whose
SHA-256 doesn't match. Copies run from source compare `VERSION` on `main`.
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

Settings live in `%APPDATA%\Pünktli\config.json` for the Windows app, or next to
`puenktli.pyw` when run from source. Besides your trips, it holds:

| Key | Default | Meaning |
|---|---|---|
| `show` | `3` | Number of departures listed |
| `refresh_seconds` | `60` | How often live data is reloaded while a trip is shown |
| `tray` | `true` | Icon next to the clock |
| `hidden` | `false` | Widget hidden, tray icon only |
| `position`, `size` | – | Remembered window position and size |

Errors are written to `app.log` in the same folder.

## Privacy

Pünktli has no account, no tracking and no analytics. It only talks to:

- **transport.opendata.ch**, for departures and connections, while a trip is shown;
- **github.com**, only when you click *Check for updates*.

## Project structure

```
puenktli.pyw          the app (widget, tray, settings, about)
updater.py            self-update from GitHub
icons.py              draws the app and tray icons
VERSION               current version number
assets/               icon files
data/stops.json       offline stop list for autocomplete
tools/build_stops.py  rebuilds the stop list from official data
tools/build_exe.py    builds the Windows app and release zip
.github/workflows/    CI: builds and attaches release files on each v* tag
docs/                 screenshots
```

## Known limitations

- Developed and tested on **Windows**. The source may run on macOS or Linux, but that hasn't been tried.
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

## License

[MIT](LICENSE) © 2026 Luiz Junqueira. Free to use, change and share.

## Authors

Created by **Luiz Junqueira & Claude AI**.
Contact: [junqueira.ch@gmail.com](mailto:junqueira.ch@gmail.com)

---

<div align="center"><sub>Made in Canton Zürich, for everyone whose bus is never quite <i>pünktlich</i>.</sub></div>
