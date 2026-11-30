"""Downloading from YouTube, Instagram and TikTok with yt-dlp."""


class ErrorLog:
    """yt-dlp logger that keeps error messages, so failures inside a playlist can still be reported."""

    def __init__(self):
        self.errors = []
        self.warnings = []

    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        self.warnings.append(msg)

    def error(self, msg):
        self.errors.append(msg)
