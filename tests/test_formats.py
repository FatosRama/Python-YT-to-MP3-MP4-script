import math
import unittest

from mediaconverter.formats import format_duration, format_views, is_link, parse_time, shorten, time_label


class ParseTimeTest(unittest.TestCase):
    def test_accepts_seconds_minutes_and_hours(self):
        self.assertEqual(parse_time("80"), 80)
        self.assertEqual(parse_time("1:20"), 80)
        self.assertEqual(parse_time("1:02:03"), 3723)
        self.assertEqual(parse_time("1:20.5"), 80.5)

    def test_empty_means_no_time(self):
        self.assertIsNone(parse_time(""))
        self.assertIsNone(parse_time("   "))

    def test_rejects_invalid_times(self):
        for text in ("abc", "1:75", "1:2:3:4", "-5", "1,5"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_time(text)


class TimeLabelTest(unittest.TestCase):
    def test_labels_are_safe_in_file_names(self):
        self.assertEqual(time_label(80), "1m20s")
        self.assertEqual(time_label(5), "0m05s")
        self.assertEqual(time_label(3723), "1h02m03s")
        self.assertEqual(time_label(math.inf), "end")


class IsLinkTest(unittest.TestCase):
    def test_links(self):
        for text in ("https://youtu.be/x", "http://example.com", "HTTPS://YOUTUBE.COM/watch?v=1",
                     "www.youtube.com/watch?v=1", "youtube.com/shorts/abc", "youtu.be/abc"):
            with self.subTest(text=text):
                self.assertTrue(is_link(text))

    def test_search_words(self):
        for text in ("lofi beats", "how to make https work", "me at the zoo"):
            with self.subTest(text=text):
                self.assertFalse(is_link(text))


class DisplayHelpersTest(unittest.TestCase):
    def test_format_duration(self):
        self.assertEqual(format_duration(None), "")
        self.assertEqual(format_duration(59), "0:59")
        self.assertEqual(format_duration(225), "3:45")
        self.assertEqual(format_duration(22258), "6:10:58")

    def test_format_views(self):
        self.assertEqual(format_views(None), "")
        self.assertEqual(format_views(532), "532 views")
        self.assertEqual(format_views(1500), "1.5K views")
        self.assertEqual(format_views(59_036_773), "59M views")
        self.assertEqual(format_views(2_100_000_000), "2.1B views")

    def test_shorten(self):
        self.assertEqual(shorten("short", 10), "short")
        self.assertEqual(shorten("a" * 20, 10), "a" * 9 + "…")


if __name__ == "__main__":
    unittest.main()
