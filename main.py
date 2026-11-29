import ctypes
import ctypes.wintypes
import math
import os
import json
import re
import subprocess
import threading
import tkinter as tk
from tkinter import ttk
from tkinter import filedialog
from tkinter import messagebox
from yt_dlp import YoutubeDL
from yt_dlp.utils import download_range_func


# Color palette
BG = "#0B1F24"
SURFACE = "#0D2A30"
SURFACE_HOVER = "#12404A"
SURFACE_RAISED = "#185463"
ACCENT = "#2EA9BF"
ACCENT_HOVER = "#3CC3DA"
TEXT = "#E6F4F7"
MUTED = "#7FA7AF"
ERROR = "#E5736B"
SUCCESS = "#5BD08A"
WARNING = "#E8B94A"
IG_ACCENT = "#E1306C"
IG_ACCENT_HOVER = "#F0568A"
TT_ACCENT = "#25F4EE"
TT_ACCENT_HOVER = "#7DF9F5"
FILES_ACCENT = "#A78BFA"
FILES_ACCENT_HOVER = "#C4B5FD"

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


class HoverButton(tk.Button):
    """Flat button that changes color on hover."""

    def __init__(self, master, bg=SURFACE, hover_bg=SURFACE_HOVER, fg=ACCENT, **kwargs):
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
    """Shared look and behaviour of every tab: styled widgets, save folder, action button and progress."""

    def __init__(self, master, name, accent, accent_hover, accent_fg):
        super().__init__(master, bg=BG)
        self.accent = accent
        self.accent_hover = accent_hover
        self.accent_fg = accent_fg
        self.running = False
        self.last_folder = None

        self.progress_style = f"{name}.Horizontal.TProgressbar"
        ttk.Style(self).configure(self.progress_style, troughcolor=SURFACE, background=accent,
                                  bordercolor=SURFACE, lightcolor=accent, darkcolor=accent, thickness=10)

    def start(self):
        """The tab's main action, run by its big button and the Enter key."""
        raise NotImplementedError

    def stop(self):
        """Hook to clean up background work when the app closes."""

    # ---------- Shared sections ----------

    def build_header(self, body, title, subtitle):
        tk.Label(body, text=title, bg=BG, fg=self.accent, font=(FONT, 20, "bold")).pack(anchor="w")
        tk.Label(body, text=subtitle, bg=BG, fg=MUTED, font=(FONT, 10)).pack(anchor="w", pady=(2, 22))

    def build_folder_row(self, body):
        self.section_label(body, "SAVE TO")
        folder_row = tk.Frame(body, bg=BG)
        folder_row.pack(fill="x", pady=(6, 10))
        self.folder_path_entry = self.make_entry(folder_row)
        HoverButton(folder_row, text="Browse", font=(FONT, 10, "bold"), width=9, fg=self.accent,
                    command=self.browse_folder).pack(side="left", fill="y", padx=(8, 0))
        default_folder = os.path.join(os.path.expanduser("~"), "Downloads")
        if os.path.isdir(default_folder):
            self.folder_path_entry.insert(0, default_folder)

    def build_action_button(self, body, text):
        self.action_text = text
        self.action_button = HoverButton(body, text=text, bg=self.accent, hover_bg=self.accent_hover,
                                         fg=self.accent_fg, font=(FONT, 13, "bold"), pady=10,
                                         command=self.start)
        self.action_button.pack(fill="x")

    def build_status(self, body):
        self.progress = ttk.Progressbar(body, style=self.progress_style, mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(18, 6))

        status_row = tk.Frame(body, bg=BG)
        status_row.pack(fill="x")
        self.status_label = tk.Label(status_row, text="Ready", bg=BG, fg=MUTED, font=(FONT, 10),
                                     anchor="w")
        self.status_label.pack(side="left", fill="x", expand=True)
        self.open_folder_button = HoverButton(status_row, text="Open folder", font=(FONT, 9, "bold"),
                                              fg=self.accent, padx=10, command=self.open_folder)

    def set_running(self, running, busy_text=None):
        """Lock the action button while work runs in the background, and unlock it afterwards."""
        self.running = running
        if running:
            self.open_folder_button.pack_forget()
            self.progress["value"] = 0
            self.action_button.config(state="disabled", text=busy_text, disabledforeground=MUTED)
            self.action_button.set_colors(SURFACE_HOVER, SURFACE_HOVER, MUTED)
        else:
            self.stop_busy()
            self.action_button.config(state="normal", text=self.action_text)
            self.action_button.set_colors(self.accent, self.accent_hover, self.accent_fg)

    # ---------- Widgets ----------

    def option_column(self, row, text):
        col = tk.Frame(row, bg=row["bg"])
        col.pack(side="left", anchor="n", padx=(0, 18))
        self.section_label(col, text)
        return col

    def section_label(self, parent, text):
        tk.Label(parent, text=text, bg=parent["bg"], fg=MUTED, font=(FONT, 9, "bold")).pack(anchor="w")

    def make_entry(self, parent):
        # Wrap the entry in a frame so it gets inner padding and a focus-highlight border
        border = tk.Frame(parent, bg=SURFACE_HOVER)
        border.pack(side="left", fill="x", expand=True)
        inner = tk.Frame(border, bg=SURFACE)
        inner.pack(fill="x", padx=1, pady=1)
        entry = tk.Entry(inner, font=(FONT, 12), bg=SURFACE, fg=TEXT, insertbackground=self.accent,
                         relief="flat", bd=0)
        entry.pack(fill="x", padx=10, ipady=8)
        entry.bind("<FocusIn>", lambda e: border.config(bg=self.accent))
        entry.bind("<FocusOut>", lambda e: border.config(bg=SURFACE_HOVER))
        return entry

    def make_checkbox(self, parent, text, variable):
        bg = parent["bg"]
        return tk.Checkbutton(parent, text=text, variable=variable, bg=bg, fg=TEXT, activebackground=bg,
                              activeforeground=TEXT, selectcolor=SURFACE_HOVER, font=(FONT, 10), bd=0,
                              highlightthickness=0, cursor="hand2")

    def make_dropdown(self, parent, variable, values, width=10, bg=SURFACE, size=10, pady=8):
        button = tk.Menubutton(parent, bg=bg, fg=TEXT,
                               activebackground=SURFACE_RAISED if bg == SURFACE_HOVER else SURFACE_HOVER,
                               activeforeground=TEXT, disabledforeground=MUTED, relief="flat", bd=0,
                               font=(FONT, size, "bold"), width=width, pady=pady, cursor="hand2")
        menu = tk.Menu(button, tearoff=0, bg=SURFACE, fg=TEXT, activebackground=self.accent,
                       activeforeground=self.accent_fg, bd=0, font=(FONT, 10))
        for value in values:
            menu.add_radiobutton(label=value, variable=variable, value=value)
        button.config(menu=menu)
        # Show the current value with a dropdown arrow (the native indicator looks out of place)
        show_value = lambda *_: button.config(text=f"{variable.get()}  ▾")
        variable.trace_add("write", show_value)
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
            self.set_status("Please select a folder to save the media.", ERROR)
        elif not os.path.isdir(folder_path):
            self.set_status("That folder doesn't exist.", ERROR)
        else:
            return folder_path
        self.folder_path_entry.focus_set()
        return None

    def open_folder(self):
        if self.last_folder and os.path.isdir(self.last_folder):
            os.startfile(self.last_folder)

    def set_status(self, text, color=MUTED):
        self.status_label.config(text=text, fg=color)

    def update_progress(self, percent, text):
        self.stop_busy()
        self.progress["value"] = percent
        self.set_status(text, self.accent)

    def start_busy(self, text):
        # Moving bar for steps that don't report progress, like downloading only part of a video
        self.progress.config(mode="indeterminate")
        self.progress.start(12)
        self.set_status(text, self.accent)

    def stop_busy(self):
        if str(self.progress["mode"]) == "indeterminate":
            self.progress.stop()
            self.progress.config(mode="determinate")


class ConverterTab(BaseTab):
    """One converter page: format picker, URL, save folder, options, download button and progress."""

    url_label = "URL"
    supports_playlists = True
    file_name = '%(title)s'  # yt-dlp output template, without the folder or extension

    def __init__(self, master, platform, accent, accent_hover, accent_fg):
        super().__init__(master, platform, accent, accent_hover, accent_fg)
        self.platform = platform

        self.media = tk.StringVar(value="audio")
        self.audio_format = tk.StringVar(value="MP3")
        self.audio_quality = tk.StringVar(value="192 kbps")
        self.video_quality = tk.StringVar(value="Best")
        self.whole_playlist = tk.BooleanVar(value=False)
        self.embed_thumbnail = tk.BooleanVar(value=False)
        self.subtitles = tk.BooleanVar(value=False)
        self.options_open = False
        self.saved_files = []
        self.playlist_total = None

        self.build()

    # ---------- UI construction ----------

    def build(self):
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=40, pady=(22, 24))

        self.build_header(body, f"{self.platform} to MP3/MP4 Converter",
                          "Paste a link, pick a format, and hit download.")

        # Audio/video toggle
        format_row = tk.Frame(body, bg=BG)
        format_row.pack(fill="x", pady=(0, 20))
        format_col = tk.Frame(format_row, bg=BG)
        format_col.pack(side="left")
        self.section_label(format_col, "FORMAT")
        toggle = tk.Frame(format_col, bg=SURFACE)
        toggle.pack(anchor="w", pady=(6, 0))
        self.audio_button = HoverButton(toggle, font=(FONT, 11, "bold"), width=16, pady=8,
                                        command=lambda: self.select_media("audio"))
        self.audio_button.pack(side="left", padx=3, pady=3)
        self.video_button = HoverButton(toggle, font=(FONT, 11, "bold"), width=16, pady=8,
                                        command=lambda: self.select_media("video"))
        self.video_button.pack(side="left", padx=(0, 3), pady=3)
        self.select_media("audio")
        self.build_extra_options(format_row)

        # URL input
        self.section_label(body, f"{self.platform.upper()} {self.url_label}")
        url_row = tk.Frame(body, bg=BG)
        url_row.pack(fill="x", pady=(6, 20))
        self.url_entry = self.make_entry(url_row)
        HoverButton(url_row, text="Paste", font=(FONT, 10, "bold"), width=9, fg=self.accent,
                    command=self.paste_url).pack(side="left", fill="y", padx=(8, 0))

        self.build_folder_row(body)

        # Extra settings stay hidden until "More options" is clicked, to keep the main screen simple
        self.options_button = HoverButton(body, text="⚙  More options  ▾", bg=BG, hover_bg=SURFACE,
                                          fg=MUTED, font=(FONT, 10, "bold"), padx=6, pady=4,
                                          command=self.toggle_options)
        self.options_button.pack(anchor="w", pady=(0, 12))
        self.options_panel = tk.Frame(body, bg=SURFACE)
        self.build_options(self.options_panel)

        self.build_action_button(body, "Download")
        self.build_status(body)

    def build_extra_options(self, parent):
        """Hook for platform-specific controls next to the format toggle."""

    def build_options(self, panel):
        row = tk.Frame(panel, bg=SURFACE)
        row.pack(fill="x", padx=16, pady=14)
        col = self.option_column(row, "AUDIO FORMAT")
        self.make_dropdown(col, self.audio_format, AUDIO_FORMATS, bg=SURFACE_HOVER).pack(anchor="w", pady=(6, 0))
        col = self.option_column(row, "AUDIO QUALITY")
        self.audio_quality_dropdown = self.make_dropdown(col, self.audio_quality, AUDIO_QUALITIES,
                                                         bg=SURFACE_HOVER)
        self.audio_quality_dropdown.pack(anchor="w", pady=(6, 0))
        col = self.option_column(row, "VIDEO QUALITY")
        self.make_dropdown(col, self.video_quality, VIDEO_QUALITIES, bg=SURFACE_HOVER).pack(anchor="w", pady=(6, 0))
        col = self.option_column(row, "TRIM (OPTIONAL)")
        trim_row = tk.Frame(col, bg=SURFACE)
        trim_row.pack(anchor="w", pady=(6, 0))
        self.trim_start = self.make_time_entry(trim_row, "start")
        tk.Label(trim_row, text="–", bg=SURFACE, fg=MUTED, font=(FONT, 10, "bold")).pack(side="left", padx=4)
        self.trim_end = self.make_time_entry(trim_row, "end")

        checkbox_row = tk.Frame(panel, bg=SURFACE)
        checkbox_row.pack(fill="x", padx=16, pady=(0, 14))
        self.make_checkbox(checkbox_row, "Embed cover art & tags", self.embed_thumbnail).pack(side="left", padx=(0, 24))
        self.make_checkbox(checkbox_row, "English subtitles", self.subtitles).pack(side="left", padx=(0, 24))
        if self.supports_playlists:
            self.make_checkbox(checkbox_row, "Download whole playlist",
                               self.whole_playlist).pack(side="left", padx=(0, 24))

        # Keep the toggle labels in sync with the chosen format and quality
        for variable in (self.audio_format, self.video_quality):
            variable.trace_add("write", lambda *_: self.update_toggle_labels())
        self.update_toggle_labels()

    def make_time_entry(self, parent, placeholder):
        # Small entry that shows a grey placeholder ("start"/"end") while it's empty
        entry = tk.Entry(parent, width=7, font=(FONT, 10, "bold"), bg=SURFACE_HOVER, fg=MUTED,
                         insertbackground=self.accent, relief="flat", bd=0, justify="center")
        entry.pack(side="left", ipady=7)
        entry.insert(0, placeholder)
        entry.placeholder = placeholder

        def on_focus_in(_):
            if entry.get() == placeholder:
                entry.delete(0, tk.END)
            entry.config(fg=TEXT)

        def on_focus_out(_):
            if not entry.get().strip():
                entry.delete(0, tk.END)
                entry.insert(0, placeholder)
                entry.config(fg=MUTED)

        entry.bind("<FocusIn>", on_focus_in)
        entry.bind("<FocusOut>", on_focus_out)
        return entry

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
        self.media.set(media)
        selected, other = ((self.audio_button, self.video_button) if media == "audio"
                           else (self.video_button, self.audio_button))
        selected.set_colors(self.accent, self.accent_hover, self.accent_fg)
        other.set_colors(SURFACE, SURFACE_HOVER, MUTED)
        self.update_toggle_labels()

    def update_toggle_labels(self):
        self.audio_button.config(text=f"♪  {self.audio_format.get()}  ·  Audio")
        quality = self.video_quality.get()
        self.video_button.config(text=f"▶  MP4  ·  {'Video' if quality == 'Best' else quality}")
        # Bitrate doesn't apply to lossless formats
        if hasattr(self, "audio_quality_dropdown"):
            lossless = self.audio_format.get() in LOSSLESS_FORMATS
            self.audio_quality_dropdown.config(state="disabled" if lossless else "normal")

    def output_name(self):
        return self.audio_format.get() if self.media.get() == "audio" else "MP4"

    def toggle_options(self):
        self.options_open = not self.options_open
        if self.options_open:
            self.options_panel.pack(fill="x", pady=(0, 18), before=self.action_button)
            self.options_button.config(text="⚙  Fewer options  ▴")
        else:
            self.options_panel.pack_forget()
            self.options_button.config(text="⚙  More options  ▾")
        self.winfo_toplevel().fit_to_content()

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
            text, color = f"✓  {self.output_name()} saved successfully", SUCCESS
            if self.playlist_total or saved > 1:
                missing = max((self.playlist_total or saved) - saved, 0)
                if missing:
                    text = f"✓  Saved {saved} of {saved + missing} files   ·   {missing} couldn't be downloaded"
                    color = WARNING
                else:
                    text = f"✓  Saved all {saved} {self.output_name()} files"
            if note:
                text, color = f"{text}   ·   {note}", WARNING
            self.set_status(text, color)
            self.open_folder_button.pack(side="right")
        else:
            self.progress["value"] = 0
            self.set_status("✕  Download failed", ERROR)
            messagebox.showerror("Error", f"An error occurred while downloading the {self.output_name()}: "
                                          f"{self.friendly_error(info)}")

    def start(self):
        if self.running:
            return
        url = self.url_entry.get().strip()
        if not url:
            self.set_status(f"Please enter a {self.platform} URL.", ERROR)
            self.url_entry.focus_set()
            return
        folder_path = self.checked_folder()
        if not folder_path:
            return
        try:
            self.trim_range()
        except ValueError as e:
            self.set_status(str(e), ERROR)
            if not self.options_open:
                self.toggle_options()
            return

        self.set_running(True, "Downloading…")
        if self.trim_range():
            self.start_busy("Downloading the selected part…")
        else:
            self.set_status("Starting download…", self.accent)

        ydl_opts = self.build_ydl_options(folder_path)
        threading.Thread(target=self.run_download, args=(url, folder_path, ydl_opts), daemon=True).start()


class InstagramTab(ConverterTab):
    """Public reels download without a login; the browser picker is for private or restricted posts."""

    url_label = "REEL URL"
    supports_playlists = False
    # Instagram titles are all "Video by <user>", so add the post ID to keep names unique
    file_name = '%(title)s [%(id)s]'
    browsers = ["None", "Firefox", "Chrome", "Edge", "Brave", "Opera"]

    def build_extra_options(self, parent):
        self.browser = tk.StringVar(value="None")

        col = tk.Frame(parent, bg=BG)
        col.pack(side="right", anchor="n")
        self.section_label(col, "USE LOGIN FROM")
        self.make_dropdown(col, self.browser, self.browsers, size=11, pady=11).pack(anchor="w", pady=(6, 0))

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

    def __init__(self, master, accent, accent_hover, accent_fg):
        super().__init__(master, "Files", accent, accent_hover, accent_fg)
        self.files = []
        self.output_format = tk.StringVar(value="MP3")
        self.audio_quality = tk.StringVar(value="192 kbps")
        self.video_size = tk.StringVar(value="Original")
        self.process = None
        self.current_target = None
        self.build()

    def build(self):
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=40, pady=(22, 24))

        self.build_header(body, "Local File Converter",
                          "Convert audio and video files on your computer. Nothing is downloaded.")

        options_row = tk.Frame(body, bg=BG)
        options_row.pack(fill="x", pady=(0, 20))
        col = self.option_column(options_row, "CONVERT TO")
        self.make_dropdown(col, self.output_format, AUDIO_FORMATS + VIDEO_CONTAINERS,
                           width=12, size=11, pady=11).pack(anchor="w", pady=(6, 0))
        col = self.option_column(options_row, "AUDIO QUALITY")
        self.audio_quality_dropdown = self.make_dropdown(col, self.audio_quality, AUDIO_QUALITIES,
                                                         width=12, size=11, pady=11)
        self.audio_quality_dropdown.pack(anchor="w", pady=(6, 0))
        col = self.option_column(options_row, "VIDEO SIZE")
        self.video_size_dropdown = self.make_dropdown(col, self.video_size, VIDEO_SIZES,
                                                      width=12, size=11, pady=11)
        self.video_size_dropdown.pack(anchor="w", pady=(6, 0))
        self.output_format.trace_add("write", lambda *_: self.update_option_states())
        self.update_option_states()

        self.section_label(body, "FILES")
        files_row = tk.Frame(body, bg=BG)
        files_row.pack(fill="x", pady=(6, 20))
        self.files_entry = self.make_entry(files_row)
        self.files_entry.config(state="readonly", readonlybackground=SURFACE, cursor="hand2")
        self.files_entry.bind("<Button-1>", lambda e: self.choose_files())
        HoverButton(files_row, text="Choose", font=(FONT, 10, "bold"), width=9, fg=self.accent,
                    command=self.choose_files).pack(side="left", fill="y", padx=(8, 0))

        self.build_folder_row(body)
        tk.Frame(body, bg=BG, height=14).pack()
        self.build_action_button(body, "Convert")
        self.build_status(body)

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
        names = [os.path.basename(f) for f in self.files]
        text = names[0] if len(names) == 1 else f"{len(names)} files: {', '.join(names)}"
        self.files_entry.config(state="normal")
        self.files_entry.delete(0, tk.END)
        self.files_entry.insert(0, text)
        self.files_entry.config(state="readonly")
        # Save next to the originals by default
        self.folder_path_entry.delete(0, tk.END)
        self.folder_path_entry.insert(0, os.path.dirname(self.files[0]))
        self.open_folder_button.pack_forget()
        self.progress["value"] = 0
        self.set_status(f"{len(names)} file{'s' if len(names) > 1 else ''} ready to convert")

    def start(self):
        if self.running:
            return
        if not self.files:
            self.set_status("Please choose one or more files to convert.", ERROR)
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
                                f"{len(failed)} failed", WARNING)
            elif total > 1:
                self.set_status(f"✓  Converted all {total} files to {output_format}", SUCCESS)
            else:
                self.set_status(f"✓  Converted to {output_format}", SUCCESS)
            self.open_folder_button.pack(side="right")
        else:
            self.progress["value"] = 0
            self.set_status("✕  Conversion failed", ERROR)
        if failed:
            messagebox.showerror("Error", "These files couldn't be converted:\n\n" + "\n".join(failed))

    def stop(self):
        # Don't leave FFmpeg running, or a half-written file behind, when the app closes
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.wait()
            if self.current_target and os.path.exists(self.current_target):
                os.remove(self.current_target)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("YouTube, Instagram & TikTok Converter")
        self.resizable(False, False)
        self.overrideredirect(True)
        self.iconbitmap("./images/app_logo.ico")
        self.window_width = 720
        self.window_height = 640
        self.x = (self.winfo_screenwidth() // 2) - (self.window_width // 2)
        self.y = (self.winfo_screenheight() // 2) - (self.window_height // 2)
        self.geometry(f"{self.window_width}x{self.window_height}+{self.x}+{self.y}")
        self.configure(bg=ACCENT)  # Shows as a 1px border around the window

        ttk.Style(self).theme_use("clam")

        self.root_frame = tk.Frame(self, bg=BG)
        self.root_frame.pack(fill="both", expand=True, padx=1, pady=1)

        self.build_title_bar()
        self.build_tabs()
        self.protocol("WM_DELETE_WINDOW", self.close)  # e.g. closing it from the taskbar

        self.bind("<Return>", lambda e: self.current_tab.start())
        self.bind("<Map>", self.on_restore)
        self.after(10, self.show_in_taskbar)

    # ---------- UI construction ----------

    def build_title_bar(self):
        bar = tk.Frame(self.root_frame, bg=SURFACE, height=40)
        bar.pack(fill="x")
        bar.pack_propagate(False)

        try:
            logo = tk.PhotoImage(file="./images/app_logo.png")
            self.logo_image = logo.subsample(max(1, logo.width() // 28))
            tk.Label(bar, image=self.logo_image, bg=SURFACE).pack(side="left", padx=(12, 6))
        except tk.TclError:
            pass

        title = tk.Label(bar, text="Media Converter", bg=SURFACE, fg=TEXT, font=(FONT, 10, "bold"))
        title.pack(side="left")

        close_btn = HoverButton(bar, text="✕", bg=SURFACE, hover_bg="#C0392B", fg=TEXT,
                                font=(FONT, 11), width=4, command=self.close)
        close_btn.pack(side="right", fill="y")
        min_btn = HoverButton(bar, text="—", bg=SURFACE, hover_bg=SURFACE_HOVER, fg=TEXT,
                              font=(FONT, 10), width=4, command=self.minimize)
        min_btn.pack(side="right", fill="y")

        # Let the user drag the borderless window around by its title bar
        for widget in (bar, title):
            widget.bind("<ButtonPress-1>", self.start_move)
            widget.bind("<B1-Motion>", self.do_move)

    def build_tabs(self):
        tab_bar = tk.Frame(self.root_frame, bg=BG)
        tab_bar.pack(fill="x", padx=40, pady=(14, 0))
        tk.Frame(self.root_frame, bg=SURFACE_HOVER, height=1).pack(fill="x", padx=40)

        content = tk.Frame(self.root_frame, bg=BG)
        content.pack(fill="both", expand=True)

        self.tabs = {
            "YouTube": ConverterTab(content, "YouTube", ACCENT, ACCENT_HOVER, BG),
            "Instagram": InstagramTab(content, "Instagram", IG_ACCENT, IG_ACCENT_HOVER, TEXT),
            "TikTok": TikTokTab(content, "TikTok", TT_ACCENT, TT_ACCENT_HOVER, BG),
            "Files": LocalFileTab(content, FILES_ACCENT, FILES_ACCENT_HOVER, BG),
        }
        icons = {"YouTube": "▶", "Instagram": "◎", "TikTok": "♪", "Files": "⇄"}

        self.tab_buttons = {}
        for name in self.tabs:
            holder = tk.Frame(tab_bar, bg=BG)
            holder.pack(side="left", padx=(0, 6))
            button = HoverButton(holder, text=f"{icons[name]}  {name}", bg=BG, hover_bg=SURFACE,
                                 fg=MUTED, font=(FONT, 11, "bold"), padx=16, pady=6,
                                 command=lambda n=name: self.show_tab(n))
            button.pack()
            underline = tk.Frame(holder, bg=BG, height=3)
            underline.pack(fill="x")
            self.tab_buttons[name] = (button, underline)

        self.show_tab("YouTube")

    def show_tab(self, name):
        for tab_name, (button, underline) in self.tab_buttons.items():
            tab = self.tabs[tab_name]
            if tab_name == name:
                button.set_colors(BG, SURFACE, tab.accent)
                underline.config(bg=tab.accent)
                tab.pack(fill="both", expand=True)
            else:
                button.set_colors(BG, SURFACE, MUTED)
                underline.config(bg=BG)
                tab.pack_forget()
        self.current_tab = self.tabs[name]
        self.configure(bg=self.current_tab.accent)  # Window border follows the active tab's color
        self.fit_to_content()

    def fit_to_content(self):
        # Resize the window to the active tab, e.g. when its options panel opens or closes
        self.update_idletasks()
        height = self.root_frame.winfo_reqheight() + 2
        # Move the window up if it would grow past the bottom of the screen or under the taskbar
        work_area = ctypes.wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(work_area), 0)  # SPI_GETWORKAREA
        y = max(work_area.top, min(self.winfo_y(), work_area.bottom - height))
        self.geometry(f"{self.window_width}x{height}+{self.winfo_x()}+{y}")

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
