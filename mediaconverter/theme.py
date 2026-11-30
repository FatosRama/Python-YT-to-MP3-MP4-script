"""Colors for each tab in light and dark mode, plus small color helpers."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    """Colors for one tab. The title bar and sidebar switch to the active tab's theme."""
    bg: str              # page background
    surface: str         # inputs, cards and secondary buttons
    surface_hover: str   # hovered surfaces, input borders and dividers
    surface_raised: str  # hovered controls inside cards
    text: str
    muted: str           # labels, hints and inactive items
    accent: str          # main button, selected options and the title
    accent_hover: str
    accent_fg: str       # text on the accent color
    highlight: str       # progress bar, focused inputs and the tab's sidebar icon
    button_fg: str       # text on secondary buttons (Paste, Browse, ...)
    success: str
    warning: str
    error: str


# Each site's tab uses that site's own colors, in a light and a dark version based on the site's own modes
THEMES = {
    "YouTube": {
        "light": Theme(  # White page, YouTube red, near-black text
            bg="#FFFFFF", surface="#F2F2F2", surface_hover="#E5E5E5", surface_raised="#D9D9D9",
            text="#0F0F0F", muted="#606060", accent="#FF0000", accent_hover="#CC0000", accent_fg="#FFFFFF",
            highlight="#FF0000", button_fg="#0F0F0F", success="#188038", warning="#B06000", error="#C5221F"),
        "dark": Theme(  # YouTube's dark mode: near-black page and grey surfaces
            bg="#0F0F0F", surface="#272727", surface_hover="#3F3F3F", surface_raised="#4D4D4D",
            text="#F1F1F1", muted="#AAAAAA", accent="#FF0000", accent_hover="#CC0000", accent_fg="#FFFFFF",
            highlight="#FF0000", button_fg="#F1F1F1", success="#81C995", warning="#FDD663", error="#F28B82"),
    },
    "Instagram": {
        "light": Theme(  # White page, Instagram pink, with the logo gradient under the title
            bg="#FFFFFF", surface="#EFEFEF", surface_hover="#DBDBDB", surface_raised="#C7C7C7",
            text="#262626", muted="#737373", accent="#E1306C", accent_hover="#C13584", accent_fg="#FFFFFF",
            highlight="#E1306C", button_fg="#C13584", success="#2E7D32", warning="#B26A00", error="#ED4956"),
        "dark": Theme(  # Instagram's dark mode: black page with dark grey surfaces
            bg="#000000", surface="#262626", surface_hover="#363636", surface_raised="#474747",
            text="#F5F5F5", muted="#A8A8A8", accent="#E1306C", accent_hover="#F0568A", accent_fg="#FFFFFF",
            highlight="#E1306C", button_fg="#F0568A", success="#58C322", warning="#F5B342", error="#ED4956"),
    },
    "TikTok": {
        "light": Theme(  # TikTok's white web layout, with its red buttons and cyan highlights
            bg="#FFFFFF", surface="#F1F1F2", surface_hover="#E3E3E4", surface_raised="#D0D1D3",
            text="#161823", muted="#75767C", accent="#FE2C55", accent_hover="#E5244B", accent_fg="#FFFFFF",
            highlight="#20D5EC", button_fg="#161823", success="#1E8E3E", warning="#B06000", error="#D7263D"),
        "dark": Theme(  # Black page, TikTok red buttons and cyan highlights
            bg="#000000", surface="#161823", surface_hover="#25262F", surface_raised="#33343D",
            text="#FFFFFF", muted="#8A8B91", accent="#FE2C55", accent_hover="#FF4D70", accent_fg="#FFFFFF",
            highlight="#25F4EE", button_fg="#25F4EE", success="#4ADE80", warning="#FACC15", error="#FF5C77"),
    },
    "Files": {
        "light": Theme(  # The app's own teal on a pale background
            bg="#F4FAFB", surface="#E3F1F4", surface_hover="#CDE5EA", surface_raised="#B5D8DF",
            text="#0B1F24", muted="#4E6E75", accent="#1F8FA3", accent_hover="#187888", accent_fg="#FFFFFF",
            highlight="#1F8FA3", button_fg="#187888", success="#1E7E45", warning="#9A6A00", error="#C0392B"),
        "dark": Theme(  # The app's own dark teal
            bg="#0B1F24", surface="#0D2A30", surface_hover="#12404A", surface_raised="#185463",
            text="#E6F4F7", muted="#7FA7AF", accent="#2EA9BF", accent_hover="#3CC3DA", accent_fg="#0B1F24",
            highlight="#2EA9BF", button_fg="#2EA9BF", success="#5BD08A", warning="#E8B94A", error="#E5736B"),
    },
}


INSTAGRAM_GRADIENT = ["#FEDA75", "#FA7E1E", "#D62976", "#962FBF", "#4F5BD5"]


TIKTOK_CYAN = "#25F4EE"


FONT = "Segoe UI"


def hex_to_rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def is_light(color):
    red, green, blue = hex_to_rgb(color)
    return (0.299 * red + 0.587 * green + 0.114 * blue) / 255 > 0.6


def draw_gradient(canvas, width, height, stops):
    """Fill a canvas with a left-to-right gradient through the given colors."""
    for x in range(width):
        position = x / max(width - 1, 1) * (len(stops) - 1)
        index = min(int(position), len(stops) - 2)
        start, end = hex_to_rgb(stops[index]), hex_to_rgb(stops[index + 1])
        mix = position - index
        color = "#%02x%02x%02x" % tuple(round(a + (b - a) * mix) for a, b in zip(start, end))
        canvas.create_line(x, 0, x, height, fill=color)
