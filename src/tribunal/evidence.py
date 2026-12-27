"""Number all evidence and load the approved events from the series."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

EVENT_ID_PATTERN = re.compile(r"^S[1-9]\d*$")
EVENT_FIELDS = frozenset(
    {"id", "episode", "source", "text", "jon_knew", "approved"}
)


class EvidenceError(ValueError):
    """The evidence file or numbering is broken."""


@dataclass(frozen=True)
class Event:
    id: str
    episode: str
    source: str
    text: str
    jon_knew: str
    approved: bool


@dataclass(frozen=True)
class EvidenceItem:
    number: str
    text: str
    kind: Literal["fact", "event"]


def number_agreed_facts(facts: Sequence[str]) -> tuple[EvidenceItem, ...]:
    """Number the agreed facts F1, F2 and so on, in the order of the sheet."""
    items: list[EvidenceItem] = []
    for index, fact in enumerate(facts, start=1):
        if not isinstance(fact, str) or not fact.strip():
            raise EvidenceError(f"agreed fact F{index} is blank or not text")
        items.append(EvidenceItem(number=f"F{index}", text=fact, kind="fact"))
    return tuple(items)


def _text_field(entry: dict[str, Any], field: str, event_label: str) -> str:
    value = entry.get(field)
    if not isinstance(value, str) or not value.strip():
        raise EvidenceError(
            f"event {event_label} field '{field}' is missing, blank or not text"
        )
    return value


def parse_events(toml_text: str) -> tuple[Event, ...]:
    """Read and validate every event, including those not approved."""
    try:
        data = tomllib.loads(toml_text)
    except tomllib.TOMLDecodeError as exc:
        raise EvidenceError(f"evidence file is not valid TOML: {exc}") from exc
    unknown_sections = set(data) - {"event"}
    if unknown_sections:
        raise EvidenceError(
            "unknown section(s) in evidence file: "
            + ", ".join(sorted(unknown_sections))
        )
    raw_events = data.get("event", [])
    if not isinstance(raw_events, list):
        raise EvidenceError("evidence file field 'event' must be a list of tables")

    events: list[Event] = []
    seen_ids: set[str] = set()
    for index, entry in enumerate(raw_events, start=1):
        if not isinstance(entry, dict):
            raise EvidenceError(f"event #{index} must be a table")
        raw_id = entry.get("id")
        if not isinstance(raw_id, str) or not raw_id.strip():
            raise EvidenceError(f"event #{index} has no id")
        if not EVENT_ID_PATTERN.fullmatch(raw_id):
            raise EvidenceError(f"event id {raw_id!r} must be S1, S2 and so on")
        if raw_id in seen_ids:
            raise EvidenceError(f"event number {raw_id!r} used twice")
        seen_ids.add(raw_id)
        unknown_fields = set(entry) - EVENT_FIELDS
        if unknown_fields:
            raise EvidenceError(
                f"event {raw_id} has unknown field(s): "
                + ", ".join(sorted(unknown_fields))
            )
        if "approved" not in entry:
            raise EvidenceError(f"event {raw_id} has no 'approved' field")
        approved = entry["approved"]
        if type(approved) is not bool:
            raise EvidenceError(f"event {raw_id} 'approved' must be true or false")
        events.append(
            Event(
                id=raw_id,
                episode=_text_field(entry, "episode", raw_id),
                source=_text_field(entry, "source", raw_id),
                text=_text_field(entry, "text", raw_id),
                jon_knew=_text_field(entry, "jon_knew", raw_id),
                approved=approved,
            )
        )
    return tuple(events)


def load_events(path: Path) -> tuple[Event, ...]:
    """Load the events whose approved field is true. No approved events is allowed."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise EvidenceError(f"cannot read evidence file {path}: {exc}") from exc
    return tuple(event for event in parse_events(text) if event.approved)


def number_evidence(
    agreed_facts: Sequence[str], events: Sequence[Event]
) -> tuple[EvidenceItem, ...]:
    """Number the agreed facts F1... and the approved events S1... in one list."""
    items = list(number_agreed_facts(agreed_facts))
    for event in events:
        if not event.approved:
            raise EvidenceError(f"event {event.id} is not approved")
        items.append(EvidenceItem(number=event.id, text=event.text, kind="event"))
    return tuple(items)
