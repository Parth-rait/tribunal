"""Turn a run and the settings into safe values for the server-made pages."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from ..compare import COMPARISON_SENTENCE, join_words
from ..roles import Roles
from ..runs import Run
from ..settings import Settings

SIDE_LABELS = {"defence": "Defence", "prosecution": "Prosecution"}
JUDGE_LINES = {
    "judge-a": "After Kant. Asks: could everyone follow the rule behind this act?",
    "judge-b": "After Mill. Asks: what was likely to happen to people, either way?",
    "judge-c": "After Arendt. Asks: was power shared here, or replaced by violence?",
}
ADVOCATE_LINES = {
    "defence": "For the defence",
    "prosecution": "For the prosecution",
}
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


def split_lead_rest(text: str) -> tuple[str, str]:
    """Split after the first sentence end, keeping the original text whole."""
    for index, char in enumerate(text):
        if char in ".!?" and index + 2 < len(text):
            if text[index + 1] == " " and text[index + 2].isupper():
                lead = text[: index + 1]
                if len(lead) >= 20:
                    return lead, text[index + 1 :]
                return "", text
    return "", text


def _claim_view(
    raw: Any, text_key: str, evidence_index: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        text = str(raw) if raw is not None else ""
        lead, rest = split_lead_rest(text)
        return {
            "text": text,
            "lead": lead,
            "rest": rest,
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
    lead, rest = split_lead_rest(text)
    return {
        "text": text,
        "lead": lead,
        "rest": rest,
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
    raw_state = getattr(entry, "state", None)
    state = raw_state if isinstance(raw_state, str) else "unknown"
    raw_changed = getattr(entry, "changed_at", None)
    changed = raw_changed if isinstance(raw_changed, (int, float)) else None
    raw_reason = getattr(entry, "failure_reason", None)
    reason = raw_reason if isinstance(raw_reason, str) else None
    raw_answer = getattr(entry, "answer", None)
    return {
        "state": state,
        "state_label": state,
        "changed_at": changed,
        "changed_text": format_time(changed),
        "changed_iso": _iso_time(changed),
        "failure_reason": reason,
        "answer": raw_answer if isinstance(raw_answer, Mapping) else None,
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
    snapshot = getattr(run, "snapshot", None)
    if not isinstance(snapshot, Mapping):
        return False
    sheet = snapshot.get("sheet")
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


def _phase_state_for_sheet() -> str:
    return "done"


def _argue_phase_state(states: tuple[str, ...]) -> str:
    if states and all(state == "done" for state in states):
        return "done"
    if any(state == "failed" for state in states):
        return "failed"
    return "working"


def _rule_phase_state(states: tuple[str, ...]) -> str:
    if states and all(state == "done" for state in states):
        return "done"
    if any(state in ("failed", "not run") for state in states):
        return "failed"
    if any(state == "working" for state in states):
        return "working"
    return "waiting"


def _decide_phase_state(run_state: Any) -> str:
    if run_state in ("complete", "incomplete"):
        return "working"
    return "waiting"


def _phases(
    run_state: Any,
    advocate_states: tuple[str, ...],
    judge_states: tuple[str, ...],
) -> tuple[dict[str, str], ...]:
    return (
        {"id": "sheet", "label": "Sheet read", "state": _phase_state_for_sheet()},
        {
            "id": "argue",
            "label": "Four argue",
            "state": _argue_phase_state(advocate_states),
        },
        {
            "id": "rule",
            "label": "Three rule alone",
            "state": _rule_phase_state(judge_states),
        },
        {"id": "decide", "label": "You decide", "state": _decide_phase_state(run_state)},
    )


def _side_mascot_state(states: tuple[str, ...]) -> str:
    """One rule for both the wolf and the dragon."""
    if any(state in ("failed", "not run") for state in states):
        return "failed"
    if states and all(state == "done" for state in states):
        return "done"
    if any(state == "working" for state in states):
        return "working"
    return "waiting"


def _raven_state(run_state: Any) -> str:
    if run_state == "arguing":
        return "waiting"
    if run_state == "judging":
        return "flying"
    if run_state == "complete":
        return "done"
    if run_state in ("incomplete", "failed"):
        return "failed"
    return "waiting"


def _short_judge_name(name: str) -> str:
    before = name.split(":", 1)[0].strip()
    return before or name


def _joined(names: list[str]) -> str:
    return join_words(tuple(names))


def _has_or_have(names: list[str]) -> str:
    return "has" if len(names) == 1 else "have"


def _is_or_are(names: list[str]) -> str:
    return "is" if len(names) == 1 else "are"


def _finished_sentence(names: list[str], done_word: str, rest: list[str], rest_word: str) -> str:
    first = (
        f"{_joined(names)} {_has_or_have(names)} {done_word}"
        if done_word
        else ""
    )
    if rest:
        second = f"{_joined(rest)} {_is_or_are(rest)} {rest_word}"
        if first:
            return f"{first}. {second}."
        return f"{second}."
    return f"{first}." if first else ""


def _raven_says(
    run_state: Any,
    advocates: list[dict[str, Any]],
    judges: list[dict[str, Any]],
) -> str:
    if run_state == "arguing":
        done = [item["name"] for item in advocates if item["state"] == "done"]
        unable = [
            item["name"]
            for item in advocates
            if item["state"] in ("failed", "not run")
        ]
        writing = [
            item["name"]
            for item in advocates
            if item["state"] not in ("done", "failed", "not run")
        ]
        if not done and not unable:
            return "All four are writing. I wait for their papers."
        if done:
            paper = "a paper" if len(done) == 1 else "their papers"
            first = f"{_joined(done)} {_has_or_have(done)} handed in {paper}."
            parts: list[str] = []
            if unable:
                parts.append(f"{_joined(unable)} could not finish")
            if writing:
                verb = "is" if len(writing) == 1 else "are"
                tail = f"{_joined(writing)} {verb} still writing"
                if parts:
                    parts.append(tail)
                    return f"{first} {', and '.join(parts)}."
                return f"{first} {tail}."
            if unable:
                return f"{first} {_joined(unable)} could not finish."
            return first
        if writing:
            return (
                f"{_joined(unable)} could not finish. "
                f"{_joined(writing)} {_is_or_are(writing)} still writing."
            )
        return f"{_joined(unable)} could not finish."

    if run_state == "judging":
        done = [
            _short_judge_name(item["name"])
            for item in judges
            if item["state"] == "done"
        ]
        unable = [
            _short_judge_name(item["name"])
            for item in judges
            if item["state"] in ("failed", "not run")
        ]
        thinking = [
            _short_judge_name(item["name"])
            for item in judges
            if item["state"] not in ("done", "failed", "not run")
        ]
        if not done and not unable:
            return (
                "I have carried all four papers to the bench. "
                "Each judge reads them alone."
            )
        if done:
            first = f"{_joined(done)} {_has_or_have(done)} ruled."
            parts = []
            if unable:
                parts.append(f"{_joined(unable)} could not rule")
            if thinking:
                verb = "is" if len(thinking) == 1 else "are"
                tail = f"{_joined(thinking)} {verb} still thinking"
                if parts:
                    parts.append(tail)
                    return f"{first} {', and '.join(parts)}."
                return f"{first} {tail}."
            if unable:
                return f"{first} {_joined(unable)} could not rule."
            return first
        if thinking:
            return (
                f"{_joined(unable)} could not rule. "
                f"{_joined(thinking)} {_is_or_are(thinking)} still thinking."
            )
        return f"{_joined(unable)} could not rule."

    if run_state == "complete":
        return "All three have ruled, each alone. Now it is your turn."
    if run_state == "incomplete":
        return "Not every seat could finish. What is missing is marked in its place."
    return "This hearing could not be finished. Each place says what happened."


def _claim_pairs(view: Mapping[str, Any], kind: str) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """The claims of a done role, each with the evidence numbers it names."""
    if view.get("state") != "done":
        return ()
    answer = view.get("answer")
    if not isinstance(answer, Mapping):
        return ()
    raw_items = answer.get("points" if kind == "advocate" else "reasons")
    if not isinstance(raw_items, (list, tuple)):
        return ()
    pairs: list[tuple[str, tuple[str, ...]]] = []
    for item in raw_items:
        if not isinstance(item, Mapping):
            continue
        text = item.get("text")
        if not isinstance(text, str):
            continue
        numbers: list[str] = []
        raw_evidence = item.get("evidence")
        if isinstance(raw_evidence, (list, tuple)):
            for event in raw_evidence:
                if isinstance(event, Mapping):
                    number = event.get("number")
                    if isinstance(number, str):
                        numbers.append(number)
        pairs.append((text, tuple(numbers)))
    return tuple(pairs)


def _evidence_rows(
    run: Run,
    roles: Roles,
    advocates: list[dict[str, Any]],
    judges: list[dict[str, Any]],
) -> tuple[dict[str, Any], ...]:
    raw_snapshot = getattr(run, "snapshot", None)
    snapshot = raw_snapshot if isinstance(raw_snapshot, Mapping) else {}
    views_by_id: dict[str, tuple[str, dict[str, Any]]] = {}
    for item in advocates:
        views_by_id[item["id"]] = ("advocate", item)
    for item in judges:
        views_by_id[item["id"]] = ("judge", item)
    ordered: list[tuple[str, str, str, str, tuple[tuple[str, tuple[str, ...]], ...]]] = []
    ordered_advocates = [
        advocate for side in ("defence", "prosecution")
        for advocate in roles.advocates
        if advocate.side == side
    ]
    for advocate in ordered_advocates:
        view = views_by_id.get(advocate.id, ("advocate", {}))[1]
        ordered.append(
            (
                advocate.id,
                advocate.name,
                "advocate",
                view.get("state", "unknown"),
                _claim_pairs(view, "advocate"),
            )
        )
    for judge in roles.judges:
        view = views_by_id.get(judge.id, ("judge", {}))[1]
        ordered.append(
            (
                judge.id,
                _short_judge_name(judge.name),
                "judge",
                view.get("state", "unknown"),
                _claim_pairs(view, "judge"),
            )
        )

    def make_uses(number: str) -> tuple[dict[str, Any], ...]:
        uses: list[dict[str, Any]] = []
        for role_id, name, kind, _state, pairs in ordered:
            matching = tuple(text for text, numbers in pairs if number in numbers)
            uses.append(
                {
                    "role_id": role_id,
                    "name": name,
                    "initials": initials(name),
                    "kind": kind,
                    "used": bool(matching),
                    "claims": matching,
                }
            )
        return tuple(uses)

    rows: list[dict[str, Any]] = []
    sheet = snapshot.get("sheet")
    facts = sheet.get("agreed_facts") if isinstance(sheet, Mapping) else None
    if isinstance(facts, list):
        for index, fact in enumerate(facts, start=1):
            number = f"F{index}"
            rows.append(
                {
                    "number": number,
                    "text": fact if isinstance(fact, str) else str(fact),
                    "uses": make_uses(number),
                }
            )
    events = snapshot.get("approved_events")
    if isinstance(events, list):
        for event in events:
            if not isinstance(event, Mapping):
                continue
            event_id = event.get("id")
            if not (isinstance(event_id, str) and event_id.strip()):
                continue
            text = event.get("text")
            rows.append(
                {
                    "number": event_id,
                    "text": text if isinstance(text, str) else "",
                    "uses": make_uses(event_id),
                }
            )
    return tuple(rows)


def _format_duration(seconds: float) -> str:
    total = max(0, int(seconds))
    return f"{total // 60}:{total % 60:02d}"


def _court_time(run: Run) -> str | None:
    started = getattr(run, "started_at", None)
    finished = getattr(run, "finished_at", None)
    if not isinstance(started, (int, float)) or isinstance(started, bool):
        return None
    if not isinstance(finished, (int, float)) or isinstance(finished, bool):
        return None
    try:
        start_value = float(started)
        end_value = float(finished)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(start_value) or not math.isfinite(end_value):
        return None
    return _format_duration(end_value - start_value)


def build_run_page(run: Run, settings: Settings) -> dict[str, Any]:
    """Build one run's page from the run and from the settings for names."""
    roles: Roles = settings.roles
    snapshot = run.snapshot if isinstance(run.snapshot, Mapping) else {}
    evidence_index = _evidence_index(snapshot)
    role_entries = run.roles if isinstance(run.roles, Mapping) else {}
    advocates: list[dict[str, Any]] = []
    for advocate in roles.advocates:
        view = _state_view(role_entries.get(advocate.id))
        view.update(
            {
                "id": advocate.id,
                "name": advocate.name,
                "kind": "advocate",
                "initials": initials(advocate.name),
                "line": ADVOCATE_LINES.get(advocate.side, ""),
                "side": advocate.side,
                "side_label": SIDE_LABELS.get(advocate.side, advocate.side),
                "answer": _advocate_answer(view["answer"], evidence_index),
            }
        )
        advocates.append(view)
    judges: list[dict[str, Any]] = []
    for judge in roles.judges:
        view = _state_view(role_entries.get(judge.id))
        view.update(
            {
                "id": judge.id,
                "name": judge.name,
                "kind": "judge",
                "initials": initials(judge.name),
                "line": JUDGE_LINES.get(judge.id, ""),
                "answer": _judge_answer(view["answer"], evidence_index),
            }
        )
        judges.append(view)
    defence = [item for item in advocates if item["side"] == "defence"]
    prosecution = [item for item in advocates if item["side"] == "prosecution"]
    sheet = snapshot.get("sheet")
    question = sheet.get("question") if isinstance(sheet, Mapping) else None
    question_text = question if isinstance(question, str) else ""
    question_first, question_rest = split_question(question_text)
    def seal_item(item: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": item["id"],
            "name": item["name"],
            "kind": item.get("kind", ""),
            "initials": item.get("initials") or initials(item["name"]),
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
    run_state = run.state if isinstance(run.state, str) else "unknown"
    advocate_states = tuple(item["state"] for item in advocates)
    judge_states = tuple(item["state"] for item in judges)
    mascots = {
        "wolf": _side_mascot_state(
            tuple(item["state"] for item in defence)
        ),
        "dragon": _side_mascot_state(
            tuple(item["state"] for item in prosecution)
        ),
        "raven": _raven_state(run_state),
    }
    phases = _phases(run_state, advocate_states, judge_states)
    raven_says = _raven_says(run_state, [*defence, *prosecution], judges)
    evidence_rows = _evidence_rows(run, roles, advocates, judges)
    court_time = _court_time(run)
    hearing_note = "A hearing is usually about a minute, at most 10."
    is_working = run_state in ("arguing", "judging")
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
        "run_state": run_state,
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
        "hearing_note": hearing_note,
        "phases": phases,
        "mascots": mascots,
        "raven_says": raven_says,
        "evidence_rows": evidence_rows,
        "court_time": court_time,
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
        "initials": initials(role.name),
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
            {
                "id": judge.id,
                "name": judge.name,
                "initials": initials(judge.name),
                "line": JUDGE_LINES.get(judge.id, ""),
            }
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
