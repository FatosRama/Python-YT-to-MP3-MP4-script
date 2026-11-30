"""Searching YouTube and fetching video thumbnails. Nothing here touches the window."""
import io
import urllib.request

from yt_dlp import YoutubeDL

try:
    from PIL import Image
except ImportError:  # Thumbnails are optional; search results still work without them
    Image = None

from mediaconverter.services.downloader import JS_RUNTIMES, ErrorLog


def search_youtube(query, count):
    """The first `count` YouTube results for query, as yt-dlp entries (id, title, channel, duration,
    view_count, live_status, ...). Raises yt-dlp's errors, for example when offline."""
    # extract_flat lists the results without loading every video's details, which keeps it quick
    ydl_opts = {'quiet': True, 'skip_download': True, 'extract_flat': 'in_playlist', 'logger': ErrorLog(),
                'socket_timeout': 15, 'js_runtimes': JS_RUNTIMES}
    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(f"ytsearch{count}:{query}", download=False)
    videos = [entry for entry in info.get("entries") or [] if entry.get("id")]
    return list({video["id"]: video for video in videos}.values())  # Drop duplicates


def fetch_thumbnail(video_id, size):
    """A video's thumbnail as a Pillow image of the given size, or None if it couldn't be loaded."""
    if Image is None:
        return None
    try:
        url = f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg"
        with urllib.request.urlopen(url, timeout=10) as response:
            image = Image.open(io.BytesIO(response.read())).convert("RGB")
        return image.resize(size, Image.LANCZOS)
    except (OSError, ValueError):
        return None
