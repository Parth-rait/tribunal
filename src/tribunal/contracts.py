"""Exact form of a charge sheet, an advocate's argument and a judge's ruling."""

from __future__ import annotations

import json
from typing import Annotated, Any, Collection, Literal, NoReturn

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
)

MAX_SHEET_BYTES = 40 * 1024
MAX_TEXT_CHARS = 4000
MAX_LIST_ITEMS = 20
MAX_CLOSING_WORDS = 120
ADVOCATE_POINT_COUNT = 3
MIN_JUDGE_REASONS = 2
MAX_JUDGE_REASONS = 5
VERDICTS = ("JUSTIFIED", "NOT JUSTIFIED")
KINDS = ("fact", "inference", "prediction")

AnswerKind = Literal["advocate", "judge"]
Kind = Literal["fact", "inference", "prediction"]
Verdict = Literal["JUSTIFIED", "NOT JUSTIFIED"]


class ContractError(ValueError):
    """Base class for a violation of a contract."""


class SheetError(ContractError):
    """The charge sheet is missing something or breaks a rule."""


class MalformedAnswer(ContractError):
    """A model's answer is not in the exact required form."""


def _not_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("must not be blank")
    return value


Text = Annotated[str, Field(max_length=MAX_TEXT_CHARS), AfterValidator(_not_blank)]
TextList = Annotated[list[Text], Field(min_length=1, max_length=MAX_LIST_ITEMS)]


class _DuplicateField(Exception):
    def __init__(self, field: str) -> None:
        super().__init__(field)
        self.field = field


def _reject_repeated_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateField(key)
        result[key] = value
    return result


def _reject_constant(value: str) -> NoReturn:
    raise ValueError(f"invalid JSON constant: {value}")


def _decode_json_object(
    raw: str, error_cls: type[ContractError], subject: str
) -> dict[str, Any]:
    if not isinstance(raw, str):
        raise error_cls(f"{subject} must be text")
    if not raw.strip():
        raise error_cls(f"{subject} is empty")
    try:
        value = json.loads(
            raw,
            object_pairs_hook=_reject_repeated_fields,
            parse_constant=_reject_constant,
        )
    except _DuplicateField as exc:
        raise error_cls(f"repeated field: {exc.field}") from exc
    except json.JSONDecodeError as exc:
        raise error_cls(f"{subject} is not one valid JSON value: {exc.msg}") from exc
    except ValueError as exc:
        raise error_cls(f"{subject} is not valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise error_cls(f"{subject} must be one JSON object")
    return value


def _format_validation_error(exc: ValidationError) -> str:
    messages: list[str] = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error["loc"]) or "answer"
        error_type = error["type"]
        if error_type == "extra_forbidden":
            messages.append(f"extra field: {location}")
        elif error_type == "missing":
            messages.append(f"missing field: {location}")
        else:
            text = error["msg"].removeprefix("Value error, ")
            messages.append(f"{location}: {text}")
    return "; ".join(messages)


class ChargeSheet(BaseModel):
    """The teacher's charge sheet, with every required field and its limits."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    case_id: Text
    source: Text
    defendant: Text
    deceased: Text
    what_happened: Text
    question: Text
    allowed_verdicts: TextList
    type_of_judgment: Text
    agreed_facts: TextList
    open_questions: TextList
    note_to_judges: Text
    evidence_rules: TextList
    excluded_evidence: Text

    @field_validator("allowed_verdicts")
    @classmethod
    def _exactly_the_two_verdicts(cls, value: list[str]) -> list[str]:
        if value != list(VERDICTS):
            raise ValueError(
                "allowed_verdicts must be exactly JUSTIFIED and NOT JUSTIFIED, in that order"
            )
        return value


def parse_charge_sheet(raw: str | bytes) -> ChargeSheet:
    """Check a sheet's size and exact JSON form, or raise SheetError."""
    if isinstance(raw, bytes):
        data = raw
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise SheetError("sheet is not valid UTF-8") from exc
    elif isinstance(raw, str):
        text = raw
        data = raw.encode("utf-8")
    else:
        raise SheetError("sheet must be text or bytes")
    if len(data) > MAX_SHEET_BYTES:
        raise SheetError(
            f"sheet is {len(data)} bytes, over the {MAX_SHEET_BYTES} byte limit"
        )
    obj = _decode_json_object(text, SheetError, "sheet")
    try:
        return ChargeSheet.model_validate(obj)
    except ValidationError as exc:
        raise SheetError(_format_validation_error(exc)) from exc


class _ClaimWithEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    evidence: list[Text] = Field(min_length=1)
    kind: Kind
    assumption: Text | None = None

    @field_validator("assumption")
    @classmethod
    def _check_assumption(cls, value: str | None, info: Any) -> str | None:
        if info.data.get("kind") == "prediction" and value is None:
            raise ValueError("a prediction must state the assumption it depends on")
        return value


class AdvocatePoint(_ClaimWithEvidence):
    claim: Text


class StrongestPointAgainst(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    point: Text
    answer: Text


class AdvocateArgument(BaseModel):
    """An advocate's answer: exactly 3 points and a closing of 120 words or fewer."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    position: Text
    points: list[AdvocatePoint]
    strongest_point_against: StrongestPointAgainst
    doubt: Text
    closing: Text

    @field_validator("points")
    @classmethod
    def _exactly_three_points(cls, value: list[AdvocatePoint]) -> list[AdvocatePoint]:
        if len(value) != ADVOCATE_POINT_COUNT:
            raise ValueError(
                f"points must have exactly {ADVOCATE_POINT_COUNT} items, got {len(value)}"
            )
        return value

    @field_validator("closing")
    @classmethod
    def _word_limit(cls, value: str) -> str:
        words = len(value.split())
        if words > MAX_CLOSING_WORDS:
            raise ValueError(
                f"closing has {words} words, over the {MAX_CLOSING_WORDS} word limit"
            )
        return value


class JudgeReason(_ClaimWithEvidence):
    reason: Text


class StrongestObjection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    objection: Text
    answer: Text


class JudgeRuling(BaseModel):
    """A judge's answer: 2 to 5 reasons and an exact verdict."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    main_principle: Text
    reasons: list[JudgeReason]
    strongest_objection: StrongestObjection
    doubt: Text
    verdict: Verdict

    @field_validator("reasons")
    @classmethod
    def _reason_count(cls, value: list[JudgeReason]) -> list[JudgeReason]:
        if not MIN_JUDGE_REASONS <= len(value) <= MAX_JUDGE_REASONS:
            raise ValueError(
                f"reasons must have between {MIN_JUDGE_REASONS} and "
                f"{MAX_JUDGE_REASONS} items, got {len(value)}"
            )
        return value


def _allowed_evidence(evidence_numbers: Collection[str]) -> frozenset[str]:
    if isinstance(evidence_numbers, str):
        raise TypeError("evidence_numbers must be a collection of numbers, not one string")
    allowed = frozenset(evidence_numbers)
    if not all(isinstance(item, str) for item in allowed):
        raise TypeError("evidence_numbers must contain only strings")
    return allowed


def _check_evidence(
    items: Collection[AdvocatePoint | JudgeReason],
    field_name: str,
    allowed: frozenset[str],
) -> None:
    for index, item in enumerate(items):
        for number in item.evidence:
            if number not in allowed:
                raise MalformedAnswer(
                    f"{field_name}.{index}.evidence: evidence number {number!r} "
                    "was not in the input"
                )


def parse_answer(
    raw: str,
    answer_kind: AnswerKind,
    evidence_numbers: Collection[str],
) -> AdvocateArgument | JudgeRuling:
    """Turn a model's raw text into a checked answer, or raise MalformedAnswer."""
    if answer_kind not in ("advocate", "judge"):
        raise ValueError(f"unknown answer kind: {answer_kind!r}")
    allowed = _allowed_evidence(evidence_numbers)
    obj = _decode_json_object(raw, MalformedAnswer, "answer")
    try:
        if answer_kind == "advocate":
            answer: AdvocateArgument | JudgeRuling = AdvocateArgument.model_validate(obj)
            _check_evidence(answer.points, "points", allowed)
        else:
            answer = JudgeRuling.model_validate(obj)
            _check_evidence(answer.reasons, "reasons", allowed)
    except ValidationError as exc:
        raise MalformedAnswer(_format_validation_error(exc)) from exc
    return answer
