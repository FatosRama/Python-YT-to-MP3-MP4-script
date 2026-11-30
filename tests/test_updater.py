import os
import subprocess
import sys
import unittest
from unittest import mock

from mediaconverter.services import updater


def fake_versions(installed, latest):
    """Patch the installed and newest versions of each library, so no network or pip is needed."""
    return (mock.patch.object(updater, "installed_version", lambda name: installed.get(name)),
            mock.patch.object(updater, "latest_version", lambda name: latest[name]))


class FindUpdatesTest(unittest.TestCase):
    latest = {"yt-dlp": "2026.12.1", "yt-dlp-ejs": "0.8.0", "pillow": "13.0.0"}

    def find(self, installed):
        patch_installed, patch_latest = fake_versions(installed, self.latest)
        with patch_installed, patch_latest:
            return {update.name: (update.installed, update.latest) for update in updater.find_updates()}

    def test_older_libraries_are_updated(self):
        found = self.find({"yt-dlp": "2026.11.23", "yt-dlp-ejs": "0.8.0", "pillow": "12.0.0"})
        self.assertEqual(found, {"yt-dlp": ("2026.11.23", "2026.12.1"), "pillow": ("12.0.0", "13.0.0")})

    def test_nothing_to_do_when_up_to_date(self):
        self.assertEqual(self.find({"yt-dlp": "2026.12.1", "yt-dlp-ejs": "0.8.0", "pillow": "13.0.0"}), {})

    def test_versions_are_compared_as_numbers_not_text(self):
        # As text, "2026.9.1" would sort after "2026.12.1"
        found = self.find({"yt-dlp": "2026.9.1", "yt-dlp-ejs": "0.8.0", "pillow": "13.0.0"})
        self.assertIn("yt-dlp", found)

    def test_missing_required_libraries_are_installed_but_optional_ones_are_not(self):
        found = self.find({})
        self.assertIn("yt-dlp", found)
        self.assertIn("yt-dlp-ejs", found)
        self.assertNotIn("pillow", found)

    def test_being_offline_is_reported(self):
        def offline(name):
            raise OSError("no internet")
        with mock.patch.object(updater, "latest_version", offline), self.assertRaises(OSError):
            updater.find_updates()


class InstallUpdatesTest(unittest.TestCase):
    updates = [updater.Update("yt-dlp[default]", "yt-dlp", "2026.11.23", "2026.12.1")]

    def run_pip(self, **result):
        with mock.patch.object(subprocess, "run", **result) as run:
            error = updater.install_updates(self.updates)
        return error, run

    def test_upgrades_with_this_python(self):
        error, run = self.run_pip(return_value=subprocess.CompletedProcess([], 0, "", ""))
        self.assertEqual(error, "")
        command = run.call_args.args[0]
        self.assertEqual(command[:5], [sys.executable, "-m", "pip", "install", "--upgrade"])
        self.assertIn("yt-dlp[default]", command)

    def test_reports_pips_last_error_line(self):
        error, _ = self.run_pip(return_value=subprocess.CompletedProcess(
            [], 1, "", "Collecting x\nERROR: Access is denied\n"))
        self.assertEqual(error, "ERROR: Access is denied")

    def test_gives_up_when_pip_hangs(self):
        error, _ = self.run_pip(side_effect=subprocess.TimeoutExpired("pip", 300))
        self.assertEqual(error, "pip took too long")


class HelpersTest(unittest.TestCase):
    def test_package_name(self):
        self.assertEqual(updater.package_name("yt-dlp[default]"), "yt-dlp")
        self.assertEqual(updater.package_name("pillow>=12.0"), "pillow")

    def test_the_exe_doesnt_try_to_update(self):
        with mock.patch.object(sys, "frozen", True, create=True):
            self.assertFalse(updater.can_update())

    def test_the_same_libraries_as_requirements_txt(self):
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "requirements.txt")
        with open(path, encoding="utf-8") as f:
            listed = {updater.package_name(line.strip()) for line in f if line.strip() and not line.startswith("#")}
        checked = {updater.package_name(requirement) for requirement, _ in updater.PACKAGES}
        # yt-dlp-ejs comes with yt-dlp[default], but is checked on its own so YouTube keeps working
        self.assertEqual(checked - {"yt-dlp-ejs"}, listed)


if __name__ == "__main__":
    unittest.main()
