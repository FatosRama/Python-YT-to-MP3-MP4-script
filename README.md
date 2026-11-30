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

- Python 3 with the packages in `requirements.txt`: `pip install -r requirements.txt`. That installs yt-dlp, and Pillow, which is optional and shows thumbnails in YouTube search results.
- [FFmpeg](https://ffmpeg.org/), used to convert audio, merge video and audio, trim, embed cover art and subtitles, and for the Files tab. The app looks for it next to the app first, then in `C:/ffmpeg/bin`, then on your PATH.
- [Node.js](https://nodejs.org/) or [Deno](https://deno.com/), which yt-dlp needs to download from YouTube.

Start the app with `python main.py`.

### Automatic updates

YouTube, Instagram and TikTok change often, and new yt-dlp releases keep up with them. So every time the app starts, a short loading screen checks for newer versions of its libraries (yt-dlp, yt-dlp-ejs and Pillow) and installs them before the app opens. It only updates these libraries, not anything else installed in your Python. If you're offline or the update fails, the app opens anyway with the versions you have.

The `.exe` has its libraries built in, so it can't update them: build it again to pick up newer versions.

## Project layout

```
main.py                     Starts the app
mediaconverter/
  theme.py                  Each tab's colors in light and dark mode
  settings.py               Remembers the light/dark choice
  formats.py                Format lists and time, size and text helpers
  paths.py                  Finds FFmpeg and the app's images
  services/                 The work behind the tabs, with no window code
    downloader.py           yt-dlp options and downloads, and each site's rules
    search.py               YouTube search and thumbnails
    converter.py            FFmpeg conversions for the Files tab
    updater.py              Finds and installs updates for the app's libraries
  ui/                       The window
    widgets.py              Shared buttons and sidebar items
    base_tab.py             What every tab has in common
    download_tabs.py        The YouTube, Instagram and TikTok tabs
    files_tab.py            The Files tab
    window.py               Title bar, sidebar and the light/dark switch
    splash.py               The loading screen that runs the update check
tests/                      Unit tests
```

## Running the tests

```
python -m unittest
```

The tests run offline in a few seconds and don't open the window. The conversion tests are skipped if FFmpeg isn't installed.

## Building the .exe

With [PyInstaller](https://pyinstaller.org/) installed (`pip install pyinstaller`), run this from the project folder:

```
pyinstaller --noconsole --onefile --name "Media Converter" --icon images/app_logo.ico --add-data "images;images" main.py
```

The app is written to `dist/Media Converter.exe`. To include FFmpeg so it works on computers without it, also add `--add-data "C:/ffmpeg/bin;ffmpeg"`.
