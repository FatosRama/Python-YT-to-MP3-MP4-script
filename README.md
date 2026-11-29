# Python YT to MP3/MP4 Script

This is a simple desktop app that helps you download YouTube, Instagram and TikTok content in the format you actually want.

Instead of dealing with command-line tools, you just open the app, pick the YouTube, Instagram or TikTok tab, paste a link, choose `MP3` for audio or `MP4` for video, pick where to save it, and click download.

The goal of this project is to keep things quick and beginner-friendly: a clean interface, minimal steps, and no extra technical setup during normal use.

## Supported sites

- **YouTube** – videos to MP3 or MP4.
- **Instagram** – public reels download without a login. For private or restricted posts, log in to Instagram in your browser and pick that browser under "Use login from" (Firefox works best).
- **TikTok** – public videos to MP3 or MP4, without the TikTok watermark.

## Requirements

- Python with `yt-dlp` installed: `pip install -U "yt-dlp[default]"`
- [FFmpeg](https://ffmpeg.org/) in `C:/ffmpeg/bin`, used to convert audio to MP3 and to merge video and audio into MP4.
- [Node.js](https://nodejs.org/) or [Deno](https://deno.com/), which yt-dlp needs to download from YouTube.

If downloads start failing (for example with `HTTP Error 403`), update yt-dlp with the `pip` command above. These sites change often, and new yt-dlp releases fix that.
