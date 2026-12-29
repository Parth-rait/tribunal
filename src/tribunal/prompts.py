"""Build the messages for one advocate or one judge call."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

from .contracts import AdvocateArgument, ChargeSheet
from .evidence import EvidenceItem
from .roles import Advocate, Judge, Roles

PROMPT_FILENAMES = {
    "rules": "rules.md",
    "advocate": "advocate.md",
    "judge": "judge.md",
}

CHARGE_SHEET_START = "<<<TRIBUNAL_CHARGE_SHEET_START>>>"
CHARGE_SHEET_END = "<<<TRIBUNAL_CHARGE_SHEET_END>>>"
EVIDENCE_START = "<<<TRIBUNAL_EVIDENCE_START>>>"
EVIDENCE_END = "<<<TRIBUNAL_EVIDENCE_END>>>"
ARGUMENTS_START = "<<<TRIBUNAL_ARGUMENTS_START>>>"
ARGUMENTS_END = "<<<TRIBUNAL_ARGUMENTS_END>>>"

_PLACEHOLDER = re.compile(r"\{\{(rules|profile)\}\}")


class PromptsError(ValueError):
    """A prompt file is missing, blank or does not have its placeholders."""


@dataclass(frozen=True)
class Prompts:
    """The text of the three prompt files, before any placeholders are filled."""

    rules: str
    advocate: str
    judge: str


def _read_prompt(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PromptsError(f"cannot read prompt file {path}: {exc}") from exc
    if not text.strip():
        raise PromptsError(f"prompt file {path} is empty")
    return text


def load_prompts(prompts_dir: Path) -> Prompts:
    """Load rules.md, advocate.md and judge.md, refusing a broken setup."""
    texts: dict[str, str] = {}
    for name, filename in PROMPT_FILENAMES.items():
        texts[name] = _read_prompt(prompts_dir / filename)
    for name in ("advocate", "judge"):
        for placeholder in ("{{rules}}", "{{profile}}"):
            if placeholder not in texts[name]:
                raise PromptsError(
                    f"prompt file {prompts_dir / PROMPT_FILENAMES[name]} "
                    f"is missing {placeholder}"
                )
    return Prompts(
        rules=texts["rules"],
        advocate=texts["advocate"],
        judge=texts["judge"],
    )


def _fill_template(template: str, rules: str, profile: str) -> str:
    """Fill each placeholder once, from the template only, never from its values."""
    values = {"rules": rules, "profile": profile}
    return _PLACEHOLDER.sub(lambda match: values[match.group(1)], template)


def _json_text(value: Any) -> str:
    """Write JSON so that no text inside it can spell a marker (SEC-2)."""
    text = json.dumps(value, ensure_ascii=True)
    return (
        text.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def _block(label: str, start: str, end: str, value: Any) -> str:
    return f"{label}\n{start}\n{_json_text(value)}\n{end}"


def _sheet_payload(sheet: ChargeSheet) -> dict[str, Any]:
    """The sheet without agreed_facts: those appear once, numbered, as evidence."""
    return sheet.model_dump(mode="json", exclude={"agreed_facts"})


def _evidence_payload(evidence: Sequence[EvidenceItem]) -> list[dict[str, str]]:
    return [{"number": item.number, "text": item.text} for item in evidence]


def _ordered_advocates(
    roles: Roles, order: Sequence[str] | None
) -> tuple[Advocate, ...]:
    if order is None:
        return roles.advocates
    if isinstance(order, (str, bytes)) or not isinstance(order, Sequence):
        raise TypeError("order must be a sequence of advocate ids")
    expected = [advocate.id for advocate in roles.advocates]
    chosen = list(order)
    if len(chosen) != len(expected) or sorted(chosen) != sorted(expected):
        raise PromptsError(
            "argument order must name each advocate exactly once"
        )
    by_id = {advocate.id: advocate for advocate in roles.advocates}
    return tuple(by_id[role_id] for role_id in chosen)


def _arguments_payload(
    roles: Roles,
    arguments: Mapping[str, AdvocateArgument],
    order: Sequence[str] | None = None,
) -> list[dict[str, Any]]:
    expected = [advocate.id for advocate in roles.advocates]
    if not isinstance(arguments, Mapping):
        raise TypeError("arguments must be a mapping from advocate id to argument")
    missing = [role_id for role_id in expected if role_id not in arguments]
    extra = [role_id for role_id in arguments if role_id not in expected]
    if missing or extra:
        details = []
        if missing:
            details.append(f"missing: {', '.join(missing)}")
        if extra:
            details.append(f"unknown: {', '.join(str(item) for item in extra)}")
        raise PromptsError("arguments do not match the advocates: " + "; ".join(details))

    ordered = _ordered_advocates(roles, order)
    sides = [advocate.side for advocate in ordered]
    if any(left == right for left, right in pairwise(sides)):
        raise PromptsError("advocate sides must alternate for a judge's input")

    payload: list[dict[str, Any]] = []
    for advocate in ordered:
        argument = arguments[advocate.id]
        if not isinstance(argument, AdvocateArgument):
            raise TypeError(
                f"argument for advocate '{advocate.id}' must be a checked "
                "AdvocateArgument, not a judge's ruling"
            )
        payload.append(
            {
                "advocate": advocate.name,
                "side": advocate.side,
                "argument": argument.model_dump(mode="json"),
            }
        )
    return payload


def _messages(
    template: str,
    prompts: Prompts,
    profile: str,
    user_message: str,
) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": _fill_template(template, prompts.rules, profile)},
        {"role": "user", "content": user_message},
    ]


def advocate_messages(
    role: Advocate,
    sheet: ChargeSheet,
    evidence: Sequence[EvidenceItem],
    prompts: Prompts,
) -> list[dict[str, str]]:
    """Return the system and user messages for one advocate call."""
    if not isinstance(role, Advocate):
        raise TypeError("role must be an Advocate")
    user_message = "\n\n".join(
        (
            _block(
                "CHARGE SHEET",
                CHARGE_SHEET_START,
                CHARGE_SHEET_END,
                _sheet_payload(sheet),
            ),
            _block(
                "NUMBERED EVIDENCE",
                EVIDENCE_START,
                EVIDENCE_END,
                _evidence_payload(evidence),
            ),
        )
    )
    return _messages(prompts.advocate, prompts, role.profile, user_message)


def judge_messages(
    role: Judge,
    roles: Roles,
    sheet: ChargeSheet,
    evidence: Sequence[EvidenceItem],
    arguments: Mapping[str, AdvocateArgument],
    prompts: Prompts,
    order: Sequence[str] | None = None,
) -> list[dict[str, str]]:
    """Return the system and user messages for one judge call."""
    if not isinstance(role, Judge):
        raise TypeError("role must be a Judge")
    if not isinstance(roles, Roles):
        raise TypeError("roles must be a Roles")
    user_message = "\n\n".join(
        (
            _block(
                "CHARGE SHEET",
                CHARGE_SHEET_START,
                CHARGE_SHEET_END,
                _sheet_payload(sheet),
            ),
            _block(
                "NUMBERED EVIDENCE",
                EVIDENCE_START,
                EVIDENCE_END,
                _evidence_payload(evidence),
            ),
            _block(
                "ARGUMENTS",
                ARGUMENTS_START,
                ARGUMENTS_END,
                _arguments_payload(roles, arguments, order),
            ),
        )
    )
    return _messages(prompts.judge, prompts, role.profile, user_message)

