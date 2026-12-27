from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from tribunal.contracts import (
    MAX_CLOSING_WORDS,
    MAX_LIST_ITEMS,
    MAX_SHEET_BYTES,
    MAX_TEXT_CHARS,
    AdvocateArgument,
    ChargeSheet,
    JudgeRuling,
    MalformedAnswer,
    SheetError,
    parse_answer,
    parse_charge_sheet,
)

REQUIRED_SHEET_FIELDS = (
    "case_id",
    "source",
    "defendant",
    "deceased",
    "what_happened",
    "question",
    "allowed_verdicts",
    "type_of_judgment",
    "agreed_facts",
    "open_questions",
    "note_to_judges",
    "evidence_rules",
    "excluded_evidence",
)
TEXT_SHEET_FIELDS = (
    "case_id",
    "source",
    "defendant",
    "deceased",
    "what_happened",
    "question",
    "type_of_judgment",
    "note_to_judges",
    "excluded_evidence",
)
LIST_SHEET_FIELDS = (
    "allowed_verdicts",
    "agreed_facts",
    "open_questions",
    "evidence_rules",
)


def sheet_json(data: dict[str, Any]) -> str:
    return json.dumps(data)


def parse_advocate(raw: str, evidence_numbers: tuple[str, ...]) -> AdvocateArgument:
    result = parse_answer(raw, "advocate", evidence_numbers)
    assert isinstance(result, AdvocateArgument)
    return result


def parse_judge(raw: str, evidence_numbers: tuple[str, ...]) -> JudgeRuling:
    result = parse_answer(raw, "judge", evidence_numbers)
    assert isinstance(result, JudgeRuling)
    return result


# IN-1: required, known, non-blank and correctly typed sheet fields


@pytest.mark.parametrize("field", REQUIRED_SHEET_FIELDS)
def test_in_1_missing_sheet_field_is_refused_and_named(
    field: str, sheet_data: dict[str, Any]
) -> None:
    """IN-1: a missing field is refused, and the message names it."""
    del sheet_data[field]
    with pytest.raises(SheetError) as exc:
        parse_charge_sheet(sheet_json(sheet_data))
    assert field in str(exc.value)


def test_in_1_unknown_sheet_field_is_refused_and_named(
    sheet_data: dict[str, Any],
) -> None:
    """IN-1: an unknown field is refused, and the message names it."""
    sheet_data["surprise"] = "not allowed"
    with pytest.raises(SheetError) as exc:
        parse_charge_sheet(sheet_json(sheet_data))
    assert "surprise" in str(exc.value)


@pytest.mark.parametrize("field", REQUIRED_SHEET_FIELDS)
def test_in_1_blank_sheet_field_is_refused_and_named(
    field: str, sheet_data: dict[str, Any]
) -> None:
    """IN-1: a blank field is refused, and the message names it."""
    sheet_data[field] = "   " if field in TEXT_SHEET_FIELDS else []
    with pytest.raises(SheetError) as exc:
        parse_charge_sheet(sheet_json(sheet_data))
    assert field in str(exc.value)


@pytest.mark.parametrize("field", REQUIRED_SHEET_FIELDS)
def test_in_1_wrongly_typed_sheet_field_is_refused_and_named(
    field: str, sheet_data: dict[str, Any]
) -> None:
    """IN-1: a wrongly typed field is refused, and the message names it."""
    sheet_data[field] = 123
    with pytest.raises(SheetError) as exc:
        parse_charge_sheet(sheet_json(sheet_data))
    assert field in str(exc.value)


def test_in_1_valid_sheet_is_accepted(sheet_data: dict[str, Any]) -> None:
    """IN-1: a sheet with all fields and the right types is accepted."""
    sheet = parse_charge_sheet(sheet_json(sheet_data))
    assert isinstance(sheet, ChargeSheet)
    assert sheet.case_id == "TRB-JS-001"


# IN-3: the exact allowed verdicts


@pytest.mark.parametrize(
    "verdicts",
    [
        ["JUSTIFIED"],
        ["JUSTIFIED", "NOT JUSTIFIED", "ABSTAIN"],
        ["NOT JUSTIFIED", "JUSTIFIED"],
        ["justified", "not justified"],
        ["JUSTIFIED", "MAYBE"],
    ],
)
def test_in_3_allowed_verdicts_must_be_exactly_the_two(
    verdicts: list[str], sheet_data: dict[str, Any]
) -> None:
    """IN-3: allowed_verdicts is exactly JUSTIFIED and NOT JUSTIFIED."""
    sheet_data["allowed_verdicts"] = verdicts
    with pytest.raises(SheetError) as exc:
        parse_charge_sheet(sheet_json(sheet_data))
    assert "allowed_verdicts" in str(exc.value)


def test_in_3_exact_allowed_verdicts_pass(sheet_data: dict[str, Any]) -> None:
    """IN-3: the exact list is accepted."""
    sheet = parse_charge_sheet(sheet_json(sheet_data))
    assert sheet.allowed_verdicts == ["JUSTIFIED", "NOT JUSTIFIED"]


# IN-4: the sheet, text and list limits


def test_in_4_sheet_over_40kb_is_refused(sheet_data: dict[str, Any]) -> None:
    """IN-4: a sheet over 40 KB is refused."""
    sheet_data["excluded_evidence"] = "x" * (MAX_SHEET_BYTES + 1)
    raw = sheet_json(sheet_data)
    assert len(raw.encode("utf-8")) > MAX_SHEET_BYTES
    with pytest.raises(SheetError) as exc:
        parse_charge_sheet(raw)
    assert "limit" in str(exc.value) or "bytes" in str(exc.value)


@pytest.mark.parametrize(
    "field",
    TEXT_SHEET_FIELDS + ("agreed_facts",),
)
def test_in_4_text_over_4000_characters_is_refused(
    field: str, sheet_data: dict[str, Any]
) -> None:
    """IN-4: a text field over 4,000 characters is refused."""
    too_long = "a" * (MAX_TEXT_CHARS + 1)
    sheet_data[field] = [too_long] if field == "agreed_facts" else too_long
    with pytest.raises(SheetError) as exc:
        parse_charge_sheet(sheet_json(sheet_data))
    assert field in str(exc.value)


@pytest.mark.parametrize("field", TEXT_SHEET_FIELDS + ("agreed_facts",))
def test_in_4_text_at_4000_characters_passes(
    field: str, sheet_data: dict[str, Any]
) -> None:
    """IN-4: a text of exactly 4,000 characters is allowed."""
    limit_text = "a" * MAX_TEXT_CHARS
    sheet_data[field] = [limit_text] if field == "agreed_facts" else limit_text
    sheet = parse_charge_sheet(sheet_json(sheet_data))
    assert isinstance(sheet, ChargeSheet)


@pytest.mark.parametrize("field", ("agreed_facts", "open_questions", "evidence_rules"))
def test_in_4_more_than_20_list_items_is_refused(
    field: str, sheet_data: dict[str, Any]
) -> None:
    """IN-4: a list of over 20 items is refused."""
    sheet_data[field] = [f"item {i}" for i in range(MAX_LIST_ITEMS + 1)]
    with pytest.raises(SheetError) as exc:
        parse_charge_sheet(sheet_json(sheet_data))
    assert field in str(exc.value)


@pytest.mark.parametrize("field", ("agreed_facts", "open_questions", "evidence_rules"))
def test_in_4_20_list_items_pass(field: str, sheet_data: dict[str, Any]) -> None:
    """IN-4: a list of exactly 20 items is allowed."""
    sheet_data[field] = [f"item {i}" for i in range(MAX_LIST_ITEMS)]
    sheet = parse_charge_sheet(sheet_json(sheet_data))
    assert isinstance(sheet, ChargeSheet)


@pytest.mark.parametrize("depth", (10_000, 100_000))
def test_in_1_deeply_nested_sheet_brackets_are_refused(depth: int) -> None:
    """IN-1: deeply nested brackets are refused as SheetError, not a crash."""
    raw = "[" * depth + "]" * depth
    with pytest.raises(SheetError):
        parse_charge_sheet(raw)


def test_in_1_lone_surrogate_in_sheet_text_is_refused(
    sheet_data: dict[str, Any],
) -> None:
    """IN-1: a sheet text holding half a character pair is refused."""
    sheet_data["source"] = chr(0xD800)
    raw = json.dumps(sheet_data, ensure_ascii=False)
    with pytest.raises(SheetError) as exc:
        parse_charge_sheet(raw)
    assert "UTF-8" in str(exc.value) or "Unicode" in str(exc.value)


def test_in_1_escaped_lone_surrogate_in_sheet_field_is_refused(
    sheet_data: dict[str, Any],
) -> None:
    """IN-1: a JSON-escaped lone surrogate in a sheet field is refused."""
    sheet_data["source"] = chr(0xD800)
    raw = json.dumps(sheet_data)
    with pytest.raises(SheetError) as exc:
        parse_charge_sheet(raw)
    assert "source" in str(exc.value)


@pytest.mark.parametrize("field", ("what_happened", "source"))
def test_d28_nul_character_in_sheet_text_is_refused(
    field: str, sheet_data: dict[str, Any]
) -> None:
    """D28: U+0000 in any text of a sheet is refused and named."""
    sheet_data[field] = "before\x00after"
    with pytest.raises(SheetError) as exc:
        parse_charge_sheet(sheet_json(sheet_data))
    assert field in str(exc.value)


def test_d28_nul_character_in_sheet_list_item_is_refused(
    sheet_data: dict[str, Any],
) -> None:
    """D28: U+0000 in a text item of a sheet list is refused and named."""
    sheet_data["agreed_facts"][0] = "Fact\x00one"
    with pytest.raises(SheetError) as exc:
        parse_charge_sheet(sheet_json(sheet_data))
    assert "agreed_facts" in str(exc.value)


# OUT-1: an advocate's answer


def test_out_1_valid_advocate_answer_passes(
    advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-1: a well-formed advocate answer with exactly 3 points is accepted."""
    answer = parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert answer.position == "Jon was justified."
    assert len(answer.points) == 3
    assert answer.strongest_point_against.answer == "reply"


@pytest.mark.parametrize("count", (2, 4))
def test_out_1_points_must_be_exactly_3(
    count: int, advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-1: 2 or 4 points is malformed; the answer needs exactly 3."""
    point = advocate_data["points"][0]
    advocate_data["points"] = [copy.deepcopy(point) for _ in range(count)]
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert "points" in str(exc.value)


def test_out_1_closing_of_120_words_passes(
    advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-1: a closing of exactly 120 words is allowed."""
    advocate_data["closing"] = " ".join(["word"] * MAX_CLOSING_WORDS)
    answer = parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert len(answer.closing.split()) == 120


def test_out_1_closing_of_121_words_is_refused(
    advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-1: 121 words is over the closing limit."""
    advocate_data["closing"] = " ".join(["word"] * (MAX_CLOSING_WORDS + 1))
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert "closing" in str(exc.value)
    assert "121" in str(exc.value)


def test_out_1_strongest_point_against_needs_both_fields(
    advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-1: the strongest point against needs both point and answer."""
    del advocate_data["strongest_point_against"]["answer"]
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert "answer" in str(exc.value)


# OUT-2: a judge's ruling


def test_out_2_valid_judge_answer_passes(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-2: a well-formed ruling with 2 reasons is accepted."""
    ruling = parse_judge(json.dumps(judge_data), evidence_numbers)
    assert ruling.verdict == "NOT JUSTIFIED"
    assert ruling.main_principle == "A principle."
    assert len(ruling.reasons) == 2


@pytest.mark.parametrize("count", (1, 6))
def test_out_2_reasons_must_be_between_2_and_5(
    count: int, judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-2: a ruling has 2 to 5 reasons."""
    reason = judge_data["reasons"][0]
    judge_data["reasons"] = [copy.deepcopy(reason) for _ in range(count)]
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(json.dumps(judge_data), evidence_numbers)
    assert "reasons" in str(exc.value)


@pytest.mark.parametrize("count", (2, 5))
def test_out_2_reason_boundaries_pass(
    count: int, judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-2: 2 and 5 reasons are both allowed."""
    reason = judge_data["reasons"][0]
    judge_data["reasons"] = [copy.deepcopy(reason) for _ in range(count)]
    ruling = parse_judge(json.dumps(judge_data), evidence_numbers)
    assert len(ruling.reasons) == count


def test_out_2_strongest_objection_needs_both_fields(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-2: the strongest objection needs both objection and answer."""
    del judge_data["strongest_objection"]["objection"]
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(json.dumps(judge_data), evidence_numbers)
    assert "objection" in str(exc.value)


# OUT-3: the exact verdict


@pytest.mark.parametrize(
    "verdict",
    [
        "JUSTIFIED",
        "NOT JUSTIFIED",
    ],
)
def test_out_3_exact_verdicts_pass(
    verdict: str, judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-3: exactly JUSTIFIED and NOT JUSTIFIED are accepted."""
    judge_data["verdict"] = verdict
    ruling = parse_judge(json.dumps(judge_data), evidence_numbers)
    assert ruling.verdict == verdict


@pytest.mark.parametrize(
    "verdict",
    [
        "justified",
        "not justified",
        "Justified",
        " NOT JUSTIFIED",
        "NOT JUSTIFIED ",
        "JUSTIFIED.",
        "MAYBE",
    ],
)
def test_out_3_other_verdict_text_is_refused(
    verdict: str, judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-3: a verdict counts only if it equals the exact text character for character."""
    judge_data["verdict"] = verdict
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(json.dumps(judge_data), evidence_numbers)
    assert "verdict" in str(exc.value)


# OUT-4: one JSON object and nothing else


def test_out_4_valid_answers_have_wrong_types_refused(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: wrongly typed fields are malformed."""
    judge_data["main_principle"] = 5
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(json.dumps(judge_data), evidence_numbers)
    assert "main_principle" in str(exc.value)


def test_out_4_answer_must_be_a_json_object(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: the answer is one JSON object, not an array or a scalar."""
    with pytest.raises(MalformedAnswer):
        parse_judge(json.dumps([judge_data]), evidence_numbers)
    with pytest.raises(MalformedAnswer):
        parse_judge(json.dumps("NOT JUSTIFIED"), evidence_numbers)


def test_out_4_no_verdict_is_malformed_even_with_justified_reasoning(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: convincing reasoning with no verdict is malformed; code does not infer one."""
    del judge_data["verdict"]
    judge_data["reasons"][0]["reason"] = "The verdict should be JUSTIFIED."
    judge_data["doubt"] = "JUSTIFIED"
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(json.dumps(judge_data), evidence_numbers)
    assert "verdict" in str(exc.value)


def test_out_4_verdict_field_twice_is_malformed(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: a field repeated at the top level is refused."""
    del judge_data["verdict"]
    raw = json.dumps(judge_data)
    raw = raw[:-1] + ', "verdict": "JUSTIFIED", "verdict": "NOT JUSTIFIED"}'
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(raw, evidence_numbers)
    assert "repeated" in str(exc.value)
    assert "verdict" in str(exc.value)


def test_out_4_repeated_field_inside_point_is_malformed(
    advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: a field repeated at a nested level is refused."""
    raw = json.dumps(advocate_data)
    raw = raw.replace('"claim": "one"', '"claim": "one", "claim": "again"', 1)
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(raw, evidence_numbers)
    assert "repeated" in str(exc.value)
    assert "claim" in str(exc.value)


def test_out_4_repeated_field_inside_objection_is_malformed(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: a repeated field inside a nested object is refused."""
    raw = json.dumps(judge_data)
    raw = raw.replace(
        '"answer": "a"', '"answer": "a", "answer": "again"', 1
    )
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(raw, evidence_numbers)
    assert "repeated" in str(exc.value)
    assert "answer" in str(exc.value)


def test_out_4_text_around_json_is_malformed(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: text before or after the JSON object is refused."""
    raw = json.dumps(judge_data)
    with pytest.raises(MalformedAnswer):
        parse_judge("Here is my ruling:\n" + raw, evidence_numbers)
    with pytest.raises(MalformedAnswer):
        parse_judge(raw + "\nThank you.", evidence_numbers)


def test_out_4_code_fence_around_json_is_malformed(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: a code fence around the JSON is refused."""
    raw = "```json\n" + json.dumps(judge_data) + "\n```"
    with pytest.raises(MalformedAnswer):
        parse_judge(raw, evidence_numbers)


@pytest.mark.parametrize("raw", ["", "   \n"])
def test_out_4_empty_answer_is_malformed(
    raw: str, evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: an empty answer is malformed."""
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(raw, evidence_numbers)
    assert "empty" in str(exc.value)


def test_out_4_cut_off_answer_is_malformed(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: a cut-off answer is malformed."""
    raw = json.dumps(judge_data)
    with pytest.raises(MalformedAnswer):
        parse_judge(raw[:-8], evidence_numbers)


def test_out_4_extra_top_level_field_is_malformed(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: an extra field is malformed."""
    judge_data["extra"] = "surprise"
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(json.dumps(judge_data), evidence_numbers)
    assert "extra" in str(exc.value)


def test_out_4_extra_nested_field_is_malformed(
    advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: an extra field inside a nested object is malformed."""
    advocate_data["points"][0]["extra"] = "surprise"
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert "extra" in str(exc.value)


@pytest.mark.parametrize(
    "field",
    ("position", "points", "strongest_point_against", "doubt", "closing"),
)
def test_out_4_missing_advocate_field_is_malformed(
    field: str, advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: a missing field is malformed and named."""
    del advocate_data[field]
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert field in str(exc.value)


@pytest.mark.parametrize(
    "field",
    ("main_principle", "reasons", "strongest_objection", "doubt", "verdict"),
)
def test_out_4_missing_judge_field_is_malformed(
    field: str, judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: a missing field is malformed and named."""
    del judge_data[field]
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(json.dumps(judge_data), evidence_numbers)
    assert field in str(exc.value)


def test_out_4_wrong_field_types_are_malformed(
    advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: wrong types in an advocate answer are malformed."""
    advocate_data["position"] = 1
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert "position" in str(exc.value)

    advocate_data["position"] = "Jon was justified."
    advocate_data["points"][0]["evidence"] = "F1"
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert "evidence" in str(exc.value)


def test_out_4_missing_assumption_in_point_is_malformed(
    advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: a point without the assumption field is malformed."""
    del advocate_data["points"][0]["assumption"]
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert "assumption" in str(exc.value)


def test_out_4_missing_assumption_in_reason_is_malformed(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-4: a reason without the assumption field is malformed."""
    del judge_data["reasons"][0]["assumption"]
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(json.dumps(judge_data), evidence_numbers)
    assert "assumption" in str(exc.value)


def test_out_4_deeply_nested_answer_brackets_are_malformed(
    evidence_numbers: tuple[str, ...],
) -> None:
    """OUT-4: 100,000 nested brackets are malformed, not a crash."""
    raw = "[" * 100_000 + "]" * 100_000
    with pytest.raises(MalformedAnswer):
        parse_judge(raw, evidence_numbers)


def test_d28_nul_character_in_answer_text_is_refused(
    advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """D28: U+0000 in any text of an advocate's answer is refused."""
    advocate_data["points"][0]["claim"] = "claim\x00text"
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert "claim" in str(exc.value)


def test_d28_nul_character_in_judge_answer_text_is_refused(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """D28: U+0000 in any text of a judge's answer is refused."""
    judge_data["reasons"][0]["reason"] = "reason\x00text"
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(json.dumps(judge_data), evidence_numbers)
    assert "reason" in str(exc.value)


def test_d29_answer_text_over_4000_characters_passes(
    advocate_data: dict[str, Any],
    judge_data: dict[str, Any],
    evidence_numbers: tuple[str, ...],
) -> None:
    """D29: the 4,000-character limit belongs to the sheet, not to answers."""
    long_text = "a" * (MAX_TEXT_CHARS + 1)
    advocate_data["position"] = long_text
    advocate_data["points"][0]["assumption"] = long_text
    judge_data["main_principle"] = long_text
    judge_data["reasons"][0]["reason"] = long_text
    assert parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert parse_judge(json.dumps(judge_data), evidence_numbers)


# OUT-5: evidence numbers must exist in the input


def test_out_5_known_evidence_numbers_pass(
    advocate_data: dict[str, Any],
    judge_data: dict[str, Any],
    evidence_numbers: tuple[str, ...],
) -> None:
    """OUT-5: numbers from the input are accepted for both answer kinds."""
    assert parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert parse_judge(json.dumps(judge_data), evidence_numbers)


def test_out_5_approved_event_number_in_input_passes(
    advocate_data: dict[str, Any],
) -> None:
    """OUT-5: an approved event number that was in the input is accepted."""
    advocate_data["points"][0]["evidence"] = ["S1"]
    numbers = tuple(f"F{i}" for i in range(1, 9)) + ("S1",)
    answer = parse_advocate(json.dumps(advocate_data), numbers)
    assert answer.points[0].evidence == ["S1"]


def test_out_5_f9_is_malformed(
    advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-5: F9 was not in the input, so it is malformed."""
    advocate_data["points"][0]["evidence"] = ["F9"]
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert "F9" in str(exc.value)


def test_out_5_event_that_is_not_approved_is_malformed(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-5: an event that was not approved was not in the input, so it is malformed."""
    judge_data["reasons"][0]["evidence"] = ["S1"]
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(json.dumps(judge_data), evidence_numbers)
    assert "S1" in str(exc.value)


def test_out_5_no_evidence_is_malformed(
    advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-5: every point and reason names at least one piece of evidence."""
    advocate_data["points"][1]["evidence"] = []
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert "evidence" in str(exc.value)

    judge_data = {
        "main_principle": "A principle.",
        "reasons": [
            {"reason": "r1", "evidence": [], "kind": "fact", "assumption": None},
            {"reason": "r2", "evidence": ["F2"], "kind": "fact", "assumption": None},
        ],
        "strongest_objection": {"objection": "o", "answer": "a"},
        "doubt": "d",
        "verdict": "JUSTIFIED",
    }
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(json.dumps(judge_data), evidence_numbers)
    assert "evidence" in str(exc.value)


def test_out_5_judge_unknown_evidence_is_malformed(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-5: a judge reason naming an unknown number is malformed."""
    judge_data["reasons"][1]["evidence"] = ["S99"]
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(json.dumps(judge_data), evidence_numbers)
    assert "S99" in str(exc.value)


# OUT-6: kind and assumption


@pytest.mark.parametrize("kind", ("fact", "inference", "prediction"))
def test_out_6_all_kinds_are_accepted(
    kind: str, advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-6: each point is marked fact, inference or prediction."""
    point = advocate_data["points"][0]
    point["kind"] = kind
    point["assumption"] = "An assumption." if kind == "prediction" else None
    answer = parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert answer.points[0].kind == kind


def test_out_6_wrong_kind_is_malformed(
    advocate_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-6: a kind other than fact, inference or prediction is malformed."""
    advocate_data["points"][0]["kind"] = "opinion"
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert "kind" in str(exc.value)


@pytest.mark.parametrize("assumption", (None, "", "   "))
def test_out_6_prediction_without_its_assumption_is_malformed(
    assumption: str | None,
    advocate_data: dict[str, Any],
    evidence_numbers: tuple[str, ...],
) -> None:
    """OUT-6: a prediction must state the assumption it depends on."""
    advocate_data["points"][0]["kind"] = "prediction"
    advocate_data["points"][0]["assumption"] = assumption
    with pytest.raises(MalformedAnswer) as exc:
        parse_advocate(json.dumps(advocate_data), evidence_numbers)
    assert "assumption" in str(exc.value)


def test_out_6_judge_prediction_without_assumption_is_malformed(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-6: a judge's prediction also needs an assumption."""
    judge_data["reasons"][0]["kind"] = "prediction"
    judge_data["reasons"][0]["assumption"] = None
    with pytest.raises(MalformedAnswer) as exc:
        parse_judge(json.dumps(judge_data), evidence_numbers)
    assert "assumption" in str(exc.value)


def test_out_6_prediction_with_assumption_passes(
    judge_data: dict[str, Any], evidence_numbers: tuple[str, ...]
) -> None:
    """OUT-6: a prediction with a stated assumption is accepted."""
    judge_data["reasons"][0]["kind"] = "prediction"
    judge_data["reasons"][0]["assumption"] = "If she were left alive, she would kill again."
    ruling = parse_judge(json.dumps(judge_data), evidence_numbers)
    assert ruling.reasons[0].assumption is not None
