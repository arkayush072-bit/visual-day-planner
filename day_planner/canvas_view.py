"""Timeline canvas view with drag-and-drop and resize support."""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from tkinter import simpledialog
from typing import Callable, Optional

from .config import (
    CANVAS_BOTTOM_PADDING,
    CANVAS_RIGHT_PADDING,
    CANVAS_TOP_PADDING,
    DEFAULT_END_HOUR,
    DEFAULT_START_HOUR,
    HOUR_HEIGHT,
    MIN_DURATION_MINUTES,
    RESIZE_HANDLE_HEIGHT,
    TIME_GUTTER_WIDTH,
)
from .layout import (
    clamp_block_times,
    compute_overlap_columns,
    minutes_to_y,
    snap_minutes,
    y_to_minutes,
)
from .models import TaskTemplate, TimeBlock, format_minutes
from .store import PlannerStore
from .theme import BLOCK_PALETTE, COLORS, FONTS


class BlockEditDialog(simpledialog.Dialog):
    """Modal dialog for creating or editing a TimeBlock."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        initial_title: str = "",
        initial_start: int = 9 * 60,
        initial_duration: int = 60,
        initial_color: str = "#3B82F6",
        initial_completed: bool = False,
        is_edit: bool = False,
    ) -> None:
        self.initial_title = initial_title
        self.initial_start = initial_start
        self.initial_duration = initial_duration
        self.initial_color = initial_color
        self.initial_completed = initial_completed
        self.is_edit = is_edit
        self.result_data: Optional[dict] = None
        self.delete_requested = False
        super().__init__(parent, title=title)

    def body(self, master: tk.Frame) -> tk.Widget:
        tk.Label(master, text="Title:", font=FONTS["body"]).grid(row=0, column=0, sticky="w", pady=4)
        self.title_var = tk.StringVar(value=self.initial_title)
        self.title_entry = tk.Entry(master, textvariable=self.title_var, width=32, font=FONTS["body"])
        self.title_entry.grid(row=0, column=1, columnspan=2, sticky="ew", pady=4, padx=(8, 0))

        tk.Label(master, text="Start (HH:MM):", font=FONTS["body"]).grid(row=1, column=0, sticky="w", pady=4)
        self.start_var = tk.StringVar(value=format_minutes(self.initial_start))
        tk.Entry(master, textvariable=self.start_var, width=10, font=FONTS["body"]).grid(
            row=1, column=1, sticky="w", pady=4, padx=(8, 0)
        )

        tk.Label(master, text="Duration (min):", font=FONTS["body"]).grid(row=2, column=0, sticky="w", pady=4)
        self.dur_var = tk.StringVar(value=str(self.initial_duration))
        tk.Spinbox(master, from_=15, to=480, increment=15, textvariable=self.dur_var, width=8, font=FONTS["body"]).grid(
            row=2, column=1, sticky="w", pady=4, padx=(8, 0)
        )

        tk.Label(master, text="Color:", font=FONTS["body"]).grid(row=3, column=0, sticky="w", pady=4)
        self.color_var = tk.StringVar(value=self.initial_color)
        tk.OptionMenu(master, self.color_var, *[c for _, c in BLOCK_PALETTE]).grid(
            row=3, column=1, sticky="w", pady=4, padx=(8, 0)
        )

        self.completed_var = tk.BooleanVar(value=self.initial_completed)
        if self.is_edit:
            tk.Checkbutton(master, text="Completed", variable=self.completed_var, font=FONTS["body"]).grid(
                row=4, column=1, sticky="w", pady=4, padx=(8, 0)
            )

        return self.title_entry

    def buttonbox(self) -> None:
        box = tk.Frame(self)
        tk.Button(box, text="Save", width=10, command=self.ok, default=tk.ACTIVE).pack(side=tk.LEFT, padx=5, pady=5)
        if self.is_edit:
            tk.Button(box, text="Delete", width=10, fg=COLORS["danger"], command=self._on_delete).pack(
                side=tk.LEFT, padx=5, pady=5
            )
        tk.Button(box, text="Cancel", width=10, command=self.cancel).pack(side=tk.LEFT, padx=5, pady=5)
        self.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)
        box.pack()

    def _on_delete(self) -> None:
        self.delete_requested = True
        self.ok()

    def apply(self) -> None:
        if self.delete_requested:
            self.result_data = {"delete": True}
            return
        start_mins = self.initial_start
        raw_start = self.start_var.get().strip()
        if ":" in raw_start:
            parts = raw_start.split(":", 1)
            try:
                start_mins = int(parts[0]) * 60 + int(parts[1])
            except ValueError:
                pass
        try:
            dur = int(self.dur_var.get())
        except ValueError:
            dur = self.initial_duration
        self.result_data = {
            "title": self.title_var.get().strip() or "Untitled Task",
            "start_minutes": start_mins,
            "duration_minutes": dur,
            "color": self.color_var.get(),
            "completed": self.completed_var.get(),
        }


class TimelineCanvasView(tk.Frame):
    """Scrollable tk.Canvas displaying the day timeline and interactive time blocks."""

    def __init__(self, master: tk.Misc, store: PlannerStore) -> None:
        super().__init__(master, bg=COLORS["bg"])
        self.store = store

        self.canvas = tk.Canvas(
            self,
            bg=COLORS["surface"],
            highlightthickness=0,
        )
        self.v_scroll = tk.Scrollbar(self, orient=tk.VERTICAL, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.v_scroll.set)

        self.v_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        total_hours = DEFAULT_END_HOUR - DEFAULT_START_HOUR
        self.total_height = CANVAS_TOP_PADDING + total_hours * HOUR_HEIGHT + CANVAS_BOTTOM_PADDING

        # Drag state
        self._drag_mode: Optional[str] = None  # "move" | "resize"
        self._drag_block_id: Optional[str] = None
        self._drag_start_y: float = 0.0
        self._orig_start_minutes: int = 0
        self._orig_duration_minutes: int = 0
        self._drop_preview_id: Optional[int] = None

        self.canvas.bind("<Configure>", lambda _e: self.redraw())
        self.canvas.bind("<ButtonPress-1>", self._on_mouse_down)
        self.canvas.bind("<B1-Motion>", self._on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_mouse_up)
        self.canvas.bind("<Double-Button-1>", self._on_double_click)
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)

        self.store.subscribe(self.redraw)
        self.redraw()

    def _on_mousewheel(self, event: tk.Event) -> None:
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _canvas_width(self) -> int:
        w = self.canvas.winfo_width()
        return max(w, 400)

    def redraw(self) -> None:
        self.canvas.delete("all")
        width = self._canvas_width()
        self.canvas.configure(scrollregion=(0, 0, width, self.total_height))

        self._draw_grid(width)
        self._draw_now_line(width)
        self._draw_blocks(width)

    def _draw_grid(self, width: int) -> None:
        for hour in range(DEFAULT_START_HOUR, DEFAULT_END_HOUR + 1):
            y = minutes_to_y(hour * 60)
            self.canvas.create_line(
                TIME_GUTTER_WIDTH,
                y,
                width - CANVAS_RIGHT_PADDING,
                y,
                fill=COLORS["grid_hour"],
                width=1,
            )
            self.canvas.create_text(
                TIME_GUTTER_WIDTH - 10,
                y,
                text=f"{hour:02d}:00",
                anchor="e",
                font=FONTS["time"],
                fill=COLORS["text_muted"],
            )
            if hour < DEFAULT_END_HOUR:
                half_y = minutes_to_y(hour * 60 + 30)
                self.canvas.create_line(
                    TIME_GUTTER_WIDTH,
                    half_y,
                    width - CANVAS_RIGHT_PADDING,
                    half_y,
                    fill=COLORS["grid_half"],
                    dash=(3, 3),
                )

    def _draw_now_line(self, width: int) -> None:
        now = datetime.now()
        now_mins = now.hour * 60 + now.minute
        if DEFAULT_START_HOUR * 60 <= now_mins <= DEFAULT_END_HOUR * 60:
            y = minutes_to_y(now_mins)
            self.canvas.create_oval(
                TIME_GUTTER_WIDTH - 4,
                y - 4,
                TIME_GUTTER_WIDTH + 4,
                y + 4,
                fill=COLORS["now_line"],
                outline="",
            )
            self.canvas.create_line(
                TIME_GUTTER_WIDTH,
                y,
                width - CANVAS_RIGHT_PADDING,
                y,
                fill=COLORS["now_line"],
                width=2,
            )

    def _draw_blocks(self, width: int) -> None:
        usable_w = max(100, width - TIME_GUTTER_WIDTH - CANVAS_RIGHT_PADDING)
        layout_map = compute_overlap_columns(self.store.blocks)

        for block in self.store.blocks:
            col_idx, total_cols = layout_map.get(block.id, (0, 1))
            col_w = usable_w / total_cols
            x1 = TIME_GUTTER_WIDTH + col_idx * col_w + 2
            x2 = TIME_GUTTER_WIDTH + (col_idx + 1) * col_w - 2
            y1 = minutes_to_y(block.start_minutes)
            y2 = minutes_to_y(block.end_minutes)

            is_selected = block.id == self.store.selected_block_id
            outline_color = COLORS["selection"] if is_selected else COLORS["surface"]
            outline_width = 2 if is_selected else 1

            tag = f"block:{block.id}"
            self.canvas.create_rectangle(
                x1,
                y1,
                x2,
                y2,
                fill=block.color,
                outline=outline_color,
                width=outline_width,
                tags=(tag, "block"),
            )

            prefix = "✓ " if block.completed else ""
            title_text = f"{prefix}{block.title}"
            self.canvas.create_text(
                x1 + 8,
                y1 + 6,
                text=title_text,
                anchor="nw",
                font=FONTS["body_bold"],
                fill="#FFFFFF",
                width=max(20, int(x2 - x1 - 16)),
                tags=(tag, "block"),
            )

            if y2 - y1 >= 34:
                self.canvas.create_text(
                    x1 + 8,
                    y1 + 24,
                    text=block.time_range_str,
                    anchor="nw",
                    font=FONTS["small"],
                    fill="#F8FAFC",
                    tags=(tag, "block"),
                )

            # Bottom resize handle
            self.canvas.create_rectangle(
                x1 + 4,
                y2 - RESIZE_HANDLE_HEIGHT,
                x2 - 4,
                y2 - 2,
                fill="",
                outline="",
                tags=(tag, f"resize:{block.id}", "resize"),
            )

    def _find_block_at(self, canvas_x: float, canvas_y: float) -> tuple[Optional[str], bool]:
        items = self.canvas.find_overlapping(canvas_x - 2, canvas_y - 2, canvas_x + 2, canvas_y + 2)
        for item in reversed(items):
            tags = self.canvas.gettags(item)
            is_resize = any(t.startswith("resize:") for t in tags)
            for t in tags:
                if t.startswith("block:"):
                    return t.split(":", 1)[1], is_resize
        return None, False

    def _on_mouse_down(self, event: tk.Event) -> None:
        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        block_id, is_resize = self._find_block_at(cx, cy)
        self.store.select_block(block_id)
        if not block_id:
            self._drag_mode = None
            self._drag_block_id = None
            return

        block = self.store.get_block(block_id)
        if not block:
            return

        self._drag_block_id = block_id
        self._drag_start_y = cy
        self._orig_start_minutes = block.start_minutes
        self._orig_duration_minutes = block.duration_minutes
        self._drag_mode = "resize" if is_resize else "move"

    def _on_mouse_drag(self, event: tk.Event) -> None:
        if not self._drag_mode or not self._drag_block_id:
            return
        cy = self.canvas.canvasy(event.y)
        delta_y = cy - self._drag_start_y
        delta_mins = snap_minutes(int(round((delta_y / HOUR_HEIGHT) * 60)))

        if self._drag_mode == "move":
            new_start = self._orig_start_minutes + delta_mins
            self.store.move_block(self._drag_block_id, new_start)
        elif self._drag_mode == "resize":
            new_dur = max(MIN_DURATION_MINUTES, self._orig_duration_minutes + delta_mins)
            self.store.resize_block(self._drag_block_id, new_dur)

    def _on_mouse_up(self, _event: tk.Event) -> None:
        self._drag_mode = None
        self._drag_block_id = None

    def _on_double_click(self, event: tk.Event) -> None:
        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        block_id, _ = self._find_block_at(cx, cy)
        if block_id:
            block = self.store.get_block(block_id)
            if block:
                self.open_edit_dialog(block)
        else:
            start_mins = snap_minutes(y_to_minutes(cy))
            start_mins, _ = clamp_block_times(start_mins, 60)
            self.open_create_dialog(default_start=start_mins)

    def open_create_dialog(self, default_start: int = 9 * 60) -> None:
        dlg = BlockEditDialog(
            self,
            title="New Time Block",
            initial_start=default_start,
            is_edit=False,
        )
        if dlg.result_data:
            self.store.add_block(
                title=dlg.result_data["title"],
                start_minutes=dlg.result_data["start_minutes"],
                duration_minutes=dlg.result_data["duration_minutes"],
                color=dlg.result_data["color"],
            )

    def open_edit_dialog(self, block: TimeBlock) -> None:
        dlg = BlockEditDialog(
            self,
            title="Edit Time Block",
            initial_title=block.title,
            initial_start=block.start_minutes,
            initial_duration=block.duration_minutes,
            initial_color=block.color,
            initial_completed=block.completed,
            is_edit=True,
        )
        if not dlg.result_data:
            return
        if dlg.result_data.get("delete"):
            self.store.delete_block(block.id)
        else:
            self.store.update_block(
                block.id,
                title=dlg.result_data["title"],
                start_minutes=dlg.result_data["start_minutes"],
                duration_minutes=dlg.result_data["duration_minutes"],
                color=dlg.result_data["color"],
                completed=dlg.result_data["completed"],
            )

    def _root_to_canvas_coords(self, x_root: int, y_root: int) -> tuple[float, float]:
        rx = x_root - self.canvas.winfo_rootx()
        ry = y_root - self.canvas.winfo_rooty()
        return self.canvas.canvasx(rx), self.canvas.canvasy(ry)

    def is_point_inside(self, x_root: int, y_root: int) -> bool:
        rx = x_root - self.canvas.winfo_rootx()
        ry = y_root - self.canvas.winfo_rooty()
        return 0 <= rx <= self.canvas.winfo_width() and 0 <= ry <= self.canvas.winfo_height()

    def show_drop_preview(self, template: TaskTemplate, x_root: int, y_root: int) -> None:
        self.hide_drop_preview()
        if not self.is_point_inside(x_root, y_root):
            return
        _, cy = self._root_to_canvas_coords(x_root, y_root)
        start_mins, dur = clamp_block_times(snap_minutes(y_to_minutes(cy)), template.duration_minutes)
        y1 = minutes_to_y(start_mins)
        y2 = minutes_to_y(start_mins + dur)
        width = self._canvas_width()
        self._drop_preview_id = self.canvas.create_rectangle(
            TIME_GUTTER_WIDTH + 2,
            y1,
            width - CANVAS_RIGHT_PADDING - 2,
            y2,
            fill="",
            outline=COLORS["accent"],
            width=2,
            dash=(4, 4),
        )

    def hide_drop_preview(self) -> None:
        if self._drop_preview_id is not None:
            self.canvas.delete(self._drop_preview_id)
            self._drop_preview_id = None

    def drop_template_at(self, template: TaskTemplate, x_root: int, y_root: int) -> bool:
        self.hide_drop_preview()
        if not self.is_point_inside(x_root, y_root):
            return False
        _, cy = self._root_to_canvas_coords(x_root, y_root)
        start_mins = snap_minutes(y_to_minutes(cy))
        self.store.add_block(
            title=template.title,
            start_minutes=start_mins,
            duration_minutes=template.duration_minutes,
            color=template.color,
        )
        return True
