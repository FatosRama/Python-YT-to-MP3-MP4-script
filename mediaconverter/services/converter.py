"""Converting local files with FFmpeg. Nothing here touches the window."""
import json
import os
import subprocess

from mediaconverter.formats import LOSSLESS_FORMATS, VIDEO_CONTAINERS
from mediaconverter import paths


def ffmpeg_tool(name):
    """Full path to ffmpeg.exe or ffprobe.exe. Raises ValueError with instructions if FFmpeg is missing."""
    if not paths.FFMPEG_DIR:
        raise ValueError(paths.FFMPEG_MISSING)
    return f"{paths.FFMPEG_DIR}/{name}.exe"


def probe_media(path):
    """Duration and which kinds of tracks a local file has, using ffprobe."""
    result = subprocess.run(
        [ffmpeg_tool("ffprobe"), "-v", "error", "-show_entries",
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


class FileConverter:
    """Converts one file at a time with FFmpeg, and can be stopped part-way."""

    def __init__(self):
        self.process = None
        self.target = None

    def convert(self, path, folder_path, output_format, args, on_progress=None):
        """Convert path into folder_path and return the new file's path. Blocks until done, so run it off
        the main thread. on_progress(fraction) is called as FFmpeg works. Raises ValueError if it can't."""
        info = probe_media(path)
        if output_format in VIDEO_CONTAINERS and not info["has_video"]:
            raise ValueError("has no video, so choose an audio format for it")
        if output_format not in VIDEO_CONTAINERS and not info["has_audio"]:
            raise ValueError("has no audio to convert")

        # Never overwrite anything, including the original when converting to the same format
        base = os.path.splitext(os.path.basename(path))[0]
        self.target = unique_path(folder_path, base, output_format.lower())
        self.process = subprocess.Popen(
            [ffmpeg_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-n",
             "-i", path, *args, "-progress", "pipe:1", "-nostats", self.target],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW)

        with self.process:  # Waits for FFmpeg and closes its output pipes afterwards
            # FFmpeg reports how far it got as "out_time_us=<microseconds>" lines
            for line in self.process.stdout:
                key, _, value = line.strip().partition("=")
                if key == "out_time_us" and value.isdigit() and info["duration"] and on_progress:
                    on_progress(min(int(value) / 1_000_000 / info["duration"], 1))
            errors = self.process.stderr.read().strip()
        if self.process.returncode != 0:
            if os.path.exists(self.target):
                os.remove(self.target)
            raise ValueError(errors.splitlines()[-1] if errors else "FFmpeg couldn't convert it")
        return self.target

    def stop(self):
        """Stop a running conversion and remove its half-written file."""
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.wait()
            if self.target and os.path.exists(self.target):
                os.remove(self.target)
