"""JSON persistence for Day Planner."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from .models import TaskTemplate, TimeBlock


def default_templates() -> list[TaskTemplate]:
    """Return a starter set of task templates."""
    return [
        TaskTemplate(title="Deep Work", duration_minutes=90, color="#06B6D4", category="Deep Work"),
        TaskTemplate(title="Team Standup", duration_minutes=30, color="#8B5CF6", category="Meeting"),
        TaskTemplate(title="Focus Sprint", duration_minutes=60, color="#3B82F6", category="Focus"),
        TaskTemplate(title="Email & Admin", duration_minutes=30, color="#F59E0B", category="Admin"),
        TaskTemplate(title="Lunch / Break", duration_minutes=45, color="#10B981", category="Break"),
        TaskTemplate(title="Exercise", duration_minutes=60, color="#EC4899", category="Health"),
    ]


def load_state(path: Path) -> dict[str, Any]:
    """Load planner state from a JSON file, returning defaults if missing or invalid."""
    if not path.exists():
        return {
            "date": date.today().isoformat(),
            "blocks": [],
            "templates": [t.to_dict() for t in default_templates()],
        }

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("Root JSON value must be an object")
    except (OSError, ValueError, json.JSONDecodeError):
        return {
            "date": date.today().isoformat(),
            "blocks": [],
            "templates": [t.to_dict() for t in default_templates()],
        }

    blocks_raw = raw.get("blocks", [])
    templates_raw = raw.get("templates")
    if templates_raw is None:
        templates_raw = [t.to_dict() for t in default_templates()]

    return {
        "date": str(raw.get("date") or date.today().isoformat()),
        "blocks": [TimeBlock.from_dict(b).to_dict() for b in blocks_raw if isinstance(b, dict)],
        "templates": [TaskTemplate.from_dict(t).to_dict() for t in templates_raw if isinstance(t, dict)],
    }


def save_state(path: Path, state: dict[str, Any]) -> None:
    """Persist planner state to JSON atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp_path.replace(path)
