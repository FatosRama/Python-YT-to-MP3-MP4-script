import unittest

from yt_dlp import YoutubeDL

from mediaconverter.services.downloader import DownloadRequest, Instagram, TikTok, YouTube, build_options


def file_name(site, request, **info):
    """The file name yt-dlp would save a video with these details as."""
    info = {"title": "Song", "id": "abc123", "uploader": "someone", "ext": "mp3", **info}
    return YoutubeDL({"outtmpl": build_options(site, request)["outtmpl"]}).prepare_filename(info)


def postprocessors(options):
    return [processor["key"] for processor in options["postprocessors"]]


class FormatTest(unittest.TestCase):
    def test_audio_is_extracted_in_the_chosen_format_and_bitrate(self):
        options = build_options(YouTube(), DownloadRequest("D:/out", audio_format="FLAC", audio_kbps="320"))
        self.assertEqual(options["format"], "bestaudio/best")
        self.assertEqual(options["postprocessors"][0],
                         {"key": "FFmpegExtractAudio", "preferredcodec": "flac", "preferredquality": "320"})

    def test_video_prefers_h264_up_to_the_chosen_resolution(self):
        options = build_options(YouTube(), DownloadRequest("D:/out", media="video", video_quality="720p"))
        self.assertEqual(options["merge_output_format"], "mp4")
        self.assertEqual(options["format_sort"], ["res:720", "vcodec:h264"])
        best = build_options(YouTube(), DownloadRequest("D:/out", media="video"))
        self.assertEqual(best["format_sort"], ["res", "vcodec:h264"])

    def test_tiktok_avoids_watermarked_formats(self):
        for media in ("audio", "video"):
            with self.subTest(media=media):
                options = build_options(TikTok(), DownloadRequest("D:/out", media=media))
                self.assertIn("[format_id!*=download]", options["format"])

    def test_instagram_audio_requires_sound(self):
        options = build_options(Instagram(), DownloadRequest("D:/out"))
        self.assertEqual(options["format"], "bestaudio/best[acodec!=none]")


class FileNameTest(unittest.TestCase):
    def test_each_site_names_files_its_own_way(self):
        request = DownloadRequest("D:/out")
        self.assertTrue(file_name(YouTube(), request).endswith("Song.mp3"))
        self.assertTrue(file_name(Instagram(), request).endswith("Song [abc123].mp3"))
        self.assertTrue(file_name(TikTok(), request).endswith("someone - Song [abc123].mp3"))

    def test_playlists_get_their_own_folder_of_numbered_files(self):
        name = file_name(YouTube(), DownloadRequest("D:/out", whole_playlist=True),
                         playlist_title="My List", playlist_index=7, n_entries=12)
        self.assertTrue(name.replace("\\", "/").endswith("My List/007 - Song.mp3"), name)

    def test_trimmed_clips_are_named_apart_from_full_downloads(self):
        name = file_name(YouTube(), DownloadRequest("D:/out", trim=(80, 125)))
        self.assertTrue(name.endswith("Song (1m20s-2m05s).mp3"), name)


class OptionsTest(unittest.TestCase):
    def test_single_videos_by_default_and_playlists_when_asked(self):
        self.assertTrue(build_options(YouTube(), DownloadRequest("D:/out"))["noplaylist"])
        playlist = build_options(YouTube(), DownloadRequest("D:/out", whole_playlist=True))
        self.assertFalse(playlist["noplaylist"])
        self.assertTrue(playlist["ignoreerrors"])  # One unavailable video shouldn't stop the rest
        self.assertNotIn("noplaylist", build_options(TikTok(), DownloadRequest("D:/out")))

    def test_trim_cuts_exactly_at_the_chosen_times(self):
        options = build_options(YouTube(), DownloadRequest("D:/out", trim=(10, 20)))
        self.assertTrue(options["force_keyframes_at_cuts"])
        ranges = list(options["download_ranges"]({}, None))
        self.assertEqual([(r["start_time"], r["end_time"]) for r in ranges], [(10, 20)])

    def test_subtitles_are_english_only_and_never_fail_the_download(self):
        options = build_options(YouTube(), DownloadRequest("D:/out", subtitles=True))
        self.assertEqual(options["subtitleslangs"], ["(?-i:en(-[A-Z]+)?)"])
        self.assertTrue(options["ignoreerrors"])
        self.assertEqual(postprocessors(options)[0], "FFmpegSubtitlesConvertor")  # Saved as .srt for audio
        video = build_options(YouTube(), DownloadRequest("D:/out", media="video", subtitles=True))
        self.assertEqual(postprocessors(video)[0], "FFmpegEmbedSubtitle")

    def test_cover_art_is_embedded_except_in_wav(self):
        mp3 = build_options(YouTube(), DownloadRequest("D:/out", embed_thumbnail=True))
        self.assertEqual(postprocessors(mp3), ["FFmpegExtractAudio", "FFmpegMetadata", "EmbedThumbnail"])
        wav = build_options(YouTube(), DownloadRequest("D:/out", audio_format="WAV", embed_thumbnail=True))
        self.assertEqual(postprocessors(wav), ["FFmpegExtractAudio", "FFmpegMetadata"])
        self.assertNotIn("writethumbnail", wav)

    def test_instagram_login_is_only_used_when_chosen(self):
        self.assertNotIn("cookiesfrombrowser", build_options(Instagram(), DownloadRequest("D:/out")))
        options = build_options(Instagram(), DownloadRequest("D:/out", login_browser="Firefox"))
        self.assertEqual(options["cookiesfrombrowser"], ("firefox",))


class FriendlyErrorTest(unittest.TestCase):
    def test_site_specific_messages(self):
        request = DownloadRequest("D:/out")
        self.assertIn("no sound", Instagram().friendly_error("Requested format is not available", request))
        self.assertIn("login", Instagram().friendly_error("Instagram sent an empty media response", request))
        self.assertIn("country", TikTok().friendly_error("Your IP address is blocked", request))

    def test_missing_ffmpeg_is_explained_on_every_site(self):
        for site in (YouTube(), Instagram(), TikTok()):
            with self.subTest(site=site.name):
                message = site.friendly_error("ERROR: ffprobe and ffmpeg not found", DownloadRequest("D:/out"))
                self.assertIn("FFmpeg wasn't found", message)

    def test_other_errors_pass_through(self):
        self.assertEqual(YouTube().friendly_error("Video unavailable", DownloadRequest("D:/out")),
                         "Video unavailable")


if __name__ == "__main__":
    unittest.main()
