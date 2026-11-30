"""Keeping the app's Python libraries up to date. Nothing here touches the window, and nothing here may
import yt-dlp or Pillow: they have to be updated before the app loads them."""
import importlib.metadata
import importlib.util
import json
import re
import subprocess
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

# The libraries in requirements.txt, as (what to pass to pip, whether the app needs it). yt-dlp-ejs is the
# part of yt-dlp[default] that unlocks YouTube's formats, which pip wouldn't otherwise upgrade with yt-dlp.
# Only these are updated, not every package in Python, so other projects using this Python aren't affected.
PACKAGES = [("yt-dlp[default]", True), ("yt-dlp-ejs", True), ("pillow", False)]


@dataclass
class Update:
    requirement: str  # What to pass to pip, like "yt-dlp[default]"
    name: str
    installed: str    # None if it isn't installed
    latest: str


def package_name(requirement):
    """ "yt-dlp[default]>=1.0" -> "yt-dlp" """
    return re.split(r"[\[<>=!~ ;]", requirement, maxsplit=1)[0]


def installed_version(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def latest_version(name, timeout=5):
    """The newest release on PyPI. Raises OSError when offline."""
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/json", timeout=timeout) as response:
        return json.load(response)["info"]["version"]


def version_key(version):
    """Comparable form of a version: "2026.11.23" -> (2026, 11, 23)."""
    return tuple(int(number) for number in re.findall(r"\d+", version))


def can_update():
    """Updating only works when running from source with pip. A PyInstaller .exe has its libraries built in."""
    return not getattr(sys, "frozen", False) and importlib.util.find_spec("pip") is not None


def find_updates():
    """The libraries that are missing or older than their newest release. Raises OSError when offline."""
    def check(package):
        requirement, required = package
        name = package_name(requirement)
        installed = installed_version(name)
        if installed is None and not required:
            return None  # Optional and not installed, so leave it that way
        latest = latest_version(name)
        if installed is None or version_key(latest) > version_key(installed):
            return Update(requirement, name, installed, latest)
        return None

    with ThreadPoolExecutor(len(PACKAGES)) as pool:  # Ask PyPI about all of them at once
        return [update for update in pool.map(check, PACKAGES) if update]


def install_updates(updates):
    """Upgrade the given libraries with pip. Returns "" if it worked, or a short reason if it didn't."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--upgrade", "--disable-pip-version-check", "--quiet",
             *(update.requirement for update in updates)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
            creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired:
        return "pip took too long"
    except OSError as e:
        return str(e)
    if result.returncode == 0:
        return ""
    lines = [line for line in result.stderr.strip().splitlines() if line.strip()]
    return lines[-1] if lines else "pip couldn't install the updates"
