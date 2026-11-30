"""Where the app finds FFmpeg and its own files, whether it runs from source or as a PyInstaller .exe."""
import os
import shutil
import sys

# A PyInstaller .exe unpacks its bundled files into sys._MEIPASS; from source they sit next to main.py
APP_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FFMPEG_MISSING = ("FFmpeg wasn't found. Put ffmpeg.exe and ffprobe.exe in C:\\ffmpeg\\bin or add their folder to "
                  "your PATH, then restart the app.")


def resource_path(relative):
    """Absolute path to one of the app's own files, like "images/app_logo.png", wherever the app was started."""
    return os.path.join(APP_DIR, relative)


def find_ffmpeg_dir():
    """The folder with ffmpeg.exe and ffprobe.exe: bundled with the app, in C:/ffmpeg/bin, or on the PATH."""
    candidates = [resource_path("ffmpeg"), resource_path(os.path.join("ffmpeg", "bin")), "C:/ffmpeg/bin"]
    on_path = shutil.which("ffmpeg")
    if on_path:
        candidates.append(os.path.dirname(on_path))
    for folder in candidates:
        if all(os.path.isfile(os.path.join(folder, tool)) for tool in ("ffmpeg.exe", "ffprobe.exe")):
            return folder
    return None


FFMPEG_DIR = find_ffmpeg_dir()
