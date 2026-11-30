"""The YouTube, Instagram and TikTok tabs."""
import math
import os
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox
from tkinter import ttk

try:
    from PIL import ImageTk
except ImportError:  # Thumbnails are optional; search results still work without them
    ImageTk = None

from mediaconverter.theme import FONT, INSTAGRAM_GRADIENT, TIKTOK_CYAN, draw_gradient
from mediaconverter.formats import (AUDIO_FORMATS, AUDIO_QUALITIES, LOSSLESS_FORMATS, VIDEO_QUALITIES,
                                    format_duration, format_views, is_link, parse_time, shorten)
from mediaconverter.services.downloader import DownloadRequest, Instagram, TikTok, YouTube, build_options, download
from mediaconverter.services.search import fetch_thumbnail, search_youtube
from mediaconverter.ui.widgets import HoverButton
from mediaconverter.ui.base_tab import BaseTab

THUMBNAIL_SIZE = (96, 54)


class ConverterTab(BaseTab):
    """One converter page: format, link, save folder and download button, with an options card beside them."""

    url_label = "URL"
    subtitle = "Paste a link, pick a format, and hit download."
    site = None  # The site's download rules, from services.downloader

    def __init__(self, master, platform, theme):
        super().__init__(master, platform, theme)
        self.platform = platform

        self.media = tk.StringVar(value="audio")
        self.audio_format = tk.StringVar(value="MP3")
        self.audio_quality = tk.StringVar(value="192 kbps")
        self.video_quality = tk.StringVar(value="Best")
        self.whole_playlist = tk.BooleanVar(value=False)
        self.embed_thumbnail = tk.BooleanVar(value=False)
        self.subtitles = tk.BooleanVar(value=False)
        self.saved_files = []
        self.playlist_total = None
        self.request = None

        self.build()

    # ---------- UI construction ----------

    def build(self):
        t = self.theme
        left, card = self.build_layout(f"{self.platform} to MP3/MP4 Converter", self.subtitle, "Options")

        # Audio/video toggle
        self.section_label(left, "FORMAT")
        toggle = tk.Frame(left, bg=t.surface)
        toggle.pack(anchor="w", pady=(6, 18))
        self.audio_button = HoverButton(toggle, bg=t.surface, hover_bg=t.surface_hover, fg=t.muted,
                                        font=(FONT, 11, "bold"), width=16, pady=8,
                                        command=lambda: self.select_media("audio"))
        self.audio_button.pack(side="left", padx=3, pady=3)
        self.video_button = HoverButton(toggle, bg=t.surface, hover_bg=t.surface_hover, fg=t.muted,
                                        font=(FONT, 11, "bold"), width=16, pady=8,
                                        command=lambda: self.select_media("video"))
        self.video_button.pack(side="left", padx=(0, 3), pady=3)

        # URL input
        self.section_label(left, f"{self.platform.upper()} {self.url_label}")
        url_row = tk.Frame(left, bg=t.bg)
        url_row.pack(fill="x", pady=(6, 18))
        self.url_entry = self.make_entry(url_row)
        self.make_button(url_row, "Paste", self.paste_url).pack(side="left", fill="y", padx=(8, 0))

        self.build_folder_row(left)
        self.build_action_button(left, "Download")
        self.build_status(left)

        # The options live in their own view, so a tab can swap it for something else (like search results)
        self.options_view = tk.Frame(card, bg=t.surface)
        self.options_view.pack(fill="both", expand=True)
        self.build_options(self.options_view)
        self.select_media(self.media.get())

    def build_extra_options(self, grid):
        """Hook for platform-specific controls in the options card, below the built-in ones (row 2)."""

    def build_options(self, card):
        t = self.theme
        grid = tk.Frame(card, bg=t.surface)
        grid.pack(anchor="w")
        cell = self.option_field(grid, "AUDIO FORMAT", 0, 0)
        self.make_dropdown(cell, self.audio_format, AUDIO_FORMATS).pack(anchor="w", pady=(6, 0))
        cell = self.option_field(grid, "AUDIO QUALITY", 0, 1)
        self.audio_quality_dropdown = self.make_dropdown(cell, self.audio_quality, AUDIO_QUALITIES)
        self.audio_quality_dropdown.pack(anchor="w", pady=(6, 0))
        cell = self.option_field(grid, "VIDEO QUALITY", 1, 0)
        self.make_dropdown(cell, self.video_quality, VIDEO_QUALITIES).pack(anchor="w", pady=(6, 0))
        cell = self.option_field(grid, "TRIM (OPTIONAL)", 1, 1)
        trim_row = tk.Frame(cell, bg=t.surface)
        trim_row.pack(anchor="w", pady=(6, 0))
        self.trim_start = self.make_time_entry(trim_row, "start")
        tk.Label(trim_row, text="–", bg=t.surface, fg=t.muted, font=(FONT, 10, "bold")).pack(side="left", padx=4)
        self.trim_end = self.make_time_entry(trim_row, "end")
        self.build_extra_options(grid)

        self.make_checkbox(card, "Embed cover art & tags", self.embed_thumbnail).pack(anchor="w", pady=2)
        self.make_checkbox(card, "English subtitles", self.subtitles).pack(anchor="w", pady=2)
        if self.site.supports_playlists:
            self.make_checkbox(card, "Download whole playlist", self.whole_playlist).pack(anchor="w", pady=2)

        # Keep the toggle labels in sync with the chosen format and quality
        for variable in (self.audio_format, self.video_quality):
            self.trace(variable, self.update_toggle_labels)

    def make_time_entry(self, parent, placeholder):
        # Small entry that shows a grey placeholder ("start"/"end") while it's empty
        t = self.theme
        entry = tk.Entry(parent, width=6, font=(FONT, 10, "bold"), bg=t.surface_hover, fg=t.muted,
                         insertbackground=t.text, relief="flat", bd=0, justify="center")
        entry.pack(side="left", ipady=7)
        entry.insert(0, placeholder)
        entry.placeholder = placeholder

        def on_focus_in(_):
            if entry.get() == placeholder:
                entry.delete(0, tk.END)
            entry.config(fg=t.text)

        def on_focus_out(_):
            if not entry.get().strip():
                entry.delete(0, tk.END)
                entry.insert(0, placeholder)
                entry.config(fg=t.muted)

        entry.bind("<FocusIn>", on_focus_in)
        entry.bind("<FocusOut>", on_focus_out)
        return entry

    def save_state(self):
        return {**super().save_state(), "url": self.url_entry.get(),
                "trim": (self.time_value(self.trim_start), self.time_value(self.trim_end))}

    def restore_state(self, state):
        super().restore_state(state)
        self.url_entry.insert(0, state["url"])
        for entry, value in zip((self.trim_start, self.trim_end), state["trim"]):
            if value:
                entry.delete(0, tk.END)
                entry.insert(0, value)
                entry.config(fg=self.theme.text)

    def time_value(self, entry):
        value = entry.get().strip()
        return "" if value == entry.placeholder else value

    def trim_range(self):
        """The (start, end) seconds to keep, or None for the whole video. Raises ValueError if invalid."""
        start = parse_time(self.time_value(self.trim_start))
        end = parse_time(self.time_value(self.trim_end))
        if start is None and end is None:
            return None
        start, end = start or 0, math.inf if end is None else end
        if end <= start:
            raise ValueError("The trim end time has to be after the start time.")
        return start, end

    # ---------- Actions ----------

    def select_media(self, media):
        t = self.theme
        self.media.set(media)
        selected, other = ((self.audio_button, self.video_button) if media == "audio"
                           else (self.video_button, self.audio_button))
        selected.set_colors(t.accent, t.accent_hover, t.accent_fg)
        other.set_colors(t.surface, t.surface_hover, t.muted)
        self.update_toggle_labels()

    def update_toggle_labels(self):
        self.audio_button.config(text=f"♪  {self.audio_format.get()}  ·  Audio")
        quality = self.video_quality.get()
        self.video_button.config(text=f"▶  MP4  ·  {'Video' if quality == 'Best' else quality}")
        # Bitrate doesn't apply to lossless formats
        lossless = self.audio_format.get() in LOSSLESS_FORMATS
        self.audio_quality_dropdown.config(state="disabled" if lossless else "normal")

    def output_name(self):
        return self.audio_format.get() if self.media.get() == "audio" else "MP4"

    def paste_url(self):
        try:
            text = self.clipboard_get().strip()
        except tk.TclError:
            return
        self.url_entry.delete(0, tk.END)
        self.url_entry.insert(0, text)

    # ---------- Download ----------

    def item_prefix(self, info):
        # "Item 3 of 12" while downloading a playlist, nothing for a single video
        index, count = info.get("playlist_index"), info.get("n_entries") or info.get("playlist_count")
        if index and count:
            self.playlist_total = count
            return f"Item {index} of {count}   ·   "
        return ""

    def progress_hook(self, d):
        prefix = self.item_prefix(d.get("info_dict") or {})
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            downloaded = d.get("downloaded_bytes", 0)
            percent = downloaded / total * 100 if total else 0
            parts = [f"Downloading… {percent:.0f}%"]
            if d.get("speed"):
                parts.append(f"{d['speed'] / 1024 / 1024:.1f} MB/s")
            if d.get("eta") is not None:
                minutes, seconds = divmod(int(d["eta"]), 60)
                parts.append(f"{minutes}:{seconds:02d} left")
            self.after(0, self.update_progress, percent, prefix + "   ·   ".join(parts))
        elif d["status"] == "finished":
            self.after(0, self.update_progress, 100, prefix + "Processing…")

    def postprocessor_hook(self, d):
        if d["status"] == "started":
            prefix = self.item_prefix(d.get("info_dict") or {})
            self.after(0, self.update_progress, 100, prefix + "Converting with FFmpeg…")

    def download_request(self, folder_path):
        """What the user picked, read from the widgets. Must run on the main thread, like all Tk access."""
        return DownloadRequest(
            folder=folder_path, media=self.media.get(), audio_format=self.audio_format.get(),
            audio_kbps=self.audio_quality.get().split()[0], video_quality=self.video_quality.get(),
            whole_playlist=self.whole_playlist.get(), embed_thumbnail=self.embed_thumbnail.get(),
            subtitles=self.subtitles.get(), trim=self.trim_range(), login_browser=self.login_browser())

    def login_browser(self):
        """Hook for tabs that can borrow the user's browser login."""
        return None

    def build_ydl_options(self, folder_path):
        self.request = self.download_request(folder_path)
        return build_options(self.site, self.request, [self.progress_hook], [self.postprocessor_hook])

    def run_download(self, url, folder_path, ydl_opts):
        self.playlist_total = None
        self.after(0, self.download_finished, download(url, ydl_opts))

    def download_finished(self, result):
        self.set_running(False)
        self.saved_files = result.saved_files
        if result.error is None:
            # Open the folder the files actually went to, e.g. a playlist's own subfolder
            self.last_folder = os.path.dirname(self.saved_files[-1]) if self.saved_files else self.request.folder
            self.progress["value"] = 100
            saved = len(self.saved_files)
            text, role = f"✓  {self.output_name()} saved successfully", "success"
            if self.playlist_total or saved > 1:
                missing = max((self.playlist_total or saved) - saved, 0)
                if missing:
                    text = f"✓  Saved {saved} of {saved + missing} files   ·   {missing} couldn't be downloaded"
                    role = "warning"
                else:
                    text = f"✓  Saved all {saved} {self.output_name()} files"
            if result.note:
                text, role = f"{text}   ·   {result.note}", "warning"
            self.set_status(text, role)
            self.open_folder_button.pack(side="right")
        else:
            self.progress["value"] = 0
            self.set_status("✕  Download failed", "error")
            messagebox.showerror("Error", f"An error occurred while downloading the {self.output_name()}: "
                                          f"{self.site.friendly_error(result.error, self.request)}")

    def start(self):
        if self.running:
            return
        url = self.url_entry.get().strip()
        if not url:
            self.set_status(f"Please enter a {self.platform} URL.", "error")
            self.url_entry.focus_set()
            return
        folder_path = self.checked_folder()
        if not folder_path:
            return
        try:
            self.trim_range()
        except ValueError as e:
            self.set_status(str(e), "error")
            self.trim_start.focus_set()
            return

        self.set_running(True, "Downloading…")
        if self.trim_range():
            self.start_busy("Downloading the selected part…")
        else:
            self.set_status("Starting download…", "text")

        ydl_opts = self.build_ydl_options(folder_path)
        threading.Thread(target=self.run_download, args=(url, folder_path, ydl_opts), daemon=True).start()


class YouTubeTab(ConverterTab):
    """YouTube's box takes a link to download, or words to search YouTube with. Results replace the options
    card until the user switches back."""

    url_label = "URL OR SEARCH"
    subtitle = "Paste a link or search YouTube, pick a format, and hit download."
    site = YouTube()
    page_size = 10

    def __init__(self, master, platform, theme):
        # Search state lives outside the widgets, so it survives switching between light and dark mode
        self.query = ""
        self.results = []
        self.selected_id = None
        self.showing_results = False
        self.thumbnail_cache = {}  # video id -> downloaded thumbnail, so it's only fetched once
        self.thumbnail_labels = {}
        self.thumbnail_photos = {}
        super().__init__(master, platform, theme)

    def build(self):
        super().build()
        # What the box holds decides what the big button does: download a link, or search for words
        self.url_text = tk.StringVar(self)
        self.url_entry.config(textvariable=self.url_text)
        self.trace(self.url_text, self.update_action_text)
        self.view_button = self.make_button(self.card_header, "", self.toggle_card_view,
                                            font=(FONT, 9, "bold"), width=0, padx=8)
        self.build_results_view()
        self.show_card_view(self.showing_results)

    def build_results_view(self):
        t = self.theme
        if ImageTk:
            self.thumbnail_placeholder = tk.PhotoImage(width=THUMBNAIL_SIZE[0], height=THUMBNAIL_SIZE[1])
        self.results_view = tk.Frame(self.options_view.master, bg=t.surface)
        self.query_label = tk.Label(self.results_view, bg=t.surface, fg=t.muted, font=(FONT, 9), anchor="w")
        self.query_label.pack(fill="x", pady=(0, 8))

        # A scrollable list: a canvas holding a frame of result rows, with a themed scrollbar
        scroll_style = "YouTube.Vertical.TScrollbar"
        ttk.Style(self).configure(scroll_style, troughcolor=t.surface, background=t.surface_hover,
                                  bordercolor=t.surface, lightcolor=t.surface_hover, darkcolor=t.surface_hover,
                                  arrowcolor=t.muted, gripcount=0)
        scrollbar = ttk.Scrollbar(self.results_view, orient="vertical", style=scroll_style)
        scrollbar.pack(side="right", fill="y")
        self.results_canvas = tk.Canvas(self.results_view, bg=t.surface, highlightthickness=0, bd=0,
                                        yscrollcommand=scrollbar.set)
        self.results_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.results_canvas.yview)
        self.results_list = tk.Frame(self.results_canvas, bg=t.surface)
        window = self.results_canvas.create_window(0, 0, window=self.results_list, anchor="nw")
        self.results_list.bind("<Configure>", lambda e: self.results_canvas.config(
            scrollregion=self.results_canvas.bbox("all")))
        self.results_canvas.bind("<Configure>", lambda e: self.results_canvas.itemconfig(window, width=e.width))
        self.bind_wheel(self.results_canvas)
        self.show_results()

    def bind_wheel(self, widget):
        # Every widget in the list scrolls it, since the rows cover the canvas underneath them
        widget.bind("<MouseWheel>", lambda e: self.results_canvas.yview_scroll(-e.delta // 120, "units"))

    def show_results(self, keep_position=False):
        position = self.results_canvas.yview()[0]
        for child in self.results_list.winfo_children():
            child.destroy()
        self.result_rows = {}
        self.thumbnail_labels = {}
        self.thumbnail_photos = {}
        for video in self.results:
            self.add_result_row(video)
        if self.results:
            more = self.make_button(self.results_list, "Load more results", self.load_more, width=0, pady=6)
            more.pack(fill="x", pady=(4, 2))
            self.bind_wheel(more)
        self.query_label.config(text=f"for “{shorten(self.query, 34)}”")
        self.paint_rows()
        self.results_canvas.update_idletasks()
        self.results_canvas.yview_moveto(position if keep_position else 0)

    def add_result_row(self, video):
        t = self.theme
        row = tk.Frame(self.results_list, bg=t.surface, cursor="hand2")
        row.pack(fill="x", pady=(0, 4))
        marker = tk.Frame(row, width=3)
        marker.pack(side="left", fill="y")
        thumbnail = None
        if ImageTk:
            # Grey placeholder until the thumbnail arrives
            thumbnail = tk.Label(row, image=self.thumbnail_placeholder, bg=t.surface_hover, bd=0)
            thumbnail.pack(side="left", padx=(6, 0), pady=6, anchor="n")
            self.thumbnail_labels[video["id"]] = thumbnail
            self.load_thumbnail(video["id"])
        details = tk.Frame(row, bg=t.surface)
        details.pack(side="left", fill="x", expand=True, padx=(8, 4), pady=6)
        title_length = 55 if ImageTk else 70
        title = tk.Label(details, text=shorten(video.get("title") or "Untitled", title_length), bg=t.surface, fg=t.text,
                         font=(FONT, 9, "bold"), justify="left", anchor="w", wraplength=self.title_width())
        title.pack(fill="x")
        live = video.get("live_status") == "is_live"
        facts = [video.get("channel") or video.get("uploader") or "",
                 "● LIVE" if live else format_duration(video.get("duration")), format_views(video.get("view_count"))]
        meta = tk.Label(details, text="  ·  ".join(f for f in facts if f), bg=t.surface,
                        fg=t.error if live else t.muted, font=(FONT, 8), justify="left", anchor="w",
                        wraplength=self.title_width())
        meta.pack(fill="x")

        widgets = [row, marker, details, title, meta]
        # The thumbnail reacts to clicks too, but keeps its own background
        for widget in widgets + ([thumbnail] if thumbnail else []):
            widget.bind("<Button-1>", lambda e, v=video["id"]: self.select_result(v))
            widget.bind("<Double-Button-1>", lambda e, v=video["id"]: self.select_result(v, download=True))
            widget.bind("<Enter>", lambda e, v=video["id"]: self.paint_rows(hover=v))
            widget.bind("<Leave>", lambda e: self.paint_rows())
            self.bind_wheel(widget)
        self.result_rows[video["id"]] = widgets
        return row

    def title_width(self):
        return 225 - (THUMBNAIL_SIZE[0] + 14 if ImageTk else 0)

    def load_thumbnail(self, video_id):
        if video_id in self.thumbnail_cache:
            self.show_thumbnail(video_id)
        else:
            threading.Thread(target=self.fetch_thumbnail, args=(video_id,), daemon=True).start()

    def fetch_thumbnail(self, video_id):
        # Runs in the background. Only Pillow work happens there; Tk images are made on the main thread.
        image = fetch_thumbnail(video_id, THUMBNAIL_SIZE)
        if image is None:
            return  # Leave the placeholder
        try:
            self.after(0, self.thumbnail_loaded, video_id, image)
        except (RuntimeError, tk.TclError):
            pass  # The app was closed while it downloaded

    def thumbnail_loaded(self, video_id, image):
        self.thumbnail_cache[video_id] = image
        self.show_thumbnail(video_id)

    def show_thumbnail(self, video_id):
        label = self.thumbnail_labels.get(video_id)
        if label and label.winfo_exists():
            # Tk only shows an image while Python keeps a reference to it
            self.thumbnail_photos[video_id] = ImageTk.PhotoImage(self.thumbnail_cache[video_id])
            label.config(image=self.thumbnail_photos[video_id])

    def paint_rows(self, hover=None):
        t = self.theme
        for video_id, (row, marker, *rest) in self.result_rows.items():
            selected = video_id == self.selected_id
            bg = t.surface_hover if selected or video_id == hover else t.surface
            for widget in (row, *rest):
                widget.config(bg=bg)
            marker.config(bg=t.accent if selected else bg)

    def show_card_view(self, results):
        """Show the search results in the card, or the options."""
        self.showing_results = results and bool(self.results)
        if self.showing_results:
            self.options_view.pack_forget()
            self.results_view.pack(fill="both", expand=True)
            self.card_title.config(text="Results")
            self.view_button.config(text="⚙  Options")
        else:
            self.results_view.pack_forget()
            self.options_view.pack(fill="both", expand=True)
            self.card_title.config(text="Options")
            self.view_button.config(text="☰  Results")
        # The switch button only matters once there are results to go back to
        if self.results:
            self.view_button.pack(side="right")
        else:
            self.view_button.pack_forget()

    def toggle_card_view(self):
        self.show_card_view(not self.showing_results)

    def update_action_text(self):
        text = self.url_text.get().strip()
        self.action_text = "Search" if text and not is_link(text) else "Download"
        if not self.running:
            self.action_button.config(text=self.action_text)

    # ---------- Searching ----------

    def start(self):
        if self.running:
            return
        text = self.url_entry.get().strip()
        if not text:
            self.set_status("Type a YouTube link, or words to search for.", "error")
            self.url_entry.focus_set()
            return
        if not is_link(text):
            self.search(text)
            return
        chosen = next((v for v in self.results if v["id"] == self.selected_id and v["id"] in text), None)
        if chosen and chosen.get("live_status") == "is_live":
            self.set_status("That's a live stream, so it can only be downloaded after it ends.", "warning")
            return
        super().start()

    def select_result(self, video_id, download=False):
        self.selected_id = video_id
        self.paint_rows()
        self.url_text.set(f"https://www.youtube.com/watch?v={video_id}")
        if download:
            self.start()

    def search(self, query, count=None):
        self.set_running(True, "Searching…")
        self.start_busy(f"Searching YouTube for “{shorten(query, 40)}”…")
        threading.Thread(target=self.run_search, args=(query, count or self.page_size), daemon=True).start()

    def load_more(self):
        if not self.running:
            self.search(self.query, len(self.results) + self.page_size)

    def run_search(self, query, count):
        try:
            videos = search_youtube(query, count)
        except Exception as e:
            self.after(0, self.search_finished, query, None, str(e))
            return
        self.after(0, self.search_finished, query, videos, None)

    def search_finished(self, query, videos, error):
        self.set_running(False)
        if error is not None:
            self.set_status("✕  Couldn't search YouTube. Check your internet connection and try again.", "error")
            return
        if not videos:
            self.set_status(f"No results for “{shorten(query, 40)}”.", "warning")
            return
        more_of_same = query == self.query
        if not more_of_same:
            self.selected_id = None
        self.query = query
        self.results = videos
        self.show_card_view(True)
        self.show_results(keep_position=more_of_same)
        self.set_status(f"{len(self.results)} results. Click one to choose it, or double-click to download it.")

    def build_title(self, body, title):
        # Like YouTube's logo: a white play symbol on a red badge, next to near-black text
        t = self.theme
        row = tk.Frame(body, bg=t.bg)
        row.pack(anchor="w")
        tk.Label(row, text="▶", bg=t.accent, fg=t.accent_fg, font=(FONT, 13), padx=10).pack(side="left",
                                                                                          padx=(0, 10))
        tk.Label(row, text=title, bg=t.bg, fg=t.text, font=(FONT, 20, "bold")).pack(side="left")


class InstagramTab(ConverterTab):
    """Public reels download without a login; the browser picker is for private or restricted posts."""

    url_label = "REEL URL"
    site = Instagram()
    browsers = ["None", "Firefox", "Chrome", "Edge", "Brave", "Opera"]

    def build_title(self, body, title):
        super().build_title(body, title)
        # Instagram's logo gradient as a thin bar under the title
        width = tkfont.Font(family=FONT, size=20, weight="bold").measure(title)
        bar = tk.Canvas(body, width=width, height=4, bg=self.theme.bg, highlightthickness=0, bd=0)
        bar.pack(anchor="w", pady=(2, 2))
        draw_gradient(bar, width, 4, INSTAGRAM_GRADIENT)

    def __init__(self, master, platform, theme):
        self.browser = tk.StringVar(master, value="None")  # Before building, which shows it
        super().__init__(master, platform, theme)

    def build_extra_options(self, grid):
        cell = self.option_field(grid, "USE LOGIN FROM", 2, 0)
        self.make_dropdown(cell, self.browser, self.browsers).pack(anchor="w", pady=(6, 0))

    def login_browser(self):
        return None if self.browser.get() == "None" else self.browser.get()


class TikTokTab(ConverterTab):
    """Public TikTok videos download without a login or watermark."""

    url_label = "VIDEO URL"
    site = TikTok()

    def build_title(self, body, title):
        # TikTok's logo effect: a white title with cyan and red copies offset behind it
        t = self.theme
        font = tkfont.Font(family=FONT, size=20, weight="bold")
        canvas = tk.Canvas(body, width=font.measure(title) + 4, height=font.metrics("linespace") + 3,
                           bg=t.bg, highlightthickness=0, bd=0)
        canvas.pack(anchor="w")
        for x, y, color in ((0, 0, TIKTOK_CYAN), (3, 3, t.accent), (1.5, 1.5, t.text)):
            canvas.create_text(x, y, text=title, font=font, fill=color, anchor="nw")
