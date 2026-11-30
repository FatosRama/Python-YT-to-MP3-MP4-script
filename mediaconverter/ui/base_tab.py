"""What every tab has in common."""
import os
import tkinter as tk
from tkinter import filedialog
from tkinter import ttk

from mediaconverter.theme import FONT
from mediaconverter.ui.widgets import HoverButton


class BaseTab(tk.Frame):
    """Shared look and behaviour of every tab: a header, the main controls on the left, an options card
    on the right, and the save folder, action button and progress bar."""

    def __init__(self, master, name, theme):
        super().__init__(master, bg=theme.bg)
        self.theme = theme
        self.running = False
        self.last_folder = None
        self.traces = []  # (variable, trace id) pairs added while building, removed on rebuild
        self.status_text, self.status_role = "Ready", "muted"
        self.progress_style = f"{name}.Horizontal.TProgressbar"
        self.style_progress()

    def style_progress(self):
        t = self.theme
        ttk.Style(self).configure(self.progress_style, troughcolor=t.surface, background=t.highlight,
                                  bordercolor=t.surface, lightcolor=t.highlight, darkcolor=t.highlight,
                                  thickness=8)

    def apply_theme(self, theme):
        """Rebuild the tab in another theme, keeping what the user typed and the last status."""
        state = self.save_state()
        for variable, trace_id in self.traces:
            variable.trace_remove("write", trace_id)
        self.traces = []
        for child in self.winfo_children():
            child.destroy()
        self.theme = theme
        self.configure(bg=theme.bg)
        self.style_progress()
        self.build()
        self.restore_state(state)

    def save_state(self):
        return {
            "folder": self.folder_path_entry.get(),
            "status": (self.status_text, self.status_role),
            "progress": self.progress["value"],
            "open_folder": bool(self.open_folder_button.winfo_manager()),
        }

    def restore_state(self, state):
        self.folder_path_entry.delete(0, tk.END)
        self.folder_path_entry.insert(0, state["folder"])
        self.set_status(*state["status"])
        self.progress["value"] = state["progress"]
        if state["open_folder"]:
            self.open_folder_button.pack(side="right")

    def build(self):
        """Create the tab's widgets in the current theme."""
        raise NotImplementedError

    def trace(self, variable, callback):
        """Run callback whenever variable changes, until the tab is rebuilt."""
        self.traces.append((variable, variable.trace_add("write", lambda *_: callback())))

    def start(self):
        """The tab's main action, run by its big button and the Enter key."""
        raise NotImplementedError

    def stop(self):
        """Hook to clean up background work when the app closes."""

    # ---------- Shared sections ----------

    def build_layout(self, title, subtitle, card_title):
        """Build the header and the two columns, and return the left column and the options card."""
        t = self.theme
        body = tk.Frame(self, bg=t.bg)
        body.pack(fill="both", expand=True, padx=36, pady=(24, 26))

        # Fixed height, so tabs with a taller title (like Instagram's gradient) don't shift the page
        title_area = tk.Frame(body, bg=t.bg, height=46)
        title_area.pack(fill="x")
        title_area.pack_propagate(False)
        self.build_title(title_area, title)
        tk.Label(body, text=subtitle, bg=t.bg, fg=t.muted, font=(FONT, 10)).pack(anchor="w", pady=(0, 22))

        columns = tk.Frame(body, bg=t.bg)
        columns.pack(fill="both", expand=True)
        left = tk.Frame(columns, bg=t.bg)
        left.pack(side="left", fill="both", expand=True)
        # Same card width on every tab, so the left column doesn't shift when switching tabs
        card = tk.Frame(columns, bg=t.surface, width=300)
        card.pack(side="right", fill="y", padx=(28, 0))
        card.pack_propagate(False)
        inner = tk.Frame(card, bg=t.surface)
        inner.pack(fill="both", expand=True, padx=20, pady=18)
        # Header row with the card's title, and room on the right for a button
        self.card_header = tk.Frame(inner, bg=t.surface)
        self.card_header.pack(fill="x", pady=(0, 12))
        self.card_title = tk.Label(self.card_header, text=card_title, bg=t.surface, fg=t.text,
                                   font=(FONT, 11, "bold"))
        self.card_title.pack(side="left")
        return left, inner

    def build_title(self, body, title):
        tk.Label(body, text=title, bg=self.theme.bg, fg=self.theme.accent,
                 font=(FONT, 20, "bold")).pack(anchor="w")

    def build_folder_row(self, parent):
        self.section_label(parent, "SAVE TO")
        folder_row = tk.Frame(parent, bg=self.theme.bg)
        folder_row.pack(fill="x", pady=(6, 24))
        self.folder_path_entry = self.make_entry(folder_row)
        self.make_button(folder_row, "Browse", self.browse_folder).pack(side="left", fill="y", padx=(8, 0))
        default_folder = os.path.join(os.path.expanduser("~"), "Downloads")
        if os.path.isdir(default_folder):
            self.folder_path_entry.insert(0, default_folder)

    def build_action_button(self, parent, text):
        t = self.theme
        self.action_text = text
        self.action_button = HoverButton(parent, bg=t.accent, hover_bg=t.accent_hover, fg=t.accent_fg,
                                         text=text, font=(FONT, 13, "bold"), pady=10, command=self.start)
        self.action_button.pack(fill="x")

    def build_status(self, parent):
        t = self.theme
        self.progress = ttk.Progressbar(parent, style=self.progress_style, mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(16, 6))

        status_row = tk.Frame(parent, bg=t.bg)
        status_row.pack(fill="x")
        self.status_label = tk.Label(status_row, text="Ready", bg=t.bg, fg=t.muted, font=(FONT, 10),
                                     anchor="w")
        self.status_label.pack(side="left", fill="x", expand=True)
        self.open_folder_button = self.make_button(status_row, "Open folder", self.open_folder,
                                                   font=(FONT, 9, "bold"), padx=10)

    def set_running(self, running, busy_text=None):
        """Lock the action button while work runs in the background, and unlock it afterwards."""
        t = self.theme
        self.running = running
        if running:
            self.open_folder_button.pack_forget()
            self.progress["value"] = 0
            self.action_button.config(state="disabled", text=busy_text, disabledforeground=t.muted)
            self.action_button.set_colors(t.surface_hover, t.surface_hover, t.muted)
        else:
            self.stop_busy()
            self.action_button.config(state="normal", text=self.action_text)
            self.action_button.set_colors(t.accent, t.accent_hover, t.accent_fg)

    # ---------- Widgets ----------

    def option_field(self, grid, text, row, column):
        """A labelled cell in the options card's grid; returns the frame to put the control in."""
        cell = tk.Frame(grid, bg=grid["bg"])
        cell.grid(row=row, column=column, sticky="nw", padx=(0, 18), pady=(0, 14))
        self.section_label(cell, text)
        return cell

    def section_label(self, parent, text):
        tk.Label(parent, text=text, bg=parent["bg"], fg=self.theme.muted,
                 font=(FONT, 9, "bold")).pack(anchor="w")

    def make_button(self, parent, text, command, **kwargs):
        """Secondary button, like Paste or Browse."""
        t = self.theme
        options = {"font": (FONT, 10, "bold"), "width": 9, **kwargs}
        return HoverButton(parent, bg=t.surface, hover_bg=t.surface_hover, fg=t.button_fg, text=text,
                           command=command, **options)

    def make_entry(self, parent):
        # Wrap the entry in a frame so it gets inner padding and a focus-highlight border
        t = self.theme
        border = tk.Frame(parent, bg=t.surface_hover)
        border.pack(side="left", fill="x", expand=True)
        inner = tk.Frame(border, bg=t.surface)
        inner.pack(fill="x", padx=1, pady=1)
        entry = tk.Entry(inner, font=(FONT, 12), bg=t.surface, fg=t.text, insertbackground=t.text,
                         readonlybackground=t.surface, relief="flat", bd=0)
        entry.pack(fill="x", padx=10, ipady=8)
        entry.bind("<FocusIn>", lambda e: border.config(bg=t.highlight))
        entry.bind("<FocusOut>", lambda e: border.config(bg=t.surface_hover))
        return entry

    def make_checkbox(self, parent, text, variable):
        t = self.theme
        bg = parent["bg"]
        return tk.Checkbutton(parent, text=text, variable=variable, bg=bg, fg=t.text, activebackground=bg,
                              activeforeground=t.text, selectcolor=t.bg, font=(FONT, 10), bd=0,
                              highlightthickness=0, cursor="hand2")

    def make_dropdown(self, parent, variable, values, width=10, size=10, pady=8):
        t = self.theme
        button = tk.Menubutton(parent, bg=t.surface_hover, fg=t.text, activebackground=t.surface_raised,
                               activeforeground=t.text, disabledforeground=t.muted, relief="flat", bd=0,
                               font=(FONT, size, "bold"), width=width, pady=pady, cursor="hand2")
        menu = tk.Menu(button, tearoff=0, bg=t.bg, fg=t.text, activebackground=t.accent,
                       activeforeground=t.accent_fg, bd=0, font=(FONT, 10))
        for value in values:
            menu.add_radiobutton(label=value, variable=variable, value=value)
        button.config(menu=menu)
        # Show the current value with a dropdown arrow (the native indicator looks out of place)
        show_value = lambda: button.config(text=f"{variable.get()}  ▾")
        self.trace(variable, show_value)
        show_value()
        return button

    # ---------- Actions ----------

    def browse_folder(self):
        folder_path = filedialog.askdirectory(
            initialdir=self.folder_path_entry.get() or "/",
            title="Select a Folder"
        )
        if folder_path:
            self.folder_path_entry.delete(0, tk.END)
            self.folder_path_entry.insert(0, folder_path)

    def checked_folder(self):
        """The save folder, or None (after telling the user why) if it's missing or doesn't exist."""
        folder_path = self.folder_path_entry.get().strip()
        if not folder_path:
            self.set_status("Please select a folder to save the media.", "error")
        elif not os.path.isdir(folder_path):
            self.set_status("That folder doesn't exist.", "error")
        else:
            return folder_path
        self.folder_path_entry.focus_set()
        return None

    def open_folder(self):
        if self.last_folder and os.path.isdir(self.last_folder):
            os.startfile(self.last_folder)

    def set_status(self, text, role="muted"):
        """Show a status message. role is the Theme color to use: muted, text, success, warning or error."""
        self.status_text, self.status_role = text, role
        self.status_label.config(text=text, fg=getattr(self.theme, role))

    def update_progress(self, percent, text):
        self.stop_busy()
        self.progress["value"] = percent
        self.set_status(text, "text")

    def start_busy(self, text):
        # Moving bar for steps that don't report progress, like downloading only part of a video
        self.progress.config(mode="indeterminate")
        self.progress.start(12)
        self.set_status(text, "text")

    def stop_busy(self):
        if str(self.progress["mode"]) == "indeterminate":
            self.progress.stop()
            self.progress.config(mode="determinate")
