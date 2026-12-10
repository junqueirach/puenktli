"""The About window: version, credits and the update check."""

from .base import *  # noqa: F401,F403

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
