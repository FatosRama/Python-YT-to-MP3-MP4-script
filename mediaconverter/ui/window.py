"""The main window: title bar, sidebar and the light/dark switch."""
import ctypes
import ctypes.wintypes
import tkinter as tk
from tkinter import ttk

from mediaconverter.theme import FONT, THEMES
from mediaconverter.paths import resource_path
from mediaconverter.settings import load_settings, save_settings, windows_prefers_dark
from mediaconverter.ui.widgets import HoverButton, SidebarItem
from mediaconverter.ui.download_tabs import InstagramTab, TikTokTab, YouTubeTab
from mediaconverter.ui.files_tab import LocalFileTab


class App(tk.Tk):
    window_width = 1020
    sidebar_width = 190

    def __init__(self):
        super().__init__()
        self.title("YouTube, Instagram & TikTok Converter")
        self.resizable(False, False)
        self.overrideredirect(True)
        self.iconbitmap(resource_path("images/app_logo.ico"))
        ttk.Style(self).theme_use("clam")
        # Use the light/dark mode picked last time, or follow Windows on the first run
        self.mode = load_settings().get("mode") or ("dark" if windows_prefers_dark() else "light")

        # The 1px gap around root_frame shows the window's background as a border
        self.root_frame = tk.Frame(self)
        self.root_frame.pack(fill="both", expand=True, padx=1, pady=1)

        self.build_title_bar()
        self.build_body()
        self.show_tab("YouTube")
        self.place_window()
        self.protocol("WM_DELETE_WINDOW", self.close)  # e.g. closing it from the taskbar

        self.bind("<Return>", lambda e: self.current_tab.start())
        self.bind("<Map>", self.on_restore)
        self.after(10, self.show_in_taskbar)

    # ---------- UI construction ----------

    def build_title_bar(self):
        self.title_bar = tk.Frame(self.root_frame, height=40)
        self.title_bar.pack(fill="x")
        self.title_bar.pack_propagate(False)

        self.logo_label = None
        try:
            logo = tk.PhotoImage(file=resource_path("images/app_logo.png"))
            self.logo_image = logo.subsample(max(1, logo.width() // 28))
            self.logo_label = tk.Label(self.title_bar, image=self.logo_image)
            self.logo_label.pack(side="left", padx=(12, 6))
        except tk.TclError:
            pass

        self.title_label = tk.Label(self.title_bar, text="Media Converter", font=(FONT, 10, "bold"))
        self.title_label.pack(side="left")

        self.close_button = HoverButton(self.title_bar, bg="white", hover_bg="#E81123", fg="black", text="✕",
                                        font=(FONT, 11), width=4, command=self.close)
        self.close_button.pack(side="right", fill="y")
        self.minimize_button = HoverButton(self.title_bar, bg="white", hover_bg="white", fg="black", text="—",
                                           font=(FONT, 10), width=4, command=self.minimize)
        self.minimize_button.pack(side="right", fill="y")
        # Shows the mode it switches to, e.g. "☾  Dark" while in light mode
        self.mode_button = HoverButton(self.title_bar, bg="white", hover_bg="white", fg="black",
                                       font=(FONT, 9, "bold"), padx=12, command=self.toggle_mode)
        self.mode_button.pack(side="right", fill="y", padx=(0, 6))

        # Let the user drag the borderless window around by its title bar
        for widget in (self.title_bar, self.title_label):
            widget.bind("<ButtonPress-1>", self.start_move)
            widget.bind("<B1-Motion>", self.do_move)

    def build_body(self):
        self.lines = [tk.Frame(self.root_frame, height=1)]
        self.lines[0].pack(fill="x")
        main = tk.Frame(self.root_frame)
        main.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(main, width=self.sidebar_width)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        self.lines.append(tk.Frame(main, width=1))
        self.lines[1].pack(side="left", fill="y")

        # All tabs share one grid cell and the active one is raised, so the window keeps its size
        content = tk.Frame(main)
        content.pack(side="left", fill="both", expand=True)
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, weight=1)
        self.tabs = {
            "YouTube": YouTubeTab(content, "YouTube", THEMES["YouTube"][self.mode]),
            "Instagram": InstagramTab(content, "Instagram", THEMES["Instagram"][self.mode]),
            "TikTok": TikTokTab(content, "TikTok", THEMES["TikTok"][self.mode]),
            "Files": LocalFileTab(content, THEMES["Files"][self.mode]),
        }
        for tab in self.tabs.values():
            tab.grid(row=0, column=0, sticky="nsew")

        icons = {"YouTube": "▶", "Instagram": "◎", "TikTok": "♪", "Files": "⇄"}
        self.sidebar_headings = []
        self.sidebar_items = {}
        for name, tab in self.tabs.items():
            if name in ("YouTube", "Files"):
                heading = tk.Label(self.sidebar, text="DOWNLOAD" if name == "YouTube" else "CONVERT",
                                   font=(FONT, 8, "bold"))
                heading.pack(anchor="w", padx=18, pady=(18, 6))
                self.sidebar_headings.append(heading)
            item = SidebarItem(self.sidebar, icons[name], name, tab.theme,
                               command=lambda n=name: self.show_tab(n))
            item.pack(fill="x")
            self.sidebar_items[name] = item

    def show_tab(self, name):
        self.current_name = name
        self.current_tab = self.tabs[name]
        self.current_tab.tkraise()
        theme = self.current_tab.theme
        # The window frame, title bar and sidebar take on the active tab's colors
        self.configure(bg=theme.accent)
        for widget in (self.root_frame, self.title_bar, self.title_label, self.sidebar, *self.sidebar_headings):
            widget.config(bg=theme.bg)
        if self.logo_label:
            self.logo_label.config(bg=theme.bg)
        self.title_label.config(fg=theme.text)
        for heading in self.sidebar_headings:
            heading.config(fg=theme.muted)
        for line in self.lines:
            line.config(bg=theme.surface_hover)
        self.minimize_button.set_colors(theme.bg, theme.surface_hover, theme.text)
        self.close_button.set_colors(theme.bg, "#E81123", theme.text)
        self.mode_button.set_colors(theme.bg, theme.surface_hover, theme.text)
        self.mode_button.config(text="☀  Light" if self.mode == "dark" else "☾  Dark")
        for item_name, item in self.sidebar_items.items():
            item.set_style(theme, item_name == name)

    def toggle_mode(self):
        # Rebuilding a tab mid-download would cut off its progress updates
        if any(tab.running for tab in self.tabs.values()):
            self.current_tab.set_status("Wait for the download or conversion to finish before switching modes.",
                                        "warning")
            return
        self.mode = "light" if self.mode == "dark" else "dark"
        for name, tab in self.tabs.items():
            tab.apply_theme(THEMES[name][self.mode])
            self.sidebar_items[name].tab_theme = tab.theme
        self.show_tab(self.current_name)
        save_settings({**load_settings(), "mode": self.mode})

    def place_window(self):
        # Size the window to its content and center it in the screen's usable area (above the taskbar)
        self.update_idletasks()
        height = self.root_frame.winfo_reqheight() + 2
        work_area = ctypes.wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(work_area), 0)  # SPI_GETWORKAREA
        x = work_area.left + max(0, (work_area.right - work_area.left - self.window_width) // 2)
        y = work_area.top + max(0, (work_area.bottom - work_area.top - height) // 2)
        self.geometry(f"{self.window_width}x{height}+{x}+{y}")

    # ---------- Window behaviour ----------

    def close(self):
        for tab in self.tabs.values():
            tab.stop()
        self.destroy()

    def start_move(self, event):
        self.drag_x = event.x_root - self.winfo_x()
        self.drag_y = event.y_root - self.winfo_y()

    def do_move(self, event):
        self.geometry(f"+{event.x_root - self.drag_x}+{event.y_root - self.drag_y}")

    def minimize(self):
        # Borderless windows can't be iconified, so temporarily restore the frame
        self.overrideredirect(False)
        self.iconify()

    def on_restore(self, event):
        if self.state() == "normal" and not self.overrideredirect():
            self.overrideredirect(True)
            self.show_in_taskbar()

    def show_in_taskbar(self):
        # Borderless windows are hidden from the taskbar by default, so flag it as an app window
        GWL_EXSTYLE = -20
        WS_EX_APPWINDOW = 0x00040000
        WS_EX_TOOLWINDOW = 0x00000080
        hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        style = (style & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW
        ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
        # The window has to be re-shown for the style change to take effect
        self.withdraw()
        self.after(10, self.deiconify)
