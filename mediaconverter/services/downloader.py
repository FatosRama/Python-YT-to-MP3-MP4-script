"""Downloading from YouTube, Instagram and TikTok with yt-dlp. Nothing here touches the window."""
from dataclasses import dataclass, field

from yt_dlp import YoutubeDL
from yt_dlp.utils import download_range_func

from mediaconverter.formats import time_label
from mediaconverter import paths

# YouTube needs a JS runtime to unlock formats; yt-dlp only enables deno by default
JS_RUNTIMES = {'deno': {}, 'node': {}}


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


@dataclass
class DownloadRequest:
    """Everything the user picked for one download."""
    folder: str
    media: str = "audio"           # "audio" or "video"
    audio_format: str = "MP3"
    audio_kbps: str = "192"
    video_quality: str = "Best"    # "Best", or the highest resolution to allow, like "720p"
    whole_playlist: bool = False
    embed_thumbnail: bool = False
    subtitles: bool = False
    trim: tuple = None             # (start, end) seconds to keep, or None for the whole video
    login_browser: str = None      # Browser to borrow the user's login from, like "Firefox"

    def output_name(self):
        return self.audio_format if self.media == "audio" else "MP4"


@dataclass
class DownloadResult:
    saved_files: list = field(default_factory=list)
    error: str = None  # Set when nothing could be downloaded
    note: str = ""     # A problem that didn't stop the download, like missing subtitles


class Site:
    """Download rules every site shares. Each site overrides what it does differently."""
    name = ""
    supports_playlists = True
    file_name = '%(title)s'  # yt-dlp output template, without the folder or extension

    def extra_options(self, request):
        """Site-specific yt-dlp options, applied on top of the defaults."""
        return {}

    def friendly_error(self, message, request):
        """Turn a yt-dlp error into something more helpful."""
        if "ffmpeg" in message.lower() and "not found" in message.lower():
            return paths.FFMPEG_MISSING
        return message


class YouTube(Site):
    name = "YouTube"


class Instagram(Site):
    """Public reels download without a login; a browser login is for private or restricted posts."""
    name = "Instagram"
    supports_playlists = False
    # Instagram titles are all "Video by <user>", so add the post ID to keep names unique
    file_name = '%(title)s [%(id)s]'

    def extra_options(self, request):
        opts = {
            # Some reels have no sound: audio should fail clearly, MP4 can still save the silent video
            'format': ('bestaudio/best[acodec!=none]' if request.media == "audio"
                       else 'bestvideo*+bestaudio/best'),
        }
        if request.login_browser:
            opts['cookiesfrombrowser'] = (request.login_browser.lower(),)
        return opts

    def friendly_error(self, message, request):
        lowered = message.lower()
        if "requested format is not available" in lowered and request.media == "audio":
            return f"This reel has no sound, so there's no audio to save as an {request.output_name()}."
        if "empty media response" in lowered or "login" in lowered:
            return ("Instagram wouldn't share this post without a login (it may be private or "
                    "age-restricted).\n\nLog in to Instagram in your browser, then choose that browser "
                    "under \"Use login from\" and try again.")
        if "cookie" in lowered or "decrypt" in lowered:
            return (f"Couldn't read the login from {request.login_browser}. Close the browser completely "
                    "and try again, or use Firefox (Chrome and Edge often lock their cookies).\n\n"
                    f"Details: {message}")
        return super().friendly_error(message, request)


class TikTok(Site):
    """Public TikTok videos download without a login or watermark."""
    name = "TikTok"
    supports_playlists = False
    # Captions can be very long, so trim the title and add the video ID to keep names unique
    file_name = '%(uploader)s - %(title).60B [%(id)s]'

    def extra_options(self, request):
        return {
            # "download*" formats are watermarked. The "audio" format is the clip's sound/music track
            # rather than the video's own audio, so audio is pulled from the video and only falls back to it.
            # H.264 is preferred for MP4 because Windows can't play TikTok's H.265 files out of the box.
            'format': ('best[acodec!=none][vcodec!=none][format_id!*=download]/best[acodec!=none][vcodec!=none]/bestaudio'
                       if request.media == "audio" else
                       'best[vcodec^=h264][format_id!*=download]/best[vcodec!=none][format_id!*=download]/best[vcodec!=none]'),
        }

    def friendly_error(self, message, request):
        lowered = message.lower()
        if "ip address is blocked" in lowered:
            return "TikTok doesn't allow this video to be viewed from your country or network."
        if "private" in lowered or "login" in lowered:
            return "This video is private or needs a login, so it can't be downloaded."
        if "unable to find video in feed" in lowered or "not available" in lowered:
            return "This video is unavailable. It may have been deleted, or the link may be wrong."
        return super().friendly_error(message, request)


def build_options(site, request, progress_hooks=(), postprocessor_hooks=()):
    """The yt-dlp options for one download from site."""
    ydl_opts = {
        'socket_timeout': 30,
        'retries': 10,
        'fragment_retries': 10,
        'progress_hooks': list(progress_hooks),
        'postprocessor_hooks': list(postprocessor_hooks),
        'js_runtimes': JS_RUNTIMES,
        'quiet': True,
        'noprogress': True,
    }
    if paths.FFMPEG_DIR:  # Otherwise yt-dlp looks for FFmpeg on the PATH itself
        ydl_opts['ffmpeg_location'] = paths.FFMPEG_DIR
    if request.media == "audio":
        ydl_opts['format'] = 'bestaudio/best'
        ydl_opts['postprocessors'] = [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': request.audio_format.lower(),
            'preferredquality': request.audio_kbps,
        }]
    else:
        ydl_opts['format'] = 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]'
        ydl_opts['merge_output_format'] = 'mp4'
        ydl_opts['nocheckcertificate'] = True
        # Pick the highest resolution up to the chosen one, preferring H.264 because it plays
        # everywhere (YouTube otherwise picks AV1, which some players can't open)
        quality = request.video_quality
        ydl_opts['format_sort'] = ['res' if quality == "Best" else f'res:{quality[:-1]}', 'vcodec:h264']
        ydl_opts['postprocessors'] = []

    # Same postprocessor order as yt-dlp's --embed-subs, --embed-metadata and --embed-thumbnail
    if request.subtitles:
        ydl_opts.update({
            'writesubtitles': True,
            'writeautomaticsub': True,  # Fall back to YouTube's auto-generated captions
            # English and regional English (en-US, en-GB) only. yt-dlp matches these case-insensitively,
            # which would also pick up dozens of auto-translations like "en-de" and get rate-limited.
            'subtitleslangs': ['(?-i:en(-[A-Z]+)?)'],
            # A missing or rate-limited subtitle shouldn't fail the whole download
            'ignoreerrors': True,
        })
        if request.media == "audio":
            # Audio files can't hold subtitles, so save them as an .srt file next to it
            ydl_opts['postprocessors'].insert(0, {'key': 'FFmpegSubtitlesConvertor', 'format': 'srt',
                                                  'when': 'before_dl'})
        else:
            ydl_opts['postprocessors'].insert(0, {'key': 'FFmpegEmbedSubtitle', 'already_have_subtitle': False})
    if request.embed_thumbnail:
        ydl_opts['postprocessors'].append({'key': 'FFmpegMetadata', 'add_metadata': True, 'add_chapters': True})
        # WAV files can't hold cover art, but still get the title/artist tags
        if not (request.media == "audio" and request.audio_format == "WAV"):
            ydl_opts['writethumbnail'] = True
            ydl_opts['postprocessors'].append({'key': 'EmbedThumbnail', 'already_have_thumbnail': False})

    folder, name = request.folder, site.file_name
    if site.supports_playlists:
        # For links like watch?v=...&list=..., only download the playlist when asked to
        ydl_opts['noplaylist'] = not request.whole_playlist
        if request.whole_playlist:
            # Each playlist gets its own folder of numbered files, and an unavailable video
            # doesn't stop the rest from downloading
            folder = f'{request.folder}/%(playlist_title|)s'
            name = f'%(playlist_index&{{:03d}} - |)s{name}'
            ydl_opts['ignoreerrors'] = True
    if request.trim:
        ydl_opts['download_ranges'] = download_range_func(None, [request.trim])
        # Cut exactly at the chosen times instead of the nearest keyframe
        ydl_opts['force_keyframes_at_cuts'] = True
        # Keep trimmed clips apart from full downloads, which yt-dlp would otherwise skip as existing
        name += f' ({time_label(request.trim[0])}-{time_label(request.trim[1])})'
    ydl_opts['outtmpl'] = f'{folder}/{name}.%(ext)s'
    ydl_opts.update(site.extra_options(request))
    return ydl_opts


def download(url, ydl_opts):
    """Download url with options from build_options(). Blocks until done, so run it off the main thread."""
    result = DownloadResult()
    log = ErrorLog()
    ydl_opts = {**ydl_opts, 'logger': log, 'post_hooks': [result.saved_files.append]}
    try:
        with YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except Exception as e:
        result.error = str(e)
        return result
    if log.errors and not result.saved_files:
        # With ignoreerrors on, yt-dlp doesn't raise, so report the last error it logged
        result.error = log.errors[-1]
    elif any("unable to download video subtitles" in w.lower() for w in log.warnings):
        result.note = "subtitles couldn't be downloaded"
    return result
