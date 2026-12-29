"""Top toolbar widget for Day Planner."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from .store import PlannerStore
from .theme import COLORS, FONTS


class Toolbar(tk.Frame):
    """Top action bar with title, date, and quick actions."""

    def __init__(
        self,
        master: tk.Misc,
        store: PlannerStore,
        on_new_block: Callable[[], None],
        on_save: Callable[[], None],
        on_clear_day: Callable[[], None],
    ) -> None:
        super().__init__(
            master,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=16,
            pady=10,
        )
        self.store = store

        left = tk.Frame(self, bg=COLORS["surface"])
        left.pack(side=tk.LEFT, fill=tk.Y)

        tk.Label(
            left,
            text="Day Planner",
            font=FONTS["title"],
            fg=COLORS["text"],
            bg=COLORS["surface"],
        ).pack(side=tk.LEFT)

        self.date_label = tk.Label(
            left,
            text=f"  •  {self.store.date_str}",
            font=FONTS["body"],
            fg=COLORS["text_muted"],
            bg=COLORS["surface"],
        )
        self.date_label.pack(side=tk.LEFT, padx=(4, 0))

        right = tk.Frame(self, bg=COLORS["surface"])
        right.pack(side=tk.RIGHT)

        self.status_label = tk.Label(
            right,
            text="Saved",
            font=FONTS["small"],
            fg=COLORS["text_muted"],
            bg=COLORS["surface"],
        )
        self.status_label.pack(side=tk.LEFT, padx=(0, 12))

        tk.Button(
            right,
            text="+ New Block",
            command=on_new_block,
            font=FONTS["body_bold"],
            bg=COLORS["accent"],
            fg="#FFFFFF",
            activebackground=COLORS["accent_hover"],
            activeforeground="#FFFFFF",
            relief=tk.FLAT,
            padx=12,
            pady=5,
            cursor="hand2",
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            right,
            text="Save",
            command=on_save,
            font=FONTS["body"],
            bg=COLORS["surface_alt"],
            fg=COLORS["text"],
            activebackground=COLORS["border"],
            relief=tk.FLAT,
            padx=10,
            pady=5,
            cursor="hand2",
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            right,
            text="Clear Day",
            command=on_clear_day,
            font=FONTS["body"],
            bg=COLORS["danger_light"],
            fg=COLORS["danger"],
            activebackground="#FECACA",
            relief=tk.FLAT,
            padx=10,
            pady=5,
            cursor="hand2",
        ).pack(side=tk.LEFT)

        self.store.subscribe(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        self.date_label.config(text=f"  •  {self.store.date_str}")
        if self.store.dirty:
            self.status_label.config(text="Unsaved changes", fg="#D97706")
        else:
            self.status_label.config(text="Saved", fg=COLORS["text_muted"])
