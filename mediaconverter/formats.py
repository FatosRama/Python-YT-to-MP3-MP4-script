"""The formats and qualities the app offers, and helpers for times, sizes and text."""
import math
import re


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
