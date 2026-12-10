"""The always-on-top widget and its tray icon."""

from .base import *  # noqa: F401,F403
from .lines import *  # noqa: F401,F403
from .stops import *  # noqa: F401,F403
from .transit import *  # noqa: F401,F403
from .about import About
from .settings import Settings


def tray_text(text, windows=WINDOWS):
    """Linux's X11 tray takes Latin-1 text only (no '–', '›' or '→'): swap those for
    plain ones there, so the tooltip never stops the app."""
    if windows:
        return text
    for a, b in (("–", "-"), ("—", "-"), ("›", ">"), ("→", "->"), ("…", "...")):
        text = text.replace(a, b)
    return text.encode("latin-1", "replace").decode("latin-1")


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
