<div align="center">

# 🚏 Pünktli

**Know when your bus *really* leaves.**

A tiny always-on-top desktop window for Swiss public transport that shows the
**real, live departure time** of your next bus, tram or train and counts down to it.

![Python](https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white)
![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)
![Data](https://img.shields.io/badge/data-transport.opendata.ch-red)
![Version](https://img.shields.io/badge/version-0.1.1-blue)

<img src="docs/widget-board.png" alt="Pünktli showing live tram departures at Zürich Bellevue" width="370">

</div>

---

## Why Pünktli?

Because my bus is **always late**. Zürich traffic jams see to that. And I'd rather
not freeze to death at the bus stop waiting for it.

Timetable apps show you **`18:09 +11`**: the scheduled time, with the delay tacked on.
You still have to do the maths, open the app again, and guess when to really walk out
the door.

I wanted a **small window in the corner of my screen** that just tells me the truth:

> **`18:20`** · *in 7'*: the time the bus is actually predicted to leave, and how long
> until then.

So now I keep working until Pünktli turns orange, then leave. I get to the stop just
before the bus, not ten minutes before it in the cold. ❄️🚌

Pünktli appears by itself shortly before your commute, counts down to the *real*
departure, and goes away again afterwards. The scheduled time is still there, but
only as a footnote.

## Features

- ⏱️ **Real departure time first.** Live predictions from the operators, with the countdown based on them.
- 🎨 **Colour at a glance.** <span>🟢</span> on time · <span>🔴</span> late · <span>🟠</span> leave now · grey = timetable only, no live data.
- 🗺️ **Route trips (A → B).** Every connection the journey planner finds: bus, tram, S-Bahn and train, including nearby stops and changes.
- 🚏 **Departure-board trips.** The next departures at one or more stops you pick.
- ☑️ **Watch only what you take.** Tick the routes or lines you care about and ignore the rest.
- 📅 **Shows up on its own.** From *N* minutes before your leave time, on the days you choose.
- 🚶 **Walking time.** Hides departures you can no longer catch.
- 🔎 **Offline stop autocomplete** for all 2,600+ stops in Canton Zürich. Tolerates typos and missing umlauts (`buelach`, `oerlikon nord`).
- ↘️ **Resizable.** Drag the corner and the text scales with it. Drag anywhere else to move it.
- 🔄 **Self-updating.** Checks this GitHub repository and installs new versions in one click.
- 📦 **Zero dependencies.** Plain Python standard library.

## Screenshots

| Route trip | Choosing what to watch |
|:---:|:---:|
| <img src="docs/widget-route.png" width="330" alt="Route trip in the widget"> | <img src="docs/settings.png" width="460" alt="Trips and routes settings"> |

## Getting started

### 1. Install Python

Install **Python 3.9 or newer** from [python.org](https://www.python.org/downloads/).
The standard installer already includes everything Pünktli needs (Tkinter).

### 2. Get Pünktli

**Download:** click **Code → Download ZIP** above and unzip it anywhere, e.g. `Documents\Pünktli`.

**Or clone:**

```bash
git clone https://github.com/junqueirach/puenktli.git
```

### 3. Run it

Double-click **`puenktli.pyw`**. The `.pyw` extension runs without a console window.

On first start the **Trips & routes** window opens so you can set up your commute.

> **Start with Windows:** press `Win + R`, type `shell:startup`, and put a shortcut to
> `puenktli.pyw` in the folder that opens.

## How to use it

### Set up a trip

Right-click the widget → **Trips & routes…**

| Field | What it means |
|---|---|
| **Show** | *Routes from A to B* (journey planner) or *Departures at stop(s)* (departure board) |
| **From / To** | Start typing and pick a stop from the list. For a departure board, list several stops separated by `;` (e.g. a train station and the bus stop in front of it). |
| **I want to leave at** | Your usual departure time, e.g. `07:30` |
| **Start showing … min before** | When the widget wakes up (default 30) |
| **Keep showing … min after** | When it goes back to sleep (default 15) |
| **Walk to the stop** | Minutes you need to reach the stop; departures you can't make are hidden |
| **Days** | Which weekdays the trip applies to |

Then press **Find options**. Pünktli lists every route (or every line and direction)
running in that time window. Tick the ones you want to watch; if nothing is ticked,
everything is shown. Press **Save**.

Add as many trips as you like, e.g. *To work* in the morning and *Home* in the evening.

### Reading the widget

```
Bus 33    18:20                in 7'
11' late (sched. 18:09) · Bahnhof Wiedikon · arr 18:37
```

- **`18:20`**: the real predicted departure. Red if late, green if on time, grey if there is no live data.
- **`in 7'`**: minutes until it actually leaves. It turns orange when it's time to go.
- The small line shows the scheduled time, the stop, any change points and the arrival time.

### Right-click menu

| Item | Action |
|---|---|
| Trips & routes… | Edit your trips |
| Show trip now (30 min) | Show a trip immediately, outside its usual time |
| Refresh now | Reload live data |
| Reset size | Back to the default size |
| About Pünktli… | Version, credits and **Check for updates** |
| Quit | Close Pünktli |

## Updates

Right-click → **About Pünktli…** → **Check for updates**.

Pünktli compares its local `VERSION` file with the one on this repository's `main`
branch. If a newer version exists, **Install and restart** will:

1. download it and check that it's valid,
2. back up the current files to `.backup/<old version>/`,
3. install the new files and restart.

Your personal settings (`config.json`) are never touched.

<details>
<summary><b>For maintainers: publishing an update</b></summary>

1. Commit your changes.
2. Raise the number in `VERSION` (e.g. `0.1.0` → `0.2.0`).
3. Push to `main`.

Every installed copy will offer the update the next time someone clicks **Check for updates**.
The repository must stay public, and `GITHUB_REPO` at the top of `puenktli.pyw` must name it.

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

Settings live in `config.json` next to the script. It's created on first start and
ignored by git. Besides your trips, it holds:

| Key | Default | Meaning |
|---|---|---|
| `show` | `3` | Number of departures listed |
| `refresh_seconds` | `60` | How often live data is reloaded while a trip is shown |
| `position`, `size` | – | Remembered window position and size |

Errors are written to `app.log`.

## Privacy

Pünktli has no account, no tracking and no analytics. It only talks to:

- **transport.opendata.ch**, for departures and connections, while a trip is shown;
- **github.com**, only when you click *Check for updates*.

## Project structure

```
puenktli.pyw          the app (widget, settings, about)
updater.py            self-update from GitHub
VERSION               current version number
data/stops.json       offline stop list for autocomplete
tools/build_stops.py  rebuilds the stop list from official data
docs/                 screenshots
```

## Known limitations

- Developed and tested on **Windows**. It may run on macOS or Linux, but that hasn't been tried.
- Only one trip is shown at a time. If two trip windows overlap, the first one in the list wins.
- A ticked route is an exact combination of lines and change points.
- Live predictions are only as good as the operators' data; some departures are timetable-only.

## Data sources & credits

- Live departures and connections: [transport.opendata.ch](https://transport.opendata.ch), a free
  Swiss public transport API by Opendata.ch. Please keep `refresh_seconds` reasonable.
- Stop list: [opentransportdata.swiss service points](https://opendata.swiss/en/dataset/service-point-v2),
  the official Swiss open data for public transport.

Pünktli is an independent project and is not affiliated with SBB, ZVV or any transport company.

## Authors

Created by **Luiz Junqueira & Claude AI**.
Contact: [junqueira.ch@gmail.com](mailto:junqueira.ch@gmail.com)

---

<div align="center"><sub>Made in Canton Zürich, for everyone whose bus is never quite <i>pünktlich</i>.</sub></div>
