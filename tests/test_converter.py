import os
import subprocess
import tempfile
import unittest

from mediaconverter import paths
from mediaconverter.services.converter import FileConverter, ffmpeg_args, probe_media, unique_path


class FfmpegArgsTest(unittest.TestCase):
    def test_audio_formats(self):
        self.assertEqual(ffmpeg_args("MP3", "192", None), ["-vn", "-sn", "-dn", "-c:a", "libmp3lame", "-b:a", "192k"])
        # Lossless formats have no bitrate
        self.assertNotIn("-b:a", ffmpeg_args("FLAC", "192", None))
        self.assertNotIn("-b:a", ffmpeg_args("WAV", "192", None))

    def test_video_formats_use_widely_playable_codecs(self):
        mp4 = ffmpeg_args("MP4", "192", None)
        self.assertIn("libx264", mp4)
        self.assertIn("+faststart", mp4)
        webm = ffmpeg_args("WebM", "128", None)
        self.assertIn("libvpx-vp9", webm)
        self.assertIn("libopus", webm)

    def test_size_limit_caps_the_shorter_side_without_upscaling(self):
        scale = ffmpeg_args("MP4", "192", 720)[1]
        self.assertIn("min(iw,720)", scale)
        self.assertIn("min(ih,720)", scale)
        self.assertEqual(ffmpeg_args("MP4", "192", None)[1], "scale=trunc(iw/2)*2:trunc(ih/2)*2")


class UniquePathTest(unittest.TestCase):
    def test_never_overwrites_existing_files(self):
        with tempfile.TemporaryDirectory() as folder:
            first = unique_path(folder, "clip", "mp4")
            self.assertEqual(first, os.path.join(folder, "clip.mp4"))
            open(first, "w").close()
            second = unique_path(folder, "clip", "mp4")
            self.assertEqual(second, os.path.join(folder, "clip (1).mp4"))
            open(second, "w").close()
            self.assertEqual(unique_path(folder, "clip", "mp4"), os.path.join(folder, "clip (2).mp4"))


@unittest.skipUnless(paths.FFMPEG_DIR, "FFmpeg isn't installed")
class FileConverterTest(unittest.TestCase):
    """Runs FFmpeg for real on a tiny generated file."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def make_file(self, name, *source_args):
        path = os.path.join(self.folder.name, name)
        subprocess.run([f"{paths.FFMPEG_DIR}/ffmpeg.exe", "-v", "error", "-y", *source_args, "-t", "1", path],
                       check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return path

    def test_converts_and_reports_progress(self):
        source = self.make_file("tone.wav", "-f", "lavfi", "-i", "sine=frequency=440")
        progress = []
        target = FileConverter().convert(source, self.folder.name, "MP3", ffmpeg_args("MP3", "128", None),
                                         progress.append)
        self.assertEqual(os.path.basename(target), "tone.mp3")
        self.assertTrue(probe_media(target)["has_audio"])
        self.assertTrue(progress and progress[-1] <= 1)

    def test_refuses_video_formats_for_audio_only_files(self):
        source = self.make_file("tone.wav", "-f", "lavfi", "-i", "sine=frequency=440")
        with self.assertRaisesRegex(ValueError, "has no video"):
            FileConverter().convert(source, self.folder.name, "MP4", ffmpeg_args("MP4", "128", None))

    def test_refuses_files_ffmpeg_cant_read(self):
        source = os.path.join(self.folder.name, "notes.txt")
        with open(source, "w") as f:
            f.write("not a video")
        with self.assertRaisesRegex(ValueError, "isn't an audio or video file"):
            FileConverter().convert(source, self.folder.name, "MP3", ffmpeg_args("MP3", "128", None))


if __name__ == "__main__":
    unittest.main()
