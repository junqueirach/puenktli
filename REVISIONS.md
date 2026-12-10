# Pünktli: changes for the next revision

Planned changes, collected between releases. Read this file at the start of a revision,
tick items off as they ship, and move finished ones to the release notes.

Current release: **v0.3.1** (published 2026-12-10; VirusTotal 0 of 56). Before:
v0.2.0 (2026-12-09). 0.3.1 holds everything below, items 1–6.
0.3.0 was built as a draft but never published. The user chose to skip it and
release 0.3.1, so users update once, to the newest code. The draft and the `v0.3.0`
tag were deleted. The 0.3.0 checklist below is kept as a record.

**0.3.1 draft (2026-12-10):** built by CI from `main` 149a4f6, tag `v0.3.1`; Windows,
Linux and the draft step passed.
- `Puenktli-0.3.1-windows.zip` SHA-256 `8b8cd2a3175cdafa561a4031fe8386f6a17fd34617ec94dbd8c1ff45ae1f3d19`
- `Puenktli.exe` SHA-256 `b4494471b54e8636eccc8a8c29214f887f56a165623c10b317d098fb57e16e77`
- `Puenktli-0.3.1-linux-x64.tar.gz` SHA-256 `5e416cd2e641cdd627a25017b8589240d46eee0cb5ad477ad777f9c35cf2a84e`
- A copy, checked against these, is on the user's PC in `dist/release/` (zip and unzipped).
- Release notes have the "New" list and the VirusTotal score (0 of 56, scanned by the
  user). Published on 2026-12-10, as the latest release.

## Release checklist for 0.3.0 (prepared 2026-12-09, for the user)

Everything below is committed on branch `revision-0.3.0`. Nothing has been pushed.

> **Rebuilt 2026-12-10** with item 5 (lines at a stop, new settings window, minimise
> button). The first-run test was repeated on this build. The 0.2.0 → 0.3.0 update
> test was not: it is from the 2026-12-09 build. The updater and the folder layout
> have not changed since. The Linux build is made only by CI (no Linux on this PC).
>
> **CI, 2026-12-10:** the first push showed the Linux app crashing at start
> (`bad cursor spec "size_nw_se"`, a Windows-only cursor). Fixed in e3be1ed; the next
> run passed on all three systems. After that: the trip summary updates as you tick,
> and the README and its screenshots describe 0.3.0. The local exe in `dist/` is from
> before these commits; the release uses CI's builds.

**Ready and tested on this PC (Windows 11):**
- All tests pass (`python -m unittest discover tests`, 22 tests).
- The Windows app was built with Nuitka through `python tools/build_exe.py`, into
  `dist/`:
  - `Puenktli-0.3.0-windows.zip`, 21.2 MB;
  - zip SHA-256 `1c53e4d3…05c7f`;
  - `Puenktli.exe` SHA-256 `03400166…4574`.
- First run of this build with an empty `APPDATA` (2026-12-10): it creates
  `config.json`, opens the new settings window fully on screen, and finds the
  example trip's options by itself.
- That build starts and stays up with nothing in app.log. Its window appears after
  0.8–1.1 s; the very first start of a new exe took 5.7 s (the antivirus scan).
- **Your installed 0.2.0 can update to it:**
  - 0.2.0's own updater downloaded this zip (`file://`), checked its SHA-256 and
    accepted the layout;
  - the handover swapped the folder and started 0.3.0;
  - no `.new` / `.old` folders were left behind.
- The PyInstaller (Linux) build arguments, run here on Windows, put all data in
  `_internal/`. The `.tar.gz` packing and the updater's unpacking of it work.
- Python 3.10: the syntax check of every file passed. Python 3.10 itself isn't
  installed here.

**Not tested here (no Linux, no WSL or Docker, no Python 3.10 on this PC):**
- the Linux app itself;
- the GitHub workflows;
- running on Python 3.10.

These run for the first time on GitHub.

**To publish:**
1. **Push the branch first.** The Tests workflow then runs on Linux (Python 3.10 and
   3.12) and Windows, including a start under a virtual display:
   `git push -u origin revision-0.3.0`
2. If the tests are green, merge and push `main`:
   `git checkout main && git merge --ff-only revision-0.3.0 && git push origin main`
3. **Tag the release.** This builds Windows (Nuitka) and Linux (PyInstaller), checks
   that both start, and creates a **draft** release with the checksums:
   `git tag v0.3.0 && git push origin v0.3.0`
4. In the draft:
   - upload `Puenktli.exe` from the release zip to VirusTotal and add its score;
   - then publish. Installed copies only see published releases.
5. **If the Linux job fails,** the draft is still made with the Windows files, and its
   notes say Linux is missing. You can publish that and fix Linux in 0.3.1. Or fix it
   now and move the tag to the fix while the release is still a draft:
   ```
   git tag -f v0.3.0 && git push -f origin v0.3.0
   ```
   This rebuilds from the fixed commit. Re-running the old run would rebuild the old
   commit. If the **Windows** job fails, no draft is made.
6. The SHA-256 values above are from the local build. CI's will differ, and only CI's
   count; they are in the draft's notes.

**Also checked:**
- **0.3.0's own updater** (the one all later updates depend on):
  - it picks the `-windows.zip` from a release that also lists the Linux files;
  - it stages the real zip and refuses a wrong checksum.
- **A first start with no settings**, as for a new user or in CI: the Trips & routes
  window opens and nothing is logged.
- **API use:** transport.opendata.ch has no fixed limit per client and only throttles
  apps that repeat a question every few seconds. Pünktli asks once a minute during a
  trip and every 5 minutes between trips.

**Waiting for you:**
- Do the line badges look right in the real app?
- Keep both "Home" and "To work"? They are almost the same trip, and "Home" has no
  ticks.
- Three temporary widget copies (`pythonw`) that Claude started couldn't be closed by
  Claude. Right-click → Quit on each, then start `dist\Puenktli\Puenktli.exe`.

GitHub had three README edits (made on the website) that this PC didn't have. They
are merged into the branch (`a4fbbd5`), so `main` fast-forwards and the push in
step 2 works.

---

---

## 1. Line badges in SBB / ZVV style

**Asked for:** show the line (e.g. `51`, `S6`, `485`) as a badge, as SBB/ZVV
signage and apps do, instead of plain text such as "Tram 51".

**What we know so far (to finish in the revision):**
- **Zürich trams (VBZ)** have a colour of their own per line: the line signal
  (*Liniensignal*). VBZ has used line colours since about 1900, before the numbers
  came in 1906, so a tram can be recognised from far away. The colours change over
  time (line 11 was white, yellow and brown before green in 1952), so take today's
  values from VBZ, not from old photos.
- **Other lines** (bus, S-Bahn, trains) use a plain badge in one colour (the user
  remembers blue with the number in white). Confirm the exact colour and shape for
  each mode (bus, S-Bahn, IR/IC, boat, cable car) before building it.
- **Where to confirm:**
  - VBZ / Stadt Zürich: the current line colours.
  - German Wikipedia, *Linienchronik der Strassenbahn Zürich*: a line-signal
    section for each line, with its history.
  - ZVV Design Manual "Info 2011" (zvv.ch PDF): line icon and line number as
    design elements on stop signs.
  - SBB design system "Lyne" (digital.sbb.ch): its components and pictograms.
  - Check whether the Swiss GTFS feed (opentransportdata.swiss) carries
    `route_color` / `route_text_color` for ZVV lines. If so, use the colours from
    the data instead of a hand-made table.
- **Other cities' trams** (Winterthur, Bern, Basel, Geneva…) have colours of their
  own. Fall back to the plain badge when a line isn't known.
- **Design notes:**
  - Draw the badge in the widget (Tk canvas: a rounded box with the number), and
    keep the small "›" chain for changes (`S6 › S11`).
  - Text colour on the badge must stay readable (white or black, picked by
    contrast).
  - Use colours only, no SBB/ZVV logos: Pünktli isn't affiliated with them.

**Sources:**
- [zueritoday.ch: the coloured number signs of Zürich trams](https://www.zueritoday.ch/zuerich/das-musst-du-zu-den-farbigen-nummernschildern-der-zuercher-trams-wissen-152895550)
- [Wikipedia (de): Linienchronik der Strassenbahn Zürich](https://de.wikipedia.org/wiki/Linienchronik_der_Strassenbahn_Z%C3%BCrich)
- [ZVV Design Manual Info 2011 (PDF)](https://www.zvv.ch/zvv-assets/stako/haltestelle/ZVV%20Design%20Manual%20Info%202011.pdf)
- [SBB Lyne design system](https://digital.sbb.ch/de/design-system/lyne/components/signet)

---

**Status (0.3.0):** done.
- **Colours:** the official `route_color` / `route_text_color` from the ZVV GTFS (Stadt
  Zürich open data, `vbz_fahrplandaten_gtfs`, FP2026 = FP2027). The national GTFS has
  no colours.
- **Scope:** only for trams the API says VBZ runs (field `operator`), so Bern's tram 7
  stays plain.
- **Look:** follows sbb.ch, checked 2026-12-09 on the user's own route. Each line gets
  a blue mode tile (train / bus / tram / boat, drawn by Pünktli, not SBB's icons), then:
  - long-distance trains: SBB product badge, red with white text ("IR 36");
  - RE: white frame and text; SN: yellow #FFDE15 frame and text (SBB's "negative"
    icons for dark backgrounds, from lyne-components and icons.app.sbb.ch);
  - S-Bahn: number in a thin frame ("S21");
  - bus: bold "B 485";
  - other trams: "T 7".
- `sig` / `lines` text is unchanged, so saved watch lists still match.
- Not confirmed: an official S-Bahn badge colour (none published by SBB or ZVV).

---

## 2. Linux support: in the code and as a download

**Code:**
- Paths: settings in `~/.config/Pünktli` (XDG: `$XDG_CONFIG_HOME`), not `%APPDATA%`.
- Guard the Windows-only parts:
  - `ctypes.windll` (DPI awareness, `_wait_for_exit` in the updater);
  - `iconbitmap` with an `.ico` (use `iconphoto` with the PNG on Linux);
  - Segoe UI fonts in the widget and in `icons.py` (fall back to DejaVu Sans).
- Tray icon: pystray on Linux needs AppIndicator (GNOME needs the AppIndicator
  extension) or falls back to Xorg. Without a tray, the widget must still work.
- Borderless window (`overrideredirect`), always on top, drag and resize: test on
  X11 and Wayland (XWayland).
- Updater: a Linux release is a `.tar.gz` with its `.sha256`. Swapping the folder
  works the same way; the new binary must keep its execute bit.

**Build and release:**
- CI: a Linux job on `ubuntu-22.04` (oldest runner, so the binary runs on glibc
  2.35 and newer) that builds, runs a smoke test under `xvfb-run` (still running
  after 20 s), and attaches `Puenktli-<version>-linux-x64.tar.gz` + `.sha256` to
  the release.
- CI on Ubuntu with Python 3.10 and 3.12 for tests from source.
- README: a Linux download section (`sudo apt install python3-tk` for source
  users; `sha256sum -c` to check the download).
- Reference: SRT Studio's `.github/workflows/linux-build.yml` does exactly this
  (Linux stays on PyInstaller there; see item 3).

**Status (0.3.0):** written, **but not yet run anywhere on Linux**. The CI jobs and
Python 3.10 run for the first time on the first push.
- Paths: XDG config dir.
- Windows-only parts: `windll` guarded; `iconphoto` with the PNG; DejaVu Sans
  fallback.
- Updater: picks `*-linux-x64.tar.gz`, unpacks it keeping the execute bit, and refuses
  links that leave the archive. It waits for the old process with `os.kill(pid, 0)`.
- CI: Linux build on ubuntu-22.04 with an xvfb smoke test; tests on Python 3.10 and
  3.12 (`tests.yml`).
- README: Linux section.

---

## 3. Compile the Windows app with Nuitka instead of PyInstaller

**Why (from MediaClinic and SRT Studio):** VirusTotal engines flagged every
PyInstaller exe with generic names. The flagged part was PyInstaller's loader,
which every exe built that way starts with, not the app's own code. MediaClinic
switched in build 3 of v0.19.5. Nuitka compiles the Python code to C and has no
such loader. Its exes scored 0 of 69, 0 of 71, 0 of 70, 0 of 62 and 0 of 69 on
VirusTotal. SRT Studio switched in v0.10.1 for the same reason.

**What has to change, as learned in those projects:**
- A Nuitka build sets no `sys.frozen`; it defines `__compiled__`. "Running as the
  app" must check both:
  `FROZEN = getattr(sys, "frozen", False) or "__compiled__" in globals()`.
- `sys.executable` in a Nuitka build names a `python.exe` that doesn't exist.
  Restart and the updater handoff must ask Windows for the program's own path.
  SRT Studio's "Restart now" started nothing until that was fixed.
- `sys._MEIPASS` doesn't exist: find bundled data (`data/stops.json`, `VERSION`,
  `assets/`) next to the compiled program instead.
- `PYINSTALLER_RESET_ENVIRONMENT` in `updater.launch_app` is no longer needed.
- CI: build with Nuitka on `windows-latest`, `--standalone` folder (not
  onefile), windowed, with the icon. Include the tk/tkinter plugin, the data
  files, and pystray/PIL. The zip is larger: about 32 MB instead of 20 MB in
  MediaClinic.
- Check the startup time on this PC again. Slow startup under the corporate
  antivirus was the reason for PyInstaller's folder + noarchive build.
- Release notes: VirusTotal score of the exe, and the SHA-256 of the zip and of
  the exe (as MediaClinic does).
- README "Third-party software": Nuitka (Apache 2.0).
- Linux may stay on PyInstaller, as in SRT Studio. The antivirus flags are a
  Windows problem.

**Status (0.3.0):** done.
- `FROZEN` also checks `__compiled__`. Restart uses the program path from Windows
  (`GetModuleFileNameW`).
- Bundled data goes in `_internal/`, next to the exe, so the 0.2.0 updater (which
  wants `Puenktli.exe` + `_internal`) can install 0.3.0.
- CI builds with Nuitka; release notes carry the SHA-256s and a VirusTotal line to
  fill in.
- README: third-party section. Correction to the notes above: Nuitka 4 is **AGPL 3.0 with
  the Nuitka Runtime Library Exception** (not Apache 2.0); the exception lets compiled
  programs keep their own licence, so Pünktli stays MIT.
- Tested on this PC, 2026-12-09:
  - local Nuitka 4.4.2 build (zig compiler, downloaded by Nuitka): 22 min the first
    time; the folder is 52 MB;
  - window after 0.9–1.4 s, against 2.1–11.6 s for the 0.2.0 PyInstaller build;
  - the 0.2.0 → 0.3.0 handover (`--apply-update`) swapped the folder, started the new
    version and cleaned up `.new` / `.old`;
  - the real `Puenktli-0.3.0-windows.zip` from `tools/build_exe.py` (21.2 MB) went
    through **0.2.0's own** `stage_update`: checksum verified, layout accepted; then the
    handover ran as above;
  - nothing in app.log.
- Still to do at release: the VirusTotal score of the CI-built exe.

---

## 4. Open from the 0.2.0 testing

- [x] Tray icon in the packaged app: there (checked by the user, 2026-12-09).
- [x] At most one red (unreachable) row, the tray counting down to the next
      catchable departure: **keep** (the user's decision, 2026-12-09).
- [x] The user's adjustment after testing 0.2.0: **always show the next trip**.
  - Before, the widget stayed empty ("appears at 17:00") until the trip's window
    opened.
  - Now the next trip's departures are listed right away, however far ahead, and
    checked every 5 minutes (every minute again after a failed check).
  - From "Update live from … min before" they update every minute.
  - Settings labels, About text and README changed to match.
- [x] The user's adjustment (2026-12-09): **the delay goes with the scheduled time**.
  - "17:33 +2" next to the real time read as 17:35.
  - The headline is now the real time alone, and the small line reads
    "sched. 17:31 +2" with the delay in colour.
  - Same in the tray tooltip.
- [x] The user's report (2026-12-09): "B 80 › B 485" listed although Bus 485 goes all
  the way.
  - It came from the "Home" trip, which has no ticks. Since the always-show-next
    change, "Home" (from 17:00) is the trip shown most of the day.
  - The journey planner also offers Bus 80 from Zürich Altstetten, Bahnhof to
    Tüffenwies, then the same 485: 17:16 → 17:36, like the direct 485.
  - Fixes:
    - **Detours are dropped:** another option leaves no earlier, arrives no later,
      with fewer changes, by the timetable. This applies even to ticked options (the
      user's decision: a detour never makes sense).
    - **"Direct connections only"** per trip (the user's idea).
    - **Ticks are cleared** when From/To change, not only on Swap.

---

## 5. Lines at a stop, a clearer settings window, a minimise button (2026-12-10)

**Asked for:**
- see the times of chosen lines at a stop, guided by the stop, like its timetable but
  only with the lines you pick (big stations have dozens);
- a settings window that is easier to understand;
- a minimise button that hides the widget to the tray.

**Decided with the user:**
- a stop board works like a trip (days and a time);
- lines are picked by line, then optionally by direction;
- settings stay one window, reorganised.

**Status:** done in code; 22 tests pass. Tried on a copy of the user's settings, from
source.
- **Ticks per stop:** `Stop | Line` (any direction) or `Stop | Line → destination`.
  0.2.0 ticks (`Line → destination`) still match at any stop. The settings window
  turns them into the new form, as a ticked line with that direction ticked
  (checked on "Tram 4 → Zürich, Bahnhofstrasse/HB" at Zürich, Central).
- **Busy stops:** 60 departures at Zürich HB cover only 42 minutes. Now:
  - the settings search reads 300 departures (about 3½ hours, 43 lines);
  - the widget reads 100, and only the kinds of vehicle that are ticked (the API's
    `transportations[]` filter; a funicular is a "cableway").
- **Long-distance trains** come with their train number (EC 000019), not a line
  number, so they are grouped as one line ("EC").
- **Settings window:**
  - Add asks the kind of trip;
  - each trip has a one-line summary, and one with no days shows in red;
  - sections 1 Where, 2 When (with a sentence saying when it is live), 3 What to
    watch, Fine-tuning;
  - the options are searched by themselves once the stops are filled in;
  - the list scrolls, has a filter, is grouped by kind of vehicle, and says in words
    what is shown;
  - Save warns about trips that never show;
  - a busy timetable service (HTTP 429) is explained.
- **Minimise button** ("–", top right of the widget): hides it to the tray. Without a
  tray it goes to the taskbar, with a frame until it is restored. Both paths tested.
- **API note:** during the many tests on 2026-12-10, transport.opendata.ch answered
  "429 Too Many Requests" for a while, for connections only. To keep queries down,
  settings search only once whole stop names are chosen (not while typing) and reuse
  a search already made in the same window. The widget's own rate was not measured.
- **Fixed after review:** removing a trip no longer passes its ticks to the next one;
  a widget board with ticks reads up to 3 pages ahead until it has enough departures
  of the ticked lines (checked: EC at Zürich HB, 2 pages); a ticked line of a kind
  Pünktli doesn't know (a cable car code) turns the vehicle filter off rather than
  losing it; on screens under 900 px high the list is shorter so Save stays visible.
- **To do:**
  - the user should try the new window on their own trips.

---

## 6. A tidier project folder, the code split by part (0.3.1, in progress, 2026-12-10)

**Asked for:** organize the app folder so things are easy to find, keeping in mind that
the code keeps being revised.

**Done (branch `revision-0.3.1`):**
- `puenktli.pyw` only starts the app. The code is in `app/`, one file per part:
  `base` (where it runs, files, constants, settings, log), `lines` (names, badges,
  pictograms), `stops` (stop list and search), `transit` (the API, and what a trip
  shows and when), `widget` (the window and tray), `settings` (Trips & routes),
  `about`, `updater` and `icons`. `app/__init__.py` lists them.
- Nothing changes for users: same exe name, same `_internal/` data folder, same
  settings place.
- `VERSION` is 0.3.1 on this branch, so a local build can't be mistaken for the
  0.3.0 release.
- A copy run from source keeps its settings and log in `local/` (not in git); an
  existing `config.json` / `app.log` next to `puenktli.pyw` moves there by itself.
- Checks on this PC (2026-12-10):
  - no undefined names in any part (checked per scope with `symtable`);
  - 23 tests pass;
  - from source: a 15-second run, and the settings and About windows, without errors;
  - Nuitka build of 0.3.1 (`dist/Puenktli-0.3.1-windows.zip`, SHA-256
    `4f9ef27a…6fff`; exe `cd61ab31…70a6`): first run with an empty `APPDATA` puts
    `config.json` there, not in the app folder;
  - update from a real 0.2.0 install: 0.2.0's own updater staged this zip
    (`file://`, checksum checked), the new exe swapped the folder (now 0.3.1),
    restarted, and left no `.new` / `.old` folders.
- CI on the pushed branch (b57f6ab): tests and the start-up check pass on Linux
  (Python 3.10 and 3.12) and Windows (3.13).
- Don't merge into `main` before the 0.3.0 draft is published, or a re-tag would pick
  this up.

