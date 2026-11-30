import ctypes
import ctypes.wintypes
import io
import math
import os
import json
import re
import subprocess
import threading
import urllib.request
import winreg
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass
from tkinter import ttk
from tkinter import filedialog
from tkinter import messagebox
from yt_dlp import YoutubeDL
from yt_dlp.utils import download_range_func

try:
    from PIL import Image, ImageTk
except ImportError:  # Thumbnails are optional; search results still work without them
    Image = None


@dataclass(frozen=True)
class Theme:
    """Colors for one tab. The title bar and sidebar switch to the active tab's theme."""
    bg: str              # page background
    surface: str         # inputs, cards and secondary buttons
    surface_hover: str   # hovered surfaces, input borders and dividers
    surface_raised: str  # hovered controls inside cards
    text: str
    muted: str           # labels, hints and inactive items
    accent: str          # main button, selected options and the title
    accent_hover: str
    accent_fg: str       # text on the accent color
    highlight: str       # progress bar, focused inputs and the tab's sidebar icon
    button_fg: str       # text on secondary buttons (Paste, Browse, ...)
    success: str
    warning: str
    error: str


# Each site's tab uses that site's own colors, in a light and a dark version based on the site's own modes
THEMES = {
    "YouTube": {
        "light": Theme(  # White page, YouTube red, near-black text
            bg="#FFFFFF", surface="#F2F2F2", surface_hover="#E5E5E5", surface_raised="#D9D9D9",
            text="#0F0F0F", muted="#606060", accent="#FF0000", accent_hover="#CC0000", accent_fg="#FFFFFF",
            highlight="#FF0000", button_fg="#0F0F0F", success="#188038", warning="#B06000", error="#C5221F"),
        "dark": Theme(  # YouTube's dark mode: near-black page and grey surfaces
            bg="#0F0F0F", surface="#272727", surface_hover="#3F3F3F", surface_raised="#4D4D4D",
            text="#F1F1F1", muted="#AAAAAA", accent="#FF0000", accent_hover="#CC0000", accent_fg="#FFFFFF",
            highlight="#FF0000", button_fg="#F1F1F1", success="#81C995", warning="#FDD663", error="#F28B82"),
    },
    "Instagram": {
        "light": Theme(  # White page, Instagram pink, with the logo gradient under the title
            bg="#FFFFFF", surface="#EFEFEF", surface_hover="#DBDBDB", surface_raised="#C7C7C7",
            text="#262626", muted="#737373", accent="#E1306C", accent_hover="#C13584", accent_fg="#FFFFFF",
            highlight="#E1306C", button_fg="#C13584", success="#2E7D32", warning="#B26A00", error="#ED4956"),
        "dark": Theme(  # Instagram's dark mode: black page with dark grey surfaces
            bg="#000000", surface="#262626", surface_hover="#363636", surface_raised="#474747",
            text="#F5F5F5", muted="#A8A8A8", accent="#E1306C", accent_hover="#F0568A", accent_fg="#FFFFFF",
            highlight="#E1306C", button_fg="#F0568A", success="#58C322", warning="#F5B342", error="#ED4956"),
    },
    "TikTok": {
        "light": Theme(  # TikTok's white web layout, with its red buttons and cyan highlights
            bg="#FFFFFF", surface="#F1F1F2", surface_hover="#E3E3E4", surface_raised="#D0D1D3",
            text="#161823", muted="#75767C", accent="#FE2C55", accent_hover="#E5244B", accent_fg="#FFFFFF",
            highlight="#20D5EC", button_fg="#161823", success="#1E8E3E", warning="#B06000", error="#D7263D"),
        "dark": Theme(  # Black page, TikTok red buttons and cyan highlights
            bg="#000000", surface="#161823", surface_hover="#25262F", surface_raised="#33343D",
            text="#FFFFFF", muted="#8A8B91", accent="#FE2C55", accent_hover="#FF4D70", accent_fg="#FFFFFF",
            highlight="#25F4EE", button_fg="#25F4EE", success="#4ADE80", warning="#FACC15", error="#FF5C77"),
    },
    "Files": {
        "light": Theme(  # The app's own teal on a pale background
            bg="#F4FAFB", surface="#E3F1F4", surface_hover="#CDE5EA", surface_raised="#B5D8DF",
            text="#0B1F24", muted="#4E6E75", accent="#1F8FA3", accent_hover="#187888", accent_fg="#FFFFFF",
            highlight="#1F8FA3", button_fg="#187888", success="#1E7E45", warning="#9A6A00", error="#C0392B"),
        "dark": Theme(  # The app's own dark teal
            bg="#0B1F24", surface="#0D2A30", surface_hover="#12404A", surface_raised="#185463",
            text="#E6F4F7", muted="#7FA7AF", accent="#2EA9BF", accent_hover="#3CC3DA", accent_fg="#0B1F24",
            highlight="#2EA9BF", button_fg="#2EA9BF", success="#5BD08A", warning="#E8B94A", error="#E5736B"),
    },
}
INSTAGRAM_GRADIENT = ["#FEDA75", "#FA7E1E", "#D62976", "#962FBF", "#4F5BD5"]
TIKTOK_CYAN = "#25F4EE"

FONT = "Segoe UI"

AUDIO_FORMATS = ["MP3", "M4A", "WAV", "FLAC", "Opus"]
LOSSLESS_FORMATS = {"WAV", "FLAC"}
AUDIO_QUALITIES = ["320 kbps", "256 kbps", "192 kbps", "128 kbps"]
VIDEO_QUALITIES = ["Best", "2160p", "1440p", "1080p", "720p", "480p", "360p"]
VIDEO_CONTAINERS = ["MP4", "MKV", "MOV", "WebM"]
VIDEO_SIZES = ["Original", "1080p", "720p", "480p"]
MEDIA_FILE_TYPES = [
    ("Audio and video files", "*.mp4 *.mkv *.mov *.avi *.webm *.flv *.wmv *.m4v *.mpg *.mpeg *.3gp "
                              "*.mp3 *.m4a *.wav *.flac *.ogg *.opus *.aac *.wma *.aiff"),
    ("All files", "*.*"),
]

FFMPEG_DIR = "C:/ffmpeg/bin"
THUMBNAIL_SIZE = (96, 54)
SETTINGS_PATH = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "YTtoMP3", "settings.json")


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


def load_settings():
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_settings(settings):
    try:
        os.makedirs(os.path.dirname(SETTINGS_PATH), exist_ok=True)
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(settings, f)
    except OSError:
        pass  # Not being able to remember the setting shouldn't stop the app


def windows_prefers_dark():
    """Whether Windows is set to dark mode for apps."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def hex_to_rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def is_light(color):
    red, green, blue = hex_to_rgb(color)
    return (0.299 * red + 0.587 * green + 0.114 * blue) / 255 > 0.6


def draw_gradient(canvas, width, height, stops):
    """Fill a canvas with a left-to-right gradient through the given colors."""
    for x in range(width):
        position = x / max(width - 1, 1) * (len(stops) - 1)
        index = min(int(position), len(stops) - 2)
        start, end = hex_to_rgb(stops[index]), hex_to_rgb(stops[index + 1])
        mix = position - index
        color = "#%02x%02x%02x" % tuple(round(a + (b - a) * mix) for a, b in zip(start, end))
        canvas.create_line(x, 0, x, height, fill=color)


def is_link(text):
    """Whether the YouTube box holds a link to download, rather than words to search for."""
    return bool(re.match(r"(https?://|www\.)", text, re.I)) or "youtube.com/" in text or "youtu.be/" in text


def shorten(text, limit):
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def format_duration(seconds):
    if not seconds:
        return ""
    hours, rest = divmod(int(seconds), 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def format_views(count):
    if count is None:
        return ""
    for limit, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if count >= limit:
            return f"{count / limit:.1f}".rstrip("0").rstrip(".") + f"{suffix} views"
    return f"{count} views"


def parse_time(text):
    """Turn "80", "1:20", "1:02:03" or "1:20.5" into seconds. Empty text gives None."""
    text = text.strip()
    if not text:
        return None
    if not re.fullmatch(r"\d+(:[0-5]?\d){0,2}(\.\d+)?", text):
        raise ValueError(f'"{text}" isn\'t a valid time. Use seconds, m:ss or h:mm:ss.')
    seconds = 0.0
    for part in text.split(":"):
        seconds = seconds * 60 + float(part)
    return seconds


def time_label(seconds):
    """Turn seconds into a file-name friendly label like "1m20s" or "1h02m03s"."""
    if math.isinf(seconds):
        return "end"
    hours, rest = divmod(int(seconds), 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}h{minutes:02d}m{secs:02d}s" if hours else f"{minutes}m{secs:02d}s"


def probe_media(path):
    """Duration and which kinds of tracks a local file has, using ffprobe."""
    result = subprocess.run(
        [f"{FFMPEG_DIR}/ffprobe.exe", "-v", "error", "-show_entries",
         "format=duration:stream=codec_type:stream_disposition=attached_pic", "-of", "json", path],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode != 0:
        raise ValueError("isn't an audio or video file FFmpeg can read")
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    return {
        "duration": float(data.get("format", {}).get("duration") or 0),
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
        # Cover art inside an MP3 shows up as a video stream, but isn't a real video
        "has_video": any(s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")
                         for s in streams),
    }


def ffmpeg_args(output_format, audio_kbps, max_size):
    """FFmpeg encoding arguments for one of the local converter's output formats."""
    audio_codecs = {"MP3": "libmp3lame", "M4A": "aac", "WAV": "pcm_s16le", "FLAC": "flac", "Opus": "libopus"}
    if output_format in audio_codecs:
        args = ["-vn", "-sn", "-dn", "-c:a", audio_codecs[output_format]]
        if output_format not in LOSSLESS_FORMATS:
            args += ["-b:a", f"{audio_kbps}k"]
        return args

    # H.264 and VP9 need even dimensions. With a size limit, cap the shorter side (so "720p" works
    # for portrait videos too) and never upscale.
    if max_size:
        scale = (f"scale='if(gte(iw,ih),-2,trunc(min(iw,{max_size})/2)*2)'"
                 f":'if(gte(iw,ih),trunc(min(ih,{max_size})/2)*2,-2)'")
    else:
        scale = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    # Subtitle and data tracks are dropped, since most can't be converted between containers
    args = ["-vf", scale, "-sn", "-dn"]
    if output_format == "WebM":
        args += ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-row-mt", "1", "-deadline", "good",
                 "-cpu-used", "4", "-c:a", "libopus", "-b:a", f"{audio_kbps}k"]
    else:
        # H.264 + AAC plays almost everywhere
        args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", f"{audio_kbps}k"]
        if output_format in ("MP4", "MOV"):
            args += ["-movflags", "+faststart"]
    return args


def unique_path(folder, base, ext):
    """A path in folder that doesn't exist yet, adding " (1)", " (2)", ... if needed."""
    path = os.path.join(folder, f"{base}.{ext}")
    number = 1
    while os.path.exists(path):
        path = os.path.join(folder, f"{base} ({number}).{ext}")
        number += 1
    return path


class ErrorLog:
    """yt-dlp logger that keeps error messages, so failures inside a playlist can still be reported."""

    def __init__(self):
        self.errors = []
        self.warnings = []

    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        self.warnings.append(msg)

    def error(self, msg):
        self.errors.append(msg)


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


class ConverterTab(BaseTab):
    """One converter page: format, link, save folder and download button, with an options card beside them."""

    url_label = "URL"
    subtitle = "Paste a link, pick a format, and hit download."
    supports_playlists = True
    file_name = '%(title)s'  # yt-dlp output template, without the folder or extension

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
        if self.supports_playlists:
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

    def build_ydl_options(self, folder_path):
        # Built on the main thread, since Tk variables shouldn't be read from the download thread
        ydl_opts = {
            'ffmpeg_location': FFMPEG_DIR,
            'socket_timeout': 30,
            'retries': 10,
            'fragment_retries': 10,
            'progress_hooks': [self.progress_hook],
            'postprocessor_hooks': [self.postprocessor_hook],
            # YouTube needs a JS runtime to unlock formats; yt-dlp only enables deno by default
            'js_runtimes': {'deno': {}, 'node': {}},
            'quiet': True,
            'noprogress': True,
        }
        if self.media.get() == "audio":
            ydl_opts['format'] = 'bestaudio/best'
            ydl_opts['postprocessors'] = [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': self.audio_format.get().lower(),
                'preferredquality': self.audio_quality.get().split()[0],
            }]
        else:
            ydl_opts['format'] = 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]'
            ydl_opts['merge_output_format'] = 'mp4'
            ydl_opts['nocheckcertificate'] = True
            # Pick the highest resolution up to the chosen one, preferring H.264 because it plays
            # everywhere (YouTube otherwise picks AV1, which some players can't open)
            quality = self.video_quality.get()
            ydl_opts['format_sort'] = ['res' if quality == "Best" else f'res:{quality[:-1]}', 'vcodec:h264']
            ydl_opts['postprocessors'] = []

        # Same postprocessor order as yt-dlp's --embed-subs, --embed-metadata and --embed-thumbnail
        if self.subtitles.get():
            ydl_opts.update({
                'writesubtitles': True,
                'writeautomaticsub': True,  # Fall back to YouTube's auto-generated captions
                # English and regional English (en-US, en-GB) only. yt-dlp matches these case-insensitively,
                # which would also pick up dozens of auto-translations like "en-de" and get rate-limited.
                'subtitleslangs': ['(?-i:en(-[A-Z]+)?)'],
                # A missing or rate-limited subtitle shouldn't fail the whole download
                'ignoreerrors': True,
            })
            if self.media.get() == "audio":
                # Audio files can't hold subtitles, so save them as an .srt file next to it
                ydl_opts['postprocessors'].insert(0, {'key': 'FFmpegSubtitlesConvertor', 'format': 'srt',
                                                      'when': 'before_dl'})
            else:
                ydl_opts['postprocessors'].insert(0, {'key': 'FFmpegEmbedSubtitle',
                                                      'already_have_subtitle': False})
        if self.embed_thumbnail.get():
            ydl_opts['postprocessors'].append({'key': 'FFmpegMetadata', 'add_metadata': True,
                                               'add_chapters': True})
            # WAV files can't hold cover art, but still get the title/artist tags
            if not (self.media.get() == "audio" and self.audio_format.get() == "WAV"):
                ydl_opts['writethumbnail'] = True
                ydl_opts['postprocessors'].append({'key': 'EmbedThumbnail', 'already_have_thumbnail': False})

        folder, name = folder_path, self.file_name
        if self.supports_playlists:
            # For links like watch?v=...&list=..., only download the playlist when asked to
            ydl_opts['noplaylist'] = not self.whole_playlist.get()
            if self.whole_playlist.get():
                # Each playlist gets its own folder of numbered files, and an unavailable video
                # doesn't stop the rest from downloading
                folder = f'{folder_path}/%(playlist_title|)s'
                name = f'%(playlist_index&{{:03d}} - |)s{name}'
                ydl_opts['ignoreerrors'] = True
        trim = self.trim_range()
        if trim:
            ydl_opts['download_ranges'] = download_range_func(None, [trim])
            # Cut exactly at the chosen times instead of the nearest keyframe
            ydl_opts['force_keyframes_at_cuts'] = True
            # Keep trimmed clips apart from full downloads, which yt-dlp would otherwise skip as existing
            name += f' ({time_label(trim[0])}-{time_label(trim[1])})'
        ydl_opts['outtmpl'] = f'{folder}/{name}.%(ext)s'
        ydl_opts.update(self.extra_ydl_options())
        return ydl_opts

    def run_download(self, url, folder_path, ydl_opts):
        self.saved_files = []
        self.playlist_total = None
        log = ErrorLog()
        ydl_opts = {**ydl_opts, 'logger': log, 'post_hooks': [self.saved_files.append]}
        try:
            with YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
        except Exception as e:
            self.after(0, self.download_finished, False, str(e))
            return
        if log.errors and not self.saved_files:
            # With ignoreerrors on, yt-dlp doesn't raise, so report the last error it logged
            self.after(0, self.download_finished, False, log.errors[-1])
        else:
            subtitles_failed = any("unable to download video subtitles" in w.lower() for w in log.warnings)
            note = "subtitles couldn't be downloaded" if subtitles_failed else ""
            self.after(0, self.download_finished, True, folder_path, note)

    def extra_ydl_options(self):
        """Hook for platform-specific yt-dlp options, applied on top of the defaults."""
        return {}

    def friendly_error(self, message):
        """Hook to turn a yt-dlp error into something more helpful."""
        return message

    def download_finished(self, success, info, note=""):
        self.set_running(False)
        if success:
            # Open the folder the files actually went to, e.g. a playlist's own subfolder
            self.last_folder = os.path.dirname(self.saved_files[-1]) if self.saved_files else info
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
            if note:
                text, role = f"{text}   ·   {note}", "warning"
            self.set_status(text, role)
            self.open_folder_button.pack(side="right")
        else:
            self.progress["value"] = 0
            self.set_status("✕  Download failed", "error")
            messagebox.showerror("Error", f"An error occurred while downloading the {self.output_name()}: "
                                          f"{self.friendly_error(info)}")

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
        if Image:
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
        if Image:
            # Grey placeholder until the thumbnail arrives
            thumbnail = tk.Label(row, image=self.thumbnail_placeholder, bg=t.surface_hover, bd=0)
            thumbnail.pack(side="left", padx=(6, 0), pady=6, anchor="n")
            self.thumbnail_labels[video["id"]] = thumbnail
            self.load_thumbnail(video["id"])
        details = tk.Frame(row, bg=t.surface)
        details.pack(side="left", fill="x", expand=True, padx=(8, 4), pady=6)
        title_length = 55 if Image else 70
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
        return 225 - (THUMBNAIL_SIZE[0] + 14 if Image else 0)

    def load_thumbnail(self, video_id):
        if video_id in self.thumbnail_cache:
            self.show_thumbnail(video_id)
        else:
            threading.Thread(target=self.fetch_thumbnail, args=(video_id,), daemon=True).start()

    def fetch_thumbnail(self, video_id):
        # Runs in the background. Only Pillow work happens here; Tk images are made on the main thread.
        try:
            url = f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg"
            with urllib.request.urlopen(url, timeout=10) as response:
                image = Image.open(io.BytesIO(response.read())).convert("RGB")
            image = image.resize(THUMBNAIL_SIZE, Image.LANCZOS)
        except (OSError, ValueError):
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
        # extract_flat lists the results without loading every video's details, which keeps it quick
        ydl_opts = {'quiet': True, 'skip_download': True, 'extract_flat': 'in_playlist', 'logger': ErrorLog(),
                    'socket_timeout': 15, 'js_runtimes': {'deno': {}, 'node': {}}}
        try:
            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"ytsearch{count}:{query}", download=False)
            videos = [entry for entry in info.get("entries") or [] if entry.get("id")]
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
        self.results = list({video["id"]: video for video in videos}.values())  # Drop duplicates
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
    supports_playlists = False
    # Instagram titles are all "Video by <user>", so add the post ID to keep names unique
    file_name = '%(title)s [%(id)s]'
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

    def extra_ydl_options(self):
        opts = {
            # Some reels have no sound: audio should fail clearly, MP4 can still save the silent video
            'format': ('bestaudio/best[acodec!=none]' if self.media.get() == "audio"
                       else 'bestvideo*+bestaudio/best'),
        }
        if self.browser.get() != "None":
            opts['cookiesfrombrowser'] = (self.browser.get().lower(),)
        return opts

    def friendly_error(self, message):
        lowered = message.lower()
        if "requested format is not available" in lowered and self.media.get() == "audio":
            return f"This reel has no sound, so there's no audio to save as an {self.output_name()}."
        if "empty media response" in lowered or "login" in lowered:
            return ("Instagram wouldn't share this post without a login (it may be private or "
                    "age-restricted).\n\nLog in to Instagram in your browser, then choose that browser "
                    "under \"Use login from\" and try again.")
        if "cookie" in lowered or "decrypt" in lowered:
            return (f"Couldn't read the login from {self.browser.get()}. Close the browser completely "
                    "and try again, or use Firefox (Chrome and Edge often lock their cookies).\n\n"
                    f"Details: {message}")
        return message


class TikTokTab(ConverterTab):
    """Public TikTok videos download without a login or watermark."""

    url_label = "VIDEO URL"
    supports_playlists = False
    # Captions can be very long, so trim the title and add the video ID to keep names unique
    file_name = '%(uploader)s - %(title).60B [%(id)s]'

    def build_title(self, body, title):
        # TikTok's logo effect: a white title with cyan and red copies offset behind it
        t = self.theme
        font = tkfont.Font(family=FONT, size=20, weight="bold")
        canvas = tk.Canvas(body, width=font.measure(title) + 4, height=font.metrics("linespace") + 3,
                           bg=t.bg, highlightthickness=0, bd=0)
        canvas.pack(anchor="w")
        for x, y, color in ((0, 0, TIKTOK_CYAN), (3, 3, t.accent), (1.5, 1.5, t.text)):
            canvas.create_text(x, y, text=title, font=font, fill=color, anchor="nw")

    def extra_ydl_options(self):
        return {
            # "download*" formats are watermarked. The "audio" format is the clip's sound/music track
            # rather than the video's own audio, so audio is pulled from the video and only falls back to it.
            # H.264 is preferred for MP4 because Windows can't play TikTok's H.265 files out of the box.
            'format': ('best[acodec!=none][vcodec!=none][format_id!*=download]/best[acodec!=none][vcodec!=none]/bestaudio'
                       if self.media.get() == "audio" else
                       'best[vcodec^=h264][format_id!*=download]/best[vcodec!=none][format_id!*=download]/best[vcodec!=none]'),
        }

    def friendly_error(self, message):
        lowered = message.lower()
        if "ip address is blocked" in lowered:
            return "TikTok doesn't allow this video to be viewed from your country or network."
        if "private" in lowered or "login" in lowered:
            return "This video is private or needs a login, so it can't be downloaded."
        if "unable to find video in feed" in lowered or "not available" in lowered:
            return "This video is unavailable. It may have been deleted, or the link may be wrong."
        return message


class LocalFileTab(BaseTab):
    """Converts audio and video files that are already on the computer with FFmpeg. Nothing is downloaded."""

    def __init__(self, master, theme):
        super().__init__(master, "Files", theme)
        self.files = []
        self.output_format = tk.StringVar(value="MP3")
        self.audio_quality = tk.StringVar(value="192 kbps")
        self.video_size = tk.StringVar(value="Original")
        self.process = None
        self.current_target = None
        self.build()

    def build(self):
        t = self.theme
        left, card = self.build_layout("Local File Converter",
                                       "Convert audio and video files on your computer. Nothing is downloaded.",
                                       "Output")

        self.section_label(left, "FILES")
        files_row = tk.Frame(left, bg=t.bg)
        files_row.pack(fill="x", pady=(6, 18))
        self.files_entry = self.make_entry(files_row)
        self.files_entry.config(state="readonly", cursor="hand2")
        self.files_entry.bind("<Button-1>", lambda e: self.choose_files())
        self.make_button(files_row, "Choose", self.choose_files).pack(side="left", fill="y", padx=(8, 0))

        self.build_folder_row(left)
        self.build_action_button(left, "Convert")
        self.build_status(left)

        grid = tk.Frame(card, bg=t.surface)
        grid.pack(anchor="w")
        cell = self.option_field(grid, "CONVERT TO", 0, 0)
        self.make_dropdown(cell, self.output_format, AUDIO_FORMATS + VIDEO_CONTAINERS).pack(anchor="w", pady=(6, 0))
        cell = self.option_field(grid, "AUDIO QUALITY", 0, 1)
        self.audio_quality_dropdown = self.make_dropdown(cell, self.audio_quality, AUDIO_QUALITIES)
        self.audio_quality_dropdown.pack(anchor="w", pady=(6, 0))
        cell = self.option_field(grid, "VIDEO SIZE", 1, 0)
        self.video_size_dropdown = self.make_dropdown(cell, self.video_size, VIDEO_SIZES)
        self.video_size_dropdown.pack(anchor="w", pady=(6, 0))
        tk.Label(card, text="New files are saved next to the originals by default and never overwrite "
                            "anything.", bg=t.surface, fg=t.muted, font=(FONT, 9), justify="left",
                 wraplength=250).pack(anchor="w", pady=(4, 0))
        self.trace(self.output_format, self.update_option_states)
        self.update_option_states()

    def update_option_states(self):
        fmt = self.output_format.get()
        # Bitrate doesn't apply to lossless audio, and size only applies to video
        self.audio_quality_dropdown.config(state="disabled" if fmt in LOSSLESS_FORMATS else "normal")
        self.video_size_dropdown.config(state="normal" if fmt in VIDEO_CONTAINERS else "disabled")

    def choose_files(self):
        if self.running:
            return
        files = filedialog.askopenfilenames(title="Choose files to convert", filetypes=MEDIA_FILE_TYPES)
        if not files:
            return
        self.files = list(files)
        self.show_files()
        # Save next to the originals by default
        self.folder_path_entry.delete(0, tk.END)
        self.folder_path_entry.insert(0, os.path.dirname(self.files[0]))
        self.open_folder_button.pack_forget()
        self.progress["value"] = 0
        count = len(self.files)
        self.set_status(f"{count} file{'s' if count > 1 else ''} ready to convert")

    def show_files(self):
        names = [os.path.basename(f) for f in self.files]
        text = names[0] if len(names) == 1 else f"{len(names)} files: {', '.join(names)}"
        self.files_entry.config(state="normal")
        self.files_entry.delete(0, tk.END)
        self.files_entry.insert(0, text)
        self.files_entry.config(state="readonly")

    def restore_state(self, state):
        super().restore_state(state)
        if self.files:
            self.show_files()

    def start(self):
        if self.running:
            return
        if not self.files:
            self.set_status("Please choose one or more files to convert.", "error")
            return
        folder_path = self.checked_folder()
        if not folder_path:
            return
        size = self.video_size.get()
        args = ffmpeg_args(self.output_format.get(), self.audio_quality.get().split()[0],
                           None if size == "Original" else int(size[:-1]))
        self.set_running(True, "Converting…")
        threading.Thread(target=self.run_conversion,
                         args=(list(self.files), folder_path, self.output_format.get(), args),
                         daemon=True).start()

    def run_conversion(self, files, folder_path, output_format, args):
        converted, failed = [], []
        for index, path in enumerate(files):
            name = os.path.basename(path)
            prefix = f"File {index + 1} of {len(files)}   ·   " if len(files) > 1 else ""
            try:
                self.convert_file(path, folder_path, output_format, args, index, len(files), prefix)
                converted.append(self.current_target)
            except (ValueError, OSError) as e:
                failed.append(f"{name}: {e}")
        self.current_target = None
        self.after(0, self.conversion_finished, converted, failed, len(files), output_format)

    def convert_file(self, path, folder_path, output_format, args, index, count, prefix):
        name = os.path.basename(path)
        info = probe_media(path)
        if output_format in VIDEO_CONTAINERS and not info["has_video"]:
            raise ValueError("has no video, so choose an audio format for it")
        if output_format not in VIDEO_CONTAINERS and not info["has_audio"]:
            raise ValueError("has no audio to convert")

        # Never overwrite anything, including the original when converting to the same format
        base = os.path.splitext(name)[0]
        self.current_target = unique_path(folder_path, base, output_format.lower())
        self.process = subprocess.Popen(
            [f"{FFMPEG_DIR}/ffmpeg.exe", "-hide_banner", "-loglevel", "error", "-nostdin", "-n",
             "-i", path, *args, "-progress", "pipe:1", "-nostats", self.current_target],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW)

        # FFmpeg reports how far it got as "out_time_us=<microseconds>" lines
        for line in self.process.stdout:
            key, _, value = line.strip().partition("=")
            if key == "out_time_us" and value.isdigit() and info["duration"]:
                file_percent = min(int(value) / 1_000_000 / info["duration"], 1)
                overall = (index + file_percent) / count * 100
                self.after(0, self.update_progress, overall,
                           f"{prefix}Converting {name}…   {file_percent * 100:.0f}%")
        errors = self.process.stderr.read().strip()
        if self.process.wait() != 0:
            if os.path.exists(self.current_target):
                os.remove(self.current_target)
            raise ValueError(errors.splitlines()[-1] if errors else "FFmpeg couldn't convert it")

    def conversion_finished(self, converted, failed, total, output_format):
        self.set_running(False)
        if converted:
            self.last_folder = os.path.dirname(converted[-1])
            self.progress["value"] = 100
            if failed:
                self.set_status(f"✓  Converted {len(converted)} of {total} files   ·   "
                                f"{len(failed)} failed", "warning")
            elif total > 1:
                self.set_status(f"✓  Converted all {total} files to {output_format}", "success")
            else:
                self.set_status(f"✓  Converted to {output_format}", "success")
            self.open_folder_button.pack(side="right")
        else:
            self.progress["value"] = 0
            self.set_status("✕  Conversion failed", "error")
        if failed:
            messagebox.showerror("Error", "These files couldn't be converted:\n\n" + "\n".join(failed))

    def stop(self):
        # Don't leave FFmpeg running, or a half-written file behind, when the app closes
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.wait()
            if self.current_target and os.path.exists(self.current_target):
                os.remove(self.current_target)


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


class App(tk.Tk):
    window_width = 1020
    sidebar_width = 190

    def __init__(self):
        super().__init__()
        self.title("YouTube, Instagram & TikTok Converter")
        self.resizable(False, False)
        self.overrideredirect(True)
        self.iconbitmap("./images/app_logo.ico")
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
            logo = tk.PhotoImage(file="./images/app_logo.png")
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


if __name__ == "__main__":
    # Give the app its own taskbar identity so it shows its icon instead of Python's
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("YTtoMP3.Converter")
    app = App()
    app.mainloop()
