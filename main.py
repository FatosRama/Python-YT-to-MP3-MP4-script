"""Starts the Media Converter app."""
import ctypes

from mediaconverter.ui.splash import run_splash


if __name__ == "__main__":
    # Give the app its own taskbar identity so it shows its icon instead of Python's
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("YTtoMP3.Converter")
    # The loading screen updates yt-dlp and Pillow, so the main window (which loads them) is imported after it
    run_splash()
    from mediaconverter.ui.window import App
    app = App()
    app.mainloop()
