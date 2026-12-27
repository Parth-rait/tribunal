from __future__ import annotations

import json
from pathlib import Path

import pytest

from tribunal.evidence import (
    Event,
    EvidenceError,
    load_events,
    number_agreed_facts,
    number_evidence,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def event_block(
    event_id: str,
    *,
    approved: bool | str | None = True,
    text: str | None = None,
) -> str:
    lines = [
        "[[event]]",
        f'id = "{event_id}"',
        'episode = "S8E6"',
        'source = "https://example.test/source"',
        f'text = "{text or ("Text for " + event_id)}"',
        'jon_knew = "He was there."',
    ]
    if approved is not None:
        if approved is True:
            value = "true"
        elif approved is False:
            value = "false"
        else:
            value = json.dumps(approved)
        lines.append(f"approved = {value}")
    return "\n".join(lines)


def write_events(tmp_path: Path, *blocks: str) -> Path:
    path = tmp_path / "events.toml"
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
    return path


def test_evidence_agreed_facts_are_numbered_f1_f2_in_order() -> None:
    """Evidence: agreed facts become F1, F2 and so on in sheet order."""
    items = number_agreed_facts(["First fact.", "Second fact.", "Third fact."])
    assert [item.number for item in items] == ["F1", "F2", "F3"]
    assert [item.text for item in items] == [
        "First fact.",
        "Second fact.",
        "Third fact.",
    ]
    assert all(item.kind == "fact" for item in items)


def test_evidence_loads_only_approved_events(tmp_path: Path) -> None:
    """Evidence: only events with approved = true are loaded."""
    path = write_events(
        tmp_path,
        event_block("S1", approved=True, text="Approved one."),
        event_block("S2", approved=False, text="Not approved."),
        event_block("S3", approved=True, text="Approved two."),
    )
    events = load_events(path)
    assert [event.id for event in events] == ["S1", "S3"]
    assert [event.text for event in events] == ["Approved one.", "Approved two."]
    assert all(event.approved is True for event in events)


def test_evidence_no_approved_event_at_all_is_allowed(tmp_path: Path) -> None:
    """Evidence: a file with no approved events is allowed."""
    path = write_events(
        tmp_path,
        event_block("S1", approved=False),
        event_block("S2", approved=False),
    )
    assert load_events(path) == ()


def test_evidence_empty_event_list_is_allowed(tmp_path: Path) -> None:
    """Evidence: a file with no events has no approved events and is allowed."""
    path = tmp_path / "empty.toml"
    path.write_text("# no events yet\n", encoding="utf-8")
    assert load_events(path) == ()


def test_evidence_unknown_section_is_an_error(tmp_path: Path) -> None:
    """Evidence: an unknown section such as a misspelt [[events]] is refused."""
    path = tmp_path / "events.toml"
    path.write_text(
        '[[events]]\nid = "S1"\napproved = true\n', encoding="utf-8"
    )
    with pytest.raises(EvidenceError) as exc:
        load_events(path)
    assert "events" in str(exc.value)


def test_evidence_unknown_event_field_is_an_error(tmp_path: Path) -> None:
    """Evidence: an unknown field of an event is refused and named."""
    block = event_block("S1", approved=True) + '\nbelieved = "yes"'
    path = write_events(tmp_path, block)
    with pytest.raises(EvidenceError) as exc:
        load_events(path)
    assert "S1" in str(exc.value)
    assert "believed" in str(exc.value)


def test_evidence_event_without_approved_field_is_an_error(tmp_path: Path) -> None:
    """Evidence: an event without the approved field is an error."""
    path = write_events(tmp_path, event_block("S1", approved=None))
    with pytest.raises(EvidenceError) as exc:
        load_events(path)
    assert "approved" in str(exc.value)
    assert "S1" in str(exc.value)


def test_evidence_event_with_non_boolean_approved_is_an_error(tmp_path: Path) -> None:
    """Evidence: approved must be true or false, not text or a number."""
    path = write_events(tmp_path, event_block("S1", approved="true"))
    with pytest.raises(EvidenceError) as exc:
        load_events(path)
    assert "approved" in str(exc.value)
    assert "S1" in str(exc.value)


def test_evidence_event_number_used_twice_is_an_error(tmp_path: Path) -> None:
    """Evidence: an event number used twice is an error."""
    path = write_events(
        tmp_path,
        event_block("S1", approved=True),
        event_block("S1", approved=False),
    )
    with pytest.raises(EvidenceError) as exc:
        load_events(path)
    assert "S1" in str(exc.value)
    assert "twice" in str(exc.value)


def test_evidence_numbers_facts_and_approved_events_together(tmp_path: Path) -> None:
    """Evidence: numbering puts agreed facts F1... and events S... in one list."""
    path = write_events(
        tmp_path,
        event_block("S1", approved=True, text="Approved event."),
        event_block("S2", approved=False),
        event_block("S3", approved=True, text="Another event."),
    )
    events = load_events(path)
    items = number_evidence(["Fact one.", "Fact two."], events)
    assert [item.number for item in items] == ["F1", "F2", "S1", "S3"]
    assert [item.kind for item in items] == ["fact", "fact", "event", "event"]
    assert items[2].text == "Approved event."


def test_evidence_unapproved_event_cannot_be_numbered() -> None:
    """Evidence: an unapproved event is never numbered as evidence."""
    event = Event(
        id="S1",
        episode="S8E6",
        source="https://example.test",
        text="Not approved.",
        jon_knew="He was there.",
        approved=False,
    )
    with pytest.raises(EvidenceError) as exc:
        number_evidence(["Fact one."], [event])
    assert "S1" in str(exc.value)
    assert "not approved" in str(exc.value)


def test_evidence_real_file_loads_without_error() -> None:
    """Evidence: the real evidence file parses and only approved events are returned."""
    events = load_events(REPO_ROOT / "evidence" / "TRB-JS-001.toml")
    assert all(event.approved is True for event in events)
