"""Converting local files with FFmpeg."""
import json
import os
import subprocess

from mediaconverter.formats import LOSSLESS_FORMATS
from mediaconverter.paths import FFMPEG_DIR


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
