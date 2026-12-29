"""Data models for Day Planner."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any


def _new_id() -> str:
    return uuid.uuid4().hex[:10]


def format_minutes(total_minutes: int) -> str:
    """Format minutes since midnight as HH:MM (24h)."""
    hours = (total_minutes // 60) % 24
    mins = total_minutes % 60
    return f"{hours:02d}:{mins:02d}"


@dataclass
class TaskTemplate:
    """A reusable task template shown in the left palette."""

    title: str
    duration_minutes: int = 60
    color: str = "#3B82F6"
    category: str = "Focus"
    id: str = field(default_factory=_new_id)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "duration_minutes": self.duration_minutes,
            "color": self.color,
            "category": self.category,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TaskTemplate:
        return cls(
            id=str(data.get("id") or _new_id()),
            title=str(data.get("title", "Untitled Task")),
            duration_minutes=int(data.get("duration_minutes", 60)),
            color=str(data.get("color", "#3B82F6")),
            category=str(data.get("category", "Focus")),
        )


@dataclass
class TimeBlock:
    """A scheduled block on the day timeline."""

    title: str
    start_minutes: int
    duration_minutes: int = 60
    color: str = "#3B82F6"
    completed: bool = False
    notes: str = ""
    id: str = field(default_factory=_new_id)

    @property
    def end_minutes(self) -> int:
        return self.start_minutes + self.duration_minutes

    @property
    def time_range_str(self) -> str:
        return f"{format_minutes(self.start_minutes)} - {format_minutes(self.end_minutes)}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "start_minutes": self.start_minutes,
            "duration_minutes": self.duration_minutes,
            "color": self.color,
            "completed": self.completed,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TimeBlock:
        return cls(
            id=str(data.get("id") or _new_id()),
            title=str(data.get("title", "Untitled")),
            start_minutes=int(data.get("start_minutes", 9 * 60)),
            duration_minutes=int(data.get("duration_minutes", 60)),
            color=str(data.get("color", "#3B82F6")),
            completed=bool(data.get("completed", False)),
            notes=str(data.get("notes", "")),
        )
