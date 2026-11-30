"""The short loading screen that brings the app's libraries up to date before the app opens."""
import threading
import time
import tkinter as tk
from tkinter import ttk

from mediaconverter.theme import FONT, THEMES
from mediaconverter.settings import load_settings, windows_prefers_dark
from mediaconverter.paths import resource_path
from mediaconverter.services.updater import can_update, find_updates, install_updates


class SplashScreen(tk.Tk):
    """Checks for library updates and installs them, then closes so the main window can open.
    Problems (offline, pip errors) are shown briefly but never stop the app from starting."""

    width = 440
    minimum_ms = 1200  # Long enough to read, so the screen doesn't just flash
    result_ms = 900    # How long the final message stays up

    def __init__(self):
        super().__init__()
        mode = load_settings().get("mode") or ("dark" if windows_prefers_dark() else "light")
        self.theme = THEMES["Files"][mode]
        self.started = time.monotonic()
        self.overrideredirect(True)
        self.title("Media Converter")
        try:
            self.iconbitmap(resource_path("images/app_logo.ico"))
        except tk.TclError:
            pass
        self.build()
        self.place_window()
        self.after(100, self.start_checks)

    def build(self):
        t = self.theme
        self.configure(bg=t.accent)  # Shows as a 1px border, like the main window
        body = tk.Frame(self, bg=t.bg)
        body.pack(fill="both", expand=True, padx=1, pady=1)

        try:
            logo = tk.PhotoImage(file=resource_path("images/app_logo.png"))
            self.logo_image = logo.subsample(max(1, logo.width() // 72))
            tk.Label(body, image=self.logo_image, bg=t.bg).pack(pady=(26, 6))
        except tk.TclError:
            tk.Frame(body, bg=t.bg, height=30).pack()
        tk.Label(body, text="Media Converter", bg=t.bg, fg=t.text, font=(FONT, 16, "bold")).pack()

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Splash.Horizontal.TProgressbar", troughcolor=t.surface, background=t.accent,
                        bordercolor=t.surface, lightcolor=t.accent, darkcolor=t.accent, thickness=6)
        self.progress = ttk.Progressbar(body, style="Splash.Horizontal.TProgressbar", mode="indeterminate",
                                        length=300)
        self.progress.pack(pady=(18, 10))
        self.progress.start(12)
        self.status = tk.Label(body, text="Starting…", bg=t.bg, fg=t.muted, font=(FONT, 10))
        self.status.pack()
        # Room for two lines, so a longer message (like pip's error) isn't cut off
        self.detail = tk.Label(body, text="", bg=t.bg, fg=t.muted, font=(FONT, 8), wraplength=400, height=2,
                               anchor="n")
        self.detail.pack(pady=(2, 18))

    def place_window(self):
        self.update_idletasks()
        height = self.winfo_reqheight()
        x = (self.winfo_screenwidth() - self.width) // 2
        y = (self.winfo_screenheight() - height) // 2
        self.geometry(f"{self.width}x{height}+{x}+{y}")

    def show(self, status, detail=""):
        self.status.config(text=status)
        self.detail.config(text=detail)

    def start_checks(self):
        if not can_update():
            self.finish("Starting…")  # The .exe has its libraries built in
            return
        self.show("Checking for updates…")
        threading.Thread(target=self.check_and_update, daemon=True).start()

    def check_and_update(self):
        # Runs in the background; every window change goes through self.after to the main thread
        try:
            updates = find_updates()
        except (OSError, ValueError, KeyError):
            self.after(0, self.finish, "Couldn't check for updates, so starting anyway.")
            return
        if not updates:
            self.after(0, self.finish, "Everything is up to date.")
            return
        changes = "   ·   ".join(f"{u.name} {u.installed or 'not installed'} → {u.latest}" for u in updates)
        self.after(0, self.show, f"Updating {len(updates)} {'library' if len(updates) == 1 else 'libraries'}…",
                   changes)
        error = install_updates(updates)
        if error:
            self.after(0, self.finish, "Couldn't update, so starting with the current versions.", error[:160])
        else:
            self.after(0, self.finish, "Updated to the latest versions.", changes)

    def finish(self, status, detail=""):
        self.show(status, detail)
        # Stay up for at least minimum_ms in total, and long enough to read the final message
        shown_ms = int((time.monotonic() - self.started) * 1000)
        self.after(max(self.result_ms, self.minimum_ms - shown_ms), self.close)

    def close(self):
        self.progress.stop()
        self.destroy()


def run_splash():
    """Show the loading screen until the update check is done."""
    SplashScreen().mainloop()
