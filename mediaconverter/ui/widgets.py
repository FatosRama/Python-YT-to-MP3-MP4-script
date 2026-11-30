"""Small styled widgets shared by the whole window."""
import tkinter as tk

from mediaconverter.theme import FONT, is_light


class HoverButton(tk.Button):
    """Flat button that changes color on hover."""

    def __init__(self, master, bg, hover_bg, fg, **kwargs):
        super().__init__(master, bg=bg, fg=fg, activebackground=hover_bg, activeforeground=fg,
                         relief="flat", bd=0, cursor="hand2", **kwargs)
        self.default_bg = bg
        self.hover_bg = hover_bg
        self.bind("<Enter>", lambda e: self["state"] == "normal" and self.config(bg=self.hover_bg))
        self.bind("<Leave>", lambda e: self.config(bg=self.default_bg))

    def set_colors(self, bg, hover_bg, fg):
        self.default_bg = bg
        self.hover_bg = hover_bg
        self.config(bg=bg, fg=fg, activebackground=hover_bg, activeforeground=fg)


class SidebarItem(tk.Frame):
    """One sidebar entry: an indicator bar, the tab's icon in its own color, and its name."""

    def __init__(self, master, icon, text, tab_theme, command):
        super().__init__(master, cursor="hand2")
        self.tab_theme = tab_theme
        self.theme = None
        self.active = False
        self.indicator = tk.Frame(self, width=4)
        self.indicator.pack(side="left", fill="y")
        self.icon = tk.Label(self, text=icon, font=(FONT, 13, "bold"), width=2)
        self.icon.pack(side="left", padx=(14, 4), pady=9)
        self.label = tk.Label(self, text=text, font=(FONT, 11, "bold"), anchor="w")
        self.label.pack(side="left", fill="x", expand=True)
        for widget in (self, self.icon, self.label):
            widget.bind("<Button-1>", lambda e: command())
            widget.bind("<Enter>", lambda e: self.paint(hover=True))
            widget.bind("<Leave>", lambda e: self.paint())

    def set_style(self, theme, active):
        self.theme, self.active = theme, active
        self.paint()

    def paint(self, hover=False):
        t = self.theme
        bg = t.surface if self.active or hover else t.bg
        for widget in (self, self.icon, self.label):
            widget.config(bg=bg)
        self.label.config(fg=t.text if self.active else t.muted)
        self.indicator.config(bg=t.accent if self.active else bg)
        # The icon keeps its own tab's color; a pale one (TikTok cyan) switches to its accent on light pages
        icon_color = self.tab_theme.highlight
        if is_light(t.bg) and is_light(icon_color):
            icon_color = self.tab_theme.accent
        self.icon.config(fg=icon_color)
