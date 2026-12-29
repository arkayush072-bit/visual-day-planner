"""Main application window and CLI entry point for Day Planner."""

from __future__ import annotations

import argparse
import tkinter as tk
from pathlib import Path
from tkinter import messagebox
from typing import Optional, Sequence

from .canvas_view import TimelineCanvasView
from .config import (
    APP_TITLE,
    DEFAULT_STORAGE_PATH,
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from .models import TaskTemplate
from .palette_view import PaletteView
from .store import PlannerStore
from .theme import COLORS
from .toolbar import Toolbar


class DayPlannerApp(tk.Tk):
    """Top-level Tkinter application window for Day Planner."""

    def __init__(self, storage_path: Optional[Path] = None) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        self.configure(bg=COLORS["bg"])

        self.store = PlannerStore(storage_path=storage_path or DEFAULT_STORAGE_PATH)

        self.toolbar = Toolbar(
            self,
            store=self.store,
            on_new_block=self._on_new_block,
            on_save=self._on_save,
            on_clear_day=self._on_clear_day,
        )
        self.toolbar.pack(side=tk.TOP, fill=tk.X)

        body = tk.Frame(self, bg=COLORS["bg"])
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.palette = PaletteView(
            body,
            store=self.store,
            on_drag_start=self._on_palette_drag_start,
            on_drag_motion=self._on_palette_drag_motion,
            on_drag_end=self._on_palette_drag_end,
            on_quick_add_block=self._on_quick_add_block,
        )
        self.palette.pack(side=tk.LEFT, fill=tk.Y)

        self.timeline = TimelineCanvasView(body, store=self.store)
        self.timeline.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._dragging_template: Optional[TaskTemplate] = None

        self.bind_all("<Control-s>", lambda _e: self._on_save())
        self.bind_all("<Delete>", self._on_delete_selected)
        self.bind_all("<BackSpace>", self._on_delete_selected)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_new_block(self) -> None:
        self.timeline.open_create_dialog()

    def _on_save(self) -> None:
        self.store.save()

    def _on_clear_day(self) -> None:
        if not self.store.blocks:
            return
        if messagebox.askyesno("Clear Day", "Remove all scheduled blocks for today?"):
            self.store.clear_day()

    def _on_delete_selected(self, event: tk.Event) -> None:
        if isinstance(event.widget, (tk.Entry, tk.Spinbox)):
            return
        if self.store.selected_block_id:
            self.store.delete_block(self.store.selected_block_id)

    def _on_quick_add_block(self, template: TaskTemplate) -> None:
        self.store.add_block(
            title=template.title,
            start_minutes=9 * 60,
            duration_minutes=template.duration_minutes,
            color=template.color,
        )

    def _on_palette_drag_start(self, template: TaskTemplate, x_root: int, y_root: int) -> None:
        self._dragging_template = template
        self.timeline.show_drop_preview(template, x_root, y_root)

    def _on_palette_drag_motion(self, x_root: int, y_root: int) -> None:
        if self._dragging_template:
            self.timeline.show_drop_preview(self._dragging_template, x_root, y_root)

    def _on_palette_drag_end(self, template: TaskTemplate, x_root: int, y_root: int) -> None:
        self.timeline.drop_template_at(template, x_root, y_root)
        self._dragging_template = None

    def _on_close(self) -> None:
        self.store.save()
        self.destroy()


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Day Planner — lightweight tkinter day planner")
    parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_STORAGE_PATH,
        help=f"Path to JSON storage file (default: {DEFAULT_STORAGE_PATH})",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    app = DayPlannerApp(storage_path=args.file)
    app.mainloop()
    return 0
