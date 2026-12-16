"""Color palettes and shared UI constants."""

import sys

APP_NAME = "Kenan's AutoClicker"
UI_FONT = {"win32": "Segoe UI", "darwin": "Helvetica Neue"}.get(sys.platform, "Noto Sans")
TOUCHPAD_SPEED = 6            # pixels per unit of precision-trackpad delta

THEMES = {
    "dark": {
        "bg": "#101116", "surface": "#1a1c24", "surface2": "#282b36", "raised": "#343848",
        "border": "#30323f", "text": "#f4f5fb", "muted": "#b2b6c9", "faint": "#969db4",
        "accent": "#859aff", "accent_soft": "#2d365a",
        "selected": "#c1cdff", "outline": "#5668ae", "primary": "#5366de",
        "success": "#5dd8b2", "danger": "#cf4054", "field": "#13151c",
        "track": "#454958",
        "warn_bg": "#382a20", "warn_fg": "#ffbf80", "warn_border": "#654731",
        "violet": "#c4a3ff", "violet_soft": "#382e4e",
        "teal": "#68dec9", "teal_soft": "#1c3c3d",
        "coral": "#ff9e95", "coral_soft": "#432c36",
    },
    "light": {
        "bg": "#f3f5fa", "surface": "#ffffff", "surface2": "#edf0f7", "raised": "#dfe4f1",
        "border": "#dce0ec", "text": "#1c2236", "muted": "#4f5772", "faint": "#616a83",
        "accent": "#405ac9", "accent_soft": "#e5eaff",
        "selected": "#314bb4", "outline": "#91a3ed", "primary": "#455bd5",
        "success": "#007c60", "danger": "#c6394d", "field": "#f7f8fc",
        "track": "#a1a8bc",
        "warn_bg": "#fff5e6", "warn_fg": "#924508", "warn_border": "#f5d9ac",
        "violet": "#8341cd", "violet_soft": "#f0e8ff",
        "teal": "#007b70", "teal_soft": "#dff6f1",
        "coral": "#bf414a", "coral_soft": "#ffe8e6",
    },
}
