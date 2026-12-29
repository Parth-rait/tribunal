"""Decide whether two saved runs may be compared (CMP-1, CMP-2, CMP-3)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

COMPARISON_SENTENCE = (
    "One pair of hearings shows two answers. It does not prove that the "
    "models caused the difference, because one model can also answer "
    "differently twice."
)

SNAPSHOT_PARTS: tuple[tuple[str, str], ...] = (
    ("sheet", "the charge sheet"),
    ("approved_events", "the approved events"),
    ("profiles", "the profiles"),
    ("prompts", "the prompts"),
    ("call_settings", "the call settings"),
)


def snapshot_differences(
    first: Mapping[str, Any], second: Mapping[str, Any]
) -> tuple[str, ...]:
    """Name every saved part that is not the same.

    Only the five parts in CMP-2 are looked at. The result is empty exactly
    when the two saved runs may be compared (CMP-2).
    """
    if not isinstance(first, Mapping) or not isinstance(second, Mapping):
        raise TypeError("snapshots must be mappings")
    differences: list[str] = []
    for key, label in SNAPSHOT_PARTS:
        if first.get(key) != second.get(key):
            differences.append(label)
    return tuple(differences)


def join_words(parts: tuple[str, ...]) -> str:
    """Join plain words with commas and 'and'."""
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return f"{parts[0]} and {parts[1]}"
    return ", ".join(parts[:-1]) + f", and {parts[-1]}"
