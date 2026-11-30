"""Starts the Media Converter app."""
import ctypes

from mediaconverter.ui.window import App


if __name__ == "__main__":
    # Give the app its own taskbar identity so it shows its icon instead of Python's
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("YTtoMP3.Converter")
    app = App()
    app.mainloop()
