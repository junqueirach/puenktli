# Pünktli

*Know when your bus really leaves.*

A small always-on-top desktop window that shows the **real departure time** of your
next bus, tram or train in Switzerland. It shows the live, delay-adjusted time,
not the timetable time with "+11" added. It counts down to when the vehicle
actually leaves.

## Features

- **Route trips**: origin → destination. Shows every connection the journey planner
  finds (bus, tram, S-Bahn, trains, including nearby stops).
- **Departure-board trips**: the next departures at one or more stops.
- Tick only the routes or lines you care about.
- The widget appears automatically *N* minutes before your leave time, on the days you choose.
- "Walk to the stop" time hides departures you can no longer catch.
- Stop names autocomplete offline, tolerating missing umlauts and typos
  (`buelach`, `oerlikon nord`).
- Drag to move. Drag the ◢ corner to resize (text scales with it). Right-click for the menu.

## Run

Needs Python 3.9+ (standard library only, nothing to install).

```
pythonw puenktli.pyw          # no console window
python  puenktli.pyw --preview 0   # show trip #0 right now (testing)
```

On first start the settings window opens. Right-click the widget → **Trips & routes…**
to change trips later. To start with Windows, put a shortcut to `puenktli.pyw`
in the folder that opens with `Win+R` → `shell:startup`.

## Updates

Right-click → **About Pünktli…** → **Check for updates**. Pünktli compares its
`VERSION` file with the one on the `main` branch on GitHub. If GitHub has a newer
version, **Install and restart** downloads it, checks it, and backs up the current
files to `.backup/<old version>/`. Your `config.json` is never touched.

To publish an update: push your changes to `main` and raise the number in `VERSION`
(e.g. `1.0.0` → `1.1.0`). The repository must be public, and `GITHUB_REPO` at the top
of `puenktli.pyw` must name it (`user/repo`).

A backup of the previous version is kept in `.backup/<version>/`.

## Stop list

`data/stops.json` contains every public-transport stop in Canton Zürich, taken from the
official Swiss service-point list. To rebuild it or add cantons:

```
python tools/build_stops.py ZH AG SZ
```

Stops outside the list can still be typed in by hand.

## Data sources

- Live departures and connections: [transport.opendata.ch](https://transport.opendata.ch)
  (free, no key; please keep `refresh_seconds` reasonable)
- Stop list: [opentransportdata.swiss service points](https://opendata.swiss/en/dataset/service-point-v2)

Settings are stored in `config.json` next to the script (ignored by git). Errors go to `app.log`.

## Authors

Created by Luiz Junqueira & Claude AI.  
Contact: junqueira.ch@gmail.com
