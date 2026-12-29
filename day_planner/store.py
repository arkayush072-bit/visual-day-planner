"""Observable state store for Day Planner."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Callable, Optional

from .config import DEFAULT_DURATION_MINUTES, DEFAULT_STORAGE_PATH
from .layout import clamp_block_times, snap_minutes
from .models import TaskTemplate, TimeBlock
from .storage import load_state, save_state

Listener = Callable[[], None]


class PlannerStore:
    """Holds all planner state and notifies subscribers on changes."""

    def __init__(self, storage_path: Optional[Path] = None) -> None:
        self.storage_path: Path = storage_path or DEFAULT_STORAGE_PATH
        self.date_str: str = date.today().isoformat()
        self.blocks: list[TimeBlock] = []
        self.templates: list[TaskTemplate] = []
        self.selected_block_id: Optional[str] = None
        self.dirty: bool = False
        self._listeners: list[Listener] = []
        self.load()

    def subscribe(self, listener: Listener) -> None:
        if listener not in self._listeners:
            self._listeners.append(listener)

    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    def load(self) -> None:
        data = load_state(self.storage_path)
        self.date_str = data["date"]
        self.blocks = [TimeBlock.from_dict(b) for b in data["blocks"]]
        self.templates = [TaskTemplate.from_dict(t) for t in data["templates"]]
        self.selected_block_id = None
        self.dirty = False
        self._notify()

    def save(self) -> None:
        payload = {
            "date": self.date_str,
            "blocks": [b.to_dict() for b in self.blocks],
            "templates": [t.to_dict() for t in self.templates],
        }
        save_state(self.storage_path, payload)
        self.dirty = False
        self._notify()

    def get_block(self, block_id: Optional[str]) -> Optional[TimeBlock]:
        if not block_id:
            return None
        for b in self.blocks:
            if b.id == block_id:
                return b
        return None

    def select_block(self, block_id: Optional[str]) -> None:
        if self.selected_block_id != block_id:
            self.selected_block_id = block_id
            self._notify()

    def add_block(
        self,
        title: str,
        start_minutes: int,
        duration_minutes: int = DEFAULT_DURATION_MINUTES,
        color: str = "#3B82F6",
        notes: str = "",
    ) -> TimeBlock:
        start, duration = clamp_block_times(snap_minutes(start_minutes), snap_minutes(duration_minutes))
        block = TimeBlock(
            title=title.strip() or "Untitled Task",
            start_minutes=start,
            duration_minutes=duration,
            color=color,
            notes=notes,
        )
        self.blocks.append(block)
        self.selected_block_id = block.id
        self.dirty = True
        self._notify()
        return block

    def update_block(
        self,
        block_id: str,
        *,
        title: Optional[str] = None,
        start_minutes: Optional[int] = None,
        duration_minutes: Optional[int] = None,
        color: Optional[str] = None,
        completed: Optional[bool] = None,
        notes: Optional[str] = None,
    ) -> Optional[TimeBlock]:
        block = self.get_block(block_id)
        if not block:
            return None
        if title is not None:
            block.title = title.strip() or "Untitled Task"
        new_start = block.start_minutes if start_minutes is None else snap_minutes(start_minutes)
        new_dur = block.duration_minutes if duration_minutes is None else snap_minutes(duration_minutes)
        block.start_minutes, block.duration_minutes = clamp_block_times(new_start, new_dur)
        if color is not None:
            block.color = color
        if completed is not None:
            block.completed = completed
        if notes is not None:
            block.notes = notes
        self.dirty = True
        self._notify()
        return block

    def move_block(self, block_id: str, new_start_minutes: int) -> Optional[TimeBlock]:
        return self.update_block(block_id, start_minutes=new_start_minutes)

    def resize_block(self, block_id: str, new_duration_minutes: int) -> Optional[TimeBlock]:
        return self.update_block(block_id, duration_minutes=new_duration_minutes)

    def toggle_complete(self, block_id: str) -> Optional[TimeBlock]:
        block = self.get_block(block_id)
        if not block:
            return None
        return self.update_block(block_id, completed=not block.completed)

    def delete_block(self, block_id: str) -> bool:
        for idx, b in enumerate(self.blocks):
            if b.id == block_id:
                del self.blocks[idx]
                if self.selected_block_id == block_id:
                    self.selected_block_id = None
                self.dirty = True
                self._notify()
                return True
        return False

    def clear_day(self) -> None:
        if not self.blocks:
            return
        self.blocks.clear()
        self.selected_block_id = None
        self.dirty = True
        self._notify()

    def add_template(
        self,
        title: str,
        duration_minutes: int = DEFAULT_DURATION_MINUTES,
        color: str = "#3B82F6",
        category: str = "Focus",
    ) -> TaskTemplate:
        tmpl = TaskTemplate(
            title=title.strip() or "New Template",
            duration_minutes=max(15, snap_minutes(duration_minutes)),
            color=color,
            category=category,
        )
        self.templates.append(tmpl)
        self.dirty = True
        self._notify()
        return tmpl

    def delete_template(self, template_id: str) -> bool:
        for idx, t in enumerate(self.templates):
            if t.id == template_id:
                del self.templates[idx]
                self.dirty = True
                self._notify()
                return True
        return False
