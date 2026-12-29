"""Left sidebar palette of draggable task templates."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional

from .config import PALETTE_WIDTH
from .models import TaskTemplate
from .store import PlannerStore
from .theme import BLOCK_PALETTE, COLORS, FONTS


class PaletteView(tk.Frame):
    """Displays reusable task templates that can be dragged onto the timeline."""

    def __init__(
        self,
        master: tk.Misc,
        store: PlannerStore,
        on_drag_start: Callable[[TaskTemplate, int, int], None],
        on_drag_motion: Callable[[int, int], None],
        on_drag_end: Callable[[TaskTemplate, int, int], None],
        on_quick_add_block: Callable[[TaskTemplate], None],
    ) -> None:
        super().__init__(
            master,
            width=PALETTE_WIDTH,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        self.pack_propagate(False)
        self.store = store
        self.on_drag_start = on_drag_start
        self.on_drag_motion = on_drag_motion
        self.on_drag_end = on_drag_end
        self.on_quick_add_block = on_quick_add_block

        self._dragging_template: Optional[TaskTemplate] = None
        self._drag_moved = False
        self._press_x = 0
        self._press_y = 0

        header = tk.Frame(self, bg=COLORS["surface"], padx=14, pady=12)
        header.pack(fill=tk.X)
        tk.Label(
            header,
            text="Task Templates",
            font=FONTS["heading"],
            fg=COLORS["text"],
            bg=COLORS["surface"],
        ).pack(anchor="w")
        tk.Label(
            header,
            text="Drag onto timeline or double-click",
            font=FONTS["small"],
            fg=COLORS["text_muted"],
            bg=COLORS["surface"],
        ).pack(anchor="w", pady=(2, 0))

        self.list_frame = tk.Frame(self, bg=COLORS["surface"], padx=12)
        self.list_frame.pack(fill=tk.BOTH, expand=True)

        # Quick add template form at bottom
        form = tk.Frame(
            self,
            bg=COLORS["surface_alt"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        form.pack(fill=tk.X, side=tk.BOTTOM)

        tk.Label(
            form,
            text="Add Template",
            font=FONTS["body_bold"],
            fg=COLORS["text"],
            bg=COLORS["surface_alt"],
        ).pack(anchor="w", pady=(0, 6))

        self.title_var = tk.StringVar()
        self.title_entry = tk.Entry(
            form,
            textvariable=self.title_var,
            font=FONTS["body"],
            relief=tk.SOLID,
            bd=1,
        )
        self.title_entry.pack(fill=tk.X, pady=(0, 6))
        self.title_entry.bind("<Return>", lambda _e: self._add_template())

        row = tk.Frame(form, bg=COLORS["surface_alt"])
        row.pack(fill=tk.X)

        self.duration_var = tk.StringVar(value="60")
        tk.Label(row, text="Min:", font=FONTS["small"], bg=COLORS["surface_alt"], fg=COLORS["text_muted"]).pack(
            side=tk.LEFT
        )
        tk.Spinbox(
            row,
            from_=15,
            to=480,
            increment=15,
            textvariable=self.duration_var,
            width=5,
            font=FONTS["small"],
        ).pack(side=tk.LEFT, padx=(4, 8))

        self.color_var = tk.StringVar(value=BLOCK_PALETTE[0][1])
        color_menu = tk.OptionMenu(
            row,
            self.color_var,
            *[c for _, c in BLOCK_PALETTE],
        )
        color_menu.config(font=FONTS["small"], width=7, relief=tk.FLAT, bg=COLORS["surface"])
        color_menu.pack(side=tk.LEFT)

        tk.Button(
            form,
            text="+ Add to Palette",
            command=self._add_template,
            font=FONTS["small"],
            bg=COLORS["accent"],
            fg="#FFFFFF",
            activebackground=COLORS["accent_hover"],
            activeforeground="#FFFFFF",
            relief=tk.FLAT,
            pady=4,
            cursor="hand2",
        ).pack(fill=tk.X, pady=(8, 0))

        self.store.subscribe(self.refresh)
        self.refresh()

    def _add_template(self) -> None:
        title = self.title_var.get().strip()
        if not title:
            return
        try:
            dur = int(self.duration_var.get())
        except ValueError:
            dur = 60
        self.store.add_template(title=title, duration_minutes=dur, color=self.color_var.get())
        self.title_var.set("")

    def refresh(self) -> None:
        for child in self.list_frame.winfo_children():
            child.destroy()

        for tmpl in self.store.templates:
            card = tk.Frame(
                self.list_frame,
                bg=COLORS["surface_alt"],
                highlightbackground=COLORS["border"],
                highlightthickness=1,
                padx=10,
                pady=8,
                cursor="hand2",
            )
            card.pack(fill=tk.X, pady=(0, 8))

            stripe = tk.Frame(card, bg=tmpl.color, width=4)
            stripe.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))

            info = tk.Frame(card, bg=COLORS["surface_alt"])
            info.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

            title_lbl = tk.Label(
                info,
                text=tmpl.title,
                font=FONTS["body_bold"],
                fg=COLORS["text"],
                bg=COLORS["surface_alt"],
                anchor="w",
            )
            title_lbl.pack(fill=tk.X)

            dur_lbl = tk.Label(
                info,
                text=f"{tmpl.duration_minutes} min",
                font=FONTS["small"],
                fg=COLORS["text_muted"],
                bg=COLORS["surface_alt"],
                anchor="w",
            )
            dur_lbl.pack(fill=tk.X)

            for widget in (card, stripe, info, title_lbl, dur_lbl):
                widget.bind("<ButtonPress-1>", lambda e, t=tmpl: self._on_press(e, t))
                widget.bind("<B1-Motion>", self._on_motion)
                widget.bind("<ButtonRelease-1>", self._on_release)
                widget.bind("<Double-Button-1>", lambda _e, t=tmpl: self.on_quick_add_block(t))

    def _on_press(self, event: tk.Event, tmpl: TaskTemplate) -> None:
        self._dragging_template = tmpl
        self._drag_moved = False
        self._press_x = event.x_root
        self._press_y = event.y_root

    def _on_motion(self, event: tk.Event) -> None:
        if not self._dragging_template:
            return
        if not self._drag_moved:
            if abs(event.x_root - self._press_x) > 5 or abs(event.y_root - self._press_y) > 5:
                self._drag_moved = True
                self.on_drag_start(self._dragging_template, event.x_root, event.y_root)
        if self._drag_moved:
            self.on_drag_motion(event.x_root, event.y_root)

    def _on_release(self, event: tk.Event) -> None:
        if self._dragging_template and self._drag_moved:
            self.on_drag_end(self._dragging_template, event.x_root, event.y_root)
        self._dragging_template = None
        self._drag_moved = False
