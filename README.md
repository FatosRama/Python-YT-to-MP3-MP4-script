# Python YT to MP3/MP4 Script

This is a simple desktop app that helps you download YouTube, Instagram and TikTok content in the format you actually want, and convert audio and video files you already have.

Instead of dealing with command-line tools, you just open the app, pick YouTube, Instagram or TikTok in the sidebar, paste a link, choose `MP3` for audio or `MP4` for video, pick where to save it, and click download. Each tab is styled in its site's own colors: YouTube red, Instagram pink and TikTok black.

Use the **☾ Dark / ☀ Light** button in the title bar to switch every tab between light and dark mode. The app starts in your Windows app mode and remembers your choice after that.

The goal of this project is to keep things quick and beginner-friendly: a clean interface, minimal steps, and no extra technical setup during normal use.

## Supported sites

- **YouTube** – videos and whole playlists to audio or MP4. You can also type words instead of a link and press **Search**: the results (with thumbnails) appear on the right. Click a result to choose it, or double-click it to download it straight away. Use **⚙ Options** / **☰ Results** to switch between the options and the results.
- **Instagram** – public reels download without a login. For private or restricted posts, log in to Instagram in your browser and pick that browser under "Use login from" (Firefox works best).
- **TikTok** – public videos to audio or MP4, without the TikTok watermark.

## Options

The **Options** card on the right of every download tab lets you:

- **Pick an audio format** – MP3, M4A, WAV, FLAC or Opus.
- **Pick the quality** – 128 to 320 kbps for audio, and 360p up to 4K for video.
- **Trim** – save only part of a video or song by entering a start and/or end time (for example `1:20` to `2:05`).
- **Embed cover art & tags** – adds the thumbnail as cover art plus the title and artist.
- **English subtitles** – embedded in MP4s, or saved as an `.srt` file next to audio.
- **Download whole playlist** (YouTube) – saves every video in the playlist into its own folder as numbered files.

## Converting your own files

The **Files** tab converts audio and video that's already on your computer, without downloading anything. Choose one or more files, pick a format (MP3, M4A, WAV, FLAC, Opus, MP4, MKV, MOV or WebM), and click **Convert**. The new files are saved next to the originals by default, and existing files are never overwritten.

## Requirements

- Python with `yt-dlp` installed: `pip install -U "yt-dlp[default]"`
- Optional: [Pillow](https://pypi.org/project/pillow/) (`pip install pillow`) to show thumbnails in YouTube search results. Without it, the results are shown as text.
- [FFmpeg](https://ffmpeg.org/) in `C:/ffmpeg/bin`, used to convert audio, merge video and audio, trim, embed cover art and subtitles, and for the Files tab.
- [Node.js](https://nodejs.org/) or [Deno](https://deno.com/), which yt-dlp needs to download from YouTube.

If downloads start failing (for example with `HTTP Error 403`), update yt-dlp with the `pip` command above. These sites change often, and new yt-dlp releases fix that.
