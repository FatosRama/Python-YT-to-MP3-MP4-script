"""Remembering the user's choices between runs."""
import json
import os
import winreg


SETTINGS_PATH = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "YTtoMP3", "settings.json")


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
