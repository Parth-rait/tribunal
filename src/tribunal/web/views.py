"""Turn a run and the settings into safe values for the server-made pages."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from ..compare import COMPARISON_SENTENCE
from ..roles import Roles
from ..runs import Run
from ..settings import Settings

SIDE_LABELS = {"defence": "Defence", "prosecution": "Prosecution"}
_INLINE = re.compile(
    r"(\*\*.+?\*\*|\*[^*\n]+?\*|\[F\d+\])",
    re.DOTALL,
)


@dataclass(frozen=True)
class StoryPart:
    text: str
    strong: bool = False
    em: bool = False
    fact: str | None = None


@dataclass(frozen=True)
class StoryBlock:
    kind: str
    parts: tuple[StoryPart, ...]


def _inline_parts(text: str) -> tuple[StoryPart, ...]:
    parts: list[StoryPart] = []
    position = 0
    for match in _INLINE.finditer(text):
        if match.start() > position:
            parts.append(StoryPart(text[position : match.start()]))
        token = match.group(0)
        if token.startswith("[F"):
            parts.append(StoryPart(token[1:-1], fact=token[1:-1]))
        elif token.startswith("**"):
            parts.append(StoryPart(token[2:-2], strong=True))
        else:
            parts.append(StoryPart(token[1:-1], em=True))
        position = match.end()
    if position < len(text):
        parts.append(StoryPart(text[position:]))
    return tuple(parts)


def parse_story(markdown: str) -> tuple[StoryBlock, ...]:
    """Read the course story as blocks, without interpreting any HTML."""
    blocks: list[StoryBlock] = []
    paragraph: list[str] = []

    def flush() -> None:
        if paragraph:
            blocks.append(StoryBlock("p", _inline_parts(" ".join(paragraph))))
            paragraph.clear()

    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if not line:
            flush()
            continue
        if line.startswith("## "):
            flush()
            blocks.append(StoryBlock("h2", _inline_parts(line[3:].strip())))
        elif line.startswith("# "):
            flush()
            blocks.append(StoryBlock("h1", _inline_parts(line[2:].strip())))
        else:
            paragraph.append(line)
    flush()
    return tuple(blocks)


def load_story(root: Any) -> tuple[StoryBlock, ...] | None:
    path = root / "content" / "story.md"
    try:
        return parse_story(path.read_text(encoding="utf-8"))
    except OSError:
        return None


def split_question(question: str) -> tuple[str, str]:
    """Split a question into its first sentence and the rest."""
    text = question.strip()
    match = re.search(r"[.!?](?=\s|$)", text)
    if match is None:
        return text, ""
    end = match.end()
    return text[:end].strip(), text[end:].strip()


def initials(name: str) -> str:
    """Two letters for a seal, taken from the first words of a name."""
    words = [re.sub(r"[^A-Za-z0-9]", "", word) for word in name.split()]
    letters = [word[0] for word in words if word]
    if not letters:
        return "?"
    return "".join(letters[:2]).upper()


def format_time(timestamp: float | None) -> str:
    if timestamp is None:
        return "unknown"
    try:
        moment = datetime.fromtimestamp(float(timestamp), tz=UTC)
    except (OverflowError, OSError, ValueError):
        return "unknown"
    return moment.strftime("%Y-%m-%d %H:%M:%S UTC")


def _iso_time(timestamp: float | None) -> str | None:
    if timestamp is None:
        return None
    try:
        moment = datetime.fromtimestamp(float(timestamp), tz=UTC)
    except (OverflowError, OSError, ValueError):
        return None
    return moment.isoformat()


def format_cost(value: float | None) -> str:
    """Show dollars with four decimals, or unknown, never a guessed zero."""
    if value is None:
        return "unknown"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "unknown"
    if not math.isfinite(number):
        return "unknown"
    return f"${number:.4f}"


def format_int(value: int | None) -> str:
    return "unknown" if value is None else str(value)


def format_seconds(value: float | None) -> str:
    return "unknown" if value is None else f"{float(value):.2f}"


def _evidence_index(snapshot: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    sheet = snapshot.get("sheet")
    facts = sheet.get("agreed_facts") if isinstance(sheet, Mapping) else None
    if isinstance(facts, list):
        for number, fact in enumerate(facts, start=1):
            index[f"F{number}"] = {
                "number": f"F{number}",
                "text": fact if isinstance(fact, str) else str(fact),
                "is_event": False,
            }
    events = snapshot.get("approved_events")
    if isinstance(events, list):
        for event in events:
            if not isinstance(event, Mapping):
                continue
            event_id = event.get("id")
            if isinstance(event_id, str) and event_id.strip():
                text = event.get("text")
                index[event_id] = {
                    "number": event_id,
                    "text": text if isinstance(text, str) else "",
                    "is_event": True,
                }
    return index


def _claim_view(
    raw: Any, text_key: str, evidence_index: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        return {
            "text": str(raw) if raw is not None else "",
            "kind": "unknown",
            "show_kind": True,
            "assumption": None,
            "evidence": (),
            "series_only": False,
        }
    text_value = raw.get(text_key)
    text = text_value if isinstance(text_value, str) else ""
    kind_value = raw.get("kind")
    kind = kind_value if isinstance(kind_value, str) and kind_value.strip() else "unknown"
    assumption_value = raw.get("assumption")
    assumption = (
        assumption_value
        if isinstance(assumption_value, str) and assumption_value.strip()
        else None
    )
    raw_evidence = raw.get("evidence")
    evidence: list[dict[str, Any]] = []
    all_events = False
    if isinstance(raw_evidence, list) and raw_evidence:
        all_events = True
        for item in raw_evidence:
            number = item if isinstance(item, str) else str(item)
            found = evidence_index.get(number)
            if found is None:
                all_events = False
                evidence.append(
                    {
                        "number": number,
                        "text": "The text of this evidence is not known.",
                        "is_event": False,
                    }
                )
            else:
                evidence.append(dict(found))
                if not found.get("is_event"):
                    all_events = False
    return {
        "text": text,
        "kind": kind,
        "show_kind": kind != "fact",
        "assumption": assumption,
        "evidence": tuple(evidence),
        "series_only": all_events,
    }


def _state_view(entry: Any) -> dict[str, Any]:
    if entry is None:
        return {
            "state": "unknown",
            "state_label": "unknown",
            "changed_at": None,
            "changed_text": "unknown",
            "changed_iso": None,
            "failure_reason": None,
            "answer": None,
        }
    state = entry.state if isinstance(entry.state, str) else "unknown"
    changed = entry.changed_at if isinstance(entry.changed_at, (int, float)) else None
    reason = entry.failure_reason if isinstance(entry.failure_reason, str) else None
    return {
        "state": state,
        "state_label": state,
        "changed_at": changed,
        "changed_text": format_time(changed),
        "changed_iso": _iso_time(changed),
        "failure_reason": reason,
        "answer": entry.answer if isinstance(entry.answer, Mapping) else None,
    }


def _advocate_answer(
    answer: Mapping[str, Any] | None,
    evidence_index: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any] | None:
    if answer is None:
        return None
    position = answer.get("position")
    points_raw = answer.get("points")
    points: list[dict[str, Any]] = []
    if isinstance(points_raw, list):
        points = [_claim_view(item, "claim", evidence_index) for item in points_raw]
    against_raw = answer.get("strongest_point_against")
    against: dict[str, str] = {"point": "", "answer": ""}
    if isinstance(against_raw, Mapping):
        point = against_raw.get("point")
        reply = against_raw.get("answer")
        against = {
            "point": point if isinstance(point, str) else "",
            "answer": reply if isinstance(reply, str) else "",
        }
    return {
        "position": position if isinstance(position, str) else "",
        "points": tuple(points),
        "strongest_point_against": against,
        "doubt": answer.get("doubt") if isinstance(answer.get("doubt"), str) else "",
        "closing": answer.get("closing") if isinstance(answer.get("closing"), str) else "",
    }


def _judge_answer(
    answer: Mapping[str, Any] | None,
    evidence_index: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any] | None:
    if answer is None:
        return None
    reasons_raw = answer.get("reasons")
    reasons: list[dict[str, Any]] = []
    if isinstance(reasons_raw, list):
        reasons = [_claim_view(item, "reason", evidence_index) for item in reasons_raw]
    objection_raw = answer.get("strongest_objection")
    objection: dict[str, str] = {"objection": "", "answer": ""}
    if isinstance(objection_raw, Mapping):
        text = objection_raw.get("objection")
        reply = objection_raw.get("answer")
        objection = {
            "objection": text if isinstance(text, str) else "",
            "answer": reply if isinstance(reply, str) else "",
        }
    verdict = answer.get("verdict")
    principle = answer.get("main_principle")
    doubt = answer.get("doubt")
    return {
        "main_principle": principle if isinstance(principle, str) else "",
        "reasons": tuple(reasons),
        "strongest_objection": objection,
        "doubt": doubt if isinstance(doubt, str) else "",
        "verdict": verdict if isinstance(verdict, str) and verdict.strip() else None,
    }


def _record_view(run: Run) -> dict[str, Any]:
    attempts: list[dict[str, Any]] = []
    for entry in run.attempts:
        seconds: float | None = None
        if entry.start is not None and entry.end is not None:
            seconds = float(entry.end) - float(entry.start)
        tokens_total: int | None = None
        if entry.tokens_in is not None and entry.tokens_out is not None:
            tokens_total = entry.tokens_in + entry.tokens_out
        attempts.append(
            {
                "role": entry.role,
                "attempt": entry.attempt,
                "call": entry.call,
                "model_asked": entry.model_asked or "unknown",
                "model_reported": entry.model_reported or "unknown",
                "company": entry.company_reported or "unknown",
                "outcome": entry.outcome or "unknown",
                "seconds": format_seconds(seconds),
                "tokens_in": format_int(entry.tokens_in),
                "tokens_out": format_int(entry.tokens_out),
                "tokens_total": format_int(tokens_total),
                "cost": format_cost(entry.cost),
            }
        )
    elapsed: float | None = None
    if run.started_at is not None and run.finished_at is not None:
        elapsed = float(run.finished_at) - float(run.started_at)
    return {
        "attempts": tuple(attempts),
        "has_attempts": bool(attempts),
        "seconds": format_seconds(elapsed),
        "tokens_in": format_int(run.tokens_in),
        "tokens_out": format_int(run.tokens_out),
        "tokens": format_int(run.tokens),
        "cost": format_cost(run.cost),
        "started": format_time(run.started_at) if run.started_at else "unknown",
        "finished": format_time(run.finished_at) if run.finished_at else "unknown",
        "started_iso": _iso_time(run.started_at) if run.started_at else None,
        "finished_iso": _iso_time(run.finished_at) if run.finished_at else None,
    }


def _is_course_sheet(run: Run, settings: Settings) -> bool:
    sheet = run.snapshot.get("sheet")
    if not isinstance(sheet, Mapping):
        return False
    case_id = sheet.get("case_id")
    if not isinstance(case_id, str):
        return False
    try:
        loaded = settings.case(case_id)
    except Exception:
        return False
    return dict(sheet) == loaded.sheet.model_dump(mode="json")


def _version_label(version: int, settings: Settings) -> str:
    try:
        return settings.versions.resolve(version).label
    except Exception:
        return f"Version {version}"


def build_run_page(run: Run, settings: Settings) -> dict[str, Any]:
    """Build one run's page from the run and from the settings for names."""
    roles: Roles = settings.roles
    evidence_index = _evidence_index(run.snapshot)
    advocates: list[dict[str, Any]] = []
    for advocate in roles.advocates:
        view = _state_view(run.roles.get(advocate.id))
        view.update(
            {
                "id": advocate.id,
                "name": advocate.name,
                "side": advocate.side,
                "side_label": SIDE_LABELS.get(advocate.side, advocate.side),
                "answer": _advocate_answer(view["answer"], evidence_index),
            }
        )
        advocates.append(view)
    judges: list[dict[str, Any]] = []
    for judge in roles.judges:
        view = _state_view(run.roles.get(judge.id))
        view.update(
            {
                "id": judge.id,
                "name": judge.name,
                "answer": _judge_answer(view["answer"], evidence_index),
            }
        )
        judges.append(view)
    defence = [item for item in advocates if item["side"] == "defence"]
    prosecution = [item for item in advocates if item["side"] == "prosecution"]
    sheet = run.snapshot.get("sheet")
    question = sheet.get("question") if isinstance(sheet, Mapping) else None
    question_text = question if isinstance(question, str) else ""
    question_first, question_rest = split_question(question_text)
    def seal_item(item: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": item["id"],
            "name": item["name"],
            "initials": initials(item["name"]),
            "state": item["state"],
            "state_label": item["state_label"],
        }

    seal_groups = (
        {
            "key": "defence",
            "label": SIDE_LABELS["defence"],
            "seals": tuple(seal_item(item) for item in defence),
        },
        {
            "key": "prosecution",
            "label": SIDE_LABELS["prosecution"],
            "seals": tuple(seal_item(item) for item in prosecution),
        },
        {
            "key": "judges",
            "label": "Judges",
            "seals": tuple(seal_item(item) for item in judges),
        },
    )
    seals = tuple(
        seal
        for group in seal_groups
        for seal in group["seals"]
    )
    is_working = run.state in ("arguing", "judging")
    speaking = [
        item["name"]
        for item in (*advocates, *judges)
        if item["state"] == "working"
    ]
    if speaking:
        who = (
            f"{speaking[0]} is speaking now"
            if len(speaking) == 1
            else f"{', '.join(speaking[:-1])} and {speaking[-1]} are speaking now"
        )
    else:
        who = "The next speaker is about to begin"
    speaking_sentence = (
        f"{who}. A hearing is usually about a minute, at most 10."
    )
    return {
        "run": run,
        "is_working": is_working,
        "version": run.version,
        "version_label": _version_label(run.version, settings),
        "question": question_text,
        "question_first": question_first,
        "question_rest": question_rest,
        "advocates": tuple(advocates),
        "defence": tuple(defence),
        "prosecution": tuple(prosecution),
        "judges": tuple(judges),
        "seals": seals,
        "seal_groups": seal_groups,
        "speaking_sentence": speaking_sentence,
        "record": _record_view(run),
        "is_course_sheet": _is_course_sheet(run, settings),
    }


def _comparison_column(run: Run, settings: Settings) -> dict[str, Any]:
    state = run.state if isinstance(run.state, str) else "unknown"
    if state == "incomplete":
        note = "This run is incomplete. Some roles did not finish."
    elif state == "failed":
        note = "This run failed. Some roles did not finish."
    elif state == "complete":
        note = "This run is complete."
    else:
        note = f"This run is {state}."
    return {
        "version": run.version,
        "version_label": _version_label(run.version, settings),
        "state": state,
        "state_note": note,
    }


def _comparison_cell(
    run: Run,
    role: Any,
    kind: str,
    evidence_index: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    snapshot = run.snapshot if isinstance(run.snapshot, Mapping) else {}
    role_models = snapshot.get("role_models")
    raw_model = (
        role_models.get(role.id) if isinstance(role_models, Mapping) else None
    )
    model = raw_model if isinstance(raw_model, str) and raw_model.strip() else "unknown"
    view = _state_view(run.roles.get(role.id))
    state = view["state"]
    answer = None
    if state == "done" and view["answer"] is not None:
        if kind == "judge":
            answer = _judge_answer(view["answer"], evidence_index)
        else:
            answer = _advocate_answer(view["answer"], evidence_index)
    if state in ("failed", "not run"):
        failure_title = (
            "No ruling was given." if kind == "judge" else "No argument was given."
        )
    else:
        failure_title = (
            "No ruling is stored." if kind == "judge" else "No argument is stored."
        )
    return {
        "id": role.id,
        "name": role.name,
        "kind": kind,
        "version": run.version,
        "model": model,
        "state": state,
        "answer": answer,
        "failure_title": failure_title,
        "failure_reason": view["failure_reason"],
    }


def build_comparison_page(
    first: Run, second: Run, settings: Settings
) -> dict[str, Any]:
    """Build the comparison page content; version 1 always stands on the left."""
    if first.version == 1:
        ordered = (first, second)
    else:
        ordered = (second, first)
    evidence_index = _evidence_index(ordered[0].snapshot)
    columns = tuple(_comparison_column(run, settings) for run in ordered)
    judge_rows = tuple(
        {
            "id": judge.id,
            "name": judge.name,
            "cells": tuple(
                _comparison_cell(run, judge, "judge", evidence_index)
                for run in ordered
            ),
        }
        for judge in settings.roles.judges
    )
    advocate_rows = tuple(
        {
            "id": advocate.id,
            "name": advocate.name,
            "side_label": SIDE_LABELS.get(advocate.side, advocate.side),
            "cells": tuple(
                _comparison_cell(run, advocate, "advocate", evidence_index)
                for run in ordered
            ),
        }
        for advocate in settings.roles.advocates
    )
    return {
        "fixed_sentence": COMPARISON_SENTENCE,
        "columns": columns,
        "judge_rows": judge_rows,
        "advocate_rows": advocate_rows,
    }


def _people_view(roles: Roles) -> dict[str, Any]:
    advocates: list[dict[str, Any]] = []
    for advocate in roles.advocates:
        advocates.append(
            {
                "id": advocate.id,
                "name": advocate.name,
                "side": advocate.side,
                "side_label": SIDE_LABELS.get(advocate.side, advocate.side),
                "initials": initials(advocate.name),
            }
        )
    return {
        "defence": tuple(a for a in advocates if a["side"] == "defence"),
        "prosecution": tuple(
            a for a in advocates if a["side"] == "prosecution"
        ),
        "judges": tuple(
            {"id": judge.id, "name": judge.name, "initials": initials(judge.name)}
            for judge in roles.judges
        ),
    }


def build_film_page(settings: Settings) -> dict[str, Any]:
    """The words the film page takes from the charge sheet."""
    return {"case_number": settings.cases[0].sheet.case_id}


def build_start_page(
    settings: Settings,
    *,
    sheet_text: str | None = None,
    selected_version: Any = None,
    message: str | None = None,
    start_token: str = "",
) -> dict[str, Any]:
    loaded = settings.cases[0]
    sheet = loaded.sheet
    if sheet_text is None:
        sheet_text = json.dumps(
            sheet.model_dump(mode="json"), ensure_ascii=False, indent=2
        )
    selected = (
        selected_version
        if str(selected_version) in ("1", "2")
        else 1
    )
    versions: list[dict[str, Any]] = []
    for number in (1, 2):
        resolved = settings.versions.resolve(number)
        distinct_models = len(set(resolved.role_models.values()))
        if distinct_models == 1:
            sentence = "One model plays all seven roles."
        else:
            sentence = f"{distinct_models} different models play one role each."
        versions.append(
            {
                "number": number,
                "label": resolved.label,
                "sentence": sentence,
                "checked": str(number) == str(selected),
            }
        )
    facts = [
        {"number": f"F{index}", "text": fact}
        for index, fact in enumerate(sheet.agreed_facts, start=1)
    ]
    question_text = sheet.question
    question_first, question_rest = split_question(question_text)
    people = _people_view(settings.roles)
    return {
        "sheet": sheet,
        "facts": facts,
        "sheet_text": sheet_text,
        "versions": versions,
        "selected_version": selected,
        "message": message,
        "start_token": start_token,
        "story": load_story(settings.root),
        "question_text": question_text,
        "question_first": question_first,
        "question_rest": question_rest,
        "defence": people["defence"],
        "prosecution": people["prosecution"],
        "judges": people["judges"],
    }
