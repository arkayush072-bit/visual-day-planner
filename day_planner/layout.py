"""Pure geometry and layout helpers for the timeline canvas."""

from __future__ import annotations

from typing import Dict, Iterable, Tuple

from .config import (
    CANVAS_TOP_PADDING,
    DEFAULT_END_HOUR,
    DEFAULT_START_HOUR,
    HOUR_HEIGHT,
    MIN_DURATION_MINUTES,
    SNAP_MINUTES,
)
from .models import TimeBlock


def snap_minutes(minutes: int, step: int = SNAP_MINUTES) -> int:
    """Snap a minute value to the nearest `step` increment."""
    return round(minutes / step) * step


def minutes_to_y(
    minutes: int,
    start_hour: int = DEFAULT_START_HOUR,
    hour_height: int = HOUR_HEIGHT,
    top_padding: int = CANVAS_TOP_PADDING,
) -> float:
    """Convert minutes since midnight to a canvas Y coordinate."""
    return top_padding + ((minutes - start_hour * 60) / 60.0) * hour_height


def y_to_minutes(
    y: float,
    start_hour: int = DEFAULT_START_HOUR,
    hour_height: int = HOUR_HEIGHT,
    top_padding: int = CANVAS_TOP_PADDING,
) -> int:
    """Convert a canvas Y coordinate to minutes since midnight (unsnapped)."""
    rel_hours = (y - top_padding) / float(hour_height)
    return int(round(start_hour * 60 + rel_hours * 60))


def clamp_block_times(
    start_minutes: int,
    duration_minutes: int,
    start_hour: int = DEFAULT_START_HOUR,
    end_hour: int = DEFAULT_END_HOUR,
) -> Tuple[int, int]:
    """Clamp start_minutes and duration_minutes within the visible day bounds."""
    min_start = start_hour * 60
    max_end = end_hour * 60
    duration = max(MIN_DURATION_MINUTES, min(duration_minutes, max_end - min_start))
    start = max(min_start, min(start_minutes, max_end - duration))
    return start, duration


def compute_overlap_columns(blocks: Iterable[TimeBlock]) -> Dict[str, Tuple[int, int]]:
    """Assign (col_index, total_cols) for each block so overlapping blocks sit side-by-side."""
    ordered = sorted(blocks, key=lambda b: (b.start_minutes, -b.duration_minutes, b.id))
    if not ordered:
        return {}

    # Group into connected components of overlapping intervals
    clusters: list[list[TimeBlock]] = []
    current_cluster: list[TimeBlock] = []
    cluster_end = -1

    for block in ordered:
        if not current_cluster or block.start_minutes < cluster_end:
            current_cluster.append(block)
            cluster_end = max(cluster_end, block.end_minutes)
        else:
            clusters.append(current_cluster)
            current_cluster = [block]
            cluster_end = block.end_minutes
    if current_cluster:
        clusters.append(current_cluster)

    result: Dict[str, Tuple[int, int]] = {}
    for cluster in clusters:
        col_ends: list[int] = []
        block_cols: list[Tuple[TimeBlock, int]] = []
        for block in cluster:
            placed = False
            for idx, end_min in enumerate(col_ends):
                if block.start_minutes >= end_min:
                    col_ends[idx] = block.end_minutes
                    block_cols.append((block, idx))
                    placed = True
                    break
            if not placed:
                col_ends.append(block.end_minutes)
                block_cols.append((block, len(col_ends) - 1))

        total_cols = max(1, len(col_ends))
        for block, col_idx in block_cols:
            result[block.id] = (col_idx, total_cols)

    return result
