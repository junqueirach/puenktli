"""The Trips & routes window, and the stop box with suggestions."""

from .base import *  # noqa: F401,F403
from .lines import *  # noqa: F401,F403
from .stops import *  # noqa: F401,F403
from .transit import *  # noqa: F401,F403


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
