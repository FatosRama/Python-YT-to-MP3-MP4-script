import dataclasses
import os
import re
import tempfile
import unittest
from unittest import mock

from mediaconverter import settings
from mediaconverter.theme import THEMES, Theme, is_light


class ThemeTest(unittest.TestCase):
    def test_every_tab_has_a_light_and_a_dark_theme(self):
        for name, modes in THEMES.items():
            with self.subTest(tab=name):
                self.assertEqual(set(modes), {"light", "dark"})
                self.assertTrue(is_light(modes["light"].bg))
                self.assertFalse(is_light(modes["dark"].bg))

    def test_every_color_is_a_hex_color(self):
        for name, modes in THEMES.items():
            for mode, theme in modes.items():
                for field in dataclasses.fields(Theme):
                    with self.subTest(tab=name, mode=mode, color=field.name):
                        self.assertRegex(getattr(theme, field.name), re.compile(r"^#[0-9A-Fa-f]{6}$"))


class SettingsTest(unittest.TestCase):
    def test_settings_are_saved_and_loaded(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "YTtoMP3", "settings.json")
            with mock.patch.object(settings, "SETTINGS_PATH", path):
                self.assertEqual(settings.load_settings(), {})  # Nothing saved yet
                settings.save_settings({"mode": "dark"})
                self.assertEqual(settings.load_settings(), {"mode": "dark"})

    def test_a_broken_settings_file_is_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "settings.json")
            with open(path, "w") as f:
                f.write("{not json")
            with mock.patch.object(settings, "SETTINGS_PATH", path):
                self.assertEqual(settings.load_settings(), {})


if __name__ == "__main__":
    unittest.main()
