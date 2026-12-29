"""Configuration constants for Day Planner."""

from pathlib import Path

APP_TITLE = "Day Planner"
DEFAULT_STORAGE_PATH = Path.home() / ".day_planner.json"

# Timeline range (in hours, 24h clock)
DEFAULT_START_HOUR = 6
DEFAULT_END_HOUR = 22

# Grid & snapping
SNAP_MINUTES = 15
DEFAULT_DURATION_MINUTES = 60
MIN_DURATION_MINUTES = 15
HOUR_HEIGHT = 64  # pixels per hour

# Window & layout dimensions
WINDOW_WIDTH = 1100
WINDOW_HEIGHT = 760
MIN_WINDOW_WIDTH = 760
MIN_WINDOW_HEIGHT = 520
PALETTE_WIDTH = 240
TIME_GUTTER_WIDTH = 68
CANVAS_RIGHT_PADDING = 16
CANVAS_TOP_PADDING = 16
CANVAS_BOTTOM_PADDING = 24
RESIZE_HANDLE_HEIGHT = 8
